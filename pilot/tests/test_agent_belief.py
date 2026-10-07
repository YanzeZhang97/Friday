# pilot/tests/test_agent_belief.py
import numpy as np, pytest
from cap_pilot.agent.belief import (Candidate, ObjectBelief, SceneBelief, Witness, extent_flags, ordered_extent, shape_bin, STATUSES,
                                    ENV_EXTENT_INITIAL_M, GRIPPER_OPENING_M)
from cap_pilot.amodal import _guard_names


def _w(img, cam="agentview", routine="GroundHome"):
    return Witness(image_id=img, routine=routine, camera=cam)


def _ob():
    return ObjectBelief(name="tomato_sauce_1", prompt="tomato sauce")


def test_shape_bin_edges():
    assert shape_bin(0.25) == "flat" and shape_bin(0.6) == "medium" and shape_bin(1.3) == "medium" and shape_bin(2.0) == "tall" and shape_bin(5.0) == "tall"


def test_ordered_extent_puts_the_vertical_side_last():
    assert ordered_extent([0.05, 0.20, 0.07], np.eye(3)) == [0.20, 0.05, 0.07]                 # box axes = world axes: the third side is vertical
    assert ordered_extent([0.12, 0.07, 0.06], np.eye(3)[:, [2, 0, 1]]) == [0.07, 0.06, 0.12]   # the first axis is the vertical one (a standing can)
    assert ordered_extent([0.05, 0.20, 0.07]) == [0.20, 0.05, 0.07]                             # R None: already [hx, hy, hz], hx and hy put in order


def test_add_candidate_dedups_within_agree_m():
    ob = _ob()
    a = ob.add_candidate([0.0, 0.0, 0.5], [0.1, 0.06, 0.06], None, 1.3, "agentview")
    b = ob.add_candidate([0.02, 0.0, 0.5], [0.1, 0.06, 0.06], None, 1.3, "robot0_eye_in_hand")   # 2 cm away: the same body
    c = ob.add_candidate([0.05, 0.0, 0.5], [0.1, 0.06, 0.06], None, 1.3, "robot0_eye_in_hand")   # 5 cm: another body
    assert a is b and c is not a and len(ob.candidates) == 2
    assert a.extent == [0.1, 0.06, 0.06]


def test_status_absent_on_no_candidates():
    ob = _ob()
    assert ob.update_status() == "absent" and ob.leader() == (None, 0, 0) and ob.cands_for_marking() == []


def test_status_rule_two_supporters_no_runner_up_is_confirmed():
    ob = _ob()
    a = ob.add_candidate([0, 0, 0.5], None, None, None, "agentview")
    ob.vote("s0:agentview", a.id, _w("s0:agentview"))
    assert ob.update_status() == "unverified"
    ob.vote("s0:robot0_eye_in_hand", a.id, _w("s0:robot0_eye_in_hand", "robot0_eye_in_hand"))
    assert ob.update_status() == "confirmed" and ob.leader()[1] == 2


def test_status_rule_two_against_four_is_contested():
    ob = _ob()
    ket = ob.add_candidate([-0.3, -0.42, 0.5], None, None, None, "agentview")
    can = ob.add_candidate([0.025, -0.1, 0.5], None, None, None, "agentview")
    for img in ("s0:agentview", "v:A-S"):
        ob.vote(img, ket.id, _w(img))
    for img in ("s0:robot0_eye_in_hand", "v:A-S2", "v:A-C", "v:A-C2"):
        ob.vote(img, can.id, _w(img))
    assert ob.update_status() == "contested"
    lead, s1, s2 = ob.leader()
    assert lead is can and (s1, s2) == (4, 2)


def test_one_image_one_vote_recast_moves_not_adds():
    ob = _ob()
    a = ob.add_candidate([0, 0, 0.5], None, None, None, "agentview"); b = ob.add_candidate([0.1, 0, 0.5], None, None, None, "agentview")
    ob.vote("s0:agentview", a.id, _w("s0:agentview"))
    ob.vote("s0:agentview", b.id, _w("s0:agentview", routine="VerifyMarked"))     # the same image re-cast
    assert ob.support() == {b.id: 1} and sum(ob.support().values()) == 1


