# Assumptions of the hand-over (session 0019)

Read against the runs of my session-0018 hand-over: M (drawer 0132-0137, 0141, 0143, 0145, 0147, 0149, 0151; bottle 0138, 0139, 0153, 0155; framework as it was then) and N (drawer 0156-0158, bottle 0159; framework as it is now), beside K/766710ef (the 0017+operator package, same days: drawer 0140-0150 even, bottle 0152, 0154).
**verified** = a record shows it (task, episode, step, value); **hypothesis** = the records agree, none shows it. A1-A37 stand as before; A41-A44 are confirmed or not touched (status below).

## Earlier assumptions against the new runs
- **A38 (recheck of the place before the carry).** Confirmed for its verdict; its put-back failed (A46).
  - **verified**: drawer 0151/0156 step 485: `place_recheck` invalid ("a standing bottle-like thing at [0.5996, 0.2254] (body gap < 0.01); 10 cell(s)"): the scene had put the other bottle on the place (0.6, 0.23) (monitor `bottle_displaced` 420). K 0150 (no recheck) had the same start and the carry was refused.
  - **verified**: quiet rechecks valid: drawer 0157/0158 step 493, bottle 0159 step 476 (no false alarm in N/M).
- **A39 (one more request after `plan_failed`/`no_result`).** Open. **verified**: 0151/0156 step 485: two requests, both `plan_failed`; no retry was ever answered.
- **A40 (checked return).** Confirmed. **verified**: `ee` difference after every M relocation 0.0004-0.0053 (0132-0149, `executed-relocate_bottle.csv`); 0143 has no failed execution at all, K 0142 (same start) one. Declarations 20-80 steps earlier than K on the same starts (0141 3110 vs 0140 3150; 0145 1870 vs 0144 1950; 0147 2250 vs 0146 2290; 0143 1690 vs 0142 1710).
- **A41 (body gap ≥ 0.02).** Confirmed. **verified**: chosen `gap_bottle` ≥ 0.0246 in every M/N relocation (csv); 0133/0141 second places at 0.0246/0.0248 stood (as_predicted).
- **A42 (`carried_bottle_lost`).** Confirmed as an event; the account missed it (A48). **verified**: 0151/0156 step 1920, 0157/0158 step 1940; no false event in M.
- **A43/A44.** Not contradicted: no relocation ended with the episode.

## A45. A checked request with the bottle in the hand is answered like the validation's request (CONTRADICTED, unnamed so far)
- **What is assumed.** At execution `free_move` asks for carried motions with `absent` empty; the validation asked the same legs with the bottle's own cylinder `absent`. I assumed the two scenes were the same.
- **Where.** Package `free_move`/`carry_checked` (execution); `relocate_validate`.
- **What follows.**
  - **verified**: bottle 0159 step 466 and drawer 0157/0158 step 483: four carried requests (carry ×2, the put-back descent ×2), each `unknown`/`timeout`. The same legs had validated at step 0 with `absent` (carry 6.0 s/10.1 s, descent 1.55 s/2.75 s).
  - **verified**: drawer 0150/0151/0156 step 485: the descent over the origin was refused `plan_failed`. Drawer 0137 (M, then; origin 0.022 m away): the same descent validated in 4.8 s. Bottle 0153 step 456: a carry validated in 9.7 s.
  - The cause is **not decided** by the records: framework, load or the bottle's own points.
- **Revision (execution, shared).** Every carried request at execution passes `absent` = the held bottle's cylinder where it is now, widened by 0.01 m. That is the treatment the validation gives the bottle.
- **Prediction (hypothesis).** Right: carried requests at execution are `validated` as in M (no `timeout`/`plan_failed` in a quiet run). Wrong: they still come back `unknown` or `refused`; then A46 acts.

