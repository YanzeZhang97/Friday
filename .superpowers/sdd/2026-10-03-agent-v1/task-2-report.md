# Task 2 report: Capability table (`pilot/cap_pilot/agent/capability.py`, `pilot/cap_pilot/agent/priors_v1.json`)

Status: DONE (the first round reported DONE_WITH_CONCERNS; the p10 concern was closed by controller ruling R-3 in the pre-review fix round, and the truth-guard finding of the review by ruling R-5 in "Fix round 1"; the remaining items in Section 5 are observations the controller has acknowledged).
Snapshot labels: `task-2` (pre-review state, after the R-3 fix; kept as the base of the re-review diff) and `task-2-fix1` (after R-5; `.superpowers/sdd/2026-10-03-agent-v1/snapshots/task-2-fix1`).
Updated after two fix rounds: the sections "Fix round (pre-review)" (ruling R-3) and "Fix round 1" (review finding, ruling R-5) at the end supersede the line counts and sha1 values of capability.py and the test file (now 91 lines and 97 lines), the test count (now 9), the fast-suite count (now 242 passed, 51 skipped), concern 1 of Section 5 (closed by R-3) and concern 3 of Section 5 (closed by R-5; its remark that the store does not guard the table is outdated, Task 3 now guards it).

## 1. What I implemented

Three files, each byte-identical to its block in the brief. I extracted them mechanically with `sed -n` (tests: brief lines 17-92, priors file: lines 103-131, module: lines 137-216) and checked each with `diff` against the same line range (it printed nothing in all three cases). The brief is also identical to the Task 2 section of the live plan (plan lines 538-764, `diff` clean modulo trailing blank lines), so it was current when I started.

- `pilot/cap_pilot/agent/priors_v1.json` (29 lines): `note`, `costs_s` (GroundHome 2.0, VerifyMarked 1.2, ObserveView 3.5, AskUser 30.0, Act 0.0, YesNoCheck 0.3) and 23 `entries` over the nine routines: `GroundHome.right` (5 rows), `VerifyMarked.resolves` (1), `VerifyMarked.right` (5), `ObserveView.resolves` (1), `ObserveView.right` (3), `ObserveView.available` (3), `AskUser.right` (1), `Act.success` (1), `YesNoCheck.detect` (3). Every row has exactly the fields `routine, condition, p, source`. Every prior value lives here; the Python holds none.
- `pilot/cap_pilot/agent/capability.py` (80 lines): `N0 = 10.0`, `CapabilityReadOnly(RuntimeError)`, `load_priors(path)`, and `CapabilityTable` with `key` (static), `cost`, `prior_for`, `_entry`, `predict`, `update`, `to_dict`, `from_dict` and the attribute `read_only`. Imports: `json`, `time`, `scipy.stats.beta` (scipy 1.15.3 is in the pilot interpreter). Importing the module takes 0.3 s.
- `pilot/tests/test_agent_capability.py` (76 lines): the brief's 7 tests.

sha1[:12]: capability.py `f6d1b240524c`; priors_v1.json `c2641e944a85`; test file `663897205bc7`.

The dispatch lists `module_version` among the names later tasks import. It is not in this brief's Produces block: Task 3 defines it in `agent/persist.py` (task-3 brief, line 213; the pre-flight scan, table A, says the same), so I did not add it here.

## 2. TDD evidence (all commands run from the repository root)

### RED, before `capability.py` and `priors_v1.json` existed

Command: `pilot/run.sh pytest tests/test_agent_capability.py -q` (neither file existed: `ls` printed "No such file or directory" for both just before). Exit code 2.

```

==================================== ERRORS ====================================
_______________ ERROR collecting tests/test_agent_capability.py ________________
ImportError while importing test module '/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/tests/test_agent_capability.py'.
Hint: make sure your test modules/packages have valid Python names.
Traceback:
../../../../.local/share/uv/python/cpython-3.12.13-linux-x86_64-gnu/lib/python3.12/importlib/__init__.py:90: in import_module
    return _bootstrap._gcd_import(name[level:], package, level)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
tests/test_agent_capability.py:4: in <module>
    from cap_pilot.agent.capability import CapabilityTable, CapabilityReadOnly, N0, load_priors
E   ModuleNotFoundError: No module named 'cap_pilot.agent.capability'
=========================== short test summary info ============================
ERROR tests/test_agent_capability.py
!!!!!!!!!!!!!!!!!!!! Interrupted: 1 error during collection !!!!!!!!!!!!!!!!!!!!
1 error in 0.06s
```

This is the failure the brief expects (`ModuleNotFoundError`).

### GREEN, after the priors file and the module were written

Command: `pilot/run.sh pytest tests/test_agent_capability.py -q`

```
.......                                                                  [100%]
7 passed in 0.30s
```

Command: `pilot/run.sh pytest tests/test_agent_capability.py -v`

