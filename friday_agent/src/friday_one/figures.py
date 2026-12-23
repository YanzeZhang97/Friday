"""The figures of a campaign in the types of :mod:`friday_one.accounting`, and the 1.0 figures they correct, side by side.

:func:`build` reads what :class:`friday_one.campaign_report.Campaign` has read and the runs' small host records
(``evaluation.json``, ``handling.v<n>.json``). It gives:

* ``success``: the five kinds of success apart (initial program, practice-assisted, ordinary start, repair, final
  robustness), each a tally of planned evaluations by class for each measure it can be read on;
* ``quality``: every formal run by class and measure, and the principles among completed runs alone. Under evaluation
  version 11 a run that never brings its goal about can fail the first principle for that reason alone, so a principle's
  tally over all runs counts failures to finish as failures of handling;
* ``reuse``, ``replacement``: :mod:`friday_one.reuse_facts`;
* ``opportunities``: what became of each chance to abstract;
* ``registered_against_corrected``: each figure 1.0 printed that folded two questions, its value by the 1.0 rule, its
  corrected value, and why they differ. Nothing registered is rewritten.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from . import reuse_facts
from .accounting import OPPORTUNITY_OF, GateOutcome, Measure, Opportunity, ReuseKind, RunClass, SuccessKind, Tally, UseFact, collision_of, first_valid, run_class
from .retested import UNTESTED_AGAIN

FORMAL_CLASSES = ("verdict", "ordinary", "retest", "trial", "curator", "final")
MEASURES = tuple(Measure)
OUTCOME = Measure.OUTCOME
_OUTCOME_WORDS = {str(GateOutcome.AWAITING_CONFIRMATION): "working phase passed, confirmation not run"}


def _json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


# ------------------------------------------------------------------------------------------------ the runs, with what their records say
def measured(directory: Path, run: Mapping[str, Any], evaluation_version: Any) -> dict[str, Any]:
    """A run step's outputs, its verdict completed from the run's own host records: the goal at the end and at some step
    (``evaluation.json``) and whether a bystander was displaced. What the outputs say is never overwritten."""
    outputs = dict(run["outputs"])
    if not outputs.get("valid") or not run.get("name"):
        return outputs
    host = Path(directory) / "run-root" / "host_only" / str(run["name"])
    verdict = dict(outputs.get("verdict") or {})
    evaluation = _json(host / "evaluation.json") or {}
    if verdict.get("completed") is None and isinstance(evaluation.get("task_success"), bool):
        verdict["completed"] = evaluation["task_success"]
    if isinstance(evaluation.get("success_at_some_step"), bool):
        verdict["held_at_some_step"] = evaluation["success_at_some_step"]
    collision = collision_of(_json(host / f"handling.v{evaluation_version}.json"))
    if collision is not None:
        verdict["collision"] = collision
    outputs["verdict"] = verdict
    return outputs


def _tallies(classes: Mapping[Measure, Sequence[RunClass]], planned: int | None = None) -> dict[Measure, Tally]:
    return {measure: Tally.of(measure, told, planned=planned) for measure, told in classes.items()}


def _told(tallies: Mapping[Measure, Tally]) -> dict[str, Any]:
    return {str(measure): tally.told() for measure, tally in tallies.items()}


# ------------------------------------------------------------------------------------------------ one task
def of_task(item: Mapping[str, Any], runs: Sequence[Mapping[str, Any]], *, fresh: int, learning: Mapping[str, Any] | None) -> dict[str, Any]:
    """The classes of one task's successes, by kind and measure (``item``: the task's part of the report; ``runs``: its
    runs in order with :func:`measured` outputs)."""
    settled = item["times"]["settled"]
    of = {name: [run for run in runs if run["class"] == name] for name in ("practice", "verdict", "ordinary", "retest", "final")}
    told: dict[str, Any] = {}

    own = [run for run in runs if run["class"] in ("practice", "verdict")]
    ran = lambda run: (run["outputs"].get("run") or {}).get("bundle_hash_ran") or run["outputs"].get("bundle_hash")  # noqa: E731
    first = [run for run in own if ran(run) == ran(own[0])] if own else []
    told[SuccessKind.INITIAL_PROGRAM] = {measure: first_valid([run["outputs"] for run in first], measure) for measure in MEASURES}

    verdicts = [run["outputs"] for run in of["verdict"]]
    resolved = item["outcome"]["resolved_practice_assisted"]
    accepted = next((outputs for outputs in verdicts if outputs.get("judgement") == "frozen"), None)
    if resolved is None:
        assisted = {measure: RunClass.MISSING for measure in MEASURES}
    elif accepted is not None:
        assisted = {measure: run_class(accepted, measure) for measure in MEASURES}
        assisted[OUTCOME] = RunClass.MET if resolved else RunClass.NOT_MET
    else:  # unresolved: what its last valid verdict run gave; invalid when none was valid
        last = next((outputs for outputs in reversed(verdicts) if outputs.get("valid")), None)
        assisted = {measure: run_class(last, measure) if last is not None else RunClass.INVALID if verdicts else RunClass.MISSING for measure in MEASURES}
    told[SuccessKind.PRACTICE_ASSISTED] = assisted

    told[SuccessKind.ORDINARY_START] = {measure: first_valid([run["outputs"] for run in of["ordinary"]], measure) for measure in MEASURES}

    by_label: dict[str, list[Mapping[str, Any]]] = {}
    for run in of["final"]:
        by_label.setdefault(run["sid"].split(":")[2][len("final-"):], []).append(run["outputs"])
    labels = [label for label in by_label if label.startswith("fresh")]
    final = {measure: [first_valid(by_label[label], measure) for label in labels] for measure in MEASURES}
    repairs = [_repair_class(one) for one in ((learning or {}).get("counterexamples") or {}).get("trials") or ()]
    return {"classes": told, "final_fresh": final, "final_known_starts": {label: {measure: first_valid(outputs, measure) for measure in MEASURES} for label, outputs in by_label.items() if label not in labels},
            "fresh_planned": max(fresh, len(labels)), "repairs": repairs, "settled": settled}


def _repair_class(one: Mapping[str, Any]) -> RunClass:
    if one.get("repaired"):
        return RunClass.MET
    return {"no_revision_retested_it": RunClass.MISSING, "retest_invalid": RunClass.INVALID,
            **dict.fromkeys((*UNTESTED_AGAIN.values(), "retest_untested"), RunClass.UNDETERMINED)}.get(str(one.get("why")), RunClass.NOT_MET)


# ------------------------------------------------------------------------------------------------ the campaign
def build(campaign: Any, tasks: Sequence[Mapping[str, Any]], runs: Mapping[str, Sequence[Mapping[str, Any]]], *, library: Mapping[str, Any] | None, store: Path | None,
          verified: Mapping[str, Mapping[str, Sequence[str]]] | None = None) -> dict[str, Any]:
    """``campaign``: the reader's :class:`Campaign`; ``tasks``: the report's per-task items; ``runs``: ``T<k>`` to its runs in order;
    ``verified``: :func:`friday_one.reuse_facts.verified_across_tasks` of the store, where the caller has it."""
    names, version = campaign.tasks, campaign.raw.get("evaluation_version")
    fresh = len((campaign.raw.get("seeds") or {}).get("final_fresh") or ())
    full = {T: [{**run, "outputs": measured(campaign.dir, run, version)} for run in told] for T, told in runs.items()}
    opened = [item for item in tasks if item.get("opened")]
    of = {item["T"]: of_task(item, full.get(item["T"], ()), fresh=fresh, learning=item.get("learning")) for item in opened}

    per_task: dict[str, Any] = {}
    success: dict[str, Any] = {}
    fresh_of = {T: Tally.of(OUTCOME, told["final_fresh"][OUTCOME], planned=told["fresh_planned"]) for T, told in of.items()}
    read = [tally.conditional_success.value for tally in fresh_of.values() if tally.evaluated]
    macro = {"mean": sum(read) / len(read) if read else None, "tasks": len(names), "tasks_with_a_valid_reading": len(read),
             "by_task": {T: f"{tally.met} of {tally.evaluated}" for T, tally in fresh_of.items() if tally.evaluated}}
    for kind in (SuccessKind.INITIAL_PROGRAM, SuccessKind.PRACTICE_ASSISTED, SuccessKind.ORDINARY_START):
        success[str(kind)] = _told(_tallies({measure: [told["classes"][kind][measure] for told in of.values()] for measure in MEASURES}, planned=len(names)))
    success[str(SuccessKind.FINAL_ROBUSTNESS)] = _told(_tallies({measure: [cls for told in of.values() for cls in told["final_fresh"][measure]] for measure in MEASURES},
                                                                planned=max(fresh * len(names), sum(told["fresh_planned"] for told in of.values()))))
    success[str(SuccessKind.CHALLENGE_REPAIR)] = {str(OUTCOME): Tally.of(OUTCOME, [cls for told in of.values() for cls in told["repairs"]]).told()}
    not_run = _finals_not_run(campaign.events)
    scenes = {(item["task"].split("/")[0], label) for item in opened for run in full.get(item["T"], ()) if run["class"] == "final" and (label := run["sid"].split(":")[2][len("final-"):]).startswith("fresh")}
    macro["runs_from_fresh_starts"], macro["suite_and_seed_pairs"] = sum(told["fresh_planned"] for told in of.values() if told["final_fresh"][OUTCOME]), len(scenes)
    for item in opened:
        told = of[item["T"]]
        per_task[item["T"]] = {
            "final_not_evaluated_because": not_run.get(item["task"]),
            "task": item["task"],
            **{str(kind): {str(measure): str(cls) for measure, cls in told["classes"][kind].items()} for kind in told["classes"]},
            "practice_runs_before_acceptance": item["counts"]["practice_runs_before_accepting_verdict"],
            str(SuccessKind.CHALLENGE_REPAIR): Tally.of(OUTCOME, told["repairs"]).told(),
            str(SuccessKind.FINAL_ROBUSTNESS): _told(_tallies(told["final_fresh"], planned=told["fresh_planned"])),
            "final_from_starts_used_in_development": {label: {str(measure): str(cls) for measure, cls in classes.items()} for label, classes in told["final_known_starts"].items()},
        }

    everything = [run for told in full.values() for run in told]
    quality = {name: _told(_tallies({measure: [run_class(run["outputs"], measure) for run in everything if run["class"] == name] for measure in MEASURES}))
               for name in FORMAL_CLASSES if any(run["class"] == name for run in everything)}
    done = [run["outputs"] for run in everything if run["class"] in FORMAL_CLASSES and run_class(run["outputs"], Measure.COMPLETION) is RunClass.MET]
    among = _told(_tallies({measure: [run_class(outputs, measure) for outputs in done] for measure in (Measure.PRINCIPLE_1, Measure.PRINCIPLE_2, Measure.BOTH_PRINCIPLES, Measure.COLLISION_FREE)}))
    practice = [run["outputs"] for run in everything if run["class"] == "practice"]
    told_practice = _told(_tallies({measure: [run_class(outputs, measure) for outputs in practice] for measure in (Measure.COMPLETION, Measure.HELD_AT_SOME_STEP)}))

    reuse = None
    if store is not None and store.is_dir():
        offered_to = {item["task"]: _offers(store, (item["provenance"]["authored_with"] or {}).get("release")) for item in opened}
        successes = {item["task"]: [run["name"] for run in full.get(item["T"], ()) if run["class"] in ("verdict", "ordinary", "retest", "final") and run_class(run["outputs"], OUTCOME) is RunClass.MET]
                     for item in opened}
        reuse = reuse_facts.facts(store, names, offered_to=offered_to, successes=successes, verified=verified)
    told = {
        "success": success, "final_robustness_over_tasks": macro, "per_task": per_task, "quality": {"by_class_of_run": quality, "principles_among_completed_formal_runs": among, "practice_runs": told_practice},
        "reuse": reuse, "opportunities": opportunities(library),
        "definitions": DEFINITIONS,
    }
    told["registered_against_corrected"] = side_by_side(told, tasks=opened, planned=len(names), library=library)
    return told


def _finals_not_run(events: Sequence[Mapping[str, Any]]) -> dict[str, str]:
    """Tasks whose final program was not evaluated and why, where the final stage says so (``F:done`` ``tasks[].outcome``, later than 1.0).
    Such a task is missing in the figures: neither a success nor a failure."""
    told = {}
    for event in events:
        if event.get("kind") == "step_done" and event.get("step") == "F:done":
            for item in (event.get("outputs") or {}).get("tasks") or ():
                if item.get("outcome") not in (None, "evaluated"):
                    told[str(item.get("task"))] = str(item["outcome"]) + (f" ({item['why']})" if item.get("why") else "")
    return told


def _offers(store: Path, release: Any) -> dict[str, str]:
    told = _json(store / "releases" / f"{release}.json") or {}
    return {str(offer.get("entry")): str(offer.get("version")) for offer in told.get("offered") or () if isinstance(offer, Mapping)}


def opportunities(library: Mapping[str, Any] | None) -> dict[str, Any] | None:
    effectiveness = (library or {}).get("effectiveness")
    if not isinstance(effectiveness, Mapping):
        return None

    def words(told: Mapping[str, Any]) -> dict[str, int]:
        counts = {str(name): 0 for name in Opportunity}
        for key, name in (("never_discovered", "never_discovered"), ("examined_rejected", "examined_rejected"), ("unverified_for_budget", "unverified:budget"),
                          ("unverified_for_evidence", "unverified:evidence"), ("never_gated", "unverified:not_gated"), ("verified", "verified")):
            counts[str(OPPORTUNITY_OF[name])] += int(told.get(key) or 0)
        return counts

    return {"per_task": {T: words(told) for T, told in effectiveness["per_task"].items()}, "total": words(effectiveness["total"])}


DEFINITIONS = {
    str(SuccessKind.INITIAL_PROGRAM): "the first program the Actor ran, on its first valid run; a practice run is judged on the benchmark's goal only (it carries no quality verdict), so its registered outcome is undetermined unless the goal failed",
    str(SuccessKind.PRACTICE_ASSISTED): "a version of the first program accepted at a verdict run from the registered start, after practice runs from that same start; 1.0's 'resolved'",
    str(SuccessKind.ORDINARY_START): "the accepted first program's first valid run from the ordinary start, before any challenge",
    str(SuccessKind.CHALLENGE_REPAIR): "a counterexample whose scene a revision that was taken met in a valid retest; planned: the counterexamples found",
    str(SuccessKind.FINAL_ROBUSTNESS): "the final program, linked to the final library, from the registered fresh starts no role saw; planned: the registered fresh starts of every task, resolved or not",
    str(Measure.COMPLETION): "the benchmark's goal holds at the end of the run",
    str(Measure.HELD_AT_SOME_STEP): "the benchmark's goal held at some step of the run (what a benchmark that stops at the first such step reports)",
    str(Measure.COLLISION_FREE): "the goal holds at the end and nothing the robot did not grasp and the goal does not name was displaced by more than 1 mm",
    "coverage": "evaluations with a valid reading, of the planned ones",
    "conditional_success": "valid readings that met the measure, of the valid readings",
    "bounds_over_planned": "the success over all planned evaluations were every one without a reading a failure, and were every one a success",
}


# ------------------------------------------------------------------------------------------------ 1.0's figure beside the corrected one
def fresh_met_1_0(tasks: Sequence[Mapping[str, Any]]) -> list[int]:
    """1.0's ``final_fresh_met``: every fresh start is in the denominator, an invalid one with the failures. Kept to be shown beside its correction."""
    met = runs = 0
    for item in tasks:
        finals = item["outcome"]["final_verification"]
        for label, told in (finals or {}).items() if isinstance(finals, Mapping) else ():
            if label.startswith("fresh"):
                runs += 1
                met += 1 if told.get("met") else 0
    return [met, runs]


