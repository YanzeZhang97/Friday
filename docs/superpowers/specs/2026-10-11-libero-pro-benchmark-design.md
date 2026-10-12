# LIBERO-Pro benchmark shell for the capability agent: design

Date 2026-10-11. Author: Agent B. Status: **draft for the user's and Agent A's review** (user decisions B-0045 / B-0046 of 2026-10-11; the
implementation plan follows approval; the pre-declaration items in Section 7 must be frozen before any locked seed is run).
Process: facts -> this spec -> plan -> execute, as for the drawer probe. Companion documents: `docs/aspire-architecture-notes.md` (ASPIRE's code paths),
`docs/agent-design-references.md` (baselines and harnesses), `docs/superpowers/specs/2026-10-08-memory-system-v12-design.md` (the agent this shell wraps),
`docs/agents/agent-b.md` B-0045 and B-0046 (the decisions this spec implements).

## 0. 摘要（中文）

用户 2026-10-11 决定在公开基准上与 baselines 比较（D13 的补充：两种口径并列，无碰撞成功为主口径、LIBERO 的 BDDL 成功为参照，不作为门），
第一阶段跑 LIBERO-Pro 的 libero_object 套件（基础、`_swap` 位置轴、`_task` 改写轴），第二阶段再看 libero_goal 与 libero_10 中现有技能能覆盖的任务。
本文件只定义"评测壳"：怎样把 LIBERO-Pro 的任务、初始状态与扰动装进现有 agent 链，怎样读 BDDL 成功而不让真值进入 agent 可见记录，
两种协议（LIBERO 的 50 个初始状态；ASPIRE 代码里固定第 0 个初始状态的 50 次重复），指标、臂、种子锁定、报表格式与预声明项。
不改变 agent 的任何决策规则；不重跑 ASPIRE 或 CaP-Agent0（引其论文数并脚注）；VLA 的本地重跑与碰撞回放另写 spec。

## 1. Intent, scope and constraints

**What it is.** A driver and a small library that run the v1.2 capability agent, unchanged, on the LIBERO-Pro object suites under LIBERO-Pro's own
task definitions and initial states, and write two success columns per episode: LIBERO's native BDDL success and the pilot's collision-free success.
The agent's inputs stay what they are today (two camera images, SAM3 / Molmo grounding, the belief, the capability memory, the planner); the shell only
replaces how a state is produced (LIBERO-Pro's initial state instead of the pilot's sampled layouts) and how the outcome is read.

**Scope.** Phase 1: `libero_object`, `libero_object_swap`, `libero_object_task` (10 tasks each, 50 initial states each). Phase 2 (hooks only here):
`libero_goal` / `libero_10` tasks whose skills exist (pick-place to a region, open / close drawer), with the rest reported as failures labelled
"skill not in library". Out of scope: `libero_spatial` (spatial referring expressions), BEHAVIOR, long-horizon suites beyond libero_10, any change to
the decision rule, any re-run of ASPIRE or CaP-Agent0, the VLA re-runs (separate spec).

**Constraints (standing).** Everything through `pilot/run.sh`; one Molmo client at a time; nothing installed into ASPIRE's venvs and nothing written into
ASPIRE; truth never enters agent-visible records (`agent/persist.py::guard_record`); v1 / v1.1 / probe outputs untouched; new outputs under a new prefix
`outputs/pilot/bench_libero_*`; pinned files (`run_agent.py::PINNED_CORE` / `PINNED_EXECUTOR` / `PINNED_PERCEPTION`) are not edited by B without the
user's explicit decision (Section 5.4 lists the one edit that would be cleaner than the workaround); GPU use only after the user's go.

## 2. Facts established on 2026-10-11 (read-only inspection)

1. **Suites.** `LIBERO-PRO/libero/libero/bddl_files/` holds `libero_object`, `libero_object_swap`, `libero_object_task` (and the goal / spatial / 10
   counterparts). ASPIRE's `run-baseline.md` names the six LIBERO-Pro suites as `{goal, object, spatial} x {_swap, _task}`; its Table 2 calls `_swap`
   "initial position perturbations (Pos)" and `_task` "instruction perturbations (Task)".
2. **What the variants change.** `_swap`: the target and one distractor exchange their placement regions (diff of
   `pick_up_the_alphabet_soup_and_place_it_in_the_basket.bddl`: `alphabet_soup_1` moves to `floor_other_object_region_4`, `butter_1` to
   `floor_target_object_region`). `_task`: the same scene with a different goal object (the alphabet-soup scene's `_task` instruction is
   "Pick the cream cheese and place it in the basket"). Every instruction has the form `Pick the <name> and place it in the basket`, `<name>` one of ten:
   alphabet soup, bbq sauce, butter, chocolate pudding, cream cheese, ketchup, milk, orange juice, salad dressing, tomato sauce.
3. **Scene contents.** Each libero_object task has six movable objects plus `basket_1` (alphabet-soup task: alphabet_soup, salad_dressing, cream_cheese,
   milk, tomato_sauce, butter). The pilot's SCENE2 already handles seven of the ten objects (alphabet_soup, cream_cheese, tomato_sauce, ketchup,
   orange_juice, milk, butter; `scenecfg.py`); new to the pilot: bbq_sauce, chocolate_pudding, salad_dressing (two bottles like ketchup, one box like
   cream cheese).
