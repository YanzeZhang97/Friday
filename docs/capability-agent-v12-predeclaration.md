# Capability-aware agent v1.2 (memory system v0), evaluation: pre-declaration

Status: **DRAFT v0, not frozen** (Agent A, 2026-10-08 evening). Companion of the design `docs/superpowers/specs/2026-10-08-memory-system-v12-design.md`. Numbers marked **[to fix]** are set by the week-1 audit (Agent B, D18) and by the user's review; the page is frozen before the chain starts, its sha1 is recorded in every run's `meta.json`, and nothing below changes afterwards. Everything not marked follows v1.1's pre-declaration (`docs/capability-agent-v11-predeclaration.md`) unchanged.

## States, episodes, steps

- **States** as v1.1: scene 1, 112 parent layouts × 3 perturbations = 336 states; scene 2, 48 × 3 = 144. Perturbation index k = 0 for the k = 1 arms, k = 0..2 for k = 3 arms, as v1.1.
- **Episode** (changed): one state → the plan the agent chooses (direct, prepare-with-o1, prepare-with-o2, with the recovery handlers available inside the plan). Success per state is the success of that episode.
- **Continuity run** (one run, Full configuration, both scenes, k = 1, recovery off): the three forced branches per state as v1.1, so that the per-plan numbers and the paired comparison with v1.1 B2 exist. Reported beside the headline, not gated.
- **Steps** as v1.1 (one target manipulation or one preparation inside an episode).

## Arms and runs

| arm | k | scenes | configuration | question it answers |
|---|---|---|---|---|
| Full | 3 | 1, 2 | the design; all kinds learn; recovery on | headline |
| Full-rep | 1 | 1, 2 | Full again, identical configuration | noise floor δ |
| Full-forced | 1 | 1, 2 | Full, three forced branches, recovery off | continuity with v1.1 (per plan) |
| B1 | 1 | 1, 2 | hybrid grounding, one shot, no doubt handling, no learning | open-loop precedent |
| Frozen-all | 1 | 1, 2 | every entry at its declared prior; no updates; no binding reuse; recovery on | C2 |
| Commission-once | 1 | 1, 2 | `--store-init` from the v1.1 B2 store, then frozen | parameters measured once |
| Uniform-rule | — | — | **not run in the living room (D23, 2026-10-09)**: the audit's uniform-rule replay flips no decision on the v1.1 data; the arm (all kinds learn with one rule: same N0, no per-source weights, whole-store lock, bindings as hard rules) and C3 are pre-registered at the kitchen entry | C3 (deferred) |
| ¬T | 1 | 1, 2 | tool entries frozen; the rest as Full | descriptive, power-gated |
| ¬E | 1 | 1, 2 | no binding or exemplar reuse; questions still asked; the rest as Full | descriptive, power-gated |
| A0 | 1 | 1, 2 | Full with recovery handlers off | value of recovery |
| M-perm | — | 1, 2 | offline replay with outcomes permuted within signature | base-rate control (C1) |

Run order, seeds, stores: order seed 0; contact closing 60; ask cost 30 s charged as time only (no role in the decision, D15); stores start fresh except Commission-once; language-prior cache sha1 `c688f2611be1` as v1.1; the pinned module hashes of commit 2 listed in the frozen version of this page. Arms whose predicted effect is below the MDE (power gate) are marked "not testable at this size" in the frozen version and run only if the chain budget allows **[to fix: the audit's prediction table]**.

## Metrics and units

| metric | unit | definition |
|---|---|---|
| success per state | state | the chosen episode's plan success (the simulator's stage checks, P2) |
| success per plan | plan | continuity run only, as v1.1 |
| wrong-target steps | per thousand steps | as v1.1 E-2 |
| questions per episode | episode | in-loop "which" questions; proactive clarifications counted separately as v1.1 |
| question-count curve | — | questions per episode against the episode index within one home; slope by least squares with a bootstrap CI over parents |
| agent time, total time | s | as v1.1; **paired means** with medians beside (D15) |
| log-loss, held out | — | per kind, entries with n ≥ 20, held out by parent layout, against the constant-rate predictor and against M-perm |
| calibration gap | — | as v1.1 E-4 (bins of n ≥ 20) |
| composition residual | — | plan-level success minus the product of stage entries, held out by parent |
| δ | — | Full against Full-rep, as v1.1 |

Paired differences merge on (layout_id, k); CIs are bootstrap over parent layouts, 95 %, as v1.1.

## Noise floor

δ as v1.1 (Full against Full-rep). Expected 0.000 (the pipeline reproduced itself decision for decision in v1 and v1.1); a non-zero δ is reported and the lower-bound gates use it.

## Gates

Pre-declared and frozen before the runs, compared inclusively, fail closed (a missing input is not a pass), float tolerance 1e-9, computed per scene; a gate passes when every scene it names passes.

