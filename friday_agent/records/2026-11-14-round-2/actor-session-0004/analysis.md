# Episode 0004: what the record shows

Task: "Open the middle layer of the drawer" (`libero_goal_swap:0`). The program that ran is the one I
handed over last session (`episodes/0004/source/program.py`, the same lines as `previous/program.py`).
The monitor that ran is `previous/monitor.py` with `previous/monitor_spec.json`, under framework 0.5.0
(`run.json`).

The episode had 1720 control steps after the 10 settle steps (1730 of 2000 charged, 86.0 s). It ended
with `program_end` and declaration `unknown`. `feedback.md` says nothing about episode 0004, so I do not
know whether it counts as completed, and I do not guess.

In short:
1. **The bottle was relocated as planned, steps 1–551.**
   - Grasped by the neck from above (reading 0.178) and lifted.
   - Carried upright over the free table and set down at (0.61, 0.25), in front of the stove.
   - Released (reading 0.951). From step 520 to step 1720 the segmentation shows it standing there, with
     its median unchanged to 0.5 mm: (0.6218, 0.2446, 0.0554).
2. **The arm went back to the start joints (steps 552–856, joint error 0.0097).** It then repeated
   episode 0003's drawer sequence step for step:
   - grasp closed at step 1201 (reading 0.168, at (0.3997, −0.1555, 0.1054));
   - the same gains per segment (0.0398, 0.0392, then pitch, then 0.0293, 0.0293).
3. **The drawer stopped at step 1345 at EE y 0.0056.** That is 0.161 m of held travel. It is the same
   place as in episode 0003 (0.0056), and the same number of steps after the grasp (144). In episode
   0004 the bottle was standing 0.33 m away. So **the bottle was not what stopped the drawer in episode
   0003.**
4. **The monitor cancelled the press at step 1380, 35 steps after the stop (`pull_stalled`).** The
   program then released (reading 0.951), backed off 7.2 cm and raised.
5. **The program's own segmentation (step 1467) found the middle handle at y50 −0.0051.** That is
   0.1464 m from closed. The recomputed monitor feature agrees at every check from step 1420 to step
   1720 (median y −0.00512).
6. **The monitor never bound the middle handle after the release.** `goal_status` was `unknown` at all
   86 checks, so the episode ended undeclared after 252 steps of watch moves (steps 1468–1720).
7. **From step 20 the monitor took the cream-cheese box for the bottle.** It reported it as lying (19
   events, steps 20–380) and cancelled the first try of the move above the bottle at step 40. The frames
   show the bottle standing. Details are in `monitor_diagnosis.md`.

## Camera and frame

The agentview camera model of last session still holds: image right is +y, image down is toward the
camera (+x), and the robot base is at the top of the image. The values below are from
`trace/features-recomputed.jsonl` (geometry_schema 2): medians and the 5th–95th percentile sizes of each
candidate's points. I do not use the oriented boxes; see `monitor_diagnosis.md`, D1.

| thing | median (x, y, z) m | p05–p95 size (x, y, z) m | mask px | score under its prompt |
| --- | --- | --- | --- | --- |
| middle handle, closed (req 1, step 20) | (0.4266, −0.1515, 0.1100) | (0.085, 0.030, 0.034) | 402 | 0.49 (0.31–0.71 over steps 20–1180) |
| middle handle, open (req 141–171, steps 1420–1720) | (0.4194, −0.0051, 0.1097) | (0.10–0.15, 0.028, 0.036–0.123) | 436–438 | 0.64–0.75 |
| top handle | (0.421, −0.153, 0.183) | (0.085, 0.031, 0.02–0.06) | 455–470 | 0.47–0.75 |
| bottom handle | (0.4255, −0.1505, 0.042) | (0.080, 0.023, 0.008) | 343 | 0.53 |
| wine bottle at the start (req 2) | (0.4815, −0.0613, 0.0543) | (0.018, 0.035, 0.139) | 1406 | 0.918 |
| wine bottle placed (req 52–172) | (0.6218, 0.2446, 0.0554) | (0.021, 0.034, 0.140) | 1766–1770 | 0.945–0.953 |
| cream-cheese box (every bottle request) | (0.6028, 0.1355, 0.0069) | (0.074, 0.038, 0.015) | 1112–1125 | 0.10–0.14 as "wine bottle" |
| stove knob (every bottle request) | (0.2536, 0.1962, 0.0110) | (0.091, 0.076, 0.046) | 1251–1275 | 0.05–0.09 as "wine bottle" |

