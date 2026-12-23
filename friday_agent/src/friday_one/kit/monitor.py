def monitor(public_observation, action_intent, public_receipt, short_term_state):
    """A skeleton of the interface, not a monitor: `check` refuses it handed over unchanged. Write your own in
    /work/out/monitor.py, with its declaration in /work/out/monitor_spec.json (`doc monitor`)."""
    # Read the inputs your declaration names: public_observation["inputs"][<input name>].
    # Keep what you need between calls in short_term_state.window or short_term_state.values (attributes, not keys).
    # Judge the goal and the progress, report deviations, and ask for what should follow.
    return {
        "goal_status": "unknown",
        "progress_status": "unknown",
        "deviation_events": (),
        "evidence_refs": (),
        "request": "continue",
    }
