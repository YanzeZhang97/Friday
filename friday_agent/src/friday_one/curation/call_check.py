"""Before a copy runs: whether a call of the assembled copy can fit the definition it meets (Friday 1.0.1).

An entry may be edited after it was lifted. The mechanical copy of its source program still calls it as the original
helper was called, and where the edited definition cannot take those arguments every such call raises before a line of the
entry runs. 1.0 found that out by episodes. An option (``curator.call_check``; 1.0: ``off``) reads it from the code.

**What is read.** The assembled copy: the library as the gate links it, and the copy's program. Each name is bound to the
one definition it can meet (:func:`_definitions`), and each call of it is bound to that definition's parameters
(:func:`friday_one.curation.relink.bind`). Nothing is executed.

**What is refused, and why it is a proof.** For an entry that is a function, a gate counts only runs in which the entry's
root function was entered, as the Host's record of calls has it. A call whose arguments do not fit raises before the
function is entered. So where *every* use of the root outside its own body is a call that cannot fit, no run of the copy
enters it, from any start and on any path through the program, and no run of it can pass (:attr:`Reading.shut`). That a
call is reached is not assumed, and an exception the program catches changes nothing.

**What is not refused.** Everything else, and the copy runs as in 1.0: a call that unpacks its arguments or meets a
definition that takes ``*args`` or ``**kwargs``; a name bound more than once, or anywhere else in the source in any scope;
a decorated definition; a root that is also used as a value, or named by the declaration, the catalog or another file of
the copy; an entry that is a skill, which the planner calls; and a copy in which one call fits and another does not, since
whether the other is reached is not known. A call that cannot fit is told in each case (:attr:`Reading.misfits`).

A refusal is no failure, no insufficient evidence and no pass: nothing ran. Its record says so in a word of its own
(:data:`WORD`), spends no episode and counts as no attempt.
"""

from __future__ import annotations

import ast
import dataclasses
import json
import re
from collections import Counter
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from typing import Any

from friday_one.curation.copies_told import CopiesTold
from friday_one.curation.relink import bind

WORD = "call_does_not_fit"  # ``readings.not_started.phase`` of a copy that was not run for it
OFF, PROVEN = "off", "proven"  # the values of ``curator.call_check``
PROGRAM = "program.py"
LIBRARY = "the library"
MOST = 160  # characters of a call as it is told


@dataclasses.dataclass(frozen=True)
class Misfit:
    """A call that raises wherever it is reached."""

    name: str
    where: str  # :data:`PROGRAM` or :data:`LIBRARY`
    function: str | None  # the function the call stands in; None at the top level
    line: int | None  # of the copy's program, as ``show`` gives it; None in the library
    call: str
    definition: str
    why: str

    def told(self) -> str:
        place = f"line {self.line} of the copy's program" if self.line is not None else "the library"
        inside = f", in `{self.function}`" if self.function else ""
        return f"{place}{inside}: `{self.call}` does not fit `{self.definition}`: {self.why}"


@dataclasses.dataclass(frozen=True)
class Reading:
    misfits: tuple[Misfit, ...] = ()
    root: str | None = None
    shut: bool = False  # no run of the copy can enter the root: proven

    def refusal(self) -> dict[str, Any]:
        """What the record and the session hold of a copy that is not run."""
        return {"entry_function": self.root, "calls": [item.told() for item in self.misfits if item.name == self.root]}

    def notes(self) -> list[str]:
        """The calls that cannot fit and prove nothing of the copy as a whole: whether a run reaches them is not known."""
        return [item.told() for item in self.misfits if not (self.shut and item.name == self.root)]


NOTHING = Reading()


def refused(record: Mapping[str, Any]) -> bool:
    """Whether an experiment's record is of a copy this check kept from running."""
    told = (record.get("readings") or {}).get("not_started")
    return isinstance(told, Mapping) and told.get("phase") == WORD


# ------------------------------------------------------------------------------------------------ the names
def _bindings(tree: ast.AST) -> Iterator[str]:
    """Every name bound anywhere in ``tree``, in any scope and by any form, once for each place."""
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
            yield node.name
        elif isinstance(node, ast.Name) and not isinstance(node.ctx, ast.Load):
            yield node.id
        elif isinstance(node, ast.arg):
            yield node.arg
        elif isinstance(node, ast.alias):
            yield (node.asname or node.name).split(".")[0]
        elif isinstance(node, ast.Global | ast.Nonlocal):
            yield from node.names
        elif isinstance(node, ast.ExceptHandler | ast.MatchAs | ast.MatchStar) and node.name:
            yield node.name
        elif isinstance(node, ast.MatchMapping) and node.rest:
            yield node.rest


