"""Public API of one episode.

``FridayApi`` is ASPIRE v1's ``CapApi`` on a
:class:`~friday_agent.adapters.libero_gated.GatedLiberoAdapter`. The
perception, geometry, grasp, kinematics and planning tools are upstream's,
unchanged. The ten tools that send control steps are wrapped: each call made
by a program is one *action* of the episode lifecycle. The name of the tool is
the name of the action in the public record, and whatever the tool calls
underneath (``go_home`` calls ``move_to_joints``, which calls ``step``) belongs
to the same action.

The result of an action says what the lifecycle did during it:

* the episode ended, during the action or before it: ``truncated``, with the
  public reason of the end. Never ``terminated``, which upstream uses for the
  simulator's own success flag;
* a monitor's request cancelled the action: ``cancelled``, with the reason and
  the request -- also when the request came on the last step of the action,
  because the program has to learn, for instance, which recovery was granted.
  The request comes with the judgement behind it: the step the monitor
  judged, its two statuses and the deviation events it raised, bounded;
* neither: upstream's result, unchanged.

A single ``step`` keeps upstream's result and adds ``truncated`` and the public
reason of the end under ``diagnostics["episode_end"]`` once the episode is over.

The task context tells the step budget of the episode from the lifecycle. An
API object serves the episode it was built in and refuses after the next reset.

The notes appended to the documentation of the wrapped tools are a change of
the API documentation made by the framework (framework register: "tool
notes"), not something an agent learned.

Validated motion (framework 0.19.0). When an episode is built with a planner
that checks collisions (:mod:`friday_agent.motion`), ``plan_motion`` takes
three more arguments -- what the plan carries, what it takes to be absent,
whether the hand's orientation is held -- and its answer carries a verdict in
three words under ``diagnostics["motion"]``. A trajectory it issued is sent by
``execute_trajectory`` through the same gate as every motion, step by step,
and at most once: after a cancellation, a failure or its end it is spent, and
what was left of it cannot be sent. Every plan that was asked of that planner
and every trajectory that was sent is one row of the public record
(``motion_plan``, ``motion_execution``), so that a motion that was not
checked is told as such and none is sent unseen. An episode without that
planner runs as before, row for row.

Every action is a row (framework 0.21.2, a generic correction of the record). A trajectory that was sent had a
row; a servo of the joints, the gripper, ``go_home`` and a single ``step`` had none, so that control steps were
sent which no row named as a motion, and a trajectory sent inside another tool was told ``completed`` when the
action around it had been cancelled on its last step. Each call of one of the ten tools that send control steps
now ends with one row ``action_execution``: the tool, the control steps sent while it was open (its own, those
of whatever it called underneath, and the steps the arm was held for after a declaration made during it), how the action ended
(``completed``, ``cancelled``, ``episode_ended``, ``failed``, ``raised``), and whether what it sent was a path
the checking planner issued (``checked_path``). The rows that were written before are what they were.

A path a program proposes (framework 0.23.0). ``plan_motion`` searches for a path of its own; it cannot be told
to look at one the caller already has. ``check_motion`` takes such a path, from where the arm is and in straight
pieces between joint configurations, and asks the same planner whether every point of it is free, with what the
hand carries attached. Nothing moves. Its verdict has the three words of a plan, and a path it validated is a
trajectory like one the planner issued: sent by ``execute_trajectory``, once, behind the same gate. Each call is a
row ``motion_check``. It is the one public tool that is not upstream's.

The pace of a checked path (framework 0.19.1). Upstream sends one waypoint of
a planner's path per control step and waits at the last one; this arm turns a
joint far less in a step than the planner's waypoints are apart, so it
reached the end of a path without following it. A path that was checked is
issued in steps the arm can follow (:func:`paced`, ``CHECKED_STEP_RAD``):
the planner's waypoints with points added on the straight pieces between
them. What is digested, sent once and told in the rows is that paced path.

Every path is followed by measurement (framework 0.34.0, :mod:`friday_agent.tracking`). The pace of 0.19.1 held for
a path the checking planner issued, and such a path was then sent whatever the arm did. The line of ``move_to_pose``
without a strategy, the servo of ``move_to_joints`` and ``go_home``, and a trajectory of upstream's planner were sent
as upstream sends them: in pieces the arm cannot follow, so that its joints ran at their limits one by one and the
hand left the line. From this version every joint path that is sent, whichever tool sends it, is cut to that pace
when it is sent and followed by what the joints are measured to do: the next point is asked while the arm keeps up,
the same point is asked again while it lags, and when it stops getting nearer or the control steps of the call are
used up nothing further is sent and the result carries the measured stopping state and the piece that was left.
Whether a path was followed and whether it was checked against the scene are two things and are told apart: a row
``motion_tracking`` for every path that was sent, ``tracking`` in the row of its action, and beside it the
``checked_path`` of before.

A release that is checked (framework 0.35.0, :mod:`friday_agent.release`). A path that ends with the thing on what it
is put on was refused by every check there was, and what followed it -- the fingers opening, the hand going away --
was not checked at all. ``check_release`` takes the descent with the thing, names what the thing is put on, and
answers for the descent, the opening of the fingers from where they are measured to be, and the retreat of the empty
hand, from what the cameras show before the descent; nothing moves. ``execute_release`` opens the hand and sends the
retreat that was checked, at most once and only from where the check holds. They are the second and the third public
tool that are not upstream's; each call is a row (``release_check``, ``release_execution``).
"""

from __future__ import annotations

import dataclasses
import functools
import hashlib
import inspect
from collections.abc import Callable
from typing import Any

import numpy as np
from cap_harness.api import CapApi
from cap_harness.contracts import ExecutionResult, MotionStrategy, PlanResult, PointCloud, Pose, StepResult, TaskContext, Trajectory
from cap_harness.errors import ApiError, ErrorCode
from cap_harness.registry import SHARED_PUBLIC_TOOL_NAMES, ToolRegistry, ToolSpec

from friday_agent.adapters.libero_gated import (
    REQUEST_EVENT_DEPTH,
    REQUEST_EVENT_TEXT,
    REQUEST_EVENTS,
    GatedLiberoAdapter,
)
from friday_agent.isolation.loading import executor_names
from friday_agent.isolation.planner import FRIDAY_TOOLS
from friday_agent import release as release_check
from friday_agent.lifecycle import ActionScope, Refusal
from friday_agent.motion import things_of
from friday_agent.public_feedback import refused_execution_result
from friday_agent.tracking import ADVANCE_LAG_RAD, PACE_RAD, STALL_STEPS, WAIT_STEPS, brief, paced

# The tools of ``CapApi`` that send control steps. A contract test compares this list with
# the capabilities under which upstream registers its tools.
UPSTREAM_MOTION_TOOLS = (
    "step",
    "execute_trajectory",
    "set_gripper",
    "set_grippers",
    "move_to_joints",
    "move_to_pose",
    "move_synchronized",
    "open_gripper",
    "close_gripper",
    "go_home",
)
# Every public tool that sends control steps: upstream's ten and Friday's own (framework 0.35.0), the release that
# was checked. Each call of one of them is one action of the episode.
MOTION_TOOLS = (*UPSTREAM_MOTION_TOOLS, "execute_release")

# What a request of a monitor carries, in the words of the two notes below.
_REQUEST_NOTE = (
    "The mapping names the ``request`` and the ``monitor`` that made it, and carries what that\n"
    "monitor said it saw when it asked: ``judged_at_step`` (the control step it judged), its\n"
    f"``goal_status``, its ``progress_status`` and its ``deviation_events``: the first {REQUEST_EVENTS} at most,\n"
    f"and an event whose JSON text is longer than {REQUEST_EVENT_TEXT} characters, or that is nested more than\n"
    f"{REQUEST_EVENT_DEPTH} levels deep, as that text cut to {REQUEST_EVENT_TEXT} characters.\n"
    "Upstream keeps some entries out of everything a program is given, and so out of an event that\n"
    "is a mapping: an entry whose key starts with ``_`` or reads like the name of something only a\n"
    "simulator knows. The record keeps the event whole; the program is given it without such an\n"
    "entry, and the mapping then lists the keys that were left out under\n"
    "``entries_not_passed_to_a_program``, so that neither a program nor a reader of the record takes\n"
    "an entry that was left out for one the monitor did not give."
)
_ACTION_NOTE = (
    "Friday: one call is one action of the episode. The result is upstream's unless the\n"
    "episode lifecycle intervened. If the episode ended before or during the call, the result\n"
    "has ``ok=False`` and ``truncated=True``, ``error.details[\"reason\"]`` names the public\n"
    "reason (for instance ``step_budget``, ``declared_done``, ``stop_unknown``) and no further\n"
    "control step is sent in this episode. If a monitor cancelled the action, the result has\n"
    "``ok=False`` with the error code ``cancelled``, ``error.details[\"monitor_request\"]`` tells\n"
    "what was asked and what became of it, and a new action may follow.\n"
    f"{_REQUEST_NOTE}\n"
    "``terminated`` is never set: the end flag of the simulator is not available to a program."
)
_STEP_NOTE = (
    "Friday: a single step is an action of its own. ``truncated=True`` says that the episode\n"
    "is over: this step was the last one sent (``ok=True``) or it was not sent (``ok=False``),\n"
    "and ``diagnostics[\"episode_end\"]`` names the public reason. What a monitor asked for on\n"
    "this step is under ``diagnostics[\"monitor_request\"]``.\n"
    f"{_REQUEST_NOTE}\n"
    "``terminated`` is never set: the end flag of the simulator is not available to a program."
)
_CONTEXT_NOTE = (
    "Friday: ``metadata`` carries the step budget of the episode, read from the episode\n"
    "lifecycle: ``episode_max_steps``, ``episode_steps_used`` (the settle steps of the reset are\n"
    "charged) and ``episode_steps_remaining``."
)


# Upstream refuses a partial opening on an embodiment whose gripper command is a velocity (v1.0,
# ``CapApi._gripper_target_is_holdable``) and its documentation of the two tools does not say so. The
# note is the framework's correction of the API documentation (framework register: "gripper openings"),
# found in the first development cycle; it is not something an agent learned.
_GRIPPER_TOOLS = ("set_gripper", "set_grippers")
_GRIPPER_NOTE = (
    "Friday: on this robot the gripper holds two openings only: fully open (`1.0`) or fully closed (`0.0`).\n"
    "Any other position is refused: the result has ``ok=False`` with the error code `unsupported`,\n"
    "and no control step is sent. `open_gripper()` and `close_gripper()` command the two openings; how\n"
    "much room the fingers have during an approach is set by where the hand is, not by a partial opening."
)


