# Validation requirements for the hand-over of session 0010

Each item names a finding (F#, review.md) or a hypothesis, the run that would show it right or wrong, and what the
record of that run would hold in each case. The fields named are those that skill_guide §8 says a record keeps:
- `trace/search.jsonl`: candidates with their condition status and evidence, predicted facts, chosen sequence,
  executed steps, revisions, counters;
- `digest.md`;
- the monitor's `trace/monitors.jsonl`;
- the program's printed lines.

"This hand-over" means bundle C (hash 2912584f…) unchanged. Where an item needs a changed model, it says which entry
changes and leaves the change open. I decide nothing about which runs are made.

## V1. The step budget in the start "bottle moved into the path during the grasp" (F1)
- **Run:** this hand-over, from the 0045 start (bottle B (0.4652, −0.0609) in the volume, bottle A (0.5551, 0.368)
  outside), guided ordering. The scene must move A into the path during the first grasp, as in 0039/0045. Several
  runs, because the scene's move is not controlled.
- **Read:**
  - the `at_step` of each executed step;
  - the relocate_bottle binding of the search after the first grasp: `place_x`, `place_y`, `lift`, `yaw`;
  - `steps_left` at each search;
  - the pull's end text ("budget", "cancelled by the monitor", "stalled");
  - the verdict of `drawer_opening`.
- **F1 right:** as in 0039/0045:
  - the relocation from the bar takes > 1250 steps;
  - pull_drawer is chosen with fewer than about 250 steps left and ends "budget";
  - `drawer_opening` is contradicted;
  - no declaration.
- **F1 wrong:** the relocation takes ≤ 1250 steps and the goal is declared before 3000.
- **Hypothesis "the raised carry to (0.66, 0.31) costs the extra 150-200 steps":**
  - right: the binding shows place (0.66, 0.31) with `lift` above 0.14, and the step cost is ≥ 1300;
  - wrong: an unraised relocation from the bar to (0.61, 0.25) in the same run type (as 0042: 1148 steps) costs
    the same.
- **A changed model** (a condition reading `steps_left` on pull_drawer or on the head of a sequence; `cost_steps`
  per hand start):
  - right: no pull_drawer step is executed with fewer steps left than a pull needs, and the planner ends with a
    stated reason instead of two contradicted pulls;
  - wrong: a pull is still executed that sends no control step (control_steps equal to the pull's `at_step`, as in
    0045 step 2911).

## V2. Which solver seed made the relocation from the bar available (F5, M1, lesson 1)
- **Run:** the same as V1. Several runs, both orderings.
- **Read:** in search.jsonl at the search after the first grasp, the relocate_bottle candidate's evidence
  "neck IK seeds: …", the fallback count (`STATE["ik_fallbacks"]` printed lines), and `solver_calls_planning`.
- **M1 is what made it available:** the evidence reads "observed: no answer, start: answered" (or "…, none: answered").
  The relocation then reaches its pre-grasp (no "pre-grasp not reached").
- **M1 not needed:** "observed: answered". The 0038 failure was then not decided by the seed (another pose, or
  the solver does not repeat).
- **Lesson 1 refuted:** a pose answered only from a fallback seed whose execution from the bar stops at
  "pre-grasp not reached" or "grasp pose not reached".
- Also check: fallback calls ≤ 24, and planning solver calls (26 in 0046) stay far below 120.

## V3. Cached solver answers across arm configurations (F5, hypothesis)
- **Run:** a start where the same neck pose (to 1 mm) is asked first from the start pose and again with the hand
  at the bar. For example, the scene returns a bottle to an emptied origin, as in 0037/0038 at 2.4 mm.
- **Read:** the neck IK seed text, which shows "cached" when the answer came from the cache, and the outcome of
  the relocation.
- **Right (a risk):** a cached answer is used from the bar, and the motion fails or the margin printed differs
  from a fresh solve.
- **Wrong:** cached answers from the bar always execute.

## V4. A bottle lying in the swept volume (F2, F3b)
- **Run:** this hand-over, from a start where a bottle lies inside the volume at the start, or where the scene
  topples one there (0047 start: (0.4656, −0.0646) and (0.5593, 0.3602)).
- **Read:**
  - facts `bottles` (`lying`, `in_sweep`) and `bottles_in_sweep`;
  - relocate_candidates' printed lines;
  - the revision request of the account;
  - monitors.jsonl `feature.bottle` refs at the checks after the topple: whether the thing is listed as "lying",
    "other" or not at all, and its point count and size.
- **F2 right:** no sequence, and no "relocate_candidates: no candidate …" line.
- **F2 wrong:** a reason is printed, or a sequence is found.
- **F3b right:** the monitor lists the thing as "other" or not at all, and raises no `bottle_lying`. Its size or
  point count then falls outside the monitor's gates (`lying_min_horiz` 0.08, `bottle_min_points` 300,
  `lying_max_mz` 0.035).
- **F3b wrong:** `bottle_lying` is raised once and confirmed.
- **Whether a lying bottle at about (0.37, 0.01) blocks the drawer** (path_clear "or lies"): this needs a model
  that offers the pull or a lying-bottle skill.
  - Read: `drawer_opening` at the pull's end and the bottle's position after.
  - Right: the pull stops short or moves the bottle.
  - Wrong: it reaches 0.147 with the bottle unmoved.

