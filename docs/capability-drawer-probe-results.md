# Kitchen drawer probe package: results

Gate-by-gate results (D19) of the kitchen drawer probe package pre-declared in [capability-drawer-probe-predeclaration.md](capability-drawer-probe-predeclaration.md) and designed in [capability-drawer-probe-design.md](capability-drawer-probe-design.md). Written by Agent B; each section is dated and written when that gate's figures were read. Ledger `.superpowers/sdd/2026-10-09-drawer/progress.md`; analysis scripts `analyze_k0.py`, `analyze_ev1.py` in that workspace (system `python3 -I`, read-only). Code: new modules `pilot/cap_pilot/kitchen/` and the drivers `pilot/scripts/run_drawer_{g0,k0,ev1}.py` (the frozen v1.1 modules unchanged; `meta.json` of every run pins the hashes and the pre-declaration's sha1). All runs on the CPU through `pilot/run.sh` with an EGL context on GPU 0; no SAM3 so far. Every number depends on the simulator conveniences P1–P6 (true geometry for planning; success by stage checks and by the simulator's joint value in the evaluation blocks; the cabinet pose read from the simulator; the drawer value entering the planner is the truth in the known-geometry gates and W2's estimate in the probe).

## 0. Summary (updated per gate)

- **G0 (2026-10-09 17:44): passed.** The infrastructure works; **only the top drawer is in the family** (middle and bottom handles are unreachable for this gripper). Nothing in G0 is a result; its figures are not used.
- **K0 (2026-10-09 18:00): passed.** Agreement of the non-ambiguous verdicts with LIBERO's criterion 74 / 74 (open) and 100 / 100 (close); ambiguous 0.187 / 0.000; W2 within 1 mm (exact depth); W1 biased by 5 mm.
- **E-V1 (2026-10-09 18:18, frozen chain): gate as pre-declared fails on open (0.722, the hidden object riding in the drawer counted as a side effect; 0.917 without that) and on place_in (0.564: 53 blocked-grasp refusals, 19 drops onto the hidden object); close 1.000.** Every executed open, close and empty-drawer placement succeeded. **Findings: the sweep side effect does not exist on the top drawer (no object is tall enough); the hidden-contents effect is total (0 / 19 placements rest when H is present).** The amended chain (E-V1b, Section 3b; a different draw of layouts, see Amendment 2) removes the blocked-grasp refusals (53 → 6); every executed placement into an empty drawer succeeded in both runs (192 / 192) and every blind drop onto a hidden object failed (0 / 74).
- **Probe:** pending.

## 1. G0, the infrastructure gate (2026-10-09 17:41–17:44 CDT; `outputs/pilot/drawer_g0_smoke/`)

| check | result | criterion |
|---|---|---|
| G0-1 scene | our BDDL loads; the cabinet at (−0.0009, −0.2986, 0.905), yaw π, inside its init region; table top 0.900; robot base (−0.66, 0, 0.912); the top cavity 0.061 m tall | runs; cabinet inside the region |
| G0-2 kinematics | pyroki FK against MuJoCo at 20 configurations: 0.50 mm, 0.10°; horizontal-hand IK at the handles 4 of 4 | ≤ 1 mm, ≤ 1° |
| G0-3 articulated world | 49 configurations around the handles: 0 false negatives, 1 false positive | 0 false negatives |
| G0-4 joints | write / read round trip and region motion 1e-18 | 1e-6 |
| G0-5 reach | top 20 / 20 (horizontal hand, pitch 0); middle 0 / 20; bottom 0 / 20 | ≥ 18 / 20 per level |
| G0-6 smoke | 3 generated states: open, place_in, close all executed; verdicts open / closed; W2 within 1 mm of the truth | executes end to end |
| G0-7 reach grid | 146 of 289 grid points graspable (flat box, 5 cm grid) → R | — |
| G0-7b temporary placements | 18.3 candidates of 24, 15.5 valid, over 20 sweep-blocked states (bimodal) | the "≤ 8 of 24" proposal was not met; recorded |

**What G0 found that changes the family.** (1) The middle and bottom handles cannot be grasped: the fingers are 2.6 cm thick, the bars 7 cm apart, and the bottom bar 4.6 cm above the table; the family runs on the top drawer only (K0 100 + 100; E-V1 180 states). (2) A flat box cannot be lowered to the drawer floor (the hand is 20 cm long along its closing axis, the cavity 15 cm deep): `place_in` is a drop-in from 7.5 cm above the floor; it landed inside and resting in 3 of 3 smoke states. (3) The planner must move the drawer's contents with the drawer and treat objects in the hand's approach corridor as blockers. (4) W1 under-reads a pull by about 5 mm (the drawer coasts after the hand stops); W2 reads the opening within 1 mm. Details in the design notes Section 11 and the ledger.