# Upstream registers ``estimate_geometry`` without a text, and its data class calls the result "an
# oriented bounding box represented by a pose and positive XYZ extents". The extents are sizes along
# the box's own axes, in the order of decreasing variance; read as sizes along the frame's x, y and z
# they are wrong whenever the box is turned or the thing is taller than it is wide. The note is the
# framework's correction of the API documentation (framework register: "geometry of a candidate"),
# made with the correction of the monitor features in framework 0.6.0; not something an agent learned.
_GEOMETRY_TOOLS = ("estimate_geometry",)
_GEOMETRY_NOTE = (
    "Friday: the result is an oriented bounding box of the points, in the frame of the point cloud;\n"
    "lengths are metres. `pose.position` is the centre of the box (the middle of the box, not the mean of\n"
    "the points). `pose.quaternion_wxyz` is the orientation of the box: the columns of its rotation matrix\n"
    "are the box's three axes in the frame. `extents` are the three side lengths along the box's own axes,\n"
    "not sizes along the x, y and z of the frame. The axes are the principal axes of the points, ordered by\n"
    "decreasing spread of the points along them: `extents[0]` is the length in the direction in which the\n"
    "points are spread most, wherever that points (for a tall thing standing up it is the height). The\n"
    "sizes along the frame's x, y and z are the largest minus the smallest coordinate of\n"
    "`point_cloud.points` on each axis. Every point counts: a few points that are not on the thing\n"
    "(depth at the edge of a mask) lengthen the box and can turn it. It needs four points that span a volume."
)


# Upstream registers ``get_robot_state`` without a text (framework 0.20.0; the user's instruction of 2026-11-20, about
# 15:40 CST, PROJECT.md D61: "Give it the task requirements and accurate interface documentation"). The note says
# what the fields are as this adapter fills them: the opening of the gripper is the measured position of a finger
# divided by its largest opening, clipped to 0 and 1 -- a measurement, not the last command. It is the framework's
# documentation of an interface that was there before; it names no thing of a scene and no value to compare with.
_STATE_TOOLS = ("get_robot_state",)
_STATE_NOTE = (
    "Friday: the state of the arm as it is measured at the last control step that was executed. The call sends no\n"
    "control step and can be made in every phase. Per arm (the arm of this robot is `\"primary\"`):\n\n"
    "- `joint_positions[arm]`, `joint_velocities[arm]`: the seven joints, in radians and radians per second;\n"
    "  `joint_names[arm]` names them.\n"
    "- `end_effector_poses[arm]`: the `Pose` of the end effector in `base_frame`.\n"
    "- `gripper_positions[arm]`: how far the gripper is open, measured: the position of a finger as a share of its\n"
    "  largest opening, from `0.0` (the fingers are together) to `1.0` (fully open). It is a reading of where the\n"
    "  fingers are, not the opening that was last commanded: fingers that were commanded closed and stopped on\n"
    "  something read the opening at which they stopped, and fingers that close on nothing go on until they meet\n"
    "  (a reading near `0.0`). The reading changes only while control steps are sent.\n"
    "- `base_frame`: the frame of the poses. `timestamp_s` may be `None`."
)


