# Changes against the program that ran in episode 0002

Episode 0002 grasped the middle handle and pulled it about 14.3 cm. Then three things went wrong:

- the hand stopped abruptly at step 397;
- the program could not open the fingers, because `set_gripper` is unsupported;
- it spent the last 494 steps dragging at a handle it was still clamped on.

The new program keeps everything up to the grasp exactly as it was. It then changes how the pull
continues past 7 cm and how the hand lets go. Rough budget if nothing is retried:

| phase | steps |
| --- | --- |
| up to the grasp, as in 0002 | 345 |
| two level pull segments | 30 |
| two 15° pitch moves | 60–120 |
| 3 cm pitched segments | ≈ 15 each |
| the final stalled segment | ≈ 121 |
| open, retreat, raise | ≈ 80 |
| **total** | **about 700–800 of 1990** |

That leaves room for the re-grasps.

## 1. Let go with `open_gripper`; never call `set_gripper`

- **Change.** All `set_gripper` calls are gone, and so is the 3 mm "nudge" that followed them. After
  the pull, `release_and_retreat` calls `open_gripper()`. If the reading has not risen above 0.5, a
  3 mm move along the gripper axis lets control steps pass with the open command in force. Then it
  tries `open_gripper()` once more. Only after the fingers read open does it back off 7 cm along the
  gripper axis, then go up 12 cm. If the back-off gains less than 3 cm, it lifts 2 cm (the bar still
  sits inside the 8 cm finger gap) and backs off again.
- **Evidence.** Calls 5 and 52 returned `unsupported` with 0 steps. The commanded gripper stayed at 0
  after call 31. Retreat (calls 58, 60) and raise (63, 65) each timed out twice: 494 steps, EE y
  +0.4 cm, z +1.4 cm, the hand turned to 13.6°. TKJ4, RNWL and N2W9 show the bar still between the
  fingers. In episode 0001, `open_gripper` set the commanded gripper to 1.0 (steps.csv
  `target_gripper`).
- **Expected in the record.**
  - A `release` entry in `report.gripper` with a reading above 0.5. In steps.csv, `target_gripper`
    1.0 and the `gripper` column rising.
  - `report.release.retreat_gain` ≥ 0.03 and a reached `raise`.
  - In the hand camera after the retreat, the bar no longer between the fingers.
  - Total steps well below 1137.
- **What would show it did not work.** The note "gripper reading stayed at … after open_gripper". A
  `release-settle` entry with `controller_failed` and the reading still low. Or `retreat_gain` and
  `retreat_gain_2` both under 0.03 while the reading says open: then something other than the
  fingers holds the hand.

## 2. Pitch the held hand 30° tips-down after 7 cm, then pull on

- **Change.** The pull starts as in episode 0002: 4 cm level segments, targets counted from the
  measured grasp pose. Once the hand has moved 7 cm or more while holding (after the second
  segment, about 7.9 cm in episode 0002), the program turns the hand 15° and then 30° tips-down.
  It turns about the grasp point, keeping x and z of the grasp and the current y (orientations
  `tilted(75)` and `tilted(60)`). The second one is quaternion (0.5, 0.866, 0, 0): gripper axis
  (0, −0.866, −0.5). Then it pulls along +y in 3 cm segments with that orientation, up to 24 cm in
  total. A segment that gains less than 1 cm ends the pull; there is no extra push afterwards.
- **Evidence.** The stop at step 397 (EE y −0.0128, 14.3 cm) was rigid: 9 cm/s to almost nothing
  within two steps. It turned the hand 2.2° tips-up and lifted the EE by 3.8 mm. That is what a −y
  force on a point about 10 cm below and behind the EE produces. With the fingers vertical, the hand
  reaches down to z ≈ 0.00–0.02 (6XRB). By projection the stove's left edge is at y ≈ 0.105–0.11.
  In 97BG and JQ3H the hand's lower right corner sits on that edge. This is not proof: the drawer's
  own end of travel would also stop the hand rigidly (analysis.md, "What stopped it").
- **Geometry.**
  - Turned 30° tips-down about the grasp point, the hand's lowest corner (front, lower) goes from
    z ≈ 0.01 to about 0.046. Its back lower corner goes to about 0.09.
  - Where the hand will cross the stove's edge, its underside is about 2 cm above a 3 cm stove top.
  - Done at 7.9 cm, the turn keeps the hand's back at least 2 cm short of the stove edge until its
    underside is above 0.04.
  - The front upper corner moves to the bar's own y, 10.5 cm above it. At 7.9 cm out, that is
    about 7 cm in front of the top drawer's handle.
  - Turning about x does not change the hand's x extent, so the bottle side is as before.
  - The pull along +y then splits between friction along the fingers and a pad's normal force
    across them.
