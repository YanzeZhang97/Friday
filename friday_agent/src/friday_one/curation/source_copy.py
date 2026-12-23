"""Which copy carries the source gate of a version (Friday 1.0.1, an option).

A version is published by the gate of a copy of the program its entry was lifted from. That copy is the Host's: the original
program with the lifted code taken out and its calls sent to the entry. An entry may be made more general after it was lifted, so
that it no longer takes those calls; then no run of the Host's copy enters it (:mod:`friday_one.curation.call_check` proves it from the code),
and in 1.0 the way on is a branch in the entry that answers the old call, which no program needs.

``curator.source_copy: adapted_when_shut`` lets a copy the session wrote stand in its place, and only where all of this is shown:

1. the source program's own copy cannot enter the version (``proven``). Where it can, it is the source copy: an adapted copy is no
   way round an own copy that failed or might fail;
2. the patch is confined (:func:`changed_beside`): every other statement of the program, its declaration and its files are as they
   were, what the patch defines bears a name it removed, and what it removed is the lifted code, code the entry is said to
   take over (``replaces`` of the copy, a disposition of the unit, an anchor of the entry's hypothesis), or what only these reached;
3. every use of the entry in it is a call that fits (:func:`calls_not_shown_to_fit`);
4. what the patch adds reaches a tool that moves the robot only through the entry (:func:`reaches_beside`).

**The record of each run is the backstop of the fourth.** A counted run in which a tool that moves the robot was called under what
the patch adds and not under the entry is no passed start, whatever the code was read as; nor is one in which the entry moved nothing
from a start where the original's run moved in the code taken over (:class:`InPlace`). Where the record does not say, the start settles nothing.

**The gate is the same**: kind ``gate``, the Host's starts, the repeat, the run with the entry disabled, the held-back starts, the
attempts and the publication. **Its failures are not all the entry's.** A start fails the gate whatever failed; against the entry
counts only what the record lays to it. A run that moved beside the entry is not laid to it, and neither is a run whose program
ended by an exception: the record does not say in which function it was raised (:data:`NOT_TOLD`).

**A held-back start tells no cause.** A session is told the counts of its readings, as in 1.0, and of such a copy no code of a failure
(``gate.Gate._told_final``). No lost held-back start is laid to the entry in the ledger, however its run ended: were only some, the counters of the
ledger and the conflicts they open would tell which way it was.

**What such a version does not show.** That the entry answers the call of the unit it was lifted from: the first condition is the proof
that it does not. The Host's label of the version says so (:data:`WORDS`), and with it every place the label goes to: the release, its
cards and its index, which a later task reads. The own copy has a record that it was not run, with its calls.
"""

from __future__ import annotations

import ast
import dataclasses
import json
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from friday_one.curation import call_check, cut_from, run_facts

MECHANICAL, WHEN_SHUT = "mechanical", "adapted_when_shut"  # the values of ``curator.source_copy``
OPTION, CHECK = "curator.source_copy", "curator.call_check"
FIELD = "source_copy"  # of an experiment's ``readings``
NOT_CARRYING = "entry_not_carrying"  # a code of :data:`friday_one.curation.gate.FAILURES`
OVER = ("lifted", "covered_by")  # the dispositions of a unit that say an entry takes it over

# What a session reads. The four refusals, in the order of the conditions; each is followed by the lines of the copy it is about.
CAN_ENTER = "not started: the source program's own copy can enter this version and is its source copy"
NOT_CONFINED = "not started: the patch changes code the entry does not take over"
DOES_NOT_FIT = "not started: a call of the entry in this copy does not fit"
BESIDE_IT = "not started: what the patch adds can reach a tool that moves the robot without the entry"
REFUSALS = (CAN_ENTER, NOT_CONFINED, DOES_NOT_FIT, BESIDE_IT)
NO_SUCH = "`source` names an adapted copy of the task the entry was lifted from."
MOVED_BY_THE_PATCH = "a tool that moves the robot was called by what the patch adds, not by the entry"
MOVED_NOTHING = "the entry called no tool that moves the robot, where the code it takes over did"
# One clause more on :data:`friday_one.curation.call_check.WHY`, where the copy that is not run is the source program's own (:func:`why_not_run`).
IN_ITS_PLACE = "; in its place, `source` of `run_gate` may name a copy of the source task that you wrote"
WORDS = "source: adapted copy; does not take the call of the unit it was lifted from"
# On the Host's record.
NOT_TOLD = "the program ended by an exception, and the record does not say whether the entry or the patch raised it"
NOT_LAID = "a lost held-back start of an adapted source copy is laid to neither the entry nor the patch"


