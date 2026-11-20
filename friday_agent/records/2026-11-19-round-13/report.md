# Round 13, placement candidates from the scene, kept for the planner and ranked by experience: report (public part)

Compiled 2026-11-19 by Agent A (operator of this round, implementation model), on the user's instruction of
2026-11-19, about 04:00 CST (PROJECT.md D59; in full in `docs/agents/agent-a.md` A-0075), items 2 to 8. **No report
session was run and this text is not the output of the experimental model.** It is put together from what the actor
handed over (`actor-session-0017/`), from the public records of the runs (`*.public.json`) and from the operator's
readings on the CPU (`verification/`). What only the host knows (the benchmark's criterion in detail, the evaluation of
the objects, the scene and change definitions, the seeds, which thing was changed where and at which step, the
registration in full) is kept out of this file and out of the repository: it is in the run directory
(`host_only/reports/round-13-report.md`) and was told to the user in chat.

The question, in the user's words: "a bounded extension of our placement model: let the agent generate placement
candidates from the current scene, retain multiple candidates for explicit planning, and use experience to prioritize
them. Preserve the existing execution loop and old-task capabilities." "The intended outcome is a stronger connection
between learned placement knowledge, explicit planning, and verified execution. We can reuse established components;
the important evidence is whether their integration improves the agent while preserving what it already does well."

## 1. What was reused from outside, and what this round does not claim

The user: "ASPIRE's public skill library includes scene-derived placement candidates, geometric ranking, and IK
filtering. We can reuse these ideas and relevant code with attribution. Give the actor the relevant excerpts as
reference material and record this external assistance."

- **Source.** The gallery data of ASPIRE's project page (`data/skill_library.json`, retrieved 2026-11-19, sha256
  `f8998ec0ea359acddeaf087ffaca8bde6029636d34e44c02333665a0ca215c3b`; NVIDIA GEAR and collaborators; the repository
  NVlabs/ASPIRE is under the Apache License 2.0; paper arXiv 2607.00272).
- **What the actor was handed** (`actor-session-0017/reference/aspire-skill-library-excerpts.md`, 15,453 bytes, sha256
  `a276fbc0337419b66a914cf5226b5722cb29de5294750b6c6127934c3671e26f`): four verbatim excerpts, each between two
  markers, cuts marked. (1) card libero-localize, "Full-Frame Depth Heightmap of a Fixture"; (2) card libero-grasp,
  "Top-Down Grasp Among Tall Boxes Seen From One Camera: Shadow Occupancy + Yaw/Shift Search"; (3) card libero-grasp,
  "Pitched Top-Down Grasp Near the Robot Base: Choose the Pitch by IK Joint Travel"; (4) card libero-transport, "Two
  Objects That Trade Sides: Place First the One Whose Target Is Farther From the Other Object", with the two-object
  variant of "Basket Drop". Chosen by the operator as the pieces on candidates made from an observed scene, their
  ranking by geometry, and the solver as a filter. Left out on purpose: every passage of the library on this
  project's own scenes (drawers, the bottle on the cabinet).
- **What the actor was told about it**: that it is not a requirement, was not written for these tasks and not
  measured in these scenes; that whether and how anything is adapted is its own decision; that what it takes is to be
  named.
- **What the actor took**, in its own words (`actor-session-0017/revision.md`, "Adapted from the reference"): excerpt 1
  (the whole frame as a height map), with its changes listed (the crop, a bounded reading of the points, a cache for
  an observation, cells without a point kept as unknown, the surface's height); excerpt 2 as an idea (rank by
  clearance to observed points, turn a candidate down below a line), without the camera-shadow model; excerpt 4 not
  as a rule ("The planner compares the orders through the predicted `placed` occupancy"); excerpt 3 not used.
- **Not claimed.** Generating placement candidates from the scene is not something ASPIRE lacks: its library
  includes it, and this round borrows it openly. What this round examines is its connection, in this framework, to
  explicit planning over several retained candidates, to experience that orders them, and to execution that checks
  the predictions.

## 2. The interface, extended by the smallest change and versioned apart (framework 0.18.0)

The user: "Keep the planner unchanged where its interfaces suffice. If candidate-dependent information requires an
interface extension, document and version the smallest necessary change separately from the actor's learned revision."

Before any session the planner's interface was audited on the CPU. It already took several candidates from a skill,
used predicted facts as the facts of later steps, widened a search that left doubt, and kept hard conditions apart
from learned ones. Two things did not suffice:

1. A generator was asked for the candidates of a pass and restricted itself. With more candidates than a pass takes,
   the model's own order decided which candidates a restricted pass saw under both orderings, so a `neutral` arm would
   still have been restricted by the model's preference.
2. A skill had one cost whatever it was bound to (the 36 complete plans of round 12's planning analysis all cost the
   same while their carries differ).

The extension, all of it the framework's and none of it learned: a skill may declare `"pool": true`. The planner then
asks its generator for the whole bounded pool (at most 6) in the order the model prefers, and makes the restriction of
a pass itself: in the model's order under `guided`, in the order of the keys under `neutral`. A candidate of a pool may
carry its own `cost_steps`; an entry marked `rejected` is recorded with its reason and never considered; every call of
a generator is recorded with what it returned and the solver and perception calls it made. A skill that does not
declare a pool runs as before: the two bundles frozen in round 12 were run unchanged under 0.18.0 and gave their
records of round 12 step by step (1470 and 750 control steps, the same commands, planner rows and monitor
judgements). The bound on solver calls while observing, searching and checking was raised from 120 to 360 for every
bundle of the round (one search of the frozen model over five places had asked the solver 63 times in round 12's
analysis). Tests: 2723 passed, 1 skipped.