def test_human_confirms_and_refutes():
    ob = _ob()
    a = ob.add_candidate([0, 0, 0.5], None, None, None, "agentview"); b = ob.add_candidate([0.1, 0, 0.5], None, None, None, "agentview")
    ob.vote("s0:agentview", a.id, _w("s0:agentview")); ob.vote("s0:robot0_eye_in_hand", b.id, _w("s0:robot0_eye_in_hand"))
    assert ob.update_status() == "contested"
    ob.refuted.append(a.id)
    assert ob.update_status() == "unverified" and ob.leader()[0] is b
    ob.human = b.id
    assert ob.update_status() == "confirmed"


def test_human_pick_leads_without_votes():
    ob = _ob()
    voted = ob.add_candidate([0.3, 0.3, 0.5], None, None, None, "agentview"); picked = ob.add_candidate([0, 0, 0.5], None, None, None, "agentview")
    for img in ("s0:agentview", "s0:robot0_eye_in_hand"):
        ob.vote(img, voted.id, _w(img))
    ob.human = picked.id                                                            # the task giver chose the candidate no image voted for
    assert ob.leader() == (picked, 0, 2) and ob.update_status() == "confirmed"
    ob.refuted.append(picked.id)                                                    # a refuted pick no longer leads
    assert ob.leader()[0] is voted and ob.update_status() == "confirmed"


def test_flagged_leader_is_contested_even_with_two_supporters():
    ob = _ob()
    a = ob.add_candidate([0, 0, 0.5], [0.26, 0.09, 0.05], None, 1.0, "agentview")
    a.flags = {"ratio": True, "any": True}
    for img in ("s0:agentview", "s0:robot0_eye_in_hand"):
        ob.vote(img, a.id, _w(img))
    assert ob.update_status() == "contested"


def test_extent_flags():
    big = Candidate("c1", [0, 0, 0.5], [0.26, 0.09, 0.05], None, 1.0, "medium", "agentview")             # hx 0.26, hy 0.09, hz 0.05
    small = Candidate("c2", [0.01, 0, 0.5], [0.12, 0.06, 0.05], None, 1.3, "medium", "robot0_eye_in_hand")
    f = extent_flags(big, small, env_p90=ENV_EXTENT_INITIAL_M / 2, grasp_target=True, cam_xyz=[0.6, 0, 1.0])
    assert f["ratio"] is True and f["environment"] is True and f["gripper"] is True and f["any"] is True
    f2 = extent_flags(small, big, env_p90=ENV_EXTENT_INITIAL_M / 2, grasp_target=True, cam_xyz=[0.6, 0, 1.0])
    assert f2["ratio"] is True and f2["gripper"] is False and f2["environment"] is False                  # the ratio is symmetric (spec 3.2 a)
    can = Candidate("c5", [0, 0, 0.5], [0.07, 0.065, 0.12], None, 1.8, "medium", "agentview")             # a standing can: hy below the opening
    assert extent_flags(can, None, ENV_EXTENT_INITIAL_M / 2, True, [0.6, 0, 1.0])["gripper"] is False and GRIPPER_OPENING_M == 0.08
    # a cloud of two blobs 10 cm apart: the cluster check fires; one blob does not
    rng = np.random.default_rng(0)
    blob = rng.normal(scale=0.004, size=(200, 3))
    two = Candidate("c3", [0.05, 0, 0.5], [0.15, 0.03, 0.03], None, 1.0, "medium", "agentview", points=np.vstack([blob, blob + [0.10, 0, 0]]))
    one = Candidate("c4", [0.0, 0, 0.5], [0.03, 0.03, 0.03], None, 1.0, "medium", "agentview", points=blob)
    assert extent_flags(two, None, None, False, [0.6, 0, 1.0])["clusters"] is True
    assert extent_flags(one, None, None, False, [0.6, 0, 1.0])["clusters"] is False


