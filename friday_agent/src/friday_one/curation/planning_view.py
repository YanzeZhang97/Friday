"""What the conditions and effects of a task's program did in the planner's searches, for the Curator (``curator.planning_view: claims``; Friday 1.0.1).

A condition and an effect of a skill are read by the planner on facts: they issue no tool call and enter no library
function, so no record of 1.0 says in which run one was evaluated, and a Curator could read their code only. Under this
option each is a unit the Curator can name (a **claim**), with two things that the record shows of it:

* **evaluated**: at how many searches of how many runs the planner evaluated it, and how it answered;
* of a condition, **changed a decision**: of those searches, made again without it on the facts of the record
  (:func:`friday_one.plan_replay.replay`, the search a program's own planner makes, with what it had kept), at how many
  the planner chooses another sequence, at how many the same, and how many are undecided. Undecided is every search whose
  answer would rest on something the record does not hold: the search made again *with* the condition does not give the
  recorded choice, one of the two asked for a tool or for a fact that is not on record or read a value the program had left
  in its module, or the replay gave no answer;
* of an effect, **in the chosen sequence**: of the searches whose chosen sequence has its skill, what the planner's own rows
  say was read of the prediction (:func:`read_of`), no search made again: a condition of a later step that read it held on
  what was predicted and not on what was observed for the same candidate, or held on what was observed already, or was not
  asked on it; the check of the goal; or neither. Where that condition read several predictions its answer is that of all of
  them together. Taken out of a program, an effect mostly leaves no sequence at all, so a search without it says little.

The searches are those a step was taken from or the run ended with: one that only led to another look is not among them.

**Which runs.** Those of the task itself that the tools ``runs`` and ``run`` list (:func:`runs_of`), less every run from a
start a gate holds back and every run of an experiment. They are read again at each question, so a start that is held
back later takes its runs with it. No other run is measured, and nothing says that one was left out.

**What is not here.** No rate, no order by a count, no word on what a count means, no comparison of two claims, two tasks
or two versions, and no start, seed or case. The rows are in the order of the declaration and of the record. A claim of
one version and one of another are joined by their names, which a row says: a claim that was renamed begins anew, and one
whose code was rewritten under its name goes on. A row also says whether the code is the unit's, by the code a run of the
version could execute (:func:`identity`), whatever scheme the campaign credits evidence by. No answer names a later step
or a condition that read a prediction: which claims stand to which is not told.

The host measures in a step of its own, before the session opens, each run once; a file for each task beside the round's
notes (:data:`FILE`) holds what it found, and with it why a search is undecided, which no answer tells. A session that is not
one of the program read says nothing of its claims: they stand with no search until the view reads a run of that program. Of
a copy adopted under ``transfer.adoption`` it reads none: the ledger holds only a gate's runs of one.
"""

from __future__ import annotations

import copy
import dataclasses
import hashlib
import json
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

from friday_agent import skill_package
from friday_agent.isolation.planner import Bounds, SearchPolicy, with_handed

from friday_one import forms, plan_replay
from friday_one.curation import ledger, told
from friday_one.curation.replay import _recorded as recorded_searches

OPTION, CLAIMS = told.PLANNING_OPTION, told.PLANNING_VALUE
TOOL = told.HISTORY_TOOL
FILE = "planning-{}.json"  # by the task's name in a file
PARTS = {"condition": ("conditions", "check"), "effect": ("effects", "predict")}  # a claim's kind: the list it stands in, and the field that names its function
OWN_ROLES = ("own_development", "own_frozen")
CHANGED, SAME, UNDECIDED = "changed", "did not change", "undecided"
THE_UNIT = "this unit"
BY_NAME = "by its name; its code and what it declares are this unit's"
BY_NAME_ONLY = "by its name; its code or what it declares may not be this unit's"
# What was read of an effect's prediction in a chosen sequence (:func:`read_of`); a search may stand under several.
ONLY_WITH_IT, ALREADY, NOT_ASKED, GOAL, NEITHER, DID_NOT_HOLD, NOT_TOLD = "only with it", "already", "not evaluated", "goal", "neither", "did not hold", "not told"
COLUMN = {"condition": ("changed_a_decision", "changed a decision: "), "effect": ("in_the_chosen_sequence", "in the chosen sequence ")}  # the second thing of a claim: its key, and how a line begins it


