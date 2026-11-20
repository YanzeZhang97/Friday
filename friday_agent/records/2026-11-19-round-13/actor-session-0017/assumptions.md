# Assumptions of the hand-over (session 0017)

Read against the runs of the session-0016 hand-over: drawer 0074-0080, bottle 0081-0092 (all compact evidence, bundles G and Q).
**verified** = a record shows it (named); **hypothesis** = the records agree, none shows it. A1-A24 as in sessions 0013-0015.

## Earlier assumptions against the new runs (status only)
- **A25 (close only on positive evidence).** Confirmed. **verified**: bottle 0084 (the start of 0072): the gate before the close did not give `present`. The relook from above (gate relook-0, step 323) saw the bottle at a new spot. No close; the step failed at 573; search 1 rebound at (0.3539, -0.0398); declared at 1370 (predicted 1350-1420). 0088/0089/0091: relook-0 at steps 326-328; no close; declared at 1390. Every account has "closes at an invalid target: 0", and grasp_valid_at_close is "held" in all 19 runs.
- **A26 (hand camera).** Partly confirmed. **verified**: drawer 0078 gate pre-close-0 (step 286): "nothing at the binding in either camera; the hand camera s[aw a bottle at a new spot]", so the verdict was moved and no close was sent. The hand camera has not yet given a `near` verdict in any record (open).
- **A27 (a sighting before the hand came near means the scene moved it).** Confirmed. **verified**: drawer 0080: the other bottle went (0.5604, 0.3503) -> (0.7591, 0.3491). The change was recorded "by scene ... seen at ... by the look pre-c[lose]". Monitor `bottle_displaced` at 300 with no cancel; relocate_bottle as_predicted; account complete; declared at 1470.
- **A28 (moved only at an unknown spot).** Confirmed. **verified**: drawer 0079 gate moved (agentview) with the other bottle known; 0074 cancel at 240, confirmed by the look.
- **A29 (rebinding after a withheld close).** Confirmed. **verified**: one revision in each of 0074, 0078, 0079 and 0082-0091. Drawer 0078 went otherwise than predicted (A30): the bottle stayed in the swept volume, so the planner chose a second relocation (to (0.58, 0.27)), declared at 2150.

