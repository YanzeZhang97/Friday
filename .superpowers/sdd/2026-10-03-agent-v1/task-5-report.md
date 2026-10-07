# Task 5 report: Verdicts (`agent/verify.py`)

Status: DONE_WITH_CONCERNS. The implementation is the brief's code, byte for byte; the two concerns are plan-level observations and block nothing.
Snapshot taken: `task-5` (`.superpowers/sdd/2026-10-03-agent-v1/snapshots/task-5`). Base for the review diff: `task-4`.

## What I implemented

Two new files, both transcribed from the brief and checked by extracting the brief's two code blocks with `awk` and running `diff` against the files (no output from `diff` in either case):

- `pilot/cap_pilot/agent/verify.py` (57 lines): `WEIGHTS`, `Evidence` (dataclass; `.reliability` is a property that looks the kind up in `WEIGHTS` at call time; `.to_dict()`), `Verdict` (dataclass; `.to_dict()`), `verdict_from(evidence, postcondition)` for `"placed"` and `"identity"`. The module imports only `__future__` and `dataclasses`, so it cannot see the decision that produced the evidence (spec Section 3.8).
- `pilot/tests/test_agent_verify.py` (59 lines): the brief's nine tests.

The brief and the notes do not contradict each other, and the brief's code and tests agree: all nine tests passed on the first run with the brief's code. I changed no behaviour and no value (weights: physical 1.0, human 1.0, agreement 0.8, wrist yes/no 0.5, agent-camera yes/no 0.0).

## TDD evidence

### RED (Step 2), before `verify.py` existed

Command: `pilot/run.sh pytest tests/test_agent_verify.py -q` (run from the repository root)

```

==================================== ERRORS ====================================
_________________ ERROR collecting tests/test_agent_verify.py __________________
ImportError while importing test module '/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/tests/test_agent_verify.py'.
Hint: make sure your test modules/packages have valid Python names.
Traceback:
../../../../.local/share/uv/python/cpython-3.12.13-linux-x86_64-gnu/lib/python3.12/importlib/__init__.py:90: in import_module
    return _bootstrap._gcd_import(name[level:], package, level)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
tests/test_agent_verify.py:3: in <module>
    from cap_pilot.agent.verify import Evidence, Verdict, verdict_from, WEIGHTS
E   ModuleNotFoundError: No module named 'cap_pilot.agent.verify'
=========================== short test summary info ============================
ERROR tests/test_agent_verify.py
!!!!!!!!!!!!!!!!!!!! Interrupted: 1 error during collection !!!!!!!!!!!!!!!!!!!!
1 error in 0.06s
```

The failure is the one the brief expects: `ModuleNotFoundError: No module named 'cap_pilot.agent.verify'`, raised at collection (exit code 2, 1 error, 0 tests run).

### GREEN (Step 4), after `verify.py` was written

Command: `pilot/run.sh pytest tests/test_agent_verify.py -q`

```
.........                                                                [100%]
9 passed in 0.29s
```

9 passed, the count the brief names. The run printed no warnings.

### Fast suite, run once

Command: `pilot/run.sh pytest tests -q` (expected 257 passed, 51 skipped before my tests, so 266 passed, 51 skipped after)

```
........................................................................ [ 22%]
............ssss..........................s............................. [ 45%]
.......ssssssssssssssssss...............................sss............. [ 68%]
......................................................sss....ss......s.s [ 90%]
sssssssssssss..sssss.........                                            [100%]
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
266 passed, 51 skipped, 5 warnings in 42.83s
```

Count line: `266 passed, 51 skipped, 5 warnings in 42.83s` (257 + 9 = 266). The five warnings are the pre-existing DeprecationWarnings (three from robosuite `__init__.py` lines 7 to 9, two from pyroki `_solve_ik_vel_cost.py` and `typing_extensions.py`); none comes from the new files.

### Snapshot (Step 5)

Command: `bash .superpowers/sdd/2026-10-03-agent-v1/snap.sh task-5` printed `/data/home/yanzezhang/Documents/RoboticAgent/Friday/.superpowers/sdd/2026-10-03-agent-v1/snapshots/task-5`. One snapshot only. `diff -rq` of `snapshots/task-4/pilot` against `snapshots/task-5/pilot` lists exactly the two new files; the snapshot copies are identical to the live files.

