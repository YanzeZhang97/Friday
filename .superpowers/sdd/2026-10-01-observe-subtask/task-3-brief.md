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