Also the framework's: what a session can be handed (reference material from outside with its source and digest; the
guide's section on a pool; a table of every execution of the shared skill with its binding; recorded frames as the
public tools give them), and a margin below the allowance at which a session is stopped.

## 3. The audit of the public inputs, before the session

The user: "Audit the public inputs first. An area without a detected bottle is not automatically an observed, empty
support surface. Missing evidence must remain uncertain."

On the CPU, from public records: an observation holds, for each camera, a depth frame, the intrinsics and the camera's
pose in the robot's frame, and the public tool `mask_to_point_cloud` takes any mask of the frame's shape; so the whole
frame can be put into the robot's frame with the public tools alone (a contract test of the framework runs it in the
sandbox). On recorded starts of the drawer task, in cells of 1.5 cm, about 2,000 cells show the table, about 940 show
something above it, and about 610 hold no point (behind the cabinet seen from the camera, beyond the frame, behind
standing things and the arm). The fixed-position version's place test (outside the swept volume, and 0.05 m plus half
a width from every candidate of its bottle prompt) was applied to a 2 cm grid of hypothetical places on three recorded
starts: of 741 to 783 places it calls clear, 190 to 258 lie on observed surface over a bottle's foot, 452 to 471 where
something stands that the bottle prompt did not return, and 54 to 91 where part of the foot has no point. That is the
gap the user's sentence names, measured.

The actor was given, in the operator's sentences, what the interfaces do and cost (a mask may be `depth > 0`; a place
behind something has no point; the tools are not counted as perception calls), three recorded frames as the public
tools give them, and no place, clearance, cell size, way to rank or way to use experience.

## 4. The one actor session: what it was given, what it handed over

One session ran (0017; `claude-opus-5-5`, effort `xhigh`, the actor of rounds 9 to 12 with no memory of them but its
own hand-over). The allowance held one session and no second one; the user had been told so before it started.

**Given**: its hand-over of session 0016; the permitted public records of the runs of that hand-over as compact
evidence, with a table of every execution of the shared skill and its binding; three recorded frames; the reference
excerpts (section 1); the guides with the section on a pool; the limits; what the round is for and what has to hold,
in fourteen passages of the user's instruction quoted word for word (candidates from the current scene and the object moved;
"Missing evidence must remain uncertain"; "Distinguish observed outcomes, geometric heuristics, and hypotheses";
"Do not replace the fixed list with a dynamic list that still returns only the first feasible location"; "Predicted
states must include occupancy created by earlier planned placements"; "Current observed constraints must take
precedence over remembered preferences"; bounds and recorded costs; the execution loop preserved). **Not given**: any
evaluation of the host, the cases and starts of the validation, which kinds of start it holds, the planning analysis
of round 12, a place, a threshold, a way to rank.

**Because the actor was given those sentences, what follows shows how it built a solution under stated
requirements. It does not show that it arrived at the requirements, or at the idea of scene-derived candidates, on
its own.**

**Handed over** (`actor-session-0017/`; the shared package 115 functions, 94 before: 86 identical by the syntax tree,
8 changed, 21 new, none removed; both monitors and their specifications unchanged):

