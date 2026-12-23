"""The first live probe of Friday 1.0's sessions: what the stand-in client could not show (design §4, track S).

    PYTHONPATH=friday_agent/src python deploy/checks/one_probe.py --login-config DIR --out DIR [--yes]

Runs four short turns of one conversation with the real client (``claude`` on the path, or ``--client``) through
:func:`friday_one.sessions.run_turn`, with Host tools served by :mod:`friday_one.toolserver`, and says for each
question PASS, FAIL or what was seen:

1. **the model calls a tool**: the init line reports the server ``host`` connected, and the model calls
   ``mcp__host__echo`` with the word it was given; the call is on the tool server's record and the word is in the
   file the model writes;
2. **an image result**: the model calls ``mcp__host__picture`` (a square of one colour, drawn here) and names the
   colour;
3. **``--resume`` keeps the id and where the client looks**: the second turn resumes (``--resume``) and the
   client's init names the same session; the first turn's transcript was written in ``projects/-work``; the fourth
   turn moves it to another folder first, and tells whether the client still finds it there or a fresh start follows;
4. **usage per process or cumulative**: the second turn's result read against its stream (``usage_reading``); and
   **a resumed process is charged its own** (4b): every process's ledger charge is what :func:`friday_one.sessions.recount`
   reads as its own, and each resumed one is charged at least its result's usage and, when ``modelUsage`` runs on over
   ``--resume`` (as client 2.1.341's does), less than that ``modelUsage`` (:func:`charge_check`, which reads a probe's
   recorded ledger offline as well);
5. **cache read on a warm resume**: the second turn's first request, seconds after the first turn, reads the cache;
6. **a call that blocks 4 minutes with progress** (second turn): ``mcp__host__wait`` holds the call 240 s and sends
   progress every 10 s, with ``MCP_TOOL_TIMEOUT`` above that; the model reports the token the result names;
7. **does progress keep a call alive past the client's tool timeout** (third turn): the same with 120 s against
   ``MCP_TOOL_TIMEOUT=60000``; either answer is information (it fixes how the inline wait is set), so it is told, not judged;
8. **the usage reading**: every ``rate_limit_event`` of the turns' streams is written as a campaign's turns write it
   (:mod:`friday_one.usage`), into ``<out>/usage/watch.json`` and ``<out>/usage/readings.jsonl``; the probe passes when
   one was read. This is the first reading of a campaign: **the operator copies ``<out>/usage/watch.json`` into
   ``<campaign dir>/usage/``** before the campaign's first turn (``python -m friday_one`` has no command for it). The probe
   holds at no line of a campaign (its lines are 100 %), but a window used up or paid extra usage drawn on ends its turn
   at once, as in a campaign, and the probe stops there.

Without ``--yes`` it prints the plan and starts nothing. With it, it charges the login a few small turns (a first turn
creates the cache of the system prompt and the tool list; later turns read it). Every turn is charged to a ledger of
the probe's own in ``--out`` (opened on the framework's W0 configuration, as the tests open one): no campaign's
ledger is touched. Nothing else is written outside ``--out``. The tool server's socket lies below ``--out`` or, when
that path is too long, below ``/tmp``.
"""

from __future__ import annotations

import argparse
import json
import random
import shutil
import struct
import sys
import time
import zlib
from pathlib import Path
from types import SimpleNamespace
from typing import Any

REPOSITORY = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPOSITORY / "friday_agent" / "src"))

from friday_agent.campaign import load_campaign  # noqa: E402
from friday_agent.ledger import UsageLedger  # noqa: E402
from friday_one import usage  # noqa: E402
from friday_agent.ledger import budget_tokens, normal_usage  # noqa: E402
from friday_one.sessions import Conversation, recount, run_turn  # noqa: E402
from friday_one.toolserver import Refusal, ToolSet, image_block  # noqa: E402

SYSTEM = ("You are taking part in a technical check of a tool connection. Do exactly what each message asks, with the tools it "
          "names, and nothing more. Keep every reply to one short sentence.")
COLOURS = {"red": (220, 30, 30), "green": (30, 180, 60), "blue": (30, 60, 220)}
WORDS = ("amber", "basalt", "cobalt", "dahlia", "ember", "fjord", "garnet", "harbor", "indigo", "juniper", "kestrel", "lagoon")
LONG_WAIT_S = 240
PROGRESS_WAIT_S = 120
PROGRESS_TIMEOUT_MS = "60000"


