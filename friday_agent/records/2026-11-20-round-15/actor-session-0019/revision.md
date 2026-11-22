# Revision (session 0019)

Evidence: drawer M 0132-0137, 0141-0151 (odd), N 0156-0158; bottle M 0138/0139/0153/0155, N 0159; K and 766710ef runs of the same days for comparison.
**verified** = the named record shows it. Every predicted effect of a change is a **hypothesis** until a run shows it.

## What the records show against what is required
- **Drawer 0150 (K), 0151 (M), 0156 (N); same start.**
  - Step 420: the monitor's `bottle_displaced` (no cancel). The scene put the other bottle on the bound place (0.6, 0.23).
  - Step 485: `place_recheck` invalid (0151/0156). The checked descent over the origin was refused `plan_failed` twice, so the bottle stayed in the hand (`held`).
  - The model had no fact for the held bottle: the next search chose `grasp_handle` (revision 1).
  - Eight unchecked moves ended `failed` after about 121 steps (1062-1917). `holding_handle` was confirmed from the bottle's reading (`grasp_depth` contradicted).
  - Step 1920: `carried_bottle_lost`. The planner ended at the revision bound (2042) with 2448 steps left.
  - 0156's account said `no_unintended_effect` held: the loss outside a relocation was not counted.
  - Requirements not met: subsequent skills chosen without their prerequisite; a dropped bottle; no recovery. Rests on A46/A47/A48 (unnamed before).
- **Drawer 0157/0158 (N).**
  - Step 483: the carry and the put-back descent were `unknown/timeout` ×4, so the bottle was held. Then the same course as above.
  - Step 1940: `carried_bottle_lost`. Step 1960: `bottle_lying` cancel; a bottle lying at (0.3101, -0.1125), attributed to the robot (hand 0.1139 m). The account said violated.
  - A trajectory-level object violation. Rests on A45/A46/A47.
- **Bottle 0159 (N).**
  - Step 466: four requests `unknown/timeout`, so the bottle was held at z 0.4166.
  - The planner found no sequence and the program ended with 4024 steps left and the bottle in the hand. Account: `recover_not_stop` violated.
  - Rests on A45/A46.
- **Met as predicted (A38/A40/A41).**
  - Quiet M runs declared on the same starts 20-80 steps before K (0141/0143/0145/0147).
  - Bound bottle moved during the approach: 0135/0136/0149 cancelled with `bottle_moved` and then completed. Bottle 0139/0155 did the same, declared at 1550/1570.
  - 0137: recheck invalid, the bottle put back on a validated path (483, 4.8 s), placed at (0.78, 0.17), declared at 3150.

## Shared package
### Retained
- `relocate_bottle` entry: roles, parameters, conditions, effects, `validate`, pool. A31-A41. **verified** across the M runs (csv: every chosen `gap_bottle` ≥ 0.0246, `ee` difference ≤ 0.0053).
- `place_recheck`. A38. **verified** 0151/0156 step 485: invalid on the bottle at [0.5996, 0.2254]. 0157/0158/0159: valid in quiet runs.
- `return_to_start`/`home_joints`. A40. **verified**: no 140-150-step failed return move in M (0143: no failed execution; K 0142 one).
- `carry_checked`, `checked_plan`, `release_and_clear`, `set_down_raised`, the gate, the looks, the accounts `grasp_account`/`interrupt_account`/`pool_account`. No record contradicts them.

### Generalized
- `free_move` (**execution**): after a first answer that was not `validated`, the next request of a carried move passes `absent = held_absent(...)`. A45.
  - Evidence: 0159 step 466 and 0157/0158 step 483 (timeout ×4); 0150/0151/0156 step 485 (`plan_failed` ×2). Step-0 validations of the same legs, with `absent`: 6.0/10.1 s carry, 1.55/2.75 s descent.
  - Predicts: the second request is answered `validated` where the first was not. The record's `moves` show `absent: held bottle`.
- `set_down_level(..., retrace=None)` (**execution**): with a reason, the way down is the lift's own segment as one straight move that stops at a cancel. The release rule is unchanged (only after an executed descent within 0.02 m). A46. Evidence as below.
- `put_back` (**execution**): `no_path` at the origin calls `retrace_down`. A46.
  - Evidence: result `held` in 0150/0151/0156/0157/0158/0159.
  - Predicts: result `put back` and the bottle seen standing at its origin at the next observation.
- `relocate_candidates` / `relocate_execute`: offered for nothing and send nothing while `bottle_in_hand_now`. The skill's first action opens the gripper. A47. Evidence: 0156-0158 (the next skill ran with the bottle held).
- Entry text (`does`, one more `progress` watch by the program). A45/A46.

### Replaced
- Nothing was removed. The put-back's ending `held` after `no_path` is no longer final: the retrace comes first. It could not stay final: six runs ended with the bottle in the hand.

### Added
- `held_absent`, `HELD_ABSENT_PAD` 0.01. A45.
- `bottle_in_hand_now`. A47.
- `origin_free`, `retrace_down`, `RETRACE_XY` 0.02, `RETRACE_BELOW_HELD` 0.02. A46.
- `held_account`, `safe_stop_account`. A48; drawer 0156 account vs monitor `carried_bottle_lost` 1920.

## What belongs to the drawer task alone
- Fact `bottle_in_hand` and `holding_handle` false while it is true. Only this task has a second skill that closes the gripper (`grasp_handle`), so only here does a held bottle look like a held bar. A47; 0157 step 1924 `holding_handle` confirmed from the bottle.
- `hand_free` fails with a bottle in the hand (required, definition); `grasp_candidates` returns []; `grasp_execute` sends nothing (**execution**). A47; 0156-0158.
- `conclude`: `held_account` feeds `no_unintended_effect` and `stable_relocation`; new entry `safe_stop`. A48.
- The rest is as in 0018: handle perception, grasp, pull, monitor, place region and seeds.

## What belongs to the bottle task alone
- `conclude`: the same two accounts and `safe_stop`. A48; 0159 ended with the bottle in the hand.
- `held`/`bottle_where = in_hand` already kept `task_bottles` empty with a held bottle. Its goal, top perception, place spec, finish and monitor are unchanged.

## Missing interface
- A program cannot tell why a request with a carried thing got no answer or was refused. It cannot see whether the thing's own points were in the planner's scene, or whether the start was judged in collision.
  - `diagnostics["motion"]` carries `absent_points_removed` and `carried_spheres` for `validated` answers only.
  - Smallest general extension: the same two entries, and the start's collision verdict, on `refused` and `unknown` answers.
- Meanwhile the second request with `absent` is the test (A45).
