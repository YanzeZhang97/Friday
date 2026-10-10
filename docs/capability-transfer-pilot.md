# Pilot H1: transferable capability predictions before and after intervention

Status: **EXPLORATORY DESIGN — EXECUTED 2026-09-24** (development gate + transfer screen; see the [predeclaration](capability-transfer-pilot-predeclaration.md) and the [results](capability-transfer-pilot-results.md); harness in `pilot/`). Follow-ups: regime U with Gaussian pose noise ([results](capability-uncertainty-results.md), 2026-09-25) and regime P with ASPIRE's SAM3 pose estimator in the loop ([results](capability-perception-results.md), 2026-09-26); the amodal corrector learned from contact, online with the estimator in the loop ([results](capability-amodal-results.md), 2026-09-28), and its cross-object validation in living-room scene 2 ([results](capability-amodal-transfer-results.md), 2026-09-30); and the grounding comparison for bias 2, ASPIRE's Molmo-pointing path against the text prompt, offline on the pilot states and, as an exploratory addendum, in the scene-2 closed loop ([results](capability-grounding-results.md), 2026-10-01); and the observe subtask's offline stage 1, viewpoint changes against grounding doubts ([results](capability-observe-results.md), 2026-10-02); and agent v1 evaluated 2026-10-06, the capability-aware agent in closed loop in both living-room scenes ([results](capability-agent-results.md)); and agent v1.1, the same 26-run evaluation re-run 2026-10-06 to 2026-10-08 on the corrected code (module version 37a2cc7b249f), with the same gate verdicts as v1 ([pre-declaration](capability-agent-v11-predeclaration.md), [results](capability-agent-v11-results.md)); and T-X2, a planning-only test on known geometry of whether a temporary placement chosen without knowing the next task blocks it, run 2026-10-09 ([pre-declaration](capability-tx2-predeclaration.md), [results](capability-tx2-results.md); the pre-declared kill rule fired: no such content in the living room); and the kitchen drawer probe package, run gate by gate from 2026-10-09 ([pre-declaration](capability-drawer-probe-predeclaration.md), [results](capability-drawer-probe-results.md)): the top drawer passed G0 and K0 and reads 0.917 / 0.722 on open at the known-geometry gate E-V1; the middle drawer fails K0 as pre-declared (W2 locked on the open tray's back wall at openings above 15.5 cm; the W2 v2 fix is verified on a re-run of the same states, within 0.74 mm everywhere, 2026-10-09 23:22) and E-V1 on the frozen chain (it cannot clear the hand's corridor; open 0.42, below the kill line), while the amended preparation rules E-V1c pass open (0.994) and close (0.922) on the same layouts and place_in stays at 0.659 on the frozen criterion (2026-10-09 23:05); the probe (Section 6 frozen 2026-10-10 11:58 after the user's six decisions) ran 11:59–14:02: 5 mm planning noise changes nothing resolvable, 10 mm breaks the relocations' execution (middle task 0.71 → 0.41), SAM3 in the loop drops the task to 0.28 / 0.05 through the mis-grounding of three of seven object names, the drawer's sweep side effect is 0 in 1048 opens, the hidden object stops mattering under the closable criterion, the other-drawer precondition is real at the top (37 of 44 colliding plans without the joint state), and of the three relative tests only the execution-reliability one wins (+0.061); sequential-arrival content ≈ 3 % of eligible middle states, 0 at the top. Original status line: EXPLORATORY DESIGN — NOT EXECUTED. This protocol tests the first empirical hypothesis toward [learning capability boundaries and proactively changing their conditions](<../ASPIRE Capability Aware Agent Research Idea_old.md>). The [first-validation overview](<../ASPIRE Capability Aware Agent Research Idea.md>) summarizes its role.

