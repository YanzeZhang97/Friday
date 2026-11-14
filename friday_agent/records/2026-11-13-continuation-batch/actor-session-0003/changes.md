# Changes against the program that ran in episode 0003

Episode 0003 grasped the middle handle and pulled the drawer about 0.15–0.16 m. The release, retreat
and raise all worked. But the drawer knocked over the wine bottle between steps 447 and 480. The user
now requires no toppling, and allows a controlled relocation. So the program now moves the bottle
first, then repeats episode 0003's drawer motion. That motion is changed only in how it stops.

Rough budget, with no retries:

| phase | steps |
| --- | --- |
| bottle: open, above, down, grip, lift, carry (3 legs), place, release, clear | ≈ 330 |
| back to the start pose and start joints | ≈ 90 |
| drawer grasp, as in episode 0003 (settle, lift, 3 tilts, descend, pregrasp, approach, close) | 345 |
| pull: 2 level, 2 pitch moves, 2 pitched segments, then the stalled segment (cut by the monitor) | ≈ 180–260 |
| release, retreat, raise | ≈ 85 |
| watch moves for the monitor (stop when the episode is declared done) | ≤ 240 |
| **total** | **≈ 1300–1350 of 1990** |

## 1. Relocate the wine bottle before touching the drawer (new)

- **Change.** Steps, in order:
  1. Segment "wine bottle" at the start. Use its position if it is within 3 cm of the records'
     (0.476, −0.060); otherwise use the records' position, with top 0.152.
  2. If the bottle stands in the swept volume (x 0.28–0.56, y −0.19 to 0.15), choose the hand's yaw
     (+90 or −90°) and the place ((0.61, 0.25), else (0.58, 0.27)) by `solve_ik` joint margins.
  3. Grasp the neck from above at about z 0.122, with the fingers opening along x. Check the reading
     after the close and after a 2 cm lift.
  4. Carry 14 cm up, over three legs.
  5. Put the bottle down to 4 mm above the measured grasp height and open.
  6. Look again from the start pose. The details are in effects.md.
- **Evidence.**
  - The bottle went down in both episodes that opened the drawer. In episode 0003: standing at step
    447 (84FR, opening 0.081), pushed by 460 (2JFM), down by 480–481 (XCZV, 6S46). In episode 0002:
    displaced at 390 (KRPZ), tipping at 400 (4LCZ), lying at 420 (LWJN).
  - By projection the bottle lies inside the drawer's x range, about 9 cm in front of the closed
    face, and the task needs ≥ 0.14 m of opening. A DOWN-oriented hand over the bottle would reach
    the top handle (analysis.md); the turned hand does not.
- **Expected in the record.**
  - `report.bottle.plan.in_sweep: true`, and `report.bottle.yaw_choice.chosen` with a margin.
  - `report.bottle.relocation`: `result: "placed"`, `proprio_ok: true`. Readings: `bottle-grip`
    about 0.15–0.35 (neck ≈ 1.8 cm), `reading_lift1` similar, `release_reading` ≥ 0.9.
    `place_dz` within 0–0.010.
  - `report.bottle.seen` "after-relocation": a standing candidate within 5 cm of the place, and
    `guard.clear: true` with why "bottle seen outside the drawer path after the relocation".
  - In agentview: the bottle carried upright over the bowl/cheese side, and standing in front of the
    stove in every later frame.
  - No `bottle_lying` or `bottle_displaced` events in the monitor's judgements.
- **What would show it did not work.**
  - `result` `missed`, `lost` or `aborted`.
  - A grip reading ≤ 0.04 after `bottle-lift1`, `bottle-lift2` or a carry leg.
  - `bottle-at` with `xy_err` > 0.015 ("grasp pose not reached").
  - The bottle not upright at the place in the frames, or a `bottle_lying` event.
  - The hand touching the top handle or the cabinet on the way down (`bottle-near` or `bottle-at`
    short of target, cabinet moving).
  - The bottle moving later while nothing handles it.

## 2. Return to the start configuration before the drawer sequence (new)

- **Change.** After the relocation: `home-via` (0.50, 0.10, 0.30), then the start pose 2 cm high,
  then the start pose, then `move_to_joints` with the joint vector read at the start. Then the same
  `start_settle` and `grasp_first` as in episode 0003.
- **Evidence.** That sequence worked from that state twice: episodes 0002 and 0003 match each other
  to the millimetre (tilts 65/56/75 steps, approach end (0.3997, −0.1549, 0.1061), reading 0.168).
  Episode 0001's different motion from the same start timed out. `move_to_pose` solves IK seeded
  with the current joints (pyroki calls in the trace), so a different arm configuration could change
  the later motions.
- **Expected.**
  - A `home-joints` entry with `joint_err` < 0.01 and `ang_err_deg` < 1.
  - Then lift/tilt/approach entries within a few mm and steps of episode 0003's.
  - `grasp-0` held with a reading of about 0.17.
