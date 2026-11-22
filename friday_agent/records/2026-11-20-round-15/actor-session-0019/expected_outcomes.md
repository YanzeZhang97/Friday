# Expected outcomes (session 0019)

Every line is a **hypothesis**. Steps are control steps of the record; baselines are the M runs, same starts.

## Who sends the control steps (`call_origin`)
- As in 0018: `relocate_execute > relocate_bottle > approach_move > free_move > execute_trajectory` (approach), `move` (descent, lift), `carry_checked > free_move > execute_trajectory` (carry, place-high), `return_to_start > free_move` (`home-checked`); the drawer's `grasp_execute`/`pull_execute > move`.
- New, only after a put-back found no validated way down: `relocate_execute > relocate_bottle > put_back > retrace_down > set_down_level > move` (label `bottle-retrace-down`, then `bottle-place`, `bottle-release`, `bottle-clear`). `origin_free > scene_cells` sends none.

## Always
- No `grasp_handle` and no `relocate_bottle` step starts while `bottle_in_hand` is true. The stdout `observe` shows the fact. Wrong if: a grasp of the handle follows a relocation that ended `held`.
- `carried_bottle_lost` only during a relocation, never during `grasp_handle`/`pull_drawer`.
- A carried request after an unanswered or refused one shows `absent: held bottle` in `report["moves"]`.
- No hand opening after a `bottle-retrace-down` that ended more than 0.01 m short (rec `retrace.reached` false gives result `held`).
- Every account has a `safe_stop` entry.

## Task drawer
| start | sequence, binding | the record will show | where it can fail |
| --- | --- | --- | --- |
| quiet one-bottle starts (0132, 0134, 0143, 0145, 0147-like) | relocate → observed/similar/untested place as in M → grasp → pull | as M: recheck valid, `home-checked`, `ee` ≤ 0.01; declared 1690-2250 (± 40 of M) | the carry not answered at once (as N): second request with `absent`; if that answers, + about 0 steps |
| N-like timeouts (0157/0158) | relocate | step about 483: carry request 1 `unknown`, request 2 with `absent`. (a) validated: placed, declared about 1730-1800. (b) unknown again: descent ×2, then `put back by retracing the lift`, footprint `free`, result `put back`; revision 1; relocate again from the origin | (b) persists every time: put back twice more; the planner ends at the revision bound with the bottle standing at its origin and the drawer closed: account `safe_stop` held, `recover_not_stop` violated, task incomplete |
| scene puts the other bottle on the place (0150/0151/0156) | relocate (recheck invalid, put back) → relocate to another place ≥ 0.02 body gap from (0.5996, 0.2254) → grasp → pull | `bottle_displaced` 420 (no cancel); recheck invalid at about 485; the descent at the origin validated (with `absent`) or retraced; result `put back`; revision 1; second relocation as_predicted; declared 2900-3300 | the retrace footprint `occupied` (a false cell): held, safe stop (no grasp); or the second carry also refused |
| scene moves the other bottle near the place, origin kept free (0137) | as 0137 | put back on a validated path, place (0.78, 0.17) or similar; declared 3100-3200 | none new |
| bound bottle leaves during the approach (0135/0136/0148/0149) | relocate (cancelled bottle_moved) → grasp → pull | cancel 240-400; declared 1050-1370 | none new |
| two bottles (0133, 0140/0141) | relocate A → relocate B → grasp → pull | declared 2900-3150 | a timeout in either carry: one put-back, one more relocation; with 2 failures the bound ends it |
| no bottle in the volume (0046-like) | grasp → pull | no relocation; about 610 | none |
| a bottle stays in the hand (retrace stopped short or footprint occupied) | relocate (failed, held) → nothing | the next search offers no grasp and no relocation: "no sequence"; the bottle in the hand above its origin; account `safe_stop` violated (bottle in the hand), `stable_relocation` violated | the reading leaves the band while held (a slip): `bottle_in_hand` false, then the grasp is offered again |

## Task bottle
| start | sequence, binding | the record will show | where it can fail |
| --- | --- | --- | --- |
| quiet (0138/0153-like) | relocate → (0.3728, -0.2464) / (0.3764, -0.2637) observed | declared 990 ± 20 | carry unanswered at once: second request with `absent` |
| N-like timeouts (0159) | relocate | step about 466: as the drawer row (a)/(b). (b): put back on the table at (0.5563, -0.0047) by the retrace, revision 1, relocate again; the episode goes on instead of ending at 466 | the timeouts persist: three put-backs, the planner ends at the bound; the bottle standing on the table, `safe_stop` held, task incomplete |
| bound bottle moved during the approach (0139/0155) | relocate (cancelled) → relocate at the new spot | cancel at 340; declared 1550-1700 | none new |
| a thing put on the place after the search | relocate → recheck invalid → put back (validated or retraced) → relocate to another place on the top | `place_invalidated`, one revision; declared about 2000-2300 | the top's own cells read as occupied at the origin footprint (only for an origin on the top: never in these starts) |
