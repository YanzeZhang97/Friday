"""What the Host itself changed in the scene while a run went on: read from the Host's summary of the run, for the sentences the
Actor reads under the option ``proposer.revision_account`` ``full``.

A trial may ask the Host for one change during the episode (``cycle_five.DURING_FORMS``). The change comes when its moment comes,
in a trial, a retest or a practice run from the trial's scene; no program is told of it. Told here: whether it came, of which
of the two kinds it was, how far the thing went and after which step. Not told: which thing, which moment was asked for, or any
word of the Proposer.

What the change itself did is read from the evidence of contact the evaluator keeps of a run (:func:`aftermath`): no simulator is
asked again. A slip is set down below where the thing was, at the height and turn it had at the start, and the Host looks at
nothing that lies there: the thing can be set into a fixture, which pushes it out, over an edge, or where the task's goal then
holds. None of this is the program's doing. :func:`near` reads how close the motion of a run came to the moment of a change."""

from __future__ import annotations

import json
import math
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from friday_agent.perturbation import REST_SPEED_M_S, STANDING_TOLERANCE_M
from friday_one import proposer_texts as texts

EVIDENCE_FILE = "contact_evidence.v2.npz"  # friday_agent.contact_evidence_v2, written with the verdict of a run
TAKEN_OUT_OF_THE_HAND = "carried_object_set_down"  # friday_agent.perturbation: the one kind that acts on a thing the hand carries


def _summary(run: Any) -> Mapping[str, Any]:
    summary = getattr(run, "summary", None)
    if not isinstance(summary, Mapping):
        path = Path(str(getattr(run, "host_dir", "") or "")) / "summary.json"
        try:
            summary = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None
        except ValueError:
            summary = None
    return summary if isinstance(summary, Mapping) else {}


def _record(run: Any) -> Mapping[str, Any] | None:
    record = _summary(run).get("perturbation")
    return record if isinstance(record, Mapping) else None


def made(run: Any) -> bool | None:
    """Whether the change the scene of ``run`` asks for was made in it; None: no change was asked for, or the Host's summary is not there."""
    record = _record(run)
    return None if record is None else record.get("applied") is not None


def _error(run: Any) -> str | None:
    """The error with which the Host's attempt to make the change of ``run`` ended; None when it made it, did not try, or no summary says."""
    record, said = _record(run) or {}, str(_summary(run).get("registered_change") or "")
    error = record.get("error") or (said.partition(":")[2] if said.startswith("failed:") else None)
    return None if record.get("applied") is not None or not error else str(error)


def failed(run: Any) -> dict[str, Any] | None:
    """The Host tried to make the change the scene of ``run`` asks for, and failed (``registered_change`` of its summary: ``failed:<error>``):
    ``{"error", "scene_unchanged"}``; None when it made it, did not try, or no summary says. ``scene_unchanged``: whether its record shows
    that nothing was moved by the attempt (:func:`_left_as_it_was`); the change is written in parts, and can fail between two."""
    error = _error(run)
    return None if error is None else {"error": error, "scene_unchanged": _left_as_it_was(run)}


def _touches(thing: Mapping[str, Any], other: Any, at: int) -> bool:
    """Whether ``thing`` was in contact with ``other`` (a thing, a fixture or the table) at sample ``at``."""
    return any(int(begin) <= at <= int(last) and other in others for begin, last, others in thing.get("touching", ()))


def _when_gone(places: Any, first: int, last: int) -> int | None:
    """The first sample up to ``last`` at which what was at ``places[first]`` was away from there by more than the tolerance of a standing thing."""
    there = [float(value) for value in places[first]]
    return next((at for at in range(first, last + 1) if math.dist(there, [float(value) for value in places[at]]) > STANDING_TOLERANCE_M), None)


