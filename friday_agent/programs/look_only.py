# Operator's look-only program for the first record of a task (Agent B, framework 0.12.0); not the work of an
# experimental role. It knows nothing of a task and attempts nothing of one: it reads the robot, looks once and
# keeps the arm where it is for a few control steps (one joint a hair out and back), so that frames of the start
# are on record for whoever is handed that record.
state = get_robot_state()
start = [float(value) for value in state.joint_positions["primary"]]
observation = get_observation()
target = [float(value) for value in start]
target[0] = target[0] + 0.01
out = move_to_joints(target, tolerance=0.002, max_steps=20)
back = move_to_joints(start, tolerance=0.002, max_steps=20)
context = get_task_context()
result = {
    "cameras": sorted(observation.cameras),
    "out_steps": out.steps_executed,
    "back_steps": back.steps_executed,
    "steps_remaining": context.metadata["episode_steps_remaining"],
}