def test_duplicate_claims_mark_both_contested():
    sb = SceneBelief("scene1", "s0")
    for name, xy in (("tomato_sauce_1", [0.0, 0.0]), ("ketchup_1", [0.01, 0.0]), ("alphabet_soup_1", [0.3, 0.0])):
        ob = ObjectBelief(name, name.replace("_1", "").replace("_", " ")); sb.objects[name] = ob
        c = ob.add_candidate(xy + [0.5], None, None, None, "agentview")
        for img in ("s0:agentview", "s0:robot0_eye_in_hand"):
            ob.vote(img, c.id, _w(img))
        ob.update_status()
    flagged = sb.apply_duplicate_claims(set())
    assert sorted(flagged) == ["ketchup_1", "tomato_sauce_1"]
    assert sb.objects["tomato_sauce_1"].status == "contested" and sb.objects["alphabet_soup_1"].status == "confirmed"


def test_duplicate_claim_clears_when_the_leaders_separate():
    sb = SceneBelief("scene2", "s0")
    a = ObjectBelief("ketchup_1", "ketchup"); b = ObjectBelief("tomato_sauce_1", "tomato sauce"); sb.objects = {"ketchup_1": a, "tomato_sauce_1": b}
    ca = a.add_candidate([0.1, 0.0, 0.5], None, None, None, "agentview"); cb = b.add_candidate([0.1, 0.005, 0.5], None, None, None, "agentview")
    for ob, c in ((a, ca), (b, cb)):
        for img in ("s0:agentview", "s0:robot0_eye_in_hand"):
            ob.vote(img, c.id, _w(img))
    assert sb.apply_duplicate_claims(set()) == ["ketchup_1", "tomato_sauce_1"] and a.status == "contested" and b.status == "contested"
    far = a.add_candidate([0.4, 0.0, 0.5], None, None, None, "agentview")      # VerifyMarked re-casts both of ketchup's votes to another body
    for img in ("s0:agentview", "s0:robot0_eye_in_hand"):
        a.vote(img, far.id, _w(img))
    assert sb.apply_duplicate_claims(set()) == [] and a.d_flag is False and b.d_flag is False
    assert a.status == "confirmed" and b.status == "confirmed"


def test_clearance_bin_from_the_leaders():
    sb = SceneBelief("scene1", "s0")
    def put(name, x):
        ob = ObjectBelief(name, name); sb.objects[name] = ob
        ob.vote("s0:agentview", ob.add_candidate([x, 0.0, 0.45], [0.06, 0.06, 0.10], None, 1.6, "agentview").id, _w("s0:agentview"))
    put("tomato_sauce_1", 0.0)
    assert sb.clearance_bin("tomato_sauce_1") is None                              # no other object has a leader
    put("ketchup_1", 0.10)                                                          # gap 0.10 - (0.06 + 0.06) / 2 = 0.04
    assert sb.clearance_bin("tomato_sauce_1") == "near"
    put("alphabet_soup_1", -0.07)                                                   # gap 0.01: the smallest gap decides
    assert sb.clearance_bin("tomato_sauce_1") == "tight"
    put("cream_cheese_1", 0.05)                                                     # overlapping boxes
    assert sb.clearance_bin("tomato_sauce_1") == "blocked" and sb.clearance_bin("milk_1") is None


def test_to_dict_passes_the_truth_guard_and_drops_points():
    ob = _ob()
    c = ob.add_candidate([0, 0, 0.5], [0.1, 0.06, 0.06], 0.3, 1.3, "agentview", points=np.zeros((5, 3)))
    ob.vote("s0:agentview", c.id, _w("s0:agentview")); ob.update_status()
    d = ob.to_dict()
    _guard_names(d.keys(), "belief"); _guard_names(d["candidates"][0].keys(), "candidate")
    assert "points" not in d["candidates"][0] and d["status"] in STATUSES


def test_add_candidate_keeps_the_image_id_of_its_first_image():
    ob = _ob(); a = ob.add_candidate([0, 0, 0.5], None, None, 1.3, "agentview", image_id="s0:agentview")
    b = ob.add_candidate([0.01, 0, 0.5], None, None, 1.3, "robot0_eye_in_hand", image_id="s0+r:robot0_eye_in_hand")    # the same body: the hit keeps its id (R-44)
    assert a is b and a.image_id == "s0:agentview" and a.to_dict()["image_id"] == "s0:agentview"; _guard_names(a.to_dict().keys(), "candidate")
