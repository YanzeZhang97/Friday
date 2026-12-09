"""The fifth version of the cycle's harness (framework 0.43.0, amended by 0.43.1, 0.43.2 and 0.43.3): its texts, its static checks and its fixed rules."""
from __future__ import annotations

import hashlib
import json

import pytest

from friday_agent import cycle_five, cycle_four, cycle_three, history, learning_cycle, quality_feedback, quality_principles
from friday_agent.transfer_round import ACTOR_HARNESS_VERSIONS, EVIDENCE_DIR, NEUTRAL_OF_HARNESS, PREVIOUS_DIR, PRINCIPLES_OF_HARNESS, actor_harness

OPERATIONS = learning_cycle.Operations(starts=("d51", "d52", "d53"), movable=("a", "c"), references=("a", "b", "c"), max_offset_m=0.3, max_operations=2, max_trials_per_proposal=2)
NEAR = {"place": "a", "relation": "left_of", "of": "b", "distance": "near"}


def _proposer(**more) -> str:
    text = learning_cycle.proposer_text(language="<i>", requirements=(), operations=OPERATIONS, records=("r1",), covered={"r1": "s"}, trigger=more.pop("trigger", learning_cycle.REVIEW_TRIGGER), trials_left=4, allowance_tokens=1,
                                        quality=quality_principles.block((), 2), second=True, asking=quality_feedback.by_rule_text(), cases={"t": ["d51"]}, **more)
    return cycle_three.proposer_text(text)


def _curator(trigger: str = cycle_four.CURATOR_TRIGGER, **more) -> str:
    tasks = {"t12": {"language": "<i>", "earlier": {}, "records": {"r1": None}, "preferences": []}}
    limits = {"runs": 12, "proposer_requests": 1, "sessions_after_this": 2, "adaptations": 2}
    text = learning_cycle.curator_text(version="L0", package_files=("README.md",), tasks=tasks, history=(), allowance_tokens=1, quality=quality_principles.block((), 2), second=True,
                                       asking=quality_feedback.by_rule_text(), trigger=trigger, limits=limits, **more)
    return cycle_four.curator_text(cycle_three.curator_text(text, comparing=False), {"candidates": 3, "earlier": False, "second": None, "repair_left": True})


# ----------------------------------------------------------------------------------- the versions and the texts
def test_version_9_of_the_actors_harness_changes_no_text_of_version_8():
    assert ACTOR_HARNESS_VERSIONS[-2:] == (9, 10) and PRINCIPLES_OF_HARNESS[9] == PRINCIPLES_OF_HARNESS[8] and NEUTRAL_OF_HARNESS[9] == NEUTRAL_OF_HARNESS[8]      # framework 0.47.0 added version 10 (test_named_starts.py)
    eighth, ninth = actor_harness(8), actor_harness(9)
    for key in ("new_task_text_sha256", "revision_text_sha256", "adaptation_text_sha256", "challenge_revision_text_sha256"):
        assert eighth[key] == ninth[key]
    assert set(ninth) - set(eighth) == {"comparable", "shared_calls"} and ninth["comparable"]["file"] == cycle_five.COMPARABLE_FILE
    # Framework 0.45.0: a revision or an adaptation is handed the host's record of the calls of its runs into the library.
    assert ninth["shared_calls"] == {"file": cycle_five.CALLS_FILE, "bullet_sha256": hashlib.sha256(cycle_five.actor_calls(evidence=EVIDENCE_DIR).encode("utf-8")).hexdigest(), "given_to": ["a revision", "an adaptation"]}
    with pytest.raises(ValueError, match="versions"):
        actor_harness(11)


def test_the_proposer_is_given_no_table_of_offsets_and_asks_for_a_relation_without_coordinates():
    fourth = cycle_four.proposer_text(_proposer(bounds={"d51": {"b": [[-0.04, 0.17], [-0.23, 0.06]]}}), {"number": 1, "questions": 2, "open": []})
    assert "| start | offset from the centre of | dx from | dx to | dy from | dy to |" in fourth and '"offset_m": [dx, dy]' in fourth       # what a Proposer of the fourth version was told
    text = cycle_five.proposer_text(_proposer(), {"number": 1, "questions": 2, "open": [], "retries": 1}, operations=OPERATIONS)
    for gone in ("offset", "dx from", "dy to", "set_beside", "set_between", "aside_m", "the part of the table the task uses", "in the robot's frame", "`operations`"):
        assert gone not in text, gone
    assert "The host tells you no place, distance or bound of its own." in text and "without coordinates" in text and '"relation": "on"' in text
    assert "it says so, and says nothing\nelse" in text and "a look uses none of your trials and no placement" in text
    assert '`{"name": ..., "start": ..., "placements": [...], "kind": "case" or "control"}`' in text and "in place of a start and placements:" in text
    # The same three starts, things and references; no number of the host's ladder.
    assert "`d51`, `d52`, `d53`" in text and not any(f"{value:g}" in text.split("## The scenes you may ask for")[1].split("## ")[0] for value in (*cycle_five.NEAR_M, *cycle_five.APART_M))


def test_a_question_may_be_about_when_the_sequence_of_actions_should_change_and_how_to_answer_is_the_proposers():
    text = cycle_five.proposer_text(_proposer(), {"number": 2, "questions": 2, "open": [{"name": "q1", "question": "Q?", "run": "r1"}], "retries": 1}, operations=OPERATIONS)
    assert "A question may also be about when the sequence of actions should change." in text and "this is question 2" in text
    assert "a record you already have, what the evaluator\nanswered, one trial, a paired test (below), or stopping with reasons" in text
    assert f"`means`: one of {list(cycle_five.MEANS)}." in text and "`paired_test`: a case and its control as one\n  pair" in text
    assert "## A paired test" in text and "## Two runs from the same scene" in text and text.index("## A paired test") < text.index("## How your proposal is used")
    assert "may carry `comparison` when you stop with the means `existing_record`" in text
    assert "the goal of the task stays what it is" in text and '`"retests": its name`' in text
    assert "alone\nit does not show that an action could have been left out in either scene" in text and "Cost is set side by side\nonly between runs of equal quality." in text


def test_a_session_that_answers_a_request_is_told_that_how_to_answer_is_its_choice():
    request = {"id": "c", "skill": "s", "question": "q", "explanations": ["a", "b"], "prediction": "p", "would_change": "w"}
    text = cycle_five.request_text(_proposer(trigger="curator_request", request=request), operations=OPERATIONS)
    assert "## How you answer the request" in text and "one trial, a paired test, or stopping\nwith reasons" in text and "## A paired test" in text and "offset" not in text
    assert "## The questions of this task" not in text and "## Two runs from the same scene" not in text
    # One list of means, no file of requests, and what of its runs may reach the Actor.
    assert f"`means`: one of {list(cycle_five.MEANS)}." in text and text.count("'paired_test'") == 2 and "quality_requests.json" not in text
    assert cycle_five.REQUEST_ACTOR_OLD not in text and "goes to the Actor of the task under a name of the\nhost's" in text and "nothing of the Curator's request does" in text
    kept = cycle_five.request_text(_proposer(trigger="curator_request", request=request, retained=True), operations=OPERATIONS)
    assert cycle_five.REQUEST_ACTOR_NEW in kept


def test_the_curator_is_told_its_one_request_and_which_program_a_failure_belongs_to():
    text = cycle_five.curator_text(_curator(), {"request_left": True})
    assert "### One request to the Proposer" in text and cycle_five.CURATOR_REQUEST_LEFT in text
    assert '`"outcome": null`' in text and '`"uncertain"`' in text
    for word in cycle_five.ATTRIBUTIONS[:3]:
        assert f"- `{word}`:" in text
    assert text.index("### One request to the Proposer") < text.index("### When a run of your checks shows a failure") < text.index("### When the runs come back")
    assert cycle_five.CURATOR_REQUEST_USED in cycle_five.curator_text(_curator(), {"request_left": False})


def test_every_text_of_the_fifth_version_is_rendered_with_single_braces():
    proposer = cycle_five.proposer_text(_proposer(), {"number": 1, "questions": 2, "open": [], "retries": 1}, operations=OPERATIONS)
    request = cycle_five.request_text(_proposer(trigger="curator_request", request={"id": "c", "skill": "s", "question": "q", "explanations": ["a", "b"], "prediction": "p", "would_change": "w"}), operations=OPERATIONS)
    curator = cycle_five.curator_text(_curator(), {"request_left": True})
    pair = cycle_five.qualification_text(left=1, allowance_tokens=5, operations=OPERATIONS)
    bullet = cycle_five.actor_comparable(evidence=EVIDENCE_DIR, previous=PREVIOUS_DIR, trajectories="trajectories")
    again = cycle_five.reselection_text(allowance_tokens=5, operations=OPERATIONS)
    own = (cycle_five.scenes_text(OPERATIONS), cycle_five.PROPOSER_SECTION.format(questions=2, number=1, open=""), cycle_five.PAIR_SECTION.format(retries=1, reselections=1), cycle_five.COMPARISON_SECTION,
           cycle_five.REQUEST_ANSWER.format(means=list(cycle_five.MEANS)), pair, again, cycle_five.CURATOR_KINDS,
           cycle_five.CURATOR_REQUEST.format(left=cycle_five.CURATOR_REQUEST_LEFT, request=cycle_five.REQUEST_FILE, later=cycle_five.LATER_REVIEW),
           cycle_five.CURATOR_ATTRIBUTION.format(attribution=cycle_five.ATTRIBUTION_FILE, original=cycle_five.ORIGINAL_FILE), bullet)
    for text in own:
        assert "{{" not in text and "}}" not in text       # a text that is told as it is written holds no doubled brace
        assert text in proposer or text in request or text in curator or text is pair or text is bullet or text is again
    assert '`{"with": the run that took it, "without": the run that did not,' in proposer
    assert "evaluator answered.\nThe request of this task has not been made.\n" in curator
    for message in (cycle_five.STARTS_FLAG.format(check="c", task="t", start="s", missing="m"), cycle_five.REQUEST_SCOPE.format(check="c", item="i", entry="e", skill="s"), cycle_five.REQUEST_NO_ITEM.format(check="c"),
                    cycle_five.REPAIRS_REFUSAL.format(listed="x")):
        assert "{{" not in message and "}}" not in message


def test_no_text_of_the_fifth_version_names_a_task_a_thing_or_a_skill():
    words = ("bowl", "bottle", "drawer", "cabinet", "plate", "stove", "rim", "pinch", "grasp", "basket", "mug", "microwave", "caddy", "book")
    texts = " ".join([cycle_five.SCENES_SECTION, cycle_five.PROPOSER_SECTION, cycle_five.PAIR_SECTION, cycle_five.COMPARISON_SECTION, cycle_five.MEANS_NEW, cycle_five.REQUEST_ANSWER, cycle_five.QUALIFICATION_TEXT,
                      cycle_five.CURATOR_REQUEST, cycle_five.CURATOR_REQUEST_LEFT, cycle_five.CURATOR_REQUEST_USED, cycle_five.CURATOR_ATTRIBUTION, cycle_five.ACTOR_COMPARABLE, cycle_five.RETURN_NEW, cycle_five.REQUEST_ACTOR_NEW,
                      cycle_five.coarse_refusal("x"), cycle_five.original_text(()), cycle_five.attribution_text(()), cycle_five.comparable_text(()),
                      cycle_five.CURRENT_NEW, cycle_five.FEEDBACK_NEW, cycle_five.QUALITY_NEW, cycle_five.RANKED_NEW, cycle_five.CHECK_SKILL_NEW, cycle_five.CHECK_ITEM_NEW, cycle_five.REPAIRS_REFUSAL,
                      cycle_five.RESELECTION_TEXT, cycle_five.CURATOR_KINDS, cycle_five.STARTS_NEW, cycle_five.CASES_NEW, cycle_five.STARTS_FLAG, cycle_five.REQUEST_SCOPE, cycle_five.REQUEST_NO_ITEM, cycle_five.LOOK_FORM,
                      "\n".join(quality_feedback.BY_RULE_HEADING), history.KIND_WORDS["ordinary"],
                      cycle_five.request_trace_text({"check": "c", "about": "e", "question": "q", "would_change": "w"})]).lower()
    assert [word for word in words if word in texts] == []
    assert "d52" not in texts and "d01" not in texts and "d02" not in texts and "aspire" not in texts


def test_the_record_of_the_fifth_version_holds_its_limits_and_a_digest_of_every_text():
    record = cycle_five.record()
    assert record["version"] == 5 and record["limits"] == {"late_revisions": 1, "requests_of_the_curator_per_task": 1, "further_placement_attempts_of_a_pair": 1, "scenes_tried_for_one_request_at_most": 25,
                                                           "reselections_of_a_pair_of_two_development_starts": 1, "further_runs_from_the_ordinary_start_per_task": 2, "corrections_of_the_starts_of_a_hand_over": 1}
    assert record["activities"] == ["curator_replacement_check", "proposer_test", "host_independent_check"]
    assert set(record["texts_sha256"]) >= {"reselection", "curator_kinds", "curator_cases", "request_scope", "quality_file"}
    assert record["attributions"] == list(cycle_five.ATTRIBUTIONS) and set(record["texts_sha256"]) >= {"scenes_section", "pair_section", "curator_request", "qualification", "actor_comparable"}
    told = learning_cycle.harness_record  # the frozen record of a cycle names the version (checked through the driver in the host's acceptance)
    assert told is not None


# ----------------------------------------------------------------------------------- the ordinary start
def test_the_ordinary_start_is_drawn_from_the_other_registered_starts_by_the_seed_alone():
    starts = ["d51", "d52", "d53", "d54", "d55"]
    drawn = {cycle_five.draw_ordinary(starts, first="d51", seed=seed) for seed in range(60)}
    assert drawn == {"d52", "d53", "d54", "d55"}
    assert cycle_five.draw_ordinary(starts, first="d51", seed=7) == cycle_five.draw_ordinary(list(reversed(starts)), first="d51", seed=7)
    assert cycle_five.draw_ordinary(["d51"], first="d51", seed=7) is None


