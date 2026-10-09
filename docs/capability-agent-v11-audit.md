# Zero-GPU audit package v2 of the agent v1.1 data: results

Computed 2026-10-08 23:19 to 2026-10-09 00:25 CDT as pre-declared in [capability-agent-v11-audit-predeclaration.md](capability-agent-v11-audit-predeclaration.md) (frozen 2026-10-08 23:18 CDT, sha1 of the file, first 12 characters: 4934553bad8f; the freeze line and the ledger record it). Written by Agent B; the ledger is `.superpowers/sdd/2026-10-09-audit-v2/progress.md`, the scripts and their outputs are in that workspace (`audit_lib.py`, `item_*.py`, `k_scripts/`, `out/`). Data: the finished v1.1 runs `outputs/pilot/agent11_*` (module version 37a2cc7b249f; [results](capability-agent-v11-results.md)), read only. **Nothing here changes a number, verdict or gate of v1.1.** Readings are the pre-declaration's; where a reading rule was ambiguous the choice made is stated. Truth (the simulator's success, true poses and landings, the known-geometry outcomes of `transfer_v2`) is used only where an item says so, and only to score. Time follows D15: success and time are reported separately, means and medians side by side; λ appears only in the appendix of Section 2 and prices nothing.

Where the numbers come from. Every number below is in `out/item_<letter>.txt` (and `.json`) of the workspace unless marked "inline" (computed in the ledger's recorded one-off commands). "Replicates" means the brainstorm role's published number was reproduced within the pre-declared tolerance; every expectation of the pre-declaration was met unless a section says otherwise.

## 0. Summary

The 2026-10-08 brainstorm asked for four numbers before the kitchen engineering and the memory story are sized. On the v1.1 data:

1. **Detectability.** Of the memory classes, only the whole capability table (tool and body entries together, the B2 − B2-frozen contrast) has an effect the living room can detect, and only at k = 3: +0.054 in scene 1 against a minimum detectable effect of 0.056 at k = 1 and 0.032 at k = 3; in scene 2 +0.042 against 0.072 and 0.042 (not testable). Environment knowledge (+0.014 / −0.003 on success; 0.000 / −0.009 questions per step on the one sub-population where it can act), the body class alone (no decision reads `Act.success`), the task class (plan-level residual +0.048 / +0.029, Brier gain 0.002 / 0.001) and the typed-against-uniform update rule (0 decision flips, Brier difference 0.0001) are all "not testable on this testbed" by the pre-declared rule.
2. **Time statistic.** The two λ scripts of the 2026-10-08 brainstorm pair correctly and their numbers replicate exactly. On paired means B2 is not slower than the frozen table (−0.9 s [−2.3, +0.5] in scene 1, −0.5 s [−1.8, +0.9] in scene 2) and is faster than the fixed order (−15.0 s [−18.2, −12.0]; −8.3 s [−13.2, −3.7]), while the two arms' medians differ the other way (+8.8 s and +2.35 s; +0.3 s and +0.2 s). The pre-declared reading holds in both scenes: E-5's time clause fails on the median and not on the mean. Under D15 the arms are read separately: against the fixed order B2 is more successful in scene 2 (+0.076 [0.014, 0.139]) and faster on average in both scenes; against the frozen table B2 is more successful in scene 1 (+0.054 [0.015, 0.095]), takes the same time, and asks 0.13 more questions per episode.
3. **Content of the learned table.** The body cells have content beyond a constant in scene 1 (held-out log-loss 0.088 [0.052, 0.124] below the routine's pooled rate) and not demonstrably in scene 2; the tool entries beat their priors in both scenes but not the routine's pooled rate. The frozen arm's deficit does not come mainly from decisions the learned entries changed: of the episodes whose success differs between B2 and B2-frozen, 21 % (scene 2) and 35 % (scene 1) contain a table-caused divergence; most contain a step that started with a different status, that is a different perception, knowledge or corrector history. The "calibration improves with experience" pattern is largely what the optimistic priors and the pseudo-count produce on any order of the same outcomes (scene 1: the as-is drift gap lies inside the permutation distribution; scene 2: it exceeds it).
4. **Label-free verdicts.** The one witness the agent has that is not a simulator privilege, the wrist yes/no, agrees with the executor's stage witness in 0.78 (scene 2) and 0.58 (scene 1) of the attempts that carry both; it misses most non-placements (it says "no" on 0.24 and 0.13 of the attempts that were not placed) and says "no" on 0.18 and 0.31 of the placed ones. Ambiguous verdicts are 0.4 % and 1.3 %. The living-room verdict stack is not consistent without labels; a kitchen K0 cannot rest on a Molmo yes/no of this kind.

Also: **E-4** has no single dominant mechanism in v1.1; the only counterfactual that brings every bin within 0.10 in both scenes changes the priors' level and their pooling together (a smaller pseudo-count alone fixes scene 1 and opens two new failing bins in scene 2; a corrected level alone fixes scene 2 and leaves two bins in scene 1). The **reactive rule** (relocate the nearer neighbour when grasp planning fails) captures 95 % of the oracle's gain over the direct plan in scene 1 and 72 % in scene 2. The **false-refusal predictor** reaches a leave-one-parent-out AUC of 0.70, at the pre-declared "keep the line" threshold. The **neighbour bias** of B2's planning world is +9.6 mm in both scenes, as in v1. The **re-planning replay** reproduced the logged planner verdict in all 334 scene-1 and 144 scene-2 direct calls; with the neighbours at their true positions the planner's false-rejection rate falls from 0.270 to 0.042 and its false-acceptance rate from 0.111 to 0.033; a 32-particle feasibility probability predicts the known-geometry feasibility of the rejected calls with AUC 0.87 against 0.70 for the single-point predictor; and once the neighbour bias is removed the remaining false rejections are not predictable (AUC 0.49). By the pre-declared readings, false rejections are mostly computable, and body capability in this task family is a computed check plus a constant. The **stamps** predict what transfers across the three perception pipelines in scene 1 (8 of 9 quantities, above the random-label null) and not distinguishably in scene 2.

## 1. Item A: power table and per-class effect prediction

B2 against each k = 1 arm on the k = 0 pairs; success per plan (evaluation-only). sd is the paired-difference standard deviation (ddof 1; the population form in brackets where a role used it). hw95 = 1.96·sd/√n at the arm's n; MDE80 = 2.8·sd/√n at the arm's n and at the k = 3 n (432 / 1008).

| scene | arm | n | B2 | arm | diff [95 % CI] | b / c | disc. | sd | hw95 | MDE80 (k = 1) | MDE80 (k = 3) | per-state diff / MDE80 | direct-only diff / disc. |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2 | B2-noask | 144 | 0.861 | 0.583 | +0.278 [0.173, 0.396] | 45 / 5 | 0.347 | 0.521 | 0.085 | 0.122 | 0.070 | +0.278 / 0.137 | +0.125 / 0.167 |
| 2 | B2-noobserve | 144 | 0.861 | 0.833 | +0.028 [−0.021, 0.083] | 9 / 5 | 0.097 | 0.312 | 0.051 | 0.073 | 0.042 | +0.028 / 0.073 | +0.021 / 0.021 |
| 2 | B2-noverify | 144 | 0.861 | 0.819 | +0.042 [−0.014, 0.090] | 10 / 4 | 0.097 | 0.310 | 0.051 | 0.072 | 0.042 | +0.042 / 0.072 | 0.000 / 0.000 |
| 2 | B2-fixed | 144 | 0.861 | 0.785 | +0.076 [0.014, 0.139] | 16 / 5 | 0.146 | 0.375 | 0.061 | 0.088 | 0.051 | +0.076 / 0.084 | +0.021 / 0.021 |
| 2 | B2-frozen | 144 | 0.861 | 0.819 | +0.042 [−0.014, 0.090] | 10 / 4 | 0.097 | 0.310 (0.309) | 0.051 | 0.072 | 0.042 | +0.042 / 0.072 | 0.000 / 0.000 |
| 2 | B2-noproactive | 144 | 0.861 | 0.847 | +0.014 [−0.035, 0.056] | 7 / 5 | 0.083 | 0.289 | 0.047 | 0.068 | 0.039 | +0.014 / 0.068 | 0.000 / 0.000 |
| 1 | B2-noask | 336 | 0.673 | 0.286 | +0.387 [0.336, 0.435] | 132 / 2 | 0.399 | 0.500 | 0.053 | 0.076 | 0.044 | +0.387 / 0.069 | +0.143 / 0.143 |
| 1 | B2-noobserve | 336 | 0.673 | 0.682 | −0.009 [−0.033, 0.012] | 6 / 9 | 0.045 | 0.211 | 0.023 | 0.032 | 0.019 | −0.009 / 0.032 | −0.009 / 0.009 |
| 1 | B2-noverify | 336 | 0.673 | 0.673 | 0.000 [−0.030, 0.027] | 10 / 10 | 0.060 | 0.244 | 0.026 | 0.037 | 0.022 | 0.000 / 0.037 | 0.000 / 0.018 |
| 1 | B2-fixed | 336 | 0.673 | 0.637 | +0.036 [−0.015, 0.086] | 35 / 23 | 0.173 | 0.415 | 0.044 | 0.063 | 0.037 | +0.036 / 0.067 | 0.000 / 0.018 |
| 1 | B2-frozen | 336 | 0.673 | 0.619 | +0.054 [0.015, 0.095] | 32 / 14 | 0.137 | 0.367 (0.366) | 0.039 | 0.056 | 0.032 | +0.054 / 0.056 | +0.009 / 0.027 |
| 1 | B2-noproactive | 336 | 0.673 | 0.676 | −0.003 [−0.027, 0.027] | 8 / 9 | 0.051 | 0.225 | 0.024 | 0.034 | 0.020 | −0.003 / 0.035 | +0.009 / 0.009 |

Pairs needed at 80 % power for an effect of 0.02 / 0.03 / 0.05 (B2-frozen's sd): 2635 / 1172 / 422 in scene 1, 1885 / 838 / 302 in scene 2. **Replicates** the 2026-10-08 record (R's `mde_ablation.txt`, M's `mde.py`, `r2_calcs.txt`): scene 1 B2-frozen diff 0.054, discordance 0.137, sd 0.366, hw95 0.039, MDE80 0.056 (0.032 at 1008); scene 2 0.042, 0.097, 0.309, 0.050, 0.072.

**E's natural metric** (questions per step and the share of steps confirmed at the start; B2 against B2-noproactive on their common k = 0 steps). All k = 0 steps: scene 2 (227 steps) 0.238 against 0.220 questions per step, +0.018 [−0.004, +0.043]; scene 1 (516) 0.426 against 0.434, −0.008 [−0.020, +0.004]. The sub-population where a shape-bin binding can act, the confusable pair whose names carry different bins (ketchup tall, tomato sauce medium): scene 2, 70 steps (both names called), 0.329 against 0.329, 0.000 [−0.067, +0.068], sd 0.241, MDE80 0.081 at that n; confirmed at the start 0.657 against 0.629. Scene 1, 112 steps (tomato sauce only, as a relocated neighbour; ketchup is never called at k = 0), 0.839 against 0.848, −0.009 [−0.027, 0.000], sd 0.094, MDE80 0.025 at that n (0.014 at three times it); confirmed at the start 0.152 in both arms. The bindings change almost no step's starting status in either arm, because the in-loop answers create the same bindings in the arm without proactive clarification.

**Per-class testability** (pre-declared rule: predicted |effect| at least MDE80 at the arm's n → testable at k = 1; at the k = 3 n → testable at k = 3; else not testable):

| class | predicted effect in the living room | scene 2 | scene 1 |
|---|---|---|---|
| T + B (the table; B2 − B2-frozen) | +0.042 / +0.054 | not testable (0.0417 against 0.0418 at k = 3) | testable at k = 3 (0.054 against 0.032; at k = 1 0.056) |
| B alone, decision level | 0: no branch of `decide.py` reads `Act.success` | not testable as a decision quantity | not testable as a decision quantity |
| T alone | the part of the frozen effect that decisions explain: 21 % / 35 % of the success-differing episodes (Section 6) | not testable | not testable |
| E, success | +0.014 / −0.003 | not testable (0.068 / 0.039) | not testable (0.034 / 0.020) |
| E, natural metric | 0.000 / −0.009 questions per step | not testable (0.081 / 0.047) | not testable (0.025 / 0.014) |
| P | plan-level residual +0.029 / +0.048, Brier gain 0.0008 / 0.0023 (Section 11) | empty by the CR rule | empty by the CR rule |

## 2. Item B: paired means and medians; the λ appendix; the two λ scripts

B2 against each k = 1 arm on the k = 0 pairs. "time" is the total time per episode (`plans.jsonl` `time_s`, the executor's seconds included); "agent" is the agent's charged time (every action's cost except the executor's, plus the pre-checks inside an act). Mean differences with cluster-bootstrap CIs (by parent, 4000 resamples, seed 20261009); the two arms' medians beside them. Full table with M's normal CIs, the medians of the paired differences and the sweep arms: `out/item_B.txt`.

| scene | arm | success: mean diff [CI] | total time: mean diff [CI] (s) | medians B2 / arm (s) | agent time: mean diff [CI] (s) | medians B2 / arm (s) | questions: mean diff [CI] |
|---|---|---|---|---|---|---|---|
| 2 | B2-frozen | +0.042 [−0.014, 0.090] | −0.48 [−1.82, +0.87] | 30.175 / 29.850 | −0.58 [−1.70, +0.57] | 0.3 / 0.3 | +0.049 [0.021, 0.083] |
| 2 | B2-fixed | +0.076 [0.014, 0.139] | −8.27 [−13.19, −3.74] | 30.175 / 29.975 | −8.27 [−13.20, −3.76] | 0.3 / 0.3 | +0.035 [−0.007, 0.076] |
| 2 | B2-noproactive | +0.014 [−0.035, 0.056] | −0.05 [−1.25, +1.23] | 30.175 / 30.075 | +0.01 [−1.08, +1.23] | 0.3 / 0.3 | +0.028 [−0.007, 0.069] |
| 2 | B2-noobserve | +0.028 [−0.021, 0.083] | +1.07 [−0.48, +2.71] | 30.175 / 30.000 | +0.22 [−1.03, +1.60] | 0.3 / 0.3 | −0.007 [−0.042, 0.035] |
| 2 | B2-noverify | +0.042 [−0.014, 0.090] | −0.33 [−1.05, +0.38] | 30.175 / 29.900 | −0.39 [−1.15, +0.37] | 0.3 / 0.3 | +0.007 [−0.014, 0.028] |
| 2 | B2-noask | +0.278 [0.173, 0.396] | +18.65 [13.32, 24.59] | 30.175 / 15.275 | +11.17 [7.42, 15.47] | 0.3 / 0.3 | +0.375 [0.257, 0.507] |
| 1 | B2-frozen | +0.054 [0.015, 0.095] | −0.91 [−2.35, +0.48] | 46.500 / 37.725 | +0.31 [−0.99, +1.53] | 30.6 / 10.65 | +0.128 [0.089, 0.167] |
| 1 | B2-fixed | +0.036 [−0.015, 0.086] | −15.01 [−18.23, −11.98] | 46.500 / 44.150 | −13.30 [−16.19, −10.55] | 30.6 / 8.9 | +0.131 [0.089, 0.176] |
| 1 | B2-noproactive | −0.003 [−0.027, 0.027] | −0.81 [−1.55, −0.14] | 46.500 / 46.450 | −0.57 [−1.13, −0.08] | 30.6 / 30.6 | −0.012 [−0.030, 0.006] |
| 1 | B2-noobserve | −0.009 [−0.033, 0.012] | +0.37 [−0.57, +1.23] | 46.500 / 43.850 | −0.07 [−0.69, +0.51] | 30.6 / 30.3 | −0.012 [−0.033, 0.009] |
| 1 | B2-noverify | 0.000 [−0.030, 0.027] | −0.20 [−1.03, +0.58] | 46.500 / 46.400 | +0.05 [−0.61, +0.64] | 30.6 / 30.3 | −0.012 [−0.036, 0.009] |
| 1 | B2-noask | +0.387 [0.336, 0.435] | +32.09 [29.68, 34.56] | 46.500 / 1.500 | +19.74 [17.84, 21.76] | 30.6 / 1.2 | +0.658 [0.595, 0.723] |

The sweep arms (ask3, ask10, ask100 against B2): success differences within ±0.035 with CIs across zero (scene 1 ask3 −0.030 [−0.062, 0.000]); total time +10.4 / +6.7 / −23.8 s in scene 2 and +16.9 / +12.2 / −46.8 s in scene 1, which is the ask cost moved through the same number of questions.

**Pre-declared reading** (the mean total-time difference against the two arms' medians): confirmed in both scenes for both contrasts. B2 − B2-frozen: the mean's CI includes 0 (−0.91 [−2.35, +0.48] and −0.48 [−1.82, +0.87]) while B2's median is the higher one (+8.775 and +0.325 s); B2 − B2-fixed: the mean lies below 0 (−15.01 [−18.23, −11.98] and −8.27 [−13.19, −3.74]) while B2's median is the higher one (+2.35 and +0.20 s). "E-5's time clause fails on the median and not on the mean" holds for v1.1. The reading rule said "the median difference"; E-5 compares the two arms' medians, so that is the statistic used; the median of the paired differences, a different statistic, is −0.05 and −0.425 s (scene 1) and 0.000 s (scene 2): the typical paired episode is not slower under B2, and the medians separate because the 30 s question moves B2's distribution where the fixed order's and the frozen table's are flat.

**The two λ scripts** (A-0018). `work_M/lambda_value.py`: pairs on (layout_id, k, plan) restricted to k = 0 through `plans.jsonl`; success from `plans.eval.jsonl` (evaluation-only); time from `plans.jsonl` `time_s` (the total time per episode); normal-approximation CIs, no clustering. `work_P/scripts/lambda_frozen.py`: the same keys and fields, restricted to the ablation's rows; cluster bootstrap by `parent_id`, 4000 resamples, seed 20261008, percentile interval by index. Both pair correctly and use the total time. **Replicates:** every published figure (M's 12 point estimates and normal CIs; P's 36 point estimates and intervals under the same seed and procedure, and the six mean time differences) within the tolerances; the v1.1 report's medians (total and agent time) are reproduced exactly.

**Appendix, λ sweep** (success − total time/λ, paired means with CIs; one success worth 60 / 150 / 300 / 1000 s; D15 makes this a sensitivity table, not a reading). Scene 1: B2 − B2-frozen +0.069 [0.022, 0.121] / +0.060 [0.019, 0.104] / +0.057 [0.017, 0.099] / +0.054 [0.015, 0.096]; B2 − B2-fixed +0.286 [0.215, 0.361] / +0.136 [0.082, 0.191] / +0.086 [0.035, 0.137] / +0.051 [0.001, 0.100]; B2 − B2-noask −0.148 [−0.192, −0.106] / +0.173 [0.130, 0.215] / +0.280 [0.233, 0.325] / +0.355 [0.305, 0.403]; B2 − B2-noproactive +0.010 / +0.002 / −0.000 / −0.002, all across zero. Scene 2: B2 − B2-frozen +0.050 [−0.006, 0.097] / +0.045 [−0.008, 0.092] / +0.043 [−0.010, 0.091] / +0.042 [−0.013, 0.091]; B2 − B2-fixed +0.214 [0.115, 0.315] / +0.131 [0.063, 0.200] / +0.104 [0.042, 0.167] / +0.085 [0.024, 0.146]; B2 − B2-noask −0.033 [−0.095, +0.027] / +0.153 [0.073, 0.241] / +0.216 [0.122, 0.317] / +0.259 [0.155, 0.371]. The only sign change inside the sweep is the question itself (B2 against B2-noask) between 60 and 150 s.

## 3. Item C: held-out log-loss against a constant; the permutation replay

B2's agent-visible update stream (869 updates in 24 keys in scene 2, 1733 in 20 keys in scene 1); keys with at least 20 updates (12 and 10; 794 and 1689 updates). Leave-one-parent-out: each update predicted by (i) the Beta posterior learned from the other parents under the run's prior and N0 = 10, (ii) the routine's pooled rate over the other parents, (iii) the prior. Mean log-loss per update; the difference (ii) − (i) with a cluster-bootstrap CI by parent.

| scene | class | keys | updates | log-loss learned / constant / prior | constant − learned [CI] | prior − learned [CI] | reading |
|---|---|---|---|---|---|---|---|
| 2 | T | 2 | 131 | 0.650 / 0.659 / 0.841 | +0.009 [−0.025, +0.030] | +0.192 [0.105, 0.323] | no content beyond a constant demonstrated |
| 2 | B | 10 | 663 | 0.245 / 0.264 / 0.272 | +0.019 [−0.015, +0.057] | +0.027 [−0.007, +0.062] | no content beyond a constant demonstrated |
| 1 | T | 2 | 127 | 0.362 / 0.362 / 0.420 | −0.000 [−0.017, +0.018] | +0.058 [0.002, 0.110] | no content beyond a constant demonstrated |
| 1 | B | 8 | 1562 | 0.414 / 0.503 / 0.526 | +0.088 [0.052, 0.124] | +0.112 [0.062, 0.162] | **has content** beyond the routine constant |

Per key (`out/item_C.txt`): the content of the body class sits in the cells the constant misses most, `blocked, flat` (realised 0.17 and 0.35; constant − learned +0.818 [0.218, 1.233] and +0.972 [0.534, 1.687]) and in scene 1 `near, medium` (+0.082 [0.030, 0.122]) and `tight, flat` (+0.261 [−0.003, 0.493]); in scene 2 three cells are worse than the constant (`near, flat` −0.095 [−0.223, −0.016], `free, medium` −0.054 [−0.145, −0.006], `tight, flat` −0.036 [−0.040, −0.027]), which is N0 = 10 pulling small cells toward a prior of 0.88. The tool keys with 20 updates are `ObserveView.available|S` in both scenes, `ObserveView.resolves|S` (scene 2, realised 0.326 against a prior of 0.86) and `VerifyMarked.resolves|all_visible=True,n_cands=2` (scene 1, 0.270 against 0.60): they beat their priors and equal the routine's pooled rate, so the tier or condition carries nothing beyond the level.

**Cross-scene** (the other scene's final table predicting this scene's big-key updates): scene 2's T updates by scene 1's table 0.651 (prior 0.841); scene 2's B updates 0.276 against the prior's 0.272, with 447 of 663 updates in cells scene 1 never saw (the tall shape bin); scene 1's T updates by scene 2's table 0.526, worse than the prior's 0.420; scene 1's B updates 0.509 against 0.526 (prior) and 0.579 (scene 2's routine constant).

**Permutation replay** (200 within-key shuffles of outcomes, the sequential Beta replayed from the priors; the replay reproduces every logged p_before to 0):

| scene | statistic | as-is | permuted mean [p5, p95] | position |
|---|---|---|---|---|
| 2 | prequential Brier | 0.0985 | 0.0980 [0.0978, 0.0982] | outside: above every permutation |
| 2 | drift gap (first third minus last third of predicted − realised) | +0.105 | +0.039 [+0.001, +0.074] | outside |
| 2 | E-4 failing bins | 1 | 2.2 [1, 3] | inside |
| 1 | prequential Brier | 0.1328 | 0.1326 [0.1325, 0.1327] | outside (share at or above 0.015) |
| 1 | drift gap | +0.062 | +0.048 [+0.020, +0.077] | inside |
| 1 | E-4 failing bins | 3 | 2.4 [1, 3.05] | inside |

Reading, as pre-declared: a drift gap of about +0.04 to +0.05 arises from the optimistic priors and N0 = 10 on any order of the same outcomes, so the v1.1 results' "the table follows the run" (Section 5, item 4) is in scene 1 explained by base rates and N0 alone, and in scene 2 only partly (the early states of that run were harder than a random order). The number of E-4 failing bins is what the base rates and N0 produce. The as-is prequential Brier is slightly above the permuted ones in both scenes: the actual order of outcomes carries non-stationarity the table does not model (reported, no claim about its source).

## 4. Item D: label-free verdict agreement (the living-room K0)

Witnesses in the final verdict's evidence: W_stage = `physical.placed` (the executor's stage checks; a simulator privilege), W_wrist = the wrist yes/no (Molmo; weight 0 in the runs, recorded), W_identity = status confirmed before acting. Ambiguity = share of executed attempts with an ambiguous final verdict. Truth (`call_success`) is evaluation-only.

| scene | arms | executed attempts | ambiguous | W_stage against W_wrist: n, agreement | P(yes given placed) | P(no given not placed) | against truth: stage / wrist / final verdict |
|---|---|---|---|---|---|---|---|
| 2 | B2 | 672 | 3 (0.004) | 302, 0.775 | 0.823 | 0.240 (6 of 25) | 0.999 / 0.772 / 0.993 |
| 2 | nine k = 1 arms | 1909 | 15 (0.008) | 848, 0.764 | 0.832 | 0.272 | 0.996 / 0.757 / 0.984 |
| 1 | B2 | 1568 | 20 (0.013) | 1461, 0.580 | 0.691 | 0.134 (39 of 292) | 1.000 / 0.580 / 0.972 |
| 1 | nine k = 1 arms | 4311 | 70 (0.016) | 3999, 0.600 | 0.711 | 0.171 | 1.000 / 0.600 / 0.975 |

Reading (K0's thresholds taken as written): agreement below 0.9 in every row, ambiguity below 0.2 in every row; the disagreeing witness is the wrist yes/no, which says "no" on 0.18 to 0.31 of the placed attempts and "yes" on 0.73 to 0.87 of the attempts that were not placed. The final verdict's accuracy against truth (0.97 to 0.99) is the stage witness's; the identity witness (status confirmed) was right on 624 of 664 and 1250 of 1520 confirmed attempts (the remainder are the physically failed ones, not identity errors). Expected, since the false-"no" rates were measured in the v1.1 results (0.182, 0.272); new here is the low detection of non-placements. For the kitchen: a yes/no from the wrist camera of this kind is not a second witness; the pre-declared K0 design (W1 the hand's displacement along the axis while holding the handle, W2 a depth registration of the opening) must not reuse it.

## 5. Item E: E-4 over-prediction, which mechanism

The replay reproduces the logged p_before of every update (max difference 0). Counterfactuals on B2's update stream; bins with n ≥ 20; a bin fails when |predicted − realised| > 0.10.

| counterfactual | scene 2: Brier, bins, failing | scene 1: Brier, bins, failing |
|---|---|---|
| as-is (priors_v1, N0 = 10) | 0.0985, 5, 1 (0.5–0.6: n 26, +0.302) | 0.1328, 7, 3 (0.3: +0.119; 0.4: +0.147; 0.5: +0.173) |
| M3: N0 = 2, same priors | 0.0936, 6, 2 (0.2: n 23, −0.120; 0.6: n 24, +0.106) | 0.1295, 9, 0 |
| M3': N0 = 1 | 0.0936, 6, 2 (0.2: −0.113; 0.6: +0.109) | 0.1297, 9, 0 |
| M1: prior = each prior row's pooled realised rate (level fixed, pooling kept) | 0.0894, 6, 0 | 0.1275, 8, 2 (0.3: n 29, +0.224; 0.5: n 65, +0.107) |
| M1 + M2: prior = each cell's realised rate (level and pooling fixed) | 0.0829, 5, 0 | 0.1241, 9, 0 |
| diagnostic: without `ObserveView.resolves` | 0.0852, 3, 0 | 0.1312, 7, 3 |
| diagnostic: `Act.success` only | 0.0636, 2, 0 | 0.1314, 6, 1 (0.5: n 58, +0.127) |
| diagnostic: resolve entries only | 0.2945, 1, 0 | 0.2705, 1, 0 |

Excess (sum of predicted − realised) inside the as-is failing bins: scene 2 `ObserveView.resolves` 4.2 over 8 updates (54 %), `VerifyMarked.resolves` 1.9 over 11 (24 %), `Act.success` 1.7 over 7 (22 %); scene 1 `Act.success` 14.6 over 110 (58 %), `VerifyMarked.resolves` 7.4 over 49 (29 %), `ObserveView.resolves` 3.4 over 7 (13 %).

**Mechanism 4.** (4a) Pooling: the single `Act.success` prior row (0.88) covers 12 cells in scene 2 with realised rates from 0.35 to 1.00 (spread 0.65) and 8 cells in scene 1 from 0.17 to 0.94 (0.77); the `ObserveView.resolves` row (0.86) covers tier C at 0.00 and tier S at 0.33 in scene 2 (0.33); the `VerifyMarked.resolves` row (0.60) covers three cells at 0.20 to 0.33 in scene 1 (0.13). (4b) Key consistency between each update's key and the conditions its action logged: scene 2, 850 of 850 matched; scene 1, 1717 of 1720 matched; the 3 mismatches are `Act.success` updates whose `clearance_bin` is the acted candidate's while the step's is the target's, on three of the five wrong-target steps (`swap-2027-006A-2-direct-0`, `standard-2026-032B-0-prep_o1-0`, `standard-2026-016A-1-prep_o2-0`): the key describes the object acted on, which is the intended behaviour, not a defect.

**Reading rule applied** (the single counterfactual that brings every bin within 0.10 in both scenes without raising Brier by more than 0.005): M3 and M3' fail scene 2 (two new failing bins: the 0.2 bin under-predicts once the resolve entries adapt fast, the 0.6 bin over-predicts); M1 fails scene 1 (two bins); **only M1 + M2 qualifies**, and it changes two mechanisms. So: **no single dominant mechanism in v1.1**, as the 2026-10-07 record's F7 found for v1; the priors' level and their pooling over conditions must both change, and a smaller pseudo-count alone trades one scene's failure for the other's. The condition-key misalignment mechanism is absent (4b), and the pooling spreads of (4a) are the measured size of mechanism 2. This closes the E-4 offline check of B-0015 (`PROJECT.md` Section 6.4).

## 6. Item F: frozen-arm decision audit

B2 against B2-frozen on their common k = 0 steps (224 in scene 2, 484 in scene 1). The divergence of a step is the first action index at which the routine or its parameters differ. Classes: (i) same starting status and candidate count, divergence at the first action (the table decided; by the code fact only a tool entry can); (ii) a different `status_home` or `n_cands_home` at the step's start (perception, knowledge or corrector history); (iii) the same first action, divergence later (cascade); (iv) none.

| scene | common steps | (i) table | (ii) start differs | (iii) cascade | (iv) none | first divergent pairs (B2 → frozen) |
|---|---|---|---|---|---|---|
| 2 | 224 | 31 | 18 | 3 | 172 | (i) AskUser → ObserveView 28, VerifyMarked → ObserveView 3; (ii) AskUser → ObserveView 16 |
| 1 | 484 | 138 | 69 | 13 | 264 | (i) AskUser → ObserveView 88, AskUser → VerifyMarked 49; (ii) AskUser → ObserveView 58, AskUser → VerifyMarked 6 |

Every class-(i) divergence is B2 asking where the frozen table takes a view (prior p_r 0.654, score 0.101 against the question's 0.023) or a marked check (prior 0.54, score 0.20): the learned `ObserveView.resolves` and `VerifyMarked.resolves` entries fell below the question's score, as the v1.1 results describe. Episodes whose success differs between the arms: 14 in scene 2 (B2 better in 10) and 46 in scene 1 (B2 better in 32). Of these, the share containing a class-(i) divergence is **3 of 14 (0.21)** and **16 of 46 (0.35)**; 6 and 25 contain a class-(ii) divergence, 1 and 4 a cascade, 10 and 45 any divergence.

Reading (pre-declared): below 0.5 in both scenes, so **the frozen arm's deficit arises mainly outside the decision rule**: in steps that began with a different belief, that is from the two runs' different knowledge, corrector and perception histories (the frozen arm learned bindings and the corrector over its own k = 0 order; B2 over all k), and from the frozen arm's extra views and checks changing later perception. The inference that the +0.054 is "the tool entries' learning" (the 2026-10-08 record's N4) is **not supported** as a decision-level statement; item A's T-alone prediction is marked unreliable, and the class-(i) share bounds what a decision-only ablation of the tool entries could show at 0.2 to 0.35 of the frozen effect.

## 7. Item G: question drift and the question's precision

Questions per episode, mean total time and agent-side success in the first and last third of the chain order (k = 0 states):

| scene | arm | first third (q/ep, time, success_agent) | last third |
|---|---|---|---|
| 2 | B2 | 0.292, 31.3 s, 0.833 | 0.458, 37.9 s, 0.938 |
| 2 | B2-frozen | 0.271, 32.3 s, 0.750 | 0.333, 35.9 s, 0.854 |
| 2 | B2-noproactive | 0.292, 33.3 s, 0.833 | 0.354, 33.8 s, 0.854 |
| 1 | B2 | 0.616, 40.2 s, 0.679 | 0.768, 42.7 s, 0.652 |
| 1 | B2-frozen | 0.491, 39.3 s, 0.589 | 0.562, 42.7 s, 0.580 |
| 1 | B2-noproactive | 0.589, 38.7 s, 0.625 | 0.768, 44.1 s, 0.670 |

**Replicates** M's `q_drift.py` (0.62 → 0.77, 0.29 → 0.46; frozen 0.49 → 0.56, 0.27 → 0.33). Reading (a): B2's questions rise in both scenes and the frozen arm's rise by less, so learning moved the policy toward asking, the direction D15 counts against a memory; the arm without proactive clarification rises as much as B2 in scene 1, so part of the rise is the order of the states, as M's second round said.

Precision of the question (evaluation-only landing of the home leader): scene 2, the leader was already on the target in 0.653 of contested and 0.923 of unverified steps; of the 121 steps whose first action was a question about the target, 90 (0.744) asked about a leader that was already right (contested 50 of 78 = 0.641, unverified 40 of 43 = 0.930). Scene 1: 0.815 and 0.979 by status; 544 of 642 first-action questions (0.847) confirmed an already right leader (409 of 504 = 0.812, 135 of 138 = 0.978). **Replicates** R's `lambda_replay.txt` exactly. Reading (b): the confirming share is 0.847 in scene 1, at least 0.8, so the requirement "v1.2 must learn `GroundHome.right` from the answers" is carried (the prior 0.30 for a doubt against a realised 0.81 to 0.98 is the whole reason the question's score is positive at every ask cost).

## 8. Item H: tool axis, keep / relearn by stamp against a random-label null

B0, B1 and B2 as three perception pipelines on the same states. Quantities with at least 20 cases in all three arms: body-class = `Act.success` realised rate per (clearance, shape) cell on direct first attempts whose target was on its own body (evaluation-only filter) and P(success given the planner's verdict); tool-class = P(home leader on the target given the target's name). Stamp: body keeps (B0's and B1's rates inside B2's 95 % Wilson interval), tool relearns (outside).

Scene 1 (9 quantities, 6 keep, 3 relearn): all four body cells transfer (`blocked, flat` 0.121 / 0.113 / 0.227 [0.101, 0.434]; `free, flat` 0.877 / 0.907 / 0.857; `near, flat` 0.730 / 0.697 / 0.701; `tight, flat` 0.390 / 0.440 / 0.327); P(success given verdict rejected) 0 in all arms transfers; P(success given verdict ok) 0.933 / 0.921 / 0.957 [0.922, 0.976] does not (B1 just outside); the three names do not transfer (alphabet soup 0.470 / 0.719 / 0.906; cream cheese 0.975 / 0.945 / 0.978 [0.966, 0.986]; tomato sauce 0.735 / 0.539 / 0.851). **Score 0.889** (8 of 9); random-label null mean 0.512, 95th percentile 0.667, maximum 0.889 → **the stamps predict transfer on the tool axis in scene 1.** Scene 2 (9 quantities, 2 keep, 7 relearn): `near, tall` transfers (0.857 / 0.938 / 0.934), P(success given ok) does not (0.921 / 0.984 / 0.978 [0.936, 0.992]); of the seven names, four do not transfer (alphabet soup 0.146 / 0.333 / 0.896, butter 0.309 / 0.983 / 0.779, milk, tomato sauce 0.250 / 0.458 / 0.562) and three do because the rates are saturated in every arm (cream cheese 1.000, ketchup 0.954 / 0.948 / 0.982, orange juice 0.977 / 1.000 / 1.000). Score 0.556; null 95th percentile 0.778 → **not distinguishable from random labelling in scene 2**, with nine quantities, three of them uninformative.

From the re-run `tool_axis.py` (Section 11): the post-pass residual P(success given verdict ok) is 0.933 / 0.921 / 0.952 in scene 1 (within 0.05 across the arms) while the verdicts' error rates differ (false rejection against known geometry 0.44 / 0.39 / 0.27; pass but infeasible 0.157 / 0.132 / 0.104), so the body / tool split holds operationally in scene 1 by the pre-declared rule; in scene 2 the residuals are 0.921 / 0.984 / 0.978 (spread 0.063; B0 has 114 cases), outside 0.05. The cross-arm false-refusal predictor (`xtool.py`) transfers: trained on B0 + B1 and tested on B2, AUC 0.798; B2 → B1 0.777; B2 → B0 0.881.

## 9. Item I: uniform-rule offline replay

Of the five differences between the typed and the uniform update rule (`r2_M.md` Section 3), the v1.1 data can replay (i) weight 1 on every update; (iv) is bounded by B2-noproactive (items A and B); (ii), (iii) and (v) are not replayable, so this item bounds C3's distinguishing power from below. Update weights in the stream: scene 2 850 at 1.0 and 19 at 0.8; scene 1 1721 and 12. Prediction level: prequential Brier 0.0985 against 0.0984 (scene 2) and 0.1328 against 0.1328 (scene 1); the E-4 failing bins are the same; the largest final-table difference is 0.014 (`ObserveView.right|S`, 0.882 against 0.896). Decision proxy at every doubt step's first action (150 and 687 doubts; the three candidates' scores recomputed under the as-is and the weight-1 table states at that moment, the marked check's live-candidate count taken from the marked letters or the check's own record, the first view's tier S): the as-is recomputation contains the logged first routine in 150 of 150 and 686 of 687 steps; **0 unambiguous flips** between the two tables in either scene (67 scene-2 steps depend on the unlogged `all_visible`, none of them flips under any assignment that is consistent in both tables).

Reading (pre-declared): flips below 1 % and |ΔBrier| below 0.005 in both scenes → **on v1.1 data the typed and the uniform update rules are indistinguishable at the prediction and the decision level; C3 is not testable at k = 1 in the living room**, and the part of the uniform rule that the data cannot replay (one N0 against event-redefined priors, a version lock against stamps, geometric guards) is where any difference would have to come from.

## 10. Item J: re-planning replay (1b) and the particle check (T-X1)

Run through `pilot/run.sh python item_J_replan.py` (the pilot's own planner on the CPU, JAX on CPU; an EGL context on GPU 1 and no GPU compute). Calls: the first executed attempt of every direct episode of B2 with an executed act, 334 in scene 1 and 144 in scene 2 (81 and 3 of them are the `-r` attempts that re-planned without hypotheses after the first act was blocked); the planning world rebuilt from the logged `plan_poses` and `pre_q`, the executor's rollout run with the run's own seed. Outputs `out/item_J_scene{1,2}.json`, `out/item_J_scene1_variants.json`, `out/item_J.txt`.

**Step 0, feasibility.** The re-planned grasp verdict equals the logged one in 50 of the first 50 calls, then in **334 of 334** (scene 1) and **144 of 144** (scene 2): the planning state is reconstructable from the v1.1 logs. About 0.3 s per call; the full scene-1 run with the particle check took 5 min.

**Variants** (scene 1; the known-geometry label of `transfer_v2` is evaluation-only: a false rejection is a planner rejection of a call whose known-geometry direct plan did not fail at grasp planning, a false acceptance the converse):

| planning world | rejected | accepted | false rejections | false acceptances |
|---|---|---|---|---|
| (1) as logged | 100 | 234 | 27 of 100 = 0.270 | 26 of 234 = 0.111 |
| (2) neighbours at their true planar positions (the upper bound of a correction) | 95 | 239 | 4 of 95 = 0.042 | 8 of 239 = 0.033 |
| (3) neighbours shifted by the mean bias vector (−9.6, −1.1) mm | 89 | 245 | 12 of 89 = 0.135 | 22 of 245 = 0.090 |

Flips from (1): to (2), 29 rejections become acceptances (26 of them truth feasible) and 24 acceptances become rejections (21 of them truth infeasible); to (3), 20 (19 feasible) and 9 (5 infeasible). Scene 2 (no known-geometry label): 10 rejections as logged; (2) and (3) each turn 2 rejections into acceptances and 3 acceptances into rejections.

Reading: the headroom that item 8 of `PROJECT.md` Section 5.3 leaves is **most of both error types of the planner**: with the neighbours where they are, the false-rejection rate falls from 0.270 to 0.042 and the false-acceptance rate from 0.111 to 0.033; the one-vector debias recovers about half of it. Of the 27 false rejections among these direct calls, 23 disappear under (2).

**Particle check** (T-X1): 32 and 16 samples per call of planar offsets drawn from the empirical error distributions of v1.1's planning poses (targets and non-acted neighbours separately, pooled over hd; evaluation-only), applied around variant (3); the share of feasible samples is the computed feasibility probability. Among the 100 as-logged rejections (27 truth feasible): AUC of p32 **0.869** (p16 0.874), Brier 0.124; the single-point predictors on the same calls: the mean collision index alone 0.768, the leave-one-parent-out logistic with the 2026-10-07 features **0.701**, Brier 0.152 (base rate 0.197). The feasible-labelled rejections have a mean p32 of 0.735, the infeasible ones 0.160; 33 rejections carry p32 ≥ 0.5. Over all 334 calls, p32's AUC for truth feasibility is 0.907, against 0.811 for the logged binary verdict and 0.863 for the debiased one.

Readings. T-X1's rule: ΔAUC = +0.168 ≥ 0.05 → **false rejections are mostly computable**: sampling the poses' uncertainty recovers what a learned reliability model was meant to learn. R-V6's rule under variant (3): 89 rejections, 12 false; the false-refusal predictor's leave-one-parent-out AUC is **0.485** (the mean collision index alone 0.598) against 0.701 as logged, and the post-pass residual is the near-constant 0.95 of Section 11 → **body capability in this task family = computed check + constant**; the learnable structure behind the 0.70 of Section 11 was the neighbour bias itself. Deviations from the pre-declaration: the particle offsets were pooled over hd (the neighbours' hd is not in `calls.eval`); the cost cap was not reached, so no subset was drawn.

## 11. Item K: the 2026-10-07 audit items on v1.1

The record's scripts, copied into `k_scripts/`, re-pointed at `agent11_` and run unchanged otherwise; outputs `out/item_K_*.txt`.

- **Protocol decomposition and the reactive rule** (`xtab.py`, `reactive.py`; per state, success evaluation-only). Scene 1 (336 states): direct 0.655, R1 (relocate the nearer neighbour when grasp planning fails) 0.899, R2 (then the other) 0.926, oracle (any of the three plans) 0.940; in the blocked band (153 states) 0.294 / 0.817 / 0.869 / 0.902 with 95 rules triggered. Scene 2 (144): 0.910 / 0.965 / 0.965 / 0.986; blocked (18) 0.444 / 0.889 / 0.889 / 0.889. R2 captures (0.926 − 0.655) / (0.940 − 0.655) = **95 %** of the oracle's gain in scene 1 and (0.965 − 0.910) / (0.986 − 0.910) = **72 %** in scene 2. Reading: the pre-declared "≥ 90 % in both scenes" is not met because of scene 2, and the "< 70 %" trigger is not met either; reported. The scene-2 remainder is three states whose direct plan failed after planning (lift or release) while a preparation plan happened to succeed; a planner-triggered rule cannot reach them. Classes of B2's failed plans (scene 1 / scene 2): physical 269 / 43 (grasp planning on the target 194 / 16, on the neighbour 50 / 8, transport planning on the neighbour 25 / 4), stopped without acting 33 / 15, ambiguous 17 / 3, wrong target 5 / 1, side effect 1 / 0; per state in scene 1's blocked band 93 states were rescued by a preparation and 15 by none.
- **Two-axis invariance** (`tool_axis.py`, `preq.py`, `xscene.py`): see Section 8 for the arms. Prequential Brier of `Act.success` under alternative keys (scene 1 / scene 2): the logged key 0.1314 / 0.0636; pooled 0.1605 / 0.0707; the planner's verdict alone 0.0444 / 0.0465; key + verdict 0.0631 / 0.0568 (P(success given ok) 0.951 / 0.960; given rejected 0 / 0). Cross-scene transfer of scene 1's final table as scene 2's prior: the logged key 0.0679 against 0.0636 fresh (worse), the verdict key 0.0370 against 0.0465 (better), key + verdict 0.0419 against 0.0568 (better). Reading: the verdict key's cross-scene Brier is not worse than the fresh table's → "transfer with the planner's verdict as key holds"; the geometric key alone does not transfer.
- **False-refusal predictability** (`reliab.py`, `lopo.py`; scene 1 B2 direct calls, 334; known-geometry label evaluation-only). 100 planner rejections, 27 of them false (truth feasible); single features: mean collision index 0.768, max 0.763, late collisions 0.733, the rest at or below 0.57; leave-one-parent-out logistic AUC **0.701** with four features (Brier 0.152 against a base rate of 0.197; the ten riskiest rejections hold 9 of the 27 errors) and 0.681 with ten. False acceptances (26 of 234 passes) are not predictable (AUC ≤ 0.65). Reading (R-V6): 0.701 is at the "keep the learn-reliability line" threshold of 0.7; kept, and marked borderline.
- **Composition residual** (`composition_residual.py`, `seq_dependence.py`; inline for the plan level). Call success by role, planner verdict ok (scene 1 / scene 2): direct 0.944 (221 of 234) / 0.978 (131 of 134), relocation 0.951 (586 of 616) / 0.966, target after a preparation 0.977 (463 of 474) / 0.968; verdict rejected: 0 in every role (a rejection is not executed). Plan level, preparation plans whose two calls were both planned feasible: scene 1, 474 plans, realised 0.977 against the composed 0.951 × 0.977 = 0.929, residual **+0.048**; Brier of the composed prediction 0.0249 against a plan-level constant's 0.0227, improvement available **0.0023**; scene 2, 248 plans, 0.964 against 0.935, +0.029, 0.0358 against 0.0350, 0.0008. Reading (T's CR rule: residual ≥ 0.05 or Brier improvement ≥ 0.01 in contexts with n ≥ 30): **neither threshold is reached in either scene; the task memory of the living-room family is empty**, as the 2026-10-07 record concluded for v1; scene 1's residual is 0.002 under the threshold, and the composed product uses in-sample rates, so the margin is not to be read as near-content. Sequence dependence: a marked check first resolved 10 of 46 (0.217) in scene 1 against a predicted 0.375, after a failed routine 3 of 7; a view first resolved 0 of 14 in scene 2 (predicted 0.438) and after a failed routine 14 of 37 (0.378, predicted 0.404).
- **Neighbour bias and closed-on-nothing** (`r2_bias_acted.py`, `r2_closed_on_nothing.py`; true poses evaluation-only). B2's non-acted working-set objects in the planning world: scene 1 mean error (+9.6, +1.1) mm, median 12.7 mm over 2881 cases (acted objects −0.6, −0.2; 1.3 mm); scene 2 (+9.6, +0.9) mm, median 11.5 mm (acted 4.1 mm); B0 and B1: 2.2 to 2.4 mm in scene 1, 4.9 to 5.4 mm in scene 2. **Replicates** v1's +9.6 / 12.7 mm; the mechanism of `PROJECT.md` Section 5.3, item 8 is present in v1.1 at the same size. Closed-on-nothing refutations in v1.1: scene 1 29 (all leaders on the target: abstained 17, failure 4, infeasible 7, success 1), scene 2 0; v1 had 29 (1 not refuted) and 1.

## 12. Item L: replications

Every expectation of the pre-declaration was reproduced within its tolerance: the power figures (A), M's twelve point estimates and normal intervals and P's thirty-six bootstrap figures and six mean time differences (B), the v1.1 report's medians of total and agent time (B), the drift and precision figures (G), the neighbour bias and the closed-on-nothing counts (K), and the 8.8 s median difference A-0018 quotes (46.500 − 37.725 = 8.775). No discrepancy with a published number was found. Four defects of this audit's own first versions were caught by these checks and fixed before any reading was taken (ledger): the agent time was first summed from the steps' total time; the E-metric testability used the arm's n; the frozen-arm class codes were mis-keyed; the marked check's candidate count is logged as a bin string.

## 13. Provenance

- Pre-declaration `docs/capability-agent-v11-audit-predeclaration.md`, frozen 2026-10-08 23:18 CDT, sha1[:12] 4934553bad8f, 126 lines; this document; the ledger `.superpowers/sdd/2026-10-09-audit-v2/progress.md`.
- Scripts (workspace): `audit_lib.py`, `item_A.py` … `item_I.py`, `item_C_lib.py`, `item_J_replan.py` (run through `pilot/run.sh python`, CPU, EGL context on GPU 1, no GPU compute), `k_scripts/` (copies of the 2026-10-07 record's scripts with the prefix and paths re-pointed; the sed edits are in the ledger). Outputs `out/`. System `python3 -I` 3.13.2, numpy 2.3.5, scipy 1.16.3.
- Data read: `outputs/pilot/agent11_scene{1,2}_{B0,B1,B2,B2-noask,B2-noobserve,B2-noverify,B2-fixed,B2-frozen,B2-noproactive,ask3,ask10,ask100}/{plans,plans.eval,steps,steps.eval,calls.eval}.jsonl` and `store/`, `outputs/pilot/transfer_v2/{plans.jsonl,layouts.json}`, `outputs/pilot/transfer_scene2/layouts.json`, `pilot/cap_pilot/agent/priors_v1.json`; nothing under `outputs/pilot/agent11_*` was written.
- Code read for the definitions (not run except through item J): `pilot/cap_pilot/agent/{decide,capability,loop,routines}.py`, `pilot/cap_pilot/{primitive,perception,harness,observe}.py`, `pilot/scripts/run_agent.py`, `pilot/run.sh`.
- Related: the v1.1 results (`capability-agent-v11-results.md`), the 2026-10-07 and 2026-10-08 brainstorm records, `PROJECT.md` Sections 4 (D14–D18), 5.3, 6.4, 6.8.