## 2. K0, label-free verdict agreement (2026-10-09 17:50–18:00 CDT; `outputs/pilot/drawer_k0_top/`, 610 s on the CPU, EGL on GPU 0) **[B report]**

**Gate K0 passes** on both skills: every non-ambiguous verdict agreed with LIBERO's criterion, the ambiguous share stayed under 0.2, and W2 read the opening within 1 mm.

| | open (n 91) | close (n 100) | gate |
|---|---|---|---|
| agreement of the non-ambiguous verdicts with the truth criterion | 74 of 74 = 1.000 [0.951, 1.000] | 100 of 100 = 1.000 [0.964, 1.000] | ≥ 0.9 |
| ambiguous verdicts | 17 of 91 = 0.187 [0.113, 0.282] | 0 of 100 = 0.000 [0.000, 0.036] | ≤ 0.2 |
| W2 after the skill, abs. error: median / 90th pct / max (m) | 0.0006 / 0.0007 / 0.0007 | 0.0006 / 0.0006 / 0.0006 | median ≤ 0.005, p90 ≤ 0.01 |
| W1, abs. error: median / 90th pct / max (m) | 0.0051 / 0.0057 / 0.0067 | 0.0026 / 0.0027 / 0.1691 | reported |
| each witness alone against the criterion | W1 0.989, W2 1.000 | W1 1.000, W2 1.000 | reported |
| executor's own success; stalls; slips | 0.868; 0; 0 | 1.000; 0; 0 | reported |
| side effects (any object moved > 5 cm, toppled or off the table) | 0 | 0 | reported |

Confusion of the non-ambiguous open verdicts: 41 open / truly open, 33 not-open / truly not open, 0 errors either way; close: 100 closed / truly closed, 0 errors. The ambiguity is where the design put it: of the 22 opens commanded near the threshold (−0.145 or −0.135, which the executor reaches within 1–2 mm), 17 were ambiguous, all because W2 fell inside the pre-declared ±1 cm band around −0.14; the 43 full and 26 partial opens had no ambiguous verdict. Nine of the 100 open states were invalid (the layout did not settle) and are left out; 12 open states ended without motion because the open plan was refused (below), which the pre-declared W1 definition reads as a displacement of 0 (the driver had stored them as undefined, hence 29 ambiguous verdicts as recorded; the analysis applies the definition and reports both).