# ----------------------------------------------------------------------------------- a scene asked for by a relation
def test_a_placement_is_a_relation_in_words_and_gives_no_coordinate():
    assert cycle_five.placement_refusals(NEAR, OPERATIONS) == []
    assert cycle_five.placement_refusals({"place": "a", "relation": "on", "of": "b"}, OPERATIONS) == []
    assert cycle_five.placement_refusals({"place": "a", "relation": "between", "of": ["b", "c"]}, OPERATIONS) == []
    assert any("gives no coordinate" in text for text in cycle_five.placement_refusals({**NEAR, "offset_m": [0.1, 0.0]}, OPERATIONS))
    assert any("`distance`" in text for text in cycle_five.placement_refusals({**NEAR, "distance": 0.12}, OPERATIONS))
    assert any("`relation`" in text for text in cycle_five.placement_refusals({"op": "set_beside", "thing": "a", "of": "b", "offset_m": [0.1, 0]}, OPERATIONS))
    assert any("to another thing" in text for text in cycle_five.placement_refusals({**NEAR, "of": "a"}, OPERATIONS))
    assert any("`place`" in text for text in cycle_five.placement_refusals({**NEAR, "place": "b"}, OPERATIONS))
    assert any("neither the thing that is set" in text for text in cycle_five.placement_refusals({"place": "a", "relation": "between", "of": ["a", "b"]}, OPERATIONS))
    trial = {"name": "x", "start": "d51", "placements": [NEAR], "kind": "case"}
    assert cycle_five.trial_refusals(trial, OPERATIONS) == []
    assert any("`operations` is not a field" in text for text in cycle_five.trial_refusals({**trial, "operations": []}, OPERATIONS))
    assert any("at most 2" in text for text in cycle_five.trial_refusals({**trial, "placements": [NEAR, NEAR, NEAR]}, OPERATIONS))
    stripped = cycle_five.without_placements({"means": cycle_five.PAIRED, "trials": [trial]})
    assert stripped["means"] == "trial" and "placements" not in stripped["trials"][0]
    assert cycle_five.scene_words(trial).endswith(json.dumps([NEAR])) and "0." not in cycle_five.scene_words(trial)


class World:
    """A stand-in simulator: things at fixed places; a thing set nearer than ``touch`` to another does not stand."""

    def __init__(self, touch: float = 0.10, goal: bool = False) -> None:
        self.touch, self.goal, self.restored = touch, goal, 0

    def restore(self, start: str) -> None:
        self.restored += 1
        self.at = {"a": (0.50, 0.10), "b": (0.55, -0.10), "c": (0.60, 0.20)}
        self.set: list[str] = []

    def centre(self, thing: str) -> tuple[float, float]:
        return self.at[thing]

    def set_on(self, thing: str, support: str, xy: tuple[float, float]) -> None:
        self.at[thing] = xy
        self.set.append(thing)

    def set_on_table(self, thing: str, xy: tuple[float, float]) -> None:
        self.at[thing] = xy
        self.set.append(thing)

    def settle(self) -> None:
        pass

    def facts(self) -> dict:
        def clear(thing: str) -> bool:
            return all(((self.at[thing][0] - x) ** 2 + (self.at[thing][1] - y) ** 2) ** 0.5 >= self.touch for other, (x, y) in self.at.items() if other != thing)

        return {"things": {name: {"upright": True, "at_rest": True, "on_the_table_or_a_support": clear(name) if name in self.set else True, "within_reach": True, "moved_while_settling_m": 0.0, "upright_as_at_the_start": True}
                           for name in self.at}, "goal_holds": self.goal, "moved_limit_m": 0.005}


def test_the_host_settles_the_place_itself_and_tells_one_sentence_when_it_cannot():
    world = World(touch=0.10)
    told = cycle_five.realise_relational(world, {"name": "x", "start": "d51", "placements": [NEAR]})
    assert told["refusals"] == [] and len(told["tried"]) == 3       # 7 and 9 cm would touch; 11 cm stands
    assert told["operations"] == [{"op": "set_beside", "thing": "a", "of": "b", "offset_m": [0.0, 0.11]}] and told["placed"] == {"a": [0.55, 0.01]}
    apart = cycle_five.realise_relational(World(touch=0.10), {"name": "x", "start": "d51", "placements": [{**NEAR, "relation": "behind", "distance": "apart"}]})
    assert apart["operations"][0]["offset_m"] == [cycle_five.APART_M[0], 0.0] and len(apart["tried"]) == 1
    cannot = cycle_five.realise_relational(World(touch=0.50), {"name": "x", "start": "d51", "placements": [NEAR]})
    assert cannot["refusals"] == ["trial `x`: the host could not set this scene up as asked"] and len(cannot["tried"]) == len(cycle_five.NEAR_M)
    assert all(attempt["refusals"] for attempt in cannot["tried"])      # the reasons stay in the host's record
    assert "touch" not in cannot["refusals"][0] and "table" not in cannot["refusals"][0] and "0." not in cannot["refusals"][0]
    done = cycle_five.realise_relational(World(goal=True), {"name": "x", "start": "d51", "placements": [NEAR]})
    assert done["refusals"] == [cycle_five.coarse_refusal("x")]      # a scene in which the task is already complete is told the same way
    ladder = cycle_five.realise_relational(World(touch=0.10), {"name": "x", "start": "d51", "placements": [NEAR]}, ladder={"near_m": [0.2]})
    assert ladder["operations"][0]["offset_m"] == [0.0, 0.2]


# ----------------------------------------------------------------------------------- which program a failure belongs to
def test_a_failure_is_the_original_programs_the_candidates_alone_or_undetermined():
    sign, clean, invalid = {"valid": True, "signs": ["task_not_completed"]}, {"valid": True, "signs": []}, {"valid": False, "signs": []}
    assert cycle_five.attribution(sign, sign) == "original_program" and cycle_five.attribution(sign, clean) == "original_program" and cycle_five.attribution(sign, None) == "original_program"
    assert cycle_five.attribution(clean, sign) == "candidate_only"
    assert cycle_five.attribution(None, sign) == "undetermined" and cycle_five.attribution(invalid, sign) == "undetermined" and cycle_five.attribution(clean, invalid) == "undetermined"
    assert cycle_five.attribution(clean, clean) == "none" and cycle_five.attribution(clean, None) == "none"


def test_a_revision_is_run_from_the_failing_start_and_from_every_start_the_version_before_completed():
    runs = [{"run": "r1", "handed": "d51", "cases": "dev", "case": "d51", "signs": []}, {"run": "r2", "handed": "d01", "cases": "p1", "case": "d01", "signs": []},
            {"run": "r3", "handed": "d51", "cases": "dev", "case": "d51", "signs": []}, {"run": "r4", "handed": "d52", "cases": "dev", "case": "d52", "signs": ["a_principle_answered_violated"]}]
    told = cycle_five.retest_of(runs)
    assert [(item["handed"], item["failed"], item["before"]) for item in told] == [("d52", True, "r4"), ("d01", False, "r2"), ("d51", False, "r3")]


def test_both_versions_are_told_side_by_side_with_the_library_each_ran_with():
    side = lambda run, ok: {"run": run, "completed": ok, "quality": {"1": "met" if ok else "violated", "2": "met"}}  # noqa: E731
    found = [{"task": "t1", "start": "d52", "run": "check-p", "program": "0078", "library": "p-L0", "signs": ["a_principle_answered_violated"],
              "revision": {"session": "0107", "library": "p-L0", "kept": True, "why": "The revision shows no sign from any of these starts."},
              "sides": [{"start": "d52", "failed_before": True, "before": side("check-p", False), "after": side("t-d52-0107", True)}, {"start": "d51", "failed_before": False, "before": side("t-d51-0078", True), "after": side("t-d51-0107", True)}]},
             {"task": "t0", "start": "d51", "run": "other-p", "program": "0050x1", "library": "p-L1", "signs": ["task_not_completed"], "revision": None, "why": "No session of its Actor is opened in this cycle."}]
    text = cycle_five.original_text(found)
    assert "by the program of session 0078 with the library `p-L0`" in text and "session 0107, from the program of session 0078 with the library `p-L0`" in text and "The program that runs now: session 0107." in text
    assert "| `d52` (failing) | `check-p` | no | violated | met | `t-d52-0107` | yes | met | met |" in text and "| `d51` | `t-d51-0078` | yes | met | met | `t-d51-0107` | yes | met | met |" in text
    assert "No session of its Actor is opened in this cycle." in text and "Nothing here is a finding about your candidate." in text
    left = cycle_five.original_text([{**found[0], "revision": {"session": None, "library": None, "kept": False, "why": "the Actor was given the records and left the program as it is"}, "sides": []}])
    assert "left the program as it is" in left
    rows = [{"check": "c1", "task": "t1", "start": "d52", "original": {"run": "check-p", "valid": True, "signs": ["x"]}, "copy": {"run": "check-c", "valid": True, "signs": ["x"]}, "attribution": "original_program"},
            {"check": "c1", "task": "t1", "start": "d01", "original": {"run": "p2", "valid": True, "signs": []}, "copy": {"run": "c2", "valid": True, "signs": ["y"]}, "attribution": "candidate_only"},
            {"check": "c1", "task": "t1", "start": "d02", "original": None, "copy": {"run": "c3", "valid": True, "signs": ["y"]}, "attribution": "undetermined"}]
    told = cycle_five.attribution_text(rows)
    assert "| `c1` | t1 | `d52` | `check-p` | x | `check-c` | x | `original_program` |" in told and "| `c1` | t1 | `d02` | - | - | `c3` | y | `undetermined` |" in told and "`candidate_only`" in told
    # Framework 0.43.2: what the record shows of the entry and what the episode kept are two readings, told apart beside the case.
    read = cycle_five.attribution_text([{**rows[1], "entry_ran_in_the_copy": True, "success_kept": False}, {**rows[0], "entry_ran_in_the_copy": False, "success_kept": None}])
    assert "| `c1` | t1 | `d01` | `p2` | none | `c2` | y | `candidate_only` | yes | no |" in read and "| `c1` | t1 | `d52` | `check-p` | x | `check-c` | x | `original_program` | no | - |" in read
    assert "A run supports the claim it shows\nsomething of, and no other." in read and "| `original_program` | - | - |" in told


# ----------------------------------------------------------------------------------- a paired test
def _pair(**more) -> dict:
    trials = [{"name": "as-it-is", "start": "d52", "kind": "control"}, {"name": "moved", "start": "d52", "placements": [NEAR], "kind": "case"}]
    pair = {"scenes": {"native": "as-it-is", "constructed": "moved"}, "differs": "one thing stands nearer", "condition": {"as-it-is": "the two stand apart", "moved": "the two stand close"}, "why": "one relation changes", "supports": "where the sequence changes"}
    return {"decision": "trial", "means": cycle_five.PAIRED, "trials": trials, "pair": pair, **more}


def test_a_pair_says_which_scene_is_native_what_differs_and_what_each_look_has_to_show():
    starts = OPERATIONS.starts
    assert cycle_five.pair_refusals(_pair(), starts=starts) == []
    # Either scene may be the case: the native start as the challenge and the constructed scene as its control.
    swapped = _pair()
    swapped["trials"] = [{**swapped["trials"][0], "kind": "case"}, {**swapped["trials"][1], "kind": "control"}]
    assert cycle_five.pair_refusals(swapped, starts=starts) == []
    natives = _pair(trials=[{"name": "one", "start": "d52", "kind": "control"}, {"name": "two", "start": "d53", "kind": "case"}])
    natives["pair"] = {**natives["pair"], "scenes": {"native": ["one", "two"]}, "condition": {"one": "x", "two": "y"},
                       "observed": {"one": {"saw": "the two stand apart", "establishes": "yes"}, "two": {"saw": "one is behind the other", "establishes": "inconclusive", "missing": "how near the two stand"}}}
    assert cycle_five.pair_refusals(natives, starts=starts) == []      # a look that is said inconclusive is an answer the form takes
    assert any("two different development starts" in text for text in cycle_five.pair_refusals({**natives, "trials": [natives["trials"][0], {**natives["trials"][1], "start": "d52"}]}, starts=starts))
    other = _pair()
    other["trials"] = [other["trials"][0], {**other["trials"][1], "start": "d53"}]
    assert any("a copy of the same development start" in text for text in cycle_five.pair_refusals(other, starts=starts))
    two = _pair()
    two["trials"] = [two["trials"][0], {**two["trials"][1], "placements": [NEAR, {**NEAR, "place": "c"}]}]
    assert any("one placement, which moves one thing" in text for text in cycle_five.pair_refusals(two, starts=starts))
    assert any("one of the kind `case` and one of the kind `control`" in text for text in cycle_five.pair_refusals(_pair(trials=[_pair()["trials"][0]]), starts=starts))
    missing = _pair()
    missing["pair"] = {key: value for key, value in missing["pair"].items() if key != "supports"}
    assert any("`supports`" in text for text in cycle_five.pair_refusals(missing, starts=starts))
    assert cycle_five.pair_refusals({"decision": "trial", "means": "trial", "trials": []}, starts=starts) == []
    assert cycle_five.pair_refusals({"decision": "trial", "means": "trial", "pair": {}}, starts=starts) == ['`pair` goes with `"means": "paired_test"`']


def test_what_a_session_says_of_the_scenes_is_held_to_what_the_host_set_up_and_to_the_one_further_attempt():
    check = lambda handed, **more: cycle_five.qualification_refusals(handed, **{"trials": ["as-it-is", "moved"], "constructed": "moved", "set_up": {"as-it-is": True, "moved": True}, "retries_left": 1, "operations": OPERATIONS, **more})  # noqa: E731
    yes = {"qualifies": True, "shows": "it shows"}
    no = {"qualifies": False, "shows": "it is hidden"}
    assert check({"scenes": {"as-it-is": yes, "moved": yes}}) == []
    retry = {"trial": "moved", "placement": {**NEAR, "distance": "apart"}, "reason": "the look does not show the two close"}
    assert check({"scenes": {"as-it-is": yes, "moved": no}, "retry": retry}) == []
    assert any("no further placement attempt is left" in text for text in check({"scenes": {"as-it-is": yes, "moved": no}, "retry": retry}, retries_left=0))
    assert any("the scene of the pair that is made by a placement" in text for text in check({"scenes": {"as-it-is": no, "moved": yes}, "retry": {**retry, "trial": "as-it-is"}}))
    assert any("does not qualify" in text for text in check({"scenes": {"as-it-is": yes, "moved": yes}}, set_up={"as-it-is": True, "moved": False}))
    assert any("gives no coordinate" in text for text in check({"scenes": {"as-it-is": yes, "moved": no}, "retry": {**retry, "placement": {**NEAR, "offset_m": [0, 0.1]}}}))
    assert any("a further attempt is for a scene that does not" in text for text in check({"scenes": {"as-it-is": yes, "moved": yes}, "retry": retry}))
    told = cycle_five.qualification_text(left=1, allowance_tokens=5, operations=OPERATIONS)
    assert "1 further placement attempt(s) are left" in told and "## The scenes you may ask for" in told and '"relation": "on"' in told and "offset" not in told
    assert cycle_five.pair_after({"a": yes, "b": yes}, retry=None, retries_left=1) == "frozen"
    assert cycle_five.pair_after({"a": yes, "b": no}, retry=retry, retries_left=1) == "retry"
    assert cycle_five.pair_after({"a": yes, "b": no}, retry=retry, retries_left=0) == "unanswered" and cycle_five.pair_after({"a": yes, "b": no}, retry=None, retries_left=1) == "unanswered"


