# Task 4 report: statistics and report

Status: DONE_WITH_CONCERNS (all brief requirements met; three concerns for the controller to rule on, none blocking).

## What was implemented

- `pilot/cap_pilot/grounding_stats.py` (207 lines): the brief's code block, extracted mechanically from the brief (lines 145-351), so it is identical to it. Every name in the brief's "Interfaces: Produces" block is present (`load_rows, to_frame, rate, rates_table, paired_diff, confusion, duplicate_claims, detector, truth_k_by_object, attribute_calls, projection, report, verdicts, render_markdown, CONFUSABLE, CLEAN, PRIMARY = "P_whole"`), plus `_f`, `_landing_of`, `_scene_wrong_rate`, `GROSS_M`, `RATE_COLS`. Module-level `import json, os` are kept for Task 7. `to_frame` columns, in order: scene, layout_id, parent_id, k, obj, prompt, target, cond, failed, err_norm, landing, wrong_body, nowhere, gross, bias_d, k_true, n_points, merge_mode (checked).
- `pilot/scripts/analyze_grounding.py` (29 lines): the brief's script, extracted mechanically (lines 364-392).
- `pilot/tests/test_grounding_stats.py`: the brief's five tests verbatim (diffed against the brief: only the markdown fences differ) plus three added tests (see Self-review).
- Task 3 review decision respected: the module never reads `conditions[*].grounding` or any latency (grep: no occurrence). It is a pure consumer of `err_norm, landing, failed, bias_d, k_true, n_points, merge_mode, cams[cam].point_in_text_mask_1x`.
- Loader checked against the real schema: read `grounding_measure.py` and `scripts/measure_grounding.py`; the real smoke rows have exactly the documented keys; the invalid-state record that `measure_grounding.py` writes (`{"layout_id","parent_id","k","scene","invalid":true,"message"}`, no `conditions`) is dropped by `load_rows`; `landing` takes body names that are not working objects (scene 1 `ketchup_1`), which `wrong_body` counts as a wrong body, as intended. The state key is (layout_id, k): in the smoke files one `layout_id` carries k=0 and k=1, and `duplicate_claims` reports `n_states` 2 for them.

## TDD evidence

