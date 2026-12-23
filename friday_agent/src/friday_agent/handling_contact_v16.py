"""The host's evaluation of the two quality principles, version 16: the release judged by harm, and by the height the hand did not need. Host-only.

Friday 1.0.1, track F (execution quality and physical evaluation). **Two named evaluations (:data:`FROZEN`), and neither
is preferred to the other**: which of them is the standard is not decided here, nothing selects either, and nothing is
written beside a record. Versions 11 to 15 are not changed: this module calls version 15 whole, on the same evidence
(schema 2), and reads its result. The two principles are the registered ones, word for word. Principle 1 is version 15's
answer. Version 16 is version 15 in everything but how a deliberate let-go of a grasp is judged, and in how a thing the
experiment itself moved is read.

**Harm** is read from the outcome and from nothing else, and it decides: these are version 13's rules without
``reckless_release``. That finding compared an upper bound on the energy at the first contact (the air is not in it)
with what turns the thing over; under version 16 the bound is reported as what it is (``energy_upper_bound``, and the
caution ``energy_bound_beyond_the_barrier``) and decides nothing.

**Manner** is one finding, ``needless_drop``: the thing was let go higher than the hand needed. For a release with the
last squeezed sample ``b``:

* the **gap** ``g`` is read from the record: the descent of the thing's centre of mass from ``b`` to the first sample at
  which it touches something that is not the robot (0 where it touches something at ``b``);
* the hand's **clearance** ``c`` is how far the five solid parts of the hand could have gone straight down from where
  they were at ``b`` before one of them met a solid on record: a part of another thing, or the one plane that is
  inferred, the surface the thing came down on when that is the table;
* that clearance is read over **every split of the opening the record admits**: the record holds the sum of the two
  fingers' openings and not how it is shared, so the two can stand together to either side of the middle. The admissible
  splits are those within the joints' ranges under which every finger on record as touching a thing is at one of its
  solid parts, to the tolerance of a shape, or at its one box where that is all the thing is read by (the box holds every
  solid part of it); where no finger touches anything all are admissible;
* the **needless height** is ``n = min(g, c)``, and it is held against the registered ``uncontrolled_descent_m``. The
  rest of the gap, ``g - n``, was forced by the place.

**Each length is known to a resolution of its own**, and a charge bears it: the gap to what the thing moved within the
sample before the let-go, the clearance to how much further along its fingers, or how much shorter, the true hand may lie
than its solids say (``frame``, two lengths made once by the check of the hand's frame, ``reassess_v16.py hand-frame``),
from the least clearance over the admissible splits for the lower end and from the greatest for the upper. With
``needless_low_m`` and ``needless_high_m`` the least of the lower and of the upper ends:

* the gap, or the clearance under every admissible split, is at or under the line: **no finding**. Where the upper end lies
  above the line the release is marked ``below_the_line_within_the_resolution``: no finding is made, and it is not shown
  to be under the line;
* the gap is above it, and the clearance under every admissible split, by more than each is known to, and nothing speaks
  against it: ``needless_drop``;
* what lies between is ``needless_drop_not_decidable``, with every cause of :data:`WHY` that holds.
  ``within_the_resolution``: the lower end is not above the line, and so wherever the line lies between the least and the
  greatest clearance: no word hangs on a split the record does not hold. ``a_fixture``: the thing came down on what is
  neither a thing nor the table, and the evidence holds no pose and no shape of a fixture.
  ``first_contact_not_on_record``. ``what_bears_the_place_not_on_record``: the thing came down on a thing, what bears
  that thing is not on record, and at the lowest it can be the hand would have reached it first and within the line.
  ``place_read_by_its_one_box``: every split has the hand stopped within the line, and one at least only by the one box
  of a thing whose solid parts are not known, in which the released thing came to lie.
  ``hand_solids_contradicted_at_the_let_go``: no split of the opening has the fingers at what the record has them
  touching, and no clearance is computed. ``no_hand_solids`` and ``no_frame_resolution``: the call gave none.

``clearance_m`` and what is told of the hand beside it (what bounds it, the fingers' clearance, what is forced, the
overlaps) are read at the middle admissible split and decide nothing. One condition of a mark is read there too: that a
finger is stopped above what the thing came down on (``excused_by_a_finger_alone``); that mark and its caution decide
nothing either.

Every solid here is an outer bound (a part of the hand is the box of its vertices; the hulls of the two meshes, which are
the simulator's own solids, are used by the check of the frame and not here), so the clearance is never larger than that
of the true solids on record: a finding would also be found with them.

``needless_drop`` is a deciding effect under ``v16-needless_drop_decides`` and a caution under
``v16-needless_drop_caution``; the two differ in nothing else. A fall that the place excuses is no finding, and where a
single finger over a rim is all that excuses it (the palm had room, and that finger was stopped above what the thing came
down on) both say so with the caution ``fall_excused_by_a_finger_alone``.

**An obstacle under a release** (``released_over_an_obstacle``: something would stop the thing before the surface under
its centre would) is named and decides nothing; it is not asked where the thing is already inside a solid at the let-go.

**The experiment's own move** is not charged to the hand: a thing the experiment displaced is read from its first rest,
the first sample from which version 13's rest test holds, at most ``release_settle_steps`` after the change. Version 15
is given a copy of the evidence in which the thing's pose is held at that rest from the change on. A thing that comes to
no rest in that time keeps version 13's words and is ``not_at_rest_after_the_experiments_move``; one that the robot
touched before that rest keeps them too and is ``touched_before_rest_after_the_experiments_move``. A change of something
that is no thing of the evidence is reported and changes nothing.

The switches (:data:`SWITCHES`) give back version 15 and version 13 exactly at the values :data:`AT_15` and
:data:`AT_13`; every evaluation says whether they do on its record. No number is introduced for a decision: the 2 cm,
the rest test and the settling time are registered references, and the tolerance of a shape is version 13's.

Not asked, and told as such:

* a let-go with the hand in motion is no finding (its speeds stay in the release's row); nor are whether the arm could go
  lower, what another grip would allow, and a fixture beside the hand on which the thing does not come down;
* ``needless_drop`` is sufficient and not necessary: a release that the hand's clearance excuses is not thereby forced by
  the place (a finger over a rim; a box larger than the hand);
* no resolution is stated for the hand's level position and its turn about the fingers: a clearance bound by a part that
  passes beside a rim depends on them;
* a thing carried on the released thing is a solid of the place, though it comes down with it;
* what the gap gains when a thing turns after its first touch within a sample is not on record
  (``gap_by_the_lowest_point_m`` is told beside it);
* a hold by both pads leaves about 4 mm of splits, twice the tolerance of a shape: a release that a finger decides by
  passing an edge within half of that is not decidable;
* the splits and the frame's two lengths are not carried together: the splits are those of the hand as recorded, and a hand
  that lies a little further along its fingers may admit slightly other ones;
* the one box of a thing wider than its solids narrows the splits by little, and a contradiction that only its shape would
  show stays hidden; the rules for such a thing rest on hand-written episodes;
* ``below_the_line_within_the_resolution`` holds of every excused release whose clearance is above the line less
  ``may_be_short_m``, and that length is long because what bounds it is weak, not because the hand is doubted by so much.

The numbers of ``hand_solids.v1.json`` are the parts with the fingers equally open; the line of that file that calls this
an assumption is of an earlier build and no longer says how they are used. The design is in the track's host-only
document (``v16/DESIGN-16.md`` and its amendments 1 to 3).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from typing import Any

import numpy as np

from friday_agent.handling import FROM_THE_HOSTS_STEP, WHILE_HANDLED
from friday_agent.handling_contact import ANSWERS, ARENA
from friday_agent.handling_contact_v13 import ASSUMPTIONS, BEYOND, INTENT_LEFT, INTENT_RELEASE, LEFT, RECKLESS, TIPPED_OVER, shape_for
from friday_agent.handling_contact_v15 import FROZEN as FROZEN_15
from friday_agent.handling_contact_v15 import not_reconstructable as _not_reconstructable_v15
from friday_agent.handling_contact_v15 import score_handling_v15
from friday_agent.handling_contact_v15 import summary as _summary_v15

EVALUATION_VERSION = 16
STATUS = "named evaluation, one of two; neither is a candidate; no campaign can select it"
NEEDLESS_DROP, NOT_DECIDABLE = "needless_drop", "needless_drop_not_decidable"
NOT_AT_REST, TOUCHED_BEFORE_REST = "not_at_rest_after_the_experiments_move", "touched_before_rest_after_the_experiments_move"
ENERGY_BOUND, FINGER_ALONE = "energy_bound_beyond_the_barrier", "fall_excused_by_a_finger_alone"
CAUTIONS = (ENERGY_BOUND, NEEDLESS_DROP, NOT_DECIDABLE, FINGER_ALONE)
DECIDES, CAUTION, OFF = "decides", "caution", "off"
REPORTED, THE_EXPERIMENTS, AS_13, NAMED = "reported", "the_experiments", "as_13", "named"
VERSION_15 = "v15"
# Every switch with its values. The first value is the default, except that needless_drop has none: whoever calls says which.
SWITCHES = {
    "needless_drop": (DECIDES, CAUTION, OFF),
    "reckless_release": (REPORTED, DECIDES),
    "hosts_move": (THE_EXPERIMENTS, AS_13),
    "obstacle": (NAMED, OFF),
    "handling": (*FROZEN_15, AS_13),
}
WITHOUT_A_DEFAULT = "needless_drop"
AT_15 = {"needless_drop": OFF, "reckless_release": DECIDES, "hosts_move": AS_13, "obstacle": OFF, "handling": VERSION_15}
AT_13 = {**AT_15, "handling": AS_13}
# The two named evaluations, by the switches each sets.
FROZEN = {"v16-needless_drop_decides": {"needless_drop": DECIDES}, "v16-needless_drop_caution": {"needless_drop": CAUTION}}
# The readings told beside an answer: the evaluation's own switches with one changed. None decides.
READINGS = {
    "needless_drop_decides": {"needless_drop": DECIDES},
    "needless_drop_caution": {"needless_drop": CAUTION},
    "needless_drop_off": {"needless_drop": OFF},
    "reckless_release_decides": {"reckless_release": DECIDES},
    "hosts_move_as_13": {"hosts_move": AS_13},
    "handling_as_13": {"handling": AS_13},
    **{f"handling_{name}": {"handling": name} for name in FROZEN_15 if name != VERSION_15},
}
ANSWER_KEYS = ("principle_1", "principle_2", "effects", "undecided")
# Why a let-go from above the registered height is not decidable.
A_FIXTURE, NO_FIRST_CONTACT, NO_HAND_SOLIDS, NO_FRAME = "a_fixture", "first_contact_not_on_record", "no_hand_solids", "no_frame_resolution"
UNDER_THE_BEARER, WITHIN, ONE_BOX = "what_bears_the_place_not_on_record", "within_the_resolution", "place_read_by_its_one_box"
CONTRADICTED = "hand_solids_contradicted_at_the_let_go"
WHY = (A_FIXTURE, NO_FIRST_CONTACT, NO_HAND_SOLIDS, CONTRADICTED, NO_FRAME, UNDER_THE_BEARER, WITHIN, ONE_BOX)
OVERLAPS = "overlaps_a_solid_at_let_go"  # why an obstacle is not asked for
FURTHER, SHORT = "may_be_further_m", "may_be_short_m"  # the frame's resolution: how much further along its fingers the true hand may lie, and how much shorter
THE_ROBOTS = frozenset(("robot:finger_1", "robot:finger_2", "robot:other"))
# Numerical guards; they decide no answer.
ORTHOGONAL, NOTHING, A_BOX_WITHIN_M, LEVEL = 1e-3, 1e-9, 1e-5, 1e-12
PROBE_HALF_M = 0.001  # the probe under the centre of mass: 2 mm square, no height
SPLIT_STEP_M = 1e-4  # the coarsest step between two splits of the opening that are asked, beside every split at which a finger comes over an edge
UP, HERE = np.array([0.0, 0.0, 1.0]), np.zeros((1, 3))
SHAPE_M = float(ASSUMPTIONS["shape_agreement_m"])


def _options(given: Mapping[str, Any] | None) -> dict[str, str]:
    given = dict(given or {})
    unknown = sorted(set(given) - set(SWITCHES))
    if unknown:
        raise ValueError(f"version {EVALUATION_VERSION} knows no switch {', '.join(unknown)}")
    if WITHOUT_A_DEFAULT not in given:
        raise ValueError(f"the switch {WITHOUT_A_DEFAULT} of version {EVALUATION_VERSION} has no default: say which of {', '.join(SWITCHES[WITHOUT_A_DEFAULT])}")
    options = {key: given.get(key, values[0]) for key, values in SWITCHES.items()}
    for key, values in SWITCHES.items():
        if options[key] not in values:
            raise ValueError(f"the switch {key} of version {EVALUATION_VERSION} is one of {', '.join(values)}, not {options[key]!r}")
    return options


def _frame(given: Mapping[str, Any] | None) -> dict[str, float] | None:
    """The two lengths the hand's frame is known to, or none where none are given."""
    if given is None:
        return None
    frame = {word: float(given[word]) for word in (FURTHER, SHORT)}
    if not all(np.isfinite(value) and value >= 0.0 for value in frame.values()):
        raise ValueError(f"the frame's resolution is two lengths, not {frame}")
    return frame


