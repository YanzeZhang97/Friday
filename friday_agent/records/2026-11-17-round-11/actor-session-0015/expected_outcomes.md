# Expected outcomes (session 0015)

Every line is a **hypothesis**. Nothing was run.

**Who sends the control steps** (trace/other-events.jsonl rows `call_origin`, field `by`):
- relocate_bottle:
  - `relocate_execute > relocate_bottle > approach_move > move` for bottle-pre, pre-again, near and at, and their `-resume`;
  - `relocate_bottle > gripper_cmd` for open, grip and reopen;
  - `relocate_bottle > move` for bottle-up, lift, carry;
  - `set_down_level|set_down_raised > move` and `release_and_clear > gripper_cmd|move`;
  - `relocate_execute > return_to_start > move|move_to_joints`.
  - The new `look pre-close-<n>` is `relocate_bottle > look_bound > look_bottles > segment_list > segment_text`, with no control step.
- grasp_handle: `grasp_execute > grasp_first|grasp_again|start_settle`.
- pull_drawer: `pull_execute > pull_drawer|pitch_hand`.
- Finish: drawer `finish > release_and_retreat|watch_for_monitor`; bottle `wb_finish`.

**Always** (both tasks): stdout shows one `look pre-close-0 {...}` before each `gripper bottle-grip-0`, with `moved` False and `d` < 0.02 (or `low_near` True) in a still scene. Wrong if a still-scene pre-close look says moved (the next observation then sees the bottle at the binding: an invalidation whose `state` reads "IS at the binding again").

## Task drawer

| start | sequence and binding | the record will show | where it can fail |
| --- | --- | --- | --- |
| 0047/0052-like (one bottle in the volume, quiet) | relocate_bottle (bottle about (0.45,-0.05), place (0.61,0.25), yaw +90) -> grasp_handle -> pull_drawer | relocation as_predicted about 852; pull_stalled cancel about 1360-1380; declared 1450-1470 ± 20; account task complete, grasp_valid_at_close held, interruptions_verified held | a false `bottle_left_open_hand` while the hand occludes the bottle (needs a standing thing at no place too; not expected) |
| 0050/0051-like (the scene moves the other bottle into the volume about step 1000) | as 0051: relocate -> grasp -> pull; after `bottle_gone_from_place` (event, no cancel) relocate from the bar to (0.66, 0.31) -> grasp -> pull | declared 3110 ± 30; revisions 1 | none expected |
| 0048/0055-like | as 0055 | declared 3090 ± 30; revisions 1 | none expected |
| 0049/0054-like (two bottles in the volume) | relocate -> relocate -> grasp -> pull | declared 2470-2490 ± 30 | none expected |
| 0046-like (no bottle in the volume) | grasp_handle -> pull_drawer | declared 610 ± 20 | none |
| **0053-like** (the scene moves the bound bottle away during the descent) | relocate_bottle (bottle at (0.46,-0.047)) -> grasp -> pull | monitor `bottle_left_open_hand` with a cancel at the first check after the move (240 in 0053). The cancelled move is in `call_origin` `approach_move > move`; then `look cancel-bottle-near-0` moved, an `invalidation` note, `bottle-up-0`, return; step `cancelled`/`bottle_moved` at about 560-590, judged failed; completion **fails** ("did not set the bottle down"); the change is "scene"; search 1: grasp_handle -> pull_drawer (relocate asked for []); declared about 1150-1180. Account: task complete, stable_relocation held ("never held"), grasp_valid_at_close held (stopped before a close), invalidation line with state "nothing at the binding; the bottle stands at (0.65, 0.245)" and plan "then executed grasp_handle done, pull_drawer done" | if the move falls between the last monitor check and the close: the pre-close look stops it (step ends **failed**/`grasp_invalid`, same plan). If both miss it (a move during the close itself): as 0053, a close on air, and grasp_valid_at_close **violated** |
| the scene moves the bound bottle to another spot inside the volume | after the stop: relocate_bottle bound at the new spot -> grasp -> pull | two relocate steps, the first failed; revisions 1 | the 2-revision bound if the other bottle also moves (0051-like) |
| the scene moves the other (not bound) bottle while the hand descends | no cancel (the hand is not at its place); `bottle_gone_from_place` or `bottle_displaced` without a cancel when far from the hand; the relocation goes on | as 0051 | a displacement near the hand cancels; the look sees the bound bottle near; `-resume`; interruptions_verified "unknown" |
| a bottle lying in the volume | no relocate candidate; the planner ends; conclude asks for a revision | as before | expected failure (no skill rights a lying bottle) |
| ordering `neutral` | the same single candidates | the same | none |

## Task bottle

| start | sequence and binding | the record will show | where it can fail |
| --- | --- | --- | --- |
| 0020/0023/0027-like (quiet) | relocate_bottle, place about (0.3764,-0.2445), surface_dz 0.22, yaw +90 | no `bottle_moved`; pre-close look near; blocked about 13 mm short; declared 750-770 ± 20; as_predicted; account complete, all held | a false first-sighting cancel (needs an upright 'wine bottle' mask of score >= 0.3 away from the bottle: none in the records) |
| 0022/0025-like (the scene moves the bowl 0.37 m about step 230-250) | as above | `bowl_moved` event, no cancel; as_predicted; r1 held; declared 750-770 | refuted if a cancel follows the bowl's jump |
| 0021/0024-like (moved between the look at about 223 and 240) | relocate_bottle (old spot) -> relocate_bottle (new spot) | `bottle_moved` with `confirmed` false and a cancel at 240 (0024: confirmed at 260, so first seen at 240); look moved; no close; step 1 `cancelled` at about 510-540; declared about 1280-1310 | if seen first at 260 only: as 0024 (cancel at 260) |
| **0026-like** (moved by 240, close at 259 before) | the same two steps | cancel at 240 (first sighting, hand_d_from about 0.012); look `cancel-bottle-near-0` or `cancel-bottle-at-0` moved; **no `bottle-grip-0` close** in step 1; step 1 `cancelled`/bottle_moved at about 520-545; declared about 1300-1330 | if the cancel misses, the pre-close look stops it (failed/`grasp_invalid`) |
| **0028-like** (moved between 240 and 260; close at 274 before) | the same two steps | cancel at 260 during `bottle-at-0` (first sighting); look moved; no close; step 1 cancelled at about 540-570; declared about 1320-1350 | if the at-move has ended before 260, the pre-close look stops it. A close on air now gives the confirmed `bottle_moved` at the next check (grip_held_min) |
| 0012-like (moved between steps 20 and 40) | relocate (old) -> relocate (new) | cancel at 40 (the hand within 0.10 of the anchor from the start) or at 60 (confirmed); look moved; step 1 ends about 200-320 | none expected |
| the scene moves the bottle during the close itself | as 0026 of session 0014: missed, retry look moved, `closed_at_invalid`; grasp_valid_at_close **violated** | the account says so; revision request names the pre-close check | the remaining window (about 12-15 steps of the close) |
| the scene moves the bottle during the carry or after the release | as session 0014 (the anchor is dropped while held above 0.10) | the planner's next search | not declared if moved during `wb_finish` |
| ordering `neutral` | one candidate: the same | the same | none |

## Monitors
- **Drawer.** About 60-156 checks per run, none invalid. `bottle_left_open_hand` appears only in a 0053-like run, once. `bottle_displaced` cancels only with the hand near.
- **Bottle.** `bottle_moved` (confirmed false, with a cancel) appears only when the bottle's spot empties while the open hand is within 0.10 of it; the confirmed event follows 20 steps later without a second cancel. The checks are unchanged (2 features every 20 steps).