## V5. The monitor cancels for a scene move (F3a)
- **Run:** this hand-over, from the 0048 start (bottle at (0.5739, 0.339)), where the scene moves a bottle less
  than 0.25 m while the robot acts. Several runs, to catch a cancel during `close_gripper` or a pull segment.
- **Read:**
  - monitors.jsonl `bottle_displaced` events (step, `hand_near_when_it_left`);
  - the model's `changes` (`by`, `hand_d`);
  - which action the cancel interrupted (printed "move …" / "gripper …" lines, grasp `reading`);
  - the step's judgement.
- **Right (the disagreement matters):** a cancel lands on a close or a pull segment and the step fails or
  deviates, while the model says "scene".
- **Wrong (harmless):** as in 0048, every such cancel is absorbed by a retried move and the step is as_predicted.

## V6. `on_cancel` is inert (F4)
- **Run:** a start where a bottle enters the drawer's path during the pull (never seen in /work).
- **Read:** monitors.jsonl `bottle_in_drawer_path` with cancel; pull_execute's returned status and evidence
  ("pull ended: cancelled by the monitor"); the step's judgement and its reason.
- **F4 right:** the status is `done`, and the step is judged failed only through a contradicted `drawer_opening`
  (or as_predicted if the opening was already ≥ 0.135).
- **F4 wrong:** the record shows the declared `on_cancel` "failed" applied.
- **In the same run** (never tried): relocate_bottle from a pitched hand at an open drawer.
  - Read: `holding_handle` and `ee` verdicts (hand_released), `drawer_opening` before and after (whether the
    drawer is dragged), and the relocation's step cost.

## V7. The raised carry inside 0.07-0.095 m (F6, M4, lesson 3)
- **Run:** this hand-over, from the 0046 start (two bottles in the volume, (0.465, −0.0386) and (0.3978, 0.0144)),
  or any start with a standing bottle 0.07-0.095 m from the carry path.
- **Read:** the binding's `lift` and the "carry raised to …" evidence; `changes` of the passed bottle; the solver
  calls for the raised end.
- **M4 right:** `lift` > 0.14 and the passed bottle is unchanged.
- **M4 wrong:** `lift` 0.14, or the passed bottle moves or lies.
- **Lesson 3 refutation:** a run with the old 0.07 threshold from the same start (a changed `CARRY_CLEAR`). It
  would need an unraised carry that leaves the bottle standing while the raised one fails (no IK at the raised
  end, or a topple). Not in /work.

## V8. Places never tried (M3, place_tried, place_clear)
- **Run:** a start where (0.61, 0.25) and (0.66, 0.31) are occupied or unreachable.
- **Read:** the bound place; place_tried `unknown`; completion; `placed` verdict; `changes`.
- **Right:** (0.58, 0.27), (0.68, 0.22) or (0.57, 0.35) is bound and the bottle stands within 0.03 m.
- **Wrong:** completion fails, or a thing is attributed to the robot.

## V9. Joints after a relocation within a search (F7)
- **Run:** any start where a sequence composes relocate_bottle followed by another skill with a solver condition
  (0046 search 0: two relocations).
- **Read:** the second skill's reachable evidence (seed text) in the search, against the same check after the
  first relocation executed.
- **Right:** the in-search check used the pre-relocation joints and differs (answer or margin) from the check
  made after it.
- **Wrong:** they agree in every run.

## V10. Monitor request budget (F10)
- **Run:** any run that lasts past step 2900 and reaches the goal.
- **Read:** monitors.jsonl `missing_input` at the last checks; the number of checks; whether `declare_done` is
  confirmed.
- **Right (a risk):** the last checks are invalid and the episode is not declared.
- **Wrong:** declared within 150 checks.

## V11. Scene/robot attribution radius (S1, ATTRIB_R 0.20)
- **Run:** starts where the scene moves a bottle while the hand passes 0.20-0.26 m from it (0041 and 0042 had
  0.2593 m).
- **Read:** `changes` (`by`, `hand_d`), deviations, and the frames of the move.
- **Right:** a scene move with `hand_d` < 0.20 is labelled "robot" and the step is judged deviated. A false
  deviation would then lead to a revision.
- **Wrong:** every scene move stays "scene".

## V12. Re-grasp variant (grasp_handle.variant_tried, depth for 'regrasp')
- **Run:** a start where the first grasp fails or the drawer is open at the start.
- **Read:** the bound variant, `t`, `holding_handle`, `grasp_depth` against −0.003, and whether the drawer is
  pushed back (`drawer_opening` before and after).
- **Right:** held, with depth within 5 mm.
- **Wrong:** not held, or the drawer moves back.

## Already shown by the records (no run needed)
- M5: "execution done" appears in the accounts of 0039-0048.
- S4/S1/S5 hold in bundles B and C: 0038, 0039, 0045, 0047 show `moved` without the re-occupied origin, scene
  attribution, and ee confirmed.
