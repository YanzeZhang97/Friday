# Choosing the next development trial

## The task

The robot is a Franka arm at a table, with one camera that looks at the scene (`agentview`) and one in its hand
(`robot0_eye_in_hand`). The robot is told:

> Put the bowl on the plate

Every episode has to meet these requirements, given by the user:

> Complete the requested task while avoiding unintended toppling, dropping, or damage to other objects. Controlled relocation is allowed when needed, provided objects are handled and placed stably.
> An intentional relocation followed by stable placement is allowed. An earlier violation still counts if the final scene looks correct.
> The primary outcome requires the bowl to end on the plate, released and stable, with objects protected throughout.
> During a controlled carry of the empty bowl or bottle, tilt alone does not fail the run. A standing thing that the robot disturbs still counts.
> Scored: drops, loss of control, disturbance to other objects, and whether a relocated bottle was released upright and stable.
> A later grasp cannot erase a knock that occurred before the grasp.
> Any strategy that completes the task with objects protected earns task credit.

The code that runs is frozen between sessions: a declaration of skills, the programs behind them and a monitor. A
planner chooses and binds the skills in each episode from what it observes. No model is called during an episode.
Another role, the Actor, reads the public records of the runs and revises that code. You do not: you decide what is
run next, so that what is run is worth learning from.

## Why you are called now

A skill the task registers, or one its last revision added or changed, has been selected in no run on record of the code that runs now, or the notes of that code name an assumption no run has checked.

## What you are given

- `current/`: what the code that runs now declares: `skill_model.json` (the skills the task registers, with their
  conditions and predicted effects), `notes.md` when the session that wrote it left one (what it assumed and could
  not check), and `library/` (the shared skill library the task takes skills from: `README.md` and
  `skill_model.json`). The programs themselves are not given.
- `records/`: one digest for each run on record, made from its public record only, and `index.md` with one line for
  each. They restate rows of the records and add no judgement.
- `feedback.md`: whether the task was completed at the end of each run. You are not told how a run was judged
  against the requirements.
- `starts/`: one look at each development start, as the public tools gave it at a reset, before any action.

The runs on record, and the scene each began from:

- `b20F-e1-x`: a start of the benchmark, as it is; run by the code that runs now
- `b20F-e1-y`: a start the host set up before the episode: the wine bottle was set at another place and nothing else was moved; its look is the reset of the record; run by the code that runs now
- `b20F-e1-z`: a start the host set up before the episode: the wine bottle was set at another place and nothing else was moved; its look is the reset of the record; run by the code that runs now
- `b20F-e2-x`: a start of the benchmark, as it is; run by the code that runs now
- `b20F-e2-y`: a start the host set up before the episode: the wine bottle was set at another place and nothing else was moved; its look is the reset of the record; run by the code that runs now
- `b20F-e2-z`: a start the host set up before the episode: the wine bottle was set at another place and nothing else was moved; its look is the reset of the record; run by the code that runs now
- `b20F-e3-x`: a start of the benchmark, as it is; run by the code that runs now
- `b20F-e3-y`: a start the host set up before the episode: the wine bottle was set at another place and nothing else was moved; its look is the reset of the record; run by the code that runs now
- `b20F-e3-z`: a start the host set up before the episode: the wine bottle was set at another place and nothing else was moved; its look is the reset of the record; run by the code that runs now
- `b20F-e4-x`: a start of the benchmark, as it is; run by the code that runs now
- `b20F-e4-y`: a start the host set up before the episode: the wine bottle was set at another place and nothing else was moved; its look is the reset of the record; run by the code that runs now
- `b20F-e4-z`: a start the host set up before the episode: the wine bottle was set at another place and nothing else was moved; its look is the reset of the record; run by the code that runs now
- `b20F-e5-x`: a start of the benchmark, as it is; run by the code that runs now
- `b20F-e5-y`: a start the host set up before the episode: the wine bottle was set at another place and nothing else was moved; its look is the reset of the record; run by the code that runs now
- `b20F-e5-z`: a start the host set up before the episode: the wine bottle was set at another place and nothing else was moved; its look is the reset of the record; run by the code that runs now
- `p19F-s1`: a start of the benchmark, as it is; run by code that has since been revised or by another version of the library
- `p19F-s2`: a start of the benchmark, as it is; run by code that has since been revised or by another version of the library
- `p19F-s3`: a start of the benchmark, as it is; run by code that has since been revised or by another version of the library
- `p19F-s4`: a start of the benchmark, as it is; run by code that has since been revised or by another version of the library
- `p19F-s5`: a start of the benchmark, as it is; run by code that has since been revised or by another version of the library

