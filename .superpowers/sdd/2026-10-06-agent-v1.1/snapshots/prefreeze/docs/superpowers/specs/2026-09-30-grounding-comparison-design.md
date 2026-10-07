# Grounding comparison (bias 2): design

Status: sub-project C of the capability pilot, after the amodal corrector ([2026-09-27-amodal-corrector-design.md](2026-09-27-amodal-corrector-design.md), [2026-09-28-amodal-cross-object-design.md](2026-09-28-amodal-cross-object-design.md)). Bias 2 of the real-perception regime is the identity error: asked for "tomato sauce", SAM3's text grounding returns the mask of another object, and everything downstream (cloud, box, grasp) is done to that object, self-consistently. Measured on the existing runs (2026-09-30, from `perception.jsonl` centres against the truth at estimate time): scene 1 "alphabet soup" lands on the right can 49% of the time, scene 2 "alphabet soup" 14%, "tomato sauce" 23%, "butter" 34%; with bias 1 removed, a target or neighbour on the wrong body accounts for 86% (`o_binned_s0`) to 95% (`x_priv`) of the remaining failures, and success on the calls where every estimate is right is 0.84 / 0.92, the deterministic ceiling. Scores, mask size, merge mode and looking again from the same cameras do not detect it; oracle masks remove it (regime P), so it lives entirely in the text-to-mask step.

