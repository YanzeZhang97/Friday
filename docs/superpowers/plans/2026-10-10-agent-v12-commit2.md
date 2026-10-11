# Plan: agent v1.2 commit 2 — behaviour (spec §5.2), executed by Agent B

**Status 2026-10-10 19:24 CDT: Tasks 1–8 done** (ledger `.superpowers/sdd/2026-10-10-agent-v12-commit2/progress.md`; hand-off notes there and in B-0044). The fast suite: 427 passed / 53 skipped at the last task; the smoke on scene 2 ran both configurations end to end.

Written 2026-10-10 15:40 CDT by Agent B on the user's decision of the same afternoon ("有没有什么需要我做的决定，没有的话你就做一下这第二步"; recorded in `docs/agents/agent-b.md` B-0043). Spec: `docs/superpowers/specs/2026-10-08-memory-system-v12-design.md` §2 (consolidation), §3 (decision rule, D15), §4 (lifecycle), §5.2 (the six items). Pre-registration draft: `docs/capability-agent-v12-predeclaration.md` (arms Full, Full-forced, Frozen-all, Commission-once, ¬T, ¬E, A0; Uniform-rule deferred by D23). Baseline: Agent A's commit 1 (tasks 1–9, gate G-0 passed; fast suite 402 passed). Ledger: `.superpowers/sdd/2026-10-10-agent-v12-commit2/progress.md`.

## Global constraints

1. **Truth never enters agent-visible records or the memory.** New fields pass `persist.guard_record`; the memory module reads `RunRecord`s, `Verdict`s and the agent's own answers only; evaluation truth stays in `*.eval.jsonl`.
2. **Label-free updates** (spec §2.6): every entry update has two witnesses (executor phase signal + verifier or monitor); ambiguous verdicts update no counts.
3. **The switches of commit 1 keep their meaning**: `--memory-off K` (K ∈ B, T, E) reads the kind's declared priors and writes nothing of that kind; `--memory-freeze` writes nothing; `--store-init` loads a store; every new entry is declared in `registry.py` with its kind so the switches reach it.
4. **Defaults reproduce the pre-registered Full arm**; `--plan-choice forced --recovery off` reproduces v1.1's branch structure (three forced plans) for the continuity run. No equivalence gate: commit 2 changes behaviour by design; the continuity run's paired comparison with v1.1 B2 is the check (pre-registration).
5. **No λ in the decision** (D15): success first, fewer questions, less time; λ only re-scores logged runs offline.
6. **One commit per task**, tests first, the fast suite green at every commit (`pilot/run.sh pytest tests -q`); commit messages start `[B][commit2]` and say "on A's files by the user's decision of 2026-10-10"; every design decision beyond the spec is a dated note in B-0043's thread (A syncs PROJECT.md on return).
7. **No GPU** until Task 8's smoke (SAM3 + Molmo, 1–2 states, announced to the user before it runs).
8. Numbers fixed here (defaults where the spec says [to fix], B-0043 (3)): ε = 0.02, ε_q = 0.05, n_min = 5 (D20); N0 = 10 unchanged (audit v2 item E: no single mechanism; the new keys fix the pooling); ActRaised bar 0.9; n_solid 20, n_re 10, N_idle 200; exemplar match threshold 0.85 cosine with margin 0.10 over the next candidate; the clear-blocker handler places in the fixed P region (D22).

## Review focus (for A on return)

1. Does `choose_next` / `choose_plan` apply the lexicographic rule exactly (ties by ε, then expected questions with the ε_q / n_min clause, then time) and nothing else?
2. Is every new entry (`Act.<phase>`, `Handler.*`, `YesNoCheck.no_given_right`, `YesNoCheck.yes_given_wrong`, `ExemplarMatch.right`, phase costs) declared in the registry with the right kind, so `--memory-off` and the stamps reach it?
3. Do the learned verdict weights default to the declared values (WEIGHTS) and stay there under `--memory-off T`?
4. Does `--plan-choice forced --recovery off` produce the three plan branches, the same per-plan rows and the same `calls.eval.jsonl` layout as v1.1?
5. Are exemplars evidence (an entry, a weight) and distinctness exclusions hard, as §2.4 says?

## File structure

