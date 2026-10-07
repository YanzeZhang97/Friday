# Amodal corrector learned from interaction: results

Executed 2026-09-27/28 as predeclared in [capability-amodal-predeclaration.md](capability-amodal-predeclaration.md). Design: [2026-09-27-amodal-corrector-design.md](superpowers/specs/2026-09-27-amodal-corrector-design.md). Question: can bias 1 of the real-perception regime ([capability-perception-results.md](capability-perception-results.md)), the 12 mm toward-camera offset of upright objects, be corrected by a fixed code structure whose values are filled only from the robot's own contact and lift signals, with ASPIRE's SAM3 estimator (identity errors included) in the loop? Code: `pilot/cap_pilot/amodal.py` (corrector), `primitive.py` / `scene.py` (contact-logging closing ramp), `harness.py` (correction and learning in the loop), `scripts/run_online.py`, `scripts/analyze_online.py`, `cap_pilot/amodal_stats.py`. Report: `outputs/pilot/amodal_report.{md,json}`; figures: `outputs/pilot/amodal_figs/` (learning curves, k trajectories, residual distributions; `scripts/plot_online.py`).

## 1. What was run

The 336 pilot states (112 `transfer_v2` layouts x 3 perturbations) with the three plans per state of regime P, one sequential process per run in a random order fixed by the order seed, the corrector applied at estimate time and updated after every executed grasp. Every run uses the slowed closing (60 control steps, 1.33 mm of finger travel per step) with per-finger first-contact logging; the executor's outcome checks are those of M-v2.

| run | structure | signal | k source | wall |
| --- | --- | --- | --- | --- |
| o_none_s0 | - | - | 0 (floor) | 1.7 h |
| o_priv_s0 | - | - | Stage A per-object bias (ceiling, privileged) | 2.4 h |
| o_binned_s0, s1, s2 | k per (hd, elevation) bin | contact | learned | 2.2 h each |
| o_global_s0 | one k | contact | learned | 2.5 h |
| o_param_s0 | k = a + b hd | contact | learned | 2.2 h |
| o_bandit_s0, s1 | k per bin, arms {0, .1, .2, .3, .4} | held-after-lift bit | learned | 2.2 h, 2.4 h |

1008 plan evaluations per run, no invalid or perception-failed states, no crashes. Three runs share the SAM3 server at a time (18-27 s per state).

The structure under test: `c_corr = c_raw - k(key) * D * d`, with `d` the horizontal direction from the estimated centre to the camera that produced the cloud, `D` the cloud's extent along `d`, and `key = (hd_bin, elev_bin)` from `hd = H / D` (edges 0.6, 2.0) and the camera elevation (edges 50, 70 deg). In this scene the cheese box falls in (flat, low) and the cans in (medium, low); a few wrist-only fallback estimates fall in the mid/high elevation bins.

The learning signal, per grasp: the first control step at which each finger pad reports contact and the pad's inner-face position then (robot kinematics), the final pad gap, whether a pad was already in contact when the ramp started, and whether the gap stays open after the lift. Contact-derived centre along the closing axis `u`: `face_first . u - sign_first * gap / 2`. One observation `k_obs = -((c_contact - c_raw) . u) / (D (d . u))` per grasp whose closing axis carries the bias (`|d . u| >= 0.5`), whose fingers closed on something (gap >= 4 mm) of about the expected width (within 20 mm of the estimate's own extent along `u`); the per-key coefficient is the median of its observations. Truth enters only the evaluation.

## 2. The signal itself (A-6, A-7)

Neutrality of the slowed closing (A-7, holds): `o_none` against `p_raw` (binary close) +0.011 [-0.004, +0.027] paired success, `o_priv` against `p_corr` +0.003 [-0.007, +0.014]; success 0.190 / 0.201 (raw) and 0.430 / 0.433 (privileged).

Accuracy of the contact-derived centre (A-6, fails narrowly), measured in `o_none` on grasps that closed on the intended object, against the object's true position when the ramp started:

| contact condition | n | median abs error | p90 |
| --- | --- | --- | --- |
| both fingers free when the ramp starts | 322 | 1.09 mm | 3.0 mm |
| a finger already touching the object (landed on the rim during the descent) | 341 | 8.4 mm | 20 mm |
| all | 663 | 2.37 mm | 18 mm |

The predeclared bars were 1 mm (clean) and 2 mm (all). The clean case misses by 0.09 mm; the "finger on the rim" case, which is what an uncorrected 12 mm bias produces on a can with 8.5 mm of margin per side, is far worse than the probe suggested (2-2.5 mm). It does not stop learning: once the correction is in place the fingers stop landing on the rim (in `o_binned_s0` 410 of 422 intended can contacts with a usable closing axis are clean, median absolute error 2.0 mm).

