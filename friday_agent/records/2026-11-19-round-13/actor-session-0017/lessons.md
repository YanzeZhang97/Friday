# Lessons (session 0017)

1. **A move counts as the robot's only when the hand could have caused it.**
   - Rule: a move the program's own look saw before any close, with no sideways hand travel near the thing, is the scene's; distance from the hand alone does not decide.
   - Applies when a look or gate records an invalidation, and the hand's path between observations is known.
   - Evidence: drawer 0078. The scene moved the bound bottle 0.10 m; the gate saw it (step 286); the short-move rule said "robot"; the account said violated.
   - Refuted by: a run where a vertical descent pushes a bottle 0.06 m or more and it stays standing.

2. **Ask what each attribution rule would do to every move the scene can make, not only the moves seen so far.**
   - Applies when task.md says moves can be larger or elsewhere than in the records.
   - Evidence: 0074/0079 (moves over 0.15 m, called scene) against 0078 (0.10 m, called robot), from the same start with the same program.
   - Refuted by: none yet.

3. **Generate candidates from observed evidence and keep unknown apart from free.**
   - Rule: a cell without a point is unknown, never free. A remembered place enters a pool only if the current frame shows it supported and clear.
   - Applies when placing on any surface a camera sees.
   - Evidence: frames 0076/0086 step 0 (no point behind the rack and the bottles).
   - Refuted by: a run where a footprint seen supported hides a thing (a set-down that tips).

4. **Experience ranks candidates through properties as well as coordinates, and never stands in for an outcome.**
   - Rule: use three classes (observed spot / within the records' range / untested). Only `observed` makes a learned condition hold.
   - Applies to any pool skill.
   - Evidence: about 49 drawer and 60 bottle set-downs, all at 3 spots or 1 rule point; none elsewhere.
   - Refuted by: a `similar` place that fails as often as an untested one (then the range criteria are wrong).

5. **Planned effects must be facts the next generation reads.**
   - Rule: the predicted `placed` list is occupancy for every later candidate and carry.
   - Applies to any sequence of placements.
   - Evidence: 0076/0021 (second place beside the first; 0021's unraised carry toppled a placed bottle).
   - Refuted by: a pool after a predicted placement that still offers that spot.

6. **Count every bounded call where it is made.**
   - Rule: a generator that calls the solver needs its own share of the episode's bound (`STATE["ik_calls"]`, 30 per call, 240 per episode) and records what it left unchecked.
   - Applies whenever generation and checking share the planner's 360.
   - Refuted by: a search ending on the solver bound.
