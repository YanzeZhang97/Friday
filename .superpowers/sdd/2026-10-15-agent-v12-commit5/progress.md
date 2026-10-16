# Ledger: agent v1.2 commit 5 (Agent A, 2026-10-15; the user's decision of 2026-10-15 ≈ 18:30 CDT on A's re-run report: "跑吧" = the handler path, R-5, as commit 5 with a new arm, over the kitchen-first alternative A recommended)

Source: `docs/capability-agent-v12-review-A.md` R-5 (an observation, no fix proposed there) and the re-run read-out of 2026-10-15 (results document §10:
Full2 − A0-2 = −0.045 / −0.063 on k = 0; the handlers a net loss after commit 4). Spec authority: `docs/superpowers/specs/2026-10-08-memory-system-v12-design.md`
§2.2 ("Recovery handlers are named skills with their own B entries keyed by the failure signature σ … Which handler is tried first after σ is learned from the
handlers' entries (label-free: the handler's own phase outcomes)") and §3 (D15). Bounded change to an existing flow (the `blocked` branch of `loop.py`);
no plan document, this ledger carries the design. Worktree `../Friday-c5` (branch `a/commit5` from `main` at 4fbd4db). Protocol as commit 4: tests
first (watched to fail), `[A][commit5]` prefix, fast suite green, no GPU until the chain; new arm name Full3, nothing re-run in place.

## Diagnosis (read-only, `scratchpad/c5/diag_handlers.py`, `diag2.py`; rows of Full2 / A0-2 / Full / A0)

