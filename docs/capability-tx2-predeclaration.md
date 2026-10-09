# T-X2, sequential task pairs in the living room: pre-declaration

**Status: FROZEN 2026-10-09 00:18 CDT** (published as a draft at 2026-10-09 00:13 CDT by Agent B; frozen after the two-state smoke run `outputs/pilot/tx2_smoke_scene1` (two eligible states, 68 rollouts each, about 2 s per state; its figures are not used) and before the full run; Agent A had not yet read B-0027 when the freeze was made (A was editing PROJECT.md at the time; A's last recorded read of this document is B-0018). Comments arriving after the freeze go into a dated "Amendments" section below the freeze line; the text above it is never edited. The freeze is recorded by the last line of this file and by the sha1 of the file in the ledger `.superpowers/sdd/2026-10-09-tx2/progress.md` and in `docs/agents/agent-b.md`.

**Question.** In the living-room task family with known geometry, does a temporary placement chosen *without* knowing the next task block that next task measurably more often than a placement chosen *with* that knowledge? The 2026-10-08 brainstorm named "the next task is unknown when the first is planned" as the only clean source of task-memory content in this family (everything else is computable from the capability entries); T-X2 measures whether that source is non-empty here, and whether a simple learned placement prior recovers it. It is a planning-only experiment: the pilot's planner on the true geometry, nominal edits instead of physics, no perception, no GPU.

**What this is not.** Not a run of the agent; no change to v1 or v1.1; no claim about perception or execution. The readings decide how the task-memory class is pre-registered for v1.2 and whether the kitchen task family must include sequential arrival by design (D17).

## 1. States, geometry, tools

- **States.** Scene 1: the 112 layouts of `outputs/pilot/transfer_v2` × k ∈ {0, 1, 2} (336 states); scene 2: the 48 layouts of `outputs/pilot/transfer_scene2` × 3 (144). Each state is built as the pilot builds it (`perturb_layout`, `Scene.set_layout`, the settle check); the state s0 is the simulator's `world_state()`: true poses of every movable object (the working set T, O1, O2; the parked objects; the basket). Invalid states (settle check) are counted and left out.
- **Planner.** `Primitive.rollout(state, obj, dest, seed)` of the frozen v1.1 modules (module version 37a2cc7b249f; nothing under `pilot/cap_pilot` is edited; the T-X2 code is a new module `pilot/cap_pilot/tx2.py` and a new script `pilot/scripts/run_tx2.py`): grasp planning, transport planning and the return plan on the given state, without physics. "Feasible" below means `all_ok` of that rollout. Nominal edits: `Primitive.nominal_state(state, obj, dest)` (the object at the destination's centre at its rest height, canonical yaw; the robot at home). The seed of every rollout is `stable_seed(layout_id, k, "tx2", <role>, <index>)`.
- **Destinations.** The basket G (`G_BASKET`); a temporary placement c = `Dest("region", "T", (x, y), 0.02)`.
- **Known geometry is the design**, not a privilege to disclose: no agent, no belief, no truth guard applies. The only learning is arm L's prior (Section 3).

## 2. The task pair

- **Task 1**: put T into the basket. A state is **eligible** when T's direct rollout in s0 is infeasible and some neighbour's relocation to some candidate placement makes it feasible (Section 3's sampler decides). The relocated neighbour O is the one named by `PredicateEvaluator.diagnose` as the killer of T's grasp candidates when exactly one neighbour is; when both or neither are named, the one nearer to T in the plane (the reactive rule R1 of the 2026-10-07 record). States with no valid placement for O are "not eligible (no helper)" and counted.
- **Task 2**, revealed after task 1 is done (T in the basket: s2(c) = `nominal_state(s1(c), T, G)`): put X into the basket, with two variants reported separately: **(i) X = O′, the other neighbour** (primary: the placement of O may stand in the way of the next object to be handled); **(ii) X = O itself** (secondary: the object moved aside must be fetched next; its temporary spot decides whether it can be). Task 2 is **feasible under c** when `rollout(s2(c), X, G)` is feasible, and **attainable** in the state when it is feasible under at least one valid c. The blocked-rate denominators are the eligible states in which task 2 is attainable; eligible states with an unattainable task 2 are counted and left out.

## 3. Candidates and arms

- **Candidate placements** for O in s0: 24 seeded samples (`default_rng(stable_seed(layout_id, k, "tx2", "samples"))`) uniform over the placement area A, in their sampled order, plus the pilot's fixed region centre P = (0.0, −0.30) evaluated separately. A = the table top's axis-aligned extent (read from the table's collision geometry) shrunk by O's footprint radius + 0.02 m, with x ≥ the robot base's x + 0.15 m, excluding the basket's contain region expanded by 0.08 m and every other object's footprint expanded by O's footprint radius + 0.02 m (rectangle tests of `geometry2d`). A sample that falls outside A is redrawn (up to 200 draws; fewer than 24 candidates is recorded).
- **Valid candidate**: (1) `rollout(s0, O, c)` feasible (O can be moved there), and (2) with s1(c) = `nominal_state(s0, O, c)`, `rollout(s1(c), T, G)` feasible (task 1 works after it). V(s) is the set of valid candidates; its size is recorded.
- **Arms** (each picks one c ∈ V(s); the state's task-2 outcome under that c is the arm's outcome):
  - **M, myopic**: the first valid candidate in the sampled order (a uniform draw from the valid placements; knows nothing of task 2).
  - **J, joint**: the first valid candidate in the sampled order under which task 2 is feasible; when none exists, task 2 is unattainable and the state leaves the denominator. J is the upper bound: its blocked rate is 0 on the denominator by construction, so **M − J equals M's blocked rate**.
  - **L, learned prior**: a logistic model of P(task 2 blocked | c, s) fitted leave-one-parent-out on every valid candidate of the other parents' eligible states (each candidate is a training row with its task-2 outcome), five agent-computable features: planar distance from c to X's position, to the basket centre, to T, to the nearest other object (O excluded), and c's x coordinate; L picks the valid candidate with the lowest predicted blocking probability (ties by the sampled order). Secondary: the online form, fitted on the eligible states earlier in the chain order (M until ten are available).
  - References, reported: **M_P** (the fixed region P when valid, else M; the v1.1 agent's own rule), **M_near** (the valid candidate nearest to O's current position; least effort).
- **Costs recorded**: planner rollouts per arm per state (J spends one task-2 rollout per candidate tried; M one), and their wall time.

## 4. Metrics and readings (pre-declared)

- **Blocked rate** of an arm = share of denominator states whose task 2 is infeasible under the arm's placement. Paired differences per state M − J (= M's rate), M − L, L − J, with cluster-bootstrap 95 % CIs by parent layout (4000 resamples, seed 20261009).
- **Implied time**: a blocked task 2 costs at least one more relocation before X can be grasped; the implied extra executor time per state is Δblocked × 16.2 s (the v1.1 median duration of a successful relocation call, scene 1; 16.15 s in scene 2; `calls.eval.jsonl` `sim_seconds`). Also reported: J's extra planner rollouts and wall time over M (its deliberation cost).
- **Kill rule, as the brainstorm wrote it (T-X2 row)**: |blocked_M − blocked_J| < 0.03 **and** the implied time difference < 1 s in scene 1 → "the living room's 'future task unknown' has no content to consolidate"; the task-memory class is then pre-registered as empty for the living room and the kitchen family must contain sequential arrival by design, or the content must come from hidden information or side effects (D17). At 16.2 s per blocked state the time clause follows from the rate clause (0.03 × 16.2 = 0.49 s), so the rate clause binds. The rule is applied to the point estimate as written; the CI is reported beside it, and a point estimate under 0.03 whose CI upper end exceeds 0.06 is marked "inconclusive at this n".
- **L's reading**: blocked_L at most half of blocked_M with the paired difference's CI excluding 0 → "the content is learnable by a simple placement prior"; otherwise "content present but not learned by this prior" (or not applicable when the kill rule fires).
- **Secondary, reported without a rule**: variant (ii); scene 2 (few eligible states expected); M_P and M_near; per band (the layout's `band`); |V(s)| and the share of candidates valid; which features L weights.

## 5. Expectations written before the run

- Eligible states: about 95 in scene 1 (the 2026-10-07 reactive rule triggered 95 relocations there; `out/item_K_reactive.txt` of the audit workspace) and about 10 in scene 2.
- The brainstorm's prior (five roles): the content is probably small in the living room ("客厅里'未来未知'没有可沉淀的内容" is the kill branch they expected to see), because the table is large relative to three objects and most placements block nothing. No direction is declared for variant (ii).

## 6. Outputs and reporting

- Per state: `outputs/pilot/tx2_scene{1,2}/states.jsonl` (eligibility, O, X, every candidate with its validity, task-2 feasibility, features, rollout walls; the arms' choices and outcomes) and `meta.json` (module hashes as `run_agent.py` records them, this file's sha1, the seed). Summary and the LOPO fit: the workspace `.superpowers/sdd/2026-10-09-tx2/` (`out/`). Results: `docs/capability-tx2-results.md` (what was run; eligibility counts; the blocked-rate table with CIs; the kill rule's outcome; L; secondary tables; limits; provenance), one status sentence in `docs/capability-transfer-pilot.md` line 3, and a sync request to Agent A for `PROJECT.md` Sections 6.8 (risk 2) and 7.
- Nothing is written under `outputs/pilot/agent11_*` or `agent_*`; GPU: none (the planner runs on the CPU through `pilot/run.sh`, an EGL context only).

## 7. Procedure

1. Implement `pilot/cap_pilot/tx2.py` and `pilot/scripts/run_tx2.py`; smoke run on two eligible states (`outputs/pilot/tx2_smoke_scene1`; done 00:17, figures not used; the sampler's exclusions were checked on its records).
2. Freeze this file (sha1 in the ledger and `docs/agents/agent-b.md`), notify Agent A.
3. Run both scenes on the CPU in a tmux session (`cap-tx2`), one process at a time; expected a few CPU hours.
4. Fit L (leave-one-parent-out; the online form), compute the tables, write the results document, the status sentence and the sync request.

Frozen 2026-10-09 00:18 CDT after the smoke run and before the full run; no edits above this line. Dated amendments, if any, are appended below it, each with the file's new sha1 recorded in the ledger.

## Amendments

- **Amendment 1 (2026-10-09 00:25 CDT, before any figure was read).** The scene-2 run stopped at its first eligible state: `PredicateEvaluator` is written for scene 1's object list (`scene.MOVABLE`) and raises `KeyError: 'orange_juice_1'` in scene 2, so the helper rule of Section 2 cannot call `diagnose` there. Change: in scene 2 the helper is the neighbour whose nominal relocation to the pilot's region P alone makes T's rollout feasible (the same test `diagnose` applies to name its helpers); when both or neither qualify, the nearer neighbour, as before. Scene 1 keeps the `diagnose` rule; the nominal-edit test is run in both scenes and recorded, and the results report how often scene 1's helper is among the nominal-edit helpers. Both scenes are re-run with the amended module so that the two runs carry the same `tx2.py` hash; the first scene-1 run (`outputs/pilot/tx2_scene1_v0`, identical design, 93 eligible states) is kept aside and not used.
