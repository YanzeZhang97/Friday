"""The planner's side of a copy read again on the facts its task's own runs recorded, beside the original's (Friday 1.0.1).

A gate spends 7 to 13 episodes on a copy. Part of what they would show is decided already: the conditions, predictions
and candidates of a skill are functions of facts and a binding, and every observation of every run is on record with the
value of each fact. :func:`compare` evaluates them for the original and for the copy at the same places and says where
they read alike; no episode is run, no service is asked, nothing is executed (:mod:`.replay_inside`, in the sandbox a
program runs in).

**Places.** From each recorded observation the original's search is made again with the planner of an episode. Where it
looked (the observed facts, and the facts predicted by the steps before it; the bindings offered on them), the functions
of the original's skill and of the skill in its place in the copy are called. A program may keep something in its module
that no record holds; then the original's search does not come out as its run recorded it. From such an observation only the
bindings the run itself considered on the observed facts are read, each condition where the original's reads again as
recorded, and the candidates and the sequence chosen are left out. A condition that asks a tool (a reachability check
asks ``solve_ik``) is undecided, and it alone: the others of the binding are read.

Both searches are made with what the planner of the run had kept from the steps before the observation
(:func:`friday_one.plan_replay.memory_of`: which sequences had failed, among others), the copy's under its own names. Where
the record does not say all of it, or the copy has no one skill in the place of one it names, neither has any of it: a
choice that rested on it then does not come out as recorded, and is left out as above.

An instance of a schema (:mod:`friday_agent.skill_instance`) is read as the planner reads it: its functions through its
wiring and its values, its predictions as predictions about the task's own facts. So a skill in the place of a task's own
is compared on the task's facts whatever names it was written under, and a port wired to a fact that does not mean what
the skill takes it for shows where the two read otherwise on facts of the record, and nowhere else.

**What it shows.** That the planner reads a copy as it reads the original on facts this program has observed, or where
not; that a fact is read which no run recorded; what the planner would choose. **What it cannot show.** Whether a motion
succeeds, a predicted effect comes true, or a step is judged complete: ``execute``, ``completion``, ``deviation``,
``observe`` and ``finish`` are not called. What a function that asks a tool would say (left undecided). What holds from a
start whose facts no run recorded. Agreement is no evidence for an entry and writes no row.

**The one finding** (:func:`_findings`). A required condition of the copy's skill that fails at every place where the
original's held, and wherever the copy's own search looked, keeps the planner from ever choosing the skill on those
facts: a gate on them reads that the entry was not selected, after its episodes. Only a required condition that *fails*
takes a step away; an advisory one, and one that is unknown, does not, and neither is ever a finding. There is none either
where the copy observes with another function than the original, or where something of the skill was left undecided. It is
a statement about the facts on record: from a start with other facts the condition may hold.

**Held-back starts** (:func:`runs_of`). A run from a start a gate holds back is not read, nor a run of the original from
a gate start that no gate has used as a working start: a draft corrected on their facts would make them no test.
"""

from __future__ import annotations

import ast
import dataclasses
import json
import shutil
import subprocess
import tempfile
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

from friday_agent import skill_model as skill_models
from friday_agent import skill_package
from friday_agent.isolation.planner import Bounds, SearchPolicy, _agrees

from friday_one import plan_replay

INSIDE = Path(__file__).resolve().with_name("replay_inside.py")
MAX_OBSERVATIONS = 24  # observations read in one comparison: the first of each run, then the later ones
MAX_PLACES = 40  # places taken from one search for one skill
CPU_S, WALL_S, MEMORY_BYTES = 60, 90.0, 2 * 1024**3
SHOWN = 6  # disagreements told one by one
TEXT = 160
WHAT = ("The conditions, predictions and candidates of this copy, evaluated on the facts this task's own runs recorded, beside the original's. Nothing is executed: it "
        "tells whether the planner reads the two alike on those facts, not whether a motion succeeds, and it is no evidence for a label.")