def problems(raw: Any) -> list[str]:
    """What keeps ``curator.source_copy`` of a campaign.json from standing with the other options (called by ``config.problems``): its
    first condition is a result of the check before a copy runs."""
    from friday_one import methods

    section = raw.get(methods.SECTION) if isinstance(raw, Mapping) and isinstance(raw.get(methods.SECTION), Mapping) else {}
    if section.get(OPTION) == WHEN_SHUT and section.get(CHECK, methods.declared()[CHECK].default) != call_check.PROVEN:
        return [f"`methods.{OPTION}` is `{WHEN_SHUT}`, which rests on the check that the source program's own copy cannot enter the entry: set `methods.{CHECK}` to `{call_check.PROVEN}`"]
    return []


def why_not_run(cur: Any, *, own: bool) -> str:
    """What the check before a run says of the copies it kept from running (:data:`friday_one.curation.call_check.WHY`), with what this option adds to
    the things that can be done. ``own``: the source program's own copy is among them; of any other copy the option changes nothing."""
    return f"{call_check.WHY.removesuffix('.')}{IN_ITS_PLACE}." if own and cur.option(OPTION) == WHEN_SHUT else call_check.WHY


def schema(name: str, base: dict[str, Any], options: Mapping[str, Any] | None) -> dict[str, Any]:
    """The arguments of a tool under these options: ``base`` itself but for ``run_gate`` under ``adapted_when_shut``."""
    if name != "run_gate" or (options or {}).get(OPTION) != WHEN_SHUT:
        return base
    return {**base, "properties": {**base["properties"], "source": {"type": "string"}}}


# ------------------------------------------------------------------------------------------------ reading the code
def _bound(node: ast.stmt) -> set[str]:
    from friday_agent import skill_package

    return set(skill_package._binds(node))


def _reads(node: ast.AST) -> set[str]:
    return {item.id for item in ast.walk(node) if isinstance(item, ast.Name) and isinstance(item.ctx, ast.Load)}


def _line(node: ast.AST, text: str = "", *, inside: str | None = None, of: str = "of the copy's program") -> str:
    shown = " ".join((text or ast.unparse(node)).split())
    shown = shown if len(shown) <= call_check.MOST else shown[:call_check.MOST - 3] + "..."
    return f"line {node.lineno} {of}{f', in `{inside}`' if inside else ''}: `{shown}`"


def _name_of(node: ast.stmt) -> str:
    return node.name if isinstance(node, ast.FunctionDef | ast.ClassDef) else ast.unparse(node)


def _only_reached_by(statements: Sequence[ast.stmt], taken: Iterable[str]) -> set[str]:
    """``taken``, and every name of the program that nothing but code of ``taken`` reads (what only that code reached)."""
    taken = set(taken)
    names = [(_bound(node), _reads(node)) for node in statements]
    while True:
        more = {name for bound, _read in names for name in bound - taken
                if (readers := [other for other, read in names if name in read and other != bound]) and all(other and other <= taken for other in readers)}
        if not more:
            return taken
        taken |= more


