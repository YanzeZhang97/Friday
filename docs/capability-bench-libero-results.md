# LIBERO-Pro benchmark (libero_object): results

Executed 2026-10-12 09:51:09 to 2026-10-13 10:25:04 (the chain log's start and "bench chain done" lines; 24 h 34 min, one run at a time on the shared
SAM3 and Molmo servers) as pre-declared in [capability-bench-libero-predeclaration.md](capability-bench-libero-predeclaration.md) (frozen by Agent B
2026-10-11 23:03 CDT, sha1 278869eac805…, unchanged since; `pilot/scripts/chain_bench.sh` refuses any other hash and recorded the hot-start store's content
sha1 996e06ff9840…). Design: `docs/superpowers/specs/2026-10-11-libero-pro-benchmark-design.md` with Addendum A1; decisions B-0046, B-0047, B-0048 (no λ
in the headline). The question is the design's: does the v1.2 capability agent, unchanged, hold up on LIBERO-Pro's object suites under the perturbations
that collapse fine-tuned policies, at what time and question cost, and what does its own memory do there.

Code: the agent `pilot/cap_pilot/agent/` at core 9841ff033ab4, executor 7761a7ebc84a, perception 5508f0f5a973 (the versions of the v1.2 results);
the driver `pilot/scripts/run_bench_libero.py` (00f28e662d98) with `cap_pilot/bench/libero_pro.py` (7dd02cb34d2f); the chain `pilot/scripts/chain_bench.sh`;
the statistics `cap_pilot/bench/stats.py` and `pilot/scripts/analyze_bench_libero.py`. Data: `outputs/pilot/bench_libero_{full_noask,full_ask,full_noask_F,frozen_noask}/`
with the driver logs beside them; chain log `outputs/pilot/bench_libero_chain.log`. Report: `outputs/pilot/bench_libero_report.{md,json}` and
`bench_libero_report_order.png` (made 2026-10-13 10:30, exit 0; B = 2000, seed 20261011). Ledger: `.superpowers/sdd/2026-10-11-bench-libero/progress.md`.
Run by Agent B on the user's authorization (B-0051); launched by `after_chain.sh` when the living-room chain had ended.

Where the numbers come from. Sections 2 to 5 copy `bench_libero_report.json`. "From the rows" marks counts computed from the runs' own tables by the
read-only script `rows_bench.py` of the ledger directory (its output `rows_bench.txt` is committed beside it). "Derived" marks arithmetic on reported
numbers. Every number of this document depends on the privileges of Section 8 unless it says otherwise.

## 1. What was run

| arm | protocol | seeds | episodes | hot start | wall per episode | wall total | exit |
|---|---|---|---|---|---|---|---|
| full-noask | L | 1–50 | 1500 | living-room scene 1 Full store, stamps applied | 27.6 s | 11.50 h | 0, invalid states 0 |
| full-ask | L | 1–20 | 600 | same | 36.1 s | 6.02 h | 0, invalid 0 |
| full-noask-F | F | 1–10 | 300 | same | 27.4 s | 2.29 h | 0, invalid 0 |
| frozen-noask | L | 1–20 | 600 | declared priors, no store, no learning | 28.5 s | 4.75 h | 0, invalid 0 |

Note (2026-10-14): "no learning" holds for the capability table; the amodal corrector and the environment knowledge learned within the run in every arm
(Section 8, the addition of 2026-10-14).

Verification (from the rows): every arm has as many rows as states in all five files, distinct layout ids, no `error` field in any eval row, a log
ending "done … invalid states 0", and the same pinned code hashes (`meta.code`). Catalogue 9abe6db27e5d, specs 752b833c5b67, camera set 0c46bc3d in
every arm. All six graspable objects were perceived in every episode (six objects in the home belief and in the planning poses, none parked).

