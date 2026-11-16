# standing_bottle_relocation (from session 0010)

What it is: helpers for moving the arm, the gripper, perception and the solver; change attribution; and the
execution, checks and predictions of a skill that does the following:
- picks a standing bottle by its neck from above;
- carries it (raised over standing bottles near the path);
- sets it upright at a given free place;
- returns the arm to its start pose.

One file, `bottle_relocation.py`, with functions in the order of program.py. Nothing runs when it is loaded.

Evidence below cites only the records in /work (episodes 0032-0048) as `<episode> step <n>`. Places and bottle
positions are named only in the accounts of 0038-0047.

## What the caller must provide

- **`STATE["start"]`**: at its first observation the caller sets
  `{"p": [x,y,z], "q": [w,x,y,z], "j": [7 floats], "j_raw": the raw joints, "g": grip}`. Used by:
  - `return_to_start` (without it the arm is not returned);
  - `relocate_predict_hand` (no `ee` prediction without it);
  - `ik_cached` (its second seed).
- **Facts**, under these names:
  - `joints`: list of 7;
  - `bottles`: the list from `bottle_list`, each entry may carry `in_sweep`;
  - `obstacles`: `bottle_view(...)["others"]`;
  - `placed`: [[x, y], …] of bottles standing at places used in this episode;
  - `moved`: [[x, y], …] of emptied origins;
  - `changes`: from `compute_changes`;
  - optionally `holding_handle`.
- **`STATE["observations"]`**: the caller increments it at each observation. `relocate_execute` stamps each
  relocation with it.
- **`STATE["path"]`**: filled by `read_state`. The caller resets it at each observation that saw the bottles, and
  passes it to `compute_changes` together with the relocations started since then.
- **The binding of the skill:**
  `{"parameters": {"x", "y", "top", "place_x", "place_y", "yaw", "lift"}}`.
  - `x`, `y`: as `bottle_list` gives them;
  - `top`: absolute z of the bottle's top (m);
  - `yaw`: +90 or −90;
  - `lift`: carry height above the grasp (m, at least 0.14).
- **Not included:** a candidate generator, a check that a place is free of a volume the caller must keep clear,
  and the declaration entry. The caller builds candidates from `bottle_list`, `place_things`, `carry_plan` and
  `best_yaw`.

## Shared state (copied along)

- `STATE`:
  - start, path, ik, ik_seed, ik_last, ik_fallbacks;
  - relocations, placed, observations;
  - other keys of the source program that nothing here uses.
- `report`: moves, gripper, notes, bottle.seen / relocation / relocations, outcome.phase.
- `FLAGS`: `ended` (set when an action is truncated), `cancels`.
- `FRAME["base"]`.
- `GRASP_Q`: `relocate_bottle` sets it; `return_to_start` reads it.
- Constants: places tolerances, posture thresholds, joint limits of this arm (JOINT_LO/HI), `IK_FALLBACK_MAX` 24.

## Motion and gripper

**`read_state()`**
- Returns `{"p", "q" (wxyz), "g" (gripper reading, −1 if unreadable), "j" (list or None), "j_raw"}`.
- Sets `FRAME["base"]`. Appends the hand position to `STATE["path"]`, keeping the last 600.

**`summarize(result)`**
- Returns `{"ok", "status", "steps", "truncated", "cancelled", ["monitor_request"], ["reason"]}`.
- On a monitor cancel it counts `FLAGS["cancels"]`. On truncation it sets `FLAGS["ended"]`.

**`move(label, position, quat, tries=3, max_steps=200, pos_tol=0.010, ang_tol=4.0, tolerance=0.01)`**
- Calls `move_to_pose` up to `tries` times and returns `(reached, state)`.
- It stops when within `pos_tol` / `ang_tol`, when truncated, or when a try improves by less than 2 mm (a
  degree counts 2 mm). A monitor cancel is followed by another try.
- Appends to `report["moves"]`. Sends nothing once `FLAGS["ended"]`.
- Evidence: every executed skill in /work moved through it.
  - 0048 step 220: a monitor cancel during a grasp. The step still held the bar at 346; which call was
    cancelled is not in /work.
- Never seen: a cancel on the last try of a move.

**`gripper_cmd(label, kind)`**
- `kind` "open", or anything else for close. Returns `read_state()`.
- Appends to `report["gripper"]`. Sends nothing once `FLAGS["ended"]`.

**`tilted(angle_deg)`, `yawed_down(yaw_deg)`**
- Quaternions (w, x, y, z) in the base frame.
- `tilted(90)`: gripper axis level along −y. `tilted(60)`: 30° tips down.
- `yawed_down(yaw)`: gripper pointing down, turned `yaw` about the vertical.

