"""What there was to look at in a round, and where each candidate stopped (Friday 1.0.1; Host-only, always written).

A library that holds little can mean that there was little to share, that nobody looked, that what was looked at was
refused, or that it was never tested. This module keeps these apart from records alone. **No role is shown any of it**:
the files are the Host's, no tool answers from them, and the campaign's course does not depend on them (a failure here
is recorded and changes nothing, :func:`write_round`).

**The table** (``curation/families.json``, :mod:`.structure`): each task's functions with the digest of their skeleton,
its own skills with what they read, predict and call, and the *form* of each fact its runs observed (:func:`forms_of`).

**The candidates of a round** (``curation/candidates.jsonl``: one ``round`` line, then a line each), written when the
round starts, before a session opens. For a round after task ``t``:

- ``family``: the functions of one skeleton (two tasks at least) that a function of ``t`` joined and no entry holds.
  ``kept_local_before``: those of them an earlier round decided to leave as they are, on fewer tasks than there are now.
  One line a family: in the archives a task joins few families, and those hold several functions each;
- ``contract``: an own skill of ``t`` and one of an earlier task of which one could read the other's facts by their
  forms (each fact goes to one that can stand for it, no two to one, predicted facts to predicted facts) and which
  share the skeleton of a condition or a library function they call. ``score``: the mean of the Jaccard indices of their conditions'
  skeletons, the forms of the facts they predict and the library functions they call (an index with nothing on either
  side is left out). *A weak order*: it told the pairs a Curator chose to compare from the others only weakly (measured
  on archived campaigns), and what transfers is on record nowhere yet. It is measured, and left out of the decline
  ratio;
- ``open``: what was stated earlier and has something new on record: ``needs_met`` (a hypothesis whose needs this round's records meet), ``entered`` (a
  provisional entry the program of ``t`` entered), ``second_task`` (one for which ``t`` is the first other task it could
  be shown in), or the kind of an entry's event of this round. Each is new in its round: what stays as it was is not
  listed again.

Each has its ``class`` (``atom``: a check or a prediction, a function of facts alone; ``component``; ``skill``), its
``support`` n (tasks), ``episodes`` e (what verifying it would cost at least from here), ``investigated`` m (the items of
its class investigated so far) and the ``order`` value ``n / (1 + e) * (1 + 1 / sqrt(1 + m))`` that an order by demand and
cost would give it. The Host orders nothing by it.

**Where each candidate stopped** (:func:`classes`): :data:`CLASSES`. **What is monitored** (:func:`monitored`): the share of
recent rounds in which something was listed and nothing investigated, and what became of the listed by class.
"""

from __future__ import annotations

import json
import math
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

from friday_agent import skill_instance as instance

from . import carried, states, structure
from . import store as st

FILE = "candidates.jsonl"
CLASSES = ("never_identified", "identified_not_investigated", "investigated_rejected", "left_unverified_for_budget", "insufficiently_supported", "verified")
"""``never_identified``: a unit of a family of two tasks, or of a listed pair, that no disposition, hypothesis or entry
took up. ``identified_not_investigated``: kept local on judgement; a hypothesis stated and never tested, or withdrawn
without a record; an entry never gated. ``investigated_rejected``: kept local on a ground the records show, a hypothesis
withdrawn on records, a version its gate refused, an entry withdrawn. ``left_unverified_for_budget``: its last gate was
refused or stopped because the round's episodes ran out. ``insufficiently_supported``: tested or waiting, and the record
lacks what verifying needs. ``verified``: on the records of its own version. Beside them, counted apart:
``no_counterpart`` (a unit nobody took up and nothing on record resembles), ``verified_inherited`` (verified only
through the version it follows) and ``carried_untested`` (an entry the campaign began with, of which it tested nothing);
and, only where there is one, ``claim`` (:data:`friday_one.curation.store.ON_CLAIMS`): a hypothesis on a condition or an effect,
which is no component, no skill and nothing a test of the campaign could have taken up."""
APART = ("no_counterpart", "verified_inherited", "carried_untested")
KINDS = ("atom", "component", "skill")
WINDOW = 5
ATOM_PARTS = ("conditions", "effects", "checks")
ATOM_KINDS = ("check", "condition", "effect_prediction")


# ------------------------------------------------------------------------------------------------ forms of facts
_ITEM = {"b": False, "i": 0, "u": 0, "f": 0.0}  # an item of an array, by the kind of its type


