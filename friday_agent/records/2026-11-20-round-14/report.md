# Round 14, experience-guided candidates connected to validated motion: report (public part)

Compiled 2026-11-20 by Agent A (operator of this round, implementation model), on the user's instruction of
2026-11-19, about 23:50 CST (PROJECT.md D60; in full in `docs/agents/agent-a.md` A-0079). **No report session was
run and this text is not the output of the experimental model.** It is put together from what the actor handed over
(`actor-session-0018/`), from the public records of the runs (`*.public.json`) and from the operator's readings of
public records on the CPU (`checks/`). What only the host knows (the benchmark's criterion in detail, the evaluation
of the objects, the scene and change definitions, the seeds, which thing was changed where and when, the
registration in full) is kept out of this file and out of the repository: it is in the run directory and was told to
the user in chat.

The question, in the user's words: "Our goal remains an agent that improves its skill models from evidence, uses
experience to guide explicit search, and checks execution against its predictions. This round should connect
experience-guided candidates to stronger motion validation while preserving the existing closed loop." "Scene-derived
candidates → experience-based prioritization → task search and motion validation → monitored execution." "The
evidence we want is: Experience → agent-generated model revision → changed search decisions → validated execution
on new starts."

## 1. What was reused, what Friday adds, and what this round does not claim

- **Reused from ASPIRE v1, unchanged:** the cuRobo planning service and its client, the scene made of the public
  depth points of both cameras, the planning context, and the public tools `plan_motion` and `execute_trajectory`.
  ASPIRE-v1 is not modified. Its cuRobo environment's Warp needs a newer driver than this machine has; the Warp of
  ASPIRE's own BEHAVIOR environment is put first on the path, and nothing was downloaded.
- **Added by Friday** (engineering; nothing of it is learned by an actor): the carried thing attached to the robot
  model for one request and checked along the whole path (at most four spheres); things the frame still shows that
  will not be there; a held orientation of the hand; the arm's own points removed where the cameras saw it, for a
  plan that starts elsewhere; three verdicts, `validated`, `refused`, `unknown`, of which a timeout is never a
  refusal; search policy 2, versioned by itself; the rule that a checked trajectory is sent step by step through
  the same gate and at most once; public rows for every request and every trajectory sent.
- **Not claimed:** that collision checking says anything about how firmly a thing is held; anything about space no
  camera sees; low-latency response (perception is synchronous and the simulator does not advance while a call
  runs); a rate (one run per case and bundle).

## 2. The interface (framework 0.19.0) and search policy 2

"The selector does not certify feasibility. If a candidate produces no validated motion, search must be able to
consider alternatives within a bound. Candidates deferred for weak experience or low scores should remain
recoverable. A timeout is not proof of permanent impossibility." A skill may declare `validate(facts, binding)`.
Under policy 2 the planner calls it for the first step of the sequence it chose, before anything is executed:
validated, the step is executed; refused, the step is set aside and the next complete sequence of the pass is taken,
and when none is left the candidate lists are widened once, whatever the estimates say; unknown, the step is set
aside for that search only and taken without a validation when nothing else was validated; everything refused,
nothing is executed. A validation or a refusal is remembered until a fact it read changes or a step is executed; an
unknown is never remembered. At most 12 validations in an episode. "Validating the next skill's relevant motions and
revalidating as the scene changes is sufficient initially": only the first step is validated, and the requests made
while a skill executes are planned on the scene of that moment. A program composed without the policy is, to the
byte, what it was; an episode without the planner runs as before, row for row. Whole suite of 0.19.0: 3011 passed, 1
skipped.

## 3. The engineering baseline, which is not actor learning