- Paired on k = 0, Full2 vs A0-2: scene 1 (112 states) the success differs in 12 states — 9 of them in states where a handler ran in Full2 (7 lost, 2 won),
  2 with different plans, 1 without a handler; scene 2 (48) differs in 3 — 1 after a handler, 2 without one. In every handler loss A0-2's own act was
  blocked and succeeded after the v1.1 remedy (the blocked neighbours' marked check, then the leaders-only retry), while Full2 relocated the nearest
  blocker to P first and the target's grasp then failed (grasp_plan 3, grasp_exec 2, lift 2 of the 7).
- Blocked steps by remedy — scene 1: relocation (Full2) 54 steps, 17 success / 31 failure / 7 ambiguous (0.31; failures after the relocation: grasp_plan 11,
  transport_exec 8, lift 6, grasp_exec 4, transport_plan 1); the check-then-retry (A0-2) 21 steps, 12 / 6 / 3 (0.57). Scene 2: relocation 12 steps,
  8 / 2 / 2 (0.67); check-then-retry 5 steps, 5 / 0 / 0 (1.00). The chain: Full relocation 75 steps 22 / 45 / 9 (0.29, grasp_plan 42); A0 check 24 steps
  7 / 14 / 2 (0.29 — before commit 4 the infeasible grasps sat in this path too).
- Mechanism: `blocked` (R-26) is an identity signal — an alternative of a contested neighbour would take another grasp or none — not a physical block; the
  loop treated it as physical (relocate first, unconditionally, `handler is None` the only guard), skipping the cheap identity remedy. The relocation is a
  second pick-and-place (median 16 s) that itself fails and disturbs the scene.
- `reperceive_then_grasp` after `no_hold`: Full2 scene 1 0 of 12 steps succeeded (7 abstained), A0-2's plain refutation 0 of 3; no paired loss attributable;
  the human-witness drop of R-5 needs candidate identity across re-grounding (new candidate ids): not changed here.

## Design (bounded)

1. `decide.choose_remedy(table, target, sigma, n_blocked)`: the two remedies of `blocked` — `verify_then_retry` (the blocked neighbours' marked check, then
   the leaders-only retry: v1.1's path, now a named skill with its own entry) and `clear_nearest_blocker` — ranked by `rank` (spec §3: success within EPS,
   then expected questions (0 for both), then expected time, then the declared order). Success = `table.predict("Handler.<name>.success", σ)["p"]`
   (prior 0.5 each, declared uninformative as commit 2 declared the handlers'); time = `n_blocked × cost("VerifyMarked")` for the check,
   `cost("Handler")` for the relocation (declared 16 s = the chain's measured relocation median; the running mean of the measured relocation seconds
   after the first, `observe_cost("Handler", …)`). At the prior the check runs first; the relocation runs where the memory has seen the check fail at σ
   (p < 0.48 after two failures from the prior) and is itself learned. Recovery off: no choice, the v1.1 path exactly (A0-2 stays the reference).
2. `loop.py` blocked branch: the choice recorded agent-visibly (`actions[i].handler_choice`: σ, candidates with p / n / known / t_exp, chosen; the
   episode row's `remedies`); the chosen remedy pending as `handler` so its entry learns from the next executed act (as the relocation's does now);
   the relocation's seconds observed as `cost:Handler`. The neighbours' check dispatched through the registry (`verify_then_retry` in routines.py).
3. Registry: `SkillSpec("verify_then_retry", "act", "B", ("Handler.verify_then_retry.success",), …, "Handler")`; priors row `Handler.verify_then_retry.success {} 0.5`;
   `costs_s.Handler` 0.0 → 16.0; spec §2.2 dated addition; registry test's skill tuple and the commit-2 handler test's expectation (the relocation at the
   prior) changed; the recovery-off test unchanged.

Rulings (decisions beyond the review's letter):
- Ruling 1: the cheap remedy becomes a handler with an entry so the choice is the spec's own sentence ("which handler first is learned") and not a
  hard-wired order. Cost if wrong: in a family where blocks are physical (kitchen), the memory must first see the check fail twice at σ before relocating.
- Ruling 2: `reperceive_then_grasp` (after `no_hold` / a lost hold) stays unconditional — no paired loss in the rows, and the human-witness fix needs
  candidate identity across re-grounding (kitchen spec). Cost if wrong: the 7 abstentions after re-perception in scene 1 stay.
- Ruling 3: the recovery-off path keeps its behaviour (the check dispatched through the registry, same calls in the same order; the commit-2 recovery-off
  test unchanged and green) and A0-2 is not re-run. Cost if wrong: Full3 − A0-2 compares two module versions; the stamps (tool, body) are unchanged.
- Ruling 4: the relocation's prior time is a declared measurement of the chain (16 s), as the other charges of `priors_v1.json` are; it is measured after
  the first relocation. Cost if wrong: only the tie-break at the prior (both remedies at 0.5) depends on it, and any value above 2.4 s gives the same pick.

| when (CDT) | task | what | tests | commit |
|---|---|---|---|---|
| 2026-10-15 18:33 | 0 | worktree `../Friday-c5` at 4fbd4db; ledger; diagnosis scripts in the scratchpad (copied here at the end) | — | — |
| 2026-10-15 18:50 | 1–3 | `tests/test_agent_commit5.py` written (6 tests); RED watched: 5 failed for the expected reasons (no `choose_remedy`; no prior row for `Handler.verify_then_retry.success`; the relocation ran at the prior; no registered skill `verify_then_retry`), the recovery-off guard passed as it should (the unchanged path). Old expectations changed: `test_agent_registry.py` skill tuple (+ `verify_then_retry`); `test_agent_handlers.py::test_blocked_act_runs_the_handler_then_acts_and_books_its_entry` pre-loads three failures of the check at the signature (the relocation then runs). GREEN: `decide.choose_remedy` + `REMEDIES`; `routines.verify_then_retry`; registry spec; priors row (0.5) + `costs_s.Handler` 16.0 + note; `loop.py` blocked branch (choice recorded as `actions[i].handler_choice`, the chosen remedy pending as `handler`, `cost:Handler` observed, the neighbours' check dispatched through the registry) and the episode row's `remedies`; spec §2.2 dated addition. Targeted 15 / 15; fast suite in the worktree **480 passed / 54 skipped** (`scratchpad/c5/suite_c5.log`). Module version **727ba304e914** (core 027d64253e12; executor group 8a30bdc7af8d — see the next row; perception 5508f0f5a973 unchanged) | 15 / 15; 480 / 54 | (this) |
| 2026-10-15 18:43 | A-2 | Pre-declaration Amendment A-2 appended to the page (arm Full3 k = 3, scene 2 then scene 1; analysis `compare_rerun3.py` dry-run on the existing arms: predictions pending, no crash; predictions Q1–Q6; page sha1 after the amendment **46aa04d23e8f0a1b7c32f3d35f5f32c8f2ad3d77**); `run_rerun3.sh` written before any state ran. Executor-group version note: `agent/routines.py` is pinned in that group (`PINNED_EXECUTOR`), so the new skill function moved it to 8a30bdc7af8d while every executor module proper is byte-identical (checked file by file against `main`). Commit **16e5723** on `a/commit5` | — | 16e5723 |
| 2026-10-15 18:47 | merge | Self-review of the diff by A (no subagent): the choice runs only under `cfg.recovery and not cfg.oneshot and handler is None` (recovery off untouched but for the registry dispatch of the same check calls); a skipped relocation (no blocker with a leader) falls through to the check without an entry, as before; a second block in the same step goes to the check without a new choice (handler pending), as before; the pending check remedy's entry is booked by the next executed act even after a re-decision (same semantics as the relocation's; noted). Fast-forwarded into `main` (HEAD 16e5723; B's tree clean, no runs in progress); fast suite on `main` **480 passed / 54 skipped** (`scratchpad/c5/suite_main.log`); module version on `main` 727ba304e914 = the amendment's. GPU before the start: GPU 1 31.3 / 32.8 GB (SAM3 7.9 GB + another user's vLLM 23.4 GB; the client's EGL rendering needs ≈ 0.7 GB as in the earlier chains), GPU 0 28.4 / 32.8 GB (Molmo). Chain `run_rerun3.sh` started 18:45:03 in the background (log `outputs/pilot/rerun_c5_chain.log`); nothing under `pilot/` is edited until it ends | 480 / 54 | — |
| 2026-10-16 00:15 | run | Chain 2026-10-15 18:45:03 → 10-16 00:05:10 (scene 2 Full3 144 rows 20:10:48, scene 1 Full3 336 rows 00:05:09; both exit 0; meta module version 727ba304e914 in both). `compare_rerun3.py`: **Q1–Q6 all MET** (check share 1.0 / 1.0; Full3 − Full2 +0.048 [+0.021, +0.077] / +0.007; Full3 − A0-2 on k = 0 0.000 / −0.042; verify_then_retry entries n 12–34, no relocation entry; time −2.4 s; wrong acts 1 / 378). Read-only checks `diag3.py` (paired classes: the whole scene-1 gain in the 54 states Full2 relocated, +0.296; the other 282 identical state by state), `arm_stats3.py`, `analyze_rerun3.py`. Written: results document §11, PROJECT.md revision 31, A-0041. Worktree `../Friday-c5` removed, branch `a/commit5` deleted (merged at 16e5723) | — | (docs commit) |
| 2026-10-16 00:15 | R-8 | **Finding (A's own commit 4, R-2 grading):** checking every `ExemplarMatch.right` update graded False against the matched candidate's landing (evaluation only), 4 of Full3's 5 and 3 of Full2's 4 "wrong match" grades are untruthful; §10's "all four truthful" was wrong (A had not checked the matched candidate against its landing). Mechanisms from the action sequences: (i) `standard-2026-007B` k = 1 / k = 2 (both arms), `standard-2026-014B` k = 2 (Full3): Act on the right candidate → closed on nothing → belief-level refutation (ruling 2) puts it in `ob.refuted` → the question draws only the remaining candidate → "none" (right about that one) → `grade = False if answer == "none" and matched candidate in ob.refuted` counts it against the match; (ii) `swap-2027-005B` k = 1: two candidates on the soup, the oracle names #1, the match was #2, `grade = (candidate == ob.human)` → wrong. The one truthful grade (`standard-2026-014B` k = 1) matched a phantom. Fix (label-free, not made here): grade a "none" only against the candidates that answer drew and refuted; a pick confirms a body, so a duplicate within the picked candidate's extent is not refuted. Goes to the user: commit 6 under a new arm name, or the kitchen spec with the retirement rule. Cost of leaving it: an exemplar lost after two such grades (the retired ones were right in every graded use), not a success | check command in the session (python, read-only) | — |
