# Memory system v0 and agent v1.2: design

Status: **v0 draft for the user's review** (Agent A, 2026-10-08 evening). Nothing here is implemented. It builds on the v1 design (`2026-10-03-agent-v1-design.md`), the v1.1 pre-declaration and results (`docs/capability-agent-v11-*.md`), the three brainstorm records of 2026-10-07/08 (`docs/brainstorm/`), and the decisions D13 to D18 in `PROJECT.md` §4. The frozen numbers live in the companion page `docs/capability-agent-v12-predeclaration.md` (draft, unfrozen). Chinese summary for the user is in the conversation; this file is the process document.

Labels as in `PROJECT.md`: **[user]** a user requirement or decision; **[verified]** a measured fact with its source; **[inferred]** Agent A's judgement; **[to fix]** a number the audit of week 1 sets before freezing.

## 0. Intent, scope and constraints

**Intent.** The agent keeps explicit, separately consolidated memories of what it can do, and uses them to decide whether to act, check, ask, or prepare. The paper's story (D13): memories are typed by *which component change invalidates them*; two of the types are quantified, calibrated knowledge about the robot itself; every type has label-free evidence, admission and invalidation; and the memories enter the decision. v1.2 is the first version in which this is the organising principle of the code and of the evaluation.

**What v1.2 must show** (claims C1 to C4 in §6; kill criteria in the pre-declaration):

- memories have content beyond the skill-declared priors, and the content is not an artefact of base rates (permutation control);
- memories have decision value against a frozen agent, measured as success per state and as questions per episode, with time reported beside (D15);
- typed consolidation beats one uniform rule on the same data (C3) — or the paper says it could not be distinguished in this family;
- invalidation by dependency stamp is correct on the one axis that can be tested offline in the living room (tools; C4).

**Decisions this design follows** **[user]**:

| id | decision | consequence here |
|---|---|---|
| D13 | general robot agent; harness + TAMP; typed memories with different consolidation are the story | §1, §2 are the core; the evaluation is a memory ablation, not a leaderboard comparison |
| D14 | asking is not priced by a number; it is meaningful because the agent remembers | §3 rule; the question-count curve is a primary metric |
| D15 | time accounting A: success first, then fewer questions, then time; λ only as an appendix sweep; current-version conclusion | §3; §6 metrics; no λ in the decision |
| D16 | v1.2 keeps every simulator convenience; v1.3 removes them in three steps; kitchen: cabinet as fixture, drawer state visually verified | §0 privileges list; §7, §8 |
| D17 | task family C: T-X2 as the week-2 gate, kitchen drawer open-place-close as the main family; NSI borrowed for typed lifting, check nodes, tentative-to-solid | §1.4, §7 |
| D18 | B: audit v2 (week 1), T-X2 (week 2), drawer probe package (weeks 3 to 4); A: this spec, the pre-declaration, commit 1 | §5, §7 |

**Standing constraints** (unchanged from v1): truth values are evaluation-only and never enter agent-visible records; no object-specific fixes; corrections learned from interaction are not ground truth; SAM3 masks are not truth; zero error is not required; contact idealisation accepted; one Molmo client at a time; other users' GPU processes untouched; `outputs/pilot/agent11_*` is final data, read-only; `pilot/` changes follow `PROJECT.md` §8.4. Rejected earlier and still rejected: a fixed 20 cm threshold, "look from the opposite side", weakening direct execution to create a need for preparation.

**Simulator conveniences kept in v1.2** (D16; each number in the results is labelled with the ones it depends on): (P1) planning uses the true object heights and tilts; (P2) success is judged by the executor's stage checks; (P3) the task giver answers instantly and correctly; (P4) objects are known standard shapes (boxes, cylinders). The kitchen adds (P5) the cabinet pose as a known fixture and (P6) the drawer state must be visually verified before it enters the belief; action bookkeeping is a prior only.

**Not in v1.2** (§8): a task layer with search, any LLM in any position, new executors, the belief extensions needed for the kitchen (3D identity, joint state, relational facts), the offline consolidation loop for plan fragments, the program-skill pipeline, de-privileging, a second embodiment.

## 1. Memory model

### 1.1 Four kinds, typed by what invalidates them