Changes in this revision: a planner-rollout reference and an optimistic reactive reference (Section 7); a development-gate measurement of the gap between planner verdicts and execution outcomes, which fixes the form of H1's decision claim before test generation (Section 9); a secondary decomposition hypothesis H1b with a role-swapped compositional test set and a C-versus-Q learning curve (Sections 1, 2, 7, 9); explicit perturbations, failure stages, feature sets, support coverage, cost-weight sweeps, generator stratification, and an inconclusive outcome (Sections 3–6, 8, 10).

## 1. The first hypothesis

> **H1. With the manipulation executor fixed, old interaction experience can teach a geometric capability relationship that transfers to unseen layouts: before execution, it predicts the reliability of direct manipulation and how a specific preparation will change the prospects of completing the task. Reusing this knowledge improves intervention choices over cheap fixed geometric rules, and matches or improves the choices of a full planner rollout on nominal geometry at a small fraction of its decision-time computation, after preparation failures and costs are counted.**

Whether the pilot may claim "matches" or "improves" against the planner rollout is not a free choice. In a known-geometry simulator with a deterministic planner, the rollout's verdict differs from the executed outcome only through execution stochasticity: grasp slip, contact during transport, tracking error, settling. Section 9 measures that gap in the development gate and fixes the decision claim before any test layout exists. If the gap is small, learned capability can only save computation in this regime, and the pilot reports a quality/computation tradeoff rather than a decision-quality win.

> **H1b (secondary, decomposition). Because C is fit to individual primitive calls, it reaches a given held-out decision quality with fewer complete-plan episodes than a whole-plan predictor Q trained on the same trajectories, and it scores plan compositions that never appeared as complete plans in training.**

H1b is the part of the long-term objective that distinguishes decomposed capability knowledge from comparably informed whole-plan memory. Equal C and Q performance on plans both have seen is expected and is not evidence either way. Only the learning curve and the compositional test set of Section 9 bear on H1b.

The uncertain premise is the existence of an **empirically learnable, transferable relationship between geometry, skill success, and intervention effects**. Merely demonstrating that obstacle removal sometimes helps does not test learning. Merely selecting well among three plans does not establish that the robot learned reusable capability knowledge. Matching a planner rollout without saving computation does not establish that learning added anything.

Require evidence for both prediction and use: can the same capability predictor evaluate current and changed conditions, and do those predictions support worthwhile preparations in new layouts? This is a local test with one frozen manipulation primitive, not a claim of universal capability modeling or lifelong learning.

## 2. Minimal scene and action choices

Retain the existing tabletop design:

| Item | Selection |
| --- | --- |
| Robot and support | Franka and LIBERO living-room table |
| Target T and goal G | cream_cheese_1 into basket_1 |
| Possible objects to relocate | O1 = alphabet_soup_1; O2 = tomato_sauce_1 |
| Temporary destination P | One supplied, geometry-validated placement region |
| Other object | Keep ketchup_1 outside the working region and fixed |

The local [source BDDL](../../ASPIRE/aspire/sim/cap/third_party/LIBERO-PRO/libero/libero/bddl_files/libero_90/LIVING_ROOM_SCENE1_pick_up_the_cream_cheese_box_and_put_it_in_the_basket.bddl) and object assets exist. The [Franka API](../../ASPIRE/aspire/sim/cap/integrations/franka/libero.py) exposes grasp/transport planning and execution, while the [privileged API](../../ASPIRE/aspire/sim/cap/integrations/franka/libero_privileged.py) exposes object poses. These are starting points, not a validated intervention benchmark.

Two facts about these assets shape the design. In the source BDDL, the initial regions place both neighbors more than 20 cm from the target, so the native scene has no obstruction and no headroom; every contested geometry in this pilot is generator-constructed (Section 3). The API's planning functions accept an explicit collision world and return a feasibility verdict without executing; the planner-rollout reference of Section 7 uses exactly this.

Use a separate known-geometry research harness; this is not an ASPIRE perception-protocol reproduction. No simulator, service, or new trial has been launched for this design.

With a common primitive \(M(x,d)\) that moves object x to destination d, the choices are:

