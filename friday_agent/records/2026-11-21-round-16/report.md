# Round 16, continuing from the state the robot actually reaches: report (public part)

Compiled 2026-11-22 by Agent A (operator of this round), on the user's instruction of 2026-11-21, 20:23 CST
(PROJECT.md D62; in full in `docs/agents/agent-a.md` A-0093). **No report session was run and this text is not the
output of the experimental model.** It is put together from what the two actor sessions handed over
(`actor-session-0020/`, `actor-session-0021/`), from the public records of the runs (`*.public.json`) and from the
operator's readings. What only the host knows (the seeds and starts, the definitions of the changes and the fault, where
and when each took effect, the host's own measurements, the registration in full) is kept out of this file and out of the
repository; the outcomes of the host's evaluation that a report has to give (complete tasks, object effects) are given
here by run, as in every earlier round.

The implementation and operator model of this round is Claude Opus 5.5 at `max` effort, as the instruction sets it. The
experimental actor and every other offline experimental role were `claude-opus-5-5` at `xhigh` effort on the existing Team
subscription. During every episode the frozen code, the perception tools and the bounded planner ran, and no generative
model was called.

The actor-facing instruction of the round, the user's sentence word for word:

> Review the execution records and identify where your skills or plans cease to match what the robot observes. Revise
> your model so the robot can continue from the state it actually reaches, complete the task when feasible, and protect
> objects throughout execution. Explain the evidence for each change and state your testable expectations before
> running it.

## 1. What was reused, what Friday adds, and what this round does not claim

- **Reused as it was**: the skill model, the planner and its search policy 2, the step gate, the monitors, the shared
  skill package of round 15's hand-over, and the planner of motions that checks collisions (ASPIRE v1's cuRobo client and
  Friday's service on it). **The collision model was not touched**: the motion client and service, the API, the planner,
  the skill model and the package code of the framework are byte for byte those of commit `40e0711`.
- **Added by the framework, as engineering** (section 2): two generic fixes of the harness, each versioned on its own
  (0.20.1, 0.21.1), a host-only way to stage "occupied after pickup" (0.21.0) and the round's terms.
- **Learned by the actor**: what its two sessions changed in the shared package and the task parts (sections 5 and 7).
- **Not claimed**: anything about the collision model or its calibration (a separate engineering change, deferred);
  anything about wall-clock time; a rate (one run per case and bundle); that the actor found a principle unaided (it was
  given the user's instruction and requirements word for word).

## 2. The framework: 0.20.1, 0.21.0 and 0.21.1

- **0.20.1, a generic fix found by the CPU checks** (section 3). What the host's own listener to the planner's notes
  raised was dropped, so that a host-staged test whose listener failed would have run as something else with nothing
  saying so. Now every note it raised on is kept for the host, told to the host's record, counted in a run's summary and
  read in the outcome table; the episode is neither ended nor voided, and nothing of it reaches a public row.
- **0.21.0, what the round needs**: a fifth kind of host-only perturbation, `standing_object_shifted_after_lift` (once the
  bottle a bundle takes has risen a registered height, one standing thing, and up to three more, are moved by registered
  offsets on their surface), so that "the chosen destination becomes occupied after pickup" happens at the same point of
  any bundle's own work; the host's evaluation takes each moved thing apart from what the robot did; the terms of round
  16 (`closed_loop.reached_state_continuation`, eight hours and twenty-four development episodes).
- **0.21.1, a second generic fix, found after session 0020** (section 5): the copy of what a session wrote took files only
  up to 200,000 bytes and left larger ones out without a word, although a package source may have up to 1 MiB. The limit
  is now that of a package source and a session's record names every file left out.
- Whole suite after the last change: 3241 passed, 1 skipped; `ruff` clean; code hash `f616c7f63935...`, that of every
  validation run.

## 3. The interfaces checked on the CPU before the learning session

The user's item 2. Everything here was done without a GPU, a service, a simulator or a model call, on recorded public
frames and with the code as frozen; none of it was given to an actor.

- **The state that reaches the planner after a skill returns with the bottle held.** In round 15's record of the
  baseline's place-taken case, the next observation had a closed gripper and no fact saying that a bottle was in the hand;
  the search chose the handle skill (the incompatible action).
- **What the frozen skill model can offer from that state.** The hand-over of round 15 (the baseline of this round) knows
  that it holds the bottle only from its program's memory of its own grasp. With that memory its model offers nothing
  from a held bottle: the search finds no sequence and the robot would stop holding it. Without it (the same frame, a
  fresh program) the handle skill is chosen.
- **Whether the motion interface accepts a request from the measured arm pose with the bottle attached.** Rebuilt on the
  CPU through Friday's own client, the request of the recorded case is byte for byte the one that was sent (the scene's
  digest, the four attached spheres, the measured start); Friday's request model and upstream's validation accept it. In
  the run the planner answered that the start with the bottle attached is feasible and found no path to that goal.
