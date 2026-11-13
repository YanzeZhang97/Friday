"""Version manifest: what fixes the whole version of a run and what a validation is tied to."""

from __future__ import annotations

import hashlib
import importlib.metadata
from pathlib import Path

import pytest
from cap_harness.registry import ToolRegistry

import friday_agent
from friday_agent import versions
from friday_agent.monitor_source import load_monitor
from support import valid_spec

PROGRAM = "state = get_robot_state()\nresult = len(state.joint_positions)\n"
MONITOR = (
    "def monitor(public_observation, action_intent, public_receipt, short_term_state):\n"
    "    return {'goal_status': 'not_supported', 'progress_status': 'opening',\n"
    "            'deviation_events': (), 'evidence_refs': (), 'request': 'continue'}\n"
)
FRAMEWORK = {"name": "friday_agent", "version": "0.1.0", "code_hash": "f" * 64}
UPSTREAM = {"name": "cap_harness", "version": "0.1.0", "code_hash": "c" * 64}


def _tools(doc: str = "Read the joints."):
    def get_robot_state(arm="primary"):
        return None

    def step(action, *, repeat=1):
        """Send one control period."""

    get_robot_state.__doc__ = doc
    registry = ToolRegistry()
    registry.register(get_robot_state, name="get_robot_state", layer="shared_atomic", capability="state", public=True)
    registry.register(step, name="step", layer="shared_atomic", capability="control", public=True)
    return registry.all_specs(public_only=True)


def _manifest(**changes):
    parts = dict(
        program_source=PROGRAM,
        monitors=((valid_spec(), load_monitor(MONITOR)),),
        tool_specs=_tools(),
        framework=FRAMEWORK,
        upstream=UPSTREAM,
    )
    parts.update(changes)
    return versions.build_manifest(**parts)


def test_text_hash_is_the_sha256_of_the_utf8_text():
    assert versions.text_hash("été\n") == hashlib.sha256("été\n".encode()).hexdigest()


def test_tree_hash_follows_content_and_names_of_python_files_only(tmp_path):
    (tmp_path / "pkg" / "sub").mkdir(parents=True)
    (tmp_path / "pkg" / "a.py").write_text("A = 1\n")
    (tmp_path / "pkg" / "sub" / "b.py").write_text("B = 2\n")
    first = versions.tree_hash(tmp_path / "pkg")

    (tmp_path / "pkg" / "__pycache__").mkdir()
    (tmp_path / "pkg" / "__pycache__" / "a.cpython-312.py").write_text("compiled\n")
    (tmp_path / "pkg" / "notes.txt").write_text("not code\n")
    assert versions.tree_hash(tmp_path / "pkg") == first

    (tmp_path / "pkg" / "sub" / "b.py").write_text("B = 3\n")
    changed = versions.tree_hash(tmp_path / "pkg")
    assert changed != first

    (tmp_path / "pkg" / "sub" / "b.py").rename(tmp_path / "pkg" / "sub" / "c.py")
    assert versions.tree_hash(tmp_path / "pkg") not in (first, changed)


def test_tree_hash_keeps_file_boundaries(tmp_path):
    """Moving text from the end of one file to the start of the next is a change."""
    one, two = tmp_path / "one", tmp_path / "two"
    for root, (a, b) in ((one, ("X = 1\nY = 2\n", "Z = 3\n")), (two, ("X = 1\n", "Y = 2\nZ = 3\n"))):
        root.mkdir()
        (root / "a.py").write_text(a)
        (root / "b.py").write_text(b)
    assert versions.tree_hash(one) != versions.tree_hash(two)


def test_tree_hash_refuses_a_directory_without_code(tmp_path):
    with pytest.raises(ValueError, match="no Python source"):
        versions.tree_hash(tmp_path)


def test_framework_version_is_the_declared_version_and_the_hash_of_the_package_code():
    found = versions.framework_version()
    assert found == {
        "name": "friday_agent",
        "version": friday_agent.FRAMEWORK_VERSION,
        "code_hash": versions.tree_hash(Path(friday_agent.__file__).parent),
    }


def test_upstream_version_is_the_installed_cap_harness_and_the_hash_of_its_code():
    import cap_harness

    found = versions.upstream_version()
    assert found == {
        "name": "cap_harness",
        "version": importlib.metadata.version("cap_harness"),
        "code_hash": versions.tree_hash(Path(cap_harness.__file__).parent),
    }


