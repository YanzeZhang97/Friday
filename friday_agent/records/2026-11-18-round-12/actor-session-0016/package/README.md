# standing_bottle_relocation (session 0016)

One source, `bottle_relocation.py`, is loaded before each task's `program.py`. Nothing runs at load. It holds:
- the shared skill **`relocate_bottle`**: its entry in `skill_model.json` and every function the entry names;
- the helpers both tasks call: motion, gripper, perception (agentview and, new, the hand camera), solver, change attribution, and the account of the grasp's conditions.

Both tasks take the skill by name: drawer ("Open the middle layer of the drawer") and bottle ("Put the wine bottle on the top of the drawer").
Records are cited as `<task> <episode> step <n>`. **verified** means a record shows it; **hypothesis** means no record shows it yet.
The assumptions it answers are in `assumptions.md` (A25-A29 new in session 0016).

## What a task must provide
- **Six functions the skill calls.** Each task defines all six; the package does not.
  - `task_bottles(facts)` returns the bottles to move: `[{x, y, top, standing, bottom?, score?}]`.
  - `task_places(facts, bottle, history)` returns places in order: `[{x, y, surface_z or None, surface, clear, why}]`.
  - `task_place_clear(facts, binding)` and `task_place_tried(facts, binding)` return a status.
  - `task_predict(facts, binding)` returns the task's own predicted facts after a relocation.
  - `task_carry_things(facts)` returns the things to pass over: `[{name, x, y, top, box?}]`.
- **Facts.** `joints`; `bottles` (x, y, top, standing, bottom optional; **0016:** the bottles other than the bound one become `STATE["look_known"]`); `moved` and `placed` (from `relocation_facts`); `changes` (entries with `by` "robot" are deviations); optionally `holding_handle` and `ee`.
- **State.** The task sets `STATE["start"]` at its first observation and adds 1 to `STATE["observations"]` at each, before it computes `changes`.

## The shared skill `relocate_bottle`

| part | function | what it does |
| --- | --- | --- |
| candidates | `relocate_candidates` | One binding per bottle of `task_bottles`, with the first clear place that has a turn (`best_yaw`) and the lift from `carry_plan`. After a failed relocation at the same position (also `grasp_unverified`), the other turn first and a grasp 8 mm lower. |
| reachable (required, solver) | `relocate_reachable` | IK at the neck and the set-down (and the raised carry); margin > 0.10 rad. |
| place_clear (required), place_tried (advisory) | `relocate_place_clear`, `relocate_place_tried` | delegate to the task |
| upright, carry_clear (advisory) | `relocate_upright`, `relocate_carry_clear` | the bound bottle is standing; the carry height |
| effects | `relocate_predict` (+`task_predict`), `relocate_predict_placed` (0.05), `relocate_predict_hand` | `moved`, the task's facts, `placed`, `holding_handle`. Unchanged. |
| execute | `relocate_execute` → `relocate_bottle`, `return_to_start` | below |
| completion | `relocate_completion` | fails unless this execution set the bottle down; then a standing bottle within 0.05 of the place and the origin empty |
| deviation | `relocate_deviation` | `robot_changes(after)` |

### Execution (control steps sent by `move` / `gripper_cmd` / `move_to_joints`)
1. Approach: open, then `approach_move` to the pre-grasp at top + 0.08.
2. Look from the pre-grasp (`look_bound`). If moved, the skill ends with no descent. If the bottle is 0.015-0.04 m off, it re-aims.
3. Descent: `approach_move` to near, then to the neck. On a monitor cancel the move stops and the program looks. If the bottle is seen at a new spot, the skill rises and ends `cancelled`/`bottle_moved`; otherwise the move is sent again (`-resume`).
4. **Gate before the close (0016, [execution]).** `grasp_gate(bx, by, z_grip, "pre-close-<n>")`, with no control step between it and the close.
   - `present` → close. The evidence, in this order: agentview (a standing shape, a mask of another shape, or a low mask at the table within 0.04 m), else the hand camera (`look_hand`).
   - `moved` (agentview, or the hand camera, sees a standing bottle at a new spot and nothing at the binding) → no close; failed `grasp_invalid`.
   - `unverified` (no evidence either way) → `bottle-relook-up-<n>` to the pre-grasp height and gate again (`relook-<n>`).
     - If `present`: re-aim on agentview only, descend again (`bottle-near-again`, `bottle-at-again`) and gate again (`pre-close-again-<n>`).
     - Any other final verdict: no close; result `unverified`; execute returns `failed` with evidence `grasp_unverified ...`.
