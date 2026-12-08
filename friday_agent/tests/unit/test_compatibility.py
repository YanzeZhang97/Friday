"""A shared library is checked for the names its code reads before it is taken (framework 0.46.0; PROJECT.md D117).

In the first sequence that ran with the fifth version of the cycle's harness a candidate of the Curator read
``isinstance``, which no program was given then. The host had computed the open name when the candidate was handed over
and did not use it; the Curator was given no text that says which names a program has; and both sessions that adapted a
copy of a part to the candidate were refused for a name of the library. These tests hold the check that is now made
where the code is written: each missing name with the function that reads it, the texts a Curator is given, what the
host keeps of the check apart from any evidence of behaviour, and that a cycle whose registration does not name the
term is told what it was told.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from friday_agent import compatibility, cycle_five, cycle_four, cycle_three, learning_cycle, quality_feedback, quality_principles, shared_round, skill_package
from friday_agent.isolation.loading import executor_names

TOOLS = ("get_observation", "mask_to_point_cloud", "perception.segment")
CLEAN = '''import math
LIB_STEP = 0.01


def lib_points(mask):
    cloud = mask_to_point_cloud(mask)
    return [point for point in cloud if isinstance(point, (list, tuple))]


def lib_room(support, items):
    seen = lib_points(get_observation())
    return {"room": len(items) < math.floor(support["length"] / LIB_STEP), "seen": len(seen), "found": perception.segment("x")}
'''


def _package(root: Path, name: str, sources: dict[str, str]) -> Path:
    package = root / name
    package.mkdir(parents=True)
    for file, text in sources.items():
        (package / file).write_text(text, encoding="utf-8")
    (package / "skill_model.json").write_text(json.dumps({"schema": 1, "skills": []}), encoding="utf-8")
    (package / "README.md").write_text("# A library\n", encoding="utf-8")
    (package / "package.json").write_text(json.dumps({"schema": 1, "name": name, "files": list(sources)}), encoding="utf-8")
    return package


# ----------------------------------------------------------------------------------- the check
def test_a_package_that_reads_only_what_it_defines_and_what_every_program_has_is_compatible(tmp_path):
    found = compatibility.missing_names(_package(tmp_path, "lib", {"library.py": CLEAN}), TOOLS)
    assert found == {"read": True, "problems": [], "functions": {}, "top_level": [], "names": [], "functions_read": 2}
    assert compatibility.refusals(found) == []
    kept = compatibility.record(found, TOOLS)
    assert kept["checked"] is True and kept["compatible"] is True and kept["missing"] == [] and kept["functions_read"] == 2
    assert kept["rule"] == compatibility.RULE and kept["names_added_by_the_framework"] == ["isinstance"] and "nothing was run" in kept["what"] and "says nothing of behaviour" in kept["what"]
    # Without the tools a program has, the same package reads names nothing gives it: the check is made against what a program is given.
    assert compatibility.missing_names(tmp_path / "lib")["names"] == ["get_observation", "mask_to_point_cloud", "perception"]


def test_each_missing_name_is_told_with_the_function_that_reads_it_and_the_line(tmp_path):
    source = CLEAN + '''

def lib_after(removed, scale=1.0):
    if hasattr(removed, "get"):
        removed = removed.get("centre")
    def nested(value):
        return task_scale(value) * scale
    return [nested(item) for item in removed if (lambda z: type(z))(item)]


def lib_fine(x):
    removed = sorted(x)
    return removed
'''
    second = "LIB_TABLE = other_table\n\n\ndef lib_late(x, y=default_y):\n    return lib_fine(x) + KeyError\n"
    found = compatibility.missing_names(_package(tmp_path, "lib", {"library.py": source, "more.py": second}), TOOLS)
    assert found["read"] is True and found["functions_read"] == 5
    assert found["names"] == ["KeyError", "default_y", "hasattr", "other_table", "task_scale", "type"]
    after = found["functions"]["lib_after"]
    # A name read in a nested function, a lambda or a comprehension is a name the function reads; a parameter, a local and a name of the package are none.
    assert (after["file"], after["line"]) == ("library.py", 15) and after["missing"] == [{"name": "hasattr", "line": 16}, {"name": "task_scale", "line": 19}, {"name": "type", "line": 20}]
    # A line is a line of the file the function is in, not of the files read together.
    assert found["functions"]["lib_late"] == {"file": "more.py", "line": 4, "missing": [{"name": "KeyError", "line": 5}]}
    assert set(found["functions"]) == {"lib_after", "lib_late"}
    # A statement outside every function, and the default of a parameter, are read when the file is loaded: they belong to no function.
    assert found["top_level"] == [{"file": "more.py", "line": 4, "name": "default_y"}, {"file": "more.py", "line": 1, "name": "other_table"}]

    lines = compatibility.refusals(found)
    assert len(lines) == 4
    assert lines[0].startswith("package/library.py: the function `lib_after` (line 15) reads `hasattr` (line 16), `task_scale` (line 19), `type` (line 20), which the package does not define and no program is given")
    assert "Correct it in `lib_after`" in lines[0] and "`api.md` lists the names a program has" in lines[0] and "whether or not that task calls the function" in lines[0]
    assert lines[1].startswith("package/more.py: the function `lib_late` (line 4) reads `KeyError` (line 5)")
    assert lines[2].startswith("package/more.py, line 4: a statement outside every function reads `default_y`") and lines[3].startswith("package/more.py, line 1: a statement outside every function reads `other_table`")
    kept = compatibility.record(found, TOOLS)
    assert kept["compatible"] is False and [item["function"] for item in kept["missing"]] == ["lib_after", "lib_late", None, None]
    assert kept["missing"][0] == {"function": "lib_after", "file": "library.py", "line": 15, "names": ["hasattr", "task_scale", "type"]}
    # The rule is the one the program of a task is checked by: what it finds missing is what the package's own check called open names.
    assert skill_package.check_package(tmp_path / "lib", None, TOOLS)["open_names"] == found["names"]


def test_the_check_of_a_program_itself_on_the_package_alone_says_the_same(tmp_path):
    """What a later task faces is the check of a program on the package and its own code as one source; with a program that defines nothing, that check and the reading by function agree."""
    clean = _package(tmp_path, "clean", {"library.py": CLEAN})
    assert compatibility.program_check(clean, TOOLS) is None
    assert compatibility.record(compatibility.missing_names(clean, TOOLS), TOOLS, None)["the_check_of_a_program_on_the_package_with_a_program_that_defines_nothing"] == "passes"
    bad = _package(tmp_path, "bad", {"library.py": CLEAN + "\n\ndef lib_after(x):\n    return hasattr(x, 'get') and task_scale(x)\n"})
    found, alone = compatibility.missing_names(bad, TOOLS), compatibility.program_check(bad, TOOLS)
    assert alone.startswith("the program reads names that nothing gives it: " + ", ".join(found["names"]) + ".") and found["names"] == ["hasattr", "task_scale"]
    # The names are told once, with the function that reads them; the words of the check of a program are kept on the host.
    lines = compatibility.refusals(found, alone)
    assert len(lines) == 1 and lines[0].startswith("package/library.py: the function `lib_after`") and "the program reads names" not in lines[0]
    kept = compatibility.record(found, TOOLS, alone)
    assert kept["compatible"] is False and kept["the_check_of_a_program_on_the_package_with_a_program_that_defines_nothing"] == alone
    # Were the reading by function to find nothing where the check of a program refuses, the package would still not be taken.
    silent = {"read": True, "problems": [], "functions": {}, "top_level": [], "names": [], "functions_read": 1}
    told = compatibility.refusals(silent, "the program reads names that nothing gives it: x.")
    assert told == ["package: loaded with a program that defines nothing, the package is refused by the check the program of every task is put to: the program reads names that nothing gives it: x."]
    assert compatibility.record(silent, TOOLS, "refused")["compatible"] is False and compatibility.record(silent, TOOLS)["compatible"] is True
    assert compatibility.program_check(tmp_path / "none", TOOLS) is None      # a package that cannot be read is refused by its own check


def test_a_package_that_cannot_be_read_is_told_as_unread_and_the_check_of_the_package_says_why(tmp_path):
    package = _package(tmp_path, "lib", {"library.py": "def f(:\n"})
    found = compatibility.missing_names(package, TOOLS)
    assert found["read"] is False and found["names"] == [] and found["problems"]
    assert compatibility.record(found)["checked"] is False and compatibility.record(found)["compatible"] is False
    assert compatibility.missing_names(tmp_path / "none")["read"] is False


def test_isinstance_is_among_the_names_every_program_has():
    names = executor_names()
    assert "isinstance" in names["builtins"] and names["added"] == ("isinstance",)


# ----------------------------------------------------------------------------------- what a Curator is told
def _curator() -> str:
    tasks = {"t12": {"language": "<i>", "earlier": {}, "records": {"r1": None}, "preferences": []}}
    limits = {"runs": 12, "proposer_requests": 1, "sessions_after_this": 2, "adaptations": 2}
    text = learning_cycle.curator_text(version="L0", package_files=("README.md",), tasks=tasks, history=(), allowance_tokens=1, quality=quality_principles.block((), 2), second=True,
                                       asking=quality_feedback.by_rule_text(), trigger=cycle_four.CURATOR_TRIGGER, limits=limits)
    text = cycle_four.curator_text(cycle_three.curator_text(text, comparing=False), {"candidates": 3, "earlier": False, "second": None, "repair_left": True})
    return cycle_five.curator_text(text, {"request_left": True})


def test_the_task_of_a_curator_names_api_md_and_the_check_and_is_what_it_was_without_the_term():
    plain = _curator()
    told = compatibility.curator_text(plain)
    assert compatibility.GIVEN_LINE not in plain and "api.md" not in plain
    assert told.replace(compatibility.GIVEN_LINE, "") == plain and told.count(compatibility.GIVEN_LINE) == 1
    assert told.index(compatibility.GIVEN_LINE) < told.index(compatibility.GIVEN_MARK)
    for words in ("the built-in\n  names, the data classes, the one import", "with the function and the name", "reads names and runs nothing", "compatible, with its behaviour unverified"):
        assert words in compatibility.GIVEN_LINE
    with pytest.raises(ValueError, match="api.md"):
        compatibility.curator_text("a text that lists no guide")


def test_section_12_of_the_guide_tells_the_rule_of_the_check_in_the_copy_a_curator_is_given():
    plain = shared_round.shared_guide(("library.py",))
    told = compatibility.guide_text(plain)
    assert "A function the package calls and does not define has to be\n  defined by every task." in plain and "a function the task defines under a name of its own that the shared code calls" in plain
    assert "has to be\n  defined by every task" not in told and "that the shared code calls" not in told
    assert "A function of the package reads only names the package defines" in told and "says which function and which name" in told
    assert "no function of it reads a name that nothing gives it" in told
    # Nothing else of the guide is changed.
    back = told
    for old, new, _what in compatibility.GUIDE_SWAPS:
        back = back.replace(new, old)
    assert back == plain
    with pytest.raises(ValueError, match="changes"):
        compatibility.guide_text(told)       # a text that was changed once holds none of the old sentences


def test_the_workspace_of_a_curator_holds_api_md_only_where_it_is_given(tmp_path):
    library_dir = _package(tmp_path, "L0", {"library.py": CLEAN})
    part = tmp_path / "part"
    part.mkdir()
    (part / "program.py").write_text("result = 1\n", encoding="utf-8")
    tasks = {"t12": {"language": "Put the bowl on the plate", "part": part, "records": {}, "feedback": {}}}
    common = dict(version="L0", library_dir=library_dir, tasks=tasks, traces={}, skill_guide="# The guide\n", trigger="local_revision_may_transfer", history=(), allowance_tokens=900_000)
    plain = learning_cycle.prepare_curator(workspace=tmp_path / "w1", session_dir=tmp_path / "s1", session="0031", **common)
    given = learning_cycle.prepare_curator(workspace=tmp_path / "w2", session_dir=tmp_path / "s2", session="0032", api_text="# The Python a program may use\n\nthese built-in names: `isinstance`\n", **common)
    assert not (tmp_path / "w1" / "api.md").exists() and "api_given_sha256" not in plain
    assert (tmp_path / "w2" / "api.md").read_text().startswith("# The Python a program may use") and len(given["api_given_sha256"]) == 64
    first, second = (tmp_path / "w1" / "task.md").read_text(), (tmp_path / "w2" / "task.md").read_text()
    assert second.replace(compatibility.GIVEN_LINE, "") == first and "api.md" in {entry["path"] for entry in given["files"]}


# ----------------------------------------------------------------------------------- compatibility is told apart from behaviour
ENTRY = {"name": "lib_room", "is": "a function", "file": "library.py", "version": "abcdef012345", "since": "L1", "depends_on": ["lib_points"], "from": "put the bowl on the plate", "evidence": {}}
CHECKED = {"checked": True, "compatible": True, "rule": compatibility.RULE, "framework_version": "0.46.0", "names_given_sha256": "ab" * 32, "library": "L1"}


def test_library_scope_tells_a_compatible_entry_that_no_run_checked_as_compatible_with_its_behaviour_unverified():
    plain = cycle_five.scope_text([ENTRY])
    told = cycle_five.scope_text([{**ENTRY, "compatibility": CHECKED}])
    assert "  - no run was made to check it in any task." in plain and "compatibility" not in plain and "unverified" not in plain
    assert f"  - {compatibility.COMPATIBLE_LINE}\n  - {compatibility.UNVERIFIED_LINE}" in told and "no run was made to check it in any task" in told
    assert "runs nothing and says nothing of what the code does" in compatibility.COMPATIBLE_LINE
    # An entry with evidence keeps its evidence as it is told, and the line on the check of names stands beside it.
    with_evidence = {**ENTRY, "evidence": {"put the bowl on the plate": {"status": "used", "starts": ["d51"]}}}
    both = cycle_five.scope_text([{**with_evidence, "compatibility": CHECKED}])
    assert compatibility.COMPATIBLE_LINE in both and compatibility.UNVERIFIED_LINE not in both
    assert both.replace(f"  - {compatibility.COMPATIBLE_LINE}\n", "") == cycle_five.scope_text([with_evidence])


def test_the_frontier_tells_the_check_of_names_beside_the_code_of_a_version():
    entry = {"id": "t1-c1", "name": "room", "kind": "check", "task": "t1", "session": "0146", "proposed_with_library": "L0", "callable": "lib_room",
             "prediction": {"when_needed": "w", "responsibility": "r", "caller_decides": "c", "records": []}, "evidence": {}, "uses": {}, "reviews": [], "rounds": [], "withdrawn": None,
             "versions": [{"library": "L1", "name": "lib_room", "file": "library.py", "is": "a function", "implementation_sha256": "ab" * 32, "depends_on": []}]}
    plain = cycle_four.frontier_text({"t1-c1": entry}, languages={"t1": "put the bowl on the plate"})
    checked = {**entry, "versions": [{**entry["versions"][0], "compatibility": CHECKED}]}
    told = cycle_four.frontier_text({"t1-c1": checked}, languages={"t1": "put the bowl on the plate"})
    assert "compatibility" not in plain
    assert told.replace(f"- {compatibility.COMPATIBLE_LINE}\n- {compatibility.UNVERIFIED_LINE}\n", "") == plain