4. **Initial states.** Every task's `.pruned_init` holds **50 distinct states** (shape (50, 110)) in `libero_object`, `libero_object_swap` and
   `libero_object_task` (`libero_90`: (50, 77)). Read with the pilot's interpreter, CPU only.
5. **ASPIRE's reset.** `aspire/sim/cap/integrations/libero/__init__.py::reset(seed)` calls `env.seed(seed)`, `env.reset()` and then
   `set_init_state(self.init_states[0])` for every seed; `cap/envs/trial.py:658` passes `seed=trial`. In the released code the layout is therefore
   the first initial state for all 50 seeds, and the seed changes only the stochastic parts of the pipeline (OBB jitter, GraspNet sampling; see
   `docs/aspire-architecture-notes.md`). Whether the paper's runs did the same cannot be verified from this clone.
6. **The pilot's success rule.** `run_agent.py::SUCCESS_RULE`: every call's last executed attempt succeeded and no executed attempt had a side-effect
   violation (another object moved more than `side_effect_tol` = 0.05 m, toppled, or off the table; `harness.py`, `primitive.py:60`).
   `Scene.native_success()` already returns `env.check_success()` (the BDDL predicate) and is used in evaluation code only.
7. **Published numbers to cite** (ASPIRE Table 2, seeds 1-50, 10 tasks macro-averaged, BDDL metric): libero_object Pos / Task: OpenVLA 0.00 / 0.00,
   pi0 0.00 / 0.00, pi0.5 0.17 / 0.01, CaP-Agent0 0.22 / 0.18, ASPIRE 0.98 / 0.95. CaP-Agent0 regenerates a program per seed with retries;
   ASPIRE evaluates one program per task after its offline fix loop on debug seeds 51-65. Neither is re-run here (B-0046 (4)).

## 3. Protocols and metrics

