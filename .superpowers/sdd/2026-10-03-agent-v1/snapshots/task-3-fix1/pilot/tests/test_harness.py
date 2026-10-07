import os
import json, numpy as np, pytest
pytestmark = pytest.mark.slow

def test_branch_stops_after_failed_preparation(tmp_path, monkeypatch):
    from cap_pilot import bootstrap; bootstrap.setup()
    from cap_pilot.harness import Harness
    from cap_pilot.layouts import Layout
    h = Harness(str(tmp_path), video_every=0)
    lay = Layout("tA", "t", "A", "standard", "cream_cheese_1", ("alphabet_soup_1", "tomato_sauce_1"),
                 {"cream_cheese_1": (-0.10, 0.02, 0.3), "alphabet_soup_1": (0.05, -0.12, 0.0), "tomato_sauce_1": (0.08, 0.05, 0.0)}, "free", 0.1, 0)
    real = h.prim.execute
    def fake(obj, dest, call_id, rng, **kw):
        rec = real(obj, dest, call_id, rng, **kw)
        if call_id.endswith("prep_o1-0"):
            rec.success = False; rec.failure_stage = "grasp_exec"
        return rec
    monkeypatch.setattr(h.prim, "execute", fake)
    recs = h.run_layout(lay, 0)
    by = {r["plan"]: r for r in recs}
    assert by["prep_o1"]["success"] is False and by["prep_o1"]["target_attempted"] is False and by["prep_o1"]["target_success"] is None
    assert by["direct"]["success"] is True, by["direct"]
    assert by["prep_o2"]["n_calls_attempted"] == 2 and by["prep_o2"]["success"] is True, by["prep_o2"]
    plans = [json.loads(l) for l in open(tmp_path / "plans.jsonl").read().strip().splitlines()]
    calls = [json.loads(l) for l in open(tmp_path / "calls.jsonl").read().strip().splitlines()]
    rolls = [json.loads(l) for l in open(tmp_path / "rollouts.jsonl").read().strip().splitlines()]
    feats = [json.loads(l) for l in open(tmp_path / "features.jsonl").read().strip().splitlines()]
    assert len(plans) == 3 and len(calls) == 1 + 1 + 2 and len(rolls) == 1
    assert {f["kind"] for f in feats} >= {"initial_direct", "initial_prep", "nominal_target", "actual_target"}
    assert set(rolls[0]["R"]) == {"direct", "prep_o1", "prep_o2"}
    h.close()

def test_perception_noise_is_applied_and_shared_by_first_calls(tmp_path):
    from cap_pilot import bootstrap; bootstrap.setup()
    from cap_pilot.harness import Harness
    from cap_pilot.layouts import Layout
    h = Harness(str(tmp_path), video_every=0, sigma_xy=0.01, sigma_yaw=0.06)
    lay = Layout("uA", "u", "A", "standard", "cream_cheese_1", ("alphabet_soup_1", "tomato_sauce_1"),
                 {"cream_cheese_1": (-0.10, 0.02, 0.3), "alphabet_soup_1": (0.05, -0.12, 0.0), "tomato_sauce_1": (0.08, 0.05, 0.0)}, "free", 0.1, 0)
    h.run_layout(lay, 0)
    calls = [json.loads(l) for l in open(tmp_path / "calls.jsonl").read().strip().splitlines()]
    first = {c["plan"]: c for c in calls if c["call_index"] == 0}
    d = np.array(first["direct"]["plan_poses"]["cream_cheese_1"][0]) - np.array(first["direct"]["pre_poses"]["cream_cheese_1"][0])
    assert 0.0 < np.linalg.norm(d[:2]) < 0.05 and abs(d[2]) < 1e-6
    assert first["direct"]["plan_poses"]["alphabet_soup_1"] == first["prep_o1"]["plan_poses"]["alphabet_soup_1"]   # shared initial estimate
    assert np.allclose(np.concatenate(first["direct"]["plan_poses"]["basket_1"]), np.concatenate(first["direct"]["pre_poses"]["basket_1"]), atol=1e-6)   # fixtures exact
    assert first["direct"]["sigma_xy"] == 0.01
    second = [c for c in calls if c["call_index"] == 1]
    assert second and all(c["plan_poses"] is not None for c in second)
    feats = [json.loads(l) for l in open(tmp_path / "features.jsonl").read().strip().splitlines()]
    assert all(f["sigma_xy"] == 0.01 for f in feats)
    h.close()