- Direct: \(M(T,G)\).
- Prepare with O1: \(M(O1,P)\), then \(M(T,G)\).
- Prepare with O2: \(M(O2,P)\), then \(M(T,G)\).

Only one preparatory relocation is allowed. Keep the basket approach and later transport uncomplicated. Temporary-placement search, navigation, new object categories, perception learning, and sequence discovery are outside this experiment.

**Role-swapped compositions (test only).** A separate compositional test set uses T = alphabet_soup_1 with goal G = basket_1, and the relocatable neighbors are cream_cheese_1 and tomato_sauce_1. Training and validation splits never contain these compositions. C has observed \(M(\text{soup},P)\) and \(M(\text{cheese},G)\) calls and must compose \(M(\text{soup},G)\) and \(M(\text{cheese},P)\); Q has never scored these complete plans. Object roles change; the primitive, destinations, table, and feature computation do not.

## 3. Layouts that distinguish geometric conditions

Vary target pose and neighbors' positions/orientations within valid workspace bounds. Include contrasts where:

| Contrast | Question |
| --- | --- |
| A neighbor is close but outside useful approach/extraction regions | Can the model recognize that preparation is unnecessary? |
| Neighbor distances are similar but interference with the manipulation differs | Can it identify the relevant object rather than use proximity? |
| One grasp direction is blocked but another remains available | Does it preserve the value of direct alternatives? |
| Both neighbors constrain access or a preparation is difficult | Can it predict limited benefit or failure of one relocation? |

Construct paired variants that hold the robot/target configuration approximately fixed while changing obstructing relationships. Generate geometry first and measure outcomes; do not assign “clearing helps” labels from the layout name or discard layouts where it does not help.

**Generator ranges and stratification.** Report the generator's ranges and, per band of a cheap clearance proxy (for example, the minimum distance from a neighbor to the swept volume of the fixed grasp/extraction candidates), the development-gate direct success rate. If M's grasp candidates are mainly top-down, a neighbor interferes only when it lies within a few centimeters of the finger sweep or under the descending gripper, and the contested band is narrow. Stratify every split so that a predeclared share of parent groups falls in the band where development outcomes were mixed, and a comparable share in “near but not interfering” layouts. Otherwise “always direct” is trivially optimal or preparation is trivially required, and the decision comparison has nothing to resolve. Stratify by geometric proxies computed before execution, never by observed outcomes.

Validate stable support, collision extents, and initial state validity. P must accommodate either neighbor and preserve target/goal access, but its existence does not guarantee a successful relocation trajectory. Keep all variants of a parent layout in one data split.

## 4. Freeze a meaningful manipulation primitive

Validate \(M(x,d)\) for the target and both neighbors, then freeze its code, object-relative grasp candidates, controller, IK/planner limits, collision handling, retry schedule, and outcome criteria. Also validate the role-swapped calls \(M(\text{soup},G)\) and \(M(\text{cheese},P)\) on development layouts, so that failures on the compositional test set are not executor incompetence.

Use known geometry and reasonable alternative grasps and collision-free detours. Verify carried-object and neighboring-object collisions; successful IK alone is not a successful move. Check ordinary direct competence over a reasonable budget range during development, rather than choosing a weak budget that makes clearing appear necessary. Declare the grasp candidate set and report how often each candidate is used.

One M call includes all its allowed internal retries and ends in success or failure under a fixed budget. The primary plans contain one target M call; no extra whole-call retries or switches between plans follow its failure. This keeps the predicted capability and its measured outcome under the same contract.

**Failure stages.** Every M call ends in success or in a failure attributed to one declared stage: grasp planning, grasp execution (miss or slip), lift, transport planning, transport execution (collision or drop), release/placement, return. Record the stage, the motion and computation spent before failure, and any non-selected object displaced beyond tolerance. Planning-stage failures cost no motion and are cheap to discover; execution-stage failures are expensive and can disturb the scene. This distribution bounds how much a prediction made before acting can be worth (Sections 7, 8).

