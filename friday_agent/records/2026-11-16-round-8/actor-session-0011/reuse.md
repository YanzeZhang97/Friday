# Reuse of package `standing_bottle_relocation`

The package's README describes another task (relocating a standing bottle on the table). None of its claims has run
on this task. Here every one of them is a **hypothesis**.

## Reused as it is
- `note`, `rounded`, `quantile`, `qmul`, `qnormalize`, `quat_angle_deg`, `distance`, `horizontal`, `seg_dist`, `path_dist`: arithmetic and geometry; no task content.
- `par`, `item_of`, `status`, `entry_of`, `exec_status`, `past`: read bindings and history (`past` is used to try the other hand turn after a failed attempt).
- `read_state`, `summarize`: robot state, action results, and the cancel and truncation flags (`FLAGS`).
- `steps_left`: budget check before a run starts.
- `joint_margin`, `same_joints`, `ik_seeds`, `ik_joints`, `ik_cached`: solver with seed fallbacks and a cache, used for the `reachable` condition.
- `segment_list`, `score_key`: one `segment_text` call turned into items, then sorted by score.
- `yawed_down`: the grasp orientation (hand pointing down, turned ±90°).
- Constants `HOLD_MIN`, `BOTTLE_HELD_MAX`, `OPEN_MIN` (gripper readings), `BOTTLE_VIEW_BIAS_X` (agentview x bias of the bottle's median), `BOTTLE_GRIP_BELOW_TOP` (0.03), `BOTTLE_CARRY_LIFT` (0.14), `MERGE_TOL`, `ATTRIB_R`; state dicts `STATE`, `FLAGS`, `FRAME`, `GRASP_Q`. The bottle constants are kept because the package's scene appears to be the same LIBERO-goal scene with the same bottle (its bottle is at y −0.06, in front of a drawer). That is a **hypothesis**.

## Parameterized
- `segment_list(CAM, prompt)`: called with my prompts: `"cabinet"`/`"drawer"`/`"wooden cabinet"`/`"black cabinet"` (the target surface), `"bowl"`/`"plate"`/`"cream cheese"`/`"wine rack"` (objects to protect and to clear), as well as the package's `"wine bottle"`.
- `ik_cached(pose, yawed_down(yaw), seed)`: called on my four poses (neck grasp, lift above it, carry end above the place, place height on the raised top) for both turns, chained by seed. The skill needs a raised place and a raised carry, which `relocate_reachable`/`best_yaw` do not ask.
- `yawed_down(yaw)`: with yaw ±90 chosen by joint margin (the package's rule: +90 unless −90 is better by 0.05).

## Added
- `wb_points`, `wb_near`, `wb_axis`: point clouds subsampled to 2000 points, with outliers far from the median dropped.
- `wb_bottle_scan`: bottle posture for any height (upright/lying from its own points). It replaces `bottle_view`/`bottle_list`, which treat a bottle with z10 > 0.06 as neither standing nor lying, and drop z50 ≥ 0.30. A bottle standing on the cabinet top would vanish there.
- `wb_flat_top`, `wb_top_scan`: the cabinet top as the densest 2 cm height band of a mask. The package has no surface perception.
- `wb_others_scan`, `wb_changes`, `wb_real_change`: tracked other objects and their changes between observations, attributed by hand path. `compute_changes` handles bottle-like things only.
- `wb_where`, `wb_on_top`, `observe`, `goal_check`: facts and goal of this task.
- `wb_place_point`, `wb_carry_z`, `wb_clear_z`, `wb_ik_margin`, `wb_binding`, `place_candidates`: bindings. The package ships no generator.
- `place_reachable`, `place_inside_top`, `bottle_upright`, `place_clear`, `place_predict`, `place_completion`, `place_deviation`: the declaration's checks for a raised place.
- `wb_move`, `wb_grip`: like `move`/`gripper_cmd`, but a monitor cancel stops the skill. Release, retreat and return are "firm" and ignore cancels. The package's `move` retries after a cancel, so a cancel would change nothing.
- `wb_grasp`, `wb_pick_and_place`, `place_execute`, `wb_after_cancel`, `wb_return_home`: these follow `relocate_bottle`'s grasp sequence (open, +0.08, +0.02, top−0.03, close, check the reading, lift 2 cm, one retry 8 mm lower after a new look). They differ in four ways:
  - the carry is lifted until the bottle's bottom passes 0.07 m over the measured top;
  - the set-down on the raised top steps down until the hand stops short of its target (contact);
  - the hand stops pressing before the fingers open;
  - the return goes high over the cabinet.

  `relocate_bottle` sets down at grasp height (table level) and returns via the fixed point (0.50, 0.10, 0.30).
- `conclude`: own account at the end.

## Rewritten
- None. No function of the package is redefined. The package functions that are not used are covered under **Added**: `move`, `gripper_cmd`, `bottle_view`, `bottle_list`, `relocate_*`, `return_to_start`, `best_yaw`, `carry_plan`, `place_things` and `compute_changes`.