OBSERVE_DIFFERS = "The copy observes with another function than the original: a fact only the copy would observe is on no record, and what rests on it is undecided."
NOT_REACHED = "No condition, prediction, candidate list or goal check of this copy reaches the entry: nothing of it can be read on recorded facts."


@dataclasses.dataclass(frozen=True)
class Side:
    """A program as it would run (the kit's part, the package's files and the task's own text) and its declaration with every shared skill written out."""

    program: str
    declaration: str


@dataclasses.dataclass(frozen=True)
class Observed:
    """A run of the original: its name and the planner's rows of its public record (:func:`friday_one.forms.planner_rows`)."""

    run: str
    rows: Sequence[Mapping[str, Any]]


# ------------------------------------------------------------------------------------------------ reading programs
def _bound(program: str) -> dict[str, ast.stmt]:
    """The top-level functions and assigned names of a program."""
    found: dict[str, ast.stmt] = {}
    for node in ast.parse(program).body:
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            found[node.name] = node
        elif isinstance(node, ast.Assign):
            found.update({target.id: node for target in node.targets if isinstance(target, ast.Name)})
    return found


def _reached(bound: Mapping[str, ast.stmt], roots: Sequence[Any]) -> list[str]:
    """The top-level names ``roots`` reach, in the order they are met."""
    order = [str(root) for root in roots if root in bound]
    for name in order:  # the list grows while it is read
        order += [one for one in dict.fromkeys(sub.id for sub in ast.walk(bound[name]) if isinstance(sub, ast.Name)) if one in bound and one not in order]
    return list(dict.fromkeys(order))


def _shape(program: str, root: Any) -> list[str]:
    """The code ``root`` reaches with every top-level name replaced by its place in the order they are met: equal for two
    programs whose function is the same code under other names."""
    bound = _bound(program)
    order = _reached(bound, [root])
    place = {name: f"#{index}" for index, name in enumerate(order)}
    texts = []
    for name in order:
        tree = ast.parse(ast.unparse(bound[name])).body[0]
        for sub in ast.walk(tree):
            if isinstance(sub, ast.Name) and sub.id in place:
                sub.id = place[sub.id]
            elif isinstance(sub, ast.FunctionDef) and sub.name in place:
                sub.name = place[sub.name]
        texts.append(ast.dump(tree))
    return texts


def planner_side(skill: Mapping[str, Any]) -> list[str]:
    """The functions of a declared skill the planner calls on facts and a binding, and that ask nothing of the world."""
    return [name for name in (skill.get("candidates"), *(item.get("check") for item in skill.get("conditions") or ()), *(item.get("predict") for item in skill.get("effects") or ()))
            if isinstance(name, str)]


def pairs_of(original: Mapping[str, Any], copy: Mapping[str, Any], entries: Sequence[str]) -> list[tuple[str, str]]:
    """``(skill of the original, skill in its place in the copy)``: by name; and each skill the copy no longer has with each of ``entries`` it took."""
    before, after = ([str(skill.get("name")) for skill in model.get("skills") or ()] for model in (original, copy))
    gone, new = [name for name in before if name not in after], [name for name in after if name not in before and name in entries]
    return [(name, name) for name in before if name in after] + [(old, name) for name in new for old in gone]


# ------------------------------------------------------------------------------------------------ the comparison
def _recorded(rows: Sequence[Mapping[str, Any]]) -> dict[int, Mapping[str, Any]]:
    """The last search of a run after each number of executed steps."""
    found, steps = {}, 0
    for row in rows:
        if row.get("kind") == "step":
            steps += 1
        elif row.get("kind") == "search":
            found[steps] = row
    return found


def _as_recorded(search: Mapping[str, Any], row: Mapping[str, Any]) -> tuple[bool, bool]:
    """Whether a search made again looked at the same candidates in its first pass and read their conditions alike, those that
    ask a tool aside; and whether it chose the same. (An unknown reading can make the planner widen its lists: a second pass
    may be made in one of the two only.)"""
    chosen = row.get("chosen")
    plan = None if chosen is None else [[step.get("skill"), step.get("key")] for step in chosen.get("steps") or ()]
    first = next(iter(row.get("passes") or ()), {}).get("considered") or ()
    again = search["passes"][0]
    alike = len(first) == len(again) and all(
        (one.get("depth"), one.get("skill"), one.get("key")) == (two["depth"], two["skill"], two["key"])
        and [part.get("name") for part in one.get("conditions") or ()] == [part[0] for part in two["conditions"]]
        and all(asked or part.get("status") == status for part, (_name, status, asked) in zip(one.get("conditions") or (), two["conditions"], strict=True))
        for one, two in zip(first, again, strict=True))
    return alike, alike and search["chosen"] == plan


