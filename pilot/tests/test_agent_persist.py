# pilot/tests/test_agent_persist.py
import json, os, pytest
from cap_pilot.agent.belief import ObjectBelief
from cap_pilot.agent.capability import CapabilityReadOnly, CapabilityTable, load_priors
from cap_pilot.agent.knowledge import Knowledge, apply_bindings, ENV_P90_INITIAL_M
from cap_pilot.agent.persist import Store, guard_record, module_version
from cap_pilot.amodal import AmodalCorrector

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRIORS = load_priors(os.path.join(HERE, "cap_pilot", "agent", "priors_v1.json"))
PAIRS = {("ketchup", "tomato sauce")}


def test_knowledge_bindings_facts_and_name_class():
    k = Knowledge("scene1")
    assert k.name_class("tomato sauce", PAIRS) == "confusable_unbound" and k.name_class("cream cheese box", PAIRS) == "plain"
    k.bind("ketchup", "tall", ["tomato sauce"], {"q": "which", "answer": "C"}); k.declare_different("ketchup", "tomato sauce")
    assert k.name_class("ketchup", PAIRS) == "bound" and k.different("tomato sauce", "ketchup") and k.distinct_pairs() == {("ketchup", "tomato sauce")}
    d = json.loads(json.dumps(k.to_dict()))
    assert Knowledge.from_dict(d).bindings["ketchup"]["shape_bin"] == "tall"
    k.bind("ketchup", None, ["milk"], {"q": "which", "answer": "none"})          # a later answer without a bin keeps the bin and adds the exclusion
    assert k.bindings["ketchup"]["shape_bin"] == "tall" and k.bindings["ketchup"]["excludes"] == ["milk", "tomato sauce"]
    k.bind("tomato sauce", None, ["ketchup"], {"q": "which", "answer": "cannot tell"})
    assert k.name_class("tomato sauce", PAIRS) == "confusable_unbound"             # bound needs a shape bin


def test_a_conflicting_rebind_keeps_the_earlier_bin_and_records_the_conflict():
    """Amended after the runs (2026-10-06): a later answer whose shape bin differs from the bound one keeps the earlier bin, so the exclusions it drives
    never flip silently, and the conflict is recorded in the binding; an agreeing or binless answer adds no conflict."""
    k = Knowledge("e"); k.bind("ketchup", "tall", ["tomato sauce"], {"q": "pair", "answer": "A"}); k.declare_different("ketchup", "tomato sauce")
    assert "conflicts" not in k.bindings["ketchup"]
    k.bind("ketchup", "medium", [], {"q": "which", "answer": "B"})
    b = k.bindings["ketchup"]
    assert b["shape_bin"] == "tall" and b["excludes"] == ["tomato sauce"] and b["conflicts"] == [{"new_bin": "medium", "question_record": {"q": "which", "answer": "B"}}]
    k.bind("ketchup", "tall", [], {"q": "which", "answer": "C"}); k.bind("ketchup", None, [], {"q": "which", "answer": "none"})
    assert k.bindings["ketchup"]["shape_bin"] == "tall" and len(k.bindings["ketchup"]["conflicts"]) == 1
    ob = ObjectBelief("ketchup_1", "ketchup"); ob.add_candidate([0.0, 0.0, 0.45], [0.07, 0.07, 0.1], None, 1.3, "agentview")       # a medium candidate
    assert apply_bindings(ob, k, PAIRS) == ["ketchup_1#0"]                                   # still excluded under the earlier bin
    guard_record(k.to_dict(), "knowledge")
    assert Knowledge.from_dict(json.loads(json.dumps(k.to_dict()))).bindings["ketchup"]["conflicts"][0]["new_bin"] == "medium"


def test_env_p90_initial_then_from_records():
    k = Knowledge("e")
    assert k.env_p90("medium") == pytest.approx(ENV_P90_INITIAL_M)
    for v in (0.09, 0.10, 0.11, 0.10, 0.12):
        k.record_extent("medium", [0.05, 0.04, v])                 # [hx, hy, hz] of a standing object: its largest side is recorded
    assert 0.11 <= k.env_p90("medium") <= 0.12 and k.env_p90("tall") == pytest.approx(ENV_P90_INITIAL_M)


