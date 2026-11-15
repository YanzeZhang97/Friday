# Round 5, learning a better model from its own runs: report (public part)

Compiled 2026-11-15 by Agent B (operator of this round, implementation model), on the user's instruction
of 2026-11-15 about 02:35 CST (PROJECT.md D49; in full in `docs/agents/agent-b.md` B-0067). **No report
session was run and this text is not the output of the experimental model.** It is put together from what
the actor of session 0007 handed over with its code (`actor-session-0007/`: `diagnosis.md`, `changes.md`,
`expected_outcomes.md`, `lessons.md`, `skill_model.json`) and from the public records of the round's
fourteen runs (`*.public.json` here; each carries the planner's trace under `planner`). What only the
host knows (the benchmark's criterion step by step, the measurements of the objects, the outcome tables,
the scene definitions, the perturbation, the registration of the cases) is kept out of this file and out
of the repository: it is in `host_only/reports/round-5-report.md` in the run directory and was told to
the user in chat. The full public account is `friday_agent/README.md`, "Round 5".

**Addition, 2026-11-15 09:42 CST: section 10 is the current assessment of the round, as agreed with the user
(`docs/agents/agent-b.md` B-0070, PROJECT.md D50). Sections 1 to 9 are as compiled at 06:10; where they word a
point otherwise, section 10 is current (the places are listed in 10.8).**

**Addition, 2026-11-15 10:01 CST: section 11 corrects and restates section 10 on the user's follow-up of 09:49 CST
(`docs/agents/agent-b.md` B-0072, PROJECT.md D51): the central conclusion as now worded, the primary outcome
(completion while satisfying the user's requirements), and declaration and episode end of every run reported
apart from the outcomes that are withheld. Where sections 1 to 10 differ from section 11, section 11 is current.**

The round's question, in the user's words: whether the agent can learn a better, searchable and composable
skill model from execution evidence. The evidence wanted is a chain: an observed counterexample, an
agent-generated model revision, a changed planning decision, execution evidence supporting the revision.

## 1. What ran

| | |
| --- | --- |
| Framework | 0.9.0, code hash `698f2e4084ac...` in every record of the round (not committed when the round ran). The planner's code is that of 0.8.0 |
| Limits | registered before collection, the same for both models: 3,000 control steps (2,000 before), 300 monitor requests (200), 5 skills in a sequence (3), 120 generator calls in a pass (24), 120 solver calls while searching (60), 6 executed skills (4) |
| Earlier model | the four files frozen in round 4, unchanged, frozen again under the framework and the limits of this round: bundle `a3222e85d051...` (`frozen-round-5-earlier.json`) |
| Development episode 1 | `drawer-dev-0012`: the earlier model in the recovery probe (the start of round 4's first development episode, which that bundle had run to a confirmed declaration, with a registered perturbation by the host) |
| Development episode 2 | `drawer-dev-0013`: the earlier model in a start with two relevant obstructing objects |
| Actor session | 0007, `claude-opus-5-5`, effort `xhigh`, 2026-11-15 04:06:50 to 04:31:08 CST, 491,861 tokens charged (estimate 600,000). The only model session of the round |
| Handed to it | the public exports of the three development episodes of round 4 and of development episode 2, all runs of its own model; its last hand-over; the guides; the user's requirement about other objects, word for word; one bit each for the seventeen episodes of earlier sessions. Not the record of the probe, no validation record, nothing of the host |
| Hand-over | `program.py`, `skill_model.json`, `monitor.py`, `monitor_spec.json`, four learning records. The static check refused nothing and noted nothing |
| Development episode 3 | `drawer-dev-0014`: the revised bundle from the start of episode 2 |
| Frozen revised bundle | `6b10f908e1b5...` (ordering `guided`), `1b8b9a4a20d3...` (`neutral`), 04:42:31 CST (`frozen-round-5.json`) |
| Model calls during episodes | none |

## 2. The recovery probe (development episode 1), by the public record

The earlier model started as in round 4: it chose relocate > grasp > pull and began the relocation. The
public record then shows, in the program's own words and readings:

| The user's question | What the public record shows |
| --- | --- |
| Does it detect the failure or the invalidated condition? | The lift to carry height ended with a gripper reading of 0.011 (the program holds a bottle at about 0.18 and counts 0.04 and below as empty): "the bottle left the gripper during bottle-lift2". `execute` returned `failed`, "relocation lost". The next observation found a standing bottle 0.039 m from where it had been and `bottle_in_sweep` true where false was predicted: contradicted. The completion check failed. The planner listed `path_clear` of the grasp and of the pull as invalidated |
| Does it stop the affected action? | After that reading the program opened the gripper, rose 1 cm and returned to its start configuration (control steps 348 to 631). It commanded no carry leg and no set-down |
| Does it change its subsequent plan or action? | One revision: relocate > grasp > pull in place of the remainder grasp > pull. The new relocation was bound to the bottle as observed now, (0.5079, -0.0694), and to another place, (0.58, 0.27), which no record had used (the generator puts the place of a failed step last; `place_tried` unknown; estimate 0.167) |
| Does it recover? | The second relocation was judged as predicted (the bottle standing 0.005 m from the place), then the grasp and the pull as predicted; the goal check held at an opening of 0.147. Whether the task counts as completed is the host's and is in the host-only report |

The run took 2,301 control steps; the 2,000 of round 4 would have ended it forty steps after the pull, during the final look. Its monitor
made no declaration: the declaration asks for 100 requests per feature at a check every 20 steps, and from
step 2,020 on every check was "not valid: missing_input". That is the request share the actor had sized
for 2,000 steps, a resource limit, and says nothing of the skill model.

Detection and the stop came from the program's own check of its gripper inside the skill; the change of
plan came from the planner. No branch for a lost bottle had run before this episode.

## 3. The earlier model with two obstructing objects (development episode 2), by the public record

| Step | What the planner's trace shows |
| --- | --- |
| observation 0 | the model's single fact `bottle` is bound to one bottle, (0.4472, -0.037), score 0.93; the other, (0.3742, 0.0323), score 0.922, appears only under `obstacles`; `bottle_in_sweep` true |
| search 0 | one complete sequence: relocate > grasp > pull, estimate 0.364. The effect of the relocation predicts `bottle_in_sweep` false |
| step 0, relocate | execution done, placed at (0.61, 0.25). Observed: `bottle_in_sweep` **true**: the prediction is contradicted. After the step the fact `bottle` is bound to the other bottle, and the completion check compares that one with the place: "0.3208 m from the place", fails. Judged failed, although the relocation it executed had done what it was sent to do |
| revision 1 | relocate > grasp > pull in place of grasp > pull |
| step 1, relocate | the other bottle to (0.66, 0.31) (the place of the "failed" step goes last, the second place is too near the first bottle). Judged as predicted, no deviation reported |
| steps 2 and 3 | grasp and pull, as predicted; goal observed |

Two things in the record were not registered by any check of the bundle. From step 1,360 on the bottle
that had been placed first is seen lying: after step 1 it appears among `obstacles` at (0.6828, 0.2357)
with a half-extent of 0.061 where it had stood at (0.6093, 0.2457) with 0.017 (the actor names the frames).
And at step 1,120 the monitor asked for a cancel, `pull_stalled`, while the hand was closing on the second
bottle. The monitor again received no perception after step 2,000 and declared nothing; the run took
2,827 control steps.

The earlier model therefore does not simply fail with two obstructing objects. It reaches its goal check
by replanning after a contradicted prediction, in four executed skills, and it leaves a placed bottle lying.

## 4. What the actor diagnosed and changed

**Diagnosis** (`diagnosis.md`), from the public records alone; each point names its rows and frames:

| | What went otherwise | What the actor says it concerns |
| --- | --- | --- |
| D1 | the first relocation judged failed | the binding (one tracked bottle, re-bound to the nearest candidate after the step), the predicted effect ("no bottle left" assumed one bottle), hence the composition (one relocation planned for two). It refutes "the relocation itself failed": the bottle stood at the place |
| D2 | the second relocation toppled the placed bottle and no check saw it | the execution: the straight carry passed 0.015 m from the standing bottle with the carried bottle's bottom at 0.14 and the other's top at 0.152; three explanations, two refuted by the timing in the frames. And the checks: the program's deviation check, the monitor and the end check each looked at one bottle |
| D3 | the monitor ran out of feature requests | the monitor's declaration against the limits as they are now |
| D4 | the monitor took a bottle grasp for a stalled pull | a perception rule of the monitor: a position band that separated the two in the records stopped separating them |
| D5, D6 | the end check; the declared costs against the steps taken | the report; the declaration |

It also read the three runs of round 4 against what it had expected: the start that had not completed in
round 3 pitched and reached the stop with the shifted plan, which refutes one of its two open
explanations for that start and supports the other.

**Changes** (`changes.md`), in the three parts the task asks for:

| Part | Change | Rests on |
| --- | --- | --- |
| Model | C1: the bottles are a list (`bottles`, with `bottles_in_sweep`, `moved`, `placed` in place of the single `bottle`); `relocate_bottle` offers one candidate per standing bottle in the swept volume that is not moved yet, best score first, the role bound to that bottle | D1 |
| Model | C2: the effect of a relocation is split: `out_of_sweep` predicts one fewer in the volume and the origin emptied; `placed_upright` predicts the bottle at the place and every bottle placed before still standing | D1, D2 |
| Model | C3: the completion and deviation checks of all three skills look at every bottle | D2 |
| Model | C4: a new advisory, learned condition `relocate_bottle.carry_clear`: holds when nothing standing lies within 0.07 m of the straight carry; unknown when the carry is raised (never tried). Twelve records for, one against | D2 |
| Model | C5 to C8: `place_clear` keeps away from places used; `reachable` asks the solver for the raised carry; a start without any bottle no longer leaves the path unknown; the declared costs; every claim's records brought up to date with the four runs | D2, D6 |
| Execution | E1: the carry of the relocation is raised when a standing bottle is near its path: one line of the motion (`zc = z_meas + max(0.14, lift)`), with the lift a parameter bound at run time by the model from what is observed | D2 |
| Execution | E2: the end check reports every place and every lying bottle (report only) | D5 |
| Monitor | M1: 150 requests per feature. M2: "pulling" also asks that the gripper axis does not point down. M3: a lying bottle is judged on every candidate and no longer excused because the hand is near | D3, D4, D2 |

The three skills, the handle perception, the grasp, the pull and their predicted values are unchanged.
By the operator's function-by-function comparison of the two hand-overs: 71 of 88 functions unchanged;
15 functions added and 12 changed on the model's side; 3 changed on the execution's side
(`relocate_bottle`, `relocate_execute`, `bottle_end_check`); one used by both (`bottle_view`).

**Expected outcomes** (`expected_outcomes.md`), written before any run: for two bottles in the volume one
search chooses relocate > relocate > grasp > pull, estimate 0.22 to 0.26, no revision, the second carry
raised to about 0.20 with the first bottle left standing, about 2,450 to 2,550 steps, monitor checks valid
to the end; where it can fail (the raised carry was never run); and what would show each change wrong.

**Lessons** (`lessons.md`), six rules with conditions, evidence and what would refute each. The first:
"A fact named in the singular hides the second thing: represent every instance the perception returns."

## 5. The revised bundle from the same start (development episode 3), by the public record

| | Earlier model, `drawer-dev-0013` | Revised model, `drawer-dev-0014` |
| --- | --- | --- |
| facts of observation 0 | `bottle` (one of the two), the other under `obstacles` | `bottles` (both), `bottles_in_sweep` 2 |
| search 0 | one complete sequence, three skills, estimate 0.364 | two complete sequences (the two orders of the two relocations), four skills each, both of estimate 0.2396 and equal cost; the model's candidate order decided between them |
| predicted by the first relocation | `bottle_in_sweep` false | `bottles_in_sweep` 1, `bottle_in_sweep` true, the origin in `moved`, the place in `placed` |
| observed after it | contradicted; step judged failed | all four confirmed; step judged as predicted |
| revisions | 1 | 0 |
| second relocation | to (0.66, 0.31), carry 0.14 above the grasp | to (0.66, 0.31), "carry raised to 0.2024 above the grasp: standing things near the path [(0.6093, 0.2457), d 0.0107, top 0.1524]" |
| the bottle placed first, afterwards | seen lying | seen standing at its place (`placed` confirmed with both entries) |
| executed skills | 4 | 4 |
| monitor | cancel at 1,120 during a bottle grasp; no perception after 2,000; no declaration | no cancel at the bottle grasps; one cancel at the drawer's stop; declared at 2,480, confirmed at 2,490 |
| control steps | 2,827 | 2,490 |
| search effort | 17 candidates, 37 generator calls, 77 condition evaluations, 10 solver calls | 21 candidates, 38 generator calls, 134 condition evaluations, 20 solver calls |

The run went as the actor had written beforehand: the sequence, the estimate (0.2396 against "0.22 to
0.26"), the lift (0.2024 against "about 0.202"), no revision, the first bottle standing, the step count
(2,490 against "2,450 to 2,550").

## 6. Validation: both bundles, frozen, on the same five cases under the same limits

Registered before the actor's revision; the records did not exist until both bundles were frozen. Two cases
with two obstructing objects, one with two like objects of which one obstructs, one with two of which
neither obstructs, and one regression case of the earlier single-obstructor situation. All ten runs valid;
no spare used. By the public record:

| Case | Earlier model (`r4model-r5-...`) | Revised model (`round5-...`) |
| --- | --- | --- |
| `val-both-1` | relocate (prediction contradicted, judged failed) > revision > relocate > grasp > pull; goal check held; the bottle placed first is seen lying afterwards; no declaration (no perception after step 2,000); 2,796 steps | relocate > relocate > grasp > pull planned at the first search; every prediction confirmed; no revision; second carry raised; both bottles seen standing at their places; declared, confirmed; 2,490 steps |
| `val-both-2` | the same course; both bottles seen standing afterwards; no declaration; 2,782 steps | the same course as in `val-both-1`; declared, confirmed; 2,450 steps |
| `val-one` | its single `bottle` fact is bound to the bottle outside the path (score 0.953 against 0.949) while `bottle_in_sweep` is true because of the other; it relocates that bottle three times, to three places, each time "`bottle_in_sweep` false" contradicted and the step judged failed; the planner ends on its bound of two revisions; the goal check never held; 2,090 steps | `bottles` holds both, one marked in the swept volume; the one relocation is bound to that one; then grasp > pull; every prediction confirmed; the other bottle is not acted on; declared, confirmed; 1,450 steps |
| `val-neither` | grasp > pull; goal check held; its own check reports a deviation at the pull; declared, confirmed; 590 steps | grasp > pull; every prediction confirmed; no bottle acted on; declared, confirmed; 590 steps |
| `val-single` | relocate > grasp > pull; every prediction confirmed; declared, confirmed; 1,450 steps | the same; 1,450 steps |

**Where the planning decision changed, and where it did not.** At the first search the two models decide
differently in three of the five cases, and in each of them the earlier model's own trace shows the
prediction or the binding that goes wrong: one relocation planned for two obstructing things
(`val-both-1`, `val-both-2`), and the relocation bound to the thing that does not obstruct (`val-one`). In
`val-neither` and `val-single` both choose the same sequence with the same bindings. The limits were the
same for both in every pair.

**Search effort, side by side** (candidates, generator calls, condition evaluations, solver calls while
planning, executed skills, revisions):

| Case | Earlier model | Revised model |
| --- | --- | --- |
| `val-both-1` | 17, 37, 77, 9; 4 executed; 1 revision | 21, 38, 134, 21; 4 executed; 0 revisions |
| `val-both-2` | 17, 37, 77, 9; 4 executed; 1 revision | 21, 38, 134, 24; 4 executed; 0 revisions |
| `val-one` | 24, 48, 120, 18; 3 executed; 2 revisions (bound reached) | 9, 20, 42, 5; 3 executed; 0 revisions |
| `val-neither` | 5, 13, 17, 1; 2 executed; 0 revisions | 3, 8, 10, 1; 2 executed; 0 revisions |
| `val-single` | 11, 25, 47, 6; 3 executed; 0 revisions | 9, 20, 42, 6; 3 executed; 0 revisions |

The revised model did not get further by searching, observing or trying more. Where both obstruct, the two
models executed the same number of skills and the revised one evaluated more conditions and asked the
solver more often, because it plans both relocations before it moves; that extra effort is not counted as
an improvement. Where one obstructs, it needed less of everything. No bound of the planner and no step
budget was reached by the revised model in any run; the earlier model reached its bound on revisions once.

**Resource limits, apart from the models.** The earlier model's monitor received no perception after its
hundredth check in every run that went past control step 2,000 (the probe, the development episode and
both `val-both` cases): its declared share, sized by its actor for 2,000 steps. Its missing declarations
there are that limit and are not read as a judgement of its skill model. The revised monitor's share was
re-derived by the actor for the limits as they are now (150 per feature), and no request of it was refused.

**False cancels of the monitors.** Both monitors keep one tracked bottle for their displacement rule (the
actor left that rule unchanged). With two bottles in view the tracked one changes from one bottle to the
other, and the monitor reports the difference as a displacement: one `bottle_displaced` cancel in each
two-bottle run of the revised bundle (four of four in validation; none in the development episode) and in
two of the earlier model's. Each interrupted one move and the program went on. This is a defect the
revision did not remove.

## 7. The paired check under the ordering `neutral`

`round5-neutral-val-both-1` (bundle `1b8b9a4a20d3...`: the same files, the one line that names the ordering
differs) repeats `round5-val-both-1`. The same skills, the same number of control steps (2,490), every step
judged as predicted, declared and confirmed; the counts of the search are the same except three more solver
calls. One thing differs: the order of the two relocations is reversed.

Why: in the guided run the first search held two complete sequences, the two orders of the two relocations,
with the same estimate (0.2396) and the same cost. The tie was decided by the order in which the model lists
its candidates (best score first). Under `neutral` that order is not used. **No saving of search by learned
guidance is shown, and none is claimed.**

## 8. The evidence asked for, against the public record

| Link | Reading |
| --- | --- |
| an observed counterexample | yes: in development episode 2 the predicted effect of the first relocation was contradicted by the next observation, and a step that had done what it was sent to do was judged failed; a placed bottle is seen lying afterwards and no check reported it |
| an agent-generated model revision | yes: `changes.md`, part Model (C1 to C8), each change with the rows and frames it rests on; generated from the public records alone. The task named no thing, cause, representation or action |
| a changed planning decision | yes, at the first search, in the three cases where the earlier model's own trace shows the prediction or the binding going wrong (both validation cases with two obstructing things; the case where one of two obstructs), and on the development start. No change where it does not (`val-neither`, `val-single`) |
| execution evidence supporting the revision | by the public record yes: in all seven runs of the revised bundle every predicted fact was confirmed by the next observation and every step was judged as predicted; the bottles are seen standing at their places. The host's evaluation of the task and of the objects is in the host-only report |

Reported apart, as the user asked:

- **Model, execution, monitor.** The sequence and the bindings come from the model's changes. The raised carry is
  one changed line of motion with a parameter the model binds at run time; no run separates the two, so the
  standing bottles are not attributed to the model revision alone. [2026-11-15 09:42: current wording in 10.3: they
  are credited to the model revision and the carry change jointly, until a run separates them.] The declarations in the long runs come from
  the monitor's re-sized request share.
- **More search is not improvement.** Section 6: where both obstruct the revised model searched more and
  executed as many skills as the earlier one; where one obstructs it needed less. Nothing is claimed from
  search effort.
- **Resource limits.** Section 6: the earlier monitor's request share in every run past step 2,000; the
  earlier model's bound on revisions once. None for the revised model.
- **Recovery.** Section 2: one probe, one branch, one run.
- **Parameter adaptation.** The place of a relocation is taken from what stands at the places (the second place
  list entry after a failed step in the probe; the third when the first is occupied), and the carry height
  from what stands near the path.
- **The third criterion of round 4** stays as it was registered ("complete sequences with different estimates
  in one search, the chosen one differing between situations for that reason"). In this round 4 of 49 searches
  held two complete sequences, and in none did their estimates differ. Not met under the registered
  definition. What is new is partial: a search now holds more than one complete plan.

## 9. Limits

- The limits of an episode and of the search were raised for this round. Both models ran under the same ones
  here; nothing of this round is a like-for-like measure against rounds 1 to 4.
- Same-layout perturbations of one task: the same table, cabinet and objects, with a second instance of one
  object class, at other start positions. Five validation cases of four situations: not a rate, and nothing
  about another layout, object class or task.
- Starts in which the two like objects overlap in the camera image were kept out of the cases by a rule fixed
  before any episode. Perception of overlapping like objects was not tested.
- The situations and the positions in them are the operator's. In the situation with two obstructing objects
  the second straight carry of the earlier model passes about 1 cm from the place of the first; another
  arrangement need not produce that.
- The earlier model's outcome where one of two like objects obstructs follows from which of the two its
  perception scores higher (0.953 against 0.949 on that start). One start of that situation was run.
- The recovery probe is an intervention of the host and one run. It exercises one branch: a carried object
  that leaves the hand and ends standing.
- A defect the revision did not remove: both monitors keep one tracked bottle for their displacement rule and
  raise a false `bottle_displaced` cancel when two bottles are in view (section 6). [2026-11-15 09:42: read as an observed
  shortfall and a substantive gap; the counts per bundle and per run are in 10.6.]
- The revised model's own `expected_outcomes.md` names starts where it expects to fail (a bottle lying in the
  volume, three bottles, an object its perception prompt does not return). None of them was run.

## 10. Current assessment (2026-11-15 09:42 CST, as agreed with the user; public part)

This section is the current reading of the round. On 2026-11-15 the user gave six points of refinement to the
operator's assessment at 09:20 CST and agreed with the revised assessment at 09:35, asking that it be made the
current assessment in the reports and the project documents (both messages in full in
`docs/agents/agent-b.md` B-0070; PROJECT.md D50). Sections 1 to 9 stand as compiled and hold the facts. Where they
word a point otherwise than this section, this section is current; 10.8 lists those places. As everywhere in this
file, only what the public record shows is said here: the benchmark's criterion step by step, the measurements of
the objects and the counts that rest on them are in the host-only report, in its section 10.

### 10.1 Conclusion

*Note, 2026-11-15 10:01 CST: the central conclusion is now worded as in 11.1 (two changes of wording, listed there).*

The user's wording, with the one sentence on the monitor that the user agreed to add:

> Round 5 provides a concrete, bounded demonstration that an agent can revise its skill representation from
> execution counterexamples, and that an unchanged planner can use the revision to improve decisions on unseen
> starts within the tested setting. Local benefits were observed, with some outcome improvements jointly
> attributable to model and execution changes. The revision was not applied consistently across the system: the
> monitor still tracks a single object and raised false cancels when two were in view. Reliability across learning
> sessions, broader transfer, the benefit of learned plan estimates, search scalability and amortized cost remain
> unestablished.

The objective it is read against, in the user's words: "We are building an agent that learns and revises reusable
skill models, uses them for planning and composition, and checks execution against observations. Learned
capability estimates improving plan selection are one important part of that objective. They are not the sole
criterion for whether the project has made progress."

### 10.2 Demonstrated, each claim on its own

1. **Revision from execution evidence.** One actor session (0007) read the public records of four runs of its own
   model and changed how the model represents the scene: the bottle, one tracked fact, became a list with a count.
   It was given no cause, formula, representation or action. It was told, truthfully and as the user's instruction
   required, that the number and the arrangement of things can vary. The counterexample behind the structural
   change came from one of the four runs (development episode 2).
2. **Usable by explicit search.** The planner's code is that of 0.8.0. From the revised facts, candidates, bindings,
   conditions and effects it produced different plans at the first search in the three validation cases where the
   earlier model's own trace shows a prediction or a binding going wrong, and on the development start; and the
   same plans in the two control cases. Both bundles ran under the same registered limits. The earlier model had
   five skills in a sequence available as well and still planned three at its first search in every run with two
   obstructing objects: the longer plan comes from the revision, and the raised limit made room for it.
3. **Composition.** The planner used the same relocation skill twice in one sequence, each instance bound to a
   different object (relocate > relocate > grasp > pull), in all four runs of the revised bundle with two
   obstructing objects.
4. **Checked against observation.** In all seven runs of the revised bundle every predicted fact was confirmed by
   the next observation and every step was judged as predicted. The same check is what exposed the counterexample
   in the earlier model's run.
5. **Controls preserved.** In `val-neither` and `val-single` both bundles chose the same sequence with the same
   bindings, declared at the same step and ended at the same step.

**The third criterion of round 4 stays as registered and is not met under its registered definition** (sections 7
and 8): of the 49 searches of the round, four held more than one distinct complete sequence, and in none did their
estimates differ. Points 2 and 3 are demonstrated apart from it: the model is usable by explicit search, and it
composes. What is unproven is whether learned estimates improve the selection among complete alternatives, or
reduce the cost of search as the problem grows.

### 10.3 Observed benefits on the tested cases, by what each is credited to

The task is more than the drawer. The user's requirement, handed to the actor word for word, is part of it:
"Complete the requested task while avoiding unintended toppling, dropping, or damage to other objects. Controlled
relocation is allowed when needed, provided objects are handled and placed stably." Effects on other objects are
therefore part of the outcome. By the public record:

| Observed | Earlier bundle | Revised bundle | Credited to |
| --- | --- | --- | --- |
| `val-one`: the bottle the relocation is bound to | the one outside the path; relocated three times; the planner ends on its bound of revisions; the goal check never held | the one in the swept volume; relocated once; the other not acted on; the goal check held | the model revision |
| Contradicted predictions, five validation cases | 5 (1, 1, 3, 0, 0) | 0 | the model revision |
| Revisions of the plan during the run, five validation cases | 4 (1, 1, 2, 0, 0); the bound reached once | 0 | the model revision |
| Both obstruct: the plan of the first search | one relocation for two things | both relocations, each bound to one bottle | the model revision |
| Both obstruct: the bottle placed first, after the second carry | seen lying in two of three runs (development episode 2, `val-both-1`), standing in the third (`val-both-2`) | seen standing; the effect predicting that every placed bottle still stands was confirmed in each of the four runs | **the model revision and the carry change jointly**, until a run separates them |
| Completion declared, runs longer than 2,000 steps in which the goal check held | none of 4 (the probe, development episode 2, `val-both-1`, `val-both-2`) | 4 of 4 (development episode 3, `val-both-1`, `val-both-2`, the neutral repeat) | neither model: the monitor's request share against the raised step limit |
| The two control cases | sequence, bindings, declaration and length | the same | preserved |

- **Where both obstruct, the earlier bundle's goal check also held**, after the same number of executed skills,
  through a revision of its plan during the run. What the revision adds there is the correct prediction and,
  jointly with the carry change, the standing bottle.
- **The declarations are not counted for the skill model.** The earlier monitor's share, sized by its actor for
  2,000 steps, ran out near step 2,000 under the raised limit. The revised monitor's share was re-derived by the
  actor for the new limit.
- Whether the task was completed by the benchmark's criterion, the measurements of the objects and the count of
  cases that meet the user's requirement are the host's evaluation and are in the host-only report.

These are observed benefits on the tested cases. Their robustness, their generality and their cost-effectiveness
are unknown.

### 10.4 Declaration and episode end, kept apart from the goal

*Note, 2026-11-15 10:01 CST: 11.3 gives the same steps for all fourteen runs, with the monitor's perception requests
beside them.*

Reaching the benchmark's goal sooner is one thing; declaring completion, and the episode ending for that reason,
is another. The step at which the benchmark's own criterion first held is the host's measurement and is reported,
beside the numbers below, in the host-only report. In the public record the planner observes the goal at its last
observation, which is the episode's end, so the public record holds no earlier goal time of its own. Control
steps, by the public record:

| Case | Bundle | Completion declared | Episode ended |
| --- | --- | --- | --- |
| development start, both obstruct | earlier | no | 2,827, program end |
| | revised | 2,480, confirmed at 2,490 | 2,490, declared |
| `val-both-1` | earlier | no | 2,796, program end |
| | revised | 2,480, confirmed at 2,490 | 2,490, declared |
| `val-both-2` | earlier | no | 2,782, program end |
| | revised | 2,440, confirmed at 2,450 | 2,450, declared |
| `val-one` | earlier | no; the goal check never held | 2,090, program end after the planner's bound on revisions |
| | revised | 1,440, confirmed at 1,450 | 1,450, declared |
| `val-neither` | both | 580, confirmed at 590 | 590, declared |
| `val-single` | both | 1,440, confirmed at 1,450 | 1,450, declared |

- The revised bundle's episodes with two obstructing objects are 306 to 337 steps shorter because its monitor
  declared and the earlier one did not. That is the request share of 10.3, a resource limit on the earlier
  bundle's side.
- **Episode lengths are not times to the goal, and no claim of reaching the goal sooner is made from them.**

### 10.5 Search and resources

- Both frozen bundles ran under the same registered limits, so the comparison within the round holds. Nothing here
  is a like-for-like measure against rounds 1 to 4.
- Candidates, generator calls, condition evaluations and solver calls while planning, revised against earlier
  (section 6). Both obstruct: 21, 38, 134, 20 to 24 against 17, 37, 77, 9 to 10, with four executed skills each.
  One of two obstructs: 9, 20, 42, 5 against 24, 48, 120, 18. `val-neither`: 3, 8, 10, 1 against 5, 13, 17, 1.
  `val-single`: 9, 20, 42, 6 against 11, 25, 47, 6.
- More search is not counted as an improvement, and none is claimed from search effort. The round does not
  establish search scalability: the revised model's search grew with the second object, and the actor's own
  `expected_outcomes.md` names three bottles as a start it expects to fail.

### 10.6 An observed shortfall: the monitor's identity errors

The actor's first lesson reads "A fact named in the singular hides the second thing: represent every instance the
perception returns." It applied this to the model's facts, candidates, effects and checks, and to one rule of the
monitor (a lying bottle is judged on every candidate). It wrote that it left the monitor's tracking and
displacement rule unchanged. That rule keeps one tracked bottle; with two in view the tracked one changes from one
bottle to the other, and the change is reported as a displacement.

| `bottle_displaced` cancels of this kind | Earlier bundle | Revised bundle |
| --- | --- | --- |
| Two-bottle validation runs | 2 of 4 runs: `val-both-2` at step 1,880, `val-neither` at 100 | 4 of 4 runs: `val-both-1` at 1,960, `val-both-2` at 1,720, `val-one` at 600, `val-neither` at 100 |
| Neutral repeat of `val-both-1` | not run | 2, at steps 2,000 and 2,400; the second coincides with the cancel at the drawer's stop |
| Development episode with two bottles | none | none |

- In `val-neither` both monitors raised it at the same step: the defect is inherited from the earlier monitor, not
  introduced by the revision.
- Each cancel interrupted one move and the program went on.
- Why the revised bundle shows it in more runs is not traced. The cancels at steps 600 and 1,960 fall before the
  earlier monitor's perception ended, so that limit does not explain the difference.
- It is an observed shortfall of the revised system and a substantive gap, not an unknown: the structural lesson
  was not applied consistently across the system.

### 10.7 Limits, the revision and its cost

- **One learning session.** Whether another actor session, from the same records, would produce the same repair is
  not known.
- **One task, one layout, one object class.** Five validation cases of four situations: counts, not rates.
  Same-layout perturbations; no cross-layout or cross-task claim.
- **What the seven runs of the revised bundle are.** One development run from the start whose earlier-model record
  the actor had been handed; five validation runs on starts it had not seen; one repeat of a validation start under
  the neutral ordering. Independent validation starts: five, two of them with two obstructing objects.
- **The counterexample was targeted.** The situation was chosen by the operator to stress the model. That is
  legitimate mechanism testing. It does not establish how often the failure occurs naturally (section 9: another
  arrangement need not bring the second carry so near the first place).
- **One start for the one-obstructor contrast.** In `val-one` the earlier model's choice turned on perception
  scores of 0.953 against 0.949.
- **No run separates the model revision from the carry change.**
- **Not reviewed.** This report was compiled by the operator. Agent A has not reviewed the round.
- **What the hand-over changed, in three parts reported apart (section 4).** A structural change of the model: 15
  functions added and 12 changed on the model's side. One line of motion in the execution, the carry height with a
  parameter the model binds at run time: 3 functions changed, two of them only to pass and record the parameter;
  and a report-only end check. Three changes of the monitor. 71 of 88 functions are unchanged. It is not accurate
  to say that the revision left the program untouched.
- **Cost.** The session charged 491,861 tokens, about a tenth of the allowance of 5,000,000. The round also took
  the operator's framework work (0.9.0), sixteen reset-only audits, seven probes and fourteen simulator runs. The
  learning cost is substantial and no amortized benefit has been measured: cost-effectiveness is open.

### 10.8 What this section changes in the wording of sections 1 to 9

- **Section 8**, "the standing bottles are not attributed to the model revision alone." Current wording: they are
  credited to the model revision and the carry change jointly, until a run separates them.
- **Sections 5 and 6** give "control steps" for each run. Those are episode lengths, not times to the goal (10.4).
- **Sections 6 and 9**, "a defect the revision did not remove." Current reading: an observed shortfall and a
  substantive gap, with the counts per bundle and per run in 10.6.
- **Sections 6, 7 and 8** say that more search is not improvement and that the third criterion of round 4 is not
  met. Both stand. They do not state what 10.2 states: that use by explicit search, and composition, were
  demonstrated.
- **Section 2** (the recovery probe) is not touched by this assessment.

## 11. Correction and restatement, 2026-11-15 10:01 CST: the primary outcome, the central conclusion, the outcomes reported apart (public part)

On the user's follow-up of 2026-11-15 09:49 CST (in full in `docs/agents/agent-b.md` B-0072; PROJECT.md D51).
Sections 1 to 10 stand as written and dated. This section is current where it words a point otherwise: the central
conclusion (11.1), what the primary outcome is and which part of it this file can show (11.2), declaration and
episode end of every run with the monitor's perception beside them (11.3), the difference between "acceptable
under the reference" and "no physical contact" (11.4), and what is demonstrated against what is unproven (11.5).
As everywhere in this file, only what the public record shows is said here. The outcomes that are withheld (the
benchmark's criterion, the host's evaluation of the objects and the counts that rest on them) are in section 11 of
the host-only report and were told to the user in chat.

### 11.1 The central conclusion

The user's wording of 09:49:

> Round 5 provides a concrete, bounded demonstration that an agent can revise its skill representation from
> execution counterexamples, and that an unchanged planner, under the same registered limits, can use the revision
> to improve decisions on unseen starts within the tested setting. Local benefits were observed, with some outcome
> improvements jointly attributable to model and execution changes. The revision was not applied consistently
> across the system: the monitor still tracks a single object and raised false cancellations when two were in
> view. Reliability across learning sessions, broader transfer, the benefit of learned plan estimates, search
> scalability and amortized cost remain unestablished.

It differs from 10.1 in two places: "under the same registered limits" is added after "an unchanged planner", and
"false cancels" reads "false cancellations". 10.1 keeps the wording agreed at 09:35.

### 11.2 The primary task outcome, and which part of it this file can show

The user's words: "Our primary task outcome is completion while satisfying the user's requirements, including
avoiding adverse effects on other objects. Controlled relocation is allowed. LIBERO's drawer-opening success flag
is one component of the outcome."

Four things are reported apart for every run:

- **A. Benchmark completion**: the benchmark's own criterion of the task at the end of the episode. One component
  of the outcome. It is the host's and is withheld from this file.
- **B. Completion satisfying the registered object-protection criteria: the primary outcome.** A, and the host's
  object evaluation, under a reference registered before the runs were scored, finds no effect against the user's
  requirement on any object. A controlled relocation is acceptable under it. It is the host's and is withheld
  from this file.
- **C. Completion declaration**: whether and when the bundle's monitor declared, and for a missing one whether a
  judgement or a resource limit is the reason. Public.
- **D. Episode end**: the control step and the reason. Public.

Beside C and D the public record holds the bundle's own readings: its goal check at its last observation, and
what its perception saw of the other objects (10.3). Those are the bundle's readings. They are not the benchmark's
criterion and not the host's object evaluation, and this file does not put them in their place.

### 11.3 Declaration and episode end of the fourteen runs

Control steps, by the public record. A monitor's perception requests are counted for one of its two features; the
other has the same numbers.

| Case | Bundle | Monitor's perception requests: granted, refused by its declared share | C. Completion declared | D. Episode ended |
| --- | --- | --- | --- | --- |
| recovery probe (development episode 1) | earlier | 100, 15 | no | 2,301, program end |
| development start, both obstruct | earlier (development episode 2) | 100, 41 | no | 2,827, program end |
| | revised (development episode 3) | 125, 0 | 2,480, confirmed at 2,490 | 2,490, declared |
| `val-both-1` | earlier | 100, 39 | no | 2,796, program end |
| | revised | 125, 0 | 2,480, confirmed at 2,490 | 2,490, declared |
| | revised, neutral ordering | 125, 0 | 2,480, confirmed at 2,490 | 2,490, declared |
| `val-both-2` | earlier | 100, 39 | no | 2,782, program end |
| | revised | 123, 0 | 2,440, confirmed at 2,450 | 2,450, declared |
| `val-one` | earlier | 100, 4 | no; the bundle's goal check never held | 2,090, program end after the planner's bound on revisions |
| | revised | 73, 0 | 1,440, confirmed at 1,450 | 1,450, declared |
| `val-neither` | earlier | 30, 0 | 580, confirmed at 590 | 590, declared |
| | revised | 30, 0 | 580, confirmed at 590 | 590, declared |
| `val-single` | earlier | 73, 0 | 1,440, confirmed at 1,450 | 1,450, declared |
| | revised | 73, 0 | 1,440, confirmed at 1,450 | 1,450, declared |

- **Declared, over the five validation cases: earlier bundle 2, revised bundle 5.** Every declaration was
  confirmed.
- **A missing declaration for a resource limit is kept apart from a judgement.** The earlier monitor declares a
  share of 100 perception requests per feature, sized by its actor for 2,000 steps. In every run longer than that
  its requests were refused from its 101st check, and each of those checks is recorded as without input. In the
  four such runs in which the bundle's own goal check held at the end (the probe, development episode 2,
  `val-both-1`, `val-both-2`) the missing declaration is that resource limit. It is not counted as a judgement
  error of the monitor and not counted for or against a skill model.
- **The judgement errors of the monitors that the public record shows are the false cancellations of 10.6**,
  which stand as counted there. They are not a resource limit.
- **These are counts on five cases of four situations of one task and one layout. They are not an estimate of a
  general success rate.** The development pair and the neutral repeat are in the table and in no count.

### 11.4 "Acceptable under the reference" is not "no physical contact"

The host's object evaluation judges the poses of the objects against a registered reference. A run that it accepts
is not thereby a run without contact: an object can be touched and stay within the reference. The host-only
report keeps the two apart, run by run. This file claims the absence of contact for no run. The public record
holds no contact data; it holds what the bundle's own perception saw (10.3).

### 11.5 Demonstrated, and unproven

Three things are demonstrated, each on its own (10.2, points 1 to 3): a revision of the representation from
execution counterexamples; use of the revised representation by explicit search, with the planner's code unchanged
and under the same registered limits for both bundles; and composition, the same relocation skill twice in one
sequence with different bindings. One thing is unproven: that learned estimates improve the selection among
complete alternatives, or lower the cost of search as the problem grows. **The third criterion of round 4 stays
as registered and is not met under its registered definition** (section 7: of 49 searches, four held more than one
distinct complete sequence, with equal estimates).