def on(cur: Any) -> bool:
    return cur.option(OPTION) == CLAIMS


def is_claim(ref: Any) -> bool:
    """Whether a ref is written as a claim's (``<task>:<skill>/condition/<name>``); no name of a function or a skill holds a ``/``."""
    parts = str(ref).rpartition(":")[2].split("/")
    return len(parts) == 3 and parts[1] in PARTS


# ------------------------------------------------------------------------------------------------ the claims of a declaration
def names_of(model: Mapping[str, Any]) -> list[tuple[str, str, str, Mapping[str, Any]]]:
    """``(skill, kind, name, element)`` of every claim of the task's own skills, in the order of the declaration. A skill the
    declaration takes from the library is no unit of the task: what bears on it is in ``ledger``."""
    return [(str(skill["name"]), kind, str(item["name"]), item) for skill in model.get("skills") or () if isinstance(skill, Mapping) and skill.get("name") and "shared" not in skill
            for kind, (listed, _function) in PARTS.items() for item in skill.get(listed) or () if isinstance(item, Mapping) and item.get("name")]


def identity(program: str, kind: str, element: Mapping[str, Any], *, declaration: str | None = None, skill: str | None = None) -> str:
    """The digest of what a claim is: the code its function reaches, as a run of ``program`` under ``declaration`` can execute
    it (:func:`friday_one.forms.live_record`), and what the declaration says of it that the planner reads.

    ``program``: what ran, with the kit and the library it was assembled with; ``declaration``: the one it ran under, every
    library skill written out from that library. A function no run can enter is then no part of a claim, and a function of
    the library that the claim calls is; where another skill can change what the claim's code reads, the whole declared
    program is. Equal digests say the same code; others may be told of code that does the same."""
    said = {key: element.get(key) for key in ("kind", "basis", "observe", "tolerance")}
    code = forms.live_record(program, [element.get(PARTS[kind][1])], declaration, skill=skill)["identity"]
    return hashlib.sha256(json.dumps([kind, code, said], sort_keys=True, default=str).encode("utf-8")).hexdigest()


def identities(program: str, declaration: str | None, declared: Mapping[str, Any]) -> dict[str, str]:
    """The digest of every claim of the task's own skills (``declared``) in what ran and what it ran under."""
    return {f"{skill}/{kind}/{name}": identity(program, kind, element, declaration=declaration, skill=skill) for skill, kind, name, element in names_of(declared)}


def without(model: Mapping[str, Any], claim: str) -> dict[str, Any]:
    """The declaration with one claim taken out and nothing else changed."""
    skill, kind, name = claim.split("/")
    listed = PARTS[kind][0]
    return {**model, "skills": [{**item, listed: [one for one in item.get(listed) or () if one.get("name") != name]} if item.get("name") == skill else item for item in model["skills"]]}


# ------------------------------------------------------------------------------------------------ one run
@dataclasses.dataclass(frozen=True)
class Ran:
    """One run as it is measured: the version of the task's files it ran, their own declaration, the program that ran and its
    declaration with every library skill written out, that declaration as the planner had it, and the planner's rows."""

    name: str
    version: str
    declared: Mapping[str, Any]
    program: str
    whole: str
    model: Mapping[str, Any]
    rows: Sequence[Mapping[str, Any]]

    def settings(self) -> dict[str, Any]:
        start = next(row for row in self.rows if row.get("kind") == "start")
        return {key: start.get(key) for key in ("bounds", "ordering", "search_policy")}


def version_of(session: Path | str | None, bundle: Any) -> str:
    """Which version of the task's files a session holds: the files as the Actor wrote them, else (none kept) the program as it was frozen."""
    from friday_one import tools_actor

    return (tools_actor._version(Path(session)) if session else None) or f"bundle:{bundle}"


