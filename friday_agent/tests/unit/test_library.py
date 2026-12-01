"""The released skill library (framework 0.30.0): identity of an implementation, evidence levels, decisions, versions."""

from __future__ import annotations

import json

import pytest

from friday_agent import library, skill_model
from test_reuse_round import ARM, README
from test_shared_round import _shared_entry


def package(tmp_path, name: str, *, arm: str = ARM, entries=None, readme: str = README):
    """A shared package: one file of code, its manifest, its documentation and the entries of the skills it shares."""
    directory = tmp_path / name
    directory.mkdir(parents=True)
    (directory / "arm.py").write_text(arm)
    (directory / "README.md").write_text(readme)
    (directory / "package.json").write_text(json.dumps({"name": "arm", "from_session": "0002", "files": ["arm.py"]}))
    (directory / "skill_model.json").write_text(json.dumps({"schema": 1, "skills": [_shared_entry()] if entries is None else entries}))
    return directory


def use(skill="raise_arm", *, implementation, goal, record, verified=True, quality_met=True):
    return {"skill": skill, "implementation": implementation, "goal": goal, "record": record, "verified": verified, "quality_met": quality_met}


# ---------------------------------------------------------------------------------- identity
def test_the_identity_of_an_implementation_ignores_comments_documentation_and_functions_it_does_not_reach(tmp_path):
    first = package(tmp_path, "a")
    commented = package(tmp_path, "b", arm="# a comment at the top\n" + ARM, readme=README + "\nMore words.\n")
    unrelated = package(tmp_path, "c", arm=ARM + "\n\ndef settle_time():\n    return 3\n")

    digest = library.implementation_sha256(first, "raise_arm")

    assert library.implementation_sha256(commented, "raise_arm") == digest
    assert library.implementation_sha256(unrelated, "raise_arm") == digest
    assert library.snapshot_sha256(commented) != library.snapshot_sha256(first) != library.snapshot_sha256(unrelated)
    assert library.implementations(first) == {"raise_arm": digest}


def test_a_changed_function_the_skill_reaches_a_changed_entry_or_a_changed_constant_is_another_implementation(tmp_path):
    first = package(tmp_path, "a")
    digest = library.implementation_sha256(first, "raise_arm")
    # `turn` is not named by the entry: the functions of the skill reach it.
    assert "def turn(" in ARM and "turn" not in library._entry_functions(_shared_entry())
    body = package(tmp_path, "b", arm=ARM.replace("def turn(", "def turn_before(", 1) + "\n\ndef turn(index, by):\n    return None\n")
    entry = _shared_entry()
    entry["effects"][0]["tolerance"] = 0.5
    declared = package(tmp_path, "c", entries=[entry])
    constant = package(tmp_path, "d", arm="A_NEW_CONSTANT = 3\n" + ARM)

    assert library.implementation_sha256(body, "raise_arm") != digest
    assert library.implementation_sha256(declared, "raise_arm") != digest
    assert library.implementation_sha256(constant, "raise_arm") != digest
    with pytest.raises(KeyError):
        library.implementation_sha256(first, "no_such_skill")


# ---------------------------------------------------------------------------------- the trace
def planner_row(told):
    return {"event": "skill_search", "planner": told}


def test_the_trace_of_a_record_tells_available_registered_selected_executed_and_verified():
    rows = [
        {"record": "reset"},
        planner_row({"kind": "search", "chosen": {"steps": [{"skill": "raise_arm"}, {"skill": "press"}]}}),
        planner_row({"kind": "step_start", "skill": "raise_arm"}),
        planner_row({"kind": "step", "skill": "raise_arm", "execution": {"status": "done"}, "judgement": "as_predicted"}),
        planner_row({"kind": "search", "chosen": {"steps": [{"skill": "press"}]}}),
        planner_row({"kind": "step", "skill": "press", "execution": {"status": "done"}, "judgement": "contradicted"}),
        planner_row({"kind": "search", "chosen": None}),
        {"event": "skill_search", "planner": "not a mapping"},
    ]

    told = library.skill_trace(rows, available=("raise_arm", "lower_arm"), registered=("raise_arm",))

    assert told["raise_arm"] == {"available": True, "registered": True, "selected": 1, "executed": 1, "done": 1, "verified": 1}
    assert told["lower_arm"] == {"available": True, "registered": False, "selected": 0, "executed": 0, "done": 0, "verified": 0}
    # A skill of the task's own: executed, done, and not verified, because an effect was contradicted.
    assert told["press"] == {"available": False, "registered": False, "selected": 2, "executed": 1, "done": 1, "verified": 0}


