# Changes against what I handed over last session

Last session I handed over `previous/program.py`, `previous/monitor.py` and `previous/monitor_spec.json`.
Episodes 0005–0008 ran them unchanged. Evidence is in `monitor_diagnosis.md`; "verified" marks what a
record shows, "hypothesis" what only a run can show.

## What last session's changes did (verified)

| change of last session | what the records show |
| --- | --- |
| Set the bottle down 4 mm below the grasp height | `release_dz` +0.0016 (0005, 0006, 0007) and +0.0017 (0008), against +0.0089 in 0004. `place_dz` +0.0027; no second place try was needed. The bottle stood upright at (0.6213, 0.2453–0.2461) at every later check in all four runs. Frames TNFD, QFJ8, FFSG, B5CB |
| End check of the bottle (report only) | 0007 `end_check`: `standing_near: true`, `moved: 0.0`. In the other runs the episode ended (declared) before it |
| Monitor read medians and percentiles only | The closed and open handles were bound at every check with the hand away; the bottle at 0.91–0.95 at every check; no false bottle event in four runs |
| Stall rule "joints still" | 0005/0006 cancelled at 1360 with max joint speed 0.00309 (15 steps after the stop); 0008 at 1360 by "no motion since 1340" |
| Goal: opening ≥ 0.14 from a closed reference that had to lie within 1 cm of −0.1515 | Worked in the nominal start (0005/0006). In the shifted starts it fell back to the constant: an under-read of 1.54 cm (0008, declared with 2.8 mm to spare) and 1.73 cm (0007, never declared) |

---

## Monitor (`monitor.py`): changed

### M1. The closed reference is the run's own closed handle, with no constant fallback

- **Change.**
  - `closed_y` (and `closed_x`, `closed_z`) are the per-axis median of the middle-handle medians seen at
    checks with the hand ≥ 0.10 m away. The checks counted are those before the hand first comes within
    `ref_freeze_radius_m` 0.08 of the handle, or first pulls. The monitor keeps the last `ref_keep` 12
    and needs ≥ `ref_min_obs` 2 that agree within `ref_agree_m` 5 mm of their median.
  - Without such a reference, the opening is not computed and the goal stays `unknown`.
  - Removed: `closed_y_nominal`, `ref_tolerance_m`.
- **Finding.**
  - 0007: every evidence line says `ref_y=-0.1515` while the closed handle was seen at −0.1684 … −0.1688
    at 58 checks. The opening after the release read 0.1328 instead of 0.1501, and the run ended
    `unknown`.
  - 0008: −0.1666 … −0.1671 at 57 checks; read 0.1428 instead of 0.1582.
- **Evidence for the parameters.**
  - The closed medians repeat to 0.5 mm within each run, so 5 mm agreement rejects a single wrong
    binding.
  - In 0005 the hand was 0.10 m from the handle at the bottle grasp and about 0.067 m at the first check
    of the drawer approach (step 1160). A freeze radius of 0.08 keeps the bottle phase and stops before
    the approach.
- **Expected.**
  - Step 20 `unknown` (one observation).
  - From step 40, `closed_y=` equal to the closed median of the early checks within 1 mm, and
    `not_supported` with `opening=` within ±0.002.
- **What would refute it.**
  - `closed_y=none` after step 60 while the closed handle is bound;
  - a `closed_y` more than 5 mm from the medians of the early checks;
  - an opening at rest that differs between checks by more than 5 mm.

### M2. The top handle as a second closed reference (the cabinet face)

- **Change.**
  - The top handle (z 0.16–0.21, same shape filter) is collected the same way.
  - It is used for `closed_y` when the middle handle was never seen closed.
  - It is also used when the middle handle was first seen more than `face_tol_m` 0.015 ahead (+y) of it.
    That gives the event `middle_handle_ahead_of_face_at_start`.
