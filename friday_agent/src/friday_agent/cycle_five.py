"""The fifth version of the cycle's harness (framework 0.43.0): three gaps of the fourth, each closed by the smallest change.

The user's instruction of 2026-12-05 (PROJECT.md D110; in full in ``docs/agents/agent-b.md``, B-0187), after the
three-task pilot: "For each gap, identify where the workflow breaks down and make the smallest change needed. Where an
existing mechanism already supports the desired behavior, demonstrate it in CPU acceptance."

Everything here is behind one registration, ``cycle_harness: 5`` with ``actor_harness: 9`` (since framework 0.47.0 also
with ``actor_harness: 10``, which tells a revision the starts its change is run from). A cycle that does not name it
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

**Amended twice before any cycle was registered with it.** Framework 0.43.1 (PROJECT.md D111): a counterexample to the
program of an earlier task is a repair that is pending; a Proposer is given the frozen source of the task's program; a
pair of two development starts says what was seen in each look. Framework 0.43.2 (PROJECT.md D112): three activities are
told apart, each with a question of its own. A check a Curator puts to the evaluator is a replacement check and names
cases the frozen program of their task has completed with both principles met (:func:`starts_flags`,
:func:`starts_only_refusals`); its one request to the Proposer is about the item it verifies, or about an entry a
record ties to it (:func:`request_scope_refusals`), and what it notices of another entry is kept for a later review
(:func:`later_review_refusals`); the host's own check from the ordinary start is made again for each revision made
while the Proposer's questions are put. A pair of two development starts whose looks do not both establish their
conditions has one reselection (:func:`reselection_refusals`), and questions are counted apart from trials.

No text of this module names a task, a thing or a skill.
"""

from __future__ import annotations

import dataclasses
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
# Framework 0.43.2 (the user's five decisions of 2026-12-05 and the three answers of the same day, PROJECT.md D112).
RESELECTIONS = 1                  # "Allow one reselection from the same registered development pool."
ORDINARY_RERUNS = 2               # "Allow at most two additional ordinary-start runs per task."
STARTS_CORRECTIONS = 1            # a hand-over that names an ineligible start has the list of its starts corrected once, outside the role's corrections
REPLACEMENT_PENDING = "pending"   # "If no eligible start exists for a source task, record that replacement verification for that task is pending."
LATER_REVIEW = "later_review"     # where a hand-over of the Curator keeps what it noticed of an entry that is not the item it verifies
# The three activities a development run of a cycle belongs to, apart from the Actor's own development: each answers a question of its own.
ACTIVITIES = ("curator_replacement_check", "proposer_test", "host_independent_check")
# Framework 0.43.3 (the user's review of 2026-12-06, PROJECT.md D113): what one matched start supports, what a record shows of an
# entry running, and what the library records of an item in a task. Each is one fixed reading that every part of the loop uses.
READINGS = ("preserved", "lost", "undetermined", "not_tested")
EXECUTION = ("observed", "not_executed", "undetermined")
CLAIMS = ("replacement", "challenge")       # a start of a check put to the evaluator, and a scene of a request to the Proposer
EVIDENCE = ("replacement_preserved", "check_failed", "replacement_undetermined", "replacement_pending", "not_checked")
# The ladder of centre distances the host tries for a relation beside a thing, nearest first, and the fractions it tries
# between two things, where the registration names none. Host-side: no role is told a number of it.
NEAR_M = (0.07, 0.09, 0.11, 0.13, 0.15)
APART_M = (0.18, 0.21, 0.24, 0.27, 0.30)
BETWEEN = (0.5, 0.4, 0.6, 0.3, 0.7)
TRIED_AT_MOST = 25       # scenes the host tries for one request before it says that it cannot set the scene up
_OK = quality_feedback.ANSWERS[0]
# Framework 0.52.0: the second version of what a Proposer is given (``proposer_harness: 2`` of a registration; the user's instruction of
# 2026-12-11, in full in ``docs/agents/agent-gcp.md``, GCP-0007). "Give the Proposer an accurate account of the scene operations available
# to it. ... It can then choose a native start, a changed initial scene, an intervention during execution, or stop. It also decides whether a
# control would help." Three things, all behind that one term; a cycle that does not name it is told, checked and set up as before.
#
# 1. A placement is realised by the outline of a thing (the host's adapter, ``place``), and the Proposer is told how. What was found in the
#    first GCP campaign: the questions it left unanswered, and the proposals it refused before them, were stopped by the host's own rules and
#    not by the scene. A place beside a thing was a distance between two centres whatever the size of either (a thing that is long in one
#    direction was set inside the thing it was to stand beside); the centre of a fixture was the origin of its model, which need not be the
#    middle of the surface a thing is set on; and a thing could be set only where the movable things themselves start (nothing could stand
#    beside a fixture at the edge). The Proposer was told one sentence, and a later session of the same task, told nothing, asked for the
#    same scene again. The cases and the numbers are in the operator's report, outside Git.
# 2. A scene that is not set up is told with what did not hold (:func:`refusal_account`), in the words of the rules the Proposer was told.
#    This sets aside one sentence of 0.43.0 ("tells one sentence when it cannot"; "The reasons ... stay in the host's record"): the places
#    the host tried and its numbers still stay there, the kind of reason does not.
# 3. A trial may carry one change the host makes during the episode (``during``), which reaches the primitives of
#    :mod:`friday_agent.perturbation` (:func:`during_spec`). The frozen code is told nothing of it.
#
# The Proposer still asks for no coordinate and is given none of the host's.
PROPOSER_HARNESS_VERSIONS = (1, 2)
IN_PLACE = "in_place"                              # a placement that turns a thing where it stands
NEAR_GAP_M = (0.01, 0.02, 0.03, 0.05, 0.08)        # the gaps the host tries for `near`, smallest first: between the thing and what it would first meet
APART_GAP_M = (0.10, 0.14, 0.18)                   # and for `apart`
GAP_CM = (0.5, 40.0)                               # the gap a placement may name itself
TURN_DEG = 180.0                                   # a turn about the vertical is at most this, either way
DIRECTIONS = {"left": (0.0, 1.0), "right": (0.0, -1.0), "toward_robot": (-1.0, 0.0), "away_from_robot": (1.0, 0.0)}     # the robot's frame: x away from it, y to its left
SHIFT_CM = (1.0, 15.0)                             # how far a thing may be shifted during an episode
HAND_WITHIN_CM = (3.0, 30.0)                       # "the hand within N cm of a thing"
HAND_TRAVELLED_CM = (5.0, 60.0)                    # "the hand N cm from where it started"
CARRIED_CM = (5.0, 40.0)                           # "carried N cm from where it stood"
LIFTED_M = 0.05                                    # "raised": this far above where it stood at the start
DURING_FORMS = ("shift", "slip")
WHEN_FORMS = ("hand_within_cm", "lifted", "hand_travelled_cm")
BASIS_FIELDS = ("established", "seen", "uncertain")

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

SCENES_SECTION_2 = """## The scenes you may ask for

A trial begins from one of the development starts ({starts}): starts of this task as the benchmark has them.
`starts/` holds what the public tools gave at a reset of each, before any action: the two camera images, the height
grid made from the depth image, the calibration the tools report, and the robot's own state. You may browse them as
you like: a look uses none of your trials and no placement. What you know of a scene is what such observations show,
together with the records of the runs and `history/`. The host gives you no coordinate of its own and takes none.

Before an episode the host may set things for you, by at most {operations} placement(s) for a trial, applied in the
order you give them. A trial without a placement runs from the start as it is. The host works with the outline of a
thing: the box, with its sides along the robot's two table directions (away from the robot, and to its left), that
holds every part of the thing as seen from above, a handle included. A placement is one of:

- `{{"place": T, "relation": "on", "of": R}}`: T is lowered onto R until it touches it. Where R is a surface of a
  fixture ({surfaces}), over the middle of that surface; where R is a fixture that has one such surface, over that
  surface; otherwise over R's centre of mass. T's own centre of mass goes over that place, so a thing with a handle
  stands with its body there.
- `{{"place": T, "relation": "left_of", "right_of", "in_front_of" or "behind", "of": R, "distance": "near" or
  "apart"}}`: T stands on the table beside R as seen from the robot (`in_front_of`: between R and the robot;
  `behind`: beyond R), in line with the middle of R's outline. The host brings T toward R from that side until T,
  coming down from above, would first meet R or anything else, and sets it back from there by a gap. `near`: a gap
  of {near} cm, the first of these at which the scene stands. `apart`: {apart} cm, the first at which it stands. In
  the place of `distance` you may give `"gap_cm": N` ({gap_low:g} to {gap_high:g}): that gap is tried and no other.
- `{{"place": T, "relation": "between", "of": [A, B]}}`: T stands on the table with the middle of its outline on
  the straight line between the middles of the outlines of A and B: half way, or at the first of {between} of the
  way from A to B at which the scene stands.
- `{{"place": T, "relation": "in_place", "turn_deg": N}}`: T stays where it stands and is turned.

Every placement may carry `"turn_deg": N` (-{turn:g} to {turn:g}): T is turned about the vertical by N degrees from
how it stands at the start, counter-clockwise as seen from above, and is then set. Without it T keeps the turn it
has at the start.

Things a placement may set: {things}. Things a relation may name: {references}. A fixture is not moved, and the
host moves nothing but the things you name.

What the host checks. It lowers the thing from above to its first contact and lets the scene come to rest without
the robot. It then stands behind the scene when all of this holds: the thing that was set stands no more tipped
than at the start, at rest, where it was set; it rests on the table and touches nothing else, or, for `on`, rests
on R; the middle of its outline lies within the part of the table the host uses for this task, which is the box
around the outlines of every thing and fixture of the task at the development starts, widened by {margin:g} cm on
each side; no other thing moved while the scene came to rest; and the task is not already complete. The host does
not check whether the robot can reach or see the thing there: that is part of what a trial shows. Where the thing
came to stand is shown by the records of the run from the scene and, in a paired test, by the look at the scene
before anything runs.

When the host cannot set a scene up it tells you which of these did not hold, and at how many of the places it
tried. A scene that is not set up uses none of the trials that are left.
"""

DURING_SECTION = """## A change during the episode

A trial may also carry `during`: one thing the host does to the scene, once, while the frozen code runs. Nothing
tells the code or its monitor. They learn of it only through what the cameras and the gripper show afterwards, as
they would on a robot when a thing is knocked or slips. `during` is one of:

- `{{"shift": T, "direction": "left", "right", "toward_robot" or "away_from_robot", "by_cm": N, "when": W}}`: T is
  moved by N cm ({shift_low:g} to {shift_high:g}) in that direction as seen from the robot, keeping its height and
  its turn, and is left at rest. It is moved only while it stands at rest at the height it had at the start of the
  episode: a thing that is held, or that has been set on something higher or lower, is not shifted. W names the
  moment, one of:
  - `{{"hand_within_cm": N, "of": R}}`: the first moment the robot's hand (the point between its fingers) is
    within N cm ({within_low:g} to {within_high:g}), in a straight line through space, of the thing R. The host
    measures to the one point its model keeps for R, which lies in or at R's body and is not its surface and not
    always its middle; over a tall thing the height counts. Choose N with room. R may be T itself: the thing the
    hand is coming for moves as the hand arrives. R may be another thing: T then moves while the hand is busy
    elsewhere.
  - `{{"lifted": X}}`: the first moment the thing X has been raised {lifted:g} cm above where it stood at the start
    of the episode. X is not T.
  - `{{"hand_travelled_cm": N}}`: the first moment the hand is N cm ({travelled_low:g} to {travelled_high:g}), in a
    straight line through space, from where it was at the start of the episode.
- `{{"slip": T, "after_carried_cm": N}}`: once T has been raised {lifted:g} cm and is N cm ({carried_low:g} to
  {carried_high:g}), along the table, from where it stood at the start, it is taken out of whatever carries it and
  set at rest straight below where it then is, at the height and the turn it had at the start. The host does not
  look at what lies below it there: choose N so that T is then still over the surface it started on.

T, X and R are things a placement may set: {things}.

What the host checks before the run, and what it does not. Of a shift it checks one thing on its simulator: that
T, moved that far from where it stands in the scene of the trial, would stand by the checks of a placement, with
everything else where the scene has it. By the time of the change other things, and the robot, may be elsewhere,
and that is not checked. Of a slip nothing is checked. The change is made once, at the first moment its condition
holds and, for a shift, T stands at rest. When that moment never comes in a run, nothing is changed: the record of
the trial says so, and what your question asks about is then untested, not answered.

The host's record keeps what it moved and at which step, and the evaluator is given it: what the host moved is told
apart from what the robot did, and only the robot's handling afterwards is judged by the two requirements.

A trial with `during` may carry placements as well. A paired test takes no `during`: for a change during the
episode, propose a trial of the kind `case` and, where a control helps you read it, a second trial of the kind
`control` from the same start without the change. Whether a control helps is yours to decide.
"""