| kind | what it stores | key | stamp (what invalidates it) | carrier today | carrier in v1.2 |
|---|---|---|---|---|---|
| **B** body capability | success after the planner's check passes (the residual), reliability of the check itself, cost per phase | (skill, executor version, check conclusion, phase class, condition) | arm, gripper, controller, executor version, planner and collision model, privilege set | `Act.success` cells of `store/capability.json` keyed by clearance bin × shape bin | same file; keys re-cut on the planner's conclusion (§2.2); recovery handlers get their own entries |
| **T** tool reliability | how often a perception or verification routine is right or resolves a doubt, under which signals | (routine, event, condition: status, candidate count bin, confusable pair, view tier, camera) | SAM3 and Molmo versions, prompt templates, language-prior cache hash, camera set, exemplar feature extractor | `GroundHome.right`, `VerifyMarked.*`, `ObserveView.*`, `YesNoCheck.detect`, `AskUser.right`; the amodal corrector (T with a B stamp) | same entries with event definitions aligned to the closed loop (§2.3); the wrist yes/no weight becomes a learned entry; the question entries learn |
| **E** environment knowledge | name bindings (shape bin, exclusions, distinctness), extents, and (new) appearance exemplars of confirmed objects | (environment id, name) | environment id; the exemplar part also carries the feature extractor's stamp | `store/knowledge_<scene>.json` | same file plus `exemplars` (§2.4) |
| **P** task memory | plan fragments: a sequence of skills with roles, guards written as capability queries and failure signatures, lifecycle tentative → solid → retired | (fragment hash) | task family, plus the stamps of every entry its guards reference | nothing (empty by construction in this family, composition residual ≈ 0 **[verified]**) | representation defined, no fragment learned; the logs needed to compute the composition residual offline (§2.5) |

