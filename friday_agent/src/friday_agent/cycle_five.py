"""The fifth version of the cycle's harness (framework 0.43.0): three gaps of the fourth, each closed by the smallest change.

The user's instruction of 2026-12-05 (PROJECT.md D110; in full in ``docs/agents/agent-b.md``, B-0187), after the
three-task pilot: "For each gap, identify where the workflow breaks down and make the smallest change needed. Where an
existing mechanism already supports the desired behavior, demonstrate it in CPU acceptance."

Everything here is behind one registration, ``cycle_harness: 5`` with ``actor_harness: 9``. A cycle that does not name it
runs as before, and every text of an earlier version is what it was. This module holds the texts the fifth version adds,
the static checks of what a role hands over under them, and the fixed rules the host applies. It runs nothing and opens
no session.

**1. A counterexample found late reaches the Actor.** "A reproducible development counterexample to the original program
should reach the responsible Actor with the permitted public execution record and episode-level verdict. Any revision
should start from the program and frozen library that produced the behavior. Preserve the original result and retest
the revision on the failing start and previously successful starts. Retain an independently selected ordinary
development start alongside Proposer-selected challenges". Two rules. The host draws one ordinary development start by
a registered seed before anything runs (:func:`draw_ordinary`); the frozen program runs from it beside the Proposer's
questions, and the run is read by the signs every development run is read by. And every run of a Curator's check that
runs the program of the task as it was frozen is read by the same signs (:func:`attribution`): a sign there goes to the
Actor of that task as a revision of that program with that library, within an allowance of its own
(:data:`LATE_REVISIONS`), and the revision is run from the failing start and from every start the program had completed
(:func:`retest_of`). The Actor's text is the one a revision after the first freeze has always had.

**2. One question of the Curator to the Proposer.** "Give the Curator one optional Proposer request per task, usable at
its first hand-over or after it sees matched results." The route ``proposer`` of a Curator's check exists since
framework 0.30.0 and was registered off in the pilot. The fifth version registers one request for a task, lets a
hand-over that follows the runs carry it, and says for every pair of runs of a check which of three cases it is
(:data:`ATTRIBUTIONS`): the program as it was frozen fails (the Actor's path above, with both versions returned to the
Curator), the adapted copy alone fails (the candidate's verification and its one repair), or the records do not tell.

**3. When the sequence of actions should change.** "Let the Proposer decide what is worth testing and what evidence is
sufficient. It may use an existing record, query the evaluator, propose one trial, design a paired test, or stop with
reasons." A question may be about the conditions under which an action is needed (:data:`PROPOSER_SECTION`); a paired
test is set up by a protocol of the host (:func:`pair_refusals`, :func:`qualification_refusals`): which scene is
native, what differs, one further placement attempt across the pair, the pair frozen with its labels before anything
runs, and ``unanswered`` when no qualifying pair is reached. Two runs from the same start and scene that both met the
task and both principles, of which one took an action the other did not, are given to the Actor without the Proposer's
words (:func:`comparison_reading`, :func:`comparable_text`); cost is told side by side only at equal quality.

**The observation boundary.** "Replace the per-start placement ranges derived from simulator truth." A Proposer of the
fifth version is given no table of offsets and asks for no coordinate: a placement is a relation in words
(:data:`RELATIONS`), the host settles where the thing comes to stand from its own simulator
(:func:`realise_relational`) and tells one sentence when it cannot (:func:`coarse_refusal`). The reasons, the places it
tried and the bounds it used stay in the host's record.

No text of this module names a task, a thing or a skill.
"""

from __future__ import annotations

import hashlib
import itertools
import json
from collections.abc import Mapping, Sequence
from typing import Any

from friday_agent import quality_feedback

VERSION = 5
LATE_REVISIONS = 1       # revisions of the program of a task after a counterexample found late, where the registration names no number
REQUESTS = 1             # "one optional Proposer request per task"
PAIR_RETRIES = 1         # "allow one additional placement attempt across the pair, on one scene only"
RELATIONS = ("on", "left_of", "right_of", "in_front_of", "behind", "between")
DISTANCES = ("near", "apart")
PAIRED = "paired_test"
MEANS = ("existing_record", "evaluator_query", "trial", "control", PAIRED, "stop")
ATTRIBUTIONS = ("original_program", "candidate_only", "undetermined", "none")
PAIR_STATES = ("awaiting_looks", "awaiting_qualification", "frozen", "unanswered")
COMPARISONS = ("same_scene_equal_quality", "different_scenes", "quality_differs")
QUALIFICATION_TRIGGER = "pair_qualification"
PAIR_FILE = "pair.json"
COMPARABLE_FILE = "comparable.md"
COMPARABLE_DIR = "comparable"
ORIGINAL_FILE = "original_program.md"
ATTRIBUTION_FILE = "attribution.md"
REQUEST_FILE = "request.md"
# Framework 0.43.1 (the user's decisions of 2026-12-05, PROJECT.md D111).
ESTABLISHES = ("yes", "no", "inconclusive")       # what a session says a look at a development start establishes of the condition it named
REPAIR_PENDING = "pending"                        # a counterexample to the program of an earlier task: on record against that program, no session opened in this cycle
SOURCE_FILES = ("program.py", "monitor.py", "monitor_spec.json")      # the frozen source of the task's program a Proposer is given beside its declaration
# The ladder of centre distances the host tries for a relation beside a thing, nearest first, and the fractions it tries
# between two things, where the registration names none. Host-side: no role is told a number of it.
NEAR_M = (0.07, 0.09, 0.11, 0.13, 0.15)
APART_M = (0.18, 0.21, 0.24, 0.27, 0.30)
BETWEEN = (0.5, 0.4, 0.6, 0.3, 0.7)
TRIED_AT_MOST = 25       # scenes the host tries for one request before it says that it cannot set the scene up
_OK = quality_feedback.ANSWERS[0]

# ----------------------------------------------------------------------------------- the texts
SCENES_SECTION = """## The scenes you may ask for

A trial begins from one of the development starts ({starts}): starts of this task as the benchmark has them.
`starts/` holds what the public tools gave at a reset of each, before any action: the two camera images, the height
grid made from the depth image, the calibration the tools report, and the robot's own state. You may browse them as
you like: a look uses none of your trials and no placement. What you know of a scene is what such observations show,
together with the records of the runs. The host tells you no place, distance or bound of its own.

Before an episode the host may set things for you, by at most {operations} placement(s) for a trial, applied in the
order you give them. A trial without a placement runs from the start as it is. Nothing changes during an episode. A
placement is a relation in words, without coordinates:

- `{{"place": T, "relation": "on", "of": R}}`: T stands on top of R.
- `{{"place": T, "relation": "left_of", "right_of", "in_front_of" or "behind", "of": R, "distance": "near" or
  "apart"}}`: T stands on the table beside R, as seen from the robot (`in_front_of`: between R and the robot;
  `behind`: beyond R). `near`: as close to R as the host can stand it without the two touching; `apart`: clearly
  separated from it.
- `{{"place": T, "relation": "between", "of": [A, B]}}`: T stands on the table between A and B.

Things a placement may set: {things}. Things a relation may name: {references}. A thing is always set upright and at
rest, and nothing else is moved by the host. Where exactly the thing comes to stand is the host's to settle, and it
keeps the scene a valid start of this task. When it cannot set a scene up as asked it says so, and says nothing
else: a scene that is not set up uses none of the trials that are left.
"""

PROPOSER_SECTION = """## The questions of this task

For this task you may pursue at most {questions} distinct question(s), one proposal for each; this is question {number}.
For a question, name an assumption the successful run left untested, say what you predict, and choose a case and,
where one helps, a control for it. A trial may start from another development start of the task or from a scene the
host sets up by the placements above; the goal of the task stays what it is.

A question may also be about when the sequence of actions should change. The frozen code chose its actions in the
runs on record. That it completed the task with them does not show under which conditions each of them is needed,
nor under which conditions the task is completed, with both requirements met, without one of them. What is worth
testing, and what evidence is sufficient, is yours to decide: a record you already have, what the evaluator
answered, one trial, a paired test (below), or stopping with reasons.

`/work/out/proposal.json` also carries, with a proposal of a trial:

- `assumption`: the assumption the runs on record left untested that this question is about, in a sentence.
- `predicts`: for each trial, what you predict will be found when the frozen code runs from it:
  `{{"trial": name, "completed": true or false (whether the task is completed at the end), "principle_1": "met" or
  "violated", "principle_2": "met" or "violated", "because": why, in a sentence}}`. The host records for each run
  whether it and its evaluator found what you predicted.
- `exercises`: the skills of `current/skill_model.json` whose execution the question is about, a list of at least one
  name. When the frozen code fails in the run of a case before any of them was executed, the host records both
  facts: the failure that was observed, and that your question is still open.
{open}
"""

