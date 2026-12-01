"""The host's rules of a study of several learning tasks and a sealed comparison (framework 0.32.0; the user's
decisions of 2026-11-26 and 2026-11-27, PROJECT.md D73 to D75): what differs between two versions of the library,
the branch of the comparison and its lock, the record of each boundary between tasks, and the tokens kept for the
comparison. The packages here are made up."""

from __future__ import annotations

import json
import shutil

import pytest
from test_common_package import CONTRACTS, ENTRIES, LIBRARY, NAMES

from friday_agent import common_package, study


@pytest.fixture
def versions(tmp_path):
    released = tmp_path / "released"
    released.mkdir()
    (released / "jars.py").write_text(LIBRARY, encoding="utf-8")
    (released / "package.json").write_text(json.dumps({"schema": 1, "name": "jar_lids", "files": ["jars.py"]}), encoding="utf-8")
    (released / "skill_model.json").write_text(json.dumps(ENTRIES), encoding="utf-8")
    (released / "README.md").write_text("# jar lids\n\nturn_lid turns a lid. Seen to hold on a shelf.\n", encoding="utf-8")
    first = tmp_path / "L0"
    record = common_package.relayout(released, first, names=NAMES, contracts=CONTRACTS)

    def later(name, change):
        target = tmp_path / name
        shutil.copytree(first, target)
        change(target)
        return target

    return first, later, record["common_sha256"]


def test_a_copy_of_a_version_differs_in_nothing(versions):
    first, later, common = versions
    told = study.library_differences(first, later("same", lambda directory: None), common_sha256=common)
    assert told["substantively_unchanged"] is True and told["what_differs"] == [] and told["common_unchanged"] is True


def test_every_kind_of_difference_is_named(versions):
    first, later, common = versions

    def scope(directory):
        (directory / "README.md").write_text((directory / "README.md").read_text() + "Not tried on a table.\n")

    def code(directory):
        (directory / "jars.py").write_text((directory / "jars.py").read_text().replace("LID_TRIES = 3", "LID_TRIES = 4"))

    def withdrawn(directory):
        (directory / "skill_model.json").write_text(json.dumps({"schema": 1, "skills": []}))

    def added(directory):
        entries = json.loads((directory / "skill_model.json").read_text())
        entries["skills"].append({**entries["skills"][0], "name": "turn_lid_back"})
        (directory / "skill_model.json").write_text(json.dumps(entries))

    def helper(directory):
        (directory / "jars.py").write_text((directory / "jars.py").read_text() + "\n\ndef steadier(value):\n    return value\n")

    def comment(directory):
        (directory / "jars.py").write_text((directory / "jars.py").read_text().replace("# learned: three tries", "# use it only on a shelf"))

    expected = {
        "scope": (scope, "the library's documentation"),
        "code": (code, "statements at the top level of the library's sources"),
        "withdrawn": (withdrawn, "a skill of the catalog was withdrawn: turn_lid"),
        "added": (added, "a skill was added to the catalog: turn_lid_back"),
        "helper": (helper, "functions of the library's sources were added: steadier"),
        "comment": (comment, "the comments of the library's sources differ"),
    }
    for name, (change, words) in expected.items():
        told = study.library_differences(first, later(name, change), common_sha256=common)
        assert told["substantively_unchanged"] is False, name
        assert any(words in line for line in told["what_differs"]), (name, told["what_differs"])


def test_a_changed_common_file_is_no_version_of_the_library(versions):
    first, later, common = versions
    changed = later("common", lambda directory: (directory / "common.py").write_text((directory / "common.py").read_text() + "\nEXTRA = 1\n"))
    with pytest.raises(ValueError, match="common"):
        study.library_differences(first, changed, common_sha256=common)


