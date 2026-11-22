"""A registered fault of an interface during an episode: one thing the host does to an answer. Host-only.

The user's instruction of 2026-11-20, about 15:40 CST (PROJECT.md D61): "We need to establish whether the agent can
handle an unsuccessful or partially completed skill without losing track of the actual execution state", "Use a
small set that exercises the relevant failure branch, normal execution, and regressions on both existing tasks",
and "Keep the current collision model fixed for this learning comparison".

A change of the scene makes a skill end with a thing still in the hand only where the geometry of that start lets
the planner refuse the way back down. A fault of the interface does it on any start, and leaves the planner as it
is: nothing of its model, of its scene or of a request that is answered is touched. It is a situation the
interface's own documentation names ("no answer in time ... is not a refusal: nothing was found out, and the same
request may be answered when it is asked again"), made to happen at a registered point of an episode.

One kind exists.

``checking_planner_silent_while_carrying``. From the first request to the planner that checks collisions which
names a carried thing and is made while a skill is being executed (between the planner's notes ``step_start`` and
``step`` of that skill), every request that names a carried thing gets no answer: the client does not send it,
waits ``wait_s`` seconds, and returns what a request returns that got no answer in time (``unknown``, kind
``timeout``). A request that names nothing carried is sent and answered as ever. ``until`` says when the planner
answers again: ``end_of_skill``, once the skill that made that first request has ended and been judged (the
planner's note ``step`` with its index: the validations of the next search are answered), or ``end_of_episode``,
never in this episode. The condition is on what the robot is doing, not on a step: a request that carries a thing
is made when the hand holds one, whatever a program did before, so that two bundles meet the fault at the same
point of their own work. A request that names a carried thing while no skill executes (a validation that asks for
a later state) does not start it.

Nothing of a fault reaches a role, a program, a monitor or a public record: the request's row says what the row of
a request without an answer says, with the time the call took, and a program learns of the fault only through the
planner's answers. The host's summary keeps the request and the step at which it started, how many requests were
silenced and when it ended. Like a perturbation of the scene, a fault is configuration of a run and not part of
the bundle: the bundle hash does not change with it.
"""

from __future__ import annotations

import dataclasses
import json
import math
import time
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

KINDS = ("checking_planner_silent_while_carrying",)
UNTIL = ("end_of_skill", "end_of_episode")
MAX_WAIT_S = 30.0  # the longest the host waits in place of an answer: what the client waits for one
_FIELDS = ("kind", "until", "wait_s", "note")


@dataclasses.dataclass(frozen=True)
class InterfaceFaultSpec:
    """What is registered: the kind, when the planner answers again, how long the host waits, and what it is for."""

    kind: str
    until: str
    wait_s: float
    note: str

    def __post_init__(self) -> None:
        if self.kind not in KINDS:
            raise ValueError(f"the kind of a fault of an interface is one of: {', '.join(KINDS)}")
        if self.until not in UNTIL:
            raise ValueError(f"until is one of: {', '.join(UNTIL)}")
        wait = self.wait_s
        if type(wait) not in (int, float) or not math.isfinite(wait) or wait < 0 or wait > MAX_WAIT_S:
            raise ValueError(f"wait_s is a number of seconds from 0 to {MAX_WAIT_S:g}")
        if type(self.note) is not str or not self.note.strip():
            raise ValueError("a fault of an interface says what it is for")

    @classmethod
    def from_mapping(cls, mapping: Any) -> InterfaceFaultSpec:
        if not isinstance(mapping, Mapping) or set(mapping) != set(_FIELDS):
            raise ValueError(f"a fault of an interface is exactly: {', '.join(_FIELDS)}")
        return cls(kind=mapping["kind"], until=mapping["until"], wait_s=mapping["wait_s"], note=mapping["note"])

    def to_mapping(self) -> dict[str, Any]:
        return {name: getattr(self, name) for name in _FIELDS}


def load_spec(path: Path | str) -> InterfaceFaultSpec:
    """The fault a registered file describes; ``ValueError`` when it is not one."""
    try:
        mapping = json.loads(Path(path).read_text(encoding="utf-8"))
    except ValueError as error:
        raise ValueError(f"the fault of an interface is not JSON: {error}") from error
    return InterfaceFaultSpec.from_mapping(mapping)


class InterfaceFault:
    """One registered fault during one episode. The client asks it before a request; the host tells it the planner's notes."""

    def __init__(self, spec: InterfaceFaultSpec, *, sleep: Callable[[float], Any] = time.sleep) -> None:
        self.spec = spec
        self._sleep = sleep
        self.start_episode()

    def start_episode(self) -> None:
        """A reset came: no skill executes, nothing was asked and nothing was silenced."""
        self._executing: tuple[int, str] | None = None  # the index and the name of the skill that is being executed
        self._requests = 0
        self._silenced = 0
        self._started: dict[str, Any] | None = None
        self._ended: dict[str, Any] | None = None

    def note(self, row: Any) -> None:
        """A row of the planner's trace: which skill is being executed, and when it has ended and been judged."""
        if not isinstance(row, Mapping) or type(row.get("index")) is not int:
            return
        index = row["index"]
        if row.get("kind") == "step_start":
            self._executing = (index, str(row.get("skill")))
        elif row.get("kind") == "step":
            if self._executing is not None and self._executing[0] == index:
                self._executing = None
            if self.spec.until == "end_of_skill" and self._started is not None and self._ended is None and self._started["step"] == index:
                self._ended = {"step": index, "after_requests": self._requests}

    def silent(self, *, carried: bool) -> bool:
        """Whether this request gets no answer. Every request to the checking planner is counted, silenced or not."""
        self._requests += 1
        if not carried or self._ended is not None:
            return False
        if self._started is None:
            if self._executing is None:
                return False  # a thing carried in a state that is asked about, while no skill executes: not the start
            self._started = {"request": self._requests, "step": self._executing[0], "skill": self._executing[1]}
        self._silenced += 1
        return True

    def wait(self) -> None:
        """What the host does in place of sending a silenced request: let the registered time pass."""
        self._sleep(self.spec.wait_s)

    def told(self) -> dict[str, Any]:
        """For the host's summary: where it started, when it ended, how many requests were asked and silenced."""
        return {
            "started": None if self._started is None else dict(self._started),
            "ended": None if self._ended is None else dict(self._ended),
            "requests": self._requests,
            "silenced": self._silenced,
        }
