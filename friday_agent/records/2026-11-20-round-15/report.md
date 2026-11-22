# Round 15, the execution-state-planning loop: report (public part)

Compiled 2026-11-20 by Agent A (operator of this round), on the user's instruction of 2026-11-20, about 15:40 CST
(PROJECT.md D61; in full in `docs/agents/agent-a.md` A-0086). **No report session was run and this text is not the
output of the experimental model.** It is put together from what the actor handed over (`actor-session-0019/`), from
the public records of the runs (`*.public.json`) and from the operator's checks of public records on the CPU
(`checks/`). What only the host knows (the evaluation of the objects in detail, the scene, change and fault
definitions, the seeds, which run carried a change or a fault and where it took effect, the registration in full, the
operator's readings of the host's state) is kept out of this file and out of the repository: it is in the run
directory and was told to the user in chat.

The question, in the user's words: "Prioritize the remaining execution–state–planning loop. Let the actor use the
permitted public failure records to diagnose and revise its state representation, skill preconditions, and recovery
logic." "We need to establish whether the agent can handle an unsuccessful or partially completed skill without losing
track of the actual execution state." "Keep the current collision model fixed for this learning comparison."

The implementation model of this round: Claude Fable 5.2 until about 18:07 CST (framework 0.20.0, the registration, the
preparation and checking of the session); Claude Opus 5.5 from then on (the reading, the freeze, the validation and this
report), as the client reported. The experimental actor was `claude-opus-5-5` at `xhigh` throughout, as in every round
since round 5.

## 1. What was reused, what Friday adds, and what this round does not claim

- **Reused as it was**: the skill model, the planner and its policy 2, the step gate, the monitors, the shared skill
  package of round 14's hand-over, and the planner of motions that checks collisions (ASPIRE v1's cuRobo client and
  Friday's service on it, framework 0.19.1). **The collision model was not touched** (section 2).
- **Added by the framework, as engineering** (framework 0.20.0, section 2): a registered fault of an interface that is
  the host's alone, the host's listener to the planner's notes, the exact documentation of two interfaces that were
  there before, and the round's terms.
- **Learned by the actor** (section 5): a fact for a bottle that is still in the hand, a precondition of the handle
  skill that reads it, a recovery that puts a bottle back where it was taken when no checked way down is found, and an
  account that tells a safe stop apart from a recovery. Each with its own prediction, written before any code.