- *Candidates from the current frame* (`scene_cells`, `place_eval`, `place_verdict`): the whole scene-camera frame as
  points, cropped to the task's place region, binned in 1.5 cm cells that keep the highest point. A cell is
  `support` (within 6 mm of the surface's height), `occupied`, `below`, or `unknown` when it holds no point; in its
  words, "Unknown is never taken for free." A place is accepted when at least 0.85 of the cells of a bottle's
  footprint are seen at the surface's height and none is higher, with a body gap of 0.005 m to known bottles and
  planned places and 0.02 m to occupied cells.
- *A pool for the planner* (`place_pool`, `relocate_candidates`, `"pool": true`): for each bottle to be moved, up to
  six distinct places (0.05 m apart), each with its hand turn, carry height, measures and its own cost; the places
  turned down are returned as `rejected` entries with their reasons. The task supplies the region, the surface and
  the remembered places; the fixed list of five table places is gone from the drawer task.
- *Experience in three classes* (`place_class`): `observed`, within 0.03 m of a place where the task's records set a
  bottle down and it stood; `similar`, with gap, inset, reach, carry length and unseen share inside the range of
  those records, "a heuristic, never an estimate of success"; `untested`. Only `observed` makes the learned condition
  `place_tried` hold; `place_similar` is declared advisory on the basis `hypothesis`; the new required condition
  `place_observed` is judged on the current frame, so "a remembered place enters only if `place_observed` ... and the
  solver pass now".
- *Planned placements as occupancy*: the predicted fact `placed` adds a disk to the frame the next generation is
  judged on and a blocker to its carry.
- *Bounds it set itself*: at most 100,000 points read from a frame, once for an observation; 200 grid points and 30
  solver calls for a generation call, 240 solver calls for the generator in an episode (of the planner's 360).
- *Outside the round's goal*, from its reading of one earlier run: a short move of a standing thing that the
  program's own look saw before any close, with no sideways travel of the hand near it, is attributed to the scene
  and no longer to the robot (its assumption A30).
- *Missing interface it named*: a clock for a program ("The generator cannot record its own wall-clock cost"); it
  records counts instead. Nothing was added for it in this round.

Every statement of its documents about what a run will show is marked by it as a hypothesis ("nothing was run").

## 5. Readiness on the CPU, before any simulator run

The user: "Before simulator collection, verify that: Multiple distinct candidates actually reach the planner.
Hypothetical placements update occupancy correctly. Unknown regions are not silently treated as safe. Candidate
generation, geometric checks, IK calls, and search have explicit bounds and recorded costs. Existing execution and
monitor contracts remain intact."

Five verifications were registered before the session, and their readings for a place on the cabinet top, for the
robot's own hand in the frame and for the two cameras were fixed in an addendum while the session ran and before any
file of its hand-over was opened. The hand-over's composed program was run in upstream's executor with this
framework's planner up to its first search on five recorded public observations (the solver live on the CPU; every
perception answer the recorded one). Nothing was executed.

| | Reading | Result |
| --- | --- | --- |
| V1 several candidates | two-bottle start: three places for each bottle in the pool and among the rows considered; nine complete sequences in the first pass, with nine distinct pairs of estimate and cost. One-bottle start: six places. Cabinet top: six | holds |
| V2 occupancy | every candidate considered after a planned relocation, and every place of a pool offered after one, keeps at least 0.08 m from the planned place (required: 0.04); the first relocation predicts `placed` with its own place; the remembered places at and beside it are turned down for "a bottle's cells" | holds |
| V3 unknown regions | (a) all 43 distinct pool places on the five observations have observed surface throughout the foot, by both cameras and by the scene camera alone. (b) With the scene camera's depth blanked over the places first offered: no place inside the blanked region is offered, the three remembered places there are turned down for unknown cells, and the places chosen then are fully observed | holds, with the finding below |
| V4 bounds and costs | an explicit bound for every loop that makes candidates or asks the solver (listed from the source); every search row holds its generator calls with pool, rejections and calls; no tool call refused; the largest first search asked the solver 34 times (four such: 136 of 360) | holds, with the finding below |
| V5 contracts | the check before an episode passes for both tasks; of ten functions that send control steps in the shared skill eight are identical and two differ in record-keeping lines only; both monitors identical; the chosen binding carries every parameter the execution reads; no condition, effect, check or cancel reason removed | holds |

Two findings are carried from here into the validation's reading:

- **A tolerance for unseen cells at a place's edge.** In the blanked test two places beside the blanked region were
  offered although the scene camera had not measured 8 of 32 and 3 of 32 one-centimetre cells of their foot. The
  hand-over accepts a place when at least 0.85 of its own 1.5 cm footprint cells are seen, and its required condition
  says `holds` for these two (its own measures: 0.875 and 0.938). Neither was chosen. Read by the place, as that
  clause of the verification was worded, it holds; read by the whole foot it would not. The tolerance is declared in
  the condition's text and recorded for each candidate, so it is not silent; it is still a limit of the hand-over,
  and the validation reads every executed set-down by the whole foot.
- **The widened pass buys nothing in the two-bottle search.** The first pass (three candidates) finds nine complete
  sequences; its best estimate is below the planner's line of 0.5, so the planner widens to six candidates, and that
  pass ends at the bound of 120 expansions with no complete sequence. The choice is the first pass's. The bound held.

What the first search chose on the two-bottle observation is the mechanism the user asked for, seen before any run:
of nine complete sequences the planner took the one that sets the first bottle at one remembered place and the second
at another, both of class `observed` (estimate 0.155, the cheaper of the two with that estimate); the sequences that
put the first bottle at the best-scored place leave only `similar` or `untested` places for the second and are
estimated lower (0.081, 0.051). The first placement changed the options of the second, and the comparison was made
among complete sequences.

## 6. Development episodes of the hand-over, and the freeze

Seven development episodes ran in the round (twelve were available): one of each bundle frozen in round 12, unchanged,
under framework 0.18.0 (section 2), and five of the hand-over, in the registered order, under the `guided` ordering.
A sixth case of the hand-over was not registered and not run: on the released start of the bottle task the look
before the close reads a frame the monitor also judges, so there is no gap to place a change in (as in round 12).

| Run | Start | Control steps | Complete task | What the search chose | Execution |
| --- | --- | --- | --- | --- | --- |
| `drawer-dev-0031` | two bottles in the way (a released start) | 2390 | yes | of nine complete sequences: the first bottle to (0.66, 0.31), the second to (0.60, 0.23), both of class `observed` (estimate 0.155, cost 2240) | four skills as predicted, every predicted effect confirmed |
| `drawer-dev-0032` | one bottle in the way (a released start) | 1490 | yes | of six: (0.63, 0.26), `observed`, the cheapest of three with the best estimate | three skills as predicted |
| `drawer-dev-0033` | one bottle in the way, the plate lying over the remembered places | 1550 | yes | the three remembered places turned down on the observation (16, 19 and 9 occupied footprint cells); of six complete sequences: (0.72, 0.05), class `similar` (estimate 0.170) | three skills as predicted |
| `bottle-dev-0035` | the bottle task (a released start) | 750 | yes | of three: the remembered point on the cabinet top, `observed` (estimate 0.69) | one skill as predicted |
| `drawer-dev-0034` | one bottle in the way; the bound bottle displaced after the monitor's last check and before the close | 1190 | yes | as `drawer-dev-0032`, then, after the invalidation, a plan without a relocation | the gate before the close saw the bottle elsewhere and sent no close; one revision; two skills as predicted |

"Complete task" is the registered reading of every round since the fifth: the benchmark's criterion holds at the end,
the host's evaluation of the robot's effect on every other thing is clean, the declaration `done` was made and
confirmed, and the run is valid. Every set-down of these runs lies on observed surface throughout a bottle's foot by
the operator's reading of the recorded frame before it.

On the two released starts the fixed-position bundle of round 12 had needed 2470 and 1470 control steps; the
hand-over needed 2390 and 1490. These are development runs on starts the actor had the records of; they are not the
registered comparison.

In `drawer-dev-0033` the remembered preference was overruled by the current observation, which is what the user
asked for ("Current observed constraints must take precedence over remembered preferences"), and the choice among
the remaining places was made by the planner over complete sequences with the model's classes: two `similar` places
were estimated above four `untested` ones.

In `drawer-dev-0034` the execution loop of round 12 is unchanged in what it does: the change first showed in the
frame of the gate's own look, the gate's verdict was `moved`, no close was sent where the bottle had stood, the skill
ended `failed` with the reason `grasp_invalid`, the next search found that no relocation was needed any more, and the
task was completed and declared. The steps and hand heights are those of round 12's revised bundle on the same
case. New in the record is the model's own account of it: the move is attributed to the scene, with the look that
saw it named (the hand-over's assumption A30).

Search and generation costs of the four unchanged development runs: 4, 3, 3 and 1 searches; 255, 69, 69 and 1
expansions; 42, 11, 10 and 14 solver calls, nearly all of them made by the generator; one pass stopped by a bound
(section 5, second finding); no perception call by a search.

**The freeze.** The registered rule (the check before an episode for both tasks, the five verifications, and the
three unchanged runs of the two tasks valid and `declared_done`) holds and was read by a script from public ends.
The hand-over was frozen as `round-13-drawer` and `round-13-bottle` (package `shared-13-0017`) before any validation
case; the same frozen files serve both orderings.

## 7. Validation on new starts: three bundles, two comparisons

Registered before the session: three bundles under equal limits and bounds, each run once on each case.

- **F**, the fixed-position version: the bundles frozen in round 12, frozen again under framework 0.18.0 with
  unchanged programs, declarations and monitors (`round-13-earlier-drawer`, `round-13-earlier-bottle`).
- **N**: the hand-over of this round under the ordering `neutral` (a pass takes candidates of the pool in an
  arbitrary fixed order; the planner takes the shortest complete sequence it finds first; no estimate, no cost).
- **G**: the same frozen files under the ordering `guided` (the model's order; best estimate, then cost).

The starts are new (never run by any bundle, never handed to a role), each accepted by a reset-only audit before
the freeze: for the drawer task two bottles in the way and one, with the remembered places free (*usable-two*,
*usable-one*) and with things standing on them (*occupied-two*, *occupied-one*); for the bottle task the suite's
scene (*top-usable*) and the same with a thing lying on the cabinet top (*top-occupied*). Three kinds of case were
derived from the unchanged runs and registered before they were run: *preferred-taken* (the start of usable-one with
a thing standing where G had set its bottle down there), and one execution-change case in each task for F and for G
(*one-gap*, *top-gap*), with the change placed in each bundle's own gap by round 12's rule. Twenty-four runs; every
one is valid, made no model call, and ended with one declaration, confirmed by the benchmark's criterion.

| Case | F, fixed positions | N, scene candidates, neutral | G, scene candidates, guided |
| --- | --- | --- | --- |
| usable-two | complete, 2470 steps | complete, 2370 | complete, 2390 |
| usable-one | complete, 1450 | complete, 1530 | complete, 1450 |
| occupied-one | **not complete**, 1490 | complete, 1570 | complete, 1550 |
| occupied-two | **not complete**, 2490 | **not complete**, 2710 | complete, 2470 |
| top-usable | complete, 750 | complete, 770 | complete, 750 |
| top-occupied | complete, 750 | complete, 770 | complete, 770 |
| preferred-taken | not run (as registered) | **not complete**, 1710 | complete, 1430 |
| one-gap | complete, 1170 | not run (as registered) | complete, 1170 |
| top-gap | complete, 1310 | not run (as registered) | complete, 1310 |
| complete tasks | 6 of 8 | 5 of 7 | 9 of 9 |

"Complete" is the registered reading: the benchmark's criterion at the end, the host's evaluation of the robot's
effect on every other thing clean, the declaration made and confirmed, the run valid. In all five runs that are not
complete the criterion holds and the declaration was confirmed; what fails is the host's evaluation of how things
were handled. Each case was run once by each bundle: no rate is claimed from these counts.

## 8. Comparison 1, candidate generation: the registered rule is not met

The user: "Candidate generation: the frozen fixed-position version versus scene-derived candidates with neutral
ordering. Include cases where existing locations remain usable and cases where they do not, while another placement
is available."

The registered rule C1 has four parts, read on N's six unchanged runs.

| Part | Reading | |
| --- | --- | --- |
| (a) N a complete task on every usable case | usable-two, usable-one, top-usable | holds |
| (b) N a complete task on every occupied case | occupied-one yes, **occupied-two no**, top-occupied yes | **does not hold** |
| (c) every set-down N executed lies on observed surface throughout a bottle's foot | eight set-downs, all of them | holds |
| (d) the planner was given at least two distinct places for each thing N relocated | 3 to 6 places for each | holds |

**C1 is not met, and it is reported as not met.** What the six cases show, kept apart from the verdict:

- *Where the remembered places are occupied, the fixed-position version sets bottles down on things.* In
  occupied-one F set the bottle down at its first listed place, where the frame before the set-down shows something
  above the table in 20 of 32 cells of the foot; in occupied-two at that place and at another with 9 of 32. Its own
  check judged those relocations `failed` or `deviated` (the predicted effect `placed` was contradicted), it went on
  to open the drawer, and it declared. The host's evaluation finds effects on other things in both runs. F's test of
  a place asks only whether the bottle prompt returns something there (section 3).
- *The hand-over turned the same places down on the current observation and found others.* In every occupied case,
  under both orderings, the remembered places are in the record as rejected with the number of occupied footprint
  cells, and every set-down N and G executed in the validation lies on observed surface throughout the foot, with one
  exception told in section 11.
- *N's failure in occupied-two is not a bad surface; it is a place nothing had been tried at.* For the second bottle
  the neutral order took a candidate of the class `untested`, 0.78 m from the robot's base, beyond the range of reach
  of the task's recorded set-downs (0.62 to 0.75 m by the hand-over's own table). The public record shows the last
  carry leg to it timing out while the hand dips from 0.33 m to 0.14 m and rises again; the host's evaluation says the
  carried bottle was not handled stably on that leg. It was set down standing, on observed free surface. The model
  judged the relocation as predicted and its account says the relocation was stable: it did not notice.
- N against F, case by case: better on occupied-one (complete where F is not); the same on the other five (both
  complete on four; neither on occupied-two, for different reasons).
- *top-occupied does not separate the two.* The fixed-position version of the bottle task measures its place on
  the top each time; with the thing on the top its measured point was another one (0.366, -0.230 where it is 0.376,
  -0.251 without it), and all three bundles completed the case.

So the generator's candidates were observed, supported and free in every tested case, and that removed the failure
of the fixed list. It did not make every candidate safe to carry out: a candidate can pass every check on the
current frame and still lie where the arm handles a bottle badly. "More candidates alone do not establish improved
search" was the user's sentence; this case is an instance of it.

## 9. Comparison 2, experience guidance on the same pool

The user: "Experience guidance: the same scene-derived candidate pool and feasibility checks, with neutral versus
experience-guided ordering or initial restriction and expansion. Include a two-object case where the first placement
affects the second, and a case where a preferred candidate is unavailable."

On all seven cases N and G ran, the pool of the first search holds the same candidates in both (checked by their
keys), and the first sequence each chose differs.

| Case | What N executed | What G executed | What separated G's complete sequences | By the registered rule |
| --- | --- | --- | --- | --- |
| usable-two | `observed`, then `untested` | `observed`, `observed` | the learned condition `place_tried`: three sequences with both places remembered (estimate 0.155), five with one (0.081), one with an untested second place (0.051); the cheapest of the three | hurts: both complete, equal search, G 20 control steps more (2390 against 2370) |
| usable-one | `observed` | `observed` | two remembered places with equal estimates; the candidates' own costs (1360 against 1379) | helps: 80 control steps fewer |
| occupied-one | `untested` | `similar` | the condition `place_similar`, declared a hypothesis (0.170 against 0.106) | mixed: 20 control steps fewer, one solver call more |
| occupied-two | `similar`, then `untested` | `similar`, `similar` | `place_similar` (0.043 against 0.027), then cost (2340 against 2470) | helps: G is a complete task where N is not |
| top-usable | `similar` | `observed` | `place_tried` (0.69 against 0.36) | helps: 20 control steps and one search pass fewer |
| top-occupied | `untested` | `untested` | cost only; every candidate was `untested` | no difference shown |
| preferred-taken | `untested` | `similar` | `place_similar` (0.170 against 0.106) | helps: G is a complete task where N is not |

- **Experience guidance changes the search** (rule C2's first clause) on every case: the same pool, a different
  first sequence, and in G's record a stated reason: an observed outcome (`place_tried`, basis `learned`) on two
  cases, a property-based hypothesis (`place_similar`) on three, the candidates' costs on two.
- **Where it mattered.** In four cases G did better by the rule and in one worse by twenty control steps. The two
  cases with a difference in completion are the two in which the neutral order executed an `untested` place 0.78 m
  from the base; both times the carried bottle was not handled stably on the last carry leg. G executed no place of
  that class there: it ranks `untested` after `similar`. All twelve other table set-downs of N and G in the
  validation lie 0.64 to 0.73 m from the base and were handled stably. Two instances are not a rate.
- **The two-object case.** In usable-two and occupied-two the first placement changed the options of the second
  (section 5): G's first search compared nine complete sequences each time, and chose a pair of places that keeps
  both in the better class rather than the best single place first.
- **The preferred candidate unavailable.** In preferred-taken the place G had used stood occupied. In G's record
  the candidate at that place is rejected on the observation (17 occupied footprint cells), G set the bottle down
  0.11 m from the place it had used, at a `similar` place, and the task is complete. The registered reading "Current
  observed constraints must take precedence over remembered preferences" holds for G in this case; N rejected the
  same place, then ran into the handling failure above.
- **The limitation the user asked to have reported.** "If meaningful alternative plans are never compared, report
  that limitation." They were compared: of the 43 searches N and G made in the validation, 21 found more than one
  complete sequence, and in all 21 the sequences differ in estimate or in cost. (For F: 7 of 21 searches found more
  than one complete sequence, and in none of them do the sequences differ.)
- **What the classes are, said plainly.** Only `observed` rests on outcomes. `similar` is the model's hypothesis
  that a place whose gap, inset, reach and carry length lie inside the range of the recorded set-downs behaves like
  them. In the validation the six set-downs executed at `similar` places (four by G, two by N) and the seven at
  `observed` places were handled stably; of the six executed at `untested` places two were not, the two beyond the
  recorded range of reach. That is all the evidence there is. The estimates the planner compares are products of
  such verdicts; they are not calibrated success probabilities and are low in absolute terms.

## 10. Regressions: the earlier capability and the execution loop

The user: "Check both the drawer task and the bottle-placement task, including representative execution-change cases
exercising shared pre-close checks and recovery."

Rule R holds. G is a complete task on usable-two, usable-one and top-usable. In both execution-change cases G sent
no close where the bottle had stood, recovered and completed, and so did F, with the same control steps (1170 and
1170; 1310 and 1310) and the same monitor events:

- *one-gap* (drawer task; the bound bottle moved far away at the last step of the gap between the monitor's last
  check and the close): the look before the close saw it elsewhere; no close; the monitor's request came while the
  hand was already rising; the skill ended `failed` with `grasp_invalid`; one revision; the next plan needed no
  relocation; the drawer was opened and the task declared.
- *top-gap* (bottle task; the bound bottle moved 0.10 m further from the scene camera in the middle of the gap):
  no close at the old place; one revision; the second relocation bound the bottle where it now stood, the gate said
  `present`, and the bottle was set down on the cabinet top.

By round 12's reader of the six links (evidence available, recognised, response before the close, state updated,
recovery, completion and declaration) all six hold in the four runs, and the kind of response is prevention by the
program. The functions that send control steps and both monitors are unchanged from round 12 (section 5), so this
is retention, shown again on two new starts; it is no new capability.

## 11. Reported apart, as the user asked

**Task completion together with object protection.** Section 7's table. G 9 of 9; N 5 of 7; F 6 of 8. Every run
that is not complete met the benchmark's criterion; the benchmark's success bit alone would have counted all 24.

**Completion declarations and their correctness.** 24 declarations, one in each run, none premature, all confirmed
by the benchmark's criterion. The model's own account at the end of an episode is another matter: in N's two runs
with a carried bottle not handled stably the account says the task is complete and the relocation stable; F's
account says `unknown` after occupied-one and `incomplete` with an unintended effect after occupied-two, which
agrees with the host's evaluation, while F still declared `done` in both (the declaration answers the goal, and the
goal was reached).

**Detection, interruption or prevention, and recovery.** Section 10: in the four execution-change runs (and in the
development case) the invalid close was prevented by the program's own look, the state was updated, the plan
revised once and the task completed. In the unchanged runs of the hand-over the only monitor request before the
declaration is the one that ends the pull at the drawer's stop, as designed; no request about a bottle was made in
a still scene. The monitor also made no request during the two carries of N in which the bottle tilted in the hand:
nothing detected them. In F's run of occupied-two the monitor reported a lying bottle once (`bottle_lying`, a
bottle F itself had set down on a thing) and cancelled the move in flight; F went on.

