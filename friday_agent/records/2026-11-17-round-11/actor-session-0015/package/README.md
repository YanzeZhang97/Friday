# standing_bottle_relocation (session 0015)

One source, `bottle_relocation.py`, is loaded before each task's `program.py`. Nothing runs at load. It holds:
- the shared skill **`relocate_bottle`**: its entry in `skill_model.json` and every function the entry names;
- the helpers both tasks call: motion, gripper, perception, solver, change attribution and (new) the account of the grasp's conditions.

Both tasks take the skill by name: drawer ("Open the middle layer of the drawer") and bottle ("Put the wine bottle on the top of the drawer").
Records are cited as `<task> <episode> step <n>`. **verified** means a record shows it; **hypothesis** means no record shows it yet.
The assumptions it answers are in `assumptions.md` (A17-A24 new in session 0015).

## What a task must provide
- **Six functions the skill calls.** Each task defines all six; the package does not.
  - `task_bottles(facts)` returns the bottles to move: `[{x, y, top, standing, bottom?, score?}]`.
  - `task_places(facts, bottle, history)` returns places in order: `[{x, y, surface_z or None, surface, clear, why}]`.
  - `task_place_clear(facts, binding)` and `task_place_tried(facts, binding)` return a status.
  - `task_predict(facts, binding)` returns the task's own predicted facts after a relocation.
  - `task_carry_things(facts)` returns the things to pass over: `[{name, x, y, top, box?}]`.
- **Facts.** `joints`; `bottles` (x, y, top, standing, bottom optional); `moved` and `placed` (from `relocation_facts`); `changes` (entries with `by` "robot" are deviations); optionally `holding_handle` and `ee`.
- **State.** The task sets `STATE["start"]` at its first observation and adds 1 to `STATE["observations"]` at each.

## The shared skill `relocate_bottle`

| part | function | what it does |
| --- | --- | --- |
| candidates | `relocate_candidates` | One binding per bottle of `task_bottles`, with the first clear place that has a turn (`best_yaw`) and the lift from `carry_plan`; after a failed relocation at the same position, the other turn and a grasp 8 mm lower. **0015:** the first search after an invalidation writes `next_search` into it |
| reachable (required, solver) | `relocate_reachable` | IK at the neck and the set-down (and the raised carry); margin > 0.10 rad |
| place_clear (required), place_tried (advisory) | `relocate_place_clear`, `relocate_place_tried` | delegate to the task |
| upright, carry_clear (advisory) | `relocate_upright`, `relocate_carry_clear` | the bound bottle is standing; the carry height |
| effects | `relocate_predict` (+`task_predict`), `relocate_predict_placed` (0.05), `relocate_predict_hand` | `moved`, the task's facts, `placed`, `holding_handle` |
| execute | `relocate_execute` → `relocate_bottle`, `return_to_start` | below |
| completion | `relocate_completion` | **0015:** fails unless this execution set the bottle down (`STATE["last_reloc"]`); then a standing bottle within 0.05 of the place and the origin empty |
| deviation | `relocate_deviation` | `robot_changes(after)` |

