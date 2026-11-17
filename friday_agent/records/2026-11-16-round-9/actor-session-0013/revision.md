# Revision of the shared package `standing_bottle_relocation` (session 0013)

A = assumptions.md. [exec] marks a change of how a skill is executed. Nothing here was run: every new behaviour is a
**hypothesis** until a record shows it.

## Retained (unchanged)
- note, rounded, rounded_stats, quantile, qmul, qnormalize, tilted, yawed_down, quat_angle_deg, distance, horizontal, par, fget, item_of, status, entry_of, exec_status, past, steps_left: no limit found; past now also serves the shared generator (bottle 0008 used it).
- read_state, summarize, move, gripper_cmd: every executed step of drawer 0039-0044 (A5: the retry after a monitor cancel is kept; what follows a cancel is judged in relocate_bottle).
- segment_list, cloud_stats, joint_margin, same_joints, ik_seeds, ik_joints, ik_cached: drawer 0039-0044 bindings; bottle 0002-0008 bindings.
- bottle_view, bottle_like, best_standing_near, bottle_list, score_key: the drawer's facts (A7: table-only standing, documented, not revised).
- xy_of, near_any, seg_dist, posture, path_dist, attribute, compute_changes (A10: not revised; no record of a wrong attribution).
- is_moved, place_things, bound_bottle, relocate_upright, relocate_predict_placed, relocate_deviation: unchanged code, used by both tasks now.
- Execution: the motions of the drawer records up to the carry, the table set-down (now set_down_level) and the via return. [exec, unchanged] Drawer 0040-0044 release_dz etc.

## Generalized (does the same in the recorded starts, applies more widely)
- **bottle_top** (A6): measured z90 + 0.03 for every bottle. The constant for (0.476, -0.060) is dropped; drawer 0044 z90 gives 0.1509-0.1536 against 0.152.
- **robot_changes** (A10): leaves out kind `not_seen` and names a task's named thing. Bottle `changes` (wb_changes) has that kind.
- **best_yaw, yaw_margin** (A1, A8):
  - they take the place's surface height `sdz` and the grasp depth;
  - the margin is > 0.10 (bottle 0008 step 1450 placed at 0.15);
  - with a raised carry the lift above the neck is also asked (bottle 0002-0008 asked it).
- **carry_plan** (A2): also counts the things of `task_carry_things` and a raised surface (+0.07 for the carried bottom). Evidence: bottle 0003-0008 carry z 0.393-0.416. In the drawer the hook returns [], so drawer lifts are unchanged (0041/0044: 0.2026/0.2029).
- **relocate_reachable** (A1, A8): the same poses as yaw_margin, margin 0.10.
- **relocate_bottle** [exec] (A1, A3, A4, A5):
  - new parameters `sdz`, `grip_dz`, `things`;
  - the approach pass-over;
  - the look at the pre-grasp, and after a cancel during the descent (result `moved`);
  - re-aiming;
  - held from 0.10;
  - a second attempt only at a bottle seen;
  - `holding_bottle`;
  - the carry-fix;
  - the set-down branch by `sdz`.
  Evidence: bottle 0008 (frames 3SZW/3FLL; call 36 reading 0.05). Drawer and bottle motions as recorded otherwise.
- **return_to_start** [exec] (A3): the via and the high point are raised over named things near the way (none in the drawer: unchanged there).
- **relocate_execute** [exec] (A1, A4):
  - passes the new parameters and things;
  - `done` when placed even if the episode ended after the release (bottle 0003-0008 were declared during the rise);
  - the relocation entry is dropped on `moved`;
  - not started under 900 steps (the bottle task's rule).
- **relocate_completion** (A1): on a raised surface the bottle's bottom must also be at the surface height (the bottle task's on-top rule, 0003-0008).

## Replaced
- **relocate_predict_hand** (A1): no longer predicts `ee` = start, only `holding_handle` false. In the bottle task the hand is still at the place when the declaration ends the episode during the rise (0003-0008), so `ee` would be contradicted and the step judged failed. The drawer predicts `ee` through its task_predict (0034, 0041, 0042 and 0044 confirmed it; its grasp generator reads `ee`).
- **The retry look in relocate_bottle** [exec] (A4): `bottle_view` + `best_standing_near`, with a second attempt at the old position when nothing was seen. Replaced by `look_bound`, which judges the bottle by its shape at any height and does not retry blind. The old look could not see a bottle off the table, and a blind retry closes on air again. In bottle 0008 the old position was empty because the scene had moved the bottle.
- **The set-down of relocate_bottle** [exec] (A1): written again as set_down_level (the same moves) and set_down_raised (from the bottle task). The old code could only set down at the grasp height.
- **The neck-grasp hold test** [exec] (A5): `> HOLD_MIN` (0.04) became `> BOTTLE_GRIP_MIN` (0.10). Bottle 0008 call 36 read 0.05 on air.

