import numpy as np, pytest
pytestmark = pytest.mark.slow

@pytest.fixture(scope="module")
def world():
    from cap_pilot import bootstrap; bootstrap.setup()
    from cap_pilot.scene import Scene
    from cap_pilot.kinematics import Kin
    from cap_pilot.collision import KinematicWorld, CheckContext
    s = Scene(); k = Kin(s.base_pos); w = KinematicWorld(s, k)
    yield s, k, w, CheckContext
    s.close()

def test_home_is_free_and_table_penetration_detected(world):
    s, k, w, Ctx = world
    st = s.world_state(); ctx = Ctx(poses=st.poses)
    assert w.check(s.home_q, ctx).free
    r = k.ik_tcp(np.array([-0.05, 0.0, s.table_top - 0.02]), k.hand_quat_topdown(0.0))
    res = w.check(r.q, ctx)
    assert not res.free and any("table" in a or "table" in b for a, b, _ in res.pairs)

def test_neighbour_in_finger_sweep_detected_and_ignorable(world):
    s, k, w, Ctx = world
    assert s.set_layout({"cream_cheese_1": (-0.10, 0.0, 0.0), "alphabet_soup_1": (-0.10, 0.06, 0.0), "tomato_sauce_1": (0.10, -0.15, 0.0)}).ok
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

def test_measured_gripper_constants(world):
    s, k, w, Ctx = world
    assert 0.005 < w.FINGERTIP_BELOW_PAD < 0.03
    assert 0.015 < w.HAND_BOTTOM_ABOVE_TCP < 0.09   # exact mesh-vertex measurement
    assert 0.08 < w.HAND_HALF_LEN < 0.13 and 0.02 < w.HAND_HALF_W < 0.06
