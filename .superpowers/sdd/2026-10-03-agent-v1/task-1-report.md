# Task 1 report: Belief (`pilot/cap_pilot/agent/belief.py`)

Status: DONE_WITH_CONCERNS (the brief was followed verbatim, no deviation; the concerns in Section 5 are observations for the reviewer, none blocks Task 2).
Snapshot label: `task-1` (`.superpowers/sdd/2026-10-03-agent-v1/snapshots/task-1`).
Updated after the fix round (controller rulings R-1 and R-2): see the last section, "Fix round (pre-review)". It supersedes the line counts, the test count and concerns 1 and 2 below; the snapshot `task-1` was replaced. Final state: 15/15 in test_agent_belief.py, fast suite 233 passed, 51 skipped.

## 1. What I implemented

Two files, both byte-identical to the brief's code blocks. I extracted them mechanically from the brief (lines 23-175 for the tests, lines 186-409 for the module) instead of retyping, and `diff` of each file against its extracted block printed nothing.

- `pilot/cap_pilot/agent/belief.py` (224 lines): `STATUSES`, the seven constants (`GRIPPER_OPENING_M` 0.08, `RATIO_FACTOR` 2.0, `CLUSTER_EPS_M` 0.005, `CLUSTER_MIN_SHARE` 0.30, `DEPTH_GAP_M` 0.03, `ENV_EXTENT_FACTOR` 2.0, `ENV_EXTENT_INITIAL_M` 0.20), `shape_bin`, `ordered_extent`, the dataclasses `Witness`, `Candidate` (with `.xy` and `.to_dict()` without points), `ObjectBelief` (`add_candidate` with deduplication within `AGREE_M`, `vote`, `support`, `leader` with the live human pick first, `update_status`, `cands_for_marking`, `to_dict`), `SceneBelief` (`apply_duplicate_claims`, `clearance_bin` through `layouts.band_of`, `to_dict`), and `extent_flags` with its helpers `_two_clusters` (DBSCAN, imported lazily) and `_depth_gap`.
- `pilot/tests/test_agent_belief.py` (153 lines): the brief's 14 tests.

Imports are exactly those the brief names: `cap_pilot.observe.AGREE_M`, `cap_pilot.amodal.HD_EDGES`, `cap_pilot.layouts.band_of`, numpy, and sklearn's DBSCAN inside `_two_clusters`. Importing the module takes 0.13 s; the only heavy module already loaded is scipy (through `cap_pilot.observe`); sklearn is not loaded until an extent check runs on a cloud of at least 20 points.

## 2. TDD evidence (all commands run from the repository root)

### RED, before `belief.py` existed

Command: `pilot/run.sh pytest tests/test_agent_belief.py -q`

```

==================================== ERRORS ====================================
_________________ ERROR collecting tests/test_agent_belief.py __________________
ImportError while importing test module '/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/tests/test_agent_belief.py'.
Hint: make sure your test modules/packages have valid Python names.
Traceback:
../../../../.local/share/uv/python/cpython-3.12.13-linux-x86_64-gnu/lib/python3.12/importlib/__init__.py:90: in import_module
    return _bootstrap._gcd_import(name[level:], package, level)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
tests/test_agent_belief.py:3: in <module>
    from cap_pilot.agent.belief import (Candidate, ObjectBelief, SceneBelief, Witness, extent_flags, ordered_extent, shape_bin, STATUSES,
E   ModuleNotFoundError: No module named 'cap_pilot.agent.belief'
=========================== short test summary info ============================
ERROR tests/test_agent_belief.py
!!!!!!!!!!!!!!!!!!!! Interrupted: 1 error during collection !!!!!!!!!!!!!!!!!!!!
1 error in 0.15s
```

### GREEN, after `belief.py` was written

Command: `pilot/run.sh pytest tests/test_agent_belief.py -q`

```
..............                                                           [100%]
14 passed in 0.61s
```

Command: `pilot/run.sh pytest tests/test_agent_belief.py -v` (per-test list, tail)

