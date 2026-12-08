"""A run on record cited as the original side of a matched check (framework 0.46.0).

The user's instruction of 2026-12-07 (PROJECT.md D117): "Let a Curator
replacement check cite an eligible original run. When planning the original
side of a matched check, use the existing scene registration and frozen run
records. If they establish the match, cite the old run ID and run the adapted
copy as planned. Preserve the original run's role label and provenance, and
count the episode and its cost once. If the records are missing, ambiguous, or
inconsistent on a condition that matters, rerun the original arm." And: "For
the reuse decision, a conservative comparison of existing records is enough
... Use direct comparisons and the existing records. If they cannot settle a
particular case, rerunning that arm is sufficient. There is no need for a
general-purpose environment-equivalence checker."

In the first sequence that ran with the fifth version of the cycle's harness
the registered term was that both sides of a check are made anew, and seven of
the Curators' originals repeated a run that was on record: the same frozen
program and library, from the same start, with the same steps. This module is
the decision whether such a run is on record, made from records alone. Nothing
is reset, built or run for it.

What is compared, each directly:

- **The scene.** The case a check names is resolved, within its task and its
  collection of cases, to the start the host registered
  (:meth:`friday_agent.cycle_core.Core.registered_start`, which reads the
  host's registry of cases as the launcher does). The plan the launcher would
  run from it is compared, field by field, with the plan the run on record
  ran: the suite and the task, the mode of the reset, the seed, and every file
  of the scene by the digest of its content. Two names of one start agree; one
  name in two tasks does not. A saved start is told by the file it is a row of
  and the seed that selects it: a plan holds no index beside them.
- **Execution.** The bundle the planned arm was frozen with is compared with
  the bundle the run ran: it names the assembled program (the library and the
  task's code), the monitors, the tools, and the code of the framework and of
  ASPIRE that executed. Every other field of the plan is compared as well: the
  budgets of steps, the planner and how its motions are sent, the policy and
  the bounds of the search, the cameras. The version of the host that plans a
  check is not part of it: a host of a later version may cite a run that a
  frozen arm made under the framework it was frozen with, and the record of a
  citation keeps both.
- **Scoring.** The registered scoring of the cycle that scored the run is
  compared with the scoring of the cycle that cites it, for the task of the
  run: the evaluator and its file, the reference and the protocol by their
  digests, the readings, the criteria, what the task moves and places, the
  script, and the quality principles.
- **Evidence.** The run is valid, a development run the cycle holds, from a
  case registered for development; its evaluation and its public record are on
  the host; and where the cycle keeps the host's record of calls into the
  library, the run has it complete.

A run is cited only when all of this holds. Where several runs on record
match, they have to agree on the outcome; one that names the case the check
names is taken before one under another name, and the newest before an
earlier one. Everything else is told with its reason, and the original side is
run.

A cycle cites only where its registration says ``matched_runs: "cited"``
(:data:`TERM`). With ``"made_anew"`` both sides are run, and without the term
a valid run of that side from that case answers, as before.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from typing import Any

TERM = "cited"       # the value of `matched_runs` of a registration under which the original side of a check may cite a run on record
RULE = "friday_agent.cited_runs.decide"
# Of a plan: what names the run, and what the launcher fills in from the frozen record when it launches.
NOT_COMPARED = ("name", "note", "expected_bundle_hash")
# A file a plan names, and the field that holds the digest of its content: the digest is compared, the path is not.
FILES = {
    "program": "program_sha256", "monitor_source": "monitor_source_sha256", "monitor_spec": "monitor_spec_sha256", "skill_model": "skill_model_sha256",
    "scene_variant": "scene_variant_sha256", "perturbation": "perturbation_sha256", "interface_fault": "interface_fault_sha256", "constructed_definition": "constructed_definition_sha256",
}
# The name a case or a situation was registered under: two names may stand for one start.
LABELS = ("scene_variant_label", "perturbation_label", "interface_fault_label")
# The fields of a plan that say where an episode begins.
SCENE = ("suite", "task_id", "task_name", "instruction", "init_mode", "seed", "scene_variant_sha256", "perturbation_sha256", "interface_fault_sha256",
         "constructed_definition_sha256", "constructed_from", "scene_variant", "perturbation", "interface_fault", "constructed_definition")
# The fields of the scoring of a registration that are told by task.
BY_TASK = ("moved_thing", "placed")
# The kinds of run a cycle keeps that are development runs a check may cite. A run of the publication rule is none.
KINDS = ("baseline", "test", "trial", "ordinary", "check", "recheck", "retest", "history")

VERDICTS = ("match", "another_bundle", "another_scene", "other_settings", "record_missing", "record_inconsistent", "not_a_development_run", "other_scoring", "evidence_missing")


def canonical(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str).encode("utf-8")).hexdigest()


def plan_differences(planned: Mapping[str, Any], ran: Mapping[str, Any]) -> dict[str, list[str]]:
    """The fields in which a plan that is planned and the plan a run on record ran differ: those of the scene, and the others.

    Both are plans as the launcher describes them. A file is compared by the digest the plan holds of its content;
    a file that is named with no digest cannot be compared and counts as a difference. The names of
    :data:`NOT_COMPARED` and :data:`LABELS` are not compared.
    """
    scene, settings = [], []
    for key in sorted({*planned, *ran}):
        if key in NOT_COMPARED or key in LABELS:
            continue
        if key in FILES:
            # The path differs between two sessions that hold the same file; what counts is whether both name a file, and its digest.
            differs = (planned.get(key) is None) != (ran.get(key) is None) or (planned.get(key) is not None and planned.get(FILES[key]) is None)
        else:
            differs = planned.get(key) != ran.get(key)
        if differs:
            (scene if key in SCENE else settings).append(key)
    return {"scene": scene, "settings": settings}


def scoring_rules(registration: Mapping[str, Any], task: str) -> dict[str, Any]:
    """The registered rules by which a run of ``task`` is scored and told, as plain data: what two cycles have to agree on for one to cite a run the other scored."""
    scoring = registration.get("scoring") or {}
    principles = registration.get("quality_principles") or {}
    return {
        **{key: value for key, value in scoring.items() if key not in BY_TASK},
        **{key: (scoring.get(key) or {}).get(task) for key in BY_TASK},
        "score_script": registration.get("score_script"), "quality_principles": {key: principles.get(key) for key in ("version", "sha256")}, "quality_feedback": registration.get("quality_feedback"),
    }


def start_identity(plan_name: str, start: Mapping[str, Any]) -> dict[str, Any]:
    """What a registered start is, from the fields the launcher's resolver gives of a case (:func:`friday_agent.skill_round.case_start`): the plan of its task, the seed, the mode of the reset where the case names one, and each file by its digest."""
    return {"plan": plan_name, "seed": start.get("seed"), "init_mode": start.get("init_mode"), "scene_sha256": start.get("scene_variant_sha256"),
            "perturbation_sha256": start.get("perturbation_sha256"), "interface_fault_sha256": start.get("interface_fault_sha256")}