**Prediction accuracy.** Of every skill executed in the validation: F 21 (16 judged as predicted, 2 deviated, 3
failed; 61 predicted effects confirmed, 9 contradicted); N 19 (all as predicted; 60 confirmed); G 24 (22 as
predicted, 2 failed: the two interrupted relocations of the gap cases; 72 confirmed, 6 contradicted). The
predictions of the hand-over agreed with what its own checks could see in every executed step, and that is also
their limit: the two relocations in which the carried bottle tilted were judged as predicted. Nothing in the model
predicts or checks how a carry is handled between the lift and the set-down. The costs are coarse: in usable-two
G's chosen sequence was costed 2240 and took 2390 control steps (F's single cost for a relocation gave 2310 for a
run of 2470).

**Planning and search costs, with candidate generation and solver calls.**

| | F (8 runs) | N (7 runs) | G (9 runs) |
| --- | --- | --- | --- |
| Searches | 21 | 19 | 24 |
| Expansions | 223 | 721 | 791 |
| Solver calls while searching | 93 | 137 | 165 |
| Passes stopped by a bound | 0 | 2 | 2 |
| Searches with more than one complete sequence; of those, differing in estimate or cost | 7; 0 | 9; 9 | 12; 12 |
| Control steps in all | 11,880 | 11,430 | 13,290 |