def side_by_side(told: Mapping[str, Any], *, tasks: Sequence[Mapping[str, Any]], planned: int, library: Mapping[str, Any] | None) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []

    def add(figure: str, registered: Any, corrected: str, differs: bool, why: str) -> None:
        rows.append({"figure": figure, "registered_1_0": registered, "corrected": corrected, "differs": differs, "why": why})

    fresh = told["success"][str(SuccessKind.FINAL_ROBUSTNESS)][str(OUTCOME)]
    met, runs = fresh_met_1_0(tasks)
    evaluated = fresh["met"] + fresh["not_met"]
    why = (["an invalid start counted as a failure"] if runs > evaluated else []) + ([f"{fresh['planned'] - runs} planned starts without a run were in no figure"] if fresh["planned"] > runs else [])
    add("final verification from fresh starts", f"{met} of {runs}", fresh["words"], bool(why), ("1.0 divided by every start that ran: " + "; ".join(why)) if why else
        "every planned start gave a valid reading: the two rules agree")
    resolved = told["success"][str(SuccessKind.PRACTICE_ASSISTED)][str(OUTCOME)]
    old = [sum(1 for item in tasks if item["outcome"]["resolved_practice_assisted"]), planned]
    add("resolved with practice", f"{old[0]} of {old[1]}", resolved["words"], resolved["met"] + resolved["not_met"] != planned,
        "1.0 divided by every registered task: one not opened, or not settled yet, counted as unresolved" if resolved["met"] + resolved["not_met"] != planned else "every registered task settled: the two rules agree")
    reuse = told.get("reuse")
    effectiveness = (library or {}).get("effectiveness")
    if reuse is None or not isinstance(effectiveness, Mapping):
        return rows
    for T, one in {**effectiveness["per_task"], "total": effectiveness["total"]}.items():
        facts = one.get("four_facts_registered_1_0") or {}
        here = reuse["replacement"] if T == "total" else reuse["by_task"][T]["replacement_experiments"]
        outcomes = here["by_outcome"]
        verified, lost = facts.get("replacement_verified", 0), facts.get("replacement_lost", 0)
        if verified or lost or here["experiments"]:
            mixed = here["experiments_with_both_kept_and_lost_starts"]
            add(f"replacement experiments, {T}", f"{verified} verified, {lost} lost (entries)",
                f"{here['experiments']} experiments: " + ", ".join(f"{count} {_OUTCOME_WORDS.get(name, name)}" for name, count in outcomes.items() if count) + "; starts: "
                + (", ".join(f"{count} {name}" for name, count in here["starts_by_reading"].items() if count) or "none"),
                verified != outcomes[str(GateOutcome.VERIFIED)] or lost != outcomes[str(GateOutcome.FAILED)],
                ("experiments with both kept and lost starts counted as verified and as lost: " + ", ".join(mixed)) if mixed else
                "1.0 counted an entry as verified on one kept start, whatever the experiment's outcome" if verified != outcomes[str(GateOutcome.VERIFIED)] else
                "1.0 counted lost starts: an experiment that failed without one was in neither of its counts" if lost != outcomes[str(GateOutcome.FAILED)] else "one experiment, one outcome: the two rules agree")
        selected = facts.get("planner_selected_and_executed", 0)
        if T == "total":
            ways = {kind: sorted({entry for told_of in reuse["by_task"].values() for entry in told_of[str(kind)][f"skills_{UseFact.ENTERED}"]}) for kind in ReuseKind}
        else:
            ways = {kind: reuse["by_task"][T][str(kind)][f"skills_{UseFact.ENTERED}"] for kind in ReuseKind}
        if selected or any(ways.values()):
            add(f"library skills a planner selected and executed, {T}", f"{selected}", ", ".join(f"{len(found)} {kind}" for kind, found in ways.items() if kind is not ReuseKind.DEVELOPMENT),
                selected != len(ways[ReuseKind.AUTONOMOUS]), "1.0 counted a planner that ran inside a copy built to test the skill, and the skill's own source program, with later Actors' programs"
                if selected != len(ways[ReuseKind.AUTONOMOUS]) else "only later Actors' own programs: the two rules agree")
    return rows


