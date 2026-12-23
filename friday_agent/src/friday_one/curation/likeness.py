"""The answers of ``similar_code`` and ``compare`` read from the syntax trees (option ``curator.similarity: structure``).

The Curator names a unit, an entry or a source; :mod:`friday_one.curation.structure` says what the code of others shares
with it. Functions are read against functions (an entry by the function a call enters) and skills against skills. The
answers are in task order, state no hypothesis and say of nothing that it should be tested.

Two skills seldom share most of their execution, while functions of skills recur in many tasks: so an answer about a
skill also names those of its functions that a unit or an entry elsewhere has in one form.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from typing import Any

from friday_one import transfer
from friday_one.curation import structure
from friday_one.curation.structure import Piece, Program

LISTED = 0.7
"""The least share kept for a unit to be listed when the session gives none."""
SIDE = 40
"""Lines of what one side has alone in one answer; how many more there are is said."""


def program_of(cur: Any, task: str) -> Program:
    """A task's program as the comparison reads it, parsed once a round (refused as every reading of the task is)."""
    frozen = transfer.unit_program(cur, task)  # the program the task's units are a record of (`transfer.adoption`); 1.0: the task's program
    key = (task, hash(frozen.program))
    if key not in cur.pieces:
        library = {call.split(":", 1)[1] for unit in cur.store.units(task) for call in (unit.get("interface") or {}).get("calls") or () if str(call).startswith("lib:")}
        cur.pieces[key] = Program(frozen.program, frozen.declaration, library=library)
    return cur.pieces[key]


def unit_piece(cur: Any, unit: Mapping[str, Any]) -> Piece:
    program = program_of(cur, unit["task"])
    return program.function(unit["name"]) if unit["kind"] == "function" else program.skill(str(unit.get("skill") or unit["name"]))


def entry_piece(cur: Any, entry: Mapping[str, Any]) -> Piece:
    """An entry's newest version with code: the function a call enters, or the skill. Its fact names are its source's."""
    version, draft = cur.draft(entry)
    key = ("entry", version["version"])
    if key not in cur.pieces:
        facts: frozenset[str] = frozenset()
        for task in (entry.get("source_tasks") or ())[:1]:
            try:
                facts = program_of(cur, task).facts
            except Exception:  # noqa: BLE001 - a source that cannot be read leaves the fact names unknown: they are words then
                break
        cur.pieces[key] = Program(draft.source, facts=facts, library=draft.depends_on)
    program = cur.pieces[key]
    return program.catalog(draft.catalog) if draft.catalog is not None else program.function(draft.root)


def piece_of(cur: Any, ref: str) -> tuple[str, Piece]:
    if ":" in ref:
        return ref, unit_piece(cur, cur.unit(ref))
    entry = cur.entry(ref)
    return entry["name"], entry_piece(cur, entry)


def _candidates(cur: Any, scope: str) -> list[tuple[str, Piece | None]]:
    """Every unit in task order, then every entry with code; None for one whose program is not offered or not at hand."""
    found: list[tuple[str, Piece | None]] = []
    for task in cur.store.tasks() if scope in ("units", "all") else ():
        for unit in cur.store.units(task):
            try:
                found.append((unit["ref"], unit_piece(cur, unit)))
            except Exception:  # noqa: BLE001 - said to the session as not read
                found.append((unit["ref"], None))
    for entry in cur.store.entries() if scope in ("entries", "all") else ():
        try:
            found.append((entry["name"], entry_piece(cur, entry)))
        except Exception:  # noqa: BLE001 - an entry without code has nothing to compare
            continue
    return found


def _generalised(a: Piece, b: Piece, least: float) -> structure.Generalisation | None:
    if (a.element is None) != (b.element is None):
        return None
    if a.element is not None:
        return structure.skills_generalised(a, b)["whole"]
    (one,), (other,) = a.names, b.names
    if structure.most_kept(a.program.functions[one], b.program.functions[other]) < least:
        return None
    return structure.functions_generalised(a, b)


def _functions_elsewhere(piece: Piece, candidates: list[tuple[str, Piece | None]], label: str) -> list[dict[str, Any]]:
    """The functions of a skill, long enough to count, whose skeleton a function of another task or an entry has."""
    task = label.rsplit(":", 1)[0] if ":" in label else None
    held: dict[str, list[str]] = {}
    for ref, other in candidates:
        if other is None or other.element is not None or ":" in ref and ref.rsplit(":", 1)[0] == task:
            continue
        held.setdefault(structure.skeleton_of(other.program.functions[other.names[0]]), []).append(ref)
    told = []
    for name in piece.functions():
        same = held.get(structure.skeleton_of(piece.program.functions[name])) if structure.nodes_of(piece.program, name) >= structure.SMALLEST else None
        if same:
            told.append({"function": name, "same_form": same})
    return told


def similar_code(cur: Any, ref: str | None, source: str | None, scope: str, least: float, page: Any, paged: Any, refuse: Any) -> dict[str, Any]:
    if ref:
        label, named = piece_of(cur, ref)
    else:
        label = "the pasted source"
        try:
            program = Program(str(source))
        except SyntaxError as error:
            raise refuse(f"The source does not parse: line {error.lineno}: {error.msg}.", spent=False) from None
        if not program.functions:
            raise refuse("The source defines no function; what is compared is a function or a skill.", spent=False)
        named = program.function(next(iter(program.functions)))  # the first function of the source
    matches, unread = [], []
    candidates = _candidates(cur, scope)
    for other, piece in candidates:
        if other == label:
            continue
        if piece is None:
            unread.append(other)
            continue
        found = _generalised(named, piece, least)
        if found is None or found.kept is None or found.kept < least:
            continue
        matches.append((other, found))
    shown, paging = paged(matches, page)
    rows = [{"ref": other, "kept": round(found.kept, 3), "same_form": found.residual == 0, "differs": dict(sorted(Counter(hole["kind"] for hole in found.holes()[0]).items()))} for other, found in shown]
    return {"like": label, "min_similarity": least, "order": "tasks in campaign order, then entries in the order they were made", "matches": rows, **paging,
            **({"its_functions_elsewhere": _functions_elsewhere(named, candidates, label)} if named.element is not None else {}), **({"not_read": unread} if unread else {}),
            **transfer.since_of(cur, [label, *(row["ref"] for row in rows)])}


def compare(cur: Any, a: str, b: str) -> dict[str, Any]:
    (label_a, one), (label_b, other) = piece_of(cur, a), piece_of(cur, b)
    told = structure.generalise(one, other)
    for side in ("only_a", "only_b"):
        rest = len(told[side]) - SIDE
        if rest > 0:
            told[side] = [*told[side][:SIDE], f"... and {rest} more; `show` gives the whole source"]
    return {"a": label_a, "b": label_b, **told, **transfer.since_of(cur, [label_a, label_b])}
