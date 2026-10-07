# Capability-Transfer Pilot Harness Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the research harness that executes the development gate and transfer screen of `docs/capability-transfer-pilot.md` on the LIBERO living-room scene, then run both and write the analysis.

**Architecture:** A thin wrapper around one LIBERO `OffScreenRenderEnv` supplies deterministic layouts, bit-exact snapshots, and geometry; a frozen pick-and-place primitive M is built from pyroki IK, a MuJoCo kinematic collision world, and a small joint-space planner; a branching harness records every primitive call and full plan as JSONL; sklearn tree models and rule baselines are evaluated offline from those logs.

**Tech Stack:** Python 3.12 in `ASPIRE/aspire/sim/.venv-libero` (MuJoCo 3.3.0, robosuite fork, LIBERO-PRO, pyroki/JAX CPU, numpy 1.26, scipy, scikit-learn 1.9, pandas 3.0, imageio-ffmpeg, pytest).

**Spec:** `docs/superpowers/specs/2026-09-24-capability-transfer-harness-design.md`

## Global Constraints

- Interpreter: `/data/home/yanzezhang/Documents/RoboticAgent/ASPIRE/aspire/sim/.venv-libero/bin/python`; `PYTHONPATH` must include `/data/home/yanzezhang/Documents/RoboticAgent/ASPIRE`.
- GPU: `CUDA_VISIBLE_DEVICES=1 MUJOCO_EGL_DEVICE_ID=1 MUJOCO_GL=egl` (robosuite asserts the EGL id is listed in `CUDA_VISIBLE_DEVICES`).
- Before importing robosuite, redirect the hard-coded `/tmp/robosuite.log` handler (file owned by another user).
- Nothing under `ASPIRE/` is modified. All new code lives in `Friday/pilot/`, outputs in `Friday/outputs/pilot/`.
- Frozen executor parameters (spec Section 1 and 5): `kp = 150`, `kd = 2*sqrt(kp)`, `output_max = 0.10` (raised from 0.05 during Task 7; see ledger), `HAND_TO_TCP = 0.097`, table top `0.4368`, home posture `[0, -0.161, 0, -2.445, 0, 2.227, 0.785]`.
- `Friday/` is not a git repository; commit steps are replaced by "record progress in the plan checkboxes".
- Every simulation-touching test is marked `@pytest.mark.slow` and skipped unless `PILOT_SLOW=1`.

## Review Focus

1. A layout whose neighbour footprint touches the target (gap 0.5 cm): the generator must accept it as `blocked`, and the settle check must not reject it because of contact-induced micro-motion below 3 mm. Test in Task 8 (`test_touching_layout_is_blocked_band`) and Task 3 (`test_settle_accepts_touching_objects`).
2. A grasp candidate whose IK solution is within limits but whose descent sweeps the hand into a neighbour: `plan_grasp` must reject that candidate and move to the next, not report failure after the first. Test in Task 7 (`test_plan_grasp_skips_blocked_candidate`).
3. A prepared branch whose preparation fails: the target call must be recorded as `missing`, the plan as failed, and the harness must still restore the snapshot for the next branch. Test in Task 10 (`test_branch_stops_after_failed_preparation`).
4. Restore after a branch must reproduce the same robot configuration and object poses bit-exactly, including the gripper ramp state, otherwise paired branches are not paired. Test in Task 3 (`test_snapshot_restore_bit_exact`).
5. The decision evaluator must never read a branch outcome to make a choice; only initial-state features and nominal states. Test in Task 12 (`test_decisions_use_only_ex_ante_columns`), which asserts the feature columns exclude outcome fields.

---

### Task 1: Package scaffold, bootstrap, runner script, test configuration

**Files:**
- Create: `pilot/run.sh`, `pilot/cap_pilot/__init__.py`, `pilot/cap_pilot/bootstrap.py`, `pilot/pytest.ini`, `pilot/tests/conftest.py`, `pilot/tests/test_bootstrap.py`

**Interfaces:**
- Produces: `bootstrap.setup(gpu: str | None = "1") -> None` (idempotent), `bootstrap.ASPIRE_ROOT: str`, `bootstrap.VENV_PYTHON: str`.

- [x] **Step 1: Write the failing test**

```python
# pilot/tests/test_bootstrap.py
import os, sys
def test_setup_sets_env_and_path(monkeypatch):
    monkeypatch.delenv("MUJOCO_GL", raising=False)
    from cap_pilot import bootstrap
    bootstrap.setup(gpu="1")
    assert os.environ["MUJOCO_GL"] == "egl"
    assert os.environ["CUDA_VISIBLE_DEVICES"] == "1" and os.environ["MUJOCO_EGL_DEVICE_ID"] == "1"
    assert bootstrap.ASPIRE_ROOT in sys.path
    import logging
    h = logging.FileHandler("/tmp/robosuite.log")
    assert h.baseFilename.endswith("robosuite_yz.log")
    h.close()
```

- [x] **Step 2: Run it to verify it fails**

Run: `cd pilot && ../../ASPIRE/aspire/sim/.venv-libero/bin/python -m pytest tests/test_bootstrap.py -q`
Expected: FAIL with `ModuleNotFoundError: cap_pilot`

- [x] **Step 3: Write the scaffold**

```python
# pilot/cap_pilot/bootstrap.py
"""Environment bootstrap. Import and call setup() before any robosuite/LIBERO import."""
from __future__ import annotations
import logging, os, sys
ASPIRE_ROOT = "/data/home/yanzezhang/Documents/RoboticAgent/ASPIRE"
VENV_PYTHON = f"{ASPIRE_ROOT}/aspire/sim/.venv-libero/bin/python"
_LOG_REDIRECT = os.path.expanduser("~/.cache/robosuite_yz.log")
_done = False

def _patch_filehandler() -> None:
    orig = logging.FileHandler.__init__
    if getattr(orig, "_cap_pilot_patched", False):
        return
    def patched(self, filename, *a, **k):
        if str(filename) == "/tmp/robosuite.log":
            os.makedirs(os.path.dirname(_LOG_REDIRECT), exist_ok=True)
            filename = _LOG_REDIRECT
        orig(self, filename, *a, **k)
    patched._cap_pilot_patched = True
    logging.FileHandler.__init__ = patched

def setup(gpu: str | None = "1") -> None:
    global _done
    os.environ.setdefault("MUJOCO_GL", "egl")
    os.environ["TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD"] = "1"
    if gpu is not None:
        os.environ["CUDA_VISIBLE_DEVICES"] = str(gpu)
        os.environ["MUJOCO_EGL_DEVICE_ID"] = str(gpu)
    if ASPIRE_ROOT not in sys.path:
        sys.path.insert(0, ASPIRE_ROOT)
    _patch_filehandler()
    _done = True
```

```ini
# pilot/pytest.ini
[pytest]
testpaths = tests
markers =
    slow: touches the simulator; run with PILOT_SLOW=1
```

```python
# pilot/tests/conftest.py
import os, sys, pytest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
def pytest_collection_modifyitems(config, items):
    if os.environ.get("PILOT_SLOW") == "1":
        return
    skip = pytest.mark.skip(reason="set PILOT_SLOW=1 to run simulator tests")
    for it in items:
        if "slow" in it.keywords:
            it.add_marker(skip)
```

```bash
# pilot/run.sh  -- usage: pilot/run.sh python scripts/run_dev_gate.py [args]
#!/usr/bin/env bash
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ASPIRE_ROOT="/data/home/yanzezhang/Documents/RoboticAgent/ASPIRE"
export PYTHONPATH="$HERE:$ASPIRE_ROOT${PYTHONPATH:+:$PYTHONPATH}"
export MUJOCO_GL=egl CUDA_VISIBLE_DEVICES="${PILOT_GPU:-1}" MUJOCO_EGL_DEVICE_ID="${PILOT_GPU:-1}"
export TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD=1 PILOT_SLOW="${PILOT_SLOW:-0}"
cd "$HERE"
if [[ "${1:-}" == "python" ]]; then shift; exec "$ASPIRE_ROOT/aspire/sim/.venv-libero/bin/python" "$@"; fi
exec "$ASPIRE_ROOT/aspire/sim/.venv-libero/bin/python" -m "$@"
```

- [x] **Step 4: Run the test, expect PASS**
- [x] **Step 5: Tick the boxes in this plan**

### Task 2: Pure 2D geometry (footprints, sweep rectangles, signed distance)

**Files:**
- Create: `pilot/cap_pilot/geometry2d.py`, `pilot/tests/test_geometry2d.py`

**Interfaces:**
- Produces: `rect(cx, cy, hx, hy, yaw) -> np.ndarray (4,2)`; `signed_distance(A, B) -> float` (negative when overlapping, equals minus the minimal translation depth); `polygon_distance(A, B) -> float` (non-negative); `sweep_rects(tcp_xy, yaw, geom: SweepGeom) -> tuple[np.ndarray, np.ndarray]` (finger rectangle, hand rectangle); `SweepGeom` dataclass with `finger_len, finger_w, hand_len, hand_w`.

- [x] **Step 1: Write the failing tests**

```python
# pilot/tests/test_geometry2d.py
import numpy as np, pytest
from cap_pilot.geometry2d import rect, signed_distance, sweep_rects, SweepGeom

def test_disjoint_rects_positive_distance():
    a = rect(0, 0, 1, 1, 0.0); b = rect(3, 0, 1, 1, 0.0)
    assert signed_distance(a, b) == pytest.approx(1.0, abs=1e-9)

def test_overlapping_rects_negative_depth():
    a = rect(0, 0, 1, 1, 0.0); b = rect(1.5, 0, 1, 1, 0.0)
    assert signed_distance(a, b) == pytest.approx(-0.5, abs=1e-9)

def test_rotated_rect_distance_corner():
    a = rect(0, 0, 1, 1, 0.0); b = rect(2 + np.sqrt(2), 0, 1, 1, np.pi / 4)  # corner points at a's edge
    assert signed_distance(a, b) == pytest.approx(1.0, abs=1e-6)

def test_symmetry():
    a = rect(0.1, 0.2, 0.03, 0.04, 0.3); b = rect(0.2, 0.15, 0.031, 0.031, -0.7)
    assert signed_distance(a, b) == pytest.approx(signed_distance(b, a), abs=1e-9)

def test_sweep_rects_orientation():
    g = SweepGeom(finger_len=0.128, finger_w=0.03, hand_len=0.21, hand_w=0.07)
    f, h = sweep_rects(np.array([0.0, 0.0]), 0.0, g)
    assert f[:, 0].max() == pytest.approx(0.064) and f[:, 1].max() == pytest.approx(0.015)
    f2, _ = sweep_rects(np.array([0.0, 0.0]), np.pi / 2, g)
    assert f2[:, 1].max() == pytest.approx(0.064)
```

- [x] **Step 2: Run, expect ImportError**
- [x] **Step 3: Implement**

```python
# pilot/cap_pilot/geometry2d.py
"""Convex 2D helpers for footprints and finger/hand sweep rectangles (closing axis = local x)."""
from __future__ import annotations
from dataclasses import dataclass
import numpy as np

@dataclass(frozen=True)
class SweepGeom:
    finger_len: float   # along the closing axis: opening + 2 * finger thickness
    finger_w: float     # across the closing axis
    hand_len: float     # hand body along the closing axis
    hand_w: float

def rect(cx: float, cy: float, hx: float, hy: float, yaw: float) -> np.ndarray:
    c, s = np.cos(yaw), np.sin(yaw)
    R = np.array([[c, -s], [s, c]])
    corners = np.array([[-hx, -hy], [hx, -hy], [hx, hy], [-hx, hy]], dtype=float)
    return corners @ R.T + np.array([cx, cy])

def _edges(P):
    return np.roll(P, -1, axis=0) - P

def _seg_point_dist(p, a, b):
    ab = b - a; t = np.clip(np.dot(p - a, ab) / max(np.dot(ab, ab), 1e-18), 0.0, 1.0)
    return np.linalg.norm(p - (a + t * ab))

def polygon_distance(A: np.ndarray, B: np.ndarray) -> float:
    """Minimum distance between the boundaries of two convex polygons (0 if they touch/overlap)."""
    best = np.inf
    for P, Q in ((A, B), (B, A)):
        for p in P:
            for i in range(len(Q)):
                best = min(best, _seg_point_dist(p, Q[i], Q[(i + 1) % len(Q)]))
    return float(best)

def _overlap_depth(A, B) -> float | None:
    """Separating-axis test. Returns None if separated, else the minimal translation depth (>0)."""
    depth = np.inf
    for P in (A, B):
        for e in _edges(P):
            n = np.array([-e[1], e[0]]); n /= np.linalg.norm(n)
            pa, pb = A @ n, B @ n
            gap = max(pa.min() - pb.max(), pb.min() - pa.max())
            if gap > 0:
                return None
            depth = min(depth, min(pa.max() - pb.min(), pb.max() - pa.min()))
    return float(depth)

def signed_distance(A: np.ndarray, B: np.ndarray) -> float:
    d = _overlap_depth(A, B)
    if d is None:
        return polygon_distance(A, B)
    return -d

def sweep_rects(tcp_xy: np.ndarray, yaw: float, g: SweepGeom) -> tuple[np.ndarray, np.ndarray]:
    finger = rect(tcp_xy[0], tcp_xy[1], g.finger_len / 2, g.finger_w / 2, yaw)
    hand = rect(tcp_xy[0], tcp_xy[1], g.hand_len / 2, g.hand_w / 2, yaw)
    return finger, hand
```

- [x] **Step 4: Run tests, expect PASS**

### Task 3: Scene wrapper with layouts, snapshots, geometry queries

**Files:**
- Create: `pilot/cap_pilot/scene.py`, `pilot/tests/test_scene.py`

**Interfaces:**
- Produces: `Scene(gpu="1", camera_size=128, kp=150.0, output_max=0.05, seed=0)` with attributes `model, data, env, table_top: float, base_pos: np.ndarray(3), home_q: np.ndarray(7), objects: dict[str, ObjectInfo]`, methods `set_layout(poses: dict[str, tuple[float, float, float]], robot_q: np.ndarray | None = None, settle_steps: int = 40) -> LayoutCheck`, `snapshot() -> Snapshot`, `restore(s: Snapshot) -> None`, `step(delta7: np.ndarray, grip_cmd: float) -> None`, `robot_q() -> np.ndarray(7)`, `finger_opening() -> float`, `object_pose(name) -> tuple[np.ndarray(3), np.ndarray(4)]` (world, wxyz), `world_state() -> WorldState`, `render(camera="agentview", size=384) -> np.ndarray`, `tilt_deg(name) -> float`, `contain_region() -> tuple[np.ndarray(3), np.ndarray(3,3), np.ndarray(3)]` (pos, mat, half-size), `basket_rim_z: float`.
- `ObjectInfo` fields: `name, joint_adr, body_id, geom_ids, canonical_quat (wxyz at yaw 0), rest_z, half_xy (2,), height`. `WorldState` dataclass: `poses: dict[str, tuple[np.ndarray, np.ndarray]]`, `robot_q: np.ndarray`. `LayoutCheck` dataclass: `ok: bool, max_drift: float, max_tilt: float, message: str`. `Snapshot`: opaque.

- [x] **Step 1: Write failing slow tests**

