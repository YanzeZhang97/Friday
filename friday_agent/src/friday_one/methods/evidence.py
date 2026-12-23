"""The options of track D (`evidence.*`). Each defaults to the Friday 1.0 rule; see :mod:`friday_one.methods`.

They are read by :mod:`friday_one.applicability`. ``evidence.identity_scheme`` says by which rule two programs hold the
same claim (:mod:`friday_one.forms`). Three decide which executed steps count for a claim and one what a step
says of it (class ``conditions``: they change what a role's counts rest on, and add no run); ``evidence.host_change`` says
what the step the Host's own change of a scene came in says of it, in the library's ledger too; three shape the estimate a reading of a
claim reports and the planner uses under ``evidence.planner_score: steps``; two change how the planner scores a
sequence; two say when the planner is given what the runs on record show and from which runs. With every default the
ledger of a submission, its declaration, the composed program and every choice of the planner are those of Friday 1.0.

``evidence.handed_at`` and ``evidence.accumulate`` are read by the Host at the start of a formal run and by no role
(``zero_tokens``), and so is ``evidence.identity_scheme``, which the Host also reads when it links an earlier program
with a later library; under ``evidence.handed_at: run`` the other ten are read there too (``zero_tokens_under``), and
under ``submission`` only by a submission of the Actor, which an evaluation of given programs has none of.
"""

from __future__ import annotations

from friday_one.methods import Option

