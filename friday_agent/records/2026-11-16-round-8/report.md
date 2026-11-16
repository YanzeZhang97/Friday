# Round 8, reuse on a nearby task: report (public part)

Compiled 2026-11-16, 02:54 CST, by Agent B (operator of this round, implementation model), on the user's
instruction of 2026-11-15, about 19:28 CST (PROJECT.md D54; in full in `docs/agents/agent-b.md` B-0078), items
3, 7 and 8. **No report session was run and this text is not the output of the experimental model.** It is put
together from what the curation session handed over (`review-reuse-8/`), the registered package
(`package-reuse-8/`), what the actor handed over in two sessions (`actor-session-0011/`, `actor-session-0012/`,
each with the host's static record of what it did with the package) and the public records of seven runs
(`*.public.json`). What only the host knows (the benchmark's criterion, the evaluation of the objects, the scene
definitions, the seeds, the registration in full) is kept out of this file and out of the repository: it is in
`host_only/reports/round-8-report.md` in the run directory and was told to the user in chat. How the round was
set up is in `friday_agent/README.md`, "Round 8".

The question, in the user's words: "Follow this bounded experiment with reuse on one nearby task. ... A fresh
actor can receive the curated executable skill package and interfaces, without the original whole-task solution
or debugging history. Record separately what it reused, parameterized, added, or rewrote."

**The result in one paragraph.** A fresh actor was given a package of 59 functions copied unchanged from the
bundle of the drawer task, the interface guides and one look-only record of a new task: put the wine bottle on
top of the cabinet. Its first hand-over did the task on its first run. After one retry, which was needed
because of an omission in the task text we gave it, the frozen bundle ended four of four starts it had not seen
as complete tasks, given the host's results. **It did not reuse the skill.** It used 27 helper functions of the
package as they are, rewrote none, left 32 unused, among them the relocation skill and the motion helpers, and
wrote its own grasp, carry and set-down after the pattern of the package's. **By the rules registered before
the sessions the reuse step does not hold:** the task was completed (U1), and not by functions of the package
(U2). No actor ran without the package, so what the package contributed is not measured.

## 1. What ran

| | |
| --- | --- |
| Task | the suite's "Put the wine bottle on the top of the drawer" (`libero_goal_swap:2`), in the scene family of the drawer task |
| Framework | 0.13.0 (code hash `81da615e...`) for the look-only collection and the first development episode; 0.13.1 (`627f00bd...`) for every later episode: one sentence corrected in what a fresh actor is told (section 5). 0.13.2 (`f21c99be...`), after the last run: the static reuse record corrected (section 4) |
| Limits | those registered for round 5: 3,000 control steps, 300 monitor perception requests, the bounds of the search |
| Curation session | role `skill_reviewer` with a curation, `claude-opus-5-5`, `xhigh`, 01:13 to 01:30 CST; 381,779 tokens against an estimate of 500,000 |
| Actor session 0011 | a fresh actor, 01:33 to 01:57; 391,743 tokens against an estimate of 800,000 |
| Actor session 0012 | the same actor's retry under a rule registered before the round, 02:12 to 02:28; 324,069 tokens against an estimate of 500,000 |
| Handed to the fresh actor | the registered package (code it may read, its README); the guides of the interfaces; the public record of one look-only episode of this task (the operator's program reads, looks and attempts nothing); the user's requirement about other objects, word for word |
| Not handed | the program, the skill model, the monitor, the documents, the records or the history of the drawer task; any evaluation of the host; which functions to use, how to find the surface, where to set the bottle down, or any other way to do the task |
| Episodes | one look-only collection; two development episodes of the actor's bundles; four validation runs on starts handed to no role |
| Frozen | the hand-over of session 0012 with the package (`c8088f6cfd49...`), before any validation case |
| Model calls during episodes | none |

## 2. The curation, by its documents (`review-reuse-8/`, `package-reuse-8/`)

One session of the review role was given the hand-over frozen in round 7 and the compact evidence of seventeen
runs. It was not told that a task had been chosen, or which. It was asked for "a selection of what could be
used again for another task with this robot and these tools", and to write no code.

- It named 32 functions. The host copied each with what it reaches and reads: 59 functions and 33 top-level
  statements, one file of 1,202 lines. The host's check found every one of them identical to the function of
  that name in the hand-over, none changed, none new.
- It left out the relocation skill's candidate generator, its place check and its declaration entry: "They
  encode this task's drawer volume or its records, so a user writes its own generator from best_yaw,
  carry_plan and place_things."
- Its README says, for each function, what it does, how it is called, what of the shared state it reads and
  changes, which claims have a record and which are hypotheses, and what it was never tried on. Among them:
  the set-down of `relocate_bottle` is "4 mm below the grasp height"; `bottle_view` keeps candidates whose
  median lies below 0.30 m; in `move` "A monitor cancel is followed by another try".
- It also handed over a second review of the bundle, this time with round 7's validation as evidence: twelve
  findings, the first three being the step budget, a lying bottle as a dead end, and three ways in which the
  monitor and the model disagree about a change.

## 3. The fresh actor's first hand-over (`actor-session-0011/`)

A skill model with one skill of its own, `place_bottle_on_cabinet`, a monitor, and three documents. It names its
package-derived claims hypotheses: "None of its claims has run on this task."

**What it reused, under the user's four words** (its own `reuse.md`):

| | What |
| --- | --- |
| Reused as it is | reading the robot's state and summarizing an action's result (`read_state`, `summarize`); the solver with seed fallbacks and a cache (`ik_cached`, `ik_joints`, `ik_seeds`, `joint_margin`, `same_joints`); the wrapper of one segmentation call (`segment_list`, `score_key`); the grasp orientation (`yawed_down`); geometry and quaternion helpers; reading bindings and history (`par`, `item_of`, `status`, `entry_of`, `exec_status`, `past`); `steps_left`; constants of the grasp and of the gripper's readings |
| Parameterized | `segment_list` with prompts of its own for the surface and for the things to protect; `ik_cached` on four poses of its own (neck grasp, lift, carry end, raised place); `yawed_down` with the turn chosen by joint margin |
| Added | perception of a bottle at any height and of the cabinet's top; tracking of the other things and of their changes; the facts and the goal of this task; candidates, conditions, the effect and the checks of the skill; its own motion and gripper helpers; its own grasp, carry and set-down; its own account at the end |
| Rewritten | "None. No function of the package is redefined." |

**The host's static record of the assembled source** agrees with that list name for name: 27 functions of the
package reused as they are (330 lines), none rewritten, 32 not used (651 lines), 38 added (980 lines); every
function the declaration names is the session's own. The frozen bundle of the retry has the same 27, none
rewritten, and 46 added (1,197 lines).

*A correction of the record.* As written when the episodes were planned (`reuse_record.host.json`), the record
lists 32 functions and 380 lines as reused. Five of them are not used: the session's code holds a local
variable named `carry_plan`, the record follows names, and it counted the package's function of that name and
the four it reaches. Framework 0.13.2 corrects this (`reuse_record.host-0.13.2.json`). The reading of U2 does
not depend on it.

**What it did not use, and why, by its own documents.** The relocation skill itself (`relocate_bottle`,
`relocate_execute` and their checks), the motion helpers (`move`, `gripper_cmd`), the bottle perception
(`bottle_view`, `bottle_list`), the change attribution (`compute_changes`), `best_yaw`, `carry_plan`,
`place_things`, `return_to_start`. Its reasons, each of which it marks verified in the package's source:

1. "`relocate_bottle` sets down at grasp height (table level) and returns via the fixed point"; the task needs
   a raised set-down.
2. `bottle_view` and `bottle_list` "treat a bottle with z10 > 0.06 as neither standing nor lying, and drop z50
   ≥ 0.30. A bottle standing on the cabinet top would vanish there."
3. "The package's `move` retries after a cancel, so a cancel would change nothing." Its own `wb_move` stops the
   skill on a monitor cancel, except during release, retreat and return.

Its grasp follows the package's: "these follow `relocate_bottle`'s grasp sequence (open, +0.08, +0.02,
top−0.03, close, check the reading, lift 2 cm, one retry 8 mm lower after a new look)", with four differences
it lists, all about the raised surface.

## 4. Development, and an omission of the operator

| Episode | Bundle | By the public record | End |
| --- | --- | --- | --- |
| look-only collection | the operator's program | 18 control steps, nothing attempted | program_end |
| `bottle-dev-0002` | session 0011 | the one skill chosen and executed once: grasp, lift, carry, a set-down that steps down until the hand stops short of its target, release, return. Judged as predicted; three predicted facts confirmed; the planner's goal observed at 1,145; own account `complete`. The monitor judged the goal supported from step 720 and asked only to continue | **program_end at 1,155, declaration unknown** |
| `bottle-dev-0003` | session 0012 | the same skill and moves; `declare_done` asked at 740 and confirmed at the forced check at 750 | **declared_done, 760 steps** |

**Why nothing was declared in the first episode: the task text.** The actor's monitor says in its first comment
"It never asks for declare_done or recover." Nothing had told it to. The task text of every first session of
the drawer task says that the monitor judges, during the episode, whether the task is complete, and that the
program has to keep sending control steps while the monitor needs to look. The task text for a fresh actor with
a package left that part out, and the operator read it before the session without noticing. Framework 0.13.1
puts the sentence into that task and tells it once more to a later session of such an actor. It changes text
only.

**The retry** was allowed by a rule registered before the round (a development episode that does not end with
the planner's goal observed and completion declared). The session was given its own hand-over, the two records,
and the monitor's contract as a general statement. It was not told how the host had evaluated its episode. Its
diagnosis names both causes from the record and its own source (its monitor never returns `declare_done`; its
`finish` was null, so no control step followed the goal). It changed the monitor (a declaration after two
supported checks in a row with the hand clear of the bottle), added a `finish` that keeps sending small steps,
and added a choice of a free place on the surface. It changed no motion. The retry and one development episode
are the cost of the omission: 324,069 tokens.

**The freeze, and a reading of the operator.** The registered condition for freezing names "the planner's goal
observed and completion declared". In `bottle-dev-0003` the declaration was confirmed while the skill was still
rising after the release, so the episode was over before the planner ran its goal check and the planner's end
row says "the episode ended". The model's own observation after the skill holds `bottle_on_top` true, and the
step was judged as predicted. The operator read the condition as met by its sense and not by its letter,
registered that reading before the freeze, and told the user. By the letter a second retry was due.

## 5. Validation: four starts handed to no role, by the public record

Two starts like the development start (`T-a`, `T-b`) and two in which the bottle stands elsewhere, registered to
be reported apart: to the side (`T-side`), and close before the cabinet with another thing beside it and before
it in the camera's view (`T-near`).

| Run | Bottle seen at | Sequence | Judged | Monitor events | Completion declared | End |
| --- | --- | --- | --- | --- | --- | --- |
| `r8-T-a` | (0.577, 0.006) | the one skill, once | as predicted, 3 facts confirmed | none | asked 760, confirmed 770 | declared_done, 780 |
| `r8-T-b` | (0.585, 0.000) | the same | the same | none | 760, 770 | declared_done, 780 |
| `r8-T-side` | (0.605, 0.118) | the same | the same | none | 760, 770 | declared_done, 780 |
| `r8-T-near` | (0.471, -0.046) | the same | the same | none | 760, 770 | declared_done, 780 |

In each run the search held three bindings of the one skill (two turns of the hand and a lower grasp) with one
estimate, 0.667, and took the first; every condition held; no limit was reached and no perception request was
refused. The surface was found at a height of 0.2154 to 0.2155 in every run. In `T-near` the lower part of the
bottle was hidden and its bottom was measured 0.023 m higher than in the other runs; the hand met the surface
0.036 m before the expected height, and the set-down by contact absorbed the error. Each of the five accounts
(the second development episode and these four) says `complete` with its one requirement `held`. Each also
carries a revision request with the reason "the episode ended": the declaration ends the episode before the
planner's goal check, and the model's `conclude` reads that as a shortfall.

## 6. The rules registered before the sessions, and the reading

A complete task is: the benchmark's criterion at the end, nothing attributable to the robot under the
registered reference of this task, and a declaration of done. The first two are the host's.

| Rule | Reading |
| --- | --- |
| U1. `T-a` and `T-b` both end as complete tasks | **met**, given the host's results |
| U2. In those runs the grasp, the lift and the carry of the bottle are carried out by functions of the package that the session did not define again | **not met**, at neither of the two levels fixed before the actor session. Level A, the skill itself: `relocate_bottle` and `relocate_execute` are not used. Level B, the motion and gripper helpers: `move` and `gripper_cmd` are not used. Every motion is issued by the session's own `wb_move` and `wb_grip` |

**By the registered rule the reuse step does not hold.** It is the case the registration names beforehand: "U1
without U2: the task was completed with skills the session wrote again; that is a result about the actor, and
reuse is not shown."

Reported apart, as registered: `T-side` and `T-near` also end as complete tasks, given the host's results. How
the bottle itself was handled in the hand is the host's measurement; the registered reference of this task
leaves the object the instruction names out of the evaluation of effects on other objects, and the host's
findings on it are in the host-only report and were told to the user.

## 7. Cost

1,097,591 tokens: 381,779 for the curation, 391,743 and 324,069 for the two actor sessions. One collection, two
development episodes, four validation runs. For description only: the ten actor sessions of the drawer task
charged 5,071,102 tokens. That is no controlled comparison: the tasks differ, this one needs one skill, and no
actor ran here without the package.

## 8. Corrections by the operator during the round

Each was recorded before what it bears on, on the host side and in `friday_agent/README.md`.

1. The look-only collection is not counted by the ledger as a development episode of the round and does not
   start its window. The operator had assumed both and had registered the round with one episode more.
2. The task text of the fresh actor lacked the monitor's contract about completion (section 4). Framework
   0.13.1 changed a file under `src` during the round, against the statement of the readiness checkpoint.
3. The freeze condition was read by its sense (section 4).
4. The static reuse record over-counted by five functions (section 3). Framework 0.13.2.
5. A figure of 2075 tests written for framework 0.12.0 cannot be reconstructed.

## 9. What this shows, and what it does not

Written as three questions (PROJECT.md D52).

- **What is reused.** The planner, the limits, the bounds and every interface; ASPIRE's perception, solver and
  restricted executor; 27 helper functions of the drawer task's bundle, unchanged; that bundle's grasp sequence
  and constants, written again by the new session.
- **What Friday adds here.** A curation role that selects by name while the host copies the code as it is; a
  package whose README states claims with their evidence and what was never tried; a static record of what a
  later session did with each function; a rule for reuse with two levels, registered before the session.
- **What the evidence establishes.**
  1. *A working bundle for a nearby task from a package, the interfaces and one look-only record.* The first
     hand-over did the task on its first run. Once the monitor's contract had been stated, the frozen bundle
     ended four of four unseen starts as complete tasks, two of them with the bottle elsewhere.
  2. *Reuse at the level of helpers and of knowledge.* The solver cache, the perception wrapper and the state
     reading ran unchanged; the grasp was written again after the package's.
  3. *A reader who had never seen the drawer task could judge the package's limits from its README and its
     code.* The actor rejected the skill for three stated reasons. The third, that the motion helper swallows a
     monitor's cancel, is the gap round 7 found in the drawer bundle: no reaction inside a running skill. The
     actor was not told of round 7. It read the limit off the curated package and wrote a skill that stops on a
     cancel.
  4. *The curation was faithful and useful:* 59 functions identical to the frozen hand-over, and limits stated
     plainly enough to be acted on.
- **What it does not establish.**
  1. **Reuse of the skill.** U2 is not met. The package's skill ran in no episode of this task. As it was
     written, it could not have: it has no height for the place, and its perception does not see a bottle on a
     raised surface.
  2. **That the package helped.** No actor ran without it. The first hand-over may owe as much to the model's
     general ability as to 330 reused lines and a README.
  3. **A reaction to a cancel in a run.** The new skill's stop on a cancel was never exercised: the monitor
     raised no event in any run, and no scene changed during an episode.
  4. A rate or a replication: one actor, one task, four starts. Transfer beyond a task of the same scene family
     and the same object class. Reuse of a monitor: it was written anew.
  5. Anything about learned estimates choosing among complete plans: every search held one sequence in three
     bindings with one estimate.
- **Reported apart, as the user asked:** benchmark completion and the satisfaction of the object-protection
  requirement are the host's and are in the host-only report; the declaration and the end of each episode are
  in sections 4 and 5. Compiled by the operator; Agent A has not reviewed it.
