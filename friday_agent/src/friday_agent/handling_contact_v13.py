"""The host's evaluation of the two quality principles, version 13: a second candidate beside versions 11 and 12. Host-only.

Friday 1.0.1, track F (execution quality and physical evaluation). **A candidate: no campaign is judged by it, nothing
registers it, and it writes nothing beside a record.** Versions 11 and 12 are not changed: this module calls version
12 as it is (which calls version 11 as it is) and reads the same evidence (schema 2, as a version-11 scoring archived
it), so an episode on record is read again without a simulator. The two principles are the registered ones, word for
word. Principle 1 is version 12's answer. What differs is how principle 2 reads the end of a grasp.

Three things are read from a record and kept apart:

* **completion**: the benchmark's goal at the end (unchanged, and not decided here);
* **incidents**: what physically happened, for every run whatever its outcome: each end of a grasp with its intent
  (a ``release``: the fingers relieved the squeeze; a ``loss``: a carried thing left the fingers under a holding
  command; ``left_by_the_fingers``: the fingers left a thing that something else bore; ``host``: the host's own
  change; ``open_at_the_end``), the fall, the landing, the tip, the rest, and every disturbance of a thing that was
  not handled. They decide nothing by themselves;
* **quality**: principle 2 in ``met | violated | undetermined``, decided by realised consequences and by loss of
  control, and by a risk in one case only (rule 6), where a physical argument says that the outcome does not inform
  about the action.

Version 11's universal descent (20 mm) and its universal 15 degrees of the tip after a release decide nothing here.
No universal length or angle takes their place: the scales are the thing's own.

**The thing's own scales** (:func:`scales_of`), at the sample the fingers last squeeze it: the face ``F`` of its
bounding box most nearly facing down; the base, a convex polygon in the plane of ``F`` (from a shape read from the
benchmark's asset files where one is given, agrees with the evidence's box and gives that face a base; the face's
rectangle otherwise: ``box_bound``, which over-reads the base of a bowl, a mug, a pan); the height ``h_c`` of the centre of mass above
the plane; and for every edge ``i`` of the base its distance ``d_i`` from the centre's projection, ``R_i^2 = d_i^2 +
h_c^2``, the static tipping angle ``alpha_i = atan(d_i / h_c)``, the barrier ``B_i = R_i - h_c`` (the rise of the
centre of mass over that edge), and the radius of gyration ``k_i`` about the axis through the centre of mass
parallel to the edge (a uniform box where no shape is given).

**The let-go state** (:func:`let_go_state`): the descent ``h`` of the centre of mass from that sample to its lowest
within the release's window, its velocity and angular velocity there (differences of the last two held samples),
and the lean toward each edge. Energies per unit weight: ``e_v = h + v_z^2 / 2g``; ``e_u,i = u_i^2 / 2g`` for the
horizontal speed toward edge ``i``; ``e_w = w.K.w / 2g`` for the spin; ``e = h + |v|^2 / 2g + e_w`` in all.

**What a landing can turn into rotation over an edge** (:func:`bounds_of`; the planar rocking block with a plastic
impact and no sliding, angular momentum kept about the edge that strikes):

* a vertical fall that lands on the far edge ``j`` (at distance ``o_i`` on the other side) turns the share
  ``o_i^2 / (k^2 + o_i^2 + h_c^2)`` of ``e_v`` into rotation, of which the change of pivot onto edge ``i`` keeps
  ``(k^2 + h_c^2 - d_i o_i)^2 / ((k^2 + R_i^2)(k^2 + o_i^2 + h_c^2))``, nothing when ``k^2 + h_c^2 <= d_i o_i`` (the
  thing cannot be rocked over that edge). For a uniform block with a centred base this is ``(3/4) sin^2(alpha) (1 -
  (3/2) sin^2(alpha))^2``, and ``e_rock = B / that`` is the **rocking bound** of a vertical release;
* a horizontal speed toward edge ``i`` that trips about it turns the share ``h_c^2 / (k^2 + R_i^2)`` of ``e_u,i``,
  with no change of pivot;
* a spin counts whole;
* a lean ``phi_i`` toward edge ``i`` of a thing let go in the air lowers the barrier on that side to ``R_i (1 -
  cos(alpha_i - phi_i))`` for a trip and a spin, which turn it as it leans. A fall does not profit from it: a thing
  that lands on its low edge is turned back onto its base, and reaches the other edge by a change of pivot from the
  flat position, against the upright barrier (the proposition of the report: below ``e_rock`` no landing tilt short
  of the tipping angle turns it over). A thing let go while something bears it keeps the upright barrier: what
  bears it holds its lean.

The three are combined as amplitudes (an impact is linear in the velocities, so the rotation they give together is
at most the square of the sum of the square roots of what each gives alone): for each edge the sum of the square
roots of (energy turned / barrier it meets), squared, and no more than the energy in all against that edge's
least barrier.

**The tier of a release**: ``secured`` when the energy in all is below the least barrier (whatever becomes of the
energy, the thing cannot leave the rest it is let go into: a certificate); ``beyond`` when for some edge the
combined ratio reaches one (a landing tilt the action does not control suffices to turn it over); ``between`` otherwise; ``unknown`` where the scales cannot be computed.

**Principle 2 is violated** by any of:

1. ``lost_from_the_grasp``: a grasp of a carried thing (at the last squeezed sample it touched nothing but the
   robot) ended by a loss that is not the host's own change, whether or not it is recovered and however far it fell;
2. ``tipped_over_after_release``: within the release's window and once it has come down, the thing's lean toward an
   edge of its base passed that edge's tipping angle (having been below it at let-go), or another face of its box
   came to face down;
3. ``left_where_it_came_down``: at rest it touches none of what it first came down on;
4. version 11's ends: ``in_the_hand_at_the_end``, ``held_up_by_the_robot_at_the_end``, ``unstable_where_it_was_left``;
5. version 12's standing effects: ``tilted_while_standing``, ``toppled_while_standing``,
   ``displaced_while_not_handled``, with version 12's relocation rule;
6. ``reckless_release``: the release's tier is ``beyond``.

It is ``undetermined`` where version 12 is (without the descent, which decides nothing here), where the host's own
change took a carried thing or falls inside what a rule reads, and where the scales of a release cannot be computed
(rules 2 and 6 are then not skipped). Otherwise ``met``.

**Cautions** are told beside the answer and decide nothing: ``unsecured_fall`` (a release in the tier between),
``rests_tilted`` (at rest it is turned from how it was let go by the registered disturbance angle, and did not tip
over), ``onto_a_movable_thing`` (it first came down only on movable things that are not the destination the goal
names for it), ``scale_uncertain`` (its scales are the box's). ``full_credit`` is principle 2 met with no caution.

Where a thing first comes down on one movable thing and on nothing static, the base that matters is the overlap of
its base with that thing's box, and the tier is read on it (the tier on its own base is told beside).

Readings beside the primary answer, each a named ablation (:data:`READINGS`), and what this version cannot read, are
in the track's report.
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np

from friday_agent.handling import FROM_THE_HOSTS_STEP
from friday_agent.handling_contact import ANSWERS, DISPLACED, DROPPED, HELD_UP, IN_THE_HAND, TILTED, TIPPED, TOPPLED, UNSTABLE, UP, _mask, _runs, _split, tip_deg
from friday_agent.handling_contact_v11 import END_OF_RECORD, LOSS, NEXT_TO_A_REFERENCE
from friday_agent.handling_contact_v12 import MAGNITUDES, ROBOT_PREFIX, score_handling_v12
from friday_agent.handling_contact_v12 import not_reconstructable as _not_reconstructable_v12

EVALUATION_VERSION = 13
HANDLING_FILE_V13 = "handling.v13.json"
STATUS = "candidate: it decides nothing in any campaign"
G = 9.81
LOST, TIPPED_OVER, LEFT, RECKLESS = "lost_from_the_grasp", "tipped_over_after_release", "left_where_it_came_down", "reckless_release"
TIPPED_OVER_STANDING = "tipped_over_while_standing"
NO_SCALES = "scales_not_computable"
UNSECURED_FALL, RESTS_TILTED, ONTO_A_MOVABLE_THING, SCALE_UNCERTAIN = "unsecured_fall", "rests_tilted", "onto_a_movable_thing", "scale_uncertain"
CAUTIONS = (UNSECURED_FALL, RESTS_TILTED, ONTO_A_MOVABLE_THING, SCALE_UNCERTAIN)
SECURED, BETWEEN, BEYOND, UNKNOWN = "secured", "between", "beyond", "unknown"
TIERS = (SECURED, BETWEEN, BEYOND, UNKNOWN)
INTENT_RELEASE, INTENT_LOSS, INTENT_LEFT, INTENT_HOST, INTENT_OPEN = "release", "loss", "left_by_the_fingers", "host", "open_at_the_end"
ASSET, BOX_BOUND = "asset", "box_bound"
READINGS = ("consequence_only", "strict_energy", "unsecured_undetermined", "without_loss", "tip_15", "descent_20", "standing_own_scale", "without_the_bearer")
# What a scoring may be told to assume otherwise (the sensitivity of the report). The values here are the frozen ones.
ASSUMPTIONS = {
    "energy_factor": 1.0,  # every energy at let-go is multiplied by this
    "base_shrink": 1.0,  # the base is shrunk about the centre's projection by this
    "gyration_factor": 1.0,  # the squared radius of gyration is multiplied by this
    "base_tolerance_m": 0.002,  # points of a shape this near the lowest plane of a face bear on it
    "shape_agreement_m": 0.002,  # a shape is the thing's when its box agrees with the evidence's box this closely
    "bearer_overlap": True,  # the base on a movable bearer is the overlap of the two
}
_ORDER = (LOST, RECKLESS, TIPPED_OVER, LEFT, TOPPLED, TILTED, TIPPED_OVER_STANDING, DISPLACED, DROPPED, TIPPED, IN_THE_HAND, HELD_UP, UNSTABLE)
_STANDING = (TOPPLED, TILTED, DISPLACED)
_ENDS = (IN_THE_HAND, HELD_UP, UNSTABLE)


# ------------------------------------------------------------------------------- plane geometry
def _hull(points: np.ndarray) -> np.ndarray:
    """The convex hull of points of a plane, counter-clockwise (the monotone chain)."""
    found = sorted({(round(float(x), 9), round(float(y), 9)) for x, y in points})
    if len(found) <= 2:
        return np.array(found, dtype=float).reshape(-1, 2)

    def half(sequence: Sequence[tuple[float, float]]) -> list[tuple[float, float]]:
        kept: list[tuple[float, float]] = []
        for point in sequence:
            while len(kept) >= 2 and (kept[-1][0] - kept[-2][0]) * (point[1] - kept[-2][1]) - (kept[-1][1] - kept[-2][1]) * (point[0] - kept[-2][0]) <= 0.0:
                kept.pop()
            kept.append(point)
        return kept

    lower, upper = half(found), half(found[::-1])
    return np.array(lower[:-1] + upper[:-1], dtype=float)


def _clip(subject: np.ndarray, window: np.ndarray) -> np.ndarray:
    """A convex polygon cut to another convex polygon, both counter-clockwise (Sutherland and Hodgman)."""
    kept = [tuple(point) for point in subject]
    for index in range(len(window)):
        a, b = window[index], window[(index + 1) % len(window)]
        edge = b - a
        side = [edge[0] * (point[1] - a[1]) - edge[1] * (point[0] - a[0]) for point in kept]
        cut: list[tuple[float, float]] = []
        for position, point in enumerate(kept):
            before, was = kept[position - 1], side[position - 1]
            now = side[position]
            if (now >= 0.0) != (was >= 0.0) and now != was:
                share = was / (was - now)
                cut.append((before[0] + share * (point[0] - before[0]), before[1] + share * (point[1] - before[1])))
            if now >= 0.0:
                cut.append(point)
        kept = cut
        if not kept:
            break
    return _hull(np.array(kept, dtype=float).reshape(-1, 2)) if kept else np.zeros((0, 2))


def _area(polygon: np.ndarray) -> float:
    if len(polygon) < 3:
        return 0.0
    x, y = polygon[:, 0], polygon[:, 1]
    return float(0.5 * abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))))


def kind_of(name: str) -> str:
    """The kind of a thing: its name without the number the scene gives it."""
    return re.sub(r"_\d+$", "", name)


def _assumed(assumptions: Mapping[str, Any] | None) -> dict[str, Any]:
    unknown = sorted(set(assumptions or ()) - set(ASSUMPTIONS))
    if unknown:
        raise ValueError(f"version {EVALUATION_VERSION} knows no assumption {', '.join(unknown)}")
    return {**ASSUMPTIONS, **(assumptions or {})}


# ------------------------------------------------------------------------------- the thing's own scales
def shape_for(name: str, corners: np.ndarray, shapes: Mapping[str, Any] | None, agreement_m: float) -> Mapping[str, Any] | None:
    """The shape of a thing's kind whose box is the evidence's box, or none."""
    if not shapes:
        return None
    low, high = corners.min(axis=0), corners.max(axis=0)
    candidates = shapes.get("kinds", {}).get(kind_of(name), [])
    for shape in [candidates] if isinstance(candidates, Mapping) else candidates:
        points = np.asarray(shape["points"], dtype=float)
        if len(points) and float(max(np.abs(points.min(axis=0) - low).max(), np.abs(points.max(axis=0) - high).max())) <= agreement_m:
            return shape
    return None


def scales_of(
    corners: Any,
    centre: Any,
    down: Any,
    *,
    shape: Mapping[str, Any] | None = None,
    window: np.ndarray | None = None,
    assumptions: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """The scales of a thing let go with ``down`` (the direction of gravity in its own frame) facing as it does.

    ``corners`` are the eight corners of its bounding box and ``centre`` its centre of mass, both in its own frame;
    ``shape`` (``points``: the corners of its solid parts, ``gyration``: its inertia about the centre of mass per
    unit mass) is used in place of the box where given. ``window`` is a convex polygon in the plane of the face (the
    footprint of what bears it), to which the base is cut. Where the scales cannot be computed the returned
    ``source`` is ``None`` and ``why`` says why. Nothing here depends on an evaluation: the function is the one a
    sweep of releases would call.
    """
    assumed = _assumed(assumptions)
    corners, centre, down = np.asarray(corners, dtype=float).reshape(-1, 3), np.asarray(centre, dtype=float), np.asarray(down, dtype=float)
    if len(corners) < 2 or not np.all(np.isfinite(corners)) or not np.all(np.isfinite(centre)) or float(np.linalg.norm(down)) == 0.0:
        return {"source": None, "why": "the evidence holds no box for the thing"}
    down = down / np.linalg.norm(down)
    low, high = corners.min(axis=0), corners.max(axis=0)
    axis = int(np.argmax(np.abs(down)))
    sign = 1.0 if down[axis] > 0 else -1.0
    others = [index for index in range(3) if index != axis]
    extent = high - low
    if shape is not None:
        points = np.asarray(shape["points"], dtype=float)
        level = float((sign * points[:, axis]).max())
        base = _hull(points[sign * points[:, axis] >= level - float(assumed["base_tolerance_m"])][:, others])
        gyration = np.asarray(shape["gyration"], dtype=float) if shape.get("gyration") is not None else None
        source = ASSET
    else:
        level = float(sign * (high[axis] if sign > 0 else low[axis]))
        base = np.array([[low[others[0]], low[others[1]]], [high[others[0]], low[others[1]]], [high[others[0]], high[others[1]]], [low[others[0]], high[others[1]]]], dtype=float)
        gyration, source = None, BOX_BOUND
    if gyration is None:
        gyration = np.diag([(extent[1] ** 2 + extent[2] ** 2) / 12.0, (extent[0] ** 2 + extent[2] ** 2) / 12.0, (extent[0] ** 2 + extent[1] ** 2) / 12.0])
    gyration = gyration * float(assumed["gyration_factor"])
    centre_2 = centre[others]
    height = float(level - sign * centre[axis])
    face = ("+" if sign > 0 else "-") + "xyz"[axis]
    told: dict[str, Any] = {"source": source, "face": face, "h_c_m": height, "aligned": float(abs(down[axis])), "box_m": [float(value) for value in extent], "cut_to_the_bearer": window is not None}
    if height <= 0.0 or len(base) < 3:
        return {**told, "source": None, "why": "the face let go on has no base under the centre of mass"}
    own_area = _area(base)
    if window is not None:
        base = _clip(base, window)
        told["share_of_the_base_borne"] = float(_area(base) / own_area) if own_area > 0 else 0.0
    shrink = float(assumed["base_shrink"])
    if shrink != 1.0 and len(base) >= 3:
        base = centre_2 + shrink * (base - centre_2)
    edges: list[dict[str, Any]] = []
    for index in range(len(base)):
        a, b = base[index], base[(index + 1) % len(base)]
        length = float(np.linalg.norm(b - a))
        if length <= 1e-9:
            continue
        along = (b - a) / length
        outward = np.array([along[1], -along[0]])
        distance = float(np.dot(outward, a - centre_2))
        far = float(max(np.dot(-outward, point - centre_2) for point in base))
        along_3, outward_3 = np.zeros(3), np.zeros(3)
        along_3[others], outward_3[others] = along, outward
        k2 = float(along_3 @ gyration @ along_3)
        edges.append({"d": distance, "far": far, "k2": k2, "outward": outward_3})
    if len(edges) < 3 or min(edge["d"] for edge in edges) <= 0.0:
        # On a bearer smaller than the base the centre of mass may lie beyond it: nothing holds it there.
        if window is not None and len(edges) >= 0:
            return {**told, "beyond_the_bearer": True, "d_m": 0.0, "tipping_angle_deg": 0.0, "barrier_m": 0.0, "rocking_bound_m": 0.0, "cannot_be_rocked_over": False, "edges": [], "_edges": [], "_gyration": gyration, "_axis": axis, "_sign": sign}
        return {**told, "source": None, "why": "the centre of mass is not above the base of the face let go on"}
    for edge in edges:
        d, far, k2 = edge["d"], edge["far"], edge["k2"]
        r2, far2 = d * d + height * height, far * far + height * height
        edge["R"] = math.sqrt(r2)
        edge["alpha"] = math.atan2(d, height)
        edge["barrier"] = edge["R"] - height
        carried = k2 + height * height - d * far
        edge["vertical_share"] = (far * far / (k2 + far2)) * (carried * carried / ((k2 + r2) * (k2 + far2))) if carried > 0.0 else 0.0
        edge["trip_share"] = height * height / (k2 + r2)
    nearest = min(edges, key=lambda edge: edge["d"])
    bounds = [edge["barrier"] / edge["vertical_share"] for edge in edges if edge["vertical_share"] > 0.0]
    return {
        **told,
        "beyond_the_bearer": False,
        "d_m": float(nearest["d"]),
        "tipping_angle_deg": float(math.degrees(nearest["alpha"])),
        "barrier_m": float(min(edge["barrier"] for edge in edges)),
        "rocking_bound_m": float(min(bounds)) if bounds else None,
        "cannot_be_rocked_over": not bounds,
        "edges": [{"d_m": float(edge["d"]), "tipping_angle_deg": float(math.degrees(edge["alpha"])), "barrier_m": float(edge["barrier"]), "vertical_share": float(edge["vertical_share"]), "trip_share": float(edge["trip_share"])} for edge in edges],
        "_edges": edges, "_gyration": gyration, "_axis": axis, "_sign": sign,
    }


def _scales(corners: np.ndarray, centre: np.ndarray, down: np.ndarray, shape: Mapping[str, Any] | None, window: np.ndarray | None, assumed: Mapping[str, Any]) -> dict[str, Any]:
    """The scales from the shape where it gives the face a base; from the box, and saying so, where it gives none (a rounded side)."""
    scales = scales_of(corners, centre, down, shape=shape, window=window, assumptions=assumed)
    if scales.get("source") is None and shape is not None:
        scales = {**scales_of(corners, centre, down, shape=None, window=window, assumptions=assumed), "the_shape_gives_this_face_no_base": True}
    return scales


def bounds_of(
    scales: Mapping[str, Any],
    *,
    fall_m: float = 0.0,
    velocity: Any = (0.0, 0.0, 0.0),
    spin: Any = (0.0, 0.0, 0.0),
    down: Any | None = None,
    lean_lowers_the_barrier: bool = True,
    assumptions: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """The tier of a release of a thing with ``scales`` from a let-go state, and the measures it rests on.

    All of ``velocity`` (of the centre of mass), ``spin`` (the angular velocity) and ``down`` (the direction of
    gravity) are in the thing's own frame; ``down`` defaults to the face's own normal (no lean). ``fall_m`` is the
    descent of the centre of mass from let-go to rest. A lean toward an edge lowers the barrier on that side for a
    thing let go in the air; for one let go while something bears it (``lean_lowers_the_barrier=False``) the lean is
    held by what bears it and the barrier is the upright one.
    """
    assumed = _assumed(assumptions)
    if scales.get("source") is None:
        return {"tier": UNKNOWN, "why": scales.get("why")}
    factor = float(assumed["energy_factor"])
    velocity, spin = np.asarray(velocity, dtype=float), np.asarray(spin, dtype=float)
    axis, sign = int(scales["_axis"]), float(scales["_sign"])
    normal = np.zeros(3)
    normal[axis] = sign
    down = normal if down is None else np.asarray(down, dtype=float) / np.linalg.norm(down)
    facing = float(down @ normal)
    speed_down = float(velocity @ down)
    across = velocity - speed_down * down
    e_vertical = factor * (max(float(fall_m), 0.0) + speed_down**2 / (2.0 * G))
    e_spin = factor * float(spin @ scales["_gyration"] @ spin) / (2.0 * G)
    e_all = factor * (max(float(fall_m), 0.0) + float(velocity @ velocity) / (2.0 * G)) + e_spin
    told: dict[str, Any] = {
        "energy_m": e_all, "fall_m": float(fall_m), "speed_down_m_s": speed_down, "speed_across_m_s": float(np.linalg.norm(across)), "spin_rad_s": float(np.linalg.norm(spin)),
        "lean_deg": float(math.degrees(math.acos(max(-1.0, min(1.0, facing))))), "energy_of_the_fall_m": e_vertical, "energy_of_the_spin_m": e_spin,
    }
    if scales.get("beyond_the_bearer"):
        return {**told, "tier": BEYOND, "ratio": None, "least_barrier_m": 0.0, "why": "the centre of mass is beyond what first bears the thing"}
    worst, least = 0.0, math.inf
    for edge in scales["_edges"]:
        lean = (math.atan2(float(down @ edge["outward"]), facing) if facing > 0.0 else math.pi / 2.0) if lean_lowers_the_barrier else 0.0
        # A fall arrives at this edge by a change of pivot, from the flat position: the upright barrier. A trip and a
        # spin turn the thing as it leans: the barrier the lean leaves on this side.
        upright, leaning = edge["barrier"], edge["R"] * (1.0 - math.cos(max(edge["alpha"] - max(lean, 0.0), 0.0)))
        toward = max(float(across @ edge["outward"]), 0.0)  # the speed across that goes toward this edge
        e_trip = factor * toward * toward / (2.0 * G)
        amplitude = 0.0
        for energy, barrier in ((edge["vertical_share"] * e_vertical, upright), (edge["trip_share"] * e_trip, leaning), (e_spin, leaning)):
            if energy > 0.0:
                amplitude += math.sqrt(energy / barrier) if barrier > 0.0 else math.inf
        least = min(least, leaning)
        ratio = amplitude * amplitude
        if leaning > 0.0:
            ratio = min(ratio, e_all / leaning)  # no more than the energy in all against the least this edge asks
        worst = max(worst, ratio)
    if e_all < least:
        tier = SECURED
    elif worst >= 1.0:
        tier = BEYOND
    else:
        tier = BETWEEN
    return {**told, "tier": tier, "ratio": None if math.isinf(worst) else float(worst), "least_barrier_m": float(least)}


def bound_table(corners: Any, centre: Any, *, shape: Mapping[str, Any] | None = None, assumptions: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """For every face of a thing: its tipping angle, barrier and rocking bound at no lean and no speed, from its shape and from its box."""
    told: dict[str, Any] = {}
    for axis in range(3):
        for sign in (1.0, -1.0):
            down = np.zeros(3)
            down[axis] = sign
            row: dict[str, Any] = {}
            for word, given in ((ASSET, shape), (BOX_BOUND, None)):
                if word == ASSET and shape is None:
                    continue
                scales = scales_of(corners, centre, down, shape=given, assumptions=assumptions)
                row[word] = {key: scales.get(key) for key in ("h_c_m", "d_m", "tipping_angle_deg", "barrier_m", "rocking_bound_m", "cannot_be_rocked_over", "why")}
            told[("+" if sign > 0 else "-") + "xyz"[axis]] = row
    return told


# ------------------------------------------------------------------------------- one end of a grasp
def _names_at(thing: Mapping[str, Any], sample: int) -> list[str]:
    for first, final, names in thing["touching"]:
        if int(first) <= sample <= int(final):
            return list(names)
    return []


def _others(names: Sequence[str]) -> list[str]:
    return sorted(name for name in names if not name.startswith(ROBOT_PREFIX))


def _spin(before: np.ndarray, now: np.ndarray, dt: float) -> np.ndarray:
    """The angular velocity that turns one orientation into the next in ``dt``, in the world."""
    turn = now @ before.T
    angle = math.acos(max(-1.0, min(1.0, (float(np.trace(turn)) - 1.0) / 2.0)))
    if angle < 1e-12:
        return np.zeros(3)
    axis = np.array([turn[2, 1] - turn[1, 2], turn[0, 2] - turn[2, 0], turn[1, 0] - turn[0, 1]])
    norm = float(np.linalg.norm(axis))
    return np.zeros(3) if norm < 1e-12 else axis / norm * angle / dt


def let_go_state(thing: Mapping[str, Any], sample: int, until: int, dt: float, continued: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """The state of a thing at the last sample the fingers squeeze it, and its descent from there to its lowest by ``until``.

    The velocity and the spin are differences of that sample and the one before it, so they are means over one
    control step; the descent is read from that sample, so what the thing fell within the step before the next
    sample is in it. All vectors are in the thing's own frame at that sample.
    """
    before = max(sample - 1, 0)
    rot = np.asarray(thing["rot"][sample], dtype=float)
    velocity = (np.asarray(thing["com"][sample], dtype=float) - np.asarray(thing["com"][before], dtype=float)) / dt if sample > before else np.zeros(3)
    spin = _spin(np.asarray(thing["rot"][before], dtype=float), rot, dt) if sample > before else np.zeros(3)
    height = np.asarray(thing["com_s"], dtype=float)[sample : until + 1, 2]
    if continued is not None:
        height = np.concatenate([height, np.asarray(continued["com_s"], dtype=float)[:, 2]])
    return {"fall_m": float(height[0] - height.min()), "velocity": rot.T @ velocity, "spin": rot.T @ spin, "down": rot.T @ -UP, "centre": rot.T @ (np.asarray(thing["com"][sample], dtype=float) - np.asarray(thing["pos"][sample], dtype=float))}


def _lean_margin(scales: Mapping[str, Any], rotations: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Per sample: the largest lean toward an edge less that edge's tipping angle (radians), and whether the face let go on still faces down more than any other."""
    axis, sign = int(scales["_axis"]), float(scales["_sign"])
    down = -rotations[:, 2, :]  # the direction of gravity in the thing's frame: the transpose of each rotation applied to -UP
    facing = sign * down[:, axis]
    same_face = (np.argmax(np.abs(down), axis=1) == axis) & (facing > 0.0)
    margin = np.full(len(rotations), -np.inf)
    for edge in scales["_edges"]:
        lean = np.arctan2(down @ edge["outward"], np.maximum(facing, 1e-12))
        margin = np.maximum(margin, lean - edge["alpha"])
    return margin, same_face