def read(run_root: Path | str, name: str, task: str) -> Ran | None:
    """A run from its record and the session it ran; None when it had no planner or the record does not hold what it ran.
    What the Host handed the planner at the start of the run is part of what it had (``evidence.handed_at: run``)."""
    root = Path(run_root)
    run = ledger.RunInput.from_record(root / "public" / name, root / "host_only" / name, task=task, program_role=OWN_ROLES[1])
    rows = forms.planner_rows(root / "public" / name)
    start = next((row for row in rows if row.get("kind") == "start"), None)
    if start is None or not run.source or not run.program_text or not run.declaration:
        return None
    session = ledger.session_dir_of(root / "host_only" / name, run.summary())
    whole = None if session is None else session / "assembled" / "skill_model.json"
    text = whole.read_text(encoding="utf-8") if whole is not None and whole.is_file() else skill_package.expand_declaration(run.declaration, run.package_dir)[0]
    model = json.loads(text)
    if start.get("handed"):
        model = with_handed(model, (root / "host_only" / "handed" / f"{start['handed']['sha256']}.json").read_text(encoding="utf-8"))[0]
    return Ran(name=name, version=version_of(session, run.program), declared=json.loads(run.declaration), program=run.source, whole=text, model=_counted(model), rows=rows)


def _as_assembled(frozen: Any, session: Path | str | None) -> tuple[str, str | None]:
    """What a run of a frozen program loads and the declaration it runs under, every library skill written out: as its session
    keeps them; else (none kept) its own text and declaration, which is all of a program that takes nothing from a library."""
    kept = None if session is None else Path(session) / "assembled"
    program = frozen.program if kept is None or not (kept / "program.py").is_file() else (kept / "program.py").read_text(encoding="utf-8")
    if kept is not None and (kept / "skill_model.json").is_file():
        return program, (kept / "skill_model.json").read_text(encoding="utf-8")
    try:
        return program, skill_package.expand_declaration(frozen.declaration, frozen.package)[0]
    except (OSError, ValueError):
        return program, None


def _counted(model: Mapping[str, Any]) -> dict[str, Any]:
    """The declaration with every number of records written as a list of that length, which is what is counted when it is composed."""
    model = copy.deepcopy(dict(model))
    for skill in model.get("skills") or ():
        for listed, _function in PARTS.values():
            for item in skill.get(listed) or ():
                item.update({key: [{}] * item[key] for key in ("support", "counterexamples") if type(item.get(key)) is int})
    return model


# ------------------------------------------------------------------------------------------------ evaluated
def evaluated(search: Mapping[str, Any], claims: Iterable[str], tied: Mapping[tuple[str, Any, str], str] | None = None) -> dict[str, dict[str, Any]]:
    """What a recorded search shows of each claim it evaluated: for a condition how it answered (``holds``, ``fails``,
    ``unknown``), for an effect whether it predicted (``predicted``, ``not_predicted``) and, where a step of the sequence
    chosen has its prediction, what was read of it there (``read``, :func:`read_of`; else None). A candidate is counted
    once at each place of a sequence it was asked at: a second pass with longer lists asks the same ones there again."""
    by_skill: dict[str, list[tuple[str, str, str]]] = {}
    for claim in claims:
        skill, kind, name = claim.split("/")
        by_skill.setdefault(skill, []).append((kind, name, claim))
    read = read_of(search, {skill: [name for kind, name, _claim in parts if kind == "effect"] for skill, parts in by_skill.items()}, tied or {})
    found: dict[str, dict[str, Any]] = {}
    places: dict[Any, Any] = {}  # the id of a considered candidate: the skills and keys it follows, and its own
    seen = set()
    for one in search.get("passes") or ():
        for item in one.get("considered") or ():
            if not item.get("key"):
                continue  # a generator that raised offered no candidate
            place = (*places.get((item.get("after") or [None])[-1], ()), (item["skill"], item["key"]))
            places[item.get("id")] = place
            if place in seen:
                continue
            seen.add(place)
            answered = {part.get("name"): part.get("status") for part in item.get("conditions") or ()}
            for kind, name, claim in by_skill.get(item["skill"], ()):
                if kind == "condition" and name in answered:
                    counts = found.setdefault(claim, {"holds": 0, "fails": 0, "unknown": 0})
                    counts[answered[name]] += 1
                elif kind == "effect" and item.get("excluded_by") is None:  # an effect is asked where no condition excluded the candidate
                    counts = found.setdefault(claim, {"predicted": 0, "not_predicted": 0, "read": read.get((item["skill"], name))})
                    counts["not_predicted" if _raised(item, name) else "predicted"] += 1
    return found