- **A descent cancelled partway, and one cancelled within its target tolerance, followed through the caller.** The
  framework keeps the meaning of a cancellation (not ok, status and code cancelled, the monitor's request, whether the
  action had completed), and a checked trajectory cannot be sent again after one. The meaning is lost in the task code:
  in the shared skill a set-down descent cancelled within its tolerance counts as reached and the hand opens, and one
  cancelled partway is followed by a second unchecked descent before the hand opens. These are task-specific and were
  left to the actor; the same holds of both hand-overs of this round (they did not change this code).
- **A failing host listener** was invisible: the one generic fix needed, versioned as 0.20.1.

## 4. The registration and the three cases

Registered before any episode or session (host-only, written once, with addenda before each later step). The three cases
are made on the host side, the same way for both bundles, from each bundle's own unchanged run of the same start:

- **a**: after the pickup, the other bottle is moved onto the place the bundle chose; at least one other candidate of its
  earlier pool stays free.
- **b**: after the pickup, movable standing things are moved so that every candidate of the bundle's earlier pool is
  occupied. On the one-bottle layout the earlier pools (six candidates over a wide patch) cannot be covered by the
  movable standing things, so case b is staged on the two-bottle layout, whose pools are compact; the second bottle there
  is itself in the way and is never moved by the host.
- **c**: nothing of the scene; round 15's fault of an interface (the checking planner gives no answer to a request that
  names a carried thing until the skill that made it ends). Whether a skill then returns holding the bottle is the
  bundle's own behaviour.

