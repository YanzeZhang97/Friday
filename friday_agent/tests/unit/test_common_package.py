"""The common package: helper functions cut out of a library's source as they stand, cleaned of comments, and the
library laid out beside them (framework 0.32.0). The sources here are made up for the tests."""

from __future__ import annotations

import ast
import json

import pytest

from friday_agent import common_package, library, skill_package

LIBRARY = '''import math
report = {
    "notes": [],
    # what an earlier task kept of its jars
    "jar": {"seen": []},
}
# session 0099: the reason of the last cancel
FLAGS = {"ended": False}
STATE = {
    "path": [],
    # how often the lid was turned in run 0412
    "lid_turns": 0,
    "observations": 0,
}
# ---- session 0098: the grid of the shelf (run 0401: 3 cm was too coarse)
CELL = 0.02
LID_TRIES = 3


def note(text):
    report["notes"].append(text)
    print(text)


def half(value):
    # run 0407 step 12: the lid slipped at a quarter turn, so the half turn is used
    return math.floor(float(value) / CELL) * 0.5  # cells


def keep(position):
    STATE["path"].append(position)
    return len(STATE["path"]) + STATE["observations"]


def flagged():
    return FLAGS["ended"]


def turn_lid(facts, binding):
    # learned: three tries
    for attempt in range(LID_TRIES):
        note("turn " + str(attempt) + " " + str(half(attempt)))
    STATE["lid_turns"] = STATE["lid_turns"] + 1
    return {"status": "done", "evidence": str(keep(0))}


def lid_candidates(facts, limit, history):
    return [{"roles": {}, "parameters": {}, "evidence": "one"}]
'''
ENTRIES = {"schema": 1, "skills": [{"name": "turn_lid", "does": "turns a lid", "roles": {}, "parameters": {}, "candidates": "lid_candidates",
                                    "conditions": [], "effects": [], "execute": "turn_lid", "checks": {"progress": [], "completion": None, "deviation": None},
                                    "cost_steps": 4}]}
NAMES = ("note", "half", "keep", "flagged")
CONTRACTS = {
    "note": ["appends the text to report[\"notes\"] and prints it"],
    "half": ["half the number of whole cells in a length, metres in"],
    "keep": ["appends a position to STATE[\"path\"]; returns a count"],
    "flagged": ["whether the episode has ended"],
    "FLAGS": ["ended: a tool answered that the episode is over"],
    "CELL": ["the side of a cell, metres"],
}


@pytest.fixture
def released(tmp_path):
    directory = tmp_path / "L"
    directory.mkdir()
    (directory / "jars.py").write_text(LIBRARY, encoding="utf-8")
    (directory / "package.json").write_text(json.dumps({"schema": 1, "name": "jar_lids", "files": ["jars.py"]}), encoding="utf-8")
    (directory / "skill_model.json").write_text(json.dumps(ENTRIES), encoding="utf-8")
    (directory / "README.md").write_text("# jar lids\n\nturn_lid turns a lid.\n", encoding="utf-8")
    return directory


def test_the_cut_takes_the_named_functions_and_the_statements_they_read_and_leaves_the_tables_with_the_library():
    cut = common_package.cut(LIBRARY, NAMES)
    common = ast.parse(cut["as_it_stands"])
    assert [node.name for node in common.body if isinstance(node, ast.FunctionDef)] == list(NAMES)
    bound = [target.id for node in common.body if isinstance(node, ast.Assign) for target in node.targets]
    assert bound == ["FLAGS", "CELL"]                      # in the order of the source; `report` and `STATE` stay
    assert any(isinstance(node, ast.Import) for node in common.body)
    rest = ast.parse(cut["library"])
    assert [node.name for node in rest.body if isinstance(node, ast.FunctionDef)] == ["turn_lid", "lid_candidates"]
    assert [target.id for node in rest.body if isinstance(node, ast.Assign) for target in node.targets] == ["report", "STATE", "LID_TRIES"]
    assert cut["tables"] == {"report": ["notes"], "STATE": ["observations", "path"]}


def test_what_stays_in_the_library_is_its_source_with_the_moved_lines_taken_out_and_nothing_else_changed():
    cut = common_package.cut(LIBRARY, NAMES)
    kept = cut["library"].splitlines()
    original = LIBRARY.splitlines()
    # every line that stays is a line of the source, in its order; the comments above a moved statement stay
    position = 0
    for line in kept:
        position = original.index(line, position) + 1
    assert "# ---- session 0098: the grid of the shelf (run 0401: 3 cm was too coarse)" in kept
    assert "CELL = 0.02" not in kept and "def note(text):" not in kept


def test_a_cut_that_is_not_closed_is_refused():
    with pytest.raises(ValueError, match="turn_lid"):
        common_package.cut(LIBRARY + "\n\ndef leaky():\n    return turn_lid(None, None)\n", (*NAMES, "leaky"))
    with pytest.raises(ValueError, match="nowhere"):
        common_package.cut(LIBRARY, (*NAMES, "nowhere"))


