"""Stand-ins of the CPU acceptance of the loop: in the place of the simulator, the three services and the model. Host side, CPU.

Loaded by deploy/host/operate.py when FRIDAY_STANDIN names this file, and only then: the three launches of a campaign (`looks`,
`runs`, `session`) are answered here, from a fixture of recorded files (FRIDAY_STANDIN_FIXTURE; deploy/checks/make_loop_fixture.py)
and from a fixed script of hand-overs. Everything else of the walk is the real thing: the entry point, the host's steps, the
framework's own checks of every hand-over, the simulator's adapter behind a scene request, the ledger, the library.

What each stand-in is, and what it therefore does not show:

  look      the recorded look of the fixture under the name the host asked for. No reset, no rendering. Every start of every task
            is given the same picture, so nothing a session would see in a look is exercised.
  episode   a recorded run of the fixture under the name the driver planned, with the host's recorded evaluation of it: the run of
            the first program for a run of a program that is the fixture's first program, the run of the revision for any other.
            No program is executed, nothing is perceived or planned, and the evaluator scores nothing here.
  session   a hand-over written where a session of the model would leave one, by the role and the trigger the driver names. An
            Actor hands over the fixture's recorded programs (and, later, copies of them with a line added); a Proposer, a Curator
            and the session that chooses the next task hand over the fixed texts below, with the names of things read from the
            host's sheet of the task at run time. No model is asked, no token is used, and the ledger gets no entry of a session.

Every file a stand-in writes that the framework keeps says that it is one (`stand_in_for_a_simulator_run`,
`stand_in_for_a_model_session`). The texts are placeholders that say so; none of them is an example for a role, and nothing of
this file is in any role's materials.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
from pathlib import Path
from typing import Any

import places as P

FIXTURE = Path(os.environ.get("FRIDAY_STANDIN_FIXTURE") or "/nonexistent")
BY = "a stand-in of the CPU acceptance of the loop (deploy/checks/standin.py)"
SAID = "the stand-in text of the CPU acceptance"
SCRIPT = P.HOME / "standin.json"       # what the stand-ins did, in order: read by the acceptance


def note(kind: str, **told: Any) -> None:
    done = json.loads(SCRIPT.read_text(encoding="utf-8")) if SCRIPT.is_file() else []
    done.append({"n": len(done) + 1, "kind": kind, **told})
    SCRIPT.write_text(json.dumps(done, indent=1, default=str), encoding="utf-8")


def done_so_far(kind: str | None = None) -> list[dict[str, Any]]:
    done = json.loads(SCRIPT.read_text(encoding="utf-8")) if SCRIPT.is_file() else []
    return [item for item in done if kind is None or item["kind"] == kind]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def record_digest(public: Path) -> str:
    told = hashlib.sha256()
    for path in sorted(item for item in public.glob("*.jsonl") if item.is_file()):
        told.update(path.name.encode("utf-8") + b"\0" + path.read_bytes())
    return told.hexdigest()[:24]


def cycle_of(task: dict[str, Any]):
    from friday_agent.cycle_host import Cycle, world_from_file

    return Cycle(P.HOST / task["registration"], root=P.ROOT, config=P.CONFIG, ledger=P.LEDGER, tools=P.TOOLS, world=world_from_file(P.WORLD))


# ----------------------------------------------------------------------------------------- a look
def look(asked: dict[str, Any]) -> None:
    name = asked["name"]
    source = FIXTURE / "look"
    shutil.copytree(source / "public", P.PUBLIC / name)
    host = P.HOST / name
    host.mkdir()
    summary = json.loads((source / "host" / "summary.json").read_text(encoding="utf-8"))
    summary["stand_in_for_a_simulator_run"] = {"by": BY, "what": "the recorded look of the fixture: no reset and no rendering were made", "asked_for": {key: asked.get(key) for key in ("plan", "cases", "case")}}
    (host / "summary.json").write_text(json.dumps(summary), encoding="utf-8")
    for file in ("evaluation.json",):
        if (source / "host" / file).is_file():
            shutil.copyfile(source / "host" / file, host / file)
    note("look", name=name, case=asked.get("case"))


# ----------------------------------------------------------------------------------------- an episode
def episode(task: dict[str, Any], item: dict[str, Any]) -> None:
    from friday_agent import development

    cycle = cycle_of(task)
    name = item["name"]
    assembled = development.program_of_session(cycle.where(), item["session"])
    handed = cycle.out_dir(item["session"]) / "program.py"
    first = handed.is_file() and sha(handed) == sha(FIXTURE / "handed" / "first" / "program.py")
    which = "failed" if first else "passed"
    source = FIXTURE / "runs" / which
    host = P.HOST / name
    host.mkdir()
    summary = json.loads((source / "host" / "summary.json").read_text(encoding="utf-8"))
    summary["stand_in_for_a_simulator_run"] = {"by": BY, "replays": f"the fixture's recorded run `{which}`", "what": "no program was executed and nothing was scored: the record and the host's evaluation are the fixture's"}
    summary["invalid_reasons"], summary["valid"] = [], True
    summary["bundle_hash"] = item.get("expected_bundle_hash") or summary["bundle_hash"]
    summary["plan"]["name"] = name
    summary["plan"]["skill_model"] = str(cycle.dev / item["session"] / "assembled" / "skill_model.json")
    summary["plan"]["program"] = str(assembled)
    (host / "summary.json").write_text(json.dumps(summary), encoding="utf-8")
    for path in (source / "host").iterdir():
        if path.name != "summary.json":
            shutil.copyfile(path, host / path.name)
    shutil.copytree(source / "public", P.PUBLIC / name)
    cache = Path(cycle.reg()["export_cache"]) / "by-record"
    cache.mkdir(parents=True, exist_ok=True, mode=0o700)
    target = cache / record_digest(P.PUBLIC / name)
    if not target.exists():
        shutil.copytree(source / "export", target)       # the export a role's workspace is given, as the host once made it (without its frames)
    note("episode", name=name, replays=which, session=item["session"], case=item.get("case"), run_kind=item.get("kind"))


# ----------------------------------------------------------------------------------------- a session
def hand_over(cycle: Any, session: str, files: dict[str, Any], *, role: str, trigger: str | None, **noted: Any) -> None:
    out = cycle.out_dir(session)
    out.mkdir(parents=True, exist_ok=True)
    for name, value in files.items():
        target = out / name
        if isinstance(value, Path):
            if value.resolve() == target.resolve():
                continue
            if value.is_dir():
                if target.exists():
                    shutil.rmtree(target)
                shutil.copytree(value, target)
            else:
                shutil.copyfile(value, target)
        else:
            target.write_text(value if isinstance(value, str) else json.dumps(value, indent=1), encoding="utf-8")
    listed = [{"path": str(item.relative_to(out)), "sha256": sha(item), "bytes": item.stat().st_size} for item in sorted(out.rglob("*")) if item.is_file()]
    (cycle.dev / session / "session.json").write_text(json.dumps({"session": session, "stand_in_for_a_model_session": True, "by": BY, "role": role, "trigger": trigger, "handed_over": listed,
                                                                  "usage": {"input_tokens": 0, "cache_creation_input_tokens": 0, "output_tokens": 0, "cache_read_input_tokens": 0}}), encoding="utf-8")
    note("session", session=session, role=role, trigger=trigger, files=sorted(files), **{key: value for key, value in noted.items() if value is not None})


def fixture_program(which: str) -> dict[str, Path]:
    return {path.name: path for path in sorted((FIXTURE / "handed" / which).iterdir())}


def session(task: dict[str, Any] | None, waiting: dict[str, Any]) -> None:
    role, trigger, name = waiting["role"], waiting.get("trigger"), waiting["session"]
    if role == "choice":
        return choice(name)
    cycle = cycle_of(task)
    if role == "actor":
        files = actor(cycle, task, waiting)
    elif role == "proposer":
        files = proposer(cycle, task, waiting)
    elif role == "curator":
        files = curator(cycle, task, waiting)
    else:
        raise SystemExit(f"the stand-ins know no role `{role}`")
    hand_over(cycle, name, files, role=role, trigger=trigger, proposal=(files.get("proposal.json") or {}).get("means") if isinstance(files.get("proposal.json"), dict) else None)


def handed_runs(cycle: Any, session: str) -> list[str]:
    """The names the runs a session was given are handed by: the files of its workspace's `evidence/`."""
    listed = [Path(item["path"]) for item in cycle.handover(session).get("files") or ()]
    return sorted(path.stem for path in listed if path.parent.name == "evidence" and path.suffix == ".json")


