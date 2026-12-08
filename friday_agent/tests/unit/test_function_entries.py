"""A function of the package that is no shared skill, and what a return to the Curator may carry (framework 0.39.0).

The user's instruction of 2026-12-03 00:54 CST (PROJECT.md D94): "Make the smallest host change needed to test this
candidate. Allow a Curator entry and its evaluation request to name a function in the frozen package. Bind the
verification record to the exact package, source file, function, and implementation that ran." And: "Confirm against
released L3 that `relocate_bottle` and `place_held_bottle` retain their existing evidence when that addition is
independent of them. Also test the converse on CPU: a change to a function or constant an old skill depends on must
prevent its old evidence from carrying over. Flag uncertain dependencies for review." The released library and the
candidate themselves are checked on the host; here are the rules, on made-up packages, tasks, runs and skills.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from friday_agent import cycle_core, learning_cycle, library, quality_feedback, shared_round, skill_package, transfer_round
from friday_agent.cycle_host import Cycle
from test_cycle_harness_2 import curator
from test_learning_cycle import CASES, LANGUAGE, LIMITS, SEALED, check, curation, digests, package  # noqa: F401 - `digests` is a fixture
from test_reuse_round import ARM, README, TOOLS

GRIP = '''GRIP_LIFT = 0.05
GRIP_STATE = {"looks": []}


def grip_look():
    return joints()


def grip_pinch(side):
    seen = grip_look()
    moved = turn(1, GRIP_LIFT)
    return ("held" if moved["status"] == "done" else "unknown"), {"seen": seen, "side": side}
'''


def with_module(tmp_path, name: str, *, arm: str = ARM, grip: str | None = GRIP, files=("arm.py", "grip.py"), readme: str = README):
    """A package of two files: the arm's, which the shared skill `raise_arm` runs, and a module beside it."""
    directory = package(tmp_path, name, arm=arm, readme=readme)
    if grip is not None:
        (directory / "grip.py").write_text(grip)
        (directory / "package.json").write_text(json.dumps({"name": "arm", "from_session": "0002", "files": list(files)}))
    return directory


# ---------------------------------------------------------------------------------- the identity of an implementation
def test_a_module_added_beside_a_skill_that_names_nothing_of_it_leaves_the_skills_identity_and_changes_the_packages(tmp_path):
    before, after = package(tmp_path, "L"), with_module(tmp_path, "c")

    assert library.implementation_sha256(after, "raise_arm") == library.implementation_sha256(before, "raise_arm")
    assert library.snapshot_sha256(after) != library.snapshot_sha256(before)      # the digest of the whole package tells the module
    told = library.dependencies(after, "raise_arm")
    assert told["is"] == "shared_skill" and told["files_with_a_function_reached"] == ["arm.py"] and told["files_with_none"] == ["grip.py"]
    assert told["left_out_by_file"] == {"grip.py": 2} and told["counted_from_files_with_no_function_reached"] == []
    # a package in which every file holds a function the skill reaches is counted as it always was: every statement of it
    assert library.dependencies(before, "raise_arm")["statements_left_out"] == 0


def test_a_change_of_a_function_or_of_a_constant_the_skill_depends_on_is_another_implementation(tmp_path):
    digest = library.implementation_sha256(with_module(tmp_path, "c"), "raise_arm")

    reached = with_module(tmp_path, "f", arm=ARM.replace('"steps " + str(moved.steps_executed)', '"steps: " + str(moved.steps_executed)'))
    constant = with_module(tmp_path, "k", arm=ARM.replace("RAISED = 0.04", "RAISED = 0.05"))
    assert library.implementation_sha256(reached, "raise_arm") != digest
    assert library.implementation_sha256(constant, "raise_arm") != digest
    # the module binds a name the files of the skill's functions bind: the skill may read another value, and it counts
    rebound = with_module(tmp_path, "r", grip='JOINTS = {"second": 5}\n' + GRIP)
    assert library.implementation_sha256(rebound, "raise_arm") != digest
    flagged = library.dependencies(rebound, "raise_arm")["counted_from_files_with_no_function_reached"]
    assert [(item["file"], item["line"], item["kind"]) for item in flagged] == [("grip.py", 1, "depends_on")] and "JOINTS" in flagged[0]["why"]
    # the module changes a function the skill reaches by defining nothing of that name, and still calls it: the skill's own code is what it was
    assert library.implementation_sha256(with_module(tmp_path, "g", grip=GRIP.replace("GRIP_LIFT = 0.05", "GRIP_LIFT = 0.07")), "raise_arm") == digest


