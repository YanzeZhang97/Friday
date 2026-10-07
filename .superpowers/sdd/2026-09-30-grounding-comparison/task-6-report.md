# Task 6 report: closed-loop wiring

Status: BLOCKED on verification only. The implementation is complete and matches the brief verbatim, the pure suite is green,
but the brief's own simulator-backed acceptance tests (Step 2 RED, Step 5 GREEN) were NOT run, because the permission system
denied the command (see "Denied action"). Step 6 is pending, as planned. The ledger box is not ticked (see "Ledger").

## What was implemented
- `pilot/cap_pilot/harness.py`: import `MolmoClient, build_grounder, MOLMO_URL` from `cap_pilot.grounding`; `Harness.__init__` gains
  `grounding: str = "text", molmo_url: str = MOLMO_URL`; sets `self.grounding` and `self.molmo_url` (None for text); in the
  `perception == "sam3"` branch it builds ONE `Sam3Client`, checks SAM3 alive (closing the scene and raising `PerceptionUnavailable`
  as before), for a point grounding builds a `MolmoClient`, checks it alive (closing the scene and raising `PerceptionUnavailable`
  naming `pilot/serve_molmo.sh start`), then `PoseEstimator(self.scene, client, grounder=build_grounder(grounding, client, molmo))`;
  `executor.json["perception"]` gains `"grounding"` and `"molmo"` after `"server"`. `"server"` still reports that one client's url.
- `pilot/scripts/run_online.py`: import `GROUNDINGS, MOLMO_URL`; `--grounding {GROUNDINGS}` (default text) and `--molmo-url`;
  both passed to `Harness`; `run.json` gains `"grounding"` and `"molmo_url"` (None for text); the progress prefix is now
  `[{condition} s{order_seed} {grounding} {t}s i/n]`.
