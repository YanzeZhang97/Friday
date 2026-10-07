# Amodal corrector, cross-object validation: design

Status: sub-project B of the amodal-corrector experiment ([2026-09-27-amodal-corrector-design.md](2026-09-27-amodal-corrector-design.md), results in [capability-amodal-results.md](../../capability-amodal-results.md)). Sub-project A showed that the values learned from contact on the cheese box and the two cans reach the privileged ceiling in the scene they were learned in, and that a wrong structure (one global constant) is 15 mm wrong on the flat object without losing success there, because that object's grasp forgives it. This sub-project asks whether what was learned transfers to objects that were never grasped, and which structure transfers. Written 2026-09-28 after two read-only probes of LIBERO's living-room scene 2.

## 1. Decisions

| Question | Decision | Why |
| --- | --- | --- |
| Scene | LIBERO living-room scene 2 (`libero_90` task 51): the same table, robot, cameras and basket as scene 1, with seven grocery objects: alphabet soup, tomato sauce (cans), cream cheese (flat box), ketchup (tall bottle), orange juice and milk (tall boxes, identical geometry, different textures), butter (flat box) | Probe: all eight bodies settle with `Scene.set_layout`; measured dimensions (footprint x height, mm): cans 62 x 62 x 76, cheese 81 x 43 x 18, ketchup 56 x 37 x 146, orange juice and milk 53 x 52 x 131, butter 76 x 40 x 17 |
| Training shapes | The A runs themselves: the corrector states of `o_binned_s0`, `o_global_s0`, `o_param_s0` (learned on the cheese and the cans in scene 1, 336 states) are loaded as they are; nothing is re-learned on the training shapes | "Learned on some shapes, applied to others" is the claim; the camera, table and estimator are identical across the two scenes |
| Held-out shapes | ketchup, orange juice, milk (all in the `tall` hd bin, never populated in training; hd 2.5-3.9) and butter (`flat` bin, populated by the cheese) | Two transfer cases in one set: a seen bin on a new object (butter) and an unseen bin (the three tall objects), where `binned` has nothing, `global` applies the cans' value, and `param` extrapolates its line |
| Object dimensions | Measured from the model by a script (`scripts/measure_specs.py` -> `pilot/cap_pilot/specs_scene2.json`, from `Scene.objects` half extents and heights), not typed by hand; the layout generator reads the JSON | The user asked that sizes come from the model |
| Grasp families | box family (closing across the short side at the box's yaw, offsets along the long axis) for cheese and butter; centre grasps with four closing angles for cans, bottles and the tall boxes | Tall square boxes and the bottle are graspable from any side; flat boxes need the yaw |
| Layouts | Target = one held-out object; two neighbours drawn from the other six objects; the remaining four objects parked outside the workspace at fixed spots; bands and A/B variants as in the pilot; 4 targets x 6 parents x 2 variants x 3 perturbations = 144 states, three plans each (432 plan evaluations per run) | Same harness, same features; neighbours mix training and held-out shapes so every object is grasped both as target and as helper |
| Parking spots | (-0.30, -0.45), (-0.45, -0.35), (-0.30, 0.50), (-0.45, 0.40), (0.10, -0.52), (0.10, 0.55): on the table slab (x -0.69..0.19, y -0.62..0.72), clear of the workspace, the P region and the basket, assigned in a fixed order to the parked objects | Parked look-alikes stay in the agentview image: identity errors with them are part of the measurement |
| Width gate at the grasp height | `w_est_u` is the extent along `u` of the estimate's points within +-15 mm of the executor's grasp height (agent-visible), falling back to the whole cloud when fewer than 10 points lie there | The bottle is gripped near its neck (the hand must clear the top: tcp >= height - 31 mm + 6 mm), where it is narrower than its body; the old whole-cloud width would reject valid observations |
| Runs | frozen tables (zero-shot) and continued learning (few-shot) for each structure, plus floor and ceiling; Section 3 | |
| Truth | Evaluation only, as in A; additionally the per-object truth bias vector for the ceiling is measured from the `x_none` run's estimates (median of the raw error vector over intended-object grasps) | The ceiling is the same privileged constant as `p_corr`, on the new objects |
| Known systematic carried over | A's frozen coefficients sit +0.02 above the truth k (the contact-derived centre lies 1.3 mm away from the camera on clean closings, A results Section 2); on a 53 mm box that is 1.1 mm, inside every margin here. The zero-shot residuals are read with this in mind and the signal bias is re-measured on the new shapes in `x_none` (B-5) | The bias is a property of the contact geometry, not of the objects |

## 2. Package changes

```
pilot/cap_pilot/scenecfg.py          # SceneConfig(task_id, movable, estimated, prompts, box_like, parking, specs_json); SCENES = {"scene1": ..., "scene2": ...}
pilot/scripts/measure_specs.py       # writes specs_scene2.json from the model (half_xy, height, rest_z, canonical quat, mass)
pilot/cap_pilot/scene.py             # Scene(config=...) instead of the module constants TASK_ID / MOVABLE
pilot/cap_pilot/layouts.py           # SPECS loaded per scene; ROLE_SETS -> target/neighbour sampling from a config; parking in full_poses; BOX_LIKE from the config
pilot/cap_pilot/primitive.py         # BOX_LIKE / CYLINDER_LIKE from the config; MOVABLE from the scene
pilot/cap_pilot/perception.py        # PROMPTS / WORKING / BOX_OBJECTS from the config; max_footprint from the loaded specs
pilot/cap_pilot/harness.py           # ESTIMATED from the config; corrector loading and freezing
pilot/cap_pilot/amodal.py            # observation_from_contact(..., z_band=(z_lo, z_hi)); AmodalCorrector.frozen
pilot/scripts/run_online.py          # --scene scene2 --init-state <corrector_state.json> --frozen --targets ketchup_1,orange_juice_1,milk_1,butter_1
pilot/scripts/gen_layouts_scene2.py  # the 144-state layout set (targets x parents x variants), bands stratified
pilot/scripts/analyze_transfer.py, pilot/cap_pilot/transfer_stats.py
pilot/tests/test_scenecfg.py, additions to test_layouts.py, test_amodal.py, test_primitive.py (slow: milk and ketchup grasps), test_harness.py
docs/capability-amodal-transfer-predeclaration.md, docs/capability-amodal-transfer-results.md
```

Scene 1 keeps working unchanged through `SCENES["scene1"]` (the defaults), so every earlier test and script stays valid.

## 3. Runs

All in scene 2 on the 144 states, one sequential process each, the slowed closing, the same order seed 0 (the order matters only for the online runs).

| run | corrector | updates | purpose |
| --- | --- | --- | --- |
| x_none | none (k = 0) | - | floor; truth k per held-out object; signal rows |
| x_priv | per-object constant bias measured from `x_none` | - | ceiling (privileged) |
| x_binned_frozen | `o_binned_s0` state | frozen | zero-shot, binned |
| x_global_frozen | `o_global_s0` state | frozen | zero-shot, global |
| x_param_frozen | `o_param_s0` state | frozen | zero-shot, parametric |
| x_binned_online | `o_binned_s0` state | learning continues | few-shot, binned |
| x_param_online | `o_param_s0` state | learning continues | few-shot, parametric |

Batches of three: {x_none, x_binned_frozen, x_global_frozen}, {x_param_frozen, x_binned_online, x_param_online}, {x_priv}. About one hour per run.

## 4. Analysis and pre-declared criteria

Per held-out object, over the estimates whose grasp closed on that object (intended-object contacts), and per-object grasp success over its calls, paired against `x_none` and `x_priv` by call. "Gain" of a run on an object = (success_run - success_none) / (success_priv - success_none). The capture region measured in A (about 9 mm along the closing axis for a 62 mm can, 18 mm for the flat box) says that success can only separate structures whose errors straddle an object's margin, so the residual is the primary structural metric and success the secondary one.

- **B-1 (flat object, seen bin, zero-shot)**: butter under `x_binned_frozen` and `x_param_frozen`: median corrected error <= 3 mm (raw expected about 1 mm, as for the cheese); under `x_global_frozen` >= 8 mm (the cans' value applied to a flat box). Holds when both parts hold.
- **B-2 (unseen bin, zero-shot)**: for each tall object (ketchup, orange juice, milk): `x_binned_frozen` leaves the raw error (median within 2 mm of `x_none`'s: no entry, no correction); `x_param_frozen` reduces the median error to <= 50% of raw; success gain under `x_param_frozen` >= 0.7 for at least two of the three. Reported alongside: `x_global_frozen`'s error and gain, and the parametric line's prediction at each object's hd against its truth k.
- **B-3 (few-shot)**: `x_binned_online`: for each tall object, on the states after the 5th used observation in its bin, median corrected error <= 5 mm and success gain >= 0.9; `x_param_online`: the same bar.
- **B-4 (structure)**: B-1's global part holds (structure needed on the flat object) and B-2 shows the ordering param < global < binned in median error on the tall objects (fewer millimetres is better) with paired CIs separating param from binned.
- **B-5 (signal on new shapes, reported)**: contact-signal accuracy (`residual_u` against the true residual at closing) per held-out object in `x_none`, the width-gate rejection rate per object, the identity-error rate per object (including confusions with the parked look-alikes: milk vs orange juice, butter vs cheese).

Report: `outputs/pilot/amodal_transfer_report.{md,json}`: per-object tables (raw error, corrected error per run, within-margin fractions, success per run, gain), truth k per object with its hd, the parametric line, few-shot curves (error and success against observations in the bin), verdicts.

## 5. Testing

Pure: `SceneConfig` for scene 1 reproduces today's constants; layout generation for scene 2 places the parked objects at their spots and keeps them out of `valid`'s workspace checks; `observation_from_contact` with a z band uses only the band's points; a frozen corrector never changes its state on `observe`/`reward`; loading a state reproduces its coefficients. Slow: scene 2 builds and settles a 7-object layout; the executor grasps and transports the milk box and the ketchup (grasp height near the top, transport above the basket rim); the SAM3 estimator returns non-failed estimates for the four held-out prompts on one layout (server-dependent).

## 6. Not in scope

Chocolate pudding, salad dressing and the bowls (scene 4, a tray instead of the basket); identity-error handling; any change to the estimator or executor beyond the grasp-height width gate.