def test_a_statement_of_the_module_that_is_not_an_assignment_of_a_literal_counts_and_is_flagged_for_review(tmp_path):
    digest = library.implementation_sha256(with_module(tmp_path, "c"), "raise_arm")
    for index, line in enumerate(('JOINTS["fourth"] = 3', "import os", "GRIP_TABLE = dict(a=1)", "GRIP_LIFT += 0.01", "GRIP_COPY = GRIP_LIFT")):
        uncertain = with_module(tmp_path, f"u{index}", grip=GRIP.replace("\n\n\ndef grip_look", f"\n{line}\n\n\ndef grip_look", 1))
        assert library.implementation_sha256(uncertain, "raise_arm") != digest, line
        flagged = library.dependencies(uncertain, "raise_arm")["counted_from_files_with_no_function_reached"]
        assert "uncertain" in [item["kind"] for item in flagged], line
    # what such a statement names is counted with it: the plain assignment it reads no longer stands apart
    told = library.dependencies(with_module(tmp_path, "t", grip=GRIP.replace("\n\n\ndef grip_look", "\nGRIP_COPY = GRIP_LIFT\n\n\ndef grip_look", 1)), "raise_arm")
    assert {(item["line"], item["kind"]) for item in told["counted_from_files_with_no_function_reached"]} == {(1, "depends_on"), (3, "uncertain")} and told["left_out_by_file"] == {"grip.py": 1}


def test_a_function_of_the_package_has_an_identity_by_the_same_rule_and_a_place(tmp_path):
    directory = with_module(tmp_path, "c")

    assert library.package_functions(directory)["grip_pinch"] == {"file": "grip.py", "file_sha256": hashlib.sha256(GRIP.encode()).hexdigest()}
    assert library.package_functions(directory)["turn"]["file"] == "arm.py"
    digest = library.function_sha256(directory, "grip_pinch")
    told = library.dependencies(directory, "grip_pinch")
    assert told["is"] == "function" and told["functions_reached"] == 4 and told["files_with_a_function_reached"] == ["arm.py", "grip.py"] and told["statements_left_out"] == 0
    # its own code, a function it reaches in the other file, a constant of either file: each is another implementation
    for changed in (with_module(tmp_path, "a", grip=GRIP.replace('"unknown"', '"not_held"')), with_module(tmp_path, "b", arm=ARM.replace('"steps " + str', '"steps: " + str')),
                    with_module(tmp_path, "d", grip=GRIP.replace("GRIP_LIFT = 0.05", "GRIP_LIFT = 0.07")), with_module(tmp_path, "e", arm=ARM.replace("RAISED = 0.04", "RAISED = 0.05"))):
        assert library.function_sha256(changed, "grip_pinch") != digest
    assert library.function_sha256(with_module(tmp_path, "h", grip="# a comment\n" + GRIP), "grip_pinch") == digest
    with pytest.raises(KeyError):
        library.function_sha256(directory, "no_such_function")
    with pytest.raises(KeyError):
        library.dependencies(directory, "no_such_function")


# ---------------------------------------------------------------------------------- the hand-over
def entry(**changes):
    told = {"skill": "grip_pinch", "change": "added", "supporting_records": ["b1"], "expected_effect": "the pinch of both tasks is sent by the shared function", "tested_limits": "no record ran it",
            "scope": "one thing, from one side", "status": "untested", "would_change": "a run in which it holds nothing"}
    told.update(changes)
    return told


def handed(tmp_path, told, candidate_dir, parent=None):
    parent = parent if parent is not None else (tmp_path / "parent" if (tmp_path / "parent").is_dir() else package(tmp_path, "parent"))
    return learning_cycle.curation_refusals(told, parent_dir=parent, candidate_dir=candidate_dir, records=("b1", "b2", "g1"), tasks=("bowl", "drawer"),
                                            package_refusals=shared_round.package_refusals(candidate_dir, TOOLS), cases=CASES, limits=LIMITS, second=True)


def test_an_entry_and_a_check_of_the_evaluator_may_name_a_function_of_the_package(tmp_path):
    candidate_dir = with_module(tmp_path, "c")
    told = curation(entries=[entry()], checks=[check("evaluator", skill="grip_pinch")])

    assert handed(tmp_path, told, candidate_dir) == []
    # the shared skill beside it is the published version's: it is not listed, and to list it unchanged is refused as before
    assert handed(tmp_path, {**told, "entries": [entry(), entry(skill="raise_arm", change="changed")]}, candidate_dir) == ["entry `raise_arm`: it is listed and is the published version's, unchanged"]


def test_a_name_that_is_neither_a_shared_skill_nor_a_function_of_the_package_is_still_refused(tmp_path):
    candidate_dir = with_module(tmp_path, "c")

    absent = handed(tmp_path, curation(entries=[entry(), entry(skill="grip_release")], checks=[check("evaluator", skill="grip_release")]), candidate_dir)
    assert "entry `grip_release`: the package shares no skill and defines no function of that name" in absent
    assert "check `k-eval`: `skill` is a shared skill of the package or of the published version, or a function one of them defines" in absent
    # a function the hand-over lists has to be what it says of it
    assert handed(tmp_path, curation(entries=[entry()]), with_module(tmp_path, "same", readme=README + "\nMore words.\n"), parent=with_module(tmp_path, "parent-with-it")) == [
        "entry `grip_pinch`: it is said added and version of the library before already defines a function of that name",
        "entry `grip_pinch`: it is listed and is the published version's, unchanged",
    ]
    gone = handed(tmp_path, curation(entries=[entry(change="withdrawn")]), with_module(tmp_path, "kept", readme=README + "\nMore words.\n"), parent=with_module(tmp_path, "parent-2"))
    assert "entry `grip_pinch`: it is said withdrawn and the package still defines the function" in gone
    changed = with_module(tmp_path, "changed", grip=GRIP.replace('"unknown"', '"not_held"'))
    assert handed(tmp_path, curation(entries=[entry(change="changed")]), changed, parent=with_module(tmp_path, "parent-3")) == []


