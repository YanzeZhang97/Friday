def monitor(public_observation, action_intent, public_receipt, short_term_state):
    # Called on every `check_schedule.every_n_steps`-th control step of an action of the program. It is given
    # the inputs its declaration names and judges from them. This one reads an input and judges nothing.
    joints = public_observation["inputs"]["robot.joint_positions"]
    count = short_term_state.values.get("checks", 0) + 1
    short_term_state.values["checks"] = count
    return {
        "goal_status": "unknown",
        "progress_status": "unknown",
        "deviation_events": (),
        "evidence_refs": ("check=" + str(count), "first_joint_rad=" + str(round(float(joints[0]), 3))),
        "request": "continue",
    }
