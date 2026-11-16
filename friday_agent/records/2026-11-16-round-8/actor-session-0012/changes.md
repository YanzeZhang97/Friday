# Changes of this hand-over

Every behaviour below is a **hypothesis** until a run shows it: no code was run in this session.

## Model

**M1. Records added to every claim** (`skill_model.json`). 0002 is one record for each of the following:
- `reachable`, `inside_top`, `bottle_upright`, `place_clear`: held at step 0, and the run that followed placed the bottle.
- Effect `on_top`: three facts confirmed at step 1145.
- No counterexamples. The scopes now say what was and was not tried (one start; no missed grasp, lost bottle or other place).
- **Expected:** the effect's reliability goes 0.5 → 0.667, so a start like 0002 gets estimate 0.667 in place of 0.5 (there is no widening, because it is above 0.5).

**M2. `place_clear` uses the measured size of the other thing.**
- Before: within 0.08 m. Now: within the thing's half-size + 0.06 m, at least 0.08 m.
- Every `others` entry gets `r`, half its larger 5–95 percentile spread in x or y.
- **Evidence:** the bowl of 0002 is about 0.15 m across (frame 3ZRZ, bowl box 343–405 px against the bottle's 26 px). A bottle centre 0.08 m from a bowl centre would touch the bowl (**hypothesis**).
- **Expected:** no change in a 0002-like start: the bowl (top 0.038) and the plate are below the top's height.

**M3. Place on the top chosen free.**
- `cabinet_top` gets `grid`: the 2 cm cells in which the top's band points were seen.
- New advisory condition `place_seen_free` (basis hypothesis, no records): at least 0.6 of the cells within 0.04 m of the place are seen.
- `wb_choose_place` keeps the place of the last hand-over when it is clear and seen free. Otherwise it takes the nearest point of a 3 cm grid inside the top that is. Its rule is written into the binding's evidence.
- **Evidence:** the task says things can stand where no record shows them. 0002 shows only a free top, so this rests on that **hypothesis**.
- **Expected:** in a 0002-like start the place stays (0.3764, −0.2445) and `place_seen_free` holds. With something standing on the top, the place moves away from it.

**M4. Declaration.**
- `finish` is `wb_finish` (it was null).
- A progress watch is added for the monitor's `declare_done`.
- `cost_steps` 1200 → 1150 (0002: 1145).
- The facts `cabinet_top` and `others` are described with their new fields. The skill's `does` names the cut-short return.

## Execution

None of the motions of `place_bottle_on_cabinet` changed: no pose, try, step limit or order. The record gave no reason (diagnosis D2).

**E1. How `place_execute` reports an episode that ended after the release.**
- If the episode ends after the bottle was set down and released (for instance by a `declare_done` that stood during the rise or the return), it returns `done` with "placed and released; the episode ended (<reason>)". Before, it returned `failed`.
- `wb_move` and `wb_grip` keep the public end reason. This is bookkeeping only.
- **Evidence:** D1. With N1 the monitor will declare while the skill's return is running (0002: supported from step 720, return until 1145).
- **Expected:** the step of such a run shows execution `done` with that evidence, not `failed`.

**E2. New `wb_finish`.**
- It runs when the goal holds on observed facts. It sends joint 1 0.01 rad out and back, the motion of 0001 (9 + 9 steps, final error ≤ 0.002), up to 8 times.
- It stops when the episode has ended or fewer than 40 steps are left.
- **Evidence:** D1 B. The monitor is called only during control steps.
- **Expected:** it is reached only when no declaration stood during the skill. The monitor then declares within about 60 steps of it.

## Monitor

**N1. `declare_done`.** It is asked when all of the following hold:
- the goal is `supported` on 2 checks in a row (one more per declaration already asked);
- no cancel is asked in the same check;
- the hand is clear of the bottle: at least 0.10 m from its median horizontally, or 0.06 m above its 95th percentile height.

On the check after the hold the same rule asks again. `confirm_hold_steps` 10 is now used.
- **Evidence:** D1 A. 0002 had 29 supported checks in a row (720–1140). In steps.csv the hand was at z 0.449 at step 760 against the bottle top 0.371, and 0.108 m away horizontally at step 800.
- **Expected:** a declaration at the check of step 760 or 780 in a 0002-like start, and the episode declared done at about step 770–800.

**N2. The goal's height window.** `elevated_bottom_min` 0.12 → 0.15, and a new `elevated_bottom_max` 0.32.
- **Evidence:** the top at 0.2155 and the bottle's bottom at 0.2218 on it (0002 observation 1). The window rules out the table, plate, bowl and stove, and a bottle in the air.
- **Hypothesis:** the monitor's p05 z of the placed bottle lies in this window. 0002 only shows it was ≥ 0.12.

**N3. Schedule and budget.** `every_n_steps` 15 → 20; bowl `max_requests` 140 → 150; `progress_window_steps` 30 → 40.
- **Evidence:** monitor_guide. A request beyond a limit makes the whole check `unknown`. Before, the bowl's 140 ran out at step 2100. Now 2 × 149 checks fit in 2990 steps.
- **Expected:** about 57 checks in 1145 steps where 0002 had 76.

**N4. Reading the hand pose.** It also tries a mapping by arm (`["primary"]`). If the hand cannot be read, the declaration needs 4 supported checks in a row.
- **Evidence:** none in the records. The hand was never needed by an event in 0002.

**N5. Declaration fields.** `api_and_code_versions` now 0.13.1 (the guides' framework); the refs cite 0002. The events, the bowl watch and every threshold not named above are unchanged.