def _definitions(trees: Iterable[ast.Module]) -> dict[str, ast.FunctionDef]:
    """The functions whose name can mean nothing else in the assembled source: one plain ``def`` at the top level, and no
    other binding of the name in any scope. (The executor's language has no ``globals``, ``getattr`` or ``exec``.)"""
    trees = list(trees)
    bound = Counter(name for tree in trees for name in _bindings(tree))
    return {node.name: node for tree in trees for node in tree.body if isinstance(node, ast.FunctionDef) and not node.decorator_list and bound[node.name] == 1}


def fits(call: ast.Call, definition: ast.FunctionDef) -> str:
    """``ok``, ``unknown`` where nothing is proven (either side takes arguments that are not written out), or why it cannot fit."""
    if definition.args.vararg is not None or definition.args.kwarg is not None:
        return "unknown"
    return bind(call, definition)


def _names_it(text: str, root: str) -> bool:
    """Whether a word of a declaration may name the function: the name alone, or the name called."""
    return text.strip() == root or re.search(rf"\b{re.escape(root)}\s*\(", text) is not None


def _words(value: Any) -> Iterator[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, Mapping):
        for key, item in value.items():
            yield from (*_words(key), *_words(item))
    elif isinstance(value, Sequence) and not isinstance(value, bytes):
        for item in value:
            yield from _words(item)


# ------------------------------------------------------------------------------------------------ the reading
def read(program: str, library: str, *, root: str | None, kit: str = "", named: Any = None, others: Iterable[str] = ()) -> Reading:
    """The calls of an assembled copy that cannot fit, and whether they shut its entry out.

    ``root``: the function by which the entry is entered (None: an entry the planner calls). ``named``: the declaration
    and the catalog, whose words may name a function; ``others``: the texts of the copy's other files. A source that does
    not parse is read as nothing: the checks of 1.0 refuse it."""
    try:
        trees = {PROGRAM: ast.parse(program), LIBRARY: ast.parse(library), "the kit": ast.parse(kit)}
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return NOTHING
    known = _definitions(trees.values())
    misfits: list[Misfit] = []
    enters = False  # whether some use of the root may enter it
    own = {id(node) for statement in known[root].body for node in ast.walk(statement)} if root in known else set()
    for where, tree in trees.items():
        for statement in tree.body:
            function = statement.name if isinstance(statement, ast.FunctionDef) else None
            called = {id(node.func): node for node in ast.walk(statement) if isinstance(node, ast.Call)}
            for node in sorted((item for item in ast.walk(statement) if isinstance(item, ast.Name) and isinstance(item.ctx, ast.Load) and item.id in known),
                               key=lambda item: (item.lineno, item.col_offset)):
                call = called.get(id(node))
                why = "unknown" if call is None else fits(call, known[node.id])
                if why in ("ok", "unknown"):
                    enters = enters or (node.id == root and id(node) not in own)
                    continue
                definition = known[node.id]
                text = " ".join(ast.unparse(call).split())
                misfits.append(Misfit(name=node.id, where=where, function=function, line=node.lineno if where == PROGRAM else None, call=text if len(text) <= MOST else text[:MOST - 3] + "...",
                                      definition=f"{node.id}({ast.unparse(definition.args)})", why=why))
    of_root = [item for item in misfits if item.name == root]
    enters = enters or (root is not None and (any(_names_it(word, root) for word in _words(named)) or any(root in text for text in others)))
    return Reading(misfits=tuple(misfits), root=root, shut=root in known and not enters and bool([item for item in of_root if item.function != root]))


def of_copy(workshop: Any, copy: Any, draft: Any, drafts: Sequence[Any]) -> Reading:
    """:func:`read` of ``copy`` (:class:`friday_one.curation.lift.Copy`) linked with ``drafts`` as the gate links it, for the entry ``draft``."""
    try:
        library, catalog, _replaced, _collisions = workshop.compose(copy.base, drafts)
        named = [catalog, None if copy.declaration is None else json.loads(copy.declaration)]
    except (SyntaxError, ValueError):
        return NOTHING
    others = [data.decode("utf-8", errors="replace") for data in copy.files.values()]
    return read(copy.program, library, root=None if draft.kind == "skill" else draft.root, kit=workshop.kit, named=named, others=others)