```
============================= test session starts ==============================
platform linux -- Python 3.12.13, pytest-9.1.1, pluggy-1.6.0 -- /data/home/yanzezhang/Documents/RoboticAgent/ASPIRE/aspire/sim/.venv-libero/bin/python
cachedir: .pytest_cache
rootdir: /data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot
configfile: pytest.ini
collecting ... collected 7 items

tests/test_agent_capability.py::test_priors_file_has_every_routine_and_spec_values PASSED [ 14%]
tests/test_agent_capability.py::test_priors_file_has_no_equal_length_rows_that_can_both_match PASSED [ 28%]
tests/test_agent_capability.py::test_predict_unknown_key_uses_default_prior PASSED [ 42%]
tests/test_agent_capability.py::test_most_specific_prior_wins PASSED     [ 57%]
tests/test_agent_capability.py::test_update_is_weighted_and_moves_the_mean PASSED [ 71%]
tests/test_agent_capability.py::test_round_trip_and_read_only PASSED     [ 85%]
tests/test_agent_capability.py::test_key_is_order_independent PASSED     [100%]

============================== 7 passed in 0.27s ===============================
```

### Fast suite, run once

Command: `( time pilot/run.sh pytest tests -q )`. Count line: **240 passed, 51 skipped, 5 warnings in 42.56s**, which is the 233 passed and 51 skipped before this task plus the 7 new tests. The five warnings are the pre-existing DeprecationWarnings (three from `robosuite/__init__.py` lines 7-9, one from `pyroki_snippets/_solve_ik_vel_cost.py:22`, one from `typing_extensions.py:3004`); the new test file alone prints none. Full output:

```
..........................................................ssss.......... [ 24%]
................s....................................ssssssssssssssssss. [ 49%]
..............................sss....................................... [ 74%]
............................sss....ss......s.ssssssssssssss..sssss...... [ 98%]
...                                                                      [100%]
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
240 passed, 51 skipped, 5 warnings in 42.56s

real	0m44.102s
user	0m59.176s
sys	0m3.229s
```

## 3. Files changed

Created, and nothing else:

- `/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/cap_pilot/agent/capability.py`
- `/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/cap_pilot/agent/priors_v1.json`
- `/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/tests/test_agent_capability.py`

`diff -rq` of the source trees `snap.sh` copies, repository against `snapshots/task-1`, listed these three and also `docs/superpowers/specs/2026-10-03-agent-v1-design.md`. The spec difference is the controller's Section 2 alignment (the extent convention and the Witness fields, made after Task 1's review); the spec and plan were saved at 18:32:30, before my first write (the test file, 18:32:50), and I did not edit either. The same three files plus that spec file are the difference between `snapshots/task-1` and `snapshots/task-2`, and `cmp` shows my three files in the snapshot identical to the repository files. No pinned pilot module was touched and no wrapper was needed. Python wrote the usual `__pycache__` directories, which `snap.sh` strips.

## 4. Self-review

A throwaway probe (`probe_task2.py` in the session scratchpad, not added to the repository) ran 31 checks against the brief's Produces block; all passed:

- Names and signatures: `N0 == 10.0` (float), `CapabilityReadOnly` is a `RuntimeError`, `CapabilityTable.__init__(priors, version)`, `key` is a staticmethod `(routine, cond)`, `prior_for`, `predict`, `update(routine, cond, success, weight)`, `cost(routine)`, `to_dict()`, `from_dict(d)` is a classmethod, `load_priors(path)`, and `read_only` is a bool that defaults to False.
- Return shapes: `predict` has exactly `{p, p10, n, cost_s, known}` (`known` a bool, the rest floats); `update` has exactly `{key, p_before, p_after, n, weight}`; the key string is `GroundHome.right|status=confirmed` for the example.
- The shipped file: its routines are exactly the nine named in the Produces block, each has a `{}` default row and a cost (so `prior_for` cannot raise for any condition of a shipped routine), and 18 conditions give the Section 5 numbers (confirmed 0.94, contested 0.30, unverified 0.30, confirmed with a confusable unbound name 0.60, contested with a confusable unbound name still 0.30, VerifyMarked 0.60 / 0.90 / 0.80 / 0.60, ObserveView 0.86 / 0.76 / 0.76 / 0.88 / 0.99, AskUser 1.0, Act 0.88, YesNoCheck wrist 0.55 / agent 0.08).
- Persistence: `from_dict` ignores a top-level `environment_id` and keeps `version`; the JSON round trip returns an equal prediction; `from_dict` copies the entry dicts; an update on a read-only table raises `CapabilityReadOnly` and leaves `entries` untouched; `predict` on a read-only table works and never creates an entry; `prior_for` on an unknown routine raises `KeyError`.