- Modify (A's files, by the user's decision): `pilot/cap_pilot/agent/{decide,capability,verify,loop,routines,knowledge,registry,records,persist,stamps}.py`, `pilot/cap_pilot/agent/priors_v1.json` (new routines appended; existing rows untouched), `pilot/scripts/run_agent.py`, `pilot/scripts/analyze_memory.py`.
- Create: `pilot/cap_pilot/agent/plan_choice.py` (plan scoring), `pilot/cap_pilot/agent/exemplar.py` (features, store, match), `pilot/tests/test_agent_plan_choice.py`, `pilot/tests/test_agent_exemplar.py`, `pilot/tests/test_agent_handlers.py`; extend `pilot/tests/test_agent_{decide,verify,routines,loop,registry,stamps,capability}.py`, `test_run_agent_pinned.py`.
- PINNED_CORE gains `agent/plan_choice.py`, `agent/exemplar.py` (appended at the end of the group; the store version changes, as commit 2 must).

---

### Task 1: Phase-keyed body entries, phase costs, and the stamps read rule at load

**Files:** `agent/capability.py`, `agent/registry.py`, `agent/priors_v1.json`, `agent/stamps.py`, `agent/persist.py`, `agent/loop.py`; tests `test_agent_capability.py`, `test_agent_registry.py`, `test_agent_stamps.py`.

**Interfaces.**
- `CapabilityTable.cost(routine, cond=None)`: the learned running mean of measured seconds when a cost entry exists (`cost:<Routine>|<phase>` entries with `n`, `mean`), else the declared `costs_s`. `CapabilityTable.observe_cost(routine, phase, seconds)` updates the mean (B-kind; off under `--memory-off B`, frozen under `--memory-freeze`).
- Body entries per phase (spec §2.2): `Act.engage`, `Act.actuate`, `Act.release`, `Act.post` with condition keys `conclusion ∈ {ok, blocked1, blocked2+, infeasible}`, `shape_bin`; `Act.success` stays as the plan-level entry for the continuity numbers (keyed as v1.1). Priors: `Act.<phase>` rows appended to `priors_v1.json` at the declared level 0.88 for engage / release, 0.97 for actuate, 1.0 for post (post = verified; declared, not measured) with `source` strings saying so.
- `stamps.apply_read_rule(table, sidecar, current)`: entries whose rule is `ignore` are dropped from the loaded table; `weak_prior` entries keep their mean with `n` truncated to 2 (α, β rescaled); `use` entries unchanged; returns counts. Called in `run_agent.py` after `load_table` (commit 1 only reported the rule).

**Steps.**
1. Tests: `test_agent_capability.py::test_phase_cost_runs_a_mean_and_falls_back_to_declared`, `::test_phase_entries_have_priors`; `test_agent_stamps.py::test_apply_read_rule_ignores_and_weakens`; `test_agent_registry.py::test_phase_entries_declared_as_body`.
2. Implement; run the fast suite.
3. Ledger row; commit `[B][commit2] Task 1: phase-keyed body entries, learned phase costs, stamps read rule applied at load`.

**Done when** the four tests pass and the suite is green.

### Task 2: The decision rule (D15) for actions and for the plan

**Files:** `agent/decide.py`, new `agent/plan_choice.py`, `agent/loop.py` (call sites), tests `test_agent_decide.py`, `test_agent_plan_choice.py`.

**Interfaces.**
- `decide.choose_next(...)` keeps its signature; the score becomes a tuple `(p_success, −expected_questions, −expected_time)` compared lexicographically with the ε rules: `p_success` of an option = P(the step ends placed on the named object) = p_identity_after × P(Act.success | key), where p_identity_after is `p_r` for a check that resolves (`resolves × right`), 1.0 for a question, `p0` for acting now; two options tie when |Δp| ≤ ε = 0.02; among ties the fewer expected questions win (a question counts 1; a check counts as fewer questions than a question when its learned `resolves` probability ≥ ε_q with n ≥ n_min, else they tie); then the smaller expected time (learned costs). `Action.score` carries the tuple; `Action.reason` names the deciding level. Asking is offered only when the status is contested or unverified **and** no solid binding or exemplar resolves the name **and** the question budget remains (spec §3); otherwise the agent acts and verifies by the outcome (`ActRaised` bar 0.9, reachable by a non-human source at its learned reliability).
- `plan_choice.choose_plan(belief, table, plans, knowledge, budget) -> (plan, candidates)`: per plan the predicted success = Π over its calls of p_identity(status of that object) × P(Act.success | its key), the expected questions = Σ over its calls of 1[status ∉ {confirmed} and no binding / exemplar resolves and ask allowed], the expected time = Σ costs of the calls' phases (+ the relocations); the same lexicographic rule; `candidates` carries every plan's three numbers for `episodes.jsonl`.
- `loop.AgentStep.run` passes the knowledge's resolution flag into the options; the driver (Task 7) calls `choose_plan` once per state when `--plan-choice agent`.

