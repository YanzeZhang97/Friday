# The forms the planner reads from the functions of a skill model, written once: a judgement of a condition, a goal
# or a check (`holds`, `fails`, `unknown`), a fact with its evidence, and how a step's execution ended (`done`,
# `failed`, `cancelled`). They judge nothing themselves.


def kit_holds(evidence):
    """A judgement that holds, with its evidence (a text)."""
    return {"status": "holds", "evidence": str(evidence)}


def kit_fails(evidence):
    """A judgement that fails, with its evidence."""
    return {"status": "fails", "evidence": str(evidence)}


def kit_unknown(evidence):
    """A judgement that cannot be made, with why."""
    return {"status": "unknown", "evidence": str(evidence)}


def kit_judged(flag, evidence):
    """True gives `holds`, False `fails`, None `unknown`; with the evidence."""
    if flag is None:
        return kit_unknown(evidence)
    return kit_holds(evidence) if flag else kit_fails(evidence)


def kit_fact(value, evidence):
    """A fact for `observe` to return: its value and how it was observed. A value of None is a fact not observed."""
    return {"value": value, "evidence": str(evidence)}


def kit_done(evidence):
    """An execution that went through."""
    return {"status": "done", "evidence": str(evidence)}


def kit_failed(evidence):
    """An execution that failed."""
    return {"status": "failed", "evidence": str(evidence)}


def kit_cancelled(reason, evidence):
    """An execution the monitor cancelled; `reason` is the one the skill's `on_cancel` names."""
    return {"status": "cancelled", "reason": str(reason), "evidence": str(evidence)}


def kit_execution(ended, cancel_reason, evidence):
    """How an execution ended, from a `kit_ended` mapping: `cancelled` (with `cancel_reason`) when a monitor cancelled the call, `done` when it was ok, else `failed`."""
    told = str(evidence) + " (code " + str(ended.get("code")) + ", reason " + str(ended.get("reason")) + ")"
    if ended.get("cancelled"):
        return kit_cancelled(cancel_reason, told)
    if ended.get("ok"):
        return kit_done(str(evidence))
    return kit_failed(told)
