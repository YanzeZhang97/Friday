"""The campaign report of Friday 1.0: every figure the commission asks for, read from one campaign directory's records.

    python -m friday_one.campaign_report DIR [--out DIR]

Reads only ``DIR``: the campaign's log and each task's (``events.jsonl``, ``tasks/T<k>/events.jsonl``), ``metrics.jsonl``,
both ledgers, ``holds.jsonl``, the episodes' index (``episodes/runs.jsonl``) and the run summaries it names, each
conversation's record (``conversation.json``, its turn records, its tools record, the kept transcripts), the Actor's
Host state, the submissions' skill models, the curation store (read from a copy: nothing of ``DIR`` is written),
``provenance/`` and ``usage/``. No simulator, session or service. Writes ``report.json`` and ``report.md`` to ``--out``
(default ``DIR/report``), and of a learning campaign the store of every attempt beside them (``attempts/``: :mod:`friday_one.attempt_store`).

A figure the records cannot give is ``null`` and its reason is in ``why_null`` under the figure's path (``tasks.T<k>.…``
is the task's item of ``efficiency.per_task``, ``experiment.…`` is ``efficiency.experiment``, and a list's item is named
by its ``T`` or ``entry``); a count with records behind it may be 0. Efficiency (times, tokens, episodes) and learning (questions, counterexamples, the
library) are kept in separate sections. :data:`COVERAGE` says where each figure is recorded, or that it is not.
"""

from __future__ import annotations

import argparse
import datetime
import json
import shutil
import sys
import tempfile
import traceback
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from . import attempt_store, claim_evidence, code_origin, conditions, efficiency, evidence_account, figures, given_programs, later_records, observed, provenance, retested, reuse_facts, task_account, task_order, time_ledger
from . import outcome as kept_programs  # track U: what is kept of a task without an accepted program
from .accounting import REPLACEMENT_KINDS, GateOutcome, Measure, Rate, ReuseKind, SuccessKind, Tally, UseFact, gate_outcome, refuse_folded
from .events import EventLogCorrupt
from .metrics import gate_waits
from .retested import UNTESTED_AGAIN

ROLES = ("actor", "proposer", "curator")
CLASSES = ("look", "practice", "verdict", "ordinary", "retest", "trial", "curator", "final")
PERCEPTION = ("look", "segment", "points", "measure", "ik", "probe")
CODE_TOOLS = ("Write", "Edit", "MultiEdit", "NotebookEdit")
HOLD_KINDS = ("subscription_hold", "operator_pause", "interruption", "services_hold")

REFERENCES = {"source": "No historical comparisons in the workstation package", "columns": {}}
CONDITIONS = Path(__file__).resolve().parents[2] / "configs" / "conditions"  # the reference columns' conditions records
RECORD_OF = {"ASPIRE": "exp5-aspire", "Friday Draft": "exp5-friday-draft", "Friday Starter": "exp5-friday-starter"}
RESOLVED_MEANS = {
    "ASPIRE": "tasks whose final program passed 0.8 or more of its held-out starts by the benchmark's predicate at the first step it holds",
    "Friday Draft": "tasks whose first program was frozen by a verdict run with both principles met, without a practice run before it, and whose closing program passed its ordinary start",
    "Friday Starter": "tasks whose first program was frozen by a verdict run with both principles met, without a practice run before it, and whose closing program passed its ordinary start",
}
FOOTNOTE = (
    "What differs from the reference columns: Friday 1.0 lets the Actor make practice runs from the task's registered start before "
    "its verdict runs, so its 'resolved' is practice-assisted and not the exp5 figure (the ordinary-start run is the "
    "nearest one; the final verification on fresh starts has no counterpart there); scoring is evaluation version 11; resolution follows the first-program "
    "rule with the practice runs stated beside it; episodes are counted by class (look, practice, verdict, ordinary, retest, trial, "
    "curator, final) and the reference columns give one total of their own classes; hours are given as wall time and as intrinsic "
    "time (wall time less the recorded holds), and the reference figure is set beside the wall time."
)


def footnote(evaluation_version: Any) -> str:
    """:data:`FOOTNOTE` with the evaluation version the campaign registers (a row of ``friday_agent.evaluation_versions.TABLE``):
    under 11 the text itself, letter for letter. A version the Host cannot judge by is named as such, never as 11."""
    from friday_agent import evaluation_versions

    todays = f"scoring is evaluation version {evaluation_versions.BASE}"
    if FOOTNOTE.count(todays) != 1:
        raise ValueError("the footnote no longer names the evaluation version once")
    if type(evaluation_version) is int and evaluation_version in evaluation_versions.TABLE:
        return FOOTNOTE.replace(todays, f"scoring is evaluation version {evaluation_version}")
    return FOOTNOTE.replace(todays, f"the campaign registers evaluation version {evaluation_version!r}, which is none the Host can judge by ({evaluation_versions.told()})")

COVERAGE: tuple[tuple[str, str], ...] = (
    ("time to first code write", "kept transcripts (host/transcripts/*.jsonl): first Write/Edit of a .py file, from the task's first event"),
    ("time to first accepted program", "task log: done time of the verdict run whose judgement is frozen"),
    ("time to the first program executed; to the first run that completed the goal", "task log: done time of the first valid run of the Actor's program; of the first valid run whose verdict or evaluation.json says the goal held at the end (practice included)"),
    ("monitor checks made, raised, answered, by run class", "each run's public record.jsonl, its monitor rows (validity.reasons monitor_error)"),
    ("answers cut at the output maximum; compactions", "kept transcripts (stop_reason max_tokens); the turns' stream.jsonl (compact_boundary)"),
    ("size of a run's records", "summary.json resources (public_bytes, host_only_bytes) as the run ended"),
    ("time to first run with both principles met", "task log: done time of the first valid formal run of the task's program (verdict, ordinary, retest, final) with met"),
    ("wall time", "task log: first event to machine:settle done (campaign: first to last event of the campaign log)"),
    ("holds: subscription hold, operator pause, interruption", "holds.jsonl rows the machine writes at a start, one per stop since the last start (kind, start, end); a usage_hold stop, the machine's or the preflight's of `run`, is subscription_hold"),
    ("external delays: GPU wait, services hold, disk below its floor", "episodes/runs.jsonl gpu_wait_s per run; holds.jsonl rows of kind services_hold; "
     "holds.jsonl machine rows noted disk_below:* and the GPU gate rows' by_reason disk_below:* (within the GPU wait)"),
    ("where the wall time went (a partition that sums to it)", "time_ledger: holds.jsonl, episodes/runs.jsonl, each run's timing.jsonl (a row's arrival and its writing), tools.jsonl call rows, the task log's turn steps"),
    ("intrinsic time", "wall time less the union of the holds and external delays within it"),
    ("active model time per role", "each process's step of the client's result.duration_api_ms within its client session (the counter runs on over a resumed session), from the ledger's session_end raw.result (a stand-in writes none: null); the client's wall less the Host's tool seconds is given apart"),
    ("Host processing time", "derived: wall time outside every turn, episode and hold (no record of its own)"),
    ("simulator time by episode class", "episodes/runs.jsonl episode_s, class from the task log's run steps"),
    ("GPU waiting time", "episodes/runs.jsonl gpu_wait_s (the gate's kind gpu rows of holds.jsonl as well); per role beside it, the share its calls noted (tools.jsonl call rows' gpu_wait_s), which a turn's wall clock leaves out"),
    ("budget and full tokens per role", "each client process's own usage: sessions-ledger.jsonl session_end raw.usage_reading.charge (28161d6: the increment of modelUsage over what the client carried in); a ledger written before it read again by friday_one.sessions.recount; the ledger's charge (budget_tokens, full_usage_tokens; before 28161d6 the client's modelUsage, cumulative over a resumed session) beside it"),
    ("budget and full tokens per stage", "the stage of each conversation.json turn row (a row without one is placed by time within its turn step; stage_from says how often), the own usage of its ledger sessions; a row a kill cut (no tokens of its own) is counted in cut_attempts"),
    ("turns", "conversation.json turns (every process attempt) and the task log's done turn steps"),
    ("client processes", "conversation.json turns[].ledger_sessions"),
    ("refused checks", "the Actor's host/actor/state.json: earlier[].checks of each closed stage and checks of the current one"),
    ("verdict runs, revisions (first-program, challenge, late)", "task log: run steps, machine:first_judged, actor_submission by stage, challenge_revision, machine:late"),
    ("episodes by class", "task log run steps (class by role and stage), retests named by retest_read and machine:late"),
    ("practice runs before the first and before the accepting verdict", "machine:first_judged"),
    ("monitor thresholds shown / stated not shown", "actor_submission.monitor_thresholds of the final program's submission"),
    ("perception queries by tool and their Host seconds", "tools.jsonl call rows of the Actor and the Proposer (their tokens are not separable from the turn's)"),
    ("outcome, quality failures by principle, final verification", "machine:settle, machine:first_judged, run steps' verdicts, F:done"),
    ("ordinary-start figure", "the first valid run:host:ordinary:<n> (met / unsuccessful with what failed), invalid (runs made, none valid: why, from the run record, the episodes' index and its summary), missing (none made: unresolved before it, or stopped); later runs from that start (by its seed, or a retest_read naming it) apart as after revisions"),
    ("final-program provenance: the library authored with, released after curation, run in the final evaluation", "machine:open, machine:settle and F:T<k>:relink; store/releases/L<n>.json (its SHA-256 and offers: entry, version); the package's registration (manifest SHA-256); each bundle's assembled/reuse_record.json and program.py (copy hashes)"),
    ("library size before and after, what the cycle changed", "store/releases/L<n>.json offered; machine:curate result"),
    ("Proposer: questions, valid trials, three nested counts", "proposer_question, proposer_trial_read (reading.counterexample), challenge_revision (cites, code_changed, scope_changed), retest_read"),
    ("counterexamples repaired by the Actor", "retest_read met after a challenge_revision citing the trial; machine:late taken"),
    ("what each claim of a task's last program was credited with at submission", "forms.json claims of its session, as the submission wrote it when the declaration was frozen; nothing writes it again"),
    ("the evidence of every claim of every program on record: five kinds by group of runs, a library skill once", "evidence_account.account, read anew for the report: the formal runs the tasks' logs say were done, each one's public record.jsonl "
     "and the program its session holds; the held-out starts in a part of their own (host_only.held_out_claims)"),
    ("every attempt on record, how each was read, what counts once, and every search", "attempt_store: attempts/ beside the report (host_only.attempts), from the tasks' logs, the runs' public records and the Host's own of each run; "
     "no run from a held-out start is opened"),
    ("conditions and effects changed with execution evidence cited", "actor_submission.change.evidence and the submissions' actor_out/skill_model.json compared in order"),
    ("per entry: admitted, replacement verification, runtime invocation, planner selection, state, reason, route", "the curation store's rows, experiments and releases (reuse_facts.facts): one outcome per experiment, the ways of reuse apart; state, reason and route from curation.states.derive_all"),
    ("an entry in the final programs of later tasks: selected, entered and what it returned, effects confirmed, reliance shown or why not", "curation.reliance.facts_of_use: the store's rows and experiments, the rounds' accounts in the "
     "tasks' logs, the status in the runs' public records; that an exact version is verified across tasks is the rule's word (curation.states.rule_v)"),
    ("verified with and without the independent route", "curation.states.counts"),
    ("verified entries under review; conflicts disposed of by attribute_elsewhere and conflicts left open at a closing, by round", "curation.states.counts (a conflict is open on the entry's "
     "version); the store's events; conflicts_left_open of the round's funnel in the curate:release step (Friday 1.0.1; earlier records do not say)"),
    ("the funnel with reasons; hypotheses unverified", "curation.metrics.funnel (its reasons as the store gives them); derived hypothesis states; experiments by kind and outcome (with a reason field when the store has one)"),
    ("reuse, four kinds apart: direct library calls, copied or adapted components, operator kit code, planner skill reuse", "static: the Host's record of each final program (provenance/T<k>.json: kit, kit_adapted, library, library_adapted, task), with the copies of the release's other functions it was not given (provenance.completed), or the same reading made again from the program's sources and its package (provenance.of_bundle); the library's code by the way it came: linked by name, copied unchanged, copied and edited, with lines; at run time: library calls from the final runs' summaries (shared_calls); library skills a planner entered: the ledger's selected rows by whose program ran (reuse_facts)"),
    ("run-time calls of kit and task functions", "NOT RECORDED, by decision: the call watch watches library functions only and is in the hashed tree"),
    ("cost per verified item by route", "store experiments' costs (episodes) and the runs they name (simulator seconds); tokens per round from store/curation/rounds.json (turns, budget_tokens, full_tokens; else the curate:release step's tokens), given beside the items the round closed and never split between them"),
    ("whether later tasks cost less", "the per-task series of budget tokens, episodes and intrinsic hours (no claim)"),
)


# ---------------------------------------------------------------------------------------------- reading
def _jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    told = []
    for line in path.read_text(encoding="utf-8").split("\n"):  # a line ends at a newline alone, as the log itself reads
        try:
            item = json.loads(line)
        except ValueError:
            continue
        if isinstance(item, dict):
            told.append(item)
    return told


def _json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _time(stamp: Any) -> float | None:
    if isinstance(stamp, (int, float)) and not isinstance(stamp, bool):
        return float(stamp)
    if isinstance(stamp, str):
        try:
            return datetime.datetime.fromisoformat(stamp.replace("Z", "+00:00")).timestamp()
        except ValueError:
            return None
    return None


def union(intervals: Iterable[tuple[float, float]], start: float | None = None, end: float | None = None) -> float:
    """Seconds covered by the union of ``intervals`` (clipped to ``[start, end]`` when given)."""
    clipped = []
    for a, b in intervals:
        a, b = (a if start is None else max(a, start)), (b if end is None else min(b, end))
        if b > a:
            clipped.append((a, b))
    total, current = 0.0, None
    for a, b in sorted(clipped):
        if current is None or a > current[1]:
            if current is not None:
                total += current[1] - current[0]
            current = [a, b]
        else:
            current[1] = max(current[1], b)
    return total + (current[1] - current[0] if current is not None else 0.0)


def rule_params(raw: Mapping[str, Any]) -> Any:
    """The numbers of the rule of verification as the campaign registers them, read as its round reads them (``quotas.curator``)."""
    from friday_one.curation import states

    quotas = (raw.get("quotas") or {}).get("curator") or {}
    return states.Params(n_ind=int(quotas.get("n_ind", 2)), tasks_for_verified=int(quotas.get("tasks_for_verified", 2)), repairs=int(quotas.get("repairs_at_confirmation", 1)))


def ratio(numerator: Any, denominator: Any) -> float | None:
    if not isinstance(numerator, (int, float)) or not isinstance(denominator, (int, float)) or not denominator:
        return None
    return numerator / denominator


def run_class(sid: str, outputs: Mapping[str, Any], retests: set[str]) -> str:
    """The class of one run step of a task's log (``run:<role>:<stage>:<n>`` or ``machine:look``)."""
    if sid == "machine:look":
        return "look"
    parts = sid.split(":")
    role, stage = (parts[1], parts[2]) if len(parts) >= 4 else ("?", "?")
    name = (outputs.get("run") or {}).get("name")
    if role == "actor":
        return "verdict" if outputs.get("formal") else "practice"
    if role == "proposer":
        return "trial"
    if role == "curator":
        return "curator"
    if role == "host":
        if stage == "ordinary":
            return "ordinary"
        if stage.startswith("final"):
            return "final"
        if stage.startswith("control-"):
            return "final_control"
        if stage.startswith(("challenge", "late")) or name in retests:
            return "retest"
    return f"other:{role}:{stage}"


REMOVED = {  # keys of 1.0's report that folded unlike things or were named for another, and where they stand; no key kept its name with another meaning
    "efficiency.experiment.final_fresh_met": "figures.success.final_robustness; 1.0's own number in figures.registered_against_corrected",
    "efficiency.experiment.resolved_practice_assisted": "figures.success.practice_assisted; 1.0's own number in figures.registered_against_corrected",
    "comparison.friday_1_0.final_fresh_met": "comparison.friday_1_0.final_fresh",
    "comparison.friday_1_0.resolved": "comparison.friday_1_0.practice_assisted",
    "comparison.references[].resolved": "comparison.references[].tasks_resolved",
    "learning.per_task.*.claims": "learning.per_task.*.credited_at_submission, the same counts under the name of what they are; what the runs on record show of each claim is learning.claims_on_record",
    "learning.library.effectiveness.*.four_facts": "learning.library.effectiveness.*.four_facts_registered_1_0 (as 1.0 counted) and figures.reuse (apart)",
    "learning.library.entries[].replacement_verification": "learning.library.entries[].registered_1_0.replacement_verification",
    "learning.library.entries[].direct_planner_selection": "learning.library.entries[].registered_1_0.direct_planner_selection",
    "learning.library.reuse_by_origin.*.direct_planner_skill_reuse": "learning.library.reuse_by_origin.*.planner_skill_reuse, by the way of reuse",
}


