# Grounding comparison (bias 2): results

Executed 2026-09-30 to 2026-10-01 as pre-declared in [capability-grounding-predeclaration.md](capability-grounding-predeclaration.md). This document covers stage 1 (measurement, no execution) and the stage-2 gate; Section 8 is an addendum, an exploratory closed-loop run in scene 2 made after the gate had failed, at the user's request, and outside the pre-declaration. Design: [2026-09-30-grounding-comparison-design.md](superpowers/specs/2026-09-30-grounding-comparison-design.md). Bias 2 is the identity error of the pilot's real perception. Asked for "tomato sauce", SAM3's text grounding returns the mask of another object, and the cloud, the box and the grasp then follow that object. ASPIRE's own pipeline asks Molmo to point at the object in each camera and segments at that pixel with SAM3's point prompt. It falls back to the text prompt when no point or no mask comes back, and the pilot had run only that fallback so far. Question: how much of the identity error does the pointing path remove on the pilot's own states, what remains (semantic, pixel or mask), and does it move the geometry the amodal corrector was learned on. Code: `pilot/cap_pilot/grounding.py` (Molmo client, point grounder), `perception.py` (grounders in the estimator), `grounding_measure.py` and `scripts/measure_grounding.py` (measurement), `grounding_stats.py` and `scripts/analyze_grounding.py` (statistics and verdicts); servers `pilot/serve_sam3.sh` and `pilot/serve_molmo.sh`. Data: `outputs/pilot/grounding_scene1/` and `outputs/pilot/grounding_scene2/` (`grounding.jsonl`, `meta.json`; logs `outputs/pilot/grounding_scene{1,2}.log`). Report: `outputs/pilot/grounding_report.{md,json}`. The numbers in Sections 2 to 6 are copied from `grounding_report.json` or computed from its fields (sums of its confusion counts are marked "derived"). The one exception is the projection's inputs in Section 4, recomputed from the two runs' logs by the function the report uses. The numbers in Section 1 come from the logs, `meta.json` and the rows, and Section 7 names the source of each number it adds.

## 1. What was run

**States.** Scene 1: the 336 states of `outputs/pilot/transfer_v2` (112 layouts from 56 parents, 3 perturbations each by `perturb_layout`). Scene 2: the 144 states of `outputs/pilot/transfer_scene2` (48 layouts from 24 parents, 3 perturbations). Robot at home. In each state the target and its two neighbours are estimated, one row per object: 1008 rows in scene 1, 432 in scene 2. The prompts are the task's own words: "alphabet soup", "tomato sauce" and "cream cheese box" in scene 1, plus "ketchup", "orange juice", "milk" and "butter" in scene 2. Molmo is asked "Point at {prompt}" and its first point is used.

**Frames.** Each state has the agentview and wrist views at 800 x 512 (RGB and depth: SAM3, the clouds and the box fit). The same two views are also rendered at 1600 x 1024 for Molmo only (the 2x conditions); the point is scaled back to the 800 x 512 frame.

**Conditions.** The seven of the pre-declaration. All are computed from shared calls on the same frames, with the same SAM3 server and the same view-merge rule, and the box is fitted locally per condition.

| condition | Molmo image | mask | fallback |
| --- | --- | --- | --- |
| T | - | text prompt, top-scored mask (the pilot so far) | - |
| P | 800 x 512 | point prompt, top-scored of SAM3's three masks (ASPIRE) | the text mask, in a camera without a point or a mask |
| P_whole (primary) | 800 x 512 | point prompt, largest of the three | text |
| P2x | 1600 x 1024 | point prompt, top-scored | text |
| P2x_whole | 1600 x 1024 | point prompt, largest | text |
| P_strict, P2x_strict | 800 x 512, 1600 x 1024 | point prompt, largest | none: a camera without a point gives no cloud; no point in either camera is a failed estimate |

**Calls and time** (from the logs). Each state makes 6 SAM3 text calls (3 prompts x 2 cameras), 12 Molmo calls (3 prompts x 2 cameras x 2 resolutions) and 6 to 12 SAM3 point-prompt calls (one per distinct point).

| scene | states | rows | invalid states | SAM3 text calls | Molmo calls | SAM3 point calls | wall clock | per state |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2 | 144 | 432 | 0 | 864 | 1728 | 1371 | 2026-09-30 23:45 to 10-01 00:33 (47.7 min) | 19.9 s |
| 1 | 336 | 1008 | 0 | 2016 | 4032 | 3258 | 2026-10-01 00:33 to 02:17 (103.9 min) | 18.6 s |

Every row carries all seven conditions. Each Molmo answer is classified per camera and resolution:

- Scene 1: 3353 points and 679 "There are none." out of 4032.
- Scene 2: 1414 points and 314 "none" out of 1728.
- No answer was garbled and no reply was empty (a server error).

Most "none" answers come from the wrist camera (632 of 679 and 252 of 314), where the object is often out of view. In the agentview at 1x, Molmo gave no point for 30 estimates in scene 1 and 40 in scene 2. The median Molmo latency is 0.7 s per request.

**Servers.**

- SAM3: GPU 1, port 8114 (`pilot/serve_sam3.sh`).
- Molmo2-8B (`allenai/Molmo2-8B`): vLLM 0.15.0, GPU 0, port 8122 (`pilot/serve_molmo.sh`).
- Molmo flags are ASPIRE's except the sizes: `--max-model-len 8192 --max-num-batched-tokens 8192 --max-num-seqs 2 --limit-mm-per-prompt '{"image": 1, "video": 0}' --gpu-memory-utilization 0.85`, together with `--trust-remote-code --dtype bfloat16`.
- Decoding is greedy (temperature 0) and the prompt is ASPIRE's.

The sizes differ because ASPIRE's 36864-token context and a maximum-size video item each run out of memory on the shared 32 GB card (the design's Decisions table). One image and a short prompt per request need neither.

**Code.** `meta.json` records the same hashes at the start of both scenes: `perception.py` ec31683e6aac, `grounding.py` c432761c9646, `grounding_measure.py` d836b2fb2129, `harness.py` c2226fe04df1, `scene.py` 6e492598cddd. `harness.py` was saved again at 00:33:57 (Task 6's closed-loop wiring), after scene 1's process had already loaded it; the measurement uses only its `Writer` and `perturb_layout`. Analysis: `pilot/run.sh python scripts/analyze_grounding.py --scene1 ../outputs/pilot/grounding_scene1 --scene2 ../outputs/pilot/grounding_scene2 --out ../outputs/pilot/grounding_report`.

**Truth** (used for evaluation only).

- **Landing:** an estimate is on its own body when its centre is within 30 mm of that body's true centre in the table plane. Otherwise it is on the nearest other body within 30 mm (a wrong body), and otherwise on no body.
- **Gross:** not on its own body, or failed. The median error and the bias along the camera are taken over the non-gross estimates.
- **Bias along the camera:** the planar error projected on the horizontal direction from the estimate toward its principal camera (the agentview, unless the estimate uses the wrist cloud alone). Positive means toward the camera.
- **Truth k:** that bias divided by the cloud's depth extent along the same direction. This is the quantity the amodal corrector learns.
- **CIs:** 95% parent-cluster bootstrap intervals (500 resamples).

**Rulings and deviations that touch the measurement.**

1. **The scenes ran one after the other** (scene 2, then scene 1) instead of in parallel as the plan's command had them. With two clients, vLLM batches their requests together, and Molmo's points for identical images shift by 1 to 3 thousandths of the image (seen in the Task 3 smoke test). With one client the answers are reproducible. Measured wall time: 151.6 min of measurement for the two scenes one after the other (47.7 and 103.9 min).
2. **The pre-declaration was written after the smoke runs.** The two-state smoke runs of both scenes (Task 3) had already printed landings. Its criteria are the design's, unchanged.
3. **The box fit's jitter is reseeded.** Its 0.1 mm jitter is reseeded per (state, object) before every condition's fit. Conditions with identical masks therefore give identical estimates (a condition whose cameras all fell back to the text mask reproduces T exactly), and no row depends on the order in which the conditions ran.
4. **Molmo answers are classified** as point, none ("There are none"-style text), garbled (text without a parsable point) or error (empty reply). Only point and none occurred, so every missing point here is Molmo saying the object is not there.
5. **The distance score was not computed.** The design's second detector score is the point-to-mask distance, but the rows store only whether the point falls inside T's mask. A is reported as the AUC of that boolean (Section 4).
6. **C-2's error clause is pooled per scene.** It is the pre-declared one: the non-gross median, pooled per scene (the plan's code had it per object). The bias clause is per object. The pooled median compares differently selected subsets when a condition changes which estimates are non-gross, so Section 3 reads it beside the per-object medians. Read per object, as the plan's code had it, the error clause fails too (scene 1's tomato sauce differs by 1.13 mm, scene 2's milk by 1.99 mm), so C-2's verdict does not depend on the pooling choice.
7. **All three verdicts fail closed:** a clause with a missing value counts as failed, and C-3 fails when a scene is missing from the report or has no AUC. C-3's rule was changed after the final review; until then it left a missing AUC out of its minimum. No clause here had a missing value and both scenes have an AUC, so the measured AUCs (0.763 and 0.820) and the C-3 verdict (False) are unaffected.

