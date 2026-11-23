# Revision (session 0022)

Evidence is named as task, episode, step, value. Every predicted effect is a **hypothesis** until a run shows it (assumptions.md A59-A62).

## Runs of my 0021 hand-over that did not meet what is required
All three ended with the bottle in the hand and the task not completed. Each account said `stable_relocation`, `recover_not_stop` and `safe_stop` violated, and `grasp_valid_at_close`, `interruptions_verified` and `no_unintended_effect` held. In each, the monitor raised no request.

- **Drawer 0243** (the start of 0210/0227; a thing came to the place before the carry).
  - **Observed.**
    - Step 480: the monitor raised `bottle_displaced` (event only).
    - Step 482: after the lift, the program's carry-start look and a fresh frame judged the place [0.63, 0.23] invalid (`place_invalidated`). This is the A38 recheck, as designed.
    - The put-back's way down over the origin: search `refused no_result` ×2, then `check_motion` `refused path_scene_collision`, first point 50 of 61 (fraction 0.836).
  - **Program.** `unchecked_allowed` withheld the retrace ("check_motion refused") and the result was `held`.
  - **Model.** "a bottle is still in the hand": no relocation offered, no sequence; program end with 4008 steps left.
  - **Rests on.** A56: a refused check forbids the retrace. That made the record's working recovery impossible: 0210 and 0227, under 0020, retraced and put back, then completed (declared 2890 / 2810).
- **Drawer 0245** (the start of 0214/0238) and **0246** (the start of 0239).
  - **Observed.** The carry was validated and executed (0245: 482-668; 0246: 504-774, 270 steps). At 668 / 774 the program made six requests and all six were `unknown timeout`, carried:
    - place-high: the search, then 2 checks;
    - back: the search, then 2 checks.
  - **Program.** The last resort's footprint read "occupied" with no numbers ("NOT SENT: the place's footprint is occupied on a fresh frame ()"), so nothing was sent and the result was `held`.
  - **Model.** As in 0243; program end with 3822 / 3716 steps left. The monitor checked 33 / 38 times with no event.
  - **Rests on.** A54 (a check answers where the search did not), contradicted here, and the unnamed assumption that one round of requests is all an episode gets.
  - **Not decided by the record.** What was occupied (A61): no `bottle_displaced`, and no scene change at the last observation.
- **Every other run was declared**: drawer 0241 (1630), 0242 (3010), 0244 (4170), 0247 (1670), 0248 (1610); bottle 0249 (990), 0250 (950), 0251 (970).
  - No account showed a requirement violated.
  - Drawer 0244's first relocation was put back (A58) and counted as a failed step. That was a controlled set-down at the origin, not an object effect.

## Shared package
### Retained
- `relocate_bottle` (approach, gates, close rules, lift, recheck, set-downs, release rules), `relocate_validate`, `relocate_candidates`, `place_pool`, `return_to_start`, `free_move`, `place_descend`, `retrace_down` gates other than below, all accounts but `held_account`.
  - Evidence: the 8 declared runs above.
- `line_move` and `motion_check` as sent (A54).
  - Confirmed: drawer 0247 (carry 165 steps, place-high 48), drawer 0248 (51), bottle 0250 (176, 22), bottle 0251 (21).
- The entry `relocate_bottle`: roles, parameters, conditions, effects and cost unchanged. One progress watch was added (below).

### Generalized
- **`carry_checked` (execution)** now also asks again (A59): after a move ended `unknown` with nothing sent, it calls `ask_again`.
  - Evidence: drawer 0245 step 668 and 0246 step 774 (6/6 `timeout`).
  - Basis: carried requests timed out 184× in 41 runs, uncarried 1× (0178 step 2928); 0247/0248/0250/0251 were answered right after a timeout.
  - Predicted: `move_to_joints` rows of ≤ 15 steps and up to 3 more `motion_check` rows per move.
- **`line_move` (execution)**: new argument `unknown_asks`; the default behaves as before (2 unanswered checks end it). A round asks 1.
- **`unchecked_allowed` (execution, A60)**, non-strict only (the retrace over the origin): allowed after a check refused `path_scene_*` from fraction ≥ 0.5 on, with nothing sent and no cancel.
  - Evidence: 0243 (0.836, `held`) against 0210/0227 (retrace, declared); every carried way down over the drawer origin was refused in 11 runs (0128 … 0243).
  - Still forbidden: after a cancel, a short end, a refusal below 0.5 or of another kind, and the strict case (descent at a place).
- **`free_move`** keeps `line_kind` and `line_at_fraction` in `STATE["last_move"]`.
- **`footprint_check`** adds `tops` and `cells_total`; `place_descend` and `retrace_down` give the numbers in `why_not` (A61, 0245/0246).
- **`held_account`**: the descents with their footprint numbers come first, then the checks with their rounds (A61).
- **Entry `relocate_bottle`**: one progress watch "session 0022", and the A56 watch's wording now says the place, not the origin, never follows a refused check.

### Replaced
- Nothing was removed. The A56 rule "a refused check forbids the retrace" was written again as above. It could not stay because 0243 shows it turning a recovery the records show working (0210/0227) into a bottle left in the hand.

### Added
- **`ask_again`, `hold_still` (execution, A59/A62)**: rounds of a hold (a servo to the measured joints, no IK, ≤ 15 steps, its displacement recorded) and one check of the straight way. A validated check is sent once by `execute_trajectory`; a refusal or a cancel ends the rounds. Constants `HELD_ROUNDS` 3, `HOLD_STEPS` 15, `HOLD_TOL` 0.001.
- **`line_at_fraction`**, **`footprint_brief`**, `RETRACE_REFUSAL_FRACTION` 0.5, `FOOT_TOPS_MAX` 4.

## Task drawer: what belongs to this task alone
- Unchanged, as handed over in 0021:
  - `program.py`: `observe`, the handle skills `grasp_handle`/`pull_drawer`, the `task_*` callbacks (the table outside the drawer's swept volume as the place region), and `conclude`;
  - `skill_model.json`, `monitor.py`, `monitor_spec.json`.
- They are the drawer's handle, goal and geometry. The monitor raised no unjustified event in 0241-0248: `pull_stalled` at the end of each pull; `bottle_displaced` in 0243 was a real displacement.
- The new behaviour comes through the shared skill.

## Task bottle: what belongs to this task alone
- Unchanged: `program.py` (`observe` of the wine bottle, the cabinet top and others; `goal_check`; the `task_*` callbacks with the cabinet top as the place region; `wb_finish`; `conclude`), `skill_model.json`, monitor. They were declared at 950-990 in 0249-0251.
- The new behaviour comes through the shared skill: the raised set-down's `bottle-place-high` and the way back go through `carry_checked`.

## Missing interface
- **What cannot be done.** A `check_motion` (or `plan_motion`) refusal does not say *what* met the scene at its first point that is not free: the carried thing or a link of the arm, and at which scene point. So I cannot tell "the covering of the held bottle touches the surface it stood on" (0243) from "a thing stands in the way". A60 uses the fraction along the way as a stand-in.
- **The smallest general extension.** In a refusal's diagnostics, the body that collides first (`carried[i]` or a link name) and the base-frame position of the nearest scene point.
- A gap in the digest, not the interface: the time a timed-out request took (rows `provider_call`) is not in the digest, so I cannot tell a slow service from a slow request.
