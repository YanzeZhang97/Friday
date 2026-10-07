import numpy as np, pytest
pytestmark = pytest.mark.slow

def test_plan_around_obstacle_and_cartesian_descent():
    from cap_pilot import bootstrap; bootstrap.setup()
    from cap_pilot.scene import Scene
    from cap_pilot.kinematics import Kin
    from cap_pilot.collision import KinematicWorld, CheckContext
    from cap_pilot.planner import Planner
    s = Scene(); k = Kin(s.base_pos); w = KinematicWorld(s, k); pl = Planner(k, w)
    assert s.set_layout({"cream_cheese_1": (-0.10, 0.05, 0.0), "alphabet_soup_1": (0.05, -0.10, 0.0), "tomato_sauce_1": (0.10, 0.05, 0.0)}).ok
    ctx = CheckContext(poses=s.world_state().poses)
    hq = k.hand_quat_topdown(0.0)
    pre = k.ik_tcp(np.array([0.05, -0.10, s.table_top + 0.20]), hq)
    res = pl.plan(s.home_q, pre.q, ctx, lift_z=s.table_top + 0.28, budget_s=4.0, seed=1)
    assert res.path is not None and np.allclose(res.path[-1], pre.q)
    grasp_z = s.table_top + 0.076 - w.HAND_BOTTOM_ABOVE_TCP + 0.006      # hand body 6 mm above the can top
    ctx_t = CheckContext(poses=s.world_state().poses, target="alphabet_soup_1")
    desc = pl.cartesian_path(np.array([0.05, -0.10, s.table_top + 0.20]), np.array([0.05, -0.10, grasp_z]), hq, pre.q, ctx_t)
    assert desc.path is not None and len(desc.path) >= 12, desc.method
    # 1 cm lower the hand body would press on the can: the target-aware check must still catch penetration
    low = pl.cartesian_path(np.array([0.05, -0.10, grasp_z]), np.array([0.05, -0.10, grasp_z - 0.012]), hq, desc.path[-1], ctx_t)
    assert low.path is None
    # a goal inside the table must be rejected
    bad = k.ik_tcp(np.array([0.05, -0.10, s.table_top - 0.03]), hq)
    assert pl.plan(s.home_q, bad.q, ctx, lift_z=None, budget_s=1.0, seed=1).path is None
    s.close()