| gate | statement | threshold **[to fix where marked]** |
|---|---|---|
| G-0 equivalence (commit 1, before commit 2) | on the v1.1 configuration: B0 and B1 byte-identical to the v1.1 runs after the excluded fields; B2 decision-identical through the replay cache; all tests pass | exact |
| G-1 noise floor | δ measured; Full-rep decision-identical to Full | δ = 0 expected; reported |
| G-2 identity, no regression | wrong-target steps per thousand in Full ≤ 5 in both scenes; target on its own body before acting ≥ 0.99 | 5; 0.99 |
| G-3 non-inferiority | Full − Frozen-all success per state: paired CI lower bound > −m in both scenes | m = 0.03 [to fix] |
| G-4 fewer questions | Full − Frozen-all questions per episode: CI upper bound < 0 in both scenes; question-count slope of Full: CI upper bound < 0 in at least one scene | 0 |
| G-5 decision value (C2) | Full − Frozen-all success per state: CI lower bound > δ in at least one scene and CI not entirely below 0 in the other | δ |
| G-6 content (C1) | per kind with n ≥ 20 entries: held-out log-loss ≤ constant and ≤ M-perm; calibration gap ≤ 0.10 in every bin of n ≥ 20 (reported per kind; the gate names T and B) | 0.10 |
| G-7 typed vs uniform (C3) | **deferred to the kitchen entry (D23, 2026-10-09; not testable in the living room, audit v2 item I)**; re-declared there as: Full − Uniform-rule in at least one scene, success per state CI lower bound > 0, or questions per episode CI upper bound < 0, or held-out log-loss improvement ≥ g | g [to fix at the kitchen entry] |

**G-0 outcome (2026-10-10, Agent A; report `capability-agent-v12-commit1-gate.md`).** Run on the 112 / 48-state prefixes of B0, B1, B2 in both scenes, fixed in the implementation plan before any run. The refactor test passes on every pair: six of six replay runs (new code, cached answers) are identical to the old-code recordings on the same cache in every file including the store, 12,580 cached answers served without a miss, 402 fast and 455 full tests pass. Of the frozen wording, "B0 byte-identical to the v1.1 runs", "B2 decision-identical through the replay cache" and "all tests pass" are met; "B1 byte-identical to the v1.1 runs" is not, because today's Molmo server answers a few requests per prefix differently from the October server (the old-code recording shows the same difference; behaviour statistically the same: plan success 0.743 / 0.729, 0.819 / 0.806, 0.440 / 0.440, 0.673 / 0.679 today / October). Proposed reading, pending the user's decision: B0 against v1.1 as declared, B1 and B2 against their own recordings through the cache, the Molmo-arm comparison with October reported as a server finding; under it G-0 passes. Until the user decides, the gate is recorded as "refactor equivalence passed; B1 clause of the frozen wording not met for a server reason".

Time is reported, not gated (D15). C4 (invalidation on the tool axis) is an offline analysis on the B0 / B1 / B2 stores with the random-partition null (≥ 20 draws); its pass statement **[to fix]** is written by the audit before the chain.

## Claims and kill criteria

| claim | passes when | fails to | if it fails, the paper says |
|---|---|---|---|
| C1 content | G-6 for the kind | M-perm, the constant | "kind k is empty in this family" |
| C2 decision value | G-3, G-4, G-5 | Frozen-all | memories do not change decisions for the better here |
| C3 typed consolidation | G-7 | Uniform-rule | "not distinguishable in this family"; the story narrows to self-knowledge and invalidation |
| C4 invalidation | the offline statement | keep-all, clear-all, random partition | stamps are a relabelling |

## Power

MDE at 80 % power, two-sided 5 %, from the paired standard deviations of v1.1 (brainstorm 3, `work_M/mde.py`): scene 1, 0.056 at n = 336 and 0.033 at 1008; scene 2, 0.072 at 144. The audit fills, per arm, the effect predicted by offline replay; arms below the MDE are pre-declared not testable **[to fix]**.

## Sensitivity (reported, not gated)

λ re-scoring of the logged runs at 60, 150, 300 and 1000 s per success (appendix only, D15); ε, ε_q, N0 at the alternatives the audit compared; the wrist yes/no re-scored at the learned weight and at 0.0 as v1.1 (two readings).

## Declared observations (reported, not gated)

Per-plan continuity numbers against v1.1 B2 (paired); medians beside means; each headline number labelled with the privileges it depends on (P1 to P4); questions per home over episodes in Frozen-all (expected flat) and Full (expected falling); the recovery handlers' own entries; the composition residual (expected ≈ 0 in this family).

**Task memory (P), added 2026-10-09 (D22):** pre-registered as empty in the living room under the fixed-region placement rule (T-X2: 0 of 1391 valid placements block the next task; M_P 0 of 93 and 0 of 10); the composition residual and the sequential-dependence statistic are reported, nothing is gated.

## Procedure

As v1.1: pinned module hashes in every `meta.json`; smoke runs before the chain; the chain script under `.superpowers/sdd/<v1.2 workspace>/run_chain.sh`; outputs under `outputs/pilot/agent12_*`; the run tables `steps.jsonl`, `plans.jsonl` (agent-visible), `steps.eval.jsonl`, `plans.eval.jsonl`, `calls.eval.jsonl` (evaluation-only), `episodes.jsonl`, `store/`; analysis scripts pinned at freezing. SAM3 on GPU 1, Molmo on GPU 0, one Molmo client at a time; `pilot/` frozen from the chain's first run to its last.

## Numbers to fix before freezing

N0; ε; ε_q; n_min; n_solid; n_re; N_idle; the non-inferiority margin m; the log-loss margin g; the C4 pass statement; the exemplar feature extractor and its stamp; the audit's predicted-effect table and the arms it excludes; the chain budget and order.
