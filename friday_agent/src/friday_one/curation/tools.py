"""The Curator's tools: what a curation session asks of the Host, and what it may change through it.

The merged design, section 8 ("Curator tools"), C2 sections 2.5, 9.3 and 10. Every tool answers a question the
Curator asks, about what the Curator names; none returns a pair or a candidate it did not ask about; every list is in
the order of the tasks. Every write validates in the call and returns every finding at once (nothing is changed
then). The Host keeps every state: no tool sets one, and ``final`` tells the state the Host set.

What a session is never shown: the starts and runs of a gate's confirmation set (``final`` tells their readings as
counts), any start the Host found eligible beyond the working starts of a gate, and a run of a confirmation set by its
name (every result is checked for those names before it is given). Every result passes ``ctx.scan``.

**Order.** No index reaches a session (rc1): ``worklist`` lists the ready items in the order they were stated, each
with plain facts from the record (lines, tasks anchored, programs to adapt, runs observed) and no composite number.
The Curator takes them in any order; no tool asks why and none records it. The Host's index
(:mod:`friday_one.curation.index`) is Host-only, read after the run by the metrics.

The tools are those of the design: ``worklist``, ``units``, ``show``, ``similar_code``, ``compare``, ``shared_use``,
``ledger``, ``gain``, ``runs``, ``run``, ``search``, ``dispose``, ``state_hypothesis``, ``update_hypothesis``,
``lift``, ``edit_entry``, ``document``, ``scope``, ``adapt``, ``try``, ``run_gate``, ``final``, ``resolve_conflict``,
``close_round``. ``register(tools, ctx)`` adds them; ``ctx.extra["curation"]`` is the round's
:class:`Curation`.
"""

from __future__ import annotations

import ast
import dataclasses
import difflib
import json
import re
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

from friday_one import forms, host_errors, transfer
from friday_one.curation import call_check, carried, causes, cut_from, disabled, gate_end, planning_view, source_copy
from friday_one.curation import states as _states
from friday_one.curation import store as _store
from friday_one.curation import told as told_texts
from friday_one.curation.copies_told import label_of
from friday_one.curation.gate import Gate, Subject, start_key
from friday_one.curation.lift import COPY_CURATOR, COPY_MECHANICAL, CodeStore, Copy, Draft, FrozenProgram, LiftError, Workshop, identity, lines_of, version_in

PAGE = 30
MIN_SIMILARITY = 0.5
# A task that ended without an accepted program (Friday 1.0.1; register C-28). In 1.0 every tool that reads a task's
# program failed on the Host for such a task. What a session is told now, in fixed words:
UNRESOLVED = ("closed", "read")  # the campaign's ``curator.unresolved_tasks``: what of such a task is offered
UNACCEPTED = "This task ended without an accepted program."
UNACCEPTED_CLOSED = UNACCEPTED + " Its units and runs are on the host's record and are not offered for reading in this campaign; nothing is lifted from it and no copy is made of it."
UNACCEPTED_READ = (UNACCEPTED + " What is shown of it is its last submitted program, which no verdict accepted: it can be read, compared and cited; "
                   "nothing is lifted from it and no copy is made of it.")
UNACCEPTED_NOT_KEPT = UNACCEPTED + " Its last submitted program is not on the host's record."
UNACCEPTED_LIFT = ("Nothing is lifted from a task that ended without an accepted program: the gate compares a copy with an original that met from the host's starts, "
                   "and this task has none. A unit of it can anchor a hypothesis.")
UNACCEPTED_ADAPT = "A copy is made of an accepted program; this task ended without one."
# What a disposition marked `shown` may cite (the campaign's ``curator.shown_ground``; register C-03). In 1.0 any text was
# a record. Under ``resolved`` a record is something the Host can find: a run that executed the unit, a row of the ledger,
# or a run or a source the session opened in this round (``opened``, from the Host's own record of the round).
SHOWN_GROUNDS = ("text", "resolved")
SHOWN_RESOLVES = "A ground that is shown names a run that executed this unit, a row of the ledger, or a run or a source you opened in this round."
_ENTRY_ID = re.compile(r"E\d{4,}")
_COPY_ID = re.compile(r"C[0-9a-f]{16}")
_TOKEN = re.compile(r"[A-Za-z_][A-Za-z0-9_]*|\d+(?:\.\d+)?|[^\sA-Za-z0-9_]")
FUNCTION_KINDS = ("utility", "operation", "check", "condition", "effect_prediction")


@dataclasses.dataclass
class Curation:
    """What the Curator's tools of one round work on (the Host builds it).

    ``programs(task)``: the task's final frozen program (``KeyError``: the task ended without an accepted one).
    ``library_use``: under ``curator.library_use: shown``, :class:`friday_one.library_use.Shown`; None: no answer carries it.
    ``library``: the package of the library the round's programs
    link with (the last release), None for the empty library. ``task``: the task just finished (its skills are owed a
    disposition). ``run_reader(run, what)``: what a role may read of a run (steps, calls, evaluation); None: ``run``
    answers from the ledger only. ``budgets()``: tokens and wall clock left. ``directory``: where the tools keep their
    own record of the round (its closing, calls that failed on the Host, results withheld).
    ``unresolved``: what of a task without an accepted program is offered (:data:`UNRESOLVED`); ``submitted(task)``: the
    last submitted program of such a task, for reading only (``KeyError``: the Host did not keep it). ``finals()``: the
    tasks that have a final frozen program, when the Host can say so without loading one (None: ``programs`` is asked).
    ``replay(copy, drafts)``: under ``curator.replay: told``, :func:`friday_one.curation.replay.of_copy` of the round;
    None (``off``, 1.0): no answer carries a replay and a gate gets no finding from one.
    ``options``: the campaign's options (:func:`friday_one.methods.effective`); :meth:`option` reads one, and an option
    the mapping does not hold has its registered default, which is the rule of Friday 1.0.
    ``parts(by_task)``: told each copy a gate settles, for the answer of a call that outlasts the client's wait
    (:mod:`friday_one.curation.long_calls`); None: a gate is told when it has ended.
    ``recorded``: under ``transfer.adoption``, :func:`friday_one.transfer.recorded` of the round: a task's units are read from the program they were
    recorded from where a copy has taken that program's place (``programs`` gives the copy); None (1.0): no program is ever replaced.
    """

    store: Any
    code: CodeStore
    workshop: Workshop
    gate: Gate | None
    programs: Callable[[str], FrozenProgram]
    library: Path | None = None
    library_use: Any = None
    task: str | None = None
    run_reader: Callable[[str, str], Any] | None = None
    budgets: Callable[[], Mapping[str, Any]] | None = None
    directory: Path | None = None
    unresolved: str = "closed"
    pieces: dict[Any, Any] = dataclasses.field(default_factory=dict, repr=False, compare=False)  # programs parsed for it, once a round
    submitted: Callable[[str], FrozenProgram] | None = None
    finals: Callable[[], Any] | None = None
    replay: Callable[[Copy, Sequence[Draft]], dict[str, Any]] | None = None
    options: Mapping[str, Any] = dataclasses.field(default_factory=dict)
    parts: Callable[[Mapping[str, Any]], None] | None = None
    recorded: Any = dataclasses.field(default=None, repr=False, compare=False)

    def option(self, name: str) -> Any:
        """The value of a declared option in this round's campaign (``KeyError``: an option is declared before it is read)."""
        if name in self.options:
            return self.options[name]
        from friday_one import methods

        return methods.declared()[name].default

    # ------------------------------------------------------------------------------------- the round's own record
    def _record_path(self) -> Path:
        base = self.directory or (Path(self.store.dir) / "curation")
        return base / f"{str(self.store.round).replace('/', '--')}.jsonl"

    def note(self, line: Mapping[str, Any]) -> None:
        _store._append_lines(self._record_path(), [line])

    def opening(self, *refs: Any) -> None:
        """Keep on the round's record that the session was shown these (units, entries by id and name, copies, runs)."""
        self.note({"kind": "opened", "refs": [str(ref) for ref in refs if ref]})

    def notes(self) -> list[dict[str, Any]]:
        return _store._read_lines(self._record_path())

    def closed(self) -> bool:
        return any(line.get("kind") == "closed" for line in self.notes())

    # ------------------------------------------------------------------------------------- what is hidden
    def hidden_runs(self) -> set[str]:
        """The runs of every confirmation set: never named to a session."""
        return {str(run.get("run")) for told in self.store.experiments() for run in told.get("runs") or () if run.get("set") == "confirmation"}

    def hidden_starts(self) -> set[tuple[str, str]]:
        """``(task, start)`` of every held-back start: a run from one of them (a regression, a sweep) is listed without it."""
        return {(told["task"], str(key)) for told in self.store.experiments() for key in (told.get("starts") or {}).get("confirmation") or ()}

    def start_shown(self, task: str, start: Any) -> Any:
        return "held back" if start is not None and (task, str(start)) in self.hidden_starts() else start

    # ------------------------------------------------------------------------------------- lookups
    def entry(self, ref: str) -> dict[str, Any]:
        ref = str(ref or "").strip()
        if _ENTRY_ID.fullmatch(ref):
            try:
                return self.store.entry(ref)
            except KeyError:
                pass
        found = self.store.entry_by_name(ref)
        if found is None:
            raise _refuse(f"There is no entry `{ref[:80]}`; `search` finds entries by their words.", spent=False)
        return found

    def draft(self, entry: Mapping[str, Any], version: str | None = None) -> tuple[dict[str, Any], Draft]:
        """The version (the given one, else the newest with code) and its draft."""
        versions = list(entry["versions"])
        if version:
            chosen = [item for item in versions if item["version"].startswith(version) or f"v{item['ordinal']}" == version]
        else:
            chosen = [item for item in reversed(versions) if item["status"] in ("draft", "published") and self.code.has_draft(item["version"])]
        for item in chosen:
            if self.code.has_draft(item["version"]):
                return item, self.code.draft(item["version"])
        raise _refuse(f"The store keeps no code of {'that version of ' if version else ''}`{entry['name']}`.", spent=False)

    def _has_program(self, task: str) -> bool:
        if self.finals is not None:
            return task in self.finals()
        try:
            self.programs(task)
        except KeyError:
            return False
        return True

    def accepted(self, task: str) -> bool:
        """Whether ``task`` has a final frozen program (a task the campaign does not know is refused)."""
        if task not in self.store.tasks():
            raise _refuse(f"There is no task `{str(task)[:80]}` in this campaign; its tasks are {', '.join(self.store.tasks()) or 'none yet'}.", spent=False)
        return self._has_program(task)

    def accepted_tasks(self) -> list[str]:
        """The tasks with a final frozen program, in campaign order: those a copy can be made of and a gate can run on."""
        return [task for task in self.store.tasks() if self._has_program(task)]

    def offered(self, task: str) -> bool:
        """Whether what the Host holds of ``task`` is read: an accepted task always; one without an accepted program
        where the campaign offers it (``unresolved == "read"``)."""
        return self.accepted(task) or self.unresolved == "read"

    def program(self, task: str, *, reading: bool = False) -> FrozenProgram:
        """The task's final frozen program. For a task that ended without one: with ``reading`` and where the campaign
        offers it, its last submitted program (to be read, never to be lifted from, copied or run); otherwise a
        refusal in plain words, never a failure on the Host."""
        if self.accepted(task):
            return self.programs(task)
        if not reading or self.unresolved != "read":
            raise _refuse(UNACCEPTED_READ if self.unresolved == "read" else UNACCEPTED_CLOSED, spent=False)
        try:
            if self.submitted is None:
                raise KeyError(task)
            return self.submitted(task)
        except KeyError:
            raise _refuse(UNACCEPTED_NOT_KEPT, spent=False) from None

    def unaccepted_note(self, task: str) -> dict[str, Any]:
        """What an answer about ``task`` adds when the task has no accepted program; nothing for an accepted task."""
        return {} if self.accepted(task) else {"accepted_program": False, "told": UNACCEPTED_READ if self.unresolved == "read" else UNACCEPTED_CLOSED}

    def on_record(self, task: str) -> dict[str, Any]:
        """The plain answer about a task whose records are not offered: how much the Host holds of it."""
        runs = sum(1 for info in self.store.ingested().values() if info.get("task") == task)
        return {"task": task, **self.unaccepted_note(task), "units_on_record": len(self.store.units(task)), "runs_on_record": runs}

    def copy_of(self, ident: str) -> Copy:
        try:
            return self.code.copy(ident)
        except (FileNotFoundError, KeyError):
            raise _refuse(f"There is no copy `{str(ident)[:40]}`.", spent=False) from None

    def unit(self, ref: str) -> dict[str, Any]:
        try:
            return self.store.unit(ref)
        except KeyError:
            raise _refuse(f"There is no unit `{str(ref)[:120]}`; `units(task)` lists a task's units.", spent=False) from None

    def reserved(self) -> set[str]:
        """Every name a draft or a version of the store binds (a new draft takes none of them)."""
        names: set[str] = set()
        for entry in self.store.entries():
            names.add(entry["name"])
            for item in entry["versions"]:
                names |= set(item.get("functions") or ())
                if self.code.has_draft(item["version"]):
                    names |= self.code.draft(item["version"]).bound()
        return names