**Planner rollout \(R\).** Define \(R(s,x,d)\) as M's planning stages (grasp plan, transport plan with the object attached at the planned grasp, return plan) run under the frozen limits on the known geometry of state s, without execution, returning per-stage verdicts and planning time. Log \(R\) on the current state before every attempted M call. This costs planner computation only, no simulation rollouts. The agreement between \(R\)'s verdict and the executed outcome is the stochastic-execution gap that a learned capability model could capture beyond geometry.

Every successful move physically grasps, transports, releases, settles, and returns to a common retreat posture. Direct manipulation starts from that posture too. Count the return motion and any failure; log residual pose error. No arm reset occurs between preparation and target manipulation.

All methods receive the same per-call limits and episode cap, which accommodates the two-call plan. The direct plan can finish sooner; measure actual effort rather than treating unused budget as cost. Freeze success tolerances, settling duration, and limits on unintended movement of non-selected objects on development data.

## 5. Collect paired primitive and full-plan outcomes

For each layout and perturbation, restore the same complete initial simulation/controller state and execute all three branches. Reset only between branches. Within a prepared branch, retain the actual changed geometry, contacts, settling, and robot state. Refresh the collision world using the common execution contract.

**Perturbations.** One perturbation re-seeds controller and physics noise and applies a declared small pose jitter to all movable objects within a fixed radius; log both. Keep the radius small enough that the cheap geometric features of Section 6 barely change, so the three perturbations of one layout estimate outcome variation at approximately fixed geometry rather than geometric variation.

For every attempted M call, record its pre-state geometry, manipulated object/destination, the pre-call rollout verdict \(R\), outcome and failure stage, post-state, planner/motion cost, executor version, and seed. Also retain whole-plan success and cost. A failed preparation or return terminates that branch: full-plan success is zero, while the unattempted target call has a missing outcome, not an observed failure.

The resulting records support two labels:

- **Primitive capability:** did this M call achieve its declared object/destination goal under its budget?
- **Intervention value:** did the full prepared plan outperform direct execution from the paired initial state, including preparation costs and failures?

Define full-task success as the target stably released in the basket and, when preparation is used, the relocated object in its allowed region, with declared side-effect tolerances. Keep native goal satisfaction as a separate diagnostic.

All three test branches are evaluator-only evidence. Each method commits its predictions and choice from initial geometry before those branch outcomes are revealed. Teleported nominal states are inputs to predictors and to the rollout reference; they never supply outcome labels. State deletion or teleportation cannot substitute for an executed preparation.

## 6. Learn and reuse one capability relationship

As a minimal implementation, fit a small tree model to attempted primitive calls:

\[
C_\theta(\phi(s,x,d))=(\hat p_M,\hat c_M).
\]

Use the same predictor for direct target moves, object relocations, and target moves under changed conditions. Exclude scene names, object identifiers, branch indices, and future execution results from the features.

**Two feature sets.** \(\phi_{\text{cheap}}\) uses analytic geometry only: robot configuration, manipulated-object and destination geometry, surrounding objects, and approximate clearance/overlap between neighbors and the swept volumes of the fixed grasp and extraction candidates, with alternative-approach information retained. It makes no planner calls. \(\phi_{\text{full}}\) adds the per-stage verdicts and planning times of \(R\) on the same state. C on \(\phi_{\text{cheap}}\) is the primary model and tests whether learned capability can stand in for planner computation. C on \(\phi_{\text{full}}\) is an ablation that tests whether learning calibrates planner verdicts to execution outcomes. Report both, not only the better one, and state what C predicts that its features do not already encode.

The representation and candidate envelopes are supplied; their empirical relationship to execution outcomes is learned. This is not autonomous predicate discovery. Fit complexity and cost tradeoffs on training/validation groups.

