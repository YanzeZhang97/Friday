# T-X2, sequential task pairs in the living room: results

Run 2026-10-09 00:26 to 00:32 CDT as pre-declared in [capability-tx2-predeclaration.md](capability-tx2-predeclaration.md) (frozen 2026-10-09 00:18 CDT after a two-state smoke run, sha1 a9d8bdd2367d; amendment 1 appended 00:25, before any figure was read, sha1 of the amended file a916f9192415, which both runs' `meta.json` record). Written by Agent B; the ledger is `.superpowers/sdd/2026-10-09-tx2/progress.md`, the analysis `analyze_tx2.py` and its outputs `out/tx2_summary_scene1_scene2.{txt,json}` are in that workspace. Code: the new module `pilot/cap_pilot/tx2.py` (sha1[:12] 76ff741a955f) and the new script `pilot/scripts/run_tx2.py` (fa25a157cf52); the frozen v1.1 modules it calls are unchanged (`primitive.py` 29994756dbc0, `planner.py` ea5606f71faa, `predicates.py` 0989710ec85a, as `meta.json` records). Data: `outputs/pilot/tx2_scene1/` and `outputs/pilot/tx2_scene2/` (`states.jsonl`, `meta.json`). A planning-only experiment on known geometry: the pilot's planner rollouts and nominal edits on the simulator's true state, no physics after the layout is set, no perception, no GPU compute (CPU through `pilot/run.sh`, an EGL context only).

**Question.** Does a temporary placement chosen without knowing the next task block that next task measurably more often than a placement chosen with that knowledge? This was the brainstorm's only clean source of task-memory content in the living-room family ("the next task is unknown when the first is planned"); the kill rule of the pre-declaration decides whether that source is empty here.

## 0. Summary

**The kill rule fires.** In scene 1, 93 of 336 states need a relocation before the target can be grasped; across their 1391 valid temporary placements, **not one** blocks the next task when the next task is the other neighbour (variant i): the myopic arm M, the joint arm J, the learned prior L and the pilot's fixed region P all have a blocked rate of 0.000 [0.000, 0.000], so |M − J| = 0 < 0.03 and the implied time difference is 0 s. When the next task is the relocated object itself (variant ii), 14 of the 1391 placements (1.0 %) make it ungraspable, all of them close to the robot's base; the uniform myopic arm never chose one (0 of 93), the least-effort arm M_near did three times (0.032 [0.000, 0.075]). Scene 2 (10 eligible states) repeats the picture: 0 of 10 for every arm in both variants except M_near's 1 of 10 in variant (i). **Reading, as pre-declared: the living room's "future task unknown" has no content to consolidate.** The task-memory class is to be pre-registered as empty for the living room; the kitchen family must contain sequential arrival by design, or its task-memory content must come from hidden information or side effects (D17). L's reading is not applicable (nothing to learn). The one place a placement rule matters here is the least-effort habit of putting the moved object down next to where it stood, which occasionally parks it where the arm cannot reach it again; a fixed rule ("not next to the base, not next to the basket") removes that, no memory needed.

## 1. What was run

| scene | states | invalid | direct plan feasible | not eligible: helper cannot be relocated | **eligible** | helper rule | valid placements per eligible state (mean / min / max of 24) | P valid | rollouts per eligible state | wall |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 336 | 0 | 237 | 6 (layouts 017A and 022B, all k) | **93** (all in the blocked band) | killer 85, nearer 8 | 15.0 / 10 / 20 | 93 of 93 | 76 (2.3 s) | 292 s |
| 2 | 144 | 0 | 134 | 0 | **10** (4 layouts) | nominal-edit helper 8, nearer 2 | 15.3 / 10 / 19 | 10 of 10 | 77 (2.0 s) | 70 s |

Eligibility, helper, candidates and arms as pre-declared (Sections 2 and 3 of the pre-declaration). The helper chosen in scene 1 by `diagnose`'s killer is among the nominal-edit helpers in 93 of 93 states, so the two rules agree where both exist (amendment 1). Of the 24 sampled placements per state, 9 on average are invalid, almost all because the relocation to them is out of the planner's reach (the table extends to y ±0.8 m); the valid ones are spread over the reachable half. The six "no helper" states are two layouts in which the killing neighbour itself cannot be grasped (no valid relocation at all), and in one of them (017A) no neighbour's removal helps. The first scene-1 run (before amendment 1; `outputs/pilot/tx2_scene1_v0`) is identical state for state: the same 93 eligible states, the same validity vectors and the same M and J choices; the runs are deterministic.

The expectations of the pre-declaration held: about 95 eligible states in scene 1 (93) and about 10 in scene 2 (10), and the roles' prior that the content would be small.

## 2. Blocked rates (pre-declared metric; cluster-bootstrap CIs by parent layout, 4000 resamples, seed 20261009)

Variant (i), the next task is the other neighbour (the primary variant; the denominator is every eligible state, since task 2 was attainable in all of them):

| scene | denominator | M (myopic) | J (joint) | L (LOPO prior) | L (online) | M_near | M_P | share of valid placements that block |
|---|---|---|---|---|---|---|---|---|
| 1 | 93 | 0.000 [0.000, 0.000] | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0 of 1391 |
| 2 | 10 | 0.000 [0.000, 0.000] | 0.000 | 0.000 | 0.000 | 0.100 [0.000, 0.250] (1 of 10) | 0.000 | 1 of 153 |

Variant (ii), the next task is the relocated object itself:

| scene | denominator | M | J | L (LOPO) | L (online) | M_near | M_P | share of valid placements that block |
|---|---|---|---|---|---|---|---|---|
| 1 | 93 | 0.000 [0.000, 0.000] | 0.000 | 0.000 | 0.000 | 0.032 [0.000, 0.075] (3 of 93) | 0.000 | 14 of 1391 (0.010) |
| 2 | 10 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 1 of 153 |

Paired differences: M − J = 0.000 [0.000, 0.000] in both scenes and both variants; M_near − J = +0.032 [0.000, +0.075] (scene 1, variant ii) and +0.100 [0.000, +0.250] (scene 2, variant i); every other difference 0. Implied extra executor time (Δblocked × 16.2 s): 0 s for M; 0.52 s for M_near in scene 1, variant ii. J's deliberation: it tried 1.00 candidates on average, the same as M, since the first valid placement never blocked.

## 3. Readings

- **Kill rule (scene 1, variant i, as written in the brainstorm's T-X2 row):** |M − J| = 0.000 < 0.03 and the implied time difference 0.00 s < 1 s → **fires**. It is not "inconclusive at this n": the CI of M − J is [0, 0] because no valid placement blocked anything. **"The living room's 'future task unknown' has no content to consolidate."** Consequences, as pre-declared: the task-memory class is pre-registered as empty for the living room; the kitchen task family must contain sequential arrival by design, or the content must come from hidden information or side effects (D17).
- **L's reading:** not applicable; there is nothing for a placement prior to learn in variant (i). In variant (ii) L also chose no blocking placement; its leave-one-parent-out coefficients (standardised) put the weight on x (−2.93: placements toward the base block) and on the distances to X and T, which is the geometry of the 14 blocking placements (Section 4).
- **The least-effort habit is the only place a rule matters.** M_near, which drops the moved object at the nearest valid spot, blocked the object's own later grasp in 3 of 93 states (scene 1) and the other neighbour's in 1 of 10 (scene 2). Its blocking placements lie at x = −0.24 to −0.34 m (0.02 to 0.12 m in front of the sampler's base-side limit), where the arm's approach to a can or box is cramped. This is a fixed geometric rule ("not within 0.15 m of the base-side edge"), computable from the scene, not a memory.

## 4. What blocks, where (descriptive)

The 14 blocking placements of scene 1, variant (ii), against the 1377 non-blocking ones: mean x −0.286 m (−0.353 to −0.233) against −0.099; mean distance to the basket 0.37 against 0.52 m; to the other neighbour 0.29 against 0.44 m; to the nearest other object 0.25 against 0.32 m. They are placements close to the robot's base, in the strip the sampler admits between x = −0.36 and about −0.23 m, where a later grasp of the object fails at planning (reach or the pregrasp's collision with the base side). No placement in the open table blocked anything in either variant. In scene 2 the single blocking placement of variant (i) (layout 020B, k = 2, the relocated ketchup placed by M_near) sits likewise near the base.

## 5. Limits and what the result does not say

1. **M is the most charitable myopic policy.** A uniform draw over the valid placements spreads the moved object over a large table; the brainstorm's wording ("任选可行的临时位置", any feasible temporary place) is what was implemented. A real agent with a least-effort or a fixed-spot habit is M_near or M_P; both are reported, and only M_near ever blocks.
2. **The table is large relative to three working objects** (the reachable placement area spans about 0.6 × 1.2 m after the exclusions; the working set lives in 0.3 × 0.26 m). A denser layout family, or a family in which the temporary placement must be inside the working area, could show content; this was the brainstorm's own caveat ("更密的布局"). The kill rule was pre-declared for this family and holds for it.
3. **Planning only, known geometry.** Feasibility is the planner's three-stage rollout (`all_ok`); execution, perception and the neighbour-pose bias of the audit's item J play no part. The relocated object is placed at the region's centre with canonical yaw (the nominal edit).
4. **Task 2 is one object, revealed immediately.** Longer sequences or several revealed tasks were not run; the brainstorm's T-X2 row named one pair.
5. **The helper rule** differs between the scenes (amendment 1): `diagnose` in scene 1, the nominal-edit test in scene 2; where both exist they agree in 93 of 93 states.
6. **Scene 2 has 10 eligible states** in 4 layouts; its CIs are wide, and it is reported as secondary, as pre-declared.
7. **The valid-placement share depends on the sampler's area.** About 9 of 24 samples per state were unreachable for the relocation; a tighter area would raise the share without changing any rate (the blocked rates are over valid placements and chosen placements).

## 6. Provenance

- Pre-declaration: `docs/capability-tx2-predeclaration.md`, frozen 00:18 (a9d8bdd2367d), amendment 1 at 00:25 (a916f9192415, recorded by both runs). Ledger `.superpowers/sdd/2026-10-09-tx2/progress.md`.
- Code: `pilot/cap_pilot/tx2.py` 76ff741a955f, `pilot/scripts/run_tx2.py` fa25a157cf52 (new files, Agent B); frozen modules as in `meta.json` (`scene.py`, `kinematics.py`, `collision.py`, `planner.py`, `harness.py`, `primitive.py`, `predicates.py`, `geometry2d.py`, `scenecfg.py`, `layouts.py`). Constants: 24 samples, 200 draws, basket margin 0.08 m, footprint margin 0.02 m, region half 0.02 m, base offset 0.15 m.
- Runs: `outputs/pilot/tx2_scene1/` (started 00:26:04, 336 states, 7522 rollouts, 292 s), `outputs/pilot/tx2_scene2/` (00:31:09, 144 states, 903 rollouts, 70 s); the set-aside first run `outputs/pilot/tx2_scene1_v0/`; the smoke run `outputs/pilot/tx2_smoke_scene1/`.
- Analysis: `.superpowers/sdd/2026-10-09-tx2/analyze_tx2.py` (system `python3 -I`), outputs `out/tx2_summary_scene1_scene2.{txt,json}`; the descriptive figures of Section 4 and the determinism check are the ledger's recorded one-off commands.
- Related: the audit package v2 ([results](capability-agent-v11-audit.md), Section 11: the composition residual, which found the living-room task memory empty on v1.1's executed plans), the 2026-10-08 brainstorm record (Sections 3 and 5), `PROJECT.md` Sections 4 (D17, D18), 6.8 and 7.