**What the witnesses are worth.** W2 (depth registration to the known cabinet model, P5) is sub-millimetre from every camera after a skill: wrist 0.19 mm median, sideview 0.75 mm, agentview 0.61 mm (open set). One failure mode appeared in the readings taken *before* a close with the drawer fully open: in 1 of 100 states the two elevated cameras (sideview, agentview) put the modal depth at the cabinet's face instead of the open drawer's front (the open drawer exposes horizontal surfaces inside the panel's height band), the wrist camera was right, and the median of three followed the two wrong cameras (error 0.167 m; agentview's 90th percentile in the open set, 0.167, is the same case seen from the other skill's "before" reading). The verdict of that state was still correct because W1 is anchored on W2's reading before the motion and the final W2 was right. W1 (the hand's displacement along the axis while engaged, from the robot's own kinematics) is biased: it reads 5.1 mm less opening than the truth after a pull (the joint controller settles within 0.01 rad of the last waypoint and the drawer coasts the rest) and 2.6 mm more after a push; the bias is consistent (90th percentile 5.7 / 2.7 mm), so it is the kind of quantity a tool-reliability entry can learn, and alone it would have judged 0.989 of the opens correctly.

**Planner refusals.** The 12 opens without motion are the states whose initial drawer value lay in [+0.004, +0.005] (the pre-declared q₀ ∈ [−0.01, 0.005] includes a drawer pushed slightly past flush): the top bar then sits 5 mm closer to the panels than the middle bar, and the lower finger passes the middle bar at 4.1–4.3 mm, under the frozen world's 5 mm safety margin, so the plan was refused (replayed in `scratchpad/kitchen/k0_fail_replay.py`; the colliding pair is the middle bar and finger 2 at waypoint 12 of 13 of the approach). This is a conservative planning decision on known geometry, not an execution failure; the verdicts for those states ("not open") were right. The nine invalid states were settle failures of the layout (an object did not come to rest), not of the skills.

**Reading.** The label-free post-condition "drawer open / closed" can be judged by the two witnesses with no error on the non-ambiguous verdicts and 19 % ambiguity concentrated at the threshold by construction; W2 carries the precision, W1 adds an independent sign check with a 5 mm bias. P6 (visual verification ≤ 1 cm) is met with a large margin — on exact simulator depth, which is the privilege the probe's SAM3 part will test. The W2 failure mode with an open drawer seen from above is noted for the probe's perception-in-loop part (a candidate amendment: exclude points below the panel's bottom edge plus 1 cm, or weight the wrist camera).

## 3. E-V1, known geometry (frozen chain run 2026-10-09 18:00–18:18 CDT; `outputs/pilot/drawer_ev1_top/`, 180 states, 1051 s on the CPU, EGL on GPU 0) **[B report]**

**Gate reading as pre-declared (the frozen chain, the literal side-effect clause): open 130 / 180 = 0.722 FAIL (threshold 0.8), close 93 / 93 = 1.000 PASS (0.9), place_in 93 / 165 = 0.564 FAIL (0.8).** Read with the drawer's contents excluded from the side-effect clause (the hidden object rides with the drawer, which the literal clause counts as a displacement): open 165 / 180 = 0.917 PASS; the other two unchanged. Open is above the 0.6 kill line on either reading, so the probe is not killed by E-V1; what the failures are made of decides what the probe can measure.

| skill | attempted | executor's own success | truth success, literal clause | truth success, contents excluded | gate |
|---|---|---|---|---|---|
| open(top, −0.15) | 180 | 165 (0.917) | 130 (0.722) [0.651, 0.786] | 165 (0.917) [0.866, 0.953] | ≥ 0.8 |
| place_in(X, top) | 165 | 93 (0.564) | 93 (0.564) [0.484, 0.641] | 93 (0.564) | ≥ 0.8 |
| close(top) | 93 | 93 (1.000) | 93 (1.000) [0.961, 1.000] | 93 (1.000) | ≥ 0.9 |
| relocate (corridor rule) | 20 | 18 (0.900) | — | — | reported |
| task (X in the drawer, closed, no side effect) | 180 | — | 93 (0.517) [0.441, 0.592] | same (the driver's task clause already excluded the contents) | reported |

The executor's own verdict and the truth never disagreed (0 cases of "executor ok, truth fails" and 0 of the reverse, for every skill). Chains: 90 states ran open → place_in → close straight through, 69 stopped at place_in, 15 at open; 20 states invoked the corridor rule (18 relocations succeeded, the retried open then succeeded in 6 and failed again in 14). Wall time 5.8 s per state; 24.8 simulated seconds per state (open 8.4 s, close 15.3 s).

**What the failures are.**
- **Open (15 failures, all plan refusals):** no collision-free approach to the handle because objects stand in the hand's corridor or on the arm's path; the corridor rule moved the nearest corridor object in 20 states and that freed the approach in 6. No executed open failed; no stall or slip. The 35 "side effects" of the literal clause are all the hidden object (the only object inside the drawer) travelling 15 cm with the drawer; no object on the counter moved.
- **place_in (72 failures): 53 plan refusals and 19 drops onto the hidden object.** The refusals are X's own grasp blocked by a neighbour (44 of 52 blocked-band states, 5 of 49 near, 3 of 39 free, 1 of 25 tight) — the preparation the living-room agent performs and the frozen chain does not contain (Amendment 1, E-V1b below). The 19 drops are every executed place in a state with a hidden object: **with H present, 0 of 19 executed placements rest on the drawer floor (the box lands on H, 1.8 cm higher, outside the pre-declared resting tolerance of 1.5 cm); without H, 93 of 93 executed placements succeeded.** The hidden-contents effect designed into the family is therefore total on known geometry: P(place fails | H) = 35 / 35 (counting refusals) or 19 / 19 (executed), against 37 / 130 (all refusals) or 0 / 93 (executed) without H.
- **Close:** 93 / 93, all in states without a hidden object (the chain never reached close with H present).

**The sweep side effect does not exist on the top drawer.** The sweep rule never fired: the smallest three-dimensional clearance between the opening drawer and any object over the 180 states was 2.3 cm (the drawer's underside is at z 1.056 and the tallest object, the ketchup bottle, tops out at 1.046; the wine bottle of other LIBERO kitchen tasks at 1.057 would graze it), so the 54 states whose O1 lies in the planar sweep zone, 18 of them in the "blocked" band, have no drawer–object collision. The design's second content source (A-0025 (4), D17 "副作用") is empty for the top drawer with these objects: an object in front of the top drawer is in the way of the hand, not of the drawer. The only side effects a kitchen probe can measure here are the hand's, under perception noise.

**Witnesses, for the record (not gated here):** W2 after an open within 0.6 mm (median) / 0.6 mm (p90) of the truth, after a close 0.6 / 0.6 mm, available in every state before and after each skill; W1 biased by −5.4 / +2.5 mm as in K0. 70 of the 180 open verdicts were ambiguous: 15 plan refusals stored as undefined W1 (the pre-declared definition gives 0 and the verdict "not open"), and 55 because W2 read the opening inside the pre-declared ±1 cm band around the −0.14 criterion — the chain commands −0.15, only 1 cm beyond the criterion, and the executor stops between −0.148 and −0.151. K0's full opens were commanded to −0.155 and had no ambiguous verdict; a probe that wants unambiguous verdicts should command −0.155 (a candidate amendment for Section 6).

**Reading.** The hand-written skills work on known geometry when they are allowed to run: every executed open and close succeeded (165 / 165, 93 / 93) and every executed placement into an empty drawer succeeded (93 / 93). The gate as frozen fails on two counts that are not executor failures: the literal side-effect clause counts the drawer's own contents, and the chain has no preparation step for X's blocked grasp. The amended chain (E-V1b) is reported below. The drop-in placement onto a hidden object fails every time — the hidden-contents effect is the strongest content in the family; the sweep side effect is absent.

### 3b. E-V1b, the amended chain (Amendment 1: the reactive neighbour rule; run 2026-10-09 18:20–18:44 CDT; `outputs/pilot/drawer_ev1b_top/`, 180 states, 1428 s) **[B report]**

**Caveat first (Amendment 2):** E-V1b ran on a different draw of 60 layouts from the same generator, not on the frozen run's layouts (the generator's per-parent seed used Python's process-salted string hash; 0 of 60 layouts are identical, and 22 of its 60 layouts carry a hidden object against 12 in the frozen run). The two runs are two samples of the family under two chains, compared as such; the generator is fixed and the probe will reuse the frozen run's `layouts.json`.

| skill | attempted | executor's own success | truth success, literal clause | truth success, contents excluded | gate |
|---|---|---|---|---|---|
| open(top, −0.15) | 180 | 160 (0.889) | 105 (0.583) [0.508, 0.656] | 154 (0.856) [0.796, 0.903] | ≥ 0.8 |
| place_in(X, top) | 160 | 99 (0.619) | 99 (0.619) [0.539, 0.694] | 99 (0.619) | ≥ 0.8 |
| close(top) | 99 | 99 (1.000) | 99 (1.000) [0.963, 1.000] | 99 (1.000) | ≥ 0.9 |
| relocate (31 corridor, 25 neighbour, 6 sweep) | 62 | 62 (1.000) | — | — | reported |
| task | 180 | — | 99 (0.550) [0.474, 0.624] | same | reported |

**What changed with the rule.** The grasp refusals of place_in fell from 53 of 165 to 6 of 160: in 25 states the planner found no grasp for X, the nearest neighbour was relocated (25 of 25 relocations succeeded) and the placement then went through. Every executed placement into an empty drawer again succeeded (99 of 99). The remaining failures of place_in are all the hidden object: **0 of 55 executed placements rest on the floor when H is present** (the box lands on H), the same total effect as in the frozen run (0 of 19). With the pre-declared resting criterion the gate still fails (0.619); if "inside the drawer's region, on top of whatever is there" counted as placed, place_in would be 154 of 160 = 0.963 — reported as a sensitivity, not as the gate. The 20 open refusals are corridor and arm-path blockers as before (31 corridor relocations, 6 of them freeing the approach); the sweep rule fired in 6 states (a ketchup bottle within the 2 cm margin under the drawer's path, 1 cm of real clearance) and the relocations succeeded. Side effects on the counter: none in either run; the literal clause's 49 "violations" are the hidden object riding in the drawer.

**Reading of E-V1 as a whole.** On known geometry the drawer skills themselves do not fail: 325 of 325 executed opens and 192 of 192 executed closes across the two runs, and 192 of 192 placements into an empty drawer. The gate as frozen fails on open because its side-effect clause counts the drawer's contents, and on place_in because the family's hidden object defeats a blind drop-in every time; both are properties of the pre-declared clauses and of the family, not of the executor. The kill line (open < 0.6) is not reached on either reading. The two sources of task-memory content the family was designed to carry are now measured on known geometry: **hidden information is total** (0 of 74 blind placements onto a hidden object rest; 192 of 192 without one), **the sweep side effect is empty** (no object is tall enough to be in the top drawer's way), and sequential arrival (sub-probe (d)) is not yet measured. The probe can measure the hand's side effects and the planner's residuals under noise and perception; it cannot measure the drawer's sweep on this fixture.

## 4. Probe

Pending.