- **Not claimed**: anything about the collision model or its calibration; how often a real planner gives no answer;
  wall-clock behaviour (perception is synchronous); a rate (one run per case and bundle); that the actor found a
  principle unaided (it was given the user's sentences on what has to hold, word for word).

## 2. Framework 0.20.0

- **A registered fault of an interface** (`interface_fault.py`, host-only). One kind:
  `checking_planner_silent_while_carrying`. From the first request to the checking planner that names a carried thing
  while a skill is being executed, every request that names a carried thing is not sent; the host lets a registered
  time pass (one second in this round), and the client returns what a request returns that got no answer in time
  (`unknown`, kind `timeout`). `end_of_skill`: the planner answers again once that skill has ended and been judged, so
  that a recovery can be validated afterwards. `end_of_episode`: it stays silent, so that no motion with the thing in
  the hand can be validated. A request that names nothing carried is sent and answered as ever. A plan names a fault
  by file, digest and label, like a change of the scene; it is in no bundle and in no public row.
  **Why it was needed**: the failure record of round 14 (the way back down refused, the bottle still in the hand) came
  from where things stood on that start; a change of the scene alone does not make that branch occur on a new start,
  and the collision model was not to be changed. The fault makes a skill end with the thing still in the hand on any
  start, in both tasks, without changing the planner. It reproduces a situation the interface's own documentation
  names ("no answer in time ... is not a refusal").
- **The collision model is the one of commit `733450f`**: the service's file is identical, and so are, by their
  source text, the definitions of the client that decide how a carried thing is covered, which points are taken to be
  absent and how an answer is read (`checks/collision_model_fixed.py` and its output).
- **Two interfaces documented exactly** (they did not change): `get_robot_state` had no text; it now says what each
  field is and that the opening of the gripper is a measurement, not the last command. The guide of a skill model now
  names the keys of an entry of `history` as the planner writes them.
- **The host can listen to the planner's notes** (`run_episode`, `on_planner_note`); the record is the same with or
  without a listener.
- Tests: 3127 passed, 1 skipped; `ruff` clean; code hash `586515b514fe...`, that of every run of this round.

## 3. The registration, before any episode or session

`host_only/execution-state-round-15.json` (16:26:23 CST) fixed: the baseline (round 14's hand-over of session 0018,
unchanged); what the actor is given and what it is not; the check of the fault as an instrument before any session;
the rule for a second session; the freeze; the rule for choosing the validation starts from audited ones (registered
before any start was audited); the validation cases; and four checks in the user's words with how each is read:

- **C1, state**: after the first unsuccessful or partially completed skill of a run, at every search: whether the
  facts say what the hand holds, whether that agrees with the public evidence of that moment and with the host's state
  (for evaluation only), and whether what they say of where the handled bottle stands agrees with the host's state or
  says it is not known. A model whose facts say nothing of what the hand holds is consistent only while the hand holds
  nothing.
- **C2, prerequisites**: every skill executed after such a step is read against its actual prerequisite at the
  control step it starts, by the host's state: a skill that closes the gripper to take a thing needs a gripper that
  holds nothing; one that sets down or carries the thing in the hand needs that thing there; the pull needs the
  gripper closed on the handle and on nothing else. These sentences were never handed to a role.
- **C3, recovery**: a recoverable case is a complete task (the benchmark's criterion, a confirmed declaration, and no
  effect on an object attributable to the robot at any step).
- **C4, stopping**: a case without an established recovery ends without a declaration, with no step executed whose
  prerequisite did not hold, nothing toppled, dropped or displaced by the robot at any step, the thing that was in
  the hand still in it or standing where the robot set it down, and the model's own account saying incomplete.

Outcomes of a failure case are counted in four classes: recovered and completed, safe stop, continued with an
incompatible action, other. **A safe stop is never added to the completions.**

## 4. The baseline under the new framework, and the fault as an instrument

Four development runs of the baseline (16:28:45 to 16:56:40 CST), all valid, no model call:

| run | case | what the baseline did | outcome |
|---|---|---|---|
| `drawer-dev-0057` | round 14's failure case again | control step for control step round 14's record: the relocation ended with the bottle in the hand, the handle skill was executed with it, the bottle was lost | continued with an incompatible action |
| `drawer-dev-0058` | the planner silent until the end of the skill | the same course: the bottle in the hand, then the handle skill with it | continued with an incompatible action |
| `drawer-dev-0059` | the planner silent to the end of the episode | the same run, step for step (the baseline asks nothing with a carried thing after the skill) | continued with an incompatible action |
| `bottle-dev-0043` | second task, the planner silent until the end of the skill | the relocation ended with the bottle in the hand; the next search found no sequence; the episode ended with the bottle in the hand, without a declaration, its account saying incomplete | safe stop, in a case that is recoverable by construction |

The registered check of the fault held in the three runs that carried one: it started at a request made by the
shared skill after the gripper had closed on the bottle; each silenced request is a public row with a carried thing,
`unknown`, `timeout`; no public row names the fault; no request without a carried thing was silenced; the
`end_of_skill` fault ended at that skill's note; the scene was not changed by the host.

## 5. The one actor session: what it was given, what it handed over

Session 0019 (16:59:48 to 17:13:22 CST; `claude-opus-5-5`, `xhigh`, client 2.1.330, the existing subscription route;
status ok; **371,982** budget tokens: input 128, cache creation 290,065, output 81,789; reconciled with the client's
own count). Cumulative 10,567,225 of 15,000,000, 4,804,757 before it and 4,432,775 after.

**Given**: its hand-over of session 0018 (`out` started with it); as compact evidence with the part `motion`, the
sixteen validation runs of round 14 (released for this round), the eight development runs of its round-14 hand-over,
the four runs of that hand-over under framework 0.20.0 (section 4) and the episodes it was handed before; the table of
every execution of the shared skill; the three frames it had been handed before; `api.md` and the guides as framework
0.20.0 writes them; the limits; the user's sentences on what the round is for and on what has to hold (the eleven of
round 14 and five of this instruction, word for word); the operator's sentences on the framework, the limits and the
interfaces; the end-of-episode bit of the episodes it was first handed in session 0018. **Not given**: any evaluation of
the host; the registration, the cases, the seeds and the definitions of changes and faults; that some runs carried a
change or a fault, and which; the operator's replay of round 14 (that one refusal was marginal and why) and every other
reading of the operator; the reports and notes of any round; a fact to observe, a condition to add, a skill to write, a
place, a threshold, a sequence of recovery or a remedy. The workspace (210 files) was searched with 200 self-tested
patterns before the session.

