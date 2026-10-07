# Lifelong Capability-Aware Planning for Embodied Robot Agents

> **让机器人通过持续交互，既学习自身能力的边界，也学习如何主动改变条件来克服这些边界。**

This document defines the long-term research objective. The [first validation proposal](<ASPIRE Capability Aware Agent Research Idea.md>) tests one part of it; it does not replace the overall direction.

## 1. Background

Embodied agents can compose perception, navigation, grasping, inverse kinematics (IK), motion planning, and execution tools. ASPIRE demonstrates learning reusable repair knowledge through interaction, trace analysis, and validated program changes; its skill library includes applicability conditions. [ASPIRE, Sections 2.1–2.2](https://arxiv.org/html/2607.00272v1#S2.S2).

The question motivating this proposal is:

> What should a robot learn from experience so that it understands both the limits of its available skills and how to change the conditions that impose those limits?

For example, moving to another side of a table may enable a grasp in one layout, be unnecessary in another, and be ineffective when a wall blocks that approach. Similarly, a nearby object may obstruct grasping or leave a useful approach completely open. Reusing experience requires relating the current geometry to the robot's skills and to the consequences of possible interventions.

The research target is persistent, reusable **capability knowledge and knowledge about changing capability conditions**. Whether that knowledge improves planning beyond existing geometric methods and conditional skill memory is an empirical question.

## 2. Motivation and Scope

### 2.1 A stable primitive library leaves substantial room for learning

Within one robot embodiment, primitives such as Pick, Place, Navigate, Push, and Open may remain largely fixed while the agent learns when, how, and in what order to use them. Initial experiments freeze their implementations to isolate learning about their capabilities and effects.

This separates improvement in decision making from improvement in motor control. If a primitive later changes, its version must be recorded and previous capability estimates revalidated; outcomes from different executors do not automatically describe the same boundary.

### 2.2 Capability depends on robot–environment relations

Relevant conditions include robot configuration, target and support geometry, grasp parameters, obstacles, approach clearance, and the available execution budget. Geometry matters through its relationship to the particular robot and executor.

A target can be within arm reach but difficult to grasp because the gripper cannot approach it. A different grasp may suffice; alternatively, moving an obstacle or the base may help. Scene labels such as “large table” cannot substitute for these relationships.

Transfer across scenes and tasks is a hypothesis: similar operational relationships may support reuse, but a new object, contact condition, or observation regime can introduce a new limitation.

### 2.3 Preparation changes the conditions of subsequent actions

Useful interventions include relocating the base, changing arm posture, moving an obstacle, and reorienting an object. Selecting another grasp is a parameter choice; moving something physically changes the state. The planner should consider both.

An action's role depends on the goal. The same Pick/Place primitive can finish a task or clear space for another action. Learning a preparatory skill therefore need not require a new low-level controller.

Changing conditions can make an existing skill usable without changing the robot's hardware or underlying policy. An intervention can also obstruct another future action, so its value depends on downstream effects and total cost.

## 3. Core Research Goal

> **Enable a robot, through continual interaction, to learn the boundaries of its own capabilities and how to proactively change conditions to overcome those boundaries.**

The agent should accumulate two connected forms of knowledge. Capability estimates guide which interventions to consider; intervention outcomes reveal where capability estimates were incomplete and how the relevant conditions can be changed.

### 3.1 Capability Boundary Knowledge

For a parameterized skill, one possible model is

\[
C_\theta(s,a,\phi;\nu,B)
=
(\hat p_{\mathrm{succ}},\hat c,u).
\]

Here \(s\) represents the robot state and relevant scene estimate, \(a\) is the skill, \(\phi\) its parameters, \(\nu\) the executor version, and \(B\) its operating budget. The outputs estimate success, cost, and uncertainty.

The boundary is operational: under what conditions does this executor reliably meet its declared success criterion? It is not the robot's complete mathematical reachable set. A policy failure or planner timeout does not prove physical impossibility, and insufficient evidence should be distinguishable from predicted failure.

This knowledge may be represented by geometric predicates, relational constraints, learned predictors, or combinations of these. A single global neural model or calibrated probability output is not mandatory. Fast prediction is useful when it reduces expensive verification without sacrificing task outcomes.

### 3.2 Knowledge of How to Change Capability Conditions

For a candidate intervention \(k(\psi)\), the agent should estimate:

- whether the intervention itself can be executed;
- which downstream skill parameters become more or less promising afterward;
- the success, cost, and uncertainty of the complete plan, including preparation failures.

This knowledge connects **current conditions → intervention → changed conditions → downstream capability**. Rigid coordinate changes or known geometry can be computed analytically; learning an entire world transition model is not a prerequisite.

For example, a reusable clearing skill binds a target T, an obstructing object O, and a temporary placement region P. Its conditions concern whether O limits useful approaches to T, whether moving O is executable, and whether placing it at P preserves space for the target operation. Its applicability follows those relationships rather than an object name or fixed coordinate.

“Proactive” means that the agent can prepare before a failed attempt, using predicted limitations. Preparation may also be worthwhile when direct execution is possible but unreliable or costly. The desired behavior is selective intervention, including a decision to act directly when preparation adds little value.

## 4. Desired Agent Behavior

For a manipulation goal, the agent should:

1. **Observe and query capability.** Estimate current success conditions, available parameters, cost, and uncertainty.
2. **Consider direct execution and preparation.** Include alternative skill parameters and relevant changes to the robot or environment.
3. **Predict consequences.** Evaluate preparation feasibility, its effect on subsequent actions, and the full plan's cost and uncertainty.
4. **Verify and execute.** Use appropriate geometric checks and physical execution; observe the resulting state and revise the plan when predictions disagree with evidence.
5. **Update both kinds of knowledge.** Learn from successes, failures, unnecessary preparations, and interventions that create new obstacles.

A high-confidence direct action need not trigger exhaustive intervention search. Uncertainty may instead justify additional verification or an informative interaction within the available budget. Learning should improve both decisions and the agent's ability to recognize when its evidence is insufficient.

## 5. Relationship to Skill Accumulation

A conditional procedure can itself express general geometric knowledge. This proposal does not equate skill memory with specific, unconditional replay, nor claim that ASPIRE cannot learn environment-changing strategies.

The intended distinction is the **knowledge that experience makes available for planning**: current skill capability, relevant environmental conditions, and the effects of candidate interventions. That knowledge could be expressed in rules, code, a learned model, or a hybrid representation.

The central comparison is whether accumulated experience improves these judgments and supports reuse in new situations beyond fixed geometric checks and comparably informed procedural memory. General wording alone does not establish generality; successful code alone does not establish that its applicability and effects transfer.

## 6. Possible Problem Definition

### 6.1 Setting

Consider one robot with primitive library \(\mathcal A=\{a_1,\ldots,a_m\}\), a state estimate \(s\), and goal \(g\). Primitive implementations and budgets are fixed within each experiment.

A plan may execute the target operation directly or use preparatory actions. The planner can update its choices as execution reveals new state information. Different task goals can assign different roles to the same primitive.

### 6.2 Learning from Interaction

A basic execution record is

\[
(s,a,\phi,s',y,c,\nu,B),
\]

with pre/post conditions, outcome, cost, and executor/budget metadata. For preparation followed by a target action, retain the intermediate outcome and geometry as well as complete-task success.

If preparation fails and the target action is never attempted, the latter has no observed outcome; it is not a demonstrated target-skill failure. The complete failed plan still contributes to estimates of intervention value.

Learn capability conditions and intervention effects from these records. Where possible, compare paired interventions from equivalent initial conditions to test whether the preparation changes downstream outcomes. A single successful repair does not identify its cause or establish transfer.

Continual learning should incorporate counterexamples, revise overly broad conditions, and retain useful earlier knowledge. The agent may seek informative interactions near uncertain boundaries; their acquisition cost is part of the research evaluation.

### 6.3 Capability-Aware Planning

One formulation chooses a plan \(\pi\), including the direct option, to minimize expected total cost:

\[
\pi^*=\arg\min_{\pi\in\Pi(s,g)}
\mathbb E[c_{\mathrm{exec}}(\pi)+\lambda c_{\mathrm{plan}}(\pi)]
\]

subject to

\[
P(Y_g=1\mid s,\pi,\nu,B)\geq\tau
\]

and the task's state/action constraints. \(Y_g\) denotes complete-task success, including preparation; all failed attempts contribute to cost.

In practice these quantities are estimated, and verification remains necessary. The constraint is a planning objective, not a guarantee supplied by the learned model. If no candidate is supported within the budget, the agent should distinguish uncertainty or search exhaustion from evidence of physical infeasibility.

This formulation permits beneficial preparation before failure and compares whole plans, rather than accepting an intervention solely because the final target pose appears feasible.

## 7. Key Research Questions

### RQ1 — How should capability and its conditions be represented?

Which robot–target–support–obstacle relations predict skill outcomes, costs, and uncertainty across layouts? Can the representation expose useful parameter regions without relying on scene identity or a single memorized configuration?

### RQ2 — How can interaction efficiently improve boundary knowledge?

Which executions or checks are informative near uncertain boundaries? How should the agent combine successful, failed, and ambiguous outcomes without treating unfamiliar situations as impossible?

### RQ3 — How can intervention knowledge be reused in planning?

Can the same downstream capability knowledge help evaluate different preparations, parameters, or goals? What advantage does this offer over learning a separate value for each complete action sequence? The representation must capture harmful as well as enabling effects.

### RQ4 — How should predictions interact with geometric verification?

Can learned knowledge prioritize useful candidates while actual planning and execution preserve task reliability? Savings in planner calls and time, including preprocessing costs, must be measured; they do not follow automatically from adding a predictor.

### RQ5 — Does accumulated knowledge support continual improvement and transfer?

Does new experience improve held-out decisions across layouts and tasks while retaining earlier competence? Separate reuse without test-specific updates from adaptation using new interaction, and account for that interaction's cost.

## 8. Working Hypothesis

> **For a fixed robot with largely stable primitive skills, continual interaction can improve both knowledge of capability boundaries and knowledge of how interventions change the conditions of subsequent actions. Reusing this knowledge can make planning more reliable and economical across new situations.**

This is a research hypothesis, not an established advantage over skill accumulation. Its stronger form requires evidence that capability/effect knowledge supports choices beyond previously scored complete plans, and that sequential experience improves future decisions without unacceptable loss of earlier knowledge.

The desired long-term behavior is:

> “I can estimate what my skills can achieve here, identify which conditions limit them, choose a useful change when needed, and revise that knowledge from what actually happens.”

Identifying why an action fails requires supporting geometric or execution evidence; an outcome predictor alone does not establish a causal explanation. Likewise, adding more records or more rules does not by itself demonstrate lifelong improvement.

## 9. Research Direction and First Validation

### 9.1 A possible system

Three components organize the work:

- **Primitive execution library:** versioned perception, manipulation, navigation, and planning tools.
- **Persistent capability and intervention knowledge:** conditions, parameter regions, effects, costs, and uncertainty learned from experience.
- **Capability-aware planner and learning loop:** query that knowledge, propose and verify actions, execute them, and update the knowledge using observed consequences.

The representation remains open. The requirement is that acquired knowledge supports both recognizing current limits and actively changing the conditions that create them.

### 9.2 The first validation is a limited test of this objective

The [first validation proposal](<ASPIRE Capability Aware Agent Research Idea.md>) and [pilot protocol](docs/capability-transfer-pilot.md) test whether old outcomes teach a geometric capability relationship that predicts a fixed manipulation skill's reliability under current and proposed changed conditions in new layouts, and supports useful preparation choices.

A positive result requires capability/effect predictions as well as good choices among the three supplied plans. A whole-plan scorer provides a comparison; good selection alone is insufficient evidence of capability reuse. The pilot still does not establish decomposition superiority, autonomous skill discovery, or continual improvement across tasks. Pre/post geometry and intermediate outcomes connect the initial test to the broader learning objective.

After establishing that signal, the broader question is whether the acquired knowledge supports new intervention choices and ongoing improvement without relearning every complete plan. The pilot reduces risk for the long-term objective; its restricted action set does not define the final scope.