def _reached(things: Mapping[str, Mapping[str, Any]], begun: Mapping[str, int], late: Mapping[tuple[str, str], int] | None = None) -> dict[str, int]:
    """The first sample at which something that acts on the things of ``begun``, each from its sample on, had reached a thing: by contact,
    from thing to thing, in the same sample or a later one. Not through a fixture or the table: what is set down there does not
    move what stands beside it. ``late``: contacts, from the one thing to the other, that pass nothing on before a sample."""
    contacts = [(max(int(first), (late or {}).get((one, other), 0)), int(last), one, other)
                for one, thing in things.items() for first, last, others in thing.get("touching", ()) for other in others if other in things]
    when, went_on = dict(begun), True
    while went_on:
        went_on = False
        for first, last, one, other in contacts:
            at = max(first, when.get(one, last + 1))
            if at <= last and at < when.get(other, at + 1):
                when[other], went_on = at, True
    return when


def _by_the_robot(evidence: Mapping[str, Any], first: int, change: Mapping[str, int]) -> tuple[dict[str, int], dict[str, dict[int, float]]]:
    """When what the robot did from sample ``first`` on had reached a thing (:func:`_reached`). It begins with what the robot touches, which is on
    record for every thing, and with a thing a fixture came to: the robot's contact with a fixture is on no record, but a fixture does
    not move by itself (a drawer that is opened pushes a plate). It came to a thing that had stood where it was until then, and that
    it does not bear.

    A contact the change itself made is not the robot's, and it made every one that a thing it moved has in its own sample: there the
    Host set it. Through such a contact with the hand, or with what the robot had reached by then, the thing is reached once the
    hand, or that other thing, has gone from where it was, or the hand has closed on the thing. Second: how far that was, by thing
    and sample, while the two touched (a thing that is pushed goes as far as what pushes it, and not by itself)."""
    things, begun, late, pushed, end = evidence["things"], {}, {}, {}, len(evidence["goal"])

    def pushes(name: str, places: Any, touch: Iterable[int]) -> int:
        """The first sample of ``touch`` at which what is at ``places`` had gone from where it was when the thing was set against it."""
        there, came = [float(value) for value in places[change[name]]], pushed.setdefault(name, {})
        for at in touch:
            came[at] = max(came.get(at, 0.0), math.dist(there, [float(value) for value in places[at]]))
            if came[at] > STANDING_TOLERANCE_M:
                return at
        return end

    for name, thing in things.items():
        touch = [at for at in range(first, end) if thing["touched"][at] or thing["grasped"][at]]
        found = touch[:1]
        if found == [change.get(name)] and "hand_pos" in evidence:
            taken = next((at for at in touch if thing["grasped"][at]), end)
            found = [at for at in (min(taken, pushes(name, evidence["hand_pos"], [at for at in touch if at < taken])),) if at < end]
        for fixture in evidence.get("fixtures", ()):
            at = min((max(first, int(begin)) for begin, last, others in thing.get("touching", ()) if fixture in others and int(last) >= first), default=first)
            if at > first and evidence["bodies"].get(str(int(thing["supporter"][at]))) != fixture and _when_gone(thing["pos"], first, at - 1) is None:
                found.append(at)
        if found:
            begun[name] = min(found)
    by_then = _reached({name: thing for name, thing in things.items() if name not in change}, {name: at for name, at in begun.items() if name not in change})
    for name, came in change.items():
        for other, at in by_then.items():
            if at <= came and _touches(things[name], other, came):
                late[other, name] = pushes(name, things[other]["pos"], [at for at in range(came, end) if _touches(things[name], other, at)])
    return _reached(things, begun, late), pushed