# ---------------------------------------------------------------------------------- evidence levels
def test_a_skill_supported_by_one_goal_is_a_candidate_and_by_two_goals_is_validated_across_two_goals():
    current = {"raise_arm": "h1"}
    one = [use(implementation="h1", goal="Open the drawer", record="r1"), use(implementation="h1", goal="Open the drawer", record="r2")]

    assert library.evidence_levels(current, one)["raise_arm"]["level"] == "candidate"
    told = library.evidence_levels(current, [*one, use(implementation="h1", goal="Put the bottle on the cabinet", record="r3")])["raise_arm"]
    assert told["level"] == "validated_across_two_goals"
    assert told["supported_by"] == {"Open the drawer": ["r1", "r2"], "Put the bottle on the cabinet": ["r3"]}
    assert told["runs_of_this_implementation"] == 3 and told["runs_of_another_implementation"] == 0


def test_a_second_goal_counts_only_with_the_same_implementation_its_effect_verified_and_its_quality_met():
    current = {"raise_arm": "h1"}
    first = use(implementation="h1", goal="Open the drawer", record="r1")

    for second in (
        use(implementation="h0", goal="Put the bottle on the cabinet", record="r3"),  # another implementation ran
        use(implementation="h1", goal="Put the bottle on the cabinet", record="r3", verified=False),
        use(implementation="h1", goal="Put the bottle on the cabinet", record="r3", quality_met=False),
        use(implementation="h1", goal="Open the drawer", record="r3"),  # the same goal again
    ):
        assert library.evidence_levels(current, [first, second])["raise_arm"]["level"] == "candidate"
    assert library.evidence_levels(current, [first, use(implementation="h0", goal="x", record="r3")])["raise_arm"]["runs_of_another_implementation"] == 1


# ---------------------------------------------------------------------------------- the decision
def run(task, start, parent_ok, candidate_ok):
    return {"task": task, "start": start, "parent_ok": parent_ok, "candidate_ok": candidate_ok}


def test_the_decision_on_a_candidate_follows_the_fixed_criteria():
    passed = [run("bowl", "a1", True, True)]
    kept = [run("drawer", "g1", True, True), run("bowl", "g2", False, False)]
    seen = {"lower_arm": ["a1"]}

    def decide(**changes):
        fields = dict(identical=False, static_refusals=(), acceptance=passed, regression=kept, effects=seen)
        fields.update(changes)
        return library.decide(**fields)

    assert decide(identical=True, acceptance=(), regression=(), effects={})["decision"] == "retain"
    published = decide()
    # A run both versions fail is told and does not decide.
    assert published["decision"] == "publish" and "task bowl, start g2" in published["reasons"][1]
    refused = decide(static_refusals=("package/arm.py: it does not parse",))
    assert refused["decision"] == "reject" and refused["reasons"] == ["static check: package/arm.py: it does not parse"]
    lost = decide(regression=[*kept, run("drawer", "g3", True, False)])
    assert lost["decision"] == "reject" and "regression: task drawer, start g3" in lost["reasons"][0]
    assert decide(acceptance=[run("bowl", "a1", True, False)])["decision"] == "reject"  # a run lost in acceptance is a run lost
    # Nothing lost, but the new skill produced its expected effect nowhere, or a run was not made: kept beside the library.
    unseen = decide(effects={"lower_arm": []})
    assert unseen["decision"] == "keep_as_candidate" and "`lower_arm` produced its expected effect in no acceptance run" in unseen["reasons"][0]
    assert decide(acceptance=[run("bowl", "a1", True, None)])["decision"] == "keep_as_candidate"
    # A task the parent version cannot run at all is no run lost; a narrowing adds no skill and needs no effect.
    assert decide(acceptance=[run("bottle", "a1", None, True)])["decision"] == "publish"
    assert decide(effects={})["decision"] == "publish"


# ---------------------------------------------------------------------------------- versions on disk
def settle(root, candidate, **options):
    fields = dict(
        name="c1", version="L1", parent="L0", package_dir=candidate, proposal={"decision": "template", "summary": "a shared skill"},
        proposed_by={"role": "curator", "session": "0031"}, static_refusals=(), acceptance=[run("bowl", "a1", True, True)], regression=[run("drawer", "g1", True, True)],
        effects={"lower_arm": ["a1"]},
    )
    fields.update(options)
    return library.settle_candidate(root, **fields)