```
platform linux -- Python 3.12.13, pytest-9.1.1, pluggy-1.6.0 -- /data/home/yanzezhang/Documents/RoboticAgent/ASPIRE/aspire/sim/.venv-libero/bin/python
cachedir: .pytest_cache
rootdir: /data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot
configfile: pytest.ini
collecting ... collected 14 items

tests/test_agent_belief.py::test_shape_bin_edges PASSED                  [  7%]
tests/test_agent_belief.py::test_ordered_extent_puts_the_vertical_side_last PASSED [ 14%]
tests/test_agent_belief.py::test_add_candidate_dedups_within_agree_m PASSED [ 21%]
tests/test_agent_belief.py::test_status_absent_on_no_candidates PASSED   [ 28%]
tests/test_agent_belief.py::test_status_rule_two_supporters_no_runner_up_is_confirmed PASSED [ 35%]
tests/test_agent_belief.py::test_status_rule_two_against_four_is_contested PASSED [ 42%]
tests/test_agent_belief.py::test_one_image_one_vote_recast_moves_not_adds PASSED [ 50%]
tests/test_agent_belief.py::test_human_confirms_and_refutes PASSED       [ 57%]
tests/test_agent_belief.py::test_human_pick_leads_without_votes PASSED   [ 64%]
tests/test_agent_belief.py::test_flagged_leader_is_contested_even_with_two_supporters PASSED [ 71%]
tests/test_agent_belief.py::test_extent_flags PASSED                     [ 78%]
tests/test_agent_belief.py::test_duplicate_claims_mark_both_contested PASSED [ 85%]
tests/test_agent_belief.py::test_clearance_bin_from_the_leaders PASSED   [ 92%]
tests/test_agent_belief.py::test_to_dict_passes_the_truth_guard_and_drops_points PASSED [100%]

============================== 14 passed in 0.56s ==============================
```

### Fast suite, run once

Command: `pilot/run.sh pytest tests -q` (43.7 s wall). Count line: **232 passed, 51 skipped, 5 warnings in 42.19s**, which is the baseline of 218 passed and 51 skipped plus the 14 new tests. The five warnings are the pre-existing DeprecationWarnings (three from `robosuite/__init__.py` lines 7-9, one from `pyroki_snippets/_solve_ik_vel_cost.py:22`, one from `typing_extensions.py:3004`); the new test file alone prints none. Full output:

```
..................................................ssss.................. [ 25%]
........s....................................ssssssssssssssssss......... [ 50%]
......................sss............................................... [ 76%]
....................sss....ss......s.ssssssssssssss..sssss.........      [100%]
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
232 passed, 51 skipped, 5 warnings in 42.19s
```

## 3. Files changed

Created (and nothing else; `diff -rq` of the source trees `snap.sh` copies, against `snapshots/base`, lists only these two, and `find` for files newer than the brief outside caches lists only these two):

- `/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/cap_pilot/agent/belief.py`
- `/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/tests/test_agent_belief.py`

No pinned pilot module was touched, no wrapper was needed. Python wrote the usual `__pycache__` directories, which `snap.sh` strips.

## 4. Self-review

Against the brief's Produces block (checked by a throwaway script in the session scratchpad, not added to the repository):

