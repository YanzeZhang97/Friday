# Task 4 report: measurement core (`observe_measure.py`)

STATUS: DONE_WITH_CONCERNS

The module is the brief's code verbatim. Three of the brief's tests had defects of their own (not of the module); each was fixed in the test file with the smallest edit (details below, with measured values). One extra test was added for the binding `keep` contract.

## Files created (no other file touched)

- `/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/cap_pilot/observe_measure.py` (177 lines)
- `/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/tests/test_observe_measure.py` (225 lines)

Checked: `diff -rq` of `pilot/cap_pilot`, `pilot/tests`, `pilot/scripts` and `docs` against `snapshots/task3` lists only these two files as new.

## Tests run (all through `pilot/run.sh`, repo root)

1. Step 2, before the module existed: `pilot/run.sh pytest tests/test_observe_measure.py -q` -> `7 failed` (all `ModuleNotFoundError: No module named 'cap_pilot.observe_measure'`).
2. Step 4 first attempt, module transcribed from the brief: `pilot/run.sh pytest tests/test_observe_measure.py tests/test_grounding_measure.py -q` -> `3 failed, 11 passed` (the three test defects below).
3. Step 4 final: `pilot/run.sh pytest tests/test_observe_measure.py tests/test_grounding_measure.py -q` -> `15 passed, 5 warnings in 3.06s` (8 in the new file, 7 in test_grounding_measure.py).
4. Whole non-slow suite: `pilot/run.sh pytest tests -q` -> `168 passed, 51 skipped, 5 warnings in 24.50s` (Task 3 left 160 passed / 51 skipped; the 8 new tests make 168).
5. Stability: the new file run 5 times in a row (7 passed each time, before the extra test was added), and each of the 7 brief tests alone: all pass. `control_sampled` gives the identical 500-pick sequence (108 picks at frac 0.2) in two separate processes.

## Snapshot

`/data/home/yanzezhang/Documents/RoboticAgent/Friday/.superpowers/sdd/2026-10-01-observe-subtask/snapshots/task4` (`bash snap.sh task4`; verified identical to the live `pilot/cap_pilot` and `pilot/tests`).

## Self-review

### Module vs brief
- `observe_measure.py` is byte-identical to the brief's code block except the first line (`# pilot/cap_pilot/observe_measure.py` label comment), dropped as in earlier tasks (no file in the codebase carries such a label). Verified with `diff` against the extracted code block.
- Signatures match the brief's Produces line and the Task 5 driver's call (`measure_state_observe(est, memo, hybrid, grounders, frames, frames_hi, working, prompts, truth_xy, table_top, meta, observe_fn, control_frac=...)`); Task 6's use of `adoption(cands, views)` matches too.
- Cautions honoured by the code as written: only `FAMILY` specs go to `camera_pose` (A views come from `candidate_views`); `molmo.latency_s` is read from the memoised answer (`hybrid.molmo.point(...)`, a cache hit) and `molmo.wall_s` is `ch.info.latency_s` (the camera's whole grounding time); frames from `observe_fn` go into `keep`.
- Rows are strictly JSON-serialisable (`json.dumps(rows)` without a `default`, no numpy leakage) and round-trip; they carry every field Task 6 reads (`conditions.H.landing/center`, `trigger.*`, `observe.reason/candidates/views/adoption.landing`, `views[].reach/available/hypothetical/cam.*`, `truth_xy`, `band`).
- The memo does what it should in a full state: 2 objects x (2 home cameras + 9 views) = 22 SAM3 text calls and 22 Molmo calls, nothing repeated, no stale hit.

### Deviations (all in the test file; the module is untouched) with measured values

1. `test_cam_record_fields_and_the_three_cases`: `r["molmo"]["wall_s"] >= 0.01` cannot hold. `_FakeMolmo` only reports `latency_s = 0.01`, it does not take any time, so the camera's real wall time under the instantaneous fakes is tiny. Measured over 5 fresh runs: `wall_s` = 1.5e-5 to 2.6e-5 s (`latency_s` = 0.01 as asserted). The module is right (`wall_s` is the camera's measured time); the assertion presupposed that the fake takes the time it reports.
   Fix: a 5-line `_SlowMolmo(_FakeMolmo)` that sleeps 0.03 s before answering, used in that one scenario (plus `import time`). The assertion constant is tightened from `>= 0.01` to `>= 0.02`, because with 0.01 a `wall_s` mistakenly taken from Molmo's reported latency would still pass; with the slow fake `wall_s` measures 0.0301 s and `latency_s` stays 0.01. Comment on the line updated. If the brief's literal 0.01 is preferred, revert that one constant; the slow fake satisfies it as well.