## Files changed

- Created: `/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/cap_pilot/agent/verify.py`
- Created: `/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/tests/test_agent_verify.py`
- Nothing else in the repository. `diff -rq -x __pycache__` of the live `pilot/` tree against `snapshots/task-4` shows only these two files. `docs/superpowers/specs/2026-10-03-agent-v1-design.md` differs from the `task-4` snapshot, but that edit is the controller's Task 4 spec alignment (3.4 visibility sentence; file mtime 20:00:21, 26 s before my first write at 20:00:47); I did not touch `docs/`.
- Scratch files (outside the repository, in the session scratchpad): the extracted brief blocks, the captured test outputs, `selfcheck_verify.py` and `guardcheck.py`. None is in the repository or the snapshot.

## Self-review

1. Produces block, name by name (checked with `inspect` and `dataclasses.fields` in a throwaway script): `WEIGHTS` equals the five spec values; `Evidence(kind: str, payload: dict = <factory>)` with fields `kind`, `payload`, a `reliability` property and `to_dict()`; `Verdict(outcome: str, evidence: list, weight: float, reason: str = "")` with `to_dict()`; `verdict_from(evidence: list, postcondition: str) -> Verdict`. Both dataclasses are not frozen, which Task 9 needs (it assigns `verdict.outcome` and appends to `verdict.reason`).
2. Blind to the decision: the module's only imports are `from __future__ import annotations` and `from dataclasses import dataclass, field` (AST scan).
3. Truth rule: all 16 keys the module and its known producers emit (`outcome evidence weight reason kind payload reliability placed closed_on_nothing held_after_lift failure_stage answer raw camera candidate status`) pass `cap_pilot.amodal._guard_names` (forbidden tokens `true`, `truth`, `err`). The Task 5 test guards the verdict dict through `guard_record`, which checks dict keys only; reason strings are values.
4. JSON safety: the test round-trips the verdict through `json`. In Task 8's `physical_evidence`, `placed` and `closed_on_nothing` are cast with `bool(...)`; `held_after_lift` is copied from `contact`, and `primitive.py` lines 399 and 508 set it only as `False` or `bool(...)`, so it is a Python bool, not a numpy bool (`failure_stage` is a string or None).
5. Downstream use, read from the briefs of Tasks 8, 9, 10 and 12 (not yet implemented, so this is a reading of their code, not a run): Task 8 builds `Evidence("vlm_yesno_wrist" | "vlm_yesno_agent", {"answer": ...})` and `Evidence("physical", {"placed", "closed_on_nothing", "held_after_lift", "failure_stage"})`, the keys `verdict_from` reads; Task 9 calls `verdict_from(evidence, "placed")` and then sets `outcome` and extends `reason`; Task 10 reads and assigns `V.WEIGHTS["vlm_yesno_wrist"]`; Task 12 reads `verdict.evidence[*].kind == "vlm_yesno_wrist"` from the serialised dict.
6. The driver's `WEIGHTS` override works (throwaway script): `verify.WEIGHTS` is the same dict object as the imported `WEIGHTS`; after `WEIGHTS["vlm_yesno_wrist"] = 0.7`, a wrist "no" on a placed object gives `ambiguous` with weight 0.7 and `Evidence.to_dict()["reliability"]` is 0.7; after setting 0.0 the same evidence gives `success` with weight 1.0 (the `reliability > 0` test); the original 0.5 was restored.
7. No extra files, no extra modules; test output has no warnings beyond the five pre-existing ones.

### Behaviour of the brief's code beyond its nine tests

Measured once in a throwaway script (n = 1 call per row; not added to the repository, since the brief fixes the test file):