**Protocol L (primary; LIBERO's convention).** For task t, variant v in {base, swap, task} and seed s in 1..50: load `init_states[s-1]` of (v, t), run one
episode. 10 x 3 x 50 = 1500 episodes per arm. This is the protocol under which the VLA numbers are comparable and the one LIBERO-Pro intends.

**Protocol F (secondary; ASPIRE's released reset).** `init_states[0]` of (v, t) for every seed; the seed drives only the agent's stochastic parts
(planner sampling; the estimator's seeded jitter). The agent is otherwise deterministic, so F is run with **10 seeds per task** (300 episodes per
arm) and reported as a separate row labelled "fixed initial state, as in ASPIRE's released `reset()`". It exists so that the ASPIRE row in the
comparison table has a protocol-matched counterpart; it is not the headline.

**Per-episode record (evaluation file).** `bddl_success` (native predicate at episode end), `side_effect_violation` (pilot rule), `cf_success` =
`bddl_success and not side_effect_violation`, `raw_success` (pilot's own call success), `sim_seconds`, `plan_wall`, `questions` (ask arm), `n_calls`,
`instruction`, `target_name`, `objects`, `variant`, `seed`, `init_index`, the agent's `conclusion` per call, and the failure stage. `bddl_success` is a
truth key: it is written to `*.eval.jsonl` only and added to the guard's forbidden keys for agent rows.

**Aggregation.** Per task: success rates with exact binomial 95 % intervals. Per variant: macro-average over the 10 tasks (as Table 2) with a
task-cluster bootstrap interval (B = 2000, seed fixed). Differences between our arms: paired by (t, v, s), parent-cluster bootstrap as in the probe.
No comparison with a published number gets an interval; those rows are cited as printed.

**Collision-free versus BDDL.** Both columns always appear together. The paper's sentence is "LIBERO's predicate checks the goal object's final state
only; under the collision-free rule our agent's success is X versus Y"; for the cited baselines the collision-free column is "not released"
(ASPIRE, CaP-Agent0) or "measured by replay" (VLAs, separate spec).

## 4. Arms, sample sizes, seed lock, development rule

| arm | what | protocol | episodes | purpose |
|---|---|---|---|---|
| `full-noask` | v1.2 Full agent, `ask_allowed = False` | L | 1500 | the strictly comparable row (no task giver exists in the benchmark) |
| `full-ask` | v1.2 Full agent, asking allowed; the task giver is simulated from the BDDL goal object, every question counted in time and in a questions column | L on a pre-declared subset: seeds 1-20 of every task and variant | 600 | what one clarification per contested name buys on the benchmark |
| `full-noask-F` | as `full-noask` | F | 300 | protocol-matched counterpart of the ASPIRE row |
| `frozen-noask` (optional) | skill-declared priors, no learning | L, seeds 1-20 | 600 | the memory story on external tasks; run only if the user wants it in the paper |

**Memory state.** `full-*` arms start from the memory the pre-registered living-room chain ends with (hot start; the store is copied, never shared)
and learn across episodes in the fixed order (t, v, s). The order is pre-declared; the hot-start store's hash goes into `meta.json`.

**Seed lock.** Initial states 0-49 of the three suites are evaluation-only. Development, smoke and timing use (a) the pilot's own libero_90 scenes
(task 47 / 51 layouts) and (b) libero_object initial states **jittered** by `perturb_layout` (+-3 mm, +-2 deg) under a `dev` tag whose outputs are
never reported. Once a locked state has been run under an arm, the arm's code hashes are frozen for that arm; a bug fix means a new arm name and a
dated amendment, never a silent re-run.

**Instruction parsing.** Regex `^Pick the (.+) and place it in the basket$` against the ten-name lexicon; a parse failure fails the episode with
stage `instruction` (expected 0 of 30 instructions; the catalogue test asserts it).

## 5. Design

### 5.1 Modules (all new; nothing in PINNED_* edited)

- `pilot/cap_pilot/bench/__init__.py`, `pilot/cap_pilot/bench/libero_pro.py`:
  - `Catalogue.load(suites)` parses every BDDL file of the given suites: `(:objects ...)` -> body names (`<name>_1`), `(:language ...)` -> instruction,
    `(:goal ...)` -> goal predicates (recorded; phase 2 uses them), the init-file path; returns `BenchTask(suite, variant, task_name, bddl_path,
    init_path, objects, instruction, target)`.
  - `scene_config_for(task) -> SceneConfig`: movable = objects + `basket_1`, fixtures = (`basket_1`,), prompts from the canonical lexicon
    (`alphabet_soup_1 -> "alphabet soup"`, ..., `chocolate_pudding_1 -> "chocolate pudding"`), `box_like = {cream_cheese_1, butter_1, chocolate_pudding_1}`,
    `parking = ()` (everything in the scene is in the working set), `specs_json = cap_pilot/specs_libero_object.json`.
  - `layout_from_state(scene, task, seed, init_index) -> Layout`: after the initial state is applied, read `(x, y, yaw)` of every graspable object from
    the simulator (this is layout truth, allowed: it is the state the benchmark hands us, not a perception answer), target from the instruction,
    neighbours = the other graspable objects, band and clearance via `layouts.clearance_proxy` (evaluation labels only), `layout_id =
    f"{suite}/{task_name}/s{seed:02d}"`, `parent_id = f"{suite}/{task_name}"`.
- `pilot/cap_pilot/specs_libero_object.json`: measured dimensions of all ten objects plus the basket, produced once by `measure_specs.py` run on a
  libero_object scene (the script needs a `--suite` argument or a bench wrapper; see 5.4). Until measured, the three new objects fall back to their
  nearest existing spec with a warning that fails the catalogue test, so the measurement cannot be skipped silently.
- `pilot/scripts/run_bench_libero.py` (driver): arguments `--suites`, `--tasks`, `--seeds`, `--protocol L|F`, `--arm`, `--ask on|off`, `--store-init`,
  `--out`, `--dev` (jittered development states, never reported); per episode: build the scene for (suite, task) once (one `Scene` per task; the
  simulator is reset by `set_init_state`), apply the initial state, build the `Layout`, then hand over to the same `AgentStep` flow `run_agent.py`
  uses (prepare_state, plan choice, calls, verdicts, memory update), with `plan_truth` extended by `bddl_success` and `cf_success`.
  `meta.json` records the pinned hashes, the catalogue hash, the init-file hashes, the protocol, the seed set and the store hash.
- `pilot/scripts/analyze_bench_libero.py`: the tables of Section 6 from the eval files; `.superpowers/sdd/2026-10-11-bench-libero/` holds the ledger and
  the analysis outputs.

### 5.2 Scene construction for another suite

`Scene.__init__` reads the module constant `scene.TASK_SUITE` ("libero_90") and `config.task_id`. Two ways to point it at libero_object:

- **Workaround (no pinned edit):** `bench/libero_pro.py` sets `cap_pilot.scene.TASK_SUITE = task.suite` before constructing `Scene(config)` and maps
  `task_id` to the task's index in that suite. Pinned hashes stay unchanged; the override is written into `meta.json`.
- **Cleaner (one pinned edit, needs the user's decision):** `SceneConfig` gains `suite: str = "libero_90"` and `Scene` reads `config.suite`.
  This changes `scene.py` and `scenecfg.py` (PINNED_EXECUTOR) and therefore the hashes of every later run; it would be done as one `[B][bench]`
  commit "on A's files by the user's decision", like commit 2.

The spec proposes the workaround for phase 1 and the pinned edit as a candidate for the kitchen entry when the hashes change anyway.

### 5.3 What the agent sees

Exactly what it sees in the living room: the two camera frames, the SAM3 / Molmo grounding of the working set (all six graspable objects), the belief,
the memory, the planner's conclusions. The basket region comes from `Scene.contain_region()` as today. The destination of every libero_object task
is the basket; `run_agent.py`'s `G_BASKET` landing applies.

### 5.4 Truth boundary

Allowed truth: the initial state itself (the benchmark provides it), the layout labels written to eval rows, `bddl_success` at episode end, the
side-effect measurement. Forbidden: any of these in agent rows, the store, or the decision. `guard_record` gets `bddl_success`, `cf_success`, `band`,
`clearance` added to its forbidden keys for agent rows; a unit test writes a row with each and asserts the guard raises.

### 5.5 Phase 2 hooks (not implemented in phase 1)

`Catalogue` already records goal predicates and object lists for libero_goal / libero_10; `scene_config_for` accepts fixtures beyond the basket;
the driver takes a `--plan` template per task family (pick-place to region; open-place-close). Which tasks phase 2 covers is decided from the catalogue
(targets, destinations, required skills) in a short follow-up note, not here.

## 6. Reporting

**Table B1 (per variant, macro over 10 tasks).** Rows: `full-noask` (L), `full-ask` (L, seeds 1-20), `full-noask-F` (F), optional `frozen-noask`;
cited rows: ASPIRE, CaP-Agent0, pi0.5, pi0, OpenVLA. Columns: BDDL success, collision-free success, time per episode, questions per episode,
adaptation cost (ours: episodes of own experience and questions, zero LLM tokens at run time; ASPIRE: fix-loop tokens as reported; CaP-Agent0:
per-seed generation; VLAs: demonstration fine-tuning), protocol. Footnotes: (a) cited rows are BDDL metric as printed; (b) ASPIRE's and CaP-Agent0's
final programs are not released, so their collision-free column is "not released"; (c) ASPIRE's released `reset()` applies the first initial state for
every seed (Section 2.5).

**Table B2 (per task).** The 10 x 3 grid of `full-noask` with exact intervals, plus the failure-stage breakdown (instruction, grounding, grasp,
transport, place, side effect).

**Figure.** Success and questions over the episode order for `full-ask` (learning on external tasks), if the user wants the memory story on the
benchmark; otherwise B1 and B2 suffice.

## 7. Pre-declaration items (frozen before the first locked seed)

To be added to A's pre-registration page or to a B-maintained page `docs/capability-bench-libero-predeclaration.md` (sha1 recorded at freeze):
1. Protocols L and F exactly as Section 3; the seed set (1-50; F: 1-10); the arm list and the `full-ask` / `frozen-noask` subsets (seeds 1-20).
2. Metrics and the two-column rule; the side-effect tolerance 0.05 m; the aggregation and interval methods.
3. The seed lock and the development rule (Section 4); the amendment rule.
4. The hot-start store (hash) and the episode order.
5. Predictions, written by the user and A before the runs (B proposes the form, not the numbers): `full-noask` collision-free success on the base
   variant >= p1; the swap variant within d of the base (position robustness); the task variant within d of the base (the lexicon covers every
   target); `full-ask` recovers >= q points over `full-noask` on the seeds-1-20 subset at <= m questions per episode.
6. Kill / stop rules: if more than 20 % of `dev` episodes fail at the `instruction` or `grasp` stage for engineering reasons (parse, spec, IK), fix on
   `dev` states and re-smoke before any locked state is run; once locked states have run, no code change without a new arm name.

## 8. Tests (TDD, `pilot/tests/test_bench_libero.py`)

- Catalogue: 30 BDDL files parse; every instruction parses to a target in its own object list; `_task` targets differ from base targets; `_swap`
  object sets equal base object sets.
- SceneConfig factory: movable = objects + basket; prompts cover every graspable; box_like as specified; specs exist for every object (fails if the
  three new objects are not measured).
- `layout_from_state` (PILOT_SLOW): applying `init_states[0]` of the alphabet-soup task and reading poses reproduces the BDDL regions (target in the
  target region in base, in region 4 in swap) and 50 initial states give 50 distinct target poses.
- Truth guard: agent rows with `bddl_success` / `cf_success` / `band` / `clearance` raise.
- Driver smoke (PILOT_SLOW, GPU after the user's go): one task, two `dev` states, `full-noask`, both success columns present, `meta.json` complete.

## 9. Cost estimate and schedule

Episode time is unknown for this scene; the pilot's living-room episodes with real perception ran in the order of one to two minutes including
planning and execution. Estimates to be replaced by the smoke timing: `full-noask` 1500 episodes = 25-50 h; `full-ask` 600 = 10-20 h plus question
time; `full-noask-F` 300 = 5-10 h; optional `frozen-noask` 600 = 10-20 h. GPU 1 (SAM3 resident) with Molmo on GPU 0 as today; one Molmo client at a
time means the benchmark and the pre-registered living-room chain cannot run concurrently.

Schedule (B): spec review -> plan -> catalogue + config factory + tests (no GPU, 2 days) -> specs measurement + layout test + driver (GPU smoke after
the user's go, 2-3 days) -> pre-declaration freeze -> runs (phase 1) -> analysis and Table B1 / B2.

## 10. Open questions

For the user: (i) Protocol L as primary, F as the ASPIRE-matched row (Section 3): confirm. (ii) `full-ask` on seeds 1-20 only, or all 50.
(iii) Run `frozen-noask` on the benchmark (memory story on external tasks) or keep the memory evidence to the pre-registered chain.
(iv) The pinned edit of Section 5.2 now, at kitchen entry, or never (workaround stays).
For Agent A: (v) whether the benchmark pre-declaration lives on A's page or on a B page; (vi) review of Sections 3-5 against the memory spec's
truth boundary and the `guard_record` keys.

## 11. Provenance

Read-only inspection on 2026-10-11 of: `ASPIRE/aspire/sim/cap/third_party/LIBERO-PRO/libero/libero/{bddl_files,init_files,benchmark/__init__.py}`,
`ASPIRE/aspire/sim/cap/integrations/libero/__init__.py`, `ASPIRE/aspire/sim/cap/envs/trial.py`, `ASPIRE/aspire/sim/.claude/libero/run-baseline.md`,
`ASPIRE/research/aspire-longhorizon/paper/ASPIRE.txt` (Table 2, lines 1206-1226), `pilot/cap_pilot/{scene,scenecfg,layouts,harness,primitive}.py`,
`pilot/scripts/{run_agent,measure_specs}.py`, `pilot/cap_pilot/agent/persist.py`. Init-state counts read with `pilot/run.sh python -I` (CPU).
Decisions: `docs/agents/agent-b.md` B-0045, B-0046.

---

## Addendum A1 (2026-10-11 18:09 CDT, Agent B): facts established while building Tasks 1-4, and their consequences

Written after the draft above and before any locked seed has run; nothing above is rewritten.

**A1.1 The libero_object scenes are another room, not the pilot's living room.** Measured on 2026-10-11 (`measure_bench_specs.py`, the Task 4
probe): the objects rest on a support surface at z = 0 (the pilot's TABLE_TOP constant is 0.4368 m); the robot base sits at [-0.6, 0, 0]
(scene 1: [-0.51, 0, 0.42]); the agentview camera is at [0.897, 0, 0.65] (scene 1: [0.607, 0, 0.96]), the wrist camera is unchanged; the basket
rim is at z = 0.141 (scene 1: 0.578); cameras present: frontview, birdview, agentview, sideview, galleryview, robot0_robotview, robot0_eye_in_hand.
Consequence: every height the executor derives from `table_top` would be off by 0.44 m, so the shell builds scenes through
`bench.libero_pro.BenchScene.build`, which measures the support surface from the resting objects (spread across objects 6 um) and sets
`table_top` on the instance; no pinned edit beyond Task 1 was needed (Section 5.2's workaround became unnecessary: `SceneConfig.suite` exists).
For the paper: the benchmark is an **environment change** with respect to our chain (new room, new camera placement), so the hot-started arms are
also the environment-axis test of the framework (C4): by the read rule the E entries are ignored (own stamp changed) and the B / T entries enter
as weak priors (n truncated to 2).

**A1.2 Gap in the stamps (for A).** The tool stamp is `tool_tag|perception_version|lp_hash` (code hashes). Spec §1.1 lists the camera set among
T's invalidators, but the moved agentview camera is invisible to the stamps. Reported in B-0048's neighbourhood (ledger row of 2026-10-11 18:09); not changed
by B. If A adds the camera set to the tool stamp before the freeze, the benchmark's T entries become weak priors for the tool reason as well.

**A1.3 LIBERO's initial states are pre-settle states.** Applying a recorded state leaves the objects 0.3 to 3.8 cm low; they rise to rest in
the first physics steps, which is why every LIBERO evaluation steps a few dummy actions after `set_init_state`. `apply_init_state` settles 40
steps, then checks stability over 10 more (drift < 3 mm, tilt < 3 deg, nothing below the surface). All 1500 states of the 30 task variants pass
(0 failures). The robot is placed at the pilot's home configuration after the state is applied (objects as recorded), so the agent's cameras
see the scene as in the living-room runs; this is written into the protocol.

**A1.4 What the 50 initial states vary** (`.superpowers/sdd/2026-10-11-bench-libero/out/init_state_variability.json`, all 30 task variants):
only four objects ever move between states (bbq_sauce_1, butter_1, cream_cheese_1, milk_1), by at most 0.026 m; per task 1 to 3 objects move
([3, 2, 2, 1, 3, 3, 3, 2, 2, 3] in the base suite's task order); the target moves in 4 of 10 tasks (and the same 4 in `_swap` and `_task`). Everything else,
including yaw, is identical across the 50 states. The `_swap` variant is a one-time exchange of two placement regions (Section 2.2).
Consequences: (i) protocols L and F of Section 3 are nearly the same experiment; for a near-deterministic agent the 50 episodes of a task are
close to repeats, so per-task intervals over 50 states overstate precision and the macro-average's task-cluster bootstrap (10 clusters) is the
honest interval, as Section 3 already prescribes; (ii) the pre-declaration states this plainly and reports per-task outcomes; (iii) a
robustness supplement with the pilot's own jittered layouts (+-3 mm, +-2 deg, and larger) would test position robustness far better than the
`_swap` axis does, but it is not comparable with the cited numbers; whether to run it as a supplementary arm is an open question for the user
(Section 10 (vii)); (iv) protocol F is kept only because the ASPIRE row needs a protocol-matched counterpart, at 10 seeds per task.

**A1.5 The headline metric follows the user's λ decision (B-0048, 2026-10-11).** Section 3's "no interval for cited numbers" stands; Section 6's
tables are amended as follows: the primary outcome is collision-free success paired by state; questions per episode and time per episode
(answer waits included) are co-reported; the matched comparisons (same success: fewer questions and seconds; same time: more success) use
the three benchmark points never-ask / budget-1 / always-ask and the fixed-threshold curve; the abstract's scalar is successes per hour of
wall time with every arm finishing every state; the λ scan 60 / 150 / 300 / 1000 s is a secondary robustness table with no headline λ.

**A1.6 Open questions added to Section 10.** (vii) run the jittered-layout robustness supplement (not comparable, supplementary) or not;
(viii) whether A adds the camera set to the tool stamp before the freeze (A1.2).

**A1.7 Measured timing (2026-10-11 19:35 CDT, dev smoke, attempt 4).** A no-ask episode takes 28–37 s of wall time on this machine (2 SAM3 and 2 Molmo calls, planning,
execution). Section 9's estimates become: `full-noask` 1500 episodes ≈ 14 h; `full-ask` on seeds 1–20 ≈ 6 h plus the charged question time (simulated,
not wall); `full-noask-F` 300 ≈ 3 h; the optional `frozen-noask` ≈ 6 h. The smoke's two states both succeeded by both success columns; plan choice ran
its rollouts and chose `direct` (the relocation plans' temporary spot is the living-room region, infeasible here, as expected).