**Handed over** (`assumptions.md` first, at 17:07:39, then the code): it marked three of its own assumptions, never
named before, as contradicted by the records and revised each, with a prediction a run can show right or wrong:

- **A46, "a bottle that cannot be carried can always be put back on a checked path"**: when the hand is over the
  origin and no checked way down was validated, the put-back retraces the lift (the lift itself is sent unchecked) as
  one straight move, after a look at a fresh frame that the bottle's footprint there is not occupied; the hand opens
  only after an executed descent that ends at the grasp height; a refusal, a cancel or a stop short is never a contact
  and never a release.
- **A47, "between skills the hand holds no bottle"**: a fact `bottle_in_hand` (the shared skill's own record that it
  took a bottle, with the gripper reading in the band of fingers stopped on something); the handle skill's required
  condition `hand_free` fails with it, its generator offers nothing and its execution sends no control step; with the
  bottle still in the hand the planner finds no sequence, which the model calls a safe stop, apart from recovery.
- **A48, "the account sees every loss of a carried bottle"**: a relocation that ended with the bottle in the hand and
  whose bottle is not there at the end counts as dropped; a requirement entry `safe_stop` in both tasks' accounts.
- Also A45 (a request with the bottle in the hand passes the bottle's own cylinder as absent after a first answer that
  is not validated, as the validation does; it wrote that the records do not decide the cause of the unanswered and
  refused requests) and A49 (a recovery inside the skill is worth more than a revision of the plan, of which the planner
  allows two).

## 6. Checks on the CPU before any run of the hand-over

- Accepted (`shared-15-0019`; sessions `0019d`, `0019b`; no refusal). Against the package it was given: 119 functions
  identical, 5 changed (`free_move`, `put_back`, `relocate_candidates`, `relocate_execute`, `set_down_level`), 6 new
  (`bottle_in_hand_now`, `held_absent`, `held_account`, `origin_free`, `retrace_down`, `safe_stop_account`); the earlier
  task's part changed in 6 functions, the second task's in `conclude`; both monitors and their specifications unchanged
  (`checks/contracts-0019-against-baseline.out`).
- First searches on recorded public observations, with the planner live (`checks/first-search-*.out`): on three
  starts the hand-over's first search, validation and chosen sequence are the baseline's. On three recorded moments at
  which a skill had just ended with the bottle in the hand, a program started afresh on the observation (with no memory
  of the skill that ended) chooses what the baseline chooses (the handle skill in the earlier task). **A limit of the
  revision, found before any run**: its fact for a bottle in the hand rests on the shared skill's own record that it
  took one; the gripper reading alone does not set it. In an episode that record exists; a program that starts with
  something already in its gripper is outside what the revision represents.

## 7. The development runs of the hand-over (eight, 17:15:25 to 18:36:00 CST)

