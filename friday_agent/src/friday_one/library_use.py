"""What a program did with the library it was written under, read by the Host from its code and its runs (Friday 1.0.1).

Two questions a later reader has: why a part of the library was adapted, and why one that seemed to fit was not taken.
Friday 0.60 asked the Actor to write the first down at every hand-over; Friday 1.0 keeps only where each function of a
program came from. This module answers both from records, without a word of the Actor and without a model:

``adapted``
    A function or a skill of the Actor's own part and the entry of the release it is alike
    (:mod:`friday_one.curation.structure`: one skeleton, or at least :data:`~friday_one.curation.likeness.LISTED` of
    both kept; :func:`adapted` for the entries whose source the Actor opened), and **where the two differ**: the part of a skill (:data:`PARTS`) and, there, whether other constants
    were written in (``constant``), other facts are read (``fact``), a function of the program is called where the entry
    calls another one of the library (``calls``), or the code itself differs (``code``, ``added``, ``removed``), with the values
    and the first statements. ``exercised``: the runs in which that part of the own
    skill ran. Whether the changed statement itself ran inside the part is on no record.
``not_taken``
    A skill of the release that the program does not register, when the Actor opened its card or its source, or when
    the planner would have admitted it: its generator, asked on facts the program's own runs observed, offered a binding for which
    every condition held (:func:`admitted`). With what the program has instead: its own skill or functions alike, functions of the entry its
    own code calls, or nothing alike. And a function whose source the Actor opened and that the program neither calls
    nor holds anything alike of.

``opened`` and ``taken`` are counts and names. A skill that is not taken, was not opened and was not read as admitted
is counted, not told (``not_listed``: ``held``, ``undecided`` where the facts leave it open, ``not_read``). Everything is a function of the records: no threshold is new, nothing
is ranked, and nothing names a task, a skill or an outcome.

Written (Host only) as the event :data:`EVENT` after each valid verdict run of a submission, from the code and that run
alone, and at the task's end into ``<store>/curation/library_use.jsonl`` (:func:`at_the_end`), a line a task. A failure
is told in the record and changes nothing else. :class:`Shown` is what a Curator session may be told of the lines
(option ``curator.library_use``).
"""

from __future__ import annotations

import ast
import dataclasses
import json
import re
import subprocess
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

from friday_one.curation import store as store_module
from friday_one.curation import structure, units
from friday_one.curation.likeness import LISTED
from friday_one.curation.structure import Generalisation, Piece, Program

INSIDE = Path(__file__).resolve().with_name("library_use_inside.py")
EVENT, FILE = "actor_library_use", "library_use.jsonl"
SHARED = "shared"
PARTS = ("candidates", "validate", "condition", "effect", "execution", "check", "observation", "goal", "")
"""The parts of a skill: what generates its candidates, what validates a plan with it, a condition (precondition), a predicted
effect, its execution, and a check of its outcome; the two functions of a declaration beside its skills; and, last, nothing the declaration reaches."""
WHOLE = {"observation", "goal"}
OPENING = {"lib_card": "card", "lib_source": "source"}
_CONSTANT, _FACT = ("number", "word", "value"), ("port",)
_COMPARED = {"condition": ("kind", "basis"), "effect": ("tolerance",)}
"""What a declaration says of a condition or an effect beside its function that the planner reads."""
MOST_STATES = 24
MOST_VALUES, MOST_TEXTS, MOST_RUNS, LONGEST, LONGEST_SAID = 4, 2, 8, 100, 300
MOST_TOLD = 5  # of each kind, in what a session is shown of one entry
MEMORY_BYTES, CPU_S, WALL_S = 2 << 30, 60, 90


# ------------------------------------------------------------------------------------------------ the two sides
@dataclasses.dataclass
class Library:
    """A release as its package holds it: the functions, the skills a declaration can register, and whose each function is."""

    program: Program
    catalog: dict[str, Mapping[str, Any]]
    owners: Mapping[str, Mapping[str, Any]]

    @classmethod
    def read(cls, package: Path | str, owners: Mapping[str, Mapping[str, Any]] | None = None) -> Library:
        from friday_agent import skill_package

        text = "\n\n".join(file.text for file in skill_package.load_package(package).files)
        catalog = {str(name): element for name, element in skill_package.shared_entries(package).items()}
        return cls(Program(text, {"skills": list(catalog.values())}, facts=_fact_words(text)), catalog, owners or {})

    def names(self) -> list[str]:
        return [*self.catalog, *self.program.functions]

    def told(self, name: str) -> dict[str, Any]:
        """An entry as a record names it. A function the package holds for an entry is told by both names."""
        owner = self.owners.get(name) or {}
        return {"name": name, "entry": owner.get("entry"), "version": owner.get("version")}