**Hot start and the stamps.** The hot store carried 25 entries. The read rule used none, weak-prior'd 9 and ignored 16 (every hot-started arm reports
0 / 9 / 16). From the rows: the 9 are the store's B entries (Act.success for flat and medium shapes, the Handler.* entries, cost:Act; n truncated to 2),
the 16 are its T entries, ignored because the camera set is part of the tool stamp since commit 3 Task 1 (living room a596aac6, this room 0c46bc3d).
The frozen page §5 says "its B / T entries become weak priors": right for B, wrong for T; the §4 basis ("the hot-started store is weak-prior'd") stands in
substance. The tool stamp's language-prior hash differs between arms (lp 3b31575a50fa at the start of full-noask, f69db9074bc8 afterwards) because
`outputs/pilot/agent_language_priors.json` gained vocabulary sets during full-noask; stamps are fixed at a run's start and every arm hot-starts from the
same store, so this has no effect inside the chain.

## 2. Table B1: per variant, macro-average over the ten tasks

| arm | variant | n | BDDL success [95 %] | collision-free success [95 %] | time per episode (s) | questions per episode | successes per hour, task time | successes per hour, wall + answers |
|---|---|---|---|---|---|---|---|---|
| full-noask | all | 1500 | 0.746 [0.601, 0.878] | 0.745 [0.599, 0.877] | 14.2 | 0.00 | 188.9 [160.7, 217.0] | 97.1 [77.4, 115.5] |
| full-noask | base | 500 | 0.760 [0.528, 0.940] | 0.756 [0.522, 0.936] | 13.7 | 0.00 | 199.3 | 100.1 |
| full-noask | swap | 500 | 0.796 [0.588, 0.956] | 0.796 [0.588, 0.956] | 14.1 | 0.00 | 202.7 | 105.7 |
| full-noask | task | 500 | 0.682 [0.426, 0.902] | 0.682 [0.426, 0.902] | 14.8 | 0.00 | 166.2 | 86.2 |
| full-ask | all | 600 | 0.848 [0.713, 0.962] | 0.848 [0.713, 0.962] | 28.1 | 0.37 [0.28, 0.46] | 108.9 [88.7, 131.5] | 64.7 [52.6, 77.2] |
| full-ask | base | 200 | 0.865 [0.665, 0.985] | 0.865 [0.665, 0.985] | 26.4 | 0.26 | 118.0 | 70.0 |
| full-ask | swap | 200 | 0.895 [0.695, 1.000] | 0.895 [0.695, 1.000] | 32.4 | 0.48 | 99.4 | 63.6 |
| full-ask | task | 200 | 0.785 [0.500, 1.000] | 0.785 [0.500, 1.000] | 25.4 | 0.38 | 111.4 | 60.7 |
| full-noask-F | all | 300 | 0.793 [0.670, 0.903] | 0.793 [0.670, 0.903] | 15.0 | 0.00 | 190.6 | 104.1 |
| full-noask-F | base / swap / task | 100 each | 0.800 / 0.800 / 0.780 | 0.800 / 0.800 / 0.780 | 13.9 / 15.5 / 15.5 | 0.00 | 206.7 / 185.9 / 180.8 | 105.6 / 105.0 / 101.6 |
| frozen-noask | all | 600 | 0.790 [0.663, 0.903] | 0.790 [0.663, 0.903] | 17.9 | 0.00 | 159.2 [140.7, 179.8] | 99.8 [83.5, 116.6] |
| frozen-noask | base / swap / task | 200 each | 0.800 / 0.795 / 0.775 | 0.800 / 0.795 / 0.775 | 16.7 / 18.0 / 18.9 | 0.00 | 172.6 / 159.4 / 147.2 | 103.6 / 102.0 / 94.3 |

Time per episode is the agent's accounted time (planning, execution, 30 s per answered question); wall per episode is in Section 1. The intervals of the
variants are task-cluster bootstraps over ten tasks and are wide by construction (the page §1 states why: the 50 states of a task are near-repeats).

Cited rows (ASPIRE Table 2; BDDL metric as printed, no interval; Pos = swap variant, Task = task variant; the base variant is not reported there):

