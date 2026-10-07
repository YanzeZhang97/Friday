# Task 7 report: decision policy (`agent/decide.py`)

Status: DONE_WITH_CONCERNS (nothing blocks; the concerns are test-strength gaps and two design observations for later tasks).
Snapshot taken: `task-7` (`.superpowers/sdd/2026-10-03-agent-v1/snapshots/task-7`).
Base: snapshot `task-6`.

## What was implemented

`pilot/cap_pilot/agent/decide.py` (119 lines) and `pilot/tests/test_agent_decide.py` (129 lines), both taken from the brief without editing a line. I extracted them mechanically with `sed -n '22,150p'` (the test block) and `sed -n '161,279p'` (the implementation block) from `task-7-brief.md` and confirmed each with `diff` against the same line ranges (identical, re-checked after the snapshot). The module provides the names of the Produces block: `Budget`, `Counters`, `Action` (with `.to_dict()`), `Options`, `n_cands_bin`, `p_now`, `choose_next`, `fixed_order_policy`. No existing module was edited and no pinned pilot module was touched.

## Commands and output

RED, before `decide.py` existed (the test file was in place):

```
$ pilot/run.sh pytest tests/test_agent_decide.py -q
==================================== ERRORS ====================================
_________________ ERROR collecting tests/test_agent_decide.py __________________
ImportError while importing test module '/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/tests/test_agent_decide.py'.
...
tests/test_agent_decide.py:5: in <module>
    from cap_pilot.agent.decide import Action, Budget, Counters, Options, choose_next, fixed_order_policy, n_cands_bin, p_now
E   ModuleNotFoundError: No module named 'cap_pilot.agent.decide'
=========================== short test summary info ============================
ERROR tests/test_agent_decide.py
!!!!!!!!!!!!!!!!!!!! Interrupted: 1 error during collection !!!!!!!!!!!!!!!!!!!!
1 error in 0.37s
```

GREEN, after `decide.py` was written (the brief expects 11):

```
$ pilot/run.sh pytest tests/test_agent_decide.py -q
...........                                                              [100%]
11 passed in 0.27s
```

Fast suite, run once (the brief expects 272 + 11 = 283 passed, 51 skipped):

```
$ pilot/run.sh pytest tests -q
...
283 passed, 51 skipped, 5 warnings in 42.22s
```

The five warnings are the pre-existing DeprecationWarnings (three `ROBOSUITE_DEFAULT_LOGGER.warn` in robosuite `__init__.py`, two `Cost.create_factory` from pyroki and typing_extensions). The targeted run printed no warnings.

The priors-dependent test (`test_contested_prefers_the_cheap_marked_question_first`) passes. I checked the brief's arithmetic with the priors file: contested leader p_now = 0.30 (status row); VerifyMarked p_r = 0.60 x 0.90 = 0.54 over 1.2 s gives score 0.200; ObserveView p_r = 0.86 x 0.76 = 0.6536 over 3.5 s gives 0.101; AskUser (1.0 - 0.30) / 30 s = 0.0233. The plan's numbers hold; there is nothing to report on that point.

## Files changed

- Created `pilot/cap_pilot/agent/decide.py`.
- Created `pilot/tests/test_agent_decide.py`.
- Nothing else under `pilot/` differs from the `task-6` snapshot (checked with `diff -rq` on `cap_pilot`, `scripts`, `tests`, and `cmp` on `run.sh` and the two serve scripts). `docs/superpowers/specs/2026-10-03-agent-v1-design.md` differs from the `task-6` snapshot in the Section 5 update-rule sentence; that is the controller's edit (file time 20:41:57, before my files existed at 20:42:46), not mine.

## Self-review

- Produces block: introspected every name. `Budget(2, 1, 1)`; `Counters` fields `resolutions, questions, verified, views_taken, grasp_attempts, searched` with the brief's defaults; `Action` fields `routine, target, params, score, p_now, p_r, cost_s, reason` and `.to_dict()`; `Options(views, all_visible, n_images=2, ask_allowed=True, ask_visible=True)`; `choose_next` and `fixed_order_policy` take `(ob, table, counters, options, budget, ask_cost, confusable)`. All six routines are reachable (`Act`, `ActRaised`, `VerifyMarked`, `ObserveView`, `AskUser`, `Infeasible`); I reached each once in a probe.
- Consumers: the Task 8 brief imports `n_cands_bin`; the Task 9 brief reads `Options(views, all_visible, ask_allowed, ask_visible)`, the `Counters` fields above, `Budget().grasp_retries`, the params `search`, `kind`, `min_verdict_weight`, and `to_dict()`. All match.
- Truth rule: the module reads only the belief, the table, the counters and the options. `to_dict()` passes `guard_record` (a test covers it).
- Extra files: none in the repository. My probe scripts are in the session scratchpad (see the last concern).
- Line trace (the stdlib `sys.settrace`; `coverage` is not installed and I did not install anything): the 11 tests execute 97 of the 98 executable lines of `decide.py`. The line they never execute is 107, `return ask`, the post-budget question in `choose_next`.
- Mutation check (my own addition, not asked for; 32 single-edit mutants of `decide.py`, each run against the 11 tests in a subprocess with the mutated source swapped in through `sys.modules`, repository untouched): 15 killed, 17 survived.
  - Killed: resolution budget off by one; VerifyMarked offered every time; VerifyMarked cost read from ObserveView; ask threshold 0.5 -> 0.7; `ask_allowed` dropped; question budget dropped (in `ask_ok` and in `_ask_action`); smallest score taken; `n_cands_bin` 1 -> 0; view availability ignored; taken views repeating; absent search repeating; absent search offered with no views; absent question budget dropped; fixed order asking only when confusable.
  - Survived (17): VerifyMarked score without the division by cost; VerifyMarked p_r product -> sum; ObserveView condition without the tier (equivalent under the shipped priors, the tier rows equal the default row); `ask_ok` `or` -> `and`; `ask_ok` threshold 0.5 -> 0.25; `ask_visible` dropped in `ask_ok`; `ask_visible` dropped in `_ask_action`; fallback question `or` -> `and`; fallback question never offered; AskUser p_r as the literal 1.0 (in `choose_next` and in `_ask_action`, two mutants); non-positive scores accepted; ActRaised weight 0.9 -> 0.5; `unverified` treated as confirmed; `p_now` without `name_class`; absent branch with `ask_allowed` dropped; fixed order not delegating the absent status.

