"""The host's driver of a learning cycle (:mod:`friday_agent.cycle_host`): what guards a formal cycle.

Framework 0.32.0, three points of Agent A's review of 0.31.0 (docs/agents/agent-a.md A-0103 (3)(a)(b)(c)), on the
user's decision of 2026-11-26 (PROJECT.md D72): "Bring the host logic for verification, publication, and version
pairing under version control" and "regression arms load the intended task and library digests".

The registrations, the runs and the digests are made up.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import friday_agent
from friday_agent import versions
from friday_agent.cycle_core import Refused
from friday_agent.cycle_host import Cycle, host_record, main

TASK = "the_task"


def registration(tmp_path, **more) -> Path:
    tmp_path.mkdir(parents=True, exist_ok=True)
    path = tmp_path / "registration.json"
    told = {"tag": "t", "learning_task": {"name": TASK}, "cycle_dir": "cycle", "scoring": {"evaluation_file": "handling.v5.json", "moved_thing": {TASK: None}}, **more}
    path.write_text(json.dumps(told))
    return path


class Probe(Cycle):
    """The driver with the reading of one run's outcome replaced: these tests are about which runs are read at all."""

    def primary(self, run: str, task: str) -> dict:
        return {"primary": True, "valid": True, "ok": True}


def cycle(tmp_path, **more) -> Probe:
    made = Probe(registration(tmp_path, **more), root=tmp_path / "root", config=tmp_path / "config", ledger=tmp_path / "ledger.jsonl")
    made.cycle.mkdir(parents=True, exist_ok=True)
    return made


def ran(made: Cycle, name: str, bundle: str) -> None:
    directory = made.host / name
    directory.mkdir(parents=True)
    (directory / "summary.json").write_text(json.dumps({"bundle_hash": bundle, "invalid_reasons": []}))
    (directory / "handling.v5.json").write_text(json.dumps({"clean": True}))


# ----------------------------------------------------------------------------- one rule for the sources
def test_the_hosts_record_names_the_sources_by_the_rule_of_every_runs_code_hash():
    record = host_record()

    package = Path(friday_agent.__file__).resolve().parent
    assert record["framework_sources_sha256"] == versions.tree_hash(package) == versions.framework_version()["code_hash"]
    assert record["framework_sources_rule"] == "friday_agent.versions.tree_hash"
    assert record["framework_version"] == friday_agent.FRAMEWORK_VERSION
    assert set(record["driver"]) == {"cycle_core.py", "cycle_curation.py", "cycle_host.py", "learning_cycle.py", "library.py"}
    assert all(len(digest) == 64 for digest in record["driver"].values())


def test_the_hosts_record_changes_with_a_launcher(tmp_path):
    script = tmp_path / "launcher.sh"
    script.write_text("one\n")
    first = host_record(scripts=[script])
    script.write_text("two\n")

    assert host_record(scripts=[script])["sha256"] != first["sha256"]
    assert host_record(scripts=[script])["framework_sources_sha256"] == first["framework_sources_sha256"]


# ------------------------------------------------------------------------------ the guard is never silent
def test_a_registration_without_the_hosts_digest_is_refused_unless_it_says_it_is_a_rehearsal(tmp_path):
    formal = cycle(tmp_path / "formal")
    rehearsal = cycle(tmp_path / "rehearsal", rehearsal=True)

    told = formal.host_check()
    assert told["ok"] is False and told["registered"] is None and "rehearsal" in told["why"]
    with pytest.raises(Refused, match="names no digest of the host's logic"):
        formal.guard()
    told = rehearsal.host_check()
    assert told["ok"] is True and told["registered"] is None and told["rehearsal"] is True
    rehearsal.guard()


@pytest.mark.parametrize("flag", [False, None, "yes", 1])
def test_only_the_word_true_makes_a_rehearsal(tmp_path, flag):
    with pytest.raises(Refused):
        cycle(tmp_path, rehearsal=flag).guard()


def test_a_registered_digest_is_checked_also_in_a_rehearsal_and_an_addendum_can_name_what_changed(tmp_path):
    now = host_record()
    same = cycle(tmp_path / "same", host=now)
    other = cycle(tmp_path / "other", host={**now, "sha256": "0" * 64}, rehearsal=True)

    same.guard()
    assert same.host_check() == {"registered": now["sha256"], "now": now["sha256"], "ok": True, "addenda": 0}
    with pytest.raises(Refused, match="not what was registered"):
        other.guard()
    (other.registration.parent / "registration.addendum-1.json").write_text(json.dumps({"host_sha256": now["sha256"]}))
    other.guard()
    assert other.host_check()["addenda"] == 1


def test_a_step_that_changes_something_is_refused_from_the_command_line_and_a_read_only_one_is_not(tmp_path, capsys):
    made = cycle(tmp_path)
    arguments = ["--registration", str(made.registration), "--run-root", str(made.root), "--config-dir", str(made.config), "--ledger", str(made.ledger_file)]

    assert main([*arguments, "retention_check"]) == 2
    assert "names no digest of the host's logic" in json.loads(capsys.readouterr().out)["refused"]
    assert main([*arguments, "host_check"]) == 0
    assert json.loads(capsys.readouterr().out)["ok"] is False


# ------------------------------------------------------------------------ a run of another bundle counts for nothing
def test_a_run_of_another_bundle_is_left_out_of_what_is_read(tmp_path):
    made = cycle(tmp_path, rehearsal=True)
    (made.cycle / "retention.json").write_text(json.dumps({"runs": [
        {"name": "trB-s1-x", "arm": "B", "session": "0001", "expected_bundle_hash": "before"},
        {"name": "trA-s1-x", "arm": "A", "session": "0002", "expected_bundle_hash": "after"},
    ]}))
    (made.cycle / "downstream.json").write_text(json.dumps({"arms": {}, "runs": [
        {"name": "teL0-s1-x", "arm": "L0", "expected_bundle_hash": "frozen-L0"},
        {"name": "teL1-s1-x", "arm": "L1", "expected_bundle_hash": "frozen-L1"},
    ]}))
    ran(made, "trB-s1-x", "before")
    ran(made, "trA-s1-x", "before")  # the "after" arm ran the code of the "before" arm
    ran(made, "teL0-s1-x", "frozen-L0")
    ran(made, "teL1-s1-x", "frozen-L0")  # the arm of the changed library loaded the old one
    ran(made, "td-1", "anything")  # a run no book names is read as before

    retention, downstream = made.read("tr"), made.read("te")

    assert retention["trB-s1-x"] == {"primary": True, "valid": True, "ok": True}
    assert retention["trA-s1-x"] == {"of_another_bundle": True, "expected_bundle_hash": "after", "bundle_hash": "before", "valid": False, "ok": None}
    assert downstream["teL0-s1-x"]["ok"] is True
    assert downstream["teL1-s1-x"] == {"of_another_bundle": True, "expected_bundle_hash": "frozen-L1", "bundle_hash": "frozen-L0", "valid": False, "ok": None}
    assert made.read("td") == {"td-1": {"primary": True, "valid": True, "ok": True}}


def test_the_runs_of_the_downstream_test_are_compared_with_the_bundles_of_their_arms(tmp_path):
    made = cycle(tmp_path, rehearsal=True)
    (made.cycle / "downstream.json").write_text(json.dumps({"arms": {}, "runs": [
        {"name": "teL0-s1-x", "arm": "L0", "expected_bundle_hash": "frozen-L0"},
        {"name": "teL1-s1-x", "arm": "L1", "expected_bundle_hash": "frozen-L1"},
        {"name": "teL1-s2-x", "arm": "L1", "expected_bundle_hash": "frozen-L1"},
    ]}))
    ran(made, "teL0-s1-x", "frozen-L0")
    ran(made, "teL1-s1-x", "frozen-L0")

    told = made.evaluation_check()

    assert told == {"runs": 3, "of_another_bundle": ["teL1-s1-x"], "not_on_record": ["teL1-s2-x"]}
    [entry] = [entry for entry in made.log().entries() if entry["step"] == "digest_checked"]
    assert entry["ok"] is False and entry["wrong"] == ["teL1-s1-x"] and entry["missing"] == ["teL1-s2-x"]


# ------------------------------------------------- a study of several tasks (the user's decisions D73 to D76)
import shutil  # noqa: E402

from test_common_package import CONTRACTS, ENTRIES, LIBRARY, NAMES  # noqa: E402

from friday_agent import common_package, library, study  # noqa: E402

STUDY = {"dir": "study", "tasks": ["T1", "T2"], "initial_library": "L0", "sealed": {"allowance_tokens_per_preparation": 1_000_000}, "kept_for_later_tasks_tokens": 500_000}


