"""Version 4 of the Actor's harness (framework 0.32.0; the user's decisions of 2026-11-26 and 2026-11-27, PROJECT.md
D73 to D75): the sentence on the skill catalog, the common file beside the library, the neutral examples in place of
the earlier tasks, and each task's own requirement in the user's words. Versions 1 to 3 stay what they were."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from test_transfer_round import friday_material, prepared, public_record

from friday_agent import neutral_materials, quality_principles, transfer_round

CATALOG = "Inspect the supplied skill catalog, which may be empty, and decide which entries, if any, to register."
REQUIREMENT = "By the end of the episode, the thing must be released, lying flat, and stably supported on the place. Protect objects throughout the episode."
PREFERENCE = "The thing should end lying flat."
EARLIER = {
    1: ("c0adbfd69e0749a4df6ecb3a79eac0d47e0ce3940e5fff2423c19e2b8d3ba30d", "48f6e44de9fa235371661d6520fb2446f1b2733cf9d918f9a18d4d4de4663dbb", None),
    2: ("3f80ca8523e272d503dd2f9bfde99b51798413dbb8bb46d0c602cb60f873ccfd", "5051b7af584ef7ac023de6c6be87c5ce32c046ed279be59c6ecaf3e0500631a6", "b3ec7b8255d1da3470bb3796b784c891f91cf889aaa0eecf2072fe8885a3f157"),
    3: ("3f80ca8523e272d503dd2f9bfde99b51798413dbb8bb46d0c602cb60f873ccfd", "1a940cc3fa5f06ddd48559483fb624c9db80fd760b57bc96197d2276cf315fc2", "141a2b9029a7b13da4d84b650f118fc94b9833f590416b21a2badbc45a05cb10"),
}


def material(tmp_path, files=("common.py", "library.py")):
    given = friday_material(tmp_path)
    for name in files:
        (given["package_dir"] / name).write_text(f"# {name}\n")
    given["package"] = {**given["package"], "files": list(files)}
    given["neutral"] = True
    return given


def text_of(told):
    return (Path(told["workspace"]) / "task.md").read_text()


def test_the_texts_of_versions_1_to_3_are_what_they_were_to_the_byte():
    for version, (new_task, revision, adaptation) in EARLIER.items():
        record = transfer_round.actor_harness(version)
        assert (record["new_task_text_sha256"], record["revision_text_sha256"], record.get("adaptation_text_sha256")) == (new_task, revision, adaptation)


def test_version_4_heads_what_is_given_with_the_users_sentence_on_the_catalog(tmp_path):
    told = prepared(tmp_path, "friday", friday=material(tmp_path), actor_harness=4)
    text = text_of(told)
    assert transfer_round.CATALOG_SENTENCE == CATALOG
    assert f"## What you are given\n\n{CATALOG}\n\n- `api.md`" in text and text.count(CATALOG) == 1
    assert transfer_round.LIBRARY_SENTENCE not in text
    assert "`package/skill_model.json` is its **skill\n    catalog**" in text
    assert told["actor_harness_version"] == 4


def test_version_4_gives_the_neutral_examples_and_withholds_the_earlier_tasks_and_their_notes(tmp_path):
    told = prepared(tmp_path, "friday", friday=material(tmp_path), actor_harness=4)
    workspace = Path(told["workspace"])
    listed = sorted(str(path.relative_to(workspace / "examples")) for path in (workspace / "examples").rglob("*") if path.is_file())
    assert listed == sorted(neutral_materials.FILES)
    assert (workspace / "examples" / "tools.py").read_text() == neutral_materials.files()["tools.py"]
    text = text_of(told)
    for gone in ("two other tasks", "Open the middle layer of the drawer", "Put the wine bottle", "notes of the session", "lessons.md", "run many times"):
        assert gone not in text, gone
    assert "`examples/`: `tools.py`, one example for each family of public tools, and `skeleton/`" in text
    assert told["neutral_materials"] == neutral_materials.record()
    assert "examples" not in told or told.get("examples") is None


def test_version_4_says_what_the_package_holds_in_the_same_words_whatever_the_library(tmp_path):
    with_library = text_of(prepared(tmp_path / "a", "friday", friday=material(tmp_path / "a"), actor_harness=4))
    without = text_of(prepared(tmp_path / "b", "friday", friday=material(tmp_path / "b", files=("common.py", "state.py")), actor_harness=4))
    differing = [(one, other) for one, other in zip(with_library.splitlines(), without.splitlines(), strict=True) if one != other]
    assert len(differing) == 1 and "`package/library.py`" in differing[0][0] and "`package/state.py`" in differing[0][1]
    assert "`package/common.py`: helper functions over the public tools, the same file in every preparation" in without


def test_the_requirements_are_the_quality_principles_and_the_tasks_preference_follows_them(tmp_path):
    """The user (PROJECT.md D77): "A new task supplies its goal and inherits these principles automatically. Add a short
    preference only when it affects acceptance and the goal and common principles leave it open."

    The requirements of a text of version 4 are those principles, and what the task adds follows them.
    """
    plain = prepared(tmp_path / "a", "friday", friday=material(tmp_path / "a"), actor_harness=4)
    told = prepared(tmp_path / "b", "friday", friday=material(tmp_path / "b"), actor_harness=4, preferences=(PREFERENCE,))
    head = "Besides its instruction, every episode has to meet these requirements, given by the user:\n\n"
    assert head + quality_principles.block() + "\n\nThey hold for every thing in the scene" in text_of(plain)
    assert PREFERENCE not in text_of(plain) and quality_principles.OF_THE_TASK not in text_of(plain)
    assert head + quality_principles.block((PREFERENCE,)) + "\n\nThey hold for every thing in the scene" in text_of(told)
    assert [entry["text"] for entry in plain["requirements"]] == list(quality_principles.PRINCIPLES)
    assert [entry["text"] for entry in told["requirements"]] == [*quality_principles.PRINCIPLES, PREFERENCE]
    frozen = quality_principles.record()
    for record, preferences in ((plain, []), (told, [PREFERENCE])):
        assert record["quality_principles"] == {"version": frozen["version"], "sha256": frozen["sha256"]} and record["preferences"] == preferences
    for text in (text_of(plain), text_of(told)):
        assert "in the user's words" not in text and text.count(BY_PHASE) == 1


def test_version_4_is_given_no_requirement_line_of_a_tasks_own_and_an_earlier_version_no_preference(tmp_path):
    with pytest.raises(ValueError, match="no requirement line of a task's own"):
        prepared(tmp_path / "a", "friday", friday=material(tmp_path / "a"), actor_harness=4, task_requirements=(REQUIREMENT,))
    with pytest.raises(ValueError, match="version 4"):
        prepared(tmp_path / "b", "friday", friday=friday_material(tmp_path / "b"), actor_harness=3, preferences=(PREFERENCE,))
    with pytest.raises(ValueError, match="one sentence"):
        prepared(tmp_path / "c", "friday", friday=material(tmp_path / "c"), actor_harness=4, preferences=(PREFERENCE + " Lower it slowly.",))


def test_a_revision_of_any_task_is_told_the_principles_and_no_sentence_of_the_first_tasks_own(tmp_path):
    record = public_record(tmp_path / "public" / "run")
    previous = tmp_path / "previous"
    previous.mkdir()
    (previous / "program.py").write_text("# earlier\n")
    second = {"looks": {"a": record}, "previous": previous, "evidence": {"r1": record}, "feedback": {"r1": True}, "development": True}
    first = text_of(prepared(tmp_path / "a", "friday", friday=material(tmp_path / "a"), second=dict(second), actor_harness=4))
    other = text_of(prepared(tmp_path / "b", "friday", friday=material(tmp_path / "b"), second=dict(second), actor_harness=4, preferences=(PREFERENCE,)))
    head = "Besides its instruction, every episode has to meet these requirements, given by the user:\n\n"
    assert head + quality_principles.block() + "\n\nThey hold for every thing in the scene and over the whole episode." in first
    assert head + quality_principles.block((PREFERENCE,)) + "\n\nThey hold for every thing in the scene and over the whole episode." in other
    for text in (first, other):
        for gone in ("The primary outcome requires the bowl", "empty bowl or bottle", "relocated bottle", "in the user's words"):
            assert gone not in text, gone
        assert CATALOG not in text            # the sentence belongs to the preparation of a new task


def test_the_record_of_version_4_names_the_sentence_and_the_neutral_materials():
    four, three = transfer_round.actor_harness(4), transfer_round.actor_harness(3)
    assert four["catalog_sentence"] == CATALOG and four["library_sentence"] is None
    assert four["neutral_materials"] == neutral_materials.record()
    assert four["new_task_text_sha256"] != three["new_task_text_sha256"] and four["revision_text_sha256"] != three["revision_text_sha256"]
    assert four["prompt"] == three["prompt"] and four["hands_over"] == three["hands_over"]
    with pytest.raises(ValueError, match="versions"):
        transfer_round.actor_harness(11)      # framework 0.47.0 added version 10 (test_named_starts.py); framework 0.43.0 added version 9 (test_cycle_five.py); framework 0.33.0 added version 5 (test_cycle_harness_2.py), 0.37.0 version 6 (test_cycle_harness_3.py), 0.40.0 version 7 (test_consolidation.py), 0.41.0 version 8 (test_cycle_four.py)


def test_the_neutral_examples_are_refused_under_an_earlier_version_and_asked_for_under_version_4(tmp_path):
    with pytest.raises(ValueError, match="version 4"):
        prepared(tmp_path / "a", "friday", friday=material(tmp_path / "a"), actor_harness=3)
    given = material(tmp_path / "b")
    given.pop("neutral")
    with pytest.raises(ValueError, match="neutral"):
        prepared(tmp_path / "b", "friday", friday=given, actor_harness=4)
    assert json.loads((tmp_path / "a" / "registered" / "skill_model.json").read_text()) == {}


# ------------------------------------------------- the user's revisions of 2026-11-27 13:28 (PROJECT.md D76)
GUARANTEE = "You receive no target-task execution feedback during preparation. Your submission will be frozen before its first scored run."
BY_PHASE = (
    "Tilt alone during a controlled carry is recorded. Drops, loss of control, disturbance to other objects, and the "
    "required release and final placement still count."
)


def revision(tmp_path, name, **more):
    record = public_record(tmp_path / name / "public" / "run")
    previous = tmp_path / name / "previous"
    previous.mkdir()
    (previous / "program.py").write_text("# earlier\n")
    second = {"looks": {"a": record}, "previous": previous, "evidence": {"r1": record}, "feedback": {"r1": True}, "development": True}
    return prepared(tmp_path / name, "friday", friday=material(tmp_path / name), second=second, actor_harness=4, **more)


def test_an_independent_preparation_is_told_the_guarantee_that_is_kept_and_nowhere_that_the_task_has_not_been_run(tmp_path):
    told = prepared(tmp_path, "friday", friday=material(tmp_path), actor_harness=4, preferences=(PREFERENCE,))
    text = text_of(told)
    assert transfer_round.GUARANTEE == GUARANTEE
    assert f"\n\n{GUARANTEE}\n\n## Requirements given by the user" in text and text.count(GUARANTEE) == 1
    assert text.startswith("# Preparation of a task\n")
    for gone in ("has not been run", "has not run", "not been run by anyone", "there is no record of an episode", "before any episode"):
        assert gone not in text, gone
        assert gone not in told["session_prompts"]["system"], gone
    assert told["session_prompts"]["system"] == transfer_round.SYSTEM_4_NEW_TASK
    assert told["scope"] == "independent_preparation_without_target_task_feedback"


def test_the_earlier_versions_keep_their_sentence_on_a_task_that_has_not_been_run(tmp_path):
    given = friday_material(tmp_path)
    told = prepared(tmp_path, "friday", friday=given, actor_harness=3)
    assert "This task has not been run by anyone" in text_of(told) and GUARANTEE not in text_of(told)
    assert told["session_prompts"]["system"] == transfer_round.SYSTEM["friday"]
    assert told["scope"] == "preparation_of_a_task_that_has_not_run"


def test_the_principles_and_the_preference_are_the_same_in_a_preparation_and_in_a_revision(tmp_path):
    assert transfer_round.QUALITY_BY_PHASE == (BY_PHASE,) and BY_PHASE in quality_principles.PRINCIPLES
    new = prepared(tmp_path / "new", "friday", friday=material(tmp_path / "new"), actor_harness=4, preferences=(PREFERENCE,))
    again = revision(tmp_path, "again", preferences=(PREFERENCE,))
    block = quality_principles.block((PREFERENCE,))
    assert block in text_of(new) and block in text_of(again)
    for told in (new, again):
        assert [entry["text"] for entry in told["requirements"]] == [*quality_principles.PRINCIPLES, PREFERENCE]


def test_a_revision_of_the_first_task_is_told_the_principles_like_every_task_and_is_given_the_neutral_examples(tmp_path):
    told = revision(tmp_path, "first")
    text = text_of(told)
    assert quality_principles.block() in text and "During a controlled carry of the empty bowl or bottle" not in text
    workspace = Path(told["workspace"])
    listed = sorted(str(path.relative_to(workspace / "examples")) for path in (workspace / "examples").rglob("*") if path.is_file())
    assert listed == sorted(neutral_materials.FILES) and told["neutral_materials"] == neutral_materials.record()
    assert text.startswith("# A second preparation of a task\n") and "has not been run" not in text
    assert told["preferences"] == []


def test_the_api_guide_says_which_tools_this_host_cannot_answer(tmp_path):
    why = "the grasp-proposal service is unavailable on this host"
    api = "# The Python a program may use\n\ntext\n\n# Public tools of a program\n\n## generate_grasps(a)\n\n## select_grasp(b)\n\n## get_observation()\n"
    told = transfer_round.with_availability(api, {why: ("generate_grasps", "select_grasp")}, tool_names=("generate_grasps", "select_grasp", "get_observation"))
    head, tail = told.split("# Public tools of a program\n", 1)
    assert head == "# The Python a program may use\n\ntext\n\n"
    assert tail.startswith(
        "\nEvery tool listed below can be called on this host, except these, which answer nothing here:\n\n"
        f"- `generate_grasps`, `select_grasp`: {why}.\n\n## generate_grasps(a)"
    )
    assert transfer_round.with_availability(api, {}, tool_names=("get_observation",)) == api
    with pytest.raises(ValueError, match="no_such_tool"):
        transfer_round.with_availability(api, {why: ("no_such_tool",)}, tool_names=("get_observation",))
    with pytest.raises(ValueError, match="Public tools"):
        transfer_round.with_availability("no heading\n", {why: ("get_observation",)}, tool_names=("get_observation",))


def test_a_preparation_writes_the_guide_with_what_the_host_cannot_answer_and_records_it(tmp_path):
    why = "the grasp-proposal service is unavailable on this host"
    told = prepared(tmp_path, "friday", friday=material(tmp_path), actor_harness=4, unavailable_tools={why: ("get_observation",)})
    api = (Path(told["workspace"]) / "api.md").read_text()
    assert f"- `get_observation`: {why}.\n" in api
    assert told["tools_unavailable_on_this_host"] == {why: ["get_observation"]}
    plain = prepared(tmp_path / "plain", "friday", friday=material(tmp_path / "plain"), actor_harness=4)
    assert "can be called on this host" not in (Path(plain["workspace"]) / "api.md").read_text() and plain["tools_unavailable_on_this_host"] == {}


def test_the_record_of_version_4_names_the_guarantee_the_principles_and_its_own_system_text():
    four, three = transfer_round.actor_harness(4), transfer_round.actor_harness(3)
    assert four["guarantee"] == GUARANTEE and four["quality_principles"] == quality_principles.record()
    assert four["system"] == {"new_task": transfer_round.SYSTEM_4_NEW_TASK, "revision": three["system"]["revision"]}
    assert "guarantee" not in three and "quality_principles" not in three and "quality_by_phase" not in four
