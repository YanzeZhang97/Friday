# Revision (session 0017)

Evidence: drawer 0074-0080, bottle 0081-0092 (compact digests and `executed-relocate_bottle.csv`), frames 0076 step 0 / 2470 and 0086 step 0.
Every change is a **hypothesis** until a run shows it. Assumptions: `assumptions.md` A30-A37.

## What the runs show against the requirements
- **Drawer 0078: not met (correct declarations and object protection; the account).**
  - Observed: the scene moved the bound bottle (0.4497, -0.0548) -> (0.3501, -0.0607) during the descent.
    - The program's gate pre-close-0 at step 286 saw it at the new spot by the hand camera (agentview saw nothing at the binding); verdict moved, so no close.
    - The monitor raised `bottle_left_open_hand` and cancelled at 300.
    - Execute returned failed (`grasp_invalid`) at 583.
  - Observation 2 (step 583) attributed the move to the robot: `attribute_move`'s short-move rule (≤ 0.15 m, hand within 0.20 m). The step got a deviation.
  - Search 1 rebound the bottle, still in the swept volume, and relocated it to (0.58, 0.27) (lift 0.202, as_predicted at 1543). grasp_handle and pull_drawer followed; declared at 2150.
  - The account said no_unintended_effect "violated" and task "incomplete" for a move the robot did not make. It rests on the unnamed part of A10: a short move near the hand is a push. Answered by A30.
- All other runs: the requirements' checks the record carries were met.
  - Every close was preceded by a `present` gate.
  - No close at an invalid target (19 accounts).
  - Each interruption was confirmed by a look; no cancel in a still scene.
  - Recovery after each refusal: one revision, a rebinding, declared.
  - The scene's moves were attributed to the scene (0074, 0075, 0079, 0080).
- The user's round goal (candidates generated from the scene, kept as a pool, ranked by experience) was not met by the 0016 hand-over. `relocate_candidates` returned the first feasible place of a fixed list (drawer) or one rule point (bottle). Answered by A31-A35.

## Shared package

### Retained
- Motion, gripper, gate and execution: `move`, `approach_move`, `gripper_cmd`, `grasp_gate`, `look_bound`, `look_hand`, `relocate_bottle`, `set_down_*`, `release_and_clear`, `return_to_start`, `relocate_execute`, `relocate_completion`. A25/A26 confirmed. **verified**: bottle 0084 relook-0 step 323; 0088/0089/0091 steps 326-328; drawer 0078 step 286 (hand camera elsewhere); no close at an invalid target in 19 runs.
- `relocate_reachable`, `relocate_place_clear`, `relocate_upright`, `relocate_carry_clear`, `carry_plan`, `relocate_predict*`, `relocate_deviation`, `relocation_facts`, `grasp_account`, `interrupt_account`, `invalidation_lines`, `sighting_before`/`record_sighting`. A27 **verified** drawer 0080 (by scene, seen_at the pre-close look); A28 drawer 0079.
- Monitors of both tasks (`monitor.py`, `monitor_spec.json`): unchanged (A37). 225 + 225 requests = 224 checks every 20 steps over 4490 program steps + the forced check. The raised bound concerns the planner's solver calls only.

