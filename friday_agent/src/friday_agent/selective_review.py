"""Which earlier decisions a Curator looks at again is its own choice, made by a fixed rule (framework 0.57.0).

The user's instruction of 2026-12-14, after the validation of framework 0.56.0: "Please implement and validate the
selective-review policy described in `docs/research/curator-selective-reconsideration.md`. [...] Give the Curator a
compact summary of new executions and a searchable archive of earlier decisions, including the reasons for those
decisions. Ask it to actively look for a reusable operation, state check, or planner-selectable action that the
current library does not yet express. A single observed execution, a concrete clue from another task, and a feasible
check that could disprove the connection are enough to justify a first look. When the budget permits, give a
plausible new hypothesis that first look. Keep the existing verification standard for admitting anything to the
library. Let the Curator choose the hypothesis and records itself. Keep candidate names, task pairs, and previous
outcomes out of its instructions. Zero nominations is a valid result."

What stood before (framework 0.56.0, :mod:`friday_agent.across_tasks`). A decision about a skill of a task's own was
open again whenever a skill of another task's own had been executed that it was not made on, and the session had to
answer for every such decision. The number of decisions to answer grows with every task, and so does the file that
sets every skill of every task side by side.

What a cycle does where its registration says so (:data:`TERM`, which goes with the term of 0.56.0):

- **What must be answered is what it was before 0.56.0**: a skill no decision is about, and a skill a decision is
  about whose own runs since show another ending or a revised part. A decision that only another task's execution
  speaks to is *optional* (:func:`friday_agent.learning_cycle.local_skills`, ``selective``): it awaits nothing.
- **The new evidence is told once, and the earlier decisions are an archive that can be searched** (:func:`write`):
  ``local_skills.md`` holds the skills that await a decision of this session; ``decisions/index.md`` one line for
  each decision on record, ``decisions/<task>.md`` each in full with its reason, what its declaration says, the
  functions of the library entered under it and where its code is, by lines; ``decisions/sizes.md`` the size of
  every file a look might read, as an estimate of tokens.
- **The session raises questions, and a fixed rule says which is looked at next** (:data:`SECTION`). A question
  ties one or several earlier decisions to an execution they were not made on. The rule orders the questions by
  priority, then by whether their purpose has had a look in this round, then by the least additional reading; a look
  is started only while its reading fits what the session has left after a reserve for the hand-over
  (:data:`RESERVE_TOKENS`). The session has file tools only, so it applies the rule itself; the host gives it what
  the rule counts with (the sizes, and ``balance.md``, which the launcher keeps while the session runs,
  :func:`friday_agent.roles.balance_text`) and reads afterwards how the looks went (:func:`account`).
- **A decision is given again only by a look that read something it was not made on** (:func:`refusals`,
  :func:`friday_agent.learning_cycle.considered_refusals`): an item of ``considered`` about an optional decision
  without a completed look is refused, and so is a look that cites no execution new to the decision. A decision that
  no look names stands as it is, with what it was made on, and is in the archive again next time.
- **What a decision is made on grows by what the look cited, and by nothing else** (:func:`given_again`): of the
  other tasks' own skills, the ones executed in the runs the look cites. What was shown to the session and not cited
  stays new to the decision.

The host compares no two skills, raises no question, names no pair and no candidate, and says nothing of what a look
should find. Nothing here changes what it takes for an entry to be verified. A cycle that does not name the term is
what it was.

Framework 0.58.0 (:mod:`friday_agent.look_evidence`, a term of its own that goes with this one) changes how a look
closes a question, and nothing of how one is opened or chosen: a look settles a question only on what it read of
every task the question concerns, a question that is not settled gives no decision again and is kept for a later
session, and a run counts as new to a decision only when the skill in question was executed in it. The functions
here take what that term needs as arguments (``evidence``, ``action``, ``settled_only``) and are what they were
without them.
"""

from __future__ import annotations

import ast
from collections.abc import Callable, Collection, Mapping, Sequence
from pathlib import Path
from typing import Any

from friday_agent import across_tasks

TERM = "selective_review"           # the key of a registration under which looking at an earlier decision again is the Curator's choice, by the fixed rule
FIELD = "reconsideration"           # of a hand-over: the questions the session raised and the looks it took
KEPT = "looks"                      # of a decision on record: the looks that gave it again, each with the runs it cited
LOOKED = "looked_at_again"          # why a skill awaits a decision in a session after the first of a round: a look of the first hand-over named its decision
ARCHIVE_DIR = "decisions"
INDEX_FILE = f"{ARCHIVE_DIR}/index.md"
SIZES_FILE = f"{ARCHIVE_DIR}/sizes.md"
BALANCE_FILE = "balance.md"
STEP = "reconsideration_recorded"   # of the record of a cycle: the questions and the looks of a hand-over, with the host's account of them
PURPOSES = ("discover", "reassess", "both")
PRIORITIES = ("high", "low")
STATUSES = ("completed", "interrupted")
WAYS = ("reading", "mandatory_review")
OUTCOMES = ("holds", "does_not_hold", "undetermined")
# Kept for writing the hand-over. The most a Curator session on record was charged from its first save below `/work/out` to its end is
# 526,703 tokens (the session of the validation of framework 0.56.0; the sessions of the five-task experiment before it: 130,750,
# 159,694 and 193,240), rounded up to the next 100,000.
RESERVE_TOKENS = 600_000
CHARACTERS_PER_TOKEN = 3            # an estimate for reading: the launcher counts shown text by the same number (:data:`friday_agent.roles.CHARACTERS_PER_TOKEN`)
MARK = "## What you may decide"
FORM_MARK = "  - `adaptations`: a list of"
# What the task of a cycle without the term says of `local_skills.md`, and what it says where the file holds the skills that await a decision.
LISTS = "`local_skills.md` lists them with\nthe runs in which each was executed and what the records show of it. These await a decision of this session:"
LISTS_NOW = ("`local_skills.md` lists the ones\nthat await a decision of this session, with the runs in which each was executed and what the records show of it; the\n"
             f"decisions made earlier are in `{ARCHIVE_DIR}/` (below). These await a decision of this session:")
RULE = (
    "among the questions not yet looked at whose reading fits what is free: high priority before low; then a question whose purpose has had no "
    "look in this round; then the least additional reading, as estimated tokens of the lines it names that were not read before"
)