def studied(tmp_path, *, final_differs: bool, **more) -> Probe:
    """A cycle of the last task of a study, with two versions of a made-up library on disk and both boundaries recorded."""
    released = tmp_path / "released"
    released.mkdir(parents=True)
    (released / "jars.py").write_text(LIBRARY, encoding="utf-8")
    (released / "package.json").write_text(json.dumps({"schema": 1, "name": "jar_lids", "files": ["jars.py"]}), encoding="utf-8")
    (released / "skill_model.json").write_text(json.dumps(ENTRIES), encoding="utf-8")
    (released / "README.md").write_text("# jar lids\n", encoding="utf-8")
    scratch = tmp_path / "laid"
    record = common_package.relayout(released, scratch, names=NAMES, contracts=CONTRACTS)
    made = cycle(tmp_path, rehearsal=True, study=more.pop("study", STUDY), common_package={"sha256": record["common_sha256"]}, learning_task={"name": "T2"}, scoring={"evaluation_file": "handling.v5.json", "moved_thing": {"T2": None}}, **more)
    for version in ("L0", "L1"):
        target = made.library / version / library.PACKAGE_DIR
        shutil.copytree(scratch, target)
        if version == "L1" and final_differs:
            (target / "README.md").write_text("# jar lids\n\nturn_lid: only on a shelf.\n", encoding="utf-8")
    final = "L1" if final_differs else "L0"
    boundaries: list[dict] = []
    study.boundary(boundaries, after="T1", decision="retain", library_version="L0", library_snapshot_sha256="a" * 64, task_part={"session": "0040"}, time=1.0)
    study.boundary(boundaries, after="T2", decision="publish" if final_differs else "retain", library_version=final, library_snapshot_sha256=("b" if final_differs else "a") * 64, task_part={"session": "0050"}, time=2.0)
    made.study_dir().mkdir(parents=True)
    (made.study_dir() / "boundaries.json").write_text(json.dumps(boundaries))
    return made


def again(made: Probe) -> Probe:
    """The driver started anew on the same places: nothing is kept in memory from one step to the next."""
    return Probe(made.registration, root=made.root, config=made.config, ledger=made.ledger_file)


def test_the_branch_is_locked_once_from_the_library_on_disk_and_a_restart_reads_the_same_lock(tmp_path):
    made = studied(tmp_path, final_differs=True)
    assert made.branch() is None
    locked = made.branch_lock()
    assert locked["branch"] == "three_arms_six_preparations" and locked["roles"] == {"no_library": "no_library", "first": "L0", "final": "L1"}
    assert locked["basis"] == ["the library's documentation differs"] and locked["preparations_per_arm"] == 2
    restarted = again(made)
    assert restarted.branch() == locked                              # a new process reads what was written
    with pytest.raises(Refused, match="locked already"):
        restarted.branch_lock()
    # the library made equal to the first one afterwards does not unlock the smaller branch
    shutil.copyfile(made.library / "L0" / "package" / "README.md", made.library / "L1" / "package" / "README.md")
    with pytest.raises(Refused, match="locked already"):
        again(made).branch_lock()
    assert again(made).branch()["branch"] == "three_arms_six_preparations"
    [entry] = [entry for entry in made.log().entries() if entry["step"] == "branch_locked"]
    assert entry["branch"] == "three_arms_six_preparations" and entry["sha256"] == locked["sha256"]


def test_a_library_that_differs_in_nothing_locks_two_arms_and_the_third_is_then_refused(tmp_path):
    sealed = {"words_no_workspace_may_hold": [], "downstream": {"arms": {"final.1": {"arm": "final"}, "first.1": {"arm": "first"}}, "allowance_tokens_per_arm": 1}}
    made = studied(tmp_path, final_differs=False, sealed={"file": "sealed.json"})
    (made.host / "sealed.json").write_text(json.dumps(sealed))
    (made.cycle / "state.json").write_text(json.dumps({"packages": {"L0": "label-0"}, "published": "L0"}))
    with pytest.raises(Refused, match="not locked"):
        made.downstream_prepare("first.1", "9001")
    locked = made.branch_lock()
    assert locked["branch"] == "two_arms_four_preparations" and locked["roles"]["final"] is None
    with pytest.raises(Refused, match="does not include the arm final"):
        again(made).downstream_prepare("final.1", "9002")


def test_no_sealed_preparation_is_written_with_a_library_that_is_not_the_one_the_branch_was_locked_on(tmp_path):
    sealed = {"words_no_workspace_may_hold": [], "downstream": {"arms": {"final.1": {"arm": "final"}}, "allowance_tokens_per_arm": 1}}
    made = studied(tmp_path, final_differs=True, sealed={"file": "sealed.json"})
    (made.host / "sealed.json").write_text(json.dumps(sealed))
    (made.cycle / "state.json").write_text(json.dumps({"packages": {"L0": "label-0", "L1": "label-1"}, "published": "L1"}))
    made.branch_lock()
    (made.library / "L1" / "package" / "README.md").write_text("# jar lids\n\nchanged after the lock.\n")
    with pytest.raises(Refused, match="not what the branch was locked on"):
        again(made).downstream_prepare("final.1", "9003")


def test_the_branch_is_not_locked_before_the_last_boundary_or_after_a_sealed_preparation(tmp_path):
    made = studied(tmp_path / "early", final_differs=True)
    (made.study_dir() / "boundaries.json").write_text(json.dumps(json.loads((made.study_dir() / "boundaries.json").read_text())[:1]))
    with pytest.raises(Refused, match="boundary"):
        made.branch_lock()
    late = studied(tmp_path / "late", final_differs=True)
    (late.cycle / "downstream.json").write_text(json.dumps({"arms": {"first.1": {"session": "9001"}}}))
    with pytest.raises(Refused, match="before any sealed preparation"):
        late.branch_lock()


class Ledger:
    """A ledger's three numbers, made up: what is left of the authorization and what formal work may still be charged."""

    def __init__(self, remaining: int, room: int) -> None:
        self.remaining_tokens, self._room = remaining, room

    def room_tokens(self, diagnostic=None) -> int:
        return self._room


def test_the_tokens_of_the_sealed_comparison_are_kept_from_every_session_of_a_cycle(tmp_path):
    made = studied(tmp_path, final_differs=True, allowances_tokens={"curator": 1_500_000, "actor": 900_000}, reserve_tokens=0)
    # before the lock the larger branch is kept: six preparations, and what the later tasks are registered to need
    assert made.fence() == 6 * 1_000_000 + 500_000
    made.ledger = lambda: Ledger(remaining=9_000_000, room=7_000_000)   # 2,000,000 of what is left is the diagnostic reserve
    assert made.tokens_left() == 7_000_000

    def may_use(kind: str) -> int:
        """What the launcher lets a session of this kind use. It counts against what formal work may still be charged
        (:meth:`friday_agent.ledger.UsageLedger.room_tokens`) and stops a session once its stream has used more than
        that less the margin (:mod:`friday_agent.roles`): the margin is therefore a count below the room, not below
        what is left of the authorization. (The first session of the study, 2026-11-27, was given a margin counted
        from the authorization, which lay above the room, and was stopped at its first line.)"""
        return made.ledger().room_tokens() - made.stop_margin(kind)

    # a session may use what lies above the fence and no more than its allowance
    assert may_use("curator") == 500_000 and may_use("actor") == 500_000
    assert made.stop_margin("curator") == 7_000_000 - 500_000
    made.ledger = lambda: Ledger(remaining=12_000_000, room=10_000_000)
    assert may_use("actor") == 900_000 and may_use("curator") == 1_500_000
    made.ledger = lambda: Ledger(remaining=8_000_000, room=6_000_000)
    assert may_use("actor") == 0 and made.stop_margin("actor") == 6_000_000    # nothing lies above the fence: a session is stopped at once
    made.branch_lock()
    assert again(made).fence() == 6 * 1_000_000 + 500_000


def test_a_session_of_a_cycle_of_no_study_may_use_its_allowance_of_what_formal_work_may_still_be_charged(tmp_path):
    made = cycle(tmp_path, allowances_tokens={"curator": 1_500_000, "actor": 900_000})
    made.ledger = lambda: Ledger(remaining=9_000_000, room=7_000_000)
    assert made.fence() == 0
    assert made.ledger().room_tokens() - made.stop_margin("actor") == 900_000 and made.stop_margin("curator") == 7_000_000 - 1_500_000
    made.ledger = lambda: Ledger(remaining=3_000_000, room=1_000_000)
    assert made.stop_margin("curator") == 0          # less than its allowance is left: it runs until the launcher stops it at the room itself
    two = studied(tmp_path / "two", final_differs=False)
    two.branch_lock()
    assert two.fence() == 4 * 1_000_000 + 500_000                    # once two arms are locked, four preparations are kept
    assert cycle(tmp_path / "plain", rehearsal=True).fence() == 0    # a cycle of no study keeps none


def test_the_one_change_of_the_ablation_is_chosen_once_and_before_any_sealed_preparation(tmp_path):
    made = studied(tmp_path, final_differs=True)
    changes = [
        {"name": "wider", "kind": "scope_or_documentation", "material": True, "withdrawable": True, "evidence": [{"run": "r1", "start": "d1", "paired": False}]},
        {"name": "helper", "kind": "learned_helper", "material": True, "withdrawable": True, "evidence": [{"run": "r2", "start": "d2", "paired": True}]},
    ]
    file = tmp_path / "changes.json"
    file.write_text(json.dumps(changes))
    told = made.ablation_select(str(file))
    assert told["target"] == "helper" and told["rule"] == study.ABLATION_RULE
    assert json.loads((made.study_dir() / "ablation.json").read_text())["target"] == "helper"
    with pytest.raises(Refused, match="chosen already"):
        again(made).ablation_select(str(file))
    late = studied(tmp_path / "late", final_differs=True)
    (late.cycle / "downstream.json").write_text(json.dumps({"arms": {"first.1": {"session": "9001"}}}))
    with pytest.raises(Refused, match="before any sealed preparation"):
        late.ablation_select(str(file))


# ------------------------------------------------------- whether a task was completed (framework 0.32.0)
def evaluated(made: Cycle, name: str, *, complete: bool, task_success, clean: bool = True) -> None:
    directory = made.host / name
    directory.mkdir(parents=True)
    (directory / "summary.json").write_text(json.dumps({"bundle_hash": "b", "invalid_reasons": []}))
    (directory / "handling.v5.json").write_text(json.dumps({"clean": clean}))
    (directory / "evaluation.json").write_text(json.dumps({"schema": 1, "complete": complete, "task_success": task_success}))