def _run(name: str, **more) -> dict:
    return {"run": name, "task": "t1", "cases": "dev", "case": "d52", "completed": True, "quality": {"1": "met", "2": "met"}, "executed": ["clear", "open"], "control_steps": 900, "program": "0078", **more}


def test_cost_is_compared_only_at_equal_quality_and_two_scenes_establish_no_omission():
    reading = cycle_five.pair_reading({"case": _run("r1"), "control": _run("r2", case="d01", executed=["open"], control_steps=600)})
    assert reading["sequence_differs"] and reading["equal_quality"] and reading["control_steps"] == {"case": 900, "control": 600} and reading["establishes_an_omission"] is False
    worse = cycle_five.pair_reading({"case": _run("r1", quality={"1": "met", "2": "violated"}), "control": _run("r2", executed=["open"], control_steps=600)})
    assert worse["equal_quality"] is False and worse["control_steps"] is None and worse["cost"].startswith("not compared")
    assert cycle_five.equal_quality(_run("a"), _run("b")) and not cycle_five.equal_quality(_run("a"), _run("b", completed=False)) and not cycle_five.equal_quality(_run("a"), _run("b", quality={"1": "met", "2": "undetermined"}))


def test_two_runs_go_to_the_actor_only_from_the_same_scene_and_at_equal_quality():
    same = cycle_five.comparison_reading(_run("with"), _run("without", executed=["open"], control_steps=600, program="other"))
    assert same["status"] == "same_scene_equal_quality" and same["goes_to_the_actor"] and same["control_steps"] == {"with": 900, "without": 600} and same["programs"] == {"with": "0078", "without": "other"}
    layouts = cycle_five.comparison_reading(_run("with"), _run("without", case="d01", executed=["open"]))
    assert layouts["status"] == "different_scenes" and not layouts["goes_to_the_actor"] and layouts["control_steps"] is None and "can motivate a question" in layouts["missing"][0]
    worse = cycle_five.comparison_reading(_run("with"), _run("without", executed=["open"], quality={"1": "met", "2": "violated"}))
    assert worse["status"] == "quality_differs" and not worse["goes_to_the_actor"] and worse["control_steps"] is None and "cost is not compared" in worse["missing"][0]
    records = {"with": 900, "without": 600, "third": 10}
    said = {"decision": "stop", "means": "existing_record", "comparison": {"with": "with", "without": "without", "action": "one step more", "from_step": 10, "to_step": 200}}
    assert cycle_five.comparison_refusals(said, records=records, current=["with"]) == [] and cycle_five.comparison_refusals({}, records=records, current=["with"]) == []
    assert any("a run of the code that runs now" in text for text in cycle_five.comparison_refusals(said, records=records, current=["third"]))
    assert any("control steps of the run `with`" in text for text in cycle_five.comparison_refusals({**said, "comparison": {**said["comparison"], "to_step": 5000}}, records=records, current=["with"]))
    assert any("goes with the means `existing_record`" in text for text in cycle_five.comparison_refusals({**said, "decision": "trial", "means": "trial"}, records=records, current=["with"]))
    text = cycle_five.comparable_text([{"start": "d52", "own": {**_run("with"), "name": "d52-0078"}, "other": {**_run("without", executed=["open"], control_steps=600), "name": "c01"}}])
    assert "| own | `d52-0078` | yes | met | met | clear, open | 900 |" in text and "| other | `c01` | yes | met | met | open | 600 |" in text and "one step more" not in text
    hidden = cycle_five.comparable_text([{"start": "d52", "own": {**_run("with"), "name": "d52-0078"}, "other": {**_run("without", completed=False), "name": "c01"}}])
    assert "not compared" in hidden and "900" not in hidden
    bullet = cycle_five.actor_comparable(evidence=EVIDENCE_DIR, previous=PREVIOUS_DIR, trajectories="trajectories")
    assert "Nothing in them says\n  what to change." in bullet and "leaving the code as\n  it is is a result like any other" in bullet


def test_how_a_request_is_answered_is_checked_for_its_form_alone():
    assert cycle_five.request_refusals({"means": "stop", "decision": "stop"}, records={}) == []
    assert cycle_five.request_refusals({"means": "existing_record", "decision": "stop", "answer": {"run": "r1", "from_step": 0, "to_step": 5, "shows": "it"}}, records={"r1": 10}) == []
    assert any("`answer`" in text for text in cycle_five.request_refusals({"means": "existing_record", "decision": "stop", "answer": {"run": "r9", "from_step": 0, "to_step": 5, "shows": "it"}}, records={"r1": 10}))
    assert any("proposed with the decision `trial`" in text for text in cycle_five.request_refusals({"means": cycle_five.PAIRED, "decision": "stop"}, records={}))
    assert any("`means`" in text for text in cycle_five.request_refusals({"decision": "stop"}, records={}))


# ----------------------------------------------------------------------------------- framework 0.43.1
def _natives(**observed) -> dict:
    said = {"one": {"saw": "the two stand apart in the look", "establishes": "yes"}, "two": {"saw": "the two stand close in the look", "establishes": "yes"}, **observed}
    return {"decision": "trial", "means": cycle_five.PAIRED, "trials": [{"name": "one", "start": "d52", "kind": "control"}, {"name": "two", "start": "d53", "kind": "case"}],
            "pair": {"scenes": {"native": ["one", "two"]}, "differs": "the layouts differ", "condition": {"one": "the two stand apart", "two": "the two stand close"}, "why": "two layouts", "supports": "where the sequence changes", "observed": said}}


def test_a_pair_of_two_development_starts_says_what_was_seen_in_each_look_and_qualifies_only_when_both_establish_the_condition():
    starts = OPERATIONS.starts
    assert cycle_five.pair_refusals(_natives(), starts=starts) == []
    # What was seen is said in the proposal itself: a pair that does not say it is refused, and so is a word that is none of the three.
    silent = _natives()
    del silent["pair"]["observed"]
    assert any("`observed` says for each of the two trials what you saw" in text for text in cycle_five.pair_refusals(silent, starts=starts))
    assert any("`observed`" in text for text in cycle_five.pair_refusals(_natives(two={"saw": "the two stand close", "establishes": "probably"}), starts=starts))
    assert any("`observed`" in text for text in cycle_five.pair_refusals(_natives(two={"saw": " ", "establishes": "yes"}), starts=starts))
    one_only = _natives()
    del one_only["pair"]["observed"]["two"]
    assert any("`observed`" in text for text in cycle_five.pair_refusals(one_only, starts=starts))
    # `no` and `inconclusive` are taken as what the session saw, and neither qualifies its scene.
    for word in ("no", "inconclusive"):
        handed = _natives(two={"saw": "the thing is behind another and the look does not show how near", "establishes": word, "missing": "the gap between the two things"})
        assert cycle_five.pair_refusals(handed, starts=starts) == []
        # Framework 0.43.2: what was missing from the look is said with `no` and `inconclusive`.
        assert any('"missing": what the look would have to show and does not' in text for text in cycle_five.pair_refusals(_natives(two={"saw": "the thing is behind another", "establishes": word}), starts=starts))
        scenes = cycle_five.native_scenes(handed["pair"]["observed"])
        assert scenes["one"]["qualifies"] is True and scenes["two"]["qualifies"] is False and scenes["two"]["establishes"] == word and scenes["two"]["missing"] == "the gap between the two things"
        assert cycle_five.pair_after(scenes, retry=None, retries_left=1) == "unanswered"      # no placement can be tried again; whether the starts are chosen again is the host's rule for such a pair
    assert cycle_five.pair_after(cycle_five.native_scenes(_natives()["pair"]["observed"]), retry=None, retries_left=1) == "frozen"
    # A pair with a scene that is made is judged in the session that is shown the look at that scene: its proposal needs no `observed`.
    assert cycle_five.pair_refusals(_pair(), starts=starts) == []
    words = cycle_five.words_of(_natives(two={"saw": "the thing is behind another and the look does not show how near", "establishes": "inconclusive", "missing": "the gap between the two things"}))
    assert "the thing is behind another and the look does not show how near" in words and "the gap between the two things" in words


def test_a_scene_that_is_made_is_told_as_one_thing_moved_which_may_change_several_relations():
    section = cycle_five.PAIR_SECTION.format(retries=1, reselections=1)
    assert "that changes one\n  relation and nothing else" not in section and "changes one relation" not in section
    assert "host moves one thing and nothing else. Moving one thing can change several relations at once" in section and "what it hides from a camera, and what hides it" in section
    assert "which relations of place or of visibility you expect the move to change" in section
    assert "It is one of the means you may choose, and nothing requires it." in section
    assert "nothing is set up and nothing is placed: the host freezes the pair when\nwhat you saw establishes the condition of both scenes" in section
    # Framework 0.43.2: a first choice that does not establish both conditions leaves the question open for one reselection; questions and trials are counted apart.
    assert "When a look is `no` or `inconclusive`, nothing is run and\nyour question stays open for 1 reselection" in section and "and you may look at every start before you choose" in section
    assert "Your question and the conditions you stated stay as they are, and nothing is\nmoved." in section and "Once the frozen code has run from a pair, its scenes are not chosen again." in section
    assert "Questions and trials are counted apart. A question counts once" in section and "An `unanswered` comparison is one question asked, and uses none of\nyour trials." in section
    told = cycle_five.qualification_text(left=1, allowance_tokens=5, operations=OPERATIONS)
    assert "To make it the host moved one thing and nothing else." in told and "every relation of place or of visibility the move changed, not only the one you asked for" in told
    words = cycle_five.scene_words({"name": "x", "start": "d52", "placements": [NEAR]})
    assert words.startswith("a copy of a development start in which the host moved `a` before the episode and nothing else, as asked: ") and '"relation": "left_of"' in words
    assert cycle_five.scene_words({"name": "x", "start": "d52"}) == "a development start of the benchmark, as it is"


def test_the_list_of_what_a_proposer_is_given_tells_the_source_the_result_for_the_task_and_the_verdicts_as_they_are():
    request = {"id": "c", "skill": "s", "question": "q", "explanations": ["a", "b"], "prediction": "p", "would_change": "w"}
    own = cycle_five.proposer_text(_proposer(), {"number": 1, "questions": 2, "open": [], "retries": 1}, operations=OPERATIONS)
    asked = cycle_five.request_text(_proposer(trigger="curator_request", request=request), operations=OPERATIONS)
    for text in (own, asked):
        assert "The programs themselves are not given." not in text and "You are not told how a run was judged" not in text
        assert cycle_five.CURRENT_NEW in text and cycle_five.FEEDBACK_NEW in text and cycle_five.QUALITY_NEW in text and cycle_four.QUALITY_NEW not in text
        assert "`program.py` (the programs behind\n  those skills), `monitor.py` and `monitor_spec.json` (the monitor)" in text
        assert "The source shows what the code could do" in text and "What the code did in a run is shown by the public record of\n  that run, and by nothing else." in text
        assert "the programs of the library are not given" in text
        assert "whether the task was completed at its end" in text and "`met`, `violated`, or `undetermined` when it could not tell" in text
    # The fourth version's text is what it was.
    fourth = cycle_four.proposer_text(_proposer(), {"number": 1, "questions": 2, "open": []})
    assert "The programs themselves are not given." in fourth and cycle_four.QUALITY_NEW in fourth
    assert cycle_five.SOURCE_FILES == ("program.py", "monitor.py", "monitor_spec.json")


def test_a_comparison_names_runs_of_the_cycles_own_development_records_and_no_other():
    text = cycle_five.proposer_text(_proposer(), {"number": 1, "questions": 2, "open": [], "retries": 1}, operations=OPERATIONS)
    assert "It is for two runs\nof `records/`, the development runs of this task you were given and no run from anywhere else" in text
    records = {"with": 900, "without": 600}
    said = {"decision": "stop", "means": "existing_record", "comparison": {"with": "with", "without": "a-run-of-another-method", "action": "one step more", "from_step": 10, "to_step": 200}}
    assert cycle_five.comparison_refusals(said, records=records, current=["with"]) == ["`comparison`: `with` and `without` are two different runs you were given"]
    assert cycle_five.record()["records_a_comparison_may_name"].startswith("runs of the development records of this cycle")


def test_the_curator_is_told_that_its_one_request_belongs_to_the_item_it_verifies_and_what_becomes_of_an_earlier_tasks_failure():
    text = cycle_five.curator_text(_curator(), {"request_left": True})
    assert "every check\nof this hand-over is about that item)." not in text and "need\nnot be)." not in text and "it may be about that item or about another entry" not in text
    assert "every check\nof this hand-over is about that item: the checks you put to the evaluator, and the one request to the Proposer,\nbelow, which is about that item or about an entry that a record ties to it)." in text
    # Framework 0.43.2: the request answers a question about the item; another entry is asked about with what ties it to the item; anything else is kept for later.
    assert "a question whose answer could change your decision about the item you verify actively" in text and "which finding would change which claim\nof yours about how the entry may be used (`would_change`)" in text
    assert "only where a record ties that entry to the item" in text and '`"connection": {"trace": [runs you were given whose record\npoints to that entry], "matters":' in text
    assert "keep it under `later_review`" in text and "the entry may be\nranked in its own right" in text and '`later_review` (may be left out) is a list of `{"entry":' in text
    assert "a check about one is put to the `evaluator` or is your one request\n    to the Proposer)" in text
    assert "`verification/request.md` then\nsets out the way from your question to each run" in text
    assert "You state the outcome in the hand-over\nthat follows the answer." in text
    # A failure of the frozen program: the task this cycle learns, and an earlier task.
    assert "- The program of the task this cycle learns: the public record goes to the Actor of that task" in text
    assert "- The program of an earlier task: no session is opened in this cycle." in text and "a\n    repair that is pending, against the program, the version of the library and the start that produced it" in text
    assert "Take it into account when you judge\n    what an entry holds for in that task, and say how in `pending_repairs` (below)." in text
    assert 'also carries `pending_repairs`' in text and '`{"task": the task, "start": the start, "account": one sentence on\nhow that failure bears on what you claim of an entry of the library}`' in text
    assert "That it does not bear on this claim, or\nthat the records do not tell, is an answer too, with its reason." in text
    # Framework 0.43.3: the run that failed is the one that is read and the one the Actor is given; the earlier run is told beside it.
    assert "It may be a\n  start that program had completed before: both runs stay on record, the run that failed is the one read here and\n  the one the Actor is given, and the earlier run is told beside it." in text
    assert "Which case a start is says which version of a program ran into a problem. It does not say which function caused\nit" in text and "Keep each observation with the claim\nit supports" in text
    mapped = "check `x`: every check of this hand-over is about the one item verified in this round, `i` (the entry `e`)".replace(cycle_five.CHECK_ITEM_OLD, cycle_five.CHECK_ITEM_NEW)
    assert "that is put to the evaluator is about the one item verified in this round" in mapped
    assert cycle_four.verification_refusals({"checks": [{"id": "x", "route": "evaluator", "skill": "other"}], "adaptations": []}, item="i", callable_of={"i": "e"})[0].count(cycle_five.CHECK_ITEM_OLD) == 1