PAIR_SECTION = """## A paired test

A paired test is two trials of one proposal, one of the kind `case` and one of the kind `control`, that the same
frozen code runs from. It is one of the means you may choose, and nothing requires it. Say
`"means": "paired_test"` and add `pair`, one object:

- `scenes`: the two scenes. Either two development starts as they are, `{{"native": [the names of the two
  trials]}}`: that tests the code across layouts the benchmark itself made. Or one development start as it is and a
  second scene that the host makes from a copy of the same start by one placement, `{{"native": the name of the trial
  that runs the start as it is, "constructed": the name of the trial with the one placement}}`. For that scene the
  host moves one thing and nothing else. Moving one thing can change several relations at once: where it stands to
  each of the other things, what it hides from a camera, and what hides it. Either scene of such a pair may be the
  case, and the other is the control.
- `differs`: what differs between the two scenes, in a sentence. For a scene that is made: which thing is moved, and
  which relations of place or of visibility you expect the move to change.
- `condition`: what a look at each scene has to show for the pair to answer your question, as `{{name of a trial:
  what a look at its scene has to show}}`. When limited visibility is itself what a scene is to have, say so here: a
  view in which the thing is hidden then shows the condition.
- `observed`, with two development starts as they are: what you saw in the look at each of the two (`starts/`), as
  `{{name of a trial: {{"saw": what the look at its start shows that bears on the condition, "establishes": "yes",
  "no" or "inconclusive"}} }}`. `yes`: what you saw establishes the condition of that scene. `inconclusive`: the
  look does not let you tell. Write what you saw, not what you expect.
- `why`: why this pair answers the question.
- `supports`: what conclusion the pair can support, and what it cannot.

How a pair is set up. Looking at `starts/` uses no placement. With two development starts as they are, nothing is
set up and nothing is placed: the host freezes the pair when what you saw establishes the condition of both scenes.
When a look is `no` or `inconclusive`, nothing is run and the comparison is put on record as `unanswered`. With a
scene that is made, making it is that scene's first set-up, whichever of the two it is. After it the pair has
{retries} further placement attempt(s), for one scene only, to use when the host could not set the scene up as asked
or when you cannot find the condition in the look at it; your question, the start underneath and the other scene
stay as they are. You are shown the look at a scene the host made before anything runs, and say for each scene
whether it shows its condition. When both do, the host freezes the pair with its labels and runs the frozen code
once from each. When no pair that shows its conditions is reached within that allowance, the comparison is put on
record as `unanswered`. An `unanswered` comparison uses none of your trials, and its question counts as asked.

Two scenes that differ can show where the code's sequence of actions changes, and whether each sequence met the
requirements in its own scene. A difference in the actions taken in different scenes can motivate a question; alone
it does not show that an action could have been left out in either scene.
"""

COMPARISON_SECTION = """## Two runs from the same scene

`/work/out/proposal.json` may carry `comparison` when you stop with the means `existing_record`. It is for two runs
of `records/`, the development runs of this task you were given and no run from anywhere else, that began from the
same start and scene and of which one took an action the other did not:
`{"with": the run that took it, "without": the run that did not, "action": what the one did and the other did not,
"from_step": n, "to_step": m (the control steps of `with` that show it)}`. One of the two is a run of the code that
runs now. The host checks what a rule can check: that both began from the same start and scene, that both completed
the task, and that the evaluator answered `met` about both requirements for both. Where all of that holds, the two
public records are given to the Actor, without your words, and whether the conditions or the plans of its code
should change is the Actor's to decide; the runs the code has completed stay on record and are made again after any
change. Where it does not hold, the comparison is kept on record with what was missing. Cost is set side by side
only between runs of equal quality.
"""

MEANS_OLD = (
    "  `trial` and `control`: the kind of the trial the question needs most. With `existing_record`, `evaluator_query` and\n"
    "  `stop` the `decision` is `\"stop\"`."
)
MEANS_NEW = (
    "  `trial` and `control`: the kind of the trial the question needs most. `paired_test`: a case and its control as one\n"
    "  pair, set up as the section on a paired test says. With `existing_record`, `evaluator_query` and `stop` the\n"
    "  `decision` is `\"stop\"`."
)
TRIALS_OLD = '`{{"name": ..., "start": ..., "operations": [...], "kind": "case" or "control"}}`'
TRIALS_NEW = '`{{"name": ..., "start": ..., "placements": [...], "kind": "case" or "control"}}`'
CASE_OLD = "names it in place of a start and operations:"
CASE_NEW = "names it in place of a start and placements:"
UNEXPRESSED_OLD = "questions worth a trial that the operations above cannot set up"
UNEXPRESSED_NEW = "questions worth a trial that the placements above cannot set up"
REQUEST_ANSWER = (
    "How to answer the request is yours to choose: a record on hand that already answers it (say which run and which\n"
    "control steps, in `answer`), what the evaluator answered about runs on record, one trial, a paired test, or stopping\n"
    "with reasons. Say which in `means`, one of {means}; with `existing_record`, `evaluator_query` and `stop` the\n"
    "`decision` is `\"stop\"`, and what you write goes back to the Curator as your answer.\n"
)

# Framework 0.43.1: what a Proposer is given, told as it is. It is given the frozen source of the task's program beside the
# declaration; `feedback.md` is the result for the task; `quality.md` holds the evaluator's verdict for each principle. The
# sentences these replace said that the programs are not given and that a session is not told how a run was judged.
CURRENT_OLD = (
    "- `current/`: what the code that runs now declares: `skill_model.json` (the skills the task registers, with their\n"
    "  conditions and predicted effects), `notes.md` when the session that wrote it left one (what it assumed and could\n"
    "  not check), and `library/` (the shared skill library the task takes skills from: `README.md` and\n"
    "  `skill_model.json`). The programs themselves are not given.\n"
)
CURRENT_NEW = (
    "- `current/`: the code of this task that runs now, as it was frozen, in copies for you to read: `skill_model.json`\n"
    "  (the skills the task registers, with their conditions and predicted effects), `program.py` (the programs behind\n"
    "  those skills), `monitor.py` and `monitor_spec.json` (the monitor), and `notes.md` when the session that wrote the\n"
    "  code left one (what it assumed and could not check). The source shows what the code could do: its conditions and\n"
    "  its branches, among them the ones no run has taken. What the code did in a run is shown by the public record of\n"
    "  that run, and by nothing else. `current/library/` is what the shared skill library the task takes skills from\n"
    "  says of itself (`README.md` and `skill_model.json`); the programs of the library are not given.\n"
)
FEEDBACK_OLD = (
    "- `feedback.md`: whether the task was completed at the end of each run. You are not told how a run was judged\n"
    "  against the requirements.\n"
)
FEEDBACK_NEW = (
    "- `feedback.md`: the result of each run for the task itself: whether the task was completed at its end, as the\n"
    "  host's evaluation of the run found it. The two principles are answered apart from it (`quality.md`).\n"
)
QUALITY_NEW = (
    "- `quality.md`: the verdict of the host's independent evaluator about each run you are given, for each of the user's\n"
    "  two principles: `met`, `violated`, or `undetermined` when it could not tell. No measurement, threshold or remedy\n"
    "  is told.\n"
)

# What a session that answers a request was told of the Actor, and what holds since a failure of the program itself goes to its Actor.
REQUEST_ACTOR_OLD = "No Actor session is opened for a trial of this kind, and nothing of it reaches the Actor."
REQUEST_ACTOR_NEW = (
    "No Actor session is opened for the question you were asked. When the frozen code of the task itself shows a failure in\n"
    "such a run, whatever the candidate did, the public record of that run goes to the Actor of the task under a name of the\n"
    "host's; nothing of your proposal and nothing of the Curator's request does."
)

QUALIFICATION_TEXT = """# The scenes of your paired test

You proposed a paired test: two scenes that the same frozen code is to run from. Before anything runs, each scene has
to show what you said a look at it has to show.

## What you are given

- `pair/proposal.json`: your proposal, as the host took it.
- `pair/status.md`: what the host says of each scene: that it is set up, or that it could not set it up as asked. It
  says nothing else of a scene.
- `pair/<name of a trial>/`: for a scene the host made by a placement, what the public tools gave at a reset of it,
  before any action, in the form of `starts/`. To make it the host moved one thing and nothing else. The look shows
  the scene as it then is: every relation of place or of visibility the move changed, not only the one you asked for.
- `starts/`: the looks at the development starts. A scene that runs a start as it is has its look there.

{scenes}
## What you decide

Write `/work/out/{file}`, one JSON object:

- `scenes`: for each trial of the pair, `{{"qualifies": true or false, "shows": what in the look shows the condition
  you named, or what is missing}}`. A scene the host could not set up does not qualify. Where you named limited
  visibility as the condition of a scene, a view in which the thing is hidden qualifies as it is.
- `retry` (may be left out; {left} further placement attempt(s) are left for this pair): `{{"trial": the scene that
  is made by a placement, "placement": the placement to try in its stead, "reason": why}}`. It is for one scene
  only. Your question, the start underneath and the other scene stay as they are.

When every scene qualifies, the host freezes the pair with its labels and runs the frozen code once from each. When
a scene does not qualify and you ask for no further attempt, or none is left, the comparison is put on record as
`unanswered`, and none of your trials is used.

This session may use {allowance:,} tokens; a session that reaches that is stopped, and what `/work/out` holds then is
what is taken.
"""