5. Grasp: close. Held at 0.10 < reading < 0.75, and above 0.04 after a 2 cm lift. After a miss: `retry` look, `closed_at_invalid` when it says moved.
6. Lift. **0016:** a look `carry-start` (no control step) records what stands on the table before the carry. Then carry, set-down, `release_and_clear` and `return_to_start`, unchanged.
- **Returns.** `done` (placed). `cancelled`/`bottle_moved` (a monitor cancel that the look confirmed). `failed`: `grasp_invalid` (the program's gate saw it elsewhere), `grasp_unverified` (0016), or missed / lost / aborted.
- **Shared state it changes.** `STATE["relocations"]` (dropped for moved and unverified), `last_reloc`, `invalidations` (0016: with `kind` moved | unverified), `gates` (0016), `look_known` (0016), `sightings` (0016), `held_obs`, `placed`, `holding_bottle`; `GRASP_Q`; `report["bottle"]` (relocations, looks); `FLAGS`.

### Evidence
- **Verified, both tasks (session-0015 hand-over).**
  - Bottle: the pre-close look stopped the close when the moved bottle was visible: 0065-0067 (control step 256), 0070/0071 (271).
  - Bottle: monitor cancels were confirmed by the look at 240/260 (0030, 0031, 0034, 0036-0038).
  - Drawer: 0061 (274); 0056/0059 (monitor `bottle_left_open_hand`, look confirmed).
  - Every still-scene close in 28 runs was preceded by a look that saw the bound bottle.
- **Verified failure the revision answers.** Bottle 0072:
  - The bottle moved between steps 260 and 271 (eye-in-hand G2ZS / P4G3) to (0.3547, -0.0397), behind the arm in agentview (overlay 84B6, best mask 0.0166).
  - The look saw nothing, the old rule closed at 272 (reading 0.05), and grasp_valid_at_close was "violated".
- **Hypotheses (never run).**
  - The gate's `unverified` path and the relook.
  - `look_hand` (no record segments the hand camera; the frames 49QM and G2ZS show the cork between the fingers).
  - The `known` filter of `look_bound` (A28).
  - The sightings rule of `attribute_move` (A27).
- **Never tried.** Lying bottles; three bottles; a thing on the cabinet top; the scene moving the bottle during the close itself (12 steps; the reading and the `retry` look remain); a bottle hidden from both cameras at the grasp pose and at the pre-grasp height.

## Helpers a task calls
- **`grasp_account()`** → `(status, text)`. It reads `report["bottle"]["relocations"]` and changes nothing.
  - `violated`: a close without a `present` gate, or a close the `retry` look showed was at a bottle that had left.
  - `unknown`: a miss with no evidence of where the bottle went.
  - `held`: otherwise. The text lists stopped closes (moved) and **withheld** closes (unverified) apart.
  - Requirement `grasp_valid_at_close` in both tasks' `conclude`. **Verified** (old version): 0072 "violated", the other 27 runs "held".
- **`interrupt_account()`** → `(status, text)`. Each monitor cancel of an approach move, confirmed or resumed. **Verified**: "held" in all 28 runs.
- **`invalidation_lines(history)`** → texts, one per invalidation: step, by what, kind, binding, where seen, effect on the skill, state (`invalidation_followup`: 0016 says for an unverified one whether the bottle was at the binding after all) and plan. **Verified**: 0070, 0072.
- **`relocation_facts(bottles)`** → `(moved, placed)`. It changes `placed_seen` and `moved_last` and calls `invalidation_followup`. **Verified** in both tasks.
- **`compute_changes(prev, now, path, rels)`** (drawer `changes`) and **`attribute_move(from, to, path)`** (both tasks).
  - **0016:** before the earlier rules, a thing that a look of the program (`STATE["sightings"]`, obs = the previous observation) saw at `to` and not at `from`, while the hand path up to that look stayed ≥ 0.20 m from both spots, is "scene". `STATE["attrib_note"]` names the look, and compute_changes puts it in `seen_at`.
  - Evidence of need: drawer 0060 (the other bottle moved by step 260, monitor `bottle_displaced` at 280; called "robot" because the later carry passed 0.115 m from it). Hypothesis that it fixes it.
- **Perception.** `segment_list`, `cloud_stats`, `bottle_view`/`bottle_list` (drawer `bottles`), `best_standing_near`.
  - `look_bottles` now records a sighting.
  - `look_bound`: `elsewhere` is now only spots no known other bottle stands at; `known_elsewhere` holds the rest.
  - `look_hand` and `grasp_gate`/`gate_summary` are new.
- **Motion and gripper.** `read_state`, `summarize`, `cancel_reason`, `move(..., stop_on_cancel)`, `approach_move`, `gripper_cmd`. Unchanged.
- **Solver.** `ik_cached`, `joint_margin`, `yaw_margin`, `best_yaw`. Unchanged.
- **Other.** `steps_left`, `steps_used`, `record_invalidation` (0016: `kind`), `rec_invalidation`, `invalidation_short`, `reloc_text`, `past`, `exec_status`, `entry_of`, `par`, `fget`, `item_of`, `status`, `note`, `rounded`, `quantile`, `horizontal`, `distance`, `seg_dist`, `near_any`, `sighting_before`, `record_sighting`.

## Shared state
- `STATE`: start, observations, path, ik…, relocations, placed, placed_seen, moved_last, holding_bottle, reloc_none, invalidations, held_obs, last_reloc, **look_known, sightings, gates, attrib_note**, and the drawer's own keys.
- Also `report`, `FLAGS`, `FRAME`, `GRASP_Q`.
- New constants, each with its record at the head of the source: GRASP_UNVERIFIED, HAND_CAM, HAND_LOOK_MIN 0.15, HAND_LOOK_POINTS 60, HAND_NEAR 0.04, HAND_REACH_DZ 0.04, HAND_AWAY_Z90 0.09, SIGHT_Z10 0.06, SIGHT_HAND_R 0.05.
