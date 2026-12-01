"""The public quality principles the three roles are given alike (:mod:`friday_agent.quality_principles`).

The user's decision of 2026-11-27 16:00 (PROJECT.md D77): "Give the Proposer, Actor and Curator the same public quality
principles. Freeze one version before learning and use it across all tasks and comparison arms. A new task supplies its
goal and inherits these principles automatically. Add a short preference only when it affects acceptance and the goal
and common principles leave it open. For T1.5, the goal is 'Put the cream cheese box on the plate.' The additional
preference is 'The box should end lying flat.' Controlled placement, stable support after release and protection of
objects throughout the episode carry over." And: "Keep host scoring details, operator diagnoses, suggested remedies and
sealed outcomes out of their materials."

The tasks, the runs and the instructions of these tests are made up.
"""

from __future__ import annotations

import hashlib
import json
import re

import pytest

from friday_agent import learning_cycle, quality_principles, transfer_round
from friday_agent.learning_cycle import Operations

FLAT = "The box should end lying flat."
LIMITS = {"step_budget": 0, "settle_steps": 0, "wall_clock_s": 0.0}
VALUES = {"language": "<instruction>", "limits": LIMITS, "runs": 0, "allowance_tokens": 0, "repair_sessions": 0}
OPERATIONS = Operations(starts=("<start>",), movable=("<thing>",), references=("<reference>",))


# ----------------------------------------------------------------------------- the one frozen version
def test_the_principles_are_one_numbered_version_with_a_digest_of_their_lines():
    record = quality_principles.record()
    assert record["version"] == quality_principles.VERSION == 1
    assert record["lines"] == list(quality_principles.PRINCIPLES)
    assert record["sha256"] == hashlib.sha256(json.dumps(list(quality_principles.PRINCIPLES), ensure_ascii=False).encode("utf-8")).hexdigest()


def test_version_1_is_what_was_frozen():
    """A changed word is a changed version: the digest of version 1 is written here."""
    assert quality_principles.record()["sha256"] == "9a83783d9b18c0fc541822cc1d3edfd6c3ad8d99fcab13d55ac8f01481f08fef"


def test_the_principles_carry_what_the_user_said_carries_over():
    text = " ".join(quality_principles.PRINCIPLES)
    # "Controlled placement, stable support after release and protection of objects throughout the episode carry over."
    assert "placed under control" in text and "stably supported after release" in text and "Protect objects throughout the episode." in text
    # "All three roles may know that an uncontrolled tip counts against quality even when the final pose is acceptable."
    assert "An uncontrolled tip counts against quality even when the final pose is acceptable." in text
    # the user's sentences of earlier decisions, word for word
    assert transfer_round.REQUIREMENTS[0] in quality_principles.PRINCIPLES and transfer_round.REQUIREMENTS[1] in quality_principles.PRINCIPLES
    assert transfer_round.QUALITY_BY_PHASE[0] in quality_principles.PRINCIPLES


def test_the_principles_name_no_thing_of_a_task_and_no_number_of_the_hosts_scoring():
    text = " ".join(quality_principles.PRINCIPLES).lower()
    for word in ("box", "bowl", "plate", "drawer", "bottle", "cheese", "cabinet", "degree", "second", "angle"):
        assert word not in text, word
    assert not re.search(r"\d", text)


# ----------------------------------------------------------------------------- how a role is told
def test_a_task_without_a_preference_is_told_the_principles_alone():
    block = quality_principles.block()
    assert block == "\n".join(f"> {line}" for line in quality_principles.PRINCIPLES)
    assert "for this task" not in block


def test_a_preference_follows_the_principles_as_the_tasks_own():
    block = quality_principles.block((FLAT,))
    assert block == quality_principles.block() + "\n\nand, for this task:\n\n> " + FLAT


@pytest.mark.parametrize(
    "wrong, words",
    [
        (("The box should end lying flat on the plate with its label up and its long side along the edge of the table.",), "short"),
        (("The box should end lying flat. Lower it slowly.",), "one sentence"),
        ((quality_principles.PRINCIPLES[2],), "says already"),
        ((FLAT, FLAT), "twice"),
        ((7,), "a sentence"),
        (("",), "a sentence"),
    ],
)
def test_what_is_not_a_preference(wrong, words):
    assert any(words in line for line in quality_principles.preference_refusals(wrong))
    with pytest.raises(ValueError, match=words):
        quality_principles.block(wrong)


def test_the_users_preference_of_the_box_is_one():
    assert quality_principles.preference_refusals((FLAT,)) == [] and quality_principles.preference_refusals(()) == []


# ----------------------------------------------------------------------------- the three roles are told alike
def actor_new_task(preferences=()) -> str:
    return transfer_round.common_text(observation=("<file>",), guarantee=True, principles=True, preferences=preferences, **VALUES)


def actor_revision(preferences=()) -> str:
    return transfer_round.second_text(looks={"<look>": ("<file>",)}, earlier_runs=("<run>",), development=True, expectations=True, pairs=True, principles=True, preferences=preferences, **VALUES)


