# Diagnosis of records 0001 and 0002

Both records started from the same start (task.md). **0001** is an operator's look-only program (`source/program.py`):
- it ran 18 control steps and attempted nothing;
- it ran no planner and no monitor (`run.json` mode `collection_only`);
- `feedback.md` says the task was not completed at its end. **Verified**: nothing was attempted.

0001 is no evidence about the model, apart from the start it shows. **0002** ran my hand-over (bundle B).

## What 0002 shows against the model (verified unless marked)

| what | record | model said | verdict |
| --- | --- | --- | --- |
| observation 0 | search.jsonl line 2 | facts known | 10 facts known, none unknown: bottle upright at (0.5794, −0.0113), top 0.1461; cabinet_top z 0.2155, x [0.2887, 0.4849], y [−0.3462, −0.1781] ('cabinet' score 0.234) |
| search 0 | search.jsonl line 3 | estimate 0.5, all conditions hold | as expected: 3 candidates, reachable margin 0.692 (yaw 90), chosen p0.0.1 |
| execution | search.jsonl line 6, stdout | grasp, carry, set down, release, return | done: grip reading 0.178; carry z 0.4115; blocked, 0.0134 short; bottom at release 0.2169 against the top's 0.2155 |
| effect on_top | search.jsonl line 6 | bottle_on_top, held, bottle_where | all three confirmed; completion holds; deviations []; judged as_predicted |
| goal | line 7 | holds after the skill | observed at step 1145; frame TF9G (keyframe 000095) shows the bottle standing on the cabinet |
| other things | changes [] at step 1145 | no unwanted change | bowl median moved 0.006 m, plate 0.0002 m; frames 3ZRZ (step 0) and TF9G (step 1145) show the same layout |

## D1. Completion was never declared (concerns: the monitor's request and the composition at the end)
- **Record.** 0002 `episode.json`: `termination_reason` program_end, declaration `unknown`. Digest:
  - steps 15–705: 47 checks `not_supported`;
  - steps 720–1140: 29 checks `supported`, all with request `continue`.
- **Explanation A (verified in source).** `previous/monitor.py` never returns `declare_done` (its own comment says so), and `monitor_spec` gave `confirm_hold_steps` "unused".
- **Explanation B (verified in source).** `finish` was null. After the goal was observed at step 1145 the program sent no further control step, so a monitor waiting for a scene at rest would never have been called.
- **Not an explanation.** That the monitor could not judge: 76 checks, none invalid (monitors.jsonl `validity.valid` true).
- **What tells it apart next time.** monitors.jsonl shows `request: declare_done`, then a `forced: true` row, and episode.json shows the declaration.
- **Change rests on A and B.** Monitor N1, Execution E2.

## D2. Moves that ran into their step limit (concerns: execution; no prediction contradicted)
Calls 28 (pre-0, 152 steps), 51 and 53 (place-down-0, 122 + 120), and 62 (home-above, 159) ended `timeout`. Call 34 (at-0) ended `controller_failed` after 18 steps. Each move still reached its target or was retried.
- **Place-down.** Explanation: the bottle was resting on the top and the hand was held 13 mm above its target.
  - For: the second try ended at the same height (0.343).
  - For: steps.csv step 700 has every joint velocity at about 0.
  - Against "a slow controller": nothing.
  - The program's contact rule (more than 6 mm short) needs the second try, which tells contact from slowness. I keep it.
- **Home-above.** Explanation: the wrist turns slowly. steps.csv 780–918 has dq7 ≈ 0.14–0.15 rad/s while q7 travels −1.25 → −0.07 (then to 0.52 in call 64). This is a cost, not a fault.
- **at-0 `controller_failed`.** The hand stopped 5.7 mm above the grasp target (z 0.1218 against 0.1161); the grasp held.
  - Explanation 1: the fingers touched the bottle.
  - Explanation 2: the controller stopped itself for a reason the record does not give.
  - Frame D92S (step 261) shows the bottle standing between the fingers, which fits both. **Not explained.** An eye-in-hand frame with the fingertips on the bottle would decide.
- **max_steps.** max_steps 80 gave 122 steps (call 51 input/output). **Not explained**; I make no change that relies on it.
- **No motion change.** The record gives no reason to change one: every move ended where the skill needed it.

## D3. Things the model meant to track were not found (concerns: what was perceived)
`others` held only the bowl and the plate (search.jsonl line 2).
- **cream cheese.** Index 0 has the right box, (470,289)–(501,332), the blue box in 3ZRZ, but score 0.019. It is under the 0.25 threshold (overlay sam3-000005).
- **wine rack.** Best score 0.063, with a box that also covers the cabinet (sam3-000006; the 'cabinet' index 1 mask 0.145 has nearly the same box, overlay FCF7).
- **Explanations.** (a) The prompts do not name these things the way the segmenter scores them. (b) The threshold is too high. The records do not decide.
- **Consequence in 0002: none.** The carry passed at hand z 0.41 and nothing moved (3ZRZ / TF9G).
- **No change.** Tracking masks of score 0.02–0.06 would follow the wrong thing (the 'wine rack' mask includes the cabinet), which is a **hypothesis**. A start with one of them on the carry path or on the top would show the cost.

## D4. The placed bottle was seen 8 mm off the place (concerns: perception; within tolerance)
- Place y −0.2445, hand at release y −0.2448; the bottle was then seen at y −0.2362 (search.jsonl line 5).
- **Explanations.**
  - (a) The agentview median of a bottle seen higher up is biased (BOTTLE_VIEW_BIAS_X is corrected in x only).
  - (b) The bottle sat off-centre between the fingers.
- The records do not decide. A run with a different place would show whether the offset follows the view (a) or the grasp (b). No change.

## What I could not explain
- Why at-0 ended `controller_failed` (D2).
- Why a `max_steps` of 80 gave 122 steps (D2).
