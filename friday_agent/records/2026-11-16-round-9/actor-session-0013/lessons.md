# Lessons (session 0013)

1. **When two tasks hold two copies of one skill, generalize the copy that has the most records, and give the other's rule a branch chosen by a geometric quantity, not by the task.**
   - *When:* a package skill fits one task's geometry, such as a place at the grasp's own height.
   - *Evidence:* the drawer's table set-down has 15+ records; the bottle's contact set-down has 6 (0003-0008). They differ by one quantity, the surface height of the place (**verified**: 0.2155 against 0).
   - *Refuted if:* a run with surface_dz ≈ 0 behaves differently from the drawer records.

2. **A skill that starts from an observation must look again before it commits the gripper.**
   - *When:* the scene can move things during an action.
   - *Evidence:* bottle 0008. The bottle was moved by step 60 (frames 3SZW/3FLL); the skill closed on air at step 262 and lost about 480 steps (**verified**). From the pre-grasp the bottle is in full view (0003 frame KMVM).
   - *Refuted if:* a still scene shows `moved` (a false look), or the look shows the bottle while the frame shows it gone.

3. **A gripper threshold set for one thing is not a test for another.**
   - *When:* one HOLD_MIN serves a bar and a bottle.
   - *Evidence:* 0.05 on air counted as held (0008 call 36); held bottles read 0.168-0.181 (**verified**).
   - *Refuted if:* a real neck grasp reads 0.04-0.10.

4. **Budgets declared in a monitor do not follow the episode's limits.**
   - *When:* the step or request limits change between sessions.
   - *Evidence:* 0044 needed 156 checks against 150 declared; the host raised them (**verified**, digest).
   - *Rule:* recompute checks = (steps - 10) / every_n + forced per feature.
   - *Refuted if:* a record shows checks still judged beyond `max_requests`.

5. **An account must read how the episode ended, not only whether the planner saw the goal.**
   - *When:* a monitor's declaration ends the episode during a skill.
   - *Evidence:* bottle 0003-0008 asked for a revision on every declared run, because goal_observed was false (**verified**: digest index "asks for a revision").
   - *Refuted if:* `episode_end` is absent in a declared run.

6. **Keep task hooks thin and named; let the shared code call them inside try/except with a safe default.**
   - *When:* a package calls functions it does not define.
   - *Evidence:* none yet (**hypothesis**); a hook that raises leaves the candidates empty with a note, not a broken search.
   - *Refuted if:* the check before an episode refuses a package calling undefined names.
