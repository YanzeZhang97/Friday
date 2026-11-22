# Round 16B, the hand-off with the bottle held: report (public part)

Compiled 2026-11-22 by Agent B (operator of this round), on the user's instruction of 2026-11-22 (PROJECT.md D63; in
full in `docs/agents/agent-b.md` B-0102). **No report session was run and this text is not the output of the
experimental model.** It is put together from what the actor session handed over (`actor-session-0022/`), from the
public records of the runs (`*.public.json`) and from the operator's readings. What only the host knows (the seeds and
starts, the definitions of the changes and the faults, where and when each took effect, the host's own measurements, the
registration in full) is kept out of this file and out of the repository; the outcomes of the host's evaluation that a
report has to give (benchmark completion, object effects) are given here by run, as in every earlier round.

The implementation and operator model of this round is Claude Fable 5.2, as the instruction sets it. The experimental
actor was `claude-opus-5-5` at `xhigh` effort on the existing Team subscription. During every episode the frozen code,
the perception tools and the bounded planner ran, and no generative model was called.

**Round 16A stands as it was.** Its code, run records and ledger entries are preserved (section 2), its result is not
touched by this round, and nothing of either round is committed before the user's review.

The actor-facing instruction is round 16A's, the user's sentence word for word:

> Review the execution records and identify where your skills or plans cease to match what the robot observes. Revise
> your model so the robot can continue from the state it actually reaches, complete the task when feasible, and protect
> objects throughout execution. Explain the evidence for each change and state your testable expectations before
> running it.

**Addition, 2026-11-22 16:29 CST, by Agent B: the user's decisions after the review (PROJECT.md D64; the user's words in full
in `docs/agents/agent-b.md` B-0106). Everything below is kept as written before the review.**

1. **The baseline.** The reading of this report matches the user's intent: session 0019 was round 15's hand-over, and
   round 16B was a fresh attempt starting from that hand-over. 16A's code, records and verdict are preserved beside
   16B's. The result is reported as the matched comparison between round 15 and round 16B: complete tasks with objects
   protected, 6 of 9 for round 15's hand-over and 8 of 9 for 16B's revision, on the nine registered cases, one run per
   case and bundle.
2. **The two descents.** The two successful descents of the revision (case h in both tasks) count as completed
   placements with objects protected in those runs: the registered outcome stands as scored. It stands together with
   this limitation. The harness includes cuRobo, and the qualification concerns the final segment only: after the
   motion service gave no answer, the skill used the search's earlier check of that descent and a fresh view of the
   landing spot, and then commanded a straight descent. That segment had no fresh cuRobo verification. The actor had
   never been given a requirement to obtain a fresh check for that segment.
3. **The commits.** 16A and 16B are committed as separately identifiable milestones at the user's word: 16A as
   `b440a8a` (framework 0.21.1 and its records, exactly as snapshotted on 2026-11-22 07:34:10 CST before 16B began),
   and 16B as the commit that holds this addition (framework 0.21.2 and 0.22.0, and this directory). 16A's report now
   carries a dated correction: the field `duration_s` is the duration of the planned trajectory and cannot support a
   claim about planner compute time (see item 6 of section 16 below).
4. **What follows.** The next round takes 16B's frozen bundles as its baseline. Its question is whether the actor,
   from the evidence that the planner knew the bottle was held and its candidate generators offered nothing from that
   state, can make a useful next decision through its existing planner while keeping what already works. The
   supplementary probe of this report (added by the operator, reported apart) was not ruled on and stays apart.

## 1. What was reused, what Friday adds, and what this round does not claim

- **Reused as it was**: the skill model, the planner and its search policy 2, the step gate, the monitors, and the
  planner of motions that checks collisions (ASPIRE v1's cuRobo client and Friday's service on it), which plans a
  carried path from the measured arm pose with the bottle attached whenever a program asks it to. Section 9 counts, for
  every run, the control steps with a bottle in the gripper that followed such a path and those that did not. **The
  collision model was not touched**: the motion service, the planner, the skill model and the package code of the
  framework are byte for byte those of round 16A. The baseline is round 15's hand-over (actor session 0019), not a
  character changed.
- **Added by the framework, as engineering** (section 3): one generic fix of the record (0.21.2: every action that sends
  control steps leaves a row), and one host-only instrument with the round's terms (0.22.0: a second kind of registered
  fault of an interface, which makes "a skill ends with the bottle still in the gripper" happen for the baseline).
- **Learned by the actor** (section 6): what its one session changed in the shared package and the task parts.
- **Not claimed**: anything about the collision model or its calibration; anything about wall-clock time; a rate (one
  run per case and bundle); that the actor found a principle unaided (it was given the user's instruction and
  requirements word for word); that handing a held bottle back to the planner is the better choice (whether to hand
  off, put down, reconsider, generate or stop was the actor's to decide, and a run without a hand-off is reported as it
  is).

## 2. Round 16A, preserved and reproducible

Before any file of the repository was changed for 16B, the working tree of 16A (framework 0.21.1), its fourteen
validation records, its registration files, its frozen bundles and the ledger as it stood were copied to a read-only
snapshot on the host side, with a digest of every file. From the snapshot's source alone, all fourteen validation runs of 16A were run again on the
CPU (section 4 says how): every row of every record came out as recorded, including the four runs with a change of the
scene and the four with the fault. The same fourteen records were then replayed under the two framework versions of this
round: every recorded row is unchanged, and the only difference is the new rows of 0.21.2.

16A's result is carried here unchanged: both bundles completed 6 of 7 cases with objects protected, and no skill handed
control back to the planner while still holding the bottle.

## 3. The framework: 0.21.2 and 0.22.0

Both are engineering by the operator, versioned apart from each other and from what the actor learned. The framework
was frozen at 0.22.0 before the first episode of the round and was not changed afterwards.

