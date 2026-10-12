# Ledger: agent v1.2 commit 3 (Agent B, on A's files by the user's decision of 2026-10-11)

Plan: `docs/superpowers/plans/2026-10-11-agent-v12-commit3.md`. Authorization: B-0049.

| time (CDT) | task | what | result |
|---|---|---|---|
| 2026-10-11 19:01 | — | plan and ledger written | — |
| 2026-10-11 19:10 | 1 | camera set in the tool stamp: `stamps.camera_set_tag`, `scene_cameras`, `current_stamps(camera_set=)`; both drivers pass the home cameras' set and record it in meta; 2 tests | a25d27a; fast suite 445 / 54 skipped |
| 2026-10-11 19:10 | 2 | one question per name per task across the calls of a state: `AgentStep.asked_names`, `ask_blocked_by_task_budget` in the step record; loop test | bed45a6; 446 / 54 |
| 2026-10-11 19:10 | 3 | policies `always-ask`, `ask-if-contested` (separate POLICIES entries; D15 untouched); `--policy` choices in both drivers; identity oracle = B2-frozen + always-ask + ask-cost 0; 3 tests | 5403390; 449 / 54 |
| 2026-10-11 19:10 | 4 | `pilot/scripts/chain_v12.sh` (pre-declared arms + amendment arms; refuses to run until FROZEN_SHA1 is set and matches PREDECLARATION_SHA1; oracle store renamed, never reused); `docs/capability-agent-v12-predeclaration-amendments-B.md` (A–H) | 6206c34; `bash -n` ok; refusal path exercised (exit 2) |
| 2026-10-11 19:10 | — | **Hand-off**: A confirms the two [confirm] rows (Frozen-all = `--memory-off B,T,E`; Commission-once = v1.1 B2 store + `--memory-freeze`), merges the amendments as dated additions, records the freeze hash in the page and in `chain_v12.sh`; the user gives the predictions and the GPU go; then B runs the chain (scene2, scene1) and the benchmark arms after it | waiting |
| 2026-10-11 19:30 | fix | `run_agent.py`: plan-choice fallback key `choice_errors` → `choice_fallbacks` (the truth-name guard rejects "err"; a belief the planner cannot pose would have crashed the chain) — found by the benchmark dev smoke | d2bd260 (on A's file by the user's decision of 2026-10-11); fast suite 450 / 54 |
| 2026-10-11 19:37 | smoke | `run_agent.py` 2-state smoke on the commit-3 code (scene 1, Full arm, `outputs/pilot/agent12_smoke_scene1_Full`): exit 0, 2 / 2 states ran, meta carries `camera_set` a596aac6 (the benchmark room's is 0c46bc3d), policy d15; one state succeeded, one failed after a question | pre-chain smoke as the page's Procedure requires |
| 2026-10-11 19:37 | chain | **chain launched**: `PREDECLARATION_SHA1=f2677c5a… setsid nohup bash pilot/scripts/chain_v12.sh`, pid 890859; order scene2 then scene1; logs `outputs/pilot/agent12_chain.log` (per run) and `outputs/pilot/agent12_<scene>_<arm>.log`; ETA ≈ 30 h for the pre-declared arms plus the four amendment arms | running |
| 2026-10-11 23:08 | chain | **defect**: Commission-once crashed before its first state in scene 2 (store path relative to pilot/; `FileNotFoundError`), and the chain log's "exit 0" is the `date` substitution's status, not the run's. Completeness checked from rows (all other scene-2 arms complete). Store load checked offline (read-only, no sidecar). Re-run of both scenes' Commission after the chain via `after_chain.sh` (bench ledger dir), same arm name, corrected path; amendment 1 appended below the freeze line | amendments-B.md sha1 b0bcb09a24eb78bb197d2bdd46ebb4e501d02e91 |
| 2026-10-11 23:25 | analysis | `cap_pilot/agent12_stats.py` + `scripts/analyze_agent12.py` (+ 8 fast tests): chosen episode per state, paired differences on shared (layout, k) with parent bootstrap, δ and decision-identical share, question slope, gates G-1..G-6 fail-closed, amendment-B matched comparisons and successes per hour, §G predictions (MISS printed), continuity per plan vs v1.1 B2, memory content via memory_stats, C4 offline via the stamps read rule, λ appendix; exercised on the scene-2 outputs (interim, scratchpad, not a result) | fast suite 465 passed / 54 skipped |

## Runbook for the chain's end (written 2026-10-11 23:23 CDT, B)

1. Completeness from the rows, not the chain log: `python3 -I .superpowers/sdd/2026-10-11-agent-v12-commit3/rows_v12.py outputs/pilot agent12` (every arm at its
   state count: scene 2 48 / Full 144; scene 1 112 / Full 336; "done ... invalid states 0"; no Traceback). `after_chain.sh` (bench ledger dir) runs the video
   episodes, the two Commission re-runs and then `chain_bench.sh` by itself; its log is `outputs/pilot/after_chain.log`.
2. Fix `pilot/scripts/chain_v12.sh` for the record once it has exited (the `$?` after the command substitution; the store path `../outputs/...`), commit as [B][commit3].
3. Report: `pilot/run.sh python scripts/analyze_agent12.py --prefix ../outputs/pilot/agent12 --v11-prefix ../outputs/pilot/agent11 --out ../outputs/pilot/agent12_report`
   (B = 2000, 200 permutations; the Commission arms only after their re-runs: re-run the report then). Record the analysis files' hashes (`sha1sum pilot/cap_pilot/agent12_stats.py pilot/scripts/analyze_agent12.py pilot/cap_pilot/memory_stats.py pilot/cap_pilot/agent_stats.py pilot/cap_pilot/perception_stats.py`).
4. Fill `docs/capability-agent-v12-results.md` from the report and the rows (every [fill]); Section 7 copies the prediction table, misses as misses.
5. Video: `outputs/pilot/bench_libero_dev_video_full/pipeline_s01.mp4` / `s02.mp4` (composed by after_chain.sh); inspect frames (ffmpeg -ss ... -frames:v 1), send the one with `cf_success` true.
6. B-0055 to A: chain end, the report, the results document, the video, the benchmark start (page sha1 278869eac805…), the Commission re-runs' meta
   (`store_init`, `table_read_only` true, `memory.freeze` true).