- **Expected in the record.**
  - `report.pulls[0].pitch` with two entries (`pitch-15`, `pitch-30`), each `ang_err_deg` ≤ 6 and
    `grip` still about 0.15–0.20.
  - In steps.csv, ee_qw/ee_qx near (0.5, 0.866) from then on, with ee_z near 0.105.
  - Pitched segments with gains of about 0.025–0.03 that pass y −0.013.
  - `report.outcome.held_displacement` above 0.145 and `pull_end: "stalled"` at a larger y.
  - In agentview, the drawer box further out than in PHFM.
- **What would show it did not work.**
  - *A stall at the same place.* The pitched pull stops again at y ≈ −0.013 (about 14.3 cm), rigidly.
    The stove was then not the stop. The drawer's own end of travel is the likely limit, and pulling
    harder or differently will not open it further.
  - *A pitch that breaks the grasp.* A `pitch-*` entry with the reading under 0.04, or an
    `ang_err_deg` above 6 with a note "pitch … not reached". The re-grasp of change 4 should then
    appear. If the drawer ends nearer than 14 cm, the turn itself cost opening.
  - *The hand moves but the drawer does not.* Large tips-up angles during the pitched segments
    (`ang_err_deg` > 8) with small gains, the hand dragging at the bar again.

## 3. Repeat episode 0002 exactly up to the grasp

- **Change.** The targets are computed from the episode-0001 numbers in the same arithmetic as
  before: grasp (0.39992, −0.16154, 0.10604), tilt point (0.39992, 0.06, 0.30), descend, pregrasp and
  the three approach depths. The orientations come from the same `tilted()` function and the moves
  use the same tolerances, tries and max_steps. The same 3 mm settle move is made first. No gripper
  command comes before `close_gripper`, so the commanded gripper stays at its reset value 0.9682 as
  in episode 0002 (an `open_gripper` would have set 1.0). The bottle segmentation is dropped (it fed
  no decision that is kept).
- **Evidence.** This sequence held the bar in episode 0002 (reading 0.168 at step 345), with no contact
  during the approach (each approach move 12–14 steps, 6 mm short of its target).
- **Expected in the record.** Steps 1–345 match episode 0002's steps.csv: EE (0.3997, −0.1555, 0.1054)
  after the close, reading about 0.168.
- **What would show it did not work.** A different EE at the same call, a reading outside
  0.04–0.65 after `grip-0`, or a `grasp-1` entry (the retry offsets of episode 0002 are kept for that).

## 4. Re-grasp when the bar is lost before 15 cm

- **Change.** If the reading falls under 0.04 during the pull or the pitch, the program re-grasps.
  This needs the drawer to be less than 15 cm out, at most 2 re-grasps, and more than 320 steps left.
  Each re-grasp:
  1. opens with `open_gripper`;
  2. backs off 8 cm along the gripper axis;
  3. comes back to the original grasp point shifted by the displacement measured while holding,
     pitched 30° if the drawer is at least 6 cm out and level otherwise;
  4. moves in through a pregrasp 10 cm and a stop 4 cm back along the axis, closes, and goes on
     pulling.
- **Evidence.** Episode 0002 had no way to continue after a loss. Its last segment read 0.000.
- **Expected.** Only when a loss happens: a `regrasp-1` entry in `report.grasps` with `held: true` and
  a second entry in `report.pulls`.
- **What would show it did not work.** `held: false` on the re-grasp. Or the drawer pushed back in
  during the re-approach: a smaller displacement in the next pull's `origin` than in the last
  `best_disp`.

## 5. Use segmentation only as a check

- **Change.** One `segment_text` call for the handles, as before. If it works and the middle handle
  is within 2 cm of episode 0001's numbers, the proven targets are kept. If it is off by 2–10 cm, the
  whole plan is shifted by the difference. After the release, one more call records where the middle
  handle is (`report.verify`), but no decision depends on it.
- **Evidence.** The provider returned HTTP 500 in calls 3, 4 and 67. The start state was the same
  as in episode 0001 (EE and quaternion equal to four decimals).
- **Expected.** Either `segment_text returned not ok` notes, or `handle.delta_to_ep1` within ±0.02 and
  `plan.shift` zero. If the verify call works, `verify[0].moved` should be about
  `outcome.held_displacement`.
- **What would show it did not work.** A shift applied on a scene that looks unchanged in the
  keyframes.

## Not changed, and why

- Stall rule: a segment gaining under 1 cm ends the pull (episode 0002 used 30 % of the segment
  length). The extra push of call 50 (+0.7 cm, the hand turned 6.6°, reading to 0) is not repeated.
  `max_steps` did not bound a call in episode 0002 (100 gave 121 steps), so every stalled move is
  counted as about 120 steps.
- The wine bottle is not moved. The drawer front knocked it over at about 14 cm (QS8W → 97BG). Picking it
  up first would add a grasp and a placement nobody has tried, in front of the handle. Nothing shows
  that the bottle limits the drawer.
- No monitor. Nothing in the record yet says when the drawer counts as open, so I have no declaration
  to stand behind.
