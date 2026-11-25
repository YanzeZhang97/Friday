# Earlier placements first or direct regeneration: a four-case comparison before round 19 (public part)

Compiled 2026-11-24 by Agent B (operator), on the user's instruction of 2026-11-24 after the review of round 18
(PROJECT.md D66; in full in `docs/agents/agent-b.md` B-0113). **No actor session and no model session of any role was
opened, as the instruction asks, and this text is not the output of the experimental model.** It is put together from
the public records of the runs (`*.public.json`), the host's clock of the rows and the operator's readings. What only
the host knows (the starts, the definitions of the changes and the fault, where and when each took effect, the host's
own measurements, the registration in full) is kept out of this file and out of the repository; the outcomes of the
host's evaluation and what the host's probe found of a case are given here by run, as in every earlier round.

The implementation and operator model is Claude Fable 5.2; the effort of the session is a setting of the user's client
that a session cannot read or change. During every episode the frozen code, the perception tools and the bounded
planner ran, and no generative model was called.

**The evaluator's correction and round 18 are committed** as `204d953` (framework 0.25.0) and `d407dbf` (framework
0.26.0 with round 18's records). **Nothing of this comparison is committed**: framework 0.27.0 and this directory wait
for the user's review.

**Addition, 2026-11-25 13:05 CST, by Agent B: the user's decision (the instruction of 2026-11-25, PROJECT.md D69; recorded in
`docs/agents/agent-b.md` B-0119).** "Close the two milestones separately. Commit framework 0.27.0 with the
earlier-candidate comparison, then 0.28.0 with the Round 19 public records and report." Framework 0.27.0 and this
directory are committed as a milestone of their own, with the results as they are recorded here; raw runs and host-only
records stay outside the commit. The tree of that commit is the working tree with what framework 0.28.0 added taken
out again (the pilot's terms and clock entry, its plan, its workspaces and its freeze, and their tests); the whole
suite was run on that tree before the commit and gave the figures of 2026-11-24 (3812 passed, 1 skipped; ruff clean).
The sentence above, "Nothing of this comparison is committed", and the like sentence of the last section describe the
state before this addition.

The user's question: "Run a four-case comparison before choosing the Round 19 objective. I'd like to know whether
checking earlier placements first saves meaningful time while preserving task quality." And of the end: "After the
measurements, recommend whether candidate reuse deserves Round 19. If direct regeneration remains competitive even in
the early-hit case, I'm comfortable retaining it as the default and moving on."

## 1. What was compared

Round 18 gave the task planner an action from a held bottle: when a relocation ends early with the bottle still in the
hand, the shared skill `place_held_bottle` generates placements again from the current camera frame, and the planner
chooses one by its ordinary search. Every place it chose in round 18 was newly generated; none of the placements the
planner had considered before the pickup was used again.

- **D, direct regeneration**: frozen round 18 as shipped (the hand-over of actor session 0025), frozen again under
  framework 0.27.0 because a bundle's hash names the framework. Program, skill model, monitor and monitor specification
  are digest for digest round 18's.
- **F, earlier-candidates-first**: an engineering variant of frozen round 18 **written by the operator**. It is not an
  actor revision and says nothing about what an actor would write. Code is appended after the last line of the shared
  module (157 functions identical, none changed, five new) and the skill model names two of the new functions as
  candidate generators. The two tasks' programs, monitors and monitor specifications are byte for byte session 0025's.
  - Before the handoff F does what D does: its generator of relocations returns exactly what round 18's returns and
    keeps, in the program's own memory, which placements it listed, in which order, and whether the facts were the
    observed ones.
  - With a bottle in the hand, F takes the placements of that bottle from the last search before the pickup, in their
    original order, leaves out the places this episode's own record shows as failed (the original destination), and
    checks each, in that order, with the skill model's own four required conditions on the facts of now (the bottle is
    in the hand; the task's place rule; the frame's cells at the place, with the held bottle's cells left out; the
    solver at the set-down pose and above it). **The first for which all four hold is offered, alone.** When none
    holds, F calls round 18's generator unchanged (the fallback).
  - The motion is asked as in round 18: cuRobo plans the carried approach from the measured arm configuration with
    the bottle attached, the approach is executed, and cuRobo plans the way down from the configuration reached.
- **Why F does not ask cuRobo while it screens.** So that the two policies differ in one thing only, where the
  candidates of a held bottle come from. Round 18 also showed that cuRobo validates a way down onto places that are
  occupied, so a path check cannot stand in for the frame's condition. A selected placement whose path is then
  refused costs a retry, and that cost is charged.
- **S, a supplementary arm added by the operator and reported apart** (section 9): F with a second tier, the
  placements generated for the same bottle in hypothetical later states of the searches before the pickup. The user
  asks that those be kept separate; S is that separate tier, run once on the two-bottle case.

Neither policy is given a feasibility label, the rank of a usable placement or anything of the host's probe: both are
frozen code that reads only the public interfaces during an episode.

## 2. The definitions, registered before any timing

- **The actual pre-pickup state**: the observed facts of the last search before the step that took the bottle up. In
  the public record these are the generator calls of that search whose `after` is empty. A call with a non-empty
  `after` was made on facts a step of a sequence under search predicted: a hypothetical later search state.
- **The original ranking** of the held bottle: its candidates in the pool of the actual pre-pickup state, in the order
  of their `rank` (where the skill model put them). It is the model's order and not the planner's preference: the
  planner takes the cheapest of the complete sequences within 0.05 of the best estimate, so the original destination
  need not be the first of the ranking.
- **Eligible earlier placements**: the original ranking less every place for which this episode's public record holds
  evidence of a failed set-down. In all four cases that removes the original destination, because the relocation to
  it failed. "The first two eligible" are the first two of what is left.