def test_a_check_on_existing_evidence_about_a_function_is_refused_with_the_reason(tmp_path):
    refused = handed(tmp_path, curation(entries=[entry()], checks=[check("existing_evidence", skill="grip_pinch")]), with_module(tmp_path, "c"))
    assert refused == ["check `k-exis`: `grip_pinch` is a function of the package and no shared skill. The planner's rows, which `existing_evidence` is read from, tell nothing of a function: put the check to the `evaluator`"]


def test_an_entry_that_names_a_function_is_supported_once_a_record_shows_the_same_code_on_a_call_stack():
    trace = {"skills": {}, "implementations": {}, "function_implementations": {"grip_pinch": "d1"}, "function_calls": {"grip_pinch": 3}}
    assert learning_cycle.entry_status("grip_pinch", identity="d1", traces={"r1": trace}) == "supported"
    assert learning_cycle.entry_status("grip_pinch", identity="d2", traces={"r1": trace}) == "untested"                                 # a record of other code
    assert learning_cycle.entry_status("grip_pinch", identity="d1", traces={"r1": {**trace, "function_calls": {"grip_pinch": 0}}}) == "untested"   # defined, and not shown running
    assert learning_cycle.entry_status("grip_pinch", identity="d1", traces={"r1": {"skills": {}, "implementations": {}}}) == "untested"            # a trace that tells nothing of functions
    said = [entry(status="supported")]
    assert learning_cycle.status_refusals(said, candidate={"grip_pinch": "d1"}, traces={"r1": trace}) == []
    assert "an entry no record ran is `untested`" in learning_cycle.status_refusals(said, candidate={"grip_pinch": "d2"}, traces={"r1": trace})[0]


# ---------------------------------------------------------------------------------- what a record shows of a function
def origin(call, tool, step, *frames):
    return {"record": "event", "event": "call_origin", "call_index": call, "tool": tool, "step_index": step, "by": [list(frame) for frame in frames]}


def planner(told):
    return {"record": "event", "event": "skill_search", "planner": told}


def steps(call, count):
    return [{"record": "step", "phase": "action", "call_index": call} for _ in range(count)]


PROGRAM = "def place_execute(facts, binding):\n    state, told = grip_pinch(0)\n    return {\"status\": \"done\"}\n"


def test_the_record_of_a_function_is_the_tool_calls_made_with_it_on_the_call_stack(tmp_path):
    source = skill_package.assemble(with_module(tmp_path, "c"), PROGRAM)
    line = {name: next(number for number, text in enumerate(source.splitlines(), start=1) if text.startswith(f"def {name}(")) for name in ("joints", "turn", "grip_look", "grip_pinch", "place_execute")}
    rows = [
        origin(0, "get_robot_state", 0, ("observe", line["joints"] + 1)),
        planner({"kind": "step_start", "skill": "place", "index": 0}),
        origin(1, "get_robot_state", 0, ("place_execute", line["place_execute"] + 1), ("grip_pinch", line["grip_pinch"] + 1), ("grip_look", line["grip_look"] + 1), ("joints", line["joints"] + 1)),
        origin(2, "get_robot_state", 0, ("place_execute", line["place_execute"] + 1), ("grip_pinch", line["grip_pinch"] + 2), ("turn", line["turn"] + 1), ("joints", line["joints"] + 1)),
        origin(3, "move_to_joints", 0, ("place_execute", line["place_execute"] + 1), ("grip_pinch", line["grip_pinch"] + 2), ("turn", line["turn"] + 3)),
        *steps(3, 12),
        origin(4, "move_to_joints", 12, ("place_execute", line["place_execute"] + 2)),
        *steps(4, 5),
        planner({"kind": "step", "skill": "place", "execution": {"status": "done"}, "judgement": "as_predicted"}),
    ]

    told = skill_package.function_record(rows, source, "grip_pinch")

    assert (told["calls_with_an_origin"], told["tool_calls"], told["control_steps"]) == (5, 3, 12) and told["by_tool"] == {"get_robot_state": 2, "move_to_joints": 1}
    assert told["by_part"] == {"package/grip.py": 3} and (told["first_step"], told["last_step"]) == (0, 12)
    assert told["under"] == [{"skill": "place", "index": 0, "status": "done", "judgement": "as_predicted", "tool_calls": 3, "control_steps": 12}]
    assert skill_package.function_record(rows, source, "grip_release")["tool_calls"] == 0
    assert skill_package.part_digest(source, "grip.py") == hashlib.sha256(GRIP.encode()).hexdigest() and skill_package.part_digest(source, "other.py") is None
    # a part that defines a function of that name again runs its own: the frame is in the program, and that is told
    again = skill_package.assemble(with_module(tmp_path, "d"), PROGRAM + "\n\ndef grip_pinch(side):\n    return \"held\", {\"own\": joints()}\n")
    own = next(number for number, text in enumerate(again.splitlines(), start=1) if text.startswith("def grip_pinch(") and number > again.splitlines().index(skill_package.MARK_PROGRAM))
    assert skill_package.function_record([origin(0, "get_robot_state", 0, ("grip_pinch", own + 1), ("joints", line["joints"] + 1))], again, "grip_pinch")["by_part"] == {"program.py": 1}


