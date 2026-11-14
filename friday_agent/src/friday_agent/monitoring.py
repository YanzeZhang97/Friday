"""Monitor contract.

A :class:`MonitorSpec` declares what a monitor uses -- its inputs, its target,
its conditions and thresholds, its schedule -- and where each of those choices
came from. A :class:`MonitorRunner` calls the monitor between control steps
with copies of the declared public inputs and turns everything it cannot stand
behind into ``unknown``: a missing, invalid, stale or repeated input, an error
or an overrun inside the monitor, an output outside the contract.

``unknown`` is never upgraded: only a fresh ``supported`` can carry a
``declare_done`` request, and ``not_supported`` only says that completion is
not supported yet. A ``declare_done`` request is accepted only from a monitor
whose declaration names a bounded hold (``check_schedule.confirm_hold_steps``):
the episode runner holds the arm for that many control steps and asks the
monitor once more, with ``force=True``, before the declaration stands.

The deadline is checked after the monitor returned. A monitor that never
returns is not interrupted here; that needs the process-level wall-clock
limit of the worker.

Every threshold, window, confirmation rule and schedule of a monitor is a
parameter of its declaration, chosen by whoever wrote the monitor and named
with its source; a later declaration may choose otherwise. The host's own
reference for evaluating judgements is not a parameter of any declaration.

``feature_pipeline`` names the features a monitor judges from. An entry that
is a word names something the monitor computes itself. An entry that is a
mapping asks the host for a feature (``feature.<name>`` among the required
inputs): a fixed perception module, a camera and a text prompt, computed on
the frame of each check of this monitor (:mod:`friday_agent.features`). No
model is called for it.
"""

from __future__ import annotations

import copy
import hashlib
import json
import math
import re
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, fields
from typing import Any

from friday_agent.isolation.loading import ShortTermState, describe_error

GOAL_STATUSES = ("supported", "not_supported", "unknown")
PROGRESS_STATUSES = ("opening", "no_significant_motion", "closing", "unknown")
REQUESTS = ("continue", "cancel", "observe", "recover", "declare_done", "stop_unknown")
SOURCE_ORIGINS = ("actor", "external_knowledge", "human_input")
# The fixed perception modules a declaration may ask the host for (friday_agent.features).
FEATURE_MODULES = ("segment_text_geometry",)
FEATURE_INPUT = "feature."
_FEATURE_KEYS = ("name", "module", "camera", "prompt", "max_requests")
_FEATURE_NAME = re.compile(r"[a-z][a-z0-9_]{0,39}")
_PROMPT_CHARACTERS = 200

# Thresholds live in these fields: each of their numbers needs its own source.
_THRESHOLD_FIELDS = ("validity_and_freshness", "window_and_conditions", "check_schedule", "progress_window_steps")
# The choice of the target and the combination of conditions need a source as a whole.
_CHOICE_FIELDS = ("target_binding", "window_and_conditions")
# What a monitor is given to read from its own declaration.
_PARAMETER_FIELDS = (
    "target_binding",
    "validity_and_freshness",
    "window_and_conditions",
    "check_schedule",
    "progress_window_steps",
    "recovery_map",
)


@dataclass(frozen=True)
class PublicInput:
    """One named public quantity with the time it was measured at.

    ``valid=False`` marks a value that exists but must not count as evidence,
    for instance a joint velocity the adapter filled with zeros.
    """

    value: Any
    time_s: float
    valid: bool = True
    source: str = "measured"


