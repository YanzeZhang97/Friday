# Revision (session 0021)

Evidence is named as task, episode, step, value. Every predicted effect is a **hypothesis** until a run shows it (assumptions.md A54-A58).

## Runs of my 0020 hand-over that did not meet what is required
- **drawer 0231 (S), 0238 (T), 0239 (T).**
  - **What was observed.** The carry was validated and executed: 0238 from 482 to 668 (186 steps), 0231 to 676 (198 steps), 0239 to 774 (270 steps).
    - At that step the checking planner was asked four times: `bottle-place-high` ×2 and `bottle-back` ×2. All four came back `unknown`/`timeout` (digest `motion.plans`).
    - The monitor checked 33 / 33 / 38 times (0231 / 0238 / 0239), raised no event and made no request.
  - **What the program did.** `place_descend` sent nothing, then `put_back` ended `held`. The skill returned failed `bottle_held`. Which gate of `place_descend` stopped it is not in the record (the account is cut at "de...").
    - Decided by the record: the carry was reached, the descent was validated at step 0, nothing was refused, and there was no cancel.
    - Left: the fresh-frame footprint check (**hypothesis**, assumptions A50).
  - **What the model did.** `relocate_candidates` offered nothing ("a bottle is still in the hand"); "no sequence"; program end with 3814 / 3822 / 3716 steps left.
  - **Not met.** The task was not completed, and the episode ended with the bottle in the hand:
    - the account says `safe_stop` violated, `stable_relocation` violated, `recover_not_stop` violated;
    - same start, other runs: 0223 (same start as 0231) was declared at 1690; 0214 (same start as 0238) at 1590.
  - **The assumption it rests on.** That a footprint visible in 5 runs is visible (and free) in every run (A53), and that an unchecked last resort is the only answer to a timeout (A54: `check_motion` was not available then).
- Every other run of the 0020 hand-over was declared:
  - drawer 0208-0214, 0219-0229 odd: 1590-4170;
  - bottle 0215-0217, 0233, 0235, 0237, 0240: 970-1730.
  - Their accounts show no requirement violated.

## Shared package
### Retained
- `relocate_bottle` approach, gates, lift, place recheck, set-down rules and release rules; `return_to_start`; `relocate_validate`; `relocate_candidates`, `place_pool`; all accounts but `held_account`. Evidence: the 18 declared runs above.
- `relocation_facts` restricted to set-downs (A51, confirmed: drawer 0225 revisions 1 against 0224 revisions 2; bottle 0237 against 0236).
- `footprint_check`, `validated_descent`: unchanged, read only by the last resort.

### Generalized
- **`free_move` (execution).** New argument `line`. With `line=True`:
  - after a search answered `unknown` (or `refused` `no_result`/`plan_failed` twice) with nothing sent, the straight way is checked by `check_motion` and sent only when validated (A54);
  - the second search with `absent` is not asked after an `unknown` for a held move. A45 was contradicted: `absent` requests were `timeout` in drawer 0214/0223/0231/0238/0239 and bottle 0217/0235/0240, and validated in no record.
  - `STATE["last_move"]` also has `line`, `line_refused`, `cancelled_any`, `checked_by`.
- **`carry_checked` (execution)** passes `line=True`. This covers the carry, both ways down (place and origin), the way back and every `-after-cancel` request. Evidence: drawer 0238 step 668 and others (above). For the carry over the origin: drawer 0212/0225 and bottle 0216/0237 (timeouts at about 483, then put back and a second relocation).
- **`place_descend` (execution)** now gates on `unchecked_allowed(last, strict=True)`:
  - it is the last resort after the search and the check both gave no answer;
  - otherwise unchanged (A50: verified in drawer 0214/0223 and bottle 0217/0235/0240).
- **`retrace_down` (execution)** gates on `unchecked_allowed(last, strict=False)`.
  - No retrace after a cancel, a short end or a refused check (A56). This was not shown by any record; it follows from the user's rule on cancellation.
  - A retrace after a search failure stays (drawer 0210 and 0227: `refused no_result/plan_failed`, retrace, put back, declared).
- **`held_account`**: the checks and each `NOT SENT: why` come first (A57; 0231/0238/0239 had the reason cut).
- **Entry `relocate_bottle`**: the `does` text and one progress check (`line`). Roles, parameters, conditions and effects are unchanged.

### Replaced
- Nothing was removed. The unchecked descent and the retrace were not replaced: they stay as last resorts behind a stricter gate.

### Added
- **`line_move`, `line_targets`, `motion_check` (execution, A54/A55).** The check of a proposed straight way: pose targets ≤ 0.04 m apart; the held cylinder carried, and absent only after a `start_*` refusal. The way is sent once only when validated with deviation ≤ 0.015 m and turn ≤ 6°. A cancel discards the rest.
- **`unchecked_allowed`** (A56).
- **`as_float`.**

## Task drawer: what belongs to this task alone
- Unchanged:
  - `program.py`: `observe`, the handle skills `grasp_handle`/`pull_drawer` (candidates, conditions, execution, checks), the `task_*` callbacks (the table outside the swept volume as the place region), and `conclude`. These are the drawer's handle and geometry, which the bottle task does not have;
  - `skill_model.json`, `monitor.py`, `monitor_spec.json`. The monitor raised no false event in the 15 S/T runs (`pull_stalled` only, as the end of the pull).
- The drawer takes the new checks through the shared skill, unchanged.

## Task bottle: what belongs to this task alone
- Unchanged:
  - `program.py`: `observe` (wine bottle, cabinet top, others), `goal_check`, the `task_*` callbacks (the cabinet top as the place region), `wb_finish` and `conclude`. The goal and the region are this task's;
  - `skill_model.json`, the monitor (declared at 970-1730 in 290b742b/b66bdfad).
- The bottle takes the new checks through the shared skill, unchanged: the raised set-down's `bottle-place-high` goes through `carry_checked`.

## Missing interface
- None for this revision. `check_motion` was the extension I named, and it is used here.
- One thing the record cannot show me: why a `plan_motion` request timed out, for example the time the service spent per request. The rows `provider_call` hold it, but the digest does not. That is a gap in the digest, not in the interface.
