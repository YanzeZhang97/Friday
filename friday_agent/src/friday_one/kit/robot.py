# Where the arm is, as measured: readings of `get_robot_state` and `get_task_context`. No control step is sent.


def kit_joints(arm="primary"):
    """The measured joint positions of the arm, radians, as a list."""
    return kit_vec(get_robot_state().joint_positions[arm])


def kit_hand(arm="primary"):
    """The measured pose of the end effector as parts, in the frame of the robot's base."""
    return kit_parts(get_robot_state().end_effector_poses[arm])


def kit_gripper(arm="primary"):
    """The measured opening of the gripper: 0.0 the fingers together, 1.0 fully open (a reading, not the command)."""
    return float(get_robot_state().gripper_positions[arm])


def kit_base_frame():
    """The name of the frame the robot's poses are given in."""
    return get_robot_state().base_frame


def kit_steps_left():
    """The control steps of the episode not yet used, from `get_task_context`; None when it does not say."""
    try:
        return int(get_task_context().metadata["episode_steps_remaining"])
    except Exception:
        return None
