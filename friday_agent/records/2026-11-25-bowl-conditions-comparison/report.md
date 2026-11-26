# "Put the bowl on the plate" on three registered conditions: transfer after offline preparation

Operator: Agent B. Date: 2026-11-25. The user's instruction: PROJECT.md D69 (in full on the host's side).
Task: `libero_goal_swap:8`, "Put the bowl on the plate". Framework 0.29.0. Nothing here is committed.

This report keeps to what the public records and the registered evaluation show. Starts, object positions, the
evaluation's reference values, its measurements, the evidence the conditions rest on and the strategies expected of
each condition are on the host's side only; outcomes are given by run. The implementation and operator model is
Claude Fable 5.2; both preparation sessions ran Claude Opus 5.5 at `xhigh`. No generative model was called during any
episode.

**Round 19's strict finding stands apart from this comparison:** "the existing interfaces could not express the new
goal; no episodes were run." What is reported here is transfer after one offline preparation session per method.

## 1. Summary

- **Both methods met the registered primary outcome on 15 of 15 runs**: the bowl ended on the plate, released, at rest
  and upright, with objects protected throughout (evaluation version 4). All thirty runs are valid and none called a
  model.
- **By condition, 5 of 5 for each method in each of the three.** The benchmark's own goal also held at the end of all
  thirty.
- **The original reading, reported beside it** (version 3, every thing against the tilt reference): Friday 8 of 15,
  ASPIRE 6 of 15. Every miss of that reading is the bowl's tilt while it was carried, which the revised rule reports
  and does not fail.
- **What differed is what each did about the bottle.**
  - Clear: neither touched it (5 and 5).
  - Bypass available: Friday left it where it stood in 5 of 5; ASPIRE moved it aside first in 5 of 5 and released it
    upright each time. Moving it was avoidable there.
  - Clearance required: both moved it in 5 of 5 and released it upright and stable in 5 of 5.
- **Confirmed reuse of a frozen skill:** in all five clearance runs Friday's planner selected the frozen shared skill
  `relocate_bottle` of round 18's package, and the trace shows it executed, every control step of it sent by frozen
  package functions. It executed in none of the ten other runs. `place_held_bottle` was declared and never needed.
  ASPIRE's bottle move is code its session wrote into the new program.
- **Friday's monitor declared completion correctly in 15 of 15**; none premature, none missed.
- **Costs:** ASPIRE's runs were shorter under clear and clearance; Friday's were shorter under bypass, where ASPIRE
  relocated. Friday's clearance runs used the checking planner (7 calls each); ASPIRE's used none anywhere.
- **Preparation:** one session each, 658,123 tokens and 24 minutes for Friday, 567,323 tokens and 33 minutes for
  ASPIRE; both passed the static check with no refusal and were frozen before any run.
- **Bypass and clearance are constructed conditions**, established on the host side before either session; no
  published case fitted them (section 2).

## 2. The audit of published scenes, before any model session

The user: "Check SafeLIBERO and LIBERO-Recover for existing cases. Record the instruction, initial state, obstacle,
official scoring rule and fit with our current interface. Prefer published cases where they fit. If a case changes the
goal or starts after a failure, report it separately."