def read(candidate: Mapping[str, Any], *, planned: Mapping[str, Any], bundle_hash: str, start: Mapping[str, Any], scoring: str, shared_calls: bool) -> dict[str, Any]:
    """One run on record beside the run a check would make: the first condition it does not meet, or ``match``.

    ``candidate``: ``run``, ``kind``, ``valid`` (as the cycle holds it), ``summary`` (the host's summary of the run,
    or None), ``start`` (the registered start of the case it is kept under, or None when the registry does not
    resolve it), ``group`` (of that case), ``scoring`` (the digest of the rules it was scored by, or None when the
    registration is not on record), ``evaluation`` and ``public`` (whether its evaluation and its public record are
    on the host).
    """
    summary = candidate.get("summary")
    told: dict[str, Any] = {"run": candidate["run"], "kind": candidate.get("kind")}
    if not isinstance(summary, Mapping) or not isinstance(summary.get("plan"), Mapping) or not isinstance(summary.get("bundle_hash"), str):
        return {**told, "verdict": VERDICTS[4], "why": "the host's summary of the run is not on record", "unread": True}
    if summary["bundle_hash"] != bundle_hash:
        return {**told, "verdict": VERDICTS[1], "why": "it ran another bundle: another program, library, monitor, tool list or framework"}
    differences = plan_differences(planned, summary["plan"])
    if differences["scene"]:
        return {**told, "verdict": VERDICTS[2], "why": "it began from another start", "differs_in": differences["scene"]}
    if differences["settings"]:
        return {**told, "verdict": VERDICTS[3], "why": "it ran under other settings", "differs_in": differences["settings"]}
    if candidate.get("start") is None:
        return {**told, "verdict": VERDICTS[4], "why": "the host's registry of cases does not resolve the case the run is kept under"}
    if candidate["start"] != dict(start):
        return {**told, "verdict": VERDICTS[5], "why": "the plan the run ran agrees with the planned one, and the case it is kept under is registered as another start: the records do not agree"}
    if candidate.get("valid") is not True or summary.get("valid") is not True or summary.get("invalid_reasons"):
        return {**told, "verdict": VERDICTS[6], "why": "the run is not valid"}
    if candidate.get("kind") not in KINDS or candidate.get("group") != "development":
        return {**told, "verdict": VERDICTS[6], "why": "it is no development run from a case registered for development"}
    if candidate.get("scoring") is None:
        return {**told, "verdict": VERDICTS[4], "why": "the registration it was scored under is not on record"}
    if candidate["scoring"] != scoring:
        return {**told, "verdict": VERDICTS[7], "why": "it was scored under other registered rules"}
    lacks = [name for name, there in (("its evaluation", candidate.get("evaluation")), ("its public record", candidate.get("public"))) if not there]
    if shared_calls and not ((summary.get("shared_calls") or {}).get("on") is True and (summary.get("shared_calls") or {}).get("complete") is True):
        lacks.append("a complete record of its calls into the library")
    if lacks:
        return {**told, "verdict": VERDICTS[8], "why": "the host does not hold " + " and ".join(lacks)}
    return {**told, "verdict": VERDICTS[0], "why": "the same bundle, from the same registered start, under the same settings and scoring, with the evidence on the host",
            "outcome": candidate.get("outcome"), "same_name": bool(candidate.get("same_name")), "order": int(candidate.get("order", 0)),
            "executed_under": (summary.get("identity") or {}).get("framework")}