HISTORY_SECTION = """## What earlier questions found

`history/questions.md` holds every question a Proposer session of this campaign put before this session: those of
the tasks before this one, then those of this task (`history/questions.json` holds the same as data). For each
question: its words; the scene or the change during the episode that was asked for; what the host set up or did;
which version of the code ran; the run; what the run showed; whether the task was completed; what the evaluator
answered about each requirement; and what any later version of the code did from the same scene. Where a scene was
not set up, a change never came, or a run ended before the behaviour in question, the entry says so, and that
behaviour is untested. Of this task you also have the records themselves (`records/`). Of the tasks before it you
are given no record: the history is what you have of them.

The host ranks nothing in the history and compares nothing for you. What is alike, what is hard, and what is worth a
run now are yours to judge, from what the trials established and from what this code has been seen doing. A start as
it is may be the best question of a late task; the first task may already warrant a change during the episode.

`/work/out/proposal.json` also carries `basis`, one object, whatever you decide:
`{{"established": what earlier trials established that bears on this decision (name the questions of the history or
the runs), "seen": what the code that runs now has been seen doing in the runs on record, "uncertain": what remains
uncertain, and why that is, or is not, worth a run now}}`.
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

# Framework 0.44.0 (the user, 2026-12-06, PROJECT.md D114): "Once both independent question slots are used, `q2` may still receive its
# one optional retest if it meets the existing eligibility conditions and session, episode and budget limits permit it. Once accepted,
# the retest belongs to the original `q2`. It consumes no new question slot and cannot generate another retest". A session that is
# opened for that retest when no question is left is told so, in the place of the sentence that numbers its question.
QUESTION_NUMBER_OLD = "For this task you may pursue at most {questions} distinct question(s), one proposal for each; this is question {number}.\n"
QUESTION_NUMBER_NONE_LEFT = (
    "For this task you may pursue at most {questions} distinct question(s), one proposal for each, and you have asked them.\n"
    "One of them is still open (below). With this proposal you may test that question again, which can be done once and\n"
    "uses no question, or propose to stop; a proposal of another question is not taken.\n"
)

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
  "no" or "inconclusive", "missing": what the look would have to show and does not}} }}`. `yes`: what you saw
  establishes the condition of that scene. `inconclusive`: the look does not let you tell. `missing` goes with `no`
  and `inconclusive`, and is left out with `yes`. Write what you saw, not what you expect.
- `why`: why this pair answers the question.
- `supports`: what conclusion the pair can support, and what it cannot.

How a pair is set up. Looking at `starts/` uses no placement, and you may look at every start before you choose.
With two development starts as they are, nothing is set up and nothing is placed: the host freezes the pair when
what you saw establishes the condition of both scenes. When a look is `no` or `inconclusive`, nothing is run and
your question stays open for {reselections} reselection: in a short session of yours you are given your proposal with what
you said of each look, and may keep a scene whose look shows its condition and replace the other, or replace both,
from the same development starts. Your question and the conditions you stated stay as they are, and nothing is
moved. When the pair you then name shows both conditions, the host freezes it and runs the frozen code once from
each scene; when it does not, or you find no start that would, the comparison is put on record as `unanswered`.
Once the frozen code has run from a pair, its scenes are not chosen again. With a scene that is made, making it is
that scene's first set-up, whichever of the two it is. After it the pair has {retries} further placement attempt(s),
for one scene only, to use when the host could not set the scene up as asked or when you cannot find the condition
in the look at it; your question, the start underneath and the other scene stay as they are. You are shown the look
at a scene the host made before anything runs, and say for each scene whether it shows its condition. When both do,
the host freezes the pair with its labels and runs the frozen code once from each. When no pair that shows its
conditions is reached within that allowance, the comparison is put on record as `unanswered`.

Questions and trials are counted apart. A question counts once, whatever becomes of it: the starts you first chose
and the ones you chose again are one question. An `unanswered` comparison is one question asked, and uses none of
your trials.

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
TRIALS_DURING = '`{{"name": ..., "start": ..., "placements": [...], "during": {{...}} (may be left out), "kind": "case" or "control"}}`'      # framework 0.52.0
QUALIFICATION_STATUS_OLD = (
    "- `pair/status.md`: what the host says of each scene: that it is set up, or that it could not set it up as asked. It\n"
    "  says nothing else of a scene.\n"
)
QUALIFICATION_STATUS_NEW = (
    "- `pair/status.md`: what the host says of each scene: that it is set up, or that it could not set it up as asked,\n"
    "  with which of its checks did not hold.\n"
)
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

RESELECTION_TEXT = """# The scenes of your paired test: one reselection

You proposed a paired test of two development starts as they are. The look at a start did not establish the
condition you named for its scene, so nothing was run. Your question is still open, and you may choose the starts of
the pair again, once.

## What you are given

- `pair/proposal.json`: your proposal, as the host took it. Your question and the condition of each scene stay as
  you stated them there.
- `pair/status.md`: for each scene, the start you chose, what you said you saw in the look at it, whether you said
  that establishes its condition, and what you said was missing.
- `starts/`: the looks at the development starts ({starts}), each as the public tools gave it at a reset, before any
  action: the two camera images, the height grid made from the depth image, the calibration the tools report, and
  the robot's own state. You may look at every one of them. The host tells you no place, distance or bound of its
  own, and nothing is moved for this pair.

## What you decide

Write `/work/out/{file}`, one JSON object:

- `starts`: for each trial of the pair, the development start its scene runs from: `{{name of a trial: name of a
  start}}`. Keep the start of a scene whose look you said establishes its condition and replace the other, or
  replace both. The two starts differ.
- `observed`: for each trial whose start you replace, what you saw in the look at the new start, in the form your
  proposal used: `{{"saw": ..., "establishes": "yes", "no" or "inconclusive", "missing": what the look would have
  to show and does not}}` (`missing` is left out with `yes`). What you said of a start you keep stands as you said it.
- `none` (in the place of `starts` and `observed`): when no development start would show a condition, why, in a
  sentence.

When the looks at both scenes establish their conditions, the host freezes the pair with its labels and runs the
frozen code once from each. When they do not, or you say `none`, the comparison is put on record as `unanswered`:
one question asked, and none of your trials used. This is the one reselection of this question.

This session may use {allowance:,} tokens; a session that reaches that is stopped, and what `/work/out` holds then is
what is taken.
"""

CURATOR_KINDS = """
### Three kinds of run, three questions

