# Expected outcomes (session 0020)

Every line is a **hypothesis**. Steps are control steps of the record. Baselines are the O/P/e7a8a064 runs from the same starts.

## Who sends the control steps (`call_origin`)
- As in 0019:
  - approach: `relocate_execute > relocate_bottle > approach_move > free_move > execute_trajectory`;
  - descent, close, lift: `move` / `gripper_cmd`;
  - carry: `carry_checked > free_move > execute_trajectory`;
  - return: `return_to_start > free_move`;
  - the drawer's `grasp_execute` / `pull_execute > move`.
- New:
  - a second try runs `relocate_execute > relocate_bottle > ...` a second time inside one execution;
  - the put-back over the origin: `put_back > retrace_down > set_down_level > move` (label `bottle-retrace-down`) with no carried request before it;
  - at the place after `unknown`: `set_down_level|set_down_raised > vertical_descent > move` (label `bottle-place-vertical`);
  - a carry without the hold: `free_move > execute_trajectory`, try `hold False`, `tilt` ≤ 10.

## Always
- The second request of a carried move after `unknown` has `hold_orientation` false (`motion_plan` row: hold false, carried 1). It is sent only with a tilt ≤ 10. Wrong if: a path with a reported turn > 10 is sent.
- A put-back over the origin has no `motion_plan` row between the carry's requests and `bottle-retrace-down`.
- No `bottle-place-vertical` after a refused or cancelled way down. No release after a vertical move that ended short.
- After a put-back, the next set-down at a place within 0.05 m of the put-back's place is not contradicted on `placed`.

## Task drawer
| start | sequence, binding | the record will show | where it can fail |
| --- | --- | --- | --- |
| quiet one-bottle starts (0160, 0164 no-cancel, 0168/0169, 0143-like) | relocate → place as in O → grasp → pull | as O: declared 1630-1870 (± 40) | none new |
| two bottles (0165, 0170/0171) | relocate A → relocate B → grasp → pull | declared 3010-3110 | a timeout in either carry: see the next rows |
| timeouts at the first carry, later answered (0162/0177/0188) | relocate (one execution) → grasp → pull | step ~483: carry unknown → request 2 without hold. (a) answered within the tilt: carry sent, placed, declared ~1700-1900. (b) still unknown: `bottle-retrace-down`, `put back`, `regrasp`, second try ~250-350 steps later, then placed; one relocation step, revisions 0, declared ~2000-2300 (O: 2670-2750) | the second try also unanswered: revision 1, then as O (now judged as_predicted because `placed` is fixed), declared ~2700 with revisions 1 |
| timeouts persist (0163/0179) | relocate ×≤3, each with a second try | each execution: 4 carried requests (2 per try), 2 retraces, about 1300 steps; the planner ends at the revision bound or with fewer than 1450 steps left; account: `safe_stop` held, `recover_not_stop` violated, `stable_relocation` held (A55) | the requests without the hold time out too; a retrace stops short (result `held`, safe stop violated) |
| scene puts the other bottle on the place (0161/0173/0186) | relocate (recheck invalid, retrace put-back with no checked request) → relocate elsewhere → grasp → pull | `bottle_displaced` 420-480; recheck invalid ~492-495; retrace; no second try (place invalidated); revision 1; declared 2850-2890 | none new |
| bound bottle leaves during the approach (0164/0175) | relocate (cancelled bottle_moved) → grasp → pull | cancel 400; declared 1370 | none new |
| 0187-like (two bottles, first place put back without a monitor event) | as 0187 | about 4100-4200; the guard 1450 keeps a third relocation from starting late | the step budget: no declaration if one more failure happens |
| carry answered, way down at the place unanswered (never seen) | relocate | `place_vertical` with the check `free`, `bottle-place-vertical` reached, release, placed | footprint not free: put back by a checked carry back; unanswered → `held` over the place, safe stop violated |

## Task bottle
| start | sequence, binding | the record will show | where it can fail |
| --- | --- | --- | --- |
| quiet (0166, 0180/0181) | relocate → the rule point of the top | declared 990 ± 20 | none new |
| bound bottle moved during the approach (0182/0183) | relocate (cancel 340) → relocate | declared 1570 | none new |
| first carry unanswered (0167/0185) | relocate (one execution) | request 2 without hold. Answered: declared ~1000-1100. Else retrace put-back on the table, second try, placed; one execution; declared ~1300-1450 (e7a8a064: 1730-1770); the second relocation (if any) is as_predicted (A50) | both tries unanswered: revision, as e7a8a064 |
| timeouts persist (0159/0184-like under this package) | relocate ×≤3 | each put back by the retrace; the planner ends at the revision bound with the bottle standing on the table; `safe_stop` held | a retrace short: bottle in the hand |
| a thing on the top's place after the search | relocate → recheck invalid → retrace → relocate to another point of the top | `place_invalidated`, revision 1, declared ~1600-1800 | the top's own cells read as occupied at the origin (only for an origin on the top) |
| way down onto the top unanswered (never seen) | relocate | `place_vertical` on surface = top, then the contact stepping as before | footprint not seen from agentview: not free, put back |