def _considered(row: Mapping[str, Any]) -> dict[str, dict[str, Mapping[str, Any]]]:
    """What a recorded search considered on the observed facts: by skill and key, the binding and how each condition read."""
    found: dict[str, dict[str, Mapping[str, Any]]] = {}
    for told in row.get("passes") or ():
        for item in told.get("considered") or ():
            if item.get("depth") == 1 and item.get("key") and isinstance(item.get("binding"), Mapping):
                found.setdefault(str(item["skill"]), {}).setdefault(str(item["key"]), item)
    return found


def _memory(state: plan_replay.State, bindings: Mapping[tuple[str, str], Any], place: Mapping[str, str]) -> dict[str, Any] | None:
    """What the planner of the run had kept before ``state``, each step of a failed sequence with its binding; None when the
    record does not say all of it, or a skill it names is not in ``place``."""
    memory, missing = plan_replay.memory_of(state)
    failed = [[[skill, key, bindings.get((skill, key))] for skill, key in plan] for plan in memory["failed"]]
    steps = [step for plan in failed for step in plan]
    if missing or not {*memory["in_episode"], *(step[0] for step in steps)} <= set(place) or any(step[2] is None for step in steps):
        return None
    return {**memory, "failed": failed}


def _run(request: Mapping[str, Any], sandbox: Any) -> list[dict[str, Any]]:
    if sandbox is None:
        from friday_agent.sandbox import verified_sandbox

        sandbox = verified_sandbox()
    try:
        done = subprocess.run(sandbox.argv(plan_replay.inside(INSIDE)), input=json.dumps(request), capture_output=True, text=True, timeout=WALL_S, check=False, env={}, cwd="/")  # noqa: S603
    except (OSError, subprocess.TimeoutExpired) as error:
        raise plan_replay.ReplayFailed(f"the replay did not end: {type(error).__name__}") from None
    try:
        return json.loads(done.stdout)["answers"]
    except (ValueError, KeyError, TypeError):
        raise plan_replay.ReplayFailed(f"the replay gave no answer (exit {done.returncode}): {done.stderr[-300:]}") from None


def _short(value: Any) -> str:
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    return text if len(text) <= TEXT else text[: TEXT - 3] + "..."


class _Skill:
    """The count of one pair of skills over the places both were read at."""

    def __init__(self, original: str, copy: str) -> None:
        self.original, self.copy = original, copy
        self.places = self.lists = self.lists_alike = self.predictions = self.predictions_alike = self.lists_undecided = self.predictions_undecided = 0
        self.conditions: dict[str, Counter] = {}
        self.only_original: set[str] = set()
        self.only_copy: set[str] = set()
        self.required: set[str] = set()
        self.planned: list[bool] = []
        self.held_at: dict[str, set[str]] = {}  # by condition: the observations on which the original's held

    def told(self) -> dict[str, Any]:
        def line(name: str, count: Counter) -> dict[str, Any]:
            held = {"held_in_the_original": count["held"], "held_of_these": count["both"]}
            return {"name": name, **({} if name in self.only_copy else {"alike": count["alike"]}), "of": count["read"], **held,
                    **({"undecided": count["undecided"]} if count["undecided"] else {})}

        return {
            "original": self.original, "copy": self.copy, "bindings_read": self.places,
            "conditions": [line(name, count) for name, count in self.conditions.items()],
            **({"conditions_only_in_the_original": sorted(self.only_original)} if self.only_original else {}),
            **({"conditions_only_in_the_copy": sorted(self.only_copy)} if self.only_copy else {}),
            "predictions": {"alike": self.predictions_alike, "of": self.predictions, **({"undecided": self.predictions_undecided} if self.predictions_undecided else {})},
            "candidates": {"alike": self.lists_alike, "of": self.lists, **({"undecided": self.lists_undecided} if self.lists_undecided else {})},
            "chosen": {"by_the_original": len(self.planned), "by_the_copy_of_these": sum(self.planned)},
        }

    def alike(self) -> bool:
        """Read, and nowhere otherwise: a skill of which nothing could be read is not one of these."""
        return ((self.places > 0 or self.lists > 0) and self.lists == self.lists_alike and self.predictions == self.predictions_alike and all(self.planned) and not self.only_original and not self.only_copy
                and all(count["alike"] == count["read"] for count in self.conditions.values()))