def png(rgb: tuple[int, int, int], size: int = 64) -> bytes:
    """A PNG of one colour, written with the standard library."""
    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    rows = b"".join(b"\x00" + bytes(rgb) * size for _ in range(size))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b"")


def tools_of_the_probe(colour: str, token: str) -> ToolSet:
    def wait(arguments: dict[str, Any], call: Any) -> str:
        seconds = int(arguments["seconds"])
        if not 1 <= seconds <= 300:
            raise Refusal("seconds is between 1 and 300", spent=False)
        started = time.monotonic()
        while time.monotonic() - started < seconds:
            if call.cancelled.wait(min(10.0, seconds - (time.monotonic() - started))):
                return "cancelled"
            call.progress(f"waited {int(time.monotonic() - started)} s of {seconds}")
        return f"waited {seconds} s; the token is {token}"

    tools = ToolSet()
    tools.register("echo", "Return the text it is given, after 'echo: '.", {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]},
                   lambda arguments, call: f"echo: {arguments['text']}")
    tools.register("picture", "Return a picture of one square.", {"type": "object", "properties": {}}, lambda arguments, call: ["a picture", image_block(png(COLOURS[colour]))])
    tools.register("wait", "Wait on the Host for the given seconds, telling progress, then return a token.",
                   {"type": "object", "properties": {"seconds": {"type": "integer"}}, "required": ["seconds"]}, wait)
    return tools


def rows(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()] if path.is_file() else []


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--login-config", required=True, type=Path, help="the decided login directory (absolute); its content is not read here")
    parser.add_argument("--out", required=True, type=Path, help="a directory that does not exist yet: everything the probe writes")
    parser.add_argument("--client", type=Path, default=None, help="the client's binary (default: claude on the path)")
    parser.add_argument("--model", default="claude-opus-5-5")
    parser.add_argument("--effort", default="xhigh")
    parser.add_argument("--yes", action="store_true", help="run the turns; without it the plan is printed and nothing starts")
    arguments = parser.parse_args()
    if not arguments.login_config.is_absolute() or not arguments.login_config.is_dir():
        parser.error("--login-config is an absolute path of a directory")
    if arguments.out.exists():
        parser.error("--out exists: a probe writes into a directory of its own")
    client = arguments.client or (Path(shutil.which("claude")).resolve() if shutil.which("claude") else None)
    if client is None or not client.is_file():
        parser.error("no client: give --client")
    plan = ["turn 1 (first): echo and picture, answer.md", f"turn 2 (resume, warm): wait {LONG_WAIT_S} s with progress, wait.md",
            f"turn 3 (resume): wait {PROGRESS_WAIT_S} s with MCP_TOOL_TIMEOUT={PROGRESS_TIMEOUT_MS}, progress.md",
            "turn 4: the transcript moved to projects/-probe-elsewhere, then resume (a fresh start follows if the client does not find it)"]
    print(f"client {client}\nlogin {arguments.login_config}\nout {arguments.out}\n" + "\n".join(plan))
    if not arguments.yes:
        print("nothing started: add --yes to run the turns")
        return 0

    out = arguments.out.resolve()
    out.mkdir(parents=True, mode=0o700)
    colour, token, word = random.choice(sorted(COLOURS)), random.choice(WORDS), random.choice(WORDS)
    tools = tools_of_the_probe(colour, token)
    campaign = SimpleNamespace(dir=out, usage={"hold_seven_day_pct": 100, "hold_five_hour_pct": 100},  # readings into <out>/usage/
                               model=arguments.model, effort=arguments.effort, inline_wait_s=240.0, login_config=arguments.login_config.resolve(),
                               session={"resume_if_idle_below_s": 3000, "resume_if_context_at_most": 80_000},
                               budgets={"turn_tokens": {"actor": 200_000}, "turn_wall_clock_s": {"actor": 900}, "turns_per_task": {"actor": 8}},
                               turns_allowed=lambda role: 8)
    conversation = Conversation("actor", "probe", out / "conversation")
    ledger = UsageLedger.open(out / "ledger.sessions.jsonl", campaign=load_campaign(REPOSITORY / "friday_agent" / "configs" / "campaign-w0.yaml"))

    def turn(message: str, **options: Any):
        result = run_turn(conversation, message, tools, campaign, ledger=ledger, system_prompt=SYSTEM, client=client, phase="rehearsal",
                          dossier="This conversation was started afresh. Earlier in it you were asked to call tools of the Host and write small files.", **options)
        print(f"turn {result.turn}: {result.ended} ({result.start}, {result.start_reason}) session {result.session_id} tokens {result.budget_tokens} wall {result.wall_s} s")
        if result.ended == "usage_hold":
            raise Held(result.usage_hold)
        return result

    report: dict[str, Any] = {"colour": colour, "token": token, "word": word, "turns": [], "checks": {}}
    checks = report["checks"]
    work = conversation.workspace

    try:
        return _turns(turn, report, checks, work, conversation, ledger, out, colour, token, word, client)
    except Held as held:
        checks["8_usage_reading"] = {"pass": usage.newest_in(out / "usage") is not None, "newest": usage.newest_in(out / "usage"), "held": str(held)}
        print(f"the usage line ended a turn: {held}; the probe stops here")
        (out / "probe-report.json").write_text(json.dumps(report, indent=1, default=str) + "\n")
        return 1


