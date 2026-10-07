# Pilot H1 results: transferable capability predictions before and after intervention

Executed 2026-09-24 on the LIBERO living-room scene (Franka Panda, MuJoCo 3.3, known geometry) with the harness in `pilot/`. Protocol: [capability-transfer-pilot.md](capability-transfer-pilot.md). Predeclared decisions and deviations: [capability-transfer-pilot-predeclaration.md](capability-transfer-pilot-predeclaration.md). Harness design: [spec](superpowers/specs/2026-09-24-capability-transfer-harness-design.md). Raw data and machine-generated reports: `outputs/pilot/dev_gate_v2/` and `outputs/pilot/transfer_v2/` (`report_stratified.md`, `report_original_split.md`, `results_*.json`, JSONL logs, videos). Numbers below come from executor M-v2 and the analysis after the independent code review (Section 7).

## 1. Summary

| Claim | Outcome |
| --- | --- |
| H1, prediction half: old experience teaches a geometric capability relationship that transfers to unseen layouts and predicts direct reliability and the effect of a specific preparation before acting | **Supported.** On 16 held-out test parents (predeclared band composition) the capability predictor C on cheap analytic features has Brier 0.008 over 480 calls (base-rate variance 0.112); 0.023 on direct-target calls (variance 0.219). Predicted versus realised intervention effect over 192 paired preparations: Pearson 0.956, Spearman 0.888, against 0.760 / 0.760 for the cheap geometric rule and 0.885 / 0.816 for the whole-plan predictor Q. Nominal-state and actual-state predictions are identical (relocations land exactly where the nominal edit puts them). On the accidental blocked-heavy split (Section 3.5) the same model has Brier 0.073 at plan level and effect correlation 0.80. |
| H1, decision half: reusing this knowledge improves intervention choices over the cheap fixed geometric rule, and matches the planner rollout at a fraction of its computation | **Partly supported, not robustly.** On the predeclared test composition every method except direct-only reaches success 1.000, so the comparison is about cost: C prepares 39 times (8 unnecessary), the cheap rule 48 (17 unnecessary), the planner rollout 31 (0). Paired objective differences (success − λ·cost): C minus rule +0.015 [0.000, 0.035] at λ = 0.01 and +0.039 [0.005, 0.080] at λ = 0.02 (C better, borderline at 0.01); C minus rollout −0.013 [−0.026, 0.000] at λ = 0.01 (equal success, marginally higher cost) at about 1/1000 of the rollout's decision-time computation (0.1 ms versus 125 ms per state). On the blocked-heavy split C under-prepares (success 0.896 against 0.969 for the rule and 1.000 for the rollout) and the objective difference to the rule is indistinguishable from zero (−0.023 [−0.148, 0.086]) while it is worse than the rollout (−0.081 [−0.190, 0.000]). |
| H1b, decomposition: C reaches a given quality with fewer complete-plan episodes than Q and scores unseen compositions | **First evidence in favour.** Plan-level learning curve (test Brier at 4 / 12 / 24 training parents): C 0.032 / 0.022 / 0.013 versus Q 0.057 / 0.022 / 0.025 on the stratified split; 0.048 / 0.080 / 0.073 versus 0.211 / 0.075 / 0.082 on the blocked-heavy split, i.e. C reaches with 4 groups what Q needs 12 groups for, then the two are close. Role-swapped compositional set (soup to basket with cheese and sauce as neighbours, never seen as complete plans): plan-level Brier C 0.012 versus Q 0.111 (0.111 without the plan indicator) and cheap rule 0.075. The compositional set had no decision headroom (direct always feasible), so this is a prediction-level result. |
| Regime | Execution never failed: all 212 failures among 1661 attempted calls are grasp-planning failures with zero motion cost, and the planner rollout R agreed with the executed outcome in 100% of calls. The reactive policy "plan direct, prepare only if planning fails" is therefore optimal (success 1.000 at the rollout's cost) and predicting before acting has nothing to save here, as Section 10 of the protocol anticipated. |

## 2. Development gate (`outputs/pilot/dev_gate_v2`)

Six layouts (two blocked by the proxy, one tight, one near, two free) × three plans × three perturbations = 54 branch evaluations, 108 attempted calls, plus 18 role-swapped executor validation calls.

- Primitive reliability: cheese→basket 48/54, soup→P 18/18, sauce→P 18/18, soup→basket 9/9, cheese→P 6/9. Every failure is `grasp_plan` (kinematic infeasibility), never an execution failure.
- Direct success by band: blocked 3/6, tight 3/3, near 3/3, free 6/6. On layout `standard-100-001A` relocating O1 enables the target grasp in 3/3 perturbations while relocating O2 does not (0/3).
- Planner rollout versus execution: 108/108 agreement. Outcome variance across perturbations: none.
- These measurements fixed the predeclaration: claim against R = computation at equal quality; reactive comparison expected uninformative; ≥ 4 disagreement test layouts required; band shares 20/10/9/9.

## 3. Transfer screen (`outputs/pilot/transfer_v2`)

48 standard parents × 2 variants + 8 role-swapped parents × 2 variants, 3 plans, 3 perturbations: 1008 full-plan evaluations, 1661 attempted calls, 336 initial states with ex-ante rollouts and features. No invalid layouts, no side-effect violations, no execution-stage failures. Split: 24 / 8 / 16 parents train / validation / test, **band-stratified** (test 7 blocked / 3 tight / 3 near / 3 free); see Section 3.5 for how this split was obtained.

### 3.1 Headroom and the intervention effect (all 336 states)

| Quantity | Value |
| --- | --- |
| Direct plan success | 237 (70.5%); by band: blocked 0.353, tight 1.0, near 1.0, free 1.0 |
| States where direct fails and relocating O1 / O2 / both / neither rescues the task | 43 / 58 / 8 / 6 (of 99) |
| Single-helper states in which the helpful neighbour is also the nearer one | 74 of 85 |
| Test layouts with a preparation that succeeds where direct fails (≥ 2 of 3 perturbations) | 10 of 32 (predeclared minimum 4: decision comparison conclusive) |
| Mean simulated time | direct success 11.3 s; relocation 14.5 s; failed direct attempt 0 s (planning-stage) |
| Planner rollout computation per initial state (5 rollouts) | 0.12 s |

### 3.2 Decisions on the 96 test states (16 held-out parents, stratified split)

| Method | λ | Success [95% CI over parents] | Sim s | Objective success − λ·cost [95% CI] | Preparations | Unnecessary |
| --- | --- | --- | --- | --- | --- | --- |
| Direct only | any | 0.677 [0.500, 0.833] | 7.3 | 0.604 [0.447, 0.745] at λ = 0.01 | 0 | 0 |
| Cheap geometric rule (validation-tuned band probabilities) | ≤ 0.02 | 1.000 | 18.9 | 0.811 [0.780, 0.840] at λ = 0.01 | 48 | 17 |
| Planner rollout R (cheapest plan whose stages all plan) | any | 1.000 | 16.2 | 0.838 [0.804, 0.868] at λ = 0.01 | 31 | 0 |
| Whole-plan predictor Q | 0.01 | 1.000 | 17.5 | 0.825 [0.792, 0.854] | 39 | 8 |
| Capability predictor C on cheap features | 0 | 1.000 | 17.6 | 1.000 | 40 | 9 |
| Capability predictor C on cheap features | 0.01 | 1.000 | 17.4 | 0.826 [0.793, 0.855] | 39 | 8 |
| C on full features (cheap + R verdicts) | ≤ 0.02 | 1.000 | 16.2 | 0.838 | 31 | 0 |
| Optimistic reactive bound | — | 1.000 | 16.2 | 0.838 at λ = 0.01 | — | — |

Paired group-bootstrap differences in the objective (C on cheap features minus the other method; 500 resamples of the 16 test parents): versus the cheap rule +0.006 [0.000, 0.015] at λ = 0.005, +0.015 [0.000, 0.035] at 0.01, +0.039 [0.005, 0.080] at 0.02, +0.259 [0.165, 0.354] at 0.05 (the rule keeps preparing when cost dominates); versus the planner rollout −0.007 [−0.014, −0.001] at 0.005, −0.013 [−0.026, 0.000] at 0.01, −0.015 [−0.039, 0.000] at 0.02; versus Q within ±0.01 everywhere; versus direct +0.221 [0.107, 0.337] at 0.01. Methods choose differently on 8–12 of the 96 test states (C versus rule) and 5–9 (C versus rollout) for λ ≤ 0.02; the rule and the rollout differ on 17. Decision-time computation per state: C 0.1 ms, cheap rule 0.1 ms, rollout 125 ms.

### 3.3 Predictions on held-out test parents (stratified split)

| Model | Call type | n | Brier | Base rate |
| --- | --- | --- | --- | --- |
| C cheap | direct target | 96 | 0.023 | 0.677 |
| C cheap | relocation | 192 | 0.000 | 1.000 |
| C cheap | target after actual preparation | 192 | 0.007 | 0.839 |
| C cheap | all | 480 | 0.008 | 0.871 |
| C full | all | 480 | 0.000 | 0.871 |

Intervention-effect prediction on 192 paired (state, preparation) pairs: C cheap Pearson 0.956 / Spearman 0.888, Q 0.885 / 0.816, cheap rule 0.760 / 0.760. Full-plan Brier of prepared plans: C 0.007, Q 0.015, rule 0.059. Nominal versus actual target predictions: Brier 0.007 for both, mean |Δp| 0.000. Coverage: nominal queries lie at median standardised nearest-neighbour distance 0.857 from training rows, inside the leave-one-parent-out baseline of the training rows (1.206); the 36 queries farther than the baseline have mean absolute error 0.035 against 0.013 for the 156 nearer ones, so coverage explains part of the small residual error.

### 3.4 Learning curve and compositional set (H1b)

| Training parents | C plan-level Brier | C call-level Brier | Q plan-level Brier | C success (λ = 0.01) | Q success |
| --- | --- | --- | --- | --- | --- |
| 4 | 0.032 | — | 0.057 | 1.000 | 1.000 |
| 12 | 0.022 | — | 0.022 | 1.000 | 1.000 |
| 24 | 0.013 | 0.008 | 0.025 | 1.000 | 1.000 |

On the blocked-heavy split (Section 3.5) the same curve reads C 0.048 / 0.080 / 0.073 versus Q 0.211 / 0.075 / 0.082 with decision success 1.000 / 0.865 / 0.896 versus 0.583 / 0.854 / 0.885: the decomposition advantage is a small-data advantage. Role-swapped compositional set (48 states): plan-level Brier C 0.012, C full 0.000, Q 0.111, Q without indicator 0.111, cheap rule 0.075, rollout 0.000; C's call-level Brier 0.008. Every method reaches success 1.0 there because direct was feasible in all 48 states.

### 3.5 The accidental blocked-heavy split, and the two analysis-time corrections

Two defects were found by the independent code review after the run (Section 7):

1. The transfer script's split routine did not stratify by band although the predeclaration says it does: the ten surplus blocked parents all landed in the test set (test = 12 blocked / 2 tight / 1 near / 1 free). Every parent's branches had been executed, so a geometry-only, seed-fixed stratified re-split (`splits_stratified.json`, shares 7/3/3/3 in test) was applied at analysis time. This is a deviation from "fixed before test generation": the re-split rule uses no outcome information, but it was chosen after outcomes had been seen, and the original split's results are therefore reported alongside. On the original split (`report_original_split.md`): direct success 0.510; at λ = 0.01 cheap rule 0.969 (67 preparations, 23 unnecessary; objective 0.757), rollout 1.000 (0.815), Q 0.885 (0.726), C cheap 0.896 (37 preparations, 0 unnecessary; 0.734); C minus rule −0.023 [−0.148, 0.086]; C minus rollout −0.081 [−0.190, 0.000]. The blocked-heavy set is where C's conservatism costs success: it withholds preparation in states where its direct-feasibility estimate is too optimistic.
2. The cheap clearance proxy counted neighbours lower than the open fingertips against the finger sweep (a 1.8 cm box under a can grasp whose fingertips are 4.2 cm up). It was corrected, the features of all logged states were recomputed from the logged poses (`features_before_recompute.jsonl` keeps the originals), and 9 role-swapped layouts changed band label (`band_relabel.json`); no standard layout changed band.

## 4. Section 10 decision table (stratified split, λ = 0.01 unless noted; verdicts from the paired CIs)

| Result row | Observed | Verdict |
| --- | --- | --- |
| No useful preparation effect exists | blocked-band direct success 0.35; 93 of 336 states rescued by some preparation; 10/32 disagreement test layouts | Not the case |
| Current-state predictions work but nominal-state predictions fail | nominal Brier 0.007 = actual Brier 0.007 | Not the case; the nominal edit is exact here |
| Nominal-state failures mainly on low-coverage queries | error 0.035 (36 far queries) vs 0.013 (156 near) | Small residual, partly coverage |
| Predictions improve but preparation costs erase decision benefits | success equal for all methods; C's 8 unnecessary preparations cost 0.013 objective against the rollout | Applies in part |
| The cheap geometric rule performs as well as C | C − rule +0.015 [0.000, 0.035] (λ = 0.01), +0.039 [0.005, 0.080] (λ = 0.02); on the blocked-heavy split −0.023 [−0.148, 0.086] | Borderline: C better only at λ = 0.02 on the stratified set, indistinguishable otherwise |
| The planner rollout agrees with executed outcomes almost everywhere | 100% agreement, 0 execution failures | **Applies**: only computation can be saved |
| The optimistic reactive policy matches proactive C | reactive objective 0.838 vs C 0.826 (reactive success is an upper bound by construction) | **Applies**: failures are free to discover at planning time |
| Too few disagreement layouts | 10 ≥ 4 | Not the case |
| Q works while C fails | C − Q +0.001 [0.000, 0.002] | Not the case |
| C reaches Q's quality with fewer groups / transfers to role-swapped compositions | plan-level Brier at 4 groups 0.032 vs 0.057 (0.048 vs 0.211 on the blocked-heavy split); compositional 0.012 vs 0.111 | **Applies**: first evidence for H1b within this primitive and object set |
| C improves the success/cost tradeoff over geometry under the predeclared claim | equal success to the rollout at 1/1000 of its computation but −0.013 [−0.026, 0.000] on the objective; better than the rule at λ = 0.02 only | Not supported as stated; the computation claim is nearly met |

## 5. Interpretation

1. The capability relationship is learnable and transfers. From 24 training parents (about 700 primitive calls) C predicts held-out primitive success, the post-preparation target's success from a nominal edit, and the paired effect of a specific relocation, clearly better than the cheap rule and better than Q; with 4 training parents it already matches Q trained on 12. That is the prediction half of H1 and the first evidence for H1b.
2. The decision half is weak for reasons that belong to the regime. The executor is deterministic and its planner exact on known geometry, so the planner rollout is an oracle, the reactive policy costs nothing extra, and the only room left for a learned model is to reproduce the oracle's choices more cheaply. On the predeclared test composition C does reproduce the oracle's success at 1/1000 of the computation and pays for it with 8 unnecessary preparations out of 96 decisions; on a blocked-heavy composition its direct-feasibility estimates are too optimistic in some states and it under-prepares. The cheap rule over-prepares everywhere. None of these differences is large relative to the confidence intervals of 16 test parents except at λ = 0.02 and above.
3. What the pilot does not show: any advantage over the planner itself, any value of proactivity, transfer to new objects or robots, or continual improvement. It also does not settle the decision comparison against the cheap rule: the sign depends on the test composition and on λ.

## 6. Recommended next steps

- **Move to a regime with real execution uncertainty** (protocol Section 10, row 7): plan on estimated rather than true poses, randomise friction/mass so grasps can slip, or let neighbours be disturbed by contact. The gate's R-versus-execution agreement is the diagnostic; the harness re-runs in about 15 minutes.
- **Strengthen φ_cheap for direct feasibility on contested layouts** (RQ1): the blocked-heavy split shows the residual mapping error; candidates are exact hand/finger sweep distances against neighbour meshes at the candidate grasp heights and wrist-limit margins for the required hand yaw.
- **Decision rule**: calibrate the preparation threshold per λ on validation (the protocol allows a validation-fixed rule); on the stratified set C errs toward unnecessary preparations, on the blocked-heavy set toward withholding them.
- **Tighten the confidence intervals and pre-register the split code**: doubling the test parents costs about 15 minutes; the stratified split routine is now tested (`test_stratified_splits_keep_band_shares`) and used by the transfer script.
- **Compositional decisions**: generate role-swapped layouts whose neighbours actually block the can (cans as blockers, not the flat box), so the compositional test also has decision headroom.

## 7. Independent review and fixes

A fresh-context reviewer (read-only) checked the harness against the plan's five review-focus items and the protocol. The simulation side passed all five (touching layouts accepted as blocked; blocked candidates skipped; failed preparations recorded as missing targets with the snapshot restored; restore reproduces the state; no outcome leakage into ex-ante decisions), with the join and split integrity verified against the run data. It found two critical analysis defects (the unstratified split; a learning curve that compared call-level to plan-level Brier) and six important ones (vacuous leakage and blocked-candidate tests, a coverage baseline inflated by same-layout duplicates, decision-table verdicts that ignored the computed CIs, the finger-sweep gating, and untested split code). All eight were fixed with tests that failed first; the corrected analysis is what this document reports. Deferred minor findings are listed in the ledger `.superpowers/sdd/2026-09-24-capability-transfer-harness/progress.md`.
