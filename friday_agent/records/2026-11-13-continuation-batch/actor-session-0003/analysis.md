# Episode 0003: what the record shows

Task: "Open the middle layer of the drawer" (`libero_goal_swap:0`). The program that ran is the one I
handed over last session. The episode had 807 control steps after the 10 settle steps (817 of 2000
charged, 40.35 s of simulated time). It ended with `program_end` and declaration `unknown`, with no
monitor. `feedback.md` says nothing about episode 0003, so I do not know whether it counts as
completed and I do not guess.

In short:
1. The program grasped the middle handle at step 345, exactly as in episode 0002.
2. It pulled 7.9 cm with the hand level, pitched the held hand 30° tips-down, and pulled on in 3 cm
   segments.
3. At step 489–490 the hand and drawer stopped dead, with the hand 0.161 m from where it grasped.
   The next 234 steps of pushing gained 1.8 mm.
4. The release worked: `open_gripper` took 18 steps and the reading went 0.27 → 0.95. The 7 cm
   retreat and the 12 cm raise both reached their targets.
5. Segmentation at step 807 found the middle handle 0.1498 m from its start.
6. **The wine bottle was pushed over by the opening drawer between steps 447 and 480.** It lay
   between the drawer front and the stove until the end, the same thing that happened in episode
   0002.

## Camera model I used for positions read from images

agentview pose from `trace/calls/call-000005-sam3-segment-text/input.json`: position (1.3186, 0, 0.6984),
quaternion wxyz (−0.3048, 0.6380, 0.6380, −0.3048); fx = fy = 618.04, cx = 400, cy = 256. In
`robot_base` the camera axes are x_cam = (0, 1, 0), y_cam = (0.628, 0, −0.778), z_cam = (−0.778, 0,
−0.628). Check: the middle handle (0.4265, −0.1515, 0.11) projects to (312, 196), and its mask box is
(297–321, 177–215). Back-projected positions (table at z ≈ 0, ±1–2 cm):
- **Wine bottle**: front base point (365, 271) → (0.495, −0.061). It is about 26 px ≈ 0.045 m wide,
  so its axis is at about **(0.476, −0.060)**. The cork top at v ≈ 192 gives **z ≈ 0.150**
  (my episode-0002 reading was 0.155). The shoulder is at about z 0.085–0.10.
- **Bowl**: about (0.60, 0.00), radius ≈ 0.054. **Plate**: about (0.73, −0.015), radius ≈ 0.07.
  **Cream-cheese box**: about x 0.60–0.645, y 0.11–0.155.
- **Stove**: its near edge is at x ≈ 0.516 over y 0.099–0.289.
- **Wine rack base**: its right edge runs from (0.57, −0.116) to (0.76, −0.10).
- **Drawer x extent**: in XXQS (step 807, drawer open) the lowest point of the drawer front is at
  (≈385, 240). On the face plane (y ≈ −0.025) with the middle layer's bottom at z 0.075–0.08, that
  gives a **front corner at x ≈ 0.50–0.51**. The bottle (x 0.453–0.498) is therefore inside the
  drawer's x range. The closed face is at about y −0.175: the open handle's y50 (−0.0017) minus its
  measured travel (0.1498), minus about 2.5 cm from the bar to the face. That puts the bottle's −y
  side (−0.0825) about **9 cm** in front of the closed face.
- **Free spot (0.61, 0.25)**: it projects to (557, 322), which is empty table in 3H2D. It is 7 cm
  from the stove's near edge and 7 cm from the cheese box, once the bottle's radius is allowed for.

## Call by call