## Call by call

| call | tool | steps | t (s) | asked | what happened (steps.csv, program-result.json, images) |
| --- | --- | --- | --- | --- | --- |
| 0–2 | metadata, state, context | – | 0 | – | start EE (0.4515, 0, 0.2613), gripper 0.968, joints (0, −0.161, 0, −2.4446, 0, 2.2268, 0.7854); 1990 steps left. Scene as in episodes 0001–0003 (WMVN) |
| 3–6 | `segment_text` handles + 3 clouds | – | 0 | – | 5 candidates; middle handle x10 0.3749, y50 −0.1515, z50 0.110: identical to episodes 0001/0003, plan not shifted |
| 7–12 | `segment_text` "wine bottle" + 5 clouds | – | 0 | – | P9J7: bottle #0 (0.918) standing, xy (0.4696, −0.0613) after the 1.2 cm view bias; plan "segmentation, within 3 cm of the records", in the sweep |
| 16–19 | `solve_ik` ×4 | – | 0 | yaw ±90 at the bottle and the place | yaw +90 margin 0.581, yaw −90 margin 0.15; place (0.61, 0.25) |
| 20 | `open_gripper` | 0 steps | 0 | open | already open (0.968) |
| 22 | `move_to_pose` bottle-pre try 1 | 1–40 | 0–2.0 | (0.4696, −0.0613, 0.232), hand yawed 90° | **cancelled by the monitor at step 40** (lifecycle step 50). The cause was a false `bottle_lying` on the cheese box, confirmed at step 40. Angle error 79°. 7DW9: bottle standing |
| 24 | bottle-pre try 2 | 41–187 | 2.0–9.35 | same | timeout after 147 steps; 17.8° left (L5KV, bottle standing) |
| 26 | bottle-pre try 3 | 188–231 | 9.35–11.55 | same | success, 0.6°. The 90° turn in place took 231 steps in all |
| 28 | bottle-near | 232–255 | –12.75 | z 0.172 | success, stopped 4.1 mm high |
| 30 | bottle-at | 256–276 | –13.80 | z 0.122 | `controller_failed` at z 0.1273, 5.4 mm high. The EE slowed smoothly (steps 260–276), with no abrupt stop. 9RWB: fingers around the neck, bottle standing |
| 32 | `close_gripper` | 277–289 | –14.45 | close | reading 0.178 (7H5H: neck between the fingers) |
| 34, 36 | lift 2 cm, lift to carry height | 290–300, 301–346 | –17.30 | z 0.147, 0.267 | success; readings 0.178, 0.177; 5JZL bottle upright in the hand |
| 38, 40, 42 | carry legs | 347–451 | –22.55 | to (0.61, 0.25) at z 0.267 | success (26/33/46 steps); readings 0.178–0.180; CP7L bottle upright beside the stove |
| 44 | place-high | 452–482 | –24.10 | z 0.157 | success (XVDZ) |
| 46 | place | 483–493 | –24.65 | z 0.1309 (+0.004 over the grasp height) | `controller_failed` at 0.1375, 6.6 mm high, smooth slowing again (SJ4M: bottle on the table, upright) |
| 48 | place-2 | 494 | 24.70 | z 0.1299 | `controller_failed` after 1 step at 0.1367 |
| 50 | `open_gripper` | 495–506 | –25.30 | open | reading 0.180 → 0.951. EE z 0.1367 → 0.1358, i.e. 8.9 mm above the height at which the gripper closed on the standing bottle (H4MR, 8XTC) |
| 52 | bottle-clear | 507–551 | –27.55 | z 0.297 | success; JLMS bottle standing at the place |
| 54–60 | home-via, home-high (timeout 147, then success 50), home | 552–835 | –41.75 | back over the start pose | home-high try 1 timed out at 20.4° (the yaw had to be undone) |
| 62 | `move_to_joints` start joints | 836–856 | –42.80 | joints at the start | success, joint error 0.0097, EE (0.4515, 0, 0.2617) |
| 64–69 | `segment_text` "wine bottle" | – | 42.80 | – | standing candidate at xy (0.6098, 0.2446), z10 0.0047, z90 0.1232; guard "clear" |
| 71–89 | settle, lift, tilt 30/60/90, descend, pregrasp, approach 6.5/3/0 cm | 857–1187 | –59.35 | as episode 0003 | all success; tilts 65/56/75 steps as in episodes 0002/0003; contact at (0.3997, −0.1549, 0.1061) |
| 92 | `close_gripper` | 1188–1201 | –60.05 | close | reading 0.168 (ZVJ3) |
| 96, 99 | level pulls 4 cm | 1202–1232 | –61.60 | y +0.04, +0.08 | gains 0.0398, 0.0392 |
| 103, 106 | pitch 15°, 30° | 1233–1303 | –65.15 | turn about the grasp point | success, 30/41 steps; 0.59°/0.69° error (6PRC) |
| 110, 113 | pitched pulls 3 cm | 1304–1337 | –66.85 | +3 cm each | gains 0.0293, 0.0293; y −0.045, −0.0157 |
| 116 | pitched pull 5 | 1338–1380 | –69.00 | y 0.0157 | EE y per step 2.2, 3.3, 3.6, 3.4, 3.1, 2.7, 2.1 mm (steps 1339–1345), then 0 from step 1345 at y 0.0056. dq3 flipped from +0.041 to −0.010 at step 1345. Joint targets ahead of the joints by 0.023 rad (q3) and 0.017 rad (q5) at zero velocity, as in episode 0003 (0.024, 0.016). Grip reading 0.2146 → 0.2316 while pressing. **Cancelled by the monitor at step 1380 (`pull_stalled`)**. KDJ9, 7VFN, 7SP8, 7ZBG |
| 118 | `open_gripper` | 1381–1398 | –69.90 | open | reading 0.232 → 0.951; EE moved +2.1 mm in y while the fingers opened (0.0057 → 0.0078) |
| 120 | retreat 7 cm along the gripper axis | 1399–1419 | –70.95 | (0.3991, 0.0689, 0.137) | success, gain 0.0722 |
| 123 | raise 12 cm | 1420–1467 | –73.35 | z 0.258 | success, at (0.4004, 0.0741, 0.2565) (LPPD) |
| 126–130 | `segment_text` handles | – | 73.35 | – | LKZ5: open middle handle #1 (0.715), y50 −0.0051, **moved 0.1464** |
| 131–136 | `segment_text` "wine bottle" | – | 73.35 | – | bottle standing at xy (0.6097, 0.2446), unchanged |
| 139–160 | 8 watch moves | 1468–1720 | –86.0 | (0.40, 0.10, 0.25–0.33) | all success, 22–38 steps each. The monitor stayed `unknown`; the program ended at step 1720 (BQX9) |

