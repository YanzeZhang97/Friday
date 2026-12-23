"""The options of track Q: what a Curator may ask of the records and of one more run, and what becomes of a failure of a task's
own frozen program that the runs of its curation round find.

Both restore a mechanism of framework 0.60.0 that Friday 1.0 has not (``cycle_five``: the Curator's one request to the Proposer,
``CURATOR_REQUEST``; the late revision after a sign in a run of a Curator's check, rule 1 of its module text), in the form 1.0's
economy allows: no session is added, every run is one of an allowance that exists, and nothing happens where nothing was found.
The defaults are Friday 1.0: no tool, no step, no event, no sentence.
"""

from __future__ import annotations

from . import Option

OPTIONS = [
    Option(
        name="inquiry.question", default="off", changes="method", also_changes=("conditions",), allowed=("off", "records", "investigate"), objectives=(2, 3), recommended="investigate",
        summary="`records`: the Curator has one more tool, `inquire`: a question about an entry (a condition, an effect, a counterexample, its scope) with the "
                "decision its answer would change and what it would do under each answer; the Host answers it from the runs on record, with the runs named, "
                "and makes no run. `investigate`: where the records do not answer, the two answers would be acted on differently, and the task's frozen "
                "program has a valid run without a sign under a change of the scene that is on record and came in that run as asked, the copy that uses the entry is run from that same "
                "start under that same change (the gate's rule: one repeat when it does not meet), and the two are read side by side. `off` (1.0): no such tool.",
        costs="`records`: no episode, no session; the tool with its schema and the sentences that continue rule 15 of the Curator's system text (about 1,500 "
              "characters, some 400 tokens; under `investigate` about 2,100 and 500; cached after the first request) and what the Curator spends asking. `investigate`: also at "
              "most 4 episodes a round, from the round's own allowance "
              "(`quotas.curator.episodes_per_round`), in at most 2 questions; none where the records answer or the rule of value refuses.",
    ),
    Option(
        name="inquiry.repair", default="none", changes="conditions", allowed=("none", "record", "leftover"), objectives=(1, 2), recommended="record",
        summary="`record`: after a task's curation round the Host reads every run the round made of a task's own frozen program and writes what it found "
                "(`curation_failure`, by attribution: the original program, a candidate alone, undetermined; `repair_opportunity`: outstanding); no run, no "
                "session. `leftover`: also, where the round's own task has a failing start and a revision after the freeze is left of the registered three "
                "(`budgets.challenge.revisions` + `late_revisions`, counted over the challenge, the ordinary start and the curation together), the Host runs "
                "the program from that start once more, recorded whole; a failure that shows again goes to the task's Actor in one revision turn (stage "
                "`late-2`: the challenge revision's message, quotas and token ceiling), and the revision is taken only when it shows no sign from the failing "
                "start, from every start the program had met (the gate's among them) and from every protected start. A revision that is taken is the program "
                "the store then holds for the task: its runs are entered and its units put, and later copies of the task are made from it. `leftover` is not to be registered as it stands: "
                "nothing asks whether a gate holds a start back, neither of the starts it adds to those a revision must show no sign from nor of the failing start whose run "
                "it hands the Actor. It waits until both leave such starts out. `none` (1.0): a start the original does not meet from is not eligible, and nobody is told.",
        costs="`record`: nothing. `leftover`: nothing where no run of the round shows a sign in the original; else 1 to 2 episodes of the "
              "round's allowance to confirm, and, when the failure shows again and a revision is left, one Actor turn (within "
              "`stage_tokens.actor_challenge_revision` and `quotas.challenge_revision`) and one retest run a required start. The registered total of "
              "revisions after the freeze is not raised.",
    ),
]