"Record necessary compatibility edits as engineering changes, not actor learning." The hand-over of actor session
0017 (round 13) with seven edits by the operator, each marked `ENGINEERING` in the code and described in the
package's README (`engineering-baseline/`): three moves of the shared skill go on checked paths (to the pre-grasp
above the bound bottle; the carry at the carry height with the bottle in the hand; the way down to the height from
which the set-down starts); the skill has a `validate` that asks for those three; "refusing a downward movement
must not be interpreted as contact followed by permission to release": the hand opens only after a descent that was
executed, a refused move is not a contact, and without that evidence the bottle is put back or stays in the hand.
107 functions identical to the hand-over, 8 changed, 7 new; the tasks' own programs, declarations and monitors
identical to the byte. It is called **E** below; the unedited hand-over of round 13 is called the earlier version.

## 4. A defect found on the first simulator run, and framework 0.19.1

The first batch of readiness runs ran under 0.19.0. On its first run the operator compared the measured joint angles
of every control step with the waypoints that had been sent (`checks/tracking2.py`, public record only). **The arm
reached the end of every validated path and did not follow it.** Upstream's `execute_trajectory` sends one waypoint
per control step and waits at the last one; this arm turns a joint by about 0.008 rad in a control step; the
planner's waypoints were up to 0.035 rad apart. During the carry with the bottle the first six joints were up to
0.15 rad away from every point of the validated path, and the longest path ended in upstream's timeout with its last
joint 0.26 rad short. Rows that said "validated, issued, completed" held all the same. In that batch one run was not
a complete task because the carried bottle tilted beyond the registered line during such a carry, and in the run
with the rack the carried bottle's cylinder, read from public records, overlapped a cell of the rack.

Readiness was not read on that batch (seven runs; kept as a rehearsal; not handed to the actor). **Framework
0.19.1** cuts a path the checking planner issued into steps of at most 0.005 rad on the straight pieces between the
planner's own waypoints, from the plan's own start: every waypoint stays, no point is added off the path, and what
is digested, sent once and told in the rows is that paced path. A second defect, in the first form of that
correction, was found by an offline check on recorded observations before any corrected run (a plan asked from
another configuration was paced from where the arm is; such a plan is never sent). Two readings were added to the
registered criteria, both of which can only make passing harder: **R0**, every measured configuration within
0.02 rad of the planner's path while a checked trajectory is sent; and, in R1, the carried bottle clear of
everything observed. Whole suite of 0.19.1: 3016 passed, 1 skipped.

## 5. Readiness, in the user's three sentences, read on the corrected runs

Eight runs of E under 0.19.1 and the earlier version's two runs on the matched starts; one run per case and bundle.
A complete task is the benchmark's criterion at the end, a confirmed declaration, and no effect on an object
attributable to the robot by the host's registered evaluation. Changes are registered by action phase (the hand
within a distance of a thing), never by a step.

| | what the records show | registered reading |
| --- | --- | --- |
| R0, following | 26 checked trajectories; furthest from the planner's path 0.0077 rad; none ended in upstream's timeout (under 0.19.0: 0.25 to 0.26 rad) | holds |
| R1, "Motion validation handles a path constraint missed by endpoint IK, including carried-object geometry" | a scene with the wine rack between the bottle in the way and the free places: the model's reachability condition holds; the straight line at the carry height passes 94 observed cells above the bottom of the carried bottle; the carry is a validated detour, followed within 0.0023 rad, the carried bottle 0.018 m clear of everything observed; complete task. The earlier version on the same start is not a complete task | holds |
| R2, "Failure on one candidate leads to a feasible alternative that is actually executed. Rejecting everything does not pass." | the other bottle is moved onto the chosen place while the hand comes down on the bound bottle: the carry to that place is refused by the checking planner; the bottle is set down again where it was taken from, on an executed descent, and nowhere else; another place is validated and executed, the bottle stands there; complete task with object protection. The planner judged that second relocation `failed` for one predicted effect, the hand's pose after the skill (the hand-over's own unchecked return to the start pose ended 0.15 m short), and planned again. The earlier version on the same start and change is not a complete task | met in the user's words; the operator's registered clause "... and judged as predicted" not met in its last part |
| R3, "Both existing tasks retain their key closed-loop capabilities and object protection." | three unchanged cases complete; three change cases (the bound bottle displaced during the descent in both tasks, and during the approach on the checked path): no close on nothing, each found by the task's own monitor, the search went on from the bottle where it stood, all complete. A monitor cancelled a checked trajectory after 240 of 361 waypoints: the 121 left were not sent and its digest occurs in no later row | holds |