## Where the episode stopped getting closer to the task: call 116, step 1345 (t = 67.25 s)

The drawer reached its stop at step 1345, with EE y 0.0056 (held 0.161 m). Nothing after that step
opened it further:
- 35 steps of pressing, cut by the monitor;
- the release, the retreat and the raise;
- the watch moves.

The handle stayed at 0.1464 m (segmented) to the end. What went wrong after step 1345 was the judging,
not the motion. The record shows the drawer as open as episode 0003 left it (0.1498 by the program's
segmentation there). It does not show whether that counts as completed.

What the stop is, and what the record says:
- **(a) The drawer's end of travel.** This is now the most likely explanation.
  - For: in episodes 0003 and 0004 the stop came at the same EE y (0.0056 / 0.0057), the same number
    of steps after the grasp (144), and with the same speed profile. In 0003 the bottle had fallen
    against the drawer; in 0004 it stood 0.33 m away.
  - For: during the press the grip reading rose (0.2146 → 0.2316). The bar was pulling against the
    fingers, so the resisting force was at the bar.
  - For: the hand turned only 0.5° in 35 steps of pressing (qw 0.5015 → 0.5052). A force on the hand
    away from the grasp point would have twisted it more.
- **(b) The fallen bottle.** Ruled out for episode 0004. It no longer explains episode 0003 either,
  since the stop was identical.