class Campaign:
    """What one campaign directory holds, read once."""

    def __init__(self, directory: Path) -> None:
        self.dir = Path(directory)
        self.raw = _json(self.dir / "campaign.json") or {}
        self.events = _jsonl(self.dir / "events.jsonl")
        self.tasks: list[str] = task_order.met(self.raw, self.events)
        self.as_met = {**self.raw, "tasks": self.tasks} if self.tasks else self.raw  # the registration, with its tasks in the order they were taken
        self.task_events = {k: _jsonl(self.dir / "tasks" / f"T{k}" / "events.jsonl") for k in range(1, len(self.tasks) + 1)}
        self.holds = _jsonl(self.dir / "holds.jsonl")
        self.index = _jsonl(self.dir / "episodes" / "runs.jsonl")
        self.episodes = {row["run"]: row for row in self.index if row.get("entry") == "episode" and row.get("run")}
        self.metrics = _jsonl(self.dir / "metrics.jsonl")
        ledger = _jsonl(self.dir / "sessions-ledger.jsonl")
        self.session_role = {row["session"]: row.get("role") for row in ledger if row.get("entry") == "session_start"}
        self.session_end = {row["session"]: row for row in ledger if row.get("entry") == "session_end"}
        self.own = own_usages(self.dir / "sessions-ledger.jsonl", ledger)
        self.usage = _jsonl(self.dir / "usage" / "readings.jsonl")

    def done(self, events: list[dict[str, Any]], sid: str) -> dict[str, Any] | None:
        for event in reversed(events):
            if event.get("kind") == "step_done" and event.get("step") == sid:
                return event
        return None

    def outputs(self, events: list[dict[str, Any]], sid: str) -> dict[str, Any] | None:
        event = self.done(events, sid)
        return None if event is None else dict(event.get("outputs") or {})

    def conversation(self, k: int, role: str) -> dict[str, Any] | None:
        return _json(self.dir / "tasks" / f"T{k}" / role / "conversation.json")