def test_perturb_layout_is_deterministic_and_bounded():
    from cap_pilot.harness import perturb_layout
    from cap_pilot.layouts import Layout
    from cap_pilot.scene import HOME_Q
    lay = Layout("uA", "u", "A", "standard", "cream_cheese_1", ("alphabet_soup_1", "tomato_sauce_1"),
                 {"cream_cheese_1": (-0.10, 0.02, 0.3), "alphabet_soup_1": (0.05, -0.12, 0.0), "tomato_sauce_1": (0.08, 0.05, 0.0)}, "free", 0.1, 0)
    p1, q1, _ = perturb_layout(lay, 2, HOME_Q); p2, q2, _ = perturb_layout(lay, 2, HOME_Q); p3, _, _ = perturb_layout(lay, 3, HOME_Q)
    assert p1 == p2 and np.allclose(q1, q2) and p1 != p3
    assert set(p1) == {"cream_cheese_1", "alphabet_soup_1", "tomato_sauce_1", "ketchup_1", "basket_1"}
    assert abs(p1["cream_cheese_1"][0] + 0.10) <= 0.003 and abs(p1["cream_cheese_1"][2] - 0.3) <= np.radians(2.0) and np.abs(q1 - HOME_Q).max() <= 0.005


def _lay():
    from cap_pilot.layouts import Layout
    return Layout("pA", "p", "A", "standard", "cream_cheese_1", ("alphabet_soup_1", "tomato_sauce_1"),
                  {"cream_cheese_1": (-0.10, 0.02, 0.3), "alphabet_soup_1": (0.05, -0.12, 0.0), "tomato_sauce_1": (0.08, 0.05, 0.0)}, "free", 0.1, 0)


class _OffsetEstimator:
    """Fake estimator: truth plus a constant xy offset per object; `fail` lists objects that never resolve."""
    mode = "fake"; W = 800; H = 512; prompts = {}

    def __init__(self, scene, offset=(0.01, -0.005), fail=()):
        from cap_pilot.perception import Sam3Client
        self.scene, self.offset, self.fail, self.client = scene, np.array(offset), set(fail), Sam3Client("http://127.0.0.1:1")

    def estimate_with_fallback(self, names, view="multiview", frames=None):
        from cap_pilot.perception import ObjectEstimate
        out = {}
        for n in names:
            if n in self.fail:
                out[n] = ObjectEstimate(n, view, failed=True, reason="no_mask"); continue
            p = self.scene.object_pose(n)[0]
            out[n] = ObjectEstimate(n, view, center=np.array([p[0] + self.offset[0], p[1] + self.offset[1], p[2] + 0.005]), yaw=0.3, R=np.eye(3),
                                    extent=np.array([0.08, 0.04, 0.02]), n_points=300, scores={"agentview": 0.2, "robot0_eye_in_hand": 0.1},
                                    score_gap={"agentview": 0.1}, mask_px={"agentview": 100, "robot0_eye_in_hand": 50}, merge_mode="union", failed=False)
        return out


def test_harness_uses_estimator_offsets_and_logs_perception(tmp_path):
    from cap_pilot import bootstrap; bootstrap.setup()
    from cap_pilot.harness import Harness
    h = Harness(str(tmp_path), video_every=0, perception=lambda scene: _OffsetEstimator(scene))
    assert h.noisy
    h.run_layout(_lay(), 0)
    calls = [json.loads(l) for l in open(tmp_path / "calls.jsonl").read().strip().splitlines()]
    first = {c["plan"]: c for c in calls if c["call_index"] == 0}
    for n in ("cream_cheese_1", "alphabet_soup_1", "tomato_sauce_1"):
        d = np.array(first["direct"]["plan_poses"][n][0]) - np.array(first["direct"]["pre_poses"][n][0])
        assert np.allclose(d, [0.01, -0.005, 0.0], atol=1e-6), (n, d)                      # xy from the estimate, z from the truth
    assert np.allclose(np.concatenate(first["direct"]["plan_poses"]["basket_1"]), np.concatenate(first["direct"]["pre_poses"]["basket_1"]), atol=1e-6)
    assert first["direct"]["plan_poses"]["alphabet_soup_1"] == first["prep_o1"]["plan_poses"]["alphabet_soup_1"]
    per = [json.loads(l) for l in open(tmp_path / "perception.jsonl").read().strip().splitlines()]
    assert per and per[0]["tag"].endswith("est0") and np.allclose(per[0]["estimates"]["cream_cheese_1"]["err_xy"], [0.01, -0.005], atol=1e-6)
    feats = [json.loads(l) for l in open(tmp_path / "features.jsonl").read().strip().splitlines()]
    assert all("phi_percep" in f and set(f["phi_percep"]) and all(k.startswith("p_") for k in f["phi_percep"]) for f in feats)
    ex = json.load(open(tmp_path / "executor.json"))
    assert ex["perception"]["mode"] == "fake" and ex["perception"]["view"] == "multiview" and ex["sigma_xy"] == 0.0
    h.close()


