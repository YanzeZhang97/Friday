"""A sequence of learning tasks on one library (framework 0.41.0 on): the pool, the draw, the choice, the uptake."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from friday_agent import cycle_four, sequence
from friday_agent.libero_episode import POOLS, pool_plan_name, pool_seeds

NAMES = [
    "KITCHEN_SCENE1_open_the_drawer", "KITCHEN_SCENE1_put_the_thing_on_the_shelf", "KITCHEN_SCENE1_put_the_other_thing_on_the_shelf",
    "KITCHEN_SCENE2_close_the_door", "KITCHEN_SCENE2_open_the_door",
    "LIVING_ROOM_SCENE1_take_the_first", "LIVING_ROOM_SCENE1_take_the_second", "LIVING_ROOM_SCENE1_take_the_third", "LIVING_ROOM_SCENE1_take_the_fourth",
]


def _pool(tmp_path: Path, same: tuple[str, ...] = ()) -> list[dict]:
    for name in NAMES:
        words = "take the first" if name in same else " ".join(name.split("_")[3:] if name.startswith("LIVING") else name.split("_")[2:])
        (tmp_path / f"{name}.bddl").write_text(f"(define (problem x)\n  (:domain robosuite)\n  (:language {words})\n  (:goal (And (Open a_1)))\n)\n", encoding="utf-8")
    return sequence.pool("libero_90", tasks=list(enumerate(sorted(NAMES))), definitions=tmp_path)


def test_the_pool_of_the_benchmark_has_the_releases_own_seed_split():
    assert POOLS["libero_90"]["init_mode"] == "seeded"
    assert pool_seeds("libero_90") == tuple(range(51, 66)) and pool_seeds("libero_90", "unseen_check_seeds") == tuple(range(66, 81))
    assert POOLS["libero_90"]["held_out_seeds"] == (1, 50) and not set(range(1, 51)) & {*pool_seeds("libero_90"), *pool_seeds("libero_90", "unseen_check_seeds")}
    assert pool_plan_name("libero_90", 7) == "l90-07"


def test_a_task_of_the_pool_is_told_by_its_scene_and_its_instruction(tmp_path):
    tasks = _pool(tmp_path)
    assert len(tasks) == len(NAMES)
    first = tasks[0]
    assert first["scene"] == "KITCHEN_SCENE1" and first["language"] == "open the drawer" and first["plan"] == "l90-00" and len(first["definition_sha256"]) == 64
    assert sequence.scene_of("STUDY_SCENE3_pick_up_the_book") == "STUDY_SCENE3"
    with pytest.raises(ValueError):
        sequence.scene_of("no scene in this name")


def test_a_family_is_a_scene_and_is_eligible_with_three_tasks_whose_instructions_differ(tmp_path):
    tasks = _pool(tmp_path)
    found = sequence.families(tasks, "scene")
    assert {name: len(ids) for name, ids in found.items()} == {"KITCHEN_SCENE1": 3, "KITCHEN_SCENE2": 2, "LIVING_ROOM_SCENE1": 4}
    assert sorted(sequence.eligible(found, tasks)) == ["KITCHEN_SCENE1", "LIVING_ROOM_SCENE1"]
    with pytest.raises(ValueError):
        sequence.families(tasks, "by what the researcher thinks alike")
    # Two tasks of a scene with the same instruction are one distinct task.
    alike = _pool(tmp_path, same=("LIVING_ROOM_SCENE1_take_the_second", "LIVING_ROOM_SCENE1_take_the_third", "LIVING_ROOM_SCENE1_take_the_fourth"))
    assert sorted(sequence.eligible(sequence.families(alike, "scene"), alike)) == ["KITCHEN_SCENE1"]


def test_the_draw_is_the_same_for_the_same_seed_whatever_the_order_and_a_seed_is_a_digest():
    assert sequence.draw([4, 2, 9, 7], 17) == sequence.draw([9, 7, 4, 2, 2], 17)
    assert len({sequence.draw(range(86), seed) for seed in range(200)}) > 60
    assert sequence.draw_seed(b"a text fixed before the draw") == sequence.draw_seed(b"a text fixed before the draw") != sequence.draw_seed(b"another")
    with pytest.raises(ValueError):
        sequence.draw([], 1)


def test_the_first_task_is_drawn_from_the_distinct_instructions_and_its_scene_apart(tmp_path):
    same = ("LIVING_ROOM_SCENE1_take_the_second", "LIVING_ROOM_SCENE1_take_the_third")
    tasks = _pool(tmp_path, same=same)
    listed = sequence.distinct_instructions(tasks)
    assert list(listed) == sorted(listed) and len(listed) == len(NAMES) - 2 and len(listed["take the first"]) == 3
    drawn = sequence.first_task(tasks, seed=11, instance_seed=12)
    assert drawn == sequence.first_task(list(reversed(tasks)), seed=11, instance_seed=12) and drawn["instructions"] == len(listed)
    assert drawn["task_id"] in listed[drawn["instruction"]] and drawn["instance_drawn"] == (len(listed[drawn["instruction"]]) > 1)
    # Every distinct instruction can be drawn, and an instruction that several tasks share counts once.
    seen = {sequence.first_task(tasks, seed=seed, instance_seed=1)["instruction"] for seed in range(300)}
    assert seen == set(listed)
    seed = next(seed for seed in range(300) if sequence.first_task(tasks, seed=seed, instance_seed=1)["instruction"] == "take the first")
    assert {sequence.first_task(tasks, seed=seed, instance_seed=other)["task_id"] for other in range(60)} == set(listed["take the first"])


def test_the_task_that_stands_for_an_instruction_is_the_only_one_or_the_one_the_registered_seed_draws():
    assert sequence.instance_of([7], 123) == 7
    assert sequence.instance_of([9, 4, 6], 5) == sequence.instance_of([4, 6, 9, 9], 5) == sequence.draw([4, 6, 9], 5)
    assert {sequence.instance_of([4, 6, 9], seed) for seed in range(60)} == {4, 6, 9}
    # The first task's scene and the scene of a later instruction are settled by the same rule.
    tasks = [{"id": 1, "language": "a"}, {"id": 2, "language": "b"}, {"id": 3, "language": "b"}]
    assert all(sequence.first_task(tasks, seed=seed, instance_seed=8)["task_id"] in (1, sequence.instance_of([2, 3], 8)) for seed in range(20))


def test_the_dimensions_of_a_comparison_are_the_users_and_the_choice_is_told_them():
    assert sequence.DIMENSIONS == ("the requested goal relation or final state", "the object being manipulated", "the functional role of the target or fixture", "any additional outcome explicitly required", "the scene")
    text = sequence.choice_text(version="L1", allowance_tokens=400_000)
    assert all(line in text for line in sequence.DIMENSIONS) and sequence.PREFERENCE in text and "`L1`" in text and "nothing of your comparison or your reasons" in text and "400,000" in text
    assert "family" not in text and "the scene is not yours to choose" in text


def test_a_choice_names_a_task_that_is_left_what_it_preserves_and_changes_and_the_alternatives_it_weighed():
    handed = {"task": "t07", "preserves": "the thing that is handled and how it is taken, which the work so far has done twice from two starts.", "changes": "where it is set down.",
              "reason": "It keeps the taking and changes the destination, so that what the library holds of the taking is put to a use it was not written for.",
              "alternatives": [{"task": "t06", "preserves": "the scene", "changes": "everything the robot does", "why_not": "nothing of the work so far would be asked of it"}]}
    assert sequence.choice_refusals(handed, left=["t06", "t07"]) == []
    assert sequence.choice_refusals({**handed, "task": "t01"}, left=["t06", "t07"])
    assert sequence.choice_refusals({**handed, "changes": " "}, left=["t06", "t07"])
    assert sequence.choice_refusals({**handed, "alternatives": []}, left=["t06", "t07"])
    assert sequence.choice_refusals({**handed, "alternatives": [{**handed["alternatives"][0], "task": "t07"}]}, left=["t06", "t07"])
    assert sequence.choice_refusals({**handed, "limitation": ""}, left=["t06", "t07"]) and sequence.choice_refusals({**handed, "limitation": "the tasks that are left are distant"}, left=["t06", "t07"]) == []
    assert sequence.choice_refusals("t07", left=["t07"])
    words = sequence.reason_words(handed)
    assert len(words) == 2 and all(len(word) >= sequence.REASON_SENTENCE_LENGTH for word in words)
    listed = sequence.tasks_text([{"id": 7, "language": "put it there", "scene": "KITCHEN_SCENE1"}, {"id": 6, "language": "open it", "scene": "KITCHEN_SCENE1"}, {"id": 9, "language": "open it", "scene": "KITCHEN_SCENE2"}],
                                 [{"id": 1, "language": "close it", "scene": "KITCHEN_SCENE1"}])
    assert '- `t01`: "close it" (scene `KITCHEN_SCENE1`)' in listed and '- "open it": `t06` (scene `KITCHEN_SCENE1`), `t09` (scene `KITCHEN_SCENE2`)' in listed


def test_what_a_program_takes_from_its_library_is_read_from_its_source(tmp_path):
    package = tmp_path / "package"
    package.mkdir()
    (package / "common.py").write_text("def note(text):\n    return text\n", encoding="utf-8")
    (package / "steady.py").write_text("def hold(steps):\n    return note(steps)\n\n\ndef spare():\n    return 0\n", encoding="utf-8")
    (package / "skill_model.json").write_text(json.dumps({"schema": 1, "skills": []}), encoding="utf-8")
    (package / "README.md").write_text("# A library\n", encoding="utf-8")
    (package / "package.json").write_text(json.dumps({"schema": 1, "name": "a", "files": ["common.py", "steady.py"]}), encoding="utf-8")
    program = "def place_execute(binding):\n    note('x')\n    return hold(5)\n\n\ndef unused():\n    return spare()\n"
    declaration = {"skills": [{"name": "place", "execute": "place_execute"}]}
    told = cycle_four.uptake_of(program, declaration, package, apart=("common.py",))
    assert told["library_holds"] == {"shared_skills": [], "functions": ["hold", "spare"]}
    assert told["functions_called"]["hold"]["called_by"] == ["place_execute"] and told["functions_called"]["hold"]["reached_from_the_declaration"] is True
    assert told["functions_called"]["spare"]["reached_from_the_declaration"] is False
    assert told["incorporated"] == ["hold"] and told["registered_from_the_catalog"] == []
    # A program that defines the name itself does not take the library's function.
    own = cycle_four.uptake_of("def hold(steps):\n    return 1\n\n\ndef place_execute(binding):\n    return hold(5)\n", declaration, package, apart=("common.py",))
    assert own["functions_called"] == {} and own["incorporated"] == []


def test_the_choice_of_a_task_is_told_that_its_frontier_holds_the_candidates_with_code_where_ideas_are_kept_out():
    plain = sequence.choice_text(version="L1", allowance_tokens=400_000)
    code_only = sequence.choice_text(version="L1", allowance_tokens=400_000, with_code_only=True)
    assert sequence.CHOICE_FRONTIER_OLD in plain and sequence.CHOICE_FRONTIER_NEW not in plain
    assert sequence.CHOICE_FRONTIER_NEW in code_only and code_only.replace(sequence.CHOICE_FRONTIER_NEW, sequence.CHOICE_FRONTIER_OLD) == plain
    assert sequence.SEQUENCE_ADDENDUM_TERMS == ("identity_rule", "late_ideas", "library_compatibility")      # framework 0.46.0 adds the third
