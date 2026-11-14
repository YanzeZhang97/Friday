# Episode 0002: what the record shows

Task given to the robot: "Open the middle layer of the drawer" (`libero_goal_swap`, task 0,
`open_the_middle_drawer_of_the_cabinet`). The episode ran 1127 control steps after the 10 settle steps
(1137 of 2000 charged, 56.35 s of simulated time). It ended with `program_end`, declaration `unknown`,
no monitor. By its own rule (`held the handle while the hand moved 0.145 m along +y`), the program
reported `outcome.done: true`. That is the program's judgement, not the task's. `feedback.md` says
nothing about episode 0002, and nothing in the record says whether the drawer counts as open. I don't
guess.

In short: the program of episode 0002 grasped the middle handle and pulled it along +y. Its hand and
the handle moved together for about 14.3 cm. At step 397 the hand stopped abruptly. After that the
program could not let go, because `set_gripper` is unsupported here. It then spent the last 494 steps
pushing a hand that was still clamped on the handle. The wine bottle was knocked over when the drawer
stopped.

## Call by call

| call | tool | steps | sim time (s) | what was asked | what happened |
| --- | --- | --- | --- | --- | --- |
| 0–2 | task metadata, robot state, task context | – | 0.00 | – | ok. Start EE (0.4515, 0.0000, 0.2613), quat (0, 0.9996, 0.0002, −0.0284), gripper 0.968, 1990 steps left |
| 3 | `segment_text` agentview "gray horizontal drawer handle" | – | 0.00 | handle masks | **failed `provider_unavailable`** (`transient HTTP 500` after 3 attempts, call-000005 output). The program fell back to the episode-0001 numbers (x10 0.3749, y50 −0.1515, z50 0.1100) |
| 4 | `segment_text` "wine bottle" | – | 0.00 | bottle masks | failed the same way; `bottle.found: false` |
| 5 | `set_gripper(0.7)` | 0 | 0.00 | partial opening | **failed `unsupported`**, 0 steps. The commanded gripper stayed at 0.9682 (steps.csv `target_gripper`) until call 31 |
| 8 | `move_to_pose` (3 mm "settle") | 1–5 | 0.00–0.25 | +3 mm | success |
| 10 | `move_to_pose` lift | 6–37 | 0.25–1.85 | (0.3999, 0.06, 0.30), pointing down | success. At (0.4000, 0.0595, 0.3002), 0.48° |
| 12, 14, 16 | `move_to_pose` tilt 30/60/90 | 38–102, 103–158, 159–233 | 1.85–11.65 | turn about base x at the same point | all success, 65/56/75 steps. End errors 3.6–4.5 mm and 0.5–0.6°. Gripper reading 0.99 → 0.98 → 0.974, no dip (episode 0001 had one) |
| 18 | descend | 234–260 | 11.65–13.00 | (0.3999, 0.02, 0.21), level | success, 27 steps |
| 20 | pregrasp | 261–292 | 13.00–14.60 | (0.3999, −0.0515, 0.106) | success. At (0.4012, −0.0478, 0.1100) |
| 24, 26, 28 | approach 6.5 / 3 / 0 cm | 293–306, 307–319, 320–331 | 14.60–16.55 | to (0.3999, −0.1615, 0.106) | all success, 12–14 steps each, the fingers fully open (≈0.97). Final EE y −0.1549: **every move stopped 5–7 mm short of its target**, because `final_errors` 0.0045–0.0066 count as success at `tolerance` 0.01 |
| 31 | `close_gripper` | 332–345 | 16.55–17.25 | close | success, 14 steps. Reading 0.961 → 0.161 (step 340) → 0.168: **the bar is held** |
| 34 | `move_to_pose` (3 mm nudge) | 346 | 17.25–17.30 | +3 mm in z while holding | `controller_failed` after 1 step |
| 38, 41, 44 | pull segments 1–3 (4 cm each, origin-based targets) | 347–361, 362–376, 377–390 | 17.30–19.50 | y −0.1554 → +0.04/+0.08/+0.12 | success, 15/15/14 steps. y −0.1163, −0.0764, −0.0374 (gains 0.0391, 0.0399, 0.0390). Reading 0.175, 0.178, 0.181 |
| 47 | pull segment 4 | 391–511 | 19.50–25.55 | y → +0.0046 | **timeout, 121 steps.** Full speed until step 396, then an abrupt stop at step 397 (details below). Ended at y −0.0106, reading 0.101 |
| 50 | pull segment 5 | 512–632 | 25.55–31.60 | y → +0.0446 | timeout, 121 steps. y −0.0034 (+0.7 cm). Reading 0.0955 → **0.000 from step 521**. Hand tilted 6.6° tips-up; z 0.1086 → 0.1175. The program logged `lost: true` |
| 52 | `set_gripper(0.7)` (release) | 0 | 31.60 | open to 0.7 | **failed `unsupported`**: the fingers were never opened |
| 55 | nudge | 633 | 31.60–31.65 | +3 mm | `controller_failed` after 1 step |
| 58, 60 | retreat +8 cm in y | 634–754, 755–876 | 31.65–43.80 | (0.40, 0.0765, 0.117) | timeout twice (121, 122 steps). y stayed at 0.001 / 0.0003. 9.9° / 9.7° off |
| 63, 65 | raise +10 cm | 877–1003, 1004–1127 | 43.80–56.35 | z 0.2208 | timeout twice (127, 124 steps). z 0.1314 / 0.1311. 12.8° / 13.6° off |
| 67 | `segment_text` (verify) | – | 56.35 | handle masks | `provider_unavailable` again |

