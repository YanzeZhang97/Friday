# Final-review fix wave: report

Base: snapshot `head-final` (identical to the tree before this wave; checked with `cmp` on every touched file). The ruling held:
- `grounding.py`, `grounding_measure.py`, `perception.py` and `scripts/measure_grounding.py` are unchanged (md5 before and after). Their sha1[:12] still equal `meta.json`'s pins: ec31683e6aac, c432761c9646, d836b2fb2129.
- Nothing under `outputs/pilot/` was written: no file there is newer than `grounding_report.json`, and its md5 is unchanged (json 4de7cd25..., md 9d2c966e...).

Files changed:
- `pilot/cap_pilot/grounding_stats.py`
- `pilot/cap_pilot/harness.py`
- `pilot/scripts/analyze_grounding_loop.py`
- `pilot/scripts/analyze_grounding.py`
- `pilot/tests/test_grounding_stats.py`
- `pilot/tests/test_grounding.py`
- `pilot/tests/test_harness.py`
- `docs/capability-grounding-results.md`
- `~/.claude/projects/-data-home-yanzezhang-Documents-RoboticAgent-Friday/memory/MEMORY.md`

## What changed, per item

1. **`loop_verdict` fails closed.**
   - New helper `_failure_share(att)` returns None when `att["n_calls"] == 0`, and also when `att["n_fail"] == 0`. The second case is the brief's parenthetical: a text run with no failures gives share None and holds False.
   - `share_halved = st is not None and sp is not None and sp <= 0.5 * st + EPS`, and `holds = ci_above_zero and share_halved`.
   - `share_text` and `share_point` stay in the dict and may be None.
   - Tests: the brief's `test_loop_verdict_rules` and `test_loop_verdict_bounds` gain `n_calls`. The text run without failures now asserts `share_text is None`, `share_halved False` and `holds False`.
   - New test `test_loop_verdict_fails_closed_on_an_empty_attribution`: an empty point attribution (`n_calls 0`) gives `share_point None` and `holds False`, and the same holds on the text side.
2. **`attribute_calls` reports `n_unmatched`.** These are calls whose perception tag is missing, and they count in nothing else.
   - `loop_report` carries `n_calls = {"text": len(run_a.calls), "point": len(run_b.calls)}`. This was an int, the text run's count. It also carries `n_unmatched = {"text", "point"}`.
   - The markdown prints them: "Calls without a perception record (not attributed): text u of n, point u of n".
   - `test_attribute_calls_and_projection`: the expected dict gains `n_unmatched: 0`. Two cases are added. A failed call with a missing tag gives `n_unmatched 1` and leaves the other counts unchanged. With no `perception.jsonl` at all: `n_calls 0`, `n_unmatched 4`, success None.
   - `projection()` and `report()` read fields by name, so they tolerate the key. Checked in the tests: `projection({**att, "n_unmatched": 12}) == projection(att)`, and `test_report_skips_a_condition_missing_from_a_scene`'s attribution now carries `n_unmatched`. The stage-1 re-run below confirms it on the real data.
