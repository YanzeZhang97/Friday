# Changes against the program of episode 0001

The program of episode 0001 went as far as turning the gripper. It ended at call 6 (step 181) because
the turn came back `timeout`, and the program returned on any `ok=False`. The new program keeps the
same perception and the same idea (grasp the middle bar from +y with the gripper pointing −y, pull along
+y). It changes how motions are judged and where the gripper turns, and it adds everything after the
turn that episode 0001 never reached: a grasp point, a partial opening, a checked approach, a checked
pull, a release, a verification and retries.

Rough step budget if nothing is retried: about 25 steps to lift, about 3 × 55–60 to turn, about 80 to
descend, about 60 to approach, about 15 to close, 100–200 to pull and about 50 to release. That is
about 600 of the 1990 steps, which leaves room for three more grasp attempts.

## 1. A motion is judged by the robot state and retried, not dropped on `ok=False`

- **Change.** Every `move_to_pose` goes through `move()`. It reads `get_robot_state()` after each try,
  computes the position and orientation error itself, and retries the same target (3–4 tries) until it
  is within tolerance. It stops early only if a try gains less than about 2 mm (or 1°) on the last one,
  which means something is blocking. No step of the program returns on a failed move. Truncation still
  stops everything.
- **Evidence.** Call 6 ended `timeout` after 143 of `max_steps=400`, with the error still shrinking:
  0.124 m at step 140, 0.079 at step 160, 0.027 m / 11° at step 181. q5 and q7 were still moving at
  0.14 rad/s. The program returned there with 1809 steps unused.
- **Expected in the record.** In `result.moves`, an entry whose first try has `status` timeout and a
  following try that reaches `pos_err` ≤ 0.010–0.015 and `ang_err_deg` ≤ 4. Many more than 181 control
  steps in steps.csv.
- **What would show it did not work.** Entries ending `stalled` with a large error, especially on free-space
  moves (`lift`, `tilt-*`, `descend`, `pregrasp`). Or every try ending at the same EE pose in steps.csv,
  meaning the executor does not move on a repeated target.

## 2. Turn the gripper in free space and in three 30° steps

- **Change.** First move with the gripper pointing down to the turning point (x_g, +0.06, 0.30). Then
  turn by 30°, 60° and 90° about base x at that point, then descend: (x_g, 0.02, 0.21) and the
  pregrasp (x_g, y_g + 0.11, z_g). Episode 0001 turned 90° in one move at (0.375, −0.052, 0.29),
  10 cm in front of the cabinet face.
- **Evidence.** In call 6 the joint-space path took the EE 11 cm down (z 0.2908 → 0.1803), 7.5 cm toward
  the cabinet (y → −0.126) and 9 cm toward the robot (x → 0.286). During steps 92–118 the gripper
  reading fell from 0.992 to 0.924 with the command at 1.0, and dq3/dq4 left their plateau, which
  looks like contact. Joint speed is capped at about 0.16 rad/s (calls 5 and 6), so a ≈1.2 rad turn
  costs about 150–165 steps however it is split. Splitting it keeps each move short and close to its
  target.
- **Expected.** `tilt-30`, `tilt-60` and `tilt-90` each take roughly 40–70 steps, end within 4°, and
  the EE in steps.csv stays within a few cm of (x_g, 0.06, 0.30) while turning. No change in the
  gripper reading during the turn.
- **What would show it did not work.** A tilt that times out repeatedly with `stalled`. EE swings of
  more than 5 cm in steps.csv during a tilt. A drop in the gripper reading during the turn. Hand-camera
  keyframes showing the hand at the cabinet.

## 3. Exact orientation targets

- **Change.** Pointing down is (0, 1, 0, 0). The approach orientation is Rx(−90°) applied to that,
  (0.7071, 0.7071, 0, 0): gripper axis along −y, finger axis vertical. Episode 0001 built its targets
  from the measured start orientation, which carries a 3.3° yaw, so its finger axis was not vertical.
- **Evidence.** The start quat in steps.csv is (0.0000, 0.9996, 0.0002, −0.0284). The call 6 target was
  (0.7068, 0.7068, −0.0199, −0.0203).
- **Expected.** `plan.forward_quat` = (0.7071, 0.7071, 0, 0). EE quats near it in steps.csv after `tilt-90`.
- **What would show it did not work.** An IK failure or a large `ang_err_deg` on the forward targets
  that did not happen with episode 0001's quaternion.

## 4. A grasp point on the bar, between its standoffs, beside the bottle

- **Change.** Grasp x = q10 + 0.025 (≈ 0.400). It is capped at the median x, and also kept 6.2 cm short
  of the bottle's near points when the bottle is found. Grasp y = median − 0.010 (≈ −0.162). Grasp z =
  median − 0.004, shifted at most 5 mm toward the midpoint of the neighbouring bars (≈ 0.106–0.111).
  Episode 0001 used q10, median + 0.01 and median + 0.025.
- **Evidence.** Projecting the middle mask box puts the bar at x ≈ 0.37–0.48, so q10 = 0.375 is at its
  robot-side end. The cloud median is the visible surface of the bar, so its centre lies a little behind
  and below it. The wine bottle stands at ≈ (0.48, −0.06), about 4.5 cm across. With a hand half-width
  of about 3.2 cm, x ≈ 0.40 leaves about 2.5 cm to the bottle. For the analysis behind this, see
  analysis.md ("What the images and numbers show").