```python
# pilot/tests/test_scene.py
import numpy as np, pytest
pytestmark = pytest.mark.slow

@pytest.fixture(scope="module")
def scene():
    from cap_pilot import bootstrap; bootstrap.setup()
    from cap_pilot.scene import Scene
    s = Scene(); yield s; s.close()

NATIVE = {"cream_cheese_1": (-0.1655, 0.0438, 0.0), "alphabet_soup_1": (0.0489, -0.1235, 0.0), "tomato_sauce_1": (0.1202, -0.1886, 0.0)}

def test_scene_facts(scene):
    assert abs(scene.table_top - 0.4368) < 1e-3
    assert np.allclose(scene.base_pos, [-0.51, 0.0, 0.42], atol=1e-3)
    assert set(scene.objects) >= {"cream_cheese_1", "alphabet_soup_1", "tomato_sauce_1", "ketchup_1", "basket_1"}
    assert 0.55 < scene.basket_rim_z < 0.62

def test_set_layout_and_settle(scene):
    chk = scene.set_layout(NATIVE)
    assert chk.ok, chk.message
    p, _ = scene.object_pose("alphabet_soup_1")
    assert np.allclose(p[:2], [0.0489, -0.1235], atol=2e-3)

def test_settle_accepts_touching_objects(scene):
    poses = dict(NATIVE); poses["tomato_sauce_1"] = (0.0489 + 0.0625, -0.1235, 0.0)  # cans side by side, 0.1 cm gap
    chk = scene.set_layout(poses)
    assert chk.ok, chk.message

def test_snapshot_restore_bit_exact(scene):
    scene.set_layout(NATIVE); snap = scene.snapshot()
    for _ in range(30): scene.step(np.array([0.5, -0.5, 0.5, 0.5, -0.5, 0.5, 0.5]), 1.0)
    qa = scene.data.qpos.copy(); scene.restore(snap)
    for _ in range(30): scene.step(np.array([0.5, -0.5, 0.5, 0.5, -0.5, 0.5, 0.5]), 1.0)
    assert np.array_equal(qa, scene.data.qpos)
    scene.restore(snap)
    assert np.allclose(scene.robot_q(), scene.home_q, atol=0.02)
```

- [x] **Step 2: Run with `PILOT_SLOW=1`, expect ImportError**
- [x] **Step 3: Implement `scene.py`**

```python
# pilot/cap_pilot/scene.py
from __future__ import annotations
import os
from dataclasses import dataclass, field
import numpy as np
from scipy.spatial.transform import Rotation as Rot
from cap_pilot import bootstrap
bootstrap.setup(os.environ.get("PILOT_GPU", os.environ.get("CUDA_VISIBLE_DEVICES", "1")))
import mujoco
from libero import benchmark
from libero.envs import OffScreenRenderEnv
from libero.utils import get_libero_path

TASK_SUITE, TASK_ID = "libero_90", 47
HOME_Q = np.array([0.0, -0.161, 0.0, -2.445, 0.0, 2.227, 0.785])
MOVABLE = ["cream_cheese_1", "alphabet_soup_1", "tomato_sauce_1", "ketchup_1", "basket_1"]
TABLE_TOP = 0.4368

@dataclass
class ObjectInfo:
    name: str; joint_adr: int; body_id: int; geom_ids: list[int]
    canonical_quat: np.ndarray; rest_z: float; half_xy: np.ndarray; height: float

@dataclass
class WorldState:
    poses: dict[str, tuple[np.ndarray, np.ndarray]]
    robot_q: np.ndarray

@dataclass
class LayoutCheck:
    ok: bool; max_drift: float; max_tilt: float; message: str = ""

@dataclass
class Snapshot:
    phys: np.ndarray; goal: np.ndarray | None; grip: np.ndarray; timestep: int; cur_time: float

def quat_wxyz_to_rot(q):
    return Rot.from_quat([q[1], q[2], q[3], q[0]])

def rot_to_quat_wxyz(r):
    x, y, z, w = r.as_quat(); return np.array([w, x, y, z])

class Scene:
    def __init__(self, gpu: str | None = None, camera_size: int = 128, kp: float = 150.0, output_max: float = 0.05, seed: int = 0):
        suite = benchmark.get_benchmark_dict(help=False)[TASK_SUITE]()
        task = suite.get_task(TASK_ID)
        bddl = os.path.join(get_libero_path("bddl_files"), task.problem_folder, task.bddl_file)
        self.env = OffScreenRenderEnv(bddl_file_name=bddl, camera_heights=camera_size, camera_widths=camera_size,
                                      controller="JOINT_POSITION", horizon=10**8, control_freq=20,
                                      camera_depths=False, ignore_done=True)
        self.env.seed(seed); self.env.reset()
        self.env.set_init_state(suite.get_task_init_states(TASK_ID)[0])
        self.sim = self.env.sim; self.model = self.sim.model._model; self.data = self.sim.data._data
        self.robot = self.env.env.robots[0]
        self.robot.controller.kp = np.ones(7) * kp; self.robot.controller.kd = 2 * np.sqrt(self.robot.controller.kp)
        self.robot.controller.output_max = np.ones(7) * output_max; self.robot.controller.output_min = -np.ones(7) * output_max
        self.control_freq = 20.0
        m = self.model
        self.jadr = np.array([m.jnt_qposadr[mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_JOINT, f"robot0_joint{i}")] for i in range(1, 8)])
        self.jdof = np.array([m.jnt_dofadr[mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_JOINT, f"robot0_joint{i}")] for i in range(1, 8)])
        self.finger_adr = np.array([m.jnt_qposadr[mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_JOINT, n)] for n in ("gripper0_finger_joint1", "gripper0_finger_joint2")])
        self.finger_dof = np.array([m.jnt_dofadr[mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_JOINT, n)] for n in ("gripper0_finger_joint1", "gripper0_finger_joint2")])
        self.base_pos = self.data.xpos[mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_BODY, "robot0_base")].copy()
        self.hand_body = mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_BODY, "robot0_right_hand")
        self.table_top = TABLE_TOP; self.home_q = HOME_Q.copy()
        self._spec = mujoco.mjtState.mjSTATE_INTEGRATION; self._state_size = mujoco.mj_stateSize(m, self._spec)
        self.site_contain = mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_SITE, "basket_1_contain_region")
        self.grip_cmd = -1.0
        for _ in range(40): self.step(np.zeros(7), -1.0)      # settle native state
        self.objects = {n: self._object_info(n) for n in MOVABLE}
        bk = self.objects["basket_1"]; self.basket_rim_z = float(self.object_pose("basket_1")[0][2] + bk.height / 2 + (self.object_pose("basket_1")[0][2] - bk.rest_z) * 0)
        self.basket_rim_z = self._aabb("basket_1")[1][2]

    # ---- construction helpers
    def _aabb(self, name):
        m, d = self.model, self.data; los, his = [], []
        for g in self.objects[name].geom_ids if name in getattr(self, "objects", {}) else self._collision_geoms(name):
            c = d.geom_xpos[g]; R = d.geom_xmat[g].reshape(3, 3)
            if m.geom_type[g] == mujoco.mjtGeom.mjGEOM_MESH:
                ab = m.geom_aabb[g]; ctr, he = ab[:3], ab[3:]
            else:
                ctr, he = np.zeros(3), m.geom_size[g].copy()
                if m.geom_type[g] in (mujoco.mjtGeom.mjGEOM_SPHERE,): he = np.ones(3) * he[0]
            corners = np.array([[sx, sy, sz] for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]) * he + ctr
            w = (R @ corners.T).T + c; los.append(w.min(0)); his.append(w.max(0))
        return np.min(los, 0), np.max(his, 0)

    def _collision_geoms(self, body_prefix):
        m = self.model
        return [g for g in range(m.ngeom) if (mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_BODY, m.geom_bodyid[g]) or "").startswith(body_prefix)
                and (m.geom_contype[g] != 0 or m.geom_conaffinity[g] != 0)]

    def _object_info(self, name):
        m = self.model
        jid = mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_JOINT, f"{name}_joint0")
        bid = mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_BODY, f"{name}_main")
        gids = self._collision_geoms(name)
        pos, quat = self.data.xpos[bid].copy(), self.data.xquat[bid].copy()
        # canonical orientation: remove the yaw component so that yaw=0 layouts reproduce the native footprint orientation
        r = quat_wxyz_to_rot(quat); yaw = r.as_euler("zyx")[0]
        canonical = rot_to_quat_wxyz(Rot.from_euler("z", -yaw) * r)
        tmp = ObjectInfo(name, int(m.jnt_qposadr[jid]), bid, gids, canonical, float(pos[2]), np.zeros(2), 0.0)
        self.objects = getattr(self, "objects", {}); self.objects[name] = tmp
        lo, hi = self._aabb(name)
        # footprint at yaw 0 = rotate the current AABB extents back by -yaw (objects are box-like; use rotated-hull extents)
        ext = hi - lo
        c, s = abs(np.cos(yaw)), abs(np.sin(yaw))
        # solve ext = R(|yaw|) [2hx, 2hy]  for axis-aligned box hull; fall back to symmetric split for ~45 deg
        det = c * c - s * s
        if abs(det) > 0.2:
            hx = (c * ext[0] - s * ext[1]) / det / 2; hy = (c * ext[1] - s * ext[0]) / det / 2
        else:
            hx = hy = ext[:2].mean() / 2
        return ObjectInfo(name, tmp.joint_adr, bid, gids, canonical, float(pos[2]), np.array([abs(hx), abs(hy)]), float(ext[2]))

    # ---- queries
    def object_pose(self, name):
        return self.data.xpos[self.objects[name].body_id].copy(), self.data.xquat[self.objects[name].body_id].copy()

    def tilt_deg(self, name):
        q = self.object_pose(name)[1]; qc = self.objects[name].canonical_quat
        rel = quat_wxyz_to_rot(q) * quat_wxyz_to_rot(qc).inv()
        z = rel.apply([0, 0, 1.0]); return float(np.degrees(np.arccos(np.clip(z[2], -1, 1))))

    def robot_q(self): return self.data.qpos[self.jadr].copy()
    def finger_opening(self): return float(self.data.qpos[self.finger_adr[0]] - self.data.qpos[self.finger_adr[1]])
    def hand_pose(self): return self.data.xpos[self.hand_body].copy(), self.data.xquat[self.hand_body].copy()
    def world_state(self):
        return WorldState({n: self.object_pose(n) for n in MOVABLE}, self.robot_q())
    def contain_region(self):
        return self.data.site_xpos[self.site_contain].copy(), self.data.site_xmat[self.site_contain].reshape(3, 3).copy(), self.model.site_size[self.site_contain].copy()

    # ---- control
    def step(self, delta7: np.ndarray, grip_cmd: float):
        self.grip_cmd = float(grip_cmd)
        self.env.step(np.concatenate([np.clip(delta7, -1, 1), [self.grip_cmd]]))

    # ---- layouts
    def set_layout(self, poses: dict[str, tuple[float, float, float]], robot_q=None, settle_steps: int = 40) -> LayoutCheck:
        d = self.data
        for name, (x, y, yaw) in poses.items():
            info = self.objects[name]; a = info.joint_adr
            q = rot_to_quat_wxyz(Rot.from_euler("z", yaw) * quat_wxyz_to_rot(info.canonical_quat))
            d.qpos[a:a + 3] = [x, y, info.rest_z + 0.002]; d.qpos[a + 3:a + 7] = q
        d.qvel[:] = 0.0
        q7 = self.home_q if robot_q is None else np.asarray(robot_q)
        d.qpos[self.jadr] = q7; d.qpos[self.finger_adr] = [0.04, -0.04]
        d.qacc_warmstart[:] = 0.0; d.act[:] = 0.0 if self.model.na else d.act[:]
        mujoco.mj_forward(self.model, d)
        self.robot.controller.goal_qpos = None; self.robot.gripper.current_action = np.array([-1.0]); self.grip_cmd = -1.0
        self.env.env._update_observables(force=True)
        before = {n: self.object_pose(n)[0] for n in poses}
        for _ in range(settle_steps): self.step(np.zeros(7), -1.0)
        mid = {n: self.object_pose(n)[0] for n in poses}
        for _ in range(10): self.step(np.zeros(7), -1.0)
        drift = max(np.linalg.norm(self.object_pose(n)[0] - mid[n]) for n in poses)
        tilt = max(self.tilt_deg(n) for n in poses)
        fell = any(self.object_pose(n)[0][2] < self.table_top - 0.05 for n in poses)
        placed = max(np.linalg.norm(self.object_pose(n)[0][:2] - np.array(poses[n][:2])) for n in poses)
        ok = (drift < 0.003) and (tilt < 3.0) and not fell and placed < 0.01
        return LayoutCheck(ok, float(drift), float(tilt), f"drift={drift:.4f} tilt={tilt:.1f} fell={fell} placed={placed:.4f}")

    # ---- snapshots
    def snapshot(self) -> Snapshot:
        s = np.zeros(self._state_size); mujoco.mj_getState(self.model, self.data, s, self._spec)
        g = self.robot.controller.goal_qpos
        return Snapshot(s, None if g is None else np.array(g), np.array(self.robot.gripper.current_action), self.env.env.timestep, self.env.env.cur_time)

    def restore(self, s: Snapshot):
        mujoco.mj_setState(self.model, self.data, s.phys, self._spec); mujoco.mj_forward(self.model, self.data)
        self.robot.controller.goal_qpos = None if s.goal is None else s.goal.copy()
        self.robot.gripper.current_action = s.grip.copy(); self.grip_cmd = float(np.sign(s.grip[0]) or -1.0)
        self.env.env.timestep = s.timestep; self.env.env.cur_time = s.cur_time
        self.env.env._update_observables(force=True)

    def render(self, camera="agentview", size=384):
        return self.sim.render(camera_name=camera, width=size, height=size)[::-1]

    def close(self): self.env.close()
```

- [x] **Step 4: Run slow tests, expect PASS; fix `basket_rim_z` to use the AABB top (remove the dead first assignment)**

### Task 4: Kinematics (pyroki FK/IK, TCP, hand orientations)

**Files:**
- Create: `pilot/cap_pilot/kinematics.py`, `pilot/tests/test_kinematics.py`

**Interfaces:**
- Produces: `Kin(base_pos: np.ndarray)`, `Kin.HAND_TO_TCP = 0.097`, `fk_hand(q7) -> (pos, quat_wxyz)`, `fk_tcp(q7) -> pos`, `ik_hand(pos, quat, prev=None, init=None) -> IKResult(q, pos_err, ang_err_deg, ok)`, `ik_tcp(tcp_pos, quat, prev=None, init=None) -> IKResult`, `hand_quat_topdown(yaw) -> quat_wxyz`, `within_limits(q, margin=0.02) -> bool`, `lower, upper` arrays, `SEEDS: list[np.ndarray]` (three fixed seed configurations: home, elbow-out variant, wrist-flipped variant).
- `ok` means `pos_err < 0.005 and ang_err_deg < 3 and within_limits`.

- [x] **Step 1: Failing slow test**

```python
# pilot/tests/test_kinematics.py
import numpy as np, pytest
pytestmark = pytest.mark.slow

def test_fk_matches_mujoco_and_ik_roundtrip():
    from cap_pilot import bootstrap; bootstrap.setup()
    from cap_pilot.scene import Scene; from cap_pilot.kinematics import Kin
    s = Scene(); k = Kin(s.base_pos)
    p_mj, q_mj = s.hand_pose(); p_pk, q_pk = k.fk_hand(s.robot_q())
    assert np.linalg.norm(p_mj - p_pk) < 0.002
    assert abs(abs(np.dot(q_mj, q_pk)) - 1) < 1e-3
    tcp = np.array([0.0, -0.1, s.table_top + 0.04]); hq = k.hand_quat_topdown(0.3)
    r = k.ik_tcp(tcp, hq)
    assert r.ok and np.linalg.norm(k.fk_tcp(r.q) - tcp) < 0.005
    s.close()
```