2. `test_adoption_stops_at_the_first_agreement_and_skips_unavailable_views`, last line: `adoption([], views)["resolved"] is False` contradicts the rule (spec Section 1: "otherwise v's estimate joins the candidates"; the brief's own docstring). With no candidates and `views` = A-S (0.101, 0.002), A-C (0, 0), S180 (0, 0), the first view joins the pool and S180 agrees with A-C. Measured: `adoption([], views)` = resolved True, adopted_view `S180`, adopted_with `view:A-C`, n_views_used 3, center [0.0, 0.0]. The assertion's own comment says "never adopts on the first view".
   Fix: `adoption([], views[:1])` (measured: resolved False, n_views_used 1; `views[:2]` is also unresolved). Comment extended with "(later views can still agree with one another)".
3. `test_measure_state_observe_rows`, determinism check: `rows2` differs from `r` in the adoption (`center`, `landing`, `err_norm`). Cause: `_FakeMolmoByCamera` chooses its answer from its own call log (call index modulo 2 for the prompt) and `memo.clear()` does not rewind that log. Run 1 makes 11 Molmo calls for "alphabet soup" (2 home + 9 views), an odd number, so in run 2 the home cameras receive each other's answers: agentview point [15, 15] / instance 0 instead of [45, 15] / instance 1. Measured: run 1 adoption center [0.6215, -0.0164], landing tomato_sauce_1, err_norm 0.0517; run 2 center [0.5697, -0.0164], landing alphabet_soup_1, err_norm 8.4e-5. The merged H centre was identical in both runs.
   Fix: `seen.clear(); memo.clear(); memo.molmo.seen.clear()` (rewinds the fake). With that, H centre and the whole adoption dict are identical across the two runs, so the module is deterministic given a stateless Molmo.

### Addition beyond the brief (can be deleted without side effects)
- `test_frames_from_observe_fn_stay_alive_until_the_rows_are_built` (appended at the end). Reason: the controller's `keep` contract is binding, but none of the brief's tests pins it. Mutation check (module copy backed up, `keep.extend((f1, f2))` replaced by `pass`, module restored byte-for-byte and verified by sha1): all 7 brief tests still passed, the new test failed. Without `keep`, in the synthetic state the Molmo call count dropped from 22 to 18 (stale memo hits on reused ids) and some views' chosen estimates changed, so the failure is silent data corruption, not a crash. The test uses weakrefs to the rgb arrays, so it does not depend on CPython's allocator reusing addresses.

### Checked by scratch probes (not committed), because the tests do not exercise them
- reason `control`: an untriggered object with `control_frac=1.0` is observed (9 views, resolved on A-S, err 8.4e-5 m); with `control_frac=0.0` the row has `observe: None` and `observe_fn` is never called.
- single candidate: A-S / A-C come back with `same_as` S180 / C180 and `c2` None.
- point outside every instance: chosen source `point_mask`, flag `point_outside_text`, `point_mask.px` 9, W fires.
- a `sideview`-named frame (what `VirtualCamera` returns for unavailable views): `single_view_estimate` hands it to the estimator as the wrist view (merge_mode `wrist`), `cam_record` records `name: sideview`, `hypothetical: True`, landing on the right body.

### Synthetic geometry (measured, brief's expectations hold)
- `intrinsics(45, 64, 48)`: f = 57.94 px, so one pixel is 1.726 mm at 0.10 m.
- The two text blocks' truth centres are 0.05178 m apart (> `AGREE_M` 0.03: distinct bodies). When the cameras choose different blocks, `view_distance` = 0.05178 m, so X2, X3, X4 all fire; when they agree it is 0.0 (same seed) and about 1e-4 m in a full `measure_state_observe` run (seeds differ per camera: the 0.1 mm box-fit jitter), so nothing fires.

## Concerns

1. The three test defects above are the controller's to rule on (they are defects of the brief's tests, fixed in the test file only). The only judgement call beyond "smallest" is the tightened constant in item 1 and the extra `keep` test; both are easy to revert.
2. Observations on the brief's code, left unchanged as instructed: `measure_state_observe` accepts `memo` but never uses it (Task 5 passes it and clears it itself per state); `scale_point` is imported but unused; `cam_record` hands `frame_hi` to `ground_camera` as the Molmo frame whatever the hybrid's scale, so a scale-1 hybrid would need `frame_hi = frame` from the caller (the pilot always uses scale 2); with an empty candidate list `candidate_views` returns `[]`, so only the 7 family views would be taken (reachable only when the merged H centre exists but no single-view estimate does).
3. Not pinned by any test (verified only by the scratch probes above): reason `control` and the `observe: None` branch, the single-candidate `same_as` views, the `text_fallback` source mapping, the `sideview` frame name mapping in `_frame_key`, and the X-threshold boundaries between 2, 3 and 4 cm (the tests only use distances 0 and 5.2 cm).