**Steps.** 1. Tests: adapt the four existing `choose_next` tests to the new rule (what they assert changes where the rule does: a confirmed target acts; a contested target with a cheap resolving check prefers the check over the question only when the check's resolve probability is solid, else the question wins on success); add `test_plan_choice_prefers_higher_success_then_fewer_questions_then_time`. 2. Implement. 3. Suite; ledger; commit.

### Task 3: Tool events that learn; verdict weights as learned reliabilities

**Files:** `agent/verify.py`, `agent/loop.py`, `agent/routines.py` (ask_user returns whether the answer matched the top candidate), `agent/registry.py`, `agent/priors_v1.json`; tests `test_agent_verify.py`, `test_agent_loop.py`.

**Interfaces.**
- `GroundHome.right[condition]` updated: a "which" answer equal to the top candidate → success, a correcting answer → failure (spec §2.3); a non-ambiguous verdict after an act updates it with the identity weight as before.
- `YesNoCheck.no_given_right`, `YesNoCheck.yes_given_wrong` (T) updated from (answer, final verdict) pairs when the verdict is non-ambiguous; priors from `priors_v1.json` (`YesNoCheck.detect` rows reinterpreted: no_given_right prior 0.2 / yes_given_wrong prior 0.5, declared).
- `verify.Reliabilities(table)`: `weight(kind, direction)` = the learned reliability of a source and direction (Beta mean) with the declared `WEIGHTS` as priors (N0 = 10); `verdict_from(evidence, postcondition, rel=None)` uses them (None → the declared constants, so every existing test keeps passing). `AskUser.right` stays declared 1.0 and is reported "not updated".

**Steps.** Tests first (`test_which_answer_updates_ground_home`, `test_yesno_entries_learn_from_verdict_pairs`, `test_learned_weights_default_to_declared`); implement; suite; ledger; commit.

### Task 4: The planning state corrects every object; logs of the planner's collision set and transport outcome

**Files:** `agent/routines.py` (`plan_state`, `act`), `agent/loop.py`; tests `test_agent_routines.py`.

**Interfaces.** `plan_state` applies the amodal corrector to every object whose leader has a home-only cloud (`shape_and_correction`, the leader's camera), not only the target (spec §5.2 item 3; the +9.6 mm neighbour bias); `info["corrections"]` lists per object the raw and corrected xy and the k used; `act` records `planner_collisions` (the names the hypotheses' rollouts collided with, from the planner's pairs) and `transport_ok` from the executor's record into `info`; the episode row (Task 7) carries them.

**Steps.** Test with the fakes: a corrector stub that shifts x by +0.01 for every call → both the target's and the neighbour's planning pose move; `--memory-off T` leaves them (the corrector is T with a B stamp, frozen under T off). Implement; suite; ledger; commit.

### Task 5: Recovery handlers as skills with their own entries; `--recovery off`

**Files:** `agent/routines.py` (`reperceive_then_grasp`, `clear_nearest_blocker`), `agent/registry.py`, `agent/loop.py`, `agent/priors_v1.json`; tests `test_agent_handlers.py`, `test_agent_loop.py`.

**Interfaces.**
- Failure signature σ = (skill, phase class, planner conclusion, physical signal) → handler: `no_hold` (engage failed, gap below 4 mm) → `reperceive_then_grasp` (today's `_reperceive` + one more act, as a named skill); `blocked` (the hypotheses' rollouts block) → `clear_nearest_blocker` (relocate the nearest blocking neighbour to the fixed P region, D22, then act once more). Each handler has a B entry `Handler.<name>.success[σ bins]` updated from its own phase outcomes (label-free); when two handlers apply, the one with the higher learned success is tried first (ties: the declared order).
- `StepConfig.recovery: bool` (default True); `--recovery off` disables both handlers (arm A0); the v1.1 retry paths (`grasp_retries`) stay under `--plan-choice forced --recovery off` for the continuity run.

**Steps.** Tests with the fakes (a blocked act dispatches `clear_nearest_blocker` exactly once and books its entry; `recovery=False` books nothing and stops as v1.1); implement; suite; ledger; commit.

### Task 6: Exemplars in E (features, match as evidence, retirement)

**Files:** new `agent/exemplar.py`; `agent/knowledge.py` (exemplar store per name), `agent/routines.py` (capture in `ask_user` / `clarify_pair`, match in `ground_home`), `agent/registry.py` (`ExemplarMatch.right`, T), `agent/priors_v1.json` (prior 0.8, declared), `agent/loop.py`; tests `test_agent_exemplar.py`, `test_agent_routines.py`.

**Interfaces.**
- `exemplar.features(rgb, mask) -> np.ndarray`: HSV histogram (8 × 8 × 4) over the mask, L1-normalised, concatenated with the mask's bounding-box aspect; `exemplar.match(feat, exemplars) -> (best_name, similarity, margin)` by cosine; tool stamp `exemplar_v1` (no server, CPU).
- `Knowledge.exemplars[name] = [{features, created, question_record, wrong_matches, retired}]`; capture after a "which" answer (the confirmed candidate's crop in the asked image); a match with similarity ≥ 0.85 and margin ≥ 0.10 is evidence `Evidence("exemplar", {...})` with weight = the learned `ExemplarMatch.right`; a name with a solid exemplar (n_solid uses) and a single matching candidate reaches `confirmed` without a question; two wrong matches (the matched candidate later judged wrong) retire the exemplar. `--memory-off E` neither matches nor stores.

**Steps.** Tests: synthetic masks with distinct colours match the right exemplar and reject the wrong; retirement after two wrong matches; off(E) stores nothing. Implement; suite; ledger; commit.

### Task 7: Driver flags, episode fields, STAGE_CLASS, PINNED, λ appendix

**Files:** `scripts/run_agent.py`, `agent/loop.py`, `agent/records.py`, `scripts/analyze_memory.py`; tests `test_run_agent_pinned.py`, `test_agent_episodes.py`, `test_memory_stats.py`.

**Interfaces.** `--plan-choice {agent,forced}` (default agent: one branch per state chosen by `plan_choice.choose_plan`, the candidates logged; forced: the three branches as v1.1), `--recovery {on,off}`, `--exemplars {on,off}` (default on; off under `--memory-off E` as well); `meta.json` gains `plan_choice`, `recovery`, `exemplars`, `decision_rule: "D15 lexicographic (eps 0.02, eps_q 0.05, n_min 5)"`; `episodes.jsonl` rows gain `plan_candidates` (per plan: p, expected questions, expected time, chosen), `planner.collisions`, `runs[].transport_ok`, `planning_poses`; `records.STAGE_CLASS` gains the drawer stage names (`open_plan`/`close_plan`/`approach` → pre, `engage` → engage, `actuate` → actuate, `release` → release, `return` → post; B-0037 (4)); PINNED_CORE appends `agent/plan_choice.py`, `agent/exemplar.py`; `analyze_memory.py` adds the λ re-scoring appendix (success − λ·time per state at λ ∈ {60, 150, 300, 1000} s, paired between arms when two run directories are given).

**Steps.** Tests (pinned list contains the new files; an episode row with the new fields passes the guard and has the keys); implement; suite; ledger; commit.

### Task 8: Smoke on the real scene and the hand-off

**Files:** ledger; `docs/agents/agent-b.md` (B-0044); the pre-registration page is **not** edited (A's file; a note in B-0044 lists what it needs to record: the new module hashes, the flags per arm, the read-rule counts).

**Steps.** 1. Announce the GPU use to the user (SAM3 on GPU 1, Molmo on GPU 0, 2 states, ≈ 5 min). 2. `run_agent.py --arm B2 --limit 2 --plan-choice agent` and `--plan-choice forced --recovery off` on scene 2 into scratch directories; check: the episodes carry the new fields, the store saves, the guard passes, the forced run writes three plan rows per state. 3. Ledger; B-0044 (完成任务 + hand-off list for A: files changed, tests, open decisions); commit.

## Effort, order and coordination

Order 1 → 2 → 3 → 4 → 5 → 6 → 7 → 8; estimate 3–4 working days of B's time (Tasks 2, 5, 6 are the large ones). The drawer package's perception-memory arms (Amendment 8) finish in the background and are written up between tasks. Agent A reads B-0036 … B-0044 on return and syncs PROJECT.md; objections to any default of B-0043 (3) become dated amendments, not rewrites of committed tasks.
