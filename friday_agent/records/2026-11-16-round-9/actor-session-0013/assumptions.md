# Assumptions that limit where the package `standing_bottle_relocation` applies

Read against: package/README.md and bottle_relocation.py; tasks/drawer/previous (relocate_* of its program); tasks/bottle/previous (session-0011/reuse.md, program.py); the records of drawer 0039-0044 and bottle 0001-0008.
**verified** = a record shows it (record named); **hypothesis** = records agree but do not show it.

## A1. The place is on the surface the bottle stands on
- **What is assumed.** The bottle is set down at its own grasp height: hand to z_meas - 0.004, a second try at -0.006 if 1 cm short, then open. No contact is sensed.
- **Where.** `relocate_bottle` (moves "bottle-place", "bottle-place-2"); constants BOTTLE_PLACE_DZ, BOTTLE_PLACE2_DZ; README: "sets it upright at a given free place".
- **What follows.** Task bottle cannot use it. Its place is the cabinet top at z 0.2155 (**verified**: 0002-0008 cabinet_top z 0.2155), 0.22 m above the table. The hand would drive the bottle into the top and open there. So the bottle task wrote its own skill `place_bottle_on_cabinet` (**verified**: previous/session-0011/reuse.md "Added"). That skill's set-down steps down to contact: in 0003-0008 it was blocked 0.0129-0.0136 m short and the bottle stood (**verified**: search.jsonl, 0008 last run). In the drawer task the rule works: 15+ set-downs, release_dz 0.0016-0.0025 (**verified**: README evidence, 0039-0044 placed confirmed).
- **Revision.** New binding parameter `surface_dz`: the height of the place's surface above the surface the bottle stands on. At 0 (within 0.01) the records' table rule is kept. Above that, the bottle task's contact-stepping set-down is used: ease off, open, rise 0.10. One shared skill does both.
- **Prediction.** Right: bottle runs show `bottle-place-down-0` stopping about 13 mm short, a release, and a declaration near step 770. Drawer runs show the same moves and release heights as 0044. Wrong: a drawer set-down shows "place-down" labels (the wrong branch), or a bottle run releases without `blocked`.

## A2. The carry height is set only by the grasp and by standing bottles near the path
- **What is assumed.** The carry runs at z_meas + max(0.14, lift). `lift` counts only bottle-like things standing within 0.095 m of the path (top + 0.05) and placed bottles (0.155).
- **Where.** `carry_plan`; `relocate_bottle` (zc); CARRY_CLEAR, CARRY_MARGIN, PLACED_TOP.
- **What follows.** For a raised place the carry (hand z 0.26) is lower than the place's set-down height (hand z 0.34). The carried bottle would hit the cabinet's side. The bottle task carried at 0.3927-0.4161 by its own rule: the bottom passes 0.07 m over the top and over measured things (**verified**: program-result "move lift2"). Bowls, plates and the cabinet are never counted in the drawer task. No record shows harm from that (**hypothesis**: the carry at 0.26 passes over them).
- **Revision.** `carry_plan` also counts `surface_dz + 0.07`, and every thing the task names through `task_carry_things(facts)` within 0.10 m of the path (top + 0.07 - bottom). The drawer task names none, so its lift is unchanged.
- **Prediction.** Right: bottle carry at hand z 0.39-0.42 as before; drawer lift 0.14, or about 0.203 past a placed bottle (0041/0044). Wrong: different drawer lifts in a 0044-like start.

## A3. Approach and return are free in the base frame
- **What is assumed.** The hand goes straight to the pre-grasp from wherever it is. It returns through the fixed point (0.50, 0.10, 0.30), then (start x, y, 0.28).
- **Where.** `relocate_bottle` (first move "bottle-pre"); `return_to_start`; README: "the via point is fixed in the base frame: it was free in these scenes".
- **What follows.** A tall thing between the hand and the bottle, or on the way home, is not passed over. The bottle task added its own clearance over the cabinet (`wb_clear_z`); it never triggered (**verified**: no "clear-over"/"home-clear-up" in 0003-0008 stdout). In 0006 the bottle stood 0.10 m from the via point (**verified**: (0.605, 0.118)). It was the carried bottle, so nothing was hit.
- **Revision.** Approach, via and home-high are raised to clear any thing of `task_carry_things` near their straight path (top + 0.06; box ± 0.08 for a surface). The drawer names none, so its path is unchanged.
- **Prediction.** No change in recorded starts: no "bottle-clear-over" or "home-clear-up" labels. Wrong if they appear in a 0003-like bottle start.

