# Episode 0001: what the record shows

Task given to the robot: "Open the middle layer of the drawer" (`libero_goal_swap`, task 0,
`open_the_middle_drawer_of_the_cabinet`). The episode used 181 control steps after the 10 settle steps
(191 charged of 2000). It ended with `program_end` and declaration `unknown`. The program returned
`{"above": true, "localized": true, "oriented": false}`. The record does not say whether the task
succeeded, and I don't guess.

## Call by call

| call | tool | steps | sim time | what was asked | what happened |
| --- | --- | --- | --- | --- | --- |
| 0 | `libero.get_task_metadata` | – | 0.00 | task ref | ok |
| 1 | `segment_text` (agentview, "gray horizontal drawer handle") | – | 0.00 | handle masks | ok, 5 masks (overlay `75TS`, table below) |
| 2 | `mask_to_point_cloud` | – | 0.00 | cloud of the chosen mask | ok, 401 points (= the 401-pixel mask of candidate index 2) |
| 3 | `get_robot_state` | – | 0.00 | start pose | ok. Step-1 row of steps.csv: EE (0.4510, −0.0005, 0.2616), quat (0.0000, 0.9996, 0.0002, −0.0284), gripper pointing down |
| 4 | `open_gripper` | 0 | 0.00 | open | ok, 0 steps; gripper reading 0.97 |
| 5 | `move_to_pose` "above" | 1–38 | 0.05–1.90 | handle + (0, +0.10, +0.18), orientation unchanged, tol 0.03, max 300 | success. EE (0.3752, −0.0510, 0.2907), final error 0.0009 m |
| 6 | `move_to_pose` "oriented" | 39–181 | 1.95–9.05 | same position, gripper turned 90° to point along −y, tol 0.04, max 400 | **timeout after 143 steps**; the program returned on `oriented.ok == False` |

Recovering the handle estimate. The record does not keep the point cloud, but the IK request of call 6
(`trace/calls/call-000010-pyroki-solve-ik/input.json`) holds the target position (0.37492, −0.05154,
0.29004). Subtracting the program's offsets (+0.10 in y, +0.18 in z) gives the numbers the program used
for the middle handle:
**10%-quantile x = 0.3749, median y = −0.1515, median z = 0.1100** (robot_base, metres).

### Call 6 in detail (where the episode stopped getting closer)

- IK (pyroki) succeeded: position error 1e-7 m, orientation error 0.0017 rad. Joint goal:
  (−0.6652, 0.1251, 1.1061, −2.5045, −1.1971, 1.2212, 1.8699). From the start that means moving
  q3 by +1.17 rad, q5 by −1.16, q7 by +1.18, q6 by −0.90, q1 by −0.60 and q2 by +0.56.
- The commanded joint target ramps over 24 steps (steps 39–62) and then stays fixed. The measured
  joint speeds saturate at about 0.155–0.159 rad/s on every moving joint (for example step 90: dq1
  −0.159, dq2 +0.157, dq3 +0.158, dq5 −0.152, dq7 +0.152). Call 5 shows the same plateau (dq2 ≈ −0.158
  from step 7 to step 31). So a 1.17 rad change needs about 150–165 steps whatever the ramp says.
- The EE path is far from a turn in place. EE z drops from 0.2908 to 0.1803 (steps 113–114), y goes
  to −0.1260 (step 113, about 7.5 cm toward the cabinet face) and x to 0.2864 (step 122). Then the EE
  climbs back.
- Gripper reading: 0.9917 at step 92, then 0.9852, 0.9686, 0.9565 … down to 0.9242 at step 100, then
  back up slowly to 0.974 by step 181. The commanded gripper stays 1.0 throughout. In the same window
  (steps 93–118) the joint velocities leave their clean plateau: dq3 rises to 0.20–0.21 rad/s, and dq4
  goes from 0 to +0.056 (step 99) and then to −0.057 (step 117). This looks like an external push on the
  hand or fingers. The keyframes do not show clearly what was touched (see GB45 / 53ZS).