RED (tests written first, brief's five verbatim), `cd Friday && pilot/run.sh pytest tests/test_grounding_stats.py -q`:
```
ModuleNotFoundError: No module named 'cap_pilot.grounding_stats'   (x5)
FAILED test_to_frame_and_rates / test_paired_diff_confusion_duplicates / test_detector_and_truth_k / test_attribute_calls_and_projection / test_report_verdicts_and_markdown
5 failed in 0.12s
```
GREEN after the module was written: `5 passed in 1.20s`.
After the three added tests: `pilot/run.sh pytest tests/test_grounding_stats.py -q` -> `8 passed in 2.79s`.
Full pure suite, once on the finished tree: `pilot/run.sh pytest tests -q` -> `133 passed, 43 skipped, 5 warnings in 22.35s` (baseline 125 passed, 43 skipped; +8 = the brief's 5 plus my 3). The 5 warnings are the same third-party robosuite/pyroki DeprecationWarnings; none from cap_pilot or the tests.

## Analysis smoke (brief Step 6; `g_smoke2b` used for scene 2, as instructed)

Command (from the repo root):
`pilot/run.sh python scripts/analyze_grounding.py --scene1 $SCRATCH/g_smoke1 --scene2 $SCRATCH/g_smoke2b --out $SCRATCH/g_smoke_report`
where `$SCRATCH=/tmp/claude-1001/-data-home-yanzezhang-Documents-RoboticAgent-Friday/28bbe534-ae51-4970-8316-c1cc978f0a65/scratchpad`.

Outcome: exit 0, 2 s, empty stderr. Outputs `$SCRATCH/g_smoke_report.md` (5.7 kB) and `.json` (36 kB, valid JSON, no NaN tokens, verdict `holds` are Python bools, projection and rates are plain floats). The markdown has: header (12 rows, 7 conditions, primary P_whole); a per-scene table of wrong-body rate and (non-gross median error in mm) with 3 prompts for scene 1 and 3 for scene 2 (these 2-state smoke layouts only contain 3 working objects each); scene-wide wrong-body rates, duplicate claims, detector A, confusion tables for T and P_whole, truth k per object; the projection block for both attribution runs (`o_binned_s0` with scene 1, `x_priv` with scene 2, each with a `now` value and six conditions); three verdict lines: C-1 False, C-2 False, C-3 False (auc null). Values are meaningless on 2 states per scene (for example scene 1 tomato sauce lands on `ketchup_1` in all P conditions, 2 of 2 states, while T is right 2 of 2). Because T has no wrong-body estimates in the smoke, every projection equals `now`.

Extra runs (scratchpad, then deleted): `--scene1` only and `--scene2` only both exit 0 and use only the matching attribution run; a grounding.jsonl with an `invalid` state row mixed in loads with that row dropped; a synthetic dataset at the real size (1008 + 432 rows, 7 conditions) takes 3.8 s for `report`.

Cross-check of `attribute_calls` against the ad hoc `scratchpad/attrib.py` that it formalises, on the finished runs (read-only): identical on both.
- `o_binned_s0`: 1416 calls, 577 failures = 307 target wrong + 191 neighbour wrong + 79 all right; success 0.5925; success where the target is right 0.756.
- `x_priv`: 612 calls, 206 failures = 173 + 22 + 11; success 0.6634; success where the target is right 0.925.

## Files changed

Created:
- `/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/cap_pilot/grounding_stats.py`
- `/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/scripts/analyze_grounding.py`
- `/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/tests/test_grounding_stats.py`
Edited: the ledger `.superpowers/sdd/2026-09-30-grounding-comparison/progress.md` (line 31 ticked, one Task 4 line appended under `## Log`; nothing else; backup in the scratchpad as `progress.md.before_task4`).
Scratchpad outputs kept: `g_smoke_report.{md,json}` plus the `.stdout`/`.stderr` captures.
Not touched: anything under `outputs/pilot/grounding_scene1`, `grounding_scene2` or their logs (I did not read or write there; at the very end I ran one metadata-only `ls -ld` on the two directory entries, which showed scene 1 does not exist yet and scene 2 being written by the measurement); `outputs/pilot/o_binned_s0` and `x_priv` were read only.

## Self-review

Completeness: every step of the brief is done (Steps 1-7), commands as written except `g_smoke2` -> `g_smoke2b` as instructed.

Tests (added three, beyond the brief). I mutation-tested the verdict logic on a scratchpad copy of `pilot/` (nothing in the repo was mutated). The brief's five tests left these mutants alive: C-1 half-of-T loosened (`p <= 1.0*t`), C-1 T=0 clause loosened (`else True`), C-1 overall 10% removed, C-2 median-error clause off, C-2 bias clause off, C-3 threshold 0.8 -> 0.0, C-3 min-over-scenes -> max. In particular the brief's "zero-T-wrong" assertion does not isolate the T=0 rule: its data also breaks the overall-10% clause, so the rule can be deleted unnoticed (the plan's Review Focus item 5 names that rule). The spec's testing section asks for each verdict's true and false branch. Added at the end of the test file, each marked as not in the brief:
1. `test_load_rows_skips_invalid_states`: loader against the invalid-state record shape (Task 5 expects "a handful" of those in the real run, and nothing exercised that path).
2. `test_verdict_clauses_fail_independently`: C-1 half-of-T, C-1 T=0 with the scene at 1/18 overall, C-1 overall 11%, C-2 median error, C-2 bias, each asserting the clause's own `ok` flag in `detail`.
3. `test_c3_bar_and_weakest_scene`: AUC 0.5 fails; with two scenes the weaker one decides.
Result: all 10 mutants tried (the seven above, GROSS_M raised to 0.06, the C-2 wrong-body slack widened, and `load_rows` keeping invalid rows) now fail at least one test, and the unmutated module passes. The brief's five tests already killed the GROSS_M and wrong-body-slack mutants; the other eight needed the added tests (the loader one is new).

Quality and discipline: no unused imports in the module or script (the brief's test header keeps an unused `import numpy as np`, left verbatim); no edits to the brief's code; no new helpers; no output other than the report files.

## Concerns (for the controller; I implemented the brief as written and did not guess)

1. C-2 geometry clauses: scope differs from the frozen pre-declaration. The pre-declaration says "non-gross median error within 1 mm of T's per scene; bias along the camera direction within 2 mm of T's per object". `verdicts()` compares the non-gross median error per object, and does it (like the bias) for every object of the scene, confusable prompts included. The brief's own test comment says "per scene medians", the code is per object, and the test data cannot tell them apart. For a confusable prompt T's non-gross subset (the states where the text mask happened to hit the right body) and P_whole's differ by selection, so a gap there is not evidence of harm and can fail C-2 for the wrong reason. The spec's wording ("on every clean prompt ...") would point to restricting the geometry clauses to CLEAN prompts, or to a pooled per-scene median (which needs the pooled values, not the per-object medians now in `rates_table`). Needs a ruling: change the code, or disclose the deviation in the results document (the plan says deviations go there, not into the pre-declaration).
2. `verdicts()` only evaluates the primary condition. Spec Section 4's stage-2 gate also passes if C-1 holds for one exploratory variant, and Task 5 Step 6 asks for "the C-1 outcome per condition". The report holds the inputs (per-prompt wrong-body rates per condition in the markdown, `scene_wrong_rate` and `rates` in the JSON) but no function applies the C-1 rule to P, P2x, P2x_whole or the strict variants. A default-preserving `verdicts(rep, cond=PRIMARY)` (about ten lines) would do it; not added because it is outside the brief.
3. Two places where the verdicts fail open. (a) The median-error and bias clauses pass when P_whole has no non-gross estimate for an object while T has one (smoke: scene 1 tomato sauce has `median_err_P: null` and `ok: true`); on a clean prompt a P_whole that always lands `<nowhere>` or fails also passes the wrong-body clause, which counts only landings on another body. (b) `verdicts()` skips scenes absent from the data, so an interim single-scene report can print `holds` True (`--scene1` alone on the smoke gives C-2 True; with both scenes it is False). Fine if the controller reads the `detail` keys; worth a line in the results procedure or a fail-closed fix.

Minor observations (no action needed unless wanted):
- The markdown tables show only wrong-body rate and median error; the failed rate (essential for the strict variants, where a failure counts as not-wrong) and the nowhere/gross rates are in the JSON only. Note `gross` includes failed estimates (`failed or err_norm > 30 mm`), so for strict conditions gross >= failed.
- C-3 uses the minimum AUC over scenes (the spec says only "at least 0.8"); test 3 above pins that reading.
- `projection()` raises TypeError if a condition has no rows in a scene that has T rows (for example `--no-2x` on one scene only) and ZeroDivisionError for an empty attribution; unreachable with the Task 5 commands.
- `analyze_grounding.py` given a `--sceneN` path with no `grounding.jsonl` and no other scene dies with `KeyError: 'cond'` instead of saying the file is missing (`_rows` returns [] for a missing path).
- The brief's C-2 test data sit exactly on the 1 mm boundary (|0.013 - 0.012| = 0.0009999999999999992 <= 0.001): deterministic, but any rewrite of that comparison (for instance a strict `<`) would flip it.
- `attribute_calls` silently drops calls with no matching `perception.jsonl` record and counts only the matched ones in `n_calls`; both real runs have 0 unmatched.

## Pre-review fix (controller rulings 1 to 4)

The four rulings answer concerns 1 to 3 above and the minors that mattered; applied in TDD order (tests first, RED, implementation, GREEN, script, smoke, mutation check). The brief's module and script are no longer verbatim; every difference is listed here.

### What changed

`pilot/cap_pilot/grounding_stats.py`
1. C-2 scope (ruling 1). New `_scene_median_err` and `rep["scene_median_err"][scene][cond]`: the median of `err_norm` over all non-gross estimates of the scene (None when there are none). `verdicts` uses it for the error clause (T against the condition, within 1 mm), reported as `detail["<scene>/median_err"]`. The bias clause stays per object (within 2 mm) as `detail["<scene>/<obj>/bias"]`. These two keys replace the old `<scene>/<obj>/geometry`. `rates_table` keeps its per-object `median_err` for the tables.
2. `verdicts(rep, cond=PRIMARY)` (ruling 2): C-1 and C-2 are evaluated for `cond`; the detail dicts key the compared value by the condition name (`{"T": t, "<cond>": p, "ok": ok}`, so the primary's detail still reads `P_whole`). C-3 does not depend on `cond`.
3. Fail closed (ruling 3). A scene of `CONFUSABLE` or `CLEAN` that is not in `rep["rates"]` (also a scene passed with no rows) gives `detail["<scene>/missing"] = {"ok": False}` and `holds` False, for C-1 and C-2 separately. A clause whose T value or compared-condition value is None (no estimates, or no non-gross estimates) is False: the median-error clause, the per-object bias clauses, and the ones that already behaved so.
4. `EPS = 1e-9` slack on every "at most / within / at least" comparison of the verdicts, not only the median clause (half of T, 10% overall, T plus 2 points, 1 mm, 2 mm, C-3's 0.8), so a value exactly on a threshold is not decided by rounding. On the floating-point note: `abs(0.012 - 0.013)` evaluates to 0.0009999999999999992 (inside 1 mm) but `abs(0.011 - 0.012)` to 0.0010000000000000009 (outside), so it depends on the pair; a test now uses the second pair.
5. `report()` (ruling 4): no pairs for a condition that a scene lacks, and the projection skips a condition without a wrong-body rate in the attribution's scene (before: `TypeError` on `None / float`).
6. `render_markdown` (ruling 4 and 2): each per-prompt cell is now `<wrong-body> (<median err mm>) f<failed rate>` (for example `0.14 (12.3) f0.00`), the section title carries the legend `f<failed rate>`; under `## Verdicts` an "Exploratory C-1" block prints one line per condition from `rep["verdicts_exploratory"]` when it is present: `- C-1 [P] (exploratory): False {detail}`.

`pilot/scripts/analyze_grounding.py`: imports `PRIMARY`; after `rep["verdicts"] = verdicts(rep)` it sets `rep["verdicts_exploratory"] = {c: verdicts(rep, c)["C-1"] for c in rep["conditions"] if c not in ("T", PRIMARY)}`, exactly as ruled (so it is also in the JSON).

`pilot/tests/test_grounding_stats.py` (14 tests now). Changes to the brief's five tests: the fixture `_rows()` only, namely P_whole's soup and tomato error 0.012 -> 0.0125 (so the scene-pooled gap to T's 0.013 is 0.5 mm, not on the 1 mm edge) and a `bias_d` on the cheese and tomato rows (the fail-closed bias clause needs a value for every object; no `k_true` added, so `truth_k_by_object` assertions are unchanged); `@pytest.mark.usefixtures("scene1_only")` on `test_report_verdicts_and_markdown` (the fixture holds scene 1 only, so the prompt lists are restricted to it for that test; its assertions are untouched, both C-2 branches still run); and its C-2 comment now describes the pooled numbers. Everything else of the five is verbatim. My earlier additions were reworked and new ones added:
- `scene1_only` fixture, `_full_rows` and `_by_scene` helpers;
- `test_verdict_clauses_fail_independently` now pins the pooled error clause (T's soup and tomato 2.5 mm tighter fails it; the clean prompt alone 2.5 mm off does not move it; exactly 1 mm apart passes) and the per-object bias clause;
- `test_verdicts_for_an_exploratory_condition` (ruling 2): a P that is worse than P_whole in the per-prompt rate, the overall rate, the pooled error and the soup's bias gives `verdicts(rep, "P")` False in C-1 and C-2 while the primary and `verdicts(rep, PRIMARY)` are unchanged; the exploratory lines render;
- `test_a_missing_scene_fails_closed` (ruling 3): a scene-1-only report has C-1 and C-2 `holds` False with `scene2/missing`, while scene 1's own clauses are True; a scene with no rows counts as missing;
- `test_a_clause_without_values_fails_closed` (ruling 3): P_whole without non-gross soup estimates fails that object's bias clause; without any in the scene it fails the median clause; the same on T's side; a prompt absent from the report fails C-1;
- `test_verdicts_hold_on_a_complete_report`: a positive control with every prompt of both real lists (scene 2 has 7), C-1, C-2, C-3 True; butter wrong in 3 of 4 states fails only `scene2/butter_1` (protects the constants);
- `test_report_skips_a_condition_missing_from_a_scene` (ruling 4) and `test_markdown_cell_has_the_failed_rate` (ruling 4); `test_load_rows_skips_invalid_states` and `test_c3_bar_and_weakest_scene` as before.

### Covering tests and output

RED first (new and changed tests against the unchanged module), `pilot/run.sh pytest tests/test_grounding_stats.py -q`: `6 failed, 8 passed`, each for the intended reason: `KeyError: 'scene1/median_err'`, `TypeError: verdicts() takes 1 positional argument but 2 were given`, `assert (True is False)` (a missing scene did not fail), `KeyError: 'scene1/alphabet_soup_1/bias'`, `TypeError: unsupported operand type(s) for /: 'NoneType' and 'float'` (the projection), and the cell without `f1.00`.
GREEN after the implementation, same command: `14 passed in 6.54s`.
Full pure suite: `pilot/run.sh pytest tests -q` -> `139 passed, 43 skipped, 5 warnings in 26.48s` (125 baseline + 14; the 5 warnings are the same third-party ones, none from cap_pilot or the tests).
Mutation check on a scratchpad copy (repo untouched, copy deleted): 17 mutants of the new logic, among them median clause off or without EPS, median and bias clauses failing open on None, a missing scene skipped in C-1 or C-2, the wrong-body, overall, bias and median clauses each ignoring `cond`, projection without the missing-condition guard, pairs for a condition the scene lacks, failed rate dropped from the cell, exploratory lines not rendered, gross estimates included in the pooled median, the T = 0 branch loosened. Three survived the first version of the exploratory test (the overall, bias and median clauses ignoring `cond`); that test was extended and all 17 are now killed, the unmutated module passes.

### Analysis smoke after the fix

`pilot/run.sh python scripts/analyze_grounding.py --scene1 $SCRATCH/g_smoke1 --scene2 $SCRATCH/g_smoke2b --out $SCRATCH/g_smoke_report` (same files as before; the report was overwritten): exit 0, 2.1 s, empty stderr. The markdown now has the failed rate in every cell (for example scene 2 `ketchup_1` under `P_strict`: `0.00 (-) f1.00`), the C-2 line with the `<scene>/median_err` and `<scene>/<obj>/bias` keys, and under Verdicts the five exploratory C-1 lines (P, P2x, P2x_strict, P2x_whole, P_strict), all False on these 2-state files. In the JSON the only differences from the pre-fix report are the new `scene_median_err` and `verdicts_exploratory` keys and the content of `verdicts`; every other section is identical. A scene-1-only invocation exits 0 and prints `scene2/missing` in C-1, C-2 and each exploratory line.

### Observations for Task 5 (no action taken)

- Fail-closed has a consequence worth knowing: the per-object bias clause covers every object of the scene and needs a value under T as well, so an object that T never grounds on its own body (no T value) fails its bias clause even where P_whole is the one that works. That follows the ruling; the per-object medians and biases stay in the JSON for reading it.
- The pooled median compares different subsets when the conditions differ in how often they hit the right body. On the smoke, scene 1's pooled non-gross median is 11.3 mm for T against 0.8 mm for P_whole only because P_whole's tomato sauce and one soup estimate are gross and what is left is mostly the cream cheese. A C-2 failure on the error clause can therefore reflect the identity change, not a geometry change; the results document should read it next to the per-object medians in the tables.
- A scene-2-only interim report (scene 2 finishes first) now always shows C-1 and C-2 False, with `scene1/missing` in the detail; read its per-scene detail entries for scene 2, not `holds`.
- The ledger's Task 4 log line (8 tests, 133 passed) predates this fix; the controller can log 14 tests in the file and 139 passed.
- Still untouched: everything under `outputs/pilot/grounding_scene1` and `grounding_scene2` (no reads, no writes this round).
