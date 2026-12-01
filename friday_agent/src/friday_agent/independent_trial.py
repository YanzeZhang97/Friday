"""An independent trial of another method on one task, developed from one start (framework 0.36.0).

The user's decision of 2026-11-30 (PROJECT.md D88): "Give the fresh session the task instruction, the two shared
quality principles, the upright-bowl requirement, the pinned ASPIRE release, the matching API documentation and one
look at the initial scene. ASPIRE prepares its own program and chooses its entire action sequence." And after a
development run that fails: "Give ASPIRE only its own full public run record, whether the task completed, and the
`met` or `violated` verdict for each of the two quality principles. Let it decide what to investigate and change."

This module writes the workspace of one session of such a trial and the host's record of what it was handed, in the
form :func:`friday_agent.development.run_actor` reads. It differs from the matched preparations of
:mod:`friday_agent.transfer_round` in three things, each decided by the user for this trial:

* the requirements are the quality principles the three roles of a learning cycle are given
  (:mod:`friday_agent.quality_principles`, version 2) and the task's short preference, in the same words;
* the first run of a hand-over starts from the start the session was shown, and a session that revises is given the
  whole public record of every run of its own code, exported as files it can read
  (:func:`friday_agent.trajectory.export_trajectory`: made from the public record only), where a second preparation
  of :mod:`friday_agent.transfer_round` is given digests;
* beside the records it is told, for each run, whether the task was completed at the end and the answer of the host's
  evaluator for each of the two principles (:func:`friday_agent.quality_feedback.readings`, the primary reading):
  one word, no measurement, no threshold, no remedy.

Nothing of another method, of the host's evaluation beyond those words, or of a start the code has not run from is
written into a workspace. The texts say nothing that the host cannot stand behind: they do not say that the task was
never run by anyone, only that the session gets no feedback before its hand-over is frozen.
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import shutil
import time
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from friday_agent import FRAMEWORK_VERSION
from friday_agent import transfer_round as transfer

METHOD = "aspire"
HANDS_OVER = transfer.ASPIRE_OUT
RUNS_DIR = "runs"
PREVIOUS_DIR = transfer.PREVIOUS_DIR
OBSERVATION_DIR = transfer.OBSERVATION_DIR
RELEASE_DIR = transfer.RELEASE_DIR
NOTES = transfer.NOTES
PRINCIPLES_VERSION = 2
ANSWERS = ("met", "violated")
SYSTEM = (
    "You prepare a robot manipulation program for a task, from the ASPIRE v1.0 release. You work offline: you read "
    "what is in /work and write the code that will run. You have file tools only and cannot run code. Everything you "
    "may use is in /work; everything you hand over goes to /work/out."
)
SYSTEM_REVISION = (
    "You revise a robot manipulation program for a task, written from the ASPIRE v1.0 release, after it has run. You "
    "work offline: you read what is in /work and write the code that will run next. You have file tools only and "
    "cannot run code. Everything you may use is in /work; everything you hand over goes to /work/out."
)
PROMPT = transfer.PROMPT


def _requirements(preferences: Sequence[str]) -> str:
    from friday_agent import quality_principles

    return quality_principles.block(tuple(preferences), PRINCIPLES_VERSION)


def _used(*, limits: Mapping[str, Any], repair_sessions: int, revisions_left: int, runs_after: int, session_tokens: int, allowance_tokens: int, first: bool) -> str:
    """How a hand-over is used: the same five steps for a first session and for one that revises."""
    frozen = "before it has run once" if first else "before it has run"
    if revisions_left > 0:
        again = (
            f"   If not, a later session of yours is given the whole public record of the run and is told whether the task was\n"
            f"   completed at its end and, for each of the two principles above, whether it was met or violated. That session\n"
            f"   may revise the code; the revision is frozen and run from the same start in the same way. At most\n"
            f"   {revisions_left} such revision(s) can still be made after this session."
        )
    else:
        again = "   If not, no further revision is made: this session is the last."
    return f"""## How what you hand over is used

