# Examples

Written by the operator from `api.md`, `skill_guide.md` and `monitor_guide.md`. They are the same in every
preparation.

- `tools.py`: one function for each family of public tools. A function shows how the tools of its family are
  called and how what they answer is read.
- `skeleton/`: the four files of a hand-over with nothing of a task in them: `program.py`, `skill_model.json`,
  `monitor.py`, `monitor_spec.json`. They show where each part goes and the form the framework reads.

What is not in them: which things a task is about and how they are found, which skills a task needs and how
they are declared, how a thing is taken and set down, what is done when something goes wrong, and how the
completion of a task is judged. Those are yours to write. No number in the examples was chosen on a task.

The functions of `tools.py` were each called once on another scene of the benchmark and returned what their last
line builds. The skeleton declares no skill and its monitor judges nothing. A hand-over needs at least one skill,
and the static check says so of the skeleton as it is; nothing else of it is refused.