def test_tool_entries_describe_each_public_tool_by_name_interface_and_documentation():
    entries = versions.tool_entries(_tools())
    assert [entry["name"] for entry in entries] == ["get_robot_state", "step"]
    assert entries[0] == {
        "name": "get_robot_state",
        "layer": "shared_atomic",
        "capability": "state",
        "signature": "get_robot_state(arm='primary')",
        "doc_hash": versions.text_hash("Read the joints."),
    }
    assert entries[1]["signature"] == "step(action, *, repeat=1)"
    reworded = versions.tool_entries(_tools(doc="Read the joints of one arm."))
    assert reworded[0]["doc_hash"] != entries[0]["doc_hash"]
    assert reworded[1] == entries[1]


def test_manifest_names_every_part_of_the_bundle():
    spec = valid_spec()
    manifest = _manifest()
    assert manifest["program_hash"] == versions.text_hash(PROGRAM)
    assert manifest["monitors"] == (
        {"name": spec.name, "spec_hash": spec.content_hash(), "code_hash": versions.text_hash(MONITOR)},
    )
    assert manifest["tools"] == versions.tool_entries(_tools())
    assert manifest["tool_list_hash"] == versions.canonical_hash(manifest["tools"])
    assert manifest["framework"] == FRAMEWORK
    assert manifest["upstream"] == UPSTREAM
    body = {key: value for key, value in manifest.items() if key != "bundle_hash"}
    assert manifest["bundle_hash"] == versions.canonical_hash(body)


@pytest.mark.parametrize(
    "changes",
    [
        {"program_source": PROGRAM + "result = result + 0\n"},
        {"monitors": ((valid_spec(window_and_conditions={"min_frames": 4, "angle_rad": 0.5}), load_monitor(MONITOR)),)},
        {"monitors": ((valid_spec(), load_monitor(MONITOR + "\n")),)},
        {"monitors": ()},
        {"tool_specs": _tools(doc="Read the joints of one arm.")},
        {"framework": {**FRAMEWORK, "code_hash": "0" * 64}},
        {"upstream": {**UPSTREAM, "code_hash": "0" * 64}},
        {"upstream": {**UPSTREAM, "version": "0.1.1"}},
    ],
    ids=["program", "monitor-threshold", "monitor-code", "monitor-removed", "tool-doc", "framework", "upstream-code", "upstream-version"],
)
def test_any_change_of_a_part_changes_the_bundle_hash(changes):
    assert _manifest(**changes)["bundle_hash"] != _manifest()["bundle_hash"]


def test_the_order_of_the_monitors_is_part_of_the_bundle():
    """When two monitors ask for the same kind of thing on one step, the first declared is acted on."""
    first = (valid_spec(name="a"), load_monitor(MONITOR))
    second = (valid_spec(name="b"), load_monitor(MONITOR))
    assert (
        _manifest(monitors=(first, second))["bundle_hash"] != _manifest(monitors=(second, first))["bundle_hash"]
    )


def test_what_was_established_about_a_monitor_does_not_change_the_bundle():
    validated = valid_spec(validation_status={"state": "validated", "bundle_hash": "1" * 64, "ref": "v/1.md"})
    assert _manifest(monitors=((validated, load_monitor(MONITOR)),)) == _manifest()


def test_manifest_defaults_to_the_installed_framework_and_upstream():
    manifest = versions.build_manifest(program_source=PROGRAM, monitors=(), tool_specs=_tools())
    assert manifest["framework"] == versions.framework_version()
    assert manifest["upstream"] == versions.upstream_version()


def test_manifest_refuses_a_monitor_whose_code_cannot_be_versioned():
    def plain(public_observation, action_intent, public_receipt, short_term_state):
        return {}

    with pytest.raises(ValueError, match="joint_progress.*not loaded from source"):
        _manifest(monitors=((valid_spec(), plain),))


def test_manifest_refuses_an_empty_program():
    with pytest.raises(ValueError, match="program"):
        _manifest(program_source="  \n")


def test_a_validation_holds_for_the_bundle_it_names_and_for_no_other():
    bundle = _manifest()["bundle_hash"]
    validated = valid_spec(validation_status={"state": "validated", "bundle_hash": bundle, "ref": "verify/0001.md"})
    assert versions.validation_state(validated, bundle) == "validated"
    assert versions.validation_state(validated, "9" * 64) == "stale"


@pytest.mark.parametrize(
    "status",
    [
        {"state": "unvalidated"},
        {},
        {"state": "validated"},
        {"state": "validated", "bundle_hash": "", "ref": "verify/0001.md"},
        {"state": "validated", "bundle_hash": "BUNDLE"},
        {"state": "rejected", "bundle_hash": "BUNDLE", "ref": "verify/0001.md"},
    ],
    ids=["declared-unvalidated", "empty", "no-bundle", "blank-bundle", "no-ref", "other-state"],
)
def test_a_status_that_cannot_be_tied_to_a_bundle_and_a_record_is_unvalidated(status):
    assert versions.validation_state(valid_spec(validation_status=status), "BUNDLE") == "unvalidated"
