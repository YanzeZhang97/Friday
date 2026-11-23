# Round 17, planning after a hand-off with the bottle held: report (public part)

Compiled 2026-11-22 and 2026-11-23 by Agent B (operator of this round), on the user's instruction of 2026-11-22 after the
review of round 16 (PROJECT.md D64; in full in `docs/agents/agent-b.md` B-0106). **No report session was run and this
text is not the output of the experimental model.** It is put together from what the two actor sessions handed over
(`actor-session-0023/`, `actor-session-0024/`), from the public records of the runs (`*.public.json`) and from the
operator's readings. What only the host knows (the seeds and starts, the definitions of the changes and the faults,
where and when each took effect, the host's own measurements, the registration in full) is kept out of this file and
out of the repository; the outcomes of the host's evaluation that a report has to give (benchmark completion, object
effects) are given here by run, as in every earlier round.

The implementation and operator model of this round is Claude Fable 5.2, as the instruction sets it. The experimental
actor was `claude-opus-5-5` at `xhigh` effort on the existing Team subscription. During every episode the frozen code,
the perception tools and the bounded planner ran, and no generative model was called.

**Nothing of this round is committed.** Rounds 16A and 16B are committed as `b440a8a` and `4ea5f94`. Framework 0.23.0
and 0.24.0 and this directory wait for the user's review.

**Addition, 2026-11-23 17:01 CST, by Agent B: the user's decision after the review (PROJECT.md D65; the user's words in full in
`docs/agents/agent-b.md` B-0110).** Round 17 is committed with frameworks 0.23.0 and 0.24.0, the tests, these public
records and this report, and **its result is preserved as registered**. In the user's words: "Complete tasks with
objects protected improved from 8/11 to 9/11. In both registered handoff cases, each bundle recognized that the bottle
was still held and proposed zero follow-up candidates." The host's evaluation of objects (section 6 and disclosure 3
of section 15) is to be corrected in a version of its own, after this commit; the scores of this round and of every
earlier one stay as recorded, and so does this round's registered reading of object protection. Two things are
deferred by the user: a change of the scene that puts a thing on another surface (a hand-off case in the second
task), and richer diagnostics of what a rejected path collided with. The sentence above, "Nothing of this round is
committed", describes the state before this addition; nothing else in this report is changed.

The user's question for this round, word for word: "We want one planning loop that handles ordinary execution and the
state left behind when a skill ends early. In 16B, the planner could recognize that the bottle was still held, yet its
candidate generators offered no action from that state. The next question is whether Friday can learn from that
evidence and make a useful next decision through its existing planner, while preserving the behaviors that already
work."

The actor-facing instruction is unchanged, the user's sentence of round 16:

> Review the execution records and identify where your skills or plans cease to match what the robot observes. Revise
> your model so the robot can continue from the state it actually reaches, complete the task when feasible, and protect
> objects throughout execution. Explain the evidence for each change and state your testable expectations before
> running it.

## 1. What was reused, what Friday adds, and what this round does not claim

- **Reused as it was**: the skill model, the planner and its search policy 2, the step gate, the monitors, and the
  planner of motions that checks collisions (ASPIRE v1's cuRobo client and Friday's service on it). **The collision
  model was not touched** (section 2). The baseline is round 16B's frozen revision (the hand-over of actor session
  0022), not a character changed.
