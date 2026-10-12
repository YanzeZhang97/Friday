# Capability-aware agent v1.2 (memory system v0): results

**DRAFT SKELETON, written by Agent B on 2026-10-11 at 23:21 CDT while the chain was running. No number in this file is a result until the chain has ended
and `outputs/pilot/agent12_report.{md,json}` exists; every place that takes a number is marked [fill]. The fixed facts (what was run, how, with which code)
are written now from the runs' `meta.json` and logs of scene 2 and from the chain script.**

Executed from 2026-10-11 19:37:27 (the chain log's start line) to [fill] as pre-declared in [capability-agent-v12-predeclaration.md](capability-agent-v12-predeclaration.md)
(Agent A's page, sha1 7ca2faddfd03… at the freeze) together with Agent B's frozen amendment set
[capability-agent-v12-predeclaration-amendments-B.md](capability-agent-v12-predeclaration-amendments-B.md) (frozen 2026-10-11 19:24 CDT, sha1
f2677c5ac2a8…, recorded in `pilot/scripts/chain_v12.sh` as the hash the chain runs under; Amendment 1 of 23:08 CDT below its freeze line, sha1 b0bcb09a24eb…
afterwards). The question is the page's: whether the four-kind memory has content (C1), changes decisions for the better against the declared priors (C2),
and whether invalidation by stamps is more than a relabelling (C4); with the user's decision of 2026-10-11 (B-0048) the headline carries no λ: success per
state first, questions and time beside it, the frontier never-ask / ask-if-contested / always-ask read by matched comparisons, successes per hour as the
abstract's scalar. Section numbers below follow the v1.1 results document ([capability-agent-v11-results.md](capability-agent-v11-results.md)).

Code: the agent `pilot/cap_pilot/agent/` at module version 4893fe8d72f8 (core 9841ff033ab4, executor 7761a7ebc84a, perception 5508f0f5a973; commits 1-3
of v1.2, the last 5403390 of 2026-10-11 19:08), the driver `pilot/scripts/run_agent.py`, the chain `pilot/scripts/chain_v12.sh`, the statistics
`pilot/cap_pilot/agent12_stats.py` (with `agent_stats.py`, `memory_stats.py`, `perception_stats.py`) and the report `pilot/scripts/analyze_agent12.py`.
Data: `outputs/pilot/agent12_scene{2,1}_<arm>/`, the per-run logs beside them, the chain log `outputs/pilot/agent12_chain.log`. Report:
`outputs/pilot/agent12_report.{md,json}` [fill: made at]. The chain was run by Agent B on the user's authorization of 2026-10-11 (B-0049, B-0051); the
execution ledger is `.superpowers/sdd/2026-10-11-agent-v12-commit3/progress.md`.

Where the numbers come from. Sections 2 to 7 copy `agent12_report.json` unless a number is marked. "Derived" marks arithmetic on reported numbers. "From
the rows" marks a count computed from the runs' own tables by `.superpowers/sdd/2026-10-11-agent-v12-commit3/rows_v12.py` (read-only). "v1.1" marks a
number of the v1.1 results document or of `outputs/pilot/agent11_report.json`.

## 1. What was run

**States, episodes, steps.** States as v1.1: scene 2, the 48 layouts (24 parents) of `outputs/pilot/transfer_scene2`; scene 1, the 112 layouts (56
parents) of `outputs/pilot/transfer_v2`; a state is a layout and one perturbation k. **Changed from v1.1 (page, "States, episodes, steps"):** an episode
is the plan the agent chooses for a state (`direct`, `prep_o1` or `prep_o2`, chosen by the D15 rule from the memory, with the recovery handlers available
inside it); success per state is that episode's truth success. The Full arm ran k = 3 (0, 1, 2); every other arm k = 1 (k = 0). Two arms keep the three
forced branches per state as v1.1 (Full-forced, the continuity run; B1, one-shot, which has no plan choice); their per-state numbers use the direct plan,
flagged, and their per-plan numbers stand beside.

[fill: the run table from `rows_v12.py` — scene, arm, k, ask cost, policy, memory switches, store init, plan choice, recovery, states, episodes, steps,
executed attempts, started, wall, per state, log end, traceback]

**Arms** (the page's table plus Amendment C). Full: the design, all kinds learn, recovery on, plan choice by the agent, policy D15 (ε 0.02, ε_q 0.05,
n_min 5), k = 3. Full-rep: Full again, k = 1. Full-forced: Full with the three forced branches and recovery off. B1: hybrid grounding, one shot, no doubt
handling, no learning. Frozen-all: `--memory-off B,T,E` (every entry at its declared prior, nothing written, bindings not applied; recovery on).
Commission-once: `--store-init` from the v1.1 B2 store of the same scene, `--memory-freeze` (the v1.1 table loads read-only as another module version,
37a2cc7b249f, with no stamps sidecar; the knowledge file loads; the corrector resets). ¬T: tool entries frozen. ¬E: no binding or exemplar reuse. A0:
recovery handlers off. never-ask: `--arm B2-noask` (abstains instead of asking). always-ask: `--policy always-ask` (asks about every unconfirmed target).
ask-if-contested: `--policy ask-if-contested` (asks when the candidate set has more than one member). oracle-identity: `--arm B2-frozen --policy
always-ask --ask-cost 0`, evaluation only, its store discarded (`store_DISCARDED_oracle`). M-perm: the offline replay with outcomes permuted within key
(`memory_stats.permutation_replay`), not a run. Uniform-rule: not run in the living room (D23).

**Configuration** (every run's `meta.json`). Order seed 0; contact closing 60; ask cost 30 s charged as time only (0 s in oracle-identity); plans `direct`,
`prep_o1`, `prep_o2`; wrist yes/no weight 0.5 [fill: confirm against the page's "two readings"]; exemplar extractor `exemplar_v1`; stores fresh except
Commission-once; the tool stamp `live|5508f0f5a973|cams=a596aac6|lp=3b31575a50fa` (perception code, the home cameras' set, the language-prior cache
3b31575a50fa); environment ids `scene2`, `scene1`; family `living-room pick-and-place`; privileges P1-P4. Scene 2: seven names, three confusable pairs
(butter ~ cream cheese box, ketchup ~ tomato sauce, milk ~ orange juice). Scene 1: [fill from meta].

**Servers.** SAM3 at http://127.0.0.1:8114 (GPU 1) and Molmo2-8B at http://127.0.0.1:8122/v1 (GPU 0), the processes already serving since the v1.1 chain
(not started by B); the driver on GPU 1 (`pilot/run.sh`); one run at a time by `chain_v12.sh` (nohup, pid 890861), scene 2 then scene 1, so one Molmo
client at a time. GPU 1 was shared with another user's job (utilisation 99 % when checked at 22:47). [fill: whether a server restarted]

**Time** (from the logs). [fill: chain start to "chain done"; per-arm wall; per state]. Scene 2's Full run took 2081 s for 144 states (14.5 s per
state; v1.1 B2: 50.5 s per state with three branches per state); the forced-branch runs 35-42 s per state.

**Code.** Every run's `meta.json` records the pinned hashes (13 core, 12 executor, 9 perception files; module version 4893fe8d72f8); [fill: equal in all
runs; rehashed after the chain]. `pilot/` was not edited while the chain ran except [fill: none expected; the analysis files `agent12_stats.py`,
`analyze_agent12.py`, `bench/stats.py` and their tests were added during the chain, they read the outputs and touch no agent module]. The analysis files at
analysis time: [fill: hashes].

**Definitions** (truth for evaluation only, as v1.1).

- **Success per state:** the chosen episode's plan success by the pilot's rule (every call's last executed attempt succeeded and no executed attempt moved
  another object beyond the tolerance, toppled one or took one off the table). The agent's verdicts never enter it.
- **Questions per episode:** the in-loop "which" questions charged in the episode (`plans.jsonl`); proactive clarifications are counted separately. With
  commit 3 a name answered earlier in the same state is not asked again (`ask_blocked_by_task_budget`).
- **Agent time** as v1.1 (every action's charged cost except the executor's, plus the checks inside an act); **total time** adds the executor's simulated
  seconds; both as means with medians beside (D15).
- **Wrong-target steps per thousand** and **target right before act** as v1.1 E-2.
- **CIs:** 95 % cluster bootstrap by parent layout, B = 2000, seed 20261011 (the benchmark's analysis uses the same seed). Paired differences merge on
  (layout_id, k); a k = 1 arm meets Full's k = 0 states.

**Deviations and events.**

1. **Commission-once crashed before its first state in scene 2 (21:48:43) and [fill: in scene 1]**: `chain_v12.sh` passed a store path relative to the
   repository root while the driver runs from `pilot/` (`FileNotFoundError`). Both runs were re-run after the chain with the corrected path under the
   same arm name (no state had run under it), Amendment 1; the failed directories are kept as `agent12_<scene>_Commission_FAILED_storepath`. [fill:
   re-run times, rows]
2. **The chain log's "exit 0" lines are not the runs' exit codes** (`$?` read after a command substitution, Amendment 1). Completeness is judged from the
   rows: [fill: every run's row count at its state count; every log ends with "done ... invalid states 0"].
3. **Interim look at scene 2.** On 2026-10-11 at 23:1x, with scene 2's runs through ask-if-contested finished, the analysis code was run on scene 2 alone
   into the session's scratchpad (B = 200, 30 permutations; nothing under `outputs/` written). No agent code or run configuration changed after it; the
   analysis code was still being finished (the λ table's rendering and a duplicate-row check were fixed after the look) and is pinned at analysis time.
   The look showed that in scene 2 the three asking policies (D15, always-ask, ask-if-contested) asked in the same states (the 9 of 48 contested at home
   plus 2 later contests); the §G prediction "always-ask − Full questions ≥ +0.30" is therefore a miss there (Section 7).
4. **The oracle-identity store is discarded** by the chain script after the run (`store_DISCARDED_oracle`) and read by nothing.
5. **After the chain:** the pipeline-video episodes (dev states, never reported), the two Commission re-runs, then the LIBERO-Pro benchmark chain
   (`chain_bench.sh`), all through `.superpowers/sdd/2026-10-11-bench-libero/after_chain.sh`.
6. [fill: anything else observed during the chain]

## 2. Gates

[fill from `agent12_report.md`, section "Gates": G-1 reported (δ, decision-identical share), G-2..G-6 with the per-scene inputs; the frozen wording of each
gate quoted from the page; the inclusive comparison and the fail-closed rule as v1.1]

## 3. Success per state and identity

[fill: per scene the arm table (success per state with CI, k, per-state plan), the paired differences Full − X, δ; the forced-branch arms' per-plan
numbers; wrong-target steps per thousand and target right before act]

## 4. What the agent did

[fill: questions per episode and the slope; agent time and total time (means, medians); the frontier points never-ask, Full, ask-if-contested, always-ask
and oracle-identity with the matched comparisons (amendment B: at the same success, fewer questions and seconds; at the same questions or time, more
success); successes per hour per arm; abstentions of never-ask]

## 5. Calibration, learning and invalidation

[fill: G-6's pieces — held-out log-loss per kind against the routine constant and the prior; M-perm (prequential Brier, drift gap, failing bins against
the permuted band); calibration bins of the logged updates; the composition residual; the question-count slope; C4 offline (the Full store's stamps under
its own rig and under another camera set, by kind, exceptions)]

## 6. The ablations and the continuity run

[fill: Frozen-all, Commission-once, ¬T, ¬E, A0 against Full (success, questions, time); Full-forced per plan against v1.1 B2 (k = 0), paired; what each
difference says, with its CI]

## 7. Pre-declared predictions (Amendment G)

[fill: the report's prediction table, a miss printed as a miss, each with its basis as written before the runs]

## 8. Limits and what the numbers do not say

[fill after the numbers; candidates seen in the interim look, to be checked on both scenes: scene 2 near the ceiling (Full ≈ 0.89); the asking policies
coincide on when to ask; recovery on versus off; the composition residual undefined when no preparation plan is chosen]

## 9. Provenance

[fill: the pinned hashes of all runs (equal), the analysis files' hashes at analysis time, the report command and its time, the ledger rows, the amendment
hashes, the git commits of the chain window]