# The planner that checks collisions (framework 0.19.0). The note is the framework's documentation of what it added
# to upstream's tool and of what a validation is and is not; it is not something an agent learned.
CHECKED_STRATEGY = MotionStrategy(pose_planner="curobo-integrated")
_PLAN_NOTE = (
    "Plan a motion of the arm to `goal` (a `Pose` of the end effector in the base frame, or a vector of joint\n"
    "positions) from where the arm is, or from `start_joints`. Nothing moves: the answer is a `PlanResult`, and its\n"
    "`trajectory` is sent with `execute_trajectory`.\n\n"
    "Friday: without `strategy` the plan is upstream's: inverse kinematics and a straight line between the joint\n"
    "positions of the start and of the goal. Nothing is checked against the scene along it\n"
    "(`trajectory.collision_aware` is `False`).\n\n"
    "A planner that checks collisions is asked with `strategy=MotionStrategy(pose_planner=\"curobo-integrated\")`\n"
    "(or `MotionStrategy(ik_solver=\"pyroki\", trajectory_planner=\"curobo\")`), and whenever one of the three\n"
    "arguments below is given. Its scene is what the cameras show at this moment: every valid depth point of the\n"
    "cameras whose pose is known in the base frame, with the points of the arm itself left out.\n\n"
    "- `carried`: the things the hand holds during the motion, a list of at most 4: cylinders\n"
    "  `{\"shape\": \"cylinder\", \"bottom\": [x, y, z], \"top\": [x, y, z], \"radius\": r}` and spheres\n"
    "  `{\"shape\": \"sphere\", \"center\": [x, y, z], \"radius\": r}`, in metres in the base frame, where they are at\n"
    "  the start of the plan (at `start_joints` when it is given). They move with the hand, are checked against the\n"
    "  scene along the whole path, and are not taken for an obstacle themselves. The robot model has room for 4\n"
    "  spheres: a cylinder is covered by the spheres that are left, which reach a little beyond it.\n"
    "- `absent`: things the frame shows that will not be there when the plan starts (for instance the thing that will\n"
    "  have been picked up), in the same form. The points inside them are left out of the scene of this plan; the\n"
    "  surface a cylinder stands on stays.\n"
    "- `hold_orientation=True`: the hand keeps the orientation of the goal along the path. A path on which the hand is\n"
    "  at some point more than 5 degrees away from both the orientation it started with and the goal's is refused.\n\n"
    "`diagnostics[\"motion\"]` of the answer carries the verdict, also when `ok` is `False`:\n\n"
    "- `status` `validated`: a path was found; `trajectory` is that path, at the control period and at a pace the arm\n"
    "  can follow: the planner's waypoints with points added on the straight pieces between them, so that no joint is\n"
    "  asked to turn more than `step_limit_rad` (0.005 rad) in a control step. With it: `waypoints` (the control steps\n"
    "  it is sent in), `planned_waypoints` (what the planner returned), `duration_s` (how long the path lasts when it\n"
    "  is sent: its control steps times the control period; it is not the time the planner took to answer),\n"
    "  `carried_spheres` (the spheres that were checked, base frame), `absent_points_removed`,\n"
    "  `max_orientation_deviation_deg` (how far the hand's orientation is, at its worst point of the path, from the\n"
    "  nearer of the start's and the goal's).\n"
    "- `status` `refused`: the planner answered that it has no path, with `kind` (for instance `start_scene_collision`,\n"
    "  `goal_scene_collision`, `goal_self_collision`, `plan_failed`, `no_result`, `orientation_not_held`,\n"
    "  `goal_ik` when inverse kinematics found no configuration for the goal).\n"
    "- `status` `unknown`: there is no answer about the motion, with `kind` (`timeout`, `unavailable`,\n"
    "  `service_error`, `invalid_request`, `invalid_plan`, `empty_scene`, `not_configured`). This is not a refusal:\n"
    "  nothing was found out, and the same request may be answered when it is asked again.\n\n"
    "What a validation is not. It is a check against what the cameras show now: a surface no camera sees is not in\n"
    "the scene, and nothing is checked there. A carried thing is as large and as placed as the call says; the check\n"
    "says nothing about how firmly it is held. Whether the arm follows the path is seen when it is sent. A plan from\n"
    "`start_joints` is a statement about a state that is not the present one and cannot be sent from the present\n"
    "one. A trajectory that this planner issued is sent at most once (see `execute_trajectory`). A request counts as\n"
    "a solver call."
)
# The check of a path a program proposes (framework 0.23.0; the user's instruction of 2026-11-22, PROJECT.md D64: "let a
# skill submit a path from the measured arm pose, with the carried object attached, and receive a result without
# executing the motion. Distinguish a validated path, a rejected path, and an unanswered request."). The note is the
# framework's documentation of the tool; it names no thing of a scene, no value to compare with and no use to make of it.
MAX_CHECK_TARGETS = 8
_CHECK_NOTE = (
    "Check a path you propose, without moving: is every point of it free? `plan_motion` searches for a path of its own;\n"
    "this tool searches nothing. It asks the planner that checks collisions about the path it is given.\n\n"
    "`path` says where the arm goes from where it is now: one target, or a list of at most 8 targets that are passed\n"
    "in order. A target is a `Pose` of the end effector in the base frame or the 7 joint positions (a list of 7 numbers,\n"
    "as `get_robot_state().joint_positions[arm]` and `solve_ik` give them); a list of 7 numbers is one target. The path\n"
    "is made of straight pieces in joint space: from the measured joint positions to the first target, from there to the\n"
    "next, and so on. A `Pose` is turned into joint positions by inverse kinematics from the joint positions the piece\n"
    "starts at, as `plan_motion` without `strategy` does. A straight piece in joint space is not a straight line of the\n"
    "hand; for a short piece the two are close, and the answer says how close.\n\n"
    "- `carried`, `absent`: as for `plan_motion`. The things the hand holds are given where they are now, are attached\n"
    "  to the hand and are checked with the arm along the whole path.\n\n"
    "What is checked is every point at which the arm is asked to be when the path is sent: one point for each control\n"
    "step, no joint more than `step_limit_rad` (0.005 rad) from where it was at the point before, and the joint positions\n"
    "the path starts from. At each of them the arm, with what it carries, is checked against the scene the cameras show\n"
    "at this moment (with the points of the arm itself left out), against itself and against its joint limits: the same\n"
    "check the planner makes of the start and of the goal of a plan. Nothing is sent to the arm.\n\n"
    "The answer is a `PlanResult`, and `diagnostics[\"motion\"]` carries the verdict, also when `ok` is `False`:\n\n"
    "- `status` `validated`: every point is free. `trajectory` is the path, at the control period; it is sent with\n"
    "  `execute_trajectory` like a path `plan_motion` issued, at most once, and from where the arm was when it was\n"
    "  checked. With it: `targets`, `waypoints` (the control steps it is sent in), `duration_s` (how long it lasts when\n"
    "  it is sent), `step_limit_rad`, `carried_spheres`, `absent_points_removed`, `hand_travel_m` (the length of the\n"
    "  hand's way), `max_line_deviation_m` (how far the hand is, at its worst point, from the straight line between the\n"
    "  ends of the piece it is on) and `max_orientation_deviation_deg` (how far the hand's orientation is, at its worst\n"
    "  point, from the nearer of the orientations at the start and at the end of the path). Nothing holds the\n"
    "  orientation along a path you propose: it is told, and it is yours to read.\n"
    "- `status` `refused`: the path is not free, with `kind`: `path_scene_collision`, `path_self_collision`,\n"
    "  `path_cspace` or `path_joint_limit` (a point at or beyond a joint limit), `path_infeasible` (the planner names no\n"
    "  cause); `start_scene_collision` and the like when the joint positions the path starts from are themselves not\n"
    "  free; `goal_ik` when inverse kinematics found no joint positions for a `Pose`, with `at_target`, its index.\n"
    "  For a point of the path: `first_infeasible_point` (the index of the first point that is not free, counted in\n"
    "  control steps from 0), `at_fraction` (how far along the path it is, from 0 to 1), `waypoints` and\n"
    "  `infeasible_points` (how many of them are not free).\n"
    "- `status` `unknown`: there is no answer about the path, with `kind` (`timeout`, `unavailable`, `service_error`,\n"
    "  `invalid_request`, `invalid_plan`, `empty_scene`, `not_configured`). This is not a refusal: nothing was found\n"
    "  out. A path of more than 2000 control steps, more than 8 targets, or a target that is neither a `Pose` nor 7\n"
    "  finite numbers is an `invalid_request`.\n\n"
    "What a check is not. Points are checked, not the motion between two of them; they are as close together as the\n"
    "arm is asked to move in a control step. It is a check against what the cameras show now: a surface no camera sees\n"
    "is not in the scene, and nothing is checked there. A carried thing is as large and as placed as the call says; the\n"
    "check says nothing about how firmly it is held, and nothing about what happens to a thing once it is let go.\n"
    "Whether the arm follows the path is seen when it is sent. A call counts as a solver call."
)
# The check of a release and its execution (framework 0.35.0; the user's instruction of 2026-11-30, PROJECT.md D86: "Give
# a skill a way to check a candidate placement through the held-object descent, the change in finger opening, and the
# empty-hand withdrawal. The check should distinguish intended contact between the object and its support from unintended
# contact between the hand and surrounding geometry. Use the observations and geometry available to the Actor. Return
# `unknown` when those inputs are insufficient. A checked result should apply to the actual finger motion and withdrawal
# the robot will execute."). The notes are the framework's documentation of the two tools; they name no thing of a scene,
# no place and no use to make of an answer.
RELEASE_PLANNER = "joint_line+release_check"
RELEASE_TOLERANCE_RAD = 0.02  # upstream's tolerance for the start of a trajectory: how far the arm may be from where a release was checked
RELEASE_OPENING_SLACK = 0.1  # and how much further closed the hand may be than it was when the check was asked
_RELEASE_CHECK_NOTE = (
    "Check, without moving, whether what the hand holds can be put down and let go of: the way down with it, the\n"
    "opening of the fingers, and the way out of the empty hand. Ask it before the descent, from where the cameras see\n"
    "the place: the answer is made from the frame of this moment.\n\n"
    "- `descent`: where the arm goes from where it is now, holding the thing: one target or a list of at most 8, as for\n"
    "  `check_motion` (a `Pose` of the end effector in the base frame, or the 7 joint positions; straight pieces in joint\n"
    "  space). Its end is where the hand is meant to let go.\n"
    "- `withdrawal`: where the open, empty hand goes after it let go, in the same form, from wherever the descent ended.\n"
    "- `carried`: what the hand holds, where it is now, as for `plan_motion`: at most 4 cylinders and spheres. Here the\n"
    "  shapes themselves are used, not spheres that cover them.\n"
    "- `support`: what the thing is put on, as regions in the same form (at most 4): every point the cameras show inside\n"
    "  one of them counts as the support. The thing may meet the support; nothing else may be met, and the hand may meet\n"
    "  nothing, the support included. Without `support` the thing may meet nothing either.\n\n"
    "What is checked, against every point the cameras show at this moment (the arm's own points and those of the thing\n"
    "left out where they are now):\n\n"
    "1. The descent: at every control step of it (no joint more than 0.005 rad from the step before), the arm, the hand\n"
    "   and the fingers at the opening they are measured to have; and the thing, fixed to the hand, against everything\n"
    "   that is not its support. The first step at which the thing meets its support is told (`support_contact_at_point`);\n"
    "   from there to the end of the descent is the `release_window`: the hand may be stopped anywhere in it.\n"
    "2. The opening: at up to 5 configurations of that window, the fingers from their measured opening to fully open.\n"
    "3. The retreat: from the first, the middle and the last of those configurations, the open empty hand and the arm\n"
    "   along the withdrawal.\n\n"
    "The arm is the robot description the planner uses: its spheres for the links of the arm, and for the hand and the\n"
    f"two fingers the collision shapes of that description. A point nearer than {release_check.CLEARANCE_M} m counts as touched.\n\n"
    "The answer is a `PlanResult`, and `diagnostics[\"release\"]` carries the verdict, also when `ok` is `False`:\n\n"
    "- `status` `validated`: nothing is touched but the support by the thing. `trajectory` is the descent, sent with\n"
    "  `execute_trajectory` like a path `check_motion` validated (at most once, from where the arm is now); the opening\n"
    "  and the retreat are sent with `execute_release(result)`. With it: `descent_points`, `withdrawal_points`,\n"
    "  `support_contact_at_point` and `support_contact_at_fraction` (`None`: the thing does not meet its support before the\n"
    "  end of the descent), `release_window` (first and last control step of the descent), `opening_from`, `opening_to`,\n"
    f"  `clearance_m` (how near the scene came, in metres, told up to {release_check.TOLD_M}: `descent` for the arm and the hand,\n"
    "  `carried` for the thing against what is not its support, `opening` for the fingers, `withdrawal`), `unseen_share`.\n"
    "- `status` `refused`: something would be touched, with `phase` (`descent`, `opening`, `withdrawal`) and `kind`:\n"
    "  `hand_scene_collision` (the arm, the hand or a finger), `carried_scene_collision` (the thing against what is not its\n"
    "  support), `finger_scene_collision` (a finger while the hand opens), `path_joint_limit`; `goal_ik` with `at_target`\n"
    "  when inverse kinematics found no joint positions for a `Pose`. With it, as far as they apply: `part` (`arm`, `hand`,\n"
    "  `left_finger`, `right_finger`), `gap_m` (how near, negative inside), `scene_point` (the point of the scene that is\n"
    "  too near, base frame), `on_support` (whether that point lies in the support), `first_infeasible_point` and\n"
    "  `at_fraction` (along the descent or the withdrawal), `at_descent_point` and `at_opening` (the opening of the gripper\n"
    "  at which the finger comes too near, from 0 to 1).\n"
    "- `status` `unknown`: there is no answer, with `kind`: `unobserved` (more than a fifth of the space the hand and the\n"
    "  fingers take in the release window was not seen: hidden from every camera, or so near the arm or the thing as they\n"
    "  are now that a surface there was taken for theirs; `unseen_share` says how much), `empty_scene`, `invalid_request`,\n"
    "  `not_given` (inverse kinematics gave no answer). This is not a refusal: nothing was found out.\n\n"
    "What a check is not. It is made from what the cameras show now: a surface no camera sees is not in the scene.\n"
    "Outside the release window, space no camera saw is taken as free. The thing is as large and as placed as the call\n"
    "says, and is taken to move with the hand until the hand opens: how it hangs, turns or settles is not modelled. The\n"
    "arm is not checked against itself. Nothing is said about how firmly the thing is held, whether it stays where it is\n"
    "let go, or what the hand does to it on the retreat: once let go it is in no scene. A call counts as a solver call."
)
_RELEASE_NOTE = (
    "Open the hand and take it away as `check_release` checked it. `release` is the result of a `check_release` whose\n"
    "status was `validated`. One call is one action: the gripper is opened fully, then the withdrawal of that check is\n"
    "sent from where the arm is, as every joint path is sent (see below).\n\n"
    "It is sent at most once, and only where the check holds: the measured joint positions have to be within\n"
    f"{RELEASE_TOLERANCE_RAD} rad of a configuration of the check's release window, and the hand not more closed than it was\n"
    "when the check was asked. Otherwise the result has `ok=False` with the error code `stale_plan`, the details say how\n"
    "far the arm is from the window, and no control step is sent: the release stays unused and a new check may be asked.\n"
    "A result that is not a validated release of this episode, or one that was used, is refused with `invalid_request`.\n\n"
    "`diagnostics[\"release\"]` tells what was done: `window_point` (the control step of the descent whose configuration\n"
    "was nearest), `joint_error_rad`, `opening_steps`, and `withdrawal` (the tracking of the retreat). The row of the\n"
    "action has `checked_release` true. `open_gripper()` and a motion of your own remain what they were: sent as asked,\n"
    "and told as not checked."
)
_TRACK_NOTE = (
    "Friday: how a joint path is sent. Whatever sends one -- this tool, or a tool it calls -- the path is cut into\n"
    f"control steps in which no joint is asked to turn more than {PACE_RAD} rad, which the arm can follow, and is then\n"
    "followed by what the joints are measured to do. After every control step the lag is measured: how far the farthest\n"
    f"joint is from the point that was asked. While the lag is within {ADVANCE_LAG_RAD} rad the next point is asked. Beyond it\n"
    "the same point is asked again and the arm is waited for; at the last point it is waited for until it is within\n"
    f"the tolerance. Nothing further is sent when the lag has not come down over {STALL_STEPS} waiting steps in a row (the arm\n"
    "is not getting nearer: something holds it), or when the control steps of the call are used up.\n\n"
    "A path that was followed to its end: `diagnostics[\"tracking\"]` has `outcome` `followed`, with `points` (the control\n"
    "steps the path was cut into), `steps` (the control steps that were sent), `waited_steps`, `max_lag_rad`, `lag_rad`\n"
    "(at the end) and `stopped_at[\"joint_positions\"]` (measured).\n"
    "A path that was not: the result has `ok=False` with the error code `timeout`; `error.details[\"reason\"]` is\n"
    "`tracking_stalled` or `tracking_budget`, and `error.details[\"tracking\"]` (also `diagnostics[\"tracking\"]`) carries the\n"
    "same entries with `points_not_asked` and `unfinished`: `waypoint` (the index, in the path as it was given, of the\n"
    "waypoint the arm was on its way to), `waypoints_left`, `next_joint_positions` (that waypoint) and\n"
    "`last_joint_positions` (the end of the path). `final_observation.robot_state` is the arm as it was measured when\n"
    "the sending stopped. Nothing is sent after that: what to do from there is the caller's decision. When a monitor\n"
    "cancels the action or the episode ends, the result is the one described above for those cases, and\n"
    "`diagnostics[\"tracking\"]` has `outcome` `interrupted` or `episode_ended`.\n\n"
    "What tracking is not. It says whether the arm was where it was asked to be. It does not say what is there: a path\n"
    "that was followed closely can still run into a thing. Only a path the planner that checks collisions issued or\n"
    "validated was checked against the scene (`plan_motion` with that planner, `check_motion`); the row of an action\n"
    "tells the two apart, as `checked_path` and `tracking`.\n"
    "A path takes more control steps than its waypoints: its points, and the steps the arm was waited for."
)
_POSE_TRACK_NOTE = (
    "Friday: without `strategy` the path is the straight line between the joint positions of the start and of the goal\n"
    "(inverse kinematics for the goal); nothing is checked against the scene along it. `max_steps` bounds the waypoints\n"
    "of that line as it is planned (pieces of up to 0.05 rad), as upstream has it, not the control steps it is sent in:\n"
    f"those are the points of the paced path and at most {WAIT_STEPS} steps of waiting."
)
_JOINTS_TRACK_NOTE = (
    "Friday: the path is the straight line from the measured joint positions to `target`. `max_steps` is the most\n"
    "control steps the call sends: a target the paced path does not reach within them ends the call with the error code\n"
    "`timeout` and `reason` `joint_convergence_timeout`, and the tracking entries say how far it got; a new call goes on\n"
    "from where the arm is."
)
_HOME_TRACK_NOTE = (
    "Friday: the home configuration is approached with `move_to_joints`, up to 4 calls of 120 control steps, each on the\n"
    "straight line from where the arm is then."
)
_SEND_NOTE = (
    "Friday: a trajectory that `plan_motion` issued from the planner that checks collisions, or that `check_motion`\n"
    "validated, is sent at most once.\n"
    "When a monitor cancels it, when it fails or when the episode ends, what was left of it is discarded: a second\n"
    "call with the same trajectory is refused with the error code `invalid_request` and sends no control step.\n"
    "A new plan is asked from where the arm is then."
)