CURATOR_REQUEST = """
### One request to the Proposer

This is apart from the item you verify actively. That item is the first of your ranking: a candidate with code,
copies of the parts adapted to it, and matched runs that you put to the evaluator. The request is one question to
the Proposer, and it may be about that item or about another entry: any entry of your package or of the published
version, a shared skill or a function. No copy is adapted for it.

For this task you may make one such request, in this hand-over or in one that follows the runs of your checks: a
question that matters for what the library should hold and that the runs on record cannot answer. It is a check of
the route `proposer` (`checks`), and `skill` names the entry it is about. Say what is uncertain (`question`), the
accounts the records leave (`explanations`), and which finding would change which decision of yours about the
library (`would_change`). How to answer is the Proposer's to choose: a record on hand, what the evaluator answered,
one trial, a paired test, or stopping with reasons. The runs it asks for are made by the host and scored by the
independent evaluator: each scene is run by the program of the task as it runs now with the published version, and
by the copy adapted to your candidate with your candidate (by the program as it is where no copy was made; with
`retain`, by the published version alone). What they show comes back to you with the Proposer's own account.
`verification/{request}` then sets out the way from your question to each run: the scenes and which of them is the
case and which the control, the frozen program and the version of the library behind each run, where its public
record is, and what the evaluator answered.
{left}

A hand-over that follows the runs of your checks and carries this request states no outcome yet: say
`"outcome": null`, leave the package as it was tested and name no repair. You state the outcome, which is about the
item you verify actively, in the hand-over that follows the answer. There, in your verdict on the request
(`verdicts`), say what you decide about the entry the request was about, and also `"uncertain"`: what the answer
leaves uncertain, or "nothing".
"""
# Framework 0.43.1: the two sentences of the fourth version's text that spoke of every check, told as the fifth has them.
RANKED_OLD = (
    "same development starts (`checks`, route `evaluator`, with the published version beside the candidate; every check\n"
    "of this hand-over is about that item)."
)
RANKED_NEW = (
    "same development starts (`checks`, route `evaluator`, with the published version beside the candidate; every check\n"
    "you put to the evaluator in this hand-over is about that item, and the one request to the Proposer, below, need\n"
    "not be)."
)
CHECK_SKILL_OLD = "function of the package that is no shared skill; a check about one is put to the `evaluator`), \"question\": what is uncertain,"
CHECK_SKILL_NEW = "function of the package that is no shared skill; a check about one is put to the `evaluator` or is your one request\n    to the Proposer), \"question\": what is uncertain,"
CHECK_ITEM_OLD = "every check of this hand-over is about the one item verified in this round"
CHECK_ITEM_NEW = "every check of this hand-over that is put to the evaluator is about the one item verified in this round"
CURATOR_REQUEST_LEFT = "The request of this task has not been made."
CURATOR_REQUEST_USED = "The request of this task has been made: `checks` of this hand-over asks the Proposer for nothing."

CURATOR_ATTRIBUTION = """
### When a run of your checks shows a failure

A run shows a sign when the task was not completed at its end, when a step of it ended otherwise than its skill
predicts, or when the evaluator answered `violated` about it. The host reads every start of your checks by one rule
and says which case it is (`verification/{attribution}`, when results come back):

- `original_program`: the program of a task as it was frozen, run with the published version of the library,
  shows a sign from that start, whatever the copy did there. That is no finding about your candidate. What follows
  depends on whose program it is, and `verification/{original}` says which for each such run.
  - The program of the task this cycle learns: the public record goes to the Actor of that task, which may revise
    the program from the version that ran, with the library it ran with; the revision is run from the failing start
    and from the starts that version had completed. `verification/{original}` then gives you both versions side by
    side, each with the library it ran with, and says which of them runs now.
  - The program of an earlier task: no session is opened in this cycle. The host puts the failure on record as a
    repair that is pending, against the program, the version of the library and the start that produced it; whether
    the Actor of that task is opened again is decided apart from this cycle. The run stays evidence of yours: its
    public record and the evaluator's answers are among the runs of your checks. Take it into account when you judge
    what an entry holds for in that task, and say how in `pending_repairs` (below).
- `candidate_only`: the program as it was frozen shows no sign from that start, and the copy adapted to your
  candidate does. That is a finding about the candidate or its adapter: the outcome you state and the one repair of
  the round are how it is dealt with.
- `undetermined`: one of the two has no valid run from that start, so the records do not tell the two cases apart.
  Nothing is opened on it. Keep it as uncertain in what you conclude.

A hand-over that states an outcome while a repair is pending also carries `pending_repairs`: for each repair that
`verification/{original}` tells as pending, `{{"task": the task, "start": the start, "account": how that failure
bears on what you say an entry of the library holds for, or why it does not bear on it}}`.
"""
REPAIRS_REFUSAL = (
    "`pending_repairs` says for each repair that `verification/" + ORIGINAL_FILE + "` tells as pending how the failure bears on what you say an entry of the library holds for: "
    "`{{\"task\": ..., \"start\": ..., \"account\": ...}}`, once for each of {listed}"
)
RETURN_NEW = "a return asks for no further run of the evaluator: beside the one request to the Proposer of this task, the verification of the round is closed, repaired, or passed to the second item of your ranking"

ACTOR_COMPARABLE = (
    f"- `{COMPARABLE_FILE}` and `{COMPARABLE_DIR}/`: runs of this task that began from the same start and scene as a run of\n"
    "  `{evidence}/` and were made by other frozen code than `{previous}/`. `" + COMPARABLE_FILE + "` sets each such pair side by side: whether\n"
    "  each run completed the task, what the host's evaluator answered about each requirement, the skills each executed,\n"
    "  and, only where both completed the task and met both requirements, the control steps of each. `" + COMPARABLE_DIR + "/` holds\n"
    "  the whole public record of each such run, as `{trajectories}/` holds those of your own code. Nothing in them says\n"
    "  what to change. Whether your conditions or your plans should change is yours to decide, and leaving the code as\n"
    "  it is is a result like any other.\n"
)


def record() -> dict[str, Any]:
    """What the fifth version adds to the frozen harness of a cycle: its limits, its words, and digests of its texts."""
    digest = lambda text: hashlib.sha256(text.encode("utf-8")).hexdigest()  # noqa: E731
    return {
        "version": VERSION,
        "limits": {"late_revisions": LATE_REVISIONS, "requests_of_the_curator_per_task": REQUESTS, "further_placement_attempts_of_a_pair": PAIR_RETRIES, "scenes_tried_for_one_request_at_most": TRIED_AT_MOST},
        "relations": list(RELATIONS), "distances": list(DISTANCES), "means": list(MEANS), "attributions": list(ATTRIBUTIONS), "pair_states": list(PAIR_STATES), "comparisons": list(COMPARISONS),
        "ordinary_start": "one registered development start other than the first, drawn by a digest of a registered seed before anything runs; the frozen program runs from it once, and the run is read by the signs of a counterexample",
        "late_counterexample": "a valid run of a check that ran the program of the task as it was frozen, with the library it was frozen with, and shows a sign: it goes to the Actor of that task; the revision runs from the failing start and from every start that version had completed",
        "scene_requests": "a relation in words; the host settles the place from its own simulator and tells one sentence when it cannot",
        # Framework 0.43.1 (PROJECT.md D111).
        "establishes": list(ESTABLISHES),
        "native_pair": "two development starts as they are: the proposal says what its session saw in the look at each and whether that establishes the condition; the pair is frozen only when both say `yes`, and nothing is placed at any point",
        "earlier_task": "a counterexample to the program of an earlier task is put on record as a repair that is pending, against the program, the version of the library and the start that produced it; no session of that task's Actor is opened in this cycle",
        "records_a_comparison_may_name": "runs of the development records of this cycle that the session was given, and no other record",
        "source_given_to_the_proposer": list(SOURCE_FILES),
        "texts_sha256": {
            "scenes_section": digest(SCENES_SECTION), "proposer_section": digest(PROPOSER_SECTION), "pair_section": digest(PAIR_SECTION), "comparison_section": digest(COMPARISON_SECTION),
            "means": digest(MEANS_NEW), "request_answer": digest(REQUEST_ANSWER), "request_actor": digest(REQUEST_ACTOR_NEW), "qualification": digest(QUALIFICATION_TEXT), "curator_request": digest(CURATOR_REQUEST + CURATOR_REQUEST_LEFT + CURATOR_REQUEST_USED),
            "curator_attribution": digest(CURATOR_ATTRIBUTION), "actor_comparable": digest(ACTOR_COMPARABLE), "coarse_refusal": digest(coarse_refusal("<name>")),
            "materials": digest(CURRENT_NEW + FEEDBACK_NEW + QUALITY_NEW), "curator_ranked": digest(RANKED_NEW + CHECK_SKILL_NEW + CHECK_ITEM_NEW),
        },
    }


