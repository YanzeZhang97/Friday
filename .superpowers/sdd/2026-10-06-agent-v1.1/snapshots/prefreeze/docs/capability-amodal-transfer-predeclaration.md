# Amodal corrector, cross-object validation: pre-declaration

Frozen 2026-09-30 before the first scene-2 run. Design: [2026-09-28-amodal-cross-object-design.md](superpowers/specs/2026-09-28-amodal-cross-object-design.md). Sub-project A ([capability-amodal-results.md](capability-amodal-results.md)) learned the coefficients of `c_corr = c_raw - k(key) * D * d` from contact on the cheese box and the two cans in LIBERO's living-room scene 1. This sub-project applies those tables, unchanged, in living-room scene 2 to four objects never grasped: the ketchup bottle, the orange juice and milk boxes (all in the `tall` hd bin, never populated in training) and the butter (`flat` bin, populated by the cheese), zero-shot and then with learning continued.

## Scene and layouts

Scene 2 (`libero_90` task 51): the same table, robot, cameras and basket; seven grocery objects. Measured dimensions (footprint x height, mm, from `scripts/measure_specs.py`): cans 63 x 62 x 76; cheese 81 x 43 x 18; ketchup 56 x 37 x 146; orange juice and milk 53 x 52 x 131; butter 76 x 40 x 17. Grasp families: box family (closing across the short side at the box's yaw) for cheese and butter; centre grasps with four closing angles for the rest.

144 states: 4 held-out targets x 6 parents (A-variant bands blocked / tight / near / free = 1 / 2 / 2 / 1) x variants A/B x 3 perturbations; two neighbours per layout drawn from the other six objects; the remaining four objects parked at fixed spots outside the workspace ((-0.30, -0.45), (-0.45, -0.35), (-0.30, 0.50), (-0.45, 0.40), (0.10, -0.52), (0.10, 0.55)), known exactly to the planner like scene 1's ketchup; three plans per state as in the pilot (432 plan evaluations per run). Layout set: `outputs/pilot/transfer_scene2/layouts.json` (seed 2028).

Width gate: `w_est_u` is the extent along the closing axis of the estimate's points within +-15 mm of the executor's grasp height (fallback: the whole cloud below 10 points), because the bottle is gripped near its neck.

## Runs

All sequential, order seed 0, slowed closing, SAM3 in the loop.

| run | corrector | updates | purpose |
| --- | --- | --- | --- |
| x_none | none (k = 0) | - | floor; truth k per held-out object; signal rows |
| x_priv | per-object constant bias measured from `x_none` (median raw error vector over intended-object, non-gross grasps) | - | ceiling (privileged) |
| x_binned_frozen | `o_binned_s0` state | frozen | zero-shot, binned |
| x_global_frozen | `o_global_s0` state | frozen | zero-shot, global |
| x_param_frozen | `o_param_s0` state | frozen | zero-shot, parametric |
| x_binned_online | `o_binned_s0` state | learning continues | few-shot, binned |
| x_param_online | `o_param_s0` state | learning continues | few-shot, parametric |

## Analysis

Per held-out object, over the estimates whose grasp closed on that object (intended-object contacts): median corrected error, fraction within the object's margin `(0.079 - 2 w) / 4` (w = min half extent for box-like objects, max otherwise: ketchup 5.7 mm, milk and orange juice 6.5 mm, butter 9.9 mm), and per-object grasp success over its calls, paired against `x_none` and `x_priv` by call. Gain on an object = (success_run - success_none) / (success_priv - success_none). Sub-project A showed that success separates structures only when their errors straddle an object's margin; the residual is the primary structural metric, success the secondary one.

## Criteria

- **B-1 (flat object, seen bin, zero-shot)**: butter under `x_binned_frozen` and `x_param_frozen`: median corrected error <= 3 mm; under `x_global_frozen` >= 8 mm. Holds when both parts hold.
- **B-2 (unseen bin, zero-shot)**: for each tall object: `x_binned_frozen` leaves the raw error (median within 2 mm of `x_none`'s); `x_param_frozen` reduces the median error to <= 50% of `x_none`'s; success gain under `x_param_frozen` >= 0.7 for at least two of the three tall objects. Reported alongside: `x_global_frozen`'s error and gain, and the parametric line's prediction at each object's median hd against its truth k.
- **B-3 (few-shot)**: `x_binned_online` and `x_param_online`: for each tall object, on the grasps after the 5th used observation in its bin, median corrected error <= 5 mm and success gain >= 0.9.
- **B-4 (structure)**: B-1's global part holds and, on the tall objects, median error orders param < global < binned with the paired (by estimate) difference param minus binned having a CI below 0 for every tall object.
- **B-5 (reported)**: contact-signal accuracy per held-out object in `x_none` (residual against the true residual at closing), width-gate rejections per object, identity-error and no-contact rates per object (confusions with parked look-alikes included).

Report: `outputs/pilot/amodal_transfer_report.{md,json}`.
