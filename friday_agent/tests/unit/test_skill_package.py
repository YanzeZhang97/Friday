"""A skill package: what it has to be, the source assembled from it, and what became of its functions in a session's program.

The code of these tests is about turning a dial. Nothing here is a robot task.
"""

from __future__ import annotations

import hashlib
import json

import pytest

from friday_agent import skill_model, skill_package
from friday_agent.isolation.planner import Bounds
from friday_agent.skill_package import assemble, check_package, load_package, relocate, reuse_record

TOOLS = ("get_robot_state", "move_to_joints", "segment_text")
# The program of a hand-over a package is selected from: a whole-task solution around a few reusable functions.
SOURCE = '''LIMIT = 0.5
STATE = {"turns": 0}


def reading():
    """Where the dial stands."""
    return get_robot_state().joint_positions["primary"][0]


def turn(by):
    STATE["turns"] += 1
    return move_to_joints([reading() + by])


def near(a, b, tolerance=0.01):
    return abs(a - b) <= tolerance


def whole_task():
    turn(0.1)
    turn(0.2)
    return near(reading(), 0.3)


result = whole_task()
'''
DIAL = '''LIMIT = 0.5
STATE = {"turns": 0}


def reading():
    return get_robot_state().joint_positions["primary"][0]


def turn(by):
    STATE["turns"] += 1
    return move_to_joints([reading() + by])
'''
CHECKS = '''def near(a, b, tolerance=0.01):
    return abs(a - b) <= tolerance


def unused_helper(value):
    return value * 2
'''
# The program of a session that was given the package: it reuses, parameterises, rewrites and adds.
ACTOR = '''def turn(by):
    # its own version: smaller steps
    STATE["turns"] += 1
    return move_to_joints([reading() + by / 2])


def settle(target):
    while not near(reading(), target, 0.02):
        turn(target - reading())
    return {"status": "done"}


def observe(previous, focus):
    return {"angle": reading()}
'''
MODEL = json.dumps({"observe": "observe", "goal": {"check": "near"}, "finish": None, "skills": [{"name": "settle", "candidates": "settle", "execute": "settle"}]})


def package(tmp_path, *, manifest=None, files=None, readme="# The dial package\n", name="package"):
    directory = tmp_path / name
    directory.mkdir()
    for file, text in (files if files is not None else {"dial.py": DIAL, "checks.py": CHECKS}).items():
        (directory / file).write_text(text)
    if readme is not None:
        (directory / "README.md").write_text(readme)
    told = manifest if manifest is not None else {"name": "dial", "from_session": "0008", "files": ["dial.py", "checks.py"]}
    (directory / "package.json").write_text(told if isinstance(told, str) else json.dumps(told))
    return directory


# ------------------------------------------------------------------------------ the check
def test_a_package_is_read_with_the_digest_and_the_functions_of_every_file(tmp_path):
    directory = package(tmp_path)

    read = load_package(directory)
    checked = check_package(directory, tool_names=TOOLS)

    assert read.name == "dial" and read.from_session == "0008" and [file.path for file in read.files] == ["dial.py", "checks.py"]
    assert read.files[0].functions == ("reading", "turn") and read.files[0].sha256 == hashlib.sha256(DIAL.encode()).hexdigest()
    assert checked["problems"] == [] and checked["readme"] is True and checked["model_entries"] is False
    assert checked["files"][1] == {
        "path": "checks.py", "sha256": hashlib.sha256(CHECKS.encode()).hexdigest(), "bytes": len(CHECKS), "lines": 6, "functions": ["near", "unused_helper"],
    }
    assert checked["functions"]["turn"] == {"file": "dial.py", "lines": 3, "against_source": None} and checked["against_source"] is None
    assert checked["open_names"] == []  # everything the sources read is theirs, the executor's or a tool
    # The manifest in full is what the host keeps: who wrote the package with file tools could not compute a digest.
    assert read.manifest() == {
        "schema": 1,
        "name": "dial",
        "from_session": "0008",
        "files": [
            {"path": "dial.py", "sha256": read.files[0].sha256, "functions": ["reading", "turn"]},
            {"path": "checks.py", "sha256": read.files[1].sha256, "functions": ["near", "unused_helper"]},
        ],
    }