def _fact_words(text: str) -> set[str]:
    """The strings a program reads something by (``facts["x"]``, ``facts.get("x")``): what tells a fact's name from another word."""
    found = set()
    for node in ast.walk(ast.parse(text)):
        at = node.slice if isinstance(node, ast.Subscript) else node.args[0] if isinstance(node, ast.Call) and node.args and isinstance(node.func, ast.Attribute) else None
        if isinstance(at, ast.Constant) and isinstance(at.value, str):
            holder = node.value if isinstance(node, ast.Subscript) else node.func.value  # type: ignore[union-attr]
            if isinstance(holder, ast.Name) and holder.id == "facts":
                found.add(at.value)
    return found


def own_part(program_text: str, declaration: Mapping[str, Any], library: Library) -> Program:
    """The Actor's own part: its functions (the kit's are nobody's own) and the skills its declaration writes out."""
    own = {**declaration, "skills": [skill for skill in declaration.get("skills") or () if isinstance(skill, Mapping) and SHARED not in skill]}
    return Program(program_text, own, library=library.program.functions)


def _by_part(piece: Piece) -> dict[str, list[str]]:
    """The functions a skill names, by part."""
    element, told = piece.element or {}, piece.parts()
    return {"candidates": [told["roles"][role] for role in ("candidates",) if role in told["roles"]], "validate": [told["roles"][role] for role in ("validate",) if role in told["roles"]],
            "condition": told["conditions"], "effect": told["effects"], "execution": [told["roles"][role] for role in ("execute",) if role in told["roles"]], "check": told["monitors"],
            "": [str(element.get("name"))]}


def serves(program: Program, declaration: Mapping[str, Any] | None = None) -> dict[str, list[tuple[str, str]]]:
    """For each function, the skills and parts that reach it: ``[(skill, part)]``; the parts that are no skill's come last, with no skill."""
    found: dict[str, list[tuple[str, str]]] = {}
    for name in program.skills:
        for part, functions in _by_part(program.skill(name)).items():
            for reached in units._closure(functions, program.functions) if part else ():
                if (name, part) not in found.setdefault(reached, []):
                    found[reached].append((name, part))
    goal = (declaration or {}).get("goal")
    for part, root in (("observation", (declaration or {}).get("observe")), ("goal", goal.get("check") if isinstance(goal, Mapping) else goal)):
        for reached in units._closure([root], program.functions) if isinstance(root, str) and root in program.functions else ():
            found.setdefault(reached, []).append(("", part))
    return found


# ------------------------------------------------------------------------------------------------ where two pieces differ
def _cut(text: Any) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= LONGEST else text[: LONGEST - 3] + "..."


def _apart(lib: Program, theirs: str, own: Program, mine: str, told: structure.Shared) -> tuple[Generalisation, list[dict[str, str]], list[tuple[str, str]]]:
    """Two functions taken for one another: their holes, and the two functions called at one place where these are of the two sides.
    A function of the library called by one name on both sides is one function, although it is the library's own on one
    side only (one that the program redefines is of its side)."""
    pair = Generalisation(lib, own, (0, 0), [(theirs, mine, told)])
    holes, calls = pair.holes()
    return pair, [hole for hole in holes if hole["kind"] != "procedure" or hole["a"] != hole["b"]], calls


def _one_function(lib: Program, own: Program) -> Callable[[str, str], bool]:
    """Whether a function of the library and one of the program are one, the functions they call included."""
    known: dict[tuple[str, str], bool] = {}

    def one(theirs: str, mine: str) -> bool:
        if (theirs, mine) not in known:
            known[theirs, mine] = True  # met again below itself: as the rest of the two says
            told = structure.shared(lib.functions[theirs], own.functions[mine])
            _pair, holes, calls = _apart(lib, theirs, own, mine, told)
            known[theirs, mine] = not told.residual and not holes and all(one(*call) for call in calls)
        return known[theirs, mine]

    return one


