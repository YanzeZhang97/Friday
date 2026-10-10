# Ledger: agent v1.2 commit 2 (behaviour), done by Agent B on the user's decision of 2026-10-10
Plan: docs/superpowers/plans/2026-10-10-agent-v12-commit2.md. Spec: docs/superpowers/specs/2026-10-08-memory-system-v12-design.md §2–§4, §5.2. Decision record: docs/agents/agent-b.md B-0043.
Baseline (commit 1 tree, A's 622543e): fast suite 402 passed (A-0034). Protocol: tests first, one commit per task, `[B][commit2]` prefix, no GPU until the final smoke (announced).

| when (CDT) | task | what | tests | commit |
|---|---|---|---|---|
| 2026-10-10 15:37 | 0 | B-0043 recorded; plan written | — | — |
| 2026-10-10 15:44 | 1 | phase-keyed body entries (Act.engage/actuate/release/post, declared priors), learned costs (`observe_cost`, 'cost:<Routine>', declared fallback, switches + read-only), stamps read rule applied at load (`apply_read_rule`, `stampable_entries`; costs stamped by their routine's kind), the act's measured cost booked in the loop | +3 tests; fast suite 405 passed / 53 skipped | (this) |