def test_each_function_is_told_as_identical_changed_or_new_against_the_hand_over_it_was_selected_from(tmp_path):
    changed = DIAL.replace("reading() + by", "reading() + 2 * by")
    directory = package(tmp_path, files={"dial.py": changed, "checks.py": CHECKS})

    checked = check_package(directory, SOURCE, TOOLS)

    told = {name: entry["against_source"] for name, entry in checked["functions"].items()}
    # A docstring that was dropped and lines that moved change nothing; another body does; a function the hand-over has not is new.
    assert told == {"reading": "identical", "turn": "changed", "near": "identical", "unused_helper": "new"}
    assert checked["against_source"] == {"identical": 2, "changed": 1, "new": 1, "statements_at_the_top_level": {"identical": 2, "other": 0}}
    assert checked["problems"] == []  # a changed function is told, not refused: whoever registers the package decides


@pytest.mark.parametrize(
    "change, said",
    [
        (dict(manifest="not json"), "package.json is not JSON"),
        (dict(manifest={"name": "Dial", "files": ["dial.py", "checks.py"]}), "name: a lower-case name"),
        (dict(manifest={"name": "dial", "files": []}), "files: the sources of the package"),
        (dict(manifest={"name": "dial", "files": ["dial.py", "checks.py"], "owner": "x"}), "unknown entry owner"),
        (dict(manifest={"name": "dial", "files": ["dial.py", "../checks.py"]}), "is not the name of a Python file in the package"),
        (dict(manifest={"name": "dial", "files": ["dial.py", "dial.py", "checks.py"]}), "listed twice"),
        (dict(manifest={"name": "dial", "files": ["dial.py"]}), "checks.py: a Python file of the package that package.json does not list"),
        (dict(manifest={"name": "dial", "files": ["dial.py", "checks.py", "more.py"]}), "`more.py` is listed in package.json and is not a file"),
        (dict(manifest={"name": "dial", "files": [{"path": "dial.py", "sha256": "0" * 64}, "checks.py"]}), "is not the file package.json names by its sha256"),
        (dict(manifest={"name": "dial", "files": [{"path": "dial.py", "functions": ["reading"]}, "checks.py"]}), "package.json says otherwise"),
        (dict(files={"dial.py": DIAL, "checks.py": "def near(:\n"}), "`checks.py` does not parse"),
        (dict(files={"dial.py": DIAL, "checks.py": CHECKS + "\n\ndef turn(by):\n    return by\n"}), "`turn` is defined in `dial.py` and again in `checks.py`"),
        (dict(files={"dial.py": DIAL, "checks.py": "import os\n" + CHECKS}), "`checks.py` is not what a program may be"),
        (dict(files={"dial.py": DIAL + "\nstart = reading()\n", "checks.py": CHECKS}), "dial.py, line 13: `reading` is called while the source is loaded"),
        (dict(files={"dial.py": DIAL, "checks.py": CHECKS + "\nseen = segment_text('agentview', 'a dial')\n"}), "checks.py, line 8: `segment_text` is called while the source is loaded"),
        (dict(readme=None), "the package has no README.md"),
    ],
)
def test_what_is_wrong_with_a_package_is_told_and_such_a_package_is_not_loaded(tmp_path, change, said):
    directory = package(tmp_path, **change)

    problems = check_package(directory, tool_names=TOOLS)["problems"]

    assert any(said in problem for problem in problems), problems
    if "called while the source is loaded" not in said and "may be" not in said and "README" not in said and "defined in" not in said:
        with pytest.raises(ValueError, match="not a usable skill package"):
            load_package(directory)


def test_a_directory_without_a_manifest_is_no_package(tmp_path):
    (tmp_path / "empty").mkdir()
    assert check_package(tmp_path / "empty")["problems"] == ["the package has no package.json"]
    with pytest.raises(ValueError, match="has no package.json"):
        assemble(tmp_path / "empty", ACTOR)


def test_names_the_sources_read_and_nothing_gives_are_told_as_open(tmp_path):
    directory = package(tmp_path, files={"dial.py": DIAL, "checks.py": CHECKS + "\n\ndef far(a):\n    return a > threshold_of_the_task\n"})

    checked = check_package(directory, tool_names=TOOLS)

    assert checked["open_names"] == ["threshold_of_the_task"] and checked["problems"] == []