def _difference(part: str, lib: Program, theirs: str, own: Program, mine: str, told: structure.Shared, compared: set[tuple[str, str]], one: Callable[[str, str], bool]) -> dict[str, Any] | None:
    """How the function ``mine`` of the program differs from ``theirs`` of the library, or None: not at all."""
    pair, holes, calls = _apart(lib, theirs, own, mine, told)
    calls = [call for call in calls if call not in compared and not one(*call)]
    kinds = Counter(hole["kind"] for hole in holes)
    if not holes and not told.residual and not calls:
        return None
    how = "code" if told.residual or set(kinds) - {*_CONSTANT, *_FACT} else "calls" if calls else "fact" if set(kinds) & set(_FACT) else "constant"
    values = [[_cut(hole["a"]), _cut(hole["b"])] for hole in holes if hole["kind"] in (*_CONSTANT, *_FACT)]
    texts = {side: [_cut(line) for line in pair.side(which) if line.strip()][:MOST_TEXTS] for side, which in (("without", "a"), ("with", "b"))}
    return {"part": part, "how": how, "function": mine, "of": theirs, "kinds": dict(sorted(kinds.items())), "values": values[:MOST_VALUES],
            **{side: lines for side, lines in texts.items() if lines}, **({"calls": [list(call) for call in calls[:MOST_VALUES]]} if calls else {})}


def _declared(part: str, element: Mapping[str, Any], function: str) -> Mapping[str, Any]:
    key, by = ("conditions", "check") if part == "condition" else ("effects", "predict")
    return next((item for item in element.get(key) or () if isinstance(item, Mapping) and item.get(by) == function), {})


def _skill_differences(entry: Piece, own: Piece, sides: Mapping[str, Generalisation], one_function: Callable[[str, str], bool]) -> list[dict[str, Any]]:
    """Every part of a skill in which it is not the entry: function by function, in the order of :data:`PARTS`."""
    whole = sides["whole"]
    of_entry, of_own = ({name: part for part, names in _by_part(piece).items() for name in names if part} for piece in (entry, own))
    reach_entry, reach_own = ({name: parts[0][1] for name, parts in serves(_alone(piece)).items()} for piece in (entry, own))
    compared = {(theirs, mine) for theirs, mine, _told in whole.pairs}
    found = []
    for theirs, mine, told in whole.pairs:
        part = of_own.get(mine) or of_entry.get(theirs) or reach_own.get(mine) or "execution"
        one = _difference(part, entry.program, theirs, own.program, mine, told, compared, one_function)
        found += [one] if one is not None else []
        if part in _COMPARED:
            then, now = _declared(part, entry.element or {}, theirs), _declared(part, own.element or {}, mine)
            changed = [[f"{key} {then.get(key)}", f"{key} {now.get(key)}"] for key in _COMPARED[part] if then and now and then.get(key) != now.get(key)]
            if changed:
                found.append({"part": part, "how": "constant", "function": mine, "of": theirs, "kinds": {"declared": len(changed)}, "values": changed})
    found += [{"part": of_own.get(name) or reach_own.get(name) or "execution", "how": "added", "function": name} for name in whole.alone_b]
    found += [{"part": of_entry.get(name) or reach_entry.get(name) or "execution", "how": "removed", "of": name} for name in whole.alone_a]
    return sorted(found, key=lambda item: PARTS.index(item["part"]))


def _alone(piece: Piece) -> Program:
    """The program of a piece with that one skill declared: what its parts reach."""
    alone = object.__new__(Program)
    alone.__dict__.update(piece.program.__dict__)
    alone.skills = {str((piece.element or {}).get("name")): dict(piece.element or {})}
    return alone