For each candidate relocation j, construct a **nominal** changed state \(F_j(s)\): place Oj at P, retain other objects, and use the prescribed retreat posture. This analytical edit requires no learned full-world transition model. It is a prediction of the successful preparation's result, not an observed future state.

Before executing anything, query:

\[
\hat p_D=\hat p_M(s,T,G), \qquad
\hat p_j=\hat p_M(s,Oj,P)\,\hat p_M(F_j(s),T,G).
\]

The second expression approximates full-plan success by combining preparation success with target success in the nominal resulting state. It is not an exact equality for stochastic arrival states. Record the predicted target capability after preparation separately from full-plan success.

Estimate full cost from preparation cost plus the target cost weighted by the chance it will be attempted; include common planning/inference overhead. Choose a plan using a validation-fixed success/cost rule, such as predicted success minus a weighted cost. Freeze units before test. Evaluate every method at the same predeclared set of cost weights \(\lambda\) rather than at one operating point, and report success versus cost across that set (Section 8). Report motion and computation separately.

**Support coverage.** For every nominal state \(F_j(s)\) queried at test time, record its distance to the training data in feature space, for example the nearest-neighbor distance in standardized \(\phi_{\text{cheap}}\) or the training occupancy of the tree leaf it falls in. A nominal-state prediction error on a low-coverage query is a coverage failure; on a well-covered query it is a mapping failure. Section 10 keeps these apart. To the tree model, a nominal state is only another feature vector; “transfer to changed states” is ordinary generalization whose success depends on this coverage.

After execution, a diagnostic may query C on the **actual** pre-target state. Comparing nominal-state and actual-state predictions distinguishes a poor capability model from an inaccurate prediction of preparation's result. Actual post-preparation geometry must not enter the initial intervention choice.

## 7. Comparisons: six methods

| Method | Role |
| --- | --- |
| Direct only | Lower reference: whether preparation has useful room to improve the task |
| Cheap geometric rule | Analytic geometry only, on current and nominal changed states: reach, clearance of the fixed grasp/extraction candidates, placement-region fit, and cost proxies. Thresholds tuned on validation. No planner calls and no learned mapping. Same information as \(\phi_{\text{cheap}}\). |
| Planner rollout \(R\) | M's planning stages run without execution on current and nominal states under the frozen limits; for prepared plans, chain the relocation stages and then the target stages from the nominal post-relocation state. Decision rule: the cheapest plan whose stages all plan, direct if none. One planner seed per stage; a multi-seed frequency is an optional diagnostic. Upper reference for non-learned geometric knowledge. Report its decision-time computation. |
| Optimistic reactive policy | Not executed. From paired branches: take the direct branch; if it fails, add its recorded failed-attempt cost and the outcome and cost of the best executed prepared branch. Optimistic on two counts: it assumes the failed attempt left the scene unchanged and that the follow-up picks the best object. Upper bound on “try direct, then prepare.” |
| Whole-plan predictor Q | Learn complete-plan success/cost from the same trajectories, initial geometry, nominal geometry, and a plan indicator; represents the previous plan-scoring approach. On the compositional test set, also report Q without the indicator. |
| Reused capability predictor C | Learn primitive capability once and evaluate original and predicted changed conditions to select preparation; on \(\phi_{\text{cheap}}\) (primary) and \(\phi_{\text{full}}\) (ablation). |

H1's decision claim is against the two geometric methods. Against the cheap rule the claim is decision quality. Against the rollout the claim is fixed by the development gate (Section 9): decision quality if the rollout's verdicts disagree with executed outcomes often enough to leave room, otherwise equal decision quality at a small fraction of the rollout's computation. Without the rollout in the table, “competent fixed geometric baseline” is undefined and the natural reviewer question “why not just plan?” has no answer.

The optimistic reactive policy bounds the value of predicting before acting, which the long-term objective calls proactive. If it matches proactive C in success and total cost, the pilot has not demonstrated a benefit from proactivity in this regime, whichever method predicts best.