# ------------------------------------------------------------------------- a selection
PROGRAM_WITH_STATE = '''import math

LIMIT = 0.5
# what the dial remembers
STATE = {"turns": 0}
STATE["last"] = None
TABLE = [math.pi * LIMIT]
UNRELATED = "of the whole task"


def reading():
    """Where the dial stands."""
    return get_robot_state().joint_positions["primary"][0]


# one turn of the dial
def turn(by):
    STATE["turns"] += 1
    return move_to_joints([reading() + min(by, TABLE[0])])


def near(a, b, tolerance=0.01):
    return abs(a - b) <= tolerance


def whole_task():
    turn(0.1)
    return near(reading(), 0.3)


result = whole_task()
'''


def test_a_selection_takes_the_named_functions_and_what_they_reach_as_they_are_in_the_order_of_the_program():
    text, told = skill_package.materialize(PROGRAM_WITH_STATE, ["turn"])

    assert told == {
        "selected": ["turn"],
        "functions": ["reading", "turn"],
        "statements_at_the_top_level": 5,
        "functions_left_out": ["near", "whole_task"],
        "lines": len(text.splitlines()),
    }
    # The import, the constant and the state the selection reads; the statement that changes that state; the
    # comment lines directly above what is taken. Nothing of the whole task, and nothing that only it reads.
    assert text == '''import math
LIMIT = 0.5
# what the dial remembers
STATE = {"turns": 0}
STATE["last"] = None
TABLE = [math.pi * LIMIT]


def reading():
    """Where the dial stands."""
    return get_robot_state().joint_positions["primary"][0]


# one turn of the dial
def turn(by):
    STATE["turns"] += 1
    return move_to_joints([reading() + min(by, TABLE[0])])
'''
    assert "UNRELATED" not in text and "whole_task" not in text and "result =" not in text
    again, _ = skill_package.materialize(PROGRAM_WITH_STATE, ["turn", "reading"])
    assert again == text  # the order of a selection changes nothing: the order is the program's
    both, more = skill_package.materialize(PROGRAM_WITH_STATE, ["near"])
    assert more["functions"] == ["near"] and more["statements_at_the_top_level"] == 0 and both.startswith("def near(")
    for select, said in ((["spin"], "it has no function spin"), ([], "names functions"), (["turn", 3], "names functions")):
        with pytest.raises(ValueError, match=said):
            skill_package.materialize(PROGRAM_WITH_STATE, select)
    with pytest.raises(ValueError, match="does not parse"):
        skill_package.materialize("def broken(:\n", ["broken"])


def test_a_file_given_as_a_selection_is_written_from_the_program_and_is_identical_to_it(tmp_path):
    manifest = {"name": "dial", "files": [{"path": "dial.py", "select": ["turn"]}, "checks.py"]}
    directory = package(tmp_path, manifest=manifest, files={"checks.py": CHECKS})

    assert any("`dial.py` is listed in package.json and is not a file" in problem for problem in check_package(directory)["problems"])
    written = skill_package.materialize_package(directory, PROGRAM_WITH_STATE)

    assert list(written) == ["dial.py"] and written["dial.py"]["functions"] == ["reading", "turn"]
    checked = check_package(directory, PROGRAM_WITH_STATE, TOOLS)
    assert checked["problems"] == [] and checked["against_source"]["changed"] == 0 and checked["against_source"]["identical"] == 3  # near too
    assert checked["against_source"]["statements_at_the_top_level"] == {"identical": 5, "other": 0}
    assert skill_package.materialize_package(directory, PROGRAM_WITH_STATE) == {}  # a file that is there is left as it is
    assert load_package(directory).manifest()["files"][0]["functions"] == ["reading", "turn"]
    wrong = package(tmp_path, name="wrong", manifest={"name": "dial", "files": [{"path": "dial.py", "select": ["near"]}, "checks.py"]})
    assert any("does not define every function package.json selects for it" in problem for problem in check_package(wrong)["problems"])
    for bad, said in (({"path": "../x.py", "select": ["turn"]}, "is not the name of one"), ({"path": "new.py", "select": "turn"}, "a list of the names")):
        other = package(tmp_path, name="p" + str(len(said)), manifest={"name": "dial", "files": [bad]}, files={})
        with pytest.raises(ValueError, match=said):
            skill_package.materialize_package(other, PROGRAM_WITH_STATE)


