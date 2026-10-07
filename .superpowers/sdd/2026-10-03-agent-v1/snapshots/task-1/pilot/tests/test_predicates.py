import numpy as np, pytest
from cap_pilot.predicates import diagnose_from_candidates

def _cand(idx, alive, killers):
    return {"idx": idx, "alive": alive, "killers": killers}

def test_diagnose_pure_logic():
    # one object present in every dead candidate's killer set -> one-step candidate helper
    cands = [_cand(0, False, [("object", "a")]), _cand(1, False, [("object", "a"), ("object", "b")])]
    d = diagnose_from_candidates(cands)
    assert d["situation"] == "candidate_one_step" and d["common_object_killers"] == ["a"]
    # a reach-type killer cannot be removed by relocation
    cands = [_cand(0, False, [("reach", "grasp")]), _cand(1, False, [("object", "a")])]
    d = diagnose_from_candidates(cands)
    assert d["situation"] == "candidate_one_step" and d["common_object_killers"] == ["a"]
    cands = [_cand(0, False, [("reach", "grasp")])]
    assert diagnose_from_candidates(cands)["situation"] == "multi_or_infeasible"
    cands = [_cand(0, True, []), _cand(1, False, [("object", "a")])]
    assert diagnose_from_candidates(cands)["situation"] == "capable"

pytestmark_slow = pytest.mark.slow

@pytest.fixture(scope="module")
def ev():
    from cap_pilot import bootstrap; bootstrap.setup()
    from cap_pilot.scene import Scene
    from cap_pilot.kinematics import Kin
    from cap_pilot.collision import KinematicWorld
    from cap_pilot.planner import Planner
    from cap_pilot.primitive import Primitive, PrimitiveParams
    from cap_pilot.predicates import PredicateEvaluator
    s = Scene(); k = Kin(s.base_pos); w = KinematicWorld(s, k); pl = Planner(k, w); P = Primitive(s, k, w, pl, PrimitiveParams())
    yield s, P, PredicateEvaluator(s, k, P)
    s.close()

FREE = {"cream_cheese_1": (-0.10, 0.02, 0.3), "alphabet_soup_1": (0.05, -0.12, 0.0), "tomato_sauce_1": (0.08, 0.05, 0.0)}

@pytest.mark.slow
def test_free_layout_all_candidates_alive(ev):
    s, P, E = ev; from cap_pilot.primitive import G_BASKET
    assert s.set_layout(FREE).ok
    e = E.evaluate(s.world_state(), "cream_cheese_1", G_BASKET)
    assert e.alive == [0, 1, 2] and e.transport_ok and e.feasible and e.best_margin > 0.02
    assert all(not c.killers for c in e.candidates)

@pytest.mark.slow
def test_can_east_kills_x_closing_candidate_only(ev):
    s, P, E = ev; from cap_pilot.primitive import G_BASKET
    assert s.set_layout({"alphabet_soup_1": (-0.05, -0.05, 0.0), "tomato_sauce_1": (-0.05 + 0.062 + 0.004, -0.05, 0.0), "cream_cheese_1": (0.10, 0.08, 0.0)}).ok
    e = E.evaluate(s.world_state(), "alphabet_soup_1", G_BASKET)
    c0 = e.candidates[0]; c2 = e.candidates[2]
    assert not c0.alive and ("object", "tomato_sauce_1") in c0.killers
    assert c2.alive and e.feasible

@pytest.mark.slow
def test_hemmed_box_needs_two_relocations_but_one_can_is_one_step(ev):
    s, P, E = ev; from cap_pilot.primitive import G_BASKET
    two = {"cream_cheese_1": (-0.10, 0.0, np.pi / 2), "alphabet_soup_1": (-0.10 + 0.052, 0.0, 0.0), "tomato_sauce_1": (-0.10 - 0.052, 0.0, 0.0)}
    assert s.set_layout(two).ok
    d = E.diagnose(s.world_state(), "cream_cheese_1", G_BASKET, ("alphabet_soup_1", "tomato_sauce_1"))
    assert d["situation"] == "multi_or_infeasible", d
    one = {"cream_cheese_1": (-0.10, 0.0, np.pi / 2), "alphabet_soup_1": (-0.10 + 0.052, 0.0, 0.0), "tomato_sauce_1": (0.10, -0.15, 0.0)}
    assert s.set_layout(one).ok
    d = E.diagnose(s.world_state(), "cream_cheese_1", G_BASKET, ("alphabet_soup_1", "tomato_sauce_1"))
    assert d["situation"] == "one_step" and d["helpers"] == ["alphabet_soup_1"], d

@pytest.mark.slow
def test_evaluator_agrees_with_rollout_on_three_layouts(ev):
    s, P, E = ev; from cap_pilot.primitive import G_BASKET, P_REGION
    for lay in (FREE, {"cream_cheese_1": (-0.10, 0.0, np.pi / 2), "alphabet_soup_1": (-0.10 + 0.052, 0.0, 0.0), "tomato_sauce_1": (0.10, -0.15, 0.0)}):
        assert s.set_layout(lay).ok
        st = s.world_state()
        for obj, dest in (("cream_cheese_1", G_BASKET), ("alphabet_soup_1", P_REGION), ("tomato_sauce_1", P_REGION)):
            r = P.rollout(st, obj, dest, seed=0)
            e = E.evaluate(st, obj, dest)
            assert e.feasible == r.all_ok, (obj, dest.name, e.alive, e.transport_ok, r.detail)
