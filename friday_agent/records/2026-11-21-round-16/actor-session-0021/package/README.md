# standing_bottle_relocation (session 0021; 0020 + the changes below)

## Session 0021 (assumptions.md A56-A58); every new item is a hypothesis until a run shows it
| what | where / how called / returns | reads and changes | evidence of need |
| --- | --- | --- | --- |
| **checked way down first in every put-back** (execution, replaces 0020's "retrace first") | `put_back(bx, by, z_meas, zc, gq, rec)`: `set_down_level(bx, by, z_meas, gq, rec)` (checked `bottle-place-high`, 2 requests) first; on `no_path` → `retrace_down` | `rec["motion"]` (state/kind of the checked way down) | **verified** drawer 0192 steps 514-860 (retrace first beside a bottle 0.095 m away: stalled 129 steps at 633, resent at 680, gripper empty at 700, `bottle_lying` 860); 0187 step 504: the checked way down validated over the same origin |
| **retrace only after no answer / a failed search; on the lift's joint path** (execution) | `retrace_down(bx, by, z_meas, gq, rec)` → set_down_level's result or `no_path`. Needs: hand ≤ `RETRACE_XY` from the origin; the checked way down `unknown`, or `refused` with kind `no_result`/`plan_failed`; footprint not occupied (`origin_free`). Then: when no joint is > `RETRACE_JOINT_TOL` (0.03 rad) from where `bottle-lift2` ended, `joint_retrace("bottle-retrace-joints", STATE["lift_joints"])` (one `move_to_joints` to the joints measured after `bottle-lift1`; reached = hand within 0.01 m of that pose); else the pose retrace (`move`, **1 try**), only when a fresh `look_bottles("retrace")` shows no standing bottle 0.06-0.12 m (`RETRACE_HELD_R`, `RETRACE_CLEAR`) from the vertical | writes `rec["retrace"]` (`joints`, `reached`, `sent`, `corridor`, or `why_not`), `rec["retrace_check"]`; `relocate_bottle` writes `STATE["lift_joints"]` (`j1`, `p1` after lift1; `j2l` after lift2) | as above. One-bottle starts: every retrace reached in one try (0191 step 523, 0193, bottle 0196) |
| **no press after the fingers read empty** (execution) | `set_down_lost(now, rec, label)` → True when the reading ≤ `HOLD_MIN` after `bottle-place`/`bottle-place-2`: result `lost`, open, rise 5 cm; `set_down_level` returns `lost` | `rec["lost_at"]`, `rec["lost_reading"]`, `STATE["holding_bottle"]` = None | drawer 0192: empty at 700, two more downward moves (803, 860) |
| **no second try inside an execution** (execution) | `REGRASP_MAX` 0: the loop in `relocate_execute` makes no round; a put-back for lack of an answer returns failed and the planner revises | none | **verified** drawer 0193 step 848, bottle 0196 step 762: the second try's carry timed out again; declared 3170 / 2070 against 2670-2690 / 1730 from the same starts without it |
- **Shared by both tasks** through `relocate_bottle` (one entry, one code). No task file changed.
- **Never tried**: `joint_retrace` (whether `move_to_joints` back to the lift-1 joints follows the lift's path and reaches within 0.01 m), the corridor look, `set_down_lost`. Evidence in each task: drawer (0192, 0193), bottle (0196) for the need; none yet for the remedy.

## Session 0020 (assumptions.md A50-A54); status after the runs (drawer 0189-0194, bottle 0195/0196): A50 confirmed; the request without the hold never answered (4/4 timeouts); the second try never answered (0/2, now off); the retrace first stood in one-bottle starts and lost a bottle beside a second one (replaced); A54 not exercised
| what | where / how called / returns | reads and changes | evidence of need |
| --- | --- | --- | --- |
| **`placed` only from set-downs** (model) | `relocate_execute` writes `result` into its `STATE["relocations"]` entry. `relocation_facts(bottles)` → `(moved, placed)` as before, but a relocation whose result is not `placed` gives no place | `STATE["relocations"]`, `STATE["placed_seen"]` | **verified** drawer 0162 step 2129, 0177 step 2178, 0188 step 2114, bottle 0167 step 1770: done, completion holds, `placed` contradicted (the put-back's place 0.042 m from the new one), judged failed, one revision spent |
| **carried request without hold after `unknown`** (execution) | `free_move(...)`: when the first carried request is `unknown`, the second keeps `carried` + `absent` and drops `hold_orientation`; a validated path is sent only when `max_orientation_deviation_deg` ≤ `CARRY_TILT_MAX` (10), else the try is `unknown` with kind `tilt ...` and `not_sent`. `held_plan(label, pos, quat, carried, absent, start)` → the plan dict with `hold` does the same for `relocate_validate`'s carry and descent | `report["moves"]` tries carry `hold`, `tilt` | **verified** drawer 0163/0179: 34 timeouts each, all carried + hold; 0163 step 978: the uncarried approach validated 5/5 between the carry's 5 timeouts. Never tried: whether a request without the hold is answered, and how far such a path turns the hand |
| **retrace first over the origin** (execution) | `put_back`: the hand within `RETRACE_XY` of the origin → `retrace_down` first (footprint check unchanged); `no_path` from it (footprint occupied) → the checked way down | `rec["retrace"]`, `rec["retrace_check"]`, `rec["motion"]` | **verified**: 13 put-backs over the origin (drawer 0161-0188, bottle 0167/0185): the checked way down answered once (0187), was refused in 0161/0173/0186 and timed out in the rest; every retrace stood |
| **second try in the execution** (execution) | `regrasp_reason(rec)` → text or None. `relocate_execute` calls `relocate_bottle` once more at `rec["origin_taken"]` when four things hold: result `put back`, carry state `unknown`, place not invalidated, at least `RELOCATE_MIN_STEPS` left (`REGRASP_MAX` 1) | new records carry `retry_of`, the first one `regrasp`; `STATE["relocations"]` keeps one entry per execution | **verified**: drawer 0162/0177/0188, bottle 0167/0185: the carry that timed out at about step 483 validated in the next relocation, 500-1000 steps later |
| **vertical descent at the place** (execution) | `vertical_descent(px, py, z_to, gq, rec, surface, key)` → `down` / `not_sent` / `short` / `lost` / `ended`. Called from `set_down_level(..., vertical=True)` (only from `relocate_bottle` at the place) and `set_down_raised`, only after the checked way down was `unknown` | `origin_free(x, y, hand_z, surface)` (the new `surface` argument); `rec["place_vertical"]` | none in a record: every way down at a place after a validated carry validated. Guards against the 0159-like end (the way back unanswered too, bottle held over the place) |
| **accounts** | `held_account` lists second tries and vertical descents as well. Drawer `conclude`: a put-back with no later grasp counts as stable when the last observation shows a standing bottle within 0.03 m of `origin_taken` | read only | drawer 0163/0179: `stable_relocation` unknown with the bottle standing at its origin |
- **Shared by both tasks** through `relocate_bottle` and its entry. Nothing of this session is task-specific except the drawer account line.
- **Never tried**: every row but the first's diagnosis. Open: whether a request without the hold is answered when one with it is not; whether the planner's reported turn is small on a carry; whether a second try within about 300 steps finds the planner answering (the records show 500-1000); the vertical descent at a place.

## Session 0019 (assumptions.md A45-A48); status after the runs: the held bottle's `absent` did not help (A45 contradicted), the retrace put-back worked in every run (A46 confirmed), the guards were not exercised (A47)
| what | where / how called / returns | reads and changes | evidence of need |
| --- | --- | --- | --- |
| **held bottle's points left out** (execution) | `held_absent(hand_xyz, held)` → `[cylinder]` or None; `free_move` passes it as `absent` from its second request on when `held` is given (carry, place-high, way back) | reads nothing else; `report["moves"]` tries say `absent: held bottle` | 0159 step 466, 0157/0158 step 483: 4/4 carried requests `unknown/timeout`; 0150/0151/0156 step 485: the descent over the origin `plan_failed` ×2; the validation (with `absent`) had validated the same legs at step 0. Cause not decided |
| **put-back by retracing the lift** (execution) | `put_back` → `set_down_level(..., retrace=None)` → on `no_path`: `retrace_down(bx, by, z_meas, gq, rec)` → `origin_free(bx, by, hand_z)` → `{verdict free/occupied/unknown, seen, occupied, crop_top}`; then `set_down_level(..., retrace=why)`: `move("bottle-retrace-down")` (2 tries, stops at a cancel) to grasp + 0.03, the records' last centimetres, `release_and_clear` | needs the hand ≤ 0.02 m from the vertical over the origin (`RETRACE_XY`); a fresh frame (`scene_cells(..., fresh=True)`, cropped 0.02 m below the held bottle's bottom, `RETRACE_BELOW_HELD`) with ≥ 3 cells of the footprint 0.03 m above the surface → no retrace; unknown footprint → retrace (the move stops short at a contact, and short never opens). Writes `rec["retrace"]`, `rec["retrace_check"]`; result `put back` / `held` / `lost` | the six runs above ended `held`; 0159 stopped with the bottle in the hand; the drawer runs grasped the handle with it |
| **guards for a bottle in the hand** | `bottle_in_hand_now(st)` → bool (`STATE["holding_bottle"]` set and the reading in (0.04, 0.75)); `relocate_candidates` returns [] (`STATE["reloc_none"]` says why); `relocate_execute` returns failed `bottle_in_hand` and sends nothing | reads `STATE["holding_bottle"]` | 0156-0158: the next skill ran with the bottle held (the skill's first action opens the gripper) |
| **accounts** | `held_account(st)` → `("none"/"in_hand"/"dropped", text)`; `safe_stop_account(goal_seen, robot_changes_n, held_state, why)` → `(status, text)` | read `report["bottle"]["relocations"]`, `STATE`; change nothing | drawer 0156: `carried_bottle_lost` 1920 while the account said no_unintended_effect held |
- **Tasks.** Drawer: fact `bottle_in_hand` (from `bottle_in_hand_now`), `holding_handle` false while it is true, `hand_free` fails, `grasp_candidates` empty, `grasp_execute` sends nothing; both `conclude`s call the two accounts and add `safe_stop`. Bottle: its `held`/`bottle_where = in_hand` already kept `task_bottles` empty.
- **Never tried**: all four rows. Whether `absent` at the hand is accepted with a `carried` cylinder at the same place, and whether the checking planner then answers, is open; the retrace and `origin_free` have never run; the cell thresholds are the place recheck's.
- **Evidence in each task.** Drawer and bottle both showed the `held` endings (above). Nothing of this session has evidence of working in either task.

## Session 0018 (assumptions.md A38-A43); status in assumptions.md: recheck verdicts and the checked return confirmed (drawer M runs), the put-back after an invalid place failed (A46)
| what | where | does | evidence of need |
| --- | --- | --- | --- |
| **place recheck** (execution) | `place_recheck(bx, by, px, py, surface_z, seen)` → `{verdict valid/invalid/unknown, why, bottles, cells, step}`; called by `relocate_bottle` after `bottle-lift2` and the `carry-start` look, no control step between them | invalid only on positive evidence: a standing bottle-like thing of the look within body gap 0.01 of the place (not within 0.06 of the hand or the origin), or ≥ 3 cells of a fresh agentview frame (`scene_cells(lo, hi, fresh=True)`: not cached, not a perception call) within 0.035 m standing 0.03-0.35 m above the place's surface (`carry_bottom` + `surface_dz`). Invalid → `put_back`, result `put back` with `place_invalidated`; `relocate_execute` returns failed `place_invalidated: ...`. Keeps `STATE["place_rechecks"]` (last 8); `pool_account` lists them | drawer 0129 (scene's move to 0.057 m from the place by step 280, set down there, account violated); drawer 0128 (move at 420, carry refused at 483) |
| **refusal asked again** (execution) | `free_move` | a refusal of kind `no_result`/`plan_failed` is asked once more within the same two requests; others are final | drawer 0128 step 483 (`no_result`; validated at step 0) |
| **checked return** (execution) | `return_to_start`, new `home_joints` | `free_move("home-checked", start pose)`; reached → a joint servo only when every joint is within 0.25 rad; cancelled/short/ended → nothing more is sent; refused/unknown → the records' return, noted `home: unchecked fallback`. `STATE["last_home"]` and `home=` in the execute evidence | K runs: a 142-152-step failed unchecked move in every return; 0128's second return 0.1215 m off (ee contradicted) |
| gap to a known bottle | `GAP_DISK_MIN` 0.005 → 0.02 | `place_verdict` / `place_observed` | drawer 0106 (gap 0.006, bottle_lying 1540); 0093/0099/0123 stood at ≥ 0.0245 |
| relocation guard | `RELOCATE_MIN_STEPS` 900 → 1450 | no relocation starts with fewer steps left | K relocations 1148-1428 steps |
- **Never tried**: every row above. `place_recheck` has never run; its thresholds rest on the place verdict's own (cells, disks) and on 0129's 0.057 m. The checked return has never been asked; whether a path to the start pose is found from a release pose, and how long it is, is open.
- **Tasks**: both tasks take these through the shared skill unchanged; the drawer's account counts a put-back as stable when a later relocation grasped the same bottle at its origin (drawer `conclude`).

One source, `bottle_relocation.py`, is loaded before each task's `program.py`. Nothing runs at load. It holds:
- the shared skill **`relocate_bottle`**: its entry in `skill_model.json` and every function the entry names;
- the helpers both tasks call: motion, gripper, perception (agentview, hand camera, **0017:** the whole frame as 1.5 cm cells), solver, change attribution, and the accounts.

Both tasks take the skill by name: drawer ("Open the middle layer of the drawer") and bottle ("Put the wine bottle on the top of the drawer").
**verified** = a record shows it (`<task> <episode> step <n>`); **hypothesis** = no record shows it yet. Assumptions: `assumptions.md` (A30-A37 new in 0017).

## What a task must provide
- **Five functions the skill calls (0017).** Each task defines all five; the package does not.
  - `task_bottles(facts)` → the bottles to move: `[{x, y, top, standing, bottom?, score?}]`.
  - `task_place_spec(facts, bottle)` → **new (replaces task_places / task_place_tried)**: `{surface, surface_z (None: measured in the frame), region [x_lo, x_hi, y_lo, y_hi], exclude [{name, x_min, x_max, y_min, y_max}], step, reach [r_lo, r_hi], min_inset, seeds [[x, y, set-downs that stood, records]], experience {gap_cell, gap_disk, inset, reach, carry_max, unknown_ring_max, records}}`; None when the task has no region.
  - `task_place_clear(facts, binding)` → a status (required, geometry: drawer, swept volume and things the bottle prompt returns; bottle, inside the top's extents).
  - `task_predict(facts, binding)` → the task's own predicted facts after a relocation.
  - `task_carry_things(facts)` → the things to pass over: `[{name, x, y, top, box?}]`.
- **Facts.** `joints`; `bottles` (x, y, top, standing, lying, bottom optional); `moved` and `placed` (from `relocation_facts`; `placed` is also predicted by `relocate_predict_placed`); `changes`; optionally `holding_handle` and `ee`.
- **State.** The task sets `STATE["start"]` at its first observation and adds 1 to `STATE["observations"]` at each, before it computes `changes`.

## The shared skill `relocate_bottle` (declared `"pool": true`, 0017)

| part | function | what it does |
| --- | --- | --- |
| candidates (pool) | `relocate_candidates` → `place_pool` → `pool_binding` | For each bottle of `task_bottles`: up to 6 places (3 each for two bottles, 2 for three), distinct by 0.05 m, ranked; the bottles' lists interleaved; at most 6 bindings, each with its own `cost_steps` (`place_cost`), then up to 16 `rejected` entries with their reasons. After a failed relocation of a bottle at the same spot: its first place with the other turn first and a grasp 8 mm lower (as before). |
| reachable (required, solver) | `relocate_reachable` | IK at the neck and the set-down (and the raised carry); margin > 0.10 rad. Cached answers. |
| place_clear (required, geometry) | `relocate_place_clear` | delegates to `task_place_clear` |
| **place_observed (required, geometry, new)** | `relocate_place_observed` | judged now on the frame's cells and the facts (`place_frame`, `place_eval`, `place_verdict`): footprint ≥ 0.85 seen supported and nothing higher, body gap ≥ 0.005 to bottles / planned places, ≥ 0.02 to occupied cells, inset ≥ the task's minimum. Unknown with no cells |
| place_tried (advisory, learned) | `relocate_place_tried` | holds for class `observed`; fails for `failed_here`; unknown otherwise (never a success estimate for an untried place) |
| **place_similar (advisory, hypothesis, new)** | `relocate_place_similar` | holds for classes observed/similar (measures within the records' range), unknown otherwise |
| upright, carry_clear (advisory) | `relocate_upright`, `relocate_carry_clear` | unchanged |
| effects | `relocate_predict` (+`task_predict`), `relocate_predict_placed`, `relocate_predict_hand` | unchanged; `placed` now also feeds `place_observed` and the next generation (planned occupancy, A34) |
| execute | `relocate_execute` → `relocate_bottle`, `return_to_start` | unchanged motion and gate (A25); **0017:** the record keeps `place_class` and `place_measures` of the executed binding |
| completion / deviation | `relocate_completion` / `relocate_deviation` | unchanged |

### Generation (`place_pool(facts, b, spec, per_bottle, failed_here, both, seed)` → `(pool, rejected, gen)`)
1. `place_frame`: `scene_cells(lo, hi)`. The whole agentview frame (`mask_to_point_cloud(depth > 0)`) is cropped to the region ± 0.16 m and z from the table to 0.6, and binned in 1.5 cm cells that keep their highest point. At most 100000 points are read; the result is cached per observation. Not perception calls (task.md). Adapted from the reference, excerpt 1.
   - The surface height comes from `task_place_spec` or the 0.25 quantile of the region's cells.
   - Known bottles and planned places become disks (`place_disks`); their cells and those of the bound bottle are `skip`.
   - Cell states (`cell_state`): support (within 6 mm), occupied, below, unknown (no point; never free).
2. Candidates: the task's seeds plus a grid (`step`, at most 200 points), less the `exclude` boxes and the reach band. Then `place_eval` + `place_verdict` (as `place_observed`).
3. Class (`place_class`): observed / similar / untested / failed_here (`place_failures`: a failed relocation's place, unless an invalidation explains it). Score (`place_score`): gap, inset, unknown ring, carry. Order (`place_key`): class, then set-downs at the seed, then score. Distinct by 0.05 m.
4. Solver in that order (`place_yaw`: +90 first, -90 only when +90 fails or after a failure of this bottle) until `per_bottle` places, at most 30 solver calls in the call and 240 in the episode (`STATE["ik_calls"]`, `gen_ik`).
5. Records: `STATE["generations"]` (last 12: frame size, surface z, grid size, rejected by reason, duplicates, solver calls, pool with class, place, gaps, inset, turn, lift); stdout `scene_cells ...`, `place_pool ...`; the planner's `generation` rows.
- **Evidence.**
  - **verified**: the frames the thresholds rest on: 0076 step 0 (table -11 mm, cream cheese +7, plate rim +5..+8, stove +13) and 0086 step 0 (top 215-216 mm). The seeds' outcomes: drawer (0.61, 0.25) about 40, (0.66, 0.31) 8, (0.58, 0.27) 1 (0078 step 1543); bottle about 60 at the rule point.
  - **verified (0018)**: the generator ran in drawer H/J/K/L (0093-0129) and bottle W/Y/Z (0113-0131). Pools had rejections by reason (0122: inside 30, footprint 66, gap 19, reach 17). Guided runs chose `observed` when one was in the pool. Places no record had used stood: drawer 0098 (0.51, 0.41), 0104 (0.72, 0.14), 0109 (0.75, 0.23), 0128 (0.72, 0.2); bottle 0118 (0.3096, -0.2477), 0119 (0.3346, -0.1977).
- **Never tried.** A thing on the cabinet top; a cluttered table where all seeds are occupied; three bottles; depth frames under another name than `depth_m` / `depth`.

### Execution (unchanged since 0016; control steps sent by `move` / `gripper_cmd` / `move_to_joints`)
1. Approach and look from the pre-grasp (`approach_move`, `look_bound`). Re-aim at 0.015-0.04 m.
2. Descent. A monitor cancel stops the move, and a look decides what follows.
3. Gate before the close (`grasp_gate`): present → close; moved → no close (`grasp_invalid`); unverified → relook from above, a second descent only on present.
4. Grasp, lift, `carry-start` look, carry, set-down, release, return.
- **Returns.**
  - `done` (placed);
  - `cancelled`/`bottle_moved`;
  - `failed`: `grasp_invalid`, `grasp_unverified`, missed, lost, aborted.
- **verified**:
  - the gate: bottle 0082-0084, 0088, 0089, 0091 and drawer 0078/0079 stopped every close at a bottle that had left; 19 runs show "closes at an invalid target: 0";
  - the hand camera's `elsewhere`: drawer 0078 step 286;
  - the hand camera's `near` has never been exercised.

## Helpers a task calls
- **`pool_account()`** (new) → text: generation calls, the generator's solver calls, rejections by reason, the last pool, and every executed relocation with its place, class and result. Reads `STATE["generations"]` and `report["bottle"]["relocations"]`; changes nothing. Called in both tasks' `conclude` (requirement stable_relocation). Hypothesis (never run).
- **`grasp_account()`, `interrupt_account()`, `invalidation_lines(history)`**: unchanged. **verified**: "held" in all 19 runs of 0074-0092.
- **`relocation_facts(bottles)`** → `(moved, placed)`. Unchanged; **verified** in both tasks.
- **`compute_changes`** (drawer `changes`) and **`attribute_move(from, to, path, standing=False)`** (both tasks).
  - **0017 (A30)**: for a standing thing that stands again, "scene" when all of these hold (`invalidation_explains`, `low_travel`):
    - an invalidation since the previous observation (`obs`, no close: `closed` false) has its binding at `from`;
    - its look saw a bottle within 0.08 m of `to`;
    - the hand's sideways travel below z 0.20 within 0.10 m of `from` was < 0.02 m.
    - `seen_at` says so.
  - Evidence of need: drawer 0078 (account "violated" for the scene's 0.10 m move). Hypothesis that it fixes it.
  - The 0016 sightings rule: **verified** drawer 0080.
- **Perception, motion, gripper, solver, other**: unchanged.
  - `best_yaw` is kept; the generator uses `place_yaw`.
  - `ik_joints` now counts calls in `STATE["ik_calls"]`.
  - `record_invalidation` now records `obs`; a `closed_at_invalid` entry gets `closed`.

## Shared state
- `STATE`: as in 0016 plus **cells_cache, ik_calls, gen_ik, generations** (0017); invalidations carry `obs` and `closed`.
- Also `report`, `FLAGS`, `FRAME`, `GRASP_Q`. The new constants, each with its record, are at the head of the source (LOW_Z … CLASS_ORDER).

## ENGINEERING: compatibility edits for the planner that checks collisions (operator, 2026-11-20, framework 0.19.0)

This section and every place of `bottle_relocation.py` marked `ENGINEERING` were written by the operator, not by an
actor session. They are compatibility edits: they let this package ask the planner of motions that checks collisions
(`api.md`: `plan_motion`, `execute_trajectory`; `skill_guide.md`, section 14). Nothing of the candidates, the
conditions, the effects, the classes of places, the costs, the looks, the gate before the close, the attribution of
changes, the monitors or the tasks' own programs was changed.

| edit | where | what |
| --- | --- | --- |
| E1 | `move` | keeps how its last call ended in `STATE["last_move"]`: the control steps it sent, and whether it was refused before any |
| E2 | `checked_plan`, `free_move`, `carry_checked`, `held_things`, `plan_brief` (new) | a move on a path the checking planner validated: reached / refused / unknown / cancelled / short / ended. A refusal and a missing answer send no control step. After a monitor's cancel the rest of a path is discarded; what follows is a look and one new request from where the hand is. No straight line is used in place of a checked path |
| E3 | `approach_move(..., checked)`, three call sites in `relocate_bottle`, `no_checked_path` (new) | the approach to the pre-grasp above the bound bottle goes on a checked path. No path: the skill ends with nothing taken (`refused`, or `no_answer` when the planner gave no answer) |
| E4 | `relocate_bottle`, `set_down_level`, `set_down_raised`, `put_back` | the carry goes on checked paths with the bottle in the hand and the hand's orientation held: at the carry height to above the place (in place of three straight legs and the carry-fix), then down to the height from which the set-down starts. The vertical lift after the close and the last centimetres of a set-down are what they were |
| E5 | `relocate_validate` (new), named as `validate` in the skill's entry | the three checked motions of a step, asked before it is executed: the approach from where the arm is; the carry and the descent from the configurations they would start in, with the bottle in the hand and its standing points taken to be absent |
| E6 | `set_down_level`, `set_down_raised`, `put_back` | the hand opens only after a descent that was executed: on the same surface when the hand came down to within `RELEASE_MAX_ABOVE` (0.02 m) of the height it grasped at; on a raised surface when a downward move that sent control steps ended short. A downward move that was refused before any control step is not a contact. Without that evidence the bottle is put back where it was taken; when that cannot be done either it stays in the hand (`held`) |
| E7 | `relocate_execute`, `reloc_text` | the three new endings (`refused`, `no_answer`, `held`) are told as failed, with what happened; with the bottle still in the hand the arm does not return to its start |

Not on checked paths, as before: the descent to a bottle and the lift after the close, the last centimetres of a
set-down, the rise after a release, the return to the start pose, and every move of a task's own skills.
