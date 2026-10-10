"""Executor records with agent-visible quantities only (spec §2.1): one PhaseRecord per executed stage, classed pre | engage | actuate | release | post,
each with a source in executor | monitor | verifier. Truth fields are structurally absent: `run_record_from_call` copies a named subset of the executor's
CallRecord (P2: the executor's own stage checks are the robot's outcome sensing) and nothing else, and every record passes the truth-name guard. The verdict's
physical evidence is derived from the RunRecord, so the memory side can see nothing the verdict did not."""
from __future__ import annotations
from dataclasses import dataclass, field, asdict
from cap_pilot.agent.persist import guard_record
from cap_pilot.agent.verify import Evidence

PHASE_CLASSES = ("pre", "engage", "actuate", "release", "post")
SOURCES = ("executor", "monitor", "verifier")
STAGE_CLASS = {"rollout": "pre", "grasp_plan": "pre", "transport_plan": "pre", "grasp_exec": "engage", "lift": "actuate", "transport_exec": "actuate", "release": "release", "return": "post",
               "open_plan": "pre", "close_plan": "pre", "approach": "pre", "engage": "engage", "actuate": "actuate", "push": "actuate"}     # the drawer skills' stages (B-0037 (4); commit 2 Task 7)
VISIBLE_ROLLOUT = ("grasp_ok", "transport_ok", "return_ok", "all_ok", "candidate_idx", "n_checks", "detail")          # not its wall
SELF_REPORT = ("success", "failure_stage", "candidate_idx", "control_steps", "path_length_rad", "n_ik", "n_checks", "version")
CONTACT_SELF_REPORT = ("gap_final", "held_after_lift")
CONTACT_TRUTH_PREFIX = "truth"


@dataclass
class PhaseRecord:
    name: str
    cls: str
    ok: bool | None
    source: str
    sim_s: float | None = None
    signals: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class RunRecord:
    skill: str
    call_id: str
    phases: list
    first_failed: str | None
    cost: dict
    self_report: dict | None = None
    stamps: dict = field(default_factory=dict)

    def phase(self, name: str):
        return next((p for p in self.phases if p.name == name), None)

    def to_dict(self) -> dict:
        d = {"skill": self.skill, "call_id": self.call_id, "phases": [p.to_dict() for p in self.phases], "first_failed": self.first_failed, "cost": dict(self.cost),
             "self_report": self.self_report, "stamps": dict(self.stamps)}
        guard_record(d, "run record")
        return d


def _stage_dict(s) -> dict:
    return s if isinstance(s, dict) else s.d()


def run_record_from_call(rec, skill: str = "act", stamps: dict | None = None) -> RunRecord:
    """The agent-visible projection of an executor CallRecord (or any object with its attributes, as the tests' fakes): the planner's rollout as the first
    `pre` phase, one phase per executed stage, the contact log's non-truth fields as the grasp phase's signals, the executor's own outcome as `self_report`."""
    phases = []
    rollout = dict(getattr(rec, "rollout", None) or {})
    if rollout:
        phases.append(PhaseRecord("rollout", "pre", (bool(rollout["all_ok"]) if "all_ok" in rollout else None), "executor", None, {k: rollout[k] for k in VISIBLE_ROLLOUT if k in rollout}))
    contact = dict(getattr(rec, "contact", None) or {})
    for s in (getattr(rec, "stages", None) or []):
        s = _stage_dict(s)
        name = s.get("name")
        signals = {"detail": s.get("detail", "")}
        if name == "grasp_exec":
            signals.update({k: v for k, v in contact.items() if not str(k).startswith(CONTACT_TRUTH_PREFIX)})
        phases.append(PhaseRecord(name, STAGE_CLASS.get(name, "actuate"), (None if s.get("ok") is None else bool(s.get("ok"))), "executor", None, signals))
    self_report = {k: getattr(rec, k) for k in SELF_REPORT if hasattr(rec, k)}
    for k in CONTACT_SELF_REPORT:                                        # the closing's own two readings also in the self-report: a record without a grasp stage (the loop tests' fakes) keeps them
        if k in contact:
            self_report[k] = contact[k]
    return RunRecord(skill, getattr(rec, "call_id", None), phases, getattr(rec, "failure_stage", None), {"motion_s": float(getattr(rec, "sim_seconds", 0.0) or 0.0)},
                     self_report, dict(stamps or {}))


def evidence_from_run(run: RunRecord) -> Evidence:
    """v1.1's `physical_evidence` over the record: placed = the executor's own dest check (release stage ok) or its success, closed on nothing = gap below 4 mm."""
    engage = run.phase("grasp_exec"); release = run.phase("release"); report = run.self_report or {}
    sig = {} if engage is None else engage.signals                       # the executor always logs a grasp stage beside a contact log (primitive.py); a record without one answers from its self-report
    gap = sig.get("gap_final", report.get("gap_final")); held = sig.get("held_after_lift", report.get("held_after_lift"))
    closed_on_nothing = bool(run.first_failed == "grasp_exec" and (gap is not None and gap < 0.004))
    placed = bool(report.get("success")) or bool(release is not None and release.ok) and run.first_failed in (None, "return")
    return Evidence("physical", {"placed": placed, "closed_on_nothing": closed_on_nothing, "held_after_lift": held, "failure_stage": run.first_failed})
