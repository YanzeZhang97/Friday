# Amodal corrector learned from interaction: pre-declaration

Frozen 2026-09-27 before the first full run. Design: [2026-09-27-amodal-corrector-design.md](superpowers/specs/2026-09-27-amodal-corrector-design.md). Question: can the 12 mm toward-camera bias of upright objects found in regime P ([capability-perception-results.md](capability-perception-results.md)) be corrected by a fixed code structure whose only free values are filled from the robot's own contact and lift signals, with ASPIRE's SAM3 estimator (identity errors included) in the loop?

## Structure under test

`c_corr = c_raw - k(key) * D * d`: `d` the horizontal unit vector from the estimated centre toward the camera that produced the cloud, `D` the cleaned cloud's extent along `d`, `k` dimensionless, `key = (hd_bin, elev_bin)` with `hd = H / D` (visible height over depth extent; edges 0.6, 2.0 → flat / medium / tall) and the camera elevation (edges 50°, 70° → low / mid / high). Cheese box: (flat, low); cans: (medium, low).

Learning signal (agent-observable only): during a 60-step closing ramp, the first control step at which each finger pad reports contact and the pad's inner-face position then (robot kinematics), the final pad gap, whether a pad was already in contact when the ramp started; after the lift, whether the gap stays above 4 mm. Contact-derived centre along the closing axis `u`: `face_first · u − sign_first · gap / 2`. Observation `k_obs = −((c_contact − c_raw) · u) / (D · (d · u))` clipped to [−0.5, 1], skipped when `|d · u| < 0.5`, gap < 4 mm, or the gap differs from the estimate's own extent along `u` by more than 20 mm. Update: per-key median of the observations (`k = 0` with none). Variants: `global` (one key), `param` (`k = a + b·hd`, ridge 1), `bandit` (Thompson sampling over k ∈ {0, 0.1, 0.2, 0.3, 0.4} per key from the held-after-lift bit).

Truth enters only the evaluation: true residuals, the truth k per key (median over non-gross estimates of `(c_raw − c_true) · d / D`), whether the fingers closed on the intended object, and whether the corrected estimate is within half the grasp slack. The learner's update methods reject inputs whose names contain `true`, `truth` or `err`.

## Runs

The 336 pilot states (112 `transfer_v2` layouts × 3 perturbations), the three plans per state as in regime P, one sequential process per run in a random order fixed by the order seed; `est0` corrected once per state, later calls with the current k; the corrector updated after every executed grasp. All runs use the slowed closing.

| run | structure | signal | k source |
| --- | --- | --- | --- |
| o_none_s0 | – | – | 0 (floor) |
| o_priv_s0 | – | – | Stage A per-object bias (ceiling, privileged) |
| o_binned_s0, s1, s2 | binned | contact | learned |
| o_global_s0 | global | contact | learned |
| o_param_s0 | param | contact | learned |
| o_bandit_s0 | binned | binary | learned |

Reference: `p_raw` (0.190) and `p_corr` (0.430) from regime P with the binary close.

## Analysis

Success comparisons are paired on (layout, perturbation, plan) with a parent-level bootstrap. The state order is split into 6 windows of 56 states; "final third" = the last 112 states. Gain fraction of a run on a set of states = (success_run − success_none) / (success_priv − success_none) on those states.

## Criteria

- **A-1 (learns)**: every `binned` ordering: final-third gain fraction ≥ 0.8 and the paired difference against `o_none` on the final third has a CI excluding 0.
- **A-2 (fast)**: cans' key (medium, low): `|k − k_true| ≤ 0.05` from the 20th used observation of that key onward, `k_true` = median truth k of that key in `o_none` (expected ≈ 0.19).
- **A-3 (structure)**: `binned − global` paired over all plans > 0 with CI excluding 0, and for at least one object the per-object grasp success under `global` is below `binned` with CI excluding 0.
- **A-4 (good enough, not zero)**: cans' estimates whose grasp closed on the intended object, final third: median corrected error ≤ 5 mm (raw 13 mm) and the fraction within half the slack (4.25 mm) ≥ 0.9 × the same fraction in `o_priv`; the residual distribution is reported (expected median 2–3 mm).
- **A-5 (signal value, reported)**: observations needed for A-2 against the bandit's pulls until its best arm is 0.2 and stays; final-third success of `bandit` against `binned` (paired).
- **A-6 (signal accuracy)**: `o_none`'s learning rows with a contact on the intended object: median |residual_u − true_residual_u| ≤ 2 mm overall and ≤ 1 mm when no finger was in contact when the ramp started (reference: the object's true position when the ramp starts).
- **A-7 (slowed closing is neutral)**: `o_none` vs `p_raw` and `o_priv` vs `p_corr`: paired success difference within ±0.03 or CI including 0.
- `param`: reported (final-third gain fraction, fitted (a, b), predicted k at hd 0.3 and 1.2 against the truth k); no verdict, it is the cross-object sub-project's hypothesis.

Also reported per run: identity-error rate (executed grasps whose first contact was not the intended object), gate reasons, k per key over the sequence.
