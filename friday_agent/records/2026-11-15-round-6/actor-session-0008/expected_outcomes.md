# What I expect, before anything runs

Every line here is a **hypothesis** until the replay or a run shows it.

- "Declares S/S+10" means `supported` + `declare_done` at check S, and the forced check at S+10 again `supported` + `declare_done`.
- The replay is open loop: a request changes nothing in the recorded run.

## 1. Replay of the given records

| record | bottle events (step, request) | other events | declaration |
| --- | --- | --- | --- |
| 0021 | `bottle_lying` at **1400**, `from_place` ≈ (0.621, 0.246), `hand_carrying` true, **cancel**; none after | no `pull_stalled` at 1120: the axis is −0.9998 | none: checks 2020–2820 have no features, so they stay unknown |
| 0022 | none | `pull_stalled` 2400, cancel | 2480/2490 |
| 0023 | none (were 1960 and 2160) | `pull_stalled` 2400, cancel | 2480/2490 |
| 0024 | none (were 1720–2180) | `pull_stalled` 2360, cancel | 2440/2450 |
| 0025 | none (were 600, 980, 1020) | `pull_stalled` 1360, cancel | 1440/1450 |
| 0026 | none (were 100–520) | `pull_stalled` 500, cancel | 580/590 |
| 0027 | none | `pull_stalled` 1360, cancel | 1440/1450 |
| 0028 | none | `pull_stalled` 1420, cancel | 1500/1510 |
| 0029 | none (was 620) | `pull_stalled` 1380, cancel | 1460/1470 |
| 0030 | none (were 1620–2280) | `pull_stalled` 2380, cancel | 2460/2470 |
| 0031 | `bottle_lying` at **1400**, `from_place` ≈ (0.622, 0.245), **cancel**; none after | none | none: checks 2020–2780 have no features |

- **Goal statuses:** at every check they are as recorded, with one exception.
  - In 0021 the false `held` 0.1999 from step 1120 disappears. This changes no goal status, because the opening there is about 0.
- **Cancels in all:** 9 for `pull_stalled` (0022–0030) and 2 for `bottle_lying` (0021, 0031). Before the change there were 16 cancels.
- **Evidence lines:** each check has one bottle line (`feature.bottle: k bottle-like ... | places ...`). The set-downs carry "bottle set down by the robot at ... (taken from ...)", for example 0023 near steps 520 and 1480–1500, and 0029 at 560.
- **The replay shows me wrong if:**
  - any `bottle_displaced`, `bottle_dropped` or `bottle_gone_from_place` appears in it;
  - `bottle_lying` is missing at 1400 (or 1380) in 0021 or 0031;
  - any goal status or declaration step differs from the record.

## 2. New runs

| what happens | expected report |
| --- | --- |
| A bottle topples (knocked by the arm, the carried bottle or the drawer) | `bottle_lying` at the 2nd check that sees it lying (≤ 40 steps after it lands), with `from_place`, one cancel |
| A standing bottle is pushed ≥ 0.03 m and stays upright, and the hand was not taking it | `bottle_displaced` once its place has been empty for 2 checks and the new position seen at 2 checks, one cancel |
| The carried bottle slips out and lands lying | `bottle_lying` with `hand_carrying` true, one cancel |
| The carried bottle slips out and lands upright | `bottle_dropped`, one cancel, if the gripper reads < 0.04 while commanded closed |
| A bottle disappears (off the table, not segmented any more), the hand far | `bottle_gone_from_place` after 6 checks, no cancel |
| A bottle in the drawer's path during the pull | `bottle_in_drawer_path` and a cancel at each such check (unchanged) |
| Starts like 0022–0030 | as in table 1: no bottle event, a stall cancel at the stop, declared about 80–90 steps after it |

## 3. Where I expect it to fail

- **Not reported:**
  - An effect on anything that is not bottle-like: the bowl, the plate or the cream-cheese box.
  - A bottle moved by less than 0.03 m.
  - A bottle knocked away while the hand was near, if it is then not seen lying or standing anywhere (no gone event).
  - A push of a bottle the empty hand is at, for example a failed grasp; it counts as the robot acting on it.
- **Wrongly reported:**
  - A lying bottle hidden at the first look and revealed later gives `bottle_lying`.
  - A place hidden for 6 checks while the hand is far gives `bottle_gone_from_place`, without a cancel.
- **Merged:** two bottles closer than 0.03 m count as one place.
- **The cancels do not remedy anything.** As in 0022–0030, the program will send the cancelled move again.
