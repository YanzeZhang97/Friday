# Checked motion: a path is checked by the planner that checks collisions and is sent only when the check validated
# it. Each function sends at most one path and returns what the check said and how the sending ended. Where the arm
# goes, with what, and what comes before or after are the caller's.


def kit_send(result, part="motion"):
    """Send the trajectory of a `PlanResult` once, only if its verdict (`diagnostics[part]`) is `validated`.

    Returns {"sent", "check": kit_verdict(...), "ended": kit_ended(...) of the sending or None}. Nothing is sent
    for a refused or unknown verdict, and `ended` is then None. Sending a path no check validated (an `unknown`
    verdict asked again, or `execute_trajectory` called directly) is the program's own call, outside this function.
    """
    verdict = kit_verdict(result, part)
    told = {"sent": False, "check": verdict, "ended": None}
    if verdict["status"] != "validated":
        return told
    try:
        trajectory = result.trajectory
    except Exception:
        trajectory = None
    if trajectory is None:
        return told
    told["ended"] = kit_ended(execute_trajectory(trajectory))
    told["sent"] = True
    return told


def kit_checked_path(path, carried=None, absent=None, arm="primary"):
    """`check_motion` on `path` (one target or a list of at most 8: `Pose` or 7 joint positions), then `kit_send`."""
    return kit_send(check_motion(path, arm=arm, carried=carried, absent=absent), "motion")


def kit_planned_path(goal, strategy, carried=None, absent=None, hold_orientation=False, arm="primary"):
    """`plan_motion` to `goal` with the caller's `strategy` (a `MotionStrategy`), then `kit_send`."""
    planned = plan_motion(goal, arm=arm, strategy=strategy, carried=carried, absent=absent, hold_orientation=hold_orientation)
    return kit_send(planned, "motion")


def kit_line_path(start, end, pieces):
    """The poses of a straight line of the hand from parts `start` to parts `end`, as `Pose` targets for `check_motion`.

    The line is cut into `pieces` (1 to 8) and the start itself is left out: the path begins where the arm is.
    """
    if int(pieces) < 1 or int(pieces) > 8:
        raise ValueError("check_motion takes 1 to 8 targets")
    return [kit_pose_of(parts) for parts in kit_line(start, end, pieces)[1:]]
