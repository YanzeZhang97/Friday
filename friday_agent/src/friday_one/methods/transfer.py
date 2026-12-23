"""The options of track T (`transfer.*`): backward transfer by version adoption. Each defaults to the Friday 1.0 rule; see
:mod:`friday_one.methods` and :mod:`friday_one.transfer`."""

from __future__ import annotations

from friday_one.methods import Option

OPTIONS: list[Option] = [
    Option(
        name="transfer.adoption", default="none", changes="method", also_changes=("conditions",), allowed=("none", "gate_equivalent", "protected"), objectives=(1, 3), recommended="protected",
        summary="Whether a copy of an accepted task's program that the Host made for the curation, and that takes a published library entry in place of the task's own code, "
                "can become that task's official program (a *version adoption*; the program the Actor wrote is kept and is always its first version). `none`: never, the 1.0 rule: "
                "a copy is evidence about an entry, and the final verification takes the Actor's program. Under both other values the Host decides after each round, with no session "
                "and no token, from the campaign's own training records: the copy's gate passed, its entry is published and not withdrawn, and the copy was made from the task's "
                "official program of that moment. `gate_equivalent` asks nothing more: what the registered gate requires of a `preserved` reading, at the starts the gate drew; "
                "it does not show the copy from a start that protects the task's program. "
                "`protected` asks in addition a valid run of the copy itself, meeting the registered outcome, from every protected start of the task (its registered start, the "
                "ordinary start, the starts of late retests, the trial scenes its programs met, with the scene's change come as asked where one is asked) and from every start "
                "an earlier adopted version was shown from; one valid run that does not meet rejects the copy; a missing run leaves it `insufficient`, named with what is missing. "
                "The latest adopted version is what later rounds copy from and what the final verification links and runs; every decision is a record of the campaign's log.",
        costs="no tokens, no session, no round; no episode of its own (`transfer.completion` is what runs one)",
    ),
    Option(
        name="transfer.completion", default="none", changes="conditions", allowed=("none", "allowance", "earlier_tasks"), objectives=(3,), recommended="allowance",
        summary="Under `transfer.adoption` `protected` only. `none`: a copy is adopted only where the runs on record already cover every start the rule asks for. `allowance`: "
                "the Host runs the copy from the starts that are missing, one run each (one more when a run is not valid), stopping at the first that does not meet, as runs of "
                "the round charged to its episode allowance: inside what the round left of it, never beyond, and counted in what the next round carries over. `earlier_tasks`: the same, only "
                "for a copy of a task earlier than the round's own (a later round's knowledge reaching an earlier program); a copy of the round's own task is then adopted only on runs on record.",
        costs="at most one counted episode for each missing protected start of each copy considered (two to four for a task as registered today), inside the round's allowance; no tokens",
    ),
]
