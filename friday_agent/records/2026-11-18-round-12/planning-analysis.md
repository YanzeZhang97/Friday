# A CPU-only planning analysis with frozen models and recorded observations (2026-11-18)

By Agent B (implementation model), on the user's instruction of 2026-11-18, 00:16 CST, item 7 (PROJECT.md D58): "begin
with a small CPU-only planning analysis using frozen models and recorded observations. Establish whether the proposed
situations actually contain meaningful search pressure and alternatives before launching another large collection.
Examine whether experience can reduce irrelevant object bindings, parameter candidates or skill combinations while
preserving useful solutions; whether an overly narrow search can expand; and whether multiple complete plans with
materially different costs or risks exist. Keep structural model-learning benefits, search-efficiency benefits and
learned-estimate ranking benefits separate."

No model session, no simulator, no GPU, no camera. Nothing here is a result of the experimental model, and nothing here
was executed by a robot: it is what the unchanged planner computes from observations that are already on record. The
scripts are in `planning-analysis/`; they read the public records of the runs and the frozen declarations of session
0015 (`../2026-11-17-round-11/actor-session-0015/`), and nothing of the host's.

## 1. Method

- **Recorded searches** (`search_stats12.py`): every `skill_search` row of every public record: candidates considered,
  exclusions, complete plans, estimates, costs, distance from the bounds.
- **A frozen model outside an episode** (`offline12.py`): the program that ran in an episode is the assembled program of
  a session followed by one call of the planner on its declaration. That call is caught, so the declaration's own
  functions are used as they are and nothing of the episode runs. The inverse-kinematics tool answers from the answers a
  run recorded; for a pose no record holds, the same solver service is asked on the CPU. No other tool is served: a
  search calls none.
- **Check of the harness** (`replay_first12.py`): the first search of two recorded runs of the drawer task, made again
  from the recorded first observation, is the search on record: the same rows considered, the same exclusions, the same
  complete plans with the same estimates and costs, the same choice, with recorded solver answers alone.
- **The alternatives a generator does not offer** (`enumerate12.py`): the frozen generator of the shared relocation
  offers one candidate for each bottle, the first of the task's places that is clear and reachable with enough joint
  margin. The same frozen code is called once for each place the task names, so every candidate is still the frozen
  code's own (its place test, its choice of the hand turn, its carry height). The unchanged planner then searches three
  times from the same recorded observation: with the frozen generator and the registered bounds (E0, what an episode
  does); with every place and the registered bounds (E1); with every place and bounds wide enough to be exhaustive (E2).

## 2. What the recorded searches hold

Public records with a planner on record at 01:54 CST, the ten runs of this round's frozen-bundle test included:
459 searches in 176 runs.

| | |
| --- | --- |
| Passes; searches whose candidate lists were widened | 573; 114 |
| Largest number of expansions in one pass (bound 120; 24 in the eleven earliest runs) | 21 |
| Largest number of solver calls in one search (bound 120 for an episode) | 27 |
| Passes stopped by a bound | 0 |
| Exclusions by a hard condition | 170, all by `path_clear` (grasp 147, pull 23) |
| Searches without a plan | 6 |
| Length of the chosen plan: 1, 2, 3, 4 skills | 198, 125, 114, 16 |
| Searches with more than one complete plan | 34 |
| of these, with different estimates | 2 (one situation of rounds 6 and 7, two bundles) |
| of these, with different costs, or with different sets of skills | 0, 0 |

Counted again after the round's last run (05:32 CST, 532 searches in 208 runs): the largest pass is still 21
expansions and the largest search 27 solver calls, 36 searches have more than one complete plan, the same 2 differ in
estimate, and none differs in cost or in its set of skills.

Read plainly: in what was recorded, the planner was never near a bound, almost never had two complete plans, and when
it had two they were the same plan in another order. The registered criterion of round 4 (a choice among complete
plans by their estimates) stays not met, as every report since has said; these counts say why it could not be met with
the models as they are: there is nothing to choose among.

## 3. Where the alternatives are

They are inside the generators. The drawer task names five set-down places on the table; the shared relocation's
generator hands the planner the first that passes, and decides the hand turn and the carry height itself. For the
second task the task names one place, so there is one candidate and one plan whatever is offered (`bottle_task12.py`:
1 expansion, 1 complete plan, in E0 and in E2).

The drawer task, from recorded first observations (frozen model of session 0015; solver on the CPU):

| Recorded start | Search | Expansions | Stopped by | Complete plans | Estimates (plans) | Costs |
| --- | --- | --- | --- | --- | --- | --- |
| two bottles obstruct (three recorded starts, the same numbers on each) | E0 frozen generator | 21 | - | 2 | 0.305 (2) | one: 2310 |
| | E1 every place, registered bounds | 66, then 120 | `max_expansions` on the widened pass | 13 found | 0.305 (4), 0.163 (9) | one: 2310 |
| | E2 every place, exhaustive | 249 | - | 36 | 0.305 (4), 0.163 (20), 0.088 (12) | one: 2310 |
| one bottle obstructs (two recorded starts, the same numbers on each) | E0 | 9 | - | 1 | 0.438 | one: 1410 |
| | E1 and E2 | 27 | - | 4 | 0.438 (2), 0.235 (2) | one: 1410 |
| no bottle obstructs (one recorded start) | E0, E1, E2 | 6 | - | 1 | 0.678 | 510 |

