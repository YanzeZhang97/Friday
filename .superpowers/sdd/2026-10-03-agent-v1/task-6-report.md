# Task 6 report: The simulated task giver (`agent/oracle_user.py`)

Status: DONE_WITH_CONCERNS. The implementation is the brief's code, byte for byte, and all five brief tests pass. The concerns are three behavioural observations (listed at the end); none blocks and none needed a change to the brief's code.
Snapshot taken: `task-6` (`.superpowers/sdd/2026-10-03-agent-v1/snapshots/task-6`). Base for the review diff: `task-5-fix1`.

## What I implemented

Two new files, both transcribed from the brief and then checked by extracting the brief's two code blocks with `awk` into the scratchpad and running `diff` against the repository files (no output from `diff` in either case, run again after the fast suite):

- `pilot/cap_pilot/agent/oracle_user.py` (40 lines): `KINDS = ("which", "yesno", "on_table")` and `OracleTaskGiver(truth_xy_fn)` with `.questions` (int), `.log` (list), `answer(q)` and the private `_on_body(mark, obj, truth)`, which is `landing(mark["center"][:2], truth, obj) == obj`. The module imports only `__future__` and `cap_pilot.grounding.landing`, so it is import-light. `grep -rn landing pilot/cap_pilot/agent/` finds it only in this file (the import and the one call), so this is the one module of the agent package that uses the truth check.
- `pilot/tests/test_agent_oracle.py` (46 lines): the brief's five tests (`test_which_picks_the_letter_on_the_true_body`, `test_which_says_none_when_the_body_is_unmarked_and_cannot_tell_when_hidden`, `test_yesno_and_refusals`, `test_on_table`, `test_answers_carry_no_positions`). The first line is the brief's path comment `# pilot/tests/test_agent_oracle.py`, kept as in the earlier tasks' test files.

The brief and the notes do not contradict each other, and the brief's code and tests agree: all five tests passed on the first run with the brief's code. I changed no behaviour and no value. No pinned pilot module was edited, and no wrapper was needed (the only pilot function used is `cap_pilot.grounding.landing`, called as in `.superpowers/sdd/2026-10-03-agent-v1/interfaces.md`: `landing(xy, truth_xy, own, tol=0.03)`).

## TDD evidence

### RED (Step 2), before `oracle_user.py` existed

Command: `pilot/run.sh pytest tests/test_agent_oracle.py -q` (run from the repository root; exit code 2)

```
==================================== ERRORS ====================================
_________________ ERROR collecting tests/test_agent_oracle.py __________________
ImportError while importing test module '/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/tests/test_agent_oracle.py'.
Hint: make sure your test modules/packages have valid Python names.
Traceback:
../../../../.local/share/uv/python/cpython-3.12.13-linux-x86_64-gnu/lib/python3.12/importlib/__init__.py:90: in import_module
    return _bootstrap._gcd_import(name[level:], package, level)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
tests/test_agent_oracle.py:2: in <module>
    from cap_pilot.agent.oracle_user import OracleTaskGiver
E   ModuleNotFoundError: No module named 'cap_pilot.agent.oracle_user'
=========================== short test summary info ============================
ERROR tests/test_agent_oracle.py
!!!!!!!!!!!!!!!!!!!! Interrupted: 1 error during collection !!!!!!!!!!!!!!!!!!!!
1 error in 0.07s
```

This is the failure the brief expects: `ModuleNotFoundError` at collection, 1 error, 0 tests run.

### GREEN (Step 4), after `oracle_user.py` was written

Command: `pilot/run.sh pytest tests/test_agent_oracle.py -q` (exit code 0)

```
.....                                                                    [100%]
5 passed in 0.21s
```

5 passed, the count the brief names. The run printed no warnings.

### Fast suite, run once

Command: `pilot/run.sh pytest tests -q` (expected 267 passed, 51 skipped before my tests, so 272 passed, 51 skipped after; exit code 0)

```
........................................................................ [ 22%]
..................ssss..........................s....................... [ 44%]
.............ssssssssssssssssss...............................sss....... [ 66%]
............................................................sss....ss... [ 89%]
...s.ssssssssssssss..sssss.........                                      [100%]
=============================== warnings summary ===============================
../../ASPIRE/aspire/sim/cap/third_party/libero_dependencies/robosuite/robosuite/__init__.py:7
  /data/home/yanzezhang/Documents/RoboticAgent/ASPIRE/aspire/sim/cap/third_party/libero_dependencies/robosuite/robosuite/__init__.py:7: DeprecationWarning: The 'warn' method is deprecated, use 'warning' instead
    ROBOSUITE_DEFAULT_LOGGER.warn("No private macro file found!")

../../ASPIRE/aspire/sim/cap/third_party/libero_dependencies/robosuite/robosuite/__init__.py:8
  /data/home/yanzezhang/Documents/RoboticAgent/ASPIRE/aspire/sim/cap/third_party/libero_dependencies/robosuite/robosuite/__init__.py:8: DeprecationWarning: The 'warn' method is deprecated, use 'warning' instead
    ROBOSUITE_DEFAULT_LOGGER.warn("It is recommended to use a private macro file")

../../ASPIRE/aspire/sim/cap/third_party/libero_dependencies/robosuite/robosuite/__init__.py:9
  /data/home/yanzezhang/Documents/RoboticAgent/ASPIRE/aspire/sim/cap/third_party/libero_dependencies/robosuite/robosuite/__init__.py:9: DeprecationWarning: The 'warn' method is deprecated, use 'warning' instead
    ROBOSUITE_DEFAULT_LOGGER.warn("To setup, run: python {}/scripts/setup_macros.py".format(robosuite.__path__[0]))

../../ASPIRE/aspire/sim/cap/integrations/motion/pyroki_snippets/_solve_ik_vel_cost.py:22
  /data/home/yanzezhang/Documents/RoboticAgent/ASPIRE/aspire/sim/cap/integrations/motion/pyroki_snippets/_solve_ik_vel_cost.py:22: DeprecationWarning: Use Cost.factory instead of Cost.create_factory
    @Cost.create_factory

../../ASPIRE/aspire/sim/.venv-libero/lib/python3.12/site-packages/typing_extensions.py:3004
  /data/home/yanzezhang/Documents/RoboticAgent/ASPIRE/aspire/sim/.venv-libero/lib/python3.12/site-packages/typing_extensions.py:3004: DeprecationWarning: Cost.create_factory is deprecated, use Cost.factory instead
    return arg(*args, **kwargs)

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
272 passed, 51 skipped, 5 warnings in 41.98s
```

