# The part of a task: functions and constants only. No tool is called while this file is loaded.
# skill_guide.md says when the planner calls each function and which tools it may call there (sections 1 to 6).
# `act` and `changed` are placeholders: `act` for whatever the task needs done, `changed` for what its instruction
# asks to hold at the end.


def observe(previous, focus):
    # OBSERVATION. The facts of the scene, as this code can tell them from the public observations of this
    # episode. A fact that was not observed in this episode is None.
    state = get_robot_state()
    hand = [float(v) for v in state.end_effector_poses["primary"].position]
    return {
        "hand": {"value": hand, "evidence": "the position of the hand as measured"},
        "changed": None,
    }


def goal_reached(facts):
    # The goal of the task judged from the facts: "holds", "fails" or "unknown".
    changed = facts.get("changed")
    if changed is None:
        return {"status": "unknown", "evidence": "nothing observed says whether the task is done"}
    return {"status": "holds" if changed else "fails", "evidence": "changed=" + str(changed)}


def act_candidates(facts, limit, history):
    # The ways the skill can be bound in this episode, best first, at most `limit`: which observed thing fills
    # each role, and which numbers and choices the execution will use. This one binds nothing.
    return [{"roles": {}, "parameters": {}, "evidence": "nothing is chosen by this skeleton"}]


def act_ready(facts, binding):
    # PRECONDITION. What has to hold before the skill is tried with this binding, judged from the facts:
    # "holds", "fails" or "unknown". "unknown" whenever the facts do not let it be told.
    if facts.get("hand") is None:
        return {"status": "unknown", "evidence": "the hand was not observed"}
    return {"status": "holds", "evidence": "the hand was observed"}


def act_predict(facts, binding):
    # PREDICTED EFFECT. The facts the skill is expected to leave when it works: what the goal and the conditions
    # of other skills read. A search assumes them; after the skill ran they are compared with what is observed.
    return {"changed": True}


def act_execute(facts, binding):
    # EXECUTION. The one place where the tools that send control steps may be called. This one sends none.
    return {"status": "failed", "evidence": "this skeleton does nothing"}


def act_completion(before, after, binding):
    # CHECK. After the skill ran: whether its effect is observed, from the facts before and after it.
    changed = after.get("changed")
    if changed is None:
        return {"status": "unknown", "evidence": "nothing observed says whether the effect is there"}
    return {"status": "holds" if changed else "fails", "evidence": "changed=" + str(changed)}


def act_deviation(before, after, binding):
    # CHECK. After the skill ran: everything that changed and should not have, each with its evidence. An empty
    # list when nothing did. This one compares nothing.
    return []
