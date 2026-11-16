# Lessons of this session, as rules

The evidence quoted is **verified**. Each rule is a **hypothesis** for other tasks.

## 1. A monitor that watches "the" object must not compare one object's position across checks when there can be two

- **Applies when** a deviation is judged from where a tracked instance was before, and several look-alike instances can be within the tracker's radius.
- **Evidence:** 23 false `bottle_displaced` events and 6 cancels in 0023–0030.
  - Two still bottles were 0.078–0.124 m apart with scores within 0.004.
  - The tracker (0.15 m, best score) switched between them, and each switch looked like a move.
- **Do instead:** keep one place per instance and match all instances at every check. Call something moved only when its place is empty **and** a new position is occupied.
- **Refuted by** a scene where per-place matching gives false events that one track does not, for example instances closer than the match radius.

## 2. Check an event against the whole answer, not against the field the monitor printed

- **Applies when** reading a monitor's events.
- **Evidence:** the evidence lines showed one median per check. The full feature at 0023 step 1960 (other-events.jsonl line 196) held both bottles, which decided D1 at once.
- **Refuted by** nothing; it is a rule of reading records.

## 3. A paired start shows what a change of execution did

- **Applies when** a start is run again after a change.
- **Evidence:** the same starts topple the first bottle with the old carry (0021, 0031) and do not with the raised carry (0022, 0023).
- **Refuted by** a raised-carry run that topples it.

## 4. "The robot is acting on it" must be a property of that object, not of the hand being near

- **Applies when** a monitor excuses changes caused by the robot's own handling.
- **Evidence:** bundle A excused a fallen bottle because the hand carrying another bottle was within 0.1 m (0031 at 1380–1400, 0021).
  - The hand at a bottle it handles is 0.010–0.025 m from it (0023, 0029 steps.csv), well inside a bottle's diameter.
- **Do instead:** use "the empty hand at this object", "the hand released here" and "the gripper reads empty while closed" as the signals.
- **Refuted by** a grasp or set-down more than 0.04 m from the segmented median.

## 5. Keep the monitor's inputs exactly as recorded when the next check is a replay

- **Applies when** a revised monitor is judged again on recorded features.
- **Evidence:** task.md says a check that asks for another text, camera or step cannot be judged again.
- **Do instead:** add watched objects only when the replay is not the judge, and when the request budget allows it (300 per episode; 2 × 150 used now).
- **Refuted by** a replay that recomputes features.
