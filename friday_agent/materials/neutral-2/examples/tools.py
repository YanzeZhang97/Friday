# Examples of the public tools: one function for each family of tools, written by the operator from api.md.
# A function shows how the tools of its family are called and how what they answer is read, and nothing else.
# `camera` is "agentview" or "robot0_eye_in_hand"; `words` is a text that names what is looked for.


def robot_and_episode():
    # get_robot_state(): the arm as measured at the last control step. It sends no control step.
    state = get_robot_state()
    pose = state.end_effector_poses["primary"]
    told = {
        "frame": state.base_frame,
        "hand_position": [float(v) for v in pose.position],
        "hand_orientation": [float(v) for v in pose.quaternion_wxyz],
        "joints": [float(v) for v in state.joint_positions["primary"]],
        "gripper": float(state.gripper_positions["primary"]),
    }
    # frame: the frame of the poses. hand_position: x, y, z in metres. hand_orientation: w, x, y, z.
    # joints: 7 angles in radians. gripper: a reading, 0.0 with the fingers together and 1.0 fully open.
    # get_task_context(): the instruction of the episode and its budget of control steps.
    context = get_task_context()
    told["instruction"] = context.language
    told["steps_left"] = int(context.metadata["episode_steps_remaining"])
    told["steps_used"] = int(context.metadata["episode_steps_used"])
    return told


def camera_frame(camera):
    # get_observation(camera): what one camera shows now. Without an argument it returns every camera.
    observation = get_observation(camera)
    frame = observation.cameras[camera]
    depth = frame.depth_m
    # depth: rows x columns, metres, 0 where the camera has no depth. frame.rgb: rows x columns x 3, 0 to 255.
    # frame.intrinsics: the 3 x 3 camera matrix. frame.camera_pose: the camera's pose in the base frame.
    return {
        "rows": int(depth.shape[0]),
        "columns": int(depth.shape[1]),
        "colour_shape": [int(v) for v in frame.rgb.shape],
        "pixels_with_depth": int((depth > 0).sum()),
        "focal_length_px": float(frame.intrinsics[0][0]),
        "camera_position": [float(v) for v in frame.camera_pose.position],
    }


def regions_named(camera, words):
    # segment_text(camera, words): the regions of the camera's image that the words may name.
    found = segment_text(camera, words)
    if not found.ok:
        # No answer, for instance because the service did not reply. That is not "nothing is there".
        return {"answered": False, "why": found.error.code.value, "regions": []}
    regions = []
    for region in found.segmentations:
        box = None
        if region.box_xyxy is not None:
            box = [float(v) for v in region.box_xyxy]
        regions.append({"score": float(region.score), "box": box, "pixels": int(region.mask.sum())})
    # box: x_min, y_min, x_max, y_max in pixels, x to the right and y down. region.mask: True where the region is.
    # An answer with no region is an answer too. A score says how well a region fits the words for the segmenter;
    # which region, if any, is the thing that is meant is for the code that asked to judge.
    return {"answered": True, "regions": regions}


def points_under(region, camera):
    # mask_to_point_cloud(mask, camera): the depth points under a mask, in the base frame, metres. The mask is a
    # region as segment_text gives it, or an array of True and False of the size of the image.
    cloud = mask_to_point_cloud(region, camera)
    told = {"points": len(cloud.points), "frame": cloud.frame}
    if told["points"] < 4:
        return told
    heights = [float(point[2]) for point in cloud.points]
    told["lowest"] = min(heights)
    told["highest"] = max(heights)
    # estimate_geometry(cloud): a box around the points, turned to fit them; api.md says how its axes are ordered.
    # It raises when the points do not span a volume.
    try:
        box = estimate_geometry(cloud)
        told["box_centre"] = [float(v) for v in box.pose.position]
        told["box_sides"] = [float(v) for v in box.extents]
    except Exception as error:
        told["box_said"] = str(error)
    # crop_point_cloud(cloud, lower, upper): the points inside a box given by two corners (x, y, z), every
    # coordinate of the lower corner below that of the upper. It raises when no point is inside.
    middle = (told["lowest"] + told["highest"]) / 2.0
    try:
        upper_half = crop_point_cloud(cloud, (-10.0, -10.0, middle), (10.0, 10.0, told["highest"] + 0.001))
        told["points_in_the_upper_half"] = len(upper_half.points)
    except Exception as error:
        told["crop_said"] = str(error)
    return told


