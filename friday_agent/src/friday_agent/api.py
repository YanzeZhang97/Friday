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
import time
from collections.abc import Callable
from typing import Any

import numpy as np
from cap_harness.api import CapApi
from cap_harness.contracts import ExecutionResult, MotionStrategy, PlanResult, PointCloud, Pose, StepResult, TaskContext, Trajectory
from cap_harness.errors import ApiError, ErrorCode
from cap_harness.libero.adapter import PRIMARY_ARM
from cap_harness.registry import SHARED_PUBLIC_TOOL_NAMES, ToolRegistry, ToolSpec

from friday_agent.adapters.libero_gated import (
    REQUEST_EVENT_DEPTH,
    REQUEST_EVENT_TEXT,
    REQUEST_EVENTS,
    GatedLiberoAdapter,
)
from friday_agent.isolation.loading import executor_names
from friday_agent.isolation.planner import FRIDAY_TOOLS
from friday_agent import motion_options
from friday_agent import release as release_check
from friday_agent.lifecycle import ActionScope, Refusal
from friday_agent.motion import ANGLE_STEP, NEAR_LENGTH, Request, Thing, cause_of, cover, request_of, things_of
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
    "cameras whose pose is known in the base frame, less every point within 5 cm of the planner's model of the arm\n"
    "where the plan starts, drawn with the fingers fully open, and of the spheres that cover what is `carried`; with\n"
    "`start_joints`, less every point within 5 cm of that model where the arm is now as well.\n\n"
    "- `carried`: the things the hand holds during the motion, a list of at most 4: cylinders\n"
    "  `{\"shape\": \"cylinder\", \"bottom\": [x, y, z], \"top\": [x, y, z], \"radius\": r}` and spheres\n"
    "  `{\"shape\": \"sphere\", \"center\": [x, y, z], \"radius\": r}`, in metres in the base frame, where they are at\n"
    "  the start of the plan (at `start_joints` when it is given). They move with the hand, are checked against the\n"
    "  scene along the whole path, and are not taken for an obstacle themselves. The robot model has room for 4\n"
    "  spheres: a cylinder is covered by the spheres that are left, which reach a little beyond it.\n"
    "- `absent`: things the frame shows that will not be there when the plan starts (for instance the thing that will\n"
    "  have been picked up), in the same form. The points inside them, each widened by 1 cm, are left out of the scene\n"
    "  of this plan. A cylinder is not widened past the end the call names `bottom`: the surface it stands on stays when\n"
    "  that is its lower end. A sphere is widened on every side.\n"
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
    "  `plan_failed`, `no_result`, `orientation_not_held`). For a goal in joint positions, and for a `Pose` with the\n"
    "  second strategy above, whose joint positions inverse kinematics finds first, the planner is given one set of joint\n"
    "  positions to reach: `goal_scene_collision` and `goal_self_collision` say that it is not free, `goal_ik` that\n"
    "  inverse kinematics found none. For a `Pose` without that strategy the planner searches the joint positions itself:\n"
    "  `no_result` says that it found none that are free of its scene, of the arm itself and within the joint limits, or\n"
    "  found some after its first attempt and no way to them. `plan_failed` says that it had joint positions at the goal\n"
    "  and found no path to them that is free.\n"
    "- `status` `unknown`: there is no answer about the motion, with `kind` (`timeout`, `unavailable`,\n"
    "  `service_error`, `invalid_request`, `invalid_plan`, `empty_scene`, `not_configured`, `not_checked`).\n"
    "  This is not a refusal: nothing was found out, and the same request may be answered when it is asked again.\n\n"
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
    "at this moment, against itself and against its joint limits: the same check the planner makes of the start and of\n"
    "the goal of a plan. Left out of that scene is every point within 5 cm of the planner's model of the arm where the\n"
    "path starts, drawn with the fingers fully open, and of the spheres that cover what is `carried`. Nothing is sent to\n"
    "the arm.\n\n"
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
    "What is checked, against the points the cameras show at this moment. Left out are those within 5 cm of the spheres\n"
    "of the arm, the hand and the fingers where they are now, at the measured opening, and those inside the `carried`\n"
    "shapes as the call gives them, each widened by 2 cm around it and beyond its top. A cylinder is not widened past the\n"
    "end the call names `bottom`, whichever of its ends is the lower one; a sphere is widened on every side, also below. A\n"
    "point within 5 cm of the arm, the hand or a finger is left out wherever it lies, also under the thing.\n\n"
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
    "An answer that came to look at the scene also counts its points: `scene_points` (those the check was made against),\n"
    "`robot_points_removed` (left out as within 5 cm of the arm), `carried_points_removed` (left out as inside the widened\n"
    "`carried` shapes, and not already counted for the arm) and `support_points` (how many of `scene_points` lie in\n"
    "`support`).\n\n"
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


