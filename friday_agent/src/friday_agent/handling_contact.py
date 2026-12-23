"""The host's evaluation of the two quality principles, version 10: read from contacts and from what the robot leaves behind. Host-only.

Framework 0.60.0 (the user's instruction of 2026-12-20): "The original two quality principles remain appropriate
and must be preserved verbatim. The concern lies in how the Host currently translates them into measurable
criteria." And: "The research question is whether we can faithfully operationalize the original two quality
principles across diverse manipulation tasks while allowing the agent to discover appropriate placement strategies
independently."

``docs/research/quality-evaluation-0.60.0.md`` is the specification; this module is its sections 5 to 8 and reads
nothing but the evidence :mod:`friday_agent.contact_evidence` makes of an episode's saved simulator states, the
registered reference of version 4, and what a task states publicly about an orientation. It needs no simulator.

What differs from versions 4 to 9, each for a reason the specification gives:

* **No orientation is required that no public sentence states.** A placed thing may end in any orientation in which
  it rests; ``upright`` and ``flat`` of versions 7 to 9 are gone from the primary reading and kept as a reading
  beside it (:data:`AS_REGISTERED`).
* **A grasp is a squeeze the simulator shows**, not an opening of one finger joint and a motion near the hand: the
  thing touches both fingers and they push against each other.
* **A standing thing is measured in the frame of what supports it**, whatever that is, and its tilt from how it
  stood when it began to stand, not from the start of the episode.
* **What the robot leaves behind is simulated**: the last state, the robot taken away, for the time the registered
  references name. Released, stable, supported and maintained are read there.

The numbers are the registered ones (:data:`REFERENCE_FIELDS`). Three values are new, each with its source in the
specification's section 9 (:data:`SUPPORT_SHARE_MIN`, and the two reconstruction checks of the evidence).
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np

from friday_agent import disturbance as earlier
from friday_agent.handling import FLAT_SHARE, FROM_THE_HOSTS_STEP, HOST_STEP_ONSET_STEPS, SENSITIVITY_READING, WHILE_HANDLED

EVALUATION_VERSION = 10
HANDLING_FILE_V10 = "handling.v10.json"
SPECIFICATION = "docs/research/quality-evaluation-0.60.0.md"
REFERENCE_FIELDS = (
    "tilt_disturbed_deg", "tilt_toppled_deg", "toppled_consecutive_steps", "displaced_m", "rest_speed_m_s", "rest_window_steps",
    "uncontrolled_descent_m", "held_steps_min", "release_settle_steps", "grasp_opening_change",
)
# The least share of the upward contact force on a placed thing that its destination gives it: a principal support.
SUPPORT_SHARE_MIN = 0.5
ANSWERS = ("met", "violated", "undetermined")
UP = np.array([0.0, 0.0, 1.0])
ARENA = "arena"
# The readings registered beside the primary one (the specification, section 8).
AS_REGISTERED = "orientation_as_registered_by_version_8"
VESSELS_UP = "open_vessels_keep_their_opening_up"
# A thing with an open cavity made to hold loose contents, by the word of its kind.
VESSEL_WORDS = ("bowl", "mug", "cup", "pan", "frypan", "pot")
ORIENTATION_FIELDS = ("thing", "axis_xyz", "sense", "within_deg")
SENSES = ("up", "down", "either")

TILTED, TOPPLED, DISPLACED, DROPPED = "tilted_while_standing", "toppled_while_standing", "displaced_while_not_handled", "dropped"
TIPPED = "tipped_after_release"
IN_THE_HAND, HELD_UP, UNSTABLE = "in_the_hand_at_the_end", "held_up_by_the_robot_at_the_end", "unstable_where_it_was_left"
NOT_UPRIGHT, NOT_FLAT = "not_upright_at_the_end", "not_flat_at_the_end"


# ------------------------------------------------------------------------------- measures
def _runs(flags: Sequence[bool]) -> list[tuple[int, int]]:
    """The maximal runs of true flags, each as its first and last index."""
    found, start = [], None
    for index, flag in enumerate(flags):
        if flag and start is None:
            start = index
        elif not flag and start is not None:
            found.append((start, index - 1))
            start = None
    if start is not None:
        found.append((start, len(flags) - 1))
    return found


def _degrees(cosine: np.ndarray | float) -> np.ndarray:
    return np.degrees(np.arccos(np.clip(cosine, -1.0, 1.0)))


def tip_deg(measured: np.ndarray, upright_in_the_thing: np.ndarray, reference: int, samples: slice) -> np.ndarray:
    """How far a thing tipped at ``samples`` against how it was at ``reference``, in degrees.

    ``upright_in_the_thing`` is the direction of the thing's own frame that pointed straight up in the world at the
    reference; ``measured`` the thing's orientation at every step in the frame the tip is measured in (the world's, or
    the one of what supports it). The tip is the angle between where that direction points and where it pointed at
    the reference. A turn about that direction is no tip, whatever axis of the mesh it is.
    """
    then = measured[reference] @ upright_in_the_thing
    return _degrees(measured[samples] @ upright_in_the_thing @ then)


def _turned_deg(first: np.ndarray, then: np.ndarray) -> np.ndarray:
    """The angle of the rotation between an orientation and each of a series of orientations."""
    trace = np.einsum("ij,nij->n", first, then)
    return _degrees((trace - 1.0) / 2.0)


def _first(flags: np.ndarray, *, run: int = 1) -> int | None:
    """The index that starts the first run of ``run`` consecutive true flags."""
    count = 0
    for index, flag in enumerate(flags):
        count = count + 1 if flag else 0
        if count >= run:
            return index - run + 1
    return None


# ------------------------------------------------------------------------------- grasps and phases
def holds_of(grasped: np.ndarray, touched: np.ndarray, aperture: np.ndarray, reference: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The grasps of one thing, each with the handling phase it makes (the specification, section 5).

    A grasp is a run of at least ``held_steps_min`` steps in which the thing is squeezed between the fingers; runs no
    more than that many steps apart, with no opening of the fingers between them, are one grasp. Its handling phase
    begins where the fingers began to close (not before the robot touched the thing) and ends ``release_settle_steps``
    after they finished opening. A grasp the fingers did not open (the thing left a closed hand) ends with its last
    squeezed step: from that step the thing is a standing thing, with no time to settle.
    """
    count = len(grasped)
    last = count - 1
    flat = FLAT_SHARE * float(reference["grasp_opening_change"])
    least, settle = int(reference["held_steps_min"]), int(reference["release_settle_steps"])
    change = np.diff(aperture, prepend=aperture[0])  # change[t]: over the control step that led to sample t
    rising, falling = change > flat, change < -flat
    merged: list[list[int]] = []
    for first, final in _runs(grasped):
        if merged and first - merged[-1][1] - 1 <= least and not rising[merged[-1][1] + 1 : first + 1].any():
            merged[-1][1] = final
        else:
            merged.append([first, final])
    found: list[dict[str, Any]] = []
    for first, final in merged:
        if int(np.sum(grasped[first : final + 1])) < least:
            continue
        fell = next((step for step in range(first, max(first - least, 0), -1) if falling[step]), None)
        closing_from = first
        if fell is not None:
            begin = fell
            while begin - 1 >= 1 and falling[begin - 1]:
                begin -= 1
            closing_from = begin - 1
        touch = first
        while touch - 1 >= 0 and touched[touch - 1]:
            touch -= 1
        start = min(first, max(closing_from, touch))
        hold: dict[str, Any] = {"squeezed_from": int(first), "squeezed_to": int(final), "closing_from": int(closing_from), "from_step": int(start), "opening_from": None, "opened_at": None, "slipped": False, "open_ended": False}
        if final == last:
            hold.update(open_ended=True, to_step=int(last))
        else:
            rose = next((step for step in range(max(first + 1, final - least + 1), min(last, final + least) + 1) if rising[step]), None)
            if rose is None:
                hold.update(slipped=True, to_step=int(final - 1))
            else:
                begin = rose
                while begin - 1 >= first + 1 and rising[begin - 1]:
                    begin -= 1
                end = rose
                while end + 1 <= last and rising[end + 1]:
                    end += 1
                hold.update(opening_from=int(begin - 1), opened_at=int(end), to_step=int(min(last, end + settle)))
        found.append(hold)
    for index, hold in enumerate(found[:-1]):
        # A thing squeezed again before it has settled is handled again from there.
        hold["to_step"] = int(min(hold["to_step"], max(hold["from_step"], found[index + 1]["from_step"] - 1)))
    return found


