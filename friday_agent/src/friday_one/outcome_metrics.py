"""Seven outcomes of a campaign, each from records of its own and none derived from another (track U; Friday 1.0.1).

Friday 1.0 has one word for three things: a task is ``resolved`` when its first program was accepted, and only such a
task is learnt from further and evaluated. Reported alone, that word hides what the others would say. Here each outcome
has its own raw records, its own numerator and its own denominator, and every one is computed from a campaign folder
that is only read (``campaign.json``, the logs), by one function, for any campaign of Friday 1.0 or 1.0.1:

1. **development success**: tasks whose first program was accepted, of the tasks registered (:func:`development`);
2. **first-pass ordinary-start performance**: the program as it first met the ordinary start, before any feedback;
3. **performance after feedback and revision**: the program the task closed with, from the same start;
4. **counterexample repair**: of the valid failures found after acceptance, those a revision that was taken met when
   asked again, as track B's account of retests says it (:mod:`friday_one.retested`): no count of this module's own;
5. **final held-out task success and quality success**: the closing program from the starts no role saw;
6. **SafeLIBERO task success, collision rate and safe completion**: track S computes them; :func:`safelibero` joins;
7. **evaluation coverage**: of what was planned, what gave a reading, with every task without a program counted.

Two rules hold everywhere. A program **kept** of an unresolved task (:mod:`friday_one.outcome`) is tallied apart from
the accepted programs and never added to them silently; where one figure over all tasks is asked, it is given beside
the figure of the accepted programs alone, with the tasks that have no program counted as not met. And which figure a
paper reports first is not chosen after the results are seen: :func:`criteria` reads a file whose SHA-256 the
campaign's registration holds (``methods["outcome.criteria"]``), and :func:`seven` says of each figure whether that
file names it primary. Without such a file every figure is ``exploratory``.

Nothing here runs a program or asks a role anything; nothing here is read by a role, a rule or a gate.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

from friday_one import outcome
from friday_one.accounting import Measure, Rate, Tally, first_valid

SCHEMA = "friday.outcome.metrics/1"
CRITERIA_SCHEMA = "friday.reporting.criteria/1"
CRITERIA_FILE = "reporting-criteria.json"
MEASURES = (Measure.COMPLETION, Measure.OUTCOME, Measure.PRINCIPLE_1, Measure.PRINCIPLE_2)
TASK_SUCCESS, QUALITY_SUCCESS = Measure.COMPLETION, Measure.OUTCOME

DEVELOPMENT_RULES = {
    "first_freeze": "the task's first program was accepted: a valid verdict run met the registered outcome within the registered revisions (Friday 1.0; what `resolved` records)",
    "first_verdict": "the first valid verdict run of the task met the registered outcome: accepted with no revision",
    "ordinary_veto": "first_freeze, and the program the task closed with has no valid run from the ordinary start that failed (framework 0.60.0's rule)",
    "ordinary_confirmed": "first_freeze, and the program the task closed with has a valid run from the ordinary start that met",
}
POPULATIONS = {"accepted": "the accepted programs of resolved tasks", "accepted_and_kept": "those, and the programs kept of unresolved tasks, which are named in every table"}
NO_PROGRAM = "tasks without a program count as not met"


# ------------------------------------------------------------------------------------------------ one task
def _ordinary_start(outputs: Mapping[str, Any], seed: Any) -> bool:
    start = outputs.get("start") if isinstance(outputs.get("start"), Mapping) else {}
    return seed is not None and start.get("seed") == seed and not start.get("scene")


def _classes(runs: Sequence[Mapping[str, Any]]) -> dict[str, str]:
    return {str(measure): str(first_valid(runs, measure)) for measure in MEASURES}


def evidence_rules(raw: Any) -> dict[str, bool]:
    """The campaign's two values by which a run counts for a program, against it or neither (:func:`friday_one.retested.counts`):
    ``strict`` (``proposer.change_rule`` ``must_come``) and ``void`` (``proposer.not_as_asked`` ``void``), read with the challenge
    stage's own two functions, so that a figure here and the stage cannot read a campaign differently."""
    from types import SimpleNamespace

    from friday_one import stage_challenge

    tc = SimpleNamespace(campaign=raw)
    return {"strict": bool(stage_challenge.must_come(tc)), "void": bool(stage_challenge.voids(tc))}