def decide(candidates: Sequence[Mapping[str, Any]], *, planned: Mapping[str, Any], bundle_hash: str, start: Mapping[str, Any], scoring: str, shared_calls: bool) -> dict[str, Any]:
    """Whether a run on record is the run the original side of a check would make, and which. From records alone.

    Returns ``cite`` (the run, or None), ``why``, ``agreeing`` (the other runs on record that match as well) and
    ``considered`` (each run of the same bundle, or from the same start, with what was found of it). ``outcome`` of a
    candidate is what the cycle reads of its result (whether the task was completed, and the evaluator's word for
    each principle): runs that match and do not agree on it are not cited.
    """
    readings = [read(candidate, planned=planned, bundle_hash=bundle_hash, start=start, scoring=scoring, shared_calls=shared_calls) for candidate in candidates]
    matches = [told for told in readings if told["verdict"] == VERDICTS[0]]
    # The runs of the same bundle are the ones a reader wants told: a run of another program or library is no candidate at all.
    same_bundle = [told for told in readings if told["verdict"] != VERDICTS[1] and not told.get("unread")]
    considered = [{key: value for key, value in told.items() if key not in ("outcome", "same_name", "order", "unread")} for told in same_bundle]
    base = {"rule": RULE, "bundle_hash": bundle_hash, "start": dict(start), "considered": considered, "runs_read": len(readings), "runs_with_no_summary": sorted(told["run"] for told in readings if told.get("unread"))}
    if not matches:
        near = [told for told in same_bundle if told["verdict"] != VERDICTS[2]]
        if near:
            why = "; ".join(f"`{told['run']}`: {told['why']}" + (f" ({', '.join(told['differs_in'])})" if told.get("differs_in") else "") for told in near)
            return {**base, "cite": None, "agreeing": [], "why": f"no run on record can be cited: {why}"}
        if same_bundle:
            return {**base, "cite": None, "agreeing": [], "why": "runs of this frozen program and library are on record, and none of them began from this registered start"}
        return {**base, "cite": None, "agreeing": [], "why": "no run of this frozen program and library is on record"}
    outcomes = {canonical(told.get("outcome")) for told in matches}
    if len(outcomes) > 1 or any(told.get("outcome") is None for told in matches):
        return {**base, "cite": None, "agreeing": [], "why": "the runs on record that match do not agree on the outcome, or the outcome of one is not on record: " + ", ".join(f"`{told['run']}`" for told in matches)}
    chosen = max(matches, key=lambda told: (told["same_name"], told["order"]))
    return {**base, "cite": chosen["run"], "agreeing": sorted(told["run"] for told in matches if told is not chosen), "why": chosen["why"], "executed_under": chosen.get("executed_under"),
            "cited_under_the_name_the_check_names": chosen["same_name"]}