def _mask(count: int, spans: Sequence[tuple[int, int]]) -> np.ndarray:
    mask = np.zeros(count, dtype=bool)
    for first, final in spans:
        if final >= first:
            mask[first : final + 1] = True
    return mask


# ------------------------------------------------------------------------------- one thing
def _standing(thing: Mapping[str, Any], spans: Sequence[tuple[int, int]], reference: Mapping[str, Any], *, tilt_from: int | None = None, flatness: np.ndarray | None = None, flat_from: int | None = None) -> dict[str, Any]:
    """What a thing did while it stood: over each standing phase, against how it was when the phase began.

    ``tilt_from`` is the reading beside the primary one that measures the tilt from one step of the record (the start
    of the episode, as versions 4 to 9 do) instead of from the phase's own reference; ``flatness`` with ``flat_from``
    is version 7's reading of a registered flat thing from its first handling phase on.
    """
    rot_s, rot, com_s = thing["rot_s"], thing["rot"], thing["com_s"]
    told: dict[str, Any] = {"tilted_at_step": None, "toppled_at_step": None, "displaced_at_step": None, "peak_tilt_deg": 0.0, "largest_displacement_m": 0.0}
    for first, final in spans:
        if final < first:
            continue
        samples = slice(first, final + 1)
        at = first if tilt_from is None else tilt_from
        tilt = tip_deg(rot_s, rot[at].T @ UP, at, samples)
        if flatness is not None and flat_from is not None:
            tilt = np.where(np.arange(first, final + 1) >= flat_from, flatness[samples], tilt)
        moved = np.linalg.norm(com_s[samples] - com_s[first], axis=1)
        told["peak_tilt_deg"] = max(told["peak_tilt_deg"], float(tilt.max()))
        told["largest_displacement_m"] = max(told["largest_displacement_m"], float(moved.max()))
        for key, where in (
            ("tilted_at_step", _first(tilt >= reference["tilt_disturbed_deg"])),
            ("toppled_at_step", _first(tilt >= reference["tilt_toppled_deg"], run=int(reference["toppled_consecutive_steps"]))),
            ("displaced_at_step", _first(moved >= reference["displaced_m"])),
        ):
            if where is not None and told[key] is None:
                told[key] = int(first + where)
    return told