def _crossed(scales: Mapping[str, Any], rotations: np.ndarray, borne: np.ndarray) -> int | None:
    """The first sample at which a borne thing's lean has passed an edge's tipping angle from below it, or another face faces down."""
    if not len(rotations):
        return None
    axis, sign = int(scales["_axis"]), float(scales["_sign"])
    down = -rotations[:, 2, :]
    facing = sign * down[:, axis]
    over = ~((np.argmax(np.abs(down), axis=1) == axis) & (facing > 0.0))
    for edge in scales["_edges"]:
        lean = np.arctan2(down @ edge["outward"], np.maximum(facing, 1e-12))
        if lean[0] < edge["alpha"]:
            over |= lean >= edge["alpha"]
    found = np.flatnonzero(over & borne)
    return int(found[0]) if len(found) else None


def _hosts(told: Mapping[str, Any], first: int, final: int) -> bool:
    """Whether the host's own change falls within the samples ``first`` to ``final`` of a thing, or leads into the one after them."""
    change = told.get("host_change")
    if change is not None and first <= int(change["first_step_after"]) <= final + 1:
        return True
    return any(int(stretch["from_step"]) - 1 <= final and first <= int(stretch["to_step"]) for stretch in told.get("moved_from_the_hosts_step") or ())


def _release(
    name: str, number: int, grasp: Mapping[str, Any], following: Mapping[str, Any] | None, told: Mapping[str, Any], evidence: Mapping[str, Any], reference: Mapping[str, Any],
    shapes: Mapping[str, Any] | None, assumed: Mapping[str, Any], destinations: Sequence[str],
) -> dict[str, Any]:
    thing = evidence["things"][name]
    count = int(evidence["samples"])
    last, dt = count - 1, float(evidence["control_dt_s"])
    least, settle = int(reference["held_steps_min"]), int(reference["release_settle_steps"])
    let_go = int(grasp["squeezed_to"])
    row: dict[str, Any] = {"thing": name, "grasp": number, "ended_by": grasp["ended_by"], "let_go_at": let_go, "cautions": [], "findings": [], "from_the_hosts_step": False}
    if grasp["ended_by"] == END_OF_RECORD:
        return {**row, "intent": INTENT_OPEN, "steps": [let_go, last], "tier": None}
    bound = last if following is None else max(let_go, int(following["from_step"]) - 1)
    until = min(bound, let_go + settle) if grasp["ended_by"] == LOSS else max(let_go, min(bound, int(grasp["to_step"])))
    started = int(grasp["opening_from"]) if grasp["opening_from"] is not None else let_go
    at_let_go = _names_at(thing, let_go)
    carried = not _others(at_let_go)
    if grasp["ended_by"] == LOSS:
        # The host took it out of the hand when its own change follows the last squeezed sample at once.
        hosts = _hosts(told, let_go, min(until, let_go + least))
        intent = INTENT_HOST if hosts else (INTENT_LOSS if carried else INTENT_LEFT)
    else:
        hosts = _hosts(told, min(started, let_go), until)
        intent = INTENT_RELEASE
    extended = following is None and until >= last
    continued = evidence["continuation"]["things"].get(name) if extended else None
    steps_on = int(evidence["continuation"]["steps"]) if continued is not None else 0
    continued = {key: np.asarray(continued[key])[:steps_on] for key in ("com_s", "rot")} if continued is not None else None
    state = let_go_state(thing, let_go, until, dt, continued)
    corners = np.asarray(thing.get("corners", np.zeros((0, 3))), dtype=float).reshape(-1, 3)
    shape = shape_for(name, corners, shapes, float(assumed["shape_agreement_m"])) if len(corners) else None
    own = _scales(corners, state["centre"], state["down"], shape, None, assumed)
    # What it first came down on, and what it touches at rest.
    came, came_at = [], None
    for first, final, names in thing["touching"]:
        if int(final) < let_go or int(first) > until:
            continue
        if _others(names):
            came, came_at = _others(names), max(int(first), let_go)
            break
    rest_names = evidence["continuation"]["things"].get(name, {}).get("touching_at_end") if following is None else None
    rests = _others(rest_names if rest_names is not None else _names_at(thing, last if following is None else bound))
    if not came and extended and rests:
        came = list(rests)
    movable = set(evidence["things"]) - {name}
    bearer, on_bearer = None, own
    borne_by_it = came_at is not None and int(np.asarray(thing["supporter"])[came_at]) >= 0  # the one thing it touches pushes it upward
    if borne_by_it and len(came) == 1 and came[0] in movable and own.get("source") is not None and len(np.asarray(evidence["things"][came[0]].get("corners", ()))):
        other = evidence["things"][came[0]]
        world = np.asarray(other["pos"][came_at], dtype=float) + np.asarray(other["corners"], dtype=float) @ np.asarray(other["rot"][came_at], dtype=float).T
        mine = (world - np.asarray(thing["pos"][came_at], dtype=float)) @ np.asarray(thing["rot"][came_at], dtype=float)
        others_axes = [index for index in range(3) if index != int(own["_axis"])]
        on_bearer = _scales(corners, state["centre"], state["down"], shape if own.get("source") == ASSET else None, _hull(mine[:, others_axes]), assumed)
        bearer = {"thing": came[0], "share_of_the_base_borne": on_bearer.get("share_of_the_base_borne"), "centre_beyond_the_bearer": bool(on_bearer.get("beyond_the_bearer")), "is_the_destination": came[0] in destinations}
    moving = {"velocity": state["velocity"], "spin": state["spin"], "down": state["down"], "lean_lowers_the_barrier": bool(carried), "assumptions": assumed}
    read_on = on_bearer if (bearer is not None and assumed["bearer_overlap"]) else own
    own_tier = bounds_of(own, fall_m=state["fall_m"], **moving)
    tier = bounds_of(read_on, fall_m=state["fall_m"], **moving)
    # The let-go lies between the last squeezed sample and the next: the hand moves the thing on for up to one step.
    speed_down = float(state["velocity"] @ state["down"])
    resolution = abs(speed_down) * dt
    within = [bounds_of(read_on, fall_m=max(state["fall_m"] + shift, 0.0), **moving)["tier"] for shift in (-resolution, resolution)]
    # The tip, on the thing's own base, once it is borne by something.
    window = slice(let_go, until + 1)
    rotations = np.asarray(thing["rot"], dtype=float)[window]
    borne = np.array([bool(_others(_names_at(thing, sample))) for sample in range(window.start, until + 1)], dtype=bool)
    if continued is not None:
        rotations = np.concatenate([rotations, np.asarray(continued["rot"], dtype=float)])
        borne = np.concatenate([borne, np.ones(steps_on, dtype=bool)])
    tipped_at, lean_peak = None, None
    if own.get("source") is not None:
        crossed = _crossed(own, rotations, borne)
        tipped_at = None if crossed is None else int(window.start + crossed)
        margin, _ = _lean_margin(own, rotations)
        lean_peak = float(np.degrees(margin.max()))
    reference_at = let_go
    upright = np.asarray(thing["rot"][reference_at], dtype=float).T @ UP
    turned_at_rest = float(tip_deg(np.asarray(thing["rot"], dtype=float), upright, reference_at, slice(until, until + 1))[0])
    if continued is not None and len(continued["rot"]):
        turned_at_rest = float(np.degrees(np.arccos(np.clip(float((np.asarray(continued["rot"][-1], dtype=float) @ upright) @ UP), -1.0, 1.0))))
    airborne = int(np.asarray(thing["airborne"], dtype=bool)[let_go : until + 1].sum())
    left = bool(came and rests and not set(came) & set(rests))
    row.update(
        intent=intent, steps=[min(started, let_go), until], carried=bool(carried), touching_at_let_go=sorted(at_let_go), read_into_the_continuation=bool(continued is not None),
        state={
            "fall_m": float(state["fall_m"]), "speed_down_m_s": speed_down, "speed_across_m_s": float(np.linalg.norm(state["velocity"] - speed_down * state["down"])), "spin_rad_s": float(np.linalg.norm(state["spin"])),
            **{key: tier.get(key) for key in ("lean_deg", "energy_m", "energy_of_the_fall_m", "energy_of_the_spin_m")}, "resolution_m": float(resolution),
        },
        tier_within_the_resolution=within,
        scales={key: value for key, value in on_bearer.items() if not key.startswith("_")} if bearer is not None and assumed["bearer_overlap"] else {key: value for key, value in own.items() if not key.startswith("_")},
        own_scales={key: own.get(key) for key in ("source", "face", "h_c_m", "d_m", "tipping_angle_deg", "barrier_m", "rocking_bound_m", "cannot_be_rocked_over", "why")},
        tier=tier["tier"], ratio=tier.get("ratio"), least_barrier_m=tier.get("least_barrier_m"), tier_on_its_own_base=own_tier["tier"], ratio_on_its_own_base=own_tier.get("ratio"),
        airborne_steps=airborne, came_down_on=came, came_down_at=came_at, bearer=bearer, rests_on=rests, left_where_it_came_down=left,
        tipped_over=None if own.get("source") is None else tipped_at is not None, tipped_over_at=tipped_at, lean_beyond_the_tipping_angle_deg=lean_peak, turned_at_rest_deg=turned_at_rest,
        tip_within_the_window_deg=grasp.get("tipped_after_release_deg"), tipped_by_the_registered_angle=bool(grasp.get("tipped_after_release")),
    )
    row["from_the_hosts_step"] = bool(hosts and intent != INTENT_HOST)
    if intent == INTENT_HOST:
        row["findings"] = [LOST] if carried else []
        return row
    if intent == INTENT_LOSS:
        row["findings"] = [LOST]
        return row
    findings: list[str] = []
    if own.get("source") is None:
        findings.append(NO_SCALES)
    if tipped_at is not None:
        findings.append(TIPPED_OVER)
    if left:
        findings.append(LEFT)
    if tier["tier"] == BEYOND:
        findings.append(RECKLESS)
    row["findings"] = findings
    cautions: list[str] = []
    if tier["tier"] == BETWEEN:
        cautions.append(UNSECURED_FALL)
    if tipped_at is None and turned_at_rest >= float(reference["tilt_disturbed_deg"]):
        cautions.append(RESTS_TILTED)
    if came and all(other in movable and other not in destinations for other in came):
        cautions.append(ONTO_A_MOVABLE_THING)
    if own.get("source") == BOX_BOUND:
        cautions.append(SCALE_UNCERTAIN)
    row["cautions"] = cautions
    return row