def test_a_run_whose_record_is_complete_and_whose_task_failed_is_not_a_completed_task(tmp_path):
    """0.31.0 read `complete`, which says that the record has its last rows, and so told every finished run as completed."""
    made = Cycle(registration(tmp_path, rehearsal=True), root=tmp_path / "root", config=tmp_path / "config", ledger=tmp_path / "ledger.jsonl")
    evaluated(made, "done", complete=True, task_success=True)
    evaluated(made, "not-done", complete=True, task_success=False)
    evaluated(made, "cut-short", complete=False, task_success=None)

    assert made.completed("done") is True and made.completed("not-done") is False
    assert made.primary("done", TASK) == {"goal_at_end": True, "objects_protected_throughout": True, "primary": True, "valid": True, "ok": True}
    assert made.primary("not-done", TASK) == {"goal_at_end": False, "objects_protected_throughout": True, "primary": False, "valid": True, "ok": False}
    with pytest.raises(Refused, match="not complete"):
        made.completed("cut-short")


def test_the_hosts_record_names_the_hosts_file_of_constructed_tasks_when_there_is_one(tmp_path, monkeypatch):
    from friday_agent import libero_episode

    plain = host_record()
    assert "host_plans" not in plain
    listed = tmp_path / "plans.json"
    listed.write_text("[]")
    monkeypatch.setenv(libero_episode.HOST_PLANS_VARIABLE, str(listed))
    first = host_record()
    listed.write_text("[ ]")
    assert first["host_plans"]["file"] == str(listed) and first["sha256"] != plain["sha256"] and host_record()["sha256"] != first["sha256"]


# ----------------------------------------------------------------------------- the quality principles of a cycle
# The user's decision of 2026-11-27 16:00 (PROJECT.md D77): "Give the Proposer, Actor and Curator the same public quality
# principles. Freeze one version before learning and use it across all tasks and comparison arms. A new task supplies
# its goal and inherits these principles automatically. Add a short preference only when it affects acceptance and the
# goal and common principles leave it open."
def with_principles(tmp_path, **more) -> Probe:
    from friday_agent import quality_principles

    frozen = quality_principles.record()
    told = {
        "actor_harness": 4, "quality_principles": {"version": frozen["version"], "sha256": frozen["sha256"]},
        "learning_task": {"name": TASK, "language": "<instruction>", "preferences": ["The box should end lying flat."]},
        "tasks": {TASK: {"language": "<instruction>"}, "another": {"language": "<another instruction>", "preferences": []}},
        **more,
    }
    return cycle(tmp_path, **told)


def test_a_cycle_tells_every_role_the_registered_version_of_the_quality_principles(tmp_path):
    from friday_agent import quality_principles

    made = with_principles(tmp_path)
    assert made.principles() == quality_principles.record()
    assert made.quality(TASK) == quality_principles.block(("The box should end lying flat.",))
    assert made.quality("another") == quality_principles.block() == made.quality(None)
    assert made.preferences(TASK) == ("The box should end lying flat.",) and made.preferences("another") == ()


def test_principles_that_are_not_the_registered_version_stop_every_text(tmp_path):
    made = with_principles(tmp_path, quality_principles={"version": 1, "sha256": "0" * 64})
    with pytest.raises(Refused, match="not the version that was registered"):
        made.principles()
    with pytest.raises(Refused, match="not the version that was registered"):
        made.quality(TASK)
    with pytest.raises(Refused, match="not the version that was registered"):
        made.harness_arguments(4, made.reg()["learning_task"], label="p", state={})


def test_the_actor_is_not_told_the_principles_in_a_cycle_that_does_not_register_them_for_all_three_roles(tmp_path):
    made = cycle(tmp_path, actor_harness=4, learning_task={"name": TASK, "language": "<instruction>"})
    with pytest.raises(Refused, match="registers them"):
        made.principles()
    with pytest.raises(Refused, match="registers them"):
        made.harness_arguments(4, made.reg()["learning_task"], label="p", state={})
    # and a cycle of an earlier version of the Actor's harness has none, as before
    earlier = cycle(tmp_path / "earlier", actor_harness=3, learning_task={"name": TASK})
    assert earlier.principles() is None and earlier.quality(TASK) is None
    with pytest.raises(Refused, match="version 4"):
        cycle(tmp_path / "mixed", actor_harness=3, quality_principles={"version": 1, "sha256": "0" * 64}).principles()


def test_the_preparation_of_version_4_is_given_the_tasks_preferences_and_no_requirement_line_of_its_own(tmp_path):
    made = with_principles(tmp_path)
    told = made.harness_arguments(4, made.reg()["learning_task"], label="p", state={})
    assert told == ["--actor-harness", "4", "--preference", "The box should end lying flat."]
    assert made.harness_arguments(4, {"plan": "<plan>"}, label="p", state={}) == ["--actor-harness", "4"]
    with pytest.raises(Refused, match="preferences"):
        made.harness_arguments(4, {"task_requirements": ["By the end of the episode the box must lie flat."]}, label="p", state={})
    with pytest.raises(Refused, match="preferences of a task"):
        made.harness_arguments(4, {"preferences": ["The box should end lying flat. Lower it slowly."]}, label="p", state={})


def test_one_task_has_its_preferences_in_one_place(tmp_path):
    made = with_principles(tmp_path, tasks={TASK: {"language": "<instruction>", "preferences": ["The box should end upright."]}})
    with pytest.raises(Refused, match="two places"):
        made.preferences(TASK)


def test_the_frozen_harness_of_a_cycle_with_the_principles_names_their_version(tmp_path, monkeypatch):
    from friday_agent import quality_principles
    from friday_agent.learning_cycle import Operations

    made = with_principles(tmp_path, limits={}, scoring={"criteria": {}, "evaluation_file": "handling.v5.json", "moved_thing": {TASK: None}}, scope_comparison=True)
    monkeypatch.setattr(Probe, "campaign", lambda self: {"experiment": {"model": "<model>", "effort": "<effort>"}})
    monkeypatch.setattr(Probe, "operations", lambda self: Operations(starts=("<start>",), movable=("<thing>",), references=("<reference>",)))
    monkeypatch.setattr(Probe, "host_record_now", lambda self: {"sha256": "h"})
    frozen = made.harness()
    assert frozen["quality_principles"] == quality_principles.record() and frozen["scope_comparison"] is True
    assert frozen["roles"]["actor"]["quality_principles"] == quality_principles.record()


# ----------------------------------------------------------------------------- a sealed preparation with no runnable submission
# The user's decision of 2026-11-27 16:00 (PROJECT.md D77): "Keep every sealed preparation in the end-to-end comparison.
# If a submission still fails the static check after the permitted correction, record 'no runnable submission' as its
# terminal preparation outcome. Its assigned starts remain in the primary-outcome denominator, with zero successes.
# Report zero episodes executed and leave execution-only measures, such as tilt and control steps, unmeasured. The other
# preparations can then proceed under the locked protocol. Apply this rule equally across arms and repetitions.
# Infrastructure failures follow the existing retry rule."
SLOTS = {"no_library.1": {"arm": "no_library", "package": "label-empty"}, "no_library.2": {"arm": "no_library", "package": "label-empty"}, "first.1": {"arm": "first"}, "first.2": {"arm": "first"}}


def comparing(tmp_path, book: dict) -> Probe:
    """A study whose branch is locked on two arms, with the book of its sealed preparations as given."""
    test = {
        "arms": SLOTS, "order": sorted(SLOTS), "allowance_tokens_per_arm": 1, "repair_sessions": 1, "plan": "<plan>", "cases": "<cases>",
        "starts": ["s1", "s2"], "letters": ["a"], "look": "<look>", "runs": 2, "actor_harness": 4,
    }
    made = studied(tmp_path, final_differs=False, sealed={"file": "sealed.json"}, tag="t")
    (made.host / "sealed.json").write_text(json.dumps({"words_no_workspace_may_hold": [], "downstream": test}))
    (made.cycle / "state.json").write_text(json.dumps({"packages": {"L0": "label-0"}, "published": "L0", "runs": {}}))
    made.branch_lock()
    (made.cycle / "downstream.json").write_text(json.dumps({"arms": book}))
    return again(made)


def frozen_slot(slot: str) -> dict:
    return {"session": f"s-{slot}", "package": "p", "corrects": None, "refusals": [], "frozen": f"t-down-{slot}", "bundle_hash": f"b-{slot}"}


REFUSED_TWICE = {"session": "9002", "package": "p", "corrects": "9001", "corrections": 1, "refusals": ["program.py: no function `run`"], "sessions": ["9001", "9002"]}


def test_a_submission_refused_after_the_permitted_correction_ends_as_no_runnable_submission(tmp_path):
    made = comparing(tmp_path, {"first.1": dict(REFUSED_TWICE)})
    told = made.downstream_no_submission("first.1")
    assert told == {"arm": "first.1", "terminal": "no_runnable_submission", "sessions": ["9001", "9002"], "refusals": ["program.py: no function `run`"]}
    entry = again(made).downstream_book()["arms"]["first.1"]
    assert entry["terminal"] == "no_runnable_submission" and "frozen" not in entry
    [logged] = [line for line in made.log().entries() if line["step"] == "no_runnable_submission"]
    assert logged["arm"] == "first.1" and logged["sessions"] == ["9001", "9002"]
    # terminal: it is not prepared again, not frozen, and not recorded twice
    for step, arguments in ((made.downstream_no_submission, ("first.1",)), (made.downstream_freeze, ("first.1",)), (made.downstream_prepare, ("first.1", "9003", "9002"))):
        with pytest.raises(Refused, match="no runnable submission"):
            step(*arguments)