## Where the episode stopped getting closer: call 47, step 397 (t = 19.85 s)

**The drawer moved with the hand up to the stop.** In the hand camera the middle bar keeps the same
apparent width (about 60 px) between the fingers from TLPP (step 345) through P6D2 (390), W7VJ (511)
and TKJ4 (632). The two other bars, which stay on the cabinet face, draw together as the camera moves
away. Their separation is about 520 px at RF5J/TLPP, 230 px at P6D2 and 210 px at W7VJ/TKJ4. With a
pinhole model that fits a camera about 9 cm from the face at the grasp and 9 + 14.4 cm at step 511.
In agentview the middle drawer box sticks out further at each keyframe: VLNT (361), HWC8 (376),
Q6JK (380), QS8W (390), JQ3H (420). The gripper reading stayed at 0.175–0.181 through segments 1–3, so
the fingers did not slip. Measured as the EE moved while holding: **0.1427 m at step 397, 0.1448 m at
step 511, 0.152 m at step 632**. The last value includes a 6.6° tilt of the hand.

**The stop itself.** EE y per step was 0.0044, 0.0045, 0.0042, 0.0030 m (steps 394–397), then
0.0004 m. That is from about 9 cm/s to almost nothing within two control steps, which means a rigid
stop. A pushed bottle would give way more slowly. At the same moment:
- The gripper reading fell from 0.184 (step 396) to 0.178, 0.156, 0.142, 0.131 (step 400), then to
  0.100 (step ~430). The commanded gripper was still 0.
- dq3 flipped from +0.058 to −0.033 rad/s and dq6 jumped from −0.10 to −0.17 rad/s. The quaternion
  went to (0.7204, 0.6935): the gripper axis is **turned 2.2° tips-up** (rotation about −x). EE z
  rose from 0.1048 to 0.1086.
- For the rest of call 47 the joint targets stayed ahead of the joints: q3 by 0.029, q5 by 0.021 and
  q4 by 0.015 rad, at zero velocity. In call 50 the gaps were 0.086, 0.043 and 0.044 rad. The arm was
  pressing against something.

**What stopped it: three candidates; the record does not decide.**
1. *The end of the drawer's travel.* Nothing in the record gives the drawer's range.
2. *The hand's lower back edge against the stove.* With the fingers vertical, the hand body reaches
   about 10 cm below the gripper axis. In 6XRB (step 306) and QS8W (step 390) its lower edge projects
   to z ≈ 0.00–0.02 at x 0.40–0.43, i.e. just above the table. Projecting N9T8 with the agentview
   camera model (pose and intrinsics from episode 0001's call-000003 input) puts the stove's left edge
   at **y ≈ 0.105–0.11**, over x ≈ 0.30–0.52, with its top 2–3 cm above the table. At step 397 the EE
   was at y −0.013. The hand's back is roughly 0.10–0.13 m behind the EE point, so its lower back edge
   was at or near that line. In 97BG (step 400) and JQ3H (step 420) the hand's lower right corner
   overlaps the stove's left edge in the image. The direction of the tilt fits too. A force pushing
   along −y on a point about 0.10 m below and behind the EE turns the hand tips-up (about −x). It
   would also raise the EE by about 0.1 × 0.038 rad = 3.8 mm, which is the rise measured. A pull
   stopped at the bar itself, which lies on the gripper axis, would not by itself turn the hand.
3. *The wine bottle.* It stood at about (0.476, −0.059): the base projected from N9T8, ≈4.5 cm
   across, top at z ≈ 0.155. That is in front of the drawer's +x end; B777 (step 292) and NZR6
   (step 380) show it between the hand camera and the cabinet face. It was standing at step 390
   (QS8W). It was tipping at step 400 (97BG), with its cork 4–5 cm in front of the hand camera (849B).
   From step 420 on it lies on the table from the drawer front to the stove's edge (JQ3H, QJ94, N2DW,
   PHFM). The drawer front pushed it over. A tipping bottle cannot stop the arm rigidly. Lying, it
   could have wedged between the hand and the stove, but that only happened after step 397.