def function_told(**changes):
    told = {
        "function": "grip_pinch", "package": "c1", "package_snapshot_sha256": "a" * 64, "defined_in_the_package": True, "file": "grip.py", "file_sha256": "b" * 64, "file_that_ran_sha256": "b" * 64,
        "implementation_sha256": "c" * 64, "calls_with_an_origin": 40, "defined_again_by_the_part": False, "tool_calls": 3, "control_steps": 12, "by_tool": {"get_robot_state": 2, "move_to_joints": 1},
        "first_step": 100, "last_step": 112, "under": [{"skill": "place", "index": 0, "status": "done", "judgement": "as_predicted", "tool_calls": 3, "control_steps": 12}],
    }
    told.update(changes)
    return told


def results():
    asked = check("evaluator", skill="grip_pinch")
    quality = {"1": "met", "2": "undetermined"}
    common = {"task": "bowl", "case": "d1", "scene": "a start of the benchmark, as it is", "completed": True, "contradicted": False, "quality": quality, "skill": {"selected": 0, "executed": 0, "verified": 0},
              "skills": {"place": {"available": False, "selected": 1, "executed": 1, "verified": 1}}}
    return [{**{key: asked[key] for key in ("id", "skill", "route", "question", "prediction", "would_change")}, "status": "run", "candidate": {"label": "c1", "snapshot_sha256": "a" * 64}, "runs": [
        {**common, "name": "v01", "version": "candidate", "part": "a copy adapted to the candidate (session 0071)", "function": function_told()},
        {**common, "name": "v02", "version": "published", "part": "the part as it runs now (session 0061)", "function": {"function": "grip_pinch", "package": "L3-p", "package_snapshot_sha256": "d" * 64, "defined_in_the_package": False}},
    ]}]


def test_what_comes_back_of_a_check_about_a_function_tells_the_package_the_file_the_code_and_the_calls():
    index = learning_cycle.verification_text(results(), second=True)

    assert "## Check `k-eval`: function `grip_pinch` of the package (no shared skill), route `evaluator`" in index
    assert "A check may be about **a function of the package that is no shared skill**" in index and "`selected`, `executed` and `verified` do not apply to it" in index
    assert "| `v01` | bowl | `d1` | a start of the benchmark, as it is | candidate | a copy adapted to the candidate (session 0071) | 3 | 12 | no | yes | met | undetermined |" in index
    assert "| `v02` | bowl | `d1` | a start of the benchmark, as it is | published | the part as it runs now (session 0061) | 0 | 0 | no | yes | met | undetermined |" in index
    assert ("- `v01`: skills executed: `place` (1 of 1 verified). `grip_pinch` ran from `grip.py` (sha256 bbbbbbbbbbbb) of the package `c1`; the identity of its code is cccccccccccc. "
            "Tool calls with it on the call stack: 3 (`get_robot_state` 2, `move_to_joints` 1), sending 12 control step(s), from control step 100 to 112; "
            "under `place`: 3 tool call(s), 12 control step(s), and the planner closed that step `done`, judged `as_predicted`.") in index
    assert "- `v02`: skills executed: `place` (1 of 1 verified). The package that ran (`L3-p`) defines no function `grip_pinch`." in index
    # a function that is defined and not shown running, with and without call stacks in the record, and one the part defines again
    assert "No tool call of the run was made with it on the call stack: the record does not show it running." in learning_cycle.function_line(function_told(tool_calls=0, control_steps=0, under=[]))
    assert "The part of the task defines a function of that name again, and that definition is the one that ran." in learning_cycle.function_line(function_told(tool_calls=0, under=[], defined_again_by_the_part=True))
    assert "The record names no call stack, so it does not show whether the function ran." in learning_cycle.function_line(function_told(calls_with_an_origin=0, tool_calls=0))
    assert "The source that ran names another digest for that file." in learning_cycle.function_line(function_told(file_that_ran_sha256="e" * 64))
    # a check about a shared skill comes back as it did
    plain = learning_cycle.verification_text([{**results()[0], "skill": "lower_arm", "runs": [{key: value for key, value in run.items() if key != "function"} for run in results()[0]["runs"]]}], second=True)
    assert "## Check `k-eval`: skill `lower_arm`, route `evaluator`" in plain and "no shared skill" not in plain and "| selected | executed | verified (the program's own check) |" in plain


# ---------------------------------------------------------------------------------- what a return may carry
QUESTION = ("explain which of your predictions held, which were contradicted, what scope the evidence supports, and whether you would propose a repair. "
            "If you propose one: what you would change, and what observable result you predict on the failing start.")
NOTES = ("Your last session reached its token limit while it was writing `/work/out/curation.json`.", "The candidate you handed over stays frozen as it was tested.")


