# Diagnosis of the monitor's judgements in episodes 0021–0031

**Verified** means a record shows it; the record is named. **Hypothesis** means the records agree with it but do not show it.

- Bundle A (0021, 0031) ran the monitor and program of 0018–0021.
- Bundle B (0022–0030) ran my last hand-over: the per-candidate lying rule, the axis test and `max_requests` 150.
- Paired starts:
  - 0021 (A) and 0022 (B): two bottles in the sweep.
  - 0031 (A) and 0023 (B): two bottles in the sweep.

## 1. Every event, every cancel, and effects nobody reported

### 1a. Events and what the record shows

| episode | event, step | request | reading | what shows it |
| --- | --- | --- | --- | --- |
| 0021 (A) | `pull_stalled` 1120 | cancel (close_gripper, call 90) | **not supported** | steps.csv 1120: EE (0.3741, 0.0323, 0.1243), quaternion (−0.0009, 0.7072, 0.7070, −0.0014). The gripper axis points down (vertical component −0.9998): this is the neck grasp of the second bottle, not a pull. Diagnosed last session (D4); the axis test of bundle B excludes it. |
| 0022 | `pull_stalled` 2400 | cancel | supported | past_closed_m 0.1581, joint speed 0.0021; opening 0.147 segmented after the release |
| 0023 | `bottle_displaced` 1960 | cancel (move, call 149) | **not supported** | other-events.jsonl line 196 (step 1960): the same answer holds both bottles, (0.6712, 0.3045) and (0.6215, 0.2447), each at score 0.953125. Their medians repeat to 0.1 mm from step 1540 to 2490 (evidence/0023.md). Frame BWBN (step 2420): both stand at their places. |
| 0023 | `bottle_displaced` 2160 | – | **not supported** | same two positions, reversed |
| 0023 | `pull_stalled` 2400 | cancel | supported | motion_m 0.00022 over 20 steps at past_closed 0.1574; opening 0.1469 at 2420–2490 |
| 0024 | `bottle_displaced` 1720 (cancel), 1800, 1940, 2180 | cancel at 1720 | **not supported** | the moves alternate between (0.6709, 0.3057) and (0.6216, 0.2445), 0.0785 m apart. Frame CFXW (step 2440): both bottles standing; frame GVR9 (step 20) for the start. |
| 0024 | `pull_stalled` 2360 | cancel | supported | past_closed 0.1575, joint speed 0.00226 |
| 0025 | `bottle_displaced` 600 (cancel), 980, 1020 | cancel at 600 | **not supported** | the moves alternate between a bottle outside the sweep (0.5696, 0.3445) and the placed one (0.6213, 0.2452). Frames VV6X (step 20) and WKHN (step 620): the outside bottle stands at the same pixels; XPTB (overlay at step 600) holds both. |
| 0025 | `pull_stalled` 1360 | cancel | supported | motion 0.00061 m, past_closed 0.1581 |
| 0026 | `bottle_displaced` 100 (cancel), 160, 200, 280, 360, 440, 520 | cancel at 100 | **not supported** | two bottles outside the sweep, (0.5696, 0.3525) and (0.6008, 0.2330), 0.1235 m apart; the robot never went near them. Overlay 2LN6 (step 80): both at 0.953 / 0.949. Overlay FFXV (step 590): same boxes. |
| 0026 | `pull_stalled` 500 | cancel | supported | steps.csv 490–500: EE y −0.0027 → −0.0026 while q1 −0.3353 stays short of its target −0.3296 |
| 0027 | `pull_stalled` 1360 | cancel | supported | past_closed 0.1572, joint speed 0.00319 |
| 0028 | `pull_stalled` 1420 | cancel | supported | past_closed 0.1578, joint speed 0.00227 |
| 0029 | `bottle_displaced` 620 | cancel (move, call 50) | **not supported** | the "from" bottle (0.7139, 0.2197) still stands at box (536, 285, 574, 377) in overlays 324C (step 20) and 48C9 (step 620), where it scores 0.871. The "to" (0.6164, 0.2412) is the bottle the robot had just set down (0.887), partly hidden behind it. |
| 0029 | `pull_stalled` 1380 | cancel | supported | motion 0.00068 m, past_closed 0.1579 |
| 0030 | `bottle_displaced` 1620 (cancel), 1660, 1700, 1860, 2240, 2280 | cancel at 1620 | **not supported** | the moves alternate between (0.6710, 0.3055) and (0.6216, 0.2450). Frame 6F4K (step 2440): both standing; frame 3VML (step 20) for the start. |
| 0030 | `pull_stalled` 2380 | cancel | supported | past_closed 0.158, joint speed 0.00249 |
| 0031 (A) | none | – | – | see 1b |

- **Supported pull stalls** (9, all in bundle B). Every one is at 0.1572–0.1581 past the closed handle, which is the drawer's stop. A segmented opening of 0.1469–0.148 followed.
  - **Verified** in full from steps.csv for 0026 only. For the other eight the event fields and the opening that followed show it.
