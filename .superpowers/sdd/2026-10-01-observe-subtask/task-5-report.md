# Task 5 report: measurement driver and smoke runs (`measure_observe.py`)

STATUS: DONE

The driver is the brief's code block, unchanged except that its first line (the `# pilot/scripts/measure_observe.py` label comment, as in Tasks 1 to 4) is dropped. Both two-state smokes ran clean (no Traceback, 12 observed objects, 6 rows per scene, every structural expectation of the brief met), and the Step 3 restoration check passes on the agentview. No exception from other modules, so no BLOCKED.

## Files

Created in the repo (nothing else touched; `diff -rq snapshots/task4fix/pilot snapshots/task5/pilot` lists exactly this file, `docs` identical):
- `/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/scripts/measure_observe.py` (103 lines, md5 `0123c3a30c6f523ceeb67ffca11594d9`). `diff` of it against lines 15-117 of the brief: identical.

Outputs (as the brief's commands name them):
- `/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot/observe_smoke2/{observe.jsonl, meta.json}` (6 rows, 1.3 MB)
- `/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot/observe_smoke1/{observe.jsonl, meta.json}` (6 rows)

Scratch (not in the repo): `/tmp/claude-1001/-data-home-yanzezhang-Documents-RoboticAgent-Friday/28bbe534-ae51-4970-8316-c1cc978f0a65/scratchpad/t5_*` (inspection script `t5_inspect.py`, the Step 3 check `t5_restore_check.py`, logs `t5_smoke*.log`, `t5_restore*.log`, `t5_split*.log`, `t5_inspect{1,2}.txt`).

## Snapshot

`bash .superpowers/sdd/2026-10-01-observe-subtask/snap.sh task5` printed
`/data/home/yanzezhang/Documents/RoboticAgent/Friday/.superpowers/sdd/2026-10-01-observe-subtask/snapshots/task5`

## Commands run (repo root, through the wrapper; SAM3 8114 and Molmo 8122 up before every run and after the last one, never started or stopped, one measurement process at a time)

1. Step 1: `sed -n 14,117p task-5-brief.md > pilot/scripts/measure_observe.py`, then `sed -i 1d` on the file (label comment). Syntax check with `ast.parse` (see Self-review, slip).
2. Step 2, scene 2 (run as a background job, timed with `time`):
   `pilot/run.sh python scripts/measure_observe.py --scene scene2 --layouts-from ../outputs/pilot/transfer_scene2 --out ../outputs/pilot/observe_smoke2 --limit 2 --control-frac 1.0`
   ```
   [   66.8s 1/2] scene2-ketchup_1-2028-000A k=0 calls={'segment': 33, 'point': 33, 'segment_point': 4} observed=3 ketchu:ok/trig:res, orange:ok/cont:res, milk_1:ok/cont:res
   [  132.0s 2/2] scene2-ketchup_1-2028-000A k=1 calls={'segment': 33, 'point': 33, 'segment_point': 4} observed=3 ketchu:ok/trig:res, orange:ok/cont:res, milk_1:ok/cont:res
   done ../outputs/pilot/observe_smoke2 observed objects 6        real 2m24.4s, exit 0
   ```
3. Step 2, scene 1:
   `pilot/run.sh python scripts/measure_observe.py --scene scene1 --layouts-from ../outputs/pilot/transfer_v2 --out ../outputs/pilot/observe_smoke1 --limit 2 --control-frac 1.0`
   ```
   [   65.7s 1/2] standard-2026-000A k=0 calls={'segment': 33, 'point': 33, 'segment_point': 5} observed=3 cream_:ok/cont:res, alphab:ok/cont:res, tomato:ketch/trig:res
   [  129.8s 2/2] standard-2026-000A k=1 calls={'segment': 33, 'point': 33, 'segment_point': 6} observed=3 cream_:ok/cont:res, alphab:ok/cont:res, tomato:ketch/trig:res
   done ../outputs/pilot/observe_smoke1 observed objects 6        real 2m21.8s, exit 0
   ```
4. Inspection of both outputs: `pilot/run.sh python <scratch>/t5_inspect.py <out_dir> <log>` (structure checks, tier shares, adoption, Molmo timings, hypothetical check).
5. Step 3: `pilot/run.sh python <scratch>/t5_restore_check.py scene2 ../outputs/pilot/transfer_scene2 0 1.0`, the same for `scene1 ../outputs/pilot/transfer_v2 0 1.0`, and both again with control fraction `0.0` (one observed object; also gives the time split below).
6. Extra self-checks: the driver refuses to rerun into `observe_smoke2` (see Self-review); the `invalid` branch exercised in a scratch run with `Scene.set_layout` monkeypatched to fail.
7. Step 4: `snap.sh task5`.

## Smoke numbers (both scenes use the first layout of their layouts file, k=0 and k=1: three distinct objects per scene, so shares are from small samples)

Structure (Step 2's expectations), checked over all 12 rows: 6 rows per scene, 0 `invalid`; every row has `home` (agentview, robot0_eye_in_hand), `conditions` = {H, T, P2x}, `trigger`, and `observe` not None; every `observe` has the 9 views in `ORDER` (A-S, A-C, S180, S90, S-90, S0, C180, C0, Ctop) with `reach`, `available`, `cam`, `adoption`; `cam.hypothetical` and `view.hypothetical` are True exactly when `available` is False, and `reach.available == available` in all 108 views; `conditions.H.grounding.<cam>.instance_index` present for both cameras in all 12 rows (values: 0 except tomato_sauce_1 in scene 1, agentview rank 3); `meta.json` has all brief keys (`scene, layouts_from, n_states, prompts, W, H, control_frac, conditions, order, x_thresholds, sam3, molmo, molmo_model, started, code`); code hashes: observe.py 2133a926f380, observe_measure.py 8b3dfa7424b7, grounding.py 804d19616980, grounding_measure.py d836b2fb2129, perception.py b77915e1cda1, scene.py 6e492598cddd, kinematics.py 8865929d4c5d, collision.py 66d230949ea3.

Per-state wall time (the printed times are cumulative; per state = difference):
- scene 2: 66.8 s, 65.2 s (whole process 2 m 24 s including the scene build and the IK warm-up)
- scene 1: 65.7 s, 64.1 s (whole process 2 m 22 s)
- Observed objects per state: 3 of 3 in every state (reasons: 2 `triggered` + 4 `control` per scene). Memo calls per state: 33 SAM3 text, 33 Molmo, 4 to 6 SAM3 point.
- Time split (control fraction 0.0 runs, `measure_state_observe` alone, state 0): 1 observed object 28.2 s (scene 2) and 27.3 s (scene 1); 3 observed objects 60.6 and 65.5 s (scene 2, two runs) and 64.4 s (scene 1). So about 10 s per state plus about 18 s per observed object (the nine views' grounding alone is a mean of 15.5 to 16.1 s per object, the sum of `cam.molmo.wall_s`); set_layout and the renders add a few seconds in the driver.

Available views per tier (54 views per scene = 6 object-states x 9; S = A-S, S180, S90, S-90, S0; C = A-C, C180, C0, Ctop):

| | scene 2 | scene 1 | pooled |
| --- | --- | --- | --- |
| S | 19/30 = 63.3% | 26/30 = 86.7% | 45/60 = 75.0% |
| C | 23/24 = 95.8% | 20/24 = 83.3% | 43/48 = 89.6% |
| all | 42/54 = 77.8% | 46/54 = 85.2% | 88/108 = 81.5% |

Per view (available of 6 object-states), scene 2 / scene 1: A-S 1 / 4, A-C 5 / 4, S180 0 / 4, S90 6 / 6, S-90 6 / 6, S0 6 / 6, C180 6 / 4, C0 6 / 6, Ctop 6 / 6.
Why a view was unavailable: scene 2, 12 views with no accepted IK solution (A-S x5, A-C x1, S180 x6). Scene 1, 4 with no IK solution (A-S x2, S180 x2) and 4 where the only accepted solution (roll -90, alphabet soup near the robot) self-collides, pair robot0_link1 / robot0_link5 (A-C x2, C180 x2). In the true state no available view collides (`free_true` False: 0).
Rolls of the available views: scene 2: roll 0 x28, 45 x11, +90 x3 (A-C x1, C180 x2: the C-tier quarter turn); scene 1: -45 x2, 0 x28, 45 x12, 180 x4 (A-S x2, S90 x2).

Resolved (the adoption rule met an agreeing view): 12 of 12 objects (6 of 6 per scene), all adopted with the `agentview:chosen_estimate` candidate.
- scene 2: A-C x3 (ketchup k0, orange k0, orange k1), S90 x2 (milk k0, milk k1; A-C was taken first and disagreed, `n_views_used` 2), A-S x1 (ketchup k1).
- scene 1: A-S x4 (cream cheese k0/k1, tomato sauce k0/k1), S90 x2 (alphabet soup k0/k1; A-S, A-C, S180 unavailable, so S90 is the first view taken).
- At least one A-S view resolved something: yes (5 of 12 objects resolved on A-S: 1 in scene 2, 4 in scene 1). All 12 A-S view records, available or hypothetical, carry a `chosen_estimate`.
- Resolved is agreement, not correctness: `adoption.landing == own object` in 6/6 (scene 2) and 4/6 (scene 1). The two scene-1 tomato_sauce_1 rows start from a wrong home estimate (`conditions.H.landing` ketchup_1, error 0.443 m, W and X2 to X4 fire) and A-S agrees with the same wrong body (adoption landing ketchup_1, error 0.447 m).

Molmo timings over the 54 observation views of each scene (`cam.molmo.latency_s` = Molmo's own call, `cam.molmo.wall_s` = the camera's whole grounding time):
- scene 2: latency mean 0.815 s, wall mean 1.791 s; scene 1: latency mean 0.765 s, wall mean 1.725 s; pooled (108 views) 0.790 s and 1.758 s.
- home cameras (12 per scene): scene 2 0.587 s / 1.555 s; scene 1 0.733 s / 1.697 s.
- Molmo answer kinds over the views: scene 2 point 48, none 6; scene 1 point 41, none 13 (home cameras: scene 2 point 8, none 4, the ketchup in both cameras; scene 1 point 11, none 1).

Tracebacks: none in any log (both smokes, all four Step 3 runs, the guard run, the invalid-branch run).

Hypothetical-estimate check (hypothetical view with `chosen.px > 0` and `chosen_estimate` None): scene 2: 12 hypothetical views (all camera `sideview`), 12 with `chosen.px > 0`, 0 without a `chosen_estimate`; scene 1: 8 hypothetical views (all `sideview`), 8 with `chosen.px > 0`, 0 without. Total 20 / 20 / **0 (expected 0)**. All 108 views have a mask and a `chosen_estimate`; available views carry camera `robot0_eye_in_hand` (88).

Row size (for Task 7): an observed row is about 218 KB (scene 2) and 225 KB (scene 1) (`home` 38 KB, `observe` 175 to 181 KB, `conditions` 4 KB); 95% of each view's `cam` record is its 200-entry SAM3 `instances` list (17.9 KB of 18.8 KB). A row without observation is about 42 KB. State counts at 3 perturbations: 144 (scene 2: 48 layouts) and 336 (scene 1: 112 layouts).

## Step 3: home frames after one full `measure_state_observe` call

Check: `t5_restore_check.py` builds the driver's setup, sets state 0 of the scene's smoke (`set_layout`), takes the driver's `frames` (agentview and wrist, 800x512, the arrays the driver holds), calls `measure_state_observe` exactly as the driver does (the driver's own `make_observe_fn`, control fraction 1.0, all 3 objects, 27 views: 21 available / 6 virtual in scene 2, 23 / 4 in scene 1), captures again and compares with `np.array_equal`. Result, both scenes:
- agentview: rgb `array_equal` True (0 differing pixels), depth True (0 differing pixels), K / R / t equal True. This is the brief's check: **identical**.
- wrist home view: rgb True, depth True.
- the `sideview` model fields (`cam_pos`, `cam_quat`, `cam_fovy`) and data poses: bit-equal to before. Arm `qpos`, controller goal, gripper ramp and command, timestep, `cur_time`: equal.
- a fresh capture of the same state before the call equals the driver's frames (capture is deterministic).
- Not bit-exact, and why (Task 3's concern 1, now measured): the state after the call is not `array_equal` to the state before it in two places. `qacc_warmstart` differs in all entries (scene 2: 57 of 57, max 1.4e-10; scene 1: 39 of 39, max 5.2e-7) and the kinematics cache is refreshed (object poses differ by at most 1e-17 m in scene 2 and 2.5e-11 m in scene 1; the wrist camera extrinsics by 2e-17 m and 6e-15 in R). `time`, `qpos`, `qvel`, the other 204 to 240 entries of the integration state are bit-equal. Cause: `set_layout` ends in `step()`, so the scene is one solve and one cache refresh behind; the first `restore` (`mj_forward`) catches up. Proof that nothing else moved: `scene.restore(snapshot taken before the call)` reproduces the after-call state bit for bit (`phys`, `qpos`, arm q, object poses all `array_equal` True) and renders frames equal to the after-call frames including extrinsics (True for both cameras). The same results with control fraction 0.0 (1 observed object).

## Self-review

- Transcription: the file is the brief's block by `sed`, not retyped; `diff` against the brief is empty apart from the label comment. Every name the driver imports exists with the signature it uses (checked by the runs themselves; `HybridGrounder(memo, memo, scale=2)` satisfies the `hybrid.molmo is memo` guard).
- Guard: rerunning the scene-2 command into the used directory exits 1 with `../outputs/pilot/observe_smoke2/observe.jsonl exists and is not empty; choose a fresh --out`, before any server call; the md5 of `observe.jsonl` and `meta.json` unchanged.
- `invalid` branch (not reached by the smoke): in a scratch run with `Scene.set_layout` forced to fail, the driver wrote two rows `{layout_id, parent_id, k, scene, invalid: True, message}`, wrote `meta.json`, and printed `done ... observed objects 0` (output in the scratchpad, not the repo).
- Servers: both still up afterwards, GPU memory as before (GPU 0 31648 MiB, GPU 1 5750 MiB), no leftover process. The stray `pilot/scripts/__pycache__/measure_observe.cpython-312.pyc` created by importing the driver in the Step 3 script was deleted; no other file created in the repo.
- Slip against the wrapper rule: three stdlib-only one-liners (`ast.parse` of the driver and of my scratch script, and a `json.load` of two `layouts.json` to count layouts) ran once each with the system `python3`; they import nothing from the pilot and change nothing. Every pilot import went through `pilot/run.sh`.
- Not verified: a run with unreachable servers (the `PerceptionUnavailable` messages are the brief's, same as `measure_grounding.py`); the smoke covers one layout per scene, so the tier shares above are indicative only.

## Concerns

None blocking. Observations for the controller:
1. Step 3 is exact for every image the pipeline uses; the physics state is exact except `qacc_warmstart` (up to 5e-7) and 1e-11 m kinematics noise, from the first restore after a stepped state (see above). No effect on the measurement: the home frames are rendered before the first restore, and every observation render is made after an `mj_forward` at the posed configuration.
2. For Tasks 6 and 8: `adoption.resolved` is agreement between views, not correctness (scene 1 tomato_sauce_1 is resolved on ketchup_1 in both states); use `adoption.landing` / `err_norm` for correctness.
3. For Task 7: about 10 s + 18 s per observed object per state. Example: if one object in three triggers, as in both smoke layouts, plus 20% of the other two as controls (1.4 observed per state), about 35 s per state, about 4.7 h for the 480 states (144 + 336); with every object observed about 65 s, about 8.7 h. At that rate `observe.jsonl` totals about 180 MB over the two runs (about 320 MB if every object were observed), dominated by the 200-instance lists.
