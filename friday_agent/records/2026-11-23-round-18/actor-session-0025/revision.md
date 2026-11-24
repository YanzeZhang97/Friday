# Revision (session 0023)

Evidence is named as task, episode, step, value. Every predicted effect is a **hypothesis** until a run shows it (assumptions.md A64-A69).

## Runs of my 0022 hand-over that did not meet what is required
Six drawer runs ended with the bottle in the hand and the task not completed: 0256, 0257, 0276, 0278, 0285 and 0286.
- Each account said `stable_relocation`, `recover_not_stop` and `safe_stop` were violated.
- In each, the monitor raised no request (33-38 checks, no event).

**0285** (the same pattern holds in the others).
- **Observed.**
  - At step 0 the validation was answered: approach, carry and descent validated for the place [0.63, 0.23].
  - Step 479: the carry plan was validated. Steps 479-663: the carry was sent (184 steps).
  - Step 663: the place-high plan was `unknown timeout`, then 2 carried checks `timeout`.
  - Steps 675-677: 3 rounds (`move_to_joints` of 12, 1 and 1 steps), each check `timeout`.
  - Step 677: the back plan was `timeout`, then 2 checks; steps 678-680: 3 rounds, each check `timeout`.
  - So 10/10 carried checks and 2/2 carried plans went unanswered.
  - Last resort: the footprint at the place was "occupied 19/15 seen, tops [[0.04, 0.053] x3, [0.04, 0.05]], crop top 0.1235": cells 0.04 m above the surface, 0.047-0.054 m from the centre.
- **Program.** `place_descend` withheld the descent because the footprint was occupied, which was right: a thing stood within 0.055 m. The way back got no answer, so the result was `held`.
- **Model.** `relocate_candidates` said "a bottle is still in the hand: no relocation is offered", and no other skill acts on a held bottle. The planner ended at 680 with 3810 steps left.
- **Account.**
  - It also told `no_unintended_effect` violated: "moved [0.5675, 0.3389]->[0.7794, 0.1658] by robot (hand 0.1266 m)".
  - The thing moved 0.27 m while the carried bottle passed 0.127 m from it. That attribution rests on the held-bottle clause of `attribute_move`, an assumption I had not named (A67).
- **Rests on.**
  - A59: asking again later is answered. Contradicted: the "later" was 1-17 steps.
  - The unnamed assumption that a bottle left in the hand ends what the model can do (A65).
  - The choice to carry the bottle back to the origin after the place failed (A66).

**Other runs.**
- 0256, 0276, 0286 ([0.63, 0.23]): the same numbers ("20/16").
- 0257, 0278: a second bottle in the volume; place [0.66, 0.31], "17/16, tops 0.04 at 0.047-0.054".
- Under 0020 the same starts failed the same way (0275, 0277), and so did the 0021 runs (0245/0246).

**Not decided by the records.**
- Whether the thing (top 0.04 m, as the 38-40 mm ring of frame 0123 step 0) came before or during the carry. The carry-start recheck looks within 0.035 m only.
- Why every carried request of these runs was unanswered while uncarried plans of the same runs were validated.

**Every other run of 0022 was declared.**
- Drawer: 0252 (1630), 0253 (3010), 0254 (2890), 0255 (4170), 0258 (1670), 0259 (1610), 0264 (1610), 0266 (2890), 0268 (1630), 0270 (1670), 0272 (2890), 0274 (4110).
- Bottle: 0260 (990), 0261 (950), 0262 (970), 0280 (990), 0282 (970), 0284 (950), 0287 (990).
- No account showed a requirement violated.
- 0254/0272 confirmed A60: at 479 the check was refused at fraction 0.9, then the retrace and put back (opened 549), a second relocation, and the run was declared.

## Shared package
### Retained
- **Entry `relocate_bottle`**: roles, parameters, conditions, effects and cost are unchanged; one watch was added and its `does` was extended.
  - Evidence: the 19 declared runs above.
- **The set-down code is unchanged**: `relocate_validate`, `place_pool`, `place_recheck`, `set_down_level`, `set_down_raised`, `release_and_clear`, `put_back`, `retrace_down`, `place_descend`, `footprint_check`, `line_move`, `motion_check`, `free_move`, `unchecked_allowed`, `return_to_start`.
  - Evidence: A60 (0254/0272), A61 (the numbers above), the declared runs.

