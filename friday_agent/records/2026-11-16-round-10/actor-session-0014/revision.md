# Revision (session 0014)

Evidence is cited as task, episode, step, value or frame (check code). Every change is a **hypothesis** until a run shows it. "[execution]" marks a change in how a skill is executed.

## The runs against the predictions and the requirements (verified from the records unless marked)
- **Drawer 0045, 0046, 0047, 0049, 0050.** Declared at 3110/610/1470/2490/3110, every step as_predicted, as expected_outcomes (0013) said. In 0045/0050 the scene moved the second bottle (0.5679,0.3494) to (0.4603,-0.05) during the grasp. The monitor raised `bottle_gone_from_place` at 1060 with no cancel. The grasp went on, which is right: grasping the handle does not sweep the bottle. The program's next observation (1198) attributed the move to the scene (hand 0.333 m). The planner revised to relocate (from the bar) -> grasp -> pull. Final frame QWND (0050, step 3110): drawer open, both bottles standing. No requirement unmet in the record.
- **Drawer 0048.** As 0050, but the second relocation (step 2496) was judged **failed**: `placed` contradicted while completion held and deviations were []. The planner spent revision 2 (the bound) and still declared at 3090. Requirement met; the cause is a tolerance of the model (A13).
- **Bottle 0012.** The scene moved the bottle between steps 20 and 40 (monitor feature (0.572,-0.0147) to (0.582,0.245); frame FX6R at step 100). The monitor raised no event (A15). The program went on to the old pre-grasp until 223; its look found `moved`; the step failed at 468 after the return; search 1 rebound; declared at 1230. Recovered, but the detection came about 180 steps late (A4/A14).
- **Bottle 0018.** The look at 223 saw the bottle. The scene moved it by 240 (frame F2WD). No monitor event. The descent closed on air at 262 (reading 0.05 → missed, no lift). The retry look found `moved`; failed at 570; declared at 1370. Recovered; the invalid descent was not interrupted (A14, A15).
- **Bottle 0013, 0019.** The scene moved the bowl 0.36-0.37 m (0019 frames FXNB step 220, 3QZZ step 240). The monitor saw nothing (bowl_match_m 0.15). The skill was not interrupted, which is right for an irrelevant change. But the observation after the step (750/770) attributed the move to the robot by horizontal distance (0.155/0.0507 m), the planner judged the step **deviated**, and the account reported requirement 1 "violated" with a revision request. The record shows the robot did not move the bowl. The fault is the model's attribution (A10) and account (A16).
- **Bottle 0009, 0011, 0014-0017.** Declared at 750-770, as_predicted. 0010 (same start as 0018) failed once, then was placed at 1270 (compact evidence; cause not shown).
- **Not decided by the records:** why 0048's second bottle stood 0.03-0.05 m off the place (hypothesis: the bottle shifted at release); whether a monitor cancel stops a move fast enough to avoid the close in a 0018-like run (the cancel would come at the check at 260 and the close starts at 262).

## Shared package `standing_bottle_relocation`

### Retained
- `relocate_candidates`, `relocate_reachable`, `best_yaw`, `yaw_margin`, `carry_plan` (A2, A8, A9): drawer 0050 search 0 place (0.61, 0.25), yaw +90 margin 0.539; bottle 0012/0017/0018/0019 carry_z 0.4115-0.4123.
- `set_down_level`, `set_down_raised`, `release_and_clear`, `put_back` (A1): bottle 0017 step 750 blocked, short 0.0134; drawer 0050 release_dz 0.0016/0.0024.
- `look_bound`, `look_bottles` (A4): bottle 0012 step 223 `moved` (bottle at (0.57, 0.2453)); 0017/0019/0050 look d 0.0-0.0001 in still scenes.
- Grasp hold rule BOTTLE_GRIP_MIN (A5): bottle 0018 step 273 "missed (reading 0.05)", no lift.
- `bottle_top`, `bottle_view`, `bottle_list`, `relocation_facts`, `place_things`, `ik_*`, `return_to_start`, `relocate_completion`, `relocate_deviation`, `relocate_predict*`, `relocate_upright`, `relocate_carry_clear`, `relocate_place_*` (A6, A7, A12): every relocation step of drawer 0045-0050 and bottle 0009-0019 had completion holds.
- Effect `relocated` and `hand_released` tolerances: drawer 0050 step 2506, holding_handle and ee confirmed.

