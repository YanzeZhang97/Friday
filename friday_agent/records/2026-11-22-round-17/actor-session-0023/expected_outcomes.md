# Expected outcomes (session 0021)

Every line is a **hypothesis**. Steps are control steps of the record. Baselines are the S/T and 290b742b/b66bdfad runs from the same start.

## Who sends the control steps (`call_origin`)
- These are as in 0020:
  - the approach: `relocate_execute > relocate_bottle > approach_move > free_move > execute_trajectory`;
  - the drawer's handle skills: `grasp_execute`/`pull_execute > move`;
  - the return: `return_to_start > free_move`.
- New, after a held move whose search was `unknown` (or refused `no_result`/`plan_failed`): `... > carry_checked > free_move > line_move > execute_trajectory`.
  - The record has a `motion_check` row (status, kind, waypoints) before it.
  - The `motion_execution`/`action_execution` rows say `checked_by check_motion` and `checked_path` true.
- `place_descend > move` (`bottle-place-descent`) and `retrace_down > set_down_level > move` (`bottle-retrace-down`) only after `motion_check` rows `unknown` at the same step.

## Always
- A `motion_check` row only after a `motion_plan` row of the same move that was `unknown` (or refused `no_result`/`plan_failed` twice). There is never a second `absent: 1` `motion_plan` row after an `unknown` one for a held move.
- After a `refused` `motion_check` with a `path_*` kind, or a `line_deviation` rejection:
  - no control step for that move;
  - no `bottle-place-descent` or `bottle-retrace-down` for it;
  - at the place: `bottle-back` follows (search, then check).
- No unchecked way down after an `action_execution` with outcome `cancelled` in the same set-down.
- The hand opens only after an executed way down: level, within 0.02 m of the grasp height; raised, a contact while stepping down. Unchanged.
- In a run that ends `held`, the account's `safe_stop` evidence names the checks (`checked straight ways (check_motion): ...`) within its first 300 characters.

## Task drawer
| start like | sequence, binding | the record will show | where it can fail |
| --- | --- | --- | --- |
| 0208/0219 (quiet) | relocate (0.4655,-0.0507)→(0.63,0.23) or (0.4661,-0.0376)→(0.63,0.26) → grasp → pull | as before: no `motion_check`; declared 1630 / 1710 (± 40) | — |
| 0214/0223/0238/0231 (timeouts after the carry) | the same | at 668/676: one place-high search `timeout`, then `motion_check` `validated` (2-3 targets, ≤ 60 waypoints) sent `checked_by check_motion`; `bottle-place`, release; declared about 1560-1720 (0214: 1590, 0223: 1690) | `motion_check` `unknown`: last resort as in 0214 (footprint), or `held` as in 0238; `refused start_*` twice: `held` |
| 0239 (two bottles, timeouts after the first carry) | relocate A → relocate B → grasp → pull | at 774: `motion_check` validated, A placed; then as 0209 (3010) or 0211 (4170); declared 2950-4200 | the 4500-step bound if B also needs put-backs |
| 0212/0225 (timeouts at the carry over the origin) | relocate → grasp → pull (was: relocate put back → relocate → grasp → pull) | at about 483-490: carry search `timeout` → `motion_check` of the carry (8 targets) `validated` and sent; at the place as above; one relocation, revisions 0; declared about 1600-1800 (was 2670/2690) | check refused or deviating (> 0.015 m, > 6°): put back as before, declared about 2700 |
| 0210/0227 (scene puts a bottle at the place before the carry) | relocate (recheck invalid, put back) → relocate → grasp → pull | `bottle_displaced` 460/480; put back: where the search was refused `no_result`, a `motion_check` of the way down at the origin in place of `bottle-retrace-down`; declared 2810-2890 | — |
| 0209/0221 (two bottles, quiet) | relocate A → relocate B → grasp → pull | declared 2930-3010 | — |
| 0211/0229 (two bottles, one put back) | relocate ×3 → grasp → pull | declared 4030-4170; the put-back may now be a checked carry instead (one relocation fewer, about 3000) | 4500-step bound |
| 0213 (bound bottle leaves during the approach) | relocate (cancelled 400) → grasp → pull | declared 1370 | — |
| no bottle in the swept volume (0046-like) | grasp → pull | about 610 | — |
| a thing comes to stand at the place during the carry | relocate | the way down `motion_check` `refused` (`path_scene_collision`, `at_fraction` < 1); `bottle-back` (search, then check), set-down at the origin, `put back`; a new relocation elsewhere; declared about 2800 | the way back is unanswered too: `held` (safe stop violated) |
| a monitor cancels the checked way down | relocate | look, one `-after-cancel` request (search, then check); never `bottle-place-descent` or `bottle-retrace-down` after it | — |

## Task bottle
| start like | sequence, binding | the record will show | where it can fail |
| --- | --- | --- | --- |
| 0215/0233 (quiet) | relocate → the top (0.3728,-0.2622) / (0.3764,-0.2634) | declared 990 | — |
| 0217/0235/0240 (timeouts after the carry) | the same | at 650: place-high search `timeout`, `motion_check` `validated` to 0.04 m over the contact, then `bottle-place-down-k` contact stepping, release; declared about 960-1000 | check `unknown`: the last resort as in 0240 (13 steps); refused: put back → second relocation (about 1730) |
| 0216/0237 (timeouts at the carry over the origin) | relocate (was: put back → relocate) | the carry by `motion_check` (8 targets at the raised carry height) and placed; declared about 990-1050 (was 1730) | check refused: put back as before, 1730 |
| 0205/0206 | as 0205 (990) or as the line above | — | — |
| bound bottle moved during the approach (0182/0183-like) | relocate (cancelled 340) → relocate at the new spot | declared 1570 | — |
| a thing put on the top's place after the search | relocate → recheck invalid → put back → relocate elsewhere | `place_invalidated`, one revision; declared about 1700-2000 | — |