def _refuse(sentence: str, *, spent: bool = True) -> Exception:
    from friday_one.channel import Refusal

    return Refusal(sentence, spent=spent)


def _findings(findings: Sequence[str], what: str = "Nothing was changed") -> Exception:
    return _refuse(f"{what}. Findings ({len(findings)}): " + " | ".join(str(text) for text in findings))


def _reading_shown(reading: Any) -> Any:
    """The reading of a ledger row as a role is shown it. Under ``evidence.host_change: interrupted`` the row of a step the Host's own change came in is shown as
    the undetermined row it counts as (``reading``, beside the polarity ``0``), as 1.0 shows a step whose outcome could
    not be read: that a scene asked for a change is nothing the Curator is told (``stage_curate.HIDDEN_KEYS``)."""
    return "reading" if reading == forms.INTERRUPTED else reading


def _short(version: str | None) -> str | None:
    return None if version is None else str(version)[:12]


def _page(items: Sequence[Any], page: Any) -> tuple[list[Any], dict[str, int]]:
    number = max(1, int(page or 1))
    start = (number - 1) * PAGE
    return list(items[start:start + PAGE]), {"page": number, "pages": max(1, -(-len(items) // PAGE)), "total": len(items)}


# ----------------------------------------------------------------------------------------- sources of units and entries
def _function_source(program: str, name: str) -> str | None:
    tree = ast.parse(program)
    lines = [line.rstrip("\r\n") for line in lines_of(program)]  # the lines as the parser numbers them (a form feed in a text ends none)
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == name:
            first = min([node.lineno, *(item.lineno for item in node.decorator_list)])
            while first > 1 and lines[first - 2].lstrip().startswith("#"):  # the comment just above it is part of it
                first -= 1
            return "\n".join(lines[first - 1:node.end_lineno])
    return None


def unit_source(cur: Curation, unit: Mapping[str, Any]) -> str:
    if unit["kind"] in _store.CLAIM_KINDS:
        return planning_view.source(cur, unit)
    frozen = transfer.unit_program(cur, unit["task"])  # the program the unit is a record of (`transfer.adoption`); 1.0: the task's program
    if unit["kind"] == "function":
        return _function_source(frozen.program, unit["name"]) or ""
    model = frozen.model() or {}
    element = next((item for item in model.get("skills") or () if isinstance(item, Mapping) and item.get("name") == unit.get("skill", unit["name"])), {})
    parts = ["# its element of the declaration:\n# " + json.dumps(element, ensure_ascii=False)]
    for name in unit.get("own_functions") or ():
        text = _function_source(frozen.program, name)
        if text:
            parts.append(text)
    return "\n\n".join(parts)


def _source_of(cur: Curation, ref: str) -> tuple[str, str]:
    """``(label, source)`` of a unit ref, an entry (id or name) or a copy id."""
    if ":" in ref:
        unit = cur.unit(ref)
        return ref, unit_source(cur, unit)
    entry = cur.entry(ref)
    _version, draft = cur.draft(entry)
    return entry["name"], draft.source + ("\n# catalog: " + json.dumps(draft.catalog, ensure_ascii=False) if draft.catalog else "")


def _tokens(text: str) -> list[str]:
    try:
        text = ast.unparse(ast.parse(text))
    except SyntaxError:
        pass
    return _TOKEN.findall(text)


def similarity(a: str, b: str) -> float:
    return round(difflib.SequenceMatcher(None, _tokens(a), _tokens(b), autojunk=False).ratio(), 3)


def _statements(text: str) -> list[str]:
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return [line for line in text.splitlines() if line.strip()]
    found: list[str] = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            found.append(f"def {node.name}({ast.unparse(node.args)})")
            found += ["    " + ast.unparse(item).replace("\n", "\n    ") for item in node.body]
        else:
            found.append(ast.unparse(node))
    return found


def _constants_and_names(text: str) -> tuple[set[str], set[str]]:
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return set(), set()
    constants = {repr(node.value) for node in ast.walk(tree) if isinstance(node, ast.Constant)}
    names = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)} | {node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)} | {
        node.arg for node in ast.walk(tree) if isinstance(node, ast.arg)} | {node.name for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)}
    return constants, names


def residual(a: str, b: str) -> dict[str, Any]:
    """The aligned statements of two sources and what differs: constants, names, order, statements on one side only."""
    left, right = _statements(a), _statements(b)
    matcher = difflib.SequenceMatcher(None, left, right, autojunk=False)
    aligned: list[dict[str, Any]] = []
    one_side_a: list[str] = []
    one_side_b: list[str] = []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            aligned.append({"same": i2 - i1, "a": [i1 + 1, i2], "b": [j1 + 1, j2]})
        elif tag == "replace":
            for offset in range(max(i2 - i1, j2 - j1)):
                aligned.append({"a": left[i1 + offset] if i1 + offset < i2 else None, "b": right[j1 + offset] if j1 + offset < j2 else None})
        elif tag == "delete":
            one_side_a += left[i1:i2]
        else:
            one_side_b += right[j1:j2]
    moved = sorted(set(one_side_a) & set(one_side_b))
    ca, na = _constants_and_names(a)
    cb, nb = _constants_and_names(b)
    return {
        "statements": {"a": len(left), "b": len(right), "same_in_order": sum(item.get("same", 0) for item in aligned)},
        "aligned": aligned,
        "constants": {"only_a": sorted(ca - cb), "only_b": sorted(cb - ca)},
        "names": {"only_a": sorted(na - nb), "only_b": sorted(nb - na)},
        "order": moved,
        "only_a": [text for text in one_side_a if text not in moved],
        "only_b": [text for text in one_side_b if text not in moved],
    }


# ----------------------------------------------------------------------------------------- the tools
def _cost(cur: Curation, ref: str, *, whole: bool = False, tasks: Sequence[str] | None = None) -> dict[str, Any] | None:
    """What verifying an entry or a hypothesis would still cost in episodes (:func:`metrics.verification_cost`), small:
    the least in all, for its source gate and for the cheapest second task (its phase and count, no task named: a task
    the Curator has not taken up is never pointed at), and whether it fits what the round has left. ``whole``: with the
    round's figures and how it is counted. ``tasks``: the accepted tasks, when the caller has them already."""
    from friday_one.curation import metrics

    if not re.fullmatch(r"[EH]\d{4,}", str(ref)):
        return None
    try:
        # Counted on the tasks a copy can be made of: a task that ended without an accepted program is never one of them.
        told = metrics.verification_cost(cur.store, cur.gate, str(ref), tasks=cur.accepted_tasks() if tasks is None else tasks)
    except KeyError:
        return None

    def part(item: Mapping[str, Any] | None) -> dict[str, Any] | None:
        return None if item is None else {key: item[key] for key in ("phase", "at_least") if key in item}

    small = {"at_least": told.get("episodes_at_least"), "source_gate": part(told.get("source")), "second_task": part(told.get("second_task")),
             "fits_this_round": told.get("fits_this_round")}
    if whole:
        small.update({key: told[key] for key in ("round_left", "round_limit", "how", "note") if key in told})
    return small


LISTED_MOST = 8  # the families the worklist writes out at most (`curator.candidates`); how many more there are is said
LISTED_KINDS = {"atom": "condition, prediction or check", "component": "other function"}  # the two kinds of a listed function, as the session reads them


def _families_joined(cur: Curation) -> list[dict[str, Any]]:
    """Under ``curator.candidates`` ``listed`` or ``ranked``: the families the task just finished joined, as the Host
    measured them before the round's session (:mod:`friday_one.curation.candidates`): functions of two tasks at least
    that are one once names and constants are set aside and that no entry holds. ``listed``: in the order of the
    records. ``ranked``: by the order value the measurement wrote (the tasks against the least episodes of a test and
    how much of the kind was investigated), the greatest first, equal ones in the order of the records. Every family
    the task joined is here: nothing chooses among them. Skills alike by what they read and predict are never listed
    (what they read and predict tells alike ones from others only weakly)."""
    from friday_one.curation import candidates

    how = cur.option("curator.candidates")
    if how not in ("listed", "ranked") or not cur.task:
        return []
    lines = [line for line in candidates.read(cur.store) if line.get("round") == cur.task and line.get("kind") == "family"]
    return sorted(lines, key=lambda line: -(line.get("order") or 0.0)) if how == "ranked" else lines


def _listed(cur: Curation) -> dict[str, Any]:
    """What the worklist says of the families joined: at most :data:`LISTED_MOST` written out, each with its units (those
    of the task just finished first), its kind, the tasks, what differs by kind, its size, the least episodes a test
    would cost, and the disposition its unit of this task has; ``more``: those not written out. ``first``: the unit of
    this task in the first written-out item of each kind; ``owed`` (``curator.exploration: floor``): those of them
    that have no disposition. ``skills``: the skills of the task whose functions appear together in a skill of another
    task (:func:`_together`); each is a skill of the task just finished and gets its disposition by rule 4, as in 1.0.
    ``library_use`` of an item (``curator.library_use: shown``): where a unit of this task is the program's own code
    like an entry of the library it was written under, what the Host's record says of the two
    (:meth:`friday_one.library_use.Shown.refs`, the Actor track's); an item without such a unit has no such key."""
    lines = _families_joined(cur)
    units = {unit["ref"]: unit for unit in cur.store.units(cur.task)} if lines else {}
    items, first = [], {}
    for line in lines[:LISTED_MOST]:
        refs = [str(ref) for ref in line.get("refs") or ()]
        mine = [ref for ref in refs if ref in units]
        kind = LISTED_KINDS.get(str(line.get("class")), LISTED_KINDS["component"])
        disposition = (units[mine[0]].get("disposition") or {}) if mine else {}
        used = [] if cur.library_use is None else cur.library_use.refs(mine)
        items.append({"units": [*mine, *[ref for ref in refs if ref not in units]], "kind": kind, "tasks": line.get("support"), "differs": dict(line.get("holes") or {}),
                      "nodes": line.get("nodes"), "episodes_at_least": line.get("episodes"), "disposition": disposition.get("what"), **({"library_use": used} if used else {})})
        if mine:
            first.setdefault(kind, mine[0])
    floor = cur.option("curator.exploration") == "floor"
    return {"items": items, "more": max(0, len(lines) - LISTED_MOST), "families": [str(line.get("item")) for line in lines[:LISTED_MOST]], "first": list(first.values()),
            "owed": [ref for ref in first.values() if not units[ref].get("disposition")] if floor else [], "skills": _together(cur)}


TOGETHER_LEAST = 2  # the fewest functions of one skill that have the code of functions of one skill of another task for the two to be listed
TOGETHER_WITH = 2   # the skills of other tasks written out for one skill


def _together(cur: Curation) -> list[dict[str, Any]]:
    """Under ``curator.candidates`` ``listed`` or ``ranked``: the skills of the task just finished whose functions appear
    together in a skill of another task (the PI's fourth addendum, item 4: "components that repeatedly appear together
    across tasks"). Read from two records alone: the round's families (functions of two tasks at least that are one once
    names and constants are set aside, of the size that counts, held by no entry) and each skill unit's own account of
    the functions its parts name and reach. A skill is here when :data:`TOGETHER_LEAST` families at least have a member
    among its functions and a member among the functions of one skill of another task.

    ``parts``: how many functions each part of the skill has (``called``: reached, and named by no part); ``with``: such
    skills of other tasks, each with the functions of this skill it shares, by part: at most :data:`TOGETHER_WITH`
    written out, in the order of the tasks (``listed``) or the one with the most first (``ranked``); ``tasks``: the tasks
    with such a skill. Every skill the rule finds is here: nothing chooses among them, and a part that is not under
    ``same`` is other code, shorter than what counts, or held by an entry already."""
    how = cur.option("curator.candidates")
    if how not in ("listed", "ranked") or not cur.task:
        return []
    from friday_one.curation import candidates

    members: list[dict[str, list[str]]] = []
    for line in candidates.read(cur.store):
        if line.get("round") == cur.task and line.get("kind") == "family":
            by_task: dict[str, list[str]] = {}
            for ref in line.get("refs") or ():
                task, _colon, name = str(ref).rpartition(":")
                by_task.setdefault(task, []).append(name)
            members.append(by_task)
    if len(members) < TOGETHER_LEAST:
        return []
    known: dict[str, list[dict[str, Any]]] = {}

    def skills(task: str) -> list[dict[str, Any]]:
        if task not in known:
            known[task] = [unit for unit in cur.store.units(task) if unit["kind"] == "skill"]
        return known[task]

    others = [task for task in cur.store.tasks() if task != cur.task and any(task in by_task for by_task in members)]
    found = []
    for unit in skills(cur.task):
        own = list(unit.get("own_functions") or ())
        parts = {part: [name for name in names if name in own] for part, names in (unit.get("parts") or {}).items()}
        parts["called"] = [name for name in own if not any(name in names for names in parts.values())]
        mine = [(by_task, next(name for name in own if name in by_task[cur.task])) for by_task in members if set(own) & set(by_task.get(cur.task, ()))]
        if len(mine) < TOGETHER_LEAST:
            continue
        partners = []
        for task in others:
            for other in skills(task):
                theirs = set(other.get("own_functions") or ())
                same = [name for by_task, name in mine if theirs & set(by_task.get(task, ()))]
                if len(same) >= TOGETHER_LEAST:
                    partners.append({"skill": other["ref"], "same": {part: [name for name in names if name in same] for part, names in parts.items() if set(names) & set(same)}})
        if not partners:
            continue
        if how == "ranked":  # equal ones stay in the order of the tasks
            partners.sort(key=lambda told: -sum(len(names) for names in told["same"].values()))
        found.append({"skill": unit["ref"], "parts": {part: len(names) for part, names in parts.items()}, "with": partners[:TOGETHER_WITH],
                      "tasks": len({str(told["skill"]).rsplit(":", 1)[0] for told in partners}), "disposition": (unit.get("disposition") or {}).get("what")})
    return found


