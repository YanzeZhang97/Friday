# Maintaining the shared skill library

## What the library is

Friday's tasks share a skill library: one package of code with a declaration of the skills it shares and its own
usage documentation. A task registers a shared skill by naming it in its declaration; in an episode a planner
chooses and binds the registered skills from what it observes, and the code runs frozen, with no model call. When a
new task is prepared, the session that prepares it is given the library as it is published (`library/README.md`, `library/bottle_relocation.py`, `library/package.json`, `library/skill_model.json`), and decides
from that what to register. What a later task can take from the library is therefore what the package and its own
documentation say and do.

The version published now is `L0`. Its history:

- L0: the shared package of round 18 as registered (session 0025), the library before the learning cycle of round 23

## Why you are called now

The part of a task was revised on its own records since the library was last published: a local revision may hold for other tasks.

## What you are given

- `library/`: version `L0`, as published. It is for reading.
- `/work/out/package/`: a copy of it, for you to change.
- `tasks/bowl/`: the robot is told "Put the bowl on the plate". `part/` is the part of the task that runs now with the library; `earlier/` holds 2 earlier version(s) of that part, oldest first (session-0026, session-0028); `records/` holds one digest for each of 24 run(s) on record and `index.md`; `feedback.md` says whether the task was completed at the end of each.
- `tasks/drawer/`: the robot is told "Open the middle layer of the drawer". `part/` is the part of the task that runs now with the library; `records/` holds one digest for each of 7 run(s) on record and `index.md`; `feedback.md` says whether the task was completed at the end of each.
- `tasks/bottle/`: the robot is told "Put the wine bottle on the top of the drawer". `part/` is the part of the task that runs now with the library; `records/` holds one digest for each of 2 run(s) on record and `index.md`; `feedback.md` says whether the task was completed at the end of each.
- `invocations.md`: for each run on record, which skills were registered, selected, executed and verified, and which
  functions of the library sent the control steps of each executed skill. Made from the public records only.
- `cases.md`: the development cases the host can run again, by task, each with the scene it begins from and the runs
  on record that began from it.
- `skill_guide.md`: how a skill model is written, checked and run by the planner; section 12 says how the package
  runs with the part of a task.

The records are development records. Nothing here says how a run was judged against its requirements beyond
`feedback.md`.

## What you may decide

In the user's words: "It can propose an executable template, narrow its scope, split it, or recommend withdrawal. Each proposal should identify its supporting records, expected effect, and tested limits." Keeping the library as it is is a decision like the others.

- `template`: share something executable that the records support: a skill, a condition, or a part of one.
- `narrow`: keep a shared skill and narrow what its entry and documentation say it holds for.
- `split`: make of one shared skill several with different scopes.
- `withdraw`: take a shared skill out, with the records that speak against it.
- `retain`: leave the library as it is.

"Let the evidence determine the level of abstraction." How general an entry is said to be is your decision, and the records decide it: an entry the
records support for one kind of thing only is as good an outcome as a wider one.

The parts of the tasks are not yours to change. If a change of the library needs the part of a task to change, say
which and how (`adaptations`): the Actor makes that change as a session of its own, and 1 such
session(s) can be opened in this cycle. A skill that no part registers is executed by no run.

## Your claims and how they are checked

In the user's words: "The Curator owns the claim about a skill and decides how to revise it. The independent evaluator executes checks and scores the evidence. The Proposer designs a new experiment when one is needed." You are the Curator. The evaluator is the host: it runs frozen code and
returns to you what the public records show.

A claim about a shared skill is what its entry and the documentation say it does and holds for. For each question
your claim leaves open, say which of three ways answers it (`checks`):

- `existing_evidence`. "Use existing evidence when records from the same frozen implementation already answer the Curator's question. Identify the records, the behavior actually exercised, and the scope they support." The host compares the code behind the skill in the
  package that produced each record you name with the code behind it in `/work/out/package`: a record of other code
  does not answer for yours, and is told to you as such.
- `evaluator`. "Call the evaluator directly when an existing development case can answer the question. This includes checking a revised candidate, reproducing a failure, or running a source-task regression. If the result already gives the Curator enough evidence to act, return it directly." You name cases of `cases.md`. The host runs the frozen code of the task
  from each with `/work/out/package`, and with the published version beside it when you ask for that.
