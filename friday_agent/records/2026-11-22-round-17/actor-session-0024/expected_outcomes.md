# Expected outcomes (session 0022)

Every line is a **hypothesis**. Steps are control steps of the record. Baselines are the U (drawer) and 28be7aec (bottle) runs from the same start.

## Who sends the control steps (`call_origin`)
- Unchanged:
  - the approach: `relocate_execute > relocate_bottle > approach_move > free_move > execute_trajectory`;
  - a held move: `... > carry_checked > free_move > execute_trajectory`, or after no answer `... > free_move > line_move > execute_trajectory` (`checked_by check_motion`);
  - the handle skills: `grasp_execute`/`pull_execute > move`; the return: `return_to_start > free_move`.
- New:
  - after a held move without any answer: `... > carry_checked > ask_again > hold_still > move_to_joints` (≤ 15 steps, the hand moving ≤ 0.005 m), then `ask_again > line_move > execute_trajectory` when a round's check is validated;
  - over the origin after a check refused `path_scene_collision` at fraction ≥ 0.5: `put_back > retrace_down > set_down_level > move` (`bottle-retrace-down`).

## Always
- `ask_again` rows only after a move whose every request was `unknown` and that sent nothing. At most 3 holds and 3 checks per move. Never after a refused or cancelled request.
- No `bottle-place-descent` after any refused request; no `bottle-retrace-down` after a cancel, a short end, or a check refused below fraction 0.5.
- The hand opens only after an executed way down that came to within 0.02 m of the grasp height (level), or after contact while stepping down (raised). Unchanged.
- In a run that ends `held`, the first 300 characters of `stable_relocation` name the footprint as `occupied N/M seen, tops [...]`, or `free`.

## Task drawer
| start like | sequence, binding | the record will show | where it can fail |
| --- | --- | --- | --- |
| 0241/0248 (quiet) | relocate (0.4655,-0.0507)→(0.63,0.23) → grasp → pull | as 0241: no `ask_again`; declared 1610-1670 | — |
| 0247 (carried searches time out, checks answer) | the same | carry and place-high by `check_motion`; declared about 1670 | — |
| 0245 (all six requests time out at 668) | the same | after place-high: 3 rounds of `move_to_joints` (≤ 15 steps) + `motion_check`, then footprint with numbers. If a round validates: sent, `bottle-place`, release, declared about 1650-1800. If not: put-back `bottle-back` search + 2 checks + 3 rounds | every round `timeout`: `held` as in 0245, about 90 steps and 6 timeouts later (about 760) |
| 0246 (two bottles, all requests time out at 774) | relocate A → relocate B → grasp → pull | as the row above at 774; then as 0242 (3010) or 0244 (4170), so declared 3100-4300 | the 4500-step bound if B also needs a put-back |
| 0243/0210 (a thing comes to the place before the carry) | relocate (place invalid at 482, put back) → relocate elsewhere → grasp → pull | at 482: search refused ×2, check refused at about 0.84, `retrace_allowed`, footprint not occupied, `bottle-retrace-down`, `bottle-place`, release, `put back`; `relocate_bottle failed`, then `as_predicted`; declared 2800-2900 | the origin's footprint occupied, or the check refused below 0.5: `held` as in 0243 |
| 0242 (two bottles, quiet) | relocate A → relocate B → grasp → pull | declared about 3010 | — |
| 0244 (two bottles, one put back) | relocate ×3 → grasp → pull | declared about 4170 | 4500-step bound |
| 0213 (bound bottle leaves during the approach) | relocate (cancelled) → grasp → pull | declared about 1370; no `ask_again` (nothing held) | — |
| no bottle in the swept volume (0046-like) | grasp → pull | about 610 | — |
| a thing comes to stand at the place during the carry | relocate | place-high search, then check `refused path_scene_collision` (not over the origin, so no rounds and no descent); `bottle-back` checked; at the origin the retrace rule; put back; relocation elsewhere; declared about 2800 | the way back gets no answer: rounds, then `held` |
| a monitor cancels a hold | relocate | a look `cancel-hold-…`; the round's check still asked; never an unchecked descent or retrace after it | — |

## Task bottle
| start like | sequence, binding | the record will show | where it can fail |
| --- | --- | --- | --- |
| 0249 (quiet) | relocate → the cabinet top | declared about 990 | — |
| 0251/0217 (place-high search times out) | the same | place-high by `check_motion`; declared about 970 | — |
| 0250/0216 (carry search times out) | the same | carry and place-high by `check_motion`; declared about 950-1000 | — |
| 0240-like but the check times out as well | the same | 3 rounds at 650; a validated round leads to contact stepping and release, declared about 1000-1100. Else the last resort with the footprint (as 0240, 13 steps), declared about 1000. Else the put-back with rounds, then `held` | all unanswered and the footprint not free: `held` |
| bound bottle moved during the approach (0182/0183-like) | relocate (cancelled) → relocate at the new spot | declared about 1570 | — |
| a thing put on the top's place after the search | relocate → recheck invalid → put back (origin retrace rule) → relocate elsewhere | `place_invalidated`, one revision; declared about 1700-2000 | — |