| row | BDDL success, Pos | BDDL success, Task | collision-free success | adaptation cost | protocol |
|---|---|---|---|---|---|
| this agent, full-noask | 0.796 | 0.682 | 0.796 / 0.682 | 1500 episodes of own experience, no question, zero LLM tokens at run time | L |
| this agent, full-ask | 0.895 | 0.785 | 0.895 / 0.785 | 0.37 answered questions per episode, zero LLM tokens at run time | L, seeds 1–20 |
| ASPIRE (cited) | 0.98 | 0.95 | not released | fix-loop LLM tokens as reported | released `reset()` applies the first initial state for every seed |
| CaP-Agent0 (cited) | 0.22 | 0.18 | not released | a program generated per seed, with retries | as cited |
| π0.5 (cited) | 0.17 | 0.01 | to be measured by replay (separate spec) | demonstration fine-tuning | as cited |
| π0 (cited) | 0.00 | 0.00 | to be measured by replay | demonstration fine-tuning | as cited |
| OpenVLA (cited) | 0.00 | 0.00 | to be measured by replay | demonstration fine-tuning | as cited |

Footnotes: (a) cited rows are the BDDL metric as printed; (b) ASPIRE's and CaP-Agent0's final programs are not released, so their collision-free column
is "not released"; (c) ASPIRE's released `reset()` applies the first initial state for every seed, so protocol F (full-noask-F, 0.800 / 0.780) is its
matched counterpart; (d) our rows in this table are macro-averages over the ten tasks of the variant, as the cited ones.

## 3. Table B2: per task (full-noask) and the failure stages

Collision-free success k/n with exact 95 % intervals:

| task | base | swap | task variant (its target) |
|---|---|---|---|
| alphabet_soup | 43/50 (0.86) [0.73, 0.94] | 48/50 (0.96) [0.86, 1.00] | 19/50 (0.38) [0.25, 0.53] (cream cheese) |
| bbq_sauce | 50/50 (1.00) [0.93, 1.00] | 43/50 (0.86) [0.73, 0.94] | 50/50 (1.00) (ketchup) |
| butter | 0/50 (0.00) [0.00, 0.07] | 0/50 (0.00) [0.00, 0.07] | 50/50 (1.00) (orange juice) |
| chocolate_pudding | 49/50 (0.98) [0.89, 1.00] | 40/50 (0.80) [0.66, 0.90] | 50/50 (1.00) (salad dressing) |
| cream_cheese | 17/50 (0.34) [0.21, 0.49] | 22/50 (0.44) [0.30, 0.59] | 21/50 (0.42) [0.28, 0.57] (alphabet soup) |
| ketchup | 50/50 (1.00) | 50/50 (1.00) | 50/50 (1.00) (milk) |
| milk | 50/50 (1.00) | 50/50 (1.00) | 0/50 (0.00) [0.00, 0.07] (butter) |
| orange_juice | 50/50 (1.00) | 50/50 (1.00) | 50/50 (1.00) (chocolate pudding) |
| salad_dressing | 50/50 (1.00) | 50/50 (1.00) | 1/50 (0.02) [0.00, 0.11] (tomato sauce) |
| tomato_sauce | 19/50 (0.38) [0.25, 0.53] | 45/50 (0.90) [0.78, 0.97] | 50/50 (1.00) (bbq sauce) |

Failure stages by the frozen rule (`stats.py:classify_stage`; one label per episode, truth columns first):

| variant | success | side_effect | grounding | grasp | transport, place, predicate, agent_stop, no_act, other, instruction, invalid |
|---|---|---|---|---|---|
| all | 1117 | 2 | 217 | 164 | 0 |
| base | 378 | 2 | 45 | 75 | 0 |
| swap | 398 | 0 | 37 | 65 | 0 |
| task | 341 | 0 | 135 | 24 | 0 |

**The same 383 failures attributed by the last target grasp (from the rows).** Identity, the last grasp attempt's leader on a wrong body: 192 (base 43,
swap 37, task 112). Planner refused with the right body (the last call failed at `grasp_plan`): 165 (base 75, swap 65, task 25), by target butter 115,
cream cheese 37, chocolate pudding 10, alphabet soup 2, tomato sauce 1. Execution with the right body (lift): 24 (base 2, task 22). Side effect only: 2.
**The frozen `grounding` label over-counts identity:** `acted_on_wrong` is true when any executed attempt's leader is not the target, and the
clear-nearest-blocker handler's relocation is such an attempt by construction (its leader is a neighbour), so 219 of the 383 failures carry the flag
against 192 whose last grasp was on a wrong body. The label's description ("the first failed call acted on the wrong object") is the intended rule; the
code reads the flag. Both counts are given here; an amendment dated below the freeze line or a footnote in any citation is needed (Section 10).