- **(c) The pitched hand against the stove's left edge.** By my geometry, the lower rear corner of the
  hand is near (y 0.10, z 0.04) at the stop, right at the stove's left edge (y ≈ 0.099).
  - For: the geometry; a hand stopped by the stove would also repeat at the same y.
  - Against: the rising grip reading and the small turn (see (a)).
  - Against: the stove did not move in any frame (7SP8, BQX9 against WMVN; the stove knob median is
    (0.2536, 0.1962) at steps 20 and 1720).
  - Against: the retreat moved the hand +6 cm in y and +3.5 cm in z in 21 steps without being blocked.

## Other things the record shows

- **Held travel and segmented travel differ by 1.5 cm.** The hand travelled 0.161 m; the handle
  median moved 0.146 m. Episode 0003 gave 0.161 against 0.150.
  - During the pull the monitor's small fragments of the bar's end (60–70 px, at x ≈ 0.446) read about
    1.0–1.5 cm less travel than the hand. For example, at step 1340 the fragment read 0.131 while the
    hand had travelled 0.146.
  - The pull is along the gripper's approach axis, so only finger friction holds the bar in that
    direction. The bar sliding 1–1.5 cm toward the fingertips would explain the difference. Episode
    0002 lost the bar that way: its reading fell 0.18 → 0.10 → 0.009.
- **The 30° pitch nearly loses the bar, in both episodes.** During call 106 (steps 1263–1303) the grip
  reading fell from 0.135 to 0.000 at steps 1276–1277, and the hand moved 1.1 cm back toward the cabinet
  (y −0.0754 → −0.0864, steps 1269–1282). Then the reading rose to 0.186 and the hand returned to
  −0.0743. Episode 0003 did exactly the same (reading 0.000 at steps 420–421, hand to −0.0862). Both
  times the grasp held afterwards, so the program's check after the pitch (reading ≥ 0.04) passed. The
  margin is two steps at a zero reading. I leave the pitch as it is, because the whole drawer sequence
  depends on it and it has held twice, and record it as a risk.
- **Downward moves stop short.** They ended 3–7 mm above their targets: bottle-pre 3.4 mm, bottle-near
  4.1, place-high 3.1, bottle-at 5.4, place 6.6. In the last two the EE slowed smoothly, which looks
  like the controller's steady-state error rather than a contact. With nothing under the fingers at
  bottle-at the shortfall was the same as at the place.
- **The 90° yaw turn above the bottle is slow.** Including the cancelled try it took 231 steps (40 +
  147 + 44); undoing it took 147 + 50. The budget held: 270 steps were left at the end.
- **The relocation went as planned.** In that phase the monitor's only effect was the false cancel at
  step 40, which the program absorbed by retrying.

## The goal

What tells a completed episode from the record:
- **Episode 0002 is known to be completed (`feedback.md`).** Its hand stopped at 0.143 m of held travel
  while the bar was slipping, so its drawer was at most about 0.143 m open, and probably less.
- **Episodes 0003 and 0004 pulled the drawer to the same stop.** The hand travelled 0.161 m and the
  handle median moved 0.150 / 0.146 m. A drawer cannot open past its stop. The stop is past what
  completed episode 0002 reached.

So the monitor claims the goal only when all of these hold:
- the segmented handle has moved ≥ **0.14** m from where it was first seen closed;
- the hand pulled ≥ **0.15** m while holding the bar, i.e. within 1.1 cm of the stop that two episodes
  reached;
- the gripper is commanded open and reads ≥ 0.8;
- the hand is ≥ 0.10 m from the handle;
- two checks in a row agree within 5 mm, and the host's forced check after the 10-step hold agrees
  again.

In episode 0004 all of these held from step 1440 on: opening 0.1464, held 0.161, gripper 0.95–0.98,
hand 0.11–0.25 m from the handle. The repeat of a static handle within the episode was 0.1 mm; across
episodes 3.4 mm (0.1464 against 0.1498). The 6 mm margin to 0.14 is twice that spread.

## The new monitor

