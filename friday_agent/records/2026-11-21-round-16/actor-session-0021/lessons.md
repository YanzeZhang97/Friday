# Lessons (session 0021)

1. **An unchecked fallback is safe only where the arm has just been; trace it back in joint space, not by a new IK target.**
   - Applies when no checked answer is available and a move must undo one just made (a lift, an approach).
   - Evidence: drawer 0192. The pose retrace (new IK, joint interpolation) took 129 steps and stalled, where the lift up took 71. A bottle was lost beside a second bottle 0.095 m away.
   - Refuted if a joint retrace (`bottle-retrace-joints`) stalls or touches a neighbour where the lift did not.
2. **A remedy that worked in one geometry is not shown for another; list the geometry its evidence covers.**
   - Applies when a fallback's evidence comes from runs of a few starts only.
   - Evidence: the retrace stood in 13+ one-bottle put-backs (0161-0191, bottle 0167/0185/0196) and failed in the first two-bottle use (0192).
   - Refuted if one-bottle evidence keeps predicting outcomes in crowded starts.
3. **A stalled downward move with something in the hand is contact: never send it again.**
   - Applies to every unchecked move whose end is near a surface or a thing.
   - Evidence: 0192 steps 633 → 680 → 700 (resent, then the gripper read empty).
   - Refuted if a resent move after a stall is shown to finish without a change of the held thing.
4. **When the planner gives no answer, a different request (a revision with another place) answered where repeating the same one did not.**
   - Applies to `unknown/timeout` of carried requests.
   - Evidence: the same-execution second tries got 0/2 (0193 step 848, 0196 step 762). After a revision the carry validated in 0162, 0177, 0188, 0193, 0185 and 0196, but not in 0163/0179.
   - Also: the identical request from the same start was answered in 0189 and not in 0193 (step 482), so the cause is not the request alone.
   - Refused if a repeated identical request is answered more often than a new one.
5. **Compare a new behaviour's step cost with the same start without it before calling it an improvement.**
   - Evidence: 0193 declared at 3170 against 0188 at 2670 from the same start.
   - Applies to every retry or extra phase added inside a skill.