Consumers read against the module (briefs 3, 7, 9, 10): Task 3's `load_table` / `save_table` call `from_dict` on a dict with the extra `environment_id`, set `read_only`, and write `to_dict()`; Task 7 reads `predict(...)["p"]` and `cost(...)`; Task 9 calls `table.update(routine, cond, bool, float)` only when `weight > 0` and its test expects the key `Act.success|clearance_bin=None,shape_bin=<bin>`, which is the format `key()` produces (items sorted by name, `None` rendered as `None`). All agree with the signatures and key format here.

Truth rule: no field name in the priors file, in an entry, or in `to_dict()` contains "true", "truth" or "err" (the probe ran `cap_pilot.amodal._guard_names` over every field name outside the entry-key strings). The entry-key strings themselves can contain the substring "True"; see concern 3.

Scope: three files, exactly the names the brief gives, no extra module; test output pristine apart from the five known warnings; one snapshot, label `task-2`.

## 5. Concerns (observations; I changed nothing, the brief's behaviour stands)

Probe output for items 1 and 4:

```
AskUser.right predict: {'p': 1.0, 'p10': nan, 'n': 10.0, 'cost_s': 30.0, 'known': False}
   after one success update: p10 = nan
zero-weight update on an unseen key creates an entry: {'key': 'Act.success|shape_bin=flat', 'p_before': 0.8800000000000001, 'p_after': 0.8800000000000001, 'n': 10.0, 'weight': 0.0} | known now: True
_guard_names on the table's entry keys: guard REFUSES: ... ['VerifyMarked.right|all_visible=True,n_cands=2']
```

1. `predict("AskUser.right", {})["p10"]` is NaN. The spec's AskUser prior is 1.00, so the pseudo-counts are alpha = 10, beta = 0, and scipy's Beta quantile is undefined for beta = 0 (returned `nan`, no warning). `p` is correct (1.0). The NaN stays under success-only updates because beta stays 0 until the first failure. No brief from 3 to 12 mentions `p10`, and Task 7 reads `["p"]` only, so nothing breaks now; but a record that carried the whole `predict` dict would write a bare `NaN` token into JSON (not valid strict JSON). Decision for the controller: leave it, or define `p10` for beta = 0 (for example `p10 = p`), or give AskUser a prior just under 1.
2. The version hash does not cover the priors file. Task 10's `PINNED` tuple lists `agent/capability.py` but not `agent/priors_v1.json`. A saved table carries its own `priors` snapshot (`to_dict` writes it, `from_dict` restores it, and `Store.load_table` uses its `priors` argument only when no table file exists). So editing only the priors file leaves `module_version` unchanged and a stored table keeps the old numbers and loads as "loaded", not read-only. The fix is one token in Task 10's tuple (`"agent/priors_v1.json"`; the `os.path.join(HERE, "..", "cap_pilot", f)` expression resolves it). Not changed, since it is Task 10's file.
3. Entry-key strings embed boolean condition values, for example `VerifyMarked.right|all_visible=True,n_cands=2`. `_guard_names` matches "true" as a case-insensitive substring of any dict key, so `guard_record(table.to_dict(), ...)` (recursive over dict keys) raises `ValueError`. No brief does this today: `Store.save_table` does not guard, and Task 9's `updates` carry the key as a value under the field name `key`, which passes. A later task that guards a record containing `table.entries` would trip it.
4. `update(..., weight=0.0)` on an unseen key creates the entry, so `known` turns True while `n` is still N0 and no data was added. Task 9's `upd` guards `weight > 0`, so the loop never does this; Task 3's test uses `known` to mean "has an entry".
5. Spec Section 5 describes an entry as `{alpha, beta, n, cost_s, verifier, version, updated}`. The brief's entries hold `alpha, beta, n, updated`, with `version` once at table level and `cost_s` from `cost()`. `verifier` is not stored; Task 9's `updates` records carry `routine` and `success`. No consumer needs it.

Nothing here needs a ruling before Task 3 starts; items 1 and 2 are the two worth a decision.

## Fix round (pre-review)

Sections 1 to 5 above describe the first round and stay as written. This section supersedes their numbers for the module (now 89 lines, sha1[:12] `a64677bac170`), the test file (now 81 lines, 8 tests, sha1[:12] `b9bc06143198`), the fast-suite count (now 241 passed, 51 skipped) and concern 1 of Section 5 (closed). The priors file did not change (sha1[:12] `c2641e944a85`). The snapshot `task-2` was replaced.

### Why

Controller ruling R-3 on my concern 1: `predict("AskUser.right", {})["p10"]` must be finite. The brief was amended (saved 18:39:22); I re-read it and diffed its three code blocks (module: lines 142-230, tests: lines 17-97, priors: lines 108-136) against my files before editing. The only differences were the two the ruling names; the priors block was unchanged. The amended brief is identical to the live plan's Task 2 section (plan lines 538-778, `diff` clean modulo trailing blank lines).