def test_cleaning_removes_every_comment_and_changes_no_code():
    cut = common_package.cut(LIBRARY, NAMES)
    cleaned = common_package.without_comments(cut["as_it_stands"])
    assert "#" not in cleaned
    assert ast.dump(ast.parse(cleaned)) == ast.dump(ast.parse(cut["as_it_stands"]))
    assert "run 0407" in cut["as_it_stands"] and "run 0407" not in cleaned
    # a `#` inside a string is not a comment
    assert common_package.without_comments('def f():\n    return "a # b"  # gone\n') == 'def f():\n    return "a # b"\n'


def test_a_docstring_in_a_cut_function_is_refused():
    with pytest.raises(ValueError, match="docstring"):
        common_package.cut(LIBRARY + '\n\ndef told():\n    """Run 0400 failed here."""\n    return 1\n', (*NAMES, "told"))


def test_the_common_text_carries_the_contracts_as_comments_and_the_same_code():
    cut = common_package.cut(LIBRARY, NAMES)
    text = common_package.common_text(cut, CONTRACTS)
    assert ast.dump(ast.parse(text)) == ast.dump(ast.parse(cut["as_it_stands"]))
    lines = text.splitlines()
    assert lines[lines.index("def half(value):") - 1] == "# half the number of whole cells in a length, metres in"
    assert lines[lines.index("CELL = 0.02") - 1] == "# the side of a cell, metres"
    assert "session 0098" not in text and "run 0407" not in text
    assert text.startswith(common_package.HEADER)


def test_a_contract_is_asked_for_every_function_and_none_for_what_is_not_there():
    cut = common_package.cut(LIBRARY, NAMES)
    with pytest.raises(ValueError, match="half"):
        common_package.common_text(cut, {name: lines for name, lines in CONTRACTS.items() if name != "half"})
    with pytest.raises(ValueError, match="gone"):
        common_package.common_text(cut, {**CONTRACTS, "gone": ["nothing"]})


def test_the_library_laid_out_beside_the_common_file_is_the_same_frozen_implementation(released, tmp_path):
    target = tmp_path / "laid"
    record = common_package.relayout(released, target, names=NAMES, contracts=CONTRACTS)
    assert json.loads((target / "package.json").read_text())["files"] == ["common.py", "jars.py"]
    assert library.implementations(target) == library.implementations(released) == record["implementations"]
    assert skill_package.check_package(target)["problems"] == []
    assert (target / "README.md").read_bytes() == (released / "README.md").read_bytes()
    assert (target / "skill_model.json").read_bytes() == (released / "skill_model.json").read_bytes()
    assert record["functions"] == {"common": list(NAMES), "library": ["turn_lid", "lid_candidates"]}
    assert record["every_function_is_the_same"] is True
    assert record["common_sha256"] == common_package.sha256_text((target / "common.py").read_text())
    # the two files assemble to a source that defines what the one file defined
    one = {node.name for node in ast.parse(LIBRARY).body if isinstance(node, ast.FunctionDef)}
    two = {name for file in skill_package.load_package(target).files for name in file.functions}
    assert one == two


def test_an_empty_library_has_the_same_common_file_an_empty_catalog_and_the_tables_the_helpers_use(released, tmp_path):
    laid, empty = tmp_path / "laid", tmp_path / "empty"
    common_package.relayout(released, laid, names=NAMES, contracts=CONTRACTS)
    record = common_package.empty_library(released, empty, names=NAMES, contracts=CONTRACTS)
    assert (empty / "common.py").read_bytes() == (laid / "common.py").read_bytes()
    assert skill_package.shared_entries(empty) == {}
    assert json.loads((empty / "skill_model.json").read_text()) == {"schema": 1, "skills": []}
    checked = skill_package.check_package(empty)
    assert checked["problems"] == [] and checked["open_names"] == []
    state = ast.parse((empty / common_package.STATE_FILE).read_text())
    tables = {node.targets[0].id: ast.literal_eval(node.value) for node in state.body if isinstance(node, ast.Assign)}
    assert tables == {"report": {"notes": []}, "STATE": {"path": [], "observations": 0}}
    text = "".join((empty / name).read_text() for name in ("common.py", common_package.STATE_FILE, "README.md", "skill_model.json"))
    for word in ("jar", "lid", "0412", "session"):
        assert word not in text.replace("valid", ""), word
    assert record["common_sha256"] == common_package.sha256_text((empty / "common.py").read_text())


def test_a_changed_common_file_is_told(released, tmp_path):
    laid = tmp_path / "laid"
    record = common_package.relayout(released, laid, names=NAMES, contracts=CONTRACTS)
    assert common_package.common_unchanged(laid, record["common_sha256"]) is True
    (laid / "common.py").write_text((laid / "common.py").read_text() + "\nEXTRA = 1\n", encoding="utf-8")
    assert common_package.common_unchanged(laid, record["common_sha256"]) is False


def test_a_helper_that_calls_a_public_tool_is_usable_when_the_tool_is_named(released, tmp_path):
    source = (released / "jars.py").read_text() + "\n\ndef where():\n    return get_robot_state()\n"
    (released / "jars.py").write_text(source, encoding="utf-8")
    names, contracts = (*NAMES, "where"), {**CONTRACTS, "where": ["the robot state"]}
    with pytest.raises(ValueError, match="get_robot_state"):
        common_package.empty_library(released, tmp_path / "refused", names=names, contracts=contracts)
    record = common_package.empty_library(released, tmp_path / "empty", names=names, contracts=contracts, tool_names=("get_robot_state",))
    assert record["functions"][-1] == "where"
