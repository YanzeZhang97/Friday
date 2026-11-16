# Review of the skill model handed over in session 0010 ("Open the middle layer of the drawer")

**Sources.** I used `handed_over/` and the records at hand: `evidence/index.md` and `evidence/0032.json`–`0039.json`. These hold the
judgements, the effect verdicts, the deviations, the revisions, the monitor events and requests, and the model's own account. Not at hand:
search.jsonl, stdout, program results, frames, INDEX.md, and every episode before 0032. Where the hand-over cites those, I write
"not at hand" and neither confirm nor deny it.

**Labels.** **verified**: a record at hand, or the cited lines of the hand-over, show it. **hypothesis**: the records only agree with it.

## 0. Which record is the run of this hand-over

- 0039 ran bundle C (hash 2912584f…). 0038 ran B (4257f95d…) and 0032–0037 ran A (36868df0…). No record names the session that made C.
- Two texts in the 0039 account have the form of this hand-over and not of B:
  - The `revision_request.what` ends with "steps_left 40". That is `conclude_inner`, program.py 2715; 0038's ends at "moved []".
  - The skill lines read "execution done". That is M5, `exec_status` 332-346; 0038's read "execution None".
- So I take 0039 to be the first run of this hand-over (**hypothesis**, strongly supported; the bundle hash of session 0010 decides it). No
  document of the hand-over mentions 0039.
- 0039 had the 0038 start and scene again (**verified**): step 852 has relocate_bottle key 6446e1995689 (as 0035–0038); the
  account has the scene's move "[0.5679, 0.3494]->[0.4603, -0.05] by scene (hand 0.3329 m, obs 3)" (as 0038); the monitor raised
  only `bottle_gone_from_place` at 1060 (as 0036–0038).

## Findings, most important first

### F1. No entry weighs a skill against the steps left; 0039 ran out of steps (verified, one part hypothesis)

**0039 step by step** (evidence/0039.json):
- 852: relocate_bottle as_predicted.
- 1198: grasp_handle as_predicted; revision 1 to relocate_bottle -> grasp_handle -> pull_drawer.
- 2502: relocate_bottle, started from the held bar, as_predicted.
- 2847: grasp_handle as_predicted.
- 2950: pull_drawer judged failed. `drawer_opening` contradicted, completion fails, execution `done`.
- Revision 2 to `pull_drawer`, executed and judged failed again at 2950.
- The planner ended with "the bound on executed steps is reached (6)": program_end at 2950, declaration unknown. The account gives
  opening 0.0673 (held) and steps_left 40.

**Where the parts disagree:**
- `facts.steps_left` is observed (program.py 1351). No condition, predict or candidates function reads it; only `conclude` does (2623).
- Effect `pull_drawer.opening` (`pull_predict`, 2219-2221) predicts max(0.147, opening) however few steps are left.
- `pull_drawer` (2278-2280) stops before any segment when fewer than 90 steps are left. `pull_execute` (2401-2403) then returns
  `done` ("pull ended: budget"). Predict and execute disagree about the same binding.
- The second pull sent no control step. Both pull entries have at_step 2950, and the episode ended at control step 2950. With 40
  steps left, the code's only exit from `pull_drawer` is "budget". That pull used the 6th execution and revision 2.

**Hypothesis:** the first pull (2847→2950, 103 control steps, ending at 0.0673) also ended by "budget". The record shows execution
`done`, no monitor request, holding_handle True at the end, and an opening below every stop seen. The stdout line "pull pull-0
end=…" that would show the reason is not at hand.

**Entry.**
- **New** condition reading `steps_left` on pull_drawer, and on the skills in front of it. No entry reads that fact, and the effect
  held in every pull that had its steps (0032 520, 0033 520, 0034 2020, 0035 1360, 0036 1360).
- **Update** of `pull_execute`, so that a pull stopped by the budget is not reported `done`.
- Neither change would have reached the goal in 0039. At 2502 (488 steps left), grasp + pull + declaration need about
  345+165+90. The condition would only have ended the episode earlier with "no sequence". F2 decides the outcome.

