# SDD ledger — plan: docs/superpowers/plans/2026-10-09-agent-v12-commit1.md
# Ledger: agent v1.2 commit 1 (zero-behaviour seam refactor + gate G-0)
Plan: docs/superpowers/plans/2026-10-09-agent-v12-commit1.md. Spec: docs/superpowers/specs/2026-10-08-memory-system-v12-design.md §5.1.
Execution method: Native (user, 2026-10-09 evening: "Native way, please"), skill superpowers:executing-plans, Agent A in the shared checkout on `main`.
Baseline (v1.1 tree, module version 37a2cc7b249f): fast suite 339 passed, 52 skipped. Baseline on the tree at 77de4d9 (B's kitchen tests added): see the first row below.

Setup rulings (2026-10-09 ~19:05 CDT):
- Ruling: workspace/ledger directory is `.superpowers/sdd/2026-10-09-agent-v12-commit1/` (the skill's `sdd-workspace` path), not the plan's `.superpowers/sdd/2026-10-09-agent-v12-c1/` — one directory per plan, and `task-done` appends here; the gate scripts of Task 10 go here too — cost if wrong: path references in the gate report / PROJECT.md, one rename.
- Ruling: no feature branch, no worktree for implementation; commits go on `main` in the shared checkout (plan Global Constraints "Shared working tree", reviewed by the user; standing project rule: no branch switching while B works in the same tree). The gate recording alone uses a detached worktree at RECORD_SHA as the plan prescribes — cost if wrong: none beyond the usual (every task commit is tested before it lands).
- Ruling: `.superpowers/sdd/.gitignore` ignores everything; project practice (v1 ledger, B's drawer ledger) is to force-add ledgers. This ledger is committed with `git add -f` alongside task commits and is NOT deleted at the end (Global Constraints: "the project's SDD practice"); only briefs and test logs stay untracked — cost if wrong: a few KB in git.
- Ruling: Task 1 Step 1 (create the ledger at the `-c1` path with the table header) is satisfied by this file; the table below carries the per-task rows the plan asked for.
- No todo tool in this harness: the task rows below are the live view.

Pre-flight (shared interfaces between tasks):
| producer → consumer | what | finding |
|---|---|---|
| T3 → T7 | `RunRecord.to_dict()`, `AgentStep.run_records` | names match |
| T4 → T6, T8, T9 | `registry.DEFAULT.kind_of_entry / event_of / routines_of_kind` | names match |
| T5 → T6 | `core_version / executor_version / perception_version`, `FAMILY`, `PRIVILEGES`; T6 adds `agent/stamps.py` to `PINNED_CORE` | consistent; check at T6 |
| T2 → T6 | `a.tool_tag` (driver flag `--tool-tag`) | consistent |
| T1, T2 → T10 | CLI `compare_equiv.py` flags; driver flags `--perception-cache --cache-mode --tool-tag`; `RECORD_SHA` from this ledger | consistent |
| T7 → T8 | episode row `memory` = `{learn}` extended to `{learn, off, freeze}` | consistent |
| T7 → T9 | T7 says T9 reads `runs` from episodes; T9's Consumes lists only steps/steps.eval/priors | no conflict: T9 does not read episodes; nothing to change |
| T6, T7 → persist.py | `save_stamps/load_stamps` and `append_episode` both edit `Store` | disjoint methods |
Pre-flight: no conflicts found.

| when (CDT) | task | what | tests | commit |
|---|---|---|---|---|
| 19:03 | setup | baseline fast suite on 77de4d9 (B's 4 kitchen tests included) | `pilot/run.sh pytest tests -q` → 343 passed, 52 skipped (log: baseline-tests.log) | — |
| 19:05 | task 1 | `cap_pilot/equiv.py`, `scripts/compare_equiv.py`, `tests/test_equiv.py`; RED: ImportError (equiv missing) → GREEN 9 passed; real pairs: agent11_scene2_B2 vs B2rep IDENTICAL, agent11_scene1_B2 vs B2rep IDENTICAL, agent_scene2_B0 vs agent11_scene2_B0 --cross-version IDENTICAL (B-0016 ① ② confirmed) | `pilot/run.sh pytest tests -q` → 352 passed, 52 skipped (= 343 baseline + 9) | (below) |
Task 1: complete (commits 77de4d9..3e2dcb1, tests: pilot/run.sh pytest tests -q -p no:cacheprovider → 352 passed, 52 skipped, 5 warnings in 45.94s)
| 19:08 | task 2 | `cap_pilot/replay.py`, transport hooks in `perception.Sam3Client`, `grounding.MolmoClient`, `agent/marked.ask` (+`chat_payload`), driver flags `--perception-cache/--cache-mode/--tool-tag` (off by default), `tests/test_replay.py`; RED: ImportError (replay missing) → GREEN targeted 47 passed, 4 skipped | `pilot/run.sh pytest tests -q` → 359 passed, 52 skipped (= 352 + 7) | RECORD_SHA below |
RECORD_SHA = f139c9edc143d565ebed2404b34a4c6e32dbd9ea (task 2 commit; the gate's recording runs are made from a worktree at this commit)
Task 2: complete (commits 3e2dcb1..f139c9e, tests: pilot/run.sh pytest tests -q -p no:cacheprovider → 359 passed, 52 skipped, 5 warnings in 46.34s)
Task 3: Ruling: the plan's `evidence_from_run` read `gap_final`/`held_after_lift` only from a `grasp_exec` phase, so records without that stage (the loop tests' `_Rec` fakes, plan cases kw4/kw5) lost them (3 + 2 tests failed) — `run_record_from_call` now copies both contact readings into `self_report` (the plan already did so for `held_after_lift`) and `evidence_from_run` falls back to the self-report when there is no grasp phase; real CallRecords always carry a grasp_exec StageLog beside a contact log (primitive.py:488-493), so their path is unchanged — cost if wrong: none on real data (same values on both paths).
| 19:13 | task 3 | `agent/records.py` (PhaseRecord, RunRecord, run_record_from_call, evidence_from_run), `routines.physical_evidence` derived from the record, `loop.run_records` per attempt, `tests/test_agent_records.py`; RED: ImportError (records missing) → after the ruling above GREEN targeted 41 passed | `pilot/run.sh pytest tests -q` → 368 passed, 52 skipped | (this commit) |
Task 3: complete (commits f139c9e..80bbfc9, tests: pilot/run.sh pytest tests -q -p no:cacheprovider → 368 passed, 52 skipped, 5 warnings in 46.65s)
| 19:16 | task 4 | `agent/registry.py` (SkillSpec, SKILLS, Registry, DEFAULT), loop.py dispatches the 9 skills through `self.skills.call` (13 sites; `AgentStep(..., registry=None)`), `tests/test_agent_registry.py` (the step test rebuilt on test_loop_confirmed_target_acts_and_updates's setup, as the brief allows: the brief's object name was not in the fakes' prompts); RED: ImportError (registry missing) → GREEN targeted 42 passed, 1 skipped | `pilot/run.sh pytest tests -q` → 373 passed, 52 skipped | (this commit) |
Task 4: complete (commits 80bbfc9..1ff450f, tests: pilot/run.sh pytest tests -q -p no:cacheprovider → 373 passed, 52 skipped, 5 warnings in 45.08s)
| 19:18 | task 5 | run_agent.py: PINNED split into PINNED_CORE / PINNED_EXECUTOR / PINNED_PERCEPTION (+ADAPTER, FAMILY, PRIVILEGES), group versions and pinned lists in meta.json; `tests/test_run_agent_pinned.py`; RED: KeyError PINNED_CORE → GREEN targeted 18 passed | `pilot/run.sh pytest tests -q` → 374 passed, 52 skipped | (this commit) |
Task 5: complete (commits 1ff450f..9ddaebb, tests: pilot/run.sh pytest tests -q -p no:cacheprovider → 374 passed, 52 skipped, 5 warnings in 44.83s)
Task 6: Ruling: `guard_record` rejects dict keys containing true/truth/err, and the sidecar's `entries` map is keyed by capability entry keys that carry condition bins such as `all_visible=True` (capability.json stores the same strings as `key` values, never as dict keys) — `Store.save_stamps` guards the record without the `entries` map and guards every entry's value dict instead; the interface (`entries_meta: dict` keyed by entry) stays as the plan defines it — cost if wrong: a truth-named token inside an entry key would pass unguarded, but keys are built only from routine names and condition bins.
| 19:21 | task 6 | `agent/stamps.py` (current_stamps, entry_stamps, read_rule, read_rule_report), `Store.save_stamps/load_stamps`, driver: stamps.py pinned in CORE, `meta.stamps`, `meta.stamps_read_rule`, sidecar saved with the table; `tests/test_agent_stamps.py`; RED: ImportError (stamps missing) → guard ruling above → GREEN targeted 14 passed | `pilot/run.sh pytest tests -q` → 378 passed, 52 skipped | (this commit) |
Task 6: complete (commits 9ddaebb..2f94128, tests: pilot/run.sh pytest tests -q -p no:cacheprovider → 378 passed, 52 skipped, 5 warnings in 45.20s)
| 19:25 | task 7 | decide.py `trace=` on both policies (`_traced`), `Store.append_episode` → `store/episodes.jsonl`, loop.py: home belief snapshot, decision trace per action, episode row after the step record; `tests/test_agent_episodes.py` (the step helper rebuilt on test_agent_loop's contested-target setup with real object names, the brief's tmp dir created, name_class of the confusable fake = confusable_unbound); RED: TypeError trace kwarg → GREEN targeted 35 passed; steps.jsonl byte-identical with and without the store | `pilot/run.sh pytest tests -q` → 380 passed, 52 skipped | (this commit) |