def test_harness_bias_correction_cancels_a_constant_offset(tmp_path):
    from cap_pilot import bootstrap; bootstrap.setup()
    from cap_pilot.harness import Harness
    bias = {n: [0.01, -0.005] for n in ("cream_cheese_1", "alphabet_soup_1", "tomato_sauce_1")}
    h = Harness(str(tmp_path), video_every=0, perception=lambda scene: _OffsetEstimator(scene), bias_xy=bias)
    h.run_layout(_lay(), 0)
    calls = [json.loads(l) for l in open(tmp_path / "calls.jsonl").read().strip().splitlines()]
    c = [c for c in calls if c["plan"] == "direct" and c["call_index"] == 0][0]
    for n in bias:
        assert np.allclose(c["plan_poses"][n][0], c["pre_poses"][n][0], atol=1e-6), n
    assert json.load(open(tmp_path / "executor.json"))["perception"]["bias_xy"]["cream_cheese_1"] == [0.01, -0.005]
    h.close()


def test_harness_marks_perception_failed_when_initial_estimate_fails(tmp_path):
    from cap_pilot import bootstrap; bootstrap.setup()
    from cap_pilot.harness import Harness
    h = Harness(str(tmp_path), video_every=0, perception=lambda scene: _OffsetEstimator(scene, fail=("cream_cheese_1",)))
    recs = h.run_layout(_lay(), 0)
    assert len(recs) == 3 and all(r["invalid"] and r["perception_failed"] and r["failed_objects"] == ["cream_cheese_1"] for r in recs)
    assert not os.path.exists(tmp_path / "calls.jsonl") or open(tmp_path / "calls.jsonl").read().strip() == ""
    h.close()


def test_harness_refuses_sam3_when_server_is_down(tmp_path):
    from cap_pilot.harness import Harness
    from cap_pilot.perception import PerceptionUnavailable
    with pytest.raises(PerceptionUnavailable):
        Harness(str(tmp_path), video_every=0, perception="sam3", sam3_url="http://127.0.0.1:1")


# ---------------------------------------------------------------------- amodal corrector integration
class _BiasedCloudEstimator:
    """Fake estimator: truth + a constant offset toward +x (the agentview side), with a synthetic visible cloud (top and +x face)."""
    mode = "fake_cloud"

    def __init__(self, scene, offset=(0.012, 0.0)):
        self.scene, self.offset = scene, np.asarray(offset, float)

    def estimate_with_fallback(self, names, view="multiview", frames=None):
        from cap_pilot.perception import ObjectEstimate
        from cap_pilot.layouts import spec
        out = {}
        for n in names:
            p, q = self.scene.object_pose(n); sp = spec(n)
            hx, hy, H = sp.half_xy[0], sp.half_xy[1], sp.height
            c = p + np.array([self.offset[0], self.offset[1], 0.0])
            xs, ys, zs = np.linspace(-hx, hx, 20), np.linspace(-hy, hy, 20), np.linspace(0, H, 20)
            top = [(c[0] + x, c[1] + y, self.scene.table_top + H) for x in xs for y in ys]
            front = [(c[0] + hx, c[1] + y, self.scene.table_top + z) for y in ys for z in zs]
            e = ObjectEstimate(name=n, view=view, center=c.copy(), yaw=0.0, R=np.eye(3), extent=np.array([2 * hx, 2 * hy, H]), n_points=800,
                               scores={"agentview": 0.5, "robot0_eye_in_hand": 0.4}, merge_mode="union", failed=False)
            e.points = np.array(top + front); e.cam_xyz = {"agentview": [0.607, 0.0, 0.96], "robot0_eye_in_hand": [0.05, 0.0, 0.78]}
            out[n] = e
        return out


