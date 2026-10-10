# Ledger: agent v1.2 commit 2 (behaviour), done by Agent B on the user's decision of 2026-10-10
Plan: docs/superpowers/plans/2026-10-10-agent-v12-commit2.md. Spec: docs/superpowers/specs/2026-10-08-memory-system-v12-design.md §2–§4, §5.2. Decision record: docs/agents/agent-b.md B-0043.
Baseline (commit 1 tree, A's 622543e): fast suite 402 passed (A-0034). Protocol: tests first, one commit per task, `[B][commit2]` prefix, no GPU until the final smoke (announced).

| when (CDT) | task | what | tests | commit |
|---|---|---|---|---|
| 2026-10-10 15:37 | 0 | B-0043 recorded; plan written | — | — |
| 2026-10-10 15:44 | 1 | phase-keyed body entries (Act.engage/actuate/release/post, declared priors), learned costs (`observe_cost`, 'cost:<Routine>', declared fallback, switches + read-only), stamps read rule applied at load (`apply_read_rule`, `stampable_entries`; costs stamped by their routine's kind), the act's measured cost booked in the loop | +3 tests; fast suite 405 passed / 53 skipped | (this) |
| 2026-10-10 15:50 | 2 | D15 decision rule (`decide.choose_next`: success x Act first with EPS ties, then expected questions with the EPS_Q / N_MIN clause, then time; ActRaised when acting on an unconfirmed leader is what remains); the v1.1 score kept as `choose_next_v11` (policy `ev-v11`, `--policy`); `plan_choice.choose_plan` (per-plan p / q / t, same rule); the Act.success key becomes {conclusion, shape_bin} (clearance logged only); old loop / episode tests pinned to `ev-v11` (they test loop mechanics), new D15 tests for decide, plan choice and one loop path. Consequence recorded: under the declared priors a contested target is asked about first while the budget remains, and a view is preferred to the marked check | +8 tests; suite 414 passed / 53 skipped | (this) |
