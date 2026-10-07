# Task 3 report: measurement module, script, pre-declaration

Status: DONE_WITH_CONCERNS. All steps of the brief are done and both controller rulings are applied. One deviation from the brief's code (the 2x point clamp), one reproducibility finding about Molmo, and three smaller notes are listed under "Deviations" and "Concerns".

## What was implemented

- `/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/cap_pilot/grounding_measure.py` (new): `CONDITIONS`, `Memo(sam3, molmo)` with `.segment/.segment_point/.point/.clear()/.n_calls`, `grounders_for(memo, with_2x=True)`, `mask_landing`, `condition_summary`, `measure_state`, plus the private helpers `_cam_details` and `_answer_kind`. Row schema exactly as the brief defines it (`layout_id, parent_id, k, scene, target, obj, prompt, truth_xy, cams, conditions`; per camera `text / molmo_1x / molmo_2x / point_masks_1x / point_masks_2x / point_in_text_mask_1x`; per condition `failed, reason, center, extent, n_points, merge_mode, scores, mask_px, grounding, err_xy, err_norm, landing, bias_d, k_true, shape`).
- `/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/scripts/measure_grounding.py` (new): verbatim from the brief.
- `/data/home/yanzezhang/Documents/RoboticAgent/Friday/docs/capability-grounding-predeclaration.md` (new): byte-identical to the brief's block (checked programmatically). `date +%F` printed 2026-09-30, the same date as the brief's "Frozen" line, so no change was needed. The state counts it states were verified against the layout files: `transfer_v2` 112 layouts (336 states), `transfer_scene2` 48 layouts (144 states), 2 neighbours per layout.
- `/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/tests/test_grounding_measure.py` (new): the brief's 4 tests plus 2 added (below).
- `/data/home/yanzezhang/Documents/RoboticAgent/Friday/.superpowers/sdd/2026-09-30-grounding-comparison/progress.md`: Task 3 line ticked, one line appended under `## Log` (diff against the pre-edit copy shows exactly these two changes).

### Rulings applied

1. `measure_state` has no `est.grounder = g`. `masks = g.masks(frames, prompt, frames_hi)` is passed to `est.estimate_from_masks(frames, obj, masks, "multiview")` unchanged, so the `GroundedMasks` provenance survives. The assertion `c["grounding"]["agentview"]["used"] == "point"` holds (and `"text_fallback"` for the object Molmo cannot find).
2. Each `molmo_1x` / `molmo_2x` record has `"kind"`: `point` (a point parsed), `error` (`ans.raw == ""`), `none` (no point and "none" in the lowercased raw text), `garbled` (any other non-empty text). Test assertions: `rows[0]...["kind"] == "point"` and `rows[1]...["kind"] == "none"`, added to the measure_state test.

## TDD evidence

RED, before any implementation (`cd /data/home/yanzezhang/Documents/RoboticAgent/Friday && pilot/run.sh pytest tests/test_grounding_measure.py -q`):

```
E   ModuleNotFoundError: No module named 'cap_pilot.grounding_measure'      (x4: lines 6, 20, 29, 59 of the test file)
FAILED ... test_memo_shares_calls_between_conditions
FAILED ... test_grounders_for_builds_the_declared_conditions
FAILED ... test_measure_state_rows_cover_conditions_cams_and_truth
FAILED ... test_condition_summary_reports_error_landing_and_bias
4 failed in 0.26s
```

The module-level `from tests.test_grounding import _frames, _FakeSam3, _FakeMolmo` resolved without change (`pilot/` is on sys.path through conftest, so `pilot/tests` imports as a namespace package; ASPIRE has no `tests` package that could shadow it). No fallback to `from test_grounding import` was needed.

GREEN after writing the module: `4 passed in 1.23s`; after the two additions below: `6 passed in 1.22s`.

Mutation checks (each applied to a copy, test run, restored from a saved copy, then re-run green):

| mutation | result |
| --- | --- |
| remove the 2x clamp in `_cam_details` | the far-corner test fails (`segment_point` count 4, not 2) |
| pass `dict(masks)` to `estimate_from_masks` (loses provenance) | `test_measure_state_rows_...` fails with KeyError on `grounding["agentview"]`, and the corner test fails too |
| delete the `error` branch of `_answer_kind` | the kinds test fails (empty reply reads `garbled`) |

Full pure suite on the finished tree: `pilot/run.sh pytest tests -q` gives `124 passed, 43 skipped, 5 warnings in 19.36s`. Baseline was 118 passed; +6 is the 6 tests in the new file. The 5 warnings are the same third-party robosuite / pyroki DeprecationWarnings as before; none come from `cap_pilot`.

## Smoke runs (Step 6), final code, both servers up

