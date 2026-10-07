# Task 12, Steps 4-6: report

Status: DONE. Steps 4 (analysis), 5 (results document, status line) and 6 (snapshot `task-12`) are complete. No source file under `pilot/` was edited, no server was touched, and the pre-declaration was not edited.

## Commands and outputs

1. `outputs/pilot/agent_runs.json` was written exactly as the brief's Step 4 shows (scene2 and scene1 with 10 arms each; `ask_sweep` with the "3", "10" and "100" points in both scenes).
2. `pilot/run.sh python scripts/analyze_agent.py --runs ../outputs/pilot/agent_runs.json --out ../outputs/pilot/agent_report` exited 0 in 4.6 s and wrote `outputs/pilot/agent_report.json` (57680 B) and `outputs/pilot/agent_report.md` (16356 B). Its stdout is saved in the scratchpad (`analyze_stdout.txt`).
3. Scratch analyses, in the session scratchpad `/tmp/claude-1001/-data-home-yanzezhang-Documents-RoboticAgent-Friday/28bbe534-ae51-4970-8316-c1cc978f0a65/scratchpad/`, not in the repository. Each was run with `pilot/run.sh python <script>` and imports `cap_pilot.agent_stats` and `cap_pilot.agent.verify` unchanged.
   - `rescore_yesno.py` produces `rescore_yesno.json`: the R-68 re-scoring and the yes/no tables, for every arm that asks the yes/no.
   - `facts.py` produces `facts.json`: run sizes and wall times, the plan failure breakdown, the per-arm action counts, the proactive records, the sweep rows, and the store contents.
   - `extra.py` gives B1 - B0, the run-time totals, the wrong-act routes and the time means.
   - `diff_rep.py` gives the field-level differences between B2 and B2rep.
   - Further one-off checks were run inline with python3: the wrong attempts against their act routine, the "cannot tell" answers, the ambiguous-step positions, the bin composition, the table entries, the ruling count, and a scan of the logs.
4. `docs/capability-agent-results.md` (465 lines, 8 sections) was written. Its tables were cross-checked by script against `agent_report.json`: every row of Sections 3 and 6 and every sweep value matches, all 26 tables have consistent column counts, and 0 mismatches were found.
5. In `docs/capability-transfer-pilot.md`, only line 3 changed. The status sentence now ends "...([results](capability-observe-results.md), 2026-10-02); and agent v1 evaluated 2026-10-06, the capability-aware agent in closed loop in both living-room scenes ([results](capability-agent-results.md)). Original status line: ...". A backup of the old file is in the scratchpad (`capability-transfer-pilot.md.bak`).
6. `bash .superpowers/sdd/2026-10-03-agent-v1/snap.sh task-12` printed `.superpowers/sdd/2026-10-03-agent-v1/snapshots/task-12`, and the results document is in it.

## Integrity checks

- **Chain log:** all 26 runs report exit 0, followed by "chain done". All 26 logs end with "done ... invalid states 0", and none holds a Traceback or an error line.
- **Run configuration:** every run's `meta.json` records the yes/no weight 0.0, the ask cost (30 s, or 3, 10 and 100 s for the sweep runs), k (3 or 1), order seed 0, contact closing 60 and a fresh store. No table was read-only and no corrector was reset.
- **Code hashes:** all 26 runs record the same 29 hashes, equal to the smoke runs' and the pre-declaration's (module version 2c806d6c08e6). Rehashed now, the current `pilot/` files give the same 29 values. The analysis files also match the hashes pinned in the pre-declaration: `agent_stats.py` 68057353a798, `analyze_agent.py` 0c7990273fd3, `perception_stats.py` b5334ac20b6c, `agent_power.py` 96d0bfaf05b2, and the language-prior cache c688f2611be1.
- **Pre-declaration:** last modified 2026-10-04 20:07:15, before the first run started at 20:08:46, and identical to `snapshots/task-12-prefreeze`.

## Gates (agent_report.json `gates`; both scenes present, no missing input)

