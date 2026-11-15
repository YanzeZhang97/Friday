# Round 2: report (public part)

Compiled 2026-11-14 about 17:50 CST by Agent A (operator, implementation model), on the user's
instruction of 2026-11-14 about 17:30 CST, item 4: "Complete the round-2 report using the existing
analysis and structured results, consulting detailed evidence where necessary. Do not launch another
full-trace report-only session by default."

**How this report was made.** It is not the output of the experimental model. The report session of
the round (`final_report`, started 03:09:37 CST) was cut off by the machine stop before it wrote
anything; its usage is reconciled in the ledger (343,028 charged; the true value lies between 338,536
and that). This text is put together from (a) what the actor of session 0004 handed over with its
code (`actor-session-0004/`: `analysis.md`, `monitor_diagnosis.md`, `changes.md`, `effects.md`), (b)
the public records of the five episodes of the round (`*.public.json` in this directory), and (c) the
two replays in this directory. Where the detailed evidence was consulted it is named. Everything the
host alone knows (the benchmark's criterion step by step, the measurements of the other objects, the
registered references, the outcome table) is kept out of this file and out of the repository; it is in
the host's report (`host_only/reports/round-2-report.md` in the run directory) and was told to the user
in chat.

## 1. What the round was

Framework 0.6.0. Three corrections by the framework before any episode (the geometry of a feature
candidate told with frame, unit and orientation; the evaluation of dropping, version 2; replay of
public records on the CPU), then one actor session, one development episode, a freeze, and three
checks of the frozen bundle on seeds 1 to 3 of the same layout.

| | |
| --- | --- |
| Actor session | 0004, `claude-opus-5-5`, effort `xhigh`, 01:54:35 to 02:25:10 CST, 701,162 tokens charged (estimate 650,000) |
| Development episode | `drawer-dev-0005` (seed 1), reset 02:26:15 CST; one of three allowed episodes used |
| Frozen bundle | `fd4bf4496d2e...`, 02:34:09 CST (`frozen-round-2.json`) |
| Checks | `round2-seed-1`, `round2-seed-2`, `round2-seed-3`: the frozen bundle, unchanged, no model call |
| Model calls during episodes | none |

## 2. What the actor changed, and the evidence it gave (from its own documents)

The actor was told no cause. It was handed the records of episodes 0001 to 0004, its own earlier
hand-over, the corrected description of a candidate's geometry and every recorded feature request told
again in the corrected form.

- **The handle was passed over** at every check where it was in plain view (its D1). Evidence it gave:
  the recorded centre of the candidate lay 10 cm below the median of its points, and the recorded
  longest side was 0.28 m against a spread of 0.085 m; it had read the centre and the sides of an
  oriented box as a position and sizes along x, y, z. Change: the monitor reads the median and the 5th
  to 95th percentile and never the oriented box.
- **The wrong thing was watched** (D3). Evidence: the right candidate (score 0.92) failed a size limit;
  the best remaining score (0.10) was taken and tracked, and produced 19 events and one cancel. Change:
  a score floor, posture from the percentiles, tracking among candidates that pass.
- **Fragments were bound during the pull** (D2); **no goal judgement** (D4); **the stall cancel came 35
  steps after the stop** (D5); **source written for the old feature form** (D6). Each with the checks
  it concerns and the change made.
- **Program:** kept, with two changes it gave evidence for: the place height of the relocated thing
  (the record showed the gripper opening 8.9 mm above the height at which it had closed), and a check at
  the end that only reports.

It also listed what it could not explain from the record.

## 3. What the public records show

| Run | Start | Steps | Monitor's judgements | Events and requests | How it ended |
| --- | --- | --- | --- | --- | --- |
| `drawer-dev-0005` | seed 1 (development) | 1,450 | 73: 55 `not_supported`, 16 `unknown`, 2 `supported` | `pull_stalled` + cancel at 1360; `declare_done` at 1440, confirmed at 1450 | `declared_done` |
| `round2-seed-1` | seed 1 | 1,450 | as above, step for step | as above | `declared_done` |
| `round2-seed-2` | seed 2 | 1,914 | 95: 57 `not_supported`, 38 `unknown`, 0 `supported` | none | `program_end`, declaration `unknown` |
| `round2-seed-3` | seed 3 | 1,450 | 73: 57 `not_supported`, 14 `unknown`, 2 `supported` | `pull_stalled` + cancel at 1360; `declare_done` at 1440, confirmed at 1450 | `declared_done` |

The first bundle (session 0003) on the same three starts judged `unknown` at every check and declared
nothing; on seed 1 it reported 19 events about another object and cancelled once on them.

Checked on the CPU: the revised monitor, replayed with the candidates as recorded, reproduces its
scheduled judgements of `drawer-dev-0005`; the feature requests of that record recompute exactly.

## 4. What the round shows and does not show

**Shows.** From the public record alone, one actor session found why its monitor had judged nothing
and why it had watched the wrong thing, and the revised monitor then ran end to end on the real
simulator: `not_supported` before, `supported` after, a declaration, the hold, the confirming check, in
the development episode and in two of three checks.

**Does not show.** A monitor that holds across the starts of this layout: on seed 2 it declared
nothing. **This was not something the actor had been asked for.** Every task up to session 0004 said
the program "runs alone, once, from the same start"; the frozen bundles were then also run from other
starts. The seed-2 result says what happens off the development start; it is not a failure against
the task as it was given. (Found on 2026-11-14 while preparing the next round; README, "After round
2", section 2.) Also not shown: a withdrawn or a premature declaration, a real effect on another object
caught by the monitor, more than one revision, anything beyond this task and this layout.

## 5. What follows

The next round (round 3) tells the actor truthfully that what it hands over runs unchanged from several
starts, unseen ones among them, hands it the records of the four runs above, and asks it to explain
the difference between its judgements itself. The operator's reading of the seed-2 run (README, "Round
2", section 9) is not given to it. Validation is on starts registered before any of them is run
(seeds 4 to 8, perturbations of the same layout).