def _swap(text: str, old: str, new: str, *, what: str) -> str:
    if text.count(old) != 1:
        raise ValueError(f"the fifth version of the cycle's harness changes {what}, which the text holds {text.count(old)} times")
    return text.replace(old, new)


def scenes_text(operations: Any) -> str:
    """What a Proposer of the fifth version is told of the scenes it may ask for: the looks, the relations, and one sentence on a refusal. No number of the host's."""
    things = ", ".join(f'"{name}"' for name in operations.movable)
    references = ", ".join(f'"{name}"' for name in operations.references)
    starts = ", ".join(f"`{name}`" for name in operations.starts)
    return SCENES_SECTION.format(starts=starts, operations=operations.max_operations, things=things, references=references)


def _materials(text: str) -> str:
    """The list of what a Proposer is given, told as it is (framework 0.43.1): the frozen source, the result for the task, and the evaluator's verdict for each principle."""
    from friday_agent import cycle_four

    text = _swap(text, CURRENT_OLD, CURRENT_NEW, what="the sentence on `current/`")
    text = _swap(text, FEEDBACK_OLD, FEEDBACK_NEW, what="the sentence on `feedback.md`")
    return _swap(text, cycle_four.QUALITY_OLD, QUALITY_NEW, what="the sentence on `quality.md`")


def proposer_text(text: str, told: Mapping[str, Any], *, operations: Any) -> str:
    """The Proposer's task of the third version with what the fifth changes (in the place of what the fourth changed).

    ``told``: ``number``, ``questions`` and ``open`` as :func:`friday_agent.cycle_four.proposer_text` takes them, and
    ``retries`` (the further placement attempts of a pair). The section on the scene operations with its table of
    offsets is replaced by :data:`SCENES_SECTION`; the questions of a task say that a question may be about when the
    sequence of actions should change; a paired test and a comparison of two runs from the same scene are added.
    """
    from friday_agent import cycle_four, learning_cycle

    text = _materials(text)
    if cycle_four.PROPOSER_SIGN_OLD in text:
        text = cycle_four._swap(text, cycle_four.PROPOSER_SIGN_OLD, cycle_four.PROPOSER_SIGN_NEW, what="the sentence on an answer `violated`")
    text = cycle_four._swap(text, cycle_four.PROPOSER_QUERY_OLD, cycle_four.PROPOSER_QUERY_NEW, what="the sentence on a question to the evaluator")
    text = _swap(text, learning_cycle.operations_text(operations), scenes_text(operations), what="the section on the scene operations")
    text = _swap(text, TRIALS_OLD.format(), TRIALS_NEW.format(), what="the form of a trial")
    text = _swap(text, CASE_OLD, CASE_NEW, what="the sentence on a case of the catalog")
    text = _swap(text, UNEXPRESSED_OLD, UNEXPRESSED_NEW, what="the sentence on questions that cannot be expressed")
    text = _swap(text, MEANS_OLD, MEANS_NEW, what="the sentence on the kinds of a trial")
    text = _swap(text, "`means`: one of ['existing_record', 'evaluator_query', 'trial', 'control', 'stop'].", f"`means`: one of {list(MEANS)}.", what="the list of means")
    open_questions = list(told.get("open") or ())
    listed = "\n".join(f"- `{item['name']}`: \"{item['question']}\" (the run `{item['run']}`)" for item in open_questions)
    opened = cycle_four.PROPOSER_OPEN.format(listed=listed, questions=int(told["questions"])) if open_questions else ""
    section = PROPOSER_SECTION.format(questions=int(told["questions"]), number=int(told["number"]), open=opened).rstrip("\n") + "\n\n"
    section += PAIR_SECTION.format(retries=int(told.get("retries", PAIR_RETRIES))) + "\n" + COMPARISON_SECTION + "\n"
    return cycle_four._before(text, "## How your proposal is used", section, what="the questions of a task")


def request_text(text: str, *, operations: Any, retries: int = PAIR_RETRIES) -> str:
    """The text of a Proposer session that answers a request of the Curator, with what the fifth version changes: the scenes, that how to answer is its choice, and what of its runs may reach the Actor.

    The sentences on the evaluator's answers and on the means are those a task's own question is told, so that one text
    holds one list of means and names no file of requests.
    """
    from friday_agent import cycle_four, learning_cycle

    text = _materials(text)
    text = cycle_four._swap(text, cycle_four.PROPOSER_QUERY_OLD, cycle_four.PROPOSER_QUERY_NEW, what="the sentence on a question to the evaluator")
    text = _swap(text, learning_cycle.operations_text(operations), scenes_text(operations), what="the section on the scene operations")
    text = _swap(text, TRIALS_OLD.format(), TRIALS_NEW.format(), what="the form of a trial")
    text = _swap(text, CASE_OLD, CASE_NEW, what="the sentence on a case of the catalog")
    if UNEXPRESSED_OLD in text:
        text = _swap(text, UNEXPRESSED_OLD, UNEXPRESSED_NEW, what="the sentence on questions that cannot be expressed")
    text = _swap(text, MEANS_OLD, MEANS_NEW, what="the sentence on the kinds of a trial")
    text = _swap(text, "`means`: one of ['existing_record', 'evaluator_query', 'trial', 'control', 'stop'].", f"`means`: one of {list(MEANS)}.", what="the list of means")
    text = _swap(text, REQUEST_ACTOR_OLD, REQUEST_ACTOR_NEW, what="the sentence on the Actor")
    block = "## How you answer the request\n\n" + REQUEST_ANSWER.format(means=list(MEANS)) + "\n" + PAIR_SECTION.format(retries=retries) + "\n"
    return cycle_four._before(text, "## How your proposal is used", block, what="how a request is answered")


def qualification_text(*, left: int, allowance_tokens: int, operations: Any) -> str:
    """The task of the session that says of each scene of its pair whether it shows its condition; the form of a placement is told again, for the one further attempt."""
    return QUALIFICATION_TEXT.format(file=PAIR_FILE, left=int(left), allowance=int(allowance_tokens), scenes=scenes_text(operations))


def curator_text(text: str, told: Mapping[str, Any]) -> str:
    """The Curator's task of the fourth version with what the fifth adds: the one request to the Proposer, and how a failure in a run of its checks is told apart.

    ``told``: ``request_left`` (whether the request of this task is still to make).
    """
    from friday_agent import cycle_four

    # Framework 0.43.1: the item verified actively and the one request are told apart where the fourth version's text spoke of every check.
    text = _swap(text, RANKED_OLD, RANKED_NEW, what="the sentence on the checks of the item verified actively")
    text = _swap(text, CHECK_SKILL_OLD, CHECK_SKILL_NEW, what="the sentence on a check about a function")
    block = CURATOR_REQUEST.format(left=CURATOR_REQUEST_LEFT if told.get("request_left") else CURATOR_REQUEST_USED, request=REQUEST_FILE) + CURATOR_ATTRIBUTION.format(attribution=ATTRIBUTION_FILE, original=ORIGINAL_FILE)
    return cycle_four._before(text, "### When the runs come back", block.lstrip("\n") + "\n", what="the request to the Proposer")


def actor_comparable(*, evidence: str, previous: str, trajectories: str) -> str:
    return ACTOR_COMPARABLE.format(evidence=evidence, previous=previous, trajectories=trajectories)


# ----------------------------------------------------------------------------------- the ordinary start
def draw_ordinary(starts: Sequence[str], *, first: str, seed: int) -> str | None:
    """The one ordinary development start of a task: drawn from its registered starts other than the first, in the order of their names, by a digest of a registered seed. None when the first is the only one."""
    left = sorted(name for name in starts if name != first)
    if not left:
        return None
    return left[int(hashlib.sha256(f"ordinary:{int(seed)}:{'|'.join(left)}".encode("utf-8")).hexdigest(), 16) % len(left)]


# ----------------------------------------------------------------------------------- scenes asked for by a relation
def _text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def placement_refusals(placement: Any, operations: Any) -> list[str]:
    """Why one placement is not a relation the host can be asked for; empty when it is. Static."""
    if not isinstance(placement, Mapping) or placement.get("relation") not in RELATIONS:
        return [f"a placement is a mapping whose `relation` is one of {list(RELATIONS)}"]
    relation = placement["relation"]
    fields = {"on": ("place", "relation", "of"), "between": ("place", "relation", "of")}.get(relation, ("place", "relation", "of", "distance"))
    found = [f"`{key}` is not a field of a placement `{relation}`: a placement gives no coordinate" for key in sorted(set(placement) - set(fields))]
    if placement.get("place") not in operations.movable:
        found.append(f"`place` is one of {list(operations.movable)}")
    of = placement.get("of")
    if relation == "between":
        if not (isinstance(of, list) and len(of) == 2 and all(name in operations.references for name in of) and of[0] != of[1] and placement.get("place") not in of):
            found.append(f"with `between`, `of` is two different things of {list(operations.references)}, neither the thing that is set")
    else:
        if of not in operations.references:
            found.append(f"`of` is one of {list(operations.references)}")
        elif of == placement.get("place"):
            found.append("`of` names the thing that is set: a relation is to another thing")
        if relation != "on" and placement.get("distance") not in DISTANCES:
            found.append(f"`distance` is one of {list(DISTANCES)}")
    return found


