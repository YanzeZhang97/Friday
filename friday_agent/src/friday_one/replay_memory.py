"""What the planner of an episode had kept from its executed steps beside their history, put back into a planner.

Read by the two replays of a search, :mod:`friday_one.plan_replay_inside` and :mod:`friday_one.curation.replay_inside`. Each is started in the
sandbox as a text of its own and can import nothing of this package: the text of this file stands before theirs
(:func:`friday_one.plan_replay.inside`), so it imports nothing either.
"""


def remember(made, memory):
    """``made``: a planner as it is before its first search; ``memory``: :func:`friday_one.plan_replay.memory_of`. The first two things a step of
    a failed sequence says are its skill and its key; what more it says is not read."""
    made.failed = {tuple((step[0], step[1]) for step in plan) for plan in memory["failed"]}
    made.failed_skill = memory["failed_skill"]
    made.in_episode = {skill: list(count) for skill, count in memory["in_episode"].items()}
    if made.evidence is not None:
        for skill, binding, did in memory["episode_steps"]:
            made.episode_steps.setdefault(skill, []).append((binding, did))
        for skill, binding in memory["episode_failed"]:
            made.episode_failed.setdefault(skill, []).append(binding)
    if "validations" in made.counters:
        made.counters["validations"] = memory["validations"]