def _not_all_listed(search: Mapping[str, Any]) -> bool:
    return any(one.get("considered_omitted") for one in search.get("passes") or ())


def _raised(item: Mapping[str, Any], effect: str) -> bool:
    """Whether an effect gave no prediction for a considered candidate."""
    return any(str(text).startswith(f"{effect}: ") for text in item.get("prediction_problems") or ())


def ties_of(rows: Sequence[Mapping[str, Any]]) -> dict[tuple[str, Any, str], str]:
    """``(skill, key of the candidate, fact)`` -> the effect that predicts it, for a skill with several: the row of an executed step
    says which effect predicted a fact, the row of a search does not. For another candidate of the skill another effect may
    have predicted it, so a step says it of its own alone. A fact two effects predicted, at two steps, is tied to none."""
    found: dict[tuple[str, Any, str], set[Any]] = {}
    for row in rows:
        for item in (row.get("effects") or ()) if row.get("kind") == "step" else ():
            found.setdefault((str(row.get("skill")), row.get("key"), str(item.get("fact"))), set()).add(item.get("effect"))
    return {place: next(iter(names)) for place, names in found.items() if len(names) == 1 and None not in names}


def reads_of(search: Mapping[str, Any]) -> tuple[list[Mapping[str, Any]], list[tuple[int, str, str]]] | None:
    """What followed a prediction in the chosen sequence of a recorded search, as the planner's rows say it: its steps as they were
    considered, and ``(place of the step that predicted, fact, what was read)`` once for each fact a condition of a later step or the
    check of the goal read as predicted by that step. None: the record does not list every step of the sequence.

    A read names the step whose prediction it was (``by``); a fact predicted to be unknown afterwards has no record to
    read, and is that of the last step that predicted it. The goal is the one the last step's row was asked with, on
    the facts of the whole sequence."""
    considered = [item for one in search.get("passes") or () for item in one.get("considered") or ()]
    by_id = {item["id"]: item for item in considered if item.get("id")}
    steps = [by_id.get(step.get("id")) for step in (search.get("chosen") or {}).get("steps") or ()]
    if None in steps:
        return None
    observed = {(item["skill"], item["key"]): {part.get("name"): part.get("status") for part in item.get("conditions") or ()} for item in considered if item.get("key") and not item.get("after")}
    place_of = {item["id"]: place for place, item in enumerate(steps)}
    predicted: dict[str, int] = {}  # a fact -> the last step so far that predicted it
    found: list[tuple[int, str, str]] = []

    def note(reads: Iterable[Mapping[str, Any]], what: str) -> None:
        for read in reads:
            place = place_of.get(read.get("by")) if read.get("source") == "predicted" else predicted.get(str(read.get("fact"))) if read.get("source") == "unknown" else None
            if place is not None:
                found.append((place, str(read.get("fact")), what))

    for place, item in enumerate(steps):
        now = observed.get((item["skill"], item["key"]))
        for part in item.get("conditions") or ():
            note(part.get("reads") or (), DID_NOT_HOLD if part.get("status") != "holds" else (NOT_TOLD if _not_all_listed(search) else NOT_ASKED) if now is None
                 else ALREADY if now.get(part.get("name")) == "holds" else ONLY_WITH_IT)
        predicted.update(dict.fromkeys(item.get("predicted") or (), place))
    if steps:
        note((steps[-1].get("goal") or {}).get("reads") or (), GOAL)
    return steps, found