The geometry and the tilt make candidate 2 likely, but they do not prove it. Candidate 1 fits the
abrupt stop just as well.

**After the stop.** Call 50 gained only 7 mm while the hand tilted to 6.6°. The gripper reading went
to 0.000 at step 521, yet TKJ4 (632), RNWL (754) and N2W9 (1127) still show the bar between the
fingertips. The release failed (`set_gripper` unsupported), so the fingers stayed closed. Retreat
(+y) and raise (+z) could only drag at a handle on a drawer that no longer moved: 4 × 121–127 steps,
EE y moved 0.4 cm and z 1.4 cm, and the hand tilted to 13.6°. In the last frame (PHFM / N2W9, step 1127)
the middle drawer still sticks out of the cabinet, and the hand is still at the handle.

## Other things the record shows

- **The first grasp worked from fixed numbers.** Segmentation was unavailable, so the episode-0001
  numbers drove the plan. The grasp target was (0.39992, −0.16154, 0.10604). The approach with the
  fingers fully open (0.97) touched nothing: each of the three moves took 12–14 steps with 6 mm
  errors. The start state was the same as in episode 0001 (EE and quaternion identical to four
  decimals).
- **Turning in free space solved episode 0001's problem.** Three 30° turns at (0.40, 0.06, 0.30)
  took 196 steps. Each ended within 0.6°, with no gripper dip and no large swing of the EE.
- **`max_steps` did not bound the length of a call.** Calls with `max_steps=100` timed out after 121
  steps (calls 47, 50), and calls with 120 after 121–127 (58, 60, 63, 65). In episode 0001, 400 gave
  143. A blocked move costs about 120 steps whatever the program asks.
- **`controller_failed` after 1 step** came back both times the program asked a 3 mm move while the
  fingers were closed on the bar (calls 34 and 55). The same move with free fingers (call 8)
  succeeded.
- **`open_gripper` moves the commanded gripper without a step.** In episode 0001, `open_gripper` ran
  0 steps and `target_gripper` read 1.0 afterwards. In episode 0002 it read 0.9682 (the reset value)
  until `close_gripper`.

## Images I relied on

