# Changes against my last hand-over (the bundle of 0022–0030)

The evidence is in `diagnosis.md` (D1–D3). **Verified** marks what a record shows. **Hypothesis** marks what only a replay or a run can show.

## Monitor (`monitor.py`, `monitor_spec.json`)

### M1. Every standing bottle has a place of its own; nothing is "the" bottle (D1)

- **What changed:**
  - The single tracked bottle is gone: `pick_bottle`, `b_last`, `b_rest` and `track_radius_m` are removed.
  - At the first answered check, every standing bottle-like candidate becomes a *place*. A candidate is bottle-like when it has score ≥ 0.3, at least 300 points and lies on the table. Duplicate masks within `merge_m` 0.03 count once.
  - At each check, every place is matched to the nearest candidate within `slot_match_m` 0.03 that is not lifted. A place is then either *seen* or *empty* (with a count).
- **The hand is now tracked.** Kept in `short_term_state`:
  - *at* a place: within `own_radius_m` 0.04 in x, y and at most 0.35 high;
  - *near* a place: within 0.10;
  - *carrying*: commanded closed, gripper axis down, EE z ≥ `carry_min_ee_z` 0.15, latched until commanded open;
  - *release*: where the hand last was while commanded closed, kept for `release_keep_checks` 3 checks.
  - A place the empty hand is at is *taken by the hand*. That flag clears when the place is seen with the hand more than 0.10 away.
- **Evidence (verified):** D1. Bottles are 0.078–0.124 m apart in these records, and a still bottle's median repeats to 1 mm.
  - At the grasps and set-downs the hand is 0.010–0.025 m from the bottle's median: 0023 steps.csv 277, 503, 1123, 1477; 0029 steps 520–560.
- **Expected:** no `bottle_displaced` in a replay of 0022–0030 (see `expected_outcomes.md`), so none of the six false cancels.

### M2. What counts as moved, set down, dropped (D1, and the requirement)

A standing candidate at no place is confirmed over `deviation_confirm_checks` (2) checks within `pend_match_m` 0.02. It is then judged as follows:

| case | condition | result |
| --- | --- | --- |
| set down by the robot | the hand was at it, or it is within `release_radius_m` 0.06 of a release | new place; the place the hand took the bottle from is *given up*. A given-up place comes back if a bottle is seen there again. |
| displaced | a place that is not taken by the hand and not given up, empty for ≥ 2 checks, within `displaced_max_m` 0.25 | `bottle_displaced` from that place to the new position; one cancel per place; the place moves to the new position |
| dropped | the hand carried a bottle, is still commanded closed, and its fingers read < `hold_min_grip` | `bottle_dropped`; one cancel |
| first seen | anything else | new place, evidence line only |

- **Evidence:** 0029 steps.csv 520 → overlay 48C9. The set-down bottle was 0.0105 m from where the hand released it.
- **What it must still report:** a bottle pushed upright off its place by anything, including the arm, the carried bottle or the drawer, while the robot is not taking that bottle. This is a **hypothesis**: no record has such a push.

### M3. `bottle_lying`: new lying things only, once each (D2)

- **Rule:**
  - Lying bottle-like candidates seen at the first check are *known* (pre-existing).
  - A lying candidate at no known position (`lying_known_m` 0.05) that is confirmed over 2 checks gives `bottle_lying` and one cancel.
  - The event carries `from_place` (the empty place within 0.25, which is then given up) and `hand_carrying`. The position then counts as known.
  - The hand being near no longer excuses anything, as already in bundle B.
- **Before:** the rule fired at every check after confirmation, with one cancel per episode.
- **Evidence:** 0021 and 0031 steps 1380–1400 (D2), frames R9F8 and QQQN.
- **Expected:** in the replay of 0021 and 0031, `bottle_lying` with a cancel at step 1400, and no further bottle event.

### M4. `bottle_gone_from_place`: an event without a cancel

- **Rule:** a place empty for `gone_checks` 6 checks (120 steps) is reported, if:
  - it was seen at least twice;
  - the hand was not near it when it emptied and is not near now;
  - it is neither taken by the hand nor given up.
- It replaces `bottle_not_seen`, which judged only the tracked bottle.
- **Why without a cancel:** an empty place alone cannot tell a bottle knocked away from one that is hidden.
- **Evidence:** in 0022–0030 every still bottle away from the hand was segmented at ≥ 0.87 at the checks I opened (0023 overlay at step 1800: 0.957 and 0.953; 2LN6, 48C9, JNJ7).
- **Expected:** never raised in the replay of 0021–0031. This is a **hypothesis**: I did not open every check.

### Unchanged

- The drawer, the goal, `declare_done` and its confirmation.
- The stall and slip rules, the axis test, `bottle_in_drawer_path` (the same rule, over the deduplicated list).
- `required_inputs`, both prompts, `max_requests` 150, and the schedule (every 20 steps, hold 10).
- These stay identical so that every recorded check can be judged again, and so that the goal is judged as in the records.

### Declaration

- `friday_agent` 0.9.0 → **0.10.0**: the guide now describes 0.10.0.
- New parameters with their sources: `merge_m`, `slot_match_m`, `pend_match_m`, `own_radius_m`, `carry_min_ee_z`, `release_radius_m`, `release_keep_checks`, `displaced_max_m`, `lying_known_m`, `gone_checks`.
- Removed: `track_radius_m`, `displaced_m`, `unseen_checks`.
- `counterexamples` add D1 and the 0031 topple. `evidence_refs` add 0022–0031.

## Model (`skill_model.json`, the model functions of `program.py`)

- **No change.** Every bundle-B run was judged as_predicted with 0 revisions (digest.md of 0022–0030), and no record shows a wrong fact, condition or effect.

## Execution (`execute`, `finish`)

- **No change.**
- The raised carry (E1 of last session) is now **supported** on both paired starts.
  - The first bottle stayed standing: 0022 versus 0021, and 0023 versus 0031 (`diagnosis.md` 1b).
- The false cancels made the program send a move again (0026 calls 18 → 20) and changed nothing else (verified). They give no reason to change a motion.