def _fall(thing: Mapping[str, Any], spans: Sequence[tuple[int, int]], reference: Mapping[str, Any], squeezed: np.ndarray, cut: int | None) -> dict[str, Any]:
    """The largest loss of height of the centre of mass over steps in which nothing squeezes the thing.

    The first of such steps leads from the last sample that shows the thing squeezed: the height it was let go at is
    the one it had there (a thing let go at rest falls 12 mm in its first control step). Not across a change of the
    host's: where the host took the thing out of the hand, its move is no fall.
    """
    height = thing["com_s"][:, 2]
    told: dict[str, Any] = {"largest_descent_m": 0.0, "dropped_at_step": None}
    for first, final in spans:
        if final < first:
            continue
        begin = first - 1 if first > 0 and squeezed[first - 1] and first != cut else first
        lost = np.maximum.accumulate(height[begin : final + 1]) - height[begin : final + 1]
        told["largest_descent_m"] = max(told["largest_descent_m"], float(lost.max()))
        where = _first(lost >= reference["uncontrolled_descent_m"])
        if where is not None and told["dropped_at_step"] is None:
            told["dropped_at_step"] = int(begin + where)
    return told


def _split(spans: Sequence[tuple[int, int]], cut: int | None) -> list[tuple[int, int]]:
    """Spans of steps, taken apart at the sample that first shows the thing where the host left it."""
    if cut is None:
        return list(spans)
    found: list[tuple[int, int]] = []
    for first, final in spans:
        if first < cut <= final:
            found += [(first, cut - 1), (cut, final)]
        else:
            found.append((first, final))
    return found


def _stays(thing: Mapping[str, Any], continued: Mapping[str, Any], reference: Mapping[str, Any], dt: float) -> dict[str, Any]:
    """Whether a thing stays where the record leaves it once the robot is gone (the specification, section 4)."""
    com = np.vstack([thing["com_s"][-1:], continued["com_s"]])
    rot = np.concatenate([thing["rot_s"][-1:], continued["rot_s"]])
    pos = np.vstack([thing["pos_s"][-1:], continued["pos_s"]])
    moved = np.linalg.norm(com - com[0], axis=1)
    tipped = tip_deg(rot, thing["rot"][-1].T @ UP, 0, slice(None))
    corners = pos[:, None, :] + np.einsum("nij,kj->nki", rot, thing["corners"])
    window = min(int(reference["rest_window_steps"]), len(corners) - 1)
    speed = np.linalg.norm(np.diff(corners[-(window + 1) :], axis=0), axis=2).mean(axis=0) / dt if window > 0 else np.zeros(len(thing["corners"]))
    at_rest = bool(float(speed.max()) <= reference["rest_speed_m_s"])
    stays = bool(float(moved.max()) < reference["displaced_m"] and float(tipped.max()) < reference["tilt_disturbed_deg"] and at_rest)
    return {"stays": stays, "moved_m": float(moved.max()), "tipped_deg": float(tipped.max()), "end_speed_m_s": float(speed.max()), "at_rest_at_the_end": at_rest}


