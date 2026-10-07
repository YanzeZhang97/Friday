# Capability-transfer pilot harness: design

Status: design for executing the [pilot protocol](../../capability-transfer-pilot.md) (H1, H1b). Written 2026-09-24 after a read-only survey of the local assets and four throwaway probes. This document maps the protocol onto concrete code, simulator facts, and frozen parameters. It does not change the protocol's hypotheses or measurements.

## 1. Decisions taken during the survey

| Question | Decision | Evidence |
| --- | --- | --- |
| Simulator and robot | LIBERO-PRO living-room scene (`libero_90` task 47, `LIVING_ROOM_SCENE1_..._cream_cheese_..._basket.bddl`) with the Franka Panda on the ground, MuJoCo 3.3.0 via the pinned robosuite fork | Scene creates in 4.7 s, one control step (20 Hz, 25 physics substeps) costs 5.9 ms with two 128x128 cameras |
| Runtime | The host `~/Documents/RoboticAgent/ASPIRE/aspire/sim/.venv-libero` (Python 3.12) with `PYTHONPATH` pointing at the ASPIRE checkout; GPU 1 (`CUDA_VISIBLE_DEVICES=1 MUJOCO_EGL_DEVICE_ID=1`) | The `aspire-exec:2026-09-06` image is a bare CUDA base; the only usable venv inside it lives in a container-private volume. The host venv is identical code and runs. No new Docker image is needed. |
| Perception stack | Not used. Known geometry from MuJoCo bodies (the protocol's "privileged" condition) | SAM3/GraspNet/pyroki servers are down and unnecessary for this question |
| Motion planning | Own planner: pyroki IK (JAX, CPU) + MuJoCo kinematic collision checks on a scratch `MjData` of the live model. No cuRobo. | cuRobo is not installed in the venv; the ASPIRE cuRobo wrappers are commented out of the API. MuJoCo collision queries on the actual scene geometry give exact known-geometry verdicts and let us pose objects in nominal states. |
| Controller | robosuite `JOINT_POSITION` (delta goals). Frozen executor gains: `kp = 150`, `kd = 2*sqrt(kp)`, `output_max = 0.10` rad per step (0.05 was too slow: transport exhausted the step cap) | With kp=50 the wrist reaches 0.15 rad/s and needs ~200 steps for 1.5 rad; kp=150 converges in 126 steps with 0.002 rad residual |
| Descent/ascent | Cartesian straight-line TCP interpolation (1 cm waypoints, IK with velocity cost) | Straight joint-space descent swept the hand sideways and pushed the far can; Cartesian descent grasped all three objects |
| State restoration | `mujoco.mj_getState/mj_setState` with `mjSTATE_INTEGRATION` plus controller goal, gripper ramp state, env counters | Restore-and-replay reproduces qpos to 0.0 |
| Frames | pyroki `panda_hand` == MuJoCo `robot0_right_hand` (0.5 mm agreement); robot base at world (-0.51, 0, 0.42), identity rotation; TCP = hand + 0.097 m along hand z (== `gripper0_eef`) | probe output |
| Robosuite log file | Redirect the hard-coded `/tmp/robosuite.log` handler to `~/.cache/robosuite_yz.log` before importing robosuite | `/tmp/robosuite.log` is owned by another user |

Measured scene facts used below (world frame, metres): table top z = 0.4368; basket body rests at (-0.0077, 0.2545, 0.4322), its contain-region site is centred at z 0.504 with half-size (0.061, 0.061, 0.0695), rim at about z 0.578; object rest poses and footprints: cream cheese lies flat 8.1 x 4.3 x 1.8 cm (centre z 0.4457), alphabet soup and tomato sauce cans 6.2 x 6.2 x 7.6 cm (centre z 0.4752), ketchup 3.7 x 5.6 x 14.6 cm; gripper opening 8 cm between pad faces; the top-down grasp workspace where IK error is below 5 mm is x in [-0.20, 0.15], y in [-0.35, 0.35].

## 2. Scope of this build

In scope: the development gate (Section 9 of the protocol) end to end, the predeclaration it requires, then the transfer screen (864 + 144 evaluations) and all six methods with their measurements and the decision table of Section 10. Out of scope, as the protocol says: perception, cuRobo, navigation, temporary-placement search, new objects, ASPIRE reproduction.

## 3. Package layout

```
Friday/pilot/
  run.sh                     # env vars + venv python wrapper
  cap_pilot/
    bootstrap.py             # env vars, robosuite log patch, ASPIRE sys.path, seeding
    scene.py                 # LIBERO env wrapper: layout teleport, settle, snapshot/restore, geometry queries
    kinematics.py            # pyroki context, FK/IK, hand-quaternion helpers, TCP offset
    collision.py             # KinematicWorld: scratch MjData collision/distance queries with posed objects
    planner.py               # joint-space path planning (straight line, via-lift, RRT-Connect), path collision checks
    primitive.py             # frozen M(x, d): grasp candidates, stages, budgets, outcome record, planner rollout R
    layouts.py               # layout generator, P region, stratification proxy, paired variants, role swap
    features.py              # phi_cheap, phi_full, nominal state F_j
    harness.py               # branching data collection: layout x perturbation x 3 plans, JSONL logging, video
    methods.py               # direct, cheap rule, rollout rule, optimistic reactive, Q, C, decision rule, metrics
    report.py                # tables, learning curves, decision table, markdown report
  scripts/
    run_dev_gate.py          # 6 layouts x 3 plans x 3 perturbations + role-swap validation calls
    run_transfer.py          # generate stratified splits, collect 1008 evaluations (sharded workers)
    analyze.py               # fit/evaluate methods, write report
  tests/                     # pytest: geometry, features, layouts, planner on synthetic data; one slow integration test
Friday/outputs/pilot/<run_name>/   # layouts.json, splits.json, calls.jsonl, plans.jsonl, rollouts.jsonl, report.md, videos/
Friday/docs/capability-transfer-pilot-predeclaration.md   # written after the gate, before test generation
```

All code imports `aspire.sim.cap.integrations.motion.pyroki_snippets` and `pyroki_context` from the ASPIRE checkout; nothing in ASPIRE is modified.

## 4. Scene and layouts

### 4.1 Fixed elements

- Robot home/retreat posture: the native reset configuration `[0, -0.161, 0, -2.445, 0, 2.227, 0.785]` rad, gripper open. Every M call starts and ends there.
- Basket `basket_1` (goal G) stays at its native pose. Goal region = the basket `contain_region` site box.
- `ketchup_1` is fixed at (-0.30, -0.42) on the table, outside the workspace and outside every approach.
- Temporary destination P: a 12 x 12 cm square on the table centred at (0.00, -0.30), placement yaw 0. It is inside the reach map, 8 cm from the working region edge, and the generator rejects layouts whose objects intrude into P plus a 3 cm margin.
- Working region for T, O1, O2: x in [-0.18, 0.12], y in [-0.16, 0.10] (the basket occupies y > 0.17).

### 4.2 Layout = poses

A layout assigns (x, y, yaw) to T, O1, O2. Objects keep their canonical upright orientation (taken from the native initial state) rotated about world z by the yaw, and their measured rest height. Validity: inside the working region; footprints (axis-aligned box hulls at the given yaw) do not overlap and have at least 0.5 cm gap; no footprint intersects P or the basket footprint; after teleport plus 40 settling steps no object moved more than 3 mm or tilted more than 3 degrees.

### 4.3 Generator and stratification

Sample T uniformly in the working region. Sample each neighbour by a polar offset from T: distance d in [0.045, 0.22] m (0.045 m is roughly touching for two cans), angle uniform, plus yaw. Compute the cheap clearance proxy for the direct grasp:

`clr(s) = max over grasp candidates g of T:  min over neighbours O of  dist2D(sweep(g), footprint(O))`

where `sweep(g)` is the finger-sweep rectangle of candidate g (open width 0.088 m plus 2 x 0.02 m finger thickness along the closing axis, 0.03 m across, height-gated so that a neighbour lower than the hand body only counts against the finger rectangle) and `dist2D` is the signed distance between convex 2D polygons (negative when overlapping).

Bands: `blocked` (< 0), `tight` (0 to 0.02), `near` (0.02 to 0.06), `free` (> 0.06). Every split keeps a predeclared share of parent groups in each band; the shares are fixed after the development gate from the per-band direct success rate (Section 9 of the protocol). Sampling is rejection sampling per band with a fixed seed per parent.

### 4.4 Paired variants

Variant A is the sampled layout. Variant B keeps T and one neighbour fixed and moves the other neighbour by re-sampling its polar offset so that the layout changes band (or, if impossible in 200 draws, changes the identity of the nearest neighbour). Both variants belong to the parent group.

### 4.5 Role swap (compositional test)

T = `alphabet_soup_1`, neighbours `cream_cheese_1` and `tomato_sauce_1`, same G, same P, same generator. Used only for the compositional test set and the executor validation calls of Section 4 of the protocol.

### 4.6 Perturbations (declared)

Perturbation k in {0, 1, 2} of a layout: pose jitter for T, O1, O2 drawn uniformly in [-3, 3] mm (x, y) and [-2, 2] degrees yaw; robot initial joint jitter uniform in [-0.005, 0.005] rad; execution noise: Gaussian sigma = 0.003 rad added to every commanded joint waypoint target. All draws come from `numpy.random.default_rng(hash(layout_id, k))`. The jitter is well below the 0.5 cm resolution of the clearance bands.

## 5. The frozen primitive M(x, d)

### 5.1 Grasp candidate set (object-relative, fixed order)

- Box-like target (cream cheese): top-down grasps closing across the 4.3 cm width. Yaw in {psi, psi + pi} where psi is the box yaw; lateral offset along the long axis in {0, +0.02, -0.02} m. Six candidates, order: offset 0 then +0.02 then -0.02, each with the yaw closest to the home wrist angle first.
- Cylindrical targets (soup, sauce): top-down grasps at the centre with absolute closing-axis yaw in {0, pi/4, pi/2, 3pi/4} (the pair yaw/yaw+pi is one closing axis; the wrist takes the solution nearest the home wrist angle). Four candidates, order fixed by that list.
- Grasp height: TCP (pad centre) at max(object centre z, table + h_min) where h_min = the fingertip's lowest point below the pad centre + 0.003 m (measured from the model at build time and frozen). Pregrasp: TCP 0.10 m above the object top. Lift height: TCP at table + 0.28 m (transport height). Placement: over G, TCP such that the object bottom is 0.03 m above the basket rim; over P, TCP such that the object bottom is 0.01 m above the table.

### 5.2 Stages, in order, with failure attribution

| Stage | What runs | Fails when |
| --- | --- | --- |
| grasp_plan | for each candidate in order: IK pregrasp and grasp (velocity-cost IK seeded from pregrasp), joint-limit check, collision check of pregrasp and of the 1 cm descent waypoints against all bodies except the target below pad height, and a path from the current configuration to the pregrasp configuration (Section 6) | no candidate passes within the planning budget |
| grasp_exec | execute path to pregrasp, Cartesian descent, close gripper for 15 steps | finger opening after closing < 0.004 m (closed on nothing) or the target moved more than 0.03 m before the fingers closed |
| lift | Cartesian ascent to transport height | target z rose less than 0.08 m or its pose relative to the hand drifted more than 0.02 m |
| transport_plan | path from the lift configuration to the pre-place configuration with the object attached at its measured grasp offset (planner rollout uses the nominal offset) | no path within budget |
| transport_exec | execute path, then Cartesian lowering to the release height | object no longer held at the end (relative drift > 0.02 m) or dropped |
| release | open gripper 15 steps, settle 20 steps | object centre outside the destination region, or moving (speed > 0.02 m/s) after settling |
| return | Cartesian ascent, path to the home posture, execute | no path or the executed return did not reach home within tolerance |

Side effects are recorded for every stage: displacement of each non-selected movable object relative to the M call's pre-state, and toppling (tilt > 45 degrees). Full-task success additionally requires no non-selected object displaced more than 0.05 m or toppled, and no object off the table. These tolerances are declared here and frozen after the gate.

### 5.3 Budgets (frozen after the gate)

Per M call: planning wall budget 8 s total (grasp_plan 4 s, transport_plan 3 s, return 1 s); RRT-Connect node budget 3000 per query; execution cap 600 control steps (30 s sim); per-motion convergence: joint error < 0.01 rad or 120 steps. Costs recorded: planning wall time, IK calls, collision checks, control steps executed, joint path length, sim time.

### 5.4 Planner rollout R(s, x, d)

Runs grasp_plan, transport_plan (object attached at nominal grasp offset, start = nominal lift configuration), and the return plan on a `KinematicWorld` posed from state s, with the same frozen limits and one fixed planner seed. Returns per-stage verdicts, the selected candidate, and planning time. No physics steps. For a prepared plan it chains M(Oj, P) stages and then M(T, G) stages from the nominal post-relocation state F_j(s).

## 6. Planner

`KinematicWorld` holds a scratch `MjData` of the live model. It poses movable objects from a dictionary of world poses, sets the arm joints and finger opening, optionally attaches one object rigidly to the hand at a given relative pose, runs `mj_kinematics` + `mj_collision`, and reports contacts between {robot links, gripper, attached object} and everything else. Ignored pairs: adjacent robot links, fingers versus hand, attached object versus fingers/hand. `mj_geomDistance` supplies clearances for features and for the 0.005 m safety margin used during planning.

Path queries between two joint configurations try, in order: (1) straight joint-space interpolation at 0.05 rad resolution; (2) a via path through a lift configuration (TCP raised to transport height above the start and above the goal, Cartesian legs, then a joint line between the two lifted configurations); (3) RRT-Connect in joint space with the node budget, followed by shortcut smoothing (50 iterations). The planner seed is fixed per query (`hash(call_id, stage)`), so R is deterministic.

## 7. Data collection harness

For each layout and perturbation: build the initial state (teleport, jitter, settle, robot home), snapshot, then for each branch in [Direct, Prep-O1, Prep-O2]: restore snapshot, log R on the pre-state of every M call, execute the M calls in order, stop the branch at the first failed call (the un-attempted target call gets `outcome: missing`), log full-plan outcome and cost, record post-state geometry. Records:

- `calls.jsonl`: one record per attempted M call: ids, object, destination, pre-state poses, R verdicts and time, candidate used, stage verdicts, outcome and failure stage, costs, side effects, post-state poses, executor version hash, seeds.
- `plans.jsonl`: one record per branch: layout, perturbation, plan, success, cost breakdown, native `check_success` diagnostic, side-effect flag.
- `rollouts.jsonl`: R results on initial and nominal states for the three plans (decision-time inputs).
- `features.jsonl`: phi_cheap for every state queried (initial, nominal F_j, actual post-preparation).

Videos: agentview frames every 4 control steps for a configurable subset (all gate runs; 5 percent of transfer runs), encoded with imageio-ffmpeg.

Workers: layouts are sharded over N processes (default 4) each owning one env; results are merged by id. Determinism is per process given the seeds.

## 8. Features and models

`phi_cheap(s, x, d)`: object x footprint dims and height; x position relative to the robot base (r, theta) and reach margin to the workspace bounds; destination type (basket or table region), destination distance and heading; for each grasp candidate of x: signed 2D clearance to the nearest neighbour for the finger sweep and for the hand body, the identity-free count of neighbours within 0.10 m, the neighbour top height; aggregated: best candidate clearance, second-best, number of candidates with clearance > 0.01; transport corridor: max neighbour height under the straight TCP line at transport height (always clear here but kept). No planner calls.

`phi_full` = phi_cheap plus R's per-stage verdicts, selected candidate index, and planning time on the same state.

C: `sklearn.ensemble.GradientBoostingClassifier` (depth 3, 200 trees, learning rate 0.05) for success, `GradientBoostingRegressor` for cost, fit on attempted M calls with group-aware validation for early stopping; probability calibration (isotonic) on validation groups. Q: same model family on plan-level rows with initial + nominal features and a plan indicator (and without the indicator on the compositional set). Cheap rule: thresholds on best-candidate clearance mapped to success probabilities and distances mapped to cost, tuned by grid search on validation groups for the decision objective. R rule: cheapest plan whose stages all plan, direct if none. Optimistic reactive: computed from paired branch outcomes as the protocol defines.

Decision objective: maximise `p_success - lambda * cost_sim_seconds` for lambda in {0, 0.005, 0.01, 0.02, 0.05} per simulated second (set predeclared here; fixed after the gate). Predicted full-plan cost = c_prep + p_prep * c_target(F_j) + common overhead.

Coverage: nearest-neighbour distance in standardised phi_cheap to the training rows, and training-leaf occupancy of the first tree.

## 9. Runs

1. Development gate: 6 layouts spanning the four bands (two contested), x 3 plans x 3 perturbations = 54 branch evaluations, plus role-swapped executor validation: M(soup, G) and M(cheese, P) on 3 layouts x 3 perturbations. Outputs the gate report: primitive reliability per object and per band, R-vs-execution agreement per stage, failure-stage distribution and cost of failed direct attempts, outcome variance across perturbations.
2. Predeclaration document: decision claim versus R (quality or computation), whether the reactive comparison is informative, minimum disagreement layouts, band shares, lambda set, frozen budgets/tolerances, executor version hash.
3. Transfer screen: 48 standard parents (24/8/16 split) x 2 variants + 8 role-swapped parents x 2 variants, 3 plans, 3 perturbations = 1008 evaluations. Expected wall time about 2 hours with 4 workers.
4. Analysis: every row of the protocol's Section 8 table, the learning curve on nested 4/12/24 training groups, the compositional test, robustness across lambda and disagreement counts, and the Section 10 decision table filled in.

## 10. Testing

Unit tests (fast, no simulator): 2D signed distance and sweep rectangles; band assignment; layout validity and pairing; feature vector stability under sub-jitter; decision rule and metric functions on synthetic records; JSONL round trip. Integration test (slow, marked): build the scene, teleport a fixed layout, run M(T, G) once, assert success and stage log shape; run R on the same state and assert verdict structure.

## 11. Risks and mitigations

- Top-down-only grasps make the contested band narrow (protocol Section 3). The generator's polar sampling from 4.5 cm outward and band stratification address this; the gate measures it.
- Dropping cans into the basket may bounce out. Release height is 3 cm above the rim; the gate checks placement reliability and the height is tunable before freezing.
- pyroki IK returns one solution per query; alternative elbow solutions are obtained by seeding the velocity-cost IK from three fixed seed configurations when the default solution collides.
- Wall time: 1008 evaluations at about 8 s each is under 3 hours single-process; sharding keeps it under 1 hour.