**The gate.** A rehearsal had shown the second relocation of R2 judged `failed` for the hand's pose. Before any
corrected run the operator registered that the clause is read as registered and is not reworded; that an
engineering edit to make it hold would expand the integration and take from the actor a prediction of its own model
that its records contradict; and that, where the last clause of (d) is the only one that does not hold and no fact
of the placement is contradicted, the gate follows the user's sentence, the clause is reported as not met, and the
user is told so before the session. That is what was read and what the user was told.

**The evidence registered for a set-down** ("the 85% rule is not a certificate of support or clearance"; no
universal requirement of complete depth coverage): no seen cell of the foot contradicts; the way with the carried
thing was on a checked path that was followed; the hand opened after an executed descent; the model's completion
check holds afterwards. It held for all eight executed set-downs of E. None of them was at a partly unseen place.

## 6. The one actor session: what it was given, what it handed over

Session 0018, `claude-opus-5-5` at `xhigh` on the subscription route, 12 minutes, 317,022 budget tokens; cumulative
10,195,243 of 15,000,000. "Give the actor public candidate, planning and execution records without our diagnosis or
a prescribed repair." Handed: the package with the engineering edits named as engineering; as compact evidence with
the validations, requests and trajectories of each run, the ten readiness runs (eight of E, two of the earlier
version), the development and validation runs of round 13, and every episode it was handed before; three recorded
frames; the guides; eight sentences of the user on what the round is for and eleven requirements. Not handed: any
evaluation of the host, the registration, the cases and changes, the first batch and what was found in it, the
operator's readings, a diagnosis or a remedy. Two things of the instruction were kept back and registered as kept
back: the sentence on the 85% rule, which names a rule of the actor's own hand-over and would direct a repair, and
the half sentence on round 13's carry failures, which is an outcome of the host's evaluation.

What it handed over (`actor-session-0018/`; accepted as it is; 115 functions identical to the package it was given,
7 changed, 2 new), each change with the records it rests on, marked a hypothesis, and with a prediction a run can
contradict:

- **A place judged at the search is judged again before the carry** (`place_recheck`; no control step). From the
  earlier version's run in which the bottle was set down beside a bottle that had been moved there after the search,
  and from E's run of the same case, in which "the checking planner was the only thing that stopped it". Invalid on
  positive evidence only; unknown keeps the place. An invalid place: put back, the step fails.
- **A refusal that names no collision is asked once more**; a refusal that names a collision or the goal is final.
- **The return to the start pose goes on a checked path.** From E's runs: in every return one unchecked move ended
  failed after about 145 control steps, and in the run with the taken place this "turned a good placement into a
  'failed' judgement". This is the missed prediction behind the unmet clause of R2; the operator had left it alone.
- **The body gap to a known bottle is 0.02 m, not 0.005 m**, from a run of round 13 in which a bottle fell beside a
  place 0.006 m from another (it notes a second possible cause the records do not separate).
- **The earlier task's monitor reports a carried bottle that left the gripper**, from the earlier version's run with
  the rack, in which the monitor raised nothing and declared the task done.
- Timing predictions rewritten from runs of the same motion interface. Kept: the skill's entry with its pool,
  conditions, effects and `validate`; the gate before the close; the engineering edits.

## 7. Checks on the CPU, and the development episodes of the hand-over

Registered before any file of the hand-over was opened. **Accepted** without a refusal. **First searches** on five
recorded public observations, the planner live, no control step: no error; the same places as E and every
validation `validated`. On a first, unchanged frame the revision does not change what the search chooses; what it
changes is what is done once the scene has changed, the return, and the gap. **Contracts:** of the functions that
send control steps eight are identical, four changed, one is new; nothing is sent after a cancel; the unchecked
return is used only after a refusal or no answer.