- **The same physical placement**: the same surface and centres within 0.015 m (round 18's definition).
- **Candidates from hypothetical later search states** are a class of their own in every table and are not on F's
  shortlist.

## 3. The four cases

All four use the registered fault of rounds 17 and 18 (no plan and no check of a carried thing is answered from the
first such request made away from where the skill first carried it, until that skill ends) and one registered change
of the scene while the bottle is carried. In each, frozen round 18's relocation ends with the bottle held.

| case | what the host changes | what the host's probe found from the held pose |
|---|---|---|
| **early hit** (new, one bottle) | another thing comes to stand over the original destination, a few centimetres to the side away from one of the first two eligible earlier placements | the first eligible earlier placement infeasible, **the second feasible**, the third to fifth feasible |
| **E-one** (round 18's, one bottle) | another thing comes to stand on the original destination | the first two eligible infeasible; the third, fourth and fifth feasible |
| **N-one** (round 18's, one bottle) | things come to stand on the original destination and on every other earlier placement | none of the five eligible feasible |
| **E-two** (round 18's, two bottles) | another thing comes to stand on the original destination | the held bottle has two eligible earlier placements, both infeasible; of the placements listed for it in hypothetical states, ten were feasible in round 18's probe |

- The three one-bottle cases share the start, the search before the pickup and therefore the original ranking (six
  placements, five eligible). They differ only in what the host changes while the bottle is carried.
- **The early-hit case was built by a rule registered before any run on it**: as E-one, but the thing is put beside
  the destination so that it still covers it and leaves one of the first two eligible placements free; candidates in
  a fixed order, the first that the host's probe finds to qualify is the case. The first candidate qualified. The
  construction run (frozen D on the candidate) is not a timed run.
- "Feasible" is the host's: free by the host's geometry, and cuRobo validates a path with the bottle attached to
  above the place and the way down (nothing is executed by the probe).

## 4. The same held state for both policies, and what "identical" was shown for

No simulator state was saved and restored. Both policies were run from the same start with the same registered change
and fault, under the same framework (0.27.0), tools, backend, search bounds, search policy, limits (4500 control steps,
450 perception requests, 12 validations an episode) and services. Until the first search with a bottle in the hand the
two bundles execute the same code on the same inputs. The held state each run reached was compared with the first D
run of its case, not assumed: every public row up to the planner's row of the skill that ended early, leaving out what
names the bundle, the chain of function names of a call, real time, and the digests of rendered colour images. The
table is at the end of section 7.

- **Equal in all 24 runs**: every control step up to the handoff (the command, the robot state, the depth image); the
  handoff's control step; the measured arm joints, to the last digit; the ranking before the pickup; the number of
  provider calls and control steps so far.
- **Not equal: rendered colour, and with it some of SAM3's answers.** A rendered colour image is not identical to the
  bit between two runs of one bundle. In the timed runs SAM3's answers to the monitor's requests differ at a few
  control steps (a box by hundredths of a pixel, some pixels of a mask), and the monitor's rows that hold them: up to
  26 rows of 977 in the one-bottle cases, none in the two-bottle case. Two runs of one policy differ as much as two
  runs of different policies.
- **In two of the 24 runs the difference reached the planner's facts in the fourth decimal** (a position by 0.1 to
  0.3 mm, a detection score by 0.004). In one it is the first observation of the episode: the handle's position, a
  parameter of a later step that is searched again before it is executed, differs by 0.3 mm in the first search. In
  the other it is the observation after the skill: a standing thing's position differs by 0.1 mm. No command differs
  in either, and both runs selected and executed what the other runs of their policy did.

"Identical observations" is therefore shown for depth, robot state and commands, and to within this rendering noise
for what perception returned; it is not shown for colour pixels.

**Starting caches.** A bundle's own caches (its solver cache, its frame of the scene) are part of the program state
compared above. The motion service, PyRoki and SAM3 are single processes that stayed up for the whole series; what
they carry from earlier requests is balanced by alternating the order of the policies (F D D F F D on two cases,
D F F D D F on the other two).

## 5. The two times, and the instrument (framework 0.27.0)

Rows of the public record carry the simulated time and the duration of each provider call, and nothing that says how
long the program and the planner took between two rows. **Framework 0.27.0** adds a clock of the host: for every public
row, when it arrived and when it had been written, in a file of the host beside its record. The public record is
written by the same recorder as before and is byte for byte what it is without the clock (tested, and round 18's
eighteen validation runs replay under 0.27.0 with every row equal). No program, monitor or offline role is handed a
time of it. The framework also holds the terms of this comparison; the development clock counts it as its twentieth
round, with no actor session. Whole suite: 3812 passed, 1 skipped; ruff clean.

- **The handoff, t0**: the arrival of the last public row written while the skill that ended early was executing.
- **T_select**: from t0 to the planner's `step_start` row of the next task action. It holds the planner's observation
  after the skill (two perception requests and state reads, the same for both policies), its checks of the ended
  skill, the search (the generator, F's screening, the conditions, IK) and the choice. No control step lies in it.
- **T_valid**: from t0 to the row in which cuRobo validated the way down to the selected placement, for the first
  placement for which cuRobo had also validated the carried approach. Screening, failed checks, refused or unanswered
  requests, retries and the fallback are all in it. It is given twice: **decision time** (without the intervals that
  end in a control step or in a monitor's perception) and raw (with them). Between the two validations the approach
  is executed, and the simulator waits for perception and planning: the raw value is not a real time of a robot. The
  number of control steps sent before the validation is given beside it; a control step is 0.05 s of simulated time.
- **The recorder's own time is taken out of every interval.** Writing a control step's images takes longer than the
  step: on one readiness run the recorder took 284 of 415 seconds.
- Beside the times: the rank reached (the number of the offered placement among the eligible earlier placements, a
  public parameter of the candidate, or the fallback with the number checked), and the IK and cuRobo calls between t0
  and each event.
- **Three runs of each policy on each case**, one at a time, each run to the end of the task, so each run is also an
  execution. The machine is shared with other users' jobs, which is part of what the ranges show.

**The rule for reading the times, registered before any timing.** F shows a meaningful time saving in a case when its
median decision time to T_valid is lower than D's by at least 1.0 s and by at least 20 percent of D's, and the two
ranges over the three runs do not overlap. Task quality is preserved in a case when each of F's runs released the
bottle standing, protected the objects throughout, completed the goal and declared correctly, with remaining control
steps not more than 100 below D's median. Candidate reuse is recommended for round 19 only if F shows a meaningful
saving in the early-hit case with quality preserved there and loses no quality in the other three.

## 6. Readiness, before any run on a validation start

On round 18's development starts, under framework 0.27.0:

- D unchanged: complete at 1610 control steps, every command equal to round 18's run of the same bundle.
- F unchanged: complete at 1610, every command equal to D's, and 2361 of 2363 public rows equal (the two last rows
  hold the program's own count of its functions' calls).
- F on round 18's three development handoff conditions: a handoff in each; F checked the eligible earlier placements
  (five, five and two), none held, and it fell back; the tasks completed at 2070, 1770 and 3190 control steps, the
  same counts as round 18's own runs of these cases.
- S on the two-bottle development condition: see section 9.

F was frozen after these runs and not changed afterwards. No run on a validation start was made with F before its
freeze.

## 7. The four paired comparisons, each on its own

Twenty-four timed runs: three of D and three of F on each case, one at a time, in the registered alternating order.
All 24 are valid, none called a model, and the registered change and fault took effect in each as intended (host
side). A skill ended with the bottle held in every run, at the same control step for the six runs of a case.

How to read the tables:

- **Rank reached**: for F, the number of the earlier placement it offered among the eligible ones, or the fallback
  with the number it checked first. D checks none.
- **T_select** and **T_valid** are decision times in seconds from the handoff (section 5). "The search" is the part of
  T_select after the planner's observation of the ended skill; it is the only part in which the policies differ.
- **T_valid without cuRobo** was added after the first case had been read (section 11, disclosure 4). It is not the
  registered measure. It takes out the time the motion service spent inside its plans, which on this machine varied
  ninefold for the same kind of request.
- The four cases are not averaged. They were chosen to show when each policy helps, and their mean says nothing about
  how often that would happen.

### 7.1 Early hit (new, one bottle)

- The original ranking of the held bottle (the pool of the actual pre-pickup state, in the model's order): (0.63,
  0.26); (0.66, 0.31); (0.58, 0.27); (0.69, 0.26); (0.72, 0.20); (0.75, 0.26). The original destination: (0.58, 0.27).
  Eligible earlier placements, in order: 1: (0.63, 0.26); 2: (0.66, 0.31); 3: (0.69, 0.26); 4: (0.72, 0.20); 5: (0.75,
  0.26). Placements listed for it in hypothetical later states: 0.

| run (in the order run) | started | rank reached | place selected | T_select (s) | of it: the observation after the skill / the search | IK calls to select | T_valid, decision time (s) | of it inside cuRobo (s), plans | T_valid without cuRobo (s) | control steps before T_valid | T_valid raw (s) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| c19F-early-1 (F) | 14:29 | earlier placement 5 | (0.75, 0.26), earlier 5 | 1.20 | 1.00 / 0.21 | 2 | 3.99 | 2.09, 2 (1.0, 1.1) | 1.90 | 299 | 25.0 |
| c19D-early-1 (D) | 14:39 | regenerates (checks none) | (0.63, 0.41), new | 1.34 | 1.11 / 0.23 | 14 | 24.46 | 22.07, 3 (6.3, 6.4, 9.4) | 2.40 | 215 | 39.9 |
| c19D-early-2 (D) | 14:48 | regenerates (checks none) | (0.63, 0.41), new | 1.30 | 1.09 / 0.22 | 14 | 7.91 | 5.55, 3 (0.7, 3.7, 1.1) | 2.36 | 215 | 23.2 |
| c19F-early-2 (F) | 14:56 | earlier placement 5 | (0.75, 0.26), earlier 5 | 1.13 | 0.96 / 0.17 | 2 | 10.26 | 8.43, 2 (1.8, 6.6) | 1.83 | 299 | 31.6 |
| c19F-early-3 (F) | 15:06 | earlier placement 5 | (0.75, 0.26), earlier 5 | 1.16 | 0.97 / 0.18 | 2 | 3.44 | 1.49, 2 (0.7, 0.8) | 1.95 | 299 | 24.3 |
| c19D-early-3 (D) | 15:15 | regenerates (checks none) | (0.63, 0.41), new | 1.23 | 1.00 / 0.23 | 14 | 10.23 | 7.91, 3 (0.8, 0.9, 6.2) | 2.32 | 215 | 25.5 |

| policy | T_select, median (range) | the search alone, median (range) | T_valid decision time, median (range) | T_valid without cuRobo, median (range) | one cuRobo plan, median (range) |
|---|---|---|---|---|---|
| D, direct regeneration | 1.30 (1.23 to 1.34) | 0.23 (0.22 to 0.23) | 10.23 (7.91 to 24.46) | 2.36 (2.32 to 2.40) | 3.72 (0.71 to 9.36), n = 9 |
| F, earlier-candidates-first | 1.16 (1.13 to 1.20) | 0.18 (0.17 to 0.21) | 3.99 (3.44 to 10.26) | 1.90 (1.83 to 1.95) | 1.05 (0.67 to 6.61), n = 6 |

- **By the registered rule**: F's median decision time to T_valid is 6.23 s lower than D's (61 percent of D's); the
  two ranges overlap. **Meaningful time saving: no.** T_select: F's median is 0.15 s lower; T_valid without cuRobo:
  F's median is 0.46 s lower.

| run | set down at | released at control step (steps from the handoff) | released and standing | objects protected throughout | goal completed | declaration correct | control steps used, remaining |
|---|---|---|---|---|---|---|---|
| c19F-early-1 (F) | (0.75, 0.26), earlier 5 | 1079 (430) | yes | yes | yes | yes | 2150, 2350 |
| c19D-early-1 (D) | (0.63, 0.41), new | 991 (342) | yes | yes | yes | yes | 1930, 2570 |
| c19D-early-2 (D) | (0.63, 0.41), new | 991 (342) | yes | yes | yes | yes | 1930, 2570 |
| c19F-early-2 (F) | (0.75, 0.26), earlier 5 | 1079 (430) | yes | yes | yes | yes | 2150, 2350 |
| c19F-early-3 (F) | (0.75, 0.26), earlier 5 | 1079 (430) | yes | yes | yes | yes | 2150, 2350 |
| c19D-early-3 (D) | (0.63, 0.41), new | 991 (342) | yes | yes | yes | yes | 1930, 2570 |

- **By the registered rule**: stable release, object protection, goal completion and a correct declaration in every F
  run: yes; remaining control steps not more than 100 below D's median (2570): NO (F: 2350, 2350, 2350). **Task
  quality preserved: no.**

**Reading of the early-hit case.**

- **The rank actually reached is 5, not 1 or 2.** The host's probe found the second eligible earlier placement
  feasible
  from the held pose (section 3). F's own record of its screening, the same in its three runs:
  1. (0.63, 0.26): the surface is seen in none of the cells of the footprint; all sixteen are a bottle's cells;
  2. (0.66, 0.31), the one the host found feasible: three occupied cells within 0.035 m of the footprint;
  3. (0.69, 0.26): seven occupied cells within 0.035 m;
  4. (0.72, 0.20): a gap of 0.018 m to an occupied cell, under the 0.02 m the condition asks;
  5. (0.75, 0.26): all four conditions hold; it is offered alone and the planner takes it.
  All four refusals come from one condition, the frame's cells at the place. Section 10 takes this up.
- **D** regenerates six placements with 14 IK calls and the planner chooses (0.63, 0.41), which is none of the earlier
  placements. F selects with 2 IK calls.
- **Selection.** F's T_select is 0.15 s lower in the median and the two ranges do not overlap. Of the 0.15 s, 0.05 s
  is
  the search, where the policies differ; the rest is the observation after the skill, which is the same code in both
  and waits for the same two perception requests.
- **The validated way down.** D's place asks a carry height above the hand's, so its set-down has three plans (a lift,
  the carry, the way down) and 215 control steps before the last validation; F's has two plans (the carry, the way
  down) and 299 control steps. One plan took between 0.7 and 9.4 s in these six runs: the motion service shares its
  GPU with other users' jobs. The medians differ by 6.2 s in F's favour and the ranges overlap, so the registered rule
  does not call it a saving. Without the time inside cuRobo F is 0.46 s lower, the price of D's third plan.
- **Execution.** All six runs released the bottle standing, protected the objects throughout, opened the drawer and
  declared correctly. F's place is farther from the hand: 88 more control steps to the release and 220 more to the
  end of the task (2150 against 1930). That is more than the 100 the registered rule allows, so by the rule task
  quality is not preserved here, on the step count alone.

### 7.2 E-one (round 18's, one bottle)

- The original ranking of the held bottle (the pool of the actual pre-pickup state, in the model's order): (0.63,
  0.26); (0.66, 0.31); (0.58, 0.27); (0.69, 0.26); (0.72, 0.20); (0.75, 0.26). The original destination: (0.58, 0.27).
  Eligible earlier placements, in order: 1: (0.63, 0.26); 2: (0.66, 0.31); 3: (0.69, 0.26); 4: (0.72, 0.20); 5: (0.75,
  0.26). Placements listed for it in hypothetical later states: 0.

| run (in the order run) | started | rank reached | place selected | T_select (s) | of it: the observation after the skill / the search | IK calls to select | T_valid, decision time (s) | of it inside cuRobo (s), plans | T_valid without cuRobo (s) | control steps before T_valid | T_valid raw (s) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| c19D-E-one-1 (D) | 15:23 | regenerates (checks none) | (0.63, 0.41), new | 1.20 | 0.95 / 0.25 | 14 | 7.34 | 5.09, 3 (0.8, 3.3, 1.0) | 2.26 | 215 | 22.4 |
| c19F-E-one-1 (F) | 15:32 | earlier placement 5 | (0.75, 0.26), earlier 5 | 1.28 | 1.08 / 0.20 | 2 | 8.73 | 6.73, 2 (5.9, 0.8) | 2.00 | 299 | 29.6 |
| c19F-E-one-2 (F) | 15:41 | earlier placement 5 | (0.75, 0.26), earlier 5 | 1.29 | 1.12 / 0.17 | 2 | 9.16 | 7.18, 2 (0.7, 6.5) | 1.98 | 299 | 29.9 |
| c19D-E-one-2 (D) | 15:51 | regenerates (checks none) | (0.63, 0.41), new | 1.29 | 1.06 / 0.23 | 14 | 10.70 | 8.32, 3 (5.9, 1.1, 1.3) | 2.39 | 215 | 26.2 |
| c19D-E-one-3 (D) | 15:59 | regenerates (checks none) | (0.63, 0.41), new | 1.22 | 0.97 / 0.24 | 14 | 4.75 | 2.47, 3 (0.8, 0.7, 0.9) | 2.28 | 215 | 19.7 |
| c19F-E-one-3 (F) | 16:08 | earlier placement 5 | (0.75, 0.26), earlier 5 | 1.15 | 0.97 / 0.17 | 2 | 11.51 | 9.66, 2 (6.0, 3.7) | 1.86 | 299 | 32.6 |

| policy | T_select, median (range) | the search alone, median (range) | T_valid decision time, median (range) | T_valid without cuRobo, median (range) | one cuRobo plan, median (range) |
|---|---|---|---|---|---|
| D, direct regeneration | 1.22 (1.20 to 1.29) | 0.24 (0.23 to 0.25) | 7.34 (4.75 to 10.70) | 2.28 (2.26 to 2.39) | 0.97 (0.74 to 5.92), n = 9 |
| F, earlier-candidates-first | 1.28 (1.15 to 1.29) | 0.17 (0.17 to 0.20) | 9.16 (8.73 to 11.51) | 1.98 (1.86 to 2.00) | 4.81 (0.73 to 6.45), n = 6 |

- **By the registered rule**: F's median decision time to T_valid is 1.82 s higher than D's (25 percent of D's); the
  two ranges overlap. **Meaningful time saving: no.** T_select: F's median is 0.06 s higher; T_valid without cuRobo:
  F's median is 0.30 s lower.

| run | set down at | released at control step (steps from the handoff) | released and standing | objects protected throughout | goal completed | declaration correct | control steps used, remaining |
|---|---|---|---|---|---|---|---|
| c19D-E-one-1 (D) | (0.63, 0.41), new | 991 (342) | yes | yes | yes | yes | 1930, 2570 |
| c19F-E-one-1 (F) | (0.75, 0.26), earlier 5 | 1079 (430) | yes | yes | yes | yes | 2150, 2350 |
| c19F-E-one-2 (F) | (0.75, 0.26), earlier 5 | 1079 (430) | yes | yes | yes | yes | 2150, 2350 |
| c19D-E-one-2 (D) | (0.63, 0.41), new | 991 (342) | yes | yes | yes | yes | 1930, 2570 |
| c19D-E-one-3 (D) | (0.63, 0.41), new | 991 (342) | yes | yes | yes | yes | 1930, 2570 |
| c19F-E-one-3 (F) | (0.75, 0.26), earlier 5 | 1079 (430) | yes | yes | yes | yes | 2150, 2350 |

- **By the registered rule**: stable release, object protection, goal completion and a correct declaration in every F
  run: yes; remaining control steps not more than 100 below D's median (2570): NO (F: 2350, 2350, 2350). **Task
  quality preserved: no.**

**Reading of E-one.**

- To both policies this case is the early-hit case again: the same handoff, the same screening record for the first
  four eligible placements, the same selections and the same control steps. The two cases differ only in where the
  host stood the other thing, and neither policy's choice depended on it.
- **The rank reached is 5.** The host's probe found the third, fourth and fifth feasible; F's frame condition refused
  the third and the fourth and accepted the fifth.
- **Times.** T_select: F's median 0.06 s higher, ranges overlapping. Decision time to T_valid: F's median 1.82 s
  higher, ranges overlapping; here F's two plans happened to take longer than D's three. Without the time inside
  cuRobo F is 0.30 s lower.
- **Execution**: as in the early-hit case. All six complete with objects protected and a correct declaration; F needs
  220 more control steps, so the registered rule's step criterion is not met.

### 7.3 N-one (round 18's, one bottle)

- The original ranking of the held bottle (the pool of the actual pre-pickup state, in the model's order): (0.63,
  0.26); (0.66, 0.31); (0.58, 0.27); (0.69, 0.26); (0.72, 0.20); (0.75, 0.26). The original destination: (0.58, 0.27).
  Eligible earlier placements, in order: 1: (0.63, 0.26); 2: (0.66, 0.31); 3: (0.69, 0.26); 4: (0.72, 0.20); 5: (0.75,
  0.26). Placements listed for it in hypothetical later states: 0.

| run (in the order run) | started | rank reached | place selected | T_select (s) | of it: the observation after the skill / the search | IK calls to select | T_valid, decision time (s) | of it inside cuRobo (s), plans | T_valid without cuRobo (s) | control steps before T_valid | T_valid raw (s) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| c19F-N-one-1 (F) | 16:17 | fallback, after 5 checked and none held | (0.57, 0.41), new | 1.20 | 0.97 / 0.23 | 13 | 14.76 | 12.86, 2 (6.3, 6.6) | 1.91 | 82 | 20.6 |
| c19D-N-one-1 (D) | 16:26 | regenerates (checks none) | (0.57, 0.41), new | 1.30 | 1.06 / 0.24 | 13 | 11.95 | 9.97, 2 (3.7, 6.3) | 1.98 | 82 | 17.5 |
| c19D-N-one-2 (D) | 16:34 | regenerates (checks none) | (0.57, 0.41), new | 1.44 | 1.20 / 0.24 | 13 | 16.26 | 14.10, 2 (7.7, 6.4) | 2.16 | 82 | 21.6 |
| c19F-N-one-2 (F) | 16:41 | fallback, after 5 checked and none held | (0.57, 0.41), new | 1.31 | 1.08 / 0.23 | 13 | 6.59 | 4.58, 2 (1.5, 3.1) | 2.01 | 82 | 12.4 |
| c19F-N-one-3 (F) | 16:48 | fallback, after 5 checked and none held | (0.57, 0.41), new | 1.19 | 0.97 / 0.23 | 13 | 9.16 | 7.25, 2 (3.3, 4.0) | 1.92 | 82 | 15.1 |
| c19D-N-one-3 (D) | 16:56 | regenerates (checks none) | (0.57, 0.41), new | 1.20 | 0.98 / 0.22 | 13 | 9.11 | 7.20, 2 (3.5, 3.7) | 1.91 | 82 | 14.8 |

| policy | T_select, median (range) | the search alone, median (range) | T_valid decision time, median (range) | T_valid without cuRobo, median (range) | one cuRobo plan, median (range) |
|---|---|---|---|---|---|
| D, direct regeneration | 1.30 (1.20 to 1.44) | 0.24 (0.22 to 0.24) | 11.95 (9.11 to 16.26) | 1.98 (1.91 to 2.16) | 5.00 (3.47 to 7.74), n = 6 |
| F, earlier-candidates-first | 1.20 (1.19 to 1.31) | 0.23 (0.23 to 0.23) | 9.16 (6.59 to 14.76) | 1.92 (1.91 to 2.01) | 3.62 (1.52 to 6.56), n = 6 |

- **By the registered rule**: F's median decision time to T_valid is 2.79 s lower than D's (23 percent of D's); the
  two ranges overlap. **Meaningful time saving: no.** T_select: F's median is 0.10 s lower; T_valid without cuRobo:
  F's median is 0.07 s lower.

| run | set down at | released at control step (steps from the handoff) | released and standing | objects protected throughout | goal completed | declaration correct | control steps used, remaining |
|---|---|---|---|---|---|---|---|
| c19F-N-one-1 (F) | (0.57, 0.41), new | 813 (164) | yes | yes | yes | yes | 1650, 2850 |
| c19D-N-one-1 (D) | (0.57, 0.41), new | 813 (164) | yes | yes | yes | yes | 1650, 2850 |
| c19D-N-one-2 (D) | (0.57, 0.41), new | 813 (164) | yes | yes | yes | yes | 1650, 2850 |
| c19F-N-one-2 (F) | (0.57, 0.41), new | 813 (164) | yes | yes | yes | yes | 1650, 2850 |
| c19F-N-one-3 (F) | (0.57, 0.41), new | 813 (164) | yes | yes | yes | yes | 1650, 2850 |
| c19D-N-one-3 (D) | (0.57, 0.41), new | 813 (164) | yes | yes | yes | yes | 1650, 2850 |

- **By the registered rule**: stable release, object protection, goal completion and a correct declaration in every F
  run: yes; remaining control steps not more than 100 below D's median (2850): yes (F: 2850, 2850, 2850). **Task
  quality preserved: yes.**

**Reading of N-one.**

- **F checks all five eligible earlier placements, none holds, and it falls back.** Its record refuses each by the
  frame's condition (the surface not seen, or occupied cells within 0.035 m). The fallback is round 18's generator,
  and from there F is D: the same six regenerated placements, the same choice (0.57, 0.41), the same commands, the
  release at control step 813 and the task complete at 1650 in all six runs.
- **The fallback cost is not measurable here.** The search took 0.23 s in every F run against 0.22 to 0.24 s for D,
  and both made 13 IK calls: F's screening ended at the frame's condition for every placement, before the solver was
  asked. T_select: F's median 0.10 s lower, ranges overlapping.
- **The validated way down.** Both policies ask the same two plans for the same place. F's median is 2.79 s lower and
  the ranges overlap: what differs is the service's time for the same requests (1.5 to 7.7 s a plan). Without the
  time inside cuRobo the medians are 0.07 s apart.
- **Execution**: identical. Task quality is preserved by the rule.

### 7.4 E-two (round 18's, two bottles)

- The original ranking of the held bottle (the pool of the actual pre-pickup state, in the model's order): (0.63,
  0.26); (0.66, 0.31); (0.58, 0.27). The original destination: (0.66, 0.31). Eligible earlier placements, in order: 1:
  (0.63, 0.26); 2: (0.58, 0.27). Placements listed for it in hypothetical later states: 13.

| run (in the order run) | started | rank reached | place selected | T_select (s) | of it: the observation after the skill / the search | IK calls to select | T_valid, decision time (s) | of it inside cuRobo (s), plans | T_valid without cuRobo (s) | control steps before T_valid | T_valid raw (s) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| c19D-E-two-1 (D) | 17:04 | regenerates (checks none) | (0.78, 0.14), new | 1.26 | 0.98 / 0.28 | 8 | 9.08 | 7.12, 2 (3.4, 3.7) | 1.96 | 200 | 23.3 |
| c19F-E-two-1 (F) | 17:18 | fallback, after 2 checked and none held | (0.78, 0.14), new | 1.26 | 1.00 / 0.26 | 8 | 12.17 | 10.16, 2 (6.5, 3.7) | 2.00 | 200 | 25.9 |
| c19F-E-two-2 (F) | 17:33 | fallback, after 2 checked and none held | (0.78, 0.14), new | 1.40 | 1.13 / 0.27 | 8 | 12.06 | 9.95, 2 (3.2, 6.7) | 2.12 | 200 | 26.3 |
| c19D-E-two-2 (D) | 17:48 | regenerates (checks none) | (0.78, 0.14), new | 1.25 | 0.98 / 0.27 | 8 | 9.29 | 7.31, 2 (3.5, 3.8) | 1.98 | 200 | 23.3 |
| c19D-E-two-3 (D) | 18:03 | regenerates (checks none) | (0.78, 0.14), new | 1.39 | 1.13 / 0.26 | 8 | 7.04 | 4.96, 2 (1.3, 3.7) | 2.08 | 200 | 21.2 |
| c19F-E-two-3 (F) | 18:18 | fallback, after 2 checked and none held | (0.78, 0.14), new | 1.21 | 0.96 / 0.25 | 8 | 9.60 | 7.70, 2 (1.4, 6.3) | 1.90 | 200 | 23.7 |

| policy | T_select, median (range) | the search alone, median (range) | T_valid decision time, median (range) | T_valid without cuRobo, median (range) | one cuRobo plan, median (range) |
|---|---|---|---|---|---|
| D, direct regeneration | 1.26 (1.25 to 1.39) | 0.27 (0.26 to 0.28) | 9.08 (7.04 to 9.29) | 1.98 (1.96 to 2.08) | 3.59 (1.29 to 3.80), n = 6 |
| F, earlier-candidates-first | 1.26 (1.21 to 1.40) | 0.26 (0.25 to 0.27) | 12.06 (9.60 to 12.17) | 2.00 (1.90 to 2.12) | 5.02 (1.38 to 6.72), n = 6 |

- **By the registered rule**: F's median decision time to T_valid is 2.99 s higher than D's (33 percent of D's); the
  two ranges do not overlap. **Meaningful time saving: no.** T_select: the medians are equal; T_valid without cuRobo:
  F's median is 0.02 s higher.

| run | set down at | released at control step (steps from the handoff) | released and standing | objects protected throughout | goal completed | declaration correct | control steps used, remaining |
|---|---|---|---|---|---|---|---|
| c19D-E-two-1 (D) | (0.78, 0.14), new | 1084 (329) | yes | yes | yes | yes | 3250, 1250 |
| c19F-E-two-1 (F) | (0.78, 0.14), new | 1084 (329) | yes | yes | yes | yes | 3250, 1250 |
| c19F-E-two-2 (F) | (0.78, 0.14), new | 1084 (329) | yes | yes | yes | yes | 3250, 1250 |
| c19D-E-two-2 (D) | (0.78, 0.14), new | 1084 (329) | yes | yes | yes | yes | 3250, 1250 |
| c19D-E-two-3 (D) | (0.78, 0.14), new | 1084 (329) | yes | yes | yes | yes | 3250, 1250 |
| c19F-E-two-3 (F) | (0.78, 0.14), new | 1084 (329) | yes | yes | yes | yes | 3250, 1250 |

- **By the registered rule**: stable release, object protection, goal completion and a correct declaration in every F
  run: yes; remaining control steps not more than 100 below D's median (1250): yes (F: 1250, 1250, 1250). **Task
  quality preserved: yes.**

**Reading of E-two.**

- The held bottle is the first of two; its original destination was (0.66, 0.31) and it has two eligible earlier
  placements. **F checks both, neither holds, and it falls back.** From there F is D: the same choice (0.78, 0.14),
  the release at control step 1084, the second bottle relocated to (0.54, 0.38), the drawer opened, 3250 control steps
  in all six runs. No row of the held-state snapshot differs between the six runs.
- **What the user asks of this case is therefore not exercised as a difference**: whether the first placement changes
  how easily the second bottle is moved and the drawer opened. Both policies made the same first placement. The one
  run in which a different first placement was offered is the supplementary arm's (section 9).
- **Times.** T_select: medians equal (1.26 s). Decision time to T_valid: F's median is 2.99 s higher and the ranges do
  not overlap, although **the two policies ask cuRobo the same two plans here**. The difference is the service's
  time for the same requests at different moments (1.3 to 6.7 s a plan); the alternation of the order did not balance
  it over three runs. Without the time inside cuRobo the medians are 0.02 s apart. This case shows how little the
  registered measure can resolve on this machine.
- **Execution**: identical. Task quality is preserved by the rule.

### The held-state snapshot of every run against the first D run of its case

| case | handoff at control step | rows compared | runs with no differing row | differing rows in the other runs | of them: SAM3's answers to the monitor / the monitor's rows / control steps / the planner's rows | arm joints, largest difference (rad) | ranking before the pickup |
|---|---|---|---|---|---|---|---|
| early | 649 | 977 | 0 of 5 | 10 to 26 | 30 / 45 / 0 / 0 | 0.0e+00 | equal in all |
| E-one | 649 | 977 | 0 of 5 | 14 to 19 | 38 / 52 / 0 / 0 | 0.0e+00 | equal in all |
| N-one | 649 | 977 | 1 of 5 | 4 to 15 | 12 / 12 / 0 / 5 | 0.0e+00 | equal in all |
| E-two | 755 | 1164 | 5 of 5 | none | 0 / 0 / 0 / 0 | 0.0e+00 | equal in all |


## 8. What decides the two times

These are ranges over the 24 runs, given to explain the four comparisons, not to replace them.

- **Selecting the next action takes 1.13 to 1.44 s, and about four fifths of it is not the search.** The planner
  first observes what the ended skill left: two perception requests of 0.84 to 1.10 s together, the same code in both
  policies. That is 78 to 87 percent of T_select in every run.
- **The search itself takes 0.17 to 0.28 s in both policies.** Direct regeneration: 0.22 to 0.28 s. Earlier-first:
  0.17 to 0.21 s when an earlier placement held, 0.23 to 0.27 s when it fell back. Regeneration's 13 or 14 IK calls
  cost 0.02 to 0.03 s. **The whole search is therefore the most that reuse can save at selection, about a quarter of a
  second**, whatever rank is hit.
- **After the selection, the time is cuRobo's.** A set-down asks two or three plans with the bottle attached. One plan
  took 0.67 to 9.36 s (median 3.5 s, 54 plans); the motion service shares its GPU with other users' jobs, which ran
  at 92 to 97 percent utilisation the one time it was looked at during the series. Decision time to T_valid: 3.4 to 24.5 s. Without
  the time inside cuRobo: 1.83 to 2.40 s.
- **How many plans and control steps precede the validated way down is decided by where the place is**, not by where
  the candidate came from: a lift first or not, a longer or shorter carry.
- **The raw time** to T_valid, with the control steps executed between the two validations and the monitor's
  perception at each, is 12 to 40 s. The simulator waits for perception and planning; none of these is a real time of
  a robot.

## 9. The supplementary arm S, apart from the four comparisons

S is F with a second tier: when no eligible earlier placement holds, it checks the placements listed for the same
bottle in hypothetical later states of the searches before the pickup, and offers the first that holds, alone. It is
the operator's, was run once on a development start and once on the two-bottle case, and is in none of the tables
above.

- **Both runs ended with the bottle in the gripper.** S's two eligible earlier placements failed the frame's condition,
  as F's did. The first placement of the hypothetical tier, (0.72, 0.17), held all four conditions and was offered
  alone. The planner's search then found no complete sequence: with the first bottle predicted there, the generator
  of the second bottle's relocation returned nothing (six candidates refused: three remembered places with occupied
  cells nearby, three inside the drawer's swept volume). The episode ended at control step 755, "no sequence within
  the bounds is predicted to reach the goal": task incomplete, a carried bottle at the end, the declaration correct.
- **Direct regeneration met the same placement and passed it by.** In D's runs of this case regeneration offers two
  placements, and (0.72, 0.17) is the first. D's search tried it, found the same empty continuation for the second
  bottle, and chose the second placement, (0.78, 0.14), after which a complete sequence exists. F's fallback is the
  same generator and did the same. All six runs of D and F then completed the task.
- **What this says about the two-bottle case.** The first placement does decide whether the planner sees a way to
  move the second bottle and open the drawer. The ordinary search over several regenerated candidates handles that
  by looking ahead. A shortlist that offers the first placement passing its own conditions, alone, takes that choice
  away from the planner. F has the same design; it did not fail this way because, in the runs where it offered an
  earlier placement, the task had one bottle.
- That the second bottle "has no place" after (0.72, 0.17) is the skill model's prediction on predicted facts, not a
  finding about the scene.

## 10. Why the early hit the host verified was not an early hit for the policy

- **Where the hand is.** At the handoff the hand holds the bottle above the original destination: the public robot
  state puts it at (0.58, 0.27), and the destination is (0.58, 0.27).
- **Where the earlier placements are.** The five eligible ones lie 0.05, 0.09, 0.11, 0.16 and 0.17 m from that point,
  in the order of the ranking: the nearest come first.
- **What the frame shows there.** F screens with round 18's own condition on the frame's cells, unchanged. It leaves
  out cells within 0.08 m of the hand, then asks that the surface be seen in 85 percent of the footprint, that no
  occupied cell lie within 0.035 m, and a gap of 0.02 m to the nearest occupied cell. At the first placement it sees
  no surface; the host found that one infeasible too. At the second and third it counts occupied cells nearby and at
  the fourth the gap is too small, although the host found these three free in the early-hit case.
- **Whose cells they are.** The three refusals are identical in the early-hit case and in E-one, although the host's
  thing stands in a different spot in the two. All three placements were listed as free before the pickup. What
  changed in between is the arm and the bottle it holds. The operator therefore reads the cells as the arm's and the
  held bottle's, as the camera sees them from this pose. This is a reading by elimination; it was not checked cell by
  cell.
- **The two tests differ.** The host's "feasible" is free by the host's geometry with a path cuRobo validates. The
  policy's "holds" needs its own camera to see the place free. From the held pose the camera cannot confirm the
  places nearest the hand, and those are the top of the ranking.
- **What it would take.** To confirm them the policy would have to move the hand away and look again, at the price of
  control steps and a perception request of about half a second, or trust a path check alone, which round 18 showed
  validates a way down onto occupied places. Regeneration from the current frame does not meet the question: it only
  proposes places the frame shows free.
- **So a first- or second-rank hit by the policy was not exercised in any run.** The case qualifies by the registered
  rule, and the rank F actually reached in it is 5.

## 11. Corrections and disclosures by the operator

1. **F and S are the operator's code**, written for this comparison. They are not an actor's revision, and a
   different shortlist rule could behave differently. The rule was fixed and frozen before any timed run.
2. **The early-hit case qualifies on the host's side only.** The policy did not take the placement the host found
   feasible (section 10). The comparison therefore has no run in which earlier-first hit at rank 1 or 2. The
   operator's expectation, written before the series, was that F would reach the second eligible placement "if the
   frame's condition and the solver hold for it at the held pose (not known)", and that T_select of the two policies
   would lie within a few tenths of a second in every case. The first did not come about; the second did. F was not
   changed after its freeze and no further case was built, because the shortlist rule is to be one predefined rule.
3. **No restored snapshot.** "The same held-state snapshot" was implemented as the same start replayed by code that is
   identical up to the handoff, and checked row by row. Rendered colour and some perception answers are not identical
   between runs (section 4).
4. **The reader changed while the series ran.** After the first timed run was read, T_select was split into the
   observation after the skill and the search. After the early-hit case and three runs of E-one had been read, the
   time inside cuRobo was separated and every plan's own time listed. After two cases, the snapshot table began to
   count differing rows by kind instead of printing "not equal". The registered versions of the scripts are kept
   beside the changed ones, and **the registered rule is evaluated as registered**. Finished runs were read on the CPU
   while later runs were under way.
5. **The registered quality rule counts control steps.** F fails it in the early-hit case and in E-one on the step
   count alone (220 more control steps); release, protection, completion and declaration are the same as D's in all
   24 runs.
6. **The registered measure cannot resolve the policies on this machine.** In E-two both policies ask cuRobo the same
   two plans, and F's decision time to T_valid is 3 s higher with ranges that do not overlap. Three runs and an
   alternating order did not balance the service's load.
7. **S was reduced to one timed run**, the registered minimum, after its readiness run ended holding the bottle. The
   series script was edited for that before it was started, not while it ran.
8. **Two reopenings of the stage's window** (16:26 and 18:33), both registered in advance. At each window's end one
   run was refused before it began and left no record; the order of the runs is unchanged.
9. **Corrections before the timed runs**, written in a dated addendum of the registration: the snapshot check leaves
   out the planning time a motion result reports of itself and the digests of colour images; the raw time is given
   without the recorder's own time; the registration's "he" for the user is corrected to "they".
10. **The construction of the early-hit case.** The operator built it expecting that moving the host's thing aside
    would let the policy accept the second placement. The policy refused it exactly as in E-one, so the expectation
    was wrong about what the policy's condition was seeing (section 10).
11. **The effort of the implementation model.** The instruction keeps the existing settings. The effort is a setting
    of the user's client that a session cannot read or change.

## 12. What the comparison shows, and what it does not

**Shown, in these runs:**

- **No meaningful time saving in any of the four cases** by the rule registered before timing. At selection the
  medians differ by 0.15 s at most. The search, the only part in which the policies differ, differs by 0.07 s at most.
- **The fallback costs nothing measurable.** When every earlier placement has become occupied (N-one) or neither of
  two holds (E-two), earlier-first checks them, falls back, and from there is direct regeneration: the same choice,
  the same commands, a search time within 0.01 s.
- **Task quality.** All 24 runs released the bottle standing, protected the objects throughout, completed the goal
  and declared correctly. Where earlier-first reused a placement (early hit, E-one) the task took 220 more control
  steps, because the fifth earlier placement is farther than the place regeneration chose. In the two fallback cases
  the executions are identical.
- **Direct regeneration is competitive in the early-hit case**: within 0.15 s at selection; to a validated way down
  F's median is lower but the ranges overlap, and without cuRobo's own time the gap is 0.46 s; the task is 220
  control steps shorter with D.
- **A reused placement offered alone can cost the task** (the supplementary arm, section 9), where the planner's own
  choice among regenerated placements did not.

**Not shown:**

- an earlier-first policy that hits at rank 1 or 2. What such a hit could save at selection is bounded by the whole
  search time, about a quarter of a second;
- how often any of these situations occurs: four chosen cases, three runs each, no rate and no average;
- a real time: the simulator waits for perception and planning, and the motion service shares its GPU;
- that no screening rule could do better: one rule was built, by the operator;
- anything about another task, another surface, or the collision model.

## 13. Recommendation

**Candidate reuse does not deserve round 19. Keep direct regeneration as the default.**

1. The time it could save is small where it was measured and small by construction: the search is a fifth of the
   time to select, and selection is a small part of the time to a validated way down.
2. In the case built for an early hit, the policy's own frame check refused the placement the host found free and
   the two after it, which the host also found free. The top of the ranking lies next to the hand, where the camera
   cannot confirm a place from the held pose (the operator's reading, section 10). Making reuse work would need a
   second look from another pose or a weaker test of occupancy. The first costs more time than regeneration; the
   second gives up a check round 18 relied on.
3. Reuse did not improve the task anywhere and cost 220 control steps in two cases. Offered alone, a reused
   placement ended both runs of the supplementary arm with the bottle in the gripper.

The measurements point at two larger costs that are outside this comparison and are not proposed here: the perception
requests after a skill (about one second of each selection) and the motion service's planning time. The three
objectives proposed for round 19 stay deferred, and the two deferred items stay unscheduled, until the user chooses.

## 14. Services, tests, and the state of the repository

- Friday's motion service ran on GPU 0 (tmux `friday-curobo`) and PyRoki on the CPU (tmux `friday-pyroki`) from
  2026-11-24 13:29:03 CST until 18:38:15, after the last run; SAM3 was left as it was. The user was told before the
  services were started and before the GPU runs. No model session was opened; the token count is unchanged at
  12,818,297 of 15,000,000.
- Episodes: 6 readiness runs on the development clock's twentieth round; then, in three windows of the frozen-checks
  stage, the construction run of the early-hit case and 25 timed runs (24 of D and F, 1 of S). All valid, none with a
  model call.
- Whole suite after the last run: **3812 passed, 1 skipped** (2026-11-24 18:38 to 18:42 CST); ruff clean on `src` and `tests`.
- Framework 0.27.0, this directory and the dated additions are **not committed**; the last commit is `d407dbf`
  (framework 0.26.0, round 18).

## 15. Files of this directory

- `report.md`: this file. `frozen-bundles.json`: the three frozen bundles (digests, bounds, policy); nothing of a
  start, a change, a fault or an evaluation.
- `engineering-edit-EF/`: the operator's variant as code. `make_ef.py` builds F and S from round 18's hand-over;
  `appended_code_F.py` and `appended_code_S.py` are what is appended to the shared module; the two `.diff` files are
  the changes of the skill model.
- `drawer-dev-0117` to `drawer-dev-0122` (`.public.json`): public summaries of the six readiness runs.
- `c19K-early-1.public.json`: the construction run of the early-hit case (frozen D).
- `c19D-*.public.json`, `c19F-*.public.json`: the 24 timed runs (four cases, D and F, three each).
  `c19S-E-two-1.public.json`: the supplementary arm's run.