def test_the_form_tells_every_session_that_an_entry_and_a_check_may_name_a_function_of_the_package():
    for text in (curator(trigger="local_revision_may_transfer", second=True), curator(trigger="local_revision_may_transfer")):
        assert "An entry may also name a function of the package that is no shared skill: something a skill of a task's own calls,\n    which the planner does not select." in text
        assert "function of the package that is no shared skill; a check about one is put to the `evaluator`" in text


def test_the_task_of_a_return_says_what_it_was_given_beside_the_results_and_what_becomes_of_a_change():
    limits = {"runs": 8, "proposer_requests": 0, "sessions_after_this": 0, "adaptations": 0, "revised_candidate": "awaits_validation"}
    text = curator(trigger="verification_results", returned=("k-eval",), second=True, limits=limits, asked=True, observations=True, restored_answers=7, revision_awaits_approval=True)
    plain = curator(trigger="verification_results", returned=("k-eval",), second=True, limits=limits)

    assert learning_cycle.REVISION_AWAITS_APPROVAL in text and "that candidate stays frozen as it was tested" in text
    assert "the change, its retest and its cost go to the user for approval" in text and "runs none of it and adapts no\npart to it in this cycle" in text
    assert "whether it is validated is decided after the cycle" in plain and learning_cycle.REVISION_AWAITS_APPROVAL not in plain
    assert "`verification/observations.md` holds what the host established about each run of the checks independently of what the\nprogram concluded, and says how." in text
    assert "`quality.md` holds 7 answer(s) that were on record before your last session and were not in the `quality.md` that\nsession was given: a fault of the host." in text
    assert "`question.md` holds what the user asks of this session and what the host has to tell you of your last hand-over, and\n`/work/out/answer.md` the answer you wrote before you opened this file. Leave it as you wrote it." in text
    for words in ("observations.md", "question.md", "answer.md", "a fault of the host"):
        assert words not in plain, words
    for more in ({"asked": True}, {"observations": True}, {"restored_answers": 1}, {"revision_awaits_approval": True}):
        with pytest.raises(ValueError, match="belong to a session that is returned results"):
            curator(trigger="local_revision_may_transfer", second=True, **more)


def test_the_question_of_a_return_is_the_registered_one_with_the_hosts_notes_and_the_list_of_what_came_back():
    text = learning_cycle.return_question_text(question=QUESTION, notes=NOTES, observations=True, restored_answers=7, second=True, third=True)

    assert f"The user asks:\n\n> {QUESTION}\n" in text and "The checks you asked for in your last session have come back." in text
    assert "What the host has to tell you of your last hand-over:\n\n- Your last session reached its token limit" in text and "- The candidate you handed over stays frozen as it was tested.\n" in text
    assert "Write your answer to `/work/out/answer.md`, in your own words, before you open `/work/task.md`. Its form is yours." in text
    for name in ("verification/index.md", "verification/adapters.md", "verification/observations.md", "verification/records/", "verification/trajectories/", "quality.md", "previous/curation.json"):
        assert name in text, name
    assert "among them 7 that were on record before your last session" in text
    bare = learning_cycle.return_question_text(question=QUESTION)
    assert "What the host has to tell you" not in bare and "observations.md" not in bare and "quality.md" not in bare and f"> {QUESTION}\n" in bare


def test_an_answer_that_was_restored_says_since_when_it_was_on_record():
    answers = [{"run": "b1", "principle": 2, "answer": "violated", "since": "2026-12-01 14:20 CST, in the cycle c32 (restored)"}, {"run": "v01", "principle": 1, "answer": "met"}]
    text = quality_feedback.answers_text(answers)

    assert "| run | principle | answer | on record since |" in text and "| `b1` | 2 | violated | 2026-12-01 14:20 CST, in the cycle c32 (restored) |" in text and "| `v01` | 1 | met | this cycle |" in text
    assert "An answer marked `restored` was on record before your last session" in text and "a fault of the host, not a new answer" in text
    plain = quality_feedback.answers_text([{"run": "v01", "principle": 1, "answer": "met"}])
    assert "| run | principle | answer |\n|---|---|---|\n| `v01` | 1 | met |" in plain and "on record since" not in plain and "restored" not in plain


