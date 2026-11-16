# What I expect when the revised model runs

Every line is a **hypothesis**, written so that the record of a run can show it right or wrong.

## Common to every run

- **`start` row reliabilities.**
  - `out_of_sweep` 0.95
  - `holds_bar` 0.9167
  - `depth` 0.8696
  - `opening` 0.85
  - `hand_released` 0.8571
  - `carry_clear` 0.9091
- **Observations.** Observation 0 has `changes` and `grasp_depth` unknown.
- **Solver calls in planning.** At most about 20.
- **Unknown conditions.** `place_tried` is unknown only when (0.58, 0.27), (0.68, 0.22) or (0.57, 0.35) is bound.

## A start like 0037/0038 (one bottle in the volume, one outside)

| what the scene does | searches | goal |
| --- | --- | --- |
| nothing (as 0035) | `relocate_bottle -> grasp_handle -> pull_drawer` (about 0.61, one pass); `grasp_handle -> pull_drawer` (about 0.68); `pull_drawer` | goal at about 1360; declared about 1440/1450 |
| other bottle to the table front (as 0036) | as above | as above |
| other bottle into the path during the grasp (as 0037/0038) | see below | see below |

The run like 0037/0038:

- **Search 0 and step 852.** As in 0038. The relocation evidence names its neck seeds: "observed: answered".
- **Search 2 at step 1198.**
  - Chosen: `relocate_bottle -> grasp_handle -> pull_drawer` (estimate about 0.52, one pass). This counts as revision 1.
  - Binding: bottle (0.4603, −0.05), place (0.66, 0.31), lift about 0.203, yaw +90.
  - Neck evidence: "observed: no answer, start: answered" (or "observed: answered").
  - If the raised carry end has no margin, then (0.68, 0.22) or (0.57, 0.35), raised, with `place_tried` unknown.
- **The relocation step (from the bar).**
  - `holding_handle` false and `ee` home are confirmed.
  - `moved` observed [[0.458, −0.0495]] against predicted [[0.4603, −0.05]], confirmed.
  - `placed` has two entries.
  - `changes` shows "relocated … by robot (intended)", and the first placed bottle is unchanged.
  - It takes about 1150–1250 steps (0034: 1154).
- **Then.**
  - `grasp_handle` (first variant) is chosen at about 2400.
  - `pull_drawer` is chosen at about 2750.
  - The goal is observed at about 2900–2960.
- **Where I expect failure: the step budget.**
  - The declaration needs about 80–90 steps after the goal, so I expect `step_budget` or `program_end` without a declaration.
  - If the relocation is slower than in 0034, the pull may be cut short. Its guard stops it below 90 steps left, so the opening may stay under 0.14.

## Start 1 (two bottles outside, 0032–0034)

- Nothing moves: `grasp_handle -> pull_drawer`, then `pull_drawer`. Goal at about 520.
- A bottle moves into the path during the grasp (as 0034):
  - `relocate_bottle -> grasp_handle -> pull_drawer` from the bar, one revision;
  - unraised carry (nearest pass 0.111 m);
  - goal at about 2020.

## Starts that differ

| start | expected |
| --- | --- |
| A bottle stands 0.07–0.095 m from the carry path | Raised carry (new); the solver is asked for the raised end |
| The first four places are blocked | (0.57, 0.35), `place_tried` unknown |
| Nothing is clear or reachable | No sequence. stdout and `conclude` give the line "relocate_candidates: no candidate …" with the reason per place |
| A bottle lying in the volume | No candidate, no sequence. **Expected failure** |
| A bottle moved into the path during the pull | Monitor cancel `bottle_in_drawer_path`, `pull_drawer` judged failed, then a relocation from a pitched hand (never tried). **Weak** |
| Neutral ordering | The same sequences: in these starts they are the only complete ones |

## What would show me wrong

- No sequence at step 1198 of a 0038-like run.
- A neck pose with "start: answered" whose execution from the bar does not reach the pre-grasp ("pre-grasp not reached").
- A widened search in start 2 at step 0.
- More than 24 fallback solver calls.
