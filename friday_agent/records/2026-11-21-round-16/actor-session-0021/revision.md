# Revision (session 0021)

Evidence: the runs of my session-0020 hand-over, drawer 0189-0194 (bundle Q) and bottle 0195/0196 (17bc08ae), read against `previous/expected_outcomes.md`. Assumptions: `assumptions.md` (A56-A60).

## Diagnosis: the runs against the predictions and the requirements
| run | start like | predicted | the record shows (**verified**) | concerns |
| --- | --- | --- | --- | --- |
| drawer 0189 | 0168/0169 | declared 1630-1870 | declared 1630; carry validated at step 482 (9.3 s) | as predicted |
| drawer 0190 | 0170/0171 | declared 3010-3110 | declared 3010 | as predicted |
| drawer 0191 | 0173/0186 | recheck invalid, retrace, revision 1, declared 2850-2890 | `bottle_displaced` 480; recheck invalid; retrace reached in one try (step 523, 41 steps); revision 1; declared 2890 | as predicted |
| drawer 0192 | 0187 | about 4100-4200 | see below: a bottle lost and lying, no declaration | how a skill was executed (A53); requirements not met |
| drawer 0193 | 0162/0188 | carry unknown, then the second try; declared about 2000-2300 | carry `unknown` at 482 (both requests, the second without the hold); retrace; second try; carry `unknown` again at 848 (both); failed at 1443; revision; carry validated at 2001; declared 3170 | how a skill was executed (A51, A52) |
| drawer 0194 | 0175 | cancel 400, declared 1370 | `bottle_left_open_hand` 400, cancel, `bottle_moved`; declared 1370 | as predicted |
| bottle 0195 | 0181 | declared 990 ± 20 | declared 990 | as predicted |
| bottle 0196 | 0185 | about 1300-1450 | carry `unknown` at 447 and 762 (2 requests each); two retraces; failed at 1161; revision; carry validated at 1524; declared 2070 | A51, A52 |

**Drawer 0192, against the requirements.** Object protection, recovery after a refusal, and safe stop were not met.
- **verified**, from the digest:
  - Step 0: the validation passed (approach, carry and descent).
  - Steps 361-504: the approach, the close, then lift 1 (433) and lift 2 (504, 71 steps).
  - Step 514: the program's place recheck judged the place invalid: 8 cells at [0.66, 0.31], with no monitor event.
  - `put_back`, as written in session 0020 (A53), sent the unchecked retrace first. No `motion_plan` row exists after step 0.
  - The retrace's first try ended `failed` after 129 steps (step 633). The second try (680, 47 steps) was sent anyway.
  - Step 700: the monitor's `carried_bottle_lost` (gripper < 0.04; event only, by its design).
  - The program then sent `bottle-place` (803, failed, 123 steps) and `bottle-place-2`. The monitor cancelled it at 860 for `bottle_lying`.
  - The relocation ended `held`. The planner found no sequence and stopped with 3630 steps left.
  - The account says no_unintended_effect, stable_relocation, recover_not_stop and safe_stop were violated.
- **Which assumption it rests on.** A53 (an unchecked way down over the origin is safe when the footprint is free) was named. Not named: that the retrace's path stays on the vertical, and that a stalled downward move may be sent again.
- **Not decided by the records.** Which bottle lay (A59), and whether the stall was a contact with the second bottle (0.095 m away) or with the table.

**Drawer 0193 and bottle 0196.** These were completed, but later than the same starts without the second try. No requirement was violated: the accounts held, and the declarations were right.

## Shared package
### Retained
- Every function and entry not listed below, unchanged:
  - the gate before the close (A17/A25; 0189-0196: "closes at an invalid target: 0");
  - the place recheck (A38; verified 0191 and 0192 step 514);
  - `relocation_facts` (A50; verified 0193 step 2606, 0196 step 2070);
  - `free_move`'s second request without the hold (A51). Kept, although 4/4 such requests timed out (0193 482/848, 0196 447/762). It costs wall-clock time only.
- `origin_free`: unchanged (A46); its footprint rule stood in every run.
- `vertical_descent` (A54): unchanged, not exercised.
- `regrasp_reason`: unchanged, but not called while `REGRASP_MAX` is 0.

### Generalized
- `retrace_down` (**execution**, A56). It now requires the checked way down to be `unknown` or refused with `no_result`/`plan_failed`; it never runs after a cancel, a stop short, or a refusal that names a collision. With the arm where `bottle-lift2` left it (joints within 0.03 rad), it sends the lift's own joint path. Otherwise the pose retrace runs only when no other standing bottle is within 0.12 m. Evidence: drawer 0192 steps 514-860 (the other bottle at 0.095 m), 0187 step 504.
- `set_down_level` (**execution**, A56/A58). Two new arguments, `joints` and `corridor`. The pose retrace has 1 try (was 2). After `bottle-place` and `bottle-place-2`, an empty reading ends with `lost` (`set_down_lost`). Evidence: 0192 step 633 (129-step stall) → 680 (resent) → 700 (empty) → 803/860 (pressed again).
- `relocate_bottle` (**execution**, A56). It records `STATE["lift_joints"]`: the joints and pose after lift 1, and the joints after lift 2. Nothing else changes.

### Replaced
- `put_back` (**execution**, A56). The session-0020 branch "retrace first over the origin" is removed, and the checked way down is asked first everywhere. Why it could not stay: 0192 (above). The checked way down validated over the same origin beside the same bottle in 0187 (step 504).
- `REGRASP_MAX` 1 → 0 (**execution**, A57). Why it could not stay: 0193 step 848 and 0196 step 762 (the second try timed out again); declared 3170 / 2070 against 2670-2690 (0162/0188) / 1730 (0185).

### Added
- `joint_retrace(label, lj)` (**execution**, A56): one `move_to_joints` to the joints after lift 1, reached when the hand is within 0.01 m of that pose. No resend.
- `set_down_lost(now, rec, label)` (**execution**, A58).
- Constants: `RETRACE_JOINT_TOL` 0.03, `RETRACE_CLEAR` 0.12, `RETRACE_HELD_R` 0.06. `package.json` lists the two new functions.
- The entries of `skill_model.json` are unchanged: the declaration's conditions and effects are the same.

## What belongs to the drawer task alone
- Unchanged:
  - `program.py` (handle grasp and pull, facts, `conclude`): verified in 0189-0194;
  - `monitor.py` / `monitor_spec.json` (opening, `pull_stalled`, the bottle events, the carried-loss event without a cancel): 43-159 checks per run, well inside 450.
- Why it is the task's: the drawer, its handle and the opening exist only in this task. The bottle's relocation is the shared skill.

## What belongs to the bottle task alone
- Unchanged:
  - `program.py`: the cabinet top as the place region, the facts `bottle_on_top`/`bottle_where`, `conclude`;
  - `monitor.py`: the declaration from the top.
- Verified in 0195 (990) and 0196 (2070).
- Why it is the task's: the goal surface and its declaration are this task's. Taking, carrying, putting back and the release rules are the shared skill.

## Missing interface
- **What cannot be done.** A program cannot set or read how long the checking planner may take before it answers `unknown/timeout`.
  - Validated carries took 9.3-13.35 s (0189 step 482; 0192 step 0), and the same request from the same start timed out in 0193 step 482.
  - Without the limit, or the time spent on an `unknown` answer, a slow solve cannot be told from no service, and waiting cannot be chosen over asking again.
- **Smallest general extension.** An optional `timeout_s` argument of `plan_motion`, and `elapsed_s` in `diagnostics["motion"]` for every status, `unknown` included.
