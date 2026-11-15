# What I expect when the program and monitor I hand over run

Everything here is a **hypothesis** until a record shows it. The numbers come from the 0005–0008 records
(**verified** where quoted) and from my reading of the code I wrote. "Steps" are control steps
(`step_index`); "digest" is `digest.md`; "trace" is `trace/monitors.jsonl`.

## 1. A start like 0005/0006 (cabinet where it was in 0001–0006: closed middle handle at y −0.1515)

The program: `make_plan` finds a difference of (0, 0, 0), so there is no shift and the motion is the
one of 0005.
- The bottle is relocated with `release_dz` ≈ +0.0016.
- The approach ends at (0.3997, −0.1549, 0.1061), `contact_minus_seen_y` −0.0034.
- The same pull segments run.
- The simulator repeated 0005 exactly in 0006 (verified), so I expect the same steps to the fourth
  decimal up to step 1450.

| steps | goal | request | evidence and values I expect |
| --- | --- | --- | --- |
| 20 | unknown | continue | `feature.handle#2 … median=[0.4266, -0.1515, 0.11] closed_y=none opening=none … ref=none` (one observation only) |
| 40–1140 | not_supported | continue | `closed_y=-0.1515 opening=0.0` (±0.001), `hand_clear=True held=none`, `ref=middle closed x2` … `x12`. Single `unknown` checks where no middle candidate is bound, as at 100 and 160 in 0005 |
| 1160–1340 | unknown | continue | hand near the handle, or no candidate |
| 1360 | unknown | **cancel** | `pull_stalled`, `why: joints still`, `past_closed_m` ≈ 0.157, `max_joint_speed` ≈ 0.003 |
| 1380, 1400 | unknown | continue | `opening=0.1464 hand_clear=False held=0.1572`; a line `goal conditions: … hand_clear=False …` |
| 1420 | unknown | continue | `hand_clear=True`; `goal conditions: opening=True released=True hand_clear=True held=True agreeing_checks=1` |
| 1440 | **supported** | **declare_done** | `opening=0.1464` (0.144–0.150), `held=0.1572` |
| 1450 (forced) | supported | declare_done | same values; the declaration is confirmed |

- `episode.json`: `declared_done` after 1450 control steps.
- No `grip_slipping` and no bottle event at any check.
- 146 feature requests (73 checks × 2).

## 2. A start like 0007/0008 (cabinet 1.5–1.7 cm toward −y and about 1.3 cm toward −x)

The program:
- `report.notes` has "handle differs from episode 0001 by [−0.004…−0.007, −0.015…−0.017, ~0]: plan
  shifted".
- `report.plan.grasp` ≈ (0.393–0.396, −0.177…−0.179, 0.105–0.106), `plan.shift_min` 0.01.
- `grasps[0].contact_minus_seen_y` between −0.006 and 0.000 (was +0.0121 / +0.0139 in 0008 / 0007), and a
  reading of 0.15–0.20.
- The pull reaches the stop with the bar held: `pulls[0].end: "cancelled by the monitor"` and
  `outcome.regrasps: 0`.