def test_a_failure_of_an_earlier_tasks_program_is_a_repair_that_is_pending_and_the_curator_says_how_it_bears_on_its_claim():
    pending = [{"task": "t0", "start": "d51"}, {"task": "t0", "start": "d02"}]
    good = {"pending_repairs": [{"task": "t0", "start": "d02", "account": "the entry is not said to hold from that start"}, {"task": "t0", "start": "d51", "account": "it does not bear on the entry: the entry did not run"}]}
    assert cycle_five.repairs_refusals(good, pending=pending) == [] and cycle_five.repairs_refusals({}, pending=[]) == []
    assert cycle_five.repairs_refusals(good, pending=[*pending, pending[0]]) == []      # a start that two checks found is accounted for once
    for bad in ({}, {"pending_repairs": good["pending_repairs"][:1]}, {"pending_repairs": [*good["pending_repairs"], good["pending_repairs"][0]]}, {"pending_repairs": [{**good["pending_repairs"][0], "account": " "}, good["pending_repairs"][1]]},
                {"pending_repairs": [{**good["pending_repairs"][0], "start": "d09"}, good["pending_repairs"][1]]}):
        found = cycle_five.repairs_refusals(bad, pending=pending)
        assert len(found) == 1 and "`t0`/`d51`" in found[0] and "`t0`/`d02`" in found[0] and "{{" not in found[0]
    entry = {"task": "t0", "start": "d51", "run": "p-check-t0-d51-p", "program": "0050x1a2b", "part": "0050", "library": "p-L1", "library_version": "L1", "signs": ["task_not_completed"], "revision": None, "repair": "pending", "bundle": "ab" * 32,
             "library_sha256": "cd" * 32, "why": "kept", "accounted": None}
    text = cycle_five.original_text([entry])
    assert "## Task `t0`, start `d51`" in text and "by the program of session 0050 (its files unchanged, frozen for this run as session 0050x1a2b) with the library `p-L1`" in text and "**Repair pending.**" in text
    assert "frozen bundle abababababab" in text and "the library `p-L1` (version L1, package cdcdcdcdcdcd) and the start `d51`" in text
    assert "by the program of session 0050 with the library `p-L1`" in cycle_five.original_text([{**entry, "program": "0050", "library_version": None}])
    assert "No session of that task's Actor is opened in this cycle. Whether it is opened again is decided apart from this cycle." in text
    assert "`verification/trajectories/p-check-t0-d51-p/`" in text and "Your account of it" not in text
    said = cycle_five.original_text([{**entry, "accounted": {"session": "0109", "account": "the entry is not said to hold from that start"}}])
    assert "Your account of it, as you handed it over (session 0109): the entry is not said to hold from that start" in said


def test_the_way_from_a_request_to_each_run_names_the_scenes_the_program_the_library_and_the_verdicts():
    scenes = {"near-one": {"kind": "case", "how": "the development start `d53` as it is", "start": "d53", "handed_as": "v02", "condition": "the two stand close", "saw": "they touch in the look", "establishes": "yes"},
              "far-one": {"kind": "control", "how": "the development start `d52` as it is", "start": "d52", "handed_as": "v01", "condition": "the two stand apart", "saw": "a hand's width between them", "establishes": "yes"}}
    run = lambda scene, kind, version, session, ok=True: {"scene": scene, "kind": kind, "program": "the program of the task as it was frozen" if version == "the published version" else "the copy of the task's program adapted to your candidate",  # noqa: E731
                                                         "session": session, "library": "p-L0" if version == "the published version" else "p-c1", "version": version, "bundle": ("12" if version == "the published version" else "34") * 32,
                                                         "run": f"t-ask-{scene}-{'p' if version == 'the published version' else 'c'}", "valid": True, "completed": ok, "quality": {"1": "met" if ok else "violated", "2": "met"},
                                                         "signs": [] if ok else ["task_not_completed"], "attribution": "none" if scene == "v01" else "candidate_only"}
    told = {"check": "ask-1", "about": "steady", "question": "does it hold close by?", "explanations": ["it does", "it does not"], "would_change": "a run the copy loses", "made_at": "a hand-over that follows the runs of its checks",
            "answer": {"session": "0105", "means": "paired_test", "decision": "trial", "state": "run", "why_not": None},
            "pair": {"status": "frozen", "native": ["far-one", "near-one"], "constructed": None, "differs": "how near the two stand", "why": "two layouts", "supports": "where it changes", "frozen": {"program": "0078", "library": "L0"}, "why_not": None, "scenes": scenes},
            "trials": None, "record": None,
            "runs": [run("v02", "case", "the published version", "0078"), run("v02", "case", "your candidate", "0083", ok=False), run("v01", "control", "the published version", "0078"), run("v01", "control", "your candidate", "0083")]}
    text = cycle_five.request_trace_text(told)
    assert "## Check `ask-1`, about `steady`" in text and "- What you asked (a hand-over that follows the runs of its checks): does it hold close by?" in text and "- What would change your decision: a run the copy loses" in text
    assert "- How the Proposer answered: `paired_test` (session 0105). Its own account, in its words: `verification/proposals/ask-1.json`." in text
    assert "- The scenes: two development starts as they are; the host placed nothing." in text and "- Frozen with its labels before any run. The program of the task was then that of session 0078, and the published library `L0`." in text
    assert "| `v02` (the Proposer's `near-one`) | case | the development start `d53` as it is | `d53` | the two stand close | they touch in the look | yes |" in text
    assert "`case` is the challenge and `control` its control." in text and "A scene the host made" not in text      # nothing was made for two native starts
    made = cycle_five.request_trace_text({**told, "pair": {**told["pair"], "constructed": "near-one", "native": ["far-one"]}})
    assert "one development start as it is, and one scene the host made from a copy of the same start by moving one thing and nothing else" in made
    assert "A scene the host made differs from its start by one thing that was moved; the move may have changed several relations of place or of visibility at once." in made
    # The two programs stay apart within each scene: each row names the session, the library and the bundle behind its run, and where its public record is.
    assert "| `v02` | case | the program of the task as it was frozen (session 0078) | `p-L0` (the published version) | 121212121212 | `t-ask-v02-p` | `verification/trajectories/t-ask-v02-p/` | yes | met | met | none |" in text
    assert "| `v02` | case | the copy of the task's program adapted to your candidate (session 0083) | `p-c1` (your candidate) | 343434343434 | `t-ask-v02-c` | `verification/trajectories/t-ask-v02-c/` | no | violated | met | task_not_completed |" in text
    assert "`v01`: `none`; `v02`: `candidate_only`." in text
    # A pair that was not frozen, and an answer from a record.
    not_frozen = cycle_five.request_trace_text({**told, "answer": {**told["answer"], "state": "not_run", "why_not": "the comparison the Proposer designed is `unanswered`"}, "runs": [],
                                                "pair": {**told["pair"], "status": "unanswered", "frozen": None, "why_not": "a look was said to be `inconclusive`",
                                                         "scenes": {name: {**scene, "handed_as": None, "establishes": "inconclusive" if name == "near-one" else "yes"} for name, scene in scenes.items()}}})
    assert "- Not frozen: the comparison is `unanswered`. a look was said to be `inconclusive`" in not_frozen and "| the Proposer's `near-one` (not run) | case |" in not_frozen and "No run was made for this request." in not_frozen
    record = cycle_five.request_trace_text({**told, "pair": None, "runs": [], "answer": {**told["answer"], "means": "existing_record", "state": "answered_from_the_records"}, "record": {"run": "r1", "from_step": 0, "to_step": 5, "shows": "it holds"}})
    assert "The Proposer answered from a record on hand: the run `r1`, control steps 0 to 5. What it says they show: it holds" in record and "## The pair" not in record


# ----------------------------------------------------------------------------------- framework 0.43.2
def test_the_curator_is_told_the_three_kinds_of_run_and_which_cases_a_check_to_the_evaluator_may_name():
    text = cycle_five.curator_text(_curator(), {"request_left": True})
    assert "### Three kinds of run, three questions" in text and text.index("### Three kinds of run, three questions") < text.index("### One request to the Proposer")
    assert "**Your checks to the evaluator are replacement checks.**" in text and "has completed the task with both principles met. `cases.md` marks every case as\n  eligible or not" in text
    assert "whether the\n  entry took over the work you meant it to" in text and "whether the run kept the task completed with both principles met" in text
    assert "Once the\n  evidence supports the scope you want to record, this verification can end." in text
    assert "that\n  correction is for the list of cases alone and uses none of your corrections" in text and "its replacement verification is put on record as pending" in text
    assert "**A question about a condition that no record covers goes to the Proposer**" in text and "**The host checks one ordinary start by itself.**" in text and "no role chose that start, and no question is behind it" in text
    assert cycle_five.CASES_NEW in text and cycle_five.CASES_OLD not in text
    # A session that corrects the cases of its checks is told that, and not that its hand-over was refused.
    refused = _curator(refusals=("check `c`: `t`/`d52` is not eligible",))
    assert cycle_five.REFUSED_OLD in refused
    told = cycle_five.curator_text(refused, {"request_left": True, "starts_only": True})
    assert cycle_five.REFUSED_OLD not in told and "## The cases of your checks" in told and "uses none of your corrections" in told and "- check `c`: `t`/`d52` is not eligible" in told
    assert cycle_five.REFUSED_OLD in cycle_five.curator_text(refused, {"request_left": True})      # a refusal of anything else is told as a refusal


def test_a_request_to_the_proposer_is_about_the_item_verified_or_about_an_entry_a_record_ties_to_it():
    ask = {"id": "ask-1", "route": "proposer", "skill": "steady", "question": "q", "explanations": ["a", "b"], "prediction": "p", "would_change": "w"}
    check = lambda asked, **more: cycle_five.request_scope_refusals([asked], **{"item": "t1-c1", "entry": "steady", "records": ["r1", "r2"], **more})  # noqa: E731
    assert check(ask) == []
    other = {**ask, "skill": "count_down"}
    found = check(other)
    assert len(found) == 1 and "could change your decision about the item verified in this round, `t1-c1` (the entry `steady`)" in found[0] and "`skill` names another entry, `count_down`" in found[0]
    assert '`"connection": {"trace": [runs you were given whose record points to that entry], "matters":' in found[0] and "`later_review`" in found[0] and "ranked in its own right" in found[0]
    tied = {**other, "connection": {"trace": ["r2"], "matters": "the entry calls it before it lets go, so what it does there decides what the entry may be said to hold for"}}
    assert check(tied) == []
    assert check({**tied, "connection": {"trace": ["r9"], "matters": "it matters"}}) == ["check `ask-1`: `connection.trace` names `r9`, which is no run you were given"]
    for broken in ({"trace": [], "matters": "it matters"}, {"trace": ["r1"], "matters": " "}, {"matters": "it matters"}, "r1"):
        assert len(check({**other, "connection": broken})) == 1
    # A round that verifies no item has no request: the entry is ranked, or what was noticed of it is kept.
    none = check(ask, item=None, entry=None)
    assert len(none) == 1 and "this hand-over verifies none" in none[0] and "is ranked" in none[0]
    assert cycle_five.request_scope_refusals([], item=None, entry=None, records=[]) == []
    # What the Proposer is given of such a request carries what ties the two, in the Curator's words.
    assert learning_cycle.request_of(tied)["connection"] == tied["connection"] and "connection" not in learning_cycle.request_of(ask)


def test_what_a_curator_notices_of_another_entry_is_kept_with_the_records_that_show_it():
    check = lambda said: cycle_five.later_review_refusals({"later_review": said}, entries=["steady", "count_down"], records=["r1", "r2"])  # noqa: E731
    good = [{"entry": "count_down", "observation": "it waits one step longer than its entry says", "records": ["r2"]}]
    assert check(good) == [] and cycle_five.later_review_refusals({}, entries=[], records=[]) == []
    assert check([{**good[0], "entry": "no_such"}])[0].startswith("`later_review`, item 1:") and check([{**good[0], "observation": " "}]) and check([{**good[0], "records": []}])
    assert check([{**good[0], "records": ["r9"]}]) == ["`later_review`, item 1: `records` names `r9`, which is no run you were given"]
    assert check({"entry": "count_down"})[0].startswith("`later_review` is a list of")
    # It is told with the frontier to a later session of the Curator, and to no session that chooses the next task.
    kept = [{"entry": "count_down", "id": "t1-c2", "observation": "it waits one step longer than its entry says", "records": ["r2"], "task": "t1", "session": "0109", "item": "t1-c1", "at": 0}]
    entries = {"t1-c1": {"name": "steady", "kind": "operation", "task": "t1", "session": "0104", "proposed_with_library": "L0", "prediction": {"when_needed": "w", "responsibility": "r", "caller_decides": "c", "records": ["r1"]}, "callable": "steady"}}
    text = cycle_four.frontier_text(entries, languages={"t1": "<i>"}, observations=kept)
    assert "# Kept for a later review" in text and "- `count_down` (`t1-c2`), noticed after `t1` (session 0109, " in text and "while `t1-c1` was verified: it waits one step longer than its entry says The records it rests on: `r2`." in text
    assert "an entry it is about may be ranked like any other" in text
    assert "Kept for a later review" not in cycle_four.frontier_text(entries, languages={"t1": "<i>"}, observations=kept, for_choice=True)
    assert cycle_four.frontier_text(entries, languages={"t1": "<i>"}) == cycle_four.frontier_text(entries, languages={"t1": "<i>"}, observations=())


