import numpy as np, pytest
pytestmark = pytest.mark.slow

@pytest.fixture(scope="module")
def prim():
    from cap_pilot import bootstrap; bootstrap.setup()
    from cap_pilot.scene import Scene
    from cap_pilot.kinematics import Kin
    from cap_pilot.collision import KinematicWorld
    from cap_pilot.planner import Planner
    from cap_pilot.primitive import Primitive, PrimitiveParams
    s = Scene(); k = Kin(s.base_pos); w = KinematicWorld(s, k); pl = Planner(k, w)
    yield s, Primitive(s, k, w, pl, PrimitiveParams())
    s.close()

FREE = {"cream_cheese_1": (-0.10, 0.02, 0.3), "alphabet_soup_1": (0.05, -0.12, 0.0), "tomato_sauce_1": (0.08, 0.05, 0.0)}


@pytest.fixture(scope="module")
def prim2():
    from cap_pilot import bootstrap; bootstrap.setup()
    from cap_pilot.scene import Scene
    from cap_pilot.scenecfg import SCENE2
    from cap_pilot.kinematics import Kin
    from cap_pilot.collision import KinematicWorld
    from cap_pilot.planner import Planner
    from cap_pilot.primitive import Primitive, PrimitiveParams
    s = Scene(config=SCENE2); k = Kin(s.base_pos); w = KinematicWorld(s, k); pl = Planner(k, w)
    yield s, Primitive(s, k, w, pl, PrimitiveParams())
    s.close()

def test_direct_move_to_basket_succeeds(prim):
    s, P = prim; from cap_pilot.primitive import G_BASKET
    assert s.set_layout(FREE).ok
    rec = P.execute("cream_cheese_1", G_BASKET, "t1", np.random.default_rng(0))
    assert rec.success, (rec.failure_stage, rec.stages)
    assert rec.control_steps < 600 and rec.rollout["all_ok"]
    assert np.allclose(s.robot_q(), s.home_q, atol=0.05)

def test_relocation_to_P_succeeds(prim):
    s, P = prim; from cap_pilot.primitive import P_REGION
    assert s.set_layout(FREE).ok
    rec = P.execute("alphabet_soup_1", P_REGION, "t2", np.random.default_rng(0))
    assert rec.success, (rec.failure_stage, rec.stages)
    p, _ = s.object_pose("alphabet_soup_1"); assert np.linalg.norm(p[:2] - P_REGION.center_xy) < 0.06

def test_plan_grasp_skips_blocked_candidate(prim):
    s, P = prim
    # soup target with the sauce can 4 mm east of it: closing along x (candidate 0) sweeps into the can, closing along
    # y (candidate 2) is free -> plan_grasp must move past the first candidate (a flat cheese box would NOT block a can
    # grasp: the fingertips are 4 cm above the table, which is why a can is used as the blocker)
    assert s.set_layout({"alphabet_soup_1": (-0.05, -0.05, 0.0), "tomato_sauce_1": (-0.05 + 0.062 + 0.004, -0.05, 0.0), "cream_cheese_1": (0.10, 0.08, 0.0)}).ok
    gp = P.plan_grasp(s.world_state(), "alphabet_soup_1", s.home_q, seed=0)
    assert gp is not None and gp.cand.idx > 0, (None if gp is None else gp.cand, P._last_fail)
    # all candidates blocked (box target hemmed in along its closing axis): every candidate must have been tried
    assert s.set_layout({"cream_cheese_1": (-0.10, 0.0, np.pi / 2), "alphabet_soup_1": (-0.10 + 0.052, 0.0, 0.0), "tomato_sauce_1": (-0.10 - 0.052, 0.0, 0.0)}).ok
    gp2 = P.plan_grasp(s.world_state(), "cream_cheese_1", s.home_q, seed=0)
    assert gp2 is None
    for cand in P.candidates("cream_cheese_1"):
        assert cand.label in P._last_fail.detail, P._last_fail.detail

def test_rollout_matches_execution_on_free_layout(prim):
    s, P = prim; from cap_pilot.primitive import G_BASKET
    assert s.set_layout(FREE).ok
    r = P.rollout(s.world_state(), "tomato_sauce_1", G_BASKET, seed=0)
    assert r.all_ok and r.wall < 8.0

def test_transport_ik_found_for_awkward_box_yaw(prim):
    """Regression: with the grasp closing angle fixed by the box yaw, the transport target above the basket must be
    solvable (plain IK), not rejected because the velocity-cost solver was seeded from the far-away lift configuration."""
    s, P = prim; from cap_pilot.primitive import G_BASKET
    assert s.set_layout({"cream_cheese_1": (-0.10, 0.02, 2.83), "alphabet_soup_1": (0.05, -0.12, 0.0), "tomato_sauce_1": (0.08, 0.05, 0.0)}).ok
    rec = P.execute("cream_cheese_1", G_BASKET, "t5", np.random.default_rng(0))
    assert rec.success, (rec.failure_stage, [st["detail"][:80] for st in rec.stages])

