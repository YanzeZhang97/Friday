# A recorder for what the program wants to read back from its own runs, and a default `conclude` that returns it.
# The record is the program's own; the planner keeps what `conclude` returns as the model's account, cut to the
# length the planner keeps of a text, and decides nothing by it.

KIT_NOTES = {"entries": [], "dropped": 0}
KIT_NOTES_LIMIT = 200


def kit_note(name, value):
    """Keep `value` under `name` (in the order of the calls; after KIT_NOTES_LIMIT entries the rest is counted, not kept)."""
    if len(KIT_NOTES["entries"]) >= KIT_NOTES_LIMIT:
        KIT_NOTES["dropped"] = KIT_NOTES["dropped"] + 1
        return False
    KIT_NOTES["entries"].append([str(name), value])
    return True


def kit_notes():
    """What `kit_note` kept: {"entries": [[name, value], ...], "dropped": how many were not kept}."""
    return {"entries": list(KIT_NOTES["entries"]), "dropped": KIT_NOTES["dropped"]}


def kit_conclude(facts, history, end):
    """A `conclude` that judges nothing: the task is `unknown`, and the evidence is the notes `kit_note` kept."""
    return {"task": "unknown", "requirements": [], "revision_request": None, "evidence": kit_notes()}
