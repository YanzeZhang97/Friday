# Notes of session 2 for "Put the bowl on the plate" (what I assumed and could not check without a run)

Positions are robot_base, metres. "r19-n" = evidence/r19-n.json (session 1's program, all five completed and declared 450-630).

## What the records and the looks show
- r19-1/2/4: side 180, carry way_top 0.016-0.023; r19-3/5: side 90, way_top 0.106-0.113 (something about 0.11-0.15 high near the
  bowl's way: a look-3-like bottle near the bowl). All released 0.0063-0.009 m short of the set-down, no change attributed.
- look-1 (new): the wine bottle stands ON the plate near (0.445, -0.065). In the heightmap its cells are covered by the arm's
  (0.39-0.46 high over x 0.43-0.51, y -0.09..0.06), so the old cells-based plate_free could read true or unknown, and session 1
  would have lowered the bowl onto the bottle. look-2: bottle in front of the cream cheese. look-3: bottle at (0.54, 0.062),
  0.087 m from the bowl and 0.148 m from the plate's centre.

## What changed (program.py, skill_model.json)
- The package's shared skills relocate_bottle and place_held_bottle are taken. Hooks:
  - task_bottles: standing bottles within bowl r + 0.035 + 0.025 (about 0.115) of the plate's centre; else, only when no
    grasp of the bowl is clear and reachable (bp_no_plan_now), standing bottles within 0.20 of the bowl or the plate.
  - task_place_spec: the table, region [0.31, 0.84] x [-0.29, 0.44], 5 cm grid, reach 0.40-0.80, no seeds, and the drawer
    task's set-down range as "similar" (a heuristic). The region is chosen so that the package's place_frame box equals
    bp_cells' common box (0.15..1.0, -0.45..0.6): one scene_cells read per observation instead of alternating boxes.
  - task_place_clear (required): >= 0.20 from the plate's and the bowl's centres, >= 0.13 from the bowl's way to the plate,
    not between agentview (1.319, 0) and the plate or the bowl when its 0.30 m/m shadow reaches them, not under the start
    pose's arm (x < hand + 0.07, |y| < 0.16), y >= -0.06 (cabinet). Expected places: (0.76, -0.04) or (0.51-0.71, 0.31-0.41).
  - task_predict: bottle_in_hand false. The bowl skill reads `moved` (the package predicts it).
- New required condition put_bowl_on_plate.set_down_clear (segmentation, not cells). plate_free now leaves out the cells of
  standing bottles and emptied origins; side_clear / candidates leave out emptied origins (predicted after a relocation).
- Execution guard: at the carry height a look with the bottle prompt; a standing bottle within the clearance of the plate's
  centre sends the bowl back to its origin (never on top of a bottle).
- The wine bottle's changes now come from the package's compute_changes (explains a relocation); the cream cheese as before.
- No bowl skill opens the gripper while a bottle is in the hand (hand_ready, bp_execute, bp_pick, bp_finish).
- plate geometry: points > 0.035 above the mask's median are left out first (a bottle's edge in the plate mask).

## Assumptions not checked
- A1 bottle_view sees the bottle on the plate as standing (z10 <= 0.06 with its bottom on the plate at about 0.0).
- A2 the plate's mask with the bottle on it stays flat after the cut, and its centre is within about 2 cm of the true one.
- A3 relocate_bottle from the plate: the set-down on the table releases at grasp height - 0.004 (the package's level rule), so
  the bottle's bottom is about 5-7 mm above the table at release (it stood on the plate, about 1 cm higher). I assume a 5-7 mm
  drop leaves it upright. Not tried in any record. If a run shows a wobble/topple here, this is the first thing to change
  (a task-side set-down with contact stepping, or a place spec whose surface lets set_down_raised apply).
- A4 the checking planner answers the approach/carry/descent here as in the drawer runs (curobo; never used by this task yet).
- A5 a place satisfying all rules exists in every start (true for the three looks by my hand calculation).
- A6 the 0.115 clearance keeps look-3-like starts without a relocation (0.148 m there); a bottle at 0.115-0.20 from the plate
  with a clear side is left where it is (session 1 behaviour).

## Monitor (monitor.py, monitor_spec.json)
- Three features (bowl, plate, bottle 'wine bottle'), every 30 steps, 150 requests each (3 x 150 = 450 covers 4490 steps).
- bowl_left_hand only after the close was latched at the bowl (hand within 0.10 xy, at most 0.05 above its top): session 1's
  rule would have cancelled the bottle's carry (gripper closed, the bowl low on the table, the hand high).
- goal supported also needs the bottle feature answered and no lying bottle-like candidate (score >= 0.5, p05-p95 height
  <= 0.07, span >= 0.12, p95 <= 0.10) on this or the previous check. Event bottle_lying, no cancel.
- Declaration as session 1 otherwise: 2 supported checks (60 steps), hold 10, confirm.

## What the next records should be read for
- trace: set_down_clear status and evidence at search 0 (the bottle's distance); relocate pool, rejected "task" reasons;
  validation verdicts; the relocation's release_dz/place_at and whether the bottle stood (placed confirmed, changes []).
- put_bowl: bottle_check verdict at carry start; sides; the monitor's last_declare detail (bottle_seen, bottle_lying).
- Expected: look-1-like starts declare at about 1600-2000; others as r19 (450-650 plus the slower 30-step checks).
