"""One learning cycle of three offline roles (framework 0.30.0): scene operations, the Proposer, the Curator and its
checks (existing evidence, the evaluator, a trial the Proposer designs), the hand-off rules, the triggers, the record of
the cycle, and one whole cycle and one whole loop of the Curator walked through on the CPU.

The fixtures and the assertions follow the formats of framework 0.31.0 where it changed them on purpose (a proposal's
`expected`, a check's `shows` and the statuses of its routing, the Curator's triggers, the second pass, the versions of
the Actor's harness). What 0.31.0 adds is tested in `test_cycle_rules.py`."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from friday_agent import development, learning_cycle, library, shared_round, transfer_round
from friday_agent.development import run_actor
from friday_agent.learning_cycle import CycleLog, Operations
from test_development import CAMPAIGN, INIT, RESULT, Stage, _write
from test_library import package, run
from test_reuse_round import ARM, README, TOOLS
from test_shared_round import _shared_entry
from test_transfer_round import friday_material, prepared, public_record

LANGUAGE = "Put the bowl on the plate"
REQUIREMENTS = ("Complete the requested task while avoiding unintended toppling, dropping, or damage to other objects.",)
OPERATIONS = Operations(starts=("d1", "d2"), movable=("wine bottle", "cream cheese"), references=("bowl", "plate", "wine bottle", "cream cheese"))
SEALED = ("Put the cup on the shelf", "shelf_1_top_region", "cup_1")


@pytest.fixture
def digests(monkeypatch):
    """The digests of public records, stubbed: one small file for each run and an index."""
    from friday_agent import evidence

    def write(directory, sources, **_):
        for name in sources:
            (directory / f"{name}.json").write_text(json.dumps({"episode": name}))
        (directory / "index.md").write_text("".join(f"- {name}\n" for name in sources))
        return list(sources)

    monkeypatch.setattr(evidence, "write_digests", write)


def proposal(**changes):
    told = {
        "decision": "trial",
        "question": "Does the planner still find a place for the bottle when the cream cheese stands where it would put it?",
        "evidence": ["b1"],
        "explanations": ["the place is chosen from the free table only", "the place is fixed relative to the plate"],
        "trials": [
            {"name": "cheese-in-the-way", "start": "d1", "kind": "case", "operations": [{"op": "set_beside", "thing": "cream cheese", "of": "plate", "offset_m": [0.0, 0.18]}]},
            {"name": "as-it-is", "start": "d1", "kind": "control", "operations": []},
        ],
        # Framework 0.31.0: one item for each trial and each explanation, the explanation named by its number.
        "expected": [
            {"trial": "cheese-in-the-way", "if": 1, "observable": "the bottle is set down at another free place of the table"},
            {"trial": "cheese-in-the-way", "if": 2, "observable": "the bottle is set down against the cream cheese"},
            {"trial": "as-it-is", "if": 1, "observable": "the bottle is set down where it was in b1"},
            {"trial": "as-it-is", "if": 2, "observable": "the bottle is set down where it was in b1"},
        ],
        "reason": "the notes name this assumption and no run on record has the cheese near the plate",
    }
    told.update(changes)
    return told


def expected_of(*trials, explanations=2):
    """What every explanation predicts for each trial, in the form of framework 0.31.0 (the explanations differ)."""
    return [{"trial": trial, "if": number, "observable": f"what explanation {number} predicts"} for trial in trials for number in range(1, explanations + 1)]


def refusals(told, **options):
    fields = dict(operations=OPERATIONS, records=("b1", "b2"), trials_left=4)
    fields.update(options)
    return learning_cycle.proposal_refusals(told, **fields)


# ---------------------------------------------------------------------------------- scene operations
def test_an_operation_is_one_of_the_registered_forms_within_its_bounds():
    good = (
        {"op": "set_on", "thing": "wine bottle", "on": "plate"},
        {"op": "set_on", "thing": "wine bottle", "on": "plate", "offset_m": [0.02, -0.03]},
        {"op": "set_beside", "thing": "cream cheese", "of": "bowl", "offset_m": [0.1, 0.0]},
        {"op": "set_between", "thing": "wine bottle", "from": "bowl", "to": "plate", "fraction": 0.5},
        {"op": "set_between", "thing": "wine bottle", "from": "bowl", "to": "plate", "fraction": 1, "aside_m": -0.05},
    )
    for operation in good:
        assert learning_cycle.operation_refusals(operation, OPERATIONS) == []
    bad = {
        "one of": {"op": "push", "thing": "wine bottle"},
        "`thing` is one of": {"op": "set_on", "thing": "plate", "on": "bowl"},
        "`on` is one of": {"op": "set_on", "thing": "wine bottle", "on": "rack"},
        "a place is given by another thing": {"op": "set_beside", "thing": "wine bottle", "of": "wine bottle", "offset_m": [0.1, 0]},
        "`offset_m` is at most": {"op": "set_beside", "thing": "wine bottle", "of": "plate", "offset_m": [0.3, 0.3]},
        "`set_beside` gives `offset_m`": {"op": "set_beside", "thing": "wine bottle", "of": "plate"},
        "`fraction` is a number from 0 to 1": {"op": "set_between", "thing": "wine bottle", "from": "bowl", "to": "plate", "fraction": 1.5},
        "two different things": {"op": "set_between", "thing": "wine bottle", "from": "bowl", "to": "bowl", "fraction": 0.5},
        "is not a field of": {"op": "set_on", "thing": "wine bottle", "on": "plate", "seed": 3},
        "`offset_m` is two numbers": {"op": "set_on", "thing": "wine bottle", "on": "plate", "offset_m": [0.1, True]},
    }
    for words, operation in bad.items():
        assert any(words in text for text in learning_cycle.operation_refusals(operation, OPERATIONS)), words
    text = learning_cycle.operations_text(OPERATIONS)
    assert "`d1`, `d2`" in text and '"wine bottle", "cream cheese"' in text and "set_between" in text
    with pytest.raises(ValueError, match="different names"):
        Operations(starts=("d1", "d1"), movable=("wine bottle",), references=("plate",))


class FakeWorld:
    """A table with four things, by their public names; a set thing stands unless it is told to fall."""

    def __init__(self, *, falls=(), goal=False, disturbed=()):
        self.falls, self.goal, self.disturbed = set(falls), goal, set(disturbed)
        self.calls: list[tuple] = []

    def restore(self, start):
        self.calls.append(("restore", start))
        self.at = {"bowl": (0.50, -0.10), "plate": (0.50, 0.20), "wine bottle": (0.70, 0.30), "cream cheese": (0.40, 0.35)}
        self.on: dict[str, str] = {}

    def centre(self, thing):
        return self.at[thing]

    def set_on(self, thing, support, xy):
        self.calls.append(("set_on", thing, support))
        self.at[thing], self.on[thing] = xy, support

    def set_on_table(self, thing, xy):
        self.calls.append(("set_on_table", thing))
        self.at[thing] = xy

    def settle(self):
        self.calls.append(("settle",))

    def facts(self):
        things = {
            name: {
                "upright": name not in self.falls, "at_rest": name not in self.falls, "on_the_table_or_a_support": True, "within_reach": xy[0] < 0.9,
                "moved_while_settling_m": 0.05 if name in self.disturbed else 0.0, "upright_as_at_the_start": True,
            }
            for name, xy in self.at.items()
        }
        return {"things": things, "goal_holds": self.goal, "moved_limit_m": 0.002}


def test_a_trial_is_realised_from_its_start_by_its_operations_in_order():
    world = FakeWorld()
    trial = {
        "name": "t", "start": "d2",
        "operations": [
            {"op": "set_between", "thing": "wine bottle", "from": "bowl", "to": "plate", "fraction": 0.5, "aside_m": 0.05},
            {"op": "set_on", "thing": "cream cheese", "on": "plate", "offset_m": [0.01, 0.0]},
        ],
    }

    told = learning_cycle.realise(world, trial)

    # Half of the way from the bowl (0.50, -0.10) to the plate (0.50, 0.20), then 5 cm to the left of that direction (towards -x).
    assert told["placed"] == {"wine bottle": [0.45, 0.05], "cream cheese": [0.51, 0.2]}
    assert world.calls == [("restore", "d2"), ("set_on_table", "wine bottle"), ("set_on", "cream cheese", "plate"), ("settle",)]
    assert learning_cycle.feasibility_refusals(trial, told) == []


def test_a_scene_the_host_cannot_stand_behind_is_refused_as_a_text_about_the_proposal():
    trial = {"name": "t", "start": "d1", "operations": [{"op": "set_on", "thing": "wine bottle", "on": "bowl"}]}

    fell = learning_cycle.feasibility_refusals(trial, learning_cycle.realise(FakeWorld(falls=("wine bottle",)), trial))
    done = learning_cycle.feasibility_refusals(trial, learning_cycle.realise(FakeWorld(goal=True), trial))
    knocked = learning_cycle.feasibility_refusals(trial, learning_cycle.realise(FakeWorld(disturbed=("plate",)), trial))
    far = {"name": "t", "start": "d1", "operations": [{"op": "set_beside", "thing": "wine bottle", "of": "wine bottle", "offset_m": [0.25, 0.0]}]}

    assert fell == ["trial `t`: the wine bottle does not stand upright and at rest where it is set"]
    assert done == ["trial `t`: the task is already complete in this scene before the robot moves"]
    assert knocked == ["trial `t`: the plate moved while the scene came to rest: the operations disturb it"]
    assert learning_cycle.feasibility_refusals(far, learning_cycle.realise(FakeWorld(), far)) == ["trial `t`: the wine bottle is set outside the part of the table the task uses"]
    # Nothing a refusal says is a name only the host uses.
    assert not any(word in text for text in (*fell, *done, *knocked) for word in SEALED)


# ---------------------------------------------------------------------------------- the Proposer
def test_a_proposal_of_trials_within_the_operations_and_the_budget_is_taken():
    assert refusals(proposal()) == []
    assert refusals({"decision": "stop", "question": "Is anything left to learn here?", "evidence": [], "explanations": ["the records already cover it"], "trials": [], "expected": [], "reason": "no trial would tell more"}) == []


def test_a_proposal_can_be_refused_and_the_refusal_is_about_the_proposal_only():
    cases = {
        "`evidence` names `b9`, which is no run on record": proposal(evidence=["b9"]),
        "1 trial(s) are left in this cycle": (proposal(), {"trials_left": 1}),
        "a proposal asks for at most 2 trial(s)": proposal(trials=[*proposal()["trials"], {"name": "third", "start": "d2", "kind": "case", "operations": []}]),
        "trial `x`: `start` is one of ['d1', 'd2']": proposal(trials=[{"name": "x", "start": "e1", "kind": "case", "operations": []}], expected=expected_of("x")),
        "trial `x`: `thing` is one of": proposal(trials=[{"name": "x", "start": "d1", "kind": "case", "operations": [{"op": "set_on", "thing": "plate", "on": "bowl"}]}], expected=expected_of("x")),
        "`seed` is not a field of a trial": proposal(trials=[{"name": "x", "start": "d1", "kind": "case", "operations": [], "seed": 4}], expected=expected_of("x")),
        # Framework 0.31.0: every trial is predicted under every explanation, and two explanations differ somewhere.
        "`expected`: nothing says what explanation 2 predicts for trial `cheese-in-the-way`": proposal(expected=[item for item in proposal()["expected"] if (item["trial"], item["if"]) != ("cheese-in-the-way", 2)]),
        "`expected` is a list of `{trial, if, observable}`": proposal(expected=[{"trial": "as-it-is", "observable": "o"}]),
        "every explanation predicts the same observable for every trial": proposal(expected=[{**item, "observable": "the bottle is set down"} for item in proposal()["expected"]]),
        "a proposal to stop asks for no trial": proposal(decision="stop"),
        '`decision` is "trial" or "stop"': proposal(decision="revise the skill"),
        "`explanations` is a list of at least one account": proposal(explanations=[]),
        "`proposal.json` is one JSON object": ["trial"],
    }
    for words, case in cases.items():
        told, options = case if isinstance(case, tuple) else (case, {})
        found = refusals(told, **options)
        assert any(words in text for text in found), (words, found)
        assert not any(word in text for text in found for word in SEALED)


def proposer(tmp_path, **options):
    looks = {name: public_record(tmp_path / "public" / f"look-{name}") for name in OPERATIONS.starts}
    current = tmp_path / "current"
    current.mkdir(exist_ok=True)
    (current / "skill_model.json").write_text(json.dumps({"skills": [{"shared": "raise_arm"}]}))
    (current / "notes.md").write_text("Assumed and not checked: the cream cheese never stands where the bottle is put.\n")
    fields = dict(
        workspace=tmp_path / "workspaces" / "dev-0030-actor", session_dir=tmp_path / "host_only" / "dev" / "0030", session="0030", language=LANGUAGE,
        requirements=REQUIREMENTS, operations=OPERATIONS, current={"skill_model": current / "skill_model.json", "notes": current / "notes.md"},
        library_dir=package(tmp_path, "L0-package"), records={"b1": tmp_path / "public" / "b1", "b2": tmp_path / "public" / "b2"},
        covered={"b1": "a start of the benchmark, as it is", "b2": "a start set up by the host; its look is the reset of the record"},
        feedback={"b1": True, "b2": True}, starts=looks, trigger="untested_assumption", trials_left=4, allowance_tokens=400_000, forbidden=SEALED,
    )
    fields.update(options)
    return learning_cycle.prepare_proposer(**fields)


def test_the_proposer_is_given_the_goal_the_records_the_declarations_the_operations_and_the_budget(tmp_path, digests):
    told = proposer(tmp_path)

    work = Path(told["workspace"])
    files = {entry["path"] for entry in told["files"]}
    assert {"task.md", "feedback.md", "records/index.md", "records/b1.json", "current/skill_model.json", "current/notes.md", "current/library/README.md", "current/library/skill_model.json"} <= files
    assert {f"starts/{name}/observation.md" for name in OPERATIONS.starts} <= files
    # No program and no package code: the Proposer reads what the skills declare, and writes no skill.
    assert not any(path.endswith(".py") for path in files) and list((work / "out").iterdir()) == []
    text = (work / "task.md").read_text()
    assert f"> {LANGUAGE}" in text and learning_cycle.PROPOSER_CHOICES in text and "4 development trial(s) are left" in text and "400,000 tokens" in text
    assert "- `b2`: a start set up by the host; its look is the reset of the record" in text and "has been selected in no run on record of the code that runs now" in text
    assert "reaches no other role" in text and "set_between" in text
    assert (work / "feedback.md").read_text().count("completed") == 2
    handed = json.loads((tmp_path / "host_only" / "dev" / "0030" / "handover.json").read_text())
    assert handed["role"] == "proposer" and handed["session_prompts"]["system"] == learning_cycle.PROPOSER_SYSTEM and handed["trigger"] == "untested_assumption"


def test_a_refused_proposal_is_told_again_and_a_workspace_that_would_hold_what_is_sealed_is_not_written(tmp_path, digests):
    told = proposer(tmp_path, refusals=("trial `x`: `start` is one of ['d1', 'd2']",))
    assert "## What the host refused" in (Path(told["workspace"]) / "task.md").read_text()

    with pytest.raises(ValueError, match="would hold what it may not"):
        proposer(tmp_path / "second", covered={"b1": "as it is", "b2": "the bottle where it stands for Put the cup on the shelf"})
    assert not (tmp_path / "second" / "workspaces" / "dev-0030-actor").exists()


# ---------------------------------------------------------------------------------- the hand-off to the Actor
def test_the_runs_of_trials_are_handed_on_under_names_of_the_host_and_none_of_the_proposers_words(tmp_path, digests):
    told = proposal()
    names = learning_cycle.neutral_names(told["trials"], taken=("d01",))
    assert names == {"cheese-in-the-way": "d02", "as-it-is": "d03"}
    words = learning_cycle.proposal_words(told)
    assert told["question"] in words and "cheese-in-the-way" in words and "the bottle is set down against the cream cheese" in words

    earlier = tmp_path / "earlier" / "actor_out"
    earlier.mkdir(parents=True)
    for name in transfer_round.FRIDAY_OUT:
        (earlier / name).write_text(f"# what runs now: {name}\n")
    second = {
        "looks": {name: public_record(tmp_path / "public" / f"look-{name}") for name in names.values()},
        "previous": earlier, "evidence": {name: tmp_path / "public" / name for name in names.values()}, "feedback": {name: True for name in names.values()},
        "development": True,
    }
    handed = prepared(tmp_path / "f", "friday", friday=friday_material(tmp_path / "f"), second=second, actor_harness=2)

    work = Path(handed["workspace"])
    assert handed["scope"] == "revision_between_development_runs_of_a_learning_cycle" and handed["actor_harness_version"] == 2
    text = (work / "task.md").read_text()
    assert "it was frozen, and has since run\nonce from each of 2 development starts" in text and "prepared for it without a run" not in text
    # The Actor's hand-off holds the task and the public records, and nothing the Proposer wrote.
    assert learning_cycle.leaks(work, words) == [] and learning_cycle.leaks(work, SEALED) == []
    (work / "evidence" / "d02.json").write_text(json.dumps({"episode": "d02", "note": told["explanations"][1].upper()}))
    assert learning_cycle.leaks(work, words) == ["evidence/d02.json: 'the place is fixed relative to the plate'"]
    (work / "observation" / "cheese-in-the-way.txt").write_text("a look")
    assert "observation/cheese-in-the-way.txt (its name): 'cheese-in-the-way'" in learning_cycle.leaks(work, words)


def test_a_copy_of_what_the_role_wrote_itself_is_not_looked_into_and_its_name_still_is(tmp_path):
    """Framework 0.46.1: a file that is a copy, to the byte, of what the role of the workspace handed over is no leak of another role's words.

    The first task of the sequence of round 40: a Proposer that was given the frozen program put a question of the
    Actor's ``expectations.json`` into its proposal, word for word, and the Actor's own file was then taken for a
    leak of the proposal (the sentence here is made up).
    """
    sentence = "Does an episode count as complete when the lid is shut at the end?"
    own = json.dumps({"questions": [sentence]}).encode()
    work = tmp_path / "work"
    for folder in ("previous", "out"):
        (work / folder).mkdir(parents=True)
        (work / folder / "expectations.json").write_bytes(own)
    digest = hashlib.sha256(own).hexdigest()

    # Without the digests the sentence is found where it stands, as before.
    assert learning_cycle.leaks(work, [sentence]) == [f"out/expectations.json: {sentence!r}", f"previous/expectations.json: {sentence!r}"]
    assert learning_cycle.leaks(work, [sentence], but=[digest]) == []
    # The same words in a file the host wrote, or in a file that is no longer the copy, are found.
    (work / "feedback.md").write_text(f"- {sentence}\n")
    (work / "out" / "expectations.json").write_bytes(own + b"\n")
    assert learning_cycle.leaks(work, [sentence], but=[digest]) == [f"feedback.md: {sentence!r}", f"out/expectations.json: {sentence!r}"]
    # The name of a file is looked at whatever the file holds.
    (work / "previous" / "expectations.json").rename(work / "previous" / "cheese-in-the-way.json")
    assert learning_cycle.leaks(work, ["cheese-in-the-way"], but=[digest]) == ["previous/cheese-in-the-way.json (its name): 'cheese-in-the-way'"]


# ---------------------------------------------------------------------------------- the Actor's harness
def test_version_2_of_the_actors_harness_adds_the_users_sentence_to_a_new_task_and_nothing_else(tmp_path):
    first = prepared(tmp_path / "one", "friday", friday=friday_material(tmp_path / "one"))
    second = prepared(tmp_path / "two", "friday", friday=friday_material(tmp_path / "two"), actor_harness=2)

    old, new = ((Path(told["workspace"]) / "task.md").read_text() for told in (first, second))
    sentence = "When preparing a new task, first consult the released skill library and decide which skills, if any, to register for the task."
    assert transfer_round.LIBRARY_SENTENCE == sentence and sentence not in old and new.count(sentence) == 1
    assert new.replace(sentence + "\n\n", "") == old
    assert f"## What you are given\n\n{sentence}\n\n- `api.md`" in new
    assert first["actor_harness_version"] == 1 and second["actor_harness_version"] == 2
    one, two = transfer_round.actor_harness(1), transfer_round.actor_harness(2)
    assert one["library_sentence"] is None and two["library_sentence"] == sentence
    assert one["new_task_text_sha256"] != two["new_task_text_sha256"] and one["revision_text_sha256"] != two["revision_text_sha256"]
    assert one["system"] == two["system"] and one["prompt"] == two["prompt"]
    # Framework 0.31.0: version 3 is version 2's new-task text; what it adds is in the text of a revision.
    three = transfer_round.actor_harness(3)
    assert three["new_task_text_sha256"] == two["new_task_text_sha256"] and three["revision_text_sha256"] != two["revision_text_sha256"]
    with pytest.raises(ValueError, match="versions"):
        transfer_round.actor_harness(11)      # framework 0.47.0 added version 10 (test_named_starts.py); framework 0.43.0 added version 9 (test_cycle_five.py); framework 0.41.0 added version 8 (test_cycle_four.py); framework 0.32.0 added version 4 (test_actor_harness_v4.py), 0.33.0 version 5 (test_cycle_harness_2.py), 0.37.0 version 6 (test_cycle_harness_3.py), 0.40.0 version 7 (test_consolidation.py)


def test_starts_the_host_set_up_are_not_said_to_be_as_the_benchmark_sets_them(tmp_path):
    native = prepared(tmp_path / "one", "friday", friday=friday_material(tmp_path / "one"))
    constructed = prepared(tmp_path / "two", "friday", friday=friday_material(tmp_path / "two"), native_starts=False)

    old, new = ((Path(told["workspace"]) / "task.md").read_text() for told in (native, constructed))
    assert "set where the benchmark sets them" in old and "set where the benchmark sets them" not in new
    assert old.replace("the same things, set where the benchmark sets them, at places", "the same things, at places") == new
    assert constructed["native_starts"] is False and "native_starts" not in native


# ---------------------------------------------------------------------------------- the Curator
def candidate(tmp_path, name="candidate", *, lower=True, arm=ARM):
    entry = _shared_entry()
    return package(tmp_path, name, arm=arm, entries=[entry, {**entry, "name": "lower_arm", "does": "turns the first joint back"}] if lower else [entry])


def curation(**changes):
    told = {
        "decision": "template", "summary": "Both tasks lower the arm the same way after a placement; share it.",
        "entries": [{"skill": "lower_arm", "change": "added", "supporting_records": ["b1", "g1"], "expected_effect": "the arm is lowered by the shared skill in both tasks", "tested_limits": "two starts of each task, nothing in the way", "scope": "after a placement on the table"}],
        "adaptations": [],
    }
    told.update(changes)
    return told


CASES = {"bowl": ("d1", "d01"), "drawer": ("v-one",)}
LIMITS = {"runs": 4, "proposer_requests": 1, "sessions_after_this": 1, "adaptations": 1}


def curated(tmp_path, told, candidate_dir, parent=None, **options):
    parent = parent if parent is not None else package(tmp_path, "parent")
    options = {"cases": CASES, "limits": LIMITS, **options}
    return learning_cycle.curation_refusals(
        told, parent_dir=parent, candidate_dir=candidate_dir, records=("b1", "b2", "g1"), tasks=("bowl", "drawer"), package_refusals=shared_round.package_refusals(candidate_dir, TOOLS), **options,
    )


def check(route, **changes):
    told = {
        "id": f"k-{route[:4]}", "skill": "lower_arm", "question": "Does the arm come down the same way when something stands beside the place?",
        "prediction": "the skill ends done with the joint back where it was", "would_change": "a run in which it ends otherwise: I would narrow the entry to a clear place", "route": route,
    }
    told.update({
        # Framework 0.31.0: the Curator says what the records it names show of the skill (`shows`).
        "existing_evidence": {"records": ["b1", "g1"], "shows": "verified", "behaviour_exercised": "lowered the arm after a placement, nothing beside the place", "scope_supported": "a clear place on the table"},
        "evaluator": {"purpose": "check_candidate", "cases": [{"task": "bowl", "case": "d1"}], "with_published": True},
        "proposer": {"explanations": ["the joint is turned back by a fixed amount", "the joint is turned back until the hand is clear"]},
    }[route])
    told.update(changes)
    return told


def test_a_curators_proposal_names_what_differs_with_its_records_its_expected_effect_and_its_tested_limits(tmp_path):
    assert curated(tmp_path, curation(), candidate(tmp_path)) == []
    parent = package(tmp_path, "the-parent")
    assert curated(tmp_path, curation(decision="retain", entries=[]), parent, parent) == []
    # With `retain` the host takes the published version whatever `out/package` holds: a changed copy is not refused.
    assert curated(tmp_path, curation(decision="retain", entries=[]), candidate(tmp_path, "left-changed"), parent) == []


def test_a_curators_proposal_can_be_refused(tmp_path):
    parent = package(tmp_path, "the-parent")
    changed = candidate(tmp_path, "changed")
    broken = candidate(tmp_path, "broken", arm=ARM + "\n\ndef turn(:\n")
    entry = curation()["entries"][0]
    cases = {
        "`template` changes the package": (curation(), parent),
        "the shared skill `lower_arm` differs from the published version and `entries` does not list it": (curation(entries=[]), changed),
        "entry `raise_arm`: it is listed and is the published version's, unchanged": (curation(entries=[entry, {**entry, "skill": "raise_arm", "change": "changed"}]), changed),
        "`supporting_records` names `e3`, which is no run you were given": (curation(entries=[{**entry, "supporting_records": ["e3"]}]), changed),
        "entry `lower_arm`: `tested_limits` is a text that says something": (curation(entries=[{**entry, "tested_limits": " "}]), changed),
        "entry `lower_arm`: it is said withdrawn and the package still shares it": (curation(entries=[{**entry, "change": "withdrawn"}]), changed),
        "`adaptations` is a list of `{task, what}`": (curation(adaptations=[{"task": "shelf", "what": "x"}]), changed),
        "`decision` is one of": (curation(decision="rewrite"), changed),
        "package: ": (curation(), broken),
    }
    for words, (told, directory) in cases.items():
        found = curated(tmp_path, told, directory, parent)
        assert any(words in text for text in found), (words, found)


def test_the_curator_is_given_the_library_the_tasks_parts_their_records_and_what_ran(tmp_path, digests):
    library_dir = package(tmp_path, "L0-package")
    part = tmp_path / "part"
    part.mkdir()
    for name in transfer_round.FRIDAY_OUT:
        (part / name).write_text(f"# the part that runs now: {name}\n")
    tasks = {
        "bowl": {"language": LANGUAGE, "part": part, "earlier": {"before-d02": part}, "records": {"b1": tmp_path / "public" / "b1"}, "feedback": {"b1": True}},
        "drawer": {"language": "Open the middle layer of the drawer", "part": part, "records": {"g1": tmp_path / "public" / "g1"}, "feedback": {"g1": True}},
    }
    skills = {"raise_arm": {"available": True, "registered": True, "selected": 1, "executed": 1, "done": 1, "verified": 1, "control_steps": 40, "control_steps_by_package_functions_only": 40}}
    traces = {"b1": {"task": "bowl", "skills": skills, "library_functions": {"turn": 40}}}

    told = learning_cycle.prepare_curator(
        workspace=tmp_path / "workspaces" / "dev-0031-actor", session_dir=tmp_path / "host_only" / "dev" / "0031", session="0031", version="L0", library_dir=library_dir,
        tasks=tasks, traces=traces, skill_guide="# The guide\n", trigger="local_revision_may_transfer", history=("L0: the package of round 18, as registered",),
        allowance_tokens=900_000, forbidden=SEALED,
    )

    work = Path(told["workspace"])
    files = {entry["path"] for entry in told["files"]}
    assert {"task.md", "invocations.md", "skill_guide.md", "cases.md", "library/arm.py", "library/README.md", "out/package/arm.py", "out/package/skill_model.json"} <= files
    assert "verification/index.md" not in files and "previous/curation.json" not in files
    assert {"tasks/bowl/part/program.py", "tasks/bowl/earlier/before-d02/program.py", "tasks/bowl/records/b1.json", "tasks/bowl/feedback.md", "tasks/drawer/records/g1.json"} <= files
    assert library.snapshot_sha256(work / "out" / "package") == library.snapshot_sha256(library_dir) == told["library_snapshot_sha256"]
    text = (work / "task.md").read_text()
    assert learning_cycle.CURATOR_CHOICES in text and "The version published now is `L0`" in text and "validated across two goals" in text
    assert '`tasks/bowl/`: the robot is told "Put the bowl on the plate"' in text and "`earlier/` holds 1 earlier version(s)" in text and "900,000 tokens" in text
    table = (work / "invocations.md").read_text()
    assert "| `raise_arm` | yes | yes | 1 | 1 | 1 | 40 | 40 |" in table and "`turn` (40)" in table


# ---------------------------------------------------------------------------------- the Curator's checks
def test_a_check_says_what_is_uncertain_its_route_and_what_would_change_the_decision(tmp_path):
    parent, changed = package(tmp_path, "the-parent"), candidate(tmp_path)
    asked = curation(checks=[check("existing_evidence"), check("evaluator"), check("proposer")])

    def curated_here(told, **options):
        return curated(tmp_path, told, changed, parent, **options)

    assert curated_here(asked) == []

    two_cases = [{"task": "bowl", "case": "d1"}, {"task": "bowl", "case": "d01"}, {"task": "drawer", "case": "v-one"}]
    refused = {
        "check 1: `id` is lower-case letters": [check("evaluator", id="K 1")],
        "check 2: `id` is lower-case letters, digits and '-', at most 40 characters, and a name no other check has or had": [check("evaluator"), check("evaluator")],
        "check `k-eval`: `skill` is a shared skill of the package or of the published version": [check("evaluator", skill="open_drawer")],
        "check `k-eval`: `would_change` is a text that says something": [check("evaluator", would_change="")],
        "check `k-exis`: `records` names `e3`, which is no run you were given": [check("existing_evidence", records=["e3"])],
        "check `k-exis`: `scope_supported` is a text that says something": [check("existing_evidence", scope_supported=" ")],
        "check `k-exis`: `shows` says what the records named show of the skill, one of": [check("existing_evidence", shows="it worked")],
        "check `k-eval`: `purpose` is one of": [check("evaluator", purpose="score it")],
        "check `k-eval`: `bowl`/`d9` is no case the host can run again": [check("evaluator", cases=[{"task": "bowl", "case": "d9"}])],
        "check `k-eval`: `with_published` is true or false": [check("evaluator", with_published="yes")],
        "check `k-prop`: `explanations` lists at least two accounts": [check("proposer", explanations=["one account"])],
        "check `k-eval`: `route` is one of": [{**check("evaluator"), "route": "ask the actor"}],
        "the checks ask for 6 run(s) of the evaluator, and 4 can be run": [check("evaluator", cases=two_cases)],
        "the checks ask the Proposer for 2 trial request(s), and 1 can be made": [check("proposer"), check("proposer", id="k-two")],
    }
    for words, checks in refused.items():
        found = curated_here(curation(checks=checks))
        assert any(words in text for text in found), (words, found)
    assert any("a name no other check has or had" in text for text in curated_here(asked, used_ids=("k-eval",)))
    assert curated_here(curation(checks="none")) == ["`checks` is a list of mappings"]
    # Keeping the library as it is can rest on checks too: the published version is then what is run.
    assert curated(tmp_path, curation(decision="retain", entries=[], checks=[check("evaluator", skill="raise_arm", purpose="reproduce_failure", with_published=False)]), parent, parent) == []
    # When no session can return a result, a check that asks for more than can be run is not refused: it is not run.
    assert curated_here(curation(checks=[check("evaluator", cases=two_cases)]), limits={**LIMITS, "sessions_after_this": 0}) == []


def test_a_verdict_is_due_for_every_check_that_came_back_and_a_revision_changes_the_package(tmp_path):
    parent, changed = package(tmp_path, "the-parent"), candidate(tmp_path)

    def verdict(decision="retain", name="k-eval", why="the run showed the joint back where it was"):
        return {"check": name, "decision": decision, "why": why}

    def found(told, **options):
        return curated(tmp_path, told, changed, parent, returned=("k-eval",), **options)

    assert found(curation(verdicts=[verdict()]), previous_dir=changed) == []
    assert found(curation()) == ["`verdicts` says for every check that came back what you decide: `k-eval` is missing"]
    assert any("`decision` is one of ['retain', 'narrow', 'revise', 'withdraw']" in text for text in found(curation(verdicts=[verdict("keep")])))
    assert any("`why` is a text that says something" in text for text in found(curation(verdicts=[verdict(why="")])))
    assert any("a verdict names one check that came back, once" in text for text in found(curation(verdicts=[verdict(), verdict()])))
    assert any("a verdict names one check that came back, once" in text for text in found(curation(verdicts=[verdict(name="k-other")])))
    # To narrow, revise or withdraw the skill is to change the candidate that was checked.
    same = found(curation(verdicts=[verdict("revise")]), previous_dir=changed)
    assert same == ["verdict on `k-eval`: to narrow, revise or withdraw the skill changes the package, and `out/package` is the candidate that was checked, byte for byte"]
    entry = _shared_entry()
    revised = package(tmp_path, "revised", entries=[entry, {**entry, "name": "lower_arm", "does": "turns the first joint back"}], readme=README + "\nHolds for a clear place only.\n")
    assert curated(tmp_path, curation(verdicts=[verdict("revise")]), revised, parent, returned=("k-eval",), previous_dir=changed) == []
    # Withdrawing what was proposed and keeping the published version is a verdict with `retain` as the decision.
    assert curated(tmp_path, curation(decision="retain", entries=[], verdicts=[verdict("withdraw")]), parent, parent, returned=("k-eval",), previous_dir=changed) == []
    assert curated(tmp_path, curation(verdicts=[verdict()]), changed, parent) == ["`verdicts` is for checks that came back, and none did"]


def test_checks_are_routed_by_a_fixed_rule_and_records_answer_only_for_the_same_frozen_implementation(tmp_path):
    parent, changed = package(tmp_path, "the-parent"), candidate(tmp_path)
    published, proposed = library.implementations(parent), library.implementations(changed)

    def ran(identity, **options):
        return {**trace("bowl", registered=("lower_arm",), **options), "implementations": {"lower_arm": identity}}

    traces = {"b1": ran(proposed["lower_arm"], verified=("lower_arm",)), "b2": ran("the digest of other code", executed=("lower_arm",)), "g1": ran(proposed["lower_arm"])}
    asked = curation(checks=[check("existing_evidence", records=["b1", "b2", "g1"]), check("evaluator"), check("proposer")])

    routed = {told["id"]: told for told in learning_cycle.route_checks(asked, candidate=proposed, published=published, traces=traces, limits=LIMITS)}

    # Framework 0.31.0: each record of the same frozen implementation is read against what the Curator said the records
    # show (`verified`). g1 is of the same code and shows the skill as not selected, so the check is contradicted by it.
    existing = routed["k-exis"]
    assert existing["status"] == "contradicted_by_a_record_named" and existing["shows"] == "verified"
    assert existing["same_implementation"] == ["b1", "g1"] and existing["consistent"] == ["b1"] == existing["verified_in"]
    assert existing["contradicting"] == [{"run": "g1", "shows": "not_selected"}]
    assert existing["another_implementation"] == ["b2"] and existing["skill_not_executed"] == ["g1"] and existing["scope_supported"] == "a clear place on the table"
    # Without the record that shows otherwise, the records named are consistent with what was said of them.
    agreed = learning_cycle.route_checks(curation(checks=[check("existing_evidence", records=["b1", "b2"])]), candidate=proposed, published=published, traces=traces, limits=LIMITS)
    assert agreed[0]["status"] == "consistent_with_the_records_named" and agreed[0]["consistent"] == ["b1"] and agreed[0]["contradicting"] == []
    assert routed["k-eval"]["status"] == "to_run" and routed["k-eval"]["purpose"] == "check_candidate"
    assert routed["k-eval"]["runs"] == [{"task": "bowl", "case": "d1", "version": "candidate"}, {"task": "bowl", "case": "d1", "version": "published"}]
    assert routed["k-prop"]["status"] == "to_design" and len(routed["k-prop"]["explanations"]) == 2
    assert all(told["prediction"] and told["would_change"] and told["question"] for told in routed.values())
    # Records of other code do not answer for the candidate's.
    other = learning_cycle.route_checks(curation(checks=[check("existing_evidence", records=["b2"])]), candidate=proposed, published=published, traces=traces, limits=LIMITS)
    assert other[0]["status"] == "not_supported_by_the_records_named" and other[0]["same_implementation"] == [] and other[0]["another_implementation"] == ["b2"]
    # A skill the candidate withdraws is asked about as published.
    withdrawn = learning_cycle.route_checks(
        curation(checks=[check("existing_evidence", skill="raise_arm", records=["b1"])]), candidate={}, published=published,
        traces={"b1": {**trace("bowl", registered=("raise_arm",), verified=("raise_arm",)), "implementations": {"raise_arm": published["raise_arm"]}}}, limits=LIMITS,
    )
    assert withdrawn[0]["status"] == "consistent_with_the_records_named"
    # With no session left to return a result to, nothing is run and the uncertainty stays on record.
    last = learning_cycle.route_checks(asked, candidate=proposed, published=published, traces=traces, limits={**LIMITS, "sessions_after_this": 0})
    assert [told["status"] for told in last] == ["contradicted_by_a_record_named", "not_run", "not_run"] and "stays on record" in last[1]["why_not"]
    # A Curator that keeps the library as it is asks about the published version: that version alone is run.
    kept = learning_cycle.route_checks(curation(decision="retain", entries=[], checks=[check("evaluator", skill="raise_arm")]), candidate=published, published=published, traces=traces, limits=LIMITS, retained=True)
    assert kept[0]["runs"] == [{"task": "bowl", "case": "d1", "version": "published"}]
    # The Proposer is given the Curator's own words about the one check, and nothing else of the hand-over.
    assert learning_cycle.request_of(asked["checks"][2]) == {key: asked["checks"][2][key] for key in ("id", "skill", "question", "explanations", "prediction", "would_change")}


def returned_results(candidate_dir):
    told = {"label": "c1", "snapshot_sha256": library.snapshot_sha256(candidate_dir)}
    evaluator, asked = check("evaluator"), check("proposer")
    common = ("id", "skill", "route", "question", "prediction", "would_change")
    skill = {"selected": 1, "executed": 1, "verified": 1}
    return [
        {**{key: evaluator[key] for key in common}, "status": "run", "candidate": told, "runs": [
            {"name": "v01", "task": "bowl", "case": "d1", "scene": "a start of the benchmark, as it is", "version": "candidate", "completed": True, "skill": skill, "contradicted": False},
            {"name": "v02", "task": "bowl", "case": "d1", "scene": "a start of the benchmark, as it is", "version": "published", "completed": True, "skill": {"selected": 0, "executed": 0, "verified": 0}, "contradicted": False},
        ]},
        {**{key: asked[key] for key in common}, "status": "run", "candidate": told, "trials": [
            {"name": "v03", "kind": "case", "start": "d1", "operations": [{"op": "set_beside", "thing": "cream cheese", "of": "plate", "offset_m": [0.0, 0.18]}]},
            {"name": "-", "kind": "control", "start": "d2", "operations": [], "refused": ["the task is already complete in this scene before the robot moves"]},
        ], "runs": [
            {"name": "v03", "task": "bowl", "case": "v03", "scene": "set up by the host for this check", "version": "candidate", "completed": False, "skill": {"selected": 1, "executed": 1, "verified": 0}, "contradicted": True},
            {"task": "bowl", "case": "v03", "version": "published", "not_run": "the published version has no such skill"},
        ]},
        {**{key: asked[key] for key in common}, "id": "k-late", "status": "not_run", "candidate": told, "why_not": "no verification trial is left: the question stays open"},
    ]


def test_the_results_of_its_checks_come_back_to_the_curator_that_asked(tmp_path, digests):
    library_dir, changed = package(tmp_path, "L0-package"), candidate(tmp_path)
    handed = tmp_path / "handed"
    handed.mkdir()
    (handed / "package").symlink_to(changed, target_is_directory=True)
    (handed / learning_cycle.CURATION_FILE).write_text(json.dumps(curation(checks=[check("evaluator"), check("proposer"), check("proposer", id="k-late")])))
    part = tmp_path / "part"
    part.mkdir()
    for name in transfer_round.FRIDAY_OUT:
        (part / name).write_text(f"# {name}\n")
    fields = dict(
        version="L0", library_dir=library_dir, tasks={"bowl": {"language": LANGUAGE, "part": part, "records": {"b1": tmp_path / "public" / "b1"}, "feedback": {"b1": True}}},
        traces={}, skill_guide="# The guide\n", trigger="verification_results", history=("L0: as registered",), allowance_tokens=700_000, forbidden=SEALED,
        cases={"bowl": {"d1": {"scene": "a start of the benchmark, as it is", "runs": ["b1"]}, "v03": {"scene": "set up by the host for a check", "runs": []}}},
        limits={"runs": 2, "proposer_requests": 0, "sessions_after_this": 0, "adaptations": 0}, used_ids=("k-eval", "k-prop", "k-late"),
    )
    verification = {
        "results": returned_results(changed), "records": {name: tmp_path / "public" / name for name in ("v01", "v02", "v03")}, "feedback": {"v01": True, "v02": True, "v03": False},
        "proposals": {"k-prop": proposal()},
    }

    told = learning_cycle.prepare_curator(workspace=tmp_path / "workspaces" / "dev-0034-actor", session_dir=tmp_path / "host_only" / "dev" / "0034", session="0034", previous_out=handed, verification=verification, **fields)

    work = Path(told["workspace"])
    files = {entry["path"] for entry in told["files"]}
    assert {"verification/index.md", "verification/records/v01.json", "verification/records/v03.json", "verification/feedback.md", "verification/proposals/k-prop.json", "previous/curation.json", "cases.md"} <= files
    # The candidate it handed over is what it goes on from; the published version is beside it for reading.
    assert library.snapshot_sha256(work / "out" / "package") == library.snapshot_sha256(changed) != library.snapshot_sha256(work / "library")
    assert told["returned"] == ["k-eval", "k-prop", "k-late"] and told["limits"]["sessions_after_this"] == 0 and sorted(told["returned_records"]) == ["v01", "v02", "v03"]
    text = (work / "task.md").read_text()
    assert "## What came back" in text and learning_cycle.CURATOR_AFTER in text and "(`k-eval`, `k-prop`, `k-late`)" in text
    assert "No further session of yours can be opened after this one" in text and "Names of checks you have used and may not use again: `k-eval`, `k-prop`, `k-late`." in text
    for words in learning_cycle.ROUTING_RULE.values():
        assert words in " ".join(text.split())
    assert learning_cycle.CURATOR_OWNERSHIP in " ".join(text.split()) and learning_cycle.CURATOR_ABSTRACTION in text
    index = (work / "verification" / "index.md").read_text()
    assert "## Check `k-eval`: skill `lower_arm`, route `evaluator`" in index and f"`c1` (package {library.snapshot_sha256(changed)[:12]})" in index
    assert "- The prediction under test: the skill ends done with the joint back where it was" in index
    assert "| `v01` | bowl | `d1` | a start of the benchmark, as it is | candidate | yes | 1 | 1 | 1 | no |" in index
    assert "| `v03` | bowl | `v03` | set up by the host for this check | candidate | no | 1 | 1 | 0 | yes |" in index
    assert "| - | bowl | `v03` |  | published | not run: the published version has no such skill |" in index
    assert "Refused: the task is already complete in this scene before the robot moves." in index
    assert "- State: `not_run`. no verification trial is left: the question stays open" in index
    # Only what the public records show: nothing of how a run was judged against its requirements.
    assert "requirements" not in index.replace("nothing of how a run was judged against its requirements", "") and "protected" not in index
    assert "`d1`: a start of the benchmark, as it is Runs on record: `b1`." in (work / "cases.md").read_text()
    assert (work / "verification" / "feedback.md").read_text().count("not completed") == 1

    with pytest.raises(ValueError, match="results that are returned are what opens a session on `verification_results`"):
        learning_cycle.prepare_curator(workspace=tmp_path / "w2", session_dir=tmp_path / "s2", session="0035", **fields)
    with pytest.raises(ValueError, match="is given the hand-over it made"):
        learning_cycle.prepare_curator(workspace=tmp_path / "w3", session_dir=tmp_path / "s3", session="0036", verification=verification, **fields)
    assert not (tmp_path / "w3").exists()


def test_the_proposer_designs_a_trial_for_a_check_of_the_curator(tmp_path, digests):
    request = learning_cycle.request_of(check("proposer"))

    told = proposer(tmp_path, trigger="curator_request", request=request, candidate_dir=candidate(tmp_path), trials_left=2)

    work = Path(told["workspace"])
    files = {entry["path"] for entry in told["files"]}
    assert {"request.md", "candidate/README.md", "candidate/skill_model.json", "current/library/skill_model.json"} <= files and not any(path.endswith(".py") for path in files)
    asked = (work / "request.md").read_text()
    assert "In the Curator's own words." in asked and request["question"] in asked and all(line in asked for line in request["explanations"]) and request["would_change"] in asked
    text = (work / "task.md").read_text()
    assert "The Curator, the role that maintains the skill library the tasks share, asks for a trial." in text and "2 verification trial(s) are left" in text
    assert "No Actor session is opened for a trial of this kind" in text and "with the candidate of the library, and with the published version beside it" in text
    assert "The Actor is then given the task" not in text
    assert told["scope"] == "trial_for_a_check_of_the_curator" and told["request"] == request and told["candidate_snapshot_sha256"]
    # The same proposal, the same checks of it.
    assert refusals(proposal(), trials_left=2) == []
    with pytest.raises(ValueError, match="a request of the Curator is what opens a session on `curator_request`"):
        proposer(tmp_path / "b", trigger="curator_request")
    with pytest.raises(ValueError, match="comes with the candidate it is about"):
        proposer(tmp_path / "c", trigger="curator_request", request=request)
    assert not (tmp_path / "c" / "workspaces").exists() or not any((tmp_path / "c" / "workspaces").iterdir())


def test_the_curators_loop_runs_to_its_end_before_a_pass_and_opens_no_actor_session_for_a_trial():
    pending = {"adaptations": [], "to_run": ["k-eval"], "to_design": ["k-prop"], "unreturned": []}
    both = {"proposer_triggers": {"contradicted_prediction": ["d03"]}, "curator_triggers": {"local_revision_may_transfer": ["bowl"]}}
    more = {"verification_trials_left": 2, "adaptations_left": 1, "passes_left": 1, "sessions_left": {"proposer": 2, "actor": 2, "curator": 2}}

    def step(verification, **changes):
        return learning_cycle.next_step(state(**{**more, **both, "verification": verification, **changes}))

    # An adaptation of a part by the Actor first, when the candidate needs one; then the evaluator; then the Proposer; then the return.
    assert step({**pending, "adaptations": ["bowl"]}) == {"step": "session", "role": "actor", "trigger": "adaptation_to_a_candidate", "records": [], "tasks": ["bowl"]}
    assert step({**pending, "adaptations": ["bowl"]}, adaptations_left=0)["step"] == "adaptation_not_made"
    assert step(pending) == {"step": "evaluator_runs", "checks": ["k-eval"]}
    assert step({**pending, "to_run": []}) == {"step": "session", "role": "proposer", "trigger": "curator_request", "records": [], "checks": ["k-prop"]}
    unresolved = step({**pending, "to_run": []}, verification_trials_left=0)
    assert unresolved["step"] == "check_unresolved" and unresolved["checks"] == ["k-prop"] and "the claim is limited accordingly" in unresolved["why"]
    back = step({**pending, "to_run": [], "to_design": [], "unreturned": ["k-eval", "k-prop"]})
    assert back == {"step": "session", "role": "curator", "trigger": "verification_results", "records": [], "checks": ["k-eval", "k-prop"]}
    # A trial for a check ends at the Curator: runs of it are no evidence that calls the Actor.
    assert step({**pending, "to_run": [], "to_design": [], "unreturned": ["k-prop"]}, unseen_runs=[])["role"] == "curator"
    kept = step({**pending, "to_run": [], "to_design": [], "unreturned": ["k-eval"]}, tokens_left=1_600_000)
    assert kept["step"] == "results_not_returned" and "goes to the publication rule as it stands" in kept["why"]
    # The loop is over: the final hand-over goes to the publication runs, and only then does the rest of the rule apply.
    assert step(None, candidate_awaiting_checks=True)["step"] == "host_checks"
    assert step(None)["role"] == "proposer"


def test_a_step_leaves_tokens_for_the_steps_its_result_needs():
    """The registered budget rule: a pass leaves the Curator its session, an adaptation and one return; an adaptation and a trial for a check leave the return."""
    estimates = {"proposer": 250_000, "actor": 450_000, "curator": 600_000, "curator_return": 400_000}
    later = {"pass_proposer": 1_900_000, "pass_actor": 1_450_000, "adaptation": 400_000, "request": 400_000}
    both = {"proposer_triggers": {"no_experience": []}, "curator_triggers": {"local_revision_may_transfer": ["bowl"]}}
    fixed = {"estimates": estimates, "later": later, "reserve_tokens": 1_600_000, "adaptations_left": 1, "verification_trials_left": 2}

    def step(tokens, **changes):
        return learning_cycle.next_step(state(**{**fixed, **both, "tokens_left": tokens, **changes}))

    # A pass starts only while its Actor session, the Curator's session, an adaptation and one return stay affordable above the reserve.
    assert step(1_600_000 + 250_000 + 1_900_000)["role"] == "proposer"
    assert step(1_600_000 + 250_000 + 1_900_000 - 1)["role"] == "curator"  # the pass is not started; the Curator's own session still is
    assert step(1_600_000 + 450_000 + 1_450_000, unseen_runs=["d01"])["role"] == "actor"
    assert step(1_600_000 + 450_000 + 1_450_000 - 1, unseen_runs=["d01"], proposer_triggers={})["role"] == "curator"
    # Inside the Curator's loop: an adaptation and a trial for a check leave the return of their result.
    pending = {"adaptations": ["bowl"], "to_run": [], "to_design": ["k-prop"], "unreturned": ["k-exis"]}
    assert step(1_600_000 + 450_000 + 400_000, verification=pending)["trigger"] == "adaptation_to_a_candidate"
    assert step(1_600_000 + 450_000 + 400_000 - 1, verification=pending)["step"] == "adaptation_not_made"
    assert step(1_600_000 + 250_000 + 400_000, verification={**pending, "adaptations": []})["trigger"] == "curator_request"
    assert step(1_600_000 + 250_000 + 400_000 - 1, verification={**pending, "adaptations": []})["step"] == "check_unresolved"
    # The return itself is estimated as a return, not as a first session of the Curator.
    back = {"adaptations": [], "to_run": [], "to_design": [], "unreturned": ["k-exis"]}
    assert step(1_600_000 + 400_000, verification=back)["trigger"] == "verification_results"
    assert step(1_600_000 + 400_000 - 1, verification=back)["step"] == "results_not_returned"
    # The registered numbers: two passes, the Curator, an adaptation and one return fit above the reserve at the estimates.
    tokens = 4_641_090
    for role, kind in (("proposer", "pass_proposer"), ("actor", "pass_actor"), ("proposer", "pass_proposer"), ("actor", "pass_actor"), ("curator", None), ("actor", "adaptation"), ("curator_return", None)):
        assert tokens - estimates[role] - later.get(kind, 0) >= 1_600_000, (role, kind, tokens)
        tokens -= estimates[role]
    assert tokens == 4_641_090 - 2_850_000 and tokens - 1_600_000 < estimates["proposer"] + later["request"]


def test_an_adaptation_of_a_part_to_a_candidate_of_the_library_quotes_what_the_curator_asked():
    values = dict(language=LANGUAGE, limits={"step_budget": 4500, "settle_steps": 10, "wall_clock_s": 1800.0}, looks={"look-1": ("observation.md",)}, earlier_runs=("d01",), runs=3, allowance_tokens=900_000, repair_sessions=1)

    plain = transfer_round.second_text(development=True, **values)
    asked = transfer_round.second_text(development=True, adaptation="Register `lower_arm` for the last step.\nIt replaces the skill of your own.\n", **values)

    assert "a candidate of a new version" not in plain
    assert "> Register `lower_arm` for the last step.\n> It replaces the skill of your own." in asked and "it is a candidate of a new version of\nthe shared library" in asked
    assert "stays\nyours to decide" in asked and asked.replace(asked[asked.index("\n\nThe shared package you are given now"):asked.index("## Requirements given by the user")], "\n\n") == plain
    with pytest.raises(ValueError, match="a revision between development runs"):
        transfer_round.second_text(adaptation="x", **values)
    second, first = transfer_round.actor_harness(2), transfer_round.actor_harness(1)
    assert second["adaptation_text_sha256"] not in (second["revision_text_sha256"], second["new_task_text_sha256"]) and "adaptation_text_sha256" not in first


def test_a_second_pass_starts_only_on_a_specific_question_the_first_left():
    done = {"d03": {**trace("bowl", selected=("put_bowl",), verified=("put_bowl",)), "completed": True}}
    notes = "Assumed and not checked: the plate is empty.\n"

    # After a first pass, the general triggers (notes that name an assumption, a registered skill never selected) open nothing.
    assert learning_cycle.proposer_triggers(traces=done, runs_of_current_code=("d03",), notes=notes, second_pass=True, revised_skills=("put_bowl",)) == {}
    assert "untested_assumption" in learning_cycle.proposer_triggers(traces=done, runs_of_current_code=("d03",), notes=notes)
    # Framework 0.31.0: a question the Actor says its records cannot settle is specific, and opens a second pass as it opens a first.
    assert learning_cycle.proposer_triggers(traces=done, runs_of_current_code=("d03",), notes=notes, questions=("Anything else?",), second_pass=True, revised_skills=("put_bowl",)) == {"open_question": ["Anything else?"]}
    # A run of the revised code that ended otherwise than predicted, or did not complete the task, or a revised skill no run selected.
    failed = {"d03": {**trace("bowl", selected=("put_bowl",), executed=("put_bowl",), contradicted=True), "completed": False}}
    told = learning_cycle.proposer_triggers(traces=failed, runs_of_current_code=("d03",), notes=notes, questions=("Does it hold with two bottles?",), second_pass=True, revised_skills=("put_bowl", "clear_plate"))
    assert told == {
        "contradicted_prediction": ["d03"], "task_not_completed": ["d03"],
        "untested_assumption": ["added or changed by the last revision and selected in no run of it: clear_plate"],
        "open_question": ["Does it hold with two bottles?"],
    }
    assert list(told) == list(learning_cycle.SECOND_PASS_TRIGGERS)
    # No run of the revised code: nothing specific is on record, and no second pass starts.
    assert learning_cycle.proposer_triggers(traces={}, runs_of_current_code=(), notes=notes, second_pass=True, revised_skills=("clear_plate",)) == {}
    assert learning_cycle.next_step(state(proposer_triggers={}, passes_left=1))["step"] == "stop"


# ---------------------------------------------------------------------------------- triggers and stopping rules
def state(**changes):
    told = {
        "candidate_awaiting_checks": False, "unseen_runs": [], "trials_left": 4, "sessions_left": {"proposer": 2, "actor": 2, "curator": 1}, "proposer_stopped": False,
        "proposer_triggers": {}, "curator_triggers": {}, "tokens_left": 3_000_000, "reserve_tokens": 1_500_000, "estimates": {"proposer": 250_000, "actor": 500_000, "curator": 600_000},
    }
    told.update(changes)
    return told


def test_the_next_step_of_a_cycle_is_a_fixed_rule():
    both = {"proposer_triggers": {"untested_assumption": ["notes.md"], "no_experience": []}, "curator_triggers": {"local_revision_may_transfer": ["bowl"]}}

    assert learning_cycle.next_step(state(candidate_awaiting_checks=True, unseen_runs=["d01"]))["step"] == "host_checks"
    assert learning_cycle.next_step(state(unseen_runs=["d01"], **both)) == {"step": "session", "role": "actor", "trigger": "new_development_evidence", "records": ["d01"]}
    # The Proposer before the Curator while trials are left; its triggers in their fixed order.
    assert learning_cycle.next_step(state(**both)) == {"step": "session", "role": "proposer", "trigger": "no_experience", "records": []}
    assert learning_cycle.next_step(state(trials_left=0, **both))["role"] == "curator"
    # Framework 0.31.0: a Curator session is told every trigger that holds, and `trigger` names the first by the fixed order.
    assert learning_cycle.next_step(state(proposer_stopped=True, **both)) == {
        "step": "session", "role": "curator", "trigger": "local_revision_may_transfer", "records": ["bowl"], "triggers": {"local_revision_may_transfer": ["bowl"]},
    }
    # Stopping: nothing calls for a step; the Proposer stopped; the trials are used up; or what is left is kept for what comes after.
    assert learning_cycle.next_step(state()) == {"step": "stop", "why": ["no trigger holds: nothing on record calls for a trial, a revision or a change of the library"]}
    assert learning_cycle.next_step(state(proposer_stopped=True))["why"] == ["the Proposer proposed to stop and no trigger of the Curator holds"]
    assert learning_cycle.next_step(state(trials_left=0))["why"] == ["no development trial or pass is left and no trigger holds"]
    assert learning_cycle.next_step(state(passes_left=0, **both))["role"] == "curator"
    short = learning_cycle.next_step(state(tokens_left=1_900_000, **both))
    assert short == {"step": "session", "role": "proposer", "trigger": "no_experience", "records": []}
    kept = learning_cycle.next_step(state(tokens_left=1_600_000, **both))
    assert kept["step"] == "stop" and len(kept["why"]) == 2 and all("affordable" in text for text in kept["why"])
    assert learning_cycle.next_step(state(sessions_left={"proposer": 0, "actor": 0, "curator": 0}, unseen_runs=["d01"]))["step"] == "stop"


def trace(task, *, registered=("relocate_bottle",), selected=(), verified=(), executed=(), contradicted=False, own_functions=()):
    names = sorted({*registered, *selected, *executed, *verified})
    skills = {
        name: {"available": name == "relocate_bottle", "registered": name in registered, "selected": int(name in selected), "executed": int(name in executed or name in verified), "done": int(name in verified), "verified": int(name in verified)}
        for name in names
    }
    return {"task": task, "skills": skills, "contradicted": contradicted, "own_skill_library_functions": list(own_functions)}


def test_the_proposers_triggers_are_read_from_the_records():
    traces = {"b1": trace("bowl", selected=("put_bowl",), verified=("put_bowl",)), "b2": trace("bowl", selected=("put_bowl",), executed=("put_bowl",), contradicted=True)}

    assert learning_cycle.proposer_triggers(traces=traces, runs_of_current_code=(), notes=None) == {"no_experience": []}
    told = learning_cycle.proposer_triggers(traces=traces, runs_of_current_code=("b1", "b2"), notes="Assumed: the plate is empty.\n", questions=("Does it hold with two bottles?",))
    assert told == {
        "contradicted_prediction": ["b2"],
        "untested_assumption": ["registered and never selected: relocate_bottle", "notes.md of the code that runs now"],
        "open_question": ["Does it hold with two bottles?"],
    }
    used = {"b1": trace("bowl", selected=("relocate_bottle",), verified=("relocate_bottle",))}
    assert learning_cycle.proposer_triggers(traces=used, runs_of_current_code=("b1",), notes="") == {}


def test_the_curators_triggers_are_read_from_the_records():
    traces = {
        "b1": trace("bowl", verified=("put_bowl",), own_functions=("carry_to", "open_gripper")),
        "g1": trace("drawer", verified=("open_drawer",), own_functions=("pull_along",)),
        "t1": trace("bottle", verified=("put_on_top",), own_functions=("carry_to",)),
        "b2": trace("bowl", executed=("relocate_bottle",)),
    }

    told = learning_cycle.curator_triggers(traces=traces, revised_since_curation=("bowl",), shared=("relocate_bottle",))

    # Framework 0.31.0: a skill of a task's own that was executed, and that no Curator has decided about, awaits a decision.
    assert told == {
        "local_revision_may_transfer": ["bowl"], "common_behaviour_in_different_tasks": ["carry_to"], "evidence_challenges_a_shared_skill": ["b2"],
        "task_skill_not_considered": ["bottle/put_on_top", "bowl/put_bowl", "drawer/open_drawer"],
    }
    quiet = {"b1": trace("bowl", verified=("relocate_bottle",)), "g1": trace("drawer", verified=("open_drawer",), own_functions=("pull_along",))}
    decided = {"drawer/open_drawer": {"disposition": "keep_local", "session": "0032", "records": ["g1"], "endings": ["verified"], "parts": []}}
    assert learning_cycle.curator_triggers(traces=quiet, revised_since_curation=(), shared=("relocate_bottle",), decisions=decided) == {}
    assert learning_cycle.curator_triggers(traces=quiet, revised_since_curation=(), shared=("relocate_bottle",)) == {"task_skill_not_considered": ["drawer/open_drawer"]}
    # A later run that shows the skill otherwise than the records of that decision did is new evidence on it.
    later = {**quiet, "g2": trace("drawer", executed=("open_drawer",))}
    assert learning_cycle.curator_triggers(traces=later, revised_since_curation=(), shared=("relocate_bottle",), decisions=decided) == {"new_evidence_on_a_decision": ["drawer/open_drawer"]}


# ---------------------------------------------------------------------------------- the record of the cycle
def test_the_record_of_a_cycle_says_who_chose_and_on_what_and_adds_up_the_researchers_minutes(tmp_path):
    log = CycleLog(tmp_path / "host_only" / "cycle.jsonl")

    log.add("cycle_opened", chosen_by="host", library="L0")
    log.add("researcher_input", chosen_by="researcher", what="the three forms of scene operations and their checks", minutes=40.0)
    log.add("trial_run", chosen_by="proposer:0030", evidence=["b1"], trial="cheese-in-the-way", handed_on_as="d01")
    log.add("researcher_input", chosen_by="researcher", what="a correction of the realisation", minutes=12.5)

    entries = log.entries()
    assert [entry["index"] for entry in entries] == [0, 1, 2, 3] and entries[2]["chosen_by"] == "proposer:0030" and entries[2]["evidence"] == ["b1"]
    assert log.researcher_minutes() == 52.5 and [entry["handed_on_as"] for entry in log.trials()] == ["d01"]
    with pytest.raises(ValueError, match="a step of the cycle"):
        log.add("a hint to the actor", chosen_by="researcher")


def test_the_frozen_harness_has_one_digest_that_a_changed_sentence_changes(monkeypatch):
    fields = dict(campaign=CAMPAIGN, actor=transfer_round.actor_harness(2), operations=OPERATIONS, limits={"trials": 4, "sessions": {"proposer": 2, "actor": 2, "curator": 1}}, criteria={"primary": "goal with objects protected"})

    first = learning_cycle.harness_record(**fields)

    assert first["model"] == "claude-opus-5-5" and first["effort"] == "xhigh" and first["tools"] == ["Read", "Write", "Edit", "Glob", "Grep"]
    assert first["roles"]["actor"]["version"] == 2 and first["roles"]["proposer"]["hands_over"] == ["proposal.json"]
    assert learning_cycle.harness_record(**fields)["sha256"] == first["sha256"]
    assert learning_cycle.harness_record(**{**fields, "limits": {"trials": 5}})["sha256"] != first["sha256"]
    assert learning_cycle.harness_record(**{**fields, "actor": transfer_round.actor_harness(1)})["sha256"] != first["sha256"]
    monkeypatch.setattr(learning_cycle, "PROPOSER_CHOICES", "Propose the hardest case.")
    assert learning_cycle.harness_record(**fields)["roles"]["proposer"]["task_text_sha256"] != first["roles"]["proposer"]["task_text_sha256"]


# ---------------------------------------------------------------------------------- one whole cycle on the CPU
def play(stage: Stage, when: str, *steps) -> None:
    scenario = {"sessions": [{"when": when, "steps": [{"event": INIT}, *steps, {"event": RESULT}]}]}
    (stage.where.config / "scenario.json").write_text(json.dumps(scenario))


def test_one_cycle_on_the_cpu_from_a_refused_proposal_to_a_published_version_and_a_rejected_one(tmp_path, digests):
    """The roles' sessions are played by the stand-in client; the simulator by a table of four things; no model, no GPU.

    Walked through: the fixed rule calls the Proposer; its first proposal is refused and told back; the second is
    taken, its scene stood behind, its run handed to the Actor under a name of the host's with none of the
    Proposer's words; the Actor revises; the rule calls the Curator; its candidate passes the checks and the runs
    and is published as a new version; a later candidate loses a regression run and is rejected, and the library
    stays at the published version. The host's record says who chose what.
    """
    stage = Stage(tmp_path)
    where, ledger = stage.where, stage.ledger()
    log = CycleLog(where.host_only / "learning" / "cycle.jsonl")
    root = where.host_only / "library"
    library.release_initial(root, "L0", package(tmp_path, "registered"), label="shared-1", by="Agent B (operator)", note="the registered package")
    log.add("cycle_opened", chosen_by="host", library="L0")
    log.add("researcher_input", chosen_by="researcher", what="the scene operations and their checks", minutes=30.0)

    # The code that runs now was handed over by an Actor session, which also opens the development window.
    stage.prepare()
    play(stage, "actor of Friday", _write("/work/out/program.py", "result = {}\n"))
    assert run_actor(where, CAMPAIGN, session="0001", ledger=ledger, home=stage.home)["status"] == "ok"

    def session_places(session):
        return {"workspace": development._workspace(where, session), "session_dir": development._session_dir(where, session), "session": session}

    def proposer_session(session, told, **options):
        proposer(tmp_path / session, **session_places(session), **options)
        play(stage, "Proposer of Friday", _write(f"/work/out/{learning_cycle.PROPOSAL_FILE}", json.dumps(told)))
        ran = learning_cycle.run_role(where, CAMPAIGN, session=session, role="proposer", ledger=ledger, estimate_tokens=250_000, wall_clock_s=600.0, home=stage.home)
        assert ran["status"] == "ok" and [entry["path"] for entry in ran["handed_over"]] == [learning_cycle.PROPOSAL_FILE]
        handed, unread = learning_cycle.read_hand_over(development._session_dir(where, session) / "actor_out", learning_cycle.PROPOSAL_FILE)
        return handed, unread or refusals(handed)

    # 1. The fixed rule calls the Proposer: an assumption in the notes that no run has checked.
    cycle = state(proposer_triggers=learning_cycle.proposer_triggers(traces={"b1": trace("bowl", selected=("relocate_bottle",), verified=("relocate_bottle",))}, runs_of_current_code=("b1",), notes="Assumed: ...\n"))
    step = learning_cycle.next_step(cycle)
    assert step["role"] == "proposer" and step["trigger"] == "untested_assumption"
    log.add("trigger", chosen_by="rule", evidence=step["records"], role="proposer", trigger=step["trigger"])

    # 2. A proposal the host refuses: an operation that is not one it may ask for. Nothing is run.
    asked = proposal(trials=[{"name": "on-the-rack", "start": "d1", "kind": "case", "operations": [{"op": "set_on", "thing": "wine bottle", "on": "rack"}]}], expected=expected_of("on-the-rack"))
    handed, refused = proposer_session("0030", asked)
    assert refused == ["trial `on-the-rack`: `on` is one of ['bowl', 'plate', 'wine bottle', 'cream cheese']"]
    log.add("proposal_refused", chosen_by="host", session="0030", refusals=refused)

    # 3. The refusal is told back; the second proposal is taken and its scene can be stood behind.
    handed, refused = proposer_session("0030b", proposal(), refusals=refused)
    assert refused == [] and "## What the host refused" in (development._workspace(where, "0030b") / "task.md").read_text()
    log.add("proposal_accepted", chosen_by="proposer:0030b", evidence=handed["evidence"], question=handed["question"])
    names = learning_cycle.neutral_names(handed["trials"])
    for trial in handed["trials"]:
        assert learning_cycle.feasibility_refusals(trial, learning_cycle.realise(FakeWorld(), trial)) == []
        public_record(where.public / names[trial["name"]])  # the run of the frozen code from that scene (not made here)
        log.add("trial_run", chosen_by="proposer:0030b", evidence=handed["evidence"], trial=trial["name"], handed_on_as=names[trial["name"]])

    # 4. The rule calls the Actor; its hand-off has the public records and none of the Proposer's words.
    step = learning_cycle.next_step(state(unseen_runs=sorted(names.values()), trials_left=2))
    assert step == {"step": "session", "role": "actor", "trigger": "new_development_evidence", "records": ["d01", "d02"]}
    earlier = development._session_dir(where, "0001") / "actor_out"
    for name in transfer_round.FRIDAY_OUT[1:]:
        (earlier / name).write_text("{}\n")
    second = {
        "looks": {name: where.public / name for name in names.values()}, "previous": earlier, "evidence": {name: where.public / name for name in names.values()},
        "feedback": {name: True for name in names.values()}, "development": True,
    }
    revision = prepared(tmp_path / "revision", "friday", friday=friday_material(tmp_path / "revision"), second=second, actor_harness=2)
    assert learning_cycle.leaks(revision["workspace"], [*learning_cycle.proposal_words(handed), *SEALED]) == []
    log.add("actor_hand_over", chosen_by="actor:0032", evidence=sorted(names.values()), changed=["program.py"])

    # 5. The rule calls the Curator: a local revision may transfer. Its candidate adds a shared skill.
    step = learning_cycle.next_step(state(trials_left=0, curator_triggers=learning_cycle.curator_triggers(traces={}, revised_since_curation=("bowl",), shared=("raise_arm",))))
    assert step == {"step": "session", "role": "curator", "trigger": "local_revision_may_transfer", "records": ["bowl"], "triggers": {"local_revision_may_transfer": ["bowl"]}}

    def curator_session(session, version, told, entries, arm=ARM):
        part = development._session_dir(where, "0001") / "actor_out"
        tasks = {"bowl": {"language": LANGUAGE, "part": part, "records": {name: where.public / name for name in ("d01", "d02")}, "feedback": {"d01": True, "d02": True}}}
        learning_cycle.prepare_curator(
            **session_places(session), version=version, library_dir=root / version / "package", tasks=tasks, traces={}, skill_guide="# The guide\n",
            trigger="local_revision_may_transfer", history=(f"{version}: as published",), allowance_tokens=900_000, forbidden=SEALED,
        )
        play(
            stage, "Curator of Friday",
            _write("/work/out/package/arm.py", arm),
            _write("/work/out/package/skill_model.json", json.dumps({"schema": 1, "skills": entries})),
            _write(f"/work/out/{learning_cycle.CURATION_FILE}", json.dumps(told)),
        )
        ran = learning_cycle.run_role(where, CAMPAIGN, session=session, role="curator", ledger=ledger, estimate_tokens=600_000, wall_clock_s=600.0, home=stage.home)
        assert ran["status"] == "ok"
        out = development._session_dir(where, session) / "actor_out"
        handed, unread = learning_cycle.read_hand_over(out, learning_cycle.CURATION_FILE)
        found = unread or learning_cycle.curation_refusals(
            handed, parent_dir=root / version / "package", candidate_dir=out / "package", records=("d01", "d02"), tasks=("bowl",), package_refusals=shared_round.package_refusals(out / "package", TOOLS),
        )
        return handed, out / "package", found

    entry = _shared_entry()
    lower = {**entry, "name": "lower_arm", "does": "turns the first joint back"}
    told = curation(entries=[{**curation()["entries"][0], "supporting_records": ["d01", "d02"]}])
    handed, candidate_dir, found = curator_session("0033", "L0", told, [entry, lower])
    assert found == []
    log.add("candidate", chosen_by="curator:0033", evidence=["d01", "d02"], decision=handed["decision"])

    # 6. The host's runs decide: every regression run kept what the parent had, the acceptance run passed. Published as L1.
    assert learning_cycle.next_step(state(candidate_awaiting_checks=True))["step"] == "host_checks"
    settled = library.settle_candidate(
        root, name="c1", version="L1", parent="L0", package_dir=candidate_dir, proposal=handed, proposed_by={"role": "curator", "session": "0033"},
        static_refusals=found, acceptance=[run("bowl", "d01", True, True)], regression=[run("bowl", "g1", True, True), run("drawer", "g2", True, True)],
        effects={"lower_arm": ["d01"]},
    )
    assert settled["decision"] == "publish" and library.current(root)["version"] == "L1" and settled["shared_skills"] == ["lower_arm", "raise_arm"]
    log.add("candidate_settled", chosen_by="host", evidence=["d01", "g1", "g2"], decision="publish", version="L1")

    # 7. A later candidate changes a function the shared skills reach and loses a run of another task: rejected, the library stays at L1.
    worse = ARM.replace("def turn(", "def turn_before(", 1) + "\n\ndef turn(index, by):\n    return None\n"
    change = {**curation()["entries"][0], "change": "changed", "supporting_records": ["d02"]}
    told = curation(decision="narrow", entries=[{**change, "skill": "raise_arm"}, {**change, "skill": "lower_arm"}])
    handed, candidate_dir, found = curator_session("0034", "L1", told, [entry, lower], arm=worse)
    assert found == []
    settled = library.settle_candidate(
        root, name="c2", version="L2", parent="L1", package_dir=candidate_dir, proposal=handed, proposed_by={"role": "curator", "session": "0034"},
        static_refusals=found, acceptance=[run("bowl", "d01", True, True)], regression=[run("bowl", "g1", True, True), run("drawer", "g2", True, False)],
        effects={"raise_arm": ["d01"], "lower_arm": ["d01"]},
    )
    assert settled["decision"] == "reject" and "regression: task drawer, start g2" in settled["reasons"][0]
    assert library.current(root)["version"] == "L1" and not (root / "L2").exists() and (root / "candidates" / "c2" / "release.json").is_file()
    log.add("candidate_settled", chosen_by="host", evidence=["g2"], decision="reject", candidate="c2")

    # 8. The cycle stops by the rule, and the record says who chose each thing.
    stop = learning_cycle.next_step(state(trials_left=0, sessions_left={"proposer": 0, "actor": 0, "curator": 0}))
    log.add("stop", chosen_by="rule", why=stop["why"])
    chosen = [(entry["step"], entry["chosen_by"]) for entry in log.entries()]
    assert chosen == [
        ("cycle_opened", "host"), ("researcher_input", "researcher"), ("trigger", "rule"), ("proposal_refused", "host"), ("proposal_accepted", "proposer:0030b"),
        ("trial_run", "proposer:0030b"), ("trial_run", "proposer:0030b"), ("actor_hand_over", "actor:0032"), ("candidate", "curator:0033"),
        ("candidate_settled", "host"), ("candidate_settled", "host"), ("stop", "rule"),
    ]
    assert log.researcher_minutes() == 30.0 and [record["version"] for record in library.versions(root)] == ["L0", "L1"]
    # Every session of the cycle is on the ledger under its role; a role that is not the session's is refused.
    seen = [json.loads(line)["when"] for line in (where.config / "sessions-seen.jsonl").read_text().splitlines()]
    assert seen == ["actor of Friday", "Proposer of Friday", "Proposer of Friday", "Curator of Friday", "Curator of Friday"]
    with pytest.raises(ValueError, match="prepared for the role 'curator'"):
        learning_cycle.run_role(where, CAMPAIGN, session="0034", role="proposer", ledger=ledger, estimate_tokens=1, wall_clock_s=1.0, home=stage.home)


def test_the_part_of_a_task_is_paired_with_a_registered_package_for_the_hosts_runs(tmp_path):
    stage = Stage(tmp_path)
    development.register_package(stage.where, "shared-2", package(tmp_path, "candidate"), by="Agent B (operator)", note="a candidate of the library", tool_names=TOOLS)
    part = tmp_path / "part"
    part.mkdir()
    for name in transfer_round.FRIDAY_OUT:
        (part / name).write_text(f"# {name}\n")

    told = learning_cycle.task_session(stage.where, session="0033b", parent="0033", task="bowl", plan="bowl-on-plate-collection", part_dir=part, package_label="shared-2", tool_names=TOOLS)

    directory = stage.where.host_only / "dev" / "0033b"
    assert told["scope"] == "task_part_with_a_version_of_the_library" and told["package"]["label"] == "shared-2" and told["package"]["shared"] is True
    assert sorted(path.name for path in (directory / "actor_out").iterdir()) == sorted(transfer_round.FRIDAY_OUT)
    assert json.loads((directory / "handover.json").read_text())["package"]["files"] == ["arm.py"]
    with pytest.raises(FileExistsError):
        learning_cycle.task_session(stage.where, session="0033b", parent="0033", task="bowl", plan="p", part_dir=part, package_label="shared-2", tool_names=TOOLS)


def test_one_loop_of_the_curator_on_the_cpu_from_its_checks_to_a_revision_that_is_published(tmp_path, digests):
    """The Curator's self-verification loop, with the sessions played by the stand-in client; no model, no GPU.

    Walked through: the Curator hands over a candidate with three checks, one for each route; the host routes them by
    the fixed rule (records of the same frozen implementation answer the first; the evaluator runs the second, with
    the published version beside the candidate; the Proposer designs a trial for the third from the Curator's own
    words, and the host stands behind its scene); the results come back to the Curator, which revises what its
    documentation claims and asks for nothing more; the host's publication rule publishes the revision. No session of
    the Actor is opened for the trial, and the Proposer's hand-off holds nothing of the entries or the other checks.
    """
    stage = Stage(tmp_path)
    where, ledger = stage.where, stage.ledger()
    log = CycleLog(where.host_only / "learning" / "cycle.jsonl")
    root = where.host_only / "library"
    library.release_initial(root, "L0", package(tmp_path, "registered"), label="shared-1", by="Agent B (operator)", note="the registered package")
    stage.prepare()
    play(stage, "actor of Friday", _write("/work/out/program.py", "result = {}\n"))
    assert run_actor(where, CAMPAIGN, session="0001", ledger=ledger, home=stage.home)["status"] == "ok"  # the part that runs now; it opens the window
    part = development._session_dir(where, "0001") / "actor_out"
    entry = _shared_entry()
    lower = {**entry, "name": "lower_arm", "does": "turns the first joint back"}
    limits = {"runs": 4, "proposer_requests": 1, "sessions_after_this": 1, "adaptations": 0}
    cases = {"bowl": {"d1": {"scene": "a start of the benchmark, as it is", "runs": ["b1"]}}}

    def places(session):
        return {"workspace": development._workspace(where, session), "session_dir": development._session_dir(where, session), "session": session}

    def curator_session(session, told, *steps, **options):
        tasks = {"bowl": {"language": LANGUAGE, "part": part, "records": {"b1": where.public / "b1"}, "feedback": {"b1": True}}}
        learning_cycle.prepare_curator(
            **places(session), version="L0", library_dir=root / "L0" / "package", tasks=tasks, traces={}, skill_guide="# The guide\n", history=("L0: as registered",),
            allowance_tokens=900_000, forbidden=SEALED, cases=cases, **options,
        )
        play(stage, "Curator of Friday", *steps, _write(f"/work/out/{learning_cycle.CURATION_FILE}", json.dumps(told)))
        assert learning_cycle.run_role(where, CAMPAIGN, session=session, role="curator", ledger=ledger, estimate_tokens=600_000, wall_clock_s=600.0, home=stage.home)["status"] == "ok"
        out = development._session_dir(where, session) / "actor_out"
        handed, unread = learning_cycle.read_hand_over(out, learning_cycle.CURATION_FILE)
        return handed, out

    # 1. The Curator's first hand-over: a candidate that adds a shared skill, and three questions about it, one for each route.
    asked = curation(
        entries=[{**curation()["entries"][0], "supporting_records": ["b1"]}],
        checks=[check("existing_evidence", records=["b1"]), check("evaluator"), check("proposer")],
    )
    handed, out = curator_session("0040", asked, _write("/work/out/package/skill_model.json", json.dumps({"schema": 1, "skills": [entry, lower]})), trigger="local_revision_may_transfer", limits=limits)
    found = learning_cycle.curation_refusals(
        handed, parent_dir=root / "L0" / "package", candidate_dir=out / "package", records=("b1",), tasks=("bowl",), package_refusals=shared_round.package_refusals(out / "package", TOOLS),
        cases={"bowl": ("d1",)}, limits=limits,
    )
    assert found == []
    log.add("candidate", chosen_by="curator:0040", evidence=["b1"], decision=handed["decision"], checks=[item["id"] for item in handed["checks"]])

    # 2. The host routes the checks by the fixed rule. The record on hand ran other code: it does not answer for the candidate's.
    published, proposed = library.implementations(root / "L0" / "package"), library.implementations(out / "package")
    traces = {"b1": {**trace("bowl", registered=("lower_arm",), executed=("lower_arm",)), "implementations": {"lower_arm": "the digest of other code"}}}
    routed = {told["id"]: told for told in learning_cycle.route_checks(handed, candidate=proposed, published=published, traces=traces, limits=limits)}
    assert [told["status"] for told in routed.values()] == ["not_supported_by_the_records_named", "to_run", "to_design"]
    for told in routed.values():
        log.add("check_routed", chosen_by="rule", check=told["id"], route=told["route"], status=told["status"])
    pending = {"adaptations": [], "to_run": ["k-eval"], "to_design": ["k-prop"], "unreturned": ["k-exis"]}
    more = {"verification_trials_left": 2, "adaptations_left": 0, "passes_left": 0, "sessions_left": {"proposer": 1, "actor": 1, "curator": 1}}
    assert learning_cycle.next_step(state(verification=pending, **more)) == {"step": "evaluator_runs", "checks": ["k-eval"]}

    # 3. The evaluator's runs of the frozen candidate, with the published version beside it (the runs themselves are not made here).
    candidate_told = {"label": "c1", "snapshot_sha256": library.snapshot_sha256(out / "package")}
    names = {}
    for index, asked_run in enumerate(routed["k-eval"]["runs"]):
        names[(asked_run["case"], asked_run["version"])] = name = f"v{index + 1:02d}"
        public_record(where.public / name)
        log.add("check_run", chosen_by="curator:0040", check="k-eval", run=name, version=asked_run["version"], case=asked_run["case"])
    skill = {"selected": 1, "executed": 1, "verified": 1}
    routed["k-eval"].update(status="run", candidate=candidate_told, runs=[
        {**asked_run, "name": names[(asked_run["case"], asked_run["version"])], "scene": cases["bowl"]["d1"]["scene"], "completed": True, "contradicted": False,
         "skill": skill if asked_run["version"] == "candidate" else {"selected": 0, "executed": 0, "verified": 0}}
        for asked_run in routed["k-eval"]["runs"]
    ])

    # 4. The rule calls the Proposer for the third check. It is given the Curator's own words about that check and what the candidate says of itself.
    pending = {**pending, "to_run": [], "unreturned": ["k-exis", "k-eval"]}
    step = learning_cycle.next_step(state(verification=pending, **more))
    assert step == {"step": "session", "role": "proposer", "trigger": "curator_request", "records": [], "checks": ["k-prop"]}
    request = learning_cycle.request_of(next(item for item in handed["checks"] if item["id"] == "k-prop"))
    proposer(tmp_path / "0041", **places("0041"), trigger="curator_request", request=request, candidate_dir=out / "package", trials_left=2)
    work = development._workspace(where, "0041")
    others = [handed["summary"], handed["entries"][0]["tested_limits"], routed["k-eval"]["purpose"], "behaviour_exercised"]
    assert learning_cycle.leaks(work, others) == [] and request["question"] in (work / "request.md").read_text()
    design = proposal(evidence=[], trials=[proposal()["trials"][0]], expected=proposal()["expected"][:2])
    play(stage, "Proposer of Friday", _write(f"/work/out/{learning_cycle.PROPOSAL_FILE}", json.dumps(design)))
    assert learning_cycle.run_role(where, CAMPAIGN, session="0041", role="proposer", ledger=ledger, estimate_tokens=250_000, wall_clock_s=600.0, home=stage.home)["status"] == "ok"
    designed, unread = learning_cycle.read_hand_over(development._session_dir(where, "0041") / "actor_out", learning_cycle.PROPOSAL_FILE)
    assert unread == [] and refusals(designed, trials_left=2) == []
    trial = designed["trials"][0]
    assert learning_cycle.feasibility_refusals(trial, learning_cycle.realise(FakeWorld(), trial)) == []
    public_record(where.public / "v03")
    log.add("check_run", chosen_by="proposer:0041", evidence=["curator:0040 k-prop"], check="k-prop", run="v03", version="candidate", trial=trial["name"])
    routed["k-prop"].update(status="run", candidate=candidate_told, trials=[{**trial, "name": "v03"}], runs=[
        {"name": "v03", "task": "bowl", "case": "v03", "scene": "set up by the host for this check", "version": "candidate", "completed": True, "contradicted": True, "skill": {"selected": 1, "executed": 1, "verified": 0}},
    ])
    routed["k-exis"]["candidate"] = candidate_told

    # 5. The results go back to the Curator that asked, and to no one else: the rule opens no session of the Actor for the trial.
    pending = {"adaptations": [], "to_run": [], "to_design": [], "unreturned": ["k-exis", "k-eval", "k-prop"]}
    step = learning_cycle.next_step(state(verification=pending, **more))
    assert step["role"] == "curator" and step["trigger"] == "verification_results" and step["checks"] == ["k-exis", "k-eval", "k-prop"]
    verification = {
        "results": list(routed.values()), "records": {name: where.public / name for name in ("v01", "v02", "v03")}, "feedback": {"v01": True, "v02": True, "v03": True},
        "proposals": {"k-prop": designed},
    }
    verdicts = [
        {"check": "k-exis", "decision": "retain", "why": "the record ran other code; the evaluator's run of this code answers the question instead"},
        {"check": "k-eval", "decision": "retain", "why": "the candidate's run ended as predicted"},
        {"check": "k-prop", "decision": "narrow", "why": "with the cheese beside the place the skill ended otherwise than predicted: the entry holds for a clear place only"},
    ]
    final = curation(entries=asked["entries"], verdicts=verdicts)
    last = {**limits, "sessions_after_this": 0, "proposer_requests": 0}
    handed, revised = curator_session(
        "0042", final, _write("/work/out/package/README.md", README + "\nHolds for a clear place only.\n"), trigger="verification_results", previous_out=out, verification=verification,
        limits=last, used_ids=("k-exis", "k-eval", "k-prop"),
    )
    index = (development._workspace(where, "0042") / "verification" / "index.md").read_text()
    assert "Records of another implementation of the skill (they do not answer for this one): `b1`." in index and "| `v03` | bowl | `v03` |" in index
    found = learning_cycle.curation_refusals(
        handed, parent_dir=root / "L0" / "package", candidate_dir=revised / "package", records=("b1", "v01", "v02", "v03"), tasks=("bowl",),
        package_refusals=shared_round.package_refusals(revised / "package", TOOLS), cases={"bowl": ("d1", "v03")}, limits=last, returned=("k-exis", "k-eval", "k-prop"),
        used_ids=("k-exis", "k-eval", "k-prop"), previous_dir=out / "package",
    )
    assert found == [] and library.snapshot_sha256(revised / "package") != library.snapshot_sha256(out / "package")
    for told in handed["verdicts"]:
        log.add("verdict", chosen_by="curator:0042", evidence=["v01", "v02", "v03"], check=told["check"], decision=told["decision"], why=told["why"])

    # 6. A hand-over that asks for no check is final: the host's publication rule decides, and the earlier version stays.
    assert learning_cycle.route_checks(handed, candidate=proposed, published=published, traces=traces, limits=last) == []
    assert learning_cycle.next_step(state(candidate_awaiting_checks=True, **more))["step"] == "host_checks"
    settled = library.settle_candidate(
        root, name="c2", version="L1", parent="L0", package_dir=revised / "package", proposal=handed, proposed_by={"role": "curator", "session": "0042"},
        static_refusals=found, acceptance=[run("bowl", "d1", True, True), run("bowl", "v03", None, True)], regression=[run("bowl", "b1", True, True)], effects={"lower_arm": ["v01"]},
    )
    assert settled["decision"] == "publish" and library.current(root)["version"] == "L1" and library.read_version(root, "L0")["version"] == "L0"
    assert json.loads((root / "L1" / "release.json").read_text())["proposal"]["verdicts"] == verdicts
    log.add("candidate_settled", chosen_by="host", decision="publish", version="L1")

    seen = [json.loads(line)["when"] for line in (where.config / "sessions-seen.jsonl").read_text().splitlines()]
    assert seen == ["actor of Friday", "Curator of Friday", "Proposer of Friday", "Curator of Friday"]  # the one Actor session is the one before the loop
    steps = [entry["step"] for entry in log.entries()]
    assert steps == ["candidate", "check_routed", "check_routed", "check_routed", "check_run", "check_run", "check_run", "verdict", "verdict", "verdict", "candidate_settled"]
