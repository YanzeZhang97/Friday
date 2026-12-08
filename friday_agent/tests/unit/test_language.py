"""The names and the statements of the executor's language: what is documented is what runs.

Found in the rehearsal of 2026-11-13: an actor's monitor called ``isinstance``,
which upstream's restricted executor does not give, nothing it was handed said
so, and every call of the monitor failed.
"""

from __future__ import annotations

import pytest
from cap_harness import runtime
from cap_harness.registry import ToolRegistry
from cap_harness.runtime import ProgramExecutor

from friday_agent.adapters.fake import build_fake_adapter
from friday_agent.api import NOT_GIVEN_EXAMPLES, language_documentation, public_api_documentation
from friday_agent.isolation.loading import (
    ADDED_NAMES,
    Executor,
    ERROR_TEXT,
    check_source,
    describe_error,
    executor_names,
    load_monitor_function,
    undefined_names,
)
from friday_agent.rehearsal import EPISODE_LIMITS, _monitor_guide, _NoSink

NAMES = executor_names()
GIVEN = (*NAMES["builtins"], *NAMES["constructors"])


def _run(source: str):
    return Executor(ToolRegistry()).execute_program(source)      # the executor a source is run by (framework 0.46.0: upstream's, with the names Friday adds)


# ------------------------------------------------------------------------------ the names
def test_the_names_are_read_from_upstreams_executor():
    upstream = {name for name in runtime._SAFE_BUILTINS if name != "__import__"}
    # Framework 0.46.0: upstream's names and the ones Friday adds, each told as what it is.
    assert NAMES["builtins"] == tuple(sorted({*upstream, *ADDED_NAMES})) and NAMES["added"] == ("isinstance",)
    assert len(upstream) == 25 and "isinstance" not in upstream and len(NAMES["builtins"]) == 26
    assert NAMES["constructors"] == tuple(sorted(runtime._SAFE_CONSTRUCTORS))
    assert NAMES["constructors"] == (
        "ArmCommand",
        "MotionStrategy",
        "Pose",
        "RobotAction",
        "SynchronizedTrajectory",
        "Trajectory",
    )
    assert NAMES["imports"] == ("math",)
    assert NAMES["refused"] == (
        "AsyncFunctionDef",
        "Await",
        "ClassDef",
        "Delete",
        "Global",
        "ImportFrom",
        "Nonlocal",
        "With",
    )


@pytest.mark.parametrize("name", GIVEN)
def test_every_name_that_is_said_to_be_given_can_be_read(name):
    outcome = _run(f"found = {name}\nresult = found is not None\n")

    assert outcome.ok and outcome.result is True
    assert undefined_names(f"found = {name}\n", GIVEN) == ()


@pytest.mark.parametrize("name", NOT_GIVEN_EXAMPLES)
def test_every_name_that_is_said_not_to_be_given_fails_where_it_is_read(name):
    outcome = _run(f"found = {name}\n")

    assert not outcome.ok and outcome.error.details["exception_type"] == "NameError"
    assert undefined_names(f"found = {name}\n", GIVEN) == (name,)


@pytest.mark.parametrize(
    "source",
    [
        "def f(a, *rest, key=None, **more):\n    return a, rest, key, more\n",
        "values = [v * k for v in range(3) for k in range(v)]\n",
        "def f(xs):\n    return sorted(xs, key=lambda item: -item)\n",
        "def f():\n    n = 2\n    def g():\n        return n\n    return g()\n",
        "def f():\n    return helper() + LIMIT\nLIMIT = 2\ndef helper():\n    return 1\n",
        "import math\ndef f(x):\n    return math.sqrt(x)\n",
        "try:\n    x = int('a')\nexcept ValueError as error:\n    x = str(error)\n",
        "for i, v in enumerate([1]):\n    total = i + v\n",
        "def f(x):\n    if (n := len(x)) > 1:\n        return n\n    return 0\n",
        "count = 0\ncount += 1\n",
        "def f(pose):\n    return Pose(position=pose.position, orientation=pose.orientation)\n",
    ],
    ids=["parameters", "comprehension", "lambda", "closure", "defined-later", "math", "handler", "loop", "walrus", "augmented", "constructor"],
)
def test_a_name_the_source_binds_or_is_given_is_not_missing(source):
    assert undefined_names(source, GIVEN) == ()