## Fix round 1

STATUS: DONE_WITH_CONCERNS (concerns at the end). Module edits only for items 3 to 5 (as instructed); every brief behaviour is kept, and the brief's tests are unchanged apart from the three fixes of the first report.

How I checked that each fix pins what its finding says: a mutation sweep run from the scratchpad on throwaway copies of the tree (nothing in the repo was touched by it): 48 single-edit mutants of `observe_measure.py` (the reviewer's list and their neighbours: thresholds, planar vs 3-D, D, primary, text_top, control draw, first-pass triggers, h_ests, text-centre fallback, reseed, `keep`, adoption fields, and the module changes of this round). Before this round 31 of the first 42 survived the tests (every mutant the reviewer listed among them); now 47 of 48 are killed. The one survivor is listed under Concerns.

### IMPORTANT 1 (trigger and candidate tests)
Two new tests built from edited `home2` records (helpers `_agreeing_home` test_observe_measure.py:64 and `_shifted` :72; `test_trigger_flags_climb_the_thresholds_and_primary_follows` :179, `test_candidates_come_from_both_estimates_and_compare_in_the_plane` :196):
- wrist centres moved +2.5 / +3.5 / +4.5 cm: (X2, X3, X4) = (T, F, F) / (T, T, F) / (T, T, T), W and D False, `view_distance` equal to the shift (1e-6), `primary` only from 3.5 cm (X3 alone), and the 3 cm dedup keeps 1 / 2 / 2 candidates;
- D alone: a neighbour 2 cm away in the plane and 5 cm above gives D and `primary` with W and X3 False; 4 cm away gives D False; a neighbour with no estimate gives D False;
- both cameras' Molmo on the second block: candidates are exactly `[agentview:chosen_estimate (tomato_sauce_1), agentview:text_top_estimate (alphabet_soup_1)]`, the second one only through text_top;
- one camera 5 cm higher over the same place: one candidate, `view_distance` < 1e-6, no X, not primary.
Mutants that survived before and are killed now: primary without D, primary without X3, all X thresholds at 3 cm, X2 at 3 cm, X3 at 2 cm, X4 at 3 cm and at 5 cm, X in 3-D, skip text_top, dedup in 3-D, dedup tolerance 2 cm and 5 cm, D in 3-D, D tolerance 2 cm and 5 cm, D without its missing-estimate check.

### IMPORTANT 2 (row-level selection and outcome fields)
- `test_measure_state_observe_rows` (:247-289): the adoption of rows[0] is pinned (:279-282): resolved, A-S, `agentview:chosen_estimate`, `n_views_used` 1, landing `tomato_sauce_1`, `err_norm` 0.0517 +- 0.001 (measured 0.05170); the candidates are the exact list (:273); the either-outcome line for rows[1] is now `W` True and reason `triggered` (:285).
- New helper `_measure` (:46, with `_META` :43) and four new tests:
  - `test_an_untriggered_object_is_observed_only_as_a_control` (:318): both cameras on the top block, nothing else there; `control_frac=1.0` gives reason `control`, 9 views, resolved on A-S on its own body (err 8.4e-5 m); `0.0` gives `observe is None` and `observe_fn` is never called.
  - `test_two_objects_on_one_block_both_carry_the_doubt` (:330): both prompts on the top block: D True in both rows, W and X False, both `triggered` (at `control_frac=0.0`), 18 views.
  - `test_a_failed_home_estimate_is_still_observed_from_the_text_centre` (:308): `_FakeMolmoByCamera` with points (100, 80) and (60, 80): H fails with `too_few_points` (9-pixel point masks, `MIN_POINTS` is 10), T works; the object is still observed (9 views, reason `triggered`) and every `observe_fn` call received the failed H in `h_ests`.
  - `test_adoption_landing_and_error_are_judged_against_the_objects_own_truth` (:338): see Concerns 2.
- `test_control_sampling_is_deterministic` (:243-244): the draw depends on the object and on the repetition (kills the object-independent and the k-independent draw, which the row-level tests cannot reach: two untriggered objects cannot coexist on these fakes, the fake SAM3 answers the same two blocks for every prompt).
Mutants that survived before and are killed now: err_norm zeroed or judged against another object, adoption without the home candidates, control never drawn, control mislabelled, object-independent and k-independent control draw, first-pass triggers, failed H dropped from `h_ests`, text-centre fallback removed, `adoption.landing` judged against another object (see Concerns 2).

### MINOR 3 (module)
`observe_measure.py:40-42`: `src = frame_hi if hybrid.scale > 1 else frame`, handed to `ground_camera` and used for the memo read. Tests: `memo.n_calls == {"segment": 22, "point": 22, "segment_point": 3}` in the rows test (:267; my count equals the reviewer's); new `test_cam_record_asks_molmo_once_per_camera_at_scale_one` (:136): a scale-1 hybrid with a distinct `frame_hi` makes exactly one Molmo request, on the 1x frame (the old code made a second one on the 2x frame; the reverted-code mutants are killed).

### MINOR 4 (module)
`observe_measure.py:151-152`: `if hybrid.molmo is not memo: raise ValueError(...)` at the top of `measure_state_observe`; the unused `scale_point` import is gone (:7). New test `test_measure_state_observe_refuses_a_hybrid_that_is_not_on_the_memo` (:347). Every existing call site (the tests, Task 5's `HybridGrounder(memo, memo, scale=2)`) already satisfies the guard.

### MINOR 5 (module, docstrings and comment)
`observe_measure.py:127` (no candidates: no A views, only the seven family views are taken), `:148-150` (`grounders` must contain H and T, `conds["H"]` / `conds["T"]` raise KeyError otherwise; `hybrid.molmo` must be `memo`), `:167` (why there are two passes: D and `h_ests` need every object's merged estimate first).

### MINOR 6 (test)
`test_frames_from_observe_fn_stay_alive_until_the_rows_are_built` (:356-368) now runs both objects (both triggered, 36 weakrefs; the `refs` assertion runs at every call), so a per-object `keep` fails it (it survived before).

### MINOR 7 (test)
The replay in the rows test (:286-289) now reverses the objects and the order of the conditions, and compares the whole rows up to the wall-clock fields (`_timeless` :81). Reversing `working` alone does not kill the reseed mutant (checked: it survived with only the objects reversed, because every object's rng history is self-contained: `cam_record` reseeds before the conditions run); reversing the conditions does (without the reseed at `observe_measure.py:160`, H and T inherit each other's rng state and the 0.1 mm box jitter differs).

### MINOR 8 (test)
:233-235: `adoption([], views)` resolves at S180 with `view:A-C` after 3 views (the `views[:1]` unresolved case stays); `monkeypatch` removed from the rows test (:247); `import pytest` stays because the guard test now uses `pytest.raises` (:352), so it is no longer unused; the weak `>= 1` is the exact candidate list (:273).

### Tests
- `pilot/run.sh pytest tests/test_observe_measure.py tests/test_grounding_measure.py -q` -> `23 passed, 5 warnings in 3.2s` (16 in the new file, 7 in test_grounding_measure.py); 4 repeats identical; each test of the file alone passes.
- Whole non-slow suite, `pilot/run.sh pytest tests -q` -> `176 passed, 51 skipped` (168 before this round plus 8 new tests).
- Rows stay strictly JSON-serialisable (`json.dumps` without a default) after the module edits.

### Snapshot
`/data/home/yanzezhang/Documents/RoboticAgent/Friday/.superpowers/sdd/2026-10-01-observe-subtask/snapshots/task4fix` (`bash snap.sh task4fix`).

### Concerns
1. One mutant survives: `condition_seed_ignores_object` (the box-jitter seed at `observe_measure.py:160` without `obj`). It only changes which 0.1 mm jitter each object gets; no observable invariant depends on it, so I did not pin the seed formula.
2. The reviewer's fix for `adoption.landing` ("landing tomato_sauce_1") cannot kill the mutants that judge it against another object: on the shared-error geometry the bodies are 5.18 cm apart, so `landing` returns the nearest body within 3 cm whichever object is "own" (equivalent mutants; both survived with the reviewer's assertions in place, I measured it). I added one extra test with a geometry where it matters (the object's true place moved to 2 cm from the wrongly adopted block: own body wins, landing `alphabet_soup_1`, error 0.0199 m), which kills both. The geometry is artificial (two bodies within 3 cm of each other); delete the test if it is unwanted, the two landing mutants then survive.
3. The reviewer's MINOR 7 suggestion alone is not enough (see above); I reversed the conditions as well.
4. Left as is: the `reach` dict of the helper observe_fns holds only `available`, the one key the module reads.
