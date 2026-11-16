# Lessons (rules for later sessions)

1. **When a package's perception filters by height, check it against the target state, not only the start.**
   - *When:* a reused perception helper classifies objects with fixed height windows, and the goal moves the object to another height.
   - *Evidence:* `package/bottle_relocation.py` `bottle_view` drops masks with z50 ≥ 0.30 and calls a bottle "standing" only when z10 ≤ 0.06. A bottle on a raised top would not be seen standing, so the goal could never be observed (code reading, **verified** in the source; its effect here is a **hypothesis**).
   - *Refuted if:* a run with `bottle_view` sees a bottle on the cabinet top as standing.

2. **A monitor cancel is useless if the program's motion helper retries after a cancel.**
   - *When:* a reused `move` treats a cancelled try as "try again".
   - *Evidence:* `package/README.md` (`move`): "A monitor cancel is followed by another try" (**verified** in the source).
   - *Rule:* stop the skill on a cancel, except during release and retreat.
   - *Refuted if:* the planner or host stops the action sequence on a cancel by itself.

3. **A look-only first record still fixes the start pose and the gripper scale.**
   - *When:* the only record is an operator's look-only run.
   - *Evidence:* 0001 steps.csv gives the hand at (0.4515, 0, 0.2613) and the open gripper at 0.97–0.99 (**verified**). Frames 6BV2/KCJV give the layout.
   - *Refuted if:* later records start elsewhere (the task says starts differ, so check `ee` at observation 1).

4. **Set a carried object down on an unmeasured surface by stepping down until the hand stops short, then stop pressing before opening.**
   - *When:* the surface height comes from perception and may be off by centimetres.
   - *Evidence:* none from a run yet (**hypothesis**).
   - *Refuted if:* run records show `blocked=False` while the bottle was on the top, or the bottle lying after a release with `blocked=True`.

5. **Keep the monitor's feature budget explicit.**
   - *When:* a monitor asks for features.
   - *Evidence:* `monitor_guide.md`: 300 requests per episode and no check more often than every 5 steps.
   - *Rule:* checks = steps / every_n; requests = checks × features. 15 steps × 2 features covers about 2200 steps.
   - *Refuted if:* the record shows checks turning `unknown` from the request limit before the episode ends.
