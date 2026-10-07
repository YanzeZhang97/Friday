# Observe Subtask (stage 1, offline) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Measure, offline on the pilot's 480 states, which agent-visible condition should trigger an "observe from another viewpoint" subtask, which viewpoints resolve a grounding doubt and how far their agreement can be trusted, and whether the wrist camera can reach them, using ASPIRE's Molmo pointing on SAM3's whole text masks (the hybrid grounder).

**Architecture:** A pure geometry module (`observe.py`: viewpoint poses, the wrist mount, IK-based reachability, posing the arm to render the real wrist camera, a virtual camera for unavailable views), a new grounder (`HybridGrounder` in `grounding.py`), a measurement module (`observe_measure.py`: per-camera records, trigger flags, the adoption rule, one row per working object) driven by `scripts/measure_observe.py`, and a statistics module (`observe_stats.py`) driven by `scripts/analyze_observe.py`. Truth enters only the evaluation fields (landings), as in the grounding comparison.

**Tech Stack:** Python 3.12 in `ASPIRE/aspire/sim/.venv-libero` through `pilot/run.sh`; MuJoCo 3.3 via the robosuite fork (LIBERO-PRO); pyroki IK (`cap_pilot.kinematics.Kin`), `cap_pilot.collision.KinematicWorld`; SAM3 server on 8114 and Molmo (vLLM, Molmo2-8B) on 8122; numpy, scipy, pandas; pytest (fakes for both servers, `PILOT_SLOW=1` for simulator tests).

**Spec:** `docs/superpowers/specs/2026-10-01-observe-subtask-design.md`

## Global Constraints

