# Task 2 report: grounders in the estimator

Status: DONE (two low-priority notes under Concerns).

## What was implemented

`pilot/cap_pilot/perception.py`
- `ObjectEstimate.grounding: dict` (after `corr_info`), serialised by `to_dict` as `"grounding": self.grounding`.
- `CamGrounding` dataclass (+ `to_dict`) and `TextGrounder(sam3)` (`.name = "text"`, `.scale = 1`, `.masks(frames, prompt, frames_hi=None)`, `.last`), inserted before `class PoseEstimator`, verbatim from the brief.
- `PoseEstimator(..., grounder=None)` (defaults to `TextGrounder(client)`), `capture_views(cams, seg, scale=1)`, `masks(frames, name, frames_hi=None)` delegating to the grounder, `estimate_from_masks` records `est.grounding` from `getattr(self.grounder, "last", {})` (one added line, otherwise untouched), new `_frames_hi`, `estimate(..., frames_hi=None)` and `estimate_with_fallback(..., frames_hi=None)`.

`pilot/cap_pilot/grounding.py`
- Import line is now `from cap_pilot.perception import PerceptionUnavailable, best_result, CamGrounding, TextGrounder`.
- Appended `PointGrounder`, `GROUNDINGS`, `_POINT_SPECS`, `build_grounder`, verbatim from the brief plus the one Task 1 review decision below.

Decision applied (Task 1 review): in `PointGrounder.masks`, right after `xy = ans.xy if self.scale == 1 else scale_point(ans.xy, factor)` and before `CamGrounding(...)` is built, a non-None `xy` is clamped to the 1x frame:

```python
            if xy is not None:                                      # a point at the far edge of the 2x frame maps to x == W of the 1x frame
                xy = (min(xy[0], fr.rgb.shape[1] - 1), min(xy[1], fr.rgb.shape[0] - 1))
```

so `info.point` (and the point handed to SAM3) is the clamped value; `point_hi` keeps Molmo's raw answer. `latency_s` is initialised and then overwritten with the total, as in the brief (accepted).

Tests: appended the brief's 5 tests to `pilot/tests/test_grounding.py` and 1 to `pilot/tests/test_perception.py`. One addition in `test_point_grounder_2x_scales_the_point_and_needs_hi_frames`: the fake Molmo gets a second answer, `"tomato sauce": ((127, 95), ...)` on the 128x96 hi frame, and after the existing assertions

```python
    g.masks(fr, "tomato sauce", frames_hi=hi)                               # a point at the far corner of the 2x frame
    assert g.last["agentview"].point == (63, 47)                            # lands inside the 1x frame (127 / 2 rounds to 64 == W)
```

(placed before the `pytest.raises` block, so `molmo.seen[0]` is still the first "alphabet soup" call).

## TDD evidence

Baseline before any change: `pilot/run.sh pytest tests/test_grounding.py tests/test_perception.py -q` -> `21 passed, 3 skipped, 5 warnings`.

RED (tests appended, no implementation), `pilot/run.sh pytest tests/test_grounding.py tests/test_perception.py -q -p no:warnings`:

```
FAILED tests/test_grounding.py::test_text_grounder_matches_best_result_and_records            ImportError: cannot import name 'TextGrounder' from 'cap_pilot.perception'
FAILED tests/test_grounding.py::test_point_grounder_rules_fallbacks_and_names                 ImportError: cannot import name 'PointGrounder' from 'cap_pilot.grounding'
FAILED tests/test_grounding.py::test_point_grounder_2x_scales_the_point_and_needs_hi_frames   ImportError: cannot import name 'PointGrounder' from 'cap_pilot.grounding'
FAILED tests/test_grounding.py::test_build_grounder_names                                      ImportError: cannot import name 'build_grounder' from 'cap_pilot.grounding'
FAILED tests/test_grounding.py::test_estimator_uses_its_grounder_and_serialises_grounding     ImportError: cannot import name 'PointGrounder' from 'cap_pilot.grounding'
FAILED tests/test_perception.py::test_estimate_from_masks_without_grounder_call_has_empty_grounding   AttributeError: 'ObjectEstimate' object has no attribute 'grounding'
6 failed, 21 passed, 3 skipped
```

