# What I expect when the skill model runs

Everything here is a **hypothesis** until a run shows it. Where I quote "as in 0009" that record is
**verified**; the claim that the new run repeats it is not.

Terms:
- "search" means `trace/search.jsonl`; "digest" means `digest.md`.
- "Executed" counts the skills the planner ran. The bounds are 4 skills and 2 revisions.

## 1. A start like the records (bottle in front of the cabinet, drawer closed; 0009–0013, 0015, 0016)

**First observation** (search):
- `closed_y` = the middle handle's y (e.g. −0.1688 in a 0009 start);
- `drawer_opening` 0.000 ± 0.001 (`segmented`);
- `bottle_in_sweep` true;
- `bottle` standing at x 0.45–0.48, y −0.065…−0.043, `top` 0.152.

**Candidates:**
- `relocate_bottle`: one, place (0.61, 0.25), yaw 90. Evidence shows margins of about 0.52–0.59 for +90.
- `grasp_handle`: one, `first`. The plan shift is (0, 0, 0) for a 0011 start, or the difference to the
  episode-0001 numbers otherwise.
- `pull_drawer`: none on observed facts (`holding` fails). One on facts predicted after the grasp.

**Excluded:**
- `grasp_handle` and `pull_drawer` as first steps, because `path_clear` fails (required, geometry);
- `pull_drawer` also because `holding` fails.

**Chosen:** `relocate_bottle → grasp_handle → pull_drawer`, the only complete sequence. The same holds under the
`neutral` ordering.

**Estimate:**
- About 0.36: 0.91 · 0.83 · 0.91 · 0.73 · 0.73 from the effects' records.
- Below 0.5, so I expect a second pass with `limit` 6 and the same choice.

**Unknown conditions:** none, unless the bottle or the handle is not segmented. `grasp_handle.reachable` holds
if the solver answers; if it fails, the estimate drops but nothing is excluded.

**Steps:**

| step | judged | what |
| --- | --- | --- |
| relocate_bottle | as_predicted | `bottle_in_sweep` false confirmed; completion holds: bottle standing about 4 mm from (0.61, 0.25) |
| grasp_handle | as_predicted | `holding_handle` true; `grasp_depth` −0.0034 ± 0.001 |
| pull_drawer | as_predicted | `drawer_opening` 0.146–0.148 (`held`), completion holds |

Then `goal_reached` holds and `finish` runs: release, retreat, raise, look, watch moves.

**Bounds:** 3 executed, 0 revisions.

**Digest** (as in 0009–0016, steps within about 10 of the same start's record):
- `not_supported` from step 40 to about 1120–1160;
- `unknown` while the hand is at the handle;
- `cancel` with `pull_stalled` at 1360 or 1380, `past_closed_m` 0.157–0.158;
- `supported` and `declare_done` at 1440 or 1460;
- the forced check confirms, and the episode ends `declared_done` after 1450 or 1470 steps.

No `grip_slipping` and no bottle event.

## 2. The start of 0014/0017

- Plan shift about (+0.0020, −0.0041, −0.0004) in the `grasp_handle` candidate's evidence.
- `grasp_depth` −0.0034 ± 0.002. If outside −0.0075…−0.0005, the grasp is judged `failed` (contradicted) and a
  revision follows; the planner still takes `pull_drawer`.

| what the pull shows | means | then |
| --- | --- | --- |
| `pitch-30` `ang_err` < 1° | **A** supported | the rest as in section 1, declared at about 1450–1470 |
| a note "pitch ended … degrees from its target" | A refuted; segments use the reached orientation (P2) | segments `ok`; stall at ≥ 0.135 past closed (expected 0.157); declared |
| a segment with `reached: true` that ends not ok | P3 | a note "pulling on" and further segments |

If the pull still ends below 0.14:
- `pull_drawer` is judged failed (completion fails) and counts as revision 1.
- `pull_drawer` is chosen again with `from_opening` about 0.10. That is executed skill 4.
- If that also ends short, the planner stops with the hand on the bar and no `finish`. The monitor stays
  `unknown`.

## 3. Starts that are in none of the records

| start | sequence I expect | what the record will show |
| --- | --- | --- |
| bottle outside the swept volume | `grasp_handle → pull_drawer` | no relocation; declaration about 560 steps earlier than in section 1 (around step 880–900) |
| bottle not segmented | `bottle_in_sweep` null and `path_clear` unknown: up to 2 focus observations, then `grasp → pull` | the pull's guard stops at 0.075 unless a look shows the bottle clear (`bottle_guard (…)` in stdout) |
| bottle lying in the swept volume | no candidate for `relocate_bottle`; `grasp`/`pull` excluded | **failure**: no complete sequence, nothing executed, no control step and so no monitor check |
| something the bottle prompt returns at (0.61, 0.25) | relocation to (0.58, 0.27) or a later place | `place_tried` unknown; the estimate is lower |
| drawer open ≥ 0.14 at the start | the goal holds at the first observation: `finish` only (watch moves) | monitor evidence `held=open-at-start …` and `ref=top handle (middle first seen … ahead)`; declared |
| drawer open 0.03–0.14 at the start | `[relocate →] grasp_handle(regrasp) → pull_drawer` | never tried; the regrasp may fail |
| bar lost during the pull below 0.14 | `grasp_handle(regrasp) → pull_drawer` if the handle is seen and the skill bound allows | with a relocation first the bound of 4 ends the episode before `finish` |
| cabinet shifted 2 mm–10 cm | plan shifted by the difference | as in section 1 |
| cabinet shifted ≥ 10 cm, or the three handles not found in the pixel window | plan not shifted, or the handle bound by the z band only | **likely failure** of the grasp |
| another object (bowl, plate) in the drawer's path | not seen by the model | **failure mode**: the drawer may push it; only the bottle is watched |

## 4. Where I expect the model to fail, in short

- A lying bottle in the path.
- An unseen object in the path.
- A pull that ends short twice.
- Any recovery after a relocation (the 4-skill bound).
- A re-grasp: never tried.
- A cabinet more than 10 cm from the records.

## 5. What would show a change wrong

- **P1:** a shift in a start whose handle is within 2 mm of the episode-0001 numbers; a shifted grasp with depth
  outside −0.0075…−0.0005.
- **P2:** after the note, segments that still end not ok at their target.
- **P3:** a "pulling on" note followed by a pull that pushes the drawer past its stop (reading falling ≥ 0.05),
  or a "pulling on" at the real stop (the last segment 9–10 mm short should end the pull).
- **M1:** a drawer that stops between 0.12 and 0.135 while the program pulls on for more than 3 segments.
- **M2:** `held=open-at-start` in a run whose step-0 frame shows the drawer closed.
- **Model:** a refused hand-over (declaration against `program.py`); `observe` raising (search shows no facts);
  any `candidates` raising.