- **The 23 `bottle_displaced` events** are not supported.
- **What the 6 false cancels did** (verified): each interrupted a move, and the program sent the move again.
  - 0026 INDEX.md: call 18 cancelled at steps 42–100, then call 20 ok at 101–155.
  - 0023: call 149 cancelled, then call 151 ok.
  - All six episodes were declared done at about the same step as their pair or as the one-bottle runs: 0023 and 0022 both at 2490; 0026 at 590, as 0019.

### 1b. Effects the records show and no event reported

| episode | effect | what shows it | event? |
| --- | --- | --- | --- |
| 0031 (A) | The bottle placed first fell during the second carry and lay on the table from step 1380 to the end of the features (step 2000). | Frames X5X9 (1340: the carried bottle against the standing one), R9F8 (1380: lying), NBKS (1480: still lying); overlay QQQN (step 2000: lying, score 0.945). evidence/0031.md 1380/1400: `lying=True near=True held=True`. | **none** |
| 0021 (A) | The same at steps 1340–1380 (D2 of last session). | Frames LS36 and N3XW; evidence/0021.md 1380–1420 `lying=True near=True held=True` | **none** |
| 0021, 0031 (A) | 41 / 39 checks without input from step 2020 (`max_requests` 100). The pull was never watched. | evidence/0021.md, evidence/0031.md | not an event; fixed in bundle B (0 checks without input in 0022–0030) |

- **Verified: nothing else moved in bundle B.** I compared the first and last frames of every bundle-B episode:
  - 75RZ/5QHH, PBL8/BWBN, GVR9/CFXW, VV6X/BGMW, F27P/H8TB, 4P48/4BGV, 324C/WLTP, 3VML/6F4K, and 2LN6/FFXV.
  - The bowl, plate, cream-cheese box and stove are where they were, and every bottle stands at the end.
- **Verified: the program's raised carry (E1) worked on both paired starts.** The bottle placed first stayed standing:
  - in 0022 at (0.6214, 0.2457) through the second carry, steps 1320–1600;
  - in 0023 at (0.6215, 0.2447) from step 1320 to 2490.
  - On the same starts without E1 (0021, 0031) it fell.

## 2. Diagnosis

### D1. The 23 false `bottle_displaced` events: the monitor tracked one bottle in scenes with two

**What produced them** (verified by code and record):

- *Input.* `feature.bottle` returns every bottle, best score first. Two bottles of the same model score within 0.004 of each other: 0.949–0.957 (0023 line 196: a tie at 0.953125).
- *What it keeps between checks.* One position `b_last` and one rest position `b_rest`.
- *The rules:*
  - `pick_bottle` takes the best-scoring candidate within `track_radius_m` 0.15 of `b_last`. Both bottles were within 0.15 (0.078–0.124 m apart), so the noise in the scores decided which one was taken.
  - `displaced` compares the bottle taken now with `b_rest`. When the other bottle was taken at two checks in a row with the hand away, that counted as a 0.078–0.124 m move.
- *The 0029 variant* (verified by overlay 48C9 and its json): the robot set a bottle down 0.0999 m from a standing one. The standing one was partly hidden (score 0.871), and the tracker moved to the new one (0.887).

**Explanations considered:**

| explanation | for | against | verdict |
| --- | --- | --- | --- |
| (a) identity switch of the single tracker | Both positions are in the same answer at the event check (0023 line 196). The "to" median equals the other bottle's median to 0.1 mm. The events alternate back and forth between exactly two positions. | – | **verified** |
| (b) a bottle really moved | – | Frames at start and end show both bottles in place (table 1a). Each median repeats to 0.1 mm whenever it is taken. | refuted |
| (c) a mask merging two bottles gave a wrong median | – | p05–p95 sizes are those of one bottle (0.02 × 0.03 × 0.14). The "to" is exactly the other bottle. | refuted |

**Not decided:** why 0022, 0027 and 0028 had no switch that was confirmed.
- 0027 has one bottle (frame F27P).
- In 0022 and 0028 two bottles stood within or near 0.15 m, but no switch repeated at two checks in a row with the hand away. That is a **hypothesis**: I did not follow every check.

### D2. The unreported topples in 0021 and 0031: the bundle-A rules

- **Verified:** evidence/0031.md at steps 1380 and 1400 shows `lying=True near=True held=True`.
  - The monitor of bundle A judged lying on the tracked bottle only, and excused it when the hand was near.
  - The hand was near because it carried the second bottle past the first.
- This is the cause diagnosed last session in 0021 (D2). 0031 shows it again on a second start.
- Bundle B judged lying on every candidate (M3 of last session). It never met a topple, because E1 prevented them.
  - Whether it would have reported one in a run is **not decided** by these records.
  - The replay of 0021 and 0031 with the revised monitor will show it.

### D3. 0021 step 1120: `pull_stalled` on a bottle grasp

- Verified, and fixed by last session's axis test (diagnosis D4 there). No `pull_stalled` was raised at any bottle grasp in bundle B.

### What the monitor cannot see

- **Hypothesis:** an effect on the bowl, the plate or the cream-cheese box would not be reported.
  - No feature asks for them. The bottle prompt returns the box at 0.07–0.15, below `bottle_min_score`.
  - No record shows such an effect, so the records do not decide how often it matters.
- I did not add a feature:
  - the replay can only judge checks with the features and the prompts the records hold;
  - the 300 requests of an episode are spent on the two features at one check every 20 steps.