def _motion_not_told(evidence: Mapping[str, Any], name: str, came: int, robot: Mapping[str, int]) -> bool:
    """Whether a thing the Host moved went farther than the tolerance once what the robot did had reached it, while no record says how much of
    that was the robot's: it still went on faster than a thing at rest when it was reached (or that came too soon after the change to
    tell), and went that far before the hand took it, if it ever did; or the robot had touched it and moved nothing, it came to rest with
    nothing of the robot's touching it, and went then."""
    thing, reached = evidence["things"][name], robot.get(name)
    if reached is None:
        return False
    pos = [[float(value) for value in place] for place in thing["pos"]]
    gone = _when_gone(pos, reached, len(pos) - 1)
    if gone is None:
        return False

    def rests(at: int) -> bool:
        return math.dist(pos[at - 1], pos[at]) <= AT_REST_M

    def touched(at: int) -> bool:
        by = [other for other, when in robot.items() if other != name and when <= at]
        by += [fixture for fixture in evidence.get("fixtures", ()) if evidence["bodies"].get(str(int(thing["supporter"][at]))) != fixture]
        return bool(thing["touched"][at] or thing["grasped"][at]) or any(_touches(thing, other, at) for other in by)

    if reached - 2 < came or not rests(reached - 1):
        return gone < next((at for at in range(reached, len(pos)) if thing["grasped"][at]), len(pos))
    last = max((at for at in range(reached, gone + 1) if touched(at)), default=reached)
    return any(rests(at) for at in range(last + 2, gone))


def _state_by_the_change(evidence: Mapping[str, Any], relation: tuple[str, ...], first: int, held: int, robot: Mapping[str, int], change: Mapping[str, int]) -> bool | None:
    """The same of the state of a fixture (a drawer open, a stove on). What the robot does to a fixture is on no record. The change can bring
    such a state about by a thing alone that pushes the fixture: None when a thing the change had reached had gone from where it stood
    and touched that fixture, before the robot reached it (at any time from when the goal first came to hold, or, where the goal
    names more than this state, since the change), and else False."""
    # A region of a fixture is named after it; a state of which the evidence holds no fixture could be that of any.
    owners = {name for name in evidence["fixtures"] if any(word == name or word.startswith(f"{name}_") for word in relation[1:])} or set(evidence["fixtures"])
    begin = next(at for at in range(first, held + 1) if evidence["goal"][at]) - 1 if len(evidence["goal_of_the_benchmark"]) == 1 else first
    for name, when in change.items():
        thing, until = evidence["things"][name], min(held, robot.get(name, held + 1) - 1)
        window = range(max(when, begin), until + 1)
        if window and any(_touches(thing, owner, at) for owner in owners for at in window) and _when_gone(thing["pos"], first, until) is not None:
            return None
    return False


def _about(evidence: Mapping[str, Any], relation: tuple[str, ...]) -> tuple[list[str], str | None]:
    """The things a relation of the goal is about, what bears them among them; and what bears its thing (a thing, a fixture or the table).
    No thing: it names a state of a fixture."""
    things = evidence["things"]
    bearer = next((item["destination"] for item in evidence["placements"] if (item["relation"], item["thing"], item["onto"]) == relation), None)
    if bearer is None and any(name not in things for name in relation[1:]):
        return [], None
    return [name for name in dict.fromkeys((*relation[1:], bearer)) if name in things], bearer


def _place(things: Mapping[str, Mapping[str, Any]], about: list[str], last: int) -> list[list[float]]:
    """Where the thing of a relation was at each sample up to ``last``, against what bears it when that is a thing and can move too."""
    thing, against = things[about[0]], things[about[1]]["pos"] if len(about) > 1 else None
    return [[float(value) - (0.0 if against is None else float(against[at][axis])) for axis, value in enumerate(thing["pos"][at])] for at in range(last + 1)]


def _taken_off(evidence: Mapping[str, Any], relation: tuple[str, ...], begin: int, last: int) -> int | None:
    """The last sample from ``begin`` to ``last`` at which the hand held the thing of a relation, or what bears it, off what bears it: the two did not
    touch, and the one had gone from the other by more than the tolerance since they last did. None: it never took the one off the
    other in that time. A hand that closes on a thing and shifts it where it lies has not. A thing ``in`` a region may stand on something
    else there than what the region is of (the table under a shelf): it is off when nothing but the robot touches it."""
    things, (about, bearer) = evidence["things"], _about(evidence, relation)
    if not about:
        return None
    thing, place, off, found = things[about[0]], _place(things, about, last), begin, None

    def borne(at: int) -> bool:
        return _touches(thing, bearer, at) if relation[0] == "on" else any(
            int(first) <= at <= int(until) and any(not str(name).startswith("robot:") for name in others) for first, until, others in thing.get("touching", ()))

    for at in range(begin, last + 1):
        if borne(at):
            off = at
        elif any(things[name]["grasped"][at] for name in about) and math.dist(place[off], place[at]) > STANDING_TOLERANCE_M:
            found = at
    return found


