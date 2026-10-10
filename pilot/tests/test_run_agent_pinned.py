import os, runpy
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
    assert {"agent/loop.py", "agent/decide.py", "agent/capability.py", "agent/registry.py", "agent/records.py", "agent/priors_v1.json"} <= set(core)
    assert {"primitive.py", "planner.py", "collision.py", "scene.py"} <= set(ex) and {"perception.py", "grounding.py", "replay.py", "agent/marked.py"} <= set(pc)
    assert "agent/routines.py" in ex + pc
    paths = [os.path.join(HERE, "cap_pilot", f) for f in ns["PINNED"]]
    assert ns["module_version"](paths) == module_version(paths) and ns["FAMILY"] == "living-room pick-and-place" and ns["PRIVILEGES"] == ("P1", "P2", "P3", "P4")
