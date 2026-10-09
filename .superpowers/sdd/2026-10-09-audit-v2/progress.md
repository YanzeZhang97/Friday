# Ledger: zero-GPU audit package v2 of the agent v1.1 data (Agent B)

Task: the first of the three items the user assigned to Agent B on 2026-10-08 (PROJECT.md Section 4, D18; agent-a.md A-0020; accepted in agent-b.md B-0022). Pre-declaration: `docs/capability-agent-v11-audit-predeclaration.md`. Results (to be written): `docs/capability-agent-v11-audit.md`. Rules: read-only on `outputs/pilot/agent11_*`, zero GPU, no edits under `pilot/`, new outputs under this workspace or `outputs/pilot/audit11_*`. Times are server local time, CDT (UTC−05:00).

## 2026-10-08

- 22:26–22:35 Read A-0019, A-0020 and PROJECT.md revision 13 (Sections 4, 7, 8.4). User's instruction (about 22:25, in Agent B's session): commit, and accept A's assignment.
- 22:28 Commit 4a4f070 (v1.1 work products). 22:33 Commit 5d5780b (agent-b.md with B-0019 to B-0023: Section 5.4 verified, correction of the "sub-second" phrase, acceptance of D18 with planned dates, commit notice).
- 22:35–22:46 Read, for the pre-declaration: the 2026-10-08 brainstorm record (README Sections 0 to 8, r1_M, r2_M, r2_R, r2_K, r2_P, the T-X and V tables of r1_T, r1_R, r1_P) and its scripts (`work_M/{mde,lambda_value,q_drift,store_stats}.py`, `work_R/{mde_ablation,lambda_replay,r2_calcs}.py`, `work_K/{release_sim,thresholds}.py`, `work_P/scripts/lambda_frozen.py`, with outputs); the 2026-10-07 record's Section 4 and its scripts (`work_D/{calib_replay,reactive,xtab,groundhome_right,r2_bias_acted,r2_closed_on_nothing}.py`, `work_N/{tool_axis,xscene}.py`, `work_R/{reliab,lopo,xtool,preq,xscene}.py`, `work_T/{composition_residual,seq_dependence}.py`); `pilot/cap_pilot/agent/{decide,capability}.py`, `priors_v1.json`, `pilot/run.sh`, `loop.py` lines 206 and 314 (grep), `run_agent.py` flags (grep); the field structure of `steps.jsonl`, `plans.jsonl`, `plans.eval.jsonl`, `steps.eval.jsonl`, `calls.eval.jsonl`, `store/cases.jsonl` of agent11_scene1_B2 (one record each, keys only). Nothing computed.
- 22:47 Pre-declaration DRAFT written: `docs/capability-agent-v11-audit-predeclaration.md` (items A to L, readings, expectations with tolerances, schedule). Freeze planned 2026-10-09 09:00 CDT unless A or the user objects. Notice to A: agent-b.md B-0024.
- 2026-10-08 23:18 FROZEN ahead of plan on the user's instruction ("可以 做吧", about 23:10 CDT; A had not yet read B-0024). Status line and schedule row updated, freeze line appended; sha1[:12] of the frozen file **4934553bad8f** (126 lines). Computation starts now, items A, B, G, L first. Scripts: this workspace (`audit_lib.py`, `item_*.py`), run with the system `python3 -I`; outputs in `out/`.

## 2026-10-08, late evening (computation after the freeze)

- 23:19–23:50 Items computed with the system python3 -I; scripts in this workspace, outputs in `out/`:
  - `audit_lib.py` (loaders; the agent's charged time per step = Act/ActRaised pre-check costs + the other actions' cost_s, as rows_v11.py; cluster bootstrap by parent, 4000 resamples, seed 20261009; Wilson; MDE80). A first version summed the steps' `time_s` (the total time) as the agent time and was corrected after the report-median check failed; item B was re-run.
  - A `item_A.py`: power table (all R/M figures replicated), E's natural metric on the ketchup~tomato sauce sub-population, per-class testability. Fix after the first run: the E-metric verdict used the arm's n instead of the sub-population's n.
  - B `item_B.py`: paired means / medians, lambda appendix, exact replication of P's lambda_frozen.py procedure (seed 20261008) and of M's normal CIs: all OK; the report's total and agent-time medians reproduced. Reading line corrected to use the difference of the two arms' medians (E-5's statistic), with the median of paired differences beside it.
  - G `item_G.py`: drift and precision figures replicated exactly.
  - C `item_C.py` (+ `item_C_lib.py` shared replay helpers): LOPO log-loss per key and per class, cross-scene, 200 within-key permutations; replay reproduces the logged p_before to 0.
  - E `item_E.py`: counterfactual replays and mechanism 4 (4a pooling spread; 4b key consistency: 0 mismatches in scene 2, 3 Act.success key/step clearance mismatches in scene 1, all on wrong-target steps where the key describes the acted candidate). Fix after the first run: n_cands is logged as a bin string.
  - F `item_F.py`: divergence classes; fix after the first run: class codes.
  - D `item_D.py`: witnesses and ambiguity, B2 and the pooled k = 1 arms.
  - H `item_H.py`: tool-axis quantities and the random-label null. (The file was first written to the repository root by a working-directory slip of the tool and moved here; nothing else was touched there.)
  - I `item_I.py`: weight-1 replay and the decision proxy; the proxy's n_live now comes from the marked letters of a question / the marked check's n_cands, otherwise both n_cands_home and n_cands_home - 1 are tried.
  - K `k_scripts/`: the 2026-10-07 scripts copied and re-pointed at agent11_ (sed; the reactive.py import path and xtab.py's output path changed to this workspace); outputs `out/item_K_*.txt`; plus the plan-level composition residual computed inline (recorded in the results document).
  - J not started tonight (feasibility step pending: run_agent.py's state construction to be read).
- 2026-10-08 23:36 Interim commit of the workspace (scripts, k_scripts, outputs). Results document not yet written.

## 2026-10-08, late evening (continued)

- 23:39 J step 0: `item_J_replan.py --mode feasibility --limit 50` through `pilot/run.sh` (CPU; EGL context on GPU 1): 50/50 re-planned verdicts equal the logged ones (15 s).
- 23:40–23:48 J full run in tmux `cap-audit-j`: scene 1 (334 direct first attempts, variants + 32 particles, 314 s), scene 2 (144, 136 s); agreement 334/334 and 144/144. The 81 (3) `-r` ids are first executed attempts re-planned without hypotheses after a blocked first act; nothing is excluded. `item_J_replan.py` patched after the start to record the planner's detail string; `--mode variants` re-run for scene 1 (115 s) to get the detail features of the debiased variant.
- 23:49–23:53 `item_J_summary.py`: variants, flips, particle predictor against the single-point predictors, LOPO AUC under the debiased variant (first run failed on the `-r` step lookup; fixed).
- 2026-10-08 23:55 Results document written: `docs/capability-agent-v11-audit.md` (Sections 0–13). Pointer line appended to `docs/capability-agent-v11-results.md` (its only change). B-0026 published; commit follows. Not done: PROJECT.md sync (Agent A), T-X2 design notes (week 2).