`pilot/serve_sam3.sh status` gave "up on 8114", `pilot/serve_molmo.sh status` gave "up on 8122". Commands as in the brief, `PILOT_GPU=1`, run in parallel, outputs in `/tmp/claude-1001/-data-home-yanzezhang-Documents-RoboticAgent-Friday/28bbe534-ae51-4970-8316-c1cc978f0a65/scratchpad/g_smoke1` and `.../g_smoke2` (logs `g_smoke1.log`, `g_smoke2.log`). Each run finished in under two minutes including scene construction (about 20 s per state).

Progress lines:

```
scene1 [   20.5s 1/2] standard-2026-000A k=0 calls={'segment': 6, 'point': 12, 'segment_point': 9}  cream_:ok/ok, alphab:ok/ok, tomato:ok/ketch
scene1 [   40.8s 2/2] standard-2026-000A k=1 calls={'segment': 6, 'point': 12, 'segment_point': 11} cream_:ok/ok, alphab:ok/<nowh, tomato:ok/ketch
scene2 [   18.7s 1/2] scene2-ketchup_1-2028-000A k=0 calls={'segment': 6, 'point': 12, 'segment_point': 8}  ketchu:ok/ok, orange:ok/ok, milk_1:ok/ok
scene2 [   36.7s 2/2] scene2-ketchup_1-2028-000A k=1 calls={'segment': 6, 'point': 12, 'segment_point': 8}  ketchu:ok/ok, orange:ok/ok, milk_1:ok/ok
```

(An earlier run of the same code, before a one-line dead-code cleanup, gave scene 1 `segment_point` 10 and 11, scene 2 8 and 8; see the Molmo finding below for why the numbers move.) Expected `segment: 6, point: 12, segment_point <= 12`: met in every line. Each `grounding.jsonl` has 6 rows (2 states x 3 objects), every row has all 7 conditions and all expected keys; `meta.json` conditions list all 7.