H1b is tested by C against Q on the learning curve and the compositional test set only. Equal decision performance on the standard test set is expected and uninformative. Q succeeding while C fails cannot establish successful capability reuse.

Give the geometric and learned methods the same candidate plans, available geometry, recorded experience access, tuning opportunity, and execution cap. Whole-plan Q may use the same nominal geometry and intermediate training records; do not give C extra interactions. Measure decision-time computation per method: feature computation and inference for C and Q, rule evaluation for the cheap rule, planning time for the rollout. Report training time separately. Calibrate any geometric probability score on validation data only.

Remove the standalone proximity baseline: the matched-distance layouts already challenge it, and the stronger geometry comparison is more informative. Full ASPIRE reproduction, extra perception stacks, and a large ablation matrix are deferred.

## 8. What to measure

| Evidence | Measurement | Interpretation |
| --- | --- | --- |
| Capability boundary generalizes | Held-out primitive prediction loss, e.g. Brier score, reported separately for direct target, relocation, and post-preparation target calls | Tests the shared geometry-to-skill relationship |
| Intervention effect is predicted before acting | Compare \(\hat p_j-\hat p_D\) with paired full-plan outcome differences; report full-plan prediction loss too | Includes preparation failures; avoids credit for an easier target state that cannot be created reliably |
| Nominal geometry is adequate | Compare ex-ante nominal-state target predictions with actual-state diagnostic predictions on attempted target calls | Locates errors in capability prediction versus the preparation-result approximation |
| Planner verdict versus execution | Per-call agreement between \(R\)'s verdict and the executed outcome, by stage; the rate of execution-stage failures after a positive verdict | Sizes the stochastic-execution gap; fixes whether the H1 claim against the rollout is quality or computation |
| Value of acting before failure | Failure-stage distribution and recorded cost of failed direct attempts; proactive C versus the optimistic reactive policy on success and total cost | If most direct failures are cheap planning-stage failures, prediction before acting has little to save |
| Coverage of changed states | Feature-space distance of test-time nominal states to training data; prediction error stratified by coverage | Separates coverage failures from mapping failures |
| Predictions improve decisions | Final success versus full execution cost across the predeclared \(\lambda\) set; unnecessary preparations and useful object choices | Tests practical value relative to the cheap rule and the rollout under the predeclared claim |
| Decomposition data efficiency | C and Q held-out prediction and decision quality on nested 4/12/24 training groups | Tests H1b; a persistently steeper C curve is the first evidence of a decomposition advantage |
| Compositional reuse | C and Q on the role-swapped test set | Tests H1b; Q has never scored these plans |
| Robustness of the decision comparison | The number of test layouts on which compared methods choose differently; stability of conclusions across \(\lambda\) | A conclusion that holds at one \(\lambda\) only, or rests on very few disagreement layouts, is reported as fragile or inconclusive |

Predeclare the decision objective, the \(\lambda\) set, and the minimum number of disagreement layouts (Section 9) using development/validation data. Confidence intervals resample whole parent-layout groups, preserving all paired observations. Include failures and costs from every attempted stage.

Three perturbations do not establish precise per-layout success probabilities or a sharp physical boundary. Analyze prediction errors and effects across held-out groups; any displayed threshold is an operational prediction, not proof of feasibility. The best observed branch is an optimistic diagnostic, not a true optimal policy.

## 9. Development gate and transfer screen

**Development gate:** six varied layouts × three plans × three paired perturbations = 54 full-plan evaluations, plus role-swapped validation calls of M and planner rollouts, which add computation but no further simulation runs. Check ordinary primitive reliability, state restoration, changed geometry, and whether useful outcome contrasts exist. Additionally measure: (a) agreement between \(R\)'s verdicts and executed outcomes per stage; (b) the failure-stage distribution and the cost of failed direct attempts; (c) direct success rate per clearance band, to set the stratification of Section 3. Stop to diagnose the executor if nearly everything fails; do not weaken direct behavior if it already handles the layouts.