def _reopened(cur: Curation) -> list[dict[str, Any]]:
    """Under ``curator.reopen: events``: what an earlier round decided and a record was added on since.

    - A unit an earlier round left in its task (``keep_local``) whose family a function of the task just finished
      joined: from the round's lines of the Host's measurement, whatever ``curator.candidates`` is.
    - An entry with two runs of one statement that say otherwise under one binding, one of them recorded in this round:
      track D's :func:`friday_one.applicability.conflicts` on the rows of the entry's current version that count and
      keep their binding. Two such runs say that something the binding does not carry decides the outcome. Rows of
      held-back starts are never among them.

    Both are computed from records alone and each appears in the round its record appears in; the list is in the
    order of the records."""
    if cur.option("curator.reopen") != "events" or not cur.task:
        return []
    from friday_one import applicability
    from friday_one.curation import candidates
    from friday_one.curation import store as st

    found: list[dict[str, Any]] = []
    for line in candidates.read(cur.store):
        if line.get("round") != cur.task or line.get("kind") != "family":
            continue
        joined = [str(ref) for ref in line.get("refs") or () if str(ref).startswith(f"{cur.task}:")]
        for ref in line.get("kept_local_before") or ():
            found.append({"unit": str(ref), "why": "a function of the task just finished has the same code once names and constants are set aside", "with": joined})
    marks, hidden, outcome = cur.store.marks(), cur.hidden_runs(), {"+": applicability.SUPPORTED, "-": applicability.CONTRADICTED}
    for entry in cur.store.entries():
        version = None if entry.get("withdrawn") else cur.store.current_version(entry["id"])
        if version is None:
            continue
        rows = [row for row in cur.store.rows(entry["id"], version["version"])
                if row.get("program_role") in st.COUNTED_ROLES and isinstance((row.get("detail") or {}).get("binding"), Mapping)
                and row.get("set") != "confirmation" and row["run"] not in hidden]
        new = {row["id"] for row in rows if row.get("round") == cur.store.round}
        if not new:
            continue
        told = [{"id": row["id"], "skill": entry["id"], "kind": "claim", "name": row["claim"], "identity": version["version"], "situation": row["run"],
                 "outcome": outcome.get(cur.store.effective_polarity(row, marks)), "context": row["detail"]["binding"]} for row in rows]
        for pair in applicability.conflicts(told):
            if {pair["supported"], pair["contradicted"]} & new:
                found.append({"entry": entry["id"], "name": entry["name"], "version": _short(version["version"]), "claim": pair["claim"].split("/", 2)[2],
                              "why": "two runs say otherwise of this statement under one binding", "for": pair["supported"], "against": pair["contradicted"]})
    return found


def _told_once(cur: Curation, kind: str, told: Mapping[str, Any]) -> None:
    """Keep on the round's record what the worklist listed by itself, once for each thing it listed (a worklist asked
    for again adds no line; what the Host listed is then read from the record, never from a session's words)."""
    line = {"kind": kind, "round": cur.store.round, **dict(told)}
    if line not in cur.notes():
        cur.note(line)


def _worklist(cur: Curation, args: Mapping[str, Any]) -> dict[str, Any]:
    from friday_one.curation import conflicts, index, metrics, states

    derived = states.derive_all(cur.store, write=False)
    skills = []
    # The skills listed are those `close_round` asks for: the ones of the task just finished. A round without a current task (after
    # a task that ended without an accepted program) owes none; 1.0 listed there every skill of every task that had none.
    # The open conflicts are listed beside them, and closing asks for none (:mod:`friday_one.curation.conflicts`).
    for task in ([cur.task] if cur.task else []):
        skills += [unit["ref"] for unit in cur.store.units(task) if unit["kind"] == "skill" and not unit.get("disposition")]
    must = {
        "skills_to_dispose": skills,
        "open_conflicts": [{"event": event["id"], "kind": event["kind"], "entry": event.get("entry"), "version": _short(event.get("version")), "task": event.get("task"),
                            "rows": list(event.get("rows") or ())} for event in conflicts.open_events(cur.store, blocking=True)],
    }
    accepted = cur.accepted_tasks()
    items = [{**{key: item[key] for key in index.STATED_FIELDS}, "episodes": _cost(cur, item["item"], tasks=accepted)} for item in index.stated_items(cur.store, derived)]
    held = [{"item": told.item, "reason": told.reason} for told in derived if told.kind == "hypothesis" and told.state == "held"]
    recorded = [{"event": event["id"], "kind": event["kind"], "entry": event.get("entry"), "task": event.get("task")}
                for event in conflicts.open_events(cur.store, blocking=False) if event["kind"] in ("friction", "gap", "unblock", "tried_dropped", "kept_unmet")]
    budget: dict[str, Any] = {"episodes": None if cur.gate is None else cur.gate.allowance.state(), "episodes_how": metrics.COST_HOW}
    if cur.budgets is not None:
        budget.update(dict(cur.budgets()))
    optional: dict[str, Any] = {"held": held, "recorded_events": recorded}
    if cur.unresolved == "read":
        # Where the campaign offers them: the tasks whose last submitted program can be read, in campaign order.
        optional["tasks_without_accepted_program"] = [{key: value for key, value in cur.on_record(task).items() if key in ("task", "units_on_record", "runs_on_record")}
                                                      for task in cur.store.tasks() if task not in accepted]
    more: dict[str, Any] = {}
    if cur.option("curator.candidates") in ("listed", "ranked"):  # what the Host lists by itself: every family the task joined, and no choice among them
        listed = _listed(cur)
        more["listed"] = {"items": listed["items"], "more": listed["more"], "skills": listed["skills"]}
        if cur.option("curator.exploration") == "floor":
            must["listed_to_dispose"] = listed["owed"]
        _told_once(cur, "listed", {"how": cur.option("curator.candidates"), "families": listed["families"], "more": listed["more"], "first": listed["first"],
                                   "skills": [{"skill": told["skill"], "with": [other["skill"] for other in told["with"]], "tasks": told["tasks"]} for told in listed["skills"]],
                                   "floor": cur.option("curator.exploration") == "floor"})
    if cur.option("curator.reopen") == "events":
        more["reopened"] = _reopened(cur)
        _told_once(cur, "reopened", {"items": more["reopened"]})
    return {
        "must": must,
        "ready": items,
        **more,
        "optional": optional,
        "budget": budget,
    }


def _units(cur: Curation, args: Mapping[str, Any]) -> dict[str, Any]:
    task = str(args["task"])
    if not cur.offered(task):
        return cur.on_record(task)
    units = []
    claims = planning_view.lines(cur, task) if planning_view.on(cur) else {}  # skill -> the lines of its conditions and effects (``curator.planning_view``)
    for unit in cur.store.units(task):
        units.append({
            "ref": unit["ref"], "kind": unit["kind"], "name": unit["name"], "lines": unit["lines"], "interface": unit["interface"],
            "role_in_declaration": unit.get("role_in_declaration"), "executed_in": unit.get("executed_in") or [],
            "disposition": None if not unit.get("disposition") else {k: unit["disposition"].get(k) for k in ("what", "ref", "ground", "why")},
            **({"own_functions": unit.get("own_functions")} if unit["kind"] == "skill" else {}),
            **({"claims": claims[unit["name"]]} if unit["kind"] == "skill" and unit["name"] in claims else {}),
            **transfer.since(cur, unit, told=False),
        })
    return {"task": task, "units": units, **({"notes": [told_texts.NOT_EXECUTED]} if claims else {}), **cur.unaccepted_note(task), **transfer.since_told(units)}


def _origin_shown(origin: Any) -> Any:
    """A version's origin as a session reads it: what Friday 1.0 kept of it, and not what the Host measured of an edit
    beside it (:func:`_edited`, :data:`ORIGIN_MEASURED`), which names functions of other tasks."""
    return {key: value for key, value in origin.items() if key not in ORIGIN_MEASURED} if isinstance(origin, Mapping) else origin


def _show(cur: Curation, args: Mapping[str, Any]) -> dict[str, Any]:
    from friday_one.curation import states

    ref = str(args["ref"])
    if ":" in ref:
        unit = cur.unit(ref)
        shown = {"unit": ref, "kind": unit["kind"], "lines": unit["lines"], "interface": unit["interface"], "source": unit_source(cur, unit), **cur.unaccepted_note(unit["task"]), **transfer.since(cur, unit)}
        cur.opening(ref)
        return shown
    if _COPY_ID.fullmatch(ref):
        copy = cur.copy_of(ref)
        cur.opening(ref)
        return {"copy": ref, "task": copy.task, "role": copy.role, "removed": list(copy.removed), "added": list(copy.added), "references": {k: list(v) for k, v in copy.references.items()},
                "lines_displaced": copy.displaced_lines, "findings": list(copy.findings), "notes": list(copy.notes), "program": copy.program,
                "declaration": copy.declaration}
    entry = cur.entry(ref)
    try:
        drafted: Any = cur.draft(entry, args.get("version"))
    except Exception as refused:  # noqa: BLE001 - an entry the Host met in a run and no one lifted has no draft
        drafted = refused
    # The scope sentences are read for the version shown (else the current one), as the card of that version reads them.
    for_version = drafted[0]["version"] if isinstance(drafted, tuple) else (cur.store.current_version(entry["id"]) or {}).get("version")
    told: dict[str, Any] = {
        "entry": entry["id"], "name": entry["name"], "kind": entry["kind"], "contract": entry["contract"], "source_tasks": entry["source_tasks"],
        "versions": [{"version": _short(item["version"]), "ordinal": item["ordinal"], "status": item["status"], "lines": item["lines"], "depends_on": item["depends_on"],
                      "from": _origin_shown(item.get("from"))} for item in entry["versions"]],
        "scope": [{"id": item["id"], "text": item["text"], "type": item["type"], "rows": item["rows"]} for item in states.scope_of(cur.store, entry["id"], for_version)],
        "copies": [{"task": item["task"], "copy": item["id"], "role": item["role"]} for item in entry.get("copies") or ()],
        "withdrawn": entry.get("withdrawn"), "label": states.label(cur.store, entry["id"]),
    }
    if isinstance(drafted, tuple):
        version, draft = drafted
        told["shown_version"] = _short(version["version"])
        told["source"] = draft.source
        if draft.catalog is not None:
            told["catalog"] = draft.catalog
        cur.opening(entry["id"], entry["name"])
    else:
        told["source"] = None
        told["why_no_source"] = str(getattr(drafted, "sentence", drafted))
    used = None if cur.library_use is None else cur.library_use.entry(entry["name"])
    if used is not None:
        told["library_use"] = used
    return told


def _candidates(cur: Curation, scope: str) -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    if scope in ("units", "all"):
        for task in cur.store.tasks():
            for unit in cur.store.units(task):
                try:
                    found.append((unit["ref"], unit_source(cur, unit)))
                except Exception:  # noqa: BLE001 - a task whose program is not at hand is left out and said
                    found.append((unit["ref"], ""))
    if scope in ("entries", "all"):
        for entry in cur.store.entries():
            try:
                _version, draft = cur.draft(entry)
                found.append((entry["name"], draft.source))
            except Exception:  # noqa: BLE001
                continue
    return found


