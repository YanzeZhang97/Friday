# Regime U results: execution uncertainty from pose estimation

Executed 2026-09-25 as predeclared in [capability-uncertainty-predeclaration.md](capability-uncertainty-predeclaration.md): the same 112 layouts, band-stratified split, executor M-v2 and three plans as `outputs/pilot/transfer_v2`, with the agent planning on Gaussian pose estimates of the three working objects (U5: σ_xy 5 mm, σ_yaw 3°; U10: σ_xy 10 mm, σ_yaw 6°) while physics uses the truth. 1008 full-plan evaluations per run (`outputs/pilot/u5`, `outputs/pilot/u10`; reports `uncertainty_report.md/json`, per-call table `uncertainty_calls.csv`). Code: `pilot/cap_pilot/calibration.py` (binned Beta-count tables), `pilot/scripts/analyze_uncertainty.py`, harness/executor changes under `plan_state`.

## 1. Predeclared claims

| Claim | U5 (σ = 5 mm) | U10 (σ = 10 mm) | Verdict |
| --- | --- | --- | --- |
| U-a gap: R agreement < 0.99 / 0.97, missing agreement = execution failures after positive verdicts with motion cost | agreement 0.985; 1.7% of 1429 positive-verdict calls fail in execution; failed executions cost 14.9 s | agreement 0.899; 11.5% of 1351 positive-verdict calls fail in execution (lift 71, grasp_exec 47, transport_exec 3); failed executions cost 10.8 s | **holds** in both; the gap grows with σ |
| U-b margin law: success monotone in m_obs/σ and s_t/σ, logistic width 0.5σ to 3σ | in target slack: 0.945 / 0.971 / 1.000 across slack bins, Spearman 1.0, width 4.6 mm = 0.9σ; in obstruction margin: no dependence (all bins 1.000) | in target slack: 0.815 (slack < 1σ, cans) vs 0.969 (≥ 1.5σ, cheese), width 6.8 mm = 0.7σ; in obstruction margin: none (Spearman −0.7 driven by object mix; width 0.95 m) | **holds for target slack, fails for neighbour clearance** |
| U-c learned layer adds to the planner: paired objective CI excludes zero at λ = 0.01 and ≥ +0.05 success on R-wrong states | Brier 0.0150 vs planner's constant 0.0146; objective −0.004 [−0.010, 0.000] vs the rollout; R-wrong states 6, equal success | Brier 0.0888 vs 0.1036; objective +0.009 [0.000, 0.035] vs the rollout; on the 37 R-wrong test states success 0.703 vs 0.676 (+0.027) | **not met**: the layer is learnable (U10) but not yet decision-relevant |
| U-d proactivity: calibrated evaluator within or above the reactive bound | reactive objective 0.806 vs 0.801 | reactive 0.768 vs 0.734 | **not met**: trying and recovering still dominates |

## 2. The gap in detail

| | U5 | U10 |
| --- | --- | --- |
| Attempted calls / positive verdicts | 1638 / 1429 | 1546 / 1351 |
| Failure stages | grasp_plan 209, transport_plan 11, lift 9, grasp_exec 5 | grasp_plan 195, lift 71, grasp_exec 47, transport_plan 35, transport_exec 3 |
| Execution failure rate given a positive verdict, by call | cans 2.4 to 3.6%, cheese 0.0% | cans 18 to 19%, cheese 3.3% |
| R agreement by call | cheese→basket 1.000, cans 0.964 to 0.976 | cheese→basket 0.975, cans 0.81 to 0.82 |
| Mean max displacement of a non-selected object after an execution failure | 0.0 mm | 0.1 mm |
| Side-effect violations (5 cm) | 0 | 1 |
| Exact evaluator on the true geometry vs execution | 0.951 | 0.850 |

Neighbour bumps do not occur: across all obstruction-margin bins the mean displacement of non-selected objects is under 0.5 mm and no call displaces one by more than 2 cm, so a stricter 1 cm side-effect tolerance changes nothing (U10 success 0.885 either way). Every execution failure is target-relative: the estimate error along the closing axis exceeds the grasp slack (cans 0.85 cm between the open pads and the can, cheese 1.85 cm), the pad lands on the object, and the call fails at grasp_exec (pushed or closed on nothing) or lift (object not raised). This is why the law appears in slack with width 0.7 to 0.9σ and not in clearance: the 5 mm planning margin, the light neighbours (26 g cans that yield when brushed) and the descent geometry absorb neighbour-side errors at these σ. Object-type controls confirm it (U10, cheese only: 0.93 to 0.99 across margin bins; cans only: 0.75 to 0.82 across bins).