The signal is not unbiased, though. Measured along the camera direction `d` (the direction the correction acts in; along the closing axis alone the sign is arbitrary), the contact-derived centre sits 1.3-1.4 mm away from the camera relative to the true centre at the ramp start, in every run with corrected grasps (o_binned_s0 -1.32 mm over 422 contacts, -1.34 mm on the 410 clean ones; o_priv_s0 -1.36 mm; o_binned_s1 -1.32 mm). On a 62 mm can that is +0.021 in k, and the per-row median of `k_obs - k_true` is +0.019 to +0.021: most of the learned coefficient's +0.027 offset from the truth k (Section 3) is the signal's own bias, the remainder the reference population (truth k is a median over all non-gross estimates, the observations come from executed grasps). The bias is a property of the contact geometry (pad penetration or compliance at the first touch, the squeezed final gap), not traced to its cause here; it is 1.3 mm, inside every margin in this scene, and it will be carried into the frozen tables of the cross-object sub-project (`amodal_stats.signal_bias_along_d`, reported in `amodal_report.json`).

Observation statistics (`o_binned_s0`): 1173 executed grasps with a contact log; 800 observations used, 211 skipped for a closing axis nearly perpendicular to the camera direction, 104 with no contact, 34 with the gap closed on nothing, 24 with a gap unlike the estimate's width. Observations in the cans' key: median 0.228, interquartile range 0.201-0.246 (truth 0.201); in the cheese's key: median 0.013, interquartile range -0.010 to 0.034 (truth 0.012). Grasps that closed on a can other than the intended one (identity errors, 20% of contacts) still yield valid observations: the grasped can carries the same amodal bias.

Truth k per key (`o_none`, estimates with raw error below 30 mm): cans (medium, low) 0.201 (n 585, interquartile range 0.054; alphabet soup 0.198, tomato sauce 0.206); cheese (flat, low) 0.012 (n 462).

## 3. Learning (A-1, A-2)

Success per window of 56 states along each run's own order, as the fraction of the privileged gain recovered on those states (`(run - none) / (priv - none)`):

| window (states) | o_binned_s0 | o_binned_s1 | o_binned_s2 | o_global_s0 | o_param_s0 | o_bandit_s0 | o_bandit_s1 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 0-56 | 0.85 | 0.92 | 0.89 | 0.93 | 0.88 | 0.65 | 0.88 |
| 56-112 | 1.08 | 1.08 | 1.16 | 1.11 | 1.06 | 1.06 | 0.76 |
| 112-168 | 1.03 | 0.92 | 1.07 | 1.26 | 1.00 | 1.06 | 1.03 |
| 168-224 | 0.97 | 1.13 | 0.97 | 0.95 | 1.05 | 0.97 | 1.06 |
| 224-280 | 0.98 | 1.05 | 0.96 | 1.04 | 0.98 | 1.04 | 0.80 |
| 280-336 | 0.94 | 0.96 | 0.92 | 0.83 | 0.92 | 0.86 | 1.02 |

Final third (last 112 states of each order, 336 plan evaluations, paired):

| run | success | none | priv | gain | diff vs none [CI] | diff vs priv [CI] |
| --- | --- | --- | --- | --- | --- | --- |
| o_binned_s0 | 0.435 | 0.190 | 0.443 | 0.96 | +0.244 [+0.187, +0.307] | -0.009 [-0.030, +0.012] |
| o_binned_s1 | 0.470 | 0.217 | 0.470 | 1.00 | +0.253 [+0.187, +0.322] | +0.000 [-0.024, +0.023] |
| o_binned_s2 | 0.429 | 0.196 | 0.443 | 0.94 | +0.232 [+0.172, +0.301] | -0.015 [-0.039, +0.009] |
| o_global_s0 | 0.432 | 0.190 | 0.443 | 0.95 | +0.241 [+0.183, +0.308] | -0.012 [-0.049, +0.025] |
| o_param_s0 | 0.432 | 0.190 | 0.443 | 0.95 | +0.241 [+0.183, +0.304] | -0.012 [-0.035, +0.009] |
| o_bandit_s0 | 0.435 | 0.190 | 0.443 | 0.96 | +0.244 [+0.192, +0.299] | -0.009 [-0.033, +0.013] |
| o_bandit_s1 | 0.449 | 0.217 | 0.470 | 0.92 | +0.232 [+0.166, +0.301] | -0.021 [-0.051, +0.011] |

