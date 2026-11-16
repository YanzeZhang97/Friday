# What I expect when the revised model runs

Every line is a **hypothesis**, written so that the record of a run can show it right or wrong.

## Common to every run

- **Facts.** Observation 0 has two unknown facts, `grasp_depth` and `changes` (nothing to compare yet). Every later observation has `changes`: [] when nothing changed.
- **Unknown conditions.** None, except `place_tried` when a place other than (0.61, 0.25) or (0.66, 0.31) is bound.
- **Reliabilities in the `start` row.**
  - `holds_bar` 0.913
  - `depth` 0.864
  - `opening` 0.85
  - `out_of_sweep` 0.947
  - `hand_released` 0.833
- **`conclude` row:**
  - `task` "complete" when the goal was observed and nothing was attributed to the robot;
  - scene moves are listed under `no_unintended_effect` as "Not the robot's".

## Start 1: two bottles outside the volume (0032, 0033, 0034)

| what the scene does | sequences chosen | revisions | judgements | goal / declaration |
| --- | --- | --- | --- | --- |
| nothing (0032) | `grasp_handle -> pull_drawer` (estimate about 0.67, was 0.56); `pull_drawer` | 0 | both as_predicted | goal at about 520; declared 600/610 |
| bottle to the table front (0033) | as 0032 | 0 | `grasp_handle` as_predicted | as 0032 |
| bottle into the drawer's path during the grasp (0034) | `grasp_handle -> pull_drawer`, then `relocate_bottle -> grasp_handle -> pull_drawer`, then `grasp_handle -> pull_drawer`, then `pull_drawer` | **1** (was 2) | all as_predicted | as 0034: goal at about 2020, declared at about 2100/2110 |

- **0033-like: observation 1.** `bottles` holds 2 entries (was 1). `changes` holds `moved` from (0.5832, 0.2255) to about (0.8597, 0.0961), `by` "scene", with `hand_d` about 0.26.
- **0034-like: observation 1.** `changes`: `moved` to (0.4603, −0.05), `by` scene. There is no deviation.
- **0034-like: search 1.**
  - The estimate is about 0.50.
  - `pull_drawer` after `relocate_bottle` is not complete: `holding` fails on the predicted false.
  - The relocation binds (0.4603, −0.05) to place (0.61, 0.25), lift 0.14.
- **0034-like: the relocation step.** `hand_released` is confirmed: `holding_handle` false, and `ee` within 0.03 m of (0.4515, 0, 0.2613).
- **0034-like: search 2.** Only `first` is offered (one pass, no widening).

## Start 2: one bottle in the volume (0035, 0036, 0037)

| what the scene does | sequences | revisions | goal / declaration |
| --- | --- | --- | --- |
| nothing (0035) | `relocate_bottle -> grasp_handle -> pull_drawer` in **one pass** (estimate about 0.60, was 0.4878 after widening); then the rest | 0 | goal at 1360, declared 1440/1450 |
| other bottle to the table front during the grasp (0036) | as 0035; observation 2 `changes` `moved … by scene`, `bottles` 2 entries | 0 | as 0035 |
| other bottle into the path during the grasp (0037) | after the grasp, `relocate_bottle -> grasp_handle -> pull_drawer` (was: no sequence) | 1 | see below |

- **0037-like: binding.** (0.4603, −0.05) is bound. (0.61, 0.25) is occupied and (0.58, 0.27) is too near the placed bottle.
- **0037-like: place.** I expect (0.66, 0.31) with `lift` about 0.203: the placed bottle is 0.013 m from the path. `carry_clear` holds.
  - If the solver gives no margin above 0.15 for the raised carry end, I expect place (0.68, 0.22) at lift 0.14 instead, with `place_tried` unknown.
- **0037-like: the relocation step.**
  - `moved` is observed as [[0.458, −0.0495]] against the predicted [[0.4603, −0.05]], and is confirmed.
  - `placed` has two entries.
- **0037-like: where I expect failure (step budget).**
  - The relocation from the held bar took 1154 steps in 0034.
  - Grasp, pull and release add about 550.
  - So the goal is observed at about 2900–2960.
  - The monitor's declaration needs about 80–90 more steps. I expect it **not** to fit: the episode ends by `step_budget` or `program_end` with the drawer about 0.147 open.
  - `conclude`: `task` "complete" if the goal was observed (the declaration is the monitor's, not the model's).

## Starts that differ from the records

- **The scene moves a bottle within 0.20 m of the hand's path.** It is attributed to the robot: a deviation and one revision. This is a false blame I accept.
- **A topple or push by the arm or the carried bottle.** A deviation (`toppled`, `moved` or `gone` by robot), and `conclude` reports `no_unintended_effect` violated.
- **A bottle lying in the volume at the start.** It has no candidate, so no sequence is found. `conclude`: `recover_not_stop` violated. **Expected failure.**
- **Two bottles in the volume.** Two relocations (as 0021–0023), with the second carry raised if it passes the first. Goal at about 2300.
- **Three or more bottles in the volume.** Expected to run out of steps.
- **A bottle at (0.61, 0.25) at the start.** The next clear place is used, and `place_tried` is unknown for (0.58, 0.27) and (0.68, 0.22).
- **A bottle moved into the path during the pull.**
  - Monitor `bottle_in_drawer_path` cancels.
  - `pull_drawer` is judged failed (opening contradicted).
  - Then `relocate_bottle` from a pitched hand, and `grasp_handle` regrasp: both never tried. **Weak.**
- **Neutral ordering.** The same sequences: in these starts they are the only complete ones. `relocate_bottle -> pull_drawer` is no longer complete.

## What would show me wrong

- A `changes` entry `by` "scene" for a bottle the hand demonstrably touched.
- `hand_released` contradicted.
- A widened search at step 0 of start 2.
- No sequence in a 0037-like run.
- A declaration step that differs from the table above on like starts.