def read_of(search: Mapping[str, Any], effects: Mapping[str, Sequence[str]], tied: Mapping[tuple[str, Any, str], str]) -> dict[tuple[str, str], list[str]]:
    """``(skill, effect)`` -> what was read of its prediction in the chosen sequence (:data:`ONLY_WITH_IT` and the others, each
    once); no entry where no step of the sequence has its prediction. ``effects``: skill -> all its effects, of the task's own skills; ``tied``: :func:`ties_of`."""
    followed = reads_of(search)
    if followed is None:
        return {(skill, name): [NOT_TOLD] for skill in {step.get("skill") for step in search["chosen"]["steps"]} for name in effects.get(skill, ())}
    steps, reads = followed
    found: dict[tuple[str, str], set[str]] = {}
    for place, item in enumerate(steps):
        names = [name for name in effects.get(item["skill"], ()) if not _raised(item, name)]  # none: a skill of the library
        what: dict[str, set[str]] = {name: set() for name in names}
        for at, fact, read in reads:
            if at != place:
                continue
            name = names[0] if len(names) == 1 else tied.get((item["skill"], item["key"], fact))
            if name in what:
                what[name].add(read)
            else:  # which of the skill's effects predicted it is not on record
                for each in what.values():
                    each.add(NOT_TOLD)
        for name, kept in what.items():
            found.setdefault((item["skill"], name), set()).update(kept)
    return {place: sorted(kept or {NEITHER}) for place, kept in found.items()}


# ------------------------------------------------------------------------------------------------ changed a decision
@dataclasses.dataclass
class _Search:
    """One recorded search, the one a step was taken from or the run ended with, with what was measured of its conditions."""

    run: Ran
    state: plan_replay.State | None
    claims: dict[str, dict[str, Any]]  # the conditions it evaluated
    why: str | None = None  # why nothing can be said of it without one


def _open(answer: Mapping[str, Any] | None) -> str | None:
    """Why an answer of the replay decides nothing; None when it decides."""
    if answer is None:
        return "no answer"
    for key in ("error", "tools_asked", "facts_not_on_record", "memory_not_on_record", "module_values"):
        if answer.get(key):
            return key
    return None if answer["answer"] in (plan_replay.FOUND, plan_replay.NONE) else "undecided"


def _asked(run: Ran, model: Mapping[str, Any], states: Sequence[plan_replay.State], tools: Sequence[str], replay: Callable[..., list[dict[str, Any]]]) -> list[dict[str, Any] | None]:
    """The searches of a group made again with ``model``, one answer a state; None for one that gave none. States are asked
    together, and one by one when that failed: a search that reaches a limit takes no other with it."""
    settings, answers = run.settings(), []
    asked = {"tools": [(name, "public", "public") for name in tools], "bounds": Bounds.from_mapping(settings["bounds"]), "ordering": str(settings["ordering"]),
             "policy": SearchPolicy.from_mapping(settings.get("search_policy"))}
    text = json.dumps(model)
    for start in range(0, len(states), plan_replay.MAX_STATES):
        part = list(states[start:start + plan_replay.MAX_STATES])
        try:
            answers += replay(run.program, text, part, **asked)
        except Exception:  # noqa: BLE001 - what a replay does not answer is undecided, and never ends a round
            for state in part:
                try:
                    answers += replay(run.program, text, [state], **asked) if len(part) > 1 else [None]
                except Exception:  # noqa: BLE001 - as above
                    answers.append(None)
    return answers


def measure(runs: Sequence[Ran], *, tools: Sequence[str], replay: Callable[..., list[dict[str, Any]]] = plan_replay.replay) -> dict[str, list[dict[str, Any]]]:
    """Of each run, one record a search: ``{"steps", "whole", "why", "claims": {claim: counts}}`` (:func:`evaluated`), and with
    the counts of a condition ``without`` and ``why``: the search made again without it. Runs of one program with one
    declaration are asked together; a search that evaluated no condition is not made again."""
    groups: dict[str, list[_Search]] = {}
    found: dict[str, list[dict[str, Any]]] = {run.name: [] for run in runs}
    made: dict[str, list[_Search]] = {run.name: [] for run in runs}
    for run in runs:
        group = groups.setdefault(json.dumps([run.program, run.model, run.settings()], sort_keys=True, default=str), [])
        claims, tied = [f"{skill}/{kind}/{name}" for skill, kind, name, _element in names_of(run.declared)], ties_of(run.rows)
        states = {len(state.history): state for state in plan_replay.states_of(run.name, run.rows)}
        for count, row in recorded_searches(run.rows).items():
            shown, state = evaluated(row, claims, tied), states.get(count)
            search = _Search(run, state, {claim: one for claim, one in shown.items() if claim.split("/")[1] == "condition"}, why=None if state is not None else "the facts are not on record")
            if state is not None and search.claims:
                group.append(search)
            made[run.name].append(search)
            found[run.name].append({"steps": count, "whole": not _not_all_listed(row), "why": None, "claims": shown})
    for group in groups.values():
        if not group:
            continue
        run = group[0].run
        for search, answer in zip(group, _asked(run, run.model, [item.state for item in group], tools, replay), strict=True):
            search.why = _open(answer) or (None if answer["as_recorded"] else "not as recorded")
        for claim in dict.fromkeys(claim for search in group for claim in search.claims):
            those = [search for search in group if claim in search.claims and search.why is None]
            for search, answer in zip(those, _asked(run, without(run.model, claim), [item.state for item in those], tools, replay), strict=True):
                why = _open(answer)
                search.claims[claim].update({"without": UNDECIDED, "why": why} if why else {"without": SAME if answer["as_recorded"] else CHANGED, "why": None})
    for name, searches in made.items():
        for item, search in zip(found[name], searches, strict=True):
            item["why"] = search.why
            for one in search.claims.values():
                one.setdefault("without", UNDECIDED)
                one.setdefault("why", search.why)
    return found