Over all 336 states: success 0.427 / 0.434 / 0.430 (binned s0/s1/s2), 0.437 (global), 0.428 (param), 0.419 / 0.415 (bandit s0/s1), against 0.201 (none) and 0.433 (privileged). Per grasped object (calls, `o_binned_s0` against `o_none_s0`, paired by call): alphabet soup 0.127 to 0.495 (+0.368 [+0.283, +0.472]), tomato sauce 0.256 to 0.723 (+0.467 [+0.388, +0.548]), cheese 0.482 to 0.525 (+0.043 [+0.005, +0.082]); against the privileged run the per-object differences are within +-0.006 in s0 and within +-0.010 in s1 and s2, every CI including zero (the widest: alphabet soup +0.010 [0.000, +0.025] in s1).

A-1 holds in every ordering: the learned corrector recovers 94-100% of the privileged gain on the final third, with paired CIs excluding zero, and it is already at 85-92% in the first window of 56 states.

The cans' coefficient over the sequence (`o_binned_s0`): 0.161 after the first observation (state 0), 0.227 after 5 (state 2), 0.245 after 10 (state 3), 0.235 after 20 (state 10), 0.235 after 50, 0.231 after 100, 0.230 after 200, 0.228 after 530 (state 335). The coefficient stays within 0.05 of the truth (0.201) from the first observation on in s0 and s1 and from the fifth on in s2 (whose first observations were 0.331, 0.258, 0.238, 0.253); the largest deviation after the 20th observation is 0.037-0.041 (the median observation sits 0.027 above the truth, 1.7 mm; Section 2 traces 0.02 of it to the contact signal). A-2 holds. The cheese's coefficient ends at 0.012-0.014 (truth 0.012) in every ordering: the flat object is not "corrected" by the cans' experience.

## 4. Structure (A-3) and what "good enough" means (A-4)

Corrected error of the estimates whose grasp closed on the intended object, final third:

| run | cans: n | median error | within 4.25 mm | cheese: n | median error | within 9.25 mm |
| --- | --- | --- | --- | --- | --- | --- |
| o_none_s0 | 157 | 13.2 mm | 0% | 68 | 1.0 mm | 100% |
| o_priv_s0 | 154 | 3.1 mm | 67% | - | - | - |
| o_binned_s0 | 156 | 3.0 mm | 74% | 141 | 0.6 mm | 100% |
| o_binned_s1 | 162 | 2.5 mm | 78% | 149 | 0.7 mm | 100% |
| o_binned_s2 | 149 | 3.1 mm | 69% | 137 | 0.7 mm | 98.5% |
| o_global_s0 | 156 | 2.6 mm | 75% | 141 | 14.9 mm | 9% |
| o_param_s0 | 156 | 2.6 mm | 76% | 142 | 0.9 mm | 100% |
| o_bandit_s0 | 155 | 6.4 mm | 10% | 141 | 7.4 mm | 65% |
| o_bandit_s1 | 151 | 6.4 mm | 25% | 144 | 6.4 mm | 85% |

A-4 holds: the cans' residual after the learned correction has a median of 2.5-3.1 mm (raw 13.2 mm), and 69-78% of the estimates fall within half the slack against 67% for the privileged constant. The residual is not zero: the 4 mm scatter of the estimator remains, and the executor's closing absorbs it.