## 2. Identity per condition

The tables below give the wrong-body rate per prompt and condition, with the primary's paired difference against T by estimate.

- The scene-wide rows cover all estimates of the scene.
- "No body" and "own body" are derived from the confusion tables further down.
- A duplicate claim is a state in which two prompts land on the same body.

Scene 1:

| prompt | n | T | P | P_whole | P_strict | P2x | P2x_whole | P2x_strict | P_whole minus T [95% CI] |
|---|---|---|---|---|---|---|---|---|---|
| alphabet soup (confusable) | 336 | 0.420 | 0.271 | 0.229 | 0.214 | 0.146 | 0.110 | 0.080 | -0.190 [-0.308, -0.076] |
| tomato sauce (confusable) | 336 | 0.211 | 0.756 | 0.783 | 0.783 | 0.479 | 0.476 | 0.476 | +0.571 [+0.484, +0.668] |
| cream cheese box (clean) | 336 | 0.003 | 0.006 | 0.006 | 0.006 | 0.009 | 0.021 | 0.021 | +0.003 [-0.009, +0.018] |
| all estimates, wrong body | 1008 | 0.211 | 0.344 | 0.339 | 0.334 | 0.211 | 0.202 | 0.192 | |
| all estimates, no body (derived) | 1008 | 0.055 | 0.062 | 0.168 | 0.150 | 0.074 | 0.222 | 0.202 | |
| all estimates, own body (derived) | 1008 | 0.734 | 0.593 | 0.493 | 0.512 | 0.714 | 0.575 | 0.594 | |
| duplicate claims (share of states) | 336 | 0.548 | 0.196 | 0.149 | 0.134 | 0.173 | 0.098 | 0.080 | |

Scene 2:

| prompt | n | T | P | P_whole | P_strict | P2x | P2x_whole | P2x_strict | P_whole minus T [95% CI] |
|---|---|---|---|---|---|---|---|---|---|
| alphabet soup (confusable) | 48 | 0.854 | 0.146 | 0.312 | 0.167 | 0.062 | 0.125 | 0.062 | -0.542 [-0.792, -0.239] |
| tomato sauce (confusable) | 48 | 0.646 | 0.542 | 0.521 | 0.521 | 0.542 | 0.458 | 0.458 | -0.125 [-0.417, +0.115] |
| butter (confusable) | 54 | 0.574 | 0.130 | 0.130 | 0.130 | 0.185 | 0.204 | 0.204 | -0.444 [-0.704, -0.185] |
| cream cheese box (clean) | 24 | 0.000 | 0.083 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 [0.000, 0.000] |
| ketchup (clean) | 102 | 0.010 | 0.020 | 0.000 | 0.010 | 0.010 | 0.029 | 0.029 | -0.010 [-0.029, 0.000] |
| orange juice (clean) | 96 | 0.021 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | -0.021 [-0.052, 0.000] |
| milk (clean) | 60 | 0.083 | 0.017 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | -0.083 [-0.200, 0.000] |
| all estimates, wrong body | 432 | 0.257 | 0.104 | 0.109 | 0.095 | 0.093 | 0.097 | 0.090 | |
| all estimates, no body (derived) | 432 | 0.037 | 0.053 | 0.118 | 0.095 | 0.051 | 0.123 | 0.097 | |
| all estimates, own body (derived) | 432 | 0.706 | 0.843 | 0.773 | 0.787 | 0.856 | 0.780 | 0.796 | |
| duplicate claims (share of states) | 144 | 0.632 | 0.167 | 0.160 | 0.125 | 0.160 | 0.174 | 0.146 | |

Failed estimates occur only in the strict variants. In scene 1 there are 4 (P_strict) and 11 (P2x_strict) of 1008, all "alphabet soup". In scene 2 there are 10 and 7 of 432, all "ketchup".

The next two tables show where the estimates land, as counts, with the right body first.

Scene 1:

| prompt | lands on | T | P | P_whole | P_strict | P2x | P2x_whole | P2x_strict |
|---|---|---|---|---|---|---|---|---|
| alphabet soup (336) | alphabet soup (right) | 167 | 203 | 173 | 189 | 239 | 203 | 218 |
|  | cream cheese box | 72 | 43 | 48 | 44 | 7 | 11 | 2 |
|  | tomato sauce | 69 | 48 | 29 | 28 | 42 | 26 | 25 |
|  | no body | 28 | 42 | 86 | 71 | 48 | 96 | 80 |
|  | failed | 0 | 0 | 0 | 4 | 0 | 0 | 11 |
| tomato sauce (336) | tomato sauce (right) | 247 | 73 | 60 | 61 | 159 | 125 | 129 |
|  | alphabet soup | 71 | 18 | 3 | 3 | 33 | 15 | 15 |
|  | ketchup | 0 | 236 | 258 | 258 | 128 | 142 | 142 |
|  | cream cheese box | 0 | 0 | 2 | 2 | 0 | 3 | 3 |
|  | no body | 18 | 9 | 13 | 12 | 16 | 51 | 47 |
| cream cheese box (336) | right | 326 | 322 | 264 | 266 | 322 | 252 | 252 |
|  | another body (alphabet soup, basket, tomato sauce) | 1 | 2 | 2 | 2 | 3 | 7 | 7 |
|  | no body | 9 | 12 | 70 | 68 | 11 | 77 | 77 |

Scene 2:

| prompt | lands on | T | P | P_whole | P_strict | P2x | P2x_whole | P2x_strict |
|---|---|---|---|---|---|---|---|---|
| alphabet soup (48) | alphabet soup (right) | 7 | 33 | 20 | 30 | 35 | 25 | 32 |
|  | orange juice | 32 | 1 | 8 | 2 | 0 | 5 | 0 |
|  | milk | 6 | 0 | 1 | 0 | 0 | 0 | 0 |
|  | tomato sauce | 3 | 6 | 6 | 6 | 3 | 1 | 3 |
|  | no body | 0 | 8 | 13 | 10 | 10 | 17 | 13 |
| tomato sauce (48) | tomato sauce (right) | 12 | 15 | 14 | 16 | 18 | 18 | 20 |
|  | ketchup | 16 | 24 | 21 | 23 | 25 | 21 | 22 |
|  | orange juice | 15 | 2 | 4 | 2 | 1 | 1 | 0 |
|  | no body | 5 | 7 | 9 | 7 | 4 | 8 | 6 |
| butter (54) | butter (right) | 22 | 46 | 41 | 42 | 43 | 41 | 42 |
|  | orange juice | 18 | 0 | 0 | 0 | 0 | 2 | 2 |
|  | cream cheese box | 13 | 7 | 7 | 7 | 10 | 9 | 9 |
|  | no body | 1 | 1 | 6 | 5 | 1 | 2 | 1 |
| cream cheese box (24) | right | 24 | 22 | 24 | 24 | 24 | 24 | 24 |
|  | another body (butter) | 0 | 2 | 0 | 0 | 0 | 0 | 0 |
| ketchup (102) | right | 98 | 96 | 91 | 84 | 97 | 87 | 84 |
|  | another body (milk, orange juice, tomato sauce) | 1 | 2 | 0 | 1 | 1 | 3 | 3 |
|  | no body | 3 | 4 | 11 | 7 | 4 | 12 | 8 |
|  | failed | 0 | 0 | 0 | 10 | 0 | 0 | 7 |
| orange juice (96) | right | 93 | 94 | 90 | 90 | 94 | 89 | 89 |
|  | another body (ketchup, milk) | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
|  | no body | 1 | 2 | 6 | 6 | 2 | 7 | 7 |
| milk (60) | right | 49 | 58 | 54 | 54 | 59 | 53 | 53 |
|  | another body (cream cheese box, orange juice) | 5 | 1 | 0 | 0 | 0 | 0 | 0 |
|  | no body | 6 | 1 | 6 | 6 | 1 | 7 | 7 |

Reading:

1. **At the same resolution, pointing removes most look-alike confusions.** T to P_whole changes the grounder, not the pixels. The counts, T then P_whole:
   - scene 1 "alphabet soup" on the cream cheese box 72 to 48, and on the other can 69 to 29;
   - scene 1 "tomato sauce" on the alphabet soup 71 to 3;
   - scene 2 "alphabet soup" on the orange juice 32 to 8, and "tomato sauce" on the orange juice 15 to 4;
   - scene 2 "butter" on the orange juice 18 to 0, and on the cream cheese box 13 to 7.

   Apart from the ketchup, the pairs that grow are scene 2's "alphabet soup" on the tomato sauce (3 to 6) and two that T never makes in scene 1, with 2 estimates each (point 5). Duplicate claims fall from 0.548 and 0.632 of the states under T to 0.149 and 0.160 under P_whole.
