# standing_bottle_relocation (session 0023; 0022 + the changes below)

## Session 0023 (assumptions.md A64-A69)
Two shared skills now: `relocate_bottle` (unchanged entry but for one watch and its `does`) and **`place_held_bottle`** (new). Both tasks take both by name.

| what | where / how called / returns | reads and changes | evidence |
| --- | --- | --- | --- |
| **`place_held_bottle`** (new shared skill, model) | Entry in `skill_model.json` (`"pool": true`, no `validate`). `held_candidates(facts, limit, history)` → up to 6 bindings (+ `rejected` entries): parameters as `relocate_bottle`'s plus `in_hand: true`, `carry` from the hand; `cost_steps` 600 + 400/m. Conditions: `held_in_hand` (required, definition), `relocate_place_clear`, `held_place_observed` (required, geometry), `held_reachable` (required, solver), `relocate_place_tried` (advisory). Effect `set_down`: `held_predict` → task_predict + `bottle_in_hand` false (when the task has it) + `placed` + the place. `held_execute(facts, binding)` → {status done/failed, evidence}: `held-up` (when lower than the carry height), `held-carry` (both `carry_checked`), then `set_down_level(..., at_place=True)` or `set_down_raised`, release, `return_to_start`. Completion/deviation: `relocate_completion`/`relocate_deviation` | Reads `STATE["holding_bottle"]`, `held_geometry`, `carry_bottom`, `held_failed_places`; appends to `report["bottle"]["relocations"]` a record with `kind: held_set_down`, `from_held: true`; appends `STATE["relocations"]` (result written after); sets `STATE["last_reloc"]`, `held_pool`, `held_none` | Need **verified**: drawer 0256/0257/0276/0278/0285/0286 (the bottle in the hand, nothing offered, 3698-3810 steps left). That it sets the bottle down is a **hypothesis**: the set-down/release code is relocate_bottle's (verified in both tasks), the entry has never run |
| **arm check after unanswered carried requests** (execution) | `carry_checked(label, pos, quat, held, pos_tol, ang_tol, surface=None)` → on `unknown` with nothing sent: `held_fallback_move` → `held_fallback(label, target, quat, held, pos_tol, ang_tol, surface)` → (state, now, entry). Frame first: a way down → `footprint_check(target, surface, hand_z, 3, 0.055)`; a way up → nothing below; a way across → `held_corridor(start, target, held, surface)` → {verdict, cells, seen, occupied, crop_top, tops}. Then `motion_check(targets, carried=None, absent=held bottle)`; `send_validated(path, …)` sends once | Writes `STATE["last_move"]` (first move's label/refusals/cancels kept; `fallback`, `frame`), `STATE["held_fallbacks"]` (last 12), `report["moves"]` entry `<label>-arm` | Need **verified** (A64: 10/10 carried checks unknown in six runs). Uncarried answers are a **hypothesis** (uncarried plans validated in every run; no uncarried check in an all-unknown run) |
| **held over the place** (execution) | `relocate_bottle`: a level set-down at the place that returns other than released/lost/ended → result `held`, `held_over_place`, no `put_back`; `relocate_execute` says so | `STATE["held_failed_places"]` | 0256-0286: the way back was unanswered in all six (A66). Hypothesis that this is better: the place_held_bottle row |
| **held bottle's cells** | `place_frame(facts, b, spec)`: `b["held_at"]` → cells within `HELD_EXCL` 0.08 m are `skip` | read only | never run |
| **attribution** | `attribute_move`: the held-bottle clause needs the path within `CARRY_CONTACT_R` 0.10 m | read only | drawer 0285 (0.1266 m, "robot", A67) |
| **relocation guard** | `relocate_candidates`: the in-hand guard is lifted where the facts say the hand is free (`facts_say_released`: predicted by `place_held_bottle`), so a second bottle can follow in a sequence | read only | drawer 0257/0278: a second bottle in the volume |
| **accounts** | `held_account(st)` (signature unchanged): held relocations first, each with whether a later `place_held_bottle` set it down; then the arm checks with their frame verdicts | read only | — |
- **Retired**: `ask_again`/`hold_still` (defined, never called; A68).
- **Tasks call**: drawer `task_predict` reads the binding's `in_hand` (no second count out of the volume); drawer `conclude` counts a held relocation later set down as handled. No new hook: `place_held_bottle` calls the five existing ones.
- **Never tried**: every row of this section. Evidence in each task: the need is in the drawer only. The bottle task never ended `held` under 0021/0022, so it gets the skill through the shared entry, untried.

## Session 0022 (assumptions.md A59-A62)
| what | where / how called / returns | reads and changes | evidence |
| --- | --- | --- | --- |
| **asking again after no answer** (execution) | `carry_checked` calls `ask_again(label, pos, quat, held, pos_tol, ang_tol)` → `(state, now)` as `free_move`. The trigger: the move ended `unknown` with nothing sent. Up to `HELD_ROUNDS` (3) rounds, each `hold_still(label, HOLD_STEPS=15)` and then `line_move(..., unknown_asks=1)`. `reached`/`short`/`refused`/`cancelled`/`ended` end the rounds. | `hold_still` → {steps, cancelled, truncated, moved, grip}: `move_to_joints` to the measured joints (tolerance 0.001), in `report["moves"]`. A cancelled hold sets `cancelled_any` and makes a look. Writes `STATE["last_move"]`: the first move's label, the refusals and cancels of all its requests, `rounds`, `line_at_fraction`; appends `STATE["ask_again"]` | need **verified**: drawer 0245 step 668 and 0246 step 774 (plan + 2 checks + back plan + 2 checks, all `timeout`; `held`). That a later ask is answered is a **hypothesis** (A59): carried requests timed out 184×, uncarried 1× (0178); a check was answered right after a plan timed out in drawer 0247/0248 and bottle 0250/0251 |
| **retrace after a refused check over the origin** (execution) | `unchecked_allowed(last, strict=False)` (only `retrace_down`). Allowed: a check refused `path_scene_*` with `line_at_fraction` ≥ `RETRACE_REFUSAL_FRACTION` (0.5), nothing sent, no cancel. `retrace_down` keeps its own gates (hand ≤ 0.02 m off the vertical, footprint not occupied) and the release rule (≤ 0.02 m above the grasp height) | read only; `rec["retrace_allowed"]` says why | **verified**: drawer 0243 step 482, refused at 0.836, then `held`. 11 drawer runs refused every carried way down over the origin; the retrace put the bottle back in 0210/0212/0225/0227 and bottle 0216/0237. Allowed after a check refusal: **hypothesis** (A60) |
| **footprint numbers** | `footprint_check` adds `tops` (≤ 4 [height above the surface, distance from the centre] of the occupied cells) and `cells_total`. `footprint_brief(check)` → text. Used in `place_descend` `why_not`, in `retrace_down`, and in `held_account`, whose text now starts with the descents | read only | 0245/0246: "occupied ()", with the numbers cut (A61) |
- **Never tried**: every row above.
- **Evidence in each task**: the need for asking again is in the drawer (0245/0246). The bottle task had the same failure under 0019 (0207/0234). The 0243 case is in the drawer; for the bottle task, put-backs went through the retrace in 0216/0237.
- **A54 status**: confirmed in drawer 0247/0248 and bottle 0250/0251, contradicted in drawer 0245/0246.

## Session 0021 (assumptions.md A54-A58)
| what | where / how called / returns | reads and changes | evidence |
| --- | --- | --- | --- |
| **checked straight way of a held move** (execution) | `free_move(label, pos, quat, held, hold, pos_tol, ang_tol, line=False)`. `carry_checked` passes `line=True`, so it covers the carry, `bottle-place-high` at the place and the origin, `bottle-back`, and `-after-cancel`. Trigger: the search answered `unknown`, or `refused` with `no_result`/`plan_failed` twice, and nothing was sent. Then `line_move(label, target, quat, held, pos_tol, ang_tol)` → `(state, now, entry)`: `reached` / `short` / `cancelled` / `ended` / `refused` / `unknown`. A check's answer replaces the search's verdict; an unanswered check leaves the search's verdict. After an `unknown` search of a held move the second search (with `absent`) is not asked any more. | `line_targets(start, target, quat)` → ≤ 8 `Pose`s ≤ 0.04 m apart. `motion_check(label, targets, carried, absent)` → {status, kind, waypoints, line_dev, turned_deg, at_fraction, result}. The first check carries the held cylinder with no `absent`. A `start_*` refusal is asked once more with the held bottle absent; an `unknown` answer is asked once more. Sent only when validated with deviation ≤ 0.015 m and turn ≤ 6°, once, by `execute_trajectory`, with the same 30-step settle as `free_move`. Writes `entry["line"]` (in `report["moves"]`) and `STATE["last_move"]` {line, line_refused, cancelled_any, checked_by}; counts `STATE["motion_checks"]` | need **verified**: drawer 0231 step 676, 0238 step 668, 0239 step 774 (4/4 searches `timeout`, ended `held`); A45 contradicted in eight runs. That a check answers there is a **hypothesis**: no record has a `motion_check` row |
| **what may follow unchecked** (execution) | `unchecked_allowed(last, strict)` → `(bool, why)`. `place_descend` calls it strict; `retrace_down` calls it not strict | Never after a monitor cancel, steps that were sent but ended short, a refused or line-deviating check, or a refusal that names a collision or the goal. strict: only after an `unknown` with nothing refused. Not strict: also after a search that found no path (drawer 0210/0227, as before) | the retrace after a cancel was possible in 0019/0020 code; no record shows it (A56) |
| **account** | `held_account` text starts with the checks (`check_motion` …) and each descent's `NOT SENT: why` | read only | drawer 0231/0238/0239: the reason was cut (A57) |
- **Tried (session 0022 reading)**:
  - the checked straight way was validated and sent in drawer 0247/0248 and bottle 0250/0251, and unanswered in drawer 0245/0246;
  - one refusal: drawer 0243, over the origin, which withheld the retrace until session 0022 (A60);
  - a line deviation, a `start_*` refusal and a cancel of a checked way were never seen.
- **Evidence in each task**: the need is in the drawer (0231/0238/0239) and in the bottle task (0207/0234, same failure under 0019; 0217/0235/0240 recovered by the unchecked descent, which stays as the last resort).

## Session 0020 (assumptions.md A50-A53)
| what | where / how called / returns | reads and changes | evidence of need |
| --- | --- | --- | --- |
| **descent at the place after no answer** (execution) | Called from `set_down_level(px, py, z_meas, gq, rec, None, at_place=True)` (from `relocate_bottle` only) and from `set_down_raised`, when `bottle-place-high` ended `unknown`. Calls `place_descend(px, py, z_target, surface, gq, rec)` → `"reached"` / `"no_path"` (not sent) / `"not_down"` / `"lost"` / `"ended"`. When it is sent: `move("bottle-place-descent")`, 2 tries, stops at a cancel (then one `look_bottles`, nothing resent). After it come the unchanged last centimetres and release rules. | Sent only when all of these hold: `STATE["last_move"]` is `unknown` with no refused try and not `-after-cancel`; the hand is ≤ 0.02 m from the place's vertical; `validated_descent(px, py)` shows the search's validation of this place with its descent `validated`; `footprint_check(px, py, surface, hand_z, 3, 0.055)` is `free`. Writes `rec["place_descent"]` {sent, reached, at, cancelled, check, validation, why_not}. | drawer 0203 step 668, bottle 0207 step 650: 4/4 requests after the carry `timeout`, ended with the bottle in the hand |
| **footprint check** | `footprint_check(x, y, surface, hand_z, inner_min=1, outer_r=0.035)` → {verdict free/occupied/unknown, seen, occupied, crop_top}. `origin_free(bx, by, hand_z)` is now `footprint_check` with the origin's surface, 1 cell and 0.035 m (as in 0019). | One fresh agentview frame (`scene_cells(..., fresh=True)`), cropped 0.02 m below the held bottle; no control step, not a perception call. | origin: **verified** free in bottle 0204/0206, drawer 0163/0179; place: never run |
| **validations kept** | `relocate_validate` appends {origin, place, descent status, step} to `STATE["validated_places"]` (the last 8); `validated_descent(px, py)` → the last entry within 0.01 m of the place, or None | sends nothing | (A50 b) |
| **`placed` only for set-downs** (model) | `relocation_facts(bottles)`: a relocation's place enters `STATE["placed_seen"]` only when its result is `placed`; `relocate_execute` writes `STATE["relocations"][-1]["result"]` | `STATE["relocations"]`, `STATE["placed_seen"]` | drawer 0162/0177/0188, bottle 0167/0206: a placed bottle listed twice, step judged failed |
| **accounts** | `held_account` also lists every `place_descent` (sent or why not); the drawer's `conclude` counts a last put-back seen standing at its origin as stable | read only | drawer 0163/0179 said `unknown` for a bottle standing at its origin |
- **Never tried**: `place_descend` and `footprint_check` at a place, and `placed` restricted to set-downs. Every row is a hypothesis.
- **Evidence in each task.** The need is shown in both tasks (above). Not shown to work in either task.

## Session 0019 (assumptions.md A45-A48); status in assumptions.md: retrace put-back and the guards confirmed (drawer 0163/0179/0203, bottle 0204/0206); `absent` never answered (A45 contradicted)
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
- **`relocation_facts(bottles)`** → `(moved, placed)`. `moved` is unchanged (**verified** in both tasks). Since session 0020, `placed` counts only the places of relocations whose result was `placed`. Before that, a put-back's place was counted too, so a bottle could be listed twice; that was **verified** in drawer 0162/0177/0188 and bottle 0167/0206. The restriction is a **hypothesis** until a run shows it.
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
  - Session 0022 adds `STATE["ask_again"]` (one entry per move asked again) and `last_move` keys `line_kind`, `line_at_fraction`, `rounds`.
  - Both tasks read the account helper `held_account(st)` → `(state, text)` (signature unchanged; text order changed, A61). The tasks call no new helper.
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