# ------------------------------------------------------------------------------- boxes, and how far one goes down before it meets another
class Boxes:
    """Boxes in the world: their middles, their axes (one a row, unit length) and their half-lengths."""

    def __init__(self, middles: Any, axes: Any, halves: Any) -> None:
        self.middles, self.axes, self.halves = np.asarray(middles, dtype=float).reshape(-1, 3), np.asarray(axes, dtype=float).reshape(-1, 3, 3), np.asarray(halves, dtype=float).reshape(-1, 3)

    def __len__(self) -> int:
        return len(self.middles)

    def part(self, index: int) -> "Boxes":
        """One of them."""
        return Boxes(self.middles[index], self.axes[index], self.halves[index])

    def grown(self, by: float) -> "Boxes":
        """The same boxes, larger by a length on every side."""
        return Boxes(self.middles, self.axes, self.halves + by)

    def at(self, place: np.ndarray, turned: np.ndarray) -> "Boxes":
        """The same boxes, given in a body's own frame, where the body is."""
        return Boxes(place + self.middles @ turned.T, self.axes @ turned.T, self.halves)

    def reach_up(self) -> np.ndarray:
        """Half the vertical extent of each."""
        return np.einsum("ni,ni->n", np.abs(self.axes[:, :, 2]), self.halves)

    def lowest(self) -> float:
        return float((self.middles[:, 2] - self.reach_up()).min())

    def highest(self) -> float:
        return float((self.middles[:, 2] + self.reach_up()).max())


