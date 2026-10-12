"""Bench plan Task 2: the LIBERO-Pro task catalogue, the instruction lexicon and the scene-config factory (spec 2026-10-11 §5.1, §8)."""
import json, os, pytest

SUITES = ("libero_object", "libero_object_swap", "libero_object_task")
BODIES = {"alphabet_soup_1", "bbq_sauce_1", "butter_1", "chocolate_pudding_1", "cream_cheese_1", "ketchup_1", "milk_1", "orange_juice_1",
          "salad_dressing_1", "tomato_sauce_1"}


@pytest.fixture(scope="module")
def cat():
    from cap_pilot.bench import libero_pro as LP
    return LP.Catalogue.load(SUITES)


def test_lexicon_is_the_ten_libero_grocery_names():
    from cap_pilot.bench import libero_pro as LP
    assert len(LP.LEXICON) == 10 and {body for body, _prompt in LP.LEXICON.values()} == BODIES
    assert LP.LEXICON["cream cheese"] == ("cream_cheese_1", "cream cheese box")        # SCENE1 / SCENE2 prompts are kept where they exist
    assert LP.BOX_LIKE == frozenset({"cream_cheese_1", "butter_1", "chocolate_pudding_1"})


def test_parse_instruction_accepts_both_phrasings_and_rejects_the_rest():
    from cap_pilot.bench import libero_pro as LP
    assert LP.parse_instruction("Pick the cream cheese and place it in the basket") == "cream_cheese_1"
    assert LP.parse_instruction("pick up the bbq sauce and place it in the basket") == "bbq_sauce_1"
    for bad in ("Pick the apple and place it in the basket", "push the plate to the front of the stove", "Pick the milk and place it on the plate"):
        with pytest.raises(LP.InstructionError):
            LP.parse_instruction(bad)


def test_bddl_parser_reads_objects_language_and_a_nested_goal():
    from cap_pilot.bench import libero_pro as LP
    text = """(define (problem x) (:domain robosuite)
      (:language Pick the milk and place it in the basket)
      (:regions (a (:target floor)))
      (:objects
        milk_1 - milk
        basket_1 - basket
      )
      (:init (On milk_1 floor_r) (On basket_1 floor_b))
      (:goal (And (In milk_1 basket_1_contain_region)))
    )"""
    d = LP.parse_bddl(text)
    assert d["objects"] == (("milk_1", "milk"), ("basket_1", "basket")) and d["language"] == "Pick the milk and place it in the basket"
    assert d["goal"] == "(And (In milk_1 basket_1_contain_region))"


def test_catalogue_parses_thirty_tasks_with_init_files_and_targets(cat):
    assert len(cat.tasks) == 30 and all(len(cat.by(suite=s)) == 10 for s in SUITES)
    for t in cat.tasks:
        assert os.path.exists(t.bddl_path) and t.init_path and os.path.exists(t.init_path), t.task_name
        assert t.target in t.objects and "basket_1" in t.objects and len(t.objects) == 7, t.task_name
        assert t.variant == {"libero_object": "base", "libero_object_swap": "swap", "libero_object_task": "task"}[t.suite]
        assert set(t.objects) - {"basket_1"} <= BODIES


def test_swap_keeps_objects_and_target_while_task_changes_the_target(cat):
    base = {t.task_name: t for t in cat.by(suite="libero_object")}
    for t in cat.by(suite="libero_object_swap"):
        assert set(t.objects) == set(base[t.task_name].objects) and t.target == base[t.task_name].target
    for t in cat.by(suite="libero_object_task"):
        assert set(t.objects) == set(base[t.task_name].objects) and t.target != base[t.task_name].target and t.target in t.objects


def test_task_index_is_a_permutation_of_the_suite_positions(cat):
    for s in SUITES:
        idx = [t.task_index for t in cat.by(suite=s)]
        assert sorted(idx) == list(range(10)), (s, idx)


def test_catalogue_hash_is_stable_and_serialisable(cat):
    from cap_pilot.bench import libero_pro as LP
    h = cat.hash()
    assert len(h) == 40 and h == LP.Catalogue.load(SUITES).hash()
    assert json.loads(cat.to_json())[0]["suite"] == "libero_object"


def test_scene_config_factory_shapes(cat):
    from cap_pilot.bench import libero_pro as LP
    t = next(x for x in cat.by(suite="libero_object") if x.target == "alphabet_soup_1")
    cfg = LP.scene_config_for(t, require_specs=False)
    assert cfg.suite == "libero_object" and cfg.task_id == t.task_index and cfg.movable[-1] == "basket_1" and cfg.fixtures == ("basket_1",)
    assert len(cfg.graspable) == 6 and set(cfg.prompts) == set(cfg.graspable) and cfg.box_like <= set(cfg.graspable) and cfg.parking == ()
    assert cfg.graspable == tuple(o for o in t.objects if o != "basket_1")          # the BDDL order fixes the estimation order
    assert cfg.specs_json == LP.SPECS_JSON and cfg.prompts["cream_cheese_1"] == "cream cheese box"


