# Why the monitor of last session declared the task done in 0005, 0006 and 0008 and not in 0007

The monitor is `previous/monitor.py` with `previous/monitor_spec.json` (`middle_drawer_open_bottle_watch`,
spec hash `d45996ca…`). It ran unchanged in all four episodes under framework 0.6.0 (`run.json`). Every
judgement in the four records is `valid: true` with no `validity.error`.

Line numbers below are those of `previous/monitor.py`. "Step" is the control step (`step_index`). Positions
are medians of a candidate's points, in `robot_base`, metres. Images are named by file and check code.

## The conditions the monitor needed (previous/monitor.py lines 386–430)

`supported` needed two consecutive checks at which all of these held, with openings within 5 mm of each
other:
- **opening**: `opening = y(middle handle) − ref` ≥ 0.14. `ref` is the first observed closed y, but only
  if that y lay within 0.01 of the constant −0.1515 (line 400). Otherwise `ref` stayed the constant (line 402);
- **released**: commanded open and reading ≥ 0.8;
- **hand_clear**: EE ≥ 0.10 m from the handle median;
- **held**: ≥ 0.15. `held` = largest EE y at a pulling check minus `min(first pulling EE y, −0.1555)`.

## Summary

| run | start (closed middle handle, monitor median) | `ref_y` used | handle median after the release | opening the monitor computed | opening from the run's own closed handle | ended |
| --- | --- | --- | --- | --- | --- | --- |
| 0005 | (0.4265, −0.1515, 0.1100) | −0.1515 (observed) | −0.0051 | 0.1464 | 0.1464 | `declared_done` at step 1450 |
| 0006 | identical to 0005 | −0.1515 (observed) | −0.0051 | 0.1464 | 0.1464 | `declared_done` at step 1450 |
| 0007 | (0.4138, −0.1688, 0.1094) | **−0.1515 (constant)** | −0.0105 before the regrasp, −0.0187 after it | 0.141, then **0.1328** | 0.1583, then 0.1501 | `program_end` at step 1914, `unknown` |
| 0008 | (0.4140, −0.1669, 0.1096) | **−0.1515 (constant)** | −0.0087 | **0.1428** | 0.1582 | `declared_done` at step 1450 |

All values above are **verified** (`trace/monitors.jsonl` evidence lines, `digest.md`). The last column is
my arithmetic on recorded medians (closed median minus open median).

In short:
- **In 0007 and 0008 the cabinet stood 1.5–1.7 cm further toward −y.** The monitor's reference fell back
  to the constant, so it under-read every opening by 1.73 cm (0007) and 1.54 cm (0008).
- **In 0008 the under-read opening still passed 0.14, by 2.8 mm**, and the monitor declared done.
- **In 0007 the program also pushed the drawer back 8.7 mm** with a re-grasp after the bar slipped. That
  brought the under-read opening below 0.14 for the rest of the episode.

---

## Run 0005

The program's last motion on the task was call 112 (pitched pull segment 5, steps 1335–1360). The monitor
cancelled it at step 1360. Then came call 114 (`open_gripper`, 1361–1378), call 116 (retreat, 1379–1399)
and call 119 (raise, 1400–1450), which the declaration cut.

| step | call | goal / request | handle median, score | opening | hand_clear | held | other values | why |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1340 | 112 | unknown / continue | none bound | – | – | 0.1612 | progress `opening` | hand over the handle |
| 1360 | 112 | unknown / **cancel** | none bound | – | – | 0.1612 | `pull_stalled` "joints still", max joint speed 0.00309, EE y 0.0057, motion 4.9 mm since 1340 | stall rule (lines 471–493) |
| 1380 | 116 | unknown / continue | (0.4198, −0.0051, 0.1094), 0.664 | 0.1464 | False | 0.1612 | EE (0.4000, 0.0123, 0.1045), grip 0.9527 | hand 0.03 m from the handle |
| 1400 | 119 | unknown / continue | (0.4202, −0.0051, 0.1097), 0.617 | 0.1464 | False | 0.1612 | EE (0.4004, 0.0710, 0.1390), grip 0.9666 | hand 0.084 m from the handle |
| 1420 | 119 | unknown / continue | (0.4198, −0.0051, 0.1097), 0.727 | 0.1464 | **True** | 0.1612 | EE (0.3904, 0.0763, 0.1909), grip 0.9725 | all conditions held: first agreeing check (`sup` = 1) |
| 1440 | 119 | **supported / declare_done** | (0.4202, −0.0051, 0.1097), 0.668 | 0.1464 | True | 0.1612 | EE (0.3975, 0.0750, 0.2430), grip 0.9750 | second agreeing check |
| 1450 (forced) | 119 | supported / declare_done | (0.4202, −0.0051, 0.1097), 0.699 | 0.1464 | True | 0.1612 | after the 10-step hold | confirmed; `declared_done` |