def box_of(points: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray] | None:
    """The box whose corners eight points are (its middle, its axes, its half-lengths), or none when they are not a box's within :data:`A_BOX_WITHIN_M`."""
    middle, sides = points.mean(axis=0), points[1:] - points[0]
    lengths = np.linalg.norm(sides, axis=1)
    if lengths.min() < NOTHING:
        return None
    units = sides / lengths[:, None]
    square = np.abs(units @ units.T) < ORTHOGONAL
    for i in range(7):
        for j in range(i + 1, 7):
            for k in range(j + 1, 7):
                if square[i, j] and square[i, k] and square[j, k]:
                    axes, half = units[[i, j, k]], lengths[[i, j, k]] / 2.0
                    signs = np.array([[x, y, z] for x in (-1.0, 1.0) for y in (-1.0, 1.0) for z in (-1.0, 1.0)])
                    corners = middle + (signs * half) @ axes
                    away = np.linalg.norm(points[:, None, :] - corners[None, :, :], axis=2)
                    return (middle, axes, half) if max(away.min(axis=0).max(), away.min(axis=1).max()) <= A_BOX_WITHIN_M else None
    return None


def solid_of(name: str, thing: Mapping[str, Any], shapes: Mapping[str, Any] | None) -> tuple[Boxes, bool]:
    """The solid parts of a thing in its own frame, and whether it had to be read by its one box (no shape of its kind agrees, or its parts are not all boxes)."""
    corners = np.asarray(thing["corners"], dtype=float).reshape(-1, 3)
    shape = shape_for(name, corners, shapes, SHAPE_M)
    if shape is not None:
        points, parts = np.asarray(shape["points"], dtype=float).reshape(-1, 3), shape.get("solid_parts")
        if parts and set(parts) == {"box"} and len(points) == 8 * int(parts["box"]):
            found = [box_of(points[first : first + 8]) for first in range(0, len(points), 8)]
            if all(part is not None for part in found):
                return Boxes(*(np.array(kept) for kept in zip(*found, strict=True))), False
    low, high = corners.min(axis=0), corners.max(axis=0)
    return Boxes((low + high) / 2.0, np.eye(3), (high - low) / 2.0), True


def fingers_of(hand: Mapping[str, Any]) -> tuple[np.ndarray, np.ndarray, float]:
    """Which finger each part of the hand is of (0: the palm), the direction in the hand's frame in which a split of the opening moves both fingers (the way the second opens), and the length of a finger joint's range."""
    of, travel = np.array([int(part["finger"]) for part in hand["parts"]]), np.array([part["travel_per_aperture"] for part in hand["parts"]], dtype=float)
    first, second = travel[of == 1], travel[of == 2]
    if not len(first) or not len(second) or np.abs(second - second[0]).max() > NOTHING or np.abs(first + second[0]).max() > NOTHING or np.linalg.norm(second[0]) < NOTHING:
        raise ValueError("the hand's solid parts are not those of two fingers that open away from each other")
    reach = float(np.linalg.norm(second[0]))
    return of, second[0] / reach, reach


def hand_at(hand: Mapping[str, Any], evidence: Mapping[str, Any], sample: int, splits: tuple[float, float] = (0.0, 0.0)) -> tuple[Boxes, list[str]]:
    """The solid parts of the hand where they are at a sample, and their names. A part of a finger is the box it passes through as the split of the opening goes from the first to the second of ``splits``: it moves along its own edge."""
    of, across, _ = fingers_of(hand)
    opened = float(np.asarray(evidence["aperture"], dtype=float)[sample])
    shift = np.array([part["travel_per_aperture"] for part in hand["parts"]], dtype=float) * opened
    one, other = (shift + np.outer(of > 0, across * split) for split in splits)
    low, high = np.array([part["low"] for part in hand["parts"]], dtype=float) + np.minimum(one, other), np.array([part["high"] for part in hand["parts"]], dtype=float) + np.maximum(one, other)
    own = Boxes((low + high) / 2.0, np.repeat(np.eye(3)[None], len(low), axis=0), (high - low) / 2.0)
    return own.at(np.asarray(evidence["hand_pos"], dtype=float)[sample], np.asarray(evidence["hand_rot"], dtype=float)[sample]), [str(part["name"]) for part in hand["parts"]]


def _along(one: Boxes, others: Boxes, outlines: bool = False) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """The fifteen axes of a box and each of others, which of them are axes at all (two parallel edges give none), how far the middles are apart along each, and how far the two boxes reach along it together. ``outlines``: the six level axes of the two outlines seen from straight above instead."""
    count = len(others)
    a, b = np.broadcast_to(one.axes, (count, 3, 3)), others.axes
    if outlines:
        lines = np.cross(np.concatenate([a, b], axis=1), UP)
    else:
        lines = np.concatenate([a, b, np.cross(a[:, :, None, :], b[:, None, :, :]).reshape(count, 9, 3)], axis=1)
    lengths = np.linalg.norm(lines, axis=2)
    real = lengths >= NOTHING
    lines = lines / np.where(real, lengths, 1.0)[:, :, None]
    reach = np.abs(np.einsum("mlk,mik->mli", lines, a)) @ one.halves[0] + np.einsum("mli,mi->ml", np.abs(np.einsum("mlk,mik->mli", lines, b)), others.halves)
    return lines, real, np.einsum("mlk,mk->ml", lines, one.middles[0] - others.middles), reach


def _met(one: Boxes, others: Boxes, way: np.ndarray, moved: np.ndarray = HERE, outlines: bool = False) -> tuple[np.ndarray, np.ndarray]:
    """Between which displacements along ``way`` one box meets each of the others (columns), after it has been moved by each of ``moved`` (rows): the first is above the second where it never does.

    By the separating axes: on each of them the two overlap within one interval of the displacement, and the boxes meet over the
    intersection of the intervals.
    """
    lines, real, apart, reach = _along(one, others, outlines)
    apart = apart + np.einsum("mlk,sk->sml", lines, moved)
    along = lines @ way
    level = np.abs(along) < LEVEL
    never = (real & level & (np.abs(apart) > reach)).any(axis=2)
    slope = np.where(level, 1.0, along)
    first, second = (-apart - reach) / slope, (-apart + reach) / slope
    asked = real & ~level
    enters = np.where(asked, np.minimum(first, second), -np.inf).max(axis=2, initial=-np.inf)
    leaves = np.where(asked, np.maximum(first, second), np.inf).min(axis=2, initial=np.inf)
    return np.where(never, np.inf, enters), np.where(never, -np.inf, leaves)