**Butter as the target is 0 of 150** (base, swap, and the task variant of the milk task): every call fails at `grasp_plan`, "cartesian_collision@11/12"
for every box offset tried. The grasp planner finds no collision-free Cartesian approach to the 1.7 cm high box; nothing was perceived wrong (the leader
was on the butter in 115 of the 150). This is the executor's limit in this room, not the agent's; it costs 7.7 points of the headline (derived: 115 /
1500). A fix means a new arm name and a dated amendment (page §1, §6).

## 4. Paired and unpaired comparisons

Paired on the 600 states both arms ran (seeds 1–20 of every task and variant; parent-cluster bootstrap):

| a − b | collision-free success | BDDL success | questions per episode | time per episode (s) |
|---|---|---|---|---|
| full-ask − full-noask | **+0.112 [0.040, 0.197]** | +0.110 [0.040, 0.193] | +0.37 [0.24, 0.50] | +14.0 [9.5, 18.8] |
| full-noask − frozen-noask | **−0.053 [−0.125, 0.008]** | −0.052 [−0.122, 0.008] | 0 | −3.8 [−4.9, −2.8] |
| full-ask − frozen-noask | +0.058 [0.008, 0.123] | +0.058 [0.008, 0.123] | +0.37 [0.24, 0.50] | +10.2 [5.8, 14.9] |

Unpaired, macro over the ten tasks, tasks resampled jointly: full-noask-F − full-noask = +0.049 [−0.041, 0.163].

Matched comparison (page §3): on the 600 shared states asking raises collision-free success by 0.112 at 0.37 questions and 14.0 accounted seconds per
episode. Successes per hour of task time: full-ask 108.9 against full-noask 188.9; wall + answers 64.7 against 97.1. With two points per frontier the
"same success" and "same time" readings are the paired differences; no interpolation.

λ appendix (objective = collision-free success − time / λ; paired, a − b):

| a − b | λ = 60 s | λ = 150 s | λ = 300 s | λ = 1000 s |
|---|---|---|---|---|
| full-ask − full-noask | −0.122 [−0.224, −0.022] | +0.018 [−0.058, 0.102] | +0.065 [−0.007, 0.147] | +0.098 [0.026, 0.182] |
| full-noask − frozen-noask | +0.010 [−0.056, 0.071] | −0.028 [−0.096, 0.032] | −0.041 [−0.110, 0.020] | −0.050 [−0.121, 0.012] |

Derived: a question pays for itself when a success is worth more than about 130 s; the learning arm's 3.8 s saving pays for its 5.3 points only below
about 70 s.

## 5. Pre-declared predictions (page §4; a miss is a miss)

| statement | predicted | observed | met |
|---|---|---|---|
| full-noask collision-free success, base variant, protocol L | ≥ 0.60 | 0.756 [0.522, 0.936] | met |
| swap − base, full-noask | within ±0.10 | +0.040 | met |
| task − base, full-noask | within ±0.10 | −0.074 | met |
| full-ask − full-noask, seeds 1–20 | ≥ +0.10 at ≤ 1.5 questions per episode | +0.112 [0.040, 0.197] at 0.37 | met |
| full-noask-F against full-noask on the same tasks | within ±0.05 | +0.049 [−0.041, 0.163] | met (at the edge) |
| BDDL − collision-free, full-noask | ≤ 0.05 | 0.001 | met |
| full-noask ≥ frozen-noask, seeds 1–20 | ≥ 0 (the interval may include 0) | −0.053 [−0.125, 0.008] | **MISS** |

Six of seven met. The miss is the memory statement: with its own experience the agent did worse by 5.3 points than with the declared priors, on the same
states, with the same perception. Section 6 says why.

## 6. Why the frozen arm beat the learning arm (from the rows; the 600 shared states)

**Perception was identical.** Both no-ask arms left home grounding with 249 confirmed and 351 contested targets on the same states; the hot-started
corrector (loaded, k ≈ 0.19–0.24 against 0.04 fresh) changed no status. The difference is what the agent did with a contested target.

