# Agent v1.2 commit 1: gate G-0 (zero-behaviour-change equivalence) report

Status: **complete** (recording 2026-10-09 20:19 to 2026-10-10 03:05 CDT; replay 03:10 to 05:50; warm-start check 05:14 to 05:57; written 2026-10-10 06:00 CDT). Verdict in §4; one reading of the gate's wording needs the user's decision.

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
| module version of the replay tree | `a16bd2df680f` (core `97ca9d3e392c`, executor `c67877296867`, perception `5508f0f5a973`); v1.1: 37a2cc7b249f |
| test suites | fast: 402 passed, 53 skipped (`task-10-suite.log`, tree 6f04376 = 1227796 plus the comparison tool's `--record-replay` flag); full with `PILOT_SLOW=1` and both servers up: 455 passed, 0 failed (`slow-suite.log`, 05:10 to 05:14 CDT) |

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

### 3.2 Replay on the finished tree (gate step 3: the refactored agent decides as the old code did)

Each replay run (new code, every perception answer from the cache, no server) is compared with its own recording (old code, live servers, the same cache) in **full mode**, store files included, with `--cross-version` (the module hashes differ by construction) and `--record-replay` (the cache mode field differs by construction); results in `outputs/pilot/c1gate_replay_<scene>_<arm>.vs_record.json`. The last column is the same replay run against the October v1.1 run in prefix mode (`…compare.json`).

| run | states | cache hits (every stored answer and its repeats; no miss) | replay wall time | replay vs its recording, full mode | replay vs v1.1, prefix mode |
|---|---|---|---|---|---|
| scene 2 B0 | 48 | 654 | 14 min | **IDENTICAL** | **IDENTICAL** |
| scene 2 B1 | 48 | 1,440 | 19 min | **IDENTICAL** | DIFFERENT (as the recording: server drift, §3.0) |
| scene 2 B2 | 48 | 1,792 | 23 min | **IDENTICAL** | DIFFERENT (as the recording) |
| scene 1 B0 | 112 | 1,422 | 27 min | **IDENTICAL** | **IDENTICAL** |
| scene 1 B1 | 112 | 2,808 | 31 min | **IDENTICAL** | DIFFERENT (as the recording) |
| scene 1 B2 | 112 | 4,464 | 46 min | **IDENTICAL** | DIFFERENT (as the recording) |

"IDENTICAL in full mode" means: `meta.json` (every key but the cache mode and the version hashes), `order.json`, `steps.jsonl`, `steps.eval.jsonl`, `plans.jsonl`, `plans.eval.jsonl`, `calls.eval.jsonl`, `store/cases.jsonl`, `store/capability.json`, `store/corrector.json`, `store/meta.json`, `store/knowledge_<scene>.json` and every image, after B-0016's excluded wall-clock and latency fields. 12,580 cached answers were served in all; the first replay attempt (§3.0 finding 3) is not counted.

### 3.3 Artefact checks on the replay runs (the new files, which the comparison does not cover)

For every replay run: `meta.json["perception_cache"]["mode"] == "replay"`, the three group versions present, `stamps_read_rule == {use 0, weak_prior 0, ignore 0, no_sidecar True}` (a fresh store); `store/episodes.jsonl` has exactly one row per `steps.jsonl` row with the same `call_id` sequence (205, 216, 226, 461, 458, 518 rows); `store/stamps.json` holds exactly the keys of `store/capability.json` (12, 12, 25, 9, 10, 18 entries) with `current` equal to `meta.json["stamps"]` (body = executor version `c67877296867`, tool = the tool tag | perception version | language-prior cache hash). Every episode row and every stamp sidecar passed the truth-name guard when written.

### 3.4 Warm start from v1.1's final table (gate step 4)

`run_agent.py --store-init outputs/pilot/agent11_scene2_B2/store`, scene 2, B2, 48 states, run live (record mode into a separate cache `outputs/pilot/perception_cache_storeinit/`, because a warm-started agent decides differently and would miss the gate cache): the driver printed `[warn] the store's table was written by module version 37a2cc7b249f (this run: a16bd2df680f): read-only, learning off`; `meta.json`: `table_read_only true`, `store_status {table: read_only, knowledge: loaded, corrector: reset}`, `stamps_read_rule.no_sidecar true`; the run completed (225 steps, 144 plans, plan success 0.806; 0 table updates written; `capability.json` byte-identical to the v1.1 store's; no `stamps.json` written because a read-only table is never saved; `episodes.jsonl` rows carry `memory.learn = false`). Its decisions are not compared with anything (by design they differ from the fresh run: they predict from v1.1's final table).

### 3.5 Tests

Fast suite at the replay tree: 402 passed, 53 skipped (the simulator and server tests), up from 339 passed / 52 skipped at v1.1 (the 4 kitchen tests are Agent B's; the rest are the 10 new test files of commit 1 and the fix pass). Full suite with `PILOT_SLOW=1`, both servers up: 455 passed, 0 failed, 4 min 27 s. The driver smoke test added after finding 3 runs under `PILOT_SLOW=1`.

## 4. Verdict

**What the gate exists to test, the refactor, passes on every pair:** six of six replay runs are identical to the runs of the old code on the same cached answers, in every agent-visible file, in every evaluation file, in every store file and in every image, over 160 states and 2,084 steps; 12,580 cached perception answers were served without a miss; all tests pass. The two arms that use SAM3 alone are moreover identical to the October v1.1 runs end to end (replay vs v1.1: IDENTICAL for B0 in both scenes), which also shows that the record/replay transport and the comparison tool are sound.

**The frozen wording is met in three of its four clauses and cannot be met in the fourth for a reason outside the refactor:** "B0 byte-identical to the v1.1 runs" (met), "B2 decision-identical through the replay cache" (met: replay = recording on every field), "all tests pass" (met), "B1 byte-identical to the v1.1 runs" (not met: today's Molmo server answers at least one request per prefix differently from the October server, §3.0 finding 2; the recording made with the *old* code shows the same difference, so the refactor is not the cause; the behaviour is statistically the same, §3.1).

**Reading proposed to the user (2026-10-09 22:00 CDT, pending):** B0 against v1.1 as declared; B1 and B2 against their own recordings through the cache; the comparison of the Molmo arms with October reported as a server finding, not a gate criterion. Under that reading **G-0 passes**. Under the literal reading, the B1 clause fails for a server reason and the pre-registered consequence (the refactor becomes its own sub-project, spec §5.1) would be applied to a difference the refactor did not cause; Agent A recommends against. The pre-declaration carries the outcome note with both readings; the amendment is written only if the user adopts it.

## 5. Limits

- The gate is run on prefixes (112 / 48 states), not the full runs (about 15.5 h of GPU at the v1.1 pace); the comparison commands are the same for a full run.
- Replay = recording is exact; recording = October is exact only for the arms that do not use Molmo. Today's Molmo (restarted, memory share 0.69 instead of 0.85, vLLM 0.15.0 V1 engine) answers a few requests per prefix differently from the October server; which of restart, memory share or software is the cause cannot be separated without October's raw answers. Both servers are deterministic within a session (0 content differences in 2,628 repeated requests across the recordings; §3.0 finding 1 corrects an earlier wrong reading).
- The cache holds what the recorded runs used, not a proof of server determinism in general (B-0016 ②).
- The warm-start check shows loading and running, not any claim about decisions.
- Three bookkeeping artefacts are kept with the data: the first scene 2 B2 recording log (`c1gate_record_scene2_B2.aborted.log`), the first replay attempt's log (`c1gate_replay.attempt1.log`), and the recorder's over-counted mismatch file of the scene 2 B2 recording (`perception_cache_v11/mismatches.jsonl`, 304 envelope-only rows).
