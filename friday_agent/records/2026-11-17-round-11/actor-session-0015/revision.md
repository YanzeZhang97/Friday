# Revision (session 0015)

Evidence is cited as task, episode, step, value or frame (check code). Every change is a **hypothesis** until a run shows it. "[execution]" marks a change in how a skill is executed.

## The runs against the predictions and the requirements (verified unless marked)

**Drawer (session 0014 hand-over, unchanged)**
- **As predicted:** 0051 (0050-like) declared at 3110; 0052 at 1450 (0047-like: 1470 ± 20); 0054 at 2470 (0049-like: 2490 ± 30). 0055 (0048-like) declared at 3090 with 1 revision, and its second relocation was as_predicted: A13 confirmed.
- **Drawer 0053: requirement not met** ("respond before closing at the invalid target").
  - Pre-grasp look `pre-0` at about step 227: d≈0.
  - The scene moved the bound bottle 0.348 m, from (0.4598, -0.0468) to (0.6498, 0.2449), between steps 227 and 240. Agentview: WDFB (step 220) shows it under the hand, 9KVW (step 240) shows it at the right. Eye-in-hand: VTDD (220) shows it, WZNW (260) shows it gone.
  - What the monitor did: its feature at 240 read "[0.4718,-0.0468] empty x1 taken by the hand" and found a standing bottle at no place, (0.6618, 0.2449). It took the emptied place for the robot's taking: no event, no cancel (A20).
  - What the program did: it had no check between the look at 227 and the close at about 273 (A17). The close read 0.05 ("missed"). The `retry` look said moved, and the step failed at 601.
  - What the model did with it: completion "holds", because the scene's bottle stood 0.04 m from the place (A21). `moved` and `placed` were contradicted, the step was judged failed, revision 1, then grasp → pull, declared at 1190.
  - The account: stable_relocation "unknown", task "unknown" (A23). The change was called "scene" with a 9 mm margin (A22).
  - The session 0014 prediction for this case ("caught by the pre-grasp look as before") was wrong: the move came after that look.

**Bottle (session 0014 hand-over, unchanged)**
- **As predicted:**
  - 0020, 0023, 0027: quiet, declared at 750/770.
  - 0022, 0025: the scene moved the bowl 0.362-0.37 m (0025 `bowl_moved` at 260, no cancel). Called "scene", as_predicted, r1 "held". A10, A15 (bowl part) and A16 confirmed.
  - 0021, 0024: the bottle was moved during the descent. Cancel at 260 during `bottle-at-0` (0024: 17 steps into the move), look `cancel-bottle-at-0` moved, **no close**, `cancelled`/bottle_moved at 541/545, rebound and placed, declared at 1310/1330 (predicted 530-545 and 1330-1345). A14 confirmed.
- **Bottle 0026: requirement not met.**
  - Look d 0.0001 at about step 220. The bottle had moved by step 240 (HL9S).
  - The monitor saw it elsewhere at 240 (first check) and confirmed at 260 (`checks` 2), with `gripper_commanded_open` false. The close had been sent at 259 and read 0.05 (eye-in-hand 3Q3Q: nothing between the fingers). No cancel (A18).
  - The program had no check before the close (A17). Failed at 564, declared at 1350. The account said everything held (A23).
- **Bottle 0028: requirement not met.**
  - Look d 0.0002. The bottle was still in place at 240 (feature median (0.4637, -0.0454)) and at (0.582, 0.245) at 260 (4VD4).
  - Close at 274, reading 0.05 (DL2F). The monitor raised no event at all: the 0.05 reading counted as holding and dropped the anchor (A19).
  - Failed at 603, declared at 1370; the account said everything held.
- **Not decided by the records:** whether the look from the grasp pose sees the bound bottle reliably. The only grasp-pose segmentation on record is the monitor's (bottle 0025, step 260: score 0.361, z span 0.080); hence A24.

## Shared package `standing_bottle_relocation`

### Retained
- `relocate_reachable`, `best_yaw`, `yaw_margin`, `carry_plan`, `set_down_level`, `set_down_raised`, `release_and_clear`, `put_back`, `return_to_start`, `relocate_predict*`, `relocate_upright`, `relocate_carry_clear`, `relocate_place_*`, `bottle_view`/`bottle_list`, `ik_*`, `compute_changes`, `robot_changes`. Covers A1, A2, A5, A6, A8, A9, A13. Evidence: drawer 0051, 0052, 0054, 0055 and bottle 0024/0026 (blocked 0.0132/0.0135 short, declared 1310/1350).
- `move(stop_on_cancel)`, `summarize`, `cancel_reason`: A14. Evidence: bottle 0024 step 260, `stopped_by_cancel` then look.
- Entry `relocate_bottle`: roles, parameters, conditions, effects and tolerances unchanged.