- **What would show it did not work.**
  - An `error` in `home-joints` (for example the joint vector refused as a list). The drawer
    sequence then starts from whatever configuration `home` reached.
  - Tilt moves needing extra tries, or an angle error over 4°.
  - A different contact point or reading at `grasp-0`.

## 3. End the pull at the first segment that does not reach its target

- **Change.** A pull segment that returns not ok (timeout) or cancelled ends the pull. Episode 0003
  needed a second segment with a gain under 1 cm.
- **Evidence.** Call 53 reached the stop at step 489–490 and then pressed for 113 steps. Call 56
  then gained 1.6 mm in 121 steps while the hand twisted to 4.1° and the joint leads grew to 0.071
  rad.
- **Expected.** `pulls[0].end` "stalled (ExecutionStatus.TIMEOUT)" or "cancelled by the monitor",
  with only one segment that did not succeed. `held_displacement` about 0.16, or more if the bottle
  was what stopped the drawer in episode 0003.
- **What would show it did not work.** Two non-success segments in a row. Or a held displacement
  clearly below episode 0003's 0.161 with the bottle away and nothing else in the frames.
  - **For the open question of the stop:** a stop again at ≈ 0.161 with the bottle elsewhere
    points to the drawer's end of travel. A clearly larger opening points to the bottle as episode
    0003's stopper.

## 4. Cap the pull while the bottle is not known to be clear

- **Change.** If `guard.clear` is false, pull targets are capped at 0.075 m from the grasp. This
  happens when the relocation failed, could not be checked, or was skipped. At ≥ 0.06 m the program
  segments the bottle again. It continues only if a standing bottle is seen outside the drawer's
  path, with nothing bottle-like inside it. Otherwise it ends the pull with `bottle_guard` and
  releases.
- **Evidence.** The bottle stood untouched at 0.081 m (84FR) and was being pushed by 0.108 m
  (2JFM).
- **Expected.** If the relocation works, `guard.clear` is true at the start of the pull and no
  `pull-0-guard` view appears. If it fails, a `bottle_guard` end at ≈ 0.07 m and the bottle still
  standing.
- **What would show it did not work.** The bottle pushed or tipped while the drawer is ≤ 0.075 m
  out. Or the pull stopped by the guard while the frames show the bottle standing at the place
  (a false "in path").

## 5. A monitor, and a program that keeps it able to look

- **Change.**
  - `monitor.py` / `monitor_spec.json` judge the goal from the segmented middle handle (≥ 0.145 m
    from its first closed position, gripper open, hand ≥ 6 cm away, two checks in a row), then
    request `declare_done`.
  - They report bottle events and ask `cancel` for a bottle in the path, a stalled pull, and the
    first confirmed lying/displaced bottle.
  - After the raise, the program makes up to eight 8 cm up/down moves at (0.40, 0.10, 0.25–0.33) with
    the hand open. This keeps control steps flowing while the monitor looks.
  - Cancelled moves are retried in `move()`. A cancelled pull segment ends the pull, and a cancelled
    pitch move keeps the last reached pitch. A truncated result stops the program.
- **Evidence.** Episode 0003 ended with the hand up and away (XXQS) and the handle segmented at
  0.1498 m. Episode 0002 (completed) stopped at 0.143 of held displacement. The parameter sources
  are in analysis.md and in the declaration.
- **Expected.**
  - Judgements every 20 steps, `not_supported` early and `unknown` during the pull.
  - `pull_stalled` 20–40 steps after the stop, with a cancel.
  - After the retreat and raise: `supported` on two checks, `declare_done`, a forced check after 10
    steps, and the episode ending `declared_done` during the watch moves.
  - About 130 perception requests in `trace/events.jsonl`.
- **What would show it did not work.**
  - The monitor refused before the episode (declaration or names).
  - `validity.error` lines in the judgements.
  - The handle not found after the release (opening never computed), or an opening under 0.145
    while the frames show the drawer as far out as in XXQS. The threshold or the centre estimator
    would then need revisiting.
  - A `declare_done` while the hand still holds the handle or the drawer is less open than in
    episode 0002.
  - A cancel during a moving pull (a false stall), or `bottle_*` events on another object.

## Not changed, and why

- The handle localization, the plan arithmetic, the tilt sequence, the approach, the grasp, the two
  level segments, the 15°/30° pitch and the 3 cm pitched segments. They grasped and pulled the same
  way in episodes 0002 and 0003.
- The release (`open_gripper`, then 7 cm back along the gripper axis, then 12 cm up). It worked in
  episode 0003: 18 + 18 + 48 steps, all reached.
- The re-grasp branch: never used so far. It is kept for a lost bar before 15 cm.
- No `set_gripper` call anywhere.