def charge_check(ledger_path: Path) -> dict[str, Any]:
    """Check 4b on a probe's sessions ledger (a recorded one too): each process charged what ``recount`` reads as its own;
    each resumed process at least its result's usage, and below its ``modelUsage`` when that reads cumulative."""
    told = recount(ledger_path)
    ends = [row for row in map(json.loads, Path(ledger_path).read_text().splitlines()) if row.get("entry") == "session_end"]
    resumed = []
    for item, end in zip(told["processes"], ends, strict=True):
        if item["start"] != "resume" or not (end.get("raw") or {}).get("result"):
            continue
        result = end["raw"]["result"]
        own = budget_tokens(normal_usage(result["usage"]))
        reported = budget_tokens(normal_usage(end["raw"]["usage_reading"]["result_usage_of_models"])) if end["raw"]["usage_reading"].get("result_usage_of_models") else None
        resumed.append({"turn": item["turn"], "charged": item["charged_budget_tokens"], "own": item["own_budget_tokens"], "result_usage": own,
                        "model_usage": reported, "model_usage_reads_as": item["model_usage_reads_as"],
                        "pass": item["charged_budget_tokens"] == item["own_budget_tokens"] and item["own_budget_tokens"] >= own
                        and (item["model_usage_reads_as"] != "cumulative" or reported is None or item["own_budget_tokens"] < reported)})
    return {"pass": bool(resumed) and all(line["pass"] for line in resumed)
            and all(item["charged_budget_tokens"] == item["own_budget_tokens"] for item in told["processes"]),
            "resumed": resumed, "totals": told["totals"]}


class Held(Exception):
    """A turn of the probe ended at the usage line."""


