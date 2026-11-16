# Lessons of this session, as rules

Each rule's evidence is **verified** in the records named. The rule itself is a **hypothesis** for other tasks.

## 1. A solver failure from one seed does not show a pose is unreachable

- **Applies when** a generator or a condition excludes a binding because the IK seeded with the current joints gave no answer, and the arm is far from where the pose was last solved (for example, holding something).
- **Evidence.**
  - 0038 call 113: `ik_failed` for a neck pose from the bar-holding seed.
  - The same pose was answered from the start seed (0038 search 0) and from another bar seed (0034 search 1).
  - Asking only one seed cost the episode: no sequence, with 1792 steps left.
- **Do instead.** Ask from a second seed (the start configuration), then unseeded, within a budget.
- **Refuted by** a pose answered only from the fallback seed whose motion from the current configuration then fails.

## 2. A generator that returns nothing must say why

- **Applies when** a candidate generator filters by several tests (clearance, solver, margins).
- **Evidence.** 0038 search 2 recorded only "no sequence". Its cause had to be read from the count of the solver calls (INDEX.md 113–117) and the path of the code.
- **Do instead.** Print the reason per option, and pass it to the end-of-episode account.
- **Refuted by** nothing in these records. It costs no decision.

## 3. Set a threshold at the nearest success that was seen, not inside the gap that was never tried

- **Applies when** one record succeeded at distance A and one failed at distance B < A, and the rule is a threshold between them.
- **Evidence.** The carry passed at 0.097 m (stood) and at 0.015 m (toppled) in 0021. The rule at 0.07 would have sent an unraised carry 0.0708 m past a bottle in a 0038-like scene.
- **Refuted by** a raised carry that fails where an unraised one would have worked.

## 4. Check a fix of the last session against the next record, line by line

- **Applies every session.**
- **Evidence.** 0038 verified S1, S4, S5 and D6 (diagnosis.md table), and showed that S4 alone did not make the relocation available (D1).
- **Refuted by** nothing. A fix that removes one filter can uncover the next one.