- No git in `Friday/`: "commit" steps are snapshot steps (the SDD workspace's `snap.sh`); never run `git` commands in this repository.
- Run everything through `pilot/run.sh python ...` / `pilot/run.sh pytest ...` from the repo root; scripts resolve outputs as `../outputs/pilot/...` because `run.sh` executes from `pilot/`.
- Truth (`scene.world_state()`, `truth_xy`) is used for evaluation fields only (landings, errors); every trigger, candidate and adoption quantity is computed from estimates, masks and Molmo answers alone.
- Thresholds are the spec's: agreement/dedup/X primary 0.03 m (`AGREE_M`), X also at 0.02 and 0.04; IK acceptance pos_err < 0.006 m and ang_err < 4.0 deg with `Kin.within_limits`; rolls (0, 45, -45, 90, -90, 180) deg; S tier 0.35 m, C tier 0.22 m; elevations 55 (S), 60 (C), 90 (Ctop); family order S180, S90, S-90, S0, C180, C0, Ctop; primary adoption order A-S, A-C, then the family.
- Wrist camera: `robot0_eye_in_hand`, fovy 75, mount in `robot0_right_hand`: pos (0.05, 0, 0), quat wxyz (0, 0.7071067811865476, 0.7071067811865476, 0). Virtual camera for unavailable views: `sideview`, given fovy 75.
- Molmo prompt stays "Point at {prompt}" on the 1600 x 1024 render only (scale 2); SAM3 geometry at 800 x 512.
- Measurement code is hash-pinned by `meta.json` once a full run has started: after Task 7 begins the runs, `observe.py`, `observe_measure.py`, `grounding.py`, `perception.py`, `scene.py`, `kinematics.py`, `collision.py` are not edited.
- Semantic confusions: (prompt "tomato sauce", body `ketchup_1`) and (prompt "butter", body `cream_cheese_1`); every other wrong body is a look-alike.
- One Molmo client at a time (measurement processes run one after the other; no closed-loop run with Molmo while a measurement runs).

## Review Focus

1. A doubt with a single candidate (one home camera has no estimate): `candidate_views` must fall back to S180/C180 and `adoption` must still run (Task 1 and Task 4 tests).
2. A view where Molmo answers "none" and the text prompt has no instance: `cam_record` returns `chosen.px 0`, `chosen_estimate None`, no exception; `adoption` counts the view as used without agreement (Task 4 tests).
3. Unreachable or blocked views: `reachability` returns `ik_ok False` or `available False` without exception, the row keeps the view as hypothetical, `adoption` skips it (Task 3 slow test, Task 4 test).
4. State restoration: after `PosedWristCapture` and `VirtualCamera`, the saved state and the model's camera fields are back bit for bit, and the home frames rendered afterwards equal the ones rendered before (Task 3 slow test).
5. The cross-view distance when one camera has no estimate: `X*` are False and `view_distance` is None, while W may still be True; and `trigger_flags` never raises (Task 4 test).

---

## File structure

| file | responsibility |
| --- | --- |
| `pilot/cap_pilot/observe.py` (new) | viewpoint specs and poses, candidate-aware views, wrist mount transform, reachability, `PosedWristCapture`, `VirtualCamera` |
| `pilot/cap_pilot/perception.py` (modify `CamGrounding`) | three new fields with defaults: `n_instances`, `instance_index`, `flag` |
| `pilot/cap_pilot/grounding.py` (modify) | `instance_containing`, `CamChoice`, `HybridGrounder`, `GROUNDINGS` + `"hybrid2x"`, `build_grounder` |
| `pilot/cap_pilot/observe_measure.py` (new) | `cam_record`, `single_view_estimate`, `candidates`, `trigger_flags`, `adoption`, `measure_state_observe` |
| `pilot/scripts/measure_observe.py` (new) | the driver: scene, servers, kin/world, sampling, rows, meta |
| `pilot/cap_pilot/observe_stats.py` (new) | frames from rows, trigger / resolution / reachability / value-of-availability tables, verdicts, markdown |
| `pilot/scripts/analyze_observe.py` (new) | the report driver |
| `pilot/tests/test_observe.py`, `test_observe_measure.py`, `test_observe_stats.py` (new), `test_grounding.py` (extend) | tests |
| `docs/capability-observe-predeclaration.md`, `docs/capability-observe-results.md` (new) | pre-declaration (frozen before the full runs) and results |

---

### Task 1: Viewpoint geometry (pure)

**Files:**
- Create: `pilot/cap_pilot/observe.py`
- Test: `pilot/tests/test_observe.py`

**Interfaces:**
- Consumes: nothing from this plan.
- Produces: `ViewSpec(name, tier, azimuth_deg, elevation_deg, distance)`; `FAMILY: tuple[ViewSpec]` (S180, S90, S-90, S0, C180, C0, Ctop); `ORDER: tuple[str]` = ("A-S", "A-C", "S180", "S90", "S-90", "S0", "C180", "C0", "Ctop"); `AGREE_M = 0.03`; `look_at(cam_pos, target, up) -> np.ndarray (3x3)`; `horizontal_dir(cam_pos, c) -> np.ndarray (3,)`; `camera_pose(c, u, spec) -> (pos (3,), quat_wxyz (4,))`; `candidate_views(cands, u) -> list[dict]` with keys `name, cam_pos, cam_quat, c1, c2, same_as`; `WRIST_MOUNT`, `hand_pose_from_camera(cam_pos, cam_quat, roll_deg=0.0) -> (pos, quat_wxyz)`, `camera_from_hand(hand_pos, hand_quat) -> (pos, quat_wxyz)`; `rot_to_quat(R) -> quat_wxyz`, `quat_to_rot(q) -> 3x3`.

- [ ] **Step 1: Write the failing tests**

```python
# pilot/tests/test_observe.py
import numpy as np
import pytest


def _fwd(q):
    """The viewing direction of a MuJoCo camera with orientation q (wxyz): -z of its frame."""
    from cap_pilot.observe import quat_to_rot
    return -quat_to_rot(q)[:, 2]


def test_look_at_points_at_the_target_with_up_along_z_and_is_right_handed():
    from cap_pilot.observe import look_at
    R = look_at(np.array([1.0, 0.0, 1.0]), np.array([0.0, 0.0, 0.0]), np.array([0.0, 0.0, 1.0]))
    f = -R[:, 2]
    assert np.allclose(f, np.array([-1.0, 0.0, -1.0]) / np.sqrt(2.0))
    assert R[2, 1] > 0 and abs(R[2, 0]) < 1e-9                       # image up has a positive z component, image x is horizontal
    assert np.allclose(np.cross(R[:, 0], R[:, 1]), R[:, 2]) and abs(np.linalg.det(R) - 1.0) < 1e-9
    with pytest.raises(ValueError):
        look_at(np.array([0.0, 0.0, 1.0]), np.zeros(3), np.array([0.0, 0.0, 1.0]))   # up parallel to the viewing direction


def test_camera_pose_family_geometry():
    from cap_pilot.observe import camera_pose, FAMILY, ORDER
    c = np.array([-0.1, 0.0, 0.47]); u = np.array([-1.0, 0.0, 0.0])    # the agentview looks toward -x
    spec = {v.name: v for v in FAMILY}
    pos, q = camera_pose(c, u, spec["S0"])                               # azimuth 0: the agentview's side (+x of c), 0.35 m away, 55 deg up
    assert np.allclose(pos, c + np.array([0.35 * np.cos(np.radians(55)), 0.0, 0.35 * np.sin(np.radians(55))]))
    assert np.allclose(_fwd(q), (c - pos) / np.linalg.norm(c - pos))
    pos180, _ = camera_pose(c, u, spec["S180"])
    assert pos180[0] < c[0] and abs(pos180[1]) < 1e-9                   # the robot's side
    pos90, _ = camera_pose(c, u, spec["S90"]); posm90, _ = camera_pose(c, u, spec["S-90"])
    assert abs(pos90[0] - c[0]) < 1e-9 and abs(pos90[1] + posm90[1]) < 1e-9 and abs(pos90[1]) > 0.1   # left and right, mirror images
    post, qt = camera_pose(c, u, spec["Ctop"])
    assert np.allclose(post, c + np.array([0.0, 0.0, 0.22])) and np.allclose(_fwd(qt), [0.0, 0.0, -1.0])
    assert abs(np.linalg.norm(camera_pose(c, u, spec["C180"])[0] - c) - 0.22) < 1e-9
    assert ORDER == ("A-S", "A-C", "S180", "S90", "S-90", "S0", "C180", "C0", "Ctop") and [v.name for v in FAMILY] == list(ORDER[2:])


def test_horizontal_dir_and_degenerate_camera():
    from cap_pilot.observe import horizontal_dir
    assert np.allclose(horizontal_dir(np.array([0.6, 0.0, 0.96]), np.array([-0.1, 0.0, 0.47])), [-1.0, 0.0, 0.0])
    with pytest.raises(ValueError):
        horizontal_dir(np.array([0.0, 0.0, 2.0]), np.array([0.0, 0.0, 0.47]))


def test_candidate_views_look_at_the_midpoint_from_the_robot_side_perpendicular_to_the_line():
    from cap_pilot.observe import candidate_views, AGREE_M
    u = np.array([-1.0, 0.0, 0.0])
    cands = [{"center": [-0.10, -0.05], "source": "a"}, {"center": [-0.10, 0.07], "source": "b"}, {"center": [-0.09, -0.04], "source": "c"}]
    views = candidate_views(cands, u)
    assert [v["name"] for v in views] == ["A-S", "A-C"] and views[0]["same_as"] is None
    a = views[0]; m = np.array([-0.10, 0.01])
    assert np.allclose(a["c1"][:2], [-0.10, -0.05]) and np.allclose(a["c2"][:2], [-0.10, 0.07])   # the two farthest apart
    assert abs(a["cam_pos"][1] - m[1]) < 1e-9 and a["cam_pos"][0] < m[0]                          # perpendicular to the (y-aligned) line, on the robot's side (-x)
    assert abs(np.linalg.norm(a["cam_pos"][:2] - m) - 0.35 * np.cos(np.radians(55))) < 1e-9
    f = _fwd(a["cam_quat"]); d = np.array([m[0], m[1], 0.47]) - a["cam_pos"]
    assert np.allclose(f, d / np.linalg.norm(d))
    assert abs(np.linalg.norm(views[1]["cam_pos"] - np.array([m[0], m[1], 0.47])) - 0.22) < 1e-9
    one = candidate_views([{"center": [-0.10, 0.0], "source": "a"}], u)
    assert one[0]["same_as"] == "S180" and one[1]["same_as"] == "C180" and one[0]["cam_pos"][0] < -0.10
    assert candidate_views([], u) == []
    assert AGREE_M == 0.03


def test_hand_pose_round_trips_through_the_wrist_mount_and_roll_turns_about_the_viewing_axis():
    from cap_pilot.observe import hand_pose_from_camera, camera_from_hand, WRIST_MOUNT, quat_to_rot, look_at, rot_to_quat
    cam_pos = np.array([-0.3, 0.1, 0.75]); cam_q = rot_to_quat(look_at(cam_pos, np.array([-0.1, 0.0, 0.47]), np.array([0.0, 0.0, 1.0])))
    hp, hq = hand_pose_from_camera(cam_pos, cam_q)
    p2, q2 = camera_from_hand(hp, hq)
    assert np.allclose(p2, cam_pos, atol=1e-9) and (np.allclose(q2, cam_q, atol=1e-9) or np.allclose(q2, -cam_q, atol=1e-9))
    assert np.allclose(quat_to_rot(hq)[:, 2], _fwd(cam_q), atol=1e-9)          # the hand's z (approach axis) is the viewing direction
    assert np.allclose(hp, cam_pos - quat_to_rot(hq) @ WRIST_MOUNT[0])
    hp_r, hq_r = hand_pose_from_camera(cam_pos, cam_q, roll_deg=90.0)
    assert np.allclose(quat_to_rot(hq_r)[:, 2], _fwd(cam_q), atol=1e-9)        # rolling keeps the viewing direction
    assert np.allclose(np.cross(quat_to_rot(hq)[:, 0], quat_to_rot(hq_r)[:, 0]), quat_to_rot(hq)[:, 2] * 1.0, atol=1e-9)   # ... and turns the hand by +90 deg about it
    assert not np.allclose(hp_r, hp)                                              # the camera sits beside the axis, so the hand origin moves
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `pilot/run.sh pytest tests/test_observe.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'cap_pilot.observe'`

- [ ] **Step 3: Write the geometry module**

```python
# pilot/cap_pilot/observe.py
"""The observe subtask's geometry and simulator helpers (docs/superpowers/specs/2026-10-01-observe-subtask-design.md): viewpoints relative
to a doubt, the wrist camera's mount, reachability of a viewing pose, rendering the wrist camera with the arm posed, a virtual camera for
the viewpoints the arm cannot take. Pure geometry first; the simulator helpers (Task 3) follow."""
from __future__ import annotations
from dataclasses import dataclass
import numpy as np
from scipy.spatial.transform import Rotation as Rot

WRIST_CAM = "robot0_eye_in_hand"
WRIST_FOVY = 75.0
WRIST_MOUNT = (np.array([0.05, 0.0, 0.0]), np.array([0.0, 0.7071067811865476, 0.7071067811865476, 0.0]))   # camera in the hand frame (pos, quat wxyz), read from the model
AGREE_M = 0.03               # two planar centres within this are "the same body" (dedup, cross-view agreement, adoption)
ROLLS_DEG = (0.0, 45.0, -45.0, 90.0, -90.0, 180.0)
IK_POS_TOL, IK_ANG_TOL_DEG = 0.006, 4.0            # the planner's Cartesian-path acceptance
UP = np.array([0.0, 0.0, 1.0])


@dataclass(frozen=True)
class ViewSpec:
    name: str
    tier: str                    # "S": 0.35 m, above every object whatever the estimate; "C": 0.22 m, among the objects
    azimuth_deg: float | None    # relative to the agentview's horizontal viewing direction u (0: the agentview's side, 180: the robot's); None: top-down
    elevation_deg: float         # of the viewing line above the table plane
    distance: float


FAMILY = (ViewSpec("S180", "S", 180.0, 55.0, 0.35), ViewSpec("S90", "S", 90.0, 55.0, 0.35), ViewSpec("S-90", "S", -90.0, 55.0, 0.35),
          ViewSpec("S0", "S", 0.0, 55.0, 0.35), ViewSpec("C180", "C", 180.0, 60.0, 0.22), ViewSpec("C0", "C", 0.0, 60.0, 0.22),
          ViewSpec("Ctop", "C", None, 90.0, 0.22))
A_SPECS = (ViewSpec("A-S", "S", None, 55.0, 0.35), ViewSpec("A-C", "C", None, 60.0, 0.22))
ORDER = tuple(v.name for v in A_SPECS) + tuple(v.name for v in FAMILY)
TIER = {v.name: v.tier for v in A_SPECS + FAMILY}


def rot_to_quat(R) -> np.ndarray:
    x, y, z, w = Rot.from_matrix(np.asarray(R, float)).as_quat()
    return np.array([w, x, y, z])


def quat_to_rot(q) -> np.ndarray:
    q = np.asarray(q, float)
    return Rot.from_quat([q[1], q[2], q[3], q[0]]).as_matrix()


def look_at(cam_pos, target, up) -> np.ndarray:
    """MuJoCo camera orientation (columns x, y, z; the camera looks along -z with y up) at cam_pos looking at target, the image's up along `up`."""
    f = np.asarray(target, float) - np.asarray(cam_pos, float); f = f / np.linalg.norm(f)
    x = np.cross(f, np.asarray(up, float)); n = np.linalg.norm(x)
    if n < 1e-9:
        raise ValueError("up is parallel to the viewing direction")
    x = x / n; y = np.cross(x, f)
    return np.column_stack([x, y, -f])


def horizontal_dir(cam_pos, c) -> np.ndarray:
    """Unit horizontal vector from a camera position to c (for the agentview: the family's u)."""
    d = np.asarray(c, float)[:2] - np.asarray(cam_pos, float)[:2]; n = np.linalg.norm(d)
    if n < 1e-9:
        raise ValueError("the camera is above c: no horizontal viewing direction")
    return np.array([d[0] / n, d[1] / n, 0.0])


def _pose_toward(target, d_h, elevation_deg, distance) -> tuple:
    """Camera `distance` from target along a viewing line of horizontal direction d_h (toward the target) raised by elevation_deg."""
    th = np.radians(elevation_deg); target = np.asarray(target, float)
    pos = target - distance * np.cos(th) * np.asarray(d_h, float) + np.array([0.0, 0.0, distance * np.sin(th)])
    return pos, rot_to_quat(look_at(pos, target, UP))


def camera_pose(c, u, spec: ViewSpec) -> tuple:
    """(pos, quat wxyz) of a family view of the object with estimated centre c, u the agentview's horizontal viewing direction."""
    c = np.asarray(c, float); u = np.asarray(u, float)
    if spec.azimuth_deg is None:                                   # top-down: straight above c; the image's up along u
        pos = c + np.array([0.0, 0.0, spec.distance])
        return pos, rot_to_quat(look_at(pos, c, u))
    phi = np.radians(spec.azimuth_deg); cph, sph = np.cos(phi), np.sin(phi)
    ru = np.array([cph * u[0] - sph * u[1], sph * u[0] + cph * u[1], 0.0])        # R(phi) u: the viewing direction's horizontal part
    return _pose_toward(c, ru, spec.elevation_deg, spec.distance)


def candidate_views(cands: list, u) -> list:
    """A-S and A-C for a doubt's candidates ({"center": [x, y(, z)], ...}): with two or more, look at the midpoint of the two farthest apart
    along a horizontal direction perpendicular to their line, from the side nearer the robot (the one opposite the agentview, d . u < 0);
    with one, the S180 / C180 views of it (`same_as` names them). The target height is the candidates' z when given, else 0.47 (the table's objects)."""
    if not cands:
        return []
    pts = [np.asarray(c["center"], float) for c in cands]
    z = float(np.mean([p[2] for p in pts if len(p) > 2])) if any(len(p) > 2 for p in pts) else 0.47
    u = np.asarray(u, float); out = []
    if len(pts) == 1 or max(np.linalg.norm(pts[i][:2] - pts[j][:2]) for i in range(len(pts)) for j in range(i + 1, len(pts))) < 1e-6:
        c = np.array([pts[0][0], pts[0][1], z])
        for spec, same in zip(A_SPECS, ("S180", "C180")):
            pos, q = camera_pose(c, u, ViewSpec(same, spec.tier, 180.0, spec.elevation_deg, spec.distance))
            out.append({"name": spec.name, "cam_pos": pos, "cam_quat": q, "c1": c, "c2": None, "same_as": same})
        return out
    i, j = max(((i, j) for i in range(len(pts)) for j in range(i + 1, len(pts))), key=lambda ij: np.linalg.norm(pts[ij[0]][:2] - pts[ij[1]][:2]))
    c1, c2 = np.array([pts[i][0], pts[i][1], z]), np.array([pts[j][0], pts[j][1], z]); m = (c1 + c2) / 2.0
    l = (c2 - c1)[:2]; l = l / np.linalg.norm(l)
    perp = np.array([-l[1], l[0], 0.0])
    d_h = perp if float(np.dot(perp, u)) < 0.0 else -perp          # viewing direction pointing against u: the camera sits on the robot's side
    for spec in A_SPECS:
        pos, q = _pose_toward(m, d_h, spec.elevation_deg, spec.distance)
        out.append({"name": spec.name, "cam_pos": pos, "cam_quat": q, "c1": c1, "c2": c2, "same_as": None})
    return out


def hand_pose_from_camera(cam_pos, cam_quat, roll_deg: float = 0.0) -> tuple:
    """The hand pose that puts the wrist camera at (cam_pos, cam_quat) after rolling the camera about its viewing axis by roll_deg."""
    Rc = quat_to_rot(cam_quat) @ Rot.from_euler("z", np.radians(roll_deg)).as_matrix()   # the viewing axis is the camera's z (looking along -z)
    pm, qm = WRIST_MOUNT
    Rh = Rc @ quat_to_rot(qm).T
    return np.asarray(cam_pos, float) - Rh @ pm, rot_to_quat(Rh)


def camera_from_hand(hand_pos, hand_quat) -> tuple:
    """Where the wrist camera is for a hand pose (the forward map of the mount; tests and probes)."""
    Rh = quat_to_rot(hand_quat); pm, qm = WRIST_MOUNT
    return np.asarray(hand_pos, float) + Rh @ pm, rot_to_quat(Rh @ quat_to_rot(qm))
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `pilot/run.sh pytest tests/test_observe.py -q`
Expected: 5 passed

- [ ] **Step 5: Snapshot**

Run the SDD workspace's `snap.sh` with the message `observe: viewpoint geometry`.

---

### Task 2: Hybrid grounder

**Files:**
- Modify: `pilot/cap_pilot/perception.py` (the `CamGrounding` dataclass, lines 276-293)
- Modify: `pilot/cap_pilot/grounding.py` (append after `PointGrounder`; `GROUNDINGS`, `build_grounder`)
- Test: `pilot/tests/test_grounding.py` (append; the spec lists these tests under `test_observe.py`, they live beside the other grounders' tests)

**Interfaces:**
- Consumes: `best_result`, `choose_mask`, `point_in_mask`, `scale_point`, `CamGrounding`, `GroundedMasks` (existing).
- Produces: `CamGrounding.n_instances: int = 0`, `CamGrounding.instance_index: int | None = None`, `CamGrounding.flag: str | None = None` (also in `to_dict`); `instance_containing(results, xy) -> (rank | None, result | None)` where `rank` indexes the results sorted by score descending; `CamChoice(mask, score, gap, info: CamGrounding, text: list, point_results: list | None)`; `HybridGrounder(molmo, sam3, scale=2)` with `.name` (`"hybrid2x"` for scale 2, `"hybrid"` for 1), `.scale`, `.last`, `.ground_camera(fr, src, prompt, cam) -> CamChoice`, `.masks(frames, prompt, frames_hi=None) -> GroundedMasks`; `"hybrid2x"` in `GROUNDINGS`; `build_grounder("hybrid2x", sam3, molmo)`.

- [ ] **Step 1: Write the failing tests**

Append to `pilot/tests/test_grounding.py`:

```python
class _FakeSam3Instances:
    """Text prompt: two instances, a top-scored block at rows 10..20, columns 10..20 with score 0.6 and a second block at rows 10..20,
    columns 40..50 with score 0.4 (an empty list when `instances` is False). Point prompt: three nested blocks around the point, as _FakeSam3."""
    def __init__(self, instances=True, point_masks=True):
        self.instances, self.point_masks, self.calls = instances, point_masks, []

    def segment(self, rgb, prompt, cam=None):
        self.calls.append(("text", cam, prompt))
        if not self.instances:
            return []
        a = np.zeros(rgb.shape[:2], bool); a[10:20, 10:20] = True
        b = np.zeros(rgb.shape[:2], bool); b[10:20, 40:50] = True
        return [{"mask": b, "score": 0.4}, {"mask": a, "score": 0.6}]           # unsorted on purpose

    def segment_point(self, rgb, xy):
        self.calls.append(("point", tuple(xy)))
        if not self.point_masks:
            return []
        H, W = rgb.shape[:2]; x, y = int(xy[0]), int(xy[1]); out = []
        for half, score in ((1, 0.9), (3, 0.7), (8, 0.5)):
            m = np.zeros((H, W), bool); m[max(y - half, 0):y + half + 1, max(x - half, 0):x + half + 1] = True
            out.append({"mask": m, "score": score})
        return out


def test_instance_containing_ranks_by_score():
    from cap_pilot.grounding import instance_containing
    res = _FakeSam3Instances().segment(np.zeros((48, 64, 3), np.uint8), "x")
    rank, inst = instance_containing(res, (15, 15))
    assert rank == 0 and inst["score"] == 0.6
    rank, inst = instance_containing(res, (45, 15))
    assert rank == 1 and inst["score"] == 0.4
    assert instance_containing(res, (50, 40)) == (None, None) and instance_containing(res, None) == (None, None) and instance_containing([], (1, 1)) == (None, None)


def test_hybrid_grounder_picks_the_instance_under_the_point_and_flags_the_fallbacks():
    from cap_pilot.grounding import HybridGrounder, GROUNDINGS, build_grounder
    fr, hi = _frames(), _frames(128, 96)
    # agentview: the point (2x 90, 30 -> 1x 45, 15) is in the second instance; wrist: the point is in the top instance
    molmo = _FakeMolmoByCamera({"alphabet soup": [((90, 30), "<points ...>"), ((30, 30), "<points ...>")]})
    g = HybridGrounder(molmo, _FakeSam3Instances(), scale=2)
    assert g.name == "hybrid2x" and g.scale == 2 and "hybrid2x" in GROUNDINGS
    out = g.masks(fr, "alphabet soup", hi)
    a, w = out["agentview"], out["robot0_eye_in_hand"]
    assert int(a[0].sum()) == 100 and a[1] == 0.4 and abs(a[2] - 0.2) < 1e-9             # the second instance; gap = top minus second by score
    assert g.last["agentview"].used == "point_instance" and g.last["agentview"].instance_index == 1 and g.last["agentview"].n_instances == 2 and g.last["agentview"].flag is None
    assert g.last["agentview"].point == (45, 15) and g.last["agentview"].point_hi == (90, 30)
    assert int(w[0].sum()) == 100 and w[1] == 0.6 and g.last["robot0_eye_in_hand"].instance_index == 0
    assert out.grounding["agentview"]["instance_index"] == 1 and out.grounding["agentview"]["flag"] is None and out.grounding["agentview"]["n_instances"] == 2
    # the point in no instance: the top-scored point mask, flagged
    g2 = HybridGrounder(_FakeMolmo({"alphabet soup": ((100, 80), "<points ...>")}), _FakeSam3Instances(), scale=2)
    out2 = g2.masks(fr, "alphabet soup", hi)
    assert int(out2["agentview"][0].sum()) == 9 and out2["agentview"][1] == 0.9
    assert g2.last["agentview"].used == "point" and g2.last["agentview"].flag == "point_outside_text" and g2.last["agentview"].instance_index is None and g2.last["agentview"].n_masks == 3
    # no point: the top-scored text instance, flagged
    g3 = HybridGrounder(_FakeMolmo({"alphabet soup": (None, "There are none.")}), _FakeSam3Instances(), scale=2)
    out3 = g3.masks(fr, "alphabet soup", hi)
    assert int(out3["agentview"][0].sum()) == 100 and out3["agentview"][1] == 0.6 and g3.last["agentview"].used == "text" and g3.last["agentview"].flag == "no_point" and g3.last["agentview"].instance_index == 0
    # the point in no instance and no point mask either: the top text instance, still flagged
    g4 = HybridGrounder(_FakeMolmo({"alphabet soup": ((100, 80), "<points ...>")}), _FakeSam3Instances(point_masks=False), scale=2)
    out4 = g4.masks(fr, "alphabet soup", hi)
    assert int(out4["agentview"][0].sum()) == 100 and g4.last["agentview"].used == "text_fallback" and g4.last["agentview"].flag == "point_outside_text"
    # nothing at all: no mask, no exception
    g5 = HybridGrounder(_FakeMolmo({"alphabet soup": (None, "There are none.")}), _FakeSam3Instances(instances=False), scale=2)
    out5 = g5.masks(fr, "alphabet soup", hi)
    assert out5["agentview"][0] is None and out5["agentview"][1] == 0.0 and g5.last["agentview"].flag == "no_point" and g5.last["agentview"].n_instances == 0
    with pytest.raises(ValueError):
        g.masks(fr, "alphabet soup", None)                                                     # a 2x grounder needs frames_hi
    assert build_grounder("hybrid2x", _FakeSam3Instances(), molmo).name == "hybrid2x"
    with pytest.raises(ValueError):
        build_grounder("hybrid2x", _FakeSam3Instances())


def test_hybrid_ground_camera_matches_masks():
    from cap_pilot.grounding import HybridGrounder
    fr, hi = _frames(), _frames(128, 96)
    g = HybridGrounder(_FakeMolmo({"alphabet soup": ((90, 30), "<points ...>")}), _FakeSam3Instances(), scale=2)
    ch = g.ground_camera(fr["agentview"], hi["agentview"], "alphabet soup", "agentview")
    out = g.masks(fr, "alphabet soup", hi)
    assert np.array_equal(ch.mask, out["agentview"][0]) and ch.score == out["agentview"][1] and ch.info.to_dict()["instance_index"] == 1
    assert [r["score"] for r in ch.text] == [0.6, 0.4] and ch.point_results is None     # text sorted by score; no point call was needed


def test_cam_grounding_new_fields_default_and_serialise():
    from cap_pilot.perception import CamGrounding
    d = CamGrounding("text").to_dict()
    assert d["n_instances"] == 0 and d["instance_index"] is None and d["flag"] is None
    assert CamGrounding("point", n_instances=2, instance_index=1, flag="point_outside_text").to_dict()["flag"] == "point_outside_text"
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `pilot/run.sh pytest tests/test_grounding.py -q -k "instance_containing or hybrid or new_fields"`
Expected: FAIL with `ImportError: cannot import name 'instance_containing'` (and `TypeError` on the unexpected `n_instances` keyword)

- [ ] **Step 3: Extend `CamGrounding`**

In `pilot/cap_pilot/perception.py`, change the dataclass to:

```python
@dataclass
class CamGrounding:
    """How one camera's mask was obtained. used: text | point | text_fallback (no point or no point mask) | none (strict: no cloud) |
    point_instance (hybrid: the text instance under Molmo's point). flag (hybrid): None | point_outside_text | no_point."""
    used: str
    point: tuple | None = None       # pixel in the 1x frame handed to SAM3
    point_hi: tuple | None = None    # pixel in the Molmo frame when that frame was larger
    raw: str = ""                    # Molmo's answer text
    latency_s: float = 0.0
    rule: str | None = None
    n_masks: int = 0
    mask_scores: list = field(default_factory=list)
    mask_px: list = field(default_factory=list)
    n_instances: int = 0             # hybrid: text instances returned for the prompt
    instance_index: int | None = None   # hybrid: rank (by score, 0 = top) of the instance used; None when the mask is not a text instance
    flag: str | None = None          # hybrid: why the instance under the point was not used

    def to_dict(self) -> dict:
        return {"used": self.used, "point": None if self.point is None else [int(self.point[0]), int(self.point[1])],
                "point_hi": None if self.point_hi is None else [int(self.point_hi[0]), int(self.point_hi[1])], "raw": self.raw,
                "latency_s": float(self.latency_s), "rule": self.rule, "n_masks": int(self.n_masks),
                "mask_scores": [float(s) for s in self.mask_scores], "mask_px": [int(p) for p in self.mask_px],
                "n_instances": int(self.n_instances), "instance_index": (None if self.instance_index is None else int(self.instance_index)), "flag": self.flag}
```

- [ ] **Step 4: Add the hybrid grounder**

Append to `pilot/cap_pilot/grounding.py` after `PointGrounder` (before `GROUNDINGS`):

```python
def instance_containing(results: list, xy):
    """(rank, result) of the highest-scored SAM3 text instance whose mask holds the pixel, rank into the results sorted by score descending;
    (None, None) when no instance holds it, there are none, or there is no point."""
    if xy is None or not results:
        return None, None
    order = sorted(results, key=lambda r: float(r["score"]), reverse=True)
    for rank, r in enumerate(order):
        if point_in_mask(np.asarray(r["mask"], bool), xy):
            return rank, r
    return None, None


@dataclass
class CamChoice:
    mask: np.ndarray | None
    score: float
    gap: float
    info: CamGrounding
    text: list                       # the text instances, sorted by score descending
    point_results: list | None       # SAM3's point-prompt masks when they were asked for, else None


class HybridGrounder:
    """Design D (observe subtask): Molmo's identity on SAM3's whole text masks. Per camera, the text prompt's instances and Molmo's point on a
    `scale`x render; the mask is the highest-scored instance holding the point. No instance holds it: the top-scored point-prompt mask at the
    point (flag point_outside_text; the top text instance if SAM3 returns no point mask). No point: the top-scored text instance (flag no_point)."""

    def __init__(self, molmo, sam3, scale: int = 2):
        if int(scale) < 1:
            raise ValueError(f"scale {scale!r}")
        self.molmo, self.sam3, self.scale = molmo, sam3, int(scale)
        self.last = {}

    @property
    def name(self) -> str:
        return "hybrid" + ("" if self.scale == 1 else f"{self.scale}x")

    def ground_camera(self, fr, src, prompt: str, cam: str) -> CamChoice:
        """One camera: fr is the 1x frame (SAM3, depth), src the frame Molmo sees (fr itself at scale 1)."""
        t0 = time.time()
        text = sorted(self.sam3.segment(fr.rgb, prompt, cam=cam), key=lambda r: float(r["score"]), reverse=True)
        top_mask, top_score, top_gap = best_result(text)
        ans = self.molmo.point(src.rgb, prompt)
        factor = src.rgb.shape[1] / fr.rgb.shape[1]
        xy = ans.xy if self.scale == 1 else scale_point(ans.xy, factor)
        if xy is not None:
            xy = (min(xy[0], fr.rgb.shape[1] - 1), min(xy[1], fr.rgb.shape[0] - 1))
        info = CamGrounding("text", point=xy, point_hi=(ans.xy if self.scale > 1 else None), raw=ans.raw, rule="instance", n_instances=len(text))
        point_results = None
        if xy is None:
            mask, score, gap = top_mask, top_score, top_gap
            info.flag, info.instance_index = "no_point", (0 if text else None)
        else:
            rank, inst = instance_containing(text, xy)
            if inst is not None:
                mask, score, gap = np.asarray(inst["mask"], bool), float(inst["score"]), top_gap
                info.used, info.instance_index = "point_instance", rank
            else:
                point_results = self.sam3.segment_point(fr.rgb, xy)
                info.flag = "point_outside_text"
                if point_results:
                    mask, score, gap = choose_mask(point_results, "max_score")
                    info.used, info.n_masks = "point", len(point_results)
                    info.mask_scores = [float(r["score"]) for r in point_results]
                    info.mask_px = [int(np.asarray(r["mask"], bool).sum()) for r in point_results]
                else:
                    mask, score, gap = top_mask, top_score, top_gap
                    info.used = "text_fallback"
        info.latency_s = time.time() - t0
        return CamChoice(mask, float(score), float(gap), info, text, point_results)

    def masks(self, frames: dict, prompt: str, frames_hi: dict | None = None) -> GroundedMasks:
        if self.scale > 1:
            for cam, fr in frames.items():
                want = (self.scale * fr.rgb.shape[0], self.scale * fr.rgb.shape[1])
                if not frames_hi or cam not in frames_hi or frames_hi[cam].rgb.shape[:2] != want:
                    raise ValueError(f"{self.name} needs frames_hi rendered at {self.scale}x ({want[1]}x{want[0]} for {cam!r})")
        out, self.last = {}, {}
        for cam, fr in frames.items():
            ch = self.ground_camera(fr, frames_hi[cam] if self.scale > 1 else fr, prompt, cam)
            out[cam] = (ch.mask, ch.score, ch.gap, ch.info.latency_s)
            self.last[cam] = ch.info
        return GroundedMasks(out, {cam: g.to_dict() for cam, g in self.last.items()})
```

Then change the tail of the module:

```python
GROUNDINGS = ("text", "point", "point_whole", "point2x", "point2x_whole", "point_whole_strict", "point2x_whole_strict", "hybrid2x")
_POINT_SPECS = {"point": ("max_score", "text", 1), "point_whole": ("largest", "text", 1), "point2x": ("max_score", "text", 2),
                "point2x_whole": ("largest", "text", 2), "point_whole_strict": ("largest", "none", 1), "point2x_whole_strict": ("largest", "none", 2)}


def build_grounder(name: str, sam3, molmo=None):
    """A grounder by its run name (`--grounding`)."""
    if name == "text":
        return TextGrounder(sam3)
    if name not in _POINT_SPECS and name != "hybrid2x":
        raise ValueError(f"unknown grounding {name!r}; one of {GROUNDINGS}")
    if molmo is None:
        raise ValueError(f"grounding {name!r} needs a Molmo client")
    if name == "hybrid2x":
        return HybridGrounder(molmo, sam3, scale=2)
    rule, fallback, scale = _POINT_SPECS[name]
    return PointGrounder(molmo, sam3, rule=rule, fallback=fallback, scale=scale)
```

- [ ] **Step 5: Run the tests to verify they pass**

Run: `pilot/run.sh pytest tests/test_grounding.py tests/test_perception.py tests/test_harness.py tests/test_grounding_measure.py -q`
Expected: all pass (the new four included; the harness's invalid-name test still passes because `"hybrid2x"` is a member of `GROUNDINGS`)

- [ ] **Step 6: Snapshot**

Run `snap.sh` with the message `observe: hybrid grounder`.

---

### Task 3: Simulator helpers: reachability, posed wrist capture, virtual camera

**Files:**
- Modify: `pilot/cap_pilot/observe.py` (append)
- Test: `pilot/tests/test_observe.py` (append; `@pytest.mark.slow`, needs `PILOT_SLOW=1` and GPU 1, no servers)

**Interfaces:**
- Consumes: `cap_pilot.kinematics.Kin` (`ik_hand(pos, quat, prev=None, init=None) -> IKResult(q, pos_err, ang_err_deg, ok)`, `SEEDS`, `within_limits(q)`), `cap_pilot.collision.KinematicWorld.check(q7, ctx) -> CollisionResult(free, pairs)`, `cap_pilot.collision.CheckContext(poses=...)`, `Scene.snapshot()/restore()`, `Scene.jadr`, `Scene.finger_adr`, `perception.capture(scene, cam, W, H, seg)`.
- Produces: `reachability(kin, world, cam_pos, cam_quat, ctx_est, ctx_true, rolls=ROLLS_DEG) -> dict` with keys `ik_ok, available, roll_deg, q, pos_err, ang_err, free_est, pairs_est, free_true, pairs_true, n_ik`; `PosedWristCapture(scene)` context manager with `capture(q, scale=1, W=800, H=512) -> CameraFrame` (name `robot0_eye_in_hand`); `VirtualCamera(scene, cam="sideview", fovy=75.0)` context manager with `capture(pos, quat, scale=1, W=800, H=512) -> CameraFrame` (name `sideview`).

- [ ] **Step 1: Write the failing slow tests**

Append to `pilot/tests/test_observe.py`:

```python
@pytest.fixture(scope="module")
def sim():
    import os
    from cap_pilot import bootstrap
    bootstrap.setup(os.environ.get("PILOT_GPU", "1"))
    from cap_pilot.scene import Scene
    from cap_pilot.scenecfg import SCENES
    from cap_pilot.layouts import load_specs
    from cap_pilot.kinematics import Kin
    from cap_pilot.collision import KinematicWorld
    cfg = SCENES["scene2"]; load_specs(cfg)
    s = Scene(config=cfg); k = Kin(s.base_pos); w = KinematicWorld(s, k)
    yield s, k, w, cfg
    s.close()


@pytest.mark.slow
def test_reachability_home_pose_is_reachable_and_free(sim):
    import mujoco
    from cap_pilot.observe import reachability, camera_from_hand
    from cap_pilot.collision import CheckContext
    s, k, w, cfg = sim
    hb = s.hand_body
    cam_pos, cam_q = camera_from_hand(s.data.xpos[hb], s.data.xquat[hb])
    cid = mujoco.mj_name2id(s.model, mujoco.mjtObj.mjOBJ_CAMERA, "robot0_eye_in_hand")
    assert np.allclose(cam_pos, s.data.cam_xpos[cid], atol=2e-3)                       # the mount constants match the model
    ctx = CheckContext(poses=s.world_state().poses)
    r = reachability(k, w, cam_pos, cam_q, ctx, ctx)
    assert r["ik_ok"] and r["available"] and r["free_est"] and r["free_true"] and r["roll_deg"] == 0.0
    assert np.allclose(r["q"], s.home_q, atol=0.05) and r["pos_err"] < 0.006 and r["ang_err"] < 4.0 and r["n_ik"] >= 1
    # a camera 1 m under the table: no IK solution, no exception
    r2 = reachability(k, w, np.array([-0.1, 0.0, -0.6]), cam_q, ctx, ctx)
    assert r2["ik_ok"] is False and r2["available"] is False and r2["q"] is None and r2["free_est"] is None and r2["free_true"] is None


@pytest.mark.slow
def test_reachability_reports_a_blocked_view(sim):
    from cap_pilot.observe import reachability, camera_pose, FAMILY
    from cap_pilot.collision import CheckContext
    s, k, w, cfg = sim
    truth = s.world_state().poses
    c = np.array([-0.15, 0.0, 0.475]); u = np.array([-1.0, 0.0, 0.0])                      # a synthetic can centre near the robot, agentview looking toward -x
    # C180 (0.22 m, 60 deg, from the robot's side): the fingertips end 0.114 m from c along the viewing line, 0.057 m toward the camera and 0.099 m up;
    # a phantom ketchup bottle (14.6 cm tall) planted there in the planning state blocks the view, while the true state (bottle elsewhere) does not
    spec = next(v for v in FAMILY if v.name == "C180")
    pos, q = camera_pose(c, u, spec)
    fake = dict(truth); fake["ketchup_1"] = (np.array([c[0] - 0.06, c[1], truth["ketchup_1"][0][2]]), truth["ketchup_1"][1])
    r = reachability(k, w, pos, q, CheckContext(poses=fake), CheckContext(poses=truth))
    assert r["ik_ok"] is True and r["available"] is False and r["free_est"] is False and r["pairs_est"] and r["free_true"] is None
    r_true = reachability(k, w, pos, q, CheckContext(poses=truth), CheckContext(poses=truth))
    assert r_true["ik_ok"] is True and r_true["available"] is True and r_true["free_true"] is True


@pytest.mark.slow
def test_posed_wrist_capture_renders_and_restores_bit_for_bit(sim):
    import mujoco
    from cap_pilot.observe import PosedWristCapture, VirtualCamera, camera_pose, FAMILY
    from cap_pilot.perception import capture
    s, k, w, cfg = sim
    before = s.snapshot(); home_a = capture(s, "agentview", seg=False); home_w = capture(s, "robot0_eye_in_hand", seg=False)
    q = s.home_q.copy(); q[3] += 0.4; q[5] -= 0.4
    with PosedWristCapture(s) as pw:
        f1 = pw.capture(q); f2 = pw.capture(q, scale=2)
        assert f1.name == "robot0_eye_in_hand" and f1.rgb.shape == (512, 800, 3) and f2.rgb.shape == (1024, 1600, 3)
        assert np.abs(f1.rgb.astype(int) - home_w.rgb.astype(int)).mean() > 1.0            # a different arm pose, a different image
        assert np.allclose(s.data.qpos[s.jadr], q)
    after = s.snapshot()
    assert np.array_equal(before.phys, after.phys) and np.allclose(s.data.qpos[s.jadr], s.home_q, atol=1e-9)
    assert np.array_equal(capture(s, "agentview", seg=False).rgb, home_a.rgb)
    cid = mujoco.mj_name2id(s.model, mujoco.mjtObj.mjOBJ_CAMERA, "sideview")
    p0, q0, f0 = s.model.cam_pos[cid].copy(), s.model.cam_quat[cid].copy(), float(s.model.cam_fovy[cid])
    pos, quat = camera_pose(np.asarray(s.world_state().poses["alphabet_soup_1"][0]), np.array([-1.0, 0.0, 0.0]), FAMILY[0])
    with VirtualCamera(s) as vc:
        g1 = vc.capture(pos, quat); g2 = vc.capture(pos, quat, scale=2)
        assert g1.name == "sideview" and g1.rgb.shape == (512, 800, 3) and g2.rgb.shape == (1024, 1600, 3)
        assert np.allclose(s.data.cam_xpos[cid], pos, atol=1e-6) and float(s.model.cam_fovy[cid]) == 75.0
        assert np.allclose(g1.t, pos, atol=1e-6) and g1.depth.shape == (512, 800)              # the frame carries the moved camera's extrinsics
    assert np.array_equal(s.model.cam_pos[cid], p0) and np.array_equal(s.model.cam_quat[cid], q0) and float(s.model.cam_fovy[cid]) == f0
    assert np.array_equal(capture(s, "agentview", seg=False).rgb, home_a.rgb)
```

- [ ] **Step 2: Run the slow tests to verify they fail**

Run: `PILOT_SLOW=1 pilot/run.sh pytest tests/test_observe.py -q -k "reachability or posed_wrist"`
Expected: FAIL with `ImportError: cannot import name 'reachability'`

- [ ] **Step 3: Append the simulator helpers**

Append to `pilot/cap_pilot/observe.py`:

```python
def _pairs(res) -> list:
    return [[str(a), str(b), float(d)] for a, b, d in list(res.pairs)[:5]]


def reachability(kin, world, cam_pos, cam_quat, ctx_est, ctx_true, rolls=ROLLS_DEG) -> dict:
    """Can the wrist camera take this viewing pose. Over the rolls about the viewing axis and the IK seeds, the first configuration that
    meets the planner's thresholds and is free against the planning state (ctx_est) makes the view available; it is then also checked
    against the true state (evaluation). Without any accepted IK solution: ik_ok False. With solutions but none free: the first solution,
    available False, the truth check not made (None)."""
    first = None; n_ik = 0
    for roll in rolls:
        hp, hq = hand_pose_from_camera(cam_pos, cam_quat, roll)
        for init in [None] + list(kin.SEEDS):
            r = kin.ik_hand(hp, hq, init=init); n_ik += 1
            if not (r.pos_err < IK_POS_TOL and r.ang_err_deg < IK_ANG_TOL_DEG and kin.within_limits(r.q)):
                continue
            ce = world.check(r.q, ctx_est)
            rec = {"ik_ok": True, "available": False, "roll_deg": float(roll), "q": [float(v) for v in r.q], "pos_err": float(r.pos_err),
                   "ang_err": float(r.ang_err_deg), "free_est": bool(ce.free), "pairs_est": _pairs(ce), "free_true": None, "pairs_true": [], "n_ik": n_ik}
            if first is None:
                first = rec
            if ce.free:
                ct = world.check(r.q, ctx_true)
                rec.update({"available": True, "free_true": bool(ct.free), "pairs_true": _pairs(ct), "n_ik": n_ik})
                return rec
    if first is not None:
        first["n_ik"] = n_ik
        return first
    return {"ik_ok": False, "available": False, "roll_deg": None, "q": None, "pos_err": None, "ang_err": None, "free_est": None, "pairs_est": [],
            "free_true": None, "pairs_true": [], "n_ik": n_ik}


class PosedWristCapture:
    """Render the real wrist camera with the arm posed at a configuration, without stepping physics. The simulator state saved on entry
    is restored on exit, so the scene's objects and the controller are exactly as before."""

    def __init__(self, scene):
        self.scene, self._snap = scene, None

    def __enter__(self):
        self._snap = self.scene.snapshot()
        return self

    def capture(self, q, scale: int = 1, W: int = 800, H: int = 512):
        import mujoco
        from cap_pilot.perception import capture
        d = self.scene.data
        d.qpos[self.scene.jadr] = np.asarray(q, float)
        d.qpos[self.scene.finger_adr] = [0.04, -0.04]
        mujoco.mj_forward(self.scene.model, d)
        return capture(self.scene, WRIST_CAM, W * scale, H * scale, seg=False)

    def __exit__(self, *exc):
        self.scene.restore(self._snap)
        return False


class VirtualCamera:
    """A world-attached spare camera moved to a pose, with the wrist camera's field of view: the frame a wrist camera would see at a pose
    the arm cannot take (no fingers, no arm). The camera's model fields are restored on exit."""

    def __init__(self, scene, cam: str = "sideview", fovy: float = WRIST_FOVY):
        import mujoco
        self.scene, self.cam, self.fovy = scene, cam, float(fovy)
        self.cid = mujoco.mj_name2id(scene.model, mujoco.mjtObj.mjOBJ_CAMERA, cam)
        if self.cid < 0 or scene.model.cam_bodyid[self.cid] != 0:
            raise ValueError(f"{cam!r} is not a world-attached camera of the model")
        self._saved = None

    def __enter__(self):
        m = self.scene.model
        self._saved = (m.cam_pos[self.cid].copy(), m.cam_quat[self.cid].copy(), float(m.cam_fovy[self.cid]))
        return self

    def capture(self, pos, quat, scale: int = 1, W: int = 800, H: int = 512):
        import mujoco
        from cap_pilot.perception import capture
        m = self.scene.model
        m.cam_pos[self.cid] = np.asarray(pos, float); m.cam_quat[self.cid] = np.asarray(quat, float); m.cam_fovy[self.cid] = self.fovy
        mujoco.mj_forward(m, self.scene.data)
        return capture(self.scene, self.cam, W * scale, H * scale, seg=False)

    def __exit__(self, *exc):
        import mujoco
        m = self.scene.model
        m.cam_pos[self.cid], m.cam_quat[self.cid], m.cam_fovy[self.cid] = self._saved
        mujoco.mj_forward(m, self.scene.data)
        return False
```

- [ ] **Step 4: Run the slow tests to verify they pass**

Run: `PILOT_SLOW=1 pilot/run.sh pytest tests/test_observe.py -q`
Expected: 8 passed (5 pure + 3 slow). If `test_reachability_reports_a_blocked_view` finds the phantom bottle does not block C180 (no contact pair reported), move the phantom 1 cm further toward the camera (`c[0] - 0.07`) and re-run; the test's point is a view that is free in truth and blocked on the planning state. If instead the true state blocks it (an object of the initial layout sits there), move `c` by 5 cm along y.

- [ ] **Step 5: Snapshot**

Run `snap.sh` with the message `observe: reachability and posed capture`.

---

### Task 4: Measurement core: per-camera records, trigger, adoption, rows

**Files:**
- Create: `pilot/cap_pilot/observe_measure.py`
- Test: `pilot/tests/test_observe_measure.py`

**Interfaces:**
- Consumes: Task 1 (`AGREE_M`, `ORDER`, `FAMILY`, `candidate_views`, `camera_pose`, `horizontal_dir`), Task 2 (`HybridGrounder.ground_camera -> CamChoice`, `instance_containing`), `grounding_measure.Memo`, `grounding_measure.condition_summary`, `grounding_measure.mask_landing`, `grounding_measure._answer_kind`, `grounding.landing`, `grounding.point_in_mask`, `perception.GroundedMasks`, `perception.TextGrounder`, `grounding.PointGrounder`, `primitive.stable_seed`.
- Produces: `X_THRESHOLDS = (0.02, 0.03, 0.04)`; `single_view_estimate(est, frame, obj, mask, score, gap, seed) -> ObjectEstimate | None`; `est_summary(e, obj, truth_xy) -> dict | None` (`center, extent, n_points, landing, err_norm`); `cam_record(hybrid, est, frame, frame_hi, prompt, obj, truth_xy, seed, hypothetical=False) -> dict` (its `molmo.latency_s` is Molmo's own request latency, read from the memoised answer; `molmo.wall_s` is the camera's whole grounding time); `candidates(home) -> list[dict]` (`center [x, y, z], source, landing`); `trigger_flags(home, merged_xy, obj, working) -> dict` (`W, X2, X3, X4, D, view_distance, primary`); `adoption(cands, views, order=ORDER, tol=AGREE_M) -> dict` (`resolved, adopted_view, adopted_with, n_views_used, center`); `observe_object(hybrid, est, obj, prompt, truth_xy, home, c, u, h_ests, observe_fn, seed_parts, keep) -> dict`; `measure_state_observe(est, memo, hybrid, grounders, frames, frames_hi, working, prompts, truth_xy, table_top, meta, observe_fn, control_frac) -> list[dict]`; `control_sampled(layout_id, k, obj, frac) -> bool`.

The `observe_fn` contract (the script supplies it in Task 5; tests supply a fake): `observe_fn(cam_pos, cam_quat, h_ests) -> (reach: dict, frame_1x, frame_2x)`; `h_ests` maps every working object to its merged H `ObjectEstimate` (failed ones included), from which the script builds the planning state for the collision check; `reach` is `reachability`'s dict; the frames are the real wrist camera's when `reach["available"]`, else the virtual camera's. The frames an `observe_fn` returns are kept alive until the state's rows are written (`keep`), because `Memo` keys its caches by the identity of the frame's rgb array and a freed array's id can be reused.

- [ ] **Step 1: Write the failing tests**

```python
# pilot/tests/test_observe_measure.py
import numpy as np
import pytest
from tests.test_grounding import _frames, _FakeMolmo, _FakeMolmoByCamera, _FakeSam3Instances


def _fr(W=64, H=48, depth=0.10):
    """Synthetic 1x frames for the measurement tests: both cameras share one pose and a flat 0.10 m depth, so the same pixels in the two cameras
    are the same world points (the views can agree) and the fake text instances (columns 10..20 and 40..50) are about 5 cm apart."""
    from cap_pilot.perception import CameraFrame, intrinsics
    K = intrinsics(45.0, W, H); t = np.array([0.6, 0.0, 0.96])
    return {cam: CameraFrame(cam, np.zeros((H, W, 3), np.uint8), np.full((H, W), depth, np.float32), None, K, np.eye(3), t) for cam in ("agentview", "robot0_eye_in_hand")}


def _setup(molmo):
    from cap_pilot.perception import PoseEstimator
    from cap_pilot.grounding import HybridGrounder
    from cap_pilot.grounding_measure import Memo
    memo = Memo(_FakeSam3Instances(), molmo)
    est = PoseEstimator(scene=None, client=memo, prompts={"alphabet_soup_1": "alphabet soup", "tomato_sauce_1": "tomato sauce"}, W=64, H=48)
    return memo, est, HybridGrounder(memo, memo, scale=2)


def _truth(fr):
    """Truth under the fake frames: the top text block's centre is the alphabet soup, the second block's the tomato sauce."""
    from cap_pilot.observe_measure import single_view_estimate
    a = np.zeros((48, 64), bool); a[10:20, 10:20] = True
    b = np.zeros((48, 64), bool); b[10:20, 40:50] = True
    from cap_pilot.perception import PoseEstimator
    e = PoseEstimator(scene=None, client=None)
    ca = single_view_estimate(e, fr["agentview"], "alphabet_soup_1", a, 0.6, 0.2, 1).center
    cb = single_view_estimate(e, fr["agentview"], "tomato_sauce_1", b, 0.4, 0.2, 1).center
    return {"alphabet_soup_1": (float(ca[0]), float(ca[1]), 0.45), "tomato_sauce_1": (float(cb[0]), float(cb[1]), 0.45), "basket_1": (0.5, 0.5, 0.45)}


def test_single_view_estimate_and_summary():
    from cap_pilot.observe_measure import single_view_estimate, est_summary
    from cap_pilot.perception import PoseEstimator
    fr = _fr(); e = PoseEstimator(scene=None, client=None)
    m = np.zeros((48, 64), bool); m[10:20, 10:20] = True
    a = single_view_estimate(e, fr["agentview"], "alphabet_soup_1", m, 0.6, 0.2, 7)
    b = single_view_estimate(e, fr["agentview"], "alphabet_soup_1", m, 0.6, 0.2, 7)
    assert a is not None and np.allclose(a.center, b.center) and a.merge_mode == "agent"           # seeded: identical
    w = single_view_estimate(e, fr["robot0_eye_in_hand"], "alphabet_soup_1", m, 0.6, 0.2, 7)
    assert w is not None and w.merge_mode == "wrist"
    assert single_view_estimate(e, fr["agentview"], "alphabet_soup_1", None, 0.0, 0.0, 7) is None
    assert single_view_estimate(e, fr["agentview"], "alphabet_soup_1", np.zeros((48, 64), bool), 0.0, 0.0, 7) is None
    truth = {"alphabet_soup_1": (a.center[0] + 0.01, a.center[1], 0.45), "basket_1": (0.5, 0.5, 0.45)}
    s = est_summary(a, "alphabet_soup_1", truth)
    assert set(s) == {"center", "extent", "n_points", "landing", "err_norm"} and s["landing"] == "alphabet_soup_1" and abs(s["err_norm"] - 0.01) < 1e-6
    assert est_summary(None, "alphabet_soup_1", truth) is None


def test_cam_record_fields_and_the_three_cases():
    from cap_pilot.observe_measure import cam_record
    fr, hi = _fr(), _frames(128, 96); truth = _truth(fr)
    memo, est, hyb = _setup(_FakeMolmo({"alphabet soup": ((90, 30), "<points ...>")}))      # the point (2x 90, 30 -> 45, 15) lands in the second instance
    r = cam_record(hyb, est, fr["agentview"], hi["agentview"], "alphabet soup", "alphabet_soup_1", truth, seed=1)
    assert set(r) >= {"name", "hypothetical", "instances", "molmo", "point_mask", "chosen", "chosen_estimate", "text_top_estimate"}
    assert r["name"] == "agentview" and r["hypothetical"] is False
    assert [i["score"] for i in r["instances"]] == [0.6, 0.4] and r["instances"][1]["contains_point"] is True and r["instances"][0]["contains_point"] is False
    assert r["instances"][0]["landing"] == "alphabet_soup_1" and r["instances"][1]["landing"] == "tomato_sauce_1"
    assert r["molmo"]["point"] == [45, 15] and r["molmo"]["kind"] == "point" and r["molmo"]["latency_s"] == 0.01 and r["molmo"]["wall_s"] >= 0.01   # the fake answers in 0.01 s; wall includes SAM3
    assert r["chosen"] == {"source": "text_instance", "instance_index": 1, "flag": None, "px": 100, "landing": "tomato_sauce_1"}
    assert r["chosen_estimate"]["landing"] == "tomato_sauce_1" and r["text_top_estimate"]["landing"] == "alphabet_soup_1" and r["point_mask"] is None
    memo2, est2, hyb2 = _setup(_FakeMolmo({"alphabet soup": ((100, 80), "<points ...>")}))   # outside every instance: the point mask
    r2 = cam_record(hyb2, est2, fr["agentview"], hi["agentview"], "alphabet soup", "alphabet_soup_1", truth, seed=1)
    assert r2["chosen"]["source"] == "point_mask" and r2["chosen"]["flag"] == "point_outside_text" and r2["point_mask"]["px"] == 9
    memo3, est3, hyb3 = _setup(_FakeMolmo({"alphabet soup": (None, "There are none.")}))
    r3 = cam_record(hyb3, est3, fr["agentview"], hi["agentview"], "alphabet soup", "alphabet_soup_1", truth, seed=1, hypothetical=True)
    assert r3["chosen"]["source"] == "text_top" and r3["chosen"]["flag"] == "no_point" and r3["hypothetical"] is True and r3["molmo"]["kind"] == "none"
    # nothing at all: no instance, no point -> chosen px 0, estimates None, no exception
    from cap_pilot.perception import PoseEstimator
    from cap_pilot.grounding import HybridGrounder
    from cap_pilot.grounding_measure import Memo
    memo4 = Memo(_FakeSam3Instances(instances=False), _FakeMolmo({"alphabet soup": (None, "There are none.")}))
    est4 = PoseEstimator(scene=None, client=memo4, prompts={"alphabet_soup_1": "alphabet soup"}, W=64, H=48)
    r4 = cam_record(HybridGrounder(memo4, memo4, scale=2), est4, fr["agentview"], hi["agentview"], "alphabet soup", "alphabet_soup_1", truth, seed=1)
    assert r4["instances"] == [] and r4["chosen"]["px"] == 0 and r4["chosen_estimate"] is None and r4["text_top_estimate"] is None


def test_candidates_dedup_and_trigger_flags():
    from cap_pilot.observe_measure import cam_record, candidates, trigger_flags
    fr, hi = _fr(), _frames(128, 96); truth = _truth(fr)
    # agentview: Molmo on the second instance (disagrees with the text top); wrist: Molmo on the top instance
    memo, est, hyb = _setup(_FakeMolmoByCamera({"alphabet soup": [((90, 30), "<points ...>"), ((30, 30), "<points ...>")]}))
    home = {cam: cam_record(hyb, est, fr[cam], hi[cam], "alphabet soup", "alphabet_soup_1", truth, seed=1) for cam in fr}
    cands = candidates(home)
    assert len(cands) == 2 and {c["landing"] for c in cands} == {"alphabet_soup_1", "tomato_sauce_1"}       # four estimates, two distinct bodies
    assert all(len(c["center"]) == 3 for c in cands) and cands[0]["source"] == "agentview:chosen_estimate"
    merged = {"alphabet_soup_1": home["agentview"]["chosen_estimate"]["center"], "tomato_sauce_1": home["agentview"]["chosen_estimate"]["center"]}
    t = trigger_flags(home, merged, "alphabet_soup_1", ["alphabet_soup_1", "tomato_sauce_1"])
    assert t["W"] is True and t["X3"] is True and t["X2"] is True and t["X4"] is True and t["D"] is True and t["primary"] is True
    assert t["view_distance"] is not None and t["view_distance"] > 0.04
    # agreeing cameras, no duplicate: nothing fires
    memo2, est2, hyb2 = _setup(_FakeMolmo({"alphabet soup": ((30, 30), "<points ...>")}))
    home2 = {cam: cam_record(hyb2, est2, fr[cam], hi[cam], "alphabet soup", "alphabet_soup_1", truth, seed=1) for cam in fr}
    far = {"alphabet_soup_1": home2["agentview"]["chosen_estimate"]["center"], "tomato_sauce_1": [9.0, 9.0, 0.45]}
    t2 = trigger_flags(home2, far, "alphabet_soup_1", ["alphabet_soup_1", "tomato_sauce_1"])
    assert t2["W"] is False and t2["X3"] is False and t2["D"] is False and t2["primary"] is False and t2["view_distance"] < 0.03
    # one camera without an estimate: W from its flag, X undefined (False), no exception
    memo3, est3, hyb3 = _setup(_FakeMolmoByCamera({"alphabet soup": [((30, 30), "<points ...>"), (None, "There are none.")]}))
    home3 = {cam: cam_record(hyb3, est3, fr[cam], hi[cam], "alphabet soup", "alphabet_soup_1", truth, seed=1) for cam in fr}
    home3["robot0_eye_in_hand"]["chosen_estimate"] = None; home3["robot0_eye_in_hand"]["text_top_estimate"] = None
    t3 = trigger_flags(home3, far, "alphabet_soup_1", ["alphabet_soup_1", "tomato_sauce_1"])
    assert t3["W"] is True and t3["X3"] is False and t3["view_distance"] is None and t3["primary"] is True
    assert len(candidates(home3)) == 1


def _view(name, center, available=True, landing="alphabet_soup_1"):
    cam = None if center is None else {"chosen_estimate": {"center": list(center) + [0.45], "landing": landing}}
    return {"name": name, "available": available, "hypothetical": not available, "cam": cam if cam else {"chosen_estimate": None}}


def test_adoption_stops_at_the_first_agreement_and_skips_unavailable_views():
    from cap_pilot.observe_measure import adoption
    cands = [{"center": [0.0, 0.0, 0.45], "source": "agentview:chosen_estimate"}, {"center": [0.1, 0.0, 0.45], "source": "agentview:text_top_estimate"}]
    views = [_view("A-S", [0.101, 0.002]), _view("A-C", [0.0, 0.0]), _view("S180", [0.0, 0.0])]
    a = adoption(cands, views)
    assert a["resolved"] is True and a["adopted_view"] == "A-S" and a["adopted_with"] == "agentview:text_top_estimate" and a["n_views_used"] == 1
    assert np.allclose(a["center"], [0.1005, 0.001])
    # the first view unavailable: it is not taken; the second view agrees with the first candidate
    b = adoption(cands, [_view("A-S", [0.1, 0.0], available=False), _view("A-C", [0.001, 0.0]), _view("S180", [0.5, 0.5])])
    assert b["resolved"] is True and b["adopted_view"] == "A-C" and b["n_views_used"] == 1
    # a view without an estimate costs a view and agrees with nothing; a view agreeing with no candidate joins the pool
    c = adoption(cands, [_view("A-S", None), _view("A-C", [0.5, 0.5]), _view("S180", [0.501, 0.5])])
    assert c["resolved"] is True and c["adopted_view"] == "S180" and c["adopted_with"] == "view:A-C" and c["n_views_used"] == 3
    d = adoption(cands, [_view("A-S", [0.5, 0.5]), _view("A-C", [0.7, 0.7])])
    assert d["resolved"] is False and d["adopted_view"] is None and d["n_views_used"] == 2 and d["center"] is None
    # order and tolerance are parameters
    e = adoption(cands, views, order=("S180", "A-S"))
    assert e["adopted_view"] == "S180" and e["adopted_with"] == "agentview:chosen_estimate"
    assert adoption(cands, [_view("A-S", [0.035, 0.0])], tol=0.03)["resolved"] is False and adoption(cands, [_view("A-S", [0.035, 0.0])], tol=0.04)["resolved"] is True
    assert adoption([], views)["resolved"] is False                                           # no candidate at all: never adopts on the first view


def test_control_sampling_is_deterministic():
    from cap_pilot.observe_measure import control_sampled
    picks = [control_sampled("L-%03d" % i, 0, "butter_1", 0.2) for i in range(500)]
    assert 60 < sum(picks) < 140 and picks == [control_sampled("L-%03d" % i, 0, "butter_1", 0.2) for i in range(500)]
    assert not any(control_sampled("L-%03d" % i, 0, "butter_1", 0.0) for i in range(50)) and all(control_sampled("L-%03d" % i, 0, "butter_1", 1.0) for i in range(50))


def test_measure_state_observe_rows(monkeypatch):
    from cap_pilot.observe_measure import measure_state_observe
    from cap_pilot.perception import TextGrounder
    from cap_pilot.grounding import PointGrounder
    fr, hi = _fr(), _frames(128, 96); truth = _truth(fr)
    memo, est, hyb = _setup(_FakeMolmoByCamera({"alphabet soup": [((90, 30), "<points ...>"), ((30, 30), "<points ...>")],
                                                 "tomato sauce": [((90, 30), "<points ...>"), ((90, 30), "<points ...>")]}))
    grounders = {"H": hyb, "T": TextGrounder(memo), "P2x": PointGrounder(memo, memo, rule="max_score", fallback="text", scale=2)}
    seen = []

    def observe_fn(cam_pos, cam_quat, h_ests):
        assert set(h_ests) == {"alphabet_soup_1", "tomato_sauce_1"} and all(hasattr(e, "failed") for e in h_ests.values())
        seen.append(np.asarray(cam_pos))
        avail = len(seen) % 3 != 0                                                             # every third view is unavailable
        reach = {"ik_ok": True, "available": avail, "roll_deg": 0.0, "q": [0.0] * 7, "pos_err": 0.001, "ang_err": 0.1, "free_est": avail, "pairs_est": [],
                 "free_true": (True if avail else None), "pairs_true": [], "n_ik": 1}
        f1 = _fr()["robot0_eye_in_hand" if avail else "agentview"]; f2 = _frames(128, 96)["robot0_eye_in_hand" if avail else "agentview"]
        return reach, f1, f2
    meta = {"layout_id": "L-000A", "parent_id": "L-000", "k": 0, "scene": "scene2", "target": "alphabet_soup_1", "band": "near", "clearance": 0.02}
    rows = measure_state_observe(est, memo, hyb, grounders, fr, hi, ["alphabet_soup_1", "tomato_sauce_1"], est.prompts, truth, 0.4, meta, observe_fn, control_frac=1.0)
    assert [r["obj"] for r in rows] == ["alphabet_soup_1", "tomato_sauce_1"] and rows[0]["band"] == "near" and rows[0]["prompt"] == "alphabet soup"
    r = rows[0]
    assert set(r["conditions"]) == {"H", "T", "P2x"} and set(r["home"]) == {"agentview", "robot0_eye_in_hand"}
    assert set(r["trigger"]) == {"W", "X2", "X3", "X4", "D", "view_distance", "primary"} and r["trigger"]["primary"] is True
    assert r["observe"]["reason"] == "triggered" and len(r["observe"]["candidates"]) >= 1
    views = r["observe"]["views"]
    assert [v["name"] for v in views] == ["A-S", "A-C", "S180", "S90", "S-90", "S0", "C180", "C0", "Ctop"]
    assert all(set(v) >= {"name", "cam_pos", "cam_quat", "c1", "c2", "same_as", "reach", "available", "hypothetical", "cam"} for v in views)
    assert [v["available"] for v in views] == [True, True, False, True, True, False, True, True, False]
    assert views[2]["hypothetical"] is True and views[2]["cam"]["hypothetical"] is True and views[0]["cam"]["hypothetical"] is False
    assert set(r["observe"]["adoption"]) >= {"resolved", "adopted_view", "adopted_with", "n_views_used", "center", "landing", "err_norm"}
    assert r["conditions"]["H"]["grounding"]["agentview"]["instance_index"] == 1
    # the second object was observed as a control or because it triggered; either way the reason is recorded
    assert rows[1]["observe"] is None or rows[1]["observe"]["reason"] in ("triggered", "control")
    # determinism: the same inputs give the same rows
    seen.clear(); memo.clear()
    rows2 = measure_state_observe(est, memo, hyb, grounders, fr, hi, ["alphabet_soup_1", "tomato_sauce_1"], est.prompts, truth, 0.4, meta, observe_fn, control_frac=1.0)
    assert rows2[0]["conditions"]["H"]["center"] == r["conditions"]["H"]["center"] and rows2[0]["observe"]["adoption"] == r["observe"]["adoption"]


def test_measure_state_observe_without_centre_records_why():
    from cap_pilot.observe_measure import measure_state_observe
    from cap_pilot.perception import TextGrounder, PoseEstimator
    from cap_pilot.grounding import HybridGrounder, PointGrounder
    from cap_pilot.grounding_measure import Memo
    fr, hi = _fr(), _frames(128, 96); truth = _truth(fr)
    memo = Memo(_FakeSam3Instances(instances=False, point_masks=False), _FakeMolmo({"alphabet soup": (None, "There are none.")}))
    est = PoseEstimator(scene=None, client=memo, prompts={"alphabet_soup_1": "alphabet soup"}, W=64, H=48); hyb = HybridGrounder(memo, memo, scale=2)
    grounders = {"H": hyb, "T": TextGrounder(memo), "P2x": PointGrounder(memo, memo, rule="max_score", fallback="text", scale=2)}
    meta = {"layout_id": "L-000A", "parent_id": "L-000", "k": 0, "scene": "scene2", "target": "alphabet_soup_1", "band": "free", "clearance": 0.1}
    rows = measure_state_observe(est, memo, hyb, grounders, fr, hi, ["alphabet_soup_1"], est.prompts, truth, 0.4, meta, lambda p, q, e: (_ for _ in ()).throw(AssertionError("no view should be taken")), control_frac=1.0)
    r = rows[0]
    assert r["conditions"]["H"]["failed"] is True and r["trigger"]["W"] is True and r["trigger"]["primary"] is True
    assert r["observe"]["reason"] == "no_centre" and r["observe"]["views"] == [] and r["observe"]["adoption"]["resolved"] is False
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `pilot/run.sh pytest tests/test_observe_measure.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'cap_pilot.observe_measure'`

- [ ] **Step 3: Write the measurement module**

```python
# pilot/cap_pilot/observe_measure.py
"""Offline measurement of the observe subtask (design Sections 2 to 4): per-camera records of the hybrid grounding, the agent-visible
trigger, the candidate-aware views, the adoption rule, one row per working object. Truth enters the evaluation fields only."""
from __future__ import annotations
import numpy as np
from cap_pilot.perception import GroundedMasks
from cap_pilot.primitive import stable_seed
from cap_pilot.grounding import landing, point_in_mask, scale_point
from cap_pilot.grounding_measure import condition_summary, mask_landing, _answer_kind
from cap_pilot.observe import AGREE_M, ORDER, FAMILY, candidate_views, camera_pose, horizontal_dir

X_THRESHOLDS = (0.02, 0.03, 0.04)
HOME_CAMS = ("agentview", "robot0_eye_in_hand")


def _frame_key(name: str) -> str:
    return "agentview" if name == "agentview" else "robot0_eye_in_hand"


def single_view_estimate(est, frame, obj: str, mask, score: float, gap: float, seed: int):
    """The box from one camera's mask alone: the per-view centre the trigger and the adoption rule compare. None without a usable mask or cloud.
    Any camera other than the agentview is handed to the estimator as the wrist view (the only other key it knows)."""
    if mask is None or not np.any(mask):
        return None
    key = _frame_key(frame.name)
    est.rng = np.random.default_rng(seed)
    e = est.estimate_from_masks({key: frame}, obj, GroundedMasks({key: (np.asarray(mask, bool), float(score), float(gap), 0.0)}, {}), "agentview" if key == "agentview" else "wrist")
    return None if (e.failed or e.center is None) else e


def est_summary(e, obj: str, truth_xy: dict):
    if e is None:
        return None
    c = np.asarray(e.center, float); t = np.asarray(truth_xy[obj], float)[:2]
    return {"center": [float(v) for v in c], "extent": (None if e.extent is None else [float(v) for v in e.extent]), "n_points": int(e.n_points),
            "landing": landing(c[:2], truth_xy, obj), "err_norm": float(np.hypot(*(c[:2] - t)))}


def cam_record(hybrid, est, frame, frame_hi, prompt: str, obj: str, truth_xy: dict, seed: int, hypothetical: bool = False) -> dict:
    """One camera's agent-visible quantities under the hybrid grounding, with their truth landings (evaluation only)."""
    ch = hybrid.ground_camera(frame, frame_hi, prompt, frame.name)
    ans = hybrid.molmo.point(frame_hi.rgb if hybrid.scale > 1 else frame.rgb, prompt)   # the memoised answer: Molmo's own latency and text, not the camera's wall time
    xy = ch.info.point
    instances = [{"score": float(r["score"]), "px": int(np.asarray(r["mask"], bool).sum()), "contains_point": point_in_mask(np.asarray(r["mask"], bool), xy),
                  "landing": mask_landing(frame, np.asarray(r["mask"], bool), truth_xy, obj)} for r in ch.text]
    source = {"point_instance": "text_instance", "point": "point_mask", "text": "text_top", "text_fallback": "text_top"}[ch.info.used]
    point_mask = None
    if ch.point_results:
        top = max(ch.point_results, key=lambda r: float(r["score"]))
        point_mask = {"score": float(top["score"]), "px": int(np.asarray(top["mask"], bool).sum()), "landing": mask_landing(frame, np.asarray(top["mask"], bool), truth_xy, obj)}
    chosen = {"source": source, "instance_index": ch.info.instance_index, "flag": ch.info.flag, "px": (0 if ch.mask is None else int(np.asarray(ch.mask, bool).sum())),
              "landing": mask_landing(frame, ch.mask, truth_xy, obj)}
    top_mask = np.asarray(ch.text[0]["mask"], bool) if ch.text else None
    top_score = float(ch.text[0]["score"]) if ch.text else 0.0
    return {"name": frame.name, "hypothetical": bool(hypothetical), "instances": instances,
            "molmo": {"point": (None if xy is None else [int(xy[0]), int(xy[1])]), "point_src": (None if ch.info.point_hi is None else [int(ch.info.point_hi[0]), int(ch.info.point_hi[1])]),
                      "kind": _answer_kind(ans), "raw": ans.raw, "latency_s": float(ans.latency_s), "wall_s": float(ch.info.latency_s)},
            "point_mask": point_mask, "chosen": chosen,
            "chosen_estimate": est_summary(single_view_estimate(est, frame, obj, ch.mask, ch.score, ch.gap, seed), obj, truth_xy),
            "text_top_estimate": est_summary(single_view_estimate(est, frame, obj, top_mask, top_score, ch.gap, seed), obj, truth_xy)}


def candidates(home: dict) -> list:
    """The doubt's candidate positions: both home cameras' chosen and text-top single-view centres, deduplicated within AGREE_M (first kept)."""
    out = []
    for cam in HOME_CAMS:
        r = home.get(cam)
        if r is None:
            continue
        for key in ("chosen_estimate", "text_top_estimate"):
            e = r.get(key)
            if e is None:
                continue
            c = np.asarray(e["center"], float)
            if all(np.linalg.norm(c[:2] - np.asarray(o["center"], float)[:2]) >= AGREE_M for o in out):
                out.append({"center": [float(v) for v in c[:3]], "source": f"{cam}:{key}", "landing": e["landing"]})
    return out


def trigger_flags(home: dict, merged_xy: dict, obj: str, working) -> dict:
    """Agent-visible doubt signals of the home estimate. W: a hybrid flag or a point in a non-top text instance in either camera.
    X{d}: the two cameras' chosen single-view centres more than d apart in the plane (False when a camera has no estimate). D: another working
    object's merged estimate within AGREE_M of this one's. primary = W or X3 or D."""
    W = any(r["chosen"]["flag"] is not None or (r["chosen"]["instance_index"] or 0) > 0 for r in home.values())
    cs = [np.asarray(r["chosen_estimate"]["center"], float)[:2] for r in home.values() if r.get("chosen_estimate")]
    dist = float(np.linalg.norm(cs[0] - cs[1])) if len(cs) == 2 else None
    out = {"W": bool(W)}
    for d in X_THRESHOLDS:
        out[f"X{int(round(d * 100))}"] = bool(dist is not None and dist > d)
    me = merged_xy.get(obj)
    D = me is not None and any(merged_xy.get(o) is not None and np.linalg.norm(np.asarray(me, float)[:2] - np.asarray(merged_xy[o], float)[:2]) < AGREE_M for o in working if o != obj)
    out.update({"D": bool(D), "view_distance": dist, "primary": bool(W or out["X3"] or D)})
    return out


def adoption(cands: list, views: list, order=ORDER, tol: float = AGREE_M) -> dict:
    """The subtask's stopping rule on records: views in `order` (unavailable or missing ones are not taken); the first available view whose
    chosen single-view centre is within tol of a candidate is adopted, the adopted centre being the mean of the pair; a view agreeing with
    nothing joins the candidates; a view without an estimate costs a view and agrees with nothing."""
    pool = [dict(c) for c in cands]; used = 0
    by_name = {v["name"]: v for v in views}
    for name in order:
        v = by_name.get(name)
        if v is None or not v.get("available"):
            continue
        used += 1
        e = (v.get("cam") or {}).get("chosen_estimate")
        if e is None:
            continue
        c = np.asarray(e["center"], float)[:2]
        for cand in pool:
            cc = np.asarray(cand["center"], float)[:2]
            if np.linalg.norm(c - cc) <= tol:
                mid = (c + cc) / 2.0
                return {"resolved": True, "adopted_view": name, "adopted_with": cand["source"], "n_views_used": used, "center": [float(mid[0]), float(mid[1])]}
        pool.append({"center": [float(c[0]), float(c[1])], "source": f"view:{name}"})
    return {"resolved": False, "adopted_view": None, "adopted_with": None, "n_views_used": used, "center": None}


def control_sampled(layout_id: str, k: int, obj: str, frac: float) -> bool:
    """Deterministic 'observe this untriggered object as a control' draw, independent of the order of states."""
    return bool(np.random.default_rng(stable_seed(layout_id, k, obj, "control")).random() < frac)


def observe_object(hybrid, est, obj: str, prompt: str, truth_xy: dict, home: dict, c, u, h_ests: dict, observe_fn, seed_parts: tuple, keep: list) -> dict:
    """The nine views of one doubt: poses, reachability, the camera record of each (real wrist frames when available, virtual otherwise), the adoption.
    The frames go into `keep` so that they outlive this call: Memo keys its caches by id(rgb), and a freed array's id can be reused by the next view."""
    cands = candidates(home)
    plan = candidate_views(cands, u) + [{"name": s.name, **dict(zip(("cam_pos", "cam_quat"), camera_pose(c, u, s))), "c1": None, "c2": None, "same_as": None} for s in FAMILY]
    views = []
    for p in plan:
        reach, f1, f2 = observe_fn(p["cam_pos"], p["cam_quat"], h_ests)
        keep.extend((f1, f2))
        avail = bool(reach.get("available"))
        rec = cam_record(hybrid, est, f1, f2, prompt, obj, truth_xy, stable_seed(*seed_parts, p["name"]), hypothetical=not avail)
        views.append({"name": p["name"], "cam_pos": [float(v) for v in p["cam_pos"]], "cam_quat": [float(v) for v in p["cam_quat"]],
                      "c1": (None if p["c1"] is None else [float(v) for v in p["c1"]]), "c2": (None if p["c2"] is None else [float(v) for v in p["c2"]]),
                      "same_as": p["same_as"], "reach": reach, "available": avail, "hypothetical": not avail, "cam": rec})
    ad = adoption(cands, views)
    ad["landing"] = None if ad["center"] is None else landing(ad["center"], truth_xy, obj)
    ad["err_norm"] = None if ad["center"] is None else float(np.hypot(*(np.asarray(ad["center"]) - np.asarray(truth_xy[obj], float)[:2])))
    return {"candidates": cands, "views": views, "adoption": ad}


def measure_state_observe(est, memo, hybrid, grounders: dict, frames: dict, frames_hi: dict, working, prompts: dict, truth_xy: dict, table_top: float,
                          meta: dict, observe_fn, control_frac: float = 0.2) -> list:
    """One row per working object: the home cameras' records, the merged H / T / P2x estimates, the trigger flags, and for the triggered objects
    (plus a seeded control sample of the others) the observation."""
    rows, merged_xy, h_ests, keep = [], {}, {}, []
    for obj in working:
        prompt = prompts[obj]
        home = {cam: cam_record(hybrid, est, frames[cam], frames_hi[cam], prompt, obj, truth_xy, stable_seed(meta["layout_id"], meta["k"], obj, cam)) for cam in frames}
        conds = {}
        for name, g in grounders.items():
            masks = g.masks(frames, prompt, frames_hi if getattr(g, "scale", 1) > 1 else None)
            est.rng = np.random.default_rng(stable_seed(meta["layout_id"], meta["k"], obj, name))
            e = est.estimate_from_masks(frames, obj, masks, "multiview")
            conds[name] = condition_summary(e, obj, truth_xy, table_top)
            if name == "H":
                h_ests[obj] = e
        merged_xy[obj] = conds["H"]["center"] if conds["H"]["center"] is not None else conds["T"]["center"]
        rows.append({**meta, "obj": obj, "prompt": prompt, "truth_xy": {n: [float(t[0]), float(t[1])] for n, t in truth_xy.items()}, "home": home, "conditions": conds})
    for row in rows:
        obj = row["obj"]
        row["trigger"] = trigger_flags(row["home"], merged_xy, obj, list(working))
        reason = "triggered" if row["trigger"]["primary"] else ("control" if control_sampled(meta["layout_id"], meta["k"], obj, control_frac) else None)
        if reason is None:
            row["observe"] = None
            continue
        c = merged_xy.get(obj)
        if c is None:
            row["observe"] = {"reason": "no_centre", "candidates": candidates(row["home"]), "views": [],
                              "adoption": {"resolved": False, "adopted_view": None, "adopted_with": None, "n_views_used": 0, "center": None, "landing": None, "err_norm": None}}
            continue
        c = np.asarray(c, float); u_obj = horizontal_dir(frames["agentview"].t, c)
        row["observe"] = {"reason": reason, **observe_object(hybrid, est, obj, row["prompt"], truth_xy, row["home"], c, u_obj, h_ests, observe_fn,
                                                             (meta["layout_id"], meta["k"], obj), keep)}
    return rows
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `pilot/run.sh pytest tests/test_observe_measure.py tests/test_grounding_measure.py -q`
Expected: all pass. The fake geometry: at 0.10 m depth with fovy 45 over 48 rows a pixel is about 1.7 mm, so the two text blocks (columns 10..20 and 40..50, 30 px apart) are about 5 cm apart: distinct bodies under the 3 cm rule and a cross-view distance above 4 cm when the cameras choose different blocks.

- [ ] **Step 5: Snapshot**

Run `snap.sh` with the message `observe: measurement core`.

---

### Task 5: Measurement driver and smoke runs

**Files:**
- Create: `pilot/scripts/measure_observe.py`
- Verification: a two-state smoke run per scene (needs SAM3 on 8114 and Molmo on 8122 up: `pilot/serve_sam3.sh status`, `pilot/serve_molmo.sh status`; GPU 1 for the simulator)

**Interfaces:**
- Consumes: Task 3 (`reachability`, `PosedWristCapture`, `VirtualCamera`), Task 4 (`measure_state_observe`), Task 2 (`HybridGrounder`), `grounding_measure.Memo`, `perception.estimate_to_state`, `collision.CheckContext`, `kinematics.Kin`, `collision.KinematicWorld`, `harness.Writer`, `harness.perturb_layout`, `layouts.load`, `layouts.load_specs`, `scenecfg.SCENES`.
- Produces: `outputs/pilot/<out>/observe.jsonl` (one row per working object per state, `measure_state_observe`'s rows plus `invalid` rows for states that fail `set_layout`) and `meta.json` (`scene, layouts_from, n_states, prompts, W, H, control_frac, conditions, order, x_thresholds, sam3, molmo, molmo_model, started, code` hashes of the pinned files).

- [ ] **Step 1: Write the driver**

```python
# pilot/scripts/measure_observe.py
"""Offline measurement of the observe subtask (design docs/superpowers/specs/2026-10-01-observe-subtask-design.md, Sections 2 to 5).
Usage: pilot/run.sh python scripts/measure_observe.py --scene scene2 --layouts-from ../outputs/pilot/transfer_scene2 --out ../outputs/pilot/observe_scene2
       pilot/run.sh python scripts/measure_observe.py --scene scene1 --layouts-from ../outputs/pilot/transfer_v2 --out ../outputs/pilot/observe_scene1
One process at a time (one Molmo client). Refuses a non-empty <out>/observe.jsonl."""
from __future__ import annotations
import argparse, hashlib, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot import bootstrap
bootstrap.setup(os.environ.get("PILOT_GPU", "1"))
from cap_pilot.scene import Scene  # noqa: E402
from cap_pilot.scenecfg import SCENES  # noqa: E402
from cap_pilot.layouts import load, load_specs  # noqa: E402
from cap_pilot.harness import Writer, perturb_layout  # noqa: E402
from cap_pilot.perception import PoseEstimator, Sam3Client, PerceptionUnavailable, TextGrounder, estimate_to_state  # noqa: E402
from cap_pilot.grounding import MolmoClient, MOLMO_URL, HybridGrounder, PointGrounder  # noqa: E402
from cap_pilot.grounding_measure import Memo  # noqa: E402
from cap_pilot.kinematics import Kin  # noqa: E402
from cap_pilot.collision import KinematicWorld, CheckContext  # noqa: E402
from cap_pilot.observe import reachability, PosedWristCapture, VirtualCamera, ORDER  # noqa: E402
from cap_pilot.observe_measure import measure_state_observe, X_THRESHOLDS  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PINNED = ("observe.py", "observe_measure.py", "grounding.py", "grounding_measure.py", "perception.py", "scene.py", "kinematics.py", "collision.py")


def _hash(path):
    return hashlib.sha1(open(path, "rb").read()).hexdigest()[:12]


def make_observe_fn(scene, kin, world, est, true_state, canonical, box_like):
    """The script's observe_fn (observe_measure's contract): reachability against the planning state built from the H estimates (as the harness
    would build it: xy from the estimate, z and tilt from the truth, box yaw from the estimate, a failed estimate keeps the true pose as a
    placeholder) and against the true state; the real wrist camera posed at the accepted configuration, else the virtual camera."""
    ctx_true = CheckContext(poses=true_state.poses); cache = {}

    def observe(cam_pos, cam_quat, h_ests):
        if "ctx" not in cache:
            st, _ = estimate_to_state(true_state, h_ests, canonical, fallback=None, box_like=box_like)
            cache["ctx"] = CheckContext(poses=st.poses)
        reach = reachability(kin, world, cam_pos, cam_quat, cache["ctx"], ctx_true)
        if reach["available"]:
            with PosedWristCapture(scene) as pw:
                f1 = pw.capture(reach["q"], 1, est.W, est.H); f2 = pw.capture(reach["q"], 2, est.W, est.H)
        else:
            with VirtualCamera(scene) as vc:
                f1 = vc.capture(cam_pos, cam_quat, 1, est.W, est.H); f2 = vc.capture(cam_pos, cam_quat, 2, est.W, est.H)
        return reach, f1, f2
    return observe


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", default="scene2", choices=sorted(SCENES)); ap.add_argument("--layouts-from", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--perturbations", type=int, default=3); ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--control-frac", type=float, default=0.2, help="share of the untriggered working objects observed as controls (seeded per object)")
    ap.add_argument("--sam3-url", default="http://127.0.0.1:8114"); ap.add_argument("--molmo-url", default=MOLMO_URL)
    a = ap.parse_args()
    path = os.path.join(a.out, "observe.jsonl")
    if os.path.exists(path) and os.path.getsize(path) > 0:        # Writer appends: a rerun into a used directory would duplicate every row
        raise SystemExit(f"{path} exists and is not empty; choose a fresh --out")
    os.makedirs(a.out, exist_ok=True)
    sam3, molmo = Sam3Client(a.sam3_url), MolmoClient(a.molmo_url)
    if not sam3.alive():
        raise PerceptionUnavailable(f"SAM3 not reachable at {a.sam3_url}; pilot/serve_sam3.sh start")
    if not molmo.alive():
        raise PerceptionUnavailable(f"Molmo not reachable at {a.molmo_url}; pilot/serve_molmo.sh start")
    cfg = SCENES[a.scene]; load_specs(cfg)
    scene = Scene(config=cfg); kin = Kin(scene.base_pos); world = KinematicWorld(scene, kin)
    canonical = {n: o.canonical_quat for n, o in scene.objects.items()}
    memo = Memo(sam3, molmo); est = PoseEstimator(scene, memo)
    hybrid = HybridGrounder(memo, memo, scale=2)
    grounders = {"H": hybrid, "T": TextGrounder(memo), "P2x": PointGrounder(memo, memo, rule="max_score", fallback="text", scale=2)}
    lays = load(os.path.join(a.layouts_from, "layouts.json"))
    jobs = [(l, k) for l in lays for k in range(a.perturbations)][: (a.limit or None)]
    json.dump({"scene": a.scene, "layouts_from": os.path.abspath(a.layouts_from), "n_states": len(jobs), "prompts": cfg.prompts, "W": est.W, "H": est.H,
               "control_frac": a.control_frac, "conditions": list(grounders), "order": list(ORDER), "x_thresholds": list(X_THRESHOLDS), "sam3": a.sam3_url,
               "molmo": a.molmo_url, "molmo_model": molmo.model, "started": time.strftime("%Y-%m-%d %H:%M:%S"),
               "code": {f: _hash(os.path.join(HERE, "..", "cap_pilot", f)) for f in PINNED}}, open(os.path.join(a.out, "meta.json"), "w"), indent=1)
    w = Writer(path); t0 = time.time(); n_obs = 0
    for i, (l, k) in enumerate(jobs):
        poses, robot_q, _ = perturb_layout(l, k, scene.home_q, cfg)
        chk = scene.set_layout(poses, robot_q=robot_q)
        if not chk.ok:
            w.write({"layout_id": l.layout_id, "parent_id": l.parent_id, "k": k, "scene": a.scene, "invalid": True, "message": chk.message}); continue
        true_state = scene.world_state()
        truth = {n: p[0] for n, p in true_state.poses.items() if n in cfg.movable}
        memo.clear()
        frames = est.capture_views(seg=False); frames_hi = est.capture_views(seg=False, scale=2)
        working = list(cfg.ordered((l.target, *l.neighbors)))
        meta = {"layout_id": l.layout_id, "parent_id": l.parent_id, "k": k, "scene": a.scene, "target": l.target, "band": l.band, "clearance": float(l.clearance)}
        rows = measure_state_observe(est, memo, hybrid, grounders, frames, frames_hi, working, cfg.prompts, truth, scene.table_top, meta,
                                     make_observe_fn(scene, kin, world, est, true_state, canonical, cfg.box_like), control_frac=a.control_frac)
        for r in rows:
            w.write(r)
        obs = [r for r in rows if r["observe"] is not None]; n_obs += len(obs)
        summ = ", ".join(f"{r['obj'][:6]}:" + ("ok" if r["conditions"]["H"]["landing"] == r["obj"] else r["conditions"]["H"]["landing"][:5]) +
                         ("" if r["observe"] is None else f"/{r['observe']['reason'][:4]}:" + ("res" if r["observe"]["adoption"]["resolved"] else "unres")) for r in rows)
        print(f"[{time.time()-t0:7.1f}s {i+1}/{len(jobs)}] {l.layout_id} k={k} calls={memo.n_calls} observed={len(obs)} {summ}", flush=True)
    w.close(); scene.close(); print("done", a.out, "observed objects", n_obs)


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Smoke-run both scenes on two states**

Run (servers up, nothing else talking to Molmo):

```
pilot/run.sh python scripts/measure_observe.py --scene scene2 --layouts-from ../outputs/pilot/transfer_scene2 --out ../outputs/pilot/observe_smoke2 --limit 2 --control-frac 1.0
pilot/run.sh python scripts/measure_observe.py --scene scene1 --layouts-from ../outputs/pilot/transfer_v2 --out ../outputs/pilot/observe_smoke1 --limit 2 --control-frac 1.0
```

Expected: each prints two state lines and `done`; `observe.jsonl` holds 6 rows per scene, each with `home`, `conditions` (H, T, P2x), `trigger`, and `observe` (every object observed because `--control-frac 1.0`): 9 views each with `reach`, `available`, `cam` (`hypothetical` True exactly when `available` is False), `adoption`. Then check with a short Python read: the per-state wall time printed (expect 60 to 120 s per state with every object observed; the real runs observe fewer objects), the share of available views per tier, that at least one `A-S` view resolved something, and that `conditions.H.grounding.*.instance_index` is present. Record the per-state time and the available share in the task report; Task 7 scales the run estimate from them.

- [ ] **Step 3: Check that the home frames are unchanged after an observation**

Run a one-off check (scratch, not committed) that captures `agentview` before and after one `measure_state_observe` call on a smoke state and compares the arrays with `np.array_equal`; expected identical. This repeats Task 3's restoration test with the full driver in the loop.

- [ ] **Step 4: Snapshot**

Run `snap.sh` with the message `observe: driver and smoke`.

---

### Task 6: Statistics and the report driver

**Files:**
- Create: `pilot/cap_pilot/observe_stats.py`
- Create: `pilot/scripts/analyze_observe.py`
- Test: `pilot/tests/test_observe_stats.py`

**Interfaces:**
- Consumes: Task 1 (`ORDER`, `TIER`, `AGREE_M`), Task 4 (`adoption`), `grounding.landing`, `perception_stats.cluster_bootstrap_mean`, `amodal_stats._rows`.
- Produces: `SEMANTIC`, `RULES`, `VARIANTS`, `EPS = 1e-9`; `load_rows(path) -> list`; `kind_of(prompt, obj, landing) -> str` (own | semantic | lookalike | nowhere | failed); `objects_frame(rows) -> DataFrame`; `views_frame(rows) -> DataFrame`; `trigger_table(df) -> dict`; `resolution_table(rows, order=ORDER, tol=AGREE_M) -> dict`; `reachability_table(vf) -> dict`; `value_of_availability(rows) -> dict`; `report(rows_by_scene) -> dict` (per scene plus `"verdicts"`); `verdicts(rep) -> dict` (D-1 to D-4, each `{"holds", "detail"}`, fail closed); `render_markdown(rep) -> str`.

- [ ] **Step 1: Write the failing tests**

```python
# pilot/tests/test_observe_stats.py
import numpy as np
import pytest

TRUTH = {"alphabet_soup_1": [0.0, 0.0], "tomato_sauce_1": [0.10, 0.0], "ketchup_1": [0.0, 0.12], "basket_1": [0.5, 0.5]}


def _est(center, obj):
    from cap_pilot.grounding import landing
    return None if center is None else {"center": list(center) + [0.45], "extent": [0.06, 0.06, 0.08], "n_points": 500, "landing": landing(center, TRUTH, obj), "err_norm": float(np.hypot(*(np.asarray(center) - np.asarray(TRUTH[obj]))))}


def _view(name, center, available=True, free_true=None, molmo_kind="point"):
    return {"name": name, "cam_pos": [0, 0, 1], "cam_quat": [1, 0, 0, 0], "c1": None, "c2": None, "same_as": None, "available": available, "hypothetical": not available,
            "reach": {"ik_ok": True, "available": available, "roll_deg": 0.0, "q": [0.0] * 7, "pos_err": 0.001, "ang_err": 0.1, "free_est": available, "pairs_est": [],
                      "free_true": (free_true if free_true is not None else (True if available else None)), "pairs_true": [], "n_ik": 1},
            "cam": {"name": "robot0_eye_in_hand", "hypothetical": not available, "instances": [], "molmo": {"point": [1, 1], "point_src": [2, 2], "kind": molmo_kind, "raw": "", "latency_s": 1.2},
                    "point_mask": None, "chosen": {"source": "text_instance", "instance_index": 0, "flag": None, "px": 100, "landing": "x"}, "chosen_estimate": _est(center, "alphabet_soup_1"), "text_top_estimate": None}}


def _row(parent, obj, prompt, h_center, W, X3, D, reason, cands, views, band="near", scene="scene2"):
    home_est = _est(h_center, obj)
    home = {cam: {"name": cam, "hypothetical": False, "instances": [], "molmo": {"point": [1, 1], "point_src": [2, 2], "kind": "point", "raw": "", "latency_s": 1.0}, "point_mask": None,
                  "chosen": {"source": "text_instance", "instance_index": (1 if W else 0), "flag": None, "px": 100, "landing": "x"}, "chosen_estimate": home_est, "text_top_estimate": home_est} for cam in ("agentview", "robot0_eye_in_hand")}
    from cap_pilot.observe_measure import adoption
    from cap_pilot.grounding import landing
    ob = None
    if reason:
        ad = adoption(cands, views); ad["landing"] = None if ad["center"] is None else landing(ad["center"], TRUTH, obj)
        ad["err_norm"] = None if ad["center"] is None else 0.0
        ob = {"reason": reason, "candidates": cands, "views": views, "adoption": ad}
    h = {"failed": h_center is None, "reason": "", "center": (None if h_center is None else list(h_center) + [0.45]), "landing": ("<none>" if h_center is None else landing(h_center, TRUTH, obj)),
         "err_norm": None, "grounding": {}}
    return {"scene": scene, "layout_id": f"{parent}A", "parent_id": parent, "k": 0, "target": obj, "band": band, "clearance": 0.02, "obj": obj, "prompt": prompt, "truth_xy": TRUTH,
            "home": home, "conditions": {"H": h, "T": dict(h), "P2x": dict(h)},
            "trigger": {"W": W, "X2": X3, "X3": X3, "X4": False, "D": D, "view_distance": (0.05 if X3 else 0.01), "primary": bool(W or X3 or D)}, "observe": ob}


def _rows():
    c_own, c_ts, c_k = [0.0, 0.0], [0.10, 0.0], [0.0, 0.12]
    cands_doubt = [{"center": c_ts + [0.45], "source": "agentview:chosen_estimate", "landing": "tomato_sauce_1"}, {"center": c_own + [0.45], "source": "agentview:text_top_estimate", "landing": "alphabet_soup_1"}]
    rows = []
    # 4 look-alike doubts: 3 resolved rightly on A-S, 1 resolved wrongly on S180 after an unavailable A-S (whose hypothetical view would have been right)
    for p in ("P1", "P2", "P3"):
        rows.append(_row(p, "alphabet_soup_1", "alphabet soup", c_ts, True, True, False, "triggered", cands_doubt, [_view("A-S", c_own)] + [_view(n, [0.5, 0.5]) for n in ("A-C", "S180")]))
    rows.append(_row("P4", "alphabet_soup_1", "alphabet soup", c_ts, True, False, False, "triggered", cands_doubt, [_view("A-S", c_own, available=False), _view("A-C", [0.5, 0.5]), _view("S180", c_ts, free_true=False)]))
    # 2 semantic doubts (tomato sauce on the ketchup): one resolved wrongly, one unresolved
    cands_sem = [{"center": c_k + [0.45], "source": "agentview:chosen_estimate", "landing": "ketchup_1"}]
    rows.append(_row("P5", "tomato_sauce_1", "tomato sauce", c_k, True, False, False, "triggered", cands_sem, [_view("A-S", c_k)]))
    rows.append(_row("P6", "tomato_sauce_1", "tomato sauce", c_k, True, False, False, "triggered", cands_sem, [_view("A-S", [0.5, 0.5]), _view("A-C", None, molmo_kind="none")]))
    # 1 false alarm (own body, triggered by D) resolved rightly; 2 controls: own kept, own disturbed... and 3 quiet right ones, 1 quiet wrong one (missed by the trigger)
    cands_own = [{"center": c_own + [0.45], "source": "agentview:chosen_estimate", "landing": "alphabet_soup_1"}]
    rows.append(_row("P7", "alphabet_soup_1", "alphabet soup", c_own, False, False, True, "triggered", cands_own, [_view("A-S", c_own)]))
    rows.append(_row("P8", "alphabet_soup_1", "alphabet soup", c_own, False, False, False, "control", cands_own, [_view("A-S", c_own)]))
    rows.append(_row("P9", "alphabet_soup_1", "alphabet soup", c_own, False, False, False, "control", cands_own, [_view("A-S", [0.5, 0.5]), _view("A-C", [0.5, 0.5])]))
    for p in ("P10", "P11", "P12"):
        rows.append(_row(p, "alphabet_soup_1", "alphabet soup", c_own, False, False, False, None, [], []))
    rows.append(_row("P13", "alphabet_soup_1", "alphabet soup", c_ts, False, False, False, None, [], []))
    return rows


def test_kind_of_and_frames():
    from cap_pilot.observe_stats import kind_of, objects_frame, views_frame
    assert kind_of("tomato sauce", "tomato_sauce_1", "ketchup_1") == "semantic" and kind_of("alphabet soup", "alphabet_soup_1", "tomato_sauce_1") == "lookalike"
    assert kind_of("x", "o", "o") == "own" and kind_of("x", "o", "<nowhere>") == "nowhere" and kind_of("x", "o", "<none>") == "failed" and kind_of("butter", "butter_1", "cream_cheese_1") == "semantic"
    rows = _rows(); df = objects_frame(rows); vf = views_frame(rows)
    assert len(df) == 13 and df["kind"].value_counts().to_dict() == {"own": 6, "lookalike": 5, "semantic": 2}
    assert int(df["observed"].sum()) == 9 and (df["reason"] == "control").sum() == 2 and df.loc[df["parent_id"] == "P13", "off_body"].item() and not df.loc[df["parent_id"] == "P13", "primary"].item()
    assert len(vf) == 19 and vf["available"].sum() == 18 and vf.loc[vf["parent_id"] == "P4", "available"].tolist() == [False, True, True]
    assert not bool(vf.loc[(vf["parent_id"] == "P6") & (vf["view"] == "A-C"), "has_estimate"].item())


def test_trigger_table_recall_rate_and_false_alarm():
    from cap_pilot.observe_stats import objects_frame, trigger_table
    t = trigger_table(objects_frame(_rows()))
    assert set(t) >= {"W", "X2", "X3", "X4", "D", "W_or_X3", "primary", "per_prompt"}
    assert abs(t["primary"]["rate"]["point"] - 7 / 13) < 1e-9 and abs(t["primary"]["recall"]["point"] - 6 / 7) < 1e-9 and abs(t["primary"]["false_alarm"]["point"] - 1 / 6) < 1e-9
    assert abs(t["W"]["recall"]["point"] - 6 / 7) < 1e-9 and t["D"]["recall"]["point"] == 0.0 and t["primary"]["rate"]["n"] == 13
    assert t["per_prompt"]["tomato sauce"]["n"] == 2 and t["per_prompt"]["tomato sauce"]["recall"] == 1.0


def test_resolution_table_primary_and_variants():
    from cap_pilot.observe_stats import resolution_table
    r = resolution_table(_rows())
    la = r["lookalike_or_nowhere"]
    assert la["n"] == 4 and la["resolved"]["point"] == 1.0 and abs(la["precision"]["point"] - 3 / 4) < 1e-9 and abs(la["first_view_share"] - 3 / 4) < 1e-9
    assert la["views_used"] == {"1": 3, "2": 1} and la["adopting_view"] == {"A-S": 3, "S180": 1} and la["arbitration"] == {"molmo": 1, "text": 3, "view": 0}
    al = r["all_doubts"]
    assert al["n"] == 7 and abs(al["resolved"]["point"] - 6 / 7) < 1e-9 and abs(al["precision"]["point"] - 4 / 6) < 1e-9
    assert r["doubts"]["semantic"]["n"] == 2 and r["doubts"]["semantic"]["precision"]["point"] == 0.0 and r["doubts"]["own"]["precision"]["point"] == 1.0
    assert r["control"]["n"] == 2 and abs(r["control_own_kept"]["point"] - 1.0) < 1e-9          # unresolved keeps the home estimate; resolved-own keeps it too
    fam = resolution_table(_rows(), order=("S180", "A-C", "A-S"))
    # with S180 first, P1-P3's S180 and A-C views both land on (0.5, 0.5): two views agreeing on nothing in particular adopt each other (the rule's known weakness)
    assert fam["lookalike_or_nowhere"]["adopting_view"] == {"S180": 1, "A-C": 3} and fam["lookalike_or_nowhere"]["resolved"]["point"] == 1.0
    assert abs(fam["lookalike_or_nowhere"]["precision"]["point"] - 1 / 4) < 1e-9
    assert resolution_table([])["all_doubts"] is None


def test_reachability_and_value_of_availability():
    from cap_pilot.observe_stats import views_frame, reachability_table, value_of_availability
    rows = _rows(); rt = reachability_table(views_frame(rows))
    assert rt["per_view"]["A-S"]["n"] == 9 and abs(rt["per_view"]["A-S"]["available"]["point"] - 8 / 9) < 1e-9
    assert abs(rt["S"]["available_and_free_true"]["point"] - 11 / 13) < 1e-9                   # S tier: 9 A-S (8 available) + 4 S180 (3 free in truth, 1 collides)
    assert abs(rt["S"]["collides_in_truth_given_available"]["point"] - 1 / 12) < 1e-9
    assert rt["C"]["available_and_free_true"]["n"] == 6 and rt["by_band"]["near"] < 1.0
    v = value_of_availability(rows)
    assert v["n_bad"] == 3 and v["hypothetical_resolves"] == 1 and v["hypothetical_resolves_rightly"] == 1     # P4: the unavailable A-S would have been right; P5/P6 stay bad
    assert set(v) >= {"n_bad", "hypothetical_resolves", "hypothetical_resolves_rightly", "unavailable_by_band", "unavailable_by_crowding"}


def test_report_and_verdicts_fail_closed():
    from cap_pilot.observe_stats import report, verdicts, render_markdown
    rep = report({"scene2": _rows()})
    assert set(rep) == {"scene2", "verdicts"} and rep["scene2"]["n_observed"] == 9 and rep["scene2"]["n_triggered"] == 7
    v = rep["verdicts"]
    assert set(v) == {"D-1", "D-2", "D-3", "D-4"} and all(set(x) == {"holds", "detail"} for x in v.values())
    assert v["D-1"]["holds"] is False                                                           # scene1 missing: fails closed even though scene2 passes
    assert v["D-1"]["detail"]["scene2"]["recall"] > 0.7 and v["D-1"]["detail"]["scene2"]["rate"] > 0.40            # rate 7/13 fails on its own too
    assert v["D-2"]["detail"]["scene2"]["resolved"] == 1.0 and v["D-2"]["detail"]["scene2"]["precision"] == 0.75 and v["D-2"]["holds"] is False
    assert v["D-3"]["detail"]["scene2"]["precision"] < 0.9 and v["D-4"]["detail"]["scene2"]["S_available_free"] < 0.9
    both = report({"scene2": _rows(), "scene1": _rows()})
    assert both["verdicts"]["D-2"]["holds"] is False and both["verdicts"]["D-2"]["detail"]["scene1"]["precision"] == 0.75
    md = render_markdown(rep)
    assert "D-1" in md and "A-S" in md and "value of availability" in md.lower()
    empty = verdicts({"scene2": {"trigger": {}, "resolution": {}, "reachability": None}})
    assert all(x["holds"] is False for x in empty.values())
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `pilot/run.sh pytest tests/test_observe_stats.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'cap_pilot.observe_stats'`

- [ ] **Step 3: Write the statistics module**

```python
# pilot/cap_pilot/observe_stats.py
"""Statistics of the observe-subtask measurement (design Section 4): trigger, resolution under the adoption rule and its variants,
reachability, the value of availability, the pre-declared verdicts D-1 to D-4 (fail closed), markdown."""
from __future__ import annotations
import json
import numpy as np, pandas as pd
from cap_pilot.perception_stats import cluster_bootstrap_mean
from cap_pilot.amodal_stats import _rows
from cap_pilot.observe import ORDER, TIER, AGREE_M
from cap_pilot.observe_measure import adoption
from cap_pilot.grounding import landing

SEMANTIC = {("tomato sauce", "ketchup_1"), ("butter", "cream_cheese_1")}
RULES = ("W", "X2", "X3", "X4", "D", "W_or_X3", "primary")
VARIANTS = {"primary": ORDER, "family_only": tuple(n for n in ORDER if not n.startswith("A-")), "S_only": tuple(n for n in ORDER if TIER[n] == "S")}
EPS = 1e-9


def load_rows(path: str) -> list:
    return [r for r in _rows(path) if not r.get("invalid")]


def kind_of(prompt: str, obj: str, land: str) -> str:
    """own | semantic | lookalike | nowhere | failed, from a landing (truth; evaluation only)."""
    if land == obj:
        return "own"
    if land == "<none>":
        return "failed"
    if land == "<nowhere>":
        return "nowhere"
    return "semantic" if (prompt, land) in SEMANTIC else "lookalike"


def _ci(values, groups, n_boot: int = 500, seed: int = 0) -> dict:
    v = np.asarray(values, float)
    if len(v) == 0:
        return {"point": None, "ci": [None, None], "n": 0}
    m, lo, hi = cluster_bootstrap_mean(v, np.asarray(groups), n_boot, seed)
    return {"point": float(m), "ci": [float(lo), float(hi)], "n": int(len(v))}


def objects_frame(rows: list) -> pd.DataFrame:
    out = []
    for r in rows:
        h = r["conditions"]["H"]; kind = kind_of(r["prompt"], r["obj"], h["landing"]); t = r["trigger"]; ob = r.get("observe")
        ad = None if ob is None else ob["adoption"]
        out.append({"scene": r["scene"], "layout_id": r["layout_id"], "parent_id": r["parent_id"], "k": r["k"], "obj": r["obj"], "prompt": r["prompt"], "band": r.get("band"),
                    "landing": h["landing"], "kind": kind, "off_body": kind != "own", **{k: bool(t[k]) for k in ("W", "X2", "X3", "X4", "D", "primary")},
                    "W_or_X3": bool(t["W"] or t["X3"]), "view_distance": t["view_distance"],
                    "observed": ob is not None and ob["reason"] in ("triggered", "control"), "reason": (None if ob is None else ob["reason"]),
                    "resolved": (None if ad is None else bool(ad["resolved"])), "adopted_view": (None if ad is None else ad["adopted_view"]),
                    "n_views_used": (None if ad is None else ad["n_views_used"]), "adopted_own": (None if ad is None or not ad["resolved"] else ad["landing"] == r["obj"])})
    return pd.DataFrame(out)


def views_frame(rows: list) -> pd.DataFrame:
    out = []
    for r in rows:
        ob = r.get("observe")
        if not ob:
            continue
        for v in ob["views"]:
            rc, ce = v["reach"], v["cam"]["chosen_estimate"]
            out.append({"scene": r["scene"], "parent_id": r["parent_id"], "layout_id": r["layout_id"], "k": r["k"], "obj": r["obj"], "prompt": r["prompt"], "band": r.get("band"),
                        "reason": ob["reason"], "view": v["name"], "tier": TIER[v["name"]], "ik_ok": bool(rc["ik_ok"]), "free_est": rc["free_est"], "free_true": rc["free_true"],
                        "available": bool(v["available"]), "hypothetical": bool(v["hypothetical"]), "has_estimate": ce is not None,
                        "own": (None if ce is None else ce["landing"] == r["obj"]), "molmo_none": v["cam"]["molmo"]["kind"] == "none", "latency_s": v["cam"]["molmo"]["latency_s"]})
    return pd.DataFrame(out)


def trigger_table(df: pd.DataFrame) -> dict:
    out = {}
    off = df["off_body"].astype(bool)
    for rule in RULES:
        fired = df[rule].astype(bool)
        out[rule] = {"rate": _ci(fired, df["parent_id"]), "recall": _ci(fired[off], df.loc[off, "parent_id"]), "false_alarm": _ci(fired[~off], df.loc[~off, "parent_id"])}
    out["per_prompt"] = {p: {"n": int(len(g)), "off_body": float(g["off_body"].mean()), "primary_rate": float(g["primary"].mean()),
                             "recall": (float(g.loc[g["off_body"], "primary"].mean()) if g["off_body"].any() else None)} for p, g in df.groupby("prompt")}
    return out


def _block(g: pd.DataFrame) -> dict:
    """One subset's resolution: resolved fraction, precision, first-view share, views used, adopting views, and who the observation sided with
    (arbitration: a home estimate of Molmo's choice, of the text's top instance, or an earlier observed view)."""
    res = g[g["resolved"]]
    w = res["with"].astype(str)
    return {"n": int(len(g)), "resolved": _ci(g["resolved"].astype(float), g["parent_id"]), "precision": _ci(res["own"].astype(float), res["parent_id"]),
            "first_view_share": (float(res["first"].mean()) if len(res) else None),
            "views_used": {str(k): int(v) for k, v in g["n_views"].value_counts().sort_index().items()},
            "adopting_view": {str(k): int(v) for k, v in res["view"].value_counts().items()},
            "arbitration": {"molmo": int(w.str.endswith("chosen_estimate").sum()), "text": int(w.str.endswith("text_top_estimate").sum()), "view": int(w.str.startswith("view:").sum())}}


def resolution_table(rows: list, order=ORDER, tol: float = AGREE_M) -> dict:
    """The adoption rule re-run on the stored records (any order, any tolerance), judged by truth: resolved fraction, precision, views used."""
    recs = []
    for r in rows:
        ob = r.get("observe")
        if not ob or ob["reason"] not in ("triggered", "control"):
            continue
        truth = {n: tuple(v) for n, v in r["truth_xy"].items()}
        ad = adoption(ob["candidates"], ob["views"], order=order, tol=tol)
        own = None if ad["center"] is None else (landing(ad["center"], truth, r["obj"]) == r["obj"])
        recs.append({"parent_id": r["parent_id"], "prompt": r["prompt"], "reason": ob["reason"], "kind": kind_of(r["prompt"], r["obj"], r["conditions"]["H"]["landing"]),
                     "resolved": bool(ad["resolved"]), "own": own, "n_views": int(ad["n_views_used"]), "view": ad["adopted_view"], "with": (ad["adopted_with"] or ""),
                     "first": bool(ad["resolved"] and ad["n_views_used"] == 1)})
    d = pd.DataFrame(recs)
    if d.empty:
        return {"all_doubts": None, "doubts": {}, "lookalike_or_nowhere": None, "control": None, "control_own_kept": None, "control_wrong_confirmed": None, "per_prompt": {}}
    doubts, ctrl = d[d["reason"] == "triggered"], d[d["reason"] == "control"]
    out = {"all_doubts": _block(doubts), "doubts": {k: _block(g) for k, g in doubts.groupby("kind")}, "lookalike_or_nowhere": _block(doubts[doubts["kind"].isin(["lookalike", "nowhere"])]),
           "control": (_block(ctrl) if len(ctrl) else None), "control_own_kept": None, "control_wrong_confirmed": None, "per_prompt": {p: _block(g) for p, g in doubts.groupby("prompt")}}
    if len(ctrl):
        own_ctrl = ctrl[ctrl["kind"] == "own"]
        kept = (~own_ctrl["resolved"]) | own_ctrl["own"].fillna(False).astype(bool)      # unresolved keeps the home estimate; resolved on the own body keeps it too
        out["control_own_kept"] = _ci(kept.astype(float), own_ctrl["parent_id"])
        wrong_ctrl = ctrl[(ctrl["kind"] != "own") & ctrl["resolved"]]
        out["control_wrong_confirmed"] = _ci((~wrong_ctrl["own"].astype(bool)).astype(float), wrong_ctrl["parent_id"])
    return out


def reachability_table(vf: pd.DataFrame) -> dict:
    out = {"per_view": {}, "by_band": {}}
    for view, g in vf.groupby("view"):
        av = g[g["available"]]
        out["per_view"][view] = {"n": int(len(g)), "ik_ok": float(g["ik_ok"].mean()), "available": _ci(g["available"].astype(float), g["parent_id"]),
                                 "collides_in_truth_given_available": _ci((av["free_true"] == False).astype(float), av["parent_id"]),   # noqa: E712
                                 "own_when_available": (float(av["own"].dropna().astype(bool).mean()) if av["own"].notna().any() else None)}
    for tier in ("S", "C"):
        g = vf[vf["tier"] == tier]; av = g[g["available"]]
        out[tier] = {"available_and_free_true": _ci((g["available"] & (g["free_true"] == True)).astype(float), g["parent_id"]),   # noqa: E712
                     "collides_in_truth_given_available": _ci((av["free_true"] == False).astype(float), av["parent_id"])}   # noqa: E712
    out["by_band"] = {str(b): float(g["available"].mean()) for b, g in vf.groupby("band")}
    return out


def value_of_availability(rows: list, tol: float = AGREE_M) -> dict:
    """Among the doubts the primary rule leaves unresolved or resolves wrongly: with every view treated as available, does the rule resolve
    through a view that was unavailable, and rightly. Plus where unavailability sits: by band and by crowding (other bodies within 10 cm, truth)."""
    n_bad = n_res = n_right = 0; by_band = {}; by_crowd = {}
    for r in rows:
        ob = r.get("observe")
        if not ob or ob["reason"] not in ("triggered", "control") or not ob["views"]:
            continue
        truth = {n: tuple(v) for n, v in r["truth_xy"].items()}
        n_un = sum(1 for v in ob["views"] if not v["available"])
        crowd = sum(1 for n, t in truth.items() if n != r["obj"] and n != "basket_1" and np.linalg.norm(np.asarray(t[:2]) - np.asarray(truth[r["obj"]][:2])) < 0.10)
        by_band.setdefault(str(r.get("band")), []).append(n_un / len(ob["views"])); by_crowd.setdefault(str(crowd), []).append(n_un / len(ob["views"]))
        if ob["reason"] != "triggered":
            continue
        ad = adoption(ob["candidates"], ob["views"], tol=tol)
        if ad["resolved"] and landing(ad["center"], truth, r["obj"]) == r["obj"]:
            continue
        n_bad += 1
        ad2 = adoption(ob["candidates"], [dict(v, available=True) for v in ob["views"]], tol=tol)
        if ad2["resolved"] and any(v["name"] == ad2["adopted_view"] and not v["available"] for v in ob["views"]):
            n_res += 1; n_right += int(landing(ad2["center"], truth, r["obj"]) == r["obj"])
    return {"n_bad": n_bad, "hypothetical_resolves": n_res, "hypothetical_resolves_rightly": n_right,
            "unavailable_by_band": {b: float(np.mean(v)) for b, v in by_band.items()}, "unavailable_by_crowding": {c: float(np.mean(v)) for c, v in by_crowd.items()}}


def report(rows_by_scene: dict) -> dict:
    rep = {}
    for s, rows in rows_by_scene.items():
        df, vf = objects_frame(rows), views_frame(rows)
        rep[s] = {"n_objects": int(len(df)), "n_observed": int(df["observed"].sum()), "n_triggered": int((df["reason"] == "triggered").sum()), "n_control": int((df["reason"] == "control").sum()),
                  "home_kinds": {str(k): int(v) for k, v in df["kind"].value_counts().items()}, "trigger": trigger_table(df),
                  "resolution": {name: resolution_table(rows, order=order) for name, order in VARIANTS.items()},
                  "resolution_tol": {f"{int(round(t * 100))}cm": resolution_table(rows, tol=t) for t in (0.02, 0.04)},
                  "reachability": (reachability_table(vf) if not vf.empty else None), "value_of_availability": value_of_availability(rows),
                  "cost": {"views_per_observed_object": (float(vf.groupby(["layout_id", "k", "obj"]).size().mean()) if not vf.empty else None),
                           "molmo_latency_mean_s": (float(vf["latency_s"].mean()) if not vf.empty else None),
                           "molmo_none_rate_per_view": ({str(v): float(g["molmo_none"].mean()) for v, g in vf.groupby("view")} if not vf.empty else {})}}
    rep["verdicts"] = verdicts(rep)
    return rep


def _pt(d, *keys):
    for k in keys:
        if not isinstance(d, dict) or k not in d or d[k] is None:
            return None
        d = d[k]
    return d


def verdicts(rep: dict) -> dict:
    """D-1 to D-4 of the pre-declaration, each over both scenes; a missing scene or value fails the clause."""
    scenes = ("scene1", "scene2")
    out = {k: {"holds": False, "detail": {}} for k in ("D-1", "D-2", "D-3", "D-4")}
    ok = {k: [] for k in out}
    for s in scenes:
        r = rep.get(s)
        if not isinstance(r, dict):
            for k in ok:
                ok[k].append(False)
            continue
        rec, rate = _pt(r, "trigger", "primary", "recall", "point"), _pt(r, "trigger", "primary", "rate", "point")
        out["D-1"]["detail"][s] = {"recall": rec, "rate": rate}
        ok["D-1"].append(rec is not None and rate is not None and rec >= 0.70 - EPS and rate <= 0.40 + EPS)
        la = _pt(r, "resolution", "primary", "lookalike_or_nowhere")
        res, prec, first = _pt(la, "resolved", "point"), _pt(la, "precision", "point"), _pt(la, "first_view_share")
        out["D-2"]["detail"][s] = {"resolved": res, "precision": prec, "first_view_share": first}
        ok["D-2"].append(all(v is not None for v in (res, prec, first)) and res >= 0.50 - EPS and prec >= 0.80 - EPS and first >= 0.60 - EPS)
        pa, kept = _pt(r, "resolution", "primary", "all_doubts", "precision", "point"), _pt(r, "resolution", "primary", "control_own_kept", "point")
        out["D-3"]["detail"][s] = {"precision": pa, "control_own_kept": kept}
        ok["D-3"].append(pa is not None and kept is not None and pa >= 0.90 - EPS and kept >= 0.95 - EPS)
        sa, cc = _pt(r, "reachability", "S", "available_and_free_true", "point"), _pt(r, "reachability", "C", "collides_in_truth_given_available", "point")
        out["D-4"]["detail"][s] = {"S_available_free": sa, "C_collides_given_available": cc}
        ok["D-4"].append(sa is not None and cc is not None and sa >= 0.90 - EPS and cc <= 0.05 + EPS)
    for k in out:
        out[k]["holds"] = bool(len(ok[k]) == len(scenes) and all(ok[k]))
    return out


def _f(v, nd=3):
    return "-" if v is None else (f"{v:.{nd}f}" if isinstance(v, float) else str(v))


def _ci_s(d):
    return "-" if not d or d.get("point") is None else f"{d['point']:.3f} [{_f(d['ci'][0])}, {_f(d['ci'][1])}] (n {d['n']})"


def render_markdown(rep: dict) -> str:
    L = ["# Observe subtask, stage 1 (offline)", ""]
    for s in sorted(k for k in rep if k != "verdicts"):
        r = rep[s]
        L += [f"## {s}: {r['n_objects']} working objects, {r['n_triggered']} triggered, {r['n_control']} controls; home landings {json.dumps(r['home_kinds'])}", "",
              "| trigger rule | rate | recall (off-body) | false alarm (own body) |", "|---|---|---|---|"]
        for rule in RULES:
            t = r["trigger"][rule]
            L.append(f"| {rule} | {_ci_s(t['rate'])} | {_ci_s(t['recall'])} | {_ci_s(t['false_alarm'])} |")
        L += ["", "| resolution (primary order) | n | resolved | precision | first-view share | views used | adopting view | sided with |", "|---|---|---|---|---|---|---|---|"]
        res = r["resolution"]["primary"]
        for name, b in (("all doubts", res["all_doubts"]), ("look-alike or no body", res["lookalike_or_nowhere"]), *((f"doubts: {k}", v) for k, v in res["doubts"].items()), ("control", res["control"])):
            if b:
                L.append(f"| {name} | {b['n']} | {_ci_s(b['resolved'])} | {_ci_s(b['precision'])} | {_f(b['first_view_share'])} | {json.dumps(b['views_used'])} | {json.dumps(b['adopting_view'])} | {json.dumps(b['arbitration'])} |")
        L += [f"control: own-body home estimates kept {_ci_s(res['control_own_kept'])}; wrong ones confirmed {_ci_s(res['control_wrong_confirmed'])}", ""]
        for name in ("family_only", "S_only"):
            b = r["resolution"][name]["all_doubts"]
            if b:
                L.append(f"variant {name}: all doubts resolved {_ci_s(b['resolved'])}, precision {_ci_s(b['precision'])}")
        if r["reachability"]:
            L += ["", "| view | n | IK ok | available | collides in truth given available | own body when available |", "|---|---|---|---|---|---|"]
            for view in ORDER:
                p = r["reachability"]["per_view"].get(view)
                if p:
                    L.append(f"| {view} | {p['n']} | {_f(p['ik_ok'])} | {_ci_s(p['available'])} | {_ci_s(p['collides_in_truth_given_available'])} | {_f(p['own_when_available'])} |")
            L += [f"S tier available and free in truth {_ci_s(r['reachability']['S']['available_and_free_true'])}; C tier collides in truth given available {_ci_s(r['reachability']['C']['collides_in_truth_given_available'])}; availability by band {json.dumps(r['reachability']['by_band'])}"]
        v = r["value_of_availability"]
        L += ["", f"Value of availability: {v['n_bad']} doubts unresolved or resolved wrongly; a hypothetical view would have resolved {v['hypothetical_resolves']}, rightly {v['hypothetical_resolves_rightly']}; "
              f"unavailable share by band {json.dumps(v['unavailable_by_band'])}, by crowding {json.dumps(v['unavailable_by_crowding'])}",
              f"Cost: {json.dumps(r['cost'])}", ""]
    L += ["## Verdicts", ""]
    for k, v in rep["verdicts"].items():
        L.append(f"- {k}: holds {v['holds']}; {json.dumps(v['detail'])}")
    return "\n".join(L) + "\n"
```

- [ ] **Step 4: Write the report driver**

```python
# pilot/scripts/analyze_observe.py
"""Observe-subtask report (design Section 4).
Usage: pilot/run.sh python scripts/analyze_observe.py --scene1 ../outputs/pilot/observe_scene1 --scene2 ../outputs/pilot/observe_scene2 --out ../outputs/pilot/observe_report
A scene directory without observe.jsonl stops the script with its path."""
from __future__ import annotations
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot.observe_stats import load_rows, report, render_markdown  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene1", default=None); ap.add_argument("--scene2", default=None); ap.add_argument("--out", required=True)
    a = ap.parse_args()
    paths = {s: p for s, p in (("scene1", a.scene1), ("scene2", a.scene2)) if p}
    if not paths:
        raise SystemExit("no scene given: pass --scene1 and/or --scene2, each a directory holding observe.jsonl")
    rows = {}
    for s, p in paths.items():
        f = os.path.join(p, "observe.jsonl")
        if not os.path.isfile(f):
            raise SystemExit(f"missing {f}")
        rows[s] = load_rows(f)
    rep = report(rows)
    with open(a.out + ".json", "w") as f:
        json.dump(rep, f, indent=1, allow_nan=False, default=lambda o: (o.item() if hasattr(o, "item") else str(o)))
    md = render_markdown(rep)
    with open(a.out + ".md", "w") as f:
        f.write(md)
    print(md)


if __name__ == "__main__":
    main()
```

- [ ] **Step 5: Run the tests to verify they pass, then the report on the smoke outputs**

Run: `pilot/run.sh pytest tests/test_observe_stats.py -q` — expected 5 passed. Then `pilot/run.sh python scripts/analyze_observe.py --scene2 ../outputs/pilot/observe_smoke2 --out ../outputs/pilot/observe_smoke2/report` — expected a markdown report with every table (verdicts all False: scene 1 missing). If a synthetic-row count in the tests disagrees with the implementation by one, fix the test's arithmetic only after checking the row construction by hand; never loosen a verdict threshold.

- [ ] **Step 6: Snapshot**

Run `snap.sh` with the message `observe: statistics and report`.

---

### Task 7: Pre-declaration and the full runs

**Files:**
- Create: `docs/capability-observe-predeclaration.md`
- Outputs: `outputs/pilot/observe_scene2/`, `outputs/pilot/observe_scene1/` (`observe.jsonl`, `meta.json`), logs `outputs/pilot/observe_scene{2,1}.log`, `outputs/pilot/observe_chain.log`

**Interfaces:**
- Consumes: Task 5's driver and smoke numbers (per-state time, availability), Task 6's analysis.
- Produces: the frozen criteria the results document is judged by; the two measurement outputs.

The runs take about four to five hours in total and are launched by the controller session (not by an implementer subagent), one scene after the other, as a background chain; the pre-declaration is written and frozen before the chain starts.

- [ ] **Step 1: Write the pre-declaration**

`docs/capability-observe-predeclaration.md`, with the smoke's measured per-state time filled in where marked `<smoke>`:

```markdown
# Observe subtask (bias 2), stage 1: pre-declaration

Frozen 2026-10-01 before the first full measurement run, after a two-state smoke run per scene (`outputs/pilot/observe_smoke{1,2}`, which printed landings, availabilities and adoptions; its numbers were not used to choose any threshold below). Design: [2026-10-01-observe-subtask-design.md](superpowers/specs/2026-10-01-observe-subtask-design.md). Question: when the grounding of a named object is in doubt, which agent-visible condition should start an "observe from another viewpoint" subtask, which viewpoints resolve the doubt and how far their agreement can be trusted, and whether the wrist camera can reach them.

## States, frames, calls

Scene 1: the 336 states of `outputs/pilot/transfer_v2`; scene 2: the 144 states of `outputs/pilot/transfer_scene2` (`perturb_layout`, robot at home). Working objects: the target and its two neighbours, in scene order. Home frames: agentview and wrist at 800 x 512 (SAM3, depth) and 1600 x 1024 (Molmo). Grounding under study H: per camera, SAM3's text instances and Molmo's point on the 2x render; the mask is the highest-scored instance holding the point; no instance holds it: the top-scored point-prompt mask (flag `point_outside_text`); no point: the top text instance (flag `no_point`). T and P2x are computed on the home views as well. Observed objects: every working object whose primary trigger fires, plus a 20% seeded sample of the others (`control_sampled`). Views, in the primary order A-S, A-S2, A-C, A-C2, S180, S90, S-90, S0, C180, C0, Ctop (design Section 2; the mirrored A views were added after the smoke showed the robot-side view unreachable near the base; for a single-candidate doubt the four A views are the S180 / S0 / C180 / C0 poses and those family views are not rendered again); each view is rendered through the real wrist camera posed at the IK configuration when available, else through a world camera moved to the pose (hypothetical, no arm in the frame). Servers: SAM3 on 8114 (GPU 1), Molmo2-8B on 8122 (GPU 0, `pilot/serve_molmo.sh`'s flags). Scene 2 runs first, then scene 1, one process at a time. Smoke: <smoke> s per state with every object observed.

## Agent-visible definitions

- Single-view estimate: the box fitted to one camera's mask alone; its planar centre.
- Trigger. W: in either home camera, a hybrid flag, or the point in a text instance other than the top-scored one. X(d): the two home cameras' chosen single-view centres more than d apart in the table plane (False when a camera has no estimate); d = 3 cm primary, 2 and 4 cm reported. D: another working object's merged H estimate within 3 cm of this one's. Primary rule: W or X(3 cm) or D.
- Candidates: both home cameras' chosen and text-top single-view centres, deduplicated within 3 cm.
- Adoption: views taken in the primary order, unavailable ones skipped; the first available view whose chosen single-view centre is within 3 cm of a candidate is adopted (centre = the mean of the pair) and the subtask stops; a view agreeing with nothing joins the candidates; a view without an estimate costs a view; a view whose pose was already taken under another name (the candidate-aware views of a single-candidate doubt are the S180 / S0 / C180 / C0 poses, `same_as`) is never taken twice, so no view confirms itself; no agreement after the last available view: unresolved.
- Availability: an IK solution for the hand pose of the viewing camera (rolls 0, +-45, +-90, 180 deg about the viewing axis; position error < 6 mm, angle error < 4 deg, within joint limits) that is collision-free against the planning state (H's estimates for the working objects, the layout's poses for the others; a failed estimate keeps the true pose as a placeholder). Availability is decided before the truth check.

## Truth (evaluation only)

Landing: own body within 30 mm of the estimate's planar centre, else the nearest other body within 30 mm, else no body; failed estimates land nowhere (`<none>`). Semantic confusion: prompt "tomato sauce" on `ketchup_1`, prompt "butter" on `cream_cheese_1`; every other wrong body is a look-alike. Collision in truth: the available configuration checked against the true state. CIs: 95% parent-cluster bootstrap, 500 resamples.

## Criteria (each clause fails closed: a missing scene or value is False)

- **D-1 (trigger):** in each scene, the primary rule's recall on H's off-body home estimates (wrong body, no body or failed) is at least 0.70 and its trigger rate at most 0.40.
- **D-2 (resolution of look-alikes):** in each scene, among the triggered objects whose home estimate is on a look-alike wrong body or on no body, the primary adoption rule resolves at least 0.50, the adopted estimates are on their own body in at least 0.80 of the resolved ones, and the first view taken (the first available view in the primary order) alone accounts for at least 0.60 of the resolutions.
- **D-3 (trust in agreement):** in each scene, over all triggered objects the primary rule resolves (semantic ones included), the adopted estimate is on its own body in at least 0.90; and in the control sample, at least 0.95 of the own-body home estimates are kept on their own body (unresolved keeps the home estimate; resolved counts when the adopted estimate is on the own body).
- **D-4 (reachability):** in each scene, at least 0.90 of the S-tier (object, view) pairs (A-S and A-S2 included) are available and collision-free in truth; and among the C-tier pairs that are available, at most 0.05 collide in truth.

Expected before measuring (the two-state smoke showed the robot-side A-S view unavailable for objects near the base, which is why the mirrored A views exist and the first-view clause reads "first view taken"): D-2 is the sub-project's claim; D-3 is expected to fail in scene 1 (the tomato sauce's semantic disagreement with the ketchup fixture fires W in most of its rows and every view's Molmo answer is expected to agree on the ketchup); D-1 and D-4 are uncertain.

Reported without a criterion: each trigger rule alone and per prompt; the adoption variants (family only, S tier only, 2 and 4 cm); views used; per view availability, collision in truth, Molmo "none" rate and own-body rate when available; availability by clearance band; the value of availability (among doubts unresolved or resolved wrongly, how many a hypothetical view would have resolved, and rightly; where unavailability concentrates); Molmo requests and latency per observed object.

Report: `outputs/pilot/observe_report.{md,json}`; results: `docs/capability-observe-results.md`.
```

- [ ] **Step 2: Check the servers and the pinned code**

Run `pilot/serve_sam3.sh status` and `pilot/serve_molmo.sh status` (both up), `pgrep -af "[m]easure_grounding|[r]un_online|[m]easure_observe"` (nothing running), and compare the current hashes of the pinned files with the smoke runs' `meta.json` (`python3 -c` over `hashlib.sha1`). If any differs (code changed after the smoke), re-run the scene-2 smoke with `--limit 1` into a fresh directory first.

- [ ] **Step 3: Launch the chain (controller session)**

From the repo root, in the background (`nohup setsid`), logging to `outputs/pilot/observe_scene2.log`, `observe_scene1.log` and `observe_chain.log`:

```
pilot/run.sh python scripts/measure_observe.py --scene scene2 --layouts-from ../outputs/pilot/transfer_scene2 --out ../outputs/pilot/observe_scene2
pilot/run.sh python scripts/measure_observe.py --scene scene1 --layouts-from ../outputs/pilot/transfer_v2 --out ../outputs/pilot/observe_scene1
```

one after the other (the second starts only when the first has printed `done`), with `start`, `scene2 exit <code> <time>`, `scene1 exit <code> <time>`, `CHAIN_DONE` lines in the chain log. Wait with background `until` loops on the chain log, not with foreground sleeps.

- [ ] **Step 4: Verify the outputs**

After `CHAIN_DONE`: no `Traceback` in either log; `observe.jsonl` row counts equal 3 x (states minus invalid states) (expected 432 and 1008 with no invalid state); every row has `home`, `conditions`, `trigger`, and `observe` (None or a dict with `reason`); `meta.json`'s `code` hashes equal the current files' hashes; the share of observed objects and the mean available views per observed object printed with a short Python read. Then run the analysis:

```
pilot/run.sh python scripts/analyze_observe.py --scene1 ../outputs/pilot/observe_scene1 --scene2 ../outputs/pilot/observe_scene2 --out ../outputs/pilot/observe_report
```

- [ ] **Step 5: Snapshot**

Run `snap.sh` with the message `observe: pre-declaration and runs`.

---

### Task 8: Results document and records

**Files:**
- Create: `docs/capability-observe-results.md`
- Modify: `docs/capability-transfer-pilot.md` (line 3, the status sentence: append the observe subtask's stage 1 with a link)
- Modify (memory, outside the repo): `~/.claude/projects/-data-home-yanzezhang-Documents-RoboticAgent-Friday/memory/capability-pilot-harness.md` (a "Observe subtask (sub-project D)" section: code, commands, outputs, outcome), `bias2-identity-errors.md` (one bullet with the headline numbers), `MEMORY.md` (the harness line mentions D)
- Append: the SDD ledger's closing lines

**Interfaces:**
- Consumes: `outputs/pilot/observe_report.{md,json}`, the logs, `meta.json`, the pre-declaration.

- [ ] **Step 1: Write the results document**

`docs/capability-observe-results.md`, in the form of `docs/capability-grounding-results.md`: an opening paragraph (what was run, as pre-declared, links to the pre-declaration and the design, where the code, data and report are, which numbers come from `observe_report.json` and which from the logs or `meta.json`), then:

1. **What was run**: states, rows, invalid states, observed objects (triggered, control) per scene; views rendered (real, hypothetical) per scene; Molmo requests and mean latency; wall clock and per state per scene (from the logs); servers; code hashes; rulings and deviations that touch the measurement (the smoke before the pre-declaration; one process at a time; the control sample; anything that happened during the runs).
2. **Trigger**: the trigger table per scene (every rule: rate, recall, false alarm with CIs), per prompt; the kinds of the home landings under H and, beside them, T and P2x's own-body shares on the same states.
3. **Resolution**: the primary adoption rule per scene: all doubts, look-alike or no body, semantic, own-body (false alarms), control; views used and the first-view share; the adopting views; the variants (family only, S only; 2 and 4 cm); which doubts stay unresolved and which get resolved wrongly, by prompt.
4. **Reachability and the value of availability**: per view availability, IK failures, collisions in truth given available, own-body rate when available; by tier; by band; the value-of-availability table with its caveat (hypothetical frames without the arm).
5. **Verdicts**: D-1 to D-4 clause by clause with the numbers and the pre-declared thresholds; the expected outcomes stated in the pre-declaration against what happened.
6. **Reading**: numbered points, each tied to the tables (what the trigger catches and misses and why; what one view settles and what needs more; where agreement is a shared error; what the scene takes away and what a planner that knows availability would add; the cost of an observation in calls and seconds); claims scoped to the scenes, prompts and rules they come from.
7. **Limitations and deviations**: the fidelity gaps (posed arm, no motion, hypothetical views without the arm, roll of the rendered view), the planning state's placeholder for failed estimates, the adoption rule's weaknesses seen in the data (agreement between two wrong views, shared errors), one layout set per scene, the Molmo flags, anything the runs met.

Every number in the document is copied from `observe_report.json` or computed from its fields (mark derived ones), except the counts from the logs and `meta.json` named in Section 1. No number is typed from memory.

- [ ] **Step 2: Update the status line, the memory and the ledger**

In `docs/capability-transfer-pilot.md`, extend the status sentence that ends with the grounding comparison with "; and the observe subtask's offline stage 1, viewpoint changes against grounding doubts ([results](capability-observe-results.md), <the completion date>)". In the memory files, record: the code map (`observe.py`, `observe_measure.py`, `observe_stats.py`, `HybridGrounder`, scripts), the commands, the output directories, the per-state cost, the verdicts and the headline numbers (trigger recall and rate, look-alike resolution and precision, first-view share, semantic precision, S-tier availability, C-tier truth collisions, value of availability), and the open questions the results leave. Append to the SDD ledger the completion lines and any parked findings.

- [ ] **Step 3: Run the whole test suite once more**

Run: `pilot/run.sh pytest tests -q` (pure) and `PILOT_SLOW=1 pilot/run.sh pytest tests/test_observe.py -q` (simulator). Expected: all pass; record the counts in the ledger.

- [ ] **Step 4: Snapshot**

Run `snap.sh` with the message `observe: results and records`.