# ------------------------------------------------------------------------------------------------ the host's step
def runs_of(cur: Any, task: str) -> list[str]:
    """The runs of ``task`` the view reads, in the order they ran: valid runs of the task's own program that belong to no gate
    and no other experiment, less those of a confirmation set and those from a start a gate holds back. ``tools._runs``
    lists each of them, with its start."""
    hidden, held = cur.hidden_runs(), cur.hidden_starts()
    found = [(str(info.get("at")), name) for name, info in cur.store.ingested().items()
             if info.get("task") == task and info.get("valid") and info.get("program_role") in OWN_ROLES and info.get("experiment") is None and info.get("set") is None
             and name not in hidden and (task, str(info.get("start"))) not in held]
    return [name for _at, name in sorted(found)]


def _path(cur: Any, task: str) -> Path:
    from friday_one.curation.store import slug

    return Path(cur.directory or Path(cur.store.dir) / "curation") / FILE.format(slug(task))


def measured(cur: Any, task: str) -> dict[str, Any]:
    from friday_one.curation.store import _read_json

    return _read_json(_path(cur, task), None) or {"version": None, "versions": {}, "runs": {}}


def refresh(cur: Any, *, run_root: Path | str, tools_of: Callable[[str], Sequence[str]], sessions: Mapping[str, Mapping[str, Any]],
            replay: Callable[..., list[dict[str, Any]]] = plan_replay.replay) -> dict[str, Any]:
    """What the host does before a session opens: the runs of every offered task that were not measured yet are, and the claims
    of the program the Curator reads of it are put as units. ``sessions``: task -> the bundle of that program
    (``session_dir``, ``bundle_hash``); one of another program is not used: its runs and its code are not those of the claims
    put (a copy that became the task's program, beside the session of the program its Actor wrote). Returns counts by task,
    for the host's log."""
    from friday_one.channel import Refusal
    from friday_one.curation.store import _write_json

    counts: dict[str, Any] = {}
    for task in cur.store.tasks():
        try:
            if not cur.offered(task):
                continue
            frozen = cur.program(task, reading=True)
        except Refusal:
            continue
        model = frozen.model()
        if not model or cur.store.units_record(task) is None:
            continue
        kept, bundle, those = measured(cur, task), sessions.get(task) or {}, runs_of(cur, task)
        if bundle.get("bundle_hash") != frozen.bundle:
            bundle = {}  # a session of another program says nothing of this one
        new, unread = [], []
        for name in those:
            if name in kept["runs"]:
                continue
            try:
                run = read(run_root, name, task)
            except (OSError, ValueError, KeyError, StopIteration) as error:
                run = None
                kept["runs"][name] = {"version": None, "unread": f"{type(error).__name__}: {error}"[:300], "searches": []}
            if run is None:
                unread.append(name)
                kept["runs"].setdefault(name, {"version": None, "unread": "no planner, or what ran is not on record", "searches": []})
                continue
            new.append(run)
        for name, searches in measure(new, tools=tools_of(task), replay=replay).items():
            run = next(item for item in new if item.name == name)
            kept["runs"][name] = {"version": run.version, "searches": searches}
            kept["versions"].setdefault(run.version, identities(run.program, run.whole, run.declared))
        kept["version"] = version_of(bundle.get("session_dir"), frozen.bundle)
        kept["versions"].setdefault(kept["version"], identities(*_as_assembled(frozen, bundle.get("session_dir")), model))
        _write_json(_path(cur, task), kept)
        claims = _units(cur, task, model, kept, those)
        cur.store.put_units(task, claims, program=frozen.bundle, folder="claims")
        shown = [one for run in new for item in kept["runs"][run.name]["searches"] for one in item["claims"].values()]
        cells = [one["without"] for one in shown if "without" in one]
        counts[task] = {"claims": len(claims), "runs": len(new), "unread": len(unread), "searches": sum(len(kept["runs"][run.name]["searches"]) for run in new),
                        "without": {what: cells.count(what) for what in (CHANGED, SAME, UNDECIDED)}, "read": dict(Counter(what for one in shown for what in one.get("read") or ()))}
    return counts


