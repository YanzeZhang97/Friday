# One learning cycle of three offline roles on "Put the bowl on the plate" (round 23)

Agent B (operator), 2026-11-26. Framework 0.30.0. The user's instructions of 2026-11-25 (PROJECT.md D70 and D71; in
full in `docs/agents/agent-b.md` B-0122 and B-0124).

## 1. The result in short

- **What the system chose to investigate.** One trial. The Proposer tested an assumption in the Actor's notes that had
  only been checked by hand: that a valid place for a relocated bottle exists in every start. It put the wine bottle on
  the plate and the cream cheese on the one table place every earlier relocation had used.
- **What it learned from the answer.** The assumption held in that scene. The frozen code completed the task, and the
  shared relocation skill ended as its entry predicts at another place.
- **What entered the library.** Nothing. The Curator retained version `L0` unchanged, with its reasons and four claims
  that rest on existing records. The host confirmed that all four rest on records of the same frozen implementation.
- **Whether the change helped on the next task.** Not tested. There is no changed library to evaluate, so the two
  downstream preparations were skipped (the user's decision 5 of D71). The follow-up goal stays sealed.
- **What did change.** The Actor made one local revision of its own bowl-placement skill. It showed no difference in
  the two development runs that tested it. On nine sealed starts of the same task, run after the cycle, both versions
  met the primary outcome 9 of 9; the revised code halved the planner's candidates and avoided a failed first try on
  two of the nine, 270 fewer control steps each (section 6). No role saw that evidence.
- **Correction, 2026-11-26 15:50 CST (section 9).** "It showed no difference in the two development runs" is wrong.
  The two matched development pairs executed identically, and the planner did less work in both: candidates fell from
  3 to 1 and from 50 to 22, and solver calls in planning from 6 to 2 and from 24 to 14. The Actor had predicted fewer
  solver calls, and the Curator's workspace held these counters. What no role saw is the retention evidence only: the
  two runs that saved 270 control steps.

This is one cycle with one session per role. It establishes what happened in this cycle and nothing about how often it
would happen.

## 2. What was frozen and registered before collection

- **Harness** (`harness.json`): the task texts of the three roles, their tools (file tools only), model and effort
  (Opus 5.5, `xhigh`), the routing rule of the Curator's checks, the order of steps, the scene operations, the limits
  and the scoring criteria, with one digest over all of it.
- **Roles.** The Proposer chooses development trials within the scene operations, or stops. The Actor diagnoses from
  the task and the public records and revises the part of its task; it is given nothing of the Proposer's question,
  explanations, expectations or names. The Curator owns the claims about shared skills and proposes changes of the
  library; each open question takes one of three routes (existing evidence, the evaluator, a trial the Proposer
  designs), and results return to the Curator that asked. The host checks feasibility, runs and scores frozen code,
  and alone publishes a version.
- **Start.** The learning task ran from the frozen submission of session 0028 with the shared package of round 18,
  released as `L0`.
- **Scene operations.** Three development starts of the benchmark; at most two operations for a trial; a thing set on
  another thing, beside it, or between two things; nothing changes during an episode.
- **Limits.** At most two passes from the Proposer to the Actor, the second only on a specific question the first left;
  four development trials; estimates of 250,000 (Proposer), 450,000 (Actor), 600,000 (Curator) and 400,000 (a return of
  results) tokens; 1,600,000 kept for the downstream test; an eight-hour development window and forty development
  episodes.
- **Scoring.** The primary outcome is goal completion with objects protected throughout the episode (evaluation
  version 4). A role is told the public record of a run and whether the task was completed at its end, and nothing
  else of how a run was judged.
- **Sealed on the host** during the cycle: the follow-up goal, its starts and its evaluation, and the retention starts
  of the learning task. The follow-up goal is sealed still. The retention starts were run after the cycle (section 6).

## 3. The chain of evidence

| step | who chose | on what | what it did | where to read it |
|---|---|---|---|---|
| 1 | fixed rule | a registered skill no run selected; notes that name an unchecked assumption | called the Proposer | `cycle-record.md` |
| 2 | Proposer (0030) | eight of the twenty runs on record | proposed one trial | `proposer/0030/proposal.json` |
| 3 | host | the simulator | stood behind the scene and ran the frozen code from it | `lc23-d01-0028.public.json` |
| 4 | fixed rule | a trial the Actor had not seen | called the Actor | `cycle-record.md` |
| 5 | Actor (0031) | seventeen runs of its current code | revised its own bowl-placement skill | `actor/0031/notes.md` |
| 6 | host | the hand-over | static checks passed; ran the revised code twice | `lc23-d01-0031.public.json`, `lc23-d1-0031.public.json` |
| 7 | fixed rule | the two runs of the revised code | no second pass; called the Curator | `cycle-record.md` |
| 8 | Curator (0032) | thirty-three runs of three tasks | retained `L0`; four claims on existing evidence | `curator/0032/curation.json` |
| 9 | host | the records the Curator named | all four claims rest on the same frozen implementation; decision `retain` | `cycle-record.md` |

### 3.1 What the Proposer observed and asked

The rule called it because `place_held_bottle` was registered and selected in no run, and because the notes of the
current code named assumptions no run had checked. Its reasoning, in its own words:

> All 20 runs on record completed. place_held_bottle, the skill never selected, can only be offered after
> relocate_bottle fails a set-down at a place it had validated. Nothing changes during an episode, so no scene operation
> can cause that.

So it did not test the never-selected skill. It tested notes assumption A5 instead ("a place satisfying all rules exists
in every start"), which it called "the weakest point of the relocation path": all five earlier relocations had put the
bottle at the same grid point. Its trial put the cream cheese on that point, with the bottle on the plate. It named four
explanations and what each would show in the public record: another place is found and everything ends as predicted;
no place exists; the longer carry is refused or ends with the bottle held; something is disturbed on the new way. It
used the five earlier relocation runs as the control and spent no trial on one.

### 3.2 What the run showed

The host confirmed the scene: the bottle stood on the plate at rest, the cream cheese stood on the table, nothing else
moved, and the task was not already complete. The frozen code then completed the task. The public record shows
`relocate_bottle` executed once with every predicted effect confirmed, at a place other than the one used before, then
`put_bowl_on_plate` executed and confirmed. `place_held_bottle` was not selected. No step ended otherwise than
predicted. The Proposer's first explanation held.

### 3.3 What the Actor concluded and changed

The Actor was given the task, one look at each development start, the seventeen runs of its current code and whether
each completed. It found every step judged as predicted and no failure to repair. It made one local change:
`put_bowl_on_plate` now offers one candidate binding (the first clear and reachable side), and one grasp side moved
earlier in the order. Its stated reason is that under the planner's neutral ordering a side no record had used could
otherwise be chosen. It left the monitor and the shared library untouched and recorded four assumptions it could not
check.

The two runs that tested the revision (the trial again, and one development start as it is) completed the task with the
same plans and the same number of control steps as before the revision.

**Correction, 2026-11-26 15:50 CST (section 9).** The sentence above is true and incomplete. Execution was identical
within each pair, and the planner's work was not:

| matched pair (session 0028 against 0031) | candidates | condition evaluations | solver calls in planning | control steps of the program |
|---|---|---|---|---|
| a development start as it is (`lc23-d1`) | 3 and 1 | 15 and 5 | 6 and 2 | 670 and 670 |
| the Proposer's trial (`lc23-d01`) | 50 and 22 | 626 and 246 | 24 and 14 | 1,720 and 1,720 |

The Actor's notes had predicted this effect: "Fewer solver calls in the search too."

### 3.4 Why no second pass started

The registered rule starts a second pass only on a specific question the first left: a step of the revised code that
ended otherwise than predicted, a run of it that did not complete the task, or a revised skill that no run selected.
None held.

### 3.5 What the Curator decided and why

The rule called the Curator because a part had been revised on its own records. It retained `L0`. Its reasons:

- The revision changes the bowl task's own skill only, and "the records give it no measured effect even there".
- Its analogue for the shared pool skills (offer only the first place) is not supported: every pool place already passes
  the required conditions and three checked legs before execution; the eleven set-downs on record at places outside a
  task's remembered places all stood; and a one-place pool would remove the alternatives the planner falls back on.
- The records since `L0` support the published entries as they stand.

Its four claims, all routed to existing evidence, and the host's answer:

| claim (skill) | records it named | of the same frozen implementation, skill executed | of them, every predicted effect confirmed |
|---|---|---|---|
| the relocation holds in a third task, from a plate to the table (`relocate_bottle`) | 7 | 7 | 7 |
| a bottle left in the hand is set down (`place_held_bottle`) | 3 | 3 | 3 |
| a relocation that cannot be completed ends as its entry declares (`relocate_bottle`) | 4 | 4 | 0, as the claim predicts: these are the declared failure endings |
| regular set-downs in the two earlier tasks (`relocate_bottle`) | 5 | 5 | 5 |

It asked for no run of the evaluator and no trial from the Proposer, so its hand-over was final. It recorded two
questions as open and untested: how the pool skills behave under the neutral ordering, and whether a frame verdict of
"occupied" under a held bottle was a false refusal.

### 3.6 What the host decided

The candidate is the published version, byte for byte: decision `retain`. `L0` stays the library. The host's evidence
marks, computed from every valid run on record: `relocate_bottle` is validated across goals (supporting runs in all
three tasks); `place_held_bottle` stays a candidate with no supporting run (see 5.3).

## 4. Cost

| | sessions | tokens (cache reads excluded) | wall clock |
|---|---|---|---|
| Proposer | 1 | 184,429 | 7 min 7 s |
| Actor | 1 | 318,089 | 8 min 1 s |
| Curator | 1 | 308,199 | 7 min 32 s |
| **producing the cycle's result** | 3 | **810,717** | 22 min 40 s of sessions |

- Development episodes: 4 of 40 (one run that opened the round, one trial, two runs that tested the revision), plus
  three look-only resets. From the first reset to the Curator's decision: 49 minutes.
- Downstream preparation cost: none; the preparations were skipped.
- Source-task retention: 18 frozen checks, 82 minutes, no session and no tokens.
- Researcher input: about 109 minutes before the cycle (the scene operations and the simulator behind them, about 49;
  the choice and feasibility checks of the follow-up goal, about 45; the rule and the walk of the starts, about 15).
  During the cycle the researcher chose no trial, wrote no hint, and made the five operator decisions of section 5.4.
- Tokens left of the cumulative allowance of 20,000,000 after the cycle: 3,830,373.

## 5. Missing links and limits

### 5.1 The trial exposed no gap, so nothing downstream can be attributed

The chain "observation, tested claim, library change, later decision or cost" stops at its second link. The tested
assumption held, the Actor found no failure, and the Curator found nothing to share. No changed library exists, so this
cycle says nothing about whether a library update helps a later task.

One shorter chain does reach a cost. The Actor read its own seventeen runs, changed how its bowl-placement skill offers
grasp sides, and on sealed starts of the same task the planner then weighed half the candidates and two runs avoided
a failed first try (section 6). Three links of it are weak or missing. The change did not come from the Proposer's
trial, which found nothing to repair. The Actor gave a reason for the new side order but did not predict the saving,
and it rests on one native start. And the evidence arrived after the Curator's decision and outside every role's view,
so nothing in the cycle could act on it.

**Correction, 2026-11-26 15:50 CST (section 9).** The last sentence holds for the two shorter executions only. The
reduction of the planner's work was already in the two matched development pairs (section 3.3), the Actor had predicted
it, and the Curator's workspace held the counters. So this chain has a fourth link the paragraph above leaves out: a
predicted planning effect, measured on matched runs inside the cycle, at equal execution. The link that is missing is
a different one. Nothing in the harness put the two versions' planning cost side by side, and nothing asked the Curator
whether a task's own skill, or this way of offering candidates, belongs in the shared library. That question stayed
open.

### 5.2 The Proposer named a question it could not test

The one never-selected shared skill can only be offered after a relocation fails at a validated place, and the
registered scene operations change nothing during an episode. The Proposer said so and tested something else. A
question the system identified therefore went unanswered because of the bounds of the operations, which the researcher
designed.

### 5.3 The host's evidence mark and the Curator's expectation differ

The Curator wrote that the host's evidence marks would record `place_held_bottle` as run and verified in three drawer
runs. They do not. In those three runs the host itself moved things during the episode (a registered change of round
18), and evaluation version 4, which reads the records alone, counts those movements as disturbances. The runs
therefore do not meet the quality requirement of the evidence rule, although the skill was executed with its effects
confirmed. Round 18's own registered scoring treated those runs differently. The mark is conservative for runs with a
change made by the host.

### 5.4 Operator decisions during the cycle (host-side addenda 1 to 5)

1. The registration was written by a run the operator meant as a rehearsal: a launcher dropped the variable that says
   where to write. Its content was checked against what was meant, and nothing differed. Nothing had run.
2. The ledger opens a round with an Actor session or a run of a session's code, not with a look. The first session by
   the rule is the Proposer's, so the round was opened by one host-chosen run of the frozen submission from a
   development start as it is.
3. The static check refused the Proposer's trial for its name: 33 characters against a bound of 24 that no text states.
   The operator took the proposal as handed over. This deviates from the frozen check.
4. The Actor's first preparation held the library-lookup sentence, which belongs to a new-task preparation only. The
   session had not started; it was prepared again with the frozen revision text.
5. The same unstated bound refused two of the Curator's check names. Same treatment as 3.

No session was spent on any of these, and the framework sources did not change after registration.

### 5.5 Other limits

- One trial was asked for where two were allowed, and one pass was run where two were allowed.
- The Actor's revision guards against the planner's neutral ordering, which no run on record uses. That purpose is
  untested. Its effect under the guided ordering is in section 6.
- The Curator's open questions (5.2 aside) are recorded and untested.
- The Curator did not use the evaluator or the Proposer routes, so those two return paths were exercised on the CPU only.
- Sessions cost well below their estimates (184,429, 318,089 and 308,199 against 250,000, 450,000 and 600,000).

## 6. Source-task retention

Registered before the cycle and sealed from the three roles: the code before the cycle (the frozen submission of
session 0028 with `L0`, frozen label `lc23-before`) and the code after it (the Actor's revision of session 0031 with
`L0`, `lc23-after`), each run once from nine starts no role saw. The nine are three native starts of the benchmark
(r1 to r3), each under the three conditions of the earlier comparison: as it is (x, clear), with the bottle beside the
bowl's way (y, bypass), and with the bottle on the plate (z, clearance). Eighteen frozen checks on 2026-11-26 from
01:12 to 02:34 CST, all valid, none with a model call. Public summaries: `lc23rB-*.public.json` (before) and
`lc23rA-*.public.json` (after).

| | before the cycle (0028) | after the cycle (0031) |
|---|---|---|
| primary outcome met (goal complete, objects protected throughout) | 9 of 9 | 9 of 9 |
| by condition: clear, bypass, clearance | 3, 3, 3 | 3, 3, 3 |
| the monitor declared the task done, and the declaration was confirmed | 9 of 9 | 9 of 9 |
| `put_bowl_on_plate` selected, executed, every effect confirmed | 9, 9, 9 | 9, 9, 9 |
| `relocate_bottle` selected, executed, every effect confirmed | 3, 3, 3 (the clearance starts) | 3, 3, 3 (the clearance starts) |
| `place_held_bottle` registered, selected | 9, 0 | 9, 0 |
| control steps, all nine runs | 9,030 | 8,490 |
| candidate bindings the planner weighed | 152 | 74 |
| condition evaluations in planning | 1,638 | 778 |
| solver calls in planning | 97 | 56 |

What the pairs show:

- **Nothing was lost.** Both versions met the primary outcome on all nine starts. The bottle was left in place on the
  six clear and bypass starts and relocated on the three clearance starts, by both.
- **The plans are the same.** The sequence of skills is the same in all nine pairs. In seven pairs the grasp side and
  the number of control steps are the same to the step.
- **The revision changed two runs.** On one native start (r1), in its clear and its clearance condition, the code
  before the cycle first tried to grasp the bowl from side 0. The approach failed (a move that timed out), and the code
  placed the bowl on its second try. The code after the cycle chose side 135 and placed the bowl on its first try. The
  bowl placement took 270 fewer control steps (750 against 480, and 739 against 469). On that start in the bypass
  condition both chose side 90 and placed the bowl on the first try.
- **The planner did less work.** With one candidate binding for the bowl placement, the planner weighed about half as
  many candidates and made about half as many condition evaluations. The Actor's notes predicted this ("fewer solver
  calls in the search too").

How far this goes:

- The Actor gave a reason for the new side order and did not predict the saving. Its notes: "135 moved before 270 and
  0 (135 placed in e2-z; 270, 0, 225, 45, 315 never tried)", that is, a side with a successful run on record before
  sides no run had tried. They add: "Only matters when 180 and 90 are both blocked or unreachable". On
  the development starts the code takes side 180 or 90, which is why the two development runs of section 3.3 showed no
  difference.
- The shorter execution rests on one native start and one run per version. It does not establish that side 135 is
  cheaper than side 0 in general.
- The retention starts were sealed, and the runs were made after the Curator's decision. No role's decision used this
  evidence. The Curator's sentence that the records give the revision "no measured effect" was true of the records it
  had.
- The effect belongs to the Actor's own skill for this task. It says nothing about the library, which did not change.

**Correction, 2026-11-26 15:50 CST (section 9).** Two sentences above are wrong. "The two development runs of section
3.3 showed no difference" holds for execution and not for planning (the table added to section 3.3). And the Curator's
sentence was not true of the records it had: the digests of the four development runs in its workspace carried the
planner's counters, which differ within both pairs. Its comparison named the plans, the places and the control steps,
and those were equal. What stays as written: the two savings of 270 control steps were not predicted, came from the
sealed retention checks, and reached no role.

## 7. What is not claimed

- That a library update helps or does not help a later task: no update was made.
- That the Curator can or cannot discover an abstraction: it judged that the records of this cycle support none.
- That the three-role loop finds gaps in general: one trial was run, and it confirmed an assumption.
- Anything about the sealed follow-up goal.

## 8. Files

- `harness.json`: the frozen harness record.
- `cycle-record.md`: the host's record of the cycle as a table (who chose each step, and on what).
- `proposer/0030/`, `actor/0031/`, `curator/0032/`: the task text each role was given and what it handed over.
- `lc23-*.public.json`: public summaries of the four development runs, each made from its public record only.
- `lc23rB-*.public.json`, `lc23rA-*.public.json`: the same for the eighteen retention runs (before, after).
- Host side only: the registration and its five addenda, the sealed registration of the paired test, the starts and
  their evidence, every evaluation, and the library with its release records.

## 9. Correction of 2026-11-26 15:50 CST

Written by Agent B (operator) at the user's word after a review of this report. The text of sections 1 to 8 is kept as
it was written; dated notes in sections 1, 3.3, 5.1 and 6 point here. No record, score or decision is changed.

**What the report got wrong.** It said that the Actor's revision showed no difference in the two development runs that
tested it, and that the Curator's "no measured effect" was true of the records it had. The operator had compared plans
and control steps and had not compared the planner's counters.

**What the public records show.** Each development run of the revised code (session 0031) has a matched run of the
code before it (session 0028) from the same start. Every figure below is read from the four public summaries
`lc23-d1-*.public.json` and `lc23-d01-*.public.json` (the planner's counters at its end).

| | `lc23-d1` (a development start as it is) | `lc23-d01` (the Proposer's trial) |
|---|---|---|
| candidates the planner weighed | 3 and 1 | 50 and 22 |
| condition evaluations in planning | 15 and 5 | 626 and 246 |
| complete sequences found | 3 and 1 | 84 and 20 |
| solver calls in planning | 6 and 2 | 24 and 14 |
| solver calls in generation, validation, execution | 0, 0, 0 and 0, 0, 0 | 7, 4, 4 and 7, 4, 4 |
| skills executed, in order | the same | the same |
| the planner's concluding evidence (result, tries, places) | the same text | the same text |
| control steps of the program | 670 and 670 | 1,720 and 1,720 |
| control steps sent in all (with the ten settling steps) | 680 and 680 | 1,730 and 1,730 |

- **Execution was identical within each pair.** The same skills ran in the same order with the same control steps for
  each skill and each function. The only differences in the execution summaries are call indexes, which are lower
  because fewer calls were made before execution began.
- **The Actor predicted the planning effect.** Its notes on the change say: "Fewer solver calls in the search too."
- **The Curator had access to the counters.** They were in the digests of the four runs in its workspace. Its
  decision compared plans, places and control steps (its summary: "same plans, same places, 670 and 1720 control
  steps") and did not mention them.
- **The 270 control steps are a separate finding.** The two shorter bowl placements appeared on sealed retention
  starts after the Curator's decision. The Actor did not predict a saving. It did state when the new side order
  matters ("Only matters when 180 and 90 are both blocked or unreachable"), and the development starts never met that
  condition.

**What this changes in the reading.** The evidence inside the cycle supports a local planning benefit of the Actor's
revision: less search for the same plan and the same execution, on two matched starts, as the Actor expected. It does
not show what the narrower offer costs on a start where the first choice fails, which no development run exercised.
Whether the finding belonged in the shared library remained open: the harness returned no paired cost figures to any
role and did not ask the Curator about a task's own skills.

**What does not change.** The original records; the primary outcome of 9 of 9 for both versions on the sealed starts;
the Curator's decision to retain `L0` and the host's decision `retain`; the registered rule for a second pass, which
did not fire; the skipped downstream preparations; and the cost figures of section 4.