def revision(cycle: Any, session: str, marker: int | None = None) -> dict[str, Any]:
    """The fixture's recorded revision, with what it says of its evidence named by the runs this session was given."""
    files: dict[str, Any] = dict(fixture_program("revised"))
    given = handed_runs(cycle, session)
    # The recorded revision names the run it was given by the name it had then (the run's name without the tag of its cycle).
    then = json.loads((FIXTURE / "manifest.json").read_text(encoding="utf-8"))["runs"]["failed"]["from_run"].split("-", 1)[1]
    files["expectations.json"] = files["expectations.json"].read_text(encoding="utf-8").replace(then, given[0])
    if marker is not None:      # a later revision is the same program with one line more, so that it is another version
        files["program.py"] = files["program.py"].read_text(encoding="utf-8") + f"\n\ndef standin_marker():\n    return {marker}\n"
    return files


def actor(cycle: Any, task: dict[str, Any], waiting: dict[str, Any]) -> dict[str, Any]:
    trigger, session = waiting.get("trigger"), waiting["session"]
    if trigger == "new_task":
        return dict(fixture_program("first"))
    revisions = len([item for item in done_so_far("session") if item["role"] == "actor" and item["trigger"] == "new_development_evidence"])
    return revision(cycle, session, marker=None if revisions == 0 else revisions)