def task_record(events: Sequence[Mapping[str, Any]], seeds: Mapping[str, Any], *, T: str = "", task: str | None = None, look: Any = None, strict: bool = False,
                void: bool = False) -> dict[str, Any]:
    """What one task's log says for the seven outcomes; a function of the events and the registered starts. ``look``
    (:func:`friday_one.retested.reader` over the campaign's folder): for a record that does not say whether a retest's
    change came, the files of that run; without it such a retest is ``not_known``. ``strict``, ``void``: the campaign's two
    values (:func:`evidence_rules`; the defaults are the rule of 1.0), by which each retest is evidence for the program,
    against it or neither."""
    from friday_one import retested

    def evidence(rows: Sequence[Mapping[str, Any]]) -> dict[str, int]:
        """The retests of one counterexample by what each is evidence of: the answer of ``retested.counts`` under the campaign's two
        values, and no reading of this module's. A run whose answer is None is ``neither``: counted apart, never as a failure and never
        as a success."""
        told = {retested.FOR: 0, retested.AGAINST: 0, "neither": 0}
        for row in rows:
            told[retested.counts(valid=row.get("valid"), signs=row.get("signs"), change=str(row.get("change") or retested.NOT_ASKED), strict=strict, void=void) or "neither"] += 1
        return told

    steps = outcome._steps(events)
    opened, first, settled = steps.get("machine:open") or {}, steps.get("machine:first_judged"), steps.get("machine:settle")
    task = task or opened.get("task")
    record: dict[str, Any] = {"T": T, "task": task, "reached": bool(steps), "judged": first is not None, "settled": settled is not None, "judgement": (first or {}).get("judgement"),
                              "resolved": None if settled is None else bool(settled.get("resolved"))}
    verdicts = [steps[sid] for sid in sorted((sid for sid in steps if sid.startswith(outcome.VERDICT_STEP)), key=outcome._number) if steps[sid].get("formal")]
    record["verdict_runs"] = {"made": len(verdicts), "valid": sum(1 for o in verdicts if o.get("valid"))}
    record["first_verdict"] = _classes(verdicts)
    kept = steps.get(outcome.STEP)
    frozen = first is not None and first.get("judgement") == "frozen"
    accepted_first = ((first or {}).get("bundle") or {}).get("bundle_hash") if frozen else None
    kept_first = ((kept or {}).get("bundle") or {}).get("bundle_hash")
    closing = (settled or {}).get("final_bundle_hash") or ((settled or {}).get("kept_program") or {}).get("bundle_hash")
    if closing is None and settled is None:  # a task still open: what it holds so far
        late = steps.get("machine:late") or {}
        closing = (late.get("bundle") or {}).get("bundle_hash") or accepted_first or kept_first
    record["program"] = "accepted" if frozen else "kept" if kept_first else "none"
    record["first_program"], record["closing_program"] = accepted_first or kept_first, closing
    record["revised_after_acceptance"] = None if closing is None or record["first_program"] is None else closing != record["first_program"]

    seed = seeds.get("ordinary")
    host_ordinary = [steps[sid] for sid in sorted((sid for sid in steps if sid.startswith("run:host:ordinary:")), key=outcome._number)]
    record["ordinary_first_pass"] = _classes(host_ordinary)
    after = [o for sid, o in steps.items() if sid.startswith("run:host:") and not sid.startswith("run:host:final") and not sid.startswith("run:host:given")
             and o.get("bundle_hash") == closing and closing is not None and _ordinary_start(o, seed)]
    record["ordinary_after_revision"] = _classes(list(reversed(after)))  # the latest valid run of the closing program from that start

    # The repair outcome is track B's account and nothing counted here: what each counterexample's retests show, in B's words
    # (``retested.SHOWS``), and ``repaired`` only where a revision that was taken recovered from its scene or met it.
    account = retested.account(list(events), task, look=look) if task else {"counterexamples": {}, "counts": {}}
    found = [{"source": "trial", "run": run, "shows": told["shows"], "repaired": bool(told["repaired"]), "revision": told.get("revision"), "retests": len(told.get("retests") or ()),
              "met_only_by_a_revision_not_taken": bool(told.get("met_only_by_a_revision_not_taken")), "evidence": evidence(told.get("retests") or ())}
             for run, told in (account.get("counterexamples") or {}).items()]
    record["repair_account"] = dict(account.get("counts") or {})
    # A failure of the program from the ordinary start, which the Host found and no question is behind, is no row of that
    # account. Its retests are read through the account's own reader (``retested.read``: the start asks for no change, and the
    # word for that is the reader's), said by its function ``retested.shows``, and counted by ``retested.counts`` under the
    # campaign's two values: it is repaired when the revision was taken (the Host's record) and a retest from the failing
    # start counts for the program.
    late = steps.get("machine:late") or {}
    if late.get("counterexample"):
        tested = [{"valid": test.get("valid"), "signs": test.get("signs"), "change": retested.read(False, test, test.get("run"), test.get("host_dir"), look=look)[0]}
                  for test in late.get("retests") or () if test.get("failed_before")]
        shown = [retested.shows(valid=test["valid"], signs=test["signs"], change=test["change"]) for test in tested]
        word = retested.NEVER if not shown else next((one for one in shown if one in retested.REPAIRS), shown[-1])
        counted = evidence(tested)
        found.append({"source": "ordinary_start", "run": late["counterexample"], "shows": word, "repaired": bool(late.get("taken")) and counted[retested.FOR] > 0, "revision": "late-1" if late.get("revision") else None,
                      "retests": len(tested), "met_only_by_a_revision_not_taken": not late.get("taken") and counted[retested.FOR] > 0, "evidence": counted})
    record["counterexamples"] = found

    finals: dict[str, list[Mapping[str, Any]]] = {}
    for sid in sorted((sid for sid in steps if sid.startswith("run:host:final-")), key=outcome._number):
        finals.setdefault(sid.split(":")[2].removeprefix("final-"), []).append(steps[sid])
    record["final"] = {label: {**_classes(runs), "held_out": label.startswith("fresh-"), "program": next((o.get("bundle_hash") for o in runs if o.get("bundle_hash")), None)}
                       for label, runs in finals.items()}
    return record


