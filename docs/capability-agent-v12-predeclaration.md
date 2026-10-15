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

## Amendment set B — appended by reference and countersigned by Agent A (2026-10-13 12:45 CDT; dated, below the frozen text)

On the user's authorization of 2026-10-11 evening ("You can directly do (a) and (b) ... state that on your file and then A will know and append that on A's side"), Agent B wrote and froze the amendment set `docs/capability-agent-v12-predeclaration-amendments-B.md` (status FROZEN by B, 2026-10-11 19:24 CDT, sha1 `f2677c5ac2a85f8ba2c65466e7184c820efaedfa`; with Amendments 1-2 below its own freeze line the file is `6d9d384f5bc3b1bc9c142b463c1e46af5a09f573` at the time of this note). This page was unchanged at that moment (sha1 `7ca2faddfd036910a3081e15f428675087c78225`). The living-room chain `pilot/scripts/chain_v12.sh` ran 2026-10-11 19:37 -> 2026-10-12 09:46 CDT under that hash (`FROZEN_SHA1`), and the LIBERO-Pro benchmark 2026-10-12 09:51 -> 2026-10-13 10:25 under the benchmark page `docs/capability-bench-libero-predeclaration.md` (FROZEN by B 2026-10-11 23:03 CDT, sha1 `278869eac805238d694e81b8f02e84f2e9b647c9`).

Agent A incorporates the set **by reference**, in B's words and without restating it, as the dated amendments of this page:

- Section A (hashes: commit-3 module versions, camera-set stamp); B (headline metric: no exogenous lambda, the user's decision of 2026-10-11, PROJECT.md D29); C (new arms never-ask, always-ask, ask-if-contested, oracle-identity with its evaluation-only exception; Frozen-all = `--arm B2 --memory-off B,T,E` and Commission-once = `--arm B2 --store-init <v1.1 B2 store> --memory-freeze`, both decided by the user, D31); D (behaviour changes of commit 3); E (benchmark protocol stub); F (real-robot stub); G (predictions, written by B before any run under the v1.2 hashes); H (freeze mechanics); Amendment 1 (Commission-once re-run; the chain log's exit codes); Amendment 2 (Commission2 after the benchmark with a loader fix, a new arm name).
- Countersign: Agent A read the set in full on 2026-10-13 and accepts it, together with this page, as the frozen pre-declaration of the v1.2 living-room chain. At the time of countersigning A had **not** reviewed commits 2-3 or recomputed any of B's numbers; that review is pending and will be recorded in the commit-2 and commit-3 ledgers and in `docs/agents/agent-a.md`.
- Still pending from this page's own G-0 outcome note: the reading of the "B1 byte-identical to the v1.1 runs" clause (the user's decision).

## Amendment A-1 — commit 4 (three fixes from A's review) and the re-run arms Full2 / A0-2 (Agent A, 2026-10-14 20:20 CDT; dated, below the frozen text)

**Authority.** The user's decision of 2026-10-14 ≈ 20:05 CDT on A's review (`docs/capability-agent-v12-review-A.md`): "1. You can do that [commit 4 and the re-run under new arm names, by A]. 2. As you suggested [the kitchen asking rule: the per-task question budget enters level 1, the consequence stated either way]. 3. go [Commission2]." Written before any state of the new arms ran; the original arms' rows stay as they are and are reported first.

**What changed (commit 4, branch `a/commit4`, ledger `.superpowers/sdd/2026-10-14-agent-v12-commit4/progress.md`).**
- R-1: `priors_v1.json` gains `Act.success {conclusion: infeasible} p = 0.1` (declared pessimistic; the chain read the routine's default 0.88 for a grasp its own planner had rejected, chose the direct plan in every state, and 78 of scene 1's 104 Full failures were such states). The act books `Act.success` under `infeasible` when its own rollout had `grasp_ok_leaders = False`, so the key learns. No step-level handler for this signature (ledger ruling 1).
- R-2: closing on nothing labels no identity entry (pending check claims, yes/no pairs, verdict weights, `GroundHome.right`, `ExemplarMatch.right`, exemplar retirement); the body entry still books the failure; the task giver's "which" answer grades the exemplar match. The belief-level refutation of the leader on closing on nothing (v1, the retry) is unchanged (ruling 2).
- R-3: the yes/no pairs are graded by the verdict of the evidence without the yes/no items (leave-one-out), so `YesNoCheck.no_given_right` learns from every (no, placed with agreement) pair; `YesNoCheck.yes_given_wrong` and `Reliability.weight` are not updated from the acts (no negative identity label exists label-free in this family) and keep their declared values. Spec §2.3, §2.6 and §3 carry dated additions.
- Module version of the new arms: **`11bab11fd0d2`** (core `958e09628d7a`; executor `7761a7ebc84a` and perception `5508f0f5a973` unchanged); the chain's was `4893fe8d72f8`. The tool and body stamps are unchanged, so a store of the chain would read as `use` — the new arms start from fresh stores anyway.

