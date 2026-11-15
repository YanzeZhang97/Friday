# Round 3: report (public part)

Compiled 2026-11-14 about 20:12 CST by Agent A (operator, implementation model), on the user's
instruction of 2026-11-14 about 17:30 CST (items 4 and 6). **No report session was run and this text
is not the output of the experimental model.** It is put together from the learning records the actor
of session 0005 handed over with its code (`actor-session-0005/`: `monitor_diagnosis.md`,
`changes.md`, `expected_outcomes.md`, `lessons.md`), from the public records of the round's runs
(`*.public.json` here) and from the three CPU replays here. What only the host knows (the benchmark's
criterion step by step, the measurements of the other objects, the outcome tables) is kept out of this
file and out of the repository: it is in `host_only/reports/round-3-report.md` in the run directory
and was told to the user in chat. The full public account is `friday_agent/README.md`, "Round 3".

## 1. What ran

| | |
| --- | --- |
| Framework | 0.7.1 (commits `4c183b7`, `3ee6f4e`) |
| Actor session | 0005, `claude-opus-5-5`, effort `xhigh`, 18:16:42 to 18:41:43 CST, 571,678 tokens charged (estimate 750,000) |
| Handed to it | the public exports of four runs of its own last bundle (seed 1 twice, seeds 2 and 3), its last hand-over, one bit each for the four episodes of earlier sessions |
| Development episodes | `drawer-dev-0006` (seed 2), `-0007` (seed 3), `-0008` (seed 1): the round's three |
| Frozen bundle | `50b34fbc5b4b...`, 19:02:44 CST (`frozen-round-3.json`) |
| Validation | `round3-val-seed-4` to `-8`: the frozen bundle, unchanged, on the starts registered before any of them was run; all valid; spares not used |
| Baseline | `r2bundle-val-seed-4` to `-8`: the bundle frozen in round 2, unchanged, on the same starts |
| Model calls during episodes | none |

All starts are perturbations of one layout (planar shifts of 0.6 to 3.9 cm of four things, the cabinet
placed differently). Seeds 1 to 3 were known to the actor; seeds 4 to 8 were not.

## 2. What the actor found and changed (its own documents)

- **Finding.** Its monitor took the closed position of the handle from a constant of earlier records
  whenever the observed one lay more than 1 cm away, and so under-read the opening by 1.73 cm and
  1.54 cm on the two shifted starts; on one of them the under-read value still passed its condition by
  2.8 mm, on the other it did not. Evidence: its own evidence lines (`ref_y=-0.1515` while the handle
  was seen closed at -0.1688 at 58 checks). Marked verified.
- **A second finding.** On the start where it had not declared, the bar slid out of the fingers at
  the end of the pull and the program's re-grasp pushed the drawer 8.7 mm back. Evidence: gripper
  readings step by step, handle medians before and after, five frames with their check codes.
- **Changes to the monitor.** The reference is the run's own closed handle and there is no constant to
  fall back on (`unknown` without a reference); a second reference from the top handle; held travel
  from the closed handle; a slip rule; narrower and wider bands with a same-handle check; a stall guard
  relative to the closed handle; evidence lines that say which condition failed.
- **Changes to the program**, two, each with its evidence: the grasp plan follows the segmented handle
  above 1 cm of difference; no re-grasp after a bar lost near the stop.
- **Expected outcomes**, written before any run, for a start like the first, for a start like the
  shifted ones, and for a start in none of the records; and a table of what in a record would show
  that a change did not work.
- **Lessons**: ten rules with conditions, evidence and what would refute each. The first: "Measure a
  change of a part from that part's own state at the start of this episode, never from a constant of
  earlier records."

## 3. What the public records show

| Start | Earlier bundle (round 2) | Revised bundle (round 3) |
| --- | --- | --- |
| seed 1 (known) | declared at 1440 (opening read 0.1464) | declared at 1440 (0.1461); as the actor expected |
| seed 2 (known) | not declared; reference the constant; bar lost, re-grasp | declared at 1440 (0.1477); plan shifted, bar held, no re-grasp; as expected |
| seed 3 (known) | declared at 1440 (read 0.1428, 2.8 mm over) | declared at 1440 (0.1475); as expected |
| seed 4 (unseen) | not declared; reference the constant; bar lost, re-grasp did not hold | declared at 1460 (0.1475) |
| seed 5 (unseen) | declared at 1420 (read 0.1412, 1.2 mm over; reference the constant) | declared at 1440 (0.1476) |
| seed 6 (unseen) | not declared; pull timed out at 0.116 m held; opening 0.1054 | not declared; monitor cancelled the stalled pull at 0.115 m held; opening 0.1045, `unknown` to the end |
| seed 7 (unseen) | declared at 1440 (0.1524; reference observed) | declared at 1460 (0.1470) |
| seed 8 (unseen) | declared at 1440 (read 0.1410, 1.0 mm over; reference the constant) | declared at 1460 (0.1472) |

Every declaration of either bundle was confirmed after the hold. No event about another object was
reported in any run of the revised bundle.

## 4. Does the record support the actor's generalisation?

- **The reference change: yes, on these perturbations.** The earlier monitor fell back to the constant
  on exactly the reserved starts that lie more than 1 cm off, as the diagnosis says; the revised one
  read the opening from the run's own closed handle on all eight starts, within 1.6 mm of each other
  where it declared.
- **The grasp-plan change: supported on few cases.** The earlier bundle lost the bar on two shifted
  starts (seeds 2 and 4); the revised bundle on none of eight.
- **Not exercised:** the slip rule (only in the replay of the old seed-2 record, at the step the actor
  had written), "no re-grasp near the stop", and the top-handle reference.
- **Outside what it foresaw:** seed 6. For a cabinet less than 1 cm off it expected a run like the
  first start's. The pull stops at about 0.115 m held with either bundle. Its monitor did what its own
  list says for a partly open drawer: `unknown`, no declaration.

## 5. Limits

Five unseen starts of one layout and one task: not a rate, and nothing about another layout, thing or
task. One actor session; no revision after a failed expectation in this round. A premature or
withdrawn declaration has not occurred with any bundle. The reserved starts have now been run with
both bundles; a later validation needs starts of its own once these records are handed to an actor.