def test_a_case_that_is_not_eligible_is_named_with_the_evidence_that_is_missing():
    eligible = {"t1": {"d51": {"run": "r1", "source": "the Actor's development"}, "d01": {"run": "r2", "source": "a challenge of the Proposer that the program passed"}}, "t0": {}}
    handed = {"checks": [{"id": "hold-1", "route": "evaluator", "skill": "steady", "cases": [{"task": "t1", "case": "d51"}, {"task": "t1", "case": "d54"}, {"task": "t0", "case": "d51"}], "with_published": True},
                         {"id": "ask-1", "route": "proposer", "skill": "steady"}, {"id": "old-1", "route": "existing_evidence", "skill": "steady", "records": ["r1"]}]}
    flags = cycle_five.starts_flags(handed, eligible=eligible, missing=lambda task, case: f"no run of the program of `{task}` as it is frozen is on record from it")
    assert flags == [{"check": "hold-1", "task": "t1", "start": "d54", "missing": "no run of the program of `t1` as it is frozen is on record from it"},
                     {"check": "hold-1", "task": "t0", "start": "d51", "missing": "no run of the program of `t0` as it is frozen is on record from it"}]
    line = cycle_five.STARTS_FLAG.format(**flags[0])
    assert line == "check `hold-1`: `t1`/`d54` is not eligible for a replacement check: no run of the program of `t1` as it is frozen is on record from it. Remove it, or replace it with a case of that task that `cases.md` marks as eligible"
    assert cycle_five.starts_flags({"checks": [handed["checks"][0] | {"cases": [{"task": "t1", "case": "d01"}]}]}, eligible=eligible, missing=lambda *_: "x") == []
    # The catalog marks every case, and says so for a task none of whose cases is eligible; a catalog without marks is told as it always was.
    plain = {"t1": {"d51": {"scene": "a start", "runs": ["r1"]}, "d54": {"scene": "a start", "runs": []}}}
    assert learning_cycle.cases_text(plain).split("\n")[-3:] == ["- `d51`: a start Runs on record: `r1`.", "- `d54`: a start No run on record.", ""] and "ligible" not in learning_cycle.cases_text(plain)
    marked = {"t1": {"d51": {**plain["t1"]["d51"], "eligible": eligible["t1"]["d51"]}, "d54": {**plain["t1"]["d54"], "eligible": None, "missing": "no run of the program of `t1` as it is frozen is on record from it"}},
              "t0": {"d51": {"scene": "a start", "runs": ["r0"], "eligible": None, "missing": "in the newest run of the program of `t0` as it is frozen from it (`r0`), principle 2 was answered `violated`"}}}
    text = learning_cycle.cases_text(marked)
    assert "- `d51`: a start Runs on record: `r1`. **Eligible**: the frozen program completed the task with both principles met from it (`r1`, the Actor's development)." in text
    assert "- `d54`: a start No run on record. **Not eligible**: no run of the program of `t1` as it is frozen is on record from it." in text
    assert "principle 2 was answered `violated`." in text and "- No case of this task is eligible: its replacement verification is on record as pending." in text      # the words of what is missing are the host's (cycle_five_host.missing_evidence)
    assert "A check you put to the evaluator names eligible cases." in text
    # Framework 0.43.3: the rule names the library behind the run as well.
    assert "has a run on record from it that completed the task with both principles answered `met`, with what\nthat program takes from the library as the library holds it now." in text


def test_a_correction_of_the_cases_changes_the_list_of_cases_and_nothing_else():
    before = {"decision": "template", "summary": "s", "candidates": [{"name": "steady"}], "ranking": ["steady"], "adaptations": [{"task": "t1", "what": "w"}],
              "checks": [{"id": "hold-1", "route": "evaluator", "skill": "steady", "purpose": "check_candidate", "cases": [{"task": "t1", "case": "d51"}, {"task": "t1", "case": "d54"}], "with_published": True},
                         {"id": "hold-2", "route": "evaluator", "skill": "steady", "purpose": "regression", "cases": [{"task": "t1", "case": "d55"}], "with_published": True},
                         {"id": "ask-1", "route": "proposer", "skill": "steady", "question": "q"}]}
    flags = [{"check": "hold-1", "task": "t1", "start": "d54", "missing": "m"}, {"check": "hold-2", "task": "t1", "start": "d55", "missing": "m"}]
    check = lambda after, **more: cycle_five.starts_only_refusals(before, after, flags=flags, **{"same_package": True, **more})  # noqa: E731
    cases = lambda *names: [{"task": "t1", "case": name} for name in names]  # noqa: E731
    removed = {**before, "checks": [{**before["checks"][0], "cases": cases("d51")}, before["checks"][2]]}      # one case left out; a check all of whose cases were flagged left out
    replaced = {**before, "checks": [{**before["checks"][0], "cases": cases("d51", "d01")}, {**before["checks"][1], "cases": cases("d02")}, before["checks"][2]]}
    assert check(removed) == [] and check(replaced) == []
    assert any("`/work/out/package/` stays as you handed it over, file for file" in text for text in check(removed, same_package=False))
    assert any("`summary` stays as you handed it over" in text for text in check({**removed, "summary": "another"}))
    assert any("`ranking` stays as you handed it over" in text for text in check({**removed, "ranking": []}))
    assert any("the pairing `t1`/`d51` was eligible and stays" in text for text in check({**before, "checks": [{**before["checks"][0], "cases": cases("d01")}, before["checks"][2]]}))
    assert any("adds 2 case(s) of `t1`, and 1 of its cases were not eligible" in text for text in check({**before, "checks": [{**before["checks"][0], "cases": cases("d51", "d01", "d02")}, before["checks"][2]]}))
    assert any("everything but `cases` stays as you handed it over" in text for text in check({**before, "checks": [{**before["checks"][0], "cases": cases("d51"), "purpose": "regression"}, before["checks"][2]]}))
    assert any("check `ask-1` stays" in text for text in check({**before, "checks": [{**before["checks"][0], "cases": cases("d51")}]}))
    assert any("check `hold-1` stays" in text for text in check({**before, "checks": [before["checks"][2]]}))      # one of its cases was eligible
    assert any("check `new-1` is new" in text for text in check({**removed, "checks": [*removed["checks"], {"id": "new-1", "route": "evaluator", "skill": "steady", "cases": cases("d51")}]}))
    assert check("not a mapping") == []      # the form of the file is refused elsewhere


def test_the_starts_of_a_pair_of_two_development_starts_are_chosen_again_once_and_what_was_said_of_a_kept_start_stands():
    chosen = {"case": "d52", "control": "d51"}
    said = {"case": {"saw": "the thing is behind another", "establishes": "inconclusive", "missing": "how near the two stand"}, "control": {"saw": "the two stand apart", "establishes": "yes"}}
    check = lambda handed, **more: cycle_five.reselection_refusals(handed, **{"chosen": chosen, "said": said, "starts": OPERATIONS.starts, **more})  # noqa: E731
    look = {"saw": "the two stand close, with a gap that shows", "establishes": "yes"}
    assert check({"starts": {"case": "d53", "control": "d51"}, "observed": {"case": look}}) == []                       # the suitable control kept, the challenge replaced
    assert check({"starts": {"case": "d53", "control": "d52"}, "observed": {"case": look, "control": {"saw": "apart", "establishes": "yes"}}}) == []      # both replaced
    assert check({"starts": {"case": "d53", "control": "d51"}, "observed": {"case": {"saw": "hidden again", "establishes": "inconclusive", "missing": "the gap"}}}) == []      # an answer the form takes
    assert check({"none": "no other start shows the two near each other"}) == []
    assert any("keeps `d52` for `case`, whose look you said is `inconclusive`" in text for text in check({"starts": {"case": "d52", "control": "d53"}, "observed": {"control": look}}))
    assert any("a reselection replaces the start of at least one scene" in text for text in check({"starts": dict(chosen), "observed": {}}))
    assert any("`observed` says for each trial whose start you replace (['case'])" in text for text in check({"starts": {"case": "d53", "control": "d51"}, "observed": {"case": look, "control": look}}))
    assert any("`observed`" in text for text in check({"starts": {"case": "d53", "control": "d51"}, "observed": {"case": {"saw": "hidden", "establishes": "no"}}}))      # what is missing is not said
    assert any("two different starts" in text for text in check({"starts": {"case": "d51", "control": "d51"}, "observed": {"case": look}}))
    assert any("two different starts" in text for text in check({"starts": {"case": "d59", "control": "d51"}, "observed": {"case": look}}))
    assert any("`none` says in a sentence" in text for text in check({"none": "no other start", "starts": dict(chosen)}))
    assert check([])[0] == "`pair.json` is one JSON object"
    told = cycle_five.reselection_text(allowance_tokens=5, operations=OPERATIONS)
    assert "you may choose the starts of\nthe pair again, once" in told and "Your question and the condition of each scene stay as\n  you stated them there." in told and "nothing is moved for this pair" in told
    assert "`d51`, `d52`, `d53`" in told and "the two camera images, the height grid made from the depth image" in told and "This is the one reselection of this question." in told
    assert '"relation"' not in told and "placement" not in told and "one question asked, and none of your trials used" in told
    assert sorted(cycle_five.words_of({"observed": {"case": {"saw": "the two stand close, with a gap that shows", "establishes": "no", "missing": "the far side of the thing"}}, "none": "no other start shows the two near"})) == [
        "no other start shows the two near", "the far side of the thing", "the two stand close, with a gap that shows"]


def test_a_run_belongs_to_one_of_three_activities_by_a_fixed_rule():
    replacement, proposer, host = cycle_five.ACTIVITIES
    assert cycle_five.activity_of("check", route="evaluator") == replacement and cycle_five.activity_of("retest") == replacement and cycle_five.activity_of("recheck") == replacement
    assert cycle_five.activity_of("trial") == proposer and cycle_five.activity_of("check", route="proposer") == proposer
    assert cycle_five.activity_of("ordinary") == host and cycle_five.activity_of("test", ordinary=True) == host
    assert cycle_five.activity_of("test") == "actor_development" and cycle_five.activity_of("baseline") == "actor_development"
    assert cycle_five.activity_of("publication") is None and cycle_five.activity_of("history") is None
    assert history.KIND_WORDS["ordinary"] == "the ordinary start the host drew by a registered rule (no role chose it)" and history.KIND_WORDS["trial"] == "a trial of the Proposer"


def test_the_heading_of_the_quality_file_says_what_the_file_holds_and_the_rows_are_the_same():
    answers = [{"run": "r1", "principle": 1, "answer": "met"}, {"run": "r1", "principle": 2, "answer": "violated"}]
    old, new = quality_feedback.answers_text(answers), quality_feedback.answers_text(answers, by_rule=True)
    assert "Each line is an answer to a request some session made at a hand-over" in old and "A run and a principle that are not listed were not asked about." in old      # what an earlier version is told stays
    assert "request" not in new and "asked" not in new.replace("no session has to ask", "")
    assert new.startswith("# The evaluator's verdict about each run, for each of the two principles\n\nEach line is the verdict of the host's independent evaluator about one run you are given")
    assert "The evaluator answers about every\ndevelopment run by a fixed rule; no session has to ask." in new and "A run you are given that is\nnot listed has no verdict on record." in new
    rows = lambda text: [line for line in text.splitlines() if line.startswith("| ")]  # noqa: E731
    assert rows(old) == rows(new) == ["| run | principle | answer |", "| `r1` | 1 | met |", "| `r1` | 2 | violated |"]
    assert quality_feedback.answers_text((), by_rule=True).endswith("No verdict is on record for a run you are given.\n") and quality_feedback.answers_text(()).endswith("No answer is on record for a run you are given.\n")


def test_the_way_from_a_request_tells_the_item_what_ties_another_entry_to_it_and_every_choice_of_starts():
    scenes = {"near-one": {"kind": "case", "how": "the development start `d53` as it is", "start": "d53", "handed_as": "v02", "condition": "the two stand close", "saw": "they touch in the look", "establishes": "yes"},
              "far-one": {"kind": "control", "how": "the development start `d51` as it is", "start": "d51", "handed_as": "v01", "condition": "the two stand apart", "saw": "a hand's width between them", "establishes": "yes"}}
    selections = [{"n": 1, "session": "0105", "scenes": {"near-one": {"start": "d52", "saw": "one hides the other", "establishes": "inconclusive", "missing": "how near they stand"}, "far-one": {"start": "d51", "saw": "a hand's width between them", "establishes": "yes"}}},
                  {"n": 2, "session": "0106", "scenes": {"near-one": {"start": "d53", "saw": "they touch in the look", "establishes": "yes"}, "far-one": {"start": "d51", "saw": "a hand's width between them", "establishes": "yes"}}}]
    told = {"check": "ask-1", "about": "count_down", "item": "steady", "question": "does it wait long enough?", "explanations": ["it does", "it does not"], "would_change": "a run the copy loses", "made_at": "the first hand-over of the round",
            "connection": {"trace": ["r2", "r3"], "matters": "the entry calls it before it lets go.", "shows": [{"run": "r2", "ran": True}, {"run": "r3", "ran": False}]},
            "answer": {"session": "0105", "means": "paired_test", "decision": "trial", "state": "run", "why_not": None},
            "pair": {"status": "frozen", "native": ["far-one", "near-one"], "constructed": None, "differs": "how near", "why": "two layouts", "supports": "where it changes", "frozen": {"program": "0078", "library": "L0"}, "why_not": None, "scenes": scenes,
                     "selections": selections, "no_alternative": None}, "trials": None, "record": None, "runs": []}
    text = cycle_five.request_trace_text(told)
    assert "- The item you verify actively in this round: `steady`. The request is about another entry, `count_down`." in text
    assert "- What ties `count_down` to that item, in your words: the entry calls it before it lets go.\n- The runs you named as pointing to that entry: `r2`, `r3`." in text
    assert "- What the public record of each of those runs shows of that entry: `r2`: it ran; `r3`: it did not run." in text
    assert "### The starts the Proposer chose, in order" in text and "The question and the condition of each scene were stated with the first choice and stayed as they were. Nothing was moved." in text
    assert "| 1 | 0105 | the Proposer's `near-one` | `d52` | one hides the other | inconclusive | how near they stand |" in text and "| 2 | 0106 | the Proposer's `near-one` | `d53` | they touch in the look | yes | - |" in text
    about_the_item = cycle_five.request_trace_text({**told, "about": "steady", "connection": None, "pair": {**told["pair"], "selections": selections[1:]}})
    assert "- The item you verify actively in this round: `steady`. The request is about that item." in about_the_item and "What ties" not in about_the_item and "The starts the Proposer chose, in order" not in about_the_item
    none = cycle_five.request_trace_text({**told, "pair": {**told["pair"], "status": "unanswered", "frozen": None, "why_not": "no other start", "selections": [selections[0], {"n": 2, "session": "0106", "none": "no start shows it", "scenes": {}}],
                                                           "no_alternative": "no start shows it"}})
    assert "At the reselection the Proposer named no other start. Its reason: no start shows it" in none and "No run was made for this request." in none


# ----------------------------------------------------------------------------------- framework 0.43.3 (PROJECT.md D113)
def _reading(**more):
    told = {"route": "evaluator", "eligible_by": "r-before", "original": {"run": "r-p", "valid": True, "met": True}, "copy": {"run": "r-c", "valid": True, "met": True},
            "execution": {"state": "observed", "why": "1 tool call(s) of the run were made with it on the call stack"}}
    return cycle_five.matched_reading(**{**told, **more})