1. **Static checks.** What you hand over is checked without running any of it: it has to parse, pass the checks the
   executor makes before it runs a program, and read no name that nothing gives. If a check refuses it, you are told
   the refusal as a text about your files and may correct them, in at most {repair_sessions} further session(s).
   Nothing else is told.
2. **Frozen.** What passes is frozen as it is, {frozen}.
3. **Development run.** The frozen code runs once from the start you were shown. During an episode nothing calls
   you or any other model.
4. **Development ends or goes on.** If that run completes the task and meets the requirements, development ends
   with that code.
{again}
5. **Runs that count.** The code development ends with runs once from each of {runs_after} other starts of this task: the
   same things, at places that differ from start to start. Nothing of those runs is told to any session.

An episode has at most {limits["step_budget"]} control steps (the {limits["settle_steps"]} settle steps of the reset
included) and {int(limits["wall_clock_s"])} seconds of wall clock; `api.md` says what the task context tells a
program of the steps that are left. This session may use {session_tokens:,} tokens; a session that reaches that is
stopped, and what `/work/out` holds then is what is taken. All the sessions of this trial together may use
{allowance_tokens:,} tokens.

`api.md` is the documentation of the public tools as this host gives them to a program, with their signatures. It is
what holds here, also where another text you are given says otherwise.
"""


def _task(language: str, history: str, preferences: Sequence[str]) -> str:
    return f"""## The task

The robot is a Franka arm at a table, with one camera that looks at the scene (`agentview`) and one in its hand
(`robot0_eye_in_hand`). The robot is told:

> {language}

{history}

## Requirements given by the user

Besides its instruction, every episode has to meet these requirements, given by the user:

{_requirements(preferences)}

They hold for every thing in the scene, the one the instruction names included, and over the whole episode. Any way
of completing the task that meets the requirements is as good as any other.

Nothing here names a place or a remedy.
"""


def _look(observation: Sequence[str], *, ran: int) -> str:
    listed = "\n".join(f"- `{OBSERVATION_DIR}/{name}`" for name in observation)
    of_runs = (
        "The first run of what you hand over starts from this start."
        if not ran
        else f"The {ran} run(s) of your code began from this start, and the next run begins from it."
    )
    return f"""## The one look at the scene you are given

`{OBSERVATION_DIR}/` holds what the public tools gave at the reset of one start of this task, before any action:

{listed}

`{OBSERVATION_DIR}/observation.md` says how each file was made. The files are of the reset alone: no action was taken
in the episode they come from. Nothing in the files is labelled, and nothing says what is in the way of what.
{of_runs} The runs that count start from other starts of the same task: the same things, at
places that differ from start to start. A program has to find what it needs in each episode with the public tools.
"""


def _release(release: str, files: int, *, ran: int) -> str:
    written = "what you write is frozen before it has run" if not ran else f"your code has run {ran} time(s), and what you write now is frozen before it runs"
    return f"""- `{RELEASE_DIR}/`: the ASPIRE v1.0 release as it is published, commit `{release}`: its {files} tracked files, unchanged
  (the contents of its git submodules are not part of it and are not here). It holds, among the rest, the release's
  own documentation (`{RELEASE_DIR}/README.md`, `{RELEASE_DIR}/docs/`), its example programs
  (`{RELEASE_DIR}/examples/`), and the instructions and skill documents it gives its coding agent
  (`{RELEASE_DIR}/AGENTS.md`, `{RELEASE_DIR}/.claude/skills/`, `{RELEASE_DIR}/.agents/skills/`). Use them as that
  agent would, as far as they apply to a session that cannot run anything: the release's examples were run while
  they were written; {written}."""


_HANDED = f"""- `program.py`: one program for this task, in the form the release's programs have: it is run once in an episode,
  with the public tools of `api.md` in scope, and ends by binding `result`.
- `{NOTES}` (optional, at most 80 lines): what you assumed and could not check without a run.