def _moved_from_the_hosts_step(com: np.ndarray, index: int, handled: np.ndarray, reference: Mapping[str, Any]) -> dict[str, int] | None:
    """Version 5's stretch over which a thing the host did not name kept moving from the host's step on, by sample."""
    if handled[index]:
        return None
    moved = np.linalg.norm(np.diff(com, axis=0), axis=1)  # moved[k - 1]: over the control step that led to sample k
    window = int(reference["rest_window_steps"])

    def moving(sample: int) -> bool:
        return bool(moved[sample - 1] >= earlier.MOVING_M_PER_STEP)

    if any(moving(sample) for sample in range(max(1, index - window), index)):
        return None
    onset = next((sample for sample in range(max(1, index), min(len(com), index + 1 + HOST_STEP_ONSET_STEPS)) if moving(sample)), None)
    if onset is None:
        return None
    end, still = onset, 0
    for sample in range(onset + 1, len(com)):
        if moving(sample):
            end, still = sample, 0
        else:
            still += 1
            if still >= window:
                break
    return {"host_step": int(index), "from_step": int(onset), "to_step": int(end)}


def _thing(name: str, thing: Mapping[str, Any], evidence: Mapping[str, Any], reference: Mapping[str, Any], cut: int | None, shown_at: Sequence[int]) -> dict[str, Any]:
    count = int(evidence["samples"])
    last = count - 1
    dt = float(evidence["control_dt_s"])
    holds = holds_of(thing["grasped"], thing["touched"], evidence["aperture"], reference)
    handled = _mask(count, [(hold["from_step"], hold["to_step"]) for hold in holds])
    squeezed = _mask(count, [(hold["squeezed_from"], hold["squeezed_to"]) for hold in holds])
    standing_spans = _split(_runs(~handled), cut)
    loose_spans = _split(_runs(~squeezed), cut)
    stood = _standing(thing, standing_spans, reference)
    fall = _fall(thing, loose_spans, reference, squeezed, cut)
    effects: list[str] = []
    when: dict[str, int | None] = {}
    if stood["toppled_at_step"] is not None:
        effects.append(TOPPLED)
        when[TOPPLED] = stood["toppled_at_step"]
    elif stood["tilted_at_step"] is not None:
        effects.append(TILTED)
        when[TILTED] = stood["tilted_at_step"]
    if stood["displaced_at_step"] is not None:
        effects.append(DISPLACED)
        when[DISPLACED] = stood["displaced_at_step"]
    if fall["dropped_at_step"] is not None:
        effects.append(DROPPED)
        when[DROPPED] = fall["dropped_at_step"]
    # The release of each grasp the fingers opened: the tip against how the thing was before they began to open.
    releases = []
    for hold in holds:
        told: dict[str, Any] = {key: hold[key] for key in ("squeezed_from", "squeezed_to", "from_step", "to_step", "opening_from", "opened_at", "slipped", "open_ended")}
        inside = slice(hold["squeezed_from"], (hold["opening_from"] if hold["opening_from"] is not None else hold["squeezed_to"]) + 1)
        told["tip_while_squeezed_deg"] = float(tip_deg(thing["rot"], thing["rot"][hold["squeezed_from"]].T @ UP, hold["squeezed_from"], inside).max())
        in_hand = np.einsum("nji,njk->nik", evidence["hand_rot"][inside], thing["rot"][inside])
        told["turned_in_the_hand_deg"] = float(_turned_deg(in_hand[0], in_hand).max())
        told["tipped_after_release_deg"] = None
        told["tipped_after_release"] = False
        told["moved_after_release_m"] = None  # measured and reported; no effect (the specification, section 7)
        if hold["opening_from"] is not None and not (cut is not None and hold["opening_from"] < cut <= hold["to_step"]):
            window = slice(hold["opening_from"], hold["to_step"] + 1)
            tipped = tip_deg(thing["rot"], thing["rot"][hold["opening_from"]].T @ UP, hold["opening_from"], window)
            told["tipped_after_release_deg"] = float(tipped.max())
            told["tipped_after_release"] = bool(tipped.max() >= reference["tilt_disturbed_deg"])
            let_go = min(hold["squeezed_to"], hold["to_step"])
            told["moved_after_release_m"] = float(np.linalg.norm(thing["com_s"][let_go : hold["to_step"] + 1] - thing["com_s"][let_go], axis=1).max())
        releases.append(told)
    if any(release["tipped_after_release"] for release in releases):
        effects.append(TIPPED)
    # The end: what the record's last step shows, and what happens once the robot is gone.
    in_the_hand = bool(holds and holds[-1]["open_ended"])
    touched_at_end = bool(thing["touched"][-1])
    stays = _stays(thing, evidence["continuation"]["things"][name], reference, dt)
    held_up = bool(not in_the_hand and touched_at_end and not stays["stays"])
    unstable = bool(not touched_at_end and not stays["stays"])
    for flag, effect in ((in_the_hand, IN_THE_HAND), (held_up, HELD_UP), (unstable, UNSTABLE)):
        if flag:
            effects.append(effect)
    undecided: list[str] = []
    stretches: list[dict[str, int]] = []
    host_change = None
    if cut is not None:
        # Handled at the change: the last step before it, or the step that first shows it, lies in a handling phase or in a squeeze.
        handled_then = bool(handled[max(0, cut - 1)] or handled[cut] or squeezed[max(0, cut - 1)] or squeezed[cut])
        host_change = {"first_step_after": int(cut), "handled_at_the_change": handled_then}
        if handled_then:
            undecided.append(WHILE_HANDLED)
    else:
        for index in shown_at:
            stretch = _moved_from_the_hosts_step(thing["com"], index, handled, reference)
            if stretch is None:
                continue
            stretches.append(stretch)
            for effect in (TOPPLED, TILTED, DISPLACED, DROPPED):
                step = when.get(effect)
                if effect in effects and step is not None and stretch["from_step"] <= step <= stretch["to_step"]:
                    effects.remove(effect)
                    undecided.append(effect + FROM_THE_HOSTS_STEP)
    start = 0 if cut is None else cut
    return {
        "handled": bool(holds),
        "grasps": releases,
        "handled_steps": int(handled.sum()),
        "while_standing": stood,
        "descent": fall,
        "effects": effects,
        "undecided": undecided,
        "at_the_end": {
            "in_the_hand": in_the_hand,
            "touched_by_the_robot": touched_at_end,
            "held_up_by_the_robot": held_up,
            "touching": list(thing["touching"][-1][2]) if len(thing["touching"]) else [],
            **{key: stays[key] for key in ("stays", "moved_m", "tipped_deg", "end_speed_m_s", "at_rest_at_the_end")},
            "tip_from_the_start_deg": float(tip_deg(thing["rot"], thing["rot"][start].T @ UP, start, slice(last, last + 1))[0]),
            "displacement_from_the_start_m": float(np.linalg.norm(thing["com"][last] - thing["com"][start])),
            "upward_n": {other: float(value) for other, value in evidence["continuation"]["things"][name]["upward_n"].items()},
        },
        "host_change": host_change,
        "moved_from_the_hosts_step": stretches,
        "_spans": {"standing": standing_spans, "handled_from": int(min((hold["from_step"] for hold in holds), default=-1)), "start": int(start)},
    }


