import numpy as np
from cap_pilot.layouts import DEFAULT_GRIPPER
from cap_pilot.features import phi_cheap, FEATURE_KEYS, phi_full, FULL_KEYS, poses_to_triples

POSES = {"cream_cheese_1": (-0.10, 0.0, 0.0), "alphabet_soup_1": (-0.10, 0.09, 0.0), "tomato_sauce_1": (0.10, -0.15, 0.0),
         "ketchup_1": (-0.30, -0.42, 0.0), "basket_1": (-0.0077, 0.2545, 0.0)}
BASE = np.array([-0.51, 0.0])

def test_feature_vector_keys_and_values():
    f = phi_cheap(POSES, "cream_cheese_1", "G", BASE, DEFAULT_GRIPPER)
    assert list(f) == FEATURE_KEYS
    assert f["dest_is_basket"] == 1.0 and f["n_neighbors_10cm"] == 1.0 and f["obj_h"] == 0.018
    assert abs(f["obj_r"] - 0.41) < 1e-9
    g = phi_cheap(POSES, "alphabet_soup_1", "P", BASE, DEFAULT_GRIPPER)
    assert g["dest_is_basket"] == 0.0 and g["dest_dist"] > 0.3

def test_features_stable_under_subjitter():
    f = phi_cheap(POSES, "cream_cheese_1", "G", BASE, DEFAULT_GRIPPER)
    j = dict(POSES); j["cream_cheese_1"] = (-0.102, 0.002, 0.02)
    g = phi_cheap(j, "cream_cheese_1", "G", BASE, DEFAULT_GRIPPER)
    assert abs(f["best_clr"] - g["best_clr"]) < 0.01

def test_phi_full_appends_rollout_verdicts():
    f = phi_cheap(POSES, "cream_cheese_1", "G", BASE, DEFAULT_GRIPPER)
    full = phi_full(f, {"grasp_ok": True, "transport_ok": True, "return_ok": False, "all_ok": False, "candidate_idx": 2, "wall": 0.3})
    assert list(full) == FULL_KEYS and full["R_return_ok"] == 0.0 and full["R_candidate_idx"] == 2.0
    empty = phi_full(f, {})
    assert empty["R_candidate_idx"] == -1.0 and empty["R_all_ok"] == 0.0

def test_poses_to_triples_recovers_yaw():
    from scipy.spatial.transform import Rotation as Rot
    canon = {"alphabet_soup_1": np.array([1.0, 0, 0, 0])}
    x, y, z, w = (Rot.from_euler("z", 0.7)).as_quat()
    triples = poses_to_triples({"alphabet_soup_1": (np.array([0.1, 0.2, 0.47]), np.array([w, x, y, z]))}, canon)
    assert np.allclose(triples["alphabet_soup_1"], (0.1, 0.2, 0.7))
