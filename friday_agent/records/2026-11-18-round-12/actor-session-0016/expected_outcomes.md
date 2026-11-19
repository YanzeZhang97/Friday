# Expected outcomes (session 0016)

Every line is a **hypothesis**. Nothing was run. Steps are control steps of the record.

**Who sends the control steps** (`trace/other-events.jsonl` rows `call_origin`, field `by`):
- relocate_bottle:
  - `relocate_execute > relocate_bottle > approach_move > move` for bottle-pre, near, at and (new) `bottle-near-again-<n>`, `bottle-at-again-<n>`, `bottle-pre-relook-<n>`;
  - `relocate_bottle > move` for `bottle-relook-up-<n>` (new), bottle-up, lift, carry;
  - `relocate_bottle > gripper_cmd` for open, grip, reopen;
  - `set_down_* > move`, `release_and_clear > gripper_cmd|move`, `relocate_execute > return_to_start > move|move_to_joints`.
- The gate sends no control step: `relocate_bottle > grasp_gate > look_bound > look_bottles > segment_list > segment_text` (agentview); when that is inconclusive, `grasp_gate > look_hand > segment_list > segment_text` with camera `robot0_eye_in_hand`. Also new: `relocate_bottle > look_bottles` (`carry-start`) after bottle-lift2.
- grasp_handle: `grasp_execute > grasp_first|grasp_again|start_settle`. pull_drawer: `pull_execute > pull_drawer|pitch_hand`. Finish: drawer `finish > release_and_retreat|watch_for_monitor`; bottle `wb_finish`.

**Always**: stdout has one `gate pre-close-<n> {'verdict': ...}` before every `gripper bottle-grip-<n>`, and that verdict is `present`. Wrong if a close follows any other verdict.

## Task bottle

| start | sequence, binding | the record will show | where it can fail |
| --- | --- | --- | --- |
| quiet (0029/0033/0064/0069-like) | relocate_bottle, bottle about (0.45-0.58, -0.04..0.01), place about (0.376, -0.245), yaw +90 | gate `present` by agentview (no hand-camera segment_text); declared 760/770 ± 20; as_predicted; account complete, all held | a false `unverified` (agentview loses the neck at the grasp pose): relook-up and a second descent, +60-90 steps |
| bowl moved by the scene (0032/0035/0068/0073-like) | as above | `bowl_moved` event, no cancel; 770; "by the scene: 1" | none |
| bound bottle moved during the descent, visible (0030-0038, 0065-0071-like) | relocate (old) → relocate (new spot) | monitor cancel at 240/260/280 and `cancel-...` look moved, or gate `pre-close-0` `moved` by agentview (as 0065-0071). No close. Step 1 failed at about 540-600; declared 1270-1340 | none |
| **0072-like**: moved between the last monitor check and the close, behind the arm | relocate (0.4535, -0.036) → relocate (≈ (0.354, -0.040)) | `gate pre-close-0` agentview empty → `look hand-pre-close-0`. The verdict `moved` (hand camera elsewhere, ≈ 0.1 m) or `unverified` → `bottle-relook-up-0` → `gate relook-0` (agentview from the pre-grasp height or hand camera: `moved`). **No `bottle-grip-0` before the rebinding.** Step 1 failed with `grasp_invalid` or `grasp_unverified` at about 560-620; search 1 binds at the new spot; declared 1350-1420; grasp_valid_at_close "held"; an invalidation line with kind moved/unverified and state "nothing at the binding" | relook `present` on a false hand-camera mask at the old spot (A26 wrong): a second descent and a close on air → grasp_valid "violated" |
| moved during the close itself (steps 272-283) | as 0072 of session 0015 | close read 0.05, retry look moved, `closed_at_invalid`; "violated" | not preventable by a look before the close |
| bottle hidden from both cameras at the grasp pose but there | relocate → (failed `grasp_unverified`) → relocate, other turn first | `invalidation_followup` "the withheld close was not needed"; second try with yaw −90; declared later (≈ +600 steps) or the revision bound | three withheld closes in a row end the planner (account recover_not_stop "violated") |
| ordering `neutral` | the same single candidate | the same | none |

## Task drawer

| start | sequence, binding | the record will show | where it can fail |
| --- | --- | --- | --- |
| 0058-like (one bottle in the volume, quiet) | relocate_bottle (≈ (0.47, -0.05) → (0.61, 0.25), yaw +90) → grasp_handle → pull_drawer | gate `present` by agentview; `carry-start` look; declared 1450 ± 20; account complete | none |
| **0060-like** (the scene moves the other bottle 0.2 m by step 260) | as above | monitor `bottle_displaced` at 280, no cancel. Observation 2: `changes` moved (0.5608, 0.3545)→(0.7596, 0.3534) **by 'scene'** with `seen_at` "...the look pre-close-0 (or carry-start)...". relocate as_predicted, **no revision**; declared 1450; account no_unintended_effect "held", task "complete" | the move happens after the carry-start look (≈ step 300-320): then as 0060 ("robot") |
| 0056/0059/0061-like (bound bottle leaves during the descent) | relocate → grasp → pull | `bottle_left_open_hand` cancel at 240-280 and look moved, or gate `pre-close-0` moved. No close. Failed at about 560-600; declared 1110-1180; account complete | none |
| 0057/0063-like (the scene puts the other bottle into the volume at about 1000) | relocate → grasp → pull; relocate from the bar → grasp → pull | `bottle_gone_from_place` at 1060; declared 3070-3110 ± 30; revisions 1 | none |
| 0062-like (two bottles in the volume) | relocate → relocate → grasp → pull | declared 2470-2520; in the second relocation `look_known` holds the first bottle at its place, `known_elsewhere` lists it | none |
| no bottle in the volume | grasp_handle → pull_drawer | declared about 610 | none |
| bound bottle hidden at the grasp pose and the other bottle visible | relocate | gate: agentview `known_elsewhere` only → hand camera → `present` (close) or `unverified` → relook from above (agentview `near`) → second descent → close | the hand-camera rule (A26) is new |
| a bottle lying in the volume | no relocate candidate; the planner ends | conclude asks for a revision | expected failure |

## Monitors (unchanged)
- Bottle: `bottle_moved` cancels only when the bottle is seen at a new spot while the open hand is within 0.10 m of the anchor; `bowl_moved` never cancels; about 39-71 checks.
- Drawer: `bottle_left_open_hand` once per moved bound bottle; `bottle_displaced` without a cancel when the hand is far; `pull_stalled` cancel at the stop.