SECTION = f"""## Earlier decisions, and what was executed since

Every decision an earlier session of yours made about a skill of a task's own is kept with its reason.
`{INDEX_FILE}` has one line for each, under an ID (`<task>/<skill>@<session>`), and `{ARCHIVE_DIR}/<task>.md` has
each in full: what the skill's declaration says it does and predicts, its runs, the functions of the library that were
entered while the planner executed it, your decision with its reason as you wrote it, what the decision was made on,
and where the skill's code is, by lines. `local_skills.md` holds what is new in this round. The files are made to be
searched: a word of a reason, the name of a function of the library, an effect or a condition that a declaration names
can be found with Grep over `{ARCHIVE_DIR}/`.

A decision was made on the runs there were. Runs since then may speak to it from another task and under another name,
and nothing in the records says so by itself. Two errors matter to the user: an operation that carries across tasks
is overlooked, or an entry of the library keeps being trusted outside the conditions under which it does what it
says. Whether you look at an earlier decision again is yours to choose, by the rule below. You are not asked to answer
for each of them. A decision you do not look at stands as it is, with what it was made on, and is in the archive
again next time.

Deal first with the skills that await a decision of this session, and with the comparison this text asks for. Then
look actively for what the library does not yet express: a reusable operation, a check of a state, or an action a
planner could select, that an execution of this round has in common with an earlier task. The names of skills and of
objects may differ, and the archive may lead you to a task that looks unlike this one. That two skills call the same
function of the library is by itself no finding. One execution on record, a concrete clue in another task (its
declaration, its code, or the reason of a decision about it) and a check you can afford that could show the connection
to be false are enough to justify a first look. Whether the connection holds in the other task is what the look finds
out: that it does not hold is a result.

**A question** ties one earlier decision, or several, to an execution they were not made on. It qualifies when you can
name two findings that are each plausible and would lead to different dispositions, and one of these holds:

- the execution challenges the reason of the earlier decision, or supplies evidence that reason said was missing;
- the execution and the earlier skill suggest a common operation, test of a state, or effect.

Its purpose is `discover` (something the library does not yet hold), `reassess` (an entry the library holds: an
execution challenges a concrete claim about its conditions, the effects it predicts, or the scope it is said to hold
for), or `both`. Its priority is `high` when it is backed by evidence in one of these two ways, and `low` otherwise:

- to discover: it is anchored in one actual execution, it names the other task whose declaration, code or earlier
  reason makes the likeness plausible, and it names a check you can afford that could disprove it (comparing two
  stretches of two runs, say, or testing whether what differs between the tasks can be a parameter);
- to reassess: it cites the execution that challenges the claim, and it names the comparison that would tell an error
  of scope from another cause.

**Which question is looked at next is fixed.** Among the questions not yet looked at whose reading fits what is free
(below): first those of high priority; among them first one whose purpose has had no look in this round; then the one
with the least additional reading, counted as the estimated tokens of the files and lines it names that you have not
read yet (`{SIZES_FILE}` gives the sizes). When both purposes have a question, each gets its first look before either
gets a second. A comparison you made while you dealt with the skills that await a decision counts as the look of a
question when it compared that behaviour in the code or in stretches of runs: record it as that question's look, made
by `mandatory_review`, and it needs no further reading. When a plausible question to discover something can be looked
at within what is free, one such question gets its first look, also when it is uncertain how the other task behaves.

**A look** reads what the question named and decides it: what the question supposed holds (the likeness, or the
challenge to the claim), it does not hold, or the records do not settle it. A look that finds it does not hold closes
the question for this round. Questions may come up while you look; they join the others. That no question qualifies is
a result as it stands: say what you searched.

**What is free.** `{BALANCE_FILE}` is kept by the host while you work: what this session has been charged so far, what
is left of its allowance, and how much of that is free for looks once {RESERVE_TOKENS:,} tokens are kept for writing
the hand-over. Read it before each look. A look whose reading does not fit what is free is not started: its question is
recorded as deferred, and the decisions it names stand as they are.

**What a look may conclude** is what any decision of yours may. Nothing here lowers what it takes for something to enter
the library: what you put forward after a look is a candidate like any other, ranked and checked like any other, and it
counts as reused only when the runs of its verification show it. For every earlier decision that a completed look
names, `considered` says what becomes of it: the same disposition, with why it stands beside what the look found, or
another. A look rests on at least one execution that the decisions it names were not made on, and names it (`cited`).
An earlier decision that no completed look names is left out of `considered`.

"""

FORM = f"""  - `{FIELD}`: `{{"questions": [...], "none": text}}`. `questions` lists every question you raised, looked at or not;
    it is empty when none qualified, and `none` then says in a sentence or two what you searched and why nothing
    qualified. Each question is `{{"id": a short name of your own, "purpose": one of {list(PURPOSES)}, "decisions": [IDs of
    `{INDEX_FILE}`; a question to reassess an entry may name none], "entry": the entry or function of the published
    library a question to reassess is about, else null,
    "executions": [the runs on record the question ties the decisions to, at least one], "asks": what is asked,
    "clue": to discover, what in the other task makes the likeness plausible and where it is, else null, "claim": to
    reassess, the claim of the entry that the execution challenges, else null, "check": the check that could disprove
    it, or the comparison that would tell an error of scope from another cause; null when you can name none,
    "findings": [{{"finding": text, "then": the disposition it would lead to}}, two of them or more, not all with the
    same disposition], "priority": one of {list(PRIORITIES)}, "reads": [{{"file": a file below `/work`, "from_line": n, "to_line":
    m}}] (what the look would read that you had not read; leave the lines out for a whole file; the list may be
    empty), "look": null for a question you did not look at, with `"deferred"` saying why, else `{{"order": 1 for the
    first look of this session, 2 for the next, and so on, "status": one of {list(STATUSES)}, "by": one of {list(WAYS)},
    "cited": [the runs the look rests on], "found": what it found, "outcome": one of {list(OUTCOMES)} (null when it was
    interrupted)}}`}}`. `outcome` is `holds` when what the question supposed turned out so (the likeness, or the
    challenge to the claim), `does_not_hold` when it did not, and `undetermined` when the records do not settle it.
    Every earlier decision that a completed look names has an item in `considered`, in the form every item there
    has; one that no completed look names has none. Where the knowledge of a skill is in an entry the published
    library holds already, because a decision that shared it stands or an earlier round put it there, `entry` of its
    item in `considered` names that entry: one your package leaves as it is need not be listed in `entries` for it,
    and such an item goes with `retain` as well. In a hand-over after the first of a round, `{FIELD}` stays as the
    first gave it and may be left out.
"""

HEAD = (
    "# The skills of the tasks' own: what is new", "",
    "Made from the public records, the host's record of the calls into the library and the parts you are given. A skill here is declared",
    "by the part of one task and is not shared. This file holds the skills that await a decision of this session: a skill that was executed",
    "in runs on record and that no decision is about, and a skill a decision is about whose own runs since show another ending or a revised",
    "part. For each: what its declaration says of it, its runs by how they ended, and the functions of the library the host recorded entries",
    f"into while the planner executed it. The decisions made earlier are in `{INDEX_FILE}`. The file compares nothing.", "",
)


def decision_id(task: str, skill: str, decision: Mapping[str, Any]) -> str:
    """The ID a decision on record is told under and named by: the task, the skill and the session that decided."""
    return f"{task}/{skill}@{decision.get('session')}"


def tokens(characters: int) -> int:
    """An estimate of the tokens of so many characters of text that is read."""
    return -(-int(characters) // CHARACTERS_PER_TOKEN)


def ids(listed: Sequence[Mapping[str, Any]]) -> dict[str, tuple[str, str]]:
    """By ID, the task and the skill of every decision on record among ``listed`` (:func:`friday_agent.learning_cycle.local_skills`)."""
    return {decision_id(item["task"], item["skill"], item["decision"]): (item["task"], item["skill"]) for item in listed if item.get("decision") is not None}


def with_looked(listed: Sequence[Mapping[str, Any]], kept: Mapping[str, Any] | None) -> list[dict[str, Any]]:
    """``listed`` for a session after the first of a round: a decision that a completed look of the first hand-over named awaits a decision again.

    ``kept``: the host's account of that hand-over (:func:`account`), or None in the first session of a round. The
    hand-over that closes a round says what becomes of every decision the round looked at, as it says of every skill
    that awaited one.
    """
    looked = (kept or {}).get("decisions") or {}
    told = []
    for item in listed:
        named = looked.get(f"{item['task']}/{item['skill']}")
        if item.get("optional") and named:
            item = {**{key: value for key, value in item.items() if key != "optional"}, "awaits": LOOKED,
                    "why": f"decided as `{item['decision'].get('disposition')}` in session {item['decision'].get('session')}; your first hand-over of this round looked at it again ("
                           + ", ".join(f"`{name}`" for name in named["questions"]) + f" of `{FIELD}`) and said what becomes of it: say it again, as it stands now"}
        told.append(dict(item))
    return told


# ------------------------------------------------------------------------------------------ what a session is given
def _functions(part: Path) -> dict[str, tuple[str, int, int]]:
    """By name, where each function of a part's code is defined: the file, its first line and its last. Empty for code that cannot be read."""
    found: dict[str, tuple[str, int, int]] = {}
    for path in sorted(Path(part).glob("*.py")):
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except (OSError, SyntaxError, ValueError):
            continue
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                first = min([node.lineno, *[decorator.lineno for decorator in node.decorator_list]])
                found.setdefault(node.name, (path.name, first, int(node.end_lineno or node.lineno)))
    return found


def _size(path: Path) -> tuple[int, int] | None:
    """The characters and the lines of a text file; None for one that cannot be read as text."""
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, ValueError):
        return None
    return len(text), text.count("\n") + (0 if text.endswith("\n") or not text else 1)