def _units(cur: Any, task: str, model: Mapping[str, Any], kept: Mapping[str, Any], those: Sequence[str]) -> list[dict[str, Any]]:
    """The claims of a program as the store keeps units: ``lines`` and ``interface`` are those of its function, ``executed_in`` the
    runs of these files (of ``those``, :func:`runs_of`) in which the planner evaluated it."""
    functions = {unit["name"]: unit for unit in cur.store.units(task) if unit["kind"] == "function"}
    units = []
    for skill, kind, name, element in names_of(model):
        claim, function = f"{skill}/{kind}/{name}", element.get(PARTS[kind][1])
        unit = functions.get(function) or {}
        units.append({"ref": f"{task}:{claim}", "task": task, "kind": kind, "name": claim, "skill": skill, "function": function, "lines": int(unit.get("lines") or 0),
                      "interface": dict(unit.get("interface") or {}), "source_sha256": kept["versions"][kept["version"]][claim],
                      "executed_in": sorted({run for run, _item in _of(kept, those, claim, kept["version"])}), "disposition": None})
    return units


# ------------------------------------------------------------------------------------------------ the two columns
def _of(kept: Mapping[str, Any], those: Sequence[str], claim: str, version: str | None) -> list[tuple[str, Mapping[str, Any]]]:
    """``(run, search)`` of every measured search of a version that evaluated the claim, of the runs the view reads now (``those``)."""
    runs = kept["runs"]
    return [(name, item) for name in those if runs.get(name, {}).get("version") == version for item in runs[name]["searches"] if claim in item["claims"]]


def _of_them(count: int, one: str, more: str) -> str:
    return f"{count} {one if count == 1 else more}"


def columns(claim: str, found: Sequence[tuple[str, Mapping[str, Any]]]) -> dict[str, str]:
    """The two columns of a claim over these searches, as an answer writes them."""
    counts = [item["claims"][claim] for _run, item in found]
    kind = claim.split("/")[1]
    second = COLUMN[kind][0]
    if not found:
        return {"evaluated": "at 0 searches", second: "at 0 searches"}

    def total(*keys: str) -> str:
        return ", ".join(f"{key.replace('_', ' ')} {sum(int(one[key]) for one in counts)}" for key in keys)

    said = total("holds", "fails", "unknown") if kind == "condition" else total("predicted", "not_predicted")
    evaluated = f"at {_of_them(len(found), 'search', 'searches')} of {_of_them(len({run for run, _item in found}), 'run', 'runs')}: {said}" + ("" if all(item["whole"] for _run, item in found) else "; not every candidate is on record")
    if kind == "condition":
        cells = [one["without"] for one in counts]
        return {"evaluated": evaluated, second: ", ".join(f"{what} {cells.count(what)}" for what in (CHANGED, SAME, UNDECIDED))}
    return {"evaluated": evaluated, second: _read_told([one["read"] for one in counts if one["read"] is not None])}