2. **Pointing creates the semantic confusion in scene 1 (0 to 258) and enlarges it in scene 2 (16 to 21).** In scene 1, no T estimate of "tomato sauce" lands on the ketchup bottle; under P_whole, 258 of 336 do. In scene 2 the count grows from 16 to 21 of 48. In scene 1 the ketchup stands at the same place in every state: it is parked outside the working region and known exactly to the planner, as in every scene-1 run. Every agentview image therefore offers the confusion. In scene 2, pointing lands on the ketchup whether it is a working object or parked.
3. **The 2x image does not split the errors by kind.** Changing only the resolution (P_whole to P2x_whole) has these effects:
   - It removes most of scene 1's "alphabet soup" on the cream cheese box (48 to 11).
   - Scene 1's can-on-can confusions survive it. "Alphabet soup" on the tomato sauce goes from 29 to 26, and "tomato sauce" on the alphabet soup rises from 3 to 15 (18 to 33 under the top-score rule, P to P2x). "Tomato sauce" on the cream cheese box goes from 2 to 3.
   - Scene 2's "butter" on the cream cheese box survives it (7 to 9), and "butter" on the orange juice appears (0 to 2).
   - Scene 2's other pairs fall: "alphabet soup" on the orange juice 8 to 5, on the tomato sauce 6 to 1 and on the milk 1 to 0, and "tomato sauce" on the orange juice 4 to 1. These rest on 48 estimates per prompt and carry no CI.
   - Over the confusable prompts, the wrong-body estimates other than "tomato sauce" on the ketchup fall by about a third (derived: scene 1 82 to 55, scene 2 26 to 18). In scene 1 the whole fall comes from the cheese pair (48 to 11, 37 fewer): the other scene-1 pairs together rise from 34 to 44 (derived), so the net fall is 27.
   - "Tomato sauce" on the ketchup falls by about half in scene 1 (258 to 142) and not at all in scene 2 (21 to 21).
   - Duplicate claims fall from 0.149 to 0.098 of the states in scene 1 and rise from 0.160 to 0.174 in scene 2 (under P2x_strict: 0.080 and 0.146).
4. **The largest-mask rule adds a mask error.** The primary takes the largest of SAM3's three point masks, chosen to avoid the sub-part masks that the top score returns. This rule moves estimates off every body. No-body landings in scene 1 are 55 (T), 63 (P), 169 (P_whole) and 224 (P2x_whole); in scene 2 they are 16, 23, 51 and 53. The clean cream cheese box is the clearest case: 9 (T) and 12 (P) against 70 (P_whole). In the rows, these no-body estimates of the box come from much larger agentview masks than its own-body ones. Neither C-1 nor C-2 counts no-body landings, so the primary's verdicts do not see this. The top-score rule pays in geometry instead (Section 3).
5. **Where P_whole's remaining errors land.** In scene 1 there are 342 wrong-body estimates:
   - 258 are "tomato sauce" on the ketchup;
   - 4 more are pairs T never makes ("tomato sauce" on the cream cheese box 2, "cream cheese box" on the alphabet soup 2);
   - the other 80 are T's own confusions at lower counts.

   In scene 2 there are 47, all of them pairs T also makes. "Tomato sauce" on the ketchup (21) is the largest. It and "alphabet soup" on the tomato sauce (3 to 6) are the two that grew.
6. **Net effect on the count the closed loop needs** (own body, derived). In scene 1, no point condition puts more estimates on their own body than T does (0.734; best P2x 0.714, P_whole 0.493). In scene 2, every point condition does (0.706; P_whole 0.773, best P2x 0.856). On this count the best point condition in both scenes is P2x (top score, 2x), not the primary; in scene 1 it is still below T (0.714 against 0.734).

The answer to the design's "pixels or language" uses the design's own test: the share of a confusion that the 2x image removes counts as pixels, and the share that survives it counts as language. By that test, both kinds are partly pixels and partly language in scene 1 and pooled over the two scenes (the semantic confusion pooled: 279 to 163, 42% removed, derived), while scene 2's semantic confusion is entirely language (21 to 21):