def _written_for(value: Any) -> Any:
    """A value of a record as the plain value it was written for, as far as its form goes: where the writer put a
    reference in the place of an array (``$array``, its numbers beside it or in a file; ``$array_of``, its digest only:
    :mod:`friday_agent.rows`), nested lists of the array's shape and kind, which is what the planner makes of an array.
    ``LookupError`` where a reference gives no type or shape: what the array looked like is not on record."""
    if isinstance(value, list):
        return [_written_for(item) for item in value]
    if not isinstance(value, Mapping):
        return value
    if set(value) == {"$array"} or "$array_of" in value:
        told = value["$array"] if "$array" in value else {**value, "dtype": value["$array_of"]}
        if not isinstance(told, Mapping) or str(told.get("dtype"))[1:2] not in _ITEM or not isinstance(told.get("shape"), list):
            raise LookupError("an array by its name only")
        one: Any = _ITEM[str(told["dtype"])[1:2]]
        for length in reversed(told["shape"]):
            one = [one] * int(length)
        return one
    return {name: _written_for(item) for name, item in value.items()}


def forms_of(rows: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """The form of each fact over the observations among a planner's rows (:func:`friday_agent.skill_instance.form_of`,
    the one meaning of a form there is; a fact never known has none). A value the record keeps as a reference to an array
    has the array's form, never that of a mapping; an observation whose reference does not say what the array looked
    like tells nothing of its fact."""
    found: dict[str, Any] = {}
    for row in rows:
        for name, told in ((row.get("facts") or {}) if row.get("kind") == "observation" else {}).items():
            value = told.get("value") if isinstance(told, Mapping) and "value" in told else told
            if value is not None:
                try:
                    form = instance.form_of(_written_for(value))
                except LookupError:
                    continue
                found[str(name)] = instance.join(found.get(str(name)), form)
    return dict(sorted(found.items()))


def _observations(directories: Iterable[Path | str]) -> Iterable[Mapping[str, Any]]:
    from . import ledger

    for directory in directories:
        path = Path(directory) / "record.jsonl"
        if path.is_file():
            with open(path, encoding="utf-8") as stream:  # a line at a time: a record can be long, and few of its lines are the planner's
                for line in stream:
                    if ledger.PLANNER_EVENT in line and '"observation"' in line:
                        row = json.loads(line)
                        if row.get("event") == ledger.PLANNER_EVENT and isinstance(row.get("planner"), Mapping):
                            yield row["planner"]


def forms_of_runs(directories: Iterable[Path | str]) -> dict[str, Any]:
    """The forms of the facts the runs observed, read from their public records."""
    return forms_of(_observations(directories))


# ------------------------------------------------------------------------------------------------ the table of a round
def skill_rows(units: Sequence[Mapping[str, Any]], program: structure.Program) -> list[dict[str, Any]]:
    """The own skills of a task: what each reads and predicts, the skeletons of its conditions, the library functions it calls."""
    told = []
    for unit in units:
        if unit["kind"] != "skill" or str(unit.get("skill") or unit["name"]) not in program.skills:
            continue
        element, interface = program.skills[str(unit.get("skill") or unit["name"])], unit.get("interface") or {}
        checks = [item.get("check") for item in element.get("conditions") or () if isinstance(item, Mapping)]
        told.append({"ref": unit["ref"], "reads": sorted(interface.get("facts_read") or ()), "predicts": sorted(interface.get("facts_written") or ()),
                     "conditions": sorted({structure.digest(structure.skeleton_of(program.functions[name])) if name in program.functions else str(name) for name in checks if isinstance(name, str)}),
                     "library": sorted(call.split(":", 1)[1] for call in interface.get("calls") or () if str(call).startswith("lib:"))})
    return told


def renewed(store: st.Store, programs: Callable[[str], structure.Program], bundles: Mapping[str, str | None], facts: Mapping[str, Mapping[str, Any]] | None = None) -> dict[str, Any]:
    """The table over the tasks with a program (``bundles``, by task), renewed for those whose program is new."""
    before = structure.read_table(store)
    tasks = [task for task in store.tasks() if task in bundles]
    table = structure.renew(before, tasks, programs, bundles)
    for task, told in table.items():
        known = before.get(task) or {}
        same = known.get("program") == told["program"] and "skills" in known
        told["skills"] = known["skills"] if same else skill_rows(store.units(task), programs(task))
        told["facts"] = {**(known.get("facts") or {} if same else {}), **((facts or {}).get(task) or {})}
    return table


# ------------------------------------------------------------------------------------------------ contracts of skills
def _fits(a: Mapping[str, Any], forms_a: Mapping[str, Any], b: Mapping[str, Any], forms_b: Mapping[str, Any]) -> bool:
    """Whether the facts ``a`` reads and predicts can go one to one to facts of ``b`` that can stand for them
    (:func:`friday_agent.skill_instance.agreement`), predicted ones to predicted ones. A fact never observed fits nowhere."""
    names, others = sorted({*a["reads"], *a["predicts"]}), sorted({*b["reads"], *b["predicts"]})
    if not names or any(name not in forms_a for name in names):
        return False
    ways = {name: [other for other in others if other in forms_b and (name not in a["predicts"] or other in b["predicts"]) and instance.agreement(forms_a[name], forms_b[other])] for name in names}
    given: dict[str, str] = {}  # a fact of `b` and the fact of `a` it stands for

    def place(name: str, tried: set[str]) -> bool:
        for other in ways[name]:
            if other not in tried:
                tried.add(other)
                if other not in given or place(given[other], tried):
                    given[other] = name
                    return True
        return False

    return all(place(name, set()) for name in names)


def _text(form: Any) -> str:
    return json.dumps(form, sort_keys=True)


def _jaccard(a: Iterable[str], b: Iterable[str]) -> float | None:
    one, other = Counter(a), Counter(b)
    return (one & other).total() / (one | other).total() if one or other else None


def contract(a: Mapping[str, Any], forms_a: Mapping[str, Any], b: Mapping[str, Any], forms_b: Mapping[str, Any]) -> dict[str, Any] | None:
    """The contract similarity of two skills (rows of the table); None where neither can stand in the other's facts, or nothing they rest on is common."""
    if not (set(a["conditions"]) & set(b["conditions"]) or set(a["library"]) & set(b["library"])):
        return None
    ways = [way for way, fits in (("a_in_b", _fits(a, forms_a, b, forms_b)), ("b_in_a", _fits(b, forms_b, a, forms_a))) if fits]
    if not ways:
        return None
    parts = {"conditions": _jaccard(a["conditions"], b["conditions"]),
             "predicts": _jaccard((_text(forms_a[name]) for name in a["predicts"] if name in forms_a), (_text(forms_b[name]) for name in b["predicts"] if name in forms_b)),
             "library": _jaccard(a["library"], b["library"])}
    held = [value for value in parts.values() if value is not None]
    return {"score": round(sum(held) / len(held), 3), "parts": {key: None if value is None else round(value, 3) for key, value in parts.items()}, "ways": ways}


# ------------------------------------------------------------------------------------------------ what was investigated
def _gated(store: st.Store) -> dict[str, list[dict[str, Any]]]:
    """The experiments that tested an entry, by entry (one refused before it ran is none)."""
    from . import metrics

    found: dict[str, list[dict[str, Any]]] = {}
    for told in store.experiments():
        if told["kind"] in ("gate", "adoption", "try") and not metrics.ran_nothing(told):
            found.setdefault(told["entry"], []).append(told)
    return found


def class_of_entry(entry: Mapping[str, Any]) -> str:
    return "skill" if entry["kind"] == "skill" else "atom" if entry["kind"] in ATOM_KINDS else "component"


def _sources(entry: Mapping[str, Any]) -> set[str]:
    """The tasks an entry comes from; for one the Host entered with another (a helper), the round it was made in."""
    return set(entry.get("source_tasks") or ()) or {str(entry.get("created_in"))}


def atoms(store: st.Store) -> set[str]:
    """The units that are a function of facts alone: named by a skill's conditions, effects or checks, and calling no tool."""
    found = set()
    for task in store.tasks():
        units = {unit["ref"]: unit for unit in store.units(task)}
        for unit in units.values():
            for part in ATOM_PARTS if unit["kind"] == "skill" else ():
                found |= {ref for ref in (f"{task}:{name}" for name in (unit.get("parts") or {}).get(part) or ()) if ref in units and not (units[ref].get("interface") or {}).get("tools_called")}
    return found


def class_of_unit(unit: Mapping[str, Any], atoms_: set[str]) -> str:
    return "skill" if unit["kind"] == "skill" else "atom" if unit["ref"] in atoms_ else "component"


def _resolver(store: st.Store) -> Callable[[Mapping[str, Any], Iterable[Any]], bool]:
    """Whether one of the records cited for a unit is one the store knows: a run that executed the unit, an experiment, an
    entry, a hypothesis or another unit."""
    known = {str(item["id"]) for reader in (store.experiments, store.entries, store.hypotheses) for item in reader()} | {unit["ref"] for task in store.tasks() for unit in store.units(task)}

    def resolves(unit: Mapping[str, Any], records: Iterable[Any]) -> bool:
        return any(str(record).split("|")[0] in unit.get("executed_in", ()) or str(record) in known and record != unit["ref"] for record in records)

    return resolves


def investigations(store: st.Store) -> list[dict[str, Any]]:
    """What was investigated, one line an item, in the round it was first: an entry a test ran for, a unit kept local on a
    ground its records show, a hypothesis withdrawn on records."""
    known, resolves = atoms(store), _resolver(store)
    found = [{"item": eid, "class": class_of_entry(store.entry(eid)), "round": tests[0].get("registered_in"),
              "refs": [ref for ref in (version.get("from", {}).get("lifted_from") for version in store.entry(eid)["versions"] if isinstance(version.get("from"), Mapping)) if ref]}
             for eid, tests in _gated(store).items()]
    for task in store.tasks():
        for unit in store.units(task):
            told = unit.get("disposition") or {}
            if told.get("what") == "keep_local" and told.get("ground") == "shown" and resolves(unit, told.get("records") or ()):
                found.append({"item": unit["ref"], "class": class_of_unit(unit, known), "round": told.get("round"), "refs": [unit["ref"]]})
    for told in store.hypotheses():
        last = (told.get("history") or [{}])[-1]
        if told["status"] == "withdrawn" and last.get("records") and told["kind"] != st.ON_CLAIMS:  # a claim is neither a component nor a skill
            found.append({"item": told["id"], "class": "skill" if told["kind"] == "skill" else "component", "round": last.get("round"), "refs": list(told["anchors"])})
    return found


def order_value(support: int, episodes: int | None, investigated: int) -> float | None:
    return None if episodes is None else round(support / (1 + episodes) * (1 + 1 / math.sqrt(1 + investigated)), 4)


# ------------------------------------------------------------------------------------------------ the candidates of a round
def held_by_entries(store: st.Store, code: Any) -> dict[str, list[str]]:
    """The skeletons of the functions of every entry's newest version with code (entries withdrawn left out), with the entries' names."""
    found: dict[str, list[str]] = {}
    for entry in store.entries():
        if entry.get("withdrawn"):
            continue
        version = next((item["version"] for item in reversed(entry["versions"]) if item["status"] in ("draft", "published") and code.has_draft(item["version"])), None)
        if version is not None:
            for function in structure.Program(code.draft(version).source).functions.values():
                found.setdefault(structure.digest(structure.skeleton_of(function)), []).append(entry["name"])
    return found


def of_round(store: st.Store, table: Mapping[str, Any], task: str, *, held: Mapping[str, Sequence[str]], derived: Sequence[states.Derived], gate: Any = None,
             accepted: Sequence[str] | None = None) -> list[dict[str, Any]]:
    """The candidates of the round after ``task``, families first, then contracts, then open items, each in the order of the records."""
    from . import metrics

    tasks = [name for name in store.tasks() if name in table]
    known = atoms(store)
    investigated = Counter(item["class"] for item in investigations(store))
    units = {unit["ref"]: unit for name in store.tasks() for unit in store.units(name)}
    offered = set(store.tasks() if accepted is None else accepted)
    costs: dict[str, int] = {}

    def episodes_in(names: Iterable[str]) -> int | None:
        """The least that verifying something in two of these tasks costs, before anything of it is stated."""
        if gate is None:
            return None
        for name in names:
            if name in offered and name not in costs:
                costs[name] = int(metrics.task_cost(store, gate, name)["at_least"])
        two = sorted(costs[name] for name in names if name in costs)[:2]
        return sum(two) if len(two) == 2 else None

    def episodes_of(item: str) -> int | None:
        told = None if gate is None else metrics.verification_cost(store, gate, item, tasks=sorted(offered)).get("episodes_at_least")
        return None if told is None else int(told)

    def line(kind: str, item: str, what: str, support: int, episodes: int | None, **more: Any) -> dict[str, Any]:
        return {"round": task, "kind": kind, "item": item, "class": what, "support": support, "episodes": episodes, "investigated": investigated[what],
                "order": order_value(support, episodes, investigated[what]), **more}

    found = []
    joined = [family for family in structure.families(table, tasks) if task in family["tasks"]] if task in table else []
    for family in joined:
        if family["skeleton"] in held:
            continue
        refs = [*family["members"], *family["also"]]
        what = "atom" if any(ref in known for ref in refs) else "component"
        decided = {ref: (units.get(ref) or {}).get("disposition") or {} for ref in refs}
        before = [ref for ref, told in decided.items() if told.get("what") == "keep_local" and told.get("round") != task]
        found.append(line("family", family["skeleton"], what, family["support"], episodes_in(family["tasks"]), refs=refs, kept_local_before=before,
                          **{key: family[key] for key in ("holes", "arity", "own_calls", "nodes", "saves")}))
    for mine in (table.get(task) or {}).get("skills") or ():
        for earlier in tasks[:tasks.index(task)]:
            for other in table[earlier]["skills"]:
                told = contract(mine, table[task]["facts"], other, table[earlier]["facts"])
                if told is not None:
                    found.append(line("contract", f"{other['ref']} ~ {mine['ref']}", "skill", 2, episodes_in((earlier, task)), refs=[other["ref"], mine["ref"]], **told))
    met = {event.get("item") for event in store.events() if event.get("kind") == "unblock" and event.get("round") == task}
    for told in store.hypotheses():
        if told["status"] == "open" and told["id"] in met:
            support = len({str(ref).rsplit(":", 1)[0] for ref in told["anchors"]})
            found.append(line("open", told["id"], told["kind"] if told["kind"] in ("skill", st.ON_CLAIMS) else "component", support, episodes_of(told["id"]), why="needs_met", refs=list(told["anchors"])))
    earlier = [name for name in store.tasks() if name in offered and (store.task_index(name) or 0) < (store.task_index(task) or 0)]
    for state in derived:
        if state.kind != "entry" or state.state != "provisional":
            continue
        entry = store.entry(state.item)
        sources = _sources(entry)
        entered = {row["task"] for row in store.rows(state.item, claim="executes") if row["polarity"] == "+" and row["program_role"] == "own_frozen"}
        why = "entered" if task in entered - sources else "second_task" if task in offered - sources and not set(earlier) - sources else None  # new in this round, or not listed
        if why is not None:
            found.append(line("open", state.item, class_of_entry(entry), len(entered | sources), episodes_of(state.item), why=why, refs=[], reason=state.reason))
    for event in store.events():
        if event.get("round") == task and event.get("entry") and event["kind"] in ("friction", "challenged", "tried_dropped", "kept_unmet"):
            entry = store.entry(event["entry"])
            found.append(line("open", event["entry"], class_of_entry(entry), len(_sources(entry)), episodes_of(event["entry"]), why=event["kind"], refs=[], event=event["id"]))
    return found


def path_of(store: st.Store) -> Path:
    return Path(store.dir) / "curation" / FILE


def read(store: st.Store) -> list[dict[str, Any]]:
    path = path_of(store)
    return [json.loads(line) for line in path.read_text(encoding="utf-8").split("\n") if line.strip()] if path.is_file() else []  # a line ends at a newline alone


def write_round(store: st.Store, task: str, *, programs: Callable[[str], structure.Program], bundles: Mapping[str, str | None], code: Any,
                facts: Callable[[], Mapping[str, Mapping[str, Any]]] | None = None, gate: Any = None, params: Any = None) -> dict[str, Any]:
    """The table and the round's candidates, written before the round's session. Its lines take the place of earlier ones of
    the same round. ``facts()``: the forms of the facts observed, by task. Whatever goes wrong here is told in the answer and leaves the round as it was: this is a
    measurement, and nothing waits for it."""
    try:
        table = renewed(store, programs, bundles, None if facts is None else facts())
        derived = states.derive_all(store, write=False, **({} if params is None else {"params": params}))
        lines = of_round(store, table, task, held=held_by_entries(store, code), derived=derived, gate=gate, accepted=list(bundles))
        kinds = Counter(line["kind"] for line in lines)
        head = {"round": task, "kind": "round", "resolved": task in table, "listed": dict(sorted(Counter(line["class"] for line in lines).items())), "kinds": dict(sorted(kinds.items())),
                "families": len(structure.families(table)), "functions": sum(len(told["units"]) for told in table.values())}
        kept = [line for line in read(store) if line.get("round") != task]
        st._write_json(Path(store.dir) / "curation" / structure.TABLE_FILE, table)
        text = "".join(json.dumps(line, sort_keys=True, ensure_ascii=False) + "\n" for line in [*kept, head, *lines])
        path = path_of(store)
        aside = path.with_suffix(".writing")
        aside.write_text(text, encoding="utf-8")
        aside.replace(path)
        return {"listed": len(lines), **{key: head[key] for key in ("kinds", "families", "functions")}}
    except Exception as error:  # noqa: BLE001 - see above
        return {"not_written": f"{type(error).__name__}: {error}"[:300]}


# ------------------------------------------------------------------------------------------------ where each candidate stopped
def classes(store: st.Store, derived: Sequence[states.Derived], *, table: Mapping[str, Any] | None = None, lines: Sequence[Mapping[str, Any]] | None = None) -> dict[str, Any]:
    """Every candidate in one of :data:`CLASSES`, or apart (:data:`APART`), with its reason. A unit that a hypothesis or an
    entry took up is counted once, as that item (``taken_up``: such units without a disposition of their own)."""
    from . import metrics

    table = structure.read_table(store) if table is None else table
    lines = read(store) if lines is None else lines
    shared = {ref for family in structure.families(table) for ref in [*family["members"], *family["also"]]}
    paired = {ref for line in lines if line["kind"] == "contract" for ref in line["refs"]}
    units = {unit["ref"]: unit for task in store.tasks() for unit in store.units(task)}
    taken = {ref for told in store.hypotheses() for ref in told["anchors"]}
    for entry in store.entries():
        taken |= {version["from"]["lifted_from"] for version in entry["versions"] if isinstance(version.get("from"), Mapping) and version["from"].get("lifted_from")}
    known, tested, resolves = atoms(store), _gated(store), _resolver(store)
    items: list[dict[str, Any]] = []
    taken_up = 0
    for told in derived:
        if told.represented_by is not None:
            continue
        reason = told.reason
        if told.kind == "unit":
            unit = units[told.item]
            item_class = class_of_unit(unit, known)
            decided = unit.get("disposition") or {}
            if told.state == "unexamined":
                if told.item in taken:
                    taken_up += 1
                    continue
                what, reason = ("never_identified", "in_a_family") if told.item in shared else ("never_identified", "in_a_pair") if told.item in paired else ("no_counterpart", told.reason)
            elif decided.get("ground") == "shown" and resolves(unit, decided.get("records") or ()):
                what = "investigated_rejected"
            else:
                what, reason = "identified_not_investigated", "records_do_not_resolve" if decided.get("ground") == "shown" else reason
        elif told.kind == "hypothesis":
            record = store.hypothesis(told.item)
            item_class = "skill" if record["kind"] == "skill" else "component"
            on_records = told.state == "rejected" and (record.get("history") or [{}])[-1].get("records")
            what, reason = ("investigated_rejected", reason) if on_records else ("identified_not_investigated", "withdrawn_without_a_record" if told.state == "rejected" else reason)
            if record["kind"] == st.ON_CLAIMS:
                item_class = what = st.ON_CLAIMS
        else:
            entry = store.entry(told.item)
            item_class = class_of_entry(entry)
            last = metrics._last_gate(store, told.item, told.version) if told.version else None
            if told.state in states.VERIFIED or told.state == "revised" and told.substate != "withdrawn":
                what = "verified_inherited" if (told.detail.get("rule") or {}).get("standing") == "inherited" else "verified"
            elif told.state == "rejected" or told.substate == "withdrawn":
                what = "investigated_rejected"
            elif last is not None and last["reason"] in metrics.BUDGET_OUTCOMES:
                what, reason = "left_unverified_for_budget", last["reason"]
            elif entry.get(carried.FIELD) and told.item not in tested:
                what = "carried_untested"
            elif told.state == "ready" and told.item not in tested:
                what = "identified_not_investigated"
            else:
                what, reason = "insufficiently_supported", last["reason"] if last is not None and last["reason"].startswith("insufficient:") else reason
        items.append({"item": told.item, "kind": told.kind, "of": item_class, "class": what, "reason": reason})
    names = (*CLASSES, *APART, *([st.ON_CLAIMS] if any(item["class"] == st.ON_CLAIMS for item in items) else []))
    by_kind = {name: dict(sorted(Counter(item["of"] for item in items if item["class"] == name).items())) for name in names}
    return {"counts": {name: sum(by_kind[name].values()) for name in names}, "by_kind": by_kind, "taken_up": taken_up,
            "reasons": {name: dict(sorted(Counter(item["reason"] for item in items if item["class"] == name).items())) for name in names},
            "items": [item for item in items if item["class"] != "no_counterpart"]}


# ------------------------------------------------------------------------------------------------ what is monitored
def monitored(store: st.Store, *, stopped: Mapping[str, Any] | None = None, derived: Sequence[states.Derived] | None = None, window: int = WINDOW) -> dict[str, Any]:
    """What became of the listed. ``decline``: of the last ``window`` rounds with something listed, the share in which nothing
    was investigated (``alarm``: the window is full and the share is 1; a line of the report, nothing more). Pairs by
    contract order weakly and are left out of it: a round that lists nothing else lists nothing here.
    ``by_class``: listed (lines), listed and investigated (in that round or later), investigated, verified, and the
    episodes the tests of its entries took. ``judged``: dispositions on judgement, of all."""
    derived = list(derived) if derived is not None else states.derive_all(store, write=False)
    stopped = classes(store, derived) if stopped is None else stopped
    lines = read(store)
    done = investigations(store)
    order = {task: at for at, task in enumerate(store.tasks())}
    by_ref: dict[str, int] = {}
    for item in done:
        for ref in (item["item"], *item["refs"]):
            by_ref[ref] = max(by_ref.get(ref, -1), order.get(str(item["round"]), -1))
    rounds = []
    for head in (line for line in lines if line["kind"] == "round"):
        listed = [line for line in lines if line["round"] == head["round"] and line["kind"] != "round" and line["class"] != st.ON_CLAIMS]  # no test takes one up: it is no candidate declined
        rounds.append({"round": head["round"], "listed": sum(1 for line in listed if line["kind"] != "contract"), "pairs_by_contract": sum(1 for line in listed if line["kind"] == "contract"), "investigated": sum(1 for item in done if item["round"] == head["round"]),
                       "listed_and_investigated": sum(1 for line in listed if any(by_ref.get(ref, -1) >= order.get(head["round"], 0) for ref in (line["item"], *line["refs"])))})
    recent = [told for told in rounds if told["listed"]][-window:]
    declined = sum(1 for told in recent if not told["investigated"])
    tests, taken = _gated(store), store.experiment_episodes()
    by_class = {}
    for kind in KINDS:
        listed = [line for line in lines if line["kind"] != "round" and line["class"] == kind]
        entries = [entry for entry in store.entries() if class_of_entry(entry) == kind]
        episodes = sum(taken[told["id"]]["episodes"] for entry in entries for told in tests.get(entry["id"], ()))
        verified = sum(stopped["by_kind"][name].get(kind, 0) for name in ("verified", "verified_inherited"))
        by_class[kind] = {"listed": len(listed), "listed_and_investigated": sum(1 for line in listed if any(by_ref.get(ref, -1) >= order.get(line["round"], 0) for ref in (line["item"], *line["refs"]))),
                          "investigated": sum(1 for item in done if item["class"] == kind), "verified": verified, "episodes": episodes,
                          "episodes_per_verified": round(episodes / verified, 2) if verified else None}
    decided = [unit["disposition"] for task in store.tasks() for unit in store.units(task) if unit.get("disposition")]
    return {"decline": {"window": window, "rounds_with_something_listed": len(recent), "nothing_investigated": declined, "ratio": round(declined / len(recent), 3) if recent else None,
                        "alarm": len(recent) == window and declined == window},
            "rounds": rounds, "by_class": by_class, "judged": {"judged": sum(1 for told in decided if told.get("ground") == "judged"), "dispositions": len(decided)},
            "never_identified": stopped["counts"]["never_identified"]}


def told(store: st.Store, derived: Sequence[states.Derived]) -> dict[str, Any]:
    """:func:`classes` and :func:`monitored` for a reader that must not stop on them: what could not be read is said."""
    try:
        stopped = classes(store, derived)
        return {**stopped, "monitored": monitored(store, stopped=stopped, derived=derived)}
    except Exception as error:  # noqa: BLE001 - a measurement: the round and the 1.0 classes do not depend on it
        return {"not_read": f"{type(error).__name__}: {error}"[:300]}
