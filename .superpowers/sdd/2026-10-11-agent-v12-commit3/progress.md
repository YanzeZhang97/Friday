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

