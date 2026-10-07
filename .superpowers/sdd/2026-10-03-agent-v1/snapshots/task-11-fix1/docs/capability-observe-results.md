# Observe subtask (bias 2), stage 1 (offline): results

Executed 2026-10-01 to 2026-10-02 as pre-declared in [capability-observe-predeclaration.md](capability-observe-predeclaration.md), which was frozen on 2026-10-01 before the first full run. Design: [2026-10-01-observe-subtask-design.md](superpowers/specs/2026-10-01-observe-subtask-design.md). This is sub-project D of the capability pilot, after the grounding comparison ([capability-grounding-results.md](capability-grounding-results.md)). Bias 2 is the identity error of the pilot's real perception: asked for a name, the grounding returns another object's mask. The observe subtask answers a doubt about a named object's grounding by looking again with the wrist camera from other viewpoints. It touches nothing and costs only time. Stage 1 measures it offline on the pilot's own states, without executing a motion: at each viewpoint the arm is posed kinematically at the configuration the IK finds, the real wrist camera renders, and the simulator state is restored. Questions (the pre-declaration's): which agent-visible condition should start the subtask, which viewpoints resolve the doubt and how far their agreement can be trusted, and whether the wrist camera can reach them. Code: `pilot/cap_pilot/observe.py` (viewpoints, wrist mount, reachability, posed wrist capture, virtual camera), `grounding.py` (`HybridGrounder`, the grounding H), `observe_measure.py` and `scripts/measure_observe.py` (measurement: per-camera records, trigger, candidates, adoption rule), `observe_stats.py` and `scripts/analyze_observe.py` (statistics and verdicts); servers `pilot/serve_sam3.sh` and `pilot/serve_molmo.sh`. Data: `outputs/pilot/observe_scene2/` and `outputs/pilot/observe_scene1/` (`observe.jsonl`, `meta.json`; logs `outputs/pilot/observe_scene{2,1}.log` and the chain log `outputs/pilot/observe_chain.log`). Report: `outputs/pilot/observe_report.{md,json}`. The numbers in Sections 2 to 6 are copied from `observe_report.json` or computed from its fields; computed ones are marked "derived" (a count is a rate times the n the report gives with it). The numbers in Section 1 come from the logs, `meta.json` and the rows, except the few it labels as the report's; Section 7 names the source of each number it adds. The rows (`observe.jsonl`) are the source of the counts labelled "from the rows": the layouts and parents, the observed objects and view records, the renders, Molmo's answer kinds, the origin of the point-prompt calls, the smoke runs' sizes and the causes of W.

## 1. What was run

**States.** Scene 1: the 336 states of `outputs/pilot/transfer_v2` (112 layouts from 56 parents, 3 perturbations each by `perturb_layout`). Scene 2: the 144 states of `outputs/pilot/transfer_scene2` (48 layouts from 24 parents, 3 perturbations). Robot at home. The working objects of a state are its target and the target's two neighbours, one row per working object: 1008 rows in scene 1, 432 in scene 2. The prompts are the task's words: "alphabet soup", "tomato sauce" and "cream cheese box" in scene 1, plus "ketchup", "orange juice", "milk" and "butter" in scene 2. In scene 1 the ketchup bottle is never a working object; it stands parked outside the working region in every state, as in the grounding comparison (its Section 2).

**Frames and groundings.** The home agentview and wrist frames are rendered at 800 x 512 (SAM3, depth, clouds) and at 1600 x 1024 (Molmo only).

- **H**, the grounding under study, per camera: SAM3's text instances and Molmo's point on the 2x render. The mask is the highest-scored instance holding the point. If no instance holds it, the mask is the top-scored point-prompt mask at the point (flag `point_outside_text`). If Molmo gives no point, it is the top-scored text instance (flag `no_point`). The point-prompt fallback never fired in these runs (Calls, below).
- **T** (text prompt, top-scored mask) and **P2x** (Molmo on the 2x render, top-scored point-prompt mask, text fallback) are computed on the home frames from the same calls.
- **Views.** Every observed object's views are rendered at the same two sizes. An available view goes through the real wrist camera with the arm posed at the accepted configuration: fingers open, `mj_forward`, no physics step, and the saved state restored afterwards. An unavailable view goes through a world camera (`sideview`) moved to the pose with the wrist camera's field of view. Such a frame is "hypothetical": arm at home, no fingers in the frame.

**Observed objects and view records** (from the rows):

| scene | states (layouts, parents) | rows | invalid states | observed objects (triggered, control) | view records (observed objects with 11, with 7) | rendered through the posed wrist camera (available) | hypothetical (world camera) |
|---|---|---|---|---|---|---|---|
| 2 | 144 (48, 24) | 432 | 0 | 309 (279, 30) | 2911 (187 x 11, 122 x 7) | 2689 | 222 |
| 1 | 336 (112, 56) | 1008 | 0 | 747 (685, 62) | 7649 (605 x 11, 142 x 7) | 7173 | 476 |

An observed object (a doubt or a control) with two or more candidates has 11 view records. One with a single candidate has 7, because its four candidate-aware views are the S180 / S0 / C180 / C0 poses and those family views are not rendered again; in the adoption rule the A record answers to both names. The report's per-view tables are keyed by record name. A single-candidate object's S180, S0, C180 and C0 poses are therefore counted under A-S, A-S2, A-C and A-C2. That is why those four family views have 605 and 187 records against 747 and 309 for the other views (Section 4).

**Calls and time** (from the logs):

| scene | Molmo requests | SAM3 text calls | SAM3 point-prompt calls | states with 1 / 2 / 3 observed objects | wall clock (chain log) | per state (derived) |
|---|---|---|---|---|---|---|
| 2 | 3775 | 3775 | 712 | 27 / 69 / 48 | 2026-10-01 22:51:13 to 10-02 00:59:15 (7682 s) | 53.3 s |
| 1 | 9665 | 9665 | 1645 | 34 / 193 / 109 | 2026-10-02 00:59:15 to 06:26:53 (19658 s) | 58.5 s |

- **Calls.** The home frames of a state take 6 Molmo requests and 6 SAM3 text calls (3 objects x 2 cameras; H and P2x share Molmo's 2x answer, H and T the text call), and each view record takes one of each: 6 x 144 + 2911 = 3775 and 6 x 336 + 7649 = 9665 (derived). The point-prompt calls are all P2x's at home (from the rows): no home or view record has the `point_outside_text` flag, so H's point-prompt fallback never fired, and the 712 and 1645 calls equal the distinct home Molmo points per state, camera and pixel.
- **Molmo's answers** (from the rows). At home there were 725 points and 139 "none" answers out of 864 in scene 2, and 1686 and 330 out of 2016 in scene 1. On the views there were 2436 and 475 out of 2911, and 6133 and 1516 out of 7649. No answer was garbled or an error, and every home camera had at least one SAM3 text instance.
- **Latency** (report `cost`). Molmo's mean latency per view request was 0.800 s in scene 2 and 0.790 s in scene 1. The hybrid grounding of one view camera (SAM3's text call and Molmo's answer; no point-prompt call was needed) took 1.790 and 1.793 s on average.
- **Wall time.** A state took 53.3 s in scene 2 and 58.5 s in scene 1, with 2.15 and 2.22 observed objects per state (derived: 309 / 144 and 747 / 336). Every observed object was measured at all of its 7 or 11 views, not only until the adoption rule stops. The design estimated about 30 s per state for 1.3 to 1.6 observed objects per state at a trigger rate of 0.3 to 0.4 (design Section 5); the measured trigger rates are 0.646 and 0.680 (Section 2).

**Servers.**

- SAM3: GPU 1, port 8114 (`pilot/serve_sam3.sh`).
- Molmo2-8B (`allenai/Molmo2-8B`, as `meta.json` records it): GPU 0, port 8122, with `pilot/serve_molmo.sh`'s default flags (the grounding comparison's): `--max-model-len 8192 --max-num-batched-tokens 8192 --max-num-seqs 2 --limit-mm-per-prompt '{"image": 1, "video": 0}' --gpu-memory-utilization 0.85 --trust-remote-code --dtype bfloat16`. The prompt is "Point at {prompt}", decoded greedily.
- One measurement process at a time, as pre-declared: scene 2 first, then scene 1, run by one chain. The chain log records the start at 22:51:13, scene 2's exit (code 0) at 00:59:15 and scene 1's (code 0) at 06:26:53. `meta.json` records the processes' starts at 2026-10-01 22:51:24 and 2026-10-02 00:59:26.

**Code.** `meta.json` records 13 hashes, of the twelve modules and the driver. They are the same in both scenes and equal to the current files: `observe.py` 809bf55ba1da, `observe_measure.py` e51179c505e8, `grounding.py` 804d19616980, `grounding_measure.py` d836b2fb2129, `perception.py` b77915e1cda1, `scene.py` 6e492598cddd, `kinematics.py` 8865929d4c5d, `collision.py` 66d230949ea3, `harness.py` 71dff634529f, `primitive.py` 29994756dbc0, `amodal.py` 27b90ec19619, `scenecfg.py` 7c1ab69a3aef, `scripts/measure_observe.py` a11b4bd05c08. The analysis code (`observe_stats.py`, `scripts/analyze_observe.py`) is not among them. It was last saved at 23:15 and 23:21 on 2026-10-01, during scene 2's run and before any report was made, and a rerun of the analysis on the two runs reproduces `observe_report.json` and `observe_report.md` byte for byte. Analysis: `pilot/run.sh python scripts/analyze_observe.py --scene1 ../outputs/pilot/observe_scene1 --scene2 ../outputs/pilot/observe_scene2 --out ../outputs/pilot/observe_report`.

**Definitions** (truth is used for evaluation only).

- **Landing:** an estimate is on its own body when its planar centre is within 30 mm of that body's true centre. Otherwise it is on the nearest other body within 30 mm (a wrong body), and otherwise on no body. A failed estimate lands nowhere. **Off-body** means a wrong body, no body or failed. No H home estimate failed in either scene, and neither did any T or P2x estimate (Section 2).
- **Semantic and look-alike** (pre-declared): the prompt "tomato sauce" on `ketchup_1` and the prompt "butter" on `cream_cheese_1` are semantic confusions; every other wrong body is a look-alike.
- **Doubt:** a working object whose primary trigger fires (W or X(3 cm) or D, pre-declaration). **Candidates:** both home cameras' H and text-top single-view centres, deduplicated within 3 cm. A single-view estimate is the box fitted to one camera's mask alone.
- **Resolved:** the adoption rule found a view within 3 cm of a candidate or of an earlier view. "Resolved" says only that the views agreed. Whether the result is right is the landing of the adopted estimate, which is the mean of the agreeing pair's single-view centres, a planar centre. "Precision" below is the share of the resolved doubts whose adopted estimate is on its own body.
- **Collision in truth:** the available configuration checked against the true state.
- **CIs:** 95% parent-cluster bootstrap intervals (500 resamples).

**Rulings and deviations that touch the measurement.**

1. **The smoke ran before the pre-declaration.** Smoke runs had printed landings, availabilities and adoptions (sizes from the rows): `outputs/pilot/observe_smoke1` (scene 1) and `observe_smoke2` (scene 2), two states each at nine views per observed object, then `observe_smoke2c` and `observe_smoke2d` (scene 2), one state each. 2c has eleven view records per observed object; 2d, on the final pinned code, has one object at 11 records and two at 7. The pre-declaration states that its thresholds were not chosen from them.
2. **Two rule changes came between the smoke and the freeze.** The pre-declaration discloses the first as motivated by the smoke and states the second as part of the adoption rule.
   - The candidate-aware views gained their mirrored side (A-S2, A-C2), and D-2's first-view clause was worded "the first view taken (the first available view in the primary order)". The smoke had shown the robot-side A-S view unreachable for objects near the robot base. The change was motivated by availability, not by a resolution outcome.
   - The pose-twin rule was added: a pose already taken under one name is never taken again under another, so no view confirms itself. Under the rule as first written, a single-candidate doubt's A view that agreed with nothing would join the candidates and then be "confirmed" by its own family twin at the same pose.
3. **One process at a time, run once.** The design runs one Molmo client at a time. Molmo was still not bit-reproducible in this sub-project's smoke: 3 of 33 answers on one state differed between two single-client runs by a few coordinate units (design Sections 1 and 7). The runs are therefore not repeatable row for row, and each scene was run once.
4. **The control sample.** 20% of the working objects that did not fire the trigger were drawn per object by a seeded rule (`stable_seed(layout_id, k, obj, "control")`) and observed exactly like the doubts. All 62 controls of scene 1 and all 30 of scene 2 have own-body home estimates; the report's "wrong home estimates confirmed" has n 0. The trigger missed only 2 off-body estimates, both in scene 1 (Section 2), and neither was drawn.
5. **The hypothetical frames carry the arm at its home configuration.** The design's "no arm in the frame" is too strong for views that look toward the robot, so this document describes them as "arm at home, no fingers in the frame".
6. **The adopted estimate is the mean of the agreeing pair's single-view centres**, online and at analysis time alike, so every variant of Section 3 is judged by one pure rule.
7. **During the runs.** The chain's first launch attempt did not start; the second started it at 22:51:13. The analysis code's review fix round finished during scene 2's run (see Code above), and its table of thresholds equals the pre-declaration's. After scene 2 had finished, a scene-2-only report was made as a pipeline check (`outputs/pilot/observe_report_scene2_interim.{md,json}`, 2026-10-02 02:52; its verdicts are False by construction, with scene 1 missing). No code or criterion changed after it. Neither run had an invalid state or a Traceback.

## 2. Trigger

Where the home estimates land, on the same states, under the grounding under study (H) and the two groundings it combines (T and P2x, computed from the same calls); n is 1008 in scene 1 and 432 in scene 2:

| scene | condition | own body [95% CI] | own | look-alike | semantic | no body |
|---|---|---|---|---|---|---|
| 1 | H | 0.723 [0.673, 0.775] | 729 | 80 | 135 | 64 |
| 1 | T | 0.734 [0.691, 0.781] | 740 | 214 | 0 | 54 |
| 1 | P2x | 0.715 [0.676, 0.757] | 721 | 86 | 128 | 73 |
| 2 | H | 0.847 [0.799, 0.898] | 366 | 25 | 15 | 26 |
| 2 | T | 0.706 [0.653, 0.755] | 305 | 83 | 29 | 15 |
| 2 | P2x | 0.856 [0.806, 0.903] | 370 | 5 | 35 | 22 |

- **Scene 1: H is not better than T.** It puts 0.723 [0.673, 0.775] of the estimates on their own body against T's 0.734 [0.691, 0.781] and P2x's 0.715 [0.676, 0.757]. It removes most of T's look-alike landings (214 to 80) and adds the semantic one ("tomato sauce" on the ketchup: 0 under T, 135 under H, 128 under P2x).
- **Scene 2: H is better than T and not better than P2x.** H scores 0.847 [0.799, 0.898] against T's 0.706 [0.653, 0.755] and P2x's 0.856 [0.806, 0.903]. Against P2x it has more look-alike landings (25 against 5), fewer semantic ones (15 against 35) and more no-body ones (26 against 22).
- **The CIs are per condition, not paired.** They overlap within scene 1, and in scene 2 between H and P2x; T's does not overlap H's or P2x's in scene 2.

The trigger's rules on H's home estimates. Recall is the share of the off-body estimates that fire, and the false-alarm rate is the share of the own-body estimates that fire.

Scene 1:

| rule | trigger rate (n 1008) | recall on off-body home estimates (n 279) | false alarm on own-body home estimates (n 729) |
|---|---|---|---|
| W (within-view flag) | 0.571 [0.536, 0.609] | 0.943 [0.888, 0.980] | 0.429 [0.389, 0.475] |
| X(2 cm) | 0.564 [0.526, 0.603] | 0.982 [0.964, 0.997] | 0.405 [0.369, 0.444] |
| X(3 cm) | 0.526 [0.490, 0.563] | 0.975 [0.955, 0.993] | 0.354 [0.311, 0.399] |
| X(4 cm) | 0.520 [0.485, 0.557] | 0.968 [0.942, 0.987] | 0.348 [0.304, 0.395] |
| D (another estimate within 3 cm) | 0.133 [0.092, 0.180] | 0.251 [0.182, 0.316] | 0.088 [0.057, 0.125] |
| W or X(3 cm) | 0.627 [0.591, 0.658] | 0.993 [0.977, 1.000] | 0.487 [0.443, 0.532] |
| **primary: W or X(3 cm) or D** | 0.680 [0.640, 0.712] | 0.993 [0.977, 1.000] | 0.560 [0.518, 0.599] |

Scene 2:

| rule | trigger rate (n 432) | recall on off-body home estimates (n 66) | false alarm on own-body home estimates (n 366) |
|---|---|---|---|
| W (within-view flag) | 0.546 [0.486, 0.615] | 0.924 [0.758, 1.000] | 0.478 [0.417, 0.547] |
| X(2 cm) | 0.336 [0.253, 0.417] | 0.894 [0.698, 1.000] | 0.235 [0.165, 0.307] |
| X(3 cm) | 0.257 [0.188, 0.333] | 0.864 [0.646, 1.000] | 0.148 [0.094, 0.212] |
| X(4 cm) | 0.248 [0.185, 0.315] | 0.864 [0.646, 1.000] | 0.137 [0.091, 0.187] |
| D (another estimate within 3 cm) | 0.183 [0.101, 0.265] | 0.636 [0.423, 0.812] | 0.101 [0.052, 0.156] |
| W or X(3 cm) | 0.560 [0.498, 0.627] | 0.924 [0.758, 1.000] | 0.495 [0.435, 0.564] |
| **primary: W or X(3 cm) or D** | 0.646 [0.581, 0.708] | 1.000 [1.000, 1.000] | 0.582 [0.521, 0.644] |

Per prompt, under the primary rule. The report gives the trigger rate and recall per prompt without CIs. The doubts are the resolution table's per-prompt n. The off-body doubts are the prompt's recall times its off-body estimates (derived), the false alarms are the doubts minus the off-body doubts (derived), and the false-alarm rate is the false alarms over the prompt's own-body home estimates, its objects minus its off-body ones (derived).

| scene | prompt | objects | off-body at home (share) | primary trigger rate | recall | doubts | off-body doubts (derived) | false alarms (derived) | false-alarm rate (derived) |
|---|---|---|---|---|---|---|---|---|---|
| 1 | alphabet soup | 336 | 101 (0.301) | 0.940 | 1.000 | 316 | 101 | 215 | 0.915 |
| 1 | cream cheese box | 336 | 23 (0.068) | 0.205 | 0.913 | 69 | 21 | 48 | 0.153 |
| 1 | tomato sauce | 336 | 155 (0.461) | 0.893 | 1.000 | 300 | 155 | 145 | 0.801 |
| 2 | alphabet soup | 48 | 32 (0.667) | 0.958 | 1.000 | 46 | 32 | 14 | 0.875 |
| 2 | butter | 54 | 2 (0.037) | 0.796 | 1.000 | 43 | 2 | 41 | 0.788 |
| 2 | cream cheese box | 24 | 0 (0.000) | 0.042 | - | 1 | 0 | 1 | 0.042 |
| 2 | ketchup | 102 | 5 (0.049) | 0.784 | 1.000 | 80 | 5 | 75 | 0.773 |
| 2 | milk | 60 | 0 (0.000) | 0.550 | - | 33 | 0 | 33 | 0.550 |
| 2 | orange juice | 96 | 0 (0.000) | 0.302 | - | 29 | 0 | 29 | 0.302 |
| 2 | tomato sauce | 48 | 27 (0.562) | 0.979 | 1.000 | 47 | 27 | 20 | 0.952 |

1. **The primary rule catches every off-body estimate but two, and fires on more than half of the working objects.** Its recall is 0.993 [0.977, 1.000] in scene 1 (277 of 279, derived) and 1.000 in scene 2 (66 of 66). Its trigger rate is 0.680 and 0.646 against D-1's bar of 0.40, and its false-alarm rate 0.560 and 0.582.
2. **The two misses are scene-1 cream cheese boxes on no body** (derived): the prompt's recall is 0.913 of 23 off-body estimates (21 caught), and 62 of the 64 no-body estimates are doubts (Section 3).
3. **W and X(3 cm) each catch most of the off-body estimates on their own.** W alone has a recall of 0.943 and 0.924 at false-alarm rates of 0.429 and 0.478. X(3 cm) alone has 0.975 and 0.864 at 0.354 and 0.148. D alone catches 0.251 and 0.636. Together, W or X(3 cm) reach 0.993 and 0.924.
4. **D's contribution differs by scene.** In scene 1 it adds no off-body estimate (recall 0.993 with and without it) and raises the false-alarm rate from 0.487 to 0.560. In scene 2 it adds the last 5 of the 66 (derived: 0.924 x 66 = 61 without it) and raises the false-alarm rate from 0.495 to 0.582. D fires on both objects of a close pair of estimates, so a wrong estimate that lands near a neighbour's flags the neighbour's right estimate too.
5. **X's threshold matters little between 3 and 4 cm.** X(2 cm), X(3 cm) and X(4 cm) fire at 0.564, 0.526 and 0.520 in scene 1 and at 0.336, 0.257 and 0.248 in scene 2.
6. **Per prompt, the false-alarm rate is highest on the prompts with the most off-body estimates** (derived): scene 2's tomato sauce (0.952) and alphabet soup (0.875), and scene 1's alphabet soup (0.915) and tomato sauce (0.801).
   - Elsewhere it is 0.788 (butter), 0.773 (ketchup), 0.550 (milk), 0.302 (orange juice) and 0.042 (cream cheese box) in scene 2, and 0.153 on scene 1's cream cheese box.
   - The rarely-wrong ketchup, butter, milk and orange juice give 178 of scene 2's 213 false alarms because they hold 305 of its 366 own-body estimates. Their rate, 0.584, is the scene's 0.582 (derived): a base-rate effect, not a concentration.
   - The report splits only the primary rule by prompt, so which check fires on which prompt is not in its tables.

## 3. Resolution

The primary adoption rule works on the views as follows:

- The views are taken in the order A-S, A-S2, A-C, A-C2, S180, S90, S-90, S0, C180, C0, Ctop, and an unavailable view is skipped.
- The first view whose single-view centre lies within 3 cm of a candidate is adopted, with the mean of the pair as the estimate, and the subtask stops.
- A view that agrees with nothing joins the candidates, and a view without an estimate costs a view.

Every doubt and every control was resolved, under the primary rule and under every variant and tolerance: no block of the report has a resolved fraction below 1.000. Hence no doubt stays unresolved, and the measure that separates the outcomes is the precision.

Scene 1:

| doubts | n | resolved | adopted estimate on its own body [95% CI] | adopted off its own body (derived) | first view taken alone [95% CI] | views used (count of doubts) | mean views used |
|---|---|---|---|---|---|---|---|
| all doubts | 685 | 1.000 | 0.799 [0.760, 0.838] | 138 | 0.855 [0.820, 0.893] | 1: 586, 2: 94, 3: 5 | 1.15 |
| look-alike or no body (D-2) | 142 | 1.000 | 0.768 [0.676, 0.856] | 33 | 0.845 [0.784, 0.901] | 1: 120, 2: 22 | 1.15 |
| look-alike | 80 | 1.000 | 0.725 [0.615, 0.825] | 22 | 0.762 [0.655, 0.863] | 1: 61, 2: 19 | 1.24 |
| no body | 62 | 1.000 | 0.823 [0.654, 0.962] | 11 | 0.952 [0.895, 0.994] | 1: 59, 2: 3 | 1.05 |
| semantic | 135 | 1.000 | 0.511 [0.384, 0.644] | 66 | 0.881 [0.789, 0.950] | 1: 119, 2: 15, 3: 1 | 1.13 |
| own body (false alarms) | 408 | 1.000 | 0.904 [0.869, 0.938] | 39 | 0.850 [0.798, 0.898] | 1: 347, 2: 57, 3: 4 | 1.16 |
| control (not triggered) | 62 | 1.000 | 1.000 [1.000, 1.000] | 0 | 0.935 [0.878, 0.984] | 1: 58, 2: 2, 3: 2 | 1.10 |

| doubts | adopting view | agreed with: home Molmo / home text / earlier view | the same, doubts whose W fired |
|---|---|---|---|
| all doubts | A-S 442, A-S2 222, A-C 15, A-C2 6 | 570 / 98 / 17 | 462 / 98 / 16 |
| look-alike or no body (D-2) | A-S 100, A-S2 40, A-C 2 | 104 / 34 / 4 | 90 / 34 / 4 |
| look-alike | A-S 55, A-S2 25 | 60 / 17 / 3 | 58 / 17 / 3 |
| no body | A-S 45, A-S2 15, A-C 2 | 44 / 17 / 1 | 32 / 17 / 1 |
| semantic | A-S 50, A-S2 81, A-C 3, A-C2 1 | 81 / 48 / 6 | 81 / 48 / 6 |
| own body (false alarms) | A-S 292, A-S2 101, A-C 10, A-C2 5 | 385 / 16 / 7 | 291 / 16 / 6 |
| control (not triggered) | A-S 49, A-S2 10, A-C 1, A-C2 2 | 62 / 0 / 0 | 0 / 0 / 0 |

Scene 2:

| doubts | n | resolved | adopted estimate on its own body [95% CI] | adopted off its own body (derived) | first view taken alone [95% CI] | views used (count of doubts) | mean views used |
|---|---|---|---|---|---|---|---|
| all doubts | 279 | 1.000 | 0.853 [0.786, 0.913] | 41 | 0.864 [0.812, 0.909] | 1: 241, 2: 31, 3: 1, 4: 3, 5: 3 | 1.19 |
| look-alike or no body (D-2) | 51 | 1.000 | 0.745 [0.588, 0.860] | 13 | 0.667 [0.539, 0.784] | 1: 34, 2: 12, 3: 1, 4: 3, 5: 1 | 1.53 |
| look-alike | 25 | 1.000 | 0.680 [0.462, 0.870] | 8 | 0.680 [0.411, 0.873] | 1: 17, 2: 7, 3: 1 | 1.36 |
| no body | 26 | 1.000 | 0.808 [0.528, 0.932] | 5 | 0.654 [0.448, 0.840] | 1: 17, 2: 5, 4: 3, 5: 1 | 1.69 |
| semantic | 15 | 1.000 | 0.067 [0.000, 0.333] | 14 | 0.867 [0.692, 1.000] | 1: 13, 2: 2 | 1.13 |
| own body (false alarms) | 213 | 1.000 | 0.934 [0.866, 0.986] | 14 | 0.911 [0.844, 0.967] | 1: 194, 2: 17, 5: 2 | 1.12 |
| control (not triggered) | 30 | 1.000 | 1.000 [1.000, 1.000] | 0 | 0.867 [0.735, 1.000] | 1: 26, 2: 4 | 1.13 |

| doubts | adopting view | agreed with: home Molmo / home text / earlier view | the same, doubts whose W fired |
|---|---|---|---|
| all doubts | A-S 181, A-S2 80, A-C 11, A-C2 1, S90 5, S-90 1 | 252 / 18 / 9 | 214 / 18 / 4 |
| look-alike or no body (D-2) | A-S 26, A-S2 16, A-C 4, A-C2 1, S90 3, S-90 1 | 40 / 7 / 4 | 40 / 7 / 4 |
| look-alike | A-S 16, A-S2 4, A-C 4, A-C2 1 | 18 / 4 / 3 | 18 / 4 / 3 |
| no body | A-S 10, A-S2 12, S90 3, S-90 1 | 22 / 3 / 1 | 22 / 3 / 1 |
| semantic | A-S 7, A-S2 8 | 15 / 0 / 0 | 10 / 0 / 0 |
| own body (false alarms) | A-S 148, A-S2 56, A-C 7, S90 2 | 197 / 11 / 5 | 164 / 11 / 0 |
| control (not triggered) | A-S 19, A-S2 8, A-C 3 | 29 / 0 / 1 | 0 / 0 / 0 |

"Agreed with" names the candidate the adopting view agreed with:

- a home camera's H estimate, labelled "home Molmo": Molmo's choice when Molmo gave a point, the top text instance when Molmo answered "none". Where Molmo's and the text's choices in a camera coincide within 3 cm, the candidate is recorded once, under this label;
- a text-top estimate distinct from those, "home text";
- an observed view that had joined the candidates, "earlier view".

The "W fired" columns restrict the count to the doubts whose within-view flag W fired, the arbitration the design reports. In these runs W fired when, in a home camera, Molmo's point fell in a text instance other than the top-scored one or Molmo gave no point. Molmo's "none" alone fired it in 189 of the 576 W rows in scene 1 and 87 of the 236 in scene 2 (from the rows). Over all W rows, the adopting view agreed with Molmo's home candidate in 462, the text's in 98 and an earlier view in 16 cases in scene 1, and in 214, 18 and 4 cases in scene 2.

**Where the wrong resolutions come from** (derived, the "off its own body" column):

- Scene 1, 138 in all: 66 semantic doubts, 39 own-body doubts that the observation turned wrong, 22 look-alike and 11 no-body doubts.
- Scene 2, 41 in all: 14 semantic, 14 own-body turned wrong, 8 look-alike and 5 no-body.
- The semantic doubts of scene 2 are at least 13 "tomato sauce" on the ketchup, because the butter has only 2 off-body estimates (Section 2). The report does not split them further.

**What the subtask would do to the scene's estimates** (derived; the arithmetic, not a closed loop). Suppose every doubt's home estimate were replaced by its adopted estimate, and every other estimate kept. Then 868 of the 1008 working objects of scene 1 would be on their own body (729 home own - 408 own-body doubts + 547 doubts adopted on their own body), a share of 0.861. In scene 2 it would be 391 of 432 (366 - 213 + 238), 0.905.

- **Against the home estimates:** H's are 0.723 and 0.847, T's 0.734 and 0.706, P2x's 0.715 and 0.856 (Section 2).
- **Fixed and broken:** 178 and 39 off-body estimates would be fixed, and 39 and 14 right ones broken.
- **What "own body" means here:** the adopted estimate is a planar centre judged by the 30 mm landing; it has no box of its own.

**Variants** (exploratory, pre-declared as reported; each re-runs the rule on the stored records):

| scene | rule | all doubts: on own body | look-alike or no body: on own body | look-alike or no body: first view alone | semantic: on own body | own body (false alarms): kept on own body | controls kept | mean views used (all doubts) |
|---|---|---|---|---|---|---|---|---|
| 1 | primary (A views, then the family; 3 cm) | 0.799 [0.760, 0.838] | 0.768 [0.676, 0.856] | 0.845 | 0.511 [0.384, 0.644] | 0.904 [0.869, 0.938] | 1.000 | 1.15 |
| 1 | family only (no A views) | 0.777 [0.733, 0.817] | 0.739 [0.634, 0.842] | 0.704 | 0.452 [0.317, 0.575] | 0.897 [0.854, 0.934] | 1.000 | 1.24 |
| 1 | S tier only | 0.793 [0.756, 0.835] | 0.768 [0.676, 0.856] | 0.845 | 0.511 [0.387, 0.640] | 0.895 [0.852, 0.931] | 0.984 | 1.15 |
| 1 | adoption tolerance 2 cm | 0.780 [0.737, 0.820] | 0.718 [0.608, 0.816] | 0.310 | 0.504 [0.380, 0.631] | 0.892 [0.856, 0.924] | 1.000 | 1.77 |
| 1 | adoption tolerance 4 cm | 0.804 [0.765, 0.844] | 0.796 [0.705, 0.877] | 0.901 | 0.504 [0.378, 0.641] | 0.907 [0.871, 0.940] | 1.000 | 1.11 |
| 2 | primary (A views, then the family; 3 cm) | 0.853 [0.786, 0.913] | 0.745 [0.588, 0.860] | 0.667 | 0.067 [0.000, 0.333] | 0.934 [0.866, 0.986] | 1.000 | 1.19 |
| 2 | family only (no A views) | 0.832 [0.778, 0.892] | 0.549 [0.371, 0.746] | 0.588 | 0.067 [0.000, 0.333] | 0.953 [0.911, 0.991] | 1.000 | 1.23 |
| 2 | S tier only | 0.846 [0.779, 0.910] | 0.686 [0.534, 0.797] | 0.667 | 0.067 [0.000, 0.333] | 0.939 [0.869, 0.991] | 1.000 | 1.16 |
| 2 | adoption tolerance 2 cm | 0.832 [0.760, 0.892] | 0.725 [0.588, 0.821] | 0.412 | 0.067 [0.000, 0.333] | 0.911 [0.840, 0.966] | 1.000 | 1.57 |
| 2 | adoption tolerance 4 cm | 0.832 [0.758, 0.898] | 0.647 [0.430, 0.809] | 0.784 | 0.067 [0.000, 0.333] | 0.930 [0.860, 0.985] | 1.000 | 1.13 |

1. **Without the candidate-aware views,** the look-alike or no-body doubts land on their own body less often: 0.768 to 0.739 in scene 1 and 0.745 to 0.549 in scene 2 (family only). The S tier alone keeps scene 1's look-alike or no-body precision (0.768) and lowers scene 2's to 0.686. Over all doubts it gives 0.793 and 0.846 against the primary's 0.799 and 0.853.
2. **The close A views adopt little:** A-C and A-C2 adopt 21 of 685 doubts and 12 of 279 (derived).
3. **The adoption tolerance moves the views used more than the precision.** At 2 cm the first view resolves (agrees within the tolerance) 0.310 and 0.412 of the look-alike or no-body doubts, and the mean views used rise to 1.77 and 1.57. At 4 cm it resolves 0.901 and 0.784. All-doubts precision is 0.780 and 0.832 at 2 cm, and 0.804 and 0.832 at 4 cm.
4. **No variant reaches either bar in either scene:** none puts 0.80 of the look-alike or no-body doubts on their own body (the highest is 0.796, scene 1 at 4 cm), and none puts 0.90 of all doubts there (the highest is 0.853, scene 2's primary).
5. **The S-tier-only variant disturbs one control:** its control kept-rate is 0.984 in scene 1 (1 of 62 turned wrong, derived).

**By prompt** (primary rule):

| scene | prompt | doubts | adopted estimate on its own body [95% CI] | adopted off its own body (derived) | first view taken alone | mean views used | agreed with: Molmo / text / view |
|---|---|---|---|---|---|---|---|
| 1 | alphabet soup | 316 | 0.832 [0.785, 0.878] | 53 | 0.835 | 1.16 | 278 / 29 / 9 |
| 1 | cream cheese box | 69 | 1.000 [1.000, 1.000] | 0 | 1.000 | 1.00 | 58 / 11 / 0 |
| 1 | tomato sauce | 300 | 0.717 [0.637, 0.798] | 85 | 0.843 | 1.17 | 234 / 58 / 8 |
| 2 | alphabet soup | 46 | 0.826 [0.750, 0.909] | 8 | 0.761 | 1.46 | 39 / 5 / 2 |
| 2 | butter | 43 | 0.791 [0.555, 0.956] | 9 | 0.860 | 1.28 | 36 / 7 / 0 |
| 2 | cream cheese box | 1 | 1.000 [1.000, 1.000] | 0 | 1.000 | 1.00 | 1 / 0 / 0 |
| 2 | ketchup | 80 | 1.000 [1.000, 1.000] | 0 | 0.988 | 1.01 | 78 / 2 / 0 |
| 2 | milk | 33 | 1.000 [1.000, 1.000] | 0 | 1.000 | 1.00 | 33 / 0 / 0 |
| 2 | orange juice | 29 | 1.000 [1.000, 1.000] | 0 | 0.793 | 1.21 | 24 / 0 / 5 |
| 2 | tomato sauce | 47 | 0.489 [0.250, 0.714] | 24 | 0.702 | 1.30 | 41 / 4 / 2 |

The wrong resolutions (derived, the table's "off its own body" column) are "tomato sauce" (85 of 300 in scene 1, 24 of 47 in scene 2), "alphabet soup" (53 of 316, 8 of 46) and "butter" (9 of 43). The ketchup, milk, orange juice and cream cheese box doubts all end on their own body: 143 doubts in scene 2 and 69 in scene 1 (derived).

**Cost of an observation** (a projection, not a measurement; report `cost`):

| scene | view records per observed object | mean views used (resolved doubts) | mean Molmo latency per view request | mean grounding wall time per view (SAM3 text call and Molmo) | allowance per view (render pair, reachability) | projected time per resolved doubt | projected per state (derived) | false alarms' share of the views used (derived) |
|---|---|---|---|---|---|---|---|---|
| 1 | 10.24 | 1.15 | 0.790 s | 1.793 s | 0.5 s | 2.64 s | 5.4 s | 0.60 |
| 2 | 9.42 | 1.19 | 0.800 s | 1.790 s | 0.5 s | 2.73 s | 5.3 s | 0.71 |

- **The projection** is the mean views used times the sum of the per-view grounding wall time and a stated 0.5 s allowance for the render pair and the reachability check. The allowance was not measured.
- **The views used** in the mean are over the resolved doubts, which here are all of them.
- **Per state** (derived): the projection times the doubts (2.04 per state in scene 1, 1.94 in scene 2), giving 5.4 s and 5.3 s.
- **The false alarms' share** is the own-body doubts' views over all doubts' views (derived: 473 of 789 and 238 of 333).
- **What it leaves out:** the motion to the viewpoint and back (Section 7).

## 4. Reachability and the value of availability

A view is available when the IK finds a hand pose for the viewing camera whose configuration is collision-free against the planning state.

- **The IK** tries rolls of 0, +-45, +-90 and 180 degrees about the viewing axis, and accepts a position error under 6 mm and an angle error under 4 degrees within the joint limits.
- **The planning state** holds H's estimates for the working objects and the layout's poses for the others.
- **Order:** availability is decided before the truth check.
- **The placeholder** for a failed estimate (the true pose) never entered, because no H home estimate failed (Section 2).

The view records count every observed object, doubts and controls.

Scene 1:

| view | tier | records | IK ok | free against the planning state, given IK ok | available [95% CI] | collides in truth, given available | no IK solution (derived) | IK ok, not free (derived) |
|---|---|---|---|---|---|---|---|---|
| A-S | S | 747 | 0.776 | 1.000 | 0.776 [0.721, 0.831] | 0.000 (n 580) | 167 | 0 |
| A-S2 | S | 747 | 0.930 | 1.000 | 0.930 [0.890, 0.963] | 0.000 (n 695) | 52 | 0 |
| A-C | C | 747 | 0.969 | 0.989 | 0.959 [0.934, 0.980] | 0.000 (n 716) | 23 | 8 |
| A-C2 | C | 747 | 1.000 | 1.000 | 1.000 [1.000, 1.000] | 0.000 (n 747) | 0 | 0 |
| S180 | S | 605 | 0.830 | 0.996 | 0.826 [0.774, 0.878] | 0.000 (n 500) | 103 | 2 |
| S90 | S | 747 | 1.000 | 1.000 | 1.000 [1.000, 1.000] | 0.000 (n 747) | 0 | 0 |
| S-90 | S | 747 | 1.000 | 1.000 | 1.000 [1.000, 1.000] | 0.000 (n 747) | 0 | 0 |
| S0 | S | 605 | 0.810 | 1.000 | 0.810 [0.745, 0.864] | 0.000 (n 490) | 115 | 0 |
| C180 | C | 605 | 0.993 | 0.997 | 0.990 [0.977, 0.998] | 0.000 (n 599) | 4 | 2 |
| C0 | C | 605 | 1.000 | 1.000 | 1.000 [1.000, 1.000] | 0.000 (n 605) | 0 | 0 |
| Ctop | C | 747 | 1.000 | 1.000 | 1.000 [1.000, 1.000] | 0.000 (n 747) | 0 | 0 |

Scene 2:

| view | tier | records | IK ok | free against the planning state, given IK ok | available [95% CI] | collides in truth, given available | no IK solution (derived) | IK ok, not free (derived) |
|---|---|---|---|---|---|---|---|---|
| A-S | S | 309 | 0.744 | 1.000 | 0.744 [0.638, 0.838] | 0.000 (n 230) | 79 | 0 |
| A-S2 | S | 309 | 0.851 | 1.000 | 0.851 [0.792, 0.911] | 0.000 (n 263) | 46 | 0 |
| A-C | C | 309 | 0.997 | 1.000 | 0.997 [0.990, 1.000] | 0.013 [0.000, 0.037] (n 308; 4 records, derived) | 1 | 0 |
| A-C2 | C | 309 | 1.000 | 1.000 | 1.000 [1.000, 1.000] | 0.000 (n 309) | 0 | 0 |
| S180 | S | 187 | 0.738 | 1.000 | 0.738 [0.622, 0.839] | 0.000 (n 138) | 49 | 0 |
| S90 | S | 309 | 1.000 | 1.000 | 1.000 [1.000, 1.000] | 0.000 (n 309) | 0 | 0 |
| S-90 | S | 309 | 1.000 | 1.000 | 1.000 [1.000, 1.000] | 0.000 (n 309) | 0 | 0 |
| S0 | S | 187 | 0.749 | 1.000 | 0.749 [0.585, 0.881] | 0.000 (n 140) | 47 | 0 |
| C180 | C | 187 | 1.000 | 1.000 | 1.000 [1.000, 1.000] | 0.037 [0.000, 0.081] (n 187; 7 records, derived) | 0 | 0 |
| C0 | C | 187 | 1.000 | 1.000 | 1.000 [1.000, 1.000] | 0.011 [0.000, 0.041] (n 187; 2 records, derived) | 0 | 0 |
| Ctop | C | 309 | 1.000 | 1.000 | 1.000 [1.000, 1.000] | 0.000 (n 309) | 0 | 0 |

**Unavailability is mostly an IK matter** (derived; the two right-hand derived columns above):

- In scene 2, every IK-reachable record was also free against the planning state, so all 222 hypothetical records lack an IK solution.
- In scene 1, 464 of the 476 unavailable records lack one. The other 12 have a solution that collides with the planning state: 8 A-C, 2 S180 and 2 C180.

What the available views see:

- "On its own body" is the view's single-view estimate, over the available records that have one.
- "Agrees" is the adoption rule's test against the stored home candidates (a record without an estimate agrees with nothing).
- Molmo's "none" rate is over all of a view's records, available or not.

Scene 1:

| view | single-view estimate on its own body, when available [95% CI] (n) | agrees with a home candidate, when available [95% CI] | Molmo "none" (all records) | adopting view, primary rule, all doubts |
|---|---|---|---|---|
| A-S | 0.779 [0.733, 0.825] (n 580) | 0.847 [0.807, 0.885] | 0.090 | 442 |
| A-S2 | 0.812 [0.770, 0.851] (n 695) | 0.889 [0.850, 0.921] | 0.052 | 222 |
| A-C | 0.683 [0.629, 0.732] (n 714) | 0.758 [0.719, 0.797] | 0.268 | 15 |
| A-C2 | 0.788 [0.738, 0.832] (n 747) | 0.896 [0.859, 0.929] | 0.100 | 6 |
| S180 | 0.722 [0.648, 0.789] (n 500) | 0.770 [0.734, 0.807] | 0.078 | 0 |
| S90 | 0.614 [0.571, 0.656] (n 747) | 0.859 [0.827, 0.893] | 0.037 | 0 |
| S-90 | 0.772 [0.725, 0.819] (n 747) | 0.893 [0.859, 0.919] | 0.094 | 0 |
| S0 | 0.582 [0.503, 0.650] (n 490) | 0.949 [0.922, 0.971] | 0.281 | 0 |
| C180 | 0.608 [0.542, 0.672] (n 599) | 0.564 [0.508, 0.618] | 0.203 | 0 |
| C0 | 0.623 [0.549, 0.703] (n 605) | 0.962 [0.936, 0.980] | 0.304 | 0 |
| Ctop | 0.248 [0.210, 0.279] (n 747) | 0.723 [0.671, 0.772] | 0.687 | 0 |

Scene 2:

| view | single-view estimate on its own body, when available [95% CI] (n) | agrees with a home candidate, when available [95% CI] | Molmo "none" (all records) | adopting view, primary rule, all doubts |
|---|---|---|---|---|
| A-S | 0.839 [0.764, 0.901] (n 230) | 0.870 [0.812, 0.926] | 0.097 | 181 |
| A-S2 | 0.810 [0.730, 0.891] (n 263) | 0.928 [0.879, 0.964] | 0.039 | 80 |
| A-C | 0.790 [0.711, 0.865] (n 305) | 0.808 [0.738, 0.867] | 0.259 | 11 |
| A-C2 | 0.822 [0.750, 0.893] (n 309) | 0.893 [0.832, 0.941] | 0.146 | 1 |
| S180 | 0.717 [0.582, 0.840] (n 138) | 0.754 [0.632, 0.862] | 0.182 | 0 |
| S90 | 0.809 [0.759, 0.861] (n 309) | 0.861 [0.807, 0.913] | 0.068 | 5 |
| S-90 | 0.825 [0.746, 0.903] (n 309) | 0.922 [0.875, 0.968] | 0.052 | 1 |
| S0 | 0.821 [0.718, 0.909] (n 140) | 0.936 [0.886, 0.973] | 0.032 | 0 |
| C180 | 0.663 [0.535, 0.790] (n 187) | 0.786 [0.694, 0.869] | 0.305 | 0 |
| C0 | 0.797 [0.676, 0.896] (n 187) | 0.882 [0.794, 0.949] | 0.070 | 0 |
| Ctop | 0.586 [0.504, 0.674] (n 309) | 0.735 [0.650, 0.812] | 0.521 | 0 |

By tier (D-4's two quantities):

| scene | S-tier records | S tier available and free in truth [95% CI] | S tier unavailable (derived) | C-tier records | C tier available (derived) | C tier collides in truth, given available [95% CI] | C-tier truth collisions (derived) |
|---|---|---|---|---|---|---|---|
| 1 | 4198 | 0.895 [0.883, 0.908] | 439 | 3451 | 3414 | 0.000 [0.000, 0.000] | 0 |
| 2 | 1610 | 0.863 [0.841, 0.884] | 221 | 1301 | 1300 | 0.010 [0.002, 0.021] | 13 |

The truth collisions of scene 2's available C-tier configurations, by the five most frequent colliding body pairs of each view (a pair counted once per record; each record contributes at most its first five contacts, in MuJoCo's order):

- scene 2, A-C: `gripper0_finger2_collision|ketchup_1_g10` 3, `gripper0_finger2_collision|ketchup_1_g4` 3, `gripper0_finger2_collision|ketchup_1_g5` 3, `gripper0_finger2_collision|ketchup_1_g8` 3, `gripper0_finger2_collision|ketchup_1_g9` 3
- scene 2, C180: `gripper0_finger1_collision|ketchup_1_g4` 3, `gripper0_finger1_collision|ketchup_1_g8` 3, `gripper0_finger1_collision|ketchup_1_g9` 2, `gripper0_finger1_pad_collision|ketchup_1_g4` 2, `gripper0_finger2_collision|ketchup_1_g2` 2
- scene 2, C0: `gripper0_hand_collision|orange_juice_1_g3` 2, `gripper0_hand_collision|orange_juice_1_g4` 2

By the state's clearance band (the layout's target clearance: blocked below 0, tight 0 to 2 cm, near 2 to 6 cm, free 6 cm and above). The report's band availability is record-weighted over doubts and controls and over 7- and 11-record objects. The unavailable share is weighted per doubt over the triggered doubts only.

| scene | band (target clearance) | availability, record-weighted (doubts and controls) | unavailable share of a doubt's records, doubt-weighted (triggered doubts) | doubts |
|---|---|---|---|---|
| 1 | blocked | 0.937 | 0.066 | 310 |
| 1 | tight | 0.942 | 0.058 | 140 |
| 1 | near | 0.943 | 0.056 | 154 |
| 1 | free | 0.924 | 0.078 | 81 |
| 2 | blocked | 0.933 | 0.066 | 36 |
| 2 | tight | 0.934 | 0.065 | 82 |
| 2 | near | 0.919 | 0.077 | 102 |
| 2 | free | 0.913 | 0.083 | 59 |

By crowding (other bodies within 10 cm of the doubt's true position, the basket excluded):

| scene | other bodies within 10 cm of the doubt (truth) | unavailable share of a doubt's records, doubt-weighted | doubts |
|---|---|---|---|
| 1 | 0 | 0.062 | 446 |
| 1 | 1 | 0.069 | 203 |
| 1 | 2 | 0.054 | 36 |
| 2 | 0 | 0.075 | 111 |
| 2 | 1 | 0.072 | 136 |
| 2 | 2 | 0.073 | 32 |

**Value of availability.** The report takes the doubts the primary rule leaves unresolved or resolves off their own body. For each it re-runs the rule with every view treated as available, and counts the doubts it then resolves through a view the arm could not take, and of those the ones that land on their own body:

| scene | doubts unresolved or resolved off their own body | resolved through a view the arm could not take, with every view treated as available | of them on the own body | of them still off the own body (derived) |
|---|---|---|---|---|
| 1 | 138 | 34 | 12 | 22 |
| 2 | 41 | 11 | 4 | 7 |

- **The hypothetical frames' caveat:** these resolutions rest on frames with the arm at home, no fingers in the frame and the image upright, which differ from what the arm would have seen (Section 7, items 2 and 3).
- **Only gains are counted:** the table counts what such a view would gain among the wrong resolutions. It does not count the right resolutions that an earlier, unavailable view would have changed.
- **No doubt is unresolved,** so the 138 and the 41 are all doubts resolved off their own body.

Reading of the tables:

1. **The S tier misses D-4's bar in both scenes.** It is available and free in truth in 0.895 [0.883, 0.908] of its records in scene 1 and 0.863 [0.841, 0.884] in scene 2.
   - **The lateral views are always available:** S90 and S-90 at 1.000.
   - **Unavailability sits in the viewing directions:** the robot side (A-S 0.776 and 0.744, S180 0.826 and 0.738) and the agentview's side (S0 0.810 and 0.749). The mirrored A-S2 is available in 0.930 and 0.851.
   - **The C tier is nearly always available:** at least 0.959 per view.
2. **Planning the close views on doubtful estimates rarely collides in truth here.** The C tier never collided in scene 1. In scene 2, 13 of its 1300 available configurations did (0.010 [0.002, 0.021]; A-C 4, C180 7, C0 2; the counts derived). The most frequent colliding pairs are the fingers against the ketchup bottle's geoms (A-C, C180) and the hand against the orange juice carton's (C0); the report lists only each view's five most frequent pairs. No S-tier configuration collided in truth in either scene.
3. **Unavailability does not concentrate by band or crowding.** A doubt's unavailable share is 0.056 to 0.078 across the bands in scene 1 and 0.065 to 0.083 in scene 2, highest in the free band in both. Across crowding it is 0.054 to 0.069 and 0.072 to 0.075.
4. **Making every view available would turn few wrong resolutions right.** Of the 138 and 41 wrong resolutions, it would have changed 34 and 11 to an adoption through an unavailable view, and made 12 and 4 of them right (with the caveat above).
5. **Agreement with the home candidates and being right are different properties of a view.**
   - **Agreeing is not being right.** In scene 1, S0 and C0, the views from the agentview's side, agree with a home candidate in 0.949 and 0.962 of their available records, and their estimates are on the own body in only 0.582 and 0.623.
   - **The population matters for any comparison.** S0's and C0's records exist only for the observed objects with two or more candidates (605 in scene 1, 187 in scene 2), as do S180's and C180's. On that population the robot-side S180 is on the own body in 0.722 and C180 in 0.608: S0 is right less often than S180 (point estimates; the intervals touch), and C0 about as often as C180. The A views cover all observed objects, and for a single-candidate object A-S2 and A-C2 are the S0 and C0 poses themselves, so they are not compared with S0 and C0 here.
   - **The records named S0 and C0 adopt no doubt** under the primary rule (adopting count 0 in both scenes), but their poses do. Taken as A-S2 by single-candidate doubts, the S0 pose adopted 24 doubts in scene 1 and 13 in scene 2, 0 and 4 of them wrongly; taken as A-C2, the C0 pose adopted 5 and 0, none wrongly. The S180 pose, taken as A-S, adopted 48 and 74, 0 and 2 of them wrongly, and the C180 pose, as A-C, 3 and 5, none wrongly (all from the rows).
   - **In scene 2** S0 agrees most often (0.936) and its estimates are on the own body in 0.821, against S180's 0.717; C0's are in 0.797, against C180's 0.663.
   - **The top-down view Ctop** is right least often in both scenes (0.248 and 0.586) and has the highest Molmo "none" rate (0.687 and 0.521). The C tier's "none" rates run from 0.100 to 0.687 in scene 1 and from 0.070 to 0.521 in scene 2, the S tier's from 0.037 to 0.281 and from 0.032 to 0.182.

## 5. Verdicts

From the report's `verdicts`. Each clause fails closed, and no clause had a missing value.

| criterion | clause | bar (pre-declared) | scene 1 | scene 2 | clause |
|---|---|---|---|---|---|
| D-1 trigger | primary rule's recall on off-body home estimates | at least 0.70 | 0.993 pass | 1.000 pass | pass |
|  | primary rule's trigger rate | at most 0.40 | 0.680 **fail** | 0.646 **fail** | **fails** |
| D-2 look-alikes | look-alike or no-body doubts resolved | at least 0.50 | 1.000 pass | 1.000 pass | pass |
|  | resolved ones on their own body | at least 0.80 | 0.768 **fail** | 0.745 **fail** | **fails** |
|  | share of the resolutions made by the first view taken | at least 0.60 | 0.845 pass | 0.667 pass | pass |
| D-3 trust | all resolved doubts on their own body | at least 0.90 | 0.799 **fail** | 0.853 **fail** | **fails** |
|  | controls' own-body home estimates kept on their own body | at least 0.95 | 1.000 pass | 1.000 pass | pass |
| D-4 reachability | S-tier pairs available and collision-free in truth | at least 0.90 | 0.895 **fail** | 0.863 **fail** | **fails** |
|  | C-tier pairs available that collide in truth | at most 0.05 | 0.000 pass | 0.010 pass | pass |
| **verdicts** | D-1, D-2, D-3, D-4 (report `verdicts`) |  |  |  | **all four False** |

| pre-declared expectation (written before the runs) | what happened |
| --- | --- |
| D-2 is the sub-project's claim. | **Fails** on precision in both scenes (0.768 and 0.745 against 0.80). Its resolution clause (1.000 in both) and its first-view clause (0.845 and 0.667 against 0.60) pass. |
| D-3 is expected to fail in scene 1. The tomato sauce's semantic disagreement with the ketchup fixture fires W in most of its rows, and every view's Molmo answer is expected to agree on the ketchup. | **Fails in both scenes** (0.799 and 0.853 against 0.90); the controls clause passes (1.000 and 1.000). In scene 1 the tomato sauce fires the primary trigger in 0.893 of its rows (the report does not split W by prompt). Its 135 semantic doubts end on their own body in 0.511 (69, derived), so the views did not all agree on the ketchup. Scene 2's 15 semantic doubts end on their own body in 0.067 (1 of 15, derived). Without the semantic doubts, precision would be 0.869 in scene 1 (478 of 550) and 0.898 in scene 2 (237 of 264), both still below 0.90 (derived). |
| D-1 is uncertain. | **Fails** on the trigger rate (0.680 and 0.646 against at most 0.40); the recall clause passes (0.993 and 1.000 against 0.70). |
| D-4 is uncertain. | **Fails** on the S tier's availability (0.895 and 0.863 against 0.90); the C tier's truth collisions pass (0.000 and 0.010 against at most 0.05). |

## 6. Reading

1. **The trigger fires on nearly all the errors and on many right estimates** (Section 2).
   - **Recall:** 0.993 in scene 1 and 1.000 in scene 2. Its three checks are a within-view flag (W: Molmo's point in a text instance other than the top-scored one, or no point), the two cameras' agreement (X) and the working objects' separation (D). In these scenes nearly every off-body home estimate fires one of them.
   - **Misses:** an error fires none of the checks when both groundings and both cameras agree on it, or when only one camera has an estimate (X needs both). The two misses are cream cheese boxes on no body in scene 1; the report does not say which case they are.
   - **False alarms:** the within-view flag W alone fires on 0.429 and 0.478 of the right estimates, and the two cameras' single-view centres lie more than 3 cm apart on 0.354 and 0.148 of them.
   - **Per prompt:** the false-alarm rate is highest where off-body estimates are most common: scene 2's tomato sauce 0.952 and alphabet soup 0.875, scene 1's alphabet soup 0.915 and tomato sauce 0.801 (derived). The rarely-wrong ketchup, butter, milk and orange juice give 178 of scene 2's 213 false alarms because they hold 305 of its 366 right estimates; their rate, 0.584, is the scene's 0.582 (derived).
   - **Scope:** these rates hold for these two scenes, their prompts and the pre-declared thresholds.
2. **The false alarms cost views, seconds and some right estimates** (Section 3).
   - **Share of the doubts:** 408 of 685 in scene 1 and 213 of 279 in scene 2, taking 0.60 and 0.71 of the views the subtask would use (derived).
   - **Time:** at the projection's 2.29 s per view (derived: 1.793 + 0.5 and 1.790 + 0.5) they would take 3.2 s and 3.8 s per state (derived).
   - **Harm:** observing them put 39 of 408 and 14 of 213 right home estimates off their body (derived from the own-body precision 0.904 and 0.934). The controls, right estimates that did not fire, were all kept (62 of 62 and 30 of 30, derived).
   - **Reading, scene 1 only:** there the right estimates that fire the trigger are not like the right ones that do not. If each control were kept independently with the false alarms' probability of 0.904, all 62 would be kept with probability about 0.002 (derived: 0.904^62).
   - **Scene 2 cannot tell:** 30 of 30 is compatible with the false alarms' 0.934 (0.934^30, about 0.13, derived), so its sample cannot separate the two rates. The controls' [1.000, 1.000] intervals are the bootstrap's degenerate case for a sample without a failure.
   - **D-1's bar:** at the same recall, a trigger rate of 0.40 would allow at most 126 false alarms in scene 1 and 106 in scene 2 (derived: 403 - 277 and 172 - 66), against the 408 and 213 measured.
3. **The hybrid grounding is not a better home estimate than the better of its parts** (Section 2's table).
   - **Scene 1:** H puts 0.723 on the own body, against T's 0.734 and P2x's 0.715. It trades T's look-alike landings (214 to 80) for the semantic one (0 to 135).
   - **Scene 2:** H scores 0.847 against T's 0.706 and P2x's 0.856.
   - **What H adds is the trigger's W:** its within-view flags come from the calls H makes anyway, and W alone catches 0.943 and 0.924 of the off-body estimates.
4. **One move resolves most doubts, in the sense that the views agree: the first view taken resolves 0.855 and 0.864 of them.**
   - **Doubts:** the mean views used is 1.15 and 1.19, and A-S or A-S2 adopts in 664 of 685 and 261 of 279 (derived).
   - **D-2's look-alike or no-body doubts:** the first view resolves 0.845 and 0.667, above D-2's 0.60.
   - **What needs more views:** scene 2's look-alike and no-body doubts, at 0.680 and 0.654 for the first view, up to 5 views and a mean of 1.53.
   - **The candidate-aware views matter for look-alikes:** without them scene 2's look-alike or no-body precision falls from 0.745 to 0.549 (Section 3, variants).
   - **The close tier adds little over all doubts and more on scene 2's look-alikes:** without it (S tier only) the all-doubts precision loses about 0.006 and 0.007 (0.799 to 0.793 and 0.853 to 0.846: 4 and 2 doubts, derived), while scene 2's look-alike or no-body precision falls from 0.745 to 0.686.
5. **The one-move claim's limit is precision: the views' agreement is often a shared error.**
   - **The bars:** the look-alike or no-body doubts end on their own body in 0.768 and 0.745 (D-2 wants 0.80), all doubts in 0.799 and 0.853 (D-3 wants 0.90). The rule always finds an agreement, so it never abstains.
   - **Scene 2's semantic doubts** are the clearest shared error: 14 of the 15 were adopted off their own body (derived), every adoption agreeing with a "home Molmo" candidate (15 / 0 / 0).
   - **One reading, an interpretation the report cannot test:** the view is grounded by H again, and in scene 2 Molmo's semantic confusion did not change with the viewpoint. The "home Molmo" label is H's chosen estimate, which is the top text instance where Molmo answered "none".
   - **Scene 1's semantic doubts** did better than expected: 69 of 135 ended on their own body (derived), and 48 of the 135 adoptions agreed with the text's home candidate. The scene-2 reading does not carry over to them.
   - **The own-body doubts that observation turned wrong** (39 and 14, derived) show that the rule can replace a right merged estimate: the agreeing pair's mean lands off the body although the home estimate was on it. The report does not say whether such a pair agreed on another body or its mean fell beyond 30 mm.
   - **Agreement is not correctness view by view either:** in scene 1, S0 agrees with a home candidate in 0.949 of its available records and is right in 0.582, C0 in 0.962 and 0.623; on the same objects S180 and C180 are right in 0.722 and 0.608 (Section 4, point 5). The records named S0 and C0 adopt no doubt; the S0 pose, taken as A-S2 by single-candidate doubts, adopted 24 and 13, 0 and 4 of them wrongly (from the rows).
   - **Scope:** what "the views agree" is worth here is 0.799 and 0.853 over all doubts, for these scenes, prompts and the 3 cm rule. No tested variant reaches 0.90.
6. **Applied to the doubts, the subtask still moves the scenes' own-body share up** (Section 3, derived).
   - **The arithmetic:** with each doubt's adopted estimate in place of its home estimate, 0.861 of scene 1's working objects and 0.905 of scene 2's would be on their own body. That is above every home condition (best 0.734 and 0.856): 178 and 39 off-body estimates fixed, 39 and 14 right ones broken.
   - **What it is not:** this is arithmetic on measured adoptions, not a measurement of the loop. The adopted estimate is a planar centre judged by the 30 mm landing; a grasp would need a box fitted to the agreeing views.
7. **The scene takes away little of the observe capability, and a planner that knows availability would add little in these scenes** (Section 4).
   - **What the scene takes:** the S tier is available and free in truth in 0.895 and 0.863 of its records, equal to its availability here because no S-tier configuration collided in truth, and in scene 2 all unavailability comes from the IK. It sits in the viewing directions (the robot's side, the agentview's side), not in crowded or blocked states.
   - **What availability would add:** making every view available would have turned 12 of 138 and 4 of 41 wrong resolutions right, with the hypothetical frames' caveat. The other wrong resolutions are agreements that the available views reached.
   - **What the close views risk:** 13 truth collisions (derived) in 1300 available C-tier configurations in scene 2 and none in scene 1. The most frequent colliding pairs are with the ketchup and the orange juice.
8. **An observation costs about one view: 2.6 to 2.7 s projected** (Section 3, cost).
   - **Calls per view:** one Molmo request (0.790 and 0.800 s mean latency) and one SAM3 text call; H's point-prompt fallback (a point in no text instance) never fired in these runs (Section 1). The grounding of one view camera takes 1.793 and 1.790 s together. A render pair and a reachability check come on top (the projection's 0.5 s allowance).
   - **Per state:** with 1.15 and 1.19 views per resolved doubt, the projection is 2.64 and 2.73 s per doubt, and 5.4 and 5.3 s per state at the measured trigger rates (derived).
   - **Not included:** the motion to the viewpoint, which stage 2 must add.
   - **The measurement's own cost** was 58.5 and 53.3 s per state, because it renders and grounds every view of every observed object (10.24 and 9.42 records per observed object).

## 7. Limitations and deviations

1. **No motion.** The arm is posed at the accepted configuration; no path from home is planned, no settling is simulated, and no motion time is measured. The time cost is a projection (Section 3). The home views are the ones captured at home before any move.
2. **The hypothetical frames are not the wrist camera's.** The unavailable records (476 in scene 1, 222 in scene 2; Section 1) are rendered through a world camera at the nominal pose: arm at home, no fingers in the frame, image up along world up. The real wrist frames show the fingers in the lower part of the frame, which in the C tier may occlude part of the object, and they are rotated by the roll the IK accepted. The value of availability (Section 4) rests on the hypothetical frames.
3. **The roll of the rendered view.** A real wrist frame is rendered at the first roll whose IK solution was accepted and free (0, +-45, +-90, 180 degrees about the viewing axis), so its image up is not world up unless that roll is 0. The rows record the roll (`reach.roll_deg`), but the report does not separate its effect on Molmo and SAM3.
4. **The planning state.** Availability is checked against a planning state built from H's estimates for the working objects, as the harness builds one: planar position and box yaw from the estimate, height and tilt from the truth. A wrong estimate therefore misplaces a working object's collision proxy in the plane only. A failed estimate would keep the true pose as a placeholder; none occurred (Section 2). Likewise, the D flag and the family views' centre use H's merged centre and fall back to T's when H failed. The pre-declaration's D says "merged H estimate", and the design names the fallback for the family centre only. No H estimate failed in either scene, so the fallback had no effect.
5. **The adoption rule's weaknesses, as the data show them.**
   - It never abstains: with up to four home candidates and a pool that grows with each view, some view always agreed (resolved 1.000 in every block, Section 3).
   - Two wrong answers can agree: in scene 2, 14 of the 15 semantic doubts (derived) were adopted off their own body, each agreeing with a "home Molmo" candidate (Section 6, point 5). A view can also agree with an earlier observed view (17 and 9 adoptions, Section 3).
   - An agreement between two answers of the same grounding need not be independent evidence (an interpretation). View by view, agreeing and being right differ: in scene 1, S0 agrees with a home candidate in 0.949 of its available records and is right in 0.582 (Section 4, point 5).
   - It can replace a right estimate with a wrong one: 39 and 14 own-body doubts (derived).
   - The "agreed with" label records the candidate's first source, so a candidate on which Molmo and the text coincide reads "home Molmo".
6. **The trigger's per-check split is scene-wide only.** The report gives each check's rates per scene and only the primary rule per prompt, so the false alarms' causes by prompt are not in it (Section 2).
7. **One layout set per scene.** Each scene's states come from one layout set (`transfer_v2`, `transfer_scene2`), so a difference between the scenes cannot be assigned to the objects in view or to the layouts. Scene 2 has 24 parents (Section 1), and its per-kind and per-prompt CIs are wide, e.g. the semantic doubts' 0.067 [0.000, 0.333] on 15.
8. **Molmo is not bit-reproducible** even with one client (Section 1, item 3). Each scene was run once, and a rerun would not match row for row.
9. **Molmo's server flags are not ASPIRE's** but the grounding comparison's, because ASPIRE's run out of memory on the shared card (the grounding results, Section 7, item 2). Each request carries one image and decoding is greedy, so the answers should not depend on these sizes; they were not compared with a server on ASPIRE's flags.
10. **The smoke ran before the pre-declaration was frozen, and two rules changed between them:** the mirrored A views with D-2's "first view taken" wording, and the pose-twin rule (Section 1, items 1 and 2).
11. **The control sample has no off-body home estimate** (Section 1, item 4). How often the views' agreement confirms a wrong estimate that did not fire the trigger is therefore not measured.
12. **The report's quantities carry these definitions:**
    - `reachability.by_band` is record-weighted over doubts and controls.
    - `views_used` counts all rows of a block, while `views_used_mean` counts the resolved ones; here every row is resolved.
    - `cost.observation_time_s_per_resolved_doubt` is a projection with an unmeasured 0.5 s allowance.
    - The per-view tables are keyed by record name, so a single-candidate object's family twins count under the A names.
    - The report markdown's "Molmo wall time per view" (`cost.molmo_wall_mean_s`) is the whole grounding time of one view camera: SAM3's text call and Molmo's answer, and a point-prompt call when one is needed. It is not Molmo's time alone; Molmo's own latency is `cost.molmo_latency_mean_s`.
    - The value of availability counts only gains among the wrong resolutions.
    - The colliding pairs are counted over truncated lists: each record contributes at most its first five contacts, in MuJoCo's order (`observe._pairs`), so the pair frequencies are not full contact counts.
13. **Single-view centres.** The trigger's X and the adoption rule compare single-view centres, each fitted to one camera's cloud. The 3 cm tolerance is the pre-declared one; 2 and 4 cm are reported (Sections 2 and 3).
14. **The frames are MuJoCo renders** of LIBERO's textured meshes, at 800 x 512 and, for Molmo, 1600 x 1024. Real images are out of the design's scope (its Section 7).
15. **The analysis code is not hashed.** Its review fix round finished during scene 2's run, and a rerun reproduces the report byte for byte (Section 1, Code).
16. **The pose twins are an approximation.**
    - **What differs:** for a single-candidate object the A views look at the candidate's single-view centre, while the family poses they stand in for would look at H's merged centre.
    - **How far apart** (from the rows): the two centres are a median 1.7 mm and at most 2.7 cm apart in the plane in scene 1, and a median 5.7 mm and at most 2.0 cm in scene 2, where 30 of the 122 single-candidate objects (a quarter) are more than 1 cm apart. In the smoke runs' rows the twin camera positions were 1.5 to 9.9 mm apart (1.5 to 7.7 mm in `observe_smoke2c`).
    - **Effect:** the offsets are small against the 0.22 and 0.35 m viewing distances and below the 3 cm agreement tolerance, which, however, applies to estimate differences rather than to pose offsets; the approximation is not expected to change a conclusion of this document (an interpretation: the twin family poses were never rendered, so it was not tested).
17. **The crowding count deviates from the design.** The design counts the working objects within 10 cm of the object in doubt. The report counts the other working objects and the parked graspable objects within 10 cm, the basket (the only fixture) excluded (`observe_stats.value_of_availability`); on every doubt this equals the count over the working objects alone, because no parked object was ever within 10 cm (from the rows). The crowding table's label (Section 4) says what was counted.
18. **Not every rate has a CI.** The design asks for CIs on every rate.
    - **Bare in the report:** the per-prompt trigger rates and recalls, the per-view IK-ok and Molmo "none" rates, the availability by band, and the unavailable shares by band and crowding.
    - **Bare in this document only:** to keep the tables narrow, it prints as points some rates whose CIs are in `observe_report.json`. These are the per-view free-against-planning rate, the resolved fractions (all 1.000), the first-view shares per prompt and per variant, and the control kept-rates per variant. The derived rates have no CI either.
19. **Nothing else was met during the runs:** no invalid state, no Traceback, no Molmo error or garbled answer (Section 1).
