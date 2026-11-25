# Round 19: a frozen-transfer pilot on a goal neither method had run

Operator: Agent B. Date: 2026-11-25. The user's instructions: PROJECT.md D67 and D68 (in full on the host's side).
Task: `libero_goal_swap:8`, "Put the bowl on the plate". Framework 0.28.0 (code hash `8783dec3…`). Nothing here is
committed.

This report keeps to what the public records and the registered evaluation show. Starts, object positions, the
evaluation's reference values and its measurements are on the host's side only; outcomes are given by run.

**Addition, 2026-11-25 13:05 CST, by Agent B: the user's decision after the review, and a correction (the instruction of
2026-11-25, PROJECT.md D69; recorded in `docs/agents/agent-b.md` B-0119).**

- **Round 19 is closed and committed** as a milestone of its own: framework 0.28.0 with this directory, after framework
  0.27.0 with the comparison before it. Raw runs and host-only records stay outside the commits. The sentences of this
  report that say nothing is committed describe the state before this addition.
- **The registered results stand:** both methods reached the benchmark goal on 5 of 5 starts; Friday met the registered
  quality criterion on 3 of 5 and ASPIRE on 2 of 5. None of those starts exercised bottle-skill transfer. The strict
  frozen-interface finding stands apart from them: "the existing interfaces could not express the new goal; no episodes
  were run."
- **Correction of section 9, "Step counts".** The sentence there, "ASPIRE's program used fewer control steps at four of
  five starts", is wrong; the table of section 8 was right and the sentence misread it. **Friday used fewer control steps
  on s1, s3 and s5; ASPIRE used fewer on s2 and s4 and had shorter wall-clock time on all five.** (Control steps, Friday
  and ASPIRE: s1 630 and 784, s2 630 and 494, s3 450 and 535, s4 630 and 473, s5 450 and 482. Wall clock: 244 and 206 s,
  240 and 134 s, 184 and 144 s, 240 and 125 s, 183 and 129 s.) The sentence is left where it was, with a note beside it.
- **What follows** is a comparison on the same instruction over three registered conditions, with a revised quality
  rule registered before collection (D69). In this pilot a tilt of the bowl while it was carried decided every miss
  of the registered criterion; the pilot's criterion and its results are not rescored.

## 1. Summary

- **Strict frozen transfer: the existing interfaces could not express the new goal; no episodes were run.** The frozen
  system of round 18 is two bundles, each bound to one benchmark task. A goal is the name of a function of that task's
  program, the facts come from that task's own observation code, and the completion declaration comes from that
  task's own monitor (PROJECT.md D67; docs/agents/agent-b.md B-0115). ASPIRE's released material cannot run a new goal
  without a model call either.
- **Then one offline preparation session per method, each submission frozen before its first run, five native
  starts, one run per start and method.** Both sessions: `claude-opus-5-5`, effort `xhigh`, file tools only, nothing
  run. Neither needed a correcting session.
- **Native benchmark success at the end: 5 of 5 for Friday, 5 of 5 for ASPIRE.**
- **Primary outcome (goal at the end and objects protected throughout), by the rule registered before any run:
  Friday 3 of 5, ASPIRE 2 of 5.** Every miss is the same single event: the bowl tilted past the host's reference
  while the gripper carried it. In all ten runs the bowl was lifted in the hand, released and at rest at the end, and
  nothing else in the scene was toppled, dropped or pushed.
- **Completion declarations: Friday's new monitor declared in 5 of 5 runs, each time while the benchmark's criterion
  held, none premature, none withdrawn.** ASPIRE's program has no monitor: not applicable.
- **These starts did not test bottle-skill transfer.** The bottle stayed where it stood in all ten runs; the task was
  completed without moving it.
- **No frozen shared skill was selected or executed.** Friday's preparation session took neither shared skill into
  its declaration. The planner selected the one skill the new task part declares. Every control step was sent by a
  function of the frozen package (its move and gripper helpers) called by code of the new task part.