| on the 600 states | full-noask (learning) | frozen-noask (declared priors) |
|---|---|---|
| ObserveView runs (a second view, 3.5 s) | 54 | 797 (every contested target, ≈ 2.3 views each) |
| VerifyMarked runs (wrist yes/no on marks, 1.2 s) | 247 | 0 |
| acted on a contested target without any check | 98 episodes, 34 wrong | 0 |
| contested targets checked by a view: wrong leader at the grasp | 6 of 43 | 36 of 351 |
| contested targets checked by VerifyMarked: wrong leader at the grasp | 42 of 210 | — |
| home leader wrong → right by the time of the grasp | 79 | 114 |
| home leader right → wrong | 12 | 1 |
| status still contested at the grasp | 271 | 344 |
| accounted time per episode | 14.1 s | 17.9 s |
| collision-free success | 0.737 | 0.788 |

**The learned facts are true.** In the full arm the table learned within the run that a second view almost never flips a contested status
(ObserveView.resolves | tier S = 0.08, n = 109; declared 0.86), that VerifyMarked flips it more often (0.26–0.63 by condition; declared 0.60) and is
right when it does (0.82–0.97), and that a contested leader of a confusable name is right 0.73 of the time (GroundHome.right | contested,
confusable_unbound, n = 162; declared 0.30). The frozen arm's status at the grasp confirms the first fact: 797 views resolved 5 of 351 contested targets.

**The valuation is what fails.** D15 scores a check as success-if-it-resolves: `p_r = resolves × right + (1 − resolves) × p0`, then the lexicographic
rule (success, then questions, then time) and "ActRaised when no option raises the success beyond acting" (`decide.py` lines 160–183). Under the learned
numbers a view adds 0.08 × (0.76 − 0.73) to the success of acting at once, VerifyMarked adds more at a third of the time, and often nothing beats acting:
hence 247 wrist checks, 54 views and 98 unchecked grasps. But a view that does not flip the status still moves the votes: the frozen arm's views turned
114 wrong home leaders into right ones and only 1 right one wrong; VerifyMarked turned 12 right leaders wrong (a wrist "yes" on the wrong mark:
YesNoCheck.yes_given_wrong | wrist = 0.12, n = 61). The quantity the rule needs is P(the leader is right after the check | contested), which no entry
records; "resolves" is a proxy that undervalues the view and overvalues the mark check. The frozen arm did the more useful thing for a wrong reason
(a declared 0.86 that is 0.08 here); the learning arm did the less useful thing for a right reason. This is a defect of the rule's bookkeeping, not of
the memory's content, and it is the first decision the benchmark's memory changed measurably: −5.3 points, −3.8 s (page §4 last row: a MISS).

Per task (paired, 20 states each; from the rows): the frozen arm is ahead by 5 or more on base/tomato_sauce (13 vs 5), swap/cream_cheese (17 vs 8),
task/alphabet_soup (20 vs 7) and task/cream_cheese (16 vs 8); the learning arm on swap/alphabet_soup (20 vs 15) and swap/chocolate_pudding (13 vs 7).

## 7. What the agent did (from the rows, full-noask unless stated)

**Identity errors have a structure.** 243 of 1500 episodes (16.2 %; base 48, swap 44, task 151) had a target grasp attempt on a wrong body. By grasp
attempts (target → body): cream cheese → butter 83, tomato sauce → ketchup 48, alphabet soup → cream cheese 36, tomato sauce → bbq sauce 33, butter →
cream cheese 20, butter → chocolate pudding 15, alphabet soup → milk 12, alphabet soup → nowhere 10, alphabet soup → butter 7, bbq sauce → ketchup 7.
Look-alike boxes and look-alike red bottles; the task variant is worst because its targets are the objects placed least prominently for the fixed home
camera. In 46 episodes (base 15, swap 1, task 30) no candidate landed on the true target at all (a perception miss, 3.1 %).

**The agent's doubt is sound.** Status confirmed at home: 626 episodes, the home leader on the right body in all 626, success 0.896. Status contested:
874 episodes, the leader wrong in 368 (success 0.359) and right in 506 (0.838). Every identity error of the run happened under a contested status; a
confirmed status was never wrong. The table recorded the same: GroundHome.right | confirmed, confusable_unbound = 0.99 (n = 483) against contested 0.73.

