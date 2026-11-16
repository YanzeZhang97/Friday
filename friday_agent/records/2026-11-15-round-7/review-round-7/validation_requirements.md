# Validation requirements for the hand-over of session 0010

This lists, for each finding (F#, in `review.md`) and each hypothesis, the record or run that would show it right or wrong, and what
that record would hold in each case. It decides nothing about which runs are made.

## Terms

- **Bundle C:** the bundle 0039 ran (hash 2912584f…).
- **Start 2:** the start of 0035–0039. Bottle B is in the volume at (0.458, -0.0495) and bottle A is outside at (0.5679, 0.3494).
- **Start 1:** the start of 0032–0034.
- **Scene variants seen with start 2:**
  - S-none: nothing moves (0035).
  - S-front: A goes to about (0.86, 0.05) (0036).
  - S-path: A goes to (0.4603, -0.05) between steps 940 and 980, while the hand is at the bar (0037–0039).
  - The variant is read afterwards from the account's `changes` (by scene, obs 3) and from the monitor's `bottle_gone_from_place`.
    It cannot be chosen; register it after the run.

## A. Reads of records that already exist (no run needed)

| id | tests | where to read | right if | wrong if |
| --- | --- | --- | --- | --- |
| A1 | that bundle C is the session-0010 hand-over (review §0) | the hash registered for the session-0010 hand-over | equals 2912584f…6fb4d7 | differs: then 0039 is not this hand-over's run, and F1–F3 apply to another bundle |
| A2 | F1: why the first pull of 0039 ended | 0039 stdout `pull pull-0 end=…`, `report.pulls[0].end`, the segment list | `end=budget` after the last segment started with ≥ 90 steps left | `stalled`, `cancelled by the monitor` or `lost`: then the drawer or the grasp, not the budget, stopped it, and `opening`'s contradiction is a real counterexample |
| A3 | F1: that the second pull sent nothing | 0039 stdout `pull pull-1 end=budget`, no `pull … seg` line after it; steps.csv shows no step after 2950 | as stated | any segment or control step: then F1's "no control step" is wrong |
| A4 | F4 / lesson 1: which seed answered the neck pose at 1198 | 0039 search.jsonl, the search at 1198: the candidate's evidence `neck IK seeds: …`, its `lift`, `yaw` and place; solver-call count of that search | `observed: no answer, start: answered`: the seed decides (lesson 1 has a record) | `observed: answered`: the solver did not repeat the 0038 answer; lesson 1's premise is not what made the difference |
| A5 | F2: the raised carry in 0039 and where the 1304 steps went | 0039 search.jsonl binding at 1198 (`lift`); program result / stdout of the relocation at 1198→2502: each `move` label (`bottle-*`, `home-via`, `home-high`, `home`, `home-joints`) with its tries and steps, set beside 0034 349→1503 | lift ≈ 0.203, and the extra ≈150 steps fall in the raised legs (`bottle-lift2`, `bottle-carry-*`) and the longer path to (0.66, 0.31) | lift 0.14, or the difference lies in other moves (return to start, retries): then the cause in F2 is wrong |
| A6 | F5: hand_released support | 0034 / 0035 / 0036 / 0037 search.jsonl at the relocation step: is `ee` / `holding_handle` among the predicted facts? | not predicted: the entries are observations, as the review says | predicted and compared: the entries are checks and the evidence file at hand is incomplete |
| A7 | F7: monitor region | 0033 and 0036 trace/monitors.jsonl, from the scene's move to the end: `feature.bottle` refs and the candidate medians | the bottle at x ≈ 0.86–0.87 is absent from the monitor's bottle list (bottle_ok drops x > 0.85) while the model's `bottles` has it | the monitor lists it: then `bottle_gone_from_place` came from the > 0.25 m move alone |

## B. Runs

Each run is registered with: bundle, ordering, start, scene variant (after the fact), the control step of every judgement, and the
fields named below.

### B1. Bundle C, start 2, guided: the step budget (F1, F2, F3)

- **Hypothesis H-F2:** with bundle C, an S-path run ends without a declaration whenever the relocation from the bar takes
  R > 1195 control steps. It can be declared when R ≤ 1195, and the declaration lands at about 1795 + R.
- **Record per run:** R (judgement step of the second relocate_bottle minus 1198), the place and lift of that binding, the steps
  left when each grasp and pull was chosen, each pull's `end`, the planner's `why`, termination_reason, declaration.
- **Right if:** every S-path run with R > 1195 ends at program_end or step_budget, undeclared, with a pull that ends `budget`; and a
  run with R ≤ 1195 reaches `drawer_opening` ≥ 0.14 and is declared.
- **Wrong if:** a run with R > 1195 is declared (the other durations were shorter than recorded), or a run with R ≤ 1195 is not,
  for a reason other than steps.
- **Also note in S-path:** whether the 6-execution bound is reached again. The pull is executed twice when the first is cut short.
- **For S-none and S-front:** expected_outcomes says relocate -> grasp -> pull at step 0, goal about 1360, declaration about
  1440/1450 (as 0035/0036). Wrong if anything else.

### B2. A revised bundle with a steps_left condition (F1's new entry; for whoever revises)

- **Same start and scene as B1 (S-path).**
- **Right if:** no skill is executed whose `cost_steps` (or the condition's own figure) plus about 90 exceeds the steps left. The
  planner ends with "no sequence …" at the first search where nothing fits. No two executed steps share the same at_step (no
  executed step that sends nothing). In S-none and S-front the run is as in 0035/0036, so the condition excludes nothing that fit.
- **Wrong if:** a pull is executed and ends `budget`; or, in S-none/S-front, the condition fails a pull or grasp that had its steps.
  That would mean the figure it uses is too high; the recorded pull needed 162–171 steps and the declaration 90 more.

### B3. Any run where a relocation starts from the held bar (F2 cause, `cost_steps`, hand_released)

- **Record:** R, lift, place, and the per-move steps (as in A5). Also the effect verdicts for `holding_handle` and `ee`.
- **Right if:** R follows lift and place: raised carry and/or (0.66, 0.31) near 1300; unraised to (0.61, 0.25) near 1150. Both
  hand_released facts are confirmed.
- **Wrong if:** R does not follow them, or `holding_handle` or `ee` is contradicted.

### B4. M1 / lesson 1 / F4 cache (needs an S-path run or any run where the observed seed fails)

- **Record:** the `neck IK seeds` text of every relocation candidate, the solver-call count per search, the fallback count.
- **Right (lesson 1) if:** a pose with `observed: no answer, start: answered` is executed and reaches `bottle-pre-0`, and the step is
  as_predicted.
- **Wrong if:** such a pose ends in `pre-grasp not reached` or `grasp pose not reached`. That is lesson 1's own refutation.
- **Cache (F4) is wrong in practice if:** a pose answered `None` early (for example from the bar) is asked again after the hand is
  home and the text shows `cached` with no candidate, while a fresh call would answer. To see it, the record must show the seed per
  call (it does not now).
- **Bound:** more than 24 fallback calls in an episode would contradict changes.md's expectation.

### B5. A start where a standing thing lies 0.07–0.097 m from the carry path (M4, lesson 3, F9)

- **Record:** the binding's `lift`, the `blockers` in its evidence, the verdict of `placed`, and `changes`.
- **Right if:** the carry is raised (lift > 0.14) when d < 0.095, and the passed bottle is unchanged afterwards (no robot change,
  placed confirmed).
- **Wrong if:** the passed bottle is toppled or moved by the robot. Or the raised end has no IK answer and the bottle gets no
  candidate where an unraised carry would have had one: that is lesson 3's refutation case.
- **Missing case:** a pass at d 0.095–0.097 m stays unraised and is the untried case.

### B6. A start where (0.61, 0.25), (0.58, 0.27), (0.66, 0.31) and (0.68, 0.22) are blocked or unreachable (M3)

- **Record:** the bound place, the status of `place_tried` (unknown expected), `placed`, and the monitor events.
- **Right if:** (0.57, 0.35) is bound, the bottle stands there afterwards and nothing near it moves.
- **Wrong if:** it falls, or a neighbour moves.

### B7. A start where a bottle in the volume gets no candidate (M2, lesson 2, F8)

- **Record:** stdout `relocate_candidates: no candidate …` with its per-place reasons, and the account's `revision_request.evidence`.
- **Right if:** the account carries the reason of the last search that had none.
- **F8 is shown if:** a later search offered a candidate, the episode then ended without the goal, and the old reason still appears.

### B8. Whenever the monitor cancels a skill for a bottle (F6, F7)

These cannot be provoked; register them when they occur.

- **F6, record:** the monitor request and event (`bottle_lying`, `bottle_displaced`, `bottle_dropped`, `bottle_in_drawer_path`),
  the step's execution status, and its judgement.
  - **Right if:** the execution status is never `cancelled`, and the judgement follows effects, completion and deviation only. For
    example, a grasp next to a displaced bottle would be judged `deviated`, not the declared `failed`.
  - **Wrong if:** a step shows execution `cancelled` with that reason.
- **F7, record:** a scene move of under 0.25 m with the hand more than 0.20 m away.
  - **Right if:** the monitor reports `bottle_displaced` and cancels, while the model's `changes` says `by scene` and the step is
    as_predicted. The two disagree.
  - **Wrong if:** both are silent, or both blame the robot.

### B9. A bottle entering the drawer's path during the pull (hand_released from a pitched hand; expected_outcomes "Weak")

- **Record:** monitor `bottle_in_drawer_path`, the pull's end and judgement, the next sequence, and the relocation's start pose
  (pitched hand at an open drawer) with its effect verdicts.
- **Right if:** the relocation is offered from the pitched hand and `holding_handle` (False) and `ee` are confirmed.
- **Wrong if:** no relocation is offered, or it fails from that pose.

### B10. Start 1 and the neutral ordering (other lines of expected_outcomes.md)

- **Start 1, nothing moves:** grasp -> pull, then pull; goal about 520.
- **Start 1, a bottle moves into the path during the grasp (as in 0034):** relocate -> grasp -> pull from the bar, one revision,
  unraised carry (nearest pass 0.111 m), goal about 2020.
- **Neutral ordering on start 2:** the same sequences as guided.
- **Wrong if:** the sequences or steps differ.

## C. What a record must hold so that these can be judged

- **Per relocation:** the binding (x, y, place, yaw, lift), the `neck IK seeds` text, and per-move step counts. A5, B1, B3, B4 and
  B5 need all of these.
- **Per pull:** the `end` reason, and the steps left when it was chosen and when it ended. A2, B1 and B2 need these.
- **Per search:** solver calls and fallback calls (B4).
- **The monitor's bottle candidates** at each check after a scene move (A7, B8).
