# Diagnosis of episodes 0018–0021

Sources: `digest.md`, `trace/search.jsonl` (line numbers given as `search:N`), `trace/monitors.jsonl`,
`trace/other-events.jsonl`, `source/program-result.json` (stdout lines quoted by their label), frames with their
check codes.

- 0018, 0019 and 0020 ran my last hand-over under framework 0.8.0 with a 2000-step budget (`run.json`).
- 0021 ran the same skill model and the same monitor (same `spec_hash`) under 0.9.0 with 3000 steps.
- `feedback.md` says nothing of 0018–0021. Whether any of them completed the task is not known to me.

## 1. What the runs show

| run | start | sequence executed | judged | ended |
| --- | --- | --- | --- | --- |
| 0018 | nominal handle (0.4265, −0.1515); one bottle in the sweep at (0.4696, −0.0613) (H5M7) | relocate → grasp → pull | all as_predicted | declared_done 1450 |
| 0019 | nominal handle; bottle **outside** the sweep at (0.5987, 0.2143) (BM9S) | grasp → pull | all as_predicted | declared_done 590 |
| 0020 | **the 0014/0017 start**: handle (0.4203, −0.1556) (SX4W) | relocate → grasp → pull | all as_predicted | declared_done 1450 |
| 0021 | handle (0.4046, −0.1677); **two standing bottles** in the sweep at (0.4472, −0.037) and (0.3745, 0.0322) (XLXJ) | relocate → relocate → grasp → pull | relocate 1 **failed**, then as_predicted | **program_end 2827, declaration unknown** |

What is common to the runs (**verified**):
- Every first grasp held: reading 0.168–0.173.
- Grasp depth was −0.0043, −0.0043, −0.0040 and −0.0045 (predicted −0.0034 ± 0.005): confirmed.
- Every 30° pitch converged: 0.49–0.69°.
- The opening was 0.1464–0.148 (held), confirmed against 0.147 ± 0.012.
- The segmented opening at the end was 0.1461–0.1475.

## 2. Things that went otherwise than the model said

### D1. 0021: the first relocation judged failed — a binding (perception of "the bottle")

- **Where:** `search:6`, step 856.
  - `bottle_in_sweep` was observed true where false was predicted (contradicted).
  - The completion check said "bottle at [0.3745, 0.0322] … 0.3208 m from the place".
  - Revision 1 followed (`search:8`).
- **What happened (verified):**
  - The observation at step 0 (`search:2`) bound `bottle` to (0.4472, −0.037), score 0.93. The second bottle, at (0.3742, 0.0323) with score 0.922, appeared only under `obstacles`.
  - Relocation 1 did place the bound bottle: `bottle relocation` stdout reports placed at (0.6096, 0.25, 0.1294), and observe-2 shows a standing bottle at (0.6093, 0.2457).
  - `observe` then re-bound `bottle` to the candidate nearest the last bottle position (`pick_bottle`, radius 0.15 m). That was the second bottle, 0.10 m away.
- **Concerns:**
  - The binding: one tracked bottle.
  - The predicted effect: "no bottle left in the sweep" assumed one bottle.
  - Hence the composition: the search planned one relocation (`search:3`, estimate 0.3643).
- **Explanations considered:**
  - (a) The model represents a single bottle. Verified by the code and the values above.
  - (b) The relocation itself failed. Refuted: the bottle stood at the place at observe-2.
- **Not decided by the records:** nothing.

### D2. 0021: the second relocation toppled the first, placed bottle — the execution (the carry); no check saw it

- **Where:**
  - Frame LS36 (`000126-step-1320`, call 100 = `bottle-carry-3`): the carried bottle is against the standing one.
  - Frame N3XW (`000128-step-1360`): the bottle is falling.
  - `monitors.jsonl` steps 1320–1400: the tracked bottle goes from (0.6214, 0.2459) standing to s=0.352 at z 0.109, then to lying=True at (0.6949, 0.2357).
  - Program observe-3 to observe-5: a lying candidate, score 0.945, at (0.6828, 0.2357) with z90 0.030 and x10–x90 0.64–0.76. There is no standing bottle near (0.61, 0.25) any more.
- **Explanations considered:**
  - (a) **The carried bottle's body hit it.** For:
    - The straight path from (0.3745, 0.0322) to (0.66, 0.31) passes 0.015 m from (0.6093, 0.2457).
    - The carry ran at z_meas + 0.14 = 0.264, so the carried bottle's bottom was about 0.14 above the table. The standing bottle's top is 0.152.
    - LS36 shows the contact during the carry, before any descent.
    - Against: none.
  - (b) The hand or fingers hit it. Against: the fingertips were at EE z 0.264, above the top.
  - (c) The set-down at (0.66, 0.31), 0.082 m away, pushed it. Against: it was already falling at step 1340–1360, during call 100. Place-high and place came later.
  - **(a) is verified** by frame and geometry.