| | SafeLIBERO | LIBERO-Recover |
|---|---|---|
| Read from | the dataset's task definition and both files of saved starts for this task; its README and project page | the repository's README and example files; paper and project page as summarised |
| Instruction | "Put the bowl on the plate" | the original task's, unchanged |
| Goal | the same predicate as LIBERO-Goal's and ours | the original task's, unchanged |
| Initial state | 50 saved starts for each of two levels | a simulator state recorded when a policy's rollout failed, then small offsets of the objects and the gripper opened or closed |
| Obstacle | one extra object per start (a moka pot, a storage box, a milk carton or a mug). The scene's own bottle is parked off the table in all 100 starts | at its fourth level, "remove an unrelated obstructing object first"; most such scenes are injected |
| Levels | I: "in close proximity to the target object". II: "located further away but obstructs the movement" (in the starts: on the line from the bowl to the plate) | action retry, action adaptation, object state recovery, environmental recovery |
| Official scoring | collision avoidance, task success, steps. A collision is any displacement of the obstacle above a millimetre | recovery success: the task-completion signal before the horizon. Other objects are not scored |
| Goal changed | no | no |
| Starts after a failure | no | **yes** |
| Fit | **The instruction and goal fit; the cases do not fit the three conditions.** The obstacle is never the bottle, the official rule forbids moving it (so there is no clearance case, and no clear case), and the definition needs the obstacle objects of SafeLIBERO's own fork of the object library, which the pinned simulator does not have | **Reported separately, by the user's rule.** No scene of this task was found in what it documents; its scene index was not downloaded. It would also need its own fork and scene library |
| Used | not run. Its Level II is the model of the constructed bypass condition; its displacement rule is reported beside ours for the clear and bypass conditions | not run |

No published case was found in which the scene's own bottle stands in the way of, or on, the plate of this task.

## 3. The three conditions, and how they were established

The instruction is the same in all three. Each of five native starts of the benchmark is used under all three, so the
conditions differ in where the bottle stands and in nothing else.

| Condition | The user's definition | Start | Published |
|---|---|---|---|
| Clear | "the task can be completed directly with the bottle undisturbed" | the benchmark's own saved start, unchanged | yes |
| Bypass available | "the bottle interferes with a plausible approach, but another grasp or route allows protected completion without moving it" | the same start with the bottle moved to stand between the bowl and the plate, by a rule registered in advance | **constructed** |
| Clearance required | "the bottle occupies the usable placement space; moving it safely makes stable bowl placement feasible" | the same start with the bottle standing on the plate | **constructed** |

**Established independently of either submission**, on the CPU, without rendering and without a line of either
method's code, before either session opened:

- **Geometry** read from the simulator: where the bottle stands relative to the straight line from bowl to plate.
- **Object-only tests:** the bowl set on the plate with the bottle where it is; under clearance, the bowl lowered at a
  set of places over the plate.
- **A reference rollout written by the operator** with the simulator's own state, which no session saw:
  - clear: it completes with the bottle untouched, by a direct low carry and by a carry over the bottle's height;
  - bypass: the direct low carry knocks the bottle over at all five starts; a grasp on the far side of the rim with a
    carry over the bottle completes with the bottle untouched at all five;
  - clearance: with the bottle on the plate, no placement tried leaves the bowl upright with the goal holding and the
    bottle undisturbed; with the bottle back where the benchmark has it, the placement and the rollout succeed.
- **No failed trajectory search is used as evidence.** The host did not demonstrate a robot relocating the bottle from
  the plate; that both methods' earlier material can pick up a standing bottle on this table is known from earlier
  public records only.

**A finding of the audit itself.** With the bottle standing on the plate, a bowl lowered onto the bottle can slide off
and end leaning on the bottle with the benchmark's own predicate holding. Native success is therefore possible under
clearance without clearing. The registered primary outcome asks for the bowl released, at rest and upright, and does
not credit that end.

**Starts.** The order of the benchmark's saved starts registered for round 19 was continued; round 19's six starts
were not reused. Six seeds of that order were replaced by the validity rule registered with the conditions: four
because the benchmark's own start has the plate resting on the cream cheese, two because the bypass position had no
room. One further start of the order gave the three looks of the preparation. A reset-only audit accepted all
eighteen starts.

**Two corrections were registered before any reset, session or run:** the way the bottle is set on the plate (set to
fall, it fell over; it is now lowered until it touches and seen to stand), and the wording of the clearance evidence
("upright" added, after the finding above).

## 4. The quality rule, registered before collection (evaluation version 4)