The count line is `272 passed, 51 skipped, 5 warnings in 41.98s`: 267 + 5 = 272 passed, 51 skipped as before. The five warnings are the five pre-existing DeprecationWarnings the notes mention (three from robosuite's `__init__.py`, one from `pyroki_snippets/_solve_ik_vel_cost.py`, one from `typing_extensions.py`); the oracle tests add none.

## Files changed

New (2):
- `/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/cap_pilot/agent/oracle_user.py`
- `/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/tests/test_agent_oracle.py`

Nothing else. `diff -rq` of `pilot/cap_pilot`, `pilot/tests` and `pilot/scripts` against snapshot `task-5-fix1` (pycache excluded) lists only these two files, and `pilot/run.sh` is unchanged. The snapshot `task-6` differs from `task-5-fix1` in these two files and in `docs/superpowers/specs/2026-10-03-agent-v1-design.md`, which is a controller edit made before this task; I did not touch any file under `docs/`. `pilot/.pytest_cache` pre-dates this task (created 2026-09-24).

## Self-review

- Every name in the Produces block is present: `OracleTaskGiver(truth_xy_fn)`, `.questions`, `.log`, `answer(q)`; question kinds `which`, `yesno`, `on_table` with the keys `object`, `prompt`, `marks` (`{letter: {"center", "visible"}}`) and `letter` (yesno only); the six answer values (a letter, `none`, `yes`, `no`, `cannot tell`, `refused`).
- Truth rule. The agent receives only `{"answer", "kind"}`. I ran a probe script (kept in the scratchpad, `task6/probe_oracle.py`, not in the repository) over 14 calls covering every kind and every outcome, an unknown kind and a missing kind: every returned dict had exactly the keys `answer` and `kind`, with string values (or None for a missing kind), no number anywhere. The `.log` rows have the keys `kind`, `object`, `prompt`, `letters`, `answer`; `letters` is the sorted marked letter names only. Every row passes `cap_pilot.agent.persist.guard_record` and `json.dumps`, and contains no digit apart from the `_1` in object names. The truth dict and the marks passed in are not modified.
- Output: the oracle test file alone prints no warnings; the fast suite prints exactly the five known ones.
- Probe results (answers; the object is `tomato_sauce_1` unless noted, marks are the brief's A, B, C all visible unless noted):

| call | answer |
|---|---|
| which | A |
| which, A unmarked | none |
| which, A hidden | cannot tell |
| which, object `milk_1` (not in the layout) | none |
| which, no marks | none |
| yesno letter A | yes |
| yesno letter C | no |
| yesno letter D (unmarked) | refused |
| yesno letter A, A hidden | cannot tell |
| yesno without a `letter` key | refused |
| on_table `ketchup_1` | yes |
| on_table `milk_1` | no |
| kind `what` | refused |
| no `kind` key | refused (`kind` echoed as None) |

  Further behaviours: two marks on the true body with A hidden and B visible give `B`; a mark with no `visible` key counts as visible; a mark at (0.20, 0.20), more than 3 cm from every body centre, gives `none`; the truth callable is called once per answered question of a known kind and never for a refused kind (2 calls for 3 questions: a refused kind, a which, an on_table).

## Concerns (observations; none blocks, none changed the brief's code)

1. `landing()` raises `ValueError: min() iterable argument is empty` when `truth_xy_fn()` returns an empty dict and a `which` or `yesno` question carries at least one mark (`on_table` answers `no` in that case). This is the empty-truth gap named in the interface notes. It does not arise while the truth dict holds the scene's objects (the callable is expected to return all of them); the brief's code is kept as written.
2. `.questions` counts questions of the three known kinds, including ones answered `refused` (an unmarked or missing letter). An unknown or missing kind is refused without incrementing it but is still appended to `.log`. So `len(log) >= questions`: in the probe, 14 calls gave `questions = 12` and 14 log rows. The brief's own test (`questions == 2 and len(log) == 2`) holds because both calls were known kinds.
3. Spec Section 8 says the oracle "counts questions and time"; the brief's class counts questions only. The pre-flight scan (table B, row T6) already recorded this as no conflict, since the loop charges `ask_cost` for the time. Also for the Task 10 dispatch: the oracle calls `truth_xy_fn()` at every answered question, so how fresh the truth is depends on the callable the driver passes (pre-flight ruling E11 has the driver refresh the truth dict after every call; a dict that is replaced rather than mutated, captured by `lambda: truth`, would go stale).