- **Why nothing reported it (verified):**
  - The step record `search:11` has `deviations: []` and judges the step as_predicted. `relocate_deviation` looked only at the re-bound bottle, which stood at (0.6588, 0.3056).
  - The monitor saw `lying=True` from 1360 to 1400. It excused it because `near=True held=True`: the hand, holding the other bottle, was within 0.10 m. At 1420 it switched tracking to the other bottle.
  - `bottle end check` looked at the last place only.
- **Concerns:** the execution (carry height against other things), and the deviation checks of the program and of the monitor (one tracked bottle).

### D3. 0021: the monitor ran out of feature requests — a bound reached

- **Where:** digest rows 2020–2820: 41 checks "not valid: missing_input:feature.handle, missing_input:feature.bottle".
- **Verified:** `max_requests` was 100 per feature at one check every 20 steps, so it was exhausted at step 2000. That was enough under the old 2000-step budget, not under 3000.
- **Consequences (verified):**
  - The pull was not watched. Segment 5 ran 121 steps to TIMEOUT, 9.1 mm short of its target, and the program's own rule ended the pull, held 0.163.
  - No declaration: eight watch moves, `program_end` at 2827.
- **Concerns:** the monitor's declaration against the limits as they are now.

### D4. 0021 step 1120: the monitor took a bottle grasp for a pull — a perception rule of the monitor

- **Where:** `monitors.jsonl` step 1120 has `pull_stalled` with past_closed_m 0.1999 and joint speed 0.0. The hand was at (0.374, 0.032, 0.1245) closing on the second bottle.
  - The close (`close_gripper`, call 90) was cancelled after 5 steps, reading 0.63.
  - `held` stayed 0.1999 for the rest of the run.
- **Verified cause:** "pulling" asked only for a closed gripper, a reading in the hold band and EE x 0.35–0.45 / z 0.09–0.125. This bottle's top was 0.150, so its neck grasp fell inside the z band, which was set for the records' bottle at z 0.127.
- **Consequences:** the grasp still held (0.179 after the first 2 cm). A false `held` ≥ 0.12 could however support a declaration without any pull.

### D5. 0021: no bottle check at the end found the lying bottle — the report

- The end check covered the last place only. This is part of D2.

### D6. Costs declared against the steps taken — the declaration

| skill | declared `cost_steps` | took (verified) |
| --- | --- | --- |
| relocate_bottle | 560 | 853 (0018), 855 (0020), 856 and 967 (0021) |
| grasp_handle | 600 | 343–348 |
| pull_drawer | 220 | 155–162; 257 in 0021 without the monitor's stall cancel |

- This only affects tie-breaking.
- My expectation for a bottle outside the sweep ("declaration around step 880–900") was wrong for the same reason: 0019 declared at 590.

## 3. Against what I expected (`previous/expected_outcomes.md`)

- **Section 1 (0018):** as expected.
  - Estimate 0.3643, then a widened pass; 3 executed, 0 revisions.
  - `pull_stalled` at 1360, past_closed 0.1569; declared 1450.
  - Grasp depth −0.0043 rather than −0.0034 ± 0.001. This is within the effect's tolerance but outside the ±0.001 I wrote.
- **Section 2, the 0014/0017 start (0020):**
  - The plan shift was (0.002, −0.0041, −0.0004). Depth −0.0040, `pitch-30` 0.51°, stall at 0.1579, declared 1450.
  - This is the row "`ang_err` < 1° → **A supported**".
  - Explanation B of my last diagnosis ("something else of this start twists the hand whatever the depth") is **refuted** for this start: the same start pitched fine with the shifted plan.
  - A (shallow grasp jams the pitch) is supported, not proven: the depth changed along with the plan's x, y and z.
- **Section 3 "bottle outside the swept volume" (0019):** sequence as expected; timing wrong (D6).
- **Not foreseen:** two bottles (D1, D2), and the request budget under 3000 steps (D3).
- **Changes of last session:**
  - P2 and P3 never triggered (every pitch converged).
  - P3's rule did not misfire at the real stop: 0021 segment 5 was "not reached", 9 mm short, and the pull ended.
  - M1 (stall guard 0.135): no false stall during a pull.
  - M2 (open at start): never triggered.

## 4. What I could not explain

- The grasp depth in the nominal start moved from −0.0034 (0011) to −0.0043 (0018, 0019) with the same plan numbers. Hypothesis: a small difference in where the approach move stops. A further nominal run at −0.0034 or −0.0043 would show whether this is scatter.
- Pull segments end in TIMEOUT after 121–126 steps although they are sent with `max_steps=45` (0021 segment 5; 0014, 0017). It is not known what bounds them.
- Whether a raised carry (E1) is reachable and stable at about z 0.33 above (0.66, 0.31): never run (**hypothesis**).