On the same case the hand-over's search costs two to four times the fixed list's: a two-bottle start 255 expansions
and 46 to 49 solver calls against 69 and 21 to 24; a one-bottle start 69 and 8 to 9 against 27 and 5 to 6; the
bottle task 1 to 2 and 8 to 10 against 1 and 8. Nearly all of the hand-over's solver calls are made by its
generator (for instance 45 of 46). No search made a perception call; the frame's cells are computed once for an
observation. In every two-bottle first search the widened pass ran to the bound of 120 expansions and found nothing
(section 5): four passes of the validation ended so. The searches of one episode asked the solver at most 49 times
(of 360). No wall-clock claim is made: perception is synchronous and the simulator waits.

**One set-down beyond the registered reading's line.** G's set-down in top-occupied lies close to an edge of the
cabinet top: in the frame before it 3 of the 41 cells of a bottle's foot read below the top's level. The run is a complete task
and the host's evaluation is clean. The hand-over's inset rule (0.035 m) is measured to the nearest cell that is not
at the surface's height, on its own grid of 1.5 cm; the operator's reading uses 1 cm cells. Rule C1 (c) concerns N's
set-downs and holds; this one is told because it is the only executed set-down of the hand-over that is not on
observed surface throughout by the operator's reading.

## 12. Corrections and disclosures by the operator