## The scene operations you may ask for

A trial begins from one of the development starts (`d1`, `d2`, `d3`): saved starts of this task as the benchmark has them,
whose looks are in `starts/`. Before the episode the host may set things, by at most 2
operation(s) for a trial, applied in the order you give them. A trial without an operation runs from the start as it
is. Nothing changes during an episode.

Things an operation may set: "bowl", "plate", "wine bottle", "cream cheese". Things a place may be given by: "bowl", "plate", "wine bottle", "cream cheese", "stove", "cabinet". A thing is always set upright,
at rest, and nothing else is moved by the host. Lengths are metres in the robot's frame (x away from the robot, y to
its left), the frame the public tools use.

- `{"op": "set_on", "thing": T, "on": R, "offset_m": [dx, dy]}`: T stands on top of R, at R's centre moved by the
  offset (the offset may be left out).
- `{"op": "set_beside", "thing": T, "of": R, "offset_m": [dx, dy]}`: T stands on the table, at R's centre moved by
  the offset.
- `{"op": "set_between", "thing": T, "from": A, "to": B, "fraction": f, "aside_m": s}`: T stands on the table on
  the straight line from A's centre to B's centre, at the fraction f of the way (0 at A, 1 at B), moved s to the left
  of the direction from A to B (negative: to the right; `aside_m` may be left out).

No offset or `aside_m` is larger than 0.3 m in size. The host then lets the scene come to rest
without the robot and refuses a trial whose scene it cannot stand behind: a set thing that does not stand upright and
at rest, another thing that moved while the scene came to rest, a thing off the table or out of the robot's reach as
the task has it, or a scene in which the task is already complete. A refusal is told to you as a text about your
proposal, and a refused trial uses none of the trials that are left.

## The budget

4 development trial(s) are left in this cycle; a proposal asks for at most
2, for instance a case and its control. This session may use
500,000 tokens; a session that reaches that is stopped, and what `/work/out` holds then is what is taken.

## What you hand over

Write `/work/out/proposal.json`, one JSON object:

- `decision`: `"trial"` or `"stop"`. In the user's words: "A harder case, a simpler control, or stopping can all be reasonable choices." Stopping is right when no trial you
  may ask for would tell something the records do not already tell.
- `question`: what the trial is to settle, in a sentence or two.
- `evidence`: the names of the runs on record your question rests on (may be empty when there is none).
- `explanations`: the different accounts the trial would tell apart, at least one.
- `trials`: for `"trial"`, a list of `{"name": ..., "start": ..., "operations": [...], "kind": "case" or "control"}`.
  A name is lower-case letters, digits and `-`.
- `expected`: for each trial, what each explanation predicts would be seen in its public record, as
  `{"trial": name, "if": which explanation, "observable": what the record would show}`.
- `reason`: why this is the most informative use of a trial now, or why to stop.

## How your proposal is used

The host checks that each trial is one you may ask for and that its scene can be stood behind, and runs the frozen
code once from each. The Actor is then given the task and the public record of each run, under a name of the host's,
and diagnoses it without your question, your explanations or your expectations: what you write is kept on the host
and reaches no other role. You will be given the records in turn if you are called again.