## A4. The bound bottle stays where it was seen until the gripper closes
- **What is assumed.** Between the observation and the close nothing looks at the bottle again. The only look is after a missed close. If that look finds nothing, the second attempt goes to the old position.
- **Where.** `relocate_bottle` (retry via `bottle_view` / `best_standing_near`); README "A second attempt is 8 mm lower, after a new look".
- **What follows.** **Verified** in bottle 0008. The scene moved the bottle from (0.579, -0.011) at step 20 (frame 3SZW) to (0.650, 0.245) by step 60 (frame 3FLL). The skill went on and closed on air at the old place at step 262 (reading 0.05). It lifted (0.022) and its retry look did not see the bottle, so it returned home. The step was judged failed at 578 and the bottle was placed by the next step at 1450: about 480 steps lost. The task says such moves happen at any time.
- **Revision.** The skill looks once from the pre-grasp, and again after a monitor cancel during the approach. It stops ("moved") when a standing bottle is seen elsewhere and none within 0.04 m. It re-aims when the bottle is 0.015-0.04 m off. A second attempt is made only when the retry look sees the bottle. From the pre-grasp the bottle is in full view (**verified**: 0003 frame KMVM, step 223).
- **Prediction.** Right: in a 0008-like run the first step fails by about step 330 with "moved", and nothing closes at the old place. Wrong: a still scene shows "moved" (the look missed the bound bottle and saw another), so the same binding fails again and again.

## A5. A gripper reading above 0.04 after the close means the bottle is held
- **What is assumed.** The bottle is held when 0.04 < reading < 0.75.
- **Where.** `relocate_bottle` (HOLD_MIN, BOTTLE_HELD_MAX).
- **What follows.** A close on air read 0.05 and was taken as a grasp (**verified**: 0008 call 36, then 0.022 after the lift). Bottles held read 0.168-0.181 (**verified**: 0003-0008 'reading', README 0021). The cost here was one lift. With another bottle a wrong "held" could start a carry of nothing.
- **Revision.** The neck grasp counts as held from 0.10 (BOTTLE_GRIP_MIN). The lost-in-carry check and the handle's band are unchanged.
- **Prediction.** Right: a close on air ends "missed (reading 0.05)" with no lift. Wrong: a real grasp read below 0.10 is reported missed.

## A6. The bottle's top comes from a constant at one recorded position
- **What is assumed.** Any bottle within 0.03 m of (0.476, -0.060) has top 0.152, whatever is seen.
- **Where.** `bottle_top`, BOTTLE_FALLBACK.
- **What follows.** Another bottle there, or one standing on something, would be grasped at the wrong height. Bottle 0007 stood at (0.471, -0.046), inside that window (**verified**); that task did not use `bottle_list`. The measured rule gives 0.1509-0.1536 for the bottles of drawer 0044 (**verified**: search.jsonl z90 + 0.03).
- **Revision.** The top is always z90 + 0.03, kept within 0.12..0.18.
- **Prediction.** Drawer bindings show top 0.150-0.154, and grasps hold as before (reading about 0.17). Wrong if "grasp pose not reached" appears.

## A7. A standing bottle stands on the table
- **What is assumed.** `standing` needs z10 <= 0.06 and z90 <= 0.20; the table region has z50 < 0.30; `others` need z50 < 0.25.
- **Where.** `bottle_view`, `bottle_list`, BOTTLE_REGION.
- **What follows.** A bottle standing on the cabinet top (bottom 0.22; **verified** 0003-0008 bottom 0.2217-0.2218) is neither standing nor lying, so it is not in `bottles`. The bottle task cannot judge its goal with it and wrote `wb_bottle_scan`. In the drawer task a bottle put on the cabinet would not be seen (no record).
- **Revision.** None to the perception: the drawer's facts rest on it. The shared skill reads `bottles` entries with x, y, top, standing and an optional bottom (0 by default), and each task provides them from its own perception (README). The skill's own look (A4) tests the shape only, so it works at any height.
- **Prediction.** No change in either task's observations.