LAY = ("aA", "a", "A", "standard", "cream_cheese_1", ("alphabet_soup_1", "tomato_sauce_1"),
       {"cream_cheese_1": (-0.10, 0.02, 0.3), "alphabet_soup_1": (0.02, -0.10, 0.0), "tomato_sauce_1": (0.06, 0.06, 0.0)}, "free", 0.1, 0)


def test_corrector_learns_a_constant_offset_from_contacts(tmp_path):
    from cap_pilot import bootstrap; bootstrap.setup()
    from cap_pilot.harness import Harness
    from cap_pilot.layouts import Layout
    from cap_pilot.amodal import AmodalCorrector
    h = Harness(str(tmp_path), perception=_BiasedCloudEstimator, corrector=AmodalCorrector("binned"), contact_close_steps=60)
    h.state_index = 0
    h.run_layout(Layout(*LAY), 0)
    rows = [json.loads(l) for l in open(tmp_path / "learning.jsonl").read().strip().splitlines()]
    used = [r for r in rows if r["used"]]
    assert used, rows
    cans = [r for r in used if r["obj"] != "cream_cheese_1"]
    assert cans and all(r["key"] == ["medium", "low"] for r in cans)
    assert abs(cans[-1]["k_after"] - 0.012 / 0.062) < 0.06, cans[-1]            # the fake cloud's D is the can's diameter
    assert all(abs(r["residual_u"] - r["true_residual_u"]) < 0.0025 for r in used if not r["contact_at_start"]), used
    assert all(r["true_residual_u_pre"] is not None for r in used)
    assert all(r["state_index"] == 0 for r in rows)
    st = json.load(open(tmp_path / "corrector_state.json")); assert st["structure"] == "binned" and "medium|low" in st["obs"]
    ex = json.load(open(tmp_path / "executor.json")); assert ex["corrector"]["structure"] == "binned" and ex["params"]["contact_close_steps"] == 60
    per = [json.loads(l) for l in open(tmp_path / "perception.jsonl").read().strip().splitlines()]
    e = per[0]["estimates"]["alphabet_soup_1"]
    assert e["shape"]["cam"] == "agentview" and e["k_used"] == 0.0 and e["center_raw"] is not None and abs(e["k_true"] - 0.012 / e["shape"]["D"]) < 0.02
    later = [p for p in per if p["tag"].endswith("-1")]
    assert later and any(p["estimates"]["alphabet_soup_1"]["k_used"] > 0.0 for p in later)     # fresh estimates use the updated k
    plans = [json.loads(l) for l in open(tmp_path / "plans.jsonl").read().strip().splitlines()]
    assert all(p["state_index"] == 0 for p in plans)
    h.close()


class _DriftingCloudEstimator(_BiasedCloudEstimator):
    """Like _BiasedCloudEstimator, but the offset changes on every estimate call, so est0 and fresh estimates differ."""

    def __init__(self, scene):
        super().__init__(scene); self.calls = 0

    def estimate_with_fallback(self, names, view="multiview", frames=None):
        self.calls += 1
        self.offset = np.array([0.012 + 0.004 * (self.calls - 1), 0.003 * (self.calls - 1)])
        return super().estimate_with_fallback(names, view, frames)


