# Kitchen drawer probe package (D18, gate by gate) — ledger

Agent B's workspace for the kitchen drawer probe package: design notes `docs/capability-drawer-probe-design.md`, pre-declaration `docs/capability-drawer-probe-predeclaration.md` (draft, unfrozen), later the drivers' outputs under `outputs/pilot/drawer_*` and the analysis scripts here. Times CDT. Nothing in `pilot/` is edited; new modules only (A-0020, PROJECT.md §8.4).

## 2026-10-09

- 16:29–16:36 Read A-0021～A-0025 (`docs/agents/agent-a.md`), `PROJECT.md` revision 16 (header, §1.2 (10), §1.3, §4 D16–D18, §5.1, §5.2–§5.4, §6.4, §6.7, §6.8, §7, §9), A's review workspace `.superpowers/sdd/2026-10-09-tx2-review-A/` (README, probe_summary, recount_summary), A's spec v0 and v1.2 pre-declaration draft, the brainstorm records' kitchen parts (D13 README §2.1, §3, §5, §6; r1_T §3.3, §3.6, ⑤; r1_K §3.2, ⑤; r2_T; r1_R V-3/V-4; r2_K; r2_M; general-architecture README X2 row, r1_E §3.1, §3.3), the pilot modules (`scene.py`, `scenecfg.py`, `collision.py`, `kinematics.py`, `planner.py`, `primitive.py`, `harness.py`, `predicates.py`, `layouts.py`, `release.py`, `run.sh`, `bootstrap.py`, tests' conftest), and the LIBERO-PRO kitchen assets (`wooden_cabinet.xml`, `articulated_objects.py`, kitchen BDDL files, `libero_suite_task_map.py`, `libero_kitchen_tabletop_manipulation.py`, `mounted_panda.py`, the kitchen arena's cameras). Files only; no scene instantiated; no GPU.
- 16:43 Appended Section 7 (dated addendum) to `docs/capability-tx2-results.md` on the user's instruction: A-0025 (a) exact binomial bounds (B recomputed: 0/93 → 0.039, 0/27 → 0.128, 0/1391 → 0.0026 two-sided; one-sided 0.032 / 0.105 / 0.0022), (b) A's tight-placement probe and the qualifications of Sections 0 and 3, (c) M_near as the relevant myopic arm (3/93: exact [0.007, 0.091]), (d) small points and A-0024 (2) L's label source. Nothing above the addendum changed. File 73 lines, sha1 c583fd1d1ed4.
- 16:46 Wrote the design notes (124 lines) and the pre-declaration draft; both marked DRAFT, unfrozen; waiting for the user's review before any implementation or run. Premises: limited placement zone R, hidden contents H, side effects (sweep zone S), ≥ 2 movable obstacles near the next task's object, a planning-only sequential-arrival sub-probe (A-0025 (4), D16, D17). Gate sequence G0 → K0 → E-V1 → probe; thresholds written before anything is computed; [to fix at G0] numbers listed.
- GPU statement: every `pilot/run.sh` process creates an EGL context on GPU 1 (no compute); K0's W2 renders depth with it; SAM3 inference only in probe part (b), announced beforehand. No run of any kind before the user says go.

## Open

- User's review of both drafts and the five questions in the design notes Section 9.
- Agent A's comments (B-0031) before Sections 0–4 freeze.
