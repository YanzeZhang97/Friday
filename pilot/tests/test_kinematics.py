import numpy as np, pytest
pytestmark = pytest.mark.slow

def test_fk_matches_mujoco_and_ik_roundtrip():
    from cap_pilot import bootstrap; bootstrap.setup()
    from cap_pilot.scene import Scene
    from cap_pilot.kinematics import Kin
    s = Scene(); k = Kin(s.base_pos)
    p_mj, q_mj = s.hand_pose(); p_pk, q_pk = k.fk_hand(s.robot_q())
    assert np.linalg.norm(p_mj - p_pk) < 0.002
    assert abs(abs(np.dot(q_mj, q_pk)) - 1) < 1e-3
    tcp = np.array([0.0, -0.1, s.table_top + 0.04]); hq = k.hand_quat_topdown(0.3)
    r = k.ik_tcp(tcp, hq)
    assert r.ok and np.linalg.norm(k.fk_tcp(r.q) - tcp) < 0.005
    r2 = k.ik_tcp(tcp + np.array([0, 0, 0.01]), hq, prev=r.q)
    assert r2.ok and np.linalg.norm(r2.q - r.q) < 0.3
    s.close()
