# Task 6 report: statistics and the report driver (`observe_stats.py`, `analyze_observe.py`)

STATUS: DONE_WITH_CONCERNS

The module and the driver are the brief's code blocks, unchanged. Two numbers in one brief test were wrong against the brief's own row construction; both were measured and corrected in the test (no module change, no threshold touched). The report runs on both smoke outputs. Concerns are listed at the end; none blocks Task 7.

## Files

Created in the repo (nothing else in the source tree touched; `diff -rq snapshots/amendB snapshots/task6` lists exactly these three under `pilot/`, plus `docs/.../2026-10-01-observe-subtask-design.md`, which the controller edited at 22:40 and which is not part of this task):
- `/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/cap_pilot/observe_stats.py` (255 lines, md5 `e77ef5e6cca390962693c3e5b354487b`): brief lines 152-406, `diff` against the brief empty.
- `/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/scripts/analyze_observe.py` (33 lines, md5 `047b4b68c56d727033b012903b6390b8`): brief lines 413-445, `diff` empty.
- `/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/tests/test_observe_stats.py` (125 lines, md5 `6f615566c7e07fae25b767cb44124882`): brief lines 16-140 plus the two corrections below (`diff` against the brief is exactly lines 90 and 94).
- As in Tasks 1 and 5, the `# pilot/...` label line at the top of each block is dropped (no file in the codebase carries one).