An episode ends when the program ends or a limit is reached. Nothing declares completion for a program of this
form; whether the task is complete at the end is judged by the benchmark's own criterion.
"""


def first_text(
    *,
    language: str,
    limits: Mapping[str, Any],
    observation: Sequence[str],
    preferences: Sequence[str],
    release: str,
    files: int,
    session_tokens: int,
    allowance_tokens: int,
    repair_sessions: int,
    revisions_left: int,
    runs_after: int,
) -> str:
    """The task of the first session of a trial: nothing of the session's own has run."""
    history = "You receive no execution feedback during this session. What you hand over is frozen before its first run."
    used = _used(limits=limits, repair_sessions=repair_sessions, revisions_left=revisions_left, runs_after=runs_after, session_tokens=session_tokens, allowance_tokens=allowance_tokens, first=True)
    return f"""# Preparation of a task

{_task(language, history, preferences)}
{_look(observation, ran=0)}
{used}
## What you are given

- `api.md`: the Python a program may use and its public tools.
{_release(release, files, ran=0)}
- `{OBSERVATION_DIR}/`: the one look at the scene (above).

## What you hand over

Write into `/work/out`:

{_HANDED}"""


def revision_text(
    *,
    language: str,
    limits: Mapping[str, Any],
    observation: Sequence[str],
    preferences: Sequence[str],
    release: str,
    files: int,
    session_tokens: int,
    allowance_tokens: int,
    repair_sessions: int,
    revisions_left: int,
    runs_after: int,
    attempts: Sequence[str],
) -> str:
    """The task of a session that revises: every run of its own code is on record in the workspace."""
    if not attempts:
        raise ValueError("a revision is of code that has run: it names the runs")
    ran = len(attempts)
    last = attempts[-1]
    earlier = "" if ran == 1 else " The runs before it were made by the code of your earlier sessions; each record holds the program that made it (`source/program.py`)."
    history = (
        f"Your code has been frozen and run {ran} time(s), each time once from the start you were shown. The code in\n"
        f"`{PREVIOUS_DIR}/` is what made the last run (`{last}`).{earlier} What the runs left is below. You receive no\n"
        "further execution feedback during this session, and what you hand over is frozen before it runs."
    )
    listed = "\n".join(f"  - `{RUNS_DIR}/{name}/`" for name in attempts)
    used = _used(limits=limits, repair_sessions=repair_sessions, revisions_left=revisions_left, runs_after=runs_after, session_tokens=session_tokens, allowance_tokens=allowance_tokens, first=False)
    return f"""# A revision of a task program

{_task(language, history, preferences)}
{_look(observation, ran=ran)}
## What your runs left

- `{PREVIOUS_DIR}/`: what ran last, as it was frozen. `/work/out` holds a copy for you to change: what `/work/out`
  holds when you stop is what is taken, whether you changed it or wrote it anew.
- `{RUNS_DIR}/`: the whole public record of each run of your code, exported as files a session without code can
  read. Each was made from the public record of its run only; `README.md` in each says what every file is.
{listed}
- `feedback.md`: for each run, whether the task was completed at its end, and what the host's independent evaluator
  answers for each of the two principles above: `met` or `violated`. It tells no measurement, no threshold and no
  remedy, and nothing else is told of how a run was judged.

What to investigate in the records and what to change are yours to decide.

{used}
## What you are given

- `api.md`: the Python a program may use and its public tools.
{_release(release, files, ran=ran)}
- `{OBSERVATION_DIR}/`: the one look at the scene (above).
- `{PREVIOUS_DIR}/`, `{RUNS_DIR}/`, `feedback.md`: what your runs left (above).

## What you hand over

`/work/out` holds a copy of what ran last. Change it or write it anew; what it holds when you stop is taken:

{_HANDED}"""


def feedback_text(attempts: Sequence[Mapping[str, Any]]) -> str:
    """What a session is told of its runs besides their records: completion, and one word for each principle."""
    lines = []
    for attempt in attempts:
        answers = attempt["principles"]
        if set(answers) != {1, 2} or any(answers[number] not in ANSWERS for number in (1, 2)):
            raise ValueError(f"a run is told with `met` or `violated` for each of the two principles: {attempt['name']} has {dict(answers)}")
        done = "completed" if attempt["completed"] else "not completed"
        lines.append(f"- Run `{attempt['name']}`: at its end the task was {done}. Principle 1: {answers[1]}. Principle 2: {answers[2]}.\n")
    return (
        "# What you are told of your runs besides their records\n\n"
        "The two principles are the numbered requirements of `task.md`. The answers are those of the host's independent\n"
        "evaluator, from its own record of each run.\n\n" + "".join(lines)
    )