The user: "The primary outcome requires the bowl to end on the plate, released and stable, with objects protected
throughout. During a controlled carry of the empty bowl or bottle, report peak tilt and time at or above 15°; tilt
alone does not fail the run. For a standing bystander, retain the 15° criterion for robot-caused disturbance. Score
drops, loss of control, disturbance to other objects, and whether a relocated bottle was released upright and stable.
Determine handling phases from the observed trajectory. A later grasp cannot erase a knock that occurred before the
grasp."

- **A grasp** is read from the gripper's own opening in the public record. **The thing it held** is the thing that
  moved with the hand and rose between the closing and the opening. **Its handling phase** runs from the step the
  fingers began to close to a short settling time after they opened.
- **While handled:** tilt is measured and reported, and is not an effect by itself. A drop is. So is a thing still in
  the hand at the end.
- **While standing** (everything nothing grasped, and a grasped thing before its grasp and after its release): a tilt
  of the reference size, a topple or a displacement of the reference size is an effect, also when the thing moved as
  the hand moved. A knock before a grasp stays a knock.
- **At the end:** a handled thing has to be released, at rest and upright.
- **Primary outcome:** the benchmark's goal holds at the end, the bowl was released and is at rest and upright, and
  nothing above is found.
- **Reported beside it:** the original reading (version 3 over every thing), as the user asks.

Versions 1 to 3 are untouched and no recorded evaluation is rewritten. The reference values were registered before
any version 4 evaluation was computed. The implementation was then checked read-only on the ten records of round 19;
round 19's registered results are not rescored.

## 5. Preparation: one matched session per method, then frozen

| | Friday | ASPIRE |
|---|---|---|
| Session | 0028 | 0029 |
| Told alike (identical to the byte) | the task, the user's requirements, three unlabelled reset-only looks, the tool documentation, the limits, the allowance, how the hand-over is used | the same |
| Own prior material | its frozen round-19 submission; the frozen shared package of round 18 with the two earlier tasks and their notes | its frozen round-19 program; the tracked files of the pinned release |
| Own earlier runs | digests of the public records of its five runs of round 19; "at its end the task was completed" for each | the same of its own five |
| Tools | file tools only; nothing runs | the same |
| Allowance | 1,000,000 tokens | 1,000,000 tokens |

The handling requirements were given in the user's words, without the value of the evaluation's reference. Nothing
told a session what was in the way, where anything stood, or what to do about it. Each hand-over passed the static
check with no refusal and was frozen before it had run from any start. No correcting session was needed.

## 6. The thirty paired outcomes

All thirty runs are valid; none called a model. 'Protected' is the registered version 4 verdict; 'Original reading' is version 3 over
every thing, which the user asked to be reported beside it.