def changed_beside(frozen: Any, copy: Any, *, taken: Iterable[str]) -> list[str]:
    """What ``copy`` (:class:`friday_one.curation.lift.Copy`) changes of the program ``frozen`` beside the code ``taken`` over, a line
    each; empty where the patch is confined to it. Read from the two programs; of the copy's own record only the names it says it removed
    and added are used, and what they do not account for is a change."""
    before, after = ast.parse(frozen.program).body, ast.parse(copy.program).body
    removed, added = set(copy.removed), set(copy.added)
    found: list[str] = []
    kept = [node for node in before if not _bound(node) & removed]
    stayed = [node for node in after if not _bound(node) & added]
    if [ast.dump(node) for node in kept] != [ast.dump(node) for node in stayed]:
        was = [ast.dump(node) for node in kept]
        other = [node for node in stayed if ast.dump(node) not in was]
        found += [_line(node) for node in other] or ["a statement of the program that the patch does not name is gone, or stands in another place"]
    for node in after:
        for name in sorted(_bound(node) & (added - removed)):
            found.append(f"{_line(node, name)} is a name the program did not have")
    region = _only_reached_by(before, taken)
    for node in before:
        for name in sorted(_bound(node) & (removed - region)):
            found.append(f"{_line(node, name, of='of the program')} is not said to be taken over by the entry (`replaces` of `adapt`)")
    if (None if frozen.declaration is None else json.loads(frozen.declaration)) != (None if copy.declaration is None else json.loads(copy.declaration)):
        found.append("the declaration")
    if dict(frozen.files) != dict(copy.files):
        found.append("a file beside the program")
    return found


def _uses(program: str, root: str) -> Iterator[tuple[ast.Name, ast.Call | None, str | None]]:
    """Every place of the program that reads ``root``: the name, the call of it where it is one, and the function it stands in."""
    for statement in ast.parse(program).body:
        inside = statement.name if isinstance(statement, ast.FunctionDef) else None
        called = {id(node.func): node for node in ast.walk(statement) if isinstance(node, ast.Call)}
        found = [node for node in ast.walk(statement) if isinstance(node, ast.Name) and node.id == root and isinstance(node.ctx, ast.Load)]
        for node in sorted(found, key=lambda item: (item.lineno, item.col_offset)):
            yield node, called.get(id(node)), inside


def _read_uses(program: str, library: str, kit: str, root: str) -> Iterator[tuple[str, str, bool]]:
    """Each use of ``root`` in the program with what is known of it: ``ok``, or why it is not a call shown to fit; and whether it may enter
    the function (a use that raises does not)."""
    definition = call_check._definitions([ast.parse(program), ast.parse(library), ast.parse(kit)]).get(root)
    for node, call, inside in _uses(program, root):
        if definition is None:
            yield _line(call or node, inside=inside), "what the name means there is not known", True
        elif call is None:
            yield _line(node, inside=inside), "it is used as a value", True
        else:
            why = call_check.fits(call, definition)
            yield _line(call, inside=inside), "what it is given is not written out" if why == "unknown" else why, why in ("ok", "unknown")


def calls_not_shown_to_fit(program: str, library: str, kit: str, root: str, named: Any = None) -> list[str]:
    """The uses of the entry's function in a copy that are not calls shown to fit it, a line each; the declaration, where it may name the function."""
    found = [f"{line}: {why}" for line, why, _enters in _read_uses(program, library, kit, root) if why != "ok"]
    return found + (["the declaration may name the function"] if any(call_check._names_it(word, root) for word in call_check._words(named)) else [])


def _functions_in(program: str, added: Iterable[str]) -> tuple[str, ...]:
    """``added`` with the names of the functions written inside what it defines, as a run's record names them, but for those the rest of the
    program has too."""
    added = set(added)
    inside: dict[bool, set[str]] = {True: set(), False: set()}
    for statement in ast.parse(program).body:
        inside[bool(_bound(statement) & added)] |= {"<lambda>" if isinstance(node, ast.Lambda) else node.name for node in ast.walk(statement) if isinstance(node, ast.FunctionDef | ast.Lambda)}
    return tuple(sorted(added | (inside[True] - inside[False])))