def proposer(preferences=()) -> str:
    return learning_cycle.proposer_text(
        language="<instruction>", requirements=(), operations=OPERATIONS, records=("<run>",), covered={"<run>": "<scene>"}, trigger="no_experience", trials_left=0,
        allowance_tokens=0, quality=quality_principles.block(preferences),
    )


def curator(preferences=()) -> str:
    tasks = {
        "<task>": {"language": "<instruction>", "records": ["<run>"], "earlier": [], "preferences": list(preferences)},
        "<other>": {"language": "<another instruction>", "records": [], "earlier": [], "preferences": []},
    }
    return learning_cycle.curator_text(
        version="<version>", package_files=("README.md",), tasks=tasks, trigger="local_revision_may_transfer", history=(), allowance_tokens=0, quality=quality_principles.block(),
    )


@pytest.mark.parametrize("text_of", [actor_new_task, actor_revision, proposer])
def test_a_role_of_one_task_is_told_the_principles_and_the_tasks_preference_in_the_same_words(text_of):
    assert quality_principles.block() in text_of() and quality_principles.OF_THE_TASK not in text_of()
    assert quality_principles.block((FLAT,)) in text_of((FLAT,))


def test_the_curator_is_told_the_principles_once_and_each_tasks_preference_with_the_task():
    text = curator((FLAT,))
    assert text.count(quality_principles.block()) == 1
    told = next(line for line in text.splitlines() if line.startswith("- `tasks/<task>/`"))
    other = next(line for line in text.splitlines() if line.startswith("- `tasks/<other>/`"))
    assert f'For this task the user adds: "{FLAT}"' in told and "the user adds" not in other


def test_the_texts_of_a_role_say_nothing_of_the_tasks_own_requirement_lines_of_earlier_versions():
    """With the principles a text holds no sentence of the first learning task's own and no line "in the user's words"."""
    for text in (actor_new_task((FLAT,)), actor_revision((FLAT,)), proposer((FLAT,)), curator((FLAT,))):
        assert "in the user's words" not in text
        for line in transfer_round.REQUIREMENTS_SECOND:
            assert line not in text


def test_the_host_scoring_stays_out_of_every_text():
    """No angle, no window, no file of the evaluation: "Keep host scoring details ... out of their materials"."""
    for text in (actor_new_task((FLAT,)), actor_revision((FLAT,)), proposer((FLAT,)), curator((FLAT,))):
        for word in ("tilt_disturbed", "settling window", "handling.v", "tipped_after_release", "evaluation version"):
            assert word not in text, word


def test_without_the_principles_every_text_is_what_it_was():
    plain = learning_cycle.proposer_text(
        language="<instruction>", requirements=("<requirement>",), operations=OPERATIONS, records=("<run>",), covered={"<run>": "<scene>"}, trigger="no_experience",
        trials_left=0, allowance_tokens=0,
    )
    assert "> <requirement>" in plain and quality_principles.PRINCIPLES[2] not in plain
    tasks = {"<task>": {"language": "<instruction>", "records": ["<run>"], "earlier": []}}
    kept = learning_cycle.curator_text(version="<version>", package_files=("README.md",), tasks=tasks, trigger="local_revision_may_transfer", history=(), allowance_tokens=0)
    assert "Requirements given by the user" not in kept
    assert transfer_round.actor_harness(3)["new_task_text_sha256"] == transfer_round.actor_harness(2)["new_task_text_sha256"]


def test_a_text_is_given_requirement_lines_or_the_principles_and_not_both():
    with pytest.raises(ValueError, match="not both"):
        learning_cycle.proposer_text(
            language="<instruction>", requirements=("<requirement>",), operations=OPERATIONS, records=("<run>",), covered={"<run>": "<scene>"}, trigger="no_experience",
            trials_left=0, allowance_tokens=0, quality=quality_principles.block(),
        )
    with pytest.raises(ValueError, match="not both"):
        transfer_round.common_text(observation=("<file>",), guarantee=True, principles=True, task_requirements=("<requirement>",), **VALUES)


# ----------------------------------------------------------------------------- what is frozen
def test_the_actors_harness_of_version_4_is_frozen_with_the_principles():
    record = transfer_round.actor_harness(4)
    assert record["quality_principles"] == quality_principles.record()
    assert "quality_by_phase" not in record


def test_the_frozen_harness_of_a_cycle_names_the_principles_and_the_texts_that_carry_them():
    campaign = {"experiment": {"model": "<model>", "effort": "<effort>"}}
    arguments = {"campaign": campaign, "actor": transfer_round.actor_harness(4), "operations": OPERATIONS, "limits": {}, "criteria": {}}
    plain, frozen = learning_cycle.harness_record(**arguments), learning_cycle.harness_record(**arguments, quality=True, scope=True)
    assert "quality_principles" not in plain
    assert frozen["quality_principles"] == quality_principles.record()
    for role in ("proposer", "curator"):
        assert frozen["roles"][role]["task_text_sha256"] != plain["roles"][role]["task_text_sha256"]
    assert frozen["sha256"] != plain["sha256"]