def _read_told(reads: Sequence[Sequence[str]]) -> str:
    """What was read of an effect's prediction, over the searches whose chosen sequence has it; a search may stand under several."""
    if not reads:
        return "at 0 searches"
    of = {what: sum(what in one for one in reads) for what in (ONLY_WITH_IT, ALREADY, NOT_ASKED, GOAL, NEITHER, DID_NOT_HOLD, NOT_TOLD)}
    return (f"at {_of_them(len(reads), 'search', 'searches')}: a condition of a later step that read it held on what was predicted and not on what was observed {of[ONLY_WITH_IT]}, "
            f"on what was observed already {of[ALREADY]}, was not asked on it {of[NOT_ASKED]}; the goal check read it {of[GOAL]}; neither read it {of[NEITHER]}"
            + (f"; a condition of a later step read it and did not hold {of[DID_NOT_HOLD]}" if of[DID_NOT_HOLD] else "") + (f"; what was read of it is not on record {of[NOT_TOLD]}" if of[NOT_TOLD] else ""))


def lines(cur: Any, task: str) -> dict[str, dict[str, str]]:
    """Skill -> its claims in the order of the declaration, each with its line (``units``): the runs of the files the task's program is."""
    kept, those, found = measured(cur, task), runs_of(cur, task), {}
    for unit in cur.store.claims(task):
        cells = columns(unit["name"], _of(kept, those, unit["name"], kept["version"]))
        disposed = unit.get("disposition")
        found.setdefault(unit["skill"], {})[unit["name"].split("/", 1)[1]] = (
            f"evaluated {cells['evaluated']} | {COLUMN[unit['kind']][1]}{cells[COLUMN[unit['kind']][0]]}" + (f" | {disposed['what']} {disposed.get('ref') or ''}".rstrip() if disposed else ""))
    return found


def source(cur: Any, unit: Mapping[str, Any]) -> str:
    """What ``show`` gives of a claim: its element of the declaration, without the records the host wrote into it, and its function."""
    from friday_one.curation.tools import _function_source

    frozen = cur.program(unit["task"], reading=True)
    element = next(item for skill, kind, name, item in names_of(frozen.model() or {}) if f"{skill}/{kind}/{name}" == unit["name"])
    said = {key: value for key, value in element.items() if key not in ("support", "counterexamples")}
    return "# its element of the declaration:\n# " + json.dumps(said, ensure_ascii=False) + "\n\n" + (_function_source(frozen.program, str(unit["function"])) or "")


def history(cur: Any, args: Mapping[str, Any]) -> dict[str, Any]:
    """The tool: one claim over the versions of its task's program in which it stood, in the order of their first run."""
    from friday_one.curation.tools import _refuse

    unit = cur.unit(str(args["ref"]))
    if unit["kind"] not in PARTS:
        raise _refuse(told.HISTORY_OF, spent=False)
    task, claim = unit["task"], unit["name"]
    kept, those, order = measured(cur, task), runs_of(cur, task), {}
    for name in those:
        version = kept["runs"].get(name, {}).get("version")
        if version is not None:
            order.setdefault(version, []).append(name)
    rows = []
    for number, (version, runs) in enumerate(order.items(), 1):
        was = kept["versions"][version].get(claim)
        if was is None:
            continue
        joined = THE_UNIT if version == kept["version"] else BY_NAME if was == unit["source_sha256"] else BY_NAME_ONLY
        rows.append({"version": number, "joined": joined, "runs": runs, **columns(claim, _of(kept, those, claim, version))})
    return {"unit": unit["ref"], "versions_on_record": len(order), "versions": rows, "notes": [told.NOT_EXECUTED, told.TWO_VERSIONS], **cur.unaccepted_note(task)}


SCHEMA = {"type": "object", "properties": {"ref": {"type": "string"}}, "required": ["ref"]}


def curator_tools(cur: Any) -> list[tuple[str, str, dict[str, Any], Callable[[Any, Mapping[str, Any]], Any], bool]]:
    """The tool this option adds to the Curator's, in the format of ``curation.tools.TOOLS``; none under ``none``."""
    return [(TOOL, told.tool_description(TOOL, "", cur.options), SCHEMA, history, True)] if on(cur) else []


def refuse_claims(cur: Any, tool: str, *refs: Any) -> None:
    """A likeness, a difference or a lift is asked of code: a tool that answers one takes no claim."""
    from friday_one.curation.tools import _refuse

    if on(cur) and any(is_claim(ref) for ref in refs if ref):
        raise _refuse(told.NO_CLAIM_LIFTED if tool == "lift" else told.NO_CLAIM.format(tool=tool), spent=False)