# The pace of a path that was checked (framework 0.19.1). Upstream sends one waypoint of a planner's path per control
# step and then waits at the last one until the arm has arrived: that reaches the end of a path and does not follow
# it. The arm of this benchmark turns a joint by about 0.008 rad in a control step whatever it is asked (the largest
# change of a measured joint angle between two control steps in free motion, in the public records of rounds 11 to
# 14), and for a target that is nearer than 0.05 rad by a share of what is left that differs from joint to joint
# (0.14 to 0.20 in the records of round 14's first runs). A planner's waypoints are up to 0.03 rad apart. A checked
# path is therefore sent in steps of at most this much: a joint that is asked 0.005 rad a step runs at most 0.036 rad
# behind, short of the 0.05 rad at which it would run at its limit and fall away from the others, so that the arm is on
# the path that was checked, a little behind where it is asked to be.
CHECKED_STEP_RAD = PACE_RAD
# A path a program proposes and the planner only checked (framework 0.23.0): what its trajectory names as its planner,
# and the most control steps it may take (the service's bound on the points of one check).
CHECKED_PLANNER = "joint_line+curobo_v2_check"
MAX_CHECK_POINTS = 2000
# ``paced`` is the code of framework 0.19.1; from 0.34.0 it lives in :mod:`friday_agent.tracking`, which every path
# that is sent goes through, and is imported here under the name it had.


def _documented(upstream: Callable[..., Any], note: str) -> str:
    own = inspect.getdoc(upstream)
    return f"{own}\n\n{note}" if own else note