def test_a_replacement_is_preserved_only_from_an_eligible_start_with_both_matched_runs_met():
    assert cycle_five.READINGS == ("preserved", "lost", "undetermined", "not_tested") and cycle_five.EXECUTION == ("observed", "not_executed", "undetermined")
    told = _reading()
    assert (told["claim"], told["state"], told["eligible_by"], told["original"], told["copy"], told["original_met"], told["copy_met"], told["execution"]) == ("replacement", "preserved", "r-before", "r-p", "r-c", True, True, "observed")
    # The passing copy and what its record shows of the entry held fixed; the program as it is frozen failed, was not run beside it, or left no valid record.
    failed = _reading(original={"run": "r-p", "valid": True, "met": False})
    assert failed["state"] == "undetermined" and failed["copy_met"] is True and "holds no success that could be preserved" in failed["why"]
    absent = _reading(original=None)
    assert absent["state"] == "undetermined" and absent["original"] is None and "was not run beside the copy" in absent["why"]
    assert _reading(original={"run": "r-p", "valid": False, "met": None})["why"] == "the matched run of the program as it is frozen was not valid"
    assert _reading(eligible_by=None)["state"] == "undetermined" and "no earlier run on record" in _reading(eligible_by=None)["why"]
    assert _reading(copy=None)["state"] == "undetermined" and _reading(copy={"run": "r-c", "valid": False, "met": None})["execution"] is None
    # A copy that lost a run the program completed is a loss, whatever the record shows of the entry: the rule that calls for a repair reads it as it always did.
    lost = _reading(copy={"run": "r-c", "valid": True, "met": False})
    assert lost["state"] == "lost" and _reading(copy={"run": "r-c", "valid": True, "met": False}, execution={"state": "not_executed", "why": "the program that ran makes no call that leads to it"})["state"] == "lost"
    # The entry did not run in a copy that completed the task: nothing was replaced in that run. Where the record cannot show it, the replacement is read and the execution is told as undetermined beside it.
    silent = _reading(execution={"state": "not_executed", "why": "the program that ran makes no call that leads to it"})
    assert silent["state"] == "not_tested" and "nothing was replaced in that run" in silent["why"]
    pure = _reading(execution={"state": "undetermined", "why": "a function that calls no tool leaves no row of its own"})
    assert (pure["state"], pure["execution"], pure["execution_why"]) == ("preserved", "undetermined", "a function that calls no tool leaves no row of its own")
    # A scene of a request to the Proposer is read the same way and told as a challenge: it needs no eligible start, and it is no replacement.
    scene = _reading(route="proposer", eligible_by=None)
    assert (scene["claim"], scene["state"], scene["eligible_by"]) == ("challenge", "preserved", None)


def test_what_the_library_records_of_an_item_is_told_claim_by_claim_and_a_challenge_never_makes_a_replacement():
    start = lambda name, **more: {**_reading(**more), "start": name, "check": "hold-1"}  # noqa: E731
    assert cycle_five.EVIDENCE == ("replacement_preserved", "check_failed", "replacement_undetermined", "replacement_pending", "not_checked")
    passed = cycle_five.task_evidence([start("d51")])
    assert passed["status"] == "replacement_preserved" and passed["claims"]["replacement"]["state"] == "preserved" and passed["claims"]["a_copy_completed_the_task"] == {"met": ["r-c"], "of": ["r-c"]}
    failed = cycle_five.task_evidence([start("d51", original={"run": "r-p", "valid": True, "met": False})])
    absent = cycle_five.task_evidence([start("d51", original=None)])
    assert failed["status"] == absent["status"] == "replacement_undetermined" and failed["claims"]["execution_in_the_runs_of_a_copy"]["observed"] == ["r-c"]      # the copy and what its record shows are what they were
    scope = cycle_five.task_evidence([{**start("v01", route="proposer", eligible_by=None), "check": "ask-1"}], pending="no case of `t1` has a run on record of its program as it is frozen that completed the task with both principles met")
    assert scope["status"] == "replacement_pending" and scope["claims"]["replacement"]["preserved"] == [] and [item["start"] for item in scope["claims"]["challenge"]["preserved"]] == ["v01"]
    assert cycle_five.task_evidence([{**start("v01", route="proposer", eligible_by=None)}])["status"] == "not_checked"
    assert cycle_five.task_evidence([start("d51"), start("d53", copy={"run": "r-c2", "valid": True, "met": False})])["status"] == "check_failed"
    assert cycle_five.task_evidence([{**start("v01", route="proposer", eligible_by=None, copy={"run": "r-c", "valid": True, "met": False})}])["status"] == "check_failed"      # a loss in a scene of a challenge calls for the same answer as before
    # What a session that prepares a later task reads: each claim as what it is, with runs and starts counted and not named.
    entry = lambda evidence: {"name": "steady", "is": "a function", "file": "steady.py", "version": "abc", "since": "L1", "depends_on": [], "from": "close the drawer", "evidence": evidence}  # noqa: E731
    text = cycle_five.scope_text([entry({"close the drawer": {**passed, "relied": "yes", "confirmed": "undetermined"}})])
    assert text.startswith("# What the library holds, and the evidence for it\n") and "They are kept apart, and none\nof them stands for another:" in text
    assert '  - in the task "close the drawer":\n    - replacement: `preserved` from 1 start: from a start that task\'s own program had completed with both requirements met, that program and a copy of it that calls the entry were run side by side, and both completed the task with both requirements met.' in text
    assert "    - whether the entry ran in the 1 run of a copy: `observed` in 1 run (1 tool call(s) of the run were made with it on the call stack)." not in text      # a ground is told for what is not observed
    assert "    - whether the entry ran in the 1 run of a copy: `observed` in 1 run." in text
    assert "    - the copy completed the task with both requirements met in 1 of 1 run; that is what the copy did by itself, whatever that task's own program did beside it." in text
    assert "    - as the session that maintains the library read those records: the caller acted on what the entry returned: `yes`; an effect of it was confirmed independently of the program's own check: `undetermined`." in text
    assert "r-c" not in text and "r-p" not in text and "d51" not in text and "verified" not in text
    told = cycle_five.scope_text([entry({"close the drawer": failed})])
    assert "    - replacement: `undetermined` from 1 start: in the matched run that task's own program did not complete the task with both requirements met, so that run holds no success that could be preserved." in told      # in the words of the file a session that prepares a task reads
    assert "`preserved`" not in told.split("- `steady`")[1]
    told = cycle_five.scope_text([entry({"close the drawer": scope})])
    assert "    - replacement: `pending`: that task has no start that its own program completed with both requirements met, so no replacement check was made in it." in told and "t1" not in told and "principles" not in told.split("- `steady`")[1]
    assert ("    - a challenge chosen to test where the entry holds, 1 scene: from each, that task's program and the copy adapted to the entry were run side by side; both completed the task with both requirements met in 1. "
            "It says what happened in those scenes, and is no replacement check.") in told
    assert "replacement: `pending`: no case of `t1` has a run on record of its program as it is frozen that completed the task with both principles met; no replacement check was made in that task." in cycle_five.claims_lines(scope, names=True)      # the role that maintains the library reads the host's own words
    # The role that maintains the library is told the same claims with the runs and the starts named.
    lines = cycle_five.claims_lines({**passed, "relied": "yes"}, names=True)
    assert lines[0].startswith("replacement: `preserved` from 1 start (`d51`: the program's run `r-p`, the copy's run `r-c`):") and "(`r-c`)" in lines[1]
    frontier = cycle_four.frontier_text({"t1-c1": {"name": "steady-hold", "kind": "operation", "task": "t1", "session": "0104", "proposed_with_library": "L0", "callable": "steady",
                                                   "prediction": {"when_needed": "w", "responsibility": "r", "caller_decides": "c", "records": []}, "evidence": {"t1": {**passed, "version": "abcdef", "by": "a copy", "outcome": "supported"}}}}, languages={"t1": "close the drawer"})
    assert "- evidence in `t1` (version `abcdef`), by a copy; the outcome its session stated: supported:\n  - replacement: `preserved` from 1 start (`d51`:" in frontier
    # Evidence recorded by the rule of an earlier version is told in that version's words, and as such; an empty library and an entry no run checked say so.
    old = cycle_five.scope_text([entry({"close the drawer": {"status": "verified", "starts": ["d51"]}}), {**entry({}), "name": "other"}])
    assert "recorded by the rule of an earlier version of the harness, which told these things as one: verified: a copy of that task's program adapted to it completed the task" in old and "  - no run was made to check it in any task." in old
    assert "The library holds no function and no skill yet." in cycle_five.scope_text([]) and cycle_four.scope_text([]) != cycle_five.scope_text([])
    record = cycle_five.record()
    assert record["readings_of_a_matched_start"] == list(cycle_five.READINGS) and {"library_scope_head", "attribution_file"} <= set(record["texts_sha256"]) and "only from an eligible start" in record["replacement_claim"]


def test_the_attribution_file_tells_what_the_record_shows_of_the_entry_in_three_values_and_why():
    side = lambda run: {"run": run, "valid": True, "signs": []}  # noqa: E731
    row = lambda start, reading, check="pure-1": {"check": check, "task": "t1", "start": start, "original": side("r-p"), "copy": side("r-c"), "attribution": "none", "reading": reading}  # noqa: E731
    pure = _reading(execution={"state": "undetermined", "why": "the program that ran calls it, and no tool call of the run was made with it on the call stack: a function that calls no tool leaves no row of its own"})
    silent = _reading(execution={"state": "not_executed", "why": "the program that ran makes no call that leads to it"})
    text = cycle_five.attribution_text([row("d51", _reading()), row("d52", pure), row("d53", silent), row("v01", _reading(route="proposer", eligible_by=None), "ask-1")])
    assert "| the entry in the copy's run | replacement |" in text and "the entry ran" not in text
    assert "| `pure-1` | t1 | `d51` | `r-p` | none | `r-c` | none | `none` | observed | preserved |" in text
    assert "| `pure-1` | t1 | `d52` | `r-p` | none | `r-c` | none | `none` | undetermined | preserved |" in text      # no tool call shows it: undetermined, and not `no`
    assert "| `pure-1` | t1 | `d53` | `r-p` | none | `r-c` | none | `none` | not executed | not tested |" in text
    assert "| `ask-1` | t1 | `v01` | `r-p` | none | `r-c` | none | `none` | observed | preserved (in the challenge) |" in text
    assert "- `pure-1`, t1, `d52`: the entry in the copy's run is `undetermined`: the program that ran calls it, and no tool call of the run was made with it on the call stack: a function that calls no tool leaves no row of its own." in text
    assert "- `pure-1`, t1, `d53`: the entry in the copy's run is `not executed`: the program that ran makes no call that leads to it; the reading is `not tested`:" in text
    # Framework 0.44.0: the three words are told by what the host's record of the run's calls shows; a missed call in the source is no ground.
    assert "`not executed`: the host watched the whole run and recorded no entry into it" in text and "`undetermined`: a run made before\nthe host kept its record of calls shows nothing either way of a function that calls no tool." in text
    assert "the program that ran makes no call that leads to it, or it is an entry" not in text and "it says what happened in that scene and is no replacement\ncheck" in text
    # A row that 0.43.2 recorded is told as it was recorded.
    legacy = cycle_five.attribution_text([{"check": "hold-1", "task": "t1", "start": "d51", "original": side("r-p"), "copy": side("r-c"), "attribution": "none", "entry_ran_in_the_copy": True, "success_kept": None}])
    assert "| `hold-1` | t1 | `d51` | `r-p` | none | `r-c` | none | `none` | yes | - |" in legacy and "Why a reading is what it is" not in legacy
    # What a named record shows of an entry, in the trace of a request.
    assert cycle_five.shows_words({"run": "r2", "state": "undetermined", "why": "a function that calls no tool leaves no row of its own"}) == "undetermined (a function that calls no tool leaves no row of its own)"
    assert cycle_five.shows_words({"run": "r2", "state": "not_executed", "why": "the program that ran makes no call that leads to it"}) == "it did not run (the program that ran makes no call that leads to it)"
    assert cycle_five.shows_words({"run": "r2", "state": "observed", "why": "2 tool call(s) of the run were made with it on the call stack"}).startswith("it ran (2 tool call(s)")
    assert cycle_five.shows_words({"run": "r9", "state": None, "why": "no valid run"}) == "no valid run is on record under that name"


def test_the_curators_text_says_what_the_library_records_as_a_replacement_and_the_original_file_traces_a_failure_to_its_retest():
    text = cycle_five.curator_text(_curator(), {"request_left": True})
    assert "4. **Evidence.** The host, not you, records for each entry what the runs show of it in each task, claim by claim, and\n   tells the claims apart." in text and "`verified` when a\n   copy of that task's part" not in text
    assert "`pending` where the task has no eligible case." in text and "what the scenes of your request to the Proposer showed, as a challenge" in text
    assert cycle_five.actor_runs_text("it was frozen, and has since run\n" + cycle_five.ACTOR_RUNS_OLD.format(runs=3), runs=3, twice=1).endswith(
        "from 2 development starts, with more than one run from 1 of them (`feedback.md` says which run is which). What\nthose 3 runs left is below. The runs that count start from other starts, and at some of them things may stand where\nthey stood in none of those 2.")
    # Framework 0.44.0: a start may have more than two runs, when more than one failure from it called for the revision.
    assert "from 2 development starts, with more than one run from 1 of them" in cycle_five.actor_runs_text("has since run\n" + cycle_five.ACTOR_RUNS_OLD.format(runs=4), runs=4, twice=1, starts=2)
    assert cycle_five.ACTOR_AGAIN.format(of="d53-0078") == "This run called for this revision as well: a further run of the same code from the same start as d53-0078."
    assert cycle_five.actor_runs_text("unchanged", runs=3, twice=0) == "unchanged" and cycle_five.ACTOR_BESIDE.format(of="d53-0078") == "An earlier run of the same code from the same start as d53-0078, kept beside it for comparison."
    assert "The library records a replacement as\n  `preserved` in a task from such a pair alone: an eligible case, and in the two runs of the check both the\n  program as it is and the copy completing the task with both principles met." in text
    assert "or is not run beside the copy (`with_published`: false), the record says\n  `undetermined`; where the entry did not run in the copy, `not tested`." in text
    assert "none of them counts as a replacement that preserved the task." in text
    assert "with what that program takes from the library as the library holds it now" in cycle_five.CASES_NEW.replace("\n  ", " ")
    told = lambda run, ok: {"run": run, "completed": ok, "quality": {"1": "met" if ok else "violated", "2": "met"}, "signs": [] if ok else ["task_not_completed"]}  # noqa: E731
    found = [{"task": "t1", "start": "d53", "run": "p-a-hold-t1-d53-p", "program": "0078", "library": "p-L0", "signs": ["task_not_completed"], "completed_before": "p-d53-0078",
              "revision": {"session": "0080", "library": "p-L0", "kept": True, "why": "The revision shows no sign from any of these starts.",
                           "given": [{"run": "p-a-hold-t1-d53-p", "name": "d53-0078", "called": True}, {"run": "p-d53-0078", "name": "d53-0078-before", "beside": True}]},
              "sides": [{"start": "d53", "failed_before": True, "called_the_revision": True, "before": told("p-a-hold-t1-d53-p", False), "after": told("p-d53-0080", True), "completed_before": told("p-d53-0078", True)},
                        {"start": "d51", "failed_before": False, "before": told("p-d51-0078", True), "after": told("p-d51-0080", True)}]}]
    text = cycle_five.original_text(found)
    assert "- The same program had completed the task with both principles met from this start before, in the run `p-d53-0078`. Both runs stay on record; the run that failed is the one read here." in text
    assert ("- What the Actor's session was handed: `p-a-hold-t1-d53-p` as `d53-0078` (the run that called for the revision); "
            "`p-d53-0078` as `d53-0078-before` (an earlier run of the same program from the same start, kept beside it for comparison).") in text
    assert "| `d53` (failing) | `p-a-hold-t1-d53-p` | no | violated | met | `p-d53-0080` | yes | met | met |" in text
    assert "From `d53` the version before has two runs on record: the run that failed, in the table, and the earlier run `p-d53-0078` (completed: yes; principle 1: met; principle 2: met)." in text


