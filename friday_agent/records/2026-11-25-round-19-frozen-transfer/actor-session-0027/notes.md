# Notes: put the bowl on the plate (not run; nothing here was checked in an episode)

## What the program does
1. Reads the state at reset: home joints, base frame, control period (from
   `libero.get_controller_metadata()`, falling back to 0.05 s).
2. Localizes the bowl and the plate with `segment_text` in agentview. It merges in the wrist-camera
   mask when that mask agrees within 6 cm. Each candidate is checked by its 3-D geometry:
   - bowl: rim 3-14 cm above its lowest point, rim radius 3-11 cm
   - plate: no more than 4.5 cm tall, 7-30 cm across, more than 6 cm from the bowl
   - a plate with red stripes gets a bonus
   It records the bowl's rim centre, radius and top, and the plate's centre and the height of its
   centre surface.
3. Chooses one of four rim sides (+y, -y, -x, +x) for a top-down pinch. It counts depth points in
   boxes where the outer finger and the hand would be, both at the bowl and at the plate, and
   penalizes a crowded side, a long reach, and a 90-degree wrist turn.
4. Approaches above the tallest obstacle seen on the way and descends vertically. At 4 cm above the
   rim it corrects its position from the measured hand pose. It goes down to rim top - 8 mm, closes,
   then lifts 2 cm and 4 cm. After each lift it checks the finger opening (a reading under 0.012
   means nothing is held, so it opens, rises and retries).
5. Carries the bowl with its bottom at least 10 cm above the table and 4 cm above the tallest
   obstacle in the bowl-to-plate corridor. Over the plate it corrects its position again, lowers the
   bowl to about 1 cm above the plate's centre surface, waits, opens, rises 12 cm and goes home.
6. Re-localizes the bowl. A bowl centre within 6 cm of the plate centre counts as done. Otherwise it
   retries, up to 3 attempts, while more than 900 steps remain and the bowl still looks upright.
All motion uses hand-built minimum-jerk `Trajectory` objects (as the release examples build
`Trajectory` by hand) through `solve_ik` waypoints along straight Cartesian lines. Speeds are 0.03
rad/tick free and 0.006-0.018 rad/tick while holding or near contact.

## Assumptions I could not verify
- **Finger axis.** At the reset orientation, quaternion about (0, 1, 0, 0), the fingers open along
  base y, i.e. the hand y axis. This comes from the wrist image: the fingers appear left and right
  at the bottom, and image-right is base -y. `down_quat(pi/2)` turns them to base x. If this is
  wrong, every rim pinch is rotated 90 degrees and will push the bowl instead of pinching it.
- **Fingertip depth.** The fingertip pads end about 2 cm below the published end-effector point
  (robosuite Panda: pads at 0.100-0.116 m and the eef body at 0.097 m from the gripper base).
  Grasping at rim top - 8 mm therefore puts the pads about 1-2.7 cm down the wall. A different
  offset changes the pinch depth.
- **Scene sizes from the one observation.** Table top at z ≈ -0.011 m in robot_base. Bowl about
  0.11-0.12 m across with its rim about 5 cm above the table. Plate about 0.13-0.14 m across, its
  centre about 1 cm above the table. The thresholds above assume these sizes.
- **Grasp check.** A rim pinch reads above 0.012 opening (wall thickness / 0.08), and an empty close
  reads near 0.
- **Executor.** It accepts hand-built `Trajectory` objects with `collision_aware=False`, as the
  release examples do. No `check_motion` or cuRobo is used, so no motion is checked against the
  scene. Collisions are avoided only by the clearance boxes, the corridor heights and vertical
  approaches.
- **Robot points.** At home the robot's own points lie above the z ranges used for obstacles (the
  fingertips are near z = 0.24; obstacle boxes stop at table + 0.22 or table + 0.235).
- **Placement test.** The success test needs the bowl resting on the plate (contact, above it). The
  program aims the bowl centre at the plate centre, offset by the measured hand-to-bowl offset at
  grasp time.
- **SAM3 prompts.** "bowl" and "plate" find the right objects; the fallback prompts were not tried.

## Known risks
- If the bowl is pushed while the gripper closes, the carried offset is off by up to about 1 cm.
- A rim-held bowl may tilt; it is released about 1 cm above the plate, so it drops a little.
- Monitors that cancel actions are not handled specially. Each later step starts from the measured
  state, and the grasp and placement are re-checked from measurements.
- The step use per attempt is estimated at about 700-1000 ticks of the 4500, unmeasured.