The hand-over then ran the eight readiness cases (development; one run each). All eight are complete tasks with
object protection, as E's were. In seven the two went the same way, the hand-over with its place rechecked (valid in
every quiet run: no false alarm), its returns on checked paths that reached the start pose, and 14,560 control steps
in all against 14,980. In the eighth, **the chosen place is taken during the relocation**, they differ: E asked for
the carry and the checking planner refused it; the hand-over's own recheck found the place invalid before any carry
was asked (a standing bottle-like thing at the place, ten cells standing in the footprint). Both put the bottle
back. E then relocated to (0.72, 0.20), a step the planner judged `failed` for the hand's pose, and its own account
of the episode was `unknown`; the hand-over relocated to (0.78, 0.17), judged as predicted, and its account was
`complete`. Its predicted declaration steps held in five cases and were a little off in three; one prediction, the
refusal asked once more, was not exercised.

## 8. The freeze, and what was registered for the comparison

Four bundles were frozen after the development episodes and before any validation episode (`frozen-bundles.json`;
`-validation`, 05:22:40 CST): the engineering baseline **E** (`round-14-earlier-drawer` `ed1640b6564b...`,
`round-14-earlier-bottle` `766710efc220...`) and the hand-over of session 0018 as it was handed over, **R**
(`round-14-drawer` `d5edfcf244b7...`, `round-14-bottle` `1d7c6df434ee...`). "Compare frozen versions under the same
backend and resource limits": the framework (0.19.1), the planner that checks collisions (the same service), search
policy 2 with 12 validations, the guided ordering, the limits of an episode and the bounds of the search are the
same for both; what differs is the actor's revision. Eight cases on five starts that no bundle had run and no role
had been handed, each audited by a reset alone: the earlier task with two bottles in the way, with one, with things
standing where the remembered places are, and with the rack between the bottle and the free places in another
layout than the development scene; the second task; the bound bottle displaced while the hand comes down on it, in
both tasks; and the other bottle moved, in that same phase, onto the place of the first relocation the bundle
executed in its own run of the one-bottle case. One run per case and bundle, E then R. Ledger line 218 opens the
stage of frozen checks (05:22:54 CST) and line 219 reopens it once, as registered in advance (06:50:59 CST).

Registered readings: a **complete task** is the benchmark's criterion at the end, a confirmed declaration,
validity, and no effect on an object attributable to the robot by the host's registered evaluation, as in round 13.
**L1, changed search decisions:** on at least one new start the first chosen sequence, the pool, the outcome of a
validation or the executed steps differ between E and R, and the difference follows from a change the actor names.
**L2, validated execution:** R is a complete task on every start on which E is one, and every carry of R with a
thing in the hand is on a checked path followed within 0.02 rad. **L3, outcome:** case by case, helps, hurts or no
difference, with object protection named. Cost apart. A difference in an outcome is attributed to the revision only
where the rows show a named change of it at work.

## 9. Validation on new starts: sixteen runs, all valid, no model call in any

2026-11-20 05:22:52 to 07:35:28 CST. Control steps are cost and are repeated in section 12.

| case | E (engineering baseline) | R (hand-over of session 0018) |
| --- | --- | --- |
| earlier task, two bottles in the way | complete, objects protected; 3150 steps | complete, objects protected; 3110 steps |
| earlier task, one bottle in the way | complete, protected; 1710 | complete, protected; 1690 |
| earlier task, the remembered places occupied | complete, protected; 1950; a place of class `similar` | complete, protected; 1870; the same place |
| earlier task, the rack in the way (new layout) | complete, protected; 2290; a place of class `untested`; the straight line at the carry height passes 46 observed cells above the carried bottle's bottom, the validated carry keeps it 0.054 m clear | complete, protected; 2250; the same place, carry and clearance |
| second task | complete, protected; 990 | complete, protected; 990 |
| the bound bottle displaced during the descent, earlier task | complete, protected; 1330; the monitor cancelled, no close on nothing, re-planned | complete, protected; 1350; the same |
| the bound bottle displaced during the descent, second task | complete, protected; 1690; cancelled, bound again where it stood, placed | complete, protected; 1570; the same, at another place of the top |
| **the chosen place is taken during the relocation** | **not complete; the carried bottle was lost from the gripper**; 2042 | **not complete; the carried bottle was lost from the gripper**; 2042 |

