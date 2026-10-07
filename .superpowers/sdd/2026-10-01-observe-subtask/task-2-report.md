# Task 2 report: hybrid grounder (observe subtask, sub-project D)

## STATUS: DONE

## Files changed (exactly the three permitted files; nothing else touched)
- `/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/cap_pilot/perception.py` - only the `CamGrounding` dataclass: docstring extended, new fields `n_instances: int = 0`, `instance_index: int | None = None`, `flag: str | None = None`, and the three keys added to `to_dict()`.
- `/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/cap_pilot/grounding.py` - appended `instance_containing`, `CamChoice`, `HybridGrounder` after `PointGrounder`; replaced the module tail (`GROUNDINGS` now ends with `"hybrid2x"`, `_POINT_SPECS` unchanged in content, `build_grounder` handles `"hybrid2x"`). Lines 1-160 (everything through `PointGrounder`) are byte-identical to before.
- `/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/tests/test_grounding.py` - appended `_FakeSam3Instances` and the four new tests at the end of the file (after the existing slow test). Importable by later tasks as `from tests.test_grounding import _FakeSam3Instances` (same mechanism `tests/test_grounding_measure.py` already uses for `_frames`, `_FakeSam3`, `_FakeMolmo`).

## Steps and test commands (all run from the repo root through the wrapper)

Baseline before any change (Step 5 command): `36 passed, 21 skipped, 5 warnings in 3.30s`.

1. Step 1 - appended the tests. Check: the appended text equals the brief's Step 1 code block byte for byte (`added == "\n\n" + block` was True), and the original file content is a strict prefix of the new file.
2. Step 2 - `pilot/run.sh pytest tests/test_grounding.py -q -k "instance_containing or hybrid or new_fields"` -> `4 failed, 17 deselected in 0.25s`. Three failed with `ImportError: cannot import name 'instance_containing'` / `'HybridGrounder'`; the fourth with `KeyError: 'n_instances'` (see "Deviations" below).
3. Step 3 - `CamGrounding` replaced. Same selector: `3 failed, 1 passed, 17 deselected` (the `new_fields` test passes; the three grounder tests still fail on ImportError, as expected).
4. Step 4 - hybrid grounder and module tail. Same selector: `4 passed, 17 deselected in 0.19s`.
5. Step 5 - `pilot/run.sh pytest tests/test_grounding.py tests/test_perception.py tests/test_harness.py tests/test_grounding_measure.py -q` -> `40 passed, 21 skipped, 5 warnings in 3.49s` (36 baseline + the 4 new; the 21 skipped are the `slow` simulator/server tests that need PILOT_SLOW=1 and live Molmo/SAM3, same count as the baseline). The harness's invalid-name test still passes.
6. Extra, not required by the brief: whole suite `pilot/run.sh pytest tests -q` -> `160 passed, 48 skipped, 5 warnings in 26.27s`, no failures.

## Snapshot
`bash /data/home/yanzezhang/Documents/RoboticAgent/Friday/.superpowers/sdd/2026-10-01-observe-subtask/snap.sh task2` printed:
`/data/home/yanzezhang/Documents/RoboticAgent/Friday/.superpowers/sdd/2026-10-01-observe-subtask/snapshots/task2`
(the three changed files in the snapshot are byte-identical to the working tree). The brief's snapshot message "observe: hybrid grounder" was not used anywhere because `snap.sh` takes only a label and there is no git.

Final md5 of the changed files (working tree = snapshot):
- perception.py `3e90af30fa002c40e27c74e20d1dafb2`
- grounding.py `e37728cdc91019521d1760493cb2f280`
- test_grounding.py `d3bb38a8e1c2ac8e27ebc8fe4346f148`

## Self-review