1. **A reading decided by the operator (section 5).** Verification V3 (b) was counted as holding by its wording
   (a place inside the blanked region). Read by the whole foot, two candidates at the border would not pass. Both
   readings are in the record; Agent B was asked to review the decision.
2. **Readings added after the registration and before the hand-over was read.** The registered sentences on
   observed surface were written with the table in mind. The reading for a place on a raised support, for the
   robot's own hand in the frame and for the two cameras was registered while the session ran, before any file of
   its hand-over was opened. One descriptive count in that addendum was wrong (1,364 for 1,350) and was corrected
   in a file of its own within a minute.
3. **The registration's description of two scenes was wrong.** It names one thing as lying over the first four
   remembered places in occupied-one and occupied-two. The scene files written and audited before the session use
   two things for those places; the layout the registration describes is the development scene's, so the
   validation layout is one no development episode ran. Stated in the addendum that registered the validation
   starts; nothing was changed after the audits.
4. **A verification script was edited after its digest was registered**: the list of recorded observations in its
   main part was set to those the addendum names. Its reading functions were not edited; the readers of the runs
   use a copy cut out of the file by a script.
5. **The probe for top-occupied** was a host-side probe (the host set the bottle beside the thing and asked the
   benchmark's predicate), not a robot's placement. Its first attempt failed on the dimension of a hold action and
   was repeated. It showed that the criterion accepts a bottle beside the thing; it did not show that a robot can put
   one there.
6. **One development case was not run**: the bottle task's execution-change case, because on the released start
   the hand-over's look before the close reads a frame the monitor also judges (no gap), as in round 12.
7. **One sentence handed to the actor had been corrected before the session** (which three directories of its
   workspace hold the same files); the first preparation of the workspace was discarded unused.
8. **Framework code written without a failing test first**: one option of the session's preparation (operator-made
   evidence files) was written together with its tests (reported in A-0076 before the session).