def adapted(own: Program, library: Library, declaration: Mapping[str, Any] | None = None, read: Iterable[str] = ()) -> list[dict[str, Any]]:
    """The own skills and functions that are alike an entry, each with the one it is most alike and where the two differ.

    ``read``: the entries whose source the Actor opened. For them :data:`~friday_one.curation.structure.MATCHED` of both
    kept is enough, the bar at which two helpers are taken for one another: that the Actor had the code before it is a
    reason of its own to compare the two (measured on an archive of an earlier framework: this bar finds more of the
    entries an Actor said it had adapted than the higher one, and few of those it did not name).
    What was rewritten further than that no comparison of code finds: see ``not_taken``.

    A skill first; then a function that no such skill accounts for. A function under
    :data:`~friday_one.curation.structure.SMALLEST` nodes is alike others by being short and is not told by itself, nor
    is a skill all of whose matched functions are.
    ``differs`` empty: the entry's code under the program's own name."""
    bar, one_function = {name: structure.MATCHED for name in read}, _one_function(library.program, own)
    found: list[dict[str, Any]] = []
    accounted: set[str] = set()
    for name in own.skills:
        mine, best = own.skill(name), None
        for entry in library.catalog:
            theirs = library.program.catalog(library.catalog[entry])
            if structure.most_kept_of(theirs, mine) < bar.get(entry, LISTED):
                continue
            sides = structure.skills_generalised(theirs, mine)
            kept = sides["whole"].kept or 0.0
            if not any(structure.nodes_of(own, function) >= structure.SMALLEST for _theirs, function, _told in sides["whole"].pairs):
                continue
            if kept >= bar.get(entry, LISTED) and (best is None or kept > best[0]):
                best = (kept, entry, theirs, sides)
        if best is not None:
            kept, entry, theirs, sides = best
            accounted |= {function for _theirs, function, _told in sides["whole"].pairs}
            found.append({**library.told(entry), "own": name, "kind": "skill", "kept": round(kept, 3), "differs": _skill_differences(theirs, mine, sides, one_function)})
    reached = serves(own, declaration)
    skeletons: dict[str, list[str]] = {}
    for name, node in library.program.functions.items():
        skeletons.setdefault(structure.skeleton_of(node), []).append(name)
    for name, node in own.functions.items():
        if name in accounted or structure.nodes_of(own, name) < structure.SMALLEST:
            continue
        best_one: tuple[float, str, Generalisation] | None = None
        same = skeletons.get(structure.skeleton_of(node))
        for theirs in sorted(same) if same else library.program.functions:
            if structure.nodes_of(library.program, theirs) < structure.SMALLEST or structure.most_kept(library.program.functions[theirs], node) < bar.get(theirs, LISTED):
                continue
            told = structure.functions_generalised(library.program.function(theirs), own.function(name))
            if (told.kept or 0.0) >= bar.get(theirs, LISTED) and (best_one is None or (told.kept or 0.0) > best_one[0]):
                best_one = (told.kept or 0.0, theirs, told)
        if best_one is None:
            continue
        kept, theirs, told = best_one
        served = reached.get(name) or []
        one = _difference(served[0][1] if served else "", library.program, theirs, own, name, told.pairs[0][2], set(), one_function)
        found.append({**library.told(theirs), "own": name, "kind": "function", "kept": round(kept, 3), "serves": [list(item) for item in served[:MOST_VALUES]], "differs": [] if one is None else [one]})
    return found


# ------------------------------------------------------------------------------------------------ the runs
def exercised(rows: Sequence[Mapping[str, Any]]) -> set[tuple[str, str]]:
    """The skills and parts a run's planner trace shows at work: ``{(skill, part)}``. A generator or a condition when a
    search asked it, the execution when a step of the skill began, an effect and a check when a step was judged."""
    found: set[tuple[str, str]] = set()
    for row in rows:
        kind = row.get("kind")
        if kind == "search":
            for told in row.get("passes") or ():
                for item in told.get("considered") or ():
                    found.add((str(item.get("skill")), "candidates"))
                    if item.get("conditions"):
                        found.add((str(item.get("skill")), "condition"))
            if (row.get("chosen") or {}).get("steps"):
                found |= {(str(step.get("skill")), "validate") for step in row["chosen"]["steps"]}
        elif kind == "step_start":
            found.add((str(row.get("skill")), "execution"))
        elif kind == "step":
            found |= {(str(row.get("skill")), part) for part in ("execution", "check", *(("effect",) if row.get("effects") else ()))}
    return found


def _with_runs(records: list[dict[str, Any]], runs: Mapping[str, set[tuple[str, str]]]) -> list[dict[str, Any]]:
    """Each record with the runs in which a part that differs ran (of the whole own skill where nothing differs)."""
    for record in records:
        skills = [record["own"]] if record["kind"] == "skill" else list(dict.fromkeys(skill for skill, _part in record["serves"]))
        parts = {item["part"] for item in record["differs"] if item["how"] != "removed"} or ({part for _skill, part in record["serves"]} if record["kind"] == "function" else set(PARTS))
        held = [name for name, shown in runs.items() if shown and (parts & WHOLE or any((skill, part) in shown for skill in skills for part in parts))]
        record["exercised"] = {"runs": held[:MOST_RUNS], "count": len(held), "of": len(runs)}
    return records


