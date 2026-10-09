# Regime U predeclaration: execution uncertainty from pose estimation (written before the runs, 2026-09-25)

Follows the [pilot results](capability-transfer-pilot-results.md) and the [predicate evaluator experiment](capability-predicate-evaluator.md): the deterministic, known-geometry regime made the planner rollout R an oracle. This regime injects the one uncertainty source that a probe showed to be both physically realistic and margin-dependent here.

## Regime definition

- **Perception noise.** Before every primitive call the agent receives an estimate of the poses of the three movable working objects (target and both neighbours): true pose plus Gaussian error, σ_xy in {5 mm, 10 mm} (run U5, run U10), σ_yaw = 0.6·σ_xy per cm (3° at U5, 6° at U10). Basket and ketchup poses are exact (fixtures). Planning (grasp, transport, return), the planner rollout R, the ex-ante features and the predicate evaluator all use the estimate; physics uses the truth. The three branches of one initial state share the same initial estimate (the decision is made on it); calls after a preparation get a fresh estimate.
- **Friction and mass are not randomised.** Probe (2026-09-25): LIBERO objects weigh 6 to 27 g and the gripper applies 20 N, so a slip needs μ ≤ 0.05 at 10× mass; below that everything holds. Not a graded signal.
- **Everything else** is the frozen executor M-v2 (same candidates, budgets, tolerances, controller, waypoint noise), the same 112 layouts and the same band-stratified split as `outputs/pilot/transfer_v2` (`splits_stratified.json`), 3 perturbations, 3 plans: 1008 evaluations per run.

## What is measured (each run)

1. R-versus-execution agreement overall and per stage; execution-stage failure distribution and cost (control steps, disturbance of non-selected objects); side-effect violations.
2. Exact-evaluator margins on the estimated pre-call state: obstruction margin m_obs (nearest-neighbour clearance minus threshold) and target slack s_t (min gripper-target gap at the grasp height, i.e. (opening − width)/2 for a centred candidate). Execution success of calls with a positive R verdict as a function of m_obs/σ and s_t/σ, per stage.
3. A calibration layer: per execution stage, a binned Beta-count table over (m_obs/σ, s_t/σ), fitted on training parents (posterior mean with a Beta(1,1) prior), reported with its counts (evidence density). Also the pilot's learned C on cheap features, for continuity.
4. Decisions on test parents at λ in {0, 0.005, 0.01, 0.02, 0.05}: direct only; planner-rollout rule (on the estimate); calibrated evaluator (R verdict × calibrated stage success products, cost expected over failure stages); C cheap; optimistic reactive bound. Paired group-bootstrap CIs of the objective as before.

## Claims and pass criteria (fixed now)

- **U-a (gap).** R agreement with execution drops below 0.97 in U10 (and below 0.99 in U5); the missing agreement is execution-stage failures after positive verdicts, with non-zero motion cost. Otherwise the regime is not informative and is reported as such.
- **U-b (margin law).** Among positive-verdict calls, execution success is monotone in m_obs/σ and in s_t/σ (Spearman > 0.5 across bins with ≥ 10 calls) and a logistic fit in m_obs has a width (1/slope) between 0.5σ and 3σ.
- **U-c (learned layer adds to the planner).** On test parents the calibrated evaluator's objective exceeds the planner-rollout rule's at λ = 0.01 with a paired CI excluding zero; on the states where R's verdict was wrong in execution it must be better by at least 0.05 in success. If U-a holds but U-c fails, the layer is learnable but not yet decision-relevant.
- **U-d (proactivity).** The optimistic reactive bound is compared on the objective; proactivity is worth something only if the calibrated evaluator's objective is within the reactive bound's CI or above.

## Seeds and outputs

Estimate noise seeded by `stable_seed(layout_id, k, call_id)`; runs in `outputs/pilot/u5/` and `outputs/pilot/u10/`; analysis by `pilot/scripts/analyze_uncertainty.py`; results in `docs/capability-uncertainty-results.md`.