- **Binding.** By medians and percentiles only (geometry_schema 2). The middle handle is the best-scoring
  candidate that has all of:
  - score ≥ 0.25 and ≥ 100 points;
  - 150–900 mask pixels;
  - median x 0.38–0.47, y −0.18 to 0.03, z 0.09–0.13;
  - p05–p95 y spread ≤ 0.04.

  This rejects the top (0.183) and bottom (0.042) handles, the drawer-face mask (y spread 0.174, 880
  px), the hand fragments (60–71 px; the larger ones scored 0.09–0.25 with y spread 0.042–0.057) and the
  robot (z 0.37).

  The bottle is the best-scoring candidate with score ≥ 0.3 and ≥ 300 points on the table. The real
  bottle scored 0.62–0.95; the cheese box 0.10–0.14.
- **Bottle posture, from the percentiles.**
  - Standing: p05–p95 z ≥ 0.10, median z 0.035–0.09, p05 z ≤ 0.02 and horizontal spread ≤ 0.06.
  - Lying: median z ≤ 0.035, z spread ≤ 0.06, horizontal spread ≥ 0.08, on the table.
  - Lifted: p05 z ≥ 0.03.
- **Bottle events.**
  - Displaced: ≥ 3 cm from where it last stood, judged only with the hand ≥ 0.10 m away, and the rest
    position is reset after the bottle has been handled.
  - Lying, and displaced: each confirmed on two checks. Each gives one cancel.
  - Standing in the drawer path during the pull: gives a cancel.
- **Stall.** While holding in the pull band past EE y −0.035, either of two rules:
  - no motion between checks (≤ 1.5 mm and ≤ 1°), as before;
  - or every joint slower than 0.006 rad/s at the check. In episode 0004 this rule would have fired at
    step 1360 instead of 1380: speeds were ≤ 0.0035 rad/s there, against 0.0139 at the end of a
    successful segment.
- **Schedule.** Every 20 steps, two features, 100 requests each: 200 for a 2000-step episode, the
  forced check included. Episode 0004 needed 172 for 1720 steps.

## Images I relied on

All images are from `episodes/0004/`. "Result" is how the call the image belongs to ended.

