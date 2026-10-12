# Plan: agent v1.2 commit 3 — camera set in the tool stamp, one question per name per task, baseline policies, chain script (executed by Agent B)

**Status 2026-10-11 19:10 CDT: Tasks 1–4 done** (a25d27a, bed45a6, 5403390, 6206c34; fast suite 449 passed / 54 skipped). Hand-off in the ledger `.superpowers/sdd/2026-10-11-agent-v12-commit3/progress.md`; the chain waits for the freeze and the GPU go.

Written 2026-10-11 19:01 CDT by Agent B on the user's authorization of 2026-10-11 evening (B-0049: "Do you need anything from A to do 1 and 2? If not, go ahead and do that."). All edits to A's files carry "on A's files by the user's decision of 2026-10-11" in the commit message; A reviews on return against the Review Focus below.

## Global constraints

1. Truth never enters agent-visible records or the memory (`persist.guard_record`; the oracle-identity arm is evaluation only, its store is discarded, pre-declared as an exception).
2. No change to D15's ranking. The new policies are *separate* entries of `POLICIES`; the default stays `d15`.
3. One commit per task, tests first, the fast suite green at every commit (`pilot/run.sh pytest tests -q`, exit code via `PIPESTATUS`).
4. No GPU in this plan. The chain (Task 4's script) runs only after the pre-declaration page is frozen and the user gives the GPU go.
5. Spec wording is the authority: §1.1 (camera set invalidates T), §3 ("one per name per task"), B-0048 (λ-free headline).

## Review focus (for A on return)

1. Task 1: is the camera set the right granularity (the home cameras' model-frame pose and field of view), and does a changed set make T entries `ignore` and B entries `weak_prior`, nothing else?
2. Task 2: does "one question per name per task" block only a second *answered* question about the same target within one state, never a first one, and never a check?
3. Task 3: do `always-ask` and `ask-if-contested` reuse the v1.1 absent / confirmed paths unchanged and never learn differently from `d15` (same updates, different choices)?
4. Task 4: does the chain script reproduce the frozen arm table exactly (arm, k, scenes, flags), with the new arms appended and marked as amendments?

## Tasks

- **Task 1 — Camera set in the tool stamp.** `stamps.camera_set_tag(cameras)` (sha1[:8] of name → rounded model-frame pos, quat, fovy; order independent), `stamps.scene_cameras(scene, names)`, `current_stamps(..., camera_set=None)` → tool `<tag>|<perception>|cams=<id>|lp=<hash>`. Drivers (`run_agent.py`, `run_bench_libero.py`) pass the home cameras' set and record it in meta. Tests: tag canonicalisation, the read rule under a changed camera set, drivers' meta field.
- **Task 2 — One question per name per task.** `AgentStep` keeps the set of targets whose "which" question was *answered* in this state; a later call of the same state about such a target starts with `ask_blocked`. Skipped questions do not count. Test: two calls on the same step and target → the second asks nothing.
- **Task 3 — Baseline policies.** `decide.always_ask_policy` (contested or unverified → AskUser while allowed, visible and within budget, else ActRaised) and `decide.ask_if_contested_policy` (KnowNo-style: more than one live candidate → AskUser, a single unverified candidate → ActRaised; no checks, no views); registered in `POLICIES`; `--policy` choices extended in both drivers. The oracle-identity arm is `B2-frozen` + `always-ask` + `--ask-cost 0` (no new code). Tests in `test_agent_decide.py`.
- **Task 4 — Chain script and amendment draft.** `pilot/scripts/chain_v12.sh` from the pre-declaration's arm table (Full k=3, Full-rep, Full-forced, B1, Frozen-all, Commission-once, ¬T, ¬E, A0; M-perm offline) plus the amendment arms (always-ask, ask-if-contested, oracle-identity), marked DRAFT until the freeze; `docs/capability-agent-v12-predeclaration-amendments-B.md`: B's proposed amendment text for A's page (B-0048 headline, new arms, oracle exception, benchmark protocol stub, real-robot stub, hash placeholders).

## File structure

- Modify (A's files, by the user's decision): `pilot/cap_pilot/agent/stamps.py`, `pilot/cap_pilot/agent/loop.py`, `pilot/cap_pilot/agent/decide.py`, `pilot/scripts/run_agent.py`, `pilot/tests/test_agent_stamps.py`, `pilot/tests/test_agent_decide.py`, `pilot/tests/test_agent_loop.py`.
- Modify (B's): `pilot/scripts/run_bench_libero.py`, `pilot/tests/test_bench_libero.py`.
- Create: `pilot/scripts/chain_v12.sh`, `docs/capability-agent-v12-predeclaration-amendments-B.md`, `.superpowers/sdd/2026-10-11-agent-v12-commit3/progress.md`.