- **Look-alike confusions:** about two thirds survive at 2x (55 of 82 in scene 1, 18 of 26 in scene 2). The alphabet soup on the cream cheese box is mostly pixels (48 to 11), and in scene 1 the whole fall comes from it: the other scene-1 pairs, mostly the cans confused with each other, together rise from 34 to 44. Scene 2's butter on the cream cheese box does not fall either (7 to 9).
- **The semantic confusion:** at 2x it loses about half in scene 1 (45%, against the look-alike confusions' 33%) and nothing in scene 2.
- **What resolution does not do:** most of the look-alike confusions T makes are removed by pointing at the same resolution (point 1), not by the higher resolution. Pointing is also what creates the semantic confusion in scene 1 (0 to 258) and enlarges it in scene 2 (16 to 21), as point 2 shows.
- **A third error:** the primary's mask rule adds estimates that land on no body (point 4).

## 3. Geometry and the amodal tables

The table below gives the median error / bias along the camera of the non-gross estimates, in mm, per object and condition. The pooled rows are C-2's error clause (the median over all non-gross estimates of the scene). The non-gross n of every condition is its "right" count in Section 2's confusion tables.

| scene | object | non-gross n (T / P_whole) | T | P | P_whole | P_strict | P2x | P2x_whole | P2x_strict |
|---|---|---|---|---|---|---|---|---|---|
| 1 | alphabet soup | 167 / 173 | 12.7 / 12.4 | 13.4 / 13.0 | 12.9 / 12.7 | 12.7 / 12.6 | 13.2 / 12.8 | 12.8 / 12.5 | 12.6 / 12.4 |
| 1 | tomato sauce | 247 / 60 | 13.4 / 13.2 | 12.8 / 12.3 | 12.3 / 12.2 | 12.4 / 12.3 | 14.2 / 13.7 | 13.0 / 12.7 | 13.0 / 12.8 |
| 1 | cream cheese box | 326 / 264 | 1.0 / 0.8 | 1.2 / 0.8 | 0.8 / 0.6 | 0.8 / 0.7 | 1.2 / 0.8 | 0.8 / 0.7 | 0.8 / 0.7 |
| 1 | all, pooled median (C-2) | 740 / 497 | 11.0 | 3.0 | 2.0 | 5.1 | 10.1 | 10.9 | 11.2 |
| 2 | alphabet soup | 7 / 20 | 12.4 / 12.4 | 15.6 / 14.4 | 12.7 / 12.2 | 12.1 / 11.9 | 12.9 / 12.9 | 12.7 / 12.6 | 13.0 / 12.7 |
| 2 | tomato sauce | 12 / 14 | 13.0 / 13.0 | 13.1 / 12.9 | 12.8 / 12.7 | 13.1 / 12.7 | 13.1 / 13.0 | 13.0 / 12.7 | 13.0 / 12.7 |
| 2 | butter | 22 / 41 | 1.0 / 1.0 | 1.0 / 0.7 | 0.9 / 0.8 | 0.9 / 0.8 | 1.0 / 0.8 | 0.8 / 0.6 | 0.8 / 0.6 |
| 2 | cream cheese box | 24 / 24 | 1.2 / 1.1 | 1.3 / 1.2 | 1.2 / 1.2 | 1.2 / 1.2 | 1.6 / 1.3 | 1.3 / 1.3 | 1.3 / 1.3 |
| 2 | ketchup | 98 / 91 | 6.5 / 5.6 | 9.2 / 6.3 | 6.6 / 5.6 | 8.6 / 7.6 | 8.6 / 7.1 | 6.8 / 6.2 | 8.8 / 8.1 |
| 2 | orange juice | 93 / 90 | 7.9 / 6.6 | 13.0 / 11.2 | 7.5 / 5.6 | 7.5 / 5.6 | 12.4 / 11.3 | 8.2 / 6.2 | 8.2 / 6.2 |
| 2 | milk | 49 / 54 | 11.7 / 11.3 | 14.5 / 11.0 | 9.7 / 7.2 | 9.7 / 7.2 | 15.7 / 13.6 | 10.0 / 8.1 | 10.0 / 8.1 |
| 2 | all, pooled median (C-2) | 305 / 334 | 7.1 | 10.9 | 6.6 | 7.7 | 11.4 | 7.4 | 8.2 |

The next table gives the truth k per object: the median over the non-gross estimates. The n for T and P_whole is in parentheses; the other conditions' n are in the table above.

| scene | object | T | P | P_whole | P_strict | P2x | P2x_whole | P2x_strict | P_whole minus T |
|---|---|---|---|---|---|---|---|---|---|
| 1 | alphabet soup | 0.202 (167) | 0.212 | 0.203 (173) | 0.202 | 0.206 | 0.201 | 0.200 | +0.002 |
| 1 | tomato sauce | 0.214 (247) | 0.199 | 0.196 (60) | 0.198 | 0.223 | 0.208 | 0.208 | -0.018 |
| 1 | cream cheese box | 0.012 (326) | 0.013 | 0.010 (264) | 0.010 | 0.012 | 0.010 | 0.010 | -0.002 |
| 2 | alphabet soup | 0.201 (7) | 0.234 | 0.195 (20) | 0.193 | 0.205 | 0.202 | 0.204 | -0.006 |
| 2 | tomato sauce | 0.210 (12) | 0.208 | 0.204 (14) | 0.204 | 0.211 | 0.207 | 0.207 | -0.005 |
| 2 | butter | 0.013 (22) | 0.011 | 0.011 (41) | 0.012 | 0.012 | 0.011 | 0.011 | -0.002 |
| 2 | cream cheese box | 0.016 (24) | 0.018 | 0.016 (24) | 0.016 | 0.020 | 0.017 | 0.017 | -0.001 |
| 2 | ketchup | 0.150 (98) | 0.159 | 0.154 (91) | 0.229 | 0.170 | 0.160 | 0.233 | +0.004 |
| 2 | orange juice | 0.122 (93) | 0.251 | 0.100 (90) | 0.100 | 0.254 | 0.110 | 0.110 | -0.022 |
| 2 | milk | 0.245 (49) | 0.346 | 0.123 (54) | 0.123 | 0.292 | 0.146 | 0.146 | -0.122 |

Reading:

1. **Per object, P_whole leaves the geometry where T had it, except on the cartons and on scene 1's tomato sauce.**
   - Median error: within 0.4 mm of T's on 8 of the 10 objects. It is 1.1 mm lower on scene 1's tomato sauce (60 non-gross estimates against 247) and 2.0 mm lower on the milk.
   - Bias along the camera: within 0.4 mm on 7 objects. It is about 1 mm lower on scene 1's tomato sauce and on the orange juice, and 4.2 mm lower on the milk (11.3 to 7.2 mm). The milk is the one C-2 bias clause that fails, and it fails in the direction of less bias.
2. **C-2's pooled scene-1 median moves by composition, not by geometry.** Under T the scene's non-gross set has 740 estimates: 414 cans (median errors 12.7 and 13.4 mm) and 326 cream cheese boxes (1.0 mm). Under P_whole it has 497: 233 cans and 264 boxes. The tomato sauce lost 187 non-gross estimates, most of them to the ketchup, and the box lost 62, almost all of them to no body. The median therefore crosses from a can's error to the box's (11.0 to 2.0 mm), while every scene-1 object's own median stays within 1.2 mm of T's (point 1). Scene 2's pooled median moves from 7.1 to 6.6 mm.
3. **The top-score rule pays in geometry.** P and P2x enlarge the tall objects' errors: ketchup 6.5 to 9.2 and 8.6 mm, orange juice 7.9 to 13.0 and 12.4, milk 11.7 to 14.5 and 15.7. They also raise the truth k: orange juice 0.122 to 0.251 and 0.254, milk 0.245 to 0.346 and 0.292. The top-scored point mask is a part of the object; in the rows, P's agentview masks on these objects are smaller than T's. These are the sub-part masks of the smoke test, and the largest rule avoids them (6.6, 7.5 and 9.7 mm). Neither of SAM3's mask rules is both whole and bounded: the top score cuts the tall objects into parts, and the largest sometimes takes more than the object (Section 2, point 4).
4. **Whether the learned k still applies.** Under P_whole the truth k is within 0.01 of T's on 7 of the 10 objects: the cans (0.195 to 0.204), the flat boxes (0.010 to 0.016) and the ketchup (0.154). A k learned from contact under text grounding therefore still applies to them.
   - It does not apply to the two cartons, whose truth k falls: orange juice 0.122 to 0.100, milk 0.245 to 0.123. Values learned for them under text grounding are too large under P_whole; the milk's k under text grounding is twice its truth k under P_whole.
   - Scene 1's tomato sauce moves by 0.018 (0.214 to 0.196), on the 60 estimates that stayed on their can.
   - The strict variants change the ketchup's k (0.150 to 0.229 and 0.233). Molmo finds no ketchup in one camera often enough that most strict ketchup estimates are fitted to a single camera's cloud instead of both (the rows' merge modes).

## 4. Detector and projection

**Detector A.** A scores T's estimate 1 when Molmo's 1x agentview point falls outside T's agentview mask, and 0 when it falls inside. It is scored only where Molmo gave an agentview point.

| scene | T estimates scored (agentview point at 1x) | of them on a wrong body | AUC of 'point outside T's mask' |
|---|---|---|---|
| 1 | 978 | 199 | 0.763 |
| 2 | 392 | 103 | 0.820 |

C-3 takes the weaker scene, and 0.763 is below 0.8. The score is binary, so its AUC is that of a single operating point. The point-to-mask distance, a graded score, was not computed (Section 1, item 5). The design's reference is regime P's self-signals, at 0.71 to 0.78.

**Projection of closed-loop success (a projection, not a measurement).** The projection substitutes each condition's scene-wide wrong-body rate r into the 2026-09-30 failure attribution of two closed-loop runs that used text grounding:

projected success = measured success + (failures whose target estimate was off its body / calls) x max(0, 1 - r_condition / r_T) x (success rate of the calls whose target estimate was right).

The attribution comes from `grounding_stats.attribute_calls` on the runs' logs; recomputed for this document, it reproduces the report's projection exactly.

- `o_binned_s0`: 1416 calls and 577 failures. Of the failures, 307 had the target's estimate off its body, 191 had only a neighbour's off, and 79 had every estimate right. Success on target-right calls was 0.756.
- `x_priv`: 612 calls and 206 failures (173, 22 and 11 in the same split). Success on target-right calls was 0.925.

| run | measured success (text grounding) | P | P_whole | P_strict | P2x | P2x_whole | P2x_strict |
|---|---|---|---|---|---|---|---|
| o_binned_s0 (scene 1, binned corrector learning online) | 0.593 | 0.593 | 0.593 | 0.593 | 0.593 | 0.599 | 0.607 |
| x_priv (scene 2, privileged per-object constant) | 0.663 | 0.819 | 0.814 | 0.828 | 0.831 | 0.826 | 0.833 |

Three properties of the formula decide how to read it:

1. **It does not project losses.** A condition whose wrong-body rate is not below T's projects to the measured success, not to a loss. Scene 1's P, P_whole and P_strict (0.334 to 0.344 against T's 0.211) and P2x (0.211) all show 0.593.
2. **It reads only the wrong-body rate,** so an estimate that moves from another body to no body counts as recovered. Under P_whole in scene 2 the wrong-body rate falls from 0.257 to 0.109, while the own-body share rises only from 0.706 to 0.773 (Section 2). The 0.814 for `x_priv` is therefore an upper estimate. Scene 1's 0.599 (P2x_whole) and 0.607 (P2x_strict) are upper estimates of the same kind: their wrong-body rates sit slightly below T's (0.202 and 0.192 against 0.211) while their own-body shares fall (0.575 and 0.594 against 0.734).
3. **It recovers only target failures.** Failures with only a neighbour off its body stay as they were. The ceiling, with every target failure recovered, is 0.756 and 0.925.

**Verdicts.** C-1 is pre-declared for P_whole and reported for the other conditions as exploratory. The T and condition values below are the report's `verdicts` and `verdicts_exploratory` details; the bars are computed from T's values.

| clause | T | bar | P_whole (primary) | P | P_strict | P2x | P2x_whole | P2x_strict |
|---|---|---|---|---|---|---|---|---|
| scene 1, alphabet soup: at most half of T | 0.420 | 0.210 | 0.229 fail | 0.271 fail | 0.214 fail | 0.146 pass | 0.110 pass | 0.080 pass |
| scene 1, tomato sauce: at most half of T | 0.211 | 0.106 | 0.783 fail | 0.756 fail | 0.783 fail | 0.479 fail | 0.476 fail | 0.476 fail |
| scene 1, all estimates: at most 0.10 | 0.211 | 0.100 | 0.339 fail | 0.344 fail | 0.334 fail | 0.211 fail | 0.202 fail | 0.192 fail |
| scene 2, alphabet soup: at most half of T | 0.854 | 0.427 | 0.312 pass | 0.146 pass | 0.167 pass | 0.062 pass | 0.125 pass | 0.062 pass |
| scene 2, tomato sauce: at most half of T | 0.646 | 0.323 | 0.521 fail | 0.542 fail | 0.521 fail | 0.542 fail | 0.458 fail | 0.458 fail |
| scene 2, butter: at most half of T | 0.574 | 0.287 | 0.130 pass | 0.130 pass | 0.130 pass | 0.185 pass | 0.204 pass | 0.204 pass |
| scene 2, all estimates: at most 0.10 | 0.257 | 0.100 | 0.109 fail | 0.104 fail | 0.095 pass | 0.093 pass | 0.097 pass | 0.090 pass |
| C-1 | | | **fails** | **fails** | **fails** | **fails** | **fails** | **fails** |

C-2 (P_whole against T), clause by clause:

| clause | T | P_whole | bar | result |
|---|---|---|---|---|
| scene 1, cream cheese box (clean): wrong body at most T + 0.02 | 0.003 | 0.006 | 0.023 | pass |
| scene 1: non-gross median error (pooled) within 1 mm of T | 11.0 mm | 2.0 mm | 10.0 to 12.0 mm | fail |
| scene 1, alphabet soup: bias along the camera within 2 mm of T | 12.4 mm | 12.7 mm | 10.4 to 14.4 mm | pass |
| scene 1, cream cheese box: bias along the camera within 2 mm of T | 0.8 mm | 0.6 mm | -1.2 to 2.8 mm | pass |
| scene 1, tomato sauce: bias along the camera within 2 mm of T | 13.2 mm | 12.2 mm | 11.2 to 15.2 mm | pass |
| scene 2, cream cheese box (clean): wrong body at most T + 0.02 | 0.000 | 0.000 | 0.020 | pass |
| scene 2, ketchup (clean): wrong body at most T + 0.02 | 0.010 | 0.000 | 0.030 | pass |
| scene 2, orange juice (clean): wrong body at most T + 0.02 | 0.021 | 0.000 | 0.041 | pass |
| scene 2, milk (clean): wrong body at most T + 0.02 | 0.083 | 0.000 | 0.103 | pass |
| scene 2: non-gross median error (pooled) within 1 mm of T | 7.1 mm | 6.6 mm | 6.1 to 8.1 mm | pass |
| scene 2, alphabet soup: bias along the camera within 2 mm of T | 12.4 mm | 12.2 mm | 10.4 to 14.4 mm | pass |
| scene 2, butter: bias along the camera within 2 mm of T | 1.0 mm | 0.8 mm | -1.0 to 3.0 mm | pass |
| scene 2, cream cheese box: bias along the camera within 2 mm of T | 1.1 mm | 1.2 mm | -0.9 to 3.1 mm | pass |
| scene 2, ketchup: bias along the camera within 2 mm of T | 5.6 mm | 5.6 mm | 3.6 to 7.6 mm | pass |
| scene 2, milk: bias along the camera within 2 mm of T | 11.3 mm | 7.2 mm | 9.3 to 13.3 mm | fail |
| scene 2, orange juice: bias along the camera within 2 mm of T | 6.6 mm | 5.6 mm | 4.6 to 8.6 mm | pass |
| scene 2, tomato sauce: bias along the camera within 2 mm of T | 13.0 mm | 12.7 mm | 11.0 to 15.0 mm | pass |
| C-2 | | | | **fails** |

| criterion | rule | result | verdict |
| --- | --- | --- | --- |
| C-1 identity, P_whole | wrong-body rate at most half of T's on every confusable prompt, and at most 0.10 over each scene | holds on scene 2's alphabet soup (0.312 against a bar of 0.427) and butter (0.130 against 0.287); fails on tomato sauce (0.783 against 0.106, 0.521 against 0.323), on scene 1's alphabet soup (0.229 against 0.210) and on both scenes overall (0.339, 0.109) | fails |
| C-1, exploratory (P, P_strict, P2x, P2x_whole, P2x_strict) | the same rule | tomato sauce fails in both scenes under every variant (best 0.476 and 0.458), and so does scene 1 overall (best 0.192, P2x_strict; T itself 0.211); scene 1's alphabet soup passes under the three 2x variants | fails for all five |
| C-2 no harm, P_whole | clean prompts at most T + 0.02; pooled non-gross median error within 1 mm per scene; bias within 2 mm per object | the clean prompts pass (largest rise +0.003); the pooled median fails in scene 1 (11.0 against 2.0 mm, a composition effect: Section 3) and passes in scene 2 (7.1, 6.6); the bias passes on 9 of 10 objects and fails on the milk (11.3 against 7.2 mm, less bias) | fails |
| C-3 detector (reported) | A's AUC at least 0.8 in the weaker scene | 0.763 (scene 1, n 978), 0.820 (scene 2, n 392) | fails |
| C-4 closed loop | stage 2 | not run (gate below) | - |

**Gate for stage 2.** The pre-declared gate runs the closed loop only if C-1 holds for P_whole or for one exploratory variant. It holds for none of them. The tomato-sauce clause fails in both scenes under every condition, and so does scene 1's overall clause (T's own rate there is 0.211). Stage 2 is therefore not run under the pre-declared gate. Running it anyway, as an exploratory comparison, is the user's decision, and that decision is pending. Such a run would be a deviation from the pre-declaration: its grounding would be chosen after these results, and it would be reported as exploratory, not as a test of C-4. Section 2 sets out what the remaining errors are:

- **semantic:** "tomato sauce" on the ketchup, which pointing creates in scene 1 (0 to 258) and enlarges in scene 2 (16 to 21); the 2x image removes about half of it in scene 1 (258 to 142) and none in scene 2 (21 to 21);
- **look-alike:** the confusions between similar objects. The 2x image removes about a third of them; in scene 1 all of that comes from the alphabet soup on the cream cheese box (48 to 11), while the other scene-1 pairs, the can-on-can ones among them, together rise from 34 to 44. Scene 2's butter-on-cheese confusion survives it (7 to 9);
- **mask:** no-body landings under the largest-mask rule.

In scene 1 and pooled over the scenes, neither the semantic nor the look-alike kind is purely pixels or purely language; in scene 2 the semantic confusion is language by the design's test (21 to 21).

## 5. Closed loop

Stage 2 was not run. The pre-declared gate runs the closed loop only if C-1 holds for P_whole or for one exploratory variant, and C-1 fails for all six point conditions (Section 4). Clause by clause, from the report's `verdicts` and `verdicts_exploratory`:

- **Tomato sauce, at most half of T:** fails in both scenes under every condition. Scene 1 ranges from 0.476 (P2x_whole, P2x_strict) to 0.783 (P_whole, P_strict) against a bar of 0.106; scene 2 from 0.458 (P2x_whole, P2x_strict) to 0.542 (P, P2x) against 0.323. The ketchup landings alone exceed both bars under every condition (Section 6, point 2).
- **Scene 1, all estimates, at most 0.10:** fails under every condition, from 0.192 (P2x_strict) to 0.344 (P). T's own rate is 0.211.
- **Scene 1, alphabet soup:** passes under the three 2x variants (0.146, 0.110 and 0.080 against 0.210) and fails under the three 1x ones (0.271, 0.229 and 0.214).
- **Scene 2, alphabet soup and butter:** pass under all six conditions (at most 0.312 against 0.427, and at most 0.204 against 0.287).
- **Scene 2, all estimates, at most 0.10:** passes under P_strict and the three 2x variants (0.090 to 0.097) and fails under P and P_whole (0.104 and 0.109).

The three 2x variants fail only the three clauses that every condition fails: the tomato sauce in both scenes and scene 1 overall. P_strict also fails scene 1's alphabet soup, and P and P_whole fail scene 2's overall clause as well.

The four runs the gate would have released are the pre-declared ones, with executor M-v4 and order seed 0. Each point run is compared with the text run of its scene, paired by call:

| run | scene | grounding | corrector |
| --- | --- | --- | --- |
| x_text_binned_frozen | 2 | text | `o_binned_s0`'s table, frozen |
| x_point_binned_frozen | 2 | the gated variant | `o_binned_s0`'s table, frozen |
| o_text_binned_s0 | 1 | text | binned, learning online |
| o_point_binned_s0 | 1 | the gated variant | binned, learning online |

The code for them is in place and tested:

- `pilot/scripts/run_online.py --grounding <name>` runs the loop with any of the seven groundings (`text`, `point`, `point_whole`, `point2x`, `point2x_whole`, `point_whole_strict`, `point2x_whole_strict`) and records the choice in the run's `run.json` and `executor.json`. Its harness wiring is covered by simulator tests, and a `point_whole` smoke run on one scene-2 state completed (Task 6).
- `pilot/scripts/analyze_grounding_loop.py --pairs scene2:<text run>:<point run>,scene1:<text run>:<point run> --out ../outputs/pilot/grounding_loop_report` writes `grounding_loop_report.{md,json}` through `grounding_stats.loop_report`, `loop_verdict` and `render_loop_markdown`. Per scene it reports the success difference point minus text, paired by call, overall and per object with parent-cluster CIs; beside it, the same difference paired by plan (layout, perturbation and plan) and the number of calls each run made that the other did not; both runs' failure attribution (`attribute_calls`), with the number of calls it could not match to a perception record; the identity-error rate among contacts and the no-contact rate; the truth k per object; and C-4's two clauses. Its share clause counts the failures with the target or a neighbour off its body (on a wrong body, on no body or with a failed estimate), not only those on a wrong body as the pre-declaration words it. The share clause fails closed: when none of a run's calls can be matched to a perception record, or the run has no failure, the share does not exist and the clause is False. The report gives C-4 per scene, with no combined verdict across the scenes (the pre-declared C-4 needs both). It is covered by unit tests on synthetic runs and was run on existing text-grounded runs as a smoke test.

The report's pairing by call compares only the calls that both runs made. A plan's later call exists only when its earlier call succeeded, so a post-preparation call enters the comparison only where both runs' preparations succeeded. The pairing by plan keeps those plans; C-4's CI clause still reads the pairing by call, as pre-declared.

An exploratory closed-loop run was made after these results, at the user's request, and is reported in Section 8. It deviates from the pre-declaration, since its grounding was chosen after these results, and it is reported as exploratory, not as a test of C-4. On the count the closed loop needs (estimates on their own body, Section 2, point 6), the best candidate is P2x (`--grounding point2x`): 0.856 against T's 0.706 in scene 2, and 0.714 against T's 0.734 in scene 1. Its top-score masks cost geometry on the tall objects, though. Under P2x the cartons' truth k rises (orange juice 0.122 to 0.254, milk 0.245 to 0.292), so a k learned under text grounding would be too small for them, and the tall objects' non-gross median error grows (ketchup 6.5 to 8.6 mm, orange juice 7.9 to 12.4, milk 11.7 to 15.7; Section 6, point 4).

## 6. Reading

1. **Pointing removed most of the look-alike confusions, at the same resolution and in both scenes.** The counts, T then P_whole (336 estimates per prompt in scene 1, 48 or 54 in scene 2):
   - scene 1: "alphabet soup" on the cream cheese box 72 to 48 and on the other can 69 to 29, and "tomato sauce" on the alphabet soup 71 to 3;
   - scene 2: "alphabet soup" on the orange juice carton 32 to 8 and on the milk carton 6 to 1, "tomato sauce" on the orange juice 15 to 4, and "butter" on the orange juice 18 to 0 and on the cream cheese box 13 to 7.

   The wrong-body rate of scene 1's "alphabet soup" falls from 0.420 to 0.229. In scene 2, "alphabet soup" falls from 0.854 to 0.312 and "butter" from 0.574 to 0.130, and the rate over all estimates from 0.257 to 0.109.
2. **Pointing created or enlarged one semantic confusion: "tomato sauce" on the ketchup bottle.** In scene 1 it goes from 0 to 258 of 336 estimates at 1x (P_whole) and to 142 at 2x (P2x_whole). In scene 2 it goes from 16 to 21 of 48, and stays at 21 at 2x. Scene 1's wrong-body rate over all estimates goes from 0.211 to 0.339 under P_whole; without the ketchup landings it would be 0.083 (84 of 1008, derived), because the other confusions fall (213 to 84). On its own, the ketchup confusion fails C-1 under every condition: the tomato-sauce bar allows at most 35 of 336 wrong-body estimates in scene 1 and 15 of 48 in scene 2, and the ketchup landings are at least 128 and at least 21 under every point condition (derived).
3. **In scene 1 the 2x image removes part of each kind; in scene 2 it removes part of the look-alike confusions and none of the semantic one** (P_whole to P2x_whole, Section 2, point 3).
   - Scene 1: the alphabet soup on the cream cheese box falls from 48 to 11, and the whole net fall comes from it. The other look-alike pairs together rise from 34 to 44: "alphabet soup" on the tomato sauce 29 to 26, "tomato sauce" on the alphabet soup 3 to 15, and "tomato sauce" on the cream cheese box 2 to 3. The semantic confusion falls by about half (258 to 142).
   - Scene 2: the look-alike pairs fall from 26 to 18. "Alphabet soup" on the orange juice goes from 8 to 5, on the tomato sauce from 6 to 1 and on the milk from 1 to 0, and "tomato sauce" on the orange juice from 4 to 1. The butter's pairs do not fall: on the cream cheese box 7 to 9, on the orange juice 0 to 2. The semantic confusion does not fall (21 to 21).

   By the design's test, the look-alike confusions are partly pixels in both scenes (33% and 31% removed, derived). The semantic confusion is partly pixels in scene 1 and pooled over the scenes (279 to 163, 42% removed), and entirely language in scene 2.
4. **What pointing does to geometry depends on the mask rule.** Under the largest-mask rule geometry moves little except on the cartons. Under the top-score rule the tall objects get worse. The largest-mask rule's own cost is estimates on no body.
   - **Largest mask.** Under P_whole the truth k is within 0.01 of T's on 7 of the 10 objects: three of the four cans, the three flat boxes and the ketchup. It falls on the milk (0.245 to 0.123), the orange juice (0.122 to 0.100) and scene 1's tomato sauce (0.214 to 0.196, on the 60 estimates that stayed on their can). P2x_whole's cartons are close to P_whole's (orange juice 0.110, milk 0.146). A k learned for the cartons from contact under text grounding is therefore too large under the largest-mask rule: the milk's truth k under text grounding is about twice its truth k under P_whole.
   - **Top score.** The cartons' truth k rises instead: orange juice 0.122 to 0.251 (P) and 0.254 (P2x), milk 0.245 to 0.346 and 0.292. A k learned under text grounding would therefore be too small there. The tall objects' non-gross median error also grows: ketchup 6.5 to 9.2 and 8.6 mm, orange juice 7.9 to 13.0 and 12.4, milk 11.7 to 14.5 and 15.7 (P and P2x). These are the sub-part masks of Section 3, point 3.
   - **Strict variants.** They move the ketchup's k from 0.150 to 0.229 (P_strict) and 0.233 (P2x_strict), because most strict ketchup estimates are fitted to one camera's cloud (Section 3, point 4).
   - **No-body cost.** From the top-score rule to the largest-mask rule at 1x (P to P_whole), no-body landings rise from 63 to 169 in scene 1 and from 23 to 51 in scene 2, against T's 55 and 16. Those of the clean cream cheese box in scene 1 rise from 12 to 70, against T's 9.
5. **As a detector of T's errors, Molmo's point is about as good as regime P's self-signals.** "Point outside T's mask" separates T's wrong-body estimates with an AUC of 0.763 in scene 1 and 0.820 in scene 2, against the self-signals' 0.71 to 0.78 (the design's reference), so C-3 fails on scene 1. The score is binary, a single operating point.
6. **The projection rises in scene 2 and hardly moves in scene 1.** Substituted into the 2026-09-30 attribution, the point conditions project `x_priv` (scene 2) from 0.663 to 0.81 to 0.83. This is an upper estimate, because an estimate that moves to no body counts as recovered. `o_binned_s0` (scene 1) stays at 0.593 under P, P_whole, P_strict and P2x, because the formula projects no losses and their wrong-body rates are not below T's (Section 4), and it reaches 0.599 and 0.607 under P2x_whole and P2x_strict, upper estimates of the same kind.
7. **For the capability table, a grounding choice is a per-prompt, per-scene property.**
   - **The look-alike prompts:** pointing helps in both scenes. P_whole minus T is -0.190 [-0.308, -0.076] for scene 1's "alphabet soup" (0.420 to 0.229), -0.542 [-0.792, -0.239] for scene 2's "alphabet soup" (0.854 to 0.312) and -0.444 [-0.704, -0.185] for "butter" (0.574 to 0.130).
   - **"Tomato sauce":** its semantic neighbour, the ketchup, is in view in both scenes, and the outcome differs by scene. In scene 1 its wrong-body rate rises from 0.211 to 0.783. In scene 2 it falls from 0.646 to 0.521 (-0.125 [-0.417, +0.115]), while its ketchup pair grows from 16 to 21. Why the scenes differ cannot be assigned to the objects in view (Section 7, item 12), so these data do not support a general rule about semantically related objects.
   - **Over all estimates:** the same switch lowers scene 2's wrong-body rate (0.257 to 0.109) and raises scene 1's (0.211 to 0.339).

   The table's perception-conditioned entries would therefore need a grounding entry per prompt and scene, not a global switch.
8. **For the pre-declaration: in hindsight `largest` was the wrong primary for identity, but the top-score rule is worse for geometry on the tall objects.** The largest-mask rule trades wrong-body estimates for no-body ones (point 4), and neither C-1 nor C-2 counts no-body landings. On the own-body share the closed loop needs, P_whole is the lowest of the six point conditions in both scenes (0.493 and 0.773), and P2x, the top-score rule at 2x, is the highest (0.714 and 0.856). The rule was chosen for whole-object masks, and the top-score rule does pay in geometry on the tall objects (point 4). Section 3 found that neither of SAM3's mask rules is both whole and bounded, so the choice of primary was a trade between identity and geometry. The pre-declared criteria saw only part of that trade.

## 7. Limitations and deviations

1. **No gate deviation and no invalid state.** The gate was applied as pre-declared (stage 2 not run, Section 5), and no state was invalid in either scene (Section 1). The closed-loop run of Section 8 was made afterwards, outside the gate, and is labelled exploratory there.
2. **Molmo's server flags are not ASPIRE's.** ASPIRE's `start_perception_servers.sh` sets a batched-token budget of 36864 and two images per prompt and leaves the rest at vLLM's defaults, among them a context of the model's full 36864 tokens (Molmo2-8B's `max_position_embeddings`). Here the context and the batched-token budget are 8192, at most 2 sequences run at once, a prompt carries one image and no video, and the server takes 0.85 of the card (Section 1, Servers), because ASPIRE's settings run out of memory on the shared 32 GB card. Decoding is greedy, the prompt is ASPIRE's and each request carries one image, so the answers should not depend on these sizes. They were not compared with a server on ASPIRE's flags, which does not fit on this card.
3. **The primary condition.** P_whole was pre-declared as the primary before the stage-1 runs, because the smoke test had shown sub-part masks under the top score. The C-1 and C-2 verdicts are about it, and on the own-body share it is the lowest of the six point conditions (Section 6, point 8). The gate also admitted the exploratory variants, so the choice did not decide stage 2: no variant passes C-1.
4. **The pre-declaration was committed after the two-state smoke runs** of both scenes had printed landings (Section 1, item 2). Its criteria are the design's.
5. **The scenes ran one after the other**, with one Molmo client, so that Molmo's answers are reproducible (Section 1, item 1).
6. **The box fit's jitter is reseeded per (state, object)** before every condition's fit, so conditions with identical masks give identical estimates (Section 1, item 3).
7. **The point-to-mask distance was not computed.** C-3 reads the AUC of a binary score, a single operating point (Section 1, item 5; Section 4).
8. **C-2's error clause is pooled per scene**, as pre-declared, and in scene 1 the pooled median moves by composition (11.0 to 2.0 mm, Section 3, point 2). Read per object, the error clause fails too (scene 1's tomato sauce by 1.13 mm, scene 2's milk by 1.99 mm), so C-2's verdict does not depend on the pooling.
9. **All three verdicts fail closed.** A clause with a missing value counts as failed in C-1 and C-2, and C-3 fails when a scene is missing from the report or has no AUC. C-3's rule was changed after the final review; until then it left a missing AUC out of its minimum. No clause had a missing value and both scenes have an AUC, so the measured AUCs (0.763 and 0.820) and the C-3 verdict (False) are unaffected (Section 1, item 7). `grounding_report.json` was written before the change. A rerun of the analysis reproduces its numbers and verdicts, and its C-3 entry also lists each scene's AUC.
10. **`attribute_calls` has known gaps.** It classifies a failed call by where the call's estimates landed among the bodies in the call's `pre_poses`, not by what the fingers touched. The loop report's contact-side numbers (identity among contacts) rest on the harness's intended-object flag, which ignores fixtures such as the table: a grasp whose only contact is the table counts as an identity error, not as closing on nothing. Table contacts are rare in the existing logs. In `o_binned_s0`, 3 of the 1173 grasps with a contact log touched the table, each together with the cream cheese box it was grasping, and that run's rows, logged by an earlier version of the flag, mark all three as not on the intended object. In `x_priv`, 2 of 495 touched the table. These counts come from the two runs' `calls.jsonl` and `learning.jsonl`.
11. **The 2026-09-30 analysis method was defined on the runs it describes.** The landing rule, the pairing of each estimate with the truth at estimate time and the failure attribution come from an ad-hoc analysis of the existing runs, which also produced the design's motivating numbers. They were then pre-declared and formalised as `grounding_stats.attribute_calls`. The projection adds one assumption: a target failure removed by better grounding succeeds at the rate of the calls whose target estimate was right.
12. **One layout set per scene.** Scene 1's states all come from `transfer_v2` and scene 2's from `transfer_scene2`, each with its own objects and clutter. A difference between the scenes, such as the tomato sauce's confusion with the ketchup or the effect of the 2x image, therefore cannot be assigned to the objects in view or to the layouts. Scene 2 has 24 parents, and its per-prompt CIs are wide (the alphabet soup's paired difference is -0.542 [-0.792, -0.239]).
13. **Molmo is not bit-reproducible under concurrent clients.** With two clients, vLLM batches their requests together, and the points for identical images shift by 1 to 3 thousandths of the image (Section 1, item 1). Stage 1 used one client. Closed-loop runs that share the server, as the design's parallel stage-2 pairs would, are therefore not bit-reproducible.
14. **The frames are MuJoCo renders** of LIBERO's textured meshes, at 800 x 512 and, for Molmo's 2x image, 1600 x 1024. Real images are out of the design's scope (its Section 7).

