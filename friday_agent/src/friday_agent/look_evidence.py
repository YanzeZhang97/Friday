"""A look settles a question on what it read of every task the question concerns, and an open question is kept (framework 0.58.0).

The user's instruction of 2026-12-14, after the blind validation of framework 0.57.0: "One observed execution, a
concrete clue from another task, and a feasible check that could disprove the connection should be enough to open an
investigation. Keep the Curator free to choose its own hypotheses, including reusable operations, state checks, and
planner-selectable actions. Zero nominations is a valid outcome. The concern is how an investigation gets closed. In
the pilot, a cross-task comparison was marked `completed / does_not_hold` after a narrow inspection citing only the
new task's run. The novelty check can also credit a new run ID from the same task even when the action under review
never executed. Please ensure the cited evidence bears on the decision and distinguish a supported rejection from an
unresolved hypothesis. Relevant code or archived traces from both tasks can be sufficient. A worthwhile unresolved
question should be recoverable by a later Curator. Consider making declared preconditions as easy to find in the
archive index as predicted effects."

What stood before (framework 0.57.0, :mod:`friday_agent.selective_review`). A look was *completed* with one of three
outcomes, and every completed look gave the decisions it named again, whatever it had read: a look that said
``does_not_hold`` of two tasks after reading one of them closed the question, and so did one that said
``undetermined``. The decision was then made on the runs the look cited, so the execution that had raised the
question was no longer new to it, and nothing on record said the question had been left open. A run of the
decision's own task counted as new to the decision whenever it was not among the runs the decision was made on,
also when the skill the decision is about was never executed in it.

What a cycle does where its registration says so (:data:`TERM`, which goes with the term of 0.57.0). How a question
is opened, which question is looked at next, and what it takes for anything to enter the library are what they were.

- **A question names the skill whose execution it is about** (``action``: a task and a skill), and the runs it is
  anchored in are runs in which the planner executed that skill (:func:`refusals`). A run counts as new to a decision
  only when it shows that skill executed, or, for a run of the decision's own task, the skill the decision is about
  (:func:`friday_agent.selective_review.new_to`, ``action``).
- **A look settles a question only on what it read of every skill the question concerns** (:data:`SETTLED`). Its
  ``basis`` names, for the skill of the action and for the skill of every decision the question names, lines of a
  function that skill's declaration names (:func:`functions_of`) or a file of a run of its task in which it was
  executed. Code of the same task that is none of the skill's own functions is nothing of that side: in the blind
  validation of 0.57.0 a session had read another skill of the task a decision was about, and none of the decision's
  own. Where the sessions left streams, the host reads from them which lines they were shown (:func:`shown`), and a
  side is refused like one that is not named when they were shown too little of every function its basis names
  (:func:`needed`: half of its lines, and three at least or all of a shorter one), or nothing of the run files it
  names. A search that printed the line a function is defined on shows one line of it. What the lines mean is the
  Curator's judgment: the host compares no two skills.
- **A question that is not settled changes nothing and is kept** (:func:`keep`): a look that says ``undetermined``,
  one that was interrupted, and a question of high priority that had no look. The decisions it names stand as they
  are, with what they were made on, so what was executed since stays new to them. The host keeps the question beside
  the versions of the library, under a key, with what the session found and what it said would settle it, and every
  later session finds it listed in ``decisions/questions.md``, one line for each, and in full in the file of the task
  whose session raised it (:func:`questions_files`), so that the list grows by a line for a question and not by all
  that was found. A later question that takes it up names the key (``continues``); a look that settles it closes it,
  and so does a session that says why it is no longer worth a look (``withdrawn``).
- **The index names the conditions a declaration states beside the effects it predicts**, and the sizes of the files
  of a task are counted together, with one file for each task (:func:`sizes_files`), so that neither grows by a
  line for every file of every task.

The host raises no question, names no pair and no candidate, and says nothing of what a look should find. A cycle
that does not name the term is what it was.
"""

from __future__ import annotations

import json
import re
from collections.abc import Collection, Mapping, Sequence
from pathlib import Path
from typing import Any

from friday_agent import across_tasks, selective_review

TERM = "look_evidence"              # the key of a registration under which a look settles a question on what it read of every task it concerns, and an open question is kept
SETTLED = ("holds", "does_not_hold")        # the outcomes that settle a question; `undetermined` leaves it open
QUESTIONS_FILE = f"{selective_review.ARCHIVE_DIR}/questions.md"
QUESTIONS_DIR = f"{selective_review.ARCHIVE_DIR}/questions"      # each open question in full, in the file of the task whose session raised it
SIZES_DIR = f"{selective_review.ARCHIVE_DIR}/sizes"
BOOK_FILE = "questions.json"        # beside the versions of the library: every question that was kept, open or closed
STEP = "questions_kept"             # of the record of a cycle: what a hand-over opened, took up and closed of the questions on record
FIELD = selective_review.FIELD
SPAN = '{"file": ..., "from_line": n, "to_line": m}'
SHARE = 0.5                         # of the lines of a function of a skill that a basis names, the share the sessions were shown at least
LEAST = 3                           # and the fewest lines of it they were shown, or all of a function that is shorter: the line a function is defined on is no reading of it


def _paragraph(start: str) -> str:
    """The paragraph of the section of framework 0.57.0 that begins with ``start``, as that version tells it."""
    found = [part for part in selective_review.SECTION.split("\n\n") if part.startswith(start)]
    if len(found) != 1:
        raise ValueError(f"the section on the earlier decisions holds {len(found)} paragraphs that begin with {start!r}")
    return found[0]