def _similar_code(cur: Curation, args: Mapping[str, Any]) -> dict[str, Any]:
    if bool(args.get("ref")) == bool(args.get("source")):
        raise _refuse("Name one unit or entry (`ref`) or paste a source (`source`), not both and not neither.", spent=False)
    planning_view.refuse_claims(cur, "similar_code", args.get("ref"))
    scope = str(args.get("scope") or "all")
    if scope not in ("units", "entries", "all"):
        raise _refuse("`scope` is units, entries or all.", spent=False)
    if cur.option("curator.similarity") == "structure":
        from friday_one.curation import likeness

        return likeness.similar_code(cur, args.get("ref"), args.get("source"), scope, float(args.get("min_similarity", likeness.LISTED)), args.get("page"), _page, _refuse)
    threshold = float(args.get("min_similarity", MIN_SIMILARITY))
    label, source = (str(args["ref"]), _source_of(cur, str(args["ref"]))[1]) if args.get("ref") else ("the pasted source", str(args["source"]))
    matches = []
    unread = []
    for ref, text in _candidates(cur, scope):
        if ref == label:
            continue
        if not text:
            unread.append(ref)
            continue
        value = similarity(source, text)
        if value >= threshold:
            matches.append({"ref": ref, "similarity": value})
    shown, paging = _page(matches, args.get("page"))
    return {"like": label, "min_similarity": threshold, "order": "tasks in campaign order, then entries in the order they were made", "matches": shown, **paging,
            **({"not_read": unread} if unread else {}), **transfer.since_of(cur, [label, *(row["ref"] for row in shown)])}


def _compare(cur: Curation, args: Mapping[str, Any]) -> dict[str, Any]:
    planning_view.refuse_claims(cur, "compare", args["a"], args["b"])
    if cur.option("curator.similarity") == "structure":
        from friday_one.curation import likeness

        return likeness.compare(cur, str(args["a"]), str(args["b"]))
    a_label, a = _source_of(cur, str(args["a"]))
    b_label, b = _source_of(cur, str(args["b"]))
    cur.opening(args["a"], a_label, args["b"], b_label)
    return {"a": a_label, "b": b_label, "similarity": similarity(a, b), **residual(a, b), **transfer.since_of(cur, [a_label, b_label])}


def _shared_use(cur: Curation, args: Mapping[str, Any]) -> dict[str, Any]:
    from friday_one.curation import store as st

    name = str(args["function"])
    entry = cur.store.entry_by_name(name)
    if entry is None:
        raise _refuse(f"The library has no function `{name[:80]}` on record.", spent=False)
    hidden = cur.hidden_runs()
    by_task: dict[str, dict[str, Any]] = {}
    for row in cur.store.rows(entry["id"], claim="executes"):
        if row["polarity"] != "+" or row["program_role"] not in st.COUNTED_ROLES or row["run"] in hidden or row.get("set") == "confirmation":
            continue
        locus = row.get("locus") or {}
        under = locus.get("under")
        skill = locus.get("skill") or (under.get("skill") if isinstance(under, Mapping) else None)
        told = by_task.setdefault(row["task"], {"task": row["task"], "skills": {}, "outside_a_step": []})
        if skill:
            told["skills"].setdefault(skill, []).append(row["run"])
        else:
            told["outside_a_step"].append(row["run"])
    ordered = sorted(by_task.values(), key=lambda item: cur.store.task_index(item["task"]) if item["task"] in cur.store.tasks() else 10**6)
    return {"function": name, "entry": entry["id"], "tasks": [{"task": item["task"], "skills": [{"skill": k, "runs": sorted(set(v))} for k, v in item["skills"].items()],
                                                              "outside_a_step": sorted(set(item["outside_a_step"]))} for item in ordered]}


def _ledger(cur: Curation, args: Mapping[str, Any]) -> dict[str, Any]:
    entry = cur.entry(str(args["entry"]))
    version = None
    if args.get("version"):
        found = [item["version"] for item in entry["versions"] if item["version"].startswith(str(args["version"])) or f"v{item['ordinal']}" == args["version"]]
        if not found:
            raise _refuse(f"`{entry['name']}` has no version `{str(args['version'])[:20]}`.", spent=False)
        version = found[0]
    hidden = cur.hidden_runs()
    rows = cur.store.rows(entry["id"], version, claim=args.get("claim") or None, task=args.get("task") or None)
    marks = cur.store.marks()
    held_back: dict[str, int] = {"rows": 0, "+": 0, "-": 0, "0": 0}
    shown = []
    for row in rows:
        polarity = cur.store.effective_polarity(row, marks)
        if row.get("set") == "confirmation" or row["run"] in hidden:
            held_back["rows"] += 1
            held_back[polarity] += 1
            continue
        shown.append({"id": row["id"], "version": _short(row["version"]), "claim": row["claim"], "task": row["task"], "start": cur.start_shown(row["task"], row.get("start")), "run": row["run"],
                      "program_role": row["program_role"], "polarity": polarity, "grade": row["grade"], "independence": row["independence"], "reading": _reading_shown(row.get("reading")),
                      "set": row.get("set"), "experiment": row.get("experiment"), "locus": _locus(cur, row), "marks": [mark["mark"] for mark in marks.get(row["id"], ())]})
    page, paging = _page(shown, args.get("page"))
    counters = [{"version": _short(key[1]), "claim": key[2], "task": key[3], "grade": key[4], "role_class": key[5], **{k: told[k] for k in ("n+", "n-", "n0")},
                 "starts": len(told["starts"])} for key, told in cur.store.counters().items() if key[0] == entry["id"] and (version is None or key[1] == version)]
    return {"entry": entry["id"], "name": entry["name"], "counters": counters, "rows": page, **paging,
            **({"held_back_starts": held_back} if held_back["rows"] else {}),
            **carried.told(cur.store, entry, version=version, claim=args.get("claim") or None, task=args.get("task") or None, page=args.get("page"))}


def _locus(cur: Curation, row: Mapping[str, Any]) -> Any:
    locus = row.get("locus")
    if isinstance(locus, Mapping) and "start" in locus:
        return {**locus, "start": cur.start_shown(row["task"], locus["start"])}
    return locus


def _gain(cur: Curation, args: Mapping[str, Any]) -> dict[str, Any]:
    from friday_one.curation import index

    ref = str(args["ref"])
    if re.fullmatch(r"H\d{4,}", ref):
        try:
            told = cur.store.hypothesis(ref)
        except KeyError:
            raise _refuse(f"There is no hypothesis `{ref}`.", spent=False) from None
        planning_view.refuse_claims(cur, "gain", *(told.get("anchors") or ()))
        per_task: dict[str, int] = {}
        for anchor in told.get("anchors") or ():
            try:
                unit = cur.store.unit(anchor)
            except KeyError:
                continue
            per_task[unit["task"]] = per_task.get(unit["task"], 0) + int(unit["lines"])
        own = max(per_task.values()) if per_task else 0
        return {"hypothesis": ref, "lines_of_anchors_by_task": per_task, "own_lines_if_one_anchor_became_the_entry": own,
                "prospective_gain": sum(per_task.values()) - own, "how": "lines of the anchored units, minus the largest anchor (the entry's own size if it were lifted as it is)",
                "episodes": _cost(cur, ref, whole=True)}
    entry = cur.entry(ref)
    current = cur.store.current_version(entry["id"])
    own = index.own_lines(cur.store, entry["id"], None if current is None else current["version"]) if current is not None else 0
    displaced: dict[str, int] = {}
    for item in entry.get("copies") or ():
        try:
            displaced[item["task"]] = max(displaced.get(item["task"], 0), cur.code.copy(item["id"]).displaced_lines)
        except (FileNotFoundError, KeyError):
            continue
    adopting = sorted({row["task"] for row in cur.store.rows(entry["id"], claim="executes") if row["polarity"] == "+" and row["program_role"] == "own_frozen"
                       and row["task"] not in entry["source_tasks"]}, key=lambda task: cur.store.task_index(task) if task in cur.store.tasks() else 10**6)
    return {"entry": entry["id"], "name": entry["name"], "own_lines": own, "lines_displaced_by_task": displaced, "adopting_tasks": adopting,
            "realised_gain": sum(displaced.values()) - own if displaced else None,
            "how": "lines the copies took out of their programs, by task, minus the entry's own lines; tasks whose own frozen program entered it",
            "episodes": _cost(cur, entry["id"], whole=True)}


def _runs(cur: Curation, args: Mapping[str, Any]) -> dict[str, Any]:
    task = str(args["task"])
    if not cur.offered(task):
        return cur.on_record(task)
    hidden = cur.hidden_runs()
    words = str(args.get("filter") or "").lower()
    found = []
    for name, info in cur.store.ingested().items():
        if info.get("task") != task or name in hidden or info.get("set") == "confirmation":
            continue
        told = {"run": name, "program_role": info.get("program_role"), "valid": info.get("valid"), "met": info.get("met"), "set": info.get("set"),
                "experiment": info.get("experiment"), "purpose": info.get("purpose"), "start": cur.start_shown(task, info.get("start")), "rows": info.get("rows")}
        if words and words not in json.dumps(told, ensure_ascii=False).lower():
            continue
        found.append(told)
    page, paging = _page(found, args.get("page"))
    return {"task": task, "runs": page, **paging, **cur.unaccepted_note(task)}


def _run(cur: Curation, args: Mapping[str, Any]) -> Any:
    name, what = str(args["id"]), str(args.get("what") or "steps")
    if name in cur.hidden_runs():
        raise _refuse("That run is not one this session may read.", spent=False)
    info = cur.store.ingested().get(name)
    if info is None:
        raise _refuse(f"There is no run `{name[:80]}` in the ledger; `runs(task)` lists a task's runs.", spent=False)
    if info.get("set") == "confirmation":
        raise _refuse("That run is not one this session may read.", spent=False)
    rows = [{"id": row["id"], "entry": row["entry"], "claim": row["claim"], "polarity": row["polarity"], "locus": _locus(cur, row)} for row in cur.store.rows(run=name)]
    told: dict[str, Any] = {"run": name, "task": info.get("task"), "valid": info.get("valid"), "met": info.get("met"), "start": cur.start_shown(str(info.get("task")), info.get("start")),
                            "rows": rows}
    if cur.run_reader is not None:
        told[what] = cur.run_reader(name, what)
    cur.opening(name)
    return told


def _search(cur: Curation, args: Mapping[str, Any]) -> dict[str, Any]:
    found = cur.store.search(str(args["text"]))
    page, paging = _page(found, args.get("page"))
    return {"text": str(args["text"]), "found": page, **paging}


def opened(cur: Curation) -> set[str]:
    """What the session was shown in this round, from the Host's record of it: units, entries (id and name), copies, runs."""
    return {str(ref) for line in cur.notes() if line.get("kind") == "opened" for ref in line.get("refs") or ()}


def _unresolved_records(cur: Curation, args: Mapping[str, Any]) -> list[str]:
    """Under ``curator.shown_ground: resolved``: the finding for the records of a `shown` ground that name nothing the Host can find."""
    if cur.option("curator.shown_ground") != "resolved" or args.get("what") != "keep_local" or args.get("ground") != "shown":
        return []
    try:
        ran = set(cur.store.unit(str(args["unit"])).get("executed_in") or ())
    except KeyError:
        return []  # the store says that there is no such unit
    seen = opened(cur)
    loose = [record for record in args.get("records") or () if isinstance(record, str) and record
             and not (record in ran or record in seen or cur.store.row_or_none(record) is not None)]
    return [SHOWN_RESOLVES + " None of these: " + ", ".join(f"`{record[:80]}`" for record in loose)] if loose else []


def _dispose(cur: Curation, args: Mapping[str, Any]) -> dict[str, Any]:
    told = cur.store.dispose(str(args["unit"]), str(args["what"]), ground=args.get("ground"), why=str(args.get("why") or ""), records=list(args.get("records") or ()),
                             target=args.get("target"), by="curator", findings=_unresolved_records(cur, args))
    return {"unit": args["unit"], "disposition": {k: told.get(k) for k in ("what", "ref", "ground", "why", "records")}}