def reaches_beside(program: str, library: str, kit: str, *, added: Iterable[str], root: str) -> list[str]:
    """How what a patch ``added`` can come to a tool that moves the robot without passing through ``root``: a line for the first
    such place of each added statement, with the names it goes through; empty where the code shows that it cannot.

    Followed is every name a function reads, called or not, through the program, the library and the kit. A call of something that is no
    name of theirs (a parameter, a local value) may be a call of anything, so it is such a place too."""
    from friday_agent.isolation.planner import MOTION_TOOLS

    trees = [ast.parse(text) for text in (program, library, kit)]
    defined: dict[str, list[ast.stmt]] = {}
    for tree in trees:
        for node in tree.body:
            for name in _bound(node):
                defined.setdefault(name, []).append(node)

    def place(node: ast.stmt, start: ast.stmt) -> tuple[ast.AST, str] | None:
        """The first place of one statement that is, or may be, a tool that moves."""
        local = {item.arg for item in ast.walk(node) if isinstance(item, ast.arg)} | {item.id for item in ast.walk(node) if isinstance(item, ast.Name) and not isinstance(item.ctx, ast.Load)}
        local -= _bound(node) if not isinstance(node, ast.FunctionDef) else set()
        for item in sorted((one for one in ast.walk(node) if hasattr(one, "lineno")), key=lambda one: (one.lineno, one.col_offset)):
            if isinstance(item, ast.Name) and isinstance(item.ctx, ast.Load) and item.id in MOTION_TOOLS or isinstance(item, ast.Attribute) and item.attr in MOTION_TOOLS:
                return item, "a tool that moves the robot"
            if isinstance(item, ast.Call) and node is start and not isinstance(node, ast.FunctionDef):
                return item, "a call outside a function, which the record of a run would not name"
            if isinstance(item, ast.Call) and not isinstance(item.func, ast.Attribute) and (not isinstance(item.func, ast.Name) or item.func.id in local):
                return item, "a call of a value, which may be such a tool"
        return None

    found = []
    for start in [node for node in trees[0].body if _bound(node) & set(added)]:
        waiting: list[tuple[ast.stmt, tuple[str, ...]]] = [(start, ())]
        seen = {id(start)}
        while waiting:
            node, through = waiting.pop(0)
            if (there := place(node, start)) is not None:
                way = f", through {' and '.join(f'`{name}`' for name in through)}" if through else ""
                where = _line(there[0], inside=start.name if isinstance(start, ast.FunctionDef) else None) if node is start else _line(start, _name_of(start))
                found.append(f"{where}{way}: {there[1]}")
                break
            for name in sorted(_reads(node) - {root}):
                for other in defined.get(name, ()):
                    if id(other) not in seen:
                        seen.add(id(other))
                        waiting.append((other, (*through, name)))
    return found


# ------------------------------------------------------------------------------------------------ reading a run
def acts_of(place: InPlace, run: Any) -> dict[str, Any]:
    """The calls of tools that move the robot in a run of the copy, as its record has their origin: ``entry``, those issued under
    the entry's function; ``patch``, those issued under what the patch adds and not under the entry; and ``raised``, whether an exception ended its
    program. None where the record does not say."""
    from friday_agent.rows import read_rows

    try:
        rows = read_rows(Path(run.directory), "record")
        moving = _moving(rows)
    except Exception as failure:  # noqa: BLE001 - what a record does not say is not claimed
        return {"entry": None, "patch": None, "raised": None, "why": f"{type(failure).__name__}: {failure}"[:run_facts.MOST]}
    added = set(place.added)
    return {"entry": sum(1 for names in moving if place.root in names), "patch": sum(1 for names in moving if place.root not in names and names & added),
            "raised": bool(run_facts.signature(rows)["raises"])}


