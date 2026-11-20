# Expected outcomes (session 0018)

Every line is a **hypothesis**; steps are control steps of the record. The baselines are K/Z runs, which ran the same planner and checked paths.

**Who sends the control steps** (`call_origin`):
- As in 0017+E1-E7.
- New: `relocate_execute > return_to_start > free_move > execute_trajectory` (checked, `home-checked`). The records' `move` calls appear under `return_to_start` only after stdout `home: unchecked fallback`.
- `place_recheck` sends no control step: `relocate_bottle > look_bottles > segment_text` and `place_recheck > scene_cells > get_observation | mask_to_point_cloud | crop_point_cloud`.

**Always:**
- Every relocation that lifted a bottle has one `place_recheck {... 'verdict': ...}` line in stdout, between `bottle-lift2` and the checked `bottle-carry`.
- No chosen binding has `gap_bottle` < 0.02.
- No unchecked return move ends `failed` after 140-150 steps.
- `ee` diff ≤ 0.01 after a drawer relocation.
- Wrong if: a `place_recheck` invalid in a quiet run (a false alarm), or `home: unchecked fallback` in a quiet run.

## Task bottle
| start | sequence, binding | the record will show | where it can fail |
| --- | --- | --- | --- |
| quiet (0130-like) | relocate_bottle → (0.3728, -0.2464) observed, yaw +90 | recheck valid; checked return not reached before the declaration (declared during the rise, as in 0130); declared 990 ± 40 | recheck invalid from the top's own cells (surface 0.2155 wrong): put back, a second search, about 1900 |
| bound bottle moved during the approach (0131-like) | relocate (cancelled bottle_moved) → relocate at the new spot → the same place | cancel at about 340, the checked approach discarded, checked return (`home-checked`), declared 1600-1700 | the checked return refused: fallback noted, about +100 steps |
| a bottle-like thing moved onto the place after the search (never seen) | relocate → recheck invalid → put back → search 1: another place on the top | `place_invalidated` in the step's evidence, one revision, declared about 2000-2300 | the thing hidden behind the arm from agentview: recheck valid, then the checked descent refused → put back (as E6) |

## Task drawer
| start | sequence, binding | the record will show | where it can fail |
| --- | --- | --- | --- |
| one bottle, quiet (0122/0124-like) | relocate → (0.63, 0.26) or (0.66, 0.31) observed → grasp_handle → pull_drawer | recheck valid; `home-checked` reached; ee confirmed; declared 1650-1900 (100-150 earlier than 1770/1930) | the checked return refused (fallback, as before) |
| 0128/0129-like (the scene moves the other bottle near the place at 280-420) | relocate (place_invalidated, put back) → relocate to a place ≥ 0.02 body gap from the moved bottle → grasp → pull | `bottle_displaced` (no cancel); recheck invalid naming a bottle at about (0.57, 0.25); one revision; second relocation as_predicted; ee confirmed; account: stable held (put-back taken again), task complete; declared 2800-3300 | the move happens after the recheck, during the carry: the checked descent refuses (put back as 0128), or a moved bottle at body gap 0.01-0.02 passes the recheck and the set-down touches it |
| bound bottle leaves during the approach (0126/0127-like) | relocate (cancelled) → grasp → pull | cancel 240-400, checked return; declared 1100-1350 | none new |
| two bottles in the volume (0123-like) | relocate A → (0.66, 0.31) → relocate B → (0.6, 0.23) (gap 0.0245) → grasp → pull | both rechecks valid; declared 2850-3110 | the second place turned down for the new gap (if the observed gap reads < 0.02): another place, +100 steps |
| scene puts the other bottle into the volume (0075-like) | relocate → grasp → pull; relocate from the bar → a place ≥ 0.02 from the first → grasp → pull | (0.66, 0.31) not chosen beside (0.61, 0.25) any more (gap 0.008 < 0.02); declared about 3400-3800 | fewer than 1450 steps left at the second relocation: not started, the goal is not reached |
| a carried bottle dropped (0125-like) | relocate (lost) → relocate the fallen bottle if it stands in the volume → grasp → pull | monitor `carried_bottle_lost` at the first check after the loss (no cancel); account no_unintended_effect violated | the gripper reads ≥ 0.04 after the loss (no event) |
| no bottle in the volume (0046-like) | grasp_handle → pull_drawer | no recheck, no relocation; about 610 | none |
