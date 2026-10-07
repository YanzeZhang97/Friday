# Pilot H1 predeclaration (fixed after the development gate, before test-layout generation)

Written 2026-09-24 from `outputs/pilot/dev_gate/` (6 layouts x 3 plans x 3 perturbations = 54 branch evaluations, 108 attempted M calls, plus 18 role-swapped executor validation calls). This document fixes the decision claims, sample composition and frozen parameters required by Section 9 of [the protocol](capability-transfer-pilot.md). Harness design: [spec](superpowers/specs/2026-09-24-capability-transfer-harness-design.md).

## Gate measurements

| Measurement | Value |
| --- | --- |
| Executed M calls that failed during execution (grasp slip, drop, placement, return) | 0 of 99 executed calls |
| Planning-stage failures (`grasp_plan`, no motion) | 9 of 108 attempted calls |
| Planner rollout R verdict vs executed outcome | agreement 108/108; 0 positive verdicts followed by execution failure; 0 negative verdicts followed by success |
| Primitive reliability | cheese->basket 48/54 (all 6 failures are planning-stage on one blocked layout); soup->P 18/18; sauce->P 18/18; soup->basket (role swap) 9/9; cheese->P (role swap) 6/9 (3 planning-stage failures on one swap layout) |
| Direct success per proxy band | blocked 3/6, tight 3/3, near 3/3, free 6/6 |
| Prepared plans in the blocked band | prep_o1 6/6, prep_o2 3/6: on layout `standard-100-001A` relocating O1 enables the target grasp, relocating O2 does not |
| Outcome variance across the 3 perturbations | none: every plan has identical outcomes across its perturbations |
| Cost of a failed direct attempt | 0 control steps (planning-stage), about 0.1 to 4 s of planner wall time |
| Cost of a successful call | mean 247 control steps (12.3 s simulated) |

## Decisions fixed before test generation

1. **Claim against the planner rollout R:** *equal decision quality at a small fraction of R's decision-time computation.* R agreed with every executed outcome, so there is no stochastic-execution gap for a learned model to capture; H1's quality claim is made against the cheap geometric rule only.
2. **Reactive comparison:** *expected uninformative.* Every direct failure in the gate was a planning-stage failure with zero motion cost, so an agent that plans direct first and prepares only when planning fails loses nothing; proactive prediction cannot show a benefit in this regime. The optimistic reactive policy is still reported.
3. **Minimum disagreement layouts:** the decision comparison is reported as *inconclusive* if fewer than **4 of the 32 standard test layouts** (16 parents x 2 variants) have a prepared plan that succeeds where direct fails in at least 2 of 3 perturbations.
4. **Band shares for the transfer screen (standard role set, 48 parents):** blocked 20, tight 10, near 9, free 9. Rationale: the only mixed outcomes occurred in the blocked band; near/free are retained as the "close but not interfering" controls. Splits are stratified by band (24 train / 8 validation / 16 test parents). Compositional set: 8 role-swapped parents, 2 per band, test only.
5. **Cost weights:** lambda in {0, 0.005, 0.01, 0.02, 0.05} per simulated second (unchanged from the spec). Cost = simulated seconds of executed motion; decision-time computation is reported separately.
6. **Frozen executor** (`M-v1`, code+parameter hash `bc8ad98fb486c8f7`): controller kp 150, output_max 0.10; budgets: grasp plan 4.0 s, transport plan 3.0 s, return plan 2.0 s, execution cap 600 control steps; tolerances: lift rise > 0.08 m, hold drift < 0.02 m, side effect > 0.05 m or topple > 45 deg fails the full task; release clearances basket 0.03 m, region 0.01 m; grasp candidates: box 3 offsets across the short side, cylinders 4 closing axes; destination yaw free in {0, pi, +-pi/2}; execution noise sigma 0.003 rad; measured gripper: fingertip 0.0092 m below the pad centre, hand bottom 0.0310 m above the TCP.
7. **Perturbations:** pose jitter +-3 mm / +-2 deg on T, O1, O2; robot joint jitter +-0.005 rad; waypoint noise sigma 0.003 rad; three per layout (unchanged).

## Consequence for interpretation

Because execution never failed after a positive planner verdict, success labels in this regime coincide with kinematic feasibility. The transfer screen therefore tests (i) whether the cheap analytic features let C predict feasibility and intervention effects on unseen layouts without planner calls (the computation claim of RQ4), (ii) whether C beats the cheap rule's thresholds in decision quality, and (iii) H1b: C versus Q on the learning curve and the role-swapped compositions. A decision-quality win over the planner rollout is not claimable here, as the protocol anticipated (Section 10, row 7).

## Revision: executor M-v2 (same day, before the reported transfer screen)

The first transfer screen (`outputs/pilot/transfer`, executor M-v1) exposed a planner-stage defect unrelated to obstruction: the transport target above the destination was solved only with the velocity-cost IK seeded at the lift configuration, which under-reaches, so 79 of 1655 attempted calls failed as `transport_plan: no_ik` (73 of them cheese to basket, concentrated in the near/free bands) although the plain solver finds a solution in every sampled case (25/25). M-v2 tries the plain solver first (regression test `test_transport_ik_found_for_awkward_box_yaw`); nothing else changed. The gate was re-run (`outputs/pilot/dev_gate_v2`): identical outcomes (R agreement 108/108, zero execution-stage failures, direct 3/6 in the blocked band, prep_o1 6/6, prep_o2 3/6 on the same layout), so every decision above stands. Executor code+parameter hash for M-v2: `92ff73845b806b0f`. The reported transfer screen is `outputs/pilot/transfer_v2` (same layouts and splits: generation is deterministic in the seed and gripper geometry); the v1 run is kept as a record of the defect.

## Deviations found after the run (2026-09-24, independent code review)

1. **Split stratification was not implemented as declared.** The transfer script's round-robin allocation put the ten surplus blocked parents into the test set (12/2/1/1 by band instead of 7/3/3/3). A geometry-only, seed-fixed stratified re-split was applied at analysis time (`transfer_v2/splits_stratified.json`); it uses no outcome information but was performed after outcomes had been seen, so the [results](capability-transfer-pilot-results.md) report both splits. The corrected routine (`layouts.make_splits_stratified`) is tested and now used by `run_transfer.py`.
2. **Finger-sweep gating of the cheap proxy.** Neighbours lower than the open fingertips were counted against the finger sweep; corrected, features recomputed from the logged poses (`features_before_recompute.jsonl` kept), 9 role-swapped layouts relabelled (`band_relabel.json`), no standard layout changed band.
3. **Learning-curve metric.** The H1b learning curve now compares plan-level Brier for both C (composed probabilities) and Q; C's call-level Brier is reported separately.