- [x] **Step 2: Run, expect ImportError**
- [x] **Step 3: Implement**

```python
# pilot/cap_pilot/kinematics.py
from __future__ import annotations
from dataclasses import dataclass
import numpy as np
from scipy.spatial.transform import Rotation as Rot
from cap_pilot import bootstrap; bootstrap.setup(None)
import jax.numpy as jnp
from aspire.sim.cap.integrations.motion.pyroki_context import get_pyroki_context
from aspire.sim.cap.integrations.motion import pyroki_snippets as pks

@dataclass
class IKResult:
    q: np.ndarray; pos_err: float; ang_err_deg: float; ok: bool

def q_to_rot(q): return Rot.from_quat([q[1], q[2], q[3], q[0]])
def rot_to_q(r): x, y, z, w = r.as_quat(); return np.array([w, x, y, z])

class Kin:
    HAND_TO_TCP = 0.097
    SEEDS = [np.array([0.0, -0.161, 0.0, -2.445, 0.0, 2.227, 0.785]),
             np.array([0.0, 0.3, 0.0, -2.0, 0.0, 2.3, 0.785]),
             np.array([0.0, -0.161, 0.0, -2.445, 0.0, 2.227, -2.356])]
    def __init__(self, base_pos):
        ctx = get_pyroki_context("panda_description", target_link_name="panda_hand")
        self.robot = ctx.robot; self.base_pos = np.asarray(base_pos, float)
        self.link_hand = self.robot.links.names.index("panda_hand")
        self.lower = np.array(self.robot.joints.lower_limits)[:7]; self.upper = np.array(self.robot.joints.upper_limits)[:7]
    def _fk(self, q7):
        fk = np.array(self.robot.forward_kinematics(jnp.array(np.concatenate([q7, [0.02]]))))
        return fk[self.link_hand]
    def fk_hand(self, q7):
        w = self._fk(np.asarray(q7, float)); return w[4:] + self.base_pos, w[:4]
    def fk_tcp(self, q7):
        p, q = self.fk_hand(q7); return p + q_to_rot(q).apply([0, 0, self.HAND_TO_TCP])
    def within_limits(self, q, margin=0.02):
        return bool(np.all(q > self.lower + margin) and np.all(q < self.upper - margin))
    def ik_hand(self, pos, quat, prev=None, init=None) -> IKResult:
        target = np.asarray(pos, float) - self.base_pos; quat = np.asarray(quat, float)
        if prev is None and init is None:
            cfg = pks.solve_ik(robot=self.robot, target_link_name="panda_hand", target_wxyz=quat, target_position=target)
        else:
            pv = np.concatenate([prev if prev is not None else init, [0.02]])
            ini = None if init is None else np.concatenate([init, [0.02]])
            cfg = pks.solve_ik_vel_cost(robot=self.robot, target_link_name="panda_hand", target_wxyz=quat, target_position=target, prev_cfg=pv, initial_cfg=ini)
        q = np.array(cfg[:7], float); p, qq = self.fk_hand(q)
        pos_err = float(np.linalg.norm(p - np.asarray(pos, float)))
        ang = float(np.degrees((q_to_rot(qq).inv() * q_to_rot(quat)).magnitude()))
        return IKResult(q, pos_err, ang, pos_err < 0.005 and ang < 3.0 and self.within_limits(q))
    def ik_tcp(self, tcp_pos, quat, prev=None, init=None) -> IKResult:
        hand = np.asarray(tcp_pos, float) - q_to_rot(quat).apply([0, 0, self.HAND_TO_TCP])
        return self.ik_hand(hand, quat, prev=prev, init=init)
    @staticmethod
    def hand_quat_topdown(yaw: float) -> np.ndarray:
        return rot_to_q(Rot.from_euler("z", yaw) * Rot.from_euler("x", np.pi))
```

- [x] **Step 4: Run slow test, expect PASS**

### Task 5: Kinematic collision world

**Files:**
- Create: `pilot/cap_pilot/collision.py`, `pilot/tests/test_collision.py`

**Interfaces:**
- Produces: `KinematicWorld(scene: Scene, kin: Kin)`; `CheckContext(poses: dict[str,(pos,quat)], attached: str | None = None, attached_rel: tuple[pos,quat] | None = None, ignore_objects: tuple[str,...] = (), finger_opening: float = 0.08, eps: float = 0.005, eps_table_finger: float = 0.001)`; `check(q7, ctx) -> CollisionResult(free: bool, pairs: list[tuple[str, str, float]])`; `hand_pose_at(q7) -> (pos, quat)`; constants measured at construction: `FINGERTIP_BELOW_PAD: float`, `HAND_BOTTOM_ABOVE_TCP: float`, `HAND_HALF_LEN, HAND_HALF_W: float`.
- Attached object pose = hand pose composed with `attached_rel` (object in hand frame).

- [x] **Step 1: Failing slow tests**

```python
# pilot/tests/test_collision.py
import numpy as np, pytest
pytestmark = pytest.mark.slow

@pytest.fixture(scope="module")
def world():
    from cap_pilot import bootstrap; bootstrap.setup()
    from cap_pilot.scene import Scene; from cap_pilot.kinematics import Kin; from cap_pilot.collision import KinematicWorld, CheckContext
    s = Scene(); k = Kin(s.base_pos); w = KinematicWorld(s, k)
    yield s, k, w, CheckContext; s.close()

def test_home_is_free_and_table_penetration_detected(world):
    s, k, w, Ctx = world
    st = s.world_state(); ctx = Ctx(poses=st.poses)
    assert w.check(s.home_q, ctx).free
    r = k.ik_tcp(np.array([-0.05, 0.0, s.table_top - 0.02]), k.hand_quat_topdown(0.0))
    res = w.check(r.q, ctx)
    assert not res.free and any("table" in a or "table" in b for a, b, _ in res.pairs)

def test_neighbour_in_finger_sweep_detected_and_ignorable(world):
    s, k, w, Ctx = world
    s.set_layout({"cream_cheese_1": (-0.10, 0.0, 0.0), "alphabet_soup_1": (-0.10, 0.06, 0.0), "tomato_sauce_1": (0.10, -0.15, 0.0)})
    st = s.world_state()
    r = k.ik_tcp(np.array([-0.10, 0.0, s.table_top + 0.02]), k.hand_quat_topdown(np.pi / 2))  # fingers close along y -> sweep hits the can at y=0.06
    res = w.check(r.q, Ctx(poses=st.poses))
    assert not res.free and any("alphabet_soup" in a or "alphabet_soup" in b for a, b, _ in res.pairs)
    assert w.check(r.q, Ctx(poses=st.poses, ignore_objects=("alphabet_soup_1",))).free

def test_attached_object_collides_with_table(world):
    s, k, w, Ctx = world
    st = s.world_state(); rel = (np.array([0, 0, k.HAND_TO_TCP]), np.array([1.0, 0, 0, 0]))
    r = k.ik_tcp(np.array([-0.05, -0.05, s.table_top + 0.01]), k.hand_quat_topdown(0.0))
    res = w.check(r.q, Ctx(poses=st.poses, attached="alphabet_soup_1", attached_rel=rel))
    assert not res.free
```

- [x] **Step 2: Run, expect ImportError**
- [x] **Step 3: Implement**

```python
# pilot/cap_pilot/collision.py
from __future__ import annotations
import copy
from dataclasses import dataclass, field
import numpy as np
import mujoco
from scipy.spatial.transform import Rotation as Rot
from cap_pilot.scene import Scene, MOVABLE, quat_wxyz_to_rot, rot_to_quat_wxyz
from cap_pilot.kinematics import Kin

@dataclass
class CheckContext:
    poses: dict; attached: str | None = None; attached_rel: tuple | None = None
    ignore_objects: tuple = (); finger_opening: float = 0.08; eps: float = 0.005; eps_table_finger: float = 0.001

@dataclass
class CollisionResult:
    free: bool; pairs: list = field(default_factory=list)

class KinematicWorld:
    def __init__(self, scene: Scene, kin: Kin):
        self.scene, self.kin = scene, kin
        self.m = copy.copy(scene.model)          # private model copy: margins can differ from the live sim
        self.d = mujoco.MjData(self.m)
        m = self.m
        name = lambda kind, i: mujoco.mj_id2name(m, kind, i) or ""
        self.body_names = [name(mujoco.mjtObj.mjOBJ_BODY, b) for b in range(m.nbody)]
        self.geom_body = m.geom_bodyid
        self.category = []           # per geom: ("arm", link_idx) | ("hand",) | ("finger",) | ("object", name) | ("table",) | ("static",)
        for g in range(m.ngeom):
            bn = self.body_names[m.geom_bodyid[g]]
            if bn.startswith("robot0_link"): self.category.append(("arm", int(bn[len("robot0_link"):])))
            elif bn in ("robot0_right_hand", "gripper0_right_gripper", "gripper0_eef"): self.category.append(("hand",))
            elif bn.startswith("gripper0"): self.category.append(("finger",))
            elif any(bn.startswith(o) for o in MOVABLE): self.category.append(("object", next(o for o in MOVABLE if bn.startswith(o))))
            elif "table" in bn: self.category.append(("table",))
            else: self.category.append(("static",))
        robot_geoms = [g for g in range(m.ngeom) if self.category[g][0] in ("arm", "hand", "finger")]
        m.geom_margin[robot_geoms] = 0.02          # generate contacts within 2 cm so eps thresholds can be applied
        self.jadr, self.finger_adr = scene.jadr, scene.finger_adr
        self.obj_adr = {n: scene.objects[n].joint_adr for n in MOVABLE}
        self.hand_body = scene.hand_body
        self._measure_gripper()

    def _measure_gripper(self):
        """Fingertip lowest point below the pad centre; hand body bottom above the TCP; hand half extents (closing axis, across)."""
        m, d = self.m, self.d
        d.qpos[self.jadr] = self.scene.home_q; d.qpos[self.finger_adr] = [0.04, -0.04]
        mujoco.mj_kinematics(m, d)
        hp, hq = d.xpos[self.hand_body].copy(), d.xquat[self.hand_body].copy()
        R = quat_wxyz_to_rot(hq).as_matrix(); tcp = hp + R @ [0, 0, self.kin.HAND_TO_TCP]
        def world_aabb(g):
            c = d.geom_xpos[g]; Rg = d.geom_xmat[g].reshape(3, 3)
            if m.geom_type[g] == mujoco.mjtGeom.mjGEOM_MESH: ctr, he = m.geom_aabb[g][:3], m.geom_aabb[g][3:]
            else: ctr, he = np.zeros(3), m.geom_size[g]
            cs = np.array([[sx, sy, sz] for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]) * he + ctr
            w = (Rg @ cs.T).T + c; return w.min(0), w.max(0)
        finger_lo = min(world_aabb(g)[0][2] for g in range(m.ngeom) if self.category[g][0] == "finger")
        self.FINGERTIP_BELOW_PAD = float(tcp[2] - finger_lo)
        hand_geoms = [g for g in range(m.ngeom) if self.category[g][0] == "hand" and (m.geom_contype[g] or m.geom_conaffinity[g])]
        lo = np.min([world_aabb(g)[0] for g in hand_geoms], 0); hi = np.max([world_aabb(g)[1] for g in hand_geoms], 0)
        self.HAND_BOTTOM_ABOVE_TCP = float(lo[2] - tcp[2])
        ext = hi - lo   # at home the closing axis is world y
        self.HAND_HALF_LEN = float(ext[1] / 2); self.HAND_HALF_W = float(ext[0] / 2)

    def hand_pose_at(self, q7):
        m, d = self.m, self.d; d.qpos[self.jadr] = q7; mujoco.mj_kinematics(m, d)
        return d.xpos[self.hand_body].copy(), d.xquat[self.hand_body].copy()

    def _pose_world(self, ctx: CheckContext, q7):
        m, d = self.m, self.d
        d.qpos[self.jadr] = q7; d.qpos[self.finger_adr] = [ctx.finger_opening / 2, -ctx.finger_opening / 2]
        for n, (p, q) in ctx.poses.items():
            a = self.obj_adr[n]; d.qpos[a:a + 3] = p; d.qpos[a + 3:a + 7] = q
        if ctx.attached is not None:
            mujoco.mj_kinematics(m, d)
            hp, hq = d.xpos[self.hand_body], d.xquat[self.hand_body]
            Rh = quat_wxyz_to_rot(hq); rp, rq = ctx.attached_rel
            p = hp + Rh.apply(rp); q = rot_to_quat_wxyz(Rh * quat_wxyz_to_rot(rq))
            a = self.obj_adr[ctx.attached]; d.qpos[a:a + 3] = p; d.qpos[a + 3:a + 7] = q
        mujoco.mj_kinematics(m, d); mujoco.mj_collision(m, d)

    def check(self, q7, ctx: CheckContext) -> CollisionResult:
        self._pose_world(ctx, q7)
        m, d = self.m, self.d; pairs = []
        for i in range(d.ncon):
            c = d.contact[i]; g1, g2 = c.geom1, c.geom2; c1, c2 = self.category[g1], self.category[g2]
            kinds = {c1[0], c2[0]}
            robot1 = c1[0] in ("arm", "hand", "finger") or (c1[0] == "object" and c1[1] == ctx.attached)
            robot2 = c2[0] in ("arm", "hand", "finger") or (c2[0] == "object" and c2[1] == ctx.attached)
            if not (robot1 or robot2): continue
            if robot1 and robot2:
                if c1[0] == "arm" and c2[0] == "arm" and abs(c1[1] - c2[1]) <= 1: continue
                if {c1[0], c2[0]} <= {"hand", "finger"}: continue
                if (c1[0] == "object" and c2[0] in ("hand", "finger")) or (c2[0] == "object" and c1[0] in ("hand", "finger")): continue
                if {c1[0], c2[0]} == {"arm", "hand"} and max(c1[1] if c1[0] == "arm" else 0, c2[1] if c2[0] == "arm" else 0) >= 6: continue
            for cc in (c1, c2):
                if cc[0] == "object" and cc[1] in ctx.ignore_objects and cc[1] != ctx.attached: break
            else:
                eps = ctx.eps_table_finger if ("table" in kinds and "finger" in kinds) else ctx.eps
                if c.dist < eps:
                    n1 = mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_GEOM, g1) or self.body_names[m.geom_bodyid[g1]]
                    n2 = mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_GEOM, g2) or self.body_names[m.geom_bodyid[g2]]
                    pairs.append((n1, n2, float(c.dist)))
        return CollisionResult(len(pairs) == 0, pairs)
```

- [x] **Step 4: Run slow tests, expect PASS. If `copy.copy(model)` is unsupported, build the copy with `mujoco.MjModel.from_xml_string(scene.env.sim.model.get_xml())` and remap ids by name.**

### Task 6: Planner

**Files:**
- Create: `pilot/cap_pilot/planner.py`, `pilot/tests/test_planner.py`