def test_a_return_is_given_the_question_first_the_hosts_observations_and_the_marked_answers(tmp_path, digests):  # noqa: F811
    library_dir, changed = package(tmp_path, "L0-package"), with_module(tmp_path, "c")
    made = tmp_path / "handed"
    made.mkdir()
    (made / "package").symlink_to(changed, target_is_directory=True)
    (made / learning_cycle.CURATION_FILE).write_text(json.dumps(curation(entries=[entry()], checks=[check("evaluator", skill="grip_pinch")])))
    part = tmp_path / "part"
    part.mkdir()
    for name in transfer_round.FRIDAY_OUT:
        (part / name).write_text(f"# {name}\n")
    fields = dict(
        version="L0", library_dir=library_dir, tasks={"bowl": {"language": LANGUAGE, "part": part, "records": {"b1": tmp_path / "public" / "b1"}, "feedback": {"b1": True}}},
        traces={}, skill_guide="# The guide\n", trigger="verification_results", history=("L0: as registered",), allowance_tokens=700_000, forbidden=SEALED,
        cases={"bowl": {"d1": {"scene": "a start of the benchmark, as it is", "runs": ["b1"]}}}, limits={"runs": 8, "proposer_requests": 0, "sessions_after_this": 0, "adaptations": 0, "revised_candidate": "awaits_validation"},
        used_ids=("k-eval",), second=True,
        answers=[{"run": "b1", "principle": 2, "answer": "violated", "since": "2026-12-01 14:20 CST, in the cycle c32 (restored)"}, {"run": "v01", "principle": 1, "answer": "met"}],
    )
    verification = {"results": results(), "records": {name: tmp_path / "public" / name for name in ("v01", "v02")}, "feedback": {"v01": True, "v02": True}}
    observed = "# What the host established about the runs of your checks\n\n| run | attempt | the thing left its support and stayed with the hand |\n|---|---|---|\n| `v01` | 1 | yes |\n"

    told = learning_cycle.prepare_curator(workspace=tmp_path / "workspaces" / "dev-0072-actor", session_dir=tmp_path / "host_only" / "dev" / "0072", session="0072", previous_out=made, verification=verification,
                                          question=QUESTION, host_notes=NOTES, observations=observed, restored_answers=1, revision_awaits_approval=True, **fields)

    work = Path(told["workspace"])
    assert (work / "verification" / "observations.md").read_text() == observed
    assert (work / "question.md").read_text() == learning_cycle.return_question_text(question=QUESTION, notes=NOTES, observations=True, restored_answers=1, second=True)
    assert told["session_prompts"]["prompt"] == learning_cycle.CONTINUATION_PROMPT
    assert told["return_extras"] == {"question": QUESTION, "host_notes": list(NOTES), "observations_sha256": hashlib.sha256(observed.encode()).hexdigest(), "restored_answers": 1, "revision_awaits_approval": True}
    assert "| `b1` | 2 | violated | 2026-12-01 14:20 CST, in the cycle c32 (restored) |" in (work / "quality.md").read_text()
    text = (work / "task.md").read_text()
    assert learning_cycle.REVISION_AWAITS_APPROVAL in text and "`verification/observations.md` holds what the host established" in text and "`quality.md` holds 1 answer(s) that were on record before your last session" in text
    assert "function `grip_pinch` of the package (no shared skill)" in (work / "verification" / "index.md").read_text()
    assert sorted(path.name for path in (work / "out").iterdir()) == ["package"]                 # the answer and the form are the session's to write
    # a return without them is what it was: no question file, the ordinary prompt
    plain = learning_cycle.prepare_curator(workspace=tmp_path / "workspaces" / "dev-0073-actor", session_dir=tmp_path / "host_only" / "dev" / "0073", session="0073", previous_out=made, verification=verification, **fields)
    assert not (Path(plain["workspace"]) / "question.md").exists() and not (Path(plain["workspace"]) / "verification" / "observations.md").exists()
    assert plain["session_prompts"]["prompt"] == learning_cycle.PROMPT and "return_extras" not in plain
    # a session that is returned nothing is given none of it
    with pytest.raises(ValueError, match="belong to a session that is returned results"):
        learning_cycle.prepare_curator(workspace=tmp_path / "w2", session_dir=tmp_path / "s2", session="0074", question=QUESTION, **{**fields, "trigger": "local_revision_may_transfer"})
    assert not (tmp_path / "w2").exists()


# ---------------------------------------------------------------------------------- the driver's steps
def cycle_on(tmp_path, *, terms=None, state=None, registered=None):
    """A driver on a root of its own, with the least a registration and a state hold for these steps."""
    root = tmp_path / "root"
    host = root / "host_only"
    (host / "cycle-t").mkdir(parents=True, exist_ok=True)
    registration = host / "registration-t.json"
    registration.write_text(json.dumps({"tag": "t", "cycle_dir": "cycle-t", "learning_task": {"name": "bowl"}, "cycle_harness": 3, **(registered or {})}))
    if terms is not None:
        (host / "registration-t.addendum-1.json").write_text(json.dumps({"addendum": 1, "host_sha256": "0" * 64, "terms": terms}))
    made = Cycle(registration, root=root, config=tmp_path / "config", ledger=tmp_path / "ledger.jsonl")
    if state is not None:
        (made.cycle / "state.json").write_text(json.dumps(state))
    return made


def test_an_addendum_adds_terms_the_registration_does_not_hold_and_replaces_none(tmp_path):
    made = cycle_on(tmp_path, terms={"revision_after_checks": "the_users_approval", "return_to_the_curator": {"question": QUESTION}})
    assert made.reg()["revision_after_checks"] == "the_users_approval" and made.reg()["return_to_the_curator"] == {"question": QUESTION} and made.reg()["tag"] == "t"
    # Framework 0.42.2 adds two terms to those of 0.39.0: the rule of an identity and the ideas that come late.
    # Framework 0.42.3 adds a third: a claim of scope about a function entry.
    assert set(cycle_core.ADDENDUM_TERMS) == {"revision_after_checks", "return_to_the_curator", "recovered_hand_overs", "stop_safety_tokens", "identity_rule", "late_ideas", "function_scopes"}
    late = cycle_on(tmp_path / "late", terms={"identity_rule": "named", "late_ideas": True, "function_scopes": True})
    assert late.identity_rule == "named" and late.late_ideas is False and late.function_scopes is False and made.identity_rule == "all"       # the two hold for a cycle of the fourth version only
    for terms in ({"tag": "other"}, {"limits": {"sessions": {"curator": 9}}}, {"scoring": {}}):
        with pytest.raises(cycle_core.Refused, match="an addendum adds one of"):
            cycle_on(tmp_path / str(len(str(terms))), terms=terms)
    with pytest.raises(cycle_core.Refused, match="replaces none"):
        cycle_on(tmp_path / "held", terms={"revision_after_checks": "the_users_approval"}, registered={"revision_after_checks": "recheck"})