# ------------------------------------------------------------------------------------------------ what was not taken
def opened(calls: Iterable[Mapping[str, Any]], names: Iterable[str]) -> dict[str, dict[str, int]]:
    """How often each entry's card and source were opened: from the record of the Actor's tool calls (``tools.jsonl``)."""
    offered, found = set(names), {}
    for row in calls:
        what = OPENING.get(str(row.get("tool")))
        arguments = row.get("arguments")
        if what is None or row.get("op") != "call" or row.get("outcome") != "ok" or not isinstance(arguments, Mapping):
            continue
        for name in dict.fromkeys(str(item) for item in (arguments.get("names") or [arguments.get("name")])):
            if name in offered:
                told = found.setdefault(name, {"card": 0, "source": 0})
                told[what] += 1
    return found


def _ask(request: Mapping[str, Any], sandbox: Any) -> list[dict[str, Any]]:
    from friday_one.plan_replay import ReplayFailed

    if sandbox is None:
        from friday_agent.sandbox import verified_sandbox

        sandbox = verified_sandbox()
    code = "import sys; sys.path.insert(0, '/site')\n" + INSIDE.read_text(encoding="utf-8")
    try:
        done = subprocess.run(sandbox.argv(code), input=json.dumps(request), capture_output=True, text=True, timeout=WALL_S, check=False, env={}, cwd="/")  # noqa: S603
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ReplayFailed(f"the reading did not end: {type(error).__name__}") from None
    try:
        return json.loads(done.stdout)["answers"]
    except (ValueError, KeyError, TypeError):
        raise ReplayFailed(f"the reading gave no answer (exit {done.returncode}): {done.stderr[-300:]}") from None


def admitted(program: str, declaration: Mapping[str, Any], package: Path, names: Sequence[str], runs: Mapping[str, Sequence[Mapping[str, Any]]], *, tools: Sequence[str], sandbox: Any = None) -> dict[str, dict[str, Any]]:
    """What the planner would have said of each skill ``names`` of the package on the facts the program's own runs
    observed: ``{name: {states, offered, admitted, undecided, undecided_by, held_by, absent}}``, counts of observations.

    ``admitted``: a binding was offered and every condition held for it. ``undecided``: no required condition failed for
    some binding, but one is unknown, or a function asked for a tool, which no record answers (``undecided_by``: which).
    ``held_by``: at the others, the required condition that failed (``no binding``: the generator offered none,
    ``raised``: it raised). ``absent``: facts a function asked for that no observation of these runs holds.
    One start of the sandbox answers for all skills; no episode, no model. A skill with a schema is not asked: which fact
    each port would stand for is the reader's own choice."""
    from friday_agent import skill_instance, skill_package
    from friday_agent import skill_model as skill_models
    from friday_agent.isolation.planner import Bounds, SearchPolicy

    from friday_one import plan_replay

    offered = skill_package.shared_entries(package)
    asked = [name for name in names if not (offered.get(name) or {}).get(skill_instance.SCHEMA)]
    states, settings = [], None
    for run, rows in runs.items():
        settings = settings or next((row for row in rows if row.get("kind") == "start"), None)
        states += plan_replay.states_of(run, rows)
    states = sorted(states, key=lambda state: len(state.history))[:MOST_STATES]  # the first observation of every run, then the second
    if not asked or not states or settings is None:
        return {}
    model = skill_package.expand_declaration(json.dumps({**declaration, "skills": [{SHARED: name} for name in asked]}), package)[0]
    source = skill_models.compose(skill_package.assemble(package, program), model, ordering=str(settings["ordering"]), bounds=Bounds.from_mapping(settings["bounds"]),
                                  policy=SearchPolicy.from_mapping(settings.get("search_policy")))
    answers = _ask({"source": source, "tools": list(tools), "memory_bytes": MEMORY_BYTES, "cpu_seconds": CPU_S,
                    "states": [{"name": state.name, "facts": dict(state.facts), "history": [dict(item) for item in state.history]} for state in states]}, sandbox)
    failed = next((told["error"] for told in answers if told["error"]), None)
    if failed is not None:
        raise plan_replay.ReplayFailed(f"the program does not load with the library's skills alone: {failed}")
    ever = {fact for state in states for fact in state.facts}
    found = {}
    for name in asked:
        counts, held_by, open_by, absent = Counter({"states": len(answers), "offered": 0, "admitted": 0, "undecided": 0}), Counter(), Counter(), set()
        for told in answers:
            one = told["skills"][name]
            absent |= set(one["absent"]) - ever
            counts["offered"] += bool(one["bindings"])
            passed = [item for item in one["bindings"] if item["excluded_by"] is None]
            if any(not item["unknown"] for item in passed) and not one["asked_a_tool"]:
                counts["admitted"] += 1
            elif passed or one["asked_a_tool"]:
                counts["undecided"] += 1
                open_by.update({"a tool's answer"} if one["asked_a_tool"] else {part for item in passed for part in item["unknown"]})
            elif one["bindings"]:
                held_by[Counter(str(item["excluded_by"]) for item in one["bindings"]).most_common(1)[0][0]] += 1
            else:
                held_by["raised" if one["error"] else "no binding"] += 1
        found[name] = {**counts, "undecided_by": dict(open_by.most_common()), "held_by": dict(held_by.most_common()), "absent": sorted(absent)}
    return found


