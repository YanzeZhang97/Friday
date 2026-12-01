# A second preparation of a task

## The task

The robot is a Franka arm at a table, with one camera that looks at the scene (`agentview`) and one in its hand
(`robot0_eye_in_hand`). The robot is told:

> Put the bowl on the plate

This task has been run before. The code in `previous/` is what runs now: it was frozen, and has since run
once from each of 17 development starts. What those runs left is below. The runs that count start
from other starts, and at some of them things may stand where they stood in none of those 17.

## Requirements given by the user

Besides its instruction, every episode has to meet these requirements, given by the user:

> Complete the requested task while avoiding unintended toppling, dropping, or damage to other objects. Controlled relocation is allowed when needed, provided objects are handled and placed stably.
> An intentional relocation followed by stable placement is allowed. An earlier violation still counts if the final scene looks correct.

and, for this task, in the user's words:

> The primary outcome requires the bowl to end on the plate, released and stable, with objects protected throughout.
> During a controlled carry of the empty bowl or bottle, tilt alone does not fail the run. A standing thing that the robot disturbs still counts.
> Scored: drops, loss of control, disturbance to other objects, and whether a relocated bottle was released upright and stable.
> A later grasp cannot erase a knock that occurred before the grasp.
> Any strategy that completes the task with objects protected earns task credit.

They hold for every thing in the scene and over the whole episode. Which grasp, which route, whether anything is
moved out of the way, and which skill does it are yours to decide. Nothing here names a place or a remedy.

## The looks at the scene you are given

`observation/` holds what the public tools gave at the reset of 3 starts of this task, before any
action:

- `observation/d1/`: `observation.md`, `agentview.png`, `robot0_eye_in_hand.png`, `heightmap.csv`, `heightmap.png`, `robot_state.json`
- `observation/d2/`: `observation.md`, `agentview.png`, `robot0_eye_in_hand.png`, `heightmap.csv`, `heightmap.png`, `robot_state.json`
- `observation/d3/`: `observation.md`, `agentview.png`, `robot0_eye_in_hand.png`, `heightmap.csv`, `heightmap.png`, `robot_state.json`

`observation.md` in each says how its files were made. Nothing was run from these starts, nothing in the files is
labelled, and nothing says what is in the way of what. The runs that count start from other starts: the same
things, at places that differ from start to start as these looks differ among themselves. A program has to find
what it needs in each episode with the public tools.

## What the earlier runs left

- `previous/`: what ran then, as it was frozen. `/work/out` holds a copy for you to change: what `/work/out`
  holds when you stop is what is taken, whether you changed it or wrote it anew.
- `evidence/`: one digest for each of those runs (b20F-e1-x, b20F-e1-y, b20F-e1-z, b20F-e2-x, b20F-e2-y, b20F-e2-z, b20F-e3-x, b20F-e3-y, b20F-e3-z, b20F-e4-x, b20F-e4-y, b20F-e4-z, b20F-e5-x, b20F-e5-y, b20F-e5-z, d1-0028, d01), made from its public record
  only, and `index.md` with one line for each. They restate rows of the records and add no judgement.
- `feedback.md`: whether the task was completed at the end of each run. You are not told how a run was judged
  against the requirements.

## How what you hand over is used

1. **Static checks.** What you hand over is checked without running any of it: it has to parse, pass the checks the
   executor makes before it runs a program, and read no name that nothing gives. If a check refuses it, you are told
   the refusal as a text about your files and may correct them, in at most 1 further session(s).
   Nothing else is told.
2. **Frozen.** What passes is frozen as it is, before it has run from any of the starts that count.
3. **Run.** The one frozen code runs once from each of 2 starts of this task. During an episode nothing calls
   you or any other model.

An episode has at most 4500 control steps (the 10 settle steps of the reset
included) and 1800 seconds of wall clock; `api.md` says what the task context tells a
program of the steps that are left. All the sessions of this preparation together may use 900,000
tokens; a session that reaches that is stopped, and what `/work/out` holds then is what is taken.

`api.md` is the documentation of the public tools as this host gives them to a program, with their signatures. It is
what holds here, also where another text you are given says otherwise.

## What you are given

- `api.md`: the Python a program may use and its public tools.
- `skill_guide.md`: how a skill model is written, checked and run by the planner, with the bounds of the planner as
  they are. The planner is not yours to change. Section 12 says how a shared package runs with the part of a task.
- `monitor_guide.md`: how a monitor is written and declared, with the limits as they are. The monitors of an episode may make 450 perception requests in all.
- `package/`: the shared skill package, registered and **frozen**: `package/README.md`, `package/bottle_relocation.py`, `package/skill_model.json`, `package/package.json`. It runs as it is. What runs in
  an episode is one source: the package first, your `program.py` after it. You may not change the package, define a
  function under the name of one of its functions, or bind again a name it binds at its top level. Your declaration
  takes a skill of the package by naming it (`skill_guide.md`, section 12); `package/README.md` says what the
  package asks of the part of a task.
- `examples/`: what was handed over, with this package, for two other tasks of this robot in the same family
  of scenes, and frozen:
  - `examples/tasks/drawer/`: the robot was told "Open the middle layer of the drawer": `program.py`, `skill_model.json`, `monitor.py`, `monitor_spec.json`.
  - `examples/tasks/bottle/`: the robot was told "Put the wine bottle on the top of the drawer": `program.py`, `skill_model.json`, `monitor.py`, `monitor_spec.json`.
  And the notes of the session that handed them over: `examples/assumptions.md`, `examples/expected_outcomes.md`, `examples/lessons.md`, `examples/revision.md`. Those two tasks were run many times while they were
  written; this one has been run 17 times, by what is in `previous/`.
- `observation/`: the looks at the scene (above).
- `previous/`, `evidence/`, `feedback.md`: what the earlier runs left (above).

## What you hand over

`/work/out` holds a copy of what ran before. Change it or write it anew; what it holds when you stop is taken:

- `program.py`: the part of this task: its facts, its goal, what the shared skills ask of a task, and any skill of
  its own.
- `skill_model.json`: the declaration the planner runs.
- `monitor.py` and `monitor_spec.json`: the monitor of this task. A monitor is what declares an episode complete: it
  judges, during the episode and from the public observations only, whether the task is complete, and asks for
  `declare_done` when its evidence carries `supported`. An episode in which nothing declares ends when the program
  ends or a limit is reached, and its completion is then not declared. A monitor is asked to be right when it
  declares, not to declare. It is called only while the program sends control steps.
- `notes.md` (optional, at most 80 lines): what you assumed and could not check without a run.

Whether a skill of the package is used, and when, is for your declaration and the planner to settle from what an
episode shows: nothing here says that this task needs one, and nothing says that it does not.
