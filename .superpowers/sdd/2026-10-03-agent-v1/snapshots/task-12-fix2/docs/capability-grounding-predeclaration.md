# Grounding comparison (bias 2): pre-declaration

Frozen 2026-09-30 before the first measurement run. Design: [2026-09-30-grounding-comparison-design.md](superpowers/specs/2026-09-30-grounding-comparison-design.md). Question: how much of the identity error of ASPIRE's text-prompted SAM3 grounding (bias 2) does ASPIRE's own Molmo-pointing path remove, offline on the pilot states and then in the closed loop.

## States, frames, calls

Scene 1: the 336 states of `outputs/pilot/transfer_v2` (112 layouts x 3 perturbations, `perturb_layout`); scene 2: the 144 states of `outputs/pilot/transfer_scene2` (48 x 3). Robot at home. Frames: agentview and wrist at 800 x 512 (SAM3, depth) and at 1600 x 1024 (Molmo only, 2x conditions). Prompts: the task's own words (`SceneConfig.prompts`); Molmo prompt "Point at {prompt}", first point. Working objects per state: target and its two neighbours, in scene order. Servers: SAM3 on 8114 (GPU 1), Molmo2-8B on vLLM 0.15.0 at 8122 (GPU 0; `pilot/serve_molmo.sh`, context 8192, one image per request, video disabled).

## Conditions

| condition | Molmo image | mask rule | fallback |
| --- | --- | --- | --- |
| T | - | text prompt, max score (the pilot so far) | - |
| P | 800 x 512 | point, max score (ASPIRE) | text |
| P_whole (primary) | 800 x 512 | point, largest of the three masks | text |
| P2x | 1600 x 1024 | point, max score | text |
| P2x_whole | 1600 x 1024 | point, largest | text |
| P_strict, P2x_strict | as above | largest | none (a camera without a point gives no cloud; none in both cameras is a failed estimate) |
| A (reported) | does Molmo's 1x point fall inside T's mask | | |

## Metrics

Per scene, prompt and condition: wrong-body rate (centre within 30 mm of another body), no-body rate, gross rate (> 30 mm from the own body), failed rate, non-gross median error, bias along the camera direction and truth k per object, duplicate-claim rate (two prompts on one body in a state). Parent-level bootstrap CIs; paired differences by estimate. A's AUC for T's wrong-body estimates. Projection: each condition's wrong-body rates substituted into the 2026-09-30 failure attribution of `x_priv` and `o_binned_s0`.

Confusable prompts: scene 1 alphabet soup, tomato sauce; scene 2 alphabet soup, tomato sauce, butter. Clean prompts: cream cheese box (both), ketchup, orange juice, milk (scene 2).

## Criteria

- **C-1 (identity, P_whole)**: on every confusable prompt the wrong-body rate is at most half of T's, and over all estimates of a scene at most 10%. Reported for P, P2x, P2x_whole and the strict variants as exploratory.
- **C-2 (no harm, P_whole vs T)**: clean prompts at most T + 2 points; non-gross median error within 1 mm of T's per scene; bias along the camera direction within 2 mm of T's per object.
- **C-3 (detector, reported)**: A's AUC at least 0.8.
- **C-4 (closed loop, stage 2, gated on C-1 for P_whole or one exploratory variant)**: paired success difference point minus text by call has its CI above 0 in each scene, and the share of failures with a target or neighbour on the wrong body is at most half of the text run's. Runs: `x_text_binned_frozen` vs `x_point_binned_frozen` (scene 2, `o_binned_s0` table frozen), `o_text_binned_s0` vs `o_point_binned_s0` (scene 1, binned learning online), executor M-v4, order seed 0.

Report: `outputs/pilot/grounding_report.{md,json}`; stage 2: `outputs/pilot/grounding_loop_report.{md,json}`.
