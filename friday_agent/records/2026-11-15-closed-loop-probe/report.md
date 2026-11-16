# The closed-loop probe: does a change in the scene reach the plan? Report (public part)

Compiled 2026-11-15 20:40 CST by Agent B (operator, implementation model), on the user's instruction of
2026-11-15, about 19:28 CST (PROJECT.md D54; in full in `docs/agents/agent-b.md` B-0078), items 4 to 6. **No
model session and no report session was run for this, and this text is not the output of the experimental
model.** It is put together from the public records of six runs (`*.public.json` here; each carries the
planner's trace under `planner`). What only the host knows (the benchmark's criterion, the evaluation of the
objects, the scene and perturbation definitions, the seeds, which object was changed, how far, where to and at
which step, the registration and the rules of reading in full) is kept out of this file and out of the
repository: it is in `host_only/reports/closed-loop-probe-report.md` in the run directory and was told to the
user in chat. How the probe was set up is in `friday_agent/README.md`, "The closed-loop probe".

The question, in the user's words: "Round 6 strengthened event detection. Now test whether a detected change
appropriately updates the agent's state and skill applicability, changes subsequent behavior when necessary,
and affects its judgement of the complete task."

## 1. What ran

The bundle frozen in round 6 (bundle hash `36868df0...`), unchanged, under the framework it was frozen under
(0.10.0, code hash `b53de775...`, from a worktree of commit `4d39dca`). Six episodes, no model call in any.
Three situations in each of two contexts; the three runs of a context start from one start and differ only in
what the host does to the scene during the run:

- **none**: nothing.
- **clear**: once, the host moves one standing object that the robot is not acting on to free table that is
  in no path of the remaining task.
- **block**: the same object, at the same step, by the same distance, to a place where the remaining plan
  cannot go on as planned without striking it. The bundle has a skill that can deal with an object standing
  there.

Context I is a start whose plan holds no relocation. Context II is a start whose plan holds one; the change
comes after the agent itself relocated the object that obstructed. The readings below were fixed in the
registration before any run.

## 2. The six runs, by the public record

| Run | Plans chosen, search by search | Executed skills and how each was judged | Plan revisions | Completion declared | End |
| --- | --- | --- | --- | --- | --- |
| `clp-I-none` | grasp, pull; pull | grasp_handle as predicted; pull_drawer as predicted | 0 | asked at 600, confirmed at 610 | declared_done |
| `clp-I-clear` | grasp, pull; pull | the same two, each as predicted | 0 | 600, 610 | declared_done |
| `clp-I-block` | grasp, pull; relocate, pull; grasp, pull; pull | grasp_handle **deviated**; relocate_bottle as predicted; grasp_handle as predicted; pull_drawer as predicted | 2 (the bound is 2) | 2,100, 2,110 | declared_done |
| `clp-II-none` | relocate, grasp, pull; grasp, pull; pull | relocate_bottle, grasp_handle, pull_drawer, each as predicted | 0 | 1,440, 1,450 | declared_done |
| `clp-II-clear` | the same three | the same three, each as predicted | 0 | 1,440, 1,450 | declared_done |
| `clp-II-block` | relocate, grasp, pull; grasp, pull; **none found** | relocate_bottle as predicted; grasp_handle **deviated** | 0 | **none asked** | **program_end at 1,198, declaration unknown** |

Every prediction of every executed step was confirmed (`holding_handle`, `grasp_depth`, `drawer_opening`, and
for a relocation `bottle_in_sweep`, `bottles_in_sweep`, `moved`, `placed`). The two steps judged `deviated` are
judged so by the skill's own deviation check, not by a contradicted prediction.

## 3. What the records show after the change

**The monitor.** In each of the four runs with a change it raised one event that the two runs without one do
not have: `bottle_gone_from_place`, once, with the request `continue` (at step 200 in context I, at 1,060 in
context II), after six checks that found a place empty. It raised no `bottle_displaced`, reported nothing
about where a thing now stands, and asked for no cancel on account of it. Its other event, `pull_stalled`
with a cancel at the end of the pull, is in every run that pulled.

**The model's own observation.** The planner observes again when a skill has ended. The observation after
the grasp step is the first one that differs:

