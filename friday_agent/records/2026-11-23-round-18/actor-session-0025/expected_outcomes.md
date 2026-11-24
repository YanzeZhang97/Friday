# Expected outcomes (session 0023)

Every line is a **hypothesis**. Steps are control steps of the record. The baselines are the V/W runs (drawer) and f23853a9/e2b4d789 runs (bottle) from the same start.

## Who sends the control steps (`call_origin`)
- **Unchanged**:
  - the approach: `relocate_execute > relocate_bottle > approach_move > free_move > execute_trajectory`;
  - a held move answered by the carried search or check: `carry_checked > free_move [> line_move] > execute_trajectory`;
  - the handle skills: `grasp_execute`/`pull_execute > move`.
- **New, after unanswered carried requests**: `carry_checked > held_fallback_move > held_fallback > send_validated > execute_trajectory`.
  - The `motion_check` row before it has `carried` 0 and `absent` 1.
  - The `motion_execution` row says `checked_by check_motion`.
- **New skill**: `held_execute > carry_checked > …` (`held-up`, `held-carry`), then `held_execute > set_down_level > move` (`bottle-place`) and `release_and_clear > gripper_cmd`, then `held_execute > return_to_start > free_move`.

## Always
- No `move_to_joints` rows of 1-15 steps right after a carried timeout (the rounds are retired).
- A `<label>-arm` move is sent only after its frame verdict is `free`. After `occupied` or a refused arm check, no `bottle-place-descent` and no `bottle-retrace-down` follows.
- `place_held_bottle` is offered only while `bottle_in_hand` (drawer) or `held` (bottle) is true. It never runs first in a run where no relocation ended `held`.
- The hand opens only after an executed way down that came within 0.02 m of the grasp height (level), or after contact (raised). Unchanged.

## Task drawer
| start like | sequence, binding | the record will show | where it can fail |
| --- | --- | --- | --- |
| 0252/0258/0264/0268 (quiet) | relocate (0.47,-0.05)→(0.63,0.23) → grasp → pull | as before: declared 1610-1670; no `-arm` move | — |
| 0259/0270 (carried plan times out, the check answers) | the same | `line` sent (place-high 48-51 steps); declared about 1610-1670 | — |
| 0285/0286/0276/0256 (all carried requests unanswered at 663; a thing 0.04 m high within 0.055 m of the place) | relocate → (held over [0.63,0.23]) → place_held_bottle → grasp → pull | At 663: plan + 2 checks `timeout`, then `bottle-place-high-arm`: frame "occupied 19-20/15-16", kind `frame_occupied`; the result is `held` with `held_over_place`, no `bottle-back` request; relocate failed (revision 1). Then `place_held_bottle` at a pool place other than [0.63,0.23] (e.g. near (0.66,0.31) or a grid point), cost 600-750. `held-carry`: plan/check, else `-arm` corridor `free` and a `carried` 0 check validated, sent. Way down: the same chain with the footprint `free`. Then release, return, judged as_predicted. Grasp, pull, declared about 1700-2200 | The `carried` 0 checks are also `unknown`: `held-carry` ends unknown, `bottle_held`, the planner may try a second place (revision 2), then ends with the bottle in the hand at about 700-800 (no worse than 0285) |
| 0257/0278 (two bottles; the first held over [0.66,0.31]) | relocate A → (held) → place_held_bottle A → relocate B → grasp → pull | as the row above for A; then B as 0253/0266; declared about 3000-3500 | the 6-skill bound is not reached (5 skills); the 4500-step bound if B also fails |
| 0254/0272 (a thing at the place before the carry) | relocate (put back by the retrace, A60) → relocate elsewhere → grasp → pull | as before: check refused at 479 at fraction 0.9, retrace, open 549; declared about 2890 | — |
| 0253/0266 (two bottles, quiet) | relocate A → relocate B → grasp → pull | declared 2890-3010 | — |
| 0255/0274 (two bottles, one put back) | relocate ×3 → grasp → pull | declared 4110-4170 | the 4500-step bound |
| a thing moves while the carried bottle passes 0.10-0.20 m from it | as the start | the change is told `scene`, and `no_unintended_effect` stays held | a thing knocked at 0.10-0.20 m would now be missed (then A67 is wrong) |
| the frame shows the held bottle's corridor unseen (behind the cabinet) | relocate | `-arm` kind `frame_unknown`, nothing sent, `held` | a stop with the bottle in the hand |

## Task bottle
| start like | sequence, binding | the record will show | where it can fail |
| --- | --- | --- | --- |
| 0260/0280/0287 (quiet) | relocate → the cabinet top | declared about 990 | — |
| 0262/0282 (place-high plan times out, the check answers) | the same | `line` sent 21-22 steps; declared about 970 | — |
| 0261/0284 (carry plan times out) | the same | carry and place-high by `check_motion`; declared about 950 | — |
| all carried requests unanswered at the top (0207/0234-like) | relocate | `bottle-place-high-arm` with the footprint on the top (surface 0.2155), a `carried` 0 check; if validated, then contact stepping, release, declared about 1000-1100. Else the unchecked descent (A50) or the put-back as before | all unanswered and the put-back unanswered: `held`, then `place_held_bottle` to the top; it fails the same way, so the run ends held |
| bound bottle moved during the approach (0182/0183-like) | relocate (cancelled) → relocate at the new spot | declared about 1570 | — |
