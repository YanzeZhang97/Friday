# Real-perception regime (P): design

Status: design for replacing the hand-made Gaussian pose noise of regime U ([capability-uncertainty-results.md](../../capability-uncertainty-results.md)) with ASPIRE's own perception pipeline, in two stages: (A) measure its error distribution on the logged pilot states, (B) run the transfer protocol with the estimator in the loop. Written 2026-09-26 after a read-only survey of the ASPIRE perception code and two throwaway probes. It does not change the pilot's hypotheses; it changes where the agent's uncertainty comes from.

## 1. Decisions taken during the survey

| Question | Decision | Evidence |
| --- | --- | --- |
| Which perception | ASPIRE's `get_object_pose` pipeline (`aspire/sim/cap/integrations/franka/libero.py`), reproduced in-process step by step: SAM3 text-prompt segmentation through ASPIRE's FastAPI server, depth deprojection with ASPIRE's intrinsics/extrinsics conventions, ASPIRE's two-view merge rule, DBSCAN (eps 5 mm, min 10), 0.1 mm jitter, statistical outlier removal (20 neighbours, 2.0 std), open3d oriented bounding box; position = box centre | Probe on 3 layouts: cheese box centre within 1-2 mm, cans biased +11 to +15 mm toward the agentview camera, gross errors of 130-200 mm when SAM3 segments the other can; SAM3 scores 0.01-0.25 |
| SAM3 server | `aspire.sim.cap.serving.launch_sam3_server` in `.venv-libero`, port 8114, `CUDA_VISIBLE_DEVICES=1`, `HF_HUB_OFFLINE=1` (weights cached under `~/.cache/huggingface/hub/models--facebook--sam3`), run in tmux session `cap-sam3` | Started during the survey; 5.4 GB on GPU 1; `/health` answers 404 when alive (ASPIRE convention); 0.85 s per (image, prompt) at 800x512 |
| Molmo point prompts | Not used. ASPIRE queries Molmo first and falls back to SAM3 text prompts when the request fails; vllm is not installed in `.venv-libero`, so on this machine the fallback is the effective pipeline | `molmo.py` returns `(None, None)` after 3 failed attempts; `get_object_3d_points_and_masks_from_language` then calls `segment_sam3_text_prompt` |
| Resolution and cameras | 800x512 (ASPIRE's LIBERO wrapper), `f = 0.5*H/tan(fovy/2)`, principal point at the image centre; cameras `agentview` (world (0.607, 0, 0.96), fovy 45, looking toward -x and down) and `robot0_eye_in_hand` (on the hand, +5 cm along hand x, fovy 75, looking straight down at home from 0.34 m above the table) | `simulators/libero.py` lines 63-64 and 479-486; probe |
| Frames | Camera-to-world = `cam_xmat @ diag(1,-1,-1)` (MuJoCo camera to OpenCV), points in the MuJoCo world frame. ASPIRE expresses them in the robot base frame; a rigid transform, no effect on errors | `simulators/libero.py` lines 447-477 (Ry(pi) Rz(pi) = diag(1,-1,-1)) |
| Depth | `sim.render(depth=True)`, vertical flip, `robosuite.utils.camera_utils.get_real_depth_map` | as ASPIRE; probe depth ranges 0.58-2.71 m (agentview), 0.04-0.36 m (wrist at home) |
| Truth masks | MuJoCo segmentation render (`objtype 5` = geom), all geoms of the object's body: the visual geom is group 1 and is not in `ObjectInfo.geom_ids` (collision geoms) | probe: visible pixels 1.7k-4.3k per working object in agentview |
| Prompts | LIBERO task language: `cream cheese box`, `alphabet soup`, `tomato sauce`. Fixtures (ketchup, basket) known exactly, as in regime U | BDDL `(:language pick up the cream cheese box and put it in the basket)`, sibling tasks name the cans this way |
| Deviations from ASPIRE's code | (1) 1:1 deprojection (`filter_invalid=False`) instead of ASPIRE's truncation when point count and mask size differ; (2) KD-tree nearest distance in the merge rule instead of the N x M matrix; (3) seeded RNG for the 0.1 mm jitter; (4) no Molmo request | identical masks and boxes; (1) matters only if a pixel falls outside the 0.015-20 m clip, which does not happen here |
| Estimate to state | xy from the box centre; z and tilt from the truth (as in U); yaw: cheese from the horizontal long axis of the box (mod pi), cans keep the true yaw (rotationally symmetric, the executor's closing angles do not depend on it) | ASPIRE's own docstring: the quaternion "may be unreliable" |
| Failed estimates | per object: multiview, then agentview-only, then wrist-only, then the previous estimate of this object; if none exists the plan evaluation is recorded with `perception_failed = true`, excluded from decisions, its rate reported | Stage A measures the rate |
| Budget | SAM3 is shared through the server's GPU semaphore; three harness workers; Stage A about 3000 SAM3 calls (45 min), each Stage B run about 1000 estimates x 6 calls (1.5-2 h) | probe timing |

## 2. Scope

Stage A (no executor change): a perception module reproducing the pipeline; a measurement over the 336 pilot states (112 layouts x 3 perturbations, the same `perturb` as the runs) x 3 working objects x four views: multiview at home, agentview-only at home, wrist-only at home, wrist-only close-up (the "look again" lever); truth-based occlusion; a report with pre-declared verdicts P-a to P-c.

Stage B (estimator in the loop): the harness's `estimate()` uses the estimator; two runs on the U layouts/splits/perturbations/plans: `p_raw` (the pipeline as is) and `p_corr` (per-object constant xy bias from Stage A removed: a privileged learner, the upper bound on the value of the learnable bias). Analysis: the regime U protocol (U-a to U-d) plus perception self-signal calibration (P-d) and the raw-vs-corrected comparison (P-e).

Out of scope now: the look-again action inside the decision loop (Stage A measures whether it is a real lever), more objects, GraspNet grasp sampling, Molmo, cuRobo.

## 3. Package additions

```
pilot/serve_sam3.sh                    # start/stop/status of the SAM3 server (tmux cap-sam3, GPU 1)
pilot/cap_pilot/perception.py          # capture, Sam3Client, pure helpers, PoseEstimator, estimate_to_state, self-signal features
pilot/scripts/measure_perception.py    # Stage A collection -> outputs/pilot/perception_a/perception_samples.jsonl, frames/, meta.json
pilot/scripts/analyze_perception.py    # Stage A report -> perception_report.md/json
pilot/cap_pilot/harness.py             # perturb_layout() factored out; estimator injection; perception.jsonl; executor.json "perception" block
pilot/scripts/run_transfer.py, run_worker.py   # --perception {none,sam3}, --perception-view, --bias-json
pilot/scripts/analyze_uncertainty.py   # --sigma override; per-object raw-slack bins; self-signal calibration variant; P-d/P-e
pilot/tests/test_perception.py, test_analyze_perception.py, additions to test_harness.py
docs/capability-perception-predeclaration.md, docs/capability-perception-results.md
```

## 4. Perception module

Pure helpers (no scene, no server), each unit-tested:

- `deproject(depth, K) -> (H*W, 3)` camera-frame points, OpenCV convention, one point per pixel, row-major; `to_world(pts, R_cv, t)`.
- `best_result(results) -> (mask, score, score_gap)`: the maximum-score SAM3 result (ASPIRE), `score_gap` = best minus second best (0 if single).
- `merge_views(pts_agent, pts_wrist, score_agent, score_wrist, thresh=0.01) -> (pts, mode)`: ASPIRE's rule: union when any agent point lies within 1 cm of a wrist point (cKDTree), otherwise the higher-score view; `mode` in `union, agent, wrist`; empty inputs handled as ASPIRE does.
- `fit_obb(pts, rng) -> OBB(center, R, extent) | None`: DBSCAN keeps every cluster with at least 10 points (a distant 50-point blob survives, a 5-point one does not), jitter, statistical outlier removal, open3d OBB; `None` below 10 points.
- `yaw_from_obb(obb, half_xy) -> float`: project the box axes on the horizontal plane, take the axis with the larger horizontal extent as the footprint's long side, return its angle mod pi.
- `truth_mask(seg, body_geom_ids)`, `mask_iou(a, b)`.
- `self_signals(estimate, spec) -> dict`: `p_score_agent, p_score_wrist, p_score_gap, p_n_points, p_extent_ratio` (largest horizontal extent over the known largest footprint dimension), `p_merge_mode` (0 agent, 1 wrist, 2 union). Truth-derived quantities (errors, IoU, visibility) never enter features.

Scene-facing:

- `capture(scene, cam, W=800, H=512, seg=True) -> CameraFrame(rgb, depth, seg, K, R_cv, t)`.
- `Sam3Client(url="http://127.0.0.1:8114")`: `alive()`, `segment(rgb, prompt)`; raises `PerceptionUnavailable` when the server is down (the harness fails fast at start).
- `PoseEstimator(scene, client, prompts, W, H, seed)`: `estimate(names, view="multiview", frames=None) -> dict[name, ObjectEstimate]`; one SAM3 call per (view, object), the three view modes share the same masks.
- `ObjectEstimate`: `name, view, center (3,) | None, yaw | None, extent, n_points, scores {cam}, score_gap {cam}, mask_px {cam}, merge_mode, failed, reason, time_s`.
- `estimate_to_state(true_state, estimates, objects, fallback) -> (WorldState, info)`: the rules of Section 1; `info` = failed objects and the source used per object.

## 5. Stage A protocol

States: the 336 `(layout, k)` states of `transfer_v2` (same `perturb_layout`), robot at the perturbed home configuration. Per state: capture both cameras with segmentation; per object: SAM3 on both images; multiview, agentview-only and wrist-only estimates from those masks; occlusion truth: unoccluded pixel count per object and camera by moving the other movable working objects 1 m below the table (qpos edit, `mj_forward`, segmentation render, qpos restored, no physics step). Close-up: per object, IK for the hand top-down (closing angle 0) at `(x_obj, y_obj, table_top + 0.20)` warm-started from home; the fingertips are then 9 cm above the table, above every workspace object (cans 7.6 cm), the ketchup is 12 cm outside the workspace; configuration set kinematically, wrist capture, one SAM3 call, wrist-only estimate; `T_look = 2 * max_j |q_look - q_home| / 0.8 s` (the executor's streamed joint speed); IK failure recorded. Total about 3000 SAM3 calls.

Row schema (`perception_samples.jsonl`, one per state x object x view): identifiers (`layout_id, parent_id, band, k, obj, view`), estimate fields, truth (`true_xy, true_yaw, err_xy, err_norm, err_along_cam` (projection on the horizontal unit vector from the object to the agentview camera), `err_perp, yaw_err` for the cheese, `z_err`), masks (`iou_agent, iou_wrist, visible_px_*, unoccluded_px_*, occluded_frac_*`), timing, `T_look` and `ik_ok` for the close-up. `frames/` holds RGB with mask overlays for 6 states. `meta.json` holds prompts, resolution, server info, git-less code version (file hashes).

## 6. Stage A analysis and pre-declared verdicts

Per view x object: n, failure rate, gross rate (`err_norm > 30 mm`), median / p90 / p95 of non-gross `err_norm`, bias vector with paired-by-parent bootstrap CI, bias along the camera direction, per-axis sigma after bias removal, z bias, cheese yaw error (median, p90), time per estimate.

- P-a (bias): for at least one object the multiview bias CI excludes zero and `|bias| >= 0.5 * sigma_resid`.
- P-a' (self-diagnosis): gross rate >= 5% and at least one self-signal has AUC >= 0.8 for gross errors (multiview).
- P-b (occlusion): Spearman(occluded fraction, err_norm) >= 0.3 in agentview, or the gross rate in the most-occluded tercile is at least twice the least-occluded one.
- P-c (lever): close-up vs home multiview, paired per (state, object): the gross rate at least halves or the median err_norm falls by at least 30%, and median `T_look <= 4 s`.
- Structure summary: cross-object correlation of bias-removed errors within a state; R^2 of a per-object constant bias; U-equivalence: pooled RMS sigma of bias-removed non-gross multiview error, and per object the fraction of estimates with `|err_axis| > slack/2` (cans 8.5 mm slack over any horizontal axis, cheese 18.5 mm along its short side).

Consequences: P-a or P-a' true means the calibration layer in Stage B gets the self-signals and per-object features; P-c true means the look-again action becomes the next follow-up; P-b true means occlusion is already present without adding objects.

## 7. Stage B protocol

`run_transfer.py --layouts-from outputs/pilot/transfer_v2 --perception sam3 --perception-view multiview --workers 3` writes `outputs/pilot/p_raw`; the same with `--bias-json outputs/pilot/perception_a/bias.json` writes `outputs/pilot/p_corr`. Estimates happen where regime U drew noise: `est0` at the initial state (shared by the first calls of the three plans) and a fresh estimate before every later call; the scene is at the true physics state at those moments, the robot at home. `executor.json` gains `"perception": {mode, view, W, H, prompts, bias_xy, server}`; `sigma_xy` stays 0. A `perception.jsonl` row per estimate holds every `ObjectEstimate` plus truth errors (analysis only). `features.jsonl` rows gain `phi_percep` (self-signals of the estimate used for that state).

Analysis: `analyze_uncertainty.py --sigma <Stage A pooled sigma>` for the normalised bins, plus per-object raw-slack tables; calibration variants on held-out positive-verdict calls: planner constant, slack bins (U design), slack + self-signal bins (`p_extent_ratio`, `p_score_agent` terciles); decisions at the lambda grid with paired bootstrap; reactive bound. Verdicts: U-a to U-d unchanged; P-d: the self-signal table beats the slack-only table in Brier (paired bootstrap CI excludes 0); P-e: `p_corr` success minus `p_raw` success > 0 with a paired CI excluding 0 (the value of the learnable bias).

## 8. Testing

Pure (default suite): deproject/project round trip on synthetic depth; `best_result` and `score_gap`; the merge rule (near: union; far: higher score; one side empty); `fit_obb` recovers a synthetic box's centre within 1 mm and extent within 2 mm, keeps a 50-point far blob (documenting ASPIRE's behaviour) and drops a 5-point one; `yaw_from_obb` on rotated boxes including the mod-pi wrap; `estimate_to_state` rules and the fallback chain; `self_signals` never contain truth fields; measurement row schema; analysis metrics on synthetic samples (bias CI, gross rate, AUC, occlusion Spearman, paired close-up comparison).

Slow (scene, no server): table pixels deproject to `TABLE_TOP` within 3 mm in both cameras; truth masks non-empty for the three objects at home; unoccluded counts >= visible counts; the close-up IK reaches a workspace point with the fingertips above 9 cm.

Server-dependent (skipped when 8114 is down): the cheese box estimate at layout 0 is within 10 mm; `Harness.run_layout` with the real estimator on one layout writes `perception.jsonl` and plans on estimated poses. Harness with a fake estimator (monkeypatched): `plan_poses` reflect the fake offsets, the fallback marks `perception_failed`.

## 9. Documents

`docs/capability-perception-predeclaration.md` (Stage A and B verdict rules above, frozen before the data), `docs/capability-perception-results.md` (both stages), ledger under `.superpowers/sdd/2026-09-26-real-perception-regime/`.
