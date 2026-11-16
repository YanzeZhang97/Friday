# Diagnosis of episodes 0032–0037

All six runs used the same model and monitor (bundle A).
- **Start 1** (0032, 0033, 0034): two bottles outside the swept volume, at (0.5505, 0.3436) and (0.5832, 0.2255).
- **Start 2** (0035, 0036, 0037): one bottle in the volume at (0.458, −0.0495) and one outside at (0.5679, 0.3494).

All 28 predicted facts were confirmed, and every completion held (search.jsonl, `step` rows). What went otherwise than the model said is below.

**Verified** means a record shows it; **hypothesis** means the records agree with it but do not show it.

## What the scene did (verified; the cause of D1–D5)

In four runs a bottle came to stand elsewhere while the hand was far from it.

| run | bottle | from → to | when | frames |
| --- | --- | --- | --- | --- |
| 0033 | B | (0.5832, 0.2255) → (0.8597, 0.0961) | before step 160 | 98HL (overlay, step 0), Q7LN (step 160), TJ2W (overlay, step 349: both bottles at 0.957) |
| 0034 | B | (0.5832, 0.2255) → (0.4603, −0.05), in the drawer's path | steps 80–100 | 9XR3 (step 80) / DKLZ (step 100); hand high at the base |
| 0036 | A | (0.5679, 0.3494) → (0.8598, 0.0516) | during the grasp; monitor `bottle_gone_from_place` at 1060 | 6C6F (step 1440: standing) |
| 0037 | A | (0.5679, 0.3494) → (0.4603, −0.05), in the drawer's path | steps 940–980 | DPB4 (920), VJQS (940), QKSK (980); hand high |

- In 0034 and 0037 the bottle ended at the same point to 0.1 mm.
- 0032 and 0035 had no such change.

## D1. 0037, step 1198: no sequence found (concerns: candidates, via the fact `moved`)

**Record.** search.jsonl line 9: `moved` [[0.458, −0.0495]], and a standing bottle in the volume at (0.4603, −0.05). Line 11: only `pull_drawer` was considered, excluded by `path_clear`. `grasp_handle` offered nothing (the hand held the bar). `relocate_bottle` offered nothing.

**Explanations considered.**

| explanation | for | against | verdict |
| --- | --- | --- | --- |
| (a) `moved` was latched: an emptied origin stayed listed after a bottle came to stand on it, and `relocate_candidates` skipped bottles within 0.03 m of listed origins | the distance is 0.0024 m; this is the code path of `is_moved` | – | **verified** |
| (b) a bound of the search | – | `stopped_by` null; 3 expansions | refuted |
| (c) a condition excluded the relocation | – | no relocate candidate appears among those considered | refuted |

## D2. 0034, search 1 (step 349): `relocate_bottle -> pull_drawer` (concerns: a predicted effect, so the composition)

**Record.**
- Line 7: the `holding` condition of `pull_drawer` read `holding_handle` as observed (true) after the relocation.
- `relocate_bottle` predicted only `bottle_in_sweep`, `bottles_in_sweep`, `moved` and `placed`.
- Line 10: after the relocation, `holding_handle` false (gripper 0.999).
- Line 13: revision 2.

**Explanations considered.**
- (a) The skill lets go of the bar (it opens the gripper first) and did not say so. **Verified.**
- (b) The relocation should have kept the bar. Refuted: one gripper cannot hold both.

## D3. 0034, search 2 (step 1503): the search was widened and `first` was found only in the second pass (concerns: candidates reading `history`)

**Record.** Line 12:
- Pass 1 (limit 3) offered only re-grasps, with estimate 0.2779.
- Pass 2 (limit 6) offered `first`, with estimate 0.4941, and chose it.

**Cause (verified by code and line 6).**
- `past()` counted any history entry containing "deviated" as bad.
- The first grasp at step 349 held the bar (`holding_handle` and `grasp_depth` confirmed). It was judged deviated only for the scene's bottle (D4).
- So `first_failed` was true, and `first` was put last.

## D4. 0034 step 349 and 0037 step 1198: `grasp_handle` judged deviated (concerns: the deviation check, which was blamed)

**Record.** Deviation: "a bottle-like thing stands where none stood before", at (0.4603, −0.05).

**Explanations considered.**
- (a) **The scene moved it (verified).**
  - Frames 9XR3/DKLZ and VJQS/QKSK.
  - The hand positions of the step were at least 0.26 m (0034) and 0.37 m (0037) from where the bottle stood.
  - The bottle went 0.30–0.41 m and stood upright at the same point twice.
- (b) The robot pushed it. Refuted for the same reasons.

**Effects of the false blame.**
- In 0034 it counted one record against `holds_bar` and `depth`, and it caused D3.
- In 0037 the revision would have come anyway: the plan had to change.

## D5. 0033 and 0036: the moved bottle was missing from `bottles` (concerns: perception)

**Record.**
- 0033 `program-result.json` (line 3185): candidate index 1, score 0.957, x50 0.8717, z10 0.007, z90 0.127 (a standing posture), `'skip': 'outside the table region'`. The old region was x < 0.85.
- The same bottle is in `obstacles` at (0.8597, 0.0961); in 0036 at (0.8598, 0.0516).
- As a result no deviation and no fact showed the move. Only the monitor's `bottle_gone_from_place` did (0033 step 200, 0036 step 1060).

**Explanations considered.**
- (a) The region filter. **Verified.**
- (b) The bottle left the table. Refuted by TJ2W and 6C6F.

## D6. Searches widened at step 0 in 0035–0037 (estimate 0.4878 < 0.5; concerns: the claims' reliabilities)

**Record.** 0035 line 3: 0.9333 · 0.875 · 0.9333 · 0.8 · 0.8 = 0.4878. Every step was confirmed.

**Explanations considered.**
- (a) The support lists were not brought up to date with the runs that confirmed them. **Verified:** the declaration still listed only up to 0021.
- (b) The sequence is genuinely unlikely. Against: 4 of 4 such sequences in these records reached the goal or were cut off by the scene (0037).

## D7. 0034: the relocation from the held bar took 1154 steps, against 852 from home (concerns: execution; no failure)

**Record.**
- Calls 61 and 63 (`bottle-pre-0`) timed out (183 + 158 steps).
- steps.csv 370–815:
  - the hand reached (0.46, −0.05, 0.236) by about step 550;
  - joint 7 meanwhile went from 2.21 to −0.91 rad at about 0.15 rad/s.
- In 0035 the same move from home timed out once (call 22, 153 steps).
- Frames XDGW and JTK6 (step 460) show no contact.

**Explanations considered.**
- (a) The wrist turn of about 3.1 rad. **Verified** by the joint record.
- (b) A collision with the bar or the cabinet. Against: the hand moved freely, and `drawer_opening` was 0.0004 after.

**Not changed.** The skill did what it should.

**Risk (hypothesis).** In a 0037-like run the relocation from the bar starts at about step 1200. The rest needs about 1750 steps, so the monitor's declaration may not fit in 3000.

## The monitor

**Verified: its requests were right.**
- `bottle_gone_from_place` (0033 step 200, 0034 step 200, 0036 step 1060, 0037 step 1060) reported the scene's moves, without a cancel.
- `pull_stalled` came at held 0.1571–0.1581, and the declaration followed 80–90 steps later.

**What it did not report.**
- The bottle's arrival in the drawer's path. It moved more than `displaced_max_m` (0.25), so it counted as first seen.
- That is not a false judgement, and nothing was cancelled wrongly.

## Not explained

- Why the scene moved a bottle in 0033/0034/0036/0037 and not in 0032/0035. The records show only that it happens, and not near the hand.