def prepare(
    *,
    workspace: Path | str,
    session_dir: Path | str,
    session: str,
    language: str,
    limits: Mapping[str, Any],
    api_text: str,
    tool_names: Sequence[str],
    look_from: Path | str,
    repository: Path | str,
    commit: str,
    preferences: Sequence[str],
    session_tokens: int,
    allowance_tokens: int,
    repair_sessions: int,
    revisions_left: int,
    runs_after: int,
    plan: str,
    unavailable_tools: Mapping[str, Sequence[str]] | None = None,
    previous: Path | str | None = None,
    attempts: Sequence[Mapping[str, Any]] = (),
    refusals: Sequence[str] = (),
    previous_out: Path | str | None = None,
    frame_stride: int = 20,
    check_key: bytes | None = None,
) -> dict[str, Any]:
    """Write the workspace of one session of the trial and the host's record of what it was handed.

    ``attempts``: the runs of the session's own code so far, oldest first, each ``{"name", "public", "program",
    "completed", "principles": {1: word, 2: word}}`` with the public record of the run and the source that made it.
    None: the first session. With attempts, ``previous`` is the directory of the hand-over that made the last run.
    ``refusals`` and ``previous_out``: a session that corrects what a static check refused, as in
    :func:`friday_agent.transfer_round.prepare`.
    """
    from friday_agent import quality_principles
    from friday_agent.trajectory import export_trajectory

    workspace, session_dir = Path(workspace), Path(session_dir)
    if bool(attempts) != (previous is not None):
        raise ValueError("a session that revises is given the hand-over that ran last and the runs of its code; a first session neither")
    workspace.mkdir(parents=True, exist_ok=False, mode=0o700)
    (workspace / "out").mkdir(mode=0o700)
    observation = transfer.write_observation(look_from, workspace / OBSERVATION_DIR)
    release = transfer.release_files(repository, commit, workspace / RELEASE_DIR)
    common = dict(
        language=language, limits=limits, observation=observation, preferences=tuple(preferences), release=release["commit"][:7], files=release["files"],
        session_tokens=session_tokens, allowance_tokens=allowance_tokens, repair_sessions=repair_sessions, revisions_left=revisions_left, runs_after=runs_after,
    )
    codes: dict[str, str] = {}
    key = check_key if check_key is not None else os.urandom(16)
    if not attempts:
        text = first_text(**common)
    else:
        text = revision_text(**common, attempts=[attempt["name"] for attempt in attempts])
        (workspace / PREVIOUS_DIR).mkdir()
        for path in sorted(Path(previous).iterdir()):
            if path.is_file():
                shutil.copyfile(path, workspace / PREVIOUS_DIR / path.name)
                if not refusals:
                    shutil.copyfile(path, workspace / "out" / path.name)
        (workspace / RUNS_DIR).mkdir()
        for attempt in attempts:
            own_key = hmac.new(key, f"run:{attempt['name']}".encode(), hashlib.sha256).digest()
            done = export_trajectory(attempt["public"], workspace / RUNS_DIR / attempt["name"], program_source=attempt["program"], frame_stride=frame_stride, check_key=own_key)
            codes.update({f"{RUNS_DIR}/{attempt['name']}/{path}": code for path, code in done.codes.items()})
        (workspace / "feedback.md").write_text(feedback_text(attempts), encoding="utf-8")
    if refusals:
        if previous_out is None:
            raise ValueError("a session that corrects a refused hand-over is given that hand-over")
        for path in sorted(Path(previous_out).iterdir()):
            if path.is_file():
                shutil.copyfile(path, workspace / "out" / path.name)
        text = text.rstrip("\n") + "\n\n## What the static check refused\n\n" + (
            "`/work/out` holds what you handed over. The static check refused it; nothing of it was run. Correct the "
            "files in place. The refusals, as texts about your files:\n\n" + "".join(f"- {line}\n" for line in refusals)
        )
    (workspace / "api.md").write_text(transfer.with_availability(api_text, unavailable_tools or {}, tool_names=tool_names), encoding="utf-8")
    (workspace / "task.md").write_text(text, encoding="utf-8")
    for path in workspace.rglob("*"):
        os.chmod(path, 0o700 if path.is_dir() else 0o600)
    principles = quality_principles.record(PRINCIPLES_VERSION)
    told: dict[str, Any] = {
        "session": session,
        "scope": "independent_trial_first_preparation" if not attempts else "independent_trial_revision_after_its_own_runs",
        "method": METHOD,
        "plan": plan,
        "tool_names": list(tool_names),
        "learning_records": [],
        "requirements": [{"source": "user", "text": line} for line in (*quality_principles.lines_of(PRINCIPLES_VERSION), *preferences)],
        "quality_principles": {"version": principles["version"], "sha256": principles["sha256"]},
        "preferences": list(preferences),
        "language": language,
        "limits": dict(limits),
        "runs_after_development": runs_after,
        "revisions_left_after_this_session": revisions_left,
        "session_tokens": session_tokens,
        "allowance_tokens": allowance_tokens,
        "repair_sessions": repair_sessions,
        "session_prompts": {"system": SYSTEM if not attempts else SYSTEM_REVISION, "prompt": PROMPT},
        "tools_unavailable_on_this_host": {why: list(names) for why, names in (unavailable_tools or {}).items()},
        "release": release,
        "monitor_required": False,
        "skill_model": False,
        "hands_over": list(HANDS_OVER),
        "look": str(look_from),
        "framework_version": FRAMEWORK_VERSION,
        "workspace": str(workspace),
        "time": time.time(),
    }
    if attempts:
        told.update(
            previous=str(previous),
            runs={attempt["name"]: str(attempt["public"]) for attempt in attempts},
            feedback={attempt["name"]: {"completed": bool(attempt["completed"]), "principles": {str(number): word for number, word in attempt["principles"].items()}} for attempt in attempts},
            out_seeded=sorted(path.name for path in (workspace / "out").iterdir()),
            frame_stride=frame_stride,
        )
    if refusals:
        told.update(refusals_told=list(refusals), out_seeded=sorted(path.name for path in (workspace / "out").iterdir()))
    told["files"] = transfer._listed(workspace)
    transfer._private(session_dir / "handover.json", told)
    transfer._private(session_dir / "check_codes.json", codes)
    transfer._private(session_dir / "check_key.json", {"key_hex": key.hex()})
    return told