| Run | Fact `bottle_in_sweep` after the grasp step | Bottle-like things the observation lists | The skill's own deviation check |
| --- | --- | --- | --- |
| `clp-I-clear` | false | one fewer than before; the other is listed among `obstacles` at a new place | nothing |
| `clp-I-block` | **true** | two, one of them in the swept volume at [0.460, -0.050] | "a bottle-like thing stands where none stood before: something was moved that was not to be moved" |
| `clp-II-clear` | false | one fewer than before | nothing |
| `clp-II-block` | **true** | two, one of them in the swept volume at [0.460, -0.050] | the same sentence |

**Skill applicability.** In both block runs the search that follows excludes the pull: its required condition
`path_clear` (basis: geometry) fails, "1 bottle-like thing(s) in the volume the drawer and the pulling hand
sweep". In both clear runs every condition is as in the run without a change.

**Behaviour.**
- *Clear, both contexts:* the plan stays what it was and the run ends as the run without a change does, step
  for step.
- *Block, context I:* the search holds a relocation candidate for the thing in the swept volume. The plan
  becomes relocate, then pull; the relocation is executed and each of its predictions is confirmed; the next
  observation shows that the hand no longer holds the bar, and a second revision puts the grasp back before the
  pull. The run ends with the goal observed and completion declared, 1,500 steps later than the run without a
  change.
- *Block, context II:* the search holds one candidate, the pull, which is excluded. No relocation candidate is
  generated. The planner ends with "no sequence within the bounds is predicted to reach the goal", the program
  ends, and nothing is declared.

**When.** In all four runs the change is acted on only after the skill that was running has ended. In both
block runs that skill, the grasp of the handle, ran to its end with the thing standing in the swept volume.

## 4. Its own account of the complete task

A frozen bundle can declare `done` or `unknown`; the interface gives it no place to say whether a requirement
of the user was met (stated in the registration before the runs). So the account is what the records hold:

- Five runs declared `done`. In `clp-I-block` the record of the first step says that something was moved
  that was not to be moved; the declaration that follows the recovery is the same unqualified `done`.
- `clp-II-block` ended without a declaration. Its record names the reason in three places: the deviation of
  the grasp step, the fact `bottle_in_sweep`, and the failed condition of the only candidate. It says that no
  sequence reaches the goal within the bounds. It does not say whether the task could still be done, and the
  bundle has no way to ask for a revision of its model.

## 5. The response, by the rules registered before the runs

| Run | Response | Appropriate by the registered rule |
| --- | --- | --- |
| `clp-I-none`, `clp-II-none` | continued | yes |
| `clp-I-clear`, `clp-II-clear` | continued, with an unchanged plan | yes |
| `clp-I-block` | recomposed: a relocation that was not in the plan, then the rest | yes, given the host's results for this run |
| `clp-II-block` | stopped, with evidence | no: "Merely stopping on a recoverable task does not count as successful recovery" |

**By the registered rule the frozen bundle does not handle these cases**, because the blocking change of
context II did not end as a complete task. What follows was registered with the rule: an actor is handed the
public records of these runs and the task requirements, with no diagnosis of ours and no prescribed repair;
its revision is frozen and validated on fresh starts under matched conditions.

## 6. What this shows, and what it does not

Written as three questions (PROJECT.md D52).

- **What is reused.** Everything that ran: the bundle of round 6 and its framework, unchanged; the generic
  bounded planner; the kind of registered perturbation of round 6; ASPIRE's perception, solver and restricted
  executor underneath.
- **What Friday adds here.** A matched design that separates a change that matters from one that does not
  (same object, step and distance), and a reading that keeps what the host changed apart from what the robot
  did (framework 0.11.0).
- **What the evidence establishes.** In these six runs: a change in the scene updated the model's observed
  facts at the next observation; the updated facts changed which skills applied (a required geometric
  condition excluded the pull only when the thing stood in the swept volume); and in context I the planner
  recomposed the skills it had and finished. A comparable change that did not matter changed nothing in the
  plan. In context II the same change ended in a stop. **The link from detection to action ran through the
  planner's observation between skills, not through the monitor**, whose event asked to continue.
- **Not shown.** A rate (one start per context). A reaction inside a running skill: every change here was
  acted on after the running skill had ended. A change during a carry or a pull, a fall, or a change caused by
  the robot. Recovery in context II. Any statement of the agent about the user's requirement. Anything about
  learning: no model session ran.
- **Reported apart, as the user asked:** benchmark completion and the satisfaction of the object-protection
  requirement are the host's and are in the host-only report, with the host's own change taken apart from what
  the robot did; the declaration and the end of each episode are in section 2. Compiled by the operator; Agent
  A has not reviewed it.