# --------------------------------------------------------------------------- the assembly
def test_the_assembled_source_is_the_package_in_order_then_the_program_and_is_the_same_every_time(tmp_path):
    directory = package(tmp_path)

    source = assemble(directory, ACTOR)

    assert source == assemble(directory, ACTOR)
    lines = source.splitlines()
    marks = [index for index, line in enumerate(lines) if line.startswith("# ---- Friday:")]
    assert len(marks) == 3 and lines[marks[0]].startswith("# ---- Friday: skill package `dial`, file dial.py, sha256 " + hashlib.sha256(DIAL.encode()).hexdigest())
    assert "file checks.py" in lines[marks[1]] and lines[marks[2]] == skill_package.MARK_PROGRAM
    assert source.index("LIMIT = 0.5") < source.index("def unused_helper") < source.index("# its own version")
    assert source.endswith(ACTOR.rstrip() + "\n")
    # A later definition replaces an earlier one, as in any source: the session's `turn` is the one that runs.
    names: dict = {"get_robot_state": None, "move_to_joints": lambda target: target}
    exec(compile(source, "<assembled>", "exec"), names)  # noqa: S102 - the sources of this test
    assert names["turn"].__code__.co_firstlineno > marks[2] and names["near"](0.30, 0.305) is True
    assert assemble(directory, ACTOR + "\n\n\n") == source  # trailing lines of the program change nothing
    with pytest.raises(ValueError, match="is a text"):
        assemble(directory, None)


def test_a_line_of_the_assembled_source_is_told_as_a_line_of_the_part_it_is_in(tmp_path):
    directory = package(tmp_path)
    assembled = assemble(directory, ACTOR)
    source = assembled.splitlines()
    in_checks = source.index("def unused_helper(value):") + 1
    in_program = source.index("def settle(target):") + 1
    in_dial = source.index("def reading():") + 1

    told = relocate(f"program.py, line {in_checks}: a; <generated-program>, line {in_program}: b; program.py, line {in_dial}: c", assembled)

    assert told == (
        f"package/checks.py, line {CHECKS.splitlines().index('def unused_helper(value):') + 1}: a; "
        f"program.py, line {ACTOR.splitlines().index('def settle(target):') + 1}: b; "
        f"package/dial.py, line {DIAL.splitlines().index('def reading():') + 1}: c"
    )
    assert relocate("no line is named here", assembled) == "no line is named here"
    # A source that was not assembled has no parts: what is said of it stays as it is.
    assert skill_package.is_assembled(assembled) and not skill_package.is_assembled(ACTOR)
    assert relocate("program.py, line 3: x", ACTOR) == "program.py, line 3: x"


# ------------------------------------------------------------------------ the reuse record
def test_the_reuse_record_tells_what_was_reused_rewritten_added_and_left_unused(tmp_path):
    directory = package(tmp_path)

    record = reuse_record(directory, ACTOR, MODEL)

    assert record["package"] == "dial" and record["from_session"] == "0008"
    assert record["reused_unchanged"] == ["near", "reading"]  # not defined again, and reached from the session's code
    assert record["rewritten"] == ["turn"] and record["added"] == ["observe", "settle"] and record["unused"] == ["unused_helper"]
    # What the session's own code calls of the package, and from where: the trace of what it parameterised.
    assert record["called_from_actor_code"] == {
        "near": {"calls": 1, "by": ["settle"]},
        "reading": {"calls": 4, "by": ["turn", "settle", "observe"]},
    }
    assert record["functions_the_declaration_names"] == {"near": "package", "observe": "added", "settle": "added"}
    assert record["file_of"] == {"near": "checks.py", "reading": "dial.py", "turn": "dial.py", "unused_helper": "checks.py"}
    assert record["lines"] == {
        "reused_unchanged": 2 + 2,
        "rewritten_in_the_package": 3,
        "rewritten_by_the_session": 4,
        "added": 4 + 2,
        "unused": 2,
        "package_in_all": len(DIAL.splitlines()) + len(CHECKS.splitlines()),
        "program_of_the_session_in_all": len(ACTOR.splitlines()),
    }