def test_factory_demands_measured_specs(cat, tmp_path):
    from cap_pilot.bench import libero_pro as LP
    t = cat.by(suite="libero_object")[0]
    with pytest.raises(LP.MissingSpecs):
        LP.scene_config_for(t, specs_json=str(tmp_path / "absent.json"))
    partial = tmp_path / "partial.json"
    partial.write_text(json.dumps({"basket_1": {"half_xy": [0.08, 0.085], "height": 0.14}}))
    with pytest.raises(LP.MissingSpecs) as e:
        LP.scene_config_for(t, specs_json=str(partial))
    assert t.target in str(e.value)


def test_measured_specs_cover_all_eleven_bodies_once_task_3_has_run():
    from cap_pilot.bench import libero_pro as LP
    if not os.path.exists(LP.SPECS_JSON):
        pytest.skip("specs not measured yet (bench plan Task 3, needs the simulator)")
    keys = set(json.load(open(LP.SPECS_JSON)))
    assert keys >= BODIES | {"basket_1"}


# ----------------------------------------------------------------------------- Task 4
def test_bench_guard_rejects_truth_keys_in_agent_rows():
    from cap_pilot.bench import libero_pro as LP
    LP.guard_bench_record({"layout_id": "x", "calls": [{"name": "alphabet_soup_1", "conclusion": "ok"}]}, "agent row")
    for key in ("bddl_success", "cf_success", "band", "clearance", "side_effect_violation"):
        with pytest.raises(ValueError):
            LP.guard_bench_record({"layout_id": "x", "nested": [{key: 1}]}, "agent row")


def test_yaw_from_quat_inverts_the_layout_rotation():
    import numpy as np
    from scipy.spatial.transform import Rotation as Rot
    from cap_pilot.bench import libero_pro as LP
    from cap_pilot.scene import rot_to_quat_wxyz
    canonical = rot_to_quat_wxyz(Rot.from_euler("x", np.pi / 2))                # a can standing up, as LIBERO's cans do
    for yaw in (-2.0, -0.3, 0.0, 0.7, 2.9):
        q = rot_to_quat_wxyz(Rot.from_euler("z", yaw) * Rot.from_quat([canonical[1], canonical[2], canonical[3], canonical[0]]))
        assert abs(LP.yaw_from_quat(q, canonical) - yaw) < 1e-6


def test_load_init_states_gives_fifty_distinct_rows(cat):
    import numpy as np
    from cap_pilot.bench import libero_pro as LP
    t = cat.by(suite="libero_object")[0]
    a = LP.load_init_states(t)
    assert a.shape[0] == 50 and len({a[i].tobytes() for i in range(50)}) == 50 and np.isfinite(a).all()


@pytest.mark.slow
def test_initial_states_apply_and_swap_moves_the_target(cat):
    """Base and swap scenes of the alphabet-soup task: the states apply without drift, 50 states give 50 target poses, and in the swap
    variant the target sits where butter sat in the base variant (the two exchanged regions)."""
    import numpy as np
    from cap_pilot import bootstrap; bootstrap.setup()
    from cap_pilot.bench import libero_pro as LP
    base = next(t for t in cat.by(suite="libero_object") if t.target == "alphabet_soup_1")
    swap = next(t for t in cat.by(suite="libero_object_swap") if t.task_name == base.task_name)
    out = {}
    for t in (base, swap):
        cfg = LP.scene_config_for(t, require_specs=os.path.exists(LP.SPECS_JSON))
        s = LP.BenchScene.build(cfg)
        try:
            assert abs(s.table_top) < 0.005 and s.bench_surface_measured["bottoms_spread"] < 0.005, s.bench_surface_measured   # the floor scene
            assert {"agentview", "robot0_eye_in_hand"} <= set(LP.BenchScene.camera_names(s))
            states = LP.load_init_states(t)
            layouts = []
            for i in (0, 1, 2):
                chk = LP.apply_init_state(s, states[i])
                assert chk.ok, (t.suite, i, chk.message)
                layouts.append(LP.layout_from_state(s, t, seed=i + 1, init_index=i, config=cfg))
            # LIBERO's 50 states move only some objects (in this task the target is fixed and three distractors jitter by about a centimetre),
            # so distinctness is asserted over the whole layout, not the target
            def layout_dist(a, b):
                return max(np.linalg.norm(np.subtract(a.poses[n][:2], b.poses[n][:2])) for n in a.poses)
            assert all(layout_dist(layouts[i], layouts[j]) > 1e-3 for i in range(3) for j in range(i))
            assert layouts[0].target == t.target and len(layouts[0].neighbors) == 5 and layouts[0].band in {"blocked", "tight", "near", "free"}
            out[t.variant] = {n: np.array(p[:2]) for n, p in layouts[0].poses.items()}
        finally:
            s.close()
    soup_base, butter_base, soup_swap = out["base"]["alphabet_soup_1"], out["base"]["butter_1"], out["swap"]["alphabet_soup_1"]
    assert np.linalg.norm(soup_swap - butter_base) < np.linalg.norm(soup_swap - soup_base)