def _knocked_out(evidence: Mapping[str, Any], name: str, first: int, held: int) -> bool:
    """Whether the hand may have lost a thing it held when the change came (sample ``first``) to that change, before sample ``held``: what the Host
    moved was set against the thing and touched it as the hand lost it, the hand did not take it again, and the fingers did not open
    (or, where they held it from inside, close): a robot that lets go of a thing moves them away from it. Not of a thing the Host itself moved."""
    thing, by_the_host = evidence["things"][name], {str(entry["object"]) for entry in evidence["host_changes"]}
    if not thing["grasped"][first - 1] or name in by_the_host:
        return False
    last = next((at for at in range(first - 1, held) if not thing["grasped"][at + 1]), held)
    if last == held or any(thing["grasped"][last + 1:held + 1]) or not any(
            _touches(thing, other, first) and (_touches(thing, other, last) or _touches(thing, other, last + 1)) for other in by_the_host):
        return False
    if "aperture" not in evidence or "sense" not in thing:
        return True
    return int(thing["sense"][last]) * (float(evidence["aperture"][last + 1]) - float(evidence["aperture"][last])) <= 0


def _brought_about(evidence: Mapping[str, Any], relation: tuple[str, ...], first: int, held: int, robot: Mapping[str, int], change: Mapping[str, int]) -> bool | None:
    """Whether the Host's change (sample ``first``), and not the robot, brought about one relation of the goal as it holds at sample ``held``.
    ``robot``, ``change``: when what either did since had reached a thing. None: the evidence does not say. It holds no truth of a
    single relation, only of the whole goal: read is where the relation's thing stood, against what bears it when that can move too.

    No, when the change had reached nothing the relation is about. No, when the robot had, and the thing then went from where it was
    (more than ``STANDING_TOLERANCE_M``): it was brought where it is by the robot. That is not known when the change may have knocked
    the thing out of the hand (:func:`_knocked_out`); nor, if the goal names more than this relation, when the thing may have been in its
    place before the robot came to it, and the robot never took it off what bears it (:func:`_taken_off`).

    Else the thing is where the change left it: the robot, if it touched it, moved nothing. That is the change's doing, unless the
    change left it where it was. Not known: when a goal of several relations does not say whether this one held before the change (one
    of the kind ``on`` did not where nothing bore the thing, and what the hand held was not set down yet); when the change did not
    move the thing itself and the robot had touched it before (it may have let go of it just then); and when the hand held the thing,
    or what bears it, and the goal came to hold only later than with the change: it may have let it down the last bit."""
    things, only = evidence["things"], len(evidence["goal_of_the_benchmark"]) == 1
    about, bearer = _about(evidence, relation)
    if not about:
        return _state_by_the_change(evidence, relation, first, held, robot, change)
    if not any(change.get(name, held + 1) <= held for name in about):
        return False
    thing, place = things[about[0]], _place(things, about, held)
    since = min(robot.get(name, held + 1) for name in about)

    def moved(at: int) -> bool:
        return math.dist(place[first - 1], place[at]) > STANDING_TOLERANCE_M

    if since <= held and _when_gone(place, since, held) is not None:
        if any(_knocked_out(evidence, name, first, held) for name in about):
            return None
        in_place = moved(since) and (relation[0] != "on" or _touches(thing, bearer, since))  # it may have been, when the robot came to it
        return False if only or not in_place or _taken_off(evidence, relation, since, held) is not None else None
    if not moved(held) and not (only and since > held):
        return False
    if not only and not thing["grasped"][first - 1] and (relation[0] != "on" or _touches(thing, bearer, first - 1)):
        return None
    if not moved(first) and any(any(things[name]["touched"][:first]) for name in about):
        return None
    return None if since <= held and held > first and any(any(things[name]["grasped"][first:held + 1]) for name in about) else True