| Input | Result |
|---|---|
| `verdict_from([], "placed")` | ambiguous, weight 0.0, reason "no physical evidence" |
| placed + wrist "yes" | success, 1.0 |
| placed + wrist "no" + agent "no" | ambiguous, 0.5 (the agent camera is excluded by `reliability > 0`) |
| placed + human "cannot tell" | success, 1.0 (a human answer other than yes/no is ignored and the physical branch decides) |
| two human items "no" then "yes"; two physical items (failed, then placed) | success in both (the last item of the kind wins; for agreement items the code reads `agree[-1]` the same way, read from the code and not run) |
| agreement "confirmed" + human "no", postcondition "identity" | failure, 1.0, reason "human:no" (a human answer is read before the postcondition) |
| agreement "confirmed" / "contested" / none, "identity" | success 0.8 / ambiguous 0.8 / ambiguous 0.0 |
| unknown postcondition | `ValueError` |
| `Evidence("bogus", {}).reliability`, and an unknown `vlm_yesno_*` kind with answer "no" inside `verdict_from` | `KeyError` (fails loudly) |
| `Evidence.to_dict()` | copies the payload one level deep; a nested list stays shared with the live evidence (all current payload values are scalars) |

## Concerns (plan-level, none blocks this task)

1. The `"identity"` branch and the 0.8 agreement weight have no caller in the plan as written. In the briefs of Tasks 6 to 12 nothing constructs `Evidence("agreement", ...)` and nothing calls `verdict_from(..., "identity")`; the only calls are Task 9's two `verdict_from(evidence, "placed")` (brief lines 431 and 433), and the resolution routines' table updates there (`for routine, cond in pending: upd(...)`) use the Act verdict's weight. The branch is specified (spec Sections 3.8 and 5, the Produces block), implemented and tested here, but no v1 run exercises it. For the controller to note for the final review.
2. Spec Section 2 (line 79) lists the evidence kinds as `{physical, agreement, vlm_yesno, human}`, one `vlm_yesno` kind; the brief, the Global Constraints and Tasks 8 to 12 use two kinds, `vlm_yesno_wrist` and `vlm_yesno_agent`, because the camera class sets the weight (0.5 and 0.0). I followed the brief; the spec line could be aligned by the controller.

---

## Fix round 1 (controller ruling R-15: identity weight)