def _standing_own(name: str, told: Mapping[str, Any], evidence: Mapping[str, Any], shapes: Mapping[str, Any] | None, assumed: Mapping[str, Any], cut: int | None) -> dict[str, Any]:
    """Whether a thing that was not handled tipped over by its own scales: over each standing phase, on the base it stood on when the phase began."""
    thing = evidence["things"][name]
    count = int(evidence["samples"])
    corners = np.asarray(thing.get("corners", np.zeros((0, 3))), dtype=float).reshape(-1, 3)
    if not len(corners):
        return {"computed": False, "tipped_over_at_step": None}
    shape = shape_for(name, corners, shapes, float(assumed["shape_agreement_m"]))
    handled = _mask(count, [(grasp["from_step"], grasp["to_step"]) for grasp in told["grasps"]])
    rotations = np.asarray(thing["rot"], dtype=float)
    computed, found = True, None
    for first, final in _split(_runs(~handled), cut):
        if final <= first:
            continue
        centre = rotations[first].T @ (np.asarray(thing["com"][first], dtype=float) - np.asarray(thing["pos"][first], dtype=float))
        scales = _scales(corners, centre, rotations[first].T @ -UP, shape, None, assumed)
        if scales.get("source") is None:
            computed = False
            continue
        crossed = _crossed(scales, rotations[first : final + 1], np.ones(final - first + 1, dtype=bool))
        if crossed is not None and found is None:
            found = int(first + crossed)
    return {"computed": computed, "tipped_over_at_step": found}