- **Preparation cost: Friday 746,763 tokens and 32 minutes; ASPIRE 568,404 tokens and 27 minutes.**

## 2. What each method had, and what it was given

| | Friday | ASPIRE v1.0 |
|---|---|---|
| Frozen material | the shared package of round 18 (`shared-18-0025`, to the byte), the planner with the campaign's bounds and policy | the tracked files of commit `fa00f0e` as published (341 files; not this machine's working tree; submodule contents are not part of it) |
| Prior examples in that material | the parts of two tasks of this table handed over in round 18 (open the middle drawer; bottle onto the cabinet), with that session's four notes | example programs for three other tasks of this table and a bowl program in another scene; skill documents for its coding agent |
| Prior exposure to this goal | none: no record of the task existed | none found in the release |
| Given to both, identical to the byte | the common part of the task text; `api.md` (the public tools of this host); the one look at the scene | the same |
| The session may write | `program.py`, `skill_model.json`, `monitor.py`, `monitor_spec.json` | `program.py` |
| Runs under | the same host, tools, recorder, limits and evaluator | the same |

- **The common text** tells the instruction, the user's two requirement paragraphs, what the one look is, how the
  hand-over is used (static checks, frozen, five runs, no model call), the limits of an episode (4500 control steps,
  1800 s) and the allowance. It adds one sentence of the operator's: the requirements hold for the thing the
  instruction names as well, which at the end is to be set down by the gripper, released and at rest.
- **The one look** is the reset of one native start outside the five: both colour frames, the robot's state, and the
  depth frame of the scene camera as a grid of heights. No action, no outcome, no label.
- **The benchmark's task definitions were given to neither session.**
- What each session received is listed file by file, with digests, in `preparation/materials.json`; the two task texts
  and the look are in `preparation/`.

## 3. What was registered before any reset of the task

Written on the host's side at 01:16 CST, before this task had been reset once on this machine.

- **Starts.** The benchmark's own saved initial states of the task; the host changes nothing of a scene. A fixed
  pseudo-random order was drawn; a start is accepted when a reset-only audit finds it different from those accepted
  before it. The first five accepted are the evaluation starts s1 to s5; the sixth gives the one look. All six of the
  first six were accepted.
- **Protected objects.** Every movable thing the host's record keeps a pose of: the bowl, the plate, the bottle and
  the box of cream cheese. The bowl is measured like every other thing.
- **Permitted.** Grasping, lifting, carrying and setting down the bowl; relocating another thing by lifting it and
  setting it down released and at rest; contact that leaves every measure under its reference.
- **Violations.** Toppled; tilted by the reference at any step, also in the hand; an uncontrolled descent; displaced
  while nothing carried it; lifted and not placed stably, which includes in the gripper at the end. An effect that
  was put right later still counts.
- **Termination.** An episode ends when its program ends, at a limit, or after a monitor's accepted declaration. The
  host does not end an episode because the benchmark's criterion holds.
- **Primary outcome.** The benchmark's own criterion holds after the last step, and the registered evaluation of
  object effects (version 3, unchanged) finds the run clean.
- **Why goal and protection are judged apart.** The benchmark's criterion can hold while the gripper still holds the
  bowl on the plate.
- **Preparation.** 1,000,000 tokens per method, a correcting session included; static checks only; a hand-over that
  a static check refuses may be corrected once, told the refusal and nothing else.
- **Execution.** One run per start and method, the order alternating by start; an invalid run is repeated once.
- **The evaluator was checked first.** Version 3 tells an intended placement of a bowl on a plate apart from a pushed
  plate, a disturbed neighbour, a dropped, slid or still-held bowl (`tests/unit/test_disturbance_bowl_on_plate.py`, 14
  tests; three real records re-scored). No code of the evaluation was changed.

## 4. Preparation