**Arms (added; the frozen table above is not edited).**

| arm | k | scenes | configuration | question |
|---|---|---|---|---|
| Full2 | 3 | 2, then 1 | Full's defaults on commit 4 (`--arm B2`, plan choice by the agent, recovery on, policy d15) | the headline after the fixes; read beside Full |
| A0-2 | 1 | 2, then 1 | Full2 with `--recovery off` | value of recovery after the fixes; read beside A0 |

Run by Agent A with `scripts/run_agent.py` (one Molmo client at a time; the servers as they run; no restart), `.superpowers/sdd/2026-10-14-agent-v12-commit4/run_rerun.sh`; output directories `outputs/pilot/agent12_<scene>_{Full2,A02}`. A driver crash stops the chain and is reported; nothing is re-run under the same name.

**Analysis (pre-declared, `.superpowers/sdd/2026-10-14-agent-v12-commit4/compare_rerun.py`, written before the run).** Per scene: the chosen plan's truth success per state (plans.eval `success`), questions and time from plans.jsonl; paired differences Full2 − Full on the shared (layout, k) (k = 0, 1, 2; n = 336 / 144) and A0-2 − A0 (k = 0; n = 112 / 48) with the parent-cluster bootstrap of `agent12_stats` (B = 2000, seed 20261011); the plan picks of Full2; wrong-object acts (`acted_on_wrong`) per step; the stores' `YesNoCheck.no_given_right|camera=wrist`, `Act.success|conclusion=infeasible,*`, `Reliability.weight|*` and `YesNoCheck.yes_given_wrong|*` entries; retired exemplars. The living-room gates G-1 … G-6 are not re-judged on Full2 (they were declared for Full); G-2's quantities are reported as observations.

**Predictions (a miss is a miss).**
- P1. Full2 chooses a preparation plan in ≥ 10 % of scene 1's states (Full: 0 %; the offline counterfactual on k = 0: 30 / 112).
- P2. Full2 − Full ≥ +0.05 in scene 1 (point estimate; the counterfactual said +0.10 on k = 0; the noise floor δ = 0.089 makes the interval wide) and ≥ 0.00 in scene 2.
- P3. In scene 1 the learned `YesNoCheck.no_given_right|camera=wrist` of Full2 lies in [0.05, 0.25] with n > N0 + 20 (the chain learned 0.012 against a truth of 0.137).
- P4. In both scenes no `Reliability.weight` or `YesNoCheck.yes_given_wrong` entry of Full2 has n > N0, and an `Act.success|conclusion=infeasible,*` entry exists with n > N0.
- P5. |Full2 − A0-2| ≤ 0.05 on k = 0 in scene 2 (the chain's Full − A0 = −0.083; the handler's share of the loss came with infeasible grasps).
- P6. Wrong-object acts stay ≤ 1 % of Full2's steps in scene 1 (3 / 336 in Full) and no exemplar is retired in either scene.