- `proposer`. "Ask the Proposer for a counterexample or control when existing cases leave competing explanations that would lead to different decisions about the skill. The Curator states what is uncertain and what result would change its decision. The Proposer designs a bounded trial within the allowed scene operations. The host checks feasibility, and the independent evaluator runs and scores the frozen candidate, with the parent version where applicable. If the question cannot be resolved within the available cases or budget, record the uncertainty and limit the claim accordingly." You do not design the trial.

This session may ask for at most 8 run(s) of the evaluator in all (a case run with the published
version beside the candidate counts twice) and for at most 1 trial request(s) to the
Proposer. After this session 2 more session(s) of yours can be opened to return results to you.

## What you hand over

- `/work/out/package/`: the package as you propose it, with its `README.md` and `skill_model.json` saying what a
  session that prepares a new task has to know to use it. For `retain` the host takes the published version, whatever
  this directory holds.
- `/work/out/curation.json`, one JSON object:
  - `decision`: one of `"template"`, `"narrow"`, `"split"`, `"withdraw"`, `"retain"`.
  - `summary`: what you propose and why, in a few sentences.
  - `entries`: for each shared skill your proposal adds, changes, narrows, splits or withdraws:
    `{"skill": name, "change": one of ['added', 'changed', 'narrowed', 'split', 'withdrawn'], "supporting_records": [names of runs on record],
    "expected_effect": what a run would show if the proposal is right, "tested_limits": what the records did and did
    not cover, "scope": what the entry is said to hold for}`. For `retain` the list may be empty.
  - `adaptations`: a list of `{"task": name, "what": text}`, empty when no part has to change.
  - `checks`: a list, empty when you ask for none. Each is `{"id": a short name in lower-case letters, digits and
    '-' that you have not used before, "skill": the shared skill it is about, "question": what is uncertain,
    "prediction": what a record would show if your claim holds, "would_change": which result would change your
    decision about the skill and to what, "route": "existing_evidence", "evaluator" or "proposer"}` and, by route:
    - `existing_evidence`: `"records": [names of runs on record], "behaviour_exercised": what the skill did in them,
      "scope_supported": what they support and no more`.
    - `evaluator`: `"purpose": one of ['check_candidate', 'reproduce_failure', 'regression'], "cases": [{"task": name, "case": name}],
      "with_published": true or false`.
    - `proposer`: `"explanations": [the accounts the cases on record leave, at least two]`.
  - `verdicts`: when checks came back, for each of them `{"check": id, "decision": one of ['retain', 'narrow', 'revise', 'withdraw'],
    "why": text}`: whether you retain, narrow, revise or withdraw the skill as the candidate has it.

## How your proposal is used

1. **Static checks.** The package has to pass the checks of every shared package, each `supporting_records` has to
   name runs you were given, and the entries you list have to be the entries that differ from version `L0`.
   A refusal is told to you as a text about your files.
2. **Your checks.** The host answers each check by its route and returns the results to you in a session like this
   one. A hand-over that asks for no check of the kinds `evaluator` or `proposer` is final.
3. **Runs for publication.** The host runs the parts of the tasks with your final package: acceptance runs of the task
   the change comes from, and regression runs of every task that uses the library. You do not choose them, and their
   judgement is not returned to you.
4. **Decision.** The host publishes a new version, keeps your package as a candidate beside the library, or rejects
   it, by rules fixed before this session. A candidate that loses a run the published version completed is rejected.
   A candidate is published when it loses none and every skill it adds or changes was executed, with its predicted
   effects confirmed, in at least one of those runs that met its requirements; otherwise it is kept as a candidate.
   Earlier versions stay as they are.
5. **Evidence level.** The host, not you, marks each shared skill: a `candidate` while runs of one task support it,
   `validated across two goals` once the same frozen implementation was executed with its predicted effects in runs
   of two different tasks, each meeting its quality requirements.

This session may use 1,000,000 tokens; a session that reaches that is stopped, and what `/work/out` holds
then is what is taken.
