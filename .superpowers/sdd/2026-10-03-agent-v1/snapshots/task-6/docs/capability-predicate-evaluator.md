# Exact-geometry capability predicates: agreement with the planner and killer-set diagnosis

Executed 2026-09-25 on the logged states of the transfer screen (`outputs/pilot/transfer_v2`), no new simulation. Code: `pilot/cap_pilot/predicates.py` (evaluator), `pilot/scripts/predicate_agreement.py` (experiment), tests `pilot/tests/test_predicates.py`. Raw output: `outputs/pilot/transfer_v2/predicate_agreement.{md,json}`. This is step 1 of the framework discussion that followed the [pilot results](capability-transfer-pilot-results.md): before adding execution uncertainty, check that a "candidate × object × stage" table computed with the executor's own geometry reproduces the planner rollout R and attributes failures to the right objects.

## 1. What the evaluator computes

For a primitive call M(x, d) and a world state (real or edited), for every candidate grasp of the frozen candidate set: the executor's gripper collision meshes (hand, fingers, pads, fully open) are placed directly at the candidate pose at seven heights along the descent (pregrasp to grasp) and exact convex-hull distances (`mj_geomDistance`) are taken against every object's collision geoms and the table. Predicates per candidate: finger clearance and hand clearance per object, table clearance, target fit (penetration), reach margin (one plain IK solve per pose, joint-limit margin). Transport stage: destination reachability over the four placement yaws and release clearance with the object attached. Thresholds are the executor's own eps values (5 mm object, 1 mm finger–table, 0 target, 0.02 rad limit margin). Output: alive candidates, obstruction margin of the best candidate, and for every dead candidate its killer set with type {object, table, target, reach, container}. Interventions are evaluated by editing the state (relocate O to P, the same nominal edit the pilot validated) and re-running the evaluator; a state is "one-step" when a single object appears in every dead candidate's killer set, relocating it is itself feasible, and the target is feasible afterwards.

## 2. Agreement with the planner rollout and with execution

| Comparison | Result |
| --- | --- |
| Attempted calls (all pre-call states of the transfer screen) | 1661 |
| Agreement with R on the full verdict | 1659 / 1661 (0.9988); identical against the executed outcome, since R agreed with execution everywhere |
| False "feasible" verdicts (evaluator feasible, R fails) | 0 |
| False "infeasible" verdicts (evaluator infeasible, R feasible) | 2, both the same state (layout `standard-2026-023B`, k = 1): every cheese candidate is killed by the sauce can at a 2.9 mm gap against the 5 mm threshold, while R's IK-based descent passed |
| Grasp stage / transport stage (given both grasp ok) | 0.9988 / 1.000 |
| By call type | cheese→basket 0.998 (861), soup→P 1.000 (288), sauce→P 1.000 (336), soup→basket 1.000 (128), cheese→P 1.000 (48) |
| Nominal post-relocation states (edited, never executed) | 671 / 672 agree with R's nominal-state rollouts (the one disagreement is the same state) |
| Cost per evaluation | 28.7 ms mean (43 max), 15.7 M distance queries over the experiment; the planner rollout costs about 24 ms per call. The evaluator is not cheaper than the planner yet: seven descent heights × five gripper geoms × about 90 object geoms with only a crude prefilter. A proper broadphase and fewer heights should give 5 to 10×; the value demonstrated here is attribution, not speed. |

## 3. Killer sets on the 336 initial states (target = cheese to basket, standard and role-swapped)

| Quantity | Value |
| --- | --- |
| Situations | capable 190, boundary (obstruction margin < 1 cm) 46, one-step 94, multi-step or infeasible 6 |
| Alive candidates per state (0 / 1 / 2 / 3 / 4) | 100 / 47 / 47 / 125 / 17 |
| Killer types over dead candidates | object 495, reach 14 (candidates whose wrist angle is out of range: relocation cannot help, the type tag says so) |
| False alarms (direct succeeded but situation not capable/boundary) | 1 / 237 (the state above) |
| Helper prediction on the 99 executed direct failures | exact match of the predicted helper set with the observed helpful neighbour(s) in 99 / 99 (precision 1.0, recall 1.0): 93 one-step states with the right object, 6 states correctly diagnosed as not rescuable by one relocation (both neighbours in every killer set) |
| Boundary states | all 46 succeeded, margins down to 0.5 mm: in a deterministic, known-geometry executor the margin has no risk meaning; it acquires one only with execution or perception noise |

## 4. What this settles and what it does not

- Blocks 1–3 of the proposed framework (knowledge as a candidate × predicate × stage table, an evaluator that returns alive candidates, margins and killer sets, and interventions as edits of the table) reproduce the planner's verdicts and identify the right object to relocate in every case of this regime. The "which object" question is answered by the killer sets without any learning; the pilot's learned predictor C (Brier 0.023 on direct calls) is strictly dominated by the exact evaluator here.
- The evaluator is local and attributable but not global: it does not check the approach path from the home posture or arm-link collisions. In this scene that never mattered (no false "feasible" verdict in 1661 calls); in cluttered scenes the planner's path stages remain necessary after a candidate is resurrected.
- Two residual conservative verdicts come from a 2 mm difference at the threshold between the placed-mesh check and R's IK-posed descent; harmless, but a learned calibration of the threshold would remove it.
- Nothing here touches block 4 (the calibration layer). The next experiment must create execution uncertainty, re-run the same agreement measurement, and check whether execution-stage success becomes a monotone function of the obstruction margin with a width comparable to the injected noise.

## 5. Reproduce

```
cd pilot
PILOT_SLOW=1 ./run.sh pytest tests/test_predicates.py -q
./run.sh python scripts/predicate_agreement.py --out ../outputs/pilot/transfer_v2
```