### What changed

Both files were replaced by the amended brief's blocks; `diff` of each file against its block prints nothing.

1. `pilot/cap_pilot/agent/capability.py` (80 to 89 lines): a module-level helper `_p10(a, b)` just before `class CapabilityTable`, and `predict` calls it instead of scipy directly. The whole change (`diff` first round to fixed):

```
18a19,27
> def _p10(a: float, b: float) -> float:
>     """10th percentile of Beta(a, b). The boundary priors are point masses (p = 1 gives b = 0, p = 0 gives a = 0), where scipy returns NaN."""
>     if b <= 0.0:
>         return 1.0
>     if a <= 0.0:
>         return 0.0
>     return float(_beta.ppf(0.10, a, b))
> 
> 
62c71
<         return {"p": a / (a + b), "p10": float(_beta.ppf(0.10, a, b)), "n": float(n), "cost_s": self.cost(routine), "known": known}
---
>         return {"p": a / (a + b), "p10": _p10(a, b), "n": float(n), "cost_s": self.cost(routine), "known": known}
```

2. `pilot/tests/test_agent_capability.py` (76 to 81 lines, 7 to 8 tests): the new test, appended after `test_key_is_order_independent`:

```


def test_boundary_prior_has_a_finite_p10():
    r = _table().predict("AskUser.right", {})                      # prior 1.0 -> Beta(N0, 0): a point mass, not a NaN quantile
    assert r["p"] == 1.0 and r["p10"] == 1.0 and r["known"] is False
```

### TDD evidence (commands run from the repository root)

RED: the new test was added first, the module was still the first-round version. Command: `pilot/run.sh pytest tests/test_agent_capability.py -q`. Exit code 1. The failure is the defect itself: `p10` is `nan`, and the other seven tests pass.

```
.......F                                                                 [100%]
=================================== FAILURES ===================================
_____________________ test_boundary_prior_has_a_finite_p10 _____________________

    def test_boundary_prior_has_a_finite_p10():
        r = _table().predict("AskUser.right", {})                      # prior 1.0 -> Beta(N0, 0): a point mass, not a NaN quantile
>       assert r["p"] == 1.0 and r["p10"] == 1.0 and r["known"] is False
E       assert (1.0 == 1.0 and nan == 1.0)

tests/test_agent_capability.py:81: AssertionError
=========================== short test summary info ============================
FAILED tests/test_agent_capability.py::test_boundary_prior_has_a_finite_p10
1 failed, 7 passed in 0.36s
```

GREEN: the module replaced by the amended block. Command: `pilot/run.sh pytest tests/test_agent_capability.py -q`

```
........                                                                 [100%]
8 passed in 0.29s
```

Command: `pilot/run.sh pytest tests/test_agent_capability.py -v`

```
============================= test session starts ==============================
platform linux -- Python 3.12.13, pytest-9.1.1, pluggy-1.6.0 -- /data/home/yanzezhang/Documents/RoboticAgent/ASPIRE/aspire/sim/.venv-libero/bin/python
cachedir: .pytest_cache
rootdir: /data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot
configfile: pytest.ini
collecting ... collected 8 items

tests/test_agent_capability.py::test_priors_file_has_every_routine_and_spec_values PASSED [ 12%]
tests/test_agent_capability.py::test_priors_file_has_no_equal_length_rows_that_can_both_match PASSED [ 25%]
tests/test_agent_capability.py::test_predict_unknown_key_uses_default_prior PASSED [ 37%]
tests/test_agent_capability.py::test_most_specific_prior_wins PASSED     [ 50%]
tests/test_agent_capability.py::test_update_is_weighted_and_moves_the_mean PASSED [ 62%]
tests/test_agent_capability.py::test_round_trip_and_read_only PASSED     [ 75%]
tests/test_agent_capability.py::test_key_is_order_independent PASSED     [ 87%]
tests/test_agent_capability.py::test_boundary_prior_has_a_finite_p10 PASSED [100%]

============================== 8 passed in 0.29s ===============================
```

Fast suite, run once. Command: `( time pilot/run.sh pytest tests -q )`. Count line: **241 passed, 51 skipped, 5 warnings in 41.69s**, which is the 240 passed of the first round plus the one new test (233 before the task plus 8). The same five pre-existing DeprecationWarnings, none from the new code. Full output:

```
...........................................................ssss......... [ 24%]
.................s....................................ssssssssssssssssss [ 49%]
...............................sss...................................... [ 73%]
.............................sss....ss......s.ssssssssssssss..sssss..... [ 98%]
....                                                                     [100%]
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
241 passed, 51 skipped, 5 warnings in 41.69s

real	0m43.242s
user	0m57.612s
sys	0m3.186s
```