def test_the_branch_is_two_arms_only_when_nothing_of_the_library_differs(versions):
    first, later, common = versions
    same = study.lock_branch(study.library_differences(first, later("same", lambda directory: None), common_sha256=common), first="L0", final="L0")
    assert same["branch"] == "two_arms_four_preparations" and same["arms"] == ["no_library", "L0"] and same["preparations_per_arm"] == 2
    assert same["basis"] == ["the final library is the first one: nothing of its code, its catalog or its documentation differs"]
    other = later("scope", lambda directory: (directory / "README.md").write_text("# jar lids\n\nturn_lid: withdrawn as unreliable.\n"))
    changed = study.lock_branch(study.library_differences(first, other, common_sha256=common), first="L0", final="L1")
    assert changed["branch"] == "three_arms_six_preparations" and changed["arms"] == ["no_library", "L0", "L1"]
    assert changed["basis"] == ["the library's documentation differs"]
    assert changed["once_locked"] == "both preparations of every included arm are completed, whatever an Actor registers, the planner selects or a comparison shows"
    for told in (same, changed):
        assert told["decided_from"] == ["the differences between the two versions of the library", "the registered task and protocol conditions"]
        assert told["exclusion_conditions_registered"] == []


def test_a_final_library_under_another_name_that_differs_in_nothing_is_still_two_arms_and_says_so(versions):
    first, later, common = versions
    told = study.lock_branch(study.library_differences(first, later("same", lambda directory: None), common_sha256=common), first="L0", final="L1")
    assert told["branch"] == "two_arms_four_preparations" and told["arms"] == ["no_library", "L0"]
    with pytest.raises(ValueError, match="differs"):
        study.lock_branch({"substantively_unchanged": False, "what_differs": [], "common_unchanged": True}, first="L0", final="L1")


def test_a_boundary_is_recorded_for_every_task_and_the_next_task_starts_from_the_last_release():
    boundaries: list[dict] = []
    first = study.boundary(boundaries, after="T1", decision="retain", library_version="L0", library_snapshot_sha256="a" * 64, task_part={"session": "0040", "bundle_hash": "b" * 64}, time=10.0)
    assert first["retained_unchanged"] is True and study.library_for_the_next_task(boundaries, initial="L0") == "L0"
    study.boundary(boundaries, after="T1.5", decision="publish", library_version="L1", library_snapshot_sha256="c" * 64, task_part={"session": "0047", "bundle_hash": "d" * 64}, time=20.0)
    assert study.library_for_the_next_task(boundaries, initial="L0") == "L1" and [entry["after"] for entry in boundaries] == ["T1", "T1.5"]
    assert study.library_for_the_next_task([], initial="L0") == "L0"
    with pytest.raises(ValueError, match="T1.5"):
        study.boundary(boundaries, after="T1.5", decision="retain", library_version="L1", library_snapshot_sha256="c" * 64, task_part={"session": "0048", "bundle_hash": "e" * 64}, time=30.0)
    with pytest.raises(ValueError, match="retain"):
        study.boundary(boundaries, after="T2", decision="retain", library_version="L2", library_snapshot_sha256="f" * 64, task_part={"session": "0050", "bundle_hash": "e" * 64}, time=30.0)
    with pytest.raises(ValueError, match="decision"):
        study.boundary(boundaries, after="T2", decision="skip", library_version="L1", library_snapshot_sha256="c" * 64, task_part={"session": "0050", "bundle_hash": "e" * 64}, time=30.0)


def test_a_conditional_session_opens_only_while_the_comparison_stays_paid_for():
    fence = study.fence_tokens(arms=3, preparations_per_arm=2, allowance_tokens=1_000_000)
    assert fence == 6_000_000
    assert study.conditional_session(formal_remaining_tokens=7_000_000, estimate_tokens=700_000, fence_tokens=fence) == {"opens": True, "left_above_the_fence_tokens": 300_000}
    refused = study.conditional_session(formal_remaining_tokens=6_500_000, estimate_tokens=700_000, fence_tokens=fence)
    assert refused == {"opens": False, "short_by_tokens": 200_000}
    # before the branch is locked the fence is that of the larger branch
    assert study.fence_tokens(arms=None, preparations_per_arm=2, allowance_tokens=1_000_000) == 6_000_000


