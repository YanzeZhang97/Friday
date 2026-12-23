**Alternatives, later steps and refusals.** The planner chooses among the bindings your generators return and among the
sequences they make. It sees nothing of a choice your `execute` makes. Where a step can be done in more than one way,
each way returned as a candidate of its own can be ranked and excluded, validated by the skill's `validate` when it is
the first step of the sequence chosen, and, after a failed step, passed over for another; a way tried only inside
`execute` cannot. A pass of the search takes the first {first} candidates of a generator. {second} With `pool: true` a
candidate may carry `rejected` (a reason: it is recorded and takes no place) or a `cost_steps` of its own.

A condition of a later step is evaluated during the search on the facts the steps before it predict;
`facts.source(name)` then says `predicted`. `plan_motion` can be asked about such a state (`start_joints`, `carried`,
`absent`), and `solve_ik` about a pose of the hand in it; `check_motion` and `check_release` answer from where the arm
is now, unless their pages say they take a start. An answer about a state that does not exist yet is a prediction.

A refusal found by a condition or by `validate` uses no executed step, and no revision unless the sequence chosen
instead is not the rest of the last plan: the candidate is set aside and another sequence is chosen, when one is left.
The same refusal found inside `execute` ends the step as `failed`, and the plan after it is a revision. An episode has
{revisions} revisions and {attempts} executed steps.

`candidates(facts, limit, history)` is given the steps executed so far, oldest first; an entry holds `skill`, `key`,
`binding`, `execution`, `reason` and `judgement`. Until a step that neither failed nor deviated, a sequence whose step
did is chosen again only when the search has no other complete sequence left, apart from those `validate` refused or
could not judge. Asked again about a scene that has not changed, a solver gives the answer it gave, unless that answer
was `unknown`.
