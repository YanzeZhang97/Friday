# Changes against my last hand-over

The evidence is in `diagnosis.md` (D1–D6).
- **Verified** marks what a record shows.
- **Hypothesis** marks what only a run can show.

## Model (`program.py` functions and `skill_model.json`)

**C1. Bottles are a list, and relocation is bound to one of them** (D1).

New and changed facts:

| fact | what it is |
| --- | --- |
| `bottles` | every bottle-like candidate, masks within 3 cm merged; replaces `bottle` |
| `bottles_in_sweep` | a count |
| `bottle_in_sweep` | the count > 0 |
| `moved` | origins of this episode's relocations seen emptied, in order |
| `placed` | standing bottles seen at the places used, in order |
| `obstacles` | now includes every bottle |

- `relocate_bottle.candidates`: one candidate per standing bottle in the sweep that is not in `moved`, best score first. The role is bound to that bottle's x, y.
- The predicted state carries `moved` and `placed`, so a second relocation is planned for the remaining bottle and avoids the first bottle's place.
- **Evidence (verified):** 0021 `search:6` (D1).
- **Expected:**
  - In a 0021-like start: one search chooses relocate → relocate → grasp → pull, with no failed step and no revision.
  - In one-bottle starts: the same sequence and bindings as 0018/0020.

**C2. Effects of `relocate_bottle` split in two** (D1, D2).

| effect | predicts | tolerance |
| --- | --- | --- |
| `out_of_sweep` (`relocate_predict`) | `bottles_in_sweep` = n − 1, `bottle_in_sweep`, `moved` + origin | 0 / 0 / 0.03 |
| `placed_upright` (`relocate_predict_placed`) | `placed` + place | 0.03 |

- `placed_upright` also claims that bottles placed before still stand.
- Support and counterexamples were brought up to date:
  - 0021 relocation 1 is support for the new `out_of_sweep` claim.
  - 0021 relocation 2 is a counterexample to `placed_upright` (the earlier bottle fell).
- **Expected:** a later topple of a placed bottle makes `placed` contradicted, so the step is judged failed. It no longer passes as as_predicted.

**C3. Completion and deviation checks look at every bottle** (D2).
- `relocate_completion`: holds when a standing bottle is within 0.05 m of the place and nothing bottle-like is left at the origin.
- `bottle_changes`, used by all three skills, reports a deviation for:
  - a bottle-like thing lying where none lay before;
  - a standing one at a position where none stood before (the binding's place excepted).
- A bottle merely not seen is not a deviation. This avoids false revisions; the revisions bound is 2.
- **Evidence (verified):**
  - 0021 `search:11`: `deviations: []` with a bottle lying at (0.6828, 0.2357).
  - 0018–0020: no candidate other than the real bottles reached score ≥ 0.3 in any observation, so no false deviation is expected (**hypothesis** for other scenes).

**C4. New advisory condition `relocate_bottle.carry_clear`** (learned; D2).
- It holds when no standing bottle-like thing lies within 0.07 m of the straight carry path (the records' carry).
- It is `unknown` when the carry must be raised (E1): never tried.
- Support: 0009–0018, 0020, 0021 relocation 1 (the other bottle at 0.097 m). Counterexample: 0021 relocation 2.

**C5. Other conditions and parameters.**
- `place_clear` also keeps 0.05 m plus 0.023 from every entry of `placed`.
- `reachable` (solver, required) also asks for IK at the raised carry end when `lift` > 0.14.
- `place_tried` now holds for (0.66, 0.31), from the one record 0021 relocation 2.
- New parameter `lift` (carry height above the grasp).

**C6. `bottle_in_sweep` is false when the segmentation answers and nothing bottle-like is seen.**
- It was null before, which made `path_clear` unknown and would have stopped the pull at 0.075 by its guard.
- Never seen in a record (**hypothesis**: a start without a bottle). It rests on the bottle being found at score ≥ 0.91 in every observation of 0005–0021.

**C7. `cost_steps`:** relocate 560 → 870, grasp 600 → 345, pull 220 → 165 (D6, verified). These only affect tie-breaking.

**C8. Support, counterexamples and scope** of every condition and effect now include 0018–0021, one entry per record.

**Unchanged:** the handle perception, the grasp plan (2 mm shift threshold), the goal, every condition of `grasp_handle` and `pull_drawer`, and their predicted values.

## Execution (`execute`, `finish`)

**E1. The carry of `relocate_bottle` is raised when a standing bottle is near its path.**
- Lift = the tallest such top (placed bottles 0.155) + 0.05, at least 0.14, for things within 0.07 m of the straight path.
- The lift is computed in `relocate_candidates` and passed as the parameter `lift`.
- Otherwise the carry stays at z_meas + 0.14 as before.
- **Evidence (verified):** D2. Frames LS36 and N3XW; the path passed 0.015 m from a bottle whose top (0.152) was above the carried bottle's bottom (0.14).
- **Expected:**
  - In one-bottle starts and for 0021's first carry (0.097 m): no change.
  - In a 0021-like second relocation: lift about 0.20, carry at EE z about 0.33. The first bottle stays standing.
  - **Hypothesis:** never run. Reachability is checked by the solver before the step; the stability of the carried bottle at that height is not known.

**E2. `finish`'s bottle end check reports every place and every bottle-like thing lying.** Report only, no motion (D5).

Every other motion is unchanged.

## Monitor (`monitor.py`, `monitor_spec.json`)

**M1. `max_requests` 100 → 150 for each feature.**
- **Evidence (verified):** D3, 0021 checks 2020–2820 were invalid.
- 300 requests in all is the episode's limit now. At one check every 20 steps, a declaration at step S ≤ 2980 needs S/20 + 1 per feature.
- **Expected:** valid checks to the end of any run up to 3000 steps.

**M2. "Pulling" also asks that the gripper axis does not point down** (vertical component ≥ −0.8, new parameter `pull_axis_min_z`).
- Level is 0, the 30° pitch is −0.5, the neck grasp is −1.
- **Evidence (verified):** D4, step 1120.
- **Expected:**
  - No `pull_stalled` and no `held` from a bottle grasp.
  - No change during real pulls: the axis is 0 and −0.5 there. In 0014 the reached quaternion gives −0.50.

**M3. `bottle_lying` and `bottle_in_drawer_path` are judged on every bottle-like candidate** (score ≥ 0.3), not only on the tracked one.
- A lying bottle is no longer excused because the hand is near. Only a lifted one is.
- **Evidence (verified):** D2, monitor steps 1360–1400.
- **Expected:** a toppled bottle gives `bottle_lying` within two checks and one cancel. No event in 0018–0020-like runs: no lying candidate ≥ 0.3 was seen there.

**Declaration:** `friday_agent` 0.9.0; sources for M1, M2 and the lying thresholds (0021 values); `counterexamples` lists D2–D4; `evidence_refs` add 0018–0021.

**Unchanged:** schedule, stall rule and guard, goal rule, tracking and displacement rule.