Joint terms are allowed and stamped with both parents: B×T "planning on perceived geometry is feasible" (the check's reliability under a perception pipeline); T×E "which names are confusable depends on this home's vocabulary"; B×E "which viewpoints are reachable here".

### 1.2 The entry

Every learned number is a Beta entry with the same record:

```
entry = {key, event, alpha, beta, n, N0, prior_p, source,
         stamps: {body, tool, env, family, privileges},
         status: tentative | solid | retired,
         created, updated, decisions_changed}
```

- `event` is a sentence naming what counts as a success *as the closed loop records it* (for example `ObserveView.resolves` = "the status becomes confirmed after the view"). v1's priors measured other events **[verified: results v1.1 §5]**; §2.3 fixes this.
- `prior_p` and `N0` come from the skill's declaration, not from the data. `N0` is pre-declared **[to fix: the audit compares N0 = 2 and 10 on v1.1 replays]**.
- `decisions_changed` counts the decisions in which this entry's prediction differed from the skill-declared prior enough to change the chosen action; it feeds the lifecycle (§4).
- The stamps of commit 1 are a sidecar file `store/stamps.json`; `capability.json` stays byte-identical (§5.1). Commit 2 reads them.

**Read rule for stamps** **[inferred, from brainstorm 2]**: all stamps match → use the entry; some differ → the mean is kept as a weak prior with `n` truncated to 2; the kind's own stamp differs → the entry is not read and the skill-declared prior applies. Entries are never deleted; a retired entry keeps its provenance.

### 1.3 What is computed and what is learned

**Computed, never learned**: feasibility and collision of a plan in the belief world (`plan_state`, `predicates.py`), which object blocks which approach, whether a plan is feasible after a nominal edit, the closing-axis neighbour. The planner's conclusions are keys of B entries and inputs to the decision; they are free (median 0.024 s **[verified]**) and accurate in one direction (a "no" was never wrong in 248 of 248 cases; a "yes" succeeds 0.95 **[verified]**).

**Learned**: residual success after the check passes; the reliability of each check and each perception routine; the cost of each phase; the bindings and exemplars of this home; later, the guards and residuals of plan fragments.

### 1.4 Task memory representation (defined now, used from the kitchen on)

Borrowed from NSI (`arXiv 2605.01293`) **[user: D17, "for reference"]**: typed lifting (constants become roles and belief quantities; object names are rejected by construction), explicit check nodes, and the tentative → solid lifecycle. Changed: check nodes compare capability predictions, not binary predicates; consolidation uses numeric gates (§4), not "consistently"; retirement exists; failure nodes do not diagnose a cause (our hand-written attribution was wrong 29 of 29 times **[verified]**) but record which recovery handler worked after a failure signature; the induction input is the agent's own successful and failed traces, not expert demonstrations; the fragment grammar is supplied, the guards and the plan-level residual are learned; LLM induction is a later arm, not the first instance.

A fragment: `{roles, steps: [(skill, role bindings)], guards: [capability query ≥ threshold | failure signature], residual entry, stamps, status}`. Control flow (loops, checks) is the task layer's rolling re-planning, not stored in fragments.

**Terminology, added 2026-10-09 after the user's remark on NSI (a check node may itself be a skill).** Two things are both called "check" above and are kept distinct: (a) an *executed check* is a skill that gathers information and changes nothing else (observe view, verify marked, ask; in the kitchen, "open and look inside"); it has its own T entry (how often it resolves the doubt) and phase costs, and it can be a step of a fragment like any other skill; (b) a *guard* is a computed capability query on the memory (predicted success at or above a threshold); no action is executed. The user's reading holds: (a) needs no special node type, the fragment grammar treats an executed check as an ordinary step. What the first instance does not store is the branch on the check's outcome (apples present or not); rolling re-planning takes the next step from the observed state. If the kitchen traces show that the same prefix needs different continuations depending on the check's result, the fragment grammar gets an NSI-style branch node, as a dated amendment to this section, not a v1.2 change.

## 2. Consolidation: how traces update each kind

### 2.1 The common record

Every skill call returns a `RunRecord` with one `PhaseRecord` per phase class `pre | engage | actuate | release | post`. Each phase carries agent-visible quantities only, with `source ∈ {executor, monitor, verifier}`: the planner's conclusion and margin, the contact closing count, the gripper state, the wrist yes/no answer, the marked-check answer, the human answer, timing. Truth fields are structurally absent (they live in `*.eval.jsonl`, written by the evaluation writer). The memory module consumes `RunRecord`s and `Verdict`s and nothing else.

An `episodes.jsonl` (replacing `store/cases.jsonl`, same writer, more fields) records per step: the belief snapshot of the whole scene, roles, every candidate action's predicted p and cost at decision time, the planner's collision set, the success step, the bindings applied and the candidates they excluded, the recovery handlers invoked. These fields are what the ablations and the offline audits need **[inferred, brainstorm 3 M]**.

### 2.2 B: body capability

- Keys: (skill, executor version, planner conclusion `ok | blocked(by set size bin) | infeasible`, phase class, shape bin). The agent's own clearance bin is dropped as a key: it matched the true band in 103 of 334 cases **[verified]**.
- Events: `Act.success` per phase (engage = hold acquired, actuate = transported, release = placed, post = verified). "Closed on nothing" is the phase outcome `no_hold` of `engage`; it updates B and triggers the recovery handler `reperceive_then_grasp`; it no longer books an identity failure.
- Recovery handlers are named skills with their own B entries keyed by the failure signature σ = (skill, phase class, planner conclusion, physical signal): `reperceive_then_grasp` after `no_hold`, `clear_nearest_blocker` after `blocked`. Which handler is tried first after σ is learned from the handlers' entries (label-free: the handler's own phase outcomes).
- **Added 2026-10-15 (commit 5, A's review R-5 and the re-run read-out of §10 of the results document, the user's decision):** `blocked` has two remedies, each a named skill with its own entry at σ: `verify_then_retry` (the blocked neighbours' marked check, then the leaders-only retry; v1.1's path) and `clear_nearest_blocker` (the relocation to P, then re-perception). The loop chooses between them by the rule of §3 on the two entries — success first (ties within ε), then expected questions (none for either), then expected time (the check's declared charge per neighbour; the relocation's measured seconds, declared 16 s from the v1.2 chain before a run's first) — and the chosen remedy's entry learns from the act that follows it. Both priors are 0.5 (declared uninformative), so at the prior the check runs first and the relocation runs where the memory has seen the check fail at σ. In the chain and the re-run the relocation ran first unconditionally: `blocked` is an identity signal (an alternative of a contested neighbour would take another grasp, R-26), not a physical block, and the relocated-then-grasped target succeeded in 17 of 54 blocked steps of scene 1 against 12 of 21 after the check (Full2 / A0-2). The `no_hold` remedy (`reperceive_then_grasp`) is unchanged.
- Cost per phase is the running mean of measured seconds; the fixed charges of `priors_v1.json` become priors.

### 2.3 T: tool reliability

- Event definitions aligned to the closed loop: `ObserveView.resolves` and `VerifyMarked.resolves` = status becomes confirmed; `GroundHome.right` = the top candidate before the action was right, judged by the later evidence of the same step (human answer or non-ambiguous verdict); `YesNoCheck` = two entries, P(no | right) and P(yes | wrong), learned from (answer, final verdict) pairs; `AskUser.right` stays at its declared 1.0 under P3 and is reported as not updated.
- The question entries learn (fix of v1's structural flaw): a "which" answer that equals the top candidate updates `GroundHome.right[condition]` with a success, a correcting answer with a failure. Expected: the 0.30 prior moves toward the 0.66 to 0.98 observed **[verified]**, which is what stops the agent from asking when it need not.
- The wrist yes/no weight is no longer a constant: the verdict combines sources with learned reliabilities (Dawid-Skene style, one parameter per source and direction), with the declared values as priors. The raised threshold for `ActRaised` is reachable by a non-human source once its learned reliability exceeds the pre-declared bar **[to fix]**.
- The amodal corrector keeps its v1 learning rule; it is classified T with a B stamp (it corrects perception using contact).
- **Added 2026-10-14 (commit 4, A's review R-2 / R-3, user's decision):** the (answer, verdict) pairs of a yes/no source are graded by the verdict of the evidence *without* that source (leave-one-out), so a "no" before a placement with the agreement witness is a (no | right) pair although the step's own verdict is ambiguous; `P(no | right)` is learned. The only label-free identity label in this family is positive (placed with an identity witness other than the source): `P(yes | wrong)` and the verdict weights (`Reliability.weight`) are therefore **not** learned from the acts and keep their declared values until a family offers a negative identity witness; the raised threshold stays unreachable by a VLM source until then. Closing on nothing is a body (engage-phase) failure and labels no identity entry (the v1 "refuted" label was false in 10 of 10 cases of the v1.2 chain); the task giver's "which" answer grades the exemplar match instead.

### 2.4 E: environment knowledge

- After a "which" answer: bind name → shape bin, exclusions, distinctness (as v1), plus an **exemplar**: the features of the confirmed candidate's crop in the image the question was asked on. The feature extractor is a stamped tool; candidates: SAM3 image-exemplar prompting if the server exposes it, else a CPU DINOv2 ViT-S/14 embedding **[to fix: half-day spike, §5.2]**.
- Use: an exemplar match is *evidence* with its own T entry `ExemplarMatch.right`, not a hard rule; distinctness exclusions stay hard (they are the human's statement). A name with a solid exemplar and a single matching candidate reaches `confirmed` without a question; this is the mechanism behind the question-count curve (§6).
- Retirement: an exemplar that matched a candidate later judged wrong twice is retired (kept with provenance); a new answer creates a new exemplar.
- Measured value: questions per episode as a function of the episode index within one home, success per state not lower (D14, D15). Success is not expected to move under P3 **[verified: B2 − B2-noproactive +0.014 / −0.003]**.

### 2.5 P: task memory (v1.2 logs only)

v1.2 writes the fields of §2.1 and computes offline the composition residual CR (plan-level success minus the product of the stage entries, held out by parent layout) and the sequential dependence of entries on the previous step. No fragment is admitted in v1.2. The first gate for content is T-X2 (§7); the kitchen's open-place-close is the second.

**Amendment 2026-10-09 (D22, user).** v1.2 keeps v1.1's relocation placement rule, the fixed region P. Under that rule the living-room task-memory class is pre-registered as empty: T-X2 found 0 of 1391 valid temporary placements blocking the next task, and M_P blocked 0 of 93 (scene 1) and 0 of 10 (scene 2). The content that A's post-hoc probe found under tight placement in scene 2 (23 of 91) is not reachable by this agent's rule and is not claimed. No further living-room run; the kitchen family (§7) carries the task-memory claim.

### 2.6 Label-free rule

All updates use the agent's own evidence: executor phase signals plus a verifier or monitor (two witnesses). Ambiguous verdicts update no counts (as v1), only the episode log. **Added 2026-10-14 (commit 4):** one exception — the yes/no pair of the source whose answer made the verdict ambiguous is graded by the verdict without that source (§2.3); every other entry stays unchanged under an ambiguous verdict. Evaluation truth is never read by the memory module; the tests of §5 assert this structurally (no truth field exists in `RunRecord`).

## 3. Decision rule (D15)

Options at a decision point are plans (direct, prepare-then-direct, with the recovery handlers available inside) and, within a target's identity resolution, the actions act, verify marked, observe view, ask.

1. **Success first.** Predict each option's success per state from the memory (product over its stages of the matching entries, planner conclusions as keys). **Added 2026-10-14 (commit 4, A's review R-1):** a call whose planner conclusion is `infeasible` (no feasible grasp under the leaders) reads the declared pessimistic prior of that key (0.1) until the key is learned from the acts that run under it; the v1.2 chain read the routine's default and never left the direct plan. Choose the maximum. Options within the equivalence margin ε of the maximum are ties **[to fix: ε from the calibration noise of the audit; proposal 0.02]**.
2. **Fewer questions.** Among ties, prefer the option with the smaller expected number of questions. A check before a question counts as fewer questions when the check's learned resolve probability is at least ε_q with n ≥ n_min **[to fix: proposal ε_q = 0.05, n_min = 5]**; otherwise the check and the question tie.
3. **Less time.** Among remaining ties, the smaller expected time (learned phase costs).

Asking is allowed only when the target is contested or unverified **and** this home has no solid binding or exemplar that resolves it **and** the question budget of the step remains (as v1: one per name per task). Otherwise the agent acts and verifies by the outcome (the `post` phase with learned source weights).

Consequence to state in the paper: a question is treated as costlier than any amount of time within the step budgets (two resolution actions per target); the budgets bound the time a check can cost. λ appears nowhere in the decision; the appendix re-scores the logged runs at 60, 150, 300 and 1000 s per success.

**Slow path.** v1.2 has none (no LLM, D13 §8). When no entry matches the stamps, or a failure signature has no handler entry, the deterministic fallback is re-perceive, then ask. Failure-driven LLM diagnosis is a later arm.

## 4. Entry lifecycle

| transition | rule **[to fix: numbers]** |
|---|---|
| created → tentative | on first use, with the skill-declared prior and N0 |
| tentative → solid | n ≥ n_solid (proposal 20) and `decisions_changed` ≥ 1 |
| any → retired | the kind's own stamp changed and re-verification on the first n_re (proposal 10) uses fails the prior's interval; or unused for N_idle episodes (proposal 200); exemplars: two wrong matches |
| retired → tentative | a new stamp matches again; counts truncated to 2 |

Retired entries are kept with provenance and never served. Program skills (not in v1.2) will use the three-tier gates of brainstorm 3 (admit n ≥ 20, retire n ≥ 50, variant selection 60 to 100).

## 5. v1.2 in two commits

### 5.1 Commit 1: zero behaviour change (A; estimate 4.5 to 5 days plus 2 to 3 days for the hooks) **[inferred: brainstorm 2 E, brainstorm 3 M]**

1. `RunRecord` / `PhaseRecord` as §2.1; the existing routines fill them; the evaluation writer adds truth outside the record.
2. A skill registry whose default entries wrap the existing `R.*` routines (`ground_home`, `verify_marked`, `observe_view`, `ask_user`, `clarify_pair`, `yes_no_check`, `plan_state`, `act`, `learn_from_contact`); the 73 `monkeypatch.setattr(R, …)` sites in the tests keep working.
3. Per-entry stamps as a sidecar `store/stamps.json`; `store/capability.json` byte-identical.
4. Gate tools: a record-replay perception cache keyed by content hash, model and server version and the full prompt, with explicit misses (B-0016's three cache rules); a normalised line-by-line comparison script with B-0016's excluded fields (`plan_wall`, `rollout.wall`, `stages[].wall`, `*.latency_s`, `meta.started`, `entries[].updated`, `bindings.*.created`, `version` across code versions).
5. Memory hooks that change nothing by default: `episodes.jsonl` fields of §2.1 (written beside `cases.jsonl` until the gate passes, then replacing it); `--store-init` plus the stamp read rule; `--memory-off kind[,kind]`, `--memory-freeze`; the computed `state` reported, not used.
6. `PINNED` split into CORE and ADAPTER lists; entry keys carry `event` strings as metadata.
7. Offline tools: held-out log-loss against the constant, outcome-permutation replay, composition residual.

**Gate X1** (pre-declared): on the v1.1 configuration, B0 and B1 byte-identical to the v1.1 runs after the exclusions, B2 decision-identical through the replay cache; the test suite passes (at v1.1: 339 passed, 52 skipped, 122 of them agent tests; "41 tests" in the first draft was a stale count, corrected 2026-10-09 when the implementation plan `docs/superpowers/plans/2026-10-09-agent-v12-commit1.md` was written). Failing and not fixed in 2 days → the refactor becomes its own sub-project and v1.2 proceeds on the old shape.

**Outcome 2026-10-10 (Agent A).** Commit 1 implemented (plan `docs/superpowers/plans/2026-10-09-agent-v12-commit1.md`, tasks 1–9 plus a fresh-context review and its fix pass), gate run on 112 / 48-state prefixes (report `docs/capability-agent-v12-commit1-gate.md`): replay on the new code identical to the old-code recording on every pair, every file, store included; B0 identical to v1.1 end to end; B1/B2 differ from the October runs because today's Molmo server answers differently, not because of the refactor (behaviour statistically the same). Tests: 402 fast / 455 full. The reading of X1's B1 clause awaits the user's decision; the refactor itself is verified.

### 5.2 Commit 2: behaviour (A; estimate 5 days)

1. The decision rule of §3 replaces the `(p_after − p_now) / cost` score of `choose_next` and the plan choice.
2. T event definitions of §2.3; N0 as fixed by the audit; the question entries learn; the wrist yes/no weight learned.
3. `plan_state` corrects every object's pose with the amodal corrector, not only the target's (the +9.6 mm neighbour bias **[verified]**).
4. `no_hold` → `reperceive_then_grasp`; `blocked` → `clear_nearest_blocker` (the zero-learning rule; its learned alternative is an optional arm).
5. Exemplars in E with the spike's extractor; bindings as evidence.
6. Logs: collision objects, `transport_ok`, success step, planning poses, each candidate action's p and cost.

### 5.3 Pre-registered extension slots (not in v1.2; opened once at kitchen entry, then frozen)

3D identity of candidates; joint state in the collision world; relational facts with source and freshness in the belief; depth-2 plan evaluation. Everything else in the core stays frozen across task families; "general" is judged only on held-out levels (white-cabinet kitchen) by the invariances G1 to G4 of brainstorm 2.

## 6. Evaluation (the pre-declaration page carries the frozen version)

**Unit.** The headline is **per state**: the agent chooses its plan and the episode is that plan. One continuity run (Full, both scenes, k = 1, the three forced branches as v1.1, recovery off) gives the per-plan numbers beside the headline and the paired comparison with v1.1 B2.

**Arms** (paired on the same states and seeds; both scenes):

| arm | meaning | precedent it stands for |
|---|---|---|
| ① B1 | hybrid grounding, one shot, no doubt handling, no learning | TiPToP-like open loop |
| ②a Frozen-all | all kinds at their skill-declared priors, nothing learns, no bindings reused | BHPN-like declared beliefs |
| ②b Commission-once | `--store-init` from the previous chain, then frozen | parameters measured once |
| ③u Uniform-rule | all four kinds learn with one rule: same N0, no per-source weights, whole-store version lock, bindings as hard rules | "why not one table" |
| ③ Full | this design; Full-rep for δ | ours |
| ¬T, ¬E | one kind frozen or empty, the rest as Full | descriptive, power-gated |
| A0 | Full with recovery handlers off | value of recovery |
| M-perm | outcomes permuted within signature at update time (offline replay first) | base-rate control |

**Metrics.** Success per state; wrong-target steps per thousand; questions per episode; the question-count curve (questions per episode against the episode index within a home, slope); agent time and total time as paired means with medians beside; held-out log-loss of each kind's entries against the constant and against the permutation control; composition residual; δ of Full against Full-rep.

**Claims and the arm each one loses to** **[inferred: brainstorm 3]**:

| claim | evidence | loses to |
|---|---|---|
| C1 content | per kind, held-out log-loss below the declared prior and below M-perm | the kind is "empty in this family" (allowed, written as such) |
| C2 decision value | Full − Frozen-all: success per state CI above zero in at least one scene and not below in the other; questions per episode CI below zero; time reported | Frozen-all (BHPN-like) |
| C3 typed beats uniform | Full − Uniform-rule: at least one of success, questions CI on the right side in at least one scene | "one table" |
| C4 invalidation | tool axis offline: keep-by-stamp beats keep-all and clear-all on the first N interactions after a tool change; random partition as null | "stamps are a relabelling" |

**Amendment 2026-10-09 (D23, user).** C3 is not testable in the living room: the audit's uniform-rule replay on the v1.1 data flips no decision (audit v2 item I). The Uniform-rule arm ③u is therefore not run in the living-room chain, and C3 with its arm is pre-registered for the kitchen entry, the first point where entries actually go stale (environment stamp, new skills). The pre-declaration's G-7 is marked "deferred to the kitchen entry".

**Power gate.** Before the chain, the audit predicts each arm's effect by offline replay; an arm whose predicted effect is below the MDE at its planned n is pre-declared "not testable at this size" and run only if cheap. MDE at 80 % power **[verified: brainstorm 3 M]**: scene 1, 0.056 at n = 336 and 0.033 at 1008; scene 2, 0.072 at 144.

**Chain budget** **[inferred]**: Full k = 3 (≈ 7 h) + continuity run + Full-rep + seven k = 1 arms (≈ 2.2 h each) ≈ 30 h on GPU 1 shared with SAM3 and Molmo, inside the 38 to 50 h estimate of brainstorm 3.

## 7. Task families and probes (D17, D18)

- **T-X2 (B, week 2)**: living room, known geometry, two tasks revealed in sequence, the first needs Clear; arms M (myopic), J (joint, upper bound), L (learned temporary-placement prior); planning rollouts and nominal edits only. Kill: M − J blocked rate of task 2 below 0.03 and time within 1 s → "future unknown" has nothing to consolidate in the living room; the task memory claim moves to the kitchen.
- **Kitchen drawer probe package (B, weeks 3 to 4)**: joint state in the collision world, hand-written open and close primitives, cabinet fixture (P5), witnesses W1 (hand displacement along the axis while holding the handle) and W2 (visual open-state estimate, P6, precision ≤ 1 cm as the gate); order K0 (label-free verdict agreement) → E-V1 known-geometry gate (open ≥ 0.8, close ≥ 0.9, ≥ 50 states × 3 skills) → probe (5 and 10 mm noise, 30 to 50 SAM3-in-loop states; three tests against zero-learning rules, composition residual, side-effect rate).
- **Family design** **[user D17; the content mix is A's proposal, to confirm]**: open → place → close, with temporary placements that can block the drawer's sweep (side effect) and contents invisible after closing (hidden information); at least these two, so that no single control explains the task-memory content.

## 8. Out of scope and later

v1.3 de-privileging in three steps (perceived heights after the vision-replaces-touch validation; success judged by the final object pose; a fallible, delayed task giver); the program-skill pipeline MVP with push as the first skill; the gripper swap (body axis); any LLM (goal grounding, offline proposal, diagnosis) as later arms; cuTAMP and cuRobo as optional baselines; the second embodiment; held-out levels.

## 9. Risks and kill criteria **[inferred]**

| risk | first test | kill |
|---|---|---|
| per-kind effects below MDE | audit week 1 | pre-declare the kind as not testable; keep Full − Frozen-all as the main evidence |
| task memory empty in both families | T-X2, then kitchen CR | the paper claims three kinds; P is "defined, not populated" |
| typed ≈ uniform (C3) | Uniform-rule replay in the audit, then the arm | the story narrows to "self-knowledge + invalidation"; still valid, smaller |
| commit 1 fails X1 | gate | refactor becomes its own sub-project; v1.2 on the old shape |
| exemplar extractor unavailable or weak | half-day spike | E stays bindings-only; the question-count curve is measured on bindings |
| drawer primitive fails E-V1 | B, week 3 | kitchen is an environment axis only; task memory stays living-room T-X2 |

## 10. Provenance

`PROJECT.md` §4 D13 to D18, §5.4, §6.6 to §6.8; `docs/brainstorm/2026-10-07-next-steps/README.md` (F1 to F17); `docs/brainstorm/2026-10-08-general-architecture/README.md` (two commits, G1 to G4, excluded fields); `docs/brainstorm/2026-10-08-next-steps-under-D13/README.md` and `r1_M.md`, `r2_M.md`, `r1_K.md`, `r1_T.md`, `r2_T.md` (claims, arms, MDE, lifecycle, T-X2, drawer package, NSI reading); `docs/capability-agent-v11-results.md` (numbers marked verified); B-0016 (excluded fields and cache rules); the user's rulings of 2026-10-08 (D14 to D18).