# ------------------------------------------------- the user's revisions of 2026-11-27 13:28 (PROJECT.md D76)
def manifest(directory, **change):
    path = directory / "package.json"
    told = {**json.loads(path.read_text()), **change}
    path.write_text(json.dumps(told, indent=1))


def with_two_sources(tmp_path):
    """A first version whose own code is in two files, so that their order can differ and nothing else."""
    released = tmp_path / "released2"
    released.mkdir()
    (released / "jars.py").write_text(LIBRARY, encoding="utf-8")
    (released / "package.json").write_text(json.dumps({"schema": 1, "name": "jar_lids", "files": ["jars.py"]}), encoding="utf-8")
    (released / "skill_model.json").write_text(json.dumps(ENTRIES), encoding="utf-8")
    (released / "README.md").write_text("# jar lids\n", encoding="utf-8")
    first = tmp_path / "two"
    record = common_package.relayout(released, first, names=NAMES, contracts=CONTRACTS)
    (first / "more.py").write_text("MORE = 1\n", encoding="utf-8")
    manifest(first, files=["common.py", "jars.py", "more.py"])
    return first, record["common_sha256"]


def test_a_change_confined_to_the_manifests_guidance_is_a_difference_the_actor_sees(versions):
    first, later, common = versions
    told = study.library_differences(first, later("notes", lambda directory: manifest(directory, notes="Register turn_lid only on a shelf.")), common_sha256=common)
    assert told["what_differs"] == ["the guidance of the manifest (`package.json`: its notes) differs"]
    assert told["manifest"]["guidance_differs"] is True and told["manifest"]["loading_order_differs"] is False
    assert told["substantively_unchanged"] is False and told["formatting_only"] is False
    assert told["seen_by"] == {"actor": True, "executor": False}


def test_a_change_confined_to_the_order_in_which_the_sources_are_loaded_is_a_difference_of_execution(tmp_path):
    first, common = with_two_sources(tmp_path)
    final = tmp_path / "reordered"
    shutil.copytree(first, final)
    manifest(final, files=["common.py", "more.py", "jars.py"])
    told = study.library_differences(first, final, common_sha256=common)
    assert told["what_differs"] == ["the order in which the sources are loaded differs: common.py, jars.py, more.py against common.py, more.py, jars.py"]
    assert told["manifest"] == {"guidance_differs": False, "loading_order_differs": True, "name_differs": False, "sources": [["common.py", "jars.py", "more.py"], ["common.py", "more.py", "jars.py"]]}
    assert told["functions"] == {"added": [], "changed": [], "removed": []} and told["formatting_only"] is False
    assert told["seen_by"] == {"actor": True, "executor": True}
    assert study.lock_branch(told, first="L0", final="L1")["branch"] == "three_arms_six_preparations"


def test_a_difference_of_formatting_alone_takes_the_larger_branch_and_is_told_as_such(versions):
    first, later, common = versions

    def layout(directory):
        (directory / "jars.py").write_text((directory / "jars.py").read_text().replace("\n\ndef turn_lid", "\n\n\ndef turn_lid"))
        (directory / "skill_model.json").write_text(json.dumps(json.loads((directory / "skill_model.json").read_text()), indent=3))

    told = study.library_differences(first, later("layout", layout), common_sha256=common)
    assert told["what_differs"] == ["the layout of the library's sources differs (no code and no comment does)", "the catalog file is written differently (what it says is the same)"]
    assert told["formatting_only"] is True and told["substantively_unchanged"] is False
    locked = study.lock_branch(told, first="L0", final="L1")
    assert locked["branch"] == "three_arms_six_preparations" and locked["arms"] == ["no_library", "L0", "L1"]
    assert locked["formatting_only"] is True
    assert locked["in_the_report"] == study.FORMATTING_ONLY
    assert "formatting" in study.FORMATTING_ONLY and "conservative" in study.FORMATTING_ONLY


