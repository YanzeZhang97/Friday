# Capability-aware agent v1.2 (memory system v0): results

Executed 2026-10-11 19:37:27 to 2026-10-12 09:46:40 (the chain log's start and "chain done" lines) as pre-declared in
[capability-agent-v12-predeclaration.md](capability-agent-v12-predeclaration.md) (Agent A's page, sha1 7ca2faddfd03… at the freeze, unchanged since)
together with Agent B's frozen amendment set [capability-agent-v12-predeclaration-amendments-B.md](capability-agent-v12-predeclaration-amendments-B.md)
(frozen 2026-10-11 19:24 CDT, sha1 f2677c5ac2a8…, the hash `pilot/scripts/chain_v12.sh` ran under; Amendments 1 and 2 below its freeze line, written
after the chain had started, sha1 6d9d384f5bc3… after them). The question is the page's: whether the four-kind memory has content (C1), changes
decisions for the better against the declared priors (C2), and whether invalidation by stamps is more than a relabelling (C4); by the user's decision
of 2026-10-11 (B-0048) the headline carries no λ: success per state first, questions and time beside it, the frontier never-ask / ask-if-contested /
always-ask read by matched comparisons, successes per hour as the abstract's scalar. Section numbers follow the v1.1 results document
([capability-agent-v11-results.md](capability-agent-v11-results.md)).

Code: the agent `pilot/cap_pilot/agent/` at module version 4893fe8d72f8 (core 9841ff033ab4, executor 7761a7ebc84a, perception 5508f0f5a973; commits
1-3 of v1.2, the last 5403390 of 2026-10-11 19:08), the driver `pilot/scripts/run_agent.py`, the chain `pilot/scripts/chain_v12.sh`, the statistics
`pilot/cap_pilot/agent12_stats.py` (d6d8ef521039, with `agent_stats.py` 68057353a798, `memory_stats.py` e824d11f5460, `perception_stats.py`
b5334ac20b6c) and the report `pilot/scripts/analyze_agent12.py` (1d50727e2ebc). Data: `outputs/pilot/agent12_scene{2,1}_<arm>/`, the per-run logs
beside them, the chain log `outputs/pilot/agent12_chain.log`. Report: `outputs/pilot/agent12_report.{md,json}` (made 2026-10-12 09:54, exit 0).
The chain was run by Agent B on the user's authorization of 2026-10-11 (B-0049, B-0051); the execution ledger is
`.superpowers/sdd/2026-10-11-agent-v12-commit3/progress.md`.

Where the numbers come from. Sections 2 to 7 copy `agent12_report.json` unless a number is marked. "Derived" marks arithmetic on reported numbers.
"From the rows" marks a count computed from the runs' own tables by read-only scripts (`rows_v12.py` of the ledger directory for Section 1; the
checks of Sections 1, 4 and 6 are described where they appear). "v1.1" marks a number of the v1.1 results document or of `agent11_report.json`.

## 1. What was run

**States, episodes, steps.** States as v1.1: scene 2, the 48 layouts (24 parents) of `outputs/pilot/transfer_scene2`; scene 1, the 112 layouts
(56 parents) of `outputs/pilot/transfer_v2`; a state is a layout and one perturbation k. **Changed from v1.1 (page, "States, episodes, steps"):** an
episode is the plan the agent chooses for a state (`direct`, `prep_o1` or `prep_o2`, chosen by the D15 rule from the memory, with the recovery handlers
available inside it); success per state is that episode's truth success. The Full arm ran k = 3 (0, 1, 2); every other arm k = 1 (k = 0). Two arms
keep the three forced branches per state as v1.1 (Full-forced, the continuity run; B1, one-shot, which has no plan choice): their per-state numbers
use the direct plan, flagged "direct" in the tables, and their per-plan numbers stand beside.

| scene | arm | k | policy | memory off / freeze / learn | plan choice | recovery | states | episodes (plan rows) | steps | executed attempts | started (`meta.json`) | wall (s) | per state (s, derived) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2 | Full | 3 | d15 | - / False / True | agent | on | 144 | 144 | 144 | 153 | 2026-10-11 19:37:39 | 2081 | 14.5 |
| 2 | Full-rep | 1 | d15 | - / False / True | agent | on | 48 | 48 | 48 | 53 | 2026-10-11 20:12:35 | 722 | 15.1 |
| 2 | Full-forced | 1 | d15 | - / False / True | forced | off | 48 | 144 | 216 | 218 | 2026-10-11 20:24:53 | 2028 | 42.3 |
| 2 | B1 | 1 | d15 | - / False / True | (one shot) | on | 48 | 144 | 215 | 215 | 2026-10-11 20:58:57 | 1718 | 35.8 |
| 2 | Frozen-all | 1 | d15 | B,E,T / False / True | agent | on | 48 | 48 | 48 | 57 | 2026-10-11 21:27:48 | 1245 | 26.0 |
| 2 | Commission-once | - | - | - | - | - | 0 | 0 | 0 | 0 | (crashed, Section 1 "Deviations" 1-2) | - | - |
| 2 | ¬T | 1 | d15 | T / False / True | agent | on | 48 | 48 | 48 | 54 | 2026-10-11 21:48:59 | 706 | 14.7 |
| 2 | ¬E | 1 | d15 | E / False / True | agent | on | 48 | 48 | 48 | 55 | 2026-10-11 22:00:58 | 1286 | 26.8 |
| 2 | A0 | 1 | d15 | - / False / True | agent | off | 48 | 48 | 48 | 49 | 2026-10-11 22:22:40 | 814 | 17.0 |
| 2 | never-ask | 1 | d15 | - / False / True | agent | on | 48 | 48 | 48 | 42 | 2026-10-11 22:36:28 | 852 | 17.8 |
| 2 | always-ask | 1 | always-ask | - / False / True | agent | on | 48 | 48 | 48 | 53 | 2026-10-11 22:50:56 | 837 | 17.5 |
| 2 | ask-if-contested | 1 | ask-if-contested | - / False / True | agent | on | 48 | 48 | 48 | 53 | 2026-10-11 23:05:07 | 838 | 17.5 |
| 2 | oracle-identity | 1 | always-ask | - / False / False | agent | on | 48 | 48 | 48 | 53 | 2026-10-11 23:19:20 | 837 | 17.5 |
| 1 | Full | 3 | d15 | - / False / True | agent | on | 336 | 336 | 336 | 414 | 2026-10-11 23:33:32 | 6179 | 18.4 |
| 1 | Full-rep | 1 | d15 | - / False / True | agent | on | 112 | 112 | 112 | 139 | 2026-10-12 01:16:45 | 2250 | 20.1 |
| 1 | Full-forced | 1 | d15 | - / False / True | forced | off | 112 | 336 | 453 | 457 | 2026-10-12 01:54:29 | 4948 | 44.2 |
| 1 | B1 | 1 | d15 | - / False / True | (one shot) | on | 112 | 336 | 474 | 474 | 2026-10-12 03:17:14 | 4771 | 42.6 |
| 1 | Frozen-all | 1 | d15 | B,E,T / False / True | agent | on | 112 | 112 | 112 | 186 | 2026-10-12 04:37:01 | 3266 | 29.2 |
| 1 | Commission-once | - | - | - | - | - | 0 | 0 | 0 | 0 | (crashed, Section 1 "Deviations" 1-2) | - | - |
| 1 | ¬T | 1 | d15 | T / False / True | agent | on | 112 | 112 | 112 | 144 | 2026-10-12 05:31:57 | 2148 | 19.2 |
| 1 | ¬E | 1 | d15 | E / False / True | agent | on | 112 | 112 | 112 | 174 | 2026-10-12 06:07:59 | 3093 | 27.6 |
| 1 | A0 | 1 | d15 | - / False / True | agent | off | 112 | 112 | 112 | 115 | 2026-10-12 06:59:47 | 1975 | 17.6 |
| 1 | never-ask | 1 | d15 | - / False / True | agent | on | 112 | 112 | 112 | 155 | 2026-10-12 07:32:56 | 2619 | 23.4 |
| 1 | always-ask | 1 | always-ask | - / False / True | agent | on | 112 | 112 | 112 | 138 | 2026-10-12 08:16:49 | 1871 | 16.7 |
| 1 | ask-if-contested | 1 | ask-if-contested | - / False / True | agent | on | 112 | 112 | 112 | 138 | 2026-10-12 08:48:15 | 1808 | 16.1 |
| 1 | oracle-identity | 1 | always-ask | - / False / False | agent | on | 112 | 112 | 112 | 138 | 2026-10-12 09:18:36 | 1682 | 15.0 |

"Episodes" counts plan rows (one per state for the chosen-plan arms, three for the forced-branch arms); "steps" the agent's step records; "executed
attempts" the executor calls in `calls.eval.jsonl`; "wall" the last progress line's total in the run's log (from the rows). The memory column shows
the kinds switched off, the freeze flag and whether the table learns (oracle-identity runs `B2-frozen`, which learns nothing). Every run's log ends
with "done … invalid states 0" at its full state count and holds no Traceback (from the rows; the chain log's own "exit 0" lines are not evidence,
Deviations 2).

**Arms** (the page's table plus Amendment C). Full: the design, all kinds learn, recovery on, plan choice by the agent, policy D15 (ε 0.02, ε_q 0.05,
n_min 5), k = 3. Full-rep: Full again, k = 1. Full-forced: Full with the three forced branches and recovery off. B1: hybrid grounding, one shot, no
doubt handling, no learning. Frozen-all: `--memory-off B,T,E` (every entry at its declared prior, nothing written, bindings not applied; recovery on).
Commission-once: `--store-init` from the v1.1 B2 store of the same scene, `--memory-freeze` (did not run; Deviations 1-2). ¬T: tool entries frozen.
¬E: no binding or exemplar reuse. A0: recovery handlers off. never-ask: `--arm B2-noask` (abstains instead of asking). always-ask: `--policy
always-ask` (asks about every unconfirmed target). ask-if-contested: `--policy ask-if-contested` (asks when the candidate set has more than one
member). oracle-identity: `--arm B2-frozen --policy always-ask --ask-cost 0`, evaluation only, its store discarded (`store_DISCARDED_oracle`). M-perm:
the offline replay with outcomes permuted within key (`memory_stats.permutation_replay`, 200 draws), not a run. Uniform-rule: not run in the living
room (D23).

**Configuration** (every run's `meta.json`). Order seed 0; contact closing 60; ask cost 30 s charged as time only (0 s in oracle-identity); plans
`direct`, `prep_o1`, `prep_o2`; wrist yes/no weight 0.5 (the learned reliability's starting value; v1.1 ran at 0.0; the page's second reading is
Section 6); exemplar extractor `exemplar_v1`; stores fresh in every run that ran; the tool stamp `live|5508f0f5a973|cams=a596aac6|lp=3b31575a50fa`
(perception code, the home cameras' set, the language-prior cache 3b31575a50fa); the camera set a596aac6 is the same in both scenes (one rig);
environment ids `scene2`, `scene1`; family `living-room pick-and-place`; privileges P1-P4. Scene 2: seven names, three confusable pairs (butter ~ cream
cheese box, ketchup ~ tomato sauce, milk ~ orange juice); scene 1: four names, one pair (ketchup ~ tomato sauce), as v1.1.

**Servers.** SAM3 at http://127.0.0.1:8114 (GPU 1; tmux `cap-sam3`, started 2026-09-30 15:05) and Molmo2-8B at http://127.0.0.1:8122/v1 (GPU 0; tmux
`cap-molmo`, started 2026-10-09 20:18 by Agent A for the equivalence gate), the same processes before and after the chain (neither restarted; from
`ps`); the driver on GPU 1 (`pilot/run.sh`); one run at a time by `chain_v12.sh` (nohup, pid 890861), scene 2 then scene 1, so one Molmo client at a
time. GPU 1 was shared with another user's job during the chain (utilisation 99 % when checked at 22:47 on 2026-10-11).

**Time** (from the logs). The chain ran 14.2 h (19:37:27 to 09:46:40, derived); the runs' wall times add up to 3.9 h in scene 2 and 10.2 h in
scene 1 (derived from the table). v1.1's chain took 43.0 h on the same states: v1.2 runs one chosen plan per state instead of three forced branches
(Full 14.5 s and 18.4 s per state against v1.1 B2's 50.5 s and 56.6 s), and the forced-branch runs take 36 to 44 s per state. Wall time includes the
executor's planning and simulation and the servers' calls; the agent's charged time is in Section 4.

**Code.** Every run's `meta.json` records the same pinned hashes (13 core, 12 executor, 9 perception files; module version 4893fe8d72f8; the 35-entry
`code` map identical in all 24 runs, checked 2026-10-12 09:58) and the same camera set. `pilot/` was not edited while the chain ran: the analysis
files `agent12_stats.py`, `analyze_agent12.py`, `bench/stats.py`, `scripts/analyze_bench_libero.py` and their tests were added during the chain and
read the outputs only; no pinned module changed (their hashes in the smoke run of 19:3x equal the chain's). `chain_v12.sh` was corrected after the
chain had exited (8857ee7; Deviations 1-2).

**Definitions** (truth for evaluation only, as v1.1).

- **Success per state:** the chosen episode's plan success by the pilot's rule (every call's last executed attempt succeeded and no executed attempt
  moved another object beyond the tolerance, toppled one or took one off the table). The agent's verdicts never enter it.
- **Questions per episode:** the in-loop "which" questions charged in the episode (`plans.jsonl`); proactive clarifications are counted separately.
  With commit 3 a name answered earlier in the same state is not asked again (`ask_blocked_by_task_budget`).
- **Agent time** as v1.1 (every action's charged cost except the executor's, plus the checks inside an act); **total time** adds the executor's
  simulated seconds; both as means with medians beside (D15).
- **Wrong-target steps per thousand** and **target right before act** as v1.1 E-2 (the share's unit is the state: every acted call right).
- **δ:** |success(Full) − success(Full-rep)| on the shared k = 0 states; **decision-identical share:** the states where Full-rep chose the same
  plan with the same agent outcomes.
- **CIs:** 95 % cluster bootstrap by parent layout, B = 2000, seed 20261011. Paired differences merge on (layout_id, k): a k = 1 arm meets Full's
  k = 0 states only. Gates compare inclusively with tolerance 1e-9 and fail closed.

**Deviations and events.**

1. **Commission-once did not run.** The chain script passed the v1.1 store path relative to the repository root while the driver runs from `pilot/`
   (`FileNotFoundError` before the first state, scene 2 at 21:48:43, scene 1 at 05:31:44; kept as `agent12_<scene>_Commission_FAILED_storepath`;
   Amendment 1). The re-run with the corrected path after the chain crashed at its fourth state in scene 2 and its first in scene 1 with `KeyError:
   no prior for routine Reliability.weight`: the v1.1 table's own `priors` block has no entry for the routines v1.2 introduced, and the read-only
   loading path had never been exercised on a v1.1 store (kept as `_FAILED_priors`; Amendment 2). The arm needs a change in the loading path and runs
   as **Commission2** after the benchmark chain, so that no file under `pilot/` changes while a chain runs. Nothing from the partial runs is reported;
   the gates that name no Commission arm are unaffected.
2. **The chain log's "exit 0" lines are not the runs' exit codes** (`$?` read after a command substitution; Amendment 1). Completeness is judged from
   the rows (the table above). `chain_v12.sh` was corrected for the record after the chain.
3. **Interim looks.** With scene 2's runs through ask-if-contested finished (2026-10-11 23:1x) and again with both scenes finished (2026-10-12
   09:5x, before the Commission re-runs), the analysis code was run into the session's scratchpad. No agent code or run configuration changed after
   either look; the analysis code was finished after the first look (the λ table's rendering and a duplicate-row check) and is pinned above. The
   report under `outputs/pilot/` made at 09:54 equals the second look line for line except the wording of the Commission arm's "missing" row.
4. **The oracle-identity stores were discarded** by the chain script (`store_DISCARDED_oracle`) and read by nothing.
5. **The noise floor is not zero.** v1.1 reproduced itself decision for decision; v1.2 does not (Section 3): Full and Full-rep differ in the home
   candidate count in 5 of 112 scene-1 states, in the action sequence in 9, in truth success in 10 (from the rows). The runs call live SAM3 and Molmo,
   and a learning agent carries each difference forward through its store. The lower-bound gates use δ as the page says.
6. **After the chain** (`.superpowers/sdd/2026-10-11-bench-libero/after_chain.sh`): two pipeline-video episodes on development states (never
   reported), the failed Commission re-runs, and the LIBERO-Pro benchmark chain, launched 09:51:09 under its own frozen page.

## 2. Gates

The page's gates, frozen before the runs, compared inclusively, fail closed, computed per scene; a gate passes when every scene it names passes.
Inputs are in Sections 3 to 5.

| gate | statement (page) | scene 1 | scene 2 | verdict |
|---|---|---|---|---|
| G-1 noise floor | δ measured; Full-rep decision-identical to Full; δ = 0 expected, reported | δ 0.089 (Full 0.696, Full-rep 0.607, 112 states); decision-identical 0.911 | δ 0.021 (0.875, 0.896, 48); 0.958 | reported: δ is not 0 |
| G-2 identity, no regression | wrong-target steps per thousand in Full ≤ 5 in both scenes; target on its own body before acting ≥ 0.99 | 8.9 per thousand (3 of 336); 0.991 [0.976, 1.000] | 0.0 (0 of 144); 1.000 | **fails** (scene 1's count) |
| G-3 non-inferiority | Full − Frozen-all success per state: CI lower bound > −0.03 in both scenes | +0.080 [−0.009, 0.170] | 0.000 [−0.062, 0.062] | **fails** (scene 2's lower bound) |
| G-4 fewer questions | Full − Frozen-all questions per episode: CI upper bound < 0 in both; Full's question-count slope: CI upper bound < 0 in at least one | −0.17 [−0.25, −0.09]; slope +0.00005 [−0.00045, 0.00053] | +0.06 [−0.02, 0.15]; slope −0.00053 [−0.00198, 0.00065] | **fails** (scene 2's questions; no scene's slope) |
| G-5 decision value (C2) | Full − Frozen-all success: CI lower bound > δ in at least one scene and CI not entirely below 0 in the other | lower bound −0.009 < δ 0.089 | lower bound −0.062 < δ 0.021 | **fails** |
| G-6 content (C1) | per kind with n ≥ 20 updates: held-out log-loss ≤ constant and ≤ M-perm; calibration gap ≤ 0.10 in every bin of n ≥ 20 | T: learned 0.2032 > constant 0.1995; B: 0.6562 ≤ 0.6584 but the as-is prequential Brier 0.1171 > the permuted mean 0.1169; bins all within 0.10 | T: 0.0658 > 0.0527; B: 0.2996 ≤ 0.3694 but Brier 0.0628 > 0.0626; bin 0.6-0.7 gap 0.19 | **fails** for both kinds |

**Claims (page, "Claims and kill criteria").** C1 content: G-6 fails for T and B in both scenes; by the page's wording, "kind k is empty in this
family" for both kinds, with the one exception noted in Section 5 (scene 2's B entries beat the routine constant on held-out log-loss, +0.070 [0.005,
0.131], while failing the permutation and calibration clauses). C2 decision value: G-3, G-4 and G-5 fail; by the page's wording, "memories do not
change decisions for the better here" as gated; Section 6 reports what did move (in scene 1, half the questions and 13 s per episode less at equal or
higher success). C3: deferred to the kitchen (D23). C4 invalidation: the offline statement holds in both scenes (Section 5). Time is reported, not
gated. The benchmark's own predictions are checked in its report.

## 3. Success per state and identity

**Scene 1** (Full 336 states, k = 0, 1, 2; the other arms 112 states at k = 0).

| arm | success per state [95 %] | questions per episode | time per episode, mean [95 %] / median (s) | agent time, mean / median (s) | wrong-target steps per 1000 (count) | target right before act | no act | successes per hour | per-state plan |
|---|---|---|---|---|---|---|---|---|---|
| Full | 0.690 [0.604, 0.774] | 0.18 [0.11, 0.26] | 19.8 [17.0, 22.6] / 14.6 | 6.4 / 0.3 | 8.9 (3 of 336) | 0.991 [0.976, 1.000] | 0.01 | 125.4 | chosen |
| Full-rep | 0.607 [0.509, 0.696] | 0.17 [0.10, 0.25] | 18.5 [15.3, 21.8] / 14.4 | 6.1 / 0.3 | 8.9 (1 of 112) | 0.991 [0.973, 1.000] | 0.00 | 118.2 | chosen |
| Full-forced | 0.696 [0.598, 0.786] | 0.14 [0.07, 0.21] | 15.1 [12.2, 18.1] / 12.9 | 4.9 / 0.3 | 17.9 (2 of 112) | 0.982 [0.955, 1.000] | 0.00 | 166.4 | direct |
| B1 | 0.545 [0.455, 0.643] | 0.00 | 8.6 [7.3, 10.1] / 11.2 | 0.0 / 0.0 | 98.2 (11 of 112) | 0.902 [0.830, 0.955] | 0.00 | 227.7 | direct |
| Frozen-all | 0.616 [0.527, 0.705] | 0.33 [0.23, 0.44] | 31.9 [27.3, 36.8] / 29.4 | 12.0 / 1.8 | 44.6 (5 of 112) | 0.955 [0.911, 0.991] | 0.00 | 69.5 | chosen |
| ¬T | 0.607 [0.509, 0.705] | 0.21 [0.12, 0.29] | 21.1 [16.8, 25.7] / 14.2 | 7.4 / 0.3 | 17.9 (2 of 112) | 0.982 [0.955, 1.000] | 0.00 | 103.5 | chosen |
| ¬E | 0.679 [0.589, 0.768] | 0.21 [0.12, 0.30] | 26.1 [22.6, 29.4] / 19.8 | 7.9 / 1.8 | 8.9 (1 of 112) | 0.991 [0.973, 1.000] | 0.00 | 93.7 | chosen |
| A0 | 0.670 [0.571, 0.759] | 0.14 [0.07, 0.21] | 15.0 [12.0, 18.0] / 12.9 | 5.1 / 0.3 | 8.9 (1 of 112) | 0.991 [0.973, 1.000] | 0.00 | 161.0 | chosen |
| never-ask | 0.491 [0.402, 0.580] | 0.00 | 18.4 [16.6, 20.1] / 16.8 | 2.6 / 1.8 | 0.0 (0 of 112) | 1.000 | 0.13 | 96.3 | chosen |
| always-ask | 0.643 [0.554, 0.732] | 0.16 [0.09, 0.23] | 18.3 [15.2, 21.5] / 14.1 | 5.6 / 0.3 | 8.9 (1 of 112) | 0.991 [0.973, 1.000] | 0.00 | 126.7 | chosen |
| ask-if-contested | 0.643 [0.554, 0.732] | 0.16 [0.09, 0.23] | 18.3 [15.2, 21.5] / 14.1 | 5.6 / 0.3 | 8.9 (1 of 112) | 0.991 [0.973, 1.000] | 0.00 | 126.7 | chosen |
| oracle-identity | 0.643 [0.554, 0.732] | 0.16 [0.09, 0.23] | 13.4 [11.9, 15.0] / 13.9 | 0.7 / 0.3 | 8.9 (1 of 112) | 0.991 [0.973, 1.000] | 0.00 | 172.1 | chosen |

Per plan in the forced-branch arms: Full-forced direct 0.696 [0.598, 0.786], prep_o1 0.321 [0.232, 0.411], prep_o2 0.562 [0.455, 0.670]; B1 direct
0.545 [0.455, 0.643], prep_o1 0.554 [0.446, 0.643], prep_o2 0.420 [0.321, 0.527].

**Scene 2** (Full 144 states; the other arms 48).

| arm | success per state [95 %] | questions per episode | time per episode, mean [95 %] / median (s) | agent time, mean / median (s) | wrong-target steps per 1000 (count) | target right before act | no act | successes per hour | per-state plan |
|---|---|---|---|---|---|---|---|---|---|
| Full | 0.889 [0.812, 0.951] | 0.19 [0.07, 0.33] | 20.2 [16.0, 24.9] / 15.3 | 6.3 / 0.3 | 0.0 (0 of 144) | 1.000 | 0.00 | 158.1 | chosen |
| Full-rep | 0.896 [0.812, 0.979] | 0.23 [0.10, 0.38] | 22.3 [17.7, 27.5] / 15.5 | 7.5 / 0.3 | 0.0 (0 of 48) | 1.000 | 0.00 | 144.8 | chosen |
| Full-forced | 0.958 [0.896, 1.000] | 0.17 [0.04, 0.31] | 19.1 [15.1, 23.6] / 15.5 | 5.5 / 0.1 | 0.0 (0 of 48) | 1.000 | 0.00 | 180.4 | direct |
| B1 | 0.875 [0.771, 0.958] | 0.00 | 12.6 [10.9, 13.9] / 13.6 | 0.0 / 0.0 | 20.8 (1 of 48) | 0.979 [0.938, 1.000] | 0.00 | 251.0 | direct |
| Frozen-all | 0.875 [0.792, 0.958] | 0.17 [0.06, 0.29] | 19.9 [16.0, 24.7] / 15.2 | 5.8 / 0.0 | 0.0 (0 of 48) | 1.000 | 0.00 | 158.0 | chosen |
| ¬T | 0.875 [0.792, 0.958] | 0.23 [0.10, 0.38] | 22.0 [17.4, 27.2] / 15.3 | 7.5 / 0.3 | 0.0 (0 of 48) | 1.000 | 0.00 | 143.1 | chosen |
| ¬E | 0.917 [0.833, 0.979] | 0.17 [0.06, 0.29] | 20.3 [16.2, 25.4] / 15.3 | 5.6 / 0.0 | 0.0 (0 of 48) | 1.000 | 0.00 | 162.4 | chosen |
| A0 | 0.958 [0.896, 1.000] | 0.19 [0.06, 0.33] | 20.0 [16.0, 24.5] / 15.3 | 6.2 / 0.3 | 0.0 (0 of 48) | 1.000 | 0.00 | 172.3 | chosen |
| never-ask | 0.750 [0.604, 0.896] | 0.00 | 14.5 [12.3, 17.5] / 14.1 | 1.8 / 0.3 | 0.0 (0 of 48) | 1.000 | 0.19 | 186.2 | chosen |
| always-ask | 0.896 [0.812, 0.979] | 0.23 [0.10, 0.38] | 21.9 [17.6, 26.9] / 15.5 | 7.2 / 0.3 | 0.0 (0 of 48) | 1.000 | 0.00 | 147.0 | chosen |
| ask-if-contested | 0.896 [0.812, 0.979] | 0.23 [0.10, 0.38] | 21.9 [17.6, 26.9] / 15.5 | 7.2 / 0.3 | 0.0 (0 of 48) | 1.000 | 0.00 | 147.0 | chosen |
| oracle-identity | 0.896 [0.812, 0.979] | 0.23 [0.10, 0.38] | 15.1 [13.0, 17.6] / 15.2 | 0.3 / 0.0 | 0.0 (0 of 48) | 1.000 | 0.00 | 214.0 | chosen |

Per plan: Full-forced direct 0.958 [0.896, 1.000], prep_o1 0.729 [0.583, 0.875], prep_o2 0.646 [0.479, 0.792]; B1 direct 0.875 [0.771, 0.958],
prep_o1 0.729 [0.562, 0.875], prep_o2 0.625 [0.458, 0.792].

**Paired differences** (a − b on the shared states, k = 0; parent-cluster bootstrap).

| a − b | scene 1 (112 pairs): success | questions | time (s) | agent time (s) | scene 2 (48 pairs): success | questions | time (s) | agent time (s) |
|---|---|---|---|---|---|---|---|---|
| Full − Frozen-all | +0.080 [−0.009, 0.170] | −0.17 [−0.25, −0.09] | −12.9 [−16.8, −9.3] | −6.1 [−8.9, −3.6] | 0.000 [−0.062, 0.062] | +0.06 [−0.02, 0.15] | +1.8 [−1.2, 4.8] | +1.6 [−1.2, 4.3] |
| Full − B1 | +0.152 [0.071, 0.241] | +0.16 [0.09, 0.24] | +10.4 [7.0, 13.9] | +5.8 [3.5, 8.3] | 0.000 [−0.104, 0.104] | +0.23 [0.10, 0.38] | +9.2 [3.8, 15.2] | +7.3 [3.2, 12.0] |
| Full − Full-forced (direct) | 0.000 [−0.027, 0.027] | +0.02 [−0.02, 0.06] | +4.0 [2.1, 6.2] | +0.9 [−0.3, 2.3] | −0.083 [−0.167, −0.021] | +0.06 [0.00, 0.15] | +2.6 [−0.5, 6.6] | +1.9 [−0.1, 4.3] |
| Full − ¬T | +0.089 [−0.000, 0.188] | −0.04 [−0.10, 0.00] | −2.1 [−4.8, 0.3] | −1.6 [−3.3, −0.1] | 0.000 [−0.062, 0.062] | 0.00 | −0.3 [−0.9, 0.2] | −0.1 [−0.5, 0.1] |
| Full − ¬E | +0.018 [−0.018, 0.054] | −0.05 [−0.12, 0.00] | −7.0 [−9.8, −4.1] | −2.0 [−3.9, −0.2] | −0.042 [−0.104, 0.000] | +0.06 [−0.02, 0.15] | +1.4 [−1.7, 4.7] | +1.7 [−1.0, 4.4] |
| Full − A0 | +0.027 [−0.009, 0.071] | +0.02 [−0.02, 0.06] | +4.1 [2.3, 6.2] | +0.7 [−0.3, 2.1] | −0.083 [−0.167, −0.021] | +0.04 [0.00, 0.10] | +1.7 [−1.1, 5.4] | +1.1 [−0.3, 3.2] |
| Full − never-ask | +0.205 [0.125, 0.295] | +0.16 [0.09, 0.24] | +0.7 [−3.4, 5.0] | +3.2 [1.1, 5.6] | +0.125 [0.000, 0.250] | +0.23 [0.10, 0.38] | +7.2 [2.6, 12.2] | +5.5 [2.4, 9.0] |
| Full − always-ask | +0.054 [0.009, 0.116] | 0.00 [−0.03, 0.03] | +0.8 [−0.6, 2.1] | +0.3 [−0.6, 1.2] | −0.021 [−0.083, 0.042] | 0.00 [0.00, 0.00] | −0.2 [−1.2, 0.7] | +0.2 [0.0, 0.4] |
| Full − ask-if-contested | +0.054 [0.009, 0.116] | 0.00 [−0.03, 0.03] | +0.8 [−0.6, 2.1] | +0.3 [−0.6, 1.2] | −0.021 [−0.083, 0.042] | 0.00 [0.00, 0.00] | −0.2 [−1.2, 0.7] | +0.2 [0.0, 0.4] |
| Full − oracle-identity | +0.054 [0.009, 0.116] | 0.00 [−0.03, 0.03] | +5.6 [3.0, 8.3] | +5.1 [2.8, 7.6] | −0.021 [−0.083, 0.042] | 0.00 [0.00, 0.00] | +6.6 [2.3, 11.3] | +7.1 [3.1, 11.6] |

**Reading.** The noise floor (Section 1, Deviations 5) is 0.089 in scene 1 and 0.021 in scene 2, so a success difference within it is not an effect.
What stands outside it: Full against never-ask (+0.205 and +0.125, both intervals above 0, bought with 0.16 and 0.23 questions per episode) and
against B1 in scene 1 (+0.152 [0.071, 0.241]). Full against Frozen-all is +0.080 in scene 1 with an interval that touches 0 and 0.000 in scene 2,
where every arm but never-ask sits between 0.875 and 0.958: scene 2 has no headroom for success. Identity: Full acted on a wrong target in 3 of 336
steps in scene 1 and 0 of 144 in scene 2 (B1: 11 of 112 and 1 of 48; Frozen-all 5 of 112); the page's bound of 5 per thousand is missed in scene 1 by
one step (8.9 per thousand; 2 of 336 would have passed). Never-ask abstains in 13 % of scene-1 states and 19 % of scene-2 states (the "no act"
column); every other arm acts in every state.

**Identical arms.** always-ask, ask-if-contested and oracle-identity have the same success and the same questions per episode in both scenes, and the
same questions state by state as Full (differences 0.00 [−0.03, 0.03] and 0.00 [0.00, 0.00]). From the rows (scene 2, k = 0): 9 of 48 states are
contested at home; Full (D15), always-ask and ask-if-contested all ask in exactly those 9 plus the same 2 later contests, and D15 never chose a check
in place of a question; the three policies coincide on *when* to ask and differ only in what follows the answer (Full sometimes takes a view,
always-ask proceeds). oracle-identity's free, instant answers change only time (−5.6 s and −6.6 s per episode against Full), not success. Section 7
counts the pre-declared differences between these arms as misses.

## 4. What the agent did

**Questions and time.** Full asks 0.18 (scene 1) and 0.19 (scene 2) questions per episode and spends 19.8 and 20.2 s per episode in total, 6.4 and
6.3 s of it the agent's own (medians 0.3 s: most episodes act without a charged check). Against Frozen-all in scene 1, Full asks half as often
(−0.17 [−0.25, −0.09] per episode) and takes 12.9 s [9.3, 16.8] less per episode (6.1 s of it agent time) at equal-or-higher success: this is the
one place where learned memory visibly changes behaviour. In scene 2 Frozen-all and Full are the same on every count. ¬E (no binding or exemplar
reuse) costs 7.0 s [4.1, 9.8] per episode in scene 1 at the same success; ¬T costs 2.1 s [−0.3, 4.8].

**Question-count slope** (questions per episode against the episode index within the home; least squares, bootstrap over parents): Full +0.00005
[−0.00045, 0.00053] per episode in scene 1 and −0.00053 [−0.00198, 0.00065] in scene 2; Frozen-all +0.00248 [−0.00020, 0.00510] and +0.00413
[−0.00434, 0.01278]. No slope's interval excludes 0; the page's "falling in Full, flat in Frozen-all" is not seen. Success by thirds of the run
order (from the rows): Full 0.688 / 0.643 / 0.741 in scene 1 and 0.812 / 0.875 / 0.979 in scene 2, Frozen-all 0.541 / 0.649 / 0.658 and 0.938 /
0.938 / 0.750; the arms without learning move as much as the ones with it, so the thirds carry the layouts' order, not learning.

**The frontier and the matched comparisons (Amendment B).** The frontier's points per episode (questions, success, seconds):

| point | scene 1 | scene 2 |
|---|---|---|
| never-ask | 0.00, 0.491, 18.4 | 0.00, 0.750, 14.5 |
| ask-if-contested = always-ask | 0.16, 0.643, 18.3 | 0.23, 0.896, 21.9 |
| Full | 0.18, 0.690, 19.8 | 0.19, 0.889, 20.2 |
| oracle-identity (ceiling, evaluation only) | 0.16, 0.643, 13.4 | 0.23, 0.896, 15.1 |

The baseline frontier has two distinct points in each scene (ask-if-contested and always-ask coincide). In scene 2 Full lies inside its range: at
Full's success the frontier asks 0.22 per episode (Full saves 0.02) and takes 21.6 s (Full saves 1.3 s); at Full's questions the frontier's success
is 0.874 (Full +0.015); at Full's time 0.863 (Full +0.026); all within the noise floor. In scene 1 Full lies outside the frontier's range (it asks
0.02 more per episode than the frontier's right end and succeeds 0.047 more, within δ), so no interpolated reading exists. **Successes per hour of
task time** (every arm finishes every state): scene 1 Full 125.4, Frozen-all 69.5, never-ask 96.3, always-ask 126.7, oracle-identity 172.1, B1 227.7
(its episodes are short because it never checks or asks, at 0.545 success); scene 2 Full 158.1, Frozen-all 158.0, never-ask 186.2, always-ask 147.0,
oracle-identity 214.0, B1 251.0.

**Recovery (A0).** The handlers ran in 27 of Full's 112 scene-1 states (k = 0; `clear_nearest_blocker` 25 times, 10 successes; `reperceive_then_grasp`
twice, 1 success) and in 4 of 48 in scene 2 (2 successes). Where Full and A0 differ (from the rows): scene 1, two states rescued by a handler and one
lost, plus two differing without any handler; scene 2, two states lost after a failed handler and two differing without one. Full − A0 is +0.027
[−0.009, 0.071] in scene 1 and −0.083 [−0.167, −0.021] in scene 2 (4 of 48 states); the handlers add 4.1 s and 1.7 s per episode. No value of
recovery is demonstrated in this family; in scene 2 it cost success.

## 5. Calibration, learning and invalidation

**Memory content (G-6's pieces, Full).** Scene 1: 1253 table updates (n0 10). Kind T (834 updates over 6 keys): held-out log-loss learned 0.2032
against the routine constant 0.1995 and the declared prior 0.4163; constant − learned −0.0037 [−0.0128, 0.0066]. Kind B (342 updates over 2 keys):
0.6562 against 0.6584 and 0.7955; +0.0023 [−0.0051, 0.0093]. Scene 2: 476 updates; T (304 over 5 keys): 0.0658 against 0.0527 and 0.3178, −0.0131
[−0.0616, 0.0632]; B (140 over 2 keys): 0.2996 against 0.3694 and 0.3555, **+0.0698 [0.0054, 0.1314]**, the one kind-scene pair with content beyond
its routine's constant. Every kind beats its declared prior (the priors are far from the realised rates: 0.42 and 0.80 against realised 0.20 and 0.66
in scene 1); none but scene 2's B beats the constant that pools the routine's outcomes. The condition keys of the table (clearance bin, shape bin,
planner conclusion, …) carry no information beyond the routine's base rate in this family at this n.

**M-perm** (200 within-key permutations of the outcomes; the as-is replay against the permuted band). Prequential Brier: scene 1 as-is 0.1171, permuted
0.1169 [p5 0.1168, p95 0.1170], outside the band on the high side; scene 2 0.0628, permuted 0.0626 [0.0624, 0.0628], inside. The ordered outcomes
are slightly harder to predict than shuffled ones, not easier: the table does not profit from the order, and in scene 1 something in the order (a
drift within keys) works against it. Drift gap: scene 1 0.0206 inside [−0.0180, 0.0474]; scene 2 0.0531 outside [−0.0413, 0.0341]. E-4 failing bins:
0 and 1, both inside their bands.

**Calibration of the logged updates** (p before the update against the realised outcome, bins with n ≥ 20). Scene 1, Brier 0.117 over 1253: 0.0-0.1
n 175 predicted 0.028 realised 0.000; 0.4-0.5 n 40 0.447 / 0.400; 0.5-0.6 n 58 0.527 / 0.534; 0.6-0.7 n 271 0.662 / 0.683; 0.7-0.8 n 96 0.745 / 0.750;
0.8-0.9 n 227 0.871 / 0.899; 0.9-1.0 n 354 0.927 / 0.941: every gap within 0.10. Scene 2, Brier 0.063 over 476: 0.0-0.1 n 31 0.062 / 0.000; **0.6-0.7
n 32 0.655 / 0.844** (gap 0.19, the one failing bin); 0.7-0.8 n 34 0.747 / 0.794; 0.8-0.9 n 63 0.859 / 0.857; 0.9-1.0 n 277 0.958 / 0.986.

**Composition residual.** Undefined in both scenes: the agent chose a preparation plan in no state (0 target-after-preparation calls against 246 and
131 direct calls); the declared observation "≈ 0 in this family" cannot be read from the chosen episodes (the forced-branch runs are in Section 6).

**C4 offline** (the Full store's stamps sidecar under its own stamps and under the same stamps with another camera set; `read_rule`). Scene 1: 16 T
entries all `use` under the store's rig and all `ignore` under another; 9 B entries all `use` and all `weak_prior`. Scene 2: 11 T → `ignore`, 6 B →
`weak_prior`, no exception. The pre-declared statement holds in both scenes; it is a test of the read rule's mechanics (the camera set enters the tool
stamp, commit 3), not of a decision outcome, and the benchmark room (another rig and another environment id) is where it acts.

## 6. The ablations and the continuity run

- **Frozen-all** (every entry at its declared prior, nothing written, no bindings). Scene 1: success 0.616 against Full's 0.690 (paired +0.080
  [−0.009, 0.170]); questions 0.33 against 0.18 (−0.17 [−0.25, −0.09]); time 31.9 against 19.8 s (−12.9 [−16.8, −9.3]); wrong-target steps 5 of 112
  against 3 of 336; successes per hour 69.5 against 125.4. Scene 2: the same as Full on every count (0.875 against 0.889; 0.000 [−0.062, 0.062]).
- **¬T** (tool entries frozen). Scene 1: 0.607 (+0.089 [−0.000, 0.188]); questions −0.04 [−0.10, 0.00]; time −2.1 [−4.8, 0.3]. Scene 2: identical to
  Full in success, questions and time.
- **¬E** (no binding or exemplar reuse). Scene 1: 0.679 (+0.018 [−0.018, 0.054]); time −7.0 [−9.8, −4.1] s with the medians 19.8 against 14.6 s: the
  bindings and exemplars save the checks that resolve a contest, not the questions. Scene 2: −0.042 [−0.104, 0.000].
- **A0** (recovery off): Section 4; no demonstrated value, a loss in scene 2.
- **B1** (one shot, open loop). Scene 1: 0.545, wrong-target 98 per thousand, +0.152 [0.071, 0.241] for Full at +0.16 questions and +10.4 s. Scene 2:
  equal success (0.000 [−0.104, 0.104]) at +0.23 questions and +9.2 s.
- **Commission-once:** not run (Section 1); Commission2 follows the benchmark.

**Continuity** (Full-forced against v1.1 B2, paired per plan on the 112 and 48 k = 0 states):

| plan | scene 1: Full-forced | v1.1 B2 | difference | scene 2: Full-forced | v1.1 B2 | difference |
|---|---|---|---|---|---|---|
| direct | 0.696 [0.607, 0.777] | 0.670 [0.580, 0.750] | +0.027 [−0.045, 0.098] | 0.958 [0.896, 1.000] | 0.917 [0.833, 0.979] | +0.042 [0.000, 0.104] |
| prep_o1 | 0.321 [0.223, 0.420] | 0.616 [0.518, 0.714] | −0.295 [−0.429, −0.170] | 0.729 [0.583, 0.855] | 0.854 [0.750, 0.958] | −0.125 [−0.271, 0.042] |
| prep_o2 | 0.562 [0.446, 0.670] | 0.732 [0.634, 0.821] | −0.170 [−0.286, −0.054] | 0.646 [0.479, 0.792] | 0.812 [0.708, 0.917] | −0.167 [−0.333, −0.021] |
| all | 0.527 [0.467, 0.586] | 0.673 [0.613, 0.735] | −0.146 [−0.211, −0.080] | 0.778 [0.708, 0.847] | 0.861 [0.799, 0.917] | −0.083 [−0.160, −0.007] |

The direct plan reproduces v1.1 within noise in both scenes. The preparation plans do not, and the cause is the verdict rule, not the executor: with
the wrist yes/no at its learned weight 0.5, the first call of a preparation plan (the relocation) ended "ambiguous" in 91 of 224 scene-1 calls
(all 91 with truth success), against 7 of 224 in v1.1 at weight 0.0 (from the rows), and the driver abandons a plan whose call did not end "success".
The page's second reading (the wrist yes/no re-scored at 0.0): the v1.1 re-scoring tool reproduces the logged verdicts at 0.5 (3 of 448 steps differ)
and changes 117 of 448 at 0.0, but it cannot continue a plan that was abandoned after an ambiguous preparation, so plan success under the second
reading is not computable offline; what can be said is that at weight 0.0 the 91 abandoned preparations would mostly have been read as successes and
the plans continued. This affects the forced-branch arms and the per-plan numbers only: the chosen-plan arms picked direct in every state.

**λ re-scoring (appendix, D15: no role in any decision).** Mean of success − time / λ per state:

| arm | scene 1: λ = 60 / 150 / 300 / 1000 s | scene 2: λ = 60 / 150 / 300 / 1000 s |
|---|---|---|
| Full | 0.3601 / 0.5583 / 0.6244 / 0.6707 | 0.5515 / 0.7539 / 0.8214 / 0.8686 |
| Full-rep | 0.2989 / 0.4838 / 0.5455 / 0.5886 | 0.5245 / 0.7473 / 0.8216 / 0.8736 |
| Full-forced (direct) | 0.4453 / 0.5960 / 0.6462 / 0.6814 | 0.6397 / 0.8309 / 0.8946 / 0.9392 |
| B1 (direct) | 0.4011 / 0.4872 / 0.5159 / 0.5360 | 0.6658 / 0.7913 / 0.8332 / 0.8624 |
| Frozen-all | 0.0839 / 0.4032 / 0.5096 / 0.5841 | 0.5427 / 0.7421 / 0.8085 / 0.8551 |
| ¬T | 0.2550 / 0.4663 / 0.5367 / 0.5860 | 0.5081 / 0.7282 / 0.8016 / 0.8530 |
| ¬E | 0.2441 / 0.5048 / 0.5917 / 0.6525 | 0.5779 / 0.7812 / 0.8489 / 0.8963 |
| A0 | 0.4201 / 0.5698 / 0.6197 / 0.6547 | 0.6247 / 0.8249 / 0.8916 / 0.9383 |
| never-ask | 0.1852 / 0.3687 / 0.4299 / 0.4727 | 0.5083 / 0.6533 / 0.7017 / 0.7355 |
| always-ask = ask-if-contested | 0.3384 / 0.5211 / 0.5820 / 0.6246 | 0.5301 / 0.7495 / 0.8227 / 0.8739 |
| oracle-identity | 0.4187 / 0.5532 / 0.5980 / 0.6294 | 0.6447 / 0.7954 / 0.8456 / 0.8808 |

## 7. Pre-declared predictions (Amendment G; a miss is a miss)

| statement | predicted | observed | 95 % | met |
|---|---|---|---|---|
| Full − Frozen-all success, scene 1 | ≥ +0.04 | +0.080 | [−0.009, 0.170] | met |
| Full − Frozen-all success, scene 2 | ≥ 0.00 (CI may include 0) | 0.000 | [−0.062, 0.062] | met |
| Full − never-ask success, scene 1 | ≥ +0.08 | +0.205 | [0.125, 0.295] | met |
| always-ask − Full questions per episode, scene 1 | ≥ +0.30 | 0.000 | [−0.027, 0.027] | **MISS** |
| always-ask − Full success, scene 1 | ≤ +0.05 | −0.054 | [−0.116, −0.009] | met |
| ask-if-contested vs Full, scene 1 | at equal or higher Full success, Full asks fewer by ≥ 0.05 | success −0.054, questions 0.000 | [−0.027, 0.027] | **MISS** |
| always-ask − Full questions per episode, scene 2 | ≥ +0.30 | 0.000 | [0.000, 0.000] | **MISS** |
| always-ask − Full success, scene 2 | ≤ +0.05 | +0.021 | [−0.042, 0.083] | met |
| ask-if-contested vs Full, scene 2 | as above | success +0.021, questions 0.000 | [0.000, 0.000] | **MISS** |
| oracle-identity − Full success, scene 1 | ≤ +0.12 | −0.054 | [−0.116, −0.009] | met |
| question-count slope of Full over episodes | < 0 in at least one scene | scene 1 +0.00005, scene 2 −0.00053 | - | met (point estimate; neither interval excludes 0) |
| camera set (C4, offline) | T entries ignore, B / E weak_prior under another rig, no exception | holds in both scenes | - | met |
| benchmark rows | see the benchmark report | not yet run | - | pending |

The four misses are one fact: in this family the D15 rule asks about every contested target and never substitutes a check, so always-ask and
ask-if-contested cannot ask more than Full and Full cannot ask less than ask-if-contested. The basis written for the predictions ("Full's checks
resolve most contests"; "learned reliabilities let Full check instead of ask") was wrong for the living room.

## 8. Limits and what the numbers do not say

1. **The noise floor dominates scene 1.** Two identical configurations differ by 0.089 in success on the same 112 states (decision-identical in
   0.911 of states; the differences start at the 13th state in the run order and compound through the store). Every success difference below 0.09
   in scene 1 and 0.02 in scene 2 is unreadable; the C2 gates fail for this reason as much as for the effects' size. A paired design with cached
   perception answers (the replay cache of commit 1) would remove the servers' part of the floor; the learning part remains by construction.
2. **Scene 2 has no headroom.** Full, Frozen-all, ¬T, ¬E, A0 and the asking arms all lie between 0.875 and 0.958 on 48 states; the only arm below is
   never-ask (0.750). Nothing about the memory's value can be read there.
3. **The table's content.** The held-out test says the condition keys add nothing to the routine constants at this n (except B in scene 2). This
   is a statement about the keys and the family, not about memory in general; the kitchen family (D13) with its stage entries is where the keys were
   expected to matter.
4. **The policies coincide.** With one answer worth identity 1.0 by declaration and the checks' learned reliabilities below it by more than ε, D15
   always asks when it may; the λ-free frontier has two distinct points here, never-ask and "ask when contested", and Full sits on the second. The
   value the memory shows (fewer questions and less time than Frozen-all in scene 1) comes from the bindings and exemplars that remove the contest
   before any decision, not from choosing checks over questions.
5. **The verdict rule at weight 0.5 abandons preparation plans** (Section 6); the chosen-plan arms avoided the effect by choosing direct, which also
   means the plan-choice rule was never tested on a state where preparation would have paid.
6. **Recovery** was not shown to help and cost success in scene 2 (4 of 48 states).
7. **Commission-once has not run**; the "parameters measured once" question is open until Commission2.
8. **One home, one rig, simulation.** C4 is a mechanics check here; the benchmark room is the first real tool-axis and environment change.

## 9. Provenance

- Runs: 24 directories `outputs/pilot/agent12_scene{2,1}_<arm>` (12 arms per scene), every `meta.json` at module version 4893fe8d72f8 with the same
  35-entry code map and camera set a596aac6 (checked 2026-10-12 09:58); the failed Commission directories `_FAILED_storepath` and `_FAILED_priors`
  (empty or partial, not read); the oracle-identity stores renamed `store_DISCARDED_oracle`.
- Analysis at report time (2026-10-12 09:54): `agent12_stats.py` d6d8ef521039, `analyze_agent12.py` 1d50727e2ebc, `memory_stats.py` e824d11f5460,
  `agent_stats.py` 68057353a798, `perception_stats.py` b5334ac20b6c; command `pilot/run.sh python scripts/analyze_agent12.py --prefix
  ../outputs/pilot/agent12 --v11-prefix ../outputs/pilot/agent11 --scenes scene2,scene1 --boot 2000 --n-perm 200 --out ../outputs/pilot/agent12_report`
  (exit 0, log `outputs/pilot/agent12_report.log`).
- From-the-rows scripts: `.superpowers/sdd/2026-10-11-agent-v12-commit3/rows_v12.py` (Section 1); the checks of Sections 3, 4 and 6 were one-off
  read-only scripts run in the session (their outputs are quoted in the ledger rows of 2026-10-12).
- Pre-declaration: A's page sha1 7ca2faddfd036910a3081e15f428675087c78225 (unchanged); B's amendment set f2677c5ac2a85f8ba2c65466e7184c820efaedfa at
  the chain's start (`FROZEN_SHA1` of `chain_v12.sh`), 6d9d384f5bc3b1bc9c142b463c1e46af5a09f573 after Amendments 1-2; the freeze record
  `.superpowers/sdd/2026-10-11-agent-v12-commit3/freeze.txt`.
- Git: the chain's code at 5403390 (commit 3 Task 3) and 6206c34 (Task 4, the chain script); during the chain the commits touched only analysis files,
  tests, documents and ledgers (63fb599, be5a325, 7d1a219, d31c338, 997d478, 3495778, ab2db34); after the chain 8857ee7 (the chain script's correction),
  99b0dd4 (Amendment 2, B-0055) and this document.

## 10. Dated addition (2026-10-15, Agent A): commit 4 and the re-run arms Full2 / A0-2 (pre-declaration Amendment A-1)

Added beside Sections 1-9, which stay as written. Authority: the user's decision of 2026-10-14 ≈ 20:05 CDT on A's review
(`docs/capability-agent-v12-review-A.md`; PROJECT.md D33). The arms, the analysis script and the predictions were written to A's pre-declaration page
(Amendment A-1, 2026-10-14 20:20 CDT, page sha1 7dc4bb8568e3121dd030887ba00edfc48a73045a) before any state ran. Numbers below come from
`.superpowers/sdd/2026-10-14-agent-v12-commit4/compare_rerun.py` (the pre-declared analysis, output `outputs/pilot/agent12_rerun_c4.{json,txt}`) and
two read-only scripts kept beside it (`analyze_rerun.py`, `arm_stats.py`); the same parent-cluster bootstrap as Section 3 (B = 2000, seed 20261011).

**What changed (commit 4, 7c36feb; module version `11bab11fd0d2`, core `958e09628d7a`, executor and perception unchanged).** R-1: the planner's
`infeasible` conclusion reads a declared prior of 0.1 (the chain read the routine default 0.88) and the act books that key. R-2: closing on nothing
labels no identity entry; the task giver's "which" answer grades the exemplar match. R-3: the yes/no pairs are graded by the verdict of the evidence
without them (leave-one-out); `Reliability.weight` and `YesNoCheck.yes_given_wrong` stay declared. Four rulings are in the commit-4 ledger (no
step-level infeasible handler; the belief-level refutation after closing on nothing stays; v1.1's pending-claims False label removed too; the pair of
the source that made a verdict ambiguous is graded without it).

**Runs.** `run_rerun.sh`, 2026-10-14 22:11:17 to 2026-10-15 04:42:17 CDT, scene 2 then scene 1, Full2 (k = 3) then A0-2 (k = 1, `--recovery off`);
every arm exit 0 with module version `11bab11fd0d2` in its `meta.json`; fresh stores; the servers as they ran (SAM3 :8114, Molmo :8122), one client at a
time. Directories `outputs/pilot/agent12_<scene>_{Full2,A02}`, chain log `outputs/pilot/rerun_c4_chain.log`.

**Per arm** (same columns as Section 3; the chain's Full and A0 repeated for reading, from Section 3).

| scene | arm | states | success per state [95 %] | questions per episode | time per episode, mean [95 %] / median (s) | wrong-target steps per 1000 (count) | target right before act | successes per hour | plan picks |
|---|---|---|---|---|---|---|---|---|---|
| 1 | Full (chain) | 336 (k = 0, 1, 2) | 0.690 [0.604, 0.774] | 0.18 [0.11, 0.26] | 19.8 [17.0, 22.6] / 14.6 | 8.9 (3 of 336) | 0.991 [0.976, 1.000] | 125.4 | direct 336 |
| 1 | **Full2** | 336 (k = 0, 1, 2) | **0.729 [0.649, 0.804]** | 0.31 [0.22, 0.39] | 27.3 [24.3, 30.5] / 17.0 | 2.7 (1 of 365) | 0.997 [0.991, 1.000] | 96.0 | direct 252, prep_o1 32, prep_o2 52 |
| 1 | A0 (chain) | 112 (k = 0) | 0.670 [0.571, 0.759] | 0.14 [0.07, 0.21] | 15.0 [12.0, 18.0] / 12.9 | 8.9 (1 of 112) | 0.991 [0.973, 1.000] | 161.0 | direct 112 |
| 1 | **A0-2** | 112 (k = 0) | **0.786 [0.688, 0.875]** | 0.27 [0.18, 0.36] | 24.6 [21.6, 27.9] / 15.8 | 7.7 (1 of 130) | 0.992 [0.976, 1.000] | 114.9 | direct 81, prep_o1 13, prep_o2 18 |
| 2 | Full (chain) | 144 (k = 0, 1, 2) | 0.889 [0.812, 0.951] | 0.19 [0.07, 0.33] | 20.2 [16.0, 24.9] / 15.3 | 0.0 (0 of 144) | 1.000 | 158.1 | direct 144 |
| 2 | **Full2** | 144 (k = 0, 1, 2) | **0.924 [0.875, 0.965]** | 0.17 [0.06, 0.31] | 20.8 [16.3, 25.6] / 15.3 | 0.0 (0 of 149) | 1.000 [1.000, 1.000] | 160.0 | direct 137, prep_o1 4, prep_o2 3 |
| 2 | A0 (chain) | 48 (k = 0) | 0.958 [0.896, 1.000] | 0.19 [0.06, 0.33] | 20.0 [16.0, 24.5] / 15.3 | 0.0 (0 of 48) | 1.000 | 172.3 | direct 48 |
| 2 | **A0-2** | 48 (k = 0) | **0.979 [0.938, 1.000]** | 0.17 [0.06, 0.29] | 20.5 [16.5, 25.1] / 15.3 | 0.0 (0 of 51) | 1.000 [1.000, 1.000] | 171.6 | direct 45, prep_o1 1, prep_o2 2 |

**Paired differences** (a − b on the shared (layout, k); parent-cluster bootstrap).

| a − b | pairs | success | questions | time (s) |
|---|---|---|---|---|
| Full2 − Full, scene 1 | 336 (k = 0, 1, 2) | +0.039 [0.000, +0.086] | +0.13 [+0.06, +0.20] | +7.5 [+4.4, +10.9] |
| Full2 − Full, scene 1, per k | 112 each | k = 0: +0.045 [−0.018, +0.116] (0.741 vs 0.696); k = 1: +0.018 [−0.027, +0.071]; k = 2: +0.054 [−0.009, +0.116] | | |
| Full2 − Full, scene 2 | 144 (k = 0, 1, 2) | +0.035 [+0.007, +0.070] | −0.02 [−0.06, +0.01] | +0.5 [−1.1, +2.1] |
| Full2 − Full, scene 2, per k | 48 each | k = 0: +0.042 [0.000, +0.104]; k = 1: +0.021 [0.000, +0.063]; k = 2: +0.042 [0.000, +0.104] | | |
| A0-2 − A0, scene 1 | 112 (k = 0) | **+0.116 [+0.054, +0.179]** (0.786 vs 0.670) | +0.13 [+0.06, +0.20] | +9.7 [+6.5, +13.1] |
| A0-2 − A0, scene 2 | 48 (k = 0) | +0.021 [0.000, +0.063] | −0.02 [−0.06, 0.00] | +0.5 [0.0, +1.3] |
| Full2 − A0-2, scene 1 | 112 (k = 0) | −0.045 [−0.098, +0.009] | | |
| Full2 − A0-2, scene 2 | 48 (k = 0) | −0.063 [−0.146, 0.000] | | |

**Where the movement is (scene 1).** The direct plan was scored infeasible in 95 of 336 states; Full2 chose a preparation in 84 of them and direct in
the 11 where no preparation was feasible either; it never chose a preparation when direct was feasible (0 of 241). In the 84 switched states Full2
succeeded 0.321 against Full's 0.167 on the same states (paired +0.155 [−0.013, +0.321]); in the 252 states where both arms went direct the two are
equal, 0.865 vs 0.865 (paired 0.000 [−0.016, +0.015]). In the 95 infeasible states 0.305 vs 0.168. Scene 2: 11 of 144 states infeasible, 7 switched
(0.571 vs 0.143 there, paired +0.429 [+0.143, +1.000]); direct states 0.942 vs 0.927 (+0.015 [0.000, +0.045]). The extra questions and time of Full2
in scene 1 come with the preparation plans (two moves; the first asks about the obstacle when it is contested): +0.13 questions and +7.5 s per
state, the same +0.13 and +9.7 s in A0-2.

**Stores (Full2).** Learned (n > N0 = 10): `Act.success|conclusion=infeasible,shape_bin=flat` 0.032 (n 31) and `…medium` 0.083 (n 12) in scene 1,
`…flat` 0.062 (n 16) in scene 2 (the declared 0.1 was pessimistic in the right direction; the executed infeasible grasps succeeded 1 in 31).
`YesNoCheck.no_given_right|camera=wrist` 0.230 (n 305) in scene 1 against a truth of 81 / 345 = 0.235 from the rows (the chain had learned 0.012
against 0.137); 0.095 (n 66) in scene 2 against 5 / 61 = 0.082. No wrist answer was given for a wrong object in either scene (0 of 345 and 0 of 61),
so no `yes_given_wrong` truth exists here, as the amendment said. No `Reliability.weight` or `YesNoCheck.yes_given_wrong` entry was updated.
Identity entries: `GroundHome.right` bound + confirmed 0.997 (n 195) / 0.995 (n 123), bound + contested 0.856 (n 90) / 0.710 (n 31), plain + confirmed
0.978 (n 27), plain + contested 0.417 (n 12), bound + unverified 0.500 (n 14); `ExemplarMatch.right` 0.977 (n 264) / 0.981 (n 105).

**Exemplars and wrong-object acts.** Scene 1: four exemplar matches were graded wrong by the task giver's answer, and all four were wrong by the rows
(the matched candidate landed on another body: `standard-2026-007B` k = 1 and k = 2, the cream cheese box exemplar on the alphabet soup, answer
"none"; `standard-2026-014B` k = 1, the tomato sauce exemplar among ketchup / alphabet soup / nowhere, answer "none"; `swap-2027-005B` k = 1, the
alphabet soup exemplar on the tomato sauce, answer "A"). One exemplar was retired: the cream cheese box exemplar created at `standard-2026-045B`
k = 0 (66 uses, 2 wrong matches, both from the same layout 007B at two perturbation levels) under the module's two-wrong-matches rule. Scene 2: no
wrong match, nothing retired. Wrong-object acts: 1 of 365 steps in scene 1 (`standard-2026-007B` k = 0: status confirmed, no question, the grasp
planned on a phantom candidate that landed nowhere; failure stage `grasp_plan`), 0 of 149 in scene 2. G-2's quantities on Full2, reported as
observations (the gate was declared for Full and is not re-judged): 2.7 per thousand and 0.997 [0.991, 1.000] in scene 1, 0.0 and 1.000 in scene 2.

**Predictions (Amendment A-1; a miss is a miss).**

| id | statement | observed | met |
|---|---|---|---|
| P1 | Full2 chooses a preparation plan in ≥ 10 % of scene 1's states | 25.0 % (84 of 336) | **met** |
| P2 | Full2 − Full ≥ +0.05 in scene 1 (point) and ≥ 0.00 in scene 2 | scene 1 +0.039 [0.000, +0.086]; scene 2 +0.035 [+0.007, +0.070] | **miss** (scene 1 below +0.05) |
| P3 | scene 1 `no_given_right|wrist` in [0.05, 0.25] with n > N0 + 20 | 0.230, n 305 (truth 0.235) | **met** |
| P4 | no `Reliability.weight` / `yes_given_wrong` learned; an infeasible Act key learned, both scenes | none learned; `infeasible,flat` n 31 / n 16 | **met** |
| P5 | \|Full2 − A0-2\| ≤ 0.05 on k = 0 in scene 2 | −0.063 [−0.146, 0.000] (A0-2 0.979, Full2 0.917) | **miss** |
| P6 | wrong-object acts ≤ 1 % of Full2's steps in scene 1 and no exemplar retired in either scene | 0.27 % (1 of 365); one exemplar retired in scene 1 | **miss** (the retirement) |

**Reading.**
- The plan-level defect of the review (R-1) is gone: the agent leaves the direct plan in a quarter of scene 1's states, exactly the states whose
  grasp its own planner rejected, and nowhere else. The success gain sits entirely in those states and is smaller than the review's offline
  counterfactual (+0.045 at k = 0 against the estimated +0.10): the counterfactual took the forced arm's preparation rows, while the live preparations
  of Full2 succeed 0.32 in the switched states. P2 is a miss by that margin; scene 1's interval touches 0 and the gain is below the noise floor
  δ = 0.089 of Section 2, so the headline remains "within noise", with the split above as the mechanism evidence.
- With recovery off the same fixes are worth +0.116 [+0.054, +0.179] in scene 1 (A0-2 − A0, k = 0), and Full2 − A0-2 is −0.045 / −0.063 on k = 0 in
  the two scenes: after the fixes the recovery handlers remain a net loss (the chain's Full − Full-forced was −0.083 in scene 2; the review's R-5).
  P5 assumed the loss came with the infeasible grasps; it did not. A0-2 is the better arm at k = 0 in both scenes. The handler path is the next lever
  and is not changed here.
- The wrist reliability is now learned from label-free pairs and is calibrated (0.230 vs 0.235); the chain's self-labelling (R-3) is gone.
- P6's miss is a threshold effect, not a label error: all four "wrong match" grades were truthful, and the retired exemplar was right in 64 of 66 uses;
  the two-wrong-matches rule counted one layout's two perturbation levels as two independent errors. A rule per layout family (or a rate) belongs in the
  kitchen spec; no code change here (D2, no object-specific fixes).
- Costs: in scene 1 Full2 asks +0.13 questions and spends +7.5 s per state more than Full; successes per hour fall from 125 to 96 because the
  preparation plans are longer; in scene 2 the costs are flat.
- Not re-judged: gates G-1 … G-6 (declared for Full); the counterfactual of the review stays an estimate; the kitchen asking rule (D34) is not part of
  these arms. Commission2 (Amendment 2) was run by A on B's script on 2026-10-14 20:08-22:07 (both scenes exit 0; its rows are in
  `outputs/pilot/agent12_report.md`); its row in Sections 1 and 3 is B's to fill (A-0037) or will be added later with the R-7 caveat of the review.

**Provenance.** Code 7c36feb (commit 4; `pilot/cap_pilot/agent/{priors_v1.json,loop.py,registry.py}`, tests `pilot/tests/test_agent_commit4.py`,
`pilot/tests/test_agent_loop.py`; fast suite 474 passed / 54 skipped on `main`); spec dated additions §2.3 / §2.6 / §3; ledger and scripts
`.superpowers/sdd/2026-10-14-agent-v12-commit4/{progress.md,compare_rerun.py,run_rerun.sh,analyze_rerun.py,arm_stats.py}`; chain log
`outputs/pilot/rerun_c4_chain.log`; per-arm logs `outputs/pilot/agent12_<scene>_{Full2,A02}.log`; pre-declaration page sha1 after Amendment A-1
7dc4bb8568e3121dd030887ba00edfc48a73045a.

## 11. Dated addition (2026-10-16, Agent A): commit 5 and the arm Full3 (pre-declaration Amendment A-2)

**What changed.** The user's decision of 2026-10-15 (PROJECT.md D35) after Section 10: the handler path (R-5) as commit 5 with a new arm, over the
kitchen-first alternative. Diagnosis from the rows of Section 10's arms (ledger `.superpowers/sdd/2026-10-15-agent-v12-commit5/progress.md`): every
handler loss of Full2 against A0-2 on k = 0 (7 of scene 1's 9 handler differences, 1 in scene 2) was a blocked act that `clear_nearest_blocker`
relocated before the grasp (the target's grasp then failed: grasp_plan, grasp_exec, lift), while A0-2 placed the same state after v1.1's remedy (the
blocked neighbours' marked check, then the leaders-only retry). Blocked steps by remedy — scene 1: relocation 17 of 54 placed (0.31; Full2), check 12
of 21 (0.57; A0-2); scene 2: 8 of 12 against 5 of 5. `blocked` (R-26) is an identity signal (an alternative of a contested neighbour would take another
grasp or none), and the loop treated it as a physical block (relocate first, unconditionally). Commit 5 (16e5723, module version `727ba304e914`; core
`027d64253e12`; the executor-group version moved to `8a30bdc7af8d` only because `agent/routines.py` is pinned in that group and gained the skill
function, every executor module proper byte-identical; perception `5508f0f5a973` unchanged): `verify_then_retry` is a named skill with its own entry;
after `blocked` the loop ranks the two remedies by the rule of spec §3 on their entries at the failure signature σ — success within ε, then expected
questions (none for either), then expected time (the check's declared 1.2 s per neighbour; the relocation's measured seconds, declared 16 s = the
chain's relocation median before a run's first) — and the chosen remedy's entry learns from the act that follows it; both priors 0.5 (declared
uninformative, as commit 2 declared the handlers'), so at the prior the check runs first and the relocation runs where the memory has seen the check
fail at σ (p < 0.48). `reperceive_then_grasp` after `no_hold` or a lost hold is unchanged; the recovery-off path is unchanged (A0-2 not re-run). Six
tests watched to fail first (`tests/test_agent_commit5.py`), two old expectations changed; fast suite 480 passed / 54 skipped. Spec §2.2 carries the
dated addition; the pre-declaration page's Amendment A-2 (page sha1 46aa04d23e8f0a1b7c32f3d35f5f32c8f2ad3d77) fixed the arm, the analysis
(`compare_rerun3.py`) and the predictions Q1–Q6 before any state ran.

**Runs.** `run_rerun3.sh`, 2026-10-15 18:45:03 to 10-16 00:05:10 CDT, scene 2 then scene 1, Full3 (k = 3): scene 2 144 states 18:45:15–20:10:48
(5133 s wall, 35.6 s per state), scene 1 336 states 20:11:00–00:05:09 (14049 s, 41.8 s per state); both exit 0; `meta.json` module version
`727ba304e914` in both; the default `order_seed`, so the state order is Full2's. One Molmo client at a time; the servers as they ran (nothing
restarted); the client's EGL rendering on GPU 1 (≈ 0.5 GB).

**Per arm** (the columns of Section 3; Full2 and A0-2 repeated from Section 10 for reading).

| scene | arm | states | success per state [95 %] | questions per episode | time per episode, mean [95 %] / median (s) | wrong-target steps per 1000 (count) | target right before act | successes per hour | plan picks |
|---|---|---|---|---|---|---|---|---|---|
| 1 | Full2 (§10) | 336 (k = 0, 1, 2) | 0.729 [0.649, 0.804] | 0.31 [0.22, 0.39] | 27.3 [24.3, 30.5] / 17.0 | 2.7 (1 of 365) | 0.997 [0.991, 1.000] | 96.0 | direct 252, prep_o1 32, prep_o2 52 |
| 1 | **Full3** | 336 (k = 0, 1, 2) | **0.777 [0.693, 0.851]** | 0.29 [0.21, 0.37] | 24.9 [22.0, 28.0] / 16.1 | 2.6 (1 of 378) | 0.997 [0.992, 1.000] | 112.1 | direct 252, prep_o1 32, prep_o2 52 |
| 1 | A0-2 (§10) | 112 (k = 0) | 0.786 [0.688, 0.875] | 0.27 [0.18, 0.36] | 24.6 [21.6, 27.9] / 15.8 | 7.7 (1 of 130) | 0.992 [0.976, 1.000] | 114.9 | direct 81, prep_o1 13, prep_o2 18 |
| 2 | Full2 (§10) | 144 (k = 0, 1, 2) | 0.924 [0.875, 0.965] | 0.17 [0.06, 0.31] | 20.8 [16.3, 25.6] / 15.3 | 0.0 (0 of 149) | 1.000 [1.000, 1.000] | 160.0 | direct 137, prep_o1 4, prep_o2 3 |
| 2 | **Full3** | 144 (k = 0, 1, 2) | **0.931 [0.882, 0.972]** | 0.17 [0.05, 0.31] | 19.6 [15.7, 24.0] / 15.3 | 6.7 (1 of 150) | 0.993 [0.980, 1.000] | 171.0 | direct 137, prep_o1 4, prep_o2 3 |
| 2 | A0-2 (§10) | 48 (k = 0) | 0.979 [0.938, 1.000] | 0.17 [0.06, 0.29] | 20.5 [16.5, 25.1] / 15.3 | 0.0 (0 of 51) | 1.000 [1.000, 1.000] | 171.6 | direct 45, prep_o1 1, prep_o2 2 |

Per k, Full3 scene 1: 0.786 / 0.768 / 0.777 (Full2 0.741 / 0.714 / 0.732); scene 2: 0.938 / 0.917 / 0.938 (Full2 0.917 / 0.917 / 0.938). Full3's plan
picks equal Full2's state by state (commit 5 acts after the plan is chosen).

**Paired differences** (parent-cluster bootstrap, B = 2000, seed 20261011).

| a − b | pairs | success | questions | time (s) |
|---|---|---|---|---|
| Full3 − Full2, scene 1 | 336 (k = 0, 1, 2) | **+0.048 [+0.021, +0.077]** | −0.01 [−0.04, +0.01] | **−2.4 [−3.9, −1.0]** |
| Full3 − Full2, scene 1, k = 0 | 112 | +0.045 [0.000, +0.089] (0.786 vs 0.741) | | |
| Full3 − Full2, scene 2 | 144 (k = 0, 1, 2) | +0.007 [−0.014, +0.028] | −0.01 [−0.03, +0.01] | −1.2 [−3.0, +0.3] |
| Full3 − Full2, scene 2, k = 0 | 48 | +0.021 [0.000, +0.063] | | |
| Full3 − A0-2, scene 1 | 112 (k = 0) | **0.000 [−0.036, +0.036]** (0.786 vs 0.786) | | |
| Full3 − A0-2, scene 2 | 48 (k = 0) | −0.042 [−0.104, 0.000] (0.938 vs 0.979) | | |
| Full3 − Full (chain), scene 1, per k | 112 each | k = 0: +0.089 [+0.018, +0.161]; k = 1: +0.071 [+0.018, +0.134]; k = 2: +0.098 [+0.027, +0.170] | | |
| Full3 − Full (chain), scene 2, per k | 48 each | k = 0: +0.063 [0.000, +0.126]; k = 1: +0.021 [−0.042, +0.083]; k = 2: +0.042 [0.000, +0.104] | | |

**Where the movement is.** Scene 1: in the 54 states where Full2 had relocated a blocker, Full3 − Full2 = +0.296 [+0.143, +0.462] (17 won, 1 lost,
36 equal); the other 282 states are identical state by state (+0.000, every outcome the same: the two arms share the state order and diverge only
where the code path differs). Scene 2: the 12 relocated states +0.083 (2 won, 1 lost), the other 132 identical. Against the chain's Full, the gain of
Full3 sits in the preparation states (84 states: 0.476 vs 0.167, paired +0.310 [+0.133, +0.481]; Full2 had 0.321 there), the direct states at +0.012
[−0.007, +0.033] (0.877 vs 0.865). Against A0-2 on k = 0: scene 1 is a tie (107 equal, 2 won, 2 lost — one after a closed-on-nothing re-perception,
one with a different plan); scene 2's two lost states (`scene2-butter_1-2028-018B` grasp_plan, `scene2-orange_juice_1-2028-009A` release) are the same
two that Full2 lost without any handler — the trajectory's noise between a k = 3 and a k = 1 run, not the handlers.

**Blocked steps by remedy.** Full3 chose the check in every blocked step that had a choice: scene 1 56 of 56 (by signature blocked1/flat 24,
blocked1/medium 24, blocked2+/flat 5, blocked2+/medium 3), scene 2 12 of 12; the relocation was never chosen (no check entry fell below 0.48), so
`cost:Handler` was never measured and no relocation entry learned. Outcomes of the blocked steps (agent verdict; the executor's truth of the last
call): scene 1 Full3 success 36 / ambiguous 11 / failure 8 / abstained 1 (truth 47 of 56 = 0.84) against Full2's relocation 17 / 8 / 31 (truth 25 of 56
= 0.45) and A0-2's check 12 / 3 / 6 (truth 15 of 21); scene 2 Full3 11 / 0 / 1 (truth 11 of 12) against Full2 8 / 2 / 2 (truth 10 of 12). Two further
blocked steps of scene 1 had no choice (a second block in the same step; the check as before).

**Stores (Full3).** `Handler.verify_then_retry.success` learned per signature: scene 1 blocked1/flat 0.62 (n 34), blocked1/medium 0.74 (n 34),
blocked2+/flat 0.67 (n 15), blocked2+/medium 0.62 (n 13); scene 2 0.54–0.64 (n 12–14). `Handler.reperceive_then_grasp.success` in scene 1:
no_hold/flat 0.50 (n 12), no_hold/medium 0.55 (n 11), lift/medium 0.54 (n 13), transport_exec/medium 0.62 (n 13). `Act.success|conclusion=infeasible,flat`
0.034 (n 29), `…,medium` 0.091 (n 11); wrist `no_given_right` 0.235 (n 337; the rows' truth 79 of 358 = 0.221); `cost:Act` 13.5 s (n 382). Observation
on the `no_hold` remedy (unchanged by commit 5): in scene 1 "leader refuted, re-perceived" ran in 14 steps → 1 success, 8 abstained, 3 infeasible,
1 failure, 1 ambiguous; "re-perceived" after a lost hold in 6 → 4 successes; in scene 2 one of each, both failures (one of them the scene's
wrong-object act, below).

**Exemplars and wrong-object acts — with a correction to Section 10.** Wrong-object acts: scene 1 1 of 378 steps (`standard-2026-007B` k = 0, the
same phantom-candidate grasp as Full2's); scene 2 1 of 150 (`scene2-milk_1-2028-016A` k = 1: after a closed-on-nothing, the re-perception's new leader
was the orange juice; lift failed). G-2's quantities (observations): 2.6 per thousand and 0.997 [0.992, 1.000] in scene 1; 6.7 and 0.993 [0.980,
1.000] in scene 2. Exemplars: scene 1 graded 261 right / 5 wrong, two retired (a cream cheese box exemplar, 69 uses, 2 wrong; a tomato sauce exemplar,
3 uses, 2 wrong); scene 2 96 right / 0 wrong, none retired. **Checked against the landings (evaluation only: the matched candidate of the episode row
against `candidate_landings`), four of Full3's five "wrong match" grades are untruthful, and so are three of Full2's four. Section 10's sentence "all
four 'wrong match' grades were truthful" was wrong, and the retirement is not a threshold effect but a grading defect of commit 4's rule (R-2), in two
forms (finding R-8):** (i) after a grasp closed on nothing, the belief-level refutation (commit 4, ruling 2) puts the matched candidate — the right
body (`standard-2026-007B` k = 1 and k = 2 in both arms, `standard-2026-014B` k = 2 in Full3) — into the refuted list; the question then draws only
the remaining candidate, the task giver rightly answers "none" about it, and the grading (`matched candidate in ob.refuted`) counts that answer
against the match; (ii) with two candidates on one body (`swap-2027-005B` k = 1: alphabet_soup_1#1 and #2 both on the soup), the task giver's letter
names one of them and the grade compares candidate ids, so the other duplicate's match is "wrong". The one truthful grade (`standard-2026-014B` k = 1)
matched a phantom. The retired cream cheese exemplar was right in every graded use in both arms (66 of 66 in Full2, 69 of 69 in Full3). The label-free
fix is to grade a "none" only against the candidates that answer drew, and to treat a pick as confirming a body rather than a candidate id (a duplicate
inside the picked candidate's extent is not refuted); it is not made here (the arms are run) and goes to the user as a candidate commit 6, or to the
kitchen spec together with the retirement rule. The effect on the headline is small (losing the exemplar costs later states a match, not a success),
and none of Q1–Q6 depends on it.

**Predictions (Amendment A-2; a miss is a miss).**

| id | statement | observed | met |
|---|---|---|---|
| Q1 | the check remedy chosen in every blocked step of scene 2 and in ≥ 60 % of scene 1's | 100 % in both scenes (12 of 12; 56 of 56) | **met** |
| Q2 | Full3 − Full2 ≥ +0.02 in scene 1 and ≥ 0.00 in scene 2 (point, all k) | +0.048 [+0.021, +0.077]; +0.007 [−0.014, +0.028] | **met** |
| Q3 | \|Full3 − A0-2\| ≤ 0.03 in scene 1 and ≤ 0.05 in scene 2 on k = 0 (point) | 0.000 [−0.036, +0.036]; −0.042 [−0.104, 0.000] | **met** |
| Q4 | a `verify_then_retry` entry learned (n > N0) in both scenes; no relocation entry learned in scene 2 | four entries per scene (n 12–34); none | **met** |
| Q5 | Full3 − Full2 time per state ≤ 0 in scene 1 (point) | −2.4 s [−3.9, −1.0] | **met** |
| Q6 | wrong-object acts ≤ 1 % of Full3's steps in scene 1 | 0.26 % (1 of 378) | **met** |

**Reading.**
- The handler loss of Section 10 is gone, and it went the way the spec names: the memory, not a hard-wired order, decides which remedy to try, and
  with uninformative priors the cheaper remedy runs first; nothing in the living room taught the agent to relocate (the check's learned success stayed
  at 0.62–0.74), so the relocation never ran. Full3 is the best chosen-plan arm so far in both scenes (0.777 and 0.931 over all k; 0.786 and 0.938 at
  k = 0).
- Recovery is now neutral rather than a loss: Full3 = A0-2 at k = 0 in scene 1, and the scene-2 gap is two trajectory states. With the check chosen
  everywhere, Full3's blocked path is A0-2's, so the only recovery left to measure is `reperceive_then_grasp`, whose steps rarely end in a placement
  (1 of 14 after a closed-on-nothing in scene 1); its value is still undemonstrated, and R-5's second observation (the human witness dropped at
  re-perception) stands.
- Against the chain's Full, commits 4 and 5 together are worth +0.089 [+0.018, +0.161] in scene 1 at k = 0 (+0.071 / +0.098 at k = 1 / 2), i.e. at the
  noise floor δ = 0.089 of Section 2 rather than inside it as in Section 10; all of it sits in the preparation states (+0.310 on 84 states), the direct
  states unchanged. Scene 2 moves by +0.02 to +0.06 per k.
- Costs fell: −2.4 s per state and −0.01 questions in scene 1 (successes per hour 96 → 112), −1.2 s in scene 2.
- R-8 corrects Section 10's P6 reading: the exemplar retirements are grading defects of commit 4, not threshold effects; the fix is label-free and small,
  and whether it is commit 6 or a kitchen-spec rule is the user's call.
- Not re-judged: gates G-1 … G-6; the chain's arms and Section 10's arms stay as reported; Commission2's row (Amendment 2) is still B's to fill
  (A-0037) or will be added with the R-7 caveat.

**Provenance.** Code 16e5723 (commit 5; `pilot/cap_pilot/agent/{decide,loop,routines,registry}.py`, `priors_v1.json`, tests
`pilot/tests/test_agent_commit5.py`, `pilot/tests/test_agent_{handlers,registry}.py`; fast suite 480 passed / 54 skipped on `main`); spec dated
addition §2.2; ledger and scripts `.superpowers/sdd/2026-10-15-agent-v12-commit5/{progress.md,compare_rerun3.py,run_rerun3.sh,diag_handlers.py,diag2.py,diag3.py,arm_stats3.py,analyze_rerun3.py}`;
chain log `outputs/pilot/rerun_c5_chain.log`; per-arm logs `outputs/pilot/agent12_<scene>_Full3.log`; comparison `outputs/pilot/agent12_rerun_c5.{json,txt}`;
pre-declaration page sha1 after Amendment A-2 46aa04d23e8f0a1b7c32f3d35f5f32c8f2ad3d77. The R-8 check: every `ExemplarMatch.right` update graded
False, the matched candidate of the episode row against its landing in `steps.eval.jsonl` (evaluation only; the same check on Full2's rows).