- Constants: all seven values equal the brief's, `STATUSES == ("confirmed", "contested", "unverified", "absent")`.
- Signatures: `shape_bin(hd)`, `ordered_extent(extent, R=None)`, `extent_flags(cand, other, env_p90, grasp_target, cam_xyz)`, `Witness(image_id, routine, camera, elevation_deg=None)`, `Candidate(id, center, extent, yaw, hd, shape_bin, camera, flags, points=None)`, `ObjectBelief(name, prompt, ...)`, `SceneBelief(environment_id, step, objects)`, and every listed method are present with the listed parameters.
- `ObjectBelief` has `.candidates .votes .witnesses .refuted .excluded .human .status .d_flag .name_class .pose` with the defaults the brief implies ("absent", False, "plain", None); `Candidate.xy` is a property returning `np.ndarray` of shape (2,); `Candidate.to_dict()` has no `points`.
- Extent convention: `ordered_extent([0.05, 0.20, 0.07])` gives `[0.20, 0.05, 0.07]`; `add_candidate` normalises any extent through it, so `Candidate.extent` is always a plain list `[hx, hy, hz]` with hx >= hy.
- Truth rule: `SceneBelief.to_dict()` is JSON-serialisable and passes `cap_pilot.amodal._guard_names` at every nesting level (the brief's test checks the top level of one object and one candidate only). No field name contains "true", "truth" or "err".
- Scope: two files, exactly the names the brief gives; test output pristine apart from the five known warnings; one snapshot, label `task-1`.

Code reading found nothing that contradicts the brief's tests or the spec's Section 2 status rule (confirmed = leader has at least 2 supporters and the runner-up has 0; the live human pick leads and confirms).

## 5. Concerns (observations on the brief's code; I changed nothing)

Each was reproduced with a throwaway probe (`probe_edges.py` in the session scratchpad).

1. `SceneBelief.apply_duplicate_claims(distinct_pairs)` accepts `distinct_pairs` and never reads it. Spec Section 3.3 says "D (...; with a distinctness fact for the pair, D alone makes both contested)", which can be read as "without the fact, D alone does not decide". The brief's code and its test agree with each other (the test passes `set()` and expects both objects, each with two supporters, to become contested), and the probe gives the identical result with and without a fact for the pair. So the behaviour is "every D pair is contested", and the argument is dead until a task gives it a meaning. Task 8 already passes `ctx.knowledge.distinct_pairs()` (brief line 393), so the call sites are ready. Decision for the controller: keep as is, or define what a missing fact should change.
2. `d_flag` is latched. `apply_duplicate_claims` only ever sets it. After the two leaders separate (probe: ketchup's evidence moved to a candidate 40 cm away), a second call flags nothing, yet `d_flag` stays True and the status stays `contested`; only a human pick overrides it. In the plan the call appears only in Task 8's `ground_home`, so within one step it behaves as a one-shot; it matters only if a later routine re-grounds the same `ObjectBelief`.
3. `Candidate.extent` must be a plain list. `extent_flags` and `clearance_bin` test `ext and ...` / `if lt.extent`, so an ndarray put straight into a `Candidate(...)` raises `ValueError: The truth value of an array ...` (probe). `add_candidate` converts through `ordered_extent`, so the intended path is safe; later tasks and test fixtures should build candidates through `add_candidate` or pass lists.
4. `Candidate` is a plain `@dataclass` (eq=True), so it is unhashable (`TypeError: unhashable type`, probe). The module compares candidates by `.id` or identity, so nothing breaks now; later tasks should key sets and dicts by `.id`.

Nothing here needs a ruling before Task 2 starts.

## Fix round (pre-review)

Sections 1 to 5 above describe the first round and stay as written; this section supersedes their line counts (now 226 for the module and 168 for the test file), the test count (now 15) and concerns 1 and 2 of Section 5. The snapshot `task-1` was replaced.

### Why

Controller ruling R-1 on my concern 2: the `d_flag` latch is a real defect, `apply_duplicate_claims` must recompute the flag on every call. Ruling R-2 on my concern 1: `distinct_pairs` stays accepted and unused, D marks both objects contested with or without a distinctness fact (the controller amended spec Section 3.3 with a note). The brief was amended; I re-read it and diffed its two code blocks (tests lines 23-190, module lines 201-426) against my files before editing. The only differences were the ones the ruling names.

### What changed

Both files were replaced by the amended brief's blocks; `diff` of each file against its block prints nothing.

1. `pilot/cap_pilot/agent/belief.py` (224 to 226 lines): `SceneBelief.apply_duplicate_claims` has the brief's new docstring and, after collecting `flagged`, loops over all objects, setting `o.d_flag = n in flagged` and calling `o.update_status()` on each, then returns `sorted(flagged)`. The whole code change (`diff` pre-fix to post-fix):

```
155c155,157
<         """D: two objects whose leaders lie within AGREE_M are both contested; with a distinctness fact for the pair this holds regardless of support."""
---
>         """D: two objects whose leaders lie within AGREE_M are both contested while the collision lasts. The flag is recomputed on every call (set and
>         cleared), so a duplicate claim resolved by a vote change (VerifyMarked, ObserveView, a human pick) can confirm; the routines call this after their
>         votes. `distinct_pairs` is accepted for the record: D holds with or without a distinctness fact (spec 3.3, amended at execution 2026-10-03)."""
168,170c170,172
<         for n in flagged:
<             self.objects[n].d_flag = True
<             self.objects[n].update_status()
---
>         for n, o in self.objects.items():                 # recomputed on every call: set while the collision lasts, cleared when it ends
>             o.d_flag = n in flagged
>             o.update_status()
```

2. `pilot/tests/test_agent_belief.py` (153 to 168 lines, 14 to 15 tests): the new `test_duplicate_claim_clears_when_the_leaders_separate`, inserted right after `test_duplicate_claims_mark_both_contested`. It marks ketchup and tomato sauce contested (leaders 5 mm apart, two supporters each), then re-casts ketchup's two image votes to a candidate 0.4 m away (one image, one vote), calls `apply_duplicate_claims(set())` again and expects `[]`, both `d_flag` False and both objects confirmed.

### TDD evidence

RED: new test added first, module still the first-round version. Command: `pilot/run.sh pytest tests/test_agent_belief.py -q`. The failure is the defect itself: the second call returns `[]` but ketchup's `d_flag` is still True.

```
............F..                                                          [100%]
=================================== FAILURES ===================================
____________ test_duplicate_claim_clears_when_the_leaders_separate _____________

    def test_duplicate_claim_clears_when_the_leaders_separate():
        sb = SceneBelief("scene2", "s0")
        a = ObjectBelief("ketchup_1", "ketchup"); b = ObjectBelief("tomato_sauce_1", "tomato sauce"); sb.objects = {"ketchup_1": a, "tomato_sauce_1": b}
        ca = a.add_candidate([0.1, 0.0, 0.5], None, None, None, "agentview"); cb = b.add_candidate([0.1, 0.005, 0.5], None, None, None, "agentview")
        for ob, c in ((a, ca), (b, cb)):
            for img in ("s0:agentview", "s0:robot0_eye_in_hand"):
                ob.vote(img, c.id, _w(img))
        assert sb.apply_duplicate_claims(set()) == ["ketchup_1", "tomato_sauce_1"] and a.status == "contested" and b.status == "contested"
        far = a.add_candidate([0.4, 0.0, 0.5], None, None, None, "agentview")      # VerifyMarked re-casts both of ketchup's votes to another body
        for img in ("s0:agentview", "s0:robot0_eye_in_hand"):
            a.vote(img, far.id, _w(img))
>       assert sb.apply_duplicate_claims(set()) == [] and a.d_flag is False and b.d_flag is False
E       AssertionError: assert ([] == []
E         
E         Use -v to get more diff and True is False)
E        +  where True = ObjectBelief(name='ketchup_1', prompt='ketchup', candidates=[Candidate(id='ketchup_1#0', center=[0.1, 0.0, 0.5], exten...vation_deg=None)}, refuted=[], excluded=[], human=None, status='contested', d_flag=True, name_class='plain', pose=None).d_flag

tests/test_agent_belief.py:143: AssertionError
=========================== short test summary info ============================
FAILED tests/test_agent_belief.py::test_duplicate_claim_clears_when_the_leaders_separate
1 failed, 14 passed in 0.70s
```

GREEN: module replaced by the amended block. Command: `pilot/run.sh pytest tests/test_agent_belief.py -q`

```
...............                                                          [100%]
15 passed in 0.59s
```

Fast suite, run once. Command: `pilot/run.sh pytest tests -q`. Count line: **233 passed, 51 skipped, 5 warnings in 41.74s** (232 of the first round plus the one new test; same five pre-existing DeprecationWarnings, none from the new code). Tail of the output:

```
-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
233 passed, 51 skipped, 5 warnings in 41.74s

real	0m43.176s
user	0m58.204s
sys	0m3.136s
```

Snapshot: `bash .superpowers/sdd/2026-10-03-agent-v1/snap.sh task-1` replaced `snapshots/task-1`; `cmp` shows its two Task 1 files identical to the repository files and `grep` finds the new loop line and the new test in it.

### Self-review of the fix

- `d_flag` has exactly one writer. A search of briefs 2 to 12, `interfaces.md` and `global-constraints.md` finds no other mention of it, and `ObjectBelief.status` is set only through `update_status()` in those briefs (the one other `self.status = {}`, Task 3, belongs to a different class). Recomputing on every call therefore cannot overwrite another module's write.
- `update_status()` is a function of the object's candidates, votes, refuted, excluded, human, flags and `d_flag` only, so calling it on every object recomputes the status each already has unless its votes changed since the last update, which is what R-1 intends ("the routines call this after their votes"). Task 8's amended brief has two call sites (lines 393 and 408), both passing `ctx.knowledge.distinct_pairs()`.
- The docstring's reference "spec 3.3, amended at execution 2026-10-03" matches the controller's note now in the spec (Section 3.3, line 113).
- Re-run after the fix: the Produces-block script still prints ALL PRODUCES CHECKS PASSED; probe 2 now gives `second call flags [] | d_flag False`. In that probe the status still reads contested, from the ordinary status rule: I added three new votes for the far candidate without re-casting the two old ones, so the runner-up keeps 2 supporters. The brief's new test re-casts the same images and gets confirmed.
- Scope: still exactly the two files. The snapshot's diff against `snapshots/base` lists those two and also the spec file, which differs because the controller amended spec Section 3.3 (the R-2 note, saved 18:14, before this round); that is not my edit.

### Concerns after the fix round

None open on this task. Concern 1 is closed by R-2 and concern 2 is fixed by R-1. Concerns 3 and 4 of Section 5 stand unchanged as notes for later tasks (build candidates through `add_candidate` or pass list extents; key sets and dicts by `Candidate.id` because the dataclass is unhashable); they need no ruling.
