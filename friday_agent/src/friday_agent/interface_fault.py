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

Two kinds exist.

``checking_planner_silent_while_carrying`` (framework 0.20.0). From the first request to the planner that checks
collisions which names a carried thing and is made while a skill is being executed (between the planner's notes
``step_start`` and ``step`` of that skill), every request that names a carried thing gets no answer: the client
does not send it, waits ``wait_s`` seconds, and returns what a request returns that got no answer in time
(``unknown``, kind ``timeout``). A request that names nothing carried is sent and answered as ever. ``until`` says
when the planner answers again: ``end_of_skill``, once the skill that made that first request has ended and been
judged (the planner's note ``step`` with its index: the validations of the next search are answered), or
``end_of_episode``, never in this episode. The condition is on what the robot is doing, not on a step: a request
that carries a thing is made when the hand holds one, whatever a program did before, so that two bundles meet the
fault at the same point of their own work. A request that names a carried thing while no skill executes (a
validation that asks for a later state) does not start it.

``checking_planner_silent_once_carried_away`` (framework 0.22.0; the user's instruction of 2026-11-22 to Agent B,
round 16B: "trace what happens when a skill ends with the bottle still in the gripper", "If the handoff never
occurs, mark that capability as untested"). The first kind starts while the hand is still over the place the thing
was taken from, where a bundle can put the thing back the way it came, checked or not: in round 16A no skill ended
holding the thing. The second kind leaves the first carried path of a skill alone. The first request that names a
carried thing while a skill is being executed fixes where the hand was when that skill first carried the thing;
from the first such request that is made with the hand at least ``away_m`` metres away from there, measured
horizontally, every request that names a carried thing gets no answer, as with the first kind and with the same
``until``. A request that does not tell where the hand is (a plan that starts from another configuration than the
measured one) neither fixes that place nor starts the fault. The condition is again on what the robot is doing:
the thing has been carried away from where it was taken. A skill that ends before that leaves nothing started, and
the next skill has a place of its own.

What a fault silences (framework 0.24.0). Both kinds were registered when the planner had one request, the plan it
searches for. Since framework 0.23.0 it has a second, the check of a path the caller proposes, and a fault says
which it silences: ``silences`` is ``plans`` (the search alone; what a file without the entry means, so that every
file registered before is the fault it was) or ``plans_and_checks`` (the service gives no answer to either). With
the second, a check that names a carried thing is a request like a plan: it is counted with them, can fix the place
of the second kind, can start the fault and is silenced by it.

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

WHILE_CARRYING = "checking_planner_silent_while_carrying"
ONCE_CARRIED_AWAY = "checking_planner_silent_once_carried_away"
KINDS = (WHILE_CARRYING, ONCE_CARRIED_AWAY)
UNTIL = ("end_of_skill", "end_of_episode")
SILENCES = ("plans", "plans_and_checks")  # framework 0.24.0; a file without the entry silences plans
MAX_WAIT_S = 30.0  # the longest the host waits in place of an answer: what the client waits for one
MAX_AWAY_M = 1.0  # the largest distance that can be registered as carried away: beyond the reach that matters
_FIELDS = ("kind", "until", "wait_s", "note")
_FIELDS_OF = {WHILE_CARRYING: _FIELDS, ONCE_CARRIED_AWAY: ("kind", "until", "wait_s", "away_m", "note")}


@dataclasses.dataclass(frozen=True)
class InterfaceFaultSpec:
    """What is registered: the kind, when the planner answers again, how long the host waits, what it is for, and, for
    the second kind, how far from where a skill first carried the thing the hand has to be (``away_m``, horizontally)."""

    kind: str
    until: str
    wait_s: float
    note: str
    away_m: float | None = None
    silences: str = "plans"

    def __post_init__(self) -> None:
        if self.kind not in KINDS:
            raise ValueError(f"the kind of a fault of an interface is one of: {', '.join(KINDS)}")
        if self.silences not in SILENCES:
            raise ValueError(f"silences is one of: {', '.join(SILENCES)}")
        if self.until not in UNTIL:
            raise ValueError(f"until is one of: {', '.join(UNTIL)}")
        wait = self.wait_s
        if type(wait) not in (int, float) or not math.isfinite(wait) or wait < 0 or wait > MAX_WAIT_S:
            raise ValueError(f"wait_s is a number of seconds from 0 to {MAX_WAIT_S:g}")
        if type(self.note) is not str or not self.note.strip():
            raise ValueError("a fault of an interface says what it is for")
        away = self.away_m
        if self.kind == ONCE_CARRIED_AWAY:
            if type(away) not in (int, float) or not math.isfinite(away) or not 0 < away <= MAX_AWAY_M:
                raise ValueError(f"away_m is a number of metres above 0 and at most {MAX_AWAY_M:g}")
        elif away is not None:
            raise ValueError(f"a fault of the kind {self.kind} is exactly: {', '.join(_FIELDS)}")

    @classmethod
    def from_mapping(cls, mapping: Any) -> InterfaceFaultSpec:
        fields = _FIELDS_OF.get(mapping.get("kind"), _FIELDS) if isinstance(mapping, Mapping) else _FIELDS
        if not isinstance(mapping, Mapping) or set(mapping) - {"silences"} != set(fields):
            raise ValueError(f"a fault of an interface is exactly: {', '.join(fields)}, and `silences` when it silences more than plans")
        return cls(kind=mapping["kind"], until=mapping["until"], wait_s=mapping["wait_s"], note=mapping["note"], away_m=mapping.get("away_m"), silences=mapping.get("silences", "plans"))

    def to_mapping(self) -> dict[str, Any]:
        told = {name: getattr(self, name) for name in _FIELDS_OF[self.kind]}
        if self.silences != "plans":
            told["silences"] = self.silences  # a fault that silences plans alone is written as it always was
        return told


def load_spec(path: Path | str) -> InterfaceFaultSpec:
    """The fault a registered file describes; ``ValueError`` when it is not one."""
    try:
        mapping = json.loads(Path(path).read_text(encoding="utf-8"))
    except ValueError as error:
        raise ValueError(f"the fault of an interface is not JSON: {error}") from error
    return InterfaceFaultSpec.from_mapping(mapping)


def _point(value: Any) -> tuple[float, float, float] | None:
    """Where the hand is, as three finite numbers; ``None`` for anything else."""
    try:
        numbers = [float(item) for item in value]
    except (TypeError, ValueError):
        return None
    if len(numbers) != 3 or not all(math.isfinite(number) for number in numbers):
        return None
    return (numbers[0], numbers[1], numbers[2])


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
        self._checks = 0  # the checks of a proposed path that were asked (framework 0.23.0): counted apart
        self._silenced = 0
        self._started: dict[str, Any] | None = None
        self._ended: dict[str, Any] | None = None
        # The second kind: where the hand was at the first carried request of the skill that is being executed.
        self._first_carried: tuple[float, float, float] | None = None

    def note(self, row: Any) -> None:
        """A row of the planner's trace: which skill is being executed, and when it has ended and been judged."""
        if not isinstance(row, Mapping) or type(row.get("index")) is not int:
            return
        index = row["index"]
        if row.get("kind") == "step_start":
            self._executing = (index, str(row.get("skill")))
            if self._started is None:
                self._first_carried = None  # a skill has a place of its own
        elif row.get("kind") == "step":
            if self._executing is not None and self._executing[0] == index:
                self._executing = None
            if self.spec.until == "end_of_skill" and self._started is not None and self._ended is None and self._started["step"] == index:
                self._ended = {"step": index, "after_requests": self._requests}

    def silent(self, *, carried: bool, hand: Any = None, request: str = "plan") -> bool:
        """Whether this request gets no answer. Every request to the checking planner is counted, silenced or not.

        ``hand`` is where the hand is at the start of the plan that is asked for (three numbers, the base frame), or
        ``None`` when the request does not tell it; only the second kind reads it. ``request`` says what is asked
        (framework 0.23.0): ``plan`` for a request the planner searches a path for, ``check`` for the check of a path
        the caller proposes. A fault that silences plans alone leaves a check to be answered: it is counted apart and
        neither fixes a place nor starts the fault. A fault registered with ``silences`` ``plans_and_checks``
        (framework 0.24.0) takes a check for a request like a plan.
        """
        if request == "check":
            self._checks += 1
            if self.spec.silences != "plans_and_checks":
                return False
        self._requests += 1
        if not carried or self._ended is not None:
            return False
        if self._started is None:
            if self._executing is None:
                return False  # a thing carried in a state that is asked about, while no skill executes: not the start
            started = {"request": self._requests, "step": self._executing[0], "skill": self._executing[1]}
            if self.spec.kind == ONCE_CARRIED_AWAY:
                where = _point(hand)
                if where is None:
                    return False  # where the hand is is not told: not known to be away
                if self._first_carried is None:
                    self._first_carried = where  # the first carried request of this skill: answered
                    return False
                away = math.hypot(where[0] - self._first_carried[0], where[1] - self._first_carried[1])
                if away < float(self.spec.away_m):  # type: ignore[arg-type]
                    return False
                started["hand_away_m"] = round(away, 4)
            self._started = started
        self._silenced += 1
        return True

    def wait(self) -> None:
        """What the host does in place of sending a silenced request: let the registered time pass."""
        self._sleep(self.spec.wait_s)

    def told(self) -> dict[str, Any]:
        """For the host's summary: where it started, when it ended, how many requests were asked and silenced."""
        told = {
            "started": None if self._started is None else dict(self._started),
            "ended": None if self._ended is None else dict(self._ended),
            "requests": self._requests,
            "silenced": self._silenced,
        }
        if self._checks:
            told["checks"] = self._checks  # told only when a check was asked: a summary without one is what it was
        if self.spec.kind == ONCE_CARRIED_AWAY:
            told["first_carried_at"] = None if self._first_carried is None else [round(value, 4) for value in self._first_carried]
        return told