### Generalized
- `look_bottles` / `look_bound`: they also keep `low` masks (score >= 0.05, >= 150 points, z10 <= 0.05). One within 0.04 m of the binding means "something there", never moved (A24). Evidence: bottle 0025 feature at step 260, best score 0.361 and z span 0.080 with the hand at the neck.
- `approach_move` [execution]: records the invalidation when the look confirms the monitor's cancel, and notes a resume that was not confirmed (A23). Evidence: bottle 0024 step 260.
- `relocate_bottle` [execution]: a look from the grasp pose right before the close (`pre-close-<n>`). Moved → no close, rise, result moved (A17). Evidence: drawer 0053 (close at about 273 after a move between 227 and 240), bottle 0026 (close at 259 after a move by 240), bottle 0028 (close at 274 after a move between 240 and 260), all reading 0.05. Invalidations are recorded at the pre-grasp look, the pre-close look and the retry look (`closed_at_invalid`). `STATE["held_obs"]` is recorded at each hold (A22).
- `relocate_execute`: returns `failed` with evidence `grasp_invalid: ...` when the program's own look stopped it, and keeps `STATE["last_reloc"]` (A17, A21).
- `relocate_completion`: fails unless this execution set the bottle down (A21). Evidence: drawer 0053 step 601, completion holds for a bottle the scene put 0.04 m from the place.
- `attribute_move`: a move longer than 0.15 m is the robot's only when the new spot is within 0.12 m of the path, or within 0.20 m after a hold since the previous observation (A22). Evidence: drawer 0053, 0.209 m from the return path with nothing held.
- `relocation_facts`: also fills the state of each invalidation (`invalidation_followup`) (A23).
- `relocate_candidates`: writes `next_search` into a pending invalidation (A23).
- `reloc_text`: `invalidated` first.
- Entry `relocate_bottle`: `does` and progress watches (the pre-close look by the program; the monitors' first-sighting cancels). Support and counterexamples gain drawer 0051-0055 and bottle 0020-0028: counterexamples of `relocated` are 0021, 0024, 0026, 0028 and drawer 0053; of `placed_upright`, drawer 0053 and bottle 0024, 0026, 0028.

### Replaced
- The single pre-grasp look as the last check before the close: it could not stay because it was 30-50 steps old when the gripper closed in drawer 0053 and bottle 0026/0028 (A17).
- The completion read from the scene alone: it credited the scene's move to the skill (drawer 0053 step 601, A21).

### Added
- `steps_used`, `record_invalidation`, `invalidation_followup`, `rec_invalidation`, `invalidation_short` (A23).
- `grasp_account`, `interrupt_account`, `invalidation_lines`: the account helpers both tasks' `conclude` call (A23). Evidence of need: the accounts of 0026 and 0028 said every requirement held although the gripper closed at a target the bottle had left; drawer 0053 said "task unknown" for a relocation that never held the bottle.
- Constants GRASP_INVALID, LOOK_LOW_MIN 0.05, LOOK_LOW_POINTS 150, LOOK_LOW_Z10 0.05, ATTRIB_PUSH 0.12. STATE keys invalidations, held_obs, last_reloc.

## What belongs to task `drawer` alone
- `monitor.py` [what the monitor judges]:
  - New `bottle_left_open_hand` (event and one cancel), parameter `left_min_m` 0.06 (A20). Evidence: drawer 0053 monitors.jsonl steps 240-260, "empty x1 taken by the hand" with the gripper open; no event.
  - `bottle_displaced` cancels only when the hand was near the place when it emptied or is near the new position; otherwise it is an event without a cancel (requirement: no unjustified interruption; no record has a bottle_displaced event in 0045-0055).
  - It stays task code because the places, the swept volume and the handle are this task's.
- `conclude`: stable_relocation counts held bottles only; new entries grasp_valid_at_close and interruptions_verified; the invalidation lines (A23; 0053).
- `skill_model.json`: the `changes` text (A22).
- Unchanged: `observe`, the hooks, grasp_handle, pull_drawer, finish. Drawer 0051-0055: every grasp and pull as_predicted.

## What belongs to task `bottle` alone
- `monitor.py` [what the monitor judges]: `bottle_moved` cancels at the first sighting while the open hand is within `hand_going_m` 0.10 of the anchor, once per jump (A18; 0026 first sighting 240, close 259). The anchor is dropped only above `grip_held_min` 0.10 (A19; 0028 close on air read 0.05, no event). The bowl rules are unchanged (0025: `bowl_moved` without a cancel, as wanted).
- `conclude`: grasp_valid_at_close, interruptions_verified, invalidation lines; the task is incomplete when a requirement is violated (A23; 0026/0028).
- `skill_model.json`: the `changes` text (A22).
- The cabinet top, the place on it and `wb_finish` are unchanged.

## Missing interface
None needed for this revision. The program checks the grasp's conditions with its own perception inside `execute` (unbounded, recorded), and the monitors keep their 225 + 225 requests.

## Predicted changes in a run
- Bottle 0026-like: the monitor cancels at 240; the look moved; no close; the step ends `cancelled`/bottle_moved at about 520-545 (was failed at 564); declared about 1300-1330 (was 1350).
- Bottle 0028-like: the monitor cancels at 260 during `bottle-at-0`, or the pre-close look stops the skill; no close; declared about 1330-1360 (was 1370).
- Drawer 0053-like: `bottle_left_open_hand` cancel at 240; look moved; no close; `cancelled`/bottle_moved at about 560-590 (was failed at 601); grasp → pull; declared about 1150-1180. Account: task complete, grasp_valid_at_close held.
- Still and recorded-like runs: one more look per relocation attempt (no control step); the same steps and declarations.
