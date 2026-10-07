import numpy as np, pytest
from cap_pilot.layouts import (clearance_proxy, band_of, generate, make_splits, WORKSPACE, DEFAULT_GRIPPER,
                               candidate_closing_angles, grasp_tcp_height_above_table, SPECS)

def test_touching_layout_is_blocked_band():
    poses = {"cream_cheese_1": (-0.10, 0.0, 0.0), "alphabet_soup_1": (-0.10, 0.0213 + 0.031 + 0.005, 0.0), "tomato_sauce_1": (0.10, -0.15, 0.0)}
    c, per = clearance_proxy("cream_cheese_1", poses, DEFAULT_GRIPPER)
    assert c < 0.0 and band_of(c) == "blocked" and len(per) == 3

def test_free_layout():
    poses = {"cream_cheese_1": (-0.10, 0.0, 0.0), "alphabet_soup_1": (0.10, -0.12, 0.0), "tomato_sauce_1": (0.05, 0.08, 0.0)}
    c, _ = clearance_proxy("cream_cheese_1", poses, DEFAULT_GRIPPER)
    assert band_of(c) == "free"

def test_cylinder_alternative_closing_axis_rescues_clearance():
    # a can due north of the soup can: closing along y is blocked, closing along x is clear
    poses = {"alphabet_soup_1": (0.0, -0.05, 0.0), "tomato_sauce_1": (0.0, -0.05 + 0.062 + 0.004, 0.0), "cream_cheese_1": (0.10, 0.08, 0.0)}
    c, per = clearance_proxy("alphabet_soup_1", poses, DEFAULT_GRIPPER)
    fingers = [p["finger"] for p in per]
    assert min(fingers) < 0 < max(fingers) and c > 0

def test_candidates_mirror_primitive():
    assert len(candidate_closing_angles("cream_cheese_1", (0.0, 0.0, 0.3))) == 3
    assert len(candidate_closing_angles("alphabet_soup_1", (0.0, 0.0, 0.0))) == 4
    ang, tcp = candidate_closing_angles("cream_cheese_1", (0.1, 0.2, 0.3))[0]
    assert abs(ang - (0.3 + np.pi / 2)) < 1e-9 and np.allclose(tcp, [0.1, 0.2])

def test_grasp_height_rule_matches_measured_cases():
    g = DEFAULT_GRIPPER
    assert abs(grasp_tcp_height_above_table(0.076, False, g) - 0.051) < 1e-6      # can: hand 6 mm above the top
    assert abs(grasp_tcp_height_above_table(0.018, True, g) - 0.014) < 1e-6       # flat box: pad centre 4 mm below the top

def test_generate_is_deterministic_and_valid():
    a = generate({"blocked": 1, "tight": 1, "near": 1, "free": 1}, "standard", 7, DEFAULT_GRIPPER)
    b = generate({"blocked": 1, "tight": 1, "near": 1, "free": 1}, "standard", 7, DEFAULT_GRIPPER)
    assert [l.to_dict() for l in a] == [l.to_dict() for l in b] and len(a) == 8
    for l in a:
        for n in (l.target, *l.neighbors):
            x, y, _ = l.poses[n]
            assert WORKSPACE[0] <= x <= WORKSPACE[1] and WORKSPACE[2] <= y <= WORKSPACE[3]
    assert {l.band for l in a if l.variant == "A"} == {"blocked", "tight", "near", "free"}
    pairs = {l.parent_id for l in a}
    assert len(pairs) == 4 and all(sum(1 for l in a if l.parent_id == p) == 2 for p in pairs)

def test_role_swap_generation():
    sw = generate({"near": 1}, "swap", 3, DEFAULT_GRIPPER)
    assert sw[0].target == "alphabet_soup_1" and set(sw[0].neighbors) == {"cream_cheese_1", "tomato_sauce_1"}

def test_splits_hold_out_parents():
    sp = make_splits([f"p{i}" for i in range(48)], 24, 8, 16, seed=1)
    assert len(sp["train"]) == 24 and not set(sp["train"]) & set(sp["test"]) and len(set().union(*sp.values())) == 48

def test_finger_sweep_ignores_neighbours_below_the_fingertips():
    # soup target: fingertips are ~4.2 cm above the table; a flat cheese box (1.8 cm) under the sweep is irrelevant
    from cap_pilot.layouts import make_splits_stratified
    poses = {"alphabet_soup_1": (0.0, -0.05, 0.0), "cream_cheese_1": (0.0, 0.01, 0.0), "tomato_sauce_1": (0.12, 0.08, 0.0)}
    c, per = clearance_proxy("alphabet_soup_1", poses, DEFAULT_GRIPPER)
    assert c > 0.0, per
    # a can along the box's closing axis blocks every offset candidate of a cheese target (fingertips 0.5 cm up)
    poses2 = {"cream_cheese_1": (0.0, -0.05, np.pi / 2), "alphabet_soup_1": (0.052, -0.05, 0.0), "tomato_sauce_1": (0.12, 0.08, 0.0)}
    c2, _ = clearance_proxy("cream_cheese_1", poses2, DEFAULT_GRIPPER)
    assert c2 < 0.0

