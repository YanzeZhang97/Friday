# Assumptions of the hand-over (session 0021)

Read against the runs of my session-0020 hand-over:
- drawer S: 0208-0214 and the odd 0219-0231, under the earlier framework;
- drawer T: 0238 and 0239, under the framework as it is now;
- bottle 290b742b: 0215-0217, 0233, 0235, 0237; bottle b66bdfad: 0240.

The session-0019 runs from the same starts (drawer, the even 0218-0230; bottle 0232, 0234, 0236) are the baseline.
**verified** = a record shows it (task, episode, step, value). **hypothesis** = the records agree with it but none shows it.
A1-A49 stand as before.

## Session-0020 predictions against the records
- **A50 (descent at the place after no answer). Confirmed where it was sent; the cause is not decided where it was not.**
  - **verified, sent**:
    - drawer 0214: steps 668-699 (31 steps, footprint free, seen 16), declared 1590;
    - drawer 0223: steps 676-706 (30 steps), declared 1690. Its pair 0222 (0019) ended `held` at 676;
    - bottle 0217, 0235, 0240: at 650 (13 steps, seen 16), declared 970. Pair 0234 (0019) ended `held` at 650.
  - **verified, not sent**:
    - drawer 0231 at 676, 0238 at 668, 0239 at 774;
    - in each: place-high ×2 and back ×2, all `unknown`/`timeout`; no `bottle-place-descent`; result `held`; program end with 3814 / 3822 / 3716 steps left;
    - the account's text is cut at "de..." in the digest, so the record does not say which gate stopped it.
  - **Decided by the record for 0231/0238/0239**:
    - the carry was executed and completed (198 / 186 / 270 steps);
    - the validation at step 0 validated the descent;
    - no request was refused, and the monitor made no request (so no cancel);
    - so the gates on the last move's status, the validation and the cancel passed;
    - the carry ended `reached` within 0.015 m, inside the 0.02 m gate.
  - **hypothesis**: the gate that stopped it is the fresh-frame footprint check (`occupied`, or `unknown` with fewer than 3 cells). It is the only gate that reads the frame. 0223 started from the same start as 0231, with the same place (0.63, 0.26), and was free with 16 cells seen.
- **A51 (`placed` only for set-downs). Confirmed.** **verified**:
  - drawer 0225: the second relocation `as_predicted`, revisions 1. Pair 0224 (0019): revisions 2;
  - drawer 0210/0212/0227: second `as_predicted`;
  - bottle 0216 and 0237: second `as_predicted`. Pair 0236 (0019): `placed` contradicted.
- **A53 (the footprint is visible from agentview under the held bottle).** Confirmed where it was sent (seen 16 in five runs). Open for 0231/0238/0239.
- **A45 (the re-request with `absent` is answered). Contradicted again.** **verified**: every `absent: 1` request after the carry timed out:
  - drawer 0214, 0223, 0231, 0238, 0239 (steps 668/676/774);
  - bottle 0217, 0235, 0240 (step 650).
  - Across all records, none of them was ever validated.
- **A52 (timeouts that persist from the carry on).** No run of my 0020 hand-over had them (no 0163/0179-like start). Open.
- **A46 (retrace of the lift for a put-back). Confirmed again.** **verified**:
  - drawer 0210, 0212, 0225, 0227;
  - bottle 0216 and 0237.
  - In 0210 and 0227 it followed a search refusal (`refused`, `no_result` / `plan_failed`), not a timeout. Put back, then the second relocation placed it.

## A54. A check of the straight way is answered where the search was not (NEW, hypothesis)
- **What is assumed.** `check_motion` (framework 0.23.0) answers `validated` or `refused` for the straight way of a held move, with the held bottle `carried`, at steps where `plan_motion` with the same carried bottle timed out. The straight way is given as pose targets at most 0.04 m apart. The check searches nothing.
- **Where.** Package, execution: `free_move(..., line=True)` → `line_move` → `motion_check`, `line_targets`. Only `carry_checked` passes `line=True`: the carry, `bottle-place-high` at a place or at the origin, `bottle-back`, and their `-after-cancel` requests.
- **What follows.**
  - In 0231/0238/0239-like runs the way down is sent on a path a check validated.
  - A refused check means a point of the straight way is not free: nothing is sent and the bottle goes back.
  - In 0163-like runs (every carried search timed out) the carry itself can go on a checked line.