@pytest.mark.parametrize(
    "entry, words",
    [
        ({"session": "9001", "package": "p", "corrects": None, "refusals": ["x"]}, "permitted correction"),      # the correction has not been used
        ({"session": "9002", "package": "p", "corrects": "9001", "corrections": 1, "refusals": []}, "passed"),      # the corrected hand-over passed
        ({"session": "9002", "package": "p", "corrects": "9001", "corrections": 1}, "static check"),                # it has not been checked
        (frozen_slot("first.1"), "frozen"),
    ],
)
def test_no_runnable_submission_is_recorded_only_after_the_static_check_refused_the_permitted_correction(tmp_path, entry, words):
    made = comparing(tmp_path, {"first.1": entry})
    with pytest.raises(Refused, match=words):
        made.downstream_no_submission("first.1")


def test_a_refused_hand_over_is_corrected_once_and_no_more(tmp_path):
    made = comparing(tmp_path, {"first.1": dict(REFUSED_TWICE)})
    with pytest.raises(Refused, match="permitted correction has been used"):
        made.downstream_prepare("first.1", "9003", "9002")
    # and a correcting session corrects the session on record whose hand-over was refused, nothing else
    other = comparing(tmp_path / "other", {"first.1": {"session": "9001", "package": "p", "corrects": None, "refusals": []}})
    with pytest.raises(Refused, match="was not refused"):
        other.downstream_prepare("first.1", "9002", "9001")
    with pytest.raises(Refused, match="corrects the session on record"):
        comparing(tmp_path / "third", {"first.1": {"session": "9001", "package": "p", "corrects": None, "refusals": ["x"]}}).downstream_prepare("first.1", "9002", "8000")


def test_a_hand_over_that_was_refused_is_not_frozen(tmp_path):
    made = comparing(tmp_path, {"first.1": {"session": "9001", "package": "p", "corrects": None, "refusals": ["x"]}})
    with pytest.raises(Refused, match="refused by the static check"):
        made.downstream_freeze("first.1")


def test_the_other_preparations_run_and_the_one_without_a_submission_keeps_its_starts(tmp_path):
    book = {slot: frozen_slot(slot) for slot in SLOTS if slot != "first.1"}
    waiting = comparing(tmp_path / "waiting", {**book, "first.1": dict(REFUSED_TWICE)})
    with pytest.raises(Refused, match="not frozen: first.1"):
        waiting.evaluation_batch()                      # until its terminal outcome is on record the comparison waits for it
    made = comparing(tmp_path / "made", {**book, "first.1": {**REFUSED_TWICE, "terminal": "no_runnable_submission"}})
    made.runs_script = lambda name, lines: lines       # the script itself is the launcher's
    told = made.evaluation_batch()
    assert told["arms"] == ["first.2", "no_library.1", "no_library.2"] and told["no_runnable_submission"] == ["first.1"] and told["runs"] == 6
    assert not any("first.1" in line for line in told["script"])
    written = again(made).downstream_book()
    assert [run["name"] for run in written["runs"] if run["arm"] == "first.2"] == ["tefirst.2-s1-a", "tefirst.2-s2-a"]
    assert written["assigned_and_not_executed"] == [
        {"name": "tefirst.1-s1-a", "arm": "first.1", "why": "no_runnable_submission"}, {"name": "tefirst.1-s2-a", "arm": "first.1", "why": "no_runnable_submission"},
    ]
    # the order of the preparations that run rotates from start to start among themselves, as before
    order = [line.split()[1] for line in told["script"]]
    assert order == ["tefirst.2-s1-a", "teno_library.1-s1-a", "teno_library.2-s1-a", "teno_library.1-s2-a", "teno_library.2-s2-a", "tefirst.2-s2-a"]


def test_the_tally_keeps_the_starts_of_a_preparation_without_a_submission_in_the_denominator_with_no_success(tmp_path):
    book = {slot: frozen_slot(slot) for slot in SLOTS if slot != "first.1"}
    made = comparing(tmp_path, {**book, "first.1": {**REFUSED_TWICE, "terminal": "no_runnable_submission"}})
    made.runs_script = lambda name, lines: lines
    made.evaluation_batch()
    for slot in ("first.2", "no_library.1", "no_library.2"):
        for start in ("s1", "s2"):
            ran(made, f"te{slot}-{start}-a", f"b-{slot}")
    made.primary = lambda run, task: {"primary": run != "teno_library.2-s2-a", "valid": True, "ok": run != "teno_library.2-s2-a"}
    told = made.comparison_tally()
    assert told["by_preparation"]["first.1"] == {
        "arm": "first", "preparation_outcome": "no_runnable_submission", "assigned": 2, "executed": 0, "primary_met": 0, "denominator": 2,
        "execution_only_measures": "unmeasured: no episode was executed", "runs": [],
    }
    assert told["by_preparation"]["first.2"]["preparation_outcome"] == "frozen"
    assert {key: told["by_preparation"]["first.2"][key] for key in ("assigned", "executed", "primary_met", "denominator")} == {"assigned": 2, "executed": 2, "primary_met": 2, "denominator": 2}
    assert told["by_arm"]["first"] == {"preparations": 2, "no_runnable_submission": 1, "assigned": 4, "executed": 2, "primary_met": 2, "denominator": 4}
    assert told["by_arm"]["no_library"] == {"preparations": 2, "no_runnable_submission": 0, "assigned": 4, "executed": 4, "primary_met": 3, "denominator": 4}
    assert "final" not in told["by_arm"]                # the locked branch leaves it out


def test_a_run_that_is_not_on_record_yet_is_told_as_such_and_not_counted_as_a_failure(tmp_path):
    made = comparing(tmp_path, {slot: frozen_slot(slot) for slot in SLOTS})
    made.runs_script = lambda name, lines: lines
    made.evaluation_batch()
    ran(made, "tefirst.1-s1-a", "b-first.1")
    told = made.comparison_tally()
    assert told["by_preparation"]["first.1"]["executed"] == 1 and told["by_preparation"]["first.1"]["not_on_record"] == ["tefirst.1-s2-a"]
    assert told["complete"] is False


def test_a_preparation_named_with_a_dot_is_frozen_under_a_label_a_frozen_bundle_may_have(tmp_path):
    """A slot of a study is named `<arm>.<k>`; a frozen bundle is labelled by letters, digits and '-' (found by the CPU acceptance)."""
    from friday_agent import development

    made = comparing(tmp_path, {slot: {"session": f"90{k}", "package": "p", "corrects": None, "refusals": []} for k, slot in enumerate(sorted(SLOTS))})
    made.handover = lambda session: {"package": {"label": "p"}}
    labels = []

    def frozen(label, session, plan, note):
        development._frozen(made.where(), label)          # the rule of a label: a ValueError when it is not one
        labels.append(label)
        return {"bundle_hash": f"b-{session}"}

    made.frozen = frozen
    told = [made.downstream_freeze(slot)["label"] for slot in sorted(SLOTS)]
    assert told == labels == ["t-down-first-1", "t-down-first-2", "t-down-no-library-1", "t-down-no-library-2"]
    assert len(set(labels)) == 4


# ----------------------------------------------------------------------------- more than two preparations outside a study
# The user's decision of 2026-12-03 (PROJECT.md D96, item 3): "Run two independent Actor preparations per arm, four in total.
# Register all four in advance, keep their workspaces independent and freeze their submissions before revealing evaluation
# results." And item 6: "Confirm that the other runnable preparations proceed, that the affected preparation's starts stay
# in the primary denominator with zero successes, and that its physical outcomes are recorded as unmeasured because no
# episodes ran." Framework 0.40.0 counted the arms that were frozen or ended and asked for two (found by the CPU acceptance).
FOUR = {
    "original.1": {"arm": "original", "version": "L0"}, "original.2": {"arm": "original", "version": "L0"},
    "expanded.1": {"arm": "expanded", "package": "label-more"}, "expanded.2": {"arm": "expanded", "package": "label-more"},
}
FOUR_ORDER = ["original.1", "expanded.1", "original.2", "expanded.2"]


def comparing_outside_a_study(tmp_path, book: dict, *, arms: dict = FOUR, order: list = FOUR_ORDER) -> Probe:
    """A cycle of no study that holds a sealed comparison, with the book of its preparations as given."""
    test = {
        "arms": arms, "order": order, "allowance_tokens_per_arm": 1, "repair_sessions": 1, "plan": "<plan>", "cases": "<cases>",
        "starts": ["s1", "s2"], "letters": ["a", "b", "c"], "look": "<look>", "runs": 6, "actor_harness": 7,
    }
    made = cycle(tmp_path, rehearsal=True, sealed={"file": "sealed.json"})
    (made.host / "sealed.json").write_text(json.dumps({"downstream": test}))
    (made.cycle / "state.json").write_text(json.dumps({"packages": {"L0": "label-0"}, "published": "L0", "runs": {}}))
    (made.cycle / "downstream.json").write_text(json.dumps({"arms": book}))
    made = again(made)
    made.runs_script = lambda name, lines: lines       # the script itself is the launcher's
    return made


