# The monitor that ran in episode 0004: diagnosis

Source: `previous/monitor.py`. Declaration: `previous/monitor_spec.json`, `api_and_code_versions`
0.5.0, run under framework 0.5.0 (`run.json`).

The record has 86 judgements, steps 20, 40, …, 1720. Every one is `valid: true`, with no exception and
no missing input. Every one has `goal_status: "unknown"`. There were two requests:
- `cancel` at step 40 (lifecycle step 50), which cut call 22;
- `cancel` at step 1380 (lifecycle step 1390), which cut call 116.

There were 172 feature requests (86 × 2), all valid, at 0.96–1.0 s wall time each.

The feature values in `trace/other-events.jsonl` carry the old fields `center_xyz` (the centre of the
oriented box) and `extents_xyz` (its sides along its own axes). The same requests in the corrected form
are in `trace/features-recomputed.jsonl`: line 2k−1 is the handle request of the check at step 20k, and
line 2k is the bottle request. I quote both below.

## Why each check was `unknown`

| steps | checks | handle bound? | why `unknown` |
| --- | --- | --- | --- |
| 20–1200 | 60 | no | D1: the closed middle handle was rejected, so there was no opening. The drawer was closed and the hand away (step 20: EE 0.215 m from the handle), and the monitor should have said `not_supported` |
| 1220, 1240, 1260, 1280, 1300, 1340 | 6 | a 60–71 px fragment (D2) | hand at the bar (`hand_clear` False) and opening > 0.03: `unknown` by design while the hand holds the handle |
| 1320, 1360, 1380, 1400 | 4 | no | hand over the handle; no candidate in the band |
| 1420–1720 | 16 | no | D1: the open middle handle (seen at every one of these checks) was rejected. The drawer was 0.146 m out, the gripper open and the hand 0.11–0.25 m away, and the monitor could not say `supported` |

## Candidate by candidate at the checks that decided things

"#k" is the candidate's `index`; the overlays number from 1, so index k is "#k+1" in the image. The line
numbers are those of `previous/monitor.py`.

| step (overlay, frame) | feature | index, score | recorded `center_xyz` / longest `extents_xyz` | recomputed median, p05–p95 size | what the code did, and the line |
| --- | --- | --- | --- | --- | --- |
| 20 (W4B5; frame 7DW9 at 40) | handle | 0 top, 0.543 | (−0.453, −0.294, −0.335) / 2.110 | (0.4213, −0.1526, 0.1828), (0.085, 0.031, 0.021) | passed over: z, line 139 |
| 20 | handle | 1 bottom, 0.527 | (0.457, −0.151, 0.067) / 0.185 | (0.4255, −0.1505, 0.0420), (0.080, 0.023, 0.008) | passed over: z, line 139 |
| 20 | handle | 2 middle, 0.492 | (0.327, −0.170, 0.051) / 0.280 | (0.4266, −0.1515, 0.1100), (0.085, 0.030, 0.034) | passed over: z, line 139 (x and longest side, lines 141 and 145, would also have failed) |
| 20 | handle | 3 small piece, 0.181 | (0.344, −0.172, 0.159) / 0.106 | (0.3815, −0.1674, 0.1792), 65 px | passed over: z, line 139 |
| 20 | handle | 4 robot, 0.179 | (−0.437, 0.097, 0.029) / 1.934 | (0.4611, 0.0409, 0.3696) | passed over: z, line 139 |
| 20 (ZQXB) | bottle | 0 wine bottle, 0.918 | (0.399, −0.072, 0.062) / 0.264 | (0.4815, −0.0613, 0.0543), (0.018, 0.035, 0.139) | passed over: longest side > 0.25, line 164 |
| 20 | bottle | 1 cream-cheese box, 0.104 | (0.585, 0.139, −0.002) / 0.093 | (0.6028, 0.1356, 0.0069), (0.074, 0.038, 0.015) | **taken**: best score of what was left, line 182; lying by lines 288–291 |
| 20 | bottle | 2 bottle (second mask), 0.079 | (0.376, −0.065, 0.058) / 0.220 | (0.4818, −0.0613, 0.0552), (0.018, 0.034, 0.138) | passed over: lower score, line 182 |
| 20 | bottle | 3 stove knob, 0.056 | (−0.531, 0.339, −0.416) / 1.905 | (0.2536, 0.1962, 0.0110) | passed over: x, line 158 |
| 20 | bottle | 4 rack top, 0.039 | (−0.341, −0.750, −0.274) / 2.564 | (0.6903, −0.2862, 0.3126) | passed over: x, line 158 |
| 40 | bottle | 1 box, 0.104 | (0.585, 0.139, −0.002) / 0.093 | as at step 20 | taken, by tracking (line 179); lying count 2, so `cancel` at lines 304–306 |
| 1380 (7SP8) | handle | 0–4 | top (z 0.147), floor speck (z 0.009), small piece (z 0.153), two masks at x 0.27–0.28 | – | none in the band (line 139); no handle |
| 1380 | bottle | 1 box, 0.126 / 0 placed bottle, 0.949 | box (0.592, 0.139, −0.001) / 0.080; bottle (0.545, 0.268, 0.061) / 0.170 | box (0.6028, 0.1357, 0.0069); bottle (0.6218, 0.2446, 0.0554), z size 0.140 | box taken by tracking (line 179, within 0.08 of the last); the standing bottle passed over (0.14 m away, line 184) |
| 1380 | – | – | EE y 0.0057, moved 0.09 mm since step 1360 | – | `pull_stalled`, `cancel`: lines 339–345 |
| 1420 (X6GT) | handle | 0 top, 0.676 | (0.371, −0.166, 0.148) / 0.183 | (0.4198, −0.1531, 0.1830) | passed over: z, line 139 |
| 1420 | handle | 1 open middle, 0.637 | (0.331, −0.010, 0.050) / 0.275 | (0.4194, −0.0051, 0.1097), (0.101, 0.028, 0.036) | passed over: z, line 139 (and longest side, line 145) |
| 1420 | handle | 2 drawer face, 0.326 | (0.336, −0.083, 0.093) / 0.269 | (0.4207, −0.1433, 0.1128), y size 0.174 | passed over: x 0.336 < 0.36, line 141 |
| 1420 | handle | 3 small piece, 0.240 / 4 hand, 0.174 | z 0.153 / z 0.046 | – | passed over: z, line 139 |