def trial_refusals(trial: Any, operations: Any) -> list[str]:
    """What the fifth version checks of one trial of a proposal beside the rest: its scene is asked for by ``placements``, relations without coordinates. Static.

    The name, the kind, the start and a case of the catalog are checked as they always were
    (:func:`friday_agent.learning_cycle.proposal_refusals`, which is given the trial without its placements).
    """
    if not isinstance(trial, Mapping):
        return []
    name = trial.get("name")
    found = []
    if "operations" in trial:
        found.append(f"trial `{name}`: a scene is asked for by `placements`, relations without coordinates; `operations` is not a field of a trial")
    placements = trial.get("placements", [])
    if "case" in trial:
        return [*found, f"trial `{name}`: a case of the catalog is run as it is registered, without a placement"] if placements else found
    if not isinstance(placements, list) or len(placements) > operations.max_operations:
        return [*found, f"trial `{name}`: `placements` is a list of at most {operations.max_operations}"]
    for index, placement in enumerate(placements):
        found += [f"trial `{name}`, placement {index + 1}: {text}" for text in placement_refusals(placement, operations)]
    return found


def without_placements(proposal: Mapping[str, Any]) -> dict[str, Any]:
    """A proposal as the checks of the earlier versions read it: its trials without their placements, and a paired test as the trial it is."""
    trials = proposal.get("trials")
    told = dict(proposal)
    if isinstance(trials, list):
        told["trials"] = [{key: value for key, value in trial.items() if key != "placements"} if isinstance(trial, Mapping) else trial for trial in trials]
    if told.get("means") == PAIRED:
        told["means"] = "trial"
    return told


def request_refusals(handed: Any, *, records: Mapping[str, int | None]) -> list[str]:
    """Why the way a session answers a request of the Curator is not in form; empty when it is. Static."""
    if not isinstance(handed, Mapping):
        return []
    means, decision = handed.get("means"), handed.get("decision")
    if means not in MEANS:
        return [f"`means`: how you answer the request, one of {list(MEANS)}"]
    found = []
    if (means in ("trial", "control", PAIRED)) != (decision == "trial"):
        found.append(f"`means` is `{means}` and `decision` is `{decision}`: a trial, a control or a paired test is proposed with the decision `trial`, anything else with `stop`")
    if means == "existing_record":
        answer = handed.get("answer")
        first, last = (answer or {}).get("from_step") if isinstance(answer, Mapping) else None, (answer or {}).get("to_step") if isinstance(answer, Mapping) else None
        if not isinstance(answer, Mapping) or not _text(answer.get("shows")) or answer.get("run") not in records or type(first) is not int or type(last) is not int or first < 0 or last < first:
            found.append("`answer`: with `existing_record`, `{\"run\": a run you were given, \"from_step\": n, \"to_step\": m, \"shows\": what those control steps show}`")
    return found


def scene_words(trial: Mapping[str, Any]) -> str:
    """One line on the scene of a trial of the fifth version, in the words the trial was asked in: no place of the host's."""
    if not trial.get("placements"):
        return "a development start of the benchmark, as it is"
    # Framework 0.43.1: what the host did is told as it is. It moved the things that are named, and nothing else; a move can
    # change more relations than the one that was asked for.
    moved = ", ".join(f"`{name}`" for name in dict.fromkeys(str(placement.get("place")) for placement in trial["placements"]))
    return f"a copy of a development start in which the host moved {moved} before the episode and nothing else, as asked: " + json.dumps(trial["placements"], ensure_ascii=False)


def coarse_refusal(name: str) -> str:
    """What a role is told when the host cannot set up the scene of a trial: one sentence, without a reason."""
    return f"trial `{name}`: the host could not set this scene up as asked"


def _candidates(placement: Mapping[str, Any], ladder: Mapping[str, Sequence[float]]) -> list[dict[str, Any]]:
    """The operations of the host's simulator that would realise one placement, in the order they are tried (host-side)."""
    relation, thing = placement["relation"], placement["place"]
    if relation == "on":
        return [{"op": "set_on", "thing": thing, "on": placement["of"], "offset_m": [0.0, 0.0]}]
    if relation == "between":
        first, second = placement["of"]
        return [{"op": "set_between", "thing": thing, "from": first, "to": second, "fraction": float(fraction), "aside_m": 0.0} for fraction in ladder.get("between") or BETWEEN]
    # The robot's frame: x away from the robot, y to its left.
    along = {"left_of": (0.0, 1.0), "right_of": (0.0, -1.0), "in_front_of": (-1.0, 0.0), "behind": (1.0, 0.0)}[relation]
    rungs = ladder.get(f"{placement['distance']}_m") or (NEAR_M if placement["distance"] == "near" else APART_M)
    return [{"op": "set_beside", "thing": thing, "of": placement["of"], "offset_m": [round(along[0] * float(rung), 4), round(along[1] * float(rung), 4)]} for rung in rungs]


def realise_relational(world: Any, trial: Mapping[str, Any], *, ladder: Mapping[str, Sequence[float]] | None = None, at_most: int = TRIED_AT_MOST) -> dict[str, Any]:
    """Set up the scene of one trial that asks for relations, in the host's simulator, and say whether the host can stand behind it.

    For each placement the host has an ordered list of places it may try (:func:`_candidates`); the combinations are
    tried in order, each from the restored start, until one comes to rest as a scene the host can stand behind
    (:func:`friday_agent.learning_cycle.feasibility_refusals`). Returned: ``refusals`` (empty when a scene stands),
    ``placed`` and ``facts`` of the scene that stands, ``operations`` (what the simulator was given) and ``tried``
    (every attempt with why it did not stand). All of it is the host's own: a role is told :func:`coarse_refusal`
    or nothing.
    """
    from friday_agent import learning_cycle

    ladder = dict(ladder or {})
    listed = [_candidates(placement, ladder) for placement in trial.get("placements") or ()]
    tried: list[dict[str, Any]] = []
    for operations in itertools.islice(itertools.product(*listed), at_most):
        asked = {"name": trial.get("name"), "start": trial["start"], "operations": list(operations)}
        realised = learning_cycle.realise(world, asked)
        refusals = learning_cycle.feasibility_refusals(asked, realised)
        tried.append({"operations": list(operations), "refusals": refusals})
        if not refusals:
            return {"refusals": [], "placed": realised["placed"], "facts": realised["facts"], "operations": list(operations), "tried": tried}
    return {"refusals": [coarse_refusal(str(trial.get("name")))], "placed": {}, "facts": {}, "operations": [], "tried": tried}


def words_of(handed: Any) -> list[str]:
    """The texts of the fifth version's fields of a hand-over of the Proposer that reach no other role: what it wrote of a pair, of its scenes and of two runs from the same scene.

    Sentences only (twelve characters and more): a short word could be in any file."""
    if not isinstance(handed, Mapping):
        return []
    pair, comparison, retry = handed.get("pair"), handed.get("comparison"), handed.get("retry")
    words: list[Any] = []
    if isinstance(pair, Mapping):
        words += [pair.get("differs"), pair.get("why"), pair.get("supports"), *(pair.get("condition") or {}).values()] if isinstance(pair.get("condition") or {}, Mapping) else []
        if isinstance(pair.get("observed"), Mapping):      # framework 0.43.1: what a session saw in the look at a development start
            words += [said.get("saw") for said in pair["observed"].values() if isinstance(said, Mapping)]
    if isinstance(comparison, Mapping):
        words.append(comparison.get("action"))
    if isinstance(retry, Mapping):
        words.append(retry.get("reason"))
    if isinstance(handed.get("scenes"), Mapping):
        words += [said.get("shows") for said in handed["scenes"].values() if isinstance(said, Mapping)]
    return sorted({text.strip() for text in words if isinstance(text, str) and len(text.strip()) >= 12})


# ----------------------------------------------------------------------------------- which program a failure belongs to
def attribution(original: Mapping[str, Any] | None, copy: Mapping[str, Any] | None) -> str:
    """Which case one start of a Curator's check is, by the runs from it. A fixed rule; one of :data:`ATTRIBUTIONS`.

    ``original``: the run of the program of the task as it was frozen, with the library it was frozen with; ``copy``:
    the run of the copy adapted to the candidate (or of the program with the candidate); each ``{"valid", "signs"}``
    or None when no run was made. A sign in a valid run of the original is the original program's, whatever the copy
    did. No sign there and a sign in a valid run of the copy is the candidate's alone. A sign on one side while the
    other has no valid run is ``undetermined``: the records do not tell the two apart. Otherwise ``none``.
    """
    seen = lambda run: run is not None and bool(run.get("valid"))  # noqa: E731
    if seen(original) and original["signs"]:
        return ATTRIBUTIONS[0]
    if seen(copy) and copy["signs"]:
        return ATTRIBUTIONS[1] if seen(original) else ATTRIBUTIONS[2]
    if (original is not None and not seen(original)) or (copy is not None and not seen(copy)):
        return ATTRIBUTIONS[2]
    return ATTRIBUTIONS[3]