**`quat_angle_deg(a, b)`, `distance(a, b)`, `horizontal(a, b)`, `seg_dist(p, a, b)`**
- Angle between two orientations (degrees); 3-D distance; x-y distance; x-y distance of p from segment a-b.

## Solver

**`ik_cached(position, quat, seed)`**
- Returns 7 joints or None.
- The first ask of a pose tries, in order:
  - `seed`;
  - the start joints, unless they equal `seed`;
  - no seed.
- Fallback calls are limited to 24 in an episode. The answer is cached under the pose (3 decimals) **whatever
  the seed**, and the seeds tried are kept in `STATE["ik_seed"]`.
- Every call outside `execute` / `finish` counts against the episode's 120 solver calls (bundle C used 1-26 in
  planning).
- Evidence: 15 relocations in /work whose grasp, place (and raised carry end) were solved by it, all executed.
- Hypothesis: which seed answered is not in /work. A cached answer, or a cached None, may come from another arm
  configuration than the one the motion starts from.

**`joint_margin(joints)`**: the smallest distance (rad) to this arm's joint limits.

## Perception

**`segment_list(camera, prompt)`**
- Returns `{"ok", "items": [{"index", "box", "score", "seg"}]}`.
- One `segment_text` call, counted against 120 outside `execute`.

**`cloud_stats(seg, camera)`**
- Percentiles 10/30/50/90 of x, y, z, plus z98 and n, of the mask's points. None under 20 points.

**`bottle_view(tag)`**
- One look with "wine bottle" in agentview. Returns `{"ok", "candidates", "others"}`.
- A candidate is `{x (median − 0.012), y, z10, z50, z90, score, standing, lying, lifted}`, kept when its median
  lies in x 0.20..1.10, y −0.60..0.60, z −0.03..0.30.
- `others`: every mask with z50 < 0.25, ≥ 200 points, score ≥ 0.03, as `{x, y, half, z98, score}`.
- Appends to `report["bottle"]["seen"]`.

**`bottle_list(view)`**
- Bottle-like candidates (score ≥ 0.30, standing or lying), best first, masks within 0.03 m merged:
  `{x, y, z90, top, standing, lying, lifted, score}`.
- `top` is 0.152 when within 0.03 m of (0.476, −0.060), else z90 + 0.03 held within 0.12..0.18.
- Evidence: the facts of every episode in /work. "lying" was seen once (0047 obs 3).
- Hypothesis: the 0.152 value is for the bottle of these scenes.

**`best_standing_near(view, x, y, radius)`**: the best-scoring standing candidate in a square window, or None.

## Changes and their attribution

**`compute_changes(prev, now, path, rels)`**
- Compares two `bottle_list` results. `rels` are the relocations started between them
  (`{"origin", "place"}`).
- Returns `[{kind: relocated | moved | toppled | appeared | gone, from, to, posture, by, hand_d}]`.
  - `by` is "robot" when the hand's path came within 0.20 m (horizontal) of where the thing stood before, else
    "scene".
  - A thing within 0.03 m in the same posture is unchanged.
- Evidence:
  - "relocated … by robot (intended)": 0038, 0039, 0045, 0047.
  - "scene" moves, with the hand 0.2593-0.3479 m away: 0038, 0039, 0041, 0042, 0044, 0045, 0048.
  - "toppled … by scene": 0047.
- Never seen in /work: a change attributed to the robot.
- Hypothesis: a robot-caused change more than 0.20 m from the hand's path, for instance pushed by something the
  hand moves, would be called "scene".

**`robot_changes(facts)`**: the entries of the fact `changes` with `by` "robot", as `[{"what", "evidence"}]`.

## Choosing a binding

**`place_things(facts, xy)`**
- What a place must keep clear of:
  - `obstacles`, except within 0.05 m of `xy` or of an origin in `moved`;
  - plus each `placed` entry, with half-size 0.023.

**`carry_plan(facts, xy, place)`**
- Returns `(lift, blockers)`. `lift` is 0.14, or 0.05 above the top of the tallest standing bottle within
  0.095 m of the straight carry path. Placed bottles not in `bottles` count with top 0.155.
- Evidence: passes 0.005-0.013 m from a placed bottle (0039 step 2502, 0045 step 2553, 0046 step 1897) and
  0.084 m from a standing one (0046 step 884); the passed bottles stood afterwards.
- Hypothesis: that those carries were raised is inferred, because `lift` is not in /work.
- Never tried: an unraised pass between 0.015 and 0.097 m.

**`best_yaw(b, place, seed, lift)`**
- Returns `([yaw, margin] or None, log)`. Of +90 and −90 it takes the turn with the larger joint-limit margin
  (> 0.15 rad) at the neck, at the place and, when raised, at the carry end; +90 unless −90 is better by 0.05.