Outputs written by the Step 5 report runs (the brief's command shape, `--out` inside the smoke directory): `outputs/pilot/observe_smoke2c/report.{json,md}` and `outputs/pilot/observe_smoke2/report.{json,md}`.
Scratch (not in the repo): `/tmp/claude-1001/-data-home-yanzezhang-Documents-RoboticAgent-Friday/28bbe534-ae51-4970-8316-c1cc978f0a65/scratchpad/t6_*` (probes, edit script, report stdout/stderr).

## Commands and summary lines (repo root, through the wrapper; no git, no servers, no measurement script, no subagent)

1. Step 1: `sed -n 16,140p .superpowers/sdd/2026-10-01-observe-subtask/task-6-brief.md > pilot/tests/test_observe_stats.py`
2. Step 2: `pilot/run.sh pytest tests/test_observe_stats.py -q` -> `5 failed in 0.12s`, every one `ModuleNotFoundError: No module named 'cap_pilot.observe_stats'`.
3. Steps 3 and 4: `sed -n 152,406p <brief> > pilot/cap_pilot/observe_stats.py`; `sed -n 413,445p <brief> > pilot/scripts/analyze_observe.py`; `diff` of each against the brief block: empty.
4. Step 5, first run: `pilot/run.sh pytest tests/test_observe_stats.py -q` -> `1 failed, 4 passed` (`test_resolution_table_primary_and_variants`, see the changed numbers).
5. After the two corrections: `pilot/run.sh pytest tests/test_observe_stats.py -q` -> `5 passed, 5 warnings in 4.74s`.
6. Whole non-slow suite: `pilot/run.sh pytest tests -q` -> `182 passed, 51 skipped, 5 warnings in 26.47s` (177 before + the 5 new).
7. Report on the eleven-view smoke: `pilot/run.sh python scripts/analyze_observe.py --scene2 ../outputs/pilot/observe_smoke2c --out ../outputs/pilot/observe_smoke2c/report` -> exit 0, stderr only library warnings.
8. Report on the two-state smoke: `pilot/run.sh python scripts/analyze_observe.py --scene2 ../outputs/pilot/observe_smoke2 --out ../outputs/pilot/observe_smoke2/report` -> exit 0, same.
9. Step 6: `bash .superpowers/sdd/2026-10-01-observe-subtask/snap.sh task6` -> `/data/home/yanzezhang/Documents/RoboticAgent/Friday/.superpowers/sdd/2026-10-01-observe-subtask/snapshots/task6`

## Changed test numbers (both in `test_resolution_table_primary_and_variants`; the module is byte-identical to the brief; no verdict threshold touched)

The first failure hid the second (an assertion error stops the test), so after measuring the failing value I measured every later assertion of that test on the unmodified code (`t6_probe_control.py`) before editing.

1. Line 90, `control_own_kept`: brief expects `1.0`; **measured `0.5`** (`{'point': 0.5, 'ci': [0.0, 1.0], 'n': 2}`). Row construction: the two controls are P8 and P9 on the own body (alphabet soup, one candidate at (0, 0)). P8's A-S lands on the candidate: resolved on the own body, kept. P9's A-S and A-C both estimate (0.5, 0.5) (the basket): neither agrees with the candidate, the first joins the pool, the second agrees with it, so the rule adopts the basket (`adopted_view` A-C, `adopted_with` `view:A-S`, landing `basket_1`): resolved on a wrong body, the right home estimate disturbed. Kept = 1 of 2. `_rows()` itself says "2 controls: own kept, own disturbed", and the spec's D-3 defines the quantity as "the share of right home estimates that the rule keeps right". Changed to `0.5`, comment rewritten to say why.
2. Line 94, precision of the look-alike block under `order=("S180", "A-C", "A-S")`: brief expects `1 / 4`; **measured `0.0`** (resolved 1.0 and `adopting_view` `{'A-C': 3, 'S180': 1}`, the other two assertions of the line above, hold). Row construction: P1-P3: S180 at (0.5, 0.5) agrees with no candidate and joins the pool, A-C at (0.5, 0.5) agrees with it, so the pair is adopted on the basket (not the own body). P4: S180 comes first and sits on the tomato-sauce candidate, so it is adopted on the tomato sauce (not the own body). 0 of 4 on their own body (the primary order gets 3 of 4). Changed to `0.0`, comment explains.

The pre-flight row in progress.md ("T6 self ... consistent after pre-flight fixes of the counts") did not catch these two.

## What the smoke reports show

`observe_smoke2c` (one state, 3 working objects, 11 views each; 1 triggered, 2 controls; all three home estimates on the own body):
- Trigger: W, X2, X3, X4, primary all 0.333 (the ketchup fires; D 0.000); recall `-` (no off-body home estimate in the sample), false alarm 0.333.
- Resolution (primary order): the 1 doubt resolved, precision 1.0, adopted on A-C after 2 views taken (A-S has no IK solution; A-S2 was taken first and disagreed), first-view share 0.0; look-alike block n 0. Controls 2/2 resolved on A-S2 at the first view; own-body home estimates kept 1.000; family-only and S-only variants resolve and are right.
- Per view: A-S 0/3 and S180 0/3 available (no IK solution), the other nine 3/3; S tier available and free in truth 0.667 (n 18), C tier collides in truth given available 0.000 (n 15); no available view collides in truth.
- Value of availability: 0 bad doubts (nothing to recover); cost 11.0 views per object, Molmo latency mean 0.746 s, Molmo "none" rate per view up to 0.333 (A-C2, Ctop, S0, S90).
- Verdicts: D-1 False (recall null), D-2 False (nulls), D-3 False (precision 1.0, control_own_kept 1.0, but scene 1 missing), D-4 False (S 0.667): all False, as the brief says for a one-scene report.

`observe_smoke2` (two states, 6 objects, 9 views each, before the eleven-view change): the same shape. Its numbers equal what Task 5 recorded from the raw rows, an independent check that the module reads the records correctly: A-S available 1/6, A-C 5/6, S180 0/6, the other six 6/6; S tier 19/30 = 0.633, C tier 23 available with 0 colliding; both doubts resolved at the first view (A-C, A-S); controls 4/4 resolved (A-C x2, S90 x2); Molmo latency mean 0.815 s; "none" answers 6 of 54 views; verdicts all False.

Extra check in scratch (not a deliverable): the two-scene path on real rows, `scene1` = `observe_smoke1`, `scene2` = `observe_smoke2c`, runs and dumps JSON with `allow_nan=False`: scene 1 D-1 recall 1.0 (both tomato-sauce rows fire), D-3 precision 0.0 (both tomato-sauce doubts resolved on the ketchup, the expected shared error of Task 5's notes), D-4 S 0.867.

## Self-review

- Transcription: module and driver identical to the brief's blocks (`diff` empty), so the interfaces of the brief's "Produces" line all exist (`SEMANTIC`, `RULES`, `VARIANTS`, `EPS`, `load_rows`, `kind_of`, `objects_frame`, `views_frame`, `trigger_table`, `resolution_table`, `reachability_table`, `value_of_availability`, `report`, `verdicts`, `render_markdown`). The module passes the stored record list to `adoption` once (`resolution_table`), and `value_of_availability` makes one copy per record (not per name), so the twin guard by identity holds for 7-record and 11-record doubts. `views_frame` reads `latency_s`, as asked.
- Against the spec (Section 4): D-1 to D-4 clauses and thresholds match, inclusive, fail closed. Scratch check of the positive path and boundaries (`t6_verdict_paths.py`): all four hold when both scenes pass; recall 0.70 / rate 0.40 / resolved 0.50 / precision 0.80 / first-view 0.60 / all-doubts 0.90 / control 0.95 / S 0.90 / C 0.05 hold exactly, 0.001 on the wrong side fails; a `None` value or a missing scene fails only that clause.
- Rows without observation, a scene with rows but none observed, and `report` JSON with `allow_nan=False` all work (scratch). Time: `report()` 7.0 s for two scenes of 1040 synthetic rows each.
- Hygiene: every Python command went through `pilot/run.sh` (the edit script and probes too; stdlib `sed`/`grep`/`diff` for text). No git. The only bytecode I created outside the pytest ones, `pilot/tests/__pycache__/test_observe_stats.cpython-312.pyc` (from a probe importing the test module), was removed; `snap.sh` strips `__pycache__` anyway. Servers not touched.

## Concerns

1. Two brief test numbers were defective (above); fixed in the test with measured values. If the controller's review prefers keeping the brief's intent for the control, P9 would have to change instead; I took the row construction (and its own comment) as the truth.
2. `report({"scene2": []})` raises `KeyError: 'observed'` (measured): a scene file with zero usable rows (an empty `observe.jsonl`, or only `invalid` rows) kills `analyze_observe.py` with a traceback instead of a message. The brief's driver only guards a missing file. A normal run cannot hit it; a two-line guard in the driver (`if not rows[s]: raise SystemExit(...)`) would be the fix if wanted. Not changed (brief code).
3. The brief's tests assert only `holds is False`; nothing in the repo pins the positive verdict path or the inclusive thresholds (I verified both in scratch, above). A reviewer may want one small test with a passing synthetic `rep`.
4. Section 4 items the brief's module does not compute or its markdown does not print (JSON has some): the markdown omits the 2 cm / 4 cm adoption-rule variants (`resolution_tol`) and the per-prompt resolution split, both in the JSON; the reachability table has no colliding pairs' names and no separate "free against the planning state given IK ok"; value of availability has no per-view resolution-rate-when-available (only `own_when_available`); the markdown prints `cost`, by-band and by-crowding as raw JSON with long floats. None affects D-1 to D-4; Task 8 should read the JSON for the first two.
5. Reading per-view tables on the full runs: S180 / S0 / C180 / C0 are recorded only for multi-candidate doubts (7 records for a single-candidate doubt), so their `n` is smaller than the A views' (the A records stand in for those poses, pooled under the A names); the S-tier and C-tier pools of D-4 count records, so a single-candidate doubt contributes 4 S and 3 C records, a multi-candidate one 6 and 5. `observe_smoke2c` predates Amendment B (its single-candidate doubts hold both the A records and the family twins, 11 records), so its per-view `n` is 3 for every name.
6. `load_rows` reads the whole file into memory (about 180 MB over the two full runs by Task 5's estimate, dominated by the 200-entry SAM3 instance lists); fine on this machine, noted for Task 7.


## Fix round 1

STATUS: DONE_WITH_CONCERNS (every item of the controller's list is done; concerns at the end)

Source files changed: `pilot/cap_pilot/observe_stats.py` (340 lines, md5 `880a76acaefffbd1d32c5fd1dba840e9`), `pilot/scripts/analyze_observe.py` (35 lines, md5 `01efdaa229bfaadff08ae423e2d2788e`), `pilot/tests/test_observe_stats.py` (471 lines, md5 `043c3dce784e95dec047a498d3d66a84`). Nothing else in the source tree; nothing under `outputs/pilot/observe_scene*` read or written; no git, no subagents. Outputs rewritten by the commands asked for: `outputs/pilot/observe_smoke2d/report.{json,md}`. The module is no longer the brief's block (this round is the controller's decision list). The test file now has 41 tests: the brief's 5 (two of them edited for renamed keys, see below) and 36 new cases (19 new test functions, one of them parametrized into 18 cases). The brief's `_view` helper gained optional keywords (`same_as`, `pairs_true`, `wall_s`, `ik_ok`) with the old defaults. Paths below: `M` = `pilot/cap_pilot/observe_stats.py`, `T` = `pilot/tests/test_observe_stats.py`, `D` = `pilot/scripts/analyze_observe.py`.

### Items

| item | what changed | where |
| --- | --- | --- |
| I-1 positive path and thresholds pinned | fixture `_pass_rows` (per scene 58 rows: 7 look-alike doubts, 20 own-body controls, 1 wrong control, 30 quiet own-body rows); a two-scene test asserts all four `holds is True`, every detail value non-None, and the exact values (recall 7/8, rate 7/58, resolved 6/7, precision 1.0, first-view share 5/6, control kept 1.0, S 117/122, C 0.0); a table-driven boundary test (9 thresholds x each scene = 18 cases) over a hand-built report: at the threshold the clause holds, 0.001 beyond fails only that clause, `None` fails it; `THRESHOLDS` pinned to the pre-declared numbers | T:144 `_pass_rows`, T:167 `_scene_rep`, T:180 `THRESHOLD_CASES`, T:184 `test_all_four_clauses_hold_on_a_passing_pair_of_scenes`, T:223-236 boundary test, T:238 `test_thresholds_table_is_the_predeclared_one` |
| M-4 JSON safety | `json.dumps(rep, allow_nan=False)` (no `default`, so plain Python types too) on the fixture report; `_num` turns a NaN mean into `None` (a record set without `wall_s` is tested) | T:202, M:41 `_num`, T:365 `test_cost_projection_and_record_count` |
| I-2 conditions | `home_kinds_by_condition` (value counts of `kind_of` per H / T / P2x) and `own_body_share_by_condition` (`_ci` over parents) per scene; the CI is checked against a hand-run `cluster_bootstrap_mean` with merged parents | M:16 `CONDITIONS`, M:68 `conditions_frame`, M:225-226 in `report`; T:251 |
| Reachability per view | `free_est_rate` (available over the IK-reachable records, a CI); `colliding_pairs_true` (five most frequent "a\|b" pairs over available records that collide in truth, counted once per record, ties by name); the frame gains `pairs_true`, `agrees`, `wall_s` | M:157 `_top_pairs`, M:163-180 `reachability_table` (M:171, 173), M:93-95 `views_frame`; T:316, T:334 |
| `agrees_when_available`, `own_when_available` CI | share of available records whose chosen estimate is within `AGREE_M` (inclusive, the adoption rule's test) of a stored candidate, with CI; a record without an estimate counts as not agreeing; `own_when_available` is now a CI dict (`point`, `ci`, `n`), same point as before | M:93 (`agrees`), M:174, T:316, T:426 `test_agrees_is_the_adoption_rules_test` (0.03 m in, 0.031 m out, same decision as `adoption`) |
| CIs (M-5) | `first_view_ci` beside `first_view_share` (over the resolved rows); per-prompt trigger shares keep their floats and gain `n_off_body` (recall's denominator; `n` was already there) | M:121 (in `_block`), M:105 (`trigger_table`); T:288, T:277 |
| Markdown | 2 cm / 4 cm lines ("variant adoption tolerance 2cm"), per-prompt table for the primary resolution, `agrees with a candidate when available` column (and `free vs planning given IK ok`, `own body` with CI), colliding-pairs lines, conditions table, "agreed with" and "agreed with, W fired" columns, the projection line | M:286-340 (M:293 conditions, M:306 control line, M:314 tolerance lines, M:316 per-prompt table, M:328 pairs, M:335 projection); T:384, T:450 (cell contents, not only labels) |
| Time projection | `cost.observation_time_s_per_resolved_doubt` = `views_used_mean` x (`molmo_wall_mean_s` + `render_reach_allowance_s`), the first two over the primary rule's resolved doubts / all view records, the allowance 0.5 s (`RENDER_REACH_S`); labelled a projection in the `report` docstring and as "Projection (not a measurement)" in the markdown | M:18, M:208-236 (M:233); T:365 |
| M-1 | the driver stops with `no usable rows in <file>` when a scene file is empty or holds only invalid states; docstring says so | D:23-24, D:3; T:401 (empty, invalid-only and missing file; no output written) |
| M-2 | a missing scene sets `detail[scene] = None` for every clause (JSON `null`) | M:257; T:244 |
| M-3 | two fixture doubts have the seven-record shape (`same_as` on A-S / A-S2 / A-C / A-C2, no S180 / S0 / C180 / C0): L6, a lone disagreeing A-S twin with every other record unavailable (but agreeing with it, so taking them would "resolve"), stays unresolved under `primary`, `family_only` and `S_only`, 1 view used; L7, A-S disagreeing and A-S2 agreeing, resolves at the second view on A-S2 / S90 / A-S2 | T:134 `_views`, T:144, T:205 |
| M-6 | `control_wrong_confirmed` = among controls whose home estimate is off its body (kind != own), the share resolved on a body other than their own; an unresolved one is in the denominator and not confirmed; markdown label "wrong home estimates confirmed by agreement"; fixture row WC1 (wrong control, corrected) and a 3-row test (confirmed, corrected, unresolved: 1/3, where the old resolved-only share gives 1/2) | M:151-153, M:306; T:144 (WC1), T:301 |
| M-7 | `value_of_availability` pools over triggered doubts only (filter moved before the pooling); keys `unavailable_share_by_band_doubt_weighted`, `n_doubts_by_band`, `unavailable_share_by_crowding_doubt_weighted`, `n_doubts_by_crowding` (sorted) | M:183-205 (M:190); T:98 (the brief's key assertion renamed), T:352 |
| M-8 | `cost.views_per_observed_object` renamed `records_per_observed_object`; `views_used_mean` added | M:230 |
| M-9 | `arbitration` renamed `agreed_with` (molmo / text / view); `agreed_with_w_fired` restricted to doubts whose `trigger["W"]` is true (`W` carried into the resolution records) | M:110-124, M:138; T:81 (the brief's assertion renamed), T:288 |
| M-10 | `n_primary` beside `n_triggered`; the header reads "N fired the primary trigger, N observed as triggered, N observed as controls" | M:223, M:290; T:251 (a primary-fired row with no centre makes 8 vs 7), T:450 |
| Nits | `THRESHOLDS` module table (`recall_min`, `rate_max`, `resolved_min`, `precision_min`, `first_view_share_min`, `precision_min`, `control_own_kept_min`, `S_available_free_min`, `C_collides_max`) used by `verdicts`; `import pytest` kept (parametrize, raises) | M:19-24, M:247-276 |

Also added (not on the list, found by the mutation sweeps below): `test_control_own_kept_counts_an_unresolved_control_as_kept` (T:435; the brief's rule that an unresolved own-body control counts as kept, which the pre-declaration's D-3 states and no earlier test pinned) and an `ik_ok` keyword on `_view` so that a record without an IK solution can be built.

The two brief tests edited for renamed keys: T:86 (`la["arbitration"]` -> `la["agreed_with"]`) and T:107 (the value-of-availability key set -> the four new keys). No other brief assertion changed this round; the two measured number corrections of the first round stand (T:90, T:94).

### Commands and summary lines (repo root, through the wrapper)

1. Red run after the tests were written, before the module change: `pilot/run.sh pytest tests/test_observe_stats.py -q` -> `16 failed, 22 passed` (each failure for the intended reason: missing key, `THRESHOLDS`, old `control_wrong_confirmed` denominator `2 == 3`, old cost key, missing labels, `KeyError: 'observed'` through the driver on an empty scene); the 22 passes were the brief's three unchanged tests, the 18 boundary cases and the driver end-to-end test (they pin behaviour that was already right).
2. After the module and driver changes: `38 passed`; after the test additions that followed the mutation sweeps: `pilot/run.sh pytest tests/test_observe_stats.py -q` -> `41 passed, 5 warnings in 17.27s` (also `41 passed` with pandas `FutureWarning` promoted to an error).
3. Pure suite: `pilot/run.sh pytest tests -q` -> `218 passed, 51 skipped, 5 warnings in 41.63s` (182 before this round - 5 + 41).
4. Report: `pilot/run.sh python scripts/analyze_observe.py --scene2 ../outputs/pilot/observe_smoke2d --out ../outputs/pilot/observe_smoke2d/report` -> exit 0, stderr only library warnings; `report.json` 32416 bytes (written with `allow_nan=False`), `report.md` 6018 bytes.
5. `bash .superpowers/sdd/2026-10-01-observe-subtask/snap.sh task6fix` -> `/data/home/yanzezhang/Documents/RoboticAgent/Friday/.superpowers/sdd/2026-10-01-observe-subtask/snapshots/task6fix`

### Mutation sweeps (scratch copies of the pilot tree under the scratchpad; the repo was not touched; scripts `t6_mutate*.py`)

70 mutants of the fix-round code (denominators, definitions, thresholds, key wiring, markdown columns, the driver guard), each run against the test file with `-x`. Sweep 1: 47 of 50 killed; the survivors were real test gaps and were closed: M01 (an unresolved own-body control counted as not kept), M09 (`first_view_ci` over all rows instead of the resolved ones), M22 (pairs of unavailable records: the fixture pair sorted past the top-five cut). Sweep 2 (those three plus 20 new, mostly markdown wiring): 19 of 24 killed incl. the baseline-excluded; survivors R08 (free-vs-planning column showing `available`: every synthetic record had an IK solution), R19 (clustering the condition CI by layout id: layout ids mapped 1:1 to parents), R20 (`n_off_body` equal to the primary count by coincidence: 5 and 5), R15. Sweep 3 after closing R08 / R19 / R20 in the test data: all three killed. Final: 69 of 70 killed; the survivor R15 (`free_est_rate` read from `reach.free_est` instead of `available`) is an equivalent mutant: for every IK-reachable record `reachability()` sets `free_est == available`. The baseline (unmutated) run passes in every sweep.

### What the smoke2d report shows (one state, 3 working objects, one 11-record doubt and two 7-record controls)

- Header: "3 working objects, 1 fired the primary trigger, 1 observed as triggered, 2 observed as controls"; the conditions table: H, T, P2x all 1.000 on the own body (n 3).
- Resolution: the one doubt (the ketchup, own-body home estimate, a false alarm) resolved on A-C after 2 views (A-S unavailable, A-S2 taken first), precision 1.0, first-view share 0.0 [0.0, 0.0] (n 1), agreed with Molmo's choice (W fired: yes); controls 2/2 resolved on A-S2 at the first view, own-body kept 1.000, "wrong home estimates confirmed by agreement" `-` (no wrong control); the 2 cm and 4 cm tolerance lines and both variants resolve the doubt, rightly; per-prompt table: ketchup, n 1.
- Per view: A-S and S180 unavailable (IK 0.000), A-S2 / A-C / A-C2 / S90 / S-90 / Ctop 3/3 available, S180 / S0 / C180 / C0 have n 1 (the one 11-record doubt) against n 3 for the A views, as predicted; `agrees with a candidate when available`: A-S2 0.667, A-C 0.667, A-C2 1.000, S90 1.000, S-90 0.667, Ctop 0.667; no colliding pairs; S tier available and free 0.714 (n 14), C tier collides 0/11.
- Value of availability: 0 bad doubts; unavailable share of the doubt's records 0.182 over 1 doubt (band blocked, crowding 2). Cost: 8.33 records per observed object, 2.0 views used per resolved doubt, Molmo wall time 1.68 s per view; projection 4.4 s per resolved doubt (2.0 x (1.68 + 0.5)).
- Verdicts: all False (scene 1 missing); the details now read `"scene1": null`.

### Self-review (fix round)

- Behaviours kept: the first-round results (recall, rate, resolved, precision, first-view share, S and C tier) are unchanged on the brief's rows (the brief's tests still pass with only the two key renames); the verdict clauses are the same comparisons, now reading `THRESHOLDS` (the numbers equal `docs/capability-observe-predeclaration.md` lines 23-26).
- Every new float is a Python float or `None`; the fixture report passes `json.dumps(..., allow_nan=False)` without a `default`.
- Plain-python slips (stdlib only, nothing imported from the pilot, nothing in the repo changed): one `python3 - <<EOF` text surgery on a scratch sweep script (to derive the second sweep from the first; the third was derived through the wrapper), and an empty `python3 - <<EOF` in a command I composed carelessly (ran no code). Every pilot import and every test run went through `pilot/run.sh`. `py_compile` through the wrapper left bytecode next to two sources; removed. `pyflakes` is not installed, so unused imports were checked with a small AST script (none).
- Timing: `report()` takes 9.7 s for two scenes of 1040 synthetic rows each (7.0 s before this round), so the full-run analysis stays in seconds plus the file load.

### Concerns

1. Shape and name changes downstream text must follow: `own_when_available` is now a `{point, ci, n}` dict (was a float; the point is unchanged), `arbitration` -> `agreed_with`, `cost.views_per_observed_object` -> `records_per_observed_object`, `unavailable_by_band` / `unavailable_by_crowding` -> the four doubt-weighted keys (and these now pool the triggered doubts only, so they differ from round-one numbers that also pooled the controls). The markdown's first-view column shows the CI string; the float `first_view_share` stays in the JSON (the verdict reads it).
2. Denominators differ on purpose and are in each dict's `n`: `agrees_when_available` is over all available records (a record without an estimate counts as not agreeing, since it stops nothing), `own_when_available` over the available records that have an estimate (as before). A reader comparing the two columns should look at the `n`.
3. "Per-prompt shares in the trigger table ... gain `n`": `n` was already in the dict; I read the finding as the missing denominator of `recall` and added `n_off_body`. If another `n` was meant (one per share), say so.
4. `molmo_wall_mean_s` is the mean over all of the scene's view records (available and hypothetical, doubts and controls), as defined; the projection multiplies it by the doubts' mean views used, so it is a per-doubt figure for the primary rule only.
5. The library `report({"scene": []})` still raises `KeyError` on zero rows; only the driver guards it, as M-1 asked.
6. One equivalent mutant remains (R15, above); `AGREE_M` inclusivity of `agrees` is pinned against `adoption` at 0.03 m exactly.
