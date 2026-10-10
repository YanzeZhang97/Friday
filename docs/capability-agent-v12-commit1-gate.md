# Agent v1.2 commit 1: gate G-0 (zero-behaviour-change equivalence) report

Status: **recording done (2026-10-09 20:19 to 2026-10-10 03:05 CDT), replay in progress** (03:10 CDT start on 1227796); the sections marked [to fill] are completed when the replay ends.

## 1. What the gate asks

Pre-declaration G-0 (`docs/capability-agent-v12-predeclaration.md`, Gates table, frozen wording): on the v1.1 configuration, B0 and B1 byte-identical to the v1.1 runs after the excluded fields; B2 decision-identical through the replay cache; all tests pass. The size was fixed in the plan before any run (`docs/superpowers/plans/2026-10-09-agent-v12-commit1.md`, Task 10): the first 112 states of scene 1 and the first 48 states of scene 2 in the v1.1 job order (`--limit 112` / `--limit 48`, `--order-seed 0 --perturbations 3`, the same permutation as the full runs), for the arms B0, B1 and B2 of both scenes. The excluded fields are B-0016's verified list (`docs/agents/agent-b.md` B-0016): wall-clock and latency fields, timestamps, and across code versions the module hashes.

## 2. What was run

| item | value |
|---|---|
| v1.1 reference runs | `outputs/pilot/agent11_{scene1,scene2}_{B0,B1,B2}` (module version 37a2cc7b249f; `--perturbations 3 --yesno-weight 0.0 --ask-cost 30 --order-seed 0 --contact-close 60`) |
| recording code | v1.1 behaviour plus the record/replay transport of Task 2 and nothing later, run from the detached worktree `../Friday-c1-record`: f139c9e (`RECORD_SHA`) for scene 2 B0 and B1; e2db55a (the recorder keeps the first answer on a differing repeat) for scene 2 B2; 98a80b7 (`RECORD_SHA3`: the determinism check compares answer content, not vLLM's per-call envelope) for the three scene 1 runs — the three differ only in `cap_pilot/replay.py`'s recording bookkeeping |
| recording | `.superpowers/sdd/2026-10-09-agent-v12-commit1/record_prefixes.sh`, tmux `cap-c1record`, 2026-10-09 20:19 CDT start; outputs `outputs/pilot/c1gate_record_<scene>_<arm>/` (git-ignored); log `outputs/pilot/c1gate_record.log` |
| perception cache | `outputs/pilot/perception_cache_v11/` (gzip JSON per content hash); tool tag `sam3=aspire.sim.cap.serving.launch_sam3_server;molmo=allenai/Molmo2-8B` |
| servers during the recording | SAM3 :8114 (GPU 1, tmux `cap-sam3`, up since 2026-09-30); Molmo :8122 restarted by Agent A at the user's instruction ("Run Molmo and continue on your side", 2026-10-09 ~20:16 CDT) with `MOLMO_GPU_UTIL=0.69` because other users' processes held 8.5 GB of GPU 0 (v1.1 ran it at 0.85; greedy decoding, so the KV-cache budget is not expected to change answers; the record-vs-v1.1 comparison below is the check) |
| replay code | `REPLAY_SHA` = 1227796 (2026-10-10 03:10 CDT: the finished tree after the review fix pass 57f2582, the recorder fixes 91b43d4 and the driver fix 1227796, with Agent B's kitchen-only commits in between; no pinned file modified in the tree) |
| replay | `replay_prefixes.sh`, tmux `cap-c1replay`; no server (EGL context only); outputs `outputs/pilot/c1gate_replay_<scene>_<arm>/` |
| comparison tool | `pilot/scripts/compare_equiv.py --prefix --cross-version` (`cap_pilot/equiv.py`, Task 1 + the review fix pass); `compare_all.sh record|replay` |
| fast suite at the replay commit | [to fill] |

## 3. Results

### 3.0 Two findings during the recording

1. **The recorder's determinism check first compared the whole response body.** vLLM stamps every chat answer with a fresh `id` and `created`, so every repeated Molmo request looked "not deterministic" and the scene 2 B2 run aborted at its first state (21:35 CDT). Comparing the answer content instead (`replay.answer_content`: the chat choices' message contents) shows **0 content differences in 148 repeated Molmo requests** of that run and 0 in 1,438 + 678 + 61 repeats of the scene 1 runs: both servers are deterministic within a session. The run was restarted on a recorder that keeps the first answer and counts mismatches; the check was then corrected (commits e321917, 91b43d4 on main; e2db55a, 98a80b7 on the worktree).
2. **Today's Molmo does not answer every request as the October server did.** The SAM3-only arm B0 is byte-identical to v1.1 in both scenes; every arm that uses Molmo diverges from v1.1 at some state (scene 2 B1 at state 9, scene 2 B2 at state 4, scene 1 B1 and B2 at state 58) and the divergence propagates through the learned corrector and the capability table. The behaviour is statistically the same (table below). The cause is outside the refactor: the server was restarted with a smaller memory share (0.69 vs 0.85; weights and decoding unchanged) and may differ in software from October; it cannot be separated further without October's raw answers. Consequence for the gate: the October runs are a valid reference for B0 only; for B1 and B2 the reference is each arm's own recording, compared through the cache (amendment proposed to the user on 2026-10-09 22:00 CDT, decision pending).

3. **The first replay attempt (03:06 CDT, tree bd3b92b) died at start in every run**: the review fix pass had moved the stamp computation (which now hashes the language-prior cache) above the line that creates the language-prior client, an `UnboundLocalError` on every driver run. No test executed the driver's pre-loop code (the fast suite only imports `run_agent.py`), and the replay-mode smoke I had run by hand predated the fix pass. Fixed in 1227796 with a slow driver smoke test (`tests/test_run_agent_pinned.py::test_driver_replay_mode_reaches_the_first_perception_call`, `PILOT_SLOW=1`, about 15 s, no server) that fails on the bug and passes after it; the replay was relaunched at 03:10 on that tree.

### 3.1 Recording vs v1.1 (gate step 2: the transport layer changes nothing; the servers still answer as in October 2026)

Comparison: `compare_equiv.py --prefix --cross-version`, results in `outputs/pilot/c1gate_record_<scene>_<arm>.compare.json`. Drift columns: calls per run (today / October), the first call whose uncorrected perceived centre (`geometry.center_raw`) differs and by how much, calls off by more than 2 cm, calls whose evaluation truth (`call_success`) differs, and the plan success rate (`plans.eval.jsonl`) on the prefix.

| run | states | field-by-field | calls | first centre difference | > 2 cm | call truth differs | plan success today / October | cache stored / repeated / content mismatches |
|---|---|---|---|---|---|---|---|---|
| scene 2 B0 | 48 | **IDENTICAL** | 48 / 48 | none | 0 | 0 | identical | 654 / 0 / 0 |
| scene 2 B1 | 48 | DIFFERENT | 216 / 217 | state 9, 16.1 cm | 3 | 5 | 0.743 / 0.729 | 1146 / 294 / 0 |
| scene 2 B2 | 48 | DIFFERENT | 226 / 226 | state 4, 0.6 cm | 3 | 9 | 0.819 / 0.806 | 1200 / 288 / 0 (304 envelope-only) |
| scene 1 B0 | 112 | **IDENTICAL** | 112 / 112 | none | 0 | 0 | identical | 1361 / 61 / 0 |
| scene 1 B1 | 112 | DIFFERENT | 458 / 458 | state 58, 6.1 cm | 2 | 0 | 0.440 / 0.440 | 2130 / 678 / 0 |
| scene 1 B2 | 112 | DIFFERENT | 518 / 519 | state 58, 0.1 cm | 3 | 6 | 0.673 / 0.679 | 3026 / 1438 / 0 |

Cache: `outputs/pilot/perception_cache_v11/`, 1.2 GB, 9,397 stored answers. Recording wall time 6 h 46 min in all (scene 2: 29 + 46 + 67 min; scene 1: 62 + 82 + 115 min), about 1.3 to 1.8 times the v1.1 pace because GPU 1 (SAM3 and the renderer) was shared with ten other processes at 97 % utilisation; the plan's "about 1 h 45 min" had divided the v1.1 wall times by the wrong state count (1008 / 432 instead of 336 / 144).

### 3.2 Replay vs v1.1 (gate step 3: the refactored agent decides as v1.1 did)

[to fill: six rows, `outputs/pilot/c1gate_replay_<scene>_<arm>.compare.json`; cache hit counts from each run's log]

### 3.3 Artefact checks on the replay runs

[to fill: meta keys, episodes.jsonl row count = steps.jsonl row count and call ids, stamps.json entries = capability.json entries]

### 3.4 `--store-init` from v1.1's final table (gate step 4)

[to fill]

### 3.5 Tests

[to fill]

## 4. Verdict

[to fill]

## 5. Limits

- The gate is run on prefixes (112 / 48 states), not the full runs (about 15.5 h of GPU); the comparison commands are the same for a full run.
- B2's identity is up to the excluded latency fields, which differ between a live and a replayed run by construction.
- The cache does not prove that the servers are deterministic (B-0016 ②); record mode asks the server every time and refuses an answer that does not repeat within the recording, and the record-vs-v1.1 comparison catches a server that drifted since the v1.1 runs.
- Molmo was served with a smaller KV-cache budget than in v1.1 (0.69 vs 0.85 of GPU 0); the comparison in §3.1 is the evidence that this did not change any answer on these prefixes.
