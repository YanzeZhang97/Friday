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

