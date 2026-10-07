# Amodal corrector, cross-object validation: results

Executed 2026-09-30 as predeclared in [capability-amodal-transfer-predeclaration.md](capability-amodal-transfer-predeclaration.md). Design: [2026-09-28-amodal-cross-object-design.md](superpowers/specs/2026-09-28-amodal-cross-object-design.md). Sub-project A ([capability-amodal-results.md](capability-amodal-results.md)) learned the coefficients of `c_corr = c_raw - k(key) * D * d` from contact on the cheese box and the two cans in LIBERO's living-room scene 1. Here those tables are applied, unchanged, in living-room scene 2 to four objects never grasped: the ketchup bottle, the orange juice and milk cartons (all in the `tall` hd bin, never populated in training) and the butter (`flat` bin, populated by the cheese), zero-shot and then with learning continued. Code: `pilot/cap_pilot/scenecfg.py` (scene configuration), `layouts.py` (parking, target-centred sampling, measured specs), `transfer_stats.py`, `scripts/gen_layouts_scene2.py`, `scripts/measure_specs.py`, `scripts/run_online.py --scene scene2 --init-state ... [--frozen]`, `scripts/analyze_transfer.py`. Report: `outputs/pilot/amodal_transfer_report.{md,json}`.

## 1. What was run

Scene 2 (`libero_90` task 51): the same table, robot, cameras and basket as scene 1, seven grocery objects. Dimensions measured from the model (`cap_pilot/specs_scene2.json`; footprint x height, mm): cans 63 x 62 x 76, cheese 81 x 43 x 18, ketchup 56 x 37 x 146, orange juice and milk 53 x 52 x 131 (the same carton geometry, different textures), butter 76 x 40 x 17. 144 states: 4 held-out targets x 6 parents (bands 1/2/2/1) x variants A/B x 3 perturbations, two neighbours drawn from the other six objects, the remaining four parked outside the workspace and known exactly to the planner (as scene 1's ketchup was); three plans per state, 432 plan evaluations per run; one sequential process per run, order seed 0, SAM3 in the loop, the slowed closing.

Two executor changes were needed for the new shapes and apply to every run here (executor M-v3): the hand must clear a tall object's top, so tall objects are gripped in their top 25 mm; the milk carton's gabled top makes that grip 13 mm off-centre and the carton leaned on the open pad after release without dropping, so the release stage now steps the hand 1 cm along the closing axis away from a pad that still reports contact after opening (the tactile signal, no object knowledge) and, if the object is still not in the destination, performs the return stage's ascent before the check. The learner's width gate compares the final gap with whichever of the whole-cloud width and the width at the grasp height is closer (the bottle is gripped at its neck; a can's cloud at the grasp height is only its front arc). This is a deviation from the pre-declaration, which specified the band width alone: the band-only gate rejected every can observation in the harness test (at the grasp height a can shows only its front arc, half the diameter), so the rule was changed and ledgered before the first run. It is strictly looser than sub-project A's whole-cloud gate: an observation passes when the gap is within 20 mm of either width. In `x_param_online` three ketchup observations passed with gaps of 8-24 mm against a 23-26 mm neck width (k_obs 0.64-0.99, clipped) that the whole-cloud gate would have refused; `x_binned_online` admitted none. The runs logged only the chosen width; the code now logs both (`w_all_u`, `w_band_u`).

| run | corrector | updates | wall |
| --- | --- | --- | --- |
| x_none | none (k = 0) | - | 46 min |
| x_priv | per-object constant bias measured from `x_none` (median raw error vector over intended-object, non-gross estimates) | - | 57 min |
| x_binned_frozen | `o_binned_s0` table (cans 0.228, cheese 0.013, no `tall` entry) | frozen | 48 min |
| x_global_frozen | `o_global_s0` constant 0.206 | frozen | 49 min |
| x_param_frozen | `o_param_s0` line `k = -0.055 + 0.212 hd` | frozen | 53 min |
| x_binned_online, x_param_online | the same tables | learning continues | 57 min, 56 min |

## 2. The new shapes as the estimator sees them (`x_none`)

Truth k per held-out object (median over non-gross estimates of `(c_raw - c_true) . d / D`, with the object's median hd):

| object | hd | truth k | raw error median (intended grasps) | privileged constant (mm, x / y) | gross-estimate rate | identity errors among contacts |
| --- | --- | --- | --- | --- | --- | --- |
| ketchup | 3.76 | 0.173 | 7.0 mm | +6.2 / +1.8 | 3.3% | 2.2% |
| orange juice | 2.45 | 0.118 | 7.9 mm | +6.0 / +1.4 | 2.0% | 2.3% |
| milk | 2.81 | 0.248 | 11.6 mm | +10.9 / -1.4 | 13.4% | 4.7% |
| butter | 0.25 | 0.013 | 1.0 mm | +0.7 / +0.6 | 65.8% | 66.7% |
| (cans, as neighbours) | 1.3 | 0.20 (scene 1) | - | +12.7 / -0.7 and +12.6 / -1.0 | 86% / 77% | - |

Two things the design did not anticipate. First, the bias fraction of the tall objects is not larger than the cans': 0.12-0.25 against 0.20, and the ketchup, the tallest, sits at 0.17 with a raw error of 7 mm. The parametric line fitted in scene 1 extrapolates to 0.46-0.74 at these hd values, 2.2 to 4.3 times the truth. The reading this suggests, that k does not grow with height-over-depth but sits near 0.2 for upright objects and near zero for flat ones, is a post-hoc hypothesis from four upright objects (two of them the same carton) with nothing measured between hd 0.3 and 1.3. Second, the two cartons have the same geometry and different k (0.118 against 0.248): the mask, not the shape, decides how much of the top and the front SAM3 returns, so the shape bin explains the flat / upright distinction and no more.

The contact signal transfers: the contact-derived centre is within 1.06 mm (ketchup, n 133), 1.9 mm (orange juice, 125; 1.64 mm on clean closings), 1.25 mm (milk, 82) and 0.99 mm (butter, 22) of the true centre at the ramp, median absolute error, comparable to the cans in scene 1.

Identity errors are the butter's problem, not geometry: asked for "butter", SAM3 returns the cream cheese box in two thirds of the estimates, and 40 of the 68 executed butter grasps closed on the cheese (21 on the butter, 4 on a can, 2 on nothing); the butter's grasp success is 0.22-0.27 in every run for that reason, floor and ceiling alike. The cans, neighbours here among seven objects, are gross in 77-86% of their estimates (27-50% in scene 1). The tall objects are distinct enough: 2-5% identity errors. Bias 2 remains deferred; every residual below is measured on grasps that closed on the intended object.

## 3. Zero-shot: the frozen tables on the new objects

Corrected error of the estimate (median over grasps that closed on the intended object) and per-object grasp success, with the paired success difference against `x_none` by call:

| object | run | n | corrected median | p90 | within margin | success (n calls) | success minus none [CI] |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ketchup (raw 7.0 mm, truth k 0.173) | x_priv | 141 | 5.8 mm | 10.0 | 0.48 | 0.921 (151) | 0.000 [-0.020, +0.019] |
| | x_binned_frozen (no `tall, low` entry, k = 0) | 139 | 6.9 mm | 13.6 | 0.34 | 0.944 (144) | +0.014 [-0.013, +0.046] |
| | x_global_frozen (k = 0.206) | 147 | 4.9 mm | 13.5 | 0.56 | 0.954 (152) | +0.022 [-0.014, +0.054] |
| | x_param_frozen (k = 0.741) | 128 | 22.8 mm | 28.9 | 0.00 | 0.775 (142) | -0.152 [-0.303, -0.026] |
| orange juice (raw 7.9 mm, truth k 0.118) | x_priv | 127 | 4.7 mm | 6.7 | 0.87 | 0.900 (130) | +0.015 [-0.036, +0.061] |
| | x_binned_frozen | 124 | 8.0 mm | 12.4 | 0.33 | 0.868 (129) | -0.016 [-0.074, +0.040] |
| | x_global_frozen | 125 | 6.3 mm | 11.5 | 0.55 | 0.915 (130) | +0.031 [-0.038, +0.092] |
| | x_param_frozen (k = 0.464) | 113 | 18.9 mm | 24.0 | 0.00 | 0.554 (121) | -0.322 [-0.494, -0.167] |
| milk (raw 11.6 mm, truth k 0.248) | x_priv | 87 | 7.2 mm | 12.9 | 0.46 | 0.798 (99) | +0.130 [0.000, +0.308] |
| | x_binned_frozen | 92 | 11.4 mm | 19.6 | 0.27 | 0.667 (99) | -0.011 [-0.077, +0.053] |
| | x_global_frozen | 92 | 7.7 mm | 13.1 | 0.45 | 0.832 (101) | +0.176 [+0.038, +0.360] |
| | x_param_frozen (k = 0.540) | 74 | 16.0 mm | 26.0 | 0.00 | 0.701 (87) | +0.091 [-0.132, +0.396] |
| butter (raw 1.0 mm, truth k 0.013) | x_priv | 29 | 0.4 mm | 1.3 | 1.00 | 0.259 (112) | +0.060 [+0.019, +0.124] |
| | x_binned_frozen (flat entry 0.013) | 29 | 1.0 mm | 1.5 | 1.00 | 0.269 (108) | +0.061 [+0.010, +0.136] |
| | x_global_frozen | 29 | 14.2 mm | 14.6 | 0.07 | 0.264 (110) | +0.051 [+0.010, +0.114] |
| | x_param_frozen (k = 0.0) | 27 | 0.8 mm | 1.2 | 1.00 | 0.267 (101) | +0.067 [+0.011, +0.144] |

Paired corrected-error differences on the same calls (the raw estimates of a call differ by 0.7-1.3 mm median between runs; mm, positive = the first is worse): param minus binned +14.6 [+11.5, +18.7] (ketchup), +11.1 [+8.3, +13.8] (orange juice), +6.2 [-1.4, +12.8] (milk), 0.0 (butter); global minus binned -1.9 [-3.9, +0.8], -1.7 [-4.6, +1.1], -2.7 [-6.9, +2.1], +12.3 [+10.7, +13.4] (butter); param minus global +15.5 [+14.2, +17.4], +13.0 [+12.1, +13.9], +8.4 [+5.0, +10.9], -12.3 [-13.3, -10.8].

Reading, structure by structure:

- **Binned, frozen.** The `(tall, low)` bin is empty (the table holds one `(tall, mid)` observation, k 0.449, from a wrist-view fallback in scene 1, applied to 6 butter estimates that fell in that bin), so the three tall objects are left uncorrected (6.9 / 8.0 / 11.4 mm against raw 7.0 / 7.9 / 11.6) and the butter gets the cheese's 0.013 (1.0 mm). No harm, no zero-shot benefit: the design's prediction for a bin never populated.
- **Global constant, frozen.** 0.206 is close to every upright object's truth k (0.12-0.25): the best frozen structure on all three tall objects (4.9 / 6.3 / 7.7 mm; on the ketchup below the privileged constant's 5.8, whose xy vector is a coarser model than a correction along the camera direction), with the only significant success change of the zero-shot runs on the milk (0.832 against 0.663, +0.18 [+0.04, +0.36]); on the butter the 14 mm harm the flat object's tolerance absorbs (success unchanged). One number for "upright" would have been a better prior than nothing.
- **Parametric line, frozen.** The scene-1 line extrapolates to 0.46-0.74 and over-corrects the tall objects by 12-16 mm, pushing them out of their capture regions: success falls by 0.15 on the ketchup and 0.32 on the orange juice. The only zero-shot structure that does damage.

The butter's success rises by +0.05 to +0.07 under every corrector, including those that do not touch its estimate: the corrected neighbours (cans, cheese) remove phantom obstacles from its grasp plans (32 of 100 butter calls fail in `grasp_plan` under `x_none`).

## 4. Few-shot: learning continued on the new objects

`x_binned_online` fills the `(tall, low)` bin from the tall objects' own contacts: 334 used observations (ketchup 0.184, orange juice 0.127, milk 0.260 as per-object medians), the fifth arriving in the third state of the order. The bin's median does not settle quickly: 0.089 (1st), 0.127 (5th), 0.084 (10th), 0.121 (20th), 0.126 (50th), 0.136 (100th), 0.171 (334th), a blend of three objects whose true values differ by a factor of two. Because the bin is shared, nearly every grasp of a tall object happens after 21 or more observations (142 of 145 ketchup grasps, 115 of 125 juice, 94 of 96 milk), so the few-shot curve has one to seven grasps per early bucket and says little about the first observations.

The few-shot window below is every call on the object (planning failures included) from the state after the one in which the bin received its fifth used observation, with success paired against `x_none` and `x_priv` on the same calls:

| object | run | window | calls | corrected median (intended) | success | none / priv on the same calls | success minus none [CI] |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ketchup | x_binned_online | from state 3 | 149 | 5.9 mm (143) | 0.953 | 0.934 / 0.934 | +0.022 [-0.015, +0.062] |
| orange juice | x_binned_online | from state 3 | 127 | 5.0 mm (122) | 0.913 | 0.882 / 0.906 | +0.031 [-0.022, +0.085] |
| milk | x_binned_online | from state 3 | 100 | 7.3 mm (91) | 0.740 | 0.663 / 0.787 | +0.067 [-0.054, +0.208] |
| butter | x_binned_online | from state 20 | 93 | 0.6 mm (24) | 0.258 | 0.226 / 0.286 | +0.060 [+0.011, +0.136] |
| ketchup | x_param_online | from state 4 | 146 | 7.0 mm (136) | 0.932 | 0.932 / 0.931 | 0.000 [-0.021, +0.020] |
| orange juice | x_param_online | from state 4 | 125 | 7.6 mm (120) | 0.856 | 0.880 / 0.904 | -0.024 [-0.073, +0.033] |
| milk | x_param_online | from state 4 | 98 | 7.8 mm (87) | 0.745 | 0.663 / 0.787 | +0.079 [-0.054, +0.275] |
| butter | x_param_online | from state 20 | 93 | 5.0 mm (21) | 0.226 | 0.226 / 0.286 | +0.024 [0.000, +0.067] |

With its new bin filled, the binned table's residual on the tall objects matches the privileged per-object constant's (5.9 / 5.0 / 7.3 mm against 5.8 / 4.7 / 7.2 in Section 3) and its success is within the noise of the ceiling's (paired differences against none +0.02 to +0.07, CIs including zero). The line refits to `k = 0.074 + 0.052 hd` (1205 observations): flatter, but a line cannot hold "flat is 0.01, everything upright is 0.12-0.25": it now over-corrects the butter (5.0 mm, from 1.0) and under-corrects the cans (0.14 against 0.20) while leaving the tall objects at 7-8 mm.

## 5. Structure

What the four objects say about the structure `c_corr = c_raw - k(key) D d`:

- The **flat / upright distinction** is sharp in these data: 0.013 and 0.019 for the two flat boxes (butter, cheese in scene 2), 0.12-0.25 for everything upright from hd 1.3 (cans) to 3.8 (ketchup). Within "upright", k did not grow with hd here; the parametric line, the hypothesis the design carried for extrapolation, is refuted on these objects (B-2, B-4), and its refit on scene-2 data shows why: no line passes through a step. Whether k is a step in general is a hypothesis (four upright objects, two of them one geometry, nothing between hd 0.3 and 1.3).
- Within "upright", the **residual spread (0.12-0.25) is not a shape property**: the two cartons share their geometry and differ by a factor of two because SAM3 returns different portions of them. No key computed from the cloud's shape separates them; the per-bin median lands between (0.171), and the measured residuals after filling (5.9 / 5.0 / 7.3 mm) are those of the per-object constants (5.8 / 4.7 / 7.2), so the blend cost nothing measurable here.
- A **global constant** for upright objects is a good zero-shot prior (the best frozen structure on all three tall objects) and wrong by 14 mm on flat ones; the binned table is safe everywhere and pays for its safety with no zero-shot gain on an unseen bin; filled from a handful of contacts it reaches the ceiling. The structure that follows from the data is two-level: "flat -> 0, upright -> about 0.2 as a prior, refined per bin by contact".

## 6. Verdicts

| criterion | rule | result | verdict |
| --- | --- | --- | --- |
| B-1 flat, seen bin | butter <= 3 mm under binned and param, >= 8 mm under global | 1.0 / 0.8 mm; 14.2 mm | holds |
| B-2 unseen bin, zero-shot | binned leaves raw (within 2 mm: 6.9/7.0, 8.0/7.9, 11.4/11.6: yes); param <= 50% of raw and gain >= 0.7 on two of three | param 22.8 / 18.9 / 16.0 mm, 3.3 / 2.4 / 1.4 times the raw error; success -0.15 and -0.32 | fails: the extrapolation is wrong, not the bin |
| B-3 few-shot | after the 5th observation: <= 5 mm and gain >= 0.9 on each tall object, both online runs | binned: 5.9 / 5.0 / 7.3 mm, gains undefined (ketchup: none = priv) / 1.33 / 0.62; param: 7.0 / 7.6 / 7.8 | fails as declared; the 5 mm bar sits below the privileged constant itself on two objects (post hoc) |
| B-4 structure | global harms the flat object (yes) and param < global < binned on the tall objects with CIs | order is global < binned < param; param minus binned +14.6, +11.1, +6.2 mm | fails: the predicted ordering had the line first |
| B-5 signal (reported) | - | contact centre within 1.0-1.9 mm on every new shape; identity errors 2-5% on the tall objects, 67% on the butter; width-gate rejections in the online runs: milk 13-23% of its contacts, orange juice 6-11%, ketchup 1-3% | reported |

## 7. Reading

1. **What transfers is the mechanism, not the numbers.** The contact signal is as accurate on a bottle and two cartons as on the cans (1-2 mm), the gates work at the neck of the bottle, and a bin never seen fills from its own contacts: its fifth observation arrives in the third state, its coefficient wanders between 0.08 and 0.14 over the first hundred and ends at 0.17, and the grasps made with it reach the residual the privileged per-object constant achieves. The coefficients learned on cans do not predict the tall objects: the hypothesis "k grows with height over depth" was wrong, and the frozen line is the one structure that harms (success -0.15 to -0.32).
2. **A step, not a slope, fits these objects** (a hypothesis on four upright objects, not a law). Flat objects need no correction; upright ones need about 0.2 D toward the camera with a spread the shape cannot explain. The global constant is therefore a good prior for upright objects and a bad one for flat ones; the shape bins are what keeps the flat object safe; contact fills in the rest.
3. **Where success moves and where it does not.** All three tall objects' raw errors exceed the pre-declared margins (7.0 > 5.7, 7.9 > 6.5, 11.6 > 6.5 mm), yet the ketchup and the juice succeed at 0.87-0.95 uncorrected and only the milk's success moves with correction (+0.13 [0.000, +0.31] under the privileged constant, +0.18 [+0.04, +0.36] under the global one); the capture region of a top grasp on these objects was not measured, so the margins are geometry, not observation. The butter's 0.22-0.27 is an identity problem (two thirds of its estimates are the cheese box), and its success rises by +0.05 to +0.07 under every corrector because the corrected neighbours stop being phantom obstacles. As in scene 1, the residual is the instrument that sees the structure; success sees only the objects whose error is well past their margin.
4. **For the framework.** A capability-table entry for perception bias, written once as `c_corr = c_raw - k D d` with k keyed by a shape bin, carried its values across scenes and objects safely (no entry, no correction) and filled the missing entry from a few grasps. What it could not do is guess the missing entry from the entries it had: the transfer of values across bins needs a prior about the mechanism (here: upright objects lose their hidden back, flat ones do not), and that prior is a rule, not a fit.

## 8. Limitations and deviations

Executor M-v3's release still fails in two ways on the tall objects, recorded as failures in every run: the milk carton stays hung on a pad in the basket in 0-6 calls per run (3 in `x_none`, 3 in `x_priv`, 2 / 1 / 0 in the frozen runs, 6 / 4 in the online runs), because a tall object's release height equals the transport height and the ascent re-check moves the hand 3 mm; and an orange-juice carton still hanging over the P region passed the region check (which required only `z < table + 12 cm`) and was dragged away during the return (1-4 return failures per run). The region check now requires the object to rest on the table (M-v4, `cap_pilot/release.py`, tested); the runs here used M-v3. The width gate deviates from the pre-declaration as stated in Section 1. Layout sampling re-draws the neighbour pair until the band is reachable, so every tall target's blocked or tight A-parent has a tall neighbour. The per-object "gain" column uses the runs' unpaired success rates; the paired differences beside it are the pre-declared comparison. Each run estimated its objects in target-first order; the code now estimates in the scene's object order so that scene-1 reruns reproduce the earlier draws.

One scene, four held-out objects of which two share a geometry; the ketchup and the cartons are gripped in their top 25 mm, so their residual and success reflect top grasps with the M-v3 release, which scene 1 never exercised; the butter's numbers rest on 22-30 intended-object grasps because of identity errors; gains against a per-object privileged constant are noisy where the floor and the ceiling are within a few points (they are reported as paired differences with CIs instead); the executor's tall-object transport clears the basket rim by 2 cm; the truth k of the cartons depends on the mask, so a different prompt or resolution would move it.

## 9. Next (pending, not started)

**Faster judgement on similar-but-different objects.** The two cartons show that what decides k is how much of the object the mask returns, not the shape class (Section 2): the milk's mask is smaller and less confident (score 0.24 vs 0.75, 4712 vs 5584 px) and its visible depth is 8 mm shorter (49 vs 57 mm), and within the tall objects k_true has Spearman -0.64 with the visible depth and -0.46 with the mask size, 0.01 with the height. Planned validation, in one scene with LIBERO's colour and size variants (green and blue ketchup, red alphabet soup, yellow milk, red orange juice, bigger milk, bigger alphabet soup; a custom BDDL, specs measured from the model):

1. Train a predictor "agent-visible features of the estimate -> k" (visible depth relative to the width across the view, top-slab fraction, mask size and score, hd) on the contact observations of the seven known objects (scene 1 and scene 2 runs; offline, no new simulation).
2. First-grasp policies for a never-grasped variant: no correction; the shape-bin prior (upright 0.2, flat 0); the nearest known object by appearance (borrow its k); the feature predictor. Metric: corrected residual of the first grasp per variant, paired on the same states.
3. Hierarchical adaptation: bin prior with pseudo-count n0 in {3, 5}, per-object posterior updated by contact. Metric: contacts until the object's k is within 0.03 of its truth, and the residual over the first five grasps.
4. Active probe: one slow closing without lifting before the first grasp of an unseen object. Metric: k error after the probe against the cost (about 3 s).

About one day of machine time plus the scene. Executor M-v4, SAM3 in the loop, the same predeclaration discipline.

### 9.1 Revision agreed 2026-10-03 (agent design brainstorming): vision before touch

The user asked whether the contact signal, which the pilot idealises as per-finger first contact during a slow closing, can be replaced by vision for a parallel gripper. Four single-view or in-motion arms are added to the planned validation; the contact-learned corrector stays as the reference and contact itself becomes the verifier (closed on nothing, held after lift) and the fallback. Looking from the opposite side was measured on the stage-1 records (home centre averaged with the S180 / C180 view: 13 mm -> 2 mm on tall objects) and rejected as a design arm: too costly on a real robot and often unreachable; the number stands only as evidence that the bias is a camera-direction offset.

1. Top-face centroid: the xy centroid of the top slab of the single-view cloud (a can's lid, a box's top face, a carton's ridge) instead of the OBB centre of the whole visible cloud. The top is visible from the home view for cans 99-100%, flat boxes 100%, tomato sauce 95-99%, ketchup 81%, cartons 35-50% under the current `top_visible` flag.
2. Primitive fitting of the single-view cloud (cylinder or box, table support, symmetry), for objects whose top is not usable.
3. The visible-feature -> k predictor of item 1 above (trained once from contact, vision-only at deployment).
4. Perception during the approach: identity locked at home after witness agreement, then propagated along the executor's real approach trajectory (depth ROI under the known camera motion first; the SAM3 video tracker shipped in `cap/third_party/sam3/sam3/model/sam3_video_predictor.py` as the model variant, which needs a tracking endpoint on the server); ROI-cropped hybrid grounding at two or three keyframes as extra witnesses; ROI point accumulation in the world frame for the top-face centroid and OBB. Metrics: centre error along the approach and at the pre-grasp against the home estimate and the contact-learned correction; witness agreement across keyframes; compute per frame. Real-robot caveats recorded as assumptions: depth minimum range (the last 10-20 cm have no depth), hand-eye calibration error, fingers entering the wrist frame.

Metrics for all arms as before (first-grasp residual paired on the same states, success, cost), on the seven known objects and the colour/size variants. Arms 1, 2 and the offline part of 3 need re-rendering of the stage-1 states and SAM3 only; arm 4 needs wrist renders at about five approach waypoints and about one to two days including the tracking endpoint.
