"""Following a joint path by what the arm is measured to do (framework 0.34.0). Host side; no simulator, no service.

The user's instruction of 2026-11-30 (PROJECT.md D86): "Extend the existing trajectory-tracking protection to ordinary
motion", "Start with the pacing code already present since 0.19.1. Audit the normal pose, joint and checked-trajectory
entry points, including what happens when a skill retries or falls back. Use measured joint progress to decide whether
to advance, wait within the remaining budget, or stop and return control. Preserve cancellation semantics and return
the measured stopping state and unfinished segment to the skill. Record geometric validation and execution tracking
separately. A well-tracked path can still intersect an obstacle."

What was there (the audit; framework register, entry "tracking"):

* A path the checking planner issued or validated was paced (:func:`paced`, 0.19.1) and then sent open loop: one
  point a control step whatever the arm did, and a wait at the last one. Nothing looked at the arm on the way.
* ``move_to_pose`` without a strategy plans upstream's straight line between two joint configurations in pieces of up
  to 0.05 rad and sends one piece a control step. ``move_to_joints`` (and ``go_home``, which calls it) asks for the
  goal itself at every step. The arm of this benchmark turns a joint by about 0.008 rad in a control step whatever it
  is asked, and a joint that is asked for more than 0.05 rad beyond where it is runs at that limit on its own: the
  joints then arrive one after another and the hand leaves the line it was planned on. In the public records of round
  30 the measured joints were at most 0.030 rad behind what a paced path asked and up to 1.49 rad behind what
  ``move_to_pose`` asked.
* A skill that tries again, or falls back from a refused plan to ``move_to_pose``, takes that second route.

What this module does. Every joint path that is sent -- a trajectory of either kind, the line of ``move_to_pose``, the
line of ``move_to_joints`` -- is first cut to the pace the arm can follow (:func:`paced`, the code of 0.19.1, moved
here unchanged) and then followed by measurement (:func:`follow`):

* after every control step the joints are measured, and the *lag* is how far the farthest joint is from the point
  that was asked;
* **advance**: while the lag is within :data:`ADVANCE_LAG_RAD` the next point is asked. That bound is below the
  0.05 rad at which a joint would run at its limit, and above what a free arm lags at this pace;
* **wait**: otherwise the same point is asked again, as long as the budget of control steps lasts. At the last point
  the arm is waited for until it is within the tolerance of arrival;
* **stop**: when the lag has not come down by :data:`STALL_PROGRESS_RAD` over :data:`STALL_STEPS` waiting steps (the
  arm is not getting nearer: something holds it), or when the budget is used up, nothing further is sent and control
  goes back to the caller with what was measured.

What it is not. Tracking says whether the arm was where it was asked to be. It says nothing about what is there: a
path that was followed to the hundredth of a radian can run through a thing. Whether a path is free is the planner's
answer (``plan_motion``, ``check_motion``), told in its own rows and in ``checked_path``; the two are recorded apart.
"""

from __future__ import annotations

import dataclasses
import math
from collections import deque
from collections.abc import Callable
from typing import Any

import numpy as np

# The pace of a path that is sent (framework 0.19.1; see the note at ``friday_agent.api.CHECKED_STEP_RAD``, which is
# this number): the most a joint is asked to turn in a control step.
PACE_RAD = 0.005
# The lag up to which the next point is asked. A free arm at this pace was measured at most 0.0301 rad behind (public
# records of round 30: 4,894 control steps on paced paths); a joint asked for more than 0.05 rad beyond where it is
# runs at its limit and falls away from the others.
ADVANCE_LAG_RAD = 0.04
# The tolerance of arrival at the last point of a trajectory: upstream's (``TRAJECTORY_JOINT_TOLERANCE_RAD``).
ARRIVAL_RAD = 0.01
# Upstream waits at the last waypoint of a trajectory for at most 119 further control steps. The same allowance, for
# waiting anywhere along the path.
WAIT_STEPS = 119
# The arm is taken to be held when, over so many waiting steps in a row, the lag came down by less than so much. A free
# arm closes a sixth of its lag in a step (0.14 to 0.20 in the records of round 14).
STALL_STEPS = 8
STALL_PROGRESS_RAD = 0.002
OUTCOMES = ("followed", "stalled", "budget", "interrupted", "episode_ended")


def paced(waypoints: Any, start: Any, limit: float = PACE_RAD) -> tuple[np.ndarray, list[int]]:
    """A planned path at a pace the arm can follow: the same straight pieces, in more steps.

    ``waypoints`` is the planner's path, one row a waypoint, and ``start`` the configuration it starts from. Each
    straight piece from one waypoint to the next (the first from ``start``) is cut into as many equal steps as it
    takes for no joint to turn more than ``limit`` in a step. Every waypoint of the plan stays a point of the
    result, in its order, and no point is added off the path. A piece of no length adds nothing; a plan that goes
    nowhere keeps its last waypoint. Returns the points and, for each, the index of the waypoint its piece ends in.
    """
    way = np.asarray(waypoints, dtype=np.float64)
    previous = np.asarray(start, dtype=np.float64)
    if way.ndim != 2 or len(way) == 0 or previous.shape != way.shape[1:] or not limit > 0.0:
        raise ValueError("a path is at least one waypoint of the joints of its start, and the limit of a step is positive")
    points: list[np.ndarray] = []
    source: list[int] = []
    for index, waypoint in enumerate(way):
        longest = float(np.max(np.abs(waypoint - previous)))
        if longest > 1e-12:
            pieces = max(1, int(math.ceil(longest / limit - 1e-9)))
            for k in range(1, pieces + 1):
                points.append(waypoint if k == pieces else previous + (waypoint - previous) * (k / pieces))
                source.append(index)
        previous = waypoint
    if not points:
        points, source = [way[-1]], [len(way) - 1]
    return np.stack(points), source