def _turns(turn: Any, report: dict[str, Any], checks: dict[str, Any], work: Path, conversation: Any, ledger: Any, out: Path, colour: str, token: str,
           word: str, client: Path) -> int:
    first = turn(f"Call the tool mcp__host__echo with the text '{word}'. Then call mcp__host__picture. Write the file answer.md with two lines: "
                 "the text the echo tool returned, and the colour of the square in the picture, in one word.")
    record = json.loads(first.record.read_text())
    calls = [row for row in rows(conversation.tools_record) if row.get("op") == "call"]
    answer = (work / "answer.md").read_text().lower().splitlines() if (work / "answer.md").is_file() else []
    servers = (record.get("init") or {}).get("mcp_servers")
    checks["1_model_calls_a_tool"] = {
        "pass": first.tools_connected is True and any(row["tool"] == "echo" and row.get("arguments", {}).get("text") == word and row["outcome"] == "ok" for row in calls)
        and bool(answer) and word in answer[0], "mcp_servers": servers, "init_tools": (record.get("init") or {}).get("tools"), "answer": answer}
    checks["2_image_result"] = {"pass": any(row["tool"] == "picture" and row["outcome"] == "ok" for row in calls) and len(answer) > 1 and colour in answer[1],
                                "colour": colour, "answer": answer[1:2]}
    folder = conversation.state()["transcript"]["folder"] if conversation.state()["transcript"] else None
    report["turns"].append({"result": str(first), "folder": folder})

    second = turn(f"Call the tool mcp__host__wait with seconds={LONG_WAIT_S}. It reports progress while it waits. When it returns, write the file wait.md "
                  "with the token its result names, and nothing else.")
    record2 = json.loads(second.record.read_text())
    calls = [row for row in rows(conversation.tools_record) if row.get("op") == "call"]
    waited = [row for row in calls if row["tool"] == "wait" and row.get("arguments", {}).get("seconds") == LONG_WAIT_S]
    wait_text = (work / "wait.md").read_text().strip().lower() if (work / "wait.md").is_file() else ""
    checks["3_resume_keeps_the_id_and_the_folder"] = {
        "pass": second.start == "resume" and second.session_id == first.session_id and "session_id_reported" not in record2 and folder == "-work",
        "start": second.start, "first_id": first.session_id, "reported_id": (record2.get("init") or {}).get("session_id"), "folder_of_the_first_transcript": folder,
        "resume": record2.get("resume")}
    checks["4_usage_per_process_or_cumulative"] = {"told": record2["usage_reading"]["reads_as"], "reading": record2["usage_reading"]}
    usage1, usage2 = first.usage or {}, second.usage or {}
    checks["5_cache_read_on_a_warm_resume"] = {
        # Warm: the requests of the second turn read from the cache at least half of what the first turn's last request held.
        "pass": bool(first.context_tokens) and usage2.get("cache_read_input_tokens", 0) >= 0.5 * first.context_tokens,
        "first_turn": usage1, "second_turn": usage2, "first_turn_context": first.context_tokens}
    checks["6_a_call_of_four_minutes_with_progress"] = {
        "pass": bool(waited) and waited[-1]["outcome"] == "ok" and waited[-1]["delivered"] is True and waited[-1]["duration_s"] >= LONG_WAIT_S - 1
        and token in wait_text and second.ended == "ok" and not second.interrupted,
        "call": {key: waited[-1].get(key) for key in ("outcome", "duration_s", "delivered", "cancelled")} if waited else None, "wait_md": wait_text,
        "environment": record2.get("environment_added")}
    report["turns"].append({"result": str(second)})

    third = turn(f"Call the tool mcp__host__wait with seconds={PROGRESS_WAIT_S}. When it returns, write the file progress.md with the token its result names; "
                 "if the call fails, write the error you were given instead.", environment={"MCP_TOOL_TIMEOUT": PROGRESS_TIMEOUT_MS})
    calls = [row for row in rows(conversation.tools_record) if row.get("op") == "call"]
    held = [row for row in calls if row["tool"] == "wait" and row.get("arguments", {}).get("seconds") == PROGRESS_WAIT_S]
    progress_text = (work / "progress.md").read_text().strip() if (work / "progress.md").is_file() else ""
    checks["7_progress_past_the_tool_timeout"] = {
        "told": ("progress kept the call alive" if held and held[-1]["delivered"] and token in progress_text.lower()
                 else "the call was given up before it ended" if held and not held[-1]["delivered"] else "unclear: see the record"),
        "call": {key: held[-1].get(key) for key in ("outcome", "duration_s", "delivered", "cancelled")} if held else None, "progress_md": progress_text[:500]}
    report["turns"].append({"result": str(third)})

    state = conversation.state()
    projects = conversation.config_dir / "projects"
    moved_to = projects / "-probe-elsewhere"
    moved_to.mkdir(mode=0o700, exist_ok=True)
    source = projects / state["transcript"]["folder"]
    (source / f"{state['session_id']}.jsonl").rename(moved_to / f"{state['session_id']}.jsonl")
    if (source / state["session_id"]).is_dir():
        (source / state["session_id"]).rename(moved_to / state["session_id"])
    state["transcript"]["folder"] = moved_to.name  # run_turn finds it in place there, as recorded
    conversation._save(state)
    fourth = turn("Reply with the word 'here'.")
    checks["3b_the_client_finds_a_transcript_outside_the_folder_of_its_working_directory"] = {
        "told": "yes" if fourth.start == "resume" else "no: it looks in the folder of its working directory only" if fourth.start == "resume_then_fresh" else fourth.start}
    report["turns"].append({"result": str(fourth)})

    checks["4b_a_resumed_process_is_charged_its_own"] = charge_check(out / "ledger.sessions.jsonl")
    newest = usage.newest_in(out / "usage")
    checks["8_usage_reading"] = {"pass": newest is not None and bool(newest.get("windows")), "newest": newest,
                                 "copy": f"cp {out / 'usage' / 'watch.json'} <campaign dir>/usage/"}
    report["spent_tokens"] = ledger.spent_tokens
    (out / "probe-report.json").write_text(json.dumps(report, indent=1, default=str) + "\n")
    print()
    for name, check in checks.items():
        verdict = "PASS" if check.get("pass") is True else "FAIL" if check.get("pass") is False else f"TOLD: {check.get('told')}"
        print(f"{verdict:<10} {name}")
    print(f"\nspent {ledger.spent_tokens} budget tokens; the record: {out / 'probe-report.json'}")
    return 0 if all(check.get("pass", True) for check in checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
