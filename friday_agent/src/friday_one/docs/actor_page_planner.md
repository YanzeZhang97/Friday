# What the planner does with your model

One episode: observe; while the goal check does not hold, search from the observed facts for a short sequence of
skills whose predicted effects reach the goal; execute the first step; observe again; judge the step; search again.
A new plan that is not the rest of the last one, or that follows a failed step, is a revision; revisions are bounded.

**Search.** For each skill the planner asks `candidates` for bindings (with `pool: true` your generator returns its
whole bounded pool and the planner takes the first `limit`). For a candidate it calls each condition's `check` and
each effect's `predict`. Predicted facts are overlaid on the observed ones for the next steps of a sequence, marked
as predicted; they never become observed facts. A sequence is complete when the goal check holds on the overlay.

**Estimate.** Each condition and effect has a reliability `(support + 1) / (support + counterexamples + 2)`. A
sequence's estimate multiplies, over its conditions, 1 (holds on observed facts), the reliability of the effect that
predicted what it read (holds on predicted facts), `1 - r` (fails) or `1 - r/2` (unknown), and the reliability of the
effects the goal rests on. The best estimate is chosen (ties: the cheapest by `cost_steps`, then the shortest). A
step of this episode that did what it predicted adds one to its effects' support for the rest of the episode.

**Exclusion.** Only a `required` condition on a hard basis (`geometry`, `solver`, `definition`) that `fails`
excludes a candidate. An `unknown` condition may name facts to observe again first. With `validate`, the first step
of the chosen sequence is validated before it runs; a refused step is set aside and another sequence is chosen.

**Execution and judgement.** `execute(facts, binding)` runs the step; it alone (and `finish`) may send control steps.
Then `observe` runs again and each predicted fact is compared with what was observed: `confirmed` (within the
tolerance), `contradicted` or `not_observed`. The step is judged `failed` (execute failed, a cancel counted as failed,
a contradicted effect or a failing completion check), `deviated` (a deviation was reported), `unconfirmed` (an effect
not observed or completion unknown) or `as_predicted`.

**End.** The episode ends when the goal holds (then `finish` runs once), a bound is reached, no sequence is found, or
the episode is over. `conclude(facts, history, end)` is then called once, without motion tools: your account
(`task`: complete / incomplete / unknown, `requirements`, `revision_request`, `evidence`). It decides nothing.

**What you read afterwards.** `run_view(run, "plan")` gives the planner's rows: each search (what was considered,
each condition's status), each step with its predicted and observed effects and its judgement, and your account.
`support` and `counterexamples` of your claims are filled by the Host from these rows of your valid verdict runs only,
and only while the code of the claim is the code that ran.