### Generalized
- `move` [execution]: new parameter `stop_on_cancel` (default False keeps the records' retry). It answers A14. Evidence for the need: bottle 0018, where the scene moved the bottle between the look at 223 and step 240 (frame F2WD, monitor median 0.272 m off) and the descent went on to close on air at 262.
- `summarize`: also keeps `FLAGS["last_cancel"]` and `FLAGS["last_reason"]`, the monitor's event name (A14). Evidence: drawer 0050 program-result, where the program kept `monitor_request` cut at 200 characters, which cut off the event name ("'event': 'pull_s").
- `compute_changes`: moved and toppled things are attributed by `attribute_move` (A10). Evidence: bottle 0019 search line 6, bowl (0.4305,-0.0552) to (0.6302,0.2559) judged a robot deviation; frames FXNB (step 220) and 3QZZ (step 240) show a 0.37 m jump with the hand above the bottle.
- `relocate_bottle` [execution]: the pre-grasp, re-aimed pre-grasp, near and at moves go through `approach_move`. The old after-descent look is removed (now covered per move). Answers A14. Evidence: bottle 0012, bottle (0.572,-0.0147) at step 20 and (0.582,0.245) at step 40 in the monitor feature, yet the hand travelled to the old pre-grasp until 223; bottle 0018 as above.
- `relocate_execute`: returns `cancelled` with reason `bottle_moved` after such a stop (A14). Before, it never returned cancelled, so the entry's `on_cancel` was never used.
- `reloc_text`: adds `monitor_cancel`.
- Entry `relocate_bottle`, effect `placed_upright`: tolerance 0.03 to 0.05 (= PLACE_TOL) (A13). Evidence: drawer 0048 step 2496, completion holds, deviations [], placed contradicted, judged failed, revision 2.
- Entry `relocate_bottle`, checks.progress: new monitor watch with `on_cancel {bottle_moved: failed}`; texts updated; support and counterexamples gain drawer 0045-0050 and bottle 0009-0019 (0012 step 468 and 0018 step 570 as counterexamples of `relocated`).

### Replaced
- Attribution of a move by horizontal distance alone (`attribute` used for moved/toppled): it could not stay because it called a 0.37 m scene move of the bowl the robot's (bottle 0013, 0019). `attribute` remains for appeared/gone things.

### Added
- `attribute_move(from, to, path)` (A10). It is "robot" only if the path came within 0.20 of `from` AND (`to` is within 0.20 of the path OR the move is ≤ ATTRIB_SHORT 0.15). Bottle 0013/0019 become "scene"; drawer 0021's topple (0.074 m) stays "robot".
- `cancel_reason(text)` (A14).
- `approach_move(...)` [execution] (A14): it stops at a cancel, looks, and either ends the skill (`moved`) or re-sends the move.
- Constants ATTRIB_SHORT 0.15 and MOVED_REASON "bottle_moved"; FLAGS keys last_cancel and last_reason.

## What belongs to task `drawer` alone
- Unchanged code: `observe` (handles, sweep, `bottles` from the package's view), `goal_reached`, `grasp_handle`, `pull_drawer`, `finish`, `conclude`, the six hooks, and `monitor.py`/`monitor_spec.json`. The reason: every drawer run of this round was declared (0045-0050), and all except 0048 went as predicted. 0048's only deviation is answered in the shared entry (A13). Only the fact text of `changes` changed (it names `attribute_move`).
- The drawer is the only task with a handle, a pull and a swept volume, so `grasp_handle`, `pull_drawer`, `path_clear` and the place list (0.61, 0.25)… belong to it.

## What belongs to task `bottle` alone
- `wb_changes`, `wb_bottle_change`: now call the shared `attribute_move` (A10; bottle 0013, 0019). They stay task code because they watch the bottle task's named things (bowl, plate, cream cheese) by their own prompts.
- `conclude`: requirement 1 is "held" when the only changes are the scene's (A16; 0019 said "violated").
- `monitor.py` [what the monitor judges]: new rule `bottle_moved` (event; cancel while the gripper is commanded open) and `bowl_moved` (event, no cancel) (A15; bottle 0012 steps 20/40, 0018 steps 220/240, 0019 steps 220/240: no event in any of them). New parameters `bottle_jump_m` 0.06 and `hand_own_m` 0.08 in `monitor_spec.json`.
- The cabinet-top perception, the place on the top and `wb_finish` are unchanged. Only this task has a raised target and a single named bottle.

## Predicted changes in a run
- Bottle, 0012-like start: `bottle_moved` event and cancel at about step 60. The step ends `cancelled`/`bottle_moved` by about 320 (was failed at 468). Declared about 1000-1100 (was 1230).
- Bottle, 0018-like: cancel at about 260, look `moved`, no close. The step ends about 25-40 steps earlier than 570; declared about 1330 (was 1370).
- Bottle, 0013/0019-like: step as_predicted, a `bowl_moved` event with no cancel, account r1 "held".
- Drawer, 0048-like: second relocation as_predicted, revisions 1, declared about 3090.
- Drawer and bottle still starts (0017, 0046, 0047): the same steps and declarations as before.