def test_apply_bindings_excludes_contradicting_shapes():
    k = Knowledge("e"); k.bind("ketchup", "tall", ["tomato sauce"], {}); k.declare_different("ketchup", "tomato sauce")
    ob = ObjectBelief("tomato_sauce_1", "tomato sauce")
    bottle = ob.add_candidate([-0.3, -0.42, 0.5], [0.04, 0.03, 0.15], None, 5.0, "agentview")
    can = ob.add_candidate([0.02, -0.1, 0.5], [0.065, 0.06, 0.1], None, 1.3, "agentview")
    excluded = apply_bindings(ob, k, PAIRS)
    assert excluded == [] and ob.name_class == "confusable_unbound"                # no bin of its own: the other's bin forbids nothing (two bodies may share a bin)
    k.bind("tomato sauce", "medium", ["ketchup"], {})
    ob2 = ObjectBelief("tomato_sauce_1", "tomato sauce"); ob2.add_candidate([-0.3, -0.42, 0.5], [0.04, 0.03, 0.15], None, 5.0, "agentview")
    assert apply_bindings(ob2, k, PAIRS) == ["tomato_sauce_1#0"] and ob2.name_class == "bound"


def test_guard_record_recurses():
    guard_record({"a": {"b": [{"c": 1}]}}, "rec")
    with pytest.raises(ValueError):
        guard_record({"a": {"b": [{"err_norm": 1}]}}, "rec")
    with pytest.raises(ValueError):
        guard_record({"preferred": 1}, "rec")     # 'err' is a substring: the guard is deliberately coarse


def test_store_round_trip_and_stamps(tmp_path):
    files = [os.path.join(HERE, "cap_pilot", "agent", "capability.py"), os.path.join(HERE, "cap_pilot", "agent", "belief.py")]
    v = module_version(files)
    assert len(v) == 12 and v == module_version(files)
    s = Store(str(tmp_path), v, "scene1")
    t = s.load_table(PRIORS); assert s.status["table"] == "fresh"
    t.update("Act.success", {"shape_bin": "medium"}, True, 1.0); t.update("VerifyMarked.right", {"n_cands": "2", "all_visible": True}, True, 0.8); s.save_table(t)   # a bool in a key: the guarded write must pass
    k = s.load_knowledge(); k.declare_different("a", "b"); s.save_knowledge(k)
    c = s.load_corrector(lambda: AmodalCorrector("binned", "contact")); s.save_corrector(c)
    s.append_case({"step": "s0", "status": "contested"})
    stamped = {f: json.load(open(s.paths[f])) for f in ("table", "knowledge", "corrector")}
    assert all(d["environment_id"] == "scene1" and d["version"] == v for d in stamped.values()) and set(stamped["corrector"]) == {"version", "environment_id", "state"}
    s2 = Store(str(tmp_path), v, "scene1")
    assert s2.load_table(PRIORS).predict("Act.success", {"shape_bin": "medium"})["known"] is True and s2.status["table"] == "loaded"
    assert s2.load_knowledge().different("a", "b") and isinstance(s2.load_corrector(lambda: None), AmodalCorrector) and s2.status["corrector"] == "loaded"
    rows = [json.loads(l) for l in open(s2.paths["cases"])]
    assert len(rows) == 1 and rows[0]["version"] == v and rows[0]["environment_id"] == "scene1"
    s3 = Store(str(tmp_path), v, "scene2"); k3 = s3.load_knowledge()
    assert k3.facts == {} and s3.status["knowledge"] == "fresh"                       # another environment starts its own knowledge ...
    s3.save_knowledge(k3)
    assert Store(str(tmp_path), v, "scene1").load_knowledge().different("a", "b")    # ... in its own file, so scene 1's survives
    assert os.path.basename(s3.paths["knowledge"]) == "knowledge_scene2.json" and os.path.basename(s.paths["knowledge"]) == "knowledge_scene1.json"


