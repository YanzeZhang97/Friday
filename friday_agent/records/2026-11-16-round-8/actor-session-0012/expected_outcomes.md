# Expected outcomes of this hand-over

Everything here is a **hypothesis**: no code ran in this session. **Verified** facts cite 0002.

## 1. A start like 0001/0002

**Observation 0.**
- Facts as in 0002 (**verified** there): the bottle stands at about (0.579, −0.011), the cabinet top is at z 0.2155, and others are the bowl and the plate.
- New: the stdout line `observe 1 … top={… 'cells_seen': N}` with N about 60–90 (the number is a hypothesis).
- No condition `unknown`.

**Search 0.**
- Three candidates as in 0002: yaw 90, yaw −90, and the 8 mm lower grasp.
- Every condition holds, including `place_seen_free` ("top surface seen in ≥ 0.6 …").
- The place is (0.3764, −0.2445) and the binding's evidence says `rule: median`.
- Estimate **0.667** for all three, the cheapest/first is taken: p0.0.1, yaw 90.
- **Refuted if** `place_seen_free` fails or the place differs from 0002. That would mean the grid saw the top sparser than supposed (M3).

**Execution.**
- The same moves as 0002 up to the release (stdout `pre-0` … `release`, `clear`).
- Gripper about 0.178 while held, release at about step 720.

**Monitor.**
- `not_supported` until about step 700, `supported` from the check at step 720.
- `declare_done` at the check of step 760 or 780 (the hand above or beside the bottle).
- A `forced: true` row about 10 steps later with `supported` / `declare_done`.

**End.**
- The episode ends declared done after about 770–800 control steps, during `home-above`.
- The step shows execution `done` with "placed and released; the episode ended (…) during the return".
- `finish` does not run. `trace/search.jsonl` may hold no observation after the step.

**If the declaration does not stand.**
- The return goes on (about 1145 steps, as 0002), observation 1 sees the goal, and `wb_finish` runs.
- The stdout line `finish {...}` follows.
- The monitor declares within about 60 steps of it.

**Refuted if** the run ends `program_end` with declaration `unknown` again. Then look at the monitor's goal rows:
- `not_supported` after the release would mean the monitor's p05 z is outside 0.15–0.32 (N2);
- `supported` with `continue` would mean the hand-clear rule or the hand reading failed (N1/N4).

## 2. Starts that differ

| start | expected sequence and binding | what the record will show | where it can fail |
| --- | --- | --- | --- |
| bottle elsewhere on the table, cabinet as in 0002 | `place_bottle_on_cabinet` bound to the bottle seen; same place | if the straight path from the hand passes within 0.08 m of the top's extents, `approach_clear_z` > pre-grasp height and moves `clear-up`/`clear-over` | `reachable` failing for both turns gives no complete sequence |
| cabinet elsewhere | same skill, place at the new top's median | `cabinet_top` with other x, y and the same z 0.2155 (hypothesis: one cabinet height) | the top mask not found under 'cabinet' gives no candidates and "no sequence" |
| a tracked thing (bowl, plate) on the top | place moved: evidence `rule: nearest clear grid point seen free` | `place_clear` and `place_seen_free` hold for the moved place | no free point: `place_clear` fails, estimate 0.667 × 0.333 ≈ 0.22, still chosen (the only option); contact with that thing possible |
| an untracked thing on the top | place moved by `place_seen_free` (cells not seen) | `cover` in the binding evidence | an occlusion by the wine rack can also move the place (harmless, still on the top) |
| bottle already on the top | goal holds at observation 0, `finish` runs | stdout `finish {...}`, monitor `declare_done` within about 40–60 steps | none expected |
| bottle lying | no candidate, the planner ends with no sequence; no motion | `conclude` task incomplete | the task fails: no skill rights a lying bottle |
| missed grasp | one retry 8 mm lower inside the run, then `failed`; the next search prefers the other turn | `tries` with two attempts | never tried (0002 held on the first) |
| ordering `neutral` | any of the three bindings | same as guided except the yaw or grasp depth | all three hold `reachable`; never run with yaw −90 |

## 3. What the monitor will show in any run
- Checks every 20 steps; no request is refused for the feature limit before step 2990.
- `deviation_events` empty on a clean run.
- `bowl_displaced` only if the bowl's median moves ≥ 0.05 m on two checks in a row.