Per-condition landing of each row (own = landed on the object's own body):

```
scene 1  k  obj               T     P    P_whole  P2x   P2x_whole  P_strict   P2x_strict
         0  cream_cheese_1   own   own   own      own   own        own        own
         0  alphabet_soup_1  own   own   own      own   own        own        own
         0  tomato_sauce_1   own   ketchup ketchup ketchup ketchup  ketchup    ketchup
         1  cream_cheese_1   own   own   own      own   own        own        own
         1  alphabet_soup_1  own   own   <nowhere> own  <nowhere>  <nowhere>  <nowhere>
         1  tomato_sauce_1   own   ketchup ketchup ketchup ketchup  ketchup    ketchup
scene 2  0  ketchup_1        own   own   own      own   own        <none>     <none>
         0  orange_juice_1   own   own   own      own   own        own        own
         0  milk_1           own   own   own      own   own        own        own
         1  ketchup_1        own   own   own      own   own        <none>     <none>
         1  orange_juice_1   own   own   own      own   own        own        own
         1  milk_1           own   own   own      own   own        own        own
```

Molmo answer kinds in the final runs: scene 1 point 21, none 3 (tomato sauce in the wrist camera); scene 2 point 16, none 8 (every ketchup answer: both cameras, both resolutions, both states). No `garbled` or `error` occurred. Molmo latency 0.18 to 0.80 s.

Invariants checked on these outputs, zero violations: per camera, `molmo_{1x,2x}.point` and `.raw` equal the P_whole / P2x_whole grounder's own `grounding[cam].point` / `.raw`; `point_masks_*` is None exactly when the point is None; `cams[*].text.score/px` equal condition T's `scores/mask_px`. The meta.json code hash of `grounding_measure.py` (`a37a2cdec4cf`) equals the final file, so the evidence is from the final code.

## Deviations from the brief's code

1. 2x point clamp (needed). The brief's `_cam_details` rescaled the 2x point inline and did not clamp. Since the Task 1 ruling, `PointGrounder` clamps the rescaled point to the 1x frame (a far-edge 2x point rounds to x == W, since `round(799.5)` is 800). Without the same clamp, the per-camera record would hold an out-of-frame pixel, and the SAM3 call for it would be a different memo key from the one the P2x conditions used (an extra call and a mismatched `point_masks_2x`). Fixed in `_cam_details` and pinned by the added test `test_far_corner_2x_point_is_recorded_as_the_grounder_hands_it_to_sam3` (a Molmo that always points at the far corner; asserts `point_src == [127, 95]`, `point == [63, 47]`, equality with the P2x_whole grounder's own point, and `segment_point == 2` calls). No schema change.
2. `_cam_details` calls `scale_point` and `point_in_mask` from `grounding.py` instead of repeating their arithmetic (the ledger's rubric row allows this for `scale_point`; `point_in_mask` had no consumer yet and behaves identically on in-frame points). The classifier is a small private helper `_answer_kind`.
3. Added test `test_molmo_answer_kinds_separate_server_errors_from_absent_objects`: an empty Molmo reply reads `error` and prose without a point reads `garbled` (both cameras, 1x and 2x); the point-in-text-mask flag is None and the strict condition fails without a cloud. The controller's assertions only cover `point` and `none`, and the error-vs-none split is the reason for ruling 2, so the other two branches needed a test. The new file therefore has 6 tests (suite +6, not the +4 expected).
4. Removed a dead `(out["molmo_1x"] or {})` guard (the 1x record is never None).

## Concerns

1. Molmo is not reproducible across runs when two processes interleave requests (relevant to Task 5's "two scenes in parallel"). The two smoke runs used identical states (truth poses identical to 0.0 m; SAM3 text-mask scores and pixel counts identical to the last digit, so the frames are identical), yet 13 of 48 Molmo answers differed by 1 to 3 units of 1000 (for example `518 652` vs `518 649`), which moved some SAM3 point masks and one landing (scene 1 row 0, P2x_whole: `<nowhere>` in the first run, `cream_cheese_1` in the second). Controls: the same image and prompt sent sequentially, or concurrently at small size, always gave one answer; with 800 x 512 and 1600 x 1024 images in flight from three threads, the same request (cream cheese box on a 1600 x 1024 image) returned `538 532` and `539 532` in the same run (7/5 and 6/6 in two trials). SAM3 repeated calls were identical. So the cause is batch-dependent numerics in vLLM, not our code. Within one process the memo gives every condition of a state the same answers, so the within-state comparison is unaffected; only cross-run bit-reproducibility is lost when scenes run in parallel. The pre-declared criteria are rates over 144 / 336 states, so the effect should be small, but Task 5 may prefer sequential scene runs or should record the effect in the results.
2. Smoke signals on the primary condition (n = 2 states per scene, not evidence): scene 1 tomato sauce lands on the ketchup bottle under every point condition (Molmo points at the bottle in the agentview and says "none" in the wrist view), and the `largest` rule lands `<nowhere>` for alphabet soup in state k=1 where `max_score` lands on the can. Scene 2 ketchup: Molmo says "There are none." in all eight answers, so P_strict / P2x_strict fail there while T and the fallback conditions land on the bottle. Disclosure for the pre-declaration: it was written (verbatim from the brief) after this two-state smoke was run and its landings were printed; no condition or criterion was changed in response. The earlier pre-declarations carry a sentence of this kind; add one if wanted.
3. Condition-level `grounding[cam].latency_s` is not a call latency: the first condition to trigger a shared call carries the real time (T 1.02 s, P 1.09 s, P2x 1.60 s on one row) and the others carry memo hits (about 0.0006 s). Use `cams[*].molmo_*.latency_s` for Molmo latency. Task 4 / the results should not report per-condition latencies from `grounding`.
4. `Writer` opens in append mode (as in the other measurement scripts), so rerunning `measure_grounding.py` into an existing `--out` appends duplicate rows. The full runs need fresh output directories (or remove `grounding.jsonl` first).
5. `Memo` keys by `id(rgb)` (as the brief specifies). Safe because the script clears it per state and holds the frames for the whole state; a caller that passed temporary arrays could get stale hits.

## Files changed

- /data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/cap_pilot/grounding_measure.py (new)
- /data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/scripts/measure_grounding.py (new)
- /data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/tests/test_grounding_measure.py (new)
- /data/home/yanzezhang/Documents/RoboticAgent/Friday/docs/capability-grounding-predeclaration.md (new)
- /data/home/yanzezhang/Documents/RoboticAgent/Friday/.superpowers/sdd/2026-09-30-grounding-comparison/progress.md (tick + 1 log line)
- Scratchpad only, not part of the repo: smoke outputs `g_smoke1/`, `g_smoke2/` (and `_v1` copies of the first run), the determinism probes `determinism_probe{,2,3}.py`, `gm_orig.py`, `progress.md.before_task3`.

## Self-review

- Brief completeness: every file, interface and step is done; schema keys checked on real output; both rulings applied and tested.
- Quality: no unused imports in `grounding_measure.py` (all six names from `grounding` are used); no duplicated rescale arithmetic; comments only where the reason is not obvious (clamp, pass-through of the masks).
- Discipline: no edits outside the task's files; ledger edited only as instructed; no test output noise from `cap_pilot`.

## Fix round 1 (controller ruling: deterministic, order-independent box fits; refuse a reused --out)

### What changed

1. `/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/cap_pilot/grounding_measure.py`: imports `stable_seed` from `cap_pilot.primitive` (as `cap_pilot.harness` does). `measure_state` computes `seed = stable_seed(meta["layout_id"], meta["k"], obj)` per working object and, before EVERY condition's `estimate_from_masks`, sets `est.rng = np.random.default_rng(seed)`. The docstring says so. Row schema unchanged. `measure_state` now leaves `est.rng` as the last per-(state, object) generator; nothing else in the script uses it.
2. `/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/scripts/measure_grounding.py`: right after argument parsing (so before the scene is built and before `meta.json` is written) it raises `SystemExit(f"{path} exists and is not empty; choose a fresh --out")` when `<out>/grounding.jsonl` exists with size > 0; the Writer reuses the same `path`. No test, as ruled. Manual check: running into the existing, non-empty `g_smoke2` exits with status 1 and that message after 4 s (imports only, no scene), and that directory's `meta.json` and `grounding.jsonl` keep their modification times. This resolves Concern 4 above.
3. `/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/tests/test_grounding_measure.py`: added `test_box_fits_are_deterministic_and_independent_of_what_was_fitted_before`. A Molmo fake answers "There are none." for tomato sauce, so every point condition falls back to the text masks in both cameras; the test asserts exact equality of `center`, `n_points` and `err_norm` between `conditions["T"]` and `conditions["P"]` (and guards against a vacuous None == None), that a second `measure_state` pass over the same inputs gives the same `P_whole` centre, and that measuring the tomato row alone gives the same `P_whole` centre as measuring it after the alphabet-soup row.

### TDD evidence and covering tests

- RED before the fix (`cd /data/home/yanzezhang/Documents/RoboticAgent/Friday && pilot/run.sh pytest tests/test_grounding_measure.py -q`): `1 failed, 6 passed`; `assert [0.5849522108...] == [0.5848145225...]` at the T-versus-P `center` check (about 0.14 mm apart for identical masks).
- GREEN after the fix: `7 passed, 5 warnings in 3.40s`.
- Mutation: seeding with `len(rows)` instead of `obj` (an order-dependent seed) is caught by the last assertion of the new test; restored from a saved copy, `7 passed`.
- Final: `pilot/run.sh pytest tests/test_grounding_measure.py -q` -> `7 passed, 5 warnings in 3.89s`; `pilot/run.sh pytest tests -q` -> `125 passed, 43 skipped, 5 warnings in 23.10s` (124 + the new test). The 5 warnings are the same third-party robosuite / pyroki / typing_extensions DeprecationWarnings as before. They now also appear when the new test file runs alone, because importing `cap_pilot.primitive` loads the simulator stack (about 4 s once per process; the full suite already loaded it through `test_harness.py` and others, and its warning count is unchanged at 5).

### Smoke after the fix (scene 2, fresh directory)

Command: `cd /data/home/yanzezhang/Documents/RoboticAgent/Friday && PILOT_GPU=1 pilot/run.sh python scripts/measure_grounding.py --scene scene2 --layouts-from ../outputs/pilot/transfer_scene2 --out /tmp/claude-1001/-data-home-yanzezhang-Documents-RoboticAgent-Friday/28bbe534-ae51-4970-8316-c1cc978f0a65/scratchpad/g_smoke2b --limit 2` (servers up; exit status 0):

```
[   17.9s 1/2] scene2-ketchup_1-2028-000A k=0 calls={'segment': 6, 'point': 12, 'segment_point': 8} ketchu:ok/ok, orange:ok/ok, milk_1:ok/ok
[   35.0s 2/2] scene2-ketchup_1-2028-000A k=1 calls={'segment': 6, 'point': 12, 'segment_point': 8} ketchu:ok/ok, orange:ok/ok, milk_1:ok/ok
```

6 rows x 7 conditions; `meta.json` code hashes equal the final files (`grounding_measure.py` d836b2fb2129).

Where both cameras of a point condition fell back to text (the two ketchup rows, where Molmo answers "There are none." in every view; P, P_whole, P2x and P2x_whole, 8 cases):

| run | max abs difference of the centre from T's | exact equality of centre, n_points, err_norm |
| --- | --- | --- |
| before the fix (`g_smoke2`) | 0.12 to 0.62 mm | 0 of 8 |
| after the fix (`g_smoke2b`) | 0.0000 mm | 8 of 8 |

Run-to-run check: a second fresh run (`g_smoke2c`, run after the first, one process at a time) reproduces T's centre, extent and err_norm bit-for-bit in all 6 rows, all 8 text-fallback conditions, and also `P_whole` in all 6 rows. That agrees with the Molmo finding in Concern 1: its answers are stable when only one process uses the server, and wobble only when requests from two processes interleave.

Note for the full runs: `g_smoke1`, `g_smoke2` (and the `_v1` copies) predate the fix, so their box fits used the shared jitter stream; use only `g_smoke2b`/`g_smoke2c` as post-fix evidence. The ledger was not touched in this round.