**Reading.** Full2 and A0-2 are a dated addition to the results document, beside Full and A0, never in their place; the counterfactual of the review stays an estimate. The kitchen asking rule (the user's decision 2, PROJECT.md D34) is not part of this amendment and does not change Full2.

## Amendment A-2 — commit 5 (the blocked remedies chosen by their entries, A's review R-5) and the arm Full3 (Agent A, 2026-10-15 18:43 CDT; dated, below the frozen text)

**Authority.** The user's decision of 2026-10-15 ≈ 18:30 CDT on A's re-run report (results document §10: Full2 − A0-2 = −0.045 / −0.063 on k = 0, the recovery handlers a net loss after commit 4): "跑吧" — the handler path (R-5) as commit 5 with a new arm, over the kitchen-first alternative A recommended. Written before any state of the new arm ran; the earlier arms' rows stay as they are and are reported first.

**What changed (commit 5, branch `a/commit5`, ledger `.superpowers/sdd/2026-10-15-agent-v12-commit5/progress.md`).**
- Diagnosis (read-only, the rows of Full2 / A0-2 / Full / A0, `diag_handlers.py` and `diag2.py` in the ledger directory): every handler loss on k = 0 (7 of scene 1's 9 handler differences, 1 in scene 2) was a blocked act that A0-2 placed after v1.1's remedy (the blocked neighbours' marked check, then the leaders-only retry) and that Full2 lost after relocating the nearest blocker to P first (the target's grasp then failed: grasp_plan, grasp_exec, lift). Blocked steps by remedy — scene 1: relocation 17 of 54 placed (0.31, Full2), check 12 of 21 (0.57, A0-2); scene 2: 8 of 12 against 5 of 5. `blocked` (R-26) is an identity signal — an alternative of a contested neighbour would take another grasp or none — and the loop treated it as a physical block (relocate first, unconditionally).
- The fix (spec §2.2's own sentence, "which handler is tried first after σ is learned from the handlers' entries"): `verify_then_retry` becomes a named skill with its own entry; after `blocked` the loop ranks the two remedies by the rule of §3 on their entries at σ — success within ε, then expected questions (none for either), then expected time (the check's declared 1.2 s per neighbour; the relocation's measured seconds, declared 16 s = the chain's relocation median before a run's first) — and the chosen remedy's entry learns from the act that follows it. Both priors 0.5 (declared uninformative, as commit 2 declared the handlers'): at the prior the check runs first; the relocation runs where the memory has seen the check fail at σ (p < 0.48, two failures from the prior). The choice is recorded agent-visibly (`actions[i].handler_choice`: σ, both candidates' p / n / time, the chosen; the episode row's `remedies`). `reperceive_then_grasp` after `no_hold` or a lost hold is unchanged (no paired loss in the rows; ledger ruling 2). Recovery off: the v1.1 path exactly, the neighbours' check dispatched through the registry (ledger ruling 3).
- Tests: 6 new (`tests/test_agent_commit5.py`, watched to fail first); two old expectations changed (the registry's skill tuple; the commit-2 relocation test pre-loads the check's failures); fast suite 480 passed / 54 skipped.
- Module version of the new arm: **`727ba304e914`** (core `027d64253e12`; executor group `8a30bdc7af8d` — `agent/routines.py` is pinned in that group and gained the skill function, while every executor module proper (`scene`, `kinematics`, `collision`, `planner`, `harness`, `primitive`, `release`, `scenecfg`, `layouts`, `geometry2d`) and `agent/oracle_user.py` are byte-identical to commit 4's; perception `5508f0f5a973` unchanged). Full3 starts from a fresh store, so no read rule applies; its body stamp differs from Full2's by that one file.

**Arm (added; the frozen table above is not edited).**

| arm | k | scenes | configuration | question |
|---|---|---|---|---|
| Full3 | 3 | 2, then 1 | Full's defaults on commit 5 (`--arm B2`, plan choice by the agent, recovery on, policy d15; the default `order_seed`, so the state order equals Full2's) | the headline after the remedy choice; read beside Full2 (all k) and A0-2 (k = 0) |

A0-2 is not re-run: commit 5 changes no line that runs with `--recovery off` except the dispatch of the neighbours' check through the registry (the same calls in the same order; the commit-2 recovery-off test unchanged and green). Run by Agent A with `scripts/run_agent.py` (one Molmo client at a time; the servers as they run; no restart), `.superpowers/sdd/2026-10-15-agent-v12-commit5/run_rerun3.sh`; output directories `outputs/pilot/agent12_<scene>_Full3`; about 5 h. A driver crash stops the chain and is reported; nothing is re-run under the same name.

**Analysis (pre-declared, `.superpowers/sdd/2026-10-15-agent-v12-commit5/compare_rerun3.py`, written before the run).** Per scene: the chosen plan's truth success per state (plans.eval `success`), questions and time from plans.jsonl; paired differences Full3 − Full2 on the shared (layout, k) (k = 0, 1, 2; n = 336 / 144) and Full3 − A0-2 on k = 0 (n = 112 / 48) with the parent-cluster bootstrap of `agent12_stats` (B = 2000, seed 20261011); Full3's plan picks; the blocked steps of Full3 by chosen remedy (agent outcome and the executor's truth of the last call) beside Full2's and A0-2's; the choices per signature; the stores' `Handler.*` entries and `cost:Handler`; the `no_hold` re-perceptions and their outcomes (observation); wrong-object acts; retired exemplars (observation). The living-room gates G-1 … G-6 are not re-judged.

**Predictions (a miss is a miss).**
- Q1. The check remedy is chosen in every blocked step of scene 2 and in ≥ 60 % of scene 1's blocked steps (at the prior the check runs first; the relocation needs two failures of the check at a signature).
- Q2. Full3 − Full2 ≥ +0.02 in scene 1 and ≥ 0.00 in scene 2 (point estimates, all k; Full2's 54 relocated steps placed 0.31, the check path 0.57).
- Q3. |Full3 − A0-2| ≤ 0.03 in scene 1 and ≤ 0.05 in scene 2 on k = 0 (point; the handler loss gone, the rest the trajectory's noise: the two arms learn over different state sets).
- Q4. A `Handler.verify_then_retry.success|*` entry with n > N0 exists in both scenes; no `Handler.clear_nearest_blocker.success|*` entry has n > N0 in scene 2.
- Q5. Full3 − Full2 time per state ≤ 0 in scene 1 (point; a relocation cost 14.6 s, a check costs 1.2 s).
- Q6. Wrong-object acts ≤ 1 % of Full3's steps in scene 1 (1 of 365 in Full2).

**Reading.** Full3 is a dated addition to the results document beside Full2 and A0-2, never in their place; the value of recovery is read from Full3 − A0-2 on k = 0 and from the blocked steps by remedy; the kitchen spec takes the remedy choice as it stands or changes it there.