## A8. Margin above 0.15 rad
- **What is assumed.** A turn is offered only with a joint-limit margin > 0.15 rad.
- **Where.** `best_yaw`, `relocate_reachable`.
- **What follows.** Bottle 0008 step 1450 placed the bottle with yaw -90 at a margin of exactly 0.15 (**verified**: search.jsonl line 7, step 1450 as_predicted). Under the package's rule that binding is excluded.
- **Revision.** Margin > 0.10 (RELOC_MARGIN_MIN), the bottle task's value. The yaw rule is otherwise unchanged (+90 unless -90 is better by 0.05).
- **Prediction.** Drawer bindings unchanged (+90 at about 0.5). Wrong if a drawer start now takes -90.

## A9. The skill has no generator and no declaration
- **What is assumed.** Each caller writes its own candidates, place check and entry (README "Not included"; package.json notes).
- **What follows.** The two tasks hold two copies of one skill that differ in motions, checks and accounts (**verified**: drawer `relocate_candidates`; bottle `place_candidates` / `wb_pick_and_place`).
- **Revision.** The package holds the entry `relocate_bottle` and its functions. A task supplies `task_bottles`, `task_places`, `task_place_clear`, `task_place_tried`, `task_predict` and `task_carry_things`. Drawer bindings in recorded starts are as before: one per bottle, the first clear place. Alternatives (other yaw, 8 mm lower grasp) are offered only for a bottle whose relocation failed at the same position.
- **Prediction.** Right: drawer search 0 of a 0044-like start chooses relocate_bottle -> grasp_handle -> pull_drawer with place (0.61, 0.25). Bottle search 0 offers one candidate with place (0.3764, -0.2445)-like. Wrong: "no candidate" or a different place.

## A10. A change is the robot's when the hand passed within 0.20 m (horizontally)
- **What is assumed.** Attribution by horizontal path distance alone (`attribute`, ATTRIB_R).
- **What follows.** In bottle 0008 the scene moved the bottle while the hand rose near the start, about 0.13 m away horizontally and above it. Had that bottle been tracked, the rule would have called the move "robot" (**hypothesis**: hand position from the frames, not computed). In the drawer, 0041/0044 "scene" at 0.33 m were right (**verified**: frames 8TDG/GN6R in previous/diagnosis.md).
- **Revision.** None: no record shows a wrong attribution. robot_changes now leaves out "not_seen" (a thing the prompt missed), which only the bottle task produces.
- **Prediction.** A wrong "robot" deviation would show as a step judged deviated while frames show the hand above and away.

## A12. After the skill the arm is back at its start pose
- **What is assumed.** Effect `hand_released` predicts `ee` = the start position.
- **Where.** `relocate_predict_hand`; the drawer's declaration (tolerance ee 0.03).
- **What follows.** In the bottle task the monitor declares during the rise after the release. The planner then observes a hand above the place (**verified**: 0003-0008 "clear" cut short at hand z 0.43-0.45; observation at the end of each run). A shared skill with this prediction would be judged failed in a run that succeeded.
- **Revision.** `relocate_predict_hand` predicts only `holding_handle` false. The drawer predicts `ee` in `task_predict`, because its grasp generator reads `ee`.
- **Prediction.** Bottle steps are judged as_predicted at the declaration. Drawer `ee` is confirmed under `relocated` (0044: 852, 2502). Wrong if a bottle step is judged failed with every fact but `ee` confirmed.

## A11. Monitors' request budgets
- **What is assumed.** Not in the package: both tasks' monitors declare 150 requests per feature, every 20 steps. Over 4490 steps that is 224 checks plus a forced one; 0044 needed 156 and 0008 had 73 (**verified**: digests; the host raised both to 225).
- **Revision.** 225 per feature (2 x 225 = 450).
- **Prediction.** No `missing_input` checks before step 4480.