@pytest.mark.parametrize(
    "fourth",
    [
        None,                                                                                               # not prepared yet
        {"session": "9004", "package": "label-more", "corrects": None},                                     # prepared, its hand-over not checked
        {"session": "9004", "package": "label-more", "corrects": None, "refusals": ["x"]},                  # refused, the correction not used
        dict(REFUSED_TWICE),                                                                                # refused twice, its terminal outcome not on record
    ],
)
def test_no_run_of_four_preparations_is_scripted_while_one_is_neither_frozen_nor_ended(tmp_path, fourth):
    book = {slot: frozen_slot(slot) for slot in FOUR if slot != "expanded.2"}
    made = comparing_outside_a_study(tmp_path, book if fourth is None else {**book, "expanded.2": fourth})
    with pytest.raises(Refused, match="not frozen: expanded.2"):
        made.evaluation_batch()
    assert "runs" not in again(made).downstream_book()   # nothing was written


def test_three_of_four_preparations_run_and_the_one_without_a_submission_keeps_its_starts(tmp_path):
    book = {slot: frozen_slot(slot) for slot in FOUR if slot != "expanded.2"}
    made = comparing_outside_a_study(tmp_path, {**book, "expanded.2": {**REFUSED_TWICE, "terminal": "no_runnable_submission"}})
    told = made.evaluation_batch()
    assert told["arms"] == ["original.1", "expanded.1", "original.2"] and told["no_runnable_submission"] == ["expanded.2"] and told["runs"] == 18
    lines = [line.split() for line in told["script"]]
    assert not any("expanded.2" in line[1] for line in lines)
    # each start in each form is run once by each frozen bundle, and which runs first rotates from one to the next
    by_start: dict = {}
    for line in lines:
        by_start.setdefault(line[5], []).append(line[2])
    assert list(by_start) == ["s1-a", "s1-b", "s1-c", "s2-a", "s2-b", "s2-c"]
    assert all(sorted(labels) == ["t-down-expanded.1", "t-down-original.1", "t-down-original.2"] for labels in by_start.values())
    assert [labels[0] for labels in by_start.values()] == ["t-down-original.1", "t-down-expanded.1", "t-down-original.2"] * 2
    written = again(made).downstream_book()
    assert written["assigned_and_not_executed"] == [{"name": f"teexpanded.2-{start}-{letter}", "arm": "expanded.2", "why": "no_runnable_submission"} for start in ("s1", "s2") for letter in "abc"]
    # the tally: its six starts are in the denominator with no success, no episode is executed, and what only an execution gives is unmeasured
    for run in written["runs"]:
        ran(made, run["name"], run["expected_bundle_hash"])
    made.primary = lambda run, task: {"primary": run != "teoriginal.2-s2-c", "valid": True, "ok": run != "teoriginal.2-s2-c"}
    tally = made.comparison_tally()
    assert tally["by_preparation"]["expanded.2"] == {
        "arm": "expanded", "preparation_outcome": "no_runnable_submission", "assigned": 6, "executed": 0, "primary_met": 0, "denominator": 6,
        "execution_only_measures": "unmeasured: no episode was executed", "runs": [],
    }
    assert tally["by_arm"]["expanded"] == {"preparations": 2, "no_runnable_submission": 1, "assigned": 12, "executed": 6, "primary_met": 6, "denominator": 12}
    assert tally["by_arm"]["original"] == {"preparations": 2, "no_runnable_submission": 0, "assigned": 12, "executed": 12, "primary_met": 11, "denominator": 12}
    assert tally["complete"] is True


def test_four_frozen_preparations_alternate_the_arm_that_runs_first(tmp_path):
    made = comparing_outside_a_study(tmp_path, {slot: frozen_slot(slot) for slot in FOUR})
    told = made.evaluation_batch()
    assert told["runs"] == 24 and told["no_runnable_submission"] == []
    firsts = [line.split()[1] for line in told["script"]][::4]
    assert [name.split("-")[0] for name in firsts] == ["teoriginal.1", "teexpanded.1", "teoriginal.2", "teexpanded.2", "teoriginal.1", "teexpanded.1"]


def test_a_comparison_in_which_no_preparation_has_a_runnable_submission_scripts_no_run(tmp_path):
    made = comparing_outside_a_study(tmp_path, {slot: {**REFUSED_TWICE, "terminal": "no_runnable_submission"} for slot in FOUR})
    with pytest.raises(Refused, match="no preparation of the comparison has a runnable submission"):
        made.evaluation_batch()


def test_the_order_of_a_comparison_names_every_preparation(tmp_path):
    made = comparing_outside_a_study(tmp_path, {slot: frozen_slot(slot) for slot in FOUR}, order=FOUR_ORDER[:3])
    with pytest.raises(Refused, match="names every preparation once: expanded.2"):
        made.evaluation_batch()


def test_two_arms_outside_a_study_are_scripted_when_both_are_frozen_and_not_before(tmp_path):
    two = {"L0": {"version": "L0"}, "L1": {"package": "label-1"}}
    waiting = comparing_outside_a_study(tmp_path / "waiting", {"L1": frozen_slot("L1")}, arms=two, order=["L1", "L0"])
    with pytest.raises(Refused, match="not frozen: L0"):
        waiting.evaluation_batch()
    made = comparing_outside_a_study(tmp_path / "made", {slot: frozen_slot(slot) for slot in two}, arms=two, order=["L1", "L0"])
    told = made.evaluation_batch()
    assert told["arms"] == ["L1", "L0"] and told["runs"] == 12
    assert [line.split()[1] for line in told["script"]][:4] == ["teL1-s1-a", "teL0-s1-a", "teL0-s1-b", "teL1-s1-b"]


# ----------------------------------------------------------------------------- the provenance of shared knowledge
# The user's decision of 2026-11-26 (PROJECT.md D73): "Record which role first proposed any shared knowledge, how
# verification affected its scope, and whether a later task used it."
INITIAL = [{"name": "turn_lid", "kind": "skill_entry", "change": "initial", "on_record_before_the_study": {"first_written_by": "an Actor session before the three roles", "released_by": "the operator"}}]


def with_a_closed_cycle(tmp_path, **study_more) -> Probe:
    made = studied(tmp_path, final_differs=True, study={**STUDY, **study_more})
    state = {
        "snapshots": {"start": {"library": "L0", "part": "0040"}, "end": {"library": "L1", "part": "0050", "library_snapshot_sha256": "b" * 64}},
        "runs": {
            "r10": {"task": "T2", "valid": True, "session": "0050", "kind": "trial", "package": "p"},
            "r11": {"task": "T2", "valid": False, "session": "0050", "kind": "trial", "package": "p"},
            "old": {"task": "T2", "valid": True, "session": "0050", "kind": "history", "package": "p"},
            "other": {"task": "T1", "valid": True, "session": "0040", "kind": "publication", "package": "p"},
        },
    }
    (made.cycle / "state.json").write_text(json.dumps(state))
    log = made.log()
    log.add("actor_hand_over", chosen_by="actor:0050", changed=["a new part"], declaration_changed=["screw_lid"])
    log.add("considered", chosen_by="curator:0060", task="T2", skill="screw_lid", disposition="keep_local", why="one scene", entry=None)
    log.add("candidate", chosen_by="curator:0060", decision="narrow", summary="say where it holds", entries=[], package="t-c1", checks=[], scopes=[], adaptations=[])
    log.add("candidate_settled", chosen_by="host", decision="publish", reasons=[], version="L1", candidate="t-c1")
    made.traces = lambda state, runs: {run: {"registered": ["turn_lid"], "skills": {"turn_lid": {"available": True, "registered": True, "selected": 1, "executed": 1, "done": 1, "verified": 1}}, "library_functions": {}} for run in runs}
    return made


def test_the_provenance_is_compiled_at_the_boundary_from_the_cycles_record_and_the_library(tmp_path):
    made = with_a_closed_cycle(tmp_path, initial_library_provenance=INITIAL)
    told = made.provenance_record()
    assert told["after"] == "T2" and told["library"] == {"before": "L0", "after": "L1"}
    assert told["used_by_this_task"] == {"task": "T2", "items": 1, "used": ["turn_lid"]} and told["runs_read"] == ["r10"]     # the valid runs of this task made in this cycle
    kept = json.loads((made.study_dir() / study.PROVENANCE_FILE).read_text())
    opening, own = kept["boundaries"]
    assert opening["after"] == study.BEFORE_THE_STUDY and opening["library"] == {"before": None, "after": "L0"}
    assert opening["items"][0]["on_record_before_the_study"] == INITIAL[0]["on_record_before_the_study"]
    assert opening["items"][0]["later_use"][0]["task"] == "T2" and opening["items"][0]["later_use"][0]["ending"] == "verified"
    by_name = {item["name"]: item for item in own["items"]}
    assert set(by_name) == {"the library's documentation differs", "screw_lid"}
    assert by_name["the library's documentation differs"]["released_in_the_candidate_of"]["by"] == "curator:0060"
    assert by_name["screw_lid"]["first_proposed_by"]["role"] == "actor" and by_name["screw_lid"]["kept_local"][0]["by"] == "curator:0060"
    [logged] = [entry for entry in made.log().entries() if entry["step"] == "provenance"]
    assert logged["items"] == 2 and logged["used_by_this_task"] == ["turn_lid"]
    with pytest.raises(Refused, match="already"):
        again(made).provenance_record()


def test_no_provenance_is_compiled_before_the_boundary_or_without_what_is_on_record_of_the_first_library(tmp_path):
    made = with_a_closed_cycle(tmp_path / "a")
    with pytest.raises(Refused, match="initial_library_provenance"):
        made.provenance_record()
    early = with_a_closed_cycle(tmp_path / "b", initial_library_provenance=INITIAL)
    (early.study_dir() / "boundaries.json").write_text(json.dumps(json.loads((early.study_dir() / "boundaries.json").read_text())[:1]))
    with pytest.raises(Refused, match="boundary after this task"):
        early.provenance_record()


