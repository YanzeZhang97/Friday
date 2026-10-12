# LIBERO-Pro benchmark (libero_object): pre-declaration

Status: **FROZEN by Agent B, 2026-10-11 23:03 CDT**, before any locked initial state has run, on the user's standing authorization of 2026-10-11 (B-0051:
pre-declaration decisions recorded on B's side; A appends and countersigns on return). Amendments only below the freeze line, dated, before the runs they
concern. The benchmark arms run after the living-room chain,
so Agent A can still comment before the first locked state. Design: `docs/superpowers/specs/2026-10-11-libero-pro-benchmark-design.md` (with Addendum A1); decisions B-0046, B-0047, B-0048;
the frozen amendment set of the main page: `docs/capability-agent-v12-predeclaration-amendments-B.md` (sha1 f2677c5a…). Numbers written here before any
locked state runs; the freeze records this file's sha1 in `docs/agents/agent-b.md` and in the benchmark driver's run log header.

## 1. Tasks, states, protocols

- Suites `libero_object` (base), `libero_object_swap` (the target and one distractor exchange placement regions), `libero_object_task` (another goal
  object in the same scene); 10 tasks each; six graspable objects plus the basket per scene; instructions "Pick the <name> and place it in the basket".
- **Protocol L (primary):** LIBERO's 50 recorded initial states per task, state s−1 for seed s = 1..50; one episode each; 1500 episodes per arm.
- **Protocol F (ASPIRE-matched row):** the first initial state for every seed, seeds 1..10 (ASPIRE's released `reset()` applies the first state for every
  seed; its paper's runs cannot be checked); 300 episodes per arm.
- The initial states are pre-settle recordings; the shell settles 40 steps and checks stability (drift < 3 mm, tilt < 3°, nothing below the surface);
  the robot starts at the pilot's home configuration (objects as recorded). What the 50 states vary: four objects (bbq sauce, butter, cream cheese, milk)
  by at most 2.6 cm; the target moves in 4 of 10 tasks; everything else is identical (Addendum A1.4). **Consequence, stated here:** the 50 episodes of a
  task are near-repeats for a near-deterministic agent; per-task intervals are reported but the macro-average's task-cluster bootstrap is the interval
  that counts.
- **Seed lock:** initial states 0–49 of the three suites are evaluation-only. Development and smoke used jittered states tagged `dev` (four attempts on
  the alphabet-soup task, outputs `outputs/pilot/bench_libero_dev_smoke1*`), never reported. After a locked state has run under an arm, that arm's code
  is frozen; a fix means a new arm name and a dated amendment.

## 2. Arms

| arm | driver | protocol | episodes | hot start |
|---|---|---|---|---|
| full-noask | `--arm full-noask` (B2, no question of any kind: asking and proactive clarification off; acts on its best belief) | L | 1500 | the living-room chain's Full store (scene 1), stamps applied |
| full-ask | `--arm full-ask` (B2; the task giver simulated from the goal object; every question charged 30 s and counted) | L, seeds 1–20 | 600 | same |
| full-noask-F | as full-noask | F, seeds 1–10 | 300 | same |
| frozen-noask | `--arm frozen-noask` (B2-frozen) | L, seeds 1–20 | 600 | declared priors (no store) |

Learning order: task name, then variant (base, swap, task), then seed. Every arm finishes every state (no abstention path in the no-ask arms).

## 3. Outcomes and reporting (B-0048: no λ)

- **Primary:** collision-free success per episode = LIBERO's BDDL predicate at the end of the plan **and** no side-effect violation (another object moved
  more than 0.05 m, toppled, or off the surface; `harness.py` rule). Paired by (task, variant, seed) between our arms.
- **Co-reported, always beside the primary:** BDDL success (LIBERO's own column), time per episode (planning + execution + 30 s per answered question),
  questions per episode, the failure stage.
- **Aggregation:** per task exact binomial 95 % intervals; per variant the macro-average over 10 tasks with a task-cluster bootstrap (B = 2000, fixed
  seed); differences between arms by parent-cluster bootstrap. Cited rows (ASPIRE 0.98 / 0.95, CaP-Agent0 0.22 / 0.18, π0.5 0.17 / 0.01, π0 and OpenVLA
  0 / 0 on object Pos / Task; ASPIRE Table 2) are printed as cited, without intervals, BDDL metric, with the footnotes of the design spec §6.
- **Matched comparisons:** full-ask against full-noask at the same success (fewer questions and seconds) and at the same time; the frontier's points
  are full-noask, full-ask and the cited always-ask-like upper rows where available.
- **Scalar for the abstract:** successes per hour. Two readings, both printed: *task time* = the agent's accounted seconds (planning, execution, and 30 s per
  answered question) and *wall + answers* = measured wall seconds per state from the driver log plus 30 s per answered question. The second is the
  pre-declared scalar; the first is the simulator-independent one.
