# Changes against the program and monitor that ran in episode 0004

What episode 0004 did:
- relocated the bottle upright;
- pulled the drawer to the same stop as episode 0003 (held 0.161 m, handle segmented 0.146 m from
  closed);
- released and raised clear, and the bottle was not touched again.

Its failures were in judging:
- the monitor never bound the middle handle outside the pull, so it never declared the task done;
- it took the cream-cheese box for a lying bottle and cancelled one move falsely.

So the program is kept as it ran. It changes in two places, one for an effect on the bottle and one for
a check that only reports. The monitor is rewritten for the corrected feature form.

Expected budget, if the next episode repeats episode 0004 and the monitor declares done after the raise:

| phase | steps (episode 0004) |
| --- | --- |
| bottle relocation (open, turn, down, grip, lift, carry, place, release, clear) | 1–551 |
| back to the start joints | 552–856 |
| drawer grasp (settle, lift, tilts, descend, pregrasp, approach, close) | 857–1201 |
| pull to the stop, cancelled at the stall | 1202–1360 (1380 in episode 0004) |
| release, retreat, raise | about 1361–1450 |
| two supported checks, hold of 10 steps, forced check | ends about step 1470–1480 |

That is about 1480 of 1990 steps, and about 150 of 200 monitor requests.

## Program change 1: set the bottle down 4 mm below the grasp height (was 4 mm above)

- **Change.** In `relocate_bottle`, the place target is `z_meas + BOTTLE_PLACE_DZ` with
  `BOTTLE_PLACE_DZ = -0.004`; it was `+0.004`.
  - The second try runs only if the hand stopped more than 10 mm above `z_meas`, and goes to
    `z_meas - 0.006`. It was `+0.003` after more than 10 mm.
  - The record also gets `place_target_dz`, `place2_target_dz` and `release_dz`, the EE height at
    the release minus `z_meas`.
- **Why it is required.** Effect A (`effects.md`): the user's requirement names dropping.
  - In episode 0004 the gripper opened with the EE 8.9 mm above the height at which it had closed on
    the standing bottle (call 50, steps 495–506).
  - Every downward move of that episode stopped 3–7 mm short of its target. bottle-at stopped 5.4 mm
    short with nothing under the fingers; the place move stopped 6.6 mm short.
  - So the bottle may have been let go up to 9 mm above the table.
- **Expected in the record.**
  - `report.bottle.relocation.place_target_dz: -0.004`, `place_dz` between about −0.002 and +0.004,
    `release_dz` ≤ 0.004, and no `place2_target_dz`;
  - `release_reading` ≥ 0.9;
  - in agentview, the bottle upright at the place, as in JLMS;
  - in the monitor, `standing=True` at about (0.62, 0.245) from about step 560, and no `bottle_*`
    event.
- **What would show it did not work.**
  - `release_dz` ≥ 0.008 again; the stop is then not the controller's shortfall but something under
    the bottle or in the grip.
  - `place_dz` ≤ −0.005 together with `controller_failed`: the hand pushed the bottle down.
  - The bottle not upright after the release.
  - A `bottle_displaced` / `bottle_lying` event around steps 500–560.

## Program change 2: check at the end that the bottle still stands where it was put (report only)

- **Change.**
  - After the relocation, the standing bottle found near the place is stored as
    `report.bottle.placed_seen`.
  - After the drawer sequence, `bottle_end_check` looks for a standing bottle within 0.10 m of it in
    the end view. It records `moved` and `moved_flag` (more than 3 cm) and adds a note when it is
    missing or moved.
  - No motion depends on it.
- **Why it is required.** Task item 8 asks for checks during the episode for an effect on something
  else in the scene. This one uses the program's own segmentation and costs no control step. In
  episode 0004 the same two views gave (0.6098, 0.2446) and (0.6097, 0.2446).
- **Expected.** `report.bottle.end_check.standing_near: true`, `moved` < 0.005, `moved_flag: false`.
- **What would show it did not work.** `placed_seen` missing although the after-relocation view shows a
  standing bottle near the place. Or `standing_near: false` while the end frame shows the bottle
  standing there.

## Program: comments only

The header and some comments now say what episode 0004 showed: the stop is the same as in episode 0003,
and the raise may be cancelled by a declaration. No other line of behaviour changed:
- the handle localization and plan;
- the bottle plan, yaw choice, grasp, carry legs and place points;
- `return_to_start`;
- the tilt sequence, approach and grasp;
- the 4 cm level segments, the 15°/30° pitch and the 3 cm pitched segments;
- the end of the pull on a cancel or a stalled segment;
- the release, retreat and raise;
- `verify_open`;
- the 8 watch moves.