## Added
- **skill_model.json**, entry `relocate_bottle` (A9): conditions reachable, place_clear, place_tried, upright, carry_clear; effects relocated, placed_upright, hand_released. The support lists hold both tasks' records; bottle 0008 step 578 is a counterexample of `relocated`.
- **relocate_candidates** (A9): the drawer generator split along hooks. It offers alternatives after a failure at the same position (the bottle task's rule).
- **relocate_place_clear, relocate_place_tried** (A9): the drawer task's checks, now behind the hooks task_place_clear and task_place_tried.
- **relocate_carry_clear** (A9): from the drawer program, unchanged.
- **relocate_predict** (A9): `moved` from the drawer's prediction, plus task_predict.
- **surface_dz_of, carry_things, thing_near_path, clear_height** (A1-A3): the bottle task's clearance rules, generalized.
- **look_bottles, look_bound** (A4).
- **ik_seed_text** (from the drawer program).
- **relocation_facts**: the drawer observe code of 0039-0044, now used by both tasks.
- **reloc_binding, set_down_level, set_down_raised, release_and_clear, put_back, reloc_text** [exec]. put_back was never run.
- **Constants:** BOTTLE_GRIP_MIN, RELOC_MARGIN_MIN, SAME_LEVEL_TOL, CARRY_ABOVE, CARRY_PATH_R, CLEAR_ABOVE, CLEAR_BOX_M, PLACE_ABOVE/PRESS/STEP/STEPS/BLOCKED, RISE_ABOVE, PLACE_CHECK_BELOW/ABOVE, LOOK_*, HOME_VIA, RELOCATE_MIN_STEPS. Each carries its record or is marked new in the source.
- **STATE keys** holding_bottle and moved_last, and **report key** bottle.looks.

## What belongs to the task `drawer` alone
- The goal (drawer_opening 0.14-0.20), the handle perception, closed_y, grasp_handle and pull_drawer (entries and code), finish, verify_open, bottle_end_check, watch_for_monitor and conclude. No other task opens a drawer.
- The hooks:
  - task_bottles: standing in the swept volume, not moved;
  - task_places: the five table places in the records' order, clear of the swept volume, of `obstacles` and of `placed`;
  - task_place_clear and task_place_tried (records' places);
  - task_predict: bottles_in_sweep and bottle_in_sweep;
  - task_carry_things: [] keeps its records' carry.
  The swept volume and the places are this scene's drawer.
- The facts (unchanged, `moved`/`placed` via relocation_facts) and the monitor (unchanged code). `max_requests` went 150 to 225 per feature (A11; 0044 needed 156).
- The declaration takes `{"shared": "relocate_bottle"}` with needed_by: relocated for both path_clear conditions, hand_released for hand_free and holding.

## What belongs to the task `bottle` alone
- The goal (bottle_on_top, not held), the perception at any height (wb_bottle_scan), the cabinet top (wb_top_scan) and the others (wb_others_scan). Only this task's goal is on the top.
- The hooks:
  - task_bottles: the bottle on the table or raised, not on the top;
  - task_places: one point of the top from wb_choose_place, with surface_z;
  - task_place_clear: inside the top;
  - task_place_tried: no tracked thing near the place, and the top seen around it;
  - task_predict: on top, not held;
  - task_carry_things: others and the top's box.
- wb_finish, conclude, and the monitor (unchanged code, `max_requests` 150 to 225). The declaration takes `{"shared": "relocate_bottle", "needed_by": {"relocated": ["goal"]}}`.
- Removed from this task, now done by the shared skill:
  - place_candidates, place_reachable, bottle_upright, place_predict, place_completion, place_deviation;
  - wb_move, wb_grip, wb_grasp, wb_pick_and_place, wb_after_cancel, wb_return_home, place_execute;
  - wb_carry_z, wb_clear_z, wb_ik_margin.
- The account:
  - conclude asks no revision when `episode_end` is `declared_done`; in 0003-0008 it asked for one only because goal_observed was false;
  - three requirements, as the drawer's;
  - `changes` now include the bottle toppled.
