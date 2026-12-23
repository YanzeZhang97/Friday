#!/usr/bin/env python3
"""Run one Friday 1.0 campaign to its end, taking it up again after a hold. Meant for a tmux session named ``<tag>-driver``.

    drive.py CAMPAIGN_DIR [--client-dir DIR] [--max-rounds N] [--services-wait-s S] [--wait-long-window]

Each round is one ``python -m friday_one run CAMPAIGN_DIR`` from the campaign's frozen tree, in a cleared environment.
What follows a round is read from its exit code and the campaign's own log:

- done (0): the driver ends.
- halted (4) or refused (2): the driver ends; an operator reads why (``python -m friday_one status``, then ``clear``).
- a stop an operator asked for (``python -m friday_one stop``): the driver ends.
- the services may not start (the card's margin, a port in use): waits ``--services-wait-s`` and tries again.
- the usage line: waits until the reset time of the window that holds, then tries again. A window longer than the
  five-hour one is not waited for unless ``--wait-long-window`` is given: the driver ends and says when it resets.
- anything else: the driver ends and says what the log holds.

A driver started while a machine or another driver runs the campaign ends at once (2) and writes nothing there.

The driver decides nothing about the experiment: it starts the same command again. It never edits a campaign file, a
ledger or a login directory, and it enables nothing. Ctrl-C asks the machine for a stop at its next boundary and waits.
"""

from __future__ import annotations

import argparse
import fcntl
import json
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import TextIO

HOME = Path.home()
ASPIRE = HOME / "Documents" / "RoboticAgent" / "ASPIRE-v1"
CLIENT_DIR = HOME / "friday-runs" / "claude-client" / "2.1.341" / "bin"
RESET_MARGIN_S = 180
SHORT_WINDOW = "five_hour"


def say(log: Path, text: str) -> None:
    line = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()) + " " + text
    print(line, flush=True)
    with open(log, "a", encoding="utf-8") as stream:
        stream.write(line + "\n")


def hold(path: Path, mode: str = "a") -> TextIO | None:
    """``path`` open and locked, for as long as the caller keeps it; None when another process holds its lock."""
    stream = open(path, mode, encoding="utf-8")  # noqa: SIM115 - the lock is the open file's
    try:
        fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        stream.close()
        return None
    return stream


def events_of(directory: Path, kind: str) -> list[dict]:
    """The events of one kind in the campaign's log, in order."""
    found = []
    events = directory / "events.jsonl"
    if events.is_file():
        for line in events.read_text(encoding="utf-8", errors="replace").split("\n"):  # a line ends at a newline alone
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if isinstance(event, dict) and event.get("kind") == kind:
                found.append(event)
    return found


def last_stop(directory: Path) -> dict:
    """The newest ``orchestrator_stopped`` of the campaign's log ({} when there is none)."""
    return ([{}] + events_of(directory, "orchestrator_stopped"))[-1]


MODEL_FAMILIES = ("opus", "sonnet", "haiku", "fable", "mythos")  # as friday_one.usage: a window named after a family is that family's own