def _described(item: Mapping[str, Any], entry: Mapping[str, Any] | None, calls: Mapping[str, Any] | None, where: Mapping[str, tuple[str, int, int]] | None = None,
               sizes: Mapping[str, tuple[int, int]] | None = None) -> list[str]:
    """What the declaration says of a skill, its runs by how they ended, and the functions of the library entered under it, as lines of a list."""
    task = item["task"]
    lines = []
    if entry is None:
        lines.append(f"- The part of `{task}` that runs now declares no skill of this name (`tasks/{task}/part/skill_model.json`): the runs below are of an earlier part.")
    else:
        lines.append(f"- Declared in `tasks/{task}/part/skill_model.json`" + (f": {across_tasks._one_line(entry['does'])}" if isinstance(entry.get("does"), str) and entry["does"].strip() else "") + ".")
        for name, what in (("roles", "Roles"), ("parameters", "Parameters")):
            if isinstance(entry.get(name), Mapping) and entry[name]:
                lines.append(f"- {what}: " + "; ".join(f"`{key}`: {across_tasks._one_line(value, 160)}" for key, value in entry[name].items()) + ".")
        if across_tasks._claims(entry.get("conditions")):
            lines.append("- Conditions: " + across_tasks._claims(entry.get("conditions")) + ".")
        if across_tasks._claims(entry.get("effects")):
            lines.append("- Effects it predicts: " + across_tasks._claims(entry.get("effects")) + ".")
        named = []
        for key in ("candidates", "validate", "execute"):
            if not isinstance(entry.get(key), str):
                continue
            at = (where or {}).get(entry[key])
            size = None if at is None else (sizes or {}).get(f"tasks/{task}/part/{at[0]}")
            told = f"`{entry[key]}` ({key}"
            if at is not None:
                told += f"; `tasks/{task}/part/{at[0]}` lines {at[1]}-{at[2]}"
                if size is not None and size[1]:
                    told += f", about {tokens(size[0] * (at[2] - at[1] + 1) / size[1]):,} tokens"
            named.append(told + ")")
        if named:
            lines.append("- Its functions in the part: " + ", ".join(named) + ".")
    lines += [f"- `{ending}` in {len(runs)} run(s): " + ", ".join(f"`{run}`" for run in runs) + "." for ending, runs in sorted(item["endings"].items())]
    if calls is not None:
        if not calls["runs"]:
            lines.append("- None of its runs has the host's record of calls: which functions of the library were entered under it is not on record.")
        elif calls["functions"]:
            lines.append(f"- Functions of the library entered while the planner executed it, of {calls['runs']} run(s) with the host's record of calls (`shared_calls.md`): "
                         + ", ".join(f"`{name}` in {count}" for name, count in sorted(calls["functions"].items())) + ".")
        else:
            lines.append(f"- No function of the library was entered while the planner executed it, in {calls['runs']} run(s) with the host's record of calls.")
    return lines


def _row(item: Mapping[str, Any], entry: Mapping[str, Any]) -> tuple[str, str, str]:
    does = across_tasks._one_line(entry.get("does"), 160).replace("|", "/") if entry.get("does") else "(not declared by the part that runs now)"
    effects = ", ".join(f"`{effect.get('name')}`" for effect in entry.get("effects") or () if isinstance(effect, Mapping)) or "-"
    ran = ", ".join(f"`{ending}` in {len(runs)}" for ending, runs in sorted(item["endings"].items()))
    return does, effects, ran


def _conditions(entry: Mapping[str, Any]) -> str:
    """The names of the conditions a declaration states, for a cell of a table (framework 0.58.0)."""
    return ", ".join(f"`{condition.get('name')}`" for condition in entry.get("conditions") or () if isinstance(condition, Mapping)) or "-"


def _since(item: Mapping[str, Any]) -> str:
    """In a few words, what was recorded of other tasks since a decision that it was not made on."""
    news = item.get("since") or ()
    if not news:
        return "nothing"
    return f"{len(news)} skill(s) of {len({new['task'] for new in news})} other task(s)"


def new_text(listed: Sequence[Mapping[str, Any]], *, declarations: Mapping[str, Mapping[str, Mapping[str, Any]]], entered: Mapping[tuple[str, str], Mapping[str, Any]] | None = None,
             where: Mapping[str, Mapping[str, tuple[str, int, int]]] | None = None, sizes: Mapping[str, tuple[int, int]] | None = None, conditions: bool = False) -> str:
    """``local_skills.md`` of a cycle that names the term: the skills that await a decision of the session, and nothing of the others but where they are.

    ``conditions`` (framework 0.58.0): the table names the conditions a declaration states beside the effects it predicts.
    """
    waiting = [item for item in listed if item.get("awaits")]
    lines = list(HEAD)
    if not waiting:
        lines += ["No skill of a task's own awaits a decision of this session.", ""]
        return "\n".join(lines)
    lines += ["| task | skill | what its declaration says it does | " + ("the conditions it states | " if conditions else "") + "the effects it predicts | executed | decided |",
              "|---|---|---|---|---|---|" + ("---|" if conditions else "")]
    for item in waiting:
        does, effects, ran = _row(item, (declarations.get(item["task"]) or {}).get(item["skill"]) or {})
        decision = item.get("decision")
        decided = "no" if decision is None else f"`{decision.get('disposition')}` (session {decision.get('session')}), open again"
        stated = f"{_conditions((declarations.get(item['task']) or {}).get(item['skill']) or {})} | " if conditions else ""
        lines.append(f"| `{item['task']}` | `{item['skill']}` | {does} | {stated}{effects} | {ran} | {decided} |")
    lines.append("")
    for item in waiting:
        task, skill = item["task"], item["skill"]
        lines += [f"## task `{task}`, skill `{skill}`", ""]
        lines += _described(item, (declarations.get(task) or {}).get(skill), None if entered is None else entered.get((task, skill)), (where or {}).get(task), sizes)
        decision = item.get("decision")
        if decision is None:
            lines.append("- No decision about sharing it is on record.")
        else:
            lines.append(f"- Decided in session {decision.get('session')}: `{decision.get('disposition')}`" + (f", into the entry `{decision['entry']}`" if decision.get("entry") else "")
                         + f" (`{decision_id(task, skill, decision)}` in `{ARCHIVE_DIR}/{task}.md`, with its reason).")
        lines += [f"- It awaits a decision of this session: {item['why']}.", ""]
    return "\n".join(lines)


