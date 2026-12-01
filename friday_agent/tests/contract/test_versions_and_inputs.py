"""Contract, plan section 9.2, row "versions and inputs".

The program, the monitors and the tool list run as one fixed version. After a
change of any part, what was validated before no longer holds. Where something
that is needed to tell is missing, the answer stays unknown: a validation that
does not say for which bundle or where its record is counts as none, and a run
with a part that cannot be named does not start.
"""

from __future__ import annotations

import pytest

from contract_sources import MOVE, PROGRESS_MONITOR
from friday_agent import versions
from friday_agent.api import tool_registry
from friday_agent.monitor_source import declare_monitor
from friday_agent.run import RunRefused, episode_manifest
from support import Counting, Rig, events_named, run_program, spec_for, untouched, valid_spec

NAME = "joint_progress"
# One change per part of the bundle, and the entries of the manifest that tell it.
CHANGES = {
    "program": ({"program": MOVE.replace("0.04", "0.08")}, {"program_hash"}),
    "monitor code": ({"code": PROGRESS_MONITOR.replace('"opening"', '"closing"')}, {"monitors"}),
    "monitor threshold": ({"angle": 0.06}, {"monitors"}),
    "tool list": ({"without_tool": True}, {"tools", "tool_list_hash"}),
}


def _rig(tmp_path, *, code=PROGRESS_MONITOR, angle=0.02, status=None, without_tool=False) -> Rig:
    spec = spec_for(
        {"min_frames": 3, "angle_rad": angle}, validation_status=status or {"state": "unvalidated"}
    )
    rig = Rig(tmp_path, monitors=((spec, declare_monitor(code)),))
    if without_tool:
        rig.adapter.get_controller_metadata = None  # upstream registers an extension only when it is callable
    return rig


def _candidate(tmp_path, *, program=MOVE, **rig_options) -> tuple[Rig, str, dict]:
    rig = _rig(tmp_path, **rig_options)
    return rig, program, episode_manifest(adapter=rig.adapter, program_source=program)


@pytest.mark.parametrize("part", list(CHANGES))
def test_a_change_of_one_part_gives_another_bundle_and_the_same_parts_give_the_same(tmp_path, part):
    change, told_by = CHANGES[part]
    _, _, base = _candidate(tmp_path)
    _, _, again = _candidate(tmp_path)
    _, _, changed = _candidate(tmp_path, **change)

    assert again == base
    assert {key for key in base if base[key] != changed[key]} == told_by | {"bundle_hash"}


@pytest.mark.parametrize("part", list(CHANGES))
def test_what_was_validated_for_one_bundle_does_not_hold_after_a_change_of_any_part(tmp_path, part):
    change, _ = CHANGES[part]
    bundle = _candidate(tmp_path)[2]["bundle_hash"]
    status = {"state": "validated", "bundle_hash": bundle, "ref": "validation/0001.json"}

    rig, program, _ = _candidate(tmp_path, status=status)
    report = run_program(rig, program, require_validated=True)
    assert report.valid and report.manifest["bundle_hash"] == bundle
    assert events_named(rig, "run_manifest")[0]["validation"] == {NAME: "validated"}

    rig, program, _ = _candidate(tmp_path, status=status, **change)
    with pytest.raises(RunRefused) as refused:
        run_program(rig, program, require_validated=True)
    assert refused.value.reasons == (f"monitor_not_validated:{NAME}:stale",)
    assert untouched(rig)

    # Where validation is not required the changed bundle runs, and its record says what the validation is worth.
    assert run_program(rig, program).valid
    assert events_named(rig, "run_manifest")[0]["validation"] == {NAME: "stale"}


@pytest.mark.parametrize(
    "without",
    ["bundle_hash", "ref", "state"],
)
def test_a_validation_that_leaves_out_what_is_needed_to_check_it_counts_as_none(tmp_path, without):
    bundle = _candidate(tmp_path)[2]["bundle_hash"]
    status = {"state": "validated", "bundle_hash": bundle, "ref": "validation/0001.json"}
    del status[without]

    rig, program, manifest = _candidate(tmp_path, status=status)
    assert manifest["bundle_hash"] == bundle
    with pytest.raises(RunRefused) as refused:
        run_program(rig, program, require_validated=True)
    assert refused.value.reasons == (f"monitor_not_validated:{NAME}:unvalidated",)
    assert untouched(rig)

    assert run_program(rig, program).valid
    assert events_named(rig, "run_manifest")[0]["validation"] == {NAME: "unvalidated"}


def test_the_bundle_in_the_public_record_names_every_part_that_ran(tmp_path):
    rig, program, before = _candidate(tmp_path)
    spec, monitor = rig.adapter.monitors[0]

    report = run_program(rig, program)

    manifest = events_named(rig, "run_manifest")[0]["manifest"]
    assert manifest == report.manifest == before
    assert manifest["program_hash"] == versions.text_hash(program)
    assert manifest["monitors"] == (
        {"name": NAME, "spec_hash": spec.content_hash(), "code_hash": versions.text_hash(monitor.source)},
    )
    # The tools as upstream registers them for an open episode, on a rig of the same kind
    # (without the monitor: one that is declared by its source runs only under the run entry).
    other = Rig(tmp_path)
    other.reset()
    registered = other.api().register_tools(tool_registry()).all_specs(public_only=True)
    assert manifest["tools"] == versions.tool_entries(registered)
    assert manifest["tool_list_hash"] == versions.canonical_hash(manifest["tools"])
    assert manifest["framework"] == versions.framework_version()
    assert manifest["upstream"] == versions.upstream_version()
    body = {key: value for key, value in manifest.items() if key != "bundle_hash"}
    assert manifest["bundle_hash"] == versions.canonical_hash(body)
    # The monitor rows of the episode carry the declaration that the bundle names.
    assert {row["spec_hash"] for row in rig.recorder.monitors} == {spec.content_hash()}


def test_a_run_with_a_part_that_cannot_be_named_does_not_start(tmp_path):
    rig = Rig(tmp_path, monitors=((valid_spec(), Counting()),))  # a monitor that carries no source

    with pytest.raises(ValueError, match="cannot be versioned"):
        run_program(rig, MOVE)

    assert untouched(rig)
