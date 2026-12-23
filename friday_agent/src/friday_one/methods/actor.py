"""The options of track A (`actor.*`). Each defaults to the Friday 1.0 rule; see :mod:`friday_one.methods`."""

from __future__ import annotations

from friday_one.methods import Option

OPTIONS: list[Option] = [
    Option(
        name="actor.plan_diagnosis", default="off", allowed=("off", "recorded", "recorded_and_replayed"), changes="method", objectives=(2,),
        recommended="recorded_and_replayed",
        summary="What the Actor is told when a search finds no sequence. `recorded`: the result of a run whose planner ended so says which skill had no candidate, "
                "which condition excluded it, what it read and which skill predicts that. `recorded_and_replayed`: `check` also makes the search of the current files "
                "again on facts observed by runs the Actor holds, without an episode, and tells the sequence or the diagnosis.",
        costs="no episode and no model call; a little processor time per `check` that makes searches again (measured on recorded searches); a few sentences more in a "
              "result without a sequence"),
    Option(
        name="actor.late_values", default="unsaid", allowed=("unsaid", "said"), changes="method", objectives=(2,),
        summary="Whether the page `planner` says what a search can read and that steps after the first are bound anew after each executed step. Its last sentence is "
                "advice: it prescribes how a generator and an `execute` are built where a value is measured by an earlier step. So it stays off unless an experiment is "
                "about advice.",
        costs="about 150 tokens where the page is read"),
    Option(
        name="actor.repeats", default="counted", allowed=("counted", "told", "bounded"), changes="method", also_changes=("conditions",), objectives=(2,),
        summary="A check refused for the reasons of the check before it, and a run that ended as an earlier one from the same start did. `counted`: on the Host's record "
                "only. `told`: the result says so, and says of a run, where it is not zero, how many steps failed as an earlier one with the same binding did, how many "
                "requests to a solver repeated an earlier one on the same frame, and in how many searches a skill of the chosen sequence had one candidate. `bounded`: and "
                "an identical refused check is no progress for `session.turns_without_progress`. So `bounded` also moves a stop rule: a stage reaches the registered number of "
                "turns without progress sooner. No value is proposed: the three counts of a run were added after one had been, and were chosen with diagnostic cases in view.",
        costs="at most some 120 tokens per result; `bounded` can end a stage earlier"),
    Option(
        name="actor.practice_allocation", default="registered", allowed=("registered", "progress"), changes="conditions", objectives=(1, 2),
        summary="`progress`: when a stage's practice runs are used up and the last run got further than every run before it (one more skill did what it predicted, or the "
                "goal was observed for the first time), one more run is granted, at most three times in a stage.",
        costs="at most 3 practice runs and 3 x the episode's control steps per stage of the Actor"),
    Option(
        name="actor.frame_lists", default="each", allowed=("each", "spans"), changes="method", objectives=(2,), recommended="spans",
        summary="How a result names the frames a run keeps. `each`: every frame by its name; as spans of steps only where the names would not fit in a text. "
                "`spans`: always `run:<name>@<step>` with the steps as spans (`0-1760 every 5, 1763`), which name the same frames.",
        costs="none; a result is shorter, the more frames it names (measured on recorded results)"),
    Option(
        name="actor.run_history", default="names", allowed=("names", "steps"), changes="method", objectives=(1, 2), recommended="steps",
        summary="What the Host tells of the runs a conversation holds. `names`: `status` gives each run's kind. `steps`: `status` gives each run's version of the files "
                "and each step's judgement, in the order they were made, and a result names a step that did what it predicted in an earlier run from the same start and "
                "not in this one, with what changed for its skill between the two versions, and a step that has not done so in several versions in a row.",
        costs="no model call; a line or two more for each held run in `status` (measured on recorded runs), and a sentence or two in a result for each such step (estimated)"),
    Option(
        name="actor.decision_facts", default="off", allowed=("off", "on_demand"), changes="method", objectives=(2,),
        summary="Whether `run_view` has the part `facts`: of one run the Actor holds, or of one skill in every run it holds, one row for each step the planner opened, with "
                "every fact last observed before it by the program's own name, each condition's status, the judgement and the execution status, as the run's public record has "
                "them and in its order. The Host selects, compares, counts and marks nothing.",
        costs="no episode and no model call; some 90 tokens in the tool's description, and where it is asked for one row a step, longer the more facts the program observes, "
              "at most 24,000 characters (about 8,000 tokens) an answer"),
    Option(
        name="actor.probe_program", default="alone", allowed=("alone", "offered"), changes="method", objectives=(2,), recommended="offered",
        summary="Whether `probe` can put the program of the workspace's files before its snippet, so that one function of it is called on a recorded frame without an "
                "episode. The sandbox, the tools that read and move nothing, the frames and the charge (one observation query) are those of `probe`.",
        costs="no episode; a little processor time per call that asks for it (measured on a recorded program); some 300 characters in the tool's description"),
    Option(
        name="actor.library_because", default="none", allowed=("none", "optional"), changes="method", objectives=(2, 3),
        summary="Whether an entry of `skills` may hold `because`: one sentence naming a library entry and what of the scene it did not cover. `none`: it is refused as any "
                "entry the declaration does not have. `optional`: the page `skill_model` says that it may stand there and that nothing asks for it; the Host keeps it and "
                "leaves it out of what runs. The Host's own record of what was adapted and what was not taken is written whatever this says.",
        costs="no episode and no model call; 476 characters (some 120 tokens) where the page is read, and some 40 tokens for each sentence the Actor chooses to write"),
    Option(
        name="actor.kit_log", default="as_given", allowed=("as_given", "copies"), changes="method", objectives=(2, 3),
        summary="What the kit's log keeps. `as_given`: `kit_note` keeps the object it is given and answers whether it did, and a program may read and change `KIT_NOTES`. "
                "`copies`: it keeps a copy and answers nothing, `kit_notes` gives a copy, and a program that names `KIT_NOTES` is refused with the reason. Under "
                "`evidence.identity_scheme: 3`, and under `copies` alone, a function that keeps a note is then no part of every other claim that does; a claim whose code reads "
                "`kit_notes` still has every function that keeps one. The page `kit` shows the functions the programs have.",
        costs="no episode and no model call; one sentence more on the page `kit`; a copy of each value noted, at most twice"),
    Option(
        name="actor.early_draft", default=False, changes="method", objectives=(2,),
        summary="Whether the task text asks for a first version that runs early and is refined from its record. It is advice on how to work and holds no fact of the "
                "framework, so it stays off unless an experiment is about advice.",
        costs="about 100 tokens per conversation; it may use practice runs earlier"),
    Option(
        name="actor.alternatives", default="unsaid", allowed=("unsaid", "said"), changes="method", objectives=(2,),
        summary="Whether the page `planner` says that ways of a step returned as candidates of their own can be ranked, excluded and passed over and a way tried inside "
                "`execute` cannot, when a search makes a second pass, that a condition of a later step is evaluated on predicted facts, which tools can be asked about such a "
                "state, what a refusal uses by where it is found, what `history` holds, when a failed sequence is chosen again, and the campaign's bounds.",
        costs="about 550 tokens where the page is read"),
]
