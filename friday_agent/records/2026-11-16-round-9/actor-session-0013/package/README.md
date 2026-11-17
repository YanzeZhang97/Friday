# standing_bottle_relocation (session 0013)

One source, `bottle_relocation.py`, loaded before each task's `program.py`; nothing runs at load. It holds:
- the shared skill **`relocate_bottle`**: its entry in `skill_model.json` and every function the entry names;
- the helpers both tasks call: motion, gripper, perception, solver, change attribution.

Both tasks take the skill by name: drawer ("Open the middle layer of the drawer") and bottle ("Put the wine bottle on
the top of the drawer"). Records are cited as `<task> <episode> step <n>`. **verified** = a record shows it;
**hypothesis** = not shown yet. The assumptions it answers are A1-A12 of `assumptions.md`.

## What a task must provide

- **Six functions the skill calls** (each task defines all six; the package does not):
  - `task_bottles(facts)` -> the bottles to move, in order: `[{x, y, top, standing, bottom?, score?}]`;
  - `task_places(facts, bottle, history)` -> places in order of preference: `[{x, y, surface_z or None, surface, clear, why}]`.
    `surface_z` None means a place on the surface the bottle stands on;
  - `task_place_clear(facts, binding)`, `task_place_tried(facts, binding)` -> a status (`holds`/`fails`/`unknown`);
  - `task_predict(facts, binding)` -> the task's own predicted facts after a relocation;
  - `task_carry_things(facts)` -> things to pass over: `[{name, x, y, top, box?: {x_lo, x_hi, y_lo, y_hi}}]`.
- **Facts**, under these names:
  - `joints`: list of 7;
  - `bottles`: entries with x, y, top, standing (bottom optional, 0 = the table);
  - `moved`, `placed`: use `relocation_facts`;
  - `changes`: entries with `by` "robot" are deviations; kind `not_seen` is ignored;
  - optional `holding_handle`, `ee`.
- **State the task sets:** `STATE["start"] = {p, q, j, j_raw, g}` at the first observation, and `STATE["observations"] += 1` at each observation.

## The shared skill `relocate_bottle`

| part | function | what it does |
| --- | --- | --- |
| candidates | `relocate_candidates` | One binding per bottle from `task_bottles`. Each takes the first place of `task_places` that is `clear` and has a turn from `best_yaw`; `lift` comes from `carry_plan`. After a failed relocation at the same position (within 0.03), it also offers the other turn and a grasp 8 mm lower. |
| reachable (required, solver) | `relocate_reachable` | `yaw_margin`: IK at the neck, at the set-down (grasp + surface_dz + 4 mm), and with a raised carry at the carry end and at the lift. Margin > 0.10 rad. |
| place_clear (required, geometry) | `relocate_place_clear` | -> `task_place_clear` |
| place_tried (advisory, learned) | `relocate_place_tried` | -> `task_place_tried` |
| upright (advisory, learned) | `relocate_upright` | The bound entry of `bottles` (within 0.03) is standing. |
| carry_clear (advisory, learned) | `relocate_carry_clear` | Reports the 0.14 carry or the raised one. |
| effect relocated | `relocate_predict` | `moved` + origin, merged with `task_predict` (the drawer's adds `ee` = start; the bottle's does not, because its episodes are declared during the rise after the release) |
| effect placed_upright | `relocate_predict_placed` | `placed` + place |
| effect hand_released | `relocate_predict_hand` | `holding_handle` False (only if it was True). `ee` moved out of this effect in session 0013 |
| execute | `relocate_execute` -> `relocate_bottle`, `return_to_start` | the motion below |
| completion | `relocate_completion` | A standing bottle within 0.05 of the place and nothing within 0.03 of the origin. On a raised surface the bottom must be within -0.03/+0.05 of the surface. |
| deviation | `relocate_deviation` | `robot_changes(after)` |

**Parameters:** x, y, top, bottom, place_x, place_y, surface_dz, yaw, lift, grip_dz.

### Execution: `relocate_bottle(bx, by, top, place, yaw, lift, sdz, grip_dz, things)` -> record

All control steps are sent by `move` / `gripper_cmd` (and `move_to_joints` in `return_to_start`), called from these functions.

1. **Approach.** If a named thing near the straight path needs it, rise and pass over (`bottle-clear-up/over`). Then open; pre-grasp at top + 0.08.
2. **Look** (`look_bound`). Stop with result `moved` when nothing bottle-like is within 0.04 m and a standing bottle is 0.06 m or more away. Re-aim when the bottle is 0.015-0.04 m off. After a monitor cancel during the descent, look again.
3. **Grasp.** Near (+0.02), neck (top - grip_dz), close. Held when 0.10 < reading < 0.75; lift 2 cm; still held above 0.04. A second attempt (8 mm lower) only at a bottle seen within 0.04.
4. **Carry.** `zc` = z_meas + max(0.14, lift), in three legs (lost at a reading ≤ 0.04). A carry-fix runs when the hand ends more than 0.02 from the place; past 0.03 the bottle is put back at its origin.
5. **Set-down.**
   - `surface_dz` ≤ 0.01 (`set_down_level`, drawer records): at z_meas - 0.004, once more at -0.006 if 1 cm short; release; rise to max(z_meas + 0.17, 0.28).
   - Otherwise (`set_down_raised`, bottle records): high at contact + 0.04; step down from contact - 0.012 by 0.012 (≤ 5 steps) until the hand stops > 6 mm short; ease off 1 mm; release (again if the reading < 0.5); rise max(zc, z + 0.10). With no contact the bottle is put back (`put_back`).
6. **Return** (`return_to_start(things)`): via (0.50, 0.10, 0.30) with the grasp orientation, (start x, y, 0.28), start pose, start joints. Each is raised over named things near the way.

- **What `relocate_execute` returns.** `done` when the result is `placed`, also when the episode ended after the release. Otherwise `failed`, with `reloc_text`. It never returns `cancelled`.
- **What it does before.** It refuses to start with fewer than 900 steps left.
- **What it changes.** It appends to `STATE["relocations"]` (removed again when the result is `moved`) and sets `STATE["placed"]`, `STATE["holding_bottle"]` (only while the bottle is held), `GRASP_Q` and `report["bottle"]` (relocation, relocations, looks).

### Evidence

**Drawer (verified)**
- 15+ relocations up to session 0012, and these in the records at hand: 0040 step 854; 0041 steps 854 and 2553; 0042 step 1499; 0044 steps 852 and 2502; 0039 and 0043, two each (compact evidence). All judged `as_predicted`.
- Hand starts: the start pose, and the bar of a closed drawer (0041/0042/0044).
- Raised carry 0.2026/0.2029 past a placed bottle 0.013 m away (0041, 0044); `placed` confirmed after.
- Places (0.61, 0.25) and (0.66, 0.31). Steps: about 852 from the start, 1148-1304 from the bar.

**Bottle (verified)**
- The bottle task's own skill, whose motions are now the raised branch: placed on the cabinet top (z 0.2155) in 0002-0008.
- Carry at hand z 0.393-0.416. `place-down-0` blocked 0.0129-0.0136 m short. Declared during the rise after the release (0003-0007 at 750-770, 0008 at 1450).
- 0008 step 578: the scene had moved the bottle (frames 3SZW step 20, 3FLL step 60); the old skill closed on air.

**Hypotheses** (never run in this code)
- the look and the stop `moved`, the re-aim, and the retry only at a bottle seen;
- BOTTLE_GRIP_MIN 0.10;
- the carry-fix and the put-back;
- the clearance over named things;
- the lift pose in `yaw_margin`;
- the margin rule 0.10 in the drawer (run once in bottle 0008 at 0.15);
- the via return after a raised place.

**Never tried**
- lying bottles (no candidate);
- three or more bottles;
- a pitched hand at an open drawer;
- places other than the five drawer places and the cabinet top;
- a thing on the cabinet top;
- the scene moving something onto the place during the carry (nothing looks at the place before the set-down).

## Helpers a task calls (what they read and change)

**Motion and gripper**
- `read_state()` -> {p, q, g, j, j_raw}. Sets `FRAME["base"]`; appends to `STATE["path"]` (last 600).
- `summarize(result)` -> {ok, status, steps, truncated, cancelled, monitor_request, reason}. Counts `FLAGS["cancels"]`; sets `FLAGS["ended"]` on truncation.
- `move(label, pos, quat, tries, max_steps, pos_tol, ang_tol, tolerance)` -> (reached, state). Another try after a monitor cancel; stops on a gain < 2 mm; appends to `report["moves"]`; sends nothing once `FLAGS["ended"]`.
- `gripper_cmd(label, kind)` -> state.
- Evidence: every drawer step in the records; the bottle task used its own copies until 0008.

**Solver**
- `ik_cached(pos, quat, seed)`: seed, then the start joints, then unseeded; at most 24 fallbacks; cached per pose whatever the seed (hypothesis: another seed could answer differently).
- `joint_margin`.
- `yaw_margin`, `best_yaw` (above).

**Perception**
- `segment_list(camera, prompt)` -> {ok, items}.
- `cloud_stats(seg, camera)` -> percentiles (None under 20 points).
- `bottle_view(tag)` / `bottle_list(view)`: the drawer's `bottles` and `obstacles`. "Standing" means on the table (z10 ≤ 0.06, z90 ≤ 0.20); a bottle on the cabinet top is not standing for them (A7). `top` = z90 + 0.03 within 0.12..0.18; the record-position constant is gone (A6).
- `best_standing_near`.
- `look_bottles(tag)` / `look_bound(bx, by, tag)`: shape-only, any height; appends to `report["bottle"]["looks"]`.

**Changes**
- `compute_changes(prev, now, path, rels)` (drawer `changes`); `attribute`: robot within 0.20 m of the hand's path, horizontally (A10, not revised).
- `robot_changes(facts)`: the `changes` with `by` robot, kind `not_seen` left out, named things by their name.
- `path_dist`.

**The skill's facts**
- `relocation_facts(bottles)` -> (moved, placed). It reads `STATE["relocations"]`; it changes `STATE["placed_seen"]` and `STATE["moved_last"]`. It is the drawer's observe code of 0039-0044, unchanged; the bottle task uses it since this session.
- `place_things(facts, xy)`, `is_moved(xy, facts)`, `carry_plan(facts, xy, place, bottom, sdz)`.

**Other**
- `steps_left()`: `episode_steps_remaining`; 2000 when the context cannot be read (a guess from the 3000-step budget).
- `past(history, skill)`, `exec_status`, `entry_of`, `par`, `fget`, `item_of`, `status`, `note`, `rounded`, `quantile`, `horizontal`, `distance`, `seg_dist`, `tilted`, `yawed_down`, `quat_angle_deg`, `reloc_text`.

## Shared state

- `STATE`:
  - start, observations, path, ik, ik_seed, ik_last, ik_fallbacks;
  - relocations, placed, placed_seen, moved_last, holding_bottle, reloc_none;
  - the drawer's own keys (closed, grasp, t, q_pull, pull_disp, held_last, last_bottles…).
- `report`, `FLAGS`, `FRAME`, `GRASP_Q`.
- Constants: see the head of the source, each with its record or marked new.