A-3 fails under the predeclared, success-based rule. The global constant (one k for everything, which settles at 0.206, the cans' value, because most contacts are on cans) over-corrects the cheese by 15 mm, exactly the structural harm expected, and yet loses no success: `binned - global` is -0.010 [-0.040, +0.018] over all plans and +0.003 [-0.037, +0.044] on the final third; on the cheese grasps paired by call, success is 0.598 under binned and 0.602 under global (global minus binned +0.004 [-0.036, +0.046]). The reason is the capture region of the executor's grasp, measured post hoc (`scripts/capture_region.py`, output `outputs/pilot/capture_region.json`) over the six runs `o_none_s0, o_priv_s0, o_binned_s0, s1, s2, o_global_s0`: for every executed grasp with a contact log, the planning offset is `|(plan_xy - true_xy_before_the_call) . u|` with `u` the closing axis logged at the end of the ramp; estimates with `|plan_xy - true_xy| >= 30 mm` are excluded; "grasp+lift" means the grasp_exec and lift stages both passed:

| offset along the closing axis | alphabet soup grasp+lift | tomato sauce | cream cheese |
| --- | --- | --- | --- |
| 0-8 mm | 1.00 (n 937) | 1.00 (n 1196) | 0.92-0.97 (n 2214) |
| 8-10 mm | 0.80 (n 20) | 0.93 (n 43) | 0.95 (n 109) |
| 10-12 mm | 0.36 (n 66) | 0.71 (n 69) | 0.89 (n 157) |
| 12-14 mm | 0.15 (n 75) | 0.44 (n 97) | 0.86 (n 7) |
| 14-16 mm | 0.06 (n 17) | 0.20 (n 54) | - |

Offsets perpendicular to the closing axis do not matter for the cans (0.73-1.00 in every bin up to 30 mm). A can's capture region along the closing axis is about 9 mm (the 8.5 mm of finger margin per side), so the raw 12 mm bias sits in the failure zone and the correction is decisive. The flat cheese box (43 mm across, 18 mm of finger margin per side by geometry, light enough to be pushed to the centre by the first finger) survives the global constant's 14.9 mm error because most of that error is perpendicular to its closing axis: along the axis the offset under `o_global_s0` has a median of 8.6 mm and a maximum of 12.5 mm, and the cheese is grasped in 0.86-0.95 of the cases up to the largest offsets observed (14 mm); beyond that the data say nothing. The structure therefore matters for accuracy, not for success, in this scene: a global constant is wrong by 15 mm on the flat object and nobody notices because the grasp forgives it. Whether structure is necessary for success depends on the objects' capture regions, which is what the cross-object follow-up must test with objects whose tolerance is smaller than the error a wrong structure introduces.

## 5. What the contact signal is worth (A-5)

The bandit learns from the held-after-lift bit alone, choosing per key among k in {0, 0.1, 0.2, 0.3, 0.4} by Thompson sampling. On success it is indistinguishable from the contact-learned corrector: final-third gain 0.96 / 0.92 in the two orderings, and `bandit - binned` on the final third 0.000 [-0.026, +0.027]. It never identifies the coefficient: in the cans' key the best arm wanders (s0: 0.3 at 5 pulls, 0.4 at 10, 0.1 at 20 and 50, 0.3 from 100 on, with 491 of its 569 rewarded pulls on 0.3; s1: 0.4 at 10-50, 0.1 at 100, 0.2 at 200-300, 0.1 from 400 on, rewarded pulls split 207 / 225 between 0.1 and 0.2), and in the cheese's key it settles on 0.1 in both orderings. The held-after-lift rate per arm explains it: in s0 the arms 0.1, 0.2 and 0.3 held in 0.94, 0.85 and 0.99 of their pulls. The residuals show the price: cans 6.4 mm median with 10-25% within half the slack (contact-learned: 2.5-3.1 mm, 69-78%), cheese 6.4-7.4 mm (contact-learned 0.6-0.9 mm). The reason is the capture region again: arms 0.1, 0.2 and 0.3 put a can 6 mm short, on target, and 6 mm past, all inside the 9 mm region, so the success bit carries no gradient among them; the tomato sauce, whose grasps sit closer to the edge, pays a little (0.667 / 0.658 against 0.720 under the contact-learned corrector).

So the contact timing is worth a coefficient identified to 0.05 within ten grasps (to 0.03 by the hundredth in s0, by the thirtieth in s1) and a residual 2.5 times smaller, not more successes in this task. It is the signal that makes the coefficient transferable; the success bit only finds something that works here.

## 6. The parametric structure

`param` fits one line `k = a + b hd` to every observation (ridge 1). It ends at `k = -0.055 + 0.212 hd`: 0.0 at the cheese's measured hd 0.25 (truth 0.012) and 0.219 at the cans' measured hd 1.29-1.30 (truth 0.198-0.206), the same +0.02 offset as the binned table. Success 0.428 over all states, final-third gain 0.95 (-0.012 [-0.035, +0.009] against the privileged run); cans' residual 2.6 mm median, 76% within half the slack; cheese 0.9 mm, 100%. With two populated shape bins the line is determined by two clusters, so within this scene it is equivalent to the binned table; what it adds is a prediction for shapes never grasped (hd 2.5-4: 0.47-0.79 by extrapolation, to be tested against the tall objects of the cross-object sub-project).

## 7. Verdicts

| criterion | rule | result | verdict |
| --- | --- | --- | --- |
| A-1 learns | final-third gain >= 0.8 in every binned ordering, CI of the paired difference against none above 0 | 0.96 / 1.00 / 0.94; CIs [+0.17, +0.32] | holds |
| A-2 fast | cans' key within 0.05 of the truth k from the 20th observation on | max deviation after the 20th 0.037-0.041 (truth 0.201, learned 0.228) | holds |
| A-3 structure | binned beats global on success, at least one object harmed by global | binned - global -0.010 [-0.040, +0.018]; no object harmed (cheese CI [-0.036, +0.046]); but the cheese's error under global is 14.9 mm against 0.6 mm | fails on success; the harm is in the residual |
| A-4 good enough | cans' corrected median error <= 5 mm and half-slack fraction >= 0.9 x priv | 3.0 mm; 74% against 67% | holds |
| A-5 signal value | reported | success equal (bandit - binned 0.000 [-0.026, +0.027]); coefficient identified only with the contact signal (bandit arms drift 0.1-0.4, residual 6.4 mm vs 2.5-3.1 mm) | reported |
| A-6 signal accuracy | median abs error <= 2 mm (all) and <= 1 mm (clean) | 2.37 mm and 1.09 mm | fails narrowly |
| A-7 neutral closing | none vs p_raw and priv vs p_corr within +-0.03 or CI covering 0 | +0.011 [-0.004, +0.027], +0.003 [-0.007, +0.014] | holds |

## 8. Reading

1. **The values are learnable from interaction, fast, with the real estimator in the loop.** Three orderings of 336 states with SAM3's estimates, identity errors included, end at the same coefficient (0.228 for the cans' bin, 0.012-0.014 for the flat box's) and reach the privileged ceiling on success (94-100% of its gain, no per-object difference beyond +-0.006); the first 56 states already give 85-92%. The coefficient is within 0.05 of the truth from the first (s0, s1) or fifth (s2) observation on and within 0.041 after the twentieth. Nothing the learner reads is the true pose (the planning state still takes z, tilt and the cans' yaw from the truth, a regime P simplification).
2. **The structure is right for accuracy; the task cannot see it.** One global constant is 15 mm wrong on the flat box and the bandit's arms are 6 mm wrong on the cans, and neither loses success, because a can's grasp forgives 9 mm and the flat box's 18 mm. Success in this task therefore says "any correction that brings a can within 9 mm is as good as any other"; the residual says which structure and which signal are actually right. The binned and parametric structures with the contact signal are right to 2.5-3 mm; the global constant and the binary signal are not.
3. **Good enough is 3 mm, not zero.** After correction the cans' estimates are 2.5-3.1 mm off (median) with 69-78% inside half the slack, the same as the privileged constant; the estimator's own 4 mm scatter remains and the closing absorbs it.
4. **The remaining failures are identity errors.** 17.5-21% of executed grasps that touch something touch a can other than the intended one and 9% close on nothing, in every run alike; the corrector neither fixes nor worsens them, and they are the gap between 0.43 and the deterministic 0.79.
5. **For the framework.** The capability table's perception-conditioned entry ("upright objects come out `k D` toward the camera") is a three-line structure plus one number per shape bin, filled by the robot's own fingers in a handful of grasps. Whether one number per bin, one line over shapes, or one constant is the right structure cannot be decided by success on forgiving grasps; it is decided by the residual, or by objects whose margin is smaller than the error a wrong structure makes. That is the question the cross-object sub-project puts to the tall bottle and boxes of scene 2.