### Generalized
- `attribute_move(from, to, path, standing=False)` [state interpretation]: a standing-to-standing move that an invalidation of this interval saw before any close, with < 0.02 m sideways hand travel below z 0.20 near it, is "scene" (A30). Evidence: drawer 0078 obs 2, "by robot (hand 0.0001 m)" for a 0.10 m move the gate saw at step 286. Prediction: 0078-like runs record "by scene" with `seen_at`, have no deviation, and the account says complete.
- `compute_changes`: passes the postures (a topple stays the robot's). `record_invalidation`: records `obs`; a close-on-air invalidation is marked `closed` (A30).
- `relocate_place_tried` (advisory, learned): now in the package; holds only for class `observed` (A33). It replaces the two tasks' `task_place_tried`: drawer, exact coordinates; bottle, others and cover.
- `ik_joints`: counts every solver call (`STATE["ik_calls"]`) for the generator's bound (A35).
- Entry `relocate_bottle`:
  - `"pool": true`;
  - roles and parameters: place_class, gap_cell, gap_bottle, inset, support, unknown_ring, carry;
  - `placed_upright.needed_by` adds `place_observed`;
  - support / counterexamples gained 0074-0092 (rows of `executed-relocate_bottle.csv`).

### Replaced
- `relocate_candidates`: the 0016 version offered one binding per bottle, the first clear place with a turn. The user's round rules this out ("a dynamic list that still returns only the first feasible location"). Now: the interleaved pool of `place_pool` (≤ 6, distinct, ranked, own cost_steps) plus `rejected` entries (A31-A35). Evidence of need: every drawer run 0074-0080 bound (0.61, 0.25), or (0.58, 0.27) / (0.66, 0.31) after it, from a fixed list. Bottle 0081-0092 bound the single rule point.
- The task hook `task_places` (and `task_place_tried`) is replaced by `task_place_spec` (region, surface, exclusions, seeds, experience). The old hook returned finished places; the generator needs the region and the experience to make them from the scene.
- The drawer's `failed_places` / `place_order` (text search in `history`) are replaced by the package's `place_failures` (A36). In 0078, search 1 did not bind (0.61, 0.25); the records do not show why. The invalidation list is the program's own state.

### Added
- `scene_cells` (frame cells, cached per observation) — A31; frames 0076/0086 step 0. Adapted from the reference (below).
- `cell_centre`, `cell_state`, `surface_estimate`, `place_disks`, `place_frame`, `place_eval`, `place_verdict` — A31/A32/A34. Thresholds from frames 0076/0086 (table -11 mm, top 215-216 mm, cream cheese +7, plate rim +5..+8). The bottle-to-bottle gap: drawer 0021/0041/0044/0050/0075/0076, body gap 0.008, both stood.
- `place_class`, `place_score`, `place_key`, `place_cost`, `place_yaw`, `place_failures`, `place_pool`, `pool_binding` — A33/A35/A36. Seeds and costs from drawer 0075-0080 (851-861 steps, raised 960-1022) and bottle 0081-0092 (750-806).
- Conditions `place_observed` (required, geometry: `relocate_place_observed`) and `place_similar` (advisory, hypothesis: `relocate_place_similar`) — A31-A34.
- `low_travel`, `invalidation_explains` — A30 (drawer 0078).
- `pool_account` — A33 (records class and outcome of each executed place).
- No change of how a skill is executed, except one rule of the generator that picks the turn the execution uses: `place_yaw` asks -90 only when +90 has no answer above 0.10 rad, or after a failure. `best_yaw` asked both and kept +90 unless -90 was better by 0.05; every record used +90.

## What belongs to each task alone
- **Drawer.**
  - `task_place_spec`: the table (height measured), region x 0.45-0.78, y 0.02-0.42 (inside the monitor's table window), the swept volume + 0.04 m excluded. Seeds (0.61, 0.25) ×40, (0.66, 0.31) ×8, (0.58, 0.27) ×1, and the records' range.
  - `task_place_clear` (things the bottle prompt returns), `task_bottles` (the swept volume), `task_predict`, the drawer skills, the monitor.
  - Reason: the swept volume and the remembered table places exist only in this task.
- **Bottle.**
  - `task_place_spec`: the measured cabinet top as surface and region, a 0.035 m inset, the rule point as seed (×60), and the records' range.
  - `task_place_clear` (inside the top), perception of the top and the others, `wb_finish`, the monitor.
  - Reason: the target surface is this task's goal.
- Both accounts add `pool_account()` to stable_relocation. The drawer account no longer calls the scene's move the robot's (package change).

## Adapted from the reference
- **Excerpt 1** (full-frame heightmap): taken: the whole agentview frame as a cloud via `mask_to_point_cloud` of a true mask, cropped, binned in 1.5 cm cells keeping the highest point. Changed:
  - the crop is the task's place region ± 0.16 m and z -0.06..0.6, not a fixture's median;
  - point reading is bounded (stride over 100000);
  - cached per observation;
  - cells without a point are kept as unknown and never taken as free;
  - the surface height is the task's (cabinet top) or the 0.25 quantile of the region's cells (table), not the 0.05 quantile.
  - (`scene_cells`, with a comment.)
- **Excerpt 2** (shadow occupancy, search over candidates, rank by clearance): taken: the idea of ranking candidates by the clearance to observed points and turning down a candidate whose clearance is below a line. Changed:
  - the camera's shadow is not modelled; unseen cells are unknown;
  - the gap is measured to cell centres and to bottle disks;
  - the lines (0.005 / 0.02 m) come from this project's records.
  - (`place_eval`, `place_verdict`, `place_score`.)
- **Excerpt 4** (two placements and their order): not taken as a rule. The planner compares the orders through the predicted `placed` occupancy (A34) and the pool costs.
- **Excerpt 3** not used.

## Missing interface
- **A clock for a program.** The generator cannot record its own wall-clock cost (no time function in `api.md`; `get_task_context().metadata` gives steps, not seconds). The smallest general extension: a read-only `elapsed_s` in the task context's metadata, the episode's wall clock in seconds. What is handed over records counts (points read, cells, grid size, solver calls) instead.