OPTIONS: list[Option] = [
    Option(
        name="evidence.identity_scheme", default=2, allowed=(2, 3), changes="method", also_changes=("conditions",), objectives=(2, 3), zero_tokens=True,
        summary="By which rule a claim in one program is the claim in another, so that a run of the one is evidence of the other "
                "(`friday_one.forms.claim_record`). `2`: the code the claim and what constructs its skill's bindings reach, read on the whole program: every "
                "function of it counts that may change a table the code reads, whether or not a run can enter it. `3`: the same code as a run can execute it "
                "under the declaration it ran under, every library skill written out from the package the program was assembled with. A function nothing can "
                "enter (the declaration does not name it, nothing executed at loading and no function that can be entered reads it, no decorator was handed it) "
                "counts by its decorators and defaults alone. In turn the places the planner calls the claim's functions from count, and where a function "
                "entered for another skill, the goal or `finish` can change something the claim's code reads, the claim is one of the whole declared program. "
                "Which records count is thereby changed everywhere evidence is credited: at a submission, at the start of a run, when a program is linked with a "
                "later library, in the Proposer's counts by claim and in the Host's account and its record of every attempt. Every record names its scheme, and no identity of one scheme is "
                "one of another. No value is proposed before the comparison on the records is read.",
        costs="none in runs and tokens; the Host reads each program once more for each declaration it ran under, and keeps what it read (a little processor time a program)"),
    Option(
        name="evidence.sources", default="verdict", allowed=("verdict", "formal", "formal_and_practice"), changes="conditions", objectives=(2,),
        summary="Which valid runs of the code a claim is about count for it. `verdict`: the Actor's verdict runs. `formal`: also the other formal runs the "
                "Actor may know of: the Host's run from the ordinary start, the retests, and a trial once it is handed over. `formal_and_practice`: also the Actor's "
                "practice runs. The Curator's runs count under no value of this option (`evidence.accumulate` is what can hand a planner some of them), and the runs of "
                "the final verification are read for nobody inside a campaign. A run counts only under the identity the claim had in the program that ran; "
                "a run the reader was not shown never counts for it, and an evaluation run counts for nobody. No value is proposed: more sources change what the planner "
                "weighs and so which step it executes, which no recorded run can show the effect of, and under `evidence.attribution: step` a failed step of a trial counts "
                "against every condition that held for it.",
        costs="no run and no model call; the Host reads the records of runs it already holds once more per check (a little processor time a run)",
        zero_tokens_under=(("evidence.handed_at", "run"),)),
    Option(
        name="evidence.count_unit", default="execution", allowed=("execution", "situation", "unit"), changes="conditions", objectives=(2,),
        summary="What counts once. `execution`: every executed step. `situation`: one step for each claim, start, sequence of steps before it and binding key; a "
                "later step of the same situation with the same outcome adds nothing (running one start again raises no count), one with another outcome is kept "
                "and listed as a conflict. `unit`: a step that is for an effect, or for the step itself, counts once a test (the code of the claim, the "
                "registered start, whether the Host's change of the scene had come, the steps before it that moved with their code and judgement, the binding with "
                "its text), and one against it once a situation (failures of one skill on the same roles that follow one another with no success between them are "
                "one); a condition's counts are one for each start and set of roles. Where the steps of one test came out differently, each of them counts. No value is proposed: another "
                "count changes what the planner weighs and so which step it executes, which no recorded run can show the effect of.",
        costs="none",
        zero_tokens_under=(("evidence.handed_at", "run"),)),
    Option(
        name="evidence.attribution", default="step", allowed=("step", "staged"), changes="conditions", objectives=(1, 2),
        summary="What an executed step says of the claims of its skill. `step`: the rule of 1.0: a condition is supported by a step it held for that went as "
                "predicted and contradicted by one it held for that failed, and an effect is supported or contradicted by the facts it predicted. `staged`: the "
                "step is read by how far it came. An effect is supported by a step that brought it and contradicted by one that did not, those that failed before "
                "the act was carried out and those a check said had failed included. A condition is supported by a step that failed while the condition failed, and "
                "contradicted by one that went as predicted while it failed in a run whose registered verdict was met; a step executed while it held, was unknown "
                "or was not told counts neither way. A step the Host's own change came in, one that ran an entry the Host had disabled, one in which a service gave "
                "no answer and one that was not judged count for nothing, and neither does an effect whose facts were not observed or were already so before "
                "the step. For an effect the option selects no run, and it changes no claim's kind and basis: a required condition on a hard basis excludes as "
                "declared. A condition's count against comes from met runs alone, so the weight the planner gives it where it fails, (against + 1) / (for + "
                "against + 2), is a lower bound on how often the step goes well there; what is left out for that is kept beside the count in the submission's "
                "record (`as_predicted_left_out`: the run missed; it has no verdict). The Host's words of a condition and the page `planner` say which rule is in "
                "force; the lists a release wrote for a library skill taken as it is keep the meaning of 1.0. Under `evidence.unguarded_support: not_counted` a "
                "step that went as predicted is left out whichever way it counts, and a failed one never. Independent of `evidence.count_unit`. No value is "
                "proposed: `staged` changes what the planner weighs and so which step it executes, which no recorded run can show the effect of.",
        costs="no run and no model call; the Host reads the records of runs it already reads once more (a little processor time a run)",
        zero_tokens_under=(("evidence.handed_at", "run"),)),
    Option(
        name="evidence.host_change", default="as_closed", allowed=("as_closed", "interrupted"), changes="method", also_changes=("conditions",), objectives=(2, 3),
        summary="What the step the Host's own change of a scene came in says of the claims of its skill (a trial's scene may ask the Host for one change during "
                "the episode; a retest, a gate run or a practice run from that scene meets it again). `as_closed`: what its closing gave, as any other step and as "
                "in 1.0: it is negative where an effect was contradicted or the step failed with its conditions holding, and positive where it closed as "
                "predicted; a negative row opens a blocking conflict on the library entry the step ran, and a release writes the step among the entry's support or "
                "counterexamples. `interrupted`: it is for no claim and against none. In the library's ledger its rows have polarity 0 and the reading "
                "`interrupted_by_the_host`, open no conflict and are in neither list a release writes, and the Curator's `ledger` tool shows them as undetermined "
                "rows without saying that a scene asked for a change; where a planner's or an Actor's counts are read from runs other than verdict runs "
                "(`evidence.sources`, `evidence.handed_at: run`) the step is in none of them. The other steps of the run count as they did, those after the change "
                "among them. `interrupted` takes away negatives and conflicts, and support as well, that 1.0 has. Under `evidence.attribution: staged` a planner's "
                "or an Actor's counts leave the step out whichever value this is. A verdict run meets no change. No value is proposed.",
        costs="none in runs and model calls; under `interrupted` an entry has fewer rows for and against it, so that it can be verified, or stay unverified, where by the rule of 1.0 it is not",
        zero_tokens_under=(("evidence.handed_at", "run"),)),
    Option(
        name="evidence.unguarded_support", default="counted", allowed=("counted", "not_counted"), changes="conditions", objectives=(1, 2), recommended="counted",
        summary="A step beside which every check of the monitor raised. `counted`: it supports a claim like any other. `not_counted`: it does not (the row is kept "
                "as `guard_void`); a step that contradicts a claim counts whatever its monitor did, and a step no check fell in counts unless no check of its "
                "whole run ran. The default is the value proposed: leaving out the support of such steps while keeping their contradictions selects rows by "
                "their outcome, so that where a monitor raises throughout a claim reads as failing whatever its steps did. What the monitor did stays on every "
                "row (`guard`) and in `applicability.scopes` (`unguarded`); a monitor that never ran is a matter of the run and of the report, not of which "
                "outcomes count. The value stays for the comparison.",
        costs="none in runs; where a monitor raises throughout, a claim holds its contradictions alone and its estimate falls below the share of its steps "
              "that go as predicted",
        zero_tokens_under=(("evidence.handed_at", "run"),)),
    Option(
        name="evidence.prior", default="uniform", allowed=("uniform", "pooled"), changes="method", also_changes=("conditions",), objectives=(2,),
        summary="What a claim without rows is taken to be, in the estimate a reading reports (`applicability.estimate`, `scope`) and in the planner's score under "
                "`evidence.planner_score: steps`. `uniform`: one half. `pooled`: the share of the admissible rows of the same kind of the task that came out "
                "true, whatever their code. Both weigh as two rows. The planner's score `claims` is the 1.0 formula whatever this value. No value is proposed: under "
                "that score `pooled` changes a reported estimate and no decision, and under `steps` nothing shows its effect.",
        costs="none",
        zero_tokens_under=(("evidence.handed_at", "run"), ("evidence.planner_score", "steps"))),
    Option(
        name="evidence.scope_rho", default="1.0", allowed=("1.0", "0.5", "0.25", "0.0"), changes="method", objectives=(2,),
        summary="What a row counts for a binding other than its own, between 0 and 1, in the same two places as `evidence.prior`. `1.0`: a row counts whole "
                "whatever its binding (the count of 1.0). Below 1 a row counts whole for a binding within one width of its own and by this share elsewhere, so "
                "that a failure at one value of a parameter does not weigh as much against another value. No value is proposed: under the score `claims` it changes a "
                "reported estimate and no decision, and under `steps` nothing shows its effect.",
        costs="none",
        zero_tokens_under=(("evidence.handed_at", "run"), ("evidence.planner_score", "steps"))),
    Option(
        name="evidence.scope_width", default="1.0", allowed=("1.0", "0.5", "2.0"), changes="method", objectives=(2,), recommended="1.0",
        summary="How far a row reaches along a number of a binding, as a multiple of the range the claim's own rows cover on that number (at least 1 % of the "
                "value). Read only where `evidence.scope_rho` is below 1.",
        costs="none",
        zero_tokens_under=(("evidence.handed_at", "run"), ("evidence.planner_score", "steps"))),
    Option(
        name="evidence.planner_score", default="claims", allowed=("claims", "steps"), changes="method", objectives=(1, 2),
        summary="How the planner scores a sequence. `claims` (1.0): the product of what its conditions and the effects they read are trusted, each claim by its "
                "count. `steps`: the product, over its steps, of how far each step is trusted to go as predicted for its binding, from the admissible rows of "
                "that step's own code and the steps of the episode, with the penalty of 1.0 for an advisory condition that fails or is unknown; a binding that "
                "has just failed is scored last and nothing is excluded. The declaration then holds those rows (at most 64 a skill) and the planner's rows say "
                "each score. No value is proposed: `steps` changes which step is executed, which no recorded run can show the effect of; it stays off until "
                "the live comparison written for it (protocol P1) has run.",
        costs="no run and no model call; the declaration grows by one line a row (at most 64 a skill) and a search by one estimate a candidate",
        zero_tokens_under=(("evidence.handed_at", "run"),)),
    Option(
        name="evidence.risk", default="neutral", allowed=("neutral", "by_purpose"), changes="method", objectives=(1, 2),
        summary="Read only under `evidence.planner_score: steps`. `neutral`: a step is scored by the mean of its estimate. `by_purpose`: by the mean plus one "
                "standard deviation in a practice run (an untried binding is worth trying) and minus one in every other run (what was shown is preferred), so "
                "a verdict run no longer chooses exactly as the practice run before it. No value is proposed before protocol P1.",
        costs="none",
        zero_tokens_under=(("evidence.handed_at", "run"), ("evidence.planner_score", "steps"))),
    Option(
        name="evidence.handed_at", default="submission", allowed=("submission", "run"), changes="method", also_changes=("conditions",), objectives=(2,), zero_tokens=True,
        summary="When the planner of a program is given what the runs on record show of its claims and steps. `submission`: the counts a submission of the "
                "Actor writes into its declaration, once; every run of that submission reads the same file. `run`: at the start of every formal run the Host "
                "composes a part beside the frozen program from the valid formal runs on record before it (of this task and, for code that kept its identity, "
                "of the tasks before): for each claim the rows of the identity it has in that program, and under `evidence.planner_score: steps` the rows of "
                "its steps with their bindings. An instance of a library skill's schema has the identity of its entry in every task that takes it, whatever "
                "its ports are wired to, and its rows count in the version of the entry they were executed in; a library skill taken as it is keeps the "
                "lists its release wrote. The bundle and its hash are what they were; the part is named by its SHA-256 in the step of the task's log, "
                "in the run's host summary and in the planner's start row, and composing it again from the logs gives the same bytes. By default only runs "
                "of classes the Actor has been told of or may know are read (`evidence.sources` among them; a trial only once the log says it went to the "
                "Actor, and the trials a challenge revision gives the Actor are those that failed), and of the tasks before only what was on record when the "
                "run was named. A practice run and a look are handed nothing. In a gate "
                "of the Curator the program as frozen then holds the counts of its earlier runs and the variant under test holds none for the steps it "
                "changed: the two differ in what they hold as well as in their code. No value is proposed: `run` changes what the planner of a later "
                "run of the same program weighs, which no recorded run shows the effect of.",
        costs="no run and no model call; at the start of each formal run the Host reads the logs of the tasks before and the programs of the formal runs on "
              "record, and each record once in the life of its process (a little processor time a run, measured on a recorded campaign, growing with the runs on record), "
              "and writes one small file"),
    Option(
        name="evidence.accumulate", default="none", allowed=("none", "gates", "given", "trials"), changes="method", also_changes=("conditions",), objectives=(2,), zero_tokens=True,
        summary="Read only under `evidence.handed_at: run`: which classes of run the planner is handed beside those the Actor may know, for the planner of "
                "the same code alone (no role reads them, and no ledger of a submission counts them). `none`: no other; of the trials it then holds "
                "those given to the Actor, which are the failing ones, so that its counts of trials are chosen by their outcome. `gates`: also the runs of the "
                "Curator's gates and controls from the working starts of a gate, and no other of its runs: one from a start that any gate holds back is never "
                "among them, whatever its outcome, nor is one from a start that is not known as a working one (an original run before its gate chose its starts, "
                "an eligible start beyond the working ones, a sweep's start), so that no planner, of the Curator's runs or of an Actor's, holds what a gate keeps from the Curator. "
                "A gate then no longer compares runs of one fixed program: within a gate a later run's planner holds the "
                "outcomes of the earlier ones from its working starts, and a later run of the same code that a role is shown carries, in the numbers of its planner's start row, "
                "counts of runs that role was not shown. `given`: in an evaluation of given programs, the evaluation's own earlier runs of the same code, "
                "in the evaluation's order: its runs are then no longer independent repetitions of one fixed program, and its figure is that of a program "
                "that gathers experience over its runs, not comparable with a figure made without it; such an evaluation is registered on starts of its "
                "own and not on the starts a campaign holds out for its final figure. `trials`: also every valid run of a trial of this code, whatever its "
                "outcome and whether or not it went to the Actor, from when the run is on record: the planner of a later trial then holds the outcomes of the "
                "earlier ones, and a later run of the same code that the Actor or the Curator is shown carries, in the numbers of its planner's start row, "
                "counts of trials that role was not shown. Under no value are the runs of a final verification read, and "
                "under no value a run from a start the campaign holds out (`seeds.final_fresh`): what a planner is handed never rests on a held-out "
                "start. No value but `none` is proposed: each is allowed by the PI for one campaign and "
                "registered there.",
        costs="none beyond `evidence.handed_at: run`"),
]