## Concerns (none blocks)

1. Test strength. The surviving mutants above are behaviours the brief's 11 tests do not pin; I found no defect in the brief's code. The most relevant: (a) the brief decided that AskUser's p_r comes from the table, but the test compares against `t.predict("AskUser.right", {})["p"]`, which is the shipped 1.0, so a literal 1.0 passes; pinning it needs a table whose `AskUser.right` is not 1.0. (b) `Options.ask_visible = False` is never used by a test. (c) No test has a non-confusable, low-p_now state in which AskUser wins by score, so the early-question condition (`confusable or p0 < 0.5`) is pinned only through the post-budget path. (d) No test for the `unverified` status, for the no-AskUser ablation on an absent target, or for the fixed-order policy on an absent target. I did not add tests: the brief fixes 11 and the plan's counts are cumulative. The controller can add these to the deferred minors.
2. Line 107 (`return ask`) can fire only when the table's `AskUser.right` is at or below `p_now`: with the shipped 1.0 the post-budget question is already returned through the positive-score list (reason "the task giver settles it"). A probe with `AskUser.right = 0.2`, p_now 0.30, budget spent, confusable name returned AskUser with score -0.0033 and reason "budget exhausted", so the branch works as the brief describes ("no positive score: AskUser under the same condition"); it is just not reached by any shipped prior or test.
3. Ask-cost sweep (spec 9.5: 10, 30, 100 s). At p_now 0.30 under the shipped priors, AskUser's score (0.70 / ask_cost) exceeds VerifyMarked's (n = 2, all visible, 0.200) only below 3.5 s, ObserveView's (0.101) only below 6.9 s, and VerifyMarked's with not all visible (0.050) only below 14.0 s. In four probed states (n = 2 visible with views; n = 3 visible with views; n = 2 visible with no views offered; n = 2 not all visible with views) the action sequence is identical at 10, 30 and 100 s, so there the sweep only rescales the time charged for the question the policy asks anyway. In the fifth probed state (n = 2, not all visible, no view offered) AskUser comes first at 10 s and second at 30 and 100 s. This is the formula and the priors, not the transcription, and the table learns during a run, so a real run may differ. It bears on how Task 11 and Task 12 word the sweep's expectation.
4. `fixed_order_policy` has no resolution budget (stage 1's rule, as the brief and its test have it): with all 11 `ORDER` views offered and a status that never confirms it makes 13 calls (11 ObserveView, AskUser, ActRaised). The Task 9 brief's loop is `for _ in range(12)` and `view_plan` offers eleven poses minus pose twins, so in that worst case the loop would end before the act. Probably rare (the first view resolves 0.855 / 0.864 of the time in stage 1), but the B2-fixed arm is where it would show; worth a look in the Task 9 review.
5. `ask_cost = 0.0` raises `ZeroDivisionError` whenever AskUser is scored. The planned values are 10, 30 and 100, so no planned run reaches it.
6. Log text only: the ActRaised reason says "budget exhausted, no question allowed" also when the resolution budget is not spent but no routine scores positive and no question is allowed (probe: resolutions 1 of 2, no view offered, p_now 0.6, non-confusable name).
7. `Options.n_images` is declared by the brief and read by neither `decide.py` nor any of the briefs for Tasks 8 to 12.
8. Scratch: I ran my probe scripts from the session scratchpad (outside the repository) as `t7_scores.py`, `t7_names.py`, `t7_cov.py`, `t7_probe.py`, `t7_sweep.py` (plus `agent7_*` files, of which the generated mutants are already deleted). The `t7_` prefix is shared with older scratch files from 2026-10-01; if any of those five names already existed there, my script replaced it. They are throwaway files.