- At step 181 the arm was still converging: EE (0.3506, −0.0516, 0.2777), 0.027 m from the target.
  Quat (0.6807, 0.7241, −0.0117, −0.1098), about 11° from the target. q5 and q7 were still 0.12 and
  0.10 rad short and moving at ≈0.14 rad/s. The position error was 0.124 m at step 140, 0.079 at step
  160 and 0.027 at step 181; the orientation error was ≈30° at step 160 and 11° at step 181.
- The call ended `timeout` after 143 steps although `max_steps` was 400. 143 is about the 24-step ramp
  plus 120 (the default `max_steps`), but the record does not give the reason.

**Where it stopped getting closer.** At call 6, step 181 (t = 9.05 s), the arm was still closing in on
the turned pose. The episode ended because the program treated the `timeout` as failure and returned.
Nothing physical prevented progress: 1809 of the 2000 steps were never used, the gripper never reached
the handle, and the scene is unchanged at the end (GLC9).

## What the images and numbers show about the scene

- **Drawer geometry.** The three handles are bars running along base x, mounted with two standoffs each
  on the cabinet's **+y face** (image right in agentview, image left in the downward hand camera). The
  drawers therefore open toward +y, as the program assumed. 6TMB and VHZX show the bars from above,
  with the standoffs pointing −y into the cabinet. MPFP shows them from the front: three bars side by
  side, each with two standoffs.
- **Extent of the middle bar.** I projected the middle mask's box (u 297–321, v 177–215) with the
  agentview camera pose and intrinsics from `call-000003` input at z ≈ 0.11, y ≈ −0.156. The box covers
  x ≈ 0.37–0.48, and the box centre (309, 196) lands at x ≈ 0.427, y ≈ −0.156 for z = 0.110, which
  agrees with the cloud medians. So the 10% quantile used as the grasp x (0.375) is the **robot-side end
  of the bar**, at or beyond the near standoff. The program also aimed the grasp **2.5 cm above** the
  median height. Neither choice is likely to put the bar between the finger pads.
- **Spacing between handles.** The same projection of the top and bottom box centres (v = 158 and 226)
  gives z ≈ 0.19 and ≈ 0.045, so the bars are about 7–8 cm apart. Fully open fingers (8 cm between the
  pads plus the finger thickness) placed vertically around the middle bar leave only about a centimetre
  to the neighbouring bars.
- **Wine bottle.** It stands at agentview pixels ≈ (352–378, 190–272). By projection it is at about
  (0.48, −0.06), top at z ≈ 0.15, about 4.5 cm across. It is right beside the corridor in front of the
  handle (GRL2 / VHZX show the cork just on the +y side of the handle column), and about 10 cm in front
  of the drawer face, inside the drawer's x range.
- **EE point (inference).** The hand body in HNWM appears higher in the image than the projection of
  the recorded EE position. Also, the hand-camera views (VHZX, MPFP) only fit a camera about 0.10 m
  behind the recorded EE point. So the recorded EE / move target behaves like a point near the
  fingertips, not like the flange, even though the IK names `panda_hand` as its target link. Episode
  0001's offsets treated it as the grasp point as well. I could not confirm this exactly.

## Images I relied on