### F2. In a 0038-like scene the forced sequence fits only if the relocation from the bar takes at most ~1195 steps (verified arithmetic; cause hypothesis)

Control steps between judgements at hand:

| what | steps | records |
| --- | --- | --- |
| relocation from home | 852 | 0035–0039, step 852 |
| first grasp | 345–350 | 852→1198 in 0035–0039; 1503→1853 in 0034; 2502→2847 in 0039 |
| pull to the stop | 162–171 | 0035/0036 1198→1360; 0034 1853→2020; 0032/0033 349→520 |
| pull end to declaration | 90 | 520→610, 1360→1450, 2020→2110 |
| relocation from the held bar | 1154 / **1304** | 0034 349→1503 / 0039 1198→2502 |

- The budget in the records is 2990 control steps (0038: 1198+1792; 0039: 2950+40).
- 852+346+R+345+162+90 ≤ 2990 gives R ≤ 1195. 0034's 1154 fits; 0039's 1304 does not.
- `relocate_bottle.cost_steps` 870 is the duration from home. **Update** it (existing entry). It only breaks ties within 0.05
  (skill_guide §5), so it would not have changed 0039.
- Why 0039 took 150 steps more than 0034 is not at hand.
  - 0039's place was (0.66, 0.31) (account). The code raises that carry: the placed bottle (0.6092, 0.2454) is 0.013 m from the
    straight path, giving lift ≈ 0.203.
  - 0034's place was (0.61, 0.25), with an unraised carry (changes.md M4: nearest pass 0.111 m).
  - That the raised carry and the farther place cost the difference is a **hypothesis**.

### F3. expected_outcomes.md, "A start like 0037/0038", against 0039

| expectation | 0039 | verdict |
| --- | --- | --- |
| step 852 as in 0038 | same key, same effects confirmed (ee included) | right (verified) |
| at 1198: relocate->grasp->pull, revision 1, one pass | revision 1 at 1198 to that plan; passes 6 = searches 6 | right (estimate 0.52 not at hand) |
| binding: bottle (0.4603, -0.05), place (0.66, 0.31) | account: [0.4603, -0.05]->[0.66, 0.31], seen at (0.6589, 0.3051) | right; lift and yaw not at hand |
| neck evidence names the seeds | in search.jsonl, not at hand | open |
| from the bar: holding_handle false, ee home, moved and placed confirmed; "relocated … by robot (intended)"; first bottle unchanged | 2502: six facts confirmed; robot changes 0 | right (verified) |
| relocation takes 1150–1250 steps | 1304 | **wrong** |
| grasp ≈ 2400, pull ≈ 2750, goal ≈ 2900–2960 | grasp chosen after 2502, pull after 2847, goal never observed (0.0673) | **wrong** |
| ends by the budget, no declaration; the guard may cut the pull | program_end, unknown, 0.0673 | right on the outcome; the 6-execution bound that ended it was not foreseen |
| ≤ ~20 solver calls in planning | 14 | agrees |
| "what would show me wrong" (no sequence at 1198; widened search at step 0; > 24 fallbacks) | none occurred | not shown wrong |

The hand-over named the budget as the expected failure, and none of M1–M5 addresses it (changes.md).

### F4. M1 / lesson 1: the relocation was offered at 1198; which seed answered is not shown

- **Verified:** 0038 ended at 1198 with "no sequence" (evidence/0038.json planner_end). In 0039 the planner revised at 1198 to a
  plan that begins with relocate_bottle and ran it from the bar as_predicted (2502). The lesson's refutation case did not occur.
- **Hypothesis:** the start seed was the one that answered. diagnosis D1 left two explanations open: the seed decides, or the solver
  does not repeat. Planning solver calls went from 10 (0038) to 14 (0039), which fits both. The "neck IK seeds" evidence of the
  0039 search at 1198 would settle it.