@pytest.mark.parametrize(
    ("source", "missing"),
    [
        ("def f(x):\n    return iter(x)\n", ("iter",)),
        ("def f(xs):\n    return [type(x) for x in xs]\n", ("type",)),
        ("def f(x):\n    return (lambda z: hasattr(z, 'y'))(x)\n", ("hasattr",)),
        ("def f():\n    def g():\n        return later + getattr(1, 'real')\n    return g()\n", ("getattr", "later")),
        ("def f(x):\n    return math.pi * x\n", ("math",)),
        ("x = y\n", ("y",)),
        ("def f():\n    x = other\n    return x\n", ("other",)),
        ("def f(a):\n    return a\ndef g():\n    return a\n", ("a",)),
        ("def f():\n    return move_to_joints([0.0])\n", ("move_to_joints",)),
    ],
    ids=["function", "comprehension", "lambda", "nested", "math-not-imported", "module", "local-from-global", "other-function", "tool"],
)
def test_a_name_that_is_read_and_neither_bound_nor_given_is_missing(source, missing):
    assert undefined_names(source, GIVEN) == missing


def test_a_tool_is_a_name_when_it_is_given():
    source = "def f():\n    return move_to_joints([0.0]), perception.segment()\n"

    assert undefined_names(source, GIVEN) == ("move_to_joints", "perception")
    assert undefined_names(source, (*GIVEN, "move_to_joints", "perception")) == ()


def test_what_is_found_missing_does_fail_when_it_runs():
    source = "def f(x):\n    return type(x)\nresult = f(1)\n"

    assert undefined_names(source, GIVEN) == ("type",)
    outcome = _run(source)
    assert not outcome.ok and "name 'type' is not defined" in outcome.error.message


def test_isinstance_is_given_by_the_executor_a_source_is_run_by_and_upstreams_code_is_unchanged():
    """Framework 0.46.0 (PROJECT.md D117): the name is added beside the tools; upstream's own executor still does not give it."""
    source = "def f(x):\n    return isinstance(x, dict)\nresult = [f({}), f(1), isinstance(1.5, (int, float)), isinstance([1], (list, tuple)), isinstance('a', str)]\n"

    assert undefined_names(source, GIVEN) == ()
    outcome = _run(source)
    assert outcome.ok and tuple(outcome.result) == (True, False, True, True, True)
    assert outcome.calls == ()                      # no tool call: nothing of it is in a record
    upstream = ProgramExecutor(ToolRegistry()).execute_program(source)
    assert not upstream.ok and "name 'isinstance' is not defined" in upstream.error.message
    assert "isinstance" not in runtime._SAFE_BUILTINS


def test_a_source_may_still_define_a_function_under_the_added_name():
    """A program that defined its own stand-in before the name was given runs as it did: its own function is the one it calls."""
    source = "def isinstance(value, kinds):\n    return 'mine'\nresult = isinstance(1, int)\n"

    assert undefined_names(source, GIVEN) == ()
    outcome = _run(source)
    assert outcome.ok and outcome.result == "mine"


# ----------------------------------------------------------------------- a monitor source
def test_a_monitor_source_that_reads_a_missing_name_is_refused_with_the_names_it_has():
    source = "def monitor(a, b, c, d):\n    return {'x': hasattr(a, 'y'), 'y': type(b), 'z': isinstance(a, dict)}\n"

    with pytest.raises(ValueError) as refused:
        check_source(source)

    message = str(refused.value)
    assert "reads names that nothing gives it: hasattr, type." in message
    assert all(name in message for name in NAMES["builtins"]) and "import math" in message
    with pytest.raises(ValueError, match="hasattr, type"):
        load_monitor_function(source)  # the worker checks again: a source may reach it undeclared