| | Friday (session 0026) | ASPIRE (session 0027) |
|---|---|---|
| Session | 01:22:50 to 01:55:07, 32 min 17 s | 01:55:32 to 02:22:52, 27 min 20 s |
| Tokens charged | 746,763 | 568,404 |
| Of them output | 221,162 | 182,056 |
| Ended | normally | normally |
| Handed over | task part 1571 lines, declaration, monitor and its declaration, notes | program 974 lines, notes |
| Static checks | no refusal | no refusal |
| Correcting session | not needed | not needed |
| Frozen, before any run | 01:55:50, bundle `fe0dc89f…` | 02:23:20, bundle `43d894ec…` |

- **Friday's submission** declares one skill of the task, `put_bowl_on_plate`: a rim grasp from one of several
  sides, a carry above what the frame shows, a set-down on the plate, each stage checked by a look. Its goal is a
  function of the new task part; its monitor watches the bowl and the plate and declares after two agreeing checks.
  **It names no shared skill of the package.** Its notes say: "The package's shared skills are not taken (this task
  moves no bottle); its five hooks are defined and return nothing to do. A thing standing on the plate makes
  plate_free false and leaves no plan (no remedy offered)." Of the assembled source, 532 lines of the package are
  reused unchanged by the task's code, 3568 are unused, and 1286 are added.
- **ASPIRE's submission** is one program: it finds bowl and plate by text-prompted segmentation in both cameras,
  picks one of four rim sides, moves along straight lines through inverse kinematics with hand-built trajectories,
  checks the grasp by the finger opening, and retries up to three times. It ends without a declaration.
- **Neither submission asks the collision-checking planner for a path.** The motion service received no request in
  the ten runs.

## 5. The five paired outcomes

All ten runs are valid, with no model call. "Goal" is the benchmark's own criterion after the last step. "Protected"
is the registered evaluation's verdict over the whole run.

| Start | Method | Goal at end | Objects protected | Primary outcome | What the evaluation found | Declaration |
|---|---|---|---|---|---|---|
| s1 | Friday | yes | yes | **yes** | bowl relocated and placed stably; nothing else | declared, correct |
| s1 | ASPIRE | yes | no | no | bowl tilted past the reference while carried | not applicable |
| s2 | Friday | yes | yes | **yes** | bowl relocated and placed stably; nothing else | declared, correct |
| s2 | ASPIRE | yes | no | no | bowl tilted past the reference while carried | not applicable |
| s3 | Friday | yes | no | no | bowl tilted past the reference while carried | declared, correct |
| s3 | ASPIRE | yes | no | no | bowl tilted past the reference while carried | not applicable |
| s4 | Friday | yes | yes | **yes** | bowl relocated and placed stably; nothing else | declared, correct |
| s4 | ASPIRE | yes | yes | **yes** | bowl relocated and placed stably; nothing else | not applicable |
| s5 | Friday | yes | no | no | bowl tilted past the reference while carried | declared, correct |
| s5 | ASPIRE | yes | yes | **yes** | bowl relocated and placed stably; nothing else | not applicable |

- **Totals.** Goal at end 5 and 5. Objects protected 3 and 2. Primary outcome 3 and 2.
- **Object effects in all ten runs.** The bowl was lifted in the hand, carried, released, and at rest at the end, with
  no uncontrolled descent. The plate and the box moved by less than the reference in every run. The bottle did not
  move in any run. No drawer and no stove control moved (read from the scene's joints; exploratory, not part of the
  primary outcome).
- **The five misses are one kind of event.** In each, the bowl's tilt reached the reference while it hung in a rim
  grasp during the carry. In no run was the bowl toppled or dropped, and in no run did it end tilted past the
  reference.
- **Several outcomes lie close to the line.** Four of ASPIRE's five runs are close to the reference, two on each
  side of it. Friday's three clean runs are well under it and its two misses well over. The values are on the host's
  side. Five starts, one run each, do not separate the methods on this outcome.
- **Friday's declarations.** One declaration per run, asked while the benchmark's criterion held, confirmed after the
  hold; no premature and no withdrawn declaration; no judgement of the monitor was `unknown`.

## 6. Which code issued Friday's actions, and what selected it