## D1. The middle handle was never bound when it was in plain view (steps 20–1200 and 1420–1720)

**Evidence.**
- **Step 20.** `other-events.jsonl` line 1 and `features-recomputed.jsonl` line 1; overlay W4B5, where
  the middle handle is the blue #3 at 0.492.
  - Recorded value: `center_xyz` (0.327, −0.170, 0.051), `extents_xyz` (0.280, 0.097, 0.032).
  - The same request recomputed: median (0.4266, −0.1515, 0.1100), p05–p95 size (0.085, 0.030, 0.034),
    402 points. The box's lowest point is z −0.011 and its x runs from 0.200 to 0.454: a few depth
    pixels at the mask edge, behind the bar, pulled the box centre 10 cm down and stretched it to 0.28 m.
  - The bottom handle had the same problem: centre z 0.067 against median 0.042, side 0.185. The top
    handle's box centre was at (−0.45, −0.29, −0.33), side 2.11 m.
- **Steps 1420–1720.** `other-events.jsonl` line 143 onward (the handle row of every check); recomputed
  lines 141–171 (odd lines); overlay X6GT (step 1420), where the open handle is the green #2 at 0.637.
  - Recorded value: `center_xyz` (0.331, −0.0099, 0.050), `extents_xyz` (0.275, 0.084, 0.041).
  - Recomputed: median (0.4194, −0.0051, 0.1097), p05–p95 y size 0.028, 437 px, score 0.64–0.75 at
    every check. The program's own segmentation at step 1467 (LKZ5) read y50 −0.0051, moved 0.1464.
- **Frames.** WMVN (step 0) and 7DW9 (step 40) show the closed handles unobstructed. LPPD (1467) and
  BQX9 (1720) show the open drawer with the hand raised away from it.

**Cause.** `candidates_of` (lines 81–82) took `center_xyz` and `extents_xyz` for the position and the
size. `pick_handle` then threw the candidate away for two reasons:
- line 139: box centre z 0.051 below `handle_z_min` 0.085;
- line 145: longest side 0.28 above `handle_max_extent` 0.16.

Last session I read the old guide as giving sizes along x, y, z, and assumed handle clouds as clean as
the program's quantiles. The record now says otherwise.

**Change.**
- `candidates_of` reads only `median_xyz_m`, `p05_xyz_m` and `p95_xyz_m` (schema 2), and computes the
  p05–p95 size itself. The oriented box is never used.
- The handle filter uses:
  - the median: x 0.38–0.47, y −0.18 to 0.03, z 0.09–0.13;
  - the p05–p95 y spread ≤ 0.04;
  - 150–900 mask pixels, ≥ 100 points, score ≥ 0.25.
