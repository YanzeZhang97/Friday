"""What a reviewer of a skill model and a fresh actor on another task are handed (framework 0.12.0).

The user's instruction of 2026-11-15, about 19:28 CST (PROJECT.md D54; in
full in docs/agents/agent-b.md, B-0078), items 3 and 7.

Item 3: the actor stays responsible for diagnosis and revisions, and a
lightweight offline responsibility is added, "invoked when useful", that
reviews a skill model and curates what can be used again. Its four checks
are the user's own words and are handed as they were given. It runs
nothing, it decides nothing, and it is not a session after every episode:
"The reviewer provides findings and validation requirements. Experiments
determine whether a revision works."

Item 7: a fresh actor on a nearby task "can receive the curated executable
skill package and interfaces, without the original whole-task solution or
debugging history", and what it "reused, parameterized, added, or rewrote"
is recorded apart.

Both texts here are FIRST VERSIONS, written with the mechanism; the operator
of the round revises the wording before a session is prepared with them.
They say what a session is given and what it hands over. They name no thing
of a scene, no cause of anything in a record and no way to solve a task.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from friday_agent.skill_model import MODEL_FILE

# The user's four checks, word for word (instruction of 2026-11-15, about 19:28 CST, item 3).
REVIEW_CHECKS = (
    "consistency between skill conditions, predicted effects, object bindings, and monitors",
    "which claims have execution evidence and which remain hypotheses",
    "whether a lesson should update an existing entry or become a new one",
    "what execution would test the proposed change",
)
# What a review hands over; with a curation, the directory of the package beside them.
REVIEW_FILES = ("review.md", "claims.json", "validation_requirements.md")
PACKAGE_DIR = "package"
# What a fresh actor hands over with its code in a session that is given a package: what became of the package
# first, then what it expects and what it would use again. It has no last program to diagnose or to change.
REUSE_RECORDS = ("reuse.md", "expected_outcomes.md", "lessons.md")
REUSE_HEADINGS = ("Reused as it is", "Parameterized", "Added", "Rewritten")

REVIEW_SYSTEM = (
    "You are the reviewer of a skill model of Friday, a robot manipulation agent. Another session wrote what "
    "you review. You have file tools only and cannot run code. You say what the hand-over and the public "
    "records in /work show and nothing that they do not show. Everything you may use is in /work; what you "
    "hand over goes to /work/out."
)
REVIEW_PROMPT = """Read /work/task.md first and follow it. The files it names are in /work.
When /work/out holds what the task asks for, stop.
"""


def _named(names: Sequence[str]) -> str:
    quoted = [f"`episodes/{name}/`" for name in names]
    return quoted[0] if len(quoted) == 1 else ", ".join(quoted[:-1]) + " and " + quoted[-1]


def review_text(*, language: str, session: str, episodes: Sequence[str], curate: bool, guides: Sequence[str] = ()) -> str:
    """FIRST VERSION. The task of a session that reviews what an actor handed over, and curates it when asked.

    ``session`` is the actor session whose hand-over is under
    ``handed_over/``; ``episodes`` are the names of the episodes whose
    digests are under ``evidence/``; ``guides`` are the guides to the
    interface that are in the workspace. With ``curate`` the session also
    selects the code that can be used again (``out/package/``): it names
    functions, and the host copies them from the hand-over as they are
    (:func:`friday_agent.skill_package.materialize_package`), so that a
    review writes no code and a selection cannot differ from what was
    handed over.
    """
    count = len(episodes)
    lines = [
        "# Review of a skill model" + (" and selection of what can be used again" if curate else ""),
        "",
        f'A robot arm was told: "{language}". Between episodes an actor read the public records of finished episodes',
        "and wrote a skill model for the task: skills that are represented apart, each with its candidates, its",
        "conditions, its predicted effects, its execution and its checks, and a monitor. A planner that is the same",
        "for every task searches over them at run time. During an episode no model was asked.",
        "",
        "You did not write any of it and you took no part in that work. You review it. You run nothing: you have file",
        "tools only, and nothing you write changes what was handed over or what ran.",
        "",
        "## What you are given",
        "",
        f"- `handed_over/`: what the actor handed over in session {session}: `program.py` (the functions), `{MODEL_FILE}`",
        "  (the declaration that names them), `monitor.py` and `monitor_spec.json`, and its documents.",
        f"- `evidence/index.md`: the {count} episode{'s' if count != 1 else ''} at a glance, one line each, made from the public records.",
        "  `evidence/<episode>.json` has the same episode step by step: the sequences the planner chose, each executed",
        "  skill with the verdict of every predicted effect, its deviations and how it was judged, the revisions, what",
        "  the monitor raised and asked for, and how the episode ended. Every entry names its control step.",
    ]
    known = {
        "skill_guide.md": "how a skill model is written and what the planner does with each part",
        "monitor_guide.md": "how a monitor is written and declared",
        "api.md": "the public tools a program has",
    }
    for name in guides:
        if name in known:
            lines.append(f"- `{name}`: {known[name]}. Look up what you need; do not read it whole.")
    lines += [
        "",
        "You are not told whether an episode counts as a success, and you are not told how an episode is judged against",
        "what the user requires. Do not guess either.",
        "",
        "## What to check",
        "",
        f"1. **{REVIEW_CHECKS[0][0].upper()}{REVIEW_CHECKS[0][1:]}.** Whether the parts speak of the same things in the same",
        "   way: every fact a condition reads is one `observe` returns or an effect predicts; an effect that another",
        "   skill's condition or the goal rests on predicts the fact that is read there; a role or a parameter of a",
        "   binding means the same in `candidates`, in the checks, in `predict` and in `execute`; what the monitor",
        "   watches and reports agrees with what the model represents.",
        f"2. **{REVIEW_CHECKS[1][0].upper()}{REVIEW_CHECKS[1][1:]}.** For every condition, every effect and every lesson: the",
        "   episodes and steps that show it, those that speak against it, and where it was never tried. A claim that",
        "   lists records which do not show it is told.",
        f"3. **{REVIEW_CHECKS[2][0].upper()}{REVIEW_CHECKS[2][1:]}.** For each lesson and each change the documents propose:",
        "   the entry of the model it belongs to (a condition, an effect, a check, a parameter), or that there is none",
        "   and it would be a new one; say which, and why.",
        f"4. **{REVIEW_CHECKS[3][0].upper()}{REVIEW_CHECKS[3][1:]}.** For each finding and each hypothesis: the run that would",
        "   show it right or wrong, and what the record of that run would hold in either case. You decide nothing about",
        "   which runs are made.",
        "",
        "## What to write",
        "",
        "Into `/work/out`:",
        "",
        "- `review.md`, at most 200 lines: the findings, the most important first. Each finding says what it is, where",
        "  it is (the file and the function or the entry), on what evidence (an episode and a step, or lines of the",
        "  hand-over), and whether the records show it (**verified**) or only agree with it (**hypothesis**).",
        '- `claims.json`: a list with one entry for each condition, each effect and each lesson: `{"claim": "<skill>.<name>"',
        '  or "lesson: <its first words>", "status": "evidence" | "hypothesis" | "contradicted", "for": ["<episode> step <n>", ...],',
        '  "against": [...], "not_tried": "<where>"}`.',
        "- `validation_requirements.md`: item 4, written so that someone who registers runs can use it.",
    ]
    if curate:
        lines += [
            f"- `{PACKAGE_DIR}/`: a selection of what could be used again for another task with this robot and these tools:",
            f'  - `package.json`: `{{"name": "<lower-case name>", "from_session": "{session}", "files": [{{"path": "<file>.py",',
            '    "select": ["<function>", ...]}, ...], "notes": "<text>"}`, the files in the order in which they are to be loaded.',
            "    Under `select` name functions of `handed_over/program.py`: those of the skills you select and the helpers",
            "    another program would call. **You write no code.** The host copies each function you name as it is, with",
            "    every function it reaches and every constant and piece of state it reads, in the order of the program. Do",
            "    not select what belongs to this task as a whole (its goal, the order of its steps, what it does at its",
            "    end), nor a function you would change: name that one in `review.md`.",
            "  - `README.md`: for each skill and each helper another program would call: what it does, how it is called",
            "    and what it returns, what it reads and changes of the shared state, which claims about it have evidence",
            "    and which are hypotheses, and what it was never tried on. No account of how this task was solved and no",
            "    history of what went wrong on the way.",
            f"  - optionally `{MODEL_FILE}`: the entries of the declaration that go with the selected skills, as they are.",
            "  What is copied is loaded in the order you give, before the program of whoever uses it, and nothing in it may",
            "  run by itself: no tool is called while a file is loaded. A function brings along everything it reaches:",
            "  one that reaches most of the program is not a selection.",
        ]
    lines += [
        "",
        "Experiments decide whether a revision works: what you write is input to them and not a verdict. Keep apart",
        "what the records show and what you suppose, and name the record for everything you call verified.",
        "",
    ]
    return "\n".join(lines)


def _package_lines(package_files: Sequence[str]) -> list[str]:
    """How a package runs with what a session hands over: the same lines for a fresh session and for a later one."""
    return [
        "- At run time the files of the package are loaded first, in the order given above, and your `program.py`",
        "  after them, as one source. Every function and constant of the package is then there under its name: you",
        "  do not copy what you reuse, you call it.",
        "- A function you define in `program.py` under the name of a function of the package replaces it, for your",
        "  code and for the code of the package that calls it. Define one again only when you mean to replace it.",
        f"- `{MODEL_FILE}` may name a function of the package as well as a function of your `program.py`.",
        "- The files under `package/` are not yours to change: what runs is the package as it was registered.",
    ]


def package_note(package_files: Sequence[str]) -> str:
    """FIRST VERSION. What a later session of an actor that was given a package is told of it, after the task of its scope."""
    listed = ", ".join(f"`package/{name}`" for name in package_files)
    lines = [
        "## The skill package",
        "",
        f"`package/` holds the skill package you were given before: `package/README.md` and the code in {listed}.",
        "",
        *_package_lines(package_files),
        "- The program that ran in an episode you are handed (`source/program.py` there) is that one source: the",
        "  package first, your `program.py` after the last line that starts with `# ---- Friday:`. What you hand",
        "  over is your `program.py` alone, as before.",
        "",
    ]
    return "\n".join(lines)


def completion_note() -> str:
    """What a later session of an actor that was given a package is told of the monitor and the end of an episode (0.13.1).

    The task of a first session with a package (:func:`reuse_text`) did not say, before framework 0.13.1, what
    the task of every other first session says: that the monitor judges whether the task is complete and is what
    declares it, and that the program has to keep sending control steps while the monitor looks. The first actor
    that was given a package handed over a monitor that never declares, and its episode ended undeclared with its
    own goal observed. This note states that part of the monitor's contract. It is the same for every task and
    names nothing of a scene; it is true whatever the first text said.
    """
    lines = [
        "## The monitor and the end of an episode",
        "",
        "A monitor is what declares an episode complete. It judges, during the episode and from the public",
        "observations only, whether the task is complete, and asks for `declare_done` when its evidence carries",
        "`supported` (`monitor_guide.md` says what follows a `declare_done`). An episode in which nothing declares",
        "ends when the program ends, and its completion is then not declared. `unknown` is a judgement: the monitor",
        "is not asked to claim that the task is complete; it is asked to be right when it does. A monitor is called",
        "only while the program sends control steps: the program has to keep sending control steps while the",
        "monitor needs to look, and keep in view what the monitor looks at.",
        "",
        "This holds for every session. If the task text of your first session did not say it, what your monitor did",
        "about completion then was a reading you were free to make; it is part of the task now.",
        "",
    ]
    return "\n".join(lines)


def digest_note() -> str:
    """FIRST VERSION. What a session is told of the compact evidence in its workspace, after the task of its scope."""
    lines = [
        "## The episodes at a glance",
        "",
        "`evidence/digest/index.md` has one line for each episode you are handed, and `evidence/digest/<episode>.json`",
        "the same episode step by step, each entry with its control step. They are made from the same public records",
        "as `episodes/` and restate them; they are a way in, and the detail is in `episodes/`.",
        "",
    ]
    return "\n".join(lines)


def reuse_text(
    *,
    language: str,
    episodes: Sequence[str],
    limits: Mapping[str, Any],
    package_files: Sequence[str],
    requirements: Sequence[str] = (),
    feedback: Sequence[str] = (),
    digest: bool = False,
    account: bool = False,
) -> str:
    """FIRST VERSION. The task of a fresh actor that is given a skill package for a task it has not worked on.

    It says what the session is given, how the package runs with what it
    hands over, and what it hands over; ``package_files`` are the sources of
    the package in the order in which they are loaded. It gives no reading
    of any record and no way to do the task. ``digest`` and ``account`` say
    that the compact evidence and the section of the guide on the model's
    own account are in the workspace.
    """
    one = len(episodes) == 1
    listed = ", ".join(f"`package/{name}`" for name in package_files)
    lines = [
        "# Development task for the actor",
        "",
        "The robot is a Franka arm at a table, with one camera that looks at the scene (`agentview`) and one in",
        f'its hand (`robot0_eye_in_hand`). It is told: "{language}".',
        "",
        "You have not worked on this task before. What you hand over now will be run, unchanged, from several starts",
        "of this task, among them starts that are in none of the records you are given. Where things stand in the",
        "scene differs from start to start. During an episode nothing calls you or any other model.",
        "",
        "## What you are given",
        "",
        "- `api.md`: the Python a program may use and its public tools, with their signatures and descriptions.",
        "- `skill_guide.md`: how a skill model is written, checked and run, with an example. A planner that is part of",
        "  the framework, the same for every task, is what runs it.",
        "- `monitor_guide.md`: how a monitor is written and declared. A monitor is required.",
        "- `package/`: a skill package. It holds code that was written for another task with this robot and these",
        "  tools and was selected to be used again. `package/README.md` says what each function does, how it is",
        f"  called and what is known of it. The code is in {listed}; you may read it. You are not given the program of",
        "  that other task, nor how it came about.",
        f"- {_named(episodes)}: the finished episode{'' if one else 's'} of this task, each exported from its public record. Read",
        "  `README.md` there first. `source/program.py` is the program that ran. The images are PNG files: your Read",
        "  tool shows them to you.",
    ]
    if digest:
        lines.append("- `evidence/digest/index.md` and `evidence/digest/<episode>.json`: the same episodes at a glance and step by step.")
    if feedback:
        lines.append("- `feedback.md`: what you are told of earlier episodes besides their records.")
    lines += [
        "",
        f"The limits of an episode: {limits['step_budget']} control steps, the {limits['settle_steps']} settle steps of the "
        f"reset included; {int(limits['wall_clock_s'] // 60)} minutes of wall clock; one run. The bounds of the planner are in",
        "`skill_guide.md`.",
        "",
        "## How the package runs with what you hand over",
        "",
        *_package_lines(package_files),
        "- What a function of the package does on this task is not known until it runs here: its README says what it",
        "  was tried on.",
        "",
    ]
    if requirements:
        single = len(requirements) == 1
        lines += [
            f"## {'A requirement' if single else 'Requirements'} given by the user",
            "",
            f"Besides the instruction, every episode has to meet {'this requirement' if single else 'these requirements'}, given by the user:",
            "",
            *(f"> {text}" for text in requirements),
            "",
            "Nothing here names a thing in the scene, a place or a remedy.",
            "",
        ]
    lines += [
        "## What to do",
        "",
        "1. Read the records of this task as evidence of what a start looks like, and the package as code you may use.",
        "   Decide what of the package you use as it is, what you call with arguments of your own, what you replace",
        "   and what you add. Nothing here says which.",
        f"2. Write the skill model of this task (`skill_guide.md`): `program.py` with your own functions and `{MODEL_FILE}`",
        "   with the declaration. The skills, their roles and parameters, their candidates, conditions, predicted",
        "   effects and checks are yours to decide. A claim that rests on what the package's README says of another",
        "   task says so in its scope: here it is a hypothesis until a run of this task shows it.",
        "3. Write the monitor (`monitor_guide.md`). It judges, during the episode and from the public observations",
        "   only, whether the task is complete, and it is what declares an episode complete (`declare_done`): an",
        "   episode in which nothing declares ends when the program ends, with its completion not declared.",
        "   `unknown` is a judgement: where the evidence does not carry `supported`, the monitor says `unknown`. It",
        "   is not asked to claim that the task is complete; it is asked to be right when it does. Make the program",
        "   and the monitor work together: a monitor is called only while the program sends control steps, so the",
        "   program has to keep sending control steps while the monitor needs to look, and keep in view what the",
        "   monitor looks at. The monitor is not told which skill is running. Checks for an effect on something else",
        "   in the scene that is not wanted are part of what you hand over.",
        "4. Write into `/work/out`, the files that run first:",
        "   - `program.py`: your functions and nothing that runs by itself: no tool is called while the file is",
        "     loaded. The planner is the only entry.",
        f"   - `{MODEL_FILE}`: the declaration. It is checked against the package and `program.py` together before an",
        "     episode, and a hand-over that is refused does not run.",
        "   - `monitor.py` and `monitor_spec.json`: required.",
        f"   - `reuse.md`: four parts under these headings, each apart: **{REUSE_HEADINGS[0]}** (functions of the package you",
        f"     use unchanged); **{REUSE_HEADINGS[1]}** (functions of the package you call with arguments or constants of your",
        f"     own choosing: which, with what, and why); **{REUSE_HEADINGS[2]}** (what you wrote that the package has not);",
        f"     **{REUSE_HEADINGS[3]}** (functions of the package you replaced, and why). One line for each function, with its",
        "     reason.",
        "   - `expected_outcomes.md`: what you expect when the model runs: which sequence you expect the planner to",
        "     choose from a start like those of the records and from starts that differ, what the record of that run",
        "     will show, and where you expect the model to fail. Write each expectation so that the record of the run",
        "     can show it right or wrong.",
        "   - `lessons.md`: what you learned in this session that you would use again, each as a rule with the",
        "     conditions under which it applies, the evidence it comes from and what would refute it.",
        "",
    ]
    if account:
        lines += [
            "`skill_guide.md`, section 11, describes a function your model may name to give its own account at the end of",
            "an episode. It is optional.",
            "",
        ]
    lines += [
        "The session is bounded in time and in what it may use. What is in `/work/out` when it ends is what is taken:",
        "have the files that run complete before you write the documents, and keep the documents short.",
        "",
        "In every document keep apart what the records show and what you suppose. Mark a statement **verified** when a",
        "record shows it, and name the record. Mark it **hypothesis** when the records agree with it and do not show",
        "it, and say what observation would confirm or refute it. You cannot run code in this session: how what you",
        "write now will behave is a hypothesis until a run shows it.",
        "",
        "You are not told whether an episode counts as a success, except for what `feedback.md` says when it is",
        "there, and nothing else in `/work` says it: do not guess it. Report what the record shows.",
    ]
    if requirements:
        lines.append("You are not told how an episode is judged against what the user requires either.")
    lines.append("")
    return "\n".join(lines)