| gate | scene 2 (measured, n) | scene 1 (measured, n) | verdict |
|---|---|---|---|
| E-1 | δ 0.000; B2 - B0 +0.301 [0.224, 0.405] (432 pairs): lower bound 0.224 >= 0 pass | δ 0.000; +0.239 [0.168, 0.304] (1008 pairs): pass | **True** |
| E-2 | right before act 0.969 [0.919, 0.995] (420 of 432 episodes with an act) >= 0.90; wrong-target steps 13 of 683 < B1's 68 of 649: pass | 0.991 [0.984, 0.997] (989 of 1008); 9 of 1577 < 301 of 1417: pass | **True** |
| E-3 | extra agent time median 0.3 s (total 0.6 s) <= 6; questions 0.389 per episode <= 1; proactive 3 ids, at most 1 state per id: pass | extra agent time median **30.6 s** > 6 (total 30.4); questions 0.697; 1 id, 1 state: **fail** | **False** |
| E-4 | 5 bins with n >= 20, 2 outside 0.10 (0.5-0.6: n 24, 0.535 against 0.333; 0.6-0.7: n 21, 0.644 against 0.476): fail | 9 bins, 5 outside (0.1-0.6, gaps 0.114 to 0.203): fail | **False** |
| E-5 | B2 - B2-fixed +0.076 [0.014, 0.139] (144 pairs): upper bound >= 0 pass; median total time B2 (k = 0) 30.000 s against B2-fixed 29.975 s, not strictly lower: **fail** | +0.030 [-0.021, 0.077] (336): pass; 45.800 against 44.550: **fail** | **False** |

Success per plan (n episodes): scene 2, B0 0.532 [0.426, 0.620], B1 0.743 [0.687, 0.810], B2 0.833 [0.762, 0.894] (432 each); scene 1, B0 0.434 [0.369, 0.506], B1 0.503 [0.438, 0.572], B2 0.673 [0.614, 0.732] (1008 each). Paired differences: B2 - B1 +0.090 [0.039, 0.134] (scene 2) and +0.170 [0.099, 0.236] (scene 1); B2 - B0 +0.301 [0.224, 0.405] and +0.239 [0.168, 0.304]; B1 - B0 (scratch, with `paired_diff`) +0.211 [0.123, 0.319] and +0.069 [0.027, 0.113].

## The yes/no tabulation and the re-scoring (R-68)

**Yes/no answers against the last attempt's leader landing** (final verdicts only; the pre-declared rule's labelling):

| run | steps with a yes/no in the final verdict | right: yes / no (false-'no') | wrong: yes / no (detection) | the rule as written |
|---|---|---|---|---|
| B2 scene 2 | 301 of 683 | 297: 238 / 59 (0.199) | 4: 4 / 0 (0.000) | < 5 wrong: stays 0.5 |
| B2 scene 1 | 1449 of 1577 | 1443: 1060 / 383 (0.265) | 6: 3 / 3 (0.500) | false-'no' > 0.15: weight 0 |
| 9 other runs, pooled, scene 2 | - | 833: false-'no' 148 (0.178) | 11: detected 6 (0.545) | (not independent: the same 48 states) |
| 9 other runs, pooled, scene 1 | - | 3940: false-'no' 1013 (0.257) | 32: detected 14 (0.438) | (the same 112 states) |

B2rep equals B2. Per k = 1 run (rescore_yesno.json): scene 2 false-'no' from 0.068 (B2-noask) to 0.209 (B2-fixed), wrong cases from 0 to 4; scene 1 false-'no' from 0.112 (B2-noask) to 0.292 (B2-fixed), wrong cases from 0 to 10 (B2-frozen: 10, 5 detected).

**The re-scoring.** Each step whose agent outcome equals its final verdict's outcome (669 of 683 in scene 2, 1531 of 1577 in scene 1) was rebuilt with `verdict_from` from its logged evidence, with the raised-threshold rule applied to ActRaised steps. At weight 0.0 there were 0 mismatches with the logged outcomes. At 0.5 the only transition is success to ambiguous, because a wrist 'no' on a placed outcome makes it ambiguous.