**Interfaces:**
- Produces: `Planner(kin, world, step_res=0.05, rrt_nodes=3000, rrt_step=0.3, seed=0)`; `PlanResult(path: list[np.ndarray] | None, method: str, n_checks: int, wall: float)`; `check_path(q_from, q_to, ctx) -> bool`; `plan(q_from, q_to, ctx, lift_z: float | None, budget_s: float, seed: int) -> PlanResult` (straight -> via-lift -> RRT-Connect + shortcut); `cartesian_path(tcp_from, tcp_to, quat, q_start, ctx, step=0.01) -> PlanResult` (IK per waypoint with velocity cost, each waypoint collision-checked); `interpolate(q_from, q_to, res) -> list[np.ndarray]`.

- [x] **Step 1: Failing slow test**

```python
# pilot/tests/test_planner.py
import numpy as np, pytest
pytestmark = pytest.mark.slow

def test_plan_around_obstacle_and_cartesian_descent():
    from cap_pilot import bootstrap; bootstrap.setup()
    from cap_pilot.scene import Scene; from cap_pilot.kinematics import Kin
    from cap_pilot.collision import KinematicWorld, CheckContext; from cap_pilot.planner import Planner
    s = Scene(); k = Kin(s.base_pos); w = KinematicWorld(s, k); pl = Planner(k, w)
    s.set_layout({"cream_cheese_1": (-0.10, 0.05, 0.0), "alphabet_soup_1": (0.05, -0.10, 0.0), "tomato_sauce_1": (0.10, 0.05, 0.0)})
    ctx = CheckContext(poses=s.world_state().poses)
    hq = k.hand_quat_topdown(0.0)
    pre = k.ik_tcp(np.array([0.05, -0.10, s.table_top + 0.20]), hq)
    res = pl.plan(s.home_q, pre.q, ctx, lift_z=s.table_top + 0.28, budget_s=4.0, seed=1)
    assert res.path is not None and np.allclose(res.path[-1], pre.q)
    desc = pl.cartesian_path(np.array([0.05, -0.10, s.table_top + 0.20]), np.array([0.05, -0.10, s.table_top + 0.04]), hq, pre.q, ctx)
    assert desc.path is not None and len(desc.path) >= 15
    s.close()
```

- [x] **Step 2: Run, expect ImportError**
- [x] **Step 3: Implement**

```python
# pilot/cap_pilot/planner.py
from __future__ import annotations
import time
from dataclasses import dataclass
import numpy as np
from cap_pilot.kinematics import Kin
from cap_pilot.collision import KinematicWorld, CheckContext

@dataclass
class PlanResult:
    path: list | None; method: str; n_checks: int; wall: float

def interpolate(q_from, q_to, res):
    n = max(2, int(np.ceil(np.abs(q_to - q_from).max() / res)) + 1)
    return [q_from + (q_to - q_from) * t for t in np.linspace(0, 1, n)]

class Planner:
    def __init__(self, kin: Kin, world: KinematicWorld, step_res=0.05, rrt_nodes=3000, rrt_step=0.3, seed=0):
        self.kin, self.world, self.res, self.rrt_nodes, self.rrt_step = kin, world, step_res, rrt_nodes, rrt_step
        self.n_checks = 0

    def _free(self, q, ctx):
        self.n_checks += 1
        return self.world.check(q, ctx).free

    def check_path(self, q_from, q_to, ctx) -> bool:
        return all(self._free(q, ctx) for q in interpolate(q_from, q_to, self.res)[1:])

    def cartesian_path(self, tcp_from, tcp_to, quat, q_start, ctx, step=0.01) -> PlanResult:
        t0 = time.time(); c0 = self.n_checks
        n = max(2, int(np.ceil(np.linalg.norm(tcp_to - tcp_from) / step)) + 1)
        path, q = [np.asarray(q_start, float)], np.asarray(q_start, float)
        for i in range(1, n):
            tcp = tcp_from + (tcp_to - tcp_from) * i / (n - 1)
            r = self.kin.ik_tcp(tcp, quat, prev=q)
            if not (r.pos_err < 0.006 and r.ang_err_deg < 4 and self.kin.within_limits(r.q)) or not self._free(r.q, ctx):
                return PlanResult(None, f"cartesian_fail@{i}/{n}", self.n_checks - c0, time.time() - t0)
            path.append(r.q); q = r.q
        return PlanResult(path, "cartesian", self.n_checks - c0, time.time() - t0)

    def plan(self, q_from, q_to, ctx, lift_z, budget_s, seed) -> PlanResult:
        t0 = time.time(); c0 = self.n_checks
        q_from, q_to = np.asarray(q_from, float), np.asarray(q_to, float)
        if not self._free(q_to, ctx):
            return PlanResult(None, "goal_in_collision", self.n_checks - c0, time.time() - t0)
        if self.check_path(q_from, q_to, ctx):
            return PlanResult([q_from, q_to], "straight", self.n_checks - c0, time.time() - t0)
        if lift_z is not None:
            via = self._via_lift(q_from, q_to, ctx, lift_z)
            if via is not None:
                return PlanResult(via, "via_lift", self.n_checks - c0, time.time() - t0)
        path = self._rrt_connect(q_from, q_to, ctx, budget_s - (time.time() - t0), np.random.default_rng(seed))
        if path is not None:
            path = self._shortcut(path, ctx, np.random.default_rng(seed + 1))
            return PlanResult(path, "rrt", self.n_checks - c0, time.time() - t0)
        return PlanResult(None, "rrt_fail", self.n_checks - c0, time.time() - t0)

    def _lifted(self, q, ctx, lift_z):
        p, quat = self.kin.fk_hand(q); tcp = self.kin.fk_tcp(q)
        target = tcp.copy(); target[2] = max(lift_z, tcp[2])
        r = self.kin.ik_tcp(target, quat, prev=q)
        return r.q if (r.ok and self._free(r.q, ctx) and self.check_path(q, r.q, ctx)) else None

    def _via_lift(self, q_from, q_to, ctx, lift_z):
        a = self._lifted(q_from, ctx, lift_z); b = self._lifted(q_to, ctx, lift_z)
        if a is None or b is None or not self.check_path(a, b, ctx):
            return None
        return [q_from, a, b, q_to]

    def _rrt_connect(self, q_from, q_to, ctx, budget_s, rng):
        t0 = time.time(); lo, hi = self.kin.lower + 0.02, self.kin.upper - 0.02
        trees = [[q_from], [q_to]]; parents = [[-1], [-1]]
        def extend(tree, par, q_rand):
            d = np.linalg.norm(np.array(tree) - q_rand, axis=1); i = int(np.argmin(d))
            q_near = tree[i]; step = q_rand - q_near; L = np.linalg.norm(step)
            q_new = q_rand if L <= self.rrt_step else q_near + step / L * self.rrt_step
            if not self.check_path(q_near, q_new, ctx): return None
            tree.append(q_new); par.append(i); return len(tree) - 1
        def connect(tree, par, q_target):
            while True:
                idx = extend(tree, par, q_target)
                if idx is None: return None
                if np.linalg.norm(tree[idx] - q_target) < 1e-9: return idx
        a = 0
        while len(trees[0]) + len(trees[1]) < self.rrt_nodes and time.time() - t0 < budget_s:
            q_rand = rng.uniform(lo, hi)
            idx = extend(trees[a], parents[a], q_rand)
            if idx is not None:
                j = connect(trees[1 - a], parents[1 - a], trees[a][idx])
                if j is not None:
                    def trace(tree, par, i):
                        out = []
                        while i != -1: out.append(tree[i]); i = par[i]
                        return out
                    pa = trace(trees[a], parents[a], idx)[::-1]; pb = trace(trees[1 - a], parents[1 - a], j)
                    path = pa + pb if a == 0 else pb[::-1] + pa[::-1]
                    return [np.asarray(q) for q in path]
            a = 1 - a
        return None

    def _shortcut(self, path, ctx, rng, iters=50):
        path = [np.asarray(q) for q in path]
        for _ in range(iters):
            if len(path) <= 2: break
            i, j = sorted(rng.choice(len(path), 2, replace=False))
            if j - i < 2: continue
            if self.check_path(path[i], path[j], ctx):
                path = path[:i + 1] + path[j:]
        return path
```

- [x] **Step 4: Run slow test, expect PASS**

### Task 7: The frozen primitive M and planner rollout R

**Files:**
- Create: `pilot/cap_pilot/primitive.py`, `pilot/tests/test_primitive.py`

**Interfaces:**
- Produces: `Dest` dataclass (`kind: "basket" | "region"`, `name: str`, `center_xy: np.ndarray`, `half: float`); `P_REGION = Dest("region", "P", np.array([0.0, -0.30]), 0.06)`; `G_BASKET = Dest("basket", "G", None, None)` (centre read from the scene); `PrimitiveParams` dataclass with all frozen budgets/tolerances (spec Section 5.3); `GraspCandidate(idx, label, yaw, offset_xy_local)`; `Primitive(scene, kin, world, planner, params)` with `candidates(obj) -> list[GraspCandidate]`, `grasp_geometry(obj, obj_pose, cand) -> (tcp_grasp, tcp_pre, hand_quat)` (the wrist-nearest of yaw/yaw+pi is chosen inside `plan_grasp`), `plan_grasp(state, obj, q_start, seed) -> GraspPlan | None` with fields `cand, hand_quat, q_pre, path_to_pre, descent, tcp_grasp, stage: StageLog`, `plan_transport(state, obj, dest, q_start, rel, tcp_grasp_z, seed) -> TransportPlan | None` with `path, lowering, tcp_release, stage`, `plan_return(state, q_from, seed) -> PlanResult`, `execute(obj, dest, call_id, rng, video=None) -> CallRecord`, `rollout(state, obj, dest, seed) -> RolloutRecord`, `nominal_state(state, obj, dest) -> WorldState`, `dest_check(obj, dest, pos) -> bool`.
- `CallRecord` (dataclass -> dict via `asdict`): `call_id, obj, dest, success, failure_stage (None|str), stages: list[dict(name, ok, wall, detail)], candidate_idx, pre_poses, post_poses, pre_q, post_q, control_steps, sim_seconds, path_length_rad, plan_wall, n_ik, n_checks, side_effects: dict[name -> displacement m], toppled: list[str], rollout: dict`.
- `RolloutRecord`: `grasp_ok, transport_ok, return_ok, all_ok, candidate_idx, wall, n_checks, detail`.

- [x] **Step 1: Failing slow tests**

```python
# pilot/tests/test_primitive.py
import numpy as np, pytest
pytestmark = pytest.mark.slow

@pytest.fixture(scope="module")
def prim():
    from cap_pilot import bootstrap; bootstrap.setup()
    from cap_pilot.scene import Scene; from cap_pilot.kinematics import Kin
    from cap_pilot.collision import KinematicWorld; from cap_pilot.planner import Planner
    from cap_pilot.primitive import Primitive, PrimitiveParams
    s = Scene(); k = Kin(s.base_pos); w = KinematicWorld(s, k); pl = Planner(k, w)
    yield s, Primitive(s, k, w, pl, PrimitiveParams()); s.close()

FREE = {"cream_cheese_1": (-0.10, 0.02, 0.3), "alphabet_soup_1": (0.05, -0.12, 0.0), "tomato_sauce_1": (0.08, 0.05, 0.0)}

def test_direct_move_to_basket_succeeds(prim):
    s, P = prim; from cap_pilot.primitive import G_BASKET
    assert s.set_layout(FREE).ok
    rec = P.execute("cream_cheese_1", G_BASKET, "t1", np.random.default_rng(0))
    assert rec.success, rec.failure_stage
    assert rec.control_steps < 600 and rec.rollout["all_ok"]
    assert np.allclose(s.robot_q(), s.home_q, atol=0.03)

def test_relocation_to_P_succeeds(prim):
    s, P = prim; from cap_pilot.primitive import P_REGION
    assert s.set_layout(FREE).ok
    rec = P.execute("alphabet_soup_1", P_REGION, "t2", np.random.default_rng(0))
    assert rec.success, rec.failure_stage
    p, _ = s.object_pose("alphabet_soup_1"); assert np.linalg.norm(p[:2] - P_REGION.center_xy) < 0.06

def test_plan_grasp_skips_blocked_candidate(prim):
    s, P = prim
    # can 4.5 cm north of the box: the candidate closing along y is blocked, closing along x remains
    assert s.set_layout({"cream_cheese_1": (-0.10, 0.0, np.pi / 2), "alphabet_soup_1": (-0.10, 0.052, 0.0), "tomato_sauce_1": (0.10, -0.15, 0.0)}).ok
    gp = P.plan_grasp(s.world_state(), "cream_cheese_1", s.home_q, seed=0)
    assert gp is not None and gp.cand.idx > 0

def test_rollout_matches_execution_on_free_layout(prim):
    s, P = prim; from cap_pilot.primitive import G_BASKET
    assert s.set_layout(FREE).ok
    r = P.rollout(s.world_state(), "tomato_sauce_1", G_BASKET, seed=0)
    assert r.all_ok and r.wall < 8.0
```

- [x] **Step 2: Run, expect ImportError**
- [x] **Step 3: Implement** (full module; stage functions mirror spec Section 5.2)