def _moving(rows: Sequence[Mapping[str, Any]]) -> list[set[str]]:
    """Of each call of a tool that moves the robot, the functions of the program it was issued under (``ValueError``: calls were served and
    the record holds no origin of any)."""
    from friday_agent.isolation.planner import MOTION_TOOLS

    origins = [row for row in rows if row.get("event") == "call_origin"]
    served = next((row.get("tools_served") for row in rows if row.get("event") == "program_end"), None)
    if not origins and served != []:
        raise ValueError("the record holds no origin of a call")
    return [{str(frame[0]) for frame in row.get("by") or ()} for row in origins if str(row.get("tool")).rsplit(".", 1)[-1] in MOTION_TOOLS]


@dataclasses.dataclass
class InPlace:
    """An adapted copy that stands in the place of the source program's own copy, and what the records of its runs show."""

    copy: str
    of: str  # the source program's own copy
    root: str  # the entry's function
    added: tuple[str, ...]
    removed: tuple[str, ...]
    calls: tuple[str, ...]  # of the own copy, those that cannot fit
    runs: dict[str, dict[str, Any]] = dataclasses.field(default_factory=dict)  # by run, :func:`acts_of`

    def record(self) -> dict[str, Any]:
        """What the experiment says of it."""
        return {FIELD: {"copy": self.copy, "in_place_of": self.of, "entry_function": self.root, "added": list(self.added), "removed": list(self.removed), "calls": list(self.calls),
                        "takes_the_call_it_was_lifted_with": False, "runs": dict(self.runs)}}

    @classmethod
    def on_record(cls, told: Mapping[str, Any]) -> InPlace:
        return cls(copy=told["copy"], of=told["in_place_of"], root=told["entry_function"], added=tuple(told["added"]), removed=tuple(told["removed"]), calls=tuple(told["calls"]),
                   runs=dict(told.get("runs") or {}))

    def read(self, reading: Any, runs: Sequence[Any], original: str | None) -> Any:
        """``reading`` (:class:`friday_one.curation.gate.StartReading`) with who moved the robot in ``runs``, the valid runs of the start: a start that would
        have passed, or was lost, is ``not_tested`` where the patch moved in one of them. ``original``: the name of the original's run from there."""
        return dataclasses.replace(reading, **self.changes(reading.reading, reading.unresolved, runs, original))

    def changes(self, reading: str, unresolved: str | None, runs: Sequence[Any], original: str | None) -> dict[str, Any]:
        """What :meth:`read` changes of a start, or of a pair of a regression (:meth:`friday_one.curation.gate.Gate.regress`), which holds the same fields."""
        for run in runs:
            self.runs[str(run.name)] = acts_of(self, run)
        seen = [self.runs[str(run.name)] for run in runs]
        if unresolved:
            return {}  # it settles nothing already
        if any(told["patch"] for told in seen):
            return {"reading": "not_tested", "failed": NOT_CARRYING, "why": MOVED_BY_THE_PATCH}
        if reading != "preserved":
            return {}
        if any(told["patch"] is None for told in seen):
            return {"reading": "undetermined", "unresolved": "entry_not_on_record", "why": "the copy met; whether the entry moved the robot is not on record"}
        if not any(told["entry"] for told in seen) and self._moved_before(runs[-1], original):
            return {"reading": "not_tested", "failed": NOT_CARRYING, "why": MOVED_NOTHING}
        return {}

    def _moved_before(self, run: Any, original: str | None) -> bool:
        """Whether the original's run issued a call of a tool that moves in the code taken over; False where no record says so."""
        from friday_agent.rows import read_rows

        try:
            return original is not None and any(names & set(self.removed) for names in _moving(read_rows(Path(run.directory).parent / original, "record")))
        except Exception:  # noqa: BLE001 - what the original's record does not say is not asked of the copy
            return False

    def attribution(self, reading: str, runs: Iterable[str], *, held_back: bool = False) -> str | None:
        """Why a start read as lost is not laid to the entry in its row; None where it is, and for every other start. The gate fails either way.
        ``held_back``: a lost held-back start is never laid to the entry, since a session counts the rows of either kind and would read from
        them how the runs ended; how each did is in ``runs``, which it is not shown."""
        if reading != "lost":
            return None
        if held_back:
            return NOT_LAID
        return NOT_TOLD if any(self.runs[run]["raised"] is not False for run in runs if run in self.runs) else None