| call | tool | steps | t (s) | asked | what happened (steps.csv, program-result.json, images) |
| --- | --- | --- | --- | --- | --- |
| 0–2 | metadata, state, context | – | 0 | – | start EE (0.4515, 0, 0.2613), q (0, 0.9996, 0.0002, −0.0284), gripper 0.968, 1990 steps left; joints (0, −0.161, 0, −2.4446, 0, 2.2268, 0.7854) |
| 3–6 | `segment_text` + 3 clouds | – | 0 | handle masks | sam3 ok, 5 candidates (FNT4). Kept: z50 0.183 (top, 0.633), 0.110 (middle, 0.574), 0.042 (bottom, 0.617). Middle x10 0.3749, y50 −0.1515: **identical to episode 0001**, so no shift. Junk: #3 (robot, 0.215), #4 (0.188) |
| 8 | `move_to_pose` settle | 1–5 | 0–0.25 | +3 mm | success, error 0.26 mm (tolerance 0.002) |
| 9 | lift | 6–37 | 0.25–1.85 | (0.3999, 0.06, 0.30) DOWN | success, 32 steps |
| 11, 13, 15 | tilt 30/60/90 | 38–102, 103–158, 159–233 | 1.85–11.65 | turn about base x | success, 65/56/75 steps, 0.46/0.62/0.56°; same as episode 0002 |
| 17, 19 | descend, pregrasp | 234–260, 261–292 | 11.65–14.60 | | success; pregrasp at (0.4012, −0.0478, 0.1100) |
| 22, 24, 26 | approach 6.5/3/0 cm | 293–331 | 14.60–16.55 | to y −0.1615 | success, 14/13/12 steps; stopped 6.6 mm short, at (0.3997, −0.1549, 0.1061) |
| 29 | `close_gripper` | 332–345 | 16.55–17.25 | close | success; reading 0.168. 9LMF: the middle bar between the closed fingers. LWRF: bottle standing beside the hand |
| 33, 36 | level pulls 4 cm | 346–361, 362–376 | 17.25–18.80 | y +0.04, +0.08 | success, 16/15 steps; y −0.1157, −0.0765 (gains 0.0398, 0.0392); grip 0.176, 0.179. 7NDP: drawer ≈ 8 cm out; bottle standing just in front of its front corner |
| 40, 43 | pitch 15°, 30° | 377–406, 407–447 | 18.80–22.35 | turn about the grasp point | success, 30/41 steps; EE stayed at y −0.0747/−0.0741, z 0.105; 0.58°/0.66°; grip 0.171/0.188. Q64N, 84FR: bottle standing, untouched (drawer 0.081 out). RPM8/FZVH (hand camera): bottle upright, a few cm to the side of the view |
| 47 | pitched pull 3 | 448–465 | 22.35–23.25 | +3 cm | success, 18 steps; y −0.0448 (gain 0.0293), grip 0.197. **2JFM (step 460, drawer 0.108 out): the cork has moved toward +y. TZHG (465, 0.111): bottle still standing but leaning toward +y. XTV3: bottle close in front of the hand camera** |
| 50 | pitched pull 4 | 466–481 | 23.25–24.05 | +3 cm | success, 16 steps; y −0.0155 (0.0293), grip 0.206. **XCZV (480) and 6S46 (481): the bottle is down, its neck raised toward the stove and the hand. NH4W, VXPZ: the cork fills the hand camera from a few cm away** |
| 53 | pitched pull 5 | 482–602 | 24.05–30.10 | +3 cm | **timeout, 121 steps.** EE y per step: 3.6, 3.5, 3.0, 2.7 mm (steps 485–488), then 1.9 mm (489), then 0 (490). y 0.0056 at step 489 and 0.0058 at step 602. dq3 flipped from +0.040 to −0.021 at step 489. The hand turned about 0.5° tips-up by step 505. Joint targets ran ahead by 0.024 (q3) and 0.016 (q5) rad at zero velocity. Grip reading 0.206 → 0.232. CRBZ (500), J6D4 (602): bottle flat between the drawer front and the stove's left edge, cork against the stove |
| 56 | pitched pull 6 | 603–723 | 30.10–36.15 | +3 cm | timeout, 121 steps; y 0.0074 (**+1.6 mm**); hand 4.1° off (3.1° tips-up plus a twist); joint leads up to 0.071 rad (q3); grip 0.27. S6CT: bar still between the fingers |
| 58 | `open_gripper` | 724–741 | 36.15–37.05 | open | success, 18 steps; reading 0.270 → 0.950. While the fingers opened, the EE moved +1.9 mm in y (0.0072 → 0.0091). P6JT: fingers open around the bar |
| 60 | retreat 7 cm along the axis | 742–759 | 37.05–37.95 | (0.3989, 0.0698, 0.1366) | success, 18 steps, reached (0.4002, 0.07, 0.1371). HCZT: bottle lying as before |
| 63 | raise 12 cm | 760–807 | 37.95–40.35 | z 0.2571 | success, 48 steps. XXQS: drawer out, bottle lying, hand up and away |
| 66–70 | `segment_text` + 4 clouds | – | 40.35 | handle masks | Z97D: open middle handle #1 (0.562) at x50 0.4217, y50 **−0.0017**, z50 0.1099, so moved **0.1498**. Top handle repeated at y50 −0.1530 (−0.1526 at step 0). Candidate #4 (0.161) is the whole drawer box |