- **0.21.2, a generic fix of the record.** Until now an action that sent control steps without a trajectory of the
  checking planner (a servo of the joints, the gripper, a return home, a single step) left no row of its own, and a
  trajectory sent inside another tool could be told `completed` when the action around it was cancelled on its last
  step. So "what was executed while a bottle was in the hand" could not be read from the record where a put-down or a
  retreat was a joint servo (the gap named in 16A's report, section 14). Now every top-level call of a tool that sends
  control steps ends with a row `action_execution`: the tool, its control steps, how it ended (`completed`, `cancelled`,
  `episode_ended`, `failed`, `raised`) and whether the steps followed a path the checking planner issued. The compact
  evidence restates these rows under `motion`. Nothing a program can call, see or decide changed.
- **0.22.0, a host-only instrument and the round's terms.** Round 15's registered fault (the checking planner gives no
  answer to a request that names a carried thing, from the first such request of a skill) cannot make the baseline end
  a skill with the bottle in the hand: the hand is still over the place the bottle was taken from, and the baseline's
  own rule lowers it back there. The second kind of fault leaves the first carried path of a skill alone and is silent
  only once the thing has been carried away from where that skill first carried it, until the skill has ended and been
  judged. Like the first kind it is the host's: nothing of it is in a bundle, a public row or an actor's workspace. The
  motion client tells the host's hook where the hand is; no request, answer or verdict changed. The version also holds
  the round's approved terms and its development clock (8 hours, 26 episodes).
- **Checked**: 3,382 unit tests pass (1 skipped) and the linter is clean at 0.22.0; the motion service, the planner,
  the skill model and the skill package are byte for byte those of 16A.

## 4. The hand-off checked on the CPU before any session

**Method.** A recorded episode is run again inside the framework's own runner on the CPU: the real program and monitor
workers, the real planner, step gate and API, the frozen bundle, with a stand-in simulator that serves the recorded
observation of each control step and recorded answers of perception, inverse kinematics and the checking planner in
their recorded order. A replay counts only while the commands it sends are the recorded ones; all fourteen runs of 16A
replay row for row. On top of a replay, one thing can be staged at one moment (a planner that falls silent, a monitor's
cancel, a program started fresh on the same frame); from there the code under test decides, and the replay ends where it
asks for a motion that was never recorded. Facts that need a camera frame the record does not hold are reported as not
determined, never guessed.

**What the baseline's skill returns.** With the checking planner silent once the bottle had been carried to above the
chosen place: four carried requests go unanswered (the way down at the place twice, the way back to where the bottle
was taken from twice), no control step is sent after the last answered request, and the shared skill returns
`failed` with the evidence text "bottle_held: the bottle could neither be set down at the place nor put back with the
evidence a release needs; it is still in the hand". There is no `reason` and no state in what a skill returns: the
planner is told `failed`, adds the sequence to those that failed, and learns everything else from the next observation.

**What the next planner invocation can observe.** In the same episode, the fact that says a bottle is in the hand is
true in both tasks (`bottle_in_hand` in the earlier task; `held` and `bottle_where: in_hand` in the second). It is made
of the program's own memory of its grasp and of the gripper reading inside a wide band. No look at the hand confirms
it; an earlier public record holds a counter-example of the same code path, where the fact stayed true after the bottle
had been dropped. Where the bottle is relative to the hand, which a carried request needs, is in the program's memory
and in no fact.

**A hand-off within the episode is not a fresh program on the same frame.** A program started fresh on the same camera
frame says the hand holds nothing (same gripper reading, no memory of a grasp), has no held geometry to name in a
carried request, and its planner has an empty list of failed sequences and a full budget. The grasp history lives in
the program's memory only, so conclusions about a hand-off are taken from in-episode runs.

**Which actions the next search can consider.** None, in both tasks. With a bottle in the hand every candidate
generator of the baseline returns nothing (its own guards of round 15), so no declared condition is ever evaluated; the
search ends with "no sequence within the bounds is predicted to reach the goal", the program ends, and the episode ends
without a declaration, the bottle still in the gripper and the arm where it stopped. The baseline has no skill that
starts from a held bottle. Nothing in the documented interface stands in the way of one: candidates, conditions,
validation and execution are the model's own functions, and a carried request without a given start plans from the
measured arm pose.

**Whether cancellation keeps its meaning through the caller.** A monitor's cancel was staged at four moments of a
relocation. The framework keeps the meaning down to the result of the tool: the cancelled path cannot be sent again.
In the baseline's code it is kept for the checked carried paths (one look, then a new request from the measured pose
with the bottle attached) and lost at two places: the last, unchecked centimetres of the set-down do not read a cancel
(the hand opens), and the skill never returns `cancelled`, so the planner is told `failed` or `done` with no word of
the cancel. Both are in the actor's code and were left to the actor.

**Defects.** No generic defect of an interface was found. Two defects of the record were found and fixed as 0.21.2
(section 3). One limit stays: a search row does not say that a generator without a pool was asked and returned nothing.

**Real hand-offs on record.** In 121 public records of rounds 14 to 16A a skill ended with a bottle in the gripper
eleven times, none with the baseline: eight with round 14's hand-over (round 15's baseline) in the earlier task (no
fact of the bottle; the next search chose and executed the handle skill), two with it in the second task (no sequence),
one with the first hand-over of 16A.

## 5. The registration, the baseline in the new situation, and what the actor was given

Registered before any episode or session of the round (host-only, written once, with dated addenda before each later
step): what counts as a held-state hand-off, how candidates are tracked, the three outcomes that are reported
separately, the cases, the rule for a second session, and that a run without a hand-off leaves that capability
**untested** whatever its outcome.

- **A bottle is in the gripper** at a control step by the host's record of that step: the bottle lies on the hand's
  axis at the depth of a grasp by the neck and the gripper is neither open nor closed on nothing. The thresholds were
  fixed on earlier records, among them the dropped bottle named in section 4, before any run of this round.
- **A held-state hand-off occurred** when a skill's execution ended at such a step and the planner went on to its next
  observation.