# ------------------------------------------------------------------------------------------------ at the gate
def _taken(cur: Any, entry: Mapping[str, Any], own: Any, copy: Any) -> set[str]:
    """The names of the source program the entry takes over: the lifted code, and the units that are said to be taken over."""
    from friday_one.curation.lift import DEFINED_ANEW

    said = {name for name in copy.removed if DEFINED_ANEW.format(name=name) in copy.notes}
    units = {str(unit["ref"]) for unit in cur.store.units(copy.task) if (unit.get("disposition") or {}).get("what") in OVER and unit["disposition"].get("ref") == entry["id"]}
    if entry.get("hypothesis"):
        units |= {str(ref) for ref in cur.store.hypothesis(entry["hypothesis"]).get("anchors") or () if str(ref).rsplit(":", 1)[0] == copy.task}
    return set(own.removed) | said | {ref.rsplit(":", 1)[-1] for ref in units}


def _checked(cur: Any, entry: Mapping[str, Any], draft: Any, own_id: str, ident: str) -> InPlace:
    """The adapted copy ``ident`` in the place of the own copy, or the refusal with every condition that is not shown."""
    own, copy = cur.copy_of(own_id), cur.copy_of(ident)
    shut = call_check.of_copy(cur.workshop, own, draft, [draft])
    if not shut.shut:
        library = cur.workshop.compose(own.base, [draft])[0]
        lines = [] if draft.kind == "skill" else [line for line, _why, enters in _read_uses(own.program, library, cur.workshop.kit, draft.root) if enters]
        raise _refusal([(CAN_ENTER, lines)])
    library = cur.workshop.compose(copy.base, [draft])[0]
    declaration = None if copy.declaration is None else json.loads(copy.declaration)
    found = [(NOT_CONFINED, changed_beside(cur.program(copy.task), copy, taken=_taken(cur, entry, own, copy))),
             (DOES_NOT_FIT, calls_not_shown_to_fit(copy.program, library, cur.workshop.kit, draft.root, declaration)),
             (BESIDE_IT, reaches_beside(copy.program, library, cur.workshop.kit, added=copy.added, root=draft.root))]
    if any(lines for _sentence, lines in found):
        raise _refusal([(sentence, lines) for sentence, lines in found if lines])
    return InPlace(copy=ident, of=own_id, root=draft.root, added=_functions_in(copy.program, copy.added), removed=copy.removed, calls=tuple(shut.refusal()["calls"]))


def _refusal(found: Sequence[tuple[str, Sequence[str]]]) -> Exception:
    from friday_one.channel import Refusal

    return Refusal(" ".join(f"{sentence}{': ' + ' | '.join(lines) if lines else ''}." for sentence, lines in found), spent=False)


def again(experiments: Iterable[Mapping[str, Any]], entry: str, program: Any) -> InPlace | None:
    """The adapted source copy that ``program``, a pair of a regression, is; None for every other program. Its runs are read as in its gate."""
    from friday_one.curation.gate import copy_digest
    from friday_one.curation.lift import Copy

    if not isinstance(program, Copy):
        return None
    found = [item["readings"] for item in experiments if item["kind"] == "gate" and item["entry"] == entry and (item.get("readings") or {}).get(FIELD)]
    told = next((item[FIELD] for item in reversed(found) if (item.get("bound") or {}).get("copy_digest") == copy_digest(program)), None)
    return None if told is None else InPlace.on_record({**told, "runs": {}})