### Generalized
- **`carry_checked` (execution)**: a new argument `surface`. After a carried search and carried checks with no answer, it now calls `held_fallback_move` (A64).
  - Evidence: 0285 steps 663-680 (12 unanswered carried requests).
- **`set_down_raised` (execution)**: passes the place's surface to `carry_checked`. Nothing else changed.
- **`relocate_bottle` (execution, A66)**: on the same surface, a set-down at the place that cannot be made ends `held` over the place (`held_over_place`, `STATE["held_failed_places"]`). It no longer carries the bottle back.
  - Evidence: 0256-0286, where the way back was unanswered in all six runs.
- **`relocate_execute`**: says when the bottle is held over the place.
- **`relocate_candidates` (model)**: the in-hand guard is lifted where the facts say the hand is free (predicted by `place_held_bottle`). This allows `place_held_bottle -> relocate_bottle(B)` (0257/0278: a second bottle).
- **`place_frame`**: `b["held_at"]` leaves the held bottle's cells (within 0.08 m) out.
- **`attribute_move` (account, A67)**: the held-bottle clause needs the path within 0.10 m. Evidence: 0285 (0.1266 m, told "robot").
- **`held_account`**: held relocations come first, each with whether `place_held_bottle` set it down later, then the arm checks with their frame verdicts.

### Replaced
- **The rounds of A59** (`ask_again`/`hold_still`) are no longer called (A68).
  - Why they could not stay: 0 of 30 rounds were answered in 0256-0286. Each cost wall clock (unknown how much: the digest does not give the time of a timed-out request), and the "later" they bought was 1-17 control steps.

### Added
- **Entry `place_held_bottle` (model, A65).** New functions: `held_candidates`, `held_in_hand`, `held_place_observed`, `held_reachable`, `held_predict`, `held_execute`, `held_bottle_now`, `held_margin`, `facts_say_released`, `facts_say_in_hand`, `rounded_list`.
  - Evidence of need: 0285 `revision_request` "no relocation is offered", 3810 steps left.
  - Predicted: after `relocate_bottle failed (held)`, `place_held_bottle` is chosen and executed.
- **`held_fallback`, `held_fallback_move`, `held_corridor`, `send_validated` (execution, A64).**
  - The frame's verdict on the bottle's way: footprint for a way down, corridor across.
  - Then `check_motion` of the arm with the held bottle `absent`, sent once.
  - Constants: `HELD_CLEAR` 0.02, `CORRIDOR_PAD` 0.02, `CORRIDOR_SEEN_MIN` 0.5, `VERTICAL_XY` 0.02, `HELD_EXCL` 0.08, `CARRY_CONTACT_R` 0.10, `HELD_COST_BASE` 600, `HELD_MIN_STEPS` 500.

## Task drawer: what belongs to this task alone
- **`skill_model.json`**: takes `place_held_bottle` with `needed_by` `set_down` → `grasp_handle.hand_free`, `relocate_bottle.place_observed`.
  - Reason: only the drawer's handle needs an empty hand.
- **`task_predict`**: with the binding's `in_hand`, the volume is predicted as it is. Reason: the swept volume is this task's fact, and a bottle in the hand is already out of it.
- **`conclude`**: a held relocation that a later `place_held_bottle` set down counts as handled.
- **Unchanged**: `observe`, the handle skills, the monitor and `monitor_spec.json`.
  - The monitor raised no unjustified event in 0252-0286 (`pull_stalled` at each pull's end; `bottle_displaced` in 0254/0271/0272 at a real displacement).

## Task bottle: what belongs to this task alone
- **`skill_model.json`**: takes `place_held_bottle` with `needed_by` `set_down` → `goal`.
- **Unchanged**: `task_predict` (the top and an empty gripper are predicted for any set-down), program, monitor.
  - Evidence: 0260-0287 were declared at 950-990.
  - Its raised set-down still puts the bottle back at the origin when the top fails. Reason: the origin is a table spot outside the goal, and the records show that route working (0216/0237).

## Missing interface
- **What cannot be done.**
  - A timed-out request does not say how long it waited. The digest has no `provider_call` time.
  - A refusal or a timeout does not say which body (the carried thing or a link) it concerns.
  - So I cannot tell a slow carried model from a slow service, and I cannot schedule a later ask by wall clock (a program has no clock).
- **The smallest general extension.**
  - In `diagnostics["motion"]` of an `unknown` answer, the seconds waited.
  - In a refusal, the colliding body and the base-frame point.