```python
# pilot/cap_pilot/primitive.py
from __future__ import annotations
import time
from dataclasses import dataclass, field, asdict
import numpy as np
from scipy.spatial.transform import Rotation as Rot
from cap_pilot.scene import Scene, WorldState, MOVABLE, quat_wxyz_to_rot, rot_to_quat_wxyz
from cap_pilot.kinematics import Kin
from cap_pilot.collision import KinematicWorld, CheckContext
from cap_pilot.planner import Planner, PlanResult, interpolate

@dataclass(frozen=True)
class Dest:
    kind: str; name: str; center_xy: np.ndarray | None; half: float | None

P_REGION = Dest("region", "P", np.array([0.0, -0.30]), 0.06)
G_BASKET = Dest("basket", "G", None, None)
BOX_LIKE = {"cream_cheese_1"}
CYLINDER_LIKE = {"alphabet_soup_1", "tomato_sauce_1"}

@dataclass
class PrimitiveParams:
    pregrasp_above_top: float = 0.10
    transport_z_above_table: float = 0.28
    basket_release_clearance: float = 0.03
    region_release_clearance: float = 0.01
    grasp_height_margin: float = 0.004       # fingertip above table at the grasp
    box_grasp_height_frac: float = 0.55      # TCP at this fraction of box height (from the table), lower-bounded by the margin rule
    close_steps: int = 15; release_steps: int = 15; settle_steps: int = 20
    min_finger_opening_after_close: float = 0.004
    lift_min_rise: float = 0.08; hold_drift_tol: float = 0.02
    side_effect_tol: float = 0.05; topple_deg: float = 45.0
    grasp_plan_budget_s: float = 4.0; transport_plan_budget_s: float = 3.0; return_plan_budget_s: float = 1.0
    max_control_steps: int = 600; motion_tol: float = 0.01; motion_max_steps: int = 120
    exec_noise_std: float = 0.003
    version: str = "M-v1"

@dataclass
class GraspCandidate:
    idx: int; label: str; yaw: float; offset_local: np.ndarray

@dataclass
class StageLog:
    name: str; ok: bool; wall: float; detail: str = ""
    def d(self): return asdict(self)

@dataclass
class GraspPlan:
    cand: GraspCandidate; hand_quat: np.ndarray; q_pre: np.ndarray; path_to_pre: list; descent: list; tcp_grasp: np.ndarray; tcp_pre: np.ndarray; stage: StageLog

@dataclass
class TransportPlan:
    path: list; lowering: list; tcp_release: np.ndarray; tcp_above: np.ndarray; stage: StageLog

@dataclass
class RolloutRecord:
    grasp_ok: bool; transport_ok: bool; return_ok: bool; all_ok: bool; candidate_idx: int | None; wall: float; n_checks: int; detail: str
    def d(self): return asdict(self)

@dataclass
class CallRecord:
    call_id: str; obj: str; dest: str; success: bool; failure_stage: str | None
    stages: list; candidate_idx: int | None; pre_poses: dict; post_poses: dict; pre_q: list; post_q: list
    control_steps: int; sim_seconds: float; path_length_rad: float; plan_wall: float; n_ik: int; n_checks: int
    side_effects: dict; toppled: list; off_table: list; rollout: dict; native_success: bool | None; version: str
    def d(self): return asdict(self)

def _yaw_of(quat_wxyz, canonical):
    rel = quat_wxyz_to_rot(quat_wxyz) * quat_wxyz_to_rot(canonical).inv()
    return float(rel.as_euler("zyx")[0])

class Primitive:
    def __init__(self, scene: Scene, kin: Kin, world: KinematicWorld, planner: Planner, params: PrimitiveParams):
        self.s, self.k, self.w, self.pl, self.p = scene, kin, world, planner, params
        self.n_ik = 0

    # ---------- candidates and geometry
    def candidates(self, obj: str) -> list[GraspCandidate]:
        if obj in BOX_LIKE:
            out, i = [], 0
            for off in (0.0, 0.02, -0.02):
                out.append(GraspCandidate(i, f"box_w_off{off:+.2f}", 0.0, np.array([off, 0.0]))); i += 1
            return out
        out = []
        for i, yaw in enumerate((0.0, np.pi / 4, np.pi / 2, 3 * np.pi / 4)):
            out.append(GraspCandidate(i, f"cyl_yaw{yaw:.2f}", yaw, np.zeros(2)))
        return out

    def grasp_height(self, obj: str) -> float:
        info = self.s.objects[obj]; top = self.s.table_top + info.height
        h_min = self.s.table_top + self.w.FINGERTIP_BELOW_PAD + self.p.grasp_height_margin
        if obj in BOX_LIKE:
            return max(h_min, self.s.table_top + self.p.box_grasp_height_frac * info.height)
        return max(h_min, info.rest_z)

    def grasp_geometry(self, obj: str, obj_pose, cand: GraspCandidate):
        pos, quat = obj_pose; info = self.s.objects[obj]
        yaw_obj = _yaw_of(quat, info.canonical_quat)
        if obj in BOX_LIKE:
            # closing across the short side: the box long axis is local x at yaw 0; closing axis = local y
            closing_yaw = yaw_obj + np.pi / 2
            off_world = Rot.from_euler("z", yaw_obj).apply([cand.offset_local[0], cand.offset_local[1], 0.0])[:2]
        else:
            closing_yaw = cand.yaw; off_world = np.zeros(2)
        tcp = np.array([pos[0] + off_world[0], pos[1] + off_world[1], self.grasp_height(obj)])
        pre = tcp.copy(); pre[2] = self.s.table_top + info.height + self.p.pregrasp_above_top
        return tcp, pre, closing_yaw

    def _hand_quats(self, closing_yaw):
        home7 = self.s.home_q[6]
        return [self.k.hand_quat_topdown(closing_yaw), self.k.hand_quat_topdown(closing_yaw + np.pi)]

    def _ik(self, tcp, hq, prev=None, init=None):
        self.n_ik += 1; return self.k.ik_tcp(tcp, hq, prev=prev, init=init)

    # ---------- planning stages
    def plan_grasp(self, state: WorldState, obj: str, q_start: np.ndarray, seed: int) -> GraspPlan | None:
        t0 = time.time(); ctx = CheckContext(poses=state.poses)
        ctx_desc = CheckContext(poses=state.poses)   # target stays in the world: open fingers must clear it
        tried = []
        for cand in self.candidates(obj):
            tcp, pre, cyaw = self.grasp_geometry(obj, state.poses[obj], cand)
            best = None
            for hq in self._hand_quats(cyaw):
                for init in [None] + self.k.SEEDS:
                    r = self._ik(pre, hq, prev=None if init is None else init, init=init)
                    if not r.ok or not self.w.check(r.q, ctx).free: continue
                    if best is None or abs(r.q[6] - self.s.home_q[6]) < abs(best[0].q[6] - self.s.home_q[6]): best = (r, hq)
                    break
            if best is None:
                tried.append(f"{cand.label}:no_pregrasp_ik"); continue
            r_pre, hq = best
            desc = self.pl.cartesian_path(pre, tcp, hq, r_pre.q, ctx_desc)
            if desc.path is None:
                tried.append(f"{cand.label}:{desc.method}"); continue
            remaining = self.p.grasp_plan_budget_s - (time.time() - t0)
            if remaining <= 0: tried.append("budget"); break
            approach = self.pl.plan(q_start, r_pre.q, ctx, lift_z=self.s.table_top + self.p.transport_z_above_table, budget_s=remaining, seed=seed)
            if approach.path is None:
                tried.append(f"{cand.label}:{approach.method}"); continue
            return GraspPlan(cand, hq, r_pre.q, approach.path, desc.path, tcp, pre, StageLog("grasp_plan", True, time.time() - t0, f"{cand.label};approach={approach.method};tried={tried}"))
        self._last_fail = StageLog("grasp_plan", False, time.time() - t0, ";".join(tried))
        return None

    def dest_geometry(self, obj: str, dest: Dest, tcp_grasp_z: float):
        bottom_to_tcp = tcp_grasp_z - self.s.table_top
        if dest.kind == "basket":
            c, _, _ = self.s.contain_region(); center = c[:2]
            release_z = self.s.basket_rim_z + self.p.basket_release_clearance + bottom_to_tcp
        else:
            center = dest.center_xy; release_z = self.s.table_top + self.p.region_release_clearance + bottom_to_tcp
        above = np.array([center[0], center[1], self.s.table_top + self.p.transport_z_above_table])
        return above, np.array([center[0], center[1], release_z])

    def plan_transport(self, state: WorldState, obj: str, dest: Dest, q_start: np.ndarray, rel, tcp_grasp_z: float, hq, seed: int) -> TransportPlan | None:
        t0 = time.time()
        ctx = CheckContext(poses=state.poses, attached=obj, attached_rel=rel, finger_opening=0.0)
        above, release = self.dest_geometry(obj, dest, tcp_grasp_z)
        r_above = None
        for init in [None] + self.k.SEEDS:
            r = self._ik(above, hq, prev=q_start if init is None else init, init=init)
            if r.ok and self.w.check(r.q, ctx).free: r_above = r; break
        if r_above is None:
            self._last_fail = StageLog("transport_plan", False, time.time() - t0, "no_ik_above_dest"); return None
        path = self.pl.plan(q_start, r_above.q, ctx, lift_z=self.s.table_top + self.p.transport_z_above_table, budget_s=self.p.transport_plan_budget_s, seed=seed)
        if path.path is None:
            self._last_fail = StageLog("transport_plan", False, time.time() - t0, path.method); return None
        ignore = ("basket_1",) if dest.kind == "basket" else ()
        ctx_low = CheckContext(poses=state.poses, attached=obj, attached_rel=rel, finger_opening=0.0, ignore_objects=ignore)
        low = self.pl.cartesian_path(above, release, hq, r_above.q, ctx_low)
        if low.path is None:
            self._last_fail = StageLog("transport_plan", False, time.time() - t0, "lowering:" + low.method); return None
        return TransportPlan(path.path, low.path, release, above, StageLog("transport_plan", True, time.time() - t0, path.method))

    def plan_return(self, state: WorldState, q_from: np.ndarray, seed: int) -> PlanResult:
        ctx = CheckContext(poses=state.poses)
        return self.pl.plan(q_from, self.s.home_q, ctx, lift_z=self.s.table_top + self.p.transport_z_above_table, budget_s=self.p.return_plan_budget_s, seed=seed)

    # ---------- nominal edits
    def nominal_state(self, state: WorldState, obj: str, dest: Dest) -> WorldState:
        poses = dict(state.poses); info = self.s.objects[obj]
        if dest.kind == "region":
            poses[obj] = (np.array([dest.center_xy[0], dest.center_xy[1], info.rest_z]), info.canonical_quat.copy())
        else:
            c, _, _ = self.s.contain_region()
            poses[obj] = (np.array([c[0], c[1], self.s.objects["basket_1"].rest_z + 0.03 + info.height / 2]), info.canonical_quat.copy())
        return WorldState(poses, self.s.home_q.copy())

    def nominal_rel(self, obj: str, state: WorldState, hq, tcp_grasp) -> tuple:
        """Object pose in the hand frame if the grasp lands exactly at tcp_grasp with hand orientation hq."""
        pos, quat = state.poses[obj]; Rh = quat_wxyz_to_rot(hq)
        hand_pos = tcp_grasp - Rh.apply([0, 0, self.k.HAND_TO_TCP])
        return (Rh.inv().apply(pos - hand_pos), rot_to_quat_wxyz(Rh.inv() * quat_wxyz_to_rot(quat)))

    def rollout(self, state: WorldState, obj: str, dest: Dest, seed: int) -> RolloutRecord:
        t0 = time.time(); c0 = self.pl.n_checks
        gp = self.plan_grasp(state, obj, state.robot_q, seed)
        if gp is None:
            return RolloutRecord(False, False, False, False, None, time.time() - t0, self.pl.n_checks - c0, self._last_fail.detail)
        rel = self.nominal_rel(obj, state, gp.hand_quat, gp.tcp_grasp)
        lift = gp.tcp_grasp.copy(); lift[2] = self.s.table_top + self.p.transport_z_above_table
        r_lift = self._ik(lift, gp.hand_quat, prev=gp.descent[-1])
        poses_lifted = dict(state.poses); poses_lifted.pop(obj)
        st_l = WorldState(poses_lifted | {obj: state.poses[obj]}, r_lift.q)
        tp = self.plan_transport(st_l, obj, dest, r_lift.q, rel, gp.tcp_grasp[2], gp.hand_quat, seed)
        if tp is None:
            return RolloutRecord(True, False, False, False, gp.cand.idx, time.time() - t0, self.pl.n_checks - c0, self._last_fail.detail)
        post = self.nominal_state(state, obj, dest)
        rp = self.plan_return(post, tp.lowering[-1], seed)
        ok = rp.path is not None
        return RolloutRecord(True, True, ok, ok, gp.cand.idx, time.time() - t0, self.pl.n_checks - c0, f"{gp.stage.detail}|{tp.stage.detail}|{rp.method}")

    # ---------- execution
    def _move(self, q_target, rng, budget):
        """Drive the joints to q_target with the frozen delta controller; returns steps used."""
        q_target = q_target + rng.normal(0, self.p.exec_noise_std, 7)
        steps = 0
        while steps < min(self.p.motion_max_steps, budget):
            err = q_target - self.s.robot_q()
            if np.abs(err).max() < self.p.motion_tol and steps > 0: break
            self.s.step(err * self.s.control_freq, self.s.grip_cmd); steps += 1
        return steps

    def _exec_path(self, path, rng, budget):
        used, length = 0, 0.0
        for a, b in zip(path[:-1], path[1:]):
            for q in interpolate(np.asarray(a), np.asarray(b), 0.15)[1:]:
                used += self._move(q, rng, budget - used); length += float(np.abs(q - self.s.robot_q()).sum() * 0 + np.linalg.norm(np.asarray(b) - np.asarray(a)) / max(1, len(interpolate(np.asarray(a), np.asarray(b), 0.15)) - 1))
                if used >= budget: return used, length
        return used, length

    def _gripper(self, close: bool, steps):
        for _ in range(steps): self.s.step(np.zeros(7), 1.0 if close else -1.0)
        return steps

    def _side_effects(self, pre_poses, obj):
        out, toppled, off = {}, [], []
        for n in MOVABLE:
            if n == obj: continue
            p, _ = self.s.object_pose(n); out[n] = float(np.linalg.norm(p[:2] - pre_poses[n][0][:2]))
            if self.s.tilt_deg(n) > self.p.topple_deg: toppled.append(n)
            if p[2] < self.s.table_top - 0.05: off.append(n)
        return out, toppled, off

    def dest_check(self, obj: str, dest: Dest, pos) -> bool:
        if dest.kind == "basket":
            c, R, half = self.s.contain_region(); size = np.abs(R @ half)
            lb, ub = c - size, c + size; lb[2] -= 0.01
            return bool(np.all(pos > lb) and np.all(pos < ub))
        return bool(np.all(np.abs(pos[:2] - dest.center_xy) < dest.half) and pos[2] < self.s.table_top + 0.12)

    def execute(self, obj: str, dest: Dest, call_id: str, rng, video=None) -> CallRecord:
        s, p = self.s, self.p; t_plan = 0.0; ik0, ck0 = self.n_ik, self.pl.n_checks
        state0 = s.world_state(); pre_poses = {n: (v[0].copy(), v[1].copy()) for n, v in state0.poses.items()}; pre_q = s.robot_q()
        stages, steps, length = [], 0, 0.0
        roll = self.rollout(state0, obj, dest, seed=hash(call_id) % (2**31)).d()
        def finish(success, stage_name):
            post = s.world_state(); se, top, off = self._side_effects(pre_poses, obj)
            native = None
            try: native = bool(s.env.check_success())
            except Exception: native = None
            return CallRecord(call_id, obj, dest.name, bool(success), None if success else stage_name, [x.d() for x in stages], cand_idx,
                              {n: [v[0].tolist(), v[1].tolist()] for n, v in pre_poses.items()}, {n: [v[0].tolist(), v[1].tolist()] for n, v in post.poses.items()},
                              pre_q.tolist(), post.robot_q.tolist(), int(steps), steps / s.control_freq, float(length), float(t_plan),
                              self.n_ik - ik0, self.pl.n_checks - ck0, se, top, off, roll, native, p.version)
        cand_idx = None
        # 1 grasp_plan
        gp = self.plan_grasp(state0, obj, pre_q, seed=hash(call_id + "g") % (2**31))
        if gp is None: stages.append(self._last_fail); t_plan += self._last_fail.wall; return finish(False, "grasp_plan")
        stages.append(gp.stage); t_plan += gp.stage.wall; cand_idx = gp.cand.idx
        # 2 grasp_exec
        t0 = time.time(); obj_before = s.object_pose(obj)[0].copy()
        u, l = self._exec_path(gp.path_to_pre, rng, p.max_control_steps - steps); steps += u; length += l
        u, l = self._exec_path(gp.descent, rng, p.max_control_steps - steps); steps += u; length += l
        moved_before_close = np.linalg.norm(s.object_pose(obj)[0][:2] - obj_before[:2])
        steps += self._gripper(True, p.close_steps)
        opening = s.finger_opening()
        ok = opening > p.min_finger_opening_after_close and moved_before_close < 0.03
        stages.append(StageLog("grasp_exec", ok, time.time() - t0, f"opening={opening:.4f} moved={moved_before_close:.4f}"))
        if not ok: self._recover_open(rng); return finish(False, "grasp_exec")
        # 3 lift
        t0 = time.time(); hp, hq_now = s.hand_pose(); op, oq = s.object_pose(obj)
        Rh = quat_wxyz_to_rot(hq_now); rel = (Rh.inv().apply(op - hp), rot_to_quat_wxyz(Rh.inv() * quat_wxyz_to_rot(oq)))
        lift = gp.tcp_grasp.copy(); lift[2] = s.table_top + p.transport_z_above_table
        asc = self.pl.cartesian_path(gp.tcp_grasp, lift, gp.hand_quat, s.robot_q(), CheckContext(poses=state0.poses, attached=obj, attached_rel=rel, finger_opening=0.0, ignore_objects=(obj,)))
        path = asc.path if asc.path is not None else [s.robot_q(), self._ik(lift, gp.hand_quat, prev=s.robot_q()).q]
        u, l = self._exec_path(path, rng, p.max_control_steps - steps); steps += u; length += l
        rise = s.object_pose(obj)[0][2] - obj_before[2]; drift = self._hold_drift(obj, rel)
        ok = rise > p.lift_min_rise and drift < p.hold_drift_tol
        stages.append(StageLog("lift", ok, time.time() - t0, f"rise={rise:.3f} drift={drift:.3f}"))
        if not ok: self._recover_open(rng); return finish(False, "lift")
        # 4 transport_plan
        st = s.world_state()
        tp = self.plan_transport(st, obj, dest, s.robot_q(), rel, gp.tcp_grasp[2], gp.hand_quat, seed=hash(call_id + "t") % (2**31))
        if tp is None: stages.append(self._last_fail); t_plan += self._last_fail.wall; self._recover_open(rng); return finish(False, "transport_plan")
        stages.append(tp.stage); t_plan += tp.stage.wall
        # 5 transport_exec
        t0 = time.time()
        u, l = self._exec_path(tp.path, rng, p.max_control_steps - steps); steps += u; length += l
        u, l = self._exec_path(tp.lowering, rng, p.max_control_steps - steps); steps += u; length += l
        drift = self._hold_drift(obj, rel); ok = drift < p.hold_drift_tol
        stages.append(StageLog("transport_exec", ok, time.time() - t0, f"drift={drift:.3f}"))
        if not ok: self._recover_open(rng); return finish(False, "transport_exec")
        # 6 release
        t0 = time.time(); steps += self._gripper(False, p.release_steps)
        for _ in range(p.settle_steps): s.step(np.zeros(7), -1.0)
        steps += p.settle_steps
        pos = s.object_pose(obj)[0]; vel = np.linalg.norm(s.data.qvel[s.objects[obj].joint_adr - (s.model.nq - s.model.nv):][:3]) if False else self._obj_speed(obj)
        ok = self.dest_check(obj, dest, pos) and vel < 0.02
        stages.append(StageLog("release", ok, time.time() - t0, f"pos={np.round(pos,3).tolist()} speed={vel:.3f}"))
        if not ok: return finish(False, "release")
        # 7 return
        t0 = time.time(); st = s.world_state()
        up = tp.tcp_above.copy()
        asc = self.pl.cartesian_path(tp.tcp_release, up, gp.hand_quat, s.robot_q(), CheckContext(poses=st.poses, ignore_objects=(obj, "basket_1") if dest.kind == "basket" else (obj,)))
        rp = self.plan_return(st, asc.path[-1] if asc.path else s.robot_q(), seed=hash(call_id + "r") % (2**31))
        t_plan += (asc.wall + rp.wall)
        if rp.path is None: stages.append(StageLog("return", False, time.time() - t0, rp.method)); return finish(False, "return")
        if asc.path: u, l = self._exec_path(asc.path, rng, p.max_control_steps - steps); steps += u; length += l
        u, l = self._exec_path(rp.path, rng, p.max_control_steps - steps); steps += u; length += l
        home_err = float(np.abs(s.robot_q() - s.home_q).max())
        ok = home_err < 0.05 and steps <= p.max_control_steps
        stages.append(StageLog("return", ok, time.time() - t0, f"home_err={home_err:.3f} steps={steps}"))
        # success requires the object still in the destination after the return
        final_ok = ok and self.dest_check(obj, dest, s.object_pose(obj)[0])
        return finish(final_ok, "return" if not final_ok else None)

    def _obj_speed(self, obj):
        m = self.s.model; jid = mujoco_name2id_joint(m, f"{obj}_joint0"); dof = m.jnt_dofadr[jid]
        return float(np.linalg.norm(self.s.data.qvel[dof:dof + 3]))

    def _hold_drift(self, obj, rel):
        hp, hq = self.s.hand_pose(); op, _ = self.s.object_pose(obj)
        expected = hp + quat_wxyz_to_rot(hq).apply(rel[0]); return float(np.linalg.norm(op - expected))

    def _recover_open(self, rng):
        self._gripper(False, self.p.release_steps)

import mujoco
def mujoco_name2id_joint(m, name): return mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_JOINT, name)
```

