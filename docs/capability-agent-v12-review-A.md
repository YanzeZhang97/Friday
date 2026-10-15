# Agent v1.2, commits 2 and 3: review by Agent A (2026-10-14)

Scope: the two plans' review lists (`docs/superpowers/plans/2026-10-10-agent-v12-commit2.md`, `docs/superpowers/plans/2026-10-11-agent-v12-commit3.md`),
the code as it stands on `main` at 76f2d07 (`pilot/cap_pilot/agent/{decide,plan_choice,registry,verify,stamps,capability,loop,routines,knowledge,exemplar,persist}.py`,
`pilot/scripts/{run_agent.py,chain_v12.sh}`, `pilot/cap_pilot/bench/stats.py`, `pilot/cap_pilot/agent12_stats.py`), the two ledgers, B's loader fix of
2026-10-14 (919ec28, B-0058 (iii)), and the living-room chain's own rows and stores (`outputs/pilot/agent12_scene{1,2}_{Full,Fullforced}`, read only).
No GPU, no server, no new run. Every number below is recomputed by A from the rows with a separate script, not copied from B's report, except where marked.
The findings are numbered R-1 … R-7; the plan-conformance notes and the review-list answers follow; the last section is what A recommends.

## 1. Findings

### R-1. The plan choice never leaves the direct plan, and it ignores the planner's own infeasibility verdict (defect)

`plan_choice.call_estimate` scores a call as p_identity × P(Act.success | conclusion, shape_bin). The driver's conclusion for a call is `ok` or
`infeasible` from the planner's rollout on the belief (`run_agent.py` 186–198). No prior row exists for `conclusion=infeasible` and no update ever
reaches that key (the step books Act.success under `ok` / `blocked*` from the hypotheses, `loop.py` 352), so an infeasible direct grasp is scored at
the routine's default prior 0.88 — the same as a feasible one — while a preparation multiplies two such factors. The direct plan therefore wins in
every state. What the chain shows:

| | scene 1 Full | scene 2 Full |
|---|---|---|
| states; plan chosen = direct | 336; 336 (100 %) | 144; 144 (100 %) |
| states whose direct grasp the planner called infeasible at plan choice | 91 | 11 |
| truth success in those states / in the others | 13 / 91 = 0.143 vs 219 / 245 = 0.894 | 2 / 11 = 0.182 vs 126 / 133 = 0.947 |
| share of the arm's failures that are such states | 78 of 104 | 9 of 16 |
| failures where the act's own rollout had `grasp_ok_leaders = False` | 91 of 104 (0 of 232 successes) | 13 of 16 |

The same signal is also ignored at the step: `routines.act` records `grasp_ok_leaders = False` and executes anyway (88 right-object `grasp_plan`
failures in scene 1); no failure signature covers "no feasible grasp under the leaders", so neither handler runs for it. The test
`test_agent_plan_choice.py` covers a learned `blocked1` key, not the `infeasible` conclusion.

Counterfactual (A, offline, k = 0 only, the forced arm's rows as the outcome of a plan the agent did not run — an estimate, not a result): re-scoring
`infeasible` as 0 in the logged `plan_candidates` and reading the chosen plan's truth outcome from Full-forced on the same (layout, k = 0):

| | scene 1 (112 states) | scene 2 (48 states) |
|---|---|---|
| Full as run | 78 / 112 = 0.696 | 42 / 48 = 0.875 |
| picks under the fix (direct / prep_o1 / prep_o2) | 82 / 14 / 16 | 45 / 2 / 1 |
| success of the picked plans on the forced arm's rows | 89 / 112 = 0.795 | 48 / 48 |
| the switched states: forced-row success vs Full's actual | 17 vs 5 of 30 | 3 vs 1 of 3 |

Any score for `infeasible` below ≈ 0.70 gives the same picks (the competitor is 0.684 minus ε). This is the largest single lever in the living-room
result and it is the plan-level "memory in decision" the pre-declaration wanted to test; as run, the plan level made no decision at all.

### R-2. "Closed on nothing" is used as an identity label and it was false every time it fired (defect)

`loop.py` 357–379: a `closed_on_nothing` verdict labels the leader *wrong* and books that label into the pending check entries, `YesNoCheck.yes_given_wrong`,
`Reliability.weight|direction=…`, `GroundHome.right` (when the home leader was acted on) and `ExemplarMatch.right` (plus the exemplar's `wrong_matches`,
two of which retire it). In scene 1 the executor closed on nothing 10 times, all 10 on the right object (truth landing), none in scene 2. Consequences
in the Full store: `YesNoCheck.yes_given_wrong|wrist` = 0.729 (n 24; its 14 learned pairs are all these false labels), `Reliability.weight|no,wrist` moved
up on them, and 4 of the 20 `cream cheese box` exemplars were retired on two false wrong matches each. v1.1 used the same convention for the pending
check claims only; commit 2 extended it to four more entries. Closing on nothing is a body (engage-phase) failure, not evidence about identity.

### R-3. The yes/no reliabilities learn from a verdict that the scored answer itself decides (defect, Dawid–Skene broken)

A wrist "no" with a placed outcome makes the verdict *ambiguous* (`verify.py` 94–97) and an ambiguous verdict updates nothing, so a "no" is counted only
when the grasp failed physically — where R-2 labels it correct. `YesNoCheck.no_given_right|wrist` can therefore only fall and `Reliability.weight|no` only
rise. Measured against the truth landing of the acted leader: scene 1 P(no | right) = 45 / 329 = 0.137, learned 0.012 (n 199); scene 2 0.070, learned
0.042 (n 55). The "yes" direction has the mirror risk: once `Reliability.weight|yes` exceeds 0.8 the wrist's own "yes" supplies the identity witness that
labels it right (`identity_weight` ≥ `WEIGHTS["agreement"]`). It reached 0.915 (n 212) in scene 1, above the ActRaised bar 0.9, so a raised act is now
verified by the wrist alone; in the chain every one of the 190 / 124 labelled successes still had the agreement witness, so no self-labelled pair occurred
yet — it will in a room where `confirmed` is rarer. Fix: label a source's answer by the other witnesses only (leave the scored source out of the verdict
used as its label), and let an ambiguous-for-the-verdict pair still count for the source whose answer made it ambiguous.