| steps | goal | request | evidence and values I expect |
| --- | --- | --- | --- |
| 20 | unknown | continue | `closed_y=none` |
| 40 – about 1140 | not_supported | continue | `closed_y` −0.1665 … −0.1690 (the run's own closed handle), `opening=0.0` ±0.001 |
| about 1160–1340 | unknown | continue | hand at the handle, or no candidate |
| about 1340–1380 | unknown | **cancel** | `pull_stalled` (`past_closed_m` 0.14–0.17) or `grip_slipping` |
| about 1380–1420 | unknown | continue | `opening=` 0.145–0.160, `hand_clear=False` |
| about 1420–1460 | **supported** | **declare_done** | two checks with `opening=` 0.145–0.160, `held=` 0.13–0.17, `hand_clear=True released=True` |
| 10 steps later (forced) | supported | declare_done | confirmed; `episode.json` `declared_done`, about 1430–1480 steps |

Each run's timing may differ from 0005 by up to about 40 steps, because the approach targets move by
1.5–1.7 cm.

**If the bar still slips** (the plan shift did not help):
- a `grip_slipping` event with `cancel` at the check where the reading has fallen ≥ 0.05 since the last;
- `pulls[0].end: "cancelled by the monitor"`, or `lost` with the note "no re-grasp near the stop";
- no re-grasp, then the release;
- `supported` at two checks during the raise or the watch moves with `opening` 0.145–0.160.

## 3. A start that is in none of the records

| what is different | what I expect |
| --- | --- |
| Cabinet shifted 1–10 cm in x, y or z | Plan shifted (`plan.shift` non-zero); the monitor's `closed_y` follows the run's own closed handle. Same sequence of judgements as in section 2, `supported` with an opening of 0.14–0.20 if the drawer reaches a stop like those seen (0.146–0.158) |
| Cabinet shifted less than 1 cm | No plan shift; the grasp is within 1 cm of the 0005 depth. Monitor as in section 1, with `closed_y` the run's own |
| Bottle outside the swept volume at the start | No relocation (`guard.why: "bottle seen outside the swept volume at the start"`); the drawer phase starts at about step 20; `declare_done` about 1000 steps earlier than in section 1 |
| Bottle elsewhere inside the swept volume | Relocated to (0.61, 0.25) as in four runs; `standing=True` at about (0.62, 0.245) from about step 560 to the end; no bottle event |

## When I expect the monitor to stay `unknown` to the end

- **No closed reference.** The middle handle and the top handle were each bound with the hand ≥ 0.10 m
  away fewer than 2 times before the hand first came within 0.08 m of the handle. Evidence:
  `closed_y=none … ref=none` after the approach.
- **The open handle is not bound after the release**: hidden by the arm, score < 0.25, p05–p95 y spread
  > 0.04, outside x 0.36–0.48 / y −0.24…0.06, or more than 0.03 in x / 0.012 in z from the closed handle.
  Evidence: `no middle-handle candidate` with `closed_y=` set.
- **The drawer is partly open**: an opening between 0.03 and 0.14. Or more than 0.20, which means a wrong
  binding.
- **`held` is `none` or < 0.12**: the hand never held the bar inside x 0.35–0.45, z 0.09–0.125 at a check.
  This happens if the cabinet is ≥ 1.5 cm lower or higher than in the records, or the bar is lost in the
  first segments and the re-grasp fails.
- **The gripper does not read ≥ 0.8 after `open_gripper`.**
- **No control step with the hand ≥ 0.10 m from the handle after the release**: for example, a failed
  release, after which `release_and_retreat` skips the retreat and no watch moves follow.

## What in a record would show that a change did not work

| change | sign that it did not work |
| --- | --- |
| M1 own reference | `closed_y` more than 5 mm from the medians of the early `not_supported` checks; or `closed_y=none` after step 60 with the closed handle bound; or an opening at rest jumping by > 5 mm between checks |
| M2 face reference | `middle_handle_ahead_of_face_at_start` in a run whose step-0 frame shows the middle drawer closed |
| M3 held | `held=` not `none` at a check before the drawer grasp (a bottle grasp counted as a pull); a `supported` with `held` < 0.12 |
| M4 slip rule | a `grip_slipping` cancel at a check where the reading had not fallen (compare `steps.csv`), or one that ends a pull whose bar the next frames show held; a bar lost (reading < 0.04 after a segment) with no `grip_slipping` at the check before it, when a check fell inside the slip |
| M5 pull band | `held=none` after a drawer pull |
| M6/M7 band and same-handle check | `no middle-handle candidate` at checks whose overlay shows the open middle handle in plain view; a bound candidate with median z outside 0.098–0.122 |
| P1 plan shift | a shift in a start within 1 cm of the episode-0001 numbers; `contact_minus_seen_y` outside −0.01…+0.005 after a shift; a grasp that does not hold (reading outside 0.04–0.65) or loses the bar before the stop |
| P2 no re-grasp near the stop | a re-grasp after a loss at ≥ 0.13; or a loss at 0.13–0.14 after which the handle is seen less than 0.14 from closed (the drawer was not at its stop and a re-grasp would have been worth it) |
| any | a `validity.error`, or an evidence line `drawer judgement failed: …` or `stall check failed: …` |
| any | a `declare_done` with `opening` < 0.14, `hand_clear=False`, `released=False` or `held` < 0.12 |

## Effects on other objects that I expect not to see

- The bottle stands at about (0.62, 0.245) from the release to the end; the median repeats to 1 mm.
- The cream-cheese box, bowl, plate and stove stay where the step-0 frame shows them.
- The stove-knob candidate under the bottle prompt stays at about (0.256, 0.195), as in 0007.
- Any `bottle_lying`, `bottle_displaced`, `bottle_in_drawer_path` or `bottle_not_seen` event in a run whose
  frames show the bottle upright at its place would be a false event of the monitor.
