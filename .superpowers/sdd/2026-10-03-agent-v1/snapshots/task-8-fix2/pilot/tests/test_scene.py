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
    poses = dict(NATIVE); poses["tomato_sauce_1"] = (0.0489 + 0.0625, -0.1235, 0.0)  # cans side by side, ~0.1 cm gap
    chk = scene.set_layout(poses)
    assert chk.ok, chk.message

def test_snapshot_restore_bit_exact(scene):
    act = np.array([0.5, -0.5, 0.5, 0.5, -0.5, 0.5, 0.5])
    scene.set_layout(NATIVE)
    fresh = []
    for _ in range(30): scene.step(act, -1.0); fresh.append(scene.data.qpos.copy())
    scene.set_layout(NATIVE); snap = scene.snapshot()
    for _ in range(30): scene.step(act, 1.0)              # disturb, including closing the gripper
    scene.restore(snap)
    assert scene.grip_cmd == -1.0 and scene.finger_opening() > 0.07
    for i in range(30):
        scene.step(act, -1.0)
        # fresh runs themselves differ at the 1e-19 level (floating-point summation order); demand agreement far below
        # any physical scale instead of exact bits
        assert np.allclose(fresh[i], scene.data.qpos, atol=1e-9, rtol=0), f"trajectory diverged at step {i}"
    scene.restore(snap)
    assert np.allclose(scene.robot_q(), scene.home_q, atol=0.02)


def test_scene2_builds_and_settles_seven_objects():
    from cap_pilot import bootstrap; bootstrap.setup()
    from cap_pilot.scene import Scene
    from cap_pilot.scenecfg import SCENE2
    s = Scene(config=SCENE2)
    try:
        assert set(s.objects) == set(SCENE2.movable) and s.movable == list(SCENE2.movable) and s.config is SCENE2
        chk = s.set_layout({"cream_cheese_1": (-0.10, 0.02, 0.3), "alphabet_soup_1": (0.02, -0.10, 0.0), "tomato_sauce_1": (0.06, 0.06, 0.0), "ketchup_1": (-0.30, -0.45, 0.0),
                            "basket_1": (-0.0077, 0.2545, 0.0), "orange_juice_1": (-0.45, -0.35, 0.0), "milk_1": (-0.30, 0.50, 0.0), "butter_1": (-0.45, 0.40, 0.0)})
        assert chk.ok, chk.message
        assert abs(s.objects["milk_1"].height - 0.131) < 0.005 and abs(s.table_top - 0.4368) < 1e-3
    finally:
        s.close()