## 8. Addendum: exploratory closed loop in scene 2 (2026-10-01)

**Status.** Outside the pre-declaration. The gate had failed (Section 5) and the user asked for the run anyway. The grounding was chosen after stage 1: `point2x` (P2x in Sections 2 to 6: Molmo on the 1600 x 1024 render, SAM3's top-scored point mask, text fallback), the condition with the highest own-body share in scene 2 (0.856 against T's 0.706, Section 2) and a known geometry cost on the tall objects (Section 6, point 4). C-4 is computed and reported below because the pre-declaration defines it, but this run is not a test of it: a pass would not have been a confirmation. It fails. Numbers come from `outputs/pilot/grounding_loop_report.{md,json}` (`scripts/analyze_grounding_loop.py`), `outputs/pilot/x_point2x_binned_frozen/compare_text.json` (`scripts/compare_runs.py`), `outputs/pilot/grounding_loop_objects.{md,json}` (`scripts/grounding_loop_objects.py`, written for this addendum, not under the pinned hashes of Section 1 and without unit tests) and the two runs' logs.

**Runs.** `pilot/run.sh python scripts/run_online.py --layouts-from ../outputs/pilot/transfer_scene2 --scene scene2 --condition binned --init-state ../outputs/pilot/o_binned_s0/corrector_state.json --frozen --order-seed 0` with `--grounding text` (`outputs/pilot/x_text_binned_frozen`) and with `--grounding point2x` (`outputs/pilot/x_point2x_binned_frozen`). Both: the 144 states of `transfer_scene2` in the same order, three plans per state (432 plans: direct, prepare neighbour 1, prepare neighbour 2), executor M-v4, scene 1's binned table frozen. Sub-project B's `x_binned_frozen` is the same text configuration under executor M-v3, so the text arm was run again rather than reused. The two runs ran side by side (09:45 to 10:27 and to 10:51); only the point run talks to Molmo, so its answers are reproducible (Section 7, item 13), and both share the SAM3 server, as regime O's parallel runs did.