| file | check | step | call | what I see | result of the action it belongs to |
| --- | --- | --- | --- | --- | --- |
| `media/overlays/sam3-000001-camera-agentview.png` | 75TS | 0 | 1 `segment_text` | #1 (idx 0, 0.633) top handle; #3 (idx 2, 0.574) middle; #2 (idx 1, 0.617) bottom; #4 on the robot; #5 a fragment inside #1 | ok, 5 masks. The filter kept idx 0/1/2 and the middle by image height (idx 2) went to call 2 (401 points) |
| `media/keyframes/000001-before-open-gripper/agentview.png` | HNWM | 0 | 4 `open_gripper` | dark cabinet behind the wooden rack, three gray handles on its right side, wine bottle to the right of them, bowl, plate, stove | open_gripper ok, 0 steps |
| `media/keyframes/000001-before-open-gripper/robot0_eye_in_hand.png` | 6TMB | 0 | 4 | top view: handle bars lie along image vertical (base x) with standoffs pointing right (−y) into the cabinet; bottle cork between bowl and handles | – |
| `media/keyframes/000004-step-0020/robot0_eye_in_hand.png` | GRL2 | 20 | 5 `move_to_pose` | three bars stacked, the top one largest; the bottle cork just left (+y) of them | call 5 succeeded at step 38 |
| `media/keyframes/000005-after-move-to-pose/agentview.png` | 9Q6W | 38 | 5 | hand above the table near the cabinet, scene unchanged | success, 38 steps, error 0.0009 m |
| `media/keyframes/000005-after-move-to-pose/robot0_eye_in_hand.png` | VHZX | 38 | 5 | camera above the handle column; bars and standoffs sharp; front edge of the cabinet face | same |
| `media/keyframes/000007-step-0040/agentview.png` | Q9XT | 40 | 6 `move_to_pose` | turn just begun | call 6 timed out at step 181 |
| `media/keyframes/000008-step-0060/agentview.png` | FHJV | 60 | 6 | wrist rotating, hand moving toward the robot | same |
| `media/keyframes/000009-step-0080/robot0_eye_in_hand.png` | CX9P | 80 | 6 | camera tilted toward the cabinet face; bars at the top of the frame | same |
| `media/keyframes/000010-step-0100/robot0_eye_in_hand.png` | GB45 | 100 | 6 | looking down past the cabinet's lower edge to the floor and the robot base ring; both fingers at the bottom edge; no contact visible | steps 92–100: gripper reading 0.992 → 0.924 with command 1.0 |
| `media/keyframes/000010-step-0100/agentview.png` | 53ZS | 100 | 6 | hand low, close to the back-top corner of the cabinet as seen from the camera | same |
| `media/keyframes/000011-step-0120/robot0_eye_in_hand.png` | 76C6 | 120 | 6 | cabinet underside and the floor; the hand is pointing down and toward −y | EE at its lowest/rearmost around steps 113–122 |
| `media/keyframes/000011-step-0120/agentview.png` | 2KWR | 120 | 6 | arm folded toward the robot base | same |
| `media/keyframes/000012-step-0140/robot0_eye_in_hand.png` | ZKGF | 140 | 6 | the cabinet face rotating into view | EE 0.124 m from target |
| `media/keyframes/000013-step-0160/robot0_eye_in_hand.png` | CRBN | 160 | 6 | +y face with three bars, image turned (base up = image right) | EE 0.079 m, ≈30° from target |
| `media/keyframes/000013-step-0160/agentview.png` | 9LMZ | 160 | 6 | wrist turned, hand raised behind the cabinet | same |
| `media/keyframes/000014-step-0180/robot0_eye_in_hand.png` | BB57 | 180 | 6 | almost the same view as MPFP | still converging |
| `media/keyframes/000015-after-move-to-pose/robot0_eye_in_hand.png` | MPFP | 181 | 6 | facing the +y face: three bars with two standoffs each, cabinet top edge on the right, empty fingers at the bottom | **timeout, 143 steps**; EE 0.027 m and ≈11° from target; program returned |
| `media/keyframes/000015-after-move-to-pose/agentview.png` | GLC9 | 181 | 6 | arm up with the wrist turned; cabinet, drawers and bottle as at the start | end of the episode's motion |

## What I could not tell from the record

- Why call 6 returned `timeout` after 143 steps with `max_steps=400`. The record gives only the status.
  How `tolerance` is measured is not visible either: call 5 kept going well below its 0.03 tolerance.
- What caused the gripper-reading dip and the joint-velocity disturbance at steps 92–118: a finger
  touching the cabinet, the table, or only dynamics. The images at steps 100 and 120 do not settle it.
- The full point cloud of the middle handle. Only x10, y50 and z50 can be recovered. The bar's extent,
  centre and the face behind it are estimated from the mask box and the camera model, to within
  roughly ±1 cm.
- The exact location of the recorded EE point relative to the finger pads, and the size of the hand.
- How `set_gripper` handles partial positions, and whether `close_gripper` runs control steps of its
  own (`open_gripper` ran 0 steps here because the gripper was already open).
- How far the drawer travels, what opening the task needs, and whether the bottle will block the
  drawer or be knocked over.
- Whether the episode counts as a success. It is not stated, and nothing in the record implies it.