def archive(listed: Sequence[Mapping[str, Any]], *, declarations: Mapping[str, Mapping[str, Mapping[str, Any]]], entered: Mapping[tuple[str, str], Mapping[str, Any]] | None = None,
            languages: Mapping[str, str] | None = None, where: Mapping[str, Mapping[str, tuple[str, int, int]]] | None = None, sizes: Mapping[str, tuple[int, int]] | None = None,
            conditions: bool = False, questions: Mapping[tuple[str, str], Sequence[str]] | None = None) -> dict[str, str]:
    """The archive of the decisions on record, as files by their path in a workspace: the index and one file for each task that has a decision.

    Every line is copied or counted from what the session is given already. A decision is told with what it was made
    on and with how much of the other tasks was recorded since, as counts: which of it matters is not said.

    Framework 0.58.0 (:mod:`friday_agent.look_evidence`). ``conditions``: the index names the conditions a declaration
    states beside the effects it predicts. ``questions``: by task and skill, the keys of the questions on record that
    no look settled and that name a decision about it; each such decision says so, in the index and in full.
    """
    decided = [item for item in listed if item.get("decision") is not None]
    lines = [
        "# Earlier decisions about the skills of the tasks' own", "",
        "One line for each decision on record. The ID names the task, the skill and the session that decided. `" + ARCHIVE_DIR + "/<task>.md` holds each in full:",
        "what the skill's declaration says, its runs, the functions of the library entered under it, the decision with its reason as it was written,",
        "what it was made on, and where the skill's code is, by lines. \"Recorded since\" counts the skills of other tasks' own that were executed in",
        "runs on record and that the decision was not made on; the ones of this round are in `local_skills.md`. A run `r` of a task `t` is on record",
        "as `tasks/t/records/r.json`, with what it did step by step below `tasks/t/trajectories/r/`. The file compares nothing: it does not say",
        "which of these skills do alike.", "",
    ]
    if not decided:
        lines += ["No decision is on record yet.", ""]
        return {INDEX_FILE: "\n".join(lines)}
    lines += ["| ID | the task | what its declaration says it does | " + ("the conditions it states | " if conditions else "")
              + "the effects it predicts | functions of the library entered | decided | recorded since | this session |",
              "|---|---|---|---|---|---|---|---|" + ("---|" if conditions else "")]
    files: dict[str, list[str]] = {}
    for item in decided:
        task, skill, decision = item["task"], item["skill"], item["decision"]
        name = decision_id(task, skill, decision)
        entry = (declarations.get(task) or {}).get(skill)
        does, effects, _ = _row(item, entry or {})
        calls = None if entered is None else entered.get((task, skill))
        functions = "-" if not calls or not calls["functions"] else ", ".join(f"`{function}`" for function in sorted(calls["functions"]))
        said = f"`{decision.get('disposition')}`" + (f" into `{decision['entry']}`" if decision.get("entry") else "")
        now = "awaits a decision (`local_skills.md`)" if item.get("awaits") else "yours to look at again" if item.get("optional") else "nothing new to it"
        open_now = list((questions or {}).get((task, skill)) or ())
        if open_now:
            now += "; named by the open question" + ("s " if len(open_now) > 1 else " ") + ", ".join(f"`{key}`" for key in open_now)
        language = across_tasks._one_line((languages or {}).get(task) or "", 80).replace("|", "/")
        stated = f"{_conditions(entry or {})} | " if conditions else ""
        lines.append(f"| `{name}` | {language} | {does} | {stated}{effects} | {functions} | {said} | {_since(item)} | {now} |")
        below = files.setdefault(task, [f"# Decisions about the skills of task `{task}`'s own", ""] + ([f'The robot is told "{(languages or {})[task]}".', ""] if (languages or {}).get(task) else []))
        below += [f"## `{name}`", ""]
        below += _described(item, entry, calls, (where or {}).get(task), sizes)
        below.append(f"- Decided in session {decision.get('session')}: `{decision.get('disposition')}`" + (f", into the entry `{decision['entry']}`" if decision.get("entry") else "") + f". {decision.get('why') or ''}".rstrip())
        made_on = decision.get(across_tasks.FIELD)
        if made_on is None:
            below.append("- No record was kept of what that decision was made on of the other tasks.")
        else:
            below.append(f"- It was made on {len(decision.get('records') or ())} run(s) of the skill, and on the skills of other tasks' own that had been executed then: "
                         + (", ".join(f"`{key}`" for key in sorted(made_on)) if made_on else "none") + ".")
        for look in decision.get(KEPT) or ():
            below.append(f"- Looked at again in session {look.get('session')} (" + ", ".join(f"`{question}`" for question in look.get("questions") or ()) + "), on "
                         + ", ".join(f"`{run}`" for run in look.get("cited") or ()) + ".")
        news = item.get("since") or ()
        if news:
            first, other = [new for new in news if new["first"]], [new for new in news if not new["first"]]
            if first:
                below.append("- Executed in runs on record since, and not among what that decision was made on: " + across_tasks._named(first) + ".")
            for new in other:
                shown = ([f"ended as {', '.join(f'`{ending}`' for ending in new['endings'])}, which the runs of that decision did not show"] if new["endings"] else []) + (["ran under a revised part"] if new["parts"] else [])
                below.append(f"- Since that decision task `{new['task']}`, skill `{new['skill']}` " + " and ".join(shown) + ".")
        else:
            below.append("- Nothing of another task's own was recorded since that the decision was not made on.")
        below.append("- " + ("It awaits a decision of this session (`local_skills.md`)." if item.get("awaits") else
                             "Whether you look at it again is yours to choose." if item.get("optional") else "Nothing new speaks to it in this round."))
        if open_now:
            below.append("- A question that no look settled names this decision: " + ", ".join(f"`{key}`" for key in open_now) + f" (`{ARCHIVE_DIR}/questions.md`).")
        below.append("")
    lines.append("")
    return {INDEX_FILE: "\n".join(lines), **{f"{ARCHIVE_DIR}/{task}.md": "\n".join(below) for task, below in files.items()}}


def sizes_of(workspace: Path) -> dict[str, tuple[int, int]]:
    """By path in a workspace, the characters and the lines of every text a look might read: the parts, the library, the digests, the timelines and indexes of the runs, and the files at the top."""
    workspace = Path(workspace)
    found: dict[str, tuple[int, int]] = {}
    patterns = ("*.md", "library/*", "tasks/*/part/*", "tasks/*/earlier/*/*", "tasks/*/records/*", "tasks/*/feedback.md",
                "tasks/*/trajectories/*/timeline.md", "tasks/*/trajectories/*/INDEX.md", "tasks/*/trajectories/*/digest.md",
                "verification/*.md", "verification/records/*", "verification/trajectories/*/timeline.md", "verification/trajectories/*/INDEX.md", "verification/trajectories/*/digest.md")
    for pattern in patterns:
        for path in sorted(workspace.glob(pattern)):
            if path.is_file():
                size = _size(path)
                if size is not None:
                    found[str(path.relative_to(workspace))] = size
    return found


def sizes_text(sizes: Mapping[str, tuple[int, int]]) -> str:
    """``decisions/sizes.md``: the size of every file a look might read, with the estimate of tokens the rule counts with."""
    lines = [
        "# The sizes of what a look might read", "",
        f"For each file: its lines, and an estimate of the tokens it takes to read whole (its characters by {CHARACTERS_PER_TOKEN}). A stretch of lines",
        "takes its share. `episode/steps.csv`, `trace/` and `media/` of a run are not listed: count a stretch of them by the lines you read.", "",
        "| file | lines | tokens, estimated |", "|---|---|---|",
    ]
    lines += [f"| `{path}` | {size[1]:,} | {tokens(size[0]):,} |" for path, size in sorted(sizes.items())]
    lines.append("")
    return "\n".join(lines)


