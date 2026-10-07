# Continual Learning of Task Planning and Manipulation Skills for an Embodied Agent

## Background

Completing complex robotic tasks requires both task planning and action execution. Task planning determines how to decompose a goal, order actions, and satisfy dependencies between subtasks. Action execution carries out concrete operations such as grasping, moving objects, and using tools.

Existing work provides complementary foundations. [TiPToP](https://arxiv.org/abs/2603.09971) combines foundation models with task and motion planning to support geometrically feasible, multi-step manipulation. [ASPIRE](https://arxiv.org/abs/2607.00272) accumulates reusable skill knowledge through code generation, execution feedback, and iterative repair. [SkillWrapper](https://arxiv.org/abs/2511.18203) learns symbolic predicates, action preconditions, and effects, providing models that enable explicit planning. These approaches offer useful building blocks for embodied agents that continuously accumulate experience.

## Motivation

We aim to develop a robot whose capabilities improve through experience at both the **manipulation skill level** and the **task planning level**. In addition to learning how to execute individual actions, the robot should accumulate experience about how to organize actions to achieve a goal. This includes recognizing when to prepare tools or modify the environment, coordinating interacting subgoals, preserving space and resources for later operations, and revising a plan after failure.

For example, a robot may move an obstructing object to a temporary location, only to discover that this location blocks the subsequent extraction of the target object. The reusable lesson extends beyond selecting a different location in that episode: **temporary actions should be chosen with the feasibility of subsequent subtasks in mind**. Such planning experience should be retrieved, adapted, and validated when the robot encounters new objects, layouts, and task combinations.

Learning action models enables a planner to generate plans, but does not automatically establish a mechanism for continually accumulating these reusable planning methods. Likewise, achieving the final goal alone does not establish that execution was acceptable. Failed intermediate actions, unintended collisions, and other side effects should inform both execution monitoring and experience updates.

This research focuses on **continual learning within a fixed robot embodiment**. Planning experience and manipulation skills are conditioned on that robot's geometry, payload limits, and control capabilities. Generalization is studied across tasks and scenes for the same robot; direct transfer of planning strategies or executable skills to other embodiments is not assumed. Environmental knowledge and memory may be reusable across robots, subject to their validity and grounding in the receiving system.

## Research Problem

> How can an LLM-driven embodied agent enable a robot with a fixed embodiment to extract, validate, and reuse task planning experience from ongoing planning and execution, while jointly developing the manipulation skills needed to realize its plans?

This question involves three interconnected challenges:

1. **Representation and accumulation of planning experience.** How can the agent learn reusable, context-dependent task decomposition methods, subgoal dependencies, action ordering strategies, and recovery procedures from successful and failed episodes, so that these experiences guide planning for new tasks?

2. **Joint development of planning and manipulation skills.** How can planning identify capability gaps and drive skill generation or refinement? Conversely, how can skill execution outcomes improve planning methods and clarify the conditions under which they apply?

3. **Validation and reliable reuse of experience.** How can closed-loop observation verify intermediate outcomes, detect failures and unintended side effects, and determine which experiences should be retained, revised, or discarded?

The central empirical question is whether, as experience accumulates, the same robot can solve previously unseen task combinations more effectively, reduce unproductive planning and execution attempts, and improve task success while satisfying constraints throughout execution.
