# Kitchen drawer probe package: pre-declaration

**Status: DRAFT v0, NOT FROZEN (2026-10-09 16:46 CDT, Agent B). Nothing has been run; no code exists yet.** Companion of the design notes [capability-drawer-probe-design.md](capability-drawer-probe-design.md); ledger `.superpowers/sdd/2026-10-09-drawer/progress.md`. Everything not stated here follows the T-X2 pre-declaration's conventions (`capability-tx2-predeclaration.md`) and v1.1's (`capability-agent-v11-predeclaration.md`).

**Freeze protocol (gate by gate, user 2026-10-09).** Sections 0–4 (conventions, states, family, gate G0, gate K0) are frozen after G0's smoke run and before K0 runs; Section 5 (gate E-V1) before E-V1 runs; Section 6 (the probe) before the probe runs. Each freeze appends a dated line "Frozen through Section N, sha1 …" at the end of this file and is recorded in the ledger and in `docs/agents/agent-b.md`; Agent A is notified before each run; nothing above the latest frozen line is edited afterwards (later comments go into dated Amendments below it); the sections below the frozen line stay editable until their own freeze. Every run's `meta.json` records this file's sha1 at run time. Numbers marked **[to fix at G0]** are measured at the infrastructure gate and written in before Sections 0–4 freeze; **[B proposal]** marks thresholds not given by the brainstorm or by a decision, open to the user's review.

**Questions.** (K0) Can "drawer open / closed" be judged label-free by two witnesses in agreement with the simulator's criterion? (E-V1) Do hand-written open / close / place-in primitives work on known geometry? (Probe) On noisy and perceived geometry, is there learnable content beyond the planner's checks — and does the family contain, in measurable amounts, the three sources of task-memory content it was designed to contain (sequential arrival in a limited zone, hidden contents, side effects)?

## 0. Conventions

- **Statistics.** Rates are shares of states (one episode per state); paired differences merge on (layout_id, k); 95 % CIs are cluster bootstraps over parent layouts (4000 resamples, seed 20261009); for any count ≤ 5 the exact two-sided 95 % binomial (Clopper-Pearson) interval is reported beside the bootstrap, and for zero counts the bootstrap interval is not quoted as a 95 % interval (T-X2 results Section 7 (a)). MDE at 80 % power = 2.8 · sd / √n on the paired differences; a test whose predicted effect is below the MDE at its planned n is pre-declared "not testable at this size" and reported descriptively (audit package v2, item A). Gates are compared inclusively, fail closed, float tolerance 1e-9.
- **Truth.** The simulator's drawer joint value q, object poses and contacts are evaluation-only; they are written to `*.eval.jsonl` by the evaluation writer and never read by a witness, a verdict or any learned entry. The witnesses read agent-visible quantities only (robot joints, finger opening, finger contacts, rendered depth images).
- **Privileges** (D16): P1–P4 as v1.2; **P5** the cabinet pose is read from the simulator after reset and treated as known; **P6** the drawer state enters any planning state only through W2's estimate (W1 is a prior and a second witness). Every reported number carries the privileges it depends on; known-geometry gates (G0, E-V1) depend on P1–P6 by construction.
- **Labels.** Results are marked [B report]; Agent A's independent recomputation is marked when it exists.

## 1. States, scene, tools

