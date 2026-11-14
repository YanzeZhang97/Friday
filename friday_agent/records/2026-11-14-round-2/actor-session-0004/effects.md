# Effects of the robot's motion on things other than the middle drawer

Images are from `episodes/0004/` unless another episode is named. Positions are medians of segmented
points from `trace/features-recomputed.jsonl`, written (x, y, z) in `robot_base`.

## Effect A: the wine bottle was moved on purpose and set down, possibly from up to 9 mm (episode 0004, calls 22–52, steps 1–551)

### What the record shows

| step | t (s) | call | image (check) | bottle |
| --- | --- | --- | --- | --- |
| 0 | 0 | 20 | WMVN | standing at its start place, median (0.4815, −0.0613, 0.0543), p05–p95 z 0.139 |
| 40, 187 | 2.0, 9.35 | 22, 24 | 7DW9, L5KV | standing; the hand turns above it |
| 276 | 13.80 | 30 | 9RWB | standing, fingers around the neck (EE 5.4 mm above its target, smooth slowing) |
| 289 | 14.45 | 32 | 7H5H (hand camera) | neck between the closed fingers, reading 0.178 |
| 346 | 17.30 | 36 | 5JZL | lifted upright, reading 0.177 |
| 451, 482 | 22.55, 24.10 | 42, 44 | CP7L, XVDZ | carried upright over the free table to above the place, reading 0.179–0.180 |
| 493 | 24.65 | 46 | SJ4M | upright on the table at the place, hand holding; the EE stopped at z 0.1375, 10.6 mm above the grasp height 0.1269 (target +4 mm) |
| 506 | 25.30 | 50 | H4MR, 8XTC | released (reading 0.951) with the EE at z 0.1358, **8.9 mm above the grasp height**; bottle upright |
| 551 | 27.55 | 52 | JLMS | standing upright in front of the stove |
| 520–1720 | 26.0–86.0 | 52–160 | ZVJ3, 7SP8, LPPD, BQX9 | standing at (0.6218, 0.2446, 0.0554), p05–p95 z 0.140. The median repeats to 0.5 mm at every check |

- Nothing else was touched on the way. The cheese box median stayed at (0.6028, 0.1355, 0.0069) at
  every check, although the carry passed above it at step 400 with the bottle's base about 0.14 m over
  the table.
- The bowl and the plate are where they were in WMVN in every later frame.

### Explanations considered for the 8.9 mm

1. **The bottle hung 9 mm above the table when the fingers opened, and dropped that far onto its base.**
   - For: the bottle stood on the table when the gripper closed at EE z 0.1269.
   - For: the grip reading stayed at 0.178–0.180 from the grasp to the release, so nothing shows a slip.
   - For: every downward move of this episode stopped 3–7 mm short of its target, and the place move
     did too: 6.6 mm, with the same smooth slowing as bottle-at, where nothing was under the fingers.
   - Against: no frame shows a gap under the bottle; at that size the camera would not.
2. **The bottle slid about 9 mm down through the fingers during the lift or the carry, so its base
   touched the table at EE z ≈ 0.136.**
   - For: the place move stopped there with `controller_failed`.
   - Against: the neck is a cylinder, so a slide would not change the reading; there is nothing for or
     against it in the reading.
   - Against: the EE slowing at the place has no kink that would mark a contact.
3. **The place is higher than the start place.**
   - Against: the bottle's lowest points (p05 z) and median z after placing match the start (0.0554
     against 0.0543).

The record does not decide between 1 and 2. Either way the bottle ended upright and stable. If it was 1,
it was a drop of at most 9 mm onto its flat base.

### Remedy chosen

Keep the relocation as it is: grasp, carry path, place and release. Only aim the set-down lower:
- the place target is the grasp height **−4 mm** (it was +4 mm);
- with the 3–7 mm shortfall seen in this episode, the hand should stop between −1 and +3 mm of the
  grasp height, so the base is at most about 3 mm above the table;
- if the bottle has slid, its base meets the table and the controller presses only the remaining few
  millimetres;
- a second, 2 mm lower try (grasp −6 mm) only if the first stops more than 10 mm above the grasp
  height;
- the program now records `release_dz` (EE height at the release minus the grasp height) next to
  `place_dz`.

Why: the user names dropping. The record allows a 9 mm drop and the fix costs nothing. A larger change
(slower descent, sensing contact) has no record behind it.

Conditions: the bottle was grasped standing on the table, and the gripper closed with the EE at a known
height (`z_grip_measured`). It is set down on the same table.