- `b` needs `x`, `y`, `top`.
- The chosen yaw is not in /work.

## The skill: checks, predictions, execution

**`relocate_reachable(facts, binding)`** (required, solver)
- holds when the solver answers at the neck (top − 0.03), at the place (+4 mm) and at the raised carry end, with
  a margin > 0.15 rad; fails otherwise.
- Evidence: 15 executed relocations, each of which reached its grasp and place (0034 step 1503; 0035-0039 step
  852; 0039 step 2502; 0042 step 1499; 0043-0045 step 854; 0045 step 2553; 0046 steps 884, 1897; 0047 step 856).
  A required solver condition must not fail for a binding to be chosen; its texts are not in /work.

**`relocate_upright(facts, binding)`**
- holds when the bound bottle (within 0.03 m) is seen standing.
- The condition's status is not in /work. The 15 relocations bound standing bottles, the only kind the source's
  generator offers, and all were placed.

**`relocate_predict_hand(facts, binding)`**
- Predicts `holding_handle` False (only when that fact is True) and `ee` = the start position.
- Evidence: confirmed at 0038, 0039, 0043-0047 step 852-884, 0046 step 1897, and from a held bar at 0039 step
  2502, 0042 step 1499, 0045 step 2553.
- Does not predict `joints`. Never tried from a hand pitched at an open drawer.

**`relocate_predict_placed(facts, binding)`**
- Predicts `placed` + [place]. Confirmed (tolerance 0.03 in the source) in all 15 relocations.

**`relocate_bottle(bx, by, top, place, yaw, lift)`**: the motion.
- Sequence:
  1. Open; pre-grasp 0.08 above the top; 0.02 above; neck at top − 0.03.
  2. Close (held 0.04-0.75); lift 2 cm.
  3. Carry at grasp + max(0.14, lift) in a straight line, in three legs.
  4. Set down 4 mm below the grasp height (again at −6 mm if 1 cm short); open; rise to max(grasp + 0.17, 0.28).
- A second attempt is 8 mm lower, after a new look within 0.04 m.
- Returns a record whose `result` is "placed", "missed", "lost", "aborted" or "episode ended".
- **Evidence:** "placed" in the 15.
- **Never ran:** missed, lost, a second attempt.

**`return_to_start()`**
- Via (0.50, 0.10, 0.30) with the bottle-grasp orientation, then above the start at z 0.28, then the start pose,
  then `move_to_joints` to the start joints.
- The via point is fixed in the base frame: it was free in these scenes, and unknown in others.

**`relocate_execute(facts, binding)`**
- Runs `relocate_bottle`, then `return_to_start`. Records `STATE["relocations"]` and `STATE["placed"]`.
- Returns `{"status": "done" | "failed", "evidence"}`. It never returns "cancelled", so a declared `on_cancel` is
  never looked up.
- Evidence: done in all 15.
  - Hand starts: the start pose, 11 times; the drawer bar held at a closed drawer, 4 times (0034 step 1503, 0039
    step 2502, 0042 step 1499, 0045 step 2553).
  - Bottles at x 0.398-0.466, y −0.065..0.014.
  - Places named in the accounts: (0.61, 0.25) 8 times and (0.66, 0.31) 3 times.
- Control steps:

  | start of the hand | place | steps |
  | --- | --- | --- |
  | start pose | (0.61, 0.25) | 852-884 |
  | start pose | (0.66, 0.31) | 1013 (0046) |
  | held bar | (0.61, 0.25) | 1148-1154 |
  | held bar | (0.66, 0.31) | 1304-1348 |

- Never tried:
  - lying bottles, or things other than the "wine bottle" of these scenes;
  - other places;
  - a pitched hand;
  - three or more bottles to move.

**`relocate_completion(before, after, binding)`**
- holds when a standing bottle-like thing is within 0.05 m of the place and nothing bottle-like is within
  0.03 m of the origin. Held in the 15; never failed.

**`relocate_deviation(before, after, binding)`**
- `robot_changes(after)`. Empty in the 15. A robot-attributed change was never produced.

**`past(history, skill)`**
- Returns the executed steps of `skill`: `[{"bad", "params", "judgement", "run"}]`. `bad` is a judgement
  "failed" or an execution that failed or was cancelled.
- Evidence: the source's account lines read the execution state as "done" in 0039-0048.
- Never tried in /work: a failed relocation, so the "bad" branch was never used.

## Copied along, not selected

- `steps_left()`: returns `episode_steps_remaining`, or **2000 when the task context cannot be read**.
- `note`, `rounded`, `fget`, `par`, `item_of`, `status`, `near_any`, `xy_of`, `ik_joints`, `ik_seeds`,
  `yaw_margin`, `bound_bottle`, `bottle_top`, `posture`, `attribute`, `path_dist`, `exec_status`.
