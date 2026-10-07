# First Validation: Transferable Capability Predictions and Intervention Effects

Status: **first validation proposal; hypothesis not yet tested**. The [long-term proposal](<ASPIRE Capability Aware Agent Research Idea_old.md>) defines the overall research objective. This document specifies one initial experiment toward that objective.

## 1. Relationship to the long-term objective

The long-term objective is an agent that continuously learns **what its available skills can achieve, with what cost and uncertainty, and how changes to the robot or environment affect downstream capability**, then uses and updates that knowledge in planning across scenes and tasks. Capability is relative to the executor and its operating budget. A useful intervention can improve reliability or cost even when direct execution is feasible.

The first experiment studies one instance: retrieving a target from clutter. A nearby object may obstruct the gripper, constrain extraction, or have no relevant effect. Moving it can create useful clearance, waste time, or introduce another failure. The agent should learn which of these situations it is facing from reusable geometric relationships.

The pilot asks whether the same learned capability relationship can evaluate current conditions and conditions expected after preparation, then guide an intervention in a new layout. The short action compositions are supplied; this isolates a first part of the broader capability-learning and planning objective.

## 2. What should be consolidated into a skill?

A useful skill has a parameterized structure:

> For target T and surrounding object B, relocate B to an available temporary region P before moving T when the current geometry predicts that this preparation improves the complete task outcome enough to justify its cost.

Here T, B, and P are roles, not fixed object identities or world coordinates. The stored knowledge should connect three things:

| Component | What needs geometric grounding |
| --- | --- |
| Applicability | Does B interfere with the approaches/extraction available to the fixed target-manipulation skill? Is direct manipulation still a good option? |
| Preparation | Can the robot relocate B, and does the proposed placement preserve the space needed afterward? |
| Expected effect | How much does that executed relocation improve target manipulation, accounting for preparation failures and added cost? |

“An obstacle is nearby” is insufficient. Even “move the blocker” is incomplete until the system can determine which object actually limits the available skill and whether removing it helps. A single blocked grasp direction does not make clearing necessary if another direct grasp works.

A candidate implementation can combine approximate geometric relations with a small model learned from execution outcomes. The learned part might be a predicate, a decision tree, or a success/cost estimate. Writing a broad instruction in natural language is not by itself evidence that its conditions have been learned or grounded.

## 3. The first core hypothesis

> **With the manipulation executor fixed, old interaction experience can teach a geometric capability relationship that transfers to unseen layouts: before execution, it predicts the reliability of direct manipulation and how a specific preparation will change the prospects of completing the task. Reusing this knowledge improves intervention choices over a competent fixed geometric baseline after preparation failures and costs are counted.**

This hypothesis requires evidence for both **capability prediction and intervention-effect prediction**. Showing that clearing sometimes helps, or that a classifier selects a good plan, is insufficient on its own. A universal capability map, new motor policy, and arbitrary sequence discovery are not required.

The first action set is deliberately small:

- `Direct(T, g)`: move the target to its goal.
- `Clear(O1, P); Direct(T, g)`.
- `Clear(O2, P); Direct(T, g)`.

There is at most one preparatory relocation. A supplied temporary region P controls placement search. The model learns **whether to clear and which object to clear**; learning where to create temporary space is deferred.

Use the same frozen Move primitive for target manipulation and clearing. Learn one capability predictor from its attempted calls, then query it for the initial state, the preparation itself, and a nominal state with the selected object relocated. Combine preparation reliability, predicted downstream capability, and complete cost to choose a plan. Actual post-preparation geometry is a diagnostic after execution, never an input to the initial choice. A whole-plan success/cost predictor is retained as a comparison rather than serving as the sole evidence for capability knowledge.

## 4. The discriminating experiment

Use a tabletop task with one target, two surrounding movable objects, and a clear destination. Compare all three plans from paired initial states during data collection. Physically execute each relocation in simulation and then manipulate the target from the resulting state.

Construct layouts that challenge a specific rule such as “move the nearest object”:

- A close neighbor leaves a useful direct approach open.
- A particular neighbor constrains the useful approaches; moving the other neighbor does not help.
- One approach is blocked, but the fixed direct executor can use another.
- One relocation is insufficient, or its own execution fails.