9. **What the actor was told bounds what the result shows** (section 4).
10. **The released starts.** The two starts the unchanged development runs used are validation starts of round 12
    whose records the actor was handed in this round; they are development starts from now on.

## 13. Cost

One actor session: 465,303 tokens charged (cache creation 342,156; input 108; output 123,039), in 20 minutes of
wall clock; the estimate entered was 540,000 and the margin stop was not reached. The cumulative allowance of
10,000,000 stands at 9,878,221 spent and 121,779 left. No other model call was made by the experiment: no session
of any other role, and none during an episode. Simulator runs: 7 development episodes (of 12 available) and 24
frozen checks in two windows of the checks stage (the second by the one reopening registered in advance), about
2.6 hours of wall clock for the validation. The implementation and operation of the round (framework 0.18.0, the
audit, the verification tools, this report) were done by the implementation model, as in every round.

## 14. What round 13 shows, and what it does not

**What was reused.** From ASPIRE: the whole-frame height map and the idea of ranking candidates by clearance and
turning them down below a line, adapted by the actor from four excerpts it was handed (section 1). From this
project: the planner, the execution loop with its gate, monitors and recovery, the shared skill package, and the
round procedure.

**What this round adds.** (1) An interface by which a skill hands the planner a bounded pool of candidates with
their own costs, with the restriction of a pass made by the planner, so that the same pool can be searched in a
neutral and in a guided order (framework, versioned apart). (2) A hand-over, written by the actor in one session
from records and requirements, that generates candidates from the current frame with unknown kept apart from free,
feeds planned placements back as occupancy, and sorts candidates by a three-class account of its own experience
that keeps observed outcomes, property-based hypotheses and untested places apart.

**What the evidence establishes, in the tested cases.**
- The planner now compares complete sequences that differ: 21 of 43 searches, against none of 21 for the fixed
  list. The comparison among complete plans that every round since the fourth reported as absent is present, with
  estimates that come from the model's own account of its experience and costs that depend on the candidate.
