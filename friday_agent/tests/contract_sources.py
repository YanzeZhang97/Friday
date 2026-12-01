"""Program and monitor texts of the contract tests.

They are what an offline role would hand over: plain source text, run through
the run entry and loaded through the monitor loader. The fake environment
follows a joint path at 0.005 rad per control step (the pace of a path that
is sent, framework 0.34.0), so 0.04 rad is eight steps and 0.2 rad is forty.
Before that version the servo of the fake arm took 0.0125 rad a step and the
same programs asked 0.1 and 0.5 rad.
"""

MOVE = """
state = get_robot_state()
target = list(state.joint_positions["primary"])
target[0] = target[0] + 0.04
moved = move_to_joints(target)
print("moved", moved.ok)
result = {"moved": moved.ok, "steps": moved.steps_executed}
"""

# Supported after ``min_frames`` judged frames with the first joint at or beyond ``angle_rad``.
PROGRESS_MONITOR = """
def monitor(public_observation, action_intent, public_receipt, short_term_state):
    wanted = public_observation["parameters"]["window_and_conditions"]
    angle = float(public_observation["inputs"]["robot.joint_positions"][0])
    frames = short_term_state.values.get("frames", 0) + (1 if angle >= wanted["angle_rad"] else 0)
    short_term_state.values["frames"] = frames
    reached = frames >= wanted["min_frames"]
    return {
        "goal_status": "supported" if reached else "not_supported",
        "progress_status": "opening",
        "deviation_events": (),
        "evidence_refs": (),
        "request": "declare_done" if reached else "continue",
    }
"""

# Says that the task is done whenever it is asked.
ALWAYS_DONE_MONITOR = """
def monitor(public_observation, action_intent, public_receipt, short_term_state):
    return {
        "goal_status": "supported",
        "progress_status": "opening",
        "deviation_events": (),
        "evidence_refs": (),
        "request": "declare_done",
    }
"""

# Asks for the declared recovery on the ``at_step``-th judged step of the watched action.
STEP_ANOMALY_MONITOR = """
def monitor(public_observation, action_intent, public_receipt, short_term_state):
    wanted = public_observation["parameters"]["window_and_conditions"]
    watched = action_intent["action"] == wanted["action"]
    seen = short_term_state.values.get("seen", 0) + (1 if watched else 0)
    short_term_state.values["seen"] = seen
    output = {
        "goal_status": "not_supported",
        "progress_status": "opening",
        "deviation_events": (),
        "evidence_refs": (),
        "request": "continue",
    }
    if watched and seen == wanted["at_step"]:
        output["progress_status"] = "no_significant_motion"
        output["deviation_events"] = ("stalled",)
        output["request"] = "recover"
        output["recovery"] = "stalled"
    return output
"""

_HEAD = """
state = get_robot_state()
home = list(state.joint_positions["primary"])
away = list(home)
away[0] = away[0] + 0.04

def told(outcome):
    error = outcome.error
    details = dict(error.details) if error is not None else {}
    return {
        "ok": outcome.ok,
        "steps": outcome.steps_executed,
        "truncated": outcome.truncated,
        "code": error.code.value if error is not None else None,
        "reason": details.get("reason"),
        "asked": dict(details.get("monitor_request", {})),
    }
"""

# One long action per kind of control loop; ``long`` is its result.
_LONG_ACTIONS = {
    "execute_trajectory": """
points = []
for k in range(8):
    point = list(home)
    point[0] = home[0] + 0.005 * (k + 1)
    points.append(point)
long = execute_trajectory(
    Trajectory(
        joint_positions=points,
        dt_s=0.05,
        joint_names=tuple(state.joint_names["primary"]),
        planner="program",
        collision_aware=False,
        expected_start=state,
        embodiment="libero",
    )
)
""",
    "move_to_joints": """
long = move_to_joints(away)
""",
    "close_gripper": """
long = close_gripper()
""",
    "go_home": """
first = move_to_joints(away)
long = go_home()
""",
}
# Control steps sent before the long action starts, and the new action tried after it failed.
STEPS_BEFORE = {"execute_trajectory": 0, "move_to_joints": 0, "close_gripper": 0, "go_home": 8}
# The recovery is always another tool than the long action, so that the public record tells them apart.
_RECOVERIES = {
    "execute_trajectory": "move_to_joints(home)",
    "move_to_joints": "go_home()",
    "close_gripper": "open_gripper()",
    "go_home": "move_to_joints(home)",
}
RECOVERY_ACTIONS = {
    "execute_trajectory": "move_to_joints",
    "move_to_joints": "go_home",
    "close_gripper": "open_gripper",
    "go_home": "move_to_joints",
}
LONG_ACTIONS = tuple(_LONG_ACTIONS)

_TAIL = """
recovery = None
if not long.ok:
    recovery = {recovery}
result = {{
    "long": told(long),
    "last_time": long.final_observation.timestamp_s,
    "recovery": None if recovery is None else told(recovery),
}}
"""


def long_action_program(kind: str) -> str:
    """Start the long action of that kind; when it does not succeed, try the recovery as a new action."""
    return _HEAD + _LONG_ACTIONS[kind] + _TAIL.format(recovery=_RECOVERIES[kind])


# Several tools, a branch on a result, a loop that stops when a result says that the
# episode is over, and a call that fails for a reason of its own.
BRANCHING = """
state = get_robot_state()
home = list(state.joint_positions["primary"])
away = list(home)
away[0] = away[0] + 0.04
log = []
moved = move_to_joints(away)
log.append(("move", moved.ok, moved.steps_executed, moved.terminated, moved.truncated))
if moved.ok:
    closed = close_gripper()
    log.append(("close", closed.ok, closed.steps_executed, closed.terminated, closed.truncated))
for k in range(3):
    command = ArmCommand(mode="joint_position", target=away, gripper_position=None, embodiment="libero")
    one = step(RobotAction(arms={"primary": command}))
    log.append(("step", one.ok, one.terminated, one.truncated))
    if one.terminated or one.truncated:
        break
bad = move_to_joints([0.0])
log.append(("bad", bad.ok, bad.error.code.value if bad.error is not None else None))
back = go_home()
log.append(("home", back.ok, back.steps_executed, back.terminated, back.truncated))
context = get_task_context()
print("used", context.metadata["episode_steps_used"])
result = {"log": log, "used": context.metadata["episode_steps_used"]}
"""