def compare(original: Side, copy: Side, runs: Sequence[Observed], pairs: Sequence[tuple[str, str]], *, tools: Sequence[str], entry: Sequence[str] = (),
            sandbox: Any = None) -> dict[str, Any]:
    """The planner's side of ``copy`` beside the original's on the recorded observations of ``runs`` (see the module's text).

    ``pairs``: :func:`pairs_of`; ``tools``: the public tools of the programs (each is refused); ``entry``: the names the
    entry binds in the copy, to tell which skills reach it. The answer is plain data: ``answer`` (``compared``,
    ``nothing_on_record``), ``observations``, ``skills``, ``goal``, ``plans``, ``disagreements``, ``facts_not_on_record``,
    ``tools_asked``, ``changes_when_asked_again``, ``findings``. :class:`friday_one.plan_replay.ReplayFailed` when the
    sandbox gave no answer or a program does not load.
    """
    states: list[tuple[plan_replay.State, Mapping[str, Any]]] = []
    settings: Mapping[str, Any] | None = None
    for run in runs:
        recorded = _recorded(run.rows)
        settings = settings or next((row for row in run.rows if row.get("kind") == "start"), None)
        states += [(state, recorded[len(state.history)]) for state in plan_replay.states_of(run.run, run.rows) if len(state.history) in recorded]
    on_record = len(states)
    states = sorted(states, key=lambda item: len(item[0].history))[:MAX_OBSERVATIONS]  # stable: the first observation of every run, then the second
    if not states or settings is None:
        return {"answer": "nothing_on_record", "observations": {"on_record": on_record, "read": 0, "runs": len(runs)}, "skills": [], "findings": []}
    bounds, policy = Bounds.from_mapping(settings["bounds"]), SearchPolicy.from_mapping(settings.get("search_policy"))
    composed = [skill_models.compose(side.program, side.declaration, ordering=str(settings["ordering"]), bounds=bounds, policy=policy) for side in (original, copy)]
    models = [json.loads(side.declaration) for side in (original, copy)]
    skills = {pair: _Skill(*pair) for pair in dict.fromkeys(tuple(pair) for pair in pairs)}
    place_of: dict[str, list[str]] = {}
    for old, new in skills:
        place_of.setdefault(old, []).append(new)
    taken = Counter(new for _old, new in skills)
    has = {str(skill.get("name")) for skill in models[1].get("skills") or ()}
    place = {old: names[0] for old, names in place_of.items() if len(names) == 1 and taken[names[0]] == 1 and names[0] in has}  # one skill in the place of one
    bindings = {(str(step.get("skill")), str(step.get("key"))): step.get("binding")
                for run in runs for row in run.rows if row.get("kind") == "search" for step in (row.get("chosen") or {}).get("steps") or ()}
    answers = _run({"original": composed[0], "copy": composed[1], "pairs": [list(pair) for pair in pairs], "place": place, "tools": [[name, "public", "public"] for name in tools],
                    "places": MAX_PLACES, "memory_bytes": MEMORY_BYTES, "cpu_seconds": CPU_S,
                    "states": [{"name": state.name, "facts": dict(state.facts), "history": [dict(item) for item in state.history], "memory": _memory(state, bindings, place),
                                "recorded": {name: [dict(item["binding"]) for item in held.values()][:MAX_PLACES] for name, held in _considered(row).items()}} for state, row in states]}, sandbox)
    failed = next((f"the {side} does not load: {told[side]['error']}" for told in answers for side in ("original", "copy") if told[side].get("error")), None)
    if failed is not None:
        raise plan_replay.ReplayFailed(failed)
    same_observe = _shape(original.program, models[0].get("observe")) == _shape(copy.program, models[1].get("observe"))
    ever = {name for state, _row in states for name in (*state.facts, *state.unknown)}
    counted = {"read": 0, "otherwise": 0, "goal": 0, "goal_alike": 0, "plans": 0, "plans_alike": 0, "omitted": 0}
    differing: list[dict[str, Any]] = []
    asked: set[str] = set()
    absent: set[str] = set()
    changing: set[str] = set()
    kept: list[Mapping[str, Any]] = []
    for (state, row), told in zip(states, answers, strict=True):
        whole, planned = _as_recorded(told["original"]["search"], row)
        counted["read" if whole else "otherwise"] += 1
        if whole:
            counted["omitted"] += told["original"]["omitted"]
            kept.append(told)
        for old, names in place_of.items():
            first, second = told["original"]["skills"].get(old), told["copy"]["skills"].get(old)
            if first is None or second is None:
                continue
            changing |= {side["skill"] for side in (first, second) if side["changes_when_asked_again"]}
            if first["changes_when_asked_again"] or second["changes_when_asked_again"]:
                continue
            read = [part for part in zip(told["depths"].get(old) or (), first["places"], second["places"], strict=True) if (part[0] > 0) is whole]
            if not whole:
                read = [_as_the_run_read(part, list(_considered(row).get(old, {}).values())) for part in read]
            _count(skills[old, second["skill"]], state, read, same_observe=same_observe, ever=ever, differing=differing, asked=asked, absent=absent)
        if not planned:
            continue
        plans = [[step[0] for step in told[side]["search"]["chosen"] or ()] if told[side]["search"]["chosen"] is not None else None for side in ("original", "copy")]
        for (old, new), skill in skills.items():
            if old in (plans[0] or ()):
                skill.planned.append(new in (plans[1] or ()))
        counted["plans"] += 1
        alike = plans[0] == plans[1] or (None not in plans and len(plans[0]) == len(plans[1]) and all(new in place_of.get(old, ()) for old, new in zip(*plans, strict=True)))
        counted["plans_alike"] += alike
        if not alike:
            differing.append({"at": state.name, "what": "the sequence chosen", "original": _short(plans[0] or "none"), "copy": _short(plans[1] or "none")})
        goals = [told[side]["search"]["goal"] for side in ("original", "copy")]
        counted["goal"] += 1
        counted["goal_alike"] += goals[0]["status"] == goals[1]["status"]
        if goals[0]["status"] != goals[1]["status"]:
            differing.append({"at": state.name, "what": "the goal check", "original": goals[0]["status"], "copy": goals[1]["status"]})
    bound = _bound(copy.program)
    declared = {str(skill.get("name")): skill for skill in models[1].get("skills") or ()}
    mine = set(entry)
    reaching = [new for _old, new in skills if new in mine or mine & set(_reached(bound, planner_side(declared.get(new) or {})))]
    told_skills = [{**skill.told(), "reaches_the_entry": new in reaching, "all_alike": skill.alike()} for (_old, new), skill in skills.items()]
    return {
        "answer": "compared",
        "observations": {"on_record": on_record, "read": counted["read"], "runs": len(runs), "read_on_recorded_bindings_only": counted["otherwise"],
                         "left_out_beyond_the_most_read": on_record - len(states), "places_left_out": counted["omitted"]},
        "same_observe": same_observe,
        "entry_on_the_planners_side": bool(reaching or mine & set(_reached(bound, [(models[1].get("goal") or {}).get("check")]))),
        "skills": told_skills,
        "goal": {"alike": counted["goal_alike"], "of": counted["goal"]},
        "plans": {"alike": counted["plans_alike"], "of": counted["plans"], **({"undecided": len(states) - counted["plans"]} if len(states) > counted["plans"] else {})},
        "disagreements": differing[:SHOWN], "disagreements_in_all": len(differing),
        "facts_not_on_record": sorted(absent), "tools_asked": sorted(asked), "changes_when_asked_again": sorted(changing),
        "findings": _findings(skills, kept, changing=changing) if same_observe else [],  # another `observe` may tell other facts than the runs recorded
    }