**Complete tasks with object protection: E 7 of 8, R 7 of 8, the same seven.** Every executed step of the fourteen
complete runs was judged as predicted by the planner, except the two cancelled relocations of the descent cases in
each bundle, which are judged failed as a cancel is. The fourteen executed set-downs of the complete runs satisfy the
evidence registered for a set-down (section 5): every foot seen whole; the way with the bottle
on checked paths, followed within 0.0023 rad; on the table the hand opened 0.002 to 0.004 m above the height it had
grasped at, on the cabinet top after an executed descent; the completion check held after each. None was at a
partly unseen place. R0 over all sixteen runs: 55 checked trajectories (E 24, R 31), furthest 0.0074 rad from the
planner's path (R: 0.0040), none ended in upstream's timeout. The carried bottle's clearance from everything
observed was at least 0.054 m on every checked path; the smallest readings of all, about zero and 0.007 m, are in
the unchecked lift beside a low thing that stands next to the bottle on two of the starts.

## 10. The case neither version completes

Both runs are the same up to the lift (the same commands on the same start). The other bottle is moved onto the
chosen place while the hand comes down on the bound one; the task's monitor sees it displaced (no cancel: it is not
the bound bottle); the bound bottle is grasped and lifted. Then, from the public rows:

- **E** asks the checking planner for the carry to the place and is refused (`no_result`). **R** asks for no carry:
  its own recheck, the actor's revision, finds the place invalid first ("a standing bottle-like thing" at the place,
  ten cells standing in the footprint). Both are right about the place.
- Both then ask for the checked way down at the spot the bottle was lifted from, to put it back. **The planner
  refuses it** (`plan_failed`, the start state feasible, no constraint named). R asks once more, as its revision
  says for a refusal that names no collision, and gets the same answer.
- By the operator's engineering edits the hand does not open without an executed descent ("refusing a downward
  movement must not be interpreted as contact followed by permission to release"), so the relocation ends
  `bottle_held`: "the bottle could neither be set down at the place nor put back with the evidence a release needs;
  it is still in the hand".
- **Nothing in either bundle is written for a bottle that is still in the hand.** The next search chooses the
  drawer's grasp skill, whose conditions do not ask whether the hand is empty. Its fourteen moves towards the
  handle are sent with the bottle in the closed gripper, nine of them ending in upstream's timeout; the hand is not
  opened at any control step after the close on the bottle; the bottle leaves the gripper at the end of that skill.
  The drawer is not opened, the search ends at its bound on revisions, there is no declaration. Both models' own
  accounts say `incomplete` (`recover_not_stop` violated, `stable_relocation` unknown).
- One difference in what the bundles noticed: R's monitor raised the event the actor added in session 0018,
  `carried_bottle_lost`, at control step 1920, without a cancel. E's monitor raised nothing about the carried
  bottle. The event came after the loss and changed no outcome.

No run of the development or readiness stages had ended `bottle_held`: on the development start the same way down
was validated in both bundles' runs, and the actor had never been handed a record of this ending. The ending itself
is the operator's (edits E6 and E7 of the engineering baseline); what to do in it is a recovery decision neither
the baseline nor the revision has. The operator replayed the two refused requests on the recorded public frame
(host side; no simulator; not handed to an actor): the refusal of the carry comes from the thing standing at the
place, and the refusal of the way down is reproducible and marginal, a product of the conservative cover the
framework puts around a carried bottle and no evidence that the way down was blocked. It is told to the user in
full; the numbers stay on the host.

## 11. The registered readings