FIRST_OLD = _paragraph("Every decision an earlier session of yours made")
FIRST_NEW = FIRST_OLD + f"""
`{selective_review.INDEX_FILE}` names, for each skill, the conditions its declaration states beside the effects it
predicts. The files at the top of `/work` and the text of the library grow with every task the library has seen:
`{selective_review.SIZES_FILE}` gives their sizes first, and what you read of them is charged to this session like any
reading, so search a long one for what you need before you read it whole."""

LOOK_OLD = _paragraph("**A look**")
LOOK_NEW = f"""**A look** reads what the question named and decides it: what the question supposed holds (the likeness, or the
challenge to the claim), it does not hold, or what you read does not settle it. Either of the first two settles the
question, and a look settles a question only on what it read of every skill the question concerns: of the skill whose
execution the question is about, and of the skill of every earlier decision it names, a function its declaration
names, of which you read at least half (and three lines at least, or all of a shorter one), or a file of a run of its
task in which it was executed. Other code of the same task is nothing of that skill. `basis` names what you read of
each. That a connection does not hold is a result when both sides show it. A look that read one side only, or that
cannot tell from what it read, says `undetermined` and what would settle it (`needs`): its question stays open.

**An open question is kept, and changes nothing.** A question that no look settled leaves the decisions it names as
they are, with what they were made on, and what was executed since stays new to them. The host keeps it with what you
found: one whose look said `undetermined` or was interrupted, and one of high priority that had no look. The session
of a later task finds it in `{QUESTIONS_FILE}`. The questions earlier sessions left open are listed in that file now,
each under a key, with the file that tells it in full. They are yours to take up or to leave, like any other question:
one you take up is a question of this hand-over that names the key (`continues`), the rule below says when it is
looked at, and a look that settles it closes it. One you judge no longer worth a look is closed by naming it with
`withdrawn` and the reason. Questions may come up while you look; they join the others. That no question qualifies is
a result as it stands: say what you searched."""

CONCLUDE_OLD = _paragraph("**What a look may conclude**")
CONCLUDE_NEW = """**What a look may conclude** is what any decision of yours may. Nothing here lowers what it takes for something to enter
the library: what you put forward after a look is a candidate like any other, ranked and checked like any other, and it
counts as reused only when the runs of its verification show it. For every earlier decision that a look which settled
its question names, `considered` says what becomes of it: the same disposition, with why it stands beside what the look
found, or another. Such a look rests on at least one run in which the skill the question is about was executed and
that the decisions it names were not made on, and names it (`cited`). An earlier decision that no such look names is
left out of `considered`."""

FORM = f"""  - `{FIELD}`: `{{"questions": [...], "none": text}}`. `questions` lists every question you raised, looked at or not;
    it is empty when none qualified, and `none` then says in a sentence or two what you searched and why nothing
    qualified. Each question is `{{"id": a short name of your own, "purpose": one of {list(selective_review.PURPOSES)}, "decisions": [IDs of
    `{selective_review.INDEX_FILE}`; a question to reassess an entry may name none], "entry": the entry or function of the published
    library a question to reassess is about, else null, "action": {{"task": ..., "skill": ...}} (the skill whose
    execution the question is about: one that task declares as its own or takes from the library),
    "executions": [the runs on record in which that skill was executed and which the question ties the decisions to,
    at least one], "asks": what is asked,
    "clue": to discover, what in the other task makes the likeness plausible and where it is, else null, "claim": to
    reassess, the claim of the entry that the execution challenges, else null, "check": the check that could disprove
    it, or the comparison that would tell an error of scope from another cause; null when you can name none,
    "findings": [{{"finding": text, "then": the disposition it would lead to}}, two of them or more, not all with the
    same disposition], "priority": one of {list(selective_review.PRIORITIES)}, "reads": [{SPAN}] (what the look
    would read that you had not read; leave the lines out for a whole file; the list may be empty), "continues": the
    key of a question of `{QUESTIONS_FILE}` that this one takes up, else null,
    "look": null for a question you did not look at, with `"deferred"` saying why (or, for one that `continues` a key
    and that you close without a look, `"withdrawn"` saying why), else `{{"order": 1 for the first look of this
    session, 2 for the next, and so on, "status": one of {list(selective_review.STATUSES)}, "by": one of {list(selective_review.WAYS)},
    "cited": [the runs the look rests on], "basis": [{SPAN}] (what you read that the
    conclusion rests on; leave the lines out for a whole file), "found": what it found, "outcome": one of
    {list(selective_review.OUTCOMES)} (null when it was interrupted), "needs": for a look that did not settle its question, what
    would settle it, else null}}`}}`. `outcome` is `holds` when what the question supposed turned out so (the likeness,
    or the challenge to the claim) and `does_not_hold` when it did not. Either settles the question, and `basis` then
    names something of every skill the question concerns, which are the skill of `action` and the skill of every
    decision in `decisions`: lines of a function its declaration names, in `tasks/<task>/part/`, of which you read at
    least half and three lines at least, or all of a shorter one (for a skill the part that runs now does not declare:
    lines of its code below `tasks/<task>/earlier/`),
    or a file of a run of its task in which it was executed (`tasks/<task>/records/<run>.json`, or a file below
    `tasks/<task>/trajectories/<run>/`). `undetermined` says that what you read does not settle it: the question stays
    open, and `needs` says what would settle it.
    Every earlier decision that a look which settled its question names has an item in `considered`, in the form every
    item there has; one that no such look names has none. Where the knowledge of a skill is in an entry the published
    library holds already, because a decision that shared it stands or an earlier round put it there, `entry` of its
    item in `considered` names that entry: one your package leaves as it is need not be listed in `entries` for it,
    and such an item goes with `retain` as well. In a hand-over after the first of a round, `{FIELD}` stays as the
    first gave it and may be left out.
"""

