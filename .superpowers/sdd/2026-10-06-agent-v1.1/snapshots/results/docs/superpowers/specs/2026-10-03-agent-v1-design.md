# Capability-aware agent v1: design

Date 2026-10-03. Status: draft for the user's review (brainstorming closed the same day; the implementation plan follows approval).
Process: brainstorming -> this spec -> plan -> execute, as for sub-projects A to D. Companion documents: `docs/aspire-architecture-notes.md` (what the
agent integrates with), `docs/agent-design-references.md` (RSI agents and embodied harnesses), `docs/capability-identity-cues.md` (the three checks that
fixed the doubt machinery), `docs/capability-observe-results.md` (viewpoint changes), `docs/capability-grounding-results.md` (Molmo pointing), `docs/capability-amodal-results.md`
and `docs/capability-amodal-transfer-results.md` (contact-learned geometry; Section 9.1 holds the queued vision-before-touch validation).

## 0. Intent, scope and constraints

**What it is.** An agent that executes language-goal pick-and-place steps in the LIBERO-PRO living-room scenes, keeps an explicit belief over what it
perceives, knows which of its perception and action routines are reliable under which agent-visible conditions (its *capabilities*), chooses between
acting, verifying, changing viewpoint and asking the task giver by expected value, and updates its capabilities from its own verified outcomes. The
measured components of the pilot are its parts; this document composes them.

**Scope rule (decided 2026-10-03).** The skeleton of the full task agent is built: a planner interface, a capability table, an explicit belief, a
persistence layer, a human interface. Only the perception-doubt loop is implemented and evaluated in v1. Every skeleton piece must have a v1 consumer;
a piece without one ships as an interface with an interface test and nothing behind it. The LLM task planner, program synthesis, new skills and new
objects are the next versions (Section 10).

**Why now.** The pilot answered the three questions the loop needs: when to doubt (cross-camera disagreement X3 and duplicate claims D catch 97 to 100 %
of wrong estimates, model confidence catches nothing), what to do about a doubt (a marked question settles confusions between different objects at 0.84
to 1.00 precision in 1.2 s; a viewpoint change settles same-looking objects at 0.72 to 0.77; neither settles a word-level confusion, which only the task
giver can), and whether capability planning matters (viewpoints are unavailable 10 to 26 % of the time, a top-down camera is blind to cans, every
routine has a measured cost). What remains can only be measured in the closed loop, that is, in the agent.