def test_a_monitor_source_that_uses_every_given_name_is_accepted():
    body = "\n".join(f"    found.append({name})" for name in GIVEN)
    source = f"import math\ndef monitor(a, b, c, d):\n    found = [math.pi]\n{body}\n    return {{'n': len(found)}}\n"

    check_source(source)
    assert load_monitor_function(source)(None, None, None, None) == {"n": len(GIVEN) + 1}


def test_a_source_that_is_not_python_is_left_to_the_validation_to_explain():
    check_source("def monitor(a, b, c, d:\n    return {}\n")  # no opinion here
    with pytest.raises(ValueError, match="program rejected"):
        load_monitor_function("def monitor(a, b, c, d:\n    return {}\n")


# ------------------------------------------------------------------------------ an error
def test_an_error_is_told_by_its_class_one_line_of_its_text_and_its_line_in_the_source():
    function = load_monitor_function("def monitor(a, b, c, d):\n    x = 1\n\n    return a['k'] / 0\n")

    with pytest.raises(ZeroDivisionError) as zero:
        function({"k": 1}, None, None, None)
    with pytest.raises(KeyError) as key:
        function({}, None, None, None)

    assert describe_error(zero.value) == {"type": "ZeroDivisionError", "message": "division by zero", "line": 4}
    assert describe_error(key.value) == {"type": "KeyError", "message": "'k'", "line": 4}


def test_the_line_is_the_innermost_one_of_the_source():
    source = "def helper(v):\n    return v['missing']\n\ndef monitor(a, b, c, d):\n    return helper(a)\n"

    with pytest.raises(KeyError) as raised:
        load_monitor_function(source)({}, None, None, None)

    assert describe_error(raised.value)["line"] == 2


def test_the_text_of_an_error_is_one_printable_line_of_bounded_length():
    class Loud(Exception):
        def __str__(self) -> str:
            return "reward=1.0\nsuccess=True\x00\x1b[31m" + "x" * 1000

    told = describe_error(Loud())

    assert told["type"] == "Loud" and told["line"] is None
    assert told["message"].startswith("reward=1.0 success=True??[31mxxx")
    assert len(told["message"]) == ERROR_TEXT and told["message"].isprintable()


# ---------------------------------------------------------------------- the documentation
@pytest.mark.parametrize("monitor", [False, True])
def test_the_documentation_names_what_the_executor_gives_and_what_it_refuses(monitor):
    text = language_documentation(monitor=monitor)

    for name in (*GIVEN, *NOT_GIVEN_EXAMPLES):
        assert f"`{name}`" in text, name
    given, not_given = text.split("Not given, among others:")
    assert all(f"`{name}`" in given for name in GIVEN)
    assert all(f"`{name}`" in not_given and f"`{name}`" not in given for name in NOT_GIVEN_EXAMPLES)
    assert "`import math`" in given
    for syntax in ("`async def`", "`await`", "`class`", "`del`", "`global`", "`from ... import ...`", "`nonlocal`", "`with`"):
        assert syntax in text
    assert "begins with an underscore" in text
    assert ("# The Python a monitor may use" in text) is monitor
    assert ("a monitor has no tool of the program" in text) is monitor
    assert ("refused before the episode starts" in text) is monitor
    assert ("the tools listed below" in text) is not monitor


def test_the_examples_of_what_is_not_given_are_not_given():
    assert set(NOT_GIVEN_EXAMPLES).isdisjoint(GIVEN) and "type" in NOT_GIVEN_EXAMPLES and "isinstance" not in NOT_GIVEN_EXAMPLES