HEAD = (
    "# Questions that earlier sessions raised and no look settled", "",
    "Each was raised by a Curator session about earlier decisions and an execution, by the rule `task.md` tells, and is kept here in that",
    "session's words because no look settled it: its look said `undetermined` or was interrupted, or it was of high priority and had no look.",
    "A question changes nothing about the decisions it names. Whether you take one up is yours to choose: a question of your hand-over that",
    "names its key (`continues`) takes it up, and a look that settles it closes it. The file compares nothing, and says nothing of what a look",
    f"should find. Each question is one line here, the newest last, and is told in full in the file of the task whose session raised it (`{QUESTIONS_DIR}/<task>.md`).", "",
)


def curator_text(text: str) -> str:
    """A Curator's task as framework 0.57.0 tells it, with what the term changes: how a look settles a question, what becomes of an open one, and the form of both."""
    for old, what in ((FIRST_OLD, "the paragraph on the archive"), (LOOK_OLD, "the paragraph on a look"), (CONCLUDE_OLD, "the paragraph on what a look may conclude"), (selective_review.FORM, "the form of the questions")):
        if text.count(old) != 1:
            raise ValueError(f"a cycle whose looks settle a question on what they read changes {what} of a Curator's task, which the text holds {text.count(old)} times")
    return text.replace(FIRST_OLD, FIRST_NEW).replace(LOOK_OLD, LOOK_NEW).replace(CONCLUDE_OLD, CONCLUDE_NEW).replace(selective_review.FORM, FORM)


# ------------------------------------------------------------------------------------------ what a look rests on
def _text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def settled(look: Any) -> bool:
    """Whether a look settled its question: it was completed and found that what the question supposed holds, or that it does not."""
    return isinstance(look, Mapping) and look.get("status") == "completed" and look.get("outcome") in SETTLED


def action_of(question: Mapping[str, Any]) -> tuple[str, str] | None:
    """The task and the skill whose execution a question is about, or None where it names none in the form."""
    action = question.get("action")
    if isinstance(action, Mapping) and _text(action.get("task")) and _text(action.get("skill")):
        return action["task"], action["skill"]
    return None


def executed_in(traces: Mapping[str, Mapping[str, Any]], run: Any, task: str, skill: str) -> bool:
    """Whether the records show that the planner executed ``skill`` in ``run`` of ``task`` (:func:`friday_agent.library.skill_trace`)."""
    told = traces.get(run) if isinstance(run, str) else None
    entry = (told.get("skills") or {}).get(skill) if told is not None and told.get("task") == task else None
    return bool(entry and entry.get("executed"))


def sides(question: Mapping[str, Any], known: Mapping[str, tuple[str, str]]) -> list[tuple[str, str]]:
    """The task and skill of every side of a question: the skill whose execution it is about, then the skill of each decision it names."""
    found: list[tuple[str, str]] = []
    action = action_of(question)
    if action is not None:
        found.append(action)
    for value in question.get("decisions") if isinstance(question.get("decisions"), list) else ():
        if isinstance(value, str) and value in known and known[value] not in found:
            found.append(known[value])
    return found


def piece(span: Mapping[str, Any]) -> dict[str, Any]:
    """What a span of ``basis`` is of: its file from the workspace, the task it belongs to, whether it is code of that task or a file of one of its runs, and its lines."""
    name = str(span.get("file") or "").removeprefix("/work/").lstrip("/")
    parts = name.split("/")
    told: dict[str, Any] = {"file": name, "task": None, "kind": "other", "run": None,
                            "lines": (span["from_line"], span["to_line"]) if type(span.get("from_line")) is int and type(span.get("to_line")) is int else None}
    if len(parts) >= 4 and parts[0] == "tasks":
        told["task"] = parts[1]
        if parts[2] in ("part", "earlier") and name.endswith(".py"):
            told["kind"] = "code"
        elif parts[2] == "records" and len(parts) == 4 and parts[3].endswith(".json"):
            told.update(kind="run", run=parts[3].removesuffix(".json"))
        elif parts[2] == "trajectories" and len(parts) >= 5:
            told.update(kind="run", run=parts[3])
    return told


def functions_of(side: tuple[str, str], where: Mapping[str, Mapping[str, tuple[str, int, int]]] | None,
                 declarations: Mapping[str, Mapping[str, Mapping[str, Any]]] | None) -> dict[str, tuple[str, int, int]] | None:
    """By name, where the functions a skill's declaration names are defined in the part of its task that runs now: the file, the first line and the last.

    They are the functions that propose, validate and execute it, the checks of its conditions and the predictions of
    its effects. Empty where the part declares no skill of that name, or none of its functions can be found; None
    where the host was given no declaration to tell by (``where``, ``declarations``: by task).
    """
    if where is None or declarations is None:
        return None
    task, skill = side
    declared = (declarations.get(task) or {}).get(skill) or {}
    names = {declared.get(key) for key in ("candidates", "validate", "execute")} | {item.get(key) for group, key in (("conditions", "check"), ("effects", "predict"))
                                                                                 for item in declared.get(group) or () if isinstance(item, Mapping)}
    return {name: tuple(at) for name, at in sorted((where.get(task) or {}).items()) if name in names}


def _of_function(told: Mapping[str, Any], task: str, at: tuple[str, int, int]) -> bool:
    """Whether a piece of code names lines of a function defined at ``at`` in the part of ``task`` that runs now (a whole file names every function in it)."""
    return told["file"] == f"tasks/{task}/part/{at[0]}" and (told["lines"] is None or (at[1] <= told["lines"][1] and told["lines"][0] <= at[2]))