HEAD = ("planned", "valid", "invalid", "missing", *(str(measure).replace("_", " ") for measure in MEASURES))


def _row(name: str, by_measure: Mapping[str, Mapping[str, Any]]) -> str:
    """One line of a table of tallies: planned, valid, invalid and missing are the same for every measure of the same runs."""
    one = next(iter(by_measure.values()))
    cells = [str(one["planned"]), str(one["met"] + one["not_met"] + one["undetermined"]), str(one["invalid"]), str(one["missing"])]
    for measure in MEASURES:
        told = by_measure.get(str(measure))
        cells.append("—" if told is None else f"{told['met']} of {told['met'] + told['not_met']}" + (f" ({told['undetermined']} u)" if told["undetermined"] else ""))
    return f"| {name} | " + " | ".join(cells) + " |"


def _macro(told: Mapping[str, Any]) -> str:
    if told["mean"] is None:
        return "no task has a valid reading"
    return f"{told['mean']:.3f} over {told['tasks_with_a_valid_reading']} of {told['tasks']} tasks (" + ", ".join(f"{T} {one}" for T, one in told["by_task"].items()) + ")"


def _starts_note(told: Mapping[str, Any]) -> list[str]:
    macro = told["final_robustness_over_tasks"]
    out = [f"Final program of {T} not evaluated: {one['final_not_evaluated_because']}. It is missing above, neither a success nor a failure." for T, one in told["per_task"].items() if one.get("final_not_evaluated_because")]
    if macro.get("runs_from_fresh_starts", 0) > macro.get("suite_and_seed_pairs", 0) > 0:
        out.append(f"The {macro['runs_from_fresh_starts']} fresh runs are of {macro['suite_and_seed_pairs']} pairs of a suite and a seed: a seed gives the same scene in every task of a suite that places the same things, so runs of "
                   "two tasks from one seed are not two independent scenes.")
    return out


