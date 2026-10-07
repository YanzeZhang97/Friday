# Real-perception regime (P): results

Executed 2026-09-26 as predeclared in [capability-perception-predeclaration.md](capability-perception-predeclaration.md) (including its two addenda). Design: [2026-09-26-real-perception-regime-design.md](superpowers/specs/2026-09-26-real-perception-regime-design.md). The agent's pose estimates now come from ASPIRE's own `get_object_pose` pipeline (SAM3 text-prompt masks on the `agentview` and wrist cameras at 800x512, depth deprojection, ASPIRE's two-view merge, DBSCAN, open3d oriented bounding box) reproduced in-process against the running SAM3 server, instead of regime U's hand-made Gaussian noise. Code: `pilot/cap_pilot/perception.py`, `perception_measure.py`, `perception_stats.py`; scripts `measure_perception.py`, `analyze_perception.py`, `compare_runs.py`, `run_transfer.py --perception sam3`; server `pilot/serve_sam3.sh`.

## 1. What was run

- Stage A (`outputs/pilot/perception_a`): the 336 pilot states (112 layouts x 3 perturbations of `transfer_v2`, the runs' own jitter), robot at home, three working objects, five views each: `multiview` (ASPIRE's default), `agentview` only, `wrist` only (the wrist camera looks straight down from 0.34 m at home), `oracle_multiview` (the truth segmentation masks fed through the same geometry, isolating segmentation error from geometric error), and `closeup` (wrist camera with the hand 0.20 m above the object, one SAM3 call; the "look again" lever). 5040 rows, no invalid states, no failed estimates (SAM3 always returned a mask), 53 minutes, about 1.8 s per two-view estimate.
- Stage B: `outputs/pilot/p_raw` (the pipeline as is) and `outputs/pilot/p_corr` (the per-object mean error of Stage A subtracted from the estimates; a privileged learner, the upper bound on the value of the learnable bias), same layouts, splits, perturbations, three plans and executor M-v2 as regime U; the executor plans on the estimate and physics runs on the truth, as in U.
- Deviations from ASPIRE's code, all documented in the design: no Molmo request (the fallback path is what runs on this machine, vllm is not installed), 1:1 deprojection, KD-tree nearest distance, seeded jitter, fast failure when the server is down. Position and yaw enter the planning state; z and tilt stay true, as in U; cans keep the true yaw (rotationally symmetric).

## 2. Stage A: the error structure of the real estimator

Per object and view, over 336 states (errors in the table plane; gross = error above 30 mm; bias and sigma over non-gross estimates; CI = parent-level bootstrap):

| view | object | gross rate | median err mm | p90 mm | bias x, y mm | bias along camera mm | residual sigma mm | z bias mm |
|---|---|---|---|---|---|---|---|---|
| multiview (ASPIRE default) | cream cheese | 0.030 | 1.0 | 1.9 | +1.1 [+0.8, +1.5], +0.3 | +1.1 | 1.6 | +5.2 |
| multiview | alphabet soup | 0.503 | 13.0 | 15.3 | +11.8 [+10.6, +12.6], 0.0 | +12.1 | 4.4 | +6.8 |
| multiview | tomato sauce | 0.265 | 13.3 | 15.7 | +12.3 [+11.6, +12.9], +0.4 | +12.6 | 3.8 | +6.6 |
| agentview only | cream cheese | 0.024 | 2.1 | 8.2 | +1.2, -0.5 | +1.1 | 4.3 | +5.1 |
| agentview only | alphabet soup | 0.378 | 12.8 | 15.0 | +12.8 [+12.5, +13.1], -1.0 | +12.8 | 1.9 | +6.4 |
| agentview only | tomato sauce | 0.217 | 13.5 | 15.1 | +13.1 [+12.9, +13.4], +0.2 | +13.2 | 2.2 | +6.7 |
| wrist only | cream cheese | 0.027 | 1.2 | 1.9 | +0.9, +0.7 | +1.0 | 1.4 | +7.8 |
| wrist only | alphabet soup | 0.792 | 16.1 | 21.0 | +10.1, +6.7 | +11.2 | 6.8 | +14.1 |
| wrist only | tomato sauce | 0.616 | 17.9 | 22.9 | +7.5, +4.7 | +9.0 | 11.1 | +12.0 |
| oracle masks, multiview | cream cheese | 0.012 | 0.8 | 1.9 | +0.8, +0.3 | +0.9 | 0.7 | +4.5 |
| oracle masks, multiview | alphabet soup | 0.065 | 13.7 | 16.4 | +11.1, -1.0 | +11.5 | 4.8 | +7.9 |
| oracle masks, multiview | tomato sauce | 0.054 | 13.9 | 16.5 | +11.3, -0.3 | +11.8 | 5.3 | +8.8 |
| close-up (wrist, 0.20 m) | cream cheese | 0.000 | 1.1 | 1.5 | +1.0, +0.3 | +1.1 | 0.3 | +8.3 |
| close-up | alphabet soup | 0.643 | 3.1 | 8.2 | +2.2, -0.2 | +2.2 | 3.1 | +34.2 |
| close-up | tomato sauce | 0.518 | 8.0 | 9.4 | +9.0, -0.1 | +8.9 | 4.1 | +33.4 |

Cheese yaw from the box's long axis: median error 2.8 deg (multiview), 2.2 deg (close-up).

Structure (multiview):

- **Bias, not noise.** The cans' estimates sit 12 mm toward the agentview camera, with a residual sigma of about 4 mm; a constant per-object offset explains 59% of the non-gross error variance. The oracle-mask rows show the same 11-12 mm shift with perfect segmentation: it is the geometry of the pipeline (the box is fitted to the visible surface of the can, which faces the camera), not SAM3. The cheese box, a flat object whose top face is what both cameras see, is estimated to 1 mm.
- **Gross errors are segmentation errors.** With truth masks the cans' gross rate is 5-6%; with SAM3 it is 27-50%: SAM3 (scores mostly below 0.25 on these renders, at most 0.48) segments the other can or the ketchup, and ASPIRE's union rule then merges the wrong cloud in. Failed estimates never occur (SAM3 always returns something), so ASPIRE's `None` path is never exercised here.
- **Self-diagnosis is weak.** AUC for gross errors: box extent ratio 0.78, score gap 0.74, agent score 0.71, wrist score 0.65, point count 0.61, all below the predeclared 0.8. In the wrist-only view the extent ratio reaches 0.89. P-a' fails.
- **Occlusion is present but the declared rule cannot see it.** The agentview occluded fraction is nonzero in 17.8% of multiview rows (above 0.2 in 9%), yet the pooled Spearman with the error is -0.07 and the tercile clause is undefined because 82% of rows have exactly zero occlusion, so P-b is false under the declared rule. Post hoc (not predeclared, added after the review): within each object, occluded estimates are gross far more often than unoccluded ones: cheese 0.9% to 7.5% (230 vs 106 rows), alphabet soup 45.8% to 84.6% (297 vs 39), tomato sauce 23.5% to 52.9% (302 vs 34). The pooled statistic is negative because the cheese, the least error-prone object, is the most often occluded (106 of the 179 occluded rows): an object-identity confound in the predeclared rule. The occluded fraction is truth-derived and stays an analysis covariate, never a self-signal. Cross-object correlation of bias-removed errors is weak (mean r 0.13 in y, -0.14 in x).
- **The close-up is not a lever for cans.** From 0.20 m straight above, SAM3 asked for "alphabet soup" segments the cheese box (an 81 x 42 mm flat patch, score about 0.06) in most states: the cans' gross rate rises from 0.50 / 0.26 at home to 0.64 / 0.52, while the non-gross median falls to 3-8 mm. For the cheese the close-up is perfect (no gross errors, 1.1 mm). The look costs a median 1.26 s of joint motion. P-c fails under the amended rule (gross rate must not increase); the original rule would have passed on the median criterion alone (7.8 mm against the 9.1 mm threshold), which is what the amendment changed.
- **U-equivalence.** The pooled residual sigma is 3.5 mm, below U5, but the cans' error exceeds half the grasp slack (4.25 mm) in 100% (alphabet soup) and 99.4% (tomato sauce) of estimates because of the bias, and the cheese's (9.25 mm) in 3.6% (measured on the world axes, not the box's short side). Regime U's picture of "zero-mean noise, risk grows as slack over sigma shrinks" does not describe this estimator: its errors are a known offset plus identity mistakes.

Verdicts: P-a true (bias), P-a' false (self-diagnosis), P-b false under the declared rule (with the post-hoc within-object effect noted above), P-c false (lever). Stage B therefore uses the self-signals only as reported features, and `p_corr` subtracts `bias.json` = cheese (+1.1, +0.3) mm, alphabet soup (+11.8, 0.0) mm, tomato sauce (+12.3, +0.4) mm.

## 3. Stage B: the estimator in the loop

Both runs: 1008 plan evaluations (112 layouts x 3 perturbations x 3 plans), no `perception_failed` rows, 3 workers, about 30 minutes each; analysis with `--sigma 0.00348` (Stage A pooled residual sigma), test set = the 16 stratified test parents (96 states).

### 3.1 `p_raw`: ASPIRE's estimator as is

Same evaluations as the earlier runs (paired by layout, perturbation and plan): success 0.790 in the deterministic pilot, 0.652 in U10, **0.190** here (paired difference to U10 -0.461 [-0.518, -0.403]; by plan direct -0.238, helper plans -0.57; by band blocked -0.36, others -0.52 to -0.57; band labels as generated, whereas the U-style tables below use the relabelled bands of 9 layouts). Even the direct cheese plan loses 0.30 against the deterministic run although the cheese estimate is within 1 mm: the neighbours' estimates are 12 mm off or grossly wrong, so the planner reasons about phantom obstacles (208 `grasp_plan` failures) and sometimes sweeps through a can that is not where it thinks.

| criterion | p_raw | verdict |
|---|---|---|
| U-a gap | R agreement 0.463; 923 positive-verdict calls of which 65.8% fail in execution (lift 339, grasp_exec 202); failed executions cost 10.8 s; disturbance of non-selected objects 3.4 mm; 11 side-effect violations. By call: cheese grasps agree 0.92 with R and fail 13.8% after a positive verdict; can grasps agree 0.12 to 0.22 and fail 79 to 92%. The exact evaluator on the TRUE geometry agrees with execution in only 37%: the plan was made on the wrong state, not on infeasible geometry | holds, far beyond U10 (11.5%) |
| U-b margin law | success by slack/sigma bin 0.103 / 0.178 / 0.862 (Spearman 1.0, logistic width 3.7 mm = 1.1 sigma), but the three populated bins are the three objects (cans below 10 mm slack: 0.09 to 0.28; cheese: 0.86); no relation to the obstruction margin (m/sigma bins 0.16 to 0.86 non-monotone) | holds in slack, as object identity; fails in clearance |
| U-c learned layer | Brier on held-out positive-verdict calls 0.122 (table) vs 0.604 (trusting the planner); paired objective calibrated evaluator minus planner rollout +0.010 [+0.002, +0.020] at lambda 0.01, +0.057 [+0.025, +0.094] at 0.02, +0.141 [+0.066, +0.239] at 0.05; success identical (0.562) for every method, so on the 94 R-wrong test states the +0.05 success criterion fails | objective criterion holds (first time), success criterion fails |
| U-d proactivity | reactive bound success 0.594 vs 0.562 for every planner-based method; objective reactive 0.477 vs calibrated 0.471 at lambda 0.01, 0.361 vs 0.416 at 0.02 | holds for lambda >= 0.02, not at 0.01 |
| P-d self-signals | Brier variants: constant 0.604, (m, s) 0.1219, s only 0.1203, s + signals 0.1219; s + signals minus (m, s) -0.00001 [-0.0066, +0.0080]; minus s only +0.0016 [-0.0056, +0.0095] | fails |

Reading: the learned layer's content in `p_raw` is "can grasps fail, cheese grasps mostly work". That is enough to stop paying for helper moves that will fail, which is why the calibrated evaluator beats the rollout planner on the objective once cost matters, and it is all the self-signals have to add (nothing). The value is in not trying, not in succeeding: no method changes the success rate, because the executor has no action against a 12 mm bias.

### 3.2 `p_corr`: the same estimator with the per-object bias removed

Success **0.430** (direct 0.485, helper plans 0.339 / 0.464); paired against `p_raw` on the same 1008 evaluations **+0.239 [+0.199, +0.291]** (helper plans +0.27 / +0.37, direct +0.08; on the 288 test-state evaluations +0.181 [+0.102, +0.255]); still -0.222 [-0.291, -0.147] against U10 and -0.360 against the deterministic run.

| criterion | p_corr | verdict |
|---|---|---|
| U-a gap | R agreement 0.768; 1170 positive-verdict calls of which 28.0% fail (grasp_plan 244, lift 169, grasp_exec 156); failed executions cost 6.4 s; disturbance 6 mm; 16 side-effect violations. Cheese grasps 9.6% failures after a positive verdict, alphabet soup 49.5%, tomato sauce 26.5%. True-geometry evaluator agreement 0.693 | holds |
| U-b margin law | slack/sigma bins 0.444 / 0.651 / 0.902 (the three objects; width 6.9 mm = 2.0 sigma); obstruction margin: 0.444 for m_obs below 1 sigma (284 calls) against 0.79 to 0.87 above (Spearman 0.3), the first non-flat clearance bin of the pilot, but confounded with object identity (cans sit in the tight bin) and not object-conditioned in the predeclared analysis | holds in slack as identity; a hint in clearance |
| U-c learned layer | Brier 0.131 (table) vs 0.179 (planner constant); calibrated evaluator minus planner rollout +0.018 [+0.000, +0.072] at lambda 0.01 (lower bound at zero: not established), +0.087 [+0.042, +0.145] at 0.05; minus direct-only +0.126 [+0.034, +0.229] at 0.01 (preparing pays again); 51 R-wrong test states: success 0.569 vs 0.529 for the rollout (+0.04, below the +0.05 criterion) | not met, narrowly on both criteria |
| U-d proactivity | reactive bound success 0.865 vs 0.771; objective 0.716 vs 0.646 at lambda 0.01, 0.567 vs 0.520 at 0.02, 0.119 vs 0.224 at 0.05 | holds only at lambda 0.05 |
| P-d self-signals | Brier: constant 0.179, (m, s) 0.1309, s only 0.1456, s + signals 0.1291; s + signals minus (m, s) -0.0019 [-0.022, +0.016] (declared comparison: fails); minus s only -0.0165 [-0.031, -0.002] (stricter comparison: holds); the signal-aware evaluator makes the same choices as the slack-only one (paired difference 0.000 at every lambda except +0.002 [0.000, +0.005] at 0.02) | not established; no decision relevance |
| P-e value of the learnable bias | +0.239 [+0.199, +0.291] success, +0.216 [+0.179, +0.264] objective at lambda 0.01 | holds |

## 4. Reading

1. **The real estimator's errors are structured, not noisy.** Cans come out 12 mm toward the camera (a property of fitting a box to the visible surface, present with perfect masks) with 4 mm of residual scatter, and are confused with the other can or the ketchup in 27 to 50% of estimates; the flat cheese box is estimated to 1 mm. Regime U's zero-mean Gaussian model, and its "risk grows as slack over sigma shrinks" law, describe none of this.
2. **Raw, the agent fails 81% of plans**, including 59% of the direct cheese grasps, because the planner reasons about neighbours at wrong poses. The learned layer's content reduces to "can grasps fail"; its only value is to stop paying for helper moves that will fail (+0.010 at lambda 0.01, the first significant decision gain of the pilot), with no effect on success, because nothing in the action set counters a 12 mm offset.
3. **Three numbers are worth 24 points of success.** Subtracting the per-object mean error, learned from 336 privileged comparisons with the truth, raises success from 0.19 to 0.43. This is the size of the learnable structure; learning it from outcomes alone (the agent sees success or failure, not the truth) is the open problem, and the one that would make "experience" carry weight.
4. **What remains after correction are identity errors**, and the estimator's own signals (scores, box extent) predict them only weakly (AUC 0.71 to 0.78); they improve the calibration slightly and change no decision. The look-again lever, as implemented (straight above at 0.20 m), makes cans worse: in 168 of the 216 gross close-ups of the alphabet soup and 58 of the 174 of the tomato sauce, the fitted box is the flat 81 x 43 mm patch of the cheese box next to them. Reacting still beats every proactive method except at the highest cost weight.
5. **For the framework.** The neighbour branch of the capability table finally matters, through perception rather than contact: a neighbour estimated in the wrong place is a phantom obstacle or a missed one. The table needs perception-conditioned entries (which object class the estimator gets right, from which view, with what bias), not only executor geometry; and the first learnable predicate is a per-object, per-view offset.

## 5. Next steps

- Learn the bias from outcomes: a per-object grasp offset adjusted from success and failure only (a bandit over a few offsets along the camera direction), compared with the privileged `p_corr` as its ceiling.
- Fix identity errors before pricing them: a side view for cans (the label is on the side), a size check of the fitted box against the known object (the extent ratio is the best of the weak signals), or re-segmentation with a second prompt; then the look-again action becomes a real lever.
- Occlusion is already present (17.8% of estimates) and raises the gross rate within every object; what is missing is an object-conditioned occlusion rule in the predeclared analysis, and more objects would only make the effect more frequent.

## 6. Limitations

MuJoCo renders fed to SAM3 are not real images; the prompts are the task's own words and were not tuned; Molmo point prompts and GraspNet grasp sampling were not used (the fallback path is what runs on this machine); the bias correction is privileged and constant per object although the bias varies with the view; one scene, three working objects.