## A46. A bottle that cannot be carried can always be put back on a checked path (CONTRADICTED, unnamed so far)
- **What is assumed.** `put_back` needs a validated descent at the origin. Without one, the bottle stays in the hand (result `held`).
- **Where.** Package `put_back`, `set_down_level` (execution).
- **What follows.** **verified**: result `held` in 0150/0151/0156 (refused) and 0157/0158/0159 (timeout). Then 0159 ended at step 466 with the bottle in the hand at z 0.4166 and 4024 steps left ("no sequence"). The drawer runs went on to `grasp_handle` (A47).
- **Revision (execution, shared).** When the hand is over the origin (≤ 0.02 m from its vertical, directly after the lift or after a checked way back), the put-back retraces the lift. That segment was itself sent unchecked (`bottle-lift2`).
  - The retrace runs only when a checked descent there was not validated. A fresh frame must show no occupied footprint: 3 or more cells standing 0.03 m above the origin's surface, cropped below the held bottle's bottom, block it. No cell seen does not block it.
  - It is one straight move down to the grasp height + 0.03, then the records' set-down legs.
  - The hand opens only after an executed descent ends within `RELEASE_MAX_ABOVE` of the grasp height. A refusal, a cancel or a stop short is never a contact and never a release.
  - The record says `retrace` and why.
- **Prediction (hypothesis).** Right: in a 0150/0157/0159-like run stdout has `put back by retracing the lift`, result `put back`, and the next observation sees the bottle standing within 0.03 m of its origin. Then a second relocation follows (revision 1). Wrong: the retrace stops short (contact), so no release and the bottle is still held (A47), or a bottle is seen lying after it.

## A47. Between skills the hand holds no bottle (CONTRADICTED, unnamed so far)
- **What is assumed.** No fact of either task says that a bottle is in the hand after a skill. The drawer's `holding_handle` reads any closed reading on the line of a grasp as the bar.
- **Where.** Drawer `observe`/`holding_now`, `hand_free`, `grasp_candidates`, `grasp_execute`; bottle `task_bottles`.
- **What follows.**
  - **verified** 0156/0157/0158: `grasp_handle` was chosen at 483/485 with the bottle in the hand. Eight unchecked moves ended `failed` after about 121 steps (1062-1910). `holding_handle` was then confirmed from the bottle's reading (`grasp_depth` contradicted) and `carried_bottle_lost` fired at 1920/1940.
  - **verified** 0157/0158: a bottle was seen lying at (0.3101, -0.1125), attributed to the robot (hand 0.1139 m), and `bottle_lying` cancelled at 1960. That is a trajectory-level object violation.
- **Revision (model and execution).**
  - Shared fact helper `bottle_in_hand_now`: the package's `holding_bottle` is set and the reading is in (0.04, 0.75).
  - Drawer: fact `bottle_in_hand`; `holding_handle` is false while it is true; `hand_free` (required, definition) fails; `grasp_candidates` offers nothing; `grasp_execute` sends no control step with a held bottle.
  - With the bottle still in the hand, the planner finds no sequence: a safe stop, told apart from recovery.
- **Prediction.** Right: no `grasp_handle` step while `bottle_in_hand` is true, and no `carried_bottle_lost` outside a relocation. Wrong: a grasp step with the bottle held, or a safe stop when the bottle was not in the hand (a false `bottle_in_hand`).

## A48. The account sees every loss of a carried bottle (CONTRADICTED)
- **What is assumed.** `conclude` counts losses only from relocations ending `lost`.
- **Where.** Both tasks' `conclude`; package `held_account`, `safe_stop_account` (new).
- **What follows.** **verified** drawer 0156: `no_unintended_effect` held while the monitor had `carried_bottle_lost` at 1920. The relocation ended `held` and the bottle left the hand during `grasp_handle`.
- **Revision (account, both tasks).**
  - A relocation that ended `held` whose bottle is not in the hand at the end counts as dropped (violated).
  - A new requirement entry `safe_stop` reports a stop without completion apart from recovery: held = ended with nothing in the hand and no robot-caused change; violated = a held bottle or a robot-caused change; not applicable when the goal was observed.
- **Prediction.** Right: a 0156-like account says violated. Wrong: violated in a run without a loss.

## A49. A recovery inside the skill is worth more than a revision (NEW, hypothesis)
- **What is assumed.** An episode allows 2 revisions. Each failed relocation spends one.
- **Where.** Package `put_back`/`retrace_down` (execution); the planner's bounds (`skill_guide.md` section 7).
- **What follows.** **verified** 0150/0151/0156: relocate failed (revision 1), the grasp failed (revision 2), and the planner ended "the bound on revisions is reached (2)" at 2042.
- **Revision.** The put-back (A46) keeps the scene as it was before the skill. One failed relocation then leaves the bound for one more relocation, the grasp and the pull.
- **Prediction.** Right: a 0150-like run ends with the goal observed after one revision, at about 2900-3300. Wrong: a second failed relocation ends the episode at the bound with the bottle standing (a safe stop, the task not complete).
