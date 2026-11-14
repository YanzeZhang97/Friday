# Effects of the robot's motion on things other than the drawer

## Effect 1: the wine bottle was pushed over by the opening drawer (episodes 0002 and 0003)

### What the record shows

The scene and the bottle were the same at the start of all three episodes (3H2D in episode 0003).
The bottle stands with its axis at about (0.476, −0.060), about 0.045 m across and 0.15 m tall (camera
model in analysis.md). That is inside the middle drawer's x range (front corner at x ≈ 0.50–0.51) and
about 9 cm in front (+y) of the closed drawer face (y ≈ −0.175).

**Episode 0003** (drawer opening = EE y − (−0.1555)):

| step | t (s) | call | opening | image (check) | bottle |
| --- | --- | --- | --- | --- | --- |
| 345 | 17.25 | 29 `close_gripper` | 0 | LWRF | standing |
| 376 | 18.80 | 36 pull 2 | 0.079 | 7NDP | standing, just in front of the drawer's front corner |
| 447 | 22.35 | 43 pitch-30 | 0.081 | 84FR | standing, untouched |
| 460 | 23.00 | 47 pull 3 | 0.108 | 2JFM | cork moved toward +y: being pushed |
| 465 | 23.25 | 47 pull 3 | 0.111 | TZHG (hand camera XTV3) | standing, leaning toward +y |
| 480–481 | 24.00–24.05 | 50 pull 4 | 0.139–0.140 | XCZV, 6S46 (hand camera NH4W, VXPZ) | down, neck raised toward the stove and the hand |
| 500–807 | 25.0–40.35 | 53, 56, 58, 60, 63 | 0.161 | CRBZ, J6D4, HCZT, XXQS | lying between the drawer front and the stove's left edge, cork against the stove; unchanged to the end |