def _plain(value: Any, path: str) -> Any:
    """Copy plain data, mappings to dicts and sequences to tuples; reject the rest."""
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError(f"{path}: numbers must be finite")
        return value
    if isinstance(value, Mapping):
        if not all(isinstance(key, str) for key in value):
            raise ValueError(f"{path}: mapping keys must be strings")
        return {key: _plain(item, f"{path}.{key}") for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return tuple(_plain(item, f"{path}[{index}]") for index, item in enumerate(value))
    raise ValueError(f"{path}: {type(value).__name__} is not plain data")


def _jsonable(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: _jsonable(item) for key, item in value.items()}
    if isinstance(value, tuple):
        return [_jsonable(item) for item in value]
    return value


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _contains_number(value: Any) -> bool:
    if isinstance(value, tuple):
        return any(_contains_number(item) for item in value)
    if isinstance(value, dict):
        return any(_contains_number(item) for item in value.values())
    return _is_number(value)


def _numeric_paths(value: Any, path: str) -> list[str]:
    """Paths of the numbers below ``value``; a sequence holding numbers is one parameter."""
    if isinstance(value, dict):
        found: list[str] = []
        for key, item in value.items():
            found.extend(_numeric_paths(item, f"{path}.{key}"))
        return found
    if isinstance(value, tuple):
        return [path] if _contains_number(value) else []
    return [path] if _is_number(value) else []


def _positive_int(value: Any) -> bool:
    return type(value) is int and value > 0


@dataclass(frozen=True)
class MonitorSpec:
    """Declaration of one monitor. Field names follow the first-drawer runbook, section 3.1."""

    name: str
    required_inputs: tuple[str, ...]
    feature_pipeline: tuple[Any, ...]
    target_binding: dict[str, Any]
    validity_and_freshness: dict[str, Any]
    window_and_conditions: dict[str, Any]
    check_schedule: dict[str, Any]
    progress_window_steps: int
    recovery_map: dict[str, str]
    parameter_sources: dict[str, dict[str, str]]
    api_and_code_versions: dict[str, Any]
    evidence_refs: tuple[Any, ...]
    counterexamples: tuple[Any, ...]
    validation_status: dict[str, Any]

    def __post_init__(self) -> None:
        for item in fields(self):
            object.__setattr__(self, item.name, _plain(getattr(self, item.name), item.name))
        self._check_shape()
        self._check_sources()

    def _check_shape(self) -> None:
        if not isinstance(self.name, str) or not self.name:
            raise ValueError("name must be a non-empty string")
        for name in ("required_inputs", "feature_pipeline", "evidence_refs", "counterexamples"):
            if not isinstance(getattr(self, name), tuple):
                raise ValueError(f"{name} must be a sequence")
        for name in (
            "target_binding",
            "validity_and_freshness",
            "window_and_conditions",
            "check_schedule",
            "recovery_map",
            "parameter_sources",
            "api_and_code_versions",
            "validation_status",
        ):
            if not isinstance(getattr(self, name), dict):
                raise ValueError(f"{name} must be a mapping")
        if not self.required_inputs or not all(isinstance(item, str) and item for item in self.required_inputs):
            raise ValueError("required_inputs must name at least one public input")
        if not _positive_int(self.progress_window_steps):
            raise ValueError("progress_window_steps must be a positive integer")
        if not _positive_int(self.check_schedule.get("every_n_steps")):
            raise ValueError("check_schedule.every_n_steps must be a positive integer")
        deadline = self.check_schedule.get("deadline_s")
        if deadline is not None and not (_is_number(deadline) and deadline > 0):
            raise ValueError("check_schedule.deadline_s must be positive, or None while it is not measured")
        hold = self.check_schedule.get("confirm_hold_steps")
        if hold is not None and not _positive_int(hold):
            raise ValueError("check_schedule.confirm_hold_steps must be a positive integer when it is declared")
        max_age = self.validity_and_freshness.get("max_age_s")
        if not (_is_number(max_age) and max_age > 0):
            raise ValueError("validity_and_freshness.max_age_s must be a positive number")
        for event, recovery in self.recovery_map.items():
            if not isinstance(recovery, str) or not recovery:
                raise ValueError(f"recovery_map.{event} must name a declared recovery")
        self._check_features()

    def _check_features(self) -> None:
        names: list[str] = []
        for index, entry in enumerate(self.feature_pipeline):
            where = f"feature_pipeline[{index}]"
            if isinstance(entry, str):
                continue  # a word for what the monitor computes itself
            if not isinstance(entry, dict):
                raise ValueError(f"{where} must be a word or a mapping that asks the host for a feature")
            unknown = sorted(set(entry) - set(_FEATURE_KEYS))
            missing = [key for key in ("name", "module", "camera", "prompt") if key not in entry]
            if unknown or missing:
                raise ValueError(f"{where} has the entries {list(_FEATURE_KEYS[:4])} and optionally max_requests")
            name = entry["name"]
            if not isinstance(name, str) or _FEATURE_NAME.fullmatch(name) is None:
                raise ValueError(f"{where}.name must be a lower-case word (letters, digits, underscores)")
            if entry["module"] not in FEATURE_MODULES:
                raise ValueError(f"{where}.module must be one of the fixed modules {FEATURE_MODULES}")
            if not isinstance(entry["camera"], str) or not entry["camera"]:
                raise ValueError(f"{where}.camera must name a camera")
            prompt = entry["prompt"]
            if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > _PROMPT_CHARACTERS:
                raise ValueError(f"{where}.prompt must be a text of at most {_PROMPT_CHARACTERS} characters")
            if "max_requests" in entry and not _positive_int(entry["max_requests"]):
                raise ValueError(f"{where}.max_requests must be a positive integer when it is given")
            names.append(name)
        if len(set(names)) != len(names):
            raise ValueError("feature_pipeline: a feature name is declared more than once")
        asked = {f"{FEATURE_INPUT}{name}" for name in names}
        named = {item for item in self.required_inputs if item.startswith(FEATURE_INPUT)}
        if asked - named:
            raise ValueError(
                "feature_pipeline asks the host for features that no required input names: " + ", ".join(sorted(asked - named))
            )
        if named - asked:
            raise ValueError(
                "required_inputs name features that feature_pipeline does not ask for: " + ", ".join(sorted(named - asked))
            )

    def _check_sources(self) -> None:
        required = list(_CHOICE_FIELDS)
        for name in _THRESHOLD_FIELDS:
            required.extend(_numeric_paths(getattr(self, name), name))
        for entry in self.feature_requests():
            # What is asked of the host is a choice, and how often is a number: both have a source.
            required.append(f"feature_pipeline.{entry['name']}")
            if "max_requests" in entry:
                required.append(f"feature_pipeline.{entry['name']}.max_requests")
        missing = [path for path in required if path not in self.parameter_sources]
        if missing:
            raise ValueError(
                "parameter_sources must say where each choice and threshold came from; missing: "
                + ", ".join(missing)
            )
        for path, source in self.parameter_sources.items():
            if not isinstance(source, dict) or source.get("origin") not in SOURCE_ORIGINS:
                raise ValueError(f"parameter_sources.{path}: origin must be one of {SOURCE_ORIGINS}")
            if not isinstance(source.get("ref"), str) or not source["ref"]:
                raise ValueError(f"parameter_sources.{path}: ref must point at the evidence or the record")

    # ------------------------------------------------------------ plain forms
    def to_mapping(self) -> dict[str, Any]:
        """Plain, JSON-serialisable copy."""
        return {item.name: _jsonable(getattr(self, item.name)) for item in fields(self)}

    @classmethod
    def from_mapping(cls, mapping: Mapping[str, Any]) -> MonitorSpec:
        return cls(**mapping)

    def feature_requests(self) -> tuple[dict[str, Any], ...]:
        """The features this declaration asks the host to compute, in the order they are declared in."""
        return tuple(copy.deepcopy(entry) for entry in self.feature_pipeline if isinstance(entry, dict))

    def parameters(self) -> dict[str, Any]:
        """What the monitor may read from its own declaration (a copy)."""
        return {name: copy.deepcopy(getattr(self, name)) for name in _PARAMETER_FIELDS}

    def content_hash(self) -> str:
        """Hash of everything that defines the monitor's behaviour.

        ``validation_status`` is left out: it records what was established about
        this content and must not change the identity of the content.
        """
        content = self.to_mapping()
        del content["validation_status"]
        text = json.dumps(content, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
        return hashlib.sha256(text.encode("ascii")).hexdigest()


@dataclass(frozen=True)
class MonitorUpdate:
    """One judgement of a monitor, as the lifecycle and the records see it."""

    goal_status: str
    progress_status: str
    deviation_events: tuple[Any, ...]
    evidence_refs: tuple[Any, ...]
    validity: dict[str, Any]
    observation_time: float | None
    decision_time: float
    request: str
    recovery: str | None
    new_evidence: bool
    step_index: int

    def to_mapping(self) -> dict[str, Any]:
        mapping = {item.name: _jsonable(getattr(self, item.name)) for item in fields(self)}
        mapping["validity"] = {"valid": self.validity["valid"], "reasons": list(self.validity["reasons"])}
        if self.validity.get("error") is not None:
            mapping["validity"]["error"] = dict(self.validity["error"])
        return mapping


MonitorFunction = Callable[[dict, dict, dict, ShortTermState], Mapping[str, Any]]


class MonitorRunner:
    """Runs one monitor for one episode."""

    def __init__(
        self,
        spec: MonitorSpec,
        monitor: MonitorFunction,
        *,
        clock: Callable[[], float] = time.perf_counter,
    ) -> None:
        self.spec = spec
        self._monitor = monitor
        self._clock = clock
        self._state = ShortTermState(window_steps=spec.progress_window_steps)
        self._consumed: dict[str, float] = {}

    def due(self, step_index: int, force: bool = False) -> bool:
        """Whether this monitor judges the step: its schedule says so, or a judgement is forced."""
        return force or step_index % self.spec.check_schedule["every_n_steps"] == 0

    def update(
        self,
        *,
        inputs: Mapping[str, PublicInput],
        action_intent: Mapping[str, Any],
        receipt: Mapping[str, Any],
        decision_time: float,
        step_index: int,
        force: bool = False,
    ) -> MonitorUpdate | None:
        """Judge the current step, or return None when the schedule skips it.

        ``force=True`` asks for a judgement outside the schedule (the check
        after a declared hold). Every other rule stays in force.
        """
        if not self.due(step_index, force):
            return None
        names = self.spec.required_inputs
        usable = {name: inputs[name] for name in names if name in inputs and inputs[name].valid}
        times = [item.time_s for item in usable.values()]
        observation_time = min(times) if times else None

        def unknown(*reasons: str, error: Mapping[str, Any] | None = None) -> MonitorUpdate:
            return MonitorUpdate(
                goal_status="unknown",
                progress_status="unknown",
                deviation_events=(),
                evidence_refs=(),
                validity={"valid": False, "reasons": reasons, **({} if error is None else {"error": dict(error)})},
                observation_time=observation_time,
                decision_time=decision_time,
                request="continue",
                recovery=None,
                new_evidence=False,
                step_index=step_index,
            )

        missing = [f"missing_input:{name}" for name in names if name not in usable]
        if missing:
            return unknown(*missing)
        max_age = self.spec.validity_and_freshness["max_age_s"]
        stale = [f"stale_input:{name}" for name in names if decision_time - usable[name].time_s > max_age]
        if stale:
            return unknown(*stale)
        if any(name in self._consumed and usable[name].time_s <= self._consumed[name] for name in names):
            return unknown("repeated_timestamp")
        # These frames count as shown from here on, whatever the monitor does with them.
        for name in names:
            self._consumed[name] = usable[name].time_s

        public_observation = {
            "inputs": {name: copy.deepcopy(usable[name].value) for name in names},
            "times": {name: usable[name].time_s for name in names},
            "decision_time": decision_time,
            "step_index": step_index,
            "parameters": self.spec.parameters(),
        }
        started = self._clock()
        try:
            output = self._monitor(
                public_observation, copy.deepcopy(dict(action_intent)), copy.deepcopy(dict(receipt)), self._state
            )
        except Exception as error:  # noqa: BLE001 - a failing monitor must not fail the episode
            # What a monitor's own exception said, for whoever revises the monitor. An error of the
            # host (a worker lost or stopped) carries ``monitor_detail = None``: its text is not told.
            detail = error.monitor_detail if hasattr(error, "monitor_detail") else describe_error(error)
            return unknown(f"monitor_error:{type(error).__name__}", error=detail)
        deadline = self.spec.check_schedule.get("deadline_s")
        if deadline is not None and self._clock() - started > deadline:
            return unknown("deadline_overrun")

        if not isinstance(output, Mapping):
            return unknown("invalid_output:not_a_mapping")
        allowed = (("goal_status", GOAL_STATUSES), ("progress_status", PROGRESS_STATUSES), ("request", REQUESTS))
        outside = [f"invalid_output:{name}" for name, values in allowed if output.get(name) not in values]
        if outside:
            return unknown(*outside)
        request = output["request"]
        if request == "declare_done" and output["goal_status"] != "supported":
            return unknown("invalid_output:declare_done_without_supported")
        if request == "declare_done" and self.spec.check_schedule.get("confirm_hold_steps") is None:
            return unknown("invalid_output:declare_done_without_declared_hold")
        recovery = None
        if request == "recover":
            recovery = output.get("recovery")
            if not isinstance(recovery, str) or recovery not in self.spec.recovery_map:
                return unknown("invalid_output:recovery_not_in_recovery_map")
        try:
            deviation_events = _plain(tuple(output.get("deviation_events", ())), "deviation_events")
            evidence_refs = _plain(tuple(output.get("evidence_refs", ())), "evidence_refs")
        except (TypeError, ValueError):
            return unknown("invalid_output:events_or_refs")
        return MonitorUpdate(
            goal_status=output["goal_status"],
            progress_status=output["progress_status"],
            deviation_events=deviation_events,
            evidence_refs=evidence_refs,
            validity={"valid": True, "reasons": ()},
            observation_time=observation_time,
            decision_time=decision_time,
            request=request,
            recovery=recovery,
            new_evidence=True,
            step_index=step_index,
        )
