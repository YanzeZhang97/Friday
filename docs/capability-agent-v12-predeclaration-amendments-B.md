# Agent v1.2 pre-declaration: amendment draft from Agent B (2026-10-11 19:09 CDT)

Status: **PROPOSAL, not part of the frozen page.** Written by Agent B on the user's authorization of 2026-10-11 (B-0049) so that Agent A's work on
`docs/capability-agent-v12-predeclaration.md` reduces to reading, deciding the two [confirm] items, and recording the freeze. Every item below is a
dated amendment to be appended to A's page, never a rewrite of its text. Sources: B-0045 to B-0049 in `docs/agents/agent-b.md`; the commit-3 plan
`docs/superpowers/plans/2026-10-11-agent-v12-commit3.md`; the benchmark spec `docs/superpowers/specs/2026-10-11-libero-pro-benchmark-design.md` (Addendum A1).

## A. Hashes (page: "Procedure")

Commit 3 changed PINNED_CORE files (`agent/stamps.py`, `agent/loop.py`, `agent/decide.py`) and Task 1 of the benchmark shell changed PINNED_EXECUTOR
(`scene.py`, `scenecfg.py`); `scripts/run_agent.py` changed too (camera set, policy choices). The page's hash table takes the values of the commit at the
freeze (`git log -1` of main at that moment); no run exists under any v1.2 hash.

## B. Headline metric (B-0048, the user's decision: no exogenous λ)

The page's primary metric is already *success per state*; questions per episode and agent / total time are already co-reported. Add:
1. **Matched comparisons** (KnowNo's convention): at the same success, the difference in questions and in seconds; at the same time, the difference in
   success; the frontier's points are the arms never-ask, Full, ask-if-contested, always-ask (Section C), read in both directions by linear interpolation.
2. **Successes per hour of wall time** (questions' answer waits included; every arm finishes every state) as the single scalar of the abstract.
3. The sentence: "λ appears nowhere in the decision (D15) and nowhere in the headline; the λ re-scoring at 60 / 150 / 300 / 1000 s per success stays in
   the sensitivity appendix" (replaces any remaining mention of a user-given λ; §6.8 item 8 of PROJECT.md records the decision).

## C. New arms (page: "Arms and runs"; chain script `pilot/scripts/chain_v12.sh`)

| arm | k | scenes | configuration | question it answers |
|---|---|---|---|---|
| never-ask | 1 | 1, 2 | `--arm B2-noask` (v1.1 semantics: abstains instead of guessing) | the frontier's left end |
| always-ask | 1 | 1, 2 | `--arm B2 --policy always-ask` (commit 3 Task 3) | the frontier's right end; "ask everything" baseline |
| ask-if-contested | 1 | 1, 2 | `--arm B2 --policy ask-if-contested` (commit 3 Task 3) | KnowNo's rule on our belief, nothing learned about when to ask |
| oracle-identity | 1 | 1, 2 | `--arm B2-frozen --policy always-ask --ask-cost 0`; **evaluation only**; its store is renamed `store_DISCARDED_oracle` and never reused | the identity ceiling: how much of the gap to perfect identity the memory closes |

**Exception to the truth rule, stated here:** the oracle-identity arm's task giver answers every question instantly and free; the arm learns nothing
(frozen) and its store is discarded. No other arm reads it.

Two rows of the existing table need A's confirmation of the exact switches: **Frozen-all** = `--arm B2 --memory-off B,T,E` (declared priors for every
kind, nothing written, bindings not applied) and **Commission-once** = `--arm B2 --store-init outputs/pilot/agent11_<scene>_B2/store --memory-freeze`
(a v1.1 store loads read-only as another module version, with no stamps sidecar).

## D. Behaviour changes since commit 2 that the page must carry (commit 3)

1. **Camera set in the tool stamp** (Task 1, a25d27a): `tool = <tag>|<perception hash>|cams=<8 hex>|lp=<hash>`, the camera set being the home cameras'
   model-frame pose and field of view. Consequence for C4: a changed camera set makes T entries `ignore` and B / E entries `weak_prior`. The living-room
   scenes share one camera rig; the LIBERO-Pro benchmark room does not (benchmark spec Addendum A1.1), so the benchmark is a tool-axis change as well.
2. **One question per name per task** (Task 2, bed45a6): a target whose question was answered in an earlier call of the same state is not asked about
   again in that state (spec §3 "one per name per task"); the step record carries `ask_blocked_by_task_budget`. Affects every asking arm identically.
3. **Baseline policies** (Task 3, 5403390): separate `POLICIES` entries; D15 unchanged.

## E. Benchmark protocol (stub; the full text is the B page `docs/capability-bench-libero-predeclaration.md`, written after the smoke)

LIBERO-Pro libero_object / _swap / _task; initial states 0–49 evaluation-only (development on jittered states tagged `dev`); protocol L (50 states)
primary, protocol F (first state, 10 seeds; ASPIRE's released reset) as the ASPIRE-matched row; two success columns (LIBERO's predicate; collision-free =
predicate and no side-effect violation); per-task reporting, macro-average with a task-cluster bootstrap; cited rows (ASPIRE, CaP-Agent0, π0.5, π0,
OpenVLA) as printed, no intervals; the 50 states move at most four objects by ≤ 2.6 cm (Addendum A1.4), stated plainly.

## F. Real robot (stub)

Arms declared priors / sim memory typed by stamps / sim memory all-keep / always-ask / never-ask on 40–60 states, online learning, verdicts from physical
outcome and witness agreement only, human labels audit the verdicts afterwards; predictions and n fixed when the robot's model and dates are known.

## G. Predictions to be written by the user and A before the freeze (B proposes the form, not the numbers)

| statement | number |
|---|---|
| Full − Frozen-all success per state, scene 1 / scene 2 | ≥ … / ≥ … |
| Full − never-ask success; Full − always-ask questions per episode | ≥ … ; ≤ … |
| ask-if-contested against Full at matched success: questions per episode | Full asks fewer by ≥ … |
| oracle-identity − Full success (the gap the memory does not close) | ≤ … |
| benchmark: Full-noask collision-free success, base variant; swap and task within … of base | ≥ … ; … |

## H. Freeze mechanics

The page's sha1 is recorded in its status line and copied into `pilot/scripts/chain_v12.sh` (`FROZEN_SHA1`); the script runs only when the environment
variable `PREDECLARATION_SHA1` equals it. If A is unavailable when the predictions are in, the user may authorize B to record the freeze; A countersigns later.