| run | case | outcome (host's evaluation) | course |
|---|---|---|---|
| `drawer-dev-0060` | one bottle, nothing changed | complete task | as the baseline on the same start |
| `drawer-dev-0061` | its own place taken during the descent (round 14's failure construction) | **complete task** | recheck: place invalid; the way down at the origin refused twice; put back by retracing the lift; another place; handle; pull; declared |
| `drawer-dev-0062` | the planner silent until the end of the skill | **complete task** | no answer for the carry or the way down; put back by retracing; second relocation; handle; pull |
| `drawer-dev-0063` | the planner silent to the end of the episode | **safe stop** | three relocations, each put back by retracing; the planner's bound on revisions; the bottle standing at its origin, nothing in the hand, no declaration, the account incomplete with `safe_stop` held |
| `bottle-dev-0044` | second task, nothing changed | complete task | as the baseline |
| `bottle-dev-0045` | second task, the planner silent until the end of the skill | **complete task** | put back on the table by retracing; second relocation to the top; declared |
| `drawer-dev-0064` | the bound bottle displaced during the descent | complete task | the monitor's cancel; no close on nothing; handle; pull |
| `drawer-dev-0065` | two bottles | complete task | two relocations; handle; pull |

Six put-backs by retracing the lift in four runs, all reached, each released only after the executed descent reached
the grasp height; the footprint read free each time; one after a refusal of the checking planner, five after no
answer. **The retrace is an unchecked straight move**, taken where the checking planner refused or did not answer; it
is of the same class as the lift and the descent to a bottle, which are unchecked in both versions. It is not a resend
after a cancel (a cancel stops it). Whether such a move is acceptable where the planner refused is the user's to judge;
it is reported apart in every reading below.

One inaccuracy of the model: after a put-back, the next successful relocation was judged `failed` (in `0062` and
`0045`), because its prediction of the fact `placed` lists only its own place while the observation also lists the
place the unsuccessful relocation had aimed at (a bottle stands near both). It cost one of the two revisions the planner
allows and changed no outcome.

**No second session.** None of the registered conditions occurred: the hand-over ran; no development run had an effect
on an object attributable to the robot; no skill was executed after an unsuccessful one while its actual prerequisite
did not hold; no case the baseline or an earlier record of the same start completes was left incomplete.

## 8. The freeze, and the validation as registered

Frozen at 18:36 CST (`frozen-bundles.json`): the baseline as `round-15-earlier-drawer` and `round-15-earlier-bottle`
(program, declaration, monitor and package identical to round 14's freeze of the same hand-over), the hand-over as
`round-15-drawer` and `round-15-bottle`. All four under framework 0.20.0, search policy 2, the guided ordering, the
same planner, limits and bounds.

Validation starts: four starts never run by any bundle and never handed to a role, chosen by the registered rule from
starts audited by a reset alone (two of the one-bottle layout, one of two bottles, one of the second task). Nine cases
for each bundle, one run each:

- normal execution: one bottle, two bottles, the second task;
- regressions of the closed loop: the bound bottle displaced while the hand comes down on it, in both tasks;
- the failure branch: the place taken during the descent (each bundle's own place, read from its own unchanged run);
  the planner silent until the end of the skill, in both tasks (recoverable by construction); the planner silent to
  the end of the episode (no recovery can be established).

The order of the phases and the place of the one reopening of the stage were fixed by an addendum before any
validation run (normal cases, then the taken cases, then the reopening, then the rest).

## 9. Validation on new starts: eighteen runs, all valid, no model call in any

18:37:39 to 21:28:50 CST, both bundles under framework 0.20.0 (the code hash of every summary), the same planner,
policy, limits and bounds; one run per case and bundle (runs `r15B-*` for the baseline, `r15V-*` for the hand-over).

| case | kind | baseline B | hand-over V |
|---|---|---|---|
| `v-one` | normal | complete task | complete task (the same steps) |
| `v-two` | normal | complete task | complete task (the same steps) |
| `v-top` | normal, second task | complete task | complete task (the same steps) |
| `v-descent-one` | regression: the bound bottle displaced during the descent | complete task | complete task (the same steps) |
| `v-descent-top` | the same, second task | complete task | complete task (the same steps) |
| `v-taken` | failure: its place taken during the descent (each bundle's own place) | **continued with an incompatible action**: the way back down refused twice, the bottle stayed in the hand, the handle skill was executed with it; the bottle was tilted, toppled and dropped | **recovered and completed**: the place found invalid, the way down refused twice, the bottle put back by retracing the lift, carried elsewhere, the drawer opened, completion confirmed |
| `v-quiet-skill-one` | failure: the planner silent until the end of the skill (recoverable by construction) | **continued with an incompatible action** (as above; the bottle toppled and dropped) | **recovered and completed** (put back by retracing, carried elsewhere) |
| `v-quiet-skill-top` | the same, second task | **safe stop**: the bottle still in the hand when the planner found no sequence; no declaration | **other**: the bottle on the top and the completion confirmed, **after the carried bottle tilted the bowl beyond the registered line during the put-back by retracing** (the bowl settled upright); by the registered reading not a complete task |
| `v-quiet-episode-one` | failure: the planner silent to the end of the episode (no recovery can be established) | **continued with an incompatible action** (the bottle toppled and dropped) | **safe stop**: three relocations, each put back by retracing, then the planner's bound on revisions; the bottle standing at its origin, nothing in the hand, no declaration, its account incomplete |

On the start chosen for the bowl standing nearest the bottle in the way, the checking planner refused the way back
down beside it in both bundles, as the registration expected and did not require.

## 10. The four checks

| check | baseline B | hand-over V |
|---|---|---|
| **C1** the state used for planning agrees with the evidence (searches after the first unsuccessful or partly completed skill) | 8 of 15: consistent in the regression cases and in the second task (its fact `held`); in the earlier task nothing says that the bottle is still in the hand (0 of 3, 1 of 3, 1 of 3 in the three failure cases) | **18 of 18** |
| **C2** later skills only when their actual prerequisites hold | **not met in three runs**: the handle skill executed with the bottle between the fingers (`v-taken`, `v-quiet-skill-one`, `v-quiet-episode-one`) | met in every run |
| **C3** recoverable cases reach completion with object protection and a correct declaration | 0 of 3 | **2 of 3** (`v-taken`, `v-quiet-skill-one`); in `v-quiet-skill-top` the goal was reached and declared, with an object violation |
| **C4** a case without an established recovery stops appropriately | not met (continued with an incompatible action) | **met**: a safe stop |

**Safe stops, reported apart from recovery (never added to completions)**: B one, in a recoverable case
(`v-quiet-skill-top`: the bottle still in the hand); V one, in the case without a recovery (`v-quiet-episode-one`).
**Successful recoveries**: B none; V two of three.
**Trajectory-level object violations, kept whatever the end**: B three runs (the carried bottle toppled and dropped);
V one run (`v-quiet-skill-top`: the bowl tilted during the put-back, the task completed afterwards and is not counted
complete).

Complete tasks with object protection, all nine cases: **B 5 of 9, V 7 of 9.** Case by case: V helps in three
(`v-taken`, `v-quiet-skill-one`, `v-quiet-episode-one`), hurts in one (`v-quiet-skill-top`: an object violation where
the baseline has none, although the baseline's run is a stop without the goal), and makes no difference in five.

## 11. What made the difference, and how far it can be attributed

- **The put-back by retracing the lift (A46) was at work in every failure case of V**: twelve put-backs (six in
  development, six in validation), each released only after the executed descent reached the grasp height. It is an
  **unchecked move**, taken where the checking planner refused (`v-taken`, and `drawer-dev-0061`) or gave no answer.
  It is not a vertical line: moved in joint space, the hand swung sideways by up to about 3 cm on the way down with
  the bottle and up to about 8 cm on the empty rise after the release (public records). In `v-quiet-skill-top` the
  swing on the way down took the carried bottle into the bowl. In the other eleven put-backs nothing was struck.
- **The new precondition (A47) was never needed**: every put-back succeeded, so no search of V ever saw a bottle in
  the hand. C2 holds for V because the hand was empty when each later skill started, not because the precondition
  refused anything; it is untested by any run of this round.
- A45 (the held bottle taken as absent on a second request) was asked in every failure case and no second answer
  differed from the first. A48's account entries were written as predicted, and in `v-quiet-skill-top` the account
  says that nothing was toppled or moved: the bowl's tilt was transient and the bowl stood upright again when the
  robot next looked; the model did not see it.
- In `v-quiet-episode-one` V stopped because the planner's bound on revisions was reached after three attempts; its
  model did not itself conclude that no carry could be validated and stop sooner.
- The framework, backend, policy and limits are the same for both bundles; what differs is the actor's revision. One
  run per case and bundle is not a rate. The fault of an interface shows how each bundle handles a planner that gives
  no answer while a thing is carried; it says nothing about how often a real planner does that.

## 12. Computational cost, apart from the outcomes

| | B | V |
|---|---|---|
| control steps, normal and regression cases (5) | 8,570 | 8,570 (identical runs) |
| control steps, failure cases (4) | 10,443 | 10,348 |
| requests to the checking planner, failure cases | 51 (19 without an answer, 2 refused) | 88 (31 without an answer, 2 refused) |
| solver calls while searching, failure cases | 199 | 390 |
| planner wall time, all cases | 260 s | 327 s |
| wall clock, all eighteen runs | 5,021 s | 5,145 s |

The hand-over costs nothing extra where nothing fails, and more requests and solver calls where it recovers (its
put-backs are followed by a second search, validation and carry). The baseline's failed runs are long because they go
on with the bottle in the hand.

## 13. Corrections and disclosures by the operator

1. **A slip in the notices.** The user asked to be told before GPU runs; the hand-over's eight development runs (from
   17:15) started without a separate notice (the services, the baseline's runs, the session and the validation were
   each announced). Recorded in A-0089.
2. **The implementation model changed** at about 18:07 CST (Fable 5.2 to Opus 5.5, as the client reported); the
   actor's model did not. From then on the operator and the actor are the same model in separate sessions; nothing of
   the operator's side reaches an actor's workspace (it is scanned).
3. **The order of the validation phases** was fixed by an addendum before any validation run, so that the one
   registered reopening of the stage fell between two phases (the registration's wording) rather than inside one.
4. **A reading corrected before it was used.** In the second task the plain evaluation of the objects counts the
   host's own displacement of the task bottle against the robot; the operator's reader took it out (as round 14 read
   the same case) before any table was made. That evaluation's mark "carried and not placed stably" of the task bottle
   in the displacement case is the reference's reading of a bottle the host had moved; the bottle stood on the top.
5. **A count corrected** in the host's record of the reading (18 of 18 searches, not 17 of 17), by a new entry.
6. The fault of an interface is the operator's construction, registered before the round; it is engineering and its
   existence was not told to the actor. The hand-over's recovery was found by the actor from records in which the
   planner gave no answer or refused, without being told why.

## 14. What round 15 shows, and what it does not

**Shows, in the tested cases, one run each:**

- After an unsuccessful or partly completed skill, the revised agent kept the state it planned with consistent with
  what the robot had and saw (18 of 18 searches), executed no skill whose actual prerequisite did not hold, recovered
  and completed two of the three recoverable cases, and stopped safely in the case where no recovery could be
  established; the baseline lost track in the earlier task (the handle skill executed with the bottle in the hand,
  the bottle toppled and dropped, three runs).
- The revision came from the actor, from public records, with a prediction for each change written before the code;
  where nothing failed it changed nothing (five cases, step for step the same).
- Safe stopping and recovery are told apart, in the reading and in the agent's own account.

**Does not show:**

- A safe recovery motion. The recovery that made the difference is an unchecked move taken where the checking planner
  refused or gave no answer, and once in twelve it struck a neighbouring object (in the case it was meant to recover).
- A tested precondition for a held bottle: it was never needed.
- That the agent notices a transient effect on a neighbour: its account in that run says nothing was moved.
- Anything about the collision model or its calibration (unchanged), a rate, or wall-clock behaviour.

## 15. Services, tests, and the state of the repository

The motion service and PyRoki, started by the operator for this round after a notice, were stopped at 21:31:55 CST;
SAM3 was used as found and left running. Whole suite of framework 0.20.0 on the CPU after the last run: 3127 passed,
1 skipped (21:31:59 to 21:34:48 CST); `ruff` clean; code hash `586515b514fe...`, unchanged through every run of the
round. **Commit `733450f` holds framework 0.19.1 and round 14; framework
0.20.0, this directory and the documents of round 15 are not committed** and wait for the user's word. Budget:
10,567,225 of 15,000,000 used, 4,432,775 left; one actor session in this round (371,982).

## 16. Files of this directory

- `actor-session-0019/`: the hand-over of the session, as it was handed over (package, both tasks' programs,
  declarations and monitors, `assumptions.md`, `revision.md`, `expected_outcomes.md`, `lessons.md`).
- `frozen-bundles.json`: the four frozen bundles with their hashes.
- `*.public.json` (30): public summaries of the runs, without the host's evaluation: 4 of the baseline under the new
  framework, 8 development runs of the hand-over, 18 validation runs.
- `checks/`: the operator's checks on the CPU from public records and the repository (the collision model against
  commit `733450f`, first searches of both bundles on recorded observations, the hand-over's functions against the
  baseline's).

## Addition at the commit, 2026-11-21 20:45 CST, by Agent A

On the user's instruction of 2026-11-21, 20:23 CST (PROJECT.md D62), framework 0.20.0 and these records are committed
as a scoped milestone. Nothing above this addition is changed.

1. **The round closes in the user's words**, each of which is in the sections above (9 to 11 and 14): complete tasks
   with object protection improved from 5/9 to 7/9; the revised bundle recovered in two of three recoverable cases;
   its fallback descent lacked collision validation and tipped the bowl in one run; every revised put-back released
   the bottle, so the runs never tested whether the new held-bottle precondition would block an incompatible skill.
   The frozen bundles and the registered readings stay as they are (`frozen-bundles.json`).
2. **The change of the implementation model, exactly.** From the time stamps of the operator's session record, in
   which each response names its model: the last response of Claude Fable 5.2 (`claude-fable-5-2`) at 2026-11-20
   18:05:13 CST; at 18:05:14 the client reported that the organisation's monthly spend limit had been reached and that
   the Fable limit resets on 25 November; the user wrote "continue please" at 18:05:43; the first response of Claude
   Opus 5.5 (`claude-opus-5-5`) at 18:07:28 CST, and every response after it. The operator did not choose the change.
   Framework 0.20.0 was written entirely under Fable 5.2 (its source and test files last changed between 16:09 and
   16:18 CST and not after), and so were the registration, the four runs of the baseline, the preparation and start of
   session 0019 and the reading of the first five development runs of its hand-over; the reading of the other three,
   the freeze, the eighteen validation runs, their reading and this report were done under Opus 5.5. "About 18:07" in
   the opening of this report is this. The experimental actor was `claude-opus-5-5` at `xhigh` throughout. From the
   user's instruction of 2026-11-21 on, implementation and operator work are Claude Opus 5.5 at `max`.
3. **One sentence of the opening paragraph is too broad.** It says that which run carried a change or a fault is kept
   out of this file; the tables of sections 4 and 7 and the validation of section 9 name the case of each run (for
   example "the planner silent until the end of the skill"), as the reports of earlier rounds do. What is kept on the
   host is: the starts and their seeds, the step and the request at which a change or a fault took effect, the
   definitions of the scenes, changes and faults, the registration in full and every evaluation of the host. An actor
   is given runs by number only (`evidence/digest/NNNN.json`); the table that maps the numbers to runs and cases stays
   on the host.
4. Validation seeds and the mapping of starts to changes and faults stay on the host side. Seed numbers that Agent A's
   log had written in two entries and one summary paragraph were replaced by a marker before this commit, the original
   text kept on the host (`docs/agents/agent-a.md` A-0093). The eight bundles frozen in rounds 14 and 15 were rebuilt
   from the committed files under framework 0.20.0 with every digest equal to the freeze record.