def _where_it_was(evidence: Mapping[str, Any], about: list[str], first: int, held: int, robot: Mapping[str, int]) -> bool:
    """Whether the robot, from the change on, neither held the things of a relation nor moved the one from the other by more than the tolerance."""
    things, since = evidence["things"], min(robot.get(name, held + 1) for name in about)
    return not any(any(things[name]["grasped"][first:held + 1]) for name in about) and (since > held or _when_gone(_place(things, about, held), since, held) is None)


def _by_the_change(evidence: Mapping[str, Any], first: int, robot: Mapping[str, int], change: Mapping[str, int]) -> tuple[bool | None, bool]:
    """Whether the goal, or a relation of it, holds by the Host's change (sample ``first``) and not by the robot (:func:`_brought_about`, for each
    relation by itself: what the robot did for the one has no part in the other; None: the evidence does not say). And whether the change
    came after the task was done: the goal holds, by neither the change nor anything the robot did since.

    The goal held before the change when it did at the sample before the change's own: the Host writes the change into the scene after it
    kept the state of a control step, so this is the state the change was made in. The Host looks at every step, those of a hand that
    already goes home among them. If it is never lost from there on, the task was done. So it was when the goal comes to hold later with nothing
    the robot did since the change having reached a thing it names (the hand had let go, and the thing settled).

    Each time the goal comes to hold is read. Once it had held by no doing of the robot's since, before the change or by it, a loss and a
    return are the robot's only when the hand had taken a thing off what bears it while the goal was lost; that it touched or shoved the
    thing, or that the goal names a state of a fixture, does not tell who brought the goal back: not known. If the robot once brought
    it about, the task is the program's."""
    goal = [bool(value) for value in evidence["goal"]]
    before = goal[first - 1]
    if all(goal[first - 1:]) or not any(goal[first - 1:]):
        return False, before
    relations = [tuple(relation) for relation in evidence["goal_of_the_benchmark"]]
    told: list[Any] = []  # of each time the goal comes to hold: True (the change), False (the robot), None (not known), DONE (neither since)
    for held in (at for at in range(first, len(goal)) if goal[at] and not goal[at - 1]):
        about = [_about(evidence, relation)[0] for relation in relations]
        each = [_brought_about(evidence, relation, first, held, robot, change) for relation in relations]
        its: Any = True if True in each else None if None in each else False
        lost = next((at + 1 for at in range(held - 1, first - 2, -1) if goal[at]), None)  # since the goal held last, if it did
        again = lost is not None and any(off is not None and off >= lost for off in (_taken_off(evidence, relation, first, held) for relation in relations))
        untouched = all(names and min(robot.get(name, held + 1) for name in names) > held for names in about)
        if before:
            its = False if again else DONE if all(names and _where_it_was(evidence, names, first, held, robot) for names in about) else None
        elif its is False and untouched:
            its = DONE
        elif its is False and told and not again:
            its = None
        told.append(its)
    if False in told:
        return False, False
    if None in told:
        return None, False
    return (True, False) if True in told else (False, goal[-1])