def test_the_history_tells_a_paired_test_with_every_choice_of_its_starts_and_the_starts_that_ran():
    said = {"far": {"saw": "a hand's width between them", "establishes": "yes"}, "near": {"saw": "one hides the other", "establishes": "inconclusive", "missing": "how near they stand"}}
    log = [
        {"step": "trigger", "session": "0101", "trigger": "review_after_success"},
        {"step": "pair_recorded", "chosen_by": "proposer:0101", "pair": "pair-0101", "for_check": None, "question": "does it hold close by?", "native": ["far", "near"], "constructed": None, "kinds": {"far": "control", "near": "case"},
         "starts": {"far": "d52", "near": "d53"}, "condition": {"far": "apart", "near": "close"}, "observed": said},
        {"step": "proposal_refused", "session": "0102", "pair": "pair-0101", "refusals": ["`starts` keeps `d53`"]},
        {"step": "pair_reselected", "chosen_by": "proposer:0103", "pair": "pair-0101", "starts_before": {"far": "d52", "near": "d53"}, "starts": {"far": "d52", "near": "d54"}, "kept": ["far"], "replaced": ["near"],
         "observed": {"near": {"saw": "they touch", "establishes": "yes"}}},
        {"step": "proposal_accepted", "chosen_by": "proposer:0101", "decision": "trial", "question": "does it hold close by?", "for_check": None, "trials": {"far": "d01", "near": "d02"}, "kinds": {"d01": "control", "d02": "case"}},
        {"step": "pair_frozen", "pair": "pair-0101", "scenes": {"far": {"kind": "control", "native": True, "start": "d52", "handed_as": "d01"}, "near": {"kind": "case", "native": True, "start": "d54", "handed_as": "d02"}}},
        {"step": "trial_run", "chosen_by": "proposer:0101", "run": "p-d02-0078", "handed_on_as": "d02", "kind": "case"},
    ]
    trials = {"d01": {"start": "d52", "operations": [], "scene": None, "words": "a development start of the benchmark, as it is"}, "d02": {"start": "d54", "operations": [], "scene": None, "words": "a development start of the benchmark, as it is"}}
    runs = {"p-d02-0078": {"task": "t1", "session": "0078", "package": "p-L0", "case": "d02", "handed_case": "d02", "kind": "trial", "valid": True, "scene": "a development start of the benchmark, as it is"}}
    cycle = {"tag": "p", "task": "t1", "log": log, "runs": runs, "trials": trials, "proposals": {"0101": {"question": "does it hold close by?"}, "0103": {"starts": {}}}, "curations": {}, "questions": {}}
    facts = {"p-d02-0078": {"completed": True, "contradicted": False}}
    told = history.text(history.collect([cycle], facts=facts, selections=True), tasks={"t1": "close the drawer"})
    assert "| `p-d02-0078` | a trial of the Proposer (case) | `d02`: the development start `d54` of the benchmark, as it is |" in told      # which registered start the run began from
    assert "- A paired test of two development starts as they are; nothing was placed." in told
    assert ("  - choice 1 (session 0101): `far` (control) from `d52`: it said the look establishes its condition: `yes`; `near` (case) from `d53`: it said the look establishes its condition: `inconclusive`; "
            "what it said is missing: how near they stand.") in told
    assert "  - choice 2 (session 0103, the one reselection): `far` (control) kept at `d52`; `near` (case) from `d54`: it said the look establishes its condition: `yes`. Its hand-over in full: `history/proposals/p-0103.json`." in told
    assert "- Frozen with its labels before any run: `far` (control) runs from `d52` as it is, as trial `d01`; `near` (case) runs from `d54` as it is, as trial `d02`." in told
    assert "- Trial `d02` (case), the proposal's `near`, the development start `d54` of the benchmark, as it is: run as `p-d02-0078`." in told
    assert "- Its proposal in full: `history/proposals/0101.json`. It names the starts of its first choice; the starts that ran are the ones frozen, above." in told
    assert "session 0102" in told and "### The Proposer, session 0102" not in told      # the refused hand-over of the reselection is told with its pair, and is no proposal of its own
    # Without it, for a cycle of an earlier version and for the session that chooses the next task, the history is what it was.
    plain = history.text(history.collect([cycle], facts=facts), tasks={"t1": "close the drawer"})
    assert "| `p-d02-0078` | a trial of the Proposer (case) | `d02`: a development start of the benchmark, as it is |" in plain and "choice 1" not in plain and "Frozen with its labels" not in plain
    assert "- Trial `d02` (case), a development start of the benchmark, as it is: run as `p-d02-0078`." in plain and "### The Proposer, session 0102" in plain
    # A trial the Proposer designed for a check of the Curator ran as runs of that check, and is told so.
    asked = [{"step": "candidate", "chosen_by": "curator:0104", "decision": "template", "summary": "s", "package": "p-c1", "entries": [], "adaptations": [], "checks": ["ask-1"]},
             {"step": "proposal_accepted", "chosen_by": "proposer:0105", "decision": "trial", "question": "q", "for_check": "ask-1", "trials": {"near": "v01"}, "kinds": {"v01": "case"}},
             {"step": "check_run", "check": "ask-1", "run": "p-ask-1-t1-v01-p", "case": "v01"}, {"step": "check_run", "check": "ask-1", "run": "p-ask-1-t1-v01-c", "case": "v01"}]
    other = {"tag": "p", "task": "t1", "log": asked, "runs": {}, "trials": {"v01": {"start": "d54", "operations": [], "scene": None, "words": "w"}}, "proposals": {}, "curations": {"0104": {"checks": [{"id": "ask-1", "skill": "steady", "route": "proposer"}]}}, "questions": {}}
    assert "- Trial `v01` (case), the proposal's `near`, the development start `d54` of the benchmark, as it is: run as `p-ask-1-t1-v01-p`, `p-ask-1-t1-v01-c`." in history.text(history.collect([other], facts={}, selections=True), tasks={"t1": "x"})
    assert "- Trial `v01` (case), w: not run." in history.text(history.collect([other], facts={}), tasks={"t1": "x"})


# ----------------------------------------------------------------------------------- framework 0.44.0 (PROJECT.md D114)
def _evidence(use, *, entries=None):
    readings = [{**cycle_five.matched_reading(route="evaluator", eligible_by="r-first", original={"run": "r-p", "valid": True, "met": True}, copy={"run": "r-c", "valid": True, "met": True, "session": "0084"},
                                              execution={"state": "observed", "why": "the host recorded 1 entry into its code in the package", "entries": 1 if entries is None else entries}), "start": "d51", "check": "hold-1"}]
    return {**cycle_five.task_evidence(readings), "use": use}


def test_three_findings_are_kept_apart_and_a_reading_of_a_caller_is_told_with_the_copy_it_was_made_of():
    reading = {"relied": "yes", "relied_why": "the copy goes on only when the returned count is above zero", "confirmed": "undetermined", "confirmed_why": "the evaluator speaks of the whole episode",
               "copy": "0084", "run": "r-c", "start": "d51", "implementation": "a" * 64, "session": "0085",
               "of_the_caller_whose_runs_are_told": True, "of_the_code_whose_runs_are_told": True, "of_the_copy_whose_runs_are_told": True}
    told = {**_evidence([reading]), "version": "a" * 64, "callers": ["0084"]}
    assert told["claims"]["execution_entries"] == {"r-c": 1} and told["claims"]["copies"] == {"r-c": "0084"}
    lines = cycle_five.claims_lines(told, names=False)
    # Whether it ran is the host's record; what part its return had and whether an independent observation supports it are two readings.
    assert "whether the entry ran in the 1 run of a copy: `observed` in 1 run; the host recorded 1 entry into its code in 1 run." in lines
    # Framework 0.45.0: a reading names the caller, the code of the entry and the run it was made of, also for a session that prepares a task.
    assert ("whether a decision of the caller depended on what the entry returned, read of the copy of session 0084, with version `aaaaaaaaaaaa` of the entry's code, in one run of it, "
            "which are the copy and the code the runs told above are of: `yes`, as the session that maintains the library read the code of that copy and the path of that run. "
            "Which decision, and what part the returned value had in it, in that session's words: the copy goes on only when the returned count is above zero.") in lines
    assert ("whether an observation independent of the program's own check supports what the entry judged or brought about, read in that same run: `undetermined`, as that session read the records. "
            "Its reason: the evaluator speaks of the whole episode.") in lines
    assert not any("as the session that maintains the library read those records" in line for line in lines)      # the one line of 0.43.3
    assert not any("r-c" in line or "d51" in line for line in lines if "depended" in line)      # a session that prepares a task is told neither the host's name of the run nor its start
    named = cycle_five.claims_lines(told, names=True)
    assert any("in its run from `d51` (`r-c`); read in session 0085," in line for line in named)
    # A copy that was adapted anew after the reading: the reading stays with the copy that was read, and nothing is said of the later copy's caller.
    earlier = {**_evidence([{**reading, "copy": "0083", "run": "r-old", "of_the_caller_whose_runs_are_told": False, "of_the_copy_whose_runs_are_told": False}]), "version": "a" * 64, "callers": ["0084"]}
    lines = cycle_five.claims_lines(earlier, names=False)
    assert any(line.startswith("whether a decision of the caller depended on what the entry returned, read of the copy of session 0083, with version `aaaaaaaaaaaa` of the entry's code, in one run of it: `yes`")
               and "It is a reading of what ran then: that copy was adapted anew after this reading, and the runs told above are of the copy that replaced it." in line for line in lines)
    assert any(line.startswith("whether an observation independent of the program's own check supports what the entry judged or brought about, read in that same run: `undetermined`.") for line in lines)
    assert ("of what the runs told above are of (the copy of session 0084 with version `aaaaaaaaaaaa` of the entry's code) no reading of the caller was made: for it, whether a decision depends on what the entry returns and "
            "whether an independent observation supports what the entry judged are both `undetermined`. What those runs establish is told above: whether the entry ran in them, and whether they completed the task.") in lines
    assert any("in its run from `d51` (`r-old`); read in session 0085" in line for line in cycle_five.claims_lines(earlier, names=True))
    # No reading at all, and evidence recorded before readings were kept with their copies.
    assert any(line.startswith("no reading of the caller was made in that task") for line in cycle_five.claims_lines(_evidence([]), names=False))
    old = {**cycle_five.task_evidence([]), "relied": "yes", "confirmed": "undetermined"}
    assert cycle_five.claims_lines(old, names=False)[-1] == "as the session that maintains the library read those records: the caller acted on what the entry returned: `yes`; an effect of it was confirmed independently of the program's own check: `undetermined`."
    # A reading as 0.44.0 recorded it (the copy alone, no version of the code) is still told with its copy.
    before = cycle_five.claims_lines(_evidence([{key: value for key, value in reading.items() if key not in ("implementation", "start", "of_the_caller_whose_runs_are_told", "of_the_code_whose_runs_are_told")} | {"of_the_copy_whose_runs_are_told": False}]), names=False)
    assert any("read of the copy of session 0084, with the entry's code as it was then, in one run of it: `yes`" in line and "that copy was adapted anew after this reading" in line for line in before)
    scope = cycle_five.scope_text([{"name": "steady", "is": "a function", "file": "steady.py", "version": "aa", "since": "L1", "depends_on": [], "from": "close the drawer", "evidence": {"close the drawer": {"status": told["status"], "starts": ["d51"], **told}}}])
    assert "- whether a decision of the caller depended on what the entry returned, and what part the returned value had in it: read by\n  the session that maintains the library from the code of one copy and the path of one run." in scope
    assert "A reading belongs to the caller, the version of the entry's code and\n  the run it was made of: the line names the copy and the version, and says whether they are the ones the runs told are of." in scope
    assert "This can be\n  `undetermined` while the two before it are clear. Whether a run completed the task is a separate thing again." in scope
    assert "`observed` (the host recorded an entry into its code, or a step of it)" in scope and "`principle" not in scope


def test_a_reading_made_before_the_code_of_the_entry_was_revised_stays_a_reading_of_that_code():
    # Framework 0.45.0 (PROJECT.md D115): the caller is the same copy, and the code of the entry was revised after the reading: the reading is told with
    # the version it was made with, and of the version the library holds the two things a reading states are undetermined.
    reading = {"relied": "yes", "relied_why": "the stand-in words of a session", "confirmed": "undetermined", "confirmed_why": "the evaluator speaks of the whole episode", "copy": "0084", "run": "r-c", "start": "d53",
               "implementation": "a" * 64, "session": "0085", "of_the_caller_whose_runs_are_told": True, "of_the_code_whose_runs_are_told": False, "of_the_copy_whose_runs_are_told": False}
    told = {**_evidence([reading]), "version": "b" * 64, "callers": ["0084"]}
    lines = cycle_five.claims_lines(told, names=False)
    first = next(line for line in lines if line.startswith("whether a decision of the caller depended"))
    assert "read of the copy of session 0084, with version `aaaaaaaaaaaa` of the entry's code, in one run of it: `yes`" in first
    named = next(line for line in cycle_five.claims_lines(told, names=True) if line.startswith("whether a decision of the caller depended"))
    assert "in its run from `d53` (`r-c`); read in session 0085: `yes`" in named      # the role that maintains the library is told the run by its ID and its start
    assert "It is a reading of what ran then: the code of the entry was revised after this reading: the library holds version `bbbbbbbbbbbb`, and the runs told above are of that version." in first
    assert "that copy was adapted anew" not in first and "which are the copy and the code the runs told above are of" not in first
    assert ("of what the runs told above are of (the copy of session 0084 with version `bbbbbbbbbbbb` of the entry's code) no reading of the caller was made: for it, whether a decision depends on what the entry returns and "
            "whether an independent observation supports what the entry judged are both `undetermined`. What those runs establish is told above: whether the entry ran in them, and whether they completed the task.") in lines
    # Both changed: the copy was adapted anew and the code was revised.
    both = {**_evidence([{**reading, "copy": "0083", "of_the_caller_whose_runs_are_told": False}]), "version": "b" * 64, "callers": ["0084"]}
    first = next(line for line in cycle_five.claims_lines(both, names=False) if line.startswith("whether a decision of the caller depended"))
    assert "the code of the entry was revised after this reading" in first and "that copy was adapted anew after this reading" in first
    # The words that name where a run comes from, for the role that maintains the library.
    copy = {"run": "r-c", "task": "t1", "start": "d51", "made_for": "the check `hold-1` of the Curator about `steady`", "program": "0084", "program_is": "copy", "adapted_to": "p-c1", "copied_from": "0081", "library": "p-c1", "library_version": None}
    assert cycle_five.program_words(copy) == "a copy of the program of `t1` that a session adapted to the candidate `p-c1` (session 0084, copied from the program of session 0081)"
    assert cycle_five.origin_words(copy) == ("`r-c` (a copy of the program of `t1` that a session adapted to the candidate `p-c1` (session 0084, copied from the program of session 0081), with the candidate `p-c1`, "
                                             "which was not released as it was, from `d51`; made as the check `hold-1` of the Curator about `steady`)")
    own = {"run": "r-o", "task": "t2", "start": "d54", "made_for": "the ordinary start the host drew (no role chose it)", "program": "0090", "program_is": "program", "library": "p-c1", "library_version": "L1"}
    assert cycle_five.origin_words(own) == "`r-o` (the program of `t2` (session 0090), with the library at L1, from `d54`; made as the ordinary start the host drew (no role chose it))"