def _as_the_run_read(part: tuple[int, Mapping[str, Any], Mapping[str, Any]], considered: Sequence[Mapping[str, Any]]) -> tuple[int, dict[str, Any], dict[str, Any]]:
    """A place of recorded bindings, each condition the original does not read again as its run recorded it marked so."""
    depth, first, second = part
    bindings = []
    for told, item in zip(first["bindings"], considered, strict=False):
        recorded = {one.get("name"): one.get("status") for one in item.get("conditions") or ()}
        bindings.append({**told, "conditions": [{**one, "otherwise": one["status"] != recorded.get(one["name"])} for one in told["conditions"]]})
    return depth, {**first, "bindings": bindings}, second


def _count(skill: _Skill, state: plan_replay.State, places: Sequence[tuple[int, Mapping[str, Any], Mapping[str, Any]]], *, same_observe: bool, ever: set[str],
           differing: list[dict[str, Any]], asked: set[str], absent: set[str]) -> None:
    """One observation's places of one pair added to its count."""

    def lacking(missing: Sequence[str]) -> set[str]:
        """The facts the copy's function asked for that no observation of the runs names."""
        found = set(missing) - ever
        absent.update(found)
        return found

    for depth, one, two in places:
        where = {"at": state.name, **({} if depth <= 1 else {"after_predicted_steps": depth - 1})}
        for mine, other in zip(one["candidates"], two["candidates"], strict=True):  # none for recorded bindings: what a generator offers there was not asked
            asked.update(mine["tools"], other["tools"])
            if mine["tools"] or other["tools"] or (lacking(other["missing"]) and not same_observe):
                skill.lists_undecided += 1
                continue
            alike = mine["keys"] == other["keys"] and mine["error"] == other["error"]
            skill.lists += 1
            skill.lists_alike += alike
            if not alike:
                differing.append({**where, "what": f"the candidates of `{skill.copy}`", "original": f"{len(mine['keys'])} offered",
                                  "copy": _short(other["error"] or f"{len(other['keys'])} offered, {len(set(mine['keys']) & set(other['keys']))} of them the same")})
        for told, other in zip(one["bindings"], two["bindings"], strict=True):
            asked.update(told["prediction_tools"], other["prediction_tools"])
            before = {item["name"]: item for item in told["conditions"]}
            after = {item["name"]: item for item in other["conditions"]}
            skill.only_original |= set(before) - set(after)
            skill.only_copy |= set(after) - set(before)
            skill.required |= {name for name, item in after.items() if item["kind"] == "required"}
            skill.places += 1
            left_open = any(item["kind"] == "required" and (item["tools"] or item.get("otherwise")) for item in before.values())
            for name, item in after.items():
                mine = before.get(name)
                asked.update(item["tools"], mine["tools"] if mine else ())
                count = skill.conditions.setdefault(name, Counter())
                if item["tools"] or (lacking(item["missing"]) and not same_observe) or (left_open if mine is None else mine["tools"] or mine.get("otherwise")):
                    count["undecided"] += 1
                    continue
                held = told["excluded_by"] is None if mine is None else mine["status"] == "holds"
                count["read"] += 1
                count["held"] += held
                if held:
                    skill.held_at.setdefault(name, set()).add(state.name)
                count["both"] += held and item["status"] == "holds"
                count["held_and_fails"] += held and item["status"] == "fails"
                if mine is not None:
                    count["alike"] += mine["status"] == item["status"]
                    if mine["status"] != item["status"]:
                        differing.append({**where, "what": f"condition `{name}` of `{skill.copy}`", "original": mine["status"], "copy": _short(f"{item['status']}: {item['evidence']}")})
            if told["prediction_tools"] or other["prediction_tools"] or (lacking(other["missing_in_predictions"]) and not same_observe):
                skill.predictions_undecided += 1
                continue
            skill.predictions += 1
            wrong = [name for name in {**told["predicted"], **other["predicted"]} if not _alike(told["predicted"], other["predicted"], name)]
            skill.predictions_alike += not wrong
            if wrong:
                name = wrong[0]
                differing.append({**where, "what": f"the prediction of `{name}` by `{skill.copy}`", "original": _short(_foretold(told, name)), "copy": _short(_foretold(other, name))})


