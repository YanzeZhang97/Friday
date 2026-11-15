# Diagnosis of episodes 0009–0017

Sources: `digest.md`, `source/program-result.json` (stdout lines quoted by name), `episode/steps.csv`,
`trace/monitors.jsonl` and frames with their check codes.

- 0009–0016 ran my last hand-over (`previous/program.py` and `monitor.py`, framework 0.7.1).
- 0017 ran the program and monitor of 0005–0008: 2 cm shift threshold, monitor `middle_drawer_open_bottle_watch`,
  framework 0.6.0.
- 0014 and 0017 share a start.
- `feedback.md` says nothing of 0009–0017, so I do not know whether any of them counts as completed.

## 1. What the runs show

| run | closed middle handle (x50, y50) | plan shift | grasp depth¹ | pitch-30 | held at the stall | opening after release | ended |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 0009 | (0.4135, −0.1688) | (−0.0038, −0.0173, −0.0006) | −0.0034 | 0.56°, 40 steps | 0.1579 (step 1360) | 0.1477 | declared_done 1450 |
| 0010 | (0.4134, −0.1670) | (−0.0068, −0.0154, −0.0003) | −0.0034 | 0.54° | 0.1577 (1360) | 0.1475 | declared 1450 |
| 0011 | (0.4265, −0.1515) | none (Δ < 0.1 mm) | −0.0034 | 0.69° | 0.1569 (1360) | 0.1461 | declared 1450 |
| 0012 | (0.4066, −0.1690) | (−0.0114, −0.0175, −0.0006) | −0.0034 | 0.50° | 0.158 (1380) | 0.1475 | declared 1470 |
| 0013 | (0.4096, −0.1656) | (−0.0102, −0.0140, −0.0003) | −0.0034 | 0.46° | 0.158 (1360) | 0.1476 | declared 1450 |
| **0014** | (0.4203, −0.1556) | **none** (largest Δ 0.0041 < 0.01) | **+0.0007** | **1.53°, TIMEOUT, 126 steps** | **0.115 (1420)** | **0.1045** | **program_end 1787, unknown** |
| 0015 | (0.4070, −0.1594) | (−0.0116, −0.0079, −0.0005) | −0.0034 | 0.49° | 0.158 (1380) | 0.147 | declared 1470 |
| 0016 | (0.4038, −0.1661) | (−0.0146, −0.0145, −0.0004) | −0.0041 | 0.47° | 0.1582 (1380) | 0.1472 | declared 1470 |
| **0017** | same start as 0014 | none (2 cm rule) | +0.0007 (EE at (0.3997, −0.1549, 0.1061)) | **1.53°, TIMEOUT, 126 steps** | – (old monitor: no cancel) | verify 0.1052 from its own closed handle | program_end 1876, unknown |

¹ `contact_minus_seen_y`: EE y after the close minus the bar's segmented y.

Common to all nine runs (**verified**):
- The bottle stood in the swept volume. It was relocated to (0.61, 0.25) with yaw +90 (margins 0.518–0.592).
  It stood there to the end: `release_dz` 0.0016/0.0017; 0014 end check moved 0.0001, 0017 0.0.
- The first grasp held (reading 0.168–0.175).
- No monitor deviation event in any trace (`grip_slipping`, bottle events, `middle_handle_ahead_of_face_at_start`: 0 hits).

## 2. The runs that went otherwise: 0014 and 0017

What happened in 0014 (**verified**):

1. **Grasp and level pull.** The handle differed from the episode-0001 numbers by (+0.0020, −0.0041, −0.0004).
   That is below the 1 cm rule, so the plan was not shifted and the approach ended at (0.3997, −0.1549, 0.1061).
   The fingers closed 4 mm shallower on the bar than in the seven runs that declared. Level segments 1–2
   gained 0.0398 and 0.0392.
2. **The pitch jammed** (`pitch-30`, call 102, steps ~1262–1387). The joints settled at (−0.4085, 0.3457, …,
   1.8476, 2.0034) against the commanded (−0.4093, 0.3365, …, 1.8495, 2.0248).
   - q7 stayed 0.021 rad short and q2 0.009 rad, with velocities ≤ 0.002 from step 1300 on.
   - The reached quaternion (0.5001, 0.8659, 0.0109, −0.0077) is off in its y/z parts, i.e. twisted, not
     under-pitched.
   - The gripper reading rose 0.1795 → 0.2152 while the hand stood still.
3. **Segment 3** (call 106) reached y −0.0404 against its target −0.0424 by step ~1410. It stood there with
   the same joint offset (q7 2.0193 against 2.0414).
4. **The monitor cancelled it** at step 1420: `pull_stalled`, "joints still", max joint speed 0.00156,
   past_closed 0.115. That is just over the 0.115 guard.
