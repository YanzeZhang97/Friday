# Expected outcomes (session 0021)

Every line is a **hypothesis**. Steps are control steps of the record. The baselines are the Q / 17bc08ae / O / P runs from the same starts.

## Who sends the control steps (`call_origin`)
- **Unchanged.**
  - approach: `relocate_execute > relocate_bottle > approach_move > free_move > execute_trajectory`;
  - descent, close, lift: `move` / `gripper_cmd`;
  - carry: `carry_checked > free_move > execute_trajectory`;
  - return: `return_to_start > free_move`;
  - drawer: `grasp_execute` / `pull_execute > move`.
- **Changed.** A put-back first asks `put_back > set_down_level > carry_checked > free_move` (label `bottle-place-high`, 2 carried `motion_plan` rows). Only then may it send:
  - `put_back > retrace_down > set_down_level > joint_retrace > move_to_joints` (label `bottle-retrace-joints`), or
  - `... > move` (label `bottle-retrace-down`, 1 try).
- **Gone.** No `relocate_bottle` runs twice inside one `relocate_execute` (no `retry_of`).

## Always
- Every put-back has carried `motion_plan` rows for the way down before any `bottle-retrace-*` move. Wrong if: a retrace precedes them.
- No retrace after a way down that was `cancelled` or `short`, or refused with a kind other than `no_result`/`plan_failed`.
- A retrace is never sent twice. After a retrace that ended short, the hand does not open (result `held`).
- No downward move after the fingers read ≤ 0.04 in a set-down (`lost_at` = `bottle-place*`).

## Task drawer
| start | sequence, binding | the record will show | where it can fail |
| --- | --- | --- | --- |
| quiet one bottle (0189) | relocate [0.4655, -0.0507] → [0.63, 0.23] → grasp → pull | declared 1630 ± 40 | none new |
| two bottles (0190) | relocate A → [0.66, 0.31], relocate B → [0.6, 0.23] → grasp → pull | declared 3010 ± 40 | a carry `unknown` (next rows) |
| carry `unknown` at about step 482 (0193/0188) | relocate (put back) → revision → relocate to another place (0188/0193: [0.6, 0.23]) → grasp → pull | ~482: 2 carried requests `unknown`; 2 `bottle-place-high` requests; `bottle-retrace-joints` of about 40-60 steps reaching within 0.01 m; release; failed at about 990-1050; revision 1; declared 2650-2800 | the revision's carry `unknown` too (0163-like row); the joint retrace stops short (`held`, the planner stops, safe stop) |
| timeouts persist (0163/0179) | relocate ×3, each put back | each: carry `unknown`, way down `unknown`, joint retrace, put back; the revision bound reached at about 2900-3000; account `safe_stop` held, `recover_not_stop` violated, bottle standing at its origin | a joint retrace short: bottle in the hand |
| the scene puts a bottle on the place (0191/0186) | relocate (recheck invalid ~492) → revision → relocate to [0.66, 0.31] → grasp → pull | `bottle_displaced` 420-480; 2 `bottle-place-high` requests (refused `plan_failed`/`no_result` as in 0161/0173/0186, or validated); then the joint retrace; declared 2890 ± 60 | a refusal of another kind: no retrace, `held`, no declaration |
| two bottles, first place invalidated (0192/0187) | relocate A (recheck invalid ~514) → revision → relocate A elsewhere → relocate B → grasp → pull | `bottle-place-high` validated (as 0187 step 504) or `unknown` and then `bottle-retrace-joints` (about 60-80 steps, like the lift's 71); no `carried_bottle_lost`, no `bottle_lying`; then as 0187: declared 4100-4250 | the step budget (0187 used 4170); the joint retrace stops short → `held`, safe stop, no declaration, no bottle lying |
| bound bottle leaves during the approach (0194) | relocate (cancel `bottle_moved`) → grasp → pull | cancel 400; declared 1370 ± 20 | none new |
| never seen: the put-back's arm has moved since the lift (a carry back from the place) and another bottle stands within 0.12 m | relocate | `rec["retrace"]` `why_not` "standing bottle(s) within 0.12 m"; result `held`; the planner stops; safe stop | a bottle seen standing where none is (the stop is then unneeded) |
| never seen: the fingers read empty during `bottle-place` | relocate | `lost_at` `bottle-place`, open, a 5 cm rise, no `bottle-place-2` | a reading ≤ 0.04 with the bottle still held |

## Task bottle
| start | sequence, binding | the record will show | where it can fail |
| --- | --- | --- | --- |
| quiet (0195) | relocate [0.5804, 0] → the top's rule point [0.3728, -0.2622] | declared 990 ± 20 | none new |
| bound bottle moved during the approach (0182/0183) | relocate (cancel 340) → relocate | declared 1570 ± 40 | none new |
| first carry `unknown` (0196/0185) | relocate (put back) → revision → relocate to another point of the top (0185: [0.4097, -0.2417]; 0196: [0.3597, -0.2171]) | 2 carried requests `unknown` at ~447; 2 `bottle-place-high` requests; `bottle-retrace-joints`; failed at about 700-800; declared 1650-1800 (0185: 1730) | the second carry `unknown` too: as 0163, the revision bound reached with the bottle standing on the table |
| a thing on the top's place after the search (never seen) | relocate (recheck invalid) → revision → relocate to another point | `place_invalidated`; checked way down, then the joint retrace; declared about 1600-1800 | as in session 0020 |