def _calls(program: Program) -> dict[str, set[str]]:
    return {name: {node.func.id for node in ast.walk(function) if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)} for name, function in program.functions.items()}


def _instead(entry: str, own: Program, library: Library, alike: Sequence[Mapping[str, Any]]) -> dict[str, Any] | None:
    """What the program has in the place of an entry it did not take; None: nothing alike."""
    held = set(library.program.catalog(library.catalog[entry]).functions())
    skill = next((item for item in alike if item["kind"] == "skill" and item["name"] == entry), None)
    if skill is not None:
        return {"skill": skill["own"], "kept": skill["kept"]}
    functions = [item["own"] for item in alike if item["kind"] == "function" and item["name"] in held]
    called = sorted({callee for callees in _calls(own).values() for callee in callees if callee in held and callee not in own.functions})
    if not functions and not called:
        return None
    return {**({"functions": functions[:MOST_VALUES]} if functions else {}), **({"calls": called[:MOST_VALUES]} if called else {})}


def of_program(program_text: str, declaration: Mapping[str, Any], package: Path | None, *, owners: Mapping[str, Mapping[str, Any]] | None = None,
               runs: Mapping[str, Sequence[Mapping[str, Any]]] | None = None, calls: Iterable[Mapping[str, Any]] = (), tools: Sequence[str] | None = None, sandbox: Any = None) -> dict[str, Any]:
    """The record of one program (see the module's text). ``package``: the release it was written under; ``runs``: rows
    of the planner's trace of its own runs, by run; ``calls``: the Actor's tool calls. ``tools``: the public tools of a program; None:
    the skills not taken are not read on the runs' facts, and only those whose card was opened are told."""
    runs = dict(runs or {})
    if package is None:
        return {"offered": {"functions": 0, "skills": 0}, "taken": [], "adapted": [], "not_taken": [], "not_listed": {}}
    library = Library.read(package, owners)
    if not library.program.functions:
        return {"offered": {"functions": 0, "skills": 0}, "taken": [], "adapted": [], "not_taken": [], "not_listed": {}}
    own = own_part(program_text, declaration, library)
    registered = {str(skill[SHARED]) for skill in declaration.get("skills") or () if isinstance(skill, Mapping) and SHARED in skill}
    called = {callee for callees in _calls(own).values() for callee in callees} & set(library.program.functions) - set(own.functions)
    looked = opened(calls, library.names())
    alike = _with_runs(adapted(own, library, declaration, [name for name, told in looked.items() if told["source"]]), {name: exercised(rows) for name, rows in runs.items()})
    rest = [name for name in library.catalog if name not in registered]
    record: dict[str, Any] = {"offered": {"functions": len(library.program.functions), "skills": len(library.catalog)}, "taken": sorted(registered | called), "adapted": alike}
    readings: dict[str, dict[str, Any]] = {}
    if tools is not None and rest:
        try:
            readings = admitted(program_text, declaration, package, rest, runs, tools=tools, sandbox=sandbox)
        except Exception as error:  # noqa: BLE001 - one reading of three: the others stand, and why this one is missing is said
            record["not_read"] = f"{type(error).__name__}: {error}"[:300]
    record["not_taken"] = [{**library.told(name), "kind": "skill", "opened": looked.get(name) or {"card": 0, "source": 0}, "on_its_facts": readings.get(name), "instead": _instead(name, own, library, alike)}
                           for name in rest if name in looked or (readings.get(name) or {}).get("admitted")]
    # A function whose source was opened and that the program neither calls nor holds something alike of: the one trace a rewriting beyond recognition leaves.
    record["not_taken"] += [{**library.told(name), "kind": "function", "opened": told, "instead": None} for name, told in looked.items()
                            if told["source"] and name not in library.catalog and name not in called and not any(item["name"] == name for item in alike)]
    told = {item["name"] for item in record["not_taken"]}
    record["not_listed"] = dict(sorted(Counter("not_read" if name not in readings else "undecided" if readings[name]["undecided"] else "held" for name in rest if name not in told).items()))
    record["opened"] = {what: sum(told[what] for told in looked.values()) for what in OPENING.values()} | {"entries": len(looked)}
    return record