def test_a_comment_that_differs_is_not_formatting_and_another_file_of_the_package_is_uncertain(versions):
    first, later, common = versions
    comment = later("comment", lambda directory: (directory / "jars.py").write_text((directory / "jars.py").read_text().replace("# learned: three tries", "# use it only on a shelf")))
    told = study.library_differences(first, comment, common_sha256=common)
    assert told["what_differs"] == ["the comments of the library's sources differ"] and told["formatting_only"] is False
    extra = later("extra", lambda directory: (directory / "USAGE.md").write_text("how to use it\n"))
    told = study.library_differences(first, extra, common_sha256=common)
    assert told["what_differs"] == ["another file of the package differs: USAGE.md"] and told["formatting_only"] is False
    assert study.lock_branch(told, first="L0", final="L1")["branch"] == "three_arms_six_preparations"


def test_a_lock_is_written_once_and_read_again_as_it_was(versions, tmp_path):
    first, later, common = versions
    other = later("scope", lambda directory: (directory / "README.md").write_text("# jar lids\n\nwithdrawn.\n"))
    locked = study.lock_branch(study.library_differences(first, other, common_sha256=common), first="L0", final="L1")
    path = tmp_path / "study" / "branch.lock.json"
    assert study.read_lock(path) is None
    written = study.write_lock(path, locked, time=5.0, snapshots={"L0": "a" * 64, "L1": "b" * 64})
    assert written["locked_at"] == 5.0 and written["snapshots"] == {"L0": "a" * 64, "L1": "b" * 64} and len(written["sha256"]) == 64
    assert study.read_lock(path) == written                      # a new process reads what was written
    with pytest.raises(ValueError, match="locked already"):
        study.write_lock(path, {**locked, "branch": "two_arms_four_preparations"}, time=6.0, snapshots={})
    assert study.read_lock(path) == written
    path.write_text(path.read_text().replace("three_arms", "two_arms"))
    with pytest.raises(ValueError, match="not what was locked"):
        study.read_lock(path)


CHANGES = [
    {"name": "widen_scope", "kind": "scope_or_documentation", "material": True, "withdrawable": True,
     "evidence": [{"run": "r1", "start": "d1", "paired": False}, {"run": "r2", "start": "d2", "paired": False}, {"run": "r3", "start": "d3", "paired": False}]},
    {"name": "new_entry", "kind": "skill_entry", "material": True, "withdrawable": True,
     "evidence": [{"run": "r4", "start": "d1", "paired": True}, {"run": "r5", "start": "d1", "paired": True}]},
    {"name": "steadier", "kind": "learned_helper", "material": True, "withdrawable": True,
     "evidence": [{"run": "r6", "start": "d1", "paired": True}, {"run": "r7", "start": "d2", "paired": False}]},
    {"name": "typo", "kind": "scope_or_documentation", "material": False, "withdrawable": True, "evidence": [{"run": "r1", "start": "d1", "paired": True}]},
    {"name": "tangled", "kind": "learned_helper", "material": True, "withdrawable": False, "evidence": [{"run": "r1", "start": "d1", "paired": True}]},
    {"name": "unlinked", "kind": "skill_entry", "material": True, "withdrawable": True, "evidence": []},
]


def test_the_ablation_takes_one_change_paired_evidence_first_then_distinct_starts_then_kind_and_name():
    told = study.ablation_target(CHANGES)
    # paired evidence first; among those, the one supported from more distinct starts (repeated runs of one start count once)
    assert told["target"] == "steadier"
    assert [entry["name"] for entry in told["eligible"]] == ["steadier", "new_entry", "widen_scope"]
    assert told["eligible"][0]["direct_paired_evidence"] is True and told["eligible"][0]["distinct_development_starts"] == 2
    assert told["eligible"][1]["distinct_development_starts"] == 1 and told["eligible"][2]["direct_paired_evidence"] is False
    assert told["not_eligible"] == {
        "typo": ["the change is not material"],
        "tangled": ["the change cannot be withdrawn while the other changes are kept"],
        "unlinked": ["no record of the development of the task links the change to it"],
    }
    assert told["at_most_one"] is True