def test_a_function_is_reused_when_only_the_declaration_or_another_function_of_the_package_reaches_it(tmp_path):
    directory = package(tmp_path)
    only_model = json.dumps({"observe": "reading", "goal": {"check": "near"}, "skills": [{"name": "t", "candidates": "turn", "execute": "turn"}]})

    record = reuse_record(directory, "VALUE = 1\n", only_model)

    # `turn` is named by the declaration and calls `reading`; nothing reaches `unused_helper`.
    assert record["reused_unchanged"] == ["near", "reading", "turn"] and record["unused"] == ["unused_helper"]
    assert record["rewritten"] == [] and record["added"] == [] and record["called_from_actor_code"] == {}
    assert record["functions_the_declaration_names"] == {"near": "package", "reading": "package", "turn": "package"}
    nothing = reuse_record(directory, "VALUE = 1\n", None)
    assert nothing["reused_unchanged"] == [] and nothing["unused"] == ["near", "reading", "turn", "unused_helper"]
    undefined = reuse_record(directory, "VALUE = 1\n", json.dumps({"observe": "look", "goal": {"check": "near"}, "skills": []}))
    assert undefined["functions_the_declaration_names"] == {"look": "undefined", "near": "package"}


def test_a_local_variable_with_the_name_of_a_package_function_is_not_a_use_of_it(tmp_path):
    """Framework 0.13.2. Found in round 8: a session's function held a local variable `carry_plan`; the record followed
    the name and counted the package's function `carry_plan`, and the four functions it reaches, as reused unchanged."""
    directory = tmp_path / "package"
    directory.mkdir()
    (directory / "tools.py").write_text(
        "def helper(x):\n    return x + 1\n\n\ndef plan(x):\n    return helper(x)\n\n\ndef used(x):\n    return x * 2\n\n\n"
        "def shadowed_inside(x):\n    used = x\n    return used\n",
        encoding="utf-8",
    )
    (directory / "README.md").write_text("# tools\n", encoding="utf-8")
    (directory / "package.json").write_text(json.dumps({"name": "tools", "files": ["tools.py"]}), encoding="utf-8")
    actor = (
        "def run(p):\n    plan = float(p)\n    return used(plan) + plan\n\n\n"            # `plan` is a local variable here
        "def also(p, helper=None):\n    return helper\n\n\n"                                # `helper` is a parameter here
        "def calls_it(p):\n    return shadowed_inside(p)\n"
    )

    record = reuse_record(directory, actor, None)

    # `used` is called and `shadowed_inside` is called; inside it the local `used` is no use, but `used` is reached anyway.
    assert record["reused_unchanged"] == ["shadowed_inside", "used"]
    assert record["unused"] == ["helper", "plan"] and record["rewritten"] == []
    # A name declared global is the module's, and a real call is still a use.
    reached = reuse_record(directory, "def run(p):\n    global plan\n    return plan(p)\n", None)
    assert reached["reused_unchanged"] == ["helper", "plan"]


def test_a_program_that_does_not_parse_has_no_reuse_record(tmp_path):
    directory = package(tmp_path)

    with pytest.raises(ValueError, match="the program of the session does not parse"):
        reuse_record(directory, "def broken(:\n", MODEL)
    with pytest.raises(ValueError, match="not a usable skill package"):
        reuse_record(tmp_path, ACTOR, MODEL)


# ------------------------------------------------------------ a package shared by several tasks (0.14.0)
SETTLE = {
    "name": "settle",
    "does": "turns the dial to a target",
    "roles": {},
    "parameters": {"target": "an angle"},
    "candidates": "settle_candidates",
    "conditions": [{"name": "in_range", "claim": "c", "kind": "required", "basis": "definition", "check": "in_range", "support": [], "counterexamples": [], "scope": "s"}],
    "effects": [{"name": "angle", "claim": "c", "predict": "settle_predict", "tolerance": 0.01, "needed_by": ["goal"], "support": [], "counterexamples": [], "scope": "s"}],
    "execute": "settle",
    "checks": {"progress": [], "completion": None, "deviation": None},
    "cost_steps": 20,
}
OWN_SKILL = {**SETTLE, "name": "ring", "does": "rings the bell", "execute": "ring"}


def _shared(tmp_path, entries=None, name="shared"):
    directory = package(tmp_path, name=name)
    (directory / "skill_model.json").write_text(entries if isinstance(entries, str) else json.dumps({"schema": 1, "skills": [SETTLE] if entries is None else entries}))
    return directory


def _task(*skills) -> str:
    return json.dumps({"schema": 1, "task": "t", "facts": {"angle": "a"}, "observe": "observe", "goal": {"check": "near", "meaning": "m"}, "finish": None, "skills": list(skills)}, indent=1)


