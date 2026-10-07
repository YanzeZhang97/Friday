# Capability-aware agent v1: results

Executed 2026-10-04 to 2026-10-06 as pre-declared in [capability-agent-predeclaration.md](capability-agent-predeclaration.md), which was frozen on 2026-10-04 after the two-state smoke runs and before the first full run. Design: [2026-10-03-agent-v1-design.md](superpowers/specs/2026-10-03-agent-v1-design.md), Section 9 as amended at execution; section numbers below are the design's unless named otherwise. The agent keeps an explicit belief over what it perceives, a capability table learned online, and an expected-value choice between a marked check (VerifyMarked), a viewpoint change (ObserveView), a question to the task giver (AskUser) and acting. It was compared, on the same states and seeds, with the ASPIRE-style baseline (B0: text grounding, one shot), the better grounding alone (B1: hybrid grounding, one shot), a repeat of itself (B2rep, the noise floor) and six ablations, and its ask cost was swept, in both LIBERO living-room scenes. Question (the pre-declaration's): whether the agent puts the named object on its own body and raises plan success over B0 by more than the run-to-run noise in both scenes, at a time cost its budgets bound and with a calibrated table, and what each part contributes. Code: `pilot/cap_pilot/agent/` (belief, capability table and priors, decision policy, routines, verdicts, the step loop, the store, the oracle task giver), the driver `pilot/scripts/run_agent.py`, the statistics `pilot/cap_pilot/agent_stats.py` and the report `pilot/scripts/analyze_agent.py`. Data: `outputs/pilot/agent_scene{2,1}_<arm>/`, the per-run logs `outputs/pilot/agent_scene{2,1}_<arm>.log` and the chain log `outputs/pilot/agent_chain.log`. Report: `outputs/pilot/agent_report.{md,json}`, made from `outputs/pilot/agent_runs.json`.

Where the numbers come from. Sections 2, 3, 5 and 6 copy `agent_report.json` unless a number is marked. "Derived" marks arithmetic on reported numbers. "From the rows" marks a count computed for this document from the runs' own tables (`steps.jsonl`, `steps.eval.jsonl`, `plans.eval.jsonl`, `meta.json`, the store files) by a scratch analysis outside the repository that reads the same files as the report. The offline yes/no re-scoring (Section 7, item 2) is such an analysis; it rebuilds every final verdict from its logged evidence with the pilot's own `verify.verdict_from`. Section 1's numbers come from `meta.json`, the logs and the rows.

## 1. What was run

**States, episodes, steps.** Scene 2: the 48 layouts (24 parents) of `outputs/pilot/transfer_scene2`. Scene 1: the 112 layouts (56 parents) of `outputs/pilot/transfer_v2`. A state is a layout and one perturbation k (`perturb_layout`, robot at home). An episode is one plan branch of a state (`direct`, `prep_o1`, `prep_o2`). A step is one executor call inside an episode; a plan with a preparation has up to two. B0, B1, B2 and B2rep ran at k = 3 (all three perturbations): 144 states and 432 episodes in scene 2, 336 and 1008 in scene 1. The six ablations and the three sweep runs ran at k = 1, the first perturbation (k = 0) only: 48 states and 144 episodes in scene 2, 112 and 336 in scene 1. No state was invalid in any run; every log ends with "done ... invalid states 0".

| scene | arm | k | ask cost (s) | states | episodes | steps | executed attempts | started (`meta.json`) | wall (s) | per state (s, derived) |
|---|---|---|---|---|---|---|---|---|---|---|
| 2 | B0 | 3 | 30 | 144 | 432 | 612 | 612 | 2026-10-04 20:08:46 | 2972 | 20.6 |
| 2 | B1 | 3 | 30 | 144 | 432 | 649 | 649 | 2026-10-04 20:58:31 | 4929 | 34.2 |
| 2 | B2 | 3 | 30 | 144 | 432 | 683 | 683 | 2026-10-04 22:20:52 | 7497 | 52.1 |
| 2 | B2rep | 3 | 30 | 144 | 432 | 683 | 683 | 2026-10-05 00:26:02 | 6508 | 45.2 |
| 2 | B2-noask | 1 | 30 | 48 | 144 | 199 | 151 | 2026-10-05 02:14:43 | 1532 | 31.9 |
| 2 | B2-noobserve | 1 | 30 | 48 | 144 | 223 | 223 | 2026-10-05 02:40:27 | 1920 | 40.0 |
| 2 | B2-noverify | 1 | 30 | 48 | 144 | 224 | 228 | 2026-10-05 03:12:40 | 1978 | 41.2 |
| 2 | B2-fixed | 1 | 30 | 48 | 144 | 219 | 231 | 2026-10-05 03:45:50 | 2673 | 55.7 |
| 2 | B2-frozen | 1 | 30 | 48 | 144 | 224 | 229 | 2026-10-05 04:30:36 | 2145 | 44.7 |
| 2 | B2-noproactive | 1 | 30 | 48 | 144 | 228 | 230 | 2026-10-05 05:06:33 | 2026 | 42.2 |
| 2 | ask3 | 1 | 3 | 48 | 144 | 225 | 225 | 2026-10-05 05:40:31 | 1961 | 40.9 |
| 2 | ask10 | 1 | 10 | 48 | 144 | 227 | 227 | 2026-10-05 06:13:25 | 1988 | 41.4 |
| 2 | ask100 | 1 | 100 | 48 | 144 | 224 | 228 | 2026-10-05 06:46:45 | 1996 | 41.6 |
| 1 | B0 | 3 | 30 | 336 | 1008 | 1417 | 1417 | 2026-10-05 07:20:13 | 5475 | 16.3 |
| 1 | B1 | 3 | 30 | 336 | 1008 | 1417 | 1417 | 2026-10-05 08:51:41 | 9724 | 28.9 |
| 1 | B2 | 3 | 30 | 336 | 1008 | 1577 | 1573 | 2026-10-05 11:33:56 | 16283 | 48.5 |
| 1 | B2rep | 3 | 30 | 336 | 1008 | 1577 | 1573 | 2026-10-05 16:05:32 | 16323 | 48.6 |
| 1 | B2-noask | 1 | 30 | 112 | 336 | 394 | 214 | 2026-10-05 20:37:50 | 2891 | 25.8 |
| 1 | B2-noobserve | 1 | 30 | 112 | 336 | 522 | 508 | 2026-10-05 21:26:14 | 4936 | 44.1 |
| 1 | B2-noverify | 1 | 30 | 112 | 336 | 521 | 522 | 2026-10-05 22:48:43 | 4809 | 42.9 |
| 1 | B2-fixed | 1 | 30 | 112 | 336 | 502 | 545 | 2026-10-06 00:09:07 | 8402 | 75.0 |
| 1 | B2-frozen | 1 | 30 | 112 | 336 | 497 | 532 | 2026-10-06 02:29:22 | 5564 | 49.7 |
| 1 | B2-noproactive | 1 | 30 | 112 | 336 | 523 | 525 | 2026-10-06 04:02:20 | 5034 | 44.9 |
| 1 | ask3 | 1 | 3 | 112 | 336 | 525 | 523 | 2026-10-06 05:26:27 | 4994 | 44.6 |
| 1 | ask10 | 1 | 10 | 112 | 336 | 517 | 522 | 2026-10-06 06:49:54 | 4952 | 44.2 |
| 1 | ask100 | 1 | 100 | 112 | 336 | 522 | 523 | 2026-10-06 08:12:39 | 5021 | 44.8 |

"Steps" counts the agent's step records; "executed attempts" counts the executor calls in `calls.eval.jsonl` (a step that abstains executes none, a grasp retry executes a second). "Wall" is the last progress line's total in the run's log.