## Where the episode stopped getting closer: call 53, step 489–490 (t = 24.45–24.50 s)

The EE stopped at y = 0.0056, a held displacement of 0.161 m. The stop was abrupt, from 3.5 mm per
step to 0 within three steps, so the drawer or hand met something rigid. Everything after it was
pressing (calls 53 and 56: 234 steps, +1.8 mm, the hand twisting up to 4.1°) and then the release.

What stopped it, and what the record says:
- **(a) The end of the drawer's travel.** For: a rigid stop. The tips-up turn at the stop was small
  (≈0.5°, against 2.2° in episode 0002), which fits a resisting force at the bar itself. Against:
  nothing in the record gives the drawer's range.
- **(b) The fallen bottle wedged between the drawer front and the stove.** For: the bottle was down
  by step 480–481, and the stop came 8 steps later. In J6D4 and XXQS it lies across the gap between
  the drawer front (face at y ≈ −0.02) and the stove's left edge (y ≈ 0.10). That gap (≈0.12 m) is
  shorter than the bottle (≈0.15 m). In episode 0002 the stop at step 397 came while the bottle was
  tipping (4LCZ, step 400). Against: a lying bottle can also simply rest there, and the two stops
  were at different openings (0.143 and 0.161 m).
- **(c) The hand against the stove** (my episode-0002 hypothesis). Pitching the hand raised its
  lowest corner to about z 0.046, and the turn at the stop was small. I give it less weight now.

The record does not decide between (a) and (b). Episode 0003 got 1.8 cm further than episode 0002.

## Other things the record shows

- **The bar slipped or the reading drifted while pitched.** The reading rose from 0.168 (grasp) to
  0.206 at the stop and 0.27 after call 56. The segmented handle travel (0.1498) is 1.1 cm less than
  the hand's (0.161). Either the bar slid toward the fingertips, or the two measures differ by that
  much. The grasp held throughout.
- **A timed-out segment means a stopped drawer.** Call 53 gained 2.1 cm and then pressed for about
  110 steps. Call 56 gained 1.6 mm in 121 steps. `max_steps=45` gave 121 steps again.
- **`open_gripper` works with closed fingers.** It took 18 steps and the reading reached 0.95, so
  episode 0002's `set_gripper` problem is solved.
- **Same start every time.** The start state, the handle numbers and the scene layout in 3H2D are
  the same as in episodes 0001 and 0002.
- **Hand size against the cabinet.** With the hand pointing down (DOWN), the fingers open along base
  y. That follows from `tilted(90)` (DOWN turned about base x) holding the horizontal bar with
  vertical fingers. The hand housing is about 0.2 m long along the finger travel. Over the bottle
  (y −0.06) with DOWN it would reach y ≈ −0.16 at z ≈ 0.17–0.23. That overlaps the top handle's +x
  end (x up to ≈0.454, y −0.145 to −0.17, z ≈ 0.183) by about 1–1.5 cm, so a bottle grasp needs the
  hand turned 90° about the vertical.

## The monitor: what each parameter comes from

- **Goal.** The middle-handle candidate (z 0.085–0.135, x 0.36–0.48, y −0.20 to 0.06, at least 20
  points, largest extent ≤ 0.16) must be at least **0.145 m** along +y from its first closed
  observation. The reference is taken only within 2 cm of −0.1515. The gripper must also be open
  (commanded ≥ 0.5, reading ≥ 0.8) and the EE at least 0.06 m from the handle. Two checks in a row
  give `supported` and `declare_done`, and the host's forced check after the 10-step hold must agree.
  - Why 0.145: episode 0002 is the only episode known to be completed, and it stopped at a held
    displacement of 0.143. In episode 0003 the segmented travel was 1.1 cm *less* than the hand's.
    So 0.145 by segmentation is at least what episode 0002 reached, assuming more open is still
    open.
  - Below 0.145, or with the hand at the handle, the monitor says `unknown`. With the hand clear and
    the opening ≤ 0.03 m it says `not_supported`.
- **Stability of segmentation.** The top handle was segmented at steps 0 and 807 with centres 0.4 mm
  apart. That is why 0.05 m counts as "displaced" and 0.01 m as progress.