# ------------------------------------------------------------------------------------------------ the refusal
NOT_RUN = "not run: no call of it can enter the entry"
BESIDE = "not run: another copy of this call cannot enter the entry"
WHY = ("Nothing was run, and no episode and no repair was used. In a copy listed with its calls, every call of the entry raises before the entry is entered, "
       "so no run of that copy could pass. Two things can be changed: the entry, so that it takes the call the copy makes, or a copy you wrote, so that it calls "
       "the entry as it now is. The copy of the source program is the host's and keeps the calls the original made.")
AS_IT_IS = "a gate would not run it as it is: no call of it can enter the entry"


def record(store: Any, subject: Any, refusal: Mapping[str, Any], *, entry: str, version: str, statement: str, by: str, episodes_left: int, kind: str | None = None) -> dict[str, Any]:
    """The record of a copy that is not run because it is shut: no start, no run, no outcome, and the calls that cannot fit."""
    made = store.register_experiment({"kind": kind or ("gate" if subject.source else "adoption"), "entry": entry, "version": version, "task": subject.task, "statement": statement,
                                      "copies": [subject.copy_id] if subject.copy_id else [], "starts": {"working": [], "confirmation": []}}, by=by)
    store.record_experiment(made["id"], costs={"episodes": 0}, by="host", readings={
        "phase": "not_started", "verdict": "refused", "bound": {"version": version, "copy": subject.copy_id},
        "not_started": {"phase": WORD, "round": store.round, "episodes_left": episodes_left, **refusal}})
    return made


def refuse(store: Any, readings: Sequence[Reading], subjects: Sequence[Any], *, entry: str, version: str, statement: str, by: str, episodes_left: int, kind: str | None = None) -> dict[str, Any]:
    """The answer of a call in which a copy is shut (:attr:`Reading.shut`), and that copy's record. ``readings``: one of each of ``subjects``.

    The whole call stops, as at a static finding of the gate (G1), and every such copy is told at once. Only a copy that
    is shut has a record: of the others nothing was found and nothing ran."""
    told, made = CopiesTold(), []
    for subject, reading in zip(subjects, readings, strict=True):
        if not reading.shut:
            told.put(subject, {"outcome": BESIDE})
            continue
        kept = record(store, subject, reading.refusal(), entry=entry, version=version, statement=statement, by=by, episodes_left=episodes_left, kind=kind)
        made.append(kept["id"])
        told.put(subject, {"outcome": NOT_RUN, **reading.refusal()}, experiment=kept["id"])
    return {"outcome": f"not_started:{WORD}", "why": WHY, "experiments": made, "by_task": told.by_task(), "episodes_left": episodes_left}


def refuse_question(cur: Any, entry: Mapping[str, Any], subject: Any) -> None:
    """``curator.call_check: proven``: refuse a question (``inquire``) that would run ``subject`` when it is shut, with what a gate says of such a copy.
    Nothing ran and no answer is on file, so the same question may be asked of a copy that fits. Nothing under ``off`` (1.0)."""
    from friday_one.channel import Refusal
    from friday_one.curation import source_copy

    if cur.option("curator.call_check") != PROVEN:
        return
    draft = cur.draft(entry)[1]
    reading = of_copy(cur.workshop, subject.copy, draft, [draft])
    if reading.shut:
        raise Refusal(f"Copy {subject.copy_id} of {subject.copy.task}: {NOT_RUN}: {' | '.join(reading.refusal()['calls'])}. {source_copy.why_not_run(cur, own=subject.source)}", spent=False)


def beside_an_edit(copies: Mapping[str, Any], read_: Callable[[Any], Reading]) -> list[dict[str, Any]]:
    """What a session is told when it edits an entry or writes a copy: of each copy (by its id) the calls that cannot fit the
    entry as it now is, and whether a gate would run it. A note: the edit and the copy are kept, since an entry may be made
    more general before its copies are."""
    told = []
    for ident, copy in copies.items():
        reading = read_(copy)
        if reading.misfits:
            told.append({"copy": ident, "task": copy.task, "calls": [item.told() for item in reading.misfits], **({"gate": AS_IT_IS} if reading.shut else {})})
    return told


def notes(readings: Sequence[Reading], subjects: Sequence[Any]) -> list[dict[str, Any]]:
    """Of the copies that run, the calls that raise wherever a run reaches them; none where there is none."""
    return [{"copy": subject.copy_id, "task": subject.task, "calls": found} for subject, reading in zip(subjects, readings, strict=True) if (found := reading.notes())]