def test_the_entries_a_package_shares_are_read_by_the_name_of_the_skill(tmp_path):
    assert skill_package.shared_entries(package(tmp_path)) == {} and skill_package.entries_sha256(tmp_path / "package") is None
    directory = _shared(tmp_path)

    assert skill_package.shared_entries(directory) == {"settle": SETTLE}
    assert skill_package.entries_sha256(directory) == hashlib.sha256((directory / "skill_model.json").read_bytes()).hexdigest()
    assert skill_package.shared_entries(_shared(tmp_path, json.dumps([SETTLE]), "list")) == {"settle": SETTLE}  # the list alone
    for number, (entries, said) in enumerate(
        [
            ("{not json", "is not JSON"),
            (json.dumps({"skills": [SETTLE], "task": "t"}), "unknown entry task"),
            (json.dumps({"skills": {"settle": SETTLE}}), "`skills` is a list"),
            (json.dumps({"skills": [{"does": "x"}]}), "each an object with a `name`"),
            (json.dumps({"skills": [SETTLE, SETTLE]}), "settle: a shared skill is entered once"),
        ]
    ):
        with pytest.raises(ValueError, match=said):
            skill_package.shared_entries(_shared(tmp_path, entries, f"bad{number}"))


def test_a_declaration_takes_a_shared_skill_by_its_name_and_gets_the_entry_as_it_is(tmp_path):
    directory = _shared(tmp_path)
    without = _task(OWN_SKILL)

    # No reference: the declaration that runs is the one that was written, to the byte.
    assert skill_package.expand_declaration(without, directory) == (without, {"shared": [], "own": ["ring"], "entries_sha256": skill_package.entries_sha256(directory)})
    assert skill_package.expand_declaration(without, None)[1]["entries_sha256"] is None
    assert skill_package.expand_declaration("{not json", directory)[0] == "{not json"  # the check of a declaration says what is wrong

    expanded, told = skill_package.expand_declaration(_task(OWN_SKILL, {"shared": "settle"}), directory)

    ran = json.loads(expanded)
    assert told["shared"] == ["settle"] and told["own"] == ["ring"]
    assert ran["skills"] == [OWN_SKILL, SETTLE] and ran["task"] == "t" and expanded.endswith("\n")
    # The same text for the same inputs: the digest of what runs names the entry of the package.
    assert skill_package.expand_declaration(_task(OWN_SKILL, {"shared": "settle"}), directory)[0] == expanded


def test_what_rests_on_an_effect_of_a_shared_skill_is_said_by_the_task_and_nothing_else_can_be_set_from_it(tmp_path):
    directory = _shared(tmp_path)

    expanded, _told = skill_package.expand_declaration(_task(OWN_SKILL, {"shared": "settle", "needed_by": {"angle": ["ring.in_range"]}}), directory)

    effect = json.loads(expanded)["skills"][1]["effects"][0]
    assert effect == {**SETTLE["effects"][0], "needed_by": ["ring.in_range"]}
    assert skill_package.shared_entries(directory)["settle"]["effects"][0]["needed_by"] == ["goal"]  # the package is as it was
    for reference, said in (
        ({"shared": "turn_back"}, "the package shares no skill `turn_back`; its `skill_model.json` has: settle"),
        ({"shared": "settle", "cost_steps": 5}, "cost_steps cannot be set from a task: change the entry of the package"),
        ({"shared": "settle", "needed_by": {"speed": ["goal"]}}, "`settle` has no effect speed; it has: angle"),
        ({"shared": "settle", "needed_by": ["goal"]}, "`needed_by` maps an effect"),
    ):
        with pytest.raises(ValueError, match=said):
            skill_package.expand_declaration(_task(OWN_SKILL, reference), directory)
    with pytest.raises(ValueError, match="`settle` is taken twice"):
        skill_package.expand_declaration(_task({"shared": "settle"}, {"shared": "settle"}), directory)
    # A skill of the task under the name of a shared one would be a second version of what is shared.
    with pytest.raises(ValueError, match="settle: the package shares a skill of this name"):
        skill_package.expand_declaration(_task({**OWN_SKILL, "name": "settle"}), directory)
    with pytest.raises(ValueError, match="the package shares no skill `settle`"):  # a package without entries
        skill_package.expand_declaration(_task({"shared": "settle"}), package(tmp_path, name="plain"))