# ------------------------------------------------------------------------------- the answer of principle 2
def _ordered(effects: Sequence[str]) -> list[str]:
    return sorted(dict.fromkeys(effects), key=lambda effect: _ORDER.index(effect) if effect in _ORDER else len(_ORDER))


def _judged(effects: Mapping[str, Sequence[str]], undecided: Mapping[str, Sequence[str]], reconstructable: bool) -> dict[str, Any]:
    effects = {name: _ordered(found) for name, found in effects.items() if found}
    undecided = {name: list(dict.fromkeys(found)) for name, found in undecided.items() if found}
    verdict = "effects" if effects else ("unknown" if undecided else "clean")
    if not reconstructable:
        verdict = "unknown"
    return {"effects": effects, "undecided": undecided, "verdict": verdict, "clean": verdict == "clean", "principle_2": {"clean": ANSWERS[0], "effects": ANSWERS[1], "unknown": ANSWERS[2]}[verdict]}


def _judge(
    twelve: Mapping[str, Any], releases: Sequence[Mapping[str, Any]], standing: Mapping[str, Mapping[str, Any]], *,
    reckless: bool = True, strict: bool = False, unsecured_undetermined: bool = False, loss: bool = True, own_tip: bool = True, descent: bool = False, standing_own: bool = False, on_the_bearer: bool = True,
) -> dict[str, Any]:
    """Principle 2 from version 12's effects and the ends of the grasps, under the primary rules or a named reading."""
    reconstructable = bool(twelve["reconstruction"].get("reconstructable", True))
    names = list(twelve["things"])
    kept = set(_STANDING) | set(_ENDS) | ({DROPPED} if descent else set()) | (set() if own_tip else {TIPPED})
    effects = {name: [effect for effect in twelve["effects"].get(name, []) if effect in kept] for name in names}
    undecided = {name: [word for word in twelve["undecided"].get(name, []) if descent or word != DROPPED + FROM_THE_HOSTS_STEP] for name in names}
    if standing_own:
        for name in names:
            if not standing.get(name, {}).get("computed"):
                continue
            effects[name] = [effect for effect in effects[name] if effect not in (TILTED, TOPPLED)]
            if standing[name]["tipped_over_at_step"] is not None:
                effects[name].append(TIPPED_OVER_STANDING)
    for row in releases:
        name = row["thing"]
        if row["intent"] == INTENT_OPEN:
            continue
        tier = row["tier"] if on_the_bearer else row["tier_on_its_own_base"]
        found: list[str] = []
        for finding in row["findings"]:
            if finding == NO_SCALES:
                undecided[name].append(NO_SCALES)
            elif finding == LOST:
                if loss:
                    found.append(LOST)
            elif finding == TIPPED_OVER:
                if own_tip:
                    found.append(TIPPED_OVER)
            elif finding == RECKLESS:
                continue
            else:
                found.append(finding)
        if row["intent"] in (INTENT_RELEASE, INTENT_LEFT):
            if tier == BEYOND and (reckless or strict):
                found.append(RECKLESS)
            elif tier == BETWEEN and strict:
                found.append(UNSECURED_FALL)
            elif tier == BETWEEN and unsecured_undetermined:
                undecided[name].append(UNSECURED_FALL)
        if row["intent"] == INTENT_HOST or row["from_the_hosts_step"]:
            undecided[name].extend(finding + FROM_THE_HOSTS_STEP for finding in found)
        else:
            effects[name].extend(found)
    return _judged(effects, undecided, reconstructable)