def joints_for(position, orientation):
    # solve_ik(pose, seed_joints): joint positions that put the hand at a pose. Nothing moves, and nothing is
    # checked against the scene. seed_joints is where the solver starts from and may be left out.
    state = get_robot_state()
    pose = Pose(tuple(position), tuple(orientation), state.base_frame)
    answer = solve_ik(pose, state.joint_positions["primary"])
    if not answer.ok:
        return {"found": False, "why": answer.error.code.value}
    return {"found": True, "joints": [float(v) for v in answer.joint_positions]}


def how_it_ended(result):
    # What every tool that sends control steps answers: an ExecutionResult. A status and an error code compare
    # equal to their words as api.md writes them (result.status == "success"); `.value` is the word itself.
    told = {
        "ok": bool(result.ok),
        "status": result.status.value,
        "steps_sent": int(result.steps_executed),
        "episode_over": bool(result.truncated),
        "cancelled": False,
    }
    if result.ok:
        return told
    told["error"] = result.error.code.value
    if result.truncated:
        # The episode ended before or during the call. No further control step is sent in this episode.
        told["reason"] = str(result.error.details.get("reason"))
    elif result.error.code == "cancelled":
        # A monitor cancelled this action, and a new action may follow. The mapping says what the monitor asked
        # for and what it said it saw.
        told["cancelled"] = True
        told["monitor_request"] = str(result.error.details.get("monitor_request"))[:300]
    return told


def turn_one_joint(index, by):
    # move_to_joints(target, tolerance, max_steps): one action that moves the arm toward 7 joint positions. It
    # returns when every joint is within the tolerance (radians) or max_steps control steps were sent.
    target = [float(v) for v in get_robot_state().joint_positions["primary"]]
    target[index] = target[index] + by
    return how_it_ended(move_to_joints(target, tolerance=0.01, max_steps=120))


def move_hand_to(position, orientation):
    # move_to_pose(pose, tolerance, max_steps): the same toward a pose of the hand (tolerance in metres).
    # Nothing is checked against the scene on the way.
    frame = get_robot_state().base_frame
    return how_it_ended(move_to_pose(Pose(tuple(position), tuple(orientation), frame), tolerance=0.01, max_steps=120))


def checked_path_to(position, orientation, send):
    # plan_motion with the planner that checks collisions searches a path from where the arm is to a pose of
    # the hand, against what the cameras show now. Nothing moves.
    frame = get_robot_state().base_frame
    goal = Pose(tuple(position), tuple(orientation), frame)
    answer = plan_motion(goal, strategy=MotionStrategy(pose_planner="curobo-integrated"))
    verdict = answer.diagnostics["motion"]
    told = {"status": str(verdict["status"]), "kind": verdict.get("kind")}
    # The verdict is there also when answer.ok is False.
    # "validated": a path was found, and answer.trajectory holds it.
    # "refused": the planner answered that it has no path; "kind" says which check failed.
    # "unknown": there is no answer about the motion ("kind": timeout, unavailable, ...). Nothing was found out.
    if told["status"] == "validated" and answer.ok:
        told["control_steps"] = verdict.get("waypoints")
        if send:
            # execute_trajectory(trajectory): one action. A path this planner issued is sent at most once.
            told["sent"] = how_it_ended(execute_trajectory(answer.trajectory))
    return told


def is_way_free(targets):
    # check_motion(path): is every point of a path you propose free? It searches nothing, and nothing moves.
    # path: one target or a list of at most 8, each a Pose of the hand or 7 joint positions, passed in order
    # from where the arm is now.
    answer = check_motion(targets)
    verdict = answer.diagnostics["motion"]
    told = {"status": str(verdict["status"]), "kind": verdict.get("kind")}
    if told["status"] == "validated":
        # answer.trajectory is sent with execute_trajectory like a planned path: at most once, and from where
        # the arm was when it was checked.
        told["control_steps"] = verdict.get("waypoints")
        told["hand_off_the_line_m"] = verdict.get("max_line_deviation_m")
        told["hand_turned_deg"] = verdict.get("max_orientation_deviation_deg")
    elif told["status"] == "refused":
        # at_fraction: how far along the path its first point that is not free lies, 0 to 1.
        told["first_point_not_free_at"] = verdict.get("at_fraction")
    return told


def open_and_close():
    # open_gripper() and close_gripper(): one action each. The gripper has these two openings only.
    opened = how_it_ended(open_gripper())
    reading_open = float(get_robot_state().gripper_positions["primary"])
    closed = how_it_ended(close_gripper())
    reading_closed = float(get_robot_state().gripper_positions["primary"])
    # A reading is where the fingers are, not what was commanded (api.md, get_robot_state).
    return {"opened": opened, "reading_open": reading_open, "closed": closed, "reading_closed": reading_closed}
