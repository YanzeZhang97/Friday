import os, runpy
import pytest
from cap_pilot.agent.persist import module_version

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _ns():
    return runpy.run_path(os.path.join(HERE, "scripts", "run_agent.py"), run_name="not_main")


def test_pinned_groups_are_disjoint_complete_and_exist():
    ns = _ns()
    core, ex, pc = ns["PINNED_CORE"], ns["PINNED_EXECUTOR"], ns["PINNED_PERCEPTION"]
    assert not (set(core) & set(ex)) and not (set(core) & set(pc)) and not (set(ex) & set(pc))
    assert ns["PINNED"] == core + ex + pc and ns["PINNED_ADAPTER"] == ex + pc
    for f in ns["PINNED"]:
        assert os.path.exists(os.path.join(HERE, "cap_pilot", f)), f
    assert {"agent/loop.py", "agent/decide.py", "agent/capability.py", "agent/registry.py", "agent/records.py", "agent/priors_v1.json", "agent/plan_choice.py", "agent/exemplar.py"} <= set(core)     # commit 2
    assert {"primitive.py", "planner.py", "collision.py", "scene.py"} <= set(ex) and {"perception.py", "grounding.py", "replay.py", "agent/marked.py"} <= set(pc)
    assert "agent/routines.py" in ex + pc
    paths = [os.path.join(HERE, "cap_pilot", f) for f in ns["PINNED"]]
    assert ns["module_version"](paths) == module_version(paths) and ns["FAMILY"] == "living-room pick-and-place" and ns["PRIVILEGES"] == ("P1", "P2", "P3", "P4")


@pytest.mark.skipif(os.environ.get("PILOT_SLOW") != "1", reason="builds the simulator scene (about 15 s); PILOT_SLOW=1")
def test_driver_replay_mode_reaches_the_first_perception_call(tmp_path):
    """The driver's pre-loop code (store, priors, stamps, meta) under --cache-mode replay with an empty cache: it must get as far as the first
    perception request and fail there with CacheMiss, after meta.json was written with every v1.2 key. No server is needed (replay answers alive())."""
    import json, subprocess, sys
    cache = tmp_path / "cache"; cache.mkdir(); json.dump({"tag": "smoke"}, open(cache / "cache_meta.json", "w"))
    out = tmp_path / "run"
    cmd = [sys.executable, os.path.join(HERE, "scripts", "run_agent.py"), "--scene", "scene2", "--layouts-from", os.path.join(HERE, "..", "outputs", "pilot", "transfer_scene2"),
           "--out", str(out), "--arm", "B2", "--perturbations", "3", "--ask-cost", "30", "--yesno-weight", "0.0", "--limit", "1",
           "--perception-cache", str(cache), "--cache-mode", "replay", "--tool-tag", "smoke"]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    assert r.returncode != 0 and "CacheMiss" in r.stderr, r.stderr[-2000:]
    m = json.load(open(out / "meta.json"))
    assert m["perception_cache"]["mode"] == "replay" and m["stamps"]["body"] == m["executor_version"] and m["memory"] == {"off": [], "freeze": False, "learn": True}
    assert m["stamps_read_rule"]["no_sidecar"] is True and m["stamps"]["tool"].startswith("smoke|") and "|lp=" in m["stamps"]["tool"]