3. **Plan-level pairing.**
   - New `paired_success_plans(plans_a, plans_b, n_boot=500, seed=0)`: b minus a by `(layout_id, k, plan)`, `parent_id` from run a, parent-cluster bootstrap. Returns `{"point", "ci", "n", "success_a", "success_b"}`, which is None / [None, None] / 0 / None / None for an empty pairing or an empty frame.
   - `loop_report` adds `paired_success["plans"]` and `n_unpaired_calls = {"text": calls in text not in point, "point": calls in point not in text}`.
   - The markdown has a "by plan" line, and the unpaired counts sit on the "by call" line.
   - `loop_verdict` still reads `paired_success["all"]` (call level, as pre-declared).
   - Test `test_paired_success_plans_pairs_by_state_and_plan`: (M, 1, direct) is in run a only and (N, 0, direct) in run b only, so neither is paired. n is 4, the mean 0.5, the CI [0.5, 0.5] (each parent's mean difference is 0.5), and the empty pairings give the None result. The loop-report test's synthetic runs now carry plans: by plan 0.5 [0.0, 1.0], n 4, against 0.6 by call.
4. **C-3 fails closed.**
   - `verdicts` walks the scenes of `CONFUSABLE`. A scene missing from `rep["detector"]` gets `detail["<scene>/missing"] = {"ok": False}`, the same form as C-1 and C-2. A present scene gets `detail[scene] = {"auc", "ok"}`, and a None AUC is not ok.
   - `C-3 = {"auc": min over the scenes, or None unless every scene has one, "holds", "detail"}`.
   - `render_markdown` now prints C-3's detail after `auc=`.
   - Tests updated: `test_c3_bar_and_weakest_scene` uses both scenes and asserts the detail. `test_verdicts_hold_on_a_complete_report` asserts the detail. `test_a_missing_scene_fails_closed` now covers C-3 too: a missing scene, a scene without rows, a scene with one class (AUC None), and the markdown line.
   - Document: Section 1 item 7 and Section 7 item 9 now say that all three verdicts fail closed and that C-3's rule was changed after the final review. They add that the measured AUCs (0.763, 0.820) and the C-3 verdict (False) are unaffected. Item 9 also says that `grounding_report.json` predates the change.
5. **Loop markdown and JSON.**
   - The heading reads "## scene: text vs point (P paired calls; text run N calls, point run M calls)".
   - The verdict prints field by field: "C-4: holds False, ci_above_zero True, share_text 0.333, share_point 1.000, share_halved False".
   - `loop_report` maps a NaN identity or no-contact rate to None. `learning.jsonl` is now read once per run, not twice.
   - The script dumps with `allow_nan=False` and closes its file handles.
   - The identity line is relabelled "Identity-error rate among contacts and no-contact rate".
   - Tests: `test_loop_report_has_no_nan_and_counts_unmatched_calls` (no learning rows give None, `json.dumps(allow_nan=False)` passes, the markdown has no NaN, the unmatched counts are 1 and 1), and the updated markdown assertions in the loop-report test.
6. **The scripts fail with the path.**
   - `analyze_grounding_loop.py`: `run_dir()` checks the directory and then `calls.jsonl`, `plans.jsonl` and `perception.jsonl`, raising `SystemExit(f"missing {path}")`. Every pair is checked before anything is computed. An unknown scene gives `SystemExit("unknown scene 'x'; one of [...]")`, which was a KeyError before (the same class of failure as a misspelt run).
   - `analyze_grounding.py`: a missing `--scene1`/`--scene2` `grounding.jsonl` raises `SystemExit("missing <path>")`, and no scene at all raises `SystemExit("no scene given: ...")`.
   - An attribution run is reported on stderr and skipped in three cases: its scene is not analysed; it lacks `calls.jsonl` or `perception.jsonl`; or none of its calls has a perception record. In the last case `projection()` would divide by zero. Before, the skip was silent and only the missing `calls.jsonl` was checked.
   - `ROOT` is `normpath`ed, so the messages print clean paths.
   - Tests run in process with `runpy`: `test_analysis_scripts_name_the_missing_path` (a missing run, plans, perception and scene; no scene; nothing written), `test_analyze_grounding_reports_a_skipped_attribution_run` (stderr names the run; projection {}), and `test_analyze_grounding_loop_writes_strict_json` (end to end on synthetic runs, with JSON parsed by a `parse_constant` that raises on a NaN).
7. **The harness validates the name first.** `from cap_pilot.grounding import ..., GROUNDINGS` and `assert grounding in GROUNDINGS, f"unknown grounding {grounding!r}; one of {GROUNDINGS}"` sit right after the existing assert, before `os.makedirs`.
   - Test `test_harness_rejects_an_unknown_grounding_before_building_the_scene` is in `test_harness.py`, which is slow at module level. With `hz.Scene` monkeypatched to raise `RuntimeError("scene built")`, it expects the AssertionError and also checks that the out directory was not created.
8. **Spec-listed test, two cameras with one point missing.**
   - `_FakeMolmoByCamera` answers by call order. The grounders ask the cameras in the frames' order, so the i-th call for a prompt gets `answers[prompt][i % n]`.
   - `test_two_cameras_with_one_point_missing`, strict (`fallback="none"`): agentview mask 289 px, `used` point; wrist mask None, score 0.0, `used` none, raw "There are none.".
   - With `fallback="text"`, the wrist gets the text mask (100 px, score 0.3, `used` text_fallback).
   - A `PoseEstimator` with the strict grounder, fitted on `_frames()`, is not failed, has `merge_mode == "agent"` and `mask_px == {agentview: 289, wrist: 0}`, and Molmo was asked once per camera.
9. **Memory index.** The harness line in MEMORY.md now ends "..., O (online amodal corrector learned from contact, run_online.py; scene-2 facts for cross-object work), G (grounding comparison: Molmo pointing vs text prompt, offline; stage 2 not run)". It is still one line, and the other lines are unchanged.
10. **Document, Section 5.**
    - The `analyze_grounding_loop.py` sentence now also lists the plan-level paired difference, the calls each run made that the other did not, and the unmatched-call count.
    - A new sentence: "The share clause fails closed: when none of a run's calls can be matched to a perception record, or the run has no failure, the share does not exist and the clause is False".
    - The pairing paragraph ends: "The pairing by plan keeps those plans; C-4's CI clause still reads the pairing by call, as pre-declared."
    - Numbers check, before against after, per changed line: only the identifiers C-1 to C-4 and the existing AUCs 0.763 and 0.820 (the Section 4 table) were added or removed. No data number changed.

## Tests: RED, then GREEN

RED, with the new and updated tests run against the unchanged code: `pilot/run.sh pytest tests/test_grounding_stats.py tests/test_grounding.py -q` gave **12 failed, 29 passed, 1 skipped**. The failures:
- `attribute_calls`: dict without `n_unmatched`.
- C-3: dict without the detail. On a single-scene report, `C-3 holds` was True (`assert (True is False)`).
- `rep["n_calls"]` was 5, where `{"text": 5, "point": 6}` is now expected.
- The text run without failures had share `0.0`, where None is now expected.
- The empty point attribution gave `share_halved True` (fail open).
- `ImportError paired_success_plans`.
- The identity rate was NaN, where None is now expected.
- The script tests: a KeyError inside pandas for a misspelt run; an empty stderr for the skipped attribution run (a silent skip); and "NaN in the JSON".

The harness test, with `PILOT_SLOW=1` and `-k unknown_grounding`, failed with `RuntimeError: scene built`. The Scene was built because nothing checked the name; with perception None the name was never checked at all.

The item 8 test passed on the unchanged code, as expected for a spec-listed test of existing behaviour. Its value is shown by the mutation check below.

GREEN:
- `pilot/run.sh pytest tests/test_grounding_stats.py tests/test_grounding.py -q`: **41 passed, 1 skipped**. The skip is the slow native-state test.
- `pilot/run.sh pytest tests -q`: **151 passed, 48 skipped, 5 warnings**, against a baseline of 144 passed and 47 skipped measured at the start. There are 7 new pure tests, and the new harness test is slow-marked. The warnings are third-party.
- `PILOT_SLOW=1 PILOT_GPU=1 pilot/run.sh pytest tests/test_harness.py -q -k "grounding or grounder or laser"`: **4 passed in 15.4 s**, the three Task 6 tests plus the new one. Before this run I checked first-hand: GPU 1 was idle apart from the SAM3 server, no measurement or pytest was running, Molmo 8122 answered 200 and SAM3 8114 was alive.
- The whole `test_harness.py` with the simulator, as a regression check because `harness.py` changed: **17 passed in 106.2 s**.

Mutation check: 29 mutants on a scratch copy of `pilot/`, removed afterwards; the real pinned files were never edited. **All 29 were killed.**
- `grounding_stats.py`:
  - share 0.0 without calls (the old rule); share None only without calls; a None share read as 0;
  - unmatched never counted; unmatched counted in `n_calls`;
  - plans paired without k; outer join; clustered by plan; a minus b; unpaired counts swapped; the plan line fed by the call pairing;
  - C-3 skips a missing scene; a None AUC passes; min over the present scenes; the C-3 markdown without its detail;
  - NaN identity kept; heading with the text count only; verdict as a dict repr.
- Scripts: the loop script without the `perception.jsonl` check; without the scene check; a silent attribution skip; the no-scene check removed; the scene path unchecked.
- `harness.py`: the assert removed.
- Item 8, in the copy's `grounding.py`/`perception.py`: strict using the text fallback, strict giving an empty mask instead of None, strict labelled text_fallback, one agent cloud merged as "union", and a camera without a mask failing the estimate. The last two (the mixed two-camera case) survive the existing `test_grounding.py` tests and are killed only by the new test.

## Smoke outputs

`pilot/run.sh python scripts/analyze_grounding_loop.py --pairs scene2:x_none:x_priv --out <scratchpad>/loop_smoke` (two existing text-grounded runs, read-only):
- exit 0 and empty stderr; `json.load` with a `parse_constant` that raises accepts the JSON (no NaN);
- heading: "## scene2: x_none vs x_priv (580 paired calls; text run 583 calls, point run 612 calls)";
- by call: 0.064 [0.022, 0.105] (text 0.607, point 0.671; 580 calls); unpaired calls: text 3, point 32;
- by plan: 0.051 [0.010, 0.087] (text 0.470, point 0.521; 432 plans);
- calls without a perception record: text 0 of 583, point 0 of 612;
- the attribution of `x_priv` reproduces 612 / 206 / 173 / 22 / 11;
- "C-4: holds False, ci_above_zero True, share_text 0.860, share_point 0.947, share_halved False".

These values compare two text-grounded runs, so they are meaningless as a C-4 test.

Misspelt inputs (each exits 1 and writes nothing):
- `--pairs scene2:x_nnone:x_priv` gives "missing /data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot/x_nnone";
- `scene2:x_none:x_prvi` gives "missing .../outputs/pilot/x_prvi";
- `scene9:...` gives "unknown scene 'scene9'; one of ['scene1', 'scene2']";
- `analyze_grounding.py --scene1 ../outputs/pilot/grounding_scene_1` gives "missing ../outputs/pilot/grounding_scene_1/grounding.jsonl";
- no scene gives "no scene given: pass --scene1 and/or --scene2, each a directory holding grounding.jsonl".

## Stage-1 report comparison

Re-run: `pilot/run.sh python scripts/analyze_grounding.py --scene1 ../outputs/pilot/grounding_scene1 --scene2 ../outputs/pilot/grounding_scene2 --out <scratchpad>/report_check`, exit 0 in 3.5 s, empty stderr (both attribution runs used). The comparison script is `<scratchpad>/compare_reports.py`: leaf by leaf, NaN equal to NaN, with type checked.
- **2193 leaves compared (2119 numbers), 1 difference:** `verdicts/C-3/detail`, present only in the re-run, `{"scene1": {"auc": 0.7633707691216028, "ok": false}, "scene2": {"auc": 0.8201027984009137, "ok": true}}`.
- Verdicts are identical: C-1 False/False, C-2 False/False, C-3 False/False. Exploratory C-1 is False/False for P, P2x, P2x_strict, P2x_whole and P_strict.
- C-3 recorded `{"auc": 0.7633707691216028, "holds": false}`; the re-run gives the same `auc` and `holds` plus `detail`.
- Markdown: the only differing line is the C-3 line ("- C-3: False auc=0.763" plus the detail).
- `outputs/pilot/grounding_report.*` is not overwritten (md5 unchanged).

## Concerns and decisions for the re-review

1. **Share None on `n_fail == 0`, not only on `n_calls == 0`.** This follows the brief's parenthetical (a text run with no failures gives share None). The consequence, failing closed, is that a point run with calls and no failures also fails the share clause. With hundreds of calls at about 0.6 to 0.8 success this cannot be reached, but it is a choice. Reading None only on `n_calls == 0` (with 0.0 otherwise) is mutant M1b, which the updated bounds test kills.
2. **`loop_report["n_calls"]` changed from an int to `{"text", "point"}`.** Only `render_loop_markdown` and the tests read it.
3. **The EPS slack in the halving test** matches `verdicts`. With integer counts the boundary `sp == st / 2` is decided exactly either way (halving is exact in binary floating point), so no test with realistic counts can tell EPS apart.
4. **Beyond the list, small and in the same spirit:**
   - unknown-scene check and validation of every pair before computing (loop script);
   - stderr skips for an unanalysed scene, a missing `perception.jsonl` and zero matched calls (attribution runs);
   - `normpath` on `ROOT`, file handles closed, `learning.jsonl` read once, the identity line relabelled.
5. **Memory note not edited.** `memory/capability-pilot-harness.md` line 41 describes the loop report as "paired by call_id, so calls only one run made are dropped". That is still true for C-4, but it does not mention the plan-level line or the unpaired counts. It was not edited (outside the list).
6. **`_FakeMolmoByCamera` answers by call order,** so the item 8 test cannot detect a grounder that hands Molmo another camera's image. Keying by the frame's shape cannot tell the two `_frames()` cameras apart.