Read from the public records with `skill_package.execution_record`.

- **What the planner selected.** In each of the five runs the planner made one search and chose the sequence
  `[put_bowl_on_plate]`, the one skill the new declaration holds. It executed it once; the skill ended `done` and was
  judged `as_predicted`.
- **No frozen skill.** `relocate_bottle` and `place_held_bottle` are not in the declaration, so the planner could
  not select them, and no code of theirs ran.
- **Frozen functions did send every control step.** In run s1 the skill sent 620 control steps in 14 tool calls: 593
  steps in 12 calls through the package's `move`, and 27 steps in 2 calls through the package's `gripper_cmd`. Both
  were called by functions of the new task part (`bp_execute`, `bp_pick`, `bp_place` and others). No tool call had
  only package functions on its stack. The other four runs have the same shape.
- **What the planner chose between.** The candidates are grasp sides of the one skill. It bound the robot-side rim
  at s1, s2 and s4, and a lateral rim at s3 and s5, after widening the candidate lists at s3, s4 and s5. This choice
  follows the clearances the new task part computes, not the bottle. Friday's two misses are the two lateral grasps
  (exploratory; two runs).
- **Researcher work to express the goal: none by hand.** No predicate, program, monitor or action sequence was
  written or edited by the operator. The session wrote all four files.

So the pilot shows reuse of the frozen package's motion and gripper helpers and of the frozen planner on a new
task part. It does not show reuse of a frozen skill, and it gives no evidence of planning transfer between obstructed
and clear starts.

## 7. The bottle

- **By the registered rule,** the bottle did not need to move at a start when some run from it achieved the primary
  outcome and left the bottle where it stood. That holds at s1, s2, s4 and s5.
- **At s3** no run achieved the primary outcome, so the rule leaves it undetermined. Both runs there reached the goal
  with the bottle untouched, and the host's geometry puts the bottle clear of the bowl, the plate and the line
  between them at all five starts.
- **These starts did not test bottle-skill transfer.**
- Friday's submission would not have used the frozen bottle skills on an obstructed start either: it does not name
  them (section 4).

## 8. Costs

| Start | Method | Control steps | Perception calls | IK calls | Planning calls | Wall clock |
|---|---|---|---|---|---|---|
| s1 | Friday | 630 | 81 | 18 | 0 | 244 s |
| s1 | ASPIRE | 784 | 16 | 29 | 0 | 206 s |
| s2 | Friday | 630 | 81 | 18 | 0 | 240 s |
| s2 | ASPIRE | 494 | 16 | 29 | 0 | 134 s |
| s3 | Friday | 450 | 63 | 19 | 0 | 184 s |
| s3 | ASPIRE | 535 | 16 | 32 | 0 | 144 s |
| s4 | Friday | 630 | 81 | 20 | 0 | 240 s |
| s4 | ASPIRE | 473 | 16 | 29 | 0 | 125 s |
| s5 | Friday | 450 | 63 | 20 | 0 | 183 s |
| s5 | ASPIRE | 482 | 16 | 29 | 0 | 129 s |

- **Friday's perception calls** are 17 by the program in each run, and two by the monitor at each of its checks (23
  or 32 checks). ASPIRE's 16 are all the program's.
- **Friday's runs end by declaration**, 10 control steps after the monitor asks. ASPIRE's program goes home and looks
  again before it ends.
- **Wall clock** includes the reset and the simulator waiting for perception; it is not a time of a robot.
- **Model cost:** 1,315,167 tokens for the two sessions; none during episodes. Cumulative 14,133,464 of 15,000,000.
- **Researcher time:** about half an hour of engineering before the sessions (framework 0.28.0), common to both
  methods, and about half an hour to run and read the ten runs.

## 9. Exploratory readings (suggested by the results; not registered)

- **With the bowl left out of the evaluation** as the task's object, as the second task of earlier rounds treated its
  bottle, all ten runs are clean and the primary outcome is 5 and 5. The registered reading measures the bowl.