**Fix the decision claim before test generation.** From (a), predeclare whether the H1 claim against the planner rollout is decision quality or computation at equal quality. From (b), predeclare whether the reactive comparison is expected to be informative. From development-gate outcome variance, predeclare the minimum number of disagreement layouts below which the decision comparison is reported as inconclusive rather than negative. Record these decisions in the versioned protocol before any test layout is generated.

**Provisional transfer screen:** 24 training, 8 validation, and 16 test parent groups × two variants × three plans × three perturbations = 864 full-plan evaluations, plus a compositional test set of 8 role-swapped parent groups × two variants × three plans × three perturbations = 144 evaluations, 1008 in total. Planner rollouts and the reactive reference add computation, not simulation runs. If the simulator budget must stay at 864, take the 8 compositional groups out of the 16 standard test groups and accept the weaker standard test. Primitive labels come from the same trajectories. Finalize generator ranges, stratification, budgets, and tolerances after development and before test generation/outcome inspection.

Hold out whole parent groups, including rotated/nearby variants and counterfactual branches. Freeze models and thresholds before test. Fit both C and Q on nested 4/12/24 training-group subsets with the same validation/test groups; the gap between their curves is the data-efficiency test of H1b, and the curve also shows whether more old experience helps predictions and decisions at all. This offline learning curve does not establish an online lifelong-learning mechanism. Refitting a tree from scratch also sidesteps the representation question of RQ1 and the retention question of RQ5; this pilot does not touch either.

## 10. How the pilot changes the research decision

| Result | Decision |
| --- | --- |
| No useful preparation effect exists in the tested regime | The scene/executor provides little headroom; this does not test a useful learning mechanism |
| Current-state predictions work, but nominal-state predictions fail on well-covered queries | The tested capability representation does not support H1 |
| Nominal-state predictions fail mainly on low-coverage queries | Data coverage, not representation, is the limit; extend the generator before revising the model |
| Actual-state predictions work, but nominal-state predictions fail | The preparation-result approximation is inadequate; no successful ex-ante intervention prediction is established |
| Predictions improve but preparation costs erase decision benefits | The relationship may be learnable, but net planning value is not established |
| The cheap geometric rule performs as well as C | Reconsider the added value of accumulated outcome experience in this regime |
| The planner rollout agrees with executed outcomes almost everywhere | Learned capability can only save computation here; report the quality/computation tradeoff and move the question toward RQ4 or toward a regime with real execution uncertainty |
| The optimistic reactive policy matches proactive C | Predicting before acting has no demonstrated value in this regime, because failures are cheap to discover or failed attempts do not disturb the scene |
| Too few disagreement layouts, or conclusions flip across \(\lambda\) | The decision comparison is inconclusive; report prediction results on their own and count the pilot as neither positive nor negative on decisions |
| Q works while C fails | Supports learned plan selection; revise the proposed capability reuse mechanism |
| C and Q are equal on the standard test set, and C is not better on the learning curve or the compositional set | H1 may hold, but no decomposition advantage is shown; the case against whole-plan memory stays open |
| C reaches Q's quality with fewer training groups, or transfers to role-swapped compositions where Q does not | First evidence for H1b within this primitive and object set |
| C predicts capability/effects across new layouts and improves the success/cost tradeoff over geometry under the predeclared claim | Supports H1 within this executor/object set; then test broader reuse and continual updating |

A positive pilot does not establish superiority to full skill-memory agents, arbitrary sequence discovery, transfer to new robots/objects, or general planner speedup. A negative result narrows the tested representation/regime rather than proving that no capability knowledge can transfer.

Still required: a validated M wrapper with stage-attributed outcomes, the planner rollout \(R\), a layout generator with stratification and role swap, the branching harness, versioned logs and splits, the two shared feature sets, and the geometric/rollout/reactive/Q/C evaluators. The immediate executable step is the development gate; no implementation or experimental result is claimed here.