def covers(told: Mapping[str, Any], side: tuple[str, str], traces: Mapping[str, Mapping[str, Any]], own: Mapping[str, tuple[str, int, int]] | None = None) -> bool:
    """Whether a piece of a basis is something of a side: lines of a function its skill's declaration names, or a file of a run of its task in which its skill was executed.

    ``own``: :func:`functions_of` the side. Code of the task that is none of those functions is nothing of the side.
    Where the part that runs now declares no such skill (``own`` is empty), its code is of an earlier part, and code
    below ``earlier/`` is taken. Where the host has no declaration to tell by (None), any code of the task is taken.
    """
    task, skill = side
    if told["task"] != task:
        return False
    if told["kind"] == "run":
        return executed_in(traces, told["run"], task, skill)
    if told["kind"] != "code":
        return False
    if own is None:
        return True
    if not own:
        return told["file"].startswith(f"tasks/{task}/earlier/")
    return any(_of_function(told, task, at) for at in own.values())


_NUMBERED = re.compile(r"^\s*(\d+)[\t→]", re.MULTILINE)


def shown(streams: Sequence[Path | str], *, workspace: str = "/work") -> dict[str, Any]:
    """What the sessions whose streams these are were shown of the files of their workspace, as the host reads it afterwards.

    ``{"read": {file: [(first line, last line), ...]}, "searched": [{"path", "content", "result"}], "streams"}``. A
    `Read` that ended in an error showed nothing. Its lines are the numbered lines of what came back, or, where none
    can be told, the lines that were asked for. A `Grep` is kept with where it searched, whether it printed the lines it
    matched, and what it printed.
    """
    read: dict[str, list[tuple[int, int]]] = {}
    searched: list[dict[str, Any]] = []
    for stream_path in streams:
        calls: dict[str, Mapping[str, Any]] = {}
        results: dict[str, Mapping[str, Any]] = {}
        with open(stream_path, encoding="utf-8", errors="replace") as stream:
            for line in stream:
                try:
                    event = json.loads(line)
                except ValueError:
                    continue
                content = (event.get("message") or {}).get("content") if isinstance(event, dict) else None
                for block in content if isinstance(content, list) else ():
                    if not isinstance(block, dict):
                        continue
                    if block.get("type") == "tool_use" and block.get("name") in ("Read", "Grep") and isinstance(block.get("id"), str):
                        calls[block["id"]] = block
                    elif block.get("type") == "tool_result" and isinstance(block.get("tool_use_id"), str):
                        results[block["tool_use_id"]] = block
        for name, call in calls.items():
            result = results.get(name)
            if result is None or result.get("is_error"):
                continue
            given = call.get("input") or {}
            body = result.get("content")
            said = body if isinstance(body, str) else "\n".join(str(part.get("text") or "") for part in body if isinstance(part, dict)) if isinstance(body, list) else ""
            path = str(given.get("file_path") or given.get("path") or "")
            path = "" if path.rstrip("/") == workspace else path.removeprefix(workspace + "/").lstrip("/")
            if call["name"] == "Read":
                numbers = [int(number) for number in _NUMBERED.findall(said)]
                if numbers:
                    span = (min(numbers), max(numbers))
                else:
                    first = given.get("offset") if type(given.get("offset")) is int and given["offset"] >= 1 else 1
                    span = (first, first + given["limit"] - 1) if type(given.get("limit")) is int and given["limit"] >= 1 else (first, 10**9)
                read.setdefault(path, []).append(span)
            else:
                searched.append({"path": path.rstrip("/"), "content": given.get("output_mode") == "content", "result": said})
    return {"read": read, "searched": searched, "streams": len(streams)}


def _printed(search: Mapping[str, Any], name: str) -> set[int]:
    """The lines of the file ``name`` that a search printed, by the numbers its result gives them: of that file, or of a directory above it."""
    found: set[int] = set()
    if not search["content"]:
        return found
    for line in search["result"].splitlines():
        rest = line if search["path"] == name else next((line[len(prefix) + 1:] for prefix in (name, "/work/" + name) if line.startswith(prefix) and line[len(prefix):len(prefix) + 1] in (":", "-")), None)
        number = re.match(r"(\d+)[:\-]", rest) if rest is not None else None
        if number:
            found.add(int(number.group(1)))
    return found