These are hypotheses about outcome patterns, not labels assigned from the layout generator. Keep unsuccessful and unnecessary preparations in the data.

Hold out entire parent layouts, including all their paired variations and perturbations. At test time the rule chooses from current geometry before seeing execution results. The same rule must apply as obstacle roles and spatial relationships change.

Measure held-out primitive capability predictions, ex-ante predictions of the change in full-plan success, and final success versus **total task cost**. Compare direct execution, a competent geometric rule, a whole-plan predictor, and the reused capability predictor. Exhaustive branch outcomes are evaluator-only evidence; the selector does not receive them. These measurements come from the same proposed paired rollouts without adding intervention types.

## 5. First scene and executor

Use the local **LIBERO / Franka tabletop assets**, starting from the task “pick up the cream cheese box and put it in the basket.” The source scene already contains alphabet soup and tomato sauce objects, which serve as the two possible obstacles. Clone it into controlled layouts; keep other objects away from the manipulated workspace and provide one temporary placement region.

A frozen tool-based Pick/Place wrapper is the preferred first executor: known geometry, fixed object-relative grasp candidates, IK, collision-aware motion planning, and physical execution. Validate it first. Include reasonable alternative direct grasps and transport motions so preparation is not useful only because the direct skill was deliberately weakened.

Known geometry is an explicit experimental condition in a separate research harness, not a claim to reproduce ASPIRE's perception protocol. SAM3/GraspNet variability and a full VLM agent are unnecessary for this first question.

Frozen RL skills remain valid executors in principle. ManiSkill-HAB is no longer the preferred first experiment because this question requires reliable arbitrary-object Pick/Place composition in one scene, while the previous audit established native skill evaluations rather than that intervention interface. Its sensor and policy-distribution dependence would also complicate the initial geometric interpretation. Keep the existing HAB work as reusable infrastructure, without carrying its base-repositioning study into this pilot.

## 6. What the result would mean

| Result | Interpretation |
| --- | --- |
| Direct manipulation already handles almost every layout | This task/executor offers little need for preparation; do not manufacture need by disabling useful direct behavior |
| Actual-state capability predictions work, but nominal-state predictions fail | The preparation-result approximation is inadequate for ex-ante intervention choice |
| Relocation helps, but the fixed geometric baseline captures the benefit | Explicit geometry is useful; extra learned experience is not yet justified |
| Capability and effect predictions transfer and improve the success/cost tradeoff over geometry | Supports the first hypothesis within this executor and layout family |
| A whole-plan predictor succeeds but the shared capability predictor fails | Supports learned plan selection; does not establish the proposed capability reuse |
| Improvements require editing a rule after seeing each test layout | Supports adaptation, not reuse without layout-specific repair |

A positive result now requires predictive evidence as well as decision value. It supports local reuse of capability knowledge across current and changed conditions, but does not establish superiority of a decomposition over whole-plan learning, continual improvement across tasks, or general planning efficiency. The sequence structure and nominal geometric edit are supplied; autonomous discovery of them is not demonstrated. The same primitive logs support the capability and full-plan comparisons.

## 7. Scope relative to ASPIRE and next steps

ASPIRE explicitly supports reusable repair patterns with applicability conditions. Its paper examples do not establish that it cannot learn a relocate-before-target strategy. The research motivation should therefore be the **empirical value of learned geometric applicability and effects**, not an assumed inability of ASPIRE. [ASPIRE, Sections 2.1–2.2](https://arxiv.org/html/2607.00272v1#S2.S2).

The first pilot tests neither superiority to full ASPIRE nor the novelty of obstacle relocation as a planning operation. Whether capability and intervention knowledge transfers better than comparably informed skill memory remains a comparative hypothesis: procedures can also express general geometric conditions. A direct comparison of experience representations can follow if the basic transfer signal exists.

For now, defer base repositioning, wall/corner studies, multi-obstacle clearing sequences, temporary-placement search, new object categories, perception learning, full cuTAMP integration, and autonomous library growth. Retain the fixed executor, paired interventions, geometry-based comparison, layout holdout, and full execution cost.

The [focused pilot protocol](docs/capability-transfer-pilot.md) specifies the local assets, controls, provisional sample budget, and continuation criteria.