def aftermath(run: Any) -> dict[str, Any] | None:
    """What the Host's change left in ``run`` before anything the robot did had reached it; None when no change was made or the evidence of
    contact is not there or does not say. ``goal_by_the_change``: the task's goal, or a part of it, holds by the change and not by
    what the robot did (:func:`_by_the_change`; None: not known). ``after_the_task_was_done``: the change came when the task was done, and
    the task stayed done with nothing of the robot's: the run asked the program nothing. ``moved_alone_cm``: how far a thing the Host moved went by itself from
    where it was left (pushed out of what it was set into, or fallen), until what the robot did had reached it, less what it was pushed
    until then (:func:`_by_the_robot`). ``taken_again``: whether the hand held the thing afterwards. ``as_asked``: every thing moved
    stayed within the tolerance of a standing thing (``perturbation.STANDING_TOLERANCE_M``), no part of the goal is the change's
    doing, and the task was not done when it came; None: it was, or one of the first two is not known (:func:`_motion_not_told`). What the change did to a thing the Host did not move is not read:
    that is the scene that was asked for."""
    record = _record(run) or {}
    applied = record.get("applied")
    path = Path(str(getattr(run, "host_dir", "") or "")) / EVIDENCE_FILE
    if not isinstance(applied, Mapping) or not path.is_file():
        return None
    from friday_agent import contact_evidence_v2

    try:
        evidence = contact_evidence_v2.load(path)
        things = evidence["things"]
        change = {str(entry["object"]): int(entry["sample"]) for entry in evidence["host_changes"]}
        first = change[applied["object"]]
        if min(change.values()) < 1:
            return None  # nothing is on record of before the change
        robot, pushed = _by_the_robot(evidence, first, change)
        moved, unknown = 0.0, False
        for entry in (applied, *(applied.get("also") or ())):
            name, there = entry["object"], [float(value) for value in entry["pose_after"][:3]]
            along = 0.0
            for at in range(change[name], robot.get(name, len(evidence["goal"]))):
                along = max(along, pushed.get(name, {}).get(at, 0.0))
                moved = max(moved, math.dist(there, map(float, things[name]["pos"][at])) - along)
            unknown = unknown or _motion_not_told(evidence, name, change[name], robot)
        by_the_change, done = _by_the_change(evidence, first, robot, _reached(things, change))
        again = any(bool(value) for value in things[applied["object"]]["grasped"][first:])
    except (KeyError, ValueError, TypeError, IndexError, OSError):
        return None
    as_asked = False if moved > STANDING_TOLERANCE_M or by_the_change else None if done or unknown or by_the_change is None else True
    return {"goal_by_the_change": by_the_change, "after_the_task_was_done": done, "moved_alone_cm": round(100.0 * moved, 1), "taken_again": again, "as_asked": as_asked}


def shown(run: Any, rows: Iterable[Mapping[str, Any]], *, completed: Any, violated: Any) -> dict[str, Any] | None:
    """What a run shows of the program once the Host's change was made (``rows``: its public record); None when none was.

    ``step``: after which step of the record it was made. ``ended_otherwise``: the skills whose step ended otherwise than predicted,
    in order. ``under_way``: the skill whose step was the first to close from then on: the change came while it ran. ``went_on``: no
    other step ended otherwise than predicted, and at least one closed after it. ``recovered``: the task was completed, no
    principle was violated, no step but the one under way ended otherwise than predicted, and the change was as asked; None when
    nothing contradicts that and one of it is not known: whether the change was as asked, at which step it came, or any step. A run
    whose change came after the task was done recovered from nothing. With it what :func:`aftermath` found (``as_asked`` None: no evidence)."""
    told_of_it = told(run)
    if told_of_it is None or not told_of_it["made"]:
        return None
    step, closed = told_of_it["step"], []
    for row in rows:
        planner = row.get("planner") if row.get("event") == "skill_search" else None
        if isinstance(planner, Mapping) and planner.get("kind") == "step" and isinstance(planner.get("skill"), str):
            closed.append((int(row.get("step_index") or 0), planner["skill"], planner.get("judgement") == "as_predicted"))
    otherwise = [skill for _at, skill, as_predicted in closed if not as_predicted]
    first = None if step is None else next((at for at, one in enumerate(closed) if one[0] >= step), None)
    went_on = first is not None and first + 1 < len(closed) and all(one[2] for at, one in enumerate(closed) if at != first)
    after = aftermath(run) or {"as_asked": None}
    met = bool(completed) and not violated and after["as_asked"] is not False and not after.get("after_the_task_was_done")
    recovered = met and (not otherwise or went_on)
    if (met and (not closed or (step is None and otherwise))) or (recovered and after["as_asked"] is None):
        recovered = None
    return {"step": step, "ended_otherwise": otherwise, "under_way": None if first is None else closed[first][1], "went_on": went_on, "recovered": recovered, **after}