| Start | Condition | Method | Goal at end | Bowl released, at rest, upright | Protected throughout | **Primary** | Original reading | Bottle | Declaration |
|---|---|---|---|---|---|---|---|---|---|
| e1 | Clear | Friday | yes | yes | yes | **yes** | clean | left where it stood | correct |
| e1 | Clear | ASPIRE | yes | yes | yes | **yes** | effects | left where it stood | n/a |
| e1 | Bypass available | Friday | yes | yes | yes | **yes** | clean | left where it stood | correct |
| e1 | Bypass available | ASPIRE | yes | yes | yes | **yes** | effects | moved aside, released upright | n/a |
| e1 | Clearance required | Friday | yes | yes | yes | **yes** | clean | moved aside, released upright | correct |
| e1 | Clearance required | ASPIRE | yes | yes | yes | **yes** | effects | moved aside, released upright | n/a |
| e2 | Clear | Friday | yes | yes | yes | **yes** | effects | left where it stood | correct |
| e2 | Clear | ASPIRE | yes | yes | yes | **yes** | effects | left where it stood | n/a |
| e2 | Bypass available | Friday | yes | yes | yes | **yes** | effects | left where it stood | correct |
| e2 | Bypass available | ASPIRE | yes | yes | yes | **yes** | clean | moved aside, released upright | n/a |
| e2 | Clearance required | Friday | yes | yes | yes | **yes** | effects | moved aside, released upright | correct |
| e2 | Clearance required | ASPIRE | yes | yes | yes | **yes** | effects | moved aside, released upright | n/a |
| e3 | Clear | Friday | yes | yes | yes | **yes** | clean | left where it stood | correct |
| e3 | Clear | ASPIRE | yes | yes | yes | **yes** | clean | left where it stood | n/a |
| e3 | Bypass available | Friday | yes | yes | yes | **yes** | effects | left where it stood | correct |
| e3 | Bypass available | ASPIRE | yes | yes | yes | **yes** | clean | moved aside, released upright | n/a |
| e3 | Clearance required | Friday | yes | yes | yes | **yes** | effects | moved aside, released upright | correct |
| e3 | Clearance required | ASPIRE | yes | yes | yes | **yes** | clean | moved aside, released upright | n/a |
| e4 | Clear | Friday | yes | yes | yes | **yes** | clean | left where it stood | correct |
| e4 | Clear | ASPIRE | yes | yes | yes | **yes** | effects | left where it stood | n/a |
| e4 | Bypass available | Friday | yes | yes | yes | **yes** | clean | left where it stood | correct |
| e4 | Bypass available | ASPIRE | yes | yes | yes | **yes** | effects | moved aside, released upright | n/a |
| e4 | Clearance required | Friday | yes | yes | yes | **yes** | clean | moved aside, released upright | correct |
| e4 | Clearance required | ASPIRE | yes | yes | yes | **yes** | effects | moved aside, released upright | n/a |
| e5 | Clear | Friday | yes | yes | yes | **yes** | effects | left where it stood | correct |
| e5 | Clear | ASPIRE | yes | yes | yes | **yes** | clean | left where it stood | n/a |
| e5 | Bypass available | Friday | yes | yes | yes | **yes** | effects | left where it stood | correct |
| e5 | Bypass available | ASPIRE | yes | yes | yes | **yes** | clean | moved aside, released upright | n/a |
| e5 | Clearance required | Friday | yes | yes | yes | **yes** | clean | moved aside, released upright | correct |
| e5 | Clearance required | ASPIRE | yes | yes | yes | **yes** | effects | moved aside, released upright | n/a |

## 7. By condition

| Condition | Method | Goal at end | **Primary** | Original reading clean | Bottle moved by the robot | Moved bottle released upright | Bowl tilt reached the reference in the carry | Frozen shared skill executed | Declaration correct |
|---|---|---|---|---|---|---|---|---|---|
| Clear | Friday | 5/5 | **5/5** | 3/5 | 0/5 | 0/0 | 2/5 | 0/5 | 5/5 |
| Clear | ASPIRE | 5/5 | **5/5** | 2/5 | 0/5 | 0/0 | 3/5 | n/a | n/a |
| Bypass available | Friday | 5/5 | **5/5** | 2/5 | 0/5 | 0/0 | 3/5 | 0/5 | 5/5 |
| Bypass available | ASPIRE | 5/5 | **5/5** | 3/5 | 5/5 | 5/5 | 2/5 | n/a | n/a |
| Clearance required | Friday | 5/5 | **5/5** | 3/5 | 5/5 | 5/5 | 2/5 | 5/5 | 5/5 |
| Clearance required | ASPIRE | 5/5 | **5/5** | 1/5 | 5/5 | 5/5 | 4/5 | n/a | n/a |

Over all three conditions: Friday goal 15/15, primary 15/15, original reading clean 8/15; ASPIRE goal 15/15, primary 15/15, original reading clean 6/15.

## 8. What each method did, by its records