def test_a_return_reads_the_entry_as_three_things_and_names_the_run_of_the_copy():
    text = cycle_five.curator_text(_curator(), {"request_left": True})
    assert cycle_five.READINGS_OLD.format(outcomes=list(cycle_four.OUTCOMES), readings=list(cycle_four.READINGS)) in _curator()      # what the fourth version says there
    assert "Three things are kept apart,\nand each is stated for what the records support:" in text and "whether the code of the copy relied on what the item returned or commanded" not in text
    assert "- Whether the entry ran is the host's to record and not yours to say: `shared_calls.md` lists every entry into its code in" in text
    assert '`"run"` (a run of that copy that came back)' in text and "That an entry ran and returned a value does not by itself show that anything depended\n  on it." in text
    assert "and no such observation is on record, this alone is\n  `undetermined`." in text and "Whether a run completed the task with both principles met is a further thing, and is recorded apart." in text
    assert "When the\ncode of the entry is revised afterwards, or a copy is adapted anew, your reading stays a reading of what ran then" in text
    assert text.index(cycle_five.CALLS_LINE) < text.index("- `invocations.md`:") and "what `shared_calls.md` shows of the\n  entry in the copy's run" in text
    assert "`observed` when the host recorded an entry into its\n   code, `not executed` when it watched the whole run and recorded none" in text
    # The text names no example of what a caller may do with a returned value: it asks which decision it is and what part the value had.
    assert "for instance" not in cycle_five.READINGS_NEW and "for example" not in cycle_five.READINGS_NEW and "e.g." not in cycle_five.READINGS_NEW
    back = {"consolidation": [{"task": "t1", "relied": "yes", "run": "r-c"}, {"task": "t2", "relied": "no", "run": "r-x"}, {"task": "t3"}]}
    assert cycle_five.reading_run_refusals(back, {"t1": ["r-c", "r-d"], "t2": ["r-e"], "t3": []}) == ["`consolidation` of `t2`: `run` names the run of that copy your reading of its caller is made in, one of ['r-e']"]
    assert cycle_five.reading_run_refusals({}, {"t1": ["r-c"]}) == []      # that a task is missing is told by the check of the form


def test_a_session_opened_for_the_one_retest_of_an_open_question_is_told_that_no_question_is_left():
    told = {"number": 3, "questions": 2, "open": [{"name": "q2", "question": "Q?", "run": "r1"}], "retries": 1}
    text = cycle_five.proposer_text(_proposer(), {**told, "retest_only": True}, operations=OPERATIONS)
    assert "For this task you may pursue at most 2 distinct question(s), one proposal for each, and you have asked them.\nOne of them is still open (below)." in text
    assert "uses no question, or propose to stop; a proposal of another question is not taken." in text and "this is question 3" not in text
    assert '- `q2`: "Q?" (the run `r1`)' in text and '`"retests": its name`' in text
    assert "this is question 3" in cycle_five.proposer_text(_proposer(), told, operations=OPERATIONS)      # without it the sentence is what it was


def test_two_failures_of_one_program_from_one_start_each_have_a_section_and_one_retest_serves_both():
    told = lambda run, ok: {"run": run, "completed": ok, "quality": {"1": "met" if ok else "violated", "2": "met"}, "signs": [] if ok else ["task_not_completed"]}  # noqa: E731

    def entry(run: str, check: str, name: str, other: str, other_name: str) -> dict:
        return {"task": "t1", "start": "d53", "check": check, "run": run, "program": "0078", "library": "p-L0", "signs": ["task_not_completed"], "completed_before": "p-d53-0078",
                "revision": {"session": "0080", "library": "p-L0", "kept": True, "why": "The revision shows no sign from any of these starts.",
                             "given": [{"run": run, "name": name, "called": True}, {"run": other, "name": other_name, "called": True, "another_failure_from_this_start": True}, {"run": "p-d53-0078", "name": "d53-0078-before", "beside": True}]},
                "sides": [{"start": "d53", "failed_before": True, "called_the_revision": True, "before": told(run, False), "after": told("p-d53-0080", True), "completed_before": told("p-d53-0078", True),
                           "failures_from_this_start": ["p-a-hold-t1-d53-p", "p-b-hold-t1-d53-p"], "one_retest_serves_them": True}]}

    text = cycle_five.original_text([entry("p-a-hold-t1-d53-p", "a-hold", "d53-0078", "p-b-hold-t1-d53-p", "d53-0078-2"), entry("p-b-hold-t1-d53-p", "b-hold", "d53-0078-2", "p-a-hold-t1-d53-p", "d53-0078")])
    assert "## Task `t1`, start `d53`, check `a-hold`" in text and "## Task `t1`, start `d53`, check `b-hold`" in text
    first, second = text.split("## Task `t1`, start `d53`, check `b-hold`")
    # Each counterexample is read with its own failing run, and the one run of the revision from the start is the retest for both.
    assert "| `d53` (failing) | `p-a-hold-t1-d53-p` | no |" in first and "| `d53` (failing) | `p-b-hold-t1-d53-p` | no |" in second and first.count("`p-d53-0080`") == second.count("`p-d53-0080`") == 1
    assert "`p-b-hold-t1-d53-p` as `d53-0078-2` (another failure of the same program from the same start, which called for the revision as well; it has a section of its own)" in first
    assert ("From `d53` the version before has three runs on record: the run that failed, in the table; the run `p-b-hold-t1-d53-p`, which failed from it in another check of yours and called for the revision as well "
            "(its own section above or below); the earlier run `p-d53-0078` (completed: yes; principle 1: met; principle 2: met). The one run of the revision from this start, in the table, is the retest for each of these failures.") in first
    one = cycle_five.original_text([{**entry("p-a-hold-t1-d53-p", "a-hold", "d53-0078", "x", "y"), "sides": []}])
    assert "## Task `t1`, start `d53`\n" in one      # one failure from a start: the heading is what it was


def test_the_history_tells_what_a_revision_did_in_the_scenes_of_a_pair_for_its_own_version():
    log = [
        {"step": "trigger", "session": "0101", "trigger": "contradicted_prediction"},
        {"step": "pair_recorded", "chosen_by": "proposer:0101", "pair": "pair-0101", "for_check": None, "question": "does it hold close by?", "native": ["far", "near"], "constructed": None, "kinds": {"far": "control", "near": "case"},
         "starts": {"far": "d52", "near": "d53"}, "condition": {"far": "apart", "near": "close"}, "observed": {}},
        {"step": "proposal_accepted", "chosen_by": "proposer:0101", "decision": "trial", "question": "does it hold close by?", "for_check": None, "trials": {"far": "d01", "near": "d02"}, "kinds": {"d01": "control", "d02": "case"}},
        {"step": "pair_frozen", "pair": "pair-0101", "scenes": {"far": {"kind": "control", "native": True, "start": "d52", "handed_as": "d01"}, "near": {"kind": "case", "native": True, "start": "d53", "handed_as": "d02"}}},
        {"step": "pair_revised_read", "pair": "pair-0101", "program": "0102", "the_pair_was_frozen_with": "0078", "runs_of_the_revision": {"far": "p-d01-0102", "near": "p-d02-0102"}, "kinds": {"far": "control", "near": "case"},
         "runs_of_the_pair": {"far": "p-d01-0078", "near": "p-d02-0078"}, "comparison": "read", "lacking": None},
        {"step": "pair_revised_read", "pair": "pair-0101", "program": "0103", "the_pair_was_frozen_with": "0078", "runs_of_the_revision": {"far": None, "near": "p-d02-0103"}, "kinds": {"far": "control", "near": "case"},
         "runs_of_the_pair": {"far": "p-d01-0078", "near": "p-d02-0078"}, "comparison": "unanswered", "lacking": ["far"]},
        # Framework 0.45.0: a retest of the same revision from the same scene, made under that start's own name, read as the revised control.
        {"step": "pair_revised_read", "pair": "pair-0101", "program": "0104", "library": "p-L0", "the_pair_was_frozen_with": "0078", "runs_of_the_revision": {"far": "p-d52-0104", "near": "p-d02-0104"}, "kinds": {"far": "control", "near": "case"},
         "runs_of_the_pair": {"far": "p-d01-0078", "near": "p-d02-0078"}, "comparison": "read", "lacking": None,
         "cited": {"far": {"run": "p-d52-0104", "its_name": "d52", "as": "the revised control", "matches": {"program": "0104", "library": "p-L0", "scene": ["t1", "start", "d52"]}}}},
    ]
    cycle = {"tag": "p", "task": "t1", "log": log, "runs": {}, "trials": {}, "proposals": {"0101": {"question": "does it hold close by?"}}, "curations": {}, "questions": {}}
    told = history.text(history.collect([cycle], facts={}, selections=True), tasks={"t1": "close the drawer"})
    assert "- The two runs of this pair are of the program of session 0078: `far` (control): `p-d01-0078`; `near` (case): `p-d02-0078`." in told
    assert ("- After that program was revised (session 0102), the revision was run from the scene of `far` (control) as `p-d01-0102` and from the scene of `near` (case) as `p-d02-0102`. "
            "Each of these is a retest of that revision: it shows what the revision did in that scene, and stays what it is.") in told
    assert "  Both scenes are the ones the pair was frozen with, so for the revision the two retests may be read side by side as its challenge and its control. No run was made for that." in told
    assert "- After that program was revised (session 0103), the revision was run from the scene of `near` (case) as `p-d02-0103`. It is a retest of that revision" in told
    assert ("  No valid run of the revision is on record from the scene of `far` (control), under the pair's name for it or under another: the run of the pair from it is of the version before, so for the revision the comparison is "
            "`unanswered`. What the revision did in the other scene is told above, on its own. No run was made to complete the pair.") in told
    assert ("  No valid run of the revision is on record under the pair's name for the scene of `far` (control). The revision's retest `p-d52-0104`, made under the name `d52`, began from that same scene with the same frozen program "
            "(session 0104) and the same library: it is read as the revised control under its own ID. It stays the Actor's retest of its revision, was made once, and uses or restores no question, retest or trial of the Proposer.") in told
    assert "After that program was revised" not in history.text(history.collect([cycle], facts={}), tasks={"t1": "close the drawer"})      # the history of an earlier version is what it was


def test_the_adapting_actor_is_given_the_outcome_and_both_verdicts_on_record_for_each_run_and_a_missing_one_is_unassessed():
    runs = [{"run": "d53-0078", "completed": True, "answers": {1: "met"}}, {"run": "d51-0078", "completed": False, "answers": {"1": "violated", "2": "undetermined"}}]
    text = quality_feedback.adapter_text(runs)
    assert text.splitlines()[0] == quality_feedback.BY_RULE_HEADING[0] and "`unassessed`: no verdict is on record\nfor that run and that principle." in text
    assert "Each run is a run of the program you are given in `previous/`, as it was frozen." in text and "nothing of it is told beyond the word" in text
    assert text.splitlines()[-3:] == ["|---|---|---|---|", "| `d51-0078` | not completed | violated | undetermined |", "| `d53-0078` | completed | met | unassessed |"]
    assert "No run is given." in quality_feedback.adapter_text([]) and quality_feedback.UNASSESSED not in quality_feedback.ANSWERS


# ----------------------------------------------------------------------------------- framework 0.45.0 (PROJECT.md D115)
def test_an_actor_that_repairs_or_adapts_is_told_of_the_record_of_its_runs_calls_and_that_a_program_is_told_nothing_of_it():
    bullet = cycle_five.actor_calls(evidence=EVIDENCE_DIR)
    assert bullet.startswith("- `shared_calls.md`: for each run you are given, the calls it made into the functions of the library, as the host recorded them\n")
    assert "Where only the entry is known, it says so." in bullet and f"`{EVIDENCE_DIR}/`, with the frozen program and the version of the library that ran. It holds no run you are not given." in bullet
    assert "program that ran was told nothing of this record, and a program you hand over is told nothing of it either" in bullet and "{" not in bullet
    assert "nothing of whether what a function judged was right" in bullet
    record = cycle_five.record()["texts_sha256"]
    assert record["actor_calls"] == hashlib.sha256(cycle_five.ACTOR_CALLS.encode("utf-8")).hexdigest() and "actor_calls_file_head" in record


def test_where_a_claim_of_scope_may_be_about_a_function_the_fifth_version_says_what_a_record_shows_of_one_as_its_host_reads_it():
    told = {"candidates": 3, "earlier": False, "second": None, "repair_left": True}
    tasks = {"t12": {"language": "<i>", "earlier": {}, "records": {"r1": None}, "preferences": []}}
    limits = {"runs": 12, "proposer_requests": 1, "sessions_after_this": 2, "adaptations": 2}
    base = learning_cycle.curator_text(version="L0", package_files=("README.md",), tasks=tasks, history=(), allowance_tokens=1, quality=quality_principles.block((), 2), second=True, asking=quality_feedback.by_rule_text(),
                                       trigger=cycle_four.CURATOR_TRIGGER, limits=limits)
    fourth = cycle_four.curator_text(cycle_three.curator_text(base, comparing=False), {**told, "function_scopes": True})
    assert cycle_five.SCOPE_FUNCTION_OLD in fourth      # what the fourth version says where the registration adds the term
    fifth = cycle_five.curator_text(fourth, {"request_left": True})
    assert cycle_five.SCOPE_FUNCTION_OLD not in fifth and cycle_five.SCOPE_FUNCTION_NEW in fifth
    assert "a run with neither shows nothing\n    either way, and supports no claim." in fifth and "`shared_calls.md`" in cycle_five.SCOPE_FUNCTION_NEW
    # Without the term the sentence is in neither text: a sequence of tasks registers its cycles without it.
    plain = cycle_five.curator_text(_curator(), {"request_left": True})
    assert "Of a function, a record shows one thing" not in plain