# The form of a hypothesis, told before a call (register C-05). In 1.0 the tool named `needs` and `caller_supplies` and a
# session learnt what each takes from a refusal. What is told is what the store checks (curation/store.py: ``NEEDS``,
# ``DIFFERENCE_CLASSES``) and what the Host reads of it (curation/states.py: the states a need can ask for; `other` and a
# sentence of `reopen_if` are never read as met). ``NEED_FORMS`` holds one need of each kind as it is written; a test
# writes a hypothesis from each and has it accepted at the first call. The forms are told in the schema's own words
# (``description`` only: no ``type``, ``enum`` or ``required`` below ``hypothesis``), so that the Host refuses nothing
# before the handler and every finding still comes at once, from the store.
NEED_FORMS: tuple[dict[str, Any], ...] = (
    {"what": "entry_state", "entry": "<the id of an entry>", "at_least": _states.NEED_STATES[0]},
    {"what": "eligible_starts", "task": "<a task>", "at_least": 3},
    {"what": "anchors_in_tasks", "at_least": 2},
    {"what": "executed", "unit": "<task>:<name>", "runs_at_least": 1},
    {"what": "other", "text": "<what has to hold, in a sentence>"},
)
NEEDS_FORM = (
    "list of objects, empty when nothing is awaited; the host holds the hypothesis until every one is met. Each is one of: "
    "{what: entry_state, entry: the id of an entry, at_least: " + " or ".join(_states.NEED_STATES) + "}; "
    "{what: eligible_starts, task, at_least: a count of the host's starts that the task's program met}; "
    "{what: anchors_in_tasks, at_least: a count of the tasks the anchors come from}; "
    "{what: executed, unit, runs_at_least: a count of the runs that executed the unit}; "
    "{what: other, text: a sentence}, which the host never reads as met: change `needs` when it holds"
)
SUPPLIES_FORM = (
    "optional list of objects, one for each difference between the anchors that a caller would supply: {class, what}, the class one of "
    + ", ".join(_store.DIFFERENCE_CLASSES) + "; one of class separate also names the code or the run that shows it (`shown_by`)"
)
REOPEN_FORM = "optional: a list of objects as in `needs` (the host reopens a withdrawn hypothesis when every one is met), or a sentence, which the host does not read"
NEVER_MET = "A need `entry_state` with `at_least` {given} is never met: it can ask for " + " or ".join(_states.NEED_STATES) + "."
_HYPOTHESIS = {"type": "object", "properties": {
    "title": {"description": "text"},
    "kind": {"description": "text: " + " or ".join(_store.HYPOTHESIS_KINDS)},
    "anchors": {"description": "list of units (`<task>:<name>`), each executed in a run on record"},
    "refuted_by": {"description": "text: what would refute it"},
    "needs": {"description": NEEDS_FORM},
    "entry_sketch": {"description": "optional text"},
    "caller_supplies": {"description": SUPPLIES_FORM},
    "reopen_if": {"description": REOPEN_FORM},
}}
_HYPOTHESIS_PATCH = {"type": "object", "description": (
    "object with any of: add_anchors (list of units); needs, refuted_by, entry_sketch, caller_supplies, reopen_if, title (each as `state_hypothesis` takes it); "
    "withdraw (true, with `why`); reopen (true, with `records` citing a run the decision was not made on); realised_as (the id of an entry)")}


def _never_met(told: Mapping[str, Any]) -> dict[str, str]:
    """A note for a need that names a state no entry is read to reach (1.0 takes it and never meets it)."""
    listed = [*(told.get("needs") or ()), *(told["reopen_if"] if isinstance(told.get("reopen_if"), list) else ())]
    wrong = sorted({json.dumps(need.get("at_least")) for need in listed
                    if isinstance(need, Mapping) and need.get("what") == "entry_state" and need.get("at_least") not in _states.NEED_STATES})
    return {"note": " ".join(NEVER_MET.format(given=given) for given in wrong)} if wrong else {}


def _state_hypothesis(cur: Curation, args: Mapping[str, Any]) -> dict[str, Any]:
    from friday_one.curation import states

    told = cur.store.state_hypothesis(dict(args["hypothesis"]), by="curator")
    derived = states.derive_hypothesis(cur.store, told["id"])
    return {"id": told["id"], **_kind_set(told), "state": derived.state, "reason": derived.reason, **_never_met(told)}


def _kind_set(told: Mapping[str, Any]) -> dict[str, Any]:
    """The kind of a hypothesis on claims, which the Host set and the session did not state."""
    return {"kind": told["kind"]} if told["kind"] == _store.ON_CLAIMS else {}


def _update_hypothesis(cur: Curation, args: Mapping[str, Any]) -> dict[str, Any]:
    from friday_one.curation import states

    told = cur.store.update_hypothesis(str(args["id"]), dict(args.get("patch") or {}), why=str(args.get("why") or ""), records=list(args.get("records") or ()), by="curator")
    derived = states.derive_hypothesis(cur.store, told["id"])
    return {"id": told["id"], **_kind_set(told), "status": told.get("status"), "state": derived.state, "reason": derived.reason, **_never_met(told)}


def _replayed(cur: Curation, copy: Copy, drafts: Sequence[Draft]) -> dict[str, Any]:
    """``curator.replay: told``: the planner's side of the copy beside the original's on recorded facts; nothing under ``off``."""
    return {} if cur.replay is None else {"replay": cur.replay(copy, drafts)}


def _measure(cur: Curation, draft: Draft) -> dict[str, Any]:
    """The version of a draft and what it covers, in a package of the round's library with the draft."""
    from friday_one.curation import ledger

    where = cur.workshop._scratch_dir("measure")
    try:
        made = cur.workshop.package(where / "package", cur.library, [draft])
        version = version_in(made["path"], draft)
        with identity():
            covered = ledger.closure_of(made["path"], draft.root if draft.kind == "function" else draft.name)
        return {"version": version, **covered, "problems": made["problems"]}
    finally:
        import shutil

        shutil.rmtree(where, ignore_errors=True)


EDIT_LIKE_MOST = 5  # the functions of the campaign's programs written beside one function of an edited version
ORIGIN_MEASURED = ("task", "changed", "lines", "like")  # of a version's origin, what the Host measured of an edit or a repair: shown to no session


def _edited(cur: Curation, entry: Mapping[str, Any], draft: Draft, measured: Mapping[str, Any], origin: Mapping[str, Any]) -> dict[str, Any]:
    """What an edit made of the version it started from, measured by the Host from the code and kept with the new
    version's origin; no session is shown it (:data:`ORIGIN_MEASURED`). An edit and a repair are measured alike.

    An entry keeps the task it was lifted from as its source whatever an edit does to its body. So that a body an edit
    made another task's code says so on the record: ``task``, the task of the round the edit was made in; ``changed``,
    the functions the version covers whose code is other than in the version before, or new; ``lines``, their lines
    and the lines of all; ``like``, for each of them that is the entry's own and of the size a family counts, the
    functions of the campaign's programs with the same code once names and constants are set aside (the Host's table
    of the programs, in the order of the tasks, at most :data:`EDIT_LIKE_MOST`). A measurement: whatever goes wrong in
    it leaves the origin as the caller gave it."""
    try:
        from friday_one.curation import structure

        base = origin.get("edited_from") or origin.get("repaired_from")
        before = next((item for item in entry.get("versions") or () if item.get("version") == base), None) or {}
        had = dict(before.get("functions") or {})
        lines = {str(name): int(count or 0) for name, count in (measured.get("function_lines") or {}).items()}
        changed = sorted(str(name) for name, code in (measured.get("functions") or {}).items() if had.get(name) != code)
        told: dict[str, Any] = {**origin, "task": cur.task or None, "changed": changed, "lines": [sum(lines.get(name, 0) for name in changed), sum(lines.values())]}
        table = structure.read_table(cur.store)
        program = structure.Program(draft.source) if changed and table else None
        like: dict[str, list[str]] = {}
        for name in changed if program is not None else ():
            if name not in program.functions or structure.nodes_of(program, name) < structure.SMALLEST:
                continue
            code = structure.digest(structure.skeleton_of(program.functions[name]))
            refs = [str(row["ref"]) for task in cur.store.tasks() for row in (table.get(task) or {}).get("units") or () if row.get("skeleton") == code]
            if refs:
                like[name] = refs[:EDIT_LIKE_MOST]
        told["like"] = like
        return told
    except Exception:  # noqa: BLE001 - see above
        return dict(origin)


def _add_version(cur: Curation, entry: Mapping[str, Any], draft: Draft, *, origin: Mapping[str, Any], inherits: str | None = None) -> dict[str, Any]:
    measured = _measure(cur, draft)
    if origin.get("edited_from") or origin.get("repaired_from"):
        origin = _edited(cur, entry, draft, measured, origin)
    depends = []
    for name in draft.depends_on:
        other = cur.store.entry_by_name(name)
        if other is not None and other["id"] != entry["id"]:
            depends.append(other["id"])
    record = cur.store.add_version(entry["id"], version=measured["version"], functions=measured["functions"], lines=measured["lines"], function_lines=measured["function_lines"],
                                   catalog=draft.catalog, depends_on=depends, origin=dict(origin), status="draft", inherits=inherits, by="curator")
    cur.code.put_draft(draft, measured["version"])
    return record


# ------------------------------------------------------------------------------------- a skill as a schema (`curator.skill_form: ports`)
def _observed(cur: Curation, task: str) -> dict[str, Any]:
    """The forms the facts of a task were observed in: the Host's table of the programs, written before the round's session."""
    from friday_one.curation import structure

    return dict((structure.read_table(cur.store).get(task) or {}).get("facts") or {})