GREEN (after implementing), `cd /data/home/yanzezhang/Documents/RoboticAgent/Friday && pilot/run.sh pytest tests/test_grounding.py tests/test_perception.py -q`:

```
27 passed, 3 skipped, 5 warnings in 3.45s
```

Full pure suite, `pilot/run.sh pytest tests -q`:

```
117 passed, 43 skipped, 5 warnings in 19.30s
```

(baseline 111 passed, 43 skipped, 5 warnings; +6 passed as expected. The 5 warnings are the same third-party robosuite / pyroki DeprecationWarnings; none from cap_pilot.)

## Extra verification beyond the brief's tests (scratch only, nothing added to the repo)

- Mutation check on a scratch copy of `pilot/` with the clamp removed: the 2x test fails at the new assertion (`assert (64, 48) == (63, 47)`), so the added assertion bites. Scratch copy deleted.
- Ad-hoc script with a monkeypatched `capture` (real code under test): `estimate` and `estimate_with_fallback` with a 2x `PointGrounder` and no `frames_hi` render the 2x frames once per call at `(2W, 2H)` and Molmo sees `(96, 128, 3)` for every object and camera; no extra capture when `frames_hi` is passed or when the grounder is 1x; a strict grounder with no agentview point still yields a wrist estimate through the fallback loop, `grounding` = `{agentview: none, robot0_eye_in_hand: point}`; with every camera empty the estimate is `failed / no_mask` and still carries its `grounding`; `to_dict()` round-trips through `json`; `last` is rebuilt on every `masks()` call; `PointGrounder` rejects a bad rule, fallback and scale.
- Slow simulator tests that drive the refactored `PoseEstimator` and `TextGrounder` through a real scene: `PILOT_SLOW=1 pilot/run.sh pytest tests/test_perception.py -q -k "oracle_masks or capture_deprojects"` -> `2 passed`.
- 2x render through the real `capture_views(scale=2)`: 1600x1024 rgb/depth for both cameras, `K` ratio 2.0, 2x2-downsampled render differs from the 1x render by 0.5 grey levels on average, principal-pixel world point agrees to 1.1 mm (agentview) and 0.03 mm (wrist), last rows and columns are not blank (so the offscreen buffer is large enough for the 2x frames Task 5 needs).
- `ruff check --select F` on `perception.py`, `grounding.py`, `test_grounding.py`: clean (it also clears the Task 1 note about the unused `best_result` import, now used by `PointGrounder`).

## Files changed

- `/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/cap_pilot/perception.py`
- `/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/cap_pilot/grounding.py`
- `/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/tests/test_grounding.py`
- `/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/tests/test_perception.py`
- `/data/home/yanzezhang/Documents/RoboticAgent/Friday/.superpowers/sdd/2026-09-30-grounding-comparison/progress.md` (task 2 ticked, one `Task 2:` log line appended; nothing else touched)

## Self-review

- Completeness: every item in the brief's Files and Interfaces lists is present with the exact names (`TextGrounder`, `PointGrounder(molmo, sam3, rule, fallback, scale)`, `CamGrounding`, `GROUNDINGS`, `build_grounder(name, sam3, molmo=None)`, `PoseEstimator(..., grounder=None)`, `.grounder`, `capture_views(cams, seg, scale)`, `estimate`/`estimate_with_fallback(..., frames_hi=None)`, `ObjectEstimate.grounding`). Existing callers (`harness.py`, `perception_measure.py`, `scripts/measure_perception.py`, the harness test fakes) use the old two- and three-argument forms and stay compatible.
- Discipline: no code outside the brief; `estimate_from_masks` has the one added line only; no import cycle (`perception.py` does not import `grounding`); the brief's field comment says `grounding.CamGrounding.to_dict()` while the class lives in `perception.py`, but `grounding.py` imports it so the name resolves, and I left the comment as written.
- Output pristine: warnings unchanged at 5 (all third-party).

## Concerns (both low priority, none blocks later tasks)