| file | check | step | call | what I see | result of the action it belongs to |
| --- | --- | --- | --- | --- | --- |
| `media/keyframes/000001-before-set-gripper/agentview.png` | N9T8 | 0 | 5 `set_gripper` | start scene. Cabinet with three handles on its right (+y) face, wine bottle standing just right of them, stove with knob further right, bowl, plate, cream-cheese box | set_gripper unsupported, 0 steps |
| `media/keyframes/000023-after-move-to-pose/agentview.png` | K5DJ | 233 | 16 tilt-90 | hand turned to point at the cabinet, raised above the stove side; scene unchanged, bottle standing | success, 75 steps, 0.56° |
| `media/keyframes/000029-after-move-to-pose/robot0_eye_in_hand.png` | B777 | 292 | 20 pregrasp | three bars on the cabinet face, open fingers at the bottom edge; the bottle (label, cork) between the camera and the face at the +x side | success, 32 steps |
| `media/keyframes/000032-after-move-to-pose/agentview.png` | 6XRB | 306 | 24 approach 6.5 cm | hand vertical in front of the handles; the silver hand body reaches down to about the table's level (v ≈ 240) | success, 14 steps |
| `media/keyframes/000037-after-move-to-pose/agentview.png` | ZMVG | 331 | 28 approach 0 | fingers at the middle handle; bottle standing right of the hand; drawers closed | success, 12 steps, 6.6 mm short |
| `media/keyframes/000038-before-close-gripper/robot0_eye_in_hand.png` | RF5J | 331 | 31 `close_gripper` | middle bar centred between the wide-open fingers; upper and lower bars with standoffs at the image edges | – |
| `media/keyframes/000040-after-close-gripper/robot0_eye_in_hand.png` | TLPP | 345 | 31 | fingers closed on the middle bar (≈60 px wide) | success, reading 0.168 |
| `media/keyframes/000045-after-move-to-pose/agentview.png` | VLNT | 361 | 38 pull 1 | middle drawer sticks out a few cm | success, gain 0.039 |
| `media/keyframes/000047-after-move-to-pose/agentview.png` | HWC8 | 376 | 41 pull 2 | drawer further out; bottle standing beside its front | success, gain 0.040 |
| `media/keyframes/000049-step-0380/agentview.png` | Q6JK | 380 | 44 pull 3 | drawer about 9 cm out, bottle still standing | (call 44: success, gain 0.039) |
| `media/keyframes/000049-step-0380/robot0_eye_in_hand.png` | NZR6 | 380 | 44 | bottle large and close, at +x of the gripper axis in front of the drawer face; middle bar the same size between the fingers | same |
| `media/keyframes/000051-before-move-to-pose/agentview.png` | QS8W | 390 | 47 pull 4 | drawer box well out; bottle standing at its front corner; hand body's lower edge near the stove's left edge | – |
| `media/keyframes/000051-before-move-to-pose/robot0_eye_in_hand.png` | P6D2 | 390 | 47 | middle bar same size between the fingers; the other bars far and close together (≈230 px apart); bottle across the top | – |
| `media/keyframes/000052-step-0400/agentview.png` | 97BG | 400 | 47 | bottle tipping toward +y, cork toward the hand; hand's lower right corner on the stove's left edge in the image | call 47: timeout, 121 steps; stop at step 397 |
| `media/keyframes/000052-step-0400/robot0_eye_in_hand.png` | 849B | 400 | 47 | the cork fills the upper left of the frame a few cm from the camera; bar still between the fingers | same |
| `media/keyframes/000053-step-0420/agentview.png` | JQ3H | 420 | 47 | bottle lying on the table from the drawer front to the stove; drawer out | same |
| `media/keyframes/000058-after-move-to-pose/agentview.png` | QJ94 | 511 | 47 | same as JQ3H; arm and drawer unchanged | timeout; y −0.0106, reading 0.101 |
| `media/keyframes/000058-after-move-to-pose/robot0_eye_in_hand.png` | W7VJ | 511 | 47 | bar between the fingers at the same size; other bars ≈210 px apart; the lying bottle as a dark shape at the left | same |
| `media/keyframes/000060-step-0520/robot0_eye_in_hand.png` | 6C26 | 520 | 50 pull 5 | as W7VJ, view slightly turned | call 50: timeout, +0.7 cm, reading → 0.000 |
| `media/keyframes/000066-after-move-to-pose/agentview.png` | N2DW | 632 | 50 | drawer out, bottle lying, hand at the handle | same |
| `media/keyframes/000066-after-move-to-pose/robot0_eye_in_hand.png` | TKJ4 | 632 | 50 | **the bar is still between the fingertips although the reading is 0.000** | same |
| `media/keyframes/000078-after-move-to-pose/robot0_eye_in_hand.png` | RNWL | 754 | 58 retreat | bar still between the fingers | timeout; y 0.001, 9.9° off |
| `media/keyframes/000095-after-move-to-pose/agentview.png` | XDTF | 1003 | 63 raise | hand slightly higher and turned, still at the handle; drawer out | timeout; z 0.131, 12.8° off |
| `media/keyframes/000103-after-move-to-pose/agentview.png` | PHFM | 1127 | 65 raise | last frame: middle drawer still out, bottle lying between the drawer and the stove, hand at the handle | timeout; end of the episode's motion |
| `media/keyframes/000103-after-move-to-pose/robot0_eye_in_hand.png` | N2W9 | 1127 | 65 | camera turned about 13°; the bar against the lower finger; the drawer's front edge; one other bar | same |

## What I could not tell from the record

- Whether the task counts as success at the end of episode 0002. The record does not give the
  drawer's position, how far it can travel, or what opening the task needs.
- What stopped the hand at step 397: the drawer's end of travel, the hand's lower back edge against
  the stove, or something else. The stove edge, the bottle and the hand's size come from my own
  projections, each uncertain by about 1–2 cm.
- What the gripper reading measures. It read 0.000 from step 521 while TKJ4, RNWL and N2W9 show the
  bar between the fingertips.
- Why the 3 mm moves with closed fingers returned `controller_failed` after 1 step, and what
  `max_steps` controls (calls with 100 ran 121 steps).
- Whether `open_gripper` runs control steps when the fingers are closed; it was never called in that
  state.
- Whether the segmentation provider will be available in the next episode.
- How far the wine bottle would have to be moved to stay out of the drawer's way, and whether the
  bottle matters to the task.