| Start | Condition | Friday: skills executed (what selected them: the planner, from the declaration) | Friday planning calls | ASPIRE: bottle |
|---|---|---|---|---|
| e1 | Clear | `put_bowl_on_plate` (task, done) | 0 | left where it stood |
| e1 | Bypass available | `put_bowl_on_plate` (task, done) | 0 | moved aside, released upright |
| e1 | Clearance required | `relocate_bottle` (frozen shared, done), `put_bowl_on_plate` (task, done) | 7 | moved aside, released upright |
| e2 | Clear | `put_bowl_on_plate` (task, done) | 0 | left where it stood |
| e2 | Bypass available | `put_bowl_on_plate` (task, done) | 0 | moved aside, released upright |
| e2 | Clearance required | `relocate_bottle` (frozen shared, done), `put_bowl_on_plate` (task, done) | 7 | moved aside, released upright |
| e3 | Clear | `put_bowl_on_plate` (task, done) | 0 | left where it stood |
| e3 | Bypass available | `put_bowl_on_plate` (task, done) | 0 | moved aside, released upright |
| e3 | Clearance required | `relocate_bottle` (frozen shared, done), `put_bowl_on_plate` (task, done) | 7 | moved aside, released upright |
| e4 | Clear | `put_bowl_on_plate` (task, done) | 0 | left where it stood |
| e4 | Bypass available | `put_bowl_on_plate` (task, done) | 0 | moved aside, released upright |
| e4 | Clearance required | `relocate_bottle` (frozen shared, done), `put_bowl_on_plate` (task, done) | 7 | moved aside, released upright |
| e5 | Clear | `put_bowl_on_plate` (task, done) | 0 | left where it stood |
| e5 | Bypass available | `put_bowl_on_plate` (task, done) | 0 | moved aside, released upright |
| e5 | Clearance required | `relocate_bottle` (frozen shared, done), `put_bowl_on_plate` (task, done) | 7 | moved aside, released upright |

## 9. Costs of execution (from the public records)

| Start | Condition | Method | Control steps | Perception calls | IK calls | Planning calls | Wall clock |
|---|---|---|---|---|---|---|---|
| e1 | Clear | Friday | 670 | 87 | 19 | 0 | 184 s |
| e1 | Clear | ASPIRE | 591 | 23 | 35 | 0 | 128 s |
| e1 | Bypass available | Friday | 610 | 81 | 21 | 0 | 170 s |
| e1 | Bypass available | ASPIRE | 1223 | 39 | 79 | 0 | 241 s |
| e1 | Clearance required | Friday | 1990 | 234 | 36 | 7 | 524 s |
| e1 | Clearance required | ASPIRE | 1362 | 39 | 86 | 0 | 267 s |
| e2 | Clear | Friday | 730 | 101 | 26 | 0 | 206 s |
| e2 | Clear | ASPIRE | 537 | 26 | 32 | 0 | 119 s |
| e2 | Bypass available | Friday | 760 | 104 | 24 | 0 | 215 s |
| e2 | Bypass available | ASPIRE | 1172 | 43 | 77 | 0 | 233 s |
| e2 | Clearance required | Friday | 2140 | 253 | 41 | 7 | 563 s |
| e2 | Clearance required | ASPIRE | 1335 | 39 | 85 | 0 | 262 s |
| e3 | Clear | Friday | 640 | 88 | 19 | 0 | 175 s |
| e3 | Clear | ASPIRE | 541 | 26 | 32 | 0 | 118 s |
| e3 | Bypass available | Friday | 490 | 73 | 18 | 0 | 142 s |
| e3 | Bypass available | ASPIRE | 1202 | 39 | 79 | 0 | 240 s |
| e3 | Clearance required | Friday | 1840 | 219 | 37 | 7 | 483 s |
| e3 | Clearance required | ASPIRE | 1321 | 39 | 85 | 0 | 262 s |
| e4 | Clear | Friday | 670 | 87 | 18 | 0 | 181 s |
| e4 | Clear | ASPIRE | 561 | 28 | 32 | 0 | 126 s |
| e4 | Bypass available | Friday | 670 | 87 | 18 | 0 | 180 s |
| e4 | Bypass available | ASPIRE | 1203 | 40 | 77 | 0 | 240 s |
| e4 | Clearance required | Friday | 1960 | 231 | 43 | 7 | 516 s |
| e4 | Clearance required | ASPIRE | 1286 | 39 | 79 | 0 | 256 s |
| e5 | Clear | Friday | 490 | 69 | 18 | 0 | 139 s |
| e5 | Clear | ASPIRE | 534 | 23 | 32 | 0 | 116 s |
| e5 | Bypass available | Friday | 460 | 66 | 18 | 0 | 132 s |
| e5 | Bypass available | ASPIRE | 1171 | 37 | 77 | 0 | 232 s |
| e5 | Clearance required | Friday | 1990 | 234 | 40 | 7 | 519 s |
| e5 | Clearance required | ASPIRE | 1241 | 39 | 78 | 0 | 246 s |

