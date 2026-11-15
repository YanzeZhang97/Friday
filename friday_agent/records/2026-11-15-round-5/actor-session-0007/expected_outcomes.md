# What I expect when the revised model runs

- Everything here is a **hypothesis** until a run shows it.
- "As in 0018" quotes a verified record; that the new run repeats it is not verified.
- "search" means `trace/search.jsonl`; "digest" means `digest.md`.
- Reliabilities from the declaration:

| claim | records for / against | reliability |
| --- | --- | --- |
| out_of_sweep | 13 / 0 | 0.933 |
| placed_upright | 12 / 1 | 0.867 |
| holds_bar | 13 / 1 | 0.875 |
| depth | 11 / 2 | 0.80 |
| opening | 11 / 2 | 0.80 |
| carry_clear | 12 / 1 | 0.867 |

## 1. One standing bottle in the sweep, drawer closed (0018, 0020 and the 0009–0017 starts)

- **Observation 0:**
  - `bottles` has one entry, standing, `in_sweep` true.
  - `bottles_in_sweep` 1, `moved` [], `placed` [].
  - `drawer_opening` 0.0 (segmented).
  - Unknown: `grasp_depth` only.
- **Candidates:**
  - `relocate_bottle`: one, place (0.61, 0.25), yaw 90, **lift 0.14**, evidence "carry 0.14 above the grasp".
  - `grasp_handle`: `first`, plan shift as in 0018 ((0, 0, 0)) or 0020 ((0.002, −0.0041, −0.0004)).
- **Chosen:** relocate → grasp → pull.
  - Estimate ≈ 0.49 (0.933² · 0.875 · 0.8 · 0.8), so there is a second, widened pass with the same choice.
  - The same choice is made under `neutral`.
- **Steps:**
  - relocate as_predicted: `bottles_in_sweep` 0, `bottle_in_sweep` false, `moved` [origin], `placed` [[≈0.609, ≈0.245]] confirmed; completion holds.
  - grasp as_predicted: depth −0.0034 to −0.0045.
  - pull as_predicted: opening 0.146–0.148 held.
  - 3 executed, 0 revisions.
- **Motions:** the same as in 0018/0020, so the steps match within about 10.
- **Digest:** `pull_stalled` cancel at 1360; `declare_done` at 1440 confirmed at 1450. No `bottle_lying`, no `grip_slipping`.
- **Wrong if:**
  - a `bottle_lying` event or a deviation appears in such a run (false check);
  - the lift is not 0.14;
  - the relocation is judged anything but as_predicted.

## 2. Bottle outside the sweep (0019)

- `bottles_in_sweep` 0. No relocate candidate.
- grasp → pull, estimate ≈ 0.56: one pass only. In 0019 there were two passes at 0.4408.
- Declared at 590 as in 0019.

## 3. Two standing bottles in the sweep (0021)

- **Search 0:**
  - relocate candidates: both bottles, best score first, each to (0.61, 0.25) with lift 0.14 (the other bottle is 0.097–0.10 m from each path).
  - In the predicted state after the first relocation, the second bottle is offered with place **(0.66, 0.31)** and **lift ≈ 0.205**, and `carry_clear` unknown. Reason: (0.61, 0.25) is in `placed`, and (0.58, 0.27) is 0.036 m from it.
  - Chosen: relocate(first) → relocate(second) → grasp → pull, estimate ≈ 0.22–0.26, widened pass.
- **Step 1:** as_predicted. `bottles_in_sweep` 1, `moved` [[0.4472, −0.037]], `placed` [[0.6093, 0.2457]]. **No revision.**
- **Search 1:** the second bottle to (0.66, 0.31), lift ≈ 0.202 (the observed top 0.1524 + 0.05). `reachable` holds only if IK answers at about (0.66, 0.31, 0.32).
- **Step 2:**
  - stdout `bottle relocation` shows `carry_lift` ≈ 0.20, carry legs at EE z ≈ 0.33.
  - The first bottle is still standing at observe-3.
  - `placed` has two entries, confirmed; no deviation.
  - Monitor: no `pull_stalled` at the second bottle's grasp (M2).
- **Then** grasp, pull, declaration:
  - about 2450–2550 steps in all;
  - 4 executed, 0 revisions;
  - monitor checks valid to the end (M1), about 250 feature requests.
- **Where it can fail:**
  - The raised carry (never run): an IK failure gives no candidate and no complete sequence, so nothing more is executed.
  - Swinging of the carried bottle at z 0.33.
  - Under `neutral` the order of the two bottles may be reversed. The second carry then goes from (0.4472, −0.037) to (0.66, 0.31), past (0.61, 0.25), and is raised as well.
- **If the first bottle falls anyway:**
  - the step is judged failed (`placed` contradicted) and deviated (lying);
  - the monitor gives `bottle_lying` and one cancel.

## 4. Other starts no record shows

| start | expected | record will show |
| --- | --- | --- |
| no bottle at all | `bottles` [], `bottle_in_sweep` false → grasp → pull | like 0019 |
| bottle not segmented (prompt does not answer) | `bottles` null, `path_clear` unknown → up to 2 focus observations, then grasp → pull | pull guard stops at 0.075 unless a look shows the path clear |
| a bottle lying in the sweep | no relocate candidate; grasp/pull excluded | **failure**: no complete sequence, nothing executed |
| three standing bottles in the sweep | 3 × relocate + grasp + pull (5 deep) | **likely failure** by the step budget: about 870 × 3 + 345 + 165 + 90 > 3000 |
| places occupied by other things | later places (0.58, 0.27), (0.68, 0.22): `place_tried` unknown, lower estimate | untried places |
| cabinet shifted 2 mm–10 cm | plan shifted (as 0020, 0021) | as in section 1 |
| another object (bowl, plate) in the drawer's path | not seen by the model | **failure mode**: pushed |
| drawer already open | as in my last expectations (finish only, or regrasp) | never tried |

## 5. What would show a change wrong

- **C1/C2:**
  - a relocation judged failed while its bound bottle stands at the place and the others are where they were;
  - a list compare `moved`/`placed` reported contradicted with equal content (an ordering problem).
- **C3:** a deviation in a run where frames show nothing moved.
- **C6:** a start with a bottle missed by the segmentation and pushed by the pull.
- **E1:** a raised carry that drops or swings the bottle, or IK refusing the raised carry end.
- **M1:** an invalid check (missing_input) before step 3000.
- **M2:**
  - a `pull_stalled` while the hand points down;
  - no `pull_stalled` at the drawer's stop (it would mean the axis test excluded a real pull).
- **M3:** a `bottle_lying` with no lying bottle in the frame.
