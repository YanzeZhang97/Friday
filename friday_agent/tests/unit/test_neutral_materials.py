"""The neutral materials of a preparation (framework 0.32.0): one example for each family of public tools and a
skeleton of the four files of a hand-over, the same in every preparation and with nothing of a task in them."""

from __future__ import annotations

import ast
import json
import re

from friday_agent import neutral_materials, skill_model
from friday_agent.development import program_refusal
from friday_agent.monitor_source import declare_monitor
from friday_agent.monitoring import MonitorSpec

TOOLS = (
    "check_motion", "close_gripper", "crop_point_cloud", "estimate_geometry", "execute_trajectory", "generate_grasps", "get_observation",
    "get_robot_state", "get_task_context", "go_home", "localize_object", "mask_to_point_cloud", "move_synchronized", "move_to_joints",
    "move_to_pose", "open_gripper", "plan_motion", "plan_synchronized_motion", "segment_points", "segment_text", "select_grasp", "set_gripper",
    "set_grippers", "solve_ik", "step",
)


def test_the_materials_are_the_registered_files_and_one_digest_names_them():
    files = neutral_materials.files()
    assert sorted(files) == ["README.md", "skeleton/monitor.py", "skeleton/monitor_spec.json", "skeleton/program.py", "skeleton/skill_model.json", "tools.py"]
    record = neutral_materials.record()
    assert record["version"] == neutral_materials.VERSION == 1
    assert set(record["files"]) == set(files)
    changed = dict(files, **{"tools.py": files["tools.py"] + "\n# more\n"})
    assert neutral_materials.digest(changed) != record["sha256"] == neutral_materials.digest(files)


def test_the_tool_examples_are_what_a_program_may_be_and_call_no_tool_while_loaded():
    source = neutral_materials.files()["tools.py"]
    assert program_refusal(source, TOOLS) is None
    assert skill_model.calls_while_loaded(source, TOOLS) == []
    tree = ast.parse(source)
    assert all(isinstance(node, ast.FunctionDef) for node in tree.body)       # functions only: no constant chosen anywhere


def test_every_family_of_tools_has_an_example_and_the_tools_left_out_are_named():
    source = neutral_materials.files()["tools.py"]
    called = {node.func.id for node in ast.walk(ast.parse(source)) if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)} & set(TOOLS)
    assert called == set(neutral_materials.TOOLS_WITH_AN_EXAMPLE)
    assert called | set(neutral_materials.TOOLS_WITHOUT_AN_EXAMPLE) == set(TOOLS)
    assert not called & set(neutral_materials.TOOLS_WITHOUT_AN_EXAMPLE)


def test_the_skeleton_declares_no_skill_judges_nothing_and_is_refused_for_that_alone():
    files = neutral_materials.files()
    model = json.loads(files["skeleton/skill_model.json"])
    assert model["skills"] == [] and model["finish"] is None
    # skill registration is left to the Actor: the one refusal of the skeleton as it is says that a skill is missing
    assert skill_model.check(files["skeleton/skill_model.json"], files["skeleton/program.py"], TOOLS) == ["skills: a list of at least one skill, each an object"]
    assert program_refusal(files["skeleton/program.py"], TOOLS) is None
    spec = MonitorSpec.from_mapping(json.loads(files["skeleton/monitor_spec.json"]))
    assert spec.check_schedule["confirm_hold_steps"] is None                 # nothing here can declare an episode done
    declare_monitor(files["skeleton/monitor.py"])
    assert '"request": "continue"' in files["skeleton/monitor.py"] and "declare_done" not in files["skeleton/monitor.py"]
    program = ast.parse(files["skeleton/program.py"])
    assert [node.name for node in program.body if isinstance(node, ast.FunctionDef)] == ["observe", "goal_reached"]


def test_nothing_of_a_task_is_in_the_materials():
    text = "\n".join(neutral_materials.files().values()).lower()
    for word in neutral_materials.WORDS_OF_THE_SCENES:
        assert re.search(r"\b" + re.escape(word) + r"s?\b", text) is None, word
    for word in ("grasp", "recover", "retry", "relocat", "session", "episode 0", "record a"):
        assert word not in text.replace('"recovery_map"', ""), word      # a field every monitor declaration has


def test_the_numbers_in_the_tool_examples_are_the_tools_own_defaults_or_plain_bounds():
    source = neutral_materials.files()["tools.py"]
    numbers = sorted({node.value for node in ast.walk(ast.parse(source)) if isinstance(node, ast.Constant) and isinstance(node.value, int | float) and not isinstance(node.value, bool)})
    assert numbers == sorted(neutral_materials.NUMBERS_IN_THE_TOOL_EXAMPLES)