### Execution (control steps sent by `move` / `gripper_cmd` / `move_to_joints`)
1. Approach: open, then `approach_move` to the pre-grasp at top + 0.08.
2. Look from the pre-grasp (`look_bound`). If moved, the skill ends with no descent; if 0.015-0.04 m off, it re-aims.
3. Descent: `approach_move` to near, then to the neck. On a monitor cancel the move stops where it is and the program looks. If the bottle is elsewhere, the skill rises and ends with `cancelled`/`bottle_moved`; otherwise the move is sent again (`-resume`).
4. **Look before the close (0015, [execution]).** `look_bound(bx, by, "pre-close-<attempt>")` from the grasp pose, with no control step between it and the close. If the bound bottle is seen elsewhere, no close is sent: the hand rises, the skill ends, and execute returns `failed` with evidence `grasp_invalid ...`.
5. Grasp: close. The bottle is held when 0.10 < reading < 0.75, and still above 0.04 after a 2 cm lift. After a missed close the program looks again (`retry`); if that look says moved, the try is marked `closed_at_invalid`.
6. Carry, set-down (`set_down_level` / `set_down_raised`), `release_and_clear`, `return_to_start`: unchanged.
- **Returns.** `done` (placed). `cancelled`/`bottle_moved` (a monitor cancel the look confirmed). `failed` (`grasp_invalid`: the program's own look; or missed, lost, aborted).
- **Shared state it changes.** `STATE["relocations"]` (dropped when the result is moved), `STATE["last_reloc"]`, `STATE["invalidations"]`, `STATE["held_obs"]`, `STATE["placed"]`, `STATE["holding_bottle"]`, `GRASP_Q`, `report["bottle"]` (relocations, looks), `FLAGS`.

### Evidence
- **Drawer, verified.** Relocations as_predicted in 0045-0052, 0054 and 0055 (both relocations of 0055, under tolerance 0.05). Drawer 0053 step 601: the scene moved the bound bottle between 227 and 240 (WDFB/9KVW); the hand closed on air at about 273 and failed at 601. This is A17's evidence. The drawer monitor raised no cancel, so `approach_move` never ran on a cancel in this task.
- **Bottle, verified.** 0024: monitor cancel at 260 in `bottle-at-0`, look moved, no close, cancelled/bottle_moved at 541, rebound, declared at 1310. 0021 (compact): the same, at 545/1330. 0026/0028: closed on air at 259/274 (A17, A18). 0022/0025: the bowl moved 0.36-0.37 m by the scene, called "scene", as_predicted.
- **Hypotheses (never run).** The pre-close look; the `low` masks of the look (A24); `attribute_move`'s rule after a hold or a push (A22); the completion rule (A21); the invalidation record; the bottle monitor's early cancel; the drawer monitor's `bottle_left_open_hand`.
- **Never tried.** Lying bottles; three bottles; a thing on the cabinet top; the scene moving something onto the place during the carry; the scene moving the bottle during the close itself (the gripper reading and the `retry` look are what remain).

## Helpers a task calls
- **`grasp_account()`** → `(status, text)`. It reads `report["bottle"]["relocations"]`. `violated` when a close was sent and the look after it saw the bottle elsewhere; `unknown` when a close missed and nothing showed where the bottle was; else `held`. Both tasks' `conclude` call it (requirement `grasp_valid_at_close`). Hypothesis: never run; on 0026, 0028 and drawer 0053 it would say violated.
- **`interrupt_account()`** → `(status, text)`. Each monitor cancel of an approach move, confirmed (bottle elsewhere) or resumed. `unknown` when a cancel was not confirmed. It is requirement `interruptions_verified`. Hypothesis.
- **`invalidation_lines(history)`** → texts, one per `STATE["invalidations"]` entry: step, by what, binding, where it was seen, the effect on the skill, the binding, the state (from `invalidation_followup` at the next observation) and the plan (`next_search` and the skills executed after it). Hypothesis.
- **`relocation_facts(bottles)`** → `(moved, placed)`. It changes `placed_seen` and `moved_last`, and (0015) calls `invalidation_followup`. **Verified** in both tasks.
- **`compute_changes(prev, now, path, rels)`** (drawer `changes`), **`attribute_move(from, to, path)`** (both tasks), `attribute(xy, path)`. **0015:** a move longer than 0.15 m is the robot's only if the new spot is within 0.12 m of the path, or within 0.20 m with a bottle held since the previous observation (`STATE["held_obs"]`). Evidence of need: drawer 0053, scene move ended 0.209 m from the return path.
- **Motion and gripper.** `read_state`, `summarize` (keeps `FLAGS["last_cancel"]` / `["last_reason"]`), `cancel_reason`, `move(..., stop_on_cancel)`, `approach_move`, `gripper_cmd`. **Verified**: bottle 0024 (stop on cancel, look, end).
- **Perception.** `segment_list`, `cloud_stats`, `bottle_view`/`bottle_list` (drawer `bottles`), `best_standing_near`, `look_bottles` (now with `low`), `look_bound` (now with `low_near`).
- **Solver.** `ik_cached`, `joint_margin`, `yaw_margin`, `best_yaw`.
- **Other.** `steps_left`, `steps_used` (new), `record_invalidation` (new), `rec_invalidation`, `invalidation_short`, `reloc_text` (now `invalidated` first), `past`, `exec_status`, `entry_of`, `par`, `fget`, `item_of`, `status`, `note`, `rounded`, `quantile`, `horizontal`, `distance`, `seg_dist`, `near_any`.

## Shared state
`STATE` (start, observations, path, ik…, relocations, placed, placed_seen, moved_last, holding_bottle, reloc_none, **invalidations, held_obs, last_reloc**, and the drawer's own keys), `report`, `FLAGS`, `FRAME`, `GRASP_Q`. The constants are at the head of the source, each with its record. New constants: GRASP_INVALID, LOOK_LOW_MIN 0.05, LOOK_LOW_POINTS 150, LOOK_LOW_Z10 0.05, ATTRIB_PUSH 0.12.