- [x] **Step 4: Run slow tests, expect PASS. Tune `grasp_height_margin`, `box_grasp_height_frac`, release clearances only if the two success tests fail, and record the final values in the spec table.**
- [x] **Step 5: Clean the `_exec_path` path-length accumulation to `length += np.linalg.norm(b - a)` per segment (the draft line is convoluted); remove the dead `vel = ... if False else` expression.**

### Task 8: Layout generator, stratification proxy, pairing, splits

**Files:**
- Create: `pilot/cap_pilot/layouts.py`, `pilot/tests/test_layouts.py`

**Interfaces:**
- Produces: `ObjectSpec(name, half_xy, height)`; `SPECS: dict[str, ObjectSpec]` built from measured values (cream cheese half (0.0406, 0.0213) h 0.018; cans half (0.031, 0.031) h 0.076; ketchup half (0.019, 0.028) h 0.146; basket half (0.079, 0.085) h 0.14); `Layout` dataclass (`layout_id, parent_id, variant, role_set, target, neighbors, poses: dict[str, tuple[x,y,yaw]], band, clearance, seed`) with `to_dict()/from_dict()`; `WORKSPACE = (-0.18, 0.12, -0.16, 0.10)`; `KETCHUP_POSE = (-0.30, -0.42, 0.0)`; `BASKET_XY = (-0.0077, 0.2545)`; `clearance_proxy(target, poses, sweep: SweepGeom, hand_bottom: float) -> tuple[float, list[dict]]`; `band_of(c) -> str`; `sample_parent(rng, role_set, band, sweep, hand_bottom) -> Layout | None`; `make_variant(layout, rng, sweep, hand_bottom) -> Layout | None`; `generate(n_by_band: dict[str,int], role_set, seed, sweep, hand_bottom) -> list[Layout]` (parents with both variants); `make_splits(parents: list[str], n_train, n_val, n_test, seed) -> dict[str, list[str]]`.
- The candidate geometry used by the proxy must mirror `Primitive.candidates` and `grasp_geometry`: box closes across its short side with offsets along the long axis; cylinders use four closing yaws.

- [x] **Step 1: Failing pure tests**

```python
# pilot/tests/test_layouts.py
import numpy as np
from cap_pilot.geometry2d import SweepGeom
from cap_pilot.layouts import clearance_proxy, band_of, sample_parent, make_variant, generate, make_splits, WORKSPACE
SW = SweepGeom(0.128, 0.03, 0.21, 0.07); HB = 0.058

def test_touching_layout_is_blocked_band():
    poses = {"cream_cheese_1": (-0.10, 0.0, 0.0), "alphabet_soup_1": (-0.10, 0.0213 + 0.031 + 0.005, 0.0), "tomato_sauce_1": (0.10, -0.15, 0.0)}
    c, per = clearance_proxy("cream_cheese_1", poses, SW, HB)
    assert c < 0.0 and band_of(c) == "blocked"

def test_free_layout():
    poses = {"cream_cheese_1": (-0.10, 0.0, 0.0), "alphabet_soup_1": (0.10, -0.12, 0.0), "tomato_sauce_1": (0.05, 0.08, 0.0)}
    c, _ = clearance_proxy("cream_cheese_1", poses, SW, HB)
    assert band_of(c) == "free"

def test_cylinder_alternative_yaw_rescues_clearance():
    # neighbour due north blocks the y-closing grasp but not the x-closing one
    poses = {"alphabet_soup_1": (0.0, -0.05, 0.0), "cream_cheese_1": (0.0, -0.05 + 0.031 + 0.0213 + 0.004, np.pi / 2), "tomato_sauce_1": (0.10, 0.08, 0.0)}
    c, per = clearance_proxy("alphabet_soup_1", poses, SW, HB)
    assert min(p["finger"] for p in per) < 0 < max(p["finger"] for p in per)

def test_generate_is_deterministic_and_valid():
    a = generate({"blocked": 1, "tight": 1, "near": 1, "free": 1}, "standard", 7, SW, HB)
    b = generate({"blocked": 1, "tight": 1, "near": 1, "free": 1}, "standard", 7, SW, HB)
    assert [l.to_dict() for l in a] == [l.to_dict() for l in b] and len(a) == 8
    for l in a:
        for n in (l.target, *l.neighbors):
            x, y, _ = l.poses[n]; assert WORKSPACE[0] <= x <= WORKSPACE[1] and WORKSPACE[2] <= y <= WORKSPACE[3]
    bands = {l.band for l in a if l.variant == "A"}; assert bands == {"blocked", "tight", "near", "free"}

def test_splits_hold_out_parents():
    sp = make_splits([f"p{i}" for i in range(48)], 24, 8, 16, seed=1)
    assert len(sp["train"]) == 24 and not set(sp["train"]) & set(sp["test"]) and len(set().union(*sp.values())) == 48
```

- [x] **Step 2: Run, expect ImportError**
- [x] **Step 3: Implement**

```python
# pilot/cap_pilot/layouts.py
from __future__ import annotations
from dataclasses import dataclass, asdict
import json, numpy as np
from cap_pilot.geometry2d import rect, signed_distance, sweep_rects, SweepGeom

@dataclass(frozen=True)
class ObjectSpec:
    name: str; half_xy: tuple; height: float

SPECS = {
    "cream_cheese_1": ObjectSpec("cream_cheese_1", (0.0406, 0.0213), 0.018),
    "alphabet_soup_1": ObjectSpec("alphabet_soup_1", (0.031, 0.031), 0.076),
    "tomato_sauce_1": ObjectSpec("tomato_sauce_1", (0.031, 0.031), 0.076),
    "ketchup_1": ObjectSpec("ketchup_1", (0.019, 0.028), 0.146),
    "basket_1": ObjectSpec("basket_1", (0.079, 0.085), 0.14),
}
BOX_LIKE = {"cream_cheese_1"}
WORKSPACE = (-0.18, 0.12, -0.16, 0.10)
KETCHUP_POSE = (-0.30, -0.42, 0.0)
BASKET_XY = (-0.0077, 0.2545)
P_CENTER, P_HALF, P_MARGIN = (0.0, -0.30), 0.06, 0.03
ROLE_SETS = {"standard": ("cream_cheese_1", ("alphabet_soup_1", "tomato_sauce_1")),
             "swap": ("alphabet_soup_1", ("cream_cheese_1", "tomato_sauce_1"))}
BANDS = [("blocked", -np.inf, 0.0), ("tight", 0.0, 0.02), ("near", 0.02, 0.06), ("free", 0.06, np.inf)]

@dataclass
class Layout:
    layout_id: str; parent_id: str; variant: str; role_set: str; target: str; neighbors: tuple
    poses: dict; band: str; clearance: float; seed: int
    def to_dict(self):
        d = asdict(self); d["neighbors"] = list(self.neighbors); d["poses"] = {k: list(v) for k, v in self.poses.items()}; return d
    @staticmethod
    def from_dict(d):
        d = dict(d); d["neighbors"] = tuple(d["neighbors"]); d["poses"] = {k: tuple(v) for k, v in d["poses"].items()}; return Layout(**d)

def footprint(name, pose):
    hx, hy = SPECS[name].half_xy; x, y, yaw = pose; return rect(x, y, hx, hy, yaw)

def band_of(c: float) -> str:
    for b, lo, hi in BANDS:
        if lo <= c < hi: return b
    return "free"

def _candidates(target, pose):
    """(closing_yaw, tcp_xy) per candidate, mirroring Primitive.candidates/grasp_geometry."""
    x, y, yaw = pose; out = []
    if target in BOX_LIKE:
        for off in (0.0, 0.02, -0.02):
            c, s = np.cos(yaw), np.sin(yaw); out.append((yaw + np.pi / 2, np.array([x + off * c, y + off * s])))
    else:
        for cy in (0.0, np.pi / 4, np.pi / 2, 3 * np.pi / 4): out.append((cy, np.array([x, y])))
    return out

def clearance_proxy(target, poses, sweep: SweepGeom, hand_bottom_above_tcp: float):
    """Best-candidate clearance: max over candidates of min over neighbours of the finger-sweep signed distance;
    the hand-body rectangle counts only against neighbours taller than the hand bottom at grasp height."""
    t_h = SPECS[target].height; grasp_tcp_h = min(t_h, max(0.016, 0.55 * t_h)) if target in BOX_LIKE else t_h / 2
    per = []
    for cy, tcp in _candidates(target, poses[target]):
        f_rect, h_rect = sweep_rects(tcp, cy, sweep); fmin, hmin = np.inf, np.inf
        for n, pose in poses.items():
            if n == target: continue
            fp = footprint(n, pose)
            fmin = min(fmin, signed_distance(f_rect, fp))
            if SPECS[n].height > grasp_tcp_h + hand_bottom_above_tcp:
                hmin = min(hmin, signed_distance(h_rect, fp))
        per.append({"yaw": float(cy), "finger": float(fmin), "hand": float(hmin if np.isfinite(hmin) else 1.0), "clr": float(min(fmin, hmin))})
    return max(p["clr"] for p in per), per

def _valid(poses):
    names = list(poses)
    for n in names:
        x, y, _ = poses[n]
        if n in ("ketchup_1", "basket_1"): continue
        if not (WORKSPACE[0] <= x <= WORKSPACE[1] and WORKSPACE[2] <= y <= WORKSPACE[3]): return False
        fp = footprint(n, poses[n])
        if signed_distance(fp, rect(P_CENTER[0], P_CENTER[1], P_HALF + P_MARGIN, P_HALF + P_MARGIN, 0.0)) < 0: return False
        if signed_distance(fp, footprint("basket_1", (BASKET_XY[0], BASKET_XY[1], 0.0))) < 0.02: return False
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if signed_distance(footprint(a, poses[a]), footprint(b, poses[b])) < 0.005: return False
    return True

def _sample_neighbor(rng, target_pose):
    d = rng.uniform(0.045, 0.22); ang = rng.uniform(-np.pi, np.pi)
    return (target_pose[0] + d * np.cos(ang), target_pose[1] + d * np.sin(ang), rng.uniform(-np.pi, np.pi))

def sample_parent(rng, role_set, band, sweep, hand_bottom, max_tries=2000):
    target, (o1, o2) = ROLE_SETS[role_set]
    for _ in range(max_tries):
        tp = (rng.uniform(WORKSPACE[0], WORKSPACE[1]), rng.uniform(WORKSPACE[2], WORKSPACE[3]), rng.uniform(-np.pi, np.pi))
        poses = {target: tp, o1: _sample_neighbor(rng, tp), o2: _sample_neighbor(rng, tp), "ketchup_1": KETCHUP_POSE, "basket_1": (BASKET_XY[0], BASKET_XY[1], 0.0)}
        if not _valid(poses): continue
        c, _ = clearance_proxy(target, poses, sweep, hand_bottom)
        if band_of(c) == band:
            return Layout("", "", "A", role_set, target, (o1, o2), {k: poses[k] for k in (target, o1, o2)}, band, float(c), 0)
    return None

def make_variant(layout: Layout, rng, sweep, hand_bottom, max_tries=200):
    target, (o1, o2) = layout.target, layout.neighbors
    full = dict(layout.poses); full["ketchup_1"] = KETCHUP_POSE; full["basket_1"] = (BASKET_XY[0], BASKET_XY[1], 0.0)
    moving = o1 if rng.uniform() < 0.5 else o2
    fallback = None
    for _ in range(max_tries):
        poses = dict(full); poses[moving] = _sample_neighbor(rng, layout.poses[target])
        if not _valid(poses): continue
        c, _ = clearance_proxy(target, poses, sweep, hand_bottom)
        cand = Layout(layout.layout_id + "B", layout.parent_id, "B", layout.role_set, target, layout.neighbors, {k: poses[k] for k in (target, o1, o2)}, band_of(c), float(c), layout.seed)
        if band_of(c) != layout.band: return cand
        if fallback is None: fallback = cand
    return fallback

def generate(n_by_band, role_set, seed, sweep, hand_bottom):
    out = []; k = 0
    for band, n in n_by_band.items():
        for i in range(n):
            rng = np.random.default_rng([seed, k, hash(role_set) % 1000])
            a = sample_parent(rng, role_set, band, sweep, hand_bottom)
            if a is None: raise RuntimeError(f"could not sample band {band}")
            pid = f"{role_set}-{seed}-{k:03d}"; a.layout_id, a.parent_id, a.seed = pid + "A", pid, seed
            b = make_variant(a, rng, sweep, hand_bottom)
            if b is None: raise RuntimeError(f"could not pair {pid}")
            out += [a, b]; k += 1
    return out

def make_splits(parents, n_train, n_val, n_test, seed):
    rng = np.random.default_rng(seed); p = list(parents); rng.shuffle(p)
    return {"train": p[:n_train], "val": p[n_train:n_train + n_val], "test": p[n_train + n_val:n_train + n_val + n_test]}

def save(layouts, path):
    with open(path, "w") as f: json.dump([l.to_dict() for l in layouts], f, indent=1)
def load(path):
    with open(path) as f: return [Layout.from_dict(d) for d in json.load(f)]
```