- Checked against every handle request of episode 0004:
  - it binds the closed middle handle (y −0.1512 to −0.1515) at every check where that handle is
    returned;
  - it binds the open one (y −0.00512 / −0.00513) at all 16 checks from step 1420 on;
  - it rejects the top handle (z 0.183), the bottom (0.042), the drawer-face mask (y spread 0.174) and
    the robot (z 0.25–0.37).
- `api_and_code_versions` is 0.6.0.

**Expected in the next `trace/monitors.jsonl`.**
- From the first check until the hand reaches the handle (about step 1150), evidence
  `feature.handle#… median=[0.426…, -0.151…, 0.110…] opening=0.000… hand_clear=True` with
  `goal_status: "not_supported"`.
- After the raise, `opening=0.14…` to `0.15…`, with `hand_clear=True`.

**What would show it did not work.**
- `feature.handle: no middle-handle candidate` at checks whose overlay shows the middle handle
  unobstructed.
- A bound candidate whose median z is outside 0.10–0.12.
- An opening that jumps by more than 1 cm between checks while the hand is away from the handle.

## D2. During the pull the monitor bound bar fragments 60–71 px in size (steps 1220–1340)

**Evidence.** Recorded old values, with the EE from steps.csv:

| step | bound | `center_xyz` | points | opening read | EE y | hand travel | fragment minus hand |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1220 | #4 | (0.4477, −0.1186, 0.106) | 60 | 0.033 | −0.1075 (pull 2) | 0.048 | −1.5 cm |
| 1240 | #2 | (0.4473, −0.0848, 0.108) | 65 | 0.0667 | −0.0742 (pitch-15) | 0.081 | −1.1 cm |
| 1260 | #4 | (0.4509, −0.0831, 0.110) | 65 | 0.0684 | −0.0754 | 0.080 | −0.8 cm |
| 1280 | #3 | (0.4320, −0.0965, 0.093) | 65 | 0.055, `closing` | −0.0862 (pitch-30) | 0.069 | −1.0 cm |
| 1300 | #4 | (0.4484, −0.0790, 0.107) | 71 | 0.0725 | −0.0747 | 0.081 | −0.4 cm |
| 1340 | #3 | (0.4455, −0.0207, 0.108) | 70 | 0.1308, `opening` | −0.0093 | 0.146 | −1.5 cm |