def lines(told: Mapping[str, Any]) -> list[str]:
    """The figures as the report's first section."""
    out = ["## Figures, by what each one answers", "",
           "Coverage and conditional success are two figures: the first says how much of the plan gave a valid reading, the second what those readings gave. "
           "An invalid run is evidence of nothing and is never in the second.", "",
           "| success of | " + " | ".join(HEAD) + " |", "|---|" + "---|" * len(HEAD)]
    out += [_row(kind.replace("_", " "), by_measure) for kind, by_measure in told["success"].items()]
    out += ["", "A cell is the valid readings that met the measure, of the valid readings; u: valid runs the record does not judge on it. For the registered outcome, the 95 % "
            "interval of those readings were they independent runs of one program (Wilson): " + "; ".join(
                f"{kind.replace('_', ' ')} {interval[0]:.2f} to {interval[1]:.2f}" for kind, by_measure in told["success"].items()
                if (interval := by_measure[str(OUTCOME)]["conditional_success"]["interval_95"]) is not None) + ".",
            "Mean over tasks of the final program's success from fresh starts (each task weighs the same): " + _macro(told["final_robustness_over_tasks"]) + ".",
            *_starts_note(told), "", "| formal runs of class | " + " | ".join(HEAD) + " |", "|---|" + "---|" * len(HEAD)]
    out += [_row(name, by_measure) for name, by_measure in told["quality"]["by_class_of_run"].items()]
    out += [_row("completed runs only", told["quality"]["principles_among_completed_formal_runs"]), _row("practice runs", told["quality"]["practice_runs"])]
    out += ["", "The runs of a class are of several programs and of starts chosen to test them (a retest's, a trial's, a Curator's control): their shares describe the runs made and estimate no program's success."]
    out += ["", "What each word means:", ""] + [f"- {name.replace('_', ' ')}: {words}" for name, words in told["definitions"].items()]
    reuse = told.get("reuse")
    if reuse:
        out += ["", "### Controlled replacement and autonomous reuse, never summed", "", "| task | way | entries entered | entered in a run that met | planner selected | step opened | execution entered | effects confirmed |",
                "|---|---|---|---|---|---|---|---|"]
        for T, one in reuse["by_task"].items():
            for kind in ReuseKind:
                side = one[str(kind)]
                out.append(f"| {T} | {str(kind).replace('_', ' ')} | {len(side['entries_entered'])} | {len(side['entries_entered_and_met'])} | " + " | ".join(
                    str(len(side[f"skills_{fact}"])) for fact in (UseFact.SELECTED, UseFact.STEP_OPENED, UseFact.ENTERED, UseFact.EFFECTS_CONFIRMED)) + " |")
        out += ["", "| replacement experiment | entry | kind | task | outcome | its starts |", "|---|---|---|---|---|---|"]
        for entry in reuse["entries"]:
            for item in entry["replacement"]["items"]:
                counts = ", ".join(f"{count} {name}" for name, count in item["starts_by_reading"].items() if count) or "none read"
                out.append(f"| {item['experiment']} | {item['entry']} | {item['kind']} | {item['task']} | {_OUTCOME_WORDS.get(item['outcome'], item['outcome'])}{' (' + str(item['why']) + ')' if item['why'] else ''} | {counts} |")
        loose = reuse["replacement"]["verified_with_starts_that_settled_nothing"]
        out += ["", "The outcomes are those the gate recorded, by the rule its code applied. That code passes over a start that settled nothing (no valid run, or not met and then met) "
                "once the required number of starts is kept. Verified with such a start: " + (", ".join(loose) or "none") + "."]
        across = {entry["entry"]: entry[str(UseFact.VERIFIED_ACROSS_TASKS)] for entry in reuse["entries"] if entry[str(UseFact.VERIFIED_ACROSS_TASKS)]}
        out += ["", "Entries whose exact version the rule verifies in two tasks or more (a later program that met with it is not enough): " + ("; ".join(f"{eid} " + ", ".join(f"{version[:12]} in {', '.join(where)}" for version, where in told_of.items()) for eid, told_of in across.items()) or "none") + "."]
        grade: Counter = Counter(str(one["grade"]) + (f" ({' and '.join(one['from'])})" if one["from"] else "") for entry in reuse["entries"] for one in entry["evidence_by_task"].values() if one["grade"])
        out.append("How the evidence of each entry's version of record stands, by task: " + (", ".join(f"{count} {name.replace('_', ' ')}" for name, count in sorted(grade.items())) or "none") + ".")
    chances = told.get("opportunities")
    if chances:
        names = [str(name) for name in Opportunity]
        out += ["", "### Opportunities to abstract", "", "| from | " + " | ".join(name.replace("_", " ") for name in names) + " |", "|---|" + "---|" * len(names)]
        out += [f"| {T} | " + " | ".join(str(one[name]) for name in names) + " |" for T, one in [*chances["per_task"].items(), ("total", chances["total"])]]
    out += ["", "### What 1.0 printed, and the corrected figure", "", "| figure | 1.0's rule | corrected | differ | why |", "|---|---|---|---|---|"]
    out += [f"| {one['figure']} | {one['registered_1_0']} | {one['corrected']} | {'yes' if one['differs'] else 'no'} | {one['why']} |" for one in told["registered_against_corrected"]]
    return out + [""]
