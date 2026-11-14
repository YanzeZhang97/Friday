def monitor(public_observation, action_intent, public_receipt, short_term_state):
    # The operator's smoke monitor: it reads a camera frame and a feature of the host, says what it
    # read, and never asks for anything. Not the work of an experimental role and nothing about a task.
    inputs = public_observation["inputs"]
    depth = inputs["camera.agentview.depth_m"]
    focal = inputs["camera.agentview.intrinsics"][0][0]
    seen = inputs["feature.scene"]
    count = short_term_state.values.get("checks", 0) + 1
    short_term_state.values["checks"] = count
    refs = (
        "check=" + str(count),
        "depth=" + str(depth.shape[0]) + "x" + str(depth.shape[1]),
        "depth_min_m=" + str(round(float(depth.min()), 3)),
        "depth_mean_m=" + str(round(float(depth.mean()), 3)),
        "focal_px=" + str(round(float(focal), 1)),
        "candidates=" + str(len(seen["candidates"])),
        "request=" + str(seen["request_index"]),
    )
    return {
        "goal_status": "unknown",
        "progress_status": "unknown",
        "deviation_events": (),
        "evidence_refs": refs,
        "request": "continue",
    }
