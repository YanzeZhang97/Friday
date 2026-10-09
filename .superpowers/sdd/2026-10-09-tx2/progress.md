# Ledger: T-X2, sequential task pairs in the living room (Agent B)

Task: the second of the three items the user assigned on 2026-10-08 (PROJECT.md Section 4, D18; A-0020; accepted in B-0022). Pre-declaration: `docs/capability-tx2-predeclaration.md`. Results (to be written): `docs/capability-tx2-results.md`. Rules: known-geometry planning only (CPU through `pilot/run.sh`, no GPU compute), no edits to the frozen v1.1 modules (new files `pilot/cap_pilot/tx2.py`, `pilot/scripts/run_tx2.py`), outputs under `outputs/pilot/tx2_*` and this workspace. Times are CDT.

## 2026-10-09

- 00:06 Session start on the user's "继续". A has no new message (last A-0020); PROJECT.md revision 13; no process running.
- 00:08–00:25 Read for the design: the T-X2 row and its context (`r1_T.md` Section 5, `r2_T.md`), `harness.py` (PLANS, run_layout, perturb_layout, P_REGION), `primitive.py` (rollout, plan_grasp, plan_transport, dest_geometry, nominal_state, Dest), `predicates.py` (PredicateEvaluator.evaluate / diagnose), `scene.py` (ObjectInfo, world_state, contain_region, set_layout), `layouts.py` (WORKSPACE, parking, full_poses, SPECS), `scenecfg.py`; the v1.1 relocation call durations (calls.eval sim_seconds: scene 1 median 16.2 s for successful relocations, scene 2 16.15 s).
- 2026-10-09 00:14 Pre-declaration DRAFT written (55 lines, draft sha1[:12] 2d65c98cbf36); B-0027 notifies A. Next: implement the module and the script, unit-check the sampler, smoke run on two eligible states per scene, then freeze and run.
