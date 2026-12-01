# The part of a task: functions and constants only. No tool is called while this file is loaded.
# skill_guide.md says when the planner calls each function and which tools it may call there (sections 1 to 6).


def observe(previous, focus):
    # The facts of the scene, as this code can tell them from the public observations. A fact that was not
    # observed in this episode is None.
    state = get_robot_state()
    hand = [float(v) for v in state.end_effector_poses["primary"].position]
    return {
        "hand": {"value": hand, "evidence": "the position of the hand as measured"},
        "done": None,
    }


def goal_reached(facts):
    # The goal of the task judged from the facts: "holds", "fails" or "unknown".
    done = facts.get("done")
    if done is None:
        return {"status": "unknown", "evidence": "nothing observed says whether the task is done"}
    return {"status": "holds" if done else "fails", "evidence": "done=" + str(done)}