class FridayApi(CapApi):
    """``CapApi`` of one episode, with every motion tool behind the lifecycle gate."""

    def __init__(self, adapter: GatedLiberoAdapter, **options: Any) -> None:
        if not isinstance(adapter, GatedLiberoAdapter):
            raise TypeError(
                "FridayApi is built on a GatedLiberoAdapter, which keeps the native environment behind the gate"
            )
        if "recorder" in options:
            raise TypeError(
                "FridayApi takes no recorder: the public record is written by the gated adapter "
                "and the step budget is read from the episode lifecycle"
            )
        # Raises when no episode is open: the lifecycle and the home configuration that
        # upstream remembers here are those of one episode.
        self._lifecycle = adapter.lifecycle
        if options.get("home_joint_positions") is None and (
            self._lifecycle.charged_steps != self._lifecycle.limits.settle_steps
        ):
            raise RuntimeError(
                "FridayApi built after the first control step of the episode needs home_joint_positions: "
                "upstream would take the present configuration of the arm for its home"
            )
        self._gated = adapter
        self._depth = 0
        # The planner that checks collisions, when the episode has one (framework 0.19.0), and the trajectories it
        # issued in this episode by the digest of their waypoints: issued, or sent.
        self._motion = options.pop("motion_provider", None)
        self._issued: dict[str, str] = {}
        # The digests of the paths a program proposed and `check_motion` validated (framework 0.23.0): told in the rows
        # of the actions that send them, so that a path the planner chose and one it only checked are told apart.
        self._proposed: set[str] = set()
        # Whether the trajectory that `execute_trajectory` is sending as an action of its own is a path the checking
        # planner issued (framework 0.21.2): read by the row of that action, None outside such a call.
        self._sending_checked: bool | None = None
        self._sending_proposed = False
        self._sending_released = False
        # The releases `check_release` validated in this episode (framework 0.35.0), by the digest of the descent it
        # issued: the configurations of the release window, the waypoints of the retreat, the opening the hand had,
        # and whether the release was used. And the model of the arm they are checked with, built when first asked.
        self._releases: dict[str, dict[str, Any]] = {}
        self._released: set[str] = set()
        self._panda: release_check.Panda | None = None
        super().__init__(adapter, **options)

    def _own_episode(self) -> None:
        try:
            current = self._gated.lifecycle
        except RuntimeError:  # no episode is open
            current = None
        if current is not self._lifecycle:
            raise RuntimeError(
                "this API belongs to an earlier episode of the adapter; build a new one after the reset"
            )

    def _as_action(self, name: str, upstream: Callable[..., Any], args: tuple, kwargs: dict) -> Any:
        if self._depth:
            # Called by another tool of this API: part of the action that is already open.
            return upstream(self, *args, **kwargs)
        self._own_episode()
        lifecycle = self._lifecycle
        if name != "step":
            refusal = lifecycle.refusal()
            if refusal is not None and refusal.kind == "terminated":
                # Upstream is not consulted: some tools plan, or report a target that is
                # already reached as a success, before they send anything.
                refused = refused_execution_result(refusal, details={"action": name, "action_completed": False})
                self._told_action(name, refused, steps=0, completed=False)
                return refused
        sent_before = lifecycle.sent_steps
        asked_before = len(self._gated.monitor_requests)
        tracked_before = len(self._gated.tracked)
        self._depth += 1
        try:
            with lifecycle.action(name) as scope:
                result = upstream(self, *args, **kwargs)
        except BaseException as raised:
            # What the action sent before it raised is told like every action; the exception is the caller's as before.
            self._depth -= 1
            self._told_action(name, None, steps=lifecycle.sent_steps - sent_before, completed=False, raised=type(raised).__name__, tracked=self._gated.tracked[tracked_before:])
            raise
        self._depth -= 1
        if name == "step":
            settled: Any = self._settled_step(result)
        else:
            settled = self._settled(name, scope, result, sent_before=sent_before, asked_before=asked_before)
        self._told_action(name, settled, steps=lifecycle.sent_steps - sent_before, completed=bool(result.ok), tracked=self._gated.tracked[tracked_before:])
        return settled

    def _told_action(self, name: str, result: Any, *, steps: int, completed: bool, raised: str | None = None, tracked: Any = ()) -> None:
        """Write the row of one action (framework 0.21.2): the tool, the control steps it sent and how it ended.

        ``completed`` is what upstream said of the action before the lifecycle's correction (the tool reached its
        end); ``checked_path`` is true only for a trajectory the checking planner issued that is sent as an action of
        its own. A servo of the joints, a straight line between two configurations, the gripper and a single step
        are not checked against the scene, and their rows say so.

        ``tracked`` (framework 0.34.0) are the joint paths that were followed while the action was open, as the
        adapter told them. The row then says how the last of them ended (``tracking``), how many there were when
        there were several, and the control steps the arm was waited for. It is told beside ``checked_path`` and is
        another thing: whether the arm was on the path, not whether the path was free.
        """
        if raised is not None:
            outcome = "raised"
        elif result.ok:
            outcome = "completed"
        elif getattr(getattr(result, "error", None), "code", None) is ErrorCode.CANCELLED:
            outcome = "cancelled"
        elif result.truncated:
            outcome = "episode_ended"
        else:
            outcome = "failed"
        row: dict[str, Any] = {
            "action": name,
            "call_index": self._gated.call_index,
            "steps": int(steps),
            "outcome": outcome,
            "checked_path": name == "execute_trajectory" and self._sending_checked is True,
        }
        if row["checked_path"] and self._sending_proposed:
            # A path a program proposed; without the entry the planner chose the path. A descent `check_release` issued
            # is told as that (framework 0.35.0).
            row["checked_by"] = "check_release" if self._sending_released else "check_motion"
        if name == "execute_release":
            row["checked_release"] = steps > 0  # sent only where the check holds; a call that sent nothing released nothing
        if outcome in ("cancelled", "episode_ended"):
            row["action_completed"] = completed
        if outcome == "failed":
            code = getattr(getattr(result, "error", None), "code", None)
            row["error_code"] = None if code is None else code.value
        if raised is not None:
            row["exception_type"] = raised
        if tracked:
            row["tracking"] = tracked[-1]["outcome"]
            row["tracking_waited_steps"] = int(sum(item["waited_steps"] for item in tracked))
            if len(tracked) > 1:
                row["tracked_paths"] = len(tracked)
        self._gated.record_event("action_execution", row)

    def _settled_step(self, result: StepResult) -> StepResult:
        """Upstream's result of one step, with the end of the episode told by its public reason."""
        if result.terminated:
            raise RuntimeError(
                "step returned the end flag of the simulator, which stays behind the gate: not passed on"
            )
        # Read, not forced: the step that uses the last of the budget is an ordinary step.
        ended = self._lifecycle.termination_reason
        if ended is None:
            return result
        return dataclasses.replace(
            result, truncated=True, diagnostics={**result.diagnostics, "episode_end": ended.value}
        )

    def _settled(
        self, name: str, scope: ActionScope, result: ExecutionResult, *, sent_before: int, asked_before: int
    ) -> ExecutionResult:
        """Upstream's result of one action, corrected for what the lifecycle did during it."""
        if result.terminated:
            raise RuntimeError(
                f"{name} returned the end flag of the simulator, which stays behind the gate: not passed on"
            )
        lifecycle = self._lifecycle
        # The latch is read, not forced: an action that used the last step of the budget
        # without being refused a step ran to its end.
        ended = lifecycle.termination_reason
        if ended is not None:
            refusal = Refusal("terminated", ended.value)
            own_code = ErrorCode.TRUNCATED
        elif scope.cancelled:
            refusal = Refusal("cancelled", scope.cancel_reason or "cancelled")
            own_code = ErrorCode.CANCELLED
        else:
            return result
        details: dict[str, object] = {"action": name, "action_completed": result.ok}
        if result.error is not None and result.error.code is not own_code:
            # What the action itself ran into, for instance a timeout or a failed native step.
            details["action_error"] = {
                "code": result.error.code.value,
                "message": result.error.message,
                "details": dict(result.error.details),
            }
        asked = self._gated.monitor_requests[asked_before:]
        if asked:
            details["monitor_request"] = dict(asked[-1])
        observation = result.final_observation
        if lifecycle.sent_steps > sent_before:
            # Newer than what upstream's loop saw when the adapter held the arm after it.
            observation = self._gated.latest_observation
        return refused_execution_result(
            refusal,
            steps_executed=result.steps_executed,
            final_observation=observation,
            final_errors=result.final_errors,
            diagnostics=result.diagnostics,
            details=details,
        ).public_view()


    # ------------------------------------------------------------------ validated motion (framework 0.19.0)
    def plan_motion(
        self,
        goal: Pose | np.ndarray,
        start_joints: np.ndarray | None = None,
        *,
        arm: str = "primary",
        strategy: MotionStrategy | None = None,
        target_point_cloud: PointCloud | None = None,
        carried: list | None = None,
        absent: list | None = None,
        hold_orientation: bool = False,
    ) -> PlanResult:
        named = carried is not None or absent is not None or hold_orientation is not False
        checked = isinstance(strategy, MotionStrategy) and (strategy.pose_planner != "composed" or strategy.trajectory_planner != "interpolation")
        if not named and not checked:
            return CapApi.plan_motion(self, goal, start_joints, arm=arm, strategy=strategy, target_point_cloud=target_point_cloud)
        self._own_episode()
        asked = {
            "carried": len(carried) if isinstance(carried, list | tuple) else 0,
            "absent": len(absent) if isinstance(absent, list | tuple) else 0,
            "hold_orientation": hold_orientation is True,
            "goal": "pose" if isinstance(goal, Pose) else "joints",
            "start": "measured" if start_joints is None else "given",
        }
        if strategy is None:
            strategy = CHECKED_STRATEGY
        elif not checked:
            return self._told_plan(
                asked,
                self._no_plan(ErrorCode.INVALID_REQUEST, "`carried`, `absent` and `hold_orientation` are for a planner that checks collisions: leave `strategy` out or pass one that names it", "invalid_request"),
            )
        if named and self._motion is None:
            return self._told_plan(asked, self._no_plan(ErrorCode.UNSUPPORTED, "this episode has no planner that checks collisions", "not_configured"))
        try:
            if self._motion is not None:
                # A plan that starts elsewhere is told where the arm was when the scene was seen: its points are left
                # out there, as upstream leaves them out where a plan starts.
                seen = None if start_joints is None else {name: joints.tolist() for name, joints in self.get_robot_state().joint_positions.items()}
                with self._motion.extended(carried=carried, absent=absent, hold_orientation=hold_orientation, observed_joints=seen):
                    result = CapApi.plan_motion(self, goal, start_joints, arm=arm, strategy=strategy, target_point_cloud=target_point_cloud)
            else:
                result = CapApi.plan_motion(self, goal, start_joints, arm=arm, strategy=strategy, target_point_cloud=target_point_cloud)
        except ValueError as error:  # a thing that is not of the form: told before anything is asked
            return self._told_plan(asked, self._no_plan(ErrorCode.INVALID_REQUEST, str(error), "invalid_request"))
        return self._told_plan(asked, self._paced(self._with_verdict(result), start_joints))

    # ------------------------------------------------------------------ a path a program proposes (framework 0.23.0)
    def check_motion(self, path: Any, *, arm: str = "primary", carried: list | None = None, absent: list | None = None) -> PlanResult:
        self._own_episode()
        targets = _targets_of(path)
        asked: dict[str, Any] = {
            "targets": len(targets),
            "carried": len(carried) if isinstance(carried, list | tuple) else 0,
            "absent": len(absent) if isinstance(absent, list | tuple) else 0,
            "start": "measured",
        }
        if self._motion is None:
            return self._told_check(asked, self._no_plan(ErrorCode.UNSUPPORTED, "this episode has no planner that checks collisions", "not_configured"))
        refused = functools.partial(self._no_plan, ErrorCode.INVALID_REQUEST, kind="invalid_request")
        if not 1 <= len(targets) <= MAX_CHECK_TARGETS:
            return self._told_check(asked, refused(f"a path that is checked has from 1 to {MAX_CHECK_TARGETS} targets"))
        try:
            arm = self._resolve_arm(arm)
        except Exception as error:  # noqa: BLE001 - an arm this robot does not have
            return self._told_check(asked, refused(str(error)))
        state = self.get_robot_state()
        if arm not in state.joint_positions:
            return self._told_check(asked, refused(f"robot state has no arm {arm!r}"))
        start = np.asarray(state.joint_positions[arm], dtype=np.float64)
        way: list[np.ndarray] = []
        previous = start
        for index, target in enumerate(targets):
            if isinstance(target, Pose):
                solved = self.solve_ik(target, previous, arm=arm)
                if not solved.ok or solved.joint_positions is None:
                    code = solved.error.code if solved.error is not None else None
                    if code is ErrorCode.IK_FAILED:
                        told = {"status": "refused", "kind": "goal_ik", "at_target": index}  # no configuration for this pose
                        error = ApiError(code=ErrorCode.IK_FAILED, message=f"inverse kinematics found no joint positions for target {index}", details={"motion": told})
                    else:
                        kinds = {ErrorCode.UNSUPPORTED: "not_configured", ErrorCode.INVALID_REQUEST: "invalid_request", ErrorCode.NOT_FOUND: "invalid_request", ErrorCode.PROVIDER_UNAVAILABLE: "unavailable"}
                        told = {"status": "unknown", "kind": kinds.get(code, "not_given"), "at_target": index}
                        error = ApiError(code=code or ErrorCode.PLANNING_FAILED, message=f"inverse kinematics gave no answer for target {index}", details={"motion": told})
                    return self._told_check(asked, PlanResult(ok=False, error=error, diagnostics={"motion": told}))
                joints = np.asarray(solved.joint_positions, dtype=np.float64)
            else:
                try:
                    joints = np.asarray(target, dtype=np.float64)
                except (TypeError, ValueError):
                    joints = np.zeros(0)
            if joints.shape != start.shape or not bool(np.all(np.isfinite(joints))):
                return self._told_check(asked, refused(f"target {index} of a path is a Pose or the {len(start)} joint positions of the arm"))
            way.append(joints)
            previous = joints
        points, source = paced(np.stack(way), start)
        if len(points) > MAX_CHECK_POINTS:
            return self._told_check(asked, refused(f"a path that is checked is sent in at most {MAX_CHECK_POINTS} control steps; this one takes {len(points)}"))
        ends = [k for k in range(len(points)) if k == len(points) - 1 or source[k + 1] != source[k]]
        checker = self._trajectory_planning_providers.get("curobo") if isinstance(getattr(self, "_trajectory_planning_providers", None), dict) else None
        checker = checker if checker is not None else self._motion  # the recorded client, so that the call is a row like every call of a service
        try:
            with self._motion.extended(carried=carried, absent=absent):
                told = dict(checker.check_path(state, points, arm=arm, scene=self._planning_scene(target_point_cloud=None), context=self._planning_context(state), pieces=ends))
        except ValueError as error:  # a thing that is not of the form: told before anything is asked
            return self._told_check(asked, refused(str(error)))
        except Exception as error:  # noqa: BLE001 - like upstream's plan: a failure of the provider is an answer that is none
            return self._told_check(asked, self._no_plan(ErrorCode.PLANNING_FAILED, f"the check failed: {type(error).__name__}", "not_given"))
        told.update(waypoints=int(len(points)), step_limit_rad=CHECKED_STEP_RAD)
        told.pop("points", None)
        if told.get("status") == "validated":
            trajectory = Trajectory(
                joint_positions=points,
                dt_s=float(self._motion.control_period_s),
                joint_names=state.joint_names[arm],
                planner=CHECKED_PLANNER,
                collision_aware=True,
                expected_start=state,
                arm=arm,
                gripper_positions=np.full(len(points), self._commanded_gripper_position(state, arm), dtype=np.float64),
                embodiment=state.embodiment,
            )
            told["duration_s"] = round(float(len(points) * trajectory.dt_s), 3)
            return self._told_check(asked, PlanResult(ok=True, trajectory=trajectory, diagnostics={"motion": told}))
        if type(told.get("first_infeasible_point")) is int:
            told["at_fraction"] = round((told["first_infeasible_point"] + 1) / len(points), 4)
        code = ErrorCode.PLANNING_FAILED if told.get("status") == "refused" else ErrorCode.PROVIDER_UNAVAILABLE
        words = "the path is not free" if told.get("status") == "refused" else "there is no answer about the path"
        return self._told_check(asked, PlanResult(ok=False, error=ApiError(code=code, message=f"{words} ({told.get('kind')})", details={"motion": told}), diagnostics={"motion": told}))

    def _told_check(self, asked: dict[str, Any], result: PlanResult) -> PlanResult:
        """Write the row of one check of a proposed path, and remember the trajectory it validated."""
        verdict = result.diagnostics["motion"]
        row: dict[str, Any] = {**asked, "status": verdict["status"], "kind": verdict.get("kind"), "ok": result.ok}
        for name in ("waypoints", "step_limit_rad", "duration_s", "hand_travel_m", "max_line_deviation_m", "max_orientation_deviation_deg", "absent_points_removed", "first_infeasible_point", "infeasible_points", "at_fraction", "at_target"):
            if name in verdict:
                row[name] = verdict[name]
        trajectory = result.trajectory
        if result.ok and isinstance(trajectory, Trajectory):
            digest = _waypoints_sha256(trajectory)
            row.update(trajectory_sha256=digest, planner=trajectory.planner, collision_aware=trajectory.collision_aware)
            self._issued[digest] = "issued"
            self._proposed.add(digest)
        self._gated.record_event("motion_check", row)
        return result

    # ------------------------------------------------------------------ a release that is checked (framework 0.35.0)
    def _joints_of(self, targets: list[Any], start: np.ndarray, arm: str) -> tuple[list[np.ndarray] | None, dict[str, Any] | None, ApiError | None]:
        """The joint positions of the targets of a path, in order from ``start``: a ``Pose`` by inverse kinematics from
        the joint positions its piece starts at, as ``check_motion`` resolves it. Or what there is to tell instead."""
        way: list[np.ndarray] = []
        previous = start
        for index, target in enumerate(targets):
            if isinstance(target, Pose):
                solved = self.solve_ik(target, previous, arm=arm)
                if not solved.ok or solved.joint_positions is None:
                    code = solved.error.code if solved.error is not None else None
                    if code is ErrorCode.IK_FAILED:
                        return None, {"status": "refused", "kind": "goal_ik", "at_target": index}, ApiError(code=ErrorCode.IK_FAILED, message=f"inverse kinematics found no joint positions for target {index}")
                    kinds = {ErrorCode.UNSUPPORTED: "not_configured", ErrorCode.INVALID_REQUEST: "invalid_request", ErrorCode.NOT_FOUND: "invalid_request", ErrorCode.PROVIDER_UNAVAILABLE: "unavailable"}
                    return None, {"status": "unknown", "kind": kinds.get(code, "not_given"), "at_target": index}, ApiError(code=code or ErrorCode.PLANNING_FAILED, message=f"inverse kinematics gave no answer for target {index}")
                joints = np.asarray(solved.joint_positions, dtype=np.float64)
            else:
                try:
                    joints = np.asarray(target, dtype=np.float64)
                except (TypeError, ValueError):
                    joints = np.zeros(0)
            if joints.shape != start.shape or not bool(np.all(np.isfinite(joints))):
                told = {"status": "unknown", "kind": "invalid_request", "at_target": index}
                return None, told, ApiError(code=ErrorCode.INVALID_REQUEST, message=f"target {index} of a path is a Pose or the {len(start)} joint positions of the arm")
            way.append(joints)
            previous = joints
        return way, None, None

    def check_release(self, descent: Any, withdrawal: Any, *, carried: list | None = None, support: list | None = None, arm: str = "primary") -> PlanResult:
        self._own_episode()
        down, away = _targets_of(descent), _targets_of(withdrawal)
        asked: dict[str, Any] = {
            "descent_targets": len(down),
            "withdrawal_targets": len(away),
            "carried": len(carried) if isinstance(carried, list | tuple) else 0,
            "support": len(support) if isinstance(support, list | tuple) else 0,
            "start": "measured",
        }

        def no_answer(code: ErrorCode, message: str, told: dict[str, Any] | None = None) -> PlanResult:
            told = told if told is not None else {"status": "unknown", "kind": "invalid_request"}
            error = ApiError(code=code, message=message, details={"release": told})
            return self._told_release(asked, PlanResult(ok=False, error=error, diagnostics={"release": told}), None)

        if not 1 <= len(down) <= MAX_CHECK_TARGETS or not 1 <= len(away) <= MAX_CHECK_TARGETS:
            return no_answer(ErrorCode.INVALID_REQUEST, f"the descent and the withdrawal of a release have from 1 to {MAX_CHECK_TARGETS} targets each")
        try:
            held = things_of(carried, "carried")
            under = things_of(support, "support")
            arm = self._resolve_arm(arm)
        except Exception as error:  # noqa: BLE001 - a thing that is not of the form, an arm this robot does not have
            return no_answer(ErrorCode.INVALID_REQUEST, str(error))
        if not held:
            return no_answer(ErrorCode.INVALID_REQUEST, "a release lets go of something: `carried` says what the hand holds")
        observation = self.get_observation()
        state = observation.robot_state
        if arm not in state.joint_positions:
            return no_answer(ErrorCode.INVALID_REQUEST, f"robot state has no arm {arm!r}")
        start = np.asarray(state.joint_positions[arm], dtype=np.float64)
        way_down, told, error = self._joints_of(down, start, arm)
        way_out: list[np.ndarray] | None = None
        if way_down is not None:
            way_out, told, error = self._joints_of(away, way_down[-1], arm)
            if told is not None:
                told["of"] = "withdrawal"
        elif told is not None:
            told["of"] = "descent"
        if way_down is None or way_out is None:
            assert told is not None and error is not None
            return no_answer(error.code, error.message, told)
        if self._panda is None:
            self._panda = release_check.Panda()
        try:
            verdict = release_check.check(
                start=start, descent=np.stack(way_down), withdrawal=np.stack(way_out), opening=float(state.gripper_positions[arm]),
                carried=held, support=under, eyes=release_check.eyes_of(observation, state.base_frame), panda=self._panda,
            )
        except Exception as raised:  # noqa: BLE001 - like a provider that failed: an answer that is none
            return no_answer(ErrorCode.PLANNING_FAILED, f"the check failed: {type(raised).__name__}", {"status": "unknown", "kind": "not_given"})
        plan = verdict.pop("_plan", None)
        if verdict["status"] != "validated" or plan is None:
            words = "the release is not free" if verdict["status"] == "refused" else "there is no answer about the release"
            code = ErrorCode.PLANNING_FAILED if verdict["status"] == "refused" else ErrorCode.PROVIDER_UNAVAILABLE if verdict.get("kind") != "invalid_request" else ErrorCode.INVALID_REQUEST
            return no_answer(code, f"{words} ({verdict.get('kind')})", verdict)
        trajectory = Trajectory(
            joint_positions=plan["descent"],
            dt_s=float(self._gated.control_period_s),
            joint_names=state.joint_names[arm],
            planner=RELEASE_PLANNER,
            collision_aware=True,
            expected_start=state,
            arm=arm,
            gripper_positions=np.full(len(plan["descent"]), self._commanded_gripper_position(state, arm), dtype=np.float64),
            embodiment=state.embodiment,
        )
        verdict["duration_s"] = round(float(len(plan["descent"]) * trajectory.dt_s), 3)
        return self._told_release(asked, PlanResult(ok=True, trajectory=trajectory, diagnostics={"release": verdict}), plan)

    def _told_release(self, asked: dict[str, Any], result: PlanResult, plan: dict[str, Any] | None) -> PlanResult:
        """Write the row of one check of a release, and remember what it validated."""
        verdict = result.diagnostics["release"]
        row: dict[str, Any] = {**asked, "ok": result.ok, **{name: value for name, value in verdict.items() if name != "message"}}
        trajectory = result.trajectory
        if result.ok and isinstance(trajectory, Trajectory) and plan is not None:
            digest = _waypoints_sha256(trajectory)
            first, last = plan["window"]
            row.update(trajectory_sha256=digest, planner=trajectory.planner, collision_aware=trajectory.collision_aware)
            self._issued[digest] = "issued"
            self._proposed.add(digest)
            self._releases[digest] = {"window": np.asarray(plan["descent"][first : last + 1], dtype=np.float64), "first": int(first), "withdrawal": np.asarray(plan["withdrawal"], dtype=np.float64), "opening": float(plan["opening"])}
        self._gated.record_event("release_check", row)
        return result

    def register_tools(self, registry: ToolRegistry) -> ToolRegistry:
        """Upstream's public tools, and those that are Friday's: the check of a proposed path (framework 0.23.0), the
        check of a release and the release that was checked (framework 0.35.0).

        The registry has to allow their names (:func:`tool_registry`): upstream's registry makes public only the names
        of upstream's shared tools.
        """
        registry = super().register_tools(registry)
        registry.register(self.check_motion, name="check_motion", layer="shared_atomic", capability="planning", public=True)
        registry.register(self.check_release, name="check_release", layer="shared_atomic", capability="planning", public=True)
        registry.register(self.execute_release, name="execute_release", layer="shared_atomic", capability="execution", public=True)
        return registry

    @staticmethod
    def _paced(result: PlanResult, start_joints: np.ndarray | None = None) -> PlanResult:
        """A path the checking planner validated, at the pace the arm can follow (:func:`paced`); anything else as it is.

        The path is paced from where the plan starts: ``start_joints`` when the plan was asked from a configuration
        that is not the present one, the measured configuration otherwise. Upstream binds a trajectory to the
        measured state in both cases (``expected_start``), so that state is the start only of a plan from where the
        arm is.
        """
        trajectory = result.trajectory
        if not (result.ok and isinstance(trajectory, Trajectory) and trajectory.collision_aware):
            return result
        planned = np.asarray(trajectory.joint_positions, dtype=np.float64)
        expected = trajectory.expected_start
        if start_joints is not None:
            start = np.asarray(start_joints, dtype=np.float64)
        elif expected is not None:
            start = np.asarray(expected.joint_positions[trajectory.arm], dtype=np.float64)
        else:
            start = planned[0]
        if start.shape != planned.shape[1:]:
            start = planned[0]
        points, source = paced(planned, start)
        gripper = None if trajectory.gripper_positions is None else np.asarray(trajectory.gripper_positions, dtype=np.float64)[source]
        told = {
            **result.diagnostics["motion"],
            "planned_waypoints": int(len(planned)),
            "waypoints": int(len(points)),
            "step_limit_rad": CHECKED_STEP_RAD,
            "duration_s": round(float(len(points) * trajectory.dt_s), 3),
        }
        sent = dataclasses.replace(trajectory, joint_positions=points, gripper_positions=gripper)
        return dataclasses.replace(result, trajectory=sent, diagnostics={**result.diagnostics, "motion": told})

    @staticmethod
    def _no_plan(code: ErrorCode, message: str, kind: str) -> PlanResult:
        told = {"status": "unknown", "kind": kind}
        return PlanResult(ok=False, error=ApiError(code=code, message=message, details={"motion": told}), diagnostics={"motion": told})

    @staticmethod
    def _with_verdict(result: PlanResult) -> PlanResult:
        """``result`` with a verdict also where upstream answered before the planner was asked."""
        if isinstance(result.diagnostics.get("motion"), dict):
            return result
        if result.ok:
            told: dict[str, Any] = {"status": "validated"}
        else:
            code = result.error.code if result.error is not None else None
            if code is ErrorCode.IK_FAILED:
                told = {"status": "refused", "kind": "goal_ik"}  # inverse kinematics found no configuration for the goal
            else:
                kinds = {ErrorCode.UNSUPPORTED: "not_configured", ErrorCode.INVALID_REQUEST: "invalid_request", ErrorCode.NOT_FOUND: "invalid_request"}
                told = {"status": "unknown", "kind": kinds.get(code, "not_given")}
        error = result.error
        if error is not None:
            error = ApiError(code=error.code, message=error.message, recoverable=error.recoverable, details={**dict(error.details), "motion": told})
        return dataclasses.replace(result, error=error, diagnostics={**result.diagnostics, "motion": told})

    def _told_plan(self, asked: dict[str, Any], result: PlanResult) -> PlanResult:
        """Write the row of one request to the planner that checks collisions, and remember the trajectory it issued."""
        verdict = result.diagnostics["motion"]
        row: dict[str, Any] = {**asked, "status": verdict["status"], "kind": verdict.get("kind"), "ok": result.ok}
        for name in ("waypoints", "planned_waypoints", "step_limit_rad", "duration_s", "max_orientation_deviation_deg", "absent_points_removed", "robot_points_removed_as_seen", "start_state_feasible", "goal_state_feasible"):
            if name in verdict:
                row[name] = verdict[name]
        trajectory = result.trajectory
        if result.ok and isinstance(trajectory, Trajectory):
            digest = _waypoints_sha256(trajectory)
            row.update(trajectory_sha256=digest, planner=trajectory.planner, collision_aware=trajectory.collision_aware, waypoints=int(len(trajectory.joint_positions)))
            if trajectory.collision_aware:
                self._issued[digest] = "issued"
        self._gated.record_event("motion_plan", row)
        return result