- **Search pressure exists once the places are offered, and only with two bottles.** The exhaustive search needs 249
  expansions; the registered bound is 120, and the widened pass of E1 is stopped by it with 13 of the 36 complete plans
  found. With one bottle the whole space is 27 expansions.
- **The 36 complete plans differ in things the model does not tell the planner.** Read from their bindings: the summed
  carry distance runs from about 0.65 to 0.81 m; the two set-down places stand 0.076 to 0.17 m apart. The model's cost
  is one number for a relocation (900 control steps) whatever the distance, so all 36 plans cost the same to the
  planner.
- **What separates the estimates is one learned condition** (`levels12.py`): `place_tried`, "no record placed a bottle
  here", is unknown for three of the five places and lowers the estimate of a plan once for each such place it uses.
  The four plans at the top are the two orders of the two bottles over the two places the records used; they are the
  pair that stands 0.078 m apart. Nothing in the estimate speaks of how far apart two set-down places are or how far a
  bottle is carried.
- **The choice does not change.** In E1 and E2 the unchanged planner still chooses the plan of E0: best estimate, ties
  broken by cost (equal) and then by the order in which plans were found.

## 4. What experience the records hold about these alternatives

`experience12.py`, public records only: 209 executed relocations in 141 runs.

| Set-down place | Executed | Done | Failed or cancelled |
| --- | --- | --- | --- |
| table (0.61, 0.25) | 87 | 78 | 9 |
| table (0.66, 0.31) | 37 | 37 | 0 |
| table (0.58, 0.27) | 4 | 4 | 0 |
| table (0.68, 0.22) | 1 | 1 | 0 |
| table (0.57, 0.35) | 0 | | |
| on the cabinet (the second task; six nearby places) | 80 | 53 | 27 |

Of 129 relocations on the table, 124 went to two places. The five at two other places were executed by bundles of
rounds 4 and 5 and in one development episode; the frozen model of session 0015 cites records for the two usual places
only, which is why its `place_tried` is unknown for the other three. "Failed or cancelled" counts every execution that
did not end done, among them the runs in which the host displaced the bottle on purpose; it is no rate of failure of a
place. The control steps of a completed relocation on the table run
from 657 to 1,348 (median 860) with carry distances from 0.035 to 0.42 m; a straight line through them has about
1,300 steps for a metre of carry. That line mixes programs of several rounds and is no model; it says only that the
cost of a relocation is not one number.

## 5. The three benefits, kept apart

- **Structural model learning** (conditions, effects and checks revised from evidence): this is what rounds 5 to 12
  have exercised, and it is where the recorded gains are. It does not need a choice among plans and this analysis adds
  nothing to it.
- **Search efficiency** (fewer bindings, parameters or skill combinations for the same solutions): not measurable on
  the records as they are, because the generators already return one candidate and no search came near a bound. It
  becomes measurable in the two-bottle situation with the places offered: 249 expansions against a bound of 120. There
  experience could be asked to do two things that can be scored offline before any run: keep the search inside the
  bound without losing the plans that are best by a stated cost or risk, and widen it again when the preferred places
  are not available.
- **Ranking by learned estimates** (a choice among complete plans): today the only learned quantity that ranks plans
  is whether a place was used before. It ranks first the places that were always used, so it can only repeat the
  past; and the records hold almost nothing about the other places to learn from. A ranking benefit cannot be shown
  without records of the alternatives.

## 6. The study this points to

One situation, small and already in the framework: **two bottles obstruct the drawer, and the set-down places are a
choice of the planner.**

1. *Offer the alternatives.* The actor revises the generator so that the planner receives each feasible place (and,
   if it finds reason, each hand turn) as a candidate of its own, and gives the relocation a cost and, where its
   records support one, a risk that depend on the binding (carry distance, distance to what already stands at or
   near the place). Nothing of the planner changes.
2. *Check the search offline first* (this harness, CPU only): how many expansions and solver calls the widened
   space needs on recorded observations; whether an ordering or a pruning that the model derives from its records
   keeps the search inside the registered bounds while the plans that are best by the stated cost and risk stay in
   it; whether the search widens when the preferred places are occupied. This costs no episode.
3. *Collect only what is missing.* The records have 5 executions at three of the five places. A small registered
   collection that executes the alternatives (each place as the second bottle's place, on a few two-bottle starts)
   gives the model outcomes to learn from: steps used, how the standing first bottle fared, how the carried bottle
   fared. This is the one collection the analysis justifies, and its size is bounded by the number of place pairs.
4. *Then the paired check* that round 4 registered and that has never been possible: the same skills, candidates and
   bounds under the guided and the neutral ordering, on new two-bottle starts, with the chosen plan differing between
   situations for a stated reason, and the outcomes of the chosen plans compared.

What would make this study not worth running: if the offline step shows that every ordering finds the same plan
inside the bounds, or the collection shows no difference in outcome between the places. Both can be known before a
large collection.

## 7. Limits of this analysis

- It is the planner's arithmetic on recorded observations; no plan it lists besides the recorded one was executed.
- "Every place" is the task's own five places, with the frozen generator's own choice of hand turn and carry height
  for each; other hand turns and grasp heights exist in the frozen code only as retries and are not enumerated here.
- The solver answers for poses no record holds come from the solver service on the CPU today; whether they equal what
  an episode would have got was checked only through the recorded poses (the replayed searches match).
- Costs and risks of the unexecuted plans are not known. Carry distance and the distance between places are read from
  bindings; what they mean for steps, for contacts and for tilt is what the collection of step 3 would measure. What
  the host's evaluation says about objects near the two usual places is in the host-only report.