def _alike(one: Mapping[str, Any], two: Mapping[str, Any], name: str) -> bool:
    if (name in one) != (name in two):
        return False
    if one[name] is None or two[name] is None:
        return one[name] is two[name]
    return _agrees(one[name]["value"], two[name]["value"], one[name]["tolerance"])


def _foretold(told: Mapping[str, Any], name: str) -> Any:
    if name not in told["predicted"]:
        return next((text for text in told["problems"] if name in text), told["problems"][0] if told["problems"] else "not predicted")
    return "unknown afterwards" if told["predicted"][name] is None else told["predicted"][name]["value"]


def _findings(skills: Mapping[tuple[str, str], _Skill], kept: Sequence[Mapping[str, Any]], *, changing: set[str]) -> list[str]:
    """The one static finding: a required condition that fails wherever the original's held (see the module's text).

    ``kept``: the answers for the observations whose search came out as recorded; there the copy's own search counts too,
    since its generator may offer bindings the original's did not. None without such an observation, none for a condition
    left undecided anywhere, and none for a skill whose generator asks a tool or that changed when it was asked again."""
    found = []
    for (old, new), skill in skills.items():
        if not kept or new in changing or skill.lists_undecided:
            continue
        own = [told["copy"]["search"] for told in kept]  # a condition that asks a tool reads unknown there, and is no failure
        looked = [item for search in own for one in search["passes"] for item in one if item["skill"] == new]
        if any(step[0] == new for search in own for step in search["chosen"] or ()):
            continue
        for name, count in skill.conditions.items():
            read = {status for item in looked for part, status, _asked in item["conditions"] if part == name}
            if name in skill.required and count["held"] and not count["undecided"] and count["held_and_fails"] == count["held"] and read <= {"fails"}:
                what = f"no required condition of `{old}` failed" if name in skill.only_copy else f"the condition `{name}` of `{old}` held"
                found.append(f"the required condition `{name}` of `{new}` fails for each of the {count['held']} bindings for which {what}, on {len(skill.held_at[name])} recorded "
                             f"observations of the task: on the facts of its runs the planner cannot choose `{new}`")
    return found


