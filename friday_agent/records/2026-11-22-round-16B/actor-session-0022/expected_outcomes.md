# Expected outcomes (session 0020)

Every line is a **hypothesis**. Steps are control steps of the record; baselines are the O/P/Q/R runs of the same starts.

## Who sends the control steps (`call_origin`)
- As in 0019: the approach goes `relocate_execute > relocate_bottle > approach_move > free_move > execute_trajectory`; the carry and place-high go `carry_checked > free_move`; the return goes `return_to_start > free_move` (`home-checked`); the retrace goes `put_back > retrace_down > set_down_level > move`. The drawer's handle skills go `grasp_execute`/`pull_execute > move`.
- New, only after an unanswered `bottle-place-high`:
  - drawer: `relocate_bottle > set_down_level > place_descend > move` (label `bottle-place-descent`), then `bottle-place`, `bottle-release`, `bottle-clear`;
  - bottle: `relocate_bottle > set_down_raised > place_descend > move`, then `bottle-place-down-k`, `bottle-place-ease`, `bottle-release`.

## Always
- A `bottle-place-descent` row only after `motion_plan` rows with `status unknown` (none `refused`) for the place-high, and never after a cancel of it. The record's `place_descent.check.verdict` is `free` whenever `sent` > 0.
- No hand opening after a `bottle-place-descent` that did not reach its target (`place_descent.reached` false → put-back or `held`).
- `placed` never lists the same thing twice; a put-back's place is never in it.
- Every account has `safe_stop`, and `held_account`'s text has "descents at the place".

## Task drawer
| start | sequence, binding | the record will show | where it can fail |
| --- | --- | --- | --- |
| quiet one-bottle (0160, 0169/0197, 0198-like) | relocate → place as in O/Q → grasp → pull | as before: declared 1610-1690 (± 40) | — |
| timeouts after the carry (0203-like) | relocate to (0.63, 0.23) | at about 668: place-high ×2 `timeout`, `place_descent` sent (footprint free, seen ≥ 3), `placed`; then grasp → pull; declared about 1650-1700 | footprint `unknown` (seen < 3): no descent, back ×2 timeout, `held`, program end at about 670 as in 0203 |
| timeouts at the carry over the origin, clearing (0162/0177/0188/0202-like) | relocate (retrace put back) → relocate → grasp → pull | as before, but the second relocation is `as_predicted` (`placed` confirmed): revisions 1 where they were 2; declared 2690-2790 | — |
| timeouts persisting (0163/0179-like) | relocate ×3 (retrace put backs) | the revision bound at about 2980; bottle at its origin; account `safe_stop` held, `recover_not_stop` violated, `stable_relocation` held (was unknown) | a timeout after a carry that was answered: `place_descend` as above |
| scene puts the other bottle on the place (0161/0173/0186/0200-like) | relocate (recheck invalid, put back) → relocate → grasp → pull | `bottle_displaced` 420/480, declared 2850-2890 | — |
| bound bottle leaves during the approach (0164/0175-like) | relocate (cancelled) → grasp → pull | cancel 400; declared 1370 | — |
| two bottles (0165, 0170/0171, 0199-like; 0187/0201) | relocate A → relocate B → grasp → pull | declared 2970-3110; 0187/0201-like at about 4170 | 4500-step bound in a 0201-like run with one more put-back |
| a thing comes to stand on the place during the carry, then no answer | relocate | `place_descent` not sent (footprint `occupied`), checked back carry; `held` if that is unanswered too | the bottle stays in the hand (safe stop violated) |
| no bottle in the volume (0046-like) | grasp → pull | about 610 | — |

## Task bottle
| start | sequence, binding | the record will show | where it can fail |
| --- | --- | --- | --- |
| quiet (0166/0181/0205-like) | relocate → the top's rule point (0.3728, -0.2622) or (0.3692, -0.2508) | declared 990 | — |
| timeouts after the carry (0207-like) | relocate to (0.3728, -0.2622) | at about 650: place-high ×2 `timeout`, `place_descent` 0.03 m (footprint free on the top, surface 0.2155), contact stepping, release; declared about 1000-1050 | the crop window is 0.02 m (0.2455-0.2655): seen < 3 → no descent, `held` as in 0207 |
| timeouts at the carry over the origin (0185/0204/0206-like) | relocate (retrace put back) → relocate | declared 1730; 0206/0167-like now `as_predicted` (`placed` confirmed) | — |
| bound bottle moved during the approach (0182/0183-like) | relocate (cancelled 340) → relocate at the new spot | declared 1570 | — |
| a thing put on the place after the search | relocate → recheck invalid → put back → relocate elsewhere on the top | `place_invalidated`, one revision; declared about 1700-2000 | — |