def test_a_session_is_stopped_while_the_registered_safety_is_left_of_what_formal_work_holds(tmp_path):
    from types import SimpleNamespace

    def margin(room, **registered):
        made = cycle_on(tmp_path / f"m{room}-{len(registered)}", registered={"allowances_tokens": {"actor": 700_000, "curator_return": 700_000}}, terms=registered or None)
        made.ledger = lambda: SimpleNamespace(room_tokens=lambda account=None: room, scopes={})
        return made.stop_margin("curator_return")

    # while more than the safety is left beside the allowance, a session may use its allowance, as before
    assert margin(2_107_422, stop_safety_tokens=60_000) == margin(2_107_422) == 1_407_422
    assert margin(760_000, stop_safety_tokens=60_000) == margin(760_000) == 60_000
    # when less is left, the session is stopped with the safety still there: the message that crosses the line stays within formal work
    assert margin(712_000, stop_safety_tokens=60_000) == 60_000 and margin(712_000) == 12_000
    assert margin(650_000, stop_safety_tokens=60_000) == 60_000 and margin(650_000) == 0


def stream_of(path: Path, *lines) -> None:
    path.write_text("".join(json.dumps(line) + "\n" for line in lines))


def write_call(name, content, identity):
    return {"type": "assistant", "message": {"content": [{"type": "text", "text": "writing"}, {"type": "tool_use", "id": identity, "name": "Write", "input": {"file_path": f"/work/out/{name}", "content": content}}]}}