### R-4. At the step, D15 asks whenever a question is available; learning cannot change that (consequence of the spec, to decide)

The question's predicted success is `AskUser.right` (declared 1.0, never updated) × P(Act); every other option's is at most its identity-after
(≤ 0.9 for a solid check, `p0` for acting) × the same P(Act). With ε = 0.02 nothing ties with 1.0 unless its identity-after is ≥ 0.98. In the chain the
policy chose AskUser in 61 of the 61 decisions (scene 1) and 28 of 28 (scene 2) in which it was a candidate; the learned `GroundHome.right|bound,contested`
rose to 0.776 (n 58) without any effect, and none can occur below 0.98. The "fewer questions" level is reached only when the question is unavailable
(budget spent, nothing visible, arm without asking). This is why `always-ask`, `ask-if-contested` and Full asked identically (B-0055), and it inverts the
sentence the spec asks the paper to state (§3: "a question is treated as costlier than any amount of time"): under success-first, a question is cheaper
than any success loss above two points. Options for the kitchen pre-declaration, for the user: (a) give the question a success below 1 (the task giver
is instant and correct under P3, so this would be a declared discount, not a measurement); (b) move the per-task question budget into level 1 (a
question spent now is unavailable to a later call of the task, so its value is the task's, not the step's); (c) keep the rule and state the consequence
plainly: v1.2 asks when in doubt and learns when not.

### R-5. The recovery handler is net negative in scene 2 and drops the human witness (observation)

Full − A0 = −0.083 [−0.167, −0.021] in scene 2 (B's number, reproduced); 2 of the 4 states in which Full lost to the forced direct plan had
`clear_nearest_blocker` move a neighbour before a `grasp_plan` failure. `reperceive_then_grasp` (also run after the blocker is cleared) sets `ob.human = None`
and clears the votes, so a question already answered in the step is forgotten and cannot be asked again (budget spent); the captured exemplar is what
re-identifies the target. Not a defect against the plan; worth a line in the results.

### R-6. Identity entries are conservative against the truth (positive, for the calibration claim)

Truth P(home leader on the target | name class, status) against the learned `GroundHome.right` entry:

| key | scene 1 truth | learned (n) | scene 2 truth | learned (n) |
|---|---|---|---|---|
| bound, confirmed | 280 / 280 = 1.000 | 0.944 (189) | 119 / 119 = 1.000 | 0.995 (115) |
| bound, contested | 40 / 47 = 0.851 | 0.776 (58) | 19 / 25 = 0.760 | 0.743 (35) |
| plain, confirmed | 6 / 6 | 0.886 (14) | — | — |

Bindings by shape bin (ketchup tall, tomato sauce medium) and the exemplars removed the v1.1 look-alike error of scene 1 (135 / 336 wrong under
agreeing cameras) entirely: 3 wrong-object acts in 336 states. The living-room headline is now limited by grasp feasibility (R-1), not identity.

### R-7. The loader fix for Commission2 (919ec28) is sound; one reading caveat

`persist.Store.load_table` appends the current declared priors only for routines the old table's block lacks and keeps the old block otherwise;
correct for `Reliability.weight` and the handlers. Caveat: the v1.1 table keys `Act.success` by `clearance_bin` while v1.2 reads it by
`(conclusion, shape_bin)`, so Commission2's Act predictions come from the prior, not from v1.1's measurements; v1.1's table holds no `GroundHome.right`
entries either (v1.1 never updated them), so only its `ObserveView.*` and `VerifyMarked.*` entries carry over. State this in the results when the arm runs.

## 2. Conformance to the plans (not defects; for the record)

- `choose_next` scores a check as `resolves × right + (1 − resolves) × p0` rather than the plan's `resolves × right`; the mixture is the better
  reading of "success to the end of the step". Final ties break by a declared order (VerifyMarked, ObserveView, AskUser, Act) the spec does not name.
- The plan's "no solid binding or exemplar resolves the name" clause is implemented through the status (an exemplar vote can confirm; a binding
  excludes), not through an `Options` flag. The plan's `n_solid` (20 uses) requirement for an exemplar to confirm without a question is not
  implemented: any active exemplar's match is one full vote, and `ExemplarMatch.right` is learned but read by no decision.
