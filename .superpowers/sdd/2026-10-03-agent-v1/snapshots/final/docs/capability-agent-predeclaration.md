# Capability-aware agent v1, evaluation: pre-declaration

Written 2026-10-04 and frozen after the two-state smoke run per scene (`outputs/pilot/agent_smoke_scene{1,2}`), before the first full run. The two entries that depend on the smoke runs, the pinned module hashes (with the hashes of the analysis code) and the wrist yes/no decision, were filled after them.

Design: [2026-10-03-agent-v1-design.md](superpowers/specs/2026-10-03-agent-v1-design.md), Sections 9.1 to 9.6 as amended at execution; the section numbers below are its. Statistics: `pilot/cap_pilot/agent_stats.py`; the gate clauses below follow its `THRESHOLDS` and `gates()`.

Question: whether the capability-aware agent (an explicit belief over what it perceives, a capability table, an expected-value choice between a marked check, a viewpoint change, a question to the task giver and acting) puts the named object on its own body and raises plan success over the ASPIRE-style baseline by more than the run-to-run noise in both LIBERO living-room scenes, at a time cost its budgets bound and with a calibrated table; and what each part contributes.

## States, episodes, steps

Scene 1: the 112 layouts of `outputs/pilot/transfer_v2` x k perturbations (`perturb_layout`, robot at home), 336 states at k = 3 (the design's "336 layouts" are these states). Scene 2: the 48 layouts of `outputs/pilot/transfer_scene2` x k perturbations, 144 states at k = 3. Three plans per state (`direct`, `prep_o1`, `prep_o2`), so a k = 3 run has 1008 plan evaluations in scene 1 and 432 in scene 2.

A **state** is (layout, k). An **episode** is one plan branch of a state, (layout, k, plan); the budgets and counters are per episode (design 4.4, amended at pre-flight). A **step** is one executor call inside an episode (a plan with a preparation has up to two). Plan success is the simulator's, by the pilot's rule (every call's last executed attempt succeeded and no executed attempt moved another object beyond the tolerance, toppled one or took one off the table), never the agent's own verdict. A state whose perturbed layout fails the settle check has no plans (an invalid row) and is left out of the tables. The assumptions of design Section 11 hold for every arm.

## Arms and runs (design 9.1)

All arms on the same states and seeds, paired by (layout, k, plan). k = 3 for B0, B1, B2 and B2rep (the power estimate below keeps the design's default); the ablations and the ask-cost sweep run at k = 1, the first perturbation of each layout.

| Arm | k | Content | Question |
|---|---|---|---|
| B0 | 3 | text grounding, one-shot perception, the current executor (re-run in both scenes with the current code; the earlier `x_text` and `o_binned_s0` runs are not comparable versions) | the ASPIRE-style baseline |
| B1 | 3 | hybrid grounding, one-shot, no doubt handling | the value of the better grounding alone |
| B2 | 3 | the agent of the design | main result |
| B2rep | 3 | B2 again, identical configuration | the noise floor δ (9.3) |
| B2-noask | 1 | no in-loop AskUser (the step abstains instead); the proactive clarification stays | the value of asking in the loop |
| B2-noobserve | 1 | no ObserveView | the value of viewpoint changes |
| B2-noverify | 1 | no VerifyMarked | the value of the marked check |
| B2-fixed | 1 | fixed-order policy: ObserveView in family order until the status rule confirms, then AskUser, then Act with the raised verification threshold | the value of capability planning (E-5) |
| B2-frozen | 1 | frozen capability table (the corrector, the extent statistics and the bindings keep learning) | the value of learning the table |
| B2-noproactive | 1 | no proactive clarification | the value of the once-per-environment clarification |
| ask3, ask10, ask100 | 1 | B2 with the ask cost 3, 10, 100 s | sensitivity (9.5) |

Runs are sequential, one Molmo client at a time (Molmo2-8B on 8122, SAM3 on 8114), order seed 0, ask cost 30 s unless named, wrist yes/no weight 0.0 (`--yesno-weight 0.0`, decided below), each from an empty store (the table from the priors; the corrector and the bindings from nothing), scene 2 first. Per scene: 4 runs at k = 3, 6 ablations and 3 sweep runs at k = 1; 26 runs in all. A k = 1 run covers 112 states (336 episodes) in scene 1 and 48 states (144 episodes) in scene 2.

## Metrics and units (design 9.2)

Computed by `agent_stats.py` from each run's `steps`, `steps.eval`, `plans` and `plans.eval` tables.

- Task success per plan: the mean of plan success over episodes, with the 95 % cluster-bootstrap CI by parent layout (1000 resamples, seed 0). Paired differences a - b on (layout_id, k, plan), only the k values both runs have, with the same CI.
- Target on its own body before acting: per episode, right when every acted call in it had the target on its own body before acting. The share's denominator is the episodes with an executed act (`plans_with_act`, of all episodes `plans`); an abstaining episode is left out of the share. Actions executed on a wrong target (`acted_on_wrong`): counted per step, with the number of steps.
- Abstentions: per episode, the mean number of abstaining steps (`abstentions_per_episode`) and the share of episodes with no executed act (`share_episodes_without_act`), beside the agent's outcome counts over steps.
- Time per episode, two measures: the total (the steps' `time_s`, the executor's simulated seconds included) and the agent's own (every action's charged `cost_s` except Act and ActRaised, plus the checks recorded inside an Act: the wrist yes/no and a blocked neighbour's marked check, `pre_checks`); medians over episodes (`time_per_episode_median_s`, `agent_time_per_episode_median_s`). The extra time over B1 is the median over episodes of the paired difference, for both measures (`extra_time_median_s` for the agent's own time, which E-3 reads; `extra_total_time_median_s`).
- Questions per episode (`questions_per_state`, mean over episodes of the in-loop questions asked), resolution actions per episode (`resolution_actions_per_state`, mean over episodes), proactive clarifications by unique id (`proactive_questions`) and the largest number of states one id was asked in (`proactive_max_per_pair`; a clarification skipped because no mark was visible asked nothing and is not counted). The keys say "state"; the unit is the episode.
- Calibration of the table (B2): every table update of the run, its predicted p before the update against the outcome (1 or 0), in bins by the integer index floor(10 p + 1e-9) clipped to 0..9; the bin's n, mean predicted and realised rate; the Brier score over all updates (`brier`); per routine, the n, the mean predicted p and the realised rate.
- Decision regret: per step, the resolution cost spent minus the cost of the cheapest tried routine whose leader landed on the right body, else the whole cost spent; a lower bound on the regret against the oracle choice.
- Table drift: the first third of states against the last third by state index (n, mean predicted, realised). Cold against warm: success per plan and the agent's own time with every state (cold) and without the run's first state, which pays the proactive clarifications (warm).

## Noise floor (design 9.3)

δ is the difference between two runs of B2 with identical configuration (Molmo is not bit-reproducible), per scene: the absolute difference of the success per plan of B2 and B2rep (all episodes of each run, unpaired). It is a single observed difference and is used as measured.

## Gates (design 9.4)

Pre-declared and frozen before the runs, compared inclusively (a value equal to its threshold passes) and fail closed: a gate whose input is missing (a run, a value, a bin with n >= 20; for E-1 also a scene) is not passed. The tolerance of 1e-9 applies to the float comparisons of E-1 to E-4 only; the integer comparisons (E-2's count of actions on a wrong target, E-3's proactive maximum) carry none. Strict comparisons are marked. The thresholds of `agent_stats.THRESHOLDS`:

```
THRESHOLDS = {"E-1": {"lower_bound_at_least_delta": True}, "E-2": {"right_before_act_min": 0.90, "unit": "plan"},
              "E-3": {"extra_time_median_max_s": 6.0, "in_loop_questions_per_state_max": 1.0, "proactive_per_pair_per_environment_max": 1},
              "E-4": {"abs_calibration_gap_max": 0.10, "bin_n_min": 20}, "E-5": {"success_not_lower": True, "time_lower": True}}
```

E-2 to E-5 are computed per scene and pass when every scene in the report passes (both scenes are run). The comparisons with a k = 1 run (E-5) use B2's matching k only: the paired difference merges on (layout_id, k, plan), and B2's time is taken over the same k values.

- **E-1.** Design: "B2 - B0 success per plan has its 95 % cluster-bootstrap lower bound above δ in both scenes." Computed: in each scene, the lower end of the 95 % CI of the paired difference B2 - B0 (k = 3, by parent layout) is at least that scene's δ. E-1 passes only when both scenes are present and each passes; with one scene missing it is reported, not passed.
- **E-2.** Design: "the target is on its own body before acting in at least 0.90 of the plans, and actions on a wrong target are fewer than under B1." Computed: in each scene, B2's share of episodes whose every acted call had the target on its own body before acting, over the episodes with an executed act, is at least 0.90 (the point estimate; its CI is reported; the design's "plans" are the episodes); and B2's count of steps with an action on a wrong target is strictly fewer than B1's.
- **E-3.** Design: "median extra agent time per episode over B1 at most 6 s (the agent's own perception, decision and question time — every action's charged cost except the executor's seconds; the total time difference is reported beside it; aligned at execution 2026-10-04: an episode is a plan branch of a state); in-loop questions at most one per episode on average; proactive clarifications counted separately, at most one per confusable pair per environment." Computed: in each scene, the median over episodes of B2's agent time minus B1's is at most 6.0 s; the mean over episodes of the in-loop questions is at most 1.0; and no proactive clarification id was asked in more than one state (at most 1).
- **E-4.** Design: "on bins with n >= 20, |predicted p - realised| <= 0.10." Computed: in each scene, over B2's calibration bins (above) with n >= 20, every bin's mean predicted p differs from its realised rate by at most 0.10. With no bin of n >= 20 the gate is not passed.
- **E-5.** Design: "the expected-value policy against the fixed-order policy: success not lower (CI of the difference includes zero or is positive) and median total time per episode lower (aligned at execution 2026-10-04: per episode, total time including the executor's seconds, B2 restricted to the k values of the fixed-order run)." Computed: in each scene, on the k values B2-fixed has, the upper end of the 95 % CI of the paired difference B2 - B2-fixed is at least 0, and B2's median total time per episode (the executor's seconds included) is strictly lower than B2-fixed's.