def test_the_remainder_of_a_program_is_what_a_package_does_not_hold_of_it_and_the_two_assemble_to_the_same_definitions(tmp_path):
    near_only = CHECKS.split("\n\n\ndef unused_helper")[0] + "\n"
    directory = package(tmp_path, files={"dial.py": DIAL, "checks.py": near_only})

    text, told = skill_package.remainder(SOURCE, directory)

    assert told == {
        "package": "dial",
        "functions_left_out": ["reading", "turn", "near"],  # `reading` has a docstring in the program and none in the package
        "statements_left_out": 2,
        "functions_kept": ["whole_task"],
        "statements_kept": 1,
        "differing": [],
        "lines": 7,
    }
    assert text == "def whole_task():\n    turn(0.1)\n    turn(0.2)\n    return near(reading(), 0.3)\n\n\nresult = whole_task()\n"
    same = skill_package.same_definitions(SOURCE, assemble(directory, text))
    assert same == {
        "same": True,
        "functions_only_in_the_first": [],
        "functions_only_in_the_second": [],
        "functions_defined_otherwise": [],
        "statements_only_in_the_first": 0,
        "statements_only_in_the_second": 0,
    }
    # A function the package defines otherwise stays in the remainder, where it replaces the one of the package as before.
    other, said = skill_package.remainder(SOURCE.replace("reading() + by", "reading() + 2 * by"), directory)
    assert said["differing"] == ["turn"] and "def turn(by):" in other and said["functions_left_out"] == ["reading", "near"]
    different = skill_package.same_definitions(SOURCE, assemble(package(tmp_path, name="full"), text))
    assert different["same"] is False and different["functions_only_in_the_second"] == ["unused_helper"]


def test_what_became_of_each_function_of_a_package_in_a_revised_one_is_told(tmp_path):
    earlier = package(tmp_path, name="earlier")
    revised = package(
        tmp_path,
        name="revised",
        files={
            "dial.py": DIAL.replace("reading() + by", "reading() + by * GAIN").replace("LIMIT = 0.5", "LIMIT = 0.5\nGAIN = 1.0"),
            "checks.py": CHECKS.split("\n\n\ndef unused_helper")[0] + "\n\n\ndef far(a, b):\n    return not near(a, b)\n",
        },
    )

    told = skill_package.package_diff(earlier, revised)

    assert (told["identical"], told["changed"], told["removed"], told["new"]) == (["near", "reading"], ["turn"], ["unused_helper"], ["far"])
    assert told["lines"]["identical"] == 4 and told["lines"]["changed_earlier"] == told["lines"]["changed_revised"] == 3
    assert told["lines"]["removed"] == 2 and told["lines"]["new"] == 2
    assert told["statements_at_the_top_level"] == {"in_both": 2, "earlier_only": 0, "revised_only": 1}
    assert told["files"] == {"earlier": ["dial.py", "checks.py"], "revised": ["dial.py", "checks.py"]}
    same = skill_package.package_diff(earlier, earlier)
    assert same["changed"] == same["removed"] == same["new"] == [] and len(same["identical"]) == 4


def _origin(index, tool, *frames):
    return {"record": "event", "event": "call_origin", "call_index": index, "tool": tool, "by": [list(frame) for frame in frames]}


def _steps(index, action, number, phase="action"):
    return [{"record": "step", "call_index": index, "action": action, "phase": phase} for _ in range(number)]


def _planner(kind, **fields):
    return {"record": "event", "event": "skill_search", "planner": {"kind": kind, **fields}}