- **L1, changed search decisions: holds.** The content of the pool differs on the two-bottle start and on the
  one-bottle start (and so in the two change cases on it): on the one-bottle start a place whose body gap to the
  other bottle is 0.012 m is in E's pool and not in R's, which is the revision's gap rule. The first chosen sequence
  and the executed steps are the same in E and R on all five unchanged starts. In the place-taken case the requests
  differ as the revision says: R asks for no carry to the taken place and asks the refused way down a second time.
  In the second task's descent case the second relocation goes to another place of the top in R than in E; the two
  second searches start from different frames (R's return went on a checked path, E's unchecked return ended in a
  timeout), no named change of the revision is shown at work in that choice, and it is not counted.
- **L2, validated execution: holds.** R is a complete task on all seven starts on which E is one; each of R's 14
  checked trajectories with the bottle in the hand was followed within 0.0023 rad.
- **L3, outcome: no difference.** Helps: none. Hurts: none. Both complete: seven. Neither: one.
- **Attribution.** On new starts the revision changed pools and requests, and no outcome. Its effect on the planner's
  judgement and on the model's own account (a relocation judged as predicted where the baseline's was judged
  failed) is shown on one development start, the place-taken readiness case, and not on a new start: on the new
  start that case ended in `bottle_held` in both versions before the revision's other changes could matter.

"The evidence we want is: Experience → agent-generated model revision → changed search decisions → validated
execution on new starts." This round has the first three links, and the fourth in the sense of L2 (the revised
version executes on checked paths wherever the baseline completes). It does not have an outcome on a new start
that the revision improved.

## 12. Computational cost, apart from the outcomes

| | E | R |
| --- | --- | --- |
| control steps, the seven cases both complete | 13,110 | 12,830 |
| control steps, all eight | 15,152 | 14,872 |
| wall clock, all eight | 3,910 s | 3,903 s |
| searches / expansions | 23 / 588 | 23 / 588 |
| solver calls (inverse kinematics) | 184 | 171 |
| validations of a first step / refused | 10 / 0 | 10 / 0 |
| requests to the checking planner / refused | 56 / 2 | 63 / 2 |
| the planner's own wall time | 134 s | 217 s |

R's relocations take fewer control steps: its returns to the start pose are on checked paths and reach it, where
the baseline's unchecked return ends in upstream's timeout after about 150 control steps in every relocation of the
earlier task. In three of R's runs the drawer's own grasp of the handle, which the actor did not change, then took
about 160 to 420 control steps more than in E's run of the same case, with two to four moves ending in upstream's
timeout that E's runs do not have. Net over the seven completed cases: 280 control steps fewer (2%). R asks the
checking planner seven more times. The planner's wall time is as measured on a GPU shared with another user's job
and is no property of either bundle. Against the earlier version without checked motion, on the three unchanged
readiness starts, E sent 19% to 32% more control steps and took 24% to 52% more wall clock; a relocation asks the
checking planner six times.

## 13. Corrections and disclosures by the operator

1. **The first batch of simulator runs (seven, framework 0.19.0) is a rehearsal.** The arm did not follow the
   validated paths; the operator found it by its own reading of the first run, the rows did not show it. No
   criterion was read on that batch and it was not handed to the actor. The framework was corrected between the
   batches (0.19.1), which is a change of the framework inside the round; it is registered, and every later run has
   a new name.
2. The first form of that correction had a second defect, found by an offline check before any corrected run; no
   motion had been affected.
3. Two readings were added to the registered criteria after the first batch (following, R0; the clearance of the
   carried bottle, in R1). Both can only make passing harder.
4. **The gate.** The last part of the operator's clause (d) of R2 does not hold for the baseline. How the gate reads
   that was registered before the corrected runs, and the user was told before the session. Whether that reading
   was right is the user's to say.
5. The registered offset of one readiness change put the bottle too near another thing, and an earlier round's
   rule set that start aside; another registered rule was used, recorded before any run. One clause of R3 was
   reworded before any run because it named one task's behaviour for both.
6. A count in the operator's log was wrong (24 checked trajectories; the records have 26) and is corrected there.
   Two statements of the first log entry of the round (the service's memory; a planning time that was a path's
   duration) are corrected there as well.