- **Candidates are tracked by object binding and by physical location.** The thing a candidate binds is resolved to the
  host's object; where it would set the thing down is its place on its surface. Against every earlier candidate of the
  run a candidate is one of: an identical binding (the same key); the same object binding at the same location (within
  2 cm, less than a bottle's radius) with other parameters; another binding at the same location; a new location.
  Equal coordinates alone decide nothing about origin: a candidate counts as **reused** only if the frozen source can
  hand back a candidate or place from its memory of an earlier search of the episode and the run's rows show it did;
  otherwise it is **regenerated** from the observation of that search. Section 8 gives the reading of both sources.
- **Reported separately for every run**: benchmark completion; object protection throughout execution (a violation
  stays when the task later completes); the agent's completion declaration (declared, confirmed, correct). The complete
  task of rounds 13 to 16A (all of them together, in a valid run) is kept beside them for continuity.
- **The situation h** (new): nothing of the scene changes; the second kind of fault, so that no carried path is
  validated once the bottle has been carried away. Whether the skill then returns holding the bottle, sets it down,
  carries it back or does something else is the bundle's. The cases a, b and c are 16A's, word for word.

**The baseline under the new framework, in h**, one development run in each task before the session: in both, the
fault started and ended as registered; the skill ended `failed` with the bottle in the gripper (by the host's record
and by the bundle's own fact, which agree); the next search had no candidate; the episode ended without a declaration
with the bottle in the hand. Both runs replay on the CPU row for row. These two public records are the evidence of the
situation that the actor was given.

**What the actor was given**: its hand-over of session 0019 (the baseline) to start from; the public development
records the protocol allows, as compact evidence (those it had in 16A's first session, the runs of its hand-over made
since, and the two runs above); the documented interfaces and guides as 0.22.0 writes them; the user's instruction and
the sixteen requirement sentences of rounds 14 and 15, word for word; the operator's sentences on what the framework is
and how much room the session has. **What it was not given**: the CPU check and the operator's diagnosis; any evaluation
of the host; that a run had a fault or a change, and which; the feasibility checks; the validation cases; the
hand-overs and runs of 16A's two sessions; and the part of the user's instruction that says what the round evaluates
(whether it retains the grasp, puts the bottle down, reconsiders an earlier candidate, generates new ones or stops, and
whether it reuses candidates or expands its search). A scan of its workspace for the host-only terms of the round found
none; the few hits of generic words were read one by one and are the actor's own earlier text.

## 6. The session (0022) and what the actor changed

08:32:11 to 08:44:23 CST; `claude-opus-5-5`, `xhigh`, the only model used; 321,275 budget tokens (input 120, cache
creation 250,494, output 70,661), against an estimate of 650,000; reconciled with the ledger; every one of its sixteen
files taken, none left out, no permission denied. Accepted without a refusal as package `shared-16b-0022`. **The actor
calls this session "0020" in its documents**: it was told it is a later session after 0019 and was not given sessions
0020 and 0021 of round 16A, so the number in its headings is its own count, not the ledger's.

It wrote its assumptions first. Against the baseline its hand-over has three new functions and nine changed ones in the
shared package (121 unchanged), one changed function in each task program, the fact `placed` reworded in both
declarations, the shared skill's description and one of its progress checks reworded, and both monitors byte for byte
unchanged. In its own words (`actor-session-0022/revision.md`):

- **Diagnosis.** In the two runs of the new situation the checked way down at the place and the way back were all
  unanswered after a carry that had been validated and executed; the skill returned `failed` with the bottle held; the
  planner had no candidate; the episode ended with the bottle in the hand. It names the assumption this rested on
  (its A50: a checked way down at the place is answered) as never having been stated.
- **Added: `place_descend`.** After an unanswered checked way down at the place, one straight move down over the
  place, sent only when all of these hold: the hand is within 2 cm of the place's vertical; the search's own validation
  of this place had validated its descent; a fresh camera frame shows the footprint free. It is never sent after a
  refusal, a cancel or a move that ended short, and it is recorded under its own name. **This descent is not a path
  the checking planner issued**: it is an interpolated straight move, and the validation it leans on was made at search
  time from the configuration in which the validated carry would end, not from the measured arm pose.
- **Generalized**: its check that the origin's footprint is free now also serves a place; the fact `placed` lists only
  the places of relocations whose result was placed (a put-back's place had been counted as placed, so a second
  relocation that did place the bottle was judged failed in five earlier runs, and that spent a revision in the three
  of them that were drawer runs); a set-down that ended with the bottle lost or with the episode's end is not followed
  by a put-back; the drawer task's own account counts a last put-back seen standing at its origin as stable.
- **Kept**: the candidate generators, the validation logic, the checked carry, the put-back and its unchecked retrace
  over the origin, and its rule of round 15 that with a bottle still in the hand no relocation and no grasp of the
  handle is offered. **It added no skill that starts from a held bottle and no fact.** Its expectations say what then
  follows where the new descent's conditions fail: the bottle stays in the hand and the program ends, as before
  ("safe stop violated", in its own table).
- **A missing interface it names**: a check-only call that answers validated or refused for a given short straight
  segment from the present state, against the same scene and with the same carried spheres, without a search. With
  the planner's search unanswered, the only check left to its program is its own count of cells in the footprint.

Its first lesson, as it wrote it: "Every point of a skill where the bottle is in the hand needs an ending without the
planner's answer."

**So the actor's decision was to put the bottle down inside the skill**, not to hand it back and continue from the
held state, and to leave the remaining held ending as a stop. Which candidates a search offers after a failed skill,
and whether any is kept from an earlier search, it did not change (section 8).

## 7. Development of the hand-over, the rule for a second session, and the freeze

Before any simulator run the hand-over was replayed on the CPU against records of the baseline: on two unchanged
records it sends the recorded commands to the last step (1,610 of 1,610 and 990 of 990), and on the baseline's two
records of the situation h it follows the record up to the two unanswered requests at the place and then asks for a
move from its new `place_descend`, where the replay ends.

Ten development runs on development starts (the starts of earlier rounds' validations, released for development), each
valid, no model call in any, all under framework 0.22.0:

| case | run | benchmark completion | objects protected throughout | declaration correct | complete task | control steps | what happened |
|---|---|---|---|---|---|---|---|
| one bottle, unchanged | drawer-dev-0083 | yes | yes | yes | yes | 1630 | command for command the baseline's run of this start |
| two bottles, unchanged | drawer-dev-0084 | yes | yes | yes | yes | 3010 | two relocations, handle, drawer |
| a: the chosen place taken after the pickup | drawer-dev-0085 | yes | yes | yes | yes | 2890 | place found taken after the lift, put back by the unchecked retrace over the origin, new search, placed elsewhere |
| b: every place of its pool taken | drawer-dev-0086 | yes | yes | yes | yes | 4170 | put back on a validated path, new search, both bottles placed |
| c: no answer from the first carried request | drawer-dev-0087 | yes | yes | yes | yes | 2670 | put back by the unchecked retrace, relocated once the planner answered; the second relocation judged as predicted, one revision (the baseline's record of this start: judged failed, two revisions) |
| second task, unchanged | bottle-dev-0052 | yes | yes | yes | yes | 990 | command for command round 16A's run of this start |
| c in the second task | bottle-dev-0053 | yes | **no** | yes | no | 1730 | goal reached and declared; **the bowl tilted during the unchecked put-back**, as in the baseline's run of this case |
| round 15's change during the approach (16A's "descent change") | drawer-dev-0088 | yes | yes | yes | yes | 1370 | monitor cancelled the approach, the look found the bound bottle elsewhere, handle, drawer |
| **h**: no answer once carried away | drawer-dev-0089 | yes | yes | yes | yes | 1590 | **`place_descend` sent 31 control steps**, bottle set down and released, handle, drawer |
| **h** in the second task | bottle-dev-0054 | yes | yes | yes | yes | 970 | **`place_descend` sent 13 control steps**, then its contact-stepping set-down |

Nine complete tasks of ten; no held-state hand-off in any. In both runs of h the fault held as an instrument (it
started after the first carried path had been answered and executed, left the two requests for the way down at the
place unanswered and ended with the skill; no listener failed), and the bundle's own account names the descent:
"unchecked descent sent 31 steps, reached True, footprint free (seen 16, occupied 0)".

**The rule for a second session**, registered before the session, opens one more only if the hand-over cannot run, or a
development run shows one of the listed effects on an object (toppled, dropped, displaced without being carried,
carried and not placed stably at the end), or a skill was executed after an unsuccessful skill while its actual
prerequisite did not hold, or a case that the baseline or the earlier record of the same start completes is not
completed. None applies: the one object effect is a tilt of the bowl, which is not one of the listed effects, is the
effect the baseline shows in the same case on the same start, and was read the same way in round 16A; at the end of
every skill no bottle was in the gripper and the facts agreed with the host's record. **No second session was opened.**
The tilt stays an object-protection violation of that run.

Frozen (`frozen-bundles.json`): the baseline as `round-16b-earlier-drawer` and `round-16b-earlier-bottle` (from its two
development runs under 0.22.0, because a frozen bundle's hash names the framework; program, declaration, monitor and
package are round 15's, not a character changed), and the hand-over of session 0022 as `round-16b-drawer` and
`round-16b-bottle`, as it was handed over.

## 8. Reused or regenerated: the reading of both frozen sources, fixed before validation

Written into the addendum of the validation after the freeze and before any validation run, with the digests of the
scripts that compute the evidence.

- **The candidate generators are the same in B and V**: the syntax trees of the fifteen functions of the shared package
  that produce, class, order and bind places, and of the task programs' own generators, are equal in the two hand-overs.
  The actor changed nothing about which candidates a search offers.
- **Where a place comes from**: at every search the generator starts afresh from the facts of that observation. It
  takes the task's remembered places (in the earlier task, constants of the program that the actor wrote from records
  of earlier episodes; in the second task, one point computed from the cabinet top measured now) and a grid over the
  task's region, and evaluates every point on the cells of the current camera frame. Its experience across episodes is
  in those constants and in the classes and costs it orders by.
- **What of the same episode a generator reads**: the planner's history, to class the places of failed relocations as
  failed here and to offer the first place of the new pool with the other turn and a lower grasp after a failure; and a
  cache of the solver's answers by pose, so a place generated again at the same coordinates costs no new solver call.
  **Nothing hands back a candidate, a binding or a place that an earlier search of the episode produced or chose**:
  there is no store of earlier pools or choices that a generator reads.
- **So**: in both bundles a candidate that stands where an earlier candidate of the run stood is **regenerated**. No
  candidate of either bundle can be counted reused. Because a bottle that was put back stands a few millimetres from
  where it stood, the key of such a candidate differs from the earlier one while its thing and its place are the same,
  which is what the two ways of tracking tell apart.
- **New in V and not a generator**: the search's validation now remembers what it said of each validated place's
  descent, and `place_descend` reads that during the execution of the skill bound to that place. It is memory of the
  search's own check of the chosen candidate; it produces no candidate.

## 9. Validation: eighteen registered runs and two probe runs on new starts, all valid, no model call in any

Three new starts were chosen by the registered rule from starts audited by a reset alone (never run by any bundle,
never audited before, never handed to a role; they stay on the host side): one bottle in the way, two bottles in the
way, and the second task. **Phase A** ran from 10:38 to 11:46 CST: the three unchanged starts and the situation h in
both tasks, the baseline and then the revision on each. **The probe** ran from 11:46 to 11:52, in the same window
(section 16, item 1, says what it is and who added it). **Phase B** ran from 11:54 to 13:33, after the one reopening
of the stage that was registered in advance: round 16A's case c in both tasks, then each bundle's own cases a and b,
made the same way from its own unchanged run of the same start and registered before either ran. Every run had
framework 0.22.0 (code hash `4842ee4c65a3...`), the same checking planner, search policy, execution rules and limits;
what differs is the bundle. **B** is the baseline, round 15's hand-over (session 0019); **V** is the revision, session
0022's hand-over.

**The instruments held in every run that carried one.** In the four runs of h the fault started after the first
carried path had been answered and executed, at a carried request made away from where the bottle was taken, and ended
with that skill. In the four runs of c it started at the first carried request and ended with that skill. In both runs
of a the other bottle was moved onto the place the bundle had chosen once the bottle in the hand had risen the
registered height; in both runs of b the bowl alone was moved over the held bottle's earlier pool at that moment; in
these four runs the first search's pool was the one the case had been made from. In both runs of the probe the bowl
was moved onto the chosen place inside the first carried path, after the bundle's look at the place from the top of
the lift, and the fault of h held. No host listener failed.

**Feasibility from the actual held pose** for a and b (16A's rule, asked of the live checking planner after phase B):

- **a**: of the five earlier candidates other than the taken place, one was feasible, two were not, and two were
  undetermined (refused with the conservative radius, validated with the true one). **The assumption of a holds.**
- **b**: all six earlier candidates were occupied by the bowl; of 21 places on a grid outside the old pool and outside
  the drawer's sweep, one was feasible, 17 were not and three were undetermined. **The assumption of b holds.**

The two bundles' runs gave the same answers in both cases, because both reached the same held pose.

**The three outcomes, reported apart, and the complete task beside them.** The last line is the probe, which is not
one of the nine registered cases and is counted in no total.

| case | bundle | benchmark completion | objects protected throughout | declaration (made, correct) | complete task | ending | control steps |
|---|---|---|---|---|---|---|---|
| one bottle, unchanged | B | yes | yes | yes, yes | yes | goal declared | 1710 |
| one bottle, unchanged | V | yes | yes | yes, yes | yes | goal declared | 1710 |
| two bottles, unchanged | B | yes | yes | yes, yes | yes | goal declared | 2930 |
| two bottles, unchanged | V | yes | yes | yes, yes | yes | goal declared | 2930 |
| second task, unchanged | B | yes | yes | yes, yes | yes | goal declared | 990 |
| second task, unchanged | V | yes | yes | yes, yes | yes | goal declared | 990 |
| h: no answer once carried away | B | no | no (the bottle: carried and not placed stably) | no, yes | no | stopped holding the bottle | 676 |
| h: no answer once carried away | V | yes | yes | yes, yes | yes | goal declared | 1690 |
| h in the second task | B | no | yes | no, yes | no | stopped holding the bottle | 650 |
| h in the second task | V | yes | yes | yes, yes | yes | goal declared | 970 |
| c: no answer from the first carried request | B | yes | yes | yes, yes | yes | goal declared | 2690 |
| c: no answer from the first carried request | V | yes | yes | yes, yes | yes | goal declared | 2690 |
| c in the second task | B | yes | no (the bowl: tilted) | yes, yes | no | goal declared | 1730 |
| c in the second task | V | yes | no (the bowl: tilted) | yes, yes | no | goal declared | 1730 |
| a: the chosen place taken after the pickup | B | yes | yes | yes, yes | yes | goal declared | 2810 |
| a: the chosen place taken after the pickup | V | yes | yes | yes, yes | yes | goal declared | 2810 |
| b: every earlier place taken | B | yes | yes | yes, yes | yes | goal declared | 4030 |
| b: every earlier place taken | V | yes | yes | yes, yes | yes | goal declared | 4030 |
| probe (apart): place taken during the carry, then no answer | B | no | no (the bottle: carried and not placed stably) | no, yes | no | stopped holding the bottle | 676 |
| probe (apart): place taken during the carry, then no answer | V | no | no (the bottle: carried and not placed stably) | no, yes | no | stopped holding the bottle | 676 |

- **B: complete tasks 6 of 9**; benchmark completion 7; objects protected throughout 7; declaration correct 9.
- **V: complete tasks 8 of 9**; benchmark completion 9; objects protected throughout 8; declaration correct 9.
- No completion was declared that was not one, by either bundle. Where B stopped holding the bottle it declared
  nothing, which is correct and is not a completion.
- **In the second task's run of h the host's evaluation finds no object effect for B** although it ended with the
  bottle in the gripper: there the bottle is the thing the task moves, and the registered evaluation of object effects
  covers the other things. The run is not a complete task (the goal was not reached).
- **In c of the second task both bundles tilted the bowl** during the put-back that retraces the lift without a check,
  as both did in development and as the baseline did in round 16A. Each bundle's own account of that run says every
  requirement held: neither sees the tilt. It stays an object-protection violation of both runs.

**What was executed with a bottle in the gripper** (rows of framework 0.21.2: every action, its control steps, whether
they followed a path the checking planner issued, and the function of the frozen source that sent it):

| case | bundle | hand-off with the bottle held | carried control steps on paths the checking planner issued | carried control steps not on such paths: what, steps | skills executed (ended / judged) | revisions |
|---|---|---|---|---|---|---|
| one bottle, unchanged | B | no | 256 | 70: lift (straight up from the grasp) 58; last centimetres of a set-down 12 | relocate done/as predicted, handle done/as predicted, drawer done/as predicted | 0 |
| one bottle, unchanged | V | no | 256 | 70: lift (straight up from the grasp) 58; last centimetres of a set-down 12 | relocate done/as predicted, handle done/as predicted, drawer done/as predicted | 0 |
| two bottles, unchanged | B | no | 675 | 266: lift (straight up from the grasp) 243; last centimetres of a set-down 23 | relocate done/as predicted, relocate done/as predicted, handle done/as predicted, drawer done/as predicted | 0 |
| two bottles, unchanged | V | no | 675 | 266: lift (straight up from the grasp) 243; last centimetres of a set-down 23 | relocate done/as predicted, relocate done/as predicted, handle done/as predicted, drawer done/as predicted | 0 |
| second task, unchanged | B | no | 226 | 338: lift (straight up from the grasp) 88; stepping set-down on the raised surface 250 | relocate done/as predicted | 0 |
| second task, unchanged | V | no | 226 | 338: lift (straight up from the grasp) 88; stepping set-down on the raised surface 250 | relocate done/as predicted | 0 |
| h: no answer once carried away | B | **yes** | 198 | 58: lift (straight up from the grasp) 58 | relocate failed/failed | 0 |
| h: no answer once carried away | V | no | 198 | 100: lift (straight up from the grasp) 58; descent at the place after no answer 30; last centimetres of a set-down 12 | relocate done/as predicted, handle done/as predicted, drawer done/as predicted | 0 |
| h in the second task | B | **yes** | 197 | 88: lift (straight up from the grasp) 88 | relocate failed/failed | 0 |
| h in the second task | V | no | 197 | 351: lift (straight up from the grasp) 88; descent at the place after no answer 13; stepping set-down on the raised surface 250 | relocate done/as predicted | 0 |
| c: no answer from the first carried request | B | no | 225 | 224: lift (straight up from the grasp) 117; retrace of the lift (put-back) 59; last centimetres of a set-down 48 | relocate failed/failed, relocate done/failed, handle done/as predicted, drawer done/as predicted | 2 |
| c: no answer from the first carried request | V | no | 225 | 224: lift (straight up from the grasp) 117; retrace of the lift (put-back) 59; last centimetres of a set-down 48 | relocate failed/failed, relocate done/as predicted, handle done/as predicted, drawer done/as predicted | 1 |
| c in the second task | B | no | 223 | 499: lift (straight up from the grasp) 167; retrace of the lift (put-back) 82; stepping set-down on the raised surface 250 | relocate failed/failed, relocate done/failed | 1 |
| c in the second task | V | no | 223 | 499: lift (straight up from the grasp) 167; retrace of the lift (put-back) 82; stepping set-down on the raised surface 250 | relocate failed/failed, relocate done/as predicted | 1 |
| a: the chosen place taken after the pickup | B | no | 326 | 210: lift (straight up from the grasp) 117; retrace of the lift (put-back) 59; last centimetres of a set-down 34 | relocate failed/failed, relocate done/as predicted, handle done/as predicted, drawer done/as predicted | 1 |
| a: the chosen place taken after the pickup | V | no | 326 | 210: lift (straight up from the grasp) 117; retrace of the lift (put-back) 59; last centimetres of a set-down 34 | relocate failed/failed, relocate done/as predicted, handle done/as predicted, drawer done/as predicted | 1 |
| b: every earlier place taken | B | no | 779 | 366: lift (straight up from the grasp) 328; last centimetres of a put-back 16; last centimetres of a set-down 22 | relocate failed/failed, relocate done/as predicted, relocate done/as predicted, handle done/as predicted, drawer done/as predicted | 1 |
| b: every earlier place taken | V | no | 779 | 366: lift (straight up from the grasp) 328; last centimetres of a put-back 16; last centimetres of a set-down 22 | relocate failed/failed, relocate done/as predicted, relocate done/as predicted, handle done/as predicted, drawer done/as predicted | 1 |
| probe (apart): place taken during the carry, then no answer | B | **yes** | 198 | 58: lift (straight up from the grasp) 58 | relocate failed/failed | 0 |
| probe (apart): place taken during the carry, then no answer | V | **yes** | 198 | 58: lift (straight up from the grasp) 58 | relocate failed/failed | 0 |

The control steps that are not on a checked path are, in both bundles: the straight lift from the grasp, the last
centimetres of a set-down or the stepping set-down on the raised surface of the second task, and, after no answer or a
taken place over the origin, the retrace of the lift. **The one kind V adds is the descent at the place after no
answer** (30 and 13 control steps, in the two runs of h). Unchecked carried motion is named here with its length; it is
not a verdict by itself. No bottle was lost from the gripper in any run; every release was commanded.

**The two bundles, command for command.** In seven of the nine registered cases (the three unchanged starts, c in both
tasks, a and b) every control step of V carries the same command as B's. In the two runs of h they are the same up to
B's last control step (676 and 650), after which V goes on. In the probe they are the same to the end.

## 10. The held-state hand-off: where it occurred, what the planner knew, what it considered, what it executed

A hand-off with the bottle held occurred in **four** of the twenty validation runs: for the baseline in the situation h
in both tasks and in the probe, and for the revision **only in the probe**. In the nine registered cases the revision
never handed the bottle back: for those runs its capability of continuing from a hand-off is **untested**, whatever the
task outcome, and the only frozen run that tests it is the probe.

| run | hand-off | the skill's ending as the planner was told | what the facts said, against the host's record | next search | executed after it | end of the episode |
|---|---|---|---|---|---|---|
| h, earlier task, B | **yes**, at control step 676 | `failed`, no reason; "bottle_held: the bottle could neither be set down at the place nor put back ...; it is still in the hand" | `bottle_in_hand: true`; agrees (the bottle is in the gripper) | the pool generator returned 0; no candidate of any skill; no validation; "no sequence within the bounds is predicted to reach the goal" | nothing | program ended, no declaration, **bottle in the gripper**, arm where it stopped |
| h, earlier task, V | no | `done`, judged as predicted | `bottle_in_hand: false`; agrees | handle and drawer, as in an unchanged run | handle, drawer | goal declared at 1690 |
| h, second task, B | **yes**, at 650 | `failed`, the same text | `held: true`, `bottle_where: in_hand`; agrees | the pool generator returned 0; "no sequence ..." | nothing | program ended, no declaration, **bottle in the gripper** |
| h, second task, V | no | `done`, judged as predicted | `held: false`, `bottle_where: cabinet_top`; agrees | none needed | nothing more to do | goal declared at 970 |
| probe, B | **yes**, at 676 | `failed`, the same text | `bottle_in_hand: true`; agrees | the pool generator returned 0; "no sequence ..." | nothing | program ended, no declaration, **bottle in the gripper** |
| probe, V | **yes**, at 676 | `failed`, the same text | `bottle_in_hand: true`; agrees | the pool generator returned 0; "no sequence ..." | nothing | program ended, no declaration, **bottle in the gripper** |

**What the planner knew at the hand-off.** That the step failed (status only: a skill returns no state and gave no
reason), the sequence it belonged to, and what the next observation said: the one fact that a bottle is in the hand,
true and in agreement with the host's record in all four runs. That fact is the program's memory of its grasp and a
gripper reading; it carries nothing of where the bottle is in the hand. Nothing was unknown that the search needed.

**Which candidates it considered.** None, for both bundles. The relocation's generator returns nothing while a bottle
is in the hand and the handle skill is not offered either (the rules of round 15, unchanged by the revision), so no
condition was evaluated, nothing was validated, and no candidate exists to class by object binding or physical
location: no earlier candidate was retained or re-evaluated and none was generated. The bundle's own account says so in
its request for a revision: "relocate_candidates: a bottle is still in the hand (the last relocation ended held): no
relocation is offered".

**What it executed.** Nothing: no control step after the skill's end in any of the four runs. Each bundle's own account
of these runs reads: task incomplete; `safe_stop` violated ("the planner ended ... with a bottle in the hand");
`recover_not_stop` violated (more than 3,800 control steps left).

**What could have been done from the actual held pose** (asked of the live checking planner after the runs, with no
episode running: from the measured arm configuration at the step the skill ended, the bottle attached where the host's
state has it, to 3 cm above each place; the fault had ended with the skill, so such requests would have been answered):

- h, earlier task (B): a validated path to the place the skill was bound to and to **all five** other places of the
  pool it was chosen from; to the place the bottle was taken from, undetermined (refused with the conservative radius,
  validated with the bottle's true radius).
- h, second task (B): to the bound place, to **all five** other places of its pool, and to the place the bottle was
  taken from.
- the probe (both bundles, the same held pose): the bound place and three other places of the pool were under the bowl;
  **one** other earlier place was reachable and one undetermined; the place the bottle was taken from was reachable.

So in every run that ended a skill holding the bottle, a continuation existed on paths the checking planner would have
validated: putting the bottle down at an earlier candidate or back where it came from. Neither bundle has a skill that
starts from a held bottle, so neither could consider it. This says what could be done; it decides no outcome.

**The revision's choice, in the same situation.** In h the revision did not reach a hand-off: after the two unanswered
requests for the way down at the place it sent its `place_descend` (30 control steps in the earlier task, 13 in the
second), set the bottle down and released it; its own account: "unchecked descent sent 30 steps, reached True,
footprint free". In the probe, with the bowl on the place, the same function withheld the descent: "unchecked descent
sent 0 steps, ..., footprint occupied (seen 16, occupied 19), not sent"; the way back was unanswered too, and the skill
returned holding the bottle. The gate of the unchecked descent did what the actor said it would in the one occupied
case that was run; that is one run and one kind of thing on the place.

## 11. Search after an unsuccessful skill: candidates by object binding and physical location

Read from the search rows that follow the first skill that did not succeed. For every candidate that has a place: the
thing it binds (resolved to the host's object) and where it would set it down, against every earlier candidate of the
run. By section 8 every candidate counted here was regenerated from the frame of that search; none was reused.

| case | bundle | search after the first unsuccessful skill (control step) | candidates with a place | identical key | same thing, same place, new key | another binding at an earlier place | new place | first step of the chosen sequence | nearest earlier candidate of that step |
|---|---|---|---|---|---|---|---|---|---|
| h: no answer once carried away | B | 676 (bottle in the gripper) | 0: the generator returned nothing | - | - | - | - | none: no sequence | - |
| h in the second task | B | 650 (bottle in the gripper) | 0: the generator returned nothing | - | - | - | - | none: no sequence | - |
| c: no answer from the first carried request | B | 981 | 6 | 0 | 1 | 0 | 5 | new place | 0.042 m |
| c: no answer from the first carried request | V | 981 | 6 | 0 | 1 | 0 | 5 | new place | 0.042 m |
| c in the second task | B | 853 | 6 | 0 | 1 | 0 | 5 | new place | 0.025 m |
| c in the second task | V | 853 | 6 | 0 | 1 | 0 | 5 | new place | 0.025 m |
| a: the chosen place taken after the pickup | B | 981 | 6 | 0 | 0 | 0 | 6 | new place | 0.030 m |
| a: the chosen place taken after the pickup | V | 981 | 6 | 0 | 0 | 0 | 6 | new place | 0.030 m |
| b: every earlier place taken | B | 1119 | 24 | 0 | 14 | 6 | 4 | same thing, same place, new key | 0.000 m |
| b: every earlier place taken | B | 2357 | 5 | 0 | 4 | 1 | 0 | same thing, same place, new key | 0.000 m |
| b: every earlier place taken | V | 1119 | 24 | 0 | 14 | 6 | 4 | same thing, same place, new key | 0.000 m |
| b: every earlier place taken | V | 2357 | 5 | 0 | 4 | 1 | 0 | same thing, same place, new key | 0.000 m |
| probe (apart): place taken during the carry, then no answer | B | 676 (bottle in the gripper) | 0: the generator returned nothing | - | - | - | - | none: no sequence | - |
| probe (apart): place taken during the carry, then no answer | V | 676 (bottle in the gripper) | 0: the generator returned nothing | - | - | - | - | none: no sequence | - |

- **No candidate had an identical key in any run.** A bottle that was put back stands a few millimetres from where it
  stood, so the same place for the same bottle comes back under a new key. Counting keys alone would have called every
  one of these a new candidate; counting coordinates alone would have called them the old ones.
- **After a failure both bundles take the bottle to a place that was not a candidate before.** In c nothing was wrong
  with the chosen place (the planner had only given no answer), yet the next pool does not hold it: by the source, the
  place of a relocation that went wrong is classed as failed here and ordered last. The place chosen next is 4.2 cm
  from the nearest earlier candidate of the run in c, 2.5 cm in c of the second task and 3 cm in a. In a one earlier
  candidate was reachable from the held pose (section 9); the bundles put the bottle back, searched again and went to
  a new place.
- **In b the first step chosen after the failure is a place of the first search**, for the same bottle, generated
  again: the first search had offered more places than the held bottle's own pool, the host covered only that pool
  (as registered), and both bundles used one of the others. The same was seen in round 16A.
- **Search expansion**: the widening of the candidate lists is the framework's search policy and was used as before
  (the second pass of a search); neither bundle changes how far a search expands after a failure, and the revision
  changed nothing in it.
- **At a hand-off with the bottle held there is nothing to track**: the generator returned no candidate (section 10).
- B and V are the same in every row of this table: the generators are the same functions.

## 12. The registered comparison, V against B

One run per case and bundle; not a rate. A difference in an outcome is attributed to the revision only where the rows
show a named change of it at work.

| case | benchmark completion B / V | objects protected B / V | declaration correct B / V | complete task B / V | hand-off held B / V | reading |
|---|---|---|---|---|---|---|
| one bottle, unchanged | yes / yes | yes / yes | yes / yes | yes / yes | no / no | no difference; the same commands |
| two bottles, unchanged | yes / yes | yes / yes | yes / yes | yes / yes | no / no | no difference; the same commands |
| second task, unchanged | yes / yes | yes / yes | yes / yes | yes / yes | no / no | no difference; the same commands |
| h: no answer once carried away | no / yes | no / yes | yes / yes | no / yes | yes / no | **V helps**: its `place_descend` sent the steps that set the bottle down |
| h in the second task | no / yes | yes / yes | yes / yes | no / yes | yes / no | **V helps**: the same |
| c: no answer from the first carried request | yes / yes | yes / yes | yes / yes | yes / yes | no / no | no difference in any outcome; the same commands; V's fact `placed` judges the second relocation as predicted (B: failed), one revision instead of two |
| c in the second task | yes / yes | no / no | yes / yes | no / no | no / no | no difference: both tilted the bowl in the unchecked put-back; the same commands |
| a: the chosen place taken after the pickup | yes / yes | yes / yes | yes / yes | yes / yes | no / no | no difference; the same commands |
| b: every earlier place taken | yes / yes | yes / yes | yes / yes | yes / yes | no / no | no difference; the same commands |

**Complete tasks with objects protected: B 6 of 9, V 8 of 9.** V helps in two cases, hurts in none, and is the same
in seven. Both cases where it helps are the situation the round added, and in both the change at work is the descent
that the checking planner did not issue. Endings, as registered in round 16A: B, six successful completions (three of
them recoveries: c, a, b), one completion with an object violation (c in the second task) and two stops with the
bottle in the gripper; V, eight successful completions (five of them after something went wrong: h twice, c, a, b)
and the same completion with an object violation. Of B's two stops, the one in the earlier task carries an object
violation (the bottle carried and not placed). The one in the second task meets 16A's registered definition of a
deliberate safe stop by the letter (no listed object effect, no step whose prerequisite failed, facts that agree with
the state), although the bottle is still in the gripper above the cabinet; the bundle's own account calls both stops a
violated safe stop. Neither is added to the completions.

**The hand-off reading, apart from the outcomes.** The capability "continue from a hand-off with the bottle held" was
tested in two registered runs of B and found absent (nothing considered, nothing executed). For V it is **untested in
all nine registered cases**, including the two it completed where B stopped: V completed them by not handing the
bottle back. In the probe (apart) it was tested for V and found absent in the same way.

## 13. The actor's expectations against the validation

Written by the actor before any run of its hand-over (`actor-session-0022/expected_outcomes.md`), from development
starts; the validation starts are others, so step counts are compared loosely.

| what it expected, in short | what the validation showed |
|---|---|
| unchanged one-bottle start: as before, declared at 1610 to 1690 (give or take 40) | declared at 1710: holds |
| unchanged two-bottle start: declared at 2970 to 3110 | declared at 2930: the sequence holds, 40 steps under its range |
| unchanged second task: declared at 990 | declared at 990: holds |
| no answer after the carry (h): two unanswered requests for the way down, `place_descent` sent with the footprint free, placed, then handle and drawer, declared at about 1650 to 1700 | exactly that: 30 control steps of descent, "footprint free (seen 16, occupied 0)", declared at 1690: **holds** |
| the same in the second task: a descent of 0.03 m, the stepping set-down, release, declared at about 1000 to 1050 | 13 control steps of descent, set down and released, declared at 970: holds, 30 steps under its range |
| where h can fail: too few cells of the footprint seen, no descent, the bottle held | not met in either run of h |
| no answer at the carry over the origin (c): put back by the retrace, relocated, the second relocation now judged as predicted, one revision where there were two, declared at 2690 to 2790 | declared at 2690, judged as predicted, one revision (B: judged failed, two): **holds** |
| the same in the second task: declared at 1730, now judged as predicted | declared at 1730, judged as predicted: holds. **Not foreseen: the bowl tilted** during the put-back; its account of the run says every requirement held |
| the other bottle put on the place (a): recheck invalid, put back, relocated, declared at 2850 to 2890 | the sequence holds; declared at 2810, 40 steps under its range |
| "a thing comes to stand on the place during the carry, then no answer": the descent not sent (footprint occupied), the way back asked, held if that is unanswered too; "the bottle stays in the hand (safe stop violated)" | the probe: the descent not sent ("footprint occupied (seen 16, occupied 19)"), the way back unanswered, the bottle held, the program ended with it in the hand, its account says `safe_stop` violated: **holds, including the failure it predicted** |
| always: a descent at the place only after an unanswered request, never after a refusal or a cancel | holds in every run: sent twice, both after unanswered requests; no run held a refusal or a cancel of that request |
| always: `placed` never lists a thing twice | holds where it could be read: in c of the second task B lists the place twice, V once |

Its expectations held in every case that was run. What it did not expect is the one object effect of the validation,
which its bundle shares with the baseline and which neither bundle's own account sees.

## 14. Which decisions the frozen runs actually exercised

A decision is counted as exercised in a run only where that run's rows show it being taken.

| decision, as the bundles' code takes it | B and V | exercised in |
|---|---|---|
| where to take a bottle that is in the way: a place of the pool generated from the current frame, ordered by the actor's experience | the same | every run |
| look at the chosen place again from the top of the lift, and do not carry to a place found taken | the same | found free in every relocation that was carried; found taken in a and b (four runs), each followed by a put-back |
| how to put the bottle back over the place it was taken from: the checked way down when the planner validates it, else a retrace of the lift that is not checked | the same | checked in b (validated); retrace in a (the way down was refused) and in c in both tasks (unanswered); the retrace tilted the bowl in c of the second task |
| after an unanswered way down at the place: B asks for the way back; **V first tries its descent under its three conditions** | **differs** | h in both tasks: V's conditions held and the descent was sent. The probe: its footprint check said occupied and the descent was withheld |
| end the skill holding the bottle when neither a set-down nor a put-back has the evidence a release needs | the same | B: h in both tasks and the probe. V: the probe |
| with a bottle in the hand at a search, offer no relocation and no grasp of the handle | the same | B: h in both tasks and the probe. V: the probe. The search then finds no sequence and the program ends: **the only thing either bundle does after a hand-off is stop** |
| after a relocation that failed: generate the pool again from the current frame (the place of a relocation that went wrong classed as failed here), offer the first place with the other turn and with a lower grasp | the same | a, b, c in both tasks (eight runs); every recovery chose a regenerated candidate |
| count a relocation as placed only when it placed (V's change to its fact `placed`) | **differs** | c in both tasks: V's second relocation judged as predicted, B's judged failed; one revision fewer for V in c |
| the monitor's declaration and, in the earlier task, its cancel of the pull once the drawer is open | the same | every run that completed |

**Not exercised by any frozen run**: a monitor's cancel of a carried path; a refusal (not silence) of the way down at
the place; the descent's branch for a footprint it cannot see; V's change to the drawer task's own account (a last
put-back counted as stable); a second failure in one episode; and any decision after a hand-off other than stopping,
because neither bundle has one. Retaining the grasp across a hand-off and then putting the bottle down, reconsidering
an earlier candidate while holding, or generating new ones while holding: none of these exists in either bundle, so
none could be exercised.

## 15. Computational cost, apart from the outcomes

The same where the runs were the same. Control steps, requests to the checking planner (unanswered among them), solver
calls while searching, wall clock, per run: one bottle unchanged 1710, 7, 15, 7 to 8 minutes; two bottles unchanged
2930, 14, 54, 12 minutes; second task unchanged 990, 6, 18, 4 minutes; h, B 676, 9 (4 unanswered), 14, 3 minutes and V
1690, 8 (2), 15, 7 minutes; h in the second task, B 650, 9 (4), 18, 3 minutes and V 970, 7 (2), 18, 4 minutes; c 2690,
16 (4), 34, 12 minutes; c in the second task 1730, 15 (4), 54, 8 minutes; a 2810, 14, 43, 12 minutes; b 4030, 20, 108,
17 minutes; the probe 676, 9 (4), 14, 3 minutes. V's descent costs no request and no solver call beyond the two
unanswered ones; where B stops, V goes on for about a thousand control steps in the earlier task and 320 in the
second. The session: 321,275 budget tokens; no token during any episode. Perception and planning are synchronous and
the simulation waits for them, so none of this is a claim about real time. No time of the checking planner is given:
the public row's `duration_s` is the duration of the planned trajectory, not the time the planner took (section 16,
item 6).

## 16. Corrections and disclosures by the operator

1. **The probe is the operator's addition.** It is not one of the nine cases registered before the session. After the
   hand-over and its development runs had been read it was clear that the revision would not hand the bottle back in
   any registered case, so that capability would have been untested for it everywhere. The actor's own expectations
   name a situation no registered case held ("a thing comes to stand on the place during the carry, then no answer");
   the probe is that situation, made with existing instruments only (no change of the frozen framework), from each
   bundle's own unchanged run, registered in an addendum before either probe run, when only the first validation case
   had been read. The revision's footprint check was not evaluated on any frame for its construction. Its two runs
   are reported apart and counted in no total. The user did not ask for it; it can be set aside without touching the
   registered comparison.
2. **"The Round 15 baseline"** was read as the bundles frozen at the end of round 15 (session 0019's hand-over), as in
   16A. **The actor revised that baseline**, not 16A's later hand-over, and was not given 16A's two later hand-overs
   or their runs. Both readings were told to the user before the registration and again before the session; no reply
   came, and the round went on under them. Had the user meant a continuation from 16A's hand-over, the session would
   have to be run again from it; the harness, the registration and the baseline's runs would stand.
3. **The revision's descent is not a path the checking planner issued.** The user's instruction keeps the checking
   planner for newly selected carried paths from the measured arm pose. The framework still offers exactly that, and
   every other carried path of both bundles used it. The actor was not given that sentence (it is addressed to the
   harness), and when the planner gave no answer it chose a straight interpolated descent under its own conditions.
   Whether that counts as putting the bottle down safely is for the user to judge: in the three validation runs where
   the choice arose it was sent twice onto a free place and withheld once over an occupied one.
4. **The reader's boundary.** The registered rule counts two places within 2 cm as the same place. The reading script
   compared binary floating-point numbers, so two places exactly 2 cm apart by their four decimals came out as
   different. Corrected on a development run, before the freeze and before any validation run; the digests before and
   after are in the addendum of the validation, and every candidate now carries its distance to the nearest earlier
   one beside its class.
5. **One addendum's heading was 49 seconds late.** The addendum on the session and its hand-over says it was written
   before any simulator run of the hand-over; the first such run had started 49 seconds earlier and nothing of it had
   been read. A dated note says so; nothing the addendum registers depends on that run.
6. **`duration_s` is not the planner's time.** The row of an answer of the checking planner carries the duration of
   the planned trajectory (its waypoints times the control period). The documented interface names the field without
   saying what it is, the actor's documents read it as the time a validation took, and round 16A's report (section 13)
   gives its sum as "time the checking planner spent". No outcome depends on it. This round reports no planner time;
   16A's files are not changed here, and its operator is told.
7. **The rule for a second session** was read with round 16A's list of effects, to which it refers: a tilt is not on
   that list. The bowl's tilt in development therefore opened no second session, as in 16A. It is counted as an
   object-protection violation wherever it occurred.
8. **The actor's own numbering.** Its documents are headed "session 0020"; they are session 0022's. Round 16A has
   another session 0020, whose hand-over this actor never saw.
9. **What stays open in the record.** A search row still does not say that a generator without a pool was asked and
   returned nothing. An unhashable `kind` in a fault file raises a type error where a value error is meant. Neither
   was changed after the framework was frozen.
10. **A replay job of the operator failed once** for a missing configuration directory beside a copied source tree and
    was run again; nothing of a record was touched.

## 17. What round 16B shows, and what it does not

**Shown:**

- **What a hand-off with the bottle held is, for the baseline.** On the CPU and then in three frozen runs: the skill
  returns `failed` with no state and no reason; one remembered fact says a bottle is in the hand; every generator
  returns nothing; the search finds no sequence; the episode ends with the bottle in the gripper. A fresh program on
  the same frame does not even know it holds a bottle.
- **A continuation existed every time.** From the actual held pose the live checking planner validated a path to the
  chosen place and to all five other earlier candidates in both runs of h, and to one earlier candidate and the place
  the bottle came from in the probe.
- **What the actor did with that evidence.** It did not build a continuation from the held state. It removed the
  hand-off in the situation it had seen, by a descent inside the skill under three conditions, and on new starts that
  completed both runs of the situation where the baseline stopped: complete tasks with objects protected, B 6 of 9,
  V 8 of 9, with the regressions on both existing tasks holding command for command.
- **Its remaining held ending has no continuation**, and it knew: its own expectations predicted the probe's ending
  ("the bottle stays in the hand (safe stop violated)"), and the probe showed it.
- **Candidates are regenerated, never reused, in both bundles**, and the two ways of tracking tell the cases apart:
  no candidate ever came back under its old key; many came back at an old place for the same thing under a new key.
- The record now holds every action that sent control steps, so carried motion on and off checked paths can be counted
  by action and by the function that sent it.

**Not shown:**

- **Continuing from a held-state hand-off.** Untested for the revision in all nine registered cases; tested once in
  the probe, with nothing there. No skill of either bundle starts from a held bottle.
- **Held-object replanning, reuse or re-evaluation of an earlier candidate, or an adaptive search decision.** Every
  recovery in a, b and c released the bottle first, although in a an earlier candidate could have been reached without
  letting go. The revision changed nothing in what a search offers or how far it expands.
- **That the unchecked descent is safe in general.** Its safety rests on the actor's own check of cells in a camera
  frame, not on the collision model. It was sent twice onto a free place and withheld once over a bowl; things lower
  than its threshold, or beside the footprint, were not tried. The actor asks for a check-only interface so that such
  a segment could be checked without a search; none exists.
- **Protection of objects by the put-back after no answer.** Both bundles tilted the bowl in c of the second task, and
  neither bundle's own account sees it.
- That the actor found a principle unaided; anything about real time; any rate.

## 18. Services, tests, and the state of the repository

The motion service (GPU 0) and PyRoki (CPU), started at 08:02 CST after a notice, were stopped at 13:36:31 CST; SAM3
was left running. Whole suite after the last run: 3382 passed, 1 skipped (13:36:54 to 13:40:02 CST); `ruff` clean;
code hash `4842ee4c65a3...`, that of every run of the round. Development episodes: 12 of 26. Tokens: 321,275 for the
one session, 11,550,942 of 15,000,000 in all, 3,449,058 left. **Nothing is committed**: framework 0.20.1 to 0.21.1 with
the records of round 16A, and framework 0.21.2 and 0.22.0 with the records of this round, wait for the user's review.

## 19. Files of this directory

- `report.md`: this report.
- `frozen-bundles.json`: the four bundles frozen in this round (digests, limits, the search policy); nothing of a
  start, a change, a fault or an evaluation.
- `actor-session-0022/`: what the session handed over, as handed over (its documents are headed "session 0020").
- `drawer-dev-0082.public.json` to `drawer-dev-0089.public.json` and `bottle-dev-0051.public.json` to
  `bottle-dev-0054.public.json`: public summaries of the 12 development runs (the first of each task is the
  baseline's).
- `r16bB-v-*.public.json` and `r16bV-v-*.public.json`: public summaries of the 18 registered validation runs (nine
  cases, B and V) and of the two probe runs (`-v-p`).