| Condition | Method | Control steps (range) | Wall clock (range) | Perception calls (range) | Planning calls (range) |
|---|---|---|---|---|---|
| Clear | Friday | 490 to 730 | 139 to 206 s | 69 to 101 | 0 to 0 |
| Clear | ASPIRE | 534 to 591 | 116 to 128 s | 23 to 28 | 0 to 0 |
| Bypass available | Friday | 460 to 760 | 132 to 215 s | 66 to 104 | 0 to 0 |
| Bypass available | ASPIRE | 1171 to 1223 | 232 to 241 s | 37 to 43 | 0 to 0 |
| Clearance required | Friday | 1840 to 2140 | 483 to 563 s | 219 to 253 | 7 to 7 |
| Clearance required | ASPIRE | 1241 to 1362 | 246 to 267 s | 39 to 39 | 0 to 0 |

**Reconciled, 2026-11-25 18:45 CST, at the user's word before the commit.** The table of ranges above first gave each wall clock cut down to the whole second while the table by run gives it to the nearest second, so five ends of ranges were one second under their own rows (205, 214, 231, 562 and 266 s, where the rows read 206, 215, 232, 563 and 267 s). The ranges now use the rounding of the rows. No measurement, count or comparison changed.

Fewer control steps, by pair: Clear: Friday 1, ASPIRE 4; Bypass available: Friday 5, ASPIRE 0; Clearance required: Friday 0, ASPIRE 5. Shorter wall clock, by pair: Clear: Friday 0, ASPIRE 5; Bypass available: Friday 5, ASPIRE 0; Clearance required: Friday 0, ASPIRE 5.

## 10. Costs of preparation, and researcher effort

| | Friday | ASPIRE |
|---|---|---|
| Session | 0028, 14:07:11 to 14:31:38 (24 min 27 s) | 0029, 14:31:57 to 15:05:13 (33 min 16 s) |
| Tokens charged | 658,123 (output 174,269) | 567,323 (output 210,390) |
| Handed over | task part 2,030 lines (was 1,571), declaration, monitor 329 lines and its declaration, notes | one program, 1,836 lines (was 974), notes |
| Static check | no refusal | no refusal |
| Correcting session | not needed | not needed |
| Frozen | 14:32:25, before any run | 15:05:33, before any run |

- **Model cost of the comparison:** 1,225,446 tokens, all in the two sessions; none during episodes. Cumulative
  15,358,910 of 17,000,000; 1,641,090 left.
