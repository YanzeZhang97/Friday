"""A cycle that continues from a hand-over of the Curator (framework 0.38.0): its rule, its texts, its workspace.

The user's instruction of 2026-12-02 13:42 CST (PROJECT.md D93): a continuation from the frozen hand-over of an earlier
session of the Curator is registered apart from the cycle that took that hand-over; the Curator is told that two
adaptations, matched runs and feedback are available and is asked one neutral question, which it answers in its own
words before it opens the form. The steps of the driver on a run root are exercised by the CPU acceptance on the host;
here are the fixed rule, the texts and the workspace.

The tasks, the runs, the skills and the instructions of these tests are made up.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from friday_agent import cycle_three, learning_cycle, library, transfer_round
from test_cycle_harness_2 import curator, rule_state
from test_learning_cycle import LANGUAGE, SEALED, candidate, check, curation, digests, package  # noqa: F401 - `digests` is a fixture

QUESTION = (
    "Given the evidence available to you and the opportunity to test an idea in two source tasks, what, if anything, would you take forward for verification? "
    "Identify the tasks, describe what you would test, and give your reason. If you would keep the behavior local, explain why."
)
# What the form of a hand-over calls the things a Curator can share or decide: none of it is in the text that comes before the form.
FORM_WORDS = (*learning_cycle.CURATOR_DECISIONS, *learning_cycle.DISPOSITIONS, *learning_cycle.ENTRY_STATUS, "a skill, a condition, a check", "`entries`", "`considered`", "`checks`", "`adaptations`", "`comparison`", "status")


def test_the_users_question_is_asked_word_for_word_and_the_text_beside_it_names_no_kind_of_candidate():
    assert learning_cycle.CONTINUATION_QUESTION == QUESTION
    text = learning_cycle.question_text(tasks=("bowl", "drawer"), second=True, third=True)

    assert f"> {QUESTION}\n" in text
    # what is available now, in the user's terms: two adaptations, matched runs, and what they show comes back
    assert "the parts of two source tasks adapted to what you propose, each on a copy of\nits own" in text and "matched runs made from development starts" in text
    assert "What the runs show comes back to you in a further session of yours." in text
    # the answer is its own, written before the form is opened
    assert "Write your answer to `/work/out/answer.md`, in your own words, before you open `/work/task.md`. Its form is yours." in text
    for name in ("previous/curation.json", "tasks/<task>/", "`bowl`, `drawer`", "library/", "skill_guide.md", "history.md", "local_skills.md", "invocations.md", "pairs.md", "cases.md", "quality.md", cycle_three.CHALLENGES_FILE, cycle_three.SENDING_FILE, cycle_three.TRAJECTORIES_DIR):
        assert name in text, name
    lowered = text.lower()
    for word in FORM_WORDS:
        assert word.lower() not in lowered, word
    # the first version of the harness gives no history, no answers about quality and no exported record: the list names none
    first = learning_cycle.question_text(tasks=("bowl",))
    assert "history.md" not in first and "quality.md" not in first and cycle_three.TRAJECTORIES_DIR not in first and f"> {QUESTION}\n" in first


def test_the_prompt_of_a_continuation_asks_for_the_answer_before_the_task_is_opened():
    assert learning_cycle.CONTINUATION_PROMPT.splitlines() == [
        "Read /work/question.md first and do what it asks before you open /work/task.md.",
        "Then read /work/task.md and follow it. The files they name are in /work.",
        "When /work/out holds what the task asks for, stop.",
    ]
    assert learning_cycle.PROMPT.startswith("Read /work/task.md first and follow it.")   # every other session is opened as before


def test_the_task_of_a_continuation_says_what_it_continues_from_and_is_the_form_every_session_is_given():
    text = curator(trigger="continuation", continues=True, second=True, limits={"runs": 8, "proposer_requests": 0, "sessions_after_this": 1, "adaptations": 2},
                   triggers={"continuation": ["0001"], "local_revision_may_transfer": ["t"]})
    plain = curator(trigger="local_revision_may_transfer", second=True, limits={"runs": 8, "proposer_requests": 0, "sessions_after_this": 1, "adaptations": 2})

    assert "This session continues from the hand-over of your last session (`previous/curation.json`)." in text
    assert "`question.md` holds the question the user asks of this session, and\n`/work/out/answer.md` the answer you wrote before you opened this file." in text
    assert "This holds as well: The part of a task was revised on its own records since the library was last published" in text
    assert "## What you continue from" in text and "- `/work/out/package/`: the package you handed over last, for you to change." in text
    assert "Leave `/work/out/answer.md` as you wrote it. Where what you hand over differs from that answer, say in `summary` how and why." in text
    assert "This session may ask for at most 8 run(s) of the evaluator in all" in text and "at most 0 trial request(s)" in text and "After this session 1 more session(s) of yours can be opened" in text
    assert "2 such session(s) can be opened in this cycle" in text
    # nothing came back to this session: no verdict is asked of it, and the form is the form of every session
    assert "## What came back" not in text
    for heading in ("## What you may decide", "## Your claims and how they are checked", "## What you hand over", "## How your proposal is used"):
        assert text.split(heading)[1].split("\n## ")[0] == plain.split(heading)[1].split("\n## ")[0], heading
    # every other trigger tells what it told
    assert "continues from" not in plain and "question.md" not in plain and "answer.md" not in plain

    with pytest.raises(ValueError, match="a hand-over that is continued is what opens a session on `continuation`"):
        curator(trigger="continuation")
    with pytest.raises(ValueError, match="a hand-over that is continued is what opens a session on `continuation`"):
        curator(trigger="local_revision_may_transfer", continues=True)


def test_the_fixed_rule_calls_the_curator_on_a_continuation_first_of_its_triggers():
    over = {"proposer_triggers": {}, "passes_left": 0, "trials_left": 0}
    step = learning_cycle.next_step(rule_state(**over, curator_triggers={"local_revision_may_transfer": ["t"], "continuation": ["0001"]}))
    assert (step["role"], step["trigger"], step["records"]) == ("curator", "continuation", ["0001"]) and list(step["triggers"]) == ["continuation", "local_revision_may_transfer"]
    assert learning_cycle.CURATOR_TRIGGERS[0] == "continuation" and "continuation" in learning_cycle.STEPS
    # it is opened like every session of the Curator: only when its estimate fits beside what the steps after it need
    later = {"pass_proposer": 0, "pass_actor": 0, "adaptation": 500_000, "request": 0, "curator": 1_500_000}
    assert learning_cycle.next_step(rule_state(**over, curator_triggers={"continuation": ["0001"]}, later=later, tokens_left=2_100_000))["role"] == "curator"
    short = learning_cycle.next_step(rule_state(**over, curator_triggers={"continuation": ["0001"]}, later=later, tokens_left=2_099_999))
    assert short["step"] == "stop" and "no Curator session left or affordable" in short["why"][0]


def _fields(tmp_path, library_dir):
    part = tmp_path / "part"
    part.mkdir(exist_ok=True)
    for name in transfer_round.FRIDAY_OUT:
        (part / name).write_text(f"# {name}\n")
    return dict(
        version="L0", library_dir=library_dir, tasks={"bowl": {"language": LANGUAGE, "part": part, "records": {"b1": tmp_path / "public" / "b1"}, "feedback": {"b1": True}}},
        traces={}, skill_guide="# The guide\n", history=("L0: as registered",), allowance_tokens=800_000, forbidden=SEALED,
        cases={"bowl": {"d1": {"scene": "a start of the benchmark, as it is", "runs": ["b1"]}}},
        limits={"runs": 8, "proposer_requests": 0, "sessions_after_this": 1, "adaptations": 2}, used_ids=("k-eval",),
    )


def test_a_session_that_continues_is_given_the_hand_over_as_it_was_written_its_package_and_the_question(tmp_path, digests):  # noqa: F811
    library_dir, changed = package(tmp_path, "L0-package"), candidate(tmp_path)
    handed = tmp_path / "handed"
    handed.mkdir()
    (handed / "package").symlink_to(changed, target_is_directory=True)
    written = json.dumps(curation(checks=[check("evaluator")]), indent=3) + "\n\n"    # its own bytes, not a rendering of them
    (handed / learning_cycle.CURATION_FILE).write_text(written)
    fields = _fields(tmp_path, library_dir)

    told = learning_cycle.prepare_curator(workspace=tmp_path / "workspaces" / "dev-0040-actor", session_dir=tmp_path / "host_only" / "dev" / "0040", session="0040", trigger="continuation", continues_from=handed, **fields)

    work = Path(told["workspace"])
    files = {entry["path"] for entry in told["files"]}
    assert {"previous/curation.json", "question.md", "task.md", "cases.md"} <= files and not any(path.startswith("verification/") for path in files)
    assert (work / "previous" / "curation.json").read_text() == written
    # the package of that hand-over is what it goes on from; the published version is beside it for reading
    assert library.snapshot_sha256(work / "out" / "package") == library.snapshot_sha256(changed) != library.snapshot_sha256(work / "library")
    assert sorted(path.name for path in (work / "out").iterdir()) == ["package"]      # the answer is the session's to write
    assert (work / "question.md").read_text() == learning_cycle.question_text(tasks=["bowl"])
    assert told["session_prompts"] == {"system": learning_cycle.CURATOR_SYSTEM, "prompt": learning_cycle.CONTINUATION_PROMPT}
    assert told["trigger"] == "continuation" and told["question"] == QUESTION and told["returned"] == [] and told["limits"]["sessions_after_this"] == 1
    assert told["continues_from"] == {"directory": str(handed), "curation_sha256": hashlib.sha256(written.encode()).hexdigest(), "package_snapshot_sha256": library.snapshot_sha256(changed)}
    text = (work / "task.md").read_text()
    assert "## What you continue from" in text and "Names of checks you have used and may not use again: `k-eval`." in text

    # a refused hand-over of such a session is corrected like every other: what it handed over, the same `previous/`, the ordinary prompt
    refused = tmp_path / "refused"
    (refused / "package").mkdir(parents=True)
    for path in changed.iterdir():
        if path.is_file():
            (refused / "package" / path.name).write_bytes(path.read_bytes())
    (refused / learning_cycle.CURATION_FILE).write_text("{}")
    (refused / learning_cycle.ANSWER_FILE).write_text("What I would take forward, in my own words.\n")
    again = learning_cycle.prepare_curator(workspace=tmp_path / "workspaces" / "dev-0041-actor", session_dir=tmp_path / "host_only" / "dev" / "0041", session="0041", trigger="continuation", continues_from=handed,
                                           previous_out=refused, refusals=("`curation.json`: `decision` is missing",), **fields)
    work = Path(again["workspace"])
    assert (work / "previous" / "curation.json").read_text() == written and (work / "out" / "curation.json").read_text() == "{}"
    assert (work / "out" / learning_cycle.ANSWER_FILE).read_text() == "What I would take forward, in my own words.\n"
    assert again["session_prompts"]["prompt"] == learning_cycle.PROMPT and "## What the host refused" in (work / "task.md").read_text()

    # a hand-over that is not on record continues nothing, and a session that is returned results continues nothing
    with pytest.raises(ValueError, match="continues from a hand-over on record"):
        learning_cycle.prepare_curator(workspace=tmp_path / "w2", session_dir=tmp_path / "s2", session="0042", trigger="continuation", continues_from=tmp_path / "nothing", **fields)
    assert not (tmp_path / "w2").exists()
    with pytest.raises(ValueError, match="a hand-over that is continued is what opens a session on `continuation`"):
        learning_cycle.prepare_curator(workspace=tmp_path / "w3", session_dir=tmp_path / "s3", session="0043", trigger="local_revision_may_transfer", continues_from=handed, **fields)