- **Cache key (program.py 689-696):** the key is position|quaternion, not the seed, and `None` is cached.
  - `relocate_bottle.reachable` claims a call "seeded with the observed joints". In fact an answer from an earlier observation's
    seed is reused for the rest of the episode.
  - Once IK_FALLBACK_MAX is reached (646-647), a one-seed `None` stays cached for good.
  - `grasp_handle.reachable` (2036) shares the cache and the fallback, and its claim does not say so.
  - The place pose is seeded from the neck answer j1 and the carry end from j2 (1448-1453), not from the observed joints as the
    `yaw` text says.
  - None of this was triggered in 0039 (14 calls). Consequences are a hypothesis. **Update** the claim and check of both
    `reachable` conditions.

### F5. Support entries that the records at hand do not show

- **`relocate_bottle.hand_released`.**
  - The entries "0034 step 1503" and "0035/0036/0037 step 852" quote EE and gripper values. At those steps the records at hand
    compare neither `ee` nor `holding_handle` (only bottle_in_sweep, bottles_in_sweep, moved, placed).
  - They are observations that are not at hand, not checks of the effect. They are 4 of the 5 entries behind its 0.857.
  - Checks at hand: 0038 step 852 and 0039 step 852 (ee), and 0039 step 2502 (ee, and holding_handle False). 2502 is the first
    check that starts from the bar.
- **`relocate_bottle.carry_clear`.** "0022" and "0023" cite previous/diagnosis.md; the condition's own scope calls them "records not
  at hand now". They count as 2 of its 19 entries.
- **Records before 0032.** Every entry citing 0005–0031 rests on records not at hand, and I checked none of them.
- **Entries for 0032–0038.** They agree with the judgements and verdicts at hand. The numbers in them (margins, readings,
  positions) are not at hand.

### F6. The declared `on_cancel` reasons never act (verified in code; consequences hypothesis)

- The planner looks up a reason only when `execute` returns `cancelled` (skill_guide §4). No execute function does:
  relocate_execute 1860-1881, grasp_execute 2136-2170, pull_execute 2385-2403.
- In 0032–0036 the monitor cancelled each pull (pull_stalled), and each pull step shows execution `done`.
- So `bottle_lying -> failed`, `bottle_displaced -> failed` and `bottle_in_drawer_path -> failed` never apply. Steps are judged only
  on effects, completion and deviation.
- **Hypothesis:** a bottle displaced near the hand during a grasp would be judged `deviated` rather than `failed`. No bottle cancel
  occurred in 0032–0039.
- **Entry:** update the three execute functions (or the checks).

### F7. Monitor and model watch different tables and attribute changes differently (verified in code; consequences hypothesis)

- **Region.** The model's `BOTTLE_REGION` is x 0.20–1.10, y −0.60–0.60 (program.py 169, change S2). The monitor's `bottle_ok`
  is x 0.30–0.85, y −0.35–0.45 (monitor_spec 82-85).
  - The bottle the model kept at x 0.8597 / 0.8598 (0033 / 0036, program.py 164-167) is dropped by the monitor.
  - The monitor's `bottle_gone_from_place` at 200 (0033) and at 1060 (0036) agrees with that, and equally with a move longer than
    displaced_max_m 0.25. Which candidates the monitor saw is in monitors.jsonl, not at hand.
- **Who moved it.** The model blames the robot when the hand passed within 0.20 m (ATTRIB_R). The monitor raises
  `bottle_displaced` and cancels for any move of ≤ 0.25 m from a place the hand did not take, at any hand distance (558-584).
  The scene's moves in 0034 and 0037–0039 were ≈ 0.41 m, so both stayed silent. A scene move under 0.25 m was never seen.
- **Tolerances.** `placed` lists a standing bottle within 0.05 m of a place (PLACE_TOL), but `placed_upright` compares within
  0.03 m. Set-downs at hand were about 0.005 m off.
