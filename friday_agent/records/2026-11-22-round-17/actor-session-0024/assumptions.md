# Assumptions of the hand-over (session 0022)

Read against the runs of my session-0021 hand-over (framework as it is now): drawer U 0241-0248, bottle 28be7aec 0249-0251.
Baselines from the same starts: drawer 0214/0238 (start of 0245), 0210/0227 (scenario of 0243), 0239 (start of 0246); bottle 0216/0217/0240.
**verified** = a record shows it (task, episode, step, value). **hypothesis** = the records agree with it but none shows it. A1-A53 stand as before.

## Session-0021 predictions against the records
- **A54 (check_motion answers where the carried search timed out).** Confirmed in 4 runs, contradicted in 2.
  - **verified, answered and sent**: drawer 0247 (carry: plan `timeout` at 482, check validated, sent 165; place-high: plan `timeout`, check sent 48; declared 1670); drawer 0248 (place-high check sent 51, declared 1610); bottle 0250 (carry sent 176, place-high sent 22, declared 950); bottle 0251 (place-high sent 21, declared 970).
  - **verified, not answered**: drawer 0245 step 668 and 0246 step 774. The place-high plan `timeout` was followed by 2 checks `timeout`, then the back plan `timeout` and 2 checks `timeout`. Nothing was sent; the result was `held` and the program ended with 3822 / 3716 steps left.
- **A55 (the held bottle carried is not an obstacle of its own check).** Confirmed: no check in any record was refused `start_*`. The one refusal (drawer 0243 step 482) is `path_scene_collision` at fraction 0.836.
- **A56 (no unchecked way down after a refused check).** Kept as written, but contradicted as a rule for the origin. **verified**: drawer 0243.
  - Step 480: the monitor raised `bottle_displaced`. Step 482: the place recheck found [0.63, 0.23] invalid. The put-back's way down over the origin was refused by the search (`no_result` ×2), then by the check (`path_scene_collision`, first point 50 of 61). The retrace was withheld ("check_motion refused") and the result was `held`; the program ended at 482 with 4008 steps left.
  - Same scenario under 0020 (0210, 0227): the search was refused, the retrace went down with the footprint free, and the bottle was put back. A second relocation followed; declared 2890 / 2810.
- **A57 (the gate is named within 300 characters).** Confirmed for the gate, not for its numbers. **verified**: 0245/0246 "NOT SENT: the place's footprint is occupied on a fresh frame ()". The cell counts come after the cut and the `why` text of an occupied verdict is empty, so the record cannot show what stood there.
- **A58 (a put-back is a failed step the planner replans).**
  - **verified**: drawer 0244. The first relocation was put back (the way down at the origin was validated, 132 steps at 636); two relocations followed and the run was declared at 4170.
  - Contradicted in 0243 (`held`, see A56).
- **Expected outcomes, other rows: verified as predicted.** Drawer 0241 (1630), 0242 (3010), 0244 (4170), 0247, 0248; bottle 0249 (990) and 0251. Bottle 0250 was declared at 950, below the predicted 990-1050.

## A59. A carried request without an answer may be answered when asked again later in the same episode (NEW, hypothesis)
- **What is assumed.**
  - A `timeout` of a carried request belongs to that moment of the service, not to the move.
  - **verified**:
    - carried requests timed out 184 times in 41 runs; requests without `carried` timed out once (drawer 0178 step 2928);
    - in 0247/0248/0250/0251 the check of the same move was answered right after the plan timed out;
    - at step 668 of the same start the place-high plan was validated in 0241 and timed out in 0245, with identical actions before.
  - **Against it**: drawer 0163/0179, where every carried request of the episode timed out.
- **Where.** Package, execution: `carry_checked` → new `ask_again` → `hold_still`, `line_move` (one check per round).
- **What follows.** After a held move whose search and check both gave no answer, with nothing sent and no cancel, the straight way is checked again up to HELD_ROUNDS (3) times.
  - Each round is preceded by a hold: a servo to the measured joints, at most HOLD_STEPS (15) control steps, with no displacement.
  - A validated check is sent once, as before. A refusal or a cancel ends the rounds and follows the existing rules. If no round is answered, the rules that followed `unknown` before still apply (the last resort with the footprint, the put-back, `held`).