1. `estimate_from_masks` reads `self.grounder.last` at call time, as the brief specifies. For masks that did not come from the grounder, the record is stale: in the existing `perception_measure.measure_state` the `oracle_multiview` fit passes truth masks, so that row's new `grounding` key repeats the text grounder's record from the preceding `masks()` call. Cosmetic for the regime-P script (an extra key), but any Task 3/6 code that fits from non-grounder masks should set `est.grounder` or overwrite `e.grounding` (Task 3's `measure_state` already sets `est.grounder = g` before each fit).
2. `TextGrounder(client)` binds the client at construction, so `PoseEstimator.masks` no longer reads `self.client` per call. Nothing in the repo reassigns `.client` after construction (checked), and `PoseEstimator.client` is still set for the harness's `executor.json` server field.

---

# Fix round 1 (controller ruling: provenance travels with the masks, plus four hardening items)

Status: DONE. Files changed this round: `pilot/cap_pilot/perception.py`, `pilot/cap_pilot/grounding.py`, `pilot/tests/test_grounding.py`, `pilot/tests/test_perception.py` (all under `/data/home/yanzezhang/Documents/RoboticAgent/Friday`). The ledger was not touched.

## What changed

1. `perception.py`: new `GroundedMasks(dict)` next to `CamGrounding`, exactly as ruled (`__init__(masks, grounding)`, `self.grounding = dict(grounding)`).
2. `TextGrounder.masks` and `PointGrounder.masks` now `return GroundedMasks(out, {cam: g.to_dict() for cam, g in self.last.items()})`; `self.last` is kept as it was.
3. `estimate_from_masks`: the `grounder.last` copy is replaced by `est.grounding = dict(getattr(masks, "grounding", {}))`. A fit from masks that did not come through a grounder (a plain dict, e.g. `perception_measure`'s oracle masks) now records `{}`.
4. `tests/test_perception.py::test_estimate_from_masks_without_grounder_call_has_empty_grounding` extended: a `PoseEstimator` with a fake client (one all-True mask, score 0.5) first runs `pe.masks(...)`, then a plain-dict fit asserts `est.grounding == {}` and fitting the returned masks asserts `grounding["agentview"]["used"] == "text"` (and both cameras present). It checks behaviour only, so it does not import `GroundedMasks`. `test_estimator_uses_its_grounder_and_serialises_grounding` is unchanged and passes.
5. `PointGrounder.masks`: for `scale > 1` every camera of `frames` must have a `frames_hi` entry of shape `(scale * H, scale * W)`, else `ValueError("point2x_whole needs frames_hi rendered at 2x (128x96 for 'agentview')")` (same message start as before; checked for all cameras before any Molmo call). Test: in `test_point_grounder_2x_scales_the_point_and_needs_hi_frames`, passing the 1x frames as `frames_hi` raises `ValueError`.
6. `PoseEstimator._frames_hi(frames_hi, supplied)`: `estimate` and `estimate_with_fallback` record `supplied = frames is not None` before `frames = frames or self.capture_views(...)`; a 2x grounder with caller-supplied frames and no `frames_hi` raises `ValueError(f"{scale}x grounder needs frames_hi for caller-supplied frames")` (the same text as the ruling at scale 2) before anything is rendered; it auto-renders the 2x frames only when this call also rendered the 1x frames.
7. New test `test_estimator_auto_renders_2x_frames_only_when_it_rendered_1x` in `tests/test_grounding.py`, as specified (`capture_views` monkeypatched, scales recorded `[1, 2]`, non-failed estimate with `point_hi` set, `estimate(..., frames=_frames())` raises `ValueError`).
8. The `ObjectEstimate.grounding` field comment now says `perception.CamGrounding.to_dict()`.

Two small additions beyond the ruling's test text, both covering code this round adds: the 2x test also asserts that a `frames_hi` missing one camera raises `ValueError` (the other half of the item 5 validation), and the new test also asserts `estimate_with_fallback(..., frames=_frames())` raises and that the refused calls rendered nothing (`scales == [1, 2]`); the harness uses `estimate_with_fallback`, so a test on `estimate` alone would not pin it.

## TDD evidence

RED (test changes only), `cd /data/home/yanzezhang/Documents/RoboticAgent/Friday && pilot/run.sh pytest tests/test_grounding.py tests/test_perception.py -q -p no:warnings`:

```
FAILED tests/test_grounding.py::test_point_grounder_2x_scales_the_point_and_needs_hi_frames        Failed: DID NOT RAISE ValueError   (1x frames passed as frames_hi)
FAILED tests/test_grounding.py::test_estimator_auto_renders_2x_frames_only_when_it_rendered_1x    Failed: DID NOT RAISE ValueError   (caller frames, no frames_hi)
FAILED tests/test_perception.py::test_estimate_from_masks_without_grounder_call_has_empty_grounding
    assert est.grounding == {} ... Left contains 2 more items: {'agentview': {...'used': 'text'...}}   (the stale record, the bug itself)
3 failed, 25 passed, 3 skipped
```

GREEN (after the source changes), same command without `-p no:warnings`:

```
28 passed, 3 skipped, 5 warnings in 3.46s
```

Full pure suite, `pilot/run.sh pytest tests -q`: `118 passed, 43 skipped, 5 warnings in 20.07s` (117 before this round, +1 new test). The 5 warnings are the same third-party robosuite / pyroki / typing_extensions DeprecationWarnings; none from cap_pilot. `ruff check --select F` on the two modules and `test_grounding.py`: clean.

## Extra verification (scratch scripts in the scratchpad, nothing added to the repo)

- Mutation sweep on scratch copies of `pilot/`, one mutation each, all caught by the covering tests: (M1) no "camera present" check, (M2) no hi-frame shape check, (M3) `estimate` ignoring `supplied`, (M4) `estimate_with_fallback` ignoring `supplied`, (M5) provenance read from `grounder.last` again, (M6) `TextGrounder` returning a plain dict, (M7) `PointGrounder` returning a plain dict, (M8) the round-0 clamp removed.
- Ad-hoc: `GroundedMasks` is a dict equal to its plain-dict content, its `.grounding` is JSON-safe, survives `copy`, `deepcopy` and `pickle`, a later `masks()` call does not overwrite an earlier result's record, and a plain-dict rebuild (`dict(gm)`) drops it (the intended "no provenance" signal). A text estimator fitting point-grounder masks records `used: point` (the record comes from the masks, not the estimator's grounder). The round-0 ad-hoc checks (auto-render once per call, no extra capture when `frames_hi` is given or the grounder is 1x, strict grounder and fallback loop, failed estimate keeps its grounding, JSON round trip) all pass again.
- Real scene, `PILOT_SLOW=1 pilot/run.sh pytest tests/test_perception.py tests/test_perception_measure.py -q -p no:warnings -k "oracle_masks or capture_deprojects or measure_state"`: `4 passed in 23.95s`. Direct `measure_state` check with the oracle-SAM3: the `oracle_multiview` rows now have `grounding == {}` (this was the stale text record before), `multiview`/`agentview`/`wrist` rows carry both cameras with `used: text`, `closeup` rows carry the wrist camera only.

## Notes for the controller

- Task 3's `est.grounder = g` before each fit (pre-flight scan, pair 2-3) is no longer needed: `est.estimate_from_masks(frames, name, g.masks(...), view)` records the right grounding on its own. Keeping the assignment is harmless. The measurement code must pass the grounder's returned object through unchanged, because any rebuilt plain dict (`dict(...)`, a comprehension) carries no provenance by design.
- Not in the ruling, so left alone: `frames=None` with `frames_hi` supplied is still accepted (the estimator renders the 1x frames now and uses the caller's larger frames), the mirror image of the case that is now refused. Say if it should raise too.
- Corner: `PointGrounder.masks` with a 2x grounder and an empty `frames` dict no longer raises for a missing `frames_hi` (there is no camera to validate); no caller does this.
- Concern 1 of the first report (stale record for oracle masks) is resolved by this round. Concern 2 (`TextGrounder` binds the client at construction) stands and is harmless today.