**What a wrong grasp looks like to the executor.** Of 1587 target grasps: 1116 took the target and finished; 315 were refused by the planner (nothing
touched); 69 took another body and failed at lift (the named object did not rise: privilege P2, Section 8); 49 closed on nothing (the believed pose was
empty); 28 took the target and lost it at lift; 5 at transport; 3 mixed; 2 at closing.

**Verdicts.** success 786 (all true), failure 381 (all false), ambiguous 333 (331 true, 2 false). The physical witness is the executor's stage check
(P2); this agreement is the privilege's, not the perception's.

**Handlers.** clear_nearest_blocker ran in 158 episodes, moved the neighbour in 111, and the episode then succeeded in 52 (0.33): a "blocked" conclusion
is more often the target's own pose than the neighbour. reperceive_then_grasp booked 87 outcomes.

**Questions (full-ask).** 222 questions in 600 episodes (0.37 per episode, never two in one): 207 "which" over marked candidates (answers A 101, B 83,
C 9, none 14), 15 "on the table?" (yes 15). The leader at the grasp was wrong twice in 600. In 24 episodes the agent concluded the target absent after
the answer and did not act (task/salad_dressing's tomato-sauce target 20, base/tomato_sauce 3, task/cream_cheese 1); on the same states the two no-ask
arms succeeded 0 and 1 times, grasping toward the ketchup or the bbq sauce; in 13 of the 24 no candidate had landed on the target. Asking turned a
wrong grasp into an honest stop there.

**What the memory holds after 1500 episodes** (37 Beta entries and one cost, all tentative; n ≥ 100): Act.success | ok, tall 0.83 (633); | ok, flat 0.35
(510; the butter); | ok, medium 0.72 (125); GroundHome.right | confusable_unbound, confirmed 0.99 (483), contested 0.73 (162); VerifyMarked.resolves 0.31
(not all visible, 3+ candidates, 203), 0.26 (all visible, 2, 151), 0.63 (not all visible, 2, 150); ObserveView.available | S 0.98 (110),
ObserveView.resolves | S 0.08 (109); Reliability.weight | yes, wrist 0.98 (519); YesNoCheck.no_given_right | wrist 0.00 (516);
Handler.clear_nearest_blocker.success | blocked2+, tall 0.36 (101); cost:Act 11.1 s (1589). The plan choice never left `direct` (the relocation plans'
temporary region is the living room's and is infeasible here), so the plan-level memory had no decision to change in this room.

## 8. What the numbers depend on

**End-to-end, no hand in the loop, no LLM at run time.** Instruction parsing (lexicon), SAM3 and Molmo perception, candidate merging and status, the
capability table and the D15 rule, pyroki IK and RRT-Connect planning, the executor, the verdicts and the memory updates ran without intervention; the
only text answered by a person is simulated (P3, the ask arm only).

**Simulator inputs inside the agent's process, as declared (P1–P4).** P1: the planning state takes an object's xy and a box's yaw from perception, its
height, tilt and a can's or bottle's yaw from the true state (`estimate_to_state`). P2: the executor's stage checks read the named object's true pose
(pushed, rise, drift, in the basket); the success labels the table learns from come from them, and a grasp of the wrong body is caught at lift because
the named object did not rise (69 times here) — on a real robot it would not be. P3: the simulated task giver answers from the true identities (222
answers in full-ask). P4: the objects' dimensions were measured from the simulator into `specs_libero_object.json`; the grasp planner and the collision
copy use the true geometry at the perceived pose. Also: rendered RGB and noise-free depth, exact camera calibration and proprioception, the basket's
pose read from the simulator's site, the table height measured from the resting objects, the robot started at the pilot's home configuration.

**Truth boundary.** Initial states, landing labels, the BDDL predicate and the side-effect measurement are in `*.eval.jsonl` only; agent rows pass
`guard_bench_record`.

**Two memories without stamps.** The amodal corrector (a tool memory) and the environment knowledge are not covered by the per-entry stamps (B-0056 (5));
the corrector learned in the living room was loaded and used here (k ≈ 0.19–0.24 against 0.04 fresh). No effect on grounding was measurable (identical
statuses, Section 6), but it is the one memory that crossed the room unchecked.

*Added 2026-10-14 (B; from the stores and the step rows, no new run).* The same two memories made the learning and the frozen arm unequal in a way the
design did not intend. The frozen arm's `learn = False` stops the capability table only: the corrector, the environment knowledge (extents) and the
cases are written in every arm (`loop.py`: `corrector.frozen` and `learn_knowledge` follow `--memory-freeze` / `--memory-off`, not the arm). So
frozen-noask learned its corrector within the run from zero (228 contact observations), while the three hot-started arms began with the living room's
143 observations (medium | low 40, flat 102, medium | mid 1; none for tall objects) and kept learning (full-noask: 1034 updates). Final k per bin,
full-noask / frozen-noask: medium | low 0.243 / 0.234; tall | low 0.195 / 0.077 (691 / 205 observations); the flat bins (0.015, 0.048, −0.005) exist
in the learning arm only. The correction is k × D along the viewing direction, D the cloud's depth extent (median 36 mm for the tall bin, 62 mm for
medium): over the run the correction applied to tall objects was 6.1 mm at the median in full-noask (p90 11.1 mm) against 1.5 mm (p90 3.9 mm) in
frozen-noask, and at the end of the runs the two arms' tall | low corrections differed by 4.3 mm at the median D. The environment knowledge differs
likewise (extent records medium 89 / flat 178 / tall 519 against 7 / 13 / 198; the extent check uses 2 × p90 after 5 records). Neither memory enters
grounding (Section 6: identical statuses in the two arms), the corrections are below 1 cm, and their effect on grasp success was not measured. Recorded
as a known issue (Section 10, item 4): "frozen" held for the table only, and the hot start carried unstamped tool content into the room.

## 9. Reading

- The agent, unchanged from the living room, completes 1500 LIBERO-Pro episodes at 0.745 collision-free success and holds under the two perturbations
  (swap +0.04, task −0.07) where the cited fine-tuned policies are at 0–0.17; it is below ASPIRE's cited 0.98 / 0.95, which has an offline fix loop and
  an unreleased collision-free column.
- Failures are attributable: half identity (look-alike pairs under a fixed far camera), 43 % a planner limit concentrated on one object (butter), 6 %
  execution. The agent's own status separates the two: every identity error was under "contested".
- Questions work: +11 points at 0.37 questions per episode, two wrong grasps in 600, and an honest stop where the target was never seen. Under the 30 s
  charge the throughput halves; the break-even is about 130 s per success.
- The memory statement missed: learning within the run made the agent check less and act sooner, saving 3.8 s and losing 5.3 points. The learned rates
  are right; the rule values a check by whether it flips the status, which is not what a second view does. This is the benchmark's main finding about the
  memory and a concrete defect to fix before the kitchen (Section 10).
- The hot start from the living room contributed nothing by design (T entries ignored, B entries weak), so the learning seen here is within-run only.

## 10. Open items

1. **D15's valuation of checks** (Section 6): record P(leader right after the check | contested) per check and condition and let the rule use it; ask
   A for the spec wording; pre-declare before the kitchen chain. Amendment candidate for `docs/capability-agent-v12-spec`'s successor.
2. **The `grounding` label** (Section 3): count the target's grasp attempts only, or footnote the 219 / 192 pair wherever Table B2's stages are cited.
3. **Butter** (Section 3): the executor's Cartesian approach to a 1.7 cm box; fix under a new arm name with a dated amendment, re-run the three butter
   tasks (150 states).
4. **Corrector and knowledge stamps, and the frozen arm's scope** (Section 8; extended 2026-10-14): stamp both memories under the read rule, and let a
   frozen arm freeze the corrector and the knowledge as well (today `--memory-freeze` does, the arm does not), so that "frozen" means every memory;
   until then frozen-noask reads "table frozen, corrector and knowledge learned within the run".
5. **Perception recall**: 46 targets with no candidate; the camera-set experiment of B-0056 (c) addresses the same cause.
6. VLA replay rows (separate spec) and Commission2 remain as planned.