7. The motion service's doctor was run once while an episode was running. No request collided and no `unknown`
   row followed; the rule since: the service is never asked during an episode.
8. Two things of the user's instruction were kept back from the actor and registered as kept back (section 6).
9. The place-taken case of the validation is derived, as registered, from each bundle's own run of the one-bottle
   case; both had executed the same place, so the two bundles met the same change.
10. The operator's first note on the place-taken runs said the hand had opened at the drawer. The rows show that
    the hand was not opened at any control step after the close; the note is corrected on the host side, and what
    is written in section 10 is the corrected reading. The cause of the refused way down in that first note was a
    guess; it was replaced by replays on the recorded frame.
11. Those replays are the operator's diagnosis. They are not handed to an actor.
12. The stage of frozen checks was reopened once, as registered in advance. Development episodes used: 23 of 36.
    One run per case and bundle everywhere.

## 14. What round 14 shows, and what it does not

**Shows, in the tested cases, one run each:**

- Friday's candidates, ranked by the actor's experience, are connected to a planner that checks collisions with the
  carried bottle attached, and the checked paths are what the arm follows (within 0.008 rad on 116 checked
  trajectories since the correction: 26 readiness, 35 development, 55 validation). Before the correction they were
  not, and the rows did not show it; the operator's own reading did.
- A path constraint that endpoint reachability misses is handled (the rack: a validated carry around what the
  straight line at the carry height passes through), on the development scene, where the earlier version's carry
  is blocked, and again on a new layout.
- A candidate that fails (refused by the checking planner in the baseline, invalidated by the hand-over's own
  recheck) leads to another that is validated and executed, on the development start.
- Both tasks keep the closed loop under the new motion interface: gate, monitor, cancel that discards the rest of
  a checked path, the look before the close, completion check; object protection held in every run that completed.
- An actor given public candidate, planning and execution records, without a diagnosis, revised the shared model
  (a recheck of the place before the carry, a second request after a refusal that names no collision, a checked
  return, a wider gap, a monitor event), each with a prediction; the revision changed search decisions as
  predicted and cost no completed case.

**Does not show:**

- An outcome on a new start improved by the revision (L3: no difference).
- A recovery for a bottle that stays in the hand: both versions lose it in the one case where the put-back was
  refused. This is a failure of object protection of the complete system, on record as such.
- That a refusal of kind `plan_failed` or `no_result` means the motion is impossible: upstream's planner names no
  violated constraint in them, and one of them here was marginal.
- Anything about how firmly a thing is held, about the unchecked moves (the descent to a bottle, the lift after the
  close, the last centimetres of a set-down, the rise after a release), or about space no camera sees. The lift
  still tilts the carried bottle, unwatched.
- A rate, or low-latency response: one run per case and bundle; perception is synchronous.
- The registered clause (d) of R2 in its last part stays not met for the baseline (readiness); C1 of round 13
  stays not met under its registered criterion.

## 15. Services, tests, and the state of the repository

The motion service and PyRoki, started by the operator for this round, were stopped at 07:54:23 CST; the SAM3
service was used as found and is left running. Whole suite of framework 0.19.1 on the CPU after the last run: 3016
passed, 1 skipped (07:51:16 to 07:53:53 CST); `ruff` clean; code hash `9159ec5c1b97...`, unchanged through every
run that was read. Budget: 10,195,243 of 15,000,000 used, 4,804,757 left; one actor session in this round
(317,022). **Nothing after commit `c317f76` is committed**: framework 0.19.1, this directory and the documents of
the round wait for the user's word.

## 16. Files of this directory

- `actor-session-0018/`: the hand-over of the session, as it was handed over (package, both tasks' programs,
  declarations and monitors, `revision.md`, `assumptions.md`, `expected_outcomes.md`, `lessons.md`).