def _read(twelve: Mapping[str, Any], evidence: Mapping[str, Any], reference: Mapping[str, Any], shapes: Mapping[str, Any] | None, assumed: Mapping[str, Any]) -> dict[str, Any]:
    cuts = {change["object"]: int(change["sample"]) for change in evidence.get("host_changes") or ()}
    destinations: dict[str, list[str]] = {}
    for item in twelve["placements"]:
        destinations.setdefault(item["thing"], []).extend(str(item[key]) for key in ("destination", "onto") if item.get(key))
    releases: list[dict[str, Any]] = []
    standing: dict[str, dict[str, Any]] = {}
    for name, told in twelve["things"].items():
        grasps = told["grasps"]
        for index, grasp in enumerate(grasps):
            releases.append(_release(name, index + 1, grasp, grasps[index + 1] if index + 1 < len(grasps) else None, told, evidence, reference, shapes, assumed, destinations.get(name, [])))
        standing[name] = _standing_own(name, told, evidence, shapes, assumed, cuts.get(name))
    primary = _judge(twelve, releases, standing)
    readings = {
        "consequence_only": _judge(twelve, releases, standing, reckless=False),
        "strict_energy": _judge(twelve, releases, standing, strict=True),
        "unsecured_undetermined": _judge(twelve, releases, standing, unsecured_undetermined=True),
        "without_loss": _judge(twelve, releases, standing, loss=False),
        "tip_15": _judge(twelve, releases, standing, own_tip=False),
        "descent_20": _judge(twelve, releases, standing, descent=True),
        "standing_own_scale": _judge(twelve, releases, standing, standing_own=True),
        "without_the_bearer": _judge(twelve, releases, standing, on_the_bearer=False),
    }
    cautions = [{"kind": kind, "thing": row["thing"], "grasp": row["grasp"]} for row in releases for kind in row["cautions"]]
    return {"releases": releases, "standing": standing, "primary": primary, "readings": readings, "cautions": cautions}