- **Finding.** In every start the closed middle handle lay within 1.1 mm of the top handle in y (0005
  +0.0011, 0007 −0.0001, 0008 −0.0005; `other-events.jsonl` line 1). A drawer that starts open would
  otherwise make its own start the reference. No record has such a start (**hypothesis** that it can
  occur).
- **What would refute it.** The event in a run whose step-0 frame shows the middle drawer closed.

### M3. "held" measured from the closed handle; threshold 0.12 instead of 0.15

- **Change.** `held` = largest EE y at a pulling check minus `closed_y`. It was: minus
  `min(first pulling EE y, −0.1555)`. `held_min_m` 0.12. Removed: `grasp_ee_y_nominal`.
- **Finding.**
  - The old constant grasp y has the same flaw as M1.
  - In 0007 `held` 0.1662 was caught only because the slipping bar still read 0.127 at check 1340. With
    the slip 10 steps earlier the last holding check would have been 1320 (EE y −0.0158), giving
    0.140 < 0.15.
  - New values: 0.1572 (0005/0006), 0.1674 (0008), 0.1795 (0007). The end of the fourth pull segment is
    about 0.14 past closed, so 0.12 asks that the hand pulled into the last segments while holding.
- **What would refute it.**
  - `held=` not `none` at a check before the drawer grasp, i.e. a bottle grasp taken for a pull;
  - or a `supported` with held < 0.12.

### M4. A slipping bar is a deviation and asks cancel (`grip_slipping`)

- **Change.** While pulling past the stall guard: if the grip reading fell by ≥ `slip_drop` 0.05 since
  the previous pulling check, the monitor emits event `grip_slipping` and asks `cancel`.
- **Finding** (`steps.csv`). At the pulling checks past the guard the reading rose while the bar was
  held, and fell sharply while it slid out:

  | run | readings at successive pulling checks past the guard |
  | --- | --- |
  | 0005/0006 | 0.1996 → 0.2139 → 0.2304 |
  | 0008 | 0.2495 → 0.2709 → 0.2723 |
  | 0007 | 0.2459 (1320) → 0.1272 (1340) → 0.0138 at step 1345 |

  In 0007 the slip ended in `lost` and a re-grasp that pushed the drawer back 8.7 mm. A cancel at 1340
  ends the pull with `cancelled by the monitor`, so the program releases instead of re-grasping.
- **What would refute it.**
  - A `grip_slipping` cancel while the frames and the next segment show the bar held, i.e. a false cancel
    that ends a pull short of the stop;
  - or a slip (reading below 0.04 after a segment) with no event at the check before it.

### M5. Pull band in z narrowed to 0.09–0.125 (was 0.07–0.15)

- **Finding.**
  - While pulling, the EE z was 0.1037–0.1116 in all runs.
  - When the gripper closed on the bottle, the EE z was 0.1268 (`z_grip_measured`), and 0.1295 at the
    place.
  - The x band (≤ 0.45) already excluded the bottle grasp (x 0.466–0.474); now z excludes it too. This
    matters because M3 now counts any pulling check toward `held`.
- **What would refute it.** No pulling check during a drawer pull (`held=none` after the pull), which
  would mean the EE ran outside 0.09–0.125.

### M6. Handle band widened; M7. same-handle check once a reference exists

- **M6.** Median x 0.36–0.48 (was 0.38–0.47) and y −0.24 to 0.06 (was −0.18 to 0.03).
  - The handles were seen at x 0.4105–0.4287 and y −0.1688 to −0.0051.
  - 0007's closed handle was only 1.1 cm inside the old y limit, so another 1.2 cm of shift would have
    lost it.
- **M7.** Once a closed reference exists, a middle-handle candidate must also lie within
  `same_handle_dx_m` 0.03 in x and `same_handle_dz_m` 0.012 in z of it. The drawer slides along y only.
  - Seen: x 0.4265 closed against 0.4198 open (0005); z 0.1094–0.1101 throughout.
  - This keeps the wider band from binding something else.
