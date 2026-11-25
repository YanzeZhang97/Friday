# Notes of session 1 for "Put the bowl on the plate" (never run; written from one look at one start)

Everything below is a hypothesis: no record of this task exists. Positions are robot_base, metres.

## The one look (observation/)
- Table z -0.011. Bowl: ring 39-40 mm (rim 0.051 above the table) around (0.59, 0.12), about 0.11 m across (agentview 70 px at
  1.0 m, f 618). Plate: cells -1..13 mm around (0.46, -0.045), about 0.13 m across; inner surface about 0.0, rim about 0.013.
- Wine bottle top 0.146 at (0.70, -0.03); cream cheese box flat (7-8 mm) at (0.54, 0.02); stove plateau 14-20 mm at x 0.30-0.50,
  y 0.12-0.30; cabinet top 0.215 at x 0.55-0.81, y -0.35..-0.18; wine rack up to 0.33 at x 0.27-0.50, y -0.31..-0.16.
- The arm at the start pose (hand 0.4515, 0, 0.2613) fills the cells over x 0.43-0.51, y -0.10..0.10 (0.27-0.46 high): the plate's
  middle reads as arm there. Rays from agentview pass under the arm, so the plate's mask itself should be whole.
- Finger axis: the hand camera shows the fingers left/right and image left is +y, so with DOWN they close along base y;
  yawed_down(yaw) closes along (sin yaw, -cos yaw). This decides the grasp turn (yaw = side +- 90). Not checked by a run.
- In this start the robot-side rim (side 180) is rejected: the stove's edge (0.025 above the table) lies within 0.006 m of the
  outer finger's spot. Side 90 (fingers along y, the start orientation) is expected: grasp near (0.59, 0.16, 0.022), set-down
  hand near (0.46, 0.0, 0.041), carry hand z about 0.23-0.33.

## The skill put_bowl_on_plate (program.py; the package's moves, looks and solver)
- Rim grasp from above, the fingers across the wall, hand point 0.018 below the rim. Assumed: the hand point (grip site) is
  about 1 cm above the fingertips (as the bottle neck at top - 0.03 and the drawer bar in the package records), the open gap is
  0.08 m, and a rim grasp of this bowl holds through a lift and a carry. The gripper reading on a thin wall is not known (a close on
  air read 0.05 in the bottle records), so "held" is decided by a look after a 0.05 m lift (the bowl's 85th percentile height
  risen 0.025 m), not by the reading.
- Before the close a gate look must see the bowl within 0.03 m and 0.025 m in height of the plan (85th percentile height and
  all-points centre, so a few finger pixels in the mask do not move it). Assumed: the 'bowl' mask does not take in much of the
  fingers. If every gate says "unseen", the thresholds BP_GATE_XY/Z are the first to read in the record (rec tries -> gate).
- Carry: the bowl's bottom 0.21 above the table at least (a standing bottle is 0.157 high) and 0.05 above what the frame's cells
  show along the way. The arm's own cells are left out by a rule (bp_arm_cell): near the hand, or near the base-hand line and at
  least 0.22 high. Forearm cells lower than 0.22 can raise the carry (harmless); a fixture higher than 0.22 under the base-hand
  line would be missed (the minimum still clears the cabinet top only when it is not on the way).
- Set-down: hand at the plate's centre plus the grasp offset, height = plate inner surface + (grasp height - table) + 0.008, so
  the bowl drops at most about 1 cm. The hand opens only when it stands at most 0.035 m above that target; otherwise the bowl is
  set down back at its origin (same rule) and the step fails. Then straight up 0.12 and to (plate x - 0.12, plate y, 0.30) so
  agentview sees the bowl.
- Every move is the package's `move` (move_to_pose, unchecked, stop_on_cancel). The checked planner is not used: carried requests
  went unanswered in whole runs of the other tasks (lessons.md 1), and the approach and carry stay above everything but fixtures.
- Scene moves: the other tasks' records show the scene moving the bowl and the bottle (steps 20-60, 220-260). Looks before the
  descent, at the gate, after the lift, at the carry start and over the plate restart or re-target; 3 pick attempts per execution.
- Candidates: up to `limit` sides that are clear (finger and hand zones beside the bowl and at the set-down) and reachable; at most
  40 solver calls per generation. Diagonal sides only when the four main ones are blocked.
- The package's shared skills are not taken (this task moves no bottle); its five hooks are defined and return nothing to do.
  A thing standing on the plate makes plate_free false and leaves no plan (no remedy offered).

## Facts and goal
- bowl_on_plate: bowl centre within 0.045 of the plate's, resting (p97 <= plate p95 + 0.09, p03 <= plate p95 + 0.035), not in the
  hand. The plate is the last "clean" measurement (bowl 0.10 m or more away) once the bowl is near it.
- Bowl vs plate masks are told apart by height spread (bowl p97-p03 >= 0.032; plate p95-p05 <= 0.028). Estimated, not measured:
  bowl about 0.045-0.05, plate about 0.015-0.025. If the plate is ever rejected as not flat, BP_PLATE_FLAT is the first suspect.

## Monitor (monitor.py, monitor_spec.json)
- Features 'bowl' and 'plate' (agentview), every 20 steps, 225 requests each.
- Declares when, on 2 checks in a row (one more per earlier declaration): bowl within 0.045 of the plate anchor (the last plate
  seen with the bowl 0.10 m or more away), resting, still (<= 0.012 m between checks), gripper reading >= 0.9 and commanded open,
  hand 0.05 above the bowl or 0.12 away. No anchor (bowl and plate never seen apart) means no declaration.
- Cancels: bowl_moved (the open hand going for a bowl that jumped), bowl_left_hand (commanded closed, hand >= 0.10, bowl resting
  low below it on 2 checks). The program looks after every cancel and decides; it never returns "cancelled".
- finish (bp_finish) sways joint 0 by 0.01 rad, 12 cycles of 2 x 20 steps, so the monitor can judge the bowl at rest.

## What the first records should be read for
- rec tries: plan side/yaw/margins, pre_d, gate (d, dz), reading after the close, held_check rise; carry z and way_top;
  bp-down_short; released reading; BP_STATE rejected sides; the monitor's last_declare detail and its goal detail per check.
- Expected (this start): pick at about step 300-450, release about 700-900, declared about 800-1100.
