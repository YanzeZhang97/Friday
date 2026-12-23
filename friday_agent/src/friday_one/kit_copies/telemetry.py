# A recorder for what the program wants to read back from its own runs, and a default `conclude` that returns it.
# The record is the program's own; the planner keeps what `conclude` returns as the model's account, cut to the
# length the planner keeps of a text, and decides nothing by it. A note is a copy, and what is read back is a copy:
# nothing the program changes later changes a note, and nothing but `kit_note` writes one.

KIT_NOTES = {"entries": [], "dropped": 0}
KIT_NOTES_LIMIT = 200


def kit_plain(value, depth=0):
    """A copy of `value` that shares nothing with it: numbers, texts, lists, tuples and dictionaries; anything else, and what is nested deeper than 8 levels, as its text."""
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    match value:
        case {**items} if depth < 8:  # a dictionary, and a read-only one as a tool gives it
            return {kit_plain(key, 8): kit_plain(item, depth + 1) for key, item in items.items()}
    if depth < 8 and isinstance(value, list):
        return [kit_plain(item, depth + 1) for item in value]
    if depth < 8 and isinstance(value, tuple):
        return tuple([kit_plain(item, depth + 1) for item in value])
    return str(value)


def kit_note(name, value):
    """Keep a copy of `value` under `name` (in the order of the calls; after KIT_NOTES_LIMIT entries the rest is counted, not kept). It returns nothing."""
    kept = [str(name), kit_plain(value)]
    if len(KIT_NOTES["entries"]) >= KIT_NOTES_LIMIT:
        KIT_NOTES["dropped"] = KIT_NOTES["dropped"] + 1
    else:
        KIT_NOTES["entries"].append(kept)


def kit_notes():
    """A copy of what `kit_note` kept: {"entries": [[name, value], ...], "dropped": how many were not kept}."""
    return {"entries": [[name, kit_plain(value)] for name, value in KIT_NOTES["entries"]], "dropped": KIT_NOTES["dropped"]}


def kit_conclude(facts, history, end):
    """A `conclude` that judges nothing: the task is `unknown`, and the evidence is the notes `kit_note` kept."""
    return {"task": "unknown", "requirements": [], "revision_request": None, "evidence": kit_notes()}