- `Reliabilities.observe` is unused (the loop updates the entry directly). An answered `on_table` question also spends the name's task budget.
- Act.engage / actuate / release / post are declared with priors and never updated (known; B-0044).

## 3. Review-list answers

Commit 2 — 1: the lexicographic rule is applied at each level as specified (with the two additions above); its outcome is R-4 at the step and R-1 at
the plan. 2: every new entry is declared under the right kind, cost entries follow their routine's kind, so `--memory-off` and the stamps reach them.
3: the weights default to `WEIGHTS` and stay there under `--memory-off T` (both through `Reliabilities(None)` and through `predict`'s prior path);
the learned values are biased by R-2 / R-3. 4: `--plan-choice forced --recovery off` runs the three branches and writes one plans row per plan; the
continuity table against v1.1 B2 is B's (A did not byte-compare `calls.eval.jsonl`). 5: exemplars are one unweighted vote with a learned entry nobody
reads; distinctness exclusions are hard.

Commit 3 — 1: the camera set is name → (position to the millimetre, quaternion to 3 decimals, field of view to 0.1°), order-independent; a changed set
makes T entries `ignore` and B / E entries `weak_prior`, nothing else (the single tool string still means any component change invalidates every T
entry, as noted before). 2: only an *answered* question adds the name to `asked_names`; a skipped one does not; checks are unaffected; `AgentStep` is
created per state, so "task" = state. 3: the two baseline policies reuse the v1.1 absent / confirmed paths and the loop's update sites, so they learn
exactly as `d15`. 4: `chain_v12.sh` matches the frozen arm table and flags; the exit-code defect was corrected after the chain (amendment 1).

## 4. Reproduction

Scene 2 of `outputs/pilot/agent12_report.json`, recomputed from the rows with A's own script (parent-cluster bootstrap, B = 2000, seed 20261011):
Full success 0.8889 [0.8125, 0.9514] (n 144), questions 0.194, time 20.24 s; δ 0.0208 with 0.958 decision-identical (n 48); paired Full minus
Full-forced −0.0833 [−0.1667, −0.0208], Frozen-all 0.000 [−0.0625, 0.0625], noT 0.000, noE −0.0417 [−0.1042, 0.000], A0 −0.0833 [−0.1667, −0.0208],
never-ask +0.125 [0.000, 0.250], always-ask and ask-if-contested −0.0208 [−0.0833, 0.0417] — every value equal to the report's to the printed digits.

`cap_pilot/bench/stats.py` against the benchmark pre-declaration §3: per-task exact binomial intervals; macro average over tasks with a task-cluster
bootstrap (B = 2000, fixed seed); paired differences on (suite, task, variant, seed, protocol) with the task as the cluster; F against L unpaired over the
tasks both ran, tasks resampled jointly; successes per hour in both readings; the stage classifier follows Table B2 (the known over-count of `grounding`
by handler relocations, PROJECT.md §5.3 item 10, stands). Consistent with the section. Not run by A.

## 5. What A recommends (for the user; nothing started)

1. A small commit 4 before any kitchen work: (a) score an `infeasible` conclusion as 0 at plan choice, and give the step the same signal
   (`grasp_ok_leaders = False` as a failure signature routed to `clear_nearest_blocker`, and the Act key by the rollout's feasibility) — R-1; (b) stop
   using `closed_on_nothing` as an identity label (engage-phase failure only) — R-2; (c) leave-one-out labels for the yes/no reliabilities and for the
   exemplar's entry — R-3. Each with a test that fails first; module version changes, as it must.
2. Re-run only the arms whose decision the fixes touch, under new arm names (Full2, A0-2; the forced and frozen arms are unaffected at plan level),
   and read them beside the originals as a dated amendment; the counterfactual above stays an estimate in this review, never a result row.
3. Decide R-4's rule for the kitchen pre-declaration before the kitchen spec is frozen; A prefers (b) with (c) stated either way.
4. Commission2 can run as prepared (R-7's caveat goes into the results); it is independent of the fixes.
