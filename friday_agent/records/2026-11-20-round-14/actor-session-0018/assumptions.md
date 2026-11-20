# Assumptions of the hand-over (session 0018)

Read against drawer 0093-0129 and bottle 0113-0121, 0130, 0131 (compact evidence). The current package runs are drawer K (0122-0124, 0126-0128) and bottle Z (0130, 0131): session 0017 plus the operator's edits E1-E7. L (0125, 0129) is 0017 without the edits. H/J/W/Y are 0017 under the earlier framework.
**verified** = a record shows it (task, episode, step, value); **hypothesis** = the records agree, none shows it. A1-A29 are as before.

## Earlier assumptions against the new runs (status)
- **A30 (scene's move after a withheld close).** Confirmed.
  - **verified**: drawer 0126 obs 2: "moved [0.4497,-0.0548]->[0.5699,0.2453] by scene (hand 0.0005 m ... the program saw it standing at ...)"; no_unintended_effect held. Drawer 0127: the same (hand 0.0178 m).
- **A31 (places from the frame's cells).** Confirmed for record-like starts.
  - **verified**: every K/H/J run has a pool with rejections by reason (0122: inside 30, footprint 66, gap 19, reach 17). The first choice is the observed place (0122/0126-0129: (0.63,0.26); 0124: (0.66,0.31)). No `scene_cells` error in any account.
  - Timing was wrong for K/Z (see A44).
- **A32 (gap to a known bottle ≥ 0.005 m).** Contradicted at its margin: replaced by A41.
- **A33 (experience ranks; the selector does not certify).** Confirmed.
  - **verified**: guided H/K chose `observed` whenever one was in the pool.
  - **verified**: after a failed set-down, drawer 0128 search 1 (step 975) chose (0.72,0.2), class `similar`, yaw -90, and it stood (placed diff 0.0049).
  - **verified**: neutral J chose `untested` places that stood (0098 (0.51,0.41); 0104 (0.72,0.14); 0109 (0.75,0.23)).
- **A34 (planned places are occupancy).** Confirmed.
  - **verified**: drawer 0123 relocation 2 (0.6,0.23), gap 0.0245 to the planned (0.66,0.31), carry raised: lift 0.2028.
- **A35 (generator bounds).** Confirmed.
  - **verified**: generator solver calls 7-37 per episode (0123: 37, all ik 40). The planner's end shows no solver-bound failure.
- **A36 (failure demotes the place).** Confirmed.
  - **verified**: 0128: (0.63,0.26) was not chosen again after its put-back.
- **A37 (monitor budget).** Confirmed.
  - **verified**: drawer 0125 ran 3590 steps with 180 checks, and no check was unknown for a limit.
- **E2/E3 (operator): a cancel discards the rest of a checked path.** Confirmed.
  - **verified**: drawer 0127, step 240: the checked approach was cancelled after 240 of its 361 waypoints. It was not sent again; the look saw the bottle elsewhere, and the step was cancelled with bottle_moved. Bottle 0131 at 340: the same.
- **E4/E6 (operator): a refused carry puts the bottle back; a refusal is not a contact.** Confirmed once.
  - **verified**: drawer 0128, step 483: the carry was refused (kind `no_result`, carried 1). A checked way back was validated, and the bottle was put back ("put back, seen standing"). The step failed at 975; revision 1; relocation 2 placed it.
- **E5 (operator): validate before the first step.** Confirmed. **verified**: 11 validations in the K/Z digests (two each in 0123, 0128 and 0131), all validated.

## A38. A place judged at the search stays valid until the set-down: CONTRADICTED (unnamed so far)
- **What is assumed.** `place_observed` and the validation judge the place on the frame of the search. Nothing judges it again before the bottle is carried there.
- **Where.** Package `relocate_bottle` (between the lift and the carry), `relocate_place_observed`, `relocate_validate`.
- **What follows.**
  - **verified** drawer 0129 (L): monitor `bottle_displaced` at step 280. The other bottle went (0.5604,0.3503) -> (0.5746,0.2481), 0.057 m from the bound place (0.63,0.26); bodies of 0.035 m radius overlap at that distance. The program set the bottle down there anyway. Judged deviated; the account says "violated" (moved "by robot, hand 0.1136 m").
  - **verified** drawer 0128 (K): `bottle_displaced` at 420, then the carry was refused at 483. The checking planner was the only thing that stopped it.
- **Revision (execution, shared).** `place_recheck` runs after the lift and the carry-start look, with no control step in between. The place is invalid on positive evidence only:
  - a standing bottle-like thing of that look, not at the hand, within 2·0.035 + `GAP_DISK_MIN` of the place;
  - or at least 3 cells of a fresh frame inside the footprint that stand 0.03-0.35 m above the surface.
  - Then the bottle is put back, and the step fails with `place_invalidated`: no release at a place newer evidence contradicts. The record keeps the check.
  - Unknown (no look, no cells) keeps the place: insufficient evidence is not taken for a change.
- **Prediction.** Right: in a 0129-like run the record has `place_recheck` "invalid: bottle at ..." at about step 330-500 and a put-back. Search 1 binds another place at least 0.02 m (body gap) from the moved bottle, and the account has no robot-caused change. Declared at about 3000-3400. Wrong: a `place_recheck` invalid in a quiet run (a false alarm: the arm's points or another bottle at the hand), or a set-down beside a moved bottle.

## A39. A planner refusal of kind `no_result`/`plan_failed` proves nothing permanent (NEW, hypothesis)
- **What is assumed.** These kinds say the search found no path, not that the goal collides. One more request of the same move is a bounded alternative; kinds naming a collision (`*_collision`, `goal_ik`, `orientation_not_held`) are not asked again.
- **Where.** Package `free_move` (operator E2, revised).
- **What follows.** **verified**: the only refusal in all records was drawer 0128, step 483 (`no_result`). The same carry had validated at step 0. Whether a second request would have answered is **open**.
- **Revision (execution).** One more request after such a refusal (`CHECKED_REFUSED_RETRY` = 1). Both are in `report["moves"]`.
- **Prediction.** Right: a record with `no_result` shows a second request, and either a validated path or a second refusal followed by the put-back. Wrong: a validated retry whose path then meets contact (an execution `failed` with the bottle in the hand).

## A40. The return to the start is free-space motion and goes on a checked path (NEW, hypothesis)
- **What is assumed.** The records' unchecked return (via, high, start pose, joints) reaches the start.
- **What follows.**
  - **verified**: every K return has an unchecked move that ended `failed` after 142-152 steps: 0122 step 1053, 0123 1141 and 2441, 0124 1203, 0126 623, 0127 435, 0128 850.
  - **verified**: 0128's second return had two of them (2068, 2216) and ended 0.1215 m from the start. `ee` was contradicted and the placing step was judged failed; the account said task "unknown".
- **Revision (execution, shared).** `return_to_start` asks the checking planner for a path to the start joints (no carried thing) and sends it once.
  - Cancelled: the rest is discarded and nothing is resent.
  - Refused or no answer: the records' return as before, recorded as `home: unchecked fallback (refused|unknown)`.
- **Prediction.** Right: `ee` confirmed (diff ≤ 0.01) after every relocation, no 140-150-step failed unchecked move in the return, relocations about 100-150 steps shorter. Wrong: a refused or unknown return in a quiet run (the fallback shows), or `ee` still off by more than 0.03.

## A41. Body gap to a known bottle ≥ 0.02 m (replaces A32's 0.005)
- **What is assumed.** 0.005 m was enough between a placed bottle and a known one.
- **What follows.**
  - **verified** drawer 0106 (I): places (0.61,0.25) and (0.68,0.22), 0.0762 apart (gap 0.006). `bottle_lying` at 1540 during relocation 2; both relocations deviated. That carry also passed about 0.065 m from the first bottle unraised (lift 0.14), so the records do not separate the two causes.
  - **verified**: every two-bottle K/H run kept a gap of at least 0.0245 and both bottles stood: 0093/0099 (0.0251/0.0252), 0123 (0.0245).
  - The checked descent carries spheres that reach beyond the cylinder (api.md). A place 0.006 m from a bottle invites a refused descent.
- **Revision (model, shared).** `GAP_DISK_MIN` = 0.02 (the same as the gap to occupied cells).
- **Prediction.** Right: no chosen place has `gap_bottle` < 0.02, and every record-like start chooses as before (all chosen gaps ≥ 0.0245). Wrong: a record-like start whose pool loses its first place (a different place class in `executed-relocate_bottle`).

## A42. A dropped carried bottle is an object effect the drawer monitor must report (NEW)
- **What is assumed.** The drawer monitor reports a drop only when a standing bottle appears at no known place.
- **What follows.** **verified** drawer 0125 (L): "a carried bottle left the gripper during bottle-carry-2" (account: no_unintended_effect violated). The monitor's events are `pull_stalled` only, and it declared done at 3590. The bottle came down near its own place (0.4469,-0.0375 against 0.4499,-0.0545).
- **Revision (monitor, drawer).** Event `carried_bottle_lost`, once per carry: the hand was carrying (closed, axis down, lifted) and the gripper is commanded closed but reads empty. It is reported without a cancel: the program's own loss handling acts, and the event keeps the trajectory-level violation in the record.
- **Prediction.** Right: a run with a loss has the event at the first check after it. Wrong: the event in a run without a loss, for example at a close on air (the hand is not then `carrying`).

## A43. A relocation needs about 1450 control steps under checked paths (NEW)
- **What follows.** **verified**: K relocations took 1148-1428 steps (0122 1176, 0123 1369/1148, 0124 1332, 0128 1428). The old guard was 900.
- **Revision.** `RELOCATE_MIN_STEPS` 900 -> 1450.
- **Prediction.** A relocation never ends with the episode while the bottle is in the hand.

## A44. Checked paths are slower than the records' moves (NEW, verified)
- **verified**: bottle 0130 declared at 990, against 750 for 0113/0116 (same start, unchecked). Drawer 0122 at 1770 against 0094 at 1490; 0123 at 3110 against 0093 at 2390.
- The approach path alone is 277-361 control steps (0128 steps 0 and 975).
- Predictions are now taken from the K/Z runs. A40 shortens each return by about 100-150 steps (hypothesis).
