# Assumptions of the hand-over (session 0023)

Read against the runs of my session-0022 hand-over: drawer V 0252-0259, 0264/0266/0268/0270/0272/0274/0276/0278, W 0285/0286; bottle f23853a9 0260-0262, 0280/0282/0284, e2b4d789 0287. Same-start pairs under 0020: drawer T 0263-0277 (odd), bottle b66bdfad 0279/0281/0283.
**verified** = a record shows it (task, episode, step, value). **hypothesis** = the records agree with it but none shows it. A1-A58 stand as before; A59-A63 are read below.

## Session-0022 predictions against the records
- **A59 (a carried request unanswered now is answered when asked again later): contradicted.**
  - **verified**: drawer 0256, 0257, 0276, 0278, 0285, 0286. Each run made 10 carried checks, all `unknown timeout`, none answered (digest `checks_by_status`).
  - In 0285 they were: place-high plan + 2 checks at 663; 3 rounds at 675/676/677; back plan + 2 checks at 677; 3 rounds at 678/679/680. The holds were `move_to_joints` of 12, 1, 1, 1, 1, 1 steps.
  - So the rounds came within 17 control steps of the first timeout, and "later" was never reached. Each run ended `held` at 680-792.
  - **verified, a pattern**: in the 22 runs of hand-overs 0021/0022 with a check, either every check of the run was answered or none was (0245/0246: 4/4 unknown; the six above: 10/10; 0247 … 0284: 0 unknown).
- **A60 (retrace over the origin after a check refused from fraction 0.5 on): confirmed.**
  - **verified**: drawer 0254 and 0272. At 479 the check was refused `path_scene_collision` at fraction 0.9 (point 53 of 60). Then the retrace went down (moves at 520/537), the hand opened at 549, the result was `put back`, a second relocation followed, and the run was declared at 2890 (predicted 2800-2900).
- **A61 (a footprint verdict carries its numbers): confirmed.** The numbers decide what A61 left open.
  - **verified, the numbers**:
    - 0256/0276/0286 at [0.63, 0.23]: "occupied 20/16 seen, tops [[0.04, 0.053] x3, [0.04, 0.05]], crop top 0.1235";
    - 0285: "19/15", the same tops;
    - 0257/0278 at [0.66, 0.31]: "17/16, tops [[0.04, 0.054], [0.04, 0.048], [0.04, 0.048], [0.04, 0.047]]".
  - It is not the held bottle, nor points at its edge: those would read up to the crop top, 0.12 m above the surface. It is a thing whose top stands 0.04 m above the surface the program uses: 0 for the drawer (`bottom` defaults to 0; the table is at -0.011 in frames 0123/0124). It lies 0.047-0.054 m from the place's centre and fills 17-20 cells.
  - **hypothesis**: it is the bowl. Frame 0123 step 0 shows a ring 38-40 mm high, x 0.57-0.63, y -0.04..0.03. The pool needed occupied cells to stay 0.0625 m or more from the centre at step 0, so the thing came after step 0. The carry-start recheck looks only within 0.035 m (A38), so the records do not decide whether it came before or during the carry.
- **A62 (a hold moves nothing): open.** The holds sent 12 and 1 steps (0285). The displacement is not in the digest.
- **A63 (one shared skill in both tasks): confirmed for the code.** The bottle runs never had an unanswered check (0260-0262, 0280/0282/0284 and 0287 were declared at 950-990), so the rounds never ran there.
- **Expected outcomes of 0022, other rows: verified.**
  - Drawer: 0252 (1630), 0253 (3010), 0255 (4170), 0258 (1670), 0259 (1610), 0264 (1610), 0266 (2890), 0268 (1630), 0270 (1670), 0274 (4110).
  - Bottle: 0260 (990), 0261 (950), 0262 (970), 0280 (990), 0282 (970), 0284 (950), 0287 (990).

## A64. When carried requests go unanswered, the arm alone can still be checked, and the bottle's way can be judged on the frame (NEW, hypothesis)
- **What is assumed.**
  - The timeouts belong to requests that carry the bottle, not to the planner as a whole.
  - **verified**:
    - uncarried plans (the approach at step 0, the return) were validated in every run listed above;
    - all 60 unanswered checks of 0256-0286 had `carried` 1;
    - validations with a carried bottle from a given start were answered at step 0 in the same runs (0285: 9.15 s and 2.75 s of path).
  - **Not shown**: that an uncarried check is answered in a run whose carried checks are not. No such request was made.
- **Where.** Package, execution: `carry_checked` → new `held_fallback` (replaces the call of `ask_again`) → `held_corridor` / `footprint_check`, `motion_check(carried=None, absent=held bottle)`, new `send_validated`.
- **What follows.** A held move whose carried search and checks gave no answer, with nothing sent and no cancel, is judged in two parts.
  - The held bottle's way, on a fresh agentview frame:
    - a way down is judged by the footprint at its target (3 or more cells seen within 0.035 m; fewer than 3 cells within 0.055 m standing 0.03 m or more above the surface);
    - a way across is judged by a corridor of `BOTTLE_R` + 0.02 m around the segment, cropped 0.02 m below the bottle's bottom. It is free when fewer than 3 cells reach that crop top and at least half of the corridor's cells are seen.
  - The arm (with the hand), by `check_motion` of the straight way without `carried` and with the held bottle `absent`.
  - The way is sent once (`execute_trajectory`) only when both are free and validated, with the hand within 0.015 m of the line and turned at most 6°.
  - A frame verdict of `occupied`, or an arm check `refused`, counts as a refusal: no unchecked descent or retrace follows. Unseen or unanswered counts as `unknown`.