## A30. A short move of a thing the hand came near is the robot's — CONTRADICTED (named only implicitly, A10)
- **What is assumed.** `attribute_move` calls a move of at most ATTRIB_SHORT (0.15 m) "robot" whenever the hand path came within 0.20 m of where the thing stood.
- **Where.** Package `attribute_move` / `compute_changes` (both tasks' `changes`), read by `relocate_deviation` and both accounts.
- **What follows.** **verified**, drawer 0078:
  - The scene moved the bound bottle (0.4497, -0.0548) -> (0.3501, -0.0607), 0.10 m, during the descent.
  - Gate pre-close-0 (step 286) saw it at the new spot by the hand camera and sent no close. The monitor raised `bottle_left_open_hand` at 300.
  - Observation 2: "moved ... by robot (hand 0.0001 m)". Step 583 has a deviation; the account says no_unintended_effect "violated" and task "incomplete". A false self-accusation: the gripper never closed.
- **Revision.** [state interpretation, shared] The move is the scene's when all of these hold:
  - an invalidation of this interval (no close sent) has its binding at the thing's old spot;
  - its look saw a standing bottle within 0.08 m of the new spot;
  - the thing stands at the new spot;
  - the hand's horizontal travel below z 0.20 within 0.10 m of the old spot was under 0.02 m (a vertical descent cannot push it 0.06 m or more).
- **Prediction.** Right: in a 0078-like run, `changes` has the move "by scene" with `seen_at` naming the invalidation. Step 1 has no deviation, the account says complete, and the run is declared at about 2150. Wrong: a topple or push by the hand is called scene. A topple keeps "robot" (posture lying); a push would need sideways travel near the bottle.

## A31. Placement candidates come from the current frame (NEW, hypothesis)
- **What is assumed.** The whole agentview frame (`mask_to_point_cloud(depth > 0)`, cropped to the task's region plus 0.16 m) binned in 1.5 cm cells (highest point) tells the place's state:
  - support: within 6 mm of the surface height;
  - occupied: higher than that;
  - unknown: no point. Unknown is never taken for free.
  - A bottle's footprint (radius 0.035) needs at least 85% support cells and no occupied cell.
- **Where.** Package `scene_cells`, `place_eval`, `place_pool`, called by `relocate_candidates`. The task supplies the region, surface and remembered places (`task_place_spec`).
- **What follows.** **verified** (frames 0076/0086 step 0):
  - the table reads -11 mm in every table cell (half of all cells -0.0108..-0.0111);
  - the cabinet top reads 215-216 mm over x 0.27-0.48, y -0.36..-0.18;
  - the cream cheese reads +7 mm and the plate rim +5..+8 mm (occupied); the stove reads +13/+20 mm;
  - the cells behind the wine rack and the bottles are empty (unknown);
  - (0.61, 0.25) is table with its nearest occupied cell (cream cheese) 0.11 m away.
- **Revision.** New. It replaces "the first place of a fixed list" (drawer) and "one rule point" (bottle).
- **Prediction.** Right: the trace's `generation` lists 3-6 distinct places per bottle with ranks, and rejected entries name their reasons (swept volume, footprint unknown/occupied, gap, solver). In record-like starts the first candidate is the record's place, and the declaration comes at the same step ± 30. Wrong: no candidate in a record-like start (cells empty: get_observation or the depth name failed: stdout `scene_cells ... error`), or a record place rejected for "support" (the tolerance is too tight).

## A32. Clearance thresholds (NEW, partly verified)
- **What is assumed.** A known bottle is a disk of radius 0.035 (a lying one 0.08), and a body gap of 0.005 m or more to it is enough. Any other thing is its occupied cells, with a gap of at least 0.02 m to the nearest cell centre (minus half a cell).
- **What follows.** **verified**: (0.66, 0.31) beside a bottle at (0.61, 0.25) has centres 0.078 m apart (gap 0.008). Both stood in drawer 0021, 0041, 0044, 0050, 0055, 0075. The cell threshold is a **hypothesis** (no record placed nearer than 0.07 m to a thing that was not a bottle).
- **Prediction.** Wrong if a bottle set down with a gap of 0.005-0.02 m topples or tips a neighbour (deviation, monitor bottle_lying).

## A33. Experience ranks candidates; the planner compares them (NEW)
- **What is assumed.** Three classes. The planner's estimate orders them through two advisory conditions, and the guided list gives the same order.
  - `observed`: within 0.03 m of a place where this task's records set a bottle down and it stood. `place_tried` holds.
  - `similar`: gap, inset, reach and carry length within the range of those records. `place_tried` is unknown and `place_similar` holds: a heuristic, never an estimate of success.
  - `untested`: both unknown.
  - Current observation first: a remembered place enters only if `place_observed` (required, geometry) and the solver pass now.
- **Where.** Package `place_pool` (ranking), `relocate_place_tried`, `relocate_place_similar`, `relocate_place_observed`; the entry has `"pool": true`.
- **What follows.** **verified**: drawer (0.61, 0.25) about 40 set-downs stood; (0.66, 0.31) 8; (0.58, 0.27) 1 (0078 step 1543). Bottle: about 60 set-downs at the rule point of the top (median kept 0.05 inside).
- **Prediction.** Right: in record-like starts the chosen binding is the `observed` one, and in two-bottle starts the second bottle's pool excludes the first one's planned place. A scene with every remembered place occupied chooses a `similar` place; the estimate drops below 0.5 and the wider pass (6) is recorded. Wrong: an `untested` place chosen while an `observed` or `similar` one was in the pool (guided).

## A34. Planned placements are occupancy (NEW)
- **What is assumed.** `placed` (predicted by an earlier step of the sequence) adds a disk to the occupancy of the next generation and a blocker to its carry (`carry_plan`). `moved` frees nothing that was not observed free.
- **Prediction.** Right: drawer 0076-like: the generation after the predicted first relocation rejects places within 0.078 m of it ("gap"), and the second carry is raised (lift about 0.20). Wrong: two planned places closer than 0.075 m.

## A35. Bounds of generation (NEW)
- **What is assumed.** Frame cells are computed once per observation (cached). A generation call evaluates at most 200 grid points and makes at most 30 solver calls; the generator makes at most 240 in an episode, of the planner's 360. Places beyond a bound are recorded as rejected "beyond the solver bound".
- **Prediction.** Right: `generation` rows show at most 30 solver calls per call, and the episode stays under 360. Wrong: a search raises on the solver bound (the trace says so).

## A36. A failed set-down demotes its place only when no invalidation explains it
- **What is assumed.** The drawer's `failed_places` looked for the reason's text in `history`. In 0078 the place of search 1 was (0.58, 0.27), not (0.61, 0.25); the records do not show whether the text was missing or the yaw check failed (**open**). Now a failure is the place's only when no invalidation of this episode has its bottle binding.
- **Prediction.** Right: after a withheld or invalidated grasp, the next pool still starts with the `observed` place.

## A37. Monitors: their declared budget fits the limits as they are now
- **What is assumed.** 450 requests (unchanged): 2 features x 225 = 224 checks every 20 steps over 4490 program steps + the forced check after a declaration. The raised solver bound does not concern a monitor. Unchanged.
- **Prediction.** No check is `unknown` for a request beyond a limit.
