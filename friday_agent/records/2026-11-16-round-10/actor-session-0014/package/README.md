# standing_bottle_relocation (session 0014)

One source, `bottle_relocation.py`, is loaded before each task's `program.py`. Nothing runs at load. It holds:
- the shared skill **`relocate_bottle`**: its entry in `skill_model.json` and every function the entry names;
- the helpers both tasks call: motion, gripper, perception, solver and change attribution.

Both tasks take the skill by name: drawer ("Open the middle layer of the drawer") and bottle ("Put the wine bottle on
the top of the drawer"). Records are cited as `<task> <episode> step <n>`. **verified** means a record shows it;
**hypothesis** means no record shows it yet. The assumptions it answers are A1-A16 of `assumptions.md`.

## What a task must provide

- **Six functions the skill calls.** Each task defines all six; the package does not.
  - `task_bottles(facts)` returns the bottles to move, in order: `[{x, y, top, standing, bottom?, score?}]`.
  - `task_places(facts, bottle, history)` returns places in order of preference: `[{x, y, surface_z or None, surface, clear, why}]`.
  - `task_place_clear(facts, binding)` and `task_place_tried(facts, binding)` return a status.
  - `task_predict(facts, binding)` returns the task's own predicted facts after a relocation.
  - `task_carry_things(facts)` returns the things to pass over: `[{name, x, y, top, box?}]`.
- **Facts.** `joints`; `bottles` (x, y, top, standing, bottom optional); `moved` and `placed` (from `relocation_facts`);
  `changes` (entries with `by` "robot" are deviations; kind `not_seen` is ignored); optionally `holding_handle` and `ee`.
- **State.** The task sets `STATE["start"] = {p, q, j, j_raw, g}` at the first observation and adds 1 to `STATE["observations"]` at each one.

## The shared skill `relocate_bottle`

| part | function | what it does |
| --- | --- | --- |
| candidates | `relocate_candidates` | One binding per bottle of `task_bottles`, with the first clear place that has a turn (`best_yaw`) and the lift from `carry_plan`. After a failed relocation at the same position it also offers the other turn and a grasp 8 mm lower |
| reachable (required, solver) | `relocate_reachable` | IK at the neck and at the set-down, plus the carry end and the lift when the carry is raised; margin > 0.10 rad |
| place_clear (required, geometry) | `relocate_place_clear` | delegates to `task_place_clear` |
| place_tried (advisory) | `relocate_place_tried` | delegates to `task_place_tried` |
| upright, carry_clear (advisory) | `relocate_upright`, `relocate_carry_clear` | the bound bottle is standing; reports the 0.14 carry or the raised one |
| effect relocated | `relocate_predict` | `moved` gains the origin; merged with `task_predict` (moved 0.03, ee 0.03) |
| effect placed_upright | `relocate_predict_placed` | `placed` gains the place. **Tolerance 0.05 since session 0014** (was 0.03; drawer 0048 step 2496) |
| effect hand_released | `relocate_predict_hand` | `holding_handle` False (only when it was True) |
| execute | `relocate_execute`, which calls `relocate_bottle` then `return_to_start` | see below |
| completion | `relocate_completion` | a standing bottle within 0.05 of the place, nothing within 0.03 of the origin, and on a raised surface the bottom within -0.03/+0.05 of it |
| deviation | `relocate_deviation` | `robot_changes(after)` |

### Execution (control steps sent by `move` / `gripper_cmd` / `move_to_joints`, called from the functions named)
1. **Approach.** If needed it passes over named things (`bottle-clear-*`), then opens the gripper. **`approach_move`** (session 0014) takes it to the pre-grasp at top + 0.08.
2. **Look** (`look_bound`) from the pre-grasp. The skill stops with result `moved` when nothing bottle-like is within 0.04 and a standing bottle is 0.06 or more away. It re-aims when the bottle is 0.015-0.04 off.
3. **Descent.** `approach_move` to near (top + 0.02), then to the neck. **A monitor cancel during any approach move** stops that move (no further try). The skill then looks from where the hand is. If the bottle is elsewhere it ends with result `moved`, `rec["monitor_cancel"]` set to the monitor's event name, and a rise when it was low. Otherwise the move is sent again once.
4. **Grasp.** It closes. The bottle counts as held when 0.10 < reading < 0.75, and still held above 0.04 after a 2 cm lift. A second attempt is made only at a bottle seen within 0.04.
5. **Carry and set-down.** As in session 0013: `set_down_level` (table rule) or `set_down_raised` (contact stepping), then `release_and_clear`.
6. **Return** (`return_to_start`), raised over named things.
- **Returns.** `done` when placed, also when the episode ended after the release. **`cancelled` with reason `bottle_moved`** when a monitor cancel during the approach was followed by a look that saw the bottle elsewhere (declared in the entry: then `failed`). `failed` otherwise.
- **Changes.** It appends to `STATE["relocations"]` (removed when the result is `moved`) and sets `STATE["placed"]`, `STATE["holding_bottle"]`, `GRASP_Q`, `report["bottle"]` and `FLAGS["last_cancel"]` / `FLAGS["last_reason"]` (through `summarize`).

### Evidence
- **Drawer (verified).** Relocations judged as_predicted: 0050 steps 852 and 2506 (from the bar, carry_z 0.3283, lift 0.203), 0045, 0047, 0049 (compact evidence) and 0048 step 863. Drawer 0048 step 2496: completion held but `placed` was contradicted under 0.03 (A13). Release_dz 0.0016/0.0024 (0050).
- **Bottle (verified).** Raised set-down blocked 0.0126-0.0134 short, carry_z 0.4115-0.4123, declared during the rise (0012 at 1230, 0017 at 750, 0018 at 1370, 0019 at 750). The look stopped the skill with `moved`: 0012 step 223 (bottle moved by the scene before step 100). Close on air read 0.05, then `missed` without a lift, then the retry look gave `moved`: 0018 steps 262-318. Both were rebound and placed.
- **Hypotheses (never run).** `approach_move` with a monitor cancel; the `cancelled`/`bottle_moved` return; `attribute_move`; tolerance 0.05; the carry-fix, the put-back, the clearance over named things.
- **Never tried.** Lying bottles (no candidate); three or more bottles; a pitched hand at an open drawer; a thing on the cabinet top; the scene moving something onto the place during the carry (nothing looks at the place before the set-down).

## Helpers a task calls

**Motion and gripper**
- `read_state()` returns {p, q, g, j, j_raw}. It sets `FRAME["base"]` and appends to `STATE["path"]`.
- `summarize(result)` returns {ok, status, steps, truncated, cancelled, monitor_request, reason, reason_event}. It counts `FLAGS["cancels"]`. On a cancel it keeps `FLAGS["last_cancel"]` (the request text) and `FLAGS["last_reason"]` (`cancel_reason`: the first `'event'`/`'what'` name). It sets `FLAGS["ended"]` on truncation. Evidence: every step in both tasks' records; `last_reason` is a hypothesis.
- `cancel_reason(text)` returns an event name, the request name, or "monitor_cancel".
- `move(label, pos, quat, tries, max_steps, pos_tol, ang_tol, tolerance, stop_on_cancel=False)` returns (reached, state). By default it tries again after a cancel (the records). With `stop_on_cancel` it stops at the cancel.
- `approach_move(label, pos, quat, bx, by, info, tries, max_steps, pos_tol, tolerance)` returns (reached, state, gone). It stops at a cancel and looks; when the bottle is elsewhere `gone` is True, otherwise the move is sent again. Hypothesis: no record has it.
- `gripper_cmd(label, kind)` returns state.

**Solver.** `ik_cached` (seed, start joints, unseeded; at most 24 fallbacks), `joint_margin`, `yaw_margin`, `best_yaw`.

**Perception.** `segment_list`, `cloud_stats`, `bottle_view`/`bottle_list` (the drawer's `bottles`; "standing" means on the table), `best_standing_near`, `look_bottles`/`look_bound` (shape only, any height).

**Changes**
- `compute_changes(prev, now, path, rels)` (the drawer's `changes`). A thing moved or toppled is attributed by **`attribute_move(from, to, path)`** (session 0014). It is "robot" when the path came within 0.20 of `from` AND (`to` is within 0.20 of the path OR the move is ≤ 0.15). Appeared and gone things use `attribute(xy, path)` (0.20, horizontal). Verified need: bottle 0013 and 0019 (the scene's bowl move was called robot). Never run.
- `robot_changes(facts)`, `path_dist`.

**The skill's facts.** `relocation_facts(bottles)` returns (moved, placed); it reads `STATE["relocations"]` and changes `placed_seen` and `moved_last`. Also `place_things`, `is_moved`, `carry_plan`.

**Other.** `steps_left()` (2000 when unreadable), `past`, `exec_status`, `entry_of`, `par`, `fget`, `item_of`, `status`, `note`, `rounded`, `quantile`, `horizontal`, `distance`, `seg_dist`, `tilted`, `yawed_down`, `quat_angle_deg`, `reloc_text` (now with `monitor_cancel`).

## Shared state
`STATE` (start, observations, path, ik…, relocations, placed, placed_seen, moved_last, holding_bottle, reloc_none, and the drawer's own keys), `report`, `FLAGS` (ended, cancels, last_cancel, last_reason), `FRAME`, `GRASP_Q`. The constants are at the head of the source, each with its record; new ones are ATTRIB_SHORT and MOVED_REASON.