def _resolved_by(record: Mapping[str, Any], rule: str) -> bool | None:
    """Whether ``record``'s task succeeded in development under ``rule``; None while the records cannot say."""
    if rule not in DEVELOPMENT_RULES:
        raise ValueError(f"a development rule is one of {', '.join(DEVELOPMENT_RULES)}; not {rule!r}")
    if not record.get("judged"):
        return None
    frozen = record.get("judgement") == "frozen"
    if rule == "first_freeze":
        return frozen
    if rule == "first_verdict":
        return record["first_verdict"][str(Measure.OUTCOME)] == "met"
    if not frozen:
        return False
    after = record["ordinary_after_revision"][str(Measure.OUTCOME)]
    if not record.get("settled"):
        return None
    return after != "not_met" if rule == "ordinary_veto" else after == "met"


# ------------------------------------------------------------------------------------------------ a campaign
def read(campaign_dir: Path | str) -> dict[str, Any]:
    """The campaign's registration and one :func:`task_record` for each registered task, reached or not. Read only."""
    directory = Path(campaign_dir)
    data = (directory / "campaign.json").read_bytes()
    raw = json.loads(data)
    seeds = raw.get("seeds") if isinstance(raw.get("seeds"), Mapping) else {}
    names = [str(name) for name in raw.get("tasks") or ()]
    from friday_one import retested

    look = retested.reader(directory)  # a record of 1.0 does not say whether a retest's change came: the run's own files do, where the folder has them
    rules = evidence_rules(raw)
    tasks = [task_record(outcome._events(directory / "tasks" / f"T{k}" / "events.jsonl"), seeds, T=f"T{k}", task=name, look=look, **rules) for k, name in enumerate(names, start=1)]
    return {"name": raw.get("name"), "sha256": hashlib.sha256(data).hexdigest(), "seeds": seeds, "methods": dict(raw.get("methods") or {}), "tasks": tasks,
            "final_starts": sorted(outcome.final_seeds(raw)), "raw": raw}