- **Revision (execution, shared).** As above. Every held move gets the rounds: the carry, place-high, the way back, and the way down at the origin.
- **Prediction.**
  - Right: a 0245/0246-like run has `motion_check` rows at later steps (668 + k·15 or so), each after a `move_to_joints` row of ≤ 15 steps. One of them is `validated` and sent, and the run is declared about 1600-1800 (0246-like: 3000-4200).
  - Wrong: all 3 rounds are `timeout` at both the place and the way back. Then it is `held` as in 0245, with at most 6 more timeouts and ≤ 90 more steps.

## A60. A refused check of the way down over the origin, failing only in its lower part, is the carried model at the bottle's own former place (NEW, hypothesis)
- **What is assumed.**
  - The planner's covering of the held cylinder ("spheres that reach a little beyond it") meets the surface or the fixture the bottle stood against. Nothing new stands there.
  - **verified**:
    - every carried way down over the drawer origin was refused, in 11 runs: 0128, 0150, 0151, 0156, 0161, 0172, 0173, 0186, 0210, 0226, 0227 (`no_result` / `plan_failed`), and 0243 (search, then check at fraction 0.836);
    - the unchecked retrace of the lift's own segment, with the origin's footprint not occupied, went down and released in 0210/0212/0225/0227 and bottle 0216/0237 (A46).
- **Where.** `unchecked_allowed(last, strict=False)`, read only by `retrace_down`; `free_move` keeps the check's fraction and kind in `STATE["last_move"]`.
- **What follows.** After a check refused with `path_scene_collision` whose first point that is not free lies at fraction ≥ 0.5 of the way down, the retrace over the origin is allowed under its existing gates:
  - the hand within 0.02 m of the vertical;
  - the origin's footprint not occupied on a fresh frame;
  - the hand opens only when it came down to within 0.02 m of the grasp height.
- **Revision (execution, shared).**
  - Still no retrace after a monitor cancel, a sent way that ended short, a refusal at fraction < 0.5 or of another kind, or at a place (strict).
  - `place_descend` is unchanged: it never follows a refusal.
- **Prediction.**
  - Right: a 0243-like run shows `bottle-retrace-down`, `bottle-place`, release, `relocate_bottle failed` (put back), then a relocation elsewhere and the drawer's skills; declared 2800-2900 (0210: 2890).
  - Wrong: the retrace stops short (contact) and the result is `held`, or the footprint is occupied.

## A61. The footprint verdict at a place must carry its numbers (NEW)
- **What is assumed.** Of the 7 drawer runs that reached the footprint gate at a place, 2 were free (0214, 0223: 16 seen) and 5 were not (0231/0238/0239 cut; 0245/0246 occupied).
  - What made them occupied is **not decided** by the records. Candidates:
    - a thing at the place: but no `bottle_displaced` in 0245/0246, and no scene change at the last observation;
    - the held bottle lower in the hand than the declared cylinder;
    - depth points at the edge of the held bottle.
  - Bottle 0217/0235/0240 were free.
- **Where.** `footprint_check` (adds `tops`: height above the surface and distance from the centre of the occupied cells, at most 4); `place_descend` `why_not`; `held_account` (descents first).
- **Revision.** Diagnostics only; the thresholds are unchanged. A threshold changed without the numbers could turn a real obstacle into "free".
- **Prediction.** Right: a run with an occupied footprint names, within the first 300 characters of `stable_relocation`, the count seen/occupied and the heights. Wrong: they are cut again.

## A62. The hold moves nothing (NEW, hypothesis)
- **What is assumed.** `move_to_joints` to the joint positions just measured sends at most HOLD_STEPS steps and moves neither the hand nor the bottle. No inverse kinematics is involved, so the elbow cannot swing.
- **Where.** `hold_still`.
- **Prediction.** Right: the hand moves ≤ 0.005 m during a hold (the `hold` entries' `moved`). Wrong: a larger displacement, in which case the rounds should be removed.

## A63. What is shared and what belongs to one task (unchanged)
- **What is assumed.**
  - Both tasks relocate a standing bottle with the same entry `relocate_bottle` and the same code. This is **verified**: the declared runs 0241-0251 used it in both tasks.
  - The tasks differ only by their own `observe`, goal, place region, handle skills and monitor.
- **Revision.** None: the new rounds and the retrace rule are in the shared execution, so both tasks get them.
- **Prediction.** Right: a bottle-task run with all carried requests unanswered shows the same rounds as the drawer. Wrong: the rounds appear in one task only.