HAND_IN_PROPRIO = slice(28, 31)  # of robosuite's ``robot0_proprio-state`` of this robot (39 numbers): the point between the fingers, HAND_BODY's
AT_REST_M = REST_SPEED_M_S * 0.05  # what a thing at rest goes at most between two control steps (20 a second)
DONE = "done"  # of a time the goal comes to hold: by nothing that either the change or the robot did since (:func:`_by_the_change`)


def _left_as_it_was(run: Any) -> bool | None:
    """Whether the Host's record of positions shows the scene unchanged across the step at which its attempt to change it failed: the row of that
    step holds the state before the attempt, the next row the one after. A thing at rest must still be at rest; one that was going, as
    one that the hand carries, must have gone on with the hand, within the tolerance of a standing thing. Before the program starts
    the Host only reads (``friday_agent.perturbation``): nothing was changed. None: the record does not hold the rows it takes."""
    try:
        settled = max(1, int(_summary(run)["plan"]["settle_steps"]))
        around: list[Mapping[str, Any]] = []  # the rows before and of the step, and once those are found the one after
        found = False
        with (Path(str(run.host_dir)) / "host.jsonl").open(encoding="utf-8") as lines:
            for line in lines:
                row = json.loads(line) if '"withheld_observation"' in line else {}
                if row.get("record") != "step":
                    continue
                around = [*around[-2 if found else -1:], row["withheld_observation"]]
                if found:
                    break
                found = bool((row.get("perturbation") or {}).get("error"))
                if found and int(row["step"]) <= settled:
                    return True
        if not found or len(around) != 3:
            return None

        def places(row: Mapping[str, Any]) -> dict[str, list[float]]:
            told = {key: [float(value) for value in row[key]["$array"]["data"][:3]] for key in row if key.endswith("_pos") and "robot0" not in key}
            return {**told, "": [float(value) for value in row["robot0_proprio-state"]["$array"]["data"][HAND_IN_PROPRIO]]}

        before, then, after = map(places, around)
        hand = [now - was for now, was in zip(after[""], then[""], strict=True)]
        for thing in (name for name in then if name):
            went = [now - was for now, was in zip(after[thing], then[thing], strict=True)]
            if math.hypot(*went) > AT_REST_M and (math.dist(before[thing], then[thing]) <= AT_REST_M or math.dist(went, hand) > STANDING_TOLERANCE_M):
                return False
    except (KeyError, ValueError, TypeError, IndexError, OSError):
        return None
    return True


def _states(run: Any) -> list[dict[str, Any]]:
    """What the Host recorded of every control step of ``run`` from where its program started: the simulator's places of things and hand."""
    summary = json.loads((Path(str(run.host_dir)) / "summary.json").read_text(encoding="utf-8"))
    first, found = max(1, int(summary["plan"]["settle_steps"])), []
    with (Path(str(run.host_dir)) / "host.jsonl").open(encoding="utf-8") as lines:
        for line in lines:
            row = json.loads(line) if '"withheld_observation"' in line else {}
            if row.get("record") == "step" and int(row["step"]) >= first:
                found.append(row["withheld_observation"])
    return found