- **What would refute them.** A bound candidate whose median z differs from `closed_z` by more than
  0.012, or a run where the open handle is in plain view but `no middle-handle candidate` is reported.

### M8. Upper bound on the opening; M9. `not_supported` needs |opening| ≤ 0.03

- **M8.** `open_max_m` 0.20. The largest opening at the stop was 0.1583; more is past the stop, i.e. a
  wrong binding, and gives `unknown`.
- **M9.** The old rule took any opening ≤ 0.03, including the −0.0173 that 0007's wrong reference
  produced. A negative opening beyond 3 cm now gives `unknown`.

### M10. Stall guard relative to the closed handle

- **Change.** The stall and slip rules apply when the EE is ≥ `stall_guard_rel_m` 0.115 past `closed_y`
  (the fixed −0.035 only without a reference).
- **Evidence.** 0005: the pitch at 0.077 past closed, the stop at 0.157. 0007: the pitch at 0.097, the
  slip at 0.18.

### M11. Evidence lines

- The first line now gives `closed_y`, `opening`, `hand_clear`, `held`, `released` and the reference's
  source and count.
- A second line `goal conditions: …` lists which condition failed whenever the opening is within 5 mm
  of 0.14 or above and the goal is not supported. That makes the next diagnosis readable from
  `digest.md`.

### Unchanged in the monitor

- The bottle part (score ≥ 0.3, posture from percentiles, lying / displaced / in-path / not-seen events).
  It gave no false event in four runs.
- The stall rules themselves, the confirmation (2 checks within 5 mm plus the forced check), and the
  schedule.

---

## Declaration (`monitor_spec.json`): changed

- `name`: `middle_drawer_open_own_reference` (was `middle_drawer_open_bottle_watch`).
- `api_and_code_versions.friday_agent`: 0.7.0 (was 0.6.0). The guide describes framework 0.7.0.
- `target_binding.selector`: describes M1, M2 and M7.
- `window_and_conditions`:
  - removed `closed_y_nominal`, `ref_tolerance_m`, `grasp_ee_y_nominal`;
  - renamed `handle_z_min/max` to `mid_z_min/max` (same values 0.09/0.13);
  - added `top_z_min` 0.16, `top_z_max` 0.21, `same_handle_dx_m` 0.03, `same_handle_dz_m` 0.012,
    `ref_min_obs` 2, `ref_agree_m` 0.005, `ref_keep` 12, `ref_freeze_radius_m` 0.08, `face_tol_m` 0.015,
    `open_max_m` 0.2, `stall_guard_rel_m` 0.115, `slip_drop` 0.05;
  - changed `held_min_m` 0.15 → 0.12, `pull_z_min` 0.07 → 0.09, `pull_z_max` 0.15 → 0.125,
    `handle_x_min` 0.38 → 0.36, `handle_x_max` 0.47 → 0.48, `handle_y_min` −0.18 → −0.24,
    `handle_y_max` 0.03 → 0.06.
- Each number has its entry in `parameter_sources`, with the 0005–0008 records it rests on.
- Unchanged:
  - the inputs, the two features (same prompts, 100 requests each), `max_age_s` 3.0;
  - `every_n_steps` 20, `confirm_hold_steps` 10, `progress_window_steps` 40, `recovery_map`.
  - The budget held: 0007 used 190 of 200 requests in 1914 steps.

---

## Program (`program.py`): two motion changes, one report addition

### P1. The grasp plan follows the segmented handle above 1 cm of difference (was 2 cm)

- **Change.** `make_plan` shifts the plan by the difference between the segmented middle handle and the
  episode-0001 numbers when the largest component exceeds `PLAN_SHIFT_MIN` 0.01 (and is below 0.10).