Snapshot: `bash .superpowers/sdd/2026-10-03-agent-v1/snap.sh task-2` replaced `snapshots/task-2`. `cmp` shows its three Task 2 files identical to the repository files; `grep` finds `def _p10`, the `"p10": _p10(a, b)` line and the new test in it; `diff -rq` of the snapshot against the repository trees `snap.sh` copies prints nothing. Against `snapshots/task-1` it differs by my three files and the spec file (the controller's Section 2 alignment, unchanged since 18:32:30; the spec does not mention R-3).

### Self-review of the fix

- What `_p10` does. A prior of exactly 1.0 gives alpha = 10 and beta = 0, and a prior of exactly 0.0 gives alpha = 0; both are point masses, and scipy's Beta quantile is undefined there (it returned `nan`, no warning). The helper returns 1.0 for beta <= 0 and 0.0 for alpha <= 0, which is the 10th percentile of the point mass; anything else calls the same scipy expression as before. `AskUser.right` is the only boundary row in the shipped file (the other 22 rows have 0 < p < 1).
- Interior rows unchanged. For all 22 shipped rows with 0 < p < 1, `predict(...)["p10"]` is bit-identical to the first-round expression `float(beta.ppf(0.10, p * N0, (1 - p) * N0))` on the same floats (probe, 22 of 22).
- The boundary entry over time (probe). Fresh: `{'p': 1.0, 'p10': 1.0, 'n': 10.0, 'cost_s': 30.0, 'known': False}`. After one success update: p10 stays 1.0, n = 11. After a following failure of weight 1.0 the entry is Beta(11, 1): p = 0.916667 and p10 = 0.811131, equal to scipy's quantile for those parameters. So the lower bound becomes informative as soon as the oracle is ever wrong.
- The JSON concern in my concern 1 is closed: `predict` output of all 23 shipped rows serialises with `json.dumps(..., allow_nan=False)`; none carries a non-finite value. A synthetic prior of 0.0 gives `p10 = 0.0`.
- Probes (scratchpad, not in the repository): the 31 Produces-block checks of the first round still pass on the fixed module (31/31), and the new fix probe passes 13/13. The first run of the fix probe had one failing check, and it was my check that was wrong, not the module: it compared the default row of `VerifyMarked.right` with `scipy.beta.ppf(0.10, 8.0, 2.0)` using `==`, but the module computes beta = (1 - 0.8) * 10 = 1.9999999999999996, so the two values differ by 1.1e-16 (0.6316376362100744 against 0.6316376362100743). A diagnosis script printed those numbers and showed the module's value equal to the first-round value on the same floats; the check was then replaced by the 22-of-22 comparison above and the probe re-run clean. The probe output:

```
PASS all 23 shipped rows: p10 finite and within [0, 1]
PASS all shipped rows: p10 <= p
PASS predict() output of every shipped row is strict JSON (allow_nan=False)
PASS no shipped row is left with a non-finite p10  []
PASS AskUser.right fresh: p == 1.0, p10 == 1.0, n == N0, known False  {'p': 1.0, 'p10': 1.0, 'n': 10.0, 'cost_s': 30.0, 'known': False}
PASS after a success update: p10 still 1.0, known True, n == N0 + 1  {'p': 1.0, 'p10': 1.0, 'n': 11.0, 'cost_s': 30.0, 'known': True}
PASS after the first failure (Beta(11, 1)): p10 is scipy's quantile, finite and below 1  p10=0.811131 scipy=0.811131 p=0.916667
PASS _p10(10, 0) == 1.0
PASS _p10(0, 10) == 0.0
PASS _p10(7.5, 2.5) equals the direct scipy call exactly
PASS all 22 interior shipped rows: p10 bit-identical to the first-round expression on the same a, b
PASS _p10 returns a plain float
PASS synthetic prior 0.0: p == 0.0 and p10 == 0.0  {'p': 0.0, 'p10': 0.0, 'n': 10.0, 'cost_s': 1.0, 'known': False}

RESULT: ALL FIX CHECKS PASSED (13/13)
```

- Scope: still exactly the three files; nothing else was edited. Test output pristine apart from the five known warnings.

### Concerns after the fix round

Concern 1 is closed by R-3. Concern 2 (the version hash omits the priors file) is ruled R-4 by the controller and applied to Task 10's text; nothing remains for this task. Concerns 3 and 4 of Section 5 (the substring "True" in entry-key strings, and a zero-weight update creating an entry; the "concern 3" of my short hand-back) are noted by the controller for the later tasks' dispatches and stay as written; concern 5 (the entry fields of spec Section 5 that the brief does not store) is unchanged and needs no ruling. None open on this task.

## Fix round 1 (review finding, ruling R-5)

The two earlier rounds above stay as written. This section supersedes the module's line count and sha1[:12] (now 91 lines, `8a15027f5ff7`), the test file's (now 97 lines, 9 tests, `cadf9a52e7dc`), the fast-suite count (now 242 passed, 51 skipped) and concern 3 of Section 5 (closed). The priors file did not change (`c2641e944a85`). The snapshot `task-2` was not touched; this round is the new snapshot `task-2-fix1`.

### Why

The reviewer's finding (Important, plan-mandated): the saved table cannot pass the truth guard. `key()` renders condition values with `f"{k}={v}"`, so the shipped rows with `"all_visible": true` give entry keys such as `VerifyMarked.right|all_visible=True,n_cands=2`; `to_dict` used those strings as dict keys; `_guard_names` matches "true" as a case-insensitive substring of any key and `guard_record` recurses over dict keys; global-constraints.md line 2 requires every agent-visible dict to pass the guard before it is written. So the store's write would raise after the first episode with a VerifyMarked action.

I had recorded this very condition in the first round as concern 3 and called it a latent trap, because Task 3's `save_table` did not guard the table at that time. That label was too lenient: the global constraint applies to the saved table whether or not a brief calls the guard, and the controller has since added `guard_record(rec, "table")` to Task 3's `save_table` (brief saved 18:57:23). The reviewer's reading is right.

Evidence of the defect on the pre-fix module (a scratchpad script that uses Task 3's `guard_record` definition and the `{**table.to_dict(), "environment_id": ...}` record that `save_table` writes; run while the module was still the R-3 version):

```
entries is a dict with keys ['VerifyMarked.right|all_visible=True,n_cands=2']
guard_record(saved table): REFUSES -> truth-derived capability table are not allowed in the learner's input: ['VerifyMarked.right|all_visible=True,n_cands=2']
```

### What changed

The brief was amended (saved 18:57:23). I re-read it and diffed its three code blocks (module: lines 158-248, tests: lines 17-113, priors: lines 108-136 became 124-152) against my files before editing. The only differences were the two the ruling names; the priors block was unchanged. Both edited files were then replaced by the amended blocks, and `diff` of each against its block prints nothing. The brief's Step 6 text still reads `snap.sh task-2`; I followed the dispatch message instead (new label, `task-2` kept), see the snapshot paragraph below.

1. `pilot/cap_pilot/agent/capability.py` (89 to 91 lines): `to_dict` returns `entries` as a list of records `{"key": k, **v}`, with a docstring that says why; `from_dict` rebuilds the in-memory dict from the records. `key()`, the in-memory `self.entries` dict, `prior_for`, `predict`, `update` and `cost` are unchanged. The whole change (`diff` of the R-3 module against the fixed one):

```
84c84,86
<         return {"version": self.version, "n0": N0, "entries": self.entries, "priors": self.priors}
---
>         """JSON form. `entries` is a list of records with the key as a value, never as a dict key: the truth guard's substring rule would reject a
>         key such as 'VerifyMarked.right|all_visible=True,n_cands=2', and the store guards every file it writes."""
>         return {"version": self.version, "n0": N0, "entries": [{"key": k, **v} for k, v in self.entries.items()], "priors": self.priors}
88c90
<         t = cls(d["priors"], d["version"]); t.entries = {k: dict(v) for k, v in d["entries"].items()}
---
>         t = cls(d["priors"], d["version"]); t.entries = {e["key"]: {k: v for k, v in e.items() if k != "key"} for e in d["entries"]}
```

2. `pilot/tests/test_agent_capability.py` (81 to 97 lines, 8 to 9 tests): the new test, appended after `test_boundary_prior_has_a_finite_p10`:

```


def test_to_dict_entries_are_records_that_pass_the_truth_guard():
    from cap_pilot.amodal import _guard_names
    t = _table(); t.update("VerifyMarked.right", {"n_cands": "2", "all_visible": True}, True, 0.8)
    d = t.to_dict()
    assert isinstance(d["entries"], list) and d["entries"][0]["key"] == "VerifyMarked.right|all_visible=True,n_cands=2"
    def keys(x):
        if isinstance(x, dict):
            for k, v in x.items():
                yield k; yield from keys(v)
        elif isinstance(x, list):
            for v in x:
                yield from keys(v)
    _guard_names(list(keys(d)), "table keys")                      # the key string lives in a value, so the guard passes
    assert CapabilityTable.from_dict(json.loads(json.dumps(d))).entries == t.entries
```

### Covering tests

- `test_to_dict_entries_are_records_that_pass_the_truth_guard` (new). After one `VerifyMarked.right` update with `all_visible: True`: (a) `to_dict()["entries"]` is a list and its first record has `key == "VerifyMarked.right|all_visible=True,n_cands=2"`; (b) every dict key at every nesting level of `to_dict()`, the nested `priors` dict included, passes `cap_pilot.amodal._guard_names`; (c) `from_dict(json.loads(json.dumps(d))).entries == t.entries`.
- `test_round_trip_and_read_only` (existing, unchanged, still passing): a round trip of an `ObserveView.available` entry gives an equal `predict` and the same `version`, and an update on a read-only table raises `CapabilityReadOnly`.
- `test_key_is_order_independent` (existing, unchanged, still passing): the key strings, which now sit in record values, keep their format (`R.x|a=1,b=2`).
- Not covered by the suite: Task 3's `save_table` does not exist yet, so nothing in the suite writes the file. The scratchpad probe below emulates it.

### TDD evidence (commands run from the repository root)

RED: the new test was added first, the module was still the R-3 version. Command: `pilot/run.sh pytest tests/test_agent_capability.py -q`. Exit code 1. The failure is the shape: `to_dict()["entries"]` is a dict keyed by the key string, so the test's first assertion fails before it reaches the guard line (the guard refusal itself is the script output in "Why"). The other eight tests pass.

```
........F                                                                [100%]
=================================== FAILURES ===================================
__________ test_to_dict_entries_are_records_that_pass_the_truth_guard __________

    def test_to_dict_entries_are_records_that_pass_the_truth_guard():
        from cap_pilot.amodal import _guard_names
        t = _table(); t.update("VerifyMarked.right", {"n_cands": "2", "all_visible": True}, True, 0.8)
        d = t.to_dict()
>       assert isinstance(d["entries"], list) and d["entries"][0]["key"] == "VerifyMarked.right|all_visible=True,n_cands=2"
E       AssertionError: assert (False)
E        +  where False = isinstance({'VerifyMarked.right|all_visible=True,n_cands=2': {'alpha': 9.8, 'beta': 0.9999999999999998, 'n': 10.8, 'updated': '2026-10-03 18:58:24'}}, list)

tests/test_agent_capability.py:88: AssertionError
=========================== short test summary info ============================
FAILED tests/test_agent_capability.py::test_to_dict_entries_are_records_that_pass_the_truth_guard
1 failed, 8 passed in 0.34s
```

GREEN: the module replaced by the amended block. Command: `pilot/run.sh pytest tests/test_agent_capability.py -q`

```
.........                                                                [100%]
9 passed in 0.29s
```

Command: `pilot/run.sh pytest tests/test_agent_capability.py -v`

```
============================= test session starts ==============================
platform linux -- Python 3.12.13, pytest-9.1.1, pluggy-1.6.0 -- /data/home/yanzezhang/Documents/RoboticAgent/ASPIRE/aspire/sim/.venv-libero/bin/python
cachedir: .pytest_cache
rootdir: /data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot
configfile: pytest.ini
collecting ... collected 9 items

tests/test_agent_capability.py::test_priors_file_has_every_routine_and_spec_values PASSED [ 11%]
tests/test_agent_capability.py::test_priors_file_has_no_equal_length_rows_that_can_both_match PASSED [ 22%]
tests/test_agent_capability.py::test_predict_unknown_key_uses_default_prior PASSED [ 33%]
tests/test_agent_capability.py::test_most_specific_prior_wins PASSED     [ 44%]
tests/test_agent_capability.py::test_update_is_weighted_and_moves_the_mean PASSED [ 55%]
tests/test_agent_capability.py::test_round_trip_and_read_only PASSED     [ 66%]
tests/test_agent_capability.py::test_key_is_order_independent PASSED     [ 77%]
tests/test_agent_capability.py::test_boundary_prior_has_a_finite_p10 PASSED [ 88%]
tests/test_agent_capability.py::test_to_dict_entries_are_records_that_pass_the_truth_guard PASSED [100%]

============================== 9 passed in 0.29s ===============================
```

Fast suite, run once. Command: `( time pilot/run.sh pytest tests -q )`. Count line: **242 passed, 51 skipped, 5 warnings in 43.66s**, which is the 241 passed of the R-3 round plus the one new test (233 before the task plus 9). The same five pre-existing DeprecationWarnings, none from the new code. Full output:

```
............................................................ssss........ [ 24%]
..................s....................................sssssssssssssssss [ 49%]
s...............................sss..................................... [ 73%]
..............................sss....ss......s.ssssssssssssss..sssss.... [ 98%]
.....                                                                    [100%]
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
242 passed, 51 skipped, 5 warnings in 43.66s

real	0m45.179s
user	0m59.350s
sys	0m3.231s
```

Snapshot. Command: `bash .superpowers/sdd/2026-10-03-agent-v1/snap.sh task-2-fix1` (the new label the dispatch message names; the brief's Step 6 text still says `task-2`). The tree hash of `snapshots/task-2` (sha1 of the sorted per-file sha1 list) is `0b3efd3e8273` before and after, so it was not replaced. `cmp` shows the three Task 2 files in `task-2-fix1` identical to the repository files, and `diff -rq` of `task-2-fix1` against the repository trees `snap.sh` copies prints nothing. The re-review diff (`task-2` against `task-2-fix1`) lists three files: `capability.py` (the two changed lines above), the test file (the one appended test) and the spec file. The spec differs on three lines (62, 73, 78) because of the controller's alignment of spec Sections 1 and 2, saved 18:57:23, before my first write of this round (18:58:23); I did not edit it. Its line 78 records this design ("The table file stores the entries as a list of records so that it passes the truth guard like every other agent-visible file") and the entry fields (`key, alpha, beta, n, updated`; cost per routine, version per table, the verifier as the update's weight), which settles my first-round concern 5.

### Self-review of the fix

- Scope of the change: only `to_dict` and `from_dict`. The in-memory structure and every other method are untouched, and the eight earlier tests pass without any edit.
- A scratchpad probe (19 checks, all pass) built a table with an entry for every shipped row plus extra keys with boolean False, `None` and a second boolean condition (26 entries, 4 of whose key strings contain "True"), and wrapped `to_dict()` the way Task 3's `save_table` does. Results: the 4 key strings used as dict keys are refused by the guard (the reviewer's finding), while the saved record passes `guard_record` at every nesting level; `entries` is a list of 26 records, each with exactly `{key, alpha, beta, n, updated}`, in insertion order, with the key strings unchanged; `json.dumps(saved, allow_nan=False)` works; the round trip returns equal entries (26 of 26), the same order, the same version and priors, `read_only` False, and `environment_id` ignored; `predict` is equal on 7 probed keys, and an update after loading gives the same `p_after` as on the original; `from_dict` copies (changing the loaded table leaves the source records alone) and `to_dict` returns fresh records (changing one leaves the table alone; `priors` is still the live dict, as before); `predict` and `update` result dicts pass the guard; an empty table gives `[]` and round trips; a record's extra fields are kept and only `key` is removed. Output:

```
PASS the table holds 26 entries, 4 of them with 'true' in the key string
PASS as DICT KEYS those strings would be refused by the guard (the reviewer's finding)
PASS the saved table (to_dict + environment_id) passes guard_record at every nesting level
PASS to_dict()['entries'] is a list of 26 records
PASS each record has exactly {key, alpha, beta, n, updated}
PASS the record keys are the in-memory keys, in insertion order
PASS the key strings sit in values and are unchanged
PASS to_dict keys == {version, n0, entries, priors}
PASS strict JSON: json.dumps(saved, allow_nan=False) works
PASS round trip: entries equal the in-memory dict (26 entries)
PASS round trip keeps the order of the entries
PASS round trip keeps the version, the priors and read_only False; environment_id ignored
PASS round trip: predict equal on 7 probed keys
PASS an update after loading gives the same p_after as on the original
PASS from_dict copies: changing the loaded table leaves the source records alone
PASS to_dict returns fresh records: changing one leaves the table alone
PASS predict() and update() result dicts pass guard_record (field names only)
PASS empty table: entries == [] and it round trips to an empty dict
PASS a record's extra fields are kept and the key field is removed

RESULT: ALL FIX-1 CHECKS PASSED (19/19)
```

- The earlier probes were re-run on the fixed module: the 31 Produces-block checks pass (31/31) and the R-3 probe passes (13/13). Two checks of the 31-check probe had assumed the dict form of `entries` (an aliasing check that called `.values()`, and an observation that guarded the entry keys), so I changed them to the record form; they test the same properties (no aliasing, the guard result), and the observation now reads "guard passes over every nested dict key of to_dict()".
- Consumers (briefs 3 to 12): Task 3's `save_table` (amended 18:57:23) builds `rec = {**table.to_dict(), "environment_id": ...}`, runs `guard_record(rec, "table")` and then `json.dump`; `load_table` calls `from_dict(json.load(...))`. Both work with the record form, which is the form the probe wrote and read. No brief reads the saved table's `entries` as a dict (the one `["entries"]` hit is Task 7 slicing the priors file's rows).
- Format change: a table file written in the earlier dict form would not load (`from_dict` expects records). No such file exists (no code has written one; Task 3 is not built), so no migration is needed.
- Scope: two files edited (`capability.py`, `test_agent_capability.py`); no pinned pilot module touched; test output pristine apart from the five known warnings.

### Concerns after fix round 1

Concern 3 of Section 5 is closed by R-5, and concern 5 is settled by the controller's spec alignment. Concern 4 (a zero-weight update creates an entry) is unchanged and harmless while Task 9 calls `update` only for `weight > 0`. One suggestion for Task 3's dispatch, not a defect in this task: Task 3's `save_table` test (brief line 76) updates `Act.success` with `{"shape_bin": "medium"}`, a key with no boolean, so it would not catch a regression of this fix; an update such as `t.update("VerifyMarked.right", {"n_cands": "2", "all_visible": True}, True, 1.0)` before `s.save_table(t)` would. None open on this task.
