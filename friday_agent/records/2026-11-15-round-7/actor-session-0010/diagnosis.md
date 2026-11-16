# Diagnosis of episodes 0037 and 0038

Both runs started from the same start (start 2 of the last session): bottle A outside the volume at (0.5679, 0.3494), and bottle B in the drawer's volume at (0.458, −0.0495).
- **0037** ran the hand-over before last (bundle A). It was already diagnosed last session (previous/diagnosis.md D1, D4).
- **0038** ran my last hand-over (bundle B).

**Verified** means a record shows it. **Hypothesis** means the records agree with it but do not show it.

## What went as the last session said (verified, 0038)

| claim of the last session | record |
| --- | --- |
| S4: `moved` lists only origins that are empty now | search.jsonl line 9: `moved` [] while a bottle stands 0.0024 m from the emptied origin (in 0037 it was latched) |
| S1: the scene's change is not a deviation | line 9: `changes` [{moved (0.5679, 0.3494)→(0.4603, −0.05), by scene, hand_d 0.3329}]; line 10: `grasp_handle` judged `as_predicted`, deviations [] (0037: deviated) |
| D6: support lists brought up to date | line 3: estimate 0.6016 in one pass (0037: 0.4878, after widening) |
| S5: effect `hand_released` | line 6: `ee` predicted (0.4515, 0, 0.2613), observed (0.4515, −0.0001, 0.2619), confirmed |
| reliabilities in the `start` row | line 1: 0.913 / 0.8636 / 0.85 / 0.9474 / 0.8333, as expected |

All 7 predicted facts of 0038 were confirmed, and both steps were judged `as_predicted`.

## The scene (verified)

- Bottle A went from (0.5679, 0.3494) to (0.4603, −0.05), into the drawer's path, between steps 940 and 980:
  - frames 8TDG (step 940, two bottles at the right) and GN6R (step 980, one beside the cabinet);
  - the hand was high, 0.33 m away (`hand_d` 0.3329);
  - frame H42N (step 1198) shows it standing in the path while the hand holds the bar.
- The monitor reported `bottle_gone_from_place` at 1060 (digest), as in 0037.
- This is the third time a bottle came to stand at (0.4603, −0.05) (0034, 0037, 0038).

## D1. 0038 step 1198: no sequence; `relocate_bottle` offered nothing (concerns: the candidate generator, through the solver it asks)

**Record.**
- search.jsonl line 11: only `pull_drawer` was considered (it was excluded by `path_clear`), in passes with limit 3 and 6. `stopped_by` null.
- `grasp_handle` offered nothing, because the hand holds the bar.
- `solver_calls` 5. INDEX.md: call 113 `solve_ik` failed `ik_failed`, calls 114–117 ok.
- The episode ended at 1198 with 1792 steps left (line 13).

**Explanations considered.**

| | explanation | for | against | verdict |
| --- | --- | --- | --- | --- |
| a | The +90 neck pose (0.4603, −0.05, 0.122), seeded with the bar-holding joints, got no answer. −90 had no margin above 0.15 at the two clear places. | Only the path of the code below gives exactly 1 failed + 4 answered calls: (0.61, 0.25) and (0.58, 0.27) are not clear, since the placed bottle is 0.005 / 0.038 m away. At (0.66, 0.31), the raised carry (placed bottle 0.013 m from the path): +90 j1 fails; −90 j1, j2 and j3 are answered. At (0.68, 0.22), unraised (0.0708 m): +90 j1 is cached as None, and −90 j2 is answered. At step 0 the −90 margin was 0.15 (line 3), which does not pass "> 0.15". | The export keeps no inputs of the solver calls: the poses are inferred from the code and the count. | **verified by count and code; the margins of −90 are a hypothesis** |
| b | `moved` hid the bottle | – | line 9: `moved` [] | refuted |
| c | No place was clear | – | The solver is asked only for a clear place, and 5 calls were made | refuted |
| d | A bound was reached | – | `stopped_by` null; 10 of 120 solver calls | refuted |

**Why the seeded call failed: not decided.**
- 0034 search 1 (support list of `reachable`): the same pose, seeded from a hand at the bar, was answered (margin 0.557). The bar there was at a different place: grasp EE (0.3919, −0.1563) in 0034 against (0.3951, −0.1616) in 0038.
- 0038 search 0: from the start configuration it was answered (0.539, at 2 mm distance).
- So either the seed decides, or the solver is not repeatable.
- **What tells them apart:** the evidence `neck IK seeds: observed: …, start: …` of the next record (M1).

**Effect.** The episode stopped with a recoverable task, and `conclude` said `recover_not_stop` violated (line 13).

## D2. The expectation for a 0037-like run was wrong (concerns: the composition, through D1)

- previous/expected_outcomes.md, "0037-like": `relocate_bottle -> grasp_handle -> pull_drawer` after the grasp. The record shows no sequence.
- The binding I expected, (0.66, 0.31) with lift about 0.203, is the place the generator reached (D1a). Only the solver answer was missing.

## D3. `conclude` wrote "execution None" for both steps (concerns: the model's account, no decision)

- line 13: "relocate_bottle: execution None, judged as_predicted".
- The history entry keeps how the execution ended under a name I do not read. Which name it is, the record does not show.
- `past()` was not affected: it reads the judgement.

## Not explained

- Why the scene moves bottles, and why to the same point (0.4603, −0.05) three times.
- Whether 0037/0038-like runs fit in 3000 steps once the relocation is offered (**hypothesis**):
  - relocation from the bar 1154 steps (0034), grasp 346 (0038 852→1198), pull about 162 (0035/0036).
  - From step 1198 that gives a goal at about 2860–2960, close to the end of the budget.