Checked against the brief:
- Transcription: the replacement text for `CamGrounding`, for the hybrid-grounder block and for the module tail was taken programmatically from the brief's fenced code blocks (assert-guarded string replacement; each old region matched exactly once), not retyped, so the code is the brief's code. The diffs against the pre-change copies show only the intended hunks: perception.py (docstring, 3 fields, 2 lines of `to_dict`), grounding.py (one inserted block before `GROUNDINGS`, the `GROUNDINGS` tuple, the `build_grounder` guard and `hybrid2x` branch).
- Pinned code: `PointGrounder` (grounding.py lines 113-158) md5 `3db5d2a48d08a61e131704c3e61867af` before and after - unchanged and not refactored. `HybridGrounder.masks` repeats its six-line frames_hi validation as the controller ruled.
- Imports: the new code needs only names already imported at the top of grounding.py (`time`, `np`, `dataclass`, `best_result`, `CamGrounding`, `GroundedMasks`) plus module-level helpers (`choose_mask`, `point_in_mask`, `scale_point`); no import line was changed. The `from __future__ import annotations` already present makes the `np.ndarray | None` dataclass annotations safe.
- Interfaces in the brief's Interfaces list: all present - `CamGrounding.n_instances/instance_index/flag` (also in `to_dict`), `instance_containing`, `CamChoice(mask, score, gap, info, text, point_results)`, `HybridGrounder(molmo, sam3, scale=2)` with `.name` (`hybrid2x` at scale 2, `hybrid` at scale 1), `.scale`, `.last`, `.ground_camera`, `.masks`; `"hybrid2x"` in `GROUNDINGS`; `build_grounder("hybrid2x", sam3, molmo)`, and a ValueError when no Molmo client is given.
- Extra behaviour checks in a throwaway scratch script (NOT added to the repo; kept at `/tmp/claude-1001/-data-home-yanzezhang-Documents-RoboticAgent-Friday/28bbe534-ae51-4970-8316-c1cc978f0a65/scratchpad/hybrid_scratch_check.py`), all passing: (a) `PoseEstimator` drives a 2x `HybridGrounder` end to end (it calls `masks(frames, prompt, frames_hi)` positionally and reads `.scale`), the per-camera grounding dicts reach the estimate with `used=point_instance`, `rule=instance`, `instance_index`, `flag`, and `to_dict()["grounding"]` is JSON-serialisable; the estimator refuses caller-supplied 1x frames without frames_hi; (b) scale 1: name `hybrid`, `point_hi` is None, instance chosen from the unscaled point; (c) a Molmo point at the far 2x corner (127, 95) clips to (63, 47) and, being outside the instances, takes the flagged point-mask path; (d) `scale` 0 and -1 raise ValueError; four kinds of bad `frames_hi` (1x frames, missing camera, None, empty dict) are refused at scale 2; (e) equal-score instances rank deterministically (stable sort); (f) every name in `GROUNDINGS` builds through `build_grounder` with `.name == name`.
- Nothing else in the pilot parses grounding names by prefix (grep over cap_pilot and scripts): `harness.py` only checks membership in `GROUNDINGS` and treats any name other than `"text"` as needing the Molmo URL, which is correct for `hybrid2x`.
- No git commands were run; no subagents were used. `pilot/.pytest_cache` pre-dates this task (created 2026-09-24); test runs only updated its contents. Scratch backups of the three original files are in the scratchpad dir.

Deviations from the brief: none in code. No brief test failed against the brief's code, so no defect of the brief had to be fixed. One difference from the brief's prediction in Step 2: the brief expected a `TypeError` on the unexpected `n_instances` keyword for the CamGrounding test, but the test's first assertion reads `CamGrounding("text").to_dict()["n_instances"]` and fails with `KeyError: 'n_instances'` before the keyword-argument line is reached. Same root cause (the fields did not exist yet); no action needed.

By design per the brief (noted so a reviewer does not read it as a bug): for a `point_instance` mask the returned `gap` is the top-minus-second gap of the text list (`top_gap`), whatever instance is chosen - the brief's first test asserts `abs(a[2] - 0.2) < 1e-9` for the rank-1 instance. `n_masks` stays 0 unless the point-prompt branch is taken.

## Concerns
None blocking. One cosmetic note, outside my file list and left alone: the `--grounding` help string in `/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/scripts/run_online.py` (line 40) still reads "text (SAM3 text prompt) or a Molmo point-prompt variant"; `hybrid2x` is now an accepted choice (intended) but the help text does not mention it.
