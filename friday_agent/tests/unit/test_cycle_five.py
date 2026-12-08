"""The fifth version of the cycle's harness (framework 0.43.0, amended by 0.43.1): its texts, its static checks and its fixed rules."""
from __future__ import annotations

import json

import pytest

from friday_agent import cycle_five, cycle_four, cycle_three, learning_cycle, quality_feedback, quality_principles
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
    assert ACTOR_HARNESS_VERSIONS[-1] == 9 and PRINCIPLES_OF_HARNESS[9] == PRINCIPLES_OF_HARNESS[8] and NEUTRAL_OF_HARNESS[9] == NEUTRAL_OF_HARNESS[8]
    eighth, ninth = actor_harness(8), actor_harness(9)
    for key in ("new_task_text_sha256", "revision_text_sha256", "adaptation_text_sha256", "challenge_revision_text_sha256"):
        assert eighth[key] == ninth[key]
    assert set(ninth) - set(eighth) == {"comparable"} and ninth["comparable"]["file"] == cycle_five.COMPARABLE_FILE
    with pytest.raises(ValueError, match="versions"):
        actor_harness(10)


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
    own = (cycle_five.scenes_text(OPERATIONS), cycle_five.PROPOSER_SECTION.format(questions=2, number=1, open=""), cycle_five.PAIR_SECTION.format(retries=1), cycle_five.COMPARISON_SECTION,
           cycle_five.REQUEST_ANSWER.format(means=list(cycle_five.MEANS)), pair, cycle_five.CURATOR_REQUEST.format(left=cycle_five.CURATOR_REQUEST_LEFT, request=cycle_five.REQUEST_FILE),
           cycle_five.CURATOR_ATTRIBUTION.format(attribution=cycle_five.ATTRIBUTION_FILE, original=cycle_five.ORIGINAL_FILE), bullet)
    for text in own:
        assert "{{" not in text and "}}" not in text       # a text that is told as it is written holds no doubled brace
        assert text in proposer or text in request or text in curator or text is pair or text is bullet
    assert '`{"with": the run that took it, "without": the run that did not,' in proposer
    assert "and what the evaluator answered.\nThe request of this task has not been made.\n" in curator


def test_no_text_of_the_fifth_version_names_a_task_a_thing_or_a_skill():
    words = ("bowl", "bottle", "drawer", "cabinet", "plate", "stove", "rim", "pinch", "grasp", "basket", "mug", "microwave", "caddy", "book")
    texts = " ".join([cycle_five.SCENES_SECTION, cycle_five.PROPOSER_SECTION, cycle_five.PAIR_SECTION, cycle_five.COMPARISON_SECTION, cycle_five.MEANS_NEW, cycle_five.REQUEST_ANSWER, cycle_five.QUALIFICATION_TEXT,
                      cycle_five.CURATOR_REQUEST, cycle_five.CURATOR_REQUEST_LEFT, cycle_five.CURATOR_REQUEST_USED, cycle_five.CURATOR_ATTRIBUTION, cycle_five.ACTOR_COMPARABLE, cycle_five.RETURN_NEW, cycle_five.REQUEST_ACTOR_NEW,
                      cycle_five.coarse_refusal("x"), cycle_five.original_text(()), cycle_five.attribution_text(()), cycle_five.comparable_text(()),
                      cycle_five.CURRENT_NEW, cycle_five.FEEDBACK_NEW, cycle_five.QUALITY_NEW, cycle_five.RANKED_NEW, cycle_five.CHECK_SKILL_NEW, cycle_five.CHECK_ITEM_NEW, cycle_five.REPAIRS_REFUSAL,
                      cycle_five.request_trace_text({"check": "c", "about": "e", "question": "q", "would_change": "w"})]).lower()
    assert [word for word in words if word in texts] == []
    assert "d52" not in texts and "d01" not in texts and "d02" not in texts and "aspire" not in texts


def test_the_record_of_the_fifth_version_holds_its_limits_and_a_digest_of_every_text():
    record = cycle_five.record()
    assert record["version"] == 5 and record["limits"] == {"late_revisions": 1, "requests_of_the_curator_per_task": 1, "further_placement_attempts_of_a_pair": 1, "scenes_tried_for_one_request_at_most": 25}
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
                       "observed": {"one": {"saw": "the two stand apart", "establishes": "yes"}, "two": {"saw": "one is behind the other", "establishes": "inconclusive"}}}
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
        handed = _natives(two={"saw": "the thing is behind another and the look does not show how near", "establishes": word})
        assert cycle_five.pair_refusals(handed, starts=starts) == []
        scenes = cycle_five.native_scenes(handed["pair"]["observed"])
        assert scenes["one"]["qualifies"] is True and scenes["two"]["qualifies"] is False and scenes["two"]["establishes"] == word
        assert cycle_five.pair_after(scenes, retry=None, retries_left=1) == "unanswered"      # nothing was placed, so nothing can be tried again
    assert cycle_five.pair_after(cycle_five.native_scenes(_natives()["pair"]["observed"]), retry=None, retries_left=1) == "frozen"
    # A pair with a scene that is made is judged in the session that is shown the look at that scene: its proposal needs no `observed`.
    assert cycle_five.pair_refusals(_pair(), starts=starts) == []
    assert "the thing is behind another and the look does not show how near" in cycle_five.words_of(_natives(two={"saw": "the thing is behind another and the look does not show how near", "establishes": "inconclusive"}))


def test_a_scene_that_is_made_is_told_as_one_thing_moved_which_may_change_several_relations():
    section = cycle_five.PAIR_SECTION.format(retries=1)
    assert "that changes one\n  relation and nothing else" not in section and "changes one relation" not in section
    assert "host moves one thing and nothing else. Moving one thing can change several relations at once" in section and "what it hides from a camera, and what hides it" in section
    assert "which relations of place or of visibility you expect the move to change" in section
    assert "It is one of the means you may choose, and nothing requires it." in section
    assert "nothing is\nset up and nothing is placed: the host freezes the pair when what you saw establishes the condition of both scenes" in section
    assert "When a look is `no` or `inconclusive`, nothing is run and the comparison is put on record as `unanswered`." in section
    assert "An `unanswered` comparison uses none of your trials, and its question counts as asked." in section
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


def test_the_curator_is_told_the_item_it_verifies_apart_from_its_one_request_and_what_becomes_of_an_earlier_tasks_failure():
    text = cycle_five.curator_text(_curator(), {"request_left": True})
    assert "every check\nof this hand-over is about that item" not in text and "it is the one check that need not be about the item verified in this round" not in text
    assert "every check\nyou put to the evaluator in this hand-over is about that item, and the one request to the Proposer, below, need\nnot be)." in text
    assert "This is apart from the item you verify actively." in text and "it may be about that item or about another entry" in text and "No copy is adapted for it." in text
    assert "a check about one is put to the `evaluator` or is your one request\n    to the Proposer)" in text
    assert "`verification/request.md` then sets out the way from your question to each run" in text
    assert "You state the outcome, which is about the\nitem you verify actively, in the hand-over that follows the answer." in text
    # A failure of the frozen program: the task this cycle learns, and an earlier task.
    assert "- The program of the task this cycle learns: the public record goes to the Actor of that task" in text
    assert "- The program of an earlier task: no session is opened in this cycle." in text and "a\n    repair that is pending, against the program, the version of the library and the start that produced it" in text
    assert "Take it into account when you judge\n    what an entry holds for in that task, and say how in `pending_repairs` (below)." in text
    assert 'also carries `pending_repairs`' in text and '`{"task": the task, "start": the start, "account":' in text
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
