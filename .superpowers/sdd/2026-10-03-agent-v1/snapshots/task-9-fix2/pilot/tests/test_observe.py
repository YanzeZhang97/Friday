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
    from cap_pilot.observe import camera_pose, FAMILY, ORDER, TIER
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
    assert ORDER == ("A-S", "A-S2", "A-C", "A-C2", "S180", "S90", "S-90", "S0", "C180", "C0", "Ctop") and [v.name for v in FAMILY] == list(ORDER[4:])
    assert TIER["A-S"] == TIER["A-S2"] == "S" and TIER["A-C"] == TIER["A-C2"] == "C" and all(TIER[v.name] == v.tier for v in FAMILY)


def test_horizontal_dir_and_degenerate_camera():
    from cap_pilot.observe import horizontal_dir
    assert np.allclose(horizontal_dir(np.array([0.6, 0.0, 0.96]), np.array([-0.1, 0.0, 0.47])), [-1.0, 0.0, 0.0])
    with pytest.raises(ValueError):
        horizontal_dir(np.array([0.0, 0.0, 2.0]), np.array([0.0, 0.0, 0.47]))


def test_candidate_views_look_at_the_midpoint_from_the_robot_side_perpendicular_to_the_line():
    from cap_pilot.observe import candidate_views, AGREE_M, camera_pose, FAMILY
    u = np.array([-1.0, 0.0, 0.0])
    cands = [{"center": [-0.10, -0.05], "source": "a"}, {"center": [-0.10, 0.07], "source": "b"}, {"center": [-0.09, -0.04], "source": "c"}]
    views = candidate_views(cands, u)
    assert [v["name"] for v in views] == ["A-S", "A-S2", "A-C", "A-C2"] and all(v["same_as"] is None for v in views)
    a, b = views[0], views[1]; m = np.array([-0.10, 0.01])
    assert np.allclose(a["c1"][:2], [-0.10, -0.05]) and np.allclose(a["c2"][:2], [-0.10, 0.07])   # the two farthest apart
    assert abs(a["cam_pos"][1] - m[1]) < 1e-9 and a["cam_pos"][0] < m[0]                          # perpendicular to the (y-aligned) line, on the robot's side (-x)
    assert abs(np.linalg.norm(a["cam_pos"][:2] - m) - 0.35 * np.cos(np.radians(55))) < 1e-9
    f = _fwd(a["cam_quat"]); d = np.array([m[0], m[1], 0.47]) - a["cam_pos"]
    assert np.allclose(f, d / np.linalg.norm(d))
    assert abs(b["cam_pos"][1] - m[1]) < 1e-9 and b["cam_pos"][0] > m[0]                          # the mirrored side: the other perpendicular direction (+x, the agentview's side)
    assert abs(np.linalg.norm(b["cam_pos"][:2] - m) - 0.35 * np.cos(np.radians(55))) < 1e-9
    f = _fwd(b["cam_quat"]); d = np.array([m[0], m[1], 0.47]) - b["cam_pos"]
    assert np.allclose(f, d / np.linalg.norm(d))
    assert abs(np.linalg.norm(views[2]["cam_pos"] - np.array([m[0], m[1], 0.47])) - 0.22) < 1e-9 and views[2]["cam_pos"][0] < m[0]     # A-C: 0.22 m, robot's side
    assert abs(np.linalg.norm(views[3]["cam_pos"] - np.array([m[0], m[1], 0.47])) - 0.22) < 1e-9 and views[3]["cam_pos"][0] > m[0]     # A-C2: 0.22 m, mirrored side
    one = candidate_views([{"center": [-0.10, 0.0], "source": "a"}], u)
    assert [v["name"] for v in one] == ["A-S", "A-S2", "A-C", "A-C2"]
    assert [v["same_as"] for v in one] == ["S180", "S0", "C180", "C0"] and one[0]["cam_pos"][0] < -0.10 < one[1]["cam_pos"][0]
    fam = {v.name: v for v in FAMILY}; c = np.array([-0.10, 0.0, 0.47])
    for v in one:                                                                                  # each is the family view `same_as` names, pose for pose
        p, q = camera_pose(c, u, fam[v["same_as"]])
        assert np.allclose(v["cam_pos"], p) and np.allclose(v["cam_quat"], q)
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
    # C180 (0.22 m, 60 deg, from the robot's side). Its first accepted configuration is the roll +90 one (the joint limits exclude 0 and +-45): the hand sits 0.05 m
    # to the +y side of the viewing line and the open fingers lie along its y axis; finger 1's pad is at (-0.101, +0.05, +0.088) from c.
    # A phantom ketchup bottle (14.6 cm tall) planted at that finger in the planning state blocks the view, while the true state (bottle elsewhere) does not
    spec = next(v for v in FAMILY if v.name == "C180")
    pos, q = camera_pose(c, u, spec)
    fake = dict(truth); fake["ketchup_1"] = (np.array([c[0] - 0.10, c[1] + 0.05, truth["ketchup_1"][0][2]]), truth["ketchup_1"][1])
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
    s.restore(s.snapshot())                    # right after step() the kinematics cache is one step stale and the solver warmstart one solve behind; restore() refreshes both, and the baseline is taken from there
    before = s.snapshot(); q_before = s.data.qpos[s.jadr].copy()
    home_a = capture(s, "agentview", seg=False); home_w = capture(s, "robot0_eye_in_hand", seg=False)
    q = s.home_q.copy(); q[3] += 0.4; q[5] -= 0.4
    with PosedWristCapture(s) as pw:
        f1 = pw.capture(q); f2 = pw.capture(q, scale=2)
        assert f1.name == "robot0_eye_in_hand" and f1.rgb.shape == (512, 800, 3) and f2.rgb.shape == (1024, 1600, 3)
        assert np.abs(f1.rgb.astype(int) - home_w.rgb.astype(int)).mean() > 1.0            # a different arm pose, a different image
        assert np.allclose(s.data.qpos[s.jadr], q)
    after = s.snapshot()
    assert np.array_equal(before.phys, after.phys) and np.array_equal(s.data.qpos[s.jadr], q_before)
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