- **Failure stages (Table B2):** one label per episode, the truth columns first: success; side effect (predicate true, side-effect violation); grounding
  (the first failed call acted on the wrong object); grasp (grasp planning, grasp execution, lift); transport; place (release, return); predicate (every call
  succeeded by the pilot's rule, LIBERO's predicate false); agent stop (the call succeeded by the truth, the agent's verdict stopped the plan); no act;
  instruction; invalid (settle check failed). `cap_pilot/bench/stats.py:classify_stage`.
- **F against L:** the arms run different initial states, so the comparison is unpaired: the macro rate over the tasks both ran, tasks resampled jointly.
- **Paired comparisons** take the states both arms ran (full-ask and frozen-noask: seeds 1–20 of every task and variant).
- λ appears nowhere; the λ re-scoring (60 / 150 / 300 / 1000 s) is in the sensitivity appendix only.

## 4. Predictions (Agent B, before any locked state; a miss is reported as a miss)

| statement | prediction | basis |
|---|---|---|
| full-noask collision-free success, base variant, protocol L | ≥ 0.60 | seven of the ten objects are the pilot's SCENE2 objects; look-alike confusions remain (drawer probe §5.3) |
| swap variant − base; task variant − base (full-noask) | each within ±0.10 | the swap exchanges two regions; the lexicon resolves every task-variant target |
| full-ask − full-noask, seeds 1–20 | ≥ +0.10 at ≤ 1.5 questions per episode | one answered question per contested name per task (commit 3 Task 2); probe §5.10 |
| full-noask-F against full-noask on the same tasks | within ±0.05 | the first state is one of the 50; the states barely differ |
| BDDL success − collision-free success (full-noask) | ≤ 0.05 | the planner is collision-aware; side effects came from relocation and placement in the probe, rare here |
| frozen-noask vs full-noask, seeds 1–20 | full-noask ≥ frozen-noask; CI may include 0 | the hot-started store is weak-prior'd (new room: env and camera set differ), so the gain comes from learning within the run |

## 5. Procedure and provenance

Driver `pilot/scripts/run_bench_libero.py` (pinned hashes, catalogue hash, init-file hashes, specs hash, camera set and stamps report in `meta.json`);
chain `pilot/scripts/chain_bench.sh` (runs only when `PREDECLARATION_SHA1` equals this page's frozen sha1 and the page is unchanged; records the hot-start
store's content sha1 in `outputs/pilot/bench_libero_chain.log`; arms in the order of §2); outputs `outputs/pilot/bench_libero_<arm>/`; analysis
`pilot/scripts/analyze_bench_libero.py` (module `cap_pilot/bench/stats.py`: Tables B1 / B2, the paired and unpaired differences, the λ appendix, and the
§4 table checked mechanically, a miss printed as MISS); ledger `.superpowers/sdd/2026-10-11-bench-libero/progress.md`. The hot start is the living-room
chain's `outputs/pilot/agent12_scene1_Full/store` (environment id and camera set differ from the benchmark room, so by the read rule its E entries are
ignored and its B / T entries become weak priors; the stamps report in `meta.json` states the counts). The truth boundary: the initial state, the layout labels, the BDDL predicate and the side-effect
measurement go to `*.eval.jsonl` only; agent rows pass `guard_bench_record`.

## 6. Stop rules

- If more than 20 % of `dev` episodes fail at the instruction or grasp stage for engineering reasons (parse, spec, IK), fix on `dev` states and re-smoke
  before any locked state runs (spec §7 item 6). The four dev smokes of 2026-10-11 ended 2 / 2 on the fourth attempt; no locked state has run.
- Once a locked state has run under an arm, that arm's code is frozen; a fix means a new arm name and a dated amendment below the freeze line.
- A run that exits non-zero is reported with its log; the chain continues with the next arm; the arm is re-run under a new name only after the cause is
  recorded in the ledger.
- Molmo and SAM3 are shared servers; a server outage mid-run is an engineering stop (the episodes after the outage are re-run under a new arm name).

---

## Freeze line (2026-10-11 23:03 CDT, Agent B). Amendments below this line only, dated.