def holding_windows(directory: Path, lines: dict, now: float, model: str | None = None) -> list[tuple[str, float | None]]:
    """The windows of the newest reading on file that are at or over their line and not yet reset: ``(kind, resets_at)``.
    A window named after another model family than ``model`` limits no session of the campaign and is left out."""
    watch = directory / "usage" / "watch.json"
    if not watch.is_file():
        return []
    try:
        reading = json.loads(watch.read_text(encoding="utf-8"))
    except ValueError:
        return []
    found = []
    raised = {window: event["line_pct"] for event in events_of(directory, "usage_line_raised") for window in event["windows"].items()}  # the newest last
    for kind, window in sorted((reading.get("windows") or {}).items()):
        named = [family for family in MODEL_FAMILIES if family in kind.lower()]
        if named and model and not any(family in model.lower() for family in named):
            continue
        resets = window.get("resets_at")
        if isinstance(resets, (int, float)) and now > resets + RESET_MARGIN_S:
            continue
        line = float(lines["hold_five_hour_pct"] if kind == SHORT_WINDOW else raised.get((kind, resets), lines["hold_seven_day_pct"]))
        utilization = window.get("utilization")
        if window.get("status") == "rejected" or (isinstance(utilization, (int, float)) and 100.0 * utilization >= line):
            found.append((kind, float(resets) if isinstance(resets, (int, float)) else None))
    return found


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("dir", type=Path)
    parser.add_argument("--client-dir", type=Path, default=CLIENT_DIR, help="the directory of the `claude` binary the sessions use")
    parser.add_argument("--max-rounds", type=int, default=60)
    parser.add_argument("--services-wait-s", type=float, default=600.0)
    parser.add_argument("--wait-long-window", action="store_true", help="also wait for a window longer than the five-hour one")
    arguments = parser.parse_args(argv)

    directory = arguments.dir.resolve()
    campaign = json.loads((directory / "campaign.json").read_text(encoding="utf-8"))
    tree = Path(campaign["tree"])
    log = directory / "driver.log"
    python = ASPIRE / ".venv-libero" / "bin" / "python"
    if not (arguments.client_dir / "claude").is_file():
        print(f"no client at {arguments.client_dir / 'claude'}", file=sys.stderr)
        return 2
    if (directory / "machine.lock").is_file():  # there from the campaign's first start on
        machine = hold(directory / "machine.lock", "r+")
        if machine is None:
            print(f"a machine runs this campaign: this driver starts and writes nothing ({directory})", file=sys.stderr)
            return 2
        machine.close()  # the machine of each round takes it
    mine = hold(log)  # as long as this driver lives; what it says is appended through files of its own
    if mine is None:
        print(f"a driver runs this campaign: this one starts and writes nothing ({directory})", file=sys.stderr)
        return 2
    environment = {
        "HOME": str(HOME),
        "PATH": f"{arguments.client_dir}:/usr/bin:/bin",
        "CUDA_VISIBLE_DEVICES": "",
        "LIBERO_CONFIG_PATH": str(ASPIRE / ".libero"),
        "MUJOCO_GL": "egl",
        "TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD": "1",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONPATH": str(tree / "src"),
    }
    command = ["nice", "-n", "10", str(python), "-B", "-m", "friday_one"]
    child: subprocess.Popen | None = None
    asked = {"stop": False}

    def on_signal(_number: int, _frame: object) -> None:
        if not asked["stop"]:
            asked["stop"] = True
            say(log, "signal: asking the machine for a stop at its next boundary")
            subprocess.run([*command, "stop", str(directory), "--by", "driver (signal)"], env=environment, cwd=str(tree), check=False)

    signal.signal(signal.SIGINT, on_signal)
    signal.signal(signal.SIGTERM, on_signal)

    def rest(seconds: float) -> bool:
        """Wait, in short steps; False when a stop was asked for meanwhile."""
        until = time.time() + seconds
        while time.time() < until:
            if asked["stop"]:
                return False
            time.sleep(min(5.0, max(0.0, until - time.time())))
        return not asked["stop"]

    for round_number in range(1, arguments.max_rounds + 1):
        say(log, f"round {round_number}: run")
        child = subprocess.Popen([*command, "run", str(directory)], env=environment, cwd=str(tree))
        code = child.wait()
        stop = last_stop(directory)
        reason = str(stop.get("reason") or "")
        say(log, f"round {round_number}: exit {code}, the log says: {reason or 'nothing'}" + (f" ({stop.get('why')})" if stop.get("why") else ""))
        if code == 0:
            return 0
        if code != 3 or asked["stop"] or reason in ("requested", "a stop was asked for"):
            return code
        if reason.startswith("services_hold"):
            say(log, f"waiting {arguments.services_wait_s:.0f} s for the services' margin")
            if not rest(arguments.services_wait_s):
                return 3
            continue
        now = time.time()
        holding = holding_windows(directory, campaign["usage"], now, campaign.get("model")) if reason.startswith("usage_hold") else []
        if holding:
            long_ones = [(kind, resets) for kind, resets in holding if kind != SHORT_WINDOW]
            if long_ones and not arguments.wait_long_window:
                told = ", ".join(f"{kind} (resets {time.strftime('%Y-%m-%dT%H:%MZ', time.gmtime(resets)) if resets else 'unknown'})" for kind, resets in long_ones)
                say(log, f"held at the usage line of a long window: {told}. The driver ends; run it again after the reset, or with --wait-long-window.")
                return 3
            resets = [value for _kind, value in holding if value is not None]
            if not resets:
                say(log, "held at the usage line and the reading names no reset time: the driver ends")
                return 3
            wait = max(60.0, max(resets) + RESET_MARGIN_S - now)
            say(log, f"held at the usage line ({', '.join(kind for kind, _ in holding)}): waiting {wait:.0f} s for the reset")
            if not rest(wait):
                return 3
            continue
        say(log, "stopped for a reason the driver does not wait for: it ends")
        return code
    say(log, f"{arguments.max_rounds} rounds used: the driver ends")
    return 3


if __name__ == "__main__":
    raise SystemExit(main())