- **Agreement shown (verified).** In 0039 the second set-down was 0.082 m from the first placed bottle, after the raised carry. The
  monitor raised nothing new and asked for nothing.

### F8. M2 / lesson 2 can leave a stale reason in the account (verified in code; never tried)

`STATE["reloc_none"]` is set at 1583 and never cleared; `conclude` appends it (2719-2720). If a search with no candidate is followed
by one with a candidate, the old reason still reaches the final account. This did not happen in 0039. **Entry:** none in the model;
the account only.

### F9. M4 / lesson 3: the threshold is 2 mm inside the gap the lesson names; nothing passed in the band

Lesson 3 says to put the threshold at the nearest success seen, which is 0.097 m (0021, not at hand). The code uses
`d < CARRY_CLEAR` with 0.095 (185), so a pass at 0.095–0.097 m stays unraised and untried (**verified**). In 0039 the passes were
about 0.108 m and 0.013 m (computed by the code from the account's positions); M4 changed nothing there, as changes.md expected.

### F10. M3 never tried; M5 works

(0.57, 0.35) was never bound in 0032–0039. M5 works: the 0039 account reads "execution done" for all six steps (**verified**).

### F11. pull_drawer's parameters are not what its execute uses (verified in code; agreed in every run)

`from_opening` and `path` come from the facts and from `STATE["t"]` (2190-2201). `pull_execute` uses `opening_at_grasp +
STATE["pull_disp"]` and `STATE["t"]` instead (2390-2394). They agree in every record at hand. They would differ after a re-grasp at
another opening.

### F12. `opening` and `depth_like_records` after 0039

- **`opening`** was contradicted twice at 2950 (**verified**). In-episode the planner already counted those steps against it (§5).
  - Adding 0039 to the declaration's counterexamples would lower the reliability for a budget cause (F1), not a drawer cause.
  - **Update** `opening.scope`. With F1's condition, 0039 falls outside the claim.
- **`depth_like_records`.** 0039's grasp depth is not at hand, so 0039 is neither for nor against it.

## Item 3: where each lesson and change belongs

| lesson / change | entry | update or new | why |
| --- | --- | --- | --- |
| M1, lesson 1 (other seeds) | `relocate_bottle.reachable` (check, claim), parameter `yaw`; also `grasp_handle.reachable` | update | same condition, wider solver query; grasp's check changed silently (F4) |
| M2, lesson 2 (say why) | none (stdout and `conclude`) | not a model entry | changes no condition, effect or parameter (F8) |
| M3 (fifth place) | parameters `place_x`/`place_y`; scopes of `place_tried` and `place_clear` | update | a new value of an existing parameter; `relocate_place_tried` gives unknown there (1644) |
| M4, lesson 3 (0.095) | parameter `lift`, condition `carry_clear` | update | same rule, new threshold (F9) |
| M5 (`exec_status`) | none (`past()`, `conclude`) | not a model entry | bookkeeping |
| lesson 4 (check fixes) | none | not a model entry | a procedure of the session |
| 0038 step 1198 as a scope note of `reachable` | `reachable.scope` | update, not a counterexample | the condition was never judged there; agreed |
| reliabilities in changes.md | support lists | (arithmetic agrees: e.g. holds_bar 22/24, depth 20/23, carry_clear 20/22) | 4 of hand_released's 5 entries are not checks (F5) |
| 0039 budget | new condition on `steps_left`; `pull_execute` | new; update | F1 |
| 0039 durations | `relocate_bottle.cost_steps` | update | F2 |
| 0039 pulls contradicted | `pull_drawer.opening.scope` | update | F12 |
| on_cancel never applied | the three `execute` functions | update | F6 |
| monitor region, attribution | monitor_spec `table_*`; or `BOTTLE_REGION`/`ATTRIB_R` | update (one side or the other) | F7 |

Tests for each item are in `validation_requirements.md`; these findings are input to experiments, not a verdict.