- **Expected.** `result.plan.grasp` ≈ (0.40, −0.162, 0.11). `result.handle.chosen` again shows x10
  0.3749, y50 −0.1515, z50 0.1100 (same start), and it now also shows x50, x90 and the neighbour
  heights. After `close_gripper` the reading is between 0.04 and 0.65 (`held: true`), around 0.2 if the
  bar is ≈ 1.7 cm thick.
- **What would show it did not work.** The reading falls to ≈ 0 after closing (missed bar). An approach
  that stalls early (`contact_y_err` > 0.015), meaning a finger met a bar or standoff. The bottle moving
  in the agentview keyframes during the descent or approach.

## 5. Partial opening during the approach

- **Change.** `set_gripper(0.7)` before any motion, and again before each re-approach and for the
  release. A 3 mm "nudge" move follows when the reading does not follow the command, so control steps
  pass. Episode 0001 approached fully open.
- **Evidence.** The bars are about 7–8 cm apart. Vertical fingers opened 8 cm leave about 1 cm to the
  neighbouring bars. At 0.7 (≈ 5.6 cm) there are about 2 cm of clearance outside and about ±1.9 cm of
  height error that the inside of the fingers still tolerates.
- **Expected.** Gripper column ≈ 0.7 in steps.csv and `outcome.grip_reading_at_pregrasp` ≈ 0.7.
- **What would show it did not work.** The reading stays ≈ 1.0 (a note "partial opening not held"
  appears), or swings between values while target_gripper stays at 0.7. The approach still runs in that
  case, with less clearance.

## 6. Pregrasp and approach in short, checked segments

- **Change.** Pregrasp 11 cm in front of the grasp point at the grasp height. Then three moves along −y
  (to +6.5 cm, +3 cm, 0), each with 2 tries, then `close_gripper` and a 3 mm settle move. Episode 0001
  planned one 9 cm move after staging 2.5 cm above the bar.
- **Expected.** `approach-0-*` entries with small errors, `contact_y_err` within about 1 cm, then the grip
  record.
- **What would show it did not work.** The approach stalls far from the bar. The keyframes show the hand
  pressing on the upper or lower bar or on the bottle.

## 7. Pull in 4 cm segments, stop on stall or loss

- **Change.** From the measured grasp pose, targets at +0.04 … +0.20 along +y, keeping height and
  orientation. After each segment the gripper reading is checked (below 0.04 = lost) and so is the gain
  in y (under 1.2 cm = stalled at the end of travel or blocked). Episode 0001's pull loop had no checks
  and overwrote its own result.
- **Expected.** `attempts[k].pull.segments` with gains of about 3–4 cm, the reading staying ≈ 0.2, and
  `opened_while_held` ≥ 0.10. In steps.csv, ee_y increasing while the gripper reading stays constant.
- **What would show it did not work.** `lost: true` in the first segments (slipping grasp), `stalled`
  at 0–2 cm (drawer not engaged, or pulling against something). Keyframes showing the bottle jammed
  against the drawer front.

## 8. Release, retreat and check what moved

- **Change.** Open to 0.7, move +8 cm along +y, then up 10 cm. Then segment the handles in agentview
  again and take the candidate at the middle handle's height (±4 cm) and x (±8 cm) with the largest y;
  `moved` = its median y minus the original one. Stop when the hand moved ≥ 0.10 m while holding, or
  when agentview shows ≥ 0.10 m. Otherwise retry, starting from where the handle now is.
- **Expected.** `verify[*].moved` near the pulled distance and `outcome.done: true` with its evidence
  string.
- **What would show it did not work.** `verify` not finding the handle (occlusion by the bottle or the
  arm) or giving a `moved` that contradicts `opened_while_held`. Both are kept in the record; the
  program trusts the held-while-moving measure first.

## 9. Retries with offsets

- **Change.** Up to four grasp attempts with offsets (dx, dy, dz) = (0, 0, 0), (0, −0.010, −0.012),
  (0, −0.010, +0.012), (+0.008, −0.015, 0). Each re-approach reopens, backs off to 10 cm in front and
  comes back. An attempt is started only if at least 260 steps are left (`get_task_context`).
- **Expected.** If the first grasp misses, a second `grip-1` record. If the first pull works, none.
- **What would show it did not work.** All attempts `held: false`. The next session should then look at
  the hand-camera keyframes at each grip to see where the bar was relative to the fingers.

## 10. More of the episode in the record

- **Change.** The result holds the handle candidates with their cloud quantiles, the chosen handle and
  its difference from episode 0001, the bottle cloud, the plan, every try of every move (status, steps,
  error, gripper reading), every gripper command and reading, the pull segments and the verification.
  The same is printed to stdout.
- **Why.** Episode 0001's record kept neither the point cloud nor the program's own targets. I had to
  recover them from the IK request.

## Not changed

- Same segmentation prompt and box filter. The middle handle is now chosen by the clouds' median
  height (it gives the same candidate, idx 2, on episode 0001's masks), with a fallback to the closest
  height to episode 0001 and then to episode 0001's numbers.
- No monitor. Nothing in the record yet tells a monitor reliably when the drawer is open, so I don't
  declare done.