def retest_of(runs: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """The starts a revision of a program is run from, from the valid runs of the version it revises: every start that version failed from, then every start it completed.

    ``runs``: ``{"run", "handed", "cases", "case", "signs"}``, oldest first. A start counts once, by its newest run.
    Returned: ``{"handed", "cases", "case", "before", "failed"}``, the failing starts first.
    """
    newest: dict[tuple[str, str], Mapping[str, Any]] = {}
    for run in runs:
        newest[(run["cases"], run["case"])] = run
    told = [{"handed": run["handed"], "cases": run["cases"], "case": run["case"], "before": run["run"], "failed": bool(run["signs"])} for run in newest.values()]
    return sorted(told, key=lambda item: (not item["failed"], item["handed"]))


def original_text(found: Sequence[Mapping[str, Any]]) -> str:
    """``verification/original_program.md``: for each counterexample to the program of a task as it was frozen, both versions side by side.

    ``found``: the host's record of each (``task``, ``start``, ``program``, ``library``, ``signs``, ``run``,
    ``revision``: None or ``{"session", "library", "kept", "why"}``, and ``sides``: ``{"start", "failed_before",
    "before": {...}, "after": {...}}`` with ``run``, ``completed`` and ``quality``). Only what a role may be told.
    """
    lines = ["# The program of a task as it was frozen: what a failing run of your checks led to", "",
             "Made from the public records and the evaluator's answers. A version of a program is named by the session that wrote it; each",
             "run is told with the library it ran with. Nothing here is a finding about your candidate.", ""]
    if not found:
        return "\n".join([*lines, "No run of your checks showed a sign in the program of a task as it was frozen.", ""])
    word = lambda value: "-" if value is None else "yes" if value else "no"  # noqa: E731
    for item in found:
        # Framework 0.43.1: the program of an earlier task runs under a session of its own that holds that task's files unchanged; both are named.
        whose = f"session {item['program']}" if item.get("part") in (None, item["program"]) else f"session {item['part']} (its files unchanged, frozen for this run as session {item['program']})"
        lines += [f"## Task `{item['task']}`, start `{item['start']}`", "",
                  f"- The run: `{item['run']}`, by the program of {whose} with the library `{item['library']}`. Signs: {', '.join(item['signs'])}."]
        revision = item.get("revision")
        if item.get("repair") == REPAIR_PENDING:
            # Framework 0.43.1: the program of an earlier task. The failure is on record against what produced it, and nothing is opened here.
            accounted = item.get("accounted") or {}
            lines += [f"- **Repair pending.** This is the program of an earlier task, not of the task this cycle learns. The failure is on record against that program (frozen bundle {str(item.get('bundle') or '-')[:12]}), "
                      f"the library `{item['library']}` ({'version ' + str(item['library_version']) + ', ' if item.get('library_version') else ''}package {str(item.get('library_sha256') or '-')[:12]}) and the start `{item['start']}`.",
                      "- No session of that task's Actor is opened in this cycle. Whether it is opened again is decided apart from this cycle.",
                      f"- The evidence is among the runs of your checks: the public record `verification/trajectories/{item['run']}/`, and the evaluator's answers about that run in `quality.md` and `verification/index.md`.",
                      *([f"- Your account of it, as you handed it over (session {accounted['session']}): {accounted['account']}"] if accounted else []), ""]
            continue
        if revision is None:
            lines += [f"- {item.get('why') or 'No revision was made.'}", ""]
            continue
        if not revision.get("session"):
            lines += [f"- The Actor of the task was given the record and left the program as it is: {revision.get('why') or 'no change'}.", ""]
            continue
        lines += [f"- The Actor of the task revised it: session {revision['session']}, from the program of session {item['program']} with the library `{revision['library']}`.",
                  f"- The program that runs now: session {revision['session'] if revision.get('kept') else item['program']}." + (f" {revision['why']}" if revision.get("why") else ""), "",
                  "| start | the version before: run | completed | principle 1 | principle 2 | the revision: run | completed | principle 1 | principle 2 |", "|---|---|---|---|---|---|---|---|---|"]
        for side in item.get("sides") or ():
            before, after = side.get("before") or {}, side.get("after") or {}
            lines.append(f"| `{side['start']}`{' (failing)' if side.get('failed_before') else ''} | `{before.get('run', '-')}` | {word(before.get('completed'))} | {(before.get('quality') or {}).get('1', '-')} | {(before.get('quality') or {}).get('2', '-')} | "
                         f"`{after.get('run', '-')}` | {word(after.get('completed'))} | {(after.get('quality') or {}).get('1', '-')} | {(after.get('quality') or {}).get('2', '-')} |")
        lines.append("")
    return "\n".join(lines)


def attribution_text(rows: Sequence[Mapping[str, Any]]) -> str:
    """``verification/attribution.md``: for each start of each check that came back, which case it is by the fixed rule."""
    lines = ["# Which program a failure belongs to", "",
             "By one rule, from the runs of each start of your checks (your task text says what each word means). `signs`: what the run shows;",
             "`-` where no valid run was made.", "",
             "| check | task | start | the program as it was frozen: run | signs | the copy or the candidate: run | signs | case |", "|---|---|---|---|---|---|---|---|"]
    said = lambda side: ("-", "-") if not side or not side.get("valid") else (f"`{side['run']}`", ", ".join(side["signs"]) or "none")  # noqa: E731
    for row in rows:
        (first, first_signs), (second, second_signs) = said(row.get("original")), said(row.get("copy"))
        lines.append(f"| `{row['check']}` | {row['task']} | `{row['start']}` | {first} | {first_signs} | {second} | {second_signs} | `{row['attribution']}` |")
    return "\n".join([*lines, ""])


# ----------------------------------------------------------------------------------- a paired test
def pair_refusals(handed: Any, *, starts: Sequence[str]) -> list[str]:
    """Why the pair of a proposal of a paired test cannot be taken; empty when it can, and for another means. Static.

    Two trials, one case and one control. Either both run a development start as it is, from two different starts;
    or one runs a start as it is and the other is made from the same start by one placement. Which scene is native,
    what differs, what a look at each has to show, why the pair answers the question and what it can support are
    said before anything is set up.
    """
    if not isinstance(handed, Mapping) or handed.get("means") != PAIRED:
        return ["`pair` goes with `\"means\": \"paired_test\"`"] if isinstance(handed, Mapping) and "pair" in handed else []
    if handed.get("decision") != "trial":
        return ["a paired test is proposed with the decision `trial`"]
    trials = [trial for trial in handed.get("trials") or () if isinstance(trial, Mapping)]
    names = [trial.get("name") for trial in trials]
    if len(trials) != 2 or sorted(str(trial.get("kind")) for trial in trials) != ["case", "control"] or any("case" in trial for trial in trials):
        return ["a paired test is two trials, one of the kind `case` and one of the kind `control`, each from a development start"]
    pair = handed.get("pair")
    if not isinstance(pair, Mapping):
        return ["`pair` is one object: `scenes`, `differs`, `condition`, `why`, `supports`"]
    found = [f"`pair`: `{key}` is a text that says something" for key in ("differs", "why", "supports") if not _text(pair.get(key))]
    scenes = pair.get("scenes")
    by_name = {trial["name"]: trial for trial in trials}
    if not isinstance(scenes, Mapping):
        return [*found, "`pair`: `scenes` says which scene is native: `{\"native\": [two trials]}` or `{\"native\": a trial, \"constructed\": the other}`"]
    native, constructed = scenes.get("native"), scenes.get("constructed")
    if constructed is None:
        if not (isinstance(native, list) and sorted(native) == sorted(names)):
            found.append("`pair.scenes`: with two development starts as they are, `native` lists the names of both trials")
        elif any(trial.get("placements") for trial in trials):
            found.append("`pair.scenes`: a scene that is said native has no placement")
        elif trials[0].get("start") == trials[1].get("start") or any(trial.get("start") not in starts for trial in trials):
            found.append(f"`pair.scenes`: two native scenes are two different development starts of {list(starts)}")
        # Framework 0.43.1: with two development starts as they are, the proposal itself says what its session saw in the look at
        # each and whether that establishes the condition. `no` and `inconclusive` are answers the form takes.
        observed = pair.get("observed")
        if not isinstance(observed, Mapping) or sorted(observed) != sorted(str(name) for name in names) or not all(
                isinstance(said, Mapping) and _text(said.get("saw")) and said.get("establishes") in ESTABLISHES for said in observed.values()):
            found.append("`pair`: with two development starts as they are, `observed` says for each of the two trials what you saw in the look at its start and whether that establishes its condition: "
                         f"`{{\"saw\": ..., \"establishes\": one of {list(ESTABLISHES)}}}`")
    else:
        if native not in by_name or constructed not in by_name or native == constructed:
            found.append("`pair.scenes`: `native` and `constructed` name the two trials of the pair")
        else:
            if by_name[native].get("placements"):
                found.append(f"`pair.scenes`: the native scene `{native}` runs its start as it is, without a placement")
            if len(by_name[constructed].get("placements") or ()) != 1:
                found.append(f"`pair.scenes`: the constructed scene `{constructed}` is made by one placement, which moves one thing")
            if by_name[native].get("start") != by_name[constructed].get("start"):
                found.append("`pair.scenes`: the constructed scene is made from a copy of the same development start as the native one")
    condition = pair.get("condition")
    if not isinstance(condition, Mapping) or sorted(condition) != sorted(str(name) for name in names) or not all(_text(value) for value in condition.values()):
        found.append("`pair`: `condition` says for each of the two trials what a look at its scene has to show")
    return found


def qualification_refusals(handed: Any, *, trials: Sequence[str], constructed: str | None, set_up: Mapping[str, bool], retries_left: int, operations: Any) -> list[str]:
    """Why what a session says of the scenes of its pair cannot be taken; empty when it can. Static.

    ``trials``: the names of the two trials; ``constructed``: the one the host makes by a placement (None for two
    native scenes); ``set_up``: by trial, whether its scene stands; ``retries_left``: the further placement attempts
    the pair still has. A scene the host could not set up does not qualify. A further attempt is for the constructed
    scene and gives one placement.
    """
    if not isinstance(handed, Mapping):
        return [f"`{PAIR_FILE}` is one JSON object"]
    scenes = handed.get("scenes")
    if not isinstance(scenes, Mapping) or sorted(scenes) != sorted(trials):
        return [f"`scenes` says of each trial of the pair whether its scene qualifies: {sorted(trials)}"]
    found = []
    for name, said in sorted(scenes.items()):
        if not isinstance(said, Mapping) or type(said.get("qualifies")) is not bool or not _text(said.get("shows")):
            found.append(f"`scenes` of `{name}`: `{{\"qualifies\": true or false, \"shows\": what in the look shows the condition, or what is missing}}`")
        elif said["qualifies"] and not set_up.get(name, False):
            found.append(f"`scenes` of `{name}`: the host could not set this scene up, so it does not qualify")
    retry = handed.get("retry")
    if retry is None:
        return found
    if retries_left <= 0:
        return [*found, "`retry`: no further placement attempt is left for this pair"]
    if not isinstance(retry, Mapping) or retry.get("trial") != constructed or constructed is None:
        return [*found, "`retry`: `trial` is the scene of the pair that is made by a placement" + ("" if constructed else "; this pair has none")]
    if not _text(retry.get("reason")):
        found.append("`retry`: `reason` is a text that says something")
    found += [f"`retry`, placement: {text}" for text in placement_refusals(retry.get("placement"), operations)]
    if isinstance(scenes.get(constructed), Mapping) and scenes[constructed].get("qualifies") is True:
        found.append(f"`retry`: `{constructed}` is said to qualify as it is: a further attempt is for a scene that does not")
    return found


def pair_after(scenes: Mapping[str, Mapping[str, Any]], *, retry: Mapping[str, Any] | None, retries_left: int) -> str:
    """What follows what a session said of the scenes of its pair: ``frozen``, ``retry`` or ``unanswered``. A fixed rule."""
    if all(said.get("qualifies") is True for said in scenes.values()):
        return "frozen"
    return "retry" if (retry is not None and retries_left > 0) else "unanswered"


def native_scenes(observed: Mapping[str, Mapping[str, Any]]) -> dict[str, dict[str, Any]]:
    """What the fixed rule reads of a pair of two development starts as they are, from what its proposal says was seen in each look (framework 0.43.1).

    A scene qualifies when its session says that what it saw establishes the condition (``yes``), and only then:
    ``no`` and ``inconclusive`` do not qualify. No look is taken for such a pair and nothing is placed, so nothing
    else can qualify it.
    """
    return {name: {"qualifies": said.get("establishes") == ESTABLISHES[0], "shows": said.get("saw"), "establishes": said.get("establishes")} for name, said in observed.items()}


def repairs_refusals(handed: Any, *, pending: Sequence[Mapping[str, Any]]) -> list[str]:
    """Why what a Curator's hand-over says of the repairs that are pending cannot be taken; empty when it can, and when none is pending. Static (framework 0.43.1).

    ``pending``: the host's record of each (``task``, ``start``). The hand-over says of each, once, how the failure
    bears on what an entry of the library is said to hold for. What it says is the Curator's; the host checks that it
    is said.
    """
    if not pending or not isinstance(handed, Mapping):
        return []
    wanted = sorted({(str(item["task"]), str(item["start"])) for item in pending})      # a start two checks found is accounted for once
    listed = ", ".join(f"`{task}`/`{start}`" for task, start in wanted)
    said = handed.get("pending_repairs")
    if not isinstance(said, list) or not all(isinstance(item, Mapping) and _text(item.get("account")) for item in said) or sorted((str(item.get("task")), str(item.get("start"))) for item in said) != wanted:
        return [REPAIRS_REFUSAL.format(listed=listed)]
    return []


def request_trace_text(told: Mapping[str, Any]) -> str:
    """``verification/request.md``: the way from a Curator's request to each run that answers it (framework 0.43.1).

    ``told``: ``check``, ``about``, ``question``, ``explanations``, ``would_change``, ``made_at``; ``answer``:
    ``session``, ``means``, ``decision``, ``state`` (the state of the check) and ``why_not``; ``pair`` (None, or
    ``status``, ``native``, ``constructed``, ``differs``, ``why``, ``supports``, ``frozen`` and ``scenes``: by the
    Proposer's name of a trial, ``kind``, ``how``, ``start``, ``handed_as``, ``condition``, ``saw``, ``establishes``);
    ``trials`` (for an answer without a pair: ``name``, ``kind``, ``scene``); ``record`` (for an answer from the
    records: ``run``, ``from_step``, ``to_step``, ``shows``); and ``runs``: each ``scene`` (the name a trial is
    handed on as), ``kind``, ``program`` (which program it is, in words), ``session``, ``library``, ``version``,
    ``bundle``, ``run``, ``valid``, ``completed``, ``quality``, ``signs`` and ``attribution``. Made from the Curator's
    own hand-over, the Proposer's proposal, the host's record of the pair, the public records and the evaluator's
    answers; nothing of the host's own measurements is in it.
    """
    answer, pair = told.get("answer") or {}, told.get("pair")
    lines = ["# Your request to the Proposer: from your question to each run", "",
             "Made from your hand-over, the Proposer's proposal, the host's record of what was set up and frozen, the public records and the",
             "evaluator's answers. A program is named by the session that wrote it; `bundle` is the digest of the frozen bundle a run ran.", "",
             f"## Check `{told['check']}`, about `{told['about']}`", "",
             f"- What you asked ({told.get('made_at') or '-'}): {told['question']}",
             *[f"- An account you named: {line}" for line in told.get("explanations") or ()],
             f"- What would change your decision: {told['would_change']}",
             f"- How the Proposer answered: `{answer.get('means') or '-'}` (session {answer.get('session') or '-'}). Its own account, in its words: `verification/proposals/{told['check']}.json`.",
             f"- State of the check: `{answer.get('state') or '-'}`." + (f" {answer['why_not']}" if answer.get("why_not") else ""), ""]
    record = told.get("record")
    if record:
        lines += [f"The Proposer answered from a record on hand: the run `{record.get('run')}`, control steps {record.get('from_step')} to {record.get('to_step')}. What it says they show: {record.get('shows')}", ""]
    if pair:
        made = "two development starts as they are; the host placed nothing" if pair.get("constructed") is None else "one development start as it is, and one scene the host made from a copy of the same start by moving one thing and nothing else"
        frozen = pair.get("frozen")
        lines += ["## The pair", "",
                  f"- The scenes: {made}.",
                  f"- What differs, in the Proposer's words: {pair.get('differs')}",
                  f"- Why the pair answers the question, in its words: {pair.get('why')}",
                  f"- What it can support, in its words: {pair.get('supports')}",
                  (f"- Frozen with its labels before any run. The program of the task was then that of session {frozen.get('program')}, and the published library `{frozen.get('library')}`." if frozen
                   else f"- Not frozen: the comparison is `{pair.get('status')}`. {pair.get('why_not') or ''}".rstrip()), "",
                  "| scene | label | made how | start | what a look had to show (the Proposer) | what the Proposer says the look shows | establishes the condition |", "|---|---|---|---|---|---|---|"]
        for name, scene in sorted((pair.get("scenes") or {}).items()):
            handed = f"`{scene['handed_as']}` (the Proposer's `{name}`)" if scene.get("handed_as") else f"the Proposer's `{name}` (not run)"
            lines.append(f"| {handed} | {scene.get('kind')} | {scene.get('how')} | `{scene.get('start')}` | {scene.get('condition')} | {scene.get('saw') or '-'} | {scene.get('establishes') or '-'} |")
        lines += ["", "`case` is the challenge and `control` its control." + (" A scene the host made differs from its start by one thing that was moved; the move may have changed several relations of place or of visibility at once." if pair.get("constructed") is not None else ""), ""]
    elif told.get("trials"):
        lines += ["## The trials", "", "| scene | label | the scene it begins from |", "|---|---|---|"]
        lines += [f"| `{trial.get('name')}` | {trial.get('kind')} | {trial.get('scene') or '-'} |" for trial in told["trials"]]
        lines.append("")
    runs = list(told.get("runs") or ())
    if runs:
        word = lambda value: "-" if value is None else "yes" if value else "no"  # noqa: E731
        lines += ["## The runs, by scene and by program", "",
                  "Each scene was run by frozen code and scored by the independent evaluator. `signs`: what the run shows of a failure (`none` when it shows none).", "",
                  "| scene | label | the program that ran | library | bundle | run | its public record | completed | principle 1 | principle 2 | signs |", "|---|---|---|---|---|---|---|---|---|---|---|"]
        for run in runs:
            if not run.get("valid", True):
                lines.append(f"| `{run.get('scene')}` | {run.get('kind') or '-'} | {run.get('program') or '-'} | {run.get('version') or '-'} | - | {'`' + run['run'] + '`' if run.get('run') else '-'} | - | not valid, and not assessed | | | |")
                continue
            quality = run.get("quality") or {}
            lines.append(f"| `{run.get('scene')}` | {run.get('kind') or '-'} | {run.get('program')} (session {run.get('session')}) | `{run.get('library')}` ({run.get('version')}) | {str(run.get('bundle') or '-')[:12]} | `{run.get('run')}` | "
                         f"`verification/trajectories/{run.get('run')}/` | {word(run.get('completed'))} | {quality.get('1', '-')} | {quality.get('2', '-')} | {', '.join(run.get('signs') or ()) or 'none'} |")
        cases = sorted({(str(run.get("scene")), str(run.get("attribution"))) for run in runs if run.get("attribution")})
        if cases:
            lines += ["", "Which program a failure belongs to, by scene (the rule of `verification/" + ATTRIBUTION_FILE + "`): " + "; ".join(f"`{scene}`: `{case}`" for scene, case in cases) + "."]
        lines.append("")
    else:
        lines += ["No run was made for this request.", ""]
    return "\n".join(lines)


def equal_quality(first: Mapping[str, Any], second: Mapping[str, Any]) -> bool:
    """Whether two runs are of equal quality in the sense cost may be compared in: both completed the task, and the evaluator answered ``met`` about both principles for both."""
    met = lambda run: bool(run.get("completed")) and all((run.get("quality") or {}).get(key) == _OK for key in ("1", "2"))  # noqa: E731
    return met(first) and met(second)


def pair_reading(runs: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    """What the two runs of a frozen pair show together. A fixed rule, from the public records and the evaluator's answers.

    ``runs``: by trial, ``{"run", "kind", "completed", "quality", "executed" (the skills the planner ran, in order),
    "control_steps"}``. The two scenes differ, so a difference in what was executed shows where the sequence of the
    code changes and establishes no omission. Control steps are told side by side only at equal quality.
    """
    (first_name, first), (second_name, second) = sorted(runs.items())
    equal = equal_quality(first, second)
    return {
        "trials": {first_name: first.get("run"), second_name: second.get("run")}, "sequence_differs": list(first.get("executed") or ()) != list(second.get("executed") or ()),
        "executed": {first_name: list(first.get("executed") or ()), second_name: list(second.get("executed") or ())}, "equal_quality": equal,
        "control_steps": {first_name: first.get("control_steps"), second_name: second.get("control_steps")} if equal else None,
        "cost": "compared" if equal else "not compared: the two runs are not of equal quality",
        "establishes_an_omission": False,
        "what": "the two scenes differ: a difference in the actions taken shows where the sequence changes, and does not show that an action could be left out in either scene",
    }


# ----------------------------------------------------------------------------------- two runs from the same scene
def comparison_refusals(handed: Any, *, records: Mapping[str, int | None], current: Sequence[str]) -> list[str]:
    """Why the ``comparison`` of a proposal cannot be taken; empty when it can or none is made. Static.

    ``records``: the runs the session was given, each with its last control step; ``current``: those of them that are
    runs of the code that runs now. What the comparison claims is read by :func:`comparison_reading`.
    """
    said = handed.get("comparison") if isinstance(handed, Mapping) else None
    if said is None:
        return []
    if not isinstance(said, Mapping) or said.get("with") not in records or said.get("without") not in records or said.get("with") == said.get("without"):
        return ["`comparison`: `with` and `without` are two different runs you were given"]
    found = []
    if handed.get("means") != "existing_record" or handed.get("decision") != "stop":
        found.append("`comparison` goes with the means `existing_record` and the decision `stop`: it names two runs that are on record")
    if said["with"] not in current and said["without"] not in current:
        found.append("`comparison`: one of the two runs is a run of the code that runs now")
    if not _text(said.get("action")):
        found.append("`comparison`: `action` says what the one run did and the other did not")
    first, last = said.get("from_step"), said.get("to_step")
    limit = records.get(said["with"])
    if type(first) is not int or type(last) is not int or first < 0 or last < first or (limit is not None and last > limit):
        found.append("`comparison`: `from_step` and `to_step` are control steps of the run `with`, the first not after the second")
    return found


def comparison_reading(first: Mapping[str, Any], second: Mapping[str, Any]) -> dict[str, Any]:
    """What a rule can say of two runs a comparison names. One of :data:`COMPARISONS`, with what was missing.

    Each run: ``{"run", "task", "cases", "case", "completed", "quality", "executed", "control_steps", "program"}``.
    ``same_scene_equal_quality``: both began from the same registered start and scene, both completed the task and
    both principles were answered ``met`` for both. Only then are the records given to the Actor and the control
    steps set side by side. Runs from different scenes can motivate a question and establish no omission.
    """
    same = (first["task"], first["cases"], first["case"]) == (second["task"], second["cases"], second["case"])
    equal = equal_quality(first, second)
    status = COMPARISONS[1] if not same else COMPARISONS[0] if equal else COMPARISONS[2]
    missing = [] if same else ["the two runs began from different scenes: a difference between them can motivate a question, and alone does not show that an action could be left out in either scene"]
    if same and not equal:
        missing.append("the two runs are not of equal quality: one did not complete the task, or a principle was not answered `met` for it; cost is not compared")
    return {"status": status, "same_scene": same, "equal_quality": equal, "goes_to_the_actor": status == COMPARISONS[0], "missing": missing,
            "control_steps": {first["run"]: first.get("control_steps"), second["run"]: second.get("control_steps")} if (same and equal) else None,
            "programs": {first["run"]: first.get("program"), second["run"]: second.get("program")}}


def comparable_text(pairs: Sequence[Mapping[str, Any]]) -> str:
    """``comparable.md``: runs from the same start and scene by other frozen code, side by side with the run of the session's own code.

    ``pairs``: ``{"start", "own": {...}, "other": {...}}``, each side with ``name`` (the name the session is given
    the run under), ``completed``, ``quality``, ``executed`` and ``control_steps``. Control steps are told only where
    both runs are of equal quality. Made from the public records and the evaluator's answers; nothing of a role's
    words is in it.
    """
    lines = ["# Runs from the same start and scene, by other frozen code", "",
             "Made from the public records and the evaluator's answers only. `own`: a run of the code of `previous/`; `other`: a run of other",
             "frozen code, whose whole public record is in `comparable/`. Control steps are given only where both runs completed the task and",
             "met both requirements.", ""]
    if not pairs:
        return "\n".join([*lines, "No such run is on record.", ""])
    word = lambda value: "yes" if value else "no"  # noqa: E731
    for pair in pairs:
        equal = equal_quality(pair["own"], pair["other"])
        lines += [f"## Start `{pair['start']}`", "", "| | run | completed | principle 1 | principle 2 | skills executed, in order | control steps |", "|---|---|---|---|---|---|---|"]
        for side in ("own", "other"):
            run = pair[side]
            lines.append(f"| {side} | `{run['name']}` | {word(run.get('completed'))} | {(run.get('quality') or {}).get('1', '-')} | {(run.get('quality') or {}).get('2', '-')} | "
                         f"{', '.join(run.get('executed') or ()) or '-'} | {run.get('control_steps') if equal else 'not compared'} |")
        lines.append("")
    return "\n".join(lines)