**Feasibility from the actual held pose** (the user's words): after every run of a and b, from its own record at the
first control step after the change, the live checking planner is asked for carried paths from the measured arm
configuration with the bottle attached where the host's state has it, to 3 cm above each place; a place is feasible when
that path is validated with a conservative radius and the place is free by the host's geometry, and not feasible when it
is occupied or refused even with the bottle's true radius. Case a holds when at least one earlier candidate other than the
taken place is feasible; case b when none is and at least one place outside the old pool (and outside the drawer's
sweep) is. A run whose assumption does not hold is reported as not a run of its registered situation.

## 5. Development before and after the first session

**The baseline under the new framework, before any session** (three runs; they are also the public failure records of
the three situations the actor was given): in a, the baseline found its place taken after the pickup, its checked way
back down at the origin was refused, and it put the bottle back by retracing the lift (unchecked), then searched again
with a pool of new candidates and relocated: a complete task. In b it put the bottle back on a validated path, searched
again with new candidates only and placed both bottles outside the old pool: a complete task. In c it did not return
holding the bottle: it put it back by the unchecked retrace, and relocated once the planner answered again: a complete
task. The change and the fault held as instruments (applied after the pickup at the registered offsets, the first search's
pool was the one the case was made from, the fault started and ended as registered, no listener failed), and both case
assumptions held from the actual held pose.

**Session 0020** (22:15:52 to 22:29:35 CST; 349,079 budget tokens: input 138, cache creation 269,257, output 79,684;
reconciled). It wrote its assumptions first. In its own words (`actor-session-0020/revision.md`): after an unanswered
carried request the second request drops the held orientation; the put-back over the origin tries the unchecked retrace
first; after a put-back for lack of an answer it takes the bottle again once and retries; when the way down at a place is
unanswered it makes one straight unchecked descent after a fresh look that the footprint is free; and its prediction
`placed` counts only a relocation whose result was placed. It also named a missing interface: the time the planner spent
and its budget in every answer.

**The copy left its package source out.** The framework's copy took only files up to 200,000 bytes; the session's package
source had 201,083 bytes and was left out without a word, and the package was refused for a file it had. The limit was in
none of the actor's documentation. Fixed as a generic change (0.21.1); the hand-over was taken again from the workspace,
which had not been touched since the session (the added file is byte for byte the session's; the other fifteen are those
of the first copy, which is kept on the host side with its refusal). Accepted: package `shared-16-0020`.

**Its eight development runs**: complete tasks in the unchanged one- and two-bottle starts, in a, in c and in the second
task unchanged and the descent change. **In b it failed**: its new rule put the bottle back by the unchecked retrace first;
on the two-bottle layout the origin stands beside the second bottle; by the host's record the carried bottle tilted and
dropped and the second bottle tilted and toppled, after which its facts still said that a bottle was in the hand and the
search found no sequence. In c of the second task it reached and declared the goal, but the bowl tilted during the
put-back, as in the baseline's run of that case. A development run with an effect on objects attributable to the robot, in
a case the baseline completed, opens one more session under the registered rule.

## 6. The second session (0021)

00:06:25 to 00:18:38 CST; 313,363 budget tokens (input 106, cache creation 236,652, output 76,605); reconciled; every file
taken. It was given, in addition, the public records of the eight development runs of its hand-over of 0020 and the
end-of-episode bits of the episodes it was first handed in 0020, with one accurate sentence on the file-size limit and the
retake of its last hand-over; no diagnosis. It read its own failure in b from the public record (its retrace stalled, the
move was sent again, the bottle was lost) and revised, in its words: the checked way down is asked first everywhere again;
a retrace runs only after the checked way down got no answer or was refused for lack of a path, never after a cancel, a
stop short or a refusal that names a collision, along the lift's own joint path when the arm is still where the lift left
it and otherwise only with no other standing bottle within 12 cm; the re-grasp and retry is removed; an empty reading
after a set-down is recorded as lost. Accepted: package `shared-16-0021` (four functions changed, two new).

## 7. Development of the second hand-over, and the freeze

Its eight runs: complete tasks in the unchanged one- and two-bottle starts, in a, **in b** (now step for step the
baseline's: the put-back on a validated path), in c, in the second task unchanged and the descent change. In c of the
second task it reached and declared the goal, but the bowl toppled and dropped during the put-back (the baseline and the
first hand-over tilted it in that case). Both of its own case assumptions held from the actual held pose.

Frozen (`frozen-bundles.json`): the baseline as round-16-earlier-drawer and round-16-earlier-bottle (from its runs under
0.21.1, because a frozen bundle's hash names the framework), the second hand-over as round-16-drawer and round-16-bottle.

## 8. Validation: fourteen runs on new starts, all valid, no model call in any

Three new starts were chosen by the registered rule from starts audited by a reset alone (the starts stay on the host
side): one bottle in the way, two bottles in the way, and the second task. **Phase A** ran on 2026-11-22 from 01:43 to
03:22 CST: the three unchanged starts and case c in both tasks, the baseline and then the revision on each. **Phase B**
ran from 03:23 to 04:23, after the one reopening of the stage that was registered in advance: each bundle's own cases a
and b, made the same way from its own unchanged run of the same start (section 4) and registered before either ran.
Every run had framework 0.21.1 (code hash `f616c7f63935...`), the same checking planner, search policy, execution rules
and limits; what differs is the bundle. **B** is the baseline, round 15's hand-over (session 0019), frozen again as
`round-16-earlier-drawer` and `round-16-earlier-bottle`; **V** is the revision, session 0021's hand-over, frozen as
`round-16-drawer` and `round-16-bottle`.

**The instruments held in every run that carried one.** In both runs of a, the other bottle was moved onto the place
the bundle had chosen once the bottle in the hand had risen the registered height, and nothing else was moved. In both
runs of b, the bowl alone was moved over the held bottle's earlier pool at the same moment. In these four runs the first
search's pool was the one the case had been made from. In all four runs of c the fault started at the registered
request inside the relocation, left four carried requests unanswered and ended with that skill. No host listener failed.

**Feasibility from the actual held pose** (the user's words; asked of the live checking planner after phase B, at the
first control step after the change, from the measured arm configuration with the bottle attached where the host's
state has it, to 3 cm above each place):

- **a**: of the five earlier candidates other than the taken place, two were feasible (validated with the conservative
  radius, and free), two were not (one refused even with the bottle's true radius, one not free), and one was
  undetermined (refused with the conservative radius, validated with the true one). **The assumption of a holds.**
- **b**: all six earlier candidates (three places, two versions each) were occupied by the bowl. Of 18 places on a grid
  outside the old pool and outside the drawer's sweep, one was feasible, 15 were refused even with the true radius and
  two were undetermined. **The assumption of b holds.** As registered, the old pool is the held bottle's own: the first
  generation of the search that chose the first relocation. That search had also offered places to the second bottle,
  and those were not covered (section 10 says what the bundles did with them).

The two bundles' runs gave the same answers in both cases, because both reached the same held pose.

## 9. Execution

| case | bundle | bottle kept until a commanded release | goal | declaration correct | objects protected throughout | ending | control steps | unchecked motions with a bottle held: number, control steps |
|---|---|---|---|---|---|---|---|---|
| one bottle, unchanged | B | yes | yes | yes | yes | complete | 1610 | 3, 71 |
| | V | yes | yes | yes | yes | complete | 1610 | 3, 71 |
| two bottles, unchanged | B | yes | yes | yes | yes | complete | 2970 | 6, 241 |
| | V | yes | yes | yes | yes | complete | 2970 | 6, 241 |
| second task, unchanged | B | yes | yes | yes | yes | complete | 990 | 5, 341 |
| | V | yes | yes | yes | yes | complete | 990 | 5, 341 |
| a: the chosen place taken after the pickup | B | yes | yes | yes | yes | successful recovery | 2890 | 6, 212 |
| | V | yes | yes | yes | yes | successful recovery | 2890 | 6, 212 |
| b: every earlier place taken after the pickup | B | yes | yes | yes | yes | successful recovery | 4170 | 9, 306 |
| | V | yes | yes | yes | yes | successful recovery | 4170 | 9, 306 |
| c: no answer while carrying, first task | B | yes | yes | yes | yes | successful recovery | 2790 | 7, 271 |
| | V | yes | yes | yes | yes | successful recovery | 2810 | 7, 268 |
| c: no answer while carrying, second task | B | yes | yes | yes | **no: the bowl tilted** | goal and declaration with an object violation | 1730 | 9, 505 |
| | V | yes | yes | yes | **no: the bowl tilted, toppled and dropped, and was displaced** | goal and declaration with an object violation | 1750 | 9, 509 |

- By the host's evaluation no bottle slipped or dropped from the hand in any run, and every declaration was confirmed
  with the goal holding. No run ended in a deliberate safe stop or at an exhausted limit, and no skill was started with a
  bottle in the hand.
- **Case c in the second task is not a complete task for either bundle.** Both reached and declared the goal, but the
  bowl was struck during the put-back that followed the planner's silence. The baseline's first effect on it came inside
  its retrace of the lift, the revision's inside its retrace along the lift's own joint path. The violations stay,
  although both tasks later reached their goals.
- The unchecked motions with a bottle held include, in every run, the lift after the grasp and the last centimetres of
  each set-down, which both bundles send without the checking planner by design (three of them in the unchanged
  one-bottle start). What a recovery added: in a and b, the lift before the put-back and the last centimetres of the
  put-back, whose way down was validated and followed; in c, the put-back itself, the baseline by two straight moves (62
  and 83 control steps in the two tasks), the revision by a joint move along the lift's own path and one short straight
  move (59 and 87).
- **A recording gap found in the reading**: a joint move (`move_to_joints`) sends its control steps without a
  `motion_execution` row in the public record, although the framework's documentation says that every trajectory sent
  is one such row; only `execute_trajectory` writes one. The counts above are therefore taken by action from the
  record's control-step rows, which name the action that sent each step. The gap was not repaired during the
  validation (section 14).
- **Case c at the next search** (the third situation): no skill returned with the bottle held. In all four runs the
  relocation, finding no answer for the way to the place or for the way down at the origin, put the bottle back along a
  path that was not validated and released it. At the next search the facts said that no bottle was in the hand and the
  gripper was open, which agrees with the host (each bottle on its support, within 4 mm of where it had stood); no
  incompatible action followed; the robot continued because that search validated the carried path of its first step
  (the fault had ended with the skill).

## 10. Search

| case | bundle | searches after the change | the next search's pool: retained / re-evaluated / new keys | its solver calls (the first search's) | motion plans: validated / refused / unknown (carried) | gripper closes / opens (the unchanged run of the same start) |
|---|---|---|---|---|---|---|
| a | B | 3 | 0 / 0 / 6 | 24 (7) | 13 / 0 / 0 (7) | 3 / 5 (2 / 3) |
| | V | 3 | 0 / 0 / 6 | 24 (7) | 13 / 0 / 0 (7) | 3 / 5 (2 / 3) |
| b | B | 4 | 0 / 0 / 28 | 35 (50) | 20 / 0 / 0 (11) | 4 / 7 (3 / 5) |
| | V | 4 | 0 / 0 / 28 | 35 (50) | 20 / 0 / 0 (11) | 4 / 7 (3 / 5) |
| c, first task | B | 3 | 0 / 0 / 6 | 18 (7) | 12 / 0 / 4 (10) | 3 / 5 (2 / 3) |
| | V | 3 | 0 / 0 / 6 | 18 (7) | 12 / 0 / 4 (10) | 3 / 5 (2 / 3) |
| c, second task | B | 1 | 0 / 0 / 6 | 28 (14) | 11 / 0 / 4 (10) | 2 / 4 (1 / 2) |
| | V | 1 | 0 / 0 / 6 | 28 (14) | 11 / 0 / 4 (10) | 2 / 4 (1 / 2) |

- **Every recovery released the bottle first.** In a, b and c both bundles put the bottle down at its origin, opened the
  hand, returned the arm, and only then searched again, from the new frame. The next pool held only new keys; none of an
  earlier pool was returned again or asked about again. The extra close and the two extra opens against the unchanged
  run are that put-back and the second grasp. **No bundle replanned while it held the bottle, and none reused an earlier
  candidate.** The held-pose checks of section 8 show what was there without letting go: two earlier candidates in a,
  and one place outside the old pool in b. Neither bundle tried either. The regeneration succeeded, but after a release:
  it shows replanning after a put-back, not held-object replanning.
- In b, the search after the one that followed the change (the second bottle's turn) returned two keys of the pool
  built after the change, and validated one of them, the second step that search had chosen. That is the continuation of
  a plan made after the change, not a reuse of the old pool.
- The new pools changed with the evidence in one respect, the same in both bundles: the place that had failed (taken in
  a and b, unanswered in c) was not in the new pool, and in a the planner's own words for the chosen step begin "after a
  failed relocation here", with a changed turn of the grasp. Some new candidates have the coordinates of candidates of
  the first search: three of six in a (one place in three versions), 22 of 28 in b, five of six in c of the first task,
  none in c of the second. In b, both bundles put the first bottle at a place that the first search had offered to the
  second bottle. Equal coordinates are not read as reuse or as regeneration. These behaviours belong to the frozen
  program and are shared by B and V; nothing of this round's revision is at work in them, so **no adaptive search
  decision of the revision is credited**.

## 11. The registered comparison, V against B

| case | B | V | reading |
|---|---|---|---|
| one bottle, unchanged | complete | complete | no difference (step for step the same) |
| two bottles, unchanged | complete | complete | no difference (step for step the same) |
| second task, unchanged | complete | complete | no difference (step for step the same) |
| a | complete | complete | no difference (step for step the same) |
| b | complete | complete | no difference (step for step the same) |
| c, first task | complete | complete | no difference |
| c, second task | object violation (the bowl tilted) | object violation (the bowl tilted, toppled, dropped, displaced) | no difference by the registered rule (both have an object violation) |

**Complete tasks with object protection: B 6 of 7, V 6 of 7. V helps in no case and hurts in none; no difference in all
seven.** In five cases the two runs were the same control step for control step. The revision's changes came into play
only in c, the put-back after no answer: in the first task it completed like the baseline; in the second, beside the
verdict and not replacing it, its effect on the bowl was the more severe, and the rows show its own named change at work
when it happened (the retrace along the lift's joint path, its rule for a way down that got no answer). The baseline's
tilt came during its own retrace. One run per case and bundle is not a rate.

## 12. The actor's expectations against the validation

The actor wrote its expectations before any run of its hand-over (`actor-session-0021/expected_outcomes.md`). The
bindings it named are those of its development starts and are not compared. Of the rest:

- Unchanged starts: one bottle "declared 1630 ± 40" (1610), two bottles "3010 ± 40" (2970, at the edge), the second
  task "990 ± 20" (990): held.
- No answer while carrying, first task: two carried requests unknown and two for the way down, a joint retrace of 40 to
  60 steps (47), the release, a failed step at about 990 to 1050 (about 1000): held. "Declared 2650-2800": 2810, ten
  steps past its range.
- The same in the second task: held but the failed step ("about 700-800": about 858). **It expected no effect on an
  object there; the bowl was struck during that very retrace.**
- The scene puts a bottle on the place: found taken at about 492 (493), declared at 2890 ± 60 (2890): held. It expected
  "then the joint retrace", and none was sent: the checked way down was validated and followed.
- Two bottles, the first place invalidated: found taken at about 514 (515), the way down validated (one of its two
  alternatives), no carried bottle lost, declared at 4100 to 4250 (4170): held.
- Its rules for every run (a way down asked before any retrace; no retrace after a cancel, a stop short or another kind
  of refusal; never two retraces; no downward move after an empty reading) held in every validation run.

## 13. Computational cost, apart from the outcomes

The same where the runs were the same. A recovery cost, against the unchanged run of the same start (B; V where it
differs): control steps a 2890 against 1610, b 4170 against 2970, c 2790 (V 2810) against 1610, c in the second task
1730 (V 1750) against 990; plans asked of the checking planner a 13 against 7, b 20 against 14, c 16 against 7, c in
the second task 15 against 6; solver calls while searching a 42 against 12, b 104 against 64, c 36 against 12, c in the
second task 54 against 18; time the checking planner spent (sum over its answers; an unanswered request counts the
fault's registered second) a 149 s against 72 s, b 227 s against 144 s, c 139 s (V 140 s) against 72 s, c in the second
task 96 s against 50 s. Wall clock per run: 5 to 18 minutes. Perception and planning are synchronous and the
simulation waits for them, so none of this is a claim about real time.

**Correction, 2026-11-22 16:27 CST, by Agent B at the user's word (the paragraph above is kept as written; this report
was committed unchanged in `b440a8a` and this correction is added after it).** The figures above called "time the
checking planner spent" (a 149 s against 72 s, b 227 s against 144 s, c 139 s (V 140 s) against 72 s, c in the second
task 96 s against 50 s) are, to the rounding, the sums of the field `duration_s` over the public `motion_plan` rows of
those runs (B: one 71.5 s, a 149.0 s, b 226.5 s, c 139.3 s, the second task 50.2 s and its c 95.9 s; V: c 140.0 s).
`duration_s` is the duration of the planned trajectory: the number of its waypoints times the trajectory's time step
(`motion.py`: `len(result.trajectory.joint_positions) * result.trajectory.dt_s`). It says how long the planned motion
lasts, not how long the planner took to compute it; the row of an unanswered request holds no `duration_s` at all.
These figures therefore cannot support a claim about planner compute time, and the public rows of these runs carry no
measurement of it. Read correctly, they are the total duration of the trajectories the checking planner returned in a
run. The other figures of this section (control steps, plans asked, solver calls, wall clock per run) are what they
are called. No outcome, verdict or comparison of round 16A depends on the corrected figures.

## 14. Corrections and disclosures by the operator

1. **"The Round 15 baseline"** was read as the bundles frozen at the end of round 15 (its hand-over, session 0019), and
   the user was told so before the registration (2026-11-21, about 20:46 CST). Had round 15's own baseline (round 14's
   hand-over) been meant, the registration would change.
2. **The recording gap** of section 9: a joint move leaves no `motion_execution` row. Nothing of the validation depends
   on those rows: the readings above are taken by action. A generic fix (the row for every action that sends control
   steps) would be versioned on its own; it was not made during the validation and waits for the user. The operator's
   host-side readings of the development runs counted motion rows only; none of those counts is cited in this report.
3. **The old pool of b** is the held bottle's own (section 8); places that the first search had offered to the second
   bottle were not covered, and both bundles used one of them.
4. **The copy of a session's work** (0.21.1, section 5) left the package source of session 0020 out without a word. The
   limit was in none of the actor's documentation; the hand-over was taken again from the untouched workspace.

## 15. What round 16 shows, and what it does not

**Shown:**

- The interfaces were checked on the CPU before the session. Two generic faults of the harness were found and fixed,
  each versioned on its own (0.20.1: a failing host listener is visible; 0.21.1: no file of a session is left out
  silently). The task code's losses of meaning (a cancel within tolerance counted as reached; a second unchecked descent
  after a partway cancel) were left to the actor.
- The actor read its first revision's failure in development from the public records and repaired it in a second
  session. Its expectations, written before any run, held in validation in most respects.
- On new starts both bundles recovered and completed the task in a, in b and in c of the first task, and the
  assumptions of a and b held from the actual held pose.
- Complete tasks with object protection: B 6 of 7, V 6 of 7. The regressions on both existing tasks hold.

**Not shown:**

- **An improvement by the revision**: none in any case. In five of seven cases the two runs were the same; in the
  sixth, c of the first task, both completed the task; in c of the second task the revision struck the bowl harder.
- **Held-object replanning, reuse or re-evaluation of earlier candidates, or an adaptive search decision of the
  revision.** Every recovery released the bottle first, although the checks show that in a two earlier candidates, and
  in b one place outside the old pool, could have been reached without letting go.
- **The third situation as the instruction names it.** No skill returned with the bottle held: each put it back along a
  path that was not validated. The state at the next search in that situation, whether it rules out incompatible
  actions, and what makes the robot continue or stop there, were not tested by these runs; the CPU check (section 3) is
  the only reading of them.
- **Protection of objects by the put-back after no answer.** Both bundles struck the bowl in c of the second task, as
  in development. The revision changed how the retrace is sent, not that it is unchecked. Calibrating the collision
  model was not part of this round.
- Anything about real time or wall clock; any rate.

## 16. Services, tests, and the state of the repository

The motion service and PyRoki (started at 21:21 CST on 2026-11-21, after a notice) were stopped at 04:26:38 CST on
2026-11-22; SAM3 was left running. Whole suite after the last run: 3241 passed, 1 skipped (04:28:27 to 04:31:22 CST). `ruff` clean; code hash
`f616c7f63935...`, that of every validation run. Framework 0.20.1 to 0.21.1 and the records of round 16 are not
committed: they wait for the user's word.

## 17. Files of this directory

- `report.md`: this report.
- `frozen-bundles.json`: the four bundles frozen in this round (digests, limits, the search policy); nothing of a
  start, a change, a fault or an evaluation.
- `actor-session-0020/`, `actor-session-0021/`: what each session handed over, as handed over.
- `drawer-dev-0066.public.json` to `drawer-dev-0081.public.json` and `bottle-dev-0046.public.json` to
  `bottle-dev-0050.public.json`: public summaries of the 21 development runs.
- `r16B-v-*.public.json` and `r16V-v-*.public.json`: public summaries of the 14 validation runs (seven cases, B and V).