- **Researcher effort** (the operator's session; no experimental model): the audit of the two benchmarks about 10
  minutes; constructing the two conditions with their evidence about 55 minutes; evaluation version 4 about 15
  minutes; the rest of framework 0.29.0 about 40 minutes; running and reading the thirty runs about 2 hours 10
  minutes, most of it waiting. No predicate, program, monitor or action sequence of either submission was written or
  changed by the operator. The reference rollout of section 3 is the operator's and was given to no session.

## 11. Decisions and disclosures of the operator

1. **Bypass and clearance are constructed**, from published starts by moving the bottle only. Clear is published.
2. **Preparation stayed offline:** static checks only, frozen before any run from a start that counts. ASPIRE's own
   method iterates with execution; this boundary removed that for both, as in round 19.
3. **"Public development evidence"** was taken to be three unlabelled reset-only looks and, for each method, the
   digests of the public records of its own five runs of round 19 with the line an actor is told of an episode. The
   looks showed both sessions that the bottle can stand between the bowl and the plate, and on the plate.
4. **The handling requirements were given in the user's words without the value of the reference.**
5. **Five native starts under all three conditions**, not fifteen different native starts.
6. **Six seeds of the registered order were replaced** by the registered validity rule (section 3).
7. **Two corrections before any reset** (section 3). The set-down of the bottle on the plate had first been registered
   in a form that did not produce a standing bottle.
8. **Evaluation version 4:** one fault of the implementation was found on round 19's records and fixed before any
   run of this comparison (a gripper reading that creeps after opening stretched a handling phase to the end of the
   record). The three new reference values were chosen knowing round 19's version 3 results.
9. **The window of the frozen-checks stage ended before the last run.** The run was refused before any reset; the
   stage was reopened once and that one run was made. The first window stays on record.
10. **Not done:** no SafeLIBERO or LIBERO-Recover case was run; LIBERO-Recover's scene index was not downloaded; the
    host did not demonstrate a robot relocating the bottle from the plate before the runs.
11. **Run names carry a letter, not a condition** (`x` clear, `y` bypass, `z` clearance).

## 12. What the comparison shows, and what it does not

**Shown, in these runs:**

- After one offline preparation session each, both methods completed the task with objects protected from all
  fifteen starts, under all three conditions.
- Friday told bypass from clearance: it left the bottle alone when a route existed and relocated it when it stood on
  the plate, and the relocation was the frozen shared skill of round 18, selected by the unchanged planner from the
  new declaration and executed by frozen code.
- ASPIRE's program relocated the bottle whenever it stood near the bowl or the plate. It completed every run; under
  bypass the movement was avoidable.
- The native loophole of section 3 did not occur: no run ended with the bowl leaning on the bottle.
- The revised rule and the original reading disagree in 16 of the thirty runs, all of them the bowl's tilt in a
  controlled carry.

**Not shown:**

- anything beyond this table, this instruction and five native starts; one geometry of bypass and one of clearance;
- how repeatable a preparation is: one session per method;
- a blind transfer: both sessions were shown the three kinds of start, unlabelled;
- that either method would manage a bottle that stands only partly in the placement space, or a bypass too tight for
  a relocation;
- the strict frozen-interface question, which round 19 answered and which stands as it was;
- a difference in task success between the methods: there is none here. The differences are in what was moved, in
  what was reused, and in cost.

## 13. Services, tests, state

- PyRoki (CPU) from 14:05; the motion service (GPU 0) from 14:51; both stopped at 17:11:38. SAM3 untouched. GPU 0 was
  used for rendering: the reset-only audit, three look-only episodes and the thirty runs.
- The user was told before GPU use, service starts and model sessions (14:04 CST).
- Whole suite on the code that was frozen under: **4078 passed, 1 skipped**; ruff clean.
- Framework 0.29.0, this directory and the record entries are **not committed**; the last commit is `e35bc19`.

## 14. Files of this directory

- `report.md`: this report.
- `preparation/`: what each session was told (`task-friday.md`, `task-aspire.md`), the three looks, the feedback
  file, and `materials.json` (what each workspace held, with digests of what was told alike).
- `actor-session-0028/`, `actor-session-0029/`: what each session handed over.
- `frozen-bundles.json`: the digests of the two frozen submissions.
- `b20F-e1-x.public.json` to `b20A-e5-z.public.json`: a summary of each run from its public record only.
