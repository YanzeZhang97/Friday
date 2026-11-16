# Lessons of this session, as rules

Each rule's evidence is **verified** in the records named. The rule itself is a **hypothesis** for other tasks.

## 1. A fact that marks a place as "done" must be re-observed, not latched

- **Applies when** a generator filters things by a remembered position (an origin emptied, a place used), and the scene can change during the episode.
- **Evidence.**
  - 0037 step 1198: the latched `moved` held (0.458, −0.0495).
  - A bottle the scene put 0.0024 m from it was never offered, so no sequence was found.
- **Do instead.** List only what is true now. Keep "already handled in this plan" for predicted facts.
- **Refuted by** a segmentation that flickers, so that an emptied origin reappears falsely occupied and an empty place is relocated from.

## 2. Every skill that changes what another skill's condition reads must predict it, including what it undoes

- **Applies when** one skill releases, drops or resets something that a later skill requires.
- **Evidence.**
  - 0034 search 1: `relocate_bottle` opened the gripper on the held bar but predicted nothing about the hand.
  - So `relocate_bottle -> pull_drawer` looked complete, and was revised at step 1503.
- **Refuted by** a planner that re-reads observed facts between planned steps. This one does not: it reads predicted facts, then observed ones.

## 3. Judge a deviation by whether the robot could have caused it

- **Applies when** the scene can move things by itself.
- **Evidence.**
  - 0034 and 0037: the grasp was judged deviated for a bottle that moved 0.30–0.41 m while the hand was at least 0.26 m away (frames 9XR3/DKLZ, VJQS/QKSK).
  - This counted against the grasp's effects, and it demoted the grasp's variant in the next search (D3).
- **Do instead.** Attribute each change by the hand's path since the last observation, and keep the scene's changes as observed facts.
- **Refuted by** a change the robot caused from more than 0.20 m away: for example a long carried object, or the drawer's far side.

## 4. A "failed" test on history must read the judgement, not search the text

- **Applies when** a generator reorders candidates after earlier steps.
- **Evidence.** 0034 search 2: "deviated" in the text marked a grasp that held as failed. Only the widened search found `first`.
- **Refuted by** a deviation that really means the variant does not work (none in these records).

## 5. A region filter is a claim about the scene; check it against what the scene can do

- **Applies when** perception drops candidates by position.
- **Evidence.** 0033 and 0036: a bottle moved to x 0.86, skipped as "outside the table region" (`program-result.json` line 3185). Both the facts and the deviation check were blind to it.
- **Do instead.** Filter by score and posture first. Make the region only as tight as the clutter requires.
- **Refuted by** clutter beyond the old region that passes score and posture (none seen: stove parts score at most 0.133).

## 6. Bring the support lists up to date every session

- **Applies when** the planner's estimate multiplies effect reliabilities.
- **Evidence.**
  - 0035–0037 step 0: the estimate was 0.4878 < 0.5, so the search was widened, with all 28 predictions of the batch confirmed.
  - The declaration listed records only to 0021.
- **Refuted by** a run where updated reliabilities change a choice wrongly.