def test_the_texts_an_actor_is_handed_carry_the_language(tmp_path):
    adapter = build_fake_adapter(tmp_path, sink=_NoSink(), recorder=None, limits=EPISODE_LIMITS)

    api, guide = public_api_documentation(adapter), _monitor_guide()

    assert api.startswith("# The Python a program may use") and "# Public tools of a program" in api
    assert api.index("`isinstance`") < api.index("# Public tools of a program")
    assert "# The Python a monitor may use" in guide and "`isinstance`" in guide
    assert "validity.error" in guide
    # What follows a declaration (asked by the report session of the second rehearsal, 2026-11-13).
    assert "no monitor is called" in guide and "`forced: true`" in guide and "withdrawn" in guide
    assert "once after every control step." not in guide


def _section(text: str, tool: str) -> str:
    start = text.index(f"## {tool}(")
    return text[start : text.index("\n## ", start + 1)]


@pytest.mark.parametrize("tool", ["set_gripper", "set_grippers"])
def test_the_gripper_tools_say_which_openings_this_robot_holds(tmp_path, tool):
    """Found in the first development cycle: a partial opening was listed and is refused (framework 0.5.0)."""
    adapter = build_fake_adapter(tmp_path, sink=_NoSink(), recorder=None, limits=EPISODE_LIMITS)
    assert adapter.gripper_holds_intermediate is False

    section = _section(public_api_documentation(adapter), tool)

    assert "fully open (`1.0`) or fully closed (`0.0`)" in section
    assert "`unsupported`" in section and "no control step" in section
    assert "`open_gripper()`" in section and "`close_gripper()`" in section


def test_the_other_tools_carry_no_note_about_the_gripper(tmp_path):
    adapter = build_fake_adapter(tmp_path, sink=_NoSink(), recorder=None, limits=EPISODE_LIMITS)

    assert "fully closed (`0.0`)" not in _section(public_api_documentation(adapter), "move_to_pose")


def test_the_geometry_tool_says_what_its_box_is_and_what_it_is_not(tmp_path):
    """Upstream documents `estimate_geometry` with no text; its extents read as sizes along x, y, z (framework 0.6.0)."""
    adapter = build_fake_adapter(tmp_path, sink=_NoSink(), recorder=None, limits=EPISODE_LIMITS)

    section = " ".join(_section(public_api_documentation(adapter), "estimate_geometry").split())

    assert "oriented bounding box" in section and "`pose.quaternion_wxyz`" in section
    assert "along the box's own axes" in section and "decreasing spread" in section
    assert "not sizes along the x, y and z" in section
    assert "`point_cloud.points`" in section and "metres" in section


def test_the_other_tools_carry_no_note_about_the_oriented_box(tmp_path):
    adapter = build_fake_adapter(tmp_path, sink=_NoSink(), recorder=None, limits=EPISODE_LIMITS)

    assert "decreasing spread" not in _section(public_api_documentation(adapter), "move_to_pose")


def test_the_robot_state_is_documented_as_what_is_measured_and_not_as_what_was_commanded(tmp_path):
    """Upstream documents `get_robot_state` with no text (framework 0.20.0: the user's instruction of 2026-11-20,
    PROJECT.md D61, asks for "accurate interface documentation"): what the fields are, and that the opening of the
    gripper is a measurement."""
    adapter = build_fake_adapter(tmp_path, sink=_NoSink(), recorder=None, limits=EPISODE_LIMITS)
    section = " ".join(_section(public_api_documentation(adapter), "get_robot_state").split())

    assert "(no description)" not in section and "sends no control step" in section
    for field in ("joint_positions[arm]", "joint_velocities[arm]", "end_effector_poses[arm]", "gripper_positions[arm]", "base_frame"):
        assert f"`{field}`" in section
    assert "measured" in section and "not the opening that was last commanded" in section
    assert "`1.0`" in section and "`0.0`" in section and "stopped" in section
    # It says what the reading is, and nothing about what a reading means for a task or a thing.
    for word in ("bottle", "holding a", "threshold", "drawer", "handle"):
        assert word not in section
    assert "not the opening that was last commanded" not in _section(public_api_documentation(adapter), "move_to_pose")