# The texts of the options of the motion tools (:mod:`friday_agent.motion_options`), each added to the note of its tool only
# under the value it belongs to.
_LOCATED_NOTE = (
    "Friday: what an answer tells beside `kind`, in the same words for `plan_motion`, `check_motion` and `check_release`,\n"
    "in the diagnostics of the answer and in its row. The points and distances are the framework's own measure, from what\n"
    "the cameras show, the description of the arm at its measured opening, and the shapes the call declares.\n\n"
    "When the answer is not `validated`:\n\n"
    "- `cause`: `scene_collision`, `self_collision`, `joint_limit`, `no_goal_configuration`, `no_path_found`,\n"
    "  `orientation_not_held`, `start_not_free`, `not_observed`, `invalid_request`; `None` when no cause was given.\n"
    "- `by`: who found it, `planner`, `release_check` or, for a look of the framework's own at a path, `second_look`; `None`\n"
    "  when none of them did.\n"
    "- `phase` (`transfer` on a path, `descent`, `opening` or `withdrawal` of a release), `at_point` (the control step of\n"
    "  that phase, from 0; for an opening the control step of the descent it was asked at) and `at_fraction`.\n"
    "- `part` (`arm`, `hand`, `left_finger`, `right_finger`, `carried[i]`: the thing `carried` names at index `i`), `gap_m`\n"
    "  (how near it is to the scene there, negative inside) and `scene_point` (the point of the scene that is nearest to it,\n"
    "  base frame). With `by` `planner` they are of the body that is nearest at the point the planner refused: the planner\n"
    "  does not say which body it found, and has its own model of the scene.\n"
    "- `nearest`: how near the `arm`, the `hand`, the `fingers` and what is `carried` are to the scene at that point, told up to\n"
    f"  {release_check.TOLD_M} m; `also`: up to {release_check.ALSO} further bodies nearer than {release_check.CLEARANCE_M} m, each with its `gap_m` and its `scene_point`.\n"
    "- `point_in`: where `scene_point` lies. `support`: inside the declared support; `outside_support_m`: how far outside it.\n"
    f"  `under_carried_bottom_m`: how far below the declared `bottom` of a carried cylinder, when it is at most {release_check.BELOW_M} m below\n"
    f"  it and within its radius and {release_check.CARRIED_PAD_M} m of its axis; `None` otherwise. `near_arm_as_seen`: whether it is within\n"
    "  5 cm of the arm where the cameras see it.\n"
    "- `carried_seen_below`, when the point is under a declared bottom, is geometry of what the cameras show there: `points`\n"
    f"  (how many seen points under the bottom hang together, no gap wider than {release_check.LINK_M} m, with those seen inside the declared\n"
    "  shape), `reaches_m` (how far below the bottom they reach), `contained` (whether they hang together with nothing else\n"
    "  that is seen) and `free_before` (whether the cameras saw free space there in the last frame from before an action that\n"
    "  began with the hand open, `None` when there is no such frame). It does not say whose the points are: a thing that\n"
    "  stands there, or came there since, looks the same when the held one touches it or hides where they part. The points\n"
    "  stay in the scene.\n\n"
    "With every answer of the planner `planner_left_out` says how many points were left out: `absent`, before the scene was\n"
    "sent to it, and of the scene that was sent `robot` (within 5 cm of its model of the arm) and `carried` (within 5 cm of\n"
    "the spheres that cover the thing, and not already counted). The last two are the framework's own estimate, counted by\n"
    "the planner's rule: the planner does not say what it left out.\n\n"
    "`request_index` counts the requests to these three tools, from 0, those too that ended without an answer about the\n"
    "motion (for instance `timeout`). An `invalid_request` has none and is not counted, nor is a request whose shapes\n"
    "cannot be read or a `plan_motion` that asks for no check. `frame` is what the cameras showed: the control `step` and a\n"
    "digest of the `depth` images. `request_digest` is the same for the same request in the same state: the same tool,\n"
    "arguments and kind of start, the same measured opening and, when the start is where the arm is, the same measured\n"
    "joint positions. Joint positions are rounded to 0.0001 rad for it and the numbers of an orientation to 0.0001,\n"
    "positions and sizes to 0.1 mm and openings to 0.01.\n"
    "`asked_before` (`index`, `status`, `cause`) is the last answer other than `unknown` that request had on this very\n"
    "`frame`, and `near_same` (`index`, `frame`) the last on another frame that differs from it by at most 0.002 rad and\n"
    "2 mm. Both are only told: every request is answered anew."
)
_LOCATED_PLAN_NOTE = (
    "Friday: beside `kind` an answer of the planner that checks collisions tells `cause`, `by`, `part`, `gap_m`, `scene_point`,\n"
    "`nearest`, `also`, `point_in`, `planner_left_out`, `request_index`, `request_digest`, `frame`, `asked_before` and\n"
    "`near_same`, as described at `check_motion`. When the goal was not reached (`no_result`, `plan_failed`, or a goal that is not\n"
    "free) `goal_probe` is a look at one configuration at the goal, the one inverse kinematics gives for a `Pose` or\n"
    "the joint positions that were asked: the `part` that is nearest to the scene there, its `gap_m` and the `scene_point`.\n"
    f"It is of that one configuration alone. A `gap_m` above {release_check.CLEARANCE_M} m is no statement that the goal is free, or that it can be\n"
    "reached: the arm is not checked against itself there, and the planner has its own scene and its own configurations.\n"
    "`None`: inverse kinematics gives no configuration."
)
_LOCATED_RELEASE_NOTE = (
    "Friday: beside `kind` the answer tells `cause`, `by`, `at_point`, `nearest`, `also`, `point_in`, `carried_seen_below`,\n"
    "`request_index`, `request_digest`, `frame`, `asked_before` and `near_same`, as described at `check_motion`, and `part` also when\n"
    "the thing is what meets something. When nothing is refused: `least_gap_m`, how near a point of the scene that was checked\n"
    f"against came to anything that was checked, told up to {release_check.TOLD_M} m, with `least_gap_part`, `least_gap_phase` and\n"
    "`least_gap_at_point`. It is not the clearance of the release: the points that were left out, near the arm and inside the\n"
    "widened shapes of the thing where it is seen, are not in it, nor is how near the thing came to `support`.\n"
    "`support_points_not_under_carried`: how many of `support_points` do not lie under the thing, seen from straight above,\n"
    "where the descent ends. `support` is the region the call names; that it is a support is not checked."
)
# Two shares of the largest opening, for the marks alone: no status depends on them. They are chosen and not measured.
HAND_OPEN = 0.9  # the hand holds nothing when it is commanded and measured at least this open
FINGERS_APART = 0.05  # fingers measured wider than they were commanded by more than this, 2 mm a finger, are told as stopped on something
_GIVEN_START_KNOWS = (  # `{met}`: what a validation of the tool says; the thing of a release may come to rest on its `support`
    "An answer with `start: given` is made from the frame of this moment for a start that was given, not measured. It\n"
    "cannot know: how the thing will sit in the hand once it is taken and carried; what the arm and the thing, where they\n"
    "are now, hide from the cameras; which joint configuration the arm will really arrive in; anything that moves, or is\n"
    "moved by the arm, before the arm is there. `validated` here means: {met}.\n"
    "It does not say what the same call answers from the measured state, in either direction: what is `validated` here can\n"
    "be `refused` there, and what is `refused` here `validated` there. Such an answer carries nothing that can be sent: a\n"
    "path or a release is sent as one that was checked only from an answer of the call without `start_joints`."
)
_GIVEN_START_COMMON = (
    "- The arm's own points are left out where the cameras see the arm now (within 5 cm of it), and nothing is left out\n"
    "  around the given start. `left_out_near_given_start` is how many of those points lie within 5 cm of the way that is\n"
    "  asked about: what stands among them is not in the scene of this answer.\n"
    "- `start_is_measured` says whether the given joint positions are, to 0.0001 rad, those the arm has now. The answer is\n"
    "  one about a given start then too; the same call without `start_joints` is the question about where the arm is.\n"
    "- `ok` is `False` and there is no `trajectory`, whatever the `status`: read `status` in the diagnostics.\n\n"
)
_GIVEN_PATH_NOTE = (
    "Friday: this tool takes a start the arm is not at. With `start_joints` (7 joint positions) the path is asked from\n"
    "there, with the hand open by `start_opening` (from 0 to 1, given with `start_joints` and only with it).\n\n"
    "- `carried` is given where it is at that start; `absent` is a thing the frame shows that will not be there then: whatever\n"
    "  stands inside it is left out with it (`absent_points_removed` counts the points).\n"
    "- The planner is not asked (`planner_asked` is `False`). At the start and at every control step the framework looks at the\n"
    "  arm (its spheres), the hand and the fingers (their collision shapes at that opening) and the `carried` shapes as they\n"
    f"  are declared, against the points the cameras show: one nearer than {release_check.CLEARANCE_M} m is a refusal, `path_scene_collision` or\n"
    "  `start_scene_collision`, with `part`, `gap_m` and `scene_point`. A joint limit is `path_joint_limit` or `start_joint_limit`.\n"
    "- It is another check than the same call from where the arm is, and its answer can differ from that one's in both\n"
    "  directions: the arm is not checked against itself (`self_collision` is `not_checked`); the planner's model of the arm\n"
    "  and of what is carried is not used, so that points the planner leaves out are looked at here and the fingers are where\n"
    "  `start_opening` puts them; and, as in a path the planner checks, space no camera saw is taken as free (`unseen_space`\n"
    "  is `not_checked`).\n"
    f"{_GIVEN_START_COMMON}{_GIVEN_START_KNOWS.format(met='the look met nothing in the scene of this answer')}"
)
_GIVEN_RELEASE_NOTE = (
    "Friday: this tool takes a start the arm is not at. With `start_joints` (7 joint positions) the descent is asked from\n"
    "there, with the hand open by `start_opening` (from 0 to 1, given with `start_joints` and only with it).\n\n"
    "- `carried` is given where it is at that start, held; `absent` (only with `start_joints`) is the thing where the frame\n"
    "  shows it now: the points within 1 cm of its shapes are left out, and none past the end a cylinder names `bottom`.\n"
    "  Whatever stands inside them is left out with it (`absent_points_removed` counts the points). The space inside them\n"
    "  counts as seen free where the share of unseen space is judged. The parts of the check and its answers are those of a\n"
    "  release from where the arm is; `start_scene_collision` and `start_joint_limit` say that the given start itself is not\n"
    "  free.\n"
    f"{_GIVEN_START_COMMON}{_GIVEN_START_KNOWS.format(met='the check found nothing in the scene of this answer that it refuses')}"
)
_SECOND_LOOK_NOTE = (
    "Friday: a second look at a path the planner validated. It is told beside the planner's answer and decides nothing: the\n"
    "`status` and the `trajectory` are the planner's. When the look meets something the answer is still `validated`, `ok` is\n"
    "`True`, and its `trajectory` is sent like any other: only `second_look` says what was met. Before the answer is given\n"
    "the framework looks at the start and at every control step of the path itself, as `check_release` looks at a descent: at\n"
    "the arm (its spheres) and at the hand and the fingers (their collision shapes at the opening that is measured now),\n"
    "against the points the cameras show, less those within 5 cm of the arm where it is now, those inside the `carried`\n"
    "shapes widened by 2 cm (not past the end a cylinder names `bottom`), and those of what is `absent`. A point nearer than\n"
    f"{release_check.CLEARANCE_M} m counts as touched. The planner leaves out other points: it draws the fingers fully open, and leaves out 5 cm\n"
    "around the spheres that cover what is `carried`, on every side. For a plan from `start_joints` the look starts there,\n"
    "with the arm left out where it is now and nothing left out for `carried`.\n\n"
    f"- Nothing is touched: `least_gap_hand_arm_m` is how near a point that was looked at came to the arm or the hand, told up\n"
    f"  to {release_check.TOLD_M} m, with `least_gap_part` and `least_gap_at_point`. It is not the clearance of the motion: what is carried\n"
    "  is not looked at, and the points that were left out are not in it, and a point under the declared bottom of what is\n"
    "  carried, which may be of that thing, is.\n"
    "- Something is: `second_look` says what was met first: `part`, `gap_m`, `scene_point`, `at_point` (the control step, `None`\n"
    "  for the start), `at_fraction`, `left_out_by_planner` (whether the planner had left that point out of its scene: the\n"
    "  framework's own estimate, by the planner's rule) and `point_in`, where the point lies in what the call declares, with\n"
    f"  `under_carried_bottom_m` (how far under a declared `bottom`, when it is at most {release_check.BELOW_M} m; `None` otherwise). A point\n"
    "  under the declared bottom of what the hand holds may be of that thing, which goes with the hand, or of another: the\n"
    "  look does not know, and takes it to stay where it is seen. `carried_seen_below` then counts what is seen there.\n"
    "  `point_in` also tells `near_arm_as_seen` (within 5 cm of the arm where the cameras see it); its `support` is `False` and\n"
    "  its `outside_support_m` `None`, for a path names no support. `carried_seen_below` is geometry: `points` (how many seen\n"
    "  points under the bottom hang together with those seen inside the declared shape), `reaches_m` (how far below the\n"
    "  bottom), `contained` (whether they hang together with nothing else that is seen) and `free_before` (whether the cameras\n"
    "  saw free space there in an earlier frame with the hand open; `None` unless such a frame is kept). None of them says\n"
    "  whose the points are.\n"
    "- `second_look` with `status` `unknown`: the look had no answer."
)
_HELD_NOTE = (
    "Friday: marks about what the hand holds. They are told beside the answer of a question about where the arm is now and\n"
    "decide nothing. What was declared is what a call named as `carried` in a path that was then sent; it counts from there\n"
    "until the hand is fully open, and is kept in the hand's frame. A thing that was dropped counts until then too.\n\n"
    "- `covers_held` `False`: the question names no `carried`, and there is a sign that the hand holds something. The answer\n"
    "  is about the arm and the hand alone and says nothing about that thing. `held` tells the signs: `declared_before`,\n"
    f"  `fingers_stopped_apart` (the fingers are measured more than {FINGERS_APART} of their largest opening wider than they were last\n"
    "  commanded) and the measured `opening`.\n"
    "- `carried_smaller_than_sent` (`outside_m`): what was declared reaches out of the `carried` of this question by that much,\n"
    f"  told above {NEAR_LENGTH} m: it was larger, or was somewhere else in the hand.\n"
    "- `absent_at_measured_start` (`points`): how many points the cameras show now were left out for `absent` alone, not near\n"
    "  the arm and not near what is `carried`. What they are of is there now, and the answer says nothing about it."
)
_NOTHING_HELD_NOTE = (
    "Friday: marks about what the hand holds, as described at `check_motion`: `carried_smaller_than_sent`, and `nothing_held`\n"
    "when `carried` is declared and there is neither sign that the hand holds something: nothing was declared in a path that\n"
    "was sent since the hand was last fully open, and the fingers are not stopped apart. A thin thing gives no sign of the\n"
    "second kind. The answer is what it is without the mark."
)
# (option, value) -> the text it adds to the note of a tool.
_OPTION_NOTES: dict[tuple[str, str], dict[str, str]] = {
    ("answers", "located"): {"plan_motion": _LOCATED_PLAN_NOTE, "check_motion": _LOCATED_NOTE, "check_release": _LOCATED_RELEASE_NOTE},
    ("path_second_look", "tell"): {"plan_motion": _SECOND_LOOK_NOTE, "check_motion": _SECOND_LOOK_NOTE},
    ("held_undeclared", "mark"): {"plan_motion": _HELD_NOTE, "check_motion": _HELD_NOTE, "check_release": _NOTHING_HELD_NOTE},
    ("given_start", "offered"): {"check_motion": _GIVEN_PATH_NOTE, "check_release": _GIVEN_RELEASE_NOTE},
}
# What an answer of `plan_motion` and `check_motion` has beyond today's entries under those options; its row has them too. The
# row of `check_release` takes every entry of its answer.
_OPTION_ENTRIES = (
    "cause", "by", "part", "phase", "at_point", "at_fraction", "scene_point", "gap_m", "point_in", "nearest", "also", "carried_seen_below", "goal_probe",
    "planner_left_out", "request_index", "request_digest", "frame", "asked_before", "near_same", "not_told",
    "start", "start_is_measured", "planner_asked", "self_collision", "unseen_space", "left_out_near_given_start", "least_gap_m", "least_gap_part", "least_gap_at_point",
    "least_gap_hand_arm_m", "second_look", "covers_held", "held", "carried_smaller_than_sent", "absent_at_measured_start", "nothing_held",
)