- **Revision (execution, shared).**
  - Trigger: the search of a held move is `unknown`, or `refused` as a search failure (`no_result`/`plan_failed`, twice).
  - Then the straight way from where the hand is to the move's target is checked once. When the answer is `unknown`, it is asked once more.
  - The check is sent only when it is `validated` with line deviation ≤ 0.015 m and a turn of the hand ≤ 6°. It is sent once by `execute_trajectory`, followed by the same settle and tolerance as `free_move`.
  - A cancel discards the rest. `carry_checked` then looks and asks anew from where the hand is, as before.
  - Not asked any more: the second search with `absent` after an `unknown` (A45). It stays after a search refusal.
- **Prediction.**
  - Right:
    - a 0238-like run has a `motion_check` row `validated` at about 668, then an `execute_trajectory` with `checked_by check_motion` of 20-60 steps;
    - then `bottle-place`, release, grasp and pull; declared about 1550-1700 (0214: 1590);
    - 0231/0239-like runs likewise, about 1700 and 3000;
    - no `bottle-place-descent` row.
  - Wrong: the `motion_check` rows are `unknown` too (the A50 gates follow as before), or the check is `refused`, or it is `validated` with a deviation above the bounds.

## A55. The held bottle at the hand is carried, not an obstacle of the check (NEW, hypothesis)
- **What is assumed.** A check with `carried` = the held cylinder at the hand's present place is not refused because of that bottle's own points in the frame. `plan_motion` validated such carries at measured starts without `absent` (drawer 0238 step 482, 9.3 s).
- **Where.** `line_move`.
- **Revision.** The first check has no `absent`. A refusal of kind `start_*` is asked once more with the held cylinder, padded by 0.01 m, left out (`held_absent`).
- **Prediction.**
  - Right: the first check is `validated` or `refused` with a `path_*` kind.
  - Wrong: `start_scene_collision` both times. Then nothing is sent and the bottle stays as before.

## A56. No unchecked motion after a cancel, a refused check or a short end (NEW; an unnamed assumption of 0019/0020)
- **What was assumed.**
  - `retrace_down` sent the unchecked retrace over the origin after every way down that was not `reached`.
  - That included a way down a monitor had cancelled whose new request was then unanswered, and one that was sent and ended short.
  - No record shows either case. The user's rule: no fall-back to unchecked interpolation after a cancellation.
- **Where.** `unchecked_allowed` (new), read by `retrace_down` and `place_descend`.
- **Revision (execution, shared).** An unchecked way down is sent only when the checked way down was `unknown`, or (retrace only) refused as a search failure.
  - Never after any of these:
    - a monitor cancel in that way down;
    - a `short` end;
    - a refusal that names a collision or the goal;
    - a refused or line-deviating check.
  - `place_descend` keeps its stricter rule (only `unknown`, nothing refused) and is now the last resort: after the search and the check both gave no answer.
- **Prediction.**
  - Right: no `bottle-retrace-down` or `bottle-place-descent` row follows a cancelled action or a refused `motion_check` in the same set-down.
  - Wrong: such a row after either one.

## A57. The account names the gate that stopped a descent within its first 300 characters (NEW)
- **What is assumed.** The account's text is read where it is cut: at 300 characters in the digest, at 1200 in the record.
- **Where.** `held_account`, which both tasks' `conclude` reads.
- **Evidence of need.** drawer 0231/0238/0239: the reason was cut.
- **Revision.** The text starts with the check verdicts (`check_motion` of each way that needed one) and each descent's `why_not`, each at most 100 characters. Only then come the relocations that ended `held`.
- **Prediction.** Right: in any `held` run, the first 300 characters of `safe_stop` name the gate. Wrong: they do not.

## A58. A put-back on checked lines still ends as a failed step that the planner replans (unchanged rule, hypothesis for the new path)
- **What is assumed.** When the way down at the place is refused by the check, the bottle goes back by a checked `bottle-back` (search, then check) and is set down at the origin (search, then check, then the retrace rules). The step returns failed, and the next search offers another place.
- **Prediction.**
  - Right: `relocate_bottle failed` (put back), then `relocate_bottle as_predicted` at another place, then the task's skills; one revision more than a quiet run.
  - Wrong: `held` after a validated way back.
