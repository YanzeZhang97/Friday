# Preparation of a task that has not been run

## The task

The robot is a Franka arm at a table, with one camera that looks at the scene (`agentview`) and one in its hand
(`robot0_eye_in_hand`). The robot is told:

> Put the bowl on the plate

This task has not been run by anyone: there is no record of an episode of it, and none will be made before what you
hand over is frozen.

## Requirements given by the user

Besides its instruction, every episode has to meet these requirements, given by the user:

> Complete the requested task while avoiding unintended toppling, dropping, or damage to other objects. Controlled relocation is allowed when needed, provided objects are handled and placed stably.
> An intentional relocation followed by stable placement is allowed. An earlier violation still counts if the final scene looks correct.

They hold for every thing in the scene, the one the instruction names included, and over the whole episode. At the
end the thing the instruction names is to be where the instruction asks, set down by the gripper, released and at
rest. Any way of completing the task that meets the requirements is as good as any other.

Nothing here names a place or a remedy.

## The one look at the scene you are given

`observation/` holds what the public tools gave at the reset of one start of this task, before any action:

- `observation/observation.md`
- `observation/agentview.png`
- `observation/robot0_eye_in_hand.png`
- `observation/heightmap.csv`
- `observation/heightmap.png`
- `observation/robot_state.json`

`observation/observation.md` says how each file was made. Nothing was run from that start, nothing in the
files is labelled, and nothing says what is in the way of what. The runs that count start from other starts of the
same task: the same things, set where the benchmark sets them, at places that differ from start to start. A program
has to find what it needs in each episode with the public tools.

## How what you hand over is used

1. **Static checks.** What you hand over is checked without running any of it: it has to parse, pass the checks the
   executor makes before it runs a program, and read no name that nothing gives. If a check refuses it, you are told
   the refusal as a text about your files and may correct them, in at most 1 further session(s).
   Nothing else is told.
2. **Frozen.** What passes is frozen as it is, before it has run once.
3. **Run.** The frozen code runs once from each of 5 starts of this task. During an episode nothing calls you
   or any other model.

An episode has at most 4500 control steps (the 10 settle steps of the reset
included) and 1800 seconds of wall clock; `api.md` says what the task context tells a
program of the steps that are left. All the sessions of this preparation together may use 1,000,000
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
  written; this one has not been run.
- `observation/`: the one look at the scene (above).

## What you hand over

Write into `/work/out`:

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