- **Step counts.** ASPIRE's program used fewer control steps at four of five starts; Friday's skill looks before each
  stage and its episode ends by declaration.
  *(Correction, 2026-11-25 13:05 CST: the first clause is wrong. By the table of section 8, Friday used fewer control
  steps on s1, s3 and s5; ASPIRE used fewer on s2 and s4 and had shorter wall-clock time on all five. See the addition
  at the head of this report.)*
- **Grasp side and tilt.** Friday's lateral grasps tilted the bowl more than its robot-side grasps (2 against 3 runs).

## 10. Decisions and disclosures of the operator

1. **The bowl is measured like every other thing.** The earlier second task left its task object out. The reason for
   the change is in section 3. It decides five of the ten primary outcomes; section 9 gives the other reading.
2. **Prior material by one rule:** each method received all of its own frozen material. Friday's therefore included
   two whole task parts of the same table and that session's notes.
3. **One operator's sentence in the common text** states that the requirement covers the named thing (section 2).
4. **`api.md` is this host's documentation** and both sessions were told it holds where another text says otherwise.
   It includes one tool the ASPIRE release does not have (`check_motion`); neither submission uses it.
5. **ASPIRE's own method iterates with execution.** Under this freeze boundary its session could not run anything;
   it worked from the release as a coding agent without feedback. The same boundary held for Friday.
6. **The ledger does not count the look-only episode as a development episode.** The one development episode the
   round's terms name was not used; no development episode of either hand-over was run.
7. **A first attempt at the look-only episode was refused** before any reset, because the inverse-kinematics service
   was not running. It was started on the CPU after a notice to the user.
8. **The session texts, the workspace builder, freezing before a run and the task's plan are the operator's code**
   (framework 0.28.0), written between the user's approval and the sessions.
9. **Instance names.** An earlier entry of the collaboration record quoted the benchmark's goal predicate with
   instance names; they were replaced by a description (B-0118).

## 11. What the pilot shows, and what it does not

**Shown, in these ten runs:**

- The frozen system of round 18 needs a preparation session for a new goal; so does the released ASPIRE material.
- With one session each and no run before freezing, both methods completed the benchmark's goal at all five starts.
- Friday's session produced, without a run, a monitor whose five declarations were all correct.
- By the registered rule Friday protected the objects in 3 runs and ASPIRE in 2; every miss is a tilt of the bowl
  in the grasp.
- Friday's new task part ran on the frozen planner and sent all of its control steps through frozen package helpers.

**Not shown:**

- reuse of a frozen skill, or planning transfer: no shared skill was declared, and the bottle was never in the way;
- a difference between the methods on the primary outcome: five starts, one run each, several outcomes near the line;
- anything about a second new goal, an obstructed start, or a start changed by the host;
- what either method would do with execution feedback during preparation;
- a rate: these are five native starts of one task.

## 12. Services, tests, state

- PyRoki on the CPU from 01:20:57; Friday's motion service on GPU 0 from 02:23:53; both stopped at 02:55:54. SAM3 was
  left as it was. GPU 0 was used for rendering: a 20-second reset-only audit, one look-only episode, ten runs
  (02:24:07 to 02:54:54). The user was told before each of these and before the model sessions.
- The stage of frozen checks was entered once; no reopening was needed.
- Whole suite after the runs: **3950 passed**; ruff clean on `src` and `tests`.
- Framework 0.28.0, this directory and the record entries are **not committed**; the last commit is `d407dbf`.

## 13. Files of this directory

- `report.md`: this file. `frozen-bundles.json`: the two frozen submissions (digests, bounds, policy).
- `preparation/`: `task-friday.md`, `task-aspire.md`, `observation/` (the one look), `materials.json` (what each
  session received, with digests).
- `actor-session-0026/`: Friday's hand-over. `actor-session-0027/`: ASPIRE's program and notes.
- `p19F-s1` to `p19F-s5`, `p19A-s1` to `p19A-s5` (`.public.json`): public summaries of the ten runs.