| file | check | step | call | what I see | result of the action |
| --- | --- | --- | --- | --- | --- |
| media/keyframes/000001-before-open-gripper/agentview.png | WMVN | 0 | 20 | start scene: cabinet with three handles, wine bottle standing right of the middle/bottom handles, bowl, plate, blue cream-cheese box, stove | open_gripper success, 0 steps |
| media/overlays/sam3-000002-camera-agentview.png | P9J7 | 0 | 7 | "wine bottle": #3 on the bottle (0.081, a duplicate of #1 0.918), #2 on the cheese box (0.104), #4 stove knob (0.054), #5 rack top (0.037) | segment_text ok, 5 candidates |
| media/overlays/sam3-000003-camera-agentview.png | W4B5 | 20 | 22 | monitor handle feature: #2 bottom handle 0.527, #3 middle 0.492, #4 small piece 0.181, #5 robot 0.179 (top handle #1 under the labels) | feature ok; the old monitor bound nothing |
| media/overlays/sam3-000004-camera-agentview.png | ZQXB | 20 | 22 | monitor bottle feature: the same five; #2 (green) is the flat cheese box | the old monitor bound #2 and called it a lying bottle |
| media/keyframes/000005-after-move-to-pose/agentview.png | 7DW9 | 40 | 22 | bottle standing; hand above it, turning | cancelled by the monitor (false `bottle_lying`) |
| media/keyframes/000014-after-move-to-pose/agentview.png | L5KV | 187 | 24 | bottle standing; hand turned | timeout, 17.8° left |
| media/keyframes/000024-after-move-to-pose/agentview.png | 9RWB | 276 | 30 | fingers down around the neck; bottle standing | controller_failed 5.4 mm above target |
| media/keyframes/000027-after-close-gripper/robot0_eye_in_hand.png | 7H5H | 289 | 32 | bottle top between the closed fingers | close success, reading 0.178 |
| media/keyframes/000033-after-move-to-pose/agentview.png | 5JZL | 346 | 36 | bottle lifted upright in the hand | lift success, reading 0.177 |
| media/keyframes/000044-after-move-to-pose/agentview.png | CP7L | 451 | 42 | bottle carried upright at the stove's right edge | carry-3 success |
| media/keyframes/000048-after-move-to-pose/agentview.png | XVDZ | 482 | 44 | bottle upright above the place | place-high success |
| media/keyframes/000050-after-move-to-pose/agentview.png | SJ4M | 493 | 46 | bottle upright on the table at the place, hand holding | place controller_failed 6.6 mm high |
| media/keyframes/000055-after-open-gripper/agentview.png | H4MR | 506 | 50 | bottle standing at the place, hand around its neck | open success, 0.951 |
| media/keyframes/000055-after-open-gripper/robot0_eye_in_hand.png | 8XTC | 506 | 50 | open fingers on both sides of the cork; stove at the left | same |
| media/keyframes/000059-after-move-to-pose/agentview.png | JLMS | 551 | 52 | bottle standing upright in front of the stove; hand up | clear success |
| media/keyframes/000124-after-close-gripper/agentview.png | ZVJ3 | 1201 | 92 | hand on the middle handle; bottle at its new place | close success, 0.168 |
| media/keyframes/000137-after-move-to-pose/agentview.png | 6PRC | 1303 | 106 | drawer about 8 cm out, hand pitched 30° | pitch-30 success |
| media/keyframes/000144-step-1340/agentview.png | KDJ9 | 1340 | 116 | drawer further out, hand above the stove's left edge | pull 5: cancelled at 1380 |
| media/keyframes/000145-step-1360/agentview.png | 7VFN | 1360 | 116 | drawer out about 15 cm, hand still since step 1345 | same |
| media/keyframes/000145-step-1360/robot0_eye_in_hand.png | 7ZBG | 1360 | 116 | middle bar between the fingers, drawer side panel beside it | same |
| media/keyframes/000146-after-move-to-pose/agentview.png | 7SP8 | 1380 | 116 | drawer open, hand holding; stove and bottle as before | cancelled by the monitor (`pull_stalled`) |
| media/overlays/sam3-000124-camera-agentview.png | M88X | 1220 | 99 | monitor handle feature during the pull: the hand covers the middle handle; small masks at its edge | the old monitor bound a 60-px fragment (opening 0.033) |
| media/overlays/sam3-000144-camera-agentview.png | X6GT | 1420 | 123 | open middle handle #2 (0.637), top handle #1, drawer-face box #3, small piece #4, hand #5 | the old monitor bound nothing |
| media/overlays/sam3-000150-camera-agentview.png | LKZ5 | 1467 | 126 | program verify: open middle handle #1 (0.715) | moved 0.1464 |
| media/keyframes/000156-after-move-to-pose/agentview.png | LPPD | 1467 | 123 | drawer open, hand raised clear, bottle standing | raise success |
| media/keyframes/000183-after-move-to-pose/agentview.png | BQX9 | 1720 | 160 | last frame: middle drawer open, bottle standing at the place, the other objects where they were at step 0 | watch move success; program_end |

The episode 0003 images I relied on last session (2JFM, TZHG, XCZV, J6D4, XXQS, 84FR) are quoted from
`previous/analysis.md`; I did not reopen them this session.

## What I could not tell from the record

- **Completion.** Whether episode 0004, or episode 0003, counts as completed. The record gives neither
  the drawer's joint position nor the opening the task needs. My threshold rests on episode 0002 being
  completed with at most 0.143 m.
- **The exact cause of the stop at EE y 0.0056.** The evidence favours the drawer's end of travel over
  the hand against the stove, but no image shows the contact.
- **Whether the bar slid in the fingers.** Or whether segmentation of the open handle is biased; one of
  them makes the 1.5 cm between held and segmented travel.
- **Whether the bottle was let go above the table.** The gripper opened with the EE 8.9 mm higher than
  at the grasp, so the bottle was either 9 mm above the table or had slid down 9 mm in the fingers. The
  grip reading (constant at 0.178–0.180) does not tell which. It stood upright afterwards in every frame
  and its segmented height profile matches the start (median z 0.0554 against 0.0543).
- **Why the old oriented boxes changed when nothing moved.** For example, the cheese box's longest side
  went from 0.093 to 0.080 between steps 380 and 460 while its median did not move. I assume mask-edge
  pixels; the record keeps no depth image for me to check.