def skills_of(cycle: Any) -> list[str]:
    """The names of the skills the frozen program of the task declares."""
    model = json.loads((cycle.out_dir(cycle.load()["part"]) / "skill_model.json").read_text(encoding="utf-8"))
    return [skill["name"] for skill in model["skills"]]


CLAIM = {"claim": f"{SAID}: a claim of the frozen code", "phase": "the whole task", "exercised_by": [], "situations": "none", "could_conceal": "nothing"}


def proposer(cycle: Any, task: dict[str, Any], waiting: dict[str, Any]) -> dict[str, Any]:
    from friday_agent import cycle_five

    trigger = waiting.get("trigger")
    state = cycle.load()
    if trigger == cycle_five.QUALIFICATION_TRIGGER:
        # What the session says of the look at each scene of its pair: the stand-in says that each shows its condition.
        pair = next(item for item in (state.get("pilot") or {}).get("pairs") or () if item["status"] in cycle_five.PAIR_STATES[:2])
        return {cycle_five.PAIR_FILE: {"scenes": {name: {"qualifies": True, "shows": f"{SAID}: the look at the scene `{name}` shows the condition stated for it"} for name in sorted(pair["scenes"])}}}
    asked = [item for item in done_so_far("session") if item["role"] == "proposer" and item.get("proposal") == "paired_test"]
    if asked:
        # The second question: the stand-in stops, so that the Curator is called.
        return {"proposal.json": {"decision": "stop", "means": "stop", "question": f"{SAID}: nothing further is asked", "evidence": [], "explanations": [f"{SAID}: the records answer what was asked"],
                                  "reason": f"{SAID}: no trial that may be asked for would tell something the records do not tell", "claims": [{**CLAIM, "about": "quality"}, {**CLAIM, "about": "generalization"}], "chosen": 1}}
    # The first question: a paired test of one development start as it is and of a scene the host makes from it by one relative
    # placement. The request is the one the acceptance found the simulator's adapter able to set up (`campaign scene`).
    request = json.loads((P.HOME / "standin-scene.json").read_text(encoding="utf-8"))
    native, made = "start-as-it-is", "one-thing-moved"
    records = sorted(cycle.task_records(state))
    names = (native, made)
    return {"proposal.json": {
        "decision": "trial", "means": cycle_five.PAIRED,
        "question": f"{SAID}: does the frozen code complete the task when one thing stands elsewhere at the start?", "evidence": records[-1:],
        "explanations": [f"{SAID}: the code reads the scene as it is", f"{SAID}: the code relies on where things stood in the runs on record"],
        "trials": [{"name": native, "start": request["start"], "kind": "control"}, {"name": made, "start": request["start"], "placements": [request["placement"]], "kind": "case"}],
        "expected": [{"trial": name, "if": number, "observable": f"{SAID}: under account {number} the record of `{name}` " + ("ends with the task completed" if number == 1 or name == native else "ends before the task is completed")}
                     for name in names for number in (1, 2)],
        "reason": f"{SAID}: no run on record began from such a scene",
        "claims": [{**CLAIM, "about": "quality"}, {**CLAIM, "about": "generalization"}], "chosen": 2,
        "assumption": f"{SAID}: the things stand where they stood in the runs on record",
        "predicts": [{"trial": name, "completed": True, "principle_1": "met", "principle_2": "met", "because": f"{SAID}: the code reads the scene"} for name in names],
        "exercises": skills_of(cycle)[:1],
        "pair": {"scenes": {"native": native, "constructed": made}, "differs": f"{SAID}: one thing is moved, and where it stands to its neighbour changes",
                 "condition": {native: f"{SAID}: the things stand as the benchmark set them", made: f"{SAID}: the one thing stands where the placement asks"},
                 "why": f"{SAID}: one changed relation answers the question", "supports": f"{SAID}: whether the code completes the task from both scenes, and nothing about leaving an action out"}}}