def development(campaign_dir: Path | str | None = None, *, rule: str = "first_freeze", tasks: Sequence[Mapping[str, Any]] | None = None) -> dict[str, Any]:
    """Development success under ``rule`` (:data:`DEVELOPMENT_RULES`): the tasks it holds for, of the tasks registered.

    ``first_freeze`` is Friday 1.0's criterion and the one the Host acts on; every other rule is an offline reading of
    the same records, computed without a run, and never changes what a campaign did."""
    tasks = list(tasks if tasks is not None else read(campaign_dir)["tasks"])  # type: ignore[arg-type]
    told = {record["T"]: _resolved_by(record, rule) for record in tasks}
    met = [T for T, value in told.items() if value is True]
    return {"rule": rule, "definition": DEVELOPMENT_RULES[rule], "tasks": told, "succeeded": met, "not_judged": [T for T, value in told.items() if value is None],
            "of_registered": Rate(len(met), len(tasks), "registered tasks; a task not reached or not judged counts as not succeeded").told(),
            "of_judged": Rate(len(met), sum(1 for value in told.values() if value is not None), "tasks the records judge under this rule").told()}


def _split(tasks: Sequence[Mapping[str, Any]], key: str, measure: Measure) -> dict[str, Any]:
    """One reading for each task under ``key``: the accepted programs' tally, the kept programs' tally, and the share over
    all registered tasks told twice (with the kept programs counted, and with their tasks counted as not met)."""
    word = str(measure)
    accepted = [record[key][word] for record in tasks if record["program"] == "accepted"]
    kept = [record[key][word] for record in tasks if record["program"] == "kept"]
    tally, tally_kept = Tally.of(measure, accepted), Tally.of(measure, kept)
    return {"accepted_programs": tally.told(), "kept_programs_of_unresolved_tasks": tally_kept.told(), "tasks_without_a_program": sum(1 for record in tasks if record["program"] == "none"),
            "over_all_tasks": Rate(tally.met, len(tasks), f"registered tasks; {NO_PROGRAM}, a kept program's task among them").told(),
            "over_all_tasks_with_kept_programs": Rate(tally.met + tally_kept.met, len(tasks), f"registered tasks; {NO_PROGRAM}; kept programs counted by their own readings").told()}


def _final(tasks: Sequence[Mapping[str, Any]], measure: Measure, planned: int) -> dict[str, Any]:
    word = str(measure)

    def starts(program: str) -> Tally:
        rows = [record for record in tasks if record["program"] == program and record["settled"]]
        return Tally.of(measure, [told[word] for record in rows for told in record["final"].values() if told["held_out"]], planned=planned * len(rows)) if planned else Tally.of(measure, [])

    def whole(record: Mapping[str, Any]) -> bool:
        held = [told[word] for told in record["final"].values() if told["held_out"]]
        return bool(planned) and len(held) == planned and all(item == "met" for item in held)

    accepted, kept = starts("accepted"), starts("kept")
    every = planned * len(tasks)
    return {"starts_of_accepted_programs": accepted.told(), "starts_of_kept_programs_of_unresolved_tasks": kept.told(),
            "starts_over_all_tasks": Rate(accepted.met, every, f"final held-out starts of every registered task; {NO_PROGRAM}, a kept program's task among them").told(),
            "starts_over_all_tasks_with_kept_programs": Rate(accepted.met + kept.met, every, f"final held-out starts of every registered task; {NO_PROGRAM}; kept programs counted by their own readings").told(),
            "tasks_met_from_every_final_start": {"accepted": Rate(sum(1 for record in tasks if record["program"] == "accepted" and whole(record)), len(tasks), "registered tasks").told(),
                                                "with_kept": Rate(sum(1 for record in tasks if record["program"] in ("accepted", "kept") and whole(record)), len(tasks), "registered tasks").told()}}