def test_stratified_splits_keep_band_shares():
    from cap_pilot.layouts import make_splits_stratified
    by_band = {"blocked": [f"b{i}" for i in range(20)], "tight": [f"t{i}" for i in range(10)], "near": [f"n{i}" for i in range(9)], "free": [f"f{i}" for i in range(9)]}
    sp = make_splits_stratified(by_band, (24, 8, 16), seed=3)
    assert (len(sp["train"]), len(sp["val"]), len(sp["test"])) == (24, 8, 16)
    assert not (set(sp["train"]) & set(sp["test"])) and not (set(sp["val"]) & set(sp["test"])) and not (set(sp["train"]) & set(sp["val"]))
    for split, n in (("train", 24), ("val", 8), ("test", 16)):
        counts = {b: sum(1 for p in sp[split] if p[0] == b[0]) for b in by_band}
        assert all(counts[b] >= 1 for b in by_band), (split, counts)
        assert abs(counts["blocked"] / n - 20 / 48) < 0.1, (split, counts)
    sp2 = make_splits_stratified(by_band, (24, 8, 16), seed=3)
    assert sp == sp2


# ---------------------------------------------------------------------- configurable scene (cross-object sub-project)
def test_scene1_full_poses_unchanged():
    from cap_pilot.layouts import full_poses, KETCHUP_POSE, BASKET_XY
    from cap_pilot.scenecfg import SCENE1
    lay = {"cream_cheese_1": (-0.1, 0.0, 0.0), "alphabet_soup_1": (0.05, -0.1, 0.0), "tomato_sauce_1": (0.08, 0.05, 0.0)}
    old = full_poses(lay); new = full_poses(lay, SCENE1)
    assert old == new and new["ketchup_1"] == KETCHUP_POSE and new["basket_1"] == (BASKET_XY[0], BASKET_XY[1], 0.0)


def test_scene2_parks_the_non_working_objects_in_name_order():
    from cap_pilot.layouts import full_poses, load_specs
    from cap_pilot.scenecfg import SCENE2
    load_specs(SCENE2)
    lay = {"milk_1": (-0.05, 0.0, 0.0), "alphabet_soup_1": (0.05, -0.1, 0.0), "butter_1": (0.08, 0.05, 0.3)}
    p = full_poses(lay, SCENE2)
    parked = [n for n in SCENE2.graspable if n not in lay]
    assert parked == ["cream_cheese_1", "tomato_sauce_1", "ketchup_1", "orange_juice_1"]
    assert [p[n][:2] for n in parked] == [SCENE2.parking[i] for i in range(4)] and p["basket_1"][:2] == (-0.0077, 0.2545)


def test_generate_targets_scene2_is_valid_and_stratified():
    from cap_pilot.layouts import generate_targets, load_specs, WORKSPACE, valid, DEFAULT_GRIPPER, full_poses
    from cap_pilot.scenecfg import SCENE2
    load_specs(SCENE2)
    lays = generate_targets(SCENE2, ["milk_1", "butter_1"], {"tight": 1, "free": 1}, 5, DEFAULT_GRIPPER)
    assert len(lays) == 8 and {l.target for l in lays} == {"milk_1", "butter_1"} and all(l.role_set == f"target:{l.target}" for l in lays)
    for l in lays:
        assert len(set(l.neighbors)) == 2 and l.target not in l.neighbors and set(l.poses) == {l.target, *l.neighbors}
        for n in l.poses:
            x, y, _ = l.poses[n]; assert WORKSPACE[0] <= x <= WORKSPACE[1] and WORKSPACE[2] <= y <= WORKSPACE[3]
        assert valid(full_poses(l.poses, SCENE2), SCENE2, working=set(l.poses))
    assert [l.band for l in lays if l.variant == "A"] == ["tight", "free", "tight", "free"]
    again = generate_targets(SCENE2, ["milk_1", "butter_1"], {"tight": 1, "free": 1}, 5, DEFAULT_GRIPPER)
    assert [l.to_dict() for l in again] == [l.to_dict() for l in lays]


def test_parked_objects_are_fixtures_in_features():
    from cap_pilot.layouts import full_poses, load_specs, DEFAULT_GRIPPER
    from cap_pilot.features import phi_cheap
    from cap_pilot.scenecfg import SCENE2
    load_specs(SCENE2)
    lay = {"milk_1": (-0.05, 0.0, 0.0), "alphabet_soup_1": (0.05, -0.1, 0.0), "butter_1": (0.08, 0.05, 0.3)}
    p = full_poses(lay, SCENE2)
    exclude = set(SCENE2.fixtures) | {n for n in SCENE2.graspable if n not in lay}
    f = phi_cheap(p, "milk_1", "G", (-0.51, 0.0), DEFAULT_GRIPPER, exclude=exclude, config=SCENE2)
    assert f["n_neighbors_10cm"] <= 2 and f["nearest_neighbor_dist"] < 0.15
    f_all = phi_cheap(p, "milk_1", "G", (-0.51, 0.0), DEFAULT_GRIPPER, config=SCENE2)
    assert f_all["n_neighbors_10cm"] == f["n_neighbors_10cm"] and f_all["nearest_neighbor_dist"] == f["nearest_neighbor_dist"]   # parked objects are far anyway


def test_parking_refuses_to_stack_objects():
    from cap_pilot.layouts import full_poses, load_specs
    from cap_pilot.scenecfg import SceneConfig, SCENE2
    load_specs(SCENE2)
    one_spot = SceneConfig("tiny", 51, SCENE2.movable, SCENE2.fixtures, SCENE2.prompts, SCENE2.box_like, ((-0.30, -0.45),), SCENE2.specs_json)
    with pytest.raises(ValueError):
        full_poses({"milk_1": (-0.05, 0.0, 0.0), "alphabet_soup_1": (0.05, -0.1, 0.0), "butter_1": (0.08, 0.05, 0.3)}, one_spot)