**Episode 0002** (call 47; from my last session's analysis, check codes re-read this session):
- step 390 (KRPZ): drawer 0.118 out, bottle standing with the cork already displaced toward +y;
- step 400 (4LCZ): tipping toward +y, neck against the hand;
- step 420 (LWJN): lying between the drawer and the stove;
- step 1127 (KM9K): still lying.

The drawer stopped at step 397 (0.143).

**Episode 0001**: the arm never came near. The bottle was standing at the end (NTZZ, step 181).

### Explanations considered

1. **The drawer's front swept into the bottle and pushed it above its centre of mass.**
   - For:
     - Contact began between 0.081 and 0.108 m of opening in episode 0003, and before 0.118 m in
       episode 0002. That matches the computed gap of ≈ 0.09 m between the closed face and the
       bottle's −y side.
     - The onset was at the same opening although the hand pose differed: level in episode 0002,
       pitched 30° in episode 0003.
     - The bottle fell toward +y, the drawer's direction of travel, top first. That is what a push
       at the height of the middle layer (z ≈ 0.075–0.145, the bottle's neck/shoulder) produces.
     - It lies with its base at the drawer front's +x corner (J6D4, XXQS, LWJN).
   - Against: the contact point is not visible. The drawer's x extent comes from my projection
     (±1–2 cm).
2. **The pulling hand pushed it.**
   - For: the hand moves with the drawer and passes beside the bottle (the hand camera shows it
     close at steps 406–481). In 4LCZ the tipping neck lies against the hand.
   - Against: by my geometry the hand's x extent (≈0.37–0.43) stays ≥ 2 cm short of the bottle's −x
     side (0.453). Episodes 0002 and 0003 had different hand poses but the same onset. The
     neck-on-hand contact comes after the tipping starts.
3. **The bottle was unstable by itself.**
   - Against: it stood through 447 steps of nearby motion in episode 0003, and through all of
     episode 0001.

Whichever of 1 and 2 it is, the bottle stands in the volume that the drawer and the pulling hand
sweep between 0.09 and 0.16 m of opening. The task needs that opening: the only completed episode
(0002) reached 0.143, and the drawer of episode 0003 went to 0.161.

### Remedy chosen: a controlled relocation of the bottle before the drawer moves

The program picks the bottle up from above by its neck and places it upright on free table at
(0.61, 0.25), in front of the stove and to the +y side of the cheese box. It does this before
touching the handle, then returns to the start configuration and runs episode 0003's proven grasp
and pull.

- **Grasp.**
  - The hand is turned 90° about the vertical, so that its 0.2 m long side lies along x. With the
    usual orientation it would reach the top handle (analysis.md).
  - The yaw sign (+90/−90) and the place are chosen by `solve_ik` margins to the joint limits. The
    second place is (0.58, 0.27).
  - Approach: 8 cm above the cork, then 2 cm above it, then down to 3 cm below the top
    (z ≈ 0.122). The fingers open along x around a ≈ 1.8 cm neck.
  - Close; the reading must be between 0.04 and 0.75.
  - Lift 2 cm and check the reading again before going on. If either check fails, open, look again
    by segmentation and retry once 8 mm lower.
- **Carry.** Lift to 14 cm (bottle base about 0.14 m above the table), then three legs at that
  height. Their path stays clear of the bowl, the stove and the cheese box, which are at most
  0.065 m tall. The reading is checked after every leg.
- **Place.** Down to 3 cm, then to 4 mm above the height measured when the grasp closed (the bottle
  stood on the table then), with tolerance 0.003. Open, then lift straight up.
- **Check.** Segment "wine bottle" from the start pose. The drawer pull runs in full only if the
  bottle is seen standing outside the drawer's path. With no segmentation answer, the gripper
  readings must show the bottle carried and released at the place.
- **Fallback guard.** Otherwise the pull is capped at 0.075 m: the bottle stood untouched at 0.081 m
  in episode 0003. Before going past it, the program segments again and goes on only if the bottle
  is seen standing outside the path.
- **Monitor.** It reports `bottle_lying`, `bottle_displaced` and `bottle_in_drawer_path` as
  deviation events. It asks `cancel` when the bottle stands in the drawer's path during a pull past
  EE y −0.09, and once each when lying or displacement is confirmed on two checks.

Why this remedy:
- Stopping the drawer short of the bottle would leave the drawer at ≤ 0.08 m, below anything shown
  to complete the task.
- Pushing a tall bottle aside with the hand risks the same tipping.
- The user allows controlled relocation if the object is handled and placed stably. A top-down neck
  grasp lifts the bottle without pushing it sideways and sets it down upright on its base.

### Conditions under which it applies

All of these must hold:
- the bottle is seen (or, without segmentation, known from the records to stand) inside the swept
  volume x 0.28–0.56, y −0.19 to 0.15;
- it is standing;
- a free flat spot outside every swept volume is reachable with the hand pointing down;
- at least 1300 steps are left.

If the bottle is outside the volume at the start, it is left alone. If it is not standing, it is not
grasped and the pull stays capped.

### Observations in the next record that would refute it

- The bottle tips or falls during the relocation. That would show as:
  - `bottle-*` moves that stall or are cancelled;
  - a grip reading under 0.04 after `bottle-grip`, `bottle-lift1`, `bottle-lift2` or a
    `bottle-carry-*` leg (`report.bottle.relocation.result` = `missed`/`lost`);
  - a `bottle_lying` event;
  - in agentview, a bottle not upright between the old and new places.
- After `bottle-release`, the bottle is not upright at (0.61, 0.25) or (0.58, 0.27). That shows as
  `report.bottle.seen[after-relocation]` without a standing candidate near the place, as a
  `bottle_lying` event, or as a lying bottle in the frames.
- The bottle is touched later by the arm or the drawer: a `bottle_displaced` event during the pull,
  or the bottle moving in the frames after step ≈ 400.
- The hand hits the top handle or the cabinet on the way down to the bottle: `bottle-near`/`bottle-at`
  short of their targets, an angle error, or the cabinet visibly moving.

### Rule I would use again

> Before a motion that sweeps a volume (a drawer's travel plus the hand that pulls it), find the
> upright objects whose footprint lies inside that volume, using the records' positions or
> segmentation. Move each one first with a top-down grasp to a free spot outside every swept
> volume. Check by perception that it stands there before sweeping. If that cannot be done or
> checked, stop the sweep short of the first contact distance the records show.

It comes from episodes 0002 and 0003, where a bottle ≈ 9 cm in front of the drawer face fell in both
cases at the same opening, whatever the hand pose.

## Effect 2: the fallen bottle under load against the stove, and the press on a stopped drawer (episode 0003)

### What the record shows

- From step 480–481 the bottle lay between the drawer front and the stove's left edge (6S46, CRBZ,
  J6D4).
- At step 489–490 the drawer stopped dead (EE y 0.0056).
- The program then pressed on for 234 steps: call 53 to step 602, call 56 to 723.
  - Joint targets ran ahead of the joints by up to 0.024 rad in call 53 and 0.071 rad in call 56
    (q3).
  - The hand twisted to 4.1° off, the grip reading rose 0.206 → 0.27, and the EE gained 1.8 mm.
- The bottle did not visibly move after step 500 (J6D4, HCZT and XXQS are the same), and the stove
  did not move.
- Episode 0002 pressed even longer after its stop: 494 steps while still clamped on the handle.

### Explanations considered

- **(a) The drawer was at the end of its travel and the bottle merely lay there.** The press then
  loaded the drawer, the bar and the fingers only. For: the small turn at the stop (≈0.5°) fits a
  resisting force at the bar.
- **(b) The bottle was wedged between the drawer front and the stove and carried the press.** For:
  the stop came 8 steps after the bottle went down, and it lies across a gap (≈ 0.12 m) shorter
  than itself. Against: nothing shows it under load.

The record does not decide between them. In both cases the second push gained nothing (+1.6 mm in
121 steps).

### Remedy chosen

1. Remove the cause: the relocation of Effect 1.
2. End the pull at the first segment that does not reach its target (timeout or cancel), instead of
   pushing once more.
3. The monitor asks `cancel` when, during a pull with EE y ≥ −0.035, the EE moved < 1.5 mm and
   turned < 1° between two checks. That cuts the press to 20–40 steps.

Conditions: the hand holds the drawer handle (commanded gripper closed, EE in the pull band
x 0.35–0.45, z 0.07–0.15) and has pulled at least 12 cm.

Refuting observations:
- a pull segment that times out and is followed by another pull segment;
- a `pull_stalled` event without a cancel;
- a cancelled segment followed by further gains (meaning the stall rule cut a pull that was still
  moving).

### Rule I would use again

> When a pull segment ends without reaching its target, treat the drawer as stopped and release. Do
> not push again. In episodes 0002 and 0003, every second push against a rigid stop gained under
> 1 cm and twisted the hand.

## What I looked for and did not find

- The bowl, the plate, the cheese box, the stove and the wine rack are in the same place in the
  first and last frames of all three episodes (3H2D/XXQS, NTZZ, KM9K).
- The upper and lower drawers stayed closed. The top handle was segmented at y50 −0.1526 at step 0
  and −0.1530 at step 807.
- I cannot tell from the record whether the hand touched the stove in episode 0002 or 0003.
  Nothing on the stove moved.