| scene | reading | steps turned ambiguous (preparation / last) | plans losing their success | B2 success [CI] | B2 - B1 [CI] | B2 - B0 [CI] |
|---|---|---|---|---|---|---|
| 2 | as run (0.0) | - | - | 0.833 [0.762, 0.894] | +0.090 [0.039, 0.134] | +0.301 [0.224, 0.405] |
| 2 | 0.5 (a) ambiguous = failed step (the dispatch's reading) | 49 (40 / 9) | 47 | 0.725 [0.662, 0.787] | -0.019 [-0.076, 0.037] | +0.192 [0.088, 0.310] |
| 2 | 0.5 (b) truth rule (an ambiguous preparation step stops the plan; an ambiguous last step keeps the simulator's success) | 49 (40 / 9) | 38 | 0.745 [0.683, 0.815] | +0.002 [-0.053, 0.053] | +0.213 [0.118, 0.324] |
| 1 | as run (0.0) | - | - | 0.673 [0.614, 0.732] | +0.170 [0.099, 0.236] | +0.239 [0.168, 0.304] |
| 1 | 0.5 (a) | 345 (252 / 93) | 287 | 0.388 [0.327, 0.450] | -0.115 [-0.183, -0.042] | -0.046 [-0.113, 0.022] |
| 1 | 0.5 (b) | 345 (252 / 93) | 202 | 0.472 [0.416, 0.528] | -0.031 [-0.101, 0.042] | +0.039 [-0.041, 0.115] |

The changed steps fall in 49 plans in scene 2 and 337 in scene 1; 2 and 50 of those plans had failed in truth anyway. B2rep re-scores identically, so δ is 0 under both readings. Under 0.5, E-1 would still pass in scene 2 (lower bounds 0.088 and 0.118) and fail in scene 1 (-0.113 and -0.041). B2 - B1 is no longer positive with confidence in either scene. Caveat: the re-scoring is first order. It holds the actions fixed; a real run at 0.5 would have diverged (different table updates and pending identity updates).

Re-scored success per k = 1 run, (a) / (b) against as run: scene 2 B2-noask 0.583 to 0.563 / 0.576; the others fall by about 0.07 to 0.12 under (a). Scene 1: B2-noask 0.286 to 0.244 / 0.268; the others fall by about 0.23 to 0.28 under (a) and 0.15 to 0.19 under (b). The full list is in `rescore_yesno.json`.

## Where every number in the document comes from

- **Header and Section 1.**
  - The run table: `meta.json` (started, n_states, k, ask cost), the logs (wall = the last progress line's "total"; "invalid states 0"), and the rows via `facts.py` (episodes = rows of `plans.eval.jsonl`, steps = rows of `steps.jsonl`, executed attempts = rows of `calls.eval.jsonl`).
  - Chain start and end: the first run's `meta.started`, and the last run's `meta.started` plus its wall time. 37.5 h is derived; 37.37 h is the sum of the run walls (k = 3 runs: 6.08 + 13.28 h; k = 1 runs: 5.06 + 12.95 h, from `extra.py`).
  - Vocabularies and pairs: `meta.json`. Servers: `meta.json`, with the GPUs from the ledger. Hashes: `meta.json` and a rehash. The interim look: ledger line 189.
- **Section 2.** All values come from `agent_report.json` (delta, paired B2-B0 and B2-B2-fixed, identity, cost, calibration bins, vs_B2 time). The bin gaps are derived. The raised-step outcomes (20: 10 ambiguous, 10 failed; 40: 23, 17) and the first actions of unverified doubts are from the rows. The pre-declared observations are quoted from the pre-declaration.
- **Section 3.** The tables come from `agent_report.json` and B1 - B0 from `extra.py`. The failure breakdown is `facts.py` `breakdown()`; its classes are applied in the order given in the document. The wrong-attempt analysis (17 attempts in 13 steps: 13 ActRaised (11 contested, 2 unverified) and 4 Act-confirmed after a re-perception; scene 1: 10 in 9, all ActRaised) is an inline script.
- **Section 4.**
  - From `facts.py`: status_home counts, first actions, terciles, the per-doubt means, the routine outcomes, retries, blocked acts, proactive records, questions per episode, episodes with a question, the share of episodes at most 6 s, the agent-time means, and the sweep first actions and agent-time means.
  - From an inline script: the "which" answers split (letters, "cannot tell", "none").
  - From `agent_report.json`: questions_per_state, the time medians, the extra time, resolution_actions_per_state, cold_warm and ask_sweep.
  - The threshold arithmetic (0.328, 0.382, 0.308, 0.325) is derived from `decide.choose_next`'s formula with p now 0.30 and AskUser.right 1.0.
- **Section 5.** From `agent_report.json`: bins, Brier, by_routine, drift and regret. Bin composition: inline script. Table entries: `store/capability.json`, with p = alpha / (alpha + beta) and updates = n - 10. Knowledge: `store/knowledge_<scene>.json`. Priors: `priors_v1.json`. Below-0.7 counts of the resolve updates (52 of 59, 129 of 132): bin composition.
- **Section 6.** Success, paired differences, cost and abstention come from `agent_report.json`; view, confirmation and marked-check counts per ablation from `facts.py`.
- **Section 7.** B2 against B2rep: `cmp` plus `diff_rep.py`. Yes/no tables and re-scoring: `rescore_yesno.py`. The other counts come from `facts.py` and inline scripts: refuted leaders 1/1 and 28/28 with outcomes; acts with a parked object 70/4; uncorrected poses 24/38 (home_only False); unavailable views by cause; on-table answers; side-effect counts; the ambiguous-step positions (preparation 6/18, last 4/5 with the plan succeeding). Costs come from `priors_v1.json` and the rulings from the ledger.
- **Section 8.** Hashes are from `meta.json` and sha1sum. Ruling count: grep of the ledger, giving R-1 to R-68 (68 numbered; R-55 to R-58 and R-61 appear only inside the range "R-54..R-62") plus the pre-flight rulings on E1 to E27 and the three accepted deviations E18, E21 and E22c.

## Anything odd in the data

1. **δ = 0: B2 and B2rep are identical decision for decision** in both scenes. `steps.eval`, `plans`, `plans.eval` and `order` are byte-identical; `steps.jsonl` differs only in latency fields, `calls.eval` in the planner's wall times, and the store in timestamps. The noise floor therefore measures nothing, and E-1's bar is effectively a lower bound of at least 0. The design's premise ("Molmo is not bit-reproducible") did not show with one client and the cached language prior. Wall time still varied (7497 against 6508 s in scene 2).
2. **No ObserveView ever confirmed a target in B2** (0 of 36 available views in scene 2, 0 of 73 in scene 1).
   - **Search views:** 24 and 65 of those were search views for an absent target. By the status rule, one vote can give at most "unverified", so these views can never "resolve". They are nevertheless booked into the same `ObserveView.resolves|tier` cell as the views on doubts.
   - **Effect on the table:** the S-tier cell ended at 0.200 and 0.104, the policy stopped choosing views, and these updates fill most of the low calibration bins that fail E-4.
   - **Views on doubts** (12 and 8) ended contested or unverified. In B2-fixed and B2-frozen, views on doubts did confirm (18 of 389 and 56 of 1630; 14 of 102 and 42 of 325).
   - This looks like a design or implementation interaction worth a ruling for v2: search views should not update the doubt-view cell.
3. **The question dominates at every ask cost.** GroundHome.right (p now 0.30) and AskUser.right (1.0) are never updated in v1, so the question's score is positive at any cost, and once the marked check and views stop confirming, it is the only positive action. Questions per episode barely move from 3 to 100 s (0.389 to 0.361 in scene 2, 0.670 to 0.664 in scene 1), and the first action of doubts at 30 s is the question in 134 of 173 (scene 2) and 643 of 692 (scene 1). This is why E-3 fails in scene 1 (median extra agent time 30.6 s = one question plus two yes/no checks). It contradicts the pre-declaration's priors-based expectation that the marked check would come first at 30 s; the pre-declaration did say that the sequences actually taken are reported, not assumed.
4. **E-5's time clause** fails in scene 2 by 0.025 s (30.000 against 29.975), and in scene 1 by 1.25 s. The medians are dominated by the executor's simulated seconds.
5. **Bias 1:** every leader refuted after closing on nothing was on the right body: 1 of 1 in scene 2, 28 of 28 in scene 1. Those 28 steps ended abstained 17, infeasible 9, failed 1, succeeded 1.
6. **Every B2 wrong-target act ran through ActRaised.** In scene 2, 4 additional wrong Act attempts on a "confirmed" leader followed a wrong ActRaised attempt that dropped the object and was re-perceived.
7. **The yes/no in the full runs.** The false-'no' rate is 0.199 and 0.265, and detection 0 of 4 and 3 of 6. Applied to scene 1's full B2 run, the rule as written would itself set the weight to 0 (6 wrong cases, false-'no' above 0.15). The 0.5 re-scoring would remove the B2 - B1 gain in both scenes and E-1 in scene 1. R-68's decision was load-bearing for the headline result.
8. **The ledger's "~42 h wall"** for the chain counts to when the end was noticed (13:56). The logs give 37.5 h (2026-10-04 20:08:46 to 2026-10-06 09:36:20). The document reports 37.5 h.
9. **In the nine k = 1 runs with the clarification**, the first state is `scene2-ketchup_1-2028-002A` (k = 0). There the task giver answered "none" for butter, so butter stayed unbound by the clarification in those runs. B2's first state, `scene2-butter_1-2028-019B` k = 2, bound all six names.
10. **Report artefacts.**
    - The sweep's `B2_same_k` shows 0 proactive questions, because B2's first state is a k = 2 state.
    - `resolution_actions_per_state` excludes questions, because the loop never sets `resolution` for AskUser.
    - `n_cands_home` is recorded at the end of the step (a deferred minor), so it cannot be used to tell new from existing candidates. One of my exploratory classifications was invalid for this reason and was not used.
11. **B2 has more grasp-planning failures on the right target than B1 in scene 1** (242 against 175 plans). Scene 1's remaining B2 failures are mostly physical: 256 of 330.
12. **"Which" answers:** every letter answer confirmed the target. The non-confirming answers were "cannot tell" (18 in scene 2, 3 in scene 1) and "none" (10 and 50).
13. **B2-noobserve in scene 1** (0.682) is slightly above B2 on the same states (0.664): -0.018 [-0.042, 0.006].

## Files

- Created:
  - `outputs/pilot/agent_runs.json`
  - `outputs/pilot/agent_report.json`
  - `outputs/pilot/agent_report.md`
  - `docs/capability-agent-results.md`
  - `.superpowers/sdd/2026-10-03-agent-v1/snapshots/task-12/`
  - this report
- Modified: `docs/capability-transfer-pilot.md`, line 3 only.
- Scratch, outside the repository: `rescore_yesno.py` and `.json`, `facts.py` and `.json`, `extra.py`, `diff_rep.py`, `analyze_stdout.txt`, `capability-transfer-pilot.md.bak`, all in the session scratchpad named above.

## Document fix wave

This fix wave applies the results-document review: 1 Critical, 3 Important and 8 Minor items. Only `docs/capability-agent-results.md` changed, in 24 replacements by an exact-match script (`apply_fix1.py` in the scratchpad) plus two follow-up wording and rounding fixes. No code or pre-declaration was edited.

Every changed number was re-checked against the rows or `agent_report.json`:
- the scratchpad scripts `fixwave.py` (end-of-run cell predictions via `CapabilityTable.from_dict` and `predict`; B2 - B0 on k = 0) and `e5spread.py` (the spread of total time per episode, the 0.05 s unit);
- inline checks of the retries, the steps left out of the re-scoring, the VerifyMarked.right failure and the Act.success bins.

After the wave, the table-vs-JSON check passed 84 checks with 0 mismatches, and all 26 tables have consistent column counts. Snapshot: `snapshots/task-12-fix1`, which holds the final document. The document went from 465 to 479 lines.

Changes, by line in the final document:

- **Critical 1, the R-68 dependence.**
  - **L84, E-1 verdict:** added that the pass in scene 1 holds under weight 0.0 (R-68) and not under 0.5. Re-scored at 0.5, scene 1's B2 - B0 lower bound is -0.113 / -0.041, below δ = 0; scene 2's is 0.088 / 0.118 (`rescore_yesno.json`).
  - **L132, the "pre-declared against what happened" row for E-1:** the same note.
  - **L194, Section 3 item 1:** the heading now names the weight 0.0 (R-68). Added that the B2 - B1 gain in both scenes and E-1's scene-1 pass hold under it and not under 0.5: B2 - B1 is -0.019 / +0.002 (scene 2) and -0.115 / -0.031 (scene 1); scene 1's B2 - B0 lower bound is -0.113 / -0.041. Pointer to Section 7, item 2.
  - **L410, Section 7 item 2:** added the full runs' false-"no" rates, 59 of 297 (0.199) and 383 of 1443 (0.265), both above 0.15, so the rule's own false-"no" clause would set the weight to 0 in both scenes.
  - **L413, L415 and L416, the yes/no table:** the column is now "the rule's false-"no" clause on these counts". The cells read "0.199 above 0.15: weight 0" and "0.265 above 0.15: weight 0". The wrong-case gate, which R-68 declared a drafting error, is no longer applied.
- **Important 1, L236, the retry sentence:** retries granted 14 / 42 (re-perceived 13 / 14, leader refuted 1 / 28); second attempts run 12 / 16; the grasp-attempt counter at 1 in 56 / 298 steps, because it is raised on every failed act, also when no retry follows (a deferred minor of the loop). Verified from `steps.jsonl` result markers, `steps.eval.jsonl` attempts (at least 2) and `grasp_attempts`.
- **Important 2, E-4's cause and Act.success's calibration.**
  - **L111, the E-4 cause sentence:** the failing bins hold the resolve entries' updates and, in scene 1, Act.success updates from its low cells; Act.success alone would fail E-4 in scene 1.
  - **L358 to L361, Section 5 item 1:** Act.success is calibrated in aggregate (0.884 / 0.902 over 673 updates; 0.819 / 0.803 over 1550) and within 0.05 from 0.7 up (scene 2) and from 0.6 up (scene 1). Below that it is not: in scene 1, its 0.5-0.6 bin is 0.534 against 0.382 (n 55) and its updates below 0.7 are 0.564 against 0.504 (n 254); in scene 2, its updates below 0.7 are 0.582 against 0.542 (n 24, in no bin of 20). Rows: the Act.success updates binned by floor(10 p).
- **Important 3, L393 to L396, Section 6 item 1:** retitled "Asking against abstaining".
  - B2 - B2-noask is +0.264 / +0.378. In scene 1 this exceeds B2's whole gain over B0: +0.239 over all states, and +0.226 [0.152, 0.301] on the same k = 0 episodes (new, `paired_diff` on `restrict_k(.., {0})`).
  - The question's value over acting without doubt handling is bounded by B2 - B1 (+0.090 / +0.170), which depends on R-68.
- **Minor 1, L364:** the first-third drift gaps are now 0.081 and 0.055, exact (0.8227 - 0.7415 and 0.7783 - 0.7236). The earlier 0.082 and 0.054 were differences of rounded values.
- **Minor 2, L419:** of the steps left out of the re-scoring, 12 of 14 (scene 2) and 20 of 46 (scene 1) never acted and have no verdict; the other 2 and 26 abstained or were infeasible after a failed attempt.
- **Minor 3, the k = 1 caveat.**
  - **L120, E-5 verdict:** added the 1.25 s scene-1 margin and the k = 1 caveat (B2-fixed from an empty store over 48 and 112 states, against B2's three times as many).
  - **L399, Section 6 item 4:** the caveat now comes first: B2's table had learned over three times as many states as the frozen arm ran, and the "gain in scene 1" is stated on that footing.
- **Minor 4, L461 to L464, Section 7 item 19:** "within the spread of the executor's simulated seconds" was replaced by numbers (`e5spread.py`).
  - Every executor time is a multiple of 0.05 s, so 0.025 s is half of that unit.
  - The interquartile range of total time per episode on k = 0 is 30.9 s (B2) and 54.9 s (B2-fixed) in scene 2, and 43.9 and 76.9 s in scene 1.
  - B2-fixed's upper quartile is higher (70.5 against 46.6 s; 92.9 against 59.9 s).
- **Minor 5, the row-derived numbers are now marked:**
  - L102: "0.633 ... (638 of 1008, from the rows)";
  - L256: "0.354 ..., 0.633 ...; from the rows";
  - L362: "24 of 36 and 65 of 73, from the rows";
  - L365: "510 and 885 ..., from the rows".
- **Minor 6, which cells fell.**
  - **L280 to L284, Section 4.5 item 3:** the end-of-run values per cell, from the stored table read with the pilot's `predict`.
    - The S-tier view: 0.152 / 0.079. The C tier (0.503 / 0.654) is offered only after the S views; ORDER starts A-S, A-S2.
    - The marked check's fallen cells: 0.296 to 0.325 for one candidate or not all visible, and 0.316 for scene 1's two-candidate, all-visible cell.
    - Cells that did not fall: scene 2's two-candidate, all-visible cell is at **0.678**, with a score of 0.315 per second against the question's 0.023; the three-or-more-candidate, all-visible cells are at 0.480 and 0.400, near their priors.
    - **Note:** the review wrote 0.677, but the exact value is 11/15 x 12.2/13.2 = 0.678; 0.677 comes from multiplying the rounded factors 0.733 x 0.924.
  - **L363, Section 5 item 3:** "most resolve cells", naming the 0.678 cell as the exception.
- **Minor 7, L136:** a new row in the pre-declared observations table: the declared 0.10 share of targets left wrong against the measured 0.031 in scene 2 (13 of 420 episodes with an act) and 0.009 in scene 1 (9 of 989); 1 minus E-2's share, derived.
- **Minor 8, L442, Section 7 item 6:** added the VerifyMarked.right failure booked on a correct leader. In scene 1, step `swap-2027-006B-2-direct-0` closed on nothing with its leader on `alphabet_soup_1`; the cell (all visible, one candidate) moved from 0.700 to 0.636, the step ended infeasible, and the update had weight 1.0 (from `steps.jsonl` updates and `steps.eval.jsonl` attempts).

**Superseded in the earlier part of this report:** the yes/no table's "rule as written" column reading "< 5 wrong: stays 0.5" for scene 2 now reads, in the document, as the false-"no" clause: 0.199 above 0.15, weight 0.

## Document fix wave 2

This wave applies the final whole-branch review: three code defects of the run version, plus smaller ones, added as findings. Only `docs/capability-agent-results.md` changed, in 13 exact-match replacements (`apply_fix2.py` in the scratchpad) plus one refinement of (c)'s calibration sentence. The document went from 479 to 495 lines.

Every number was recomputed from the rows before writing (`defects.py`, `defects2.py` and inline checks in the scratchpad). The table-vs-JSON check passed 84 checks with 0 mismatches, and all 26 tables have consistent columns. Snapshot: `snapshots/task-12-fix2`, which holds the final document.

**Recomputed numbers against the reviewer's.**
- **(a) "Which" answers:**
  - "cannot tell" 18 of 158 (scene 2) and 3 of 684 (scene 1); every one had fewer marks drawn than marked, and by the oracle's rule "cannot tell" means the right body's mark was undrawn;
  - 11 of the 18 scene-2 steps acted on a wrong target through ActRaised, of B2's 13 wrong-target steps;
  - plans: 18 distinct plans with 5 successes in scene 2, 3 distinct plans with 2 successes in scene 1;
  - "none" with an undrawn mark: 0 of 10 and 0 of 50 in B2, 1 in B2-frozen scene 1;
  - all as the reviewer said.
- **(b) Search views:**
  - Scene 1: 75 of 77 search views are A-S. The 2 fresh searches, for targets absent at the start, use S180.
  - Scene 2: 8 of 26 search views are A-S, and the 18 fresh ones use S180.
  - Scene 1, the available search views: 65. Of these, 33 ended absent: 31 stale views voted for a refuted candidate (from `store/cases.jsonl` final beliefs) and 2 fresh views voted for an excluded candidate. The reviewer's "31 ... landed on a refuted or excluded candidate" equals the stale ones, and the document says so.
  - 1 search re-took a view already taken.
- **(c) Search views in the ObserveView.resolves entry:** 24 of 36 and 65 of 73, ending at 0.200 and 0.104. In the failing E-4 bins the entry holds 68 of 247 updates in scene 1 (all 39 of the 0.1-0.2 bin) and 5 of 45 in scene 2.
- **(d) Smaller defects:**
  - **Marked checks that asked nothing:** 3 of 23 (B2 scene 2; 0 of 59 in scene 1), 3 of 4 (ask3) and 3 of 7 (ask10). Each was charged 1.2 s and carries the resolution flag.
  - **Blocked single-act steps:** I count 362 in B2 scene 1. The reviewer's 358 is the 362 less the 4 whose leader was refuted after the act, whose final status is "absent" and so no longer shows the neighbours' check. 4 of the 358 acted on a target that turned from confirmed to contested. One, `standard-2026-033A-1-prep_o1-0`, booked a VerifyMarked.right update at 0.8 (the step succeeded). The document states both counts and the definition.
  - **The agent camera's "yes":** it took part in 4 one-candidate confirmations in B2 (3 of 3 in scene 2, 1 of 3 in scene 1).

**Changes, by line in the final document:**
- **L57, Section 1 Code:** a pointer to the defects (Section 7, item 20; Section 8).
- **L102, Section 2 E-3 verdict:** the question came first partly because the views' entry had collapsed under search views (item 20 (c)).
- **L198, Section 3 item 5:** 11 of the 13 scene-2 wrong-target steps followed a "cannot tell" that a person could not have given (item 20 (a)).
- **L227, Section 4.2 VerifyMarked:** 3 of 23 scene-2 runs asked no camera yet were charged and booked (item 20 (d)).
- **L229, Section 4.2 search views:** booked as resolution actions and resolves failures; the stale pose after a refutation (item 20 (b), (c)).
- **L233 and L234, Section 4.2 AskUser:** each "cannot tell" was where the right mark was undrawn (item 20 (a)).
- **L284, Section 4.5 item 3:** the collapsed S-tier views' entry is part of the push to the question and of the scene-1 E-3 failure. The coordinator's item 3 placed this in Sections 3 or 6, but in this document the attribution sits in Sections 2, 4.5 and 7, so it was added there.
- **L362, Section 5 item 2:** restated as a defect of v1's update rule, not as "two mixed populations".
- **L449, Section 7 item 11:** with the collapsed views' entry, the question came first for most doubts.
- **L459, Section 7 item 18:** "holds the search views' updates, a defect of the run version".
- **L465 to L479, new Section 7 item 20 "Defects of the run version found by the final review":** (a) to (d) with the counts above. It states that the defects were corrected in the code after the runs and that every number is the run version's.
- **L490, Section 8, new bullet "Run version and corrections":** the coordinator's text (module version 2c806d6c08e6; corrected after the runs, snapshot `final-fixwave`; every controller ruling in `docs/capability-agent-rulings.md`, linked).

**Flag for the coordinator.** When this wave was written (2026-10-06), the snapshot `.superpowers/sdd/2026-10-03-agent-v1/snapshots/final-fixwave` did not exist, and every pinned `pilot/` file in the working tree still hashed to the run version (0 of 29 differ). The sentence "corrected in the code after the runs (snapshot final-fixwave)" was written as instructed, and is true only once that fix wave and snapshot exist. `docs/capability-agent-rulings.md` does exist (20136 B, 2026-10-06 14:28).