- **Your checks to the evaluator are replacement checks.** They ask whether a task that worked still works when
  code of its own is replaced by the shared entry. The cases you name are therefore cases from which the program
  of their task, as it is frozen, has completed the task with both principles met. `cases.md` marks every case as
  eligible or not, and says which evidence is missing where it is not; you choose among the eligible ones. From
  each, the program as it is and its adapted copy are run. Look at two things and keep them apart: whether the
  entry took over the work you meant it to (`verification/adapters.md`, and what `shared_calls.md` shows of the
  entry in the copy's run), and whether the run kept the task completed with both principles met. Once the
  evidence supports the scope you want to record, this verification can end. The library records a replacement as
  `preserved` in a task from such a pair alone: an eligible case, and in the two runs of the check both the
  program as it is and the copy completing the task with both principles met. Where the program as it is does
  not do so in its own run of the pair, or is not run beside the copy (`with_published`: false), the record says
  `undetermined`; where the entry did not run in the copy, `not tested`. Whether the entry ran, what a copy did by
  itself, and what the scenes of a request to the Proposer showed are recorded beside it, each as what it is:
  none of them counts as a replacement that preserved the task. When a case you name is not
  eligible, the host names it and says what is missing, and you remove it or replace it with an eligible one: that
  correction is for the list of cases alone and uses none of your corrections. When a task has no eligible case,
  its replacement verification is put on record as pending.
- **A question about a condition that no record covers goes to the Proposer** (your one request, below). The
  Proposer decides whether the records suffice, another development start would help, or a scene has to be made.
- **The host checks one ordinary start by itself.** Before anything ran, the host drew one development start of
  the task by a registered rule. The frozen program is run from it, and again after each revision made while the
  Proposer's questions are put; no role chose that start, and no question is behind it. `history.md` tells these
  runs as such.
"""

CURATOR_REQUEST = """
### One request to the Proposer

For this task you may make one request to the Proposer, in this hand-over or in one that follows the runs of your
checks: a question whose answer could change your decision about the item you verify actively, and that the runs on
record cannot answer. The records may cover one condition, for example, while what you write of the entry could
lead a later session to expect it to work in another. It is a check of the route `proposer` (`checks`). Say what is
uncertain (`question`), the accounts the records leave (`explanations`), and which finding would change which claim
of yours about how the entry may be used (`would_change`).

The request is normally about the item itself: `skill` names its entry. It may be about another entry, of your
package or of the published version, only where a record ties that entry to the item and what is uncertain of it
bears on your decision about the item. Then also say `"connection": {{"trace": [runs you were given whose record
points to that entry], "matters": why what is uncertain of it bears on your decision about the item}}`. What you
notice of another entry that does not bear on that decision is no question of this round: keep it under `{later}`
(below), with the records that show it. It stays with the library's record for a later review, and the entry may be
ranked in its own right.

How to answer is the Proposer's to choose: a record on hand, what the evaluator answered, one trial, a paired test,
or stopping with reasons. The runs it asks for are made by the host and scored by the independent evaluator: each
scene is run by the program of the task as it runs now with the published version, and by the copy adapted to your
candidate with your candidate (by the program as it is where no copy was made; with `retain`, by the published
version alone). What they show comes back to you with the Proposer's own account. `verification/{request}` then
sets out the way from your question to each run: the scenes and which of them is the case and which the control,
the frozen program and the version of the library behind each run, where its public record is, and what the
evaluator answered.
{left}

A hand-over that follows the runs of your checks and carries this request states no outcome yet: say
`"outcome": null`, leave the package as it was tested and name no repair. You state the outcome in the hand-over
that follows the answer. There, in your verdict on the request (`verdicts`), also say `"uncertain"`: what the answer
leaves uncertain, or "nothing".

`{later}` (may be left out) is a list of `{{"entry": a shared skill or a function of your package or of the
published version, "observation": what you noticed of it, "records": [runs you were given that show it]}}`.
"""
# Framework 0.43.1: the two sentences of the fourth version's text that spoke of every check, told as the fifth has them.
RANKED_OLD = (
    "same development starts (`checks`, route `evaluator`, with the published version beside the candidate; every check\n"
    "of this hand-over is about that item)."
)
RANKED_NEW = (
    "same development starts (`checks`, route `evaluator`, with the published version beside the candidate; every check\n"
    "of this hand-over is about that item: the checks you put to the evaluator, and the one request to the Proposer,\n"
    "below, which is about that item or about an entry that a record ties to it)."
)
CHECK_SKILL_OLD = "function of the package that is no shared skill; a check about one is put to the `evaluator`), \"question\": what is uncertain,"
CHECK_SKILL_NEW = "function of the package that is no shared skill; a check about one is put to the `evaluator` or is your one request\n    to the Proposer), \"question\": what is uncertain,"
CHECK_ITEM_OLD = "every check of this hand-over is about the one item verified in this round"
CHECK_ITEM_NEW = "every check of this hand-over that is put to the evaluator is about the one item verified in this round"
CURATOR_REQUEST_LEFT = "The request of this task has not been made."
CURATOR_REQUEST_USED = "The request of this task has been made: `checks` of this hand-over asks the Proposer for nothing."

# Framework 0.44.0 (the user, 2026-12-06, PROJECT.md D114): "In formal runs, the host records execution; the Curator interprets decision
# use from the authorized caller code and the path taken in that run. Keep three findings distinct in the library: whether the shared
# implementation ran, what role its return played in a specific decision, and whether independent evidence supports the physical
# judgment. Confirm each finding the evidence supports. If execution and use are clear but there is no independent observation ...,
# mark only physical correctness as `undetermined`. Keep whole-task quality separate and let the cycle proceed."
CALLS_FILE = "shared_calls.md"
CALLS_LINE = (
    f"- `{CALLS_FILE}`: for each run you are given, every entry into the code of a function of the library as the host recorded\n"
    "  it while the program ran: the function of the program that made the call, where in the run it happened, and what came\n"
    "  back. It shows that the code ran and what it returned, also for a function that calls no tool; a run made before the\n"
    "  host kept this record is listed as having none.\n"
)
READINGS_OLD = (
    'Say `"outcome"`, one of {outcomes}, and for each task whose copy ran, in its item of `consolidation`: `"relied"`,\n'
    "whether the code of the copy relied on what the item returned or commanded (one of {readings}), and `\"confirmed\"`,\n"
    "whether an observation that is independent of the program's own check confirmed the effect you predicted (one of\n"
    '{readings}), each with its reason under `"relied_why"` and `"confirmed_why"`.\n'
)
READINGS_NEW = (
    'Say `"outcome"`, one of {outcomes}.\n'
    "For each task whose copy ran, its item of `consolidation` reads the entry in that copy. Three things are kept apart,\n"
    "and each is stated for what the records support:\n\n"
    "- Whether the entry ran is the host's to record and not yours to say: `{calls}` lists every entry into its code in\n"
    "  each run, with the function of the copy that made the call and what came back.\n"
    '- `"relied"`, one of {readings}: whether a decision of the copy\'s code depended on what the entry\n'
    '  returned or commanded. Read it from the code of the copy and from the path one run took, and name that run under\n'
    '  `"run"` (a run of that copy that came back). Under `"relied_why"` say which decision it is and what part the\n'
    "  returned value had in it. That an entry ran and returned a value does not by itself show that anything depended\n"
    "  on it.\n"
    '- `"confirmed"`, one of {readings}: whether an observation that is independent of the program\'s own\n'
    '  check supports what the entry judged or brought about in that run, with its reason under `"confirmed_why"`. Where\n'
    "  the entry ran and your reading of the caller is clear, and no such observation is on record, this alone is\n"
    "  `undetermined`.\n\n"
    "Whether a run completed the task with both principles met is a further thing, and is recorded apart. The host keeps\n"
    "each reading with the copy it was made of, the code of the entry that ran in the run you name, and that run. When the\n"
    "code of the entry is revised afterwards, or a copy is adapted anew, your reading stays a reading of what ran then,\n"
    "and the runs of what replaces it are told for what they show themselves.\n"
)
RUN_REFUSAL = "`consolidation` of `{task}`: `run` names the run of that copy your reading of its caller is made in, one of {runs}"
# Framework 0.45.0 (PROJECT.md D115, finding 4), told only where the registration lets a claim of scope be about a function (`function_scopes`,
# which a sequence of tasks did not carry until framework 0.58.0 and carries since, :data:`friday_agent.sequence.SEQUENCE_ADDENDUM_TERMS`): what the fourth version
# says there, and what a cycle of the fifth version says in its place.
SCOPE_FUNCTION_OLD = "    Of a function, a record shows one thing: whether the same code ran, by a tool call made with it on the call stack.\n"
SCOPE_FUNCTION_NEW = (
    "    Of a function, a record shows one thing: whether the same code ran. The host reads it from its record of the run's\n"
    f"    calls (`{CALLS_FILE}`) and from a tool call made with the function on the call stack: an entry it recorded shows that\n"
    "    the code ran; a run it watched to its end without an entry shows that it did not; a run with neither shows nothing\n"
    "    either way, and supports no claim.\n"
)

CURATOR_ATTRIBUTION = """
### When a run of your checks shows a failure

A run shows a sign when the task was not completed at its end, when a step of it ended otherwise than its skill
predicts, or when the evaluator answered `violated` about it. The host reads every start of your checks by one rule
and says which case it is (`verification/{attribution}`, when results come back):

- `original_program`: the program of a task as it was frozen, run with the published version of the library,
  shows a sign from that start, whatever the copy did there. That is no finding about your candidate. It may be a
  start that program had completed before: both runs stay on record, the run that failed is the one read here and
  the one the Actor is given, and the earlier run is told beside it. What follows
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

Which case a start is says which version of a program ran into a problem. It does not say which function caused
it: say that of a function only where a record shows it of that function. And a run that failed as an episode can
still show something of the entry itself: that it ran, and how its step ended. Keep each observation with the claim
it supports: cite such a run for what it shows of the entry, and not as a run in which the task still worked.

A hand-over that states an outcome while a repair is pending also carries `pending_repairs`: for each repair that
`verification/{original}` tells as pending, `{{"task": the task, "start": the start, "account": one sentence on
how that failure bears on what you claim of an entry of the library}}`. That it does not bear on this claim, or
that the records do not tell, is an answer too, with its reason.
"""
REPAIRS_REFUSAL = (
    "`pending_repairs` says for each repair that `verification/" + ORIGINAL_FILE + "` tells as pending, in one sentence, how the failure bears on what you claim of an entry of the library "
    "(that it does not bear on it, or that the records do not tell, is an answer too, with its reason): "
    "`{{\"task\": ..., \"start\": ..., \"account\": ...}}`, once for each of {listed}"
)
# Framework 0.43.2: what a session that corrects the cases of its checks is told in the place of a refusal, and the sentence of
# the Curator's list of materials on `cases.md` as the fifth version has it.
REFUSED_OLD = "## What the host refused\n\n`/work/out` holds what you handed over. It was refused and nothing of it was run. The refusals, as texts about your files:\n\n"
STARTS_NEW = (
    "## The cases of your checks\n\n"
    "`/work/out` holds what you handed over, and nothing of it was run. One thing is to be corrected: a check you put to the\n"
    "evaluator names a case that is not eligible for a replacement check. Remove each case named below from `cases` of its\n"
    "check, or replace it with a case of the same task that `cases.md` marks as eligible; a check all of whose cases are named\n"
    "below may be left out. Leave everything else as it is, `/work/out/package/` included. This correction is for the list of\n"
    "cases alone and uses none of your corrections.\n\n"
)
CASES_OLD = (
    "- `cases.md`: the catalog of development cases the host can run again, by task, each with the scene it begins from\n"
    "  and the runs on record that began from it.\n"
)
CASES_NEW = (
    "- `cases.md`: the catalog of development cases the host can run again, by task, each with the scene it begins from\n"
    "  and the runs on record that began from it. Each case is marked as eligible for a replacement check or not: it is\n"
    "  eligible when the program of its task, as it is frozen, has a run on record from it that completed the task with\n"
    "  both principles answered `met`, with what that program takes from the library as the library holds it now. Where\n"
    "  a case is not eligible, the line says which evidence is missing.\n"
)
STARTS_FLAG = "check `{check}`: `{task}`/`{start}` is not eligible for a replacement check: {missing}. Remove it, or replace it with a case of that task that `cases.md` marks as eligible"
REQUEST_SCOPE = (
    "check `{check}`: your one request to the Proposer answers a question that could change your decision about the item verified in this round, `{item}` (the entry `{entry}`). "
    "`skill` names another entry, `{skill}`: say `\"connection\": {{\"trace\": [runs you were given whose record points to that entry], \"matters\": why what is uncertain of it bears on your decision about the item}}`. "
    "What you notice of another entry that does not bear on that decision is kept for a later review (`" + LATER_REVIEW + "`), and the entry may be ranked in its own right"
)
REQUEST_NO_ITEM = (
    "check `{check}`: the one request to the Proposer belongs to the item you verify actively, and this hand-over verifies none. "
    "An entry you want examined is ranked, and is then verified in its own right; what you noticed of it may be kept under `" + LATER_REVIEW + "`"
)
RETURN_NEW = "a return asks for no further run of the evaluator: beside the one request to the Proposer of this task, the verification of the round is closed, repaired, or passed to the second item of your ranking"

# Framework 0.43.3 (PROJECT.md D113): what a revision is told of the run that called for it, and of an earlier run of the same code
# from the same start that is handed beside it; and the sentence of its text that counts the runs it is given, as it then is.
ACTOR_CALLED = "This run called for this revision."
ACTOR_BESIDE = "An earlier run of the same code from the same start as {of}, kept beside it for comparison."
# Framework 0.44.0 (PROJECT.md D114): every run that called for a revision is handed. A further one from a start is told as that.
ACTOR_AGAIN = "This run called for this revision as well: a further run of the same code from the same start as {of}."
ACTOR_RUNS_OLD = (
    "once from each of {runs} development starts. What those runs left is below. The runs that count start\n"
    "from other starts, and at some of them things may stand where they stood in none of those {runs}."
)
ACTOR_RUNS_NEW = (
    "from {starts} development starts, with more than one run from {twice} of them (`feedback.md` says which run is which). What\n"
    "those {runs} runs left is below. The runs that count start from other starts, and at some of them things may stand where\n"
    "they stood in none of those {starts}."
)
# What the fourth version's text says the host records as evidence, and what a cycle of the fifth version records.
EVIDENCE_OLD = (
    "4. **Evidence.** The host, not you, records for each entry what the runs show of it in each task: `verified` when a\n"
    "   copy of that task's part adapted to it lost no run the part itself completed with both requirements met, and the\n"
    "   entry ran in such a run; `check_failed` when a copy lost such a run; `unverified` when no run was made for it; and\n"
    "   `execution_undetermined` when a run was made and its record cannot show whether the entry ran (a function that\n"
    "   calls no tool leaves no trace of its own). A session that prepares a later task is given that record beside your\n"
    "   documentation, made the same way for every entry.\n"
)
EVIDENCE_NEW = (
    "4. **Evidence.** The host, not you, records for each entry what the runs show of it in each task, claim by claim, and\n"
    "   tells the claims apart. The replacement: `preserved` when, from an eligible case, the program as it is frozen\n"
    "   and its adapted copy both completed the task with both principles met in the two runs of one check; `lost` when\n"
    "   that program did and the copy did not (the check failed); `undetermined` where those runs do not tell; `not\n"
    "   tested` where the entry did not run in the copy; `pending` where the task has no eligible case. Beside it, each\n"
    "   as what it is: whether the entry ran in the runs of a copy (`observed` when the host recorded an entry into its\n"
    "   code, `not executed` when it watched the whole run and recorded none, `undetermined` for a run it kept no such\n"
    "   record of); what a copy did by itself; what the scenes of your request to the Proposer showed, as a challenge;\n"
    "   and your two readings of the caller (`relied`, `confirmed`), each kept with the copy and the run you read. A\n"
    "   session that prepares a later task is given that record beside your documentation, made the same way for every\n"
    "   entry.\n"
)

ACTOR_COMPARABLE = (
    f"- `{COMPARABLE_FILE}` and `{COMPARABLE_DIR}/`: runs of this task that began from the same start and scene as a run of\n"
    "  `{evidence}/` and were made by other frozen code than `{previous}/`. `" + COMPARABLE_FILE + "` sets each such pair side by side: whether\n"
    "  each run completed the task, what the host's evaluator answered about each requirement, the skills each executed,\n"
    "  and, only where both completed the task and met both requirements, the control steps of each. `" + COMPARABLE_DIR + "/` holds\n"
    "  the whole public record of each such run, as `{trajectories}/` holds those of your own code. Nothing in them says\n"
    "  what to change. Whether your conditions or your plans should change is yours to decide, and leaving the code as\n"
    "  it is is a result like any other.\n"
)


# Framework 0.45.0 (the user's decision of 2026-12-06, PROJECT.md D115: "After an episode, a repairing or adapting Actor may inspect
# shared-function calls and recorded returns for the development runs already handed to that session. Use the Actor's existing run names
# and the corresponding frozen versions. If only entry is known, say so. Preserve the running program's observation boundary."). Told to
# a session that revises a program or adapts a copy; a session that prepares a task that has not run is handed no run and no such file.
ACTOR_CALLS = (
    f"- `{CALLS_FILE}`: for each run you are given, the calls it made into the functions of the library, as the host recorded them\n"
    "  while the run was made: which function was entered, from which function of the program, where in the run, and what it\n"
    "  returned where that is on record. Where only the entry is known, it says so. Each run has the name it has in\n"
    "  `{evidence}/`, with the frozen program and the version of the library that ran. It holds no run you are not given. The\n"
    "  program that ran was told nothing of this record, and a program you hand over is told nothing of it either: what a\n"
    "  program observes while it runs is what it was. A record of this kind says that code ran and what came back, and\n"
    "  nothing of whether what a function judged was right.\n"
)


def actor_calls(*, evidence: str) -> str:
    return ACTOR_CALLS.format(evidence=evidence)


def record() -> dict[str, Any]:
    """What the fifth version adds to the frozen harness of a cycle: its limits, its words, and digests of its texts."""
    from friday_agent import shared_calls

    digest = lambda text: hashlib.sha256(text.encode("utf-8")).hexdigest()  # noqa: E731
    return {
        "version": VERSION,
        "limits": {"late_revisions": LATE_REVISIONS, "requests_of_the_curator_per_task": REQUESTS, "further_placement_attempts_of_a_pair": PAIR_RETRIES, "scenes_tried_for_one_request_at_most": TRIED_AT_MOST,
                   # Framework 0.43.2 (PROJECT.md D112).
                   "reselections_of_a_pair_of_two_development_starts": RESELECTIONS, "further_runs_from_the_ordinary_start_per_task": ORDINARY_RERUNS, "corrections_of_the_starts_of_a_hand_over": STARTS_CORRECTIONS},
        "relations": list(RELATIONS), "distances": list(DISTANCES), "means": list(MEANS), "attributions": list(ATTRIBUTIONS), "pair_states": list(PAIR_STATES), "comparisons": list(COMPARISONS),
        "ordinary_start": "one registered development start other than the first, drawn by a digest of a registered seed before anything runs; the frozen program runs from it once, and the run is read by the signs of a counterexample; "
                          "a revision made while the Proposer's questions are put is run from it again, within the registered number of further runs",
        "late_counterexample": "a valid run of a check that ran the program of the task as it was frozen, with the library it was frozen with, and shows a sign: it goes to the Actor of that task; the revision runs from the failing start and from every start that version had completed",
        "scene_requests": "a relation in words; the host settles the place from its own simulator and tells one sentence when it cannot",
        # Framework 0.43.1 (PROJECT.md D111).
        "establishes": list(ESTABLISHES),
        "native_pair": "two development starts as they are: the proposal says what its session saw in the look at each and whether that establishes the condition; the pair is frozen only when both say `yes`, and nothing is placed at any point; "
                       "a first choice that does not establish both conditions leaves the question open for one reselection from the same starts, with the question and the conditions as they were stated",
        # Framework 0.43.2 (PROJECT.md D112).
        "activities": list(ACTIVITIES),
        "replacement_check": "a check a Curator puts to the evaluator names cases from which the program of their task, as it is frozen, has a run on record that completed the task with both principles answered `met`; "
                             "a case that is not eligible is named with the evidence that is missing, and the list of cases is corrected outside the role's corrections; a task without an eligible case has its replacement verification on record as pending",
        "request_of_the_curator": "about the item verified actively, or about another entry with the records that point to it and why it bears on the decision about the item; what is noticed of another entry apart from that is kept for a later review",
        "questions_and_trials": "counted apart: a question counts once, a first choice of starts and its reselection are one question, and an `unanswered` comparison is one question asked with no trial used",
        "verdicts_of_earlier_cycles": "a Curator is given the verdicts on record in the cycles of the earlier tasks for the development runs of those tasks it is given; no run is evaluated again",
        "earlier_task": "a counterexample to the program of an earlier task is put on record as a repair that is pending, against the program, the version of the library and the start that produced it; no session of that task's Actor is opened in this cycle",
        "records_a_comparison_may_name": "runs of the development records of this cycle that the session was given, and no other record",
        "source_given_to_the_proposer": list(SOURCE_FILES),
        # Framework 0.43.3 (PROJECT.md D113).
        "readings_of_a_matched_start": list(READINGS), "execution_of_an_entry": list(EXECUTION), "evidence_of_an_item_in_a_task": list(EVIDENCE),
        "replacement_claim": "a replacement is `preserved` in a task only from an eligible start with the program as it is frozen and its copy both completing the task with both principles answered `met` in the two runs of one check; "
                             "a scene of a request to the Proposer is told as a challenge and is no replacement check; whether the entry ran, what a copy did by itself and what was read of the caller are told apart",
        "eligible_start": "a run makes a start eligible when it is of the program as it is frozen, ran with what that program takes from the library as the library holds it now, completed the task and has both principles answered `met`",
        "order_of_runs": "runs are read in the order they were put on record, which the cycle keeps apart from the names of the runs",
        "run_that_called_a_revision": "the run that called a revision stands for its start among the records the Actor is handed and is told as such; an earlier run of the same code from the same start that showed no sign is handed beside it for comparison",
        "verdicts_carried": "the verdicts carried from the cycles of earlier tasks are given to the Curator; an Actor and a Proposer are given the verdicts this cycle recorded",
        "counts": "a retest of an open question is no question of the task; a trial is counted as executed when its record is valid, and every attempt is counted beside it",
        "sessions_of_the_curator": "one count for every decision of the host: a session that corrects the cases of a hand-over alone uses none of the role's sessions",
        # Framework 0.44.0 (PROJECT.md D114).
        "failures_that_call_a_revision": "every run that called a revision is handed to the Actor, each under a name of its own with its record and the evaluator's verdicts; one run of the revision from a start serves every failure "
                                         "from it, and each counterexample is read with its own failing run",
        "retest_of_a_question": "a question that is still open may be tested again once, also when no question of the task is left; the retest belongs to its question, uses none, is read like the trials of any proposal, and cannot itself be tested again",
        "repair_retest": "a run of a revision from a start is a retest of that revision: it carries the program it revises and the failures from that start that called for it, and is no trial of the Proposer",
        "revised_comparison": "the two runs of a pair stay with the program the pair was frozen with; what a revision did from the scenes of the pair is told for that revision, and no run is added to complete a pair",
        "calls_into_the_library": "the host records every entry into the code of a function of the library while a program runs, with what called it and what came back; the program is given nothing; the record is the host's and is told to the Curator",
        "execution_of_an_entry_rests_on": "the host's record of the run's calls where the run has one; for a run without it, a tool call with the function on the call stack shows it and nothing else shows either way",
        "what_a_program_may_take": "every name of the package that the program's source or its declaration holds, however it uses it; a reading that finds no call by a name is no finding",
        "reading_of_a_caller": "kept with the copy that was read, the run it was read in and the session that read it; three things are told apart: whether the entry ran (the host's record), what part its return had in a decision of "
                               "the caller (the Curator's reading), and whether an observation independent of the program's own check supports what it judged",
        "quality_feedback_of_an_adaptation": "a session that adapts a copy is given, for each run it is handed, whether the task was completed and the evaluator's word for each principle as it is on record for that run; "
                                             "a verdict that is not on record is told as `unassessed`",
        "texts_sha256": {
            "scenes_section": digest(SCENES_SECTION), "proposer_section": digest(PROPOSER_SECTION), "pair_section": digest(PAIR_SECTION), "comparison_section": digest(COMPARISON_SECTION),
            "means": digest(MEANS_NEW), "request_answer": digest(REQUEST_ANSWER), "request_actor": digest(REQUEST_ACTOR_NEW), "qualification": digest(QUALIFICATION_TEXT), "curator_request": digest(CURATOR_REQUEST + CURATOR_REQUEST_LEFT + CURATOR_REQUEST_USED),
            "curator_attribution": digest(CURATOR_ATTRIBUTION), "actor_comparable": digest(ACTOR_COMPARABLE), "coarse_refusal": digest(coarse_refusal("<name>")),
            "materials": digest(CURRENT_NEW + FEEDBACK_NEW + QUALITY_NEW), "curator_ranked": digest(RANKED_NEW + CHECK_SKILL_NEW + CHECK_ITEM_NEW),
            # Framework 0.43.2 (PROJECT.md D112).
            "reselection": digest(RESELECTION_TEXT), "curator_kinds": digest(CURATOR_KINDS), "curator_cases": digest(CASES_NEW + STARTS_NEW + STARTS_FLAG), "request_scope": digest(REQUEST_SCOPE + REQUEST_NO_ITEM),
            "quality_file": digest(quality_feedback.answers_text((), by_rule=True)),
            # Framework 0.43.3 (PROJECT.md D113).
            "library_scope_head": digest("\n".join(SCOPE_HEAD)), "attribution_file": digest(attribution_text(())),
            "actor_runs": digest(ACTOR_CALLED + ACTOR_BESIDE + ACTOR_AGAIN + ACTOR_RUNS_NEW), "curator_evidence": digest(EVIDENCE_NEW),
            # Framework 0.44.0 (PROJECT.md D114).
            "retest_only": digest(QUESTION_NUMBER_NONE_LEFT), "curator_readings": digest(READINGS_NEW + CALLS_LINE + RUN_REFUSAL), "calls_file_head": digest("\n".join(shared_calls.HEAD)),
            # Framework 0.45.0: the calls of its runs, for a session of the Actor that repairs or adapts.
            "actor_calls": digest(ACTOR_CALLS), "actor_calls_file_head": digest("\n".join(shared_calls.ACTOR_HEAD)), "scope_of_a_function": digest(SCOPE_FUNCTION_NEW),
            "adapter_quality_file": digest(quality_feedback.adapter_text(())),
        },
    }


def _swap(text: str, old: str, new: str, *, what: str) -> str:
    if text.count(old) != 1:
        raise ValueError(f"the fifth version of the cycle's harness changes {what}, which the text holds {text.count(old)} times")
    return text.replace(old, new)


def _cm(values: Sequence[float]) -> str:
    return ", ".join(f"{100.0 * float(value):g}" for value in values)


def scenes_text(operations: Any, *, ladder: Mapping[str, Sequence[float]] | None = None, margin_m: float | None = None) -> str:
    """What a Proposer of the fifth version is told of the scenes it may ask for: the looks, the relations, and what it is told of a scene that is not set up.

    With the first account of the scene operations: one sentence on a refusal, and no number of the host's. With the
    second (framework 0.52.0): how a placement is realised by the outline of a thing, the gaps the host tries
    (``ladder``, as registered), what it checks, the part of the table it uses (``margin_m``), and, where the
    registration gives it, a change during the episode.
    """
    things = ", ".join(f'"{name}"' for name in operations.movable)
    references = ", ".join(f'"{name}"' for name in operations.references)
    starts = ", ".join(f"`{name}`" for name in operations.starts)
    if getattr(operations, "account", 1) != 2:
        return SCENES_SECTION.format(starts=starts, operations=operations.max_operations, things=things, references=references)
    ladder = dict(ladder or {})
    surfaces = ", ".join(f'"{name}"' for name in operations.surfaces) or "this task has none"
    text = SCENES_SECTION_2.format(
        starts=starts, operations=operations.max_operations, things=things, references=", ".join(f'"{name}"' for name in (*operations.references, *operations.surfaces)), surfaces=surfaces,
        near=_cm(ladder.get("near_gap_m") or NEAR_GAP_M), apart=_cm(ladder.get("apart_gap_m") or APART_GAP_M), gap_low=GAP_CM[0], gap_high=GAP_CM[1], turn=TURN_DEG,
        between=", ".join(f"{float(value):g}" for value in (ladder.get("between") or BETWEEN)[1:]), margin=100.0 * float(0.10 if margin_m is None else margin_m))
    if operations.during:
        text += "\n" + DURING_SECTION.format(shift_low=SHIFT_CM[0], shift_high=SHIFT_CM[1], within_low=HAND_WITHIN_CM[0], within_high=HAND_WITHIN_CM[1], lifted=100.0 * LIFTED_M,
                                             travelled_low=HAND_TRAVELLED_CM[0], travelled_high=HAND_TRAVELLED_CM[1], carried_low=CARRIED_CM[0], carried_high=CARRIED_CM[1], things=things)
    return text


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
    account = told.get("scene_account") or {}
    text = _swap(text, learning_cycle.operations_text(operations), scenes_text(operations, **account), what="the section on the scene operations")
    text = _swap(text, TRIALS_OLD.format(), (TRIALS_DURING if getattr(operations, "during", False) else TRIALS_NEW).format(), what="the form of a trial")
    text = _swap(text, CASE_OLD, CASE_NEW, what="the sentence on a case of the catalog")
    text = _swap(text, UNEXPRESSED_OLD, UNEXPRESSED_NEW, what="the sentence on questions that cannot be expressed")
    text = _swap(text, MEANS_OLD, MEANS_NEW, what="the sentence on the kinds of a trial")
    text = _swap(text, "`means`: one of ['existing_record', 'evaluator_query', 'trial', 'control', 'stop'].", f"`means`: one of {list(MEANS)}.", what="the list of means")
    open_questions = list(told.get("open") or ())
    listed = "\n".join(f"- `{item['name']}`: \"{item['question']}\" (the run `{item['run']}`)" for item in open_questions)
    opened = cycle_four.PROPOSER_OPEN.format(listed=listed, questions=int(told["questions"])) if open_questions else ""
    section = PROPOSER_SECTION.format(questions=int(told["questions"]), number=int(told["number"]), open=opened).rstrip("\n") + "\n\n"
    if told.get("retest_only"):
        section = _swap(section, QUESTION_NUMBER_OLD.format(questions=int(told["questions"]), number=int(told["number"])), QUESTION_NUMBER_NONE_LEFT.format(questions=int(told["questions"])), what="the sentence that numbers a question")
    section += PAIR_SECTION.format(retries=int(told.get("retries", PAIR_RETRIES)), reselections=int(told.get("reselections", RESELECTIONS))) + "\n" + COMPARISON_SECTION + "\n"
    if told.get("history"):
        section = HISTORY_SECTION.format() + "\n" + section      # framework 0.52.0: what earlier questions found, before the questions of this task
    return cycle_four._before(text, "## How your proposal is used", section, what="the questions of a task")


def request_text(text: str, *, operations: Any, retries: int = PAIR_RETRIES, reselections: int = RESELECTIONS, scene_account: Mapping[str, Any] | None = None, history: bool = False) -> str:
    """The text of a Proposer session that answers a request of the Curator, with what the fifth version changes: the scenes, that how to answer is its choice, and what of its runs may reach the Actor.

    The sentences on the evaluator's answers and on the means are those a task's own question is told, so that one text
    holds one list of means and names no file of requests.
    """
    from friday_agent import cycle_four, learning_cycle

    text = _materials(text)
    text = cycle_four._swap(text, cycle_four.PROPOSER_QUERY_OLD, cycle_four.PROPOSER_QUERY_NEW, what="the sentence on a question to the evaluator")
    text = _swap(text, learning_cycle.operations_text(operations), scenes_text(operations, **(scene_account or {})), what="the section on the scene operations")
    text = _swap(text, TRIALS_OLD.format(), (TRIALS_DURING if getattr(operations, "during", False) else TRIALS_NEW).format(), what="the form of a trial")
    text = _swap(text, CASE_OLD, CASE_NEW, what="the sentence on a case of the catalog")
    if UNEXPRESSED_OLD in text:
        text = _swap(text, UNEXPRESSED_OLD, UNEXPRESSED_NEW, what="the sentence on questions that cannot be expressed")
    text = _swap(text, MEANS_OLD, MEANS_NEW, what="the sentence on the kinds of a trial")
    text = _swap(text, "`means`: one of ['existing_record', 'evaluator_query', 'trial', 'control', 'stop'].", f"`means`: one of {list(MEANS)}.", what="the list of means")
    text = _swap(text, REQUEST_ACTOR_OLD, REQUEST_ACTOR_NEW, what="the sentence on the Actor")
    block = "## How you answer the request\n\n" + REQUEST_ANSWER.format(means=list(MEANS)) + "\n" + PAIR_SECTION.format(retries=retries, reselections=reselections) + "\n"
    if history:
        block = HISTORY_SECTION.format() + "\n" + block
    return cycle_four._before(text, "## How your proposal is used", block, what="how a request is answered")


def qualification_text(*, left: int, allowance_tokens: int, operations: Any, scene_account: Mapping[str, Any] | None = None) -> str:
    """The task of the session that says of each scene of its pair whether it shows its condition; the form of a placement is told again, for the one further attempt."""
    text = QUALIFICATION_TEXT.format(file=PAIR_FILE, left=int(left), allowance=int(allowance_tokens), scenes=scenes_text(dataclasses.replace(operations, during=False) if getattr(operations, "during", False) else operations, **(scene_account or {})))
    if getattr(operations, "account", 1) == 2:
        # Framework 0.52.0: what the host says of a scene it could not set up is what did not hold, and the session is told so.
        text = _swap(text, QUALIFICATION_STATUS_OLD, QUALIFICATION_STATUS_NEW, what="the sentence on `pair/status.md`")
    return text


def reselection_text(*, allowance_tokens: int, operations: Any) -> str:
    """The task of the session that chooses the starts of its pair of two development starts again, once (framework 0.43.2). Nothing is placed, and no form of a placement is told."""
    return RESELECTION_TEXT.format(file=PAIR_FILE, allowance=int(allowance_tokens), starts=", ".join(f"`{name}`" for name in operations.starts))


def curator_text(text: str, told: Mapping[str, Any]) -> str:
    """The Curator's task of the fourth version with what the fifth adds: the three kinds of run, the one request to the Proposer, and how a failure in a run of its checks is told apart.

    ``told``: ``request_left`` (whether the request of this task is still to make) and ``starts_only`` (framework
    0.43.2: the session corrects the cases of its checks and nothing else).
    """
    from friday_agent import cycle_four

    # Framework 0.43.1: the item verified actively and its one request are told where the fourth version's text spoke of every check.
    text = _swap(text, RANKED_OLD, RANKED_NEW, what="the sentence on the checks of the item verified actively")
    text = _swap(text, CHECK_SKILL_OLD, CHECK_SKILL_NEW, what="the sentence on a check about a function")
    # Framework 0.43.2: the cases a check to the evaluator may name are marked, and a correction of them alone is told as what it is.
    text = _swap(text, CASES_OLD, CASES_NEW, what="the sentence on `cases.md`")
    if told.get("starts_only"):
        text = _swap(text, REFUSED_OLD, STARTS_NEW, what="what a session that corrects the cases of its checks is told")
    if EVIDENCE_OLD in text:
        # Framework 0.43.3: what the host records as evidence in a cycle of this version, claim by claim.
        text = _swap(text, EVIDENCE_OLD, EVIDENCE_NEW, what="the item on the evidence the host records")
    # Framework 0.44.0: the reading by task of a return, as three things kept apart, and the host's record of the calls into the library.
    text = _swap(text, READINGS_OLD.format(outcomes=list(cycle_four.OUTCOMES), readings=list(cycle_four.READINGS)),
                 READINGS_NEW.format(outcomes=list(cycle_four.OUTCOMES), readings=list(cycle_four.READINGS), calls=CALLS_FILE), what="what a return says of each adapted copy")
    text = cycle_four._before(text, "- `invocations.md`:", CALLS_LINE, what="the record of the calls into the library")
    if SCOPE_FUNCTION_OLD in text:
        # Framework 0.45.0: where a claim of scope may be about a function, what a record shows of one is told as the host reads it in this version.
        text = _swap(text, SCOPE_FUNCTION_OLD, SCOPE_FUNCTION_NEW, what="what a record shows of a function")
    block = (CURATOR_KINDS + CURATOR_REQUEST.format(left=CURATOR_REQUEST_LEFT if told.get("request_left") else CURATOR_REQUEST_USED, request=REQUEST_FILE, later=LATER_REVIEW)
             + CURATOR_ATTRIBUTION.format(attribution=ATTRIBUTION_FILE, original=ORIGINAL_FILE))
    return cycle_four._before(text, "### When the runs come back", block.lstrip("\n") + "\n", what="the request to the Proposer")


def reading_run_refusals(handed: Any, runs: Mapping[str, Sequence[str]]) -> list[str]:
    """Why the run a return's reading of a caller names cannot be taken; empty when it can (framework 0.44.0). Static.

    ``runs``: by task whose copy ran, the valid runs of that copy that came back. The reading of a caller is made
    in one of them, and the host keeps it with that run and with the copy that made it.
    """
    said = handed.get("consolidation") if isinstance(handed, Mapping) else None
    by_task = {item.get("task"): item for item in said if isinstance(item, Mapping)} if isinstance(said, list) else {}
    return [RUN_REFUSAL.format(task=task, runs=sorted(of_copy)) for task, of_copy in sorted(runs.items()) if task in by_task and of_copy and by_task[task].get("run") not in of_copy]


def actor_runs_text(text: str, *, runs: int, twice: int, starts: int | None = None) -> str:
    """The text of a revision that is handed more than one run from ``twice`` of its starts: its sentence on how often the code has run says what holds (framework 0.43.3).

    ``starts``: the starts the ``runs`` began from (framework 0.44.0: a start may have more than two runs, when more
    than one failure from it called for the revision); without it, one run more from each of the ``twice`` starts.
    """
    if not twice:
        return text
    return _swap(text, ACTOR_RUNS_OLD.format(runs=runs), ACTOR_RUNS_NEW.format(runs=runs, twice=twice, starts=runs - twice if starts is None else starts), what="how often the code of a revision has run")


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


def _within(value: Any, bounds: Sequence[float]) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and bounds[0] <= value <= bounds[1]


def placement_refusals_2(placement: Any, operations: Any) -> list[str]:
    """Why one placement is not one the host can be asked for under the second account of the scene operations (framework 0.52.0); empty when it is. Static."""
    relations = (*RELATIONS, IN_PLACE)
    if not isinstance(placement, Mapping) or placement.get("relation") not in relations:
        return [f"a placement is a mapping whose `relation` is one of {list(relations)}"]
    relation = placement["relation"]
    beside = relation not in ("on", "between", IN_PLACE)
    fields = ("place", "relation", "turn_deg") if relation == IN_PLACE else ("place", "relation", "of", "turn_deg", *(("distance", "gap_cm") if beside else ()))
    found = [f"`{key}` is not a field of a placement `{relation}`: a placement gives no coordinate" for key in sorted(set(placement) - set(fields))]
    if placement.get("place") not in operations.movable:
        found.append(f"`place` is one of {list(operations.movable)}")
    if "turn_deg" in placement and not _within(placement["turn_deg"], (-TURN_DEG, TURN_DEG)):
        found.append(f"`turn_deg` is a number from -{TURN_DEG:g} to {TURN_DEG:g}")
    if relation == IN_PLACE:
        return found if "turn_deg" in placement else [*found, "a placement `in_place` gives `turn_deg`: it turns the thing where it stands, and does nothing else"]
    of, named = placement.get("of"), (*operations.references, *(operations.surfaces if relation == "on" else ()))
    if relation == "between":
        if not (isinstance(of, list) and len(of) == 2 and all(name in operations.references for name in of) and of[0] != of[1] and placement.get("place") not in of):
            found.append(f"with `between`, `of` is two different things of {list(operations.references)}, neither the thing that is set")
        return found
    if of not in named:
        found.append(f"`of` is one of {list(named)}")
    elif of == placement.get("place"):
        found.append("`of` names the thing that is set: a relation is to another thing")
    if beside:
        if ("distance" in placement) == ("gap_cm" in placement):
            found.append(f"a placement beside a thing gives `distance`, one of {list(DISTANCES)}, or `gap_cm`, and not both")
        elif "distance" in placement and placement["distance"] not in DISTANCES:
            found.append(f"`distance` is one of {list(DISTANCES)}")
        elif "gap_cm" in placement and not _within(placement["gap_cm"], GAP_CM):
            found.append(f"`gap_cm` is a number from {GAP_CM[0]:g} to {GAP_CM[1]:g}")
    return found


def during_refusals(during: Any, operations: Any) -> list[str]:
    """Why the change a trial asks the host to make during the episode is not one of the registered forms (framework 0.52.0); empty when it is. Static."""
    form = next((name for name in DURING_FORMS if isinstance(during, Mapping) and name in during), None)
    if form is None or sum(name in during for name in DURING_FORMS) != 1:
        return [f"`during` is one change, a mapping with one of {list(DURING_FORMS)}"]
    movable = list(operations.movable)
    if form == "slip":
        found = [f"`{key}` is not a field of a slip" for key in sorted(set(during) - {"slip", "after_carried_cm"})]
        if during["slip"] not in movable:
            found.append(f"`slip` names one of {movable}")
        if not _within(during.get("after_carried_cm"), CARRIED_CM):
            found.append(f"`after_carried_cm` is a number from {CARRIED_CM[0]:g} to {CARRIED_CM[1]:g}")
        return found
    found = [f"`{key}` is not a field of a shift" for key in sorted(set(during) - {"shift", "direction", "by_cm", "when"})]
    if during["shift"] not in movable:
        found.append(f"`shift` names one of {movable}")
    if during.get("direction") not in DIRECTIONS:
        found.append(f"`direction` is one of {list(DIRECTIONS)}")
    if not _within(during.get("by_cm"), SHIFT_CM):
        found.append(f"`by_cm` is a number from {SHIFT_CM[0]:g} to {SHIFT_CM[1]:g}")
    when = during.get("when")
    moment = next((name for name in WHEN_FORMS if isinstance(when, Mapping) and name in when), None)
    if moment is None or sum(name in when for name in WHEN_FORMS) != 1:
        return [*found, f"`when` names the moment, a mapping with one of {list(WHEN_FORMS)}"]
    if moment == "hand_within_cm":
        found += [f"`{key}` is not a field of that moment" for key in sorted(set(when) - {"hand_within_cm", "of"})]
        if not _within(when["hand_within_cm"], HAND_WITHIN_CM):
            found.append(f"`hand_within_cm` is a number from {HAND_WITHIN_CM[0]:g} to {HAND_WITHIN_CM[1]:g}")
        if when.get("of") not in movable:
            found.append(f"`of`, the thing the hand comes near, is one of {movable}")
    elif moment == "lifted":
        found += [f"`{key}` is not a field of that moment" for key in sorted(set(when) - {"lifted"})]
        if when["lifted"] not in movable or when["lifted"] == during["shift"]:
            found.append(f"`lifted` names one of {movable} other than the thing that is shifted: a thing that is taken up does not stand")
    else:
        found += [f"`{key}` is not a field of that moment" for key in sorted(set(when) - {"hand_travelled_cm"})]
        if not _within(when["hand_travelled_cm"], HAND_TRAVELLED_CM):
            found.append(f"`hand_travelled_cm` is a number from {HAND_TRAVELLED_CM[0]:g} to {HAND_TRAVELLED_CM[1]:g}")
    return found


def during_spec(during: Mapping[str, Any], *, simulator_name: Any, note: str) -> dict[str, Any]:
    """The registered perturbation (:mod:`friday_agent.perturbation`) that makes the change a trial asked for: the mapping its file holds. Host side.

    ``simulator_name``: from the public name of a thing to the name the simulator has for it (the host's adapter). The
    directions are the robot's (x away from it, y to its left), which are the simulator's table directions.
    """
    if "slip" in during:
        return {"kind": "carried_object_set_down", "object": simulator_name(during["slip"]), "lifted_m": LIFTED_M, "moved_m": round(float(during["after_carried_cm"]) / 100.0, 4), "offset_xy": [0.0, 0.0], "note": note}
    along, by = DIRECTIONS[during["direction"]], float(during["by_cm"]) / 100.0
    told = {"object": simulator_name(during["shift"]), "offset_xy": [round(along[0] * by, 4), round(along[1] * by, 4)], "note": note}
    when = during["when"]
    if "hand_within_cm" in when:
        return {"kind": "standing_object_shifted_on_approach", **told, "approached": simulator_name(when["of"]), "within_m": round(float(when["hand_within_cm"]) / 100.0, 4)}
    if "lifted" in when:
        return {"kind": "standing_object_shifted_after_lift", **told, "lifted": simulator_name(when["lifted"]), "lifted_m": LIFTED_M, "also": []}
    return {"kind": "standing_object_shifted_in_motion", **told, "after_hand_travel_m": round(float(when["hand_travelled_cm"]) / 100.0, 4)}


def basis_refusals(handed: Any) -> list[str]:
    """Why a proposal does not say what it rests on (framework 0.52.0, where the session is given the history of the questions); empty when it does. Static."""
    if not isinstance(handed, Mapping):
        return []
    basis = handed.get("basis")
    if not isinstance(basis, Mapping) or set(basis) != set(BASIS_FIELDS) or not all(_text(basis[key]) for key in BASIS_FIELDS):
        return ['`basis`: one object, `{"established": what earlier trials established that bears on this decision, "seen": what the code that runs now has been seen doing, '
                '"uncertain": what remains uncertain and why that is, or is not, worth a run now}`, each a sentence or more']
    return []


def placement_refusals(placement: Any, operations: Any) -> list[str]:
    """Why one placement is not a relation the host can be asked for; empty when it is. Static."""
    if getattr(operations, "account", 1) == 2:
        return placement_refusals_2(placement, operations)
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
    if "during" in trial:
        # Framework 0.52.0: one change the host makes during the episode, where the registration gives it.
        if not getattr(operations, "during", False):
            found.append(f"trial `{name}`: `during` is not a field of a trial here: nothing changes during an episode")
        elif "case" in trial:
            found.append(f"trial `{name}`: a case of the catalog is run as it is registered, without a change during the episode")
        else:
            found += [f"trial `{name}`, `during`: {text}" for text in during_refusals(trial["during"], operations)]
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
        told["trials"] = [{key: value for key, value in trial.items() if key not in ("placements", "during")} if isinstance(trial, Mapping) else trial for trial in trials]
    told.pop("basis", None)       # framework 0.52.0: what a proposal rests on is the fifth version's field, checked by :func:`basis_refusals`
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
    # Framework 0.52.0: a change the host was asked to make during the episode is told with the scene, as it was asked for. Whether its moment
    # came in a run is told with that run.
    during = "" if not trial.get("during") else "; during the episode the host was to make one change, once, of which the code is told nothing, as asked: " + json.dumps(trial["during"], ensure_ascii=False)
    if not trial.get("placements"):
        return "a development start of the benchmark, as it is" + during
    # Framework 0.43.1: what the host did is told as it is. It moved the things that are named, and nothing else; a move can
    # change more relations than the one that was asked for.
    moved = ", ".join(f"`{name}`" for name in dict.fromkeys(str(placement.get("place")) for placement in trial["placements"]))
    return f"a copy of a development start in which the host moved {moved} before the episode and nothing else, as asked: " + json.dumps(trial["placements"], ensure_ascii=False) + during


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


def _candidates_2(placement: Mapping[str, Any], ladder: Mapping[str, Sequence[float]]) -> list[dict[str, Any]]:
    """The placements by outline the host's adapter is given for one placement, in the order they are tried (framework 0.52.0; host-side)."""
    relation, thing = placement["relation"], placement["place"]
    turn = {"turn_deg": float(placement["turn_deg"])} if "turn_deg" in placement else {}
    if relation == IN_PLACE:
        return [{"op": "turn", "thing": thing, **turn}]
    if relation == "on":
        return [{"op": "on", "thing": thing, "of": placement["of"], **turn}]
    if relation == "between":
        return [{"op": "between", "thing": thing, "of": list(placement["of"]), "fraction": float(fraction), **turn} for fraction in ladder.get("between") or BETWEEN]
    if "gap_cm" in placement:
        gaps: Sequence[float] = (float(placement["gap_cm"]) / 100.0,)
    else:
        gaps = ladder.get(f"{placement['distance']}_gap_m") or (NEAR_GAP_M if placement["distance"] == "near" else APART_GAP_M)
    return [{"op": "beside", "thing": thing, "of": placement["of"], "direction": relation, "gap_m": round(float(gap), 4), **turn} for gap in gaps]


def standing_refusals(asked: Mapping[str, Any], realised: Mapping[str, Any]) -> list[str]:
    """Why the host cannot stand behind a scene it set by outline: the checks of :func:`friday_agent.learning_cycle.feasibility_refusals`, and what the thing touches where it does not rest alone."""
    from friday_agent import learning_cycle

    found = learning_cycle.feasibility_refusals(asked, realised)
    for operation in asked.get("operations") or ():
        touches = (realised["facts"]["things"].get(operation["thing"]) or {}).get("touches") or ()
        if touches:
            found.append(f"trial `{asked.get('name')}`: the {operation['thing']} touches the {' and the '.join(touches)} there")
    return found


def refusal_account(name: str, tried: Sequence[Mapping[str, Any]], *, what: str = "this scene") -> list[str]:
    """What a role is told when the host cannot set a scene up, under the second account (framework 0.52.0): the sentence it always was told, and which checks did not hold at how many of the places tried. No place and no number of the host's simulator."""
    reasons: dict[str, int] = {}
    for attempt in tried:
        for said in dict.fromkeys(attempt["refusals"]):
            reason = said.split(": ", 1)[1] if ": " in said else said
            reasons[reason] = reasons.get(reason, 0) + 1
    places = f"{len(tried)} place" + ("" if len(tried) == 1 else "s")
    held = "; ".join(f"at {count} of them, {reason}" for reason, count in reasons.items())
    return [f"trial `{name}`: the host could not set {what} up as asked. It tried {places}: {held}."]


def realise_placed(world: Any, trial: Mapping[str, Any], *, ladder: Mapping[str, Sequence[float]] | None = None, at_most: int = TRIED_AT_MOST) -> dict[str, Any]:
    """Set up the scene of one trial by the outlines of its things, in the host's simulator, and say whether the host can stand behind it (framework 0.52.0).

    What :func:`realise_relational` does, with the adapter's ``place`` in the place of its centres and offsets, and
    with what did not hold told to the role (:func:`refusal_account`). ``state``: the scene that stands, as the
    simulator has it. A trial that asks for a shift during the episode has one more check, made after the scene stands
    and leaving it as it is: that the thing, moved that far from where it stands in the scene, would stand by the
    same checks (``shift``).
    """
    ladder = dict(ladder or {})
    listed = [_candidates_2(placement, ladder) for placement in trial.get("placements") or ()]
    tried: list[dict[str, Any]] = []

    def attempt(operations: Sequence[Mapping[str, Any]]) -> tuple[dict[str, Any], list[str]]:
        world.restore(trial["start"])
        placed = {}
        for operation in operations:
            placed[operation["thing"]] = [round(float(value), 4) for value in world.place(operation)["xy"]]
        world.settle()
        realised = {"placed": placed, "facts": world.facts()}
        return realised, list(dict.fromkeys(standing_refusals({"name": trial.get("name"), "operations": list(operations)}, realised)))

    stands: dict[str, Any] | None = None
    for operations in itertools.islice(itertools.product(*listed), at_most):
        realised, refusals = attempt(operations)
        tried.append({"operations": list(operations), "refusals": refusals})
        if not refusals:
            stands = {"placed": realised["placed"], "facts": realised["facts"], "operations": list(operations), "state": world.state() if hasattr(world, "state") else None}
            break
    if stands is None:
        return {"refusals": refusal_account(str(trial.get("name")), tried), "placed": {}, "facts": {}, "operations": [], "tried": tried}
    during = trial.get("during") or {}
    shift = None
    if "shift" in during:
        along, by = DIRECTIONS[during["direction"]], float(during["by_cm"]) / 100.0
        moved = {"op": "shift", "thing": during["shift"], "offset_m": [round(along[0] * by, 4), round(along[1] * by, 4)]}
        realised, refusals = attempt([*stands["operations"], moved])
        shift = {"operation": moved, "refusals": refusals, "facts": realised["facts"]}
        if refusals:
            return {"refusals": refusal_account(str(trial.get("name")), [{"refusals": refusals}], what="the change during the episode"), "placed": {}, "facts": {}, "operations": [], "tried": tried, "shift": shift}
    return {"refusals": [], **stands, "tried": tried, **({"shift": shift} if shift else {})}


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
            words += [said.get(key) for said in pair["observed"].values() if isinstance(said, Mapping) for key in ("saw", "missing")]
    if isinstance(comparison, Mapping):
        words.append(comparison.get("action"))
    if isinstance(retry, Mapping):
        words.append(retry.get("reason"))
    if isinstance(handed.get("scenes"), Mapping):
        words += [said.get("shows") for said in handed["scenes"].values() if isinstance(said, Mapping)]
    if isinstance(handed.get("observed"), Mapping):        # framework 0.43.2: what a session saw at the one reselection of its pair
        words += [said.get(key) for said in handed["observed"].values() if isinstance(said, Mapping) for key in ("saw", "missing")]
    words.append(handed.get("none"))
    if isinstance(handed.get("basis"), Mapping):           # framework 0.52.0: what a proposal rests on, in its session's words
        words += [handed["basis"].get(key) for key in BASIS_FIELDS]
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
        # Framework 0.44.0: two checks may make the same program fail from one start; each failure has a section of its own, named by its check.
        several = sum(1 for other in found if (other["task"], other["start"]) == (item["task"], item["start"])) > 1
        lines += [f"## Task `{item['task']}`, start `{item['start']}`" + (f", check `{item['check']}`" if several and item.get("check") else ""), "",
                  f"- The run: `{item['run']}`, by the program of {whose} with the library `{item['library']}`. Signs: {', '.join(item['signs'])}."]
        if item.get("completed_before"):
            # Framework 0.43.3: the same program had completed this start before. Both runs are on record, and the failure is the run told here.
            lines.append(f"- The same program had completed the task with both principles met from this start before, in the run `{item['completed_before']}`. Both runs stay on record; the run that failed is the one read here.")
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
        if revision.get("given"):
            # Framework 0.43.3: the way from the failure to the revision: which records the Actor's session was handed, and under which names.
            given = revision["given"]
            lines.append("- What the Actor's session was handed: " + "; ".join(
                f"`{told['run']}` as `{told['name']}`" + (" (another failure of the same program from the same start, which called for the revision as well; it has a section of its own)" if told.get("another_failure_from_this_start")
                                                         else " (the run that called for the revision)" if told.get("called") else " (an earlier run of the same program from the same start, kept beside it for comparison)" if told.get("beside") else "")
                for told in given) + ".")
        lines += [f"- The Actor of the task revised it: session {revision['session']}, from the program of session {item['program']} with the library `{revision['library']}`.",
                  f"- The program that runs now: session {revision['session'] if revision.get('kept') else item['program']}." + (f" {revision['why']}" if revision.get("why") else ""), "",
                  "| start | the version before: run | completed | principle 1 | principle 2 | the revision: run | completed | principle 1 | principle 2 |", "|---|---|---|---|---|---|---|---|---|"]
        for side in item.get("sides") or ():
            before, after = side.get("before") or {}, side.get("after") or {}
            lines.append(f"| `{side['start']}`{' (failing)' if side.get('failed_before') else ''} | `{before.get('run', '-')}` | {word(before.get('completed'))} | {(before.get('quality') or {}).get('1', '-')} | {(before.get('quality') or {}).get('2', '-')} | "
                         f"`{after.get('run', '-')}` | {word(after.get('completed'))} | {(after.get('quality') or {}).get('1', '-')} | {(after.get('quality') or {}).get('2', '-')} |")
        for side in item.get("sides") or ():
            told = side.get("completed_before")
            others = [run for run in side.get("failures_from_this_start") or () if run != (side.get("before") or {}).get("run")]
            if not told and not others:
                continue
            # Framework 0.44.0: every run of the version before from this start, each as what it is; one run of the revision serves every failure from it.
            parts = ["the run that failed, in the table"]
            parts += [f"the run `{run}`, which failed from it in another check of yours and called for the revision as well (its own section above or below)" for run in others]
            if told:
                parts.append(f"the earlier run `{told['run']}` (completed: {word(told.get('completed'))}; principle 1: {(told.get('quality') or {}).get('1', '-')}; principle 2: {(told.get('quality') or {}).get('2', '-')})")
            count = {2: "two", 3: "three"}.get(len(parts), str(len(parts)))
            lines += ["", f"From `{side['start']}` the version before has {count} runs on record: " + (", and ".join(parts) if len(parts) == 2 else "; ".join(parts)) + "."
                          + (" The one run of the revision from this start, in the table, is the retest for each of these failures." if others else "")]
        lines.append("")
    return "\n".join(lines)


def attribution_text(rows: Sequence[Mapping[str, Any]]) -> str:
    """``verification/attribution.md``: for each start of each check that came back, which case it is by the fixed rule, and the two readings beside it.

    Framework 0.43.3: the readings are those of :func:`matched_reading` (a row carries ``reading``). A row of 0.43.2
    (``entry_ran_in_the_copy``, ``success_kept``) is told as it was recorded.
    """
    lines = ["# Which program a failure belongs to", "",
             "By one rule, from the runs of each start of your checks (your task text says what each word means). `signs`: what the run shows;",
             "`-` where no valid run was made.", "",
             "The last two columns are two further readings of the same runs, and they are kept apart. `the entry in the copy's run`: what the",
             "records of the copy's run show of the entry of the check. `observed`: it ran (the host recorded an entry into its code, or a",
             "step of it). `not executed`: the host watched the whole run and recorded no entry into it (or the package that ran defines no",
             "such function, or it is an entry of the catalog and the planner's rows hold no step of it). `undetermined`: a run made before",
             "the host kept its record of calls shows nothing either way of a function that calls no tool. `replacement`,",
             "for a check you put to the evaluator: `preserved` when the case is eligible and, in these two runs, the program as it was frozen",
             "and the copy both completed the task with both principles met; `lost` when that program did and the copy did not;",
             "`undetermined` where these runs do not tell; `not tested` where the entry did not run in the copy. For a scene of your request",
             "to the Proposer the same reading is told as `in the challenge`: it says what happened in that scene and is no replacement",
             "check. The reason of a reading that is `undetermined` or `not tested` is below the table. A run supports the claim it shows",
             "something of, and no other.", "",
             "| check | task | start | the program as it was frozen: run | signs | the copy or the candidate: run | signs | case | the entry in the copy's run | replacement |", "|---|---|---|---|---|---|---|---|---|---|"]
    said = lambda side: ("-", "-") if not side or not side.get("valid") else (f"`{side['run']}`", ", ".join(side["signs"]) or "none")  # noqa: E731
    word = lambda value: "-" if value is None else "yes" if value else "no"  # noqa: E731
    why = []
    for row in rows:
        (first, first_signs), (second, second_signs) = said(row.get("original")), said(row.get("copy"))
        reading = row.get("reading")
        if reading is None:
            ran, kept = word(row.get("entry_ran_in_the_copy")), word(row.get("success_kept"))
        else:
            ran = "-" if reading.get("execution") is None else str(reading["execution"]).replace("_", " ")
            kept = str(reading["state"]).replace("_", " ") + (" (in the challenge)" if reading["claim"] == CLAIMS[1] else "")
            if reading["state"] in READINGS[2:] or reading.get("execution") in EXECUTION[1:]:
                why.append(f"- `{row['check']}`, {row['task']}, `{row['start']}`: " + "; ".join(
                    [*([f"the entry in the copy's run is `{str(reading['execution']).replace('_', ' ')}`: {reading['execution_why']}"] if reading.get("execution") in EXECUTION[1:] else []),
                     *([f"the reading is `{str(reading['state']).replace('_', ' ')}`: {reading['why']}"] if reading["state"] in READINGS[2:] else [])]) + ".")
        lines.append(f"| `{row['check']}` | {row['task']} | `{row['start']}` | {first} | {first_signs} | {second} | {second_signs} | `{row['attribution']}` | {ran} | {kept} |")
    if why:
        lines += ["", "Why a reading is what it is:", "", *why]
    return "\n".join([*lines, ""])


# ----------------------------------------------------------------------------------- what a matched start supports, and what the library records of it (framework 0.43.3)
def matched_reading(*, route: str | None, eligible_by: str | None, original: Mapping[str, Any] | None, copy: Mapping[str, Any] | None, execution: Mapping[str, Any]) -> dict[str, Any]:
    """One start of one check about an entry, read for the claim it can support. One fixed rule for the report of a start, for the close of a round and for what the library records.

    The user (2026-12-06, PROJECT.md D113): "For the specific claim that a replacement preserved successful behavior,
    the evidence should identify an eligible source-task start and the matched results of the frozen original and its
    adapted copy. Both must complete the task and meet both quality principles. Keep the other findings available in
    their own right." ``route``: ``evaluator`` for a start of a replacement check, anything else for a scene of a
    request to the Proposer, which is read the same way and told as a challenge. ``eligible_by``: the earlier run
    that made the start eligible. ``original`` and ``copy``: None where no run was made, else ``{"run", "valid",
    "met"}`` (``met``: the task completed with both principles answered `met`). ``execution``: what the record of
    the copy's run shows of the entry, ``{"state": one of EXECUTION or None, "why"}``.

    ``lost``: both runs are valid, the original met and the copy did not, whatever the record shows of the entry: the
    copy lost a run the program completed, which is the reading the fourth version's rule for a repair or for the
    next candidate has always used. ``preserved``: both runs are valid and met, the entry is not shown not to have
    run and, for a replacement check, the start is eligible. ``not_tested``: the entry did not run in the copy, so
    nothing was replaced in that run. ``undetermined`` wherever the runs do not tell, with the reason.
    """
    seen = lambda side: side is not None and bool(side.get("valid"))  # noqa: E731
    claim = CLAIMS[0] if route == "evaluator" else CLAIMS[1]
    told = {"claim": claim, "eligible_by": eligible_by if claim == CLAIMS[0] else None, "original": None if original is None else original.get("run"), "copy": None if copy is None else copy.get("run"),
            "original_met": original.get("met") if seen(original) else None, "copy_met": copy.get("met") if seen(copy) else None,
            "execution": execution.get("state") if seen(copy) else None, "execution_why": execution.get("why") if seen(copy) else None,
            # Framework 0.44.0: how often the host recorded an entry into the entry's code in the copy's run (None where it kept no such record),
            # and the session that wrote the copy that ran: a reading of a caller is kept with the copy it was made of.
            "execution_entries": execution.get("entries") if seen(copy) else None, "copy_session": None if copy is None else copy.get("session")}
    if not seen(copy):
        state, why = READINGS[2], "no valid run of the copy was made from it"
    elif seen(original) and original.get("met") and not copy.get("met"):
        state, why = READINGS[1], "the program as it is frozen completed the task with both principles met, and the copy did not" + (
            f" (the entry did not run in the copy's run: {execution.get('why')}; the loss is the copy's, and no record shows it of the entry)" if execution.get("state") == EXECUTION[1] else "")
    elif execution.get("state") == EXECUTION[1]:
        state, why = READINGS[3], "the entry did not run in the copy's run, so nothing was replaced in that run"
    elif original is None:
        state, why = READINGS[2], "the program as it is frozen was not run beside the copy from it, so there is no matched result of that program"
    elif not seen(original):
        state, why = READINGS[2], "the matched run of the program as it is frozen was not valid"
    elif not original.get("met"):
        state, why = READINGS[2], "in the matched run the program as it is frozen did not complete the task with both principles met, so that run holds no success that could be preserved"
    elif claim == CLAIMS[0] and not eligible_by:
        state, why = READINGS[2], "no earlier run on record shows the program as it is frozen completing the task with both principles met from it"
    else:
        state, why = READINGS[0], "the program as it is frozen and the copy both completed the task with both principles met"
    return {**told, "state": state, "why": why}


def task_evidence(readings: Sequence[Mapping[str, Any]], *, pending: str | None = None) -> dict[str, Any]:
    """What the readings of the starts of one task show of one item, claim by claim, with the one word the host's rule reads (:data:`EVIDENCE`).

    ``readings``: :func:`matched_reading` of each start, each with ``start`` and ``check``. ``pending``: why the
    replacement verification of the task is pending, when no case of it was eligible. ``check_failed``: a copy lost a
    run the program completed, in a replacement check or in a scene of a challenge (the rule that calls for a repair
    or for the next candidate is the fourth version's and is kept). ``replacement_preserved``: a start of a replacement
    check is ``preserved`` and none is lost. A scene of a challenge never makes a replacement ``preserved``.
    """
    of = lambda claim, state: [dict(item) for item in readings if item["claim"] == claim and item["state"] == state]  # noqa: E731
    replacement = {state: of(CLAIMS[0], state) for state in READINGS}
    challenge = {state: of(CLAIMS[1], state) for state in READINGS}
    copies = [item for item in readings if item.get("copy") and item.get("copy_met") is not None]
    if replacement[READINGS[1]] or challenge[READINGS[1]]:
        status = EVIDENCE[1]
    elif replacement[READINGS[0]]:
        status = EVIDENCE[0]
    elif replacement[READINGS[2]]:
        status = EVIDENCE[2]
    elif pending:
        status = EVIDENCE[3]
    else:
        status = EVIDENCE[4]
    state = (READINGS[1] if replacement[READINGS[1]] else READINGS[0] if replacement[READINGS[0]] else READINGS[2] if replacement[READINGS[2]] else "pending" if pending
             else READINGS[3] if replacement[READINGS[3]] else "not_checked")
    return {
        "status": status,
        "claims": {
            "replacement": {"state": state, "pending": pending, **{key: [{name: item.get(name) for name in ("start", "check", "eligible_by", "original", "copy", "why")} for item in found] for key, found in replacement.items()}},
            "execution_in_the_runs_of_a_copy": {key: sorted({item["copy"] for item in copies if item.get("execution") == key}) for key in EXECUTION},
            "execution_why": {item["copy"]: item.get("execution_why") for item in copies if item.get("execution") in EXECUTION[1:]},
            # Framework 0.44.0: the entries into the entry's code that the host recorded, by run of a copy (a run it kept no such record of is left out).
            "execution_entries": {item["copy"]: item["execution_entries"] for item in copies if item.get("execution_entries") is not None},
            "copies": {item["copy"]: item.get("copy_session") for item in copies},
            "a_copy_completed_the_task": {"met": sorted({item["copy"] for item in copies if item["copy_met"]}), "of": sorted({item["copy"] for item in copies})},
            "challenge": {key: [{name: item.get(name) for name in ("start", "check", "original", "copy", "why")} for item in found] for key, found in challenge.items()},
        },
    }


def _count(found: Sequence[Any], one: str, many: str | None = None) -> str:
    return f"{len(found)} {one if len(found) == 1 else (many or one + 's')}"


def claims_lines(told: Mapping[str, Any], *, names: bool) -> list[str]:
    """What the library records of one item in one task, claim by claim, as lines of a text. ``names``: whether runs and starts are named (for the role that maintains the library), or counted (for a session that prepares a task).

    Each claim is told as what it is and none stands for another: the replacement, whether the entry ran in the runs
    of a copy, what a copy did by itself, the scenes of a challenge, and what was read of the caller.
    """
    claims = told["claims"]
    replacement, ran, copies, challenge = claims["replacement"], claims["execution_in_the_runs_of_a_copy"], claims["a_copy_completed_the_task"], claims["challenge"]
    starts = lambda found: (" (" + ", ".join(f"`{item['start']}`: the program's run `{item.get('original') or '-'}`, the copy's run `{item.get('copy') or '-'}`" for item in found) + ")") if names else ""  # noqa: E731
    # A session that prepares a task reads of "requirements" and of "that task's own program": a reason is told to it in those words.
    worded = lambda why: str(why) if names else str(why).replace("the program as it is frozen", "that task's own program").replace("both principles met", "both requirements met")  # noqa: E731
    reasons = lambda found: "; ".join(dict.fromkeys(worded(item.get("why")) for item in found))  # noqa: E731
    lines = []
    if replacement[READINGS[1]]:
        lines.append(f"replacement: `lost` from {_count(replacement[READINGS[1]], 'start')}{starts(replacement[READINGS[1]])}: that task's own program completed the task with both requirements met, and the copy adapted to the entry did not.")
    if replacement[READINGS[0]]:
        lines.append(f"replacement: `preserved` from {_count(replacement[READINGS[0]], 'start')}{starts(replacement[READINGS[0]])}: from a start that task's own program had completed with both requirements met, "
                     "that program and a copy of it that calls the entry were run side by side, and both completed the task with both requirements met.")
    if replacement[READINGS[2]]:
        lines.append(f"replacement: `undetermined` from {_count(replacement[READINGS[2]], 'start')}{starts(replacement[READINGS[2]])}: {reasons(replacement[READINGS[2]])}.")
    if replacement[READINGS[3]]:
        lines.append(f"replacement: `not tested` from {_count(replacement[READINGS[3]], 'start')}{starts(replacement[READINGS[3]])}: {reasons(replacement[READINGS[3]])}.")
    if replacement.get("pending"):
        lines.append(f"replacement: `pending`: {replacement['pending']}; no replacement check was made in that task." if names else
                     "replacement: `pending`: that task has no start that its own program completed with both requirements met, so no replacement check was made in it.")
    if not lines:
        lines.append("replacement: not checked: no replacement check of it was made in that task.")
    if copies["of"]:
        seen = [f"`{key.replace('_', ' ')}` in {_count(ran[key], 'run')}" + ((" (" + ", ".join(f"`{run}`" for run in ran[key]) + ")") if names else "") for key in EXECUTION if ran[key]]
        whys = "; ".join(dict.fromkeys(str(text) for text in (claims.get("execution_why") or {}).values() if text))
        # Framework 0.44.0: where the host kept its record of the calls, how many entries into the entry's code it recorded.
        counted = claims.get("execution_entries") or {}
        entered = (f"; the host recorded {sum(counted.values())} entr{'y' if sum(counted.values()) == 1 else 'ies'} into its code in {_count([run for run, count in counted.items() if count], 'run')}" if any(counted.values()) else "")
        lines.append(f"whether the entry ran in the {_count(copies['of'], 'run')} of a copy: " + ", ".join(seen) + entered + (f" ({whys})" if whys else "") + ".")
        lines.append(f"the copy completed the task with both requirements met in {len(copies['met'])} of {_count(copies['of'], 'run')}" + ((": " + ", ".join(f"`{run}`" for run in copies["met"])) if names and copies["met"] else "")
                     + "; that is what the copy did by itself, whatever that task's own program did beside it.")
    scenes = [item for state in READINGS for item in challenge[state]]
    if scenes:
        said = {READINGS[0]: "both completed the task with both requirements met", READINGS[1]: "the program did and the copy did not", READINGS[2]: "the runs do not tell", READINGS[3]: "the entry did not run in the copy"}
        parts = [f"{said[state]} in {len(challenge[state])}" + ((" (" + ", ".join(f"`{item['start']}`" for item in challenge[state]) + ")") if names else "") for state in READINGS if challenge[state]]
        lines.append(f"a challenge chosen to test where the entry holds, {_count(scenes, 'scene')}: from each, that task's program and the copy adapted to the entry were run side by side; " + "; ".join(parts)
                     + ". It says what happened in those scenes, and is no replacement check.")
    if told.get("use") is not None:
        # Framework 0.44.0 (the user, 2026-12-06, PROJECT.md D114: "Keep three findings distinct in the library: whether the shared
        # implementation ran, what role its return played in a specific decision, and whether independent evidence supports the
        # physical judgment."; and: "Keep the old judgment with its caller version and cited run. Report what the repaired caller's
        # own evidence establishes."). Whether it ran is the host's record, above. The two others are readings of one copy in one
        # run, each told with the copy it was made of.
        return [*lines, *use_lines(told, names=names)]
    read = [f"{label}: `{told[key]}`" for key, label in (("relied", "the caller acted on what the entry returned"), ("confirmed", "an effect of it was confirmed independently of the program's own check")) if told.get(key)]
    if read:
        lines.append("as the session that maintains the library read those records: " + "; ".join(read) + ".")
    return lines


def program_words(origin: Mapping[str, Any]) -> str:
    """What ran in a run, in words a role that maintains the library may read: a task's own program, or a copy of one adapted to a candidate (framework 0.45.0; :meth:`friday_agent.cycle_five_host.FiveCore.run_origin`)."""
    if origin.get("program_is") == "copy":
        return (f"a copy of the program of `{origin.get('task')}` that a session adapted to the candidate `{origin.get('adapted_to')}` (session {origin.get('program')}"
                + (f", copied from the program of session {origin['copied_from']}" if origin.get("copied_from") else "") + ")")
    return f"the program of `{origin.get('task')}` (session {origin.get('program')})"


def origin_words(origin: Mapping[str, Any], *, program: bool = True) -> str:
    """One run with where it comes from, for `frontier.md`: its ID, what ran, the version of the library, the start and what the run was made for (framework 0.45.0)."""
    version = origin.get("library_version")
    held = f"the library at {version}" if version else f"the candidate `{origin.get('library')}`, which was not released as it was"
    return f"`{origin['run']}` (" + (program_words(origin) + ", with " if program else "with ") + f"{held}, from `{origin.get('start')}`; made as {origin.get('made_for')})"


def use_lines(told: Mapping[str, Any], *, names: bool) -> list[str]:
    """What was read of the caller of an entry in one task, each reading with the caller, the code of the entry and the run it was made of.

    ``told["use"]``: the readings of the session that maintains the library, oldest first, each ``{"relied",
    "relied_why", "confirmed", "confirmed_why", "copy" (the session that wrote the caller), "implementation" (the
    identity of the entry's code in the run that was read), "run", "start", "session",
    "of_the_caller_whose_runs_are_told", "of_the_code_whose_runs_are_told", "of_the_copy_whose_runs_are_told"}``;
    ``told["version"]``: the identity of the code the runs told are of; ``told["callers"]``: the sessions whose
    copies those runs are of.

    Framework 0.44.0 kept a reading with the copy it was made of. Framework 0.45.0 (the user, 2026-12-06, PROJECT.md
    D115: "A later Actor should be able to tell which caller, shared implementation, and run a conclusion describes.
    Preserve the old interpretation for the run it explains. For the revision, carry forward only what the available
    evidence supports. An unresolved claim can remain `undetermined`."): a reading is kept with the version of the
    entry's code as well, and is told with all three in every text. A reading that was made before the code of the
    entry was revised, or before the copy was adapted anew, stays a reading of what ran then; of what runs now the
    two things a reading states are `undetermined` until a session reads them, and what the runs themselves
    establish is told beside it. 0.44.0 compared the copy alone, and told a reading made with the code before a
    revision beside the runs of the revised code as if it were of them.
    """
    lines = []
    readings = list(told.get("use") or ())
    now = str(told.get("version") or "")[:12]
    callers = [str(item) for item in (told.get("callers") or ([told["copy"]] if told.get("copy") else []))]
    current = [item for item in readings if item.get("of_the_copy_whose_runs_are_told")]
    earlier = [item for item in readings if not item.get("of_the_copy_whose_runs_are_told")]
    worded = lambda lead, reason: "" if not reason else f" {lead}: {str(reason).rstrip()}" + ("" if str(reason).rstrip().endswith(".") else ".")  # noqa: E731
    which = "Which decision, and what part the returned value had in it, in that session's words"

    def of(item: Mapping[str, Any]) -> str:
        code = f"version `{str(item['implementation'])[:12]}` of the entry's code" if item.get("implementation") else "the entry's code as it was then"
        # The role that maintains the library is told the run by its ID and its start. A session that prepares a task is told that it is one run of
        # that caller with that code: the host's names of the runs and the starts of another task stay out of its workspace (a start of another
        # task has the label of one of its own).
        run = ((f"its run from `{item['start']}`" if item.get("start") else "one run of it") + (f" (`{item['run']}`)" if item.get("run") else "")) if names else "one run of it"
        return f"the copy of session {item.get('copy')}, with {code}, in {run}" + (f"; read in session {item.get('session')}" if names else "")

    def since(item: Mapping[str, Any]) -> str:
        """Why a reading is not of what the runs told are of."""
        why = []
        if item.get("of_the_code_whose_runs_are_told") is False:
            why.append(f"the code of the entry was revised after this reading: the library holds version `{now}`, and the runs told above are of that version")
        if item.get("of_the_caller_whose_runs_are_told") is False or (item.get("of_the_code_whose_runs_are_told") is None and item.get("of_the_caller_whose_runs_are_told") is None):
            why.append("that copy was adapted anew after this reading, and the runs told above are of the copy that replaced it" if (callers or "of_the_caller_whose_runs_are_told" not in item) else "no run of that copy is among the runs told above")
        return "; ".join(why)

    for item in earlier:
        lines += [f"whether a decision of the caller depended on what the entry returned, read of {of(item)}: `{item.get('relied')}`, as the session that maintains the library read the code of that copy and the path of that run. "
                  f"It is a reading of what ran then: {since(item)}.{worded(which, item.get('relied_why'))}",
                  f"whether an observation independent of the program's own check supports what the entry judged or brought about, read in that same run: `{item.get('confirmed')}`.{worded('Its reason', item.get('confirmed_why'))}"]
    if earlier and not current:
        what = (("the copy of session " + ", ".join(callers) + " with ") if callers else "") + (f"version `{now}` of the entry's code" if now else "the code the library holds")
        lines.append(f"of what the runs told above are of ({what}) no reading of the caller was made: for it, whether a decision depends on what the entry returns and whether an independent observation supports what the entry judged "
                     "are both `undetermined`. What those runs establish is told above: whether the entry ran in them, and whether they completed the task.")
    for item in current:
        lines += [f"whether a decision of the caller depended on what the entry returned, read of {of(item)}, which are the copy and the code the runs told above are of: `{item.get('relied')}`, as the session that maintains the library "
                  f"read the code of that copy and the path of that run.{worded(which, item.get('relied_why'))}",
                  f"whether an observation independent of the program's own check supports what the entry judged or brought about, read in that same run: `{item.get('confirmed')}`, as that session read the records."
                  f"{worded('Its reason', item.get('confirmed_why'))}"]
    if not readings:
        lines.append("no reading of the caller was made in that task: whether a decision of the caller depends on what the entry returns, and whether an independent observation supports what it judged, are both `undetermined`.")
    return lines


SCOPE_HEAD = (
    "# What the library holds, and the evidence for it", "",
    "Made by the host from its own record, the same way for every entry. The evidence of an entry is told task by task, for the",
    "version of its code that the library holds now. Several things are told of an entry in a task. They are kept apart, and none",
    "of them stands for another:", "",
    "- `replacement`: whether a task that worked still worked when code of its own was replaced by the entry. It is read from one",
    "  kind of run only: from a start that task's own program had completed with both requirements met, that program and a copy",
    "  of it that calls the entry are run side by side. `preserved`: both completed the task with both requirements met. `lost`:",
    "  the program did and the copy did not. `undetermined`: those runs do not tell, and the line says why. `not tested`: the entry",
    "  did not run in the copy. `pending`: that task has no such start, so no such run was made.",
    "- whether the entry ran in the runs of a copy: `observed` (the host recorded an entry into its code, or a step of it), `not",
    "  executed` (the host watched the whole run and recorded none), or `undetermined` (a run made before the host kept such a",
    "  record shows nothing either way of a function that calls no tool).",
    "- what the copy did by itself: a run of the copy that completed the task says so of that copy, and nothing of what the entry",
    "  replaced.",
    "- a challenge: runs from scenes chosen to test where the entry holds. They say what happened in those scenes.",
    "- whether a decision of the caller depended on what the entry returned, and what part the returned value had in it: read by",
    "  the session that maintains the library from the code of one copy and the path of one run. That an entry ran and returned",
    "  a value does not say that anything depended on it. A reading belongs to the caller, the version of the entry's code and",
    "  the run it was made of: the line names the copy and the version, and says whether they are the ones the runs told are of.",
    "  Where the code of the entry was revised afterwards, or the copy was adapted anew, the reading stays one of what ran then,",
    "  and the line says so: of what runs now it says nothing.",
    "- whether an observation independent of the program's own check supports what the entry judged or brought about. This can be",
    "  `undetermined` while the two before it are clear. Whether a run completed the task is a separate thing again.", "",
)


def scope_text(entries: Sequence[Mapping[str, Any]]) -> str:
    """``library_scope.md`` of a cycle of the fifth version: every callable entry with its version, what it depends on, where it came from and its evidence, claim by claim (framework 0.43.3).

    The same entries as :func:`friday_agent.cycle_four.scope_text` takes; the evidence of an entry in a task may carry
    ``claims`` (:func:`task_evidence`), which is then told by :func:`claims_lines` with runs and starts counted and not
    named. Evidence that was recorded by the rule of an earlier version of the harness is told in that version's
    words and marked as such. Every entry is told by the same rule; none is recommended.
    """
    from friday_agent import cycle_four

    if not entries:
        return "\n".join([*SCOPE_HEAD[:4], "The library holds no function and no skill yet.", ""])
    lines = list(SCOPE_HEAD)
    old = {
        cycle_four.EVIDENCE[0]: "verified: a copy of that task's program adapted to it completed the task with both requirements met wherever the program itself did, and the entry ran in such a run",
        cycle_four.EVIDENCE[1]: "check failed: a copy of that task's program adapted to it lost a run that the program itself completed with both requirements met",
        cycle_four.EVIDENCE[2]: "unverified: no run was made to verify it",
        cycle_four.EVIDENCE[3]: "execution undetermined: a run was made, and its record cannot show whether the entry ran",
    }
    used = {"used": "used by that task's own program, in runs that completed the task with both requirements met", "used_not_met": "used by that task's own program, in no run that completed the task with both requirements met"}
    for item in sorted(entries, key=lambda entry: (entry["since"], entry["name"])):
        depends = ", ".join(f"`{name}`" for name in item.get("depends_on") or ()) or "nothing else of the library"
        lines.append(f"- `{item['name']}` ({item['is']}, `{item['file']}`): version `{item['version']}`, in the library since {item['since']}. It depends on: {depends}. Put forward from the records of the task \"{item['from']}\".")
        evidence = item.get("evidence") or {}
        if item.get("compatibility"):
            # Framework 0.46.0 (the user, 2026-12-07, PROJECT.md D117: "Keep compatibility and behavioral verification separate. A compatible
            # candidate may enter the frontier with its actual evidence and scope, including `behavior unverified` where appropriate."): the
            # check of names the package of this version passed, told as what it is, and an entry no run has checked told as unverified.
            from friday_agent import compatibility

            lines.append(f"  - {compatibility.COMPATIBLE_LINE}")
            if not evidence:
                lines.append(f"  - {compatibility.UNVERIFIED_LINE}")
        elif not evidence:
            lines.append("  - no run was made to check it in any task.")
        for task, told in evidence.items():
            if told.get("claims"):
                lines.append(f"  - in the task \"{task}\":")
                lines += [f"    - {line}" for line in claims_lines(told, names=False)]
            elif told["status"] in used:
                starts = f" ({len(told['starts'])} start(s))" if told.get("starts") else ""
                lines.append(f"  - in the task \"{task}\": {used[told['status']]}{starts}.")
            else:
                starts = f" ({len(told['starts'])} start(s))" if told.get("starts") else ""
                lines.append(f"  - in the task \"{task}\", recorded by the rule of an earlier version of the harness, which told these things as one: {old[told['status']]}{starts}.")
    return "\n".join([*lines, "", "What is recorded for one task says nothing of another.", ""])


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
        if not isinstance(observed, Mapping) or sorted(observed) != sorted(str(name) for name in names) or not all(look_said(said) for said in observed.values()):
            found.append("`pair`: with two development starts as they are, `observed` says for each of the two trials what you saw in the look at its start and whether that establishes its condition: " + LOOK_FORM)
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


LOOK_FORM = f"`{{\"saw\": ..., \"establishes\": one of {list(ESTABLISHES)}, \"missing\": what the look would have to show and does not (with `no` and `inconclusive`)}}`"


def look_said(said: Any) -> bool:
    """Whether what a session says of one look is in form: what it saw, whether that establishes the condition, and what is missing where it does not (framework 0.43.2)."""
    return isinstance(said, Mapping) and _text(said.get("saw")) and said.get("establishes") in ESTABLISHES and (said["establishes"] == ESTABLISHES[0] or _text(said.get("missing")))


def reselection_refusals(handed: Any, *, chosen: Mapping[str, str], said: Mapping[str, Mapping[str, Any]], starts: Sequence[str]) -> list[str]:
    """Why what a session hands over at the one reselection of a pair of two development starts cannot be taken; empty when it can. Static (framework 0.43.2).

    ``chosen``: by trial, the start its scene was first chosen to run from; ``said``: by trial, what was said of the
    look at that start; ``starts``: the registered development starts. The session keeps the start of a scene
    whose look it said establishes the condition and replaces the other, or replaces both, or says that no start
    would do. What was said of a start that is kept stands, so a start whose look did not establish its condition
    is not kept. Nothing is placed, and the question and the conditions are not part of this hand-over.
    """
    if not isinstance(handed, Mapping):
        return [f"`{PAIR_FILE}` is one JSON object"]
    if "none" in handed:
        if not _text(handed.get("none")) or "starts" in handed or "observed" in handed:
            return ["`none` says in a sentence why no development start would show a condition, in the place of `starts` and `observed`"]
        return []
    new = handed.get("starts")
    if not isinstance(new, Mapping) or sorted(new) != sorted(chosen) or any(start not in starts for start in new.values()) or len(set(new.values())) != len(new):
        return [f"`starts` names for each trial of the pair ({sorted(chosen)}) the development start its scene runs from, two different starts of {list(starts)}; or say `none`"]
    replaced = sorted(name for name in chosen if new[name] != chosen[name])
    found = []
    if not replaced:
        found.append("`starts` names the starts you chose before: a reselection replaces the start of at least one scene, or says `none`")
    found += [f"`starts` keeps `{chosen[name]}` for `{name}`, whose look you said is `{said[name].get('establishes')}`: what you said of a start you keep stands. Replace it, or say `none`"
              for name in sorted(chosen) if name not in replaced and said[name].get("establishes") != ESTABLISHES[0]]
    observed = handed.get("observed")
    if not isinstance(observed, Mapping) or sorted(observed) != replaced or not all(look_said(item) for item in observed.values()):
        found.append(f"`observed` says for each trial whose start you replace ({replaced}) what you saw in the look at the new start and whether that establishes its condition: " + LOOK_FORM)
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
    return {name: {"qualifies": said.get("establishes") == ESTABLISHES[0], "shows": said.get("saw"), "establishes": said.get("establishes"), **({"missing": said["missing"]} if said.get("missing") else {})}
            for name, said in observed.items()}


# ----------------------------------------------------------------------------------- the three kinds of run (framework 0.43.2)
def activity_of(kind: str, *, route: str | None = None, ordinary: bool = False) -> str | None:
    """Which activity a development run of a cycle belongs to, by a fixed rule: one of :data:`ACTIVITIES`, ``actor_development``, or None for a run that is none of them.

    ``kind``: the kind the run was planned as; ``route``: for a run of a check, the route of the check; ``ordinary``:
    whether the run began from the ordinary start the host drew. A run of a check the Curator put to the evaluator,
    and the runs that test its one repair, are replacement checks. A trial of a question of the Proposer, and a run
    the Proposer designed at the Curator's request, are tests of the Proposer. A run from the ordinary start is the
    host's own check, also when it is the retest of a revision.
    """
    if kind == "ordinary" or (kind == "test" and ordinary):
        return ACTIVITIES[2]
    if kind == "trial" or (kind == "check" and route == "proposer"):
        return ACTIVITIES[1]
    if kind in ("retest", "recheck") or (kind == "check" and route == "evaluator"):
        return ACTIVITIES[0]
    return "actor_development" if kind in ("baseline", "test") else None


def starts_flags(handed: Any, *, eligible: Mapping[str, Mapping[str, Any]], missing: Any) -> list[dict[str, str]]:
    """The cases of a hand-over's checks to the evaluator that are not eligible for a replacement check, each with the evidence that is missing. Static.

    The user's answer of 2026-12-05 (PROJECT.md D112): "A start is eligible when the original frozen program has a
    recorded run from that start that completed the task and met both quality principles. ... If the Curator includes
    an ineligible start, flag that start and explain which evidence is missing." ``eligible``: by task, the eligible
    cases; ``missing``: a function of a task and a case that says which evidence is missing.
    """
    found: list[dict[str, str]] = []
    for check in (handed.get("checks") or ()) if isinstance(handed, Mapping) else ():
        if not isinstance(check, Mapping) or check.get("route") != "evaluator":
            continue
        for case in check.get("cases") or ():
            if isinstance(case, Mapping) and case.get("case") not in (eligible.get(case.get("task")) or {}):
                found.append({"check": str(check.get("id")), "task": str(case.get("task")), "start": str(case.get("case")), "missing": str(missing(case.get("task"), case.get("case")))})
    return found


def starts_only_refusals(before: Mapping[str, Any], after: Any, *, flags: Sequence[Mapping[str, str]], same_package: bool) -> list[str]:
    """Why a hand-over that corrects the cases of its checks is more than that; empty when the list of cases is all it changes. Static.

    "Let the Curator remove it or replace it with an eligible one. Preserve the candidate function exactly as
    submitted and keep every other valid pairing. This correction should affect only the list of starts".
    ``before``: the hand-over whose cases were flagged; ``after``: the hand-over of the session that corrects it;
    ``flags``: the cases that were flagged; ``same_package``: whether the package is the one that was handed over,
    file for file. A flagged case is left out, or replaced by one case of the same task; every other pairing stays;
    a check all of whose cases were flagged may be left out; nothing else of the hand-over changes. Whether a case
    that is named now is eligible is read by :func:`starts_flags`, as for any hand-over.
    """
    if not isinstance(after, Mapping):
        return []
    alone = "this correction is for the cases of your checks alone: "
    found = [] if same_package else [alone + "`/work/out/package/` stays as you handed it over, file for file"]
    found += [alone + f"`{key}` stays as you handed it over" for key in sorted({*before, *after}) if key != "checks" and before.get(key) != after.get(key)]
    flagged: dict[str, set[tuple[Any, Any]]] = {}
    for flag in flags:
        flagged.setdefault(flag["check"], set()).add((flag["task"], flag["start"]))
    pairs = lambda check: [(case.get("task"), case.get("case")) for case in check.get("cases") or () if isinstance(case, Mapping)]  # noqa: E731
    old = {str(check.get("id")): check for check in before.get("checks") or () if isinstance(check, Mapping)}
    new = {str(check.get("id")): check for check in after.get("checks") or () if isinstance(check, Mapping)}
    found += [alone + f"check `{name}` is new, and this correction adds no check" for name in new if name not in old]
    for name, check in old.items():
        named = flagged.get(name, set())
        if name not in new:
            if check.get("route") != "evaluator" or set(pairs(check)) - named:
                found.append(alone + f"check `{name}` stays: a check is left out only when every case it named is not eligible")
            continue
        now = new[name]
        if {key: value for key, value in check.items() if key != "cases"} != {key: value for key, value in now.items() if key != "cases"}:
            found.append(alone + f"check `{name}`: everything but `cases` stays as you handed it over")
        if check.get("route") != "evaluator":
            continue
        found += [alone + f"check `{name}`: the pairing `{task}`/`{case}` was eligible and stays" for task, case in pairs(check) if (task, case) not in named and (task, case) not in pairs(now)]
        added = [pair for pair in pairs(now) if pair not in pairs(check)]
        for task in sorted({str(task) for task, _case in added}):
            room, more = sum(1 for flag in named if str(flag[0]) == task), sum(1 for pair in added if str(pair[0]) == task)
            if more > room:
                found.append(alone + f"check `{name}`: `cases` adds {more} case(s) of `{task}`, and {room} of its cases were not eligible: a case that is not eligible is left out, or replaced by one eligible case of the same task")
    return found


def request_scope_refusals(checks: Sequence[Mapping[str, Any]], *, item: str | None, entry: str | None, records: Sequence[str]) -> list[str]:
    """Why the one request of a hand-over to the Proposer is no question about the item verified in the round; empty when it is. Static.

    The user's first decision of 2026-12-05 (PROJECT.md D112): "If the Curator is verifying A, its optional request to
    the Proposer should answer a question that could change its decision about A. ... The Curator should still be
    able to follow a dependency. If a trace points to B and understanding B matters to A's scope, the Curator can
    explain that connection and ask about it." ``checks``: the checks of the route ``proposer``; ``item`` and
    ``entry``: the item verified in the round and the entry of the package that implements it (None when the round
    verifies none); ``records``: the runs the session was given. What the trace shows of the other entry is the
    Curator's to say; the host checks that the runs it names are runs it was given.
    """
    found = []
    for check in checks:
        name, skill = check.get("id"), check.get("skill")
        if entry is None:
            found.append(REQUEST_NO_ITEM.format(check=name))
        elif skill != entry:
            connection = check.get("connection")
            trace = connection.get("trace") if isinstance(connection, Mapping) else None
            if not isinstance(connection, Mapping) or not _text(connection.get("matters")) or not isinstance(trace, list) or not trace or not all(isinstance(run, str) for run in trace):
                found.append(REQUEST_SCOPE.format(check=name, item=item, entry=entry, skill=skill))
            else:
                found += [f"check `{name}`: `connection.trace` names `{run}`, which is no run you were given" for run in trace if run not in records]
    return found


def later_review_refusals(handed: Any, *, entries: Sequence[str], records: Sequence[str]) -> list[str]:
    """Why what a hand-over keeps for a later review cannot be taken; empty when it can or nothing is kept. Static.

    "If it notices an independent issue with B, preserve the observation and its supporting record for a later review.
    B can then enter the usual ranking in its own right." ``entries``: the shared skills and the functions of the
    package handed over and of the published version; ``records``: the runs the session was given.
    """
    said = handed.get(LATER_REVIEW) if isinstance(handed, Mapping) else None
    if said is None:
        return []
    form = "`{\"entry\": a shared skill or a function of your package or of the published version, \"observation\": what you noticed of it, \"records\": [runs you were given that show it]}`"
    if not isinstance(said, list) or not all(isinstance(item, Mapping) for item in said):
        return [f"`{LATER_REVIEW}` is a list of {form}"]
    found = []
    for index, item in enumerate(said, start=1):
        named = item.get("records")
        if item.get("entry") not in entries or not _text(item.get("observation")) or not isinstance(named, list) or not named or not all(isinstance(run, str) for run in named):
            found.append(f"`{LATER_REVIEW}`, item {index}: {form}")
        else:
            found += [f"`{LATER_REVIEW}`, item {index}: `records` names `{run}`, which is no run you were given" for run in named if run not in records]
    return found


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


def shows_words(item: Mapping[str, Any]) -> str:
    """What the record of one run shows of an entry, in words: observed, not executed where other evidence shows it, or undetermined; each with its ground."""
    state = item.get("state")
    if state is None and "ran" in item:      # a line recorded by 0.43.2
        return "it ran" if item.get("ran") else "it did not run" if item.get("ran") is False else "the record does not tell"
    if state == EXECUTION[0]:
        return f"it ran ({item.get('why')})"
    if state == EXECUTION[1]:
        return f"it did not run ({item.get('why')})"
    if state == EXECUTION[2]:
        return f"undetermined ({item.get('why')})"
    return "no valid run is on record under that name"


def request_trace_text(told: Mapping[str, Any]) -> str:
    """``verification/request.md``: the way from a Curator's request to each run that answers it (framework 0.43.1).

    Framework 0.43.2: ``item`` (the entry of the item verified in the round) and ``connection`` (None when the request
    is about that item; else ``matters``, ``trace`` and ``shows``: by run of the trace, whether the public record shows
    the other entry running); and, of a pair of two development starts, ``selections``: every choice of starts in
    order, each ``n``, ``session`` and ``scenes`` (by trial: ``start``, ``saw``, ``establishes``, ``missing``).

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
    answer, pair, connection = told.get("answer") or {}, told.get("pair"), told.get("connection")
    lines = ["# Your request to the Proposer: from your question to each run", "",
             "Made from your hand-over, the Proposer's proposal, the host's record of what was set up and frozen, the public records and the",
             "evaluator's answers. A program is named by the session that wrote it; `bundle` is the digest of the frozen bundle a run ran.", "",
             f"## Check `{told['check']}`, about `{told['about']}`", "",
             *([f"- The item you verify actively in this round: `{told['item']}`." + (" The request is about that item." if told["item"] == told["about"] else f" The request is about another entry, `{told['about']}`.")] if told.get("item") else []),
             *([f"- What ties `{told['about']}` to that item, in your words: {connection.get('matters')}",
                f"- The runs you named as pointing to that entry: {', '.join('`' + str(run) + '`' for run in connection.get('trace') or ()) or '-'}.",
                # Framework 0.43.3: three readings, each with its ground. 0.43.2 said "it did not run" wherever no tool call showed the entry,
                # which a function that calls no tool never leaves.
                "- What the public record of each of those runs shows of that entry: " + ("; ".join(f"`{item['run']}`: " + shows_words(item) for item in connection.get("shows") or ()) or "-") + "."]
               if connection else []),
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
        selections = list(pair.get("selections") or ())
        if len(selections) > 1 or any(scene.get("establishes") != ESTABLISHES[0] for choice in selections for scene in (choice.get("scenes") or {}).values()):
            # Framework 0.43.2: every choice of starts in order. The question and the conditions were stated once, with the first.
            lines += ["### The starts the Proposer chose, in order", "",
                      "The question and the condition of each scene were stated with the first choice and stayed as they were. Nothing was moved. One reselection is allowed for a question.", "",
                      "| choice | session | scene | start | what the Proposer says the look shows | establishes the condition | what it says is missing |", "|---|---|---|---|---|---|---|"]
            for choice in selections:
                for name, scene in sorted((choice.get("scenes") or {}).items()):
                    lines.append(f"| {choice.get('n')} | {choice.get('session')} | the Proposer's `{name}` | `{scene.get('start')}` | {scene.get('saw') or '-'} | {scene.get('establishes') or '-'} | {scene.get('missing') or '-'} |")
            if pair.get("no_alternative"):
                lines += ["", f"At the reselection the Proposer named no other start. Its reason: {pair['no_alternative']}"]
            lines.append("")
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