- [x] **Step 4: Run tests, expect PASS. Band-stratified `generate` should also be exercised with `n_by_band` totals of 6 (gate) and 48 (transfer) to confirm sampling terminates in under a minute.**

### Task 9: Features and nominal states

**Files:**
- Create: `pilot/cap_pilot/features.py`, `pilot/tests/test_features.py`

**Interfaces:**
- Produces: `phi_cheap(state_poses: dict[str, tuple[x,y,yaw]] or WorldState, obj, dest, base_xy, sweep, hand_bottom) -> dict[str, float]` (fixed key order, `FEATURE_KEYS` list); `phi_full(cheap: dict, rollout: dict) -> dict`; `state_to_pose_triples(WorldState, scene) -> dict[str,(x,y,yaw)]`; `FULL_KEYS`.
- Keys (cheap): `obj_hx, obj_hy, obj_h, obj_r, obj_theta, obj_reach_margin, dest_is_basket, dest_dist, dest_heading, n_neighbors_10cm, best_clr, second_clr, n_clear_cands, best_hand_clr, nearest_neighbor_dist, nearest_neighbor_height, corridor_max_height`.

- [x] **Step 1: Failing pure test**

```python
# pilot/tests/test_features.py
import numpy as np
from cap_pilot.geometry2d import SweepGeom
from cap_pilot.features import phi_cheap, FEATURE_KEYS, phi_full, FULL_KEYS
SW = SweepGeom(0.128, 0.03, 0.21, 0.07)
def test_feature_vector_keys_and_stability():
    poses = {"cream_cheese_1": (-0.10, 0.0, 0.0), "alphabet_soup_1": (-0.10, 0.09, 0.0), "tomato_sauce_1": (0.10, -0.15, 0.0), "ketchup_1": (-0.30, -0.42, 0.0), "basket_1": (-0.0077, 0.2545, 0.0)}
    f = phi_cheap(poses, "cream_cheese_1", "G", np.array([-0.51, 0.0]), SW, 0.058)
    assert list(f) == FEATURE_KEYS and f["dest_is_basket"] == 1.0 and f["n_neighbors_10cm"] == 1
    j = dict(poses); j["cream_cheese_1"] = (-0.102, 0.002, 0.02)
    g = phi_cheap(j, "cream_cheese_1", "G", np.array([-0.51, 0.0]), SW, 0.058)
    assert abs(f["best_clr"] - g["best_clr"]) < 0.01
    full = phi_full(f, {"grasp_ok": True, "transport_ok": True, "return_ok": False, "candidate_idx": 2, "wall": 0.3})
    assert list(full) == FULL_KEYS and full["R_return_ok"] == 0.0
```

- [x] **Step 2: Run, expect ImportError**
- [x] **Step 3: Implement**

```python
# pilot/cap_pilot/features.py
from __future__ import annotations
import numpy as np
from cap_pilot.geometry2d import SweepGeom
from cap_pilot.layouts import SPECS, clearance_proxy, footprint, P_CENTER, BASKET_XY

FEATURE_KEYS = ["obj_hx", "obj_hy", "obj_h", "obj_r", "obj_theta", "obj_reach_margin", "dest_is_basket", "dest_dist", "dest_heading",
                "n_neighbors_10cm", "best_clr", "second_clr", "n_clear_cands", "best_hand_clr", "nearest_neighbor_dist", "nearest_neighbor_height", "corridor_max_height"]
R_KEYS = ["R_grasp_ok", "R_transport_ok", "R_return_ok", "R_all_ok", "R_candidate_idx", "R_wall"]
FULL_KEYS = FEATURE_KEYS + R_KEYS
WORKSPACE_R = (0.31, 0.66)   # radial reach band from the base centre covering the validated workspace

def state_to_pose_triples(state, scene):
    out = {}
    for n, (p, q) in state.poses.items():
        from cap_pilot.primitive import _yaw_of
        out[n] = (float(p[0]), float(p[1]), _yaw_of(q, scene.objects[n].canonical_quat))
    return out

def phi_cheap(poses, obj, dest, base_xy, sweep: SweepGeom, hand_bottom):
    spec = SPECS[obj]; x, y, yaw = poses[obj]
    rel = np.array([x, y]) - base_xy; r = float(np.linalg.norm(rel)); theta = float(np.arctan2(rel[1], rel[0]))
    dest_xy = np.array(BASKET_XY) if dest == "G" else np.array(P_CENTER)
    best, per = clearance_proxy(obj, poses, sweep, hand_bottom)
    clrs = sorted((p["clr"] for p in per), reverse=True)
    nbrs = [(n, np.hypot(poses[n][0] - x, poses[n][1] - y)) for n in poses if n not in (obj, "basket_1", "ketchup_1")]
    nearest = min(nbrs, key=lambda t: t[1]) if nbrs else (None, 1.0)
    f = {
        "obj_hx": spec.half_xy[0], "obj_hy": spec.half_xy[1], "obj_h": spec.height,
        "obj_r": r, "obj_theta": theta, "obj_reach_margin": float(min(r - WORKSPACE_R[0], WORKSPACE_R[1] - r)),
        "dest_is_basket": 1.0 if dest == "G" else 0.0,
        "dest_dist": float(np.linalg.norm(dest_xy - [x, y])), "dest_heading": float(np.arctan2(dest_xy[1] - y, dest_xy[0] - x)),
        "n_neighbors_10cm": float(sum(1 for _, d in nbrs if d < 0.10)),
        "best_clr": float(best), "second_clr": float(clrs[1] if len(clrs) > 1 else clrs[0]),
        "n_clear_cands": float(sum(1 for c in clrs if c > 0.01)), "best_hand_clr": float(max(p["hand"] for p in per)),
        "nearest_neighbor_dist": float(nearest[1]), "nearest_neighbor_height": float(SPECS[nearest[0]].height if nearest[0] else 0.0),
        "corridor_max_height": float(max([SPECS[n].height for n in poses if n != obj] + [0.0])),
    }
    return {k: float(f[k]) for k in FEATURE_KEYS}

def phi_full(cheap: dict, rollout: dict) -> dict:
    out = dict(cheap)
    out["R_grasp_ok"] = float(bool(rollout.get("grasp_ok"))); out["R_transport_ok"] = float(bool(rollout.get("transport_ok")))
    out["R_return_ok"] = float(bool(rollout.get("return_ok"))); out["R_all_ok"] = float(bool(rollout.get("all_ok")))
    ci = rollout.get("candidate_idx"); out["R_candidate_idx"] = float(-1 if ci is None else ci); out["R_wall"] = float(rollout.get("wall", 0.0))
    return {k: out[k] for k in FULL_KEYS}
```

- [x] **Step 4: Run, expect PASS**

### Task 10: Branching harness, JSONL logging, video, gate script

**Files:**
- Create: `pilot/cap_pilot/harness.py`, `pilot/scripts/run_dev_gate.py`, `pilot/tests/test_harness.py`

**Interfaces:**
- Produces: `Harness(out_dir, gpu, video_every=0, seed=0)` owning Scene/Kin/World/Planner/Primitive; `run_layout(layout: Layout, k: int) -> list[dict]` (three plan records) writing to `calls.jsonl`, `plans.jsonl`, `rollouts.jsonl`, `features.jsonl`; `perturb(layout, k) -> (poses, robot_q, rng)`; `PLANS = [("direct", []), ("prep_o1", [0]), ("prep_o2", [1])]`; `run_many(layouts, ks, worker, n_workers)`.
- Plan record fields: `layout_id, parent_id, variant, role_set, band, clearance, k, plan, success, n_calls_attempted, calls: list[call_id], sim_seconds, control_steps, plan_wall, side_effect_violation, native_success, prep_success (None for direct), target_attempted, target_success (None if missing)`.
- Rollout record: `layout_id, k, plan, initial_R: dict, nominal_state_R: dict | None, R_wall_total`.
- Feature record: `layout_id, k, kind in {initial_direct, initial_prep, nominal_target, actual_target}, obj, dest, plan, phi_cheap, phi_full`.

- [x] **Step 1: Failing slow test**

```python
# pilot/tests/test_harness.py
import json, numpy as np, pytest
pytestmark = pytest.mark.slow

def test_branch_stops_after_failed_preparation(tmp_path, monkeypatch):
    from cap_pilot import bootstrap; bootstrap.setup()
    from cap_pilot.harness import Harness; from cap_pilot.layouts import Layout
    h = Harness(str(tmp_path), video_every=0)
    lay = Layout("tA", "t", "A", "standard", "cream_cheese_1", ("alphabet_soup_1", "tomato_sauce_1"),
                 {"cream_cheese_1": (-0.10, 0.02, 0.3), "alphabet_soup_1": (0.05, -0.12, 0.0), "tomato_sauce_1": (0.08, 0.05, 0.0)}, "free", 0.1, 0)
    # force preparation failure: make M fail on the first call of prep_o1 only
    real = h.prim.execute
    def fake(obj, dest, call_id, rng, video=None):
        rec = real(obj, dest, call_id, rng, video)
        if call_id.endswith("prep_o1-0"): rec.success = False; rec.failure_stage = "grasp_exec"
        return rec
    monkeypatch.setattr(h.prim, "execute", fake)
    recs = h.run_layout(lay, 0)
    by = {r["plan"]: r for r in recs}
    assert by["prep_o1"]["success"] is False and by["prep_o1"]["target_attempted"] is False and by["prep_o1"]["target_success"] is None
    assert by["direct"]["success"] and by["prep_o2"]["n_calls_attempted"] == 2
    lines = open(tmp_path / "plans.jsonl").read().strip().splitlines(); assert len(lines) == 3
    h.close()
```

- [x] **Step 2: Run, expect ImportError**
- [x] **Step 3: Implement**