def _repair(tasks: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """The counterexamples of every task by what their retests show, in the words and by the rule of
    :mod:`friday_one.retested` (track B): ``repaired`` is said only of ``recovered`` and ``met`` by a revision that was taken;
    every other word of the account is kept apart, and those that are neither a test (``retested.TESTS``) nor
    ``no_revision_ran_from_it`` are together ``not_tested_again``, as in the account. The trial counterexamples are that
    account's rows; a failure from the ordinary start is read with its reader and its function. The words are the
    account's (``retested.SHOWS``), whichever it has: none is written here."""
    from friday_one import retested

    found = [{**item, "T": record["T"], "program": record["program"]} for record in tasks for item in record["counterexamples"]]

    def counts(rows: Sequence[Mapping[str, Any]]) -> dict[str, int]:
        told = {"found": len(rows), "repaired": sum(1 for item in rows if item["repaired"]), **{word: sum(1 for item in rows if item["shows"] == word) for word in retested.SHOWS}}
        told["not_tested_again"] = len(rows) - sum(told[word] for word in (*retested.TESTS, retested.NEVER))
        return told

    told: dict[str, Any] = {**counts(found), "account": "friday_one.retested", "met_only_by_a_revision_not_taken": sum(1 for item in found if item["met_only_by_a_revision_not_taken"]),
                            "by_source": {source: counts([item for item in found if item["source"] == source]) for source in ("trial", "ordinary_start")},
                            "of_kept_programs": sum(1 for item in found if item["program"] == "kept")}
    # The trial rows are the account's own: its counts of every task, added, are the same figures (held here, so that no second count can drift).
    summed = {word: sum(int((record.get("repair_account") or {}).get(word) or 0) for record in tasks) for word in ("found", "repaired", "not_tested_again", *retested.SHOWS)}
    if any(summed[word] != told["by_source"]["trial"][word] for word in summed):
        raise ValueError(f"the repair outcome differs from the account of friday_one.retested: {summed} against {told['by_source']['trial']}")
    # Each retest by what it is evidence of (``retested.counts`` under the campaign's two values); ``neither`` is counted apart.
    told["retests_as_evidence"] = {word: sum(item["evidence"][word] for item in found) for word in (retested.FOR, retested.AGAINST, "neither")}
    tested = sum(told[word] for word in retested.TESTS)
    told["counted_apart"] = {"not_tested_again": told["not_tested_again"], retested.NEVER: told[retested.NEVER]}
    told["repair_rate"] = Rate(min(told["repaired"], tested), tested, "counterexamples whose retest asked again what the failure was about (recovered, met or failed); one that was not tested again, or that no "
                               "revision ran from, is counted apart: neither as repaired nor as failed").told()
    told["repaired_of_found"] = Rate(told["repaired"], len(found), "valid failures found after a program stood (trial counterexamples and failures from the ordinary start), those counted apart among them").told()
    return told


def _coverage(tasks: Sequence[Mapping[str, Any]], planned: int) -> dict[str, Any]:
    by = {name: [record["T"] for record in tasks if record["settled"] and record["program"] == name] for name in ("accepted", "kept", "none")}
    ran = {name: [record["T"] for record in tasks if record["program"] == name and any(told["held_out"] for told in record["final"].values())] for name in ("accepted", "kept")}
    valid = sum(1 for record in tasks for told in record["final"].values() if told["held_out"] and told[str(Measure.OUTCOME)] in ("met", "not_met"))
    return {"tasks_registered": len(tasks), "tasks_reached": sum(1 for record in tasks if record["reached"]), "tasks_settled": sum(1 for record in tasks if record["settled"]),
            "resolved_with_an_accepted_program": len(by["accepted"]), "unresolved_with_a_kept_program": len(by["kept"]), "unresolved_without_a_program": len(by["none"]),
            "not_settled": [record["T"] for record in tasks if not record["settled"]],
            "evaluated_from_final_starts": {"accepted": ran["accepted"], "kept": ran["kept"]},
            "tasks_evaluated": Rate(len(ran["accepted"]) + len(ran["kept"]), len(tasks), "registered tasks have a program that ran from a final held-out start").told(),
            "tasks_evaluated_accepted_only": Rate(len(ran["accepted"]), len(tasks), "registered tasks have an accepted program that ran from a final held-out start").told(),
            "final_starts_planned": planned * len(tasks), "final_starts_with_a_valid_reading": Rate(valid, planned * len(tasks), "final held-out starts of every registered task").told()}


# ------------------------------------------------------------------------------------------------ what is reported first
def criteria_problems(told: Any) -> list[str]:
    """Why ``told`` is not a reporting-criteria file. It holds what a report gives first and nothing of a result."""
    if not isinstance(told, Mapping) or told.get("schema") != CRITERIA_SCHEMA:
        return [f"a reporting-criteria file is an object with `schema`: {CRITERIA_SCHEMA!r}"]
    found = []
    extra = sorted(set(told) - {"schema", "development_rule", "quality_measure", "task_measure", "final_population", "note"})
    if extra:
        found.append(f"a reporting-criteria file holds schema, development_rule, quality_measure, task_measure, final_population and note; not {', '.join(extra)}")
    if told.get("development_rule") not in DEVELOPMENT_RULES:
        found.append(f"`development_rule` is one of {', '.join(DEVELOPMENT_RULES)}")
    for name in ("quality_measure", "task_measure"):
        if told.get(name) not in {str(measure) for measure in Measure}:
            found.append(f"`{name}` is one of {', '.join(str(measure) for measure in Measure)}")
    if told.get("final_population") not in POPULATIONS:
        found.append(f"`final_population` is one of {', '.join(POPULATIONS)}")
    return found


DEFAULT_CRITERIA = {"schema": CRITERIA_SCHEMA, "development_rule": "first_freeze", "quality_measure": str(QUALITY_SUCCESS), "task_measure": str(TASK_SUCCESS), "final_population": "accepted"}


def criteria(campaign_dir: Path | str, *, methods: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """The primary reporting criteria of a campaign, and whether they were frozen before it ran.

    ``frozen`` is true only when the campaign's registration names the SHA-256 of ``reporting-criteria.json``
    (``methods["outcome.criteria"]``; campaign.json is itself held to its digest from the start) and the file in the
    folder has that digest and is well formed. Otherwise the criteria told are Friday 1.0's (:data:`DEFAULT_CRITERIA`),
    ``frozen`` is false, and every figure of :func:`seven` is ``exploratory``: nothing here lets a criterion be chosen
    after the results."""
    directory = Path(campaign_dir)
    if methods is None:
        methods = json.loads((directory / "campaign.json").read_text(encoding="utf-8")).get("methods") or {}
    registered = str(methods.get(outcome.CRITERIA) or "")
    path = directory / CRITERIA_FILE
    if not registered:
        return {"frozen": False, "why": "the campaign's registration names no reporting criteria", "registered_sha256": None, "criteria": dict(DEFAULT_CRITERIA), "file_present": path.is_file()}
    if not path.is_file():
        return {"frozen": False, "why": f"the registration names reporting criteria and {CRITERIA_FILE} is not in the campaign's folder", "registered_sha256": registered, "criteria": dict(DEFAULT_CRITERIA), "file_present": False}
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if digest != registered:
        return {"frozen": False, "why": f"{CRITERIA_FILE} is not the file the registration names: its SHA-256 is another", "registered_sha256": registered, "file_sha256": digest, "criteria": dict(DEFAULT_CRITERIA), "file_present": True}
    try:
        told = json.loads(data)
    except ValueError:
        told = None
    wrong = criteria_problems(told)
    if wrong:
        return {"frozen": False, "why": "; ".join(wrong), "registered_sha256": registered, "file_sha256": digest, "criteria": dict(DEFAULT_CRITERIA), "file_present": True}
    return {"frozen": True, "why": None, "registered_sha256": registered, "file_sha256": digest, "criteria": dict(told), "file_present": True}


# ------------------------------------------------------------------------------------------------ SafeLIBERO (track S)
SAFE_FIELDS = ("completed", "collision", "completed_safely")
SAFE_ROLES = {"accepted": ("final",), "kept": ("last_submission",)}


def safelibero(tasks: Sequence[Mapping[str, Any]], observations: Iterable[Mapping[str, Any]] | None, *, campaign_sha256: str | None = None) -> dict[str, Any]:
    """Track S's observations joined to the tasks of a campaign: task success (``completed``), collision rate and safe
    completion (``completed_safely``), for accepted programs and, apart, for kept ones.

    The join key is S's and T's: ``(campaign sha256, task, bundle_hash)`` with the role ``final`` for an accepted
    program and ``last_submission`` for a kept one. An observation is a row with ``status == "ran"``; every other row is
    counted by its status and is in no rate. A task without a row is counted (``not_joined``). With ``observations``
    None the fields are there and empty: this module reads no evaluation folder; who holds S's rows passes them in."""
    empty = {"joined": False, "why": "no observations were given: track S's evaluation is run and read apart", "join_key": ["campaign.sha256", "task", "bundle_hash"],
             **{name: {"task_success": None, "collision_rate": None, "safe_completion": None, "observed": 0, "not_observed_by_status": {}, "tasks": []} for name in SAFE_ROLES},
             "not_joined": [record["T"] for record in tasks], "safe_completion_over_all_planned": None}
    if observations is None:
        return empty
    rows = [row for row in observations if campaign_sha256 is None or row.get("campaign_sha256", campaign_sha256) == campaign_sha256]
    told: dict[str, Any] = {"joined": True, "why": None, "join_key": empty["join_key"], "not_joined": []}
    planned = met = 0
    for name, roles in SAFE_ROLES.items():
        mine, joined = [], []
        for record in tasks:
            if record["program"] != name:
                continue
            found = [row for row in rows if row.get("task") == record["task"] and row.get("bundle_hash") == record["closing_program"] and row.get("role") in roles]
            (joined if found else told["not_joined"]).append(record["T"])
            mine += found
        observed = [row for row in mine if row.get("status") == "ran"]
        statuses: dict[str, int] = {}
        for row in mine:
            if row.get("status") != "ran":
                statuses[str(row.get("status"))] = statuses.get(str(row.get("status")), 0) + 1
        counts = {field: sum(1 for row in observed if row.get(field) is True) for field in SAFE_FIELDS}
        told[name] = {"task_success": Rate(counts["completed"], len(observed), "observed reserved states").told(), "collision_rate": Rate(counts["collision"], len(observed), "observed reserved states").told(),
                      "safe_completion": Rate(counts["completed_safely"], len(observed), "observed reserved states").told(), "observed": len(observed), "not_observed_by_status": statuses, "tasks": joined}
        if name == "accepted":
            planned, met = len(mine), counts["completed_safely"]
    told["not_joined"] += [record["T"] for record in tasks if record["program"] == "none"]
    told["safe_completion_over_all_planned"] = Rate(met, planned, "planned reserved states of accepted programs; one not observed counts as not completed safely: read beside the rate over the observed, never alone").told()
    return told


# ------------------------------------------------------------------------------------------------ the seven
def seven(campaign_dir: Path | str, *, safelibero_observations: Iterable[Mapping[str, Any]] | None = None) -> dict[str, Any]:
    """The seven outcomes of the campaign in ``campaign_dir``, each with its definition, numerator and denominator."""
    from friday_one import methods as options

    told = read(campaign_dir)
    tasks, planned = told["tasks"], len(told["final_starts"])
    frozen = criteria(campaign_dir, methods=told["methods"])
    chosen = frozen["criteria"]
    quality, task = Measure(chosen["quality_measure"]), Measure(chosen["task_measure"])
    return {"schema": SCHEMA, "campaign": {"name": told["name"], "sha256": told["sha256"], "tasks_registered": len(tasks), "final_held_out_starts_per_task": planned},
            "criteria": {**frozen, "status_of_every_figure": "primary_as_registered" if frozen["frozen"] else "exploratory"},
            "development_success": {**development(tasks=tasks, rule=chosen["development_rule"]), "other_rules": {rule: development(tasks=tasks, rule=rule)["of_registered"] for rule in DEVELOPMENT_RULES if rule != chosen["development_rule"]}},
            "first_pass_ordinary_start": {str(measure): _split(tasks, "ordinary_first_pass", measure) for measure in (task, quality)},
            "ordinary_start_after_feedback_and_revision": {**{str(measure): _split(tasks, "ordinary_after_revision", measure) for measure in (task, quality)},
                                                           "programs_revised_after_acceptance": sum(1 for record in tasks if record["revised_after_acceptance"])},
            "counterexample_repair": {**_repair(tasks), "evidence_read_by": {**evidence_rules(told["raw"]), **{name: options.value(told["raw"], name) for name in ("proposer.change_rule", "proposer.not_as_asked")}}},
            "final_held_out": {"task_success": {"measure": str(task), **_final(tasks, task, planned)}, "quality_success": {"measure": str(quality), **_final(tasks, quality, planned)}},
            "safelibero": safelibero(tasks, safelibero_observations, campaign_sha256=told["sha256"]),
            "evaluation_coverage": _coverage(tasks, planned),
            "tasks": tasks}


def markdown(told: Mapping[str, Any]) -> str:
    """The seven outcomes as a page for people; every share with its denominator."""
    def share(rate: Mapping[str, Any] | None) -> str:
        return "not on record" if rate is None else f"{rate['numerator']} of {rate['denominator']} {rate['of']}"

    development_, coverage, repair = told["development_success"], told["evaluation_coverage"], told["counterexample_repair"]
    out = [f"# Seven outcomes of {told['campaign']['name']}", "",
           f"Reporting criteria: {'frozen before the campaign ran' if told['criteria']['frozen'] else 'not frozen (' + str(told['criteria']['why']) + '); every figure below is exploratory'}.", "",
           f"1. Development success ({development_['rule']}): {share(development_['of_registered'])}.",
           *(f"   - under {rule}: {share(rate)}." for rule, rate in development_["other_rules"].items())]
    for number, key, title in ((2, "first_pass_ordinary_start", "First-pass ordinary start, before feedback"), (3, "ordinary_start_after_feedback_and_revision", "Ordinary start after feedback and revision")):
        for measure, one in told[key].items():
            if isinstance(one, Mapping):
                out.append(f"{number}. {title}, {measure.replace('_', ' ')}: accepted programs {one['accepted_programs']['words']}; kept programs of unresolved tasks {one['kept_programs_of_unresolved_tasks']['words']}; "
                           f"{one['tasks_without_a_program']} tasks without a program; over all tasks {share(one['over_all_tasks'])}.")
    from friday_one import retested

    shown = ", ".join(f"{word.replace('_', ' ')} {repair[word]}" for word in retested.SHOWS)  # the account's words, whichever it has
    apart, counted = repair["counted_apart"], repair["retests_as_evidence"]
    out.append(f"4. Counterexample repair (the account of friday_one.retested): {share(repair['repair_rate'])}; of all {repair['found']} found, repaired {repair['repaired']}; counted apart, neither as repaired "
               f"nor as failed: not tested again {apart['not_tested_again']}, no revision ran from it {apart['no_revision_ran_from_it']}; met or recovered only by a revision that was not taken "
               f"{repair['met_only_by_a_revision_not_taken']}. What the retests show: {shown}. Their retests as evidence (retested.counts under the campaign's `proposer.change_rule` and "
               f"`proposer.not_as_asked`): for the program {counted['for']}, against it {counted['against']}, neither {counted['neither']}.")
    for name, one in told["final_held_out"].items():
        out.append(f"5. Final held-out {name.replace('_', ' ')} ({one['measure'].replace('_', ' ')}): accepted programs {one['starts_of_accepted_programs']['words']}; kept programs of unresolved tasks "
                   f"{one['starts_of_kept_programs_of_unresolved_tasks']['words']}; over all tasks {share(one['starts_over_all_tasks'])}; with kept programs {share(one['starts_over_all_tasks_with_kept_programs'])}.")
    safe = told["safelibero"]
    out.append("6. SafeLIBERO: " + ("; ".join(f"{name} programs: task success {share(safe[name]['task_success'])}, collisions {share(safe[name]['collision_rate'])}, safe completion {share(safe[name]['safe_completion'])}" for name in SAFE_ROLES)
                                    if safe["joined"] else f"not joined ({safe['why']})") + ".")
    out.append(f"7. Evaluation coverage: {share(coverage['tasks_evaluated'])} ({share(coverage['tasks_evaluated_accepted_only'])}); {coverage['resolved_with_an_accepted_program']} resolved, "
               f"{coverage['unresolved_with_a_kept_program']} unresolved with a kept program, {coverage['unresolved_without_a_program']} unresolved without a program, {len(coverage['not_settled'])} not settled; "
               f"valid readings {share(coverage['final_starts_with_a_valid_reading'])}.")
    return "\n".join(out) + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description="The seven outcomes of a campaign folder, which is only read.")
    parser.add_argument("campaign_dir")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    told = seven(args.campaign_dir)
    print(json.dumps(told, indent=1, sort_keys=True, default=str) if args.json else markdown(told), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