**Binding constraints (the user's, unchanged).** No object-specific fixes taken from the truth; corrections come from interaction; the truth is used for
evaluation only and never enters an agent-visible record; SAM3 masks, not truth masks; the contact signal (per-finger first contact during a slow
closing) is an accepted idealisation and v1 keeps it as the geometry corrector's signal until the vision-before-touch validation replaces it; zero error is
not required; sub-projects follow brainstorming -> spec -> plan -> execute.

**One knowledge store, two kinds of knowledge.** Knowledge about the agent itself (capabilities) is updated only from agent-visible, verified outcomes.
Knowledge about this home (which physical thing a name denotes, which names denote different things) is updated only from the task giver's answers and
from interaction. The second kind is object-specific by nature and is allowed because it comes from asking, not from the truth.

## 1. Architecture

| Layer | Content | Tools (existing / new / reserve) |
|---|---|---|
| Task and environment | LIBERO-PRO living-room scenes 1 and 2 (MuJoCo via the robosuite fork), the pilot's layouts and seeds, the goal as a symbolic step (pick target, place in basket; the pilot's two-step `prep_o2` plan that first moves an obstructing neighbour is kept) | `Scene`, `Harness`, `layouts` (existing) |
| Perception routines | Hybrid grounding (SAM3 text instances selected by Molmo's 2x point), single-view pose estimation, marked verification, yes/no verification, text-only language priors, posed wrist-camera views | SAM3 :8114, Molmo2 :8122, `PoseEstimator`, `HybridGrounder`, `PosedWristCapture`, `VirtualCamera` (existing); marked questions moved from the spike script into a module (new) |
| Belief | Per object: candidates with witnesses, status, shape bin, corrected pose, binding; per environment: bindings and distinctness facts | new |
| Capability model | (routine, condition key) -> Beta counts (cost per routine; the verifier enters as the update's weight); availability by IK and collision checks; priors from the pilot; `predict`, `best_observation` | `BinnedTable` extended, `Kin`, `KinematicWorld` (existing) |
| Decision | `choose_next(belief, goal, table, budget) -> Action`: expected value over verify / observe / ask / act, with budgets | new; the LLM planner is the version-2 replacement behind the same interface |
| Execution | Grasp, place, move primitives returning result objects (failure stage, contact, gripper width, lifted), RRT planning around obstacles | `Primitive` M-v4, `Planner`, `KinematicWorld` (existing) |
| Verification | Physical checks, witness agreement, close-camera yes/no -> success / failure / ambiguous; blind to the decision's rationale | existing checks plus a verdict module (new) |
| Persistence | Capability table, corrector tables, bindings and distinctness facts, failure case library; versioned by module hashes | `AmodalCorrector` (existing), store (new) |
| Human interface | A clarification question with a marked image; in simulation an oracle task giver answers from the layout's intent (Section 8) | new |
| Offline evaluation and acceptance | Truth-based landings and success, noise floor from repeated runs, acceptance of policy or table changes above the noise floor, audit against downstream success | existing analysis scripts extended |

Reserve, not in v1: GraspNet, cuRobo, ASPIRE's program generation, an LLM planner, learned shape completion, the SAM3 video tracker, a stronger VLM that
looks at the image for hard cases.

## 2. Components and data model

Modules live under `pilot/cap_pilot/agent/`, one responsibility each, in the pilot's style (pure logic separated from scene access, field-name truth
guard on every agent-visible record, pinned module hashes in run metadata).

| Module | Responsibility |
|---|---|
| `belief.py` | `SceneBelief`, `ObjectBelief`, `Candidate`, `Witness`; candidate deduplication (3 cm); the status rule; the extent checks |
| `capability.py` | `CapabilityTable`: entries, `predict`, `update`, priors, versioning; availability is reported by the routines (IK and collision checks) and reaches the policy through its options (aligned at execution 2026-10-03) |
| `routines.py` | the routine interface and the v1 routines (Section 3) |
| `decide.py` | `choose_next`; the fixed-order baseline policy for the ablation |
| `verify.py` | `Verdict` from evidence; reliability weights |
| `persist.py` | store layout, load / save, truth guard, version stamps |
| `knowledge.py` | bindings, distinctness facts, confirmed-extent statistics per environment |
| `loop.py` | the one-step loop; per-step agent record and evaluation sidecar |
| `oracle_user.py` | the simulated task giver |

Data structures (all agent-visible unless marked eval):

- `Candidate{id, center[x,y,z], extent[hx, hy, hz] (the horizontal sides, largest first, then the vertical side; aligned at execution 2026-10-03 with the pre-flight ruling E1), yaw, hd, shape_bin, camera, flags: {ratio, clusters, depth_gap, gripper, environment}, image_id}` (image_id: the image whose estimate created the candidate, None when not known; act's home-only rule reads it, R-44; aligned after the runs, 2026-10-06); the votes (`image_id -> candidate id`) and witnesses (`image_id -> Witness`) live on the ObjectBelief and a candidate's support is derived from them.
- `Witness{image_id, routine, camera, elevation_deg}` (camera = the home camera or the view name; aligned at execution 2026-10-03 with the plan's data model). Two witnesses are **independent** when their `image_id` differs (different camera or view). **Each image holds one vote**: the most informed routine applied to that image casts it. VerifyMarked's answer on an image re-casts that image's vote (it sees the candidates; the grounding did not); a 'none' or unparsed answer leaves the grounding's vote in place. (Aligned after the runs, 2026-10-06: with one live candidate the check asks the yes/no form of 3.4 instead; a 'yes' casts the image's vote for that candidate and a 'no' withdraws the image's vote from it. The agent camera's 'yes' votes too, although that camera's yes/no carries weight 0 in verdicts (Section 5); unchanged in v1.) A second routine on the same image therefore never adds a supporter, it can only move one; the identity-cues spike showed that a single image re-asked reproduces its own error, and that agreement across two images does not.
- `ObjectBelief{name, prompt, candidates, status in {confirmed, contested, unverified, absent}, pose, shape_bin, binding}`.
- **Status rule.** Sort candidates by support (number of independent witnesses within 3 cm). `confirmed` when the leader has at least two independent supporters and the runner-up has none; `unverified` when the leader has one supporter and nothing else exists; `contested` otherwise (2 vs 1, 2 vs 2, 2 vs 4 are all contested: the stage-1 adoption rule stopped at the first agreeing view and adopted the ketchup with two supporters against the can's four); `absent` when no camera produced a mask.
- `SceneBelief{objects: name -> ObjectBelief, environment_id, step}`.
- `CapabilityEntry{key = routine|condition_key, alpha, beta, n, updated}` (Section 5); the cost is per routine and the version per table; the verifier enters as the update's weight and is not stored per entry (aligned at execution 2026-10-03). The table file stores the entries as a list of records so that it passes the truth guard like every other agent-visible file.
- `Evidence{kind in {physical, agreement, vlm_yesno_wrist | vlm_yesno_agent, human}, payload, reliability}`; `Verdict{outcome in {success, failure, ambiguous}, evidence: [Evidence], weight, reason, identity_weight}` (weight = the outcome's own reliability; identity_weight = the strongest witness that the acted object is the named one: human yes 1.0, agreement confirmed 0.8, wrist yes 0.5, else 0; aligned at execution 2026-10-03).
- `Action{routine, target, params}`; `StepRecord` (agent-visible) and `StepEval` (truth: landings of every candidate, true success, which candidate was right, oracle-visible facts used) written to separate files with the pilot's field-name guard.

Condition keys use agent-visible quantities only (the pilot's lesson: object identity and model scores are not conditions):

| Routine | Condition key |
|---|---|
| GroundHome | `(status, name_class {plain, confusable_unbound, bound})` |
| VerifyMarked | `(n_cands bin, all_visible_in_both_cams)` |
| ObserveView | `(tier {S, C}, available)` (elevation logged, not a key in v1) |
| AskUser | none |
| Act (grasp / place) | `(shape_bin, clearance bin)`, the bin computed from the belief (amended below) |
| Verify (yes/no) | `(camera class {agent, wrist})` |

(Amended at pre-flight, 2026-10-03: the Act key's clearance is computed from the belief, not read from the layout: the smallest gap between the target's leader and another object's leader, centre distance minus half the sum of their largest horizontal sides, binned at 0 / 0.02 / 0.06 m as the pilot's layout bands (blocked, tight, near, free; none without another leader); the layout's designed band stays in the evaluation sidecar.)

## 3. Routines

Interface: `condition(belief, target) -> condition_key`, `available(scene, belief, target) -> bool`, `cost_s(belief, target) -> float`,
`run(scene, belief, target) -> Evidence | Witness list`. Routines never see the truth; the loop passes them frames, the belief and the store.

1. **GroundHome.** Both home cameras, hybrid grounding per task-relevant object (target and neighbours): the chosen single-view estimate and the text-top
   estimate per camera become candidates (3 cm deduplication, as `observe_measure.candidates`). Each candidate carries its image's witness. The pilot's
   merged estimate is no longer used as a position: the pose handed to the executor is estimated from the union of the clouds of the images that support the
   leader (the pilot's multi-view merge restricted to agreeing witnesses, which removes the between-objects merge artefact of stage 1). Geometry: the `GeometryEstimator` interface
   (`estimate(cloud, shape_bin, camera) -> pose`), v1 = OBB centre plus the contact-learned k table (`AmodalCorrector`, online as in regime O); the
   vision-before-touch arms of the queued validation replace it behind the same interface.
2. **Extent checks** (run on every single-view candidate; a hit marks the object `contested`, nothing is discarded):
   (a) ratio: the same candidate's largest extent differs by a factor above 2 between the two cameras; (b) structure: the mask's cloud splits into two
   DBSCAN clusters (5 mm) each holding at least 30 % of the points, or shows a depth discontinuity above 3 cm inside the mask; (c) capability: for a grasp
   target the smallest horizontal extent exceeds the gripper opening (0.08 m); (d) environment: the largest extent exceeds twice the 90th percentile of
   confirmed objects' extents in that shape bin in this environment (initial value for these scenes 0.20 m, labelled as such; Section 7).
3. **Doubt signals.** X3 (the two cameras' chosen single-view centres more than 3 cm apart), D (two prompts whose leading candidates lie within 3 cm; with
   a distinctness fact for the pair, D alone makes both contested), the extent checks. W (Molmo's point outside the top text instance) is logged, not used:
   stage 1 measured its false-alarm rate at 0.43 to 0.48. (Amended at execution, 2026-10-03: D marks both objects contested whether or not a distinctness fact exists for the pair, because the stage-1 evidence for D did not depend on such a fact; the flag is recomputed, set and cleared, whenever votes change (after GroundHome, VerifyMarked and ObserveView), so a resolved duplicate claim can confirm; the distinctness fact is stored with the clarification and read by the proactive clarification's budget.) Two language priors from Molmo text-only on the task vocabulary, cached per vocabulary:
   *confusable pairs* (these scenes: ketchup ~ tomato sauce, butter ~ cream cheese box, milk ~ orange juice) drive the proactive clarification of
   Section 4; *expected shape class per name* (can, bottle, box, carton, flat box) is logged against the candidate's shape bin and not acted on in v1.
4. **VerifyMarked.** Candidates of the target projected into both home images (agent-computable; a candidate is *visible* when it projects inside the
   image and the rendered depth there is not more than 3 cm nearer than the candidate, the spike's rule; aligned at execution 2026-10-03), lettered white discs (radius 15 px on the 2x render, letters shuffled), the *vocab* question
   form ("The objects on the table are grocery items from this list: ... Which marked object is the {prompt}? Answer with the letter only, or 'none'").
   Both cameras answer; each answer re-casts its image's vote for the picked candidate (Section 2). The status rule then decides; the routine does not adopt by
   itself (two images agreeing after VerifyMarked is exactly the spike's 'agree' rule, 0.84 to 1.00 precision on different-object candidates). Molmo's 'none' carries no information (0 of 95 abstentions when the right body was unmarked) and is treated as no answer.
   (Aligned after the runs, 2026-10-06: with one live candidate the check asks the yes/no form ("Is the marked object the {prompt}?") in each home camera that shows the
   candidate, its vote as in Section 2; a camera that cannot ask (fewer than two visible marks for the vocab form, the candidate hidden for the yes/no form)
   is skipped. Amended after the runs, 2026-10-06: a check in which no camera could ask is unavailable: no cost, no resolution action, no table update, and it is not
   offered again on the same images; in the runs it was charged, spent a resolution action and was booked as a VerifyMarked.resolves failure.)
5. **ObserveView.** The stage-1 view family (candidate-aware A-S, A-S2, A-C, A-C2, then S180, S90, S-90, S0, C180, C0, Ctop; pose-twin rule), availability
   by IK over rolls plus `KinematicWorld` against the planning state built from the current leading candidates (contested neighbours contribute all their
   candidates as obstacles), the real wrist camera posed at the IK configuration. The view's hybrid single-view estimate is a witness (one view = one image).
   Views are taken one at a time; after each the status rule runs and `choose_next` decides again.
6. **AskUser.** One question to the task giver with a marked image: "Is the object marked {letter} the {prompt}?" (one letter per question; several
   candidates = several letters in one image, answered letter by letter). Preconditions: a home camera shows at least one candidate; the routine picks the
   camera showing the most, and the policy does not offer the question when no candidate is visible (a view comes first). Cost 30 s equivalent (a design parameter, Section 9.5). The answer
   becomes a human witness (reliability 1.0) and writes a binding and a distinctness fact (Section 7). (Amended at pre-flight, 2026-10-03: the in-loop question uses
   the "which letter is the {prompt}" form of Section 8, one 30 s question per target instead of one per letter; a letter answer writes a binding for the name (the chosen
   candidate's shape bin; the answer adds no exclusion) and no distinctness fact, which only the proactive clarification of a pair, asking about both names, writes.)
7. **Act.** `Primitive` M-v4 grasp and place with the pilot's planner, obstacles = the leading candidates of confirmed objects plus every candidate of
   contested objects. Returns the result object with the seven-stage failure log, contact observation and gripper width.
8. **Verify.** Evidence after an action: physical (closed on nothing, held after lift, placed in the basket by the agent's own `PredicateEvaluator`),
   agreement (the status rule's state), vlm_yesno from the wrist camera on the object in view ("Is the marked object the {prompt}?"). The verdict module is
   blind to the decision's rationale: it receives the evidence list and the routine's postcondition only. `ambiguous` is a legal verdict and buys one more
   observation (Section 4). (Aligned after the runs, 2026-10-06: in v1 the wrist yes/no is asked before the act, on the leader marked in the wrist camera's latest capture (the home image unless a drop re-perceived),
   because the executor runs the whole pick-and-place as one call (4.5); placed is judged by the executor's stage checks (the release stage), which stand in
   for the robot's own outcome sensing (Section 11), not by a PredicateEvaluator; an `ambiguous` verdict buys no further observation in v1: the 4.5
   amendment moved it to version 2, so it goes to the case library, fails the step and updates nothing.)

## 4. Decision policy (`choose_next`)

Order of business for a step with target T:

1. **Proactive clarification (once per environment).** For each confusable pair in the task vocabulary without a stored binding for this environment:
   run GroundHome for both names, mark all their candidates in the home agent image (or the camera where all are visible) and ask the task giver which letter is each name.
   Store bindings and the distinctness fact. Budget: one question per pair per environment, ever. This is the compensation for a known deficit of the
   grounding tool: the pilot showed that every witness the agent has agrees on the ketchup when asked for tomato sauce (scene 2: X3 fires on 40 % of these
   rows, the right body is among the candidates in 2 of 15), so no amount of looking detects it.
2. **Absent target** -> ObserveView once (the view that brings the expected region into frame) -> if still absent, AskUser("Is the {prompt} on the
   table?") -> if no, the step is infeasible and reported. (Aligned after the runs, 2026-10-06, R-41: if yes and the target is still not found, the step ends abstained, since the target exists,
   not infeasible. Amended after the runs, 2026-10-06: the search view is planned around the fallback centre of the pre-flight ruling E9 (the mean of the other objects'
   live candidates) whenever the target has no live candidate, also after a refutation within the step, and it is the first view of that plan not yet taken in
   the step; it books its cost and ObserveView.available, but it is no resolution action and books no ObserveView.resolves (Section 5). In the runs a search
   after a refutation took the first view of the plan made around the refuted leader.)
3. **Confirmed target** -> Act.
4. **Contested or unverified target.** For every applicable routine r (VerifyMarked once per image set, ObserveView over available views, AskUser within
   budget): `p_r` = the table's predicted probability that the target's status becomes confirmed-and-right after r under its condition key, the product of the routine's two entries `resolves` (the status becomes confirmed) and `right_given_resolved` (Section 5),
   `p_now` = the table's probability that the current leader is right given the status, `cost_r` in seconds. Score `(p_r - p_now) / cost_r`; take the
   largest positive score. Budget: two resolution actions per target; then AskUser if a question is allowed (confusable name, or any name when the
   leader's `p_now` is below 0.5; at most one in-loop question per target per episode), else Act on the leader with the verification threshold raised (the step counts as success only with a `success` verdict
   whose identity_weight is at least 0.9 — in v1 only a human 'yes' reaches it, so an ActRaised step is ambiguous unless the task giver confirms; aligned at execution 2026-10-03). The identity entries pending from the resolution routines are updated as successes at the verdict's identity_weight and as failures at the physical weight only when the gripper closed on nothing (the other physical failures say nothing about identity). Views are offered in family order among those not yet taken; a view found unavailable at its IK and collision check costs the check (0.5 s) and no resolution action, and the policy decides again (aligned at execution 2026-10-03). (Amended at pre-flight, 2026-10-03: the budgets count per target per episode; each plan branch of a state is one episode with its own
   budget, and the questions-per-state measure of Section 9 is the mean over episodes.) (Aligned after the runs, 2026-10-06, R-42 and R-43: a question that finds no
   candidate visible in a home camera is skipped: it costs nothing, counts no question, and no further question is offered in that step.)
5. **After Act.** Verify. `failure` -> the failure table of Section 6. `ambiguous` -> recorded in the case library, treated as failure for the step, no
   capability update. (Amended at planning, 2026-10-03: the executor runs grasp, lift, transport and release as one call, so the object is already in the
   basket when the verdict arrives and a further look at "the object in the gripper" is not available; the extra observation moves to version 2 with a
   staged executor.)
6. **Contested neighbours** are not resolved; all their candidates are obstacles (free, conservative). If planning fails because of a phantom candidate
   (the planner reports the blocking body), the neighbour is resolved with one VerifyMarked before the plan is retried. (Aligned at execution 2026-10-03: the
   executor plans on one pose per object and takes the first feasible grasp, so "every candidate is an obstacle" is implemented as: the grasp candidate chosen
   under the leaders must be the one chosen under every alternative hypothesis of the contested neighbours; a hypothesis that fails or chooses another grasp
   blocks, naming its neighbours.) (Amended after the runs, 2026-10-06: after the blocking neighbours' check the target's status is read again; a target that was
   confirmed and no longer is is not acted on, and the policy decides again. In the runs the act was retried on the status read before the check.)

The ablation's **fixed-order policy** is stage 1's: ObserveView in family order until the status rule confirms, then AskUser, then Act with the same raised verification threshold as the expected-value policy's fallback (ActRaised), so that the two policies differ in their order only (aligned at execution 2026-10-03). (Aligned after the runs, 2026-10-06: they differ in more than the order: the fixed order never runs VerifyMarked, takes views without the two-resolution budget (every view of the plan, within the step's cap of 16 actions) and asks without the question gate of 4.4 (a confusable name or p_now below 0.5); its absent-target and confirmed-target branches are the expected-value policy's.)

## 5. Capability model

`CapabilityTable[(routine, condition_key)] = {alpha, beta, n, updated}` (cost per routine, version per table; aligned at execution 2026-10-03); `predict` returns the posterior mean, the 10th
percentile and n. Priors are the pilot's numbers with pseudo-count n0 = 10 (alpha = p n0, beta = (1 - p) n0); costs are the measured medians.

| Routine, condition | prior p | source |
|---|---|---|
| GroundHome leader right, status confirmed | 0.94 | two views agree -> wrong 5 to 6 % (identity cues, stage 1) |
| GroundHome leader right, status contested or unverified | 0.30 | disagree -> wrong 61 to 78 % |
| GroundHome leader right, status confirmed and the name in a confusable pair without a binding | 0.60 | scene 1 tomato sauce 135 of 336 wrong although the cameras agree |
| VerifyMarked `resolves` (both images agree, vocab form) | 0.60 | agree-rule coverage 0.505 to 0.73 on different-object candidates |
| VerifyMarked `right_given_resolved`, n_cands = 2, both cameras see all | 0.90 | agreement precision 0.84 to 1.00 on different-object candidates |
| VerifyMarked, same for n_cands >= 3 | 0.80 | nowhere rows with 3 to 4 candidates |
| VerifyMarked, candidates not all visible in a camera | 0.60 | the 'visible' rule's precision 0.68 to 0.93 |
| ObserveView `resolves` (the view agrees with a candidate) | 0.86 | first-view share 0.855 / 0.864 |
| ObserveView `right_given_resolved`, S tier, non-semantic | 0.76 | adoption precision 0.768 / 0.745 |
| ObserveView `right_given_resolved`, C tier | 0.76 | same (tier not separated in stage 1) |
| ObserveView availability S / C | 0.88 / 0.99 | 0.895 / 0.863 and 0.98 to 1.00 |
| AskUser | 1.00 (visible) / 0.00 (occluded -> "cannot tell") | oracle by construction |
| Act grasp success given target right, every shape bin | 0.88 (the mean of the deterministic ceilings 0.84 / 0.92; the environment is not a condition key, so no per-scene prior) | the deterministic ceilings; per-bin entries fill from outcomes |
| Verify yes/no detects a wrong object, wrist / agent camera | 0.44 (scene 1) 0.77 (scene 2) -> 0.55 / 0.08 | check 3 |
| Costs (s) | GroundHome 2.0; VerifyMarked 1.2 (two cameras, vocab form); ObserveView 3.5 (move 3.0 + render and check 0.5); AskUser 30; Act as executed | measured |

(Amended at pre-flight, 2026-10-03: the name-class rows become the one row above for a confirmed status with a confusable name without binding, because a single-key name-class row ties with the status rows and was never chosen; the 'name bound' row (0.90) is dropped: a bound name uses the status rows and its binding acts as an exclusion; a contested or unverified leader is 0.30 whatever the name class. The Act prior is the single mean 0.88. The priors file holds no two rows of one routine with the same number of keys that can both match one condition.)

Update rule: after a verified outcome, `alpha += w * success`, `beta += w * (1 - success)`, `n += w`, with `w` the verdict's weight: physical evidence
1.0 (presence, geometry), human 1.0, agreement 0.8, wrist yes/no 0.5, agent-camera yes/no 0 (it says yes to 92 % of wrong objects). The Act entry is updated at the verdict's weight; the identity entries pending from the resolution routines at its identity_weight (Section 4.4). `ambiguous` never
updates. Availability is computed each time (IK and collision) and its rate per view is logged so the table's availability priors can be replaced by
counts. The table carries the version hash of the pinned modules (one per table; aligned at execution 2026-10-03); a table from another executor version is read-only: it predicts, is never updated and is not saved over. (Aligned after the runs, 2026-10-06: besides the verified outcomes, the routines' own outcomes are booked at weight 1.0 as they happen: VerifyMarked.resolves after each marked check, ObserveView.available after each view's IK and collision check, ObserveView.resolves after each available view; the update rule above did not declare them. Amended after the runs, 2026-10-06: a search view for an absent target books its cost and ObserveView.available only, since it is no resolution action and one vote cannot confirm, and a marked check in which no camera could ask books nothing; in the runs both were booked as .resolves failures, results document Section 7 item 20.)

## 6. Data flow and error handling

One step writes one `StepRecord` (agent-visible) and one `StepEval` (truth) line. Loop: perceive -> doubt -> decide -> execute -> verify -> update ->
predicate check; failure branches re-enter the loop with their evidence.

| Failure | Goes to | Evidence left |
|---|---|---|
| No mask in either camera | absent -> ObserveView -> AskUser -> infeasible | views searched |
| SAM3 or Molmo unreachable | stop the step, report (`PerceptionUnavailable`); never a silent fallback | infrastructure record |
| Budget exhausted, still contested | AskUser if allowed; else Act on the leader with the raised verification threshold | the contested flag travels with the outcome |
| Planning fails (collision / IK) | the executor's own candidate loop (three box offsets or four closing angles) is the retry; if an alternative candidate of a contested neighbour breaks the grasp plan, that neighbour is resolved with one VerifyMarked and the plan is retried once; then `unreachable`, step fails | availability record |
| Unexpected contact on approach | the executor reports the stage (`grasp_exec` with the target pushed or the fingers touching before closing); the step fails and the contact fields go to the case library (amended at planning: turning the contact point into a candidate needs the staged executor of version 2; aligned after the runs, 2026-10-06: the v1 case row holds the belief, the actions and the verdict, whose physical evidence carries the failure stage, closed on nothing and held after lift, and no contact fields) | contact log |
| Closed on nothing | the leader is refuted and removed; status recomputed; back to decide | refutation record |
| Dropped after lift | re-perceive from the wrist at close range, retry once (aligned after the runs, 2026-10-06: v1 captures both home cameras again (the wrist camera from where the failed call left the arm) and grounds the target once more; that wrist image is filed as non-home (R-38), so its cloud is not corrected and feeds no contact learning: it teaches the corrector nothing) | geometry outcome for the corrector and the table |
| Verdict ambiguous | one more observation; then case library, step failure, no table update (aligned after the runs, 2026-10-06: the extra observation moved to version 2 with the 4.5 amendment; v1 goes to the case library directly) | case-library entry |

Principles: infrastructure errors fail closed; perception doubt fails open (a doubt produces an action, never a crash); every branch leaves evidence in the
belief; the verifier never sees why the decision was made.

## 7. Persistence and world knowledge

Store: `outputs/agent/<run>/store/` with `capability.json`, `corrector.json` (the existing k tables and their contact counts), `knowledge_<environment_id>.json` (one file per environment),
`cases.jsonl`; every file stamped with the module version hash and the environment id. (Aligned after the runs, 2026-10-06: the runs used `outputs/pilot/agent_<scene>_<arm>/store/`, the ask-cost sweep `outputs/pilot/agent_<scene>_ask<cost>/store/`.)

Persisted across steps and states: the capability table; the corrector tables; per environment the bindings `{name -> {shape_bin, excludes: [names],
question_record, created}}`, the distinctness facts `{(a, b) -> different}`, and the confirmed-extent statistics per shape bin (the environment check's
threshold); the failure case library (belief, decision, evidence, verdict; eval fields in the sidecar). Bindings are applied as shape expectations and exclusions in grounding: a candidate whose shape bin contradicts the name's binding, or whose shape
bin is the one bound to a name declared different from it while its own bound bin differs (two distinct bodies may share a bin, so a name without a bin excludes nothing; aligned at execution 2026-10-03), loses its support (instances move between states, so bindings are by shape bin, not position). (Amended after the runs, 2026-10-06: an answer whose shape bin differs from the bound one keeps the earlier bin and is recorded in the binding under `conflicts` ({new_bin, question_record}), so an exclusion never flips silently; in the run version a later answer with another bin replaced the earlier one, and the final review found no such flip in the 26 runs.)

Not persisted: per-step beliefs (state, not knowledge), raw frames (except the marked images of asked questions and sampled audits), any free-text
reflection, anything derived from the truth.

Update rules: self-knowledge (table, corrector) only from agent-visible verified outcomes with the weights of Section 5; world knowledge only from the task
giver's answers and from interaction (a refuted candidate, a contact). Environment change (a new scene id) starts a new knowledge entry; the capability
table carries over.

## 8. Human interface and the simulated task giver

Questions: the single-letter yes/no form and the "which letter is {name}" form, always with the marked image. The oracle task giver (`oracle_user.py`)
answers from the layout's true identities of the marked candidates, which is what a person who knows what they meant would answer from the image. It
answers "cannot tell" when the asked candidate is occluded or outside the image (the visibility flag), and refuses any question that is not about a marked
candidate. It counts questions and time. (Amended after the runs, 2026-10-06: the task giver judges the drawn marks only, as a person looking at the picture would: a mark
whose candidate is hidden or outside the chosen camera's image is not drawn and not judged, so a "which" question whose right body carries no drawn mark is
answered "none" (a person sees no right letter), and "cannot tell" stays the yes/no form's answer when the asked candidate is occluded or outside the image;
the agent's "none" refutes only the drawn candidates. In the runs the task giver judged every marked candidate and answered "cannot tell" when the right body's
mark was not drawn, results document Section 7 item 20 (a). Aligned after the runs, 2026-10-06: it counts questions, not time; the loop charges the ask cost.) Its use of the truth is declared here and confined to this module; the agent sees only the answer text.

## 9. Evaluation and testing

9.1 Arms, all on the same states and seeds (scene 1: the 336 layouts of `transfer_v2`; scene 2: the 144 layouts of `transfer_scene2`; k perturbations
each, k fixed by the power estimate of 9.6, 3 by default; ablations with k = 1), paired by (layout, k, plan):

| Arm | Content | Question |
|---|---|---|
| B0 | text grounding, one-shot perception, the current executor (re-run in both scenes with the current code; the earlier x_text and o_binned_s0 runs are not comparable versions) | the ASPIRE-style baseline |
| B1 | hybrid grounding, one-shot, no doubt handling | the value of the better grounding alone |
| B2 | the agent of this spec | main result |
| Ablations | no in-loop AskUser (abstain instead; the proactive clarification stays); no ObserveView; no VerifyMarked; fixed-order policy; frozen capability table (the corrector, the extent statistics and the bindings keep learning); no proactive clarification | the value of each part, of capability planning, of learning |

9.2 Metrics: task success per plan (paired differences, cluster bootstrap by parent layout); the target on its own body before acting; actions executed
on a wrong target (the quantity that should be zero); resolution actions, time and questions per state; abstentions; calibration of the table (predicted
p against realised outcome on bins with n >= 20: reliability diagram, Brier score); decision regret against the oracle choice (the cheapest action that
would have resolved the doubt rightly, by truth); table drift over the run (first third against last third); cold against warm (the first state of each
environment pays the proactive clarification; report success and cost with and without that state).

9.3 Noise floor: δ is the difference between two runs of B2 with identical configuration (Molmo is not bit-reproducible), per scene.

9.4 Gates (pre-declared and frozen before the runs, compared inclusively, fail closed):
- E-1: B2 - B0 success per plan has its 95 % cluster-bootstrap lower bound above δ in both scenes.
- E-2: the target is on its own body before acting in at least 0.90 of the plans, and actions on a wrong target are fewer than under B1.
- E-3: median extra agent time per episode over B1 at most 6 s (the agent's own perception, decision and question time — every action's charged cost except the executor's seconds; the total time difference is reported beside it; aligned at execution 2026-10-04: an episode is a plan branch of a state); in-loop questions at most one per episode on average; proactive clarifications counted separately, at most one per confusable pair per environment.
- E-4: on bins with n >= 20, |predicted p - realised| <= 0.10.
- E-5: the expected-value policy against the fixed-order policy: success not lower (CI of the difference includes zero or is positive) and median total time per
  episode lower (aligned at execution 2026-10-04: per episode, total time including the executor's seconds, B2 restricted to the k values of the fixed-order run).
- Everything else is reported.

9.5 Sensitivity: the ask cost at 3, 10, 30 and 100 s equivalent (B2 at k = 1 per value; 3 s added at execution 2026-10-03, R-18: with the priors the question outranks the marked check only below 3.5 s, so 10 s and above measure the policy's insensitivity); the proactive clarification on and off.

9.6 Power: before freezing the pre-declaration, estimate the effect size E-1 needs from the stage-1 numbers (hybrid own-body share 0.723 / 0.847 against
text 0.734 / 0.706, success of the calls whose every estimate was right 0.84 / 0.92 — 427 of 506 and 139 of 150 in the pilot logs; target-right success alone is 0.756 / 0.925; aligned at execution 2026-10-04) and from the exploratory loop's variance (+0.086 [-0.019, 0.193] by plan over 432 plans);
raise k if δ and the variance make the gate unreachable at k = 3, and record the estimate in the pre-declaration.

9.7 Tests: unit tests per module (deduplication and the independence rule; the status rule on the 2-vs-4 case; Beta updates with weights and the
no-update on ambiguous; `choose_next` on synthetic tables including the budget and the proactive clarification; the four extent checks on synthetic clouds;
verdict weights; the store's round trip, version stamps and truth guard; the oracle's "cannot tell" on occluded candidates); a two-state integration smoke
per scene; the smoke also measures the gripped-object yes/no detection rate, which decides whether that verifier gets a weight above zero in the runs.

9.8 Budget: about one minute per state (stage 1 measured 53 to 59 s with 7 to 11 views; v1 takes fewer actions); B0, B1, B2 at k = 3 about a day and a
half of GPU 1 time including the B2 repeat for δ; ablations and the sensitivity sweep at k = 1 about one more day. One Molmo client at a time; SAM3 is
shared.

## 10. Out of scope (reserve)

The LLM task planner behind `choose_next`; ASPIRE's program synthesis as a macro generator; GraspNet and cuRobo for objects beyond analytic grasps;
learned shape completion and the vision-before-touch arms (queued validation, Section 9.1 of the amodal transfer results); the SAM3 video tracker and
perception during the approach; a stronger VLM that looks at the image for hard cases; acting on the name-to-shape prior; witness weights by view
elevation (logged in v1, decided from the logs); reference-image bindings; the offline self-improvement loop that proposes new routines (ASPIRE's fix
loop, DGM / SICA style), which would be gated by the same noise floor and audit as the table.

## 11. Assumptions and real-robot caveats

Camera poses are exact (simulation); depth has no minimum range and no noise; as in the pilot, the planning state takes z, tilt and the cans' yaw from the
true state through `estimate_to_state`; the executor's stage checks (held after lift, placed in the basket) stand in for the robot's own outcome sensing; Molmo latency 0.29 s per marked question and 0.7 s per 2x point is the
server's figure on an A100-class card; the contact signal is per-finger first contact during a slow closing, an idealisation of a parallel gripper that
reports width and force; the task giver answers instantly and truthfully; the environment id is given.

- Planning states: a working object the agent has not perceived (no leader) is parked 2 m behind the robot base, never at its true pose; the movable objects outside the task's working set keep the pilot's treatment and stand at their true poses in the planning state (an inherited pilot assumption, named in the results). (Added at execution 2026-10-03.)

## 12. Provenance

Numbers: `docs/capability-identity-cues.md` (doubt rule, marked verification, yes/no), `docs/capability-observe-results.md` (viewpoint changes,
availability), `docs/capability-grounding-results.md` (hybrid and point grounding, exploratory loop), `docs/capability-amodal-results.md` and
`docs/capability-amodal-transfer-results.md` (geometry, Section 9.1 queued validation). Architecture decisions and the user's rulings: the brainstorming of
2026-10-03 (B skeleton with A focus; no LLM planner in v1; oracle task giver; proactive clarification for confusable pairs with persisted bindings; ask cost
30 s with sensitivity; vocab question form; shape-bin bindings; extent checks environment-independent and marking, not discarding).