What would refute it:
- `release_dz` again ≥ 8 mm;
- or the bottle not upright after `bottle-release` (bottle feature `standing=False`, or frames);
- or the hand pushing the bottle down hard: `place_dz` ≤ −5 mm with `controller_failed`, or the
  bottle's median moving more than 1 cm at the place between steps about 500 and 560.

Rule I would use again:
> When an object is set down with position control, aim the release height below the height measured
> when it was picked up, by the shortfall the controller showed on downward moves in the same episode
> or record. Open only when the hand has stopped within a few millimetres of that height. In episode
> 0004 the shortfall was 3–7 mm, and a +4 mm target left the hand 8.9 mm high at the release.

## Effect B: the bottle in front of the drawer (episodes 0002 and 0003); the remedy as it ran in episode 0004

### What the records show

- **Episodes 0002 and 0003** (quoted from `previous/effects.md`).
  - The opening drawer pushed the bottle over at the same opening: 0.09–0.12 m. In episode 0003 it was
    pushed by step 460 (2JFM) and down by step 480 (XCZV). In episode 0002 it was tipping at step 400
    (4LCZ).
  - It lay between the drawer front and the stove until the end of each episode.
- **Episode 0004** relocated the bottle first (effect A), then ran the same drawer motion.
  - The bottle stood at (0.62, 0.245), 0.33 m from the hand's closest approach. It did not move (to
    0.5 mm) during the pull, the release or the watch moves: KDJ9, 7VFN, 7SP8, LPPD, BQX9.
  - The drawer stopped at the same EE y as in episode 0003 (0.0056), 144 steps after the grasp as in
    episode 0003. So the bottle had not stopped the drawer there.

### Explanations (kept from last session, now with episode 0004)

- **The drawer front swept into the bottle.** Contact began at the same opening whatever the hand pose
  was. Episode 0004 does not test this: the bottle was elsewhere.
- **The pulling hand pushed it.** Episode 0004 does not test this either.

Both explanations place the bottle inside the volume swept between 0.09 and 0.16 m of opening. With the
bottle outside that volume, nothing in episode 0004 touched it.

### Remedy chosen: keep the relocation

The relocation ran as planned in episode 0004:
- `result: placed`, `proprio_ok: true`;
- after-relocation segmentation "clear";
- the bottle upright in every later frame.

The only change is the set-down height (effect A).

Conditions:
- a standing bottle is seen (or known from the records) inside x 0.28–0.56, y −0.19 to 0.15;
- a free spot outside every swept volume is reachable with the hand pointing down;
- at least 1300 steps are left.

What would refute it:
- the bottle tipping or slipping during the relocation (a grip reading ≤ 0.04 after a carry leg,
  `result` `lost`/`missed`, a `bottle_lying` event, frames);
- the bottle moving later while nothing handles it (`bottle_displaced`, or the program's `end_check`
  with `moved_flag: true`);
- the hand touching the top handle or the cabinet on the way down to the bottle.

