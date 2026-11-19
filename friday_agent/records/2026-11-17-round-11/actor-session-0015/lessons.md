# Lessons (session 0015)

1. **Check a grasp's conditions when the close is about to be sent, not only when the approach starts.**
   - *When:* any skill whose decisive action (close, release, push) follows a perception check by more than a few control steps, in a scene that can change by itself.
   - *Rule:* look again right before the decisive action, with no control step between that look and the action. An older successful check is then evidence of the past only.
   - *Evidence:* drawer 0053 and bottle 0026/0028. The pre-grasp look saw the bottle (d ≤ 0.0002). The scene moved it 13-35 steps later, and the gripper closed on air 30-50 steps after the look (readings 0.05; eye-in-hand frames WZNW, 3Q3Q, DL2F).
   - *Refuted by:* a run where a pre-close look stops a grasp at a bottle that the next observation sees at the binding.

2. **A monitor's confirmation window must be shorter than the time to the action it protects.**
   - *When:* a monitor confirms an event over k checks while the program's next decisive action comes sooner.
   - *Rule:* interrupt at the first sighting when the motion in flight is aimed at the thing seen gone, and let the program's own look verify. Keep the confirmation for the event record.
   - *Evidence:* bottle 0026: first sighting at 240, close at 259, confirmed event at 260 with the gripper already commanded closed. Bottle 0024 was saved only because its at-move was still running at 260.
   - *Refuted by:* first-sighting cancels in still scenes more often than real moves.

3. **A gripper "hold" threshold must exclude a close on nothing.**
   - *When:* a monitor or program drops tracking of a thing while the gripper "holds".
   - *Rule:* use the reading that separates a held object from a close on air (0.10 here), not the slip threshold (0.04).
   - *Evidence:* bottle 0028: the air-close read 0.05 > 0.04, the monitor dropped the anchor, and no event came.
   - *Refuted by:* a held bottle reading at or below 0.10.

4. **"The hand was at it when it vanished" is not "the robot took it" while the gripper is open.**
   - *When:* attributing a vanished object to the robot.
   - *Rule:* the robot takes a thing only with a closed gripper or a carry. An open hand at an emptied spot with the thing standing elsewhere means the scene moved it.
   - *Evidence:* drawer 0053 monitor line at step 240, "empty x1 taken by the hand", with the gripper open.
   - *Refuted by:* an open-hand push that carries a thing more than 0.06 m.

5. **A skill's completion check must ask whether the skill did it, not only whether the world looks done.**
   - *When:* completion is read from the scene after a skill that can stop early.
   - *Rule:* gate completion on the execution's own result.
   - *Evidence:* drawer 0053 step 601, completion "holds" for a bottle the scene put 0.04 m from the place.
   - *Refuted by:* nothing that would contradict it is known.

6. **Look for the moment of a scene change in both cameras' keyframes before blaming the timing of a check.**
   - *Evidence:* agentview frames WDFB/9KVW (0053), HL9S (0026) and 4VD4 (0028) place each move to within 20 steps. The before-close eye-in-hand frames (3Q3Q, DL2F) show directly that nothing was between the fingers.