Status after this round: DONE_WITH_CONCERNS (observations only; the code and tests are the amended brief's blocks, byte for byte). Snapshot taken: `task-5-fix1` (`.superpowers/sdd/2026-10-03-agent-v1/snapshots/task-5-fix1`); `task-5` was not replaced.

Why: every `placed` success had weight 1.0, so the loop's raised threshold (success only with weight >= 0.9) could never fire, and identity claims were booked at the physical weight. The amended brief adds an identity weight next to the outcome weight.

### What changed

Against the `task-5` snapshot (a `diff -rq` of `snapshots/task-5/pilot` and `snapshots/task-5-fix1/pilot` lists exactly these two files):

- `pilot/cap_pilot/agent/verify.py` (57 to 77 lines):
  - `Verdict` gains a fifth field `identity_weight: float = 0.0` (after `reason`); `to_dict` adds `"identity_weight"` (cast to float).
  - New `identity_weight(evidence) -> float`, placed between `Verdict` and `verdict_from`: the maximum reliability over a human "yes", an agreement item with status "confirmed" and a yes/no "yes"; 0.0 when there is none. The agent camera's weight is 0, so its "yes" contributes 0.0; a physical item contributes nothing.
  - `verdict_from` computes `iw = identity_weight(evidence)` first and passes it as the fifth argument of all eight `Verdict(...)` returns; it gains the brief's docstring. Which outcome and which `weight` it returns is unchanged.
- `pilot/tests/test_agent_verify.py` (59 to 68 lines, 9 to 10 tests): the import line adds `identity_weight`; the new `test_identity_weight_tracks_the_strongest_identity_witness` sits before `test_verdict_to_dict_is_json_safe_and_guarded`; that last test's key set now includes `"identity_weight"`. The other eight tests are unchanged.

Both files were installed by copying the brief's two code blocks (extracted with `awk`) and `diff`ed against the blocks: identical.

Three places where the amended brief's text and my instructions differ, and what I did:
- Step 5 of the brief still says `snap.sh task-5`. I used the label from the coordinator's message, `task-5-fix1`, and left `task-5` alone (sha1 of both `task-5` files checked before and after the snapshot: unchanged).
- Step 2 of the brief still says "FAIL with `ModuleNotFoundError`". In this round the module exists, so the failure is `ImportError: cannot import name 'identity_weight'` (below).
- The Produces line for `Verdict` still lists four fields; the code block and the tests have the fifth.

### RED (Step 2): amended tests against the round-0 `verify.py`

Command: `pilot/run.sh pytest tests/test_agent_verify.py -q`

```

==================================== ERRORS ====================================
_________________ ERROR collecting tests/test_agent_verify.py __________________
ImportError while importing test module '/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/tests/test_agent_verify.py'.
Hint: make sure your test modules/packages have valid Python names.
Traceback:
../../../../.local/share/uv/python/cpython-3.12.13-linux-x86_64-gnu/lib/python3.12/importlib/__init__.py:90: in import_module
    return _bootstrap._gcd_import(name[level:], package, level)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
tests/test_agent_verify.py:3: in <module>
    from cap_pilot.agent.verify import Evidence, Verdict, verdict_from, identity_weight, WEIGHTS
E   ImportError: cannot import name 'identity_weight' from 'cap_pilot.agent.verify' (/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/cap_pilot/agent/verify.py)
=========================== short test summary info ============================
ERROR tests/test_agent_verify.py
!!!!!!!!!!!!!!!!!!!! Interrupted: 1 error during collection !!!!!!!!!!!!!!!!!!!!
1 error in 0.06s
```

The import of the new name fails at collection, so no single test is reported. To see each new or changed assertion fail for its own reason, I ran the amended test file in-process against the round-0 `verify.py` plus a stub `identity_weight` that only satisfies the import (scratch runner in the session scratchpad; nothing written to the repository).

Command: `pilot/run.sh python <scratchpad>/red_fine.py`

```
pytest rc = 1 | passed 8 | not passed: ['test_identity_weight_tracks_the_strongest_identity_witness', 'test_verdict_to_dict_is_json_safe_and_guarded']
........FF                                                               [100%]
=================================== FAILURES ===================================
__________ test_identity_weight_tracks_the_strongest_identity_witness __________
tests/test_agent_verify.py:53: in test_identity_weight_tracks_the_strongest_identity_witness
    assert verdict_from([_phys(True)], "placed").identity_weight == 0.0                       # a placement says nothing about identity
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E   AttributeError: 'Verdict' object has no attribute 'identity_weight'
________________ test_verdict_to_dict_is_json_safe_and_guarded _________________
tests/test_agent_verify.py:67: in test_verdict_to_dict_is_json_safe_and_guarded
    assert back == d and set(back) == {"outcome", "evidence", "weight", "reason", "identity_weight"} and [e["kind"] for e in back["evidence"]] == ["physical", "vlm_yesno_agent"]
E   AssertionError: assert ({'outcome': '...on': 'placed'} == {'outcome': '...on': 'placed'}
E     
E     Omitting 4 identical items, use -vv to show
E     Use -v to get more diff and {'evidence', ...on', 'weight'} == {'evidence', ...on', 'weight'}
E     
E     Extra items in the right set:
E     'identity_weight'
E     Use -v to get more diff)
=========================== short test summary info ============================
FAILED tests/test_agent_verify.py::test_identity_weight_tracks_the_strongest_identity_witness
FAILED tests/test_agent_verify.py::test_verdict_to_dict_is_json_safe_and_guarded
2 failed, 8 passed in 0.28s

```

The new test fails with `AttributeError: 'Verdict' object has no attribute 'identity_weight'`; the changed last test fails because the key set lacks `identity_weight`; the other eight tests pass, since their behaviour did not change.

### GREEN (Step 4)

Command: `pilot/run.sh pytest tests/test_agent_verify.py -q`

```
..........                                                               [100%]
10 passed in 0.27s
```

10 passed, the count the amended brief names; no warnings.

### Fast suite, once

Command: `pilot/run.sh pytest tests -q` (expected 257 passed, 51 skipped before the Task 5 tests, so 267 passed, 51 skipped with ten)

```
........................................................................ [ 22%]
.............ssss..........................s............................ [ 45%]
........ssssssssssssssssss...............................sss............ [ 67%]
.......................................................sss....ss......s. [ 90%]
ssssssssssssss..sssss.........                                           [100%]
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
267 passed, 51 skipped, 5 warnings in 42.72s
```

Count line: `267 passed, 51 skipped, 5 warnings in 42.72s`. The five warnings are the same pre-existing DeprecationWarnings as in round 0 (robosuite `__init__.py` lines 7 to 9, pyroki `_solve_ik_vel_cost.py`, `typing_extensions.py`).

### Snapshot

Command: `bash .superpowers/sdd/2026-10-03-agent-v1/snap.sh task-5-fix1` printed `/data/home/yanzezhang/Documents/RoboticAgent/Friday/.superpowers/sdd/2026-10-03-agent-v1/snapshots/task-5-fix1`. The snapshot copies of the two files are identical to the live files.

### Covering tests

Which test covers which part of the change, measured by a mutation check in a scratch script (not in the repository): 17 variants of the new `verify.py`, each breaking one thing, each run once against the unchanged test file; plus one unmutated control (10 of 10 pass). "CAUGHT" means at least one test fails. Command: `pilot/run.sh python <scratchpad>/mutants.py`.

```
control (unmutated)                                            rc=0 passed=10/10 failed=[]
A1 to_dict drops identity_weight                               CAUGHT   ['identity_weight_tracks_the_strongest_identity_witness', 'verdict_to_dict_is_json_safe_and_guarded']
A2 identity_weight ignores a human yes                         CAUGHT   ['identity_weight_tracks_the_strongest_identity_witness']
A3 identity_weight ignores agreement confirmed                 CAUGHT   ['identity_weight_tracks_the_strongest_identity_witness']
A4 identity_weight counts agreement of any status              CAUGHT   ['identity_weight_tracks_the_strongest_identity_witness']
A5 identity_weight ignores a yes/no yes                        CAUGHT   ['identity_weight_tracks_the_strongest_identity_witness']
A6 identity_weight counts a yes/no NO as a witness             SURVIVED []
A7 identity_weight counts a human NO as a witness              SURVIVED []
A8 identity_weight counts physical evidence (pre-fix semantics) CAUGHT   ['identity_weight_tracks_the_strongest_identity_witness']
A9 identity_weight ignores reliability (any witness 1.0)       CAUGHT   ['identity_weight_tracks_the_strongest_identity_witness']
B1 verdict_from site 1 (human yes/no) drops iw                 CAUGHT   ['identity_weight_tracks_the_strongest_identity_witness']
B2 site 2 (placed, no physical evidence) drops iw              SURVIVED []
B3 site 3 (closed_on_nothing) drops iw                         SURVIVED []
B4 site 4 (not placed) drops iw                                SURVIVED []
B5 site 5 (placed, close camera says no) drops iw              SURVIVED []
B6 site 6 (placed success) drops iw                            CAUGHT   ['identity_weight_tracks_the_strongest_identity_witness']
B7 site 7 (identity confirmed) drops iw                        SURVIVED []
B8 site 8 (identity not confirmed) drops iw                    SURVIVED []
```

Reading of the table (n = 1 run per variant):

- The field and `to_dict` (A1): caught by `test_verdict_to_dict_is_json_safe_and_guarded` (key set) and by the last assertion of the new test (`to_dict()["identity_weight"]`).
- The function's value rules (A2 to A5, A8, A9: human yes, agreement confirmed and only confirmed, wrist yes, physical evidence is not a witness, the reliability and not a constant is used): all caught by the new test; the agent camera's "yes" at 0.0 is asserted on its own line.
- Passing `iw` into the returns: the human return (B1) and the placed-success return (B6) are caught; those are the two returns the new test reaches.
- Not asserted by the brief's tests (variants that survived, so a future edit could break them unnoticed): a "no" answer counted as a witness (A6 yes/no, A7 human), and the `identity_weight` carried by the other six returns (B2 to B5 failure and ambiguous placed results, B7 and B8 the `identity` postcondition). The code as written is correct on all of these (see the measured rows below); the gap is in the tests, which the brief fixes, so I added nothing.

### Self-review and measured behaviour

1. Names: `Verdict(outcome, evidence, weight, reason='', identity_weight=0.0)`, not frozen; `identity_weight(evidence: list)` is a public module name next to `Evidence`, `Verdict`, `WEIGHTS`, `verdict_from`. A `Verdict` built with five positional arguments takes the fifth as the identity weight.
2. Consumers, read from the amended Task 9 brief (not yet implemented, so a reading and not a run): it appends `Evidence("agreement", {"status": status_before_act})`, compares `verdict.identity_weight` with `min_verdict_weight` for a raised success, books pending routines with `verdict.identity_weight` on a success, and matches `verdict.reason == "closed_on_nothing"` (the exact string `verdict_from` returns). Its `upd` helper returns without updating when `weight <= 0`, so a physical-only success (identity weight 0.0) reaches no table update.
3. The `WEIGHTS` override reaches `identity_weight`: with `WEIGHTS["vlm_yesno_wrist"]` at 0.7, 0.0 and 0.5, a placed object with a wrist "yes" gives identity weights 0.7, 0.0 and 0.5 (original value restored).
4. The identity weight is computed from the evidence whatever the outcome, so failure and ambiguous verdicts can carry a non-zero value. Measured (n = 1 call per row):

| Evidence (postcondition) | outcome | weight | identity_weight |
|---|---|---|---|
| physical placed + agreement confirmed + wrist "no" (placed) | ambiguous | 0.5 | 0.8 |
| physical not placed (lift) + agreement confirmed (placed) | failure | 1.0 | 0.8 |
| closed on nothing + agreement confirmed (placed) | failure | 1.0 | 0.8 |
| physical placed + human "no" (placed) | failure | 1.0 | 0.0 |
| physical placed + agreement confirmed + human "yes" (placed) | success | 1.0 | 1.0 |
| physical placed + wrist "yes" + agent "yes" (placed) | success | 1.0 | 0.5 |
| no evidence (placed) | ambiguous | 0.0 | 0.0 |
| agreement confirmed (identity) | success | 0.8 | 0.8 |
| agreement contested (identity) | ambiguous | 0.8 | 0.0 |
| agreement confirmed + human "no" (identity) | failure | 1.0 | 0.8 |

   The Task 9 brief reads `identity_weight` only on `success` verdicts, so no planned consumer reads the non-zero values on failures.
5. The raised threshold of 0.9 against these weights (measured identity weight of a placed outcome): physical only 0.0, with agreement confirmed 0.8, with a wrist "yes" 0.5, with a human "yes" 1.0. Only a human "yes" meets 0.9. This follows from the numbers in the brief and the ruling; I note it because it decides how often a raised-path step can count as a success.
6. Unchanged rules re-checked (throwaway script): no physical evidence gives ambiguous 0.0; a human answer other than yes/no is ignored; an unknown postcondition raises `ValueError`; an unknown `vlm_yesno_*` kind with answer "yes" raises `KeyError` inside `identity_weight`, as it already did for answer "no" inside `verdict_from`.
7. Truth rule: `identity_weight` contains none of the forbidden tokens (`true`, `truth`, `err`); `guard_record` on the verdict dict passes in the last test.
8. No extra files in the repository; only the two files above changed (scratch scripts and captured outputs are in the session scratchpad).

### Concerns after round 1 (none blocks)

1. Round 0 concern 2 (spec line 79 named one `vlm_yesno` kind) is resolved: the controller's spec edit (file time 20:05:53) now reads `vlm_yesno_wrist | vlm_yesno_agent`. The same line still lists `Verdict{outcome, evidence, weight}` and spec lines 154 to 155 still say "a `success` verdict whose weight is at least 0.9", while the code and the amended Task 9 compare `identity_weight`; the spec text does not name the new field yet.
2. Round 0 concern 1 narrows: the agreement item and its 0.8 weight now have a caller (Task 9 appends `Evidence("agreement", ...)` and `identity_weight` reads it). The `verdict_from(..., "identity")` branch still has no caller in the briefs of Tasks 6 to 12 (the only calls are `verdict_from(evidence, "placed")`).
3. Test gaps listed under "Covering tests" (a "no" answer as a witness; `identity_weight` on six of the eight returns). The brief fixes the test file, so they stay as they are unless the controller extends them.
4. The raised-threshold arithmetic in item 5 above: with 0.9, only a human "yes" clears it.
