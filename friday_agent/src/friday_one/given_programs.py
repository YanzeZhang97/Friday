"""The report of a campaign that only runs the programs of a checkpoint, and of a library a campaign began with.

A **zero-token evaluation** (section ``evaluation`` of a ``campaign.json``) has no role, no practice, no library that grows: none of the figures of a learning
campaign has a meaning there, so its report has none of them. It tells, for the programs ``as_frozen`` or ``linked`` (never both in one figure):

* the tasks by how they ended: evaluated, unresolved in the source campaign, not linked;
* over the programs that ran, each measure with its denominator, for the starts new to the source campaign and, apart, for those it had registered: never together;
* over all tasks, the starts that ended met, with a task without a program counted as not met. That is a statement about the source campaign's whole output;
  a task without a program is not a program of quality zero, and stands in no other figure.

A campaign that began with a **given library** (``library.initial``) learned the rest itself: :func:`initial_library` counts what was carried apart from what was made here.
Files are only read.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from .accounting import Measure, Rate, Tally, run_class
from .curation.store import ROUND_HOST
from .task_account import EVALUATED, NOT_ON_RECORD, json_of

MEASURES = (Measure.OUTCOME, Measure.COMPLETION, Measure.PRINCIPLE_1, Measure.PRINCIPLE_2)
STEP = "run:host:given-"
KINDS = UNSEEN, SEEN, UNKNOWN = "starts_new_to_the_source_campaign", "starts_the_source_campaign_had_registered", "starts_of_which_the_checkpoint_does_not_say"
"""What a start was to the campaign the programs come from. On a start it had registered they were developed or verified, so what they do there is another question: no figure holds two kinds."""
SHORT = {UNSEEN: "new", SEEN: "registered there", UNKNOWN: "not known"}


def _done(events: Sequence[Mapping[str, Any]], sid: str) -> dict[str, Any] | None:
    return next((dict(event.get("outputs") or {}) for event in reversed(events) if event.get("kind") == "step_done" and event.get("step") == sid), None)


def _asked(raw: Mapping[str, Any], task: str) -> list[int]:
    starts = raw["evaluation"].get("starts") or []
    if isinstance(starts, Mapping):
        starts = starts.get(task, starts.get(task.partition("/")[0], []))
    return [int(seed) for seed in starts]


def _runs(events: Sequence[Mapping[str, Any]]) -> dict[tuple[int, int], dict[str, Any]]:
    """The runs of a task by start and repetition; of an invalid one and the one after it, the last."""
    found: dict[tuple[int, int], dict[str, Any]] = {}
    for event in events:
        sid = str(event.get("step") or "")
        if event.get("kind") == "step_done" and sid.startswith(STEP):
            seed, _, repetition = sid[len(STEP):].rpartition(":")[0].partition("-r")
            earlier = found.get((int(seed), int(repetition or 1)), {}).get("attempts", 0)
            found[(int(seed), int(repetition or 1))] = {"outputs": dict(event.get("outputs") or {}), "attempts": earlier + 1}
    return found


def evaluation(directory: Path | str, raw: Mapping[str, Any], log: Sequence[Mapping[str, Any]], task_events: Mapping[int, Sequence[Mapping[str, Any]]]) -> dict[str, Any]:
    """The evaluation as its logs tell it, also while it runs (``finished`` false: what is not made yet is missing, not failed)."""
    given = raw["evaluation"]
    result = _done(log, "E:done") or json_of(Path(directory) / "evaluation.json")
    placed = _done(log, "C:checkpoint") or {}
    of_result = {row["T"]: row for row in (result or {}).get("tasks") or ()}
    repetitions, had = int(given.get("valid_runs", 1)), placed.get("source_starts")
    kind_of = lambda seed: UNKNOWN if had is None else SEEN if seed in had else UNSEEN  # noqa: E731
    rows, ran, without, kept = [], [], [], []  # ``kept`` (track U): programs kept of unresolved tasks, in no figure of the accepted ones
    for k, task in enumerate(raw.get("tasks") or (), 1):
        T = f"T{k}"
        program, told = _done(log, f"E:{T}:program"), of_result.get(T) or {}
        outcome = told.get("outcome") or (None if program is None else program.get("outcome") or (EVALUATED if program.get("bundle") else program.get("why")))
        runs, asked = _runs(task_events.get(k) or ()), Counter(kind_of(seed) for seed in _asked(raw, task) for _ in range(repetitions))
        of_kept = {key: (told.get(key) or (program or {}).get(key)) for key in ("development", "program") if told.get(key) or (program or {}).get(key)}
        rows.append({"T": T, "task": task, **of_kept, "outcome": outcome or "not_reached", "why": told.get("why") or (program or {}).get("why"), "bundle_hash": (program or {}).get("bundle_hash"),
                     "source_bundle_hash": (program or {}).get("source_bundle_hash"), "asked": dict(asked),
                     "runs": [{"seed": seed, "repetition": j, "start": kind_of(seed), "run": (one["outputs"].get("run") or {}).get("name"), "attempts": one["attempts"],
                               **{str(measure): str(run_class(one["outputs"], measure)) for measure in MEASURES}} for (seed, j), one in sorted(runs.items())]})
        (kept if of_kept.get("program") == "kept" and outcome == EVALUATED else ran if outcome == EVALUATED else without if outcome is not None else []).append(rows[-1])
    apart = {}
    for kind in KINDS:
        if not any(row["asked"].get(kind) for row in rows):
            continue
        whole = {measure: sum((Tally.of(measure, [run[str(measure)] for run in row["runs"] if run["start"] == kind], planned=row["asked"].get(kind, 0)) for row in ran), Tally(measure)) for measure in MEASURES}
        lost = sum(row["asked"].get(kind, 0) for row in without)
        apart[kind] = {"of_programs_that_ran": {str(measure): tally.told() for measure, tally in whole.items()},
                       "of_all_tasks": Rate(whole[Measure.OUTCOME].met, whole[Measure.OUTCOME].evaluated + lost, "starts with a valid reading or of a task without a program; the latter count as not met").told()}
        if kept:  # their own tallies; and the share over all tasks with them, beside the one without them, which then counts their starts as not met
            of_kept_runs = {measure: sum((Tally.of(measure, [run[str(measure)] for run in row["runs"] if run["start"] == kind], planned=row["asked"].get(kind, 0)) for row in kept), Tally(measure)) for measure in MEASURES}
            asked_kept = sum(row["asked"].get(kind, 0) for row in kept)
            apart[kind]["of_kept_programs_that_ran"] = {str(measure): tally.told() for measure, tally in of_kept_runs.items()}
            apart[kind]["of_all_tasks"] = Rate(whole[Measure.OUTCOME].met, whole[Measure.OUTCOME].evaluated + lost + asked_kept,
                                               "starts with a valid reading of an accepted program, or of a task without one; the latter count as not met, a kept program's among them").told()
            apart[kind]["of_all_tasks_with_kept_programs"] = Rate(whole[Measure.OUTCOME].met + of_kept_runs[Measure.OUTCOME].met, whole[Measure.OUTCOME].evaluated + of_kept_runs[Measure.OUTCOME].evaluated + lost,
                                                                  "starts with a valid reading of an accepted or a kept program, or of a task without any; the latter count as not met").told()
    return {"finished": result is not None, "programs": given.get("programs", "as_frozen"),
            "checkpoint": {"manifest_sha256": given.get("manifest_sha256"), "campaign": placed.get("campaign"), "after": placed.get("after"), "library": placed.get("library")},
            "host_code_hash": placed.get("host_code_hash"), "programs_code_hash": placed.get("programs_code_hash"), "evaluation_version": raw.get("evaluation_version"), "valid_runs": repetitions,
            "tasks_by_outcome": dict(Counter("evaluated_kept_program_of_an_unresolved_task" if row in kept else row["outcome"] for row in rows)), "by_kind_of_start": apart, "tasks": rows}


def evaluation_lines(told: Mapping[str, Any]) -> list[str]:
    source = told["checkpoint"]
    out = ["## The programs that ran", "", f"From the campaign {(source['campaign'] or {}).get('name', '—')} after task {source['after']} (library {source['library']}), checkpoint {source['manifest_sha256']}. "
           f"Code of the Host {told['host_code_hash']}, of the programs {told['programs_code_hash']}; evaluation version {told['evaluation_version']}; {told['valid_runs']} valid run from each start.", ""]
    if not told["finished"]:
        out += ["**The evaluation has not finished:** what is not made yet is counted as missing.", ""]
    out += ["Tasks: " + ", ".join(f"{count} {name.replace('_', ' ')}" for name, count in told["tasks_by_outcome"].items()) + ".", ""]
    for kind, of in told["by_kind_of_start"].items():
        whole = of["of_all_tasks"]
        out += [f"| over the programs that ran, {kind.replace('_', ' ')} | |", "|---|---|", *(f"| {name.replace('_', ' ')} | {one['words']} |" for name, one in of["of_programs_that_ran"].items()), "",
                f"Over all tasks, {kind.replace('_', ' ')}: {whole['numerator']} of {whole['denominator']} {whole['of']}. This and the figures above answer two questions; neither is given without the other.", ""]
        if "of_kept_programs_that_ran" in of:  # track U: programs kept of tasks the source campaign left unresolved, in a table of their own
            beside = of["of_all_tasks_with_kept_programs"]
            out += [f"| over the programs kept of unresolved tasks, {kind.replace('_', ' ')} | |", "|---|---|", *(f"| {name.replace('_', ' ')} | {one['words']} |" for name, one in of["of_kept_programs_that_ran"].items()), "",
                    f"Over all tasks with those programs counted, {kind.replace('_', ' ')}: {beside['numerator']} of {beside['denominator']} {beside['of']}. "
                    "A kept program is the program of a task whose development did not succeed: its starts stand in no figure of the accepted programs.", ""]
    if len(told["by_kind_of_start"]) > 1:
        out += ["The programs were developed or verified on the starts the source campaign had registered: no figure counts those with the others.", ""]
    out += ["| task | outcome | starts met / valid / asked, by kind | runs not met or invalid |", "|---|---|---|---|"]
    for row in told["tasks"]:
        cells = []
        for kind, asked in row["asked"].items():
            words = [run[str(Measure.OUTCOME)] for run in row["runs"] if run["start"] == kind]
            cells.append(f"{SHORT[kind]} {words.count('met')} / {sum(word in ('met', 'not_met') for word in words)} / {asked}")
        poor = ", ".join(f"{run['seed']}: " + ", ".join(f"{str(name).replace('_', ' ')} {run[str(name)]}" for name in MEASURES[1:] if run[str(name)] != "met") for run in row["runs"] if run[str(Measure.OUTCOME)] != "met")
        out.append(f"| {row['T']} {row['task']} | {row['outcome'].replace('_', ' ')}{' (' + str(row['why'])[:120] + ')' if row['why'] else ''} | {'; '.join(cells)} | {poor or '—'} |")
    return out + [""]


# ------------------------------------------------------------------------------------------------ a library that was given
def initial_library(directory: Path | str, raw: Mapping[str, Any], log: Sequence[Mapping[str, Any]]) -> dict[str, Any] | None:
    """The library the campaign began with, and its entries apart from those this campaign made; None for a campaign that began with the empty one."""
    library = raw.get("library") if isinstance(raw.get("library"), Mapping) else {}
    if not library.get("initial"):
        return None
    event = next((event for event in log if event.get("kind") == "library_installed"), None)
    carried, changed, made = [], [], []
    for path in sorted((Path(directory) / "store" / "entries").glob("*.json")):
        entry = json_of(path) or {}
        origin = entry.get("carried")
        if isinstance(origin, Mapping):
            carried.append(str(entry.get("id")))
            if any(item.get("added_in") != ROUND_HOST for item in entry.get("versions") or ()):  # the versions that came with it were written outside any round
                changed.append(str(entry.get("id")))
        else:
            made.append(str(entry.get("id")))
    return {"registered": dict(library["initial"]), "installed": NOT_ON_RECORD if event is None else {key: event.get(key) for key in ("release", "evidence", "manifest_sha256", "source", "offered")},
            "entries_carried": carried, "carried_and_changed_here": changed, "entries_made_here": made}


def initial_library_lines(told: Mapping[str, Any] | None) -> list[str]:
    if told is None:
        return []
    placed = told["installed"] if isinstance(told["installed"], Mapping) else {}
    source = placed.get("source") or {}
    return ["## The library the campaign began with", "", f"Release {source.get('release', '—')} of the campaign {source.get('campaign', '—')} (after its task {source.get('after', '—')}; checkpoint "
            f"{told['registered'].get('manifest_sha256')}). Its evidence counts here as {placed.get('evidence') or told['registered'].get('evidence', 'provenance')}. Entries carried {len(told['entries_carried'])}, of them changed here "
            f"{len(told['carried_and_changed_here'])}; entries made by this campaign {len(told['entries_made_here'])}. A carried entry was not learned here: no figure of this campaign's learning may count it as such.", ""]