5. **The program ended the pull.** It released and retreated, then made 8 watch moves. The monitor stayed
   `unknown` for 18 checks (1440–1780), with opening 0.1045 and held 0.115.

0017 did the same up to segment 3 (same numbers, 1.53°). That segment timed out after 121 steps at y −0.0395,
past its target. The old program's rule "segment not ok → stalled" ended the pull at held 0.116.

Frames:
- 6TM9 (0014 `000001-before-open-gripper/agentview.png`, step 0): the start.
- CWSH (0014 `000134-step-1380/robot0_eye_in_hand.png`): the bar between the fingertips during the stuck pitch.
- VB64 (0011 `000133-after-move-to-pose/robot0_eye_in_hand.png`, step 1300): the converged pitch. It looks
  almost the same: a 4 mm difference is not visible at this scale.
- J867 (0014 `000138-after-move-to-pose/agentview.png`, step 1420): the pitched hand at a partly opened drawer,
  the bottle upright at its place.
- 6QHQ (0014 `000178-after-move-to-pose/agentview.png`, step 1787): the drawer partly open, the bottle upright,
  bowl, plate, box and stove as in 6TM9.

### Explanations considered

| | explanation | for | against | what would tell |
| --- | --- | --- | --- | --- |
| A | The shallow grasp (bar 4 mm nearer the fingertips) makes the 30° pitch about the EE point twist the hand against the bar, so the joints cannot reach the target | The only start whose plan stayed unshifted with a nonzero difference (4.1 mm); the only grasp depth outside −0.0034…−0.0041; the only pitches that did not converge; repeated exactly in 0017 | No record shows the mechanism; CWSH and VB64 do not resolve it; 0007/0008 (previous session) grasped 12–14 mm shallow and their pitch converged (they reached the stop) | A run in this start with the plan shifted: `pitch-30` within 1° refutes B and supports A; still 1.5° refutes A |
| B | Something else of this start (the cabinet's placement or turn) makes the pitch twist the hand whatever the depth | Its handle cloud is shaped differently: x10 +2 mm but x50 −4.7 mm against 0001; the twist is about the other two axes | Starts with similar shapes (0009: x50 − x10 0.0424) pitched fine | As for A |
| C | The drawer stops at about 0.11 in this start | – | Segment 3 reached and passed its target (0014 −0.0404, 0017 −0.0395 for −0.0424); the hand stood still because the joints could not reach their targets, not because it was blocked in y; every other start stopped at 0.157–0.158 | A pull past 0.13 in this start refutes C |
| D | The monitor's stall rule was right: the hand was still | It was still (speed 0.0016) | Still at its target, with the drawer free; the stop is where a segment ends short of its target (0009–0016 last segment: 9–10 mm short, e.g. 0009 y −0.0110 for −0.0013) | – |

**The records do not decide between A and B.** C is unlikely (**hypothesis**: no pull in this start went
further). What ended the run is **verified**: a still hand at its target was taken for the drawer's stop, by
the monitor (0014) and by the program (0017). My changes rest on A for the grasp (P1) and on neither A nor B for
the pull (P2, P3: they act whatever made the pitch jam).

## 3. Against what I expected (`previous/expected_outcomes.md`)

- **Section 2, 0007/0008-like starts** (0009, 0010, 0012, 0013, 0015, 0016): as expected.
  - Plan shifted; `contact_minus_seen_y` −0.0034/−0.0041 (I expected −0.006…0).
  - Bar held to the stop; `pull_stalled` at 0.1577–0.1582; supported at 1440/1460; forced check confirmed.
  - The stall came at 1380 in 0012, 0015 and 0016, 20 steps later than in 0005; I allowed 40.
- **Section 1, nominal start (0011):** as expected. Opening 0.1461 and held 0.1569, against my 0.1464 / 0.1572,
  because `closed_y` became −0.1512, the median of the early checks. `unknown` at steps 100 and 160 (no middle
  candidate), as in 0005.
- **Section 3, "cabinet shifted less than 1 cm, no plan shift, grasp within 1 cm of the 0005 depth, monitor as
  in section 1": wrong for 0014.** The unshifted grasp did not repeat 0005's pull. I had not foreseen that a
  4 mm depth difference could matter.
- **"When I expect the monitor to stay unknown":** 0014 is the case "the drawer is partly open (0.03–0.14)"
  and "held < 0.12". It is listed there, but I did not expect it from this start.

## 4. What I could not explain

- Why a 4 mm shallower grasp would jam the pitch when 12–14 mm shallower grasps in 0007/0008 did not (if A holds).
- Why held travel exceeds the segmented opening by 0.0102–0.0110 in every run, 0014 included.
  - **Hypothesis**: the bar turns in the fingers during the pitch.
  - Observe uses this offset to estimate the opening while the hand holds the bar.
- Whether any of 0009–0017 counts as completed (not told).