# ------------------------------------------------------------------------------------------------ where it is written
def _read_calls(path: Path) -> list[dict[str, Any]]:
    """The lines of a role's call record that open an entry; a last line still being written, or cut, is none."""
    return [json.loads(line) for line in store_module._whole_lines(path) if '"lib_' in line]


def said(session: Path | str, names: Iterable[str]) -> list[dict[str, Any]]:
    """What the Actor chose to write beside its skills (option ``actor.library_because``), from its own file as it wrote it: ``[{skill, because, names}]``, ``names``
    being the entries of the release the sentence names. A sentence is what the Actor says, never evidence."""
    path = Path(session) / "actor_in" / "skill_model.json"
    try:
        skills = json.loads(path.read_text(encoding="utf-8")).get("skills") or ()
    except (OSError, ValueError, AttributeError):
        return []
    known = set(names)
    return [{"skill": skill.get("name") or skill.get(SHARED), "because": skill["because"][:LONGEST_SAID], "names": sorted(known & set(re.findall(r"\w+", f"{skill['because']} {skill.get(SHARED) or ''}")))}
            for skill in skills if isinstance(skill, Mapping) and isinstance(skill.get("because"), str) and skill["because"].strip()]


def _of_bundle(bundles: Any, bundle: Mapping[str, Any], **more: Any) -> dict[str, Any]:
    label, package = bundles.package_of(bundle)
    program, declaration = bundles._text(bundle, "program.py"), bundles._text(bundle, "skill_model.json")
    if program is None or not declaration:
        return {"not_written": "the submission has no program or no declaration"}
    told = of_program(program, json.loads(declaration), package, owners=bundles._owners(label), **more)
    words = said(bundle["session_dir"], [] if package is None else Library.read(package).names())
    return {"package": label, **told, **({"said": words} if words else {})}


def at_submission(campaign: Any, submission: Mapping[str, Any], calls: Path, run: str, rows: Callable[[], Sequence[Mapping[str, Any]]]) -> dict[str, Any]:
    """The fields of :data:`EVENT` for a submission whose verdict run is ``run``: the code and that run, no reading on facts."""
    try:
        from friday_one.curation.ports import Bundles

        told = _of_bundle(Bundles.of(campaign), submission, runs={run: rows()}, calls=_read_calls(calls))
    except Exception as error:  # noqa: BLE001 - a record beside the verdict: what goes wrong here is said in it and keeps nothing from anyone
        told = {"not_written": f"{type(error).__name__}: {error}"[:300]}
    return {"label": submission.get("label"), "run": run, **told}


def path_of(store: Any) -> Path:
    return Path(store.dir) / "curation" / FILE


def read(store: Any) -> list[dict[str, Any]]:
    path = path_of(store)
    return [json.loads(line) for line in path.read_text(encoding="utf-8").split("\n") if line.strip()] if path.is_file() else []  # a line ends at a newline alone


def at_the_end(store: Any, bundles: Any, task: str, bundle: Mapping[str, Any] | None, *, accepted: bool, calls: Path, runs: Sequence[str], rows: Callable[[str], Sequence[Mapping[str, Any]]],
               tools: Sequence[str], sandbox: Any = None) -> dict[str, Any]:
    """The line of ``task`` (its place is that of an earlier line of the task), and its counts. ``bundle``: its final
    program, or the last submitted one where none was accepted. ``runs``: the runs whose facts may be read here, never one a gate holds back."""
    try:
        if bundle is None:
            return {"not_written": "the task froze no program"}
        told = _of_bundle(bundles, bundle, runs={name: rows(name) for name in runs}, calls=_read_calls(calls), tools=tools, sandbox=sandbox)
        line = {"round": task, "task": task, "program": bundle.get("bundle_hash"), "accepted": accepted, **told}
        text = "".join(json.dumps(item, sort_keys=True, ensure_ascii=False) + "\n" for item in [*(item for item in read(store) if item.get("task") != task), line])
        path = path_of(store)
        path.parent.mkdir(parents=True, exist_ok=True)
        aside = path.with_suffix(".writing")
        aside.write_text(text, encoding="utf-8")
        aside.replace(path)
        return counts(line)
    except Exception as error:  # noqa: BLE001 - as above: a measurement, and nothing waits for it
        return {"not_written": f"{type(error).__name__}: {error}"[:300]}