## 9. Limitations

MuJoCo renders and untuned prompts as in regime P; one camera geometry (the agentview elevation spans only 32-45 deg, so the elevation bins beyond `low` hold a handful of wrist-fallback estimates); two populated shape bins; the contact signal's finger-on-the-rim case is 8 mm off and the clean case 1.1 mm (A-6 misses its 1 mm bar by 0.09 mm); the k learned sits 0.027 above the truth k, of which 0.02 is the contact signal's own 1.3 mm bias along the camera direction (Section 2); success-based structural criteria (A-3) were the wrong instrument for this scene and are replaced by residual-based ones in the follow-up. Two analysis definitions were fixed on batch-1 data before batches 2 and 3 (ledger): the residual table now joins estimates to the grasp of the same object (it had mixed in the other can's estimate from the same initial view), and the identity-error rate counts grasps that touched something (grasps that closed on nothing are reported separately); the harness's intended-object flag ignores fixtures such as the table (3 of 2097 contacts).

## 10. Next

Cross-object validation ([2026-09-28-amodal-cross-object-design.md](superpowers/specs/2026-09-28-amodal-cross-object-design.md)): freeze the tables learned here, apply them in LIBERO's living-room scene 2 to the ketchup bottle, the orange juice and milk boxes and the butter, zero-shot then few-shot, with the residual as the primary structural metric.