def result_of(identity):
    return {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": identity, "content": "written"}]}}


def test_a_file_of_a_hand_over_is_restored_from_the_last_call_of_the_sessions_stream_that_never_ran(tmp_path):
    form = json.dumps(curation(entries=[entry()]), indent=1)
    digest = hashlib.sha256(form.encode()).hexdigest()
    named = {"0069": {"file": "curation.json", "sha256": digest, "why": "the session was stopped at its token limit while it wrote the file"}}
    made = cycle_on(tmp_path, terms={"recovered_hand_overs": named}, state={"open_session": {"role": "curator", "session": "0069"}})
    out = made.out_dir("0069")
    (out / "package").mkdir(parents=True)
    (out / "package" / "grip.py").write_text(GRIP)
    (out / "answer.md").write_text("What I would take forward.\n")
    stream = tmp_path / "stream.jsonl"
    (made.dev / "0069" / "session.json").write_text(json.dumps({"stream": str(stream), "status": "stopped_before_allowance"}))
    kept = {path.name: path.read_bytes() for path in (out / "answer.md", out / "package" / "grip.py")}

    # the call ran: the file it wrote would be the session's own, and nothing is recovered
    stream_of(stream, write_call("curation.json", form, "t1"), result_of("t1"))
    with pytest.raises(cycle_core.Refused, match="has a result in its stream"):
        made.hand_over_recover("0069")
    # no such call; and a call whose content is not the registered one
    stream_of(stream, write_call("answer.md", "x", "t0"), result_of("t0"))
    with pytest.raises(cycle_core.Refused, match="holds no call that writes /work/out/curation.json"):
        made.hand_over_recover("0069")
    stream_of(stream, write_call("curation.json", form + " ", "t2"))
    with pytest.raises(cycle_core.Refused, match="the registration names"):
        made.hand_over_recover("0069")
    assert not (out / "curation.json").exists()

    # an earlier draft that ran, then the last call, which the stop pre-empted: the last is the one
    stream_of(stream, write_call("answer.md", "x", "t0"), result_of("t0"), write_call("curation.json", "{}", "t1"), result_of("t1"), write_call("curation.json", form, "t3"))
    told = made.hand_over_recover("0069")

    assert (out / "curation.json").read_bytes() == form.encode() and told["sha256"] == digest and told["bytes"] == len(form.encode()) and told["tool_use_id"] == "t3"
    assert {path.name: path.read_bytes() for path in (out / "answer.md", out / "package" / "grip.py")} == kept               # nothing else of the hand-over is touched
    record = json.loads((made.cycle / "curation" / "0069.recovered.json").read_text())
    assert record["the_call_has_a_result"] is False and record["calls_that_write_the_file"] == 2 and record["session_status"] == "stopped_before_allowance" and sorted(record["handed_over_as_it_was"]) == ["answer.md", "package/grip.py"]
    logged = made.log().entries()[-1]
    assert (logged["step"], logged["chosen_by"], logged["session"], logged["sha256"]) == ("hand_over_recovered", "user", "0069", digest)
    with pytest.raises(cycle_core.Refused, match="nothing is recovered over a file that is there"):
        made.hand_over_recover("0069")
    # a session the registration does not name, and one that is not open
    with pytest.raises(cycle_core.Refused, match="names no hand-over of session 0070"):
        made.hand_over_recover("0070")
    closed = cycle_on(tmp_path / "closed", terms={"recovered_hand_overs": named}, state={"open_session": None})
    with pytest.raises(cycle_core.Refused, match="is not the open session"):
        closed.hand_over_recover("0069")


def test_the_answers_of_the_cycle_that_is_continued_are_restored_with_the_time_each_was_put_on_record(tmp_path):
    state = {"continuation": {"session": "0068", "from_cycle": "cycle-s"}, "runs": {"b1": {}, "b2": {}, "v9": {}}, "quality": {"requests": [], "answers": {"v9": {"1": "met"}}, "pending": []}}
    made = cycle_on(tmp_path, state=state, registered={"history_cycles": [{"dir": "cycle-s", "tag": "c32", "task": "bowl"}]})
    earlier = made.host / "cycle-s"
    earlier.mkdir()
    (earlier / "state.json").write_text(json.dumps({"quality": {"answers": {"b1": {"1": "met", "2": "violated"}, "b2": {"2": "undetermined"}, "x7": {"1": "met"}, "v9": {"1": "violated"}}}}))
    log = learning_cycle.CycleLog(earlier / "cycle.jsonl")
    for run, principle in (("b1", 1), ("b1", 2), ("b2", 2), ("b1", 2)):
        log.add("quality_answered", chosen_by="rule", evidence=[run], run=run, principle=principle, answer="-")
    first = {(entry["run"], str(entry["principle"])): entry["time"] for entry in reversed(log.entries())}

    told = made.answers_restore()

    assert told == {"restored": 3, "runs": 2, "not_on_this_record": 1, "already_on_record": 1}
    book = made.load()["quality"]
    assert book["answers"] == {"v9": {"1": "met"}, "b1": {"1": "met", "2": "violated"}, "b2": {"2": "undetermined"}}        # as they stand; this cycle's own answer is left
    import time as clock
    assert book["since"]["b1"]["2"] == clock.strftime("%Y-%m-%d %H:%M %Z", clock.localtime(first[("b1", "2")])) + ", in the cycle c32 (restored)"
    assert "v9" not in book["since"] and set(book["since"]) == {"b1", "b2"}
    given = made.answers_for(made.load(), {"b1": "b1", "v9": "v9"}, marked=True)
    assert [item.get("since") is not None for item in given] == [True, True, False] and all("since" not in item for item in made.answers_for(made.load(), {"b1": "b1"}))
    logged = made.log().entries()[-1]
    assert (logged["step"], logged["chosen_by"], logged["answers"], logged["evidence"]) == ("answers_restored", "user", 3, ["b1", "b2"])
    assert made.answers_restore()["restored"] == 0                                                 # done once: what is on record is left
    with pytest.raises(cycle_core.Refused, match="continues from a hand-over of an earlier cycle"):
        cycle_on(tmp_path / "plain", state={"runs": {}}).answers_restore()


def test_a_candidate_revised_after_its_checks_is_not_rechecked_when_the_registration_leaves_it_to_the_user(tmp_path):
    state = {"to_run": [], "refusals": [], "part": "0061", "awaiting_validation": {"package": "t-c2"}}
    stop = cycle_on(tmp_path, terms={"revision_after_checks": "the_users_approval"}, state=state).next_step()
    assert stop["step"] == "stop" and "`t-c2` awaits validation" in stop["why"][0]
    recheck = cycle_on(tmp_path / "third", state=state).next_step()
    assert recheck["step"] == "recheck" and recheck["package"] == "t-c2"


def test_what_is_read_of_one_run_and_one_function_is_read_once_in_a_step_and_handed_out_as_a_copy():
    # Framework 0.45.0: the records of a run do not change within a step of the host, so the reading of one run and one function is made once.
    from friday_agent.cycle_core import Core

    made: list = []

    class Host(Core):
        def __init__(self) -> None:      # no registration is read: the reading itself is stood in for
            pass

        def _function_use(self, run, info, function):
            made.append((run, function))
            return {"function": function, "package": info["package"], "tool_calls": 1, "under": [{"skill": "act"}]}

    host = Host()
    first = host.function_use("r1", {"package": "p-c1"}, "lib_check")
    first["under"].append("changed by the caller")
    again = host.function_use("r1", {"package": "p-c1"}, "lib_check")
    assert made == [("r1", "lib_check")] and again == {"function": "lib_check", "package": "p-c1", "tool_calls": 1, "under": [{"skill": "act"}]}
    host.function_use("r1", {"package": "p-c1"}, "lib_other")
    host.function_use("r2", {"package": "p-c1"}, "lib_check")
    assert made == [("r1", "lib_check"), ("r1", "lib_other"), ("r2", "lib_check")] and callable(host._function_use)
