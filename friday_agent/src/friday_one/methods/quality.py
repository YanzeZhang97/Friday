"""The options of track F (`quality.*`). Each defaults to the Friday 1.0 rule; see :mod:`friday_one.methods`."""

from __future__ import annotations

from friday_one.methods import Option

REASSESSMENT_VERSION = "quality.reassessment_version"
VERDICT_FEEDBACK = "quality.verdict_feedback"
PRACTICE_FEEDBACK = "quality.practice_feedback"
FEEDBACK_LEVELS = ("words", "consequence", "thing", "step")

OPTIONS: list[Option] = [
    Option(
        name=REASSESSMENT_VERSION,
        default=11,
        changes="evaluator",
        summary=(
            "The evaluation version an offline reassessment of a campaign's archived host records reads beside the campaign's own "
            "(`deploy/operator/quality-eval/reassess_v12.py`, `reassess_v13.py`). 11: none beside it. 12: the candidate of Friday 1.0.1 "
            "(`friday_agent.handling_contact_v12`): what must bear a placed thing is decided by the goal's relation, a movable bearer must "
            "itself rest, and a thing the goal asks to be moved may be relocated by the fingers. 13: the second candidate "
            "(`friday_agent.handling_contact_v13`): version 12's principle 1, and principle 2 read from the consequences of each end of a "
            "grasp and from the thing's own scales in place of a universal descent and a universal tip, with cautions beside the answer. "
            "The campaign is judged by its `evaluation_version` whatever this says; a candidate's answer is written to a store of its own "
            "and told to no role. No stage of a campaign and no run of a frozen program reads this option: `reassess_v12.py "
            "--campaign-json` reads the value 12, and `reassess_v13.py` takes its version from the operator's command line."
        ),
        allowed=(11, 12, 13),
        objectives=(1,),
        costs="no episode and no token; a little processor time a run on its archived evidence, more under 13 than under 12 (measured on archived runs)",
        # No value is proposed here: which candidate a campaign is read beside is not the track's to say.
    ),
    Option(
        name=VERDICT_FEEDBACK,
        default="words",
        changes="conditions",
        summary=(
            "What the Actor is told of a verdict run beside whether the task was completed. `words` (Friday 1.0): one word for each "
            "principle, and the verdict message is 1.0's byte for byte. `consequence`: also, for each principle not met, the kind of "
            "what decided it, a phrase of a closed list (`friday_one.verdict_feedback.PHRASES`). `thing`: also which thing, named "
            "only by the Actor's own planner step or tool call in which its program took hold of it (any other is an object the "
            "program did not take hold of). `step`: also the Actor's own planner step and tool call in which the finding arose, or "
            "that it was read at the end of the run. No level tells a measure, a reference, a coordinate, a tier, a name of the "
            "simulator's or what would repair it. The findings are those of the evaluation the campaign registers, placed by the "
            "Host's attribution (`friday_one.verdict_findings`, read in `tools_actor`); above `words` the Actor's system text says "
            "what the level tells in place of `nothing more`. No value is proposed before a comparison of the levels exists."
        ),
        allowed=FEEDBACK_LEVELS,
        objectives=(1, 2),
        costs="no episode; a little processor time of the Host a verdict run (one reading of its evidence and record); a few tens of tokens a verdict above `words`",
    ),
    Option(
        name=PRACTICE_FEEDBACK,
        default="off",
        changes="conditions",
        summary=(
            "Whether a practice run may be assessed. `off` (Friday 1.0): practice runs are not assessed, and this is the only value "
            "this release accepts. `assessed` (the Actor may ask for the assessment of a practice run at the level of "
            "`quality.verdict_feedback`, each one counted against the stage's verdict runs) is reserved and NOT built: a practice "
            "run is not scored in 1.0, so building it means scoring practice runs with the registered commands and counting them "
            "in the stage's budget. A campaign that sets it is refused when its options are checked, rather than run as `off`."
        ),
        allowed=("off",),
        allowed_told="'off' (the value 'assessed' is reserved and not built in this release: a campaign that sets it is refused rather than run as 'off')",
        objectives=(1, 2),
        costs="nothing at `off`; `assessed` would add the registered scoring of each assessed practice run (evidence and evaluation), which a practice run does not have in 1.0",
    ),
]