- **Finding** (verified).
  - The approach ends at (0.3997, −0.1549, 0.1061) whatever the bar's position: pos_err 0.0066 in all
    four runs, i.e. the `move_to_pose` tolerance, not a contact.
  - So with the plan unshifted, the grasp depth followed the cabinet. The EE stood 0.34 cm past the bar
    median in 0005/0006, and 1.21 cm (0008) and 1.39 cm (0007) short of it.
  - In 0007 the bar slid out of the fingertips at the stop (reading 0.2484 → 0.0138, steps 1330–1345).
    In 0008 it held, by an unknown margin.
  - The differences (0.0173, 0.0155) were below the old 0.02.
- **Expected** (hypothesis). In a 0007/0008-like start:
  - `report.plan.shift` ≈ (−0.004 … −0.007, −0.015 … −0.017, ~0), a note "plan shifted";
  - `grasps[0].contact_minus_seen_y` between −0.006 and 0.000 (0005/0006: −0.0034);
  - the bar held to the stop.

  In a 0005-like start: shift (0, 0, 0) and the same motion as 0005.
- **What would refute it.**
  - A shifted plan whose grasp does not hold (reading outside 0.04–0.65), or a pull that loses the bar
    earlier than in 0007;
  - a `contact_minus_seen_y` outside −0.01 … +0.005 after a shift;
  - a shift in a start whose handle is within 1 cm of the episode-0001 numbers.

### P2. No re-grasp after a bar lost at ≥ 0.13 m of held travel (was: re-grasp below 0.15)

- **Change.** In `run()`, a `lost` pull with `disp` ≥ `REGRASP_MAX_DISP` 0.13 goes straight to the
  release. Below 0.13 the re-grasp is unchanged.
- **Finding** (verified, 0007).
  - The bar was lost at `best_disp` 0.1436 with the drawer already at its stop: the open handle was
    0.158 from 0007's own closed handle.
  - The re-grasp aimed at plan y + disp (−0.0179), 2 cm deeper than the bar's place relative to the
    hand, and pushed the drawer from −0.0107 to −0.0194: 8.7 mm back toward closed.
  - It closed at 0.794 without holding the bar (RM9L) and cost 172 steps (1363–1534).
  - A pull that ends in the fourth or fifth segment is within one segment of the stops seen (held
    0.156–0.161).
- **Expected.** When the bar is lost in the last segment: a note "bar lost at … m held: no re-grasp near
  the stop", `outcome.regrasps: 0`, then the release, retreat and raise.
- **What would refute it.**
  - A run that loses the bar at 0.13–0.14 with the handle seen less than 0.14 from closed afterwards
    (the drawer was not at its stop and a re-grasp would have helped);
  - or a re-grasp after a loss at ≥ 0.13.

### P3. Report only

- `HANDLE_SEEN` keeps the start segmentation's middle-handle y.
- `grasps[i].contact_minus_seen_y` records the grasp depth (P1 check).
- `verify[].moved_from_seen` records the opening from the run's own closed handle. In 0007 the old
  `moved` gave 0.1328, the own-reference value 0.150.
- `plan.shift_min` records the threshold.
- No motion depends on these.

### Unchanged in the program

- The bottle relocation (worked in four runs).
- The return to the start joints, the tilts, the approach depths, the 8 cm level pull, the 15°/30° pitch,
  the 3 cm pitched segments, the end of the pull on a cancel or a short segment.
- The release, retreat and raise, `verify_open`'s filter, the bottle end check, and the watch moves.

## How the program and the monitor work together

- **A `grip_slipping` or `pull_stalled` cancel during a pull segment.**
  - `pull_drawer` ends with `cancelled by the monitor`, unless the reading is already below 0.04, which
    gives `lost`.
  - Either way, with P2 a loss there gives no re-grasp, and `release_and_retreat` follows.
- **The declaration comes during the raise or the watch moves.** These send control steps with the hand
  ≥ 0.10 m from the handle. A withdrawn declaration lets the program go on.
- **Reference freeze.** The monitor's reference freezes at the first check with the hand within 0.08 m of
  the handle, i.e. during the approach. The program makes no other move near the handle before it.
