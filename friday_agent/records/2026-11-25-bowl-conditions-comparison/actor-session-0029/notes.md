# Notes: put the bowl on the plate (second preparation; nothing here was run)

## What changed from the frozen program, and why
- The three looks differ only in where the wine bottle stands. In look-1 it is on the plate,
  in look-2 it is in front of the cream cheese, and in look-3 it is against the bowl, about
  8 cm from the bowl's centre, between the bowl and the plate. The bowl (about (0.60, 0.115)),
  the plate (about (0.455, -0.065)), the cheese, stove, cabinet and rack did not move.
  The old program never looked for the bottle. In look-1 it would have lowered the bowl
  onto the bottle.
- New: the bottle is located (SAM3 "wine bottle", then fallbacks, checked by 3-D shape; a
  depth-only fallback catches anything over 6 cm tall standing on the plate). It is moved
  first when it stands within bowl R + r + 4 cm of the plate centre, within bowl R + r + 3 cm
  of the bowl centre, or when it alone blocks every rim grasp. At most 2 tries.
- Bottle move: top-down pinch of the neck 3 cm below the top, re-aimed from a close wrist look
  7 cm above the cork, with yaw chosen from {0, +-45, 90} deg by free room for the fingers and
  hand. Lift 2 cm and check the grip, then lift so its base clears the corridor by 5 cm. Carry,
  lower to 4 cm above the spot, servo, and lower to a 5 mm gap. Wait 8 steps, open, wait 12
  steps, rise 10 cm slowly. Any failure while it is held sets it back where it stood.
- The set-down spot is found on a 2 cm height grid from both cameras, arm left out. It needs
  only table-level points within 7.5 cm, nothing above table+13 cm within 12 cm, a seen,
  table-level footing, room from the plate and the bowl, and a reach of 0.40-0.72 m.
  Penalised: near the bowl-plate corridor, or within 21 cm of the bowl or plate. Up to 6 spots
  are tried, each checked by IK at the neck and at the spot.
- Bowl grasp: 12 rim directions (was 4), scored by points in an outer-finger box and a
  hand box at both the bowl and the plate, plus reach and 0.25/rad of wrist turn. In
  open scenes this still picks the +y rim (yaw 0), as the old cost did.
- r19-1's homing timed out. Its approach also needed 115 settle steps, and both moves had a
  90 deg wrist turn. The adapter repeats the last waypoint up to 120 times until every joint
  is within 0.01 rad. I assumed joint 7 lags its command, so it now gets a 2.5x slower pace.
  Homing now rises to 0.24 m, follows a straight line at height, then makes a small joint move.
- Multi-piece moves (rise/approach, carry up/over/down) are now one trajectory per straight
  piece. The adapter's joint-velocity codec clips per joint, so a lagging arm could cut corners.
- If anything still stands on the plate (8+ depth points inside the bowl's footprint), the
  bowl is not placed.

## Assumptions I could not check
- Hand geometry: eef = Panda hand frame + 0.10 m. The palm is about 4.2 cm above the eef;
  the hand reaches about 10 cm along the finger axis and 3-4 cm across. Boxes add margins
  (11.5 cm and 4.8 cm). With the neck pinch at top-3 cm, the cork is about 1.2 cm under the palm.
- Bottle: from the looks, its top is about 0.147 m in robot_base (about 16 cm tall). Body
  radius is about 2.3 cm, neck about 2 cm across, neck long enough that the pads (eef to
  about eef-1.6 cm) land on it. A neck pinch should read about 0.25 opening; a reading
  under 0.05 counts as missed or slipped.
- Wrist camera: about 5 cm off the gripper axis, looking down. From 7 cm above the cork, the
  cork and neck are in view and not hidden by the open fingers.
- Points of the arm: with the hand at home (0.45, 0, 0.26), the arm's points are above
  0.216 near the hand and above 0.28 elsewhere. Corridor scans stop at table + 0.235.
- The bottle's base is at the 3% height quantile of its agentview points. If a view from
  above is all there is, or the base is hidden, the base is the plate's or the table's height.
- Gaps: the bowl is released 1 cm above the plate (unchanged), the bottle 5 mm above the table.
- Thresholds of the old program (bowl size, plate size, 0.012 grip on the rim) are kept.

## Known risks
- A bottle's neck aimed more than about 2 cm off across the fingers could be pushed and tilted
  before the fingers close. The close look and the servo should keep this below 1 cm.
- If SAM3 finds no bottle and nothing tall stands on the plate, a bottle against the bowl is
  not moved. The rim grasp then only avoids its points.
- A bottle knocked over cannot be stood up again. If it lies on the plate, the bowl is not placed.
- Step use guess: bottle move plus homing about 900 steps, bowl about 700. The limit is 4500.