def test_learning_uses_est0_for_first_calls(tmp_path, monkeypatch):
    """After prep_o1's second call re-estimates every object (with a different offset), prep_o2's first call (planned on est0)
    must be learned against est0's raw estimate of that object, not the fresh one."""
    from cap_pilot import bootstrap; bootstrap.setup()
    import cap_pilot.harness as hz
    from cap_pilot.layouts import Layout
    from cap_pilot.amodal import AmodalCorrector, observation_from_contact as real_obs
    h = hz.Harness(str(tmp_path), perception=_DriftingCloudEstimator, corrector=AmodalCorrector("binned"), contact_close_steps=60)
    raws, keys = [], []
    monkeypatch.setattr(hz, "observation_from_contact", lambda contact, c_raw_xy, points, f, **kw: (raws.append(np.asarray(c_raw_xy, float)[:2].copy()), real_obs(contact, c_raw_xy, points, f, **kw))[1])
    real_learn = h._learn
    def spy(rec, obj, plan, ci):
        before = len(raws); real_learn(rec, obj, plan, ci)
        if len(raws) > before:
            keys.append(((plan, ci, obj), raws[-1]))
    monkeypatch.setattr(h, "_learn", spy)
    h.run_layout(Layout(*LAY), 0)
    per = [json.loads(l) for l in open(tmp_path / "perception.jsonl").read().strip().splitlines()]
    est0 = next(p for p in per if p["tag"].endswith("est0"))["estimates"]
    fresh = next(p for p in per if p["tag"].endswith("prep_o1-1"))["estimates"]
    got = dict(keys)
    assert ("prep_o2", 0, "tomato_sauce_1") in got, list(got)
    c_est0, c_fresh = np.array(est0["tomato_sauce_1"]["center_raw"][:2]), np.array(fresh["tomato_sauce_1"]["center_raw"][:2])
    assert np.linalg.norm(c_est0 - c_fresh) > 0.003                                   # the two estimates really differ
    assert np.allclose(got[("prep_o2", 0, "tomato_sauce_1")], c_est0, atol=1e-9)        # learned against est0
    assert ("prep_o1", 1, "cream_cheese_1") in got and np.allclose(got[("prep_o1", 1, "cream_cheese_1")], np.array(fresh["cream_cheese_1"]["center_raw"][:2]), atol=1e-9)   # fresh for later calls
    h.close()


def test_bias_and_corrector_are_exclusive(tmp_path):
    from cap_pilot import bootstrap; bootstrap.setup()
    from cap_pilot.harness import Harness
    from cap_pilot.amodal import AmodalCorrector
    with pytest.raises(AssertionError):
        Harness(str(tmp_path), perception=_BiasedCloudEstimator, corrector=AmodalCorrector("binned"), bias_xy={"alphabet_soup_1": [0.01, 0.0]})


def test_learning_rows_without_corrector_carry_the_signal(tmp_path):
    from cap_pilot import bootstrap; bootstrap.setup()
    from cap_pilot.harness import Harness
    from cap_pilot.layouts import Layout
    h = Harness(str(tmp_path), perception=_BiasedCloudEstimator, contact_close_steps=60)
    h.run_layout(Layout(*LAY), 0)
    rows = [json.loads(l) for l in open(tmp_path / "learning.jsonl").read().strip().splitlines()]
    assert rows and all(r["reason"] == "no_corrector" and not r["used"] for r in rows)
    assert any(r["residual_u"] is not None and r["true_residual_u"] is not None for r in rows)
    assert not os.path.exists(tmp_path / "corrector_state.json")
    h.close()


def test_intended_object_ignores_fixtures_and_requires_the_target():
    from cap_pilot.harness import intended_object
    assert intended_object("cream_cheese_1", ["cream_cheese_1_main", "living_room_table_col"]) is True
    assert intended_object("cream_cheese_1", ["cream_cheese_1_main", "alphabet_soup_1_main"]) is False
    assert intended_object("alphabet_soup_1", ["tomato_sauce_1_main", None]) is False
    assert intended_object("alphabet_soup_1", [None, None]) is False and intended_object("alphabet_soup_1", ["living_room_table_col"]) is False


def test_harness_estimates_only_the_working_set(tmp_path):
    from cap_pilot import bootstrap; bootstrap.setup()
    from cap_pilot.harness import Harness
    from cap_pilot.layouts import Layout
    from cap_pilot.scenecfg import SCENE2
    h = Harness(str(tmp_path), perception=_BiasedCloudEstimator, contact_close_steps=60, scene="scene2")
    lay = Layout("s2A", "s2", "A", "target:milk_1", "milk_1", ("alphabet_soup_1", "butter_1"),
                 {"milk_1": (-0.05, 0.0, 0.0), "alphabet_soup_1": (0.06, -0.10, 0.0), "butter_1": (0.06, 0.06, 0.3)}, "free", 0.1, 0)
    recs = h.run_layout(lay, 0)
    per = [json.loads(l) for l in open(tmp_path / "perception.jsonl").read().strip().splitlines()]
    assert set(per[0]["estimates"]) == {"milk_1", "alphabet_soup_1", "butter_1"}
    calls = [json.loads(l) for l in open(tmp_path / "calls.jsonl").read().strip().splitlines()]
    c0 = calls[0]; parked = [n for n in SCENE2.graspable if n not in lay.poses]
    assert parked and all(np.allclose(c0["plan_poses"][n][0], c0["pre_poses"][n][0], atol=1e-6) for n in parked)      # parked objects known exactly
    assert set(c0["pre_poses"]) == set(SCENE2.movable)
    assert any(r["success"] for r in recs), recs
    ex = json.load(open(tmp_path / "executor.json")); assert ex["scene"] == "scene2"
    h.close()