- **Pull band.** The EE stayed at x 0.3989–0.3997 and z 0.1026–0.1054 throughout episode 0003's
  pull. The bottle grasp is at x ≈ 0.476 and the carry at z > 0.2, so the bands 0.35–0.45 and
  0.07–0.15 separate the two.
- **Stall.** After step 490 the EE moved 0.2 mm in 112 steps, while a normal 20-step window of a
  pull moves 2.9–4.0 cm. So the threshold is < 1.5 mm and < 1° between two checks, while pulling,
  with EE y ≥ −0.035. The y limit excludes the pitch moves, which turned 15° in 30–41 steps with the
  position held at y −0.074. A stall gets `cancel`, which cuts the press from ≈110–230 steps to
  20–40.
- **Bottle.** Standing it is ≈0.045 m wide, 0.15 m tall and centred at z ≈ 0.07; lying it is ≈0.045
  m high and ≈0.15 m long. That gives:
  - upright: z extent ≥ 0.08 and centre z ≥ 0.045;
  - lying: z extent ≤ 0.07, centre z ≤ 0.045, horizontal length ≥ 0.08 and at least twice the width
    (the bowl and plate are round);
  - handled: EE within 0.06 m horizontally and EE z ≤ 0.32.

  The candidate closest to the last bottle position (within 0.08 m) is preferred.
- **Bottle in the drawer's path.** The path region is x 0.28–0.56, y −0.19 to 0.06. It only counts
  while pulling with EE y ≥ −0.09: the bottle stood untouched with EE y −0.074 and was being pushed
  by −0.047.
- **Schedule.**
  - Two features per check against 200 monitor requests per episode, so `every_n_steps = 20` and
    `max_requests = 98` each. About 1350 steps are expected, roughly 68 checks.
  - `max_age_s = 3.0`: one segmentation took 0.42–0.48 s.
  - `confirm_hold_steps = 10`: the EE settled within 7 steps after `open_gripper`.
  - `progress_window_steps = 40`: two checks.

## Images I relied on