def test_which_functions_sent_the_control_steps_of_a_skill_is_read_from_the_origins_of_its_calls(tmp_path):
    directory = package(tmp_path)
    program = "def ring(facts, binding):\n    turn(0.1)\n    return move_to_joints([0.0])\n\n\ndef settle_all(facts, binding):\n    return settle(binding)\n"
    source = skill_model.compose(assemble(directory, program), json.dumps(skill_model.example_model()), ordering="guided", bounds=Bounds())
    parts = skill_package.parts_of(source)
    line_of = {text.split("(")[0].replace("def ", ""): number for number, text in enumerate(source.splitlines(), start=1) if text.startswith("def ")}

    assert [name for _first, name in parts] == ["package/dial.py", "package/checks.py", "program.py", "planner"]
    assert skill_package.part_of_line(parts, line_of["turn"] + 2) == "package/dial.py" and skill_package.part_of_line(parts, line_of["ring"] + 1) == "program.py"
    assert skill_package.part_of_line(parts, len(source.splitlines())) == "planner"
    assert skill_package.parts_of("def alone():\n    return 1\n") == [(1, "program.py")]  # a source that was not assembled

    turn, ring = (line_of["turn"] + 2, line_of["ring"] + 1)
    rows = [
        _origin(0, "get_robot_state", ("observe", 3)),  # no control step: not counted
        _planner("step_start", index=0, skill="settle", key="settle|a"),
        _origin(1, "move_to_joints", ("turn", turn)),
        *_steps(1, "move_to_joints", 40),
        _origin(2, "close_gripper", ("turn", turn)),
        *_steps(2, "close_gripper", 12),
        *_steps(2, "hold", 10, phase="hold"),  # the host's own steps belong to no function
        _planner("step", index=0, skill="settle", execution={"status": "done"}, judgement="as_predicted"),
        _planner("step_start", index=1, skill="ring", key="ring|b"),
        _origin(3, "move_to_joints", ("ring", ring), ("turn", turn)),
        *_steps(3, "move_to_joints", 30),
        _origin(4, "move_to_joints", ("ring", ring + 1)),
        *_steps(4, "move_to_joints", 5),
        _planner("step", index=1, skill="ring", execution={"status": "cancelled"}, judgement="failed"),
        _origin(5, "step", ("finish_up", ring)),
        *_steps(5, "step", 3),
    ]

    told = skill_package.execution_record(rows, source, shared_skills=("settle",))

    assert told["calls_with_an_origin"] == 6 and told["parts"] == ["package/dial.py", "package/checks.py", "program.py", "planner"]
    shared, own = told["executed"]
    assert (shared["skill"], shared["shared_entry"], shared["execute_function"], shared["execute_part"]) == ("settle", True, "turn", "package/dial.py")
    assert (shared["motion_calls"], shared["control_steps"]) == (2, 52) == (shared["motion_calls_by_package_functions_only"], shared["control_steps_by_package_functions_only"])
    assert (shared["status"], shared["judgement"]) == ("done", "as_predicted")
    assert shared["gripper"] == [{"tool": "close_gripper", "call_index": 2, "control_steps": 12, "by": [["turn", "package/dial.py"]]}]
    assert shared["functions"] == [{"function": "turn", "part": "package/dial.py", "motion_calls": 2, "control_steps": 52}]
    # A skill of the task that calls a helper of the package: the helper is of the package, the skill is not.
    assert (own["skill"], own["shared_entry"], own["execute_function"], own["execute_part"]) == ("ring", False, "ring", "program.py")
    assert (own["motion_calls"], own["control_steps"]) == (2, 35) and own["motion_calls_by_package_functions_only"] == 0 == own["control_steps_by_package_functions_only"]
    assert own["functions"] == [
        {"function": "ring", "part": "program.py", "motion_calls": 2, "control_steps": 35},
        {"function": "turn", "part": "package/dial.py", "motion_calls": 1, "control_steps": 30},
    ]
    assert (own["status"], own["judgement"]) == ("cancelled", "failed")
    outside = told["outside_an_executed_skill"]
    assert (outside["motion_calls"], outside["control_steps"], outside["execute_function"]) == (1, 3, "finish_up")


def test_a_record_without_origins_claims_nothing_about_who_sent_a_step():
    rows = [
        _planner("step_start", index=0, skill="settle", key="k"),
        *_steps(7, "move_to_pose", 20),
        *_steps(8, "close_gripper", 10),
        _planner("step", index=0, skill="settle", execution={"status": "done"}, judgement="as_predicted"),
    ]

    told = skill_package.execution_record(rows, "def settle():\n    return 1\n")

    step = told["executed"][0]
    assert told["calls_with_an_origin"] == 0 and (step["motion_calls"], step["control_steps"], step["motion_calls_without_an_origin"]) == (2, 30, 2)
    assert step["motion_calls_by_package_functions_only"] == 0 and step["execute_function"] is None and step["functions"] == []
    assert step["gripper"] == [{"tool": "close_gripper", "call_index": 8, "control_steps": 10, "by": []}]