## 3. Decisions on the 96 stratified test states (λ = 0.01)

| Method | U5 success / sim s / objective [95% CI] | U10 success / sim s / objective [95% CI] |
| --- | --- | --- |
| Direct only | 0.646 / 7.3 / 0.573 [0.450, 0.671] | 0.625 / 7.3 / 0.552 [0.445, 0.644] |
| Planner rollout (on the estimate) | 0.969 / 16.4 / 0.805 [0.753, 0.846] | 0.875 / 15.0 / 0.725 [0.645, 0.793] |
| Calibrated evaluator (R verdict × binned slack/margin table) | 0.969 / 16.8 / 0.801 [0.747, 0.843] | 0.885 / 15.2 / 0.734 [0.663, 0.797] |
| C cheap (pilot's learned predictor on estimated features) | 0.948 / 17.1 / 0.777 [0.723, 0.824] | 0.865 / 14.9 / 0.716 [0.650, 0.775] |
| Optimistic reactive bound | 0.969 / 16.2 / 0.806 | 0.927 / 15.9 / 0.768 |

Paired differences (calibrated evaluator minus other, U10): vs rollout +0.009 [0.000, 0.035] at λ = 0.01 (similar at 0 to 0.02, +0.136 [0.079, 0.203] at 0.05 where the rollout keeps preparing); vs C cheap +0.018 [0.000, 0.044]; vs direct +0.182 [0.118, 0.258]. U5: vs rollout −0.004 [−0.010, 0.000]; vs C cheap +0.023 [0.000, 0.051].

## 4. Interpretation

1. The regime now has what the deterministic pilot lacked: the planner's verdict is wrong in execution for 1.7% (U5) to 11.5% (U10) of positive verdicts, and those failures cost real motion (10 to 15 s). The calibration layer learns the structure of the gap from experience: at U10 its Brier on held-out positive-verdict calls is 0.089 against 0.104 for trusting the planner, and the learned curve is exactly the predicted one, success as a sigmoid in grasp slack over σ with width below one σ.
2. What it learns is a **per-object, target-relative** risk (slack), not a **neighbour-relative** one. Under pose noise of this size the neighbour clearance margin never becomes a risk factor, because the executor already plans with a 5 mm margin and brushing a 26 g can costs nothing. The "boundary" reading of the obstruction margin therefore still has no operational meaning here.
3. The learned risk is not decision-relevant in this task because the agent has no lever against it: the only decision is whether to relocate a neighbour first, the relocations are themselves can grasps (the risky kind) and the target grasp is the safe kind, so knowing "can grasps fail 18%" mostly re-weights preparations at the margin (+0.009 on the objective, not significant). The reactive bound still dominates for the same reason as before: a failed grasp costs 11 to 15 s but rarely disturbs anything.
4. Blocks 1–3 of the framework survive intact; block 4 is now partially validated (learnable curves with the predicted shape) but the value claim of the long-term hypothesis remains unproven, and the bottleneck is now identified precisely: risk-reducing actions.

## 5. Next steps

- **Give the agent a lever.** Two cheap additions turn the calibration layer into a decision: (a) a re-observation action that halves σ at a fixed time cost, chosen when slack/σ is small; (b) a re-centring grasp (touch-and-close or a pre-grasp alignment) whose success does not depend on slack, at a higher cost. Both create a genuine tradeoff that only a calibrated model can price.
- **Make neighbours matter** if the neighbour-clearance branch of the framework is the target: heavier or fixed neighbours, a tighter side-effect tolerance (1 cm) combined with objects that do not yield, or σ ≥ 15 mm; then re-test the clearance margin law.
- **Report per-object slack as a predicate** in the capability table (it is the executor's own geometry: opening minus object width along the closing axis), with σ as a state input; this is the first execution-stage calibration curve the pilot has actually observed.