# ------------------------------------------------------- what each task places (evaluation version 8; PROJECT.md D78)
BOWL_PLACED = {"thing": "bowl_a", "ends": "upright"}
BOX_PLACED = {"thing": "box_a", "ends": "flat", "normal_xyz": [0.0, 0.0, 1.0]}
PLACING = {"evaluation_file": "handling.v8.json", "moved_thing": {TASK: "bowl_a", "box": "box_a", "drawer": None}, "placed": {TASK: BOWL_PLACED, "box": BOX_PLACED, "drawer": None}}
PLANS = {TASK: "plan-bowl", "box": "plan-box", "drawer": "plan-drawer"}


def placing(tmp_path, scoring=None, **more) -> Cycle:
    made = Cycle(
        registration(tmp_path, rehearsal=True, scoring=scoring or PLACING, plans=more.pop("plans", PLANS), score_script="score.sh", **more),
        root=tmp_path / "root", config=tmp_path / "config", ledger=tmp_path / "ledger.jsonl", tools=tmp_path / "tools",
    )
    made.cycle.mkdir(parents=True, exist_ok=True)
    return made


def test_a_batch_scores_every_run_with_what_the_task_of_its_plan_places(tmp_path):
    made = placing(tmp_path)
    script = Path(made.runs_script("a-batch", ["one r1 0040 plan-bowl cases d1", "check r2 a-label plan-drawer cases d2"])).read_text()
    assert script.count(f'"$T/score.sh" "$1" "{made.cycle}/placed/$3.json"') == 2 and '"$T/score.sh" "$1"\n' not in script
    assert json.loads((made.cycle / "placed" / "plan-bowl.json").read_text()) == BOWL_PLACED
    assert json.loads((made.cycle / "placed" / "plan-box.json").read_text()) == BOX_PLACED
    assert json.loads((made.cycle / "placed" / "plan-drawer.json").read_text()) is None      # a task that places nothing says so
    with pytest.raises(Refused, match="plan-of-nothing"):
        made.runs_script("another", ["one r3 0040 plan-of-nothing cases d1"])


def test_a_cycle_that_names_no_placed_thing_scores_its_runs_as_before(tmp_path):
    made = Cycle(registration(tmp_path, rehearsal=True, score_script="score.sh"), root=tmp_path / "root", config=tmp_path / "config", ledger=tmp_path / "ledger.jsonl", tools=tmp_path / "tools")
    made.cycle.mkdir(parents=True)
    script = Path(made.runs_script("a-batch", ["one r1 0040 a-plan cases d1"])).read_text()
    assert script.count('"$T/score.sh" "$1"\n') == 2 and "placed" not in script and not (made.cycle / "placed").exists()
    assert made.placed() is None


def test_the_task_of_the_sealed_comparison_says_what_it_places_in_the_sealed_registration(tmp_path):
    scoring = {**PLACING, "moved_thing": {**PLACING["moved_thing"], "later": "bowl_a"}}
    made = placing(tmp_path, scoring=scoring, sealed={"file": "sealed.json"})
    made.host.mkdir(parents=True, exist_ok=True)
    (made.host / "sealed.json").write_text(json.dumps({"words_no_workspace_may_hold": [], "downstream": {"task": "later", "plan": "plan-later", "placed": BOWL_PLACED}}))
    assert made.placed()["plan-later"] == BOWL_PLACED and made.placed_of("later") == BOWL_PLACED and made.placed_of("box") == BOX_PLACED
    (made.host / "sealed.json").write_text(json.dumps({"words_no_workspace_may_hold": [], "downstream": {"task": "later", "plan": "plan-later"}}))
    with pytest.raises(Refused, match="sealed registration does not say what"):
        made.placed()


@pytest.mark.parametrize(
    "change, words",
    [
        (lambda scoring, plans: scoring.update(evaluation_file="handling.v5.json"), "handling.v8.json"),
        (lambda scoring, plans: scoring["placed"].pop("drawer"), "does not say what drawer places"),
        (lambda scoring, plans: scoring["placed"].update(box={**BOX_PLACED, "thing": "bowl_a"}), "the thing the task moves"),
        (lambda scoring, plans: scoring["placed"].update(box={"thing": "box_a", "ends": "flat"}), "normal_xyz"),
        (lambda scoring, plans: plans.update(box="plan-bowl"), "one plan"),
        (lambda scoring, plans: scoring["placed"].update(nothing=None), "has no plan"),
    ],
)
def test_what_a_registration_of_placed_things_is_refused_for(tmp_path, change, words):
    scoring, plans = json.loads(json.dumps(PLACING)), dict(PLANS)
    change(scoring, plans)
    with pytest.raises(Refused, match=words):
        placing(tmp_path, scoring=scoring, plans=plans).placed()


def scored_v8(made: Cycle, name: str, *, placed, clean: bool, released: bool, goal: bool = True, second: bool | None = None, tipped_deg: float | None = None) -> None:
    """An evaluation of version 8 as the driver reads it; ``second`` is the verdict of the sensitivity reading (the primary one's when not given)."""
    directory = made.host / name
    directory.mkdir(parents=True)
    (directory / "summary.json").write_text(json.dumps({"bundle_hash": "b", "invalid_reasons": []}))
    (directory / "evaluation.json").write_text(json.dumps({"schema": 1, "complete": True, "task_success": goal}))
    thing = None if placed is None else placed["thing"]
    flat = placed is not None and placed["ends"] == "flat"
    second = clean if second is None else second
    told = None if placed is None else {**placed, "releases": [], "tipped_after_release_deg": tipped_deg, "tipped_after_release": not clean, "final_placement_credited": released}
    (directory / "handling.v8.json").write_text(json.dumps({
        "evaluation_version": 8, "placed": told, "clean": clean,
        "released_upright_and_stable": [thing] if released and not flat else [], "released_flat_and_stable": [thing] if released and flat else [],
        "sensitivity": {"reading": "release_tip_measured_and_not_scored", "tipped_after_release_deg": tipped_deg, "clean": second, "differs_by_the_tip_rule_alone": bool(second and not clean)},
    }))


def test_the_two_outcomes_of_a_run_are_read_apart(tmp_path):
    made = placing(tmp_path)
    scored_v8(made, "tipped", placed=BOWL_PLACED, clean=False, released=True, second=True, tipped_deg=31.0)
    scored_v8(made, "flat", placed=BOX_PLACED, clean=True, released=True)
    scored_v8(made, "opened", placed=None, clean=True, released=False)
    # version 8 is the primary reading and decides ``ok``; the sensitivity reading of the same record is told beside it
    assert made.primary("tipped", TASK) == {
        "goal_at_end": True, "moved_thing_released_upright_and_stable": True, "objects_protected_throughout": False,
        "final_placement": True, "handling_quality": False, "primary": False, "sensitivity": {"handling_quality": True, "primary": True}, "valid": True, "ok": False,
    }
    assert made.primary("flat", "box")["sensitivity"] == {"handling_quality": True, "primary": True}
    assert made.primary("flat", "box")["final_placement"] is True and made.primary("flat", "box")["handling_quality"] is True and made.primary("flat", "box")["ok"] is True
    assert made.primary("opened", "drawer") == {"goal_at_end": True, "objects_protected_throughout": True, "primary": True, "valid": True, "ok": True}


def test_a_run_scored_with_another_placed_thing_than_its_tasks_is_refused(tmp_path):
    made = placing(tmp_path)
    scored_v8(made, "as-the-box", placed=BOX_PLACED, clean=True, released=True)
    scored_v8(made, "as-nothing", placed=None, clean=True, released=True)
    for run in ("as-the-box", "as-nothing"):
        with pytest.raises(Refused, match="was not scored with what its task places"):
            made.primary(run, TASK)
    with pytest.raises(Refused, match="was not scored with what its task places"):
        made.primary("as-the-box", "drawer")


def test_the_tally_counts_final_placement_and_handling_quality_apart_over_the_runs_that_were_executed(tmp_path):
    book = {slot: frozen_slot(slot) for slot in SLOTS if slot != "first.1"}
    made = comparing(tmp_path, {**book, "first.1": {**REFUSED_TWICE, "terminal": "no_runnable_submission"}})
    made.runs_script = lambda name, lines: lines
    made.evaluation_batch()
    for slot in ("first.2", "no_library.1", "no_library.2"):
        for start in ("s1", "s2"):
            ran(made, f"te{slot}-{start}-a", f"b-{slot}")
    tipped = "teno_library.2-s2-a"
    made.primary = lambda run, task: {"primary": run != tipped, "final_placement": True, "handling_quality": run != tipped, "valid": True, "ok": run != tipped}
    told = made.comparison_tally()
    assert {key: told["by_preparation"]["no_library.2"][key] for key in ("executed", "primary_met", "final_placement_met", "handling_quality_met")} == {
        "executed": 2, "primary_met": 1, "final_placement_met": 2, "handling_quality_met": 1,
    }
    # a preparation with no runnable submission: its starts stay in the denominator of the primary outcome; what only an execution shows is unmeasured
    assert told["by_preparation"]["first.1"]["primary_met"] == 0 and told["by_preparation"]["first.1"]["denominator"] == 2
    assert told["by_preparation"]["first.1"]["final_placement_met"] is None and told["by_preparation"]["first.1"]["handling_quality_met"] is None
    counted = ("preparations", "no_runnable_submission", "assigned", "executed", "primary_met", "denominator", "final_placement_met", "handling_quality_met")
    assert {key: told["by_arm"]["no_library"][key] for key in counted} == {
        "preparations": 2, "no_runnable_submission": 0, "assigned": 4, "executed": 4, "primary_met": 3, "denominator": 4, "final_placement_met": 4, "handling_quality_met": 3,
    }
    assert {key: told["by_arm"]["first"][key] for key in counted} == {
        "preparations": 2, "no_runnable_submission": 1, "assigned": 4, "executed": 2, "primary_met": 2, "denominator": 4, "final_placement_met": 2, "handling_quality_met": 2,
    }


