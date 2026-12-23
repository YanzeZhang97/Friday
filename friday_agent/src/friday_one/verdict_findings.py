"""What the Actor's verdict message carries under ``quality.verdict_feedback``, from the evaluation that judges the campaign. **Host-side.**

Friday 1.0.1, track F. :func:`for_the_actor` is the one place where the Host's own attribution of a verdict run
(:mod:`friday_one.quality_attribution`, host-only: it holds measures, references and control steps) meets a text a
role reads. What passes is what :func:`friday_one.verdict_feedback.told` composes and nothing else: a phrase of a
closed list for the kind of a finding, the thing named by the Actor's own planner step or tool call in which its
program took hold of it, and the Actor's own planner step and tool call in which the finding arose. No row of the
attribution, no measure, no reference, no control step and no name of the simulator's is returned.

At the option's default (``words``) nothing is read and the mapping returned is the one Friday 1.0 tells, key for
key, so the verdict message is 1.0's byte for byte. Above it, the run's evaluation of the version the campaign
registers (``handling.v<version>.json`` in the Host's folder of the run; version 11 today, and the same path for a
candidate if one is registered later), its contact evidence and its public record are read; where one of them is
missing or they are not of one run, the words are told with ``decided_by`` saying that it is not available, and
the verdict itself is never held up. The cost is one reading of the run's evidence and record, well under a
second of the Host's CPU a verdict run; no episode and no token beyond the few tens the message grows by.
"""

from __future__ import annotations

import gzip
import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from friday_one import methods, verdict_feedback
from friday_one.methods.quality import VERDICT_FEEDBACK

EVIDENCE_FILE = "contact_evidence.v2.npz"
RECORD_FILE = "record.jsonl"


def level_of(campaign: Any) -> str:
    return str(methods.value(campaign, VERDICT_FEEDBACK))


def version_of(campaign: Any) -> int:
    """The evaluation version whose findings are told: the one the campaign registers. ``KeyError`` for a campaign that
    registers none the Host can judge by: its findings are told by no other version (the verdict's words are told all the same)."""
    from friday_agent import evaluation_versions

    raw = getattr(campaign, "evaluation_version", None) if not isinstance(campaign, Mapping) else campaign.get("evaluation_version")
    return evaluation_versions.judge(raw).version


def system_text(campaign: Any, page: str) -> str:
    """The Actor's system text under the campaign's level: the page itself at ``words``."""
    return verdict_feedback.system_text(page, level_of(campaign))


def _evaluation(host: Path, version: int) -> dict[str, Any]:
    from friday_agent import evaluation_versions

    stored = host / evaluation_versions.file_of(version)
    if stored.is_file():
        return json.loads(stored.read_text(encoding="utf-8"))
    with gzip.open(host / f"{stored.name}.gz", "rt", encoding="utf-8") as text:
        return json.load(text)


def _whole(value: Any) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def findings_of(run: Any, version: int) -> tuple[list[dict[str, Any]], dict[str, str], list[dict[str, Any]], list[dict[str, Any]]]:
    """The findings of a scored run with how each thing is named to the Actor and the executed steps of its own record. Host-only."""
    from friday_agent import contact_evidence_v2
    from friday_one import quality_attribution as attribution

    host = Path(run.host_dir)
    evaluation = _evaluation(host, version)
    rows = attribution.attribute(contact_evidence_v2.load(host / EVIDENCE_FILE), evaluation)
    steps: list[dict[str, Any]] = []
    calls: list[dict[str, Any]] = []
    record = Path(run.directory) / RECORD_FILE if getattr(run, "directory", None) is not None else None
    if record is not None and record.is_file():
        with record.open(encoding="utf-8") as lines:
            kept = [json.loads(line) for line in lines if line.strip()]
        for row in kept:  # the record's counters are whole numbers, also where a record wrote them as text
            if "step_index" in row:
                row["step_index"] = _whole(row["step_index"]) or 0
        steps, calls = attribution.planner_steps(kept), attribution.action_calls(kept)
    names: dict[str, str] = {}
    for thing in {str(row["thing"]) for row in rows if row.get("thing") is not None}:
        grasps = (evaluation.get("things") or {}).get(thing, {}).get("grasps") or []
        if not grasps:
            continue  # never taken hold of: told as another object
        at = max(int(grasps[0]["squeezed_from"]), 1)
        step = next((steps[position].get("index") for position in attribution.executed_in([at, at], steps)), None)
        call = next((calls[position].get("call_index") for position in attribution.executed_in([at, at], calls)), None)
        names[thing] = verdict_feedback.held_name(planner_step=_whole(step), tool_call=_whole(call))
    return rows, names, steps, calls


def for_the_actor(campaign: Any, run: Any, words: Mapping[str, Any]) -> dict[str, Any]:
    """The ``verdict`` mapping of the Actor's verdict message for a valid verdict run, under the campaign's level.

    ``words`` is what Friday 1.0 tells (``completed``, ``principle_1``, ``principle_2``); at ``words`` it is returned
    as it is and nothing is read.
    """
    level = level_of(campaign)
    if level == "words":
        return dict(words)
    if all(words.get(key) == "met" for key in ("principle_1", "principle_2")):
        return verdict_feedback.told(words, level)
    try:
        rows, names, steps, calls = findings_of(run, version_of(campaign))
    except Exception:  # noqa: BLE001 - whatever keeps the findings from being read (no file, a broken one, not of one run), the verdict is told all the same
        return {**verdict_feedback.told(words, "words"), "decided_by": verdict_feedback.UNAVAILABLE}
    return verdict_feedback.told(words, level, findings=rows, names=names, planner_steps=steps, calls=calls)