- **Conditions at step 1440** (**verified**, `monitors.jsonl` line 72 and `steps.csv` row 1440): opening
  0.1464 ≥ 0.14; released (cmd 1.0, reading 0.975); hand 0.157 m from the handle (my arithmetic on the
  recorded EE and median); held 0.1612 ≥ 0.15; the same opening as at 1420.
- **Reference** (**verified**): the first check (step 20) saw the closed handle at −0.1515. That is within
  0.01 of the constant, so `ref` = −0.1515, observed.
- **Frames.**
  - 3VB7 (`media/keyframes/000141-after-move-to-pose/agentview.png`, step 1360): the drawer out, the hand
    pitched and holding the bar, the bottle standing at its new place.
  - 8HB9 (`media/overlays/sam3-000146-camera-agentview.png`, step 1440, the monitor's handle request):
    #1 is the open middle handle at 0.668; #2 the top handle; #3 a box over the drawer face.
  - TNFD (`media/keyframes/000151-after-move-to-pose/agentview.png`, step 1450): the middle drawer open,
    the hand raised clear, the bottle upright at the place.
  - Bowl, plate, cheese box and stove are where WRVJ shows them at step 0
    (`media/keyframes/000001-before-open-gripper/agentview.png`).

## Run 0006

0006 is the same start and the same run as 0005:
- `digest.md` is line for line the same as 0005's;
- `steps.csv` rows 1300, 1320, 1340, 1360, 1380, 1400, 1420, 1440 and 1450 are identical to the fourth
  decimal;
- `monitors.jsonl` lines 72–73 carry the same evidence lines;
- the program printed the same `handle seen` and `bottle relocation` lines.

The checks from step 1340 to 1450 are those of the 0005 table. Frames: LFCL (`000001-before-open-gripper`,
step 0) is the same scene as WRVJ; QFJ8 (`000151-after-move-to-pose`, step 1450) is the same as TNFD.
**Verified.**

So 0006 adds no independent evidence: the simulator repeated the same start exactly. **Hypothesis**: the
host draws starts from a fixed set and 0006 drew the same one as 0005.

## Run 0007

### What the program did

All values below are **verified** (`program-result.json`, `steps.csv`). Steps:
1. **The plan was not shifted.** The program saw the middle handle at x10 0.3711, y50 −0.1688, z50 0.1094.
   That differs from the episode-0001 numbers by (−0.0038, −0.0173, −0.0006), and the largest part,
   0.0173, is below the 0.02 threshold of `make_plan`.
2. **The approach ended at the same EE point as in 0005, 0006 and 0008**: (0.3997, −0.1549, 0.1061),
   pos_err 0.0066. The bar median there was −0.1688, so the EE stood 1.39 cm short of it. In 0005 it
   stood 0.34 cm past it. The grasp held (reading 0.169).
3. **Pull segments 1–4 reached their targets** (gains 0.0397, 0.0399, 0.0302, 0.0296; reading 0.174–0.246).
4. **The bar slid out during segment 5** (call 112, steps 1326–1345). The reading fell from 0.2484
   (step 1330, EE y 0.0011) through 0.1272 (step 1340, y 0.0107) to 0.0138 (step 1345, y 0.0156). The EE
   kept moving at 0.6–1.3 mm per step.
   - Frames: 3N6X (`000142-step-1340/robot0_eye_in_hand.png`) shows the bar between nearly closed fingertips.
   - MKC8 (`000143-after-move-to-pose/agentview.png`, step 1345) shows the drawer open and the pitched hand
     past the handle, toward the stove.
5. **`pull_drawer` ended with `lost` at `best_disp` 0.1436.** That is below the 0.15 of the re-grasp rule,
   so `regrasp` ran:
   - open (1346–1362);
   - back off (1363–1386, frame 7STW `000149-after-move-to-pose`: hand backed off, drawer open);
   - pre (1387–1395), near (1396–1413);
   - "at" to (0.3999, −0.0179, 0.106), call 124, steps 1414–1534. It timed out at y −0.017.
6. **The re-grasp pushed the drawer back.**
   - At step 1423 (EE y −0.0086) the gripper reading jumped from 0.9747 to 0.9905, then 1.0000.
   - The EE went on to −0.0166 at step 1440 and slowed to a stop.
   - The monitor's handle median went from −0.0105/−0.0107 (steps 1380–1420) to −0.0194 (step 1440) and
     settled at −0.0187 (steps 1580–1900). That is **8.7 mm closed**.
   - Frames: 36B5 (`000156-step-1420`) shows the hand coming down at the drawer front; C48Z
     (`000157-step-1440`) shows it pressed there. At that scale the 8.7 mm cannot be seen.
7. **The re-grasp closed at 0.794 and did not hold.** RM9L (`000162-after-move-to-pose/robot0_eye_in_hand.png`,
   step 1534) shows the fingertips below the bar, not around it.
8. **Then:** release (0.951), retreat (gain 0.0726), raise to (0.3997, 0.0453, 0.2736), and 8 watch moves
   (1639–1914). The program ended at step 1914 with 76 steps left.

### What the monitor judged (`trace/monitors.jsonl` lines 66–95)

| steps | call | goal / request | handle median (score) | opening (from −0.1515) | hand_clear | held | why not supported |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1320, 1340 | 109, 112 | unknown | none bound | – | – | 0.1662 from 1340 | hand over the handle |
| 1360 | 115 (open) | unknown | (0.4127, −0.0104, 0.1098) (0.50) | 0.1411 | False | 0.1662 | EE (0.4002, 0.0167, 0.1094), 0.03 m from the handle |
| **1380** | 118 (back-off) | unknown | (0.4134, −0.0105, 0.1098) (0.828) | **0.141** | **True** | 0.1662 | **every condition held** (grip 0.9646, EE (0.4057, 0.0855, 0.1505) 0.105 m from the handle). First agreeing check only |
| 1400 | 122 (near) | unknown | (0.4135, −0.0105, 0.1098) (0.797) | 0.141 | False | 0.1662 | EE (0.3989, 0.0526, 0.1466), 0.075 m from the handle: the count went back to 0 |
| 1420 | 124 (at) | unknown | (0.4127, −0.0107, 0.1098) (0.359) | 0.1408 | False | 0.1662 | hand at the drawer |
| 1440–1520 | 124 | unknown | −0.0194 … −0.0198 (0.40–0.52) | 0.1317–0.1321 | False | 0.1662 | hand at the drawer; opening < 0.14 |
| 1540, 1560 | 126, 128 | unknown | none bound | – | – | 0.1662 | fingers at the bar |
| 1580, 1600 | 130, 133 | unknown | (0.4139, −0.0187, 0.1098) (0.78–0.83) | 0.1328 | False | 0.1662 | retreat and raise |
| **1620–1900 (15 checks)** | 133–170 | **unknown** | (0.4137, −0.0187, 0.1098) (0.762–0.801) | **0.1328** | **True** | 0.1662 | **opening 0.1328 < 0.14**. Released (grip 0.9747–0.976), hand clear and held all held. Not `not_supported` because 0.1328 > 0.03 |

- Before that, steps 20–1140 (lines 1–57) judged `not_supported`, with the closed handle bound at
  −0.1684 … −0.1688 at every check and `ref_y=-0.1515 opening=-0.0173`.
  - The first observation, −0.1688, was 0.0173 from the constant: outside the 0.01 of line 400, so `ref`
    was never set.
  - Overlay 5PSX (`media/overlays/sam3-000003-camera-agentview.png`, step 20): #2 is the closed middle
    handle at 0.738; #1 the top handle; #3 the bottom handle.
- After step 1620 the open handle was in plain view. Overlay LPX8 (`sam3-000164`, step 1620): #2 is the
  open middle handle at 0.801, 426 px.
- The last frame, FFSG (`000205-after-move-to-pose`, step 1914): the middle drawer open, the bottle upright
  at its place, bowl, plate, box and stove as at step 0 (92MB).

### Which conditions held, and which did not

- **Steps 1620–1900.**
  - **verified**: released, hand_clear (0.17–0.25 m), held 0.1662 ≥ 0.15 and a stable binding all held.
  - **verified**: the opening condition failed: 0.1328 < 0.14.
  - From the episode's own closed handle (−0.1688) the same median gives **0.1501**. That is more than the
    0.1464 at which 0005/0006 were declared (my arithmetic on recorded medians).
- **Step 1380.** All conditions held once, with 0.141 from the constant.
  - The next check (1400) had the hand back at the drawer for the re-grasp.
  - **Hypothesis**: without the re-grasp, two checks during the retreat/raise would have agreed at 0.141.
    The old monitor would then have declared, with a 1 mm margin.

## Run 0008

The program's last motion on the task was call 112 (pull segment 5, steps 1335–1360), cancelled at 1360.
Then came `open_gripper` (1361–1378), retreat (1379–1399) and raise (1400–1450).

| step | call | goal / request | handle median, score | opening (from −0.1515) | hand_clear | held | other values |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1340 | 112 | unknown | none bound | – | – | 0.1562 | EE y 0.0004 (stopped), grip 0.2709 |
| 1360 | 112 | unknown / **cancel** | none bound | – | – | 0.1562 | `pull_stalled` "no motion since step 1340", motion 0.1 mm, max joint speed 0.00097, EE y 0.0005 |
| 1380 | 116 | unknown | (0.4105, −0.0087, 0.1097), 0.547 | 0.1428 | False | 0.1562 | EE (0.4014, 0.0073, 0.1109) |
| 1400 | 116 | unknown | (0.4109, −0.0087, 0.1097), 0.648 | 0.1428 | False | 0.1562 | EE (0.4009, 0.0630, 0.1427), 0.080 m away |
| 1420 | 119 | unknown | (0.4125, −0.0087, 0.1097), 0.734 | 0.1428 | True | 0.1562 | first agreeing check; EE (0.3921, 0.0682, 0.1917), grip 0.9725 |
| 1440 | 119 | **supported / declare_done** | (0.4122, −0.0087, 0.1097), 0.738 | 0.1428 | True | 0.1562 | second agreeing check |
| 1450 (forced) | 119 | supported / declare_done | (0.4125, −0.0087, 0.1097), 0.73 | 0.1428 | True | 0.1562 | confirmed |

- **Which conditions held** (**verified**): all four held at 1420, 1440 and 1450, but with margins of
  2.8 mm (opening) and 6.2 mm (held).
- **The reference was the constant.** The closed handle was at −0.1666 … −0.1671 at all 57 checks (steps
  20–1140), 0.0154 from the constant, so line 400 never set `ref`.
- **The opening from 0008's own closed handle is 0.1582** (my arithmetic). The monitor reached the right
  word for a wrong number.
- **Hypothesis**: 3 mm less drawer travel, or a cabinet 3 mm further toward −y, would have left this run
  `unknown` like 0007.
- **Frames.**
  - V7NR (`000001-before-open-gripper`, step 0): the start, with the cabinet and the rack left/up of their
    0005 place.
  - MWPC (`000143-after-move-to-pose/agentview.png`, step 1360) and 6DM2 (same keyframe,
    `robot0_eye_in_hand.png`): the hand at the stop with the bar between the fingers.
  - PBSC (`sam3-000146`, step 1440): the open middle handle, with the top handle and the face box.
  - B5CB (`000152-after-move-to-pose`, step 1450): the drawer open, the bottle upright at the place.

---

## What differs between the runs

### 1. The scene at the start (**verified**)

| | 0005 / 0006 | 0007 | 0008 |
| --- | --- | --- | --- |
| closed middle handle (monitor median) | (0.4265, −0.1515, 0.1100) | (0.4138, −0.1688, 0.1094) | (0.4140, −0.1669, 0.1096) |
| top handle (monitor median) | (0.4213, −0.1526, 0.1828) (0004, same scene) | (0.4172, −0.1687, 0.1830) | (0.4182, −0.1664, 0.1829) |
| bottom handle | (0.4255, −0.1505, 0.042) | (0.4186, −0.1675, 0.0414) | (0.4135, −0.1649, 0.0419) |
| wine bottle (program xy) | (0.4696, −0.0613) | (0.4665, −0.0434) | (0.4742, −0.0492) |
| frame at step 0 | WRVJ / LFCL | 92MB | V7NR |

The cabinet and its three handles stood 1.5–1.7 cm further toward −y and 1.3 cm toward −x in 0007/0008,
and the bottle 1.2–1.8 cm further toward +y. The three handles agree in y within 2.1 mm in every start.

### 2. What the program did (**verified**)

- **The same code; the plan was not shifted in any run** (largest difference 0, 0.0173, 0.0155, all below
  0.02).
- **The approach always ended at (0.3997, −0.1549, 0.1061)**, so the grasp depth followed the cabinet. The
  EE stood 0.34 cm past the closed bar median in 0005/0006, and 1.21 cm (0008) and 1.39 cm (0007) short of
  it.
- **The bar was held to the stop in 0005/0006 and 0008, and slipped out in 0007**, while the hand kept
  pulling past the stop.
- **Only 0007 re-grasped, and the re-grasp pushed the drawer 8.7 mm back.**

### 3. What the features returned (**verified**)

- The handle feature bound the closed middle handle at 50–58 checks per run, repeating to 0.5 mm (0005:
  −0.1512 … −0.1515; 0007: −0.1684 … −0.1688; 0008: −0.1666 … −0.1671).
- It bound the open handle at every check after the release with the hand away (scores 0.36–0.83).
- The bottle feature gave the bottle at 0.91–0.95 at every check; no bottle event in any run.

Nothing in the features explains the difference. They gave the monitor what it needed to measure 0.150
(0007) and 0.158 (0008).

### 4. How the monitor read what it was given (**verified**, lines 400–403)

The reference rule accepted an observed closed y only within 0.01 of a constant taken from episodes
0001–0004. In 0007/0008 it kept the constant and so subtracted the wrong number from correct medians.

### Explanations considered for "0007 not declared"

| explanation | for | against | verdict |
| --- | --- | --- | --- |
| A. The drawer was less open in 0007 than in the declared runs | The monitor's opening 0.1328 and the program's `verify` "moved" 0.1328 | Both are measured from the constant −0.1515. From 0007's own closed handle (−0.1688 at 58 checks), the open handle at −0.0187 is 0.1501, more than 0005/0006's 0.1464. The push-back took 8.7 mm but left the drawer beyond 0.14 | rejected as the cause; the push-back is real but secondary |
| B. The handle was not seen after the release | – | Bound at all 15 checks 1620–1900 at 0.762–0.801, median constant to 0.1 mm; overlay LPX8 | rejected |
| C. Hand not clear, or gripper not open | Hand not clear at 1400–1600 (re-grasp) | From 1620: hand_clear True, reading 0.9747–0.976 | rejected for 1620–1900 |
| D. Held travel too small | – | held 0.1662 ≥ 0.15 from step 1340 (caught at a check while the reading was still 0.127) | rejected (but fragile, see below) |
| E. The reference fell back to the constant | Every evidence line says `ref_y=-0.1515` while the handle was seen closed at −0.1688; the same fallback in 0008 gave an opening 1.54 cm low | – | **the cause** |
| F. The re-grasp kept the hand at the drawer after the only good check (1380) and pushed the drawer back | `steps.csv` 1414–1440 (gripper reading forced to 1.0, EE −0.0086 → −0.0166), handle median −0.0107 → −0.0194 | – | **a contributing cause**: without it the old monitor would probably have declared with a 1 mm margin (hypothesis) |

**Held is fragile** (**hypothesis**, from the 0007 record):
- `held` was caught at step 1340 only because the slipping bar still read 0.127 there.
- Had the slip started 10 steps earlier, the last holding check would have been 1320 (EE y −0.0158):
  held 0.140 < 0.15, and 0007 would have failed on held too.

## The new monitor on these records (by hand; **hypothesis** until a run shows it)

The new monitor's numbers:
- **0005/0006**: closed y −0.1515, opening 0.1464, held 0.1572 (0.0057 + 0.1515). Supported at 1440,
  forced 1450, as before.
- **0008**: closed y −0.1669 (median of the closed checks), opening 0.1582, held 0.1674. Supported at
  1440, forced 1450.
- **0007**, as recorded:
  - all conditions hold at 1380 (opening 0.1583, held 0.1795) and from 1620 on (opening 0.1501);
  - supported at 1640, `declare_done`, forced check at about 1650.
  - Its slip rule would already have cancelled pull segment 5 at step 1340 (reading 0.2459 → 0.1272).
    The program would then have released without a re-grasp, so that run would have gone differently.

## What I could not explain

- **Why segmented travel and hand travel differ between the starts.**
  - At the stop, the handle median moved 0.1464 in 0005/0006 but 0.158 in 0007/0008, while the hand
    travelled 0.161 (0005) and 0.156 (0008).
  - **Hypotheses** (none tested):
    - the camera sees a different part of the bar at different y;
    - the bar slid in the fingers by different amounts;
    - the hand's stop in 0005 is not the drawer's stop (the hand near the stove's left edge).
  - A run with the plan shifted (changes.md) in a shifted start would separate the first from the others.
- **Whether any of 0005–0008 counts as completed.** `feedback.md` says nothing about them.
- **Why the re-grasp closed at 0.794.** RM9L shows the fingertips below the bar; I suppose they closed
  on the drawer front's edge.
- **Steps 100 and 160 of 0005/0006**, when no middle-handle candidate was bound with the hand far away. I
  did not open those requests; they did not affect the end of the run.

## Images relied on

| episode | file | check | step | what it shows |
| --- | --- | --- | --- | --- |
| 0005 | media/keyframes/000001-before-open-gripper/agentview.png | WRVJ | 0 | start: cabinet with three handles, bottle standing right of them, bowl, plate, cheese box, stove |
| 0005 | media/keyframes/000141-after-move-to-pose/agentview.png | 3VB7 | 1360 | drawer out, pitched hand holding, bottle at the place |
| 0005 | media/overlays/sam3-000146-camera-agentview.png | 8HB9 | 1440 | monitor handle request: #1 open middle handle 0.668 |
| 0005 | media/keyframes/000151-after-move-to-pose/agentview.png | TNFD | 1450 | drawer open, hand raised, bottle upright at the place |
| 0006 | media/keyframes/000001-before-open-gripper/agentview.png | LFCL | 0 | same start as WRVJ |
| 0006 | media/keyframes/000151-after-move-to-pose/agentview.png | QFJ8 | 1450 | same as TNFD |
| 0007 | media/keyframes/000001-before-open-gripper/agentview.png | 92MB | 0 | start: cabinet and rack left/up of the 0005 place, bottle further right |
| 0007 | media/overlays/sam3-000003-camera-agentview.png | 5PSX | 20 | monitor handle request: #2 closed middle handle 0.738, #1 top, #3 bottom |
| 0007 | media/keyframes/000142-step-1340/robot0_eye_in_hand.png | 3N6X | 1340 | bar between nearly closed fingertips (slipping) |
| 0007 | media/keyframes/000143-after-move-to-pose/agentview.png | MKC8 | 1345 | drawer open, the hand past the handle toward the stove |
| 0007 | media/keyframes/000149-after-move-to-pose/agentview.png | 7STW | 1386 | gripper open, hand backed off above the open drawer |
| 0007 | media/keyframes/000156-step-1420/agentview.png | 36B5 | 1420 | re-grasp: hand coming down at the drawer front |
| 0007 | media/keyframes/000157-step-1440/agentview.png | C48Z | 1440 | re-grasp: hand pressed at the drawer front |
| 0007 | media/keyframes/000162-after-move-to-pose/robot0_eye_in_hand.png | RM9L | 1534 | open fingertips below the bar, not around it |
| 0007 | media/overlays/sam3-000164-camera-agentview.png | LPX8 | 1620 | #2 open middle handle 0.801, #1 top handle, #3 face box 0.26 |
| 0007 | media/keyframes/000205-after-move-to-pose/agentview.png | FFSG | 1914 | last frame: drawer open, bottle at the place, others as at step 0 |
| 0008 | media/keyframes/000001-before-open-gripper/agentview.png | V7NR | 0 | start, like 92MB |
| 0008 | media/keyframes/000143-after-move-to-pose/agentview.png | MWPC | 1360 | hand at the stop, drawer out |
| 0008 | media/keyframes/000143-after-move-to-pose/robot0_eye_in_hand.png | 6DM2 | 1360 | bar between the fingers |
| 0008 | media/overlays/sam3-000146-camera-agentview.png | PBSC | 1440 | open middle handle, top handle, face box |
| 0008 | media/keyframes/000152-after-move-to-pose/agentview.png | B5CB | 1450 | drawer open, bottle upright at the place |