# The user's decision of 2026-11-27 19:12 (PROJECT.md D79): "Please preregister and report both scoring readings on the
# same trajectories. Keep version 8 as the primary outcome. Add a sensitivity analysis in which release-phase tipping
# is measured and reported, but crossing the angle threshold alone does not fail handling quality ... Report the paired
# counts by task and arm, identify how many verdicts change solely because of the tipping rule, and give the measured
# angles for those cases in the host report. This requires no additional episodes."
def read_as(placement: bool, quality: bool, second: bool) -> dict:
    return {
        "final_placement": placement, "handling_quality": quality, "primary": placement and quality, "valid": True, "ok": placement and quality,
        "sensitivity": {"handling_quality": second, "primary": placement and second},
    }


def test_the_tally_counts_both_registered_readings_of_the_same_runs_by_preparation_and_by_arm(tmp_path):
    book = {slot: frozen_slot(slot) for slot in SLOTS if slot != "first.1"}
    made = comparing(tmp_path, {**book, "first.1": {**REFUSED_TWICE, "terminal": "no_runnable_submission"}})
    made.runs_script = lambda name, lines: lines
    made.evaluation_batch()
    for slot in ("first.2", "no_library.1", "no_library.2"):
        for start in ("s1", "s2"):
            ran(made, f"te{slot}-{start}-a", f"b-{slot}")
    outcomes = {"teno_library.2-s2-a": read_as(True, False, True), "teno_library.1-s1-a": read_as(True, False, False)}     # a recovered tip; a drop
    made.primary = lambda run, task: outcomes.get(run, read_as(True, True, True))
    told = made.comparison_tally()
    second = told["by_preparation"]["no_library.2"]
    assert second["primary_met"] == 1 and second["sensitivity_primary_met"] == 2 and second["handling_quality_met"] == 1 and second["sensitivity_handling_quality_met"] == 2
    assert second["paired"]["primary_outcome"] == {"met_by_both": 1, "met_by_the_sensitivity_reading_only": 1, "met_by_the_primary_reading_only": 0, "met_by_neither": 0}
    assert second["paired"]["primary_outcome_differs_by_the_tip_rule_alone"] == ["teno_library.2-s2-a"]
    # the drop fails both readings
    assert told["by_preparation"]["no_library.1"]["paired"]["primary_outcome"] == {"met_by_both": 1, "met_by_the_sensitivity_reading_only": 0, "met_by_the_primary_reading_only": 0, "met_by_neither": 1}
    # a preparation with no runnable submission fails both readings on every assigned start, and has no executed pair
    ended = told["by_preparation"]["first.1"]
    assert ended["primary_met"] == 0 and ended["sensitivity_primary_met"] == 0 and ended["denominator"] == 2 and ended["sensitivity_handling_quality_met"] is None and ended["paired"] is None
    assert told["by_arm"]["no_library"]["sensitivity_primary_met"] == 3 and told["by_arm"]["no_library"]["sensitivity_handling_quality_met"] == 3
    assert told["by_arm"]["no_library"]["paired_primary_outcome"] == {"met_by_both": 2, "met_by_the_sensitivity_reading_only": 1, "met_by_the_primary_reading_only": 0, "met_by_neither": 1, "assigned_and_not_executed": 0}
    assert told["by_arm"]["first"]["paired_primary_outcome"] == {"met_by_both": 2, "met_by_the_sensitivity_reading_only": 0, "met_by_the_primary_reading_only": 0, "met_by_neither": 0, "assigned_and_not_executed": 2}
    assert told["by_arm"]["first"]["sensitivity_primary_met"] == 2 and told["by_arm"]["first"]["denominator"] == 4


def test_a_run_scored_without_the_sensitivity_reading_is_refused_by_its_name(tmp_path):
    made = placing(tmp_path)
    scored_v8(made, "early", placed=BOWL_PLACED, clean=True, released=True)
    scored = json.loads((made.host / "early" / "handling.v8.json").read_text())
    del scored["sensitivity"]
    (made.host / "early" / "handling.v8.json").write_text(json.dumps(scored))
    with pytest.raises(Refused, match="early has no sensitivity reading"):
        made.primary("early", TASK)


def test_both_readings_are_reported_as_pairs_by_task_and_by_arm_with_the_angles_on_the_hosts_side_only(tmp_path):
    scoring = {**PLACING, "moved_thing": {**PLACING["moved_thing"], "later": "bowl_a"}}
    made = placing(tmp_path, scoring=scoring, sealed={"file": "sealed.json"})
    test = {"task": "later", "plan": "plan-later", "placed": BOWL_PLACED, "arms": SLOTS, "order": sorted(SLOTS), "starts": ["s1"], "letters": ["a"]}
    (made.host / "sealed.json").write_text(json.dumps({"words_no_workspace_may_hold": [], "downstream": test}))
    runs = {
        "t-d1-0040": {"task": TASK, "valid": True, "kind": "test"}, "t-d2-0040": {"task": TASK, "valid": True, "kind": "test"}, "t-d3-0040": {"task": TASK, "valid": False, "kind": "test"},
        "old-1": {"task": TASK, "valid": True, "kind": "history"},
        "t-pub-box": {"task": "box", "valid": True, "kind": "publication"}, "t-pub-drawer": {"task": "drawer", "valid": True, "kind": "publication"},
    }
    (made.cycle / "state.json").write_text(json.dumps({"runs": runs}))
    scored_v8(made, "t-d1-0040", placed=BOWL_PLACED, clean=True, released=True, tipped_deg=7.0)
    scored_v8(made, "t-d2-0040", placed=BOWL_PLACED, clean=False, released=True, second=True, tipped_deg=31.0)      # tipped at its release and rocked back
    scored_v8(made, "old-1", placed=BOWL_PLACED, clean=False, released=True, second=True, tipped_deg=17.5)
    scored_v8(made, "t-pub-box", placed=BOX_PLACED, clean=False, released=True, second=False, tipped_deg=3.0)      # another effect: both readings fail
    scored_v8(made, "t-pub-drawer", placed=None, clean=True, released=False)
    book = {"arms": {slot: frozen_slot(slot) for slot in SLOTS}, "runs": [{"name": f"te{slot}-s1-a", "arm": slot, "expected_bundle_hash": "b"} for slot in sorted(SLOTS)]}
    (made.cycle / "downstream.json").write_text(json.dumps(book))
    for slot in sorted(SLOTS):
        scored_v8(made, f"te{slot}-s1-a", placed=BOWL_PLACED, clean=slot != "first.2", released=True, second=True, tipped_deg=40.0 if slot == "first.2" else 2.0)
    told = made.paired_readings()
    own = told["by_task"][TASK]["of_this_cycle"]
    assert own["runs"] == 2 and own["primary_outcome"] == {"met_by_both": 1, "met_by_the_sensitivity_reading_only": 1, "met_by_the_primary_reading_only": 0, "met_by_neither": 0}
    assert told["by_task"][TASK]["of_earlier_rounds"]["runs"] == 1 and told["by_task"][TASK]["of_earlier_rounds"]["primary_outcome"]["met_by_the_sensitivity_reading_only"] == 1
    assert told["by_task"]["box"]["of_this_cycle"]["primary_outcome"]["met_by_neither"] == 1
    assert told["by_task"]["drawer"]["of_this_cycle"]["primary_outcome"]["met_by_both"] == 1          # a task that places nothing has one reading
    assert told["sealed_comparison"]["by_arm"]["first"]["primary_outcome"] == {"met_by_both": 1, "met_by_the_sensitivity_reading_only": 1, "met_by_the_primary_reading_only": 0, "met_by_neither": 0}
    assert told["sealed_comparison"]["by_arm"]["no_library"]["primary_outcome"]["met_by_both"] == 2
    assert told["verdicts_that_differ_by_the_tip_rule_alone"] == {"handling_quality": 3, "primary_outcome": 3}
    # the measured angle of each of those cases, for the host's report
    assert [(case["run"], case["of"], case["tipped_after_release_deg"]) for case in told["cases"]] == [
        ("old-1", f"task {TASK}, of earlier rounds", 17.5), ("t-d2-0040", f"task {TASK}, of this cycle", 31.0), ("tefirst.2-s1-a", "sealed comparison, arm first", 40.0),
    ]
    # the whole report is kept on the host's side, beside the cycle's own record, and the cycle's record is given no line of it
    report = made.cycle / "paired_readings.json"
    assert told["report"] == str(report) and json.loads(report.read_text())["cases"] == told["cases"]
    assert report.is_relative_to(made.host) and not (made.cycle / "cycle.jsonl").exists()


def test_the_paired_report_refuses_a_run_that_is_not_scored_by_the_registered_version(tmp_path):
    made = placing(tmp_path)
    (made.cycle / "state.json").write_text(json.dumps({"runs": {"t-d1-0040": {"task": TASK, "valid": True, "kind": "test"}}}))
    (made.host / "t-d1-0040").mkdir(parents=True)
    (made.host / "t-d1-0040" / "summary.json").write_text(json.dumps({"bundle_hash": "b", "invalid_reasons": []}))
    with pytest.raises(Refused, match="t-d1-0040 has no evaluation of the registered version"):
        made.paired_readings()