def test_remaining_ties_of_the_ablation_go_by_the_kind_of_change_and_then_by_name():
    same = [{"name": name, "kind": kind, "material": True, "withdrawable": True, "evidence": [{"run": "r", "start": "d1", "paired": True}]}
            for name, kind in (("zeta", "skill_entry"), ("beta", "learned_helper"), ("alpha", "learned_helper"), ("gamma", "scope_or_documentation"))]
    assert [entry["name"] for entry in study.ablation_target(same)["eligible"]] == ["zeta", "gamma", "alpha", "beta"]
    with pytest.raises(ValueError, match="kind"):
        study.ablation_target([{**same[0], "kind": "other"}])


def test_no_change_that_qualifies_means_no_ablation():
    told = study.ablation_target([CHANGES[3], CHANGES[4]])
    assert told["target"] is None and told["eligible"] == [] and told["skipped"] == "no change qualifies: the ablation is not run"
    assert study.ablation_target([])["target"] is None


# ----------------------------------------------------------------------------- two registered readings of the same runs
# The user's decision of 2026-11-27 19:12 (PROJECT.md D79): "Please preregister and report both scoring readings on the
# same trajectories. Keep version 8 as the primary outcome ... Report the paired counts by task and arm, identify how
# many verdicts change solely because of the tipping rule".
def read_of(placement: bool, quality: bool, second_quality: bool) -> dict:
    return {
        "final_placement": placement, "handling_quality": quality, "primary": placement and quality, "valid": True, "ok": placement and quality,
        "sensitivity": {"handling_quality": second_quality, "primary": placement and second_quality},
    }


def test_the_two_readings_of_the_same_runs_are_counted_as_pairs():
    told = study.paired_readings({
        "both": read_of(True, True, True),
        "tipped_and_rocked_back": read_of(True, False, True),
        "dropped": read_of(True, False, False),
        "tipped_and_stayed_over": read_of(False, False, True),      # the tip rule alone fails its handling; its placement fails by itself
        "places_nothing": {"goal_at_end": True, "objects_protected_throughout": True, "primary": True, "valid": True, "ok": True},
        "not_valid": {"primary": False, "valid": False, "ok": None},
        "of_another_bundle": {"of_another_bundle": True, "valid": False, "ok": None},
    })
    assert told["runs"] == 5 and told["not_counted"] == ["not_valid", "of_another_bundle"]
    assert told["primary_outcome"] == {"met_by_both": 2, "met_by_the_sensitivity_reading_only": 1, "met_by_the_primary_reading_only": 0, "met_by_neither": 2}
    assert told["handling_quality"] == {"met_by_both": 2, "met_by_the_sensitivity_reading_only": 2, "met_by_the_primary_reading_only": 0, "met_by_neither": 1}
    assert told["final_placement"] == {"told_of": 4, "met": 3}
    # the verdicts that differ, differ by the tip rule alone: the second reading takes nothing else out
    assert told["handling_quality_differs_by_the_tip_rule_alone"] == ["tipped_and_rocked_back", "tipped_and_stayed_over"]
    assert told["primary_outcome_differs_by_the_tip_rule_alone"] == ["tipped_and_rocked_back"]
    assert told["primary_met"] == 2 and told["sensitivity_primary_met"] == 3


def test_no_runs_are_no_pairs_and_a_stricter_second_reading_would_be_counted_and_not_hidden():
    assert study.paired_readings({})["runs"] == 0 and study.paired_readings({})["final_placement"] == {"told_of": 0, "met": 0}
    told = study.paired_readings({"odd": read_of(True, True, False)})
    assert told["primary_outcome"]["met_by_the_primary_reading_only"] == 1 and told["handling_quality_differs_by_the_tip_rule_alone"] == []
    assert told["met_by_the_primary_reading_only"] == ["odd"]