| run | states | plans | calls | wall | per state | Molmo requests | mean Molmo latency |
| --- | --- | --- | --- | --- | --- | --- | --- |
| x_text_binned_frozen | 144 | 432 | 600 | 2510 s | 17.4 s | 0 | - |
| x_point2x_binned_frozen | 144 | 432 | 630 | 3915 s | 27.2 s | 2052 | 1.24 s (2x image) |

The point run makes more calls because more preparations succeed, so more second calls exist. Its text fallback (Molmo gave no point in that camera) was used for 185 of 502 camera-estimates of the ketchup, 70 of 234 of the alphabet soup, 41 of 204 of the tomato sauce, 5 of 268 of the butter, and never for the cartons or the cheese box.

**The frozen table** (`o_binned_s0/corrector_state.json`, learned in scene 1 under the text prompt): medium|low 0.228 (530 observations), flat|low 0.013 (256), medium|mid 0.281 (13), tall|mid 0.449 (1). The three tall objects fall into bins without observations and get k = 0 in both runs (median `k_used` 0.000 for ketchup, orange juice and milk), as in sub-project B; the cans get 0.228 and the flat boxes 0.013 in both. The two arms therefore differ only in the grounding, and the tall objects' estimates are the raw ones in both.

**Success.** Paired point minus text, parent-cluster bootstrap CIs:

| pairing | n | text | point2x | difference | CI |
| --- | --- | --- | --- | --- | --- |
| by call (calls both runs made; unpaired: text 20, point 50) | 580 | 0.652 | 0.712 | +0.060 | [-0.010, 0.132] |
| by plan (layout, perturbation, plan) | 432 | 0.509 | 0.595 | +0.086 | [-0.019, 0.193] |
| by plan: direct | 144 | | | 0.000 | [-0.139, 0.132] |
| by plan: prepare neighbour 1 | 144 | | | +0.090 | [-0.063, 0.236] |
| by plan: prepare neighbour 2 | 144 | | | +0.167 | [0.010, 0.313] |

By clearance band (plans): blocked +0.148 [-0.037, 0.352], near +0.093 [-0.072, 0.275], tight +0.087 [-0.096, 0.324], free +0.033 [-0.117, 0.172]. Simulated time per plan rises from 15.8 to 19.0 s, because more plans run to the end, so the decision objective's difference falls with the time weight (+0.086 at 0, +0.054 at 0.01, -0.072 at 0.05 per second).

Per grasped object, paired by call:

| object | n | point2x minus text | CI |
| --- | --- | --- | --- |
| alphabet soup | 48 | +0.479 | [0.312, 0.688] |
| butter | 99 | +0.404 | [0.176, 0.621] |
| cream cheese box | 24 | +0.042 | [0.000, 0.125] |
| tomato sauce | 48 | +0.083 | [-0.115, 0.333] |
| ketchup | 141 | -0.035 | [-0.092, 0.022] |
| milk | 92 | -0.033 | [-0.256, 0.178] |
| orange juice | 128 | -0.195 | [-0.335, -0.051] |

**C-4 (reported, not tested):** the call-paired CI is not above 0, and the share of failures with the target or a neighbour off its body falls from 0.920 to 0.634, not to half. `holds` is False.

**Where the target's estimate landed and what followed** (landing rule of Section 1; "success given own body" is the success rate of the calls whose target estimate was on its body):