def test_harness_builds_the_requested_grounder(tmp_path, monkeypatch):
    """With perception='sam3' the harness builds PoseEstimator(grounder=build_grounder(name, sam3, molmo)) and records it in executor.json."""
    import json
    from cap_pilot import bootstrap; bootstrap.setup()
    import cap_pilot.harness as hz
    built = {}
    monkeypatch.setattr(hz.Sam3Client, "alive", lambda self: True)
    monkeypatch.setattr(hz.MolmoClient, "alive", lambda self: True)

    def fake_build(name, sam3, molmo=None):
        built["args"] = (name, type(sam3).__name__, None if molmo is None else molmo.url)
        from cap_pilot.perception import TextGrounder
        g = TextGrounder(sam3); g.name = name
        return g
    monkeypatch.setattr(hz, "build_grounder", fake_build)
    h = hz.Harness(str(tmp_path), perception="sam3", grounding="point_whole", molmo_url="http://127.0.0.1:8122/v1")
    try:
        assert built["args"] == ("point_whole", "Sam3Client", "http://127.0.0.1:8122/v1") and h.perception.grounder.name == "point_whole"
        assert h.perception.grounder.sam3 is h.perception.client       # ONE Sam3Client feeds both the estimator and the grounder
        ex = json.load(open(tmp_path / "executor.json"))
        assert ex["perception"]["grounding"] == "point_whole" and ex["perception"]["molmo"] == "http://127.0.0.1:8122/v1"
    finally:
        h.close()


def test_harness_text_grounding_needs_no_molmo(tmp_path, monkeypatch):
    import json
    from cap_pilot import bootstrap; bootstrap.setup()
    import cap_pilot.harness as hz
    monkeypatch.setattr(hz.Sam3Client, "alive", lambda self: True)
    monkeypatch.setattr(hz.MolmoClient, "alive", lambda self: (_ for _ in ()).throw(AssertionError("Molmo must not be contacted for text grounding")))
    h = hz.Harness(str(tmp_path), perception="sam3")
    try:
        ex = json.load(open(tmp_path / "executor.json"))
        assert h.perception.grounder.name == "text" and ex["perception"]["grounding"] == "text" and ex["perception"]["molmo"] is None
    finally:
        h.close()


def test_harness_rejects_an_unknown_grounding_before_building_the_scene(tmp_path, monkeypatch):
    """A misspelt grounding name fails at once: no Scene is built and nothing is written (with perception=None it would otherwise pass unnoticed)."""
    from cap_pilot import bootstrap; bootstrap.setup()
    import cap_pilot.harness as hz

    def no_scene(*a, **k):
        raise RuntimeError("scene built")
    monkeypatch.setattr(hz, "Scene", no_scene)
    with pytest.raises(AssertionError, match="unknown grounding 'laser'"):
        hz.Harness(str(tmp_path / "out"), grounding="laser")
    assert not (tmp_path / "out").exists()


def test_harness_point_grounding_fails_fast_when_molmo_down(tmp_path, monkeypatch):
    from cap_pilot import bootstrap; bootstrap.setup()
    import cap_pilot.harness as hz
    from cap_pilot.perception import PerceptionUnavailable
    monkeypatch.setattr(hz.Sam3Client, "alive", lambda self: True)
    monkeypatch.setattr(hz.MolmoClient, "alive", lambda self: False)
    with pytest.raises(PerceptionUnavailable):
        hz.Harness(str(tmp_path), perception="sam3", grounding="point_whole")