def _targets_of(path: Any) -> list[Any]:
    """The targets of a proposed path, in order. One target is a ``Pose`` or the joint positions of the arm (a vector,
    or a plain list of numbers: a program has no arrays of its own); several are a list of such, or the rows of a table."""
    if isinstance(path, np.ndarray):
        return [row for row in path] if path.ndim == 2 else [path]
    if isinstance(path, list | tuple):
        if path and all(type(value) in (int, float) or isinstance(value, np.floating | np.integer) for value in path):
            return [path]  # one configuration, written as a list of numbers
        return list(path)
    return [path]


def _waypoints_sha256(trajectory: Any) -> str | None:
    """The digest of the waypoints of a single-arm trajectory; ``None`` for anything else."""
    if not isinstance(trajectory, Trajectory):
        return None
    return hashlib.sha256(np.ascontiguousarray(trajectory.joint_positions, dtype=np.float64).tobytes()).hexdigest()


def _send_tool(*notes: str) -> Callable[..., Any]:
    """``execute_trajectory`` behind the gate, with the rule of a trajectory the checking planner issued: sent at most once.

    ``notes`` are added to the documentation after the note on sending (:func:`_motion_tool`).
    """
    gated = _motion_tool("execute_trajectory")

    @functools.wraps(gated)
    def execute_trajectory(self: FridayApi, trajectory: Any, stop_on_termination: bool = True) -> ExecutionResult:
        digest = _waypoints_sha256(trajectory)
        if self._motion is None and digest not in self._issued:
            # An episode without the planner: as before, row for row. The descent of a release that was checked is
            # issued without it (framework 0.35.0) and is sent under the same rule as every checked path.
            return gated(self, trajectory, stop_on_termination)
        state = self._issued.get(digest) if digest is not None else None
        row: dict[str, Any] = {
            "trajectory_sha256": digest,
            "issued": state is not None,
            "planner": getattr(trajectory, "planner", None),
            "collision_aware": getattr(trajectory, "collision_aware", None) is True,
            "waypoints": int(len(trajectory.joint_positions)) if digest is not None else None,
            "within": None if not self._depth else "another tool",
        }
        if digest in self._proposed:
            # A path a program proposed (framework 0.23.0); without the entry the planner chose it.
            row["checked_by"] = "check_release" if digest in self._releases else "check_motion"
        if state == "sent":
            self._gated.record_event("motion_execution", {**row, "outcome": "refused_already_sent", "steps": 0, "waypoints_not_sent": row["waypoints"]})
            refused = ExecutionResult(
                ok=False,
                steps_executed=0,
                error=ApiError(
                    code=ErrorCode.INVALID_REQUEST,
                    message="a trajectory that plan_motion issued or check_motion validated is sent at most once: what was left of it is discarded; ask for a new one from where the arm is now",
                    details={"trajectory": "already_sent"},
                ),
            )
            if not self._depth:
                self._told_action("execute_trajectory", refused, steps=0, completed=False)  # asked as an action, nothing sent
            return refused
        if state == "issued":
            self._issued[digest] = "sent"
        before = self._lifecycle.sent_steps
        tracked_before = len(self._gated.tracked)
        top = not self._depth
        if top:
            self._sending_checked = state == "issued" and row["collision_aware"]
            self._sending_proposed = digest in self._proposed
            self._sending_released = digest in self._releases
        try:
            result = gated(self, trajectory, stop_on_termination)
        finally:
            if top:
                self._sending_checked = None
                self._sending_proposed = False
                self._sending_released = False
        steps = self._lifecycle.sent_steps - before
        code = result.error.code if result.error is not None else None
        outcome = "completed" if result.ok else "cancelled" if code is ErrorCode.CANCELLED else "episode_ended" if result.truncated else "failed"
        told = {**row, "outcome": outcome, "steps": steps, "waypoints_not_sent": None if row["waypoints"] is None else max(0, row["waypoints"] - steps)}
        tracked = self._gated.tracked[tracked_before:]
        if tracked:
            # A path that was followed (framework 0.34.0): the waypoints that were left are those the arm was never on
            # its way to, whatever the control steps were spent on, and the tracking is told beside the outcome.
            left = tracked[-1].get("unfinished")
            told["waypoints_not_sent"] = 0 if left is None else int(left["waypoints_left"])
            told["tracking"] = brief(tracked[-1])
        if outcome == "failed" and code is not None:
            told["error_code"] = code.value
        self._gated.record_event("motion_execution", told)
        return result

    execute_trajectory.__doc__ = "\n\n".join((gated.__doc__, _SEND_NOTE, *notes))
    return execute_trajectory


