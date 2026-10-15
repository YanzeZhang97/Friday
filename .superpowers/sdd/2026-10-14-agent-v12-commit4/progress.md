# Ledger: agent v1.2 commit 4 (Agent A, 2026-10-14; the user's decision of 2026-10-14 ≈ 20:05 CDT: "1. You can do that. 2. As you suggested. 3. go")

Source: `docs/capability-agent-v12-review-A.md` findings R-1, R-2, R-3 (bounded changes to existing flows; no plan document, this ledger carries the
design). Spec authority: `docs/superpowers/specs/2026-10-08-memory-system-v12-design.md` §2.2, §2.3, §2.6, §3. Work in the worktree `../Friday-c4`
(branch `a/commit4`) while Commission2 runs on `main` at 216036a; fast-forwarded into `main` after it ends. Protocol: tests first (watched to fail), one
commit per task, `[A][commit4]` prefix, fast suite green at every commit, no GPU.

## Design (bounded)

1. **R-1, the infeasible conclusion.** `priors_v1.json` gains `Act.success {conclusion: infeasible} p = 0.1` (declared pessimistic: the planner's rollout
   on the belief found no feasible grasp under the leaders; the executor replans on the same poses; the chain's such states succeeded 13 / 91 and 2 / 11;
   any value below ≈ 0.7 gives the same plan picks, so the number is a floor that keeps the key learnable, not a fit). `plan_choice` needs no code
   change (the more specific prior row wins). The step books `Act.success` under `infeasible` when the act's own rollout had `grasp_ok_leaders = False`
   (`loop.py`, the conclusion of the executed act), so the key learns from the acts that run anyway.
2. **R-2, closing on nothing.** `closed_on_nothing` labels no identity entry: no `False` label for the pending check claims (v1.1's rule), the yes/no
   pairs, the verdict weights, `GroundHome.right` or `ExemplarMatch.right`; the body entry `Act.success` still books the failure. The task giver's
   "which" answer becomes the exemplar entry's label-free witness: the matched candidate equals the pick → right, else wrong (`note_match`); the verdict
   path grades the match only when no question was asked (as `GroundHome.right`).
3. **R-3, leave-one-out.** The yes/no pairs are graded by the verdict of the evidence without the yes/no items: a `no` before a placement with the
   agreement witness is a `no given right` pair although the step's own verdict is ambiguous (spec 2.6 keeps every other count unchanged under an
   ambiguous verdict). `YesNoCheck.yes_given_wrong` and `Reliability.weight` are not updated from the acts: the only label-free identity label in this
   family is positive (agreement), so a learned agreement rate would be one-sided by construction; they keep their declared values (registry sentences
   say so). The `Reliabilities` class keeps its interface (declared priors read from the table).

Rulings (decisions beyond the review's letter):
- Ruling 1: no step-level handler for the infeasible signature in commit 4 — the plan-level choice (prepare-then-direct) is the pre-declared mechanism
  for it and books the same remedy; the step-level signal is booked (the key) but not routed. Cost if wrong: the few states where every plan is
  infeasible keep executing a grasp the planner rejected (4 of 112 k = 0 states in scene 1 under the counterfactual).
- Ruling 2: the belief-level refutation of the leader after closing on nothing (v1 spec Section 6, the retry path) stays; commit 4 changes labels, not
  the retry. Cost if wrong: a right object missed by a centimetre is refuted and the retry grasps another body (R-2b, for the user).
- Ruling 3: v1.1's pending-claims `False` label on closing on nothing is removed too (one rule for one signal); the continuity path (`--plan-choice
  forced --recovery off`) differs from v1.1 in this one update from now on; Full-forced is not re-run.

| when (CDT) | task | what | tests | commit |
|---|---|---|---|---|
| 2026-10-14 20:12 | 0 | worktree `../Friday-c4` at 216036a; ledger; `tests/test_agent_commit4.py` written (8 tests) and the one commit-2 assertion that the fix invalidates changed (`test_d15_contested_target_asks_then_acts_and_keys_the_act_by_conclusion`: no `Reliability.weight` update) | RED watched: see the next row | — |
| 2026-10-14 20:17 | 1–3 | RED watched: the 8 new tests and the changed commit-2 assertion failed (9 failed). GREEN: priors row `Act.success {conclusion: infeasible} p = 0.1`; `loop.py` (the act's conclusion `infeasible` from `grasp_ok_leaders = False`; the label block: leave-one-out verdict for the yes/no pairs, no identity label from closing on nothing, no `Reliability.weight` / `yes_given_wrong` updates, the exemplar graded by the verdict only without an answer; the AskUser branch grades the exemplar by the pick); `registry.py` event sentences; spec §2.3 / §2.6 / §3 dated additions. One more old test changed: `test_ambiguous_verdict_updates_nothing` → `..._but_the_yesno_pair_graded_without_its_source` (Ruling 4: the pair of the source that made the verdict ambiguous is graded without it; every other entry stays unchanged under an ambiguous verdict). Module version after the change **11bab11fd0d2** (core 958e09628d7a; executor / perception unchanged) | 9 / 9; fast suite 474 passed / 54 skipped | (this) |
| 2026-10-14 20:20 | A-1 | Pre-declaration Amendment A-1 appended to A's page (arms Full2 k = 3 / A0-2 k = 1, analysis, predictions P1–P6; page sha1 after the amendment 7dc4bb8568e3121dd030887ba00edfc48a73045a); `compare_rerun.py` (dry run on the chain's arms: predictions pending, no crash) and `run_rerun.sh` written before any state runs | — | (this) |
| 2026-10-14 20:25 | review | Self-review of the branch diff by A (no subagent, the user's budget rule): the label block runs inside the acted branch before the ambiguity test; a raised act has no agreement witness so it yields no label; one-shot arms carry no yes/no evidence and are unchanged; the AskUser grading only fires with a match and a letter or a 'none' that refuted the matched candidate; no defect found. Timestamps of the rows above corrected to the clock (first written ahead of it) and the commit amended on the private branch | — | (amended) |
| 2026-10-15 04:52 | run | Re-run chain 2026-10-14 22:11:17 → 10-15 04:42:17 (scene 2 Full2 144 rows 23:45, scene 1 Full2 336 rows 03:15, scene 2 A0-2 48 rows 03:40, scene 1 A0-2 112 rows 04:42; every arm exit 0, meta module version 11bab11fd0d2). `compare_rerun.py`: P1 MET (prep share 0.25), P2 MISS (scene 1 +0.039 [0.000, +0.086]; scene 2 +0.035 [+0.007, +0.070]), P3 MET (0.230, n 305; truth 0.235), P4 MET, P5 MISS (Full2 − A0-2 scene 2 k = 0 −0.063), P6 MISS (wrong acts 1 / 365; one exemplar retired, threshold effect on one layout's two perturbation levels, all four corrections truthful). Read-only checks in `analyze_rerun.py` / `arm_stats.py` (this directory). Written: results document §10 (dated addition), PROJECT.md revision 29, A-0039. Worktree `../Friday-c4` removed, branch `a/commit4` deleted (merged at 7c36feb) | — | (docs commit) |