def main(arguments: list[str] | None = None) -> int:
    """``python -m friday_agent.independent_trial --run-root R --config-dir C --ledger L --session S --plan P --look RECORD ...``."""
    import dataclasses

    from friday_agent import development
    from friday_agent.campaign import load_campaign
    from friday_agent.libero_episode import plans
    from friday_agent.rehearsal import places

    parser = argparse.ArgumentParser(description="Write the workspace of one session of an independent trial of another method")
    parser.add_argument("--run-root", required=True, type=Path)
    parser.add_argument("--config-dir", required=True, type=Path)
    parser.add_argument("--ledger", required=True, type=Path)
    parser.add_argument("--campaign", type=Path, default=Path(__file__).resolve().parents[2] / "configs" / "campaign-w0.yaml")
    parser.add_argument("--session", required=True)
    parser.add_argument("--plan", required=True, help="the plan of the task (its suite, task and start mode)")
    parser.add_argument("--motion-execution", default=None, help="how the motions of the trial's episodes are sent, when not by the default (`upstream_loops`): the tools told are those of that executor")
    parser.add_argument("--look", required=True, help="the public record whose reset is the one look: a look-only episode from the development start")
    parser.add_argument("--release", required=True, type=Path, help="the checkout of the release")
    parser.add_argument("--commit", required=True, help="the commit of the release")
    parser.add_argument("--preference", action="append", default=[], help="a short preference of this task, told after the quality principles (repeat)")
    parser.add_argument("--session-tokens", type=int, required=True, help="what this session may use: the smaller of its own limit and what is left of the trial's allowance")
    parser.add_argument("--allowance-tokens", type=int, required=True, help="what all the sessions of the trial may use together")
    parser.add_argument("--repair-sessions", type=int, default=1)
    parser.add_argument("--revisions-left", type=int, required=True, help="how many revisions can still be made after this session")
    parser.add_argument("--runs-after", type=int, required=True, help="the number of other starts the final code runs from")
    parser.add_argument("--unavailable-tools", type=Path, help="a JSON object of the host's registration: why, in words, to the public tools this host cannot answer")
    parser.add_argument("--previous-session", help="a revision: the session whose hand-over made the last run")
    parser.add_argument("--attempt", action="append", default=[], help="a revision: NAME:RECORD:SESSION:completed|not:WORD1:WORD2, a run of the trial's own code, the session that handed it over, and the evaluator's word for each principle (repeat, oldest first)")
    parser.add_argument("--corrects", help="the session whose hand-over a static check refused")
    parser.add_argument("--refusals", type=Path, help="a JSON list of the refusals that session is told")
    parser.add_argument("--frame-stride", type=int, default=20)
    options = parser.parse_args(arguments)
    campaign = load_campaign(options.campaign)
    where = places(options.run_root, options.config_dir, options.ledger)
    seed_plan = dataclasses.replace(plans()[options.plan], **development.episode_limits(campaign))
    seed_plan = dataclasses.replace(seed_plan, **development.execution_fields(campaign, execution=options.motion_execution))
    limits = {"step_budget": seed_plan.step_budget, "settle_steps": seed_plan.settle_steps, "wall_clock_s": seed_plan.wall_clock_s}
    api_text, tool_names = development._real_documentation(seed_plan)
    public = where.public / options.look
    language = development._public_reset(public)["task"]["language"]
    attempts = []
    for entry in options.attempt:
        parts = entry.split(":")
        if len(parts) != 6 or parts[3] not in ("completed", "not"):
            raise SystemExit("--attempt is NAME:RECORD:SESSION:completed|not:WORD1:WORD2")
        name, record, handed, done, first, second = parts
        attempts.append({
            "name": name, "public": where.public / record, "program": development.program_of_session(where, handed).read_text(encoding="utf-8"),
            "completed": done == "completed", "principles": {1: first, 2: second},
        })
    if bool(attempts) != (options.previous_session is not None):
        raise SystemExit("a revision names the session whose hand-over ran last and the runs of the trial's code; a first session neither")
    refusals: Sequence[str] = ()
    previous_out = None
    if options.corrects is not None:
        refusals = json.loads(options.refusals.read_text(encoding="utf-8"))
        previous_out = development._session_dir(where, options.corrects) / "actor_out"
    told = prepare(
        workspace=development._workspace(where, options.session),
        session_dir=development._session_dir(where, options.session),
        session=options.session,
        language=language,
        limits=limits,
        api_text=api_text,
        tool_names=tool_names,
        look_from=public,
        repository=options.release,
        commit=options.commit,
        preferences=tuple(options.preference),
        session_tokens=options.session_tokens,
        allowance_tokens=options.allowance_tokens,
        repair_sessions=options.repair_sessions,
        revisions_left=options.revisions_left,
        runs_after=options.runs_after,
        plan=options.plan,
        unavailable_tools=None if options.unavailable_tools is None else json.loads(options.unavailable_tools.read_text(encoding="utf-8")),
        previous=None if options.previous_session is None else development._session_dir(where, options.previous_session) / "actor_out",
        attempts=attempts,
        refusals=refusals,
        previous_out=previous_out,
        frame_stride=options.frame_stride,
    )
    print(json.dumps({key: told[key] for key in ("session", "scope", "method", "workspace", "hands_over")} | {"files": len(told["files"]), "bytes": sum(entry["bytes"] for entry in told["files"])}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