Rule I would use again (from last session; episode 0004 is the first record that supports it):
> Before a motion that sweeps a volume (a drawer's travel plus the hand that pulls it), find the
> upright objects whose footprint lies inside that volume. Move each one first, with a top-down grasp,
> to free table outside every swept volume. Check by perception that it stands there before sweeping. If
> that cannot be done or checked, stop the sweep short of the first contact distance the records show.

## Effect C: the hand pressed on for 35 steps after the drawer stopped (episode 0004, call 116, steps 1345–1380; episode 0003, steps 489–723)

### What the record shows

- steps.csv:
  - the EE came in at 2–3.6 mm per step and stopped dead at step 1345 (y 0.0056); dq3 flipped from
    +0.041 to −0.010;
  - from step 1345 to 1380 the joint targets ran ahead of the joints by up to 0.023 rad (q3) and
    0.017 (q5) at zero speed;
  - the grip reading rose 0.2146 → 0.2316, and the hand turned 0.5°.
- The monitor cancelled the segment at step 1380 (`pull_stalled`). In episode 0003 the same press went
  on for 234 steps over two segments.
- Frames KDJ9 (1340), 7VFN (1360), 7SP8 (1380):
  - the hand holds the handle with the drawer out; the pitched hand is above the stove's left edge;
  - the stove, the bottle and the cabinet do not move;
  - the stove-knob candidate stays at (0.2536, 0.1962, 0.0110) from step 20 to step 1720.

### Explanations considered

- **(a) The drawer reached its end of travel, so the press loaded the drawer, the bar and the fingers.**
  This is the likelier one.
  - For: the identical stop in episodes 0003 and 0004 with the bottle in different places.
  - For: the rising grip reading (the bar was pulling on the fingers).
  - For: the small turn of the hand.
  - For: the EE jumped +2.1 mm when the fingers let go of the bar (steps 1381–1389).
- **(c) The pitched hand's lower rear corner met the stove's left edge (y ≈ 0.10, z ≈ 0.04).**
  - For: by my geometry the corner is right there at the stop, and such a stop would also repeat.
  - Against: the reasons for (a).
  - Against: the stove never moved.
  - Against: the retreat (+6 cm y, +3.5 cm z) went through in 21 steps.

### Remedy chosen

Keep the pull as it is: it reaches the stop the way episodes 0003 and 0004 did, which the task needs.
Cut the press shorter with the monitor:
- a new stall rule fires on the first check at which every joint is slower than 0.006 rad/s, while
  holding the bar in the pull band past EE y −0.035;
- in episode 0004 this would have been step 1360, 15 steps after the stop instead of 35;
- the program already ends the pull on a cancel and releases.

I did not cap the pull target at the stop (EE y 0.0056), because a cap 1 cm short of the target would
end the pull up to 5 mm before the stop. A program change of that kind needs more than two episodes'
worth of stops.

Conditions: gripper commanded closed, reading 0.04–0.65, EE at x 0.35–0.45 and z 0.07–0.15, EE y ≥
−0.035.

What would refute it:
- a `pull_stalled` cancel while the EE y was still growing (by > 2 mm since the previous check), which
  would end a pull short of the stop;
- or a stop that runs more than 30 steps without a cancel;
- or, for (c), the stove moving in the frames at the stop.

Rule I would use again:
> When an arm pulls a drawer to an unknown stop under position control, end the pull at the first
> moment the arm is still: every joint slower than a small fraction of the pulling speed (0.006 rad/s
> against 0.05–0.12 rad/s here) while the hand still holds the handle. Do not wait for the segment to
> time out, and do not push again: in episode 0003 the second push gained 1.6 mm in 121 steps.

## Effect D: nothing else changed (episode 0004)

- **The cream-cheese box.** Median (0.6028, 0.1355–0.1357, 0.0069) at steps 20, 380, 460, 600, 1200
  and 1720.
- **The stove.** Knob candidate (0.2536, 0.1962) at steps 20 and 1720. Its white top is at the same
  image position (u 455–570, v 200–272) in WMVN, 7SP8 and BQX9.
- **The bowl, the plate and the wine rack.** Same image positions in WMVN (step 0) and BQX9 (step
  1720).
- **The top drawer.** Top handle median (0.4213, −0.1526, 0.1828) at step 20 and (0.4200, −0.1531,
  0.1830) at step 1720.
- **The bottom drawer.** It cannot be checked at the end: the open middle drawer hides its handle from
  the camera.
- **On the middle drawer itself, not another object.**
  - In both episodes 0003 and 0004 the 30° pitch let the bar slip: reading 0.000 for two steps.
  - The hand moved 1.1 cm back toward the cabinet (episode 0004 steps 1269–1282, call 106; episode
    0003 steps 413–422), then forward again.
  - The fragment the old monitor bound read the bar's end 1.35 cm lower at step 1280.
  - Nothing else in the scene moved during it (frame 6PRC at step 1303). I note it as a risk to the
    grasp, not as an effect on another object.

## Checks that now run during the episode

- **Monitor** (`monitor.py`; every 20 steps; deviation events and requests):
  - `bottle_lying`, after 2 checks, with one `cancel`;
  - `bottle_displaced` (≥ 3 cm with the hand ≥ 0.10 m away), after 2 checks, with one `cancel`;
  - `bottle_in_drawer_path` while the drawer is pulled past EE y −0.09, with a `cancel`;
  - `bottle_not_seen`, after 3 checks with the hand away; event only;
  - `pull_stalled` (joints still, or no motion between checks), with a `cancel`.
- **Program.**
  - Readings after the bottle grasp, the first lift and every carry leg, as before.
  - The bottle segmented after the relocation; the drawer pull is capped at 7.5 cm unless the bottle is
    seen standing outside the drawer's path.
  - New: `release_dz`, and an end check (`report.bottle.end_check`). The end check compares the
    standing bottle at the end with where it stood after the relocation and notes a move of more than
    3 cm.