ASPIRE's own pipeline does not rely on SAM3's text grounding: `get_object_3d_points_and_masks_from_language` asks Molmo to point at the object in each camera ("Point at {name}"), segments at that pixel with SAM3's point prompt, and falls back to the text prompt only when no point or no mask comes back. The pilot has run the fallback path throughout because vLLM was not installed. This sub-project installs ASPIRE's path (done: `pilot/serve_molmo.sh`, venv `.venv-molmo` with ASPIRE's pinned `vllm==0.15.0`, `allenai/Molmo2-8B`) and measures what it changes, offline first, then in the loop. Written 2026-09-30 after a two-state smoke test on both scenes: Molmo answers in 0.8 s, says "There are none" when the object is out of view (the text prompt always returns a mask), fixes some look-alike confusions (butter in the wrist view, the alphabet soup can in the agent view), still confuses "tomato sauce" with the ketchup bottle and "alphabet soup" with the BUTTER box, and SAM3's point prompt sometimes returns a sub-part mask of 61 to 500 px as its top-scored result.

## 1. Decisions

| Question | Decision | Why |
| --- | --- | --- |
| Molmo hosting | ASPIRE's `molmo` extra in its own uv venv (`ASPIRE/aspire/sim/.venv-molmo`: Python 3.12, `vllm==0.15.0`, torch 2.9.1+cu128), served by `pilot/serve_molmo.sh` (tmux `cap-molmo`, GPU 0, port 8122, OpenAI endpoint) | ASPIRE's documented path and pinned versions; same operating pattern as `serve_sam3.sh`; cu128 wheels run on the 535 driver through minor-version compatibility, as the libero venv's cu126 torch already does |
| Server flags | ASPIRE's flags except the sizes: `--max-model-len 8192 --max-num-batched-tokens 8192 --max-num-seqs 2 --limit-mm-per-prompt '{"image": 1, "video": 0}' --gpu-memory-utilization 0.85` | vLLM profiles the largest modality; a maximum-size video item (16k tokens) and ASPIRE's 36864-token context both OOM on a shared 32 GB card. One image and a short prompt per request need none of that. Decoding is greedy and the prompt is ASPIRE's, so the answers are unchanged |
| Molmo prompt | "Point at {prompt}" with the task's own words (`SceneConfig.prompts`), first returned point, parsed by ASPIRE's `_parse_points` | Faithful to ASPIRE; the standing rule is no object-specific knowledge beyond the task's names |
| Point mask choice | Two rules: `max_score` (ASPIRE: the top-scored of SAM3's three multimask outputs) and `largest` (the largest of the three) | The smoke test showed the top-scored mask can be a cap or a label; "whole object" is the granularity a grasp needs, and "largest of three" assumes nothing about the object |
| Fallback | ASPIRE's rule (no point or no mask in a camera: use that camera's text mask) for the primary conditions; a no-fallback variant derived at analysis time | Molmo's "There are none" is one of the two things it clearly fixes, and ASPIRE's fallback throws it away; the variant costs no calls |
| Resolution | Molmo also gets a 1600 x 1024 render of the same view; the point is scaled to the 800 x 512 frame SAM3 and the depth use | At 800 x 512 a can is about 60 px wide and its label unreadable, while the ketchup bottle's "Tomato Ketchup" is legible: part of the semantic confusion may be pixels, not language. SAM3's geometry stays at 800 x 512 so only the pointing changes |
| States | The runs' own states: scene 1 `transfer_v2` 112 layouts x 3 perturbations (336), scene 2 `transfer_scene2` 48 x 3 (144), robot at home, `perturb_layout` as in the harness | Pairs with every earlier run's `est0` and with the failure attribution |
| Truth | Evaluation only: body landing (nearest true body within 30 mm of the estimate's centre), gross (> 30 mm from the own body), error vector, bias along the camera direction | Same definitions as the 2026-09-30 analysis and regime P |
| Primary condition | P-whole (point, `largest`, 1x, ASPIRE fallback); P, P2x and P2x-whole exploratory | One pre-declared primary avoids picking the best of four after the fact; the smoke test already argues against `max_score` |
| Closed loop | Stage 2 after stage 1, gated on C-1: text and point runs under the current executor, paired by call | The in-loop number is what the user asked for; rerunning the text baselines removes the executor confound (M-v2/M-v3 earlier, M-v4 now) |

## 2. Conditions

All on the same frames, the same SAM3 server and the same merge rule (`merge_views`), the full pipeline to the oriented box.

| condition | Molmo image | mask rule | fallback | computed |
| --- | --- | --- | --- | --- |
| T | - | text prompt, max score (current pipeline) | - | measurement |
| P | 800 x 512 | point, `max_score` | text | measurement |
| P-whole | 800 x 512 | point, `largest` | text | measurement (primary) |
| P2x | 1600 x 1024 | point, `max_score` | text | measurement |
| P2x-whole | 1600 x 1024 | point, `largest` | text | measurement |
| P-strict, P2x-strict | as above | `largest` | none: a camera without a point contributes no cloud; no point in either camera is a failed estimate | measurement (a second local box fit on the same clouds, no extra calls) |
| A (reported, not a condition) | - | does Molmo's 1x point fall inside T's mask | - | derived from the logged points and masks |

Calls per state: text masks 3 prompts x 2 cameras (already the cost of T), Molmo 3 x 2 at 1x and 3 x 2 at 2x, SAM3 point prompts one per distinct point (at most 12). About 20 to 25 s per state; about 3 h for both scenes sequentially, about 2 h with the two scenes in parallel (two simulators on GPU 1, SAM3 on GPU 1, Molmo on GPU 0).

## 3. Package changes

```
pilot/serve_molmo.sh                 # done: start | stop | status for the vLLM server
pilot/cap_pilot/grounding.py         # MolmoClient (point, alive), Sam3Client.segment_point (3 masks), choose_mask(rule), point_in_mask, scale_point;
                                     #   Grounder protocol: TextGrounder (today's masks()), PointGrounder(molmo, sam3, rule, fallback, molmo_frames)
pilot/cap_pilot/perception.py        # PoseEstimator(grounder=None) delegates masks() to the grounder; ObjectEstimate.grounding (per-camera point, raw text, rule, fallback used) serialised
pilot/scripts/measure_grounding.py   # --scene --layouts-from --out [--perturbations 3 --limit N --no-2x]: per state, frames at 1x and 2x, all conditions, truth, rows to grounding.jsonl + meta.json
pilot/cap_pilot/grounding_stats.py   # landing, confusion tables, rates with parent-cluster bootstrap CIs, paired T-vs-P differences, duplicate claims, A's AUC, k_true per condition, success projection, verdicts, markdown
pilot/scripts/analyze_grounding.py   # -> outputs/pilot/grounding_report.{md,json}
pilot/scripts/run_online.py          # --grounding text|point|point_whole|point2x|point2x_whole (stage 2); Harness(grounding=...) builds the grounder and, for 2x, captures the extra frames
pilot/scripts/analyze_grounding_loop.py  # stage 2: paired success by call, failure attribution by estimate landing, identity rate among contacts -> grounding_loop_report.{md,json}
pilot/tests/test_grounding.py, test_grounding_stats.py, additions to test_perception.py (grounder in the estimator with fake clients), test_harness.py (--grounding wiring)
docs/capability-grounding-predeclaration.md, docs/capability-grounding-results.md
```

`measure_grounding.py` computes all seven conditions from shared calls (one text mask, one 1x point, one 2x point and one point-prompt call per distinct point, per camera and prompt) and fits the box per condition locally; A needs only the logged points and text masks. Each row (one state, one object) logs, per camera: text mask score / px / landing body (through the depth image), Molmo 1x and 2x raw text, point, latency and landing body, the three point masks' scores and px and the chosen one per rule, point-in-text-mask; per condition: centre, extent, n_points, merge mode, failed flag, error vector, landing body, `shape_features` (for the bias along the camera direction); plus the true poses of all movable bodies. Masks themselves are not stored.

## 4. Analysis and pre-declared criteria

Per scene, prompt and condition over the 336 / 144 estimates (parent-level bootstrap CIs; paired differences by estimate):

- wrong-body rate (centre within 30 mm of another body), no-body rate, gross rate, failed rate (strict variants);
- non-gross median error and bias along the camera direction, and the truth k per object (`(c_raw - c_true) . d / D`) under each condition, to see whether a different mask moves bias 1;
- duplicate-claim rate (two prompts on one body in a state);
- A: AUC of "point outside T's mask" (and of the point-to-mask distance) for T's wrong-body estimates, against regime P's self-signals (0.71 to 0.78);
- projection: with each condition's wrong-body rates substituted into the 2026-09-30 failure attribution of `x_priv` and `o_binned_s0` (target-wrong failures recovered at the target-right success rate), the implied closed-loop success. A projection, labelled as such.

Confusable prompts: scene 1 "alphabet soup", "tomato sauce"; scene 2 "alphabet soup", "tomato sauce", "butter". Clean prompts: "cream cheese box" in both scenes; "ketchup", "orange juice", "milk" in scene 2.

- **C-1 (identity, primary = P-whole)**: on every confusable prompt the wrong-body rate is at most half of T's, and over all prompts of a scene it is at most 10%. Reported for P, P2x, P2x-whole and the strict variants as exploratory.
- **C-2 (no harm, P-whole vs T)**: on every clean prompt the wrong-body rate is at most T's plus 2 points; the non-gross median error is within 1 mm of T's; the bias along the camera direction is within 2 mm of T's per object.
- **C-3 (detector, reported)**: A's AUC at least 0.8.
- **C-4 (closed loop, stage 2)**: paired success difference point minus text by call has its CI above 0 in each scene, and the share of failures with a target or neighbour on the wrong body is at most half of the text run's.

Gate for stage 2: C-1 holds for P-whole, or for one exploratory variant, which is then the in-loop grounding and is disclosed as such. If C-1 holds for no variant, stage 2 is not run and the results document says what the remaining errors are (semantic, pixel, or mask) from the confusion tables and the 2x comparison.

## 5. Runs

Stage 1 (measurement, no execution): `outputs/pilot/grounding_scene1/` and `grounding_scene2/` from `measure_grounding.py`, `grounding_report.{md,json}` from `analyze_grounding.py`.

Stage 2 (closed loop, executor M-v4, slowed closing, order seed 0, SAM3 and Molmo in the loop), four runs, pairs in parallel:

| run | scene | grounding | corrector | compares with |
| --- | --- | --- | --- | --- |
| x_text_binned_frozen | 2 | text | `o_binned_s0` table, frozen | the new baseline (same executor) |
| x_point_binned_frozen | 2 | gated variant | `o_binned_s0` table, frozen | x_text_binned_frozen, paired by call |
| o_text_binned_s0 | 1 | text | binned, learning online | the new baseline |
| o_point_binned_s0 | 1 | gated variant | binned, learning online | o_text_binned_s0, paired by call |

About 50 min per scene-2 run and 1.8 h per scene-1 run; about 2.5 h wall with the pairs in parallel. `analyze_grounding_loop.py` reports paired success (by call and per object), failure attribution by estimate landing (the 2026-09-30 method, now in `grounding_stats`), identity rate among contacts, and the corrector's k against the truth k under point grounding.

## 6. Testing

Pure: `_parse_points` outputs scaled to pixels and from 2x to 1x; `choose_mask` under both rules, including the empty case; `point_in_mask`; `PointGrounder` with fake Molmo and SAM3 clients: point found, "There are none" with and without fallback, SAM3 returning no mask, two cameras with one point missing; `PoseEstimator(grounder=...)` on the synthetic frames of `test_perception.py` produces an estimate and serialises `grounding`; `grounding_stats` on synthetic rows: landing classification, confusion tables, paired differences, AUC, projection arithmetic, each verdict's true and false branch, markdown rendering. Slow (server-dependent, skipped when a server is down): Molmo returns a point inside the image for a rendered scene-1 frame; `/segment_point` returns three masks; `estimate_with_fallback` with the point grounder returns non-failed estimates for one layout in each scene; `run_online.py --grounding point_whole --limit 1` completes a state.

## 7. Not in scope

Prompt wording beyond the task's names; VLM verification on crops, re-asking with two candidates, or any disambiguation logic; changes to the amodal corrector (its k is re-measured per condition, not re-learned); the uid-61000 SAM3/GraspNet pair on GPU 0 (not ours, left running); real images.
