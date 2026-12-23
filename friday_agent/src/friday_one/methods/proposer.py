"""The options of track B (`proposer.*`). Each defaults to the Friday 1.0 rule; see :mod:`friday_one.methods`.

What they change is described where it acts: :mod:`friday_one.tools_proposer`, :mod:`friday_one.stage_challenge`,
:mod:`friday_one.scenes`, :mod:`friday_one.coverage`, :mod:`friday_one.host_changes`; every sentence a role reads because of one is in
:mod:`friday_one.proposer_texts`. An outcome class, the record of a change that never came and the reconstruction of the
challenge stage are no options: they add fields to the Host's records and tell no role anything.
"""

from __future__ import annotations

from typing import Any

from friday_one.methods import Option

SCENE_FORMS = ("aside", "over", "opening", "sight", "at_lift")
"""The scene forms beyond those of 1.0 (:mod:`friday_one.scenes`)."""


def _forms(value: Any) -> bool:
    return isinstance(value, list) and all(isinstance(one, str) and one in SCENE_FORMS for one in value) and len(set(value)) == len(value)


OPTIONS: list[Option] = [
    Option(
        name="proposer.pacing",
        default="any",
        changes="method",
        also_changes=("conditions",),
        allowed=("any", "after_repair"),
        summary="`after_repair`: a proposal is taken only when every earlier question whose trials showed a registered sign has been handled, so that the next "
                "question is put to the program as revised. `any`: both questions may be asked before a revision. `after_repair` and `proposer.failures_account` "
                "`all` do not add up, though a campaign may name both and nothing refuses it: when a question's repair opens, no later question has been asked, so its "
                "message cannot name a failure of one. Each was proposed by itself, and which of the two aims holds is still to be decided. For the fewest repair rounds "
                "register `any` with `all`: one message names the failures of every question. For a repair that can be traced to the question that asked for it, register "
                "`after_repair`: each revision answers one question, and the next question tests the revised program.",
        objectives=(1, 2),
        costs="one more Proposer turn in a task whose first question showed a sign; when the next question shows one too, a repair round of its own (an Actor turn, and a retest "
              "from every start). `any` spends the later question's trials on a program that is about to be revised",
        recommended="after_repair",
    ),
    Option(
        name="proposer.scene_account",
        default="brief",
        changes="method",
        allowed=("brief", "full"),
        summary="`full`: `scene_ops` also says what each form measures from, when a change during the episode can happen, which surfaces are covered (a thing "
                "asked `on` one is refused under both values), how things of one name stand, and where the scene camera is.",
        objectives=(2,),
        costs="about 1,000 tokens once a task",
        recommended="full",
    ),
    Option(
        name="proposer.scene_forms",
        default=[],
        changes="method",
        allowed=_forms,
        allowed_told=f"a list of some of {list(SCENE_FORMS)}, each once",
        summary="More scenes a trial may ask for: a place off the line of a side (`aside`) or off the middle of a support (`over`), a part of a fixture moved before the "
                "episode (`opening`), a place toward the scene camera and the share of a thing it still sees (`sight`), a slip at the lift (`at_lift`).",
        objectives=(1, 2),
        costs="a few hundred tokens once a task; no episode",
        recommended=list(SCENE_FORMS),
    ),
    Option(
        name="proposer.history_account",
        default="brief",
        changes="method",
        allowed=("brief", "full"),
        summary="`full`: `history` also names the program version each trial and retest ran, the outcome class of each trial, why a question is untested, and scenes and "
                "proposals that were refused.",
        objectives=(2,),
        costs="a longer answer at each call (measured on a recorded campaign)",
        recommended="full",
    ),
    Option(
        name="proposer.coverage_account",
        default="counts",
        changes="method",
        allowed=("counts", "claims"),
        summary="`claims`: `coverage` counts evaluations by claim of the program that runs now (a claim whose code changed starts again, by the rule evidence is credited by), from how many distinct "
                "starts and scenes, and separates the program's own functions from the operator's kit. Counts and scopes only, in the order of the names.",
        objectives=(2,),
        costs="",
        recommended="claims",
    ),
    Option(
        name="proposer.allocation",
        default="fixed",
        changes="conditions",
        allowed=("fixed", "pooled"),
        summary="`pooled`: the same number of trial episodes in a task, spent over up to as many questions, each with at most the registered trials.",
        objectives=(2,),
        costs="no episode; Proposer tokens for more questions; more questions may ask for a revision than the stage allows",
    ),
    Option(
        name="proposer.failures_account",
        default="first",
        changes="method",
        allowed=("first", "all"),
        summary="`all`: the message that opens an Actor's challenge revision also names every other unrepaired failing run of the same program, under the Host's names and "
                "with its registered verdict: those of the same question, and of every other question asked by then. Under `proposer.pacing` `after_repair` no later question "
                "has been, so it then adds the other failing trials of the question itself, what an earlier question's repair left, and the retests a revision failed; "
                "only under `any` does the first message name the failures of all questions. So `all` and `after_repair` do not add up, though a campaign may name both and "
                "nothing refuses it; each was proposed by itself, and which of the two aims holds is still to be decided (`proposer.pacing`).",
        objectives=(1, 2),
        costs="about a hundred characters for each run named. A revision that answers several failures at once does not show which of them a change of the program was for; "
              "the record names all that were handed",
        recommended="all",
    ),
    Option(
        name="proposer.change_rule",
        default="as_run",
        changes="method",
        also_changes=("conditions",),
        allowed=("as_run", "must_come"),
        summary="`must_come`: a run whose scene asks for a change during the episode counts for the program only when its record shows that the change came as asked. Where the change "
                "never came, came only when the task was done, was tried by the Host and not made, did not stay as asked (the thing went on moving by itself, or the goal, or a part of it, held by the change alone) or is not known to have, a trial leaves its "
                "question open, a retest repairs no counterexample, and a revision is taken only when at least one start the program in force had failed from was asked again and met "
                "(`proposer.retest_minimum` asks for more). Signs count, starts are protected and retest sets are made as under `as_run`: of the same retests it takes no revision that `as_run` refuses. "
                "The Proposer is told beforehand which moments a program can avoid, by a scene check whether the runs on record came to the moment it names, and afterwards that "
                "its question was not asked. `as_run`: a valid run that shows no sign counts, whether or not the change came; the records and the report tell the two apart under both.",
        objectives=(1, 2),
        costs="no episode; a revision whose motion no longer meets the moment of the change is not taken; about 200 tokens a task",
        recommended="must_come",
    ),
    Option(
        name="proposer.retest_minimum",
        default="one_failure",
        changes="method",
        allowed=("one_failure", "every_failure", "every_start"),
        summary="Under `proposer.change_rule` `must_come`: how many of a revision's retests must have tested it, the change having come as asked, for it to be taken. `one_failure`: "
                "at least one start the program in force had failed from; the others untested stay on record as such and are owed by the next revision. `every_failure`: each of them. `every_start`: "
                "every start of the retest set, the protected ones among them. Where no retest is untested the option says nothing: so under `as_run`, unless "
                "`proposer.not_as_asked` is `void`.",
        objectives=(1, 2),
        costs="no episode; `every_failure` and `every_start` refuse more revisions, each already paid for",
    ),
    Option(
        name="proposer.not_as_asked",
        default="counts",
        changes="method",
        also_changes=("conditions",),
        allowed=("counts", "void"),
        summary="What the signs of a run count for in which the Host's change came and was not as asked (the thing went on moving with nothing touching it, or the goal, or a part of "
                "it, held by the change alone), or in which the Host failed to make it and is not on record as having left the scene as it was. `counts`: a sign counts against the program, as in Friday 1.0. `void`: the run is no evidence for the program and none against it, in a trial and "
                "in a retest alike: its signs are recorded and not read, it makes no counterexample, repairs none and protects nothing; its scene stays among the starts a "
                "revision is run from. `void` discards signs that Friday 1.0 counts; a run whose change never came, came only when the task was done, or is not known to have come as asked, is not touched by it.",
        objectives=(1,),
        costs="no episode; under `void` fewer counterexamples, and revisions taken over signs that are not read",
    ),
    Option(
        name="proposer.recovery_rule",
        default="no_sign",
        changes="method",
        also_changes=("conditions",),
        allowed=("no_sign", "after_change"),
        summary="How a run in which the Host's change came is read. `no_sign`: by the registered signs alone, so that a program that loses a thing to the change, takes it again and "
                "completes the task still shows one, the step the change cut short. `after_change`: such a run is recovered and shows no sign when only the step under way at "
                "the change ended otherwise than predicted, at least one step followed and all as predicted, the task was completed and no principle was violated. Every run "
                "without a change is read as before. Meant with `proposer.change_rule` `must_come`, under which a slip is otherwise repaired by neither way. Beside the method, `after_change` changes which "
                "evidence counts: a recovered run, which the registered signs make a counterexample, is then none.",
        objectives=(1, 2),
        costs="no episode; about 70 tokens a task; fewer revisions, those a recovered trial asked for",
        recommended="after_change",
    ),
    Option(
        name="proposer.revision_account",
        default="brief",
        changes="method",
        allowed=("brief", "full"),
        summary="`full`: the message that opens an Actor's challenge revision also says what the Host itself changed in the run it is handed, and, after a revision that was "
                "not taken, that it was not and from which starts it showed a sign; a practice run from such a scene says whether the change came. No thing and no word of "
                "the Proposer is named.",
        objectives=(1, 2),
        costs="one or two hundred tokens a revision",
        recommended="full",
    ),
    Option(
        name="proposer.revision_rule",
        default="all_clean",
        changes="method",
        also_changes=("conditions",),
        allowed=("all_clean", "no_loss"),
        summary="When an Actor's challenge revision is taken. `all_clean`: when no start it is run from shows a sign, the failures it was not handed among them. `no_loss`: when "
                "every retest is valid, no start the program in force met shows a sign and at least one start that program failed from is met; the failures it leaves stay on "
                "record as standing, and the next revision is handed one of them and owes them all. The effect on learning is unmeasured.",
        objectives=(1, 2),
        costs="no episode beyond the registered revisions; a revision taken may be followed by another where `all_clean` had none to ask for",
    ),
]