def _move_to_joints(self: FridayApi, target: np.ndarray, tolerance: float = 0.01, max_steps: int = 120, *, arm: str = "primary") -> ExecutionResult:
    """``move_to_joints`` on the straight line to the target, followed by measurement (framework 0.34.0).

    What upstream refuses before it sends anything is refused as it refuses it. Then upstream asks for the target
    itself at every control step, which the arm answers with every joint at its own limit; here the line from the
    measured joint positions to the target is cut to the pace of the arm and followed
    (:meth:`GatedLiberoAdapter.follow_joint_path`), within ``max_steps`` control steps and to ``tolerance``. An
    adapter built without tracking sends upstream's servo, as before.
    """
    if not self._gated.tracking:
        return CapApi.move_to_joints(self, target, tolerance, max_steps, arm=arm)
    arm = self._resolve_arm(arm)
    validation = self._motion_options(tolerance, max_steps)
    if validation is not None:
        return validation
    try:
        goal = np.asarray(target, dtype=np.float64)
    except (TypeError, ValueError) as exc:
        return ExecutionResult(ok=False, steps_executed=0, error=ApiError(code=ErrorCode.INVALID_REQUEST, message=f"joint target must be a finite arm joint vector: {exc}"))
    state = self.get_robot_state()
    if arm not in state.joint_positions:
        return ExecutionResult(ok=False, steps_executed=0, error=ApiError(code=ErrorCode.NOT_FOUND, message=f"unknown arm {arm!r}"))
    joint_dimension = state.joint_positions[arm].shape[0]
    if goal.shape != (joint_dimension,) or not bool(np.all(np.isfinite(goal))):
        return ExecutionResult(ok=False, steps_executed=0, error=ApiError(code=ErrorCode.INVALID_REQUEST, message=f"joint target must be a finite {joint_dimension}-joint vector"))
    followed, said = self._gated.follow_joint_path(goal.reshape(1, -1), gripper=self._commanded_gripper_position(state, arm), budget=int(max_steps), arrival=float(tolerance))
    result = self._gated.followed_result(followed, said, tolerance=float(tolerance), timeout_reason="joint_convergence_timeout")
    if followed.outcome == "budget" and result.error is not None:
        result = dataclasses.replace(result, error=ApiError(code=result.error.code, message=f"joint target did not converge within max_steps={max_steps}", details=dict(result.error.details)))
    return result.public_view()


def _execute_release(self: FridayApi, release: Any, *, arm: str = "primary") -> ExecutionResult:
    """Open the hand and send the retreat of a release that ``check_release`` validated, where that check holds."""

    def refused(code: ErrorCode, message: str, **details: Any) -> ExecutionResult:
        told = {"outcome": "refused", **details}
        self._gated.record_event("release_execution", {"trajectory_sha256": digest, "steps": 0, **told})
        return ExecutionResult(ok=False, steps_executed=0, error=ApiError(code=code, message=message, details={"release": told}), diagnostics={"release": told})

    digest = _waypoints_sha256(release.trajectory if isinstance(release, PlanResult) else release)
    kept = self._releases.get(digest) if digest is not None else None
    if kept is None:
        return refused(ErrorCode.INVALID_REQUEST, "execute_release takes the result of a check_release of this episode whose status was validated", reason="not_a_validated_release")
    if digest in self._released:
        return refused(ErrorCode.INVALID_REQUEST, "a release that was checked is sent at most once: ask for a new check from where the arm is now", reason="already_used")
    arm = self._resolve_arm(arm)
    state = self.get_robot_state()
    measured = np.asarray(state.joint_positions[arm], dtype=np.float64)
    errors = np.max(np.abs(kept["window"] - measured), axis=1)
    nearest = int(np.argmin(errors))
    where = {"window_point": kept["first"] + nearest, "joint_error_rad": round(float(errors[nearest]), 5), "tolerance_rad": RELEASE_TOLERANCE_RAD}
    opening = float(state.gripper_positions[arm])
    if errors[nearest] > RELEASE_TOLERANCE_RAD:
        return refused(ErrorCode.STALE_PLAN, "the arm is not where the release was checked", reason="arm_not_in_the_release_window", **where)
    if opening < kept["opening"] - RELEASE_OPENING_SLACK:
        return refused(ErrorCode.STALE_PLAN, "the hand is further closed than it was when the release was checked", reason="hand_further_closed", opening=round(opening, 3), opening_checked=round(kept["opening"], 3), **where)
    self._released.add(digest)
    before = self._lifecycle.sent_steps
    opened = CapApi.open_gripper(self, arm=arm)
    opening_steps = self._lifecycle.sent_steps - before
    told: dict[str, Any] = {**where, "opening_steps": int(opening_steps)}
    if not opened.ok:
        told["outcome"] = "opening_not_completed"
        self._gated.record_event("release_execution", {"trajectory_sha256": digest, "steps": int(opening_steps), **told})
        return dataclasses.replace(opened, diagnostics={**opened.diagnostics, "release": told}).public_view()
    followed, said = self._gated.follow_joint_path(kept["withdrawal"], gripper=1.0)
    result = self._gated.followed_result(followed, said, tolerance=0.01)
    told.update(outcome="released" if result.ok else "withdrawal_not_completed", withdrawal=brief(said))
    self._gated.record_event("release_execution", {"trajectory_sha256": digest, "steps": int(self._lifecycle.sent_steps - before), **told})
    self._commanded_gripper_positions[arm] = 1.0
    error = result.error
    if error is not None:
        error = ApiError(code=error.code, message=error.message, recoverable=error.recoverable, details={**dict(error.details), "release": told})
    return dataclasses.replace(result, steps_executed=int(self._lifecycle.sent_steps - before), error=error, diagnostics={**result.diagnostics, "release": told}).public_view()