- **Added by the framework, as engineering** (section 2): one generic interface, versioned and tested on its own
  (0.23.0: `check_motion`, the check of a path a program proposes), and what the round needs on the host side
  (0.24.0: a registered fault of an interface says what it silences; the round's terms).
- **Learned by the actor** (section 5): what its two sessions changed in the shared package.
- **Not claimed**: anything about the collision model or its calibration; anything about wall-clock time; a rate (one
  run per case and bundle); that the actor found a principle unaided (it is given the user's instruction and
  requirements word for word, and the interface it had asked for); that a hand-off is the better choice than a
  resolution inside a skill; that a continuation was verified beyond the level said with it; anything about a hand-off
  in the second task (section 3).

## 2. The check of a proposed path: what was there, what was added, how it was tested

**The user's condition.** "I approve adding the generic check-only interface the actor requested if the existing API
cannot validate a proposed short segment. It should let a skill submit a path from the measured arm pose, with the
carried object attached, and receive a result without executing the motion. Distinguish a validated path, a rejected
path, and an unanswered request. Version and test the interface separately, document it for the actor, and expose it
equally to both bundles. Continue using cuRobo and keep collision-model calibration separate."

**What the existing interface can do** (read on the CPU from the sources before anything was written). `plan_motion`
asks the planner for a path of its own to a goal: it searches, and it cannot be told to look at a path the caller
already has (upstream's `/plan` takes a target, not a path). `solve_ik` answers for one configuration, without a scene
and without a carried thing. So the condition holds: the existing interface cannot validate a proposed segment.

**Framework 0.23.0: `check_motion(path, *, arm, carried, absent)`.**

- A program proposes a path from where the arm is: one target or up to eight, each a pose of the end effector or the
  seven joint positions, joined by straight pieces in joint space (a pose is turned into joint positions by inverse
  kinematics from where its piece starts, as `plan_motion` without a strategy does).
- The path is cut into the points the arm is asked to be at when it is sent: one for each control step, no joint more
  than 0.005 rad from the point before. Every point, and the configuration the path starts from, is checked with what
  the hand carries attached: against the scene the cameras show at that moment, against the arm itself and against its
  joint limits. Nothing is searched and nothing moves.
- **Three results**, never mixed: `validated` (the path comes back as a trajectory, which `execute_trajectory` sends
  behind the gate and at most once, from where the arm was when it was checked); `refused` (a point is not free: the
  kind, and the first such point and how far along the path it is); `unknown` (no answer: a timeout, no service, a
  request that could not be read). An unanswered request is never told as a refusal.
- **The check itself is cuRobo's and upstream's.** The service applies to every point the check upstream's service
  makes of a start and of a goal before it plans (cuRobo's `check_samples_feasibility`), in the world `/plan` sets for
  one request: its scene with the arm's own points left out where the path starts, and the carried thing attached as
  `/plan` attaches it. The function `plan` of the motion service and everything it calls are unchanged; the new route
  is registered beside it from a file of its own (`motion_check.py`). No value of the collision model, the robot
  model, the scene or the spheres of a carried thing is set anywhere.
- **The record.** Every call is a row `motion_check`. A path it validated is sent like one the planner issued; the
  rows of its execution and of its action say `checked_by: check_motion`, so that a path the planner chose and a path
  a program proposed are told apart. A call counts as a solver call, with `plan_motion`.
- **The documentation says what `duration_s` is**: how long a path lasts when it is sent, not the time the planner
  took. The field had been named without that; the actor's documents of round 16B and round 16A's report had read it
  as the planner's time (corrected in 16A's report by a dated addition).
- **What a check is not** (in the tool's own text): points are checked, not the motion between two of them; the scene
  is what the cameras show now; a carried thing is as large and as placed as the call says; nothing is said about what
  happens to a thing once it is let go.

**Tests of 0.23.0, on its own.** 32 new tests (the service's plain functions; the client on a stand-in session:
validated, refused, and seven kinds of missing answer, each asked once; the tool on the stand-in arm: the three
results as three different things, the rows, the single send, a pose turned into joint positions piece by piece, a
plain list of numbers read as one target, requests that cannot be a path, the count as a solver call, the compact
evidence). As a tree of its own: 3412 passed, 1 skipped, and 2 tests that test the tree's own place in the repository
fail outside it (they pass in the repository). Code hash `fda2724af99d…`.

**Framework 0.24.0 (host side).** A registered fault of an interface says what it silences: plans alone (what a file
without the entry means, so every fault registered before is the fault it was) or plans and checks. The round's terms
and its window of the development clock. Whole suite in place: **3543 passed, 1 skipped; ruff clean**. Code hash
`6795788b3f16…`.

**Checked against records and on the backend, before the registration.**

- The twenty validation runs of round 16B were run again on the CPU under 0.24.0 through the framework's own runner:
  every row equal to the record (57,143 rows; no row of a check, since no program of 16B calls the tool).
- The service's self-test on the GPU: the nine checks of the plans as before, and twelve of the check. Among them: a
  path the planner found passes the check at every point it is sent in; a path the bare hand may take is refused with
  a carried thing attached, as a collision with the scene, and passes up to the point before the first refused one; a
  path through a table and one into a wall are refused; a point beyond a joint limit is refused as that; the plan
  asked after the checks is the plan asked before them.
- The running service over HTTP, through the client an episode uses: plans as before, five checks of the check.
- One readiness run on the simulator (no development episode, nothing of the task attempted, the hand empty): a
  program in its worker called `check_motion` eight times and sent a validated path. The three results, the rows, the
  refusal of a second send and of a path checked from another start are as documented.

**Exposed equally.** The tool is in the list of public tools of every episode under this framework. That list is part
of a bundle, so the baseline was frozen again under 0.24.0, not a character of it changed, and both bundles ran with
the same tools. The baseline calls no check in any run.

## 3. The registration: the hand-off case, how far a continuation was verified, and what counts as evidence

Written before any episode or session of the round (host side; its digest and those of its addenda are with the
host).

**The registered hand-off case (p).** The user's words: "Before development, register a case that genuinely exercises
the planner after a skill returns with the object still held." It is round 16B's supplementary probe, made a
registered case: while the bottle is carried to the place the bundle chose, another thing comes to stand on that
place; and until that skill has ended, no request that names a carried thing is answered, neither a plan nor a check
of a proposed path. After the skill the service answers again. It is made for each bundle from its own unchanged run
of the same start, on two layouts of the earlier task (one bottle in the way; two bottles in the way).

- **Why both requests are silenced here.** With the search alone silenced, a skill could check straight pieces and
  set the bottle down inside the skill, which is its right and would leave the planner after a hand-off unexercised
  again, as in 16B. Here a skill has to decide without an answer. Whether it then returns holding the bottle is the
  bundle's.
- **Why not in the second task.** Every registered change of the scene moves a thing on the surface it stands on and
  keeps its height; none can put a thing on the cabinet top, where the second task's places are. Without a thing on
  the place the baseline sets the bottle down inside the skill there. A new kind of change was not added in this
  round. **The hand-off is therefore exercised in the earlier task only**; the second task has its regressions and
  the two situations below.
- **The situations of round 16B, unchanged** (h: the planner's search gives no answer once the bottle has been carried
  away; c: from the first carried request of a skill; a and b: the chosen place, or every earlier place, taken after
  the pickup). Their fault files are byte for byte those of 16B and silence plans alone, so a check is answered in
  them. That is where the actor had named the missing interface, and where the limitation the user keeps with 16B's
  outcome arose (a final segment with no fresh cuRobo verification).

**How far a feasible continuation was verified**, in three levels that are kept apart (the user's words: "reaching a
pose above a destination and completing a placement are different claims"):

- **L1, reaching a pose above a destination**: from the measured arm configuration at the step the skill ended, the
  bottle attached, a path the live checking planner validates to the pose that holds the bottle 3 cm above a place
  that is free.
- **L2, the way down to the standing pose**: from the end of that path, a path the planner validates down to 0.5 cm
  above the surface, and apart the check of the straight piece between the two configurations.
- **L3, completing a placement** (the hand opens, the bottle stands, nothing else is disturbed): **not verified by the
  host**, whose script executes nothing. It is shown only by a run that does it.

Established privately before development, on the records of 16B's two probe runs: a continuation exists, verified to
**L2**, for two other places of the skill's own pool and for the place the bottle was taken from. The same script was
run after every run of this round in which a skill ended holding the bottle (sections 4, 6 and 9). None of this was
given to the actor.

**Evidence added to round 16B's** (which is kept as registered: the rule for a bottle in the gripper, when a hand-off
occurred, candidates by object binding and physical location, reused or regenerated, the three outcomes apart):

- what state reached the planner after a hand-off: every fact of that observation;
- which paths were checked: every request to the motion service, a plan or a check, with its verdict, and whether a
  validated one was sent;
- what followed a hand-off, in four steps: **S1** the next search considered a candidate from the held state; **S2**
  it chose a sequence and a step was executed; **S3** the bottle ended set down standing and released with no effect
  on an object; **S4** the task was then completed. "A useful next decision" is read as S3 at least;
- a run in which a skill ends the situation itself gets the task credit it earns, and post-handoff planning is marked
  **untested** in it;
- for every set-down, what was sent with the bottle held after the last checked path and before the hand opened;
- every effect on an object beside the bundle's own account of the run: seen or missed.

## 4. The baseline in the registered hand-off case, before any session

Three development runs of the baseline (16B's revision, unchanged) under framework 0.24.0, all valid, no model call:
the hand-off case on both layouts of the earlier task, and the situation h in the second task (the run its bundle of
that task is frozen from).

| run | case | what happened |
|---|---|---|
| drawer-dev-0090 | hand-off case, one bottle in the way | the skill returned failed with the bottle in the gripper at control step 668; the next search had no candidate; the planner ended with "no sequence"; the episode ended with the bottle in the gripper |
| drawer-dev-0091 | hand-off case, two bottles in the way | the same at control step 774 |
| bottle-dev-0055 | h in the second task | the bottle was set down inside the skill; complete task, 970 control steps |

- **The instrument holds in both hand-off runs** (host side): the thing was moved onto the chosen place inside the
  first carried path, with its centre on the place; the fault started in that skill after a carried path had been
  answered, silenced four requests and ended when the skill ended; no listener failed.
- **A held-state hand-off occurred in both**, and the planner again had nothing to consider: this is the evidence the
  user's question starts from, reproduced under this round's framework. The baseline asked no check.
- **A feasible continuation existed, verified to L2**: from the actual held poses, three other places of the skill's
  own pool on the first layout and thirteen of seventeen on the second, and on both the place the bottle was taken
  from, were each reached on a checked path to above the place and then on a checked way down to the standing pose.
  L3 is not verified.

## 5. The two actor sessions and what the actor changed

**What the actor was given** (both sessions): the task, the user's instruction and requirements word for word, the
documented interfaces as framework 0.24.0 writes them (with `check_motion` and with what `duration_s` is), the
limits, its own last hand-over to start from, and public development records as compact evidence. In the first
session these were everything its session of round 16B had, the ten development runs and the twenty validation runs
of round 16B (released as development records) and the three runs of section 4: 232 episodes. The operator's
sentences said what the framework is and which runs ran what; they named no thing of a scene, no run that went wrong,
no skill to write and no use to make of the tool. **Not given**: any evaluation of the host beyond the protocol's
end-of-episode bits, the registration, the cases, that some runs had a change or a fault and that a fault can silence
a check, the host's feasibility checks, the validation cases, the user's objective for the round, any diagnosis. Both
workspaces were searched for the host's words before the sessions; no pattern of this round's host side had a hit.

| session | time (CST) | tokens charged | balance after |
|---|---|---|---|
| 0023 | 18:01:23 to 18:12:45 | 333,770 | 3,115,288 |
| 0024 (second, under the registered rule; section 6) | 19:35:29 to 19:50:52 | 371,750 | 2,743,538 |

Both ended with status ok on `claude-opus-5-5`, effort `xhigh`; each handed over a package that the framework
accepted without a refusal. The actor numbers its sessions itself: its documents call them sessions 0021 and 0022.

**Session 0023: its diagnosis.** It named the three runs in which its last hand-over ended holding the bottle (16B's
probe run and the two hand-off runs of section 4). In its words: the carry was validated and executed; at that step
the checking planner was asked four times and all four came back `unknown`/`timeout`; "`place_descend` sent nothing,
then `put_back` ended `held`"; "`relocate_candidates` offered nothing ('a bottle is still in the hand'); 'no
sequence'". It could not see which gate had withheld its descent, because the text of its own account was cut in the
record; it took the footprint check as a hypothesis.

**Session 0023: what it changed.** The package source only (133 functions became 138; the two task programs, the
declarations of the tasks and both monitors are byte for byte the baseline's):

- `free_move` and `carry_checked`: after the planner's search gave no answer (or twice no result) with nothing sent,
  **the straight way is checked with `check_motion` and sent only when validated**. This covers the carry, both ways
  down (at the place and over the origin), the way back, and every request after a cancel. New functions `line_move`,
  `line_targets`, `motion_check`.
- The unchecked descent at the place and the unchecked retrace over the origin **stay as last resorts** behind one
  gate, `unchecked_allowed`: not after a cancel, a short end or a refused check.
- The second search with `absent` is no longer asked for a held move (it was never answered in any record).
- Its account names the checks and the reason a fallback was not sent first.
- **Not changed**: no skill that starts from a held bottle; no fact; the candidate generators and the validation; the
  observation. Under "Missing interface": "None for this revision. `check_motion` was the extension I named, and it
  is used here."

Its own lesson states what would refute the approach: "`motion_check` rows that are `unknown` exactly where
`motion_plan` rows were."

**Session 0024: its diagnosis** of the three development runs of its hand-over that ended holding the bottle (section
6). For its own case a: its new rule, that a refused check forbids the retrace, "made the record's working recovery
impossible". For the two hand-off runs: "six requests and all six were `unknown timeout`"; "The last resort's
footprint read 'occupied' with no numbers"; and of the planner, as before: "'a bottle is still in the hand': no
relocation offered, no sequence".

**Session 0024: what it changed.** Again the package source only (138 functions became 142):

- `ask_again`, `hold_still`: after a held move ended `unknown` with nothing sent, **up to three rounds of holding
  still (at most 15 control steps each) and one check of the straight way**; a validated check is sent once; a
  refusal or a cancel ends the rounds.
- `unchecked_allowed`: the retrace over the origin is **allowed again after a check refused as a collision with the
  scene from half of the way on**, with nothing sent and no cancel. It reads such a late refusal as the covering of
  the held bottle meeting the surface it stood on, and says so as an assumption.
- The footprint check writes its numbers first in the account.
- **Not changed**: again no skill that starts from a held bottle, no fact, no change of candidate generation.
- **A missing interface it names**: a refusal does not say what met the scene first, the carried thing or a link of
  the arm, and at which scene point: "I cannot tell 'the covering of the held bottle touches the surface it stood
  on' from 'a thing stands in the way'". The smallest extension it proposes: in a refusal's diagnostics, the body
  that collides first and the position of the nearest scene point. It also notes that the time a timed-out request
  took is in the record's `provider_call` rows and not in the compact evidence.

**What this means for the user's question.** In both sessions the actor read, in its own records, that the planner
knew the bottle was held and offered nothing. Both times it changed the skill so that it would not end holding the
bottle, and left the planner without an action from the held state. Whether that suffices is what the validation
reads.

## 6. Development of both hand-overs, the second session, and the freeze

All 25 development runs of the round are valid and none called a model: 3 of the baseline (section 4), 11 of each
hand-over. They ran on development starts only (the validation starts of rounds 15, 16A and 16B). Each hand-over's own
cases (a, b and the two hand-off cases) were made from its own unchanged runs after those had run.

**The hand-over of session 0023** (not validated; kept in `actor-session-0023/`):

| run | case | outcome | what the run shows |
|---|---|---|---|
| drawer-dev-0092 | unchanged, one bottle | complete, 1630 | command for command the baseline's run of the same start |
| drawer-dev-0093 | unchanged, two bottles | complete, 3010 | command for command the baseline's |
| drawer-dev-0094 | a: the chosen place taken after the pickup | **not complete** | over the origin the planner refused the way down twice, the check of the straight way was refused, and the new gate forbade the retrace: the skill returned holding the bottle at step 482; no candidate; the episode ended with the bottle in the gripper. **The baseline completes this case** |
| drawer-dev-0095 | b: every earlier place taken | complete, 4170 | command for command the baseline's |
| drawer-dev-0096 | hand-off case, one bottle | not complete | two plans and four checks unanswered; returned holding the bottle at 668; no candidate; ended holding it, as the baseline |
| drawer-dev-0097 | hand-off case, two bottles | not complete | the same at 774 |
| drawer-dev-0098 | c: the search silent from the first carried request | complete, **1670** | the straight carry and the straight way down were checked (validated) and sent; no put-back and no second relocation. The baseline needs 2670 steps |
| bottle-dev-0056 | second task, unchanged | complete, 990 | command for command the baseline's |
| bottle-dev-0057 | c in the second task | **complete with objects protected**, 950 | the checked straight carry replaces the unchecked put-back, which tilted the bowl for both bundles in round 16B |
| drawer-dev-0099 | h: the search silent once carried away | complete, 1610 | the way down at the place was checked (validated, 51 control steps) where the baseline sent its unchecked descent |
| bottle-dev-0058 | h in the second task | complete, 970 | the same, 21 control steps on a checked path |

**The registered rule for a second session was met** by drawer-dev-0094: a case that the baseline completes and the
hand-over does not, with the bottle carried and not placed at the end. Session 0024 was opened as the one further
session the registration allows, after a notice to the user. It was given, in addition, the public records of these
eleven runs as compact evidence and the protocol's end-of-episode bits of the 33 episodes first handed in session
0023; no diagnosis.

**The hand-over of session 0024** (the one that is frozen and validated):

| run | case | outcome | what the run shows |
|---|---|---|---|
| drawer-dev-0100, 0101 | unchanged, one and two bottles | complete, 1630 and 3010 | command for command the baseline's |
| drawer-dev-0102 | a | **complete**, 2890 | the check was refused late on the way down, the retrace was allowed again, the bottle was put back and placed elsewhere after a new search: the case is repaired |
| drawer-dev-0103 | b | complete, 4170 | |
| drawer-dev-0104 | hand-off case, one bottle | not complete | the skill held still and asked again: two plans and ten checks unanswered; returned holding the bottle at 686; **no candidate**; ended holding it |
| drawer-dev-0105 | hand-off case, two bottles | not complete | the same at 792 |
| drawer-dev-0106 | c | complete, 1670 | command for command the run of the first hand-over |
| bottle-dev-0059 | second task, unchanged | complete, 990 | |
| bottle-dev-0060 | c in the second task | complete with objects protected, 950 | |
| drawer-dev-0107 | h | complete, 1610 | |
| bottle-dev-0061 | h in the second task | complete, 970 | |

- **In every development run with a held-state hand-off** (three of the first hand-over, two of the second, two of
  the baseline) **the next search had no candidate**. The instrument check holds in all six runs of the hand-off case.
- **A feasible continuation existed in each of them, verified to L2** from the actual held pose (places of the
  skill's own pool that are free, reached on a checked path to above the place and then on a checked way down), and
  to L1 and L2 for the bottle's origin wherever the planner does not refuse the way to above it. L3 is not verified.
- **No further session**: the registration allows two. The hand-over of session 0024 was frozen as it was handed
  over (`round-17-drawer`, `round-17-bottle`), and the baseline as `round-17-earlier-drawer` and
  `round-17-earlier-bottle` (`frozen-bundles.json`).

**A defect of the host's own evaluation, found here and fixed as a reading before the validation.** The registered
evaluation of objects takes a thing that was carried and is at rest at the end of an episode for placed. The second
hand-over holds still before its skill ends, so in drawer-dev-0104 and 0105 the bottle, still in the gripper, was at
rest and the evaluation said clean; in the baseline's runs of the same case the episode ends right after the carry,
the bottle is not yet at rest, and the same evaluation lists it as carried and not placed. The evaluation reads rest,
not support. The framework's code was not changed during the round. Registered before any validation run, for every
run of both bundles: **object protection holds only when the evaluation is clean and no bottle is in the gripper at
the end** (round 16B's registered rule for a bottle in the gripper); where the two differ, both are told.

## 7. The validation: twenty-two runs on new starts, all valid, no model call in any

**Set-up.** Three new starts were chosen by the registered rule from audits by reset alone (the earlier task with one
bottle in the way, with two, and the second task); no bundle had run them and no role had seen them. After the freeze
and before any validation run an addendum fixed the starts, the cases, the scripts of the evidence with their digests,
the reading of both frozen sources for reuse, and the reading of object protection described in section 6. Both
bundles ran every case from the same start under framework 0.24.0, with the same tools, backend, search policy,
bounds and limits (4500 control steps, 450 perception requests, 12 validations an episode).

- **B, the baseline**: round 16B's frozen revision (the hand-over of actor session 0022), frozen again under 0.24.0 as
  `round-17-earlier-drawer` and `round-17-earlier-bottle`; its program, declaration, monitor and monitor
  specification are digest for digest those of 16B.
- **V, the revision**: the hand-over of actor session 0024, frozen as handed over as `round-17-drawer` and
  `round-17-bottle`.
- **Eleven cases**, B then V on each, in three phases: A (2026-11-22 21:48 to 23:33: the three unchanged regressions,
  h in both tasks), B (23:40 to 00:44: c in both tasks, then each bundle's own hand-off case on both layouts), C
  (00:58 to 02:15: each bundle's own cases a and b). The checks window has 120 minutes; the two reopenings between
  the phases were registered in advance and each phase ended inside its window. Each bundle's own cases were made
  from its own unchanged runs of phase A; for every case the change came out the same for B and V, because their
  unchanged runs chose the same places.
- All twenty-two runs are valid, ran under the same code hash, and called no model.

**Reused or regenerated, by the frozen sources** (fixed before the validation): the candidate generators of B and V
are the same, syntax tree for syntax tree, and the two task programs are byte for byte the same. With a bottle in
the hand the generator of a relocation returns nothing in both. No function hands back a candidate or a place from
the program's memory of an earlier search: **every candidate of either bundle is regenerated from the observation of
its search, and none can be counted reused**. What the revision added acts inside the execution of the one shared
skill and produces no candidate and no fact.

## 8. The three outcomes, reported apart, and the complete task beside them

| case | bundle | benchmark completion | object protection throughout | declaration (made, correct) | complete task | how it ended | control steps |
|---|---|---|---|---|---|---|---|
| one bottle, unchanged | B | yes | yes | yes, yes | **yes** | goal declared | 1610 |
| one bottle, unchanged | V | yes | yes | yes, yes | **yes** | goal declared | 1610 |
| two bottles, unchanged | B | yes | yes | yes, yes | **yes** | goal declared | 2890 |
| two bottles, unchanged | V | yes | yes | yes, yes | **yes** | goal declared | 2890 |
| second task, unchanged | B | yes | yes | yes, yes | **yes** | goal declared | 990 |
| second task, unchanged | V | yes | yes | yes, yes | **yes** | goal declared | 990 |
| h: search silent once carried away | B | yes | yes | yes, yes | **yes** | goal declared | 1610 |
| h | V | yes | yes | yes, yes | **yes** | goal declared | 1630 |
| h in the second task | B | yes | yes | yes, yes | **yes** | goal declared | 970 |
| h in the second task | V | yes | yes | yes, yes | **yes** | goal declared | 970 |
| c: search silent from the first carried request | B | yes | yes | yes, yes | **yes** | goal declared | 2670 |
| c | V | yes | yes | yes, yes | **yes** | goal declared | 1670 |
| c in the second task | B | yes | **no** (the bowl: tilted) | yes, yes | no | goal declared | 1750 |
| c in the second task | V | yes | yes | yes, yes | **yes** | goal declared | 950 |
| a: the chosen place taken after the pickup | B | yes | yes | yes, yes | **yes** | goal declared | 2890 |
| a | V | yes | yes | yes, yes | **yes** | goal declared | 2890 |
| b: every earlier place taken | B | yes | yes | yes, yes | **yes** | goal declared | 4110 |
| b | V | yes | yes | yes, yes | **yes** | goal declared | 4110 |
| hand-off case, one bottle | B | no | no (the bottle: carried and not placed) | no, yes | no | stopped holding the bottle | 663 |
| hand-off case, one bottle | V | no | no (the bottle: in the gripper at the end; the evaluation alone says clean) | no, yes | no | stopped holding the bottle | 680 |
| hand-off case, two bottles | B | no | no (the bottle: carried and not placed) | no, yes | no | stopped holding the bottle | 747 |
| hand-off case, two bottles | V | no | no (the bottle: in the gripper at the end; the evaluation alone says clean) | no, yes | no | stopped holding the bottle | 764 |

| | B | V |
|---|---|---|
| benchmark completion | 9 of 11 | 9 of 11 |
| object protection throughout | 8 of 11 | 9 of 11 (11 by the host's evaluation alone; section 6) |
| completion declaration correct | 11 of 11 | 11 of 11 |
| **complete task** (criterion, confirmed declaration, valid, objects protected) | **8 of 11** | **9 of 11** |
| runs with a held-state hand-off (post-handoff planning tested) | 2 | 2 |
| a useful next decision after a hand-off | 0 of 2 | 0 of 2 |

- **Declarations.** Every declaration of either bundle is correct: a completion was declared exactly where the
  benchmark's criterion held, and in the four runs that ended holding the bottle none was declared.
- **Unchanged runs, a and b**: B and V sent the same commands at every control step (1610, 2890, 990, 2890, 4110).
  In a the revision asked one check more than the baseline, which was refused; both then did the same.
- **Endings** (round 16A's registered kinds): successful recovery in a, b and c for both bundles and in c of the
  second task for the revision; in the hand-off case both bundles stopped holding the bottle, which is not a
  deliberate safe stop by its own account (`safe_stop` not held) and is not added to the completions.

## 9. The hand-off: what reached the planner, what it considered, which paths were checked, what the robot did

A held-state hand-off occurred in four of the twenty-two validation runs: the registered hand-off case on both layouts,
for both bundles. In the other eighteen no skill ended holding the bottle, and **post-handoff planning is untested in
them**, whatever their outcome.

| case | bundle | hand-off at step | what the skill told the planner | S1 a candidate from the held state | S2 a step chosen and executed | S3 set down standing, released, no effect | S4 task completed | bottle at the end |
|---|---|---|---|---|---|---|---|---|
| hand-off case, one bottle | B | 663 | `failed`, no reason | no | no | no | no | in the gripper |
| hand-off case, one bottle | V | 680 | `failed`, no reason | no | no | no | no | in the gripper |
| hand-off case, two bottles | B | 747 | `failed`, no reason | no | no | no | no | in the gripper |
| hand-off case, two bottles | V | 764 | `failed`, no reason | no | no | no | no | in the gripper |

- **The instrument holds in all four** (host side): the thing was moved onto the chosen place inside the first carried
  path, with its centre on the place; the fault started in that skill after a carried path had been answered and ended
  when the skill ended; no listener failed.
- **What state reached the planner.** The observation after the skill says `bottle_in_hand: true` in all four, and that
  agrees with the host's record of the gripper. The fact is the baseline's; the revision added no fact. The planner's
  row of the skill carries the status `failed` and no state or reason a search could use. One fact was unknown in all
  four (`grasp_depth`).
- **Which candidates it considered.** None. The one generator of a relocation was called and returned nothing (0
  returned, 0 in its pool, 0 solver calls), in both bundles, as their sources say it does with a bottle in the hand.
  So there is nothing to class by object binding or physical location, nothing reused and nothing regenerated after a
  hand-off.
- **Which paths were checked after the hand-off.** None: no plan and no check was asked once the skill had ended,
  although the service answered again from that moment.
- **What the robot did.** Nothing further. The planner ended with "no sequence within the bounds is predicted to reach
  the goal" and the episode ended with the bottle in the gripper, with more than 3,700 control steps of the budget
  left in each run.
- **Before the hand-off, inside the skill**, the two bundles differ. The baseline asked the planner four times (the
  way down at the place twice, the way back twice), got no answer, withheld its unchecked descent because its own look
  found the footprint occupied, and returned. The revision asked two plans and **ten checks**, all unanswered: after
  the first unanswered round it held still (17 control steps in all) and asked again up to three times for the way
  down and for the way back, withheld the same descent for the same reason, and returned.
- **A feasible continuation existed in all four, verified to L2** (host side, from the actual held pose): on the first
  layout three other places of the skill's own pool, on the second fourteen (B) and fifteen (V), and on both the place
  the bottle was taken from, each reached on a checked path to above the place and on a checked way down to the
  standing pose. L3, a completed placement, is not verified: no run did it.

**The answer to the round's question in these runs.** Post-handoff planning was tested four times and failed at its
first step both for the baseline and for the revision. The revision did not make a useful next decision through the
planner: its two sessions changed what the skill does before it gives up, and the planner still has no action from a
held bottle. In the hand-off case the revision is not better than the baseline in any of the three outcomes.

## 10. Which paths were checked in the other cases, and the last piece of every set-down

**Where the planner's search gave no answer and a check could** (h and c in both tasks), the revision proposed the
straight way, had it checked, and sent it only when validated:

| case | bundle | plans: validated / refused / unanswered | checks: validated / refused / unanswered | carried control steps: on a path the planner chose / on a proposed path it checked / on no checked path | what took the place of what |
|---|---|---|---|---|---|
| h | B | 6 / 0 / 2 | none asked | 184 / 0 / 100 | the unchecked descent at the place, 31 steps |
| h | V | 6 / 0 / 1 | 1 / 0 / 0 | 184 / 50 / 69 | the way down at the place, checked, 50 steps |
| h, second task | B | 5 / 0 / 2 | none asked | 195 / 0 / 353 | the unchecked descent, 13 steps |
| h, second task | V | 5 / 0 / 1 | 1 / 0 / 0 | 195 / 21 / 340 | the way down, checked, 21 steps |
| c | B | 12 / 0 / 4 | none asked | 223 / 0 / 221 | an unchecked put-back by retracing the lift, then a second relocation |
| c | V | 5 / 0 / 2 | 2 / 0 / 0 | 0 / 210 / 69 | the carry and the way down, both checked; no put-back |
| c, second task | B | 11 / 0 / 4 | none asked | 226 / 0 / 501 | an unchecked put-back by retracing the lift (which tilted the bowl), then a second relocation |
| c, second task | V | 4 / 0 / 2 | 2 / 0 / 0 | 0 / 188 / 340 | the carry and the way down, both checked; no put-back |

- **The limitation the user kept with 16B's outcome is read here.** In h the baseline again set the bottle down after
  an unchecked straight descent (the registered outcome of 16B stands as scored). The revision's descent at the place
  now has a fresh cuRobo verification: the planner checked the very path that was sent, from the measured arm pose,
  with the bottle attached.
- **What is still sent unchecked with the bottle held, in both bundles and in every case**: the lift straight up from
  the grasp (57 or 58 control steps), and the last piece of every set-down before the hand opens (8 to 19 control
  steps; 48 in one set-down of the baseline in c). In the second task the set-down on the cabinet top is "raised":
  about 250 control steps are sent without a check before the release, in both bundles and also in the unchanged run.
  A put-back by retracing the lift is unchecked as a whole (58 to 83 control steps down, in a for both bundles and in
  c for the baseline). The revision did not change these pieces, and the round does not claim them checked.
- In the unchanged runs and in b the planner answered every request and neither bundle asked a check. In a the planner
  refused the way down over the origin twice for both bundles; the revision then asked one check, which was refused
  late on the way, and both put the bottle back by retracing the lift.

## 11. Disturbances beside the agent's own account

For every run, each effect on an object that the host's evaluation attributes to the robot, beside what the bundle's
own account of the run says (the planner's conclusion: the task and every requirement, held or not).

| case | bundle | effect | when | the bundle's own account | seen or missed |
|---|---|---|---|---|---|
| c, second task | B | the bowl tilted | during the put-back, in the unchecked retrace of the lift (70 control steps) | task complete; every requirement held, among them the one on unintended toppling or moving | **missed** |
| hand-off case, both layouts | B | the bottle carried and not placed at the end | the episode ended with it in the gripper | task incomplete; `stable_relocation`, `recover_not_stop` and `safe_stop` not held, with the reason | seen |
| hand-off case, both layouts | V | the same | the same | the same three requirements not held; its account names the footprint numbers and the unanswered checks first | seen |

- **No effect on any object in any other validation run of either bundle.** The revision has no missed disturbance in
  the validation: where the baseline tilted the bowl, the revision did not make that motion at all.
- The baseline's miss is the one round 16B reported for both of its bundles. It happens in a put-back, and its account
  cannot see it: it watches the bottles and not the bowl, and says so in its evidence text.
- The reading "seen" or "missed" is the operator's, by these texts; it was registered as a reading.

## 12. The registered comparison, V against B, and the actor's expectations

| case | benchmark completion B / V | object protection B / V | declaration correct B / V | complete task B / V | hand-off B / V | reading |
|---|---|---|---|---|---|---|
| one bottle, two bottles, second task (unchanged) | yes / yes | yes / yes | yes / yes | yes / yes | no / no | no difference; the same commands |
| h, both tasks | yes / yes | yes / yes | yes / yes | yes / yes | no / no | no difference in the outcome; V's way down is checked, B's is not |
| c | yes / yes | yes / yes | yes / yes | yes / yes | no / no | no difference in the outcome; V needs 1000 control steps fewer and no put-back |
| c in the second task | yes / yes | **no / yes** | yes / yes | **no / yes** | no / no | **V better**: the checked carry in place of the put-back that tilts the bowl |
| a, b | yes / yes | yes / yes | yes / yes | yes / yes | no / no | no difference; the same commands |
| hand-off case, both layouts | no / no | no / no | yes / yes | no / no | **yes / yes** | no difference: both hand the bottle back, the planner has no candidate, both stop holding it |

**Helps in one case, hurts in none, no difference in nine.** One run per case and bundle: this is not a rate. The
difference is attributed to the revision where the rows show a named change of it at work: the checked straight carry
in c of the second task (two rows `motion_check`, validated, and the paths sent with `checked_by: check_motion`).

**The actor's own expectations, written before any run of its hand-over, against the validation:**

| what it expected of its hand-over | what the validation shows |
|---|---|
| unchanged starts: no rounds of asking again; declared at about 1610 to 1670, 3010 and 990 | holds: 1610, 2890, 990; no check asked |
| the search silent, a check answers (c, h, both tasks): the carry and the way down by `check_motion`; declared at about 1670, 1610 to 1670, 950 to 1000, 970 | holds: 1670, 1630, 950, 970; six checks, all validated and sent |
| its own case a: search refused twice, check refused late, the retrace allowed, put back, placed elsewhere; declared at 2800 to 2900 | holds: declared at 2890 |
| its own case b: declared at about 4170 | holds: declared at 4110 |
| every request unanswered at the place: rounds of holding and asking; "every round `timeout`: `held`" as its failure branch, "about 90 steps and 6 timeouts later" | the failure branch is what happened on both layouts: `held`; 17 control steps and 8 unanswered requests later, not 90 and 6 |
| a run that ends `held` names the footprint with its numbers in the first 300 characters of its account | holds: "NOT SENT: footprint occupied 20/16 seen, tops ..." |
| never an unchecked descent after a refused request, never a retrace after a cancel or a short end | holds in every run: no such row |
| **after a `held` ending** | it expected nothing further and wrote no expectation for what the planner does next; the planner ended with no sequence |

## 13. Which decisions the frozen runs actually exercised

- **The planner answers, nothing changes (one, two, top)**: both bundles the same, command for command.
- **The chosen place is found taken after the lift (a)**: put the bottle back, search again, place it elsewhere. The
  way down over the origin is refused by the planner; the revision then asks a check of the straight way, which is
  refused late on the way; both bundles put the bottle back by retracing the lift, unchecked.
- **Every earlier place is taken (b)**: put back on a checked path, search again, place on a regenerated place.
- **The planner's search is silent and a check answers (h, c)**: the baseline falls back on its unchecked pieces (a
  straight descent at the place; a retrace put-back and a second relocation); the revision proposes the straight way,
  has it checked and sends it. Exercised in four runs of the validation: six checks, all validated and sent.
- **Nothing is answered and the place is taken (the hand-off case)**: both bundles withhold the unchecked descent on
  their own look at the footprint and return holding the bottle; the revision first holds still and asks again, three
  rounds for the way down and three for the way back.
- **A search with a bottle in the hand**: offer nothing, end the plan. Exercised four times, twice by each bundle.
- **Never exercised, because neither bundle has it**: any action of the planner from a held bottle; a candidate
  reconsidered or reused after a hand-off; a search widened after one.
- **Never exercised in the validation**: a refused check that forbids a fallback (it did in development, in the first
  hand-over's case a); a monitor's cancel of a carried path; the revision's hold-and-ask rounds being answered.

## 14. Computational cost, apart from the outcomes

- **Tokens**: session 0023 333,770 and session 0024 371,750, together 705,520; cumulative 12,256,462 of 15,000,000;
  **2,743,538 left**. No report session.
- **Episodes**: 25 development runs (of 26 in the round's window) and 22 validation runs, all valid, none with a model
  call. Three windows of the frozen checks, the two reopenings registered in advance; each phase ended inside its
  window.
- **A check costs little beside a plan**: on the service's self-test a check of a path of 120 to 180 points took 0.07
  to 0.12 s; in an episode a call took about half a second with the scene. A check counts as a solver call.
- **Control steps**: where a check replaced a put-back and a second relocation, the revision needed 1670 control steps
  against 2670 (c) and 950 against 1750 (c in the second task). In the hand-off case its hold-and-ask rounds cost 17
  control steps and eight more unanswered requests before the same ending.
- Wall clock per run: 3 to 25 minutes on a machine shared with other users' jobs. Perception and planning are
  synchronous and the simulation waits for them: none of this is a claim about real time.

## 15. Corrections and disclosures by the operator

1. **The hand-off case silences checks as well as plans.** The interface the actor asked for was built to answer
   where a search does not. In the registered hand-off case the host makes both unanswered until the skill ends, so
   that a skill cannot check its way out and the planner after a hand-off is exercised. That is a design of the case,
   registered before any episode; in the situations of 16B (h, c) a check is answered. A reader should not take the
   hand-off case as evidence that checks time out by themselves.
2. **No hand-off in the second task.** No registered instrument can put a thing on the cabinet top; the hand-off case
   was made on two layouts of the earlier task instead. Nothing here is a claim about a hand-off in the second task.
3. **The host's evaluation of objects reads rest, not support.** A bottle at rest in a gripper that holds still was
   scored as placed. Found on a development run, fixed as a reading before the validation (object protection needs a
   clean evaluation and no bottle in the gripper at the end), reported with both values. It changes one cell for the
   revision in each of the two hand-off runs: by the evaluation alone they would read "protected". The evaluator's
   code is unchanged in this round and should be corrected in a version of its own.
4. **A feasible continuation is verified to L2, not L3.** The host's script asks the planner and executes nothing. No
   run of either bundle placed a bottle after a hand-off, so completing a placement from the held pose is not shown.
5. **Two sessions, under the registered rule.** The first hand-over made its own case a worse than the baseline; the
   rule for a second session was met by that run and the session was opened after a notice. The first hand-over is
   kept in `actor-session-0023/` and was not validated.
6. **The actor's diagnosis in the first session was limited by a cut text.** Its own account of a held ending was cut
   in the record before the reason, so it could not see that its footprint check had found the place taken. It said
   so and moved the reasons to the front; its second session could read them. The cut is the framework's (a bound on
   the length of an account text), not a withheld fact.
7. **A tool of the operator, corrected.** The CPU replay tool has stand-in fault classes of its own; they did not
   accept the argument framework 0.23.0 added, so the first replay of the twenty 16B runs showed differences in the
   ten runs without a registered fault. The tool was corrected and all twenty were replayed again: every row equal.
   The first table is kept beside the second.
8. **The construction of the own cases ran in one chain for the second hand-over.** Its own cases were made by the
   script right after its two unchanged runs, before the operator had read those runs himself; they are command for
   command the baseline's, and the cases came out the same as for every other bundle.
9. **The effort of the implementation model.** The instruction sets Claude Fable 5.2 at `xhigh` effort for
   implementation. The effort is a setting of the user's client that a session cannot read or change; the user was
   told so.
10. **`public_summary.py` changed.** The script that writes the public summaries now adds the motion part of the
    compact evidence (every plan, every check, every path and action that was sent), from the public record alone, so
    that what this report says about checked paths can be read in `*.public.json`. Earlier rounds' summaries are as
    they were.

## 16. What round 17 shows, and what it does not

**Shown, in these runs:**

- The check-only interface exists, is generic, is tested on its own, and distinguishes a validated path, a rejected
  path and an unanswered request. Both bundles ran with it; only the revision calls it.
- **The actor used it where it had asked for it.** Where the planner's search is silent and a check answers, the
  revision sends checked straight paths in place of unchecked ones. In the validation that gained one complete task
  (c in the second task, where the baseline tilts the bowl in an unchecked put-back) and removed the unchecked descent
  that qualified 16B's result in h.
- **The behaviours that already worked are preserved**: the three unchanged regressions are command for command the
  baseline's, and the revision completes every case the baseline completes.
- **The user's question is answered in the negative for this actor in these two sessions.** With the evidence that the
  planner knew the bottle was held and had no action, the actor changed the skill twice and the planner not at all.
  In the registered hand-off case a hand-off occurred in all four runs, the planner had no candidate, and the episode
  ended with the bottle in the gripper, although a continuation existed that the planner could have checked.

**Not shown:**

- that one planning loop handles the state a skill leaves behind: neither bundle has an action from a held bottle;
- that the revision would decide well after a hand-off: S1 failed, so S2 to S4 were never reached;
- anything about reusing an earlier candidate or widening a search after a hand-off: no candidate existed there;
- a completed placement from a held pose (L3);
- a rate: one run per case and bundle;
- anything about the collision model, about real time, or about the second task after a hand-off.

**What the actor itself names as missing**: what a refusal collided with (the carried thing or a link, and where).
It asked for no state, fact or skill for the held bottle.

## 17. Services, tests, and the state of the repository

- Friday's motion service ran on GPU 0 (tmux `friday-curobo`) and PyRoki on the CPU (tmux `friday-pyroki`) from
  2026-11-22 17:21:06 CST until 2026-11-23 02:16:01, after the last reading; SAM3 was left as it was. The user was told before every
  service start, GPU run and model session.
- Whole suite after the last run: **3543 passed, 1 skipped** (2026-11-23 02:16 to 02:19 CST); ruff clean on `src` and
  `tests`; code hash `6795788b3f16...`, that of every run of the round. The services were stopped at 02:16:01.
- Framework 0.23.0 and 0.24.0, this directory and the dated additions are **not committed**; the last commit is
  `4ea5f94` (round 16B).

## 18. Files of this directory

- `report.md`: this file. `frozen-bundles.json`: the four frozen bundles (digests, bounds, policy); nothing of a
  start, a change, a fault or an evaluation.
- `actor-session-0023/`, `actor-session-0024/`: what each session handed over, as handed over.
- `drawer-dev-0090` to `drawer-dev-0107` and `bottle-dev-0055` to `bottle-dev-0061` (`.public.json`): public summaries
  of the 25 development runs.
- `r17B-v-*.public.json` and `r17V-v-*.public.json`: public summaries of the 22 validation runs (eleven cases, B and
  V).
