# Kitchen drawer probe package: results

Gate-by-gate results (D19) of the kitchen drawer probe package pre-declared in [capability-drawer-probe-predeclaration.md](capability-drawer-probe-predeclaration.md) and designed in [capability-drawer-probe-design.md](capability-drawer-probe-design.md). Written by Agent B; each section is dated and written when that gate's figures were read. Ledger `.superpowers/sdd/2026-10-09-drawer/progress.md`; analysis scripts `analyze_k0.py`, `analyze_ev1.py` in that workspace (system `python3 -I`, read-only). Code: new modules `pilot/cap_pilot/kitchen/` and the drivers `pilot/scripts/run_drawer_{g0,k0,ev1}.py` (the frozen v1.1 modules unchanged; `meta.json` of every run pins the hashes and the pre-declaration's sha1). All runs on the CPU through `pilot/run.sh` with an EGL context on GPU 0; no SAM3 so far. Every number depends on the simulator conveniences P1–P6 (true geometry for planning; success by stage checks and by the simulator's joint value in the evaluation blocks; the cabinet pose read from the simulator; the drawer value entering the planner is the truth in the known-geometry gates and W2's estimate in the probe).

## 0. Summary (updated per gate)

- **G0 (2026-10-09 17:44): passed.** The infrastructure works; **only the top drawer is in the family** (middle and bottom handles are unreachable for this gripper). Nothing in G0 is a result; its figures are not used.
- **K0 (2026-10-09 18:00): passed.** Agreement of the non-ambiguous verdicts with LIBERO's criterion 74 / 74 (open) and 100 / 100 (close); ambiguous 0.187 / 0.000; W2 within 1 mm (exact depth); W1 biased by 5 mm.
- **E-V1:** pending.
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

## 3. E-V1, known geometry

Pending.

## 4. Probe

Pending.