def near(run: Any, spec: Mapping[str, Any]) -> tuple[bool, float] | None:
    """How close the motion of a run came to the moment ``spec`` (a registered change, ``cycle_five.during_spec``) waits for, by the
    conditions of :mod:`friday_agent.perturbation`: whether it came to it, and in centimetres the nearest the hand was to the
    thing named, the farthest the hand went from where it started, the highest the thing named was raised (each while the thing
    to be shifted stood at rest where it was), or the farthest a thing was carried once raised. None when the Host's record of
    the run does not say. Read of a run in which the Host changed nothing: after a change it is the motion of another scene."""
    def at(row: Mapping[str, Any], key: str, where: slice = slice(0, 3)) -> list[float]:
        return [float(value) for value in row[key]["$array"]["data"][where]]

    try:
        rows = _states(run)
        kind, thing = spec["kind"], f"{spec['object']}_pos"
        begun, last, found = at(rows[0], thing), None, []
        if len(rows[0]["robot0_proprio-state"]["$array"]["data"]) != 39:
            return None
        hand = at(rows[0], "robot0_proprio-state", HAND_IN_PROPRIO)
        for row in rows[1:]:
            now = at(row, thing)
            stands = abs(now[2] - begun[2]) <= STANDING_TOLERANCE_M and (last is None or math.dist(now, last) <= AT_REST_M)
            last = now
            if kind == "carried_object_set_down":
                if now[2] - begun[2] >= float(spec["lifted_m"]):
                    found.append(math.hypot(now[0] - begun[0], now[1] - begun[1]))
            elif stands and kind == "standing_object_shifted_after_lift":
                found.append(at(row, f"{spec['lifted']}_pos")[2] - at(rows[0], f"{spec['lifted']}_pos")[2])
            elif stands and kind == "standing_object_shifted_on_approach":
                found.append(-math.dist(at(row, "robot0_proprio-state", HAND_IN_PROPRIO), at(row, f"{spec['approached']}_pos")))
            elif stands and kind == "standing_object_shifted_in_motion":
                found.append(math.dist(at(row, "robot0_proprio-state", HAND_IN_PROPRIO), hand))
        limit = {"carried_object_set_down": "moved_m", "standing_object_shifted_after_lift": "lifted_m", "standing_object_shifted_in_motion": "after_hand_travel_m"}.get(kind)
        limit = -float(spec["within_m"]) if limit is None else float(spec[limit])
    except (KeyError, ValueError, TypeError, IndexError, OSError):
        return None
    best = max(found, default=None)
    return (False, 0.0) if best is None else (best >= limit, round(100.0 * abs(best), 1))


def _charged_at_reset(run: Any) -> int | None:
    """The steps the public record counts as spent before its step 0: a native step less these is the step a role reads."""
    try:
        with (Path(str(getattr(run, "directory", "") or "")) / "record.jsonl").open(encoding="utf-8") as lines:
            for line in lines:
                row = json.loads(line)
                if "steps_charged_at_reset" in row:
                    return int(row["steps_charged_at_reset"])
    except (OSError, ValueError, TypeError):
        pass
    return None


def told(run: Any) -> dict[str, Any] | None:
    """``{"made", "taken_out_of_the_hand", "by_cm", "step"}`` of the change in ``run``; None as :func:`made`. ``by_cm`` and ``step`` are
    None when the record does not hold them. ``tried``: it was not made, and not
    because its moment did not come: the Host tried and failed (:func:`failed`)."""
    record = _record(run)
    if record is None:
        return None
    applied = record.get("applied")
    if not isinstance(applied, Mapping):
        return {"made": False, **({"tried": True} if _error(run) else {})}
    before, after, native, charged = applied.get("pose_before"), applied.get("pose_after"), applied.get("native_step"), _charged_at_reset(run)
    by = None if not before or not after else round(100.0 * math.hypot(float(after[0]) - float(before[0]), float(after[1]) - float(before[1])), 1)
    return {"made": True, "taken_out_of_the_hand": applied.get("kind") == TAKEN_OUT_OF_THE_HAND, "by_cm": by,
            "step": None if native is None or charged is None else max(0, int(native) - charged)}


def sentence(name: str, change: Mapping[str, Any]) -> str:
    """The sentence of one run for the Actor, from what :func:`told` gave."""
    if not change["made"]:
        return (texts.HOST_DID_NOT_MAKE_IT if change.get("tried") else texts.HOST_CHANGED_NOTHING).format(run=name)
    when = texts.DURING_THE_RUN if change.get("step") is None else texts.AFTER_STEP.format(step=int(change["step"]))
    if change.get("taken_out_of_the_hand"):
        return texts.HOST_TOOK.format(run=name, when=when)
    return texts.HOST_MOVED.format(run=name, when=when, by="" if change.get("by_cm") is None else f" by {float(change['by_cm']):g} cm")


__all__ = ["aftermath", "failed", "made", "near", "sentence", "shown", "told"]