def told_line(run: Mapping[str, Any]) -> str:
    """What ``verification/index.md`` says of a run that is cited for the original side of a check. ``run``: a row of a result with ``cited``."""
    cited = run["cited"]
    also = f" {len(cited['agreeing'])} other run(s) on record match as well and agree with it." if cited.get("agreeing") else ""
    return (f"- `{run['name']}` is a run on record, cited for the side of the program as it is: it was not made for this check and was not made again. The host compared the records: "
            f"the same frozen program and library (bundle {str(cited.get('bundle_hash'))[:12]}), from the same registered start, under the same settings, scored by the same registered rules. "
            f"It was made as: {cited.get('made_as') or 'a development run of this sequence'}. It is counted once, where it was made, and its record is with the records of its task "
            f"(`tasks/{run.get('task')}/records/`).{also}")


# What the Curator's task says of the two runs of a replacement check, where the original side may cite a run on record.
CURATOR_SWAPS = (
    ("you choose among the eligible ones. From\n  each, the program as it is and its adapted copy are run. Look at two things",
     "you choose among the eligible ones. From\n  each, the adapted copy is run. The program as it is is run beside it, unless a run of it is on record that the host\n"
     "  can show from its records to be the same run: the same frozen program and library, from the same registered start,\n"
     "  under the same settings and scoring. The host then cites that run by its ID and does not make it again;\n"
     "  `verification/index.md` says which run is cited and what it was made for. Look at two things",
     "the sentence on the two runs of a replacement check"),
    ("an eligible case, and in the two runs of the check both the\n  program as it is and the copy completing the task with both principles met.",
     "an eligible case, and in the two runs of the pair (the run of\n  the program as it is, made for the check or cited from the record, and the copy's run) both completing the task\n"
     "  with both principles met.",
     "the sentence on what the library records as preserved"),
)
SAME_START = " (the same registered start as {others}: the runs on record from it are listed with each of them)"


def curator_text(text: str) -> str:
    """A Curator's task of the fifth version with what a registration that cites runs changes: how the original side of a replacement check is made."""
    for old, new, what in CURATOR_SWAPS:
        if text.count(old) != 1:
            raise ValueError(f"a registration that cites runs changes {what}, which the text holds {text.count(old)} times")
        text = text.replace(old, new)
    return text