def test_the_initial_library_is_kept_as_a_version_written_once(tmp_path):
    root = tmp_path / "library"
    first = package(tmp_path, "registered")
    digest = library.implementation_sha256(first, "raise_arm")
    uses = [use(implementation=digest, goal="Open the drawer", record="r1"), use(implementation=digest, goal="Put the bottle on the cabinet", record="r2")]

    told = library.release_initial(root, "L0", first, label="shared-1", by="Agent B (operator)", note="the package of round 18", uses=uses)

    assert told["version"] == "L0" and told["parent"] is None and told["decision"] == "initial" and told["shared_skills"] == ["raise_arm"]
    assert told["snapshot_sha256"] == library.snapshot_sha256(first) and told["implementations"] == {"raise_arm": digest}
    assert told["evidence"]["raise_arm"]["level"] == "validated_across_two_goals"
    assert library.read_version(root, "L0") == told and library.current(root) == told
    assert sorted(path.name for path in (root / "L0" / "package").iterdir()) == ["README.md", "arm.py", "package.json", "skill_model.json"]
    with pytest.raises(FileExistsError):
        library.release_initial(root, "L0", first, label="shared-1", by="Agent B (operator)", note="again")
    with pytest.raises(ValueError, match="letters, digits"):
        library.release_initial(root, "../L0", first, label="shared-1", by="Agent B (operator)", note="a path")


def test_a_published_candidate_is_a_new_version_with_its_parent_its_proposal_and_its_checks(tmp_path):
    root = tmp_path / "library"
    library.release_initial(root, "L0", package(tmp_path, "registered"), label="shared-1", by="Agent B (operator)", note="initial")
    entry = _shared_entry()
    lower = {**entry, "name": "lower_arm"}
    candidate = package(tmp_path, "candidate", entries=[entry, lower])

    told = settle(root, candidate, label="shared-2")

    assert told["decision"] == "publish" and told["version"] == "L1" and told["parent"] == "L0" and told["by"] == {"role": "curator", "session": "0031"}
    assert told["shared_skills"] == ["lower_arm", "raise_arm"] and told["proposal"]["decision"] == "template"
    assert told["checks"]["regression"] == [run("drawer", "g1", True, True)] and told["checks"]["expected_effect_seen_in"] == {"lower_arm": ["a1"]}
    # The unchanged skill is the implementation it was; nothing on record has run the new one, so both are candidates here.
    assert told["implementations"]["raise_arm"] == library.read_version(root, "L0")["implementations"]["raise_arm"]
    assert {name: entry["level"] for name, entry in told["evidence"].items()} == {"lower_arm": "candidate", "raise_arm": "candidate"}
    assert [record["version"] for record in library.versions(root)] == ["L0", "L1"] and library.current(root)["version"] == "L1"


def test_a_candidate_that_loses_a_regression_run_is_rejected_and_the_library_stays_where_it_was(tmp_path):
    root = tmp_path / "library"
    library.release_initial(root, "L0", package(tmp_path, "registered"), label="shared-1", by="Agent B (operator)", note="initial")
    candidate = package(tmp_path, "candidate", arm=ARM.replace("def turn(", "def turn_before(", 1) + "\n\ndef turn(index, by):\n    return None\n")

    told = settle(root, candidate, regression=[run("drawer", "g1", True, False)], effects={"raise_arm": ["a1"]})

    assert told["decision"] == "reject" and told["version"] is None and told["candidate"] == "c1" and "regression" in told["reasons"][0]
    assert library.current(root)["version"] == "L0" and not (root / "L1").exists()
    kept = json.loads((root / "candidates" / "c1" / "release.json").read_text())
    assert kept["decision"] == "reject" and kept["snapshot_sha256"] == library.snapshot_sha256(candidate)
    with pytest.raises(FileExistsError):
        settle(root, candidate, regression=[run("drawer", "g1", True, False)])


def test_retaining_the_library_publishes_nothing_and_a_changed_version_on_disk_is_refused(tmp_path):
    root = tmp_path / "library"
    first = package(tmp_path, "registered")
    library.release_initial(root, "L0", first, label="shared-1", by="Agent B (operator)", note="initial")

    told = settle(root, first, proposal={"decision": "retain", "summary": "nothing merits sharing yet"}, acceptance=(), regression=(), effects={})

    assert told["decision"] == "retain" and told["version"] is None and library.current(root)["version"] == "L0"
    target = root / "L0" / "package" / "arm.py"
    target.chmod(0o600)
    target.write_text(ARM + "\n# changed after it was published\n")
    with pytest.raises(ValueError, match="not what was published"):
        library.read_version(root, "L0")
    assert skill_model.EXAMPLE_PROGRAM  # the package of these tests is the guide's example