# ---------------------------------------------------------------------------------------------- the report
class Report:
    def __init__(self, campaign: Campaign) -> None:
        self.c = campaign
        self.why_null: dict[str, str] = {}
        self.runs: dict[str, list[dict[str, Any]]] = {}  # each opened task's runs in order, for the typed figures and the time partition

    def null(self, path: str, why: str) -> None:
        self.why_null[path] = why
        return None

    # ------------------------------------------------------------------ one task
    def task(self, k: int) -> dict[str, Any]:
        c, events = self.c, self.c.task_events[k]
        task = c.tasks[k - 1]
        P = f"tasks.T{k}"
        if not events:
            return {"task": task, "T": f"T{k}", "opened": False}
        begin = float(events[0]["time"])
        settle = c.done(events, "machine:settle")
        end = float(settle["time"]) if settle else float(events[-1]["time"])
        settled = dict(settle["outputs"]) if settle else None
        first = c.outputs(events, "machine:first_judged") or {}
        retests = {str(event.get("run")) for event in events if event.get("kind") == "retest_read"}
        late = c.outputs(events, "machine:late") or {}
        retests |= {str(item.get("run")) for item in late.get("retests") or () if item.get("run")}
        runs = []
        kept = c.outputs(events, kept_programs.STEP)  # track U: the Host's runs of a program kept of an unresolved task are classes of their own (``kept_<class>``)
        for event in events:
            if event.get("kind") == "step_done" and (str(event.get("step")).startswith("run:") or event.get("step") == "machine:look"):
                outputs = dict(event.get("outputs") or {})
                runs.append({"sid": event["step"], "outputs": outputs, "time": float(event["time"]), "class": kept_programs.class_of(run_class(event["step"], outputs, retests), kept),
                             "name": (outputs.get("run") or {}).get("name")})
        self.runs[f"T{k}"] = runs
        by_class = Counter(run["class"] for run in runs)
        episodes = {name: by_class.get(name, 0) for name in CLASSES}
        episodes.update({name: count for name, count in by_class.items() if name not in CLASSES})

        # times
        times: dict[str, Any] = {"wall_s": end - begin, "settled": settle is not None}
        code = self._first_code_write(k)
        times["to_first_code_write_s"] = code - begin if code is not None else self.null(f"{P}.times.to_first_code_write_s", "no kept transcript of the Actor shows a .py file written")
        accepted = next((run["time"] for run in runs if run["class"] == "verdict" and run["outputs"].get("judgement") == "frozen"), None)
        times["to_first_accepted_s"] = accepted - begin if accepted is not None else self.null(f"{P}.times.to_first_accepted_s", "no verdict run froze a program")
        own_runs = [run for run in runs if run["class"] in ("practice", "verdict") and run["outputs"].get("valid")]
        times["to_first_executed_program_s"] = own_runs[0]["time"] - begin if own_runs else self.null(f"{P}.times.to_first_executed_program_s", "no valid run of a program of the task's Actor")
        completed = next((run["time"] for run in runs if run["class"] in ("practice", "verdict", "ordinary", "retest", "final") and self._completed(run)), None)
        times["to_first_completed_s"] = completed - begin if completed is not None else self.null(f"{P}.times.to_first_completed_s", "no run of the task's program is on record as completing the goal")
        success = next((run["time"] for run in runs if run["class"] in ("verdict", "ordinary", "retest", "final") and run["outputs"].get("valid") and run["outputs"].get("met")), None)
        times["to_first_success_s"] = success - begin if success is not None else self.null(f"{P}.times.to_first_success_s", "no valid formal run of the task's program completed with both principles met")
        machine_holds = [row for row in c.holds if row.get("kind") in HOLD_KINDS and row.get("start") is not None and row.get("end") is not None]
        holds: dict[str, Any] = {}
        for kind in HOLD_KINDS:
            holds[kind] = union(((float(row["start"]), float(row["end"])) for row in machine_holds if row["kind"] == kind), begin, end)
        names = {run["name"] for run in runs if run["name"]}
        index_rows = [c.episodes[name] for name in names if name in c.episodes]
        waits = gate_waits(c.episodes.values(), begin, end)
        if not waits and index_rows and all(row.get("gpu_wait_s") is None for row in index_rows):
            holds["gpu_wait"] = self.null(f"{P}.times.holds_s.gpu_wait", "no episode of the task went through a GPU gate (gpu_wait_s is null on every run)")
        else:
            holds["gpu_wait"] = union(waits, begin, end)
        times["holds_s"] = holds
        times["external_delays_s"] = {"gpu_wait": holds["gpu_wait"], "services_hold": holds["services_hold"], "disk_below": self._disk_below(begin, end, names)}
        if holds["gpu_wait"] is None:
            self.null(f"{P}.times.external_delays_s.gpu_wait", self.why_null[f"{P}.times.holds_s.gpu_wait"])
        held = union([(float(row["start"]), float(row["end"])) for row in machine_holds] + waits, begin, end)
        times["intrinsic_s"] = end - begin - held
        episode_spans = [(float(row["asked"]), float(row["ended"])) for row in index_rows if row.get("asked") is not None and row.get("ended") is not None]
        turn_spans = self._turn_spans(events)
        busy = union([(a, b) for a, b, _sid in turn_spans] + episode_spans + [(float(row["start"]), float(row["end"])) for row in machine_holds] + waits, begin, end)
        times["host_processing_s"] = end - begin - busy
        sim: dict[str, Any] = {}
        for run in runs:
            row = c.episodes.get(run["name"]) or {}
            if isinstance(row.get("episode_s"), (int, float)):
                sim[run["class"]] = sim.get(run["class"], 0.0) + float(row["episode_s"])
        times["simulator_s_by_class"] = sim
        times["gpu_wait_s"] = holds["gpu_wait"]

        times["partition"] = time_ledger.of_task(c.dir, k, holds=c.holds, episodes=c.episodes)

        roles = {role: self._role(k, role, turn_spans, P) for role in ROLES}
        for role in ROLES:  # a run's wait at the GPU gate, and the share of it the role's calls noted (the turn's wall clock leaves that out)
            waited = [float((c.episodes.get(run["name"]) or {}).get("gpu_wait_s") or 0.0) for run in runs if run["sid"].split(":")[1:2] == [role]]
            noted = [float(row["gpu_wait_s"]) for row in self._tool_rows(k, role) if isinstance(row.get("gpu_wait_s"), (int, float))]
            roles[role]["gpu_wait_of_its_runs_s"] = sum(waited)
            roles[role]["gpu_wait_noted_on_its_calls_s"] = sum(noted)
        perception = self._perception(k)
        verdicts = [run for run in runs if run["class"] == "verdict"]
        submissions = [event for event in events if event.get("kind") == "actor_submission"]
        stage_of = lambda event: str(event.get("stage") or "")  # noqa: E731
        revisions = {"first_program": first.get("revisions") if first else self.null(f"{P}.counts.revisions.first_program", "the first program was not judged"),
                     "challenge": sum(1 for event in submissions if stage_of(event).startswith("challenge")),
                     "late": sum(1 for event in submissions if stage_of(event).startswith("late"))}
        state = _json(c.dir / "tasks" / f"T{k}" / "actor" / "host" / "actor" / "state.json") or {}
        checks = self._checks(state, f"{P}.counts.checks")
        checks["tool_calls_refused"] = self._refused_calls(k)
        final_hash = (settled or {}).get("final_bundle_hash")
        final_label = ((settled or {}).get("final_bundle") or {}).get("label")
        thresholds = next((event.get("monitor_thresholds") for event in reversed(submissions)
                           if isinstance(event.get("monitor_thresholds"), Mapping) and event.get("bundle_hash") in (final_hash, None)), None)
        quality = Counter()
        for run in runs:
            verdict = run["outputs"].get("verdict") or {}
            for name, word in (verdict.get("principles") or {}).items():
                if word != "met":
                    quality[f"{run['class']}:{name}:{word}"] += 1
        ordinary = [run for run in runs if run["class"] == "ordinary"]
        finals = {run["sid"].split(":")[2][len("final-"):]: {"valid": run["outputs"].get("valid"), "met": run["outputs"].get("met"), "run": run["name"]}
                  for run in runs if run["class"] == "final"}
        outcome = {
            "resolved_practice_assisted": None if settled is None else bool(settled.get("resolved")),
            "unresolved_reason": None if settled is None or settled.get("resolved") else (first.get("why") or first.get("judgement") or "not judged"),
            "judgement": first.get("judgement"), "accepted_at_verdict": first.get("accepted_at_verdict"),
            "ordinary_start": ordinary_figure(ordinary, first=first, settled=settled, why_invalid=self._why_invalid),
            "ordinary_start_after_revisions": self._after_revisions(events, runs, ordinary),
            "quality_failures": dict(sorted(quality.items())),
            "final_verification": finals or self.null(f"{P}.outcome.final_verification", "no final verification run of this task's program"),
        }
        if settled is None:
            self.null(f"{P}.outcome.resolved_practice_assisted", "the task is not settled")
        library = self._library(settled, events)
        return {
            "task": task, "T": f"T{k}", "opened": True,
            "times": times, "roles": roles,
            "counts": {"verdict_runs": len(verdicts), "verdict_runs_counted": sum(1 for run in verdicts if run["outputs"].get("counted")),
                       "verdict_runs_invalid": sum(1 for run in verdicts if not run["outputs"].get("valid")), "revisions": revisions, "checks": checks,
                       "episodes_by_class": episodes, "episodes_invalid": sum(1 for run in runs if not run["outputs"].get("valid")),
                       "practice_runs_before_first_verdict": first.get("practice_runs_before_first_verdict"),
                       "practice_runs_before_accepting_verdict": first.get("practice_runs_before_accepting_verdict") if first.get("judgement") == "frozen"
                       else self.null(f"{P}.counts.practice_runs_before_accepting_verdict", "no verdict accepted the first program"),
                       "monitor_thresholds": thresholds if thresholds is not None else self.null(f"{P}.counts.monitor_thresholds", "no submission of the final program carries monitor_thresholds"),
                       "final_label": final_label},
            "perception": perception, "outcome": outcome, "library": library, "provenance": self._three_libraries(k, events, settled, first),
            "learning": self._learning(k, events, runs, roles),
        }

    def _three_libraries(self, k: int, events: list[dict[str, Any]], settled: Mapping[str, Any] | None, first: Mapping[str, Any]) -> dict[str, Any]:
        """The final program's libraries, apart: (a) the release the Actor had when it authored the program (offered at the
        task's opening), (b) the release after the task's curation, (c) what the final evaluation ran (the relinked
        program's bundle hash, the final release, each library function it carries with entry, version and copy hash);
        and whether (c)'s dependencies differ from (a)'s, and how."""
        P = f"tasks.T{k}.provenance"
        dev = self.c.dir / "run-root" / "host_only" / "dev"
        packages, releases = dev / "packages", self.c.dir / "store" / "releases"
        cold = (self.c.outputs(self.c.events, "C:L0") or {}).get("label")
        prefix = str(cold)[:-1] if isinstance(cold, str) and cold.endswith("0") else None

        def package_of(release: Any) -> str | None:
            return f"{prefix}{str(release)[1:]}" if prefix and isinstance(release, str) and release.startswith("L") else None

        def offered(release: Any) -> list[dict[str, Any]]:
            return list((_json(releases / f"{release}.json") or {}).get("offered") or ())

        opened = (self.c.outputs(events, "machine:open") or {}).get("library")
        final_bundle = (settled or {}).get("final_bundle") or first.get("bundle") or {}
        told: dict[str, Any] = {"static_by_origin_file": str(self.c.dir / "provenance" / f"T{k}.json")}
        authored = provenance.dependencies(Path(final_bundle["session_dir"]), offered(opened)) if final_bundle.get("session_dir") else None
        def pinned(recorded: Any, now: dict[str, Any]) -> dict[str, Any]:
            """A release's identity as the machine pinned it (6274f6e: ``authored_with`` at the opening, ``released_after`` at
            the settle, ``final_release`` at the relink) and whether the files on disk still read the same; read now when
            the record predates the fields."""
            if not isinstance(recorded, Mapping):
                return {**now, "identity_from": "read_now", "pinned_matches_now": None}
            keys = ("release", "release_file_sha256", "package", "package_manifest_sha256")
            return {**{key: recorded.get(key) for key in keys}, "identity_from": "pinned", "pinned_matches_now": all(recorded.get(key) == now.get(key) for key in keys)}

        def carried(deps: Mapping[str, Any] | None) -> dict[str, Any]:
            label = (deps or {}).get("package")
            return {"bundle_package": label, "bundle_package_manifest_sha256": provenance.release_identity(packages, releases, None, label)["package_manifest_sha256"]}

        told["authored_with"] = {**pinned((settled or {}).get("authored_with") or (self.c.outputs(events, "machine:open") or {}).get("authored_with"),
                                          provenance.release_identity(packages, releases, opened, package_of(opened))), **carried(authored),
                                 "bundle_hash": final_bundle.get("bundle_hash"), "label": final_bundle.get("label"),
                                 "dependencies": None if authored is None else authored["functions"]}
        if authored is None:
            self.null(f"{P}.authored_with.dependencies", "the task has no final program, or its bundle has no reuse record")
        after = (settled or {}).get("library")
        told["released_after_curation"] = {**pinned((settled or {}).get("released_after"), provenance.release_identity(packages, releases, after, package_of(after))),
                                           "entries_offered": self.library_size(after)}
        relink = self.c.outputs(self.c.events, f"F:T{k}:relink")
        if relink is None or not (relink.get("bundle") or {}).get("session_dir"):
            told["final_evaluation"] = self.null(f"{P}.final_evaluation", "the final verification has not relinked this task's program")
            told["final_differs_from_authored"] = self.null(f"{P}.final_differs_from_authored", "no final evaluation yet")
            return told
        bundle = relink["bundle"]
        final_release = relink.get("library") or (self.c.outputs(self.c.events, "F:done") or {}).get("library")
        ran = provenance.dependencies(Path(bundle["session_dir"]), offered(final_release))
        told["final_evaluation"] = {**pinned(relink.get("final_release"), provenance.release_identity(packages, releases, final_release, package_of(final_release))), **carried(ran),
                                    "bundle_hash": bundle.get("bundle_hash"), "label": bundle.get("label"), "relinked_from": bundle.get("relinked_from"),
                                    "same_bundle_as_authored": bundle.get("bundle_hash") == final_bundle.get("bundle_hash"),
                                    "dependencies": None if ran is None else ran["functions"]}
        told["final_differs_from_authored"] = provenance.compare(authored, ran)
        return told

    def _disk_below(self, begin: float, end: float, names: set[str] | None) -> float:
        """Seconds held for free disk space (63812ff): an orchestrator stop whose reason is ``disk_below:<floor>`` (or
        ``disk_not_readable``; ``holds.jsonl`` ``note``), as a held interval; and the time a GPU gate held an episode for it
        (a gate row's ``by_reason``, the task's runs only when ``names`` is given), which lies within the GPU wait."""
        disk = ("disk_below", "disk_not_readable")
        stops = union([(float(row["start"]), float(row["end"])) for row in self.c.holds if row.get("by") == "machine" and str(row.get("note") or "").startswith(disk)
                       and row.get("start") is not None and row.get("end") is not None], begin, end)
        at_gate = sum(float(value) for row in self.c.holds if row.get("kind") == "gpu" and (names is None or row.get("what") in names)
                      for reason, value in (row.get("by_reason") or {}).items() if str(reason).startswith(disk) and isinstance(value, (int, float)))
        return stops + at_gate

    def _completed(self, run: Mapping[str, Any]) -> bool:
        """Whether a valid run ended with the benchmark's goal: from its verdict, a practice run's from its own ``evaluation.json``."""
        outputs = run["outputs"]
        if not outputs.get("valid"):
            return False
        told = (outputs.get("verdict") or {}).get("completed")
        if told is None and run.get("name"):
            told = (_json(self.c.dir / "run-root" / "host_only" / str(run["name"]) / "evaluation.json") or {}).get("task_success")
        return bool(told)

    def _why_invalid(self, run: Mapping[str, Any]) -> list[str]:
        """Why a formal run is not valid: what its record, the episodes' index and its summary say."""
        outputs = run["outputs"]
        record = outputs.get("run") or {}
        why: list[str] = []
        if record.get("bundle_hash_ran") not in (None, outputs.get("bundle_hash")):
            why.append("the run ran another program than the one asked")
        row = self.c.episodes.get(str(run.get("name"))) or {}
        if row.get("refused"):
            why.append(f"refused: {row['refused']}")
        if row.get("cancelled"):
            why.append("cancelled")
        if row.get("exit") not in (None, 0):
            why.append(f"exit {row['exit']}")
        summary = _json(self.c.dir / "run-root" / "host_only" / str(run.get("name")) / "summary.json") or {}
        for reason in summary.get("invalid_reasons") or ():
            why.append(str(reason))
        if not record.get("summary") and not summary:
            why.append("no summary of the run")
        if not why:
            why.append("the run's record was valid and its verdict was not")
        return why

    def _after_revisions(self, events: list[dict[str, Any]], runs: list[dict[str, Any]], ordinary: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Runs from the ordinary start after the figure's run (a revision's retest from that start, the late revision's):
        reported apart, never the figure. Found by the start's seed (``machine:open``), and by a ``retest_read`` that names
        the ordinary start (a field ``start``/``start_kind``/``protected`` that says ``ordinary``) or retests the figure's run."""
        opened = self.c.outputs(events, "machine:open") or {}
        seed = ((opened.get("starts") or {}).get("ordinary") or {}).get("seed")
        own = {run["name"] for run in ordinary}
        named = {str(event.get("run")) for event in events if event.get("kind") == "retest_read"
                 and (any("ordinary" in str(event.get(key) or "") for key in ("start", "start_kind", "protected", "kind_of_start")) or event.get("of") in own)}
        told = []
        for run in runs:
            start = run["outputs"].get("start") or {}
            if run["class"] != "retest" or run["name"] in own:
                continue
            if run["name"] in named or (seed is not None and start.get("seed") == seed and not start.get("scene")):
                figure = ordinary_figure([run], first={"judgement": "frozen"}, settled={}, why_invalid=self._why_invalid)
                told.append({"run": run["name"], "stage": run["sid"].split(":")[2], "program": run["outputs"].get("bundle_hash"), "figure": figure["figure"],
                             "failed": figure.get("failed")})
        return told

    def _turn_spans(self, events: list[dict[str, Any]]) -> list[tuple[float, float, str]]:
        """Every attempt of every turn step: (start, end, step id)."""
        spans, open_at = [], {}
        for event in events:
            sid = str(event.get("step") or "")
            if not sid.startswith("turn:"):
                continue
            if event.get("kind") == "step_started":
                open_at[sid] = float(event["time"])
            elif event.get("kind") in ("step_done", "step_failed", "step_interrupted") and sid in open_at:
                spans.append((open_at.pop(sid), float(event["time"]), sid))
        last = float(events[-1]["time"]) if events else 0.0
        spans += [(at, last, sid) for sid, at in open_at.items()]
        return spans

    def _first_code_write(self, k: int) -> float | None:
        found = None
        place = self.c.dir / "tasks" / f"T{k}" / "actor" / "host" / "transcripts"
        for path in sorted(place.glob("*.jsonl")) if place.is_dir() else ():
            for item in _jsonl(path):
                message = item.get("message") if isinstance(item.get("message"), Mapping) else {}
                for block in message.get("content") or () if isinstance(message.get("content"), list) else ():
                    if isinstance(block, Mapping) and block.get("type") == "tool_use" and block.get("name") in CODE_TOOLS:
                        target = str((block.get("input") or {}).get("file_path") or "")
                        when = _time(item.get("timestamp"))
                        if target.endswith(".py") and when is not None and (found is None or when < found):
                            found = when
        return found

    def _role(self, k: int, role: str, spans: list[tuple[float, float, str]], P: str) -> dict[str, Any]:
        conversation = self.c.conversation(k, role)
        path = f"{P}.roles.{role}"
        if conversation is None:
            return {"turns": 0, "client_processes": 0, "budget_tokens": 0, "full_tokens": 0, "by_stage": {}, "stage_from": {"row": 0, "time": 0, "none": 0},
                    "stage_fallback_by_time_used": False, "model_s": self.null(f"{path}.model_s", "the role had no conversation in this task"),
                    "client_wall_less_host_tools_s": 0.0, "ledger_charged": {"budget_tokens": 0, "full_tokens": 0, "beyond_own_usage_budget_tokens": 0,
                                                                              "beyond_own_usage_full_tokens": 0}, "usage_from": {}}
        by_stage: dict[str, dict[str, int]] = {}
        budget = full = processes = charged = charged_full = 0
        api_ms: list[float] = []
        cumulative: dict[str, float] = {}
        derived = 0.0
        source = {"row": 0, "time": 0, "none": 0}
        usage_from: Counter = Counter()
        for turn in conversation.get("turns") or ():
            sessions = list(turn.get("ledger_sessions") or ())
            processes += len(sessions)
            for session in sessions:  # the totals: each process's own usage, by the sessions ledger (a cut attempt's is there only)
                own = self.c.own.get(session) or {}
                budget += own.get("budget_tokens") or 0
                full += own.get("full_tokens") or 0
                usage_from[own.get("from") or "none"] += 1
                ended = self.c.session_end.get(session) or {}
                charged += int(ended.get("budget_tokens") or 0)
                charged_full += int(ended.get("full_usage_tokens") or 0)
                raw = ended.get("raw") or {}
                api = ((raw.get("result") or {}) if isinstance(raw.get("result"), Mapping) else {}).get("duration_api_ms")
                if isinstance(api, (int, float)):  # the client's counter runs on over a resumed session: this process's is the step
                    sid = str(raw.get("session_id") or session)
                    before = cumulative.get(sid)
                    api_ms.append(float(api) - before if before is not None and api >= before else float(api))
                    cumulative[sid] = float(api)
            stage = turn.get("stage")
            if stage:
                source["row"] += 1
            else:  # a row written before turns named their stage: the turn step whose span holds its start
                started = _time(turn.get("started_at"))
                stage = next((sid.split(":")[2] for a, b, sid in spans if sid.split(":")[1] == role and started is not None and a - 1e-3 <= started <= b + 1e-3), None)
                source["time" if stage else "none"] += 1
                stage = stage or "unattributed"
            if not _cut(turn):  # an attempt a kill cut is counted in cut_attempts
                told = by_stage.setdefault(str(stage), {"turns": 0, "budget_tokens": 0, "full_tokens": 0})
                told["turns"] += 1
                told["budget_tokens"] += sum((self.c.own.get(session) or {}).get("budget_tokens") or 0 for session in sessions)
                told["full_tokens"] += sum((self.c.own.get(session) or {}).get("full_tokens") or 0 for session in sessions)
            record = None
            if turn.get("record"):
                where = Path(turn["record"])
                record = _json(where / "turn.json" if where.is_dir() else where)
            counters = (((record or {}).get("tools") or {}).get("counters") or {}).get("tools") or {}
            tool_s = sum(float(item.get("seconds") or 0) for item in counters.values())
            if isinstance(turn.get("wall_s"), (int, float)):
                derived += max(0.0, float(turn["wall_s"]) - tool_s)
        turns = len(conversation.get("turns") or ())
        model_s = sum(api_ms) / 1000.0 if api_ms else self.null(f"{path}.model_s", "no turn record carries the client's duration_api_ms (a stand-in client, or no turn)")
        rest = {"budget_tokens": budget - sum(item["budget_tokens"] for item in by_stage.values()),
                "full_tokens": full - sum(item["full_tokens"] for item in by_stage.values())}
        cut = [turn for turn in conversation.get("turns") or () if _cut(turn)]
        if cut or rest["budget_tokens"] or rest["full_tokens"]:  # the stage split sums to the ledger; what no turn row holds is a cut attempt's
            by_stage["cut_attempts"] = {"turns": len(cut), "stages": sorted({str(turn.get("stage") or "unattributed") for turn in cut}), **rest}
        return {"turns": turns, "client_processes": processes, "budget_tokens": budget, "full_tokens": full, "by_stage": by_stage, "stage_from": source,
                "stage_fallback_by_time_used": source["time"] + source["none"] > 0, "model_s": model_s, "client_wall_less_host_tools_s": derived,
                "ledger_charged": {"budget_tokens": charged, "full_tokens": charged_full, "beyond_own_usage_budget_tokens": charged - budget,
                                   "beyond_own_usage_full_tokens": charged_full - full},
                "usage_from": dict(usage_from)}

    def _checks(self, state: Mapping[str, Any], path: str) -> dict[str, Any]:
        """The Actor's checks by stage: each earlier stage's closing counts (``earlier[].checks``) and the current stage's."""
        by_stage: dict[str, Any] = {}
        for item in [*(state.get("earlier") or ()), state]:
            if not isinstance(item, Mapping) or not item.get("stage"):
                continue
            counts = item.get("checks")
            if isinstance(counts, Mapping):
                by_stage[str(item["stage"])] = {"passed": int(counts.get("passed") or 0), "refused": int(counts.get("refused") or 0)}
            else:
                by_stage[str(item["stage"])] = self.null(f"{path}.by_stage.{item['stage']}", "the stage's entry in the Actor's state has no checks (a record from before they were kept)")
        if not by_stage:
            self.null(f"{path}.passed", "the Actor's state is not on record")
            self.null(f"{path}.refused", "the Actor's state is not on record")
            return {"by_stage": {}, "passed": None, "refused": None}
        known = [item for item in by_stage.values() if item is not None]
        return {"by_stage": by_stage, "passed": sum(item["passed"] for item in known), "refused": sum(item["refused"] for item in known),
                "every_stage_known": len(known) == len(by_stage)}

    def _tool_rows(self, k: int, role: str) -> list[dict[str, Any]]:
        return [row for row in _jsonl(self.c.dir / "tasks" / f"T{k}" / role / "tools.jsonl") if row.get("op") == "call"]

    def _perception(self, k: int) -> dict[str, Any]:
        told: dict[str, Any] = {"note": "a perception query's tokens are part of its turn's and are not separable from them"}
        for role in ("actor", "proposer"):
            by_tool: dict[str, dict[str, Any]] = {}
            for row in self._tool_rows(k, role):
                if row.get("tool") in PERCEPTION:
                    item = by_tool.setdefault(row["tool"], {"calls": 0, "host_s": 0.0, "refused": 0})
                    item["calls"] += 1
                    item["host_s"] += float(row.get("duration_s") or 0.0)
                    item["refused"] += 1 if row.get("outcome") not in ("ok", None) else 0
            told[role] = by_tool
        return told

    def _refused_calls(self, k: int) -> dict[str, dict[str, int]]:
        told: dict[str, dict[str, int]] = {}
        for role in ROLES:
            counts = Counter(row.get("tool") for row in self._tool_rows(k, role) if row.get("outcome") not in ("ok", None))
            told[role] = dict(counts)
        return told

    def _library(self, settled: Mapping[str, Any] | None, events: list[dict[str, Any]]) -> dict[str, Any]:
        opened = self.c.outputs(events, "machine:open") or {}
        before = (settled or {}).get("previous") or opened.get("library")
        after = (settled or {}).get("library")
        curate = (self.c.outputs(events, "machine:curate") or {}).get("result") or {}
        return {"before": before, "after": after, "size_before": self.library_size(before), "size_after": self.library_size(after),
                "changed": (settled or {}).get("changed"), "offered": curate.get("offered"), "not_offered": curate.get("not_offered"),
                "funnel_of_the_round": curate.get("funnel")}

    def library_size(self, label: Any) -> int | None:
        if label == "L0" and not (self.c.dir / "store" / "releases" / "L0.json").is_file():
            return 0  # the cold library: no entry (campaign_initialized); a campaign that began with a given library has a record of it
        if not isinstance(label, str) or not label.startswith("L"):
            return None
        record = _json(self.c.dir / "store" / "releases" / f"{label}.json")
        return None if record is None else len(record.get("offered") or ())

    # ------------------------------------------------------------------ learning of one task
    def _learning(self, k: int, events: list[dict[str, Any]], runs: list[dict[str, Any]], roles: Mapping[str, Any]) -> dict[str, Any]:
        P = f"tasks.T{k}.learning"
        questions = [event for event in events if event.get("kind") == "proposer_question"]
        reads = [event for event in events if event.get("kind") == "proposer_trial_read"]
        valid = [event for event in reads if event.get("valid")]
        signs = [event for event in valid if (event.get("reading") or {}).get("counterexample")]
        revisions = [event for event in events if event.get("kind") == "challenge_revision"]
        changed = [event for event in signs if any(event.get("run") in (rev.get("cites") or ()) and (rev.get("code_changed") or rev.get("scope_changed") or rev.get("library_changed")) for rev in revisions)]
        # how each failing trial ended: the question's handled step (its last retest) when the log has one
        handled = {str(outputs.get("question")): outputs for event in events if event.get("kind") == "step_done" and str(event.get("step")).endswith(":handled")
                   for outputs in [dict(event.get("outputs") or {})] if outputs.get("question")}
        again = retested.account(events, None, look=retested.reader(self.c.dir))
        repair = self._repairs(events, signs, {row["run"]: row["shows"] for item in again["counterexamples"].values() for row in item["retests"]})
        repair["tested_again"] = {**again["counts"], "of_them_ask_a_change": sum(item["asks_a_change"] for item in again["counterexamples"].values()),
                                  "revisions": [{"revision": row["revision"], "taken": row["taken"], "retests": len(row["retests"]), "tested": len(row["tested"]),
                                                 "failures": sum(test["failed_before"] for test in row["retests"]), "failures_tested": len(row["failures_tested"])} for row in again["revisions"]]}
        by_question: dict[str, dict[str, Any]] = {}
        for event in revisions:
            for q in event.get("questions") or [event.get("question")]:
                into = by_question.setdefault(str(q), {"revisions": 0, "handed": [], "evidence": []})
                into["revisions"] += 1
                if event.get("handed") is not None:
                    into["handed"].append(event.get("handed"))
                into["evidence"] += list(event.get("evidence") or ())
        proposer = roles.get("proposer") or {}
        trial_episodes = sum(1 for run in runs if run["class"] == "trial")
        minutes = proposer.get("model_s") / 60.0 if isinstance(proposer.get("model_s"), (int, float)) else None
        nested = {}
        for name, n in (("showed_a_registered_sign", len(signs)), ("repaired", repair["repaired"])):
            per = {"budget_tokens_per": ratio(proposer.get("budget_tokens"), n), "model_minutes_per": ratio(minutes, n), "trial_episodes_per": ratio(trial_episodes, n)}
            for key, value in per.items():
                if value is None:
                    self.null(f"{P}.proposer.{name}.{key}", "no such counterexample" if not n else "the Proposer's model time is not recorded")
            nested[name] = {"count": n, **per}
        late = self.c.outputs(events, "machine:late") or {}
        return {
            "proposer": {"questions": len([q for q in questions if q.get("retest_of") is None]), "retest_questions": len([q for q in questions if q.get("retest_of") is not None]),
                         "valid_trials": len(valid), "trial_episodes": trial_episodes, **nested},
            "counterexamples": repair,
            "changed_code_or_scope_with_the_run_cited": len(changed),
            "late_counterexample": None if not late.get("counterexample") else {"run": late.get("counterexample"), "taken": bool(late.get("taken"))},
            "counterexamples_repaired_by_the_actor": repair["repaired"] + (1 if late.get("taken") else 0),
            "revisions_by_question": by_question,
            "failing_trials_ended": {q: told.get("ended") for q, told in handled.items()} if handled else None,
            "conditions_and_effects_changed_with_evidence": self._model_changes(k, events),
            "credited_at_submission": self._credited_at_submission(k, events),
            "protected_starts": self._protected(events, again["protected_counts"]) or self.null(f"{P}.protected_starts", "the task's log has no protected start (written before d741174)"),
        }

    def _model_changes(self, k: int, events: list[dict[str, Any]]) -> dict[str, Any]:
        """Conditions and effects of the skill model that a revision citing execution evidence changed, against the version
        before it; and the claims whose identity (``forms.json`` ``claims[label].identity``: the code the claim computes,
        its constants, bindings and dependencies) changed, when both versions record one."""
        dev = self.c.dir / "run-root" / "host_only" / "dev"
        previous: dict[str, Any] | None = None
        before: dict[str, Any] | None = None
        counted = {"revisions_with_evidence": 0, "conditions_changed": 0, "effects_changed": 0, "unreadable": 0,
                   "claim_identities_changed": 0, "claim_identities_compared": 0, "claim_identities_not_recorded": 0}
        for event in events:
            if event.get("kind") != "actor_submission":
                continue
            model = _json(dev / str(event.get("label")) / "actor_out" / "skill_model.json")
            items = _claims(model) if isinstance(model, Mapping) else None
            identities = _claim_identities(_json(dev / str(event.get("label")) / "forms.json"))
            evidence = list(((event.get("change") or {}).get("evidence")) or ())
            if evidence:
                counted["revisions_with_evidence"] += 1
                if items is None or previous is None:
                    counted["unreadable"] += 1
                else:
                    for kind in ("conditions", "effects"):
                        names = set(items[kind]) | set(previous[kind])
                        counted[f"{kind}_changed"] += sum(1 for name in names if items[kind].get(name) != previous[kind].get(name))
                if identities is None or before is None:
                    counted["claim_identities_not_recorded"] += 1
                else:
                    shared = set(identities) & set(before)
                    counted["claim_identities_compared"] += len(shared)
                    counted["claim_identities_changed"] += sum(1 for label in shared if identities[label] != before[label])
            if items is not None:
                previous = items
            if identities is not None:
                before = identities
        return counted

    def _repairs(self, events: list[dict[str, Any]], signs: list[dict[str, Any]], shows: Mapping[Any, str] | None = None) -> dict[str, Any]:
        """Each counterexample (a valid trial that showed a registered sign) and how it ended. Repaired: a revision taken
        (a challenge revision that passed, the late revision taken) met its scene in a valid retest, whether or not the
        trial was handed to a revision (309dc8a: a trial the program taken already meets is not handed again). ``shows``
        (:func:`friday_one.retested.account`, by the retest's run): a retest in which the change its scene asks for never came,
        was not as asked, or is not known to have come, is no repair, whatever the campaign's options decided by it. Beside it,
        how many of those were handed, how many met on retest without being handed; the rest not repaired, with why.

        A retest is traced to the trial by the run it followed (``before``, from the revisions' judged steps and the late
        revision's tested starts) or by its ``retest_read`` (``of``); protected-start reads (``start_kind``) are not
        counterexample retests. A trial was handed when a revision's handed start is its run, a retest of it, or its
        scene (the case of its question)."""
        before_of: dict[str, str] = {}
        tests: dict[str, dict[str, Any]] = {}
        taken: dict[Any, bool] = {}
        leaves: set[Any] = set()
        for event in events:
            if event.get("kind") == "challenge_revision" and event.get("revision") is not None:
                taken[event.get("revision")] = taken.get(event.get("revision"), False) or bool(event.get("passed"))
        handed_raw: list[tuple[Any, Any]] = []
        for event in events:
            step = str(event.get("step") or "")
            parts = step.split(":")
            if event.get("kind") == "step_done" and len(parts) >= 6 and parts[1] == "challenge" and parts[3] == "revision" and parts[-1] == "judged":
                outputs = event.get("outputs") or {}
                revision = outputs.get("revision", parts[4])
                taken[revision] = taken.get(revision, False) or bool(outputs.get("passed"))
                if outputs.get("rule") == "no_loss" and outputs.get("passed"):
                    leaves.add(revision)  # proposer.revision_rule: taken with the failures it did not repair on record
                for test in outputs.get("runs") or ():
                    if isinstance(test, Mapping) and test.get("run"):
                        if test.get("before"):
                            before_of[str(test["run"])] = str(test["before"])
                        tests[str(test["run"])] = {"valid": bool(test.get("valid")), "met": bool(test.get("valid")) and not test.get("signs") and not test.get("untested"),
                                                   "revision": revision, "untested": bool(test.get("untested"))}
            elif event.get("kind") == "step_done" and len(parts) == 5 and parts[1] == "challenge" and parts[3] == "revision":
                handed_raw.append((parts[2], (event.get("outputs") or {}).get("handed")))
            elif event.get("kind") == "late_revision_tested":
                taken["late"] = bool(event.get("taken"))
                for item in event.get("starts") or ():
                    if isinstance(item, Mapping) and item.get("after"):
                        if item.get("before"):
                            before_of[str(item["after"])] = str(item["before"])
                        tests[str(item["after"])] = {"valid": bool(item.get("valid")), "met": bool(item.get("valid")) and not item.get("signs_after"), "revision": "late"}
            elif event.get("kind") == "challenge_revision" and isinstance(event.get("handed"), Mapping):
                handed_raw.append((event["handed"].get("question") or event.get("question"), event["handed"].get("case") or event["handed"].get("run")))
        for event in events:
            if event.get("kind") == "retest_read" and not event.get("start_kind") and event.get("run") and event.get("of"):
                before_of.setdefault(str(event["run"]), str(event["of"]))
                tests.setdefault(str(event["run"]), {"valid": True, "met": bool(event.get("met")), "revision": event.get("revision")})

        def origin(run: str) -> str:
            seen = set()
            while run in before_of and run not in seen:
                seen.add(run)
                run = before_of[run]
            return run

        trials = {str(event.get("run")): event for event in signs}
        by_scene: dict[tuple[str, str], str] = {(str(event.get("question")), str(event.get("neutral"))): run for run, event in trials.items()}
        handed: set[str] = set()
        for question, value in handed_raw:
            if value is None:
                continue
            if origin(str(value)) in trials:
                handed.add(origin(str(value)))
            elif (str(question), str(value)) in by_scene:
                handed.add(by_scene[(str(question), str(value))])
            else:
                same = [run for (_q, case), run in by_scene.items() if case == str(value)]
                if len(same) == 1:
                    handed.add(same[0])
        told, why, shows = [], Counter(), shows or {}
        for name, test in tests.items():
            test["met"] = test["met"] and shows.get(name) not in UNTESTED_AGAIN
        for run, event in trials.items():
            own = [(name, test) for name, test in tests.items() if origin(name) == run and name != run]
            by = next((name for name, test in own if test["met"] and taken.get(test["revision"])), None)
            item = {"run": run, "question": event.get("question"), "handed": run in handed, "repaired": by is not None, "met_by": by,
                    "revision": None if by is None else tests[by]["revision"]}
            if by is None:
                last = own[-1][1] if own else None
                untold = None if last is None or not last["valid"] else UNTESTED_AGAIN.get(str(shows.get(own[-1][0])))
                item["why"] = ("no_revision_retested_it" if last is None else "retest_invalid" if not last["valid"] else untold if untold is not None
                               else "retest_untested" if last.get("untested") else "stands_in_a_revision_taken" if not last["met"] and last["revision"] in leaves
                               else "retest_still_shows_a_sign" if not last["met"] else "met_only_by_a_revision_not_taken")
                why[item["why"]] += 1
            told.append(item)
        repaired = [item for item in told if item["repaired"]]
        return {"found": len(told), "handed": sum(1 for item in told if item["handed"]), "repaired": len(repaired),
                "repaired_handed": sum(1 for item in repaired if item["handed"]), "repaired_without_being_handed": sum(1 for item in repaired if not item["handed"]),
                "not_repaired": len(told) - len(repaired), "not_repaired_why": dict(why), "trials": told}

    def _protected(self, events: list[dict[str, Any]], changes: Mapping[str, Any] | None = None) -> dict[str, Any] | None:
        """The task's protected starts (d741174): the starts written as ``protected_start`` by kind; each revision's
        retests from them (``retest_read`` rows naming a ``start_kind``, by the revision's stage), met or not; and every
        revision not taken because a protected start failed (``protected_failed`` on ``challenge_revision`` or
        ``late_revision_tested``). ``changes``: of those that are a trial's scene and ask for a change, in how many it was ever
        made in a run of the version they protect. None in a log written before them."""
        starts = [event for event in events if event.get("kind") == "protected_start"]
        reads = [event for event in events if event.get("kind") == "retest_read" and event.get("start_kind")]
        tested = [event for event in events if event.get("kind") in ("challenge_revision", "late_revision_tested")]
        if not starts and not reads and not any("protected_failed" in event for event in tested):
            return None
        by_revision: dict[str, dict[str, Any]] = {}
        for event in reads:
            into = by_revision.setdefault(str(event.get("stage") or f"revision-{event.get('revision')}"), {"retests": 0, "met": 0, "by_start_kind": {}})
            into["retests"] += 1
            into["met"] += 1 if event.get("met") else 0
            kind = str(event.get("start_kind"))
            into["by_start_kind"][kind] = into["by_start_kind"].get(kind, 0) + 1
        refused = [{"kind": event["kind"], "revision": event.get("revision"), "stage": event.get("stage"),
                    "failed": [{key: item.get(key) for key in ("start_kind", "handed", "run", "valid", "signs")} for item in event["protected_failed"] if isinstance(item, Mapping)]}
                   for event in tested if event.get("protected_failed")]
        return {"protected_starts": len(starts), "by_start_kind": dict(Counter(str(event.get("start_kind")) for event in starts)),
                "retests_by_revision": by_revision, "revisions_refused_for_a_protected_start": refused, "from_a_trial": dict(changes or {})}

    def _credited_at_submission(self, k: int, events: list[dict[str, Any]]) -> dict[str, Any] | None:
        """What the claims of the task's final program were credited with **when its declaration was frozen**, as its
        ``forms.json`` records them (``claims``, c1a8d99): those with evidence credited to the implementation they had then
        (``support`` or ``counterexamples``), those with evidence of another identity kept and not credited (``not_credited``),
        and those whose identity is conservative (the module read whole, ``identity_basis: conservative``, with its ``why``).
        No run after the submission is in it: what those show is :meth:`_claims_on_record`. None when the record has no claims."""
        P = f"tasks.T{k}.learning.credited_at_submission"
        settled = self.c.outputs(events, "machine:settle") or {}
        labels = [str(((settled.get("final_bundle") or {}).get("label")))] if (settled.get("final_bundle") or {}).get("label") else []
        labels += [str(event.get("label")) for event in reversed(events) if event.get("kind") == "actor_submission" and event.get("label")]
        dev = self.c.dir / "run-root" / "host_only" / "dev"
        for label in labels:
            forms = _json(dev / label / "forms.json")
            claims = forms.get("claims") if isinstance(forms, Mapping) else None
            if not isinstance(claims, Mapping) or not claims:
                continue
            told = [value for value in claims.values() if isinstance(value, Mapping)]
            why = Counter(str(item) for value in told if value.get("identity_basis") == "conservative" for item in value.get("why") or ())
            return {"label": label, "claims": len(told),
                    "credited_to_the_current_implementation": sum(1 for value in told if value.get("support") or value.get("counterexamples")),
                    "historical_evidence_not_credited": sum(1 for value in told if any(item.get("support") or item.get("counterexamples")
                                                                                     for item in value.get("not_credited") or () if isinstance(item, Mapping))),
                    "only_historical_evidence": sum(1 for value in told if not (value.get("support") or value.get("counterexamples")) and value.get("not_credited")),
                    "no_evidence": sum(1 for value in told if not (value.get("support") or value.get("counterexamples") or value.get("not_credited"))),
                    "conservative_identity": sum(1 for value in told if value.get("identity_basis") == "conservative"),
                    "identity_not_recorded": sum(1 for value in told if not value.get("identity")),
                    "conservative_why": dict(why)}
        return self.null(P, "no forms.json of the task's programs records its claims (written before c1a8d99)")

    def _claims_on_record(self) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
        """What the runs on record show of every claim (:mod:`friday_one.claim_evidence`): the part for the report, and the
        one of the starts the campaign holds out, which is host-only and stands by itself. Both None, with why, where a log is damaged."""
        c = self.c
        given = SimpleNamespace(dir=c.dir, run_root=c.dir / "run-root", events_path=c.dir / "events.jsonl", tasks=c.tasks, raw=c.raw)
        try:
            told = evidence_account.account(given, groups=(*evidence_account.GROUPS, evidence_account.HELD_OUT))
        except (EventLogCorrupt, OSError, ValueError) as error:
            why = f"the account of the evidence could not be made: {type(error).__name__}: {error}"
            return self.null("learning.claims_on_record", why), self.null("host_only.held_out_claims", why)
        return tuple(claim_evidence.of_account(told, evidence_account.counts, groups=groups, kinds=evidence_account.KINDS) for groups in (evidence_account.GROUPS, (evidence_account.HELD_OUT,)))

    # ------------------------------------------------------------------ the whole campaign
    def build(self) -> dict[str, Any]:
        c = self.c
        tasks = [self.task(k) for k in range(1, len(c.tasks) + 1)]
        opened = [item for item in tasks if item.get("opened")]
        begin = float(c.events[0]["time"]) if c.events else None
        end = float(c.events[-1]["time"]) if c.events else None
        machine_holds = [(float(row["start"]), float(row["end"])) for row in c.holds if row.get("kind") in HOLD_KINDS and row.get("start") is not None and row.get("end") is not None]
        waits = gate_waits(c.episodes.values())
        wall = (end - begin) if begin is not None else None
        intrinsic = wall - union(machine_holds + waits, begin, end) if wall is not None else None
        by_role = {role: {"budget_tokens": 0, "full_tokens": 0, "client_processes": 0} for role in ROLES}
        charged = {role: {"budget_tokens": 0, "full_tokens": 0} for role in ROLES}
        for session, role in c.session_role.items():
            ended = c.session_end.get(session) or {}
            own = c.own.get(session) or {}
            if role in by_role:
                by_role[role]["client_processes"] += 1
                by_role[role]["budget_tokens"] += own.get("budget_tokens") or 0
                by_role[role]["full_tokens"] += own.get("full_tokens") or 0
                charged[role]["budget_tokens"] += int(ended.get("budget_tokens") or 0)
                charged[role]["full_tokens"] += int(ended.get("full_usage_tokens") or 0)
        attributed = {role: sum(item["roles"][role]["budget_tokens"] for item in opened) for role in ROLES}
        episodes = Counter()
        for item in opened:
            episodes.update(item["counts"]["episodes_by_class"])
        budget = sum(role["budget_tokens"] for role in by_role.values())
        full = sum(role["full_tokens"] for role in by_role.values())
        holds = {kind: union([(float(r["start"]), float(r["end"])) for r in c.holds if r.get("kind") == kind and r.get("start") is not None and r.get("end") is not None],
                             begin, end) for kind in HOLD_KINDS}
        gpu = union(waits) if waits or any(isinstance(row.get("gpu_wait_s"), (int, float)) for row in c.episodes.values()) else self.null("experiment.gpu_wait_s", "no episode went through a GPU gate")
        if gpu is None:
            self.null("experiment.external_delays_s.gpu_wait", "no episode went through a GPU gate")
        staged: dict[str, dict[str, dict[str, int]]] = {role: {} for role in ROLES}
        for item in opened:
            for role in ROLES:
                for stage, told in item["roles"][role]["by_stage"].items():
                    into = staged[role].setdefault(stage, {"turns": 0, "budget_tokens": 0, "full_tokens": 0})
                    for key in into:
                        into[key] += int(told.get(key) or 0)
        totals = {"wall_s": wall, "intrinsic_s": intrinsic, "holds_s": holds, "gpu_wait_s": gpu,
                  "external_delays_s": {"gpu_wait": gpu, "services_hold": holds["services_hold"], "disk_below": self._disk_below(begin, end, None)},
                  "tokens_by_role": by_role, "tokens_by_role_and_stage": staged, "ledger_charged_by_role": charged,
                  "ledger_charged_beyond_own_usage": {"budget_tokens": sum(v["budget_tokens"] for v in charged.values()) - sum(v["budget_tokens"] for v in by_role.values()),
                                                      "full_tokens": sum(v["full_tokens"] for v in charged.values()) - sum(v["full_tokens"] for v in by_role.values())},
                  "stage_fallback_by_time_used": any(item["roles"][role]["stage_fallback_by_time_used"] for item in opened for role in ROLES), "tokens_not_attributed_to_a_task": {role: by_role[role]["budget_tokens"] - attributed[role] for role in ROLES},
                  "budget_tokens": budget, "full_tokens": full, "episodes_by_class": dict(episodes), "episodes_total_of_the_classes": sum(episodes.values()),
                  "ordinary_start": ordinary_counts([item["outcome"]["ordinary_start"] for item in opened], len(c.tasks))}
        totals["time_partition"] = {"by_task": {item["T"]: item["times"]["partition"]["groups_s"] for item in opened}, "final_verification": time_ledger.of_final(c.dir, len(c.tasks))}
        library = self._curation(opened)
        told = figures.build(c, tasks, self.runs, library=library if library.get("effectiveness") else None, store=c.dir / "store", verified=library.pop("verified_across_tasks", None))
        told["code_origin"] = code_origin.of_campaign(c.dir, self._finals(opened)) if code_origin.BACKGROUND.is_file() else None
        held = {"monitoring": {T: observed.monitoring(c.dir, runs) for T, runs in self.runs.items()},
                "client": {item["T"]: {role: {**observed.client_events(c.dir, int(item["T"][1:]), role), "attempts": observed.attempts(c.task_events.get(int(item["T"][1:])) or [], role)}
                                       for role in ROLES} for item in opened},
                "rules": observed.rules_as_applied((c.raw.get("framework") or {}).get("version"), [
                    {"T": item["T"], "resolved": item["outcome"]["resolved_practice_assisted"], "curator_turns": item["roles"]["curator"]["turns"]} for item in opened]),
                "sizes": {T: observed.sizes(c.dir, runs) for T, runs in self.runs.items()}}
        held["monitoring_of_all_tasks"] = observed.merged(held["monitoring"])
        held["open_turns"] = {item["T"]: observed.open_turns(c.task_events.get(int(item["T"][1:])) or []) for item in opened}
        entered = [{"T": item["T"], "k": int(item["T"][1:]), "task": item["task"], "begin": float(c.task_events[int(item["T"][1:])][0]["time"]), "runs": self.runs[item["T"]],
                    "first_file": self._first_code_write(int(item["T"][1:])), "events": c.task_events[int(item["T"][1:])], "resolved": item["outcome"]["resolved_practice_assisted"],
                    "own_usage": {role: {stage: told["budget_tokens"] for stage, told in item["roles"][role]["by_stage"].items()} for role in ROLES}} for item in opened]
        account = task_account.of_tasks(c.dir, c.raw, c.events, entered)
        host_only = account.pop("host_only")
        on_record, host_only["held_out_claims"] = self._claims_on_record()
        account["finals"]["fresh_starts"] = task_account.over_evaluated(account["finals"], told["per_task"])
        later = {**later_records.of_tasks(c.dir, entered, c.events, c.task_events, self.runs), "record_bytes": later_records.record_bytes(c.episodes, self.runs), "forecast": later_records.forecast_of(c.dir)}
        still = sum(map(len, held["open_turns"].values()))
        totals["turns_without_an_end"] = still
        charged_beyond = totals["ledger_charged_beyond_own_usage"]
        told["registered_against_corrected"] += [
            {"figure": f"{name} tokens", "registered_1_0": f"{own + charged_beyond[key]:,}", "corrected": f"{own:,}" + (f" in turns that ended; {still} without an end, not recorded yet" if still else ""), "differs": bool(charged_beyond[key]) or bool(still),
             "why": "what an open turn uses is in no record until it ends: this is no total" if still and not charged_beyond[key] else "the sessions ledger charged a resumed session's earlier processes again; the corrected figure is each process's own usage" if charged_beyond[key] else "the ledger's charge is each process's own usage"}
            for name, key, own in (("budget", "budget_tokens", budget), ("full", "full_tokens", full))]
        resolved, fresh = (told["success"][str(kind)][str(Measure.OUTCOME)] for kind in (SuccessKind.PRACTICE_ASSISTED, SuccessKind.FINAL_ROBUSTNESS))
        totals.update(practice_assisted=resolved, final_fresh=fresh)
        for T, one in (library.get("reuse_by_origin") or {}).items():
            if one is not None and told["reuse"] is not None:  # whose program the planner that chose a library skill ran in: the ways apart
                one["planner_skill_reuse"] = {str(kind): told["reuse"]["by_task"][T][str(kind)][f"skills_{UseFact.ENTERED}"] for kind in ReuseKind}
        report = {
            "schema": 2, "removed_since_schema_1": dict(REMOVED), "figures": told, "observed": held, "account": account, "later_records": later, "host_only": host_only, "mode": task_account.mode_of(c.raw), "initial_library": given_programs.initial_library(c.dir, c.raw, c.events),
            "campaign": str(c.dir), "name": c.raw.get("name"), "tasks": c.tasks, "model": c.raw.get("model"), "effort": c.raw.get("effort"),
            "efficiency": {"per_task": tasks, "experiment": totals, "series": self._series(opened)},
            "learning": {"per_task": {item["T"]: item.get("learning") for item in opened}, "claims_on_record": on_record, "library": library},
            "comparison": self._comparison(totals),
            "usage": {"readings": len(c.usage), "newest": c.usage[-1] if c.usage else None},
            "coverage": [{"figure": figure, "recorded": source} for figure, source in COVERAGE],
            "not_recorded": [{"figure": figure, "recorded": source} for figure, source in COVERAGE if "NOT RECORDED" in source],
            "why_null": dict(sorted(self.why_null.items())),
        }
        report["learning_curve"] = {**efficiency.curve(report), "open_turns": held["open_turns"]}
        report["folded_figures"] = refuse_folded({key: value for key, value in report.items() if key not in ("figures", "later_records")}
                                                 | {"figures": {key: value for key, value in told.items() if key != "registered_against_corrected"}})
        return report

    def _series(self, opened: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [{"T": item["T"], "task": item["task"], "budget_tokens": sum(item["roles"][role]["budget_tokens"] for role in ROLES),
                 "episodes": sum(item["counts"]["episodes_by_class"].values()), "intrinsic_h": item["times"]["intrinsic_s"] / 3600.0} for item in opened]

    def _curation(self, opened: list[dict[str, Any]]) -> dict[str, Any]:
        store = self.c.dir / "store"
        if not store.is_dir():
            return {"store": None, "why": "no curation store"}
        from friday_one.curation import lift, reliance, states
        from friday_one.curation import metrics as curation_metrics
        from friday_one.curation.store import Store

        params = rule_params(self.c.raw)

        with tempfile.TemporaryDirectory(prefix="friday-one-report-") as scratch:
            copy = Path(scratch) / "store"
            shutil.copytree(store, copy)
            reading = Store(copy)
            told = curation_metrics.report(reading)
            derived = states.derive_all(reading, write=False, params=params)
            verified = reuse_facts.verified_across_tasks(reading, params, derived)
            try:
                used: Any = reliance.facts_of_use(reading, n_ind=params.n_ind, told=reliance.told_in(self.c.dir), run_root=self.c.dir / "run-root", has_draft=lift.CodeStore(copy / "code").has_draft)
            except (OSError, ValueError) as error:  # a log or a record a live campaign is writing
                used = self.null("learning.library.facts_of_use", f"a record could not be read: {type(error).__name__}: {error}")
            effectiveness = self._effectiveness(reading, derived, curation_metrics)
            on_claims = {str(item["id"]) for item in reading.hypotheses() if item.get("kind") == "claim"}  # of a condition or an effect (``curator.planning_view``): no gate tests one
        task_order = {task: n for n, task in enumerate(self.c.tasks)}
        entries = []
        state_of = {item.item: item for item in derived if item.kind == "entry"}
        for facts in told.get("entries") or ():
            item = state_of.get(facts["entry"])
            source = next((offer["round"] for offer in facts["admission"]["offered_provisional"]), None)
            later = sorted(task for task, use in facts["runtime_invocation"]["by_task"].items()
                           if task_order.get(task, -1) > task_order.get(source, 99) and "own_frozen" in (use.get("runs_entered") or {}))
            # C1's facts keep replacement by its starts and selection over every counted role: shown for what they are, under their rule's name
            as_told = {key: facts.pop(key) for key in ("replacement_verification", "direct_planner_selection")}
            entries.append({**facts, "registered_1_0": as_told, "state": None if item is None else item.state, "reason": None if item is None else item.reason,
                            "route": None if item is None else item.route, "invoked_by_later_tasks_frozen_programs": later})
        unverified = [{"hypothesis": item.item, "state": item.state, "reason": item.reason} for item in derived if item.kind == "hypothesis" and not str(item.state).startswith("verified")]
        hypotheses, apart = [item for item in unverified if item["hypothesis"] not in on_claims], [item for item in unverified if item["hypothesis"] in on_claims]
        released: dict[str, list[str]] = {}
        for path in sorted((self.c.dir / "store" / "releases").glob("L*.json"), key=lambda path: int(path.stem[1:]) if path.stem[1:].isdigit() else 0):
            for offer in (_json(path) or {}).get("offered") or ():
                released.setdefault(str(offer.get("entry")), []).append(path.stem)
        for entry in entries:
            entry["offered_in_releases"] = released.get(entry["entry"], [])
        if isinstance(effectiveness, dict):
            self._four_facts_by_task(effectiveness, entries)
        outcomes: Counter = Counter()
        # every replacement experiment in one outcome (accounting.gate_outcome, as in the table of experiments): a gate whose working phase
        # passed and whose held-back starts have not run is ``awaiting_final``, never ``verified``; one the round could not pay for is counted apart by the phase it stopped at
        gates: dict[str, Any] = {"experiments": 0, "verified": 0, "failed": {}, "insufficient": {}, "not_started": {}, "awaiting_final": 0, "open": 0}
        single = {GateOutcome.VERIFIED: "verified", GateOutcome.AWAITING_CONFIRMATION: "awaiting_final", GateOutcome.OPEN: "open"}
        for path in sorted((self.c.dir / "store" / "experiments").glob("*.json")):
            record = _json(path) or {}
            outcome = str(record.get("outcome"))
            reason = next((record.get(key) for key in ("reason", "outcome_reason", "why_insufficient") if record.get(key)), None)
            readings = record.get("readings") if isinstance(record.get("readings"), Mapping) else {}
            if readings.get("verdict") == "insufficient" and ":" not in outcome:
                reason = readings.get("insufficient") or reason
            outcomes[f"{record.get('kind')}:{outcome}" + (f":{reason}" if reason and ":" not in outcome else "")] += 1
            if record.get("kind") not in REPLACEMENT_KINDS:
                continue
            gates["experiments"] += 1
            ended, why = gate_outcome(record)
            if ended in single:
                gates[single[ended]] += 1
                continue
            if ended is GateOutcome.NOT_STARTED:
                why = str((readings.get("not_started") or {}).get("phase") or "working")
            gates[str(ended)][str(why)] = gates[str(ended)].get(str(why), 0) + 1
        rounds = self._rounds()
        costs = self._costs(told.get("costs") or {}, rounds)
        for line in rounds:
            line["items_closed"] = sorted(item["entry"] for item in costs["items"] if item["closed_in"] == line["round"])
        return {"funnel": told.get("funnel"), "entries": entries, "counts": told.get("counts"), "hypotheses_unverified": hypotheses, **({"hypotheses_on_claims": apart} if apart else {}), "rounds": rounds,
                "experiments_by_outcome": dict(sorted(outcomes.items())), "gate_outcomes": gates, "effectiveness": effectiveness,
                "costs": costs, "open_conflicts": told.get("open_conflicts"), "conflicts": self._conflicts(told.get("conflicts_attributed_elsewhere") or {}, rounds), "reuse_by_origin": self._reuse(opened, entries),
                "facts_of_use": used, "verified_across_tasks": verified}

    def _effectiveness(self, store: Any, derived: Any, curation_metrics: Any) -> dict[str, Any]:
        """Where each candidate stopped, per task (the task it came from) and in total: never discovered, examined and
        rejected, identified but unverified for budget, unverified for want of evidence (insufficient by reason), never
        gated, verified (``curation.metrics.candidates``); and the four facts of the entries apart, per task: admitted
        (offered in a release cut after it), replacement verified on it (preserved or improved), invoked at run time by
        its runs (by its own frozen program apart), selected by its planner and executed."""
        candidates = getattr(curation_metrics, "candidates", None)
        if candidates is None:
            return self.null("learning.library.effectiveness", "this tree's curation metrics have no candidates (before f00220e)")
        found = candidates(store, derived)
        items = list(found.get("items") or ())
        items += [{"item": item.item, "kind": "unit", "class": "never_discovered", "reason": item.reason} for item in derived
                  if item.kind == "unit" and item.represented_by is None and item.state == "unexamined"]

        def source(item: Mapping[str, Any]) -> str | None:
            try:
                if item["kind"] == "unit":
                    return str(item["item"]).rpartition(":")[0] or None
                if item["kind"] == "hypothesis":
                    anchors = store.hypothesis(item["item"]).get("anchors") or ()
                    return str(anchors[0]).rpartition(":")[0] if anchors else None
                entry = store.entry(item["item"])
                return ((entry.get("source_tasks")) or [entry.get("created_in")])[0]  # a dependency the Host entered: the round it was made in
            except (KeyError, OSError, ValueError):
                return None

        T = {task: f"T{n}" for n, task in enumerate(self.c.tasks, 1)}

        def tally(chosen: list[dict[str, Any]]) -> dict[str, Any]:
            classes = Counter(item["class"] for item in chosen)
            insufficient = Counter(str(item["reason"]) for item in chosen if str(item.get("reason") or "").startswith("insufficient:"))
            return {"never_discovered": classes["never_discovered"], "examined_rejected": classes["examined_rejected"],
                    "unverified_for_budget": classes["unverified:budget"], "unverified_for_evidence": classes["unverified:evidence"],
                    "insufficient_by_reason": dict(insufficient), "never_gated": classes["unverified:not_gated"], "verified": classes["verified"], **({"on_claims": classes["claim"]} if classes["claim"] else {}),
                    "unverified_for_evidence_by_reason": dict(Counter(str(item["reason"]) for item in chosen if item["class"] == "unverified:evidence"))}

        per_task: dict[str, Any] = {}
        for task in self.c.tasks:
            per_task[T[task]] = tally([item for item in items if source(item) == task])
        unplaced = [item for item in items if source(item) not in T]
        return {"per_task": per_task, "total": {**tally(items), "never_discovered_by_kind": found.get("never_discovered_by_kind")}, "not_placed_in_a_task": len(unplaced)}

    def _four_facts_by_task(self, told: dict[str, Any], entries: list[dict[str, Any]]) -> None:
        """1.0's four facts of the entries, per task and in total, by 1.0's rule and only to stand beside the corrected
        figures (:func:`friday_one.figures.side_by_side`): an entry is "verified" on one kept start and "lost" on one lost
        start of the same experiment, and a planner inside a copy counts with a later Actor's. Admitted (first offered in the release
        the task's round cut, else offered by the gate in its round); replacement verified on the task (preserved or
        improved; lost apart); invoked at run time by the task's runs (by its own frozen program apart); selected by the
        task's planner and executed."""
        T = {task: f"T{n}" for n, task in enumerate(self.c.tasks, 1)}
        cut = {f"L{(self.c.outputs(self.c.task_events.get(n) or [], 'curate:release') or {}).get('release')}": task for n, task in enumerate(self.c.tasks, 1)}
        keys = ("admitted", "replacement_verified", "replacement_lost", "invoked_at_run_time", "invoked_by_its_own_frozen_program", "planner_selected_and_executed")
        facts = {T[task]: dict.fromkeys(keys, 0) for task in self.c.tasks}
        total = dict.fromkeys(keys, 0)
        for entry in entries:
            first = next((cut[release] for release in entry.get("offered_in_releases") or () if release in cut), None)
            offered = [offer.get("round") for key in ("offered_provisional", "offered_verified") for offer in (entry.get("admission") or {}).get(key) or ()]
            admitted = first or next((task for task in offered if task in T), None)
            replaced = {task: told_of for task, told_of in ((entry["registered_1_0"]["replacement_verification"] or {}).get("by_task") or {}).items() if task in T}
            invoked = {task: told_of for task, told_of in ((entry.get("runtime_invocation") or {}).get("by_task") or {}).items() if task in T and told_of.get("runs_entered")}
            selected = [task for task in (entry["registered_1_0"]["direct_planner_selection"] or {}).get("tasks_selected_and_executed") or () if task in T]
            seen = {
                "admitted": [admitted] if admitted else [],
                "replacement_verified": [task for task, v in replaced.items() if (v.get("preserved") or 0) + (v.get("improved") or 0) > 0],
                "replacement_lost": [task for task, v in replaced.items() if v.get("lost")],
                "invoked_at_run_time": list(invoked),
                "invoked_by_its_own_frozen_program": [task for task, v in invoked.items() if "own_frozen" in v["runs_entered"]],
                "planner_selected_and_executed": selected,
            }
            for key, tasks in seen.items():
                for task in dict.fromkeys(tasks):
                    facts[T[task]][key] += 1
                total[key] += 1 if tasks else 0
        for key, value in facts.items():
            told["per_task"].setdefault(key, {})["four_facts_registered_1_0"] = value
        told["total"]["four_facts_registered_1_0"] = total

    def _rounds(self) -> list[dict[str, Any]]:
        """The Curator's rounds: episodes spent of the limit, and the round's tokens (its Curator turns, budget and full
        tokens) from its line of ``rounds.json``, else from the task's ``curate:release`` step."""
        lines = _json(self.c.dir / "store" / "curation" / "rounds.json") or []
        told = []
        for line in lines if isinstance(lines, list) else ():
            k = self.c.tasks.index(line["round"]) + 1 if line.get("round") in self.c.tasks else None
            release = (self.c.outputs(self.c.task_events.get(k) or [], "curate:release") or {}) if k else {}
            tokens, source = {key: line.get(key) for key in ("turns", "budget_tokens", "full_tokens")}, "rounds.json"
            if not all(isinstance(value, int) for value in tokens.values()):
                tokens, source = dict(release.get("tokens") or {}), "curate:release"
            if not tokens:
                tokens, source = {"turns": None, "budget_tokens": None, "full_tokens": None}, None
                self.null(f"learning.library.rounds.{line.get('round')}.budget_tokens", "the round's line and its release step carry no tokens")
            offered = [item for item in release.get("offered") or () if isinstance(item, Mapping)]
            visible = [item for item in offered if "visible" in item]
            told.append({"round": line.get("round"), "episodes_spent": line.get("spent"), "episodes_limit": line.get("limit"), **tokens, "tokens_from": source,
                         # what the round's release step records (f00220e): the release's changes, which offered entries an
                         # Actor's card shows, the controls on file used again, where each candidate stopped then
                         "release": release.get("release"), "changes": len(release["changes"]) if isinstance(release.get("changes"), list) else None,
                         "offered": len(offered), "offered_visible": sum(1 for item in visible if item.get("visible")) if visible else None,
                         "controls_reused": len(release["controls_reused"]) if isinstance(release.get("controls_reused"), list) else None,
                         "candidates": (release.get("candidates") or {}).get("counts") if isinstance(release.get("candidates"), Mapping) else None,
                         "still_to_verify": self._still_to_verify(line.get("round"))})
        return told

    def _conflicts(self, attributed: Mapping[str, Any], rounds: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
        """What became of the conflicts by the rounds of the Curator, beside those open now (``open_conflicts``): the ones
        disposed of by ``attribute_elsewhere``, which takes their rows out of every count, and the ones each closing left
        open (None: the round's record does not say, as before Friday 1.0.1)."""
        left: dict[str, Any] = {}
        for line in rounds:
            k = self.c.tasks.index(line["round"]) + 1 if line["round"] in self.c.tasks else None
            funnel = ((self.c.outputs(self.c.task_events.get(k) or [], "curate:release") or {}).get("funnel") or {}) if k else {}
            left[str(line["round"])] = funnel.get("conflicts_left_open") if "conflicts_left_open" in funnel else self.null(
                f"learning.library.conflicts.left_open_at_closing.{line['round']}", "the round's record does not say which conflicts its closing left open")
        return {"attributed_elsewhere": dict(attributed), "left_open_at_closing": left}

    def _still_to_verify(self, round_: Any) -> dict[str, Any] | None:
        """What verifying still costs, as the record holds it: the gates of the round refused for budget before they
        opened (10620b2: ``readings.not_started``, the episodes needed against those left). The Curator's own cost
        answers are tool results, not kept; None when the round refused no gate."""
        from friday_one.curation import gate_end

        refused = []
        for path in sorted((self.c.dir / "store" / "experiments").glob("*.json")):
            record = _json(path) or {}
            later = (record.get("readings") or {}).get("not_started") if isinstance(record.get("readings"), Mapping) else None
            if isinstance(later, Mapping) and gate_end.why_not_run(record) is None and later.get("round", round_) == round_ and (record.get("registered_in") in (None, round_) or later.get("round") == round_):
                refused.append({"experiment": record.get("id") or path.stem, "entry": record.get("entry"), "phase": later.get("phase"),
                                "episodes_needed": later.get("needed"), "episodes_left": later.get("episodes_left")})
        if not refused:
            return None
        return {"gates_refused_for_budget": refused, "episodes_needed": sum(int(item["episodes_needed"] or 0) for item in refused)}

    def _costs(self, costs: Mapping[str, Any], rounds: list[dict[str, Any]]) -> dict[str, Any]:
        """Cost per verified item by route: the episodes of its experiments (the store) and the simulator seconds of the
        same runs (from the episodes' index). A round's tokens are its total, never split between the items it
        closed: each item names the round that closed it (its last experiment's) and that round's tokens stand beside it.
        ``episodes_notes``: the records whose own count was another than their runs (a gate as 1.0 wrote it), by experiment."""
        from friday_one.curation.store import episode_runs

        of_round = {line["round"]: {key: line.get(key) for key in ("turns", "budget_tokens", "full_tokens")} for line in rounds}
        items, routes = [], {}
        for item in costs.get("items") or ():
            names: set[str] = set()
            closed_in = None
            for experiment in sorted(item.get("experiments") or ()):
                record = _json(self.c.dir / "store" / "experiments" / f"{experiment}.json") or {}
                names |= set(episode_runs(record.get("runs") or ()))
                closed_in = record.get("outcome_in") or closed_in
            seconds = [float(self.c.episodes[name]["episode_s"]) for name in names if isinstance((self.c.episodes.get(name) or {}).get("episode_s"), (int, float))]
            told = {"entry": item.get("entry"), "state": item.get("state"), "route": item.get("route"), "experiments": item.get("experiments"),
                    "episodes": item.get("episodes"), **({"episodes_notes": dict(item["episodes_notes"])} if item.get("episodes_notes") else {}), "simulator_s": sum(seconds) if seconds else None,
                    "tokens": self.null(f"learning.library.costs.items.{item.get('entry')}.tokens", "a round's tokens are not split between the items it closed: see closing_round_tokens"),
                    "closed_in": closed_in, "closing_round_tokens": of_round.get(closed_in)}
            items.append(told)
            key = f"{item.get('state')}:{item.get('route')}"
            bucket = routes.setdefault(key, {"items": 0, "episodes": 0, "simulator_s": 0.0})
            bucket["items"] += 1
            bucket["episodes"] += int(item.get("episodes") or 0)
            bucket["simulator_s"] += told["simulator_s"] or 0.0
        for bucket in routes.values():
            bucket["episodes_per_item"] = bucket["episodes"] / bucket["items"]
            bucket["simulator_s_per_item"] = bucket["simulator_s"] / bucket["items"]
        return {"items": items, "by_state_and_route": routes}

    @staticmethod
    def _lines_by_origin(record: Mapping[str, Any], linked: Mapping[str, int]) -> dict[str, Any]:
        """Lines of the final program's functions by origin (provenance ``lines`` [first, last]; of a function the program
        is linked against, those of its source in the package: an entry's card gives the entry's, not each function's);
        ``without_lines`` counts functions neither gives."""
        lines: dict[str, int] = {}
        without: dict[str, int] = {}
        for function in record.get("functions") or ():
            origin = str(function.get("origin") or "")
            kind = origin.split("@", 1)[0].split(":", 1)[0]
            span = function.get("lines")
            count = None
            if isinstance(span, list) and len(span) == 2 and all(isinstance(n, int) for n in span):
                count = span[1] - span[0] + 1
            elif kind == "library":
                count = linked.get(str(function.get("name")))
            if count is None:
                without[kind] = without.get(kind, 0) + 1
            else:
                lines[kind] = lines.get(kind, 0) + count
        return {"lines": lines, "without_lines": without}

    def _finals(self, opened: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
        """The final bundle's session of each settled task, and the library package its Actor worked with."""
        told = {}
        for item in opened:
            bundle = (self.c.outputs(self.c.task_events.get(int(item["T"][1:])) or [], "machine:settle") or {}).get("final_bundle") or {}
            authored = item["provenance"]["authored_with"] or {}
            if bundle.get("session_dir"):
                told[item["T"]] = {"session": Path(bundle["session_dir"]).name, "package": authored.get("bundle_package") or authored.get("package")}
        return told

    def _reuse(self, opened: list[dict[str, Any]], entries: list[dict[str, Any]]) -> dict[str, Any]:
        """Reuse of each final program, four kinds apart (the PI's finding 7): direct calls of library functions,
        copied or adapted components (of the kit or the library), the operator's kit code, and a planner's direct
        selection of a library skill (curation's four facts). Where a function comes from is the Host's record of the
        program (``provenance/T<k>.json``, of the same bundle), with the copies of the release's other functions that
        record was not given (:func:`friday_one.provenance.completed`); without such a record the reading is made again
        from the bundle's files (``source``). ``library_code_by_way``: linked by name, copied unchanged, copied and
        edited, apart. Library calls at run time are those of the call watch in the final runs (``shared_calls``), which
        watches the package: a copy in the program's own text is entered in no watch, and calls of kit and task functions
        are not recorded."""
        told: dict[str, Any] = {}
        dev = self.c.dir / "run-root" / "host_only" / "dev"
        for item in opened:
            T = item["T"]
            k = int(T[1:])
            events = self.c.task_events.get(k) or []
            settled = self.c.outputs(events, "machine:settle") or {}
            bundle = settled.get("final_bundle") or {}
            authored = item["provenance"]["authored_with"]
            package = authored.get("bundle_package") or authored.get("package")
            offered = list((_json(self.c.dir / "store" / "releases" / f"{authored.get('release')}.json") or {}).get("offered") or ())
            finals = item["outcome"]["final_verification"] if isinstance(item["outcome"]["final_verification"], Mapping) else {}
            summaries = [{"summary": _json(self.c.dir / "run-root" / "host_only" / str(run.get("run")) / "summary.json")} for run in finals.values()]
            place = dev / "packages" / str(package) if package else None
            owners = provenance.owners_on_file(self.c.dir / "store", offered)
            again = provenance.of_bundle(Path(bundle["session_dir"]), place, offered, library_version=authored.get("release"), runs=summaries, owners=owners) if bundle.get("session_dir") else None
            if again is None:
                told[T] = self.null(f"learning.library.reuse_by_origin.{T}", "the task has no final program with sources on file")
                continue
            file = f"provenance/{T}.json"
            host = _json(self.c.dir / file)
            host = host if isinstance(host, Mapping) and host.get("functions") and host.get("bundle_hash") in (bundle.get("bundle_hash"), settled.get("final_bundle_hash")) else None
            record, differs = provenance.completed(host, again)
            functions = record["functions"]
            own = {f["name"] for f in functions if f.get("part") != "library" and not f["origin"].startswith("kit@")}  # what stands in the program's own text, a copy too
            direct = 0
            for run in finals.values():
                for row in _jsonl(self.c.dir / "run-root" / "host_only" / str(run.get("run")) / "shared_calls.jsonl"):
                    if row.get("kind") == "entered" and row.get("by") and row["by"][0][0] in own:
                        direct += 1
            kinds = {f["name"]: f["origin"].split("@", 1)[0].split(":", 1)[0] for f in functions}
            on_file = provenance.library_on_file(place, offered) if place is not None else {}
            linked = {name: len(item["source"].split("\n")) for name, item in on_file.items()}
            lines = self._lines_by_origin(record, linked)
            told[T] = {
                "source": {"record": file if host is not None else None, "differs_from_the_record": differs},
                "library_code_by_way": provenance.by_way(functions, linked),
                "functions_by_origin": record["by_origin"], "lines_by_origin": lines,
                "direct_library_calls": {"functions": [{"name": f["name"], "origin": f["origin"]} for f in functions if provenance.way_of(f) == "linked_by_name"],
                                         "runtime_calls_in_final_runs": again["runtime_calls_by_origin"], "runtime_note": again["runtime_note"],
                                         "entered_from_the_tasks_own_code_in_final_runs": direct},
                "copied_or_adapted": [{"name": f["name"], "origin": f["origin"], "from": f.get("adapted_from") or {"kind": "library", "name": f["name"], "how": provenance.UNCHANGED[0], "similarity": 1.0}}
                                      for f in functions if kinds[f["name"]] in ("kit_adapted", "library_adapted") or provenance.way_of(f) == "copied_unchanged"],
                "operator_kit": {"functions": record["by_origin"].get("kit", 0), "lines": lines["lines"].get("kit", 0)},
                "task": {"functions": record["by_origin"].get("task", 0), "lines": lines["lines"].get("task", 0)},
                "kit_and_task_calls_at_run_time": None,
            }
            self.null(f"learning.library.reuse_by_origin.{T}.kit_and_task_calls_at_run_time", "NOT RECORDED by decision: the call watch watches library functions only and is in the hashed tree")
        for entry in entries:  # beside its use at run time, which sees no copy
            counts = {T: {way: sum(item["entry"] == entry["entry"] for item in one["functions"]) for way, one in item["library_code_by_way"].items()} for T, item in told.items() if item is not None}
            entry["functions_in_final_programs_by_way"] = {T: {way: n for way, n in ways.items() if n} for T, ways in counts.items() if any(ways.values())}
        return told

    def _comparison(self, totals: Mapping[str, Any]) -> dict[str, Any]:
        hours = totals["wall_s"] / 3600.0 if isinstance(totals.get("wall_s"), (int, float)) else None
        intrinsic = totals["intrinsic_s"] / 3600.0 if isinstance(totals.get("intrinsic_s"), (int, float)) else None
        charged = totals.get("ledger_charged_by_role") or {}
        mine = {"hours": hours, "intrinsic_hours": intrinsic, "budget_tokens_M": totals["budget_tokens"] / 1e6, "full_tokens_M": totals["full_tokens"] / 1e6,
                "ledger_charged_budget_tokens_M": sum(v["budget_tokens"] for v in charged.values()) / 1e6,
                "ledger_charged_full_tokens_M": sum(v["full_tokens"] for v in charged.values()) / 1e6,
                "episodes": totals["episodes_total_of_the_classes"], "episodes_by_class": totals["episodes_by_class"], "practice_assisted": totals["practice_assisted"],
                "ordinary_start": totals["ordinary_start"], "final_fresh": totals["final_fresh"]}
        rows = []
        for column, ref in REFERENCES["columns"].items():
            rows.append({"column": column, **ref, "ratios": {key: ratio(mine[key], ref[key]) for key in ("hours", "budget_tokens_M", "full_tokens_M", "episodes")},
                         "intrinsic_hours_ratio": ratio(intrinsic, ref["hours"])})
        own = conditions.of_campaign(self.c.as_met, holds={"gpu_wait_s": sum(float(run.get("gpu_wait_s") or 0.0) for run in self.c.episodes.values()), "subscription_hold_s": sum(
            float(row["end"]) - float(row["start"]) for row in self.c.holds if row.get("kind") == "subscription_hold" and row.get("start") and row.get("end"))})
        try:
            compared, why = self._compared(own, totals, mine), None
        except conditions.NotComparable as refused:
            compared, why = None, str(refused)
        return {"conditions": {"own": {"campaign": own.campaign, "label": own.label, "conditions": own.conditions}, "rows": compared.told() if compared else None, "refused": why,
                               "lines": compared.lines() if compared else []},
                "friday_1_0": mine, "references": rows, "source": REFERENCES["source"], "footnote": footnote(self.c.raw.get("evaluation_version"))}


    def _compared(self, own: conditions.Record, totals: Mapping[str, Any], mine: Mapping[str, Any]) -> conditions.Comparison:
        """The reference columns beside this campaign, each row with the conditions that differ; refused for a column without its record.
        A cost is of the tasks settled: over another number of tasks it is another quantity, and gets no ratio."""
        records = conditions.load(CONDITIONS) if CONDITIONS.is_dir() else {}
        table = conditions.Comparison({**records, own.campaign: own})
        settled = totals["practice_assisted"]["coverage"]["numerator"]

        def quantities(key: str, words: str, value: Any) -> list[conditions.Quantity]:
            return [conditions.Quantity(own.campaign, value, f"{words}, {settled} tasks"),
                    *(conditions.Quantity(RECORD_OF[name], ref[key], f"{words}, {ref['tasks_resolved']['of_tasks']} tasks") for name, ref in REFERENCES["columns"].items())]

        table.row("hours, wall time", "time", quantities("hours", "first to last event of the campaign", mine["hours"]))
        table.row("budget tokens (M)", "tokens", quantities("budget_tokens_M", "uncached input, cache writes and output of every role", None if totals.get("turns_without_an_end") else mine["budget_tokens_M"]))
        table.row("full tokens (M)", "tokens", quantities("full_tokens_M", "every token of every role, cache reads too", None if totals.get("turns_without_an_end") else mine["full_tokens_M"]))
        table.row("episodes", "episodes", quantities("episodes", "simulator episodes of every class", mine["episodes"]))
        table.row("tasks resolved", "success", [
            conditions.Quantity(own.campaign, Tally(Measure.OUTCOME, **{name: totals["practice_assisted"][name] for name in ("met", "not_met", "undetermined", "invalid", "missing")}), "tasks with a verdict run from the registered start with both principles met, after practice runs from that start"),
            *(conditions.Quantity(RECORD_OF[name], Rate(ref["tasks_resolved"]["tasks"], ref["tasks_resolved"]["of_tasks"], "tasks"), RESOLVED_MEANS[name]) for name, ref in REFERENCES["columns"].items())])
        return table


def ordinary_figure(ordinary: list[Mapping[str, Any]], *, first: Mapping[str, Any], settled: Mapping[str, Any] | None, why_invalid: Any) -> dict[str, Any]:
    """The ordinary-start figure of a task from its runs from the ordinary start (``run:host:ordinary:<n>``, in order):

    ``met`` (the first valid run completed with both principles met), ``unsuccessful`` (the first valid run, with what
    failed), ``invalid`` (runs were made and none was valid: how many and why), ``missing`` (no run from that start:
    the task was unresolved before it, or the campaign stopped). Invalid runs before the first valid one are listed."""
    invalid = []
    for run in ordinary:
        outputs = run["outputs"]
        if not outputs.get("valid"):
            invalid.append({"run": run.get("name"), "why": why_invalid(run)})
            continue
        verdict = outputs.get("verdict") or {}
        failed = ([] if verdict.get("completed") else ["not completed"]) + [f"{name} {word}" for name, word in sorted((verdict.get("principles") or {}).items()) if word != "met"]
        told = {"figure": "met" if outputs.get("met") else "unsuccessful", "run": run.get("name"), "program": outputs.get("bundle_hash"), "invalid_before": invalid}
        if not outputs.get("met"):
            told["failed"] = failed or ["not met"]
        return told
    if invalid:
        return {"figure": "invalid", "runs": len(invalid), "invalid_before": invalid}
    if first.get("judgement") not in (None, "frozen"):
        why = f"the task was unresolved before it (the first program was judged {first.get('judgement')})"
    elif settled:
        why = "the task settled with no run from the ordinary start"
    else:
        why = "the campaign stopped before the run from the ordinary start"
    return {"figure": "missing", "why": why, "invalid_before": []}


def ordinary_counts(figures: list[Mapping[str, Any]], tasks: int) -> dict[str, Any]:
    """The four ordinary-start counts apart (a task not opened is missing)."""
    counts = {name: sum(1 for figure in figures if figure.get("figure") == name) for name in ("met", "unsuccessful", "invalid", "missing")}
    counts["missing"] += tasks - len(figures)
    counts["of"] = tasks
    counts["words"] = f"{counts['met']} met, {counts['unsuccessful']} unsuccessful, {counts['invalid']} invalid, {counts['missing']} missing of {tasks}"
    return counts


def _ordinary_words(figure: Mapping[str, Any]) -> str:
    words = str(figure.get("figure"))
    if figure.get("failed"):
        words += f" ({', '.join(figure['failed'])})"
    if figure.get("figure") == "invalid":
        words += f" ({figure['runs']} runs: " + "; ".join(f"{item['run']}: {', '.join(item['why'])}" for item in figure["invalid_before"]) + ")"
    elif figure.get("invalid_before"):
        words += f", after {len(figure['invalid_before'])} invalid"
    if figure.get("why"):
        words += f": {figure['why']}"
    return words


USAGE_KEYS = ("input_tokens", "cache_creation_input_tokens", "output_tokens", "cache_read_input_tokens")


def _usage(value: Any) -> dict[str, int] | None:
    if isinstance(value, Mapping) and all(isinstance(value.get(item), int) for item in USAGE_KEYS):
        return {item: int(value[item]) for item in USAGE_KEYS}
    return None


def own_usages(path: Path, ledger: Iterable[Mapping[str, Any]]) -> dict[str, dict[str, Any]]:
    """Each client process's own tokens, by its ledger session: ``{budget_tokens, full_tokens, from}``.

    A row written after the charge fix (28161d6) names its charge (``raw.usage_reading.charge``): the increment of the
    process's ``modelUsage`` over what the client carried in, its own usage; that is read. A ledger with rows written
    before it charged the client's ``modelUsage``, which runs on over a resumed session: its rows are read again by the
    sessions layer's ``recount`` (read only; the same rule), and a row that names its charge keeps it. Without
    ``recount`` (a tree older than the fix), a row's result ``usage``, else its stream's, else the ledger's usage."""
    rows = [row for row in ledger if row.get("entry") == "session_end"]
    told: dict[str, dict[str, Any]] = {}

    def put(session: Any, usage: Mapping[str, Any] | None, source: str) -> None:
        if usage is None:
            told[str(session)] = {"budget_tokens": None, "full_tokens": None, "from": None}
            return
        budget = int(usage["input_tokens"]) + int(usage["cache_creation_input_tokens"]) + int(usage["output_tokens"])
        told[str(session)] = {"budget_tokens": budget, "full_tokens": budget + int(usage["cache_read_input_tokens"]), "from": source}

    def reading(row: Mapping[str, Any]) -> Mapping[str, Any]:
        raw = row.get("raw") if isinstance(row.get("raw"), Mapping) else {}
        return raw.get("usage_reading") if isinstance(raw.get("usage_reading"), Mapping) else {}

    unfixed = [row for row in rows if not _usage((reading(row).get("charge") or {}).get("usage"))]
    if unfixed:
        try:
            from friday_one.sessions import recount
        except ImportError:
            recount = None
        again = recount(path) if recount is not None and path.is_file() else None
        for item in (again or {}).get("processes") or ():
            if item.get("own_budget_tokens") is not None:
                told[str(item.get("session"))] = {"budget_tokens": int(item["own_budget_tokens"]), "full_tokens": int(item["own_full_tokens"]),
                                                  "from": f"recount:{item.get('from')}"}
        for row in unfixed:
            if str(row.get("session")) not in told:
                usage = reading(row)
                if _usage(usage.get("result_usage")) and usage.get("reads_as") != "cumulative":
                    put(row.get("session"), _usage(usage.get("result_usage")), "result_usage")
                elif _usage(usage.get("stream_usage")):
                    put(row.get("session"), _usage(usage.get("stream_usage")), "stream_usage")
                else:
                    put(row.get("session"), _usage(row.get("usage")), "ledger_usage")
    for row in rows:
        charge = reading(row).get("charge") or {}
        if _usage(charge.get("usage")):
            put(row.get("session"), _usage(charge.get("usage")), f"ledger_charge:{charge.get('from')}")
    return told


def _claim_identities(forms: Any) -> dict[str, str] | None:
    """``claims[label].identity`` of a ``forms.json``, by label; None when it records no claims."""
    claims = forms.get("claims") if isinstance(forms, Mapping) else None
    if not isinstance(claims, Mapping) or not claims:
        return None
    return {str(label): str(value.get("identity")) for label, value in claims.items() if isinstance(value, Mapping) and value.get("identity")}


def _claims(model: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """The Actor-written fields of each condition and effect of every skill (``support`` and ``counterexamples`` are the Host's)."""
    told: dict[str, dict[str, Any]] = {"conditions": {}, "effects": {}}
    for skill in model.get("skills") or ():
        for kind in ("conditions", "effects"):
            for item in skill.get(kind) or ():
                if isinstance(item, Mapping):
                    told[kind][f"{skill.get('name')}:{item.get('name')}"] = {key: value for key, value in item.items() if key not in ("support", "counterexamples")}
    return told


# ---------------------------------------------------------------------------------------------- markdown
def _fmt(value: Any, digits: int = 2) -> str:
    if value is None:
        return "—"
    if isinstance(value, float):
        return f"{value:.{digits}f}"
    if isinstance(value, list) and len(value) == 2 and all(isinstance(v, int) for v in value):
        return f"{value[0]} of {value[1]}"
    if isinstance(value, Mapping):
        return ", ".join(f"{k} {_fmt(v)}" for k, v in value.items()) or "none"
    return str(value)


def _conflict_lines(counts: Mapping[str, Any], told: Mapping[str, Any]) -> list[str]:
    """What the counts of verified entries do not tell: how many are under review, which conflicts lost their rows to
    ``attribute_elsewhere``, and which a closing left open."""
    def named(items: Sequence[Mapping[str, Any]] | None) -> str:
        return "not on record" if items is None else ", ".join(f"{item['event']} ({item['kind']} on {item['entry']}, of the round {item['since_round']})" for item in items) or "none"

    def by_round(rounds: Mapping[str, Any]) -> str:
        return "; ".join(f"{name}: {named(items)}" for name, items in rounds.items()) or "none"

    within, without = (counts.get(key) or {} for key in ("with_independent", "without_independent"))
    return [f"- of these under review, a conflict being open on the entry's version: {_fmt(within.get('verified_under_review'))} with the independent route; {_fmt(without.get('verified_under_review'))} without it",
            f"- verified on the records of the exact version: {_fmt(within.get('verified_exact_total'))}, of these under review {_fmt(within.get('verified_exact_under_review'))}",
            f"- conflicts disposed of by attribute_elsewhere, by round (their rows count for nothing since; nothing read the cited row against the attribution): {by_round(told.get('attributed_elsewhere') or {})}",
            f"- conflicts left open at each closing (closing asks for none): {by_round(told.get('left_open_at_closing') or {})}"]


def _effectiveness_lines(told: Any) -> list[str]:
    if not isinstance(told, Mapping):
        return ["- where each candidate stopped: not recorded"]
    lines = ["", "| candidates from | never discovered | examined and rejected | unverified for budget | unverified for evidence (insufficient by reason) | never gated | verified | "
             "admitted |", "|---|---|---|---|---|---|---|---|"]
    for name, item in [*told["per_task"].items(), ("total", told["total"])]:
        lines.append(f"| {name} | {item['never_discovered']} | {item['examined_rejected']} | {item['unverified_for_budget']} | {item['unverified_for_evidence']} "
                     f"({_fmt(item['insufficient_by_reason']) if item['insufficient_by_reason'] else 'none insufficient'}) | {item['never_gated']} | {item['verified']} | "
                     f"{item['four_facts_registered_1_0']['admitted']} |")
    return lines + [""]


def _gate_words(told: Mapping[str, Any]) -> str:
    def by(key: str) -> str:
        return ", ".join(f"{why} {n}" for why, n in sorted((told.get(key) or {}).items())) or "none"

    return (f"verified {told.get('verified', 0)} of {told.get('experiments', 0)}; working phase passed, confirmation not run: {told.get('awaiting_final', 0)} (in no count of verified); failed {by('failed')}; "
            f"insufficient {by('insufficient')}; not started for budget, by phase: {by('not_started')}; without an end on record: {told.get('open', 0)}")


def _reuse_lines(reuse: Mapping[str, Any]) -> list[str]:
    lines = ["", "### Reuse of each final program, four kinds apart", "",
             "| task | functions by origin | lines by origin | direct library calls (static; at run time) | copied or adapted | operator kit | library skills its task's planners entered, by whose program |",
             "|---|---|---|---|---|---|---|"]
    ways = ["", "How the library's code reached each final program: a function in one way only, with the entries it came from.", "",
            "| task | linked by name (the package runs) | copied unchanged into the program's text | copied and edited | read from |", "|---|---|---|---|---|"]
    for T, told in reuse.items():
        if told is None:
            lines.append(f"| {T} | — | — | — | — | — | — |")
            continue
        direct = told["direct_library_calls"]
        by_way, source = told["library_code_by_way"], told["source"]
        plain = [item for item in told["copied_or_adapted"] if (item["from"] or {}).get("how") == provenance.UNCHANGED[0]]
        copies = "; ".join([*([f"{len(plain)} under their own names, unchanged"] if plain else []), *(
            f"{item['name']} ← {(item['from'] or {}).get('name')} ({(item['from'] or {}).get('how')}, {(item['from'] or {}).get('similarity')})" for item in told["copied_or_adapted"] if item not in plain)]) or "none"
        ways.append(f"| {T} | " + " | ".join(f"{len(by_way[way]['functions'])} function{'s' * (len(by_way[way]['functions']) != 1)}, {by_way[way]['lines']} lines ({', '.join(by_way[way]['entries'])})" if by_way[way]["functions"] else "none" for way in provenance.WAYS)
                    + f" | {source['record'] or 'the program and its package, read again'}{'; told otherwise there: ' + ', '.join(sorted(item['name'] for item in source['differs_from_the_record'])) if source['differs_from_the_record'] else ''} |")
        lines.append(f"| {T} | {_fmt(told['functions_by_origin'])} | {_fmt(told['lines_by_origin']['lines'])} | "
                     f"{', '.join(item['name'] for item in direct['functions']) or 'none'}; {_fmt(direct['runtime_calls_in_final_runs'])} | {copies} | "
                     f"{told['operator_kit']['functions']} functions, {told['operator_kit']['lines']} lines | {_ways(told.get('planner_skill_reuse'))} |")
    lines.append("Calls of kit and task functions at run time are not recorded (the call watch watches library functions only); "
                 "the rest of this table is static, from each program's sources and the release it was linked against.")
    return [*lines, *ways, "", "A copy runs as the program's own text: no call watch sees it, and no count of calls or of entries entered at run time holds it. The Host's record compares a program with the functions "
            "it is linked against; an edited copy of another function of the release is found here, and named where that record tells it otherwise."]


def _ways(told: Mapping[str, Any] | None) -> str:
    return "; ".join(f"{str(kind).replace('_', ' ')}: {', '.join(entries)}" for kind, entries in (told or {}).items() if entries) or "none"


def _release_words(told: Mapping[str, Any]) -> str:
    words = (f"{told.get('release')} (release file {str(told.get('release_file_sha256'))[:12] if told.get('release_file_sha256') else 'none'}; "
             f"package {told.get('package')} {str(told.get('package_manifest_sha256'))[:12]})")
    if "bundle_package" in told and told.get("bundle_package") != told.get("package"):
        words += f"; the program carries package {told.get('bundle_package')} {str(told.get('bundle_package_manifest_sha256'))[:12]}"
    return words


def _cut(turn: Mapping[str, Any]) -> bool:
    """Whether a conversation's row is an attempt a kill cut: 1.0 left it without tokens; 1.0.1 writes what it used, and ``complete: false``."""
    return turn.get("complete") is False or not isinstance(turn.get("budget_tokens"), int)


def _by_stage(stages: Mapping[str, Any]) -> dict[str, str]:
    return {stage: f"{value['budget_tokens']}/{value['full_tokens']}" for stage, value in stages.items()}


def _per_item(library: Mapping[str, Any]) -> dict[str, str]:
    routes = (library.get("costs") or {}).get("by_state_and_route") or {}
    return {key: f"{value['episodes_per_item']:.1f} episodes, {value['simulator_s_per_item']:.2f} s" for key, value in routes.items()}


def _counted_by_runs(library: Mapping[str, Any]) -> str:
    """Why the episodes of these costs are not the counts on record: each experiment whose record held another number."""
    notes = {xid: note for item in (library.get("costs") or {}).get("items") or () for xid, note in (item.get("episodes_notes") or {}).items()}
    return f" (episodes counted by the runs: {'; '.join(f'{xid}: {notes[xid]}' for xid in sorted(notes))})" if notes else ""


def markdown(report: Mapping[str, Any]) -> str:
    if report["mode"]["kind"] != "learning":
        void = [T for T, one in report["monitors"].items() if one["without_a_working_monitor"]]
        return "\n".join([f"# Evaluation of given programs: {report.get('name')}", "", *task_account.mode_lines(report["mode"]), *given_programs.evaluation_lines(report["given_programs"]),
                          *([f"Executed without a working monitor: {', '.join(void)}.", ""] if void else [])]) + "\n"
    eff, learn, comp = report["efficiency"], report["learning"], report["comparison"]
    lines = [f"# Campaign report: {report.get('name')}", "", f"Tasks in order: {', '.join(report['tasks'])}. Model {report.get('model')}, effort {report.get('effort')}.",
             "A dash is a figure the records do not give; its reason is listed at the end.", "", *task_account.mode_lines(report["mode"]), *given_programs.initial_library_lines(report["initial_library"]), *figures.lines(report["figures"]), *(code_origin.lines(report["figures"]["code_origin"]) if report["figures"]["code_origin"] is not None else ["Static code attribution is unavailable without the separate reference corpus.", ""]), *observed.lines(report["observed"]), *task_account.lines(report["account"]), *later_records.lines(report["later_records"]), *time_ledger.lines(eff), *efficiency.lines(report["learning_curve"]), "## Efficiency, per task", ""]
    head = "| figure | " + " | ".join(item["T"] for item in eff["per_task"]) + " |"
    lines += [head, "|---|" + "---|" * len(eff["per_task"])]

    def row(name: str, get: Any) -> None:
        cells = []
        for item in eff["per_task"]:
            try:
                cells.append(_fmt(get(item)) if item.get("opened") else "not opened")
            except (KeyError, TypeError):
                cells.append("—")
        lines.append(f"| {name} | " + " | ".join(cells) + " |")

    row("task", lambda t: t["task"])
    row("resolved (practice-assisted)", lambda t: t["outcome"]["resolved_practice_assisted"])
    row("unresolved reason", lambda t: t["outcome"]["unresolved_reason"])
    row("ordinary start (first valid run)", lambda t: _ordinary_words(t["outcome"]["ordinary_start"]))
    row("ordinary start after revisions (not the figure)", lambda t: [f"{item['stage']}: {item['figure']}" for item in t["outcome"]["ordinary_start_after_revisions"]] or "none")
    row("final verification (start: met)", lambda t: {k: v.get("met") for k, v in (t["outcome"]["final_verification"] or {}).items()})
    row("quality failures", lambda t: t["outcome"]["quality_failures"])
    row("time to first code write (s)", lambda t: t["times"]["to_first_code_write_s"])
    row("time to first accepted program (s)", lambda t: t["times"]["to_first_accepted_s"])
    row("time to the first program executed (s)", lambda t: t["times"]["to_first_executed_program_s"])
    row("time to the first run that completed the goal, practice included (s)", lambda t: t["times"]["to_first_completed_s"])
    row("time to the first run with the goal and both principles (s)", lambda t: t["times"]["to_first_success_s"])
    row("wall (s)", lambda t: t["times"]["wall_s"])
    row("holds (s)", lambda t: {k: v for k, v in t["times"]["holds_s"].items() if k not in t["times"]["external_delays_s"]})
    row("external delays: GPU wait, services hold, free disk below its floor (s)", lambda t: t["times"]["external_delays_s"])
    row("intrinsic (s)", lambda t: t["times"]["intrinsic_s"])
    row("Host processing (s)", lambda t: t["times"]["host_processing_s"])
    row("simulator by class (s)", lambda t: t["times"]["simulator_s_by_class"])
    for role in ROLES:
        row(f"{role}: model time (s)", lambda t, role=role: t["roles"][role]["model_s"])
        row(f"{role}: client wall less Host tools (s)", lambda t, role=role: t["roles"][role]["client_wall_less_host_tools_s"])
        row(f"{role}: budget / full tokens (each process's own)", lambda t, role=role: f"{t['roles'][role]['budget_tokens']} / {t['roles'][role]['full_tokens']}")
        row(f"{role}: the ledger charged (budget / full)", lambda t, role=role: f"{t['roles'][role]['ledger_charged']['budget_tokens']} / {t['roles'][role]['ledger_charged']['full_tokens']}")
        row(f"{role}: budget/full tokens by stage", lambda t, role=role: {**_by_stage(t["roles"][role]["by_stage"]),
                                                                          **({"turns whose stage was found by time": t["roles"][role]["stage_from"]["time"]}
                                                                             if t["roles"][role]["stage_fallback_by_time_used"] else {})})
        row(f"{role}: GPU wait of its runs / noted on its calls (s)", lambda t, role=role: f"{t['roles'][role]['gpu_wait_of_its_runs_s']:.2f} / {t['roles'][role]['gpu_wait_noted_on_its_calls_s']:.2f}")
        row(f"{role}: turns / client processes", lambda t, role=role: f"{t['roles'][role]['turns']} / {t['roles'][role]['client_processes']}")
    row("verdict runs (counted, invalid)", lambda t: f"{t['counts']['verdict_runs']} ({t['counts']['verdict_runs_counted']}, {t['counts']['verdict_runs_invalid']})")
    row("revisions", lambda t: t["counts"]["revisions"])
    row("checks passed / refused", lambda t: f"{_fmt(t['counts']['checks']['passed'])} / {_fmt(t['counts']['checks']['refused'])}")
    row("checks by stage (passed/refused)", lambda t: {stage: "—" if v is None else f"{v['passed']}/{v['refused']}" for stage, v in t["counts"]["checks"]["by_stage"].items()})
    row("episodes by class", lambda t: t["counts"]["episodes_by_class"])
    row("practice before first / accepting verdict", lambda t: f"{_fmt(t['counts']['practice_runs_before_first_verdict'])} / {_fmt(t['counts']['practice_runs_before_accepting_verdict'])}")
    row("monitor thresholds shown / stated not shown", lambda t: t["counts"]["monitor_thresholds"])
    row("perception (Actor)", lambda t: {k: f"{v['calls']} calls, {v['host_s']:.2f} s" for k, v in t["perception"]["actor"].items()})
    row("perception (Proposer)", lambda t: {k: f"{v['calls']} calls, {v['host_s']:.2f} s" for k, v in t["perception"]["proposer"].items()})
    row("library the program was authored with", lambda t: _release_words(t["provenance"]["authored_with"]))
    row("library released after the task's curation", lambda t: _release_words(t["provenance"]["released_after_curation"]))
    row("final evaluation: program, library", lambda t: "—" if t["provenance"]["final_evaluation"] is None else
        f"bundle {str(t['provenance']['final_evaluation']['bundle_hash'])[:12]}, " + _release_words(t["provenance"]["final_evaluation"]))
    row("final dependencies (entry@version, copy)", lambda t: "—" if t["provenance"]["final_evaluation"] is None else
        [f"{d['name']} {d['entry']}@{str(d['version'])[:12]} copy {str(d['copy_sha256'])[:12]}" for d in t["provenance"]["final_evaluation"]["dependencies"] or ()] or "none")
    row("final dependencies differ from the authored ones", lambda t: "—" if t["provenance"]["final_differs_from_authored"] is None else
        (f"yes: {[c['name'] + ' ' + c['change'] for c in t['provenance']['final_differs_from_authored']['changes']]}"
         if t["provenance"]["final_differs_from_authored"]["differ"] else str(t["provenance"]["final_differs_from_authored"]["differ"]).lower()))
    row("library before → after (size)", lambda t: f"{t['library']['before']} ({_fmt(t['library']['size_before'])}) → {t['library']['after']} ({_fmt(t['library']['size_after'])})")
    lines += ["", "Perception queries' tokens are part of their turns' tokens and are not separable from them.", "", "## Efficiency, the experiment", ""]
    total = eff["experiment"]
    lines.append(f"- holds_s: {_fmt({k: v for k, v in total['holds_s'].items() if k not in total['external_delays_s']})}")
    for key in ("wall_s", "intrinsic_s", "external_delays_s", "budget_tokens", "full_tokens", "tokens_by_role", "ledger_charged_by_role", "ledger_charged_beyond_own_usage", "episodes_by_class"):
        lines.append(f"- {key}: {_fmt(total.get(key))}")
    lines.append(f"- resolved with practice: {total['practice_assisted']['words']}")
    lines.append(f"- final verification from fresh starts: {total['final_fresh']['words']}")
    lines.append(f"- ordinary start (first valid run of each task): {total['ordinary_start']['words']}")
    for role, stages in total["tokens_by_role_and_stage"].items():
        lines.append(f"- {role} budget/full tokens by stage: {_fmt(_by_stage(stages))}")
    lines += ["", "Per-task series (no claim): " + "; ".join(f"{s['T']} {s['budget_tokens']} tokens, {s['episodes']} episodes, {s['intrinsic_h']:.3f} h" for s in eff["series"]), "",
              "## Learning", "",
              "A counterexample is repaired when a revision taken meets its scene in a valid retest in which the change the scene asks for, if it asks for one, was made; handed to a "
              "revision or not.", "",
              "| task | questions | valid trials | counterexamples found | handed | repaired | of them handed | met unhanded | not repaired (why) | late counterexample | model changes with evidence |",
              "|---|---|---|---|---|---|---|---|---|---|---|"]
    for T, item in learn["per_task"].items():
        p, cx = item["proposer"], item["counterexamples"]
        lines.append(f"| {T} | {p['questions']} | {p['valid_trials']} | {cx['found']} | {cx['handed']} | {cx['repaired']} | {cx['repaired_handed']} | "
                     f"{cx['repaired_without_being_handed']} | {cx['not_repaired']}{' (' + _fmt(cx['not_repaired_why']) + ')' if cx['not_repaired'] else ''} | "
                     f"{_fmt(item['late_counterexample'])} | {_fmt(item['conditions_and_effects_changed_with_evidence'])} |")
    lines += ["", "Whether each counterexample was tested again: recovered under the change its scene asks for; met, where it asks for none; failed again; not tested again, because the "
              "program met the task and the change never came (avoided), because the run shows neither (not tested), or because the record does not say (not known). None of the last "
              "three is a repair, and an avoided change leaves recovery unverified.", "",
              "| task | found | of them ask a change | of them recovered themselves (the step the change cut short was their one sign) | recovered | met | failed | avoided | not tested | not known | no valid run | no revision ran from it | protected scenes that ask a change: made in "
              "the version in force / in an earlier one only / never / not known |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for T, item in learn["per_task"].items():
        again, kept = item["counterexamples"]["tested_again"], (item.get("protected_starts") or {}).get("from_a_trial") or {}
        told = " | ".join(str(again[word]) for word in retested.SHOWS)
        changes = " / ".join(str(kept[word]) for word in ("made_in_the_version_in_force", "made_in_an_adopted_version_only", "never_made", "unknown")) if kept.get("that_ask_a_change") else "none"
        lines.append(f"| {T} | {again['found']} | {again['of_them_ask_a_change']} | {again['found_though_recovered']} | {told} | {changes} |")
    lines += ["", "What each revision was tested by: of the starts it was run from, those whose run asked again what the start asks; in brackets, of those the version before had failed from.", ""]
    for T, item in learn["per_task"].items():
        behind = [f"{row['revision']} ({'taken' if row['taken'] else 'not taken'}): {row['tested']} of {row['retests']} ({row['failures_tested']} of {row['failures']})"
                  for row in item["counterexamples"]["tested_again"]["revisions"]]
        lines.append(f"- {T}: {'; '.join(behind) or 'no revision'}")
    lines += ["", "| task | protected starts | retests from them by revision (met of retested) | revisions refused for a protected start | claims credited at submission | "
              "with evidence of an earlier implementation, not credited at submission | conservative identity |", "|---|---|---|---|---|---|---|"]
    for T, item in learn["per_task"].items():
        guard, claims = item.get("protected_starts"), item.get("credited_at_submission")
        retests = "none" if not guard else "; ".join(f"{stage}: {told['met']} of {told['retests']} ({_fmt(told['by_start_kind'])})" for stage, told in guard["retests_by_revision"].items()) or "none"
        refused = "not recorded" if not guard else (", ".join(f"{one.get('stage') or one.get('revision')} ({', '.join(str(f.get('start_kind')) for f in one['failed'])})"
                                                                 for one in guard["revisions_refused_for_a_protected_start"]) or "0")
        lines.append(f"| {T} | {'not recorded' if not guard else str(guard['protected_starts']) + ' (' + _fmt(guard['by_start_kind']) + ')'} | {retests} | {refused} | "
                     + ("not recorded | not recorded | not recorded |" if not claims else
                        f"{claims['credited_to_the_current_implementation']} of {claims['claims']} | {claims['historical_evidence_not_credited']} | {claims['conservative_identity']} |"))
    lines += ["", "Credited at submission: what the declaration of the task's last program carried when it was frozen, from the runs its conversation held then. No run after the submission is in it."]
    lines += claim_evidence.lines(learn["claims_on_record"], list(learn["per_task"])) if learn["claims_on_record"] else []
    library = learn["library"]
    lines += ["", "### The library", ""]
    for entry in library.get("entries") or ():
        lines.append(f"- {entry['entry']} `{entry['name']}` ({entry['kind']}): state {entry['state']} ({entry['reason']}, route {entry['route']}); offered in "
                     f"{_fmt(entry.get('offered_in_releases'))}; admitted provisional in the rounds {_fmt([o['round'] for o in entry['admission']['offered_provisional']])}; "
                     f"invoked at run time {_fmt({k: v['runs_entered'] for k, v in entry['runtime_invocation']['by_task'].items()})}; by later tasks' frozen programs "
                     f"{_fmt(entry['invoked_by_later_tasks_frozen_programs'])}; functions of it in final programs "
                     + ("; ".join(f"{T}: " + ", ".join(f"{n} {way.replace('_', ' ')}" for way, n in ways.items()) for T, ways in (entry.get("functions_in_final_programs_by_way") or {}).items()) or "none"))
    counts = library.get("counts") or {}
    lines += [f"- verified with the independent route: {_fmt((counts.get('with_independent') or {}).get('verified_total'))}; without it: "
              f"{_fmt((counts.get('without_independent') or {}).get('verified_total'))}",
              *_conflict_lines(counts, library.get("conflicts") or {}),
              f"- funnel exits: {_fmt((library.get('funnel') or {}).get('exits'))}",
              *[f"- funnel, {key}: {_fmt(value)}" for key, value in (library.get("funnel") or {}).items() if key not in ("stages", "exits", "zeros", "items")],
              f"- experiments by kind and outcome: {_fmt(library.get('experiments_by_outcome'))}", f"- hypotheses that stay unverified: {len(library.get('hypotheses_unverified') or ())}",
              *([f"- hypotheses on conditions and effects, which no gate tests and no count of candidates holds: {len(library['hypotheses_on_claims'])}"] if library.get("hypotheses_on_claims") else []),
              "- replacement experiments, one outcome each: " + _gate_words(library.get("gate_outcomes") or {}),
              *_effectiveness_lines(library.get("effectiveness")),
              f"- cost per item by state and route: {_fmt(_per_item(library))}" + _counted_by_runs(library),
              "- the Curator's rounds (a round's tokens are its total, not split between the items it closed): "
              + "; ".join(f"{line['round']}: {_fmt(line['turns'])} turns, {_fmt(line['budget_tokens'])} budget / {_fmt(line['full_tokens'])} full tokens, "
                          f"{_fmt(line['episodes_spent'])} of {_fmt(line['episodes_limit'])} episodes, closed {_fmt(line.get('items_closed') or 'none')}, "
                          f"release {_fmt(line.get('release'))} with {_fmt(line.get('changes'))} changes, {_fmt(line.get('offered_visible'))} of {_fmt(line.get('offered'))} offered visible on a card, "
                          f"controls reused {_fmt(line.get('controls_reused'))}, still to verify {_fmt((line.get('still_to_verify') or {}).get('episodes_needed'))} episodes"
                          for line in library.get("rounds") or ()),
              *_reuse_lines(library.get("reuse_by_origin") or {}),
              *(reuse_facts.use_lines(library["facts_of_use"], {task: f"T{n}" for n, task in enumerate(report["tasks"], 1)}) if library.get("facts_of_use") is not None else ()), "",
              "## Comparison", "", f"Reference columns: {comp['source']}. No figure stands beside another without the conditions that differ.", ""]
    mine, compared = comp["friday_1_0"], comp["conditions"]
    lines += compared["lines"] or [f"Not printed: {compared['refused']}."]
    over = (mine["ledger_charged_budget_tokens_M"] or 0) - (mine["budget_tokens_M"] or 0)
    lines += ["", f"This campaign: hours without its waits {_fmt(mine['intrinsic_hours'], 3)}; episodes {_fmt(mine['episodes_by_class'])}; with practice {mine['practice_assisted']['words']}; "
              f"ordinary start {mine['ordinary_start']['words']}; fresh starts {mine['final_fresh']['words']}. The final verification on fresh LIBERO starts has no reference column: the references' final evaluations "
              "(held-out LIBERO starts, SafeLIBERO without new work) ask other questions and are not set beside it.",
              "", f"Its tokens are each client process's own; the sessions ledger charged {_fmt(mine['ledger_charged_budget_tokens_M'], 3)} M budget and "
              f"{_fmt(mine['ledger_charged_full_tokens_M'], 3)} M full tokens"
              + (f", an over-charge of {_fmt(over, 3)} M budget tokens (a ledger written before 28161d6 charged the client's modelUsage, which on a resumed "
                 "session holds the earlier processes' tokens again)." if over > 0.0005 else " (its charge is the process's own usage).")]
    lines += ["", f"Note: {comp['footnote']}", "", "## Coverage", "", "| figure | recorded |", "|---|---|"]
    lines += [f"| {item['figure']} | {item['recorded']} |" for item in report["coverage"]]
    if report["folded_figures"]:
        lines += ["", "## Figures that fold two questions", ""] + [f"- `{one}`" for one in report["folded_figures"]]
    lines += ["", "## Figures without data", ""] + [f"- `{path}`: {why}" for path, why in report["why_null"].items()]
    lines += ["", *task_account.host_only_lines(report["host_only"]["attribution"]), *claim_evidence.held_out_lines(report["host_only"]["held_out_claims"], list(learn["per_task"]))]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------------------------- command
def of_given_programs(campaign: Campaign) -> dict[str, Any]:
    """The report of a zero-token evaluation: none of the figures of a learning campaign, whose keys it therefore does not have."""
    c = campaign
    runs = {f"T{k}": [{"sid": event["step"], "class": "given", "name": (event["outputs"].get("run") or {}).get("name"), "outputs": dict(event["outputs"]), "time": float(event["time"])}
                      for event in events if event.get("kind") == "step_done" and str(event.get("step")).startswith(given_programs.STEP) and event.get("outputs")] for k, events in c.task_events.items()}
    return {"schema": 2, "campaign": str(c.dir), "name": c.raw.get("name"), "tasks": c.tasks, "mode": task_account.mode_of(c.raw), "given_programs": given_programs.evaluation(c.dir, c.raw, c.events, c.task_events),
            "monitors": {T: later_records.monitors(c.dir, one) for T, one in runs.items() if one}, "record_bytes": later_records.record_bytes(c.episodes, runs),
            "conditions": conditions.of_campaign(c.as_met).conditions}


def build(directory: Path | str) -> dict[str, Any]:
    campaign = Campaign(Path(directory))
    return of_given_programs(campaign) if task_account.mode_of(campaign.raw)["kind"] != "learning" else Report(campaign).build()


def write(directory: Path | str, out: Path | str | None = None) -> tuple[Path, Path]:
    report = build(directory)
    target = Path(out) if out is not None else Path(directory) / "report"
    target.mkdir(parents=True, exist_ok=True)
    if "host_only" in report:  # a learning campaign's: every attempt on record, beside the report (:mod:`friday_one.attempt_store`)
        given = SimpleNamespace(dir=Path(directory), run_root=Path(directory) / "run-root", tasks=report["tasks"], raw=_json(Path(directory) / "campaign.json") or {})
        try:
            report["host_only"]["attempts"] = attempt_store.beside_the_report(given, target)
        except Exception as error:  # noqa: BLE001 - the store is derived and can be made again: no error in it costs the report, and the report says each
            at = traceback.extract_tb(error.__traceback__)[-1]
            report["host_only"]["attempts"] = None
            report["why_null"]["host_only.attempts"] = f"the store of the attempts could not be made: {type(error).__name__}: {error} ({Path(at.filename).name}:{at.lineno})"
    as_json, as_md = target / "report.json", target / "report.md"
    as_json.write_text(json.dumps(report, indent=1, sort_keys=True, default=str) + "\n", encoding="utf-8")
    as_md.write_text(markdown(report), encoding="utf-8")
    return as_json, as_md


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m friday_one.campaign_report", description=__doc__.split("\n\n")[0])
    parser.add_argument("dir")
    parser.add_argument("--out", default=None)
    arguments = parser.parse_args(argv)
    for path in write(arguments.dir, arguments.out):
        print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