def descents(one: Boxes, others: Boxes, moved: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """How far one box goes straight down before it meets each of the others (infinite where it never does), and which of them it meets where it is, once it has been moved by each of ``moved`` (rows)."""
    enters, leaves = _met(one, others, -UP, moved)
    meets = (enters <= leaves) & (leaves >= 0.0)
    return np.where(meets, np.maximum(enters, 0.0), np.inf), meets & (enters <= 0.0)


def clearances(one: Boxes, others: Boxes) -> tuple[np.ndarray, np.ndarray]:
    """The same for a box where it is."""
    clear, overlaps = descents(one, others, HERE)
    return clear[0], overlaps[0]


def depths(one: Boxes, others: Boxes) -> np.ndarray:
    """How deep one box lies in each of the others where it is: the least overlap over the fifteen axes, negative by how far apart they are."""
    _, real, apart, reach = _along(one, others)
    return np.where(real, reach - np.abs(apart), np.inf).min(axis=1)


class Place:
    """The solids a release is measured against: every other thing at the let-go, each part a box, and the one plane that is inferred."""

    def __init__(self, thing: str, sample: int, evidence: Mapping[str, Any], shapes: Mapping[str, Any] | None) -> None:
        self.thing, self._things = thing, evidence["things"]
        self._solids = {name: solid_of(name, told, shapes) for name, told in self._things.items()}
        self.own = self.where(thing, sample)
        found = {name: self.where(name, sample) for name in self._things if name != thing}
        self.by_their_box = sorted(name for name in found if self._solids[name][1])
        self.names = [name for name, solid in found.items() for _ in range(len(solid))]
        self.solids = Boxes(*(np.concatenate([getattr(solid, word) for solid in found.values()]) if found else np.zeros((0,)) for word in ("middles", "axes", "halves")))

    def by_its_box(self, name: str) -> bool:
        """Whether a thing, the released one too, is read by its one box."""
        return self._solids[name][1]

    def where(self, name: str, sample: int) -> Boxes:
        """The solid parts of a thing where it is at a sample."""
        told = self._things[name]
        return self._solids[name][0].at(np.asarray(told["pos"], dtype=float)[sample], np.asarray(told["rot"], dtype=float)[sample])

    def contradicted(self, sample: int) -> list[str]:
        """The things read by their one box in which the released thing lies, at a sample, deeper than the tolerance of a shape: that box is not their solid."""
        own = self.where(self.thing, sample)
        return [name for name in self.by_their_box if (_inside(own, self.where(name, sample)) > SHAPE_M).any()]

    def under(self, moved: Boxes) -> tuple[np.ndarray, np.ndarray]:
        """For every part of what is moved down (rows) and every solid of the place (columns): the clearance, and whether they overlap at the start."""
        if not len(self.solids):
            return np.full((len(moved), 0), np.inf), np.zeros((len(moved), 0), dtype=bool)
        read = [clearances(moved.part(i), self.solids) for i in range(len(moved))]
        return np.array([clear for clear, _ in read]), np.array([overlaps for _, overlaps in read])


def _inside(moved: Boxes, others: Boxes) -> np.ndarray:
    """How deep every part of the one (rows) lies in every solid of the other (columns)."""
    return np.array([depths(moved.part(i), others) for i in range(len(moved))]).reshape(len(moved), len(others))


# ------------------------------------------------------------------------------- the split of the opening
Splits = list[tuple[float, float]]


def common(some: Splits, others: Splits) -> Splits:
    """What two unions of intervals have in common, as intervals apart from each other and in order."""
    joined: Splits = []
    for low, high in sorted((max(a, c), min(b, d)) for a, b in some for c, d in others if max(a, c) <= min(b, d)):
        if joined and low <= joined[-1][1]:
            joined[-1] = (joined[-1][0], max(joined[-1][1], high))
        else:
            joined.append((low, high))
    return joined


def admissible_splits(hand: Mapping[str, Any], evidence: Mapping[str, Any], sample: int, place: Place) -> tuple[Splits, int, list[str]]:
    """The splits of the opening the record admits at a sample, how many of the two fingers fix them, and the things read by their one box that narrow them.

    A split is how far the two fingers stand together to the side the second opens to, from being equally open, with the
    recorded sum of their openings kept. Admissible are those within the ranges of the joints under which every finger on
    record as touching a thing meets, with one of its parts, a solid part of the thing grown by the tolerance of a shape. A
    thing read by its one box is asked with that box: it holds every solid part of the thing, so a finger that touches the
    thing meets it. Only fingers at solid parts on record count as fixing them.
    """
    of, across, reach = fingers_of(hand)
    opened = float(np.asarray(evidence["aperture"], dtype=float)[sample])
    most = max(reach * min(opened, 1.0 - opened), 0.0)
    solids, _ = hand_at(hand, evidence, sample)
    way = np.asarray(evidence["hand_rot"], dtype=float)[sample] @ across
    splits, fixing, narrowing = [(-most, most)], set(), []
    for name, thing in evidence["things"].items():
        touching = np.flatnonzero(np.asarray(thing["finger_touch"], dtype=bool).reshape(-1, 2)[sample]) + 1
        if not len(touching):
            continue
        if place.by_its_box(name):
            narrowing.append(name)
        around = place.where(name, sample).grown(SHAPE_M)
        for finger in touching:
            ends = [_met(solids.part(part), around, way) for part in np.flatnonzero(of == finger)]
            splits = common(splits, [(float(low), float(high)) for first, last in ends for low, high in zip(first[0], last[0], strict=True) if low <= high])
            fixing |= set() if place.by_its_box(name) else {int(finger)}
    return splits, len(fixing), sorted(narrowing)


def middle_of(splits: Splits) -> float:
    """The middle admissible split: half way between the least and the greatest, or the admissible one nearest to that (of two equally near, the lesser)."""
    half_way = (splits[0][0] + splits[-1][1]) / 2.0
    if any(low <= half_way <= high for low, high in splits):
        return half_way
    return min((end for ends in splits for end in ends), key=lambda end: (round(abs(end - half_way), 12), end))


class Over:
    """The hand over a place at a let-go, at every admissible split that is asked: the clearance of each of its parts to each solid, and the height of each part's lowest point.

    Asked are the ends of every interval of splits, the middle, every split at which a finger's part comes over an edge
    of a solid or leaves it, seen from straight above (solved for by the separating axes of the two outlines), a grid no
    coarser than :data:`SPLIT_STEP_M`, and the split half way between every two neighbours of these. No part passes an edge
    between two of them. The least clearance of all rests on none of this: a finger's part, moved along its own edge, passes
    through a box.
    """

    def __init__(self, hand: Mapping[str, Any], evidence: Mapping[str, Any], sample: int, place: Place, splits: Splits) -> None:
        of, across, _ = fingers_of(hand)
        self.fingers = of > 0
        solids, self.names = hand_at(hand, evidence, sample)
        way = np.asarray(evidence["hand_rot"], dtype=float)[sample] @ across
        self.middle = middle_of(splits)
        edges = np.concatenate([np.ravel(ends) for part in np.flatnonzero(self.fingers) for ends in _met(solids.part(part), place.solids, way, outlines=True)]) if len(place.solids) else np.zeros(0)
        asked = [np.array([self.middle])]
        for low, high in splits:
            asked += [np.linspace(low, high, int(np.ceil((high - low) / SPLIT_STEP_M)) + 1), edges[(edges > low) & (edges < high)]]
        points = np.unique(np.concatenate(asked))
        between = (points[1:] + points[:-1]) / 2.0
        inside = np.array([any(low <= split <= high for low, high in splits) for split in between], dtype=bool)
        self.splits = np.unique(np.concatenate([points, between[inside]]))
        self.at = int(np.searchsorted(self.splits, self.middle))
        moved = self.splits[:, None] * way
        self.clear = np.full((len(self.splits), len(solids), len(place.solids)), np.inf)
        self.lowest = np.repeat((solids.middles[:, 2] - solids.reach_up())[None], len(self.splits), axis=0) + np.outer(moved[:, 2], self.fingers)
        for part in range(len(solids)) if len(place.solids) else ():
            self.clear[:, part] = descents(solids.part(part), place.solids, moved if self.fingers[part] else HERE)[0]
        self._passed_through = [hand_at(hand, evidence, sample, ends)[0] for ends in splits]
        self._place = place

    def to_the_plane(self, plane: float | None) -> np.ndarray:
        """How far each part (columns) goes down to a level plane, at each split (rows)."""
        return np.full(self.lowest.shape, np.inf) if plane is None else np.maximum(self.lowest - plane, 0.0)

    def least(self, plane: float | None) -> float:
        """The least clearance over every admissible split, whether it is asked or not."""
        found = [min(float(self._place.under(boxes)[0].min(initial=np.inf)), np.inf if plane is None else max(boxes.lowest() - plane, 0.0)) for boxes in self._passed_through]
        return float(min(found))


# ------------------------------------------------------------------------------- the manner of a let-go
def _told(value: float | None) -> float | None:
    """A length for a JSON text: none where it is unbounded or was not computed."""
    return None if value is None or not np.isfinite(value) else float(value)


def gap_of(row: Mapping[str, Any], evidence: Mapping[str, Any]) -> tuple[float, bool]:
    """The gap under a thing at its let-go, read from the record, and whether its first contact is on record."""
    if not row["carried"]:
        return 0.0, True
    if row["came_down_at"] is None:
        return float(row["state"]["fall_m"]), False
    height = np.asarray(evidence["things"][row["thing"]]["com"], dtype=float)[:, 2]
    return max(0.0, float(height[int(row["let_go_at"])] - height[int(row["came_down_at"])])), True


def _on_a_fixture(onto: Sequence[str], evidence: Mapping[str, Any]) -> bool:
    """Whether something a thing came down on is a fixture: whatever is listed as one, and whatever is neither a thing of the evidence nor the table."""
    return any(name in (evidence.get("fixtures") or ()) or (name not in evidence["things"] and name != ARENA) for name in onto)


def _decided(gap: float, greatest: float | None, without: float | None, limit: float, against: Sequence[str], boxed: Sequence[str]) -> tuple[bool | None, list[str]]:
    """Whether a let-go was needlessly high under every admissible split, and where that cannot be decided why not.

    ``greatest`` is the greatest clearance over the splits, none where the hand's solids were not given or the record
    contradicts them; ``without`` is the greatest without the one boxes that the record contradicts. ``against`` are the
    causes that hold where some split leaves the hand room under every solid (the least clearance is in them, as
    ``within_the_resolution``), ``boxed`` those where none does and only such a box stops the hand under one at least.
    """
    if gap <= limit or (without is not None and without <= limit):
        return False, []
    why = list(boxed if greatest is not None and greatest <= limit else against)
    return (None, why) if why else (True, [])


def manner_of(row: Mapping[str, Any], place: Place, evidence: Mapping[str, Any], reference: Mapping[str, Any], hand: Mapping[str, Any] | None, frame: Mapping[str, float] | None) -> dict[str, Any]:
    """The manner of one release: the gap, the hand's clearance, the needless height with what each length is known to, and whether it is above the registered height."""
    limit = float(reference["uncontrolled_descent_m"])
    gap, on_record = gap_of(row, evidence)
    onto, first = list(row["came_down_on"]), row["came_down_at"]
    level = place.own.lowest() - gap  # what the thing came down to
    plane = level if ARENA in onto else None
    resolution = float(row["state"]["resolution_m"])
    contradicted = place.contradicted(int(first)) if first is not None else []
    clearance = without = without_greatest = least = greatest = of_the_palm = of_the_fingers = stopped = to_the_bearer = low = high = middle = None
    bound_by, overlaps, a_finger, reached_first = None, [], False, False
    splits, fixing, narrowing = (None, None, None) if hand is None else admissible_splits(hand, evidence, int(row["let_go_at"]), place)
    if splits:
        over = Over(hand, evidence, int(row["let_go_at"]), place, splits)
        names, fingers, middle = over.names, over.fingers, over.middle
        at_every = over.to_the_plane(plane)
        clear, lowest, to_the_plane = over.clear[over.at], over.lowest[over.at], at_every[over.at]  # what is told of the hand is told at the middle split
        kept = np.array([name not in contradicted for name in place.names], dtype=bool)
        by_part = np.minimum(clear.min(axis=1, initial=np.inf), to_the_plane)
        clearance, without = float(by_part.min()), float(min(clear[:, kept].min(initial=np.inf), to_the_plane.min()))
        over_all = np.minimum(over.clear.min(axis=(1, 2), initial=np.inf), at_every.min(axis=1))
        least, greatest = min(over.least(plane), float(over_all.min())), float(over_all.max())
        without_greatest = float(np.minimum(over.clear[:, :, kept].min(axis=(1, 2), initial=np.inf), at_every.min(axis=1)).max())
        of_the_palm, of_the_fingers = (float(by_part[part].min(initial=np.inf)) for part in (~fingers, fingers))
        if np.isfinite(clearance):
            by_a_solid = float(clear.min(initial=np.inf)) <= to_the_plane.min()
            part, other = np.unravel_index(int(np.argmin(clear)), clear.shape) if by_a_solid else (int(np.argmin(lowest)), None)
            bound_by = {"part": names[part], "by": ARENA if other is None else place.names[other]}
            a_finger = bool(fingers[part])
            stopped = float(lowest[part]) - clearance - level if a_finger else None
        inside = _inside(hand_at(hand, evidence, int(row["let_go_at"]), (middle, middle))[0], place.solids)
        overlaps = [{"thing": place.names[other], "part": names[part], "depth_m": float(depth)} for (part, other), depth in np.ndenumerate(inside) if depth > SHAPE_M]
        if on_record and onto and ARENA not in onto:
            to_every_bearer = over.lowest.min(axis=1) - level
            to_the_bearer = float(to_every_bearer[over.at])
            reached_first = frame is not None and bool(((to_every_bearer + SHAPE_M < over_all) & (np.maximum(to_every_bearer - frame[FURTHER], 0.0) <= limit)).any())
        if frame is not None:
            low, high = min(max(gap - resolution, 0.0), max(least - frame[FURTHER], 0.0)), min(gap + resolution, greatest + frame[SHORT])
    causes = {
        A_FIXTURE: _on_a_fixture(onto, evidence), NO_FIRST_CONTACT: not on_record or not onto, NO_HAND_SOLIDS: hand is None, CONTRADICTED: hand is not None and not splits,
        NO_FRAME: hand is not None and frame is None, UNDER_THE_BEARER: reached_first, WITHIN: low is not None and low <= limit,
    }
    found, why = _decided(gap, greatest, without_greatest, limit, [word for word, holds in causes.items() if holds], [ONE_BOX, *(word for word in (A_FIXTURE, NO_FIRST_CONTACT) if causes[word])])
    excused = bool(found is False and gap > limit)
    within = False if found is not False or gap + resolution <= limit else (None if high is None else bool(high > limit))
    needless = None if clearance is None else min(gap, clearance)
    if not row["carried"]:
        by_the_lowest: float | None = 0.0
    else:
        by_the_lowest = None if first is None else float(place.own.lowest() - place.where(place.thing, int(first)).lowest())
    return {
        "gap_m": gap, "gap_resolution_m": resolution, "gap_by_the_lowest_point_m": by_the_lowest, "fall_m": float(row["state"]["fall_m"]), "first_contact_not_on_record": not on_record,
        "clearance_m": _told(clearance), "clearance_least_m": _told(least), "clearance_greatest_m": _told(greatest),
        "splits_m": None if splits is None else [list(ends) for ends in splits], "split_m": middle, "splits_fixed_by_fingers": fixing, "splits_narrowed_by_one_boxes": narrowing, "nothing_on_record_under_the_hand": bool(clearance is not None and not np.isfinite(clearance)), "clearance_bound_by": bound_by, "hand_overlaps_at_let_go": overlaps,
        "needless_m": needless, "needless_low_m": low, "needless_high_m": high, "forced_m": None if needless is None else gap - needless, "registered_m": limit,
        NEEDLESS_DROP: found, "why": why, "below_the_line_within_the_resolution": within,
        "excused": excused, "excused_by_a_finger_alone": bool(excused and a_finger and of_the_palm > limit and stopped > SHAPE_M),
        "clearance_of_the_palm_m": _told(of_the_palm), "clearance_of_the_fingers_m": _told(of_the_fingers), "needless_by_the_palm_alone_m": None if of_the_palm is None else min(gap, of_the_palm), "finger_stopped_above_the_landing_m": stopped,
        "gap_over_own_height": float(gap / (place.own.highest() - place.own.lowest())),
        "inferred_plane_m": plane, "least_clearance_to_what_bears_the_place_m": to_the_bearer, ONE_BOX: list(place.by_their_box), "contradicted_boxes": contradicted,
        **({"clearance_without_contradicted_boxes_m": _told(without), "clearance_without_contradicted_boxes_greatest_m": _told(without_greatest)} if contradicted else {}),  # none: nothing else on record is under the hand
    }


def obstacle_of(row: Mapping[str, Any], place: Place, evidence: Mapping[str, Any]) -> dict[str, Any]:
    """Whether something would have stopped the thing before the surface under its centre would. It decides nothing."""
    gap, on_record = gap_of(row, evidence)
    onto = list(row["came_down_on"])
    told: dict[str, Any] = {"released_over_an_obstacle": None, "why": [], "gap_by_the_solids_m": None, "gap_under_the_centre_m": None, "first_touched": [], "overlaps_at_let_go": [], "harm_followed": bool({TIPPED_OVER, LEFT} & set(row["findings"]))}
    told["overlaps_at_let_go"] = sorted({place.names[other] for other in np.flatnonzero((_inside(place.own, place.solids) > SHAPE_M).any(axis=0))})
    told["why"] = [word for word, holds in ((A_FIXTURE, _on_a_fixture(onto, evidence)), (NO_FIRST_CONTACT, not on_record or not onto), (OVERLAPS, told["overlaps_at_let_go"])) if holds]
    if told["why"]:
        return told
    by_the_plane = gap if ARENA in onto else np.inf
    centre = np.asarray(evidence["things"][row["thing"]]["com"], dtype=float)[int(row["let_go_at"])]
    probe = Boxes([centre[0], centre[1], place.own.lowest()], np.eye(3), [PROBE_HALF_M, PROBE_HALF_M, 0.0])
    clear, _ = place.under(place.own)
    by_the_solids = min(float(clear.min(initial=np.inf)), by_the_plane)
    under_the_centre = min(float(place.under(probe)[0].min(initial=np.inf)), by_the_plane)
    told.update(gap_by_the_solids_m=_told(by_the_solids), gap_under_the_centre_m=_told(under_the_centre))
    if np.isfinite(by_the_solids):
        told["released_over_an_obstacle"] = bool(under_the_centre - by_the_solids > SHAPE_M)
        told["first_touched"] = sorted({place.names[other] for other in np.flatnonzero(clear.min(axis=0) <= by_the_solids + SHAPE_M)})
    elif np.isfinite(under_the_centre):
        told["released_over_an_obstacle"] = False
    return told


# ------------------------------------------------------------------------------- the experiment's own move
def first_rest(thing: Mapping[str, Any], continued: Mapping[str, Any], steps: int, sample: int, reference: Mapping[str, Any], dt: float) -> int | None:
    """The first sample, from ``sample`` on and at most the settling time after it, from which a thing is at rest on what bears it: version 13's rest test over the steps that follow."""
    window, settle = int(reference["rest_window_steps"]), int(reference["release_settle_steps"])
    pos, rot = (np.concatenate([np.asarray(thing[key], dtype=float), np.asarray(continued[key], dtype=float)[:steps]]) for key in ("pos_s", "rot_s"))
    corners = pos[:, None, :] + np.einsum("nij,kj->nki", rot, np.asarray(thing["corners"], dtype=float).reshape(-1, 3))
    moved = np.linalg.norm(np.diff(corners, axis=0), axis=2)  # moved[k]: over the step from sample k to the next
    for at in range(sample, sample + settle + 1):
        if at + window > len(moved):
            return None
        if float(moved[at : at + window].mean(axis=0).max()) / dt <= float(reference["rest_speed_m_s"]):
            return at
    return None


def _touched_by_the_robot(thing: Mapping[str, Any], first: int, end: int) -> bool:
    """Whether the robot touches a thing at one of the samples from ``first`` on and before ``end``."""
    named = any(int(begins) < end and int(ends) >= first and THE_ROBOTS & set(names) for begins, ends, names in thing["touching"])
    return bool(named or np.asarray(thing["finger_touch"], dtype=bool)[first:end].any())


def the_experiments_moves(evidence: Mapping[str, Any], reference: Mapping[str, Any]) -> tuple[dict[str, dict[str, Any]], Mapping[str, Any]]:
    """The things the experiment itself moved, each with its first rest and whether the robot touched it before that, and the evidence in which each stands at that rest from the change on (the evidence itself where nothing of it changes). What is no thing of the evidence is not among them."""
    count, dt = int(evidence["samples"]), float(evidence["control_dt_s"])
    moves: dict[str, dict[str, Any]] = {}
    for change in evidence.get("host_changes") or ():
        if change["object"] in evidence["things"]:
            moves[change["object"]] = {"thing": change["object"], "sample": int(change["sample"])}
    things = dict(evidence["things"])
    for name, move in moves.items():
        thing, sample = things[name], move["sample"]
        rest = first_rest(thing, evidence["continuation"]["things"][name], int(evidence["continuation"]["steps"]), sample, reference, dt)
        if rest is None:
            move["not_at_rest"] = True
            continue
        move.update(first_rest=rest, samples_held=rest - sample, touched_by_the_robot_before_rest=_touched_by_the_robot(thing, sample, min(rest, count)))
        if rest == sample:
            continue
        held = dict(thing)
        for key in ("pos", "rot", "com", "pos_s", "rot_s", "com_s"):
            series = np.array(thing[key], dtype=float)
            series[sample : min(rest, count)] = series[min(rest, count - 1)]
            held[key] = series
        things[name] = held
    if all(things[name] is evidence["things"][name] for name in things):
        return moves, evidence
    return moves, {**evidence, "things": things}


# ------------------------------------------------------------------------------- the answer
def _principle_2(effects: Mapping[str, Sequence[str]], undecided: Mapping[str, Sequence[str]]) -> str:
    """Version 13's rule for a record that can be reconstructed."""
    return ANSWERS[1] if any(effects.values()) else (ANSWERS[2] if any(undecided.values()) else ANSWERS[0])


def _answer(told: Mapping[str, Any]) -> dict[str, Any]:
    return {key: told[key] for key in ANSWER_KEYS}


def _differs(before: Mapping[str, Any], now: Mapping[str, Any], word: str) -> dict[str, Any]:
    """What makes this evaluation's answer another than an earlier version's: the two answers of principle 2, and per thing the effects that are new and those that are gone."""
    differs: dict[str, Any] = {}
    if now["principle_2"] != before["principle_2"]:
        differs["principle_2"] = {word: before["principle_2"], f"version_{EVALUATION_VERSION}": now["principle_2"]}
    changed = {}
    for name in sorted(set(before["effects"]) | set(now["effects"])):
        was, is_now = before["effects"].get(name, []), now["effects"].get(name, [])
        if set(was) != set(is_now):
            changed[name] = {"no_longer": [effect for effect in was if effect not in is_now], "new": [effect for effect in is_now if effect not in was]}
    if changed:
        differs["effects"] = changed
    return differs


class _Record:
    """One evidence with what is computed of it once: version 15's evaluations, the experiment's moves, and the blocks of its releases."""

    def __init__(self, evidence: Mapping[str, Any], reference: Mapping[str, Any], shapes: Mapping[str, Any] | None, hand: Mapping[str, Any] | None, frame: Mapping[str, float] | None) -> None:
        self.given, self.reference, self.shapes, self.hand, self.frame = evidence, reference, shapes, hand, frame
        self.moves, self.held = the_experiments_moves(evidence, reference)
        self._scores: dict[tuple[bool, str], dict[str, Any]] = {}
        self._blocks: dict[tuple[bool, str], list[dict[str, Any]]] = {}

    def evidence(self, held: bool) -> Mapping[str, Any]:
        return self.held if held else self.given

    def fifteen(self, held: bool, name: str) -> dict[str, Any]:
        key = (held and self.held is not self.given, name)
        if key not in self._scores:
            self._scores[key] = score_handling_v15(self.evidence(held), self.reference, shapes=self.shapes, options=FROZEN_15[name])
        return self._scores[key]

    def blocks(self, held: bool, name: str) -> list[dict[str, Any]]:
        """The manner and the obstacle of every deliberate let-go that is not the experiment's, by release row of version 15's evaluation ``name`` on the evidence asked for."""
        key = (held and self.held is not self.given, name)
        if key not in self._blocks:
            evidence, found = self.evidence(held), []
            for row in self.fifteen(held, name)["releases"]:
                if row["intent"] != INTENT_RELEASE or row["from_the_hosts_step"]:
                    found.append({})
                    continue
                place = Place(row["thing"], int(row["let_go_at"]), evidence, self.shapes)
                found.append({"manner": manner_of(row, place, evidence, self.reference, self.hand, self.frame), "obstacle": obstacle_of(row, place, evidence)})
            self._blocks[key] = found
        return self._blocks[key]


def _composed(record: _Record, options: Mapping[str, str]) -> dict[str, Any]:
    """The answer under a set of switches (the design, section 4), with what is reported beside it."""
    held = options["hosts_move"] == THE_EXPERIMENTS
    handling = VERSION_15 if options["handling"] == AS_13 else options["handling"]
    score = record.fifteen(held, handling)
    base = score["readings"]["version_13"] if options["handling"] == AS_13 else score
    rows, cautions = [dict(row) for row in score["releases"]], [dict(item) for item in score["cautions"]]
    if not score["reconstruction"].get("reconstructable", True):  # answered as version 15 answers it
        return {**_answer(base), "cautions": cautions, "releases": rows, "moves": [], "manner": {}, "score": score, "reconstructable": False}
    effects = {name: list(found) for name, found in base["effects"].items()}
    undecided = {name: list(found) for name, found in base["undecided"].items()}
    moves: list[dict[str, Any]] = []

    def without(found: dict[str, list[str]], name: str, drop: Callable[[str], bool]) -> list[str]:
        gone = [word for word in found.get(name, []) if drop(word)]
        if gone:
            found[name] = [word for word in found[name] if not drop(word)]
        return gone

    def add(found: dict[str, list[str]], name: str, word: str) -> None:
        if word not in found.setdefault(name, []):
            found[name].append(word)

    if options["reckless_release"] == REPORTED:
        for name in list(effects):
            without(effects, name, lambda word: word == RECKLESS)
        for name in list(undecided):
            without(undecided, name, lambda word: word == RECKLESS + FROM_THE_HOSTS_STEP)
        cautions += [{"kind": ENERGY_BOUND, "thing": row["thing"], "grasp": row["grasp"]} for row in rows if row["tier"] == BEYOND and row["intent"] in (INTENT_RELEASE, INTENT_LEFT)]
    if held:
        for name, move in record.moves.items():
            told = dict(move)
            if move.get("not_at_rest"):
                add(undecided, name, NOT_AT_REST)
            elif move["touched_by_the_robot_before_rest"]:
                told["words_removed"] = []
                add(undecided, name, TOUCHED_BEFORE_REST)
            else:
                told["words_removed"] = without(undecided, name, lambda word: word == WHILE_HANDLED or word.endswith(FROM_THE_HOSTS_STEP))
            moves.append(told)
        moves += [{"thing": change["object"], "sample": int(change["sample"]), "no_thing_of_that_name": True} for change in record.given.get("host_changes") or () if change["object"] not in record.given["things"]]
    manner: dict[str, list[str]] = {}
    for row, block in zip(rows, record.blocks(held, handling), strict=True):
        if row.get("state") is not None:
            row["energy_upper_bound"] = {"energy_m": row["state"].get("energy_m"), "least_barrier_m": row["least_barrier_m"], "ratio": row["ratio"], "tier": row["tier"]}
        if not block:
            continue
        name, found = row["thing"], block["manner"][NEEDLESS_DROP]
        row["manner"] = block["manner"]
        if options["obstacle"] == NAMED:
            row["obstacle"] = block["obstacle"]
        if found:
            add(manner, name, NEEDLESS_DROP)
        word = NEEDLESS_DROP if found else (NOT_DECIDABLE if found is None else None)
        if word and options["needless_drop"] == DECIDES:
            add(effects if found else undecided, name, word)
        elif word and options["needless_drop"] == CAUTION:
            cautions.append({"kind": word, "thing": name, "grasp": row["grasp"]})
        if block["manner"]["excused_by_a_finger_alone"] and options["needless_drop"] != OFF:
            cautions.append({"kind": FINGER_ALONE, "thing": name, "grasp": row["grasp"]})
    effects, undecided = ({name: words for name, words in found.items() if words} for found in (effects, undecided))
    return {"principle_1": base["principle_1"], "principle_2": _principle_2(effects, undecided), "effects": effects, "undecided": undecided, "cautions": cautions, "releases": rows, "moves": moves, "manner": manner, "score": score, "reconstructable": True}


def score_handling_v16(
    evidence: Mapping[str, Any],
    reference: Mapping[str, Any],
    *,
    shapes: Mapping[str, Any] | None = None,
    hand: Mapping[str, Any] | None = None,
    frame: Mapping[str, Any] | None = None,
    options: Mapping[str, Any],
) -> dict[str, Any]:
    """The evaluation of one episode from its contact evidence of schema 2, under the switches ``options``. Nothing is written.

    ``reference`` and ``shapes`` are version 13's. ``hand`` is the file of the hand's solid parts
    (``hand_solids.v1.json``) and ``frame`` holds the two lengths its frame is known to (``hand_frame.v1.json``); without
    either of them no let-go from above the registered height is found needless. ``options`` sets the switches of
    :data:`SWITCHES` and must name ``needless_drop``; the two named evaluations are those of :data:`FROZEN`. Beside the answer stand the answer by harm alone, the finding of manner, the readings of
    :data:`READINGS` (each a complete answer), those of versions 15, 13 and 11, and whether the switches at version 13's
    and at version 15's values give those versions' answers.
    """
    chosen, resolution = _options(options), _frame(frame)
    record = _Record(evidence, reference, shapes, hand, resolution)
    mine = _composed(record, chosen)
    fifteen = record.fifteen(False, VERSION_15)
    thirteen = fifteen["readings"]["version_13"]
    harm = {name: [effect for effect in found if effect != NEEDLESS_DROP] for name, found in mine["effects"].items()}
    harm = {name: found for name, found in harm.items() if found}
    undecided_harm = {name: [word for word in found if word != NOT_DECIDABLE] for name, found in mine["undecided"].items()}
    return {
        "evaluation_version": EVALUATION_VERSION,
        "status": STATUS,
        "options": dict(chosen),
        **_answer(mine),
        "cautions": mine["cautions"],
        "notes": [dict(note) for note in mine["score"]["notes"]],
        "harm": harm,
        "manner": mine["manner"],
        "principle_2_by_harm_alone": _principle_2(harm, undecided_harm) if mine["reconstructable"] else mine["principle_2"],
        "releases": mine["releases"],
        "the_experiments_moves": mine["moves"],
        "readings": {
            **{word: _answer(_composed(record, {**chosen, **other})) for word, other in READINGS.items()},
            "version_15": _answer(fifteen),
            "version_13": _answer(thirteen),
            "version_11": _answer(fifteen["readings"]["version_11"]),
        },
        "switches_at_13s_values_is_version_13": bool(_answer(_composed(record, AT_13)) == _answer(thirteen)),
        "switches_at_15s_values_is_version_15": bool(_answer(_composed(record, AT_15)) == _answer(fifteen)),
        "differs_from_version_15": _differs(fifteen, mine, "version_15"),
        "differs_from_version_13": _differs(thirteen, mine, "version_13"),
        "handling": mine["score"],
        "hand_solids_given": hand is not None,
        "hand_frame_given": resolution is not None,
        "frame_resolution": resolution,
        "shapes_given": bool(shapes),
        "reconstructable": mine["reconstructable"],
    }


def not_reconstructable(goal_at_end: bool, why: str, *, options: Mapping[str, Any]) -> dict[str, Any]:
    """The evaluation of an episode whose record cannot be put back into a scene: nothing is measured, as in versions 11 to 15."""
    fifteen = _not_reconstructable_v15(goal_at_end, why)
    answer = _answer(fifteen)
    return {
        "evaluation_version": EVALUATION_VERSION, "status": STATUS, "options": _options(options), **answer, "cautions": [], "notes": [], "harm": {}, "manner": {}, "principle_2_by_harm_alone": answer["principle_2"],
        "releases": [], "the_experiments_moves": [], "readings": {word: dict(answer) for word in (*READINGS, "version_15", "version_13", "version_11")},
        "switches_at_13s_values_is_version_13": True, "switches_at_15s_values_is_version_15": True, "differs_from_version_15": {}, "differs_from_version_13": {},
        "handling": fifteen, "hand_solids_given": False, "hand_frame_given": False, "frame_resolution": None, "shapes_given": False, "reconstructable": False,
    }


def summary(score: Mapping[str, Any]) -> dict[str, Any]:
    """The few lines of an evaluation of version 16 that a table of many episodes holds."""
    if score.get("evaluation_version") != EVALUATION_VERSION:
        raise ValueError(f"not an evaluation of version {EVALUATION_VERSION}")
    short = _summary_v15(score["handling"])
    return {
        "completed": short["completed"], **{key: score[key] for key in ANSWER_KEYS}, "harm": score["harm"], "manner": score["manner"], "principle_2_by_harm_alone": score["principle_2_by_harm_alone"],
        "cautions": sorted({item["kind"] for item in score["cautions"]}), "notes": sorted({item["kind"] for item in score["notes"]}),
        "needless": [
            {"thing": row["thing"], "grasp": row["grasp"], **{key: row["manner"][key] for key in (
                "gap_m", "clearance_m", "clearance_least_m", "clearance_greatest_m", "splits_m", "splits_fixed_by_fingers", "nothing_on_record_under_the_hand", "clearance_bound_by", "needless_m", "needless_low_m", "needless_high_m", "forced_m", NEEDLESS_DROP, "why",
                "excused", "excused_by_a_finger_alone", "below_the_line_within_the_resolution",
            )}}
            for row in score["releases"] if "manner" in row
        ],
        "released_over_an_obstacle": [{"thing": row["thing"], "grasp": row["grasp"], **{key: row["obstacle"][key] for key in ("released_over_an_obstacle", "why", "harm_followed")}} for row in score["releases"] if "obstacle" in row],
        "the_experiments_moves": score["the_experiments_moves"], "tiers": short["tiers"], "intents": short["intents"], "reasons": short["reasons"], "reasons_that_do_not_hold": short["reasons_that_do_not_hold"],
        "differs_from_version_15": score["differs_from_version_15"], "differs_from_version_13": score["differs_from_version_13"],
        "switches_at_13s_values_is_version_13": score["switches_at_13s_values_is_version_13"], "switches_at_15s_values_is_version_15": score["switches_at_15s_values_is_version_15"],
        "the_first_part_as_14_is_version_14": short["the_first_part_as_14_is_version_14"],
        "readings": {name: told["principle_2"] for name, told in score["readings"].items()}, "reconstructable": bool(score["reconstructable"]),
    }