# The one thing the stand-in of the Curator shares: a file of two functions and no skill of the catalog. `standin_steady` calls a
# public tool once, so that a run of a program that calls it leaves a tool call with a function of the library on the call stack.
MODULE, FUNCTION, PURE = "standin_shared.py", "standin_steady", "standin_count"
MODULE_TEXT = (
    f"# {FUNCTION}(steps): reads the state of the robot once and returns the number of control steps asked, as a whole number.\n"
    f"def {FUNCTION}(steps):\n    get_robot_state()\n    return {PURE}(steps)\n\n\n"
    f"# {PURE}(steps): the number of control steps asked, as a whole number that is not negative. It calls no tool.\n"
    f"def {PURE}(steps):\n    return max(0, int(steps))\n"
)


def package_of(cycle: Any, session: str) -> Path:
    """The package a Curator's stand-in proposes: the published one with the file of the two functions added."""
    state = cycle.load()
    package = cycle.out_dir(session) / "package"
    package.parent.mkdir(parents=True, exist_ok=True)
    if package.exists():
        shutil.rmtree(package)
    shutil.copytree(cycle.published_dir(state), package)
    for path in package.rglob("*"):
        path.chmod(0o700 if path.is_dir() else 0o600)
    (package / MODULE).write_text(MODULE_TEXT, encoding="utf-8")
    manifest = json.loads((package / "package.json").read_text(encoding="utf-8"))
    listed = [entry["path"] if isinstance(entry, dict) else entry for entry in manifest["files"]]
    (package / "package.json").write_text(json.dumps({"schema": manifest["schema"], "name": manifest["name"], "files": [*[name for name in listed if name != MODULE], MODULE]}, indent=1) + "\n", encoding="utf-8")
    with open(package / "README.md", "a", encoding="utf-8") as readme:
        readme.write(f"\n## `{FUNCTION}` and `{PURE}` (`{MODULE}`)\n\nFunctions, no skills of the catalog: code of a task's own skill may call them. The comment above each says what it takes and returns.\n")
    return package


def curator(cycle: Any, task: dict[str, Any], waiting: dict[str, Any]) -> dict[str, Any]:
    session, state = waiting["session"], cycle.load()
    package = package_of(cycle, session)
    given = sorted(name for name, run in state["runs"].items() if run.get("valid"))
    local = list(cycle.handover(session).get("local_awaiting") or ())
    entry = {"skill": FUNCTION, "change": "added", "supporting_records": given[-1:], "expected_effect": f"{SAID}: the number of steps asked comes back", "tested_limits": f"{SAID}: none yet", "scope": f"{SAID}: one task",
             "status": "untested", "would_change": f"{SAID}: a run in which a copy loses what the part completed", "kind": "action",
             "returns": {"success": "the number of steps", "failure": "the number of steps", "uncertain": "the number of steps"}}
    candidate = {"name": "standin-steady", "kind": "operation", "when_needed": f"{SAID}: when a later task has to keep still before it lets go", "responsibility": f"{SAID}: the count before a release",
                 "caller_decides": f"{SAID}: how long", "records": given[-1:], "callable": FUNCTION}
    told = {
        "decision": "template", "summary": f"{SAID}: one function is put forward for a later task to take or leave; nothing is verified actively in this round.",
        "candidates": [candidate, {**candidate, "name": "standin-count", "kind": "check", "callable": PURE}], "ranking": [],
        "entries": [entry, {**entry, "skill": PURE, "kind": "check"}], "scopes": [],
        "considered": [{"task": item["task"], "skill": item["skill"], "disposition": "keep_local", "why": f"{SAID}: one task", "records": given[-1:], "ground": "insufficient_evidence", "lacking": f"{SAID}: a second task"} for item in local],
        "adaptations": [], "checks": [],
    }
    return {"curation.json": told, "package": package}


class _Places:
    """The two places of a session's hand-over, for a session that belongs to no cycle."""

    dev = P.HOST / "dev"

    @staticmethod
    def out_dir(session: str) -> Path:
        return P.HOST / "dev" / session / "actor_out"


def choice(session: str) -> None:
    """The session that chooses the next task: the stand-in takes the first task that is left, and names the second as the one it weighed."""
    from friday_agent import sequence

    made = sequence.Sequence(P.registration(), root=P.ROOT, config=P.CONFIG, ledger=P.LEDGER, tools=P.TOOLS, world=P.WORLD)
    left = [sequence.task_name(task["id"]) for task in made.left(made.load())]
    told = {"task": left[0], "alternatives": [{"task": left[1], "preserves": f"{SAID}: nothing in particular", "changes": f"{SAID}: nothing in particular", "why_not": f"{SAID}: the first task that is left is taken"}],
            "preserves": f"{SAID}: nothing in particular", "changes": f"{SAID}: nothing in particular", "reason": f"{SAID}: the first task that is left is taken, by no comparison"}
    hand_over(_Places, session, {sequence.CHOICE_FILE: told}, role="choice", trigger="next_task", chose=left[0])