def _schema_read(cur: Curation, task: str | None, catalog: Mapping[str, Any], source: str, *, parameters: Mapping[str, Any] | None = None, means: Mapping[str, str] | None = None,
                 known: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """What :func:`friday_one.curation.schema.infer` reads of a skill lifted from ``task``: its ports from the code (the
    entry's and the library's), each with the form its code is known to read of what the task's runs observed.
    ``task`` None (an entry the campaign began with: its source program is not this campaign's): the facts and forms
    are those of the ports the entry had (``known``), so that an edit can keep or drop a port and can add none."""
    from friday_one.curation import schema

    if task is None:
        ports = {str(name): item for name, item in (known or {}).items() if isinstance(item, Mapping)}
        library = cur.workshop.library_text(cur.library)[0]
        return schema.infer(catalog, source, library=library, facts={name: item.get("means") for name, item in ports.items()}, forms={name: item.get("form") for name, item in ports.items()},
                            parameters=parameters, means=means)
    frozen = cur.program(task)
    library = cur.workshop.library_text(cur.library if cur.library is not None else frozen.package)[0]
    return schema.infer(catalog, source, library=library, facts=(frozen.model() or {}).get("facts"), forms=_observed(cur, task), parameters=parameters, means=means)


def _form_told(told: Mapping[str, Any]) -> dict[str, Any]:
    """What a lift or an edit says of the form of a skill: its schema, or why it has none (the code does not tell what it reads)."""
    if told["schema"] is None:
        return {"form": {"schema": None, "closed_because": list(told["why_closed"]), "notes": list(told["notes"])}}
    return {"form": {"schema": told["schema"], "notes": list(told["notes"])}}


def _as_schema(cur: Curation, frozen: FrozenProgram, draft: Draft, copy: Copy) -> tuple[Draft, Copy, dict[str, Any]]:
    """The lifted skill as a schema, and the copy of its program as the instance in which every port is the fact of its
    own name: what the program read, it reads. Where the code does not tell what the skill reads, the lift stays the
    closed lift of Friday 1.0 and says why."""
    from friday_one.curation import schema

    told = _schema_read(cur, frozen.task, draft.catalog or {}, draft.source)
    if told["schema"] is None or copy.declaration is None:
        return draft, copy, _form_told(told)
    made = dataclasses.replace(draft, catalog={**dict(draft.catalog or {}), schema.instance.SCHEMA: told["schema"]})
    wired = dataclasses.replace(copy, declaration=schema.rewired(copy.declaration, draft.name, told["schema"]))
    return made, cur.workshop.rechecked(frozen, made, wired, library=cur.library), _form_told(told)


def _schema_edited(cur: Curation, entry: Mapping[str, Any], edited: Draft) -> tuple[Draft, dict[str, Any], list[str]]:
    """An edited skill as a schema: its ports read anew from the edited code; its parameters and what a port means those
    its catalog declares under ``schema`` (the patch's catalog, else the catalog the version before had). A skill that
    was a schema, or is declared one, and whose edited code no longer tells what it reads is a finding: its copies take
    it by its ports."""
    from friday_one.curation import schema

    catalog = dict(edited.catalog or {})
    declared = catalog.pop(schema.instance.SCHEMA, None)
    declared = declared if isinstance(declared, Mapping) else {}
    parameters = declared.get(schema.instance.PARAMETERS) if isinstance(declared.get(schema.instance.PARAMETERS), Mapping) else {}
    ports = declared.get(schema.instance.PORTS) if isinstance(declared.get(schema.instance.PORTS), Mapping) else {}
    means = {str(name): str(item["means"]) for name, item in ports.items() if isinstance(item, Mapping) and item.get("means")}
    task = next((name for name in entry.get("source_tasks") or () if cur.accepted(name)), None)  # None: the source is another campaign's
    told = _schema_read(cur, task, catalog, edited.source, parameters=parameters, means=means, known=ports)
    if told["schema"] is None:
        return dataclasses.replace(edited, catalog=catalog), _form_told(told), ([f"as edited the skill is no schema: {why}" for why in told["why_closed"]] if declared else [])
    return dataclasses.replace(edited, catalog={**catalog, schema.instance.SCHEMA: told["schema"]}), _form_told(told), []


def _source_copy(entry: Mapping[str, Any]) -> dict[str, Any] | None:
    """The mechanical copy of the entry's source program: the last one made (Friday 1.0 makes one; under
    ``curator.skill_form: ports`` an edit that changes the ports of a schema derives it anew)."""
    return next((item for item in reversed(entry.get("copies") or ()) if item["role"] == COPY_MECHANICAL and item["task"] in entry["source_tasks"]), None)


def _lift(cur: Curation, args: Mapping[str, Any]) -> dict[str, Any]:
    planning_view.refuse_claims(cur, "lift", args["unit"])
    unit = cur.unit(str(args["unit"]))
    if not cur.accepted(unit["task"]):
        raise _refuse(UNACCEPTED_LIFT, spent=False)
    frozen = cur.program(unit["task"])
    kind = str(args.get("entry_kind") or ("skill" if unit["kind"] == "skill" else "utility"))
    if (unit["kind"] == "skill") != (kind == "skill"):
        raise _refuse(f"A {unit['kind']} is lifted as {'a skill' if unit['kind'] == 'skill' else 'one of ' + ', '.join(FUNCTION_KINDS)}.", spent=False)
    try:
        draft, copy = cur.workshop.lift(frozen, unit, name=args.get("name"), library=cur.library, reserved=cur.reserved())
    except LiftError as error:
        raise _findings(error.findings, "No lift was made") from None
    form: dict[str, Any] = {}
    if kind == "skill" and cur.option("curator.skill_form") == "ports":
        draft, copy, form = _as_schema(cur, frozen, draft, copy)
    static = cur.workshop.check_draft(draft, cur.library)
    entry = cur.store.create_entry(name=draft.name, kind=kind, source_tasks=[unit["task"]], hypothesis=args.get("hypothesis"), by="curator")
    version = _add_version(cur, entry, draft, origin={"lifted_from": unit["ref"]})
    copy_id = cur.code.put_copy(copy)
    cur.store.add_copy(entry["id"], task=unit["task"], copy_id=copy_id, role=COPY_MECHANICAL, bundle=None, by="host")
    return {"entry": entry["id"], "name": draft.name, "version": _short(version["version"]), "kind": kind, "draft": draft.source,
            **({"catalog": draft.catalog} if draft.catalog is not None else {}), "renamed": draft.renamed, "rests_on": list(draft.depends_on),
            "copy": {"id": copy_id, "role": copy.role, "lines_displaced": copy.displaced_lines, "removed": list(copy.removed), "references": {k: list(v) for k, v in copy.references.items()},
                     "same_apart_from_the_moved_code": (copy.difference or {}).get("same_apart_from_the_moved_code")},
            "findings": [*static, *copy.findings], "notes": list(copy.notes), **form, **_replayed(cur, copy, [draft])}


def _edit_entry(cur: Curation, args: Mapping[str, Any]) -> dict[str, Any]:
    entry = cur.entry(str(args["entry"]))
    if entry.get("withdrawn"):
        raise _refuse(f"`{entry['name']}` is withdrawn.", spent=False)
    _version, draft = cur.draft(entry)
    patch = dict(args.get("patch") or {})
    unknown = sorted(set(patch) - {"source", "remove", "add", "catalog", "returns"})
    if unknown:
        raise _refuse(f"A patch of an entry has source, remove, add, catalog or returns; not {', '.join(unknown)}.", spent=False)
    edited, findings = cur.workshop.edit(draft, source=patch.get("source"), remove=list(patch.get("remove") or ()), add=patch.get("add"), catalog=patch.get("catalog"),
                                         returns=patch.get("returns"), base=cur.library)
    form: dict[str, Any] = {}
    rewired: Copy | None = None
    source = _source_copy(entry)
    if entry["kind"] == "skill" and edited.catalog is not None and cur.option("curator.skill_form") == "ports" and not findings:
        from friday_one.curation import schema

        edited, form, more = _schema_edited(cur, entry, edited)
        findings += more
        made = (edited.catalog or {}).get(schema.instance.SCHEMA)
        if made is not None and source is not None and not more:
            # The source's own copy takes the schema with every port the fact of its own name, whatever ports the edit left it.
            try:
                before = cur.code.copy(source["id"])
            except (FileNotFoundError, KeyError):  # a copy the code store does not hold is not checked either, as in 1.0
                before = None
            if before is not None and before.declaration is not None:
                declaration = schema.rewired(before.declaration, entry["name"], made)
                if json.loads(declaration) != json.loads(before.declaration):
                    rewired = dataclasses.replace(before, declaration=declaration)
    copies = {}
    superseded = {item["id"] for item in entry.get("copies") or () if item["role"] == COPY_MECHANICAL and item["task"] in entry["source_tasks"] and source is not None and item["id"] != source["id"]}
    for item in entry.get("copies") or ():  # the copies keep working with the new draft, or it is said
        if item["id"] in superseded:  # an earlier mechanical copy of the source, which a later one stands for
            continue
        try:
            copy = copies[item["id"]] = cur.code.copy(item["id"])
        except (FileNotFoundError, KeyError):
            continue
        if rewired is not None and item["id"] == source["id"]:
            findings += [f"the copy of {copy.task} with every port wired to its own fact: {text}" for text in cur.workshop.check_copy(rewired, [edited], base=cur.library)]
            continue
        findings += [f"copy {item['id']} of {copy.task}: {text}" for text in cur.workshop.check_copy(copy, [edited], base=cur.library)]
    if findings:
        raise _findings(findings, "No version was added")
    record = _add_version(cur, entry, edited, origin={"edited_from": _version["version"]})
    if rewired is not None:
        copy_id = cur.code.put_copy(rewired)
        if copy_id != source["id"]:
            cur.store.add_copy(entry["id"], task=rewired.task, copy_id=copy_id, role=COPY_MECHANICAL, bundle=None, by="host")
            copies[copy_id] = rewired
            copies.pop(source["id"], None)
            form = {**form, "source_copy": copy_id}
    return {"entry": entry["id"], "version": _short(record["version"]), "ordinal": record["ordinal"], "draft": edited.source,
            **({"catalog": edited.catalog} if edited.catalog is not None else {}), "findings": [], "unchanged": record["version"] == _version["version"],
            **_returns_kept(cur, patch, edited, record["version"]), **form,
            **_unfit(cur, edited, copies, [edited]),
            **({"replay": {ident: cur.replay(copy, [edited]) for ident, copy in copies.items()}} if cur.replay is not None else {})}


RETURNS_KEPT = "not taken: this code is a version already on file, and a version keeps the values it was added with"
DOCUMENT_GIVES = "; `document` gives values to the entry"  # said where a version declares no not-ok value with its code: the documentation is read of no other


def _returns_kept(cur: Curation, patch: Mapping[str, Any], edited: Draft, version: str) -> dict[str, str]:
    """What an edit or a repair is told of the ``returns`` it gave with the code of a version on file, under
    ``curator.disabled_value: documented``: they were not taken. At the default nothing, as in 1.0, which lost them and did not say
    so. Nothing where they are the ones the version has.

    A version is its code, and its file is written once. The values are not taken all the same: they decide the body of the
    entry once it is disabled and go before every other declaration, and the runs made with that body stand for the version by
    its name (a gate that goes on or is declared final makes none again, and compares none with what the file says now)."""
    if patch.get("returns") is None or cur.option("curator.disabled_value") != disabled.DOCUMENTED:
        return {}
    kept = cur.code.draft(version).returns
    if json.dumps(kept, sort_keys=True) == json.dumps(edited.returns, sort_keys=True):
        return {}
    return {"returns": RETURNS_KEPT + ("" if (kept or {}).get("not_ok") else DOCUMENT_GIVES)}


BODY_KEPT = ("on file. When the Host disables the entry, this version keeps the form it had in its runs so far, as long as one of them stands (those of a "
             "failed gate do not); the values documented now count for the next version")


def _document(cur: Curation, args: Mapping[str, Any]) -> dict[str, Any]:
    entry = cur.entry(str(args["entry"]))
    told = cur.store.set_contract(entry["id"], dict(args["contract"]), by="curator")
    return {"entry": entry["id"], "contract": told["contract"], "version": "unchanged: documentation keeps the version and its rows",
            **({"returns": BODY_KEPT} if args["contract"].get("returns") is not None and _body_kept(cur, told) else {})}


def _body_kept(cur: Curation, entry: Mapping[str, Any]) -> bool:
    """Whether the function's newest version is disabled to another value than the one documented now, because runs something
    rests on were made with it disabled (:mod:`friday_one.curation.disabled`): asked under ``curator.disabled_value:
    documented`` alone, for at the default no disabled function reads the documentation. A version that declares its own value,
    or has no such run, is not spoken of: the first never reads the documentation, the second reads it at its next run."""
    if cur.option("curator.disabled_value") != disabled.DOCUMENTED:
        return False
    newest = next((item["version"] for item in reversed(entry["versions"]) if item["status"] in ("draft", "published") and cur.code.has_draft(item["version"])), None)
    if entry["kind"] == "skill" or newest is None or (cur.code.draft(newest).returns or {}).get("not_ok"):
        return False
    kept = disabled.held(cur.store.experiments(), entry["id"], newest)
    return kept is not None and json.dumps(kept.get("returns", disabled.RAISES), sort_keys=True) != json.dumps(disabled.documented(entry["contract"]).get("returns", disabled.RAISES), sort_keys=True)


def _scope(cur: Curation, args: Mapping[str, Any]) -> dict[str, Any]:
    entry = cur.entry(str(args["entry"]))
    if (args.get("text") is None) == (args.get("withdraw") is None):
        raise _refuse("`scope` takes either `text` (a new sentence, with the rows it rests on) or `withdraw` (the id of a sentence to take back, with `why`).", spent=False)
    if args.get("withdraw") is not None:
        return _withdraw_scope(cur, entry, str(args["withdraw"]), str(args.get("why") or "").strip())
    told = cur.store.add_scope(entry["id"], str(args["text"]), list(args.get("rows") or ()), by="curator", narrows=args.get("narrows"))
    return {"entry": entry["id"], "scope": told["id"], "type": told["type"], "text": told["text"], "rows": told["rows"]}


def _withdraw_scope(cur: Curation, entry: Mapping[str, Any], scope_id: str, why: str) -> dict[str, Any]:
    """A scope sentence taken back: it stays on the record with when and why, and no card, label or answer shows it any
    more. A sentence that disposed of a contradiction (a narrowing) is not taken back by itself: the entry would read
    as it did before the contradiction, with the contradiction closed."""
    item = next((one for one in entry["scope"] if one["id"] == scope_id), None)
    if item is None:
        raise _refuse(f"`{entry['name']}` has no scope sentence `{scope_id[:20]}`; `show` of the entry lists its sentences.", spent=False)
    if item.get("narrows"):
        raise _refuse("This sentence disposed of a contradiction and stays with the entry: it is not taken back by itself.", spent=False)
    if not why:
        raise _refuse("A sentence is taken back with `why`.", spent=False)
    told = cur.store.withdraw_scope(entry["id"], scope_id, why=why, by="curator")
    kept = next(one for one in told["scope"] if one["id"] == scope_id)
    return {"entry": entry["id"], "scope": scope_id, "text": kept["text"], "withdrawn": True, "why": kept["withdrawn_why"]}


def _adapt(cur: Curation, args: Mapping[str, Any]) -> dict[str, Any]:
    task = str(args["task"])
    if not cur.accepted(task):
        raise _refuse(UNACCEPTED_ADAPT, spent=False)
    frozen = cur.program(task)
    entry = cur.entry(str(args["entry"]))
    version, draft = cur.draft(entry)
    drafts = [draft]
    for name in draft.depends_on:  # drafts of other entries the draft rests on and the library does not hold yet
        other = cur.store.entry_by_name(name)
        if other is not None and other["id"] != entry["id"]:
            try:
                drafts.append(cur.draft(other)[1])
            except Exception:  # noqa: BLE001
                pass
    try:
        copy = cur.workshop.adapt(frozen, drafts, args["patch"], base=cur.library, replaces=list(args.get("replaces") or ()))
    except LiftError as error:
        raise _findings(error.findings, "No copy was made") from None
    if copy.findings:
        raise _findings(copy.findings, "No copy was kept")
    copy_id = cur.code.put_copy(copy)
    cur.store.add_copy(entry["id"], task=task, copy_id=copy_id, role=COPY_CURATOR, bundle=None, by="host")
    diff = list(difflib.unified_diff(frozen.program.splitlines(), copy.program.splitlines(), "original", "copy", lineterm="", n=1))
    return {"copy": copy_id, "task": task, "role": copy.role, "entry": entry["id"], "version": _short(version["version"]), "removed": list(copy.removed), "added": list(copy.added),
            "lines_displaced": copy.displaced_lines, "notes": list(copy.notes), "findings": [], "difference": diff[:400],
            **_unfit(cur, draft, {copy_id: copy}, drafts), **_replayed(cur, copy, drafts)}


def _subjects(cur: Curation, entry: Mapping[str, Any], copies: Sequence[str], version: Mapping[str, Any] | None = None) -> list[Subject]:
    """The copies a gate runs: those named, and the source's mechanical copy when the entry has one, it is not named,
    and ``version`` has not passed its source gate yet (a draft). A published version's source is not run again: the
    gate reuses its passed source gate even when its copy is named."""
    named = [str(item) for item in copies]
    known = {item["id"]: item for item in entry.get("copies") or ()}
    unknown = [ident for ident in named if ident not in known]
    if unknown:
        raise _refuse(f"`{entry['name']}` has no copy {', '.join(unknown)}; `show` of the entry lists its copies.", spent=False)
    source = _source_copy(entry)
    if source is not None and source["id"] not in named and (version is None or version.get("status") == "draft"):
        named.insert(0, source["id"])
    subjects = []
    for ident in dict.fromkeys(named):
        copy = cur.copy_of(ident)
        subjects.append(Subject(copy=copy, original=cur.program(copy.task), source=bool(source is not None and ident == source["id"]), copy_id=ident))
    return subjects


def _try(cur: Curation, args: Mapping[str, Any]) -> dict[str, Any]:
    if cur.gate is None:
        raise _refuse("This round runs no episodes.", spent=False)
    entry = cur.entry(str(args["entry"]))
    version, draft = cur.draft(entry)
    subject = _subjects(cur, entry, [str(args["copy"])])
    chosen = next(item for item in subject if item.copy_id == str(args["copy"]))
    cut_from.refuse(cur, [chosen])
    told = cur.gate.try_run(entry=entry["id"], version=version["version"], draft=draft, subject=chosen, statement=str(args.get("statement") or "a try: evidence of nothing"))
    return _with_the_third(cur, entry, told)


def _unfit(cur: Curation, draft: Draft, copies: Mapping[str, Copy], drafts: Sequence[Draft]) -> dict[str, Any]:
    """``curator.call_check: proven``: the calls of these copies that cannot fit the entry as it now is; nothing under ``off`` (1.0) and where there is none."""
    if cur.option("curator.call_check") != call_check.PROVEN:
        return {}
    told = call_check.beside_an_edit(copies, lambda copy: call_check.of_copy(cur.workshop, copy, draft, drafts))
    return {"calls_that_do_not_fit": told} if told else {}


def _with_the_third(cur: Curation, entry: Mapping[str, Any], told: dict[str, Any]) -> dict[str, Any]:
    """The answer of a gate or a try; where the check kept the source program's own copy from running, with what ``curator.source_copy`` adds to it."""
    if told.get("outcome") != f"not_started:{call_check.WORD}":
        return told
    shut = {ident for xid in told["experiments"] for ident in cur.store.experiment(xid)["copies"]}
    return {**told, "why": source_copy.why_not_run(cur, own=(_source_copy(entry) or {}).get("id") in shut)}


def _with_causes(cur: Curation, by_task: Mapping[str, Any]) -> Mapping[str, Any]:
    """``curator.failure_cause: told``: the reports of a gate with what ``run`` shows of the runs a copy lost; the reports themselves under ``run`` (1.0)."""
    if cur.option("curator.failure_cause") != causes.TOLD or cur.run_reader is None:
        return by_task
    return causes.with_causes(by_task, lambda run: _run(cur, {"id": run})["steps"], kept=cur.pieces)


def _run_gate(cur: Curation, args: Mapping[str, Any]) -> dict[str, Any]:
    from friday_one.curation import states

    if cur.gate is None:
        raise _refuse("This round runs no episodes.", spent=False)
    entry = cur.entry(str(args["entry"]))
    version, draft = cur.draft(entry)
    if version["status"] not in ("draft", "published"):
        raise _refuse(f"The version {_short(version['version'])} of `{entry['name']}` is {version['status']}.", spent=False)
    statement = str(args.get("statement") or "").strip()
    if not statement:
        raise _refuse("A gate is registered with its statement: what its runs would have to show to count against the entry.", spent=False)
    subjects = _subjects(cur, entry, list(args.get("copies") or ()), version)
    cut_from.refuse(cur, subjects)
    subjects = source_copy.standing(cur, entry, version, draft, subjects, own=(_source_copy(entry) or {}).get("id"), named=args.get("source"))
    static = cur.workshop.check_draft(draft, cur.library, new_entry=False)
    replays = {} if cur.replay is None else {item.copy_id: cur.replay(item.copy, [draft]) for item in subjects}
    static += [f"{label_of(item, subjects)}: {text}" for item in subjects if item.copy_id in replays for text in replays[item.copy_id].get("findings") or ()]
    told = cur.gate.open(entry=entry["id"], version=version["version"], draft=draft, subjects=subjects, statement=statement, static=static)
    for xid in told.get("experiments") or () if replays else ():  # kept beside what the gate's runs then show; no evidence
        cur.store.record_experiment(xid, readings={"replay": {ident: replays[ident] for ident in cur.store.experiment(xid)["copies"] if ident in replays}}, by="host")
    derived = states.derive_entry(cur.store, entry["id"])
    if "by_task" in told:
        told["by_task"] = _with_causes(cur, told["by_task"])
    return {**_with_the_third(cur, entry, told), "state": derived.state, "reason": derived.reason, **({"replay": replays} if replays else {})}


def _final(cur: Curation, args: Mapping[str, Any]) -> dict[str, Any]:
    from friday_one.curation import states

    if cur.gate is None:
        raise _refuse("This round runs no episodes.", spent=False)
    entry = cur.entry(str(args["entry"]))
    version, draft = cur.draft(entry)
    subjects = _subjects(cur, entry, list(args.get("copies") or ()), version)
    cut_from.refuse(cur, subjects)
    subjects = source_copy.standing(cur, entry, version, draft, subjects, own=(_source_copy(entry) or {}).get("id"))
    told = cur.gate.final(entry=entry["id"], version=version["version"], draft=draft, subjects=subjects)
    derived = states.derive_all(cur.store, write=True)
    mine = next((item for item in derived if item.kind == "entry" and item.item == entry["id"]), None)
    return {**told, "state": None if mine is None else mine.state, "label": states.label(cur.store, entry["id"], mine)}


def _resolve_conflict(cur: Curation, args: Mapping[str, Any]) -> dict[str, Any]:
    from friday_one.curation import conflicts

    disposition = str(args["disposition"])
    event_id = str(args["event"])
    records = list(args.get("records") or ())
    events = {event["id"]: event for event in cur.store.events()}
    event = events.get(event_id)
    if event is None:
        raise _refuse(f"There is no event `{event_id[:40]}`.", spent=False)
    version = None
    regression = None
    kept: dict[str, str] = {}
    if disposition == "repair":
        if not event.get("entry"):
            raise _refuse("This event concerns no entry.", spent=False)
        entry = cur.store.entry(event["entry"])
        old_version, old = cur.draft(entry, event.get("version"))
        patch = dict(args.get("patch") or {})
        edited, findings = cur.workshop.edit(old, source=patch.get("source"), remove=list(patch.get("remove") or ()), add=patch.get("add"), catalog=patch.get("catalog"),
                                             returns=patch.get("returns"), base=cur.library)
        if findings:
            raise _findings(findings, "No repair was made")
        record = _add_version(cur, entry, edited, origin={"repaired_from": old_version["version"], "event": event_id}, inherits=old_version["version"])
        version = record["version"]
        kept = _returns_kept(cur, patch, edited, version)
    told = conflicts.dispose(cur.store, event_id, disposition, records, text=args.get("text"), version=version, by="curator")
    if disposition == "repair" and cur.gate is not None:
        stale: dict[str, str] = {}
        pairs = _regression_pairs(cur, event["entry"], event.get("version"), stale=stale)
        regression = cut_from.told_with(cur.gate.regress(entry=event["entry"], old_version=event.get("version"), new_version=version, new_draft=cur.code.draft(version), pairs=pairs), stale)
    return {"event": event_id, "disposition": disposition, "disposed": told["id"], **({"version": _short(version)} if version else {}), **kept,
            **({"regression": regression} if regression else {}), **({k: told[k] for k in ("scope",) if k in told})}


def _regression_pairs(cur: Curation, eid: str, version: str | None, *, stale: dict[str, str] | None = None) -> list[dict[str, Any]]:
    """The (program, start) pairs that carry a "+" row of a counted claim for ``version``, each with what to run.

    Friday 1.0.1 (register C-20). A row of another task's own program is a pair whatever start it ran from: 1.0 took
    a start of the gate pool only, so what such a program had shown from its ordinary and registered starts, which is
    the evidence of the independent route, was never run again. The start is stated from what the Host kept of it
    (:mod:`friday_one.curation.reliance`); a start the Host cannot state is passed over. Only the task's final program
    is run again (an earlier program of the task is no evidence of the route). ``held_back``: the start was a
    held-back start of the gate that wrote the row. A copy of a program the task no longer has is no pair either
    (:mod:`friday_one.curation.cut_from`); ``stale`` takes each such copy with its task."""
    from friday_one.curation import reliance
    from friday_one.curation import store as st
    from friday_one.episodes import Start

    if version is None or cur.gate is None:
        return []
    pairs: dict[tuple[str, str], dict[str, Any]] = {}
    accepted = set(cur.accepted_tasks())
    known: dict[str, dict[str, Any]] | None = None
    for row in cur.store.rows(eid, version):
        if row["polarity"] != "+" or row["program_role"] not in st.COUNTED_ROLES or not (row["claim"] == "met_with" or row["claim"].startswith("replaces(")):
            continue
        if row.get("start") is None:
            continue
        key = (str(row.get("program")), str(row["start"]))
        if key in pairs:
            continue
        if row["task"] not in accepted:
            continue  # a run of a program that was not accepted in the end: there is no program of that task to re-run
        start = next((item for item in cur.gate.pool(row["task"]) if start_key(item) == row["start"]), None)
        if start is None and row["program_role"] == "own_frozen":
            if known is None:
                known = reliance.known_starts((cur.directory or Path(cur.store.dir) / "curation") / reliance.FILE)
            stated = reliance.rebuild(row["start"], task=row["task"], known=known)
            start = None if stated is None else Start(stated["task"], stated["seed"], tuple(stated["scene"]) if stated["scene"] else None)
        if start is None:
            continue
        if row["program_role"] in ("copy_mechanical", "copy_curator", "copy_actor"):
            try:
                program: Any = cur.code.copy(str(row.get("program")))
            except (FileNotFoundError, KeyError):
                continue
            if cut_from.superseded(cur, program):
                (stale if stale is not None else {})[str(row["program"])] = program.task
                continue
        else:
            program = cur.program(row["task"])
            if program.bundle is not None and row.get("program") is not None and str(row["program"]) != str(program.bundle):
                continue  # a run of an earlier program of the task: its final program is the one a later version must keep
        drafts = []
        for other in cur.store.entries():
            if other["id"] == eid:
                continue
            for item in other["versions"]:
                if item["status"] == "draft" and cur.code.has_draft(item["version"]) and isinstance(program, Copy) and cur.code.draft(item["version"]).name in program.drafts:
                    drafts.append(cur.code.draft(item["version"]))
        pairs[key] = {"task": row["task"], "start": start, "grade": row["grade"], "at": 0, "program": program, "drafts": drafts, "library": cur.library,
                      "run": row["run"], "program_id": row.get("program"), "held_back": row.get("set") == "confirmation"}
    return list(pairs.values())


def _close_round(cur: Curation, args: Mapping[str, Any]) -> dict[str, Any]:
    from friday_one.curation import conflicts

    if cur.closed():
        raise _refuse("The round is closed already.", spent=False)
    owed = []
    for task in ([cur.task] if cur.task else []):
        owed += [unit["ref"] for unit in cur.store.units(task) if unit["kind"] == "skill" and not unit.get("disposition")]
    log = cur.store.round_log(cur.store.round)
    stated = [line for line in log if line.get("op") in ("state_hypothesis", "create_entry") and line.get("by") == "curator"]
    findings = [f"the skill {ref} has no disposition" for ref in owed]
    if cur.option("curator.exploration") == "floor":  # what the worklist listed is answered: the first of each kind (`curator.candidates`; nothing listed, nothing owed)
        findings += [f"the listed function {ref} has no disposition" for ref in _listed(cur)["owed"]]
    sentence = str(args.get("none") or "").strip()
    if not stated and not sentence:
        findings.append("a round that states nothing says in one sentence what was searched (`none`)")
    if findings:
        raise _findings(findings, "The round is not closed")
    experiments = [told for told in cur.store.experiments() if told.get("registered_in") == cur.store.round]
    funnel = {
        "units_disposed": {what: sum(1 for line in log if line.get("op") == "dispose" and (line.get("args") or {}).get("what") == what)
                           for what in ("keep_local", "covered_by", "hypothesis", "lifted")},
        "hypotheses_stated": sum(1 for line in log if line.get("op") == "state_hypothesis"),
        "entries_made": sum(1 for line in log if line.get("op") == "create_entry" and line.get("by") == "curator"),
        "versions_added": sum(1 for line in log if line.get("op") == "add_version" and line.get("by") == "curator"),
        "experiments": {kind: sum(1 for told in experiments if told["kind"] == kind) for kind in sorted({told["kind"] for told in experiments})},
        "gates": dict(Counter(gate_end.outcome_told(told) for told in experiments if told["kind"] in ("gate", "adoption"))),
        "published": sum(1 for line in log if line.get("op") == "publish_version"),
        "episodes": None if cur.gate is None else cur.gate.allowance.state(),
    }
    # The conflicts left open are named on the Host's record of the closing and not in the answer: closing asks for none (.conflicts).
    cur.note({"kind": "closed", "none": sentence or None, "funnel": funnel, "conflicts_left_open": conflicts.left_open(cur.store)})
    return {"closed": True, "funnel": funnel, **({"none": sentence} if sentence else {})}


# ----------------------------------------------------------------------------------------- registration
_OBJECT = {"type": "object"}
_TEXT = {"type": "string"}
_TEXTS = {"type": "array", "items": {"type": "string"}}
_PAGE = {"type": "integer", "minimum": 1}

TOOLS: list[tuple[str, str, dict[str, Any], Callable[[Curation, Mapping[str, Any]], Any], bool]] = [
    ("worklist", "What is owed (skills of the task just finished with no disposition; open conflicts, which `close_round` does not check), the ready items you stated in the order you stated them, "
     "with what the record holds of each, optional items, and the budget left.", {"type": "object", "properties": {}}, _worklist, True),
    ("units", "Every unit of a task's frozen program in program order: interface, size, the runs that executed it, its disposition.",
     {"type": "object", "properties": {"task": _TEXT}, "required": ["task"]}, _units, True),
    ("show", "The source of a unit (`<task>:<name>`), of an entry (id or name; `version` optional) with its versions, contract, scope, copies and label, or of a copy.",
     {"type": "object", "properties": {"ref": _TEXT, "version": _TEXT}, "required": ["ref"]}, _show, True),
    ("similar_code", "Units and entries like the one you name or the source you paste, with the similarity of each, in task order, paged.",
     {"type": "object", "properties": {"ref": _TEXT, "source": _TEXT, "scope": {"type": "string", "enum": ["units", "entries", "all"]}, "min_similarity": {"type": "number"},
                                       "page": _PAGE}}, _similar_code, True),
    ("compare", "Two units or entries you name: aligned statements and what differs (constants, names, order, statements on one side only).",
     {"type": "object", "properties": {"a": _TEXT, "b": _TEXT}, "required": ["a", "b"]}, _compare, True),
    ("shared_use", "Every task and skill under which a library function was entered, with the runs. Unranked, in task order.",
     {"type": "object", "properties": {"function": _TEXT}, "required": ["function"]}, _shared_use, True),
    ("ledger", "The counters and evidence rows of an entry, filtered by version, claim, task; paged. Rows of held-back starts are given as counts.",
     {"type": "object", "properties": {"entry": _TEXT, "version": _TEXT, "claim": _TEXT, "task": _TEXT, "page": _PAGE}, "required": ["entry"]}, _ledger, True),
    ("gain", "Lines an entry took out of the programs that use it, by task, against its own lines; for a hypothesis, the lines of its anchors.",
     {"type": "object", "properties": {"ref": _TEXT}, "required": ["ref"]}, _gain, True),
    ("runs", "The runs of a task in the ledger: program role, valid, met, set, experiment, start. `filter`: words a run's line must hold.",
     {"type": "object", "properties": {"task": _TEXT, "filter": _TEXT, "page": _PAGE}, "required": ["task"]}, _runs, True),
    ("run", "One run: its rows in the ledger and, where the host reads it, its steps, calls or evaluation (`what`).",
     {"type": "object", "properties": {"id": _TEXT, "what": {"type": "string", "enum": ["steps", "calls", "evaluation"]}}, "required": ["id"]}, _run, True),
    ("search", "Entries (rejected and withdrawn ones too) and hypotheses whose words hold the text.",
     {"type": "object", "properties": {"text": _TEXT, "page": _PAGE}, "required": ["text"]}, _search, True),
    ("dispose", "One disposition of a unit: keep_local (ground shown with records, or judged; why), covered_by or lifted (target entry), hypothesis (target id).",
     {"type": "object", "properties": {"unit": _TEXT, "what": {"type": "string", "enum": ["keep_local", "covered_by", "hypothesis", "lifted"]}, "ground": {"type": "string", "enum": ["shown", "judged"]},
                                       "why": _TEXT, "records": _TEXTS, "target": _TEXT}, "required": ["unit", "what"]}, _dispose, False),
    ("state_hypothesis", "State a hypothesis: title, kind (component or skill), anchors, refuted_by, needs, and optionally entry_sketch, caller_supplies, reopen_if.",
     {"type": "object", "properties": {"hypothesis": _HYPOTHESIS}, "required": ["hypothesis"]}, _state_hypothesis, False),
    ("update_hypothesis", "Change a hypothesis: add anchors, change needs, withdraw (with why and records), reopen, or name the entry that realised it.",
     {"type": "object", "properties": {"id": _TEXT, "patch": _HYPOTHESIS_PATCH, "why": _TEXT, "records": _TEXTS}, "required": ["id", "patch"]}, _update_hypothesis, False),
    ("lift", "Move a unit and its task-local closure into the library as a draft entry, and derive the copy of its program that uses it.",
     {"type": "object", "properties": {"unit": _TEXT, "name": _TEXT, "entry_kind": {"type": "string", "enum": ["utility", "operation", "check", "condition", "effect_prediction", "skill"]},
                                       "hypothesis": _TEXT}, "required": ["unit"]}, _lift, False),
    ("edit_entry", "A new draft version of an entry: `patch` with source (the whole draft), remove (names), add (definitions), catalog (a skill's entry), returns.",
     {"type": "object", "properties": {"entry": _TEXT, "patch": _OBJECT}, "required": ["entry", "patch"]}, _edit_entry, False),
    ("document", "An entry's contract: when_needed, responsibility, caller_decides, returns {ok, not_ok}. Keeps the version.",
     {"type": "object", "properties": {"entry": _TEXT, "contract": _OBJECT}, "required": ["entry", "contract"]}, _document, False),
    ("scope", "A scope sentence of an entry with the rows it rests on; the host types it shown or stated, and `show` types it shown_earlier for a version that did not show it itself. "
     "`withdraw` (the id of a sentence) with `why` takes one back: it stays on the record and is shown no more.",
     {"type": "object", "properties": {"entry": _TEXT, "text": _TEXT, "rows": {"type": "array"}, "narrows": _TEXT, "withdraw": _TEXT, "why": _TEXT}, "required": ["entry"]},
     _scope, False),
    ("adapt", "A copy of another task's program that uses an entry: `patch` with remove (names), add (definitions), declaration (operations); `replaces`: its units the entry takes over.",
     {"type": "object", "properties": {"task": _TEXT, "entry": _TEXT, "patch": {"type": ["object", "array"]}, "replaces": _TEXTS}, "required": ["task", "entry", "patch"]}, _adapt, False),
    ("try", "One run of a copy on its task's first working start. Spends one episode; never evidence for a label.",
     {"type": "object", "properties": {"entry": _TEXT, "copy": _TEXT, "statement": _TEXT}, "required": ["entry", "copy"]}, _try, False),
    ("run_gate", "The source gate of an entry's draft: the host's starts, the working runs of each copy, the run with the entry disabled. Per-start readings on working starts.",
     {"type": "object", "properties": {"entry": _TEXT, "copies": _TEXTS, "statement": _TEXT}, "required": ["entry", "statement"]}, _run_gate, False),
    ("final", "Declare the draft final: the held-back starts of each copy are run; their readings come as counts, with the state the host set.",
     {"type": "object", "properties": {"entry": _TEXT, "copies": _TEXTS}, "required": ["entry"]}, _final, False),
    ("resolve_conflict", "Dispose of an event: attribute_elsewhere, narrow (text), repair (patch; the host re-runs what the earlier version had shown), withdraw (text), noted.",
     {"type": "object", "properties": {"event": _TEXT, "disposition": {"type": "string", "enum": ["attribute_elsewhere", "narrow", "repair", "withdraw", "noted"]},
                                       "records": _TEXTS, "text": _TEXT, "patch": _OBJECT}, "required": ["event", "disposition", "records"]}, _resolve_conflict, False),
    ("close_round", "Close the round; the owed dispositions of skills are checked, open conflicts are not. When nothing was stated, `none` says in one sentence what was searched. Returns the round's funnel.",
     {"type": "object", "properties": {"none": _TEXT}}, _close_round, False),
]
TOOL_NAMES = tuple(name for name, *_rest in TOOLS)


def told_tools(options: Mapping[str, Any] | None = None) -> list[tuple[str, str, dict[str, Any], Callable[[Curation, Mapping[str, Any]], Any], bool]]:
    """The tools as a session of a campaign with these options reads them: :data:`TOOLS`, each with the description the
    options give it (:func:`friday_one.curation.told.tool_description`). Without options, :data:`TOOLS` itself."""
    from friday_one.curation import told

    return [(name, told.tool_description(name, description, options), source_copy.schema(name, schema, options), handler, read_only) for name, description, schema, handler, read_only in TOOLS]


REFUSED_ABOUT = ("entry", "unit", "task", "copy", "item", "event", "id")  # of a refused call's arguments, what says what it was about
REFUSED_TEXT = 600


def _refused(cur: Curation, tool: str, arguments: Mapping[str, Any], refused: BaseException, read_only: bool) -> None:
    """Keep on the round's record that a call that writes was refused, with what it was about and what the session was told
    (Friday 1.0.1; the PI's fourth addendum, item 7: where a candidate stopped and on what reading). In 1.0 a lift, an
    adaptation or an edit the Host's checks refused left no line here: the reading was with the call's step in the task's log alone.
    The line holds nothing the session was not told, and no session is shown it. A question that was refused is not kept, and a
    failure to keep the line changes nothing of the refusal. What the call wrote besides is undone with it by the round, which
    keeps the line (``stage_curate.Round._keep_notes``)."""
    if read_only:
        return
    try:
        about = {key: arguments[key] for key in REFUSED_ABOUT if isinstance(arguments.get(key), str)}
        cur.note({"kind": "refused", "round": cur.store.round, "tool": tool, "about": about, "text": str(refused)[:REFUSED_TEXT]})
    except Exception:  # noqa: BLE001 - see above
        pass


def register(tools: Any, ctx: Any) -> Curation:
    """Add the Curator's tools to ``tools``; ``ctx.extra["curation"]`` is the round's :class:`Curation`."""
    from friday_one.channel import Refusal
    from friday_one.curation.store import StoreError

    cur = ctx.extra.get("curation")
    if not isinstance(cur, Curation):
        raise ValueError("the Curator's tools need ctx.extra['curation'], a friday_one.curation.tools.Curation")

    def shown(name: str, result: Any) -> str:
        """The text of an answer, whole or a part; refused when it holds what the session may not see."""
        text = result if isinstance(result, str) else json.dumps(result, indent=1, ensure_ascii=False, default=str)
        hidden = [run_name for run_name in cur.hidden_runs() if run_name and run_name in text]
        if hidden:
            cur.note({"kind": "withheld", "tool": name, "why": "named a run of a confirmation set"})
            raise Refusal("The answer would name a run this session may not see; it was not given.")
        if ctx.scan(text):
            raise Refusal("The answer holds words this session may not be shown; it was not given.")
        return text

    def settled(by_task: Mapping[str, Any]) -> None:
        """A copy the gate has settled: handed on for an answer given before the gate ends, unless it would be withheld there too."""
        if cur.parts is None:
            return
        by_task = _with_causes(cur, by_task)
        try:
            shown("run_gate", by_task)
        except Refusal:
            return  # the whole answer is refused as this part is, and says so
        cur.parts(by_task)

    if cur.gate is not None:
        cur.gate.settled = settled

    def bind(name: str, handler: Callable[[Curation, Mapping[str, Any]], Any], read_only: bool) -> Callable[[dict[str, Any], Any], str]:
        def run(arguments: dict[str, Any], _call: Any) -> str:
            if not read_only and cur.closed():
                raise Refusal("The round is closed; nothing more is written in it.", spent=False)
            try:
                result = handler(cur, arguments)
            except Refusal as refused:
                _refused(cur, name, arguments, refused, read_only)
                raise
            except (StoreError, LiftError) as error:
                refused = _findings(error.findings)
                _refused(cur, name, arguments, refused, read_only)
                raise refused from None
            except Exception as error:  # noqa: BLE001 - kept on the Host; the session is told the call failed
                cur.note({"kind": "error", "tool": name, "error": f"{type(error).__name__}: {error}", "at": host_errors.raised_at(error)})
                raise RuntimeError("the Host could not complete this call; what went wrong is recorded on the Host") from None
            try:
                return shown(name, result)
            except Refusal as refused:
                _refused(cur, name, arguments, refused, read_only)
                raise

        return run

    from friday_one import inquiry

    # options ``curator.planning_view`` and ``inquiry.question``: nothing more under ``none`` and ``off``
    for name, description, schema, handler, read_only in [*told_tools(cur.options), *planning_view.curator_tools(cur), *inquiry.curator_tools(cur)]:
        tools.register(name, description, schema, bind(name, handler, read_only), annotations={"readOnlyHint": True} if read_only else None)
    return cur