def standing(cur: Any, entry: Mapping[str, Any], version: Mapping[str, Any], draft: Any, subjects: Sequence[Any], *, own: str | None, named: str | None = None) -> list[Any]:
    """The copies of a call (:class:`friday_one.curation.gate.Subject`) with the source copy its version has. ``own``: the source program's
    own copy; ``named``: the adapted copy asked for in its place. Under ``mechanical`` (1.0), and where neither this call nor an earlier
    gate of the version named one, ``subjects`` as they are."""
    from friday_one.channel import Refusal
    from friday_one.curation.gate import Subject

    if cur.option(OPTION) != WHEN_SHUT:
        return list(subjects)
    before, passed = _before(cur.store.experiments(), entry["id"], version["version"])
    if named is None and (before is None or version["status"] != "draft" and not {before["copy"], before["in_place_of"]} & {item.copy_id for item in subjects}):
        return list(subjects)
    if named is not None and not passed and (before is None or before["copy"] != named):
        known = {str(item["id"]): item for item in entry.get("copies") or ()}
        if own is None or named == own or named not in known or known[named]["task"] not in entry["source_tasks"]:
            raise Refusal(NO_SUCH, spent=False)
        place = _checked(cur, entry, draft, own, named)
    elif before is None:  # its source gate passed with the source program's own copy
        raise _refusal([(CAN_ENTER, [])])
    else:
        place = InPlace.on_record(before)
    copy = cur.copy_of(place.copy)
    mine = Subject(copy=copy, original=cur.program(copy.task), source=True, copy_id=place.copy, in_place=place)
    cut_from.refuse(cur, [mine])
    return [mine, *(item for item in subjects if item.copy_id not in (place.of, place.copy))]


def _before(experiments: Iterable[Mapping[str, Any]], entry: str, version: str) -> tuple[Mapping[str, Any] | None, bool]:
    """What the source gate of the version says of an adapted source copy, and whether that gate passed: the one that passed, or else the last.
    None where its source copy was the program's own, or there was no gate."""
    ran = [item for item in experiments if item["kind"] == "gate" and item["entry"] == entry and item["version"] == version and not call_check.refused(item)]
    passed = [item for item in ran if item.get("outcome") == "passed"]
    chosen = (passed or ran)[-1:]
    return ((chosen[0].get("readings") or {}).get(FIELD) if chosen else None), bool(passed)


def own_copy_not_run(store: Any, subject: Any, *, entry: str, version: str, statement: str, by: str, episodes_left: int) -> tuple[Any, dict[str, Any], str]:
    """The source program's own copy beside the adapted one that stands in its place: what is told of it, and its record (one a version)."""
    place = subject.in_place
    own = SimpleNamespace(task=subject.task, copy_id=place.of, source=True, in_place=None)
    refusal = {"entry_function": place.root, "calls": list(place.calls)}
    known = next((item for item in store.experiments() if item["entry"] == entry and item["version"] == version and item["copies"] == [place.of] and call_check.refused(item)), None)
    record = known or call_check.record(store, own, refusal, entry=entry, version=version, statement=statement, by=by, episodes_left=episodes_left)
    return own, {"outcome": call_check.NOT_RUN, **refusal}, str(record["id"])


# ------------------------------------------------------------------------------------------------ what is said of the version
def stands(experiments: Sequence[Mapping[str, Any]], inherits: Callable[[str], str | None], entry: str, version: str | None) -> Mapping[str, Any] | None:
    """The adapted source copy the evidence of a version rests on: of the gate that passed for it, or for the version it inherits from."""
    seen: set[str] = set()
    while version is not None and version not in seen:
        seen.add(version)
        passed = [item for item in experiments if item["kind"] == "gate" and item["entry"] == entry and item["version"] == version and item.get("outcome") == "passed"]
        if passed:
            return (passed[-1].get("readings") or {}).get(FIELD)
        version = inherits(version)
    return None


def words(store: Any, experiments: Sequence[Mapping[str, Any]], entry: str, version: str) -> str:
    """What the label of an offered version adds; nothing where its source copy was the program's own."""
    return f" · {WORDS}" if stands(experiments, lambda one: store.version(entry, one).get("inherits"), entry, version) else ""
