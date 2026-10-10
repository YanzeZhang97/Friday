import json, os
import pytest
from cap_pilot import equiv as E


def _write_jsonl(p, rows):
    with open(p, "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")


def _run_dir(root, name, states, started="2026-10-07 07:48:56", version="v", latency=0.1, wall=0.2, updated="t1", extra_meta=None):
    """A synthetic run: one step, one plan, one call and one case per state; states = [(layout_id, k), ...]."""
    d = os.path.join(root, name); os.makedirs(os.path.join(d, "store")); os.makedirs(os.path.join(d, "images"))
    meta = {"scene": "scene1", "arm": "B2", "started": started, "version": version, "code": {"agent/loop.py": version}, "ask_cost": 30.0, "n_states": len(states),
            "plans": ["direct", "prep_o1", "prep_o2"]}
    meta.update(extra_meta or {})
    json.dump(meta, open(os.path.join(d, "meta.json"), "w"))
    json.dump([{"state_index": i, "layout_id": l, "k": k} for i, (l, k) in enumerate(states)], open(os.path.join(d, "order.json"), "w"))
    steps, evals, plans, pevals, calls, cases = [], [], [], [], [], []
    for l, k in states:
        base = {"layout_id": l, "parent_id": l[0], "k": k, "scene": "scene1", "state_index": len(steps), "target_name": "t"}
        cid = f"{l}-{k}-direct-0"
        steps.append({**base, "plan": "direct", "call_id": cid, "actions": [{"routine": "VerifyMarked", "cost_s": 1.2, "result": {"grounding": {"used": "point", "latency_s": latency}},
                                                                            "answers": [{"letter": "A", "latency_s": latency}]}], "time_s": 1.2})
        evals.append({**base, "plan": "direct", "call_id": cid, "band": "near", "call_success": True})
        plans.append({**base, "plan": "direct", "success_agent": True, "time_s": 1.2})
        pevals.append({**base, "plan": "direct", "success": True})
        calls.append({**base, "plan": "direct", "call_id": cid, "plan_wall": wall, "rollout": {"all_ok": True, "wall": wall}, "stages": [{"name": "grasp_exec", "ok": True, "wall": wall}], "sim_seconds": 12.0})
        cases.append({"call_id": cid, "target": "t", "outcome": "failure", "actions": [{"answers": [{"latency_s": latency}]}], "version": version})
        open(os.path.join(d, "images", f"{l}-{k}_t_agentview_verify.png"), "wb").write(b"PNG" + f"{l}{k}".encode())
    _write_jsonl(os.path.join(d, "steps.jsonl"), steps); _write_jsonl(os.path.join(d, "steps.eval.jsonl"), evals)
    _write_jsonl(os.path.join(d, "plans.jsonl"), plans); _write_jsonl(os.path.join(d, "plans.eval.jsonl"), pevals)
    _write_jsonl(os.path.join(d, "calls.eval.jsonl"), calls); _write_jsonl(os.path.join(d, "store", "cases.jsonl"), cases)
    json.dump({"version": version, "n0": 10.0, "entries": [{"key": "Act.success|a=1", "alpha": 9.0, "beta": 1.0, "n": 10.0, "updated": updated}], "priors": {}}, open(os.path.join(d, "store", "capability.json"), "w"))
    json.dump({"version": version, "environment_id": "scene1", "state": {"obs": []}}, open(os.path.join(d, "store", "corrector.json"), "w"))
    json.dump({"version": version, "environment_id": "scene1", "corrector_reset": False}, open(os.path.join(d, "store", "meta.json"), "w"))
    json.dump({"environment_id": "scene1", "bindings": {"ketchup": {"shape_bin": "tall", "created": updated}}, "facts": {}, "extents": {}, "clarified": [], "version": version}, open(os.path.join(d, "store", "knowledge_scene1.json"), "w"))
    return d


STATES = [("l1", 0), ("l2", 1), ("l1", 2)]


def test_strip_removes_only_excluded_paths():
    obj = {"actions": [{"answers": [{"letter": "A", "latency_s": 0.3}], "result": {"grounding": {"used": "point", "latency_s": 0.4}}, "cost_s": 1.2}], "started": "x"}
    out = E.strip(obj, ("actions[].answers[].latency_s", "actions[].result.grounding.latency_s"))
    assert out == {"actions": [{"answers": [{"letter": "A"}], "result": {"grounding": {"used": "point"}}, "cost_s": 1.2}], "started": "x"}
    assert E.strip({"a": {"b": 1}, "c": 2}, ("a.*",)) == {"a": {}, "c": 2}


def test_identical_dirs_report_identical(tmp_path):
    a = _run_dir(tmp_path, "a", STATES); b = _run_dir(tmp_path, "b", STATES)
    rep = E.compare_runs(a, b)
    assert rep.identical and all(not v for v in rep.files.values())


def test_excluded_fields_are_ignored(tmp_path):
    a = _run_dir(tmp_path, "a", STATES); b = _run_dir(tmp_path, "b", STATES, started="2026-10-08 00:00:00", latency=0.9, wall=0.7, updated="t2")
    assert E.compare_runs(a, b).identical


def test_kept_field_difference_is_reported(tmp_path):
    a = _run_dir(tmp_path, "a", STATES); b = _run_dir(tmp_path, "b", STATES)
    rows = [json.loads(l) for l in open(os.path.join(b, "steps.jsonl"))]; rows[1]["actions"][0]["cost_s"] = 9.9
    _write_jsonl(os.path.join(b, "steps.jsonl"), rows)
    rep = E.compare_runs(a, b)
    assert not rep.identical and rep.files["steps.jsonl"] == {".actions[].cost_s": 1}