- **Revision (execution, shared).** As above.
- **Prediction.**
  - Right: in a 0285-like run, `motion_check` rows with `carried` 0 follow the carried timeouts. One of them is `validated` and its `motion_execution` row says `checked_by check_motion`.
  - Wrong: the uncarried checks are `unknown` as well. Then the run ends `held` as before, with 2 timeouts fewer per move than under the rounds.

## A65. A bottle left in the hand is a state the planner can continue from (NEW, model, hypothesis)
- **What is assumed.**
  - After `relocate_bottle` returned with the bottle in the hand, the state is known from the observation (the gripper reading in 0.04-0.75) and from the execution record (`holding_bottle`: origin, grasp height, turn; `held_geometry`).
  - **verified**: 0256-0286 observed `bottle_in_hand` true after the step.
  - The records do not show the next action, because none was offered: "a bottle is still in the hand: no relocation is offered" (0285 `revision_request`).
- **Where.** New shared skill `place_held_bottle` (entry and code: `held_candidates`, `held_in_hand`, `held_place_observed`, `held_reachable`, `held_predict`, `held_execute`, `held_completion`). Both tasks take it with `{"shared": ...}`. The drawer's `task_predict` does not count a bottle out of the swept volume twice (`in_hand`).
- **What follows.**
  - The skill is offered only with the bottle in the hand (required, definition).
  - The places come from the same pool, with the held bottle's own cells left out and the places where this episode's set-downs failed removed.
  - It carries at the carry height (never lower than the hand now) on the checked chain of A64, then uses the same set-down and release rules, then returns.
  - The drawer composes `place_held_bottle -> grasp_handle -> pull_drawer`; the bottle task composes `place_held_bottle` (to the cabinet top).
- **Prediction.**
  - Right: a 0285-like run shows, after `relocate_bottle failed`, an executed `place_held_bottle` (as_predicted), then grasp and pull. It is declared at about 1700-2100.
  - Wrong: the pool offers no place (`held_none` in the record), or the skill ends `held` again and the planner ends, with the bottle still in the hand.

## A66. A place found occupied at the end of the carry is left with the bottle in the hand (NEW, execution, hypothesis)
- **What is assumed.** Over the place, a way down that was refused, or whose frame shows the place occupied, is evidence against this place only. Carrying the bottle back to its origin (in the drawer, inside the swept volume) undoes progress and needs one more carried way. **verified**: 0256-0286, where the way back was unanswered.
- **Where.** `relocate_bottle`, the level set-down (drawer): no `put_back` after `set_down_level(..., at_place=True)` fails. The result is `held` with `held_over_place`, and the place goes into `STATE["held_failed_places"]`. The raised set-down (bottle task) is unchanged.
- **Prediction.** Right: such a run ends the relocation at the place with `held_over_place`, and no `bottle-back` request follows. Wrong: the next observation does not see `bottle_in_hand` (then nothing is offered, as before).

## A67. A carried bottle moves only what it passes near (NEW, account)
- **What is assumed.** The rule "the hand held a bottle and the thing now stands within 0.20 m of the path" blamed the robot in 0285. **verified**: "moved [0.5675, 0.3389]->[0.7794, 0.1658] by robot (hand 0.1266 m)", `no_unintended_effect` violated. A bottle of radius 0.035 carried 0.127 m from a thing's centre does not touch it.
- **Revision.** `attribute_move`: the held-bottle clause needs the path within `CARRY_CONTACT_R` (0.10 m) of where the thing stood. The topple of drawer 0021 (0.015 m) and the push rule (`ATTRIB_PUSH`) are unchanged.
- **Prediction.** Right: a 0285-like move is told `scene`. Wrong: a thing passed at 0.10-0.20 m by a carried bottle is seen toppled (then the clause was right).

## A68. The rounds of A59 are retired (REPLACED)
- `carry_checked` no longer calls `ask_again`; `hold_still`/`ask_again` stay defined but uncalled. **verified**: 0 of 30 rounds were answered (above).
- Prediction: no `move_to_joints` rows of 1 step after a timeout.

## A69. What is shared and what belongs to one task
- **Shared.** Both tasks take `relocate_bottle` and `place_held_bottle` from the package unchanged. A task adds only `needed_by`: drawer `set_down` → `grasp_handle.hand_free`; bottle `set_down` → `goal`.
- **Task-specific.** `task_place_spec`, `task_place_clear`, `task_predict` and the monitor stay task code. The drawer's `task_predict` reads the binding's `in_hand`.
- **Prediction.**
  - Right: a bottle-task run with the bottle left in the hand is offered `place_held_bottle` to the top.
  - Wrong: the bottle task's `bottle_where` is not `in_hand` there, so nothing is offered.