@dataclasses.dataclass(frozen=True)
class Followed:
    """How a path was followed: what was asked, what was measured, and why it ended.

    ``outcome``: ``followed`` (the arm arrived at the last point), ``stalled`` (the arm stopped getting nearer),
    ``budget`` (the control steps of the call were used up), ``interrupted`` (a control step was not sent: the
    lifecycle refused it, for a cancellation or the end of the episode, or it failed) or ``episode_ended`` (a step
    that was sent ended the episode). ``point`` is the index of the point that was being asked when it ended;
    ``result`` the result of the last step that was sent, ``refused`` that of the step that was not.
    """

    outcome: str
    points: int
    point: int
    steps: int
    waited: int
    max_lag_rad: float
    lag_rad: float | None
    measured: np.ndarray | None
    result: Any = None
    refused: Any = None

    @property
    def not_asked(self) -> int:
        """The points of the path that were never asked."""
        return self.points - 1 - self.point


def follow(
    points: Any,
    send: Callable[[int], Any],
    measure: Callable[[Any], Any],
    *,
    budget: int,
    arrival: float = ARRIVAL_RAD,
    advance_lag: float = ADVANCE_LAG_RAD,
    stall_steps: int = STALL_STEPS,
    stall_progress: float = STALL_PROGRESS_RAD,
) -> Followed:
    """Follow ``points`` (one row a point, already at the pace of the arm) by what the arm is measured to do.

    ``send(index)`` sends one control step that asks for point ``index`` and returns its result: something with
    ``ok``, ``observation``, ``terminated`` and ``truncated``. ``measure(result)`` gives the joints measured after
    that step. At most ``budget`` control steps are sent. Nothing else is done here: the caller builds the command,
    and whatever stands behind ``send`` (the gate of the episode, its monitors) decides whether a step is sent.
    """
    way = np.asarray(points, dtype=np.float64)
    if way.ndim != 2 or len(way) == 0:
        raise ValueError("a path that is followed is at least one point")
    last = len(way) - 1
    index = steps = waited = 0
    worst = 0.0
    lag: float | None = None
    measured: np.ndarray | None = None
    result: Any = None
    history: deque[float] = deque(maxlen=stall_steps + 1)

    def ended(outcome: str, refused: Any = None) -> Followed:
        return Followed(outcome=outcome, points=len(way), point=index, steps=steps, waited=waited, max_lag_rad=worst, lag_rad=lag, measured=measured, result=result, refused=refused)

    while True:
        if steps >= budget:
            return ended("budget")
        answer = send(index)
        if not answer.ok or answer.observation is None:
            return ended("interrupted", refused=answer)
        steps += 1
        result = answer
        measured = np.asarray(measure(answer), dtype=np.float64)
        lag = float(np.max(np.abs(measured - way[index])))
        worst = max(worst, lag)
        if answer.terminated or answer.truncated:
            return ended("episode_ended")
        if index == last:
            if lag <= arrival:
                return ended("followed")
        elif lag <= advance_lag:
            index += 1
            history.clear()
            continue
        waited += 1
        history.append(lag)
        if len(history) > stall_steps and history[0] - lag < stall_progress:
            return ended("stalled")


def told(followed: Followed, *, source: list[int] | None = None, waypoints: Any = None, pace: float = PACE_RAD) -> dict[str, Any]:
    """What a caller is told of a path that was followed: plain numbers, the measured stopping state, and what is left.

    ``source`` names, for every point, the waypoint of the path as it was given whose piece the point lies on, and
    ``waypoints`` are those waypoints: with them a path that was not followed to its end tells the piece it stopped
    on (``unfinished``: the waypoint that piece ends in, how many waypoints were left with it, and the last one).
    """
    out: dict[str, Any] = {
        "outcome": followed.outcome,
        "pace_rad": pace,
        "points": int(followed.points),
        "points_not_asked": int(followed.not_asked),
        "steps": int(followed.steps),
        "waited_steps": int(followed.waited),
        "max_lag_rad": round(float(followed.max_lag_rad), 5),
    }
    if followed.lag_rad is not None:
        out["lag_rad"] = round(float(followed.lag_rad), 5)
    if followed.measured is not None:
        out["stopped_at"] = {"joint_positions": [round(float(value), 6) for value in followed.measured]}
    if followed.outcome != "followed" and source is not None and waypoints is not None:
        way = np.asarray(waypoints, dtype=np.float64)
        piece = int(source[followed.point])
        out["unfinished"] = {
            "waypoint": piece,
            "waypoints_left": int(len(way) - piece),
            "next_joint_positions": [round(float(value), 6) for value in way[piece]],
            "last_joint_positions": [round(float(value), 6) for value in way[-1]],
        }
    return out


def brief(told_of: dict[str, Any]) -> dict[str, Any]:
    """The numbers of :func:`told` that go into a row of the public record: no configuration, no path."""
    return {name: told_of[name] for name in ("outcome", "pace_rad", "points", "points_not_asked", "steps", "waited_steps", "max_lag_rad", "lag_rad") if name in told_of}