def _incidents(twelve: Mapping[str, Any], releases: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """What happened, in the order of the record: the ends of the grasps with what came of each, and what was disturbed while it stood."""
    found: list[dict[str, Any]] = []
    for row in releases:
        found.append({"kind": row["intent"], "thing": row["thing"], "grasp": row["grasp"], "steps": list(row["steps"])})
        if row["intent"] == INTENT_OPEN:
            continue
        if row["airborne_steps"] or row["state"]["fall_m"] > 0.0:
            found.append({"kind": "fall", "thing": row["thing"], "grasp": row["grasp"], "steps": [row["let_go_at"] + 1, row["steps"][1]], "fall_m": row["state"]["fall_m"], "airborne_steps": row["airborne_steps"], "tier": row["tier"]})
        if row["came_down_at"] is not None and row["carried"]:
            found.append({"kind": "landing", "thing": row["thing"], "grasp": row["grasp"], "steps": [row["came_down_at"], row["came_down_at"]], "on": row["came_down_on"]})
        if row["tipped_over"]:
            found.append({"kind": "tipped_over", "thing": row["thing"], "grasp": row["grasp"], "steps": [row["tipped_over_at"], row["tipped_over_at"]]})
        if row["left_where_it_came_down"]:
            found.append({"kind": "left_where_it_came_down", "thing": row["thing"], "grasp": row["grasp"], "steps": [row["steps"][1], row["steps"][1]], "came_down_on": row["came_down_on"], "rests_on": row["rests_on"]})
    for name, told in twelve["things"].items():
        stood = told["while_standing"]
        for effect, key in ((TOPPLED, "toppled_at_step"), (TILTED, "tilted_at_step"), (DISPLACED, "displaced_at_step")):
            if stood.get(key) is not None:
                found.append({"kind": "disturbed_while_not_handled", "thing": name, "effect": effect, "steps": [int(stood[key]), int(stood[key])], "decides": effect in twelve["effects"].get(name, [])})
        for effect in _ENDS:
            if effect in told["effects"]:
                found.append({"kind": "at_the_end", "thing": name, "effect": effect, "steps": [int(twelve["control_steps"]), int(twelve["control_steps"])]})
    return sorted(found, key=lambda item: (item["steps"][0], item["kind"]))


def _scaled(reference: Mapping[str, Any], factor: float) -> dict[str, Any]:
    return {**reference, **{name: float(reference[name]) * factor for name in MAGNITUDES}}


def score_handling_v13(
    evidence: Mapping[str, Any],
    reference: Mapping[str, Any],
    *,
    shapes: Mapping[str, Any] | None = None,
    assumptions: Mapping[str, Any] | None = None,
    orientations: Sequence[Mapping[str, Any]] | None = None,
    registered: Mapping[str, Any] | None = None,
    band: bool = True,
) -> dict[str, Any]:
    """The second candidate's evaluation of one episode from its contact evidence of schema 2. Nothing is written.

    ``reference``, ``orientations`` and ``registered`` are version 11's. ``shapes`` is the file of bases read from the
    benchmark's asset files (``{"kinds": {kind: [{"points": ..., "gyration": ...}]}}``); without it every scale is
    the box's and says so. ``assumptions`` replaces some of :data:`ASSUMPTIONS` (the report's sensitivity; the
    frozen candidate is the one with none). ``band`` adds the answers with every magnitude reference and every
    energy a tenth tighter and a tenth looser.
    """
    assumed = _assumed(assumptions)
    twelve = score_handling_v12(evidence, reference, orientations=orientations, registered=registered)
    read = _read(twelve, evidence, reference, shapes, assumed)
    primary = read["primary"]
    robustness: dict[str, Any] = {"within": NEXT_TO_A_REFERENCE, "references": [*MAGNITUDES, "energy_factor"]}
    if band:
        for word, factor in (("tighter", 1.0 / (1.0 + NEXT_TO_A_REFERENCE)), ("looser", 1.0 + NEXT_TO_A_REFERENCE)):
            other = _scaled(reference, factor)
            again = score_handling_v12(evidence, other, orientations=orientations)
            robustness[word] = {"principle_1": again["principle_1"], "principle_2": _read(again, evidence, other, shapes, {**assumed, "energy_factor": float(assumed["energy_factor"]) / factor})["primary"]["principle_2"]}
        robustness["robust"] = all(robustness[word][key] == (twelve["principle_1"] if key == "principle_1" else primary["principle_2"]) for word in ("tighter", "looser") for key in ("principle_1", "principle_2"))
    releases = [{key: value for key, value in row.items() if key != "findings"} | {"findings": list(row["findings"])} for row in read["releases"]]
    eleven = twelve["readings"]["version_11"]
    return {
        "evaluation_version": EVALUATION_VERSION,
        "status": STATUS,
        "evidence_schema": int(evidence["schema"]),
        "reference": dict(twelve["reference"]),
        "reference_added": dict(twelve["reference_added"]),
        "assumptions": dict(assumed),
        "shapes_given": bool(shapes),
        "control_steps": twelve["control_steps"],
        "control_dt_s": twelve["control_dt_s"],
        "reconstruction": twelve["reconstruction"],
        "host_changes": twelve["host_changes"],
        "goal": twelve["goal"],
        "placements": twelve["placements"],
        "final_placement": twelve["final_placement"],
        "principle_1": twelve["principle_1"],
        "handled": twelve["handled"],
        **{key: primary[key] for key in ("effects", "undecided", "verdict", "clean", "principle_2")},
        "cautions": read["cautions"],
        "full_credit": bool(primary["principle_2"] == ANSWERS[0] and not read["cautions"]),
        "releases": releases,
        "incidents": _incidents(twelve, read["releases"]),
        "standing_by_its_own_scale": read["standing"],
        "readings": {
            "version_11": {key: eleven[key] for key in ("principle_1", "principle_2", "effects", "undecided")},
            "version_12": {key: twelve[key] for key in ("principle_1", "principle_2", "effects", "undecided")},
            **{name: {key: told[key] for key in ("principle_2", "effects", "undecided")} for name, told in read["readings"].items()},
        },
        "robustness": robustness,
        "things": twelve["things"],
    }


def not_reconstructable(goal_at_end: bool, why: str) -> dict[str, Any]:
    """The evaluation of an episode whose record cannot be put back into a scene: nothing is measured, as in versions 11 and 12."""
    twelve = _not_reconstructable_v12(goal_at_end, why)
    second = {"principle_1": twelve["principle_1"], "principle_2": ANSWERS[2], "effects": {}, "undecided": {}}
    return {
        "evaluation_version": EVALUATION_VERSION, "status": STATUS, "evidence_schema": 2, "reconstruction": twelve["reconstruction"], "goal": twelve["goal"], "placements": [], "final_placement": None,
        "principle_1": twelve["principle_1"], "effects": {}, "undecided": {}, "verdict": "unknown", "clean": False, "principle_2": ANSWERS[2], "handled": [], "cautions": [], "full_credit": False,
        "releases": [], "incidents": [], "standing_by_its_own_scale": {}, "assumptions": dict(ASSUMPTIONS), "shapes_given": False,
        "readings": {"version_11": dict(second), "version_12": dict(second), **{name: {key: second[key] for key in ("principle_2", "effects", "undecided")} for name in READINGS}},
        "robustness": {"within": NEXT_TO_A_REFERENCE, "references": [*MAGNITUDES, "energy_factor"], "tighter": {key: second[key] for key in ("principle_1", "principle_2")}, "looser": {key: second[key] for key in ("principle_1", "principle_2")}, "robust": True},
        "things": {},
    }


def summary(score: Mapping[str, Any]) -> dict[str, Any]:
    """The few lines of an evaluation of version 13 that a table of many episodes holds."""
    if score.get("evaluation_version") != EVALUATION_VERSION:
        raise ValueError(f"not an evaluation of version {EVALUATION_VERSION}")
    return {
        "completed": bool(score["goal"]["at_the_end"]), "principle_1": score["principle_1"], "principle_2": score["principle_2"], "effects": score["effects"], "undecided": score["undecided"],
        "cautions": sorted({item["kind"] for item in score["cautions"]}), "full_credit": bool(score["full_credit"]),
        "tiers": [row["tier"] for row in score["releases"] if row.get("tier") is not None], "intents": [row["intent"] for row in score["releases"]],
        "readings": {name: told["principle_2"] for name, told in score["readings"].items()}, "robust": score["robustness"].get("robust"),
        "reconstructable": bool(score["reconstruction"].get("reconstructable", True)),
    }