- Overlay M88X (step 1220) shows the hand over the middle handle. The bound masks are a few pixels at
  its edge (#5): the end of the bar on the camera side, at x ≈ 0.446, uncovered by the fingers.
- Their offset to the hand varies by 1.1 cm from check to check, so the opening they give is only good
  to about a centimetre.
- **I had first taken the `closing` at step 1280 for an error. steps.csv says otherwise.** During the
  30° pitch (call 106) the hand moved back toward the cabinet from y −0.0754 (step 1269) to −0.0864
  (steps 1281–1282), then returned to −0.0743 by step 1303.
  - Over the same steps the grip reading fell from 0.135 to **0.000** (steps 1276–1277), then rose
    again to 0.186.
  - Episode 0003 shows the same at its pitch-30: reading 0.000 at steps 420–421, hand back to −0.0862.
  - So the bar slipped in the fingers and the hand pushed back by 1.1 cm. The fragment's 1.35 cm drop
    matches that. Whether the drawer itself moved back cannot be told: the fragment reads the bar's
    end, and the bar was free in the fingers for two steps.

**Cause.**
- `handle_min_points` was 20 (line 134).
- With the real handle covered, a 60-point fragment in the band won. Its position relative to the
  drawer depends on how much of the bar the fingers hide.

**Change.**
- The handle needs ≥ 150 mask pixels, ≥ 100 points and score ≥ 0.25. While the bar was covered, the
  episode 0004 candidates near the hand were either fragments (60–71 px) or the gripper region (219–728
  px at scores 0.09–0.25, with y spread 0.042–0.057 > 0.04). All of them are rejected.
- Progress while the handle is not bound is taken from the EE y while holding in the pull band (the
  hand moves with the drawer).

**Expected.**
- During the pull, `feature.handle: no middle-handle candidate` or the real handle when it is
  uncovered.
- Progress `opening` while the segments run.
- `no_significant_motion` after the stop.
- `closing` only if a check falls in the pitch-30 transient, when the hand really moved back by 1.1 cm.

**What would show it did not work.**
- `closing` while the EE y did not decrease by more than 1 cm over the window.
- A bound handle with fewer than 150 px, which would mean the filter is not applied.

## D3. The cream-cheese box was taken for the bottle; 19 false `bottle_lying` events and a false cancel (steps 20–380); the real bottle was never watched

**Evidence.**
- **Step 20** (`other-events.jsonl` line 2, recomputed line 2, overlay ZQXB).
  - The real bottle, #0 at score 0.918, recorded `extents_xyz` (0.159, 0.264, 0.070). Its box's x ran
    from 0.268 to 0.531: points of the cabinet face behind the bottle at the mask edge.
  - Recomputed, that candidate is a clean standing bottle: median (0.4815, −0.0613, 0.0543), p05–p95
    (0.018, 0.035, 0.139).
  - Candidate #1, score 0.104, is the flat blue box (the green #2 in ZQXB): recorded centre
    (0.585, 0.1385, −0.0015), extents (0.093, 0.046, 0.025). Recomputed: median (0.6028, 0.1355,
    0.0069), p05–p95 (0.074, 0.038, 0.015).
- **Judgements.** `bottle_lying` with count 1 at step 20 and count 2 at step 40, which gave the
  `cancel` at step 40 (`other-events.jsonl` line 5), then counts 3–19 to step 380.
- **Frames.** 7DW9 (step 40) and L5KV (step 187) show the bottle standing and the cheese box flat in its
  place. The report was false.
- **Effect on the program.** Call 22 (bottle-pre try 1) was cancelled after 40 steps at 79° from its
  target. `move()` retried, so it cost no motion, only one try.
- **Steps 400 onward.** The same box was still bound, but its recorded extents became (0.090, 0.046) and
  then (0.080, 0.044). The elongation test failed and the events stopped. The box did not move: its
  recomputed median is (0.6028, 0.1355–0.1357, 0.0069) at steps 20, 380, 460, 600, 1200 and 1720.
- **The real bottle.** At step 1200 the placed bottle passed the old size test (recorded extents max
  0.172). It was not taken, because it lay 0.14 m from the tracked box, outside `track_radius_m` 0.08.
  Its grasp, carry and placement (steps 256–551) were never judged.

**Cause.**
- `bottle_shaped` line 164 rejected the real bottle: oriented-box side 0.264 > `bottle_max_extent`
  0.25.
- `pick_bottle` line 182 then took the best remaining score, the box (0.104) over the bottle's
  duplicate mask (0.079), with no minimum score.
- Line 179 kept the binding on the box from then on.
- The lying test (lines 288–291) passed on the box's oriented sizes: flat side 0.093 ≥ 2 × 0.046, height
  0.025, centre z −0.0015.

**Change.**
- The bottle must have score ≥ 0.3 (bottle 0.62–0.95 in every request of episode 0004; box 0.10–0.14,
  duplicate masks 0.07–0.10, stove knob 0.05–0.09) and ≥ 300 points.
- Its posture comes from the percentiles:
  - standing: p05–p95 z ≥ 0.10, median z 0.035–0.09, p05 z ≤ 0.02, horizontal spread ≤ 0.06;
  - lying: median z ≤ 0.035, z spread ≤ 0.06, horizontal spread ≥ 0.08.
- The box fails "lying" twice over: horizontal spread 0.074 and score 0.10.
- Tracking prefers a candidate within 0.15 m of the last bound bottle, among those that passed the
  score test.
- Displacement is judged only with the hand ≥ 0.10 m away. It is measured from the position where the
  bottle last stood unhandled, which is reset after the hand has held it.
- A cancel for lying or displacement comes once each, after two confirming checks.

**Expected.**
- Every check shows `feature.bottle#0 s=0.9… median=[0.48…, -0.061…, 0.054…] standing=True` until the
  grasp.
- Then `near=True held=True` during the grasp, carry and placement (steps about 256–551).
- Then `standing=True` at about (0.62, 0.245) from the first check with the hand away (about step 560).
- No `bottle_*` events, and no cancel during the relocation.

**What would show it did not work.**
- A `bottle_lying` or `bottle_displaced` event while the frames show the bottle upright where it was.
- A bound bottle with score < 0.3.
- `bottle_not_seen` while the bottle is in view.

## D4. The goal was never judged, so nothing was declared, and the watch moves were wasted

**Evidence.**
- All 86 judgements say `unknown`; there was no `declare_done`.
- The program made 8 watch moves (steps 1468–1720, 252 steps) and ended with `program_end`, declaration
  `unknown`.
- The condition the monitor was written for held at steps 1440–1720: gripper commanded 1.0 and reading
  0.951–0.976; hand 0.116–0.247 m from the handle; handle 0.1464 m out.

**Cause.** D1. The goal rule (lines 240–249) was never reached with a bound handle after the release.

**Change.** Besides D1, the goal now asks two more things:
- the hand pulled ≥ 0.15 m while holding;
- two consecutive supported openings agree within 5 mm.

The opening threshold is 0.14 (it was 0.145). `analysis.md` ("The goal") has the derivation: the stop
reached in episodes 0003/0004 segments at 0.146–0.150, and episode 0002, completed, held 0.143.
`hand_clear_m` is 0.10 (it was 0.06): after the retreat the hand was 0.083 m from the handle, after the
raise 0.168 m.

**Expected.**
- `supported` at two checks in a row once the hand is raised clear: in a replay of episode 0004, steps
  1440 and 1460, during the raise (call 123).
- Then `declare_done`, a hold of 10 steps, a `forced: true` check that says `supported` / `declare_done`
  again, and `episode.json` with `termination_reason` `declared_done` near step 1480.

**What would show it did not work.**
- `unknown` after the raise while the handle is bound with an opening ≥ 0.14.
- Or a `declare_done` while the gripper is closed, the hand within 0.10 m of the handle, or the
  opening < 0.14.
- Or a forced check that withdraws because the opening moved more than 5 mm.

## D5. The stall cancel was right, but came 35 steps after the stop (step 1380)

**Evidence.**
- steps.csv: the EE reached y 0.0056 at step 1345 and stayed there (0.0057 at 1380). The joint speeds
  were ≤ 0.0041 rad/s from step 1355 and ≤ 0.0035 at step 1360. The joint targets were ahead by 0.023
  rad (q3).
- The judgement at step 1380 says `pull_stalled`, `motion_m` 0.00009, `since_step` 1360.
- At step 1360 the motion since step 1340 (y −0.0093 → 0.0057) was 15 mm, so no stall was seen.
- Frames 7VFN (1360) and 7SP8 (1380) show the same pose.
- The event was true. The cancel ended a press that would otherwise have run to the segment's
  timeout. In episode 0003 the press lasted 113 + 121 steps.

**Cause.** The rule (lines 339–342) compares two checks 20 steps apart, so a stop shortly before a check
is seen only at the check after.

**Change.**
- A second stall rule: while holding in the pull band past EE y −0.035, every joint slower than 0.006
  rad/s at the check. The slowest end of a successful segment in episode 0004 was 0.0139 rad/s (step
  1337); pulling, 0.05–0.12.
- `robot.joint_velocities` is a required input.
- "Holding" now also needs a grip reading of 0.04–0.65. That matches the bar (0.168–0.232) and excludes
  closed-on-nothing (0.009 in episode 0002).

**Expected.** `pull_stalled` with `why: "joints still"` at the first check 10 or more steps after the
stop, for example step 1360 in a replay of episode 0004, with a `cancel`.

**What would show it did not work.**
- A `pull_stalled` while the EE y grew by more than 2 mm since the previous check.
- A `pull_stalled` with EE y < −0.035.
- A stop that is not cancelled within 30 steps.

## D6. The declaration and the source were written for the old feature form

**Evidence.**
- `previous/monitor_spec.json` declares `friday_agent` 0.5.0.
- `monitor_guide.md` (0.6.0) has corrected what a candidate carries.
- `features-recomputed.jsonl` shows `geometry_schema` 2 with `median_xyz_m`, `p05_xyz_m`, `p95_xyz_m`,
  `p05_p95_size_xyz_m` and `aabb_*`.

**Change.**
- Declared 0.6.0.
- The source reads only schema-2 fields. A candidate without them is skipped, so a feature in any
  other form gives no binding and the check stays `unknown`; it never gives a wrong binding.
- Each part of the judgement (drawer, progress, stall, bottle) is in its own `try`. An error in the
  bottle part cannot make a goal check `unknown` (a `validity.error`); it shows as an evidence line
  instead.

**Expected.** No `validity.error` in the next record, and `evidence_refs` that quote medians.

**What would show it did not work.** The monitor refused before the episode, or evidence lines such as
`drawer judgement failed: …`.

## What I could not explain from the record

- **Why the oriented boxes changed size between checks when nothing moved.** For example, the box's
  longest side went 0.093 → 0.090 → 0.080 between steps 380 and 460, and the placed bottle's longest
  side went from 0.172 to 0.188 at step 1400. The record keeps the masks only as overlays; I assume
  edge pixels changed with what else was in the frame.
- **Whether the bar fragments read less travel than the hand because the bar slid in the fingers or
  because they are only the bar's end.** For example, 0.131 against 0.146 at step 1340.
- **Whether `max_requests` counts the forced check.** I sized 100 per feature so that even a 2000-step
  episode with its forced check fits in 200.