**Arms** (the pre-declaration's table). B0: text grounding, one-shot perception, the current executor. B1: hybrid grounding, one shot, no doubt handling. B2: the agent of the design. B2rep: B2 again with an identical configuration. B2-noask: no in-loop AskUser (the step abstains instead; the proactive clarification stays). B2-noobserve: no ObserveView. B2-noverify: no VerifyMarked. B2-fixed: the fixed-order policy (views in family order until the status rule confirms, then AskUser, then ActRaised). B2-frozen: the capability table frozen at its priors (the corrector, the extent statistics and the bindings keep learning). B2-noproactive: no proactive clarification. ask3, ask10, ask100: B2 with the ask cost 3, 10 and 100 s. The 30 s point of the sweep is B2 on its k = 0 states.

**Configuration** (every run's `meta.json`). Order seed 0; contact closing 60; wrist yes/no weight 0.0; ask cost 30 s except in the sweep runs; plans `direct`, `prep_o1`, `prep_o2`. Every store started fresh (table, knowledge, corrector); no table was read-only and no corrector was reset. The language-prior cache `outputs/pilot/agent_language_priors.json` gave every run of a scene the same vocabulary and confusable pairs:

- scene 2: seven names (alphabet soup, butter, cream cheese box, ketchup, milk, orange juice, tomato sauce) and three pairs (butter ~ cream cheese box, ketchup ~ tomato sauce, milk ~ orange juice);
- scene 1: four names (alphabet soup, cream cheese box, ketchup, tomato sauce) and one pair (ketchup ~ tomato sauce).

**Servers.** SAM3 at http://127.0.0.1:8114 and Molmo2-8B (`allenai/Molmo2-8B`) at http://127.0.0.1:8122/v1 (`meta.json`); per the ledger, SAM3 on GPU 1 and Molmo on GPU 0, the driver on GPU 1 (`pilot/run.sh`). One run at a time, scene 2 first, by `.superpowers/sdd/2026-10-03-agent-v1/run_chain.sh`, so one Molmo client at a time.

**Time** (from the logs).

- **The chain** ran from 2026-10-04 20:08:46 (the first run's start in `meta.json`) to 2026-10-06 09:36:20 (the last run's start plus its wall time): 37.5 h (derived). The runs' wall times add up to 37.4 h: 19.4 h for the eight k = 3 runs (6.1 h in scene 2, 13.3 h in scene 1) and 18.0 h for the eighteen k = 1 runs (5.1 h and 12.9 h). The design budgeted about a day and a half for the k = 3 runs and about one more day for the k = 1 runs (Section 9.8).
- **Per state**, B2 took 52.1 s in scene 2 and 48.5 s in scene 1 (wall over states, derived), against the design's "about one minute per state".
- **Wall time is not the agent's cost.** It includes the executor's planning and simulation and the servers' calls, and it varies between identical runs: B2 and B2rep made the same decisions (Section 7, item 1) and took 7497 s and 6508 s in scene 2. The agent's charged time is reported in Section 4.

**Code.** Every run's `meta.json` records the 29 hashes of the pre-declaration's "Pinned module hashes" (module version 2c806d6c08e6; listed in Section 8), the same in all 26 runs. Rehashed at analysis time, the run version's files gave the same values (the code fix wave after the runs, snapshot final-fixwave, changed five agent modules and the docstring of `analyze_agent.py`, whose hash is now 70cba4d20eed; the analysis itself is unchanged). At freezing, so did the analysis files pinned then (`agent_stats.py` 68057353a798, `analyze_agent.py` 0c7990273fd3, `perception_stats.py` b5334ac20b6c, `agent_power.py` 96d0bfaf05b2) and the language-prior cache (c688f2611be1). Analysis: `pilot/run.sh python scripts/analyze_agent.py --runs ../outputs/pilot/agent_runs.json --out ../outputs/pilot/agent_report` (exit 0, 2026-10-06). The final review of the code found defects in this version after the runs (Section 7, item 20; Section 8).

**Definitions** (truth is used for evaluation only).

- **Plan success** is the simulator's, by the pilot's rule: every call's last executed attempt succeeded and no executed attempt of the plan moved another object beyond the tolerance, toppled one or took one off the table. The agent's own verdicts never enter it.
- **On its own body before acting:** the leader's planar centre lies within 30 mm of the target's true centre, read just before each executed attempt. An episode is right before acting when every executed attempt in it was. A step acted on a wrong target when any of its executed attempts was not.
- **Status** (design 3.3). Confirmed: the leader has at least two supporting witnesses, no other candidate has any, and the leader carries no flag and no duplicate claim; or the task giver picked it. Unverified: one witness and one live candidate. Absent: no live candidate. Contested: otherwise. A **doubt** is a step whose target is not confirmed when the step starts.
- **Agent time** (E-3): every action's charged cost except the executor's (Act, ActRaised), plus the checks recorded inside an act (the wrist yes/no and a blocked neighbour's marked check). The charges are fixed (`priors_v1.json`): VerifyMarked 1.2 s, ObserveView 3.5 s (0.5 s for a view found unavailable at its IK check), the wrist yes/no 0.3 s, AskUser the ask cost; GroundHome's 2.0 s is charged in no arm. **Total time** adds the executor's simulated seconds.
- **CIs:** 95 % cluster bootstrap by parent layout, 1000 resamples, seed 0. Paired differences pair episodes on (layout, k, plan) and use only the k values both runs have.

**Deviations and events.**

1. **The wrist yes/no weight is 0.0 in every run** (ruling R-68, declared in the pre-declaration as a deviation before the runs). The smoke's false-"no" rate on right placements was 4 of 11, above the rule's 0.15, while the rule as written left the weight at 0.5 for want of wrong cases. The answers were still asked (0.3 s charged) and logged. Section 7, item 2, gives both readings.
2. **An interim look at scene 2.** On 2026-10-05 at 04:15, with scene 2's B0, B1, B2, B2rep, B2-noask, B2-noobserve and B2-noverify finished, a scratch analysis computed their success, identity and cost figures and the scene-2 values of E-1 to E-4 (ledger; nothing was written to `outputs/`). No code, criterion or run changed after it: the hashes of all 26 runs are equal and the chain ran on. Its figures equal this report's (B0 0.532, B1 0.743, B2 0.833 per plan; B2 - B0 +0.301 [0.224, 0.405]; B2 - B1 +0.090 [0.039, 0.134]).
3. **Every run finished.** The chain log records exit code 0 for all 26 runs and "chain done"; every log ends with "done"; no log holds a Traceback or an error line.

## 2. Gates

The gates are the pre-declaration's (design 9.4), frozen before the runs and evaluated on the runs as made (wrist yes/no weight 0.0). The pre-declaration's rules, verbatim: "Pre-declared and frozen before the runs, compared inclusively (a value equal to its threshold passes) and fail closed: a gate whose input is missing (a run, a value, a bin with n >= 20; for E-1 also a scene) is not passed. The tolerance of 1e-9 applies to the float comparisons of E-1 to E-4 only; the integer comparisons (E-2's count of actions on a wrong target, E-3's proactive maximum) carry none." And: "E-2 to E-5 are computed per scene and pass when every scene in the report passes (both scenes are run)." No input was missing.

**E-1.** Design: "B2 - B0 success per plan has its 95 % cluster-bootstrap lower bound above δ in both scenes." Computed: "in each scene, the lower end of the 95 % CI of the paired difference B2 - B0 (k = 3, by parent layout) is at least that scene's δ. E-1 passes only when both scenes are present and each passes; with one scene missing it is reported, not passed."

| scene | δ (B2 against B2rep) | B2 - B0 per plan [95 % CI] (pairs) | lower bound at least δ |
|---|---|---|---|
| 2 | 0.000 | +0.301 [0.224, 0.405] (432) | yes |
| 1 | 0.000 | +0.239 [0.168, 0.304] (1008) | yes |

E-1 **passes**: both scenes are present and pass. δ is 0.000 in both scenes because B2rep repeated B2 decision for decision (Section 7, item 1). **The pass in scene 1 holds under the wrist yes/no weight 0.0 decided before the runs (R-68), not under 0.5.** Re-scored at 0.5, scene 1's lower bound of B2 - B0 is -0.113 or -0.041 under the two readings of Section 7, item 2, below δ = 0; scene 2's stays above it (0.088 and 0.118).

**E-2.** Design: "the target is on its own body before acting in at least 0.90 of the plans, and actions on a wrong target are fewer than under B1." Computed: "in each scene, B2's share of episodes whose every acted call had the target on its own body before acting, over the episodes with an executed act, is at least 0.90 (the point estimate; its CI is reported; the design's "plans" are the episodes); and B2's count of steps with an action on a wrong target is strictly fewer than B1's."

| scene | B2: right before acting [95 % CI] (episodes with an executed act, of all) | at least 0.90 | steps acting on a wrong target, B2 | B1 | B2 fewer |
|---|---|---|---|---|---|
| 2 | 0.969 [0.919, 0.995] (420 of 432) | yes | 13 of 683 | 68 of 649 | yes |
| 1 | 0.991 [0.984, 0.997] (989 of 1008) | yes | 9 of 1577 | 301 of 1417 | yes |

E-2 **passes** in both scenes.

**E-3.** Design: "median extra agent time per episode over B1 at most 6 s (the agent's own perception, decision and question time — every action's charged cost except the executor's seconds; the total time difference is reported beside it; aligned at execution 2026-10-04: an episode is a plan branch of a state); in-loop questions at most one per episode on average; proactive clarifications counted separately, at most one per confusable pair per environment." Computed: "in each scene, the median over episodes of B2's agent time minus B1's is at most 6.0 s; the mean over episodes of the in-loop questions is at most 1.0; and no proactive clarification id was asked in more than one state (at most 1)."

| scene | median extra agent time per episode over B1 (s) | total time, reported beside (s) | in-loop questions per episode | proactive ids (most states one id was asked in) | clauses |
|---|---|---|---|---|---|
| 2 | 0.3 | 0.6 | 0.389 (432 episodes) | 3 (1) | all pass |
| 1 | 30.6 | 30.4 | 0.697 (1008 episodes) | 1 (1) | time fails |

E-3 **fails**. It passes in scene 2 and fails in scene 1 on the time clause (30.6 s against at most 6.0 s); the question and proactive clauses pass in both scenes. The extra time in scene 1 comes from the in-loop question: 0.633 of the episodes asked one (638 of 1008, from the rows), at 30 s each (Section 4.4). The question came first partly because the views' table entry had collapsed under the search views booked into it, a defect of the run version (Section 7, item 20 (c)).

**E-4.** Design: "on bins with n >= 20, |predicted p - realised| <= 0.10." Computed: "in each scene, over B2's calibration bins (above) with n >= 20, every bin's mean predicted p differs from its realised rate by at most 0.10. With no bin of n >= 20 the gate is not passed."

| scene | updates (Brier) | bins with n >= 20 | within 0.10 | outside 0.10 (bin: n, predicted, realised, gap derived) |
|---|---|---|---|---|
| 2 | 785 (0.097) | 5 | 3 | 0.5-0.6: 24, 0.535, 0.333, 0.201; 0.6-0.7: 21, 0.644, 0.476, 0.167 |
| 1 | 1781 (0.130) | 9 | 4 | 0.1-0.2: 39, 0.141, 0.000, 0.141; 0.2-0.3: 28, 0.257, 0.143, 0.114; 0.3-0.4: 44, 0.357, 0.205, 0.153; 0.4-0.5: 64, 0.462, 0.344, 0.119; 0.5-0.6: 72, 0.536, 0.333, 0.203 |

E-4 **fails** in both scenes. The bins from 0.7 up, which hold mostly Act.success updates, are within 0.05 in both scenes. The failing bins hold the resolve entries' updates and, in scene 1, Act.success updates from its low cells. Act.success alone would fail E-4 in scene 1: its own 0.5-0.6 bin predicts 0.534 against a realised 0.382 (n 55; from the rows; Section 5, item 1).

**E-5.** Design: "the expected-value policy against the fixed-order policy: success not lower (CI of the difference includes zero or is positive) and median total time per episode lower (aligned at execution 2026-10-04: per episode, total time including the executor's seconds, B2 restricted to the k values of the fixed-order run)." Computed: "in each scene, on the k values B2-fixed has, the upper end of the 95 % CI of the paired difference B2 - B2-fixed is at least 0, and B2's median total time per episode (the executor's seconds included) is strictly lower than B2-fixed's."

| scene | B2 - B2-fixed on k = 0 [95 % CI] (pairs) | upper end at least 0 | median total time per episode, B2 on k = 0 / B2-fixed (s) | B2 strictly lower |
|---|---|---|---|---|
| 2 | +0.076 [0.014, 0.139] (144) | yes | 30.000 / 29.975 | no |
| 1 | +0.030 [-0.021, 0.077] (336) | yes | 45.800 / 44.550 | no |

E-5 **fails** in both scenes on the time clause; its success clause passes in both. The medians differ by 0.025 s in scene 2 and by 1.25 s in scene 1 (derived). B2-fixed ran at k = 1, from an empty store over its own 48 and 112 states, while B2's k = 0 episodes come from a run that had learned over three times as many states (Section 6, item 6).

| gate | scene 2 | scene 1 | verdict (report `gates`) |
|---|---|---|---|
| E-1 | pass | pass | **True** |
| E-2 | pass | pass | **True** |
| E-3 | pass | fail (time) | **False** |
| E-4 | fail | fail | **False** |
| E-5 | fail (time) | fail (time) | **False** |

| pre-declared (written before the runs) | what happened |
|---|---|
| E-1 has limited power at the expected effect: expected B2 - B0 0.139 in scene 1 and 0.178 in scene 2; the lower bound clears δ in both scenes with probability about 0.61 to 0.70. | Passed in both scenes at the wrist yes/no weight 0.0 (R-68); at 0.5 it would not pass in scene 1 (Section 7, item 2). The measured differences, +0.239 and +0.301, are above the expected effects, and δ is 0. |
| The raised verification threshold is never met: no v1 path reaches the identity weight 0.9. | No raised step succeeded: 20 raised steps in scene 2 (10 ambiguous, 10 failed) and 40 in scene 1 (23 ambiguous, 17 failed) (from the rows). |
| A near tie for an unverified one-candidate target: the marked check 0.1000 per second, a view 0.1010. | No unverified doubt in B2 began with a view: scene 2, 54 such doubts (AskUser 45, VerifyMarked 8, ActRaised 1); scene 1, 142 (AskUser 139, VerifyMarked 3) (from the rows). |
| Sensitivity: from the priors, at 10 s and above the action sequence is unchanged except the 10 s corner, and only the time accounting moves. | The question was the first action for most doubts at every ask cost, 30 s and 100 s included (Section 4.5). The learned table, not the priors, set the sequence. |
| The k = 3 decision assumes the agent leaves 0.10 of the targets wrong (k = 3 holds below 0.139 in scene 2 and 0.143 in scene 1 at δ = 0.03). | Measured: 0.031 of the episodes with an act in scene 2 (13 of 420) and 0.009 in scene 1 (9 of 989) had a wrong target before acting (1 minus E-2's share, derived). |

## 3. Success and identity

Per arm and scene. The k = 1 arms are on the k = 0 states only; their comparison with B2 on the same states is in Section 6. B2rep's numbers equal B2's in every table of the report and are not repeated. "Abstentions" are the abstaining steps per episode; "without an act" is the share of episodes in which no step executed an act (E-2's share leaves those out).

Scene 2:

| arm | k | success per plan [95 % CI] (episodes) | right before acting [95 % CI] (episodes with an act) | steps acting on a wrong target | abstentions per episode | episodes without an act |
|---|---|---|---|---|---|---|
| B0 | 3 | 0.532 [0.426, 0.620] (432) | 0.595 [0.479, 0.683] (432) | 175 of 612 | 0.000 | 0.000 |
| B1 | 3 | 0.743 [0.687, 0.810] (432) | 0.843 [0.792, 0.896] (432) | 68 of 649 | 0.000 | 0.000 |
| B2 | 3 | 0.833 [0.762, 0.894] (432) | 0.969 [0.919, 0.995] (420) | 13 of 683 | 0.023 | 0.028 |
| B2-noask | 1 | 0.583 [0.479, 0.681] (144) | 1.000 [1.000, 1.000] (103) | 0 of 199 | 0.326 | 0.285 |
| B2-noobserve | 1 | 0.812 [0.743, 0.882] (144) | 0.963 [0.898, 1.000] (136) | 5 of 223 | 0.042 | 0.056 |
| B2-noverify | 1 | 0.833 [0.778, 0.889] (144) | 0.986 [0.965, 1.000] (140) | 2 of 224 | 0.021 | 0.028 |
| B2-fixed | 1 | 0.771 [0.688, 0.847] (144) | 0.965 [0.896, 1.000] (141) | 5 of 219 | 0.042 | 0.021 |
| B2-frozen | 1 | 0.826 [0.764, 0.882] (144) | 0.986 [0.965, 1.000] (140) | 2 of 224 | 0.028 | 0.028 |
| B2-noproactive | 1 | 0.833 [0.778, 0.889] (144) | 0.986 [0.965, 1.000] (140) | 2 of 228 | 0.014 | 0.028 |

Scene 1:

| arm | k | success per plan [95 % CI] (episodes) | right before acting [95 % CI] (episodes with an act) | steps acting on a wrong target | abstentions per episode | episodes without an act |
|---|---|---|---|---|---|---|
| B0 | 3 | 0.434 [0.369, 0.506] (1008) | 0.688 [0.633, 0.748] (1008) | 316 of 1417 | 0.000 | 0.000 |
| B1 | 3 | 0.503 [0.438, 0.572] (1008) | 0.701 [0.638, 0.760] (1008) | 301 of 1417 | 0.000 | 0.000 |
| B2 | 3 | 0.673 [0.614, 0.732] (1008) | 0.991 [0.984, 0.997] (989) | 9 of 1577 | 0.019 | 0.019 |
| B2-noask | 1 | 0.286 [0.238, 0.333] (336) | 1.000 [1.000, 1.000] (166) | 0 of 394 | 0.551 | 0.506 |
| B2-noobserve | 1 | 0.682 [0.622, 0.735] (336) | 0.994 [0.984, 1.000] (319) | 2 of 522 | 0.012 | 0.051 |
| B2-noverify | 1 | 0.673 [0.613, 0.729] (336) | 0.985 [0.970, 0.997] (329) | 5 of 521 | 0.012 | 0.021 |
| B2-fixed | 1 | 0.634 [0.577, 0.690] (336) | 0.979 [0.961, 0.994] (335) | 7 of 502 | 0.015 | 0.003 |
| B2-frozen | 1 | 0.616 [0.557, 0.682] (336) | 0.964 [0.937, 0.985] (331) | 12 of 497 | 0.018 | 0.015 |
| B2-noproactive | 1 | 0.679 [0.619, 0.741] (336) | 0.982 [0.967, 0.994] (329) | 6 of 523 | 0.015 | 0.021 |

Paired differences per plan [95 % CI] against the baselines; the k = 1 arms are paired with B0's and B1's k = 0 episodes (144 and 336 pairs), the k = 3 arms with all (432 and 1008). B1 - B0 is not in the report; it was computed for this document with the report's `paired_diff` (from the rows).

| arm | scene 2: minus B0 | scene 2: minus B1 | scene 1: minus B0 | scene 1: minus B1 |
|---|---|---|---|---|
| B1 | +0.211 [0.123, 0.319] | | +0.069 [0.027, 0.113] | |
| B2 | +0.301 [0.224, 0.405] | +0.090 [0.039, 0.134] | +0.239 [0.168, 0.304] | +0.170 [0.099, 0.236] |
| B2-noask | +0.042 [-0.083, 0.188] | -0.181 [-0.271, -0.083] | -0.152 [-0.223, -0.083] | -0.217 [-0.289, -0.149] |
| B2-noobserve | +0.271 [0.188, 0.368] | +0.049 [-0.021, 0.118] | +0.244 [0.170, 0.313] | +0.179 [0.107, 0.250] |
| B2-noverify | +0.292 [0.181, 0.431] | +0.069 [0.007, 0.132] | +0.235 [0.155, 0.307] | +0.170 [0.086, 0.247] |
| B2-fixed | +0.229 [0.132, 0.340] | +0.007 [-0.062, 0.076] | +0.196 [0.116, 0.280] | +0.131 [0.051, 0.211] |
| B2-frozen | +0.285 [0.194, 0.396] | +0.062 [0.000, 0.118] | +0.179 [0.098, 0.259] | +0.113 [0.036, 0.193] |
| B2-noproactive | +0.292 [0.188, 0.417] | +0.069 [0.014, 0.125] | +0.241 [0.164, 0.313] | +0.176 [0.098, 0.253] |

**Where the plans fail** (from the rows). A plan that failed in truth is put in the first class that applies, in this order: an executed attempt acted on a wrong target; a step abstained or was found infeasible, so the plan stopped without acting on that call; a step ended ambiguous (an ActRaised placement the agent could not confirm, which stops the plan); every call succeeded but a side effect broke the success rule; otherwise a call failed physically with every attempt on the right target, counted by the stage it stopped at.

| scene | arm | success | wrong target | stopped without acting | stopped ambiguous | side effect only | physical failure, right target (stages) |
|---|---|---|---|---|---|---|---|
| 2 | B0 | 230 | 172 | 0 | 0 | 0 | 30 (lift 7, grasp execution 6, transport planning 6, release 5, grasp planning 5, transport execution 1) |
| 2 | B1 | 321 | 64 | 0 | 0 | 0 | 47 (grasp planning 26, release 6, transport planning 5, lift 3, return 3, transport execution 2, grasp execution 2) |
| 2 | B2 | 360 | 13 | 14 | 6 | 0 | 39 (grasp planning 23, release 8, transport planning 5, lift 3) |
| 1 | B0 | 437 | 311 | 0 | 0 | 2 | 258 (grasp planning 221, grasp execution 35, lift 1, transport planning 1) |
| 1 | B1 | 507 | 289 | 0 | 0 | 0 | 212 (grasp planning 175, grasp execution 29, lift 5, transport planning 2, transport execution 1) |
| 1 | B2 | 678 | 9 | 46 | 18 | 1 | 256 (grasp planning 242, transport planning 13, return 1) |

1. **B2 raises success over both baselines in both scenes, at the wrist yes/no weight 0.0 decided before the runs (R-68).** Over B0 by +0.301 [0.224, 0.405] in scene 2 and +0.239 [0.168, 0.304] in scene 1; over B1 by +0.090 [0.039, 0.134] and +0.170 [0.099, 0.236]. All four intervals lie above zero. The gain over B1 in both scenes, and E-1's pass in scene 1, hold under that decision and not under weight 0.5. Re-scored at 0.5, B2 - B1 is -0.019 or +0.002 in scene 2 and -0.115 or -0.031 in scene 1 under the two readings, and scene 1's B2 - B0 has its lower bound at -0.113 or -0.041, below δ = 0 (Section 7, item 2).
2. **B2 acts on the named object.** Before acting, its target is on its own body in 0.969 and 0.991 of the episodes with an act, against B1's 0.843 and 0.701 and B0's 0.595 and 0.688. The steps acting on a wrong target fall from 175 (B0) and 68 (B1) to 13 in scene 2, and from 316 and 301 to 9 in scene 1.
3. **The better grounding alone helps in scene 2 more than in scene 1.** B1 - B0 is +0.211 [0.123, 0.319] in scene 2 and +0.069 [0.027, 0.113] in scene 1, and B1's share right before acting is 0.843 against B0's 0.595 in scene 2 and 0.701 against 0.688 in scene 1. Stage 1 measured the hybrid grounding's home estimates on their own body in 0.847 against the text's 0.706 in scene 2 and 0.723 against 0.734 in scene 1 ([capability-observe-results.md](capability-observe-results.md), Section 2).
4. **What B2 leaves is mostly physical.** In scene 1, 256 of B2's 330 failed plans failed physically with the target right, 242 of them at grasp planning; in scene 2, 39 of 72. B2 has more grasp-planning failures on the right target than B1 in scene 1 (242 against 175) and fewer plans failing on a wrong target (9 against 289).
5. **B2's wrong-target acts all ran through ActRaised** (from the rows). In scene 2 there were 17 wrong attempts in 13 steps. 13 of them were ActRaised attempts on a contested (11) or unverified (2) leader, made when no action had a positive score and no question was allowed. The other 4 were Act attempts on a leader confirmed again on the same wrong body: in each case an earlier wrong ActRaised attempt had dropped the object and the target was re-perceived. In scene 1 there were 10 wrong attempts in 9 steps, all ActRaised (6 contested, 4 unverified). In scene 2, 11 of the 13 steps had first received a "cannot tell" answer that a person looking at the picture could not have given (Section 7, item 20 (a)).
6. **B2 seldom abstains.** 0.028 and 0.019 of its episodes executed no act. B2-noask abstains instead of asking: in 0.285 and 0.506 of its episodes nothing was executed. It never acted on a wrong target, and it is below B1 in both scenes.

## 4. What the agent did

B2 unless named. Counts in 4.1 to 4.3 are from the rows; the per-episode figures in 4.3 to 4.6 are the report's unless marked.

**4.1 Doubts and the first action taken.**

| scene | steps | confirmed at the start | contested | unverified | absent | doubts (share of steps, derived) |
|---|---|---|---|---|---|---|
| 2 | 683 | 510 | 101 | 54 | 18 | 173 (0.253) |
| 1 | 1577 | 885 | 548 | 142 | 2 | 692 (0.439) |

| scene | status at the start (doubts) | AskUser first | VerifyMarked first | ObserveView first | ActRaised first |
|---|---|---|---|---|---|
| 2 | contested (101) | 89 | 10 | 2 | 0 |
| 2 | unverified (54) | 45 | 8 | 0 | 1 |
| 2 | absent (18) | 0 | 0 | 18 (search) | 0 |
| 1 | contested (548) | 504 | 44 | 0 | 0 |
| 1 | unverified (142) | 139 | 3 | 0 | 0 |
| 1 | absent (2) | 0 | 0 | 2 (search) | 0 |

- **The question came first for most doubts:** 134 of 173 in scene 2 and 643 of 692 in scene 1 (derived).
- **It took over during the run.** By state index, the doubts of the first third of the states began with AskUser 33, VerifyMarked 15 and ObserveView 7 times (55 doubts) in scene 2, and with AskUser 179, VerifyMarked 46 and ObserveView once (226) in scene 1. In the last third the counts are AskUser 49, VerifyMarked 2, ObserveView 6 and ActRaised 1 (58), and AskUser 246 and VerifyMarked 1 (247).
- **Per doubt**, the agent took 1.28 resolution actions in scene 2 and 1.15 in scene 1 (marked checks, views taken and questions asked), of which 0.95 and 0.99 were questions. Its agent time per doubt step has a median of 30.3 s in both scenes (mean 29.8 and 30.6 s).

**4.2 The routines and what they did.**

- **VerifyMarked** ran 23 times in scene 2 and confirmed the target 9 times (0.391); in scene 1, 59 and 14 (0.237). In 3 of the 23 scene-2 runs no camera could ask, yet the run was charged and booked (Section 7, item 20 (d)).
- **ObserveView** was chosen 46 times in scene 2 (36 views available and taken, 10 unavailable at the IK check) and 86 times in scene 1 (73 and 13). No view left its target confirmed in either scene.
  - **Search views:** 24 of the 36 available views and 65 of the 73 were search views for an absent target. A search view adds one vote, and under the status rule one vote makes the target at most unverified. These views were nevertheless booked as resolution actions and as ObserveView.resolves failures, and after a refutation the search took a stale pose aimed at the refuted leader (defects of the run version; Section 7, item 20 (b) and (c)).
  - **Views on doubts:** the other 12 and 8 ended contested (10 and 6) or unverified (2 and 2).
  - **Availability:** every unavailable view failed at the IK; none was blocked by a neighbour hypothesis.
- **AskUser:**
  - **Scene 2:** 158 "which" questions, 130 answered with a letter (each confirmed the target), 18 "cannot tell" (each where the right body's mark was not drawn; Section 7, item 20 (a)) and 10 "none"; and 10 "on the table?" questions, all answered "yes".
  - **Scene 1:** 684 "which" questions (631 letters, each confirming; 3 "cannot tell", of the same kind; 50 "none") and 19 "on the table?" questions, all "yes".
- **Acting:**
  - **Retries:** a retry was granted in 14 steps in scene 2 and 42 in scene 1: 13 and 14 after a drop (re-perception), and 1 and 28 after the gripper closed on nothing (the leader refuted, each time a leader on the target's own body; Section 7, item 6). A second attempt ran in 12 and 16 of those steps. The loop's grasp-attempt counter stands at 1 in 56 and 298 steps because it is raised on every failed act, also when no retry follows (a deferred minor of the loop).
  - **Blocked acts:** in 30 and 368 steps the first act was blocked by a neighbour hypothesis and run again.
  - **Stopped steps:** 10 and 19 steps abstained, and 4 and 27 were infeasible (report, agent outcomes).

**4.3 Questions and proactive clarifications.**

- **In-loop questions.** 168 in scene 2: 0.389 per episode, and 153 of the 432 episodes asked at least one (0.354). 703 in scene 1: 0.697 per episode, 638 of 1008 episodes (0.633). The budget is one question per target per episode.
- **Proactive clarifications.** Each shows both names' candidates in one marked image and asks the task giver one question per name; the answers become bindings (shape bin, exclusion) and a distinctness fact. None was skipped, and each pair was asked in one state (E-3).
  - **Scene 2:** 3, all in the run's first state (`scene2-butter_1-2028-019B`, k = 2). They bound butter and cream cheese box to the flat bin, ketchup, milk and orange juice to tall, and tomato sauce to medium, and recorded three distinctness facts.
  - **Scene 1:** 1 (ketchup ~ tomato sauce), in the first state (`standard-2026-044B`, k = 2). It bound ketchup to tall and tomato sauce to medium, and recorded one fact.
  - **Direct cost**, by ruling R-63 the count times the ask cost per environment: 90 s in scene 2 and 30 s in scene 1 (derived); counted per question, 180 s and 60 s. It is in no episode's agent time.
  - **The k = 1 runs** began with another state (`scene2-ketchup_1-2028-002A` and `standard-2026-033A`, k = 0). There the task giver answered "none" for butter, so in scene 2 that pair's clarification bound only the cream cheese box (from the rows).

**4.4 Time.**

| scene | agent time per episode, median / mean (s) | episodes with at most 6 s (from the rows) | total time per episode, median / mean (s) | B1 total time, median / mean (s) | extra over B1, agent / total (paired medians, s) | resolution actions per episode (loop flag) |
|---|---|---|---|---|---|---|
| 2 | 0.3 / 12.3 | 0.646 | 30.05 / 34.5 | 16.5 / 19.1 | 0.3 / 0.6 | 0.137 |
| 1 | 30.6 / 22.2 | 0.367 | 47.55 / 41.8 | 13.8 / 15.3 | 30.6 / 30.4 | 0.131 |

The means are from the rows. The agent time is mostly the in-loop question: an episode with a question carries 30 s plus 0.3 s for each wrist yes/no, so the median follows the share of episodes with a question (0.354 in scene 2, 0.633 in scene 1; from the rows). The loop flags marked checks and views taken as resolution actions, not questions, so the last column leaves the questions out.

**4.5 The ask-cost sweep** (spec 9.5). The sweep runs ran at k = 1 from empty stores; the 30 s point is B2 restricted to its k = 0 states, which had learned over all its 144 and 336 states. Success, questions, the medians and the resolution actions are the report's `ask_sweep`; the agent-time means and the first actions are from the rows.

Scene 2 (144 episodes per point):

| ask cost (s) | success per plan [95 % CI] | questions per episode | agent time per episode, median / mean (s) | total time median (s) | resolution actions per episode | first action of the doubts |
|---|---|---|---|---|---|---|
| 3 | 0.840 [0.785, 0.903] | 0.389 | 0.3 / 2.0 | 27.7 | 0.167 | AskUser 50, ObserveView 6 (56) |
| 10 | 0.854 [0.792, 0.910] | 0.396 | 0.3 / 4.8 | 28.3 | 0.188 | AskUser 48, ObserveView 7, VerifyMarked 3 (58) |
| 30 (B2) | 0.847 [0.757, 0.917] | 0.382 | 0.3 / 12.0 | 30.0 | 0.111 | AskUser 46, ObserveView 6, VerifyMarked 5 (57) |
| 100 | 0.819 [0.757, 0.882] | 0.361 | 0.3 / 37.3 | 30.0 | 0.319 | AskUser 28, VerifyMarked 17, ObserveView 11 (56) |

Scene 1 (336 episodes per point):

| ask cost (s) | success per plan [95 % CI] | questions per episode | agent time per episode, median / mean (s) | total time median (s) | resolution actions per episode | first action of the doubts |
|---|---|---|---|---|---|---|
| 3 | 0.693 [0.637, 0.750] | 0.670 | 3.6 / 3.2 | 26.6 | 0.104 | AskUser 221 (221) |
| 10 | 0.667 [0.607, 0.726] | 0.670 | 10.6 / 8.0 | 28.9 | 0.143 | AskUser 210, VerifyMarked 8, ObserveView 1 (219) |
| 30 (B2) | 0.664 [0.604, 0.729] | 0.667 | 30.6 / 21.2 | 45.8 | 0.122 | AskUser 204, VerifyMarked 20 (224) |
| 100 | 0.667 [0.604, 0.729] | 0.664 | 100.6 / 67.8 | 115.1 | 0.205 | AskUser 190, VerifyMarked 23, ObserveView 8 (221) |

1. **The number of questions hardly moves with their cost.** From 3 s to 100 s the in-loop questions per episode go from 0.389 to 0.361 in scene 2 and from 0.670 to 0.664 in scene 1, and success stays within each other's intervals. What moves is the time charged: in scene 1 the median agent time per episode is 3.6, 10.6, 30.6 and 100.6 s.
2. **At 100 s the marked check or a view came first more often**: 28 of 56 doubts in scene 2 and 31 of 221 in scene 1, against 6 of 56 (all views) and 0 of 221 at 3 s (derived from the table). The question count fell little.
3. **Why the question stays** (the policy's arithmetic on the table after the runs, Section 5; the action records keep only the chosen action's score). The policy scores a routine by (p after - p now) / cost. For a contested or unverified target, p now is GroundHome.right's 0.30 and the question's p after is AskUser.right's 1.0, and v1 updates neither entry, so the question's score is positive at every ask cost. Once the marked check and the views stop confirming (Section 4.2), most of their cells fall to about 0.30 or below. At the end of B2's runs (the stored table read with the pilot's `predict`; derived):
   - **Views:** the S-tier view, which the family order offers first, predicts 0.152 (scene 2) and 0.079 (scene 1). The C tier (0.503 and 0.654) is offered only after the S-tier views.
   - **The marked check, fallen cells:** it predicts 0.296 to 0.325 in its one-candidate cells and in the cells whose candidates are not all visible, and 0.316 in scene 1's two-candidate, all-visible cell. These scores are below the question's at 30 s, or below zero.
   - **The marked check, cells that did not fall:** scene 2's two-candidate, all-visible cell ended at 0.678 (VerifyMarked.resolves 0.733 after 5 updates, times VerifyMarked.right 0.924). There the marked check still outscores the question (0.315 against 0.023 per second). The three-or-more-candidate, all-visible cells stayed at 0.480 and 0.400, near their priors.
   Where the marked check and the views score below the question, the question is the only action left with a positive score after them, whatever its cost. At 30 s the question scores 0.023 per second (0.70 / 30); a marked check comes first only with a predicted p after above 0.328, a view above 0.382. At 100 s the question scores 0.007, and the thresholds drop to 0.308 and 0.325 (derived from the formula), which is where the first actions moved. The views' S-tier entry collapsed largely under search views for absent targets booked into it (Section 7, item 20 (c)). That part of the push to the question, and of the scene-1 E-3 failure, comes from a defect of the run version.

**4.6 Cold against warm.** Leaving out the run's first state, which paid the proactive clarifications:

| scene | B2 success, all states (cold) | without the first state (warm) | agent time per episode, cold / warm (s) |
|---|---|---|---|
| 2 | 0.833 [0.762, 0.894] (432) | 0.839 [0.773, 0.898] (429) | 0.3 / 0.3 |
| 1 | 0.673 [0.614, 0.732] (1008) | 0.674 [0.614, 0.733] (1005) | 30.6 / 30.6 |

The first state's clarifications (90 s and 30 s by R-63) are not in the step accounting, so the cold and warm agent times are equal. Success changes by +0.006 and +0.001 without the first state (derived). With one first state per run, this comparison has three episodes per scene.

## 5. Calibration and learning

B2's table, from the priors of `priors_v1.json` (pseudo-count 10). Every update is one point: its predicted p before the update against the outcome. Bins are by the integer index floor(10 p). The composition of each bin by table entry is from the rows; the gaps are derived.

Scene 2 (785 updates, Brier 0.097):

| bin | n | predicted | realised | gap | updates by entry |
|---|---|---|---|---|---|
| 0.2-0.3 | 14 | 0.245 | 0.000 | 0.245 | ObserveView.resolves 14 |
| 0.3-0.4 | 7 | 0.346 | 0.000 | 0.346 | ObserveView.resolves 7 |
| 0.4-0.5 | 10 | 0.464 | 0.300 | 0.164 | ObserveView.resolves 4, Act.success 4, VerifyMarked.resolves 2 |
| 0.5-0.6 | 24 | 0.535 | 0.333 | 0.201 | VerifyMarked.resolves 12, Act.success 9, ObserveView.resolves 3 |
| 0.6-0.7 | 21 | 0.644 | 0.476 | 0.167 | Act.success 11, VerifyMarked.resolves 8, ObserveView.resolves 2 |
| 0.7-0.8 | 96 | 0.753 | 0.771 | 0.018 | Act.success 69, ObserveView.available 19, ObserveView.resolves 4, VerifyMarked.right 3, VerifyMarked.resolves 1 |
| 0.8-0.9 | 267 | 0.859 | 0.873 | 0.013 | Act.success 243, ObserveView.available 22, ObserveView.resolves 2 |
| 0.9-1.0 | 346 | 0.948 | 0.957 | 0.008 | Act.success 337, ObserveView.available 5, VerifyMarked.right 4 |

Scene 1 (1781 updates, Brier 0.130):

| bin | n | predicted | realised | gap | updates by entry |
|---|---|---|---|---|---|
| 0.1-0.2 | 39 | 0.141 | 0.000 | 0.141 | ObserveView.resolves 39 |
| 0.2-0.3 | 28 | 0.257 | 0.143 | 0.114 | ObserveView.resolves 15, Act.success 13 |
| 0.3-0.4 | 44 | 0.357 | 0.205 | 0.153 | VerifyMarked.resolves 24, Act.success 13, ObserveView.resolves 7 |
| 0.4-0.5 | 64 | 0.462 | 0.344 | 0.119 | Act.success 46, VerifyMarked.resolves 14, ObserveView.resolves 4 |
| 0.5-0.6 | 72 | 0.536 | 0.333 | 0.203 | Act.success 55, VerifyMarked.resolves 14, ObserveView.resolves 3 |
| 0.6-0.7 | 137 | 0.657 | 0.613 | 0.044 | Act.success 127, VerifyMarked.resolves 7, ObserveView.resolves 2, VerifyMarked.right 1 |
| 0.7-0.8 | 342 | 0.731 | 0.681 | 0.050 | Act.success 339, ObserveView.resolves 2, VerifyMarked.right 1 |
| 0.8-0.9 | 314 | 0.856 | 0.841 | 0.015 | Act.success 262, ObserveView.available 51, ObserveView.resolves 1 |
| 0.9-1.0 | 741 | 0.941 | 0.949 | 0.007 | Act.success 695, ObserveView.available 35, VerifyMarked.right 11 |

Per entry (report `by_routine`; the prior's p in brackets):

| entry | scene 2: n, predicted, realised | scene 1: n, predicted, realised |
|---|---|---|
| Act.success (0.88) | 673, 0.884, 0.902 | 1550, 0.819, 0.803 |
| ObserveView.available (S 0.88, C 0.99) | 46, 0.814, 0.783 | 86, 0.887, 0.849 |
| ObserveView.resolves (0.86) | 36, 0.423, 0.000 | 73, 0.255, 0.000 |
| VerifyMarked.resolves (0.60) | 23, 0.568, 0.391 | 59, 0.449, 0.237 |
| VerifyMarked.right (0.60 to 0.90 by condition) | 7, 0.829, 1.000 | 13, 0.884, 0.923 |

| scene | drift: first third of the states, n, predicted, realised | last third | regret per step, mean (median) |
|---|---|---|---|
| 2 | 294, 0.823, 0.741 | 248, 0.878, 0.919 | 2.54 s (0.0) over 683 steps |
| 1 | 662, 0.778, 0.724 | 551, 0.796, 0.800 | 2.16 s (0.0) over 1577 steps |

**The table after the runs** (B2's `store/capability.json`; p is the posterior mean, n the pseudo-count plus the weighted updates). Scene 2 holds 23 entries, scene 1 20.

- **ObserveView.resolves:** tier S 0.200 after 33 updates in scene 2 and 0.104 after 73 in scene 1; tier C 0.662 after 3 (scene 2 only). Not one update was a success.
- **ObserveView.available:** tier S 0.836 after 40 updates and 0.852 after 86; tier C 0.806 after 6.
- **VerifyMarked.resolves:**
  - scene 2: all candidates visible, one candidate 0.429 after 11 updates; two candidates 0.733 after 5;
  - scene 1: all visible, two candidates 0.333 after 41; all visible, one candidate 0.467 after 5; not all visible, one candidate 0.471 after 7;
  - the other cells have at most 3 updates.
- **VerifyMarked.right:** 0.758 and 0.924 in scene 2 (one and two candidates, all visible; 3 and 4 updates at the agreement weight 0.8); 0.947 in scene 1 (two candidates, 11 updates at 0.8).
- **Act.success:** 12 cells in scene 2, from 0.542 (blocked clearance, flat object; 21 updates) to 0.987 (free, tall; 163). 9 cells in scene 1, from 0.300 (blocked, flat; 46) to 0.972 (near, medium; 313).
- **Never updated:** GroundHome.right, AskUser.right, ObserveView.right and YesNoCheck.detect have no learned entry (Section 7, item 11).

**The knowledge after the runs** (B2's `store/knowledge_<scene>.json`).

- **Scene 2:** seven bindings (alphabet soup medium, butter flat, cream cheese box flat, ketchup tall, milk tall, orange juice tall, tomato sauce medium), three distinctness facts, and extents recorded for the tall (422), flat (114) and medium (71) bins.
- **Scene 1:** four bindings (alphabet soup medium, cream cheese box flat, ketchup tall, tomato sauce medium), one fact, and extents for the medium (638) and flat (606) bins.

1. **Act.success is calibrated in aggregate and in its upper bins, not in its low cells; the resolve entries are not calibrated.** Act.success predicts 0.884 against a realised 0.902 over 673 updates in scene 2 and 0.819 against 0.803 over 1550 in scene 1. Its own bins are within 0.05 from 0.7 up in scene 2 and from 0.6 up in scene 1 (from the rows), but not below:
   - **Scene 1:** its 254 updates below 0.7 predict 0.564 against a realised 0.504, and its 0.5-0.6 bin predicts 0.534 against 0.382 (n 55), so Act.success alone would fail E-4 in scene 1.
   - **Scene 2:** its 24 updates below 0.7, in no bin of 20, predict 0.582 against 0.542 (from the rows).
   - **The resolve entries:** 52 of their 59 updates in scene 2 and 129 of 132 in scene 1 also lie below 0.7 (from the rows), and there the predictions exceed the outcomes. The resolve priors came from stage 1 and check 3 (0.86 for a view, 0.60 for the marked check). The agent's own rule for "resolves" (the status turns confirmed) was met far less often: never for a view, 0.391 and 0.237 of the time for the marked check. In scene 2 the most extreme of these bins have fewer than 20 updates and do not enter E-4.
2. **The views' entry was distorted by a defect of v1's update rule** (Section 7, item 20 (c)). Search views for an absent target were booked as ObserveView.resolves attempts, although one vote can never make a target confirmed: 24 of the entry's 36 updates in scene 2 and 65 of 73 in scene 1 (from the rows), in the same cell (by tier) as the views on doubts. The entry therefore says little about views on doubts, and its fall to 0.200 and 0.104 (tier S) turned the views' scores negative. In the ablations that took views on doubts, the views did confirm sometimes: B2-fixed 18 of 389 available views in scene 2 and 56 of 1630 in scene 1; B2-frozen 14 of 102 and 42 of 325 (from the rows).
3. **The learning changed the policy.** As most resolve cells fell to about 0.30 or below, the scores of the marked check and the views fell below the question's (0.023 per second at 30 s) or below zero, and the question became the first action. Scene 2's two-candidate, all-visible cell of the marked check (0.678) is the exception (Section 4.5, item 3). The marked check as first action fell from 15 to 2 doubts (scene 2) and from 46 to 1 (scene 1) between the first and the last third of the states (Section 4.1).
4. **The table follows the run.** The realised rate rose from the first to the last third of the states (0.741 to 0.919 and 0.724 to 0.800), and the predicted rate rose with it, more slowly (0.823 to 0.878 and 0.778 to 0.796). In the first third the table predicted above the realised rate by 0.081 and 0.055; in the last third it predicted below it by 0.041 and 0.004 (derived).
5. **Regret.** The regret per step is 2.54 s and 2.16 s on average over all steps, with a median of 0. Most steps spent nothing on resolution (510 and 885 were confirmed at the start, from the rows), and a step whose only routine was a question that left the leader on the right body has none. The regret is a lower bound: the cheapest routine counted is one that was tried.

## 6. The ablations

Every ablation ran at k = 1: 48 states and 144 episodes in scene 2, 112 and 336 in scene 1, a third of B2's. Each was compared with B2 on the same k = 0 episodes (the report's `vs_B2` and the paired differences B2 minus the ablation). B2 on those episodes scores 0.847 [0.757, 0.917] in scene 2 and 0.664 [0.604, 0.729] in scene 1. Its median total time there is 30.000 and 45.800 s and its questions per episode 0.382 and 0.667 (the sweep's `B2_same_k`).

Scene 2:

| arm | success per plan | B2 minus the arm [95 % CI] (144 pairs) | questions per episode | agent time median (s) | total time median (s) | resolution actions per episode |
|---|---|---|---|---|---|---|
| B2-noask | 0.583 [0.479, 0.681] | +0.264 [0.174, 0.354] | 0.000 | 0.3 | 15.275 | 0.215 |
| B2-noobserve | 0.812 [0.743, 0.882] | +0.035 [0.000, 0.076] | 0.368 | 0.3 | 30.000 | 0.083 |
| B2-noverify | 0.833 [0.778, 0.889] | +0.014 [-0.063, 0.076] | 0.375 | 0.3 | 29.925 | 0.194 |
| B2-fixed | 0.771 [0.688, 0.847] | +0.076 [0.014, 0.139] | 0.340 | 0.3 | 29.975 | 2.701 |
| B2-frozen | 0.826 [0.764, 0.882] | +0.021 [-0.042, 0.069] | 0.340 | 0.3 | 29.975 | 0.736 |
| B2-noproactive | 0.833 [0.778, 0.889] | +0.014 [-0.049, 0.062] | 0.375 | 0.3 | 30.100 | 0.292 |

Scene 1:

| arm | success per plan | B2 minus the arm [95 % CI] (336 pairs) | questions per episode | agent time median (s) | total time median (s) | resolution actions per episode |
|---|---|---|---|---|---|---|
| B2-noask | 0.286 [0.238, 0.333] | +0.378 [0.327, 0.429] | 0.000 | 1.2 | 1.500 | 0.339 |
| B2-noobserve | 0.682 [0.622, 0.735] | -0.018 [-0.042, 0.006] | 0.670 | 30.3 | 43.850 | 0.048 |
| B2-noverify | 0.673 [0.613, 0.729] | -0.009 [-0.039, 0.021] | 0.670 | 30.3 | 45.975 | 0.098 |
| B2-fixed | 0.634 [0.577, 0.690] | +0.030 [-0.021, 0.077] | 0.524 | 10.65 | 44.550 | 4.851 |
| B2-frozen | 0.616 [0.557, 0.682] | +0.048 [0.006, 0.089] | 0.521 | 8.3 | 37.300 | 1.202 |
| B2-noproactive | 0.679 [0.619, 0.741] | -0.015 [-0.042, 0.015] | 0.667 | 30.6 | 45.600 | 0.173 |

1. **Asking against abstaining.** Without the in-loop question the step abstains instead, and success falls by 0.264 [0.174, 0.354] in scene 2 and 0.378 [0.327, 0.429] in scene 1.
   - **Against B2's gain over B0:** in scene 1 this exceeds B2's whole gain over B0 (+0.239 over all states; +0.226 [0.152, 0.301] on the same k = 0 episodes, from the rows). B2-noask is below B0 there (-0.152 [-0.223, -0.083]) and below B1 in both scenes (-0.181 and -0.217, Section 3).
   - **What B2-noask did:** it executed no act in 0.285 and 0.506 of the episodes, and what it did act on was always the target (0 wrong-target steps).
   - **What is measured:** the contrast is asking against abstaining. The question's value over acting without doubt handling is bounded by B2 - B1 (+0.090 and +0.170), which holds at the wrist yes/no weight 0.0 and not at 0.5 (Section 7, item 2).
2. **Views and the marked check add nothing measurable here.** B2 minus B2-noobserve is +0.035 [0.000, 0.076] in scene 2 (the interval touches zero) and -0.018 [-0.042, 0.006] in scene 1. B2 minus B2-noverify is +0.014 and -0.009, with intervals across zero. B2 rarely relied on either: no view and few marked checks confirmed a target (Section 4.2), and the questions did most of the resolving.
3. **Capability planning against the fixed order.** B2's success is higher in scene 2 (+0.076 [0.014, 0.139]) and not distinguishable in scene 1 (+0.030 [-0.021, 0.077]). The fixed order took views on every doubt: 2.70 and 4.85 resolution actions per episode, 389 and 1630 available views, of which 18 and 56 confirmed a target (from the rows). It asked fewer questions (0.340 and 0.524 per episode against B2's 0.382 and 0.667). In scene 1 its median agent time was 10.65 s against B2's 30.6 s, and in both scenes its median total time was lower than B2's (29.975 against 30.000 s, and 44.550 against 45.800 s). This is E-5's failed time clause.
4. **Learning the table, with the k = 1 caveat of item 6.** The table B2 used on these episodes had learned over all three perturbations, three times as many states as the frozen arm ran. On that footing B2 minus B2-frozen is +0.021 [-0.042, 0.069] in scene 2 and +0.048 [0.006, 0.089] in scene 1: a gain in scene 1, none measurable in scene 2. With the priors' high resolve rates the frozen agent kept taking views and marked checks (from the rows): 102 and 325 available views, confirming 14 and 42; 4 and 79 marked checks. It asked 0.340 and 0.521 questions per episode. Its median agent time was 0.3 and 8.3 s, against B2's 0.3 and 30.6 s. The corrector, the extent statistics and the bindings learned in both arms.
5. **The proactive clarification has no measurable effect.** B2 minus B2-noproactive is +0.014 [-0.049, 0.062] and -0.015 [-0.042, 0.015]. The questions per episode are 0.375 and 0.667 without it, against B2's 0.382 and 0.667 on the same episodes.
6. **The k = 1 caveat.** Each ablation learned from an empty store over its own 48 or 112 states in its own seeded order. B2's k = 0 episodes come from a run that had learned over all three perturbations, three times as many states. So "B2 minus the ablation" also carries B2's larger experience wherever the part under test learns: the table, the corrector, the bindings, the extents. The sweep runs use B2's configuration at k = 1 apart from the ask cost. They reached 0.840, 0.854 and 0.819 in scene 2 and 0.693, 0.667 and 0.667 in scene 1, against B2's 0.847 and 0.664 on the same episodes (Section 4.5). B2's value lies within their range in scene 2 and just below it in scene 1, so in these runs the larger experience did not show as higher success. The intervals of the k = 1 comparisons are those of 144 and 336 pairs in 24 and 56 parents.

## 7. Limits and what the numbers do not say

1. **The noise floor is zero because the pipeline reproduced itself.** B2 and B2rep differ only in latency, wall-clock and timestamp fields (from the rows):
   - `steps.eval.jsonl`, `plans.jsonl`, `plans.eval.jsonl` and `order.json` are byte-identical;
   - `steps.jsonl` differs only in Molmo's and SAM3's latencies, `calls.eval.jsonl` only in the planner's wall times, and the store only in its update and creation times and, in `cases.jsonl`, the same latencies.
   With one Molmo client, greedy decoding, the cached language prior and seeded executors, the runs were reproducible decision for decision. Stage 1's smoke had shown otherwise: 3 of 33 Molmo answers differed between two single-client runs ([capability-observe-results.md](capability-observe-results.md), Section 1). δ is 0.000 in both scenes, so it measures no run-to-run variation, and E-1's bar reduces to a lower bound of at least 0. A rerun under another server version, model build or load is not covered by δ.
2. **The wrist yes/no weight: the deviation and both readings.**
   - **The deviation.** The pre-declared rule left the weight at 0.5 for want of wrong cases in the smoke. Ruling R-68 set it to 0.0 before the runs because the smoke's false-"no" rate was 4 of 11. The rule's text gated that clause behind the wrong-case count, a drafting error the pre-declaration declares. The full runs' own counts point the same way: B2's false-"no" rates were 59 of 297 (0.199) in scene 2 and 383 of 1443 (0.265) in scene 1, both above 0.15, so the rule's own false-"no" clause would set the weight to 0 in both scenes. Every run asked the question and logged the answer (0.3 s charged).
   - **The answers against the last attempt's leader landing**, as the pre-declaration's rule reads them (B2; final verdicts only; from the rows):

     | scene | steps (with a wrist yes/no in the final verdict) | right: yes / no (false-"no" rate) | wrong: yes / no (detection rate) | the rule's false-"no" clause on these counts |
     |---|---|---|---|---|
     | 2 | 683 (301) | 297: 238 / 59 (0.199) | 4: 4 / 0 (0.000) | 0.199 above 0.15: weight 0 |
     | 1 | 1577 (1449) | 1443: 1060 / 383 (0.265) | 6: 3 / 3 (0.500) | 0.265 above 0.15: weight 0 |

     No answer other than "yes" or "no" occurred. A step without a yes/no in its final verdict executed no act, or its leader was not visible in the wrist frame (382 and 128 steps). Pooled over the nine other runs that ask it, all at k = 1, the counts are: scene 2, 833 right cases (148 "no", 0.178) and 11 wrong (6 detected, 0.545); scene 1, 3940 right (1013 "no", 0.257) and 32 wrong (14 detected, 0.438). These runs repeat the same 48 and 112 states, so their counts are not independent of each other or of B2.
   - **The re-scoring at 0.5** (ruling R-68). Each of B2's steps whose agent outcome is its final verdict's outcome was rebuilt from its logged evidence with `verdict_from`, first at 0.0, then at 0.5, with the loop's raised-threshold rule for ActRaised. These are 669 of 683 steps in scene 2 and 1531 of 1577 in scene 1. Of the steps left out, 12 of 14 and 20 of 46 never acted and have no verdict; the other 2 and 26 abstained or were infeasible after a failed attempt (from the rows). At 0.0 every logged outcome is reproduced (0 mismatches). At 0.5 only placed successes change: a wrist "no" makes them ambiguous. Two readings of plan success follow:
     - **(a) an ambiguous step counts as a failed step**, so its plan fails;
     - **(b) the truth rule:** the driver stops a plan after a step that is not a success, so an ambiguous preparation step fails the plan (the target's call is never made), while an ambiguous last step leaves the simulator's success standing.

     | scene | reading | steps turned ambiguous (preparation / last call) | plans losing their success | B2 success per plan [95 % CI] | B2 - B1 | B2 - B0 |
     |---|---|---|---|---|---|---|
     | 2 | as run (0.0) | - | - | 0.833 [0.762, 0.894] | +0.090 [0.039, 0.134] | +0.301 [0.224, 0.405] |
     | 2 | 0.5, (a) | 49 (40 / 9) | 47 | 0.725 [0.662, 0.787] | -0.019 [-0.076, 0.037] | +0.192 [0.088, 0.310] |
     | 2 | 0.5, (b) | 49 (40 / 9) | 38 | 0.745 [0.683, 0.815] | +0.002 [-0.053, 0.053] | +0.213 [0.118, 0.324] |
     | 1 | as run (0.0) | - | - | 0.673 [0.614, 0.732] | +0.170 [0.099, 0.236] | +0.239 [0.168, 0.304] |
     | 1 | 0.5, (a) | 345 (252 / 93) | 287 | 0.388 [0.327, 0.450] | -0.115 [-0.183, -0.042] | -0.046 [-0.113, 0.022] |
     | 1 | 0.5, (b) | 345 (252 / 93) | 202 | 0.472 [0.416, 0.528] | -0.031 [-0.101, 0.042] | +0.039 [-0.041, 0.115] |

     The n is 432 and 1008 plans and pairs throughout. B2rep re-scores identically, so δ stays 0.000 under both readings. Under either 0.5 reading the interval of B2 - B1 no longer lies above zero in either scene (in scene 1 under (a) it lies below zero), and the scene-1 lower bound of B2 - B0 falls below 0 (-0.113 and -0.041). Whether a changed plan had succeeded in truth matters: 2 of the 49 changed plans in scene 2 and 50 of the 337 in scene 1 had failed anyway (from the rows).
   - **What the re-scoring holds fixed: the actions.** A run at 0.5 would have diverged after its first changed verdict. An ambiguous verdict books no table update, a wrist "yes" at 0.5 would have booked pending identity updates, and later choices would have followed the different table. The numbers are a first-order reading of the logged run, not a run at 0.5.
   - **The count sees final verdicts only.** A non-final attempt's wrist answer is not recorded, and a step is labelled by its last executed attempt (the yes/no in the final verdict was asked about that attempt's leader).
3. **What the agent's time leaves out.**
   - **The executor's seconds** are reported as the total time beside it (Sections 2 and 4.4).
   - **The proactive clarification** is counted separately (E-3's last clause). Its direct cost by R-63 is the count times the ask cost: 90 s in scene 2 and 30 s in scene 1, or 180 s and 60 s counted per question.
   - **GroundHome's 2.0 s** per grounding is charged in no arm.
   - **The charges are fixed costs**, not measured latencies. The wrist yes/no's 0.3 s is check 3's 0.29 s per Molmo call (3092 calls).
4. **The k = 1 runs see a third of the states**: 48 of 144 in scene 2 and 112 of 336 in scene 1. B2 at a given k = 0 state has learned from more states than an ablation at the same state; the paired differences of Section 6 carry that (Section 6, item 6). The sweep's 30 s point is B2 restricted to k = 0. Its report entry counts 0 proactive clarifications only because B2's first state was a k = 2 state.
5. **The raised verification threshold is reached only by a human "yes", which no v1 path produces.** The task giver is asked before acting, and v1 records no human item after the act. The identity weights are: human "yes" 1.0, agreement with status confirmed 0.8, wrist "yes" 0.5 (0 in these runs). So every ActRaised placement ends ambiguous: 20 raised steps in scene 2 (10 ambiguous, 10 failed) and 40 in scene 1 (23 ambiguous, 17 failed). The table learns nothing from the ambiguous ones. Plan success is the simulator's and is not affected, except that an ambiguous preparation step stops its plan: 6 and 18 plans stopped this way (Section 3). The ambiguous last steps (4 and 5) left their plans' simulator success standing (from the rows).
6. **The closed-on-nothing rule refuted correct leaders (bias 1).** When the gripper closes on nothing, the leader is refuted and the step retries. In B2 every refuted leader was on the target's own body: 1 of 1 in scene 2 and 28 of 28 in scene 1 (from the rows). In scene 1 those 28 steps ended abstained (17), infeasible (9), failed (1) and succeeded (1). The rule also booked one VerifyMarked.right failure on a correct leader: in scene 1, step `swap-2027-006B-2-direct-0` closed on nothing with its leader on the alphabet soup's own body, and the update moved that cell (all candidates visible, one candidate) from 0.700 to 0.636 (from the rows). The pre-declared rule stands. Closing on nothing with the right leader is a grasp that missed the right body, and the rule reads it as a wrong identity. The pose's offset toward the camera (bias 1) is the subject of the queued validation ([capability-amodal-transfer-results.md](capability-amodal-transfer-results.md), Sections 9 and 9.1); these runs do not separate it from other causes of a miss.
7. **The distinctness fact has no exclusion effect in v1.** After ruling R-25 a name excludes a body only through its own bound shape bin. The facts (3 in scene 2, 1 in scene 1) are remembered and guard the clarification budget but exclude nothing beyond the bins.
8. **The planning state is partly true.** The movable objects outside the task's working set stand at their true poses (an inherited pilot assumption, design Section 11). A working object without a leader is parked 2 m behind the robot base, never at its true pose: 70 act actions in scene 2 and 4 in scene 1 planned with a parked object (from the rows). z, tilt and the cans' yaw come from the true state through `estimate_to_state`, as in the pilot.
9. **View availability under hypotheses uses one IK solution.** The pinned reachability returns one IK solution, and a view is available only if that solution is free under every neighbour hypothesis (deviation E22c). In B2 no view was unavailable for a hypothesis: all 10 and 13 unavailable views failed at the IK. Across the 26 runs one view was (B2-fixed, scene 2). Hypotheses mattered at the act instead: 30 and 368 of B2's steps had their first act blocked by a neighbour hypothesis (Section 4.2).
10. **The corrector applies to home-camera clouds only.** The pose is fitted from the union of the supporting clouds, but the corrector is applied, and contact learning fed, only when every supporting cloud is a home-camera cloud (R-22, R-38). In 24 steps in scene 2 and 38 in scene 1 the pose of the step's last act had a non-home supporting cloud and was not corrected (from the rows).
11. **Entries v1 never updates.**
    - **YesNoCheck.detect:** its table rows are unused; the yes/no weight is a constant.
    - **GroundHome.right and AskUser.right:** a doubt's p now stays 0.30 and the question's predicted value 1.0, which keeps the question's score positive at every ask cost (Section 4.5). With the views' entry collapsed by the search views (item 20 (c)), the question came first for most doubts.
    - **ObserveView.right:** never updated in B2, because no view resolved.
12. **The "on the table?" question is a presence test.** An object already in the basket still answers "yes". B2 asked it 10 and 19 times, always answered "yes".
13. **Plan success follows the pilot's side-effect rule.** B2 had 1 and 2 plans with a side-effect violation; in 0 and 1 of them every call had succeeded (B0: 3 and 13, of which 0 and 2; B1: 3 and 8, of which none) (from the rows).
14. **The truth guard is a substring rule.** A field or vocabulary word containing "err", "true" or "truth" would be refused (a future "strawberry", for instance). No name in these vocabularies contains one.
15. **Molmo's language prior is cached per vocabulary.** The confusable pairs and shape bins come from the smoke runs' answers (2026-10-04), the same for every arm. A different Molmo answer would change which pairs are clarified.
16. **One environment per scene.** Each scene is one environment, so the proactive clarification is asked once per run, and cold against warm rests on one first state per run (three episodes). Scene 2 has 24 parents, and its CIs are wide.
17. **The executor's stage checks stand in for outcome sensing** (design Section 11; deviation E18): placed, closed on nothing, held after lift and the failure stage are agent-visible. The other assumptions of design Section 11 hold: exact camera poses, noise-free depth, an idealised contact signal, a task giver who answers instantly and truthfully ("cannot tell" for occluded candidates), and a given environment id.
18. **Definitions behind some figures.**
    - **The loop's resolution flag** marks marked checks and views taken, not questions, so `resolution_actions_per_state` leaves the questions out.
    - **The views' table entry** holds the search views' updates, a defect of the run version (item 20 (c); Section 5, item 2).
    - **The "identity" postcondition** of the verdicts has no caller in v1: the resolution routines are judged by the status rule directly, and the agreement item enters only the act's verdict.
19. **E-5's time clause is decided by small margins.**
    - **The medians** differ by 0.025 s in scene 2 (30.000 against 29.975) and by 1.25 s in scene 1 (45.800 against 44.550). Every executor time in these runs is a multiple of 0.05 s, so 0.025 s is half of that unit.
    - **The spread is far wider:** the total time per episode on the k = 0 episodes has an interquartile range of 30.9 s for B2 and 54.9 s for B2-fixed in scene 2, and 43.9 and 76.9 s in scene 1. B2-fixed's upper quartile is the higher one (70.5 against 46.6 s; 92.9 against 59.9 s) (from the rows).
    - **The clause** compares medians and is strict, as pre-declared.
20. **Defects of the run version found by the final review.** The final review of the code found the defects below in the version the 26 runs used (module version 2c806d6c08e6). They were corrected in the code after the runs (Section 8), and every number in this document is the run version's. The counts are recomputed from the rows.
    - **(a) The task giver judged marks the image did not show.** `ask_user` draws only the marks visible in the chosen camera but sends every marked candidate to the oracle, which judges them all.
      - **"Cannot tell":** it arose exactly when the right body had a mark that was not drawn, information a person looking at the picture could not give. In B2, 18 of 158 "which" answers in scene 2 and 3 of 684 in scene 1 were "cannot tell", all of this kind (each with fewer marks drawn than marked).
      - **What followed:** 11 of those 18 scene-2 steps then acted on a wrong target through ActRaised, 11 of B2's 13 wrong-target steps in scene 2 (Section 3, item 5). 5 of the 18 plans in scene 2 and 2 of the 3 in scene 1 succeeded in truth.
      - **"None":** it refutes every marked candidate, drawn or not. No B2 "none" came with an undrawn mark (0 of 10 and 0 of 50); one in B2-frozen did (scene 1).
    - **(b) The search after a refutation used a stale view plan.** The view plan is made once per step around the leader of that moment, and only a re-perception resets it. When the leader was refuted and the target turned absent, the search view took the plan's first pose, the candidate-aware view A-S aimed at the refuted leader; a target absent from the start got a fresh plan and searched from S180.
      - **Scene 1:** 75 of B2's 77 search views were such stale A-S views. Of the 65 available search views, 31 were stale views that voted again for the refuted candidate, and the status stayed absent. 1 search re-took a view already taken in its step.
      - **Scene 2:** 8 of the 26 search views were stale A-S views.
    - **(c) Search views were booked as views on a doubt.** A search view for an absent target spent a resolution action and booked an ObserveView.resolves failure, although one vote can at most make the target unverified. These were 24 of the entry's 36 updates in scene 2 and 65 of 73 in scene 1.
      - **Effect on the policy:** the S-tier entry fell to 0.200 and 0.104, which turned the views' scores negative and pushed the policy to the question first. This is part of the scene-1 E-3 failure (Sections 2 and 4.5).
      - **Effect on calibration:** the entry's updates sit in failing E-4 bins. In scene 1 they are all 39 updates of the 0.1-0.2 bin and 68 of the 247 updates of the five failing bins; in scene 2, 5 of the 45 updates of the two failing bins (Section 5, items 1 and 2).
    - **(d) Smaller defects.**
      - **A marked check that asked nothing was charged.** No home camera showed enough marks to ask (two for the vocabulary form, one for the yes/no form), yet the check was charged 1.2 s, spent a resolution action and booked a VerifyMarked.resolves failure. This happened in 3 of the 23 marked checks of B2 in scene 2 (0 of 59 in scene 1), and in 3 of 4 in ask3 and 3 of 7 in ask10 (scene 2).
      - **A blocked act used a stale status.** The blocked path re-ran the act on the status read before the neighbours' marked checks. In B2 scene 1, 4 of 358 blocked single-act steps acted on a target that had turned from confirmed to contested. The 358 are the 362 blocked single-act steps less 4 whose leader was refuted after the act, whose final status no longer shows the check's effect. One of the 4, `standard-2026-033A-1-prep_o1-0`, booked a VerifyMarked.right update at the agreement weight 0.8 on the stale status.
      - **The agent camera voted in the one-candidate form.** The yes/no form of the marked check let the agent camera's "yes" cast a vote, although that camera's yes/no carries weight 0 in verdicts. It took part in 4 of B2's confirmations by a one-candidate marked check (3 of 3 in scene 2, 1 of 3 in scene 1).

## 8. Provenance

- **Pre-declaration:** [capability-agent-predeclaration.md](capability-agent-predeclaration.md), frozen 2026-10-04 after the smoke runs and before the first full run; not edited since. **Design:** [2026-10-03-agent-v1-design.md](superpowers/specs/2026-10-03-agent-v1-design.md). **Plan:** [2026-10-03-agent-v1.md](superpowers/plans/2026-10-03-agent-v1.md).
- **Code** (hashes: sha1, first 12 characters, as every run's `meta.json` records them and as the pre-declaration pins them; module version 2c806d6c08e6):
  - agent: `agent/belief.py` dae6caf172ee, `agent/capability.py` 8a15027f5ff7, `agent/priors_v1.json` c2641e944a85, `agent/knowledge.py` c1e3cb833614, `agent/persist.py` f49880e782dc, `agent/marked.py` 63030a757b63, `agent/priors.py` afbf3208b1d4, `agent/verify.py` 8b5e32e75a11, `agent/oracle_user.py` 35fc5ebda24f, `agent/routines.py` d4af5f114f02, `agent/decide.py` c8279b1c6c56, `agent/loop.py` 0a4de135d3dd;
  - driver: `scripts/run_agent.py` 6e192d030d0a;
  - pilot modules: `observe.py` 809bf55ba1da, `observe_measure.py` e51179c505e8, `grounding.py` 804d19616980, `grounding_measure.py` d836b2fb2129, `perception.py` b77915e1cda1, `scene.py` 6e492598cddd, `kinematics.py` 8865929d4c5d, `collision.py` 66d230949ea3, `planner.py` ea5606f71faa, `harness.py` 71dff634529f, `primitive.py` 29994756dbc0, `release.py` 9e79c4eb77d2, `amodal.py` 27b90ec19619, `scenecfg.py` 7c1ab69a3aef, `layouts.py` f73a7055a7d3, `geometry2d.py` ae05809bd648;
  - analysis (pinned at freezing, not in `meta.json`): `cap_pilot/agent_stats.py` 68057353a798, `scripts/analyze_agent.py` 0c7990273fd3, `cap_pilot/perception_stats.py` b5334ac20b6c, `scripts/agent_power.py` 96d0bfaf05b2;
  - Molmo language-prior cache: `outputs/pilot/agent_language_priors.json` c688f2611be1.
- **Run version and corrections:** the 26 runs used module version 2c806d6c08e6 (the pinned hashes above). The defects listed in Section 7, item 20, were corrected in the code after the runs (snapshot `final-fixwave`); the numbers in this document are those of the run version. Every controller ruling of the execution is listed in [capability-agent-rulings.md](capability-agent-rulings.md).
- **Runs:** `outputs/pilot/agent_scene{2,1}_{B0,B1,B2,B2rep,B2-noask,B2-noobserve,B2-noverify,B2-fixed,B2-frozen,B2-noproactive,ask3,ask10,ask100}/`. Each holds `meta.json`, `order.json`, the agent-visible `steps.jsonl` and `plans.jsonl`, the evaluation-only `steps.eval.jsonl`, `plans.eval.jsonl` and `calls.eval.jsonl`, `images/` and `store/` (`capability.json`, `knowledge_<scene>.json`, `corrector.json`, `cases.jsonl`, `meta.json`). Logs: `outputs/pilot/agent_scene{2,1}_<arm>.log`. Chain: `.superpowers/sdd/2026-10-03-agent-v1/run_chain.sh` and `outputs/pilot/agent_chain.log`. Smoke runs: `outputs/pilot/agent_smoke_scene{2,1}/`. Power estimate: `outputs/pilot/agent_power.{md,json}`.
- **Report:** `outputs/pilot/agent_runs.json` (the runs and the sweep, with the 3, 10 and 100 s points) and `outputs/pilot/agent_report.{md,json}`, made on 2026-10-06 by `pilot/run.sh python scripts/analyze_agent.py --runs ../outputs/pilot/agent_runs.json --out ../outputs/pilot/agent_report`.
- **Scratch analyses** (outside the repository; they read the run tables and import `cap_pilot.agent_stats` and `cap_pilot.agent.verify` unchanged): the counts marked "from the rows", the B1 - B0 paired difference, and the yes/no tabulation and re-scoring of Section 7, item 2.
- **Rulings:** the execution ledger `.superpowers/sdd/2026-10-03-agent-v1/progress.md` records 68 numbered rulings (R-1 to R-68), besides the pre-flight rulings on the scan's 27 findings (E1 to E27) and three accepted deviations (E18, E21, E22c). Those named here: E18 (the executor's stage outcomes as outcome sensing), E22c (view availability with one IK solution), R-22 and R-38 (the corrector on home-camera clouds), R-24 (parked unperceived objects, true poses of the other movables), R-25 (no exclusion by the distinctness fact), R-63 (the proactive clarification's cost), R-64 and R-67 (pinned analysis code and cache), R-68 (the wrist yes/no weight).
- **Related results:** stage 1 of the observe subtask, [capability-observe-results.md](capability-observe-results.md); the grounding comparison, [capability-grounding-results.md](capability-grounding-results.md); the amodal transfer and its queued validation, [capability-amodal-transfer-results.md](capability-amodal-transfer-results.md).
