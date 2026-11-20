# Revision (session 0018)

Records: drawer K (0122-0124, 0126-0128) and bottle Z (0130, 0131) ran 0017 plus the operator's E1-E7. Drawer L (0125, 0129) ran 0017 without them. **verified** = a record shows it; anything about how the new code behaves is a **hypothesis** (nothing was run).

## What the runs show against the requirements
- **Drawer 0129 (L): a stale place check.**
  - Monitor `bottle_displaced` at step 280: the other bottle went (0.5604, 0.3503) -> (0.5746, 0.2481), while the hand was at the bound bottle about 0.33 m away.
  - The program carried to (0.63, 0.26), which had been judged free at step 0 and is now 0.057 m from that bottle, and set the bottle down there. Judged deviated; the account says no_unintended_effect "violated", "by robot (hand 0.1136 m)".
  - Rests on an unnamed assumption: a place judged at the search stays valid until the set-down (A38). Why the sighting rule (A27) did not call the move the scene's is **open**: the digest has no look rows.
- **Drawer 0128 (K): refusal, recovery and completion.**
  - `bottle_displaced` at 420 (the same bottle). At 483 the carry was refused (`no_result`). A checked way back was validated; the bottle was put back and the step failed at 975.
  - Search 1 chose (0.72, 0.2) (class similar, yaw -90). It stood (placed diff 0.0049).
  - That step was judged failed: `ee` was off by 0.1215 after two unchecked return moves failed at 2068/2216. The account said task "unknown" (stable_relocation unknown for the put-back). The monitor declared done at 3050.
  - Refusal and contact were kept apart (E6): nothing was released on the refusal.
- **Drawer 0125 (L): a dropped bottle the monitor did not report.**
  - "A carried bottle left the gripper during bottle-carry-2" (unchecked carry); the account says violated.
  - The monitor's only event was `pull_stalled`, and it declared done at 3590. The bottle came down near its place, (0.4469, -0.0375), so the place-matching drop rule could not fire (A42).
- **The other K/Z runs** (0122-0124, 0126, 0127, 0130, 0131): accounts complete, every requirement held, "closes at an invalid target: 0".
  - 0126/0127/0131: a monitor cancel during the approach was confirmed by the look; the checked path was discarded (0127: 240 of 361 waypoints) and not resent; the program rebound and completed.
- **Predictions missed**: every K/Z declaration came later than predicted. Bottle 0130 at 990 (predicted 750-770); drawer 0122 at 1770 (predicted 1470); 0123 at 3110 (predicted 2470). The checked paths are slower (A44).

## Shared package
### Retained
- The skill entry `relocate_bottle` (pool, conditions, effects, `validate` = `relocate_validate`); A33-A36 were confirmed (assumptions.md).
- The grasp gate, looks and invalidation (A25-A30).
- The operator's E1-E7: confirmed in 0127 (cancel discards the rest), 0128 (refusal → put back, no release) and 0131.
- `relocate_validate`: 11 validations in the K/Z digests, all "approach validated; carry validated; descent validated" (0122, 0123 ×2, 0124, 0126, 0127, 0128 ×2, 0130, 0131 ×2).
- `set_down_*`, `put_back`, `carry_checked`, `checked_plan`, the generator (`place_pool` and helpers), the accounts `grasp_account`, `interrupt_account` and `invalidation_lines`.
### Generalized
- `scene_cells(lo, hi, fresh=False)`: can read the frame of the last step without the cache (A38). Evidence: 0129, 0128.
- `free_move` [execution]: a refusal of kind `no_result`/`plan_failed` is asked once more (A39). Evidence: 0128 step 483.
- `place_verdict` / `place_observed`: body gap to a known bottle ≥ 0.02 (was 0.005) (A41). Evidence: 0106 step 1540 (gap 0.006, bottle_lying); 0093/0099/0123 (≥ 0.0245, stood).
- `relocate_execute` [execution]: returns failed `place_invalidated` and puts `home=` in its evidence; the step guard is 1450 (A43). Evidence: K relocation lengths 1148-1428.
- `reloc_text`, `pool_account`: they carry the rechecks (A38).
- Entry `relocate_bottle`: the `place_observed` claim is now 0.02, with counterexamples 0106 and 0129; one more progress check (the recheck).
### Replaced
- `return_to_start` [execution]: a checked path to the start pose first, then `home_joints`; the records' return only after a refusal or no answer (A40). The old return could not stay: in every K return one unchecked move ended failed after 142-152 steps (0122 step 1053, 0124 1203, 0127 435, 0128 850), and in 0128 the hand ended 0.1215 m off and a placing step was judged failed.
### Added
- `place_recheck` [execution] (A38): the bound place judged again between the lift and the carry. Evidence: 0129 (0.057 m, step 280), 0128 (step 420/483).
- `home_joints` [execution] (A40): the joint servo after a checked return, only within 0.25 rad.

## Task drawer: what belongs to this task alone
- `monitor.py`: event `carried_bottle_lost` (the gripper reads empty while carrying, once per carry, no cancel) (A42; 0125). The drawer's monitor alone lacked a gripper-based loss event; the bottle monitor already has `held_thing_lost`.
- `program.py` `conclude`: a put-back counts as stable when a later relocation grasped the same bottle within 0.03 m of its origin (A38; 0128: targets (0.4497, -0.0548) and (0.4502, -0.0548)). The account and its requirements are the drawer's own.
- Everything else as in 0017 (grasp_handle, pull_drawer, task_place_spec with its seeds and experience, the five task functions, the drawer's goal). These are the drawer's because they name its handle, its swept volume and its places.

## Task bottle: what belongs to this task alone
- Unchanged from 0017. Its goal (the bottle on the cabinet top), task_place_spec (the top's region, surface 0.2155) and monitor are the bottle task's. Z runs 0130/0131 held every requirement and took the shared changes with no change of their own.

## Missing interface
- None found. The recheck uses `look_bottles` (one perception call made by the program while a skill runs) and `get_observation` + `mask_to_point_cloud` + `crop_point_cloud` (not perception calls).