- `engineering-baseline/`: the operator's edits to round 13's hand-over (`make_e0.py`, the package).
- `frozen-bundles.json`: the four frozen bundles with their hashes.
- `*.public.json` (39): public summaries of the runs, without the host's evaluation: 7 of the first batch
  (rehearsal), 8 corrected readiness runs of the baseline, 8 development runs of the hand-over, 16 validation runs.
  The two matched readiness runs of the earlier version are in the first batch.
- `checks/`: the operator's readings on the CPU from public records (following, the arm's rate, plan lengths, the
  offline first searches, the contracts of the hand-over).

## 17. At the commit (added 2026-11-20 about 15:55 CST; nothing above is changed)

The user's instruction of 2026-11-20, about 15:40 CST (PROJECT.md D61, the first item; in full in
`docs/agents/agent-a.md` A-0086): "Commit framework 0.19.1 and the Round 14 records as a scoped milestone. Include
the implementation, relevant tests, public records, and supporting documentation. Exclude host-only evaluations,
transcripts, run directories, and unrelated files. Preserve the original acceptance verdicts, limitations, and
earlier frozen results."

**Verdicts that stay as registered and as read above.**

- Readiness: R0 (following) and R1 hold; R2 holds in the user's words (a refused candidate led to an alternative
  that was validated and executed, and the run is a complete task), and the clause the operator had added in its
  registration, (d) "judged as predicted", is not met for the baseline; R3 holds. The session was opened under a
  gate rule registered before the corrected runs were read; whether that handling was acceptable is the user's to
  say and is not decided by this commit.
- The comparison on new starts: L1 (changed search decisions) holds; L2 (validated execution) holds; L3 (outcome)
  is "no difference": complete tasks with object protection, baseline 7 of 8, revision 7 of 8, the same seven.
- The eighth case is not a complete task in either version: a failure of object protection of the complete system
  (section 10). It is not relabelled, and the positive readings beside it do not replace it.
- Round 13's C1 stays not met under its registered criterion.

**Limits that stay with the result.** Validation concerns what the cameras show; the carried bottle is covered by
at most four slightly larger spheres, and one refusal of this round was a marginal one of that cover (sections 10 and 13);
the descent to a bottle, the lift after the close, the last centimetres of a set-down and the rise after a release
are not on checked paths, and the lift tilts the carried bottle with nothing watching it; a refusal of kind
`plan_failed` or `no_result` names no violated constraint; no set-down happened at a partly unseen place, so that
part of the registered evidence was not exercised; one run per case and bundle, so nothing is a rate; perception is
synchronous; the motion interface costs control steps and wall clock over the earlier version on unchanged starts,
and the revision's cost against the baseline is reported apart from the outcomes (section 12).

**Earlier frozen results.** The four bundles of this round (`frozen-bundles.json`) were rebuilt from the files of
this directory and of `records/2026-11-19-round-13/` under framework 0.19.1: registered manifest, entries of the
package, assembled program, expanded declaration, monitor and its specification, every digest equal to the freeze
record. The two bundles frozen in round 13 were rebuilt the same way under 0.19.1 with every digest equal. No file
of an earlier round's records is changed by this commit.

**Checked before the commit, on the CPU (2026-11-20 15:44 to 15:55 CST).** The whole suite of framework 0.19.1:
3016 passed, 1 skipped through the operator's launcher (the one skipped test asks the installed client for its
version and login state and needs the client on the path; run with it on the path, 3017 passed; it starts no
session); `ruff` clean on sources and tests; the code hash of the working tree, `9159ec5c1b97...`, is that of the
32 run summaries made after the correction (the 7 of the first batch carry 0.19.0's, `9af6d2b1c9a4...`); the 16
files of the actor's hand-over are byte for byte the host's copies, and the package of the engineering baseline is
the one the host kept; none of the 39 public summaries has a key of the host's evaluation in a public row; this
directory, the six new files of the framework and the added lines of every changed file were searched with 44
self-tested patterns for starts, seeds, change definitions, numbers of the host's evaluation and of the operator's
replay, credentials and session records, and the hits were read (the actor's own program state and documents, test
words, wall-clock milliseconds, values the program computed, public run names, paths named in the documents).
