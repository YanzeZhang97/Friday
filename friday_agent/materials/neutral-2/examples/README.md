# Examples

Written by the operator from `api.md`, `skill_guide.md` and `monitor_guide.md`. They are the same in every
preparation.

- `tools.py`: one function for each family of public tools. A function shows how the tools of its family are
  called and how what they answer is read.
- `skeleton/`: the four files of a hand-over with nothing of a task in them: `program.py`, `skill_model.json`,
  `monitor.py`, `monitor_spec.json`. They show where each part goes and the form the framework reads: where the
  scene is observed, where a skill says what has to hold before it is tried, where it predicts what it leaves,
  where it acts, where its effect and anything it should not have changed are checked afterwards, and where an
  episode is watched while it runs.

The skeleton declares one skill, `act`, with one fact, `changed`. Both are placeholders. `act` stands for whatever
a task needs done, whether something is to be set somewhere, a part of the scene is to be moved, or a control is to
be switched; `changed` stands for whatever the instruction asks to hold at the end. A task may need one skill or
several, and other facts.

What is not in them: which things a task is about and how they are found, which skills a task needs and how
they are declared, how anything is taken, moved or let go, what is done when something goes wrong or is in the
way, how a search is bounded, and how the completion of a task is judged. Those are yours to write. No number in
the examples was chosen on a task.

The functions of `tools.py` were each called once on another scene of the benchmark and returned what their last
line builds. The skill of the skeleton sends no control step and reports that it did nothing, and its monitor
judges nothing.