| file | check | step | call | what I see | result of the action |
| --- | --- | --- | --- | --- | --- |
| ep3 `media/keyframes/000001-before-move-to-pose/agentview.png` | 3H2D | 0 | 8 | start scene: cabinet with three handles, wine bottle standing just right (+y) of the middle/bottom handles and in front, bowl, plate, cheese box, stove | settle: success |
| ep3 `media/overlays/sam3-000001-camera-agentview.png` | FNT4 | 0 | 3 | masks on the three handles (scores 0.633/0.574/0.617) and two junk masks | segment_text ok, 5 candidates |
| ep3 `media/keyframes/000038-after-close-gripper/agentview.png` | LWRF | 345 | 29 | hand at the middle handle; bottle standing | close: success, reading 0.168 |
| ep3 `media/keyframes/000038-after-close-gripper/robot0_eye_in_hand.png` | 9LMF | 345 | 29 | middle bar between the closed fingers, the other two bars at the sides | same |
| ep3 `media/keyframes/000043-after-move-to-pose/agentview.png` | 7NDP | 376 | 36 | drawer ≈ 8 cm out; bottle standing just in front of its front corner | level pull 2: success, gain 0.0392 |
| ep3 `media/keyframes/000047-after-move-to-pose/agentview.png` | Q64N | 406 | 40 | hand pitched 15°; bottle standing | pitch-15: success, 0.58° |
| ep3 `media/keyframes/000048-before-move-to-pose/robot0_eye_in_hand.png` | RPM8 | 406 | 43 | bottle upright (horizontal in this rolled view), cork near the bars; three bars | – |
| ep3 `media/keyframes/000051-after-move-to-pose/agentview.png` | 84FR | 447 | 43 | hand pitched 30°; bottle standing, drawer front close to it | pitch-30: success, 0.66° |
| ep3 `media/keyframes/000051-after-move-to-pose/robot0_eye_in_hand.png` | FZVH | 447 | 43 | bottle upright beside the view axis | same |
| ep3 `media/keyframes/000053-step-0460/agentview.png` | 2JFM | 460 | 47 | cork displaced toward +y: the bottle is being pushed | pull 3: success, gain 0.0293 |
| ep3 `media/keyframes/000054-after-move-to-pose/agentview.png` | TZHG | 465 | 47 | bottle standing but leaning toward +y against the drawer front | same |
| ep3 `media/keyframes/000054-after-move-to-pose/robot0_eye_in_hand.png` | XTV3 | 465 | 47 | bottle large and close across the top of the view | same |
| ep3 `media/keyframes/000056-step-0480/agentview.png` | XCZV | 480 | 50 | bottle down, neck raised toward the stove | pull 4: success, gain 0.0293 |
| ep3 `media/keyframes/000056-step-0480/robot0_eye_in_hand.png` | NH4W | 480 | 50 | cork facing the hand camera a few cm away | same |
| ep3 `media/keyframes/000057-after-move-to-pose/agentview.png` | 6S46 | 481 | 50 | bottle down between the drawer front and the stove | same |
| ep3 `media/keyframes/000058-before-move-to-pose/robot0_eye_in_hand.png` | VXPZ | 481 | 53 | cork fills the left of the frame; bar between the fingers | – |
| ep3 `media/keyframes/000059-step-0500/agentview.png` | CRBZ | 500 | 53 | bottle flat on the table, cork at the stove's left edge; hand over the stove's edge | pull 5: timeout, stop at step 489–490 |
| ep3 `media/keyframes/000065-after-move-to-pose/agentview.png` | J6D4 | 602 | 53 | same; drawer out | same |
| ep3 `media/keyframes/000073-after-move-to-pose/robot0_eye_in_hand.png` | S6CT | 723 | 56 | bar still between the fingers; dark bottle shape at the left | pull 6: timeout, +1.6 mm |
| ep3 `media/keyframes/000076-after-open-gripper/robot0_eye_in_hand.png` | P6JT | 741 | 58 | fingers open around the bar | open: success, 0.95 |
| ep3 `media/keyframes/000078-after-move-to-pose/agentview.png` | HCZT | 759 | 60 | hand backed off over the stove; bottle lying as before | retreat: success |
| ep3 `media/keyframes/000083-after-move-to-pose/agentview.png` | XXQS | 807 | 63 | last frame: middle drawer out ≈ 15 cm, bottle lying between the drawer and the stove, hand up and away | raise: success |
| ep3 `media/overlays/sam3-000002-camera-agentview.png` | Z97D | 807 | 66 | mask on the open middle handle (0.562), a mask over the whole drawer box (0.161) | segment_text ok; handle moved 0.1498 |
| ep2 `media/keyframes/000051-before-move-to-pose/agentview.png` | KRPZ | 390 | 47 | drawer ≈ 12 cm out; bottle standing but cork displaced toward +y | (call 47: timeout, stop at step 397) |
| ep2 `media/keyframes/000052-step-0400/agentview.png` | 4LCZ | 400 | 47 | bottle tipping toward +y, neck against the hand | same |
| ep2 `media/keyframes/000053-step-0420/agentview.png` | LWJN | 420 | 47 | bottle lying between the drawer front and the stove | same |
| ep2 `media/keyframes/000103-after-move-to-pose/agentview.png` | KM9K | 1127 | 65 | last frame: drawer out, bottle lying | raise: timeout |
| ep1 `media/keyframes/000015-after-move-to-pose/agentview.png` | NTZZ | 181 | 6 | last frame: scene unchanged, bottle standing, drawers closed | reorientation: timeout |

The check codes are the ones I read in the strips this session. They differ from the codes I quoted
for episode 0002 last session, so the export seems to have been redone.

## What I could not tell from the record

- Whether episode 0003 counts as completed. The record does not give the drawer's joint position or
  what opening the task needs.
- What stopped the drawer at step 489–490: the end of its travel or the fallen bottle wedged against
  the stove.
- Which part first touched the bottle: the drawer's front (most likely by my projection, front
  corner at x ≈ 0.50–0.51) or the hand (x ≈ 0.37–0.43 by my estimate). The positions come from
  projections good to 1–2 cm, and the hand's real outline is not in the record.
- Whether the lying bottle was pressed against the stove hard enough to matter (calls 53/56).
- Whether the bar slid in the fingers during the pitched pull, or whether the 1.1 cm between
  segmented and held travel is a measuring difference.
- Whether a top-down grasp on the bottle's neck will hold. Its mass and friction are not in the
  record, and no episode has grasped it.
- How the host's `center_xyz` and `extents_xyz` are computed (mean, median or box) and how
  segmentation edges affect them. My thresholds assume clouds as clean as the handle clouds of
  episode 0003.
- Whether the monitor's check counter runs per action or over the whole episode. The program's
  watch moves are 8 cm (≈30 steps) to be safe either way.
