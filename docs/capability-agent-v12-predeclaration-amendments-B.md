# Agent v1.2 pre-declaration: amendment draft from Agent B (2026-10-11 19:09 CDT)

Status: **FROZEN by Agent B on the user's authorization of 2026-10-11 evening** ("You can directly do (a) and (b) ... state that on your file and then A will
know and append that on A's side"). This document is the frozen amendment set; Agent A appends it to `docs/capability-agent-v12-predeclaration.md` as dated
additions on return, without rewriting. The freeze record (this file's sha1, A's page's sha1 at this moment) is in `docs/agents/agent-b.md` B-0051 and in
`pilot/scripts/chain_v12.sh` (`FROZEN_SHA1`); the runs start only after it. Sources: B-0045 to B-0050; the commit-3 plan; the benchmark spec Addendum A1.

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

Two rows of the existing table are **decided by the user (2026-10-11, "You can directly do (a)")** as: **Frozen-all** = `--arm B2 --memory-off B,T,E`
(declared priors for every kind, nothing written, bindings not applied) and **Commission-once** = `--arm B2 --store-init outputs/pilot/agent11_<scene>_B2/store
--memory-freeze` (a v1.1 store loads read-only as another module version, with no stamps sidecar). A may re-declare either as a dated amendment before
the arm runs; after it runs, only a new arm name.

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

## G. Predictions (written by Agent B on the user's authorization of 2026-10-11, before any run under the v1.2 hashes)

Each prediction names its basis; a miss is reported as a miss. Success is per state, paired by (layout_id, k); intervals are parent-cluster bootstraps.

| statement | prediction | basis |
|---|---|---|
| Full − Frozen-all success, scene 1 | ≥ +0.04 | v1.1 B2 − B2-frozen +0.054 (audit v2); Frozen-all also drops bindings, so not smaller |
| Full − Frozen-all success, scene 2 | ≥ 0.00, CI may include 0 | n = 144, MDE 0.072 (page: Power) |
| Full − never-ask success, scene 1 | ≥ +0.08 | the v1.1 no-ask arm (abstaining) was the one ablation besides the frozen table that passed in scene 1 |
| always-ask − Full questions per episode | ≥ +0.30 | always-ask questions every unconfirmed target; Full asks only when no check wins under D15 |
| always-ask − Full success | ≤ +0.05 | the question entries' identity is 1.0 for both when asked; Full's checks resolve most contests |
| ask-if-contested vs Full | at equal or higher success, Full asks fewer by ≥ 0.05 per episode | learned reliabilities let Full check instead of ask on some contests |
| oracle-identity − Full success, scene 1 | ≤ +0.12 | identity errors are the main loss (drawer probe §5.3); the memory closes part of it |
| question-count slope of Full over episodes | < 0 in at least one scene | bindings and exemplars persist within a home (page G-4) |
| camera set (C4, offline) | T entries learned under one rig are `ignore` under another, B entries `weak_prior`, with no exception | stamps read rule, commit 3 Task 1 |
| benchmark: full-noask collision-free success, libero_object base, protocol L | ≥ 0.60 | SCENE2 covers 7 of the 10 objects; identity confusions among look-alikes remain (probe §5.3) |
| benchmark: swap and task variants vs base | each within 0.10 of base | the swap moves two regions; the lexicon resolves every task-variant target |
| benchmark: full-ask − full-noask collision-free success, seeds 1–20 | ≥ +0.10 at ≤ 1.5 questions per episode | one answered question per contested name (probe §5.10: +0.25 to +0.35 at 12–14 questions under the probe's per-call rule) |

## H. Freeze mechanics (as executed)

The user authorized B to record the freeze on B's side (2026-10-11). This file's sha1 and the sha1 of A's page as it stands are recorded in B-0051 and the
former is copied into `pilot/scripts/chain_v12.sh` (`FROZEN_SHA1`); the script runs only when `PREDECLARATION_SHA1` equals it. Any later change to this
file or to A's page before the runs end is a dated amendment plus a new hash, never a silent edit. A appends sections B–G to the page on return and
countersigns the freeze.

---

## Amendment 1 (2026-10-11 23:08 CDT, Agent B; dated, below the freeze of 19:24 CDT): Commission-once re-run; the chain log's exit codes

1. **Commission-once never ran in scene 2.** `pilot/scripts/chain_v12.sh` passed `--store-init outputs/pilot/agent11_<scene>_B2/store`, a path relative to the
   repository root, while `pilot/run.sh` runs the driver from `pilot/`; the driver raised `FileNotFoundError` before its first state (log
   `outputs/pilot/agent12_scene2_Commission.log`, 21:48:43; output directory holds an empty `images/`). Scene 1's Commission run will fail the same way
   when the chain reaches it. **Re-run after the chain, before the benchmark, under the same arm name** (no state ran under it) with the corrected path
   `../outputs/pilot/agent11_<scene>_B2/store`, configuration otherwise as decided (`--arm B2 --memory-freeze`, k = 1); the failed directories are kept
   as `agent12_<scene>_Commission_FAILED_storepath`. The store loads as declared (checked offline 23:06: table version 37a2cc7b249f, this run 4893fe8d72f8
   → read-only, knowledge loaded, corrector reset, no stamps sidecar, memory freeze on). The chain script itself is not edited while it runs (bash reads a
   running script by offset); it is corrected after the chain ends.
2. **The chain log's "exit 0" lines are not the runs' exit codes.** `echo "$(date …) $S $N exit $?"` reads `$?` after the `date` substitution, so every line
   says 0. A run's completeness is judged from its rows: scene 2 at 23:05 — Full 144 rows (k = 0, 1, 2), Fullrep 48, Fullforced 144 (three forced plans),
   B1 144 (three plans, one-shot), Frozenall 48, noT 48, noE 48, A0 48, neverask 48, alwaysask 48, Commission 0 (item 1), askcontest and oracleid running
   or pending. The benchmark chain script captures the status before the echo.
3. Nothing above the freeze line changes; this file's sha1 after this amendment is recorded in `.superpowers/sdd/2026-10-11-agent-v12-commit3/freeze.txt`
   and B-0054.

## Amendment 2 (2026-10-12 09:54 CDT, Agent B; dated, below the freeze line): Commission-once cannot load a v1.1 table under the v1.2 routines

The re-run of Amendment 1 (corrected store path) crashed at its fourth state in scene 2 (`outputs/pilot/agent12_scene2_Commission_FAILED_priors.log`,
09:50:44) and at its first in scene 1: the v1.1 table carries its own `priors` block, which has no entry for routines introduced by v1.2
(`Reliability.weight`, the handlers, the yes/no check's learned entries), so a read-only table of another module version raises `KeyError: no prior for
routine Reliability.weight` in `capability.prior_for` at the first learned-reliability lookup. The arm cannot run without a code change in the loading
path (`persist.Store.load_table`: a read-only table of another version takes the current declared priors for the routines its own priors do not
cover; entries it has keep predicting). By the freeze rules a fix means a new arm name: **Commission2**, run after the benchmark chain (the benchmark
started 09:51:09 under the frozen page; `pilot/` stays unedited until its last run ends, so that every benchmark arm runs under one code version). The
partial runs are kept as `agent12_<scene>_Commission_FAILED_priors` and nothing from them is reported. The living-room report is made without the
Commission arm; its row is added when Commission2 has run.