def write(workspace: Path | str, *, listed: Sequence[Mapping[str, Any]], declarations: Mapping[str, Mapping[str, Mapping[str, Any]]], entered: Mapping[tuple[str, str], Mapping[str, Any]] | None,
          languages: Mapping[str, str], allowance_tokens: int, evidence: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Write what the term gives a session into its workspace, once the parts and the runs are there; returns what the host keeps of it.

    ``local_skills.md`` is replaced by the skills that await a decision; the archive, the sizes and the file of the
    balance as it stands before the first message are written.

    ``evidence`` (framework 0.58.0, :mod:`friday_agent.look_evidence`; None where the registration does not say so):
    ``{"questions": the questions on record}``. The questions no look settled are written beside the archive, each
    decision one of them names says so, the tables name the conditions a declaration states, and the sizes of the
    files of a task are counted together, with one file for each task.
    """
    from friday_agent import roles

    workspace = Path(workspace)
    where = {task: _functions(workspace / "tasks" / task / "part") for task in declarations}
    sizes = sizes_of(workspace)
    more: dict[str, Any] = {}
    if evidence is not None:
        from friday_agent import look_evidence

        more = {"conditions": True}
    (workspace / "local_skills.md").write_text(new_text(listed, declarations=declarations, entered=entered, where=where, sizes=sizes, **more), encoding="utf-8")
    files = archive(listed, declarations=declarations, entered=entered, languages=languages, where=where, sizes=sizes,
                    **({**more, "questions": look_evidence.open_by_skill(evidence.get("questions"))} if evidence is not None else {}))
    if evidence is not None:
        files.update(look_evidence.questions_files(evidence.get("questions")))
        (workspace / look_evidence.QUESTIONS_DIR).mkdir(parents=True, exist_ok=True)
    (workspace / ARCHIVE_DIR).mkdir(exist_ok=True)
    for path, text in files.items():
        (workspace / path).write_text(text, encoding="utf-8")
    (workspace / BALANCE_FILE).write_text(roles.balance_text(allowance=allowance_tokens, charged=0, reserve=RESERVE_TOKENS), encoding="utf-8")
    # The sizes are told last, with the files written just now among them.
    told_sizes = {**sizes, **{path: size for path in ("local_skills.md", *files) if (size := _size(workspace / path)) is not None}}
    of_sizes = [SIZES_FILE]
    if evidence is None:
        (workspace / SIZES_FILE).write_text(sizes_text(told_sizes), encoding="utf-8")
    else:
        (workspace / look_evidence.SIZES_DIR).mkdir(exist_ok=True)
        for path, text in look_evidence.sizes_files(told_sizes).items():
            (workspace / path).write_text(text, encoding="utf-8")
            of_sizes = sorted({*of_sizes, path})
    return {
        "archive": sorted(ids(listed)), "optional": sorted(decision_id(item["task"], item["skill"], item["decision"]) for item in listed if item.get("optional")),
        "files": sorted(["local_skills.md", BALANCE_FILE, *of_sizes, *files]), "reserve_tokens": RESERVE_TOKENS,
        "balance": {"file": BALANCE_FILE, "reserve_tokens": RESERVE_TOKENS, "allowance_tokens": int(allowance_tokens)},
        **({"evidence": {"questions_open": sorted(look_evidence.open_questions(evidence.get("questions")))}} if evidence is not None else {}),
    }


def curator_text(text: str) -> str:
    """A Curator's task with what the term adds: the section on the earlier decisions before what it may decide, and the form of the questions with the hand-over."""
    for mark, what in ((MARK, "the heading of what a Curator may decide"), (FORM_MARK, "the adaptations of a hand-over")):
        if text.count(mark) != 1:
            raise ValueError(f"a cycle whose Curator chooses which earlier decisions it looks at again tells it before {what}, which the text holds {text.count(mark)} times")
    if SECTION.splitlines()[0] in text or across_tasks.TOLD.splitlines()[0] in text or text.count(LISTS) > 1:
        raise ValueError("a cycle whose Curator chooses which earlier decisions it looks at again tells it once, and does not tell it that every such decision is open")
    return text.replace(LISTS, LISTS_NOW).replace(MARK, SECTION + MARK).replace(FORM_MARK, FORM + FORM_MARK)


# ------------------------------------------------------------------------------------------------- the hand-over
def _text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _purposes(question: Mapping[str, Any]) -> tuple[str, ...]:
    return PURPOSES[:2] if question.get("purpose") == "both" else (question.get("purpose"),)


def new_to(item: Mapping[str, Any], run: str, traces: Mapping[str, Mapping[str, Any]], *, action: tuple[str, str] | None = None, strict: bool = False) -> bool:
    """Whether ``run`` shows an execution that the decision of ``item`` was not made on.

    Of another task: a skill of that task's own that was executed in the run and that the decision had not seen, or
    had seen without the ending the run shows or the part the run was made with (:func:`friday_agent.across_tasks.since`).
    Of the decision's own task: a run that is not among the runs of the skill the decision was made on.

    ``strict`` (framework 0.58.0, :mod:`friday_agent.look_evidence`): the run counts only when the skill in question
    was executed in it. Of the decision's own task that is the skill the decision is about: until then any run of the
    task that the decision was not made on counted, also one in which that skill never ran. Of another task it is
    the skill the question is about (``action``, a task and a skill), where the question names one: until then any
    skill of that task's own that was new to the decision counted.
    """
    from friday_agent import learning_cycle

    told = traces.get(run)
    if told is None or item.get("decision") is None:
        return False
    if told["task"] == item["task"]:
        if run in (item["decision"].get("records") or ()):
            return False
        own = told["skills"].get(item["skill"]) or {}
        return not strict or (not own.get("available") and bool(own.get("executed")))
    news = {new["skill"]: new for new in item.get("since") or () if new["task"] == told["task"]}
    for skill, entry in told["skills"].items():
        if entry.get("available") or not entry.get("executed") or skill not in news:
            continue
        if strict and action is not None and (told["task"], skill) != tuple(action):
            continue
        new = news[skill]
        if new["first"] or learning_cycle.ending_of(entry) in new["endings"] or (told.get("part") is not None and told["part"] in new["parts"]):
            return True
    return False


def refusals(handed: Any, *, listed: Sequence[Mapping[str, Any]], records: Sequence[str], traces: Mapping[str, Mapping[str, Any]], frozen: Any = None, asked: bool = True,
             evidence: bool = False, facts: dict[str, Any] | None = None) -> list[str]:
    """Why the questions and looks of a hand-over cannot be taken, as texts about its file; empty when they can. Static.

    ``facts`` (framework 0.59.4; :func:`friday_agent.correction_account.asked`; the user, 2026-12-19): a mapping the caller
    keeps. The three refusals of the form that read several fields under one text (the ``findings`` of a question, its
    ``look``, and what a completed look says) put there what each field was asked and the form of what it holds, by the
    comparisons they refused on. What is refused is the same with it and without it.

    ``listed``: :func:`friday_agent.learning_cycle.local_skills` of the runs the session was given, with ``across``
    and ``selective``. ``frozen``: for a hand-over after the first of a round, the questions as the first gave them.
    ``asked``: whether the session's task told the questions at all (a session with no decision on record is told
    them as well: the list is empty).

    ``evidence`` (framework 0.58.0, :mod:`friday_agent.look_evidence`): only a look that settled its question gives a
    decision again, so only such a look is asked for a run that is new to the decisions it names, and a run is new
    only when the skill in question was executed in it. What the term asks beside this form is
    :func:`friday_agent.look_evidence.refusals`.

    What is refused is what the records cannot take: a question without the form the account is counted from, a
    decision or a run that is not on record, and a decision given again by a look that cites no execution new to
    it. What the session judged is not refused: whether a question is backed as its priority says, whether the
    entry it names is one of the library, whether the files it names exist, and in which order the looks were taken
    are counted and told by :func:`account`.
    """
    if not isinstance(handed, Mapping) or not asked:
        return []
    said = handed.get(FIELD)
    if frozen is not None:
        return [] if said is None or said == frozen else [f"`{FIELD}` stays as your first hand-over of this round gave it; it may be left out"]
    if not isinstance(said, Mapping) or not isinstance(said.get("questions"), list) or not all(isinstance(question, Mapping) for question in said["questions"]):
        return [f"`{FIELD}` is `{{\"questions\": [...], \"none\": text}}`: the questions you raised about earlier decisions, each a mapping; an empty list when none qualified"]
    questions = said["questions"]
    if not questions:
        return [] if _text(said.get("none")) else [f"`{FIELD}`: with no question, `none` says what you searched and why nothing qualified"]
    known = ids(listed)
    by_key = {(item["task"], item["skill"]): item for item in listed}
    found: list[str] = []
    seen: set[Any] = set()
    orders: list[Any] = []
    for index, question in enumerate(questions):
        name = f"`{FIELD}`, question {index + 1}" + (f" (`{question['id']}`)" if _text(question.get("id")) else "")
        if not _text(question.get("id")) or question["id"] in seen:
            found.append(f"{name}: `id` is a short name that no other question has")
        seen.add(question.get("id") if isinstance(question.get("id"), str) else None)
        if question.get("purpose") not in PURPOSES:
            found.append(f"{name}: `purpose` is one of {list(PURPOSES)}")
        if question.get("priority") not in PRIORITIES:
            found.append(f"{name}: `priority` is one of {list(PRIORITIES)}")
        named = question.get("decisions")
        about_entry = question.get("purpose") in ("reassess", "both") and _text(question.get("entry"))
        if not isinstance(named, list) or not all(isinstance(value, str) for value in named) or (not named and not about_entry):
            found.append(f"{name}: `decisions` lists IDs of `{INDEX_FILE}`, at least one; a question to reassess may name none when `entry` names the entry it is about")
            named = []
        found += [f"{name}: `decisions` names `{value}`, which is no ID of `{INDEX_FILE}`: one of {sorted(known)}" for value in named if value not in known]
        if question.get("entry") is not None and not _text(question.get("entry")):
            found.append(f"{name}: `entry` names an entry or a function of the published library, or is null")
        runs = question.get("executions")
        if not isinstance(runs, list) or not runs or not all(isinstance(run, str) for run in runs):
            found.append(f"{name}: `executions` names at least one run on record that the question ties the decisions to")
        else:
            found += [f"{name}: `executions` names `{run}`, which is no run you were given" for run in runs if run not in records]
        if not _text(question.get("asks")):
            found.append(f"{name}: `asks` is a text that says what is asked")
        findings = question.get("findings")
        if (not isinstance(findings, list) or len(findings) < 2 or not all(isinstance(one, Mapping) and _text(one.get("finding")) and _text(one.get("then")) for one in findings)
                or len({" ".join(one["then"].split()).lower() for one in findings}) < 2):
            found.append(f"{name}: `findings` names two findings or more, each with the disposition it would lead to (`then`), and not all lead to the same disposition")
            if facts is not None:
                from friday_agent import correction_account as told_fields

                def read_findings(question: Mapping[str, Any] = question, findings: Any = findings, at: str = f"{FIELD}.questions[{index}].findings") -> list[tuple[str, str, Any, bool]]:
                    read = [(at, "a list of two items or more", told_fields.held(question, "findings"), isinstance(findings, list) and len(findings) >= 2)]
                    if not isinstance(findings, list):
                        return read
                    in_form = True
                    for place, one in enumerate(findings):
                        if isinstance(one, Mapping) and _text(one.get("finding")) and _text(one.get("then")):
                            continue
                        in_form = False
                        read += [(f"{at}[{place}]", told_fields.OBJECT, one, False)] if not isinstance(one, Mapping) else [
                            (f"{at}[{place}].finding", told_fields.TEXT, told_fields.held(one, "finding"), _text(one.get("finding"))), (f"{at}[{place}].then", told_fields.TEXT, told_fields.held(one, "then"), _text(one.get("then")))]
                    if in_form and len(findings) >= 2:
                        read.append((f"{at}[*].then", "two different texts or more among the items", told_fields.Told(f"{len({' '.join(one['then'].split()).lower() for one in findings})} different among {len(findings)}"),
                                     len({" ".join(one["then"].split()).lower() for one in findings}) >= 2))
                    return read

                told_fields.asked(facts, found[-1], read_findings)
        for key in ("clue", "claim", "check"):
            if question.get(key) is not None and not _text(question.get(key)):
                found.append(f"{name}: `{key}` is a text that says something, or null")
        reads = question.get("reads")
        if not isinstance(reads, list) or not all(isinstance(span, Mapping) and _text(span.get("file")) for span in reads):
            found.append(f"{name}: `reads` is a list of `{{\"file\": ..., \"from_line\": n, \"to_line\": m}}`, the lines left out for a whole file; it may be empty")
        else:
            for span in reads:
                first, last = span.get("from_line"), span.get("to_line")
                if (first is None) != (last is None) or (first is not None and not (type(first) is int and type(last) is int and 1 <= first <= last)):
                    found.append(f"{name}: `reads` names `{span['file']}` with `from_line` and `to_line` as two line numbers, the first no greater than the second, or with neither")
        look = question.get("look")
        if look is None:
            continue
        if not isinstance(look, Mapping) or look.get("status") not in STATUSES or look.get("by") not in WAYS or type(look.get("order")) is not int or look["order"] < 1:
            found.append(f"{name}: `look` is null, or names its `order` (1 for the first look of the session), its `status`, one of {list(STATUSES)}, and `by`, one of {list(WAYS)}")
            if facts is not None:
                from friday_agent import correction_account as told_fields

                told_fields.asked(facts, found[-1], lambda look=look, at=f"{FIELD}.questions[{index}].look": [(at, "an object, or null", look, False)] if not isinstance(look, Mapping) else [
                    (f"{at}.order", "a whole number, 1 or more", told_fields.one_of(told_fields.held(look, "order")), type(look.get("order")) is int and look["order"] >= 1),
                    (f"{at}.status", f"one of {list(STATUSES)}", told_fields.one_of(told_fields.held(look, "status")), look.get("status") in STATUSES),
                    (f"{at}.by", f"one of {list(WAYS)}", told_fields.one_of(told_fields.held(look, "by")), look.get("by") in WAYS)])
            continue
        orders.append(look["order"])
        cited = look.get("cited")
        if not isinstance(cited, list) or not all(isinstance(run, str) for run in cited):
            found.append(f"{name}: `cited` of its look is a list of names of runs on record")
            continue
        found += [f"{name}: `cited` of its look names `{run}`, which is no run you were given" for run in cited if run not in records]
        if look["status"] != "completed":
            continue
        if look.get("outcome") not in OUTCOMES or not _text(look.get("found")):
            found.append(f"{name}: a completed look says what it `found` and its `outcome`, one of {list(OUTCOMES)}")
            if facts is not None:
                from friday_agent import correction_account as told_fields

                told_fields.asked(facts, found[-1], lambda look=look, at=f"{FIELD}.questions[{index}].look": [
                    (f"{at}.found", told_fields.TEXT, told_fields.held(look, "found"), _text(look.get("found"))),
                    (f"{at}.outcome", f"one of {list(OUTCOMES)}", told_fields.one_of(told_fields.held(look, "outcome")), look.get("outcome") in OUTCOMES)])
        if not cited:
            found.append(f"{name}: a completed look rests on at least one run on record, named in `cited`")
        if evidence and look.get("outcome") not in OUTCOMES[:2]:
            continue        # framework 0.58.0: a look that leaves its question open gives no decision again
        action = None
        if evidence:
            from friday_agent import look_evidence

            action = look_evidence.action_of(question)
            if action is None or not any(told.get("task") == action[0] for told in traces.values()):
                continue        # the form of that term says what `action` names: nothing is counted for a question that names none
        for value in named:
            item = by_key.get(known.get(value, (None, None)))
            # A decision that awaits a decision of this session is answered whatever the look cites; one that does not is given again only on an execution new to it.
            if item is not None and item.get("optional") and cited and all(run in records for run in cited) and not any(new_to(item, run, traces, action=action, strict=evidence) for run in cited):
                found.append(f"{name}: its look gives the decision `{value}` again and cites no run with an execution that decision was not made on: "
                             f"`cited` names the execution the question ties it to, or the decision is left out of `decisions`"
                             + ("; a run counts when the skill in question was executed in it: the skill of `action`, or, in a run of the decision's own task, the skill the decision is about" if evidence else ""))
    if len(set(orders)) != len(orders):
        found.append(f"`{FIELD}`: the looks are numbered in the order they were taken, each `order` once")
    return found


def looked(handed: Any, listed: Sequence[Mapping[str, Any]], *, settled_only: bool = False) -> dict[tuple[str, str], dict[str, Any]]:
    """By task and skill, the decisions that the completed looks of a hand-over name: the questions that named each and the runs their looks cited.

    ``settled_only`` (framework 0.58.0, :mod:`friday_agent.look_evidence`): only the looks that settled their question
    count. One that said ``undetermined`` names its decisions without giving them again.
    """
    said = handed.get(FIELD) if isinstance(handed, Mapping) else None
    known = ids(listed)
    found: dict[tuple[str, str], dict[str, Any]] = {}
    for question in (said.get("questions") if isinstance(said, Mapping) and isinstance(said.get("questions"), list) else ()):
        look = question.get("look") if isinstance(question, Mapping) else None
        if not isinstance(look, Mapping) or look.get("status") != "completed" or not isinstance(question.get("decisions"), list):
            continue
        if settled_only and look.get("outcome") not in OUTCOMES[:2]:
            continue
        for value in question["decisions"]:
            if isinstance(value, str) and value in known:
                told = found.setdefault(known[value], {"id": value, "questions": [], "cited": []})
                told["questions"].append(question.get("id"))
                told["cited"] += [run for run in look.get("cited") or () if isinstance(run, str) and run not in told["cited"]]
    return found


def _place(workspace: Path | str, name: str) -> Path | None:
    """The file of a workspace that a hand-over names, by its path below ``/work`` or from the workspace; None for what is no file of it."""
    workspace = Path(workspace).resolve()
    relative = name.removeprefix("/work/").lstrip("/")
    path = (workspace / relative).resolve()
    return path if path.is_file() and workspace in path.parents else None


def _lines(workspace: Path | str | None, span: Mapping[str, Any]) -> tuple[str, list[int], float] | None:
    """Of a span of ``reads``: the file, the lines it covers and the characters of one line on average; None for what cannot be read."""
    if workspace is None:
        return None
    path = _place(workspace, str(span.get("file")))
    size = None if path is None else _size(path)
    if size is None or not size[1]:
        return None
    first, last = (span.get("from_line"), span.get("to_line")) if type(span.get("from_line")) is int and type(span.get("to_line")) is int else (1, size[1])
    return str(path), list(range(max(1, first), min(size[1], last) + 1)), size[0] / size[1]


def next_question(waiting: Sequence[Mapping[str, Any]], *, free: int | None, covered: Collection[str], cost: Callable[[Mapping[str, Any]], int]) -> Mapping[str, Any] | None:
    """The question the rule looks at next (:data:`RULE`), or None when the reading of none fits what is free.

    ``waiting``: the questions not yet looked at, in the order they were raised. ``free``: the tokens that are free
    for a look (what is left of the session's allowance less :data:`RESERVE_TOKENS`); None for no limit. ``covered``:
    the purposes that have had a look in this round. ``cost``: the additional reading of a question, as estimated
    tokens. Among the questions whose reading fits: high priority before low, then one whose purpose has had no
    look, then the least additional reading, then the one raised first.
    """
    best: tuple[tuple[int, int, int, int], Mapping[str, Any]] | None = None
    for index, question in enumerate(waiting):
        reading = int(cost(question))
        if free is not None and reading > free:
            continue
        key = (0 if question.get("priority") == "high" else 1, 0 if any(purpose not in covered for purpose in _purposes(question)) else 1, reading, index)
        if best is None or key < best[0]:
            best = (key, question)
    return None if best is None else best[1]


def backed(question: Mapping[str, Any]) -> bool:
    """Whether a question names what its high priority rests on: its check, and to discover its clue, or to reassess the claim the execution challenges."""
    return _text(question.get("check")) and any(_text(question.get({"discover": "clue", "reassess": "claim"}.get(purpose, ""))) for purpose in _purposes(question))


def account(handed: Mapping[str, Any], *, listed: Sequence[Mapping[str, Any]], traces: Mapping[str, Mapping[str, Any]], workspace: Path | str | None = None,
            entries: Collection[str] | None = None, evidence: Mapping[Any, Mapping[str, Any]] | None = None) -> dict[str, Any]:
    """The host's account of the questions and looks of a hand-over that was taken: what the rule counts with, and how the looks went against it.

    For every question: its purpose and priority, the decisions and executions it names, the reading its ``reads``
    come to (estimated tokens, the lines counted once that an earlier look had named), and its look. ``order``: the
    looks as they were taken, and as the rule orders the same questions when all of them are on the table from the
    start (:data:`RULE`); they may differ where a question came up while the session looked, which the hand-over
    does not say. ``decisions``: by ``task/skill``, the decisions that completed looks named. ``optional``: the
    decisions the session could look at again, by whether a completed look named them. ``notes``: where what the
    form shows differs from what the question says of itself (a high priority without its check and clue or claim,
    an entry the published library does not hold (``entries``), a file of ``reads`` that is none of the workspace,
    looks taken in another order than the rule gives). Nothing here is a refusal: the Curator judges, and the host
    counts.

    ``evidence`` (framework 0.58.0; None where the registration does not say so): by question,
    :func:`friday_agent.look_evidence.audit` of its look. Each question is then told with it, ``decisions`` holds
    the decisions that looks which settled their question named, a run is new to a decision only when the skill in
    question was executed in it, and ``counts`` tells the looks that settled apart from the ones that did not.
    """
    said = handed.get(FIELD) if isinstance(handed, Mapping) else None
    questions = [question for question in (said.get("questions") if isinstance(said, Mapping) and isinstance(said.get("questions"), list) else ()) if isinstance(question, Mapping)]
    known = ids(listed)
    by_key = {(item["task"], item["skill"]): item for item in listed}
    strict = evidence is not None
    spans = {question.get("id"): [told for span in question.get("reads") or () if isinstance(span, Mapping) and (told := _lines(workspace, span)) is not None] for question in questions}
    notes: list[str] = []
    said_of: dict[Any, dict[str, Any]] = {}
    for question in questions:
        name = question.get("id")
        missing = [] if workspace is None else [str(span.get("file")) for span in question.get("reads") or () if isinstance(span, Mapping) and _place(workspace, str(span.get("file"))) is None]
        known_entry = None if question.get("entry") is None or entries is None else question["entry"] in entries
        said_of[name] = {"backed_as_the_form_shows": backed(question), "entry_in_the_library": known_entry, "reads_not_found": missing}
        if question.get("priority") == "high" and not backed(question):
            notes.append(f"question `{name}` is of high priority and does not name its check with its clue or claim")
        if known_entry is False:
            notes.append(f"question `{name}` names the entry `{question['entry']}`, which the published library does not hold under that name")
        notes += [f"question `{name}` names `{file}` to read, which is no file of the workspace: its reading is not counted" for file in missing]

    def reading(name: Any, read: set[tuple[str, int]]) -> int:
        return tokens(sum(per_line for path, lines, per_line in spans[name] for line in dict.fromkeys(lines) if (path, line) not in read))

    def note(name: Any, read: set[tuple[str, int]]) -> None:
        read.update((path, line) for path, lines, _ in spans[name] for line in lines)

    taken = sorted((question for question in questions if isinstance(question.get("look"), Mapping)), key=lambda question: question["look"].get("order") or 0)
    read: set[tuple[str, int]] = set()
    told = []
    for question in taken:
        look = question["look"]
        cost = 0 if look.get("by") == "mandatory_review" else reading(question.get("id"), read)
        note(question.get("id"), read)
        act = None
        if strict:
            from friday_agent import look_evidence

            act = look_evidence.action_of(question)
        news = {value: sorted(run for run in look.get("cited") or () if new_to(by_key[known[value]], run, traces, action=act, strict=strict)) for value in question.get("decisions") or () if value in known}
        told.append({"id": question.get("id"), "purpose": question.get("purpose"), "priority": question.get("priority"), "decisions": list(question.get("decisions") or ()), "entry": question.get("entry"),
                     "executions": list(question.get("executions") or ()), "looked_at": True, "order": look.get("order"), "status": look.get("status"), "by": look.get("by"),
                     "outcome": look.get("outcome"), "cited": list(look.get("cited") or ()), "reading_tokens_estimated": cost, "cited_and_new_to": news, **said_of[question.get("id")],
                     **({"evidence": dict(evidence.get(question.get("id")) or {})} if strict else {})})
    for question in questions:
        if not isinstance(question.get("look"), Mapping):
            told.append({"id": question.get("id"), "purpose": question.get("purpose"), "priority": question.get("priority"), "decisions": list(question.get("decisions") or ()), "entry": question.get("entry"),
                         "executions": list(question.get("executions") or ()), "looked_at": False, "deferred": question.get("deferred"), "reading_tokens_estimated": reading(question.get("id"), read),
                         **said_of[question.get("id")], **({"evidence": dict(evidence.get(question.get("id")) or {})} if strict else {})})
    # The same questions as the rule orders them, with every one on the table from the start.
    left, covered, read, by_rule = sorted(taken, key=questions.index), set(), set(), []
    while left:
        chosen = next_question(left, free=None, covered=covered, cost=lambda question: 0 if question["look"].get("by") == "mandatory_review" else reading(question.get("id"), read))
        left.remove(chosen)
        by_rule.append(chosen.get("id"))
        if chosen["look"].get("status") == "completed":
            covered.update(_purposes(chosen))
        note(chosen.get("id"), read)
    if [question.get("id") for question in taken] != by_rule:
        notes.append("the looks were taken in another order than the rule gives for the same questions when all of them are on the table from the start")
    named = looked(handed, listed, settled_only=strict)
    optional = sorted(decision_id(item["task"], item["skill"], item["decision"]) for item in listed if item.get("optional"))
    looked_at = sorted(told_of["id"] for key_of, told_of in named.items() if by_key[key_of].get("optional"))
    return {
        "handed": said, "questions": told, "none": said.get("none") if isinstance(said, Mapping) else None,
        "order": {"as_taken": [question.get("id") for question in taken], "by_the_rule": by_rule, "agree": [question.get("id") for question in taken] == by_rule},
        "purposes_looked_at": sorted({purpose for question in taken if question["look"].get("status") == "completed" for purpose in _purposes(question) if purpose in PURPOSES[:2]}),
        "decisions": {f"{task}/{skill}": {**told_of, "optional": bool(by_key[(task, skill)].get("optional"))} for (task, skill), told_of in sorted(named.items())},
        "optional": {"could_be_looked_at": optional, "looked_at": looked_at, "not_looked_at": [name for name in optional if name not in looked_at]},
        "counts": {"questions": len(questions), "looks_completed": sum(1 for question in taken if question["look"].get("status") == "completed"),
                   "looks_interrupted": sum(1 for question in taken if question["look"].get("status") == "interrupted"), "not_looked_at": len(questions) - len(taken),
                   "looks_by_mandatory_review": sum(1 for question in taken if question["look"].get("by") == "mandatory_review"),
                   **({"looks_that_settled": sum(1 for question in taken if question["look"].get("status") == "completed" and question["look"].get("outcome") in OUTCOMES[:2]),
                       "looks_that_left_the_question_open": sum(1 for question in taken if not (question["look"].get("status") == "completed" and question["look"].get("outcome") in OUTCOMES[:2]))} if strict else {})},
        "notes": notes, "rule": RULE, "reserve_tokens": RESERVE_TOKENS,
    }


def given_again(before: Mapping[str, Any], record: Mapping[str, Any], *, look: Mapping[str, Any], session: str, cited: Sequence[Mapping[str, Any]], task: str) -> dict[str, Any]:
    """The record of a decision that a look gave again: what it is made on of the other tasks grows by what the look cited, and by nothing else.

    ``before``: the decision as it was read (:meth:`friday_agent.cycle_core.Cycle.decisions_read`). ``record``: the
    decision as the hand-over gives it now, without what it is made on of the other tasks. ``cited``:
    :func:`friday_agent.learning_cycle.local_skills` of the runs the looks cited. What the session was shown of other
    tasks and did not cite stays new to the decision.
    """
    made_on = {key: {"endings": list(value.get("endings") or ()), "parts": list(value.get("parts") or ()), "runs": int(value.get("runs") or 0)} for key, value in (before.get(across_tasks.FIELD) or {}).items()}
    for key, value in across_tasks.horizon(cited, task).items():
        had = made_on.setdefault(key, {"endings": [], "parts": [], "runs": 0})
        had["endings"] = sorted({*had["endings"], *value["endings"]})
        had["parts"] = [*had["parts"], *[part for part in value["parts"] if part not in had["parts"]]]
        had["runs"] = max(had["runs"], value["runs"])
    return {**record, across_tasks.FIELD: made_on,
            KEPT: [*(before.get(KEPT) or ()), {"session": session, "questions": list(look.get("questions") or ()), "cited": list(look.get("cited") or ())}]}