Everything else is reported: the success and identity metrics of every arm, abstentions, the extra total time, regret, drift, cold against warm, the ablations' paired differences against B2 on its matching k, and the sweep.

## Sensitivity (design 9.5)

The ask cost 3, 10, 30 and 100 s at k = 1 (ask3, ask10 and ask100 runs; the 30 s point is B2 on the same k), and the proactive clarification on and off (B2-noproactive against B2 on the same k).

Expected from the priors (`priors_v1.json`; scores are (p after - p now) / cost per second, p now 0.30 for a contested or unverified target): at 3 s the question outranks the marked check for a contested target, 0.233 against 0.200 per second (and ObserveView's 0.101). At 10 s and above the action sequence is unchanged except the 10 s corner (question 0.070 against a marked check at 0.050 when not all candidates are visible); otherwise only the time accounting moves, so the sweep measures the policy's insensitivity in that range.

The question outranks the marked check on two visible candidates only below 3.5 s, ObserveView only below 6.9 s, and the marked check on candidates not all visible only below 14 s; at 10 s the first action therefore differs from 30 s's only where no view is on offer and the candidates are not all visible. The table learns during a run, so the sequences actually taken are reported, not assumed.

## Power (design 9.6)

Estimate: `pilot/scripts/agent_power.py`, output `outputs/pilot/agent_power.{md,json}`. Source: the exploratory pair of the grounding comparison, `x_text_binned_frozen` and `x_point2x_binned_frozen` (scene 2): 432 paired plans in 24 parent clusters, point2x minus text +0.086 [-0.023, 0.201] (2000 resamples, seed 0; the grounding results' [-0.019, 0.193] used 500), sd of the paired differences 0.561, CI half-width 0.112. The half-width is scaled by the square root of (432 / pairs) to the agent runs' pair counts, and the smallest effect whose lower bound clears δ is the half-width plus δ. The values δ = 0.02 and δ = 0.03 are placeholders of the power estimate: the run's δ comes from the B2 repeat (B2 against B2rep) and replaces them.

Expected effect of B2 over B0, from stage 1: the share of home estimates off their own body under text grounding, taken as the share of plans whose target is wrong (1 - 0.734 = 0.266 in scene 1 of 1008 estimates, 1 - 0.706 = 0.294 in scene 2 of 432; `docs/capability-observe-results.md`, Section 2), less the 0.10 the agent is assumed to leave wrong, times the success on the calls where every estimate was right (0.84 / 0.92, with their n below): 0.139 in scene 1 and 0.178 in scene 2.

The rule: keep k = 3 if the smallest clearing effect is below the expected effect in both scenes, else the smallest k in {4, 5, 6} for which it is. The k = 3 rule holds while δ < 0.066 (the expected effect minus the half-width: 0.139 - 0.073 = 0.066 in scene 1, 0.178 - 0.112 = 0.066 in scene 2).

| scene | k | pairs | CI half-width | smallest effect clearing δ = 0.02 | δ = 0.03 | expected effect |
|---|---|---|---|---|---|---|
| scene 1 | 3 | 1008 | 0.073 | 0.093 | 0.103 | 0.139 |
| scene 2 | 3 | 432 | 0.112 | 0.132 | 0.142 | 0.178 |

The success factor 0.84 / 0.92 is the success of the calls on which every estimate (the target's and both neighbours') was right, in `o_binned_s0` (scene 1) and `x_priv` (scene 2), as the status paragraph of the grounding design (`docs/superpowers/specs/2026-09-30-grounding-comparison-design.md`) states; the agent-v1 design calls it "success given target right".

The pilot's documents record the two runs' call counts and the failures with every estimate right (`docs/capability-grounding-results.md`, Section 4: `o_binned_s0` 1416 calls, 577 failures, 79 of them with every estimate right; `x_priv` 612 calls, 206 failures, 11 of them) but not the number of calls with every estimate right. Recomputed for this document from the run logs with the matching rule of `grounding_stats.attribute_calls` (which reproduces those six counts), it is 427 successes in 506 calls (0.844) in scene 1 and 139 in 150 (0.927) in scene 2.

The 0.92 for scene 2 is the design's rounded figure (0.927 recomputed from the logs); the table uses 0.84 and 0.92. Both success factors come from earlier executor versions (the `o_binned_s0` and `x_priv` runs) and are taken to hold for the current one.

At k = 3 the smallest clearing effect is below the expected effect in both scenes for both δ, so k = 3. The estimate assumes that the variance of the paired differences B2 - B0 equals that of the exploratory pair (sd 0.561); the scene-1 rows borrow the scene-2 pair's variance, the only exploratory pair.

The scaling is a ratio of parent counts at k = 3: every parent has 18 pairs in the exploratory pair (2 variants x 3 perturbations x 3 plans) and in the agent runs, and scene 2's pair count equals the exploratory pair's. What the estimate does not promise is stated in the three observations on the power estimate below: the scaling beyond k = 3, the assumptions behind the k = 3 decision, and the power of E-1 at the expected effect.

## Pinned module hashes

The hashes are the `code` field of the smoke runs' `meta.json`: the sha1 (first 12 characters) of each module in `PINNED` of `scripts/run_agent.py` and of the driver itself. The two smoke runs (`outputs/pilot/agent_smoke_scene2` and `outputs/pilot/agent_smoke_scene1`) have identical hashes (29 entries, module version `2c806d6c08e6`), and the files hashed again at freezing give the same values. The full runs are made with this code; each run's own `meta.json` records its hashes, and the results document reports any difference.

```json
{
 "observe.py": "809bf55ba1da",
 "observe_measure.py": "e51179c505e8",
 "grounding.py": "804d19616980",
 "grounding_measure.py": "d836b2fb2129",
 "perception.py": "b77915e1cda1",
 "scene.py": "6e492598cddd",
 "kinematics.py": "8865929d4c5d",
 "collision.py": "66d230949ea3",
 "planner.py": "ea5606f71faa",
 "harness.py": "71dff634529f",
 "primitive.py": "29994756dbc0",
 "release.py": "9e79c4eb77d2",
 "amodal.py": "27b90ec19619",
 "scenecfg.py": "7c1ab69a3aef",
 "layouts.py": "f73a7055a7d3",
 "geometry2d.py": "ae05809bd648",
 "agent/belief.py": "dae6caf172ee",
 "agent/capability.py": "8a15027f5ff7",
 "agent/priors_v1.json": "c2641e944a85",
 "agent/knowledge.py": "c1e3cb833614",
 "agent/persist.py": "f49880e782dc",
 "agent/marked.py": "63030a757b63",
 "agent/priors.py": "afbf3208b1d4",
 "agent/verify.py": "8b5e32e75a11",
 "agent/oracle_user.py": "35fc5ebda24f",
 "agent/routines.py": "d4af5f114f02",
 "agent/decide.py": "c8279b1c6c56",
 "agent/loop.py": "0a4de135d3dd",
 "scripts/run_agent.py": "6e192d030d0a"
}
```

The analysis code is not in `PINNED`. Its sha1 (first 12 characters of the file bytes, as the drivers hash theirs), taken at freezing, together with that of the Molmo language-prior cache:

```
pilot/cap_pilot/agent_stats.py            68057353a798  the statistics and the gates
pilot/scripts/analyze_agent.py            0c7990273fd3  the report
pilot/cap_pilot/perception_stats.py       b5334ac20b6c  the cluster bootstrap that agent_stats.py and agent_power.py import
pilot/scripts/agent_power.py              96d0bfaf05b2  the power estimate
outputs/pilot/agent_language_priors.json  c688f2611be1  the Molmo language-prior cache
```

`outputs/pilot/agent_language_priors.json` holds the confusable pairs (which drive the proactive clarification) and the container shapes (logged only in v1) that Molmo2-8B gave for each task vocabulary at temperature 0. It has two entries, the scene-2 vocabulary of seven names (asked 2026-10-04 19:40:51) and the scene-1 vocabulary of four (asked 2026-10-04 19:43:10), both created by the smoke runs. The chain reuses this file for every arm and every run, so every full run has the pairs and the shape priors of the smoke runs; a run writes to the file only for a vocabulary it does not hold, and both scenes' vocabularies are in it.

## The wrist yes/no weight

The yes/no check from the wrist camera on the object in view before the act (evidence kind `vlm_yesno_wrist`) enters verdicts at the weight 0.5 (`--yesno-weight`, default 0.5; design Section 5) unless the smoke decides otherwise. The smoke measures it on the two-state runs of B2 in each scene (`outputs/pilot/agent_smoke_scene{1,2}`), over the steps whose final verdict holds a wrist yes/no.

A wrong case is a step whose target was not on its own body before acting, read at the last executed attempt (the yes/no in the final verdict was asked about that attempt's leader), not over every attempt of the step; the other cases are right. Detection rate: wrong cases answered "no" over wrong cases. False-"no" rate: right cases answered "no" over right cases.

Rule: with fewer than 5 wrong cases the smoke cannot decide and the weight stays 0.5; otherwise the weight is 0 (`--yesno-weight 0.0` in every full run) if the detection rate is below 0.30 or the false-"no" rate is above 0.15, and stays 0.5 if neither holds. With no right cases the false-"no" rate is undefined, its clause cannot apply, and the weight stays 0.5 unless the detection clause sets it to 0. At weight 0 a wrist "no" no longer makes a placed outcome ambiguous and a wrist "yes" no longer counts as identity evidence.

The smoke's counts over the final verdicts of the 15 steps of the two smoke runs: right 11, false "no" 4 (4 of 11 = 0.36), wrong 0, detected 0. By scene: scene 2 right 4, false "no" 2; scene 1 right 7, false "no" 2. The other 4 steps (all scene 2) hold no wrist yes/no in the final verdict. The target was on its own body before acting in all 15 steps, so no wrong case occurred and the detection rate is not measured. The weight of every full run is 0.0 (`--yesno-weight 0.0`).

**Declared deviation.** Rule as written: fewer than 5 wrong cases, so the weight would stay 0.5. Decision before the runs (controller ruling R-68): weight 0.0. The rule gated the false-'no' clause behind the wrong-case count by a drafting error — the false-'no' rate needs right cases, of which the smoke has 11 — and 4 of 11 exceeds the 0.15 bound; in the smoke two false 'no' already turned correct placements into ambiguous and ended their branches. The wrist yes/no is still asked and logged in every step (cost 0.3 s charged), so the verdicts are re-scored offline with weight 0.5 from the logged answers and both readings are reported.

The check is asked by the arms other than B0 and B1, and only when the leader is visible in the wrist frame. At weight 0.0 its evidence is still logged, with reliability 0. The smoke runs used the default weight 0.5 (their `meta.json` records `yesno_weight`); each full run's `meta.json` records 0.0.

## Observations declared before the runs

- **A near tie in the policy.** For an unverified target with one candidate the priors score the marked check 0.1000 per second ((0.60 x 0.70 - 0.30) / 1.2 s) and ObserveView 0.1010 ((0.86 x 0.76 - 0.30) / 3.5 s), so the policy starts with a view by a margin of 0.001. The 0.70 for the marked check on one candidate is an assumption, as `priors_v1.json` labels it (built on a yes/no "yes given right" of 0.88 to 0.92), not a measurement of the combined rule. Until the table has updates for that cell the first action there is arbitrary.

- **The raised verification threshold is never met.** ActRaised (no resolution action left to take and no question allowed; also the fixed-order policy's last step) counts as a success only with a verdict whose identity_weight is at least 0.9. The identity weights are: human "yes" 1.0, agreement with status confirmed 0.8, wrist "yes" 0.5 (0 at the weight of the full runs), anything else 0. The task giver is asked before acting and v1 records no human item after the act, so no v1 path reaches 0.9: an ActRaised step whose object is placed ends ambiguous (the agent's own label; it updates no table entry), and one that fails physically stays a failure.

  Plan success is scored from the simulator and is not affected. The capability table learns nothing from the ambiguous ActRaised steps; a physically failed ActRaised still books Act.success as a failure.

- **The k = 1 runs see a third of the states.** The six ablations and the three sweep runs cover the first perturbation of each layout: a third of the states of the k = 3 runs (scene 1: 112 of 336; scene 2: 48 of 144). Their comparisons use B2's states of that perturbation only. Each k = 1 run learns from an empty store over its own states in its own seeded order, a third as many as B2 saw, so a comparison with B2 on the same states also carries B2's larger experience where the part under test learns.

- **The yes/no detection count labels each step by its last attempt.** The smoke's count reads the leader landing of the step's last executed attempt, not "every attempt right", and sees final verdicts only: a non-final attempt's wrist answer is not recorded.

- **What the agent's time leaves out.** GroundHome's 2.0 s is charged in no arm, and the proactive clarification charges no time in the step accounting (counted separately by E-3's last clause; its direct cost is reported as the number of clarifications x the ask cost per environment). The extra agent time over B1 is therefore the resolution actions, the questions asked in the loop and the checks inside the act.

- **The power table's scaling is optimistic beyond k = 3.** The half-width of the table scales with the square root of the pair count, as if the pairs were independent. Extra perturbations add pairs inside the same parents, and the CI is a cluster bootstrap by parent. One-way decomposition by parent of the 432 paired differences of the exploratory pair (24 parents, 18 pairs each; computed for this document, outside the repository): between-parent variance 0.0734, within-parent variance 0.2447, intraclass correlation 0.23, design effect about 4.9.

  With the parents fixed, the analytic half-width is 1.96 sqrt((between + within / (6k)) / parents), with between = 0.0734, within = 0.2447, 6k the pairs per parent (2 variants x k perturbations x 3 plans) and parents = 24 in scene 2, 56 in scene 1. It would be about 0.118, 0.116, 0.114 and 0.113 in scene 2 and 0.077, 0.076, 0.075 and 0.074 in scene 1 for k = 3 to 6, against 0.112, 0.097, 0.087, 0.079 (scene 2) and 0.073, 0.064, 0.057, 0.052 (scene 1) in the power estimate (the table above has k = 3; `outputs/pilot/agent_power.md` has the rows k = 4 to 6).

  More perturbations do not buy the power the table suggests; only more layouts (parents) would. The k = 3 decision is unaffected: at the fixed-parent half-widths the smallest clearing effects at δ = 0.03 are 0.107 and 0.148, below the expected effects 0.139 and 0.178.

- **The k = 3 decision rests on assumptions.** The first is the 0.10 of targets the agent is assumed to leave wrong: k = 3 holds while the agent leaves fewer than 0.143 (scene 1) and 0.139 (scene 2) wrong at δ = 0.03 (0.155 and 0.150 at δ = 0.02).

  Stage 1's viewpoint adoption alone, as arithmetic on measured adoptions, would leave 0.139 (scene 1) and 0.095 (scene 2) of the 1008 and 432 working objects off their own body (0.861 and 0.905 on it; `docs/capability-observe-results.md`, Section 6, point 6), so scene 1 sits at the edge on views alone (expected effect 0.107 against smallest clearing effects of 0.093 and 0.103); the agent also has the marked check, the question and the proactive clarification.

  The second is the success factor: with the success of the calls on which only the target's estimate had to be right instead (837 successes in 1107 calls = 0.756 in scene 1; 406 in 439 = 0.925 in scene 2; the same logs, recomputed), the expected effects are 0.126 and 0.179, still above the smallest clearing effects.

- **E-1 has limited power at the expected effect.** The smallest clearing effect is the effect at which the lower bound is expected to equal δ, not one detected with a power of 0.8. The margin to the expected effect is 0.046 (δ = 0.02) and 0.036 (δ = 0.03) in both scenes, between 0.6 and 1.2 standard errors of the difference (half-width / 1.96 = 0.037 in scene 1, 0.057 in scene 2).

  In a normal approximation with those standard errors, the variance of B2 - B0 equal to the exploratory pair's and the two scenes independent, the lower bound clears δ with probability 0.89 / 0.83 in scene 1 and 0.79 / 0.74 in scene 2 (δ = 0.02 / 0.03), and in both scenes with probability about 0.70 / 0.61. A failed E-1 is therefore read against this power and reported as such; it is not re-run.

Nothing in this document changes after the first full run starts.

Report: `outputs/pilot/agent_report.{md,json}` (`scripts/analyze_agent.py`); results: `docs/capability-agent-results.md`.

Frozen 2026-10-04 (after the smoke runs, before the first full run); no edits after this line.