```python
# pilot/cap_pilot/harness.py
from __future__ import annotations
import json, os, time
import numpy as np
from cap_pilot import bootstrap
from cap_pilot.scene import Scene
from cap_pilot.kinematics import Kin
from cap_pilot.collision import KinematicWorld
from cap_pilot.planner import Planner
from cap_pilot.primitive import Primitive, PrimitiveParams, P_REGION, G_BASKET, Dest
from cap_pilot.layouts import Layout, KETCHUP_POSE, BASKET_XY
from cap_pilot.geometry2d import SweepGeom
from cap_pilot.features import phi_cheap, phi_full, state_to_pose_triples

PLANS = [("direct", []), ("prep_o1", [0]), ("prep_o2", [1])]

class Writer:
    def __init__(self, path): self.f = open(path, "a")
    def write(self, rec): self.f.write(json.dumps(rec, default=_np) + "\n"); self.f.flush()
    def close(self): self.f.close()

def _np(o):
    if isinstance(o, np.ndarray): return o.tolist()
    if isinstance(o, (np.floating, np.integer, np.bool_)): return o.item()
    raise TypeError(str(type(o)))

class Harness:
    def __init__(self, out_dir, gpu=None, video_every=0, seed=0, params: PrimitiveParams | None = None):
        os.makedirs(out_dir, exist_ok=True); self.out = out_dir; self.video_every = video_every
        self.scene = Scene(gpu=gpu, seed=seed); self.kin = Kin(self.scene.base_pos)
        self.world = KinematicWorld(self.scene, self.kin); self.planner = Planner(self.kin, self.world)
        self.prim = Primitive(self.scene, self.kin, self.world, self.planner, params or PrimitiveParams())
        self.sweep = SweepGeom(finger_len=0.128, finger_w=0.03, hand_len=2 * self.world.HAND_HALF_LEN, hand_w=2 * self.world.HAND_HALF_W)
        self.hand_bottom = self.world.HAND_BOTTOM_ABOVE_TCP
        self.w_calls, self.w_plans, self.w_roll, self.w_feat = (Writer(os.path.join(out_dir, n)) for n in ("calls.jsonl", "plans.jsonl", "rollouts.jsonl", "features.jsonl"))
        json.dump({"params": self.prim.p.__dict__, "sweep": self.sweep.__dict__, "hand_bottom": self.hand_bottom, "fingertip_below_pad": self.world.FINGERTIP_BELOW_PAD,
                   "table_top": self.scene.table_top, "basket_rim_z": self.scene.basket_rim_z}, open(os.path.join(out_dir, "executor.json"), "w"), indent=1)

    def perturb(self, layout: Layout, k: int):
        rng = np.random.default_rng([abs(hash(layout.layout_id)) % (2**31), k])
        poses = {}
        for n, (x, y, yaw) in layout.poses.items():
            poses[n] = (x + rng.uniform(-0.003, 0.003), y + rng.uniform(-0.003, 0.003), yaw + np.radians(rng.uniform(-2, 2)))
        poses["ketchup_1"] = KETCHUP_POSE; poses["basket_1"] = (BASKET_XY[0], BASKET_XY[1], 0.0)
        robot_q = self.scene.home_q + rng.uniform(-0.005, 0.005, 7)
        return poses, robot_q, rng

    def _dest(self, name): return G_BASKET if name == "G" else P_REGION

    def run_layout(self, layout: Layout, k: int) -> list[dict]:
        poses, robot_q, rng = self.perturb(layout, k)
        chk = self.scene.set_layout(poses, robot_q=robot_q)
        if not chk.ok:
            rec = {"layout_id": layout.layout_id, "k": k, "invalid": True, "message": chk.message}; self.w_plans.write(rec); return [rec]
        snap = self.scene.snapshot(); s0 = self.scene.world_state(); triples0 = state_to_pose_triples(s0, self.scene)
        base_xy = self.scene.base_pos[:2]; T = layout.target
        # ex-ante features and rollouts for the three plans
        feats = {"direct": phi_cheap(triples0, T, "G", base_xy, self.sweep, self.hand_bottom)}
        R0 = self.prim.rollout(s0, T, G_BASKET, seed=k).d(); Rwall = R0["wall"]
        self.w_feat.write({"layout_id": layout.layout_id, "k": k, "kind": "initial_direct", "obj": T, "dest": "G", "plan": "direct", "phi_cheap": feats["direct"], "phi_full": phi_full(feats["direct"], R0)})
        roll = {"layout_id": layout.layout_id, "k": k, "R": {"direct": {"initial": R0}}}
        for j, plan in ((0, "prep_o1"), (1, "prep_o2")):
            O = layout.neighbors[j]
            fp = phi_cheap(triples0, O, "P", base_xy, self.sweep, self.hand_bottom); Rp = self.prim.rollout(s0, O, P_REGION, seed=k).d()
            nominal = self.prim.nominal_state(s0, O, P_REGION); tn = state_to_pose_triples(nominal, self.scene)
            fn = phi_cheap(tn, T, "G", base_xy, self.sweep, self.hand_bottom); Rn = self.prim.rollout(nominal, T, G_BASKET, seed=k).d()
            Rwall += Rp["wall"] + Rn["wall"]
            self.w_feat.write({"layout_id": layout.layout_id, "k": k, "kind": "initial_prep", "obj": O, "dest": "P", "plan": plan, "phi_cheap": fp, "phi_full": phi_full(fp, Rp)})
            self.w_feat.write({"layout_id": layout.layout_id, "k": k, "kind": "nominal_target", "obj": T, "dest": "G", "plan": plan, "phi_cheap": fn, "phi_full": phi_full(fn, Rn)})
            roll["R"][plan] = {"prep": Rp, "nominal_target": Rn}
        roll["R_wall_total"] = Rwall; self.w_roll.write(roll)
        # branches
        out = []
        for plan, prep_idx in PLANS:
            self.scene.restore(snap)
            calls = [(layout.neighbors[j], "P") for j in prep_idx] + [(T, "G")]
            recs, ok, steps, sim_s, pw, viol = [], True, 0, 0.0, 0.0, False
            for ci, (obj, dn) in enumerate(calls):
                call_id = f"{layout.layout_id}-{k}-{plan}-{ci}"
                if ci > 0:  # actual post-preparation features for the diagnostic
                    ta = state_to_pose_triples(self.scene.world_state(), self.scene)
                    fa = phi_cheap(ta, obj, dn, base_xy, self.sweep, self.hand_bottom)
                    self.w_feat.write({"layout_id": layout.layout_id, "k": k, "kind": "actual_target", "obj": obj, "dest": dn, "plan": plan, "phi_cheap": fa, "phi_full": phi_full(fa, {})})
                rec = self.prim.execute(obj, self._dest(dn), call_id, rng)
                d = rec.d(); d.update({"layout_id": layout.layout_id, "k": k, "plan": plan, "call_index": ci}); self.w_calls.write(d); recs.append(rec)
                steps += rec.control_steps; sim_s += rec.sim_seconds; pw += rec.plan_wall
                viol = viol or any(v > self.prim.p.side_effect_tol for v in rec.side_effects.values()) or bool(rec.toppled) or bool(rec.off_table)
                if not rec.success: ok = False; break
            prec = {"layout_id": layout.layout_id, "parent_id": layout.parent_id, "variant": layout.variant, "role_set": layout.role_set, "band": layout.band, "clearance": layout.clearance,
                    "k": k, "plan": plan, "success": bool(ok and not viol), "raw_success": bool(ok), "n_calls_attempted": len(recs), "calls": [r.call_id for r in recs],
                    "sim_seconds": sim_s, "control_steps": steps, "plan_wall": pw, "side_effect_violation": viol,
                    "native_success": recs[-1].native_success if recs else None,
                    "prep_success": (recs[0].success if prep_idx else None), "target_attempted": len(recs) == len(calls),
                    "target_success": (recs[-1].success if len(recs) == len(calls) else None), "failure_stage": (None if ok else recs[-1].failure_stage)}
            self.w_plans.write(prec); out.append(prec)
        return out

    def close(self):
        for w in (self.w_calls, self.w_plans, self.w_roll, self.w_feat): w.close()
        self.scene.close()
```

```python
# pilot/scripts/run_dev_gate.py
"""Development gate: 6 layouts (2 blocked, 1 tight, 1 near, 2 free) x 3 plans x 3 perturbations + role-swap executor validation."""
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot import bootstrap; bootstrap.setup(os.environ.get("PILOT_GPU", "1"))
from cap_pilot.harness import Harness
from cap_pilot.layouts import generate, save, Layout
from cap_pilot.primitive import P_REGION, G_BASKET
import numpy as np

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default="../outputs/pilot/dev_gate"); ap.add_argument("--seed", type=int, default=100)
    ap.add_argument("--perturbations", type=int, default=3); a = ap.parse_args()
    h = Harness(a.out, video_every=4)
    lays = generate({"blocked": 2, "tight": 1, "near": 1, "free": 2}, "standard", a.seed, h.sweep, h.hand_bottom)
    lays = [l for l in lays if l.variant == "A"]           # the gate uses six parents' A variants
    save(lays, os.path.join(a.out, "layouts.json"))
    for l in lays:
        for k in range(a.perturbations):
            recs = h.run_layout(l, k); print(l.layout_id, k, [(r.get("plan"), r.get("success")) for r in recs], flush=True)
    # role-swapped executor validation: M(soup, G) and M(cheese, P) on three swap layouts x 3 perturbations
    swaps = [l for l in generate({"near": 2, "free": 1}, "swap", a.seed + 1, h.sweep, h.hand_bottom) if l.variant == "A"]
    save(swaps, os.path.join(a.out, "swap_validation_layouts.json"))
    for l in swaps:
        for k in range(a.perturbations):
            poses, rq, rng = h.perturb(l, k); assert h.scene.set_layout(poses, robot_q=rq).ok
            snap = h.scene.snapshot()
            r1 = h.prim.execute("alphabet_soup_1", G_BASKET, f"{l.layout_id}-{k}-swapval-soupG", rng); d = r1.d(); d.update({"layout_id": l.layout_id, "k": k, "plan": "swapval", "call_index": 0}); h.w_calls.write(d)
            h.scene.restore(snap)
            r2 = h.prim.execute("cream_cheese_1", P_REGION, f"{l.layout_id}-{k}-swapval-cheeseP", rng); d = r2.d(); d.update({"layout_id": l.layout_id, "k": k, "plan": "swapval", "call_index": 0}); h.w_calls.write(d)
            print("swapval", l.layout_id, k, r1.success, r1.failure_stage, r2.success, r2.failure_stage, flush=True)
    h.close()

if __name__ == "__main__": main()
```

- [x] **Step 4: Run the slow test, expect PASS; then run the gate: `PILOT_SLOW=1 pilot/run.sh python scripts/run_dev_gate.py`**

### Task 11: Gate analysis and predeclaration

**Files:**
- Create: `pilot/cap_pilot/gate_report.py`, `pilot/scripts/analyze_gate.py`, `docs/capability-transfer-pilot-predeclaration.md` (written from the numbers)

**Interfaces:**
- Produces: `gate_tables(out_dir) -> dict` with keys `primitive_reliability` (per obj x dest success rate, n), `band_direct_success`, `R_agreement` (per stage: R verdict vs executed outcome contingency, and execution-stage failures after a positive verdict), `failure_stage_distribution`, `failed_direct_cost` (mean control steps of failed direct calls by stage), `plan_success_by_band`, `outcome_variance` (per layout, number of plans whose 3 perturbations disagree), `disagreement_layouts` (layouts where the best plan differs between direct and any prep); `write_markdown(tables, path)`.

- [x] **Step 1: Failing pure test on synthetic JSONL** (three synthetic plan/call records asserting `failure_stage_distribution` counts and `R_agreement` shape)

```python
# pilot/tests/test_gate_report.py
import json
from cap_pilot.gate_report import gate_tables
def test_gate_tables_on_synthetic(tmp_path):
    calls = [{"call_id": "a", "obj": "cream_cheese_1", "dest": "G", "success": True, "failure_stage": None, "control_steps": 200, "rollout": {"all_ok": True, "grasp_ok": True, "transport_ok": True, "return_ok": True}, "plan": "direct", "layout_id": "L1", "k": 0},
             {"call_id": "b", "obj": "cream_cheese_1", "dest": "G", "success": False, "failure_stage": "grasp_exec", "control_steps": 90, "rollout": {"all_ok": True, "grasp_ok": True, "transport_ok": True, "return_ok": True}, "plan": "direct", "layout_id": "L2", "k": 0}]
    plans = [{"layout_id": "L1", "k": 0, "plan": "direct", "success": True, "band": "free", "sim_seconds": 10, "control_steps": 200},
             {"layout_id": "L2", "k": 0, "plan": "direct", "success": False, "band": "blocked", "sim_seconds": 4.5, "control_steps": 90}]
    (tmp_path / "calls.jsonl").write_text("\n".join(json.dumps(c) for c in calls)); (tmp_path / "plans.jsonl").write_text("\n".join(json.dumps(p) for p in plans))
    t = gate_tables(str(tmp_path))
    assert t["failure_stage_distribution"]["grasp_exec"] == 1
    assert t["R_agreement"]["positive_verdict_exec_failures"] == 1 and t["band_direct_success"]["blocked"]["rate"] == 0.0
```

- [x] **Step 2: Implement `gate_report.py` with pandas group-bys producing exactly those keys; `analyze_gate.py` prints the markdown and saves `gate_report.md` in the run directory.**
- [x] **Step 3: Run the analysis on the real gate output; write `docs/capability-transfer-pilot-predeclaration.md` with: decision claim vs R, reactive informativeness, minimum disagreement layouts, band shares for the splits, lambda set, frozen budgets/tolerances (copied from `executor.json`), executor version hash (sha256 of `primitive.py` + `planner.py` + `collision.py` + `executor.json`).**

### Task 12: Methods, transfer screen, analysis, report

**Files:**
- Create: `pilot/cap_pilot/methods.py`, `pilot/cap_pilot/report.py`, `pilot/scripts/run_transfer.py`, `pilot/scripts/analyze.py`, `pilot/tests/test_methods.py`

**Interfaces:**
- `load_run(out_dir) -> Run` (pandas frames `calls, plans, rollouts, features`, joined by `layout_id, k, plan`).
- `build_call_table(run, feature_set: "cheap"|"full") -> DataFrame` rows = attempted calls with `phi` columns, `success`, `cost_sim_s`, `parent_id`, `call_type in {direct_target, relocation, post_prep_target}`.
- `fit_C(table, train_parents, val_parents, feature_set) -> CModel` with `.predict_p(phi_rows)`, `.predict_cost(phi_rows)`; `fit_Q(run, train_parents, val_parents, with_indicator=True) -> QModel`.
- `decide(scores: dict[plan -> (p, cost)], lam) -> plan` (argmax p - lam*cost; ties -> direct).
- `evaluate_method(run, method_name, chooser, test_parents, lambdas) -> DataFrame` with per lambda: realised success mean, realised cost mean, n_disagree_vs_direct, unnecessary preparations, choices.
- Methods: `direct_only`, `cheap_rule(val_parents)`, `rollout_rule`, `optimistic_reactive`, `Q`, `C_cheap`, `C_full`.
- Metrics: `brier_by_call_type(C, table, test_parents)`, `effect_prediction(run, C)` (Pearson/Spearman of predicted p_j - p_D vs realised paired difference, plus full-plan Brier), `nominal_vs_actual(run, C)`, `coverage(run, C, train_parents)`, `learning_curve(run, sizes=(4,12,24))`, `compositional(run)`.
- `report.write(run, results, path)` renders the Section 8 table, Section 10 decision table, and appendix tables.

- [x] **Step 1: Failing pure tests on synthetic frames**

```python
# pilot/tests/test_methods.py
import numpy as np, pandas as pd
from cap_pilot.methods import decide, optimistic_reactive_from_pairs, EX_ANTE_COLUMNS, OUTCOME_COLUMNS
def test_decide_prefers_higher_utility_and_ties_to_direct():
    assert decide({"direct": (0.8, 10), "prep_o1": (0.9, 20)}, lam=0.0) == "prep_o1"
    assert decide({"direct": (0.8, 10), "prep_o1": (0.9, 20)}, lam=0.02) == "direct"
    assert decide({"direct": (0.5, 10), "prep_o1": (0.5, 10)}, lam=0.0) == "direct"
def test_decisions_use_only_ex_ante_columns():
    assert not set(EX_ANTE_COLUMNS) & set(OUTCOME_COLUMNS)
def test_optimistic_reactive():
    plans = pd.DataFrame([
        {"layout_id": "L", "k": 0, "plan": "direct", "success": False, "sim_seconds": 5.0},
        {"layout_id": "L", "k": 0, "plan": "prep_o1", "success": True, "sim_seconds": 14.0},
        {"layout_id": "L", "k": 0, "plan": "prep_o2", "success": False, "sim_seconds": 9.0}])
    r = optimistic_reactive_from_pairs(plans)
    assert r.iloc[0]["success"] == True and r.iloc[0]["sim_seconds"] == 19.0
```

- [x] **Step 2: Implement `methods.py` and `report.py`; `run_transfer.py` generates 48 standard parents with the predeclared band shares + 8 swap parents, saves `layouts.json` and `splits.json`, shards layouts across `--workers` processes (each a `Harness` with its own out sub-dir), then merges JSONL files. `analyze.py` runs all methods and writes `report.md` plus `results.json`.**
- [x] **Step 3: Run tests, then the transfer screen, then the analysis. Fill the Section 10 decision table in `report.md` with the observed rows.**

## Self-review notes

- Spec coverage: scene facts and runtime (Tasks 1, 3), geometry (2), primitive stages/budgets/R (7), planner (6), layouts/stratification/pairing/swap (8), perturbations (10), features/nominal (9), harness records (10), gate and predeclaration (11), methods/metrics/report/transfer (12). Videos: `video_every` is plumbed in Task 10 but frame capture is only wired when `video is not None`; Task 10 Step 3 must add `if self.video_every: frames.append(self.scene.render())` inside `Primitive._move` via an optional callback `on_step` set by the harness, and encode with `imageio.mimwrite(path, frames, fps=5)` per plan record.
- Type consistency: `Dest.name` is `"G"`/`"P"` and is what `CallRecord.dest` stores; features take the same strings. `WorldState.poses` values are `(pos, quat_wxyz)` numpy arrays everywhere; `Layout.poses` values are `(x, y, yaw)` triples; `state_to_pose_triples` converts between them.
- Placeholders: none intended; `_exec_path` length accounting and the `vel` expression in `execute` are flagged for cleanup in Task 7 Step 5.
