# Plan: LIBERO-Pro benchmark shell (spec `docs/superpowers/specs/2026-10-11-libero-pro-benchmark-design.md`), executed by Agent B

**Status 2026-10-11 23:05 CDT: Tasks 1–7 done** (c14f52d, 4a91f67, 40875a8, b36842e, 388d3e9; Task 6 smoke passed on the fourth attempt 19:35, fixes cddac5d / d2bd260 / 32f2553; Task 7 63fb599 and the pre-declaration frozen 23:03 CDT, sha1 278869eac805238d694e81b8f02e84f2e9b647c9). The arms run after the living-room chain through `pilot/scripts/chain_bench.sh` (launched by `.superpowers/sdd/2026-10-11-bench-libero/after_chain.sh`); ledger `.superpowers/sdd/2026-10-11-bench-libero/progress.md`.

Written 2026-10-11 17:22 CDT by Agent B on the user's decisions of 2026-10-11 (B-0046: benchmark comparison with two success columns; B-0047: "go with the defaults" on the spec's open questions).

## Global constraints

1. **Truth never enters agent-visible records or the memory.** The initial state, the layout labels, `bddl_success`, `cf_success` and the side-effect measurement go to `*.eval.jsonl` only; `persist.guard_record` rejects them in agent rows (Task 4 adds the keys and a test).
2. **Seeds 0–49 of the three libero_object suites are evaluation-only.** Development, timing and smoke use the pilot's libero_90 scenes and jittered libero_object states under a `dev` tag whose outputs are never reported.
3. **No change to the agent's decision rule or memory code.** The shell produces states and reads outcomes; `AgentStep` and the memory are used as they are.
4. **Pinned files**: only the one edit the user decided (Task 1: `SceneConfig.suite`, `Scene` reads it), committed as `[B][bench]` with "on A's files by the user's decision of 2026-10-11". Everything else is new files.
5. **One commit per task, tests first, the fast suite green at every commit** (`pilot/run.sh pytest tests -q`, exit code checked via `PIPESTATUS`).
6. **No GPU** until Task 3's measurement and Task 6's smoke, each announced to the user before it runs. Everything through `pilot/run.sh`; one Molmo client at a time; nothing written into ASPIRE.
7. **Pre-declaration** (spec §7) is frozen before the first locked seed runs; the predictions' numbers come from the user and A, not from B.

## Review focus (for A on return)

1. Task 1: does `config.suite` change anything for SCENE1 / SCENE2 (default `libero_90`)? The scene tests and the layout tests must pass unchanged.
2. Task 2: is the instruction lexicon exactly the ten LIBERO names, and does every `_task` instruction resolve to an object present in its scene?
3. Task 4: are the new truth keys rejected in agent rows and accepted in eval rows?
4. Task 5: does the driver reuse `AgentStep` without any behavioural flag the pre-registered chain does not have?

## Tasks

- **Task 1 — SceneConfig.suite (pinned edit).** `scenecfg.SceneConfig` gains `suite: str = "libero_90"`; `scene.Scene.__init__` builds the suite from `config.suite` (the module constants `TASK_SUITE`, `TASK_ID` stay for external readers). Tests: `test_scenecfg.py` asserts the default and a custom suite value; the existing scene tests pass. Commit `[B][bench] Task 1 … (on A's files by the user's decision of 2026-10-11)`.
- **Task 2 — Catalogue, lexicon, config factory.** New `pilot/cap_pilot/bench/{__init__,libero_pro}.py`: `LEXICON` (ten names → body names → SAM3 prompts), `parse_instruction`, `Catalogue.load(suites)` over the BDDL files (objects, language, goal, init path, task index in the suite), `scene_config_for(task)` (movable, fixtures, prompts, box_like, no parking, specs JSON; raises `MissingSpecs` when the JSON lacks an object). Tests `test_bench_libero.py`: 30 files parse; targets in their object lists; `_task` targets differ from base; `_swap` object sets equal base; factory shapes; MissingSpecs raised when the JSON is absent; specs-present test skipped until Task 3.
- **Task 3 — Object specs (GPU, after the user's go).** `measure_specs.py` gains `--suite`/`--task` (or a bench wrapper) and writes `pilot/cap_pilot/specs_libero_object.json` for the ten objects and the basket from a libero_object scene. The skipped test of Task 2 now runs.
- **Task 4 — Layout from an initial state; truth keys.** `layout_from_state(scene, task, seed, init_index)`; `Scene` helper to apply `init_states[i]` (new method on a bench subclass, not on `Scene`); `guard_record` keys `bddl_success`, `cf_success`, `band`, `clearance` (check which are already forbidden). Tests: PILOT_SLOW layout test (base vs swap regions; 50 distinct target poses); guard test.
- **Task 5 — Driver.** `pilot/scripts/run_bench_libero.py` (arguments and records as spec §5.1), reusing `run_agent.py`'s episode flow; `meta.json` with pinned hashes, catalogue hash, init-file hashes, protocol, seeds, store hash; `plan_truth` extended by the two success columns. Test: a dry-run constructing jobs for L and F without the simulator.
- **Task 6 — Smoke (GPU, after the user's go).** One task, two `dev` states, `full-noask`; both success columns present; episode timing recorded in the ledger (feeds spec §9 and the frozen-arm decision).
- **Task 7 — Analysis script and pre-declaration page.** `analyze_bench_libero.py` (Tables B1 / B2, intervals as spec §3); `docs/capability-bench-libero-predeclaration.md` with spec §7 items and the predictions' placeholders for the user and A; freeze (sha1) before the first locked seed.

## File structure

- Modify (A's files, by the user's decision): `pilot/cap_pilot/scenecfg.py`, `pilot/cap_pilot/scene.py` (Task 1 only); `pilot/cap_pilot/agent/persist.py` only if the truth keys are not already covered (Task 4; if so, as a second `[B][bench]` edit announced in the ledger).
- Create: `pilot/cap_pilot/bench/__init__.py`, `pilot/cap_pilot/bench/libero_pro.py`, `pilot/cap_pilot/specs_libero_object.json` (Task 3), `pilot/scripts/run_bench_libero.py`, `pilot/scripts/analyze_bench_libero.py`, `pilot/tests/test_bench_libero.py`, `docs/capability-bench-libero-predeclaration.md`, `.superpowers/sdd/2026-10-11-bench-libero/progress.md`.