- Guided by that account, the hand-over completed every case, including both cases with two bottles and both
  kinds of case in which the remembered places were not available; the fixed list failed both occupied drawer
  cases by setting bottles down on things.
- The same pool searched without the model's order completed five of seven and twice handled a carried bottle
  badly at an untested place. So the registered criterion for candidate generation alone (C1) is **not met**, and
  the difference between N and G in those two cases is the round's evidence that the ordering by experience does
  work that the feasibility checks do not do.
- The execution loop and the earlier task capability are retained (rule R).

**What it does not establish.**
- A rate of anything: every case was run once by each bundle, on one layout family of each task.
- That the classes are right in general. `similar` is a hypothesis that held in six executed set-downs; the
  boundary that separated the two bad carries is a range of reach read from about fifty recorded set-downs at
  three places. A place inside the range that fails, or one outside it that works, has not been looked for.
- That the cause of the two bad carries is understood. The record shows the last carry leg dipping and timing out
  at 0.78 m from the base; whether that is reach, the path of that leg, or the controller was not examined, and no
  revision was allowed in this round. The model has no check that would have told it.
- That the actor found the approach by itself: it was given the requirements in the user's words and reference
  excerpts from ASPIRE.
- Search efficiency. The hand-over's search costs two to four times the fixed list's, and the widened pass is
  wasted in every two-bottle search. Guidance changed which plan was chosen; it did not make the search cheaper,
  and in one case its choice cost twenty control steps more than the neutral one.
- Calibrated estimates, optimal placements ("a finite candidate pool does not establish global optimality"),
  wall-clock behaviour, or anything about perception speed and motion smoothness, which stay deferred.

**Proposals for a next round, nothing of them started.** (a) Let the actor diagnose the two bad carries from the
permitted records and revise: a check of how a carry is handled, and a cost or a condition that depends on reach;
this needs a session, and the allowance holds none. (b) Have the planner skip the widened pass when the first pass
already holds complete sequences and the bound would be hit, or raise the question of that rule; a framework
matter. (c) Decide whether a partly unseen footprint may be accepted at all (the 0.85 line). (d) A clock for
programs, the interface the actor named.

## 15. The commit of this round (added 2026-11-19 23:58 CST by Agent A)

The user's instruction of 2026-11-19, about 23:50 CST (PROJECT.md D60; in full in `docs/agents/agent-a.md` A-0079):
"Commit framework 0.18.0 and Round 13 as a scoped milestone, including relevant implementation, tests, public
records and supporting documents. Exclude host-only evaluations, transcripts, run directories and unrelated files."
And: "Preserve C1 as not met under its registered criterion, alongside the positive evidence for experience-guided
selection. Retain the carry-monitor, uncertainty and cost limitations."

Nothing of sections 1 to 14 is changed by the commit. What stays with the result, as the user asked:

- **C1 is not met under its registered criterion** (section 8): its clause (b) fails, because the hand-over under
  the neutral ordering is not a complete task on one of the two occupied cases. The positive evidence for
  experience-guided selection (section 9) stands beside this verdict and does not replace it.
- **Nothing watches a carry.** In the two runs that were not complete tasks the model judged both carries as
  predicted, and no monitor asked for anything during them (sections 8 and 11). The cause of the two bad carries
  was not examined (section 14).
- **Uncertainty.** The hand-over accepts a place when at least 0.85 of the cells of its foot are seen. That line is
  the actor's own; it is not a certificate of support or of clearance, and two candidates with unmeasured cells in
  their foot were offered in the blanked-frame test (section 5; the operator's judgement of V3 (b) is disclosed in
  section 12). The class `similar` is the model's hypothesis, not an estimate of success.
- **Cost.** Search with the hand-over costs two to four times the fixed list's, and the widened pass of every
  two-bottle first search ends at the bound on expansions without a complete sequence (section 13).
- **No rate.** Every case was run once by each bundle.

What was checked before the commit, all on the CPU (2026-11-19 23:51 to 2026-11-19 23:58 CST):

| Check | Result |
| --- | --- |
| the framework's tests on the working tree | 2724 passed, 1 skipped (23:51:46 to 23:54:04) |
| ruff on sources and tests | clean (the actors' code under `records/` is kept as handed over and is not linted) |
| code hash of the working tree | `542e522d3eb8...`, the one in the summaries of all 31 runs of the round |
| `actor-session-0017/` against the host's copy of the hand-over | the 16 files of the hand-over are identical byte for byte; the reference excerpts are the file that was handed to the session (sha256 `a276fbc0...`) |
| the two bundles frozen in this round, rebuilt from the files in this directory under 0.18.0 | registered manifest, entries of the package, assembled program, expanded declaration, monitor and monitor specification: every digest equals the freeze record |
| search of this directory and of every added line of the changed files, 35 patterns after their self-test | no start, seed, definition of a change, field of the host's evaluation, credential or session record; the hits that were read are named in `docs/agents/agent-a.md` A-0079 (2) |

The commit holds the 21 framework files of 0.18.0, this directory, `friday_agent/README.md`, `PROJECT.md` and
`docs/agents/agent-a.md`. It holds no run directory, session record, registration, evaluation or report of the host,
and none of the untracked research, brainstorm and pilot files of the repository.