@dataclasses.dataclass
class _About:
    """One request to a tool that checks, as the options of the motion tools need it beside its answer: what was asked,
    where the arm was, and the path that was looked at. Made only when an option is away from its default."""

    tool: str
    arm: str
    form: Any  # what of the request is no measure
    targets: list[Any]
    began: float
    given: np.ndarray | None = None  # the joint positions the path starts from, when they are not the measured ones
    carried: tuple[Thing, ...] = ()
    absent: tuple[Thing, ...] = ()
    support: tuple[Thing, ...] = ()
    observation: Any = None
    points: np.ndarray | None = None  # the control steps of a path that was asked about
    opening: float | None = None  # the opening the hand is taken to have at a given start
    looked: bool = False  # answered by the framework's own look, with nothing asked of the planner
    readable: bool = True  # whether the arguments are of the form of a request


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
        # The options of the motion tools the episode runs under (:mod:`friday_agent.motion_options`); None at the defaults.
        self._checks = adapter.motion_checks
        self._located = self._checks is not None and motion_options.value(self._checks, "answers") == "located"
        self._second_look = self._checks is not None and motion_options.value(self._checks, "path_second_look") == "tell"
        self._marks_held = self._checks is not None and motion_options.value(self._checks, "held_undeclared") == "mark"
        self._declared: dict[str, tuple[Thing, ...]] = {}  # what a path that was issued was asked with as `carried`, in the hand's frame, by its digest
        self._sent_as_held: list[tuple[Thing, ...]] = []  # and that of the paths that were sent since the hand was last fully open
        self._requests: list[tuple[Request, dict[str, Any], str, str | None]] = []  # (request, frame, status, cause), in their order
        self._before_the_hand_closed: Any = None  # the last observation with the hand open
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
        if (self._located or self._marks_held) and self._hand_is_open():
            self._before_the_hand_closed = self._gated.latest_observation
            self._sent_as_held.clear()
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
        about = self._about("plan_motion", arm, [goal], given=start_joints, carried=carried, absent=absent, form=[strategy, hold_orientation], cloud=target_point_cloud)
        if strategy is None:
            strategy = CHECKED_STRATEGY
        elif not checked:
            return self._told_plan(
                asked,
                self._no_plan(ErrorCode.INVALID_REQUEST, "`carried`, `absent` and `hold_orientation` are for a planner that checks collisions: leave `strategy` out or pass one that names it", "invalid_request"),
                about,
            )
        if not isinstance(goal, Pose) and strategy.trajectory_planner != "curobo":
            # `curobo-integrated` names a planner of poses: upstream takes joint positions past it, to its straight line
            # that nothing checks. The same planner is asked for them under the name it has for joint positions.
            strategy = dataclasses.replace(strategy, trajectory_planner="curobo")
        if named and self._motion is None:
            return self._told_plan(asked, self._no_plan(ErrorCode.UNSUPPORTED, "this episode has no planner that checks collisions", "not_configured"), about)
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
            return self._told_plan(asked, self._no_plan(ErrorCode.INVALID_REQUEST, str(error), "invalid_request"), about)
        return self._told_plan(asked, self._paced(self._with_verdict(result), start_joints), about)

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
        about = self._about("check_motion", arm, targets, carried=carried, absent=absent)
        if self._motion is None:
            return self._told_check(asked, self._no_plan(ErrorCode.UNSUPPORTED, "this episode has no planner that checks collisions", "not_configured"), about)
        refused = functools.partial(self._no_plan, ErrorCode.INVALID_REQUEST, kind="invalid_request")
        if not 1 <= len(targets) <= MAX_CHECK_TARGETS:
            return self._told_check(asked, refused(f"a path that is checked has from 1 to {MAX_CHECK_TARGETS} targets"), about)
        try:
            arm = self._resolve_arm(arm)
        except Exception as error:  # noqa: BLE001 - an arm this robot does not have
            return self._told_check(asked, refused(str(error)), about)
        state = self.get_robot_state()
        if arm not in state.joint_positions:
            return self._told_check(asked, refused(f"robot state has no arm {arm!r}"), about)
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
                    return self._told_check(asked, PlanResult(ok=False, error=error, diagnostics={"motion": told}), about)
                joints = np.asarray(solved.joint_positions, dtype=np.float64)
            else:
                try:
                    joints = np.asarray(target, dtype=np.float64)
                except (TypeError, ValueError):
                    joints = np.zeros(0)
            if joints.shape != start.shape or not bool(np.all(np.isfinite(joints))):
                return self._told_check(asked, refused(f"target {index} of a path is a Pose or the {len(start)} joint positions of the arm"), about)
            way.append(joints)
            previous = joints
        points, source = paced(np.stack(way), start)
        if len(points) > MAX_CHECK_POINTS:
            return self._told_check(asked, refused(f"a path that is checked is sent in at most {MAX_CHECK_POINTS} control steps; this one takes {len(points)}"), about)
        if about is not None:
            about.points = points
        ends = [k for k in range(len(points)) if k == len(points) - 1 or source[k + 1] != source[k]]
        checker = self._trajectory_planning_providers.get("curobo") if isinstance(getattr(self, "_trajectory_planning_providers", None), dict) else None
        checker = checker if checker is not None else self._motion  # the recorded client, so that the call is a row like every call of a service
        try:
            with self._motion.extended(carried=carried, absent=absent):
                told = dict(checker.check_path(state, points, arm=arm, scene=self._planning_scene(target_point_cloud=None), context=self._planning_context(state), pieces=ends))
        except ValueError as error:  # a thing that is not of the form: told before anything is asked
            return self._told_check(asked, refused(str(error)), about)
        except Exception as error:  # noqa: BLE001 - like upstream's plan: a failure of the provider is an answer that is none
            return self._told_check(asked, self._no_plan(ErrorCode.PLANNING_FAILED, f"the check failed: {type(error).__name__}", "not_given"), about)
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
            return self._told_check(asked, PlanResult(ok=True, trajectory=trajectory, diagnostics={"motion": told}), about)
        if type(told.get("first_infeasible_point")) is int:
            told["at_fraction"] = round((told["first_infeasible_point"] + 1) / len(points), 4)
        code = ErrorCode.PLANNING_FAILED if told.get("status") == "refused" else ErrorCode.PROVIDER_UNAVAILABLE
        words = "the path is not free" if told.get("status") == "refused" else "there is no answer about the path"
        return self._told_check(asked, PlanResult(ok=False, error=ApiError(code=code, message=f"{words} ({told.get('kind')})", details={"motion": told}), diagnostics={"motion": told}), about)

    def _told_check(self, asked: dict[str, Any], result: PlanResult, about: _About | None = None) -> PlanResult:
        """Write the row of one check of a proposed path, and remember the trajectory it validated."""
        result = self._under_the_options(result, "motion", about)
        verdict = result.diagnostics["motion"]
        row: dict[str, Any] = {**asked, "status": verdict["status"], "kind": verdict.get("kind"), "ok": result.ok}
        for name in ("waypoints", "step_limit_rad", "duration_s", "hand_travel_m", "max_line_deviation_m", "max_orientation_deviation_deg", "absent_points_removed", "first_infeasible_point", "infeasible_points", "at_fraction", "at_target"):
            if name in verdict:
                row[name] = verdict[name]
        if about is not None:
            row.update({name: verdict[name] for name in _OPTION_ENTRIES if name in verdict})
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
        about = self._about("check_release", arm, [*down, *away], carried=carried, support=support, form=len(down))

        def no_answer(code: ErrorCode, message: str, told: dict[str, Any] | None = None) -> PlanResult:
            told = told if told is not None else {"status": "unknown", "kind": "invalid_request"}
            error = ApiError(code=code, message=message, details={"release": told})
            return self._told_release(asked, PlanResult(ok=False, error=error, diagnostics={"release": told}), None, about)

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
        more = {}
        if about is not None:
            about.observation = observation
            if self._located:
                more = {"describe": True, "before": self._eyes_before(state.base_frame)}
        try:
            verdict = release_check.check(
                start=start, descent=np.stack(way_down), withdrawal=np.stack(way_out), opening=float(state.gripper_positions[arm]),
                carried=held, support=under, eyes=release_check.eyes_of(observation, state.base_frame), panda=self._panda, **more,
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
        return self._told_release(asked, PlanResult(ok=True, trajectory=trajectory, diagnostics={"release": verdict}), plan, about)

    # ------------------------------------------------------------------ a question from a given start (1.0.1)
    def _nothing_to_send(self, key: str, verdict: dict[str, Any], code: ErrorCode | None = None, message: str | None = None) -> PlanResult:
        """The answer about a given start. It is never ``ok``: an answer that is has to hold a trajectory, and this one has
        none, so that no tool that sends has anything of it to take."""
        if message is None:
            words = {"validated": "nothing that is seen forbids it; an answer about a given start holds nothing that can be sent", "refused": f"it is not free ({verdict.get('kind')})"}
            message = words.get(verdict["status"], f"there is no answer ({verdict.get('kind')})")
        if code is None:
            code = {"validated": ErrorCode.UNSUPPORTED, "refused": ErrorCode.PLANNING_FAILED}.get(verdict["status"], ErrorCode.PROVIDER_UNAVAILABLE)
        return PlanResult(ok=False, error=ApiError(code=code, message=message, details={key: verdict}), diagnostics={key: verdict})

    def _from_a_given_start(self, tool: str, paths: list[list[Any]], *, arm: str, carried: Any, absent: Any, support: Any, start_joints: Any, start_opening: Any) -> PlanResult:
        """``check_motion`` or ``check_release`` asked about a start the arm is not at. Read and answered here from beginning to
        end: nothing is asked of the planner, no trajectory is made, and nothing is remembered as issued."""
        self._own_episode()
        key = "release" if tool == "check_release" else "motion"
        names = ("descent", "withdrawal") if key == "release" else ("path",)
        count = {"descent_targets": len(paths[0]), "withdrawal_targets": len(paths[1])} if key == "release" else {"targets": len(paths[0])}
        lists = {"carried": carried, "support": support} if key == "release" else {"carried": carried, "absent": absent}
        asked = {**count, **{name: len(given) if isinstance(given, list | tuple) else 0 for name, given in lists.items()}, "start": "given"}
        about = self._about(tool, arm, [target for path in paths for target in path], given=start_joints, carried=carried, absent=absent, support=support, form=[len(path) for path in paths])
        told_as = functools.partial(self._told_release, plan=None, about=about) if key == "release" else functools.partial(self._told_check, about=about)
        always: dict[str, Any] = {"start": "given"}

        def answer(verdict: dict[str, Any], code: ErrorCode | None = None, message: str | None = None) -> PlanResult:
            return told_as(asked, self._nothing_to_send(key, {**verdict, **always}, code, message))

        def refused(message: str) -> PlanResult:
            return answer({"status": "unknown", "kind": "invalid_request"}, ErrorCode.INVALID_REQUEST, message)

        if not all(1 <= len(path) <= MAX_CHECK_TARGETS for path in paths):
            return refused(f"{' and '.join(names)}: from 1 to {MAX_CHECK_TARGETS} targets each")
        if start_joints is None or start_opening is None:
            return refused("a question about a given start names both `start_joints` and `start_opening`" + (", and `absent` belongs to such a question" if key == "release" else ""))
        try:
            held, gone, under = things_of(carried, "carried"), things_of(absent, "absent"), things_of(support, "support")
            arm = self._resolve_arm(arm)
            start = np.asarray(start_joints, dtype=np.float64)
            opening = float("nan") if isinstance(start_opening, bool) else float(start_opening)
        except Exception as error:  # noqa: BLE001 - a thing that is not of the form, an arm this robot does not have
            return refused(str(error))
        observation = self.get_observation()
        state = observation.robot_state
        if arm not in state.joint_positions:
            return refused(f"robot state has no arm {arm!r}")
        measured, seen_opening = np.asarray(state.joint_positions[arm], dtype=np.float64), float(state.gripper_positions[arm])
        if start.shape != measured.shape or not bool(np.all(np.isfinite(start))):
            return refused(f"`start_joints` is the {len(measured)} joint positions of the arm")
        always["start_is_measured"] = bool(np.abs(start - measured).max() <= ANGLE_STEP)
        if not 0.0 <= opening <= 1.0:
            return refused("`start_opening` is a number from 0 to 1")
        if key == "release" and not held:
            return refused("a release lets go of something: `carried` says what the hand would hold")
        if about is not None:
            about.observation, about.opening, about.looked = observation, opening, True
        ways: list[np.ndarray] = []
        previous = start
        for name, path in zip(names, paths, strict=True):
            way, told, error = self._joints_of(path, previous, arm)
            if way is None:
                assert told is not None and error is not None
                return answer({**told, **({"of": name} if key == "release" else {})}, error.code, error.message)
            ways.append(np.stack(way))
            previous = way[-1]
        if self._panda is None:
            self._panda = release_check.Panda()
        eyes = release_check.eyes_of(observation, state.base_frame)
        try:
            if key == "release":
                verdict = release_check.check(start=start, descent=ways[0], withdrawal=ways[1], opening=opening, carried=held, support=under, eyes=eyes, panda=self._panda,
                                              seen=(measured, seen_opening), absent=gone, **({"describe": True} if self._located else {}))
            else:
                verdict = self._looked_from(start, opening, ways[0], measured, seen_opening, held, gone, eyes, about)
        except Exception as raised:  # noqa: BLE001 - like a provider that failed: an answer that is none
            return answer({"status": "unknown", "kind": "not_given"}, ErrorCode.PLANNING_FAILED, f"the check failed: {type(raised).__name__}")
        message = verdict.pop("message", None)
        return answer(verdict, ErrorCode.INVALID_REQUEST if verdict.get("kind") == "invalid_request" else None, message)

    def _looked_from(self, start: np.ndarray, opening: float, way: np.ndarray, measured: np.ndarray, seen_opening: float, held: tuple[Thing, ...], gone: tuple[Thing, ...], eyes: list[Any], about: _About | None) -> dict[str, Any]:
        """The framework's own look at a path from a given start: the arm, the hand and what is held, and the joint limits."""
        assert self._panda is not None
        points, _ = paced(way, start)
        if len(points) > MAX_CHECK_POINTS:
            return {"status": "unknown", "kind": "invalid_request", "message": f"a path that is checked is sent in at most {MAX_CHECK_POINTS} control steps; this one takes {len(points)}"}
        if about is not None:
            about.points = points
        told: dict[str, Any] = {"planner_asked": False, "self_collision": "not_checked", "unseen_space": "not_checked", "waypoints": int(len(points)), "step_limit_rad": CHECKED_STEP_RAD}
        if self._panda.beyond_limits(start) is not None:
            return {"status": "refused", "kind": "start_joint_limit", **told}
        beyond = self._panda.beyond_limits(points)
        if beyond is not None:
            return {"status": "refused", "kind": "path_joint_limit", "first_infeasible_point": beyond, "at_fraction": round((beyond + 1) / len(points), 4), **told}
        around = release_check.seen_around(eyes, panda=self._panda, joints=measured, opening=seen_opening, start=start, carried=held, absent=gone)
        if around is None:
            return {"status": "unknown", "kind": "empty_scene", **told}
        way_of_all = [(np.concatenate([start[None], points]), opening * release_check.FINGER_TRAVEL_M, around.held)]
        told["absent_points_removed"] = int((around.gone & ~around.own).sum())
        told["left_out_near_given_start"] = release_check.near_the_way(around.cloud[around.own & ~around.gone], self._panda, way_of_all)
        return {**release_check.look(around, start=start, points=points, opening=opening, holding=True, describe=self._located), **told}

    def _told_release(self, asked: dict[str, Any], result: PlanResult, plan: dict[str, Any] | None, about: _About | None = None) -> PlanResult:
        """Write the row of one check of a release, and remember what it validated."""
        result = self._under_the_options(result, "release", about)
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
        if about is not None and self._located:
            row["wall_ms"] = int(round((time.perf_counter() - about.began) * 1000.0))
        self._gated.record_event("release_check", row)
        return result

    # ------------------------------------------------------------------ the options of the motion tools (1.0.1)
    def _about(self, tool: str, arm: str, targets: list[Any], *, form: Any = None, cloud: Any = None, given: Any = None, carried: Any = None, absent: Any = None, support: Any = None) -> _About | None:
        """What the options need of a request beside its answer; None at the defaults, where nothing is read or kept of it: an
        argument is handed over as the program gave it, and what is taken from it is taken here, after the options were looked at."""
        if self._checks is None:
            return None
        about = _About(tool=tool, arm=arm, form=form, targets=targets, began=time.perf_counter())
        if self._motion is not None:
            self._motion.scene_points = None  # of the request before this one
        try:
            about.arm = self._resolve_arm(arm)
            if tool == "plan_motion":
                about.form = [*form, _points_sha256(cloud) if isinstance(cloud, PointCloud) else None]
            about.carried, about.absent, about.support = things_of(carried, "carried"), things_of(absent, "absent"), things_of(support, "support")
            about.given = None if given is None else np.asarray(given, dtype=np.float64).reshape(-1)
        except Exception:  # noqa: BLE001 - a thing that is not of the form, an arm this robot does not have: the tool tells the reason
            about.readable = False
        return about

    def _under_the_options(self, result: PlanResult, key: str, about: _About | None) -> PlanResult:
        """``result`` with what the options add to an answer. They tell and decide nothing: the status, whether the answer
        is ``ok`` and what it holds to be sent are what they were."""
        if about is None:
            return result
        verdict = dict(result.diagnostics[key])
        was = verdict["status"]
        if self._second_look and was == "validated" and about.tool != "check_release" and not about.looked:
            verdict.update(self._looked_again(about, result.trajectory))
        if self._marks_held and about.readable and not about.looked and verdict.get("kind") != "invalid_request":
            verdict.update(self._told_of_the_held(about, result))
        if self._located:
            verdict.update(self._told_more(about, verdict))
        if verdict["status"] != was:
            raise RuntimeError("an option of the motion tools tells of an answer and does not decide it")
        error = result.error
        if error is not None:
            error = ApiError(code=error.code, message=error.message, recoverable=error.recoverable, details={**dict(error.details), key: verdict})
        return dataclasses.replace(result, error=error, diagnostics={**result.diagnostics, key: verdict})

    def _looked_again(self, about: _About, trajectory: Trajectory) -> dict[str, Any]:
        """The Host's second look at a path the planner validated (`motion.path_second_look`): the look of a release's descent
        (:func:`friday_agent.release.look`) at the arm and the hand, at every control step the path is sent in. What it
        found is returned to be told beside the planner's answer, which stands."""
        try:
            if not about.readable:
                raise ValueError("the request cannot be read")
            if about.observation is None:
                about.observation = self.get_observation()
            state = about.observation.robot_state
            measured, opening = np.asarray(state.joint_positions[about.arm], dtype=np.float64), float(state.gripper_positions[about.arm])
            start = measured if about.given is None else about.given
            if self._panda is None:
                self._panda = release_check.Panda()
            around = release_check.seen_around(release_check.eyes_of(about.observation, state.base_frame), panda=self._panda, joints=measured, opening=opening, start=about.given,
                                               carried=about.carried, absent=about.absent, before=self._eyes_before(state.base_frame))
            if around is None:
                return {"second_look": {"status": "unknown", "kind": "empty_scene"}}
            found = release_check.look(around, start=start, points=np.asarray(trajectory.joint_positions, dtype=np.float64), opening=opening, describe=self._located, placed=True)
            if found["status"] == "validated":
                return {"least_gap_hand_arm_m": found["least_gap_m"], "least_gap_part": found["least_gap_part"], "least_gap_at_point": found["least_gap_at_point"]}
            left_out = release_check.left_out_by_the_planner([found["scene_point"]], self._panda, [start] if about.given is None else [start, measured], cover(about.carried))
            told = {name: value for name, value in found.items() if name not in ("status", "kind", "first_infeasible_point")}
            return {"second_look": {**told, "at_point": found.get("first_infeasible_point"), "left_out_by_planner": bool(np.any(left_out))}}
        except Exception as raised:  # noqa: BLE001 - what is told of an answer does not take the answer away
            return {"second_look": {"status": "unknown", "kind": type(raised).__name__}}

    def _told_of_the_held(self, about: _About, result: PlanResult) -> dict[str, Any]:
        """What `motion.held_undeclared: mark` adds: whether the question covers what the hand is known or seen to hold. The
        signs are the program's own declaration in a path that was sent, and where the fingers stopped."""
        try:
            if about.observation is None:
                about.observation = self.get_observation()
            state = about.observation.robot_state
            measured, opening = np.asarray(state.joint_positions[about.arm], dtype=np.float64), float(state.gripper_positions[about.arm])
            if self._panda is None:
                self._panda = release_check.Panda()
            if self._hand_is_open():
                self._sent_as_held.clear()
            now = release_check.in_the_hand(self._panda, measured if about.given is None else about.given, about.carried)
            if result.ok and now and isinstance(result.trajectory, Trajectory):
                self._declared[str(_waypoints_sha256(result.trajectory))] = now
            if about.given is not None:
                return {}
            apart = opening - float(self._commanded_gripper_positions.get(about.arm, opening)) > FINGERS_APART
            told: dict[str, Any] = {}
            if not now and (self._sent_as_held or apart):
                told.update(covers_held=False, held={"declared_before": bool(self._sent_as_held), "fingers_stopped_apart": apart, "opening": round(opening, 3)})
            if now and self._sent_as_held:
                outside = max(release_check.reach_out(sent, now) for sent in self._sent_as_held)
                if outside > NEAR_LENGTH:
                    told["carried_smaller_than_sent"] = {"outside_m": round(outside, 4)}
            if about.tool == "check_release" and now and not self._sent_as_held and not apart:
                told["nothing_held"] = True
            if about.tool != "check_release" and about.absent:
                taken = release_check.taken_as_absent(release_check.eyes_of(about.observation, state.base_frame), self._panda, measured, opening, carried=about.carried, absent=about.absent)
                if taken:
                    told["absent_at_measured_start"] = {"points": taken}
            return told
        except Exception as raised:  # noqa: BLE001 - what is told of an answer does not take the answer away
            return {"held": {"not_told": type(raised).__name__}}

    def _hand_is_open(self) -> bool:
        """Whether the hand is commanded open and measured open: it holds nothing."""
        measured = float(self.get_robot_state().gripper_positions[PRIMARY_ARM])
        return measured >= HAND_OPEN and float(self._commanded_gripper_positions.get(PRIMARY_ARM, measured)) >= HAND_OPEN

    def _eyes_before(self, frame: str) -> list[release_check.Eye] | None:
        """The cameras of the last observation with the hand open; None when the episode has none."""
        return None if self._before_the_hand_closed is None else release_check.eyes_of(self._before_the_hand_closed, frame)

    def _told_more(self, about: _About, verdict: dict[str, Any]) -> dict[str, Any]:
        """What `motion.answers: located` adds to an answer. It is told of the verdict and takes no part in it: when it
        cannot be made, the answer says so (`not_told`) and stays what it is."""
        status, kind = verdict["status"], verdict.get("kind")
        told: dict[str, Any] = {}
        if status != "validated":
            cause = cause_of(kind)
            found = status == "refused" or cause == "not_observed"
            told.update(cause=cause, by=None if not found or kind == "goal_ik" else "release_check" if about.tool == "check_release" else "second_look" if about.looked else "planner")
        if about.tool == "check_release":
            if status == "refused" and verdict.get("phase") == "opening":
                told["at_fraction"] = round((verdict["at_descent_point"] + 1) / verdict["descent_points"], 4)
            elif type(verdict.get("first_infeasible_point")) is int:
                told["at_point"] = verdict["first_infeasible_point"]
        elif type(verdict.get("first_infeasible_point")) is int:
            told.update(phase="transfer", at_point=verdict["first_infeasible_point"])
        if not about.readable or (status == "unknown" and kind == "invalid_request"):
            return told
        try:
            if about.observation is None:
                about.observation = self.get_observation()
            if about.tool != "check_release" and not about.looked:
                told.update(self._told_of_the_planner(about, verdict))
            told.update(self._told_of_the_request(about, status, told.get("cause")))
        except Exception as raised:  # noqa: BLE001 - what is told of an answer does not take the answer away
            told["not_told"] = type(raised).__name__
        return told

    def _told_of_the_planner(self, about: _About, verdict: dict[str, Any]) -> dict[str, Any]:
        """What the planner left out of its scene, and what is near where it refused: the Host's own measure."""
        state = about.observation.robot_state
        measured, opening = np.asarray(state.joint_positions[about.arm], dtype=np.float64), float(state.gripper_positions[about.arm])
        if self._panda is None:
            self._panda = release_check.Panda()
        told: dict[str, Any] = {}
        sent = None if self._motion is None else self._motion.scene_points
        if sent is not None:
            starts = [measured] if about.given is None else [about.given, measured]
            robot, thing = release_check.left_out_by_the_planner(sent, self._panda, starts, cover(about.carried))
            told["planner_left_out"] = {"robot": int(robot.sum()), "carried": int((thing & ~robot).sum()), "absent": int(verdict.get("absent_points_removed") or 0)}
        if verdict["status"] != "refused":
            return told
        kind = str(verdict.get("kind"))
        nowhere = kind.endswith(("self_collision", "cspace", "joint_limit")) or kind in ("goal_ik", "orientation_not_held")  # no point of the scene is met
        at_the_goal = about.tool == "plan_motion" and (kind.startswith("goal_") or kind in ("no_result", "plan_failed"))
        if nowhere and not (at_the_goal and kind != "goal_ik"):
            return told
        around = release_check.seen_around(release_check.eyes_of(about.observation, state.base_frame), panda=self._panda, joints=measured, opening=opening, start=about.given,
                                           carried=about.carried, absent=about.absent, before=self._eyes_before(state.base_frame))
        held_m = opening * release_check.FINGER_TRAVEL_M
        start = measured if about.given is None else about.given
        if at_the_goal:
            goal = about.targets[0]
            if isinstance(goal, Pose):
                solved = self.solve_ik(goal, start, arm=about.arm)
                goal = solved.joint_positions if solved.ok else None
            probe = None if goal is None or around is None else around.at(np.asarray(goal, dtype=np.float64), held_m)
            told["goal_probe"] = None if probe is None else {name: probe[name] for name in ("part", "gap_m", "scene_point")}
        elif around is not None and (kind.startswith("start_") or about.points is not None):
            at = verdict.get("first_infeasible_point")
            told.update(around.at(start if type(at) is not int else about.points[at], held_m))
        return told

    def _told_of_the_request(self, about: _About, status: str, cause: str | None) -> dict[str, Any]:
        """Which request this was, on which frame, and whether it was asked before. Told only: every request is answered."""
        state = about.observation.robot_state
        depth = hashlib.sha256()
        for eye in release_check.eyes_of(about.observation, state.base_frame):
            depth.update(eye.name.encode("utf-8") + np.ascontiguousarray(eye.depth_m).tobytes())
        frame = {"step": int(self._gated.steps_elapsed), "depth": depth.hexdigest()[:16]}
        start = state.joint_positions[about.arm] if about.given is None else about.given
        asked = request_of(about.tool, [about.form, about.arm, "measured" if about.given is None else "given", self._checks], joints=[start], targets=about.targets,
                           things={"carried": about.carried, "absent": about.absent, "support": about.support}, openings=[float(state.gripper_positions[about.arm]), *([] if about.opening is None else [about.opening])])
        told: dict[str, Any] = {"request_index": len(self._requests), "request_digest": asked.digest(), "frame": frame}
        for index in range(len(self._requests) - 1, -1, -1):
            other, seen, answered, why = self._requests[index]
            if answered == "unknown":
                continue
            if seen == frame and "asked_before" not in told and other.digest() == told["request_digest"]:
                told["asked_before"] = {"index": index, "status": answered, "cause": why}
            elif seen != frame and "near_same" not in told and other.near(asked):
                told["near_same"] = {"index": index, "frame": seen}
        self._requests.append((asked, frame, status, cause))
        return told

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
        """``result`` with a verdict also where upstream answered before the planner was asked. A path that no planner
        checked is no answer to a request for one that is: it is not handed on, whatever made it."""
        if result.ok and not (isinstance(result.trajectory, Trajectory) and result.trajectory.collision_aware):
            return FridayApi._no_plan(ErrorCode.PROVIDER_UNAVAILABLE, "no planner that checks collisions checked this path", "not_checked")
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

    def _told_plan(self, asked: dict[str, Any], result: PlanResult, about: _About | None = None) -> PlanResult:
        """Write the row of one request to the planner that checks collisions, and remember the trajectory it issued."""
        result = self._under_the_options(result, "motion", about)
        verdict = result.diagnostics["motion"]
        row: dict[str, Any] = {**asked, "status": verdict["status"], "kind": verdict.get("kind"), "ok": result.ok}
        for name in ("waypoints", "planned_waypoints", "step_limit_rad", "duration_s", "max_orientation_deviation_deg", "absent_points_removed", "robot_points_removed_as_seen", "start_state_feasible", "goal_state_feasible"):
            if name in verdict:
                row[name] = verdict[name]
        if about is not None:
            row.update({name: verdict[name] for name in _OPTION_ENTRIES if name in verdict})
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


def _points_sha256(cloud: PointCloud) -> str:
    return hashlib.sha256(np.ascontiguousarray(cloud.points, dtype=np.float64).tobytes()).hexdigest()[:16]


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
        if steps and digest in self._declared:
            self._sent_as_held.append(self._declared[digest])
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


def _check_motion_from(self: FridayApi, path: Any, *, arm: str = "primary", carried: list | None = None, absent: list | None = None, start_joints: Any = None, start_opening: float | None = None) -> PlanResult:
    if start_joints is None and start_opening is None:
        return FridayApi.check_motion(self, path, arm=arm, carried=carried, absent=absent)
    return self._from_a_given_start("check_motion", [_targets_of(path)], arm=arm, carried=carried, absent=absent, support=None, start_joints=start_joints, start_opening=start_opening)


def _check_release_from(self: FridayApi, descent: Any, withdrawal: Any, *, carried: list | None = None, support: list | None = None, arm: str = "primary", start_joints: Any = None, start_opening: float | None = None, absent: list | None = None) -> PlanResult:
    if start_joints is None and start_opening is None and absent is None:
        return FridayApi.check_release(self, descent, withdrawal, carried=carried, support=support, arm=arm)
    return self._from_a_given_start("check_release", [_targets_of(descent), _targets_of(withdrawal)], arm=arm, carried=carried, absent=absent, support=support, start_joints=start_joints, start_opening=start_opening)


@functools.lru_cache(maxsize=None)
def _class_under(checks: motion_options.Carried) -> type[FridayApi]:
    """:class:`FridayApi` with what the options ``checks`` change of a tool as a program sees it: its text and its arguments."""

    def told(name: str, own: Callable[..., Any], notes: list[str]) -> Callable[..., Any]:
        @functools.wraps(own)
        def tool(self: FridayApi, *args: Any, **kwargs: Any) -> Any:
            return own(self, *args, **kwargs)

        tool.__doc__ = "\n\n".join((inspect.getdoc(getattr(FridayApi, name)) or "", *notes))
        return tool

    changed = {}
    taking = {"check_motion": _check_motion_from, "check_release": _check_release_from} if motion_options.value(checks, "given_start") == "offered" else {}
    for name in ("plan_motion", "check_motion", "check_release"):
        notes = [_OPTION_NOTES[pair][name] for pair in checks if name in _OPTION_NOTES.get(pair, {})]
        if notes:
            changed[name] = told(name, taking.get(name, getattr(FridayApi, name)), notes)
    return type("FridayApi", (FridayApi,), {"__doc__": FridayApi.__doc__, "__module__": FridayApi.__module__, **changed})


def api_class(adapter: GatedLiberoAdapter) -> type[FridayApi]:
    """The API of an episode on ``adapter``: :class:`FridayApi`, with the texts of the options of the motion tools when the
    adapter has any, or the tools of framework 0.33.1 on an adapter without tracking."""
    if not getattr(adapter, "tracking", True):
        return UpstreamLoopsApi
    checks = getattr(adapter, "motion_checks", None)
    return FridayApi if checks is None else _class_under(checks)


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