def test_a_cycle_is_not_opened_when_what_its_tasks_place_is_not_in_order(tmp_path):
    scoring = json.loads(json.dumps(PLACING))
    scoring["placed"].pop("drawer")
    with pytest.raises(Refused, match="does not say what drawer places"):
        placing(tmp_path, scoring=scoring).open_cycle()


def test_version_10_of_the_actors_harness_is_registered_with_the_fifth_version_of_the_cycles_harness_and_no_earlier_one(tmp_path):
    # Framework 0.47.0 (the user, 2026-12-09: "Keep this opt-in as `actor_harness: 10` with `cycle_harness: 5`."): a cycle that registers the
    # one without the other is not opened, so that no cycle of an earlier version of the cycle's harness is read by the rule of version 10.
    for number, more in enumerate(({"actor_harness": 10}, {"actor_harness": 10, "cycle_harness": 4}, {"actor_harness": 10, "cycle_harness": 3})):
        made = placing(tmp_path / str(number), **more)
        with pytest.raises(Refused, match="is registered with the fifth version of the cycle's harness"):
            made.open_cycle()
        assert not (made.cycle / "state.json").exists()
    # The rule refuses nothing else: an earlier version of the Actor's harness with any version of the cycle's, and version 10 with the fifth,
    # go on to the rest of the opening (which this small registration does not carry further).
    for number, more in enumerate(({"actor_harness": 9, "cycle_harness": 3}, {"actor_harness": 9, "cycle_harness": 5}, {"actor_harness": 10, "cycle_harness": 5}, {})):
        with pytest.raises(Exception) as raised:
            placing(tmp_path / f"on-{number}", **more).open_cycle()
        assert "is registered with the fifth version of the cycle's harness" not in str(raised.value)


def test_what_the_tasks_place_can_be_read_from_the_command_line_without_the_guard_of_a_step(tmp_path, capsys):
    path = registration(tmp_path, scoring=PLACING, plans=PLANS)        # no digest of the host and no rehearsal: a step that changes something is refused
    places = ["--registration", str(path), "--run-root", str(tmp_path / "root"), "--config-dir", str(tmp_path / "config"), "--ledger", str(tmp_path / "ledger.jsonl")]
    assert main([*places, "placed"]) == 0
    assert json.loads(capsys.readouterr().out)["plan-box"] == BOX_PLACED
    assert main([*places, "open_cycle"]) == 2


def test_what_the_tasks_place_is_written_for_the_operators_scorer_before_any_batch(tmp_path):
    """The runs of earlier rounds that a cycle reads are scored by the registered version too: the files are there before the first batch."""
    made = placing(tmp_path)
    told = made.placed_write()
    assert told["plans"] == {"plan-bowl": BOWL_PLACED, "plan-box": BOX_PLACED, "plan-drawer": None}
    assert json.loads((Path(told["directory"]) / "plan-box.json").read_text()) == BOX_PLACED
    plain = Cycle(registration(tmp_path / "plain", rehearsal=True), root=tmp_path / "plain/root", config=tmp_path / "config", ledger=tmp_path / "ledger.jsonl")
    with pytest.raises(Refused, match="names no placed thing"):
        plain.placed_write()


def test_a_run_without_the_registered_evaluation_is_refused_by_its_name(tmp_path):
    made = placing(tmp_path)
    scored_v8(made, "scored", placed=BOWL_PLACED, clean=True, released=True)
    (made.host / "scored" / "handling.v8.json").rename(made.host / "scored" / "handling.v5.json")      # an evaluation of an earlier version is not the registered one
    with pytest.raises(Refused, match="scored has no evaluation of the registered version"):
        made.primary("scored", TASK)


# ----------------------------------------------------------------------------- the regression cases of a publication
def test_the_regression_cases_of_a_publication_are_under_one_label_or_from_the_catalog_or_named_task_by_task(tmp_path):
    """Framework 0.32.0. A later learning task of a study checks a candidate against the tasks before the study on their
    registered validation starts (checks of the frozen arm) and against the earlier learning tasks of the study on their
    development starts (episodes of the frozen arm's session): the label is then given task by task. One label for
    every task, and no label at all, are read as before."""
    tasks = {TASK: {}, "drawer": {}, "earlier": {}}
    cases = {TASK: {"d1": {"cases": "dev", "scene": "s"}}, "drawer": {"g1": {"cases": "dev-drawer", "scene": "s"}}, "earlier": {"d1": {"cases": "dev-earlier", "scene": "s"}}}
    state = {"trials": {}, "runs": {}}
    acceptance = {"kind": "acceptance", "task": TASK, "start": "d1", "cases": "dev", "how": "episode"}

    def comparisons(regression, name):
        return cycle(tmp_path / name, tasks=tasks, cases=cases, publication={"acceptance": ["d1"], "regression": regression}).required_comparisons(state)

    assert comparisons({"tasks": {"drawer": ["v-one"], "earlier": ["d1"]}, "cases": {"drawer": "validation"}}, "by-task") == [
        acceptance,
        {"kind": "regression", "task": "drawer", "start": "v-one", "cases": "validation", "how": "check"},
        {"kind": "regression", "task": "earlier", "start": "d1", "cases": "dev-earlier", "how": "episode"},
    ]
    assert comparisons({"tasks": {"drawer": ["v-one"]}, "cases": "validation"}, "one-label")[1:] == [{"kind": "regression", "task": "drawer", "start": "v-one", "cases": "validation", "how": "check"}]
    assert comparisons({"tasks": {"drawer": ["g1"]}, "cases": None}, "catalog")[1:] == [{"kind": "regression", "task": "drawer", "start": "g1", "cases": "dev-drawer", "how": "episode"}]
    with pytest.raises(Refused, match="names a label for the task `nowhere`"):
        comparisons({"tasks": {"drawer": ["v-one"]}, "cases": {"nowhere": "validation"}}, "unknown")


# ----------------------------------------------------------------------------- the words of another role in the Actor's own file (0.46.1)
def test_the_actors_own_file_is_no_leak_of_a_proposal_that_quotes_it(tmp_path):
    """Framework 0.46.1: the words of another role may be in no file of an Actor's workspace but a copy of what the Actor handed over.

    The first task of the sequence of round 40. The Proposer of a cycle of the fifth version is given the frozen
    program; one put a question of the Actor's ``expectations.json`` into its proposal word for word, and the
    preparation of the revision after that proposal's trials was refused for the Actor's own file (the sentence
    here is made up). What is sealed is looked for in every file as before.
    """
    from friday_agent import development

    made = cycle(tmp_path)
    sentence = "Does an episode count as complete when the lid is shut at the end but the monitor did not declare it?"
    state = {"sessions": {"actor": ["0001", "0002"], "proposer": ["0003"], "curator": []}}
    handed = made.out_dir("0002")
    handed.mkdir(parents=True)
    (handed / "expectations.json").write_text(json.dumps({"questions": [sentence]}))
    (handed / "program.py").write_text("def run(model, options):\n    return None\n")
    own = made.handed_over_by_the_actor(state, "0002")
    assert len(own) == 2 and own == made.handed_over_by_the_actor(state)       # a session that handed nothing over adds nothing; the part is one of the sessions
    earlier = made.out_dir("0900")
    earlier.mkdir(parents=True)
    (earlier / "notes.md").write_text("the part of an earlier cycle\n")
    assert len(made.handed_over_by_the_actor(state, "0900")) == 3             # the part a session is opened for, of whichever cycle

    def workspace(session: str) -> Path:
        work = development._workspace(made.where(), session)
        for folder in ("previous", "out"):
            (work / folder).mkdir(parents=True)
            for path in handed.iterdir():
                (work / folder / path.name).write_bytes(path.read_bytes())
        (made.dev / session).mkdir(parents=True, exist_ok=True)
        return work

    # The Proposer put the Actor's sentence into its proposal: the copies of the Actor's own file are no leak of it.
    work = workspace("0004")
    made.stop_on_leaks("0004", ["the sealed goal"], who="the Actor", others=[sentence], own=own)
    assert work.is_dir() and not (made.cycle / "cycle.jsonl").exists()
    # As 0.46.0 read it, and as a caller that names no file of the role still does: the same workspace is refused, and removed.
    with pytest.raises(Refused, match="previous/expectations.json"):
        made.stop_on_leaks("0004", [], who="the Actor", others=[sentence])
    assert not work.exists() and not (made.dev / "0004").exists()
    # The sentence in a file the host wrote is a leak, whoever wrote the sentence first.
    work = workspace("0005")
    (work / "feedback.md").write_text(f"- {sentence}\n")
    with pytest.raises(Refused, match="feedback.md"):
        made.stop_on_leaks("0005", [], who="the Actor", others=[sentence], own=own)
    assert not work.exists()
    # A file that is no longer the copy is looked into.
    work = workspace("0006")
    (work / "out" / "expectations.json").write_text(json.dumps({"questions": [sentence, "another"]}))
    with pytest.raises(Refused, match="out/expectations.json"):
        made.stop_on_leaks("0006", [], who="the Actor", others=[sentence], own=own)
    # What is sealed is looked for in every file, the Actor's own copies too.
    workspace("0007")
    with pytest.raises(Refused, match="previous/expectations.json"):
        made.stop_on_leaks("0007", ["count as complete"], who="the Actor", others=[sentence], own=own)
    refused = [entry for entry in made.log().entries() if entry["step"] == "launch_refused"]
    assert [entry["session"] for entry in refused] == ["0004", "0005", "0006", "0007"]
