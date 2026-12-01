# Notes of session 3 for "Put the bowl on the plate" (what I assumed and could not check without a run)

Positions are robot_base, metres. "e1-x" etc. = evidence/b20F-e1-x.json; d01, d1-0028 likewise. "d1..d3" = observation/d1..d3.

## What the 17 runs of session 2's hand-over show (all declared done; feedback.md: completed in all)
- No relocation, put_bowl_on_plate alone (11 runs): e1-x/y, e2-x/y, e3-x/y, e4-x/y, e5-x/y, d1-0028; declared 460-760.
  Carry way_top 0.10-0.15 (a bottle near the bowl's way) in e1-x/y, e2-x/y, e3-y, e5-y, d1-0028; 0.014-0.015 (nothing near
  the way) in e3-x, e4-x/y, e5-x. Sides: 180 (e1, e2 after a first try whose descent did not reach, e4, d1-0028, e3-x),
  90 (e3-y, e5-x/y).
- relocate_bottle -> put_bowl_on_plate (6 runs): e1-z..e5-z, d01: the bottle stood on the plate, was set down at (0.76, -0.04)
  (d01: (0.56, 0.36)) and seen standing there; the bowl followed; declared 1720-2140. e2-z took side 135 on its second try.
- Every step was judged as_predicted, no revision; the monitor asked for nothing but the two declare_done of each run
  (e5-z: one event without a name at 900, no request). The bowl was released 3.7-8 mm short of its target after a descent that stopped
  (controller_failed), i.e. resting on the plate. No change of the cream cheese or of the bottle was attributed to the robot.

## The looks d1..d3 (where the runs that count are said to resemble)
- The bottle stands in front of the cream cheese: top 0.147 at x 0.70-0.72, y -0.04..0.00 (d1 about (0.715, -0.015),
  d2 (0.715, -0.03), d3 (0.70, -0.005)); the cream cheese (7-8 mm) at x 0.51-0.61, y -0.03..0.06; the bowl (ring 38-40 mm)
  around (0.605-0.62, 0.107); the plate around (0.455, -0.045); the stove edge at x 0.50, y >= 0.10.
- The bottle is 0.15 m from the bowl and 0.26 m from the plate: set_down_clear holds (clearance about 0.115), task_bottles
  offers it only when no side of the bowl is clear and reachable (bp_no_plan_now). By my hand calculation side 180 is clear in
  d1/d3 (outer finger spot 0.04 m from the stove's first cell), blocked by the stove in d2 (0.026 m), then side 90 is taken
  (as e3-y/e5-x/e5-y). Side 270 is blocked by the cream cheese (0.018 m above the table at the outer finger spot). The bowl's
  approach, carry (bowl bottom >= 0.21 above the table) and the watch pose stay 0.13 m or more from the bottle.
- So I expect these starts to run like e3-x/e4-x: put_bowl_on_plate alone, declared at about 450-750.

## What changed (program.py, skill_model.json); the monitor is unchanged
- bp_candidates returns one binding: the first clear and reachable side of bp_side_order (with want 1 in bp_plan). Under the
  guided ordering this is the binding the planner took in every run (the conditions the planner checks are computed with the
  same cells, skips, seed and cache as the plan, so the first plan holds or none does). Under the ordering `neutral`
  (skill_guide.md section 5: candidates in an arbitrary fixed order) a side no record took (0, 270, 225, ...) could otherwise be
  chosen. Fewer solver calls in the search too.
- BP_SIDES: 135 moved before 270 and 0 (135 placed in e2-z; 270, 0, 225, 45, 315 never tried). Only matters when 180 and 90
  are both blocked or unreachable; the pick's retries follow the same order.
- skill_model.json: the side order in `does` and `parameters.side`; the 17 runs added as support of the effect bowl_placed
  (no condition got records: a required condition that is often unknown would only weigh more against its sequence).

## Assumptions not checked
- A1 The counted starts resemble d1..d3 (bottle in front of the cream cheese). If the bottle stands on the plate, the six
  z-runs are the reference; if near the bowl's way, the e1/e2/e3-y runs.
- A2 With the bottle in front of the cream cheese, agentview's 'cream cheese' mask may be partly hidden by the bottle; it is
  the same at every observation (nothing moves the bottle), so `changes` stays empty. If it flickers (seen / not seen), the
  account says unknown for the first requirement; nothing the planner decides reads it after the goal holds.
- A3 The neutral ordering of relocate_bottle / place_held_bottle (pool skills of the package) takes any place that passed
  task_place_clear and the package's required checks; not changed here (the package is frozen).
- A4 One binding does not cost a needed alternative: after a failed put_bowl_on_plate, bp_side_order puts the failed side last,
  so the next search offers another side; bp_pick itself tries other sides within an execution (3 attempts).

## What the next records should be read for
- trace: put_bowl_on_plate's single candidate (side, yaw, clearance text) at search 0; task_bottles empty (no relocation pool)
  in d-like starts; set_down_clear evidence (nearest bottle about 0.26 m).
- put_bowl: tries, sides, carry way_top (expected 0.014-0.02 for d-like starts), short at the release, declaration step.