- Tests appended verbatim (checked byte-for-byte against the brief's code blocks): three harness tests in
  `pilot/tests/test_harness.py`; the slow `test_point_grounding_estimates_scene1_native_state` (with `_molmo_up`, `_sam3_up`,
  `import os`) in `pilot/tests/test_grounding.py`. The slow test was written, not executed.

## Files changed
- /data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/cap_pilot/harness.py
- /data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/scripts/run_online.py
- /data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/tests/test_harness.py (appended 48 lines)
- /data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/tests/test_grounding.py (appended 36 lines)
Originals are in the scratchpad (`harness.py.orig`, `run_online.py.orig`, `test_harness.py.orig`, `test_grounding.py.orig`) for `diff -u`.

## Denied action (what I tried, why, what I did instead)
- Command: `cd /data/home/yanzezhang/Documents/RoboticAgent/Friday && PILOT_SLOW=1 pilot/run.sh pytest tests/test_harness.py -q -k "grounding or grounder"`
  (the Step 2 RED run, which would later be the Step 5 GREEN run; each test builds a MuJoCo/EGL `Scene` on GPU 1, the GPU the
  running stage-1 measurement also uses).
- Result: denied by the Claude Code auto-mode classifier, reason `[Interfere With Workloads]`. I did not retry it in any form
  (no smaller pieces, no other GPU, no other interpreter or runner, no pytest plugin that swaps the Scene).
- Why it is needed: Steps 2 and 5 are the task's acceptance tests. Recommended: run them together with Step 6 once the
  measurement and the servers are free (both need the same wait), with
  `cd /data/home/yanzezhang/Documents/RoboticAgent/Friday && PILOT_SLOW=1 pilot/run.sh pytest tests/test_harness.py -q -k "grounding or grounder"`
  (expected 3 passed). If the controller wants them earlier, the user has to allow it (a Bash permission rule or running them
  themselves).
- What I did instead (a safer method, no simulator, no GPU context, no server): a scratch script that exercises the real
  `Harness.__init__` against stubbed `Scene/Kin/KinematicWorld/Planner/Primitive` with `alive()` patched. It is NOT the brief's
  tests and does not replace them.

## Tests and results
| what | command | result |
| --- | --- | --- |
| byte-compile | `pilot/run.sh python -m py_compile cap_pilot/harness.py scripts/run_online.py tests/test_harness.py tests/test_grounding.py` | OK |
| CLI parse | `pilot/run.sh python scripts/run_online.py --help` | lists `--grounding {text,point,point_whole,point2x,point2x_whole,point_whole_strict,point2x_whole_strict}` and `--molmo-url` |
| selection | `pilot/run.sh pytest tests/test_harness.py --collect-only -q -k grounding` | 2/16 collected (see "Brief inaccuracies") |
| selection | same with `-k "grounding or grounder"` | 3/16 collected |
| pure suite | `cd /data/home/yanzezhang/Documents/RoboticAgent/Friday && pilot/run.sh pytest tests -q` | 139 passed, 47 skipped, 5 warnings in 30.98 s (baseline 139 passed, 43 skipped; the 4 new tests are slow-marked and skipped; warnings are the third-party robosuite/pyroki DeprecationWarnings) |
| brief Step 2 / Step 5 | `PILOT_SLOW=1 pilot/run.sh pytest tests/test_harness.py -q -k "grounding or grounder"` | NOT RUN (denied) |
| brief Step 6 | slow grounding test and `run_online.py ... --limit 1` | NOT RUN (pending by instruction) |

## TDD evidence
The brief's own RED (Step 2) could not be run (denied), so the red/green evidence is from the stub-Scene script
`/tmp/claude-1001/-data-home-yanzezhang-Documents-RoboticAgent-Friday/28bbe534-ae51-4970-8316-c1cc978f0a65/scratchpad/stub_check_harness.py`
(five scenarios: the three assertions of the brief's tests, plus the real `build_grounder` with `point2x_whole`, plus SAM3-down still refused).
Run as `cd .../Friday && pilot/run.sh python <that path> [harness module path]`.

RED, against the original harness (`harness_orig_snapshot.py`, copy of the pre-edit `harness.py`):
```
FAIL scen_builds_requested_grounder -> AttributeError: module 'cap_pilot.harness_under_check' has no attribute 'MolmoClient'
FAIL scen_text_needs_no_molmo -> AttributeError: ... no attribute 'MolmoClient'
FAIL scen_point_fails_fast_when_molmo_down -> AttributeError: ... no attribute 'MolmoClient'
FAIL scen_real_builder_point2x_shares_one_sam3 -> AttributeError: ... no attribute 'MolmoClient'
FAIL scen_sam3_down_still_refused -> AttributeError: ... no attribute 'MolmoClient'
failures: 5
```
(the AttributeError the brief predicts for Step 2).

GREEN, against the edited `cap_pilot/harness.py`:
```
PASS scen_builds_requested_grounder
PASS scen_text_needs_no_molmo
PASS scen_point_fails_fast_when_molmo_down
PASS scen_real_builder_point2x_shares_one_sam3
PASS scen_sam3_down_still_refused
failures: 0
```
It checks, beyond the brief's assertions: the one `Sam3Client` handed to `build_grounder` IS `h.perception.client` and `executor.json["perception"]["server"]`
is its url; the real `build_grounder("point2x_whole")` gives a `PointGrounder(scale=2)` whose `.sam3 is perception.client`; the scene is closed
before `PerceptionUnavailable` when Molmo is down; Molmo is not probed when SAM3 is down; Molmo is never contacted for text.

Mutation check of the script (copies of the edited harness): a second `Sam3Client` for the grounder -> 2 scenarios fail; no `scene.close()` when Molmo is down -> 1 fails;
text grounding probing Molmo -> 1 fails. All three killed.

## Brief inaccuracies found (neither blocks; both need a one-line decision)
1. `-k grounding` selects only 2 of the 3 new harness tests: the builder test is named `test_harness_builds_the_requested_grounder`, which does not contain
   the substring "grounding". The command that selects all three is `-k "grounding or grounder"`. Fix options: change the command in the plan, or rename
   that test (I kept the brief's name, since it asks for the tests verbatim).
2. `tests/test_harness.py` line 3 is `pytestmark = pytest.mark.slow`, so the three new tests are slow-marked despite the brief's parenthetical, and
   `tests/conftest.py` skips them unless `PILOT_SLOW=1`. That is consistent with the marker's definition in `pytest.ini` ("touches the simulator"),
   so I left it. Consequence: the pure suite skips them (47 skipped = 43 + 3 + 1), and the Step 2 / Step 5 commands need `PILOT_SLOW=1`.

## Self-review
- Completeness: Steps 1, 3, 4 done; Step 7's pure suite done; Steps 2, 5 blocked; Step 6 pending. The diff equals the brief's code blocks verbatim (checked programmatically).
- Weakness in the brief's test 1: it records only `type(sam3).__name__`, so a harness that builds a second `Sam3Client` for the grounder would still pass;
  likewise test 3 does not check that the scene is closed. The stub script covers both. Optional one-line hardening of the real test if wanted:
  store `built["sam3"] = sam3` in `fake_build` and assert `built["sam3"] is h.perception.client`.
- Minor, not changed (outside the brief): (a) `grounding`/`molmo` are recorded in `executor.json` even when `perception` is not `"sam3"` (a callable or None),
  where no grounder is used; the CLI always uses sam3. (b) An unknown name passed programmatically makes `build_grounder` raise `ValueError` after the Scene exists
  and without closing it; the CLI's `choices=GROUNDINGS` prevents it. (c) `executor.json["perception"]["molmo"]` is the url as passed, while `MolmoClient.url` strips a trailing slash
  (`server` is the client's normalised url); the brief's test passes either way.
- `import os` sits mid-file in `test_grounding.py` because the brief appends it there. The only consumer of the old progress-line format is the 2026-09-27 plan text
  (grep found no script parsing it).
- No other files touched; `scripts/__pycache__/run_online.cpython-312.pyc` created by my py_compile was removed; scratch files stay in the scratchpad.

## Concerns / disclosures
- Verification gap as above (Steps 2, 5, 6). The code path is exercised only against a stubbed Scene and by the pure suite so far.
- Restricted paths: I did not touch `outputs/pilot/grounding_scene1`, `outputs/pilot/grounding_scene2` or their logs. One read-only `tail -n 3` of
  `outputs/pilot/grounding_chain.log` (the chain log, output was the single line `start 23:45:30`) was made while checking that the measurement was running;
  I also looked at `nvidia-smi` and `ps` read-only. Nothing was modified, no request went to either server (the pure suite does not contact them: the new
  slow test's skipif short-circuits on `PILOT_SLOW != "1"` before `_molmo_up()`).
- When Step 6 runs with `PILOT_SLOW=1`, collecting `tests/test_grounding.py` calls `_molmo_up()` and `_sam3_up()` at import (one GET each), so run it only when the servers are free.
- Step 6 inputs checked to exist: `outputs/pilot/transfer_scene2/{layouts.json,splits.json}` and `outputs/pilot/o_binned_s0/corrector_state.json` (structure binned, signal contact).

## Ledger
`- [ ] 6 closed-loop wiring` is NOT ticked: the acceptance tests have not run, and a tick would claim completion without the evidence.
One truthful line was appended under `## Log` (line 85 of progress.md) recording the pure-suite result, the denial, the stub-Scene substitute and the two brief notes.
Once the three harness tests have passed, the controller (or I, if resumed) ticks the box and may append the result of
`PILOT_SLOW=1 pilot/run.sh pytest tests/test_harness.py -q -k "grounding or grounder"` (expected 3 passed).

## Deferred verification (run after the coordinator reported the stage-1 measurement finished)

Status after this section: Steps 2, 5 and 6 of the brief are done and green; the ledger box is ticked.

### Re-entry check (first-hand, read-only), why the earlier denial no longer applied
The earlier denial was "Interfere With Workloads". Before re-running I checked for myself rather than relying on the coordinator's message:
`ps` showed no `measure_grounding`, chain, `run_online` or pytest process; `nvidia-smi` showed GPU 1 at 0 % utilisation with 5.7 GB used (only the SAM3 and
contact-graspnet servers; the highway training job that shared the GPU earlier is gone), GPU 0 at 0 % with the Molmo vLLM engine resident;
`pilot/serve_molmo.sh status` -> `up on 8122`, `pilot/serve_sam3.sh status` -> `up on 8114`. Nothing inside `outputs/pilot/grounding_scene*` or
`outputs/pilot/grounding_report.*` was read, listed or touched in this round; the only related command was one `ls outputs/pilot | grep -v '^grounding'`
(parent directory, grounding names filtered out) to see which other run directories exist.

### 1. The three harness tests (brief Steps 2/5) and the hardening
Command: `cd /data/home/yanzezhang/Documents/RoboticAgent/Friday && PILOT_SLOW=1 PILOT_GPU=1 pilot/run.sh pytest tests/test_harness.py -q -k "grounding or grounder" -rA`
```
PASSED tests/test_harness.py::test_harness_builds_the_requested_grounder
PASSED tests/test_harness.py::test_harness_text_grounding_needs_no_molmo
PASSED tests/test_harness.py::test_harness_point_grounding_fails_fast_when_molmo_down
3 passed, 13 deselected, 11 warnings in 15.54s
```
(the verbatim tests; the 11 warnings are third-party robosuite/pyroki/LIBERO-PRO deprecation and `torch.load` notices plus a scipy gimbal-lock UserWarning raised inside `Scene(...)`, none from the new code).

Hardening, one line added to `test_harness_builds_the_requested_grounder` (the only deviation from the brief's test text), after the first assert in the `try` block:
```python
        assert h.perception.grounder.sam3 is h.perception.client       # ONE Sam3Client feeds both the estimator and the grounder
```
Evidence that the line has teeth (scratch script `mutation_check_builder_test.py` in the scratchpad runs the REAL test body with `hz.PoseEstimator` patched so the
estimator gets its own `Sam3Client`; no repo file is modified):
```
verbatim test   vs mutant (two Sam3Clients): MUTANT SURVIVED
hardened test   vs mutant (two Sam3Clients): MUTANT KILLED: AssertionError
```
Hardened test against the real harness: `PILOT_SLOW=1 PILOT_GPU=1 pilot/run.sh pytest tests/test_harness.py -q -k test_harness_builds_the_requested_grounder` -> `1 passed, 15 deselected, 7 warnings in 10.70s`.
Final file, all three again: `3 passed, 13 deselected, 11 warnings in 15.36s`.

### 2. The slow grounding test (brief Step 6, first half)
Command: `PILOT_SLOW=1 PILOT_GPU=1 pilot/run.sh pytest tests/test_grounding.py -q -k native_state -rA`
```
PASSED tests/test_grounding.py::test_point_grounding_estimates_scene1_native_state
1 passed, 15 deselected, 7 warnings in 19.97s
```

### 3. One-state online smoke (brief Step 6, second half)
Command (cwd `Friday`; log in the scratchpad):
`PILOT_GPU=1 pilot/run.sh python scripts/run_online.py --layouts-from ../outputs/pilot/transfer_scene2 --out <scratchpad>/x_point_smoke --scene scene2 --condition binned --init-state ../outputs/pilot/o_binned_s0/corrector_state.json --frozen --grounding point_whole --limit 1`
Exit code 0 after 17.3 s of run time (wall 29 s including the Scene build):
```
[binned s0 point_whole    17.3s 1/1] scene2-butter_1-2028-019B k=2: direct=x:grasp_plan, prep_o1=x:grasp_plan, prep_o2=x:grasp_exec k={"medium|low": 0.228, "flat|low": 0.013, "medium|mid": 0.281, "tall|mid": 0.449} (frozen)
run done binned 0
```
Confirmed from the output directory:
- `executor.json["perception"]` = `{"mode": "sam3_obb", "view": "multiview", "server": "http://127.0.0.1:8114", "grounding": "point_whole", "molmo": "http://127.0.0.1:8122/v1"}`
- `run.json` has `"grounding": "point_whole"` and `"molmo_url": "http://127.0.0.1:8122/v1"`
- `plans.jsonl`: 3 rows (direct, prep_o1, prep_o2), none `invalid`; `perception.jsonl`: 2 rows (`...-est0`, `...-prep_o2-1`), 6 estimates, 0 failed
- every estimate carries `grounding` for both cameras; `used` counts over the 12 camera records: `point` 11, `text_fallback` 1 (ketchup_1, robot0_eye_in_hand, est0);
  e.g. butter_1 est0: agentview `used=point point=[321, 398] point_hi=null rule=largest n_masks=3 latency 0.95 s`, robot0_eye_in_hand `used=point point=[511, 131]`
- the three plans completed (rows written) but all three FAILED in execution on this state: direct `grasp_plan`, prep_o1 `grasp_plan`, prep_o2 `grasp_exec` (after a successful ketchup_1 preparation).
  Estimate errors in that run (mm, raw/corrected; frozen scene-1 corrector, `k_used` 0.0 to 0.228): est0 tomato_sauce 29.2/29.2, ketchup 4.5/4.5, butter 0.7/0.5;
  after the ketchup preparation tomato_sauce 61.6/81.6, ketchup 76.2/61.9, butter 0.6/0.7. Both neighbours' eye-in-hand points in that last estimate are nearly the same pixel ((745, 228) and (745, 226)).
  These are single-state observations of the grounder under study, not a wiring fault and not a comparison; no inference is drawn.

Extra regression control (not requested; 20 s, SAM3 only): the same state with the default `--grounding text` (`<scratchpad>/x_text_smoke`) also exits 0:
`[binned s0 text 17.1s 1/1] ... direct=x:grasp_exec, prep_o1=x:grasp_plan, prep_o2=OK`; `executor.json["perception"]["grounding"] == "text"` and `["molmo"] is None`;
`run.json` `"grounding": "text"`, `"molmo_url": null`; all 12 camera records `used=text`; errors (mm) est0 tomato_sauce 79.8, ketchup 4.4, butter 1.1, after the move 156.0, 9.4, 1.1.
So the default path is intact after the harness change, and this state is hard under both groundings (text: 1 of 3 plans OK, point_whole: 0 of 3, N = 1).

### 4. Regression and final state
- Whole `tests/test_harness.py` with the simulator (the 13 pre-existing tests plus the 3 new): `PILOT_SLOW=1 PILOT_GPU=1 pilot/run.sh pytest tests/test_harness.py -q -rA` -> `16 passed, 31 warnings in 106.82s (0:01:46)` (all 13 pre-existing simulator tests still pass after the `Harness.__init__` change; the builder test is the hardened one)
- `pilot/run.sh pytest tests -q` on the final tree -> `139 passed, 47 skipped, 5 warnings in 22.93s` (unchanged counts; the 4 new tests stay slow-marked).
- Diff of the Task 6 test changes against the brief: the brief's tests verbatim plus the one hardening line above.
- Ledger: box `- [x] 6 closed-loop wiring` ticked; one log line appended (line 90 of progress.md, after the coordinator's own lines) with the commands and results above.
- Scratch artefacts (not in the repo) are in the scratchpad: `stub_check_harness.py`, `mutation_check_builder_test.py`, `inspect_smoke.py`, `x_point_smoke/`, `x_text_smoke/`, the step logs.
- Notes still standing for the controller: the brief's `-k grounding` selects 2 of the 3 new tests and `test_harness.py` is module-level slow-marked (both noted above; the coordinator's commands already account for them).