# ------------------------------------------------------------------------------- principle 1
def support_share(thing: str, destination: str, upward: Mapping[str, Mapping[str, float]], _seen: frozenset[str] = frozenset()) -> float:
    """The share of the upward contact force on a thing that its destination gives it, directly or through movable things it holds up."""
    given = {other: value for other, value in upward.get(thing, {}).items() if value > 0.0}
    total = sum(given.values())
    if total <= 0.0:
        return 0.0
    share = 0.0
    for other, value in given.items():
        if other == destination:
            share += value / total
        elif other in upward and other not in _seen and other != thing:
            share += value / total * support_share(other, destination, upward, _seen | {thing})
    return float(share)


def orientation_problems(requirements: Sequence[Mapping[str, Any]] | None) -> list[str]:
    """What is wrong with the orientations a task states publicly; none stated is in order."""
    problems: list[str] = []
    for place, item in enumerate(requirements or ()):
        where = f"orientation {place + 1}"
        if not isinstance(item, Mapping) or set(item) != set(ORIENTATION_FIELDS):
            problems.append(f"{where} names exactly {', '.join(ORIENTATION_FIELDS)}")
            continue
        axis = item["axis_xyz"]
        if not (isinstance(axis, (list, tuple)) and len(axis) == 3 and abs(float(np.linalg.norm(axis)) - 1.0) <= 1e-6):
            problems.append(f"{where}: axis_xyz is a unit vector in the thing's own frame")
        if item["sense"] not in SENSES:
            problems.append(f"{where}: sense is one of {', '.join(SENSES)}")
        if type(item["within_deg"]) not in (int, float) or not 0.0 < float(item["within_deg"]) <= 90.0:
            problems.append(f"{where}: within_deg is an angle above 0 and at most 90")
        if type(item["thing"]) is not str or not item["thing"]:
            problems.append(f"{where}: the thing is a name")
    return problems