## Monitor: rewritten (details and evidence in `monitor_diagnosis.md`)

| what | episode 0004 | now | why (diagnosis) |
| --- | --- | --- | --- |
| feature form | `center_xyz`, `extents_xyz` (oriented box) | `median_xyz_m`, `p05_xyz_m`, `p95_xyz_m` only; declared 0.6.0 | D1, D3, D6 |
| handle binding | box centre z 0.085–0.135, longest side ≤ 0.16, ≥ 20 points | median x 0.38–0.47, y −0.18 to 0.03, z 0.09–0.13; p05–p95 y ≤ 0.04; 150–900 px; ≥ 100 points; score ≥ 0.25 | D1, D2 |
| bottle binding | best score among "bottle-shaped" boxes, no score floor, 8 cm tracking | score ≥ 0.3, ≥ 300 points, posture from percentiles, 15 cm tracking | D3 |
| goal | opening ≥ 0.145, gripper open, hand ≥ 0.06 m, 2 checks | opening ≥ 0.14, held travel ≥ 0.15, gripper open, hand ≥ 0.10 m, 2 checks within 5 mm, forced check | D4, `analysis.md` "The goal" |
| `not_supported` | never reached (no binding) | opening ≤ 0.03 with the hand ≥ 0.10 m away | D1 |
| stall | no motion between two checks | the same, or every joint < 0.006 rad/s; "holding" needs a reading of 0.04–0.65 | D5 |
| progress | handle openings only | handle openings, else EE y while holding | D2 |
| robustness | one exception made the check `unknown` | drawer, progress, stall and bottle each in their own `try` | D6 |
| schedule | every 20 steps, 98 + 98 requests | every 20 steps, 100 + 100 requests; hold 10; window 40 | budget |

**Expected in the next record.**
- `not_supported` at the early checks.
- No bottle events while the bottle stands.
- `pull_stalled` with `why: "joints still"` within about 20 steps of the stop, with a `cancel`.
- `supported` at two checks after the raise, then `declare_done`, a `forced: true` check that agrees,
  and `episode.json` `termination_reason: declared_done`.

**What would show it did not work.**
- `unknown` after the raise with the open handle in view.
- A `declare_done` before the release or below 0.14.
- Any `bottle_*` event while the frames show the bottle standing in place.
- A `validity.error`.

## How the program and the monitor work together

- **The monitor is called only during actions.** The program keeps sending control steps:
  - through the release, the retreat and the raise (about 90 steps);
  - then the 8 watch moves (about 250 steps) with the hand at (0.40, 0.10, 0.25–0.33).
  - In episode 0004 that position kept the open handle in view at all 16 checks after step 1420
    (overlay X6GT, frame BQX9).
- **A declaration during the raise.** The raise is cancelled; `move()` sees `cancelled` and retries. If
  the forced check confirms, the episode has ended and the retry returns `truncated`. `FLAGS["ended"]`
  then stops every later call. If the declaration is withdrawn, the retry finishes the raise and the
  watch moves give the monitor more checks.
- **A stall cancel.** It ends the pull: `pull_drawer` breaks on `cancelled`, and the program releases.
- **A bottle cancel** (lying, displaced or in the path; at most once each, except for the path).
  - A cancelled pull segment ends the pull.
  - A cancelled pitch keeps the last pitch reached.
  - Any other cancelled move is retried once by `move()`.

## Not changed, and why

- **The relocation route, the place (0.61, 0.25) and the yaw +90.** In episode 0004 they placed the
  bottle upright, 0.33 m from the hand's path. The slow 90° turn (231 steps) is within budget.
- **The drawer motion.** It reached the drawer's stop exactly as in episode 0003. A pull target capped at
  the stop could end the pull up to 5 mm short (`effects.md`, effect C).
- **The 15°/30° pitch.** In episodes 0003 and 0004 the 30° pitch dropped the grip reading to 0.000 for
  two steps and pushed the hand 1.1 cm back (episode 0004 steps 1276–1282; episode 0003 steps 420–422).
  Both times the bar was held again (0.186–0.188) and the pull went on to the stop. A different pitch
  path has no record behind it.
  - If it loses the bar next time, the record will show `pulls[0].end: "lost"` after `pitch-30` with a
    reading < 0.04.
  - The program then re-grasps (`regrasp`, unchanged, never used so far).
- **The release.** `open_gripper` worked in 18 steps (0.232 → 0.951). The retreat gained 7.2 cm and the
  raise reached its target.
- **The watch moves.** They are needed for the monitor's confirmation and forced check, and are cut
  short by the declaration.
