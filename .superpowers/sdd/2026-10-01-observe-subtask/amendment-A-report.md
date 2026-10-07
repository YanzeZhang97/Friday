# Amendment A report: mirrored candidate-aware views, provenance hashes, driver robustness

STATUS: DONE_WITH_CONCERNS

All six sections of the brief are done and verified (pure suite, slow tests, one-state smoke, snapshot). The concerns are: one test fake needed a structural change beyond a number (item 1 below), a Molmo reproducibility observation the controller should know about (item 2), one pre-existing test gap that survived my mutation sweep (item 3), and a trivial wrapper-rule slip (item 4). I found nothing that should block the freeze.

## Files changed (exactly the five allowed; `diff -rq` of `snapshots/task5/pilot` against the working tree lists only these)

- `/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/cap_pilot/observe.py` (A_SPECS kept; `A_NAMES` added; `ORDER`, `TIER` redefined; `candidate_views` replaced; everything else byte-identical, including Task 3's block: the diff has hunks at lines 31-33 and 83-109 of the new file only)
- `/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/cap_pilot/observe_measure.py` (one docstring line)
- `/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/tests/test_observe.py`
- `/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/tests/test_observe_measure.py`
- `/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/scripts/measure_observe.py`

Output created: `/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot/observe_smoke2c/{observe.jsonl, meta.json}` (the smoke). Nothing else in the repo was created or modified (checked with `find -newer` against the brief), apart from pytest's own cache in the pre-existing `pilot/.pytest_cache`, which the final plain pytest runs update (outside the snapshot). `docs/` was not touched: the snapshot's `docs/superpowers/specs/...design.md` differs from the task5 snapshot's because the controller amended the spec at 21:48:28, before the brief (21:49:41).

md5 of the final files: observe.py `49641ced98285d4cdaf8537aa8f05aa5`, observe_measure.py `1424f07f7739d53048130ab60395ca21`, test_observe.py `9a1ce08b61dc0056815fd3caa2e49fe2`, test_observe_measure.py `9cd982acf6622c0ca5075d0526437aa2`, measure_observe.py `f1a59d73638829d98ef473e351625caf`.

## What was done, per brief section

1. `observe.py`: the three definitions and `candidate_views` are the brief's code, verbatim (the staged text was `diff`ed against brief lines 10-13 and 19-47: identical). Probe on the test's geometry: ORDER is the eleven names; TIER maps A-S, A-S2 to S and A-C, A-C2 to C; the three-candidate example gives A-S x=-0.3008, A-S2 x=+0.1008, A-C x=-0.21, A-C2 x=+0.01 around m=(-0.10, 0.01); the single candidate gives same_as S180, S0, C180, C0 and each pose equals `camera_pose(c, u, FAMILY entry)` exactly.
2. `test_observe.py`: the brief's edits (details under "Additions" below).
3. `observe_measure.py`: `observe_object`'s docstring now begins "The eleven views of one doubt (four candidate-aware, seven of the family): ...". `measure_state_observe`'s docstring contains no count ("nine" occurs nowhere else in the module), so it is unchanged; the no-candidate sentence ("only the seven family views are taken") stays true. No code change.
4. `test_observe_measure.py`: numbers measured first (see the table), then set.
5. `measure_observe.py`: `PINNED` has the twelve names; `meta.json` `code` gains `"scripts/measure_observe.py": _hash(os.path.abspath(__file__))` (13 hashes); `meta.json` gains `"perturbations": a.perturbations`; the invalid branch counts `n_invalid` and prints the brief's INVALID line; the final line is `done <out> observed objects N invalid states M`; the state loop is inside `try: ... finally: w.close(); scene.close()` with the `done` print inside the try after the loop (the loop body is re-indented by 4 spaces; apart from the invalid branch nothing in it changed).

## Test numbers changed in `tests/test_observe_measure.py`, each measured before it was set

Measured with the new ORDER by `scratchpad/ampA_measure_counts.py` (replays each test's setup and prints the values) and cross-checked from the pytest failures of the unmodified tests.

| test | assertion | was | measured | explained by |
| --- | --- | --- | --- | --- |
| test_measure_state_observe_rows | `memo.n_calls["segment"]` | 22 | 26 | 2 objects x (2 home cameras + 11 views) = 26; was 2 x (2 + 9) |
| same | `memo.n_calls["point"]` | 22 | 26 | the same |
| same | `memo.n_calls["segment_point"]` | 3 | 3 (unchanged) | the 3 point-prompt requests are P2x's on the home frames; no view's Molmo point falls outside the text instances in this fixture. Measured dict: `{'segment': 26, 'point': 26, 'segment_point': 3}` |
| same | view names | the 9-name literal | `list(ORDER)` = A-S, A-S2, A-C, A-C2, S180, S90, S-90, S0, C180, C0, Ctop | the brief |
| same | availability list | 9 entries ending `..., False` | `[True, True, False, True, True, False, True, True, False, True, True]` | measured for object 1; `views[2]` is A-C, hypothetical, unchanged assertion |
| test_a_failed_home_estimate_is_still_observed_from_the_text_centre | `len(views)` | 9 | 11 | 11 views per observed object |
| same | `len(calls)` (observe_fn calls) | 9 | 11 | the same |
| test_an_untriggered_object_is_observed_only_as_a_control | `len(ob["views"])` | 9 | 11 | the same |
| same | `len(calls)` | 9 | 11 | the same |
| test_two_objects_on_one_block_both_carry_the_doubt | `len(calls)` | 18 | 22 | 2 x 11 |
| test_frames_from_observe_fn_stay_alive_until_the_rows_are_built | `len(refs)` | 36 | 44 | 2 objects x 11 views x 2 frames |

Comment texts updated to match: "(2 objects x 11)" -> "(2 objects x 13: the two home cameras and the 11 views)"; "two objects x nine views x two frames" -> "two objects x eleven views x two frames".

Measured and unchanged (no edit): the `_SlowMolmo` wall-time check (no view count in it), the adoption-landing test (adopted A-S, landing alphabet_soup_1, err_norm 0.0199 against 0.02), `adoption`'s unit tests, row 0's adoption in the rows test (A-S, `agentview:chosen_estimate`, 1 view used, landing tomato_sauce_1, err 0.0517), the 3-point dict entry.

### Structural change beyond a number (concern 1)

After the numbers above were set, `test_measure_state_observe_rows` still failed at its last line, the reversed-order determinism replay. Cause, measured: the fake `observe_fn` made "every third call" unavailable by a global call counter. With 9 views per object, 9 is a multiple of 3, so every object saw the same pattern whatever the order of the objects; with 11 it is not (object 1 sees calls 1-11, object 2 sees calls 12-22 with pattern F,T,T,F,...). In the reversed replay each object therefore got another availability pattern, and the rows differed (`ampA_why_determinism_failed.py`: with the old rule 55 and 53 differing leaves in the two objects, starting at `observe/adoption/adopted_view`; with the new rule 0 and 0). Fix: the fake's rule is now by position within an object's own sequence: `avail = (len(seen) - 1) % len(ORDER) % 3 != 2` (every third view of an object is unavailable). For object 1 this is exactly the brief's pattern; for 9 views per object it is identical to the old rule, so the original semantics are preserved. Consequence: both objects now have the same pattern (A-S available for object 2 as well; before the change this was also so by accident of 9 % 3 == 0). I did not add a row-level assertion on object 2's adoption (I tried one: A-S2 adopted after an unavailable A-S; dropped because it only held under the global rule).

## Additions in `test_observe.py` beyond the brief's list (all inside the named tests; small)

- TIER is imported on the family test's import line (rather than a separate `from ... import TIER;` statement); the assertion is the brief's.
- `views[2]["cam_pos"][0] < m[0]` added to the A-C distance check (A-C on the robot's side, symmetric to the brief's `views[3]` side check).
- For the single candidate: `[v["name"] for v in one] == ["A-S", "A-S2", "A-C", "A-C2"]` (the pairing of names with `same_as`), and `np.allclose(v["cam_quat"], q)` beside the brief's `cam_pos` comparison, for each of the four.
- The test function names are unchanged (the candidate-views test now also covers the mirrored side; its name is the brief's).

## Commands run and summary lines (repo root `/data/home/yanzezhang/Documents/RoboticAgent/Friday`, all through `pilot/run.sh`)

Baseline before any edit:
- `pilot/run.sh pytest tests -q -x -p no:cacheprovider` -> `176 passed, 51 skipped, 5 warnings in 24.48s` (equals the ledger's 176 / 51).

During the edits (development runs, `-p no:cacheprovider`):
- after observe.py + test_observe.py: `pilot/run.sh pytest tests/test_observe.py -q` -> `5 passed, 3 skipped in 0.16s`.
- test_observe_measure.py before touching it: `5 failed, 11 passed`, the failures being exactly the five view-count tests of the table (rows, failed-home, control, two-objects, keep).
- after the table's numbers: `1 failed, 20 passed, 3 skipped` (the determinism replay, above); after the fake's rule: `21 passed, 3 skipped, 5 warnings in 3.22s` (both observe test files).

The brief's verification commands, run last on the final files:
1. `pilot/run.sh pytest tests -q` -> `176 passed, 51 skipped, 5 warnings in 24.32s` (no test added or removed; the counts are the baseline's).
2. `PILOT_SLOW=1 pilot/run.sh pytest tests/test_observe.py -q` -> `8 passed, 7 warnings in 11.43s` (5 pure + 3 slow; GPU 1).
3. The smoke: `pilot/run.sh python scripts/measure_observe.py --scene scene2 --layouts-from ../outputs/pilot/transfer_scene2 --out ../outputs/pilot/observe_smoke2c --limit 1 --control-frac 1.0` -> exit 0, no Traceback, `real 1m28.2s`. Printed lines:
   ```
   [   76.1s 1/1] scene2-ketchup_1-2028-000A k=0 calls={'segment': 39, 'point': 39, 'segment_point': 4} observed=3 ketchu:ok/trig:res, orange:ok/cont:res, milk_1:ok/cont:res
   done ../outputs/pilot/observe_smoke2c observed objects 3 invalid states 0
   ```
   The same state in Task 5's smoke printed 66.8 s and `calls={'segment': 33, 'point': 33, 'segment_point': 4}`: +9.3 s for the two extra views of three objects (about +3 s per observed object, so the projections of Task 5 (about 19 s per observed object) become about 22 s), and 39 = 3 x (2 home + 11 views) requests against 33 = 3 x (2 + 9).
4. Snapshot: `bash .superpowers/sdd/2026-10-01-observe-subtask/snap.sh amendA` printed `/data/home/yanzezhang/Documents/RoboticAgent/Friday/.superpowers/sdd/2026-10-01-observe-subtask/snapshots/amendA`. `diff -rq snapshots/task5 snapshots/amendA` lists the five files above plus the spec (the controller's edit). The five files in the snapshot are `cmp`-identical to the working tree.

## Smoke check (`scratchpad/ampA_check_smoke.py`, read-only; output verbatim)

```
rows: 3 | invalid rows: 0
ORDER (code): ['A-S', 'A-S2', 'A-C', 'A-C2', 'S180', 'S90', 'S-90', 'S0', 'C180', 'C0', 'Ctop'] 11

ketchup_1    reason=triggered n_candidates=2 n_views=11
orange_juice_1 reason=control   n_candidates=1 n_views=11
milk_1       reason=control   n_candidates=1 n_views=11

every observed object has the 11 views in ORDER: True
view.hypothetical == (not available) everywhere: True | cam.hypothetical == (not available): True | reach.available == available: True

availability per view name over the 3 objects (ketchup_1, orange_juice_1, milk_1):
  A-S   0/3  ['-', '-', '-']
  A-S2  3/3  ['Y', 'Y', 'Y']
  A-C   3/3  ['Y', 'Y', 'Y']
  A-C2  3/3  ['Y', 'Y', 'Y']
  S180  0/3  ['-', '-', '-']
  S90   3/3  ['Y', 'Y', 'Y']
  S-90  3/3  ['Y', 'Y', 'Y']
  S0    3/3  ['Y', 'Y', 'Y']
  C180  3/3  ['Y', 'Y', 'Y']
  C0    3/3  ['Y', 'Y', 'Y']
  Ctop  3/3  ['Y', 'Y', 'Y']
  total available: 27 of 33
  candidate-aware views available: 9 of 12 | family: 18 of 21

adoption (view, with, landing) per object:
  ketchup_1    resolved=True view=A-C with=agentview:chosen_estimate landing=ketchup_1 n_views_used=2 err_norm=0.0132 H_landing=ketchup_1
  orange_juice_1 resolved=True view=A-S2 with=agentview:chosen_estimate landing=orange_juice_1 n_views_used=1 err_norm=0.0067 H_landing=orange_juice_1
  milk_1       resolved=True view=A-S2 with=agentview:chosen_estimate landing=milk_1 n_views_used=1 err_norm=0.0107 H_landing=milk_1

meta.json keys: ['scene', 'layouts_from', 'n_states', 'prompts', 'W', 'H', 'control_frac', 'conditions', 'order', 'x_thresholds', 'sam3', 'molmo', 'molmo_model', 'started', 'perturbations', 'code']
meta.code keys (13): ['observe.py', 'observe_measure.py', 'grounding.py', 'grounding_measure.py', 'perception.py', 'scene.py', 'kinematics.py', 'collision.py', 'harness.py', 'primitive.py', 'amodal.py', 'scenecfg.py', 'scripts/measure_observe.py']
meta.perturbations: 3 | n_states: 1 | order: True
code hashes equal to the files on disk now: True []
{'observe.py': '809bf55ba1da', 'observe_measure.py': '29245a45de88', 'grounding.py': '804d19616980', 'grounding_measure.py': 'd836b2fb2129', 'perception.py': 'b77915e1cda1', 'scene.py': '6e492598cddd', 'kinematics.py': '8865929d4c5d', 'collision.py': '66d230949ea3', 'harness.py': '71dff634529f', 'primitive.py': '29994756dbc0', 'amodal.py': '27b90ec19619', 'scenecfg.py': '7c1ab69a3aef', 'scripts/measure_observe.py': 'a11b4bd05c08'}
```

Further checks of the smoke (read-only scratch scripts):
- Poses recorded (`ampA_poses_in_smoke.py`): A-S at x -0.32 / -0.30 / -0.35 (robot's side) has `ik_ok False` in all three (no IK solution); A-S2 at x +0.014 / +0.098 / +0.054 (the agentview's side), roll 0, free against estimate and truth. A-C rolls: +90 (ketchup), 0, +45. For the two single-candidate objects `same_as` = S180, S0, C180, C0.
- Hypothetical views: 6 (A-S and S180 of each object, camera `sideview`), all with `chosen.px > 0` and all with a `chosen_estimate` (0 without; the Task 4/5 check); the 27 available views are all camera `robot0_eye_in_hand`. Molmo kinds over the 33 views: point 29, none 4.
- Regression against Task 5's smoke (same layout and perturbation, `ampA_compare_smokes.py`): for all three objects `truth_xy`, `trigger`, `reason`, candidates are identical, and the nine views present in both runs are identical (A-S, A-C, S180, S90, S-90, S0, C180, C0, Ctop) up to wall-clock fields, except where Molmo's answer itself differs (concern 2). New-only views: A-S2, A-C2.

## Driver paths exercised in scratch (not in the repo; `ampA_driver_paths.py`)

- Invalid branch (`Scene.set_layout` forced to report an invalid state for both states): printed `[    0.0s 1/2] scene2-ketchup_1-2028-000A k=0 INVALID forced invalid state` and the 2/2 line, then `done ... observed objects 0 invalid states 2`; 2 rows with `invalid: True`; writer and scene each closed once; `meta.json` has `perturbations` and 13 hashes.
- Exception mid-run (`measure_state_observe` raising `RuntimeError("boom ...")` on the first valid state): the exception propagated out of `main()`, the writer and the scene were each closed once (counted by wrapping `Writer.close` and `Scene.close`), no `done` line.
Both used the servers' health checks only (no inference); the scratch outputs were deleted afterwards.

## Mutation sweep of the new tests (scratch copy of `pilot/` run through its own copy of `run.sh`; the repo was not mutated)

Ten mutants of `observe.py`, run against `test_observe.py` + `test_observe_measure.py`: killed 9 of 10 (mirrored side not mirrored; loop nesting giving the order A-S, A-C, A-S2, A-C2; single-candidate mirrored views reusing S180 / C180; single-candidate tiers swapped; TIER of A-S2 wrong; A_NAMES order; mirrored views with the other tier's elevation; mirrored quaternion unmirrored; the task5 `observe.py` itself: 7 tests fail, exactly the seven I touched). The survivor: the single-candidate branch ignoring the candidate's z (using 0.47). That gap predates the amendment (no test gives a candidate a z; the ledger's Task 1 minor), so it is not new, and I did not widen the scope.

## Self-review

- Fidelity: the observe.py blocks equal the brief's; `diff` against the task5 snapshot shows only the intended hunks in all five files; Task 3's block and everything outside the hunks is byte-identical.
- The new geometry tests have teeth (sweep above); the changed counts are measured, not derived, and each is explained by the 9 -> 11 change; the one non-number change (the fake's availability rule) is explained by 11 not being a multiple of 3 and was shown to be the cause by replaying the test with both rules.
- Provenance: all 13 hashes in the smoke's `meta.json` equal the files on disk after the last edit (no pinned file was edited after the smoke).
- Cost of the amendment as measured: +2 views per observed object, +9.3 s for a state with three observed objects.
- Housekeeping: no git command; no server touched; one process at a time; no stray `__pycache__` entry for the driver (the scratch import set `sys.dont_write_bytecode`); the development test runs used `-p no:cacheprovider`, the final brief commands plain (the existing `pilot/.pytest_cache` is pre-existing and outside the snapshot).

## Concerns

1. Beyond-number test change (explained above): the fake `observe_fn` in `test_measure_state_observe_rows` now takes its availability from the view's position within the object's sequence. The brief's "every third call" is preserved for object 1 and for the first-object pattern it states; the controller should confirm this reading.
2. Molmo is not bit-reproducible run to run. Comparing this smoke with Task 5's on the same state (33 Molmo answers compared, 6 home + 27 shared views), 30 raw answers are identical and 3 differ by a few units of the 0 to 1000 coordinates: ketchup_1 A-C `504 369` vs `504 367`; orange_juice_1 home agentview `482 514` vs `482 517`; milk_1 home wrist `412 789` vs `410 794`. These explain every difference between the two runs (home `contains_point` and a point pixel in the conditions; no SAM3 or geometry difference). The spec's "one Molmo client at a time keeps its answers reproducible" is therefore not exactly true; it does not affect this amendment, but a rerun of the full measurement will not reproduce its rows bit for bit.
3. A pre-existing gap the sweep found: `candidate_views`' use of the candidates' z is not pinned by any test (all test candidates are 2-D). Not touched.
4. Wrapper-rule slip: one stray `python3 - <<'EOF'` heredoc that only printed the string "(not used; see below)"; it imported nothing and touched nothing. Every other Python command went through `pilot/run.sh`.
5. For the controller's other documents (not edited by me): `docs/superpowers/plans/2026-10-01-observe-subtask.md` still carries the 9-view text of Tasks 1 and 4 (e.g. the ORDER literal near line 100, `["A-S", "A-C"]` near line 115, the names list near line 938, "The nine views of one doubt" near line 1101); the ledger's rule that the plan is not retro-edited applies. In this smoke A-S and S180 are still unavailable for all three objects (9 of 12 candidate-aware views available, 27 of 33 overall); one state of three objects is indicative only.