def test_cross_version_excludes_version_and_code_hashes(tmp_path):
    a = _run_dir(tmp_path, "a", STATES, version="v1"); b = _run_dir(tmp_path, "b", STATES, version="v2")
    assert not E.compare_runs(a, b).identical
    assert E.compare_runs(a, b, cross_version=True).identical


def test_allowed_new_meta_keys(tmp_path):
    a = _run_dir(tmp_path, "a", STATES); b = _run_dir(tmp_path, "b", STATES, extra_meta={"core_version": "abc", "perception_cache": {"mode": "replay"}})
    assert E.compare_runs(a, b).identical
    c = _run_dir(tmp_path, "c", STATES, extra_meta={"surprise": 1})
    rep = E.compare_runs(a, c); assert not rep.identical and ".surprise (missing one side)" in rep.files["meta.json"]


def test_prefix_compares_only_the_prefix_states(tmp_path):
    full = _run_dir(tmp_path, "full", STATES); pre = _run_dir(tmp_path, "pre", STATES[:2])
    rows = [json.loads(l) for l in open(os.path.join(full, "steps.jsonl"))]; rows[2]["time_s"] = 99.0      # a difference in the third state only
    _write_jsonl(os.path.join(full, "steps.jsonl"), rows)
    assert not E.compare_runs(pre, full).identical
    rep = E.compare_runs(pre, full, prefix=True)
    assert rep.identical and any("store files not compared" in n for n in rep.notes)


def test_prefix_fails_closed_when_a_state_is_missing(tmp_path):
    full = _run_dir(tmp_path, "full", STATES[:2]); pre = _run_dir(tmp_path, "pre", STATES)       # the "prefix" run has a state the reference lacks
    rep = E.compare_runs(pre, full, prefix=True)
    assert not rep.identical and any("missing" in k for k in rep.files["order.json"])
    short = _run_dir(tmp_path, "short", STATES[:2])
    rows = [json.loads(l) for l in open(os.path.join(short, "steps.jsonl"))][:1]; _write_jsonl(os.path.join(short, "steps.jsonl"), rows)   # a state without its step row
    assert not E.compare_runs(short, full, prefix=True).identical


def test_images_compared_by_hash(tmp_path):
    a = _run_dir(tmp_path, "a", STATES); b = _run_dir(tmp_path, "b", STATES)
    open(os.path.join(b, "images", "l1-0_t_agentview_verify.png"), "wb").write(b"other")
    rep = E.compare_runs(a, b); assert not rep.identical and rep.files["images"]["differ"] == 1
    assert E.compare_runs(a, b, images=False).identical


def test_prefix_run_with_a_wrong_state_count_is_different(tmp_path):
    full = _run_dir(tmp_path, "full", STATES); pre = _run_dir(tmp_path, "pre", STATES[:2])
    meta = json.load(open(os.path.join(pre, "meta.json"))); meta["n_states"] = 3; json.dump(meta, open(os.path.join(pre, "meta.json"), "w"))   # claims more states than it ran
    rep = E.compare_runs(pre, full, prefix=True)
    assert not rep.identical and any("n_states" in k for k in rep.files["meta.json"])


def test_prefix_fails_closed_on_images(tmp_path):
    full = _run_dir(tmp_path, "full", STATES); pre = _run_dir(tmp_path, "pre", STATES[:2])
    os.remove(os.path.join(pre, "images", "l1-0_t_agentview_verify.png"))                      # one image of a prefix state missing on the prefix side
    rep = E.compare_runs(pre, full, prefix=True)
    assert not rep.identical and rep.files["images"].get("only one side") == 1
    import shutil
    shutil.rmtree(os.path.join(pre, "images"))                                                 # no images directory at all
    assert not E.compare_runs(pre, full, prefix=True).identical
    pre2 = _run_dir(tmp_path, "pre2", STATES[:2])
    open(os.path.join(full, "images", "prep_o1_l1-2_t_agentview_verify.png"), "wb").write(b"later state")   # a later state's branch image on the reference only
    assert E.compare_runs(pre2, full, prefix=True).identical
    open(os.path.join(full, "images", "prep_o1_l2-1_t_agentview_verify.png"), "wb").write(b"prefix state")  # a prefix state's branch image the prefix run lacks
    assert not E.compare_runs(pre2, full, prefix=True).identical


def test_missing_knowledge_file_on_either_side_is_different(tmp_path):
    a = _run_dir(tmp_path, "a", STATES); b = _run_dir(tmp_path, "b", STATES)
    os.remove(os.path.join(a, "store", "knowledge_scene1.json"))
    rep = E.compare_runs(a, b)
    assert not rep.identical and rep.files["store/knowledge_scene1.json"] == {"(missing on a side)": 1}
    assert not E.compare_runs(b, a).identical


def test_record_replay_mode_ignores_only_the_cache_mode_field(tmp_path):
    a = _run_dir(tmp_path, "a", STATES, extra_meta={"perception_cache": {"mode": "replay", "dir": "/c", "tag": "t"}})
    b = _run_dir(tmp_path, "b", STATES, extra_meta={"perception_cache": {"mode": "record", "dir": "/c", "tag": "t"}})
    assert not E.compare_runs(a, b, cross_version=True).identical
    assert E.compare_runs(a, b, cross_version=True, record_replay=True).identical
    c = _run_dir(tmp_path, "c", STATES, extra_meta={"perception_cache": {"mode": "record", "dir": "/other", "tag": "t"}})
    assert not E.compare_runs(a, c, cross_version=True, record_replay=True).identical          # another cache: still a difference