def counts(record: Mapping[str, Any]) -> dict[str, Any]:
    """A record in numbers, for a step's outputs and the report."""
    if "not_written" in record:
        return {"not_written": record["not_written"]}
    alike, left = record.get("adapted") or [], record.get("not_taken") or []
    return {"offered": dict(record.get("offered") or {}), "taken": len(record.get("taken") or ()), "opened": dict(record.get("opened") or {}),
            "adapted": sum(bool(item["differs"]) for item in alike), "same_code": sum(not item["differs"] for item in alike),
            "differs_in": dict(sorted(Counter(f"{one['part'] or 'unreached'}: {one['how']}" for item in alike for one in item["differs"]).items())),
            "not_taken": len(left), "admitted_and_not_taken": sum(bool((item.get("on_its_facts") or {}).get("admitted")) for item in left),
            "nothing_alike_instead": sum(item["instead"] is None for item in left), "not_listed": dict(record.get("not_listed") or {}), **({"not_read": record["not_read"]} if "not_read" in record else {})}


# ------------------------------------------------------------------------------------------------ what a Curator session may be told
MEANS = ("What tasks' programs did with this entry, the latest first, read by the Host from their code and their runs: `alike`, a program's own code like it, with the parts that differ "
         "(the entry's value first, then the program's) and the runs in which such a part ran; `not_taken`, how its conditions read on the facts the program's runs observed.")


class Shown:
    """What a session of the Curator is told of the lines (option ``curator.library_use: shown``): by entry, beside
    ``show``, and by unit, as a column of a listed family. Runs a session may not be named are left out of the
    lists and stay in the counts of no list: a count is given only of the runs told."""

    def __init__(self, store: Any, hidden: Callable[[], set[str]]) -> None:
        self.store, self.hidden = store, hidden

    def _alike(self, item: Mapping[str, Any]) -> dict[str, Any]:
        hidden = self.hidden()
        return {"kept": item["kept"], "differs": [{key: one[key] for key in ("part", "how", "values", "without", "with") if one.get(key)} for one in item["differs"]],
                "ran_in": [run for run in item["exercised"]["runs"] if run not in hidden]}

    def entry(self, name: str) -> dict[str, Any] | None:
        """What programs did with an entry, the latest task first and at most :data:`MOST_TOLD` of each kind (``more``: how many
        others there are); None when there is nothing to tell. Code that differs in nothing is told by its unit alone."""
        lines = [line for line in read(self.store) if "not_written" not in line]
        of_it = [(f"{line['task']}:{item['own']}", item) for line in reversed(lines) for item in line["adapted"] if item["name"] == name]
        differ, same = [(unit, item) for unit, item in of_it if item["differs"]], [unit for unit, item in of_it if not item["differs"]]
        alike = [{"unit": unit, **self._alike(item)} for unit, item in differ[:MOST_TOLD]]
        left = [{"task": line["task"], "opened": sum(item["opened"].values()), **({"on_its_facts": {key: item["on_its_facts"][key] for key in ("states", "admitted", "undecided", "held_by", "absent")}}
                 if item.get("on_its_facts") else {}), "instead": item["instead"] or "nothing alike"} for line in reversed(lines) for item in line["not_taken"] if item["name"] == name]
        words = [{"task": line["task"], "skill": item["skill"], "because": item["because"]} for line in reversed(lines) for item in line.get("said") or () if name in item["names"]]
        more = {key: count - MOST_TOLD for key, count in (("alike", len(differ)), ("not_taken", len(left)), ("the_actor_said", len(words)), ("same_code_in", len(same))) if count > MOST_TOLD}
        told = {"alike": alike, "same_code_in": same[:MOST_TOLD], "not_taken": left[:MOST_TOLD], "the_actor_said": words[:MOST_TOLD]}
        return {"means": MEANS, **{key: value for key, value in told.items() if value}, **({"more": more} if more else {})} if any(told.values()) else None

    def refs(self, refs: Iterable[str]) -> list[dict[str, Any]]:
        """The column of a listed item: for those of its units that are alike an entry of the release they were written under, the entry and the parts that differ."""
        wanted = {str(ref) for ref in refs}
        return [{"unit": f"{line['task']}:{item['own']}", "entry": item["name"], **self._alike(item)} for line in read(self.store) if "not_written" not in line
                for item in line["adapted"] if f"{line['task']}:{item['own']}" in wanted]