| target | run | calls | success | own body | wrong body (which) | no body | success given own body | failure stages |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| alphabet soup | text | 48 | 0.146 | 7 | 41 (orange juice 32, milk 6, tomato sauce 3) | 0 | 1.000 | grasp_plan 38, lift 3 |
| alphabet soup | point2x | 48 | 0.625 | 35 | 4 (tomato sauce 3, milk 1) | 9 | 0.857 | grasp_exec 8, lift 7, grasp_plan 3 |
| tomato sauce | text | 48 | 0.250 | 12 | 35 (ketchup 20, orange juice 15) | 1 | 1.000 | grasp_plan 36 |
| tomato sauce | point2x | 48 | 0.333 | 19 | 26 (ketchup 25, orange juice 1) | 3 | 0.842 | grasp_plan 30, grasp_exec 1, transport_exec 1 |
| butter | text | 109 | 0.266 | 35 | 72 (cream cheese 44, orange juice 28) | 2 | 0.829 | lift 45, grasp_plan 32, grasp_exec 3 |
| butter | point2x | 108 | 0.722 | 89 | 18 (cream cheese 18) | 1 | 0.876 | grasp_plan 15, lift 14, grasp_exec 1 |
| cream cheese box | text | 24 | 0.958 | 24 | 0 | 0 | 0.958 | grasp_plan 1 |
| cream cheese box | point2x | 24 | 1.000 | 24 | 0 | 0 | 1.000 | - |
| ketchup | text | 145 | 0.945 | 140 | 0 | 5 | 0.979 | lift 4, grasp_plan 2, grasp_exec 2 |
| ketchup | point2x | 152 | 0.914 | 147 | 0 | 5 | 0.946 | lift 5, grasp_exec 5, grasp_plan 3 |
| orange juice | text | 130 | 0.877 | 127 | 2 (ketchup 1, milk 1) | 1 | 0.898 | lift 4, transport_plan 4, grasp_plan 2, grasp_exec 2, transport_exec 2, return 2 |
| orange juice | point2x | 135 | 0.689 | 132 | 0 | 3 | 0.705 | lift 28, grasp_exec 5, transport_plan 5, grasp_plan 3, release 1 |
| milk | text | 96 | 0.688 | 85 | 5 (orange juice 4, cream cheese 1) | 6 | 0.776 | lift 11, transport_plan 7, grasp_exec 5, release 3, grasp_plan 2, transport_exec 2 |
| milk | point2x | 115 | 0.652 | 115 | 0 | 0 | 0.652 | lift 25, transport_plan 5, transport_exec 4, grasp_plan 3, release 2, grasp_exec 1 |

The alphabet soup's 9 no-body landings under point2x are masks spanning two objects (point-prompt masks of 2900 to 13000 points with a 17 to 28 cm extent, centred between the can and a neighbour), 7 of them from the same two parents (butter 021, orange juice 006).

**Failure attribution** (`attribute_calls`, as in Section 4): text 212 failures, target off its body 170, target right and a neighbour off 25, all estimates right 17; point2x 175 failures, 69, 42 and 64. Success when the target estimate is on its body falls from 0.902 to 0.811. By stage, the text run fails in `grasp_plan` 113 times and in `lift` 67; the point run 57 and 79. The point run's 106 failures with the target on its body are mostly lifts (61: 37 with every estimate right, 24 with a neighbour off), and those lifts are the cartons: orange juice 28 (text 4), milk 25 (text 11). The "neighbour off" category counts a coincident neighbour error in a lift failure, so its 42 are not 42 phantom obstacles.

**Geometry of the own-body estimates** (all roles; error after the table's correction, raw error, truth k and the mask's pixels in both cameras, medians):

| object | run | estimates | own body | gross | error mm | raw error mm | k used | truth k | mask px |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| alphabet soup | text | 98 | 16 | 82 | 2.4 | 12.3 | 0.228 | 0.197 | 7504 |
| alphabet soup | point2x | 117 | 81 | 36 | 3.7 | 12.7 | 0.228 | 0.202 | 10604 |
| tomato sauce | text | 97 | 28 | 69 | 2.4 | 12.4 | 0.228 | 0.199 | 11380 |
| tomato sauce | point2x | 102 | 35 | 67 | 2.3 | 12.8 | 0.228 | 0.201 | 9990 |
| butter | text | 126 | 45 | 81 | 1.0 | 1.1 | 0.013 | 0.013 | 4753 |
| butter | point2x | 134 | 115 | 19 | 0.7 | 1.0 | 0.013 | 0.012 | 4477 |
| cream cheese box | text | 68 | 68 | 0 | 0.7 | 1.3 | 0.013 | 0.019 | 5592 |
| cream cheese box | point2x | 67 | 67 | 0 | 1.1 | 1.6 | 0.013 | 0.019 | 4160 |
| ketchup | text | 221 | 216 | 5 | 7.6 | 7.6 | 0.000 | 0.180 | 10670 |
| ketchup | point2x | 251 | 243 | 8 | 10.3 | 9.9 | 0.000 | 0.220 | 7775 |
| orange juice | text | 203 | 199 | 4 | 8.6 | 8.3 | 0.000 | 0.125 | 14299 |
| orange juice | point2x | 213 | 205 | 8 | 13.1 | 12.9 | 0.000 | 0.244 | 7985 |
| milk | text | 123 | 109 | 14 | 11.5 | 11.5 | 0.000 | 0.231 | 12244 |
| milk | point2x | 142 | 142 | 0 | 14.4 | 15.8 | 0.000 | 0.306 | 4812 |

This is stage 1's prediction for P2x (Section 6, point 4: ketchup 8.6, orange juice 12.4, milk 15.7 mm; carton k 0.25 to 0.29) realised with the robot in the loop: the top-scored point mask of a carton is half to a third of the text mask (a face, not the carton), its visible-surface bias grows, and no correction is applied to it in either arm. The contact log says the same from the robot's side (`learning.jsonl`, grasps on the intended object, median absolute residual along the closing axis, measured from the fingers / from truth, and the share held after the lift): orange juice 7.9 / 4.7 mm and 0.960 under text, 9.8 / 7.2 mm and 0.779 under point2x; milk 10.0 / 9.6 mm and 0.876, then 12.3 / 9.5 mm and 0.777; ketchup 6.4 / 6.6 mm and 0.971, then 8.5 / 7.7 mm and 0.966. The milk's true planar residual does not move while its lifts fail more often, so its extra lift failures are not explained by the planar offset alone; the yaw and extent of its point masks were not analysed.

**Identity among contacts** (`learning.jsonl`, grasps with a contact log): contacts off the intended object fall from 0.120 to 0.035 of all grasps; butter 47 of 77 (0.61) to 15 of 93 (0.16), alphabet soup 3 of 10 to 6 of 45, milk 5 of 94 to 0 of 112; the orange juice and the ketchup were below 0.03 in both runs.

**Reading.**

1. **Stage 1 predicted the three components, and the loop shows all three.** Pointing removes the look-alike confusions and the loop converts them into successes: the alphabet soup's estimate is on its body in 35 of 48 calls instead of 7, the butter's in 89 of 108 instead of 35, and their paired success rises by 0.48 and 0.40. The semantic error stays and grows: the tomato sauce lands on the ketchup in 25 of 48 calls instead of 20, and its success moves by 0.08 with a CI that spans zero. The top-scored mask's geometry cost appears as lift failures of the cartons: the orange juice loses 0.195 with a CI below zero, the milk 0.033, the ketchup 0.035. Net: +0.060 by call and +0.086 by plan, both CIs crossing zero, in a scene whose targets are the four held-out objects and whose cans and butter appear mainly as neighbours.
2. **The projection of Section 4 is an upper estimate, as stated.** Applied to this text arm (success 0.647, target-wrong failures 170 of 600, success with the target right 0.902, wrong-body rate 0.257 to 0.093 from Section 2), it gives 0.810; the point run's success over all its calls is 0.722. The gap is the geometry cost (success with the target right falls to 0.811) and the semantic error that pointing does not remove.
3. **The correction the loop would need is the one stage 1 measured.** Under point2x the cartons' truth k is 0.24 to 0.31 against 0.13 to 0.23 under text (Section 3), and neither arm corrects them here. A corrector learned under one grounding is mis-calibrated under the other (sub-project B's finding that k follows the mask, not the shape), so switching the grounding also means relearning or re-binning the table, and the top-scored mask rule leaves the cartons' geometry worse than the text mask does. The two mask rules of Section 6, point 8, remain the trade: whole masks with no-body landings, or top-scored masks with half-object geometry.
4. **What this run does not show.** It is one scene, 24 parents and one grounding chosen after the fact. It does not test C-4, does not measure scene 1 (where stage 1 found the own-body shares nearly equal, 0.714 against 0.734), and does not separate the 2x image from the mask rule in the loop.

**Deviations and limitations of the addendum.** (1) Exploratory: grounding chosen after stage 1, run after the gate had failed, one scene. (2) The two runs shared the SAM3 server while running side by side; stage 1's reproducibility check covered Molmo only. (3) `attribute_calls`' neighbour category counts coincident neighbour errors, as noted above. (4) `scripts/grounding_loop_objects.py` is new analysis code without unit tests; its landing rule is `grounding_stats._landing_of`, and its own-body test for the geometry table is the estimate's planar error against its own object below 30 mm, which is the same rule. (5) The text arm is not sub-project B's `x_binned_frozen` (executor M-v3); B's numbers are not a control for these runs.
