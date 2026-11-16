# Expected outcomes

**Verified** below means a record shows it. Only record 0001 exists. It is a look-only program: 18 control steps,
`program_end`, no planner and no monitor (digest.md, program-result.json). Everything else is a **hypothesis**, with
what would refute it.

## What the start looks like (verified, 0001)
- The hand starts at (0.4515, 0.0002, 0.2613) in robot_base, pointing down (quaternion ≈ (0, 0.9996, 0.0005, −0.028)), gripper reading 0.971 to 0.987 (steps.csv steps 1–18).
- Frames 6BV2 (agentview) and KCJV (eye-in-hand) show the following:
  - a dark wine bottle standing with a bowl just behind it (toward the robot);
  - a plate in front of it and a cream cheese box to its +y side;
  - a stove at +y back and a slatted wine rack at −y front;
  - a dark three-drawer cabinet at −y back, its handles facing +y.
- Hypothesis (my reading of KCJV with an assumed camera ~0.1 m above the hand and fovy 75°):
  - the bottle is near (0.58, −0.01);
  - the cabinet's drawer front is near y −0.18, with the top around 0.2–0.25 m high.

  A run's `cabinet_top` and `bottle` facts confirm or refute this.

## The sequence the planner should choose
1. **Start like 0001.** The first observation has `bottle_where` = `table`, `cabinet_top` ≠ null and `bottle_on_top` = false. The goal fails. The search offers up to 3 bindings of `place_bottle_on_cabinet`: best yaw, the other yaw, and a grasp 8 mm lower. It picks the first one and executes it once.
   - The record's `trace/search.jsonl` should show:
     - `reachable` holds (margin > 0.10 rad);
     - `inside_top` holds;
     - `bottle_upright` and `place_clear` hold;
     - estimate 0.5 (an effect without records).
   - **Refuted if** `cabinet_top` is null at the first observation (no prompt gives a flat band), or `reachable` fails for both turns.
2. **After the run**, observation 2 shows `bottle_where` = `cabinet_top`, `bottle_on_top` = true and `held` = false. The goal holds, the planner ends and `conclude` reports `task: complete`.
   - The step is judged `as_predicted`, with `completion` holding and `deviation` empty.
   - The episode should use about 1000–1500 control steps.
3. **A missed grasp** (gripper reading ≤ 0.04 after the close): one retry 8 mm lower after a new look, inside the same run. If that misses, the run returns `failed` and the arm returns home. A new search should then pick the binding with the other yaw, since `past` reports the failure.
4. **A different start** (positions swapped): the same single skill, bound to wherever the bottle and the top are seen.
   - If the straight hand path from start to bottle comes within 0.08 m of the top's extents, `approach_clear_z` in the run record is above the pre-grasp height, and the moves `clear-up`/`clear-over` appear in stdout.
5. **Bottle seen lying** at any observation: no candidate, the planner ends with no sequence, and `conclude` reports the requirement `violated`.

## What the record of the run will show (checkable)
- stdout has these lines:
  - `observe 1 bottle=... top=... where=table`;
  - the moves in order `pre-0`, `near-0`, `at-0`, `grip-0`, `lift1-0`, `lift2`, `carry-1..3`, `place-high`, `place-down-k`, `place-ease`, `release`, `clear`, `home-above`, `home`;
  - `place run result=placed; ... blocked=True ...`.
- `blocked=True` with `short_of_target` > 0.006 in the run evidence means the set-down met the top. `bottom_at_release` should lie within 0.02 m of `cabinet_top.z`. **Refuted if** `blocked=False` (no contact within 6 cm below the expected contact) or `bottom_at_release` is off by more than 0.03.
- Gripper reading after `grip-0`: between 0.04 and 0.75. A different value refutes the package's hold window for this bottle.
- Monitor rows every 15 steps:
  - `goal_status` should be `not_supported` until the release on the top, and `supported` after it;
  - `deviation_events` should be empty on a clean run;
  - feature requests should stay under 300.

## Where I expect it to fail
- **Top perception** (the most likely failure). The prompt `cabinet` may return the wine rack, or no mask whose top band is flat and ≥ 0.06 m across. The rack may also hide the +x part of the top, which pulls the place toward −x (still on the top).
- **Bottle top height.** If the cork is not in the mask, the top is measured low and the grasp lands lower on the neck. The 8 mm-lower retry makes this worse, not better.
- **Contact detection.** If the controller's steady error is more than 6 mm, the bottle can be released a few mm above the top. That is the first suspect if it is then seen lying.
- **Monitor.** The `bowl` feature may jump to the plate, or be hidden by the arm, and raise a false `bowl_displaced`. A cancel needs the hand within 0.15 m and below z 0.22, so a false cancel can happen only during the grasp.
- **Wall clock.** About 6–9 segmentation calls per observation plus up to 290 monitor requests. A run near 30 minutes would show it.