def _release_tool() -> Callable[..., Any]:
    """``execute_release`` behind the gate: one action of the episode, like every tool that sends control steps."""

    def execute_release(self: FridayApi, release: Any, *, arm: str = "primary") -> ExecutionResult:
        return self._as_action("execute_release", _execute_release, (release,), {"arm": arm})

    execute_release.__doc__ = "\n\n".join((_RELEASE_NOTE, _ACTION_NOTE, _TRACK_NOTE))
    return execute_release


def _motion_tool(name: str, own: Callable[..., Any] | None = None, *notes: str) -> Callable[..., Any]:
    """The tool ``name`` behind the gate. ``own`` is what runs in place of upstream's function (the documentation and
    the signature stay upstream's); ``notes`` are added to the documentation after the note of every action."""
    upstream = getattr(CapApi, name)
    runs = upstream if own is None else own

    @functools.wraps(upstream)
    def tool(self: FridayApi, *args: Any, **kwargs: Any) -> Any:
        return self._as_action(name, runs, args, kwargs)

    tool.__doc__ = "\n\n".join((_documented(upstream, _STEP_NOTE if name == "step" else _ACTION_NOTE), *notes))
    return tool


def _task_context_tool() -> Callable[..., Any]:
    upstream = CapApi.get_task_context

    @functools.wraps(upstream)
    def get_task_context(self: FridayApi) -> TaskContext:
        self._own_episode()
        context = upstream(self)
        lifecycle = self._lifecycle
        metadata = dict(context.metadata)
        metadata["episode_max_steps"] = lifecycle.limits.step_budget
        metadata["episode_steps_used"] = lifecycle.charged_steps
        metadata["episode_steps_remaining"] = lifecycle.steps_remaining
        return dataclasses.replace(context, metadata=metadata)

    get_task_context.__doc__ = _documented(upstream, _CONTEXT_NOTE)
    return get_task_context


for _name in UPSTREAM_MOTION_TOOLS:
    setattr(FridayApi, _name, _motion_tool(_name))
del _name
FridayApi.execute_release = _release_tool()
# The tools that send a joint path (framework 0.34.0): each tells how such a path is sent and what comes back of it.
FridayApi.move_to_joints = _motion_tool("move_to_joints", _move_to_joints, _JOINTS_TRACK_NOTE, _TRACK_NOTE)
FridayApi.move_to_pose = _motion_tool("move_to_pose", None, _POSE_TRACK_NOTE, _TRACK_NOTE)
FridayApi.go_home = _motion_tool("go_home", None, _HOME_TRACK_NOTE, _TRACK_NOTE)
FridayApi.execute_trajectory = _send_tool(_TRACK_NOTE)
FridayApi.plan_motion.__doc__ = _PLAN_NOTE
FridayApi.check_motion.__doc__ = _CHECK_NOTE
FridayApi.check_release.__doc__ = _RELEASE_CHECK_NOTE


def tool_registry(*more: str) -> ToolRegistry:
    """A registry that makes public upstream's shared tools and Friday's own (framework 0.23.0), and ``more`` names."""
    return ToolRegistry(shared_public_names=(*SHARED_PUBLIC_TOOL_NAMES, *FRIDAY_TOOLS, *more))
FridayApi.get_task_context = _task_context_tool()


class UpstreamLoopsApi(FridayApi):
    """``FridayApi`` on an adapter that sends upstream's loops (framework 0.36.0): the tools of framework 0.33.1.

    An adapter built without tracking (``GatedLiberoAdapter(tracking=False)``, the plan's ``motion_execution``
    ``upstream_loops``) sends a trajectory, a joint target and the way home as upstream sends them, as every episode
    did before framework 0.34.0. Its programs are given the tools of that time and their documentation of that time:
    upstream's shared tools and ``check_motion``. The check of a release and the release that was checked (framework
    0.35.0) are not registered, and no text of a tool tells of a path that is followed by measurement. Nothing else
    differs: the gate, the rows and the rule of a trajectory the checking planner issued are :class:`FridayApi`'s.
    """

    def register_tools(self, registry: ToolRegistry) -> ToolRegistry:
        registry = CapApi.register_tools(self, registry)
        registry.register(self.check_motion, name="check_motion", layer="shared_atomic", capability="planning", public=True)
        return registry


for _name in ("move_to_joints", "move_to_pose", "go_home"):
    setattr(UpstreamLoopsApi, _name, _motion_tool(_name))
del _name
UpstreamLoopsApi.execute_trajectory = _send_tool()


def api_class(adapter: GatedLiberoAdapter) -> type[FridayApi]:
    """The API of an episode on ``adapter``: :class:`FridayApi`, or the tools of framework 0.33.1 on an adapter without tracking."""
    return FridayApi if getattr(adapter, "tracking", True) else UpstreamLoopsApi


def public_tool_specs(adapter: GatedLiberoAdapter) -> tuple[ToolSpec, ...]:
    """The public tools a program on this adapter is given, told without opening an episode.

    Upstream's own registration is run on an API object that was never
    initialised: it reads the methods of :class:`FridayApi` and the extensions
    of the adapter, and nothing is built or reset. The specs name, place and
    document the tools; their functions belong to no episode and are not for
    calling. The run entry compares this list with what is registered after
    the reset.
    """
    if not isinstance(adapter, GatedLiberoAdapter):
        raise TypeError("the public tool list is told for a GatedLiberoAdapter")
    shell = object.__new__(api_class(adapter))
    shell._adapter = adapter
    return tuple(shell.register_tools(tool_registry()).all_specs(public_only=True))


def public_api_documentation(adapter: GatedLiberoAdapter) -> str:
    """The public tools of a program on this adapter as a text an offline role is handed.

    The signatures and the texts are those the framework registers (upstream's,
    with the framework's notes; see the framework register). Nothing is built
    or reset.
    """
    parts = [language_documentation(monitor=False), "", "# Public tools of a program", ""]
    holds_any_opening = getattr(adapter, "gripper_holds_intermediate", True)
    for spec in public_tool_specs(adapter):
        text = spec.docstring or "(no description)"
        if spec.name in _GRIPPER_TOOLS and not holds_any_opening:
            text = f"{_GRIPPER_NOTE}\n\n{text}"
        if spec.name in _GEOMETRY_TOOLS:
            text = _GEOMETRY_NOTE if not spec.docstring else f"{_GEOMETRY_NOTE}\n\n{text}"
        if spec.name in _STATE_TOOLS:
            text = _STATE_NOTE if not spec.docstring else f"{_STATE_NOTE}\n\n{text}"
        parts += [f"## {spec.documented_signature}", "", text, ""]
    return "\n".join(parts)


# How the statements upstream's validation refuses are written; a kind that is not here fails the lookup.
_REFUSED_SYNTAX = {
    "AsyncFunctionDef": "`async def`",
    "Await": "`await`",
    "ClassDef": "`class`",
    "Delete": "`del`",
    "Global": "`global`",
    "ImportFrom": "`from ... import ...`",
    "Nonlocal": "`nonlocal`",
    "With": "`with`",
}
# Names a writer of Python reaches for that the executor does not give. Examples, not a complete list.
# Framework 0.46.0: `isinstance` is given (:data:`friday_agent.isolation.loading.ADDED_NAMES`) and is no example any more.
NOT_GIVEN_EXAMPLES = (
    "type",
    "hasattr",
    "getattr",
    "map",
    "filter",
    "next",
    "iter",
    "open",
    "KeyError",
    "IndexError",
    "AttributeError",
    "ZeroDivisionError",
)


def language_documentation(*, monitor: bool) -> str:
    """The Python a program or a monitor may use, as a text an offline role is handed.

    It is read from upstream's executor (v1.0: its built-in names, its data
    classes, its allowed import, the statements its validation refuses), so
    that it cannot say something else than what runs. Writing it down is a
    correction of the API documentation by the framework (framework register:
    "names of the language"), not something an agent learned.
    """
    names = executor_names()
    what = "monitor" if monitor else "program"
    quoted = lambda items: ", ".join(f"`{item}`" for item in items)  # noqa: E731
    lines = [
        f"# The Python a {what} may use",
        "",
        f"The source of a {what} is checked and then run by a restricted executor. It has these names and no others:",
        "",
        "- the names it defines itself (assignments, `def`, parameters, loop variables);",
        f"- these built-in names: {quoted(names['builtins'])};",
        f"- {' and '.join(f'`import {module}`' for module in names['imports'])}, written exactly so (no `as`, no other import);",
        f"- these data classes: {quoted(names['constructors'])};",
        "- nothing else: a monitor has no tool of the program."
        if monitor
        else "- the tools listed below.",
        "",
        f"Not given, among others: {quoted(NOT_GIVEN_EXAMPLES)}. Catch `Exception` where another exception class "
        "would be named, and test what a value is with `isinstance`.",
        "A source that reads a name it does not have fails with `NameError` at the line that reads it."
        + (" A monitor that does so is refused before the episode starts, with the names." if monitor else ""),
        "",
        f"Not allowed: {', '.join(_REFUSED_SYNTAX[kind] for kind in names['refused'])}, "
        "and any name or attribute that begins with an underscore.",
    ]
    return "\n".join(lines)
