# Lessons (session 0016)

1. **A check of a condition has three outcomes, not two: shown true, shown false, not shown.**
   - *When:* a decisive action (close, release, push) is gated by a look whose evidence can be missing (occlusion, a failed segmentation, a low score).
   - *Rule:* act only on positive evidence that the condition holds now. "Nothing seen against it" is `unverified`: look again from elsewhere or with another camera, and otherwise do not act. Record the withheld action as a refusal, not as a recovery.
   - *Evidence:* bottle 0072, control step 271. The look returned no mask above 0.0166 (overlay 84B6), was read as "not moved", and the gripper closed on air at 272 (reading 0.05). The eye-in-hand frame P4G3 showed the empty fingers.
   - *Refuted by:* runs in which the gate is `unverified` in still scenes more often than the scene moves the bottle, at a cost in steps that the budget does not allow.

2. **When one camera is blocked by the robot's own body, the other camera is the cheapest second witness.**
   - *When:* the arm stands between the scene camera and the target at the moment of the decisive action.
   - *Rule:* ask the hand camera only when the scene camera is inconclusive, and never let it overrule the scene camera's positive evidence elsewhere.
   - *Evidence:* 0072 frames 49QM / G2ZS (cork between the fingers) and P4G3 (gone) against agentview 8V3W / 84B6 (hidden). Hypothesis that the segmentation sees it there.
   - *Refuted by:* `look hand-...` placing a bottle under the fingers more than 0.04 m from it, or a mask on the fingers.

3. **Attribute a change by when it was first seen, not only by where the hand went between two observations.**
   - *When:* observations are taken between skills, and a skill's hand path passes near things the scene may move during the skill.
   - *Rule:* keep timestamped sightings from the looks a skill makes anyway. A thing already at its new spot before the hand came near it was moved by the scene.
   - *Evidence:* drawer 0060. The monitor saw the other bottle displaced by step 260 (event at 280) with the hand at the bound bottle; the whole-path rule blamed the later carry and the account said "violated".
   - *Refuted by:* a push by the hand that a sighting places before the hand came within 0.20 m (it cannot, if the path is recorded).

4. **A "moved" judgement in a scene of several like things must exclude the things known to stand elsewhere.**
   - *Evidence:* drawer 0056/0059/0061: the unmoved other bottle was in every "elsewhere" list.
   - *Refuted by:* a bound bottle that leaves to exactly where another known bottle stands.

5. **Read the episode's keyframes of both cameras around the decisive step before choosing what to change.** The 11-step window of 0072 (260 → 271) showed that no monitor schedule (every 20 steps) could have caught it, so the fix belongs in the program's gate, not in the monitor.
