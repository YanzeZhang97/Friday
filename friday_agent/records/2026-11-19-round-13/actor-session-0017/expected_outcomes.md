# Expected outcomes (session 0017)

Every line is a **hypothesis**; nothing was run. Steps are control steps of the record.

**Who sends the control steps** (`trace/other-events.jsonl`, rows `call_origin`, field `by`): as in 0016.
- relocate_bottle: `relocate_execute > relocate_bottle > approach_move > move`, `relocate_bottle > move | gripper_cmd`, `set_down_* > move`, `release_and_clear`, `relocate_execute > return_to_start`.
- grasp_handle: `grasp_execute > grasp_first | grasp_again`. pull_drawer: `pull_execute > pull_drawer | pitch_hand`.
- Finish: drawer `finish > release_and_retreat | watch_for_monitor`; bottle `wb_finish`.
- New calls that send no control step:
  - `relocate_candidates > place_pool > place_frame > scene_cells > get_observation | mask_to_point_cloud | crop_point_cloud`, once per observation (a cache hit after that);
  - `place_pool > place_yaw > yaw_margin > ik_cached > ik_joints > solve_ik`;
  - `relocate_place_observed > place_frame` (no tool call after the first).

**Always:**
- stdout has `scene_cells {... 'error': None ...}` once per observation in which relocate_bottle is asked for candidates, and one `place_pool {...}` per bottle and searched state.
- Each `generation` row of the trace has at most 30 solver calls, `solver_calls_episode` ≤ 240, and up to 6 pool entries plus `rejected` entries with reasons.
- Wrong if: `error` is not None (the depth name or the mask failed: then no candidate and the planner ends), or a `place_pool` with an empty pool in a record-like start.
- As before: one `gate pre-close-<n>` with verdict `present` before every `gripper bottle-grip-<n>`.

## Task bottle

| start | sequence, binding | the record will show | where it can fail |
| --- | --- | --- | --- |
| quiet (0081/0085-0087/0090/0092-like) | relocate_bottle. Pool rank 0 = the rule point (about (0.373-0.384, -0.246..-0.263)), class observed, yaw +90, lift about 0.29. Ranks 1-5 similar/untested grid points on the top | `generation`: grid about 50, rejected mostly "inset"/"footprint" near the border; chosen rank 0; declared 750-770 ± 20; as_predicted; account complete, all held; stable_relocation evidence has "class observed: placed" | a rule point turned down for "inset" (the top's unseen notch near x 0.42-0.46, y -0.34..-0.30): then a similar point is chosen and `place_tried` is unknown (estimate < 0.5, wider pass) |
| bound bottle moved during the descent (0082-0084, 0088-0091-like) | relocate (old binding, rank 0 place) → relocate (new spot, rank 0 place) | as in 0016: gate pre-close-0 or relook-0 `moved`, no close, failed at 540-590, declared 1310-1390 | none new |
| bowl moved by the scene (0085/0092-like) | as quiet | `bowl_moved`, no cancel, 770 | none |
| a thing standing on the top (never seen) | relocate to the best place whose footprint is free and ≥ 0.02 m (cells) from the thing | the rule point turned down "footprint: k occupied" or "gap"; a similar/untested place chosen; declared about 770-850 | the thing's cells hidden behind it from the camera (unknown) lower the pool; no place at all → the planner ends (account: revision request with the generation text) |

## Task drawer

| start | sequence, binding | the record will show | where it can fail |
| --- | --- | --- | --- |
| one bottle in the volume, quiet (0077/0080-like) | relocate_bottle (≈ (0.45, -0.055) → (0.61, 0.25), class observed, yaw +90, lift 0.14) → grasp_handle → pull_drawer | pool: (0.61, 0.25), (0.66, 0.31) observed; (0.58, 0.27) dropped as a duplicate; similar grid points. Declared 1470 ± 20; account complete | (0.61, 0.25) turned down for "gap" (stove or cheese cells nearer than measured): another place, declared ± 30 |
| **0078-like** (bound bottle moved 0.10 m during the descent, stays in the volume) | relocate (failed, no close) → relocate (new spot → (0.61, 0.25) observed, not demoted: `place_failures` sees the invalidation) → grasp → pull | gate moved at about 286; observation 2 `changes` "moved ... by scene" with `seen_at` "the program saw it standing at ..."; step 1 failed with no deviation; one revision; declared about 2100-2200; account no_unintended_effect held, task complete | the hand camera's spot more than 0.08 m from the observed new spot: "robot" as in 0078 (A30 wrong) |
| bound bottle leaves the volume during the descent (0074/0079-like) | relocate (failed) → grasp → pull | cancel at 240-300 or gate moved; declared 1110-1190; account complete | none |
| 0075-like (the scene puts the other bottle into the volume at about 1000) | relocate → grasp → pull; relocate from the bar (→ (0.66, 0.31), observed, (0.61, 0.25) turned down for "gap" to the placed bottle) → grasp → pull | `bottle_gone_from_place` at 1060; declared 3110 ± 30; 1 revision | none |
| 0076-like (two bottles in the volume) | relocate A → relocate B → grasp → pull; first and second bound to (0.61, 0.25) and (0.66, 0.31); either order (cost decides, A first by about 6 steps) | the generation after the predicted first step turns down (0.61, 0.25) ("gap ... planned or seen placed bottle"); second carry raised to about 0.20; declared 2470 ± 50 | three or more distinct searches use more solver calls; still under 240 |
| 0060/0080-like (scene moves the other bottle) | as one bottle | by scene, seen_at; complete; 1450-1470 | none |
| every remembered place occupied (never seen) | relocate to a similar place (class similar: gap ≥ 0.03, reach 0.62-0.75, carry ≤ 0.42) | `place_tried` unknown; best estimate < 0.5 → the wider pass (limit 6) recorded; declared later by the extra carry | no similar place: an untested one (estimate lower), still only places whose footprint is seen free |
| no bottle in the volume (0046-like) | grasp_handle → pull_drawer | no `place_pool` row; declared about 610 | none |
| ordering `neutral` | the pool's first 3 by key order (any class) | a place may be untested, but always passes place_observed, place_clear and reachable | an untested place that tips: monitor `bottle_lying`, deviation |

## Monitors (unchanged)
- Bottle: `bottle_moved` cancels only with the open hand near the anchor; `bowl_moved` never cancels; 39-71 checks.
- Drawer: `bottle_left_open_hand` once per moved bound bottle; `bottle_displaced` without a cancel when the hand is far; `pull_stalled` cancel at the stop. A bottle at a new place is a set-down by the hand (release_radius 0.06), not an event.
