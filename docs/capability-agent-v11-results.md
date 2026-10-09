# Capability-aware agent v1.1: results

Executed 2026-10-06 19:04 to 2026-10-08 14:03 as pre-declared in [capability-agent-v11-predeclaration.md](capability-agent-v11-predeclaration.md), which was frozen on 2026-10-06 at 19:02 after the two-state smoke runs and before the first full run (sha1 of the file, first 12 characters: d4a53e3597ae; not edited since). v1.1 is the v1 evaluation ([capability-agent-results.md](capability-agent-results.md), 26 runs, module version 2c806d6c08e6) run again on the corrected code: the same design ([2026-10-03-agent-v1-design.md](superpowers/specs/2026-10-03-agent-v1-design.md), Section 9 as amended at execution), states, seeds, arms, k, servers, metrics, gates, thresholds and analysis code, with the code changed to module version 37a2cc7b249f (the fix wave after the v1 runs plus the parked `acted` fix; the pre-declaration's section "What changed in the code since the v1 runs" lists the eight items and the parked one). The question is the pre-declaration's: whether the agent puts the named object on its own body and raises plan success over B0 by more than the run-to-run noise in both scenes, at a time cost its budgets bound and with a calibrated table, and what each part contributes. Reported beside it, not gated: how the corrected code moved the v1 numbers. Section numbers below are the design's unless named otherwise; the section structure is the v1 results document's. Code: `pilot/cap_pilot/agent/`, the driver `pilot/scripts/run_agent.py`, the statistics `pilot/cap_pilot/agent_stats.py` and the report `pilot/scripts/analyze_agent.py`. Data: `outputs/pilot/agent11_scene{2,1}_<arm>/`, the per-run logs `outputs/pilot/agent11_scene{2,1}_<arm>.log` and the chain log `outputs/pilot/agent11_chain.log`. Report: `outputs/pilot/agent11_report.{md,json}`, made from `outputs/pilot/agent11_runs.json`. The re-run was made by a second session (Agent B) on the user's decision of 2026-10-06; its execution ledger is `.superpowers/sdd/2026-10-06-agent-v1.1/progress.md`.

Where the numbers come from. Sections 2, 3, 5 and 6 copy `agent11_report.json` unless a number is marked. "Derived" marks arithmetic on reported numbers. "From the rows" marks a count computed for this document from the runs' own tables (`steps.jsonl`, `steps.eval.jsonl`, `plans.eval.jsonl`, `calls.eval.jsonl`, `meta.json`, the store files) by the read-only scripts of the v1.1 workspace (`rows_v11.py`, `compare_steps.py`, `fielddiff.py`, `verify_chain.py`), which read the same files as the report. The offline yes/no re-scoring (Section 7, item 2) is `rescore_yesno.py` of that workspace; it rebuilds every final verdict from its logged evidence with the pilot's own `verify.verdict_from`. The paired comparison of v1.1 with v1 (Section 3) is the same script's `compare`. "v1" marks a number of the v1 results document or of `outputs/pilot/agent_report.json`. Section 1's numbers come from `meta.json`, the logs and the rows.

## 1. What was run

**States, episodes, steps.** As v1. Scene 2: the 48 layouts (24 parents) of `outputs/pilot/transfer_scene2`. Scene 1: the 112 layouts (56 parents) of `outputs/pilot/transfer_v2`. A state is a layout and one perturbation k (`perturb_layout`, robot at home). An episode is one plan branch of a state (`direct`, `prep_o1`, `prep_o2`). A step is one executor call inside an episode; a plan with a preparation has up to two. B0, B1, B2 and B2rep ran at k = 3 (all three perturbations): 144 states and 432 episodes in scene 2, 336 and 1008 in scene 1. The six ablations and the three sweep runs ran at k = 1, the first perturbation (k = 0) only: 48 states and 144 episodes in scene 2, 112 and 336 in scene 1. No state was invalid in any run; every log ends with "done ... invalid states 0" at the full state count.

| scene | arm | k | ask cost (s) | states | episodes | steps | executed attempts | started (`meta.json`) | wall (s) | per state (s, derived) |
|---|---|---|---|---|---|---|---|---|---|---|
| 2 | B0 | 3 | 30 | 144 | 432 | 612 | 612 | 2026-10-06 19:04:13 | 2744 | 19.1 |
| 2 | B1 | 3 | 30 | 144 | 432 | 649 | 649 | 2026-10-06 19:50:10 | 5702 | 39.6 |
| 2 | B2 | 3 | 30 | 144 | 432 | 686 | 679 | 2026-10-06 21:25:25 | 7279 | 50.5 |
| 2 | B2rep | 3 | 30 | 144 | 432 | 686 | 679 | 2026-10-06 23:26:58 | 7422 | 51.5 |
| 2 | B2-noask | 1 | 30 | 48 | 144 | 199 | 151 | 2026-10-07 01:30:56 | 1943 | 40.5 |
| 2 | B2-noobserve | 1 | 30 | 48 | 144 | 223 | 220 | 2026-10-07 02:03:32 | 2474 | 51.6 |
| 2 | B2-noverify | 1 | 30 | 48 | 144 | 224 | 226 | 2026-10-07 02:45:01 | 2644 | 55.1 |
| 2 | B2-fixed | 1 | 30 | 48 | 144 | 219 | 227 | 2026-10-07 03:29:19 | 3269 | 68.1 |
| 2 | B2-frozen | 1 | 30 | 48 | 144 | 224 | 229 | 2026-10-07 04:24:01 | 2581 | 53.8 |
| 2 | B2-noproactive | 1 | 30 | 48 | 144 | 228 | 227 | 2026-10-07 05:07:16 | 2445 | 50.9 |
| 2 | ask3 | 1 | 3 | 48 | 144 | 228 | 226 | 2026-10-07 05:48:13 | 2372 | 49.4 |
| 2 | ask10 | 1 | 10 | 48 | 144 | 229 | 229 | 2026-10-07 06:27:59 | 2436 | 50.7 |
| 2 | ask100 | 1 | 100 | 48 | 144 | 223 | 224 | 2026-10-07 07:08:47 | 2396 | 49.9 |
| 1 | B0 | 3 | 30 | 336 | 1008 | 1417 | 1417 | 2026-10-07 07:48:56 | 7894 | 23.5 |
| 1 | B1 | 3 | 30 | 336 | 1008 | 1417 | 1417 | 2026-10-07 10:01:28 | 12915 | 38.4 |
| 1 | B2 | 3 | 30 | 336 | 1008 | 1577 | 1582 | 2026-10-07 13:36:56 | 19023 | 56.6 |
| 1 | B2rep | 3 | 30 | 336 | 1008 | 1577 | 1582 | 2026-10-07 18:54:12 | 18311 | 54.5 |
| 1 | B2-noask | 1 | 30 | 112 | 336 | 393 | 209 | 2026-10-07 23:59:36 | 2984 | 26.6 |
| 1 | B2-noobserve | 1 | 30 | 112 | 336 | 522 | 508 | 2026-10-08 00:49:33 | 5290 | 47.2 |
| 1 | B2-noverify | 1 | 30 | 112 | 336 | 521 | 526 | 2026-10-08 02:17:55 | 5219 | 46.6 |
| 1 | B2-fixed | 1 | 30 | 112 | 336 | 503 | 547 | 2026-10-08 03:45:06 | 8974 | 80.1 |
| 1 | B2-frozen | 1 | 30 | 112 | 336 | 497 | 536 | 2026-10-08 06:14:52 | 6021 | 53.8 |
| 1 | B2-noproactive | 1 | 30 | 112 | 336 | 523 | 527 | 2026-10-08 07:55:26 | 5463 | 48.8 |
| 1 | ask3 | 1 | 3 | 112 | 336 | 529 | 531 | 2026-10-08 09:26:41 | 5542 | 49.5 |
| 1 | ask10 | 1 | 10 | 112 | 336 | 526 | 535 | 2026-10-08 10:59:15 | 5578 | 49.8 |
| 1 | ask100 | 1 | 100 | 112 | 336 | 522 | 529 | 2026-10-08 12:32:26 | 5468 | 48.8 |

"Steps" counts the agent's step records; "executed attempts" counts the executor calls in `calls.eval.jsonl` (a step that abstains executes none, a grasp retry executes a second). "Wall" is the last progress line's total in the run's log. The one-shot arms B0 and B1 have the same step and attempt counts as in v1 in both scenes; their rows are byte-identical to v1's (Section 7, item 1).

**Arms** (the pre-declaration's table, as v1). B0: text grounding, one-shot perception, the current executor. B1: hybrid grounding, one shot, no doubt handling. B2: the agent of the design. B2rep: B2 again with an identical configuration. B2-noask: no in-loop AskUser (the step abstains instead; the proactive clarification stays). B2-noobserve: no ObserveView. B2-noverify: no VerifyMarked. B2-fixed: the fixed-order policy (views in family order until the status rule confirms, then AskUser, then ActRaised). B2-frozen: the capability table frozen at its priors (the corrector, the extent statistics and the bindings keep learning). B2-noproactive: no proactive clarification. ask3, ask10, ask100: B2 with the ask cost 3, 10 and 100 s. The 30 s point of the sweep is B2 on its k = 0 states.

**Configuration** (every run's `meta.json`). Order seed 0; contact closing 60; wrist yes/no weight 0.0; ask cost 30 s except in the sweep runs; plans `direct`, `prep_o1`, `prep_o2`; every store started fresh (table, knowledge, corrector); no table was read-only and no corrector was reset. The language-prior cache `outputs/pilot/agent_language_priors.json` (sha1 c688f2611be1, as at v1's freezing) gave every run of a scene the same vocabulary and confusable pairs as in v1: scene 2, seven names and three pairs (butter ~ cream cheese box, ketchup ~ tomato sauce, milk ~ orange juice); scene 1, four names and one pair (ketchup ~ tomato sauce).

**Servers.** SAM3 at http://127.0.0.1:8114 and Molmo2-8B (`allenai/Molmo2-8B`) at http://127.0.0.1:8122/v1 (`meta.json`), the same server processes v1 used (tmux sessions `cap-sam3` and `cap-molmo`, created 2026-09-30 15:05 and 20:56, still the same processes when the chain ended). SAM3 on GPU 1, Molmo on GPU 0, the driver on GPU 1 (`pilot/run.sh`). One run at a time, scene 2 first, by `.superpowers/sdd/2026-10-06-agent-v1.1/run_chain.sh` in the tmux session `cap-agent11`, so one Molmo client at a time. Neither server was restarted during the chain.

**Time** (from the logs).

- **The chain** ran from 2026-10-06 19:04:01 (the chain log's start line) to 2026-10-08 14:03:36 (its "chain done" line): 43.0 h (derived). The runs' wall times add up to 42.9 h: 22.6 h for the eight k = 3 runs (6.4 h in scene 2, 16.2 h in scene 1) and 20.3 h for the eighteen k = 1 runs (6.3 h and 14.0 h). v1's chain took 37.5 h on the same states. GPU 1 was shared with another user's job for the whole chain (utilisation 87 to 98 % when checked), as it was during part of v1.
- **Per state**, B2 took 50.5 s in scene 2 and 56.6 s in scene 1 (wall over states, derived), against the design's "about one minute per state" and v1's 52.1 and 48.5 s.
- **Wall time is not the agent's cost.** It includes the executor's planning and simulation and the servers' calls, and it varies between identical runs: B2 and B2rep made the same decisions (Section 7, item 1) and took 7279 and 7422 s in scene 2, 19023 and 18311 s in scene 1. The agent's charged time is reported in Section 4.

**Code.** Every run's `meta.json` records the 29 hashes of the pre-declaration's "Pinned module hashes" (module version 37a2cc7b249f; listed in Section 8), equal in all 26 runs and equal to the frozen table (`verify_chain.py`, 2026-10-08 14:08). Rehashed after the report was made (2026-10-08), the 29 files under `pilot/` give the same values; `pilot/` was not edited while the chain ran. Against v1's run version the hashes of six agent modules differ (`agent/belief.py`, `agent/decide.py`, `agent/knowledge.py`, `agent/loop.py`, `agent/oracle_user.py`, `agent/routines.py`); the other 23 are v1's (from the two versions' `meta.json`). The analysis files pinned at freezing hash the same at analysis time: `agent_stats.py` 68057353a798, `analyze_agent.py` 70cba4d20eed (v1 froze 0c7990273fd3; only its docstring changed, disclosed in the v1 results), `perception_stats.py` b5334ac20b6c, `agent_power.py` 96d0bfaf05b2; the language-prior cache c688f2611be1. Analysis: `pilot/run.sh python scripts/analyze_agent.py --runs ../outputs/pilot/agent11_runs.json --out ../outputs/pilot/agent11_report` (exit 0, 2026-10-08 14:11).

**Definitions** (truth is used for evaluation only; as v1).

- **Plan success** is the simulator's, by the pilot's rule: every call's last executed attempt succeeded and no executed attempt of the plan moved another object beyond the tolerance, toppled one or took one off the table. The agent's own verdicts never enter it.
- **On its own body before acting:** the leader's planar centre lies within 30 mm of the target's true centre, read just before each executed attempt. An episode is right before acting when every executed attempt in it was. A step acted on a wrong target when any of its executed attempts was not.
- **Status** (design 3.3). Confirmed: the leader has at least two supporting witnesses, no other candidate has any, and the leader carries no flag and no duplicate claim; or the task giver picked it. Unverified: one witness and one live candidate. Absent: no live candidate. Contested: otherwise. A **doubt** is a step whose target is not confirmed when the step starts.
- **Agent time** (E-3): every action's charged cost except the executor's (Act, ActRaised), plus the checks recorded inside an act (the wrist yes/no and a blocked neighbour's marked check). The charges are fixed (`priors_v1.json`): VerifyMarked 1.2 s, ObserveView 3.5 s (0.5 s for a view found unavailable at its IK check), the wrist yes/no 0.3 s, AskUser the ask cost; GroundHome's 2.0 s is charged in no arm. **Total time** adds the executor's simulated seconds.
- **CIs:** 95 % cluster bootstrap by parent layout, 1000 resamples, seed 0. Paired differences pair episodes on (layout, k, plan) and use only the k values both runs have.

**Deviations and events.**

1. **The wrist yes/no weight is 0.0 in every run**, pre-declared from the v1 full runs' own counts (false-"no" rates 0.199 and 0.265 on 297 and 1443 right cases, both above the v1 rule's 0.15), not from the smoke runs as in v1 (ruling R-68). The answers were still asked (0.3 s charged) and logged. Section 7, item 2, gives both readings at 0.5.
2. **An interim look at scene 2.** On 2026-10-07 at 08:05, with the 13 scene-2 runs finished, the pre-declared analysis code was run on scene 2 alone into the workspace (`interim_scene2_report.json`; nothing under `outputs/` was written), together with the scene-2 re-scoring and the paired comparison with v1 (ledger). No code, criterion or run changed after it: the hashes of all 26 runs are equal and the chain ran on. Its scene-2 figures equal this report's (B2 0.856; B2 - B0 +0.324 [0.236, 0.433]; B2 - B1 +0.113 [0.067, 0.153]; wrong-target steps 1 of 686; E-1 to E-3 pass, E-4 and E-5 fail on scene 2).
3. **Every run finished.** The chain log records exit code 0 for all 26 runs and "chain done"; every log ends with "done ... invalid states 0" at the full state count; no log holds a Traceback or an error line.
4. **No other process used the code, the servers or the output namespace during the chain.** A second session (Agent A) worked in the repository meanwhile on documents only and confirmed in writing that it did not edit `pilot/`, restart a server, start a second Molmo client or write under `outputs/pilot/agent11_*` (`docs/agents/agent-a.md`, A-0003). The repository was put under git on 2026-10-07 (initial commit eb95719, tag `agent-v1.1-chain-code` marking `pilot/` as frozen for this chain); no git operation touched the working tree under `pilot/`.

## 2. Gates

The gates are the pre-declaration's (design 9.4), unchanged from v1, frozen before the runs and evaluated on the runs as made (wrist yes/no weight 0.0). The pre-declaration's rules, verbatim from v1: "Pre-declared and frozen before the runs, compared inclusively (a value equal to its threshold passes) and fail closed: a gate whose input is missing (a run, a value, a bin with n >= 20; for E-1 also a scene) is not passed. The tolerance of 1e-9 applies to the float comparisons of E-1 to E-4 only; the integer comparisons (E-2's count of actions on a wrong target, E-3's proactive maximum) carry none." And: "E-2 to E-5 are computed per scene and pass when every scene in the report passes (both scenes are run)." No input was missing.

**E-1.** Design: "B2 - B0 success per plan has its 95 % cluster-bootstrap lower bound above δ in both scenes." Computed: "in each scene, the lower end of the 95 % CI of the paired difference B2 - B0 (k = 3, by parent layout) is at least that scene's δ. E-1 passes only when both scenes are present and each passes; with one scene missing it is reported, not passed."

| scene | δ (B2 against B2rep) | B2 - B0 per plan [95 % CI] (pairs) | lower bound at least δ | v1 |
|---|---|---|---|---|
| 2 | 0.000 | +0.324 [0.236, 0.433] (432) | yes | +0.301 [0.224, 0.405] |
| 1 | 0.000 | +0.244 [0.171, 0.311] (1008) | yes | +0.239 [0.168, 0.304] |

E-1 **passes**: both scenes are present and pass. δ is 0.000 in both scenes because B2rep repeated B2 decision for decision (Section 7, item 1). **As in v1, the pass in scene 1 holds under the wrist yes/no weight 0.0 and not under 0.5.** Re-scored at 0.5, scene 1's lower bound of B2 - B0 is -0.109 or -0.038 under the two readings of Section 7, item 2, below δ = 0; scene 2's stays above it (0.111 and 0.132).

**E-2.** Design: "the target is on its own body before acting in at least 0.90 of the plans, and actions on a wrong target are fewer than under B1." Computed: "in each scene, B2's share of episodes whose every acted call had the target on its own body before acting, over the episodes with an executed act, is at least 0.90 (the point estimate; its CI is reported; the design's "plans" are the episodes); and B2's count of steps with an action on a wrong target is strictly fewer than B1's."

| scene | B2: right before acting [95 % CI] (episodes with an executed act, of all) | at least 0.90 | steps acting on a wrong target, B2 | B1 | B2 fewer | v1: B2 right, wrong-target steps |
|---|---|---|---|---|---|---|
| 2 | 0.998 [0.993, 1.000] (418 of 432) | yes | 1 of 686 | 68 of 649 | yes | 0.969 [0.919, 0.995]; 13 of 683 |
| 1 | 0.995 [0.989, 0.999] (1000 of 1008) | yes | 5 of 1577 | 301 of 1417 | yes | 0.991 [0.984, 0.997]; 9 of 1577 |

E-2 **passes** in both scenes.

**E-3.** Design: "median extra agent time per episode over B1 at most 6 s (the agent's own perception, decision and question time — every action's charged cost except the executor's seconds; the total time difference is reported beside it; aligned at execution 2026-10-04: an episode is a plan branch of a state); in-loop questions at most one per episode on average; proactive clarifications counted separately, at most one per confusable pair per environment." Computed: "in each scene, the median over episodes of B2's agent time minus B1's is at most 6.0 s; the mean over episodes of the in-loop questions is at most 1.0; and no proactive clarification id was asked in more than one state (at most 1)."

| scene | median extra agent time per episode over B1 (s) | total time, reported beside (s) | in-loop questions per episode | proactive ids (most states one id was asked in) | clauses | v1: extra agent time, questions |
|---|---|---|---|---|---|---|
| 2 | 0.3 | 0.8 | 0.375 (432 episodes) | 3 (1) | all pass | 0.3; 0.389 |
| 1 | 30.6 | 30.45 | 0.698 (1008 episodes) | 1 (1) | time fails | 30.6; 0.697 |

E-3 **fails**, as in v1. It passes in scene 2 and fails in scene 1 on the time clause (30.6 s against at most 6.0 s); the question and proactive clauses pass in both scenes. The extra time in scene 1 comes from the in-loop question: 0.636 of the episodes asked one (641 of 1008, from the rows), at 30 s each (Section 4.4). The pre-declaration expected this time to fall once search views were no longer booked into the views' entry (item 3) and left open whether it would reach 6 s. It did not fall: the question still came first for 642 of the 689 doubts (Section 4.1), because the question's own entries never update (Section 4.5, item 3) and the views on doubts, now booked on their own, resolved 0 of 12 in scene 1.

**E-4.** Design: "on bins with n >= 20, |predicted p - realised| <= 0.10." Computed: "in each scene, over B2's calibration bins (above) with n >= 20, every bin's mean predicted p differs from its realised rate by at most 0.10. With no bin of n >= 20 the gate is not passed."

| scene | updates (Brier) | bins with n >= 20 | within 0.10 | outside 0.10 (bin: n, predicted, realised, gap derived) | v1 |
|---|---|---|---|---|---|
| 2 | 869 (0.098) | 5 | 4 | 0.5-0.6: 26, 0.533, 0.231, 0.302 | 5 bins, 2 outside |
| 1 | 1733 (0.133) | 7 | 4 | 0.3-0.4: 33, 0.361, 0.242, 0.119; 0.4-0.5: 57, 0.463, 0.316, 0.147; 0.5-0.6: 76, 0.541, 0.368, 0.173 | 9 bins, 5 outside |

E-4 **fails** in both scenes, as in v1. The bins from 0.7 up, which hold mostly Act.success updates, are within 0.05 in both scenes. The failing bins hold the resolve entries' updates and, in scene 1, Act.success updates from its low cells. Act.success alone would fail E-4 in scene 1: its own 0.5-0.6 bin predicts 0.541 against a realised 0.414 (n 58; from the rows; Section 5, item 1). In scene 2 the 0.4-0.5 bin (n 40, mostly ObserveView.resolves updates) is within 0.001 and the 0.5-0.6 bin is 0.302 off; v1's two failing bins were 0.201 and 0.167 off.

**E-5.** Design: "the expected-value policy against the fixed-order policy: success not lower (CI of the difference includes zero or is positive) and median total time per episode lower (aligned at execution 2026-10-04: per episode, total time including the executor's seconds, B2 restricted to the k values of the fixed-order run)." Computed: "in each scene, on the k values B2-fixed has, the upper end of the 95 % CI of the paired difference B2 - B2-fixed is at least 0, and B2's median total time per episode (the executor's seconds included) is strictly lower than B2-fixed's."

| scene | B2 - B2-fixed on k = 0 [95 % CI] (pairs) | upper end at least 0 | median total time per episode, B2 on k = 0 / B2-fixed (s) | B2 strictly lower | v1 medians |
|---|---|---|---|---|---|
| 2 | +0.076 [0.014, 0.139] (144) | yes | 30.175 / 29.975 | no | 30.000 / 29.975 |
| 1 | +0.036 [-0.015, 0.080] (336) | yes | 46.500 / 44.150 | no | 45.800 / 44.550 |

E-5 **fails** in both scenes on the time clause, as in v1; its success clause passes in both. The medians differ by 0.2 s in scene 2 and by 2.35 s in scene 1 (derived). B2-fixed ran at k = 1, from an empty store over its own 48 and 112 states, while B2's k = 0 episodes come from a run that had learned over three times as many states (Section 6, item 6).

| gate | scene 2 | scene 1 | verdict (report `gates`) | v1 verdict |
|---|---|---|---|---|
| E-1 | pass | pass | **True** | True |
| E-2 | pass | pass | **True** | True |
| E-3 | pass | fail (time) | **False** | False |
| E-4 | fail | fail | **False** | False |
| E-5 | fail (time) | fail (time) | **False** | False |

**Against the pre-declared expectations** (the pre-declaration's "Expected changes against v1", written before the runs; reported, not gated):

| pre-declared | what happened |
|---|---|
| Wrong-target acts in scene 2 fall well below 13 and the share right before acting rises; little change in scene 1; E-2 passes again in both scenes. | Scene 2: 13 to 1 of 686 steps; 0.969 to 0.998. Scene 1: 9 to 5 of 1577; 0.991 to 0.995. E-2 passes. 12 of v1's 13 wrong-target steps in scene 2 are right before acting in v1.1; the remaining one is the same step in both versions (Section 3, item 5). |
| Without the search bookings the S-tier `ObserveView.resolves` entry stays near its prior instead of collapsing to 0.200 / 0.104; views and marked checks keep positive scores; the question is no longer the first action for most doubts; scene 1's extra agent time falls, whether to 6 s is open. | The entry ended at 0.426 (scene 2, 43 updates) and 0.391 (scene 1, 12 updates), not 0.200 / 0.104, but far below its prior 0.86, because the views on doubts resolved 14 of 51 and 0 of 12 (Section 5). The question still came first for most doubts: 121 of 168 in scene 2 (v1 134 of 173) and 642 of 689 in scene 1 (v1 643 of 692). Scene 1's extra agent time stayed at 30.6 s. The question and proactive clauses of E-3 pass. |
| E-4's bins change with the entry; whether E-4 passes is open, since `Act.success` alone would have failed it in scene 1. | E-4 fails in both scenes; the failing bins moved (one in scene 2, three in scene 1, against two and five in v1). Act.success alone fails it in scene 1 (0.5-0.6: n 58, 0.541 against 0.414). |
| Searches after a refutation (item 4): fewer searches that vote again for the refuted candidate; more targets found after a refutation. The 28 scene-1 refutations of a correct leader are not addressed and are expected to repeat. | All 25 and 77 search views were fresh S180 views; none re-took the stale candidate-aware view (Section 4.2). A search left the target found (unverified or contested) after 12 of 25 and 45 of 77 searches, absent after 13 and 32. Scene 1 had 29 closed-on-nothing refutations, every one of a leader on the target's own body (Section 7, item 6). |
| Marked checks (item 5): 3 of 23 scene-2 checks no longer charged; ask3 and ask10 lose their charged empty checks. | No marked check that asked nothing was charged: 0 of 23 and 0 of 56 in B2, 0 of 0 in ask3 and 0 of 4 in ask10 (scene 2). |
| The blocked path (item 6): 4 of 358 blocked single-act steps in scene 1 decide again instead of acting on the stale status. | 4 steps in scene 1 recorded a retry "re-decided after the neighbours' check" (from the rows). |
| B0 and B1 repeat exactly apart from latencies and timestamps; B2 moves with the items above, in both directions; no direction declared for B2 - B0 or B2 - B1. | B0 and B1 are byte-identical to v1 in both scenes in every agent-visible and evaluation table (Section 7, item 1). B2 per plan: 0.833 to 0.856 in scene 2, 0.673 to 0.678 in scene 1; paired v1.1 - v1 +0.023 [-0.007, +0.069] and +0.005 [0.000, +0.011] (Section 3). |
| E-5 has the same mechanics as in v1; no direction declared. | Fails on the time clause by 0.2 s and 2.35 s (v1: 0.025 s and 1.25 s). |
| δ is expected to be 0.000 again. | 0.000 in both scenes. |

## 3. Success and identity

Per arm and scene. The k = 1 arms are on the k = 0 states only; their comparison with B2 on the same states is in Section 6. B2rep's numbers equal B2's in every table of the report and are not repeated. "Abstentions" are the abstaining steps per episode; "without an act" is the share of episodes in which no step executed an act (E-2's share leaves those out).

Scene 2:

| arm | k | success per plan [95 % CI] (episodes) | right before acting [95 % CI] (episodes with an act) | steps acting on a wrong target | abstentions per episode | episodes without an act |
|---|---|---|---|---|---|---|
| B0 | 3 | 0.532 [0.426, 0.620] (432) | 0.595 [0.479, 0.683] (432) | 175 of 612 | 0.000 | 0.000 |
| B1 | 3 | 0.743 [0.687, 0.810] (432) | 0.843 [0.792, 0.896] (432) | 68 of 649 | 0.000 | 0.000 |
| B2 | 3 | 0.856 [0.799, 0.905] (432) | 0.998 [0.993, 1.000] (418) | 1 of 686 | 0.023 | 0.032 |
| B2-noask | 1 | 0.583 [0.479, 0.681] (144) | 1.000 [1.000, 1.000] (103) | 0 of 199 | 0.326 | 0.285 |
| B2-noobserve | 1 | 0.833 [0.778, 0.889] (144) | 1.000 [1.000, 1.000] (136) | 0 of 223 | 0.042 | 0.056 |
| B2-noverify | 1 | 0.819 [0.764, 0.875] (144) | 1.000 [1.000, 1.000] (139) | 0 of 224 | 0.028 | 0.035 |
| B2-fixed | 1 | 0.785 [0.715, 0.854] (144) | 1.000 [1.000, 1.000] (141) | 0 of 219 | 0.035 | 0.021 |
| B2-frozen | 1 | 0.819 [0.764, 0.875] (144) | 0.993 [0.979, 1.000] (141) | 1 of 224 | 0.028 | 0.021 |
| B2-noproactive | 1 | 0.847 [0.792, 0.903] (144) | 1.000 [1.000, 1.000] (139) | 0 of 228 | 0.021 | 0.035 |

Scene 1:

| arm | k | success per plan [95 % CI] (episodes) | right before acting [95 % CI] (episodes with an act) | steps acting on a wrong target | abstentions per episode | episodes without an act |
|---|---|---|---|---|---|---|
| B0 | 3 | 0.434 [0.369, 0.506] (1008) | 0.688 [0.633, 0.748] (1008) | 316 of 1417 | 0.000 | 0.000 |
| B1 | 3 | 0.503 [0.438, 0.572] (1008) | 0.701 [0.638, 0.760] (1008) | 301 of 1417 | 0.000 | 0.000 |
| B2 | 3 | 0.678 [0.617, 0.738] (1008) | 0.995 [0.989, 0.999] (1000) | 5 of 1577 | 0.019 | 0.008 |
| B2-noask | 1 | 0.286 [0.238, 0.333] (336) | 1.000 [1.000, 1.000] (162) | 0 of 393 | 0.562 | 0.518 |
| B2-noobserve | 1 | 0.682 [0.622, 0.735] (336) | 0.994 [0.984, 1.000] (319) | 2 of 522 | 0.009 | 0.051 |
| B2-noverify | 1 | 0.673 [0.613, 0.729] (336) | 0.991 [0.979, 1.000] (333) | 3 of 521 | 0.009 | 0.009 |
| B2-fixed | 1 | 0.637 [0.580, 0.693] (336) | 0.979 [0.961, 0.994] (335) | 7 of 503 | 0.006 | 0.003 |
| B2-frozen | 1 | 0.619 [0.560, 0.685] (336) | 0.967 [0.946, 0.985] (335) | 11 of 497 | 0.018 | 0.003 |
| B2-noproactive | 1 | 0.676 [0.616, 0.735] (336) | 0.988 [0.976, 0.997] (333) | 4 of 523 | 0.012 | 0.009 |

Paired differences per plan [95 % CI] against the baselines; the k = 1 arms are paired with B0's and B1's k = 0 episodes (144 and 336 pairs), the k = 3 arms with all (432 and 1008). B1 - B0 is not in the report; since B0's and B1's rows are v1's byte for byte, it is v1's: +0.211 [0.123, 0.319] in scene 2 and +0.069 [0.027, 0.113] in scene 1.

| arm | scene 2: minus B0 | scene 2: minus B1 | scene 1: minus B0 | scene 1: minus B1 |
|---|---|---|---|---|
| B2 | +0.324 [0.236, 0.433] | +0.113 [0.067, 0.153] | +0.244 [0.171, 0.311] | +0.175 [0.103, 0.243] |
| B2-noask | +0.042 [-0.083, 0.188] | -0.181 [-0.271, -0.083] | -0.152 [-0.223, -0.083] | -0.217 [-0.289, -0.149] |
| B2-noobserve | +0.292 [0.201, 0.403] | +0.069 [-0.000, 0.146] | +0.244 [0.170, 0.313] | +0.179 [0.107, 0.250] |
| B2-noverify | +0.278 [0.167, 0.410] | +0.056 [-0.007, 0.118] | +0.235 [0.155, 0.307] | +0.170 [0.086, 0.247] |
| B2-fixed | +0.243 [0.139, 0.361] | +0.021 [-0.056, 0.090] | +0.199 [0.119, 0.283] | +0.134 [0.053, 0.214] |
| B2-frozen | +0.278 [0.174, 0.396] | +0.056 [-0.014, 0.118] | +0.182 [0.101, 0.262] | +0.116 [0.036, 0.196] |
| B2-noproactive | +0.306 [0.208, 0.424] | +0.083 [0.028, 0.139] | +0.238 [0.164, 0.310] | +0.173 [0.098, 0.247] |

**Where the plans fail** (from the rows). A plan that failed in truth is put in the first class that applies, in this order: an executed attempt acted on a wrong target; a step abstained or was found infeasible, so the plan stopped without acting on that call; a step ended ambiguous (an ActRaised placement the agent could not confirm, which stops the plan); every call succeeded but a side effect broke the success rule; otherwise a call failed physically with every attempt on the right target, counted by the stage it stopped at.

| scene | arm | success | wrong target | stopped without acting | stopped ambiguous | side effect only | physical failure, right target (stages) |
|---|---|---|---|---|---|---|---|
| 2 | B0 | 230 | 172 | 0 | 0 | 0 | 30 (lift 7, grasp execution 6, transport planning 6, release 5, grasp planning 5, transport execution 1) |
| 2 | B1 | 321 | 64 | 0 | 0 | 0 | 47 (grasp planning 26, release 6, transport planning 5, lift 3, return 3, transport execution 2, grasp execution 2) |
| 2 | B2 | 370 | 1 | 15 | 3 | 0 | 43 (grasp planning 24, release 10, lift 4, transport planning 4, return 1) |
| 1 | B0 | 437 | 311 | 0 | 0 | 2 | 258 (grasp planning 221, grasp execution 35, lift 1, transport planning 1) |
| 1 | B1 | 507 | 289 | 0 | 0 | 0 | 212 (grasp planning 175, grasp execution 29, lift 5, transport planning 2, transport execution 1) |
| 1 | B2 | 683 | 5 | 33 | 17 | 1 | 269 (grasp planning 244, transport planning 25) |

v1's B2 rows were 360 / 13 / 14 / 6 / 0 / 39 (scene 2) and 678 / 9 / 46 / 18 / 1 / 256 (scene 1).

1. **B2 raises success over both baselines in both scenes, at the wrist yes/no weight 0.0 pre-declared from v1's counts.** Over B0 by +0.324 [0.236, 0.433] in scene 2 and +0.244 [0.171, 0.311] in scene 1; over B1 by +0.113 [0.067, 0.153] and +0.175 [0.103, 0.243]. All four intervals lie above zero. As in v1, the gain over B1 in both scenes and E-1's pass in scene 1 hold under that weight and not under 0.5. Re-scored at 0.5, B2 - B1 is +0.009 or +0.028 in scene 2 and -0.113 or -0.028 in scene 1 under the two readings, with intervals across zero in scene 2 and across or below zero in scene 1, and scene 1's B2 - B0 has its lower bound at -0.109 or -0.038, below δ = 0 (Section 7, item 2).
2. **B2 acts on the named object.** Before acting, its target is on its own body in 0.998 and 0.995 of the episodes with an act, against B1's 0.843 and 0.701 and B0's 0.595 and 0.688. The steps acting on a wrong target are 1 of 686 in scene 2 and 5 of 1577 in scene 1, against 175 and 68 (B0, B1) and 316 and 301. In v1 they were 13 and 9. Per thousand steps (derived): B0 286 and 223, B1 105 and 212, B2 1.5 and 3.2.
3. **The better grounding alone helps in scene 2 more than in scene 1**, as in v1 and with v1's numbers, since B0 and B1 repeated v1 exactly: B1 - B0 is +0.211 [0.123, 0.319] in scene 2 and +0.069 [0.027, 0.113] in scene 1.
4. **What B2 leaves is mostly physical.** In scene 1, 269 of B2's 325 failed plans failed physically with the target right, 244 of them at grasp planning; in scene 2, 43 of 62. B2 has more grasp-planning failures on the right target than B1 in scene 1 (244 against 175) and fewer plans failing on a wrong target (5 against 289). The brainstorm of 2026-10-07 found a mechanism that bears on these grasp-planning failures and is present in v1.1: B2's planning state places the non-target objects at their candidates' uncorrected centres while B0 and B1 correct every object (Section 7, item 21).
5. **B2's wrong-target acts all ran through ActRaised** (from the rows). Scene 2's single wrong-target step is `scene2-orange_juice_1-2028-011B-1-prep_o2-0`, the same step as in v1: the obstacle `tomato_sauce_1` had four candidates, landing on the ketchup (two) and the orange juice (two), so no candidate was the tomato sauce; the agent took three views, each leaving the target unverified or contested, and then acted on an orange-juice candidate with the raised threshold (failure). In scene 1 the five wrong-target steps share one pattern: the task giver's answer confirmed the right candidate (in four of them as the first action, in the fifth after a marked check and a view), the act on the right body dropped the object and the step was re-perceived, the target was then no longer confirmed, one view did not settle it, and with the question budget spent the step acted on a wrong candidate with the raised threshold (two attempts in each step, the first on the target's own body, the second on another object or nowhere). All six steps failed. 12 of v1's 13 scene-2 wrong-target steps are right before acting in v1.1; their "cannot tell" answers (a v1 defect, item 2 of the fix wave) no longer occur (Section 4.2).
6. **B2 seldom abstains.** 0.032 and 0.008 of its episodes executed no act. B2-noask abstains instead of asking: in 0.285 and 0.518 of its episodes nothing was executed. It never acted on a wrong target, and it is below B1 in both scenes.

**Per state, for reference (not pre-declared; from the rows).** The headline is the mean over the three plan branches of every state. Read per state instead, with the direct plan alone and with the best of the three branches (an oracle choice, not a decision the agent makes):

| scene | arm | states | direct plan succeeds | any of the three plans succeeds | all three succeed | per plan (the headline) |
|---|---|---|---|---|---|---|
| 2 | B0 | 144 | 0.729 | 0.806 | 0.146 | 0.532 |
| 2 | B1 | 144 | 0.882 | 0.979 | 0.403 | 0.743 |
| 2 | B2 | 144 | 0.910 (v1 0.868) | 0.986 (v1 0.979) | 0.674 (v1 0.632) | 0.856 (v1 0.833) |
| 1 | B0 | 336 | 0.494 | 0.726 | 0.143 | 0.434 |
| 1 | B1 | 336 | 0.530 | 0.786 | 0.235 | 0.503 |
| 1 | B2 | 336 | 0.655 (v1 0.655) | 0.940 (v1 0.940) | 0.455 (v1 0.440) | 0.678 (v1 0.673) |

The headline's unit is unchanged; a change of unit would be a change of success criterion and is not made here.

**Against v1, decision by decision** (B2; from the rows, `compare_steps.py` and `rescore_yesno.py compare`).

- **Paired v1.1 minus v1**, per plan, pairs on (layout, k, plan), cluster bootstrap by parent: **+0.023 [-0.007, +0.069]** in scene 2 (432 pairs) and **+0.005 [0.000, +0.011]** in scene 1 (1008 pairs). Neither interval excludes zero; the scene-1 interval has zero as its lower end (3 decimals).
- **Scene 2:** 686 steps against v1's 683; 681 call ids in common (5 only in v1.1, 2 only in v1: plans that end at different calls). Of the common steps, 49 have a different routine sequence and 33 a different final outcome. Routine counts v1.1 / v1: Act 671 / 656, ObserveView 102 / 46, VerifyMarked 23 / 23, AskUser 162 / 168, ActRaised 8 / 27, Infeasible 15 / 14. Outcomes: success 625 / 607, failure 43 / 52, abstained 10 / 10, infeasible 5 / 4, ambiguous 3 / 10.
- **Scene 1:** 1577 steps in both; 1576 call ids in common. Of these, 50 have a different routine sequence and 44 a different final outcome. Routine counts v1.1 / v1: Act 1537 / 1530, ObserveView 90 / 86, VerifyMarked 56 / 59, AskUser 704 / 703, ActRaised 49 / 43, Infeasible 33 / 46. Outcomes: success 1250 / 1244, failure 274 / 264, abstained 19 / 19, infeasible 14 / 27, ambiguous 20 / 23.
- **The k = 1 arms** differ from v1 in their rows in every case except B2-noask's `plans.eval.jsonl` in scene 2 (Section 7, item 1); their success rates moved by at most 0.021 (scene 2: B2-noobserve +0.021, B2-noverify -0.014, B2-fixed +0.014, B2-frozen -0.007, B2-noproactive +0.014; scene 1: B2-fixed +0.003, B2-frozen +0.003, B2-noproactive -0.003; the others unchanged at 3 decimals).

## 4. What the agent did

B2 unless named. Counts in 4.1 to 4.3 are from the rows; the per-episode figures in 4.3 to 4.6 are the report's unless marked.

**4.1 Doubts and the first action taken.**

| scene | steps | confirmed at the start | contested | unverified | absent | doubts (share of steps, derived) | v1 doubts |
|---|---|---|---|---|---|---|---|
| 2 | 686 | 518 | 98 | 52 | 18 | 168 (0.245) | 173 (0.253) |
| 1 | 1577 | 888 | 546 | 141 | 2 | 689 (0.437) | 692 (0.439) |

| scene | status at the start (doubts) | AskUser first | VerifyMarked first | ObserveView first | ActRaised first | v1 (AskUser / VerifyMarked / ObserveView / ActRaised) |
|---|---|---|---|---|---|---|
| 2 | contested (98) | 78 | 10 | 10 | 0 | 89 / 10 / 2 / 0 |
| 2 | unverified (52) | 43 | 8 | 1 | 0 | 45 / 8 / 0 / 1 |
| 2 | absent (18) | 0 | 0 | 18 (search) | 0 | 0 / 0 / 18 / 0 |
| 1 | contested (546) | 504 | 41 | 1 | 0 | 504 / 44 / 0 / 0 |
| 1 | unverified (141) | 138 | 3 | 0 | 0 | 139 / 3 / 0 / 0 |
| 1 | absent (2) | 0 | 0 | 2 (search) | 0 | 0 / 0 / 2 / 0 |

- **The question came first for most doubts:** 121 of 168 in scene 2 and 642 of 689 in scene 1 (derived; v1 134 of 173 and 643 of 692). A view came first on 11 doubts of scene 2 that were not absent (v1 2) and on 1 of scene 1 (v1 0).
- **It took over during the run.** By state index, the doubts of the first third of the states began with AskUser 27, VerifyMarked 16 and ObserveView 11 times (54 doubts) in scene 2, and with AskUser 176, VerifyMarked 43 and ObserveView 2 times (221) in scene 1. In the last third the counts are AskUser 43, ObserveView 11 and VerifyMarked 2 (56), and AskUser 245 and VerifyMarked 1 (246).
- **Per doubt**, the agent took 1.52 resolution actions in scene 2 and 1.16 in scene 1 (marked checks, views taken and questions asked; v1 1.28 and 1.15), of which 0.95 and 0.99 were questions. Its agent time per doubt step has a median of 30.3 s in both scenes (mean 30.6 and 30.7 s).

**4.2 The routines and what they did.**

- **VerifyMarked** ran 23 times in scene 2 and left the target confirmed 8 times (0.348; v1 9 of 23); in scene 1, 56 and 15 (0.268; v1 14 of 59). No marked check that could ask nothing was charged (0 of 23 and 0 of 56; v1 3 of 23 in scene 2): item 5 of the fix wave.
- **ObserveView** was chosen 102 times in scene 2 and 90 times in scene 1 (v1 46 and 86).
  - **Views on doubts:** 77 in scene 2, of which 51 were available and taken and 26 unavailable at the IK check; 13 in scene 1, 12 taken and 1 unavailable. The taken views left the target confirmed 14 times in scene 2 (0.275 of 51) and 0 times in scene 1 (of 12). In v1 no view on a doubt confirmed a target (0 of 12 and 0 of 8). After a view that did not confirm, the target was contested 37 and 11 times and unverified 26 and 2 times (from the rows; in v1 contested 10 and 6, unverified 2 and 2).
  - **Search views** (the target absent): 25 in scene 2 and 77 in scene 1, every one available and every one the fresh view S180 (v1: 8 of 26 and 75 of 77 searches re-took the stale candidate-aware view aimed at the refuted leader; item 4 of the fix wave). After the search the target was found, as unverified (10 and 38) or contested (2 and 7), in 12 of 25 and 45 of 77 searches, and still absent in 13 and 32. The search views are no longer booked as resolution actions or as `ObserveView.resolves` updates (item 3): that entry's 51 and 12 updates are exactly the 51 and 12 views taken on doubts (Section 5).
  - **Availability:** every unavailable view (26 and 6) failed at the IK; none was blocked by a neighbour hypothesis.
- **AskUser:**
  - **Scene 2:** 152 "which" questions, 126 answered with a letter (each confirming the target) and 26 "none"; no "cannot tell" (v1 18 of 158, each where the right body's mark was not drawn; item 2 of the fix wave). 10 "on the table?" questions, all answered "yes".
  - **Scene 1:** 685 "which" questions (634 letters, 51 "none", no "cannot tell"; v1 631 / 50 / 3) and 19 "on the table?" questions, all "yes".
- **Acting:**
  - **Retries:** in scene 2, 8 steps were re-perceived after a drop and 7 ran a second attempt (v1 14 and 12); no leader was refuted by the gripper closing on nothing (v1 1). In scene 1, 9 steps were re-perceived after a drop, 29 had their leader refuted by closing on nothing (each a leader on the target's own body; Section 7, item 6; v1 28), 4 were decided again after the blocked neighbours' check had changed the target's status (item 6 of the fix wave; v1 acted on the stale status in 4 steps), and 14 ran a second attempt (v1 16). The loop's grasp-attempt counter stands at 1 in 8 and 38 steps (v1 56 and 298; item 1 of the fix wave counts only a retry that runs).
  - **Stopped steps:** 10 and 19 steps abstained, and 5 and 14 were infeasible (report, agent outcomes; v1 10 / 19 and 4 / 27).
  - **Raised acts:** ActRaised ran 8 times in scene 2 and 49 times in scene 1 (v1 27 and 43); Section 7, item 5.

**4.3 Questions and proactive clarifications.**

- **In-loop questions.** 162 in scene 2: 0.375 per episode, and 150 of the 432 episodes asked at least one (0.347; v1 168, 0.389, 153). 704 in scene 1: 0.698 per episode, 641 of 1008 episodes (0.636; v1 703, 0.697, 638). The budget is one question per target per episode.
- **Proactive clarifications.** Each shows both names' candidates in one marked image and asks the task giver one question per name; the answers become bindings (shape bin, exclusion) and a distinctness fact. None was skipped, and each pair was asked in one state (E-3). The same first states and the same answers as in v1:
  - **Scene 2:** 3, all in the run's first state (`scene2-butter_1-2028-019B`, k = 2). They bound butter and cream cheese box to the flat bin, ketchup, milk and orange juice to tall, and tomato sauce to medium, and recorded three distinctness facts.
  - **Scene 1:** 1 (ketchup ~ tomato sauce), in the first state (`standard-2026-044B`, k = 2). It bound ketchup to tall and tomato sauce to medium, and recorded one fact.
  - **Direct cost**, by ruling R-63 the count times the ask cost per environment: 90 s in scene 2 and 30 s in scene 1 (derived); counted per question, 180 s and 60 s. It is in no episode's agent time.
  - **The k = 1 runs** began with another state (`scene2-ketchup_1-2028-002A` and `standard-2026-033A`, k = 0). There the task giver answered "none" for butter, so in scene 2 that pair's clarification bound only the cream cheese box (from the rows), as in v1.

**4.4 Time.**

| scene | agent time per episode, median / mean (s) | episodes with at most 6 s (from the rows) | total time per episode, median / mean (s) | B1 total time, median / mean (s) | extra over B1, agent / total (paired medians, s) | resolution actions per episode (loop flag) |
|---|---|---|---|---|---|---|
| 2 | 0.3 / 12.3 | 0.650 | 30.2 / 34.6 | 16.5 / 19.1 | 0.3 / 0.8 | 0.167 |
| 1 | 30.6 / 22.3 | 0.364 | 47.775 / 42.1 | 13.775 / 15.3 | 30.6 / 30.45 | 0.067 |

The means are from the rows. v1: 0.3 / 12.3 and 30.6 / 22.2 (agent), 0.646 and 0.367 (at most 6 s), 0.137 and 0.131 (resolution actions). The agent time is mostly the in-loop question: an episode with a question carries 30 s plus 0.3 s for each wrist yes/no, so the median follows the share of episodes with a question (0.347 in scene 2, 0.636 in scene 1). The loop flags marked checks and views taken on doubts as resolution actions, not questions and no longer search views, so the last column leaves the questions and the searches out; v1's 0.131 in scene 1 included 65 search views.

**4.5 The ask-cost sweep** (spec 9.5). The sweep runs ran at k = 1 from empty stores; the 30 s point is B2 restricted to its k = 0 states, which had learned over all its 144 and 336 states. Success, questions, the medians and the resolution actions are the report's `ask_sweep`; the agent-time means and the first actions are from the rows.

Scene 2 (144 episodes per point):

| ask cost (s) | success per plan [95 % CI] | questions per episode | agent time per episode, median / mean (s) | total time median (s) | resolution actions per episode | first action of the doubts |
|---|---|---|---|---|---|---|
| 3 | 0.861 [0.799, 0.917] | 0.396 | 0.3 / 2.0 | 27.875 | 0.076 | AskUser 51, ObserveView 6 (57) |
| 10 | 0.889 [0.833, 0.938] | 0.396 | 0.3 / 5.1 | 29.025 | 0.181 | AskUser 40, ObserveView 14, VerifyMarked 3 (57) |
| 30 (B2) | 0.861 [0.799, 0.917] | 0.375 | 0.3 / 12.1 | 30.175 | 0.111 | AskUser 44, ObserveView 7, VerifyMarked 5 (56) |
| 100 | 0.826 [0.764, 0.889] | 0.347 | 0.3 / 36.4 | 29.850 | 0.396 | AskUser 19, VerifyMarked 19, ObserveView 19 (57) |

Scene 1 (336 episodes per point):

| ask cost (s) | success per plan [95 % CI] | questions per episode | agent time per episode, median / mean (s) | total time median (s) | resolution actions per episode | first action of the doubts |
|---|---|---|---|---|---|---|
| 3 | 0.702 [0.643, 0.756] | 0.676 | 3.6 / 3.6 | 28.650 | 0.101 | AskUser 222 (222) |
| 10 | 0.673 [0.610, 0.732] | 0.670 | 10.6 / 8.3 | 29.650 | 0.146 | AskUser 211, VerifyMarked 7, ObserveView 1 (219) |
| 30 (B2) | 0.673 [0.613, 0.735] | 0.658 | 30.6 / 21.0 | 46.500 | 0.065 | AskUser 204, VerifyMarked 17 (221) |
| 100 | 0.670 [0.607, 0.732] | 0.661 | 100.6 / 67.6 | 116.325 | 0.134 | AskUser 196, VerifyMarked 16, ObserveView 8 (220) |

1. **The number of questions hardly moves with their cost**, as in v1. From 3 s to 100 s the in-loop questions per episode go from 0.396 to 0.347 in scene 2 and from 0.676 to 0.661 in scene 1, and success stays within each other's intervals. What moves is the time charged: in scene 1 the median agent time per episode is 3.6, 10.6, 30.6 and 100.6 s.
2. **At 100 s the marked check or a view came first more often**: 38 of 57 doubts in scene 2 and 24 of 220 in scene 1, against 6 of 57 (all views) and 0 of 222 at 3 s (derived from the table). In v1 these were 28 of 56 and 31 of 221. The question count fell little.
3. **Why the question stays.** The policy scores a routine by (p after - p now) / cost. For a contested or unverified target, p now is GroundHome.right's 0.30 and the question's p after is AskUser.right's 1.0, and v1.1, like v1, updates neither entry (Section 7, item 11), so the question's score is positive at every ask cost: 0.023 per second at 30 s (0.70 / 30), 0.007 at 100 s. A marked check or a view comes first only where its predicted p after puts its score above the question's. At the end of B2's runs (the stored table read as the posterior mean; derived) the S-tier view predicts 0.426 in scene 2 and 0.391 in scene 1, the C tier 0.478 (scene 2 only), and the marked check's cells lie between 0.340 and 0.714 (Section 5); these are above v1's collapsed values (0.200 and 0.104 for the S-tier view) and are why a view or a marked check was taken first on 29 of the 150 doubts of scene 2 that were not absent, but still mostly below what would put them ahead of a 30 s question in scene 1 (45 of 687).

**4.6 Cold against warm.** Leaving out the run's first state, which paid the proactive clarifications:

| scene | B2 success, all states (cold) | without the first state (warm) | agent time per episode, cold / warm (s) |
|---|---|---|---|
| 2 | 0.856 [0.799, 0.905] (432) | 0.862 [0.810, 0.909] (429) | 0.3 / 0.3 |
| 1 | 0.678 [0.617, 0.738] (1008) | 0.679 [0.618, 0.739] (1005) | 30.6 / 30.6 |

The first state's clarifications (90 s and 30 s by R-63) are not in the step accounting, so the cold and warm agent times are equal. Success changes by +0.006 and +0.001 without the first state (derived). With one first state per run, this comparison has three episodes per scene.

## 5. Calibration and learning

B2's table, from the priors of `priors_v1.json` (pseudo-count 10). Every update is one point: its predicted p before the update against the outcome. Bins are by the integer index floor(10 p). The n, predicted and realised values are the report's; the composition of each bin by table entry is from the rows and may differ from the report's bins by a few updates at the bin edges (in scene 1 the rows put 339 and 268 updates in the 0.7-0.8 and 0.8-0.9 bins against the report's 334 and 273); the gaps are derived.

Scene 2 (869 updates, Brier 0.098; v1 785, 0.097):

| bin | n | predicted | realised | gap | updates by entry (from the rows) |
|---|---|---|---|---|---|
| 0.4-0.5 | 40 | 0.450 | 0.450 | 0.000 | ObserveView.resolves 33, Act.success 5, VerifyMarked.resolves 2 |
| 0.5-0.6 | 26 | 0.533 | 0.231 | 0.302 | VerifyMarked.resolves 11, ObserveView.resolves 8, Act.success 7 |
| 0.6-0.7 | 17 | 0.630 | 0.294 | 0.336 | VerifyMarked.resolves 8, Act.success 5, ObserveView.resolves 4 |
| 0.7-0.8 | 106 | 0.759 | 0.774 | 0.015 | ObserveView.available 78, Act.success 18, ObserveView.resolves 4, ObserveView.right 3, VerifyMarked.right 3 |
| 0.8-0.9 | 250 | 0.864 | 0.868 | 0.004 | Act.success 220, ObserveView.available 18, ObserveView.right 10, ObserveView.resolves 2 |
| 0.9-1.0 | 430 | 0.938 | 0.963 | 0.025 | Act.success 421, ObserveView.available 6, VerifyMarked.right 3 |

Scene 1 (1733 updates, Brier 0.133; v1 1781, 0.130):

| bin | n | predicted | realised | gap | updates by entry (from the rows) |
|---|---|---|---|---|---|
| 0.2-0.3 | 14 | 0.271 | 0.286 | 0.015 | Act.success 14 |
| 0.3-0.4 | 33 | 0.361 | 0.242 | 0.119 | VerifyMarked.resolves 20, Act.success 13 |
| 0.4-0.5 | 57 | 0.463 | 0.316 | 0.147 | Act.success 39, VerifyMarked.resolves 14, ObserveView.resolves 4 |
| 0.5-0.6 | 76 | 0.541 | 0.368 | 0.173 | Act.success 58, VerifyMarked.resolves 15, ObserveView.resolves 3 |
| 0.6-0.7 | 157 | 0.652 | 0.618 | 0.034 | Act.success 147, VerifyMarked.resolves 7, ObserveView.resolves 2, VerifyMarked.right 1 |
| 0.7-0.8 | 334 | 0.736 | 0.695 | 0.041 | Act.success 336, ObserveView.resolves 2, VerifyMarked.right 1 (rows: 339) |
| 0.8-0.9 | 273 | 0.857 | 0.853 | 0.004 | Act.success 264, ObserveView.available 2, ObserveView.resolves 1, VerifyMarked.right 1 (rows: 268) |
| 0.9-1.0 | 789 | 0.930 | 0.939 | 0.009 | Act.success 691, ObserveView.available 88, VerifyMarked.right 10 |

Per entry (report `by_routine`; the prior's p in brackets; v1 in the last columns):

| entry | scene 2: n, predicted, realised | scene 1: n, predicted, realised | v1 scene 2 | v1 scene 1 |
|---|---|---|---|---|
| Act.success (0.88) | 676, 0.900, 0.925 | 1562, 0.814, 0.800 | 673, 0.884, 0.902 | 1550, 0.819, 0.803 |
| ObserveView.available (S 0.88, C 0.99) | 102, 0.784, 0.745 | 90, 0.923, 0.933 | 46, 0.814, 0.783 | 86, 0.887, 0.849 |
| ObserveView.resolves (0.86) | 51, 0.513, 0.275 | 12, 0.585, 0.000 | 36, 0.423, 0.000 | 73, 0.255, 0.000 |
| ObserveView.right (0.76) | 13, 0.831, 1.000 | - | - | - |
| VerifyMarked.resolves (0.60) | 21, 0.562, 0.381 | 56, 0.458, 0.268 | 23, 0.568, 0.391 | 59, 0.449, 0.237 |
| VerifyMarked.right (0.60 to 0.90 by condition) | 6, 0.814, 1.000 | 13, 0.873, 0.923 | 7, 0.829, 1.000 | 13, 0.884, 0.923 |

| scene | drift: first third of the states, n, predicted, realised | last third | regret per step, mean (median) |
|---|---|---|---|
| 2 | 334, 0.823, 0.760 | 282, 0.879, 0.926 | 2.90 s (0.0) over 686 steps |
| 1 | 645, 0.794, 0.747 | 541, 0.810, 0.824 | 2.11 s (0.0) over 1577 steps |

**The table after the runs** (B2's `store/capability.json`; p is the posterior mean, the update count is n minus the pseudo-count 10; from the rows). Scene 2 holds 24 entries, scene 1 20.

- **ObserveView.resolves:** tier S 0.426 after 43 updates in scene 2 (14 successes; v1 0.200 after 33, no success) and 0.391 after 12 in scene 1 (no success; v1 0.104 after 73); tier C 0.478 after 8 (scene 2 only; no success; v1 0.662 after 3).
- **ObserveView.available:** tier S 0.784 after 88 updates and 0.928 after 90; tier C 0.746 after 14 (scene 2 only).
- **ObserveView.right:** tier S 0.882 after 10.4 weighted updates (scene 2 only; the entry was never updated in v1).
- **VerifyMarked.resolves:**
  - scene 2: all candidates visible, one candidate 0.429 after 11 updates; two candidates 0.714 after 4; the not-all-visible cells have 1 to 3 updates;
  - scene 1: all visible, two candidates 0.340 after 37; not all visible, one candidate 0.474 after 9; all visible, one candidate 0.467 after 5; the other cells have at most 2 updates.
- **VerifyMarked.right:** 0.758 and 0.919 in scene 2 (one and two candidates, all visible; 2.4 weighted updates each); 0.944 in scene 1 (two candidates, all visible, 8 weighted updates); the other cells at most 1.
- **Act.success:** 12 cells in scene 2, from 0.527 (blocked clearance, flat object; 20 updates) to 0.971 (free, tall; 167). 8 cells in scene 1, from 0.295 (blocked, flat; 47) to 0.943 (near, medium; 324).
- **Never updated:** GroundHome.right, AskUser.right and YesNoCheck.detect have no learned entry in either scene; ObserveView.right has none in scene 1 (Section 7, item 11).

**The knowledge after the runs** (B2's `store/knowledge_<scene>.json`): as in v1. Scene 2: seven bindings (alphabet soup medium, butter flat, cream cheese box flat, ketchup tall, milk tall, orange juice tall, tomato sauce medium), three distinctness facts, and extents recorded for the tall (428), flat (124) and medium (73) bins. Scene 1: four bindings (alphabet soup medium, cream cheese box flat, ketchup tall, tomato sauce medium), one fact, and extents for the medium (641) and flat (609) bins.

1. **Act.success is calibrated in aggregate and in its upper bins, not in its low cells; the resolve entries are not calibrated.** Act.success predicts 0.900 against a realised 0.925 over 676 updates in scene 2 and 0.814 against 0.800 over 1562 in scene 1. Its own bins are within 0.05 from 0.7 up in scene 2 and from 0.6 up in scene 1 (from the rows), but not below:
   - **Scene 1:** its 271 updates below 0.7 predict 0.571 against a realised 0.513, and its 0.5-0.6 bin predicts 0.541 against 0.414 (n 58), so Act.success alone would fail E-4 in scene 1, as in v1 (0.534 against 0.382, n 55).
   - **Scene 2:** its 17 updates below 0.7, in no bin of 20, predict 0.550 against 0.412 (from the rows).
   - **The resolve entries:** 66 of their 72 updates in scene 2 and 65 of 68 in scene 1 lie below 0.7 (from the rows), and there the predictions exceed the outcomes: ObserveView.resolves 0.513 against 0.275 and 0.585 against 0.000, VerifyMarked.resolves 0.562 against 0.381 and 0.458 against 0.268. The resolve priors came from stage 1 and check 3 (0.86 for a view, 0.60 for the marked check). The agent's own rule for "resolves" (the status turns confirmed) was met far less often: 0.275 and 0.000 of the time for a view, 0.381 and 0.268 for the marked check.
2. **The views' entry now measures views on doubts only.** With item 3 of the fix wave the search views book no `ObserveView.resolves` update: the entry's 51 and 12 updates are the 51 and 12 views taken on doubts (Section 4.2), against v1's 36 and 73 updates of which 24 and 65 were searches. Read this way the entry still over-predicts: its S-tier prior 0.86 came from stage 1, where "resolves" meant that the first view landed on the right body, while in the loop it means that the status turns confirmed, which one view can do only with the right second witness. Three mechanisms can produce the remaining gap, and the data so far do not separate them: the prior's level (0.86 against realised rates of 0.275 and 0.000), the pooling of conditions under one prior (the marked check's single 0.60 covers cells that realised 1.00, 0.27 and 0.17 in scene 2), and the pseudo-count 10, under which a cell adjusts slowly (scene 2's C-tier view still predicts 0.478 after 8 failures). Separating them is an offline check on the stored tables and is not part of this evaluation (`PROJECT.md`, Section 6.4).
3. **The learning changed the policy**, as in v1 but less completely. The marked check as first action fell from 16 to 2 doubts (scene 2) and from 43 to 1 (scene 1) between the first and the last third of the states (Section 4.1); the views as first action stayed at 11 in scene 2 and fell from 2 to 0 in scene 1. Where the marked check and the views score below the question (0.023 per second at 30 s), the question is the only action left with a positive score.
4. **The table follows the run.** The realised rate rose from the first to the last third of the states (0.760 to 0.926 and 0.747 to 0.824), and the predicted rate rose with it, more slowly (0.823 to 0.879 and 0.794 to 0.810). In the first third the table predicted above the realised rate by 0.063 and 0.047; in the last third it predicted below it by 0.047 and 0.014 (derived).
5. **Regret.** The regret per step is 2.90 s and 2.11 s on average over all steps, with a median of 0. Most steps spent nothing on resolution (518 and 888 were confirmed at the start), and a step whose only routine was a question that left the leader on the right body has none. The regret is a lower bound: the cheapest routine counted is one that was tried.

## 6. The ablations

Every ablation ran at k = 1: 48 states and 144 episodes in scene 2, 112 and 336 in scene 1, a third of B2's. Each was compared with B2 on the same k = 0 episodes (the report's `vs_B2` and the paired differences B2 minus the ablation). B2 on those episodes scores 0.861 [0.799, 0.917] in scene 2 and 0.673 [0.613, 0.735] in scene 1. Its median total time there is 30.175 and 46.500 s and its questions per episode 0.375 and 0.658 (the sweep's `B2_same_k`).

Scene 2:

| arm | success per plan | B2 minus the arm [95 % CI] (144 pairs) | questions per episode | agent time median (s) | total time median (s) | resolution actions per episode | v1: B2 minus the arm |
|---|---|---|---|---|---|---|---|
| B2-noask | 0.583 [0.479, 0.681] | +0.278 [0.167, 0.389] | 0.000 | 0.3 | 15.275 | 0.194 | +0.264 [0.174, 0.354] |
| B2-noobserve | 0.833 [0.778, 0.889] | +0.028 [-0.028, 0.076] | 0.382 | 0.3 | 30.000 | 0.090 | +0.035 [0.000, 0.076] |
| B2-noverify | 0.819 [0.764, 0.875] | +0.042 [-0.007, 0.090] | 0.368 | 0.3 | 29.900 | 0.278 | +0.014 [-0.063, 0.076] |
| B2-fixed | 0.785 [0.715, 0.854] | +0.076 [0.014, 0.139] | 0.340 | 0.3 | 29.975 | 2.701 | +0.076 [0.014, 0.139] |
| B2-frozen | 0.819 [0.764, 0.875] | +0.042 [-0.007, 0.090] | 0.326 | 0.3 | 29.850 | 0.674 | +0.021 [-0.042, 0.069] |
| B2-noproactive | 0.847 [0.792, 0.903] | +0.014 [-0.028, 0.056] | 0.347 | 0.3 | 30.075 | 0.389 | +0.014 [-0.049, 0.062] |

Scene 1:

| arm | success per plan | B2 minus the arm [95 % CI] (336 pairs) | questions per episode | agent time median (s) | total time median (s) | resolution actions per episode | v1: B2 minus the arm |
|---|---|---|---|---|---|---|---|
| B2-noask | 0.286 [0.238, 0.333] | +0.387 [0.339, 0.438] | 0.000 | 1.2 | 1.500 | 0.333 | +0.378 [0.327, 0.429] |
| B2-noobserve | 0.682 [0.622, 0.735] | -0.009 [-0.033, 0.012] | 0.670 | 30.3 | 43.850 | 0.048 | -0.018 [-0.042, 0.006] |
| B2-noverify | 0.673 [0.613, 0.729] | +0.000 [-0.030, 0.027] | 0.670 | 30.3 | 46.400 | 0.051 | -0.009 [-0.039, 0.021] |
| B2-fixed | 0.637 [0.580, 0.693] | +0.036 [-0.015, 0.080] | 0.527 | 8.9 | 44.150 | 4.917 | +0.030 [-0.021, 0.077] |
| B2-frozen | 0.619 [0.560, 0.685] | +0.054 [0.012, 0.095] | 0.530 | 10.65 | 37.725 | 1.190 | +0.048 [0.006, 0.089] |
| B2-noproactive | 0.676 [0.616, 0.735] | -0.003 [-0.030, 0.027] | 0.670 | 30.6 | 46.450 | 0.113 | -0.015 [-0.042, 0.015] |

1. **Asking against abstaining.** Without the in-loop question the step abstains instead, and success falls by 0.278 [0.167, 0.389] in scene 2 and 0.387 [0.339, 0.438] in scene 1.
   - **Against B2's gain over B0:** in scene 1 this exceeds B2's whole gain over B0 (+0.244 over all states). B2-noask is below B0 there (-0.152 [-0.223, -0.083]) and below B1 in both scenes (-0.181 and -0.217, Section 3).
   - **What B2-noask did:** it executed no act in 0.285 and 0.518 of the episodes, and what it did act on was always the target (0 wrong-target steps). Its scene-2 plan outcomes equal v1's (its `plans.eval.jsonl` is byte-identical, though its step records differ; Section 7, item 1).
   - **What is measured:** the contrast is asking against abstaining. The question's value over acting without doubt handling is bounded by B2 - B1 (+0.113 and +0.175), which holds at the wrist yes/no weight 0.0 and not at 0.5 (Section 7, item 2).
2. **Views and the marked check add nothing measurable here**, as in v1. B2 minus B2-noobserve is +0.028 [-0.028, 0.076] in scene 2 and -0.009 [-0.033, 0.012] in scene 1. B2 minus B2-noverify is +0.042 [-0.007, 0.090] and +0.000 [-0.030, 0.027], with intervals across zero. B2 relied on them more than in v1 in scene 2 (14 views and 8 marked checks confirmed a target there) and as little in scene 1 (0 views, 15 marked checks); the questions did most of the resolving.
3. **Capability planning against the fixed order.** B2's success is higher in scene 2 (+0.076 [0.014, 0.139]) and not distinguishable in scene 1 (+0.036 [-0.015, 0.080]). The fixed order took views on every doubt: 2.70 and 4.92 resolution actions per episode, 389 and 1652 available views, of which 18 and 55 confirmed a target (from the rows). It asked fewer questions (0.340 and 0.527 per episode against B2's 0.375 and 0.658). In scene 1 its median agent time was 8.9 s against B2's 30.6 s, and in both scenes its median total time was lower than B2's (29.975 against 30.175 s, and 44.150 against 46.500 s). This is E-5's failed time clause.
4. **Learning the table, with the k = 1 caveat of item 6.** The table B2 used on these episodes had learned over all three perturbations, three times as many states as the frozen arm ran. On that footing B2 minus B2-frozen is +0.042 [-0.007, 0.090] in scene 2 and +0.054 [0.012, 0.095] in scene 1: a gain in scene 1, none measurable in scene 2 (v1: +0.021 and +0.048). With the priors' high resolve rates the frozen agent kept taking views and marked checks (from the rows): 93 and 320 available views on doubts, confirming 13 and 41; 4 and 80 marked checks, confirming 2 and 16. It asked 0.326 and 0.530 questions per episode. Its median agent time was 0.3 and 10.65 s, against B2's 0.3 and 30.6 s. The corrector, the extent statistics and the bindings learned in both arms.
5. **The proactive clarification has no measurable effect.** B2 minus B2-noproactive is +0.014 [-0.028, 0.056] and -0.003 [-0.030, 0.027]. The questions per episode are 0.347 and 0.670 without it, against B2's 0.375 and 0.658 on the same episodes.
6. **The k = 1 caveat.** Each ablation learned from an empty store over its own 48 or 112 states in its own seeded order. B2's k = 0 episodes come from a run that had learned over all three perturbations, three times as many states. So "B2 minus the ablation" also carries B2's larger experience wherever the part under test learns: the table, the corrector, the bindings, the extents. The sweep runs use B2's configuration at k = 1 apart from the ask cost. They reached 0.861, 0.889 and 0.826 in scene 2 and 0.702, 0.673 and 0.670 in scene 1, against B2's 0.861 and 0.673 on the same episodes (Section 4.5). B2's value lies within their range in both scenes, so in these runs the larger experience did not show as higher success. The intervals of the k = 1 comparisons are those of 144 and 336 pairs in 24 and 56 parents.

## 7. Limits and what the numbers do not say

1. **The noise floor is zero because the pipeline reproduced itself, and the one-shot arms reproduced v1.** B2 and B2rep differ only in latency, wall-clock and timestamp fields (from the rows, `fielddiff.py`, every field of every file compared):
   - `order.json`, `plans.jsonl`, `steps.eval.jsonl`, `plans.eval.jsonl`, `store/corrector.json` and `store/meta.json` are byte-identical, and so is every image (220 and 1468 files);
   - `steps.jsonl` and `store/cases.jsonl` differ only in `actions[].answers[].latency_s` and `actions[].result.grounding.latency_s` (Molmo's and SAM3's latencies); `calls.eval.jsonl` only in `plan_wall`, `rollout.wall` and `stages[].wall`; `meta.json` only in `started`; `store/capability.json` only in `entries[].updated` and `store/knowledge_<scene>.json` only in `bindings.<name>.created`.
   B0 and B1, whose one-shot path no change touched, reproduced v1 in both scenes: `order.json`, `steps.jsonl`, `plans.jsonl`, `steps.eval.jsonl` and `plans.eval.jsonl` are byte-identical to v1's; `calls.eval.jsonl` differs only in the three wall fields; `meta.json` in `started`, `version` and the six agent-module hashes; the store files in `version` and the update times. With one Molmo client, greedy decoding, the cached language prior and seeded executors, the runs were reproducible decision for decision across two days and a code version. δ is 0.000 in both scenes, so it measures no run-to-run variation, and E-1's bar reduces to a lower bound of at least 0. A rerun under another server version, model build or load is not covered by δ. Of the k = 1 arms, only B2-noask's scene-2 `plans.eval.jsonl` equals v1's byte for byte; every other k = 1 table differs from v1 somewhere.
2. **The wrist yes/no weight: the decision and both readings.**
   - **The decision.** The weight 0.0 was pre-declared from v1's full-run counts (false-"no" rates 0.199 and 0.265, above the v1 rule's 0.15), not from the smoke runs (v1's ruling R-68). Every run asked the question and logged the answer (0.3 s charged).
   - **The answers against the last attempt's leader landing**, as the pre-declaration's rule reads them (B2; final verdicts only; from the rows):

     | scene | steps (with a wrist yes/no in the final verdict) | right: yes / no (false-"no" rate) | wrong: yes / no (detection rate) | the rule's false-"no" clause on these counts | v1 |
     |---|---|---|---|---|---|
     | 2 | 686 (302) | 302: 247 / 55 (0.182) | 0 | 0.182 above 0.15: weight 0 | 297: 0.199; wrong 4: 0 detected |
     | 1 | 1577 (1461) | 1457: 1061 / 396 (0.272) | 4: 0 / 4 (1.000) | 0.272 above 0.15: weight 0 | 1443: 0.265; wrong 6: 3 detected |

     No answer other than "yes" or "no" occurred. A step without a yes/no in its final verdict executed no act, or its leader was not visible in the wrist frame (384 and 116 steps). Pooled over the nine other runs that ask it, all at k = 1, the counts are: scene 2, 848 right cases (153 "no", 0.180) and 0 wrong; scene 1, 3977 right (1043 "no", 0.262) and 22 wrong (16 detected, 0.727). These runs repeat the same 48 and 112 states, so their counts are not independent of each other or of B2.
   - **The re-scoring at 0.5.** Each of B2's steps whose agent outcome is its final verdict's outcome was rebuilt from its logged evidence with `verdict_from`, first at 0.0, then at 0.5, with the loop's raised-threshold rule for ActRaised. These are 671 of 686 steps in scene 2 and 1544 of 1577 in scene 1. Of the steps left out, 14 and 9 never acted and have no verdict; the other 1 and 24 abstained or were infeasible after a failed attempt. At 0.0 every logged outcome is reproduced (0 mismatches). At 0.5 only placed successes change: a wrist "no" makes them ambiguous. Two readings of plan success follow:
     - **(a) an ambiguous step counts as a failed step**, so its plan fails;
     - **(b) the truth rule:** the driver stops a plan after a step that is not a success, so an ambiguous preparation step fails the plan (the target's call is never made), while an ambiguous last step leaves the simulator's success standing.

     | scene | reading | steps turned ambiguous (preparation / last call) | plans losing their success | B2 success per plan [95 % CI] | B2 - B1 | B2 - B0 |
     |---|---|---|---|---|---|---|
     | 2 | as run (0.0) | - | - | 0.856 [0.799, 0.905] | +0.113 [0.067, 0.153] | +0.324 [0.236, 0.433] |
     | 2 | 0.5, (a) | 49 (41 / 8) | 45 | 0.752 [0.701, 0.806] | +0.009 [-0.044, 0.065] | +0.220 [0.111, 0.343] |
     | 2 | 0.5, (b) | 49 (41 / 8) | 37 | 0.771 [0.718, 0.824] | +0.028 [-0.021, 0.076] | +0.238 [0.132, 0.356] |
     | 1 | as run (0.0) | - | - | 0.678 [0.617, 0.738] | +0.175 [0.103, 0.243] | +0.244 [0.171, 0.311] |
     | 1 | 0.5, (a) | 347 (252 / 95) | 290 | 0.390 [0.327, 0.453] | -0.113 [-0.182, -0.040] | -0.044 [-0.109, 0.024] |
     | 1 | 0.5, (b) | 347 (252 / 95) | 204 | 0.475 [0.419, 0.530] | -0.028 [-0.099, 0.045] | +0.042 [-0.038, 0.119] |

     The n is 432 and 1008 plans and pairs throughout. B2rep re-scores identically, so δ stays 0.000 under both readings. v1's rows were 0.725 / 0.745 (scene 2) and 0.388 / 0.472 (scene 1), with B2 - B1 -0.019 / +0.002 and -0.115 / -0.031. As in v1, under either 0.5 reading the interval of B2 - B1 no longer lies above zero in either scene (in scene 1 under (a) it lies below zero), and the scene-1 lower bound of B2 - B0 falls below 0 (-0.109 and -0.038). The headline's dependence on the weight is therefore unchanged by the code corrections.
   - **What the re-scoring holds fixed: the actions.** A run at 0.5 would have diverged after its first changed verdict. An ambiguous verdict books no table update, a wrist "yes" at 0.5 would have booked pending identity updates, and later choices would have followed the different table. The numbers are a first-order reading of the logged run, not a run at 0.5.
   - **The count sees final verdicts only.** A non-final attempt's wrist answer is not recorded, and a step is labelled by its last executed attempt.
3. **What the agent's time leaves out.** The executor's seconds are reported as the total time beside it (Sections 2 and 4.4); the proactive clarification is counted separately (90 s and 30 s by R-63, or 180 s and 60 s per question); GroundHome's 2.0 s per grounding is charged in no arm; the charges are fixed costs, not measured latencies.
4. **The k = 1 runs see a third of the states**: 48 of 144 in scene 2 and 112 of 336 in scene 1. B2 at a given k = 0 state has learned from more states than an ablation at the same state; the paired differences of Section 6 carry that (Section 6, item 6). The sweep's 30 s point is B2 restricted to k = 0; its report entry counts 0 proactive clarifications only because B2's first state was a k = 2 state.
5. **The raised verification threshold is reached only by a human "yes", which no v1.1 path produces.** The identity weights are: human "yes" 1.0, agreement with status confirmed 0.8, wrist "yes" 0.5 (0 in these runs). So every ActRaised placement ends ambiguous or fails: 8 raised steps in scene 2 (3 ambiguous, 5 failed; v1 20) and 48 in scene 1 (20 ambiguous, 28 failed; v1 40). The table learns nothing from the ambiguous ones. Plan success is the simulator's and is not affected, except that an ambiguous preparation step stops its plan: 3 and 17 plans stopped this way (Section 3). All six wrong-target steps of this evaluation were raised acts (Section 3, item 5).
6. **The closed-on-nothing rule refuted correct leaders (bias 1), as in v1.** When the gripper closes on nothing, the leader is refuted and the step retries. In B2 every refuted leader was on the target's own body: 0 cases in scene 2 (v1 1 of 1) and 29 of 29 in scene 1 (v1 28 of 28). In scene 1 those 29 steps ended abstained (17), infeasible (7), failed (4) and succeeded (1). The pre-declared rule stands, and no change of the fix wave addressed it. Closing on nothing with the right leader is a grasp that missed the right body, and the rule reads it as a wrong identity; the pose's offset toward the camera (bias 1) is the subject of the queued validation ([capability-amodal-transfer-results.md](capability-amodal-transfer-results.md), Sections 9 and 9.1).
7. **The distinctness fact has no exclusion effect**, as in v1 (R-25): the facts (3 and 1) are remembered and guard the clarification budget but exclude nothing beyond the bins.
8. **The planning state is partly true**, as in v1 (design Section 11). The movable objects outside the task's working set stand at their true poses. A working object without a leader is parked 2 m behind the robot base: 73 act actions in scene 2 and 4 in scene 1 planned with a parked object (from the rows; v1 70 and 4). z, tilt and the cans' yaw come from the true state through `estimate_to_state`.
9. **View availability under hypotheses uses one IK solution** (deviation E22c). In B2 no view was unavailable for a hypothesis: all 26 and 6 unavailable views failed at the IK.
10. **The corrector applies to home-camera clouds only** (R-22, R-38). In 39 steps in scene 2 and 53 in scene 1 the pose of the step's last act had a non-home supporting cloud and was not corrected (from the rows; v1 24 and 38; the agent took more views in v1.1).
11. **Entries v1.1 never updates.** YesNoCheck.detect (the weight is a constant); GroundHome.right and AskUser.right (a doubt's p now stays 0.30 and the question's predicted value 1.0, which keeps the question's score positive at every ask cost, Section 4.5); ObserveView.right in scene 1 (no view resolved there; in scene 2 it was updated 13 times, all successes).
12. **The "on the table?" question is a presence test.** B2 asked it 10 and 19 times, always answered "yes".
13. **Plan success follows the pilot's side-effect rule.** B2 had 1 and 2 plans with a side-effect violation; in 0 and 1 of them every call had succeeded (B0: 3 and 13, of which 0 and 2; B1: 3 and 8, of which none) (from the rows; the same counts as in v1).
14. **The truth guard is a substring rule**, as in v1; no name in these vocabularies contains "err", "true" or "truth".
15. **Molmo's language prior is cached per vocabulary**, the same cache as in v1 (c688f2611be1); the confusable pairs and shape bins are v1's.
16. **One environment per scene**, so the proactive clarification is asked once per run and cold against warm rests on three episodes per scene. Scene 2 has 24 parents, and its CIs are wide.
17. **The executor's stage checks stand in for outcome sensing** (deviation E18), and the other assumptions of design Section 11 hold as in v1: exact camera poses, noise-free depth, an idealised contact signal, a task giver who answers instantly and truthfully, a given environment id. Which parts of the loop take information from the simulator, and what a real perception stack would change, is discussed in `PROJECT.md`, Sections 2.3 and 6.2; it is an inference there, not a measurement.
18. **Definitions behind some figures.** The loop's resolution flag marks marked checks and views taken on doubts, not questions and no longer search views, so `resolution_actions_per_state` is not comparable with v1's in scene 1 (0.067 against 0.131). The "identity" postcondition of the verdicts has no caller.
19. **E-5's time clause is decided by small margins**, as in v1. The medians differ by 0.2 s in scene 2 (30.175 against 29.975) and by 2.35 s in scene 1 (46.500 against 44.150); every executor time is a multiple of 0.05 s. The spread is far wider: the total time per episode on the k = 0 episodes has an interquartile range of 33.3 s for B2 and 55.6 s for B2-fixed in scene 2, and 43.9 and 77.1 s in scene 1; B2-fixed's upper quartile is the higher one (71.3 against 49.0 s; 93.0 against 59.9 s) (from the rows). The clause compares medians and is strict, as pre-declared. Whether a gate decided by sub-second median differences at a 30 s question cost is the right instrument is a question about the success criterion, recorded in `PROJECT.md` Section 6.4 for the user's decision; it is not changed here.
20. **The v1 defects and what v1.1 shows for each** (the fix wave's items, numbered as in the pre-declaration; counts from the rows):
    - **Item 1 (grasp-attempt counter):** the counter stands at 1 in 8 and 38 steps, the steps that ran a retry or were granted one (v1 56 and 298).
    - **Item 2 (the task giver judges drawn marks only):** no "cannot tell" answer in any B2 question (v1 18 of 158 and 3 of 684); the "which" answers are letters (126 and 634) or "none" (26 and 51).
    - **Item 3 (searches book no resolution and no `ObserveView.resolves` update):** the entry's updates equal the views taken on doubts (51 and 12); the 25 and 77 searches booked none.
    - **Item 4 (fresh view plan for an absent target; no repeated view):** every search view was S180; none re-took the stale candidate-aware view.
    - **Item 5 (a marked check that can ask nothing is unavailable):** 0 charged empty checks in B2, ask3 and ask10 (v1 3, 3 and 3 in scene 2).
    - **Item 6 (the blocked path reads the status again):** 4 scene-1 steps were decided again after the neighbours' check (the pre-declaration expected 4).
    - **Item 7 (conflicting rebind):** no rebind conflict occurred (the bindings equal v1's).
    - **The parked fix (`acted` after a re-decided act):** every step with an executed attempt is recorded as acted (1568 acted steps in scene 1 against 1582 attempts, 672 against 679 in scene 2; the attempts above the acted count are second attempts).
    - **Not changed, as disclosed in the pre-declaration:** the one-candidate marked check lets the agent camera's "yes" vote; the blocked path's neighbour check is charged when it asks nothing; the view plan is not re-made when a refutation leaves live candidates; the regret metric counts by routine name; r0 and the hypothesis rollouts use different seeds; store writes are not atomic.
21. **A mechanism found after the runs, present in v1.1.** The brainstorm of 2026-10-07 (`docs/brainstorm/2026-10-07-next-steps/`) found, and a reading of the code confirms (`routines.plan_state`, `routines.act`, `loop.oneshot_estimate`), that B2's planning state places every non-target object at its leading candidate's uncorrected centre, while the amodal corrector is applied only to the target inside `act`, and only when every supporting cloud is a home-camera cloud; B0 and B1 correct every object in their one-shot estimate. In v1's data this put B2's neighbours 9.6 mm off in x on average (median error 12.7 mm against 2.2 to 2.4 mm for B0 and B1), enough to flip a grasp-planning verdict near the feasibility boundary (`PROJECT.md`, Section 5.3, item 8). The v1.1 runs carry the same mechanism; its effect on v1.1's 244 and 24 grasp-planning failures on the right target has not been measured. It is a candidate correction for a later version, not a change made here.
22. **What v1.1 does and does not change about v1's conclusions.** The corrected code removed the "cannot tell" answers, the stale searches, the search bookings and the charged empty checks, and with them 12 of scene 2's 13 wrong-target steps; it moved B2's success per plan by +0.023 and +0.005, within the paired intervals' reach of zero. It did not change which gates pass: the time clauses of E-3 and E-5 and the calibration gate fail as before, for the reasons v1 gave (the question's un-updated entries; the resolve entries' priors; the small margins of E-5), minus the part v1 attributed to the search bookings, which is now ruled out as a cause. The dependence of the success headline on the wrist yes/no weight is unchanged.

## 8. Provenance

- **Pre-declaration:** [capability-agent-v11-predeclaration.md](capability-agent-v11-predeclaration.md), frozen 2026-10-06 19:02 after the smoke runs and before the first full run (sha1 d4a53e3597ae); not edited since. **v1 results:** [capability-agent-results.md](capability-agent-results.md). **Design:** [2026-10-03-agent-v1-design.md](superpowers/specs/2026-10-03-agent-v1-design.md). **v1 fix wave:** `.superpowers/sdd/2026-10-03-agent-v1/final-fixwave-report.md`.
- **Code** (hashes: sha1, first 12 characters, as every run's `meta.json` records them and as the pre-declaration pins them; module version 37a2cc7b249f; the six entries marked * differ from v1's run version):
  - agent: `agent/belief.py` 2ba5abd5d670 *, `agent/capability.py` 8a15027f5ff7, `agent/priors_v1.json` c2641e944a85, `agent/knowledge.py` 40953a24b537 *, `agent/persist.py` f49880e782dc, `agent/marked.py` 63030a757b63, `agent/priors.py` afbf3208b1d4, `agent/verify.py` 8b5e32e75a11, `agent/oracle_user.py` be62f3e380b5 *, `agent/routines.py` 2bc27d28348a *, `agent/decide.py` bf564a4bd153 *, `agent/loop.py` 2c9b560e0beb *;
  - driver: `scripts/run_agent.py` 6e192d030d0a;
  - pilot modules: `observe.py` 809bf55ba1da, `observe_measure.py` e51179c505e8, `grounding.py` 804d19616980, `grounding_measure.py` d836b2fb2129, `perception.py` b77915e1cda1, `scene.py` 6e492598cddd, `kinematics.py` 8865929d4c5d, `collision.py` 66d230949ea3, `planner.py` ea5606f71faa, `harness.py` 71dff634529f, `primitive.py` 29994756dbc0, `release.py` 9e79c4eb77d2, `amodal.py` 27b90ec19619, `scenecfg.py` 7c1ab69a3aef, `layouts.py` f73a7055a7d3, `geometry2d.py` ae05809bd648;
  - analysis (pinned at freezing, not in `meta.json`): `cap_pilot/agent_stats.py` 68057353a798, `scripts/analyze_agent.py` 70cba4d20eed, `cap_pilot/perception_stats.py` b5334ac20b6c, `scripts/agent_power.py` 96d0bfaf05b2;
  - Molmo language-prior cache: `outputs/pilot/agent_language_priors.json` c688f2611be1.
- **Version control:** the repository was put under git on 2026-10-07 during the chain; the initial commit eb95719 carries the tag `agent-v1.1-chain-code`, which marks `pilot/` as frozen for this chain. The binding version evidence remains `meta.json`'s hashes and the pre-declaration's sha1; the git tag is for tracing. Snapshots of the v1.1 workspace: `base`, `fix-acted`, `prefreeze` (the code of the runs) and `results` (after this document).
- **Runs:** `outputs/pilot/agent11_scene{2,1}_{B0,B1,B2,B2rep,B2-noask,B2-noobserve,B2-noverify,B2-fixed,B2-frozen,B2-noproactive,ask3,ask10,ask100}/`, each with `meta.json`, `order.json`, the agent-visible `steps.jsonl` and `plans.jsonl`, the evaluation-only `steps.eval.jsonl`, `plans.eval.jsonl` and `calls.eval.jsonl`, `images/` and `store/`. Logs: `outputs/pilot/agent11_scene{2,1}_<arm>.log`. Chain: `.superpowers/sdd/2026-10-06-agent-v1.1/run_chain.sh` and `outputs/pilot/agent11_chain.log`. Smoke runs: `outputs/pilot/agent11_smoke_scene{2,1}/`.
- **Report:** `outputs/pilot/agent11_runs.json` (the runs and the sweep) and `outputs/pilot/agent11_report.{md,json}`, made on 2026-10-08 14:11 by `pilot/run.sh python scripts/analyze_agent.py --runs ../outputs/pilot/agent11_runs.json --out ../outputs/pilot/agent11_report`.
- **Workspace analyses** (`.superpowers/sdd/2026-10-06-agent-v1.1/`; they read the run tables and import `cap_pilot.agent_stats` and `cap_pilot.agent.verify` unchanged, and write nothing under `outputs/`): `verify_chain.py` (the hash and completion check of the 26 runs), `fielddiff.py` (the field-by-field comparisons of item 1), `compare_steps.py` (the decision-level comparison with v1), `rows_v11.py` (the counts marked "from the rows", output `rows_v11.txt`), `rescore_yesno.py` (the re-scoring, `rescore_v11_scene{2,1}.json`, and the paired v1.1 - v1 comparison, `compare_v11_v1_scene{2,1}_B2.txt`), `compare_reports.py` (the side-by-side tables of the two reports, `final_compare.md`), and the scene-2 interim files `interim_scene2_*`.
- **Ledger:** `.superpowers/sdd/2026-10-06-agent-v1.1/progress.md` records every step and command of the re-run, including the parked fix and its review, the smoke runs, the freezing, the launch, the interim look and the chain's end. Coordination with the other session is in `docs/agents/agent-b.md` and `docs/agents/agent-a.md`; the project entry is `PROJECT.md`.
- **Related results:** stage 1 of the observe subtask, [capability-observe-results.md](capability-observe-results.md); the grounding comparison, [capability-grounding-results.md](capability-grounding-results.md); the amodal transfer and its queued validation, [capability-amodal-transfer-results.md](capability-amodal-transfer-results.md).

**Post-hoc audit (2026-10-09).** The zero-GPU audit package v2 re-analysed these runs as pre-declared in [capability-agent-v11-audit-predeclaration.md](capability-agent-v11-audit-predeclaration.md); its results are in [capability-agent-v11-audit.md](capability-agent-v11-audit.md). It changes nothing above.