def test_plan_state_offset_makes_can_grasp_fail(prim):
    """Planning on an estimate shifted 2 cm along the closing axis: the finger lands on the can (slack 0.85 cm)."""
    s, P = prim
    from cap_pilot.primitive import P_REGION
    from cap_pilot.scene import WorldState
    assert s.set_layout(FREE).ok
    true = s.world_state()
    ok = P.execute("alphabet_soup_1", P_REGION, "t6a", np.random.default_rng(0), plan_state=true)
    assert ok.success, (ok.failure_stage, ok.stages)
    assert s.set_layout(FREE).ok
    true = s.world_state()
    poses = dict(true.poses); p, q = poses["alphabet_soup_1"]
    poses["alphabet_soup_1"] = (p + np.array([0.02, 0.0, 0.0]), q)     # candidate 0 closes along x
    rec = P.execute("alphabet_soup_1", P_REGION, "t6b", np.random.default_rng(0), plan_state=WorldState(poses, true.robot_q))
    assert not rec.success and rec.failure_stage in ("grasp_exec", "lift"), (rec.failure_stage, rec.stages)
    assert rec.plan_poses is not None and abs(rec.plan_poses["alphabet_soup_1"][0][0] - rec.pre_poses["alphabet_soup_1"][0][0] - 0.02) < 1e-6


def test_contact_close_recovers_a_known_offset(prim):
    """The probe as a test: plan a can grasp on a state shifted by -8 mm along the closing axis (world x), close with the
    contact ramp, recover the shift from the contact log within 1.5 mm; the executor's outcome checks are untouched."""
    from cap_pilot.primitive import P_REGION
    from cap_pilot.scene import WorldState
    from cap_pilot.amodal import contact_center_xy
    s, P = prim
    assert s.set_layout({"cream_cheese_1": (-0.10, 0.02, 0.3), "alphabet_soup_1": (0.02, -0.10, 0.0), "tomato_sauce_1": (0.06, 0.06, 0.0)}).ok
    st = s.world_state(); est = dict(st.poses); p, q = est["alphabet_soup_1"]; est["alphabet_soup_1"] = (p + np.array([-0.008, 0.0, 0.0]), q)
    old = P.p.contact_close_steps; P.p.contact_close_steps = 60
    try:
        rec = P.execute("alphabet_soup_1", P_REGION, "c1", np.random.default_rng(0), plan_state=WorldState(est, st.robot_q))
    finally:
        P.p.contact_close_steps = old
    assert rec.contact is not None and rec.contact["steps"] == 60 and rec.contact["u_xy"] is not None
    c_xy, u = contact_center_xy(rec.contact)
    assert abs(u[0]) > 0.99, u                                         # candidate 0 closes along world x
    assert abs(float((c_xy - p[:2]) @ u)) < 0.0015, (c_xy, p)           # recovers the true centre along the closing axis
    assert 0.055 < rec.contact["gap_final"] < 0.066 and all(b == "alphabet_soup_1_main" for b in rec.contact["truth_body"])
    assert np.linalg.norm(np.array(rec.contact["truth_xy_at_close"]) - p[:2]) < 0.005     # the can barely moved during the descent
    assert rec.contact["held_after_lift"] is True and rec.success, (rec.failure_stage, rec.stages)


def test_contact_close_then_lift_holds_and_release_opens(prim):
    from cap_pilot.primitive import G_BASKET
    s, P = prim
    assert s.set_layout({"cream_cheese_1": (-0.10, 0.02, 0.3), "alphabet_soup_1": (0.05, -0.12, 0.0), "tomato_sauce_1": (0.08, 0.05, 0.0)}).ok
    old = P.p.contact_close_steps; P.p.contact_close_steps = 60
    try:
        rec = P.execute("cream_cheese_1", G_BASKET, "c2", np.random.default_rng(0))
    finally:
        P.p.contact_close_steps = old
    assert rec.success, (rec.failure_stage, rec.stages)
    assert rec.contact["held_after_lift"] is True and s.finger_opening() > 0.07     # released and open again at the end


def test_default_params_keep_the_binary_close(prim):
    from cap_pilot.primitive import P_REGION
    s, P = prim
    assert P.p.contact_close_steps == 0
    assert s.set_layout({"cream_cheese_1": (-0.10, 0.02, 0.3), "alphabet_soup_1": (0.05, -0.12, 0.0), "tomato_sauce_1": (0.08, 0.05, 0.0)}).ok
    rec = P.execute("alphabet_soup_1", P_REGION, "c3", np.random.default_rng(0))
    assert rec.contact is None and rec.success


def test_tall_objects_grasp_and_transport(prim2):
    from cap_pilot.primitive import G_BASKET, P_REGION
    from cap_pilot.layouts import full_poses, load_specs
    from cap_pilot.scenecfg import SCENE2
    s, P = prim2; load_specs(SCENE2)
    for obj, dest in (("milk_1", G_BASKET), ("ketchup_1", P_REGION), ("butter_1", G_BASKET)):
        lay = {obj: (-0.05, -0.02, 0.2), "alphabet_soup_1": (0.08, -0.12, 0.0), "cream_cheese_1": (0.06, 0.07, 0.0)}
        assert s.set_layout(full_poses(lay, SCENE2)).ok
        old = P.p.contact_close_steps; P.p.contact_close_steps = 60
        try:
            rec = P.execute(obj, dest, f"t-{obj}", np.random.default_rng(0))
        finally:
            P.p.contact_close_steps = old
        assert rec.success, (obj, rec.failure_stage, rec.stages)
        assert rec.contact["held_after_lift"] and rec.contact["gap_final"] > 0.02
