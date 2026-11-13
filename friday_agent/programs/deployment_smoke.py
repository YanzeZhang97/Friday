# Deployment smoke of the Friday host on a real scene. Written by the operator (Agent A,
# framework 0.3.0); not the work of an experimental role. It knows nothing about a task:
# it reads the robot, looks once, asks each provider once and turns one joint a little.
state = get_robot_state()
pose = state.end_effector_poses["primary"]
observation = get_observation()
segments = segment_text("agentview", "robot arm")
ik = solve_ik(pose)
target = [float(value) for value in state.joint_positions["primary"]]
target[0] = target[0] + 0.1
moved = move_to_joints(target, tolerance=0.01, max_steps=60)
context = get_task_context()
result = {
    "cameras": sorted(observation.cameras),
    "segment_ok": segments.ok,
    "segments": len(segments.segmentations),
    "ik_ok": ik.ok,
    "moved_ok": moved.ok,
    "moved_steps": moved.steps_executed,
    "steps_remaining": context.metadata["episode_steps_remaining"],
}