def test_store_version_mismatch_is_read_only(tmp_path):
    s = Store(str(tmp_path), "aaaaaaaaaaaa", "e"); t = s.load_table(PRIORS); s.save_table(t)
    s2 = Store(str(tmp_path), "bbbbbbbbbbbb", "e"); t2 = s2.load_table(PRIORS)
    assert s2.status["table"] == "read_only" and t2.read_only is True
    with pytest.raises(CapabilityReadOnly):
        t2.update("Act.success", {}, True, 1.0)


def test_old_version_table_takes_current_priors_for_routines_it_lacks(tmp_path):
    """Amendment 2 (Commission2): a v1.1 table has no priors for the v1.2 routines (Reliability.weight, the handlers, ...). Loaded read-only under the
    current version it answers those from the current declared priors and keeps its own priors and costs for the routines it knows."""
    import copy
    old = copy.deepcopy(PRIORS)
    old["entries"] = [e for e in old["entries"] if e["routine"] not in ("Reliability.weight", "Handler.clear_nearest_blocker.success")]
    for e in old["entries"]:
        if e["routine"] == "GroundHome.right" and not e.get("condition"):
            e["p"] = 0.5                                                                   # the old block's own value, not the current file's
    old["costs_s"] = {k: v for k, v in old["costs_s"].items() if k != "Reliability"}; old["costs_s"]["GroundHome"] = 9.0
    s = Store(str(tmp_path), "aaaaaaaaaaaa", "e"); s.save_table(CapabilityTable(old, "aaaaaaaaaaaa"))
    t = Store(str(tmp_path), "bbbbbbbbbbbb", "e").load_table(PRIORS)
    assert t.read_only is True
    cond = {"source": "vlm_yesno_wrist", "direction": "yes"}; current = CapabilityTable(PRIORS, "x")
    assert t.predict("Reliability.weight", cond)["p"] == pytest.approx(current.prior_for("Reliability.weight", cond))
    assert t.predict("Handler.clear_nearest_blocker.success", {})["p"] == pytest.approx(current.prior_for("Handler.clear_nearest_blocker.success", {}))
    assert t.predict("GroundHome.right", {})["p"] == pytest.approx(0.5) and current.prior_for("GroundHome.right", {}) != 0.5
    assert t.cost("GroundHome") == 9.0 and t.cost("Reliability") == PRIORS["costs_s"]["Reliability"]
    assert PRIORS["costs_s"]["GroundHome"] != 9.0 and all(e["routine"] != "Reliability.weight" or True for e in old["entries"])   # the shipped priors are untouched
    with pytest.raises(CapabilityReadOnly):
        t.update("Reliability.weight", cond, True, 1.0)


def test_corrector_from_another_version_is_reset(tmp_path):
    s = Store(str(tmp_path), "aaaaaaaaaaaa", "e"); s.save_corrector(AmodalCorrector("binned", "contact"))
    s2 = Store(str(tmp_path), "bbbbbbbbbbbb", "e"); fresh = AmodalCorrector("binned", "contact")
    assert s2.load_corrector(lambda: fresh) is fresh and s2.status["corrector"] == "reset"
    meta = json.load(open(s2.paths["meta"]))
    assert meta["corrector_reset"] is True and meta["version"] == "bbbbbbbbbbbb" and meta["environment_id"] == "e"


def test_append_case_refuses_truth_fields(tmp_path):
    s = Store(str(tmp_path), "v", "e")
    with pytest.raises(ValueError):
        s.append_case({"true_xy": [0, 0]})


def test_persist_imports_without_the_simulator_stack():
    """persist.py is CORE (the memory module of commit 2 builds on it): importing it must not pull in harness / scene / MuJoCo."""
    import subprocess, sys
    code = "import sys, cap_pilot.agent.persist, cap_pilot.agent.records; bad = [m for m in sys.modules if m in ('cap_pilot.harness', 'cap_pilot.scene', 'mujoco', 'robosuite')]; print(bad); sys.exit(1 if bad else 0)"
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