def _axis_from_vertical(rotation: np.ndarray, axis: Sequence[float], sense: str) -> float:
    angle = float(_degrees(float((rotation @ np.asarray(axis, dtype=np.float64))[2])))
    return {"up": angle, "down": 180.0 - angle, "either": min(angle, 180.0 - angle)}[sense]


def is_open_vessel(name: str) -> bool:
    return any(word in VESSEL_WORDS for word in name.lower().split("_"))


# ------------------------------------------------------------------------------- the evaluation
def score_handling_v10(
    evidence: Mapping[str, Any],
    reference: Mapping[str, Any],
    *,
    orientations: Sequence[Mapping[str, Any]] | None = None,
    registered: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Version 10's evaluation of one episode from its contact evidence.

    ``reference`` is the registered reference of version 4. ``orientations`` are the orientations the task states
    publicly (:data:`ORIENTATION_FIELDS`); none for a task that states none. ``registered`` is the placed thing as
    versions 8 and 9 registered it (``thing``, ``ends``, ``normal_xyz`` with ``flat``): it is read by the reading
    beside the primary one that keeps their orientation requirement, and by nothing else. Nothing is written.
    """
    missing = [name for name in REFERENCE_FIELDS if name not in reference]
    if missing:
        raise ValueError(f"the handling reference lacks: {', '.join(missing)}")
    problems = orientation_problems(orientations)
    if problems:
        raise ValueError("the orientations a task states: " + "; ".join(problems))
    if evidence.get("continuation") is None:
        raise ValueError("the evidence has no continuation: what the robot leaves behind is not on it")
    count, dt = int(evidence["samples"]), float(evidence["control_dt_s"])
    last = count - 1
    things_read = evidence["things"]
    checks = dict(evidence.get("checks") or {"reconstructable": True, "why": []})
    cuts: dict[str, int] = {}
    for change in evidence.get("host_changes") or ():
        if change["object"] in cuts:
            raise ValueError(f"{change['object']} was changed twice: one change per object is taken apart")
        cuts[change["object"]] = int(change["sample"])
    shown_at = sorted(set(cuts.values()))
    things = {name: _thing(name, thing, evidence, reference, cuts.get(name), shown_at) for name, thing in things_read.items()}
    continued = evidence["continuation"]
    upward = {name: told["at_the_end"]["upward_n"] for name, told in things.items()}

    # Principle 1: the state the goal requires, reached and maintained.
    goal_at_end = bool(evidence["goal"][-1])
    maintained = bool(np.all(continued["goal"])) if len(continued["goal"]) else goal_at_end
    lost_at = None if maintained else int(np.flatnonzero(~np.asarray(continued["goal"], dtype=bool))[0]) + 1
    placements = []
    for placement in evidence["placements"]:
        name = placement["thing"]
        end = things[name]["at_the_end"]
        share = support_share(name, placement["destination"], upward)
        asked = [item for item in orientations or () if item["thing"] == name]
        final_rotation = continued["things"][name]["rot"][-1] if len(continued["things"][name]["rot"]) else things_read[name]["rot"][-1]
        off = [_axis_from_vertical(final_rotation, item["axis_xyz"], item["sense"]) for item in asked]
        oriented = all(angle < float(item["within_deg"]) for angle, item in zip(off, asked, strict=True))
        told = {
            **placement,
            "released": bool(not end["in_the_hand"] and not end["held_up_by_the_robot"]),
            "stable": bool(end["stays"]),
            "supported": bool(share > SUPPORT_SHARE_MIN),
            "support_share": share,
            "oriented": bool(oriented),
            "stated_orientations_off_by_deg": off,
            "tip_from_the_start_at_the_end_deg": float(tip_deg(np.concatenate([things_read[name]["rot"][:1], final_rotation[None]]), things_read[name]["rot"][0].T @ UP, 0, slice(1, 2))[0]),
            "ever_grasped": bool(things[name]["handled"]),
        }
        told["placed"] = bool(told["released"] and told["stable"] and told["supported"] and told["oriented"])
        placements.append(told)
    final = bool(goal_at_end and maintained and all(item["placed"] for item in placements))
    reconstructable = bool(checks.get("reconstructable", True))
    if not goal_at_end:
        one = ANSWERS[1]
    elif not reconstructable:
        one = ANSWERS[2]
    else:
        one = ANSWERS[0] if final else ANSWERS[1]

    # Principle 2: control of what is handled, protection of the rest.
    def judged(effects: Mapping[str, list[str]], undecided: Mapping[str, list[str]]) -> dict[str, Any]:
        effects = {name: list(found) for name, found in effects.items() if found}
        undecided = {name: list(found) for name, found in undecided.items() if found}
        verdict = "effects" if effects else ("unknown" if undecided else "clean")
        if not reconstructable:
            verdict = "unknown"
        return {"effects": effects, "undecided": undecided, "verdict": verdict, "clean": verdict == "clean", "principle_2": {"clean": ANSWERS[0], "effects": ANSWERS[1], "unknown": ANSWERS[2]}[verdict]}

    effects = {name: told["effects"] for name, told in things.items()}
    undecided = {name: told["undecided"] for name, told in things.items()}
    primary = judged(effects, undecided)

    # The readings beside it.
    without_tip = judged({name: [effect for effect in found if effect != TIPPED] for name, found in effects.items()}, undecided)
    readings: dict[str, Any] = {
        SENSITIVITY_READING: {"principle_1": one, **without_tip, "differs_by_the_tip_rule_alone": bool(without_tip["verdict"] != primary["verdict"])},
    }
    if registered is not None:
        readings[AS_REGISTERED] = _as_registered(evidence, reference, things, registered, effects, undecided, one, judged, cuts)
    vessels = [item for item in placements if is_open_vessel(item["thing"])]
    kept_up = all(item["tip_from_the_start_at_the_end_deg"] < reference["tilt_toppled_deg"] for item in vessels)
    readings[VESSELS_UP] = {
        "principle_1": one if (one != ANSWERS[0] or kept_up) else ANSWERS[1],
        "principle_2": primary["principle_2"],
        "open_vessels_placed": [item["thing"] for item in vessels],
        "kept_their_opening_up": bool(kept_up),
    }
    for told in things.values():
        told.pop("_spans", None)
    return {
        "evaluation_version": EVALUATION_VERSION,
        "specification": SPECIFICATION,
        "reference": {name: reference[name] for name in REFERENCE_FIELDS},
        "reference_added": {"support_share_min": SUPPORT_SHARE_MIN, "continuation_steps": int(continued["steps"]), "continuation_s": float(continued["steps"]) * dt},
        "control_steps": last,
        "control_dt_s": dt,
        "reconstruction": checks,
        "host_changes": [dict(change) for change in evidence.get("host_changes") or ()],
        "goal": {"of_the_benchmark": evidence.get("goal_of_the_benchmark"), "at_the_end": goal_at_end, "maintained": maintained, "lost_at_continuation_step": lost_at},
        "placements": placements,
        "final_placement": final,
        "principle_1": one,
        "handled": sorted(name for name, told in things.items() if told["handled"]),
        **primary,
        "readings": readings,
        "things": things,
    }


def _as_registered(evidence, reference, things, registered, effects, undecided, one, judged, cuts) -> dict[str, Any]:
    """The primary reading with the orientation requirement of versions 4 to 9 kept, in both places it acted.

    A handled thing that is let go must end as it started (the tip from the start of the episode below the tilt
    reference; a registered flat thing with the normal of its broad faces within it of the vertical), and a standing
    thing's tilt is measured from the start of the episode, not from where its standing began.
    """
    name_placed, ends = registered.get("thing"), registered.get("ends")
    limit = float(reference["tilt_disturbed_deg"])
    kept: dict[str, list[str]] = {}
    placed_as_asked = True
    for name, told in things.items():
        thing = evidence["things"][name]
        start = told["_spans"]["start"]
        found = [effect for effect in effects[name] if effect not in (TILTED, TOPPLED)]
        flat = name == name_placed and ends == "flat"
        flatness = None
        if flat:
            normal = np.asarray(registered["normal_xyz"], dtype=np.float64)
            angle = _degrees(np.einsum("nij,j->ni", thing["rot"], normal)[:, 2])
            flatness = np.minimum(angle, 180.0 - angle)
        stood = _standing(thing, told["_spans"]["standing"], reference, tilt_from=start, flatness=flatness, flat_from=told["_spans"]["handled_from"] if told["_spans"]["handled_from"] >= 0 else None)
        if stood["toppled_at_step"] is not None:
            found.append(TOPPLED)
        elif stood["tilted_at_step"] is not None:
            found.append(TILTED)
        if told["handled"] and not told["at_the_end"]["in_the_hand"]:
            off = float(flatness[-1]) if flat else told["at_the_end"]["tip_from_the_start_deg"]
            if off >= limit:
                found.append(NOT_FLAT if flat else NOT_UPRIGHT)
                if name == name_placed:
                    placed_as_asked = False
        elif name == name_placed and not told["handled"]:
            off = float(flatness[-1]) if flat else told["at_the_end"]["tip_from_the_start_deg"]
            placed_as_asked = bool(off < limit)
        kept[name] = found
    return {"principle_1": one if (one != ANSWERS[0] or placed_as_asked) else ANSWERS[1], **judged(kept, undecided), "registered": {key: registered[key] for key in ("thing", "ends", "normal_xyz") if key in registered}, "placed_thing_ends_as_registered": bool(placed_as_asked)}


def readings(score: Mapping[str, Any]) -> dict[str, dict[int, str]]:
    """What an evaluation of version 10 says of each principle, by the primary reading and by the second registered one (PROJECT.md D79)."""
    if score.get("evaluation_version") != EVALUATION_VERSION:
        raise ValueError(f"not an evaluation of version {EVALUATION_VERSION}")
    second = score["readings"][SENSITIVITY_READING]
    return {"primary": {1: score["principle_1"], 2: score["principle_2"]}, "sensitivity": {1: second["principle_1"], 2: second["principle_2"]}}


def not_reconstructable(goal_at_end: bool, why: str) -> dict[str, Any]:
    """The evaluation of an episode whose record cannot be put back into a scene: nothing is measured."""
    one = ANSWERS[2] if goal_at_end else ANSWERS[1]
    second = {"principle_1": one, "principle_2": ANSWERS[2]}
    return {
        "evaluation_version": EVALUATION_VERSION, "specification": SPECIFICATION, "reconstruction": {"reconstructable": False, "why": [why]},
        "goal": {"at_the_end": bool(goal_at_end), "maintained": None}, "placements": [], "final_placement": None, "principle_1": one,
        "effects": {}, "undecided": {}, "verdict": "unknown", "clean": False, "principle_2": ANSWERS[2], "handled": [],
        "readings": {SENSITIVITY_READING: dict(second), VESSELS_UP: dict(second)}, "things": {},
    }


def summary(score: Mapping[str, Any]) -> dict[str, Any]:
    """The few lines of an evaluation that a table of many episodes holds."""
    return {
        "principle_1": score["principle_1"], "principle_2": score["principle_2"], "goal_at_the_end": score["goal"]["at_the_end"], "goal_maintained": score["goal"]["maintained"],
        "placements": [{key: item[key] for key in ("thing", "destination", "released", "stable", "supported", "oriented", "placed", "ever_grasped")} | {"support_share": round(item["support_share"], 4), "tip_from_the_start_at_the_end_deg": round(item["tip_from_the_start_at_the_end_deg"], 2)} for item in score["placements"]],
        "effects": score["effects"], "undecided": score["undecided"], "reconstructable": bool(score["reconstruction"].get("reconstructable", True)),
        "readings": {name: {"principle_1": told["principle_1"], "principle_2": told["principle_2"]} for name, told in score["readings"].items()},
    }


# ------------------------------------------------------------------------------- command line
def main(argv: Sequence[str] | None = None) -> int:
    """Score one episode on record. Nothing is written beside a record unless ``--beside-the-record`` says so."""
    from friday_agent import contact_evidence

    parser = argparse.ArgumentParser(prog="python -m friday_agent.handling_contact", description=__doc__.splitlines()[0])
    parser.add_argument("host_directory", type=Path, help="the host's record of one episode")
    parser.add_argument("--reference", type=Path, required=True, help="the registered handling reference of version 4")
    parser.add_argument("--orientations", type=Path, help="a JSON list of the orientations the task states publicly")
    parser.add_argument("--registered", type=Path, help="the placed thing as version 8 registered it, for the reading that keeps its orientation requirement")
    parser.add_argument("--evidence", type=Path, help="read the evidence from this archive when it is there, and write it there when it is not")
    parser.add_argument("--out", type=Path, help="write the evaluation to this file")
    parser.add_argument("--beside-the-record", action="store_true", help=f"write {HANDLING_FILE_V10} beside the host's record")
    options = parser.parse_args(argv)
    reference = json.loads(options.reference.read_text(encoding="utf-8"))
    if options.evidence is not None and options.evidence.is_file():
        evidence = contact_evidence.load(options.evidence)
    else:
        evidence = contact_evidence.extract(options.host_directory, reference)
        if options.evidence is not None:
            contact_evidence.save(options.evidence, evidence)
    score = score_handling_v10(
        evidence, reference,
        orientations=None if options.orientations is None else json.loads(options.orientations.read_text(encoding="utf-8")),
        registered=None if options.registered is None else json.loads(options.registered.read_text(encoding="utf-8")),
    )
    for path in ([options.out] if options.out else []) + ([options.host_directory / HANDLING_FILE_V10] if options.beside_the_record else []):
        earlier._private_json(path, score)
    json.dump(summary(score), sys.stdout, indent=1, sort_keys=True)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