# ------------------------------------------------------------------------------------------------ for the Curator's tools
def runs_of(store: Any, task: str, bundle: str, *, hidden: set[str], held_back: set[tuple[str, str]]) -> list[str]:
    """The runs whose recorded facts a comparison on ``task`` may read: valid runs of the task's frozen program
    (``bundle``), the first of each start first, none from a start a gate holds back and, of the runs of the original from
    gate starts, only those from a start some gate has used as a working start."""
    working = {str(key) for told in store.experiments() if told["task"] == task for key in (told.get("starts") or {}).get("working") or ()}
    found: list[str] = []
    again: list[str] = []
    starts: set[str] = set()
    for name, info in store.ingested().items():
        start = str(info.get("start"))
        if info.get("task") != task or info.get("program") != bundle or not info.get("valid") or info.get("program_role") != "own_frozen":
            continue
        if name in hidden or info.get("set") == "confirmation" or (task, start) in held_back or (info.get("set") == "original" and start not in working):
            continue
        (again if start in starts else found).append(name)
        starts.add(start)
    return found + again


def side(workshop: Any, program: Any, package: Path | None) -> Side:
    """A frozen program or a copy, linked with ``package``, as :func:`compare` takes it."""
    if package is None:
        return Side(program.program, program.declaration)
    return Side(workshop.assembled(package, program.program), skill_package.expand_declaration(program.declaration, package)[0])