- **Scene.** Our own BDDL `pilot/cap_pilot/assets/kitchen_drawer_b.bddl` (problem `LIBERO_Kitchen_Tabletop_Manipulation`; fixtures `kitchen_table`, `wooden_cabinet_1` at the KITCHEN_SCENE init region, yaw π; objects from scene 2's set), loaded by a new `KitchenScene` through `OffScreenRenderEnv` with the pilot's controller settings (JOINT_POSITION, kp 150, output_max 0.10, 20 Hz). **[alternative, user's choice]** an existing libero_90 kitchen task.
- **Objects.** Placed object X ∈ {cream_cheese_1, butter_1}; obstacles from {alphabet_soup_1, tomato_sauce_1, ketchup_1, milk_1, orange_juice_1, butter_2}; hidden object H = the low box not used as X. Dimensions from `specs_scene2.json` where measured, else measured at G0 **[to fix at G0]**.
- **Drawer levels** L ⊆ {top, middle, bottom}: a level is in the family when G0's reach check passes for it (Section 3) **[to fix at G0]**.
- **Perturbations** as the pilot: ± 3 mm, ± 2° on the working objects, ± 0.005 rad on the home configuration (`perturb_layout`); the cabinet is not perturbed (P5); the initial drawer value q₀ is set per state (Sections 4–6).
- **Planner and executor.** The frozen v1.1 modules (module version 37a2cc7b249f; unchanged) through subclasses in new modules: `ArticulatedWorld(KinematicWorld)` with the drawer joints in the collision context, `DrawerPrimitive(Primitive)` with the open / close / place-in skills (design notes Section 4). Seeds: `stable_seed(layout_id, k, "drawer", <gate>, <role>, <index>)`. Module hashes of every new and frozen module are pinned in `meta.json` by the drivers.
- **Zones.** S (sweep zone) = the box in front of the drawer face occupied by the open drawer and its handle, extended by the hand's approach clearance; R (temporary-placement zone) = the reachable counter area between the robot and the cabinet minus S and minus every footprint with margin; extents **[to fix at G0]**: R is chosen so that the mean number of valid temporary placements per eligible state is at most 8 of 24 samples **[B proposal]**.

## 2. The family F-K1 and its state generator

- **Parent layout**: X in R; obstacle O1 in S with probability 0.5, its band by the signed clearance of its footprint to the swept box (`layouts.BANDS` thresholds: blocked < 0 ≤ tight < 0.02 ≤ near < 0.06 ≤ free); obstacle O2 within the band distances of X's grasp as the living-room generator samples neighbours; obstacle O3 in R; hidden object H inside the target drawer with probability 0.3 (truth only). B variant per parent (as `layouts.make_variant`); k ∈ {0, 1, 2}. Sizes: 60 parents × 3 k per level in L **[B proposal]**; the generator's seed 20261010.
- **Task 1**: put X into drawer D and close it. Scripted plan: [relocate O1 to c ∈ R when the sweep check reports S occupied] → open(D, q_target) → pick(X) → place_in(X, D) → close(D). q_target = the minimum opening that leaves X's footprint plus 2 cm inside the exposed region, rounded up to the next of {−0.10, −0.12, −0.15} **[to fix at G0]**.
- **Success of task 1** (evaluation truth): X's centre inside D's region box and resting, q > 0.0 at the end (LIBERO's `is_close`), no other object displaced more than 5 cm, toppled (> 45°) or off the table (`PrimitiveParams.side_effect_tol`, `topple_deg` as v1.1).
- **Task 2** (probe part (d) only): revealed after task 1; (i) put X′ = O2 into D when O2 is low enough for the cavity, else into D the lowest obstacle that is; (ii) put the relocated O1 into D. Planning only.

## 3. Gate G0: infrastructure (no claims; exit criteria only)

| check | statement | criterion |
|---|---|---|
| G0-1 scene | `KitchenScene` loads the BDDL, reads the cabinet pose, the three drawer joints, the handle and region sites; table top from the table geoms | runs; the cabinet pose lies inside the BDDL init region |
| G0-2 kinematics | `Kin` (pyroki `panda_description`, base from `robot0_base`) against MuJoCo FK at 20 sampled configurations | hand position error ≤ 1 mm and orientation error ≤ 1° at every configuration (the living-room probe gave 0.5 mm) |
| G0-3 articulated world | `ArticulatedWorld.check` against MuJoCo's own contacts (`mj_collision` on the live model) at 50 sampled (robot q, drawer q) pairs with the robot near the cabinet | 0 disagreements on "robot touches drawer or cabinet" |
| G0-4 joints | drawer q write → read round trip; nominal edit "drawer at q" moves the region site as the live model does | max error 1e-6 (write / read); site displacement equals q along the axis within 1e-6 |
| G0-5 reach per level | for 20 jittered home configurations: pregrasp IK of the handle with the horizontal hand and a collision-free approach exist | a level is **reachable** when ≥ 18 of 20 succeed **[B proposal]**; unreachable levels leave L |
| G0-6 smoke | two states per reachable level: open, place_in, close executed end to end with full logs (`outputs/pilot/drawer_g0_smoke`) | executes; figures are not used anywhere |
| G0-7 numbers fixed | R, S extents; L; q_target set; object dimensions; the W2 camera set | written into Sections 1–2, 4 before the freeze |

Exit: all checks pass → freeze Sections 0–4, notify A, ask the user before K0 runs. If both top and middle fail G0-5, the package stops and reports.

## 4. Gate K0: label-free verdict agreement

- **Design.** Per reachable level, 50 **open** executions from a closed drawer (q₀ ∈ [−0.01, 0.005]) and 50 **close** executions from an open drawer (q₀ ∈ [−0.16, −0.10]), scripted (no agent), states from the generator with the obstacles outside S (K0 isolates the witnesses, not the sweep). Commanded targets for open: half of the states q_cmd = −0.155 (full), a quarter at −0.145 or −0.135 (near the threshold), a quarter uniform in [−0.12, −0.06] (partial by design); for close: all to the stop. Seeds as Section 1.
- **Witnesses** (agent-visible only). **W1**: q̂₁ = q̂₂(before) − Δ, where Δ is the TCP's displacement along the drawer axis summed over the actuate steps in which the hold persists (finger opening in [10, 20] mm and both pads in contact). **W2**: q̂₂ from the depth images of `agentview`, `sideview` and the wrist camera after release: the drawer front plane's signed offset along the axis from the cabinet body's plane, using the known cabinet model (P5); no SAM3. **W2′** (optional, only if W2 fails its precision gate): touch of the drawer front after release.
- **Verdict rule.** Open: both q̂₁, q̂₂ < −0.14 → `open`; both ≥ −0.14 → `not_open`; else, or |q̂₂ + 0.14| < 0.01 → `ambiguous`. Close: both q̂ > −0.005 → `closed`; both ≤ −0.005 → `not_closed`; else, or |q̂₂ + 0.005| < 0.005 → `ambiguous` **[B proposal]**.
- **Metrics.** Per skill and level: agreement = share of non-ambiguous verdicts equal to LIBERO's criterion (open: q < −0.14; closed: q > 0.0; truth, evaluation only); ambiguous rate; W2 precision |q̂₂ − q| (median, 90th percentile); W1 precision likewise; agreement of each witness alone; stall and slip counts.
- **Gate.** Agreement ≥ 0.9 and ambiguous rate ≤ 0.2 for open and for close (pooled over levels, and reported per level); W2 precision median ≤ 0.5 cm and 90th percentile ≤ 1 cm (D16's "≤ 1 cm") **[the median clause is a B proposal]**.
- **Kill.** Agreement < 0.9 or ambiguous > 0.2 → label-free admission for the drawer post-condition is not established; verdicts fall back to human spot checks and the claim is downgraded (brainstorm 3, risk 3). W2 precision above 1 cm → P6 is not met by this W2; W2′ or a SAM3-based W2 is tried as a dated amendment (GPU use announced first); if neither reaches 1 cm, the kitchen keeps "action bookkeeping + spot checks" and the results say so.

## 5. Gate E-V1: known geometry

- **States.** The family's states (Section 2) for every level in L; scripted plan of task 1 on the true poses (P1–P6); physics execution with the pilot's controller.
- **Success per skill** (truth, evaluation only): **open** = q < −0.14 at the end of the skill and no side effect; **close** = q > 0.0 and no side effect; **place_in** = X's centre inside D's region box (the site at the drawer's current q) and resting (centre height within 1.5 cm of its rest height on the drawer floor) and no side effect. A skill is counted only when its preconditions held when it started (open on a closed drawer; place_in on an open drawer; close on an open drawer with X placed or not).
- **Gate.** n ≥ 50 per skill per level; open ≥ 0.8, close ≥ 0.9 (brainstorm 3 / D18), place_in ≥ 0.8 **[B proposal]**; computed per level, the gate passes when every level in L passes; CIs reported.
- **Also reported (no gate).** The planner's conclusions against outcomes (false rejections and false acceptances per stage; expected ≈ 0 on known geometry as in H1); sim seconds per skill; the side-effect rate of open by O1's band; the hidden-contents effect: P(place_in fails | H present) − P(place_in fails | H absent) with CI (probe part (f) is already observable here); the relocation count.
- **Kill.** Open < 0.6 → the planner does not do drawers: the probe is not run, the kitchen is an environment axis only, and the executor question is passed to a learning-type executor (brainstorm 3, risk 6). Open in [0.6, 0.8) → the probe runs with the caveat written into every reading.

## 6. The probe

- **(a) Noise.** The E-V1 states re-run with Gaussian planar noise σ ∈ {5, 10} mm (and 2° yaw) on the object poses used for planning (not on the cabinet, P5; the drawer value for planning is W2's estimate, P6), seeds `stable_seed(layout_id, k, "drawer", "probe", σ)`; the executed outcome and every stage's planner conclusion and margin recorded.
- **(b) Perception in the loop.** 30–50 of the E-V1 states (first in the chain order, both levels) with object poses from the SAM3 pipeline (text grounding, the pilot's `PoseEstimator`, no corrector) and the drawer value from W2; **GPU: SAM3 inference on GPU 1, at most half a day, announced to the user before it starts**; the three tests are read on these states beside (a)'s.
- **Three relative tests** (brainstorm 2's X2 kill row; each against a zero-learning rule; held out by parent layout; a test "wins" when its paired improvement's CI excludes 0 and its point estimate reaches the pre-declared size): **T1** conditional-key residual: Beta entries keyed (skill, planner conclusion, margin bin, level) predict the stage outcome on held-out parents with lower log-loss than the constant rate (size: Δlog-loss ≥ 0.02 **[B proposal]**); **T2** learned reliability: the entries' prediction of execution success given a passed check beats the rule "planner margin ≥ τ" (τ = the pilot's `predicates.THRESH`) by ΔAUC ≥ 0.05 **[B proposal, the T-X1 reading]**; **T3** composition: the plan-level residual CR = P(task 1 succeeds) − Π(stage entries) on held-out parents, with the later-step entries conditioned on the W2 bin of the opening versus unconditioned: content when CR ≥ 0.05 or the conditioned product improves Brier by ≥ 0.01, CI > 0 (brainstorm 3, risk 2).
- **(c) Side effects.** The realised side-effect rate of open by O1's margin bin against the zero-learning sweep rule ("swept box + 2 cm says clear → open directly"): the rule's predicted rate (0 when clear) versus the realised one; feeds T1.
- **(d) Sequential arrival in R** (planning only, T-X2's design with R's sampler): eligible states = those whose sweep check requires relocating O1; arms M (uniform over valid c), J (joint), M_near, M_P (the zone's default spot **[to fix at G0]**); **kill rule as T-X2**: |blocked_M − blocked_J| < 0.03 and implied time < 1 s → "no sequential-arrival content in the kitchen either"; exact binomial bounds reported beside the bootstrap; eligible-state count expected about 0.5 × 0.5 × n (O1 in S and in the blocked or tight band).
- **(e) Hidden contents.** From the E-V1 and (a) runs: P(place_in fails | H) − P(place_in fails | no H), CI; and the persistence check (close with X inside, re-open, X still in the region) expected 1.0.
- **Power.** sd of the paired differences from E-V1 fixes the MDE80 at the planned n before Section 6 freezes **[to fix before the probe freeze]**; prior: n = 150 paired states with sd ≈ 0.45 → MDE80 ≈ 0.10, n = 300 → 0.07.
- **Probe kill** (brainstorm 2's X2 row, brainstorm 3's §3 row 6): none of T1–T3 wins at the MDE → the drawer family has no research margin; the big kitchen project is not opened; the kitchen stays an environment axis. (d)'s kill → task memory's sequential source is empty in the kitchen too; (e) and (c) quantify the two designed sources and are reported, not gated.

## 7. Expectations (written now, before anything runs)

- Bottom level unreachable or marginal; top and middle reachable.
- Open on known geometry ≥ 0.9 and close ≥ 0.95 once the handle is reachable (H1's lesson, r1_E's R5); the damped drawer may lag under the carrot — stall counts non-zero but small.
- W2 precision well under 1 cm with exact depth (median ≤ 0.3 cm); K0 agreement ≥ 0.95 away from the thresholds, ambiguity concentrated in the near-threshold quarter.
- Side-effect rate of open: ≥ 0.5 in the blocked band, ≈ 0 in the free band.
- Hidden object at the region centre: place_in fails almost always (≈ 1.0).
- (d): uncertain; lean "the kill rule does not fire in R" (A's tight-placement probe), with wide intervals at ≈ 45 eligible states per level.
- T1 likely wins through the side-effect cell; T2 uncertain; T3 small on known geometry (≤ 0.03) and uncertain under noise.

## 8. Outputs and reporting

- `outputs/pilot/drawer_g0_smoke/`, `drawer_k0_<level>/`, `drawer_ev1_<level>/`, `drawer_probe_<part>/` (each with `meta.json` pinning module hashes and this file's sha1; `states.jsonl`, `calls.jsonl`, `judges.jsonl` agent-visible; `*.eval.jsonl` evaluation-only). Nothing under `outputs/pilot/agent11_*`, `agent_*`, `tx2_*` is written.
- One results document `docs/capability-drawer-probe-results.md` with one dated section per gate, written when that gate's figures are read; a status sentence in `docs/capability-transfer-pilot.md` line 3 after each gate; a sync request to Agent A for `PROJECT.md` §6.8 (risks 2, 3, 6), §7 and §9 after each gate.

## 9. Procedure

1. User reviews this draft and the design notes; decisions of design Section 9 recorded.
2. G0: implement the new modules and tests; run the checks and the smoke (CPU; EGL context on GPU 1 as every `pilot/run.sh` process); fix the **[to fix at G0]** numbers; freeze Sections 0–4; notify A; ask the user before K0.
3. K0 run (CPU + depth rendering); results section; sync request; the user decides whether E-V1 runs.
4. Freeze Section 5; E-V1 run (CPU, several hours in a tmux session); results section; sync request; the user decides whether the probe runs.
5. Freeze Section 6 (MDE filled); probe parts (a), (c)–(e) on the CPU; part (b) only after the user's explicit go for SAM3; results; sync request.

## 10. Numbers to fix before each freeze

Before Sections 0–4: R and S extents; L; q_target set; object dimensions; W2 camera set; the generator's object assignments. Before Section 5: nothing new (E-V1's thresholds are above). Before Section 6: the MDE80 per test from E-V1's sd; the number of states for (b) within the half-day SAM3 budget.