# ----------------------------------------------------------------------------- Task 5 (driver, no simulator)
def test_driver_seed_parsing_and_job_construction(cat):
    import importlib
    drv = importlib.import_module("scripts.run_bench_libero")
    assert drv.parse_seeds("1-50") == list(range(1, 51)) and drv.parse_seeds("1-3,7,9-10") == [1, 2, 3, 7, 9, 10]
    with pytest.raises(ValueError):
        drv.parse_seeds("0-3")
    suites = ("libero_object", "libero_object_swap", "libero_object_task")
    jobs = drv.build_jobs(cat, suites, "L", [1, 2, 3])
    assert len(jobs) == 90 and jobs[0]["suite"] == "libero_object" and jobs[3]["suite"] == "libero_object_swap"        # task, then variant, then seed
    assert [j["init_index"] for j in jobs[:3]] == [0, 1, 2] and all(j["init_index"] == j["seed"] - 1 for j in jobs)
    jobs_f = drv.build_jobs(cat, suites, "F", [1, 2, 3])
    assert all(j["init_index"] == 0 for j in jobs_f) and len(jobs_f) == 90
    r1 = drv.build_jobs(cat, suites, "L", [1, 2], order="random", order_seed=3); r2 = drv.build_jobs(cat, suites, "L", [1, 2], order="random", order_seed=3)
    assert r1 == r2 and r1 != drv.build_jobs(cat, suites, "L", [1, 2])
    assert set(drv.BENCH_ARMS) == {"full-noask", "full-ask", "frozen-noask", "frozen-ask", "oneshot-text"} and drv.BENCH_ARMS["full-noask"] == ("B2", False)


def test_layout_neighbours_are_ordered_by_distance_to_the_target():
    import numpy as np
    from cap_pilot.bench import libero_pro as LP
    # a fake scene with three objects on a line: the nearest neighbour comes first
    class FakeInfo:
        canonical_quat = np.array([1.0, 0.0, 0.0, 0.0])
    class FakeScene:
        objects = {n: FakeInfo() for n in ("alphabet_soup_1", "cream_cheese_1", "tomato_sauce_1", "basket_1")}
        _poses = {"alphabet_soup_1": (0.0, 0.0), "cream_cheese_1": (0.3, 0.0), "tomato_sauce_1": (0.1, 0.0), "basket_1": (0.0, 0.3)}
        def object_pose(self, n):
            x, y = self._poses[n]; return np.array([x, y, 0.04]), np.array([1.0, 0.0, 0.0, 0.0])
    from cap_pilot.scenecfg import SceneConfig
    cfg = SceneConfig("fake", 0, ("alphabet_soup_1", "cream_cheese_1", "tomato_sauce_1", "basket_1"), ("basket_1",),
                      {"alphabet_soup_1": "alphabet soup", "cream_cheese_1": "cream cheese box", "tomato_sauce_1": "tomato sauce"}, frozenset({"cream_cheese_1"}), (), None)
    task = LP.BenchTask("libero_object", "base", "fake", "", None, cfg.movable, "Pick the alphabet soup and place it in the basket", "alphabet_soup_1", "", 0)
    lay = LP.layout_from_state(FakeScene(), task, seed=1, init_index=0, config=cfg)
    assert lay.neighbors == ("tomato_sauce_1", "cream_cheese_1") and lay.target == "alphabet_soup_1" and set(lay.poses) == {"alphabet_soup_1", "cream_cheese_1", "tomato_sauce_1"}
    assert "/" not in lay.layout_id and "/" not in lay.parent_id and lay.layout_id.endswith("__s01")                 # ids name files and image tags


def test_plan_choice_keys_pass_the_truth_name_guard():
    """The plan-choice row is agent-visible; its keys must pass the truth-name guard (the first dev smoke died on a key containing 'error')."""
    from cap_pilot.amodal import _guard_names
    _guard_names(["plan_choice", "plan_candidates", "chosen_plan", "choice_fallbacks"], "plan choice")
    with pytest.raises(ValueError):
        _guard_names(["choice_errors"], "plan choice")
    for p in ("pilot/scripts/run_agent.py", "pilot/scripts/run_bench_libero.py"):
        src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), p)).read()
        assert '"choice_errors"' not in src and '"choice_fallbacks"' in src, p