def of_copy(cur: Any, copy: Any, drafts: Sequence[Any], *, rows_of: Callable[[str], Sequence[Mapping[str, Any]]], tools_of: Callable[[str], Sequence[str]],
            compare: Callable[..., dict[str, Any]] = compare) -> dict[str, Any]:
    """What a tool of the Curator tells of a copy (``curator.replay: told``): :func:`compare` of the task's frozen program
    and the copy linked with ``drafts``, small. ``findings`` is the static finding, for the gate. A comparison that could
    not be made is said to be so, with its reason on the round's own record: it never fails the tool it stands beside."""
    where = None
    try:
        frozen = cur.program(copy.task)
        if not copy.declaration or not frozen.declaration:
            return {"made": False, "why": "this program declares no skills: the planner has nothing to read"}
        runs = [Observed(name, rows_of(name)) for name in runs_of(cur.store, copy.task, str(frozen.bundle), hidden=cur.hidden_runs(), held_back=cur.hidden_starts())]
        where = Path(tempfile.mkdtemp(prefix="replay-", dir=_scratch(cur.workshop)))
        made = cur.workshop.link(copy, where / "bundle", drafts=list(drafts))
        if made["findings"]:
            return {"made": False, "why": "the copy does not link with the draft"}
        sides = side(cur.workshop, frozen, frozen.package), side(cur.workshop, copy, Path(made["package"]))
        names = {name for draft in drafts for name in (draft.name, *draft.bound())}
        pairs = pairs_of(json.loads(sides[0].declaration), json.loads(sides[1].declaration), sorted(names))
        found = compare(*sides, runs, pairs, tools=tools_of(copy.task), entry=sorted(names))
    except Exception as error:  # noqa: BLE001 - the comparison stands beside the tool and never keeps its answer from the session
        cur.note({"kind": "replay_failed", "task": copy.task, "drafts": [draft.name for draft in drafts], "error": f"{type(error).__name__}: {str(error)[:400]}"})
        return {"made": False, "why": "the comparison could not be made; the host has recorded why"}
    finally:
        if where is not None:
            shutil.rmtree(where, ignore_errors=True)
    cur.note({"kind": "replay", "task": copy.task, "drafts": [draft.name for draft in drafts], "runs": [run.run for run in runs], "found": found})
    from friday_one import transfer

    if not runs and transfer.stands_in(cur, copy.task, frozen):  # ``transfer.adoption``: the program's runs on record were made of it as a copy
        return {**shown(copy.task, found), "why": transfer.NOT_COMPARED}
    return shown(copy.task, found)


def _scratch(workshop: Any) -> Path:
    workshop.scratch.mkdir(parents=True, exist_ok=True)
    return workshop.scratch


def shown(task: str, found: Mapping[str, Any]) -> dict[str, Any]:
    """:func:`compare` as a session is told it: the skills that reach the entry or read otherwise in full, the others as a count."""
    if found["answer"] != "compared":
        return {"made": False, "why": "no run of this task's frozen program is on record with facts it can be read on", "observations": dict(found["observations"])}
    full = [skill for skill in found["skills"] if skill["reaches_the_entry"] or not skill["all_alike"]]
    told: dict[str, Any] = {
        "made": True, "what": WHAT, "task": task, "observations": {key: value for key, value in found["observations"].items() if value or key in ("on_record", "read", "runs")},
        "skills": [{key: value for key, value in skill.items() if key not in ("reaches_the_entry", "all_alike")} for skill in full],
        "other_skills_read_alike": len(found["skills"]) - len(full), "goal": found["goal"], "sequence_chosen": found["plans"],
        "disagreements": found["disagreements"], "disagreements_in_all": found["disagreements_in_all"], "findings": list(found["findings"]),
    }
    told.update({key: found[key] for key in ("facts_not_on_record", "tools_asked", "changes_when_asked_again") if found[key]})
    notes = [*([] if found["entry_on_the_planners_side"] else [NOT_REACHED]), *([] if found["same_observe"] else [OBSERVE_DIFFERS])]
    return {**told, **({"notes": notes} if notes else {})}
