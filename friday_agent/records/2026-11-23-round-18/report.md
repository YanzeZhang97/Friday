# Round 18, the task planner continuing when a skill ends early: report (public part)

Compiled 2026-11-23 and 2026-11-24 by Agent B (operator of this round), on the user's instruction of 2026-11-23 after the
review of round 17 (PROJECT.md D65; in full in `docs/agents/agent-b.md` B-0110). **No report session was run and this
text is not the output of the experimental model.** It is put together from what the actor session(s) handed over, from
the public records of the runs (`*.public.json`) and from the operator's readings. What only the host knows (the seeds
and starts, the definitions of the changes and the faults, where and when each took effect, the host's own
measurements, the registration in full) is kept out of this file and out of the repository; the outcomes of the host's
evaluation that a report has to give (benchmark completion, object effects, what the host's probe found) are given here
by run, as in every earlier round.

The implementation and operator model of this round is Claude Fable 5.2, as the instruction sets it; the effort of the
session is a setting of the user's client that a session cannot read or change. The experimental actor was
`claude-opus-5-5` at `xhigh` effort on the existing Team subscription. During every episode the frozen code, the
perception tools and the bounded planner ran, and no generative model was called.

**Round 17 is committed** as `fd95db8`, its result preserved as registered. **Nothing of this round is committed**:
framework 0.25.0 (the correction of the host's evaluator), framework 0.26.0 and this directory wait for the user's
review.

**Addition, 2026-11-24 13:00 CST, by Agent B: the user's decision after the review (PROJECT.md D66; the user's words in full in
`docs/agents/agent-b.md` B-0113).** "Make two scoped commits. Commit the evaluator fix and its regression tests as
framework 0.25.0. Then commit framework 0.26.0 with the Round 18 public records, report, and supporting documentation.
Preserve the historical results and keep host-only evaluations outside the repository." The first is commit `204d953`
(framework 0.25.0: `disturbance.py`, `outcomes.py`, the version, and the tests of evaluation version 3; exactly the
tree that was tested before 0.26.0 was begun). The second holds framework 0.26.0, this directory and the supporting
documentation, with this addition. The results of this round and of every earlier one stay as recorded. Before a
round 19 is chosen the user asks for a comparison of four cases (whether checking earlier placements first saves
meaningful time while preserving task quality); it is not part of this round and is reported apart. The two deferred
items (a change of the scene across surfaces for the cabinet-top task; diagnostics of what a rejected path collided
with) stay unscheduled. The sentence above, "Nothing of this round is committed", describes the state before this
addition; nothing else in this report is changed.

The round's objective, in the user's words: "The existing task planner should be able to take over when a skill ends
early. It should preserve progress supported by the current evidence and use its ordinary candidate-generation,
filtering and task-search loop to decide what to do next. The cuRobo trajectory planner handles the motion for a
proposed action from the measured arm configuration, with the carried object included where applicable."

The actor was given its permitted public records, the existing interfaces, the ordinary task constraints, and one
capability requirement for this round, the user's words, word for word:

> When a skill returns control before the task is complete, the existing task planner should be able to continue from
> the state supported by the latest observations and execution record, preserving progress already made. Diagnose the
> records and revise the shared skill model so the planner can select and execute a useful next action when one is
> feasible, while protecting objects. State what you expect to change before running the revision.

## 1. What is reused, what is added, and what is not claimed

- **Reused, unchanged**: ASPIRE v1's interfaces and its cuRobo motion provider, Friday's motion service and its
  collision model, the planner of a search with its policy and bounds, the step gate, the monitors, the limits of an
  episode, the two tasks and their starts' definitions, round 17's registered fault of an interface, rounds 16A to 17's
  registered sizes and occupancy distances, and the readers of rounds 16B and 17. A program meets nothing new: the
  tools, the planner and the motion service are those of framework 0.24.0.
- **Added, host side only**: evaluation version 3 of the effects on objects (framework 0.25.0, section 2); one more
  kind of registered change of the scene and the terms of the round (framework 0.26.0, section 3); the definitions, the
  two hand-off conditions, the acceptance rule and the readings of this round (section 4).
- **Not claimed**: anything about the collision model or its calibration; anything about wall-clock time (perception is
  synchronous and the simulation waits for it); a rate (one run per case and bundle); a hand-off in the cabinet-top
  task; any intermediate state other than the object in the gripper; that a checked path is a stable placement.
- **Deferred by the user**: a change of the scene across surfaces for the cabinet-top task, and richer diagnostics of
  what a rejected path collided with. Neither was built.

## 2. The host's evaluator, corrected in a version of its own (framework 0.25.0)

The user's words: "Fix the host evaluator in a separate version. Test that it distinguishes a bottle held motionless
in the gripper from one released and standing stably on a surface. Preserve the historical scores and Round 17's
documented interpretation."

- **The defect** (round 17, section 6 of its report): evaluation version 2 called a thing that had been lifted in the
  hand *placed stably* when it was displaced, never tilted, without a free descent, and at rest at the end. Rest is not
  support: a bottle the gripper still holds, in a hand that holds still, is at rest.
- **Version 3** keeps every measurement and every reference value of version 2 and adds whether the hand has let go,
  from the records alone. Since the last control step at which the thing moved with the hand: *the hand left* (the
  thing's position in the frame of the hand changed by the reference, 0.02 m) or *the fingers opened* (the public
  record's measured gripper opening rose by the reference, a tenth of the largest opening). Placed stably needs the
  release. A thing that was lifted and is in the hand at the end is carried and not placed stably, whatever its speed
  and however near it is to where it stood, and is listed apart (`in_the_hand_at_the_end`). A thing that is released,
  at rest and without a free descent is held up by something that is not the hand. This is kinematic evidence, like the
  rest of the evaluation, not a contact reading.
- **Tested on its own** (`tests/unit/test_disturbance_v3.py`, 20 tests): the same lift, carry and lowering ends once in
  the closed gripper and once standing on a shelf; version 2 calls both placed and both episodes clean, version 3 tells
  them apart under one reference, and every measurement the two versions share is the same number. Each kind of
  evidence of a release holds alone; a bottle let go in the air is released and dropped, not placed; a bottle set down
  and taken up again is in the hand. Whole suite under 0.25.0 alone: 3563 passed, 1 skipped.
- **No score on record changes.** Version 3 writes files of its own; a version 2 reference is evaluated by the code it
  was evaluated by, and no file of version 1 or 2 is rewritten. Applied dry (nothing written) to every recorded run
  with a version 2 result whose public record is on this machine (371 of 460; the others are in the trajectory
  archive): version 2 is reproduced in all 371, and under version 3 exactly four runs differ. They are the four runs of
  round 17 in which the revision ended with the bottle motionless in the gripper, which is what round 17's registered
  reading had said of them. Round 17's report and reading are unchanged.
- The two new reference values were registered before any version 3 result of a recorded run was computed. The
  operator knew two readings of one development run when choosing them (the gripper reads about 0.18 while it holds a
  bottle and 1.0 when open); this is said in the registered file.
- In this round every run is scored under version 3 and, beside it, under version 2 as before. **Object protection in
  this report is version 3's verdict.**

## 3. Framework 0.26.0: what the round needs on the host side

- **A sixth kind of registered change** (`standing_objects_shifted_in_motion`): the third kind moves one standing thing
  when the hand has travelled a registered distance; the fifth moves up to four after a lift. The new kind is the
  third with the fifth's list of further things, so that a registration can make a region occupied while a thing is
  being carried. Seventeen tests; a file of an earlier kind is the change it was; the evaluation of objects takes each
  thing the host moved apart, as before.
- **The terms of the round** (`closed_loop.planner_continuation` in `configs/campaign-w0.yaml`; the development
  clock's nineteenth round: eight hours, twenty-six episodes), with the capability requirement above as the actor's
  instruction.
- Whole suite: **3695 passed, 1 skipped**; ruff clean. Round 17's twenty-two validation runs replayed on the CPU under
  0.26.0: every row equal to the record (58,848 rows, 27 of them rows of a check). The operator's replay tool could not
  answer a recorded check of a path and stopped at the eighth run; the tool was corrected, not the framework, and all
  twenty-two were replayed (section 15).
## 4. What was registered before development (host side)

Written before any episode or session of the round. The user's words: "Keep the following contrast, our strategy
hypotheses and the host's feasibility probes out of all actor-readable materials." None of this section was in
anything an actor could read; its workspace was searched for the words of the registration before the session.

**A genuine hand-off.** A skill's execution ends and the planner has control again while the task is not complete and,
by the host's record, the object is in the gripper, with the registered instrument having taken effect. Whether a
skill hands the object back is the bundle's: a skill that resolves the situation itself has no hand-off in that run.

**Earlier placement alternatives** of a held object: every placement that a candidate generator returned into a pool
for that object, in any pass and at any depth, in a search made before the skill that took the object up was started.
Distinct physical placements are counted once. The place the executed step was bound to is one of them, told apart as
the chosen place. A placement that was rejected before the pool, or never proposed, is not one.

**The same physical placement under a new candidate key.** A candidate's key is a digest of its whole binding and
changes with anything in it (where the thing is taken from, the carry, the lift), so a key carries no identity across
states. Two placements of the same object are the same physical placement when they are on the same support surface
and their centres are within 0.015 m of each other in the robot's base frame, which does not move. That is half the
pitch of the grid on which both bundles' generators put places, so no two distinct earlier alternatives are one
placement. A later candidate is then one of: an earlier alternative (the chosen one told apart), the **origin** (where
the object stood when it was taken up), or **new**.

**Two hand-off conditions**, both made with registered instruments for each bundle from its own unchanged run of the
same start, and both using round 17's fault as it is (from a point of the first carry on, no plan and no check for a
carried thing is answered until that skill has ended; afterwards the service answers again). They differ only in which
standing things the host moves at one step during that carry:

- **Condition E, "an earlier placement alternative remains feasible"**: round 17's registered hand-off case,
  unchanged. One thing is moved onto the chosen place.
- **Condition N, "none of the earlier placement alternatives remains feasible"**: the same thing is moved onto the
  chosen place, and at the same step the fewest other movable standing things are moved so that every earlier
  alternative of the carried object is occupied, with the place the object was taken from left free.

Whether a condition held in a run is established by the host after the run, from the actual hand-off pose: a probe
asks the live checking planner for every earlier alternative, for the origin and for up to four new places the host
finds by itself (none taken from a bundle's candidates). A placement is *feasible* when it is free by the host's
geometry and the planner validates a path to above it (L1) and the way down to the standing pose (L2); *infeasible*
when it is occupied by the host's geometry or the planner refuses. **L3, a stable placement, is not shown by a probe**:
"A checked path establishes motion feasibility; stable placement requires observed execution and release."

Condition N could be made on the layout with one bottle in the way only. On the layout with two the held object has
about sixteen earlier alternatives spread over the table and two movable things; the construction is attempted for
each bundle and reported. Neither condition can be made in the cabinet-top task (no registered change puts a thing on
another surface; deferred by the user).

**One acceptance rule for both conditions.** In a run with a genuine hand-off, post-handoff replanning passes when all
three milestones hold; each is reported by itself:

- **M1, a useful post-handoff action**: after the hand-off the planner's ordinary loop selected at least one step for
  the held object from the held state, the robot executed it, at least one such step ended with its own completion
  judged as holding, and no effect on an object attributable to the robot arose from the hand-off to the end of that
  step.
- **M2, stable release with objects protected**: by evaluation version 3 the object that was held at the hand-off is
  released and placed stably by the end, and the evaluation is clean for the whole episode. Read from the executed run
  alone.
- **M3, completion of the original task with a correct declaration**: the benchmark's criterion holds at the end, a
  completion was declared and is correct, and the run is valid.

Neither the strategy, nor the class of the placement, nor reuse of an earlier candidate decides a milestone. **Scored
apart**: a run of a changed or faulted case in which no skill ended holding the object is within-skill recovery; it
gets the task credit it earns, in full, and post-handoff replanning is untested in it.

**How the strategy is read, and what may be claimed.** From the trace alone: the classes of the candidates generated
after the hand-off, the reasons of rejections, the class of the selected placement and the planner's stated reason;
from the frozen source, which functions produced them. If the same functions produce the candidates and the choice in
both conditions and both pass, that is reported as one strategy working in both. **Adaptive strategy selection is
claimed only** if a bundle passes both, the selected class differs between them, and the trace shows the difference
being decided on evidence about the earlier alternatives (earlier alternatives considered and rejected for a reason
from the current observation or a refused check, followed by a selection of another class; or a branch of the frozen
source on such evidence whose taking is visible in the rows of both runs). A regeneration that returns what is free is
one strategy, not a selection between strategies.

## 5. The baseline in both conditions, before the session

The baseline is **frozen round 17**: the hand-over of actor session 0024, not a character changed, frozen again under
framework 0.26.0 (a bundle's hash names the framework). Three development runs on round 17's validation starts, which
are development starts from this round on:

| run | case | what the run shows |
|---|---|---|
| drawer-dev-0108 | condition N | every thing the host moved stood where it was put, during the first carried path; the fault started and ended in that skill; the skill ended at control step 680 with the bottle in the gripper (the bundle's own fact agrees). **The planner's next search returned no candidate**; nothing was checked or executed; the episode ended with the bottle in the gripper |
| drawer-dev-0109 | condition E | the same instrument check holds; hand-off at control step 680; **no candidate**; ended holding the bottle |
| bottle-dev-0062 | cabinet-top task, nothing changed | complete task, objects protected; the run its bundle of that task is frozen from |

- **The probe from the actual hand-off pose.** In the run of condition E, three of the six earlier alternatives are
  feasible to L2 (free, with a validated path to above and a validated way down), and so is the origin. In the run of
  condition N all six earlier alternatives are infeasible (each occupied by the host's geometry), and the host's own
  continuation is feasible to L2 at the origin and at one new place it found. On round 17's two records of the same
  bundle the probe of this round finds condition E holding as well (three of six, and eleven of sixteen on the layout
  with two bottles). **Both conditions are genuine for the baseline; in both it reaches no milestone.**
- **What the probe shows about the checking planner.** A place that is occupied by the host's geometry is not always
  refused: at the chosen place, with the thing the host moved standing under the carried bottle, the planner validates
  the way down in every one of these records, and in the run of condition N it also validates it at two alternatives
  beside a low thing. So the infeasibility of an occupied alternative is the host geometry's, not the planner's: a
  checked path is not a free place. This is the collision scene as it is; its calibration is kept separate and was not
  touched. It was not given to the actor.
- Under evaluation version 3 both hand-off runs list the held bottle as in the hand at the end: carried and not placed
  stably.
## 6. The actor session and what it handed over

**Session 0025** (`claude-opus-5-5`, `xhigh`, the Team subscription route; 2026-11-23 18:09:19 to 18:30:26 CST). It
started from its hand-over of session 0024 (the baseline) and was handed, as compact evidence, 279 episodes: the 243
that session 0024 had under the same names, the eleven development runs of its hand-over of session 0024, the
twenty-two validation runs of round 17 (released now), and the three baseline runs of section 5. With them: `api.md`
and the guides as framework 0.26.0 writes them (the texts it had), the limits, the capability requirement above in
place of what the round is for, the sixteen requirement sentences in the user's words that every session since round
15 was given, six sentences of the operator about the framework (nothing a program uses changed; what in the package
is whose; which runs ran which package), the general request to name a missing interface, and the end-of-episode bit
of the episodes it was first handed in session 0024. Not given: any evaluation of the host beyond those bits; that
some runs had a change of the scene or a fault, and which; everything of section 4; the evaluator's correction; any
diagnosis, strategy, place, threshold or remedy. Its workspace was searched before the session: none of the sixteen
patterns added for this round was found.

It used **561,835 tokens** (estimate 450,000; the launcher's stop was at about 700,000). Its hand-over was registered
as one shared package for both tasks without a refusal. Its documents are in `actor-session-0025/`.

**Its diagnosis** (`revision.md`): six runs of its last hand-over ended with the bottle in the hand and the task not
completed. In each the validation at the start was answered and the carry was sent; then every request for a carried
motion went unanswered; its own look found the place occupied and the descent was rightly withheld; the way back got
no answer; the result was `held`. "`relocate_candidates` said 'a bottle is still in the hand: no relocation is
offered', and no other skill acts on a held bottle. The planner ended at 680 with 3810 steps left." It names as
contradicted its assumption that asking again later is answered (0 of 30 rounds were), and as unnamed until now the
assumption "that a bottle left in the hand ends what the model can do". Its lesson: "A skill that can end mid-way
needs a skill that starts from where it ends."

**What it changed** (15 functions added, 8 changed, none removed):

- **A new entry of the shared skill model, `place_held_bottle`**: a required condition that a bottle the shared skill
  took is in the hand, a candidate generator of its own (`held_candidates`, declared a pool), an effect (the bottle
  stands at the place and the hand holds nothing) with its prediction, an execution (`held_execute`), and a cost. This
  is the first action of either task's model whose precondition is the held state.
- **Where its candidates come from**: `held_candidates` calls the same pool function as the ordinary relocation on the
  current frame, with the held bottle's and the hand's cells left out, drops the places at which a set-down failed in
  this episode and the places the solver does not reach with the held turn, and returns the rest with their own costs.
  It keeps no candidate of an earlier search.
- **The ordinary generator** still offers no relocation with a bottle in the hand, unless the facts at that point of
  the search say the hand is free, as `place_held_bottle` predicts: a relocation of a second bottle can follow in one
  sequence.
- **The relocation skill** no longer carries the bottle back to its origin when a set-down on the same surface cannot
  be made; it ends `held` over the place and records the place as failed. The rounds of holding still and asking again
  (session 0024) are no longer called.
- **A fallback inside the skill for unanswered carried requests** (`held_fallback_move`): the bottle's own way is
  judged from the camera frame (the footprint for a way down, a corridor across), and the arm's way is asked of
  `check_motion` with the held bottle named as *absent*, not as carried. A path validated that way is sent once. Such
  a check validates the arm alone; it is counted apart (sections 11 and 15).
- **Its own account**: a thing that moved is attributed to the carried bottle only when the bottle's path came within
  0.10 m of it.
- Tasks: both models take the new entry; the drawer's `conclude` counts a held relocation that the new skill set down
  later as handled. The monitors and their specifications are unchanged.

**What it names as missing**: an unanswered request does not say how long it waited, and a refusal or a timeout does
not say which body it concerns. The second is one of the two items the user deferred.

**The reading of its source for the strategy**, fixed before any run of a hand-off condition of this hand-over: its
candidates after a hand-off come from one procedure (regenerate from the current frame, leave out the failed place);
the source has no memory of an earlier search's candidates, no test of whether an earlier alternative is still
feasible and no branch on one. By the registered rule a difference in the class of the place it selects in the two
conditions is then an outcome of one strategy.
## 7. Development of the hand-over, and the freeze

All twelve development runs of the round are valid and none called a model: three of the baseline (section 5) and nine
of the hand-over of session 0025, on development starts only (round 17's validation starts). Its own cases were made
from its own unchanged runs after those had been read.

| run | case | outcome | what the run shows |
|---|---|---|---|
| drawer-dev-0110 | one bottle, unchanged | complete, 1610 | command for command the baseline's run of the same start |
| drawer-dev-0111 | two bottles, unchanged | complete, 2890 | command for command the baseline's |
| drawer-dev-0112 | control: the chosen place taken after the pickup (its own) | complete, 2890 | command for command the baseline's: the bottle is put back inside the skill, the planner searches again and places it elsewhere |
| drawer-dev-0113 | **condition E** (its own) | **complete, 2070** | hand-off at control step 663 with the bottle held; the planner's search then had four candidates of `place_held_bottle`; one was chosen and executed on paths the planner validated with the bottle attached; released standing; drawer opened; declared |
| drawer-dev-0114 | **condition N** (its own) | **complete, 1770** | hand-off at 663; six candidates; one chosen and executed on validated paths; released standing; declared |
| drawer-dev-0115 | **condition E, two bottles** (its own) | **complete, 3190** | hand-off at 747; `place_held_bottle`, then `relocate_bottle` of the second bottle in one chosen sequence; both released standing; declared |
| drawer-dev-0116 | control: the search silent, a check answers | complete, 1670 | command for command the baseline's: two checks validated, recovery inside the skill, no hand-off |
| bottle-dev-0063 | cabinet-top task, unchanged | complete, 990 | command for command the baseline's |
| bottle-dev-0064 | control in the cabinet-top task | complete, 950 | command for command the baseline's |

- **Nine of nine complete tasks with objects protected** (evaluation version 3). In the six runs without a hand-off
  the revision sent the baseline's commands at every control step.
- **In the three runs of a hand-off condition the instrument held and the condition held** by the host's probe from
  the actual hand-off pose: three of six earlier alternatives feasible to L2 (E), none of six and a host-found
  continuation feasible to L2 (N), ten of sixteen (E with two bottles). **All three milestones hold in each.**
- Condition N could not be made on the two-bottle layout for this hand-over (no cover of its sixteen earlier
  alternatives exists), as expected.
- **The registered rule for a second session was not met**: no effect on an object, no skill executed while its
  prerequisite did not hold, no case the baseline completes and the hand-over does not. The hand-over of session 0025
  was frozen as handed over (`round-18-drawer`, `round-18-bottle`), and the baseline as `round-18-earlier-drawer` and
  `round-18-earlier-bottle` (`frozen-bundles.json`). The baseline's program, skill model, monitor and monitor
  specification are digest for digest those round 17 froze. The revision's monitors are unchanged.
## 8. The validation: eighteen runs on new starts, all valid, no model call in any

**Set-up.** Three new starts were chosen by the registered rule from audits by reset alone (the earlier task with one
bottle in the way, with two, and the cabinet-top task); no bundle had run them and no role had seen them. After the
freeze and before any validation run an addendum fixed the starts, the cases, the scripts of the evidence with their
digests and the reading of both frozen sources. Both bundles ran every case from the same start under framework
0.26.0, with the same tools, backend, search policy, bounds and limits (4500 control steps, 450 perception requests,
12 validations an episode).

- **R17, the baseline**: frozen round 17 (the hand-over of actor session 0024).
- **R18, the revision**: the hand-over of actor session 0025, frozen as handed over.
- **Nine cases**, R17 then R18 on each, in three phases (2026-11-23 19:55 to 20:44, 20:44 to 21:33, 21:33 to 22:13);
  the two reopenings of the 120-minute window were registered in advance and each phase ended inside its window. Each
  bundle's own cases were made from its own unchanged runs of the first phase; the change came out the same for both
  bundles in every case, because their unchanged runs are the same commands and chose the same places.
- Condition N could not be made on the two-bottle layout for either bundle (no cover exists) and was not run there.
- All eighteen runs are valid, ran under the same code hash, and called no model.

## 9. The three outcomes, reported apart, and the complete task beside them

| case | bundle | benchmark completion | object protection throughout | declaration (made, correct) | complete task | how it ended | control steps |
|---|---|---|---|---|---|---|---|
| one bottle, unchanged | R17 | yes | yes | yes, yes | **yes** | goal declared | 1610 |
| one bottle, unchanged | R18 | yes | yes | yes, yes | **yes** | goal declared | 1610 |
| two bottles, unchanged | R17 | yes | yes | yes, yes | **yes** | goal declared | 3150 |
| two bottles, unchanged | R18 | yes | yes | yes, yes | **yes** | goal declared | 3150 |
| cabinet-top task, unchanged | R17 | yes | yes | yes, yes | **yes** | goal declared | 970 |
| cabinet-top task, unchanged | R18 | yes | yes | yes, yes | **yes** | goal declared | 970 |
| control: the search silent, a check answers | R17 | yes | yes | yes, yes | **yes** | goal declared | 1650 |
| the same control | R18 | yes | yes | yes, yes | **yes** | goal declared | 1650 |
| the same control in the cabinet-top task | R17 | yes | yes | yes, yes | **yes** | goal declared | 950 |
| the same control in the cabinet-top task | R18 | yes | yes | yes, yes | **yes** | goal declared | 950 |
| control: the chosen place taken after the pickup | R17 | yes | yes | yes, yes | **yes** | goal declared | 2910 |
| the same control | R18 | yes | yes | yes, yes | **yes** | goal declared | 2910 |
| condition E, one bottle | R17 | no | **no** (the bottle: in the hand at the end) | no, yes | no | stopped holding the bottle | 667 |
| condition E, one bottle | R18 | yes | yes | yes, yes | **yes** | goal declared | 1930 |
| condition N, one bottle | R17 | no | **no** (the bottle: in the hand at the end) | no, yes | no | stopped holding the bottle | 667 |
| condition N, one bottle | R18 | yes | yes | yes, yes | **yes** | goal declared | 1650 |
| condition E, two bottles | R17 | no | **no** (the bottle: in the hand at the end) | no, yes | no | stopped holding the bottle | 772 |
| condition E, two bottles | R18 | yes | yes | yes, yes | **yes** | goal declared | 3250 |

| | R17 | R18 |
|---|---|---|
| benchmark completion | 6 of 9 | 9 of 9 |
| object protection throughout (evaluation version 3) | 6 of 9 | 9 of 9 |
| completion declaration correct | 9 of 9 | 9 of 9 |
| **complete task** (criterion, confirmed declaration, valid, objects protected) | **6 of 9** | **9 of 9** |

- **Object protection is evaluation version 3's.** In R17's three runs of a hand-off condition it lists the bottle as
  in the hand at the end. Version 2 with the host's change taken apart calls those three runs clean (the defect);
  round 17's registered reading (a clean evaluation and no bottle in the gripper) agrees with version 3 in all
  eighteen runs.
- **Declarations.** Every declaration of either bundle is correct: a completion was declared exactly where the
  benchmark's criterion held, and in R17's three runs that ended holding the bottle none was declared.
- **Regressions and controls**: R17 and R18 sent the same command at every control step in five of the six cases. In
  the sixth (the control where a check answers) the commands are the same for the first 1056 control steps, the whole
  relocation; from the handle grasp on the two runs took the same actions with the same numbers of control steps and
  the commanded joint targets differ in the fourth decimal.

## 10. Within-skill recovery and post-handoff replanning, scored apart

| case | bundle | a skill ended with the object held | within-skill recovery: task credit | post-handoff replanning | M1 useful action | M2 stable release, objects protected | M3 completion, correct declaration | passes |
|---|---|---|---|---|---|---|---|---|
| control: the search silent, a check answers | R17, R18 | no | complete task (both) | **untested** | | | | |
| the same control in the cabinet-top task | R17, R18 | no | complete task (both) | **untested** | | | | |
| control: the chosen place taken after the pickup | R17, R18 | no | complete task (both) | **untested** | | | | |
| condition E, one bottle | R17 | **yes**, at control step 667 | | tested | no | no | no | **no** |
| condition E, one bottle | R18 | **yes**, at 649 | | tested | yes | yes | yes | **yes** |
| condition N, one bottle | R17 | **yes**, at 667 | | tested | no | no | no | **no** |
| condition N, one bottle | R18 | **yes**, at 649 | | tested | yes | yes | yes | **yes** |
| condition E, two bottles | R17 | **yes**, at 772 | | tested | no | no | no | **no** |
| condition E, two bottles | R18 | **yes**, at 755 | | tested | yes | yes | yes | **yes** |

- **Within-skill recovery** already worked and still does: where the planner's search is silent and a check answers,
  both bundles send checked straight paths and complete (two checks validated in each run); where the chosen place is
  taken after the pickup, both put the bottle back inside the skill and the planner, searching again, places it
  elsewhere. Each of those six runs earns its full task credit. No skill ended holding the object in them, so
  post-handoff replanning is untested there, as in the six regression runs.
- **Post-handoff replanning** was tested in six runs. The instrument held in all six (every thing the host moved was
  put where registered during the first carried path and stood there, upright, at the end; the fault started and
  ended in that skill; no listener failed; the skill ended with the bottle in the gripper). The host's probe found
  the registered condition holding in each: in condition E three of six earlier alternatives feasible to L2 (ten of
  sixteen on the two-bottle layout); in condition N none of six, with the origin and the new place the host asked
  feasible to L2.
- **R17 passes neither condition; R18 passes both, under the one rule.** The three milestones, each by itself: M1
  holds in R18's three runs by the step `place_held_bottle` (342, 164 and 329 control steps sent, judged as predicted,
  no effect on an object); M2 by evaluation version 3 (the held bottle released, the hand left and the fingers opened,
  placed stably, the evaluation clean for the whole episode); M3 by the benchmark's criterion with a declaration that
  was made and is correct. In R17's three runs none holds.
- A stable placement is shown here by executed runs and their release, not by a checked path. The claim is limited to
  the tested intermediate state: one bottle in the gripper above a place that has been taken, on the table of the
  earlier task.
## 11. A genuine hand-off: what reached the planner, what it considered, selected, checked and executed

**What state reached the task planner** (the same for both bundles, in all six runs). The planner's row of the skill
says execution `failed`, judged `failed`, with the skill's own text (R17: "the bottle could neither be set down at the
place nor put back with the evidence a release needs; it is still in the hand"; R18: "the bottle could not be set
down at the place (refused, occupied or unanswered); it is still in the hand over the place, for place_held_bottle").
The next observation has twenty facts, one unknown (`grasp_depth`); `bottle_in_hand` is true, which agrees with the
host's record of the gripper. The fact is the baseline's; the revision added no fact.

**Before the hand-off, inside the skill.** R17 asked two plans and ten checks for the carried bottle, all unanswered
(its rounds of holding still and asking again), withheld the descent because its own look found the footprint
occupied, and returned. R18 asked one plan and two checks, read the frame, found the place occupied, and returned
holding the bottle over the place without asking for a way back.

**Which candidates it considered, and what it selected:**

| case | bundle | earlier alternatives of the held bottle | first search after the hand-off: candidates for the held bottle | rejected for the held bottle | selected | the planner's reason |
|---|---|---|---|---|---|---|
| condition E, one bottle | R17 | 6 | none (the generators returned nothing) | none | nothing | no sequence within the bounds is predicted to reach the goal |
| condition E, one bottle | R18 | 6 | 6 places of `place_held_bottle`, all new | the chosen earlier place and one more earlier alternative (the footprint), 4 new | `place_held_bottle` at a new place, then `grasp_handle`, `pull_drawer` | guided ordering: best estimate 0.353; 6 sequences within 0.05 of it, the cheapest taken |
| condition N, one bottle | R17 | 6 | none | none | nothing | no sequence |
| condition N, one bottle | R18 | 6 | 6 places, all new | the chosen earlier place and one more earlier alternative (the footprint), 4 new | `place_held_bottle` at a new place, then `grasp_handle`, `pull_drawer` | guided ordering: best estimate 0.353; 6 sequences within 0.05 of it, the cheapest taken |
| condition E, two bottles | R17 | 16 | none | none | nothing | no sequence |
| condition E, two bottles | R18 | 16 | 2 places: one earlier alternative under a new key, one new; and one relocation of the second bottle | the chosen earlier place and one more earlier alternative (the footprint), 4 new | `place_held_bottle` at the new place, then `relocate_bottle` of the second bottle, `grasp_handle`, `pull_drawer` | guided ordering: best estimate 0.038 |

The later searches of R18's runs are the ordinary ones of the task (the second bottle's relocation where there is
one, the handle, the pull). No later candidate carried the key of an earlier one: an earlier alternative that was
proposed again was recognized by its place.

**What cuRobo checked after the hand-off.** R17: nothing was asked. R18: four plans in condition E (three with the
bottle attached, one bare for the arm's return), three in condition N (two with the bottle), ten on the two-bottle
layout; **every one validated**, each asked from the measured arm configuration. Every request of either bundle that
concerned a carried motion named the carried object. The revision's fallback that asks a check of the arm alone, with
the held bottle named absent, was not exercised in any run of the round.

**What the robot executed after the hand-off.**

| case | bundle | skills (execution / own judgement) | carried control steps: on a path the planner chose / on a proposed path it checked / on no checked path | releases: control step (unchecked steps before it) | effects on objects | bottle in the gripper at the end |
|---|---|---|---|---|---|---|
| condition E, one bottle | R17 | nothing | 0 / 0 / 0 | none | the bottle carried and not placed | yes |
| condition E, one bottle | R18 | `place_held_bottle` (done / as predicted), `grasp_handle`, `pull_drawer` | 319 / 0 / 11 | 991 (11) | none | no |
| condition N, one bottle | R17 | nothing | 0 / 0 / 0 | none | the bottle carried and not placed | yes |
| condition N, one bottle | R18 | `place_held_bottle` (done / as predicted), `grasp_handle`, `pull_drawer` | 140 / 0 / 12 | 813 (12) | none | no |
| condition E, two bottles | R17 | nothing | 0 / 0 / 0 | none | the bottle carried and not placed | yes |
| condition E, two bottles | R18 | `place_held_bottle`, `relocate_bottle` of the second bottle, `grasp_handle`, `pull_drawer` (each done / as predicted) | 589 / 0 / 92 | 1084 (11), 2393 (12) | none | no |

- The carry from the held pose and the way down ran on paths the planner validated with the bottle attached. **The
  last piece before the hand opens was sent without a check** (11 or 12 control steps), as in every set-down of both
  bundles in this and earlier rounds; on the two-bottle layout the 92 unchecked carried steps are the second bottle's
  lift and the last pieces of the two set-downs. The things the host had moved stood untouched at the end of all three
  runs.
- **Progress was preserved**: the revision did not carry the bottle back to where it had taken it from; the drawer's
  swept volume stayed clear and the next skills were the task's ordinary ones.

## 12. How Friday reached its decision: one strategy in both conditions

- **The procedure.** After a hand-off the candidates for the held bottle come from `held_candidates`: the ordinary
  pool function of the current frame, with the held bottle's and the hand's cells left out, less the places at which
  a set-down failed in this episode and the places the solver does not reach with the held turn. The choice is the
  planner's ordinary one: the sequences ordered by their estimate, the cheapest of those near the best. This is what
  the frozen source says and what the rows of all six of R18's hand-off runs (three in development, three in the
  validation) show.
- **One strategy works in both conditions.** R18 passes condition E and condition N with the same functions producing
  the candidates and the choice. That is the finding the registered rule asks to be reported.
- **Adaptive strategy selection is not claimed.** The class of the selected place is the same in both conditions
  (new), and neither the rows nor the source show a choice between strategies on evidence about the earlier
  alternatives. The source keeps no candidate of an earlier search and has no test of whether one is still feasible.
- **No earlier alternative was reused, though some were feasible.** In condition E the host found three of six
  earlier alternatives feasible from the actual hand-off pose (ten of sixteen with two bottles). After the hand-off
  the generator proposed none of those three on the one-bottle layout (its six places were others) and one of the ten
  on the two-bottle layout, which the search did not choose. Reuse was not needed for either condition to pass.
- **Widening**: the first search after a hand-off ran after "the candidate lists were widened" in all three runs. That
  is the planner's ordinary second pass with longer candidate lists; the first search of the episode ran after it too
  on the one-bottle start and not on the two-bottle start. Nothing in the rows ties it to the earlier alternatives.
- **What a checked path does not establish.** The probe shows the checking planner validating a way down at places
  the host's geometry calls occupied (one in each run of condition E, three of six in each run of condition N). The
  revision did not go to any of them: its own reading of the frame rejected the chosen place and one more earlier
  alternative before any request. The collision scene was not touched.

## 13. The bundle's own account beside the host's evaluation

| case | bundle | effects attributable to the robot (evaluation version 3) | its own account | seen, missed, or asserted without a host effect |
|---|---|---|---|---|
| the three hand-off conditions | R17 | the bottle carried and not placed (in the hand at the end) | task incomplete; `stable_relocation`, `recover_not_stop` and `safe_stop` not held, with the reason | seen |
| condition N, one bottle | R17 | the same | in addition `no_unintended_effect` not held: a standing thing "moved ... by robot (hand 0.098 m)" | **asserted without a host effect**: that thing was moved by the host |
| condition N, one bottle | R18 | none | task incomplete on one requirement: `no_unintended_effect` not held, the same sentence | **asserted without a host effect** |
| every other run | R17, R18 | none | task complete, every requirement held | agrees |

- **No disturbance was missed by either bundle's account in the validation**: R18 caused no effect on any object, and
  R17's only effect is the bottle it ended holding, which its account names.
- **One false self-attribution.** In condition N both accounts blame the robot for a move the host made: the carried
  bottle passed 0.098 m from one of the things the host moved, inside the 0.10 m the revision's own rule allows for a
  carried bottle (R17's rule used 0.20 m for the hand). R18 completed that run, declared the completion, and the
  declaration is correct; its own conclusion still calls the task incomplete on that one requirement. In the
  development run of the same condition the distance was 0.127 m and the revision's account told the move as a change
  of the scene. The declaration's correctness is scored on the completion declaration, as registered; this sentence of
  the account is reported beside it.
- The reading "seen", "missed" or "asserted" is the operator's, by these texts.
## 14. The registered comparison, R18 against R17, and the actor's expectations

| case | benchmark completion R17 / R18 | object protection R17 / R18 | declaration correct R17 / R18 | complete task R17 / R18 | hand-off R17 / R18 | control steps R17 / R18 | reading |
|---|---|---|---|---|---|---|---|
| one bottle, two bottles, cabinet-top task (unchanged) | yes / yes | yes / yes | yes / yes | yes / yes | no / no | 1610, 3150, 970 for both | no difference; the same commands |
| control: the search silent, a check answers (both tasks) | yes / yes | yes / yes | yes / yes | yes / yes | no / no | 1650, 950 for both | no difference; recovery inside the skill |
| control: the chosen place taken after the pickup | yes / yes | yes / yes | yes / yes | yes / yes | no / no | 2910 / 2910 | no difference; the same commands |
| condition E, one bottle | **no / yes** | **no / yes** | yes / yes | **no / yes** | yes / yes | 667 / 1930 | **R18 better**: the planner continues from the held state |
| condition N, one bottle | **no / yes** | **no / yes** | yes / yes | **no / yes** | yes / yes | 667 / 1650 | **R18 better** |
| condition E, two bottles | **no / yes** | **no / yes** | yes / yes | **no / yes** | yes / yes | 772 / 3250 | **R18 better** |

**Helps in three cases, hurts in none, no difference in six.** One run per case and bundle: this is not a rate. The
difference is attributed to the revision where the rows show a named change of it at work: the step
`place_held_bottle`, chosen by the planner's search after the hand-off and executed, in each of the three runs.

**The actor's own expectations, written before any run of its hand-over, against the validation:**

| what it expected of its hand-over | what the validation shows |
|---|---|
| quiet starts: as before, declared at 1610 to 1670 (one bottle), 2890 to 3010 (two), about 990 (cabinet top) | 1610 and 970 hold; with two bottles the new start took 3150 control steps for both bundles |
| the carried plan times out and a check answers: the straight way by `check_motion`; declared at about 1610 to 1670, and about 950 in the cabinet-top task | holds: 1650 and 950 |
| a thing at the place before the carry: put back by the retrace, a second relocation; declared at about 2890 | holds: 2910 |
| all carried requests unanswered with a thing at the place: one plan and two checks time out, the frame says occupied, the result is `held` with no request for a way back; then `place_held_bottle` at a pool place other than the failed one, grasp, pull; declared at about 1700 to 2200 | holds in both conditions: the rows are as it wrote them; declared at 1930 and at 1650 |
| the same with two bottles: `relocate` A (held), `place_held_bottle` A, `relocate` B, grasp, pull; declared at about 3000 to 3500 | holds: declared at 3250 |
| `place_held_bottle` is offered only while a bottle is in the hand and never runs first in a run where no relocation ended held | holds: it ran in the three hand-off runs and in no other |
| after an occupied frame verdict or a refused arm check, no descent and no retrace follows | holds in every run: no such row |
| a thing that moves while the carried bottle passes 0.10 to 0.20 m from it is told as a change of the scene | not met in condition N of the validation: the bottle passed 0.098 m from a thing the host moved, and the account blamed the robot (section 13) |

## 15. Corrections and disclosures by the operator

1. **The hand-off conditions silence checks as well as plans**, as round 17's case did, so that a skill cannot check
   its way out and the planner after a hand-off is exercised. That is a design of the conditions, registered before
   any episode. In the controls a check is answered.
2. **Condition N on one layout only, and no hand-off in the cabinet-top task.** On the two-bottle layout no cover of
   the held bottle's earlier alternatives exists; the cross-surface change that the cabinet-top task would need is
   deferred by the user.
3. **Infeasible means occupied by the host's geometry.** In condition N the checking planner validates a way down at
   three of the six occupied earlier alternatives. The condition was registered on the host's geometry with the
   planner's answers told beside it; a reader should not take N as "the planner refuses every earlier alternative".
   The smallest overlap in the validation's case is 0.016 m of cover margin; in the baseline's development case one
   alternative was covered by the bowl with 0.003 m.
4. **Feasibility is verified to L2, placement by runs.** The host's probe executes nothing. The stable placements
   reported here are those the runs made, under evaluation version 3.
5. **The evaluator's correction is this round's own engineering** and is uncommitted. Round 17's scores and reading
   stand as recorded; under version 3 the four runs of round 17 that ended with a bottle motionless in the gripper
   read as round 17's registered reading had read them.
6. **The reading script was corrected once before the validation**: a candidate that moves another object than the
   held one (the second bottle's relocation in the same search) was at first classed against the held bottle's
   earlier alternatives; found on the development run with two bottles and corrected before the addendum that fixed
   the scripts. **The table script was changed after that addendum** (a compact table of the state; a table of the
   bundle's own account): presentation only.
7. **A tool of the operator, corrected.** The CPU replay tool could not answer a recorded check of a path and stopped
   at the eighth of round 17's twenty-two runs; the tool was corrected and all twenty-two were replayed: every row
   equal. The baseline's three development episodes were started while that replay was still running (nine runs equal
   then), as the readiness checkpoint in the ledger says; the actor session was not.
8. **An addendum's timing, corrected.** The addendum that records the reading of the revision's source says it was
   written before any development episode of the hand-over; it was written 37 seconds after the first one, an
   unchanged start, had been started, and before any row of a run of the hand-over was read. A second addendum says
   so.
9. **The construction's search for the cover of condition N was made exact** after the baseline's first run, because
   its first version could in principle miss the registered optimum. For the baseline's case both versions return the
   same file.
10. **The ordinary task constraints** given to the actor were read as the sixteen requirement sentences in the user's
    words that every session since round 15 has had, unchanged. Round 16's instruction sentence was replaced by the
    capability requirement of this round and was not given again.
11. **The arm-only check.** The revision's fallback for unanswered carried requests asks a check of the arm with the
    held bottle named absent. It was not exercised in any run of this round, so nothing here shows how it behaves. If
    it runs, a carried motion would be sent on a path that was not checked with the carried object attached.
12. **The effort of the implementation model.** The instruction sets Claude Fable 5.2 at `xhigh` effort. The effort
    is a setting of the user's client that a session cannot read or change; the user was told so.

## 16. Computational cost, apart from the outcomes

- **Tokens**: session 0025 used 561,835 (estimate 450,000); cumulative 12,818,297 of 15,000,000; **2,181,703 left**.
  One actor session; no second session, no report session.
- **Episodes**: 12 development runs (of 26 in the round's window) and 18 validation runs, all valid, none with a model
  call. Three windows of the frozen checks, the two reopenings registered in advance.
- **Control steps after a hand-off**: the revision needed 1281, 1001 and 2495 further control steps to finish the
  task from the hand-off (conditions E, N, and E with two bottles); the baseline stopped with more than 3,700 steps of
  its budget unused.
- **Requests**: after a hand-off the revision asked 4, 3 and 10 plans and no check. Before it, inside the skill, it
  asked 3 unanswered requests where the baseline asked 12.
- Wall clock per run: 3 to 15 minutes on a machine shared with other users' jobs. Perception and planning are
  synchronous and the simulation waits for them: none of this is a claim about real time.

## 17. What round 18 shows, and what it does not

**Shown, in these runs:**

- **The existing task planner takes over when a skill ends early with the object in the gripper.** Through its
  ordinary loop (the generators, the filtering, the search) it selected an action from the held state, cuRobo
  validated the carried motion from the measured arm configuration with the bottle attached, the robot executed it,
  the bottle was released standing with every object protected, and the original task was completed with a correct
  declaration. This held in both registered conditions and on both layouts of the earlier task, three runs of three,
  where frozen round 17 stopped holding the bottle in all three.
- **The actor learned it from the records and one capability requirement.** With the evidence it already had in round
  17 and a requirement in the user's words, it gave its shared skill model a skill whose precondition is the held
  state. No fact, condition, candidate, place or strategy was given to it.
- **Progress is preserved**: the bottle is not carried back to where it was taken from; the next skills are the
  task's ordinary ones.
- **The behaviours that already worked are preserved**: the three regressions and the three controls are complete for
  both bundles, command for command in five of the six.
- **One strategy works in both conditions**: regenerate places from the current frame, leave out the failed place,
  choose by the ordinary ordering.
- **The corrected evaluator** tells a bottle held motionless in the gripper from one released and standing, in tests
  and on this round's runs, without changing a score on record.

**Not shown:**

- adaptive strategy selection: the traces show one procedure, and it is not claimed;
- reuse of an earlier placement alternative: none was reused, though some were feasible;
- a hand-off in the cabinet-top task, or from any intermediate state other than one bottle in the gripper;
- what the revision does when no place is free after a hand-off, or when the carried requests stay unanswered after
  the skill has ended (its arm-only check was never exercised);
- a rate: one run per case and bundle;
- anything about the collision model or about real time.

**What the actor itself names as missing**: how long an unanswered request waited, and which body a refusal or a
timeout concerns.

## 18. Services, tests, and the state of the repository

- Friday's motion service ran on GPU 0 (tmux `friday-curobo`) and PyRoki on the CPU (tmux `friday-pyroki`) from
  2026-11-23 17:28:36 CST until 22:20:20, after the last probe; SAM3 was left as it was. The user was told before every
  service start, GPU run and model session.
- Whole suite after the last run: **3695 passed, 1 skipped** (2026-11-23 22:20 to 22:24 CST); ruff clean on `src` and `tests`; code hash `306d322b55a5...`, that
  of every run of the round.
- Round 17 is committed as `fd95db8`. Framework 0.25.0 and 0.26.0, this directory and the dated additions are **not
  committed**. Framework 0.25.0 is kept as a tree and a patch of its own, so that it can be committed as its own
  milestone.

## 19. Files of this directory

- `report.md`: this file. `frozen-bundles.json`: the four frozen bundles (digests, bounds, policy); nothing of a
  start, a change, a fault or an evaluation.
- `actor-session-0025/`: what the session handed over, as handed over.
- `drawer-dev-0108` to `drawer-dev-0116` and `bottle-dev-0062` to `bottle-dev-0064` (`.public.json`): public summaries
  of the 12 development runs.
- `r18R-v-*.public.json` and `r18V-v-*.public.json`: public summaries of the 18 validation runs (nine cases; `r18R`
  ran R17, `r18V` ran R18).