def needed(lines: int) -> int:
    """Of a function of ``lines`` lines, how many the sessions were shown at least for it to count as read: half of them, and :data:`LEAST` or all of a shorter one."""
    return max(-(-lines * SHARE // 1), min(lines, LEAST), 1).__int__()


def lines_shown(name: str, first: int, last: int, reads: Mapping[str, Any]) -> int:
    """How many of the lines ``first`` to ``last`` of a file the sessions were shown: by a `Read` that returned them, or by a search that printed them."""
    lines: set[int] = set()
    for start, end in reads["read"].get(name) or ():
        lines.update(range(max(start, first), min(end, last) + 1))
    for search in reads["searched"]:
        lines.update(number for number in _printed(search, name) if first <= number <= last)
    return len(lines)


def shown_of(told: Mapping[str, Any], reads: Mapping[str, Any] | None, own: Mapping[str, tuple[str, int, int]] | None = None) -> bool | None:
    """Whether the sessions were shown what a piece of a basis names; None where no stream says (``reads`` is None).

    Lines of a function of a skill (``own``: :func:`functions_of` the side the piece is of) were shown when the
    sessions were shown enough (:func:`needed`) of the lines of one such function the piece names, whatever part of
    it the piece names. Of anything else: a span of lines was shown when a `Read` returned one of its lines, a whole
    file when a `Read` returned any of it, and a search that printed the lines it matched counts as well, one of that
    file or one of a directory above it whose result names the file.
    """
    if reads is None:
        return None
    name = told["file"]
    if told["kind"] == "code" and own and told["task"] is not None and name.startswith(f"tasks/{told['task']}/part/"):
        return any(lines_shown(name, at[1], at[2], reads) >= needed(at[2] - at[1] + 1) for at in own.values() if _of_function(told, told["task"], at))
    for first, last in reads["read"].get(name) or ():
        if told["lines"] is None or (first <= told["lines"][1] and told["lines"][0] <= last):
            return True
    for search in reads["searched"]:
        if not search["content"] or not search["result"].strip():
            continue
        if search["path"] == name or ((not search["path"] or name.startswith(search["path"] + "/")) and name in search["result"]):
            return True
    return False


def _span_refusals(name: str, key: str, spans: Any, workspace: Path | str | None) -> list[str]:
    if not isinstance(spans, list) or not all(isinstance(span, Mapping) and _text(span.get("file")) for span in spans):
        return [f"{name}: `{key}` of its look is a list of `{SPAN}`, the lines left out for a whole file"]
    found = []
    for span in spans:
        first, last = span.get("from_line"), span.get("to_line")
        if (first is None) != (last is None) or (first is not None and not (type(first) is int and type(last) is int and 1 <= first <= last)):
            found.append(f"{name}: `{key}` of its look names `{span['file']}` with `from_line` and `to_line` as two line numbers, the first no greater than the second, or with neither")
        elif workspace is not None and selective_review._place(workspace, str(span["file"])) is None:
            found.append(f"{name}: `{key}` of its look names `{span['file']}`, which is no file below `/work`")
    return found


def refusals(handed: Any, *, listed: Sequence[Mapping[str, Any]], records: Sequence[str], traces: Mapping[str, Mapping[str, Any]], tasks: Collection[str], open_keys: Collection[str] = (),
             reads: Mapping[str, Any] | None = None, workspace: Path | str | None = None, frozen: Any = None, asked: bool = True,
             where: Mapping[str, Mapping[str, tuple[str, int, int]]] | None = None, declarations: Mapping[str, Mapping[str, Mapping[str, Any]]] | None = None) -> list[str]:
    """Why the questions and looks of a hand-over cannot be taken under the term, beside what the form of framework 0.57.0 refuses; empty when they can. Static.

    ``listed``, ``records``, ``traces``, ``frozen``, ``asked``: as :func:`friday_agent.selective_review.refusals`.
    ``tasks``: the tasks the session was given. ``open_keys``: the keys of the questions on record that were open when
    the session was prepared. ``reads``: what the sessions of the round were shown (:func:`shown`), or None where
    they left no stream. ``workspace``: the session's workspace, to tell a file that is none of it. ``where``,
    ``declarations``: by task, where each function of its part is defined and the skills it declares
    (:func:`functions_of`); without them any code of a task is taken as code of its skills.

    Refused is what the records cannot take: a question that does not name the skill whose execution it is about, or
    names runs in which the planner did not execute it; a look that settles its question and names nothing of one of
    the skills the question concerns, or names only what no session of the round was shown enough of; a look that
    leaves its question open without saying what would settle it. What the lines mean is not read here.
    """
    if not isinstance(handed, Mapping) or not asked or frozen is not None:
        return []
    said = handed.get(FIELD)
    if not isinstance(said, Mapping) or not isinstance(said.get("questions"), list) or not all(isinstance(question, Mapping) for question in said["questions"]):
        return []       # the form of framework 0.57.0 says so
    known = selective_review.ids(listed)
    found: list[str] = []
    continued: set[str] = set()
    for index, question in enumerate(said["questions"]):
        name = f"`{FIELD}`, question {index + 1}" + (f" (`{question['id']}`)" if _text(question.get("id")) else "")
        action = action_of(question)
        if action is None or action[0] not in tasks:
            found.append(f"{name}: `action` is `{{\"task\": ..., \"skill\": ...}}`, the skill whose execution the question is about, of one of the tasks you were given: {sorted(tasks)}")
            action = None
        else:
            found += [f"{name}: `executions` names `{run}`, in which the records do not show the planner executing `{action[1]}` of `{action[0]}`: a question is anchored in a run in which the skill it is about was executed"
                      for run in (question.get("executions") if isinstance(question.get("executions"), list) else ()) if isinstance(run, str) and run in records and not executed_in(traces, run, *action)]
        takes_up = question.get("continues")
        if takes_up is not None and (not isinstance(takes_up, str) or takes_up not in open_keys or takes_up in continued):
            found.append(f"{name}: `continues` is null, or the key of a question of `{QUESTIONS_FILE}` that no other question of this hand-over takes up: one of {sorted(open_keys)}")
        elif takes_up is not None:
            continued.add(takes_up)
        look = question.get("look")
        if question.get("withdrawn") is not None and (not _text(question.get("withdrawn")) or takes_up is None or look is not None):
            found.append(f"{name}: `withdrawn` says why a question that `continues` a key is closed without a look; a question of your own that you drop is left out of the list")
        if not isinstance(look, Mapping) or look.get("status") not in selective_review.STATUSES or not isinstance(look.get("cited"), list):
            continue        # no look, or one whose form framework 0.57.0 refuses
        wrong = _span_refusals(name, "basis", look.get("basis"), workspace)
        found += wrong
        if not settled(look):
            if look["status"] == "interrupted" or look.get("outcome") == "undetermined":
                if not _text(look.get("needs")):
                    found.append(f"{name}: a look that does not settle its question says what would settle it (`needs`): the question is kept open with it")
            continue
        if action is None or wrong:
            continue
        if not any(executed_in(traces, run, *action) for run in look["cited"]):
            found.append(f"{name}: a look that settles its question rests on a run in which `{action[1]}` of `{action[0]}` was executed, named in `cited`")
        pieces = [piece(span) for span in look["basis"]]
        for side in sides(question, known):
            own = functions_of(side, where, declarations)
            of_side = [told for told in pieces if covers(told, side, traces, own)]
            why = ("A look settles a question on what it read of every skill the question concerns; one that read less says `undetermined` and what would settle it (`needs`), "
                   "and its question stays open")
            run = f"a file of a run of `{side[0]}` in which `{side[1]}` was executed (its record, or a file below its trajectory)"
            if not of_side:
                code = (f"lines of its code (below `tasks/{side[0]}/part/` or `tasks/{side[0]}/earlier/`)" if own is None else
                        f"lines of its code below `tasks/{side[0]}/earlier/` (the part of `{side[0]}` that runs now declares no skill `{side[1]}` whose functions it defines)" if not own else
                        "lines of a function its declaration names (" + ", ".join(f"`{function}`: `tasks/{side[0]}/part/{at[0]}` lines {at[1]}-{at[2]}" for function, at in own.items())
                        + "; other code of the task is nothing of this skill)")
                found.append(f"{name}: its look says `{look['outcome']}`, and `basis` names nothing of `{side[1]}` of task `{side[0]}`: {code}, or {run}. {why}")
            elif reads is not None and not any(shown_of(told, reads, own) for told in of_side):
                named = ", ".join(f"`{told['file']}`" + (f" lines {told['lines'][0]}-{told['lines'][1]}" if told["lines"] else "") for told in of_side)
                less = ("; a function of the skill counts when you were shown at least half of its lines, and three at least or all of a shorter one: " + ", ".join(
                    f"`{function}` {lines_shown(f'tasks/{side[0]}/part/{at[0]}', at[1], at[2], reads)} of {at[2] - at[1] + 1} shown, {needed(at[2] - at[1] + 1)} needed" for function, at in own.items()
                    if any(told["kind"] == "code" and _of_function(told, side[0], at) for told in of_side))) if own and any(told["kind"] == "code" for told in of_side) else ""
                found.append(f"{name}: its look says `{look['outcome']}`, and of `{side[1]}` of task `{side[0]}` `basis` names {named}, which no session of yours in this round was shown "
                             f"(by `Read`, or by a search that printed its lines{less}): read it and conclude from it, or name what you read. {why}")
    return found


def audit(handed: Any, *, listed: Sequence[Mapping[str, Any]], traces: Mapping[str, Mapping[str, Any]], reads: Mapping[str, Any] | None = None,
          where: Mapping[str, Mapping[str, tuple[str, int, int]]] | None = None, declarations: Mapping[str, Mapping[str, Mapping[str, Any]]] | None = None) -> dict[Any, dict[str, Any]]:
    """By question of a hand-over that was taken, what its look rested on, side by side with what the host can tell of it. Nothing here is a refusal.

    For each look: whether it settled its question, and for every side of the question the pieces of its basis that
    are of that side, each with whether the sessions of the round were shown it (None where no stream says) and,
    for lines of the part that runs now, whether they lie within a function the skill's declaration names; and the
    functions the declaration names, each with how many of its lines the sessions were shown
    (``where``: by task, where each function of its part is defined; ``declarations``: by task, the skills it declares).
    """
    said = handed.get(FIELD) if isinstance(handed, Mapping) else None
    known = selective_review.ids(listed)
    found: dict[Any, dict[str, Any]] = {}
    for question in (said.get("questions") if isinstance(said, Mapping) and isinstance(said.get("questions"), list) else ()):
        if not isinstance(question, Mapping):
            continue
        look = question.get("look") if isinstance(question.get("look"), Mapping) else None
        told: dict[str, Any] = {"action": question.get("action"), "continues": question.get("continues"), "settled": settled(look)}
        if look is not None:
            pieces = [piece(span) for span in look.get("basis") or () if isinstance(span, Mapping)]
            by_side = []
            for task, skill in sides(question, known):
                own = functions_of((task, skill), where, declarations)
                of_side = []
                for one in pieces:
                    if not covers(one, (task, skill), traces, own):
                        continue
                    within = None
                    if one["kind"] == "code" and one["file"].startswith(f"tasks/{task}/part/") and own:
                        within = any(_of_function(one, task, at) for at in own.values())
                    of_side.append({"file": one["file"], "lines": list(one["lines"]) if one["lines"] else None, "kind": one["kind"], "run": one["run"], "shown": shown_of(one, reads, own),
                                    "within_a_function_the_declaration_names": within})
                by_side.append({"task": task, "skill": skill, "basis": of_side,
                                "functions_the_declaration_names": None if own is None else {
                                    function: {"file": f"tasks/{task}/part/{at[0]}", "lines": [at[1], at[2]], "lines_needed": needed(at[2] - at[1] + 1),
                                               "lines_shown": None if reads is None else lines_shown(f"tasks/{task}/part/{at[0]}", at[1], at[2], reads)}
                                    for function, at in own.items()}})
            told.update(sides=by_side, needs=look.get("needs"), cited_with_the_action_executed=sorted(run for run in look.get("cited") or () if action_of(question) and executed_in(traces, run, *action_of(question))))
        elif question.get("withdrawn") is not None:
            told["withdrawn"] = question.get("withdrawn")
        found[question.get("id")] = told
    return found


# --------------------------------------------------------------------------------------- the questions on record
def keep(book: Mapping[str, Any] | None, handed: Any, *, task: str, session: str, at: float, known: Mapping[str, tuple[str, str]]) -> tuple[dict[str, Any], dict[str, list[Any]]]:
    """The questions on record after a hand-over was taken, and what the hand-over did to them. Static.

    ``book``: ``{"n": {task: how many of its questions were kept}, "questions": {key: ...}}`` as it stands. A
    question of the hand-over that ``continues`` an open one is added to its history, and closes it where its look
    settled it or where the session withdrew it. A new question is kept, under the next key of the task, where no
    look settled it and it had a look or is of high priority. One of low priority that had no look is not kept: it
    is in the record of the hand-over. ``known``: by ID, the task and skill of each decision on record.
    """
    kept = {"n": dict((book or {}).get("n") or {}), "questions": {key: dict(value) for key, value in ((book or {}).get("questions") or {}).items()}}
    done: dict[str, list[Any]] = {"opened": [], "continued": [], "closed": [], "not_kept": []}
    said = handed.get(FIELD) if isinstance(handed, Mapping) else None
    for question in (said.get("questions") if isinstance(said, Mapping) and isinstance(said.get("questions"), list) else ()):
        if not isinstance(question, Mapping):
            continue
        look = question.get("look") if isinstance(question.get("look"), Mapping) else None
        entry = {"session": session, "task": task, "at": at, "id": question.get("id"),
                 "look": None if look is None else {name: look.get(name) for name in ("order", "status", "by", "cited", "basis", "found", "outcome", "needs")},
                 **({"deferred": question.get("deferred")} if look is None and question.get("deferred") is not None else {})}
        key = question.get("continues")
        if isinstance(key, str) and key in kept["questions"] and not kept["questions"][key].get("closed"):
            on_record = kept["questions"][key]
            on_record["history"] = [*(on_record.get("history") or ()), entry]
            if settled(look):
                on_record["closed"] = {"how": look["outcome"], "session": session, "task": task, "at": at}
            elif look is None and _text(question.get("withdrawn")):
                on_record["closed"] = {"how": "withdrawn", "why": question["withdrawn"], "session": session, "task": task, "at": at}
            done["closed" if on_record.get("closed") else "continued"].append(key)
            continue
        if settled(look):
            continue
        if look is None and question.get("priority") != "high":
            done["not_kept"].append(question.get("id"))
            continue
        number = int(kept["n"].get(task, 0)) + 1
        kept["n"][task] = number
        key = f"{task}-q{number}"
        named = [value for value in question.get("decisions") or () if isinstance(value, str)]
        kept["questions"][key] = {"key": key, "task": task, "session": session, "at": at,
                                  **{name: question.get(name) for name in ("id", "purpose", "priority", "decisions", "entry", "action", "executions", "asks", "clue", "claim", "check", "findings", "reads")},
                                  "skills": [list(known[value]) for value in named if value in known], "history": [entry], "closed": None}
        done["opened"].append(key)
    return kept, done


def open_questions(book: Mapping[str, Any] | None) -> dict[str, dict[str, Any]]:
    """By key, the questions on record that are open, in the order they were kept."""
    listed = [value for value in ((book or {}).get("questions") or {}).values() if not value.get("closed")]
    return {value["key"]: value for value in sorted(listed, key=lambda value: (value.get("at") or 0, value["key"]))}


def open_by_skill(book: Mapping[str, Any] | None) -> dict[tuple[str, str], list[str]]:
    """By task and skill, the keys of the open questions that name a decision about it."""
    found: dict[tuple[str, str], list[str]] = {}
    for key, value in open_questions(book).items():
        for pair in value.get("skills") or ():
            found.setdefault((pair[0], pair[1]), []).append(key)
    return found


def _state(value: Mapping[str, Any]) -> str:
    looks = [entry["look"] for entry in value.get("history") or () if entry.get("look")]
    if not looks:
        return "no look yet"
    last = looks[-1]
    return f"{len(looks)} look(s); the last was `{last.get('status')}`" + (f", `{last.get('outcome')}`" if last.get("outcome") else "")


def questions_text(book: Mapping[str, Any] | None) -> str:
    """``decisions/questions.md``: the questions on record that no look settled, one line for each, with the file that tells it in full."""
    return questions_files(book)[QUESTIONS_FILE]


def questions_files(book: Mapping[str, Any] | None) -> dict[str, str]:
    """The questions on record that no look settled, as files by their path in a workspace: the list, and for each task whose session raised one, its questions in full.

    The list holds one line for a question. What the session found and what it said would settle it are in the
    file of the task that raised it, in that session's words, so that a session reads the list and opens what it
    takes up.
    """
    listed = open_questions(book)
    lines = list(HEAD)
    if not listed:
        return {QUESTIONS_FILE: "\n".join([*lines, "No question is open.", ""])}
    one = across_tasks._one_line
    lines += ["| key | raised for | purpose | the execution it is about | the decisions it names | what is asked | looked at | in full |", "|---|---|---|---|---|---|---|---|"]
    for key, value in listed.items():
        action = value.get("action") if isinstance(value.get("action"), Mapping) else {}
        lines.append(f"| `{key}` | `{value['task']}` (session {value['session']}) | {value.get('purpose')} | `{action.get('skill')}` of `{action.get('task')}` | "
                     + (", ".join(f"`{name}`" for name in value.get("decisions") or ()) or "-") + f" | {one(value.get('asks'), 200).replace('|', '/')} | {_state(value)} | `{QUESTIONS_DIR}/{value['task']}.md` |")
    lines.append("")
    files = {QUESTIONS_FILE: "\n".join(lines)}
    by_task: dict[str, list[str]] = {}
    for key, value in listed.items():
        action = value.get("action") if isinstance(value.get("action"), Mapping) else {}
        lines = by_task.setdefault(value["task"], [f"# The open questions that the Curator of `{value['task']}` raised", "",
                                                   f"Listed with every other open question in `{QUESTIONS_FILE}`. A question changes nothing about the decisions it names.", ""])
        lines += [f"## `{key}`", "",
                  f"- Raised by the Curator of `{value['task']}` in session {value['session']} (its own name for it: `{value.get('id')}`), purpose `{value.get('purpose')}`, priority `{value.get('priority')}`.",
                  f"- About the execution of `{action.get('skill')}` of `{action.get('task')}` in " + (", ".join(f"`{run}`" for run in value.get("executions") or ()) or "no run named") + ".",
                  "- The decisions it names, by their IDs then: " + (", ".join(f"`{name}`" for name in value.get("decisions") or ()) or "none")
                  + (f"; the entry of the library it is about: `{value['entry']}`" if value.get("entry") else "") + ".",
                  f"- Asked: {one(value.get('asks'), 900)}"]
        lines += [f"- {what}: {one(value[name], 900)}" for name, what in (("clue", "Clue"), ("claim", "Claim"), ("check", "Check")) if _text(value.get(name))]
        findings = [item for item in value.get("findings") or () if isinstance(item, Mapping)]
        if findings:
            lines.append("- The findings it named: " + "; ".join(f"{one(item.get('finding'), 300)} (then: {one(item.get('then'), 160)})" for item in findings) + ".")
        for entry in value.get("history") or ():
            look = entry.get("look")
            if look is None:
                lines.append(f"- Session {entry['session']} (task `{entry['task']}`): not looked at" + (f". {one(entry['deferred'], 400)}" if _text(entry.get("deferred")) else "."))
                continue
            basis = ", ".join(f"`{span.get('file')}`" + (f" lines {span['from_line']}-{span['to_line']}" if span.get("from_line") is not None else "") for span in look.get("basis") or () if isinstance(span, Mapping))
            lines.append(f"- Session {entry['session']} (task `{entry['task']}`): a look `{look.get('status')}`" + (f", `{look.get('outcome')}`" if look.get("outcome") else "") + f", by `{look.get('by')}`; cited "
                         + (", ".join(f"`{run}`" for run in look.get("cited") or ()) or "no run") + "; read " + (basis or "nothing it names") + ".")
            if _text(look.get("found")):
                lines.append(f"  - Found: {one(look['found'], 1200)}")
            if _text(look.get("needs")):
                lines.append(f"  - What would settle it: {one(look['needs'], 600)}")
        lines.append("")
    return {**files, **{f"{QUESTIONS_DIR}/{task}.md": "\n".join(lines) for task, lines in by_task.items()}}


# ------------------------------------------------------------------------------------------------------ the sizes
def sizes_files(sizes: Mapping[str, tuple[int, int]]) -> dict[str, str]:
    """The sizes of what a look might read, as files by their path in a workspace: one that counts the files of each task together, and one for each task.

    Until framework 0.58.0 one file listed every file of every task, and grew by all of them with each task.
    """
    tokens = selective_review.tokens
    by_task: dict[str, dict[str, tuple[int, int]]] = {}
    top: dict[str, tuple[int, int]] = {}
    for path, size in sizes.items():
        parts = path.split("/")
        if parts[0] == "tasks" and len(parts) >= 3:
            by_task.setdefault(parts[1], {})[path] = size
        else:
            top[path] = size
    head = [
        "# The sizes of what a look might read", "",
        f"For each file: its lines, and an estimate of the tokens it takes to read whole (its characters by {selective_review.CHARACTERS_PER_TOKEN}). A stretch of lines",
        f"takes its share. The files of a task are counted together here and listed one by one in `{SIZES_DIR}/<task>.md`. `episode/steps.csv`,",
        "`trace/` and `media/` of a run are not listed: count a stretch of them by the lines you read.", "",
        "## The files at the top of `/work`, the library and what came back from checks", "",
        "| file | lines | tokens, estimated |", "|---|---|---|",
    ]
    head += [f"| `{path}` | {size[1]:,} | {tokens(size[0]):,} |" for path, size in sorted(top.items())]
    head += ["", "## The files of each task, counted together", "",
             "| task | the code and declaration of its part | its earlier parts | the records of its runs | the timelines, indexes and digests of its runs | each file |", "|---|---|---|---|---|---|"]
    files: dict[str, str] = {}

    def together(found: Mapping[str, tuple[int, int]], kinds: Collection[str], task: str) -> str:
        chosen = [size for path, size in found.items() if path.split("/")[2] in kinds]
        return "-" if not chosen else f"{len(chosen)} file(s), {sum(size[1] for size in chosen):,} lines, {tokens(sum(size[0] for size in chosen)):,} tokens"

    for task, found in sorted(by_task.items()):
        head.append(f"| `{task}` | {together(found, ('part',), task)} | {together(found, ('earlier',), task)} | {together(found, ('records',), task)} | {together(found, ('trajectories',), task)} | "
                    f"`{SIZES_DIR}/{task}.md` |")
        files[f"{SIZES_DIR}/{task}.md"] = "\n".join([f"# The sizes of the files of task `{task}`", "", "| file | lines | tokens, estimated |", "|---|---|---|",
                                                     *[f"| `{path}` | {size[1]:,} | {tokens(size[0]):,} |" for path, size in sorted(found.items())], ""])
    head.append("")
    return {selective_review.SIZES_FILE: "\n".join(head), **files}
