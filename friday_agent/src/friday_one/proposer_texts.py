"""Every sentence the Proposer, or the Actor of a challenge revision, reads only because an option of track B is set
(:mod:`friday_one.methods.proposer`), and one it reads under every option (:func:`rests_elsewhere`). But for that one, none of them
is used under the defaults and the texts are those of Friday 1.0.

The sentences are constant but for the registered counts, the rules' own numbers and the public names of the task's things.
None names a task, a skill or an earlier outcome, and none says what to ask."""

from __future__ import annotations

# ---- under every option: a check of a scene that did not hold, told like the others
RESTS_ELSEWHERE = "the {thing} does not come to rest on {surface}"
RESTS_WHERE = ": what it stands on there lies {where} it"  # above, below or beside


def rests_elsewhere(thing: str, surface: str, where: str | None) -> str:
    """What was found when a thing set `on` a surface stands elsewhere; ``where`` None: nothing bears it."""
    return RESTS_ELSEWHERE.format(thing=thing, surface=surface) + ("" if where is None else RESTS_WHERE.format(where=where))


# ---- under every option, read by the Proposer: the finding on `exercises` (1.0 named a file the Proposer does not have)
SKILLS_NAMED = "`/work/program/skill_model.json`"
"""Where the skills of the program are declared: the place the Proposer has them in."""

# ---- proposer.pacing: after_repair
PACED_ROLE = ("Questions are asked one after the other. When a trial shows a registered sign, the Host goes on with it after your turn, and your next proposal is "
              "taken when that has ended: it is then put to the program as it stands by then.")
PACED_FIRST = "When the trials of a proposal show a registered sign, end your turn: the Host goes on with them and resumes this conversation."
PACED_REFUSAL = ("The Host has not yet gone on with the signs the trials of {questions} showed. End your turn: it does so then, and resumes this conversation with the "
                 "program as it stands. This used nothing.")

# ---- proposer.coverage_account: claims
CLAIMS_TOOL = ("Counts of what the runs on record showed of the frozen program as it stands: per skill executions and step judgements; per condition holds, fails, unknown and "
               "per effect confirmed, contradicted, not observed, while it stood on what it stands on now, and from how many starts and scenes; the program's own "
               "functions with no recorded entry. ")
CLAIMS_BASIS = ("A claim is a condition or an effect of a skill of the program that runs now. It stands on its code, on the program's monitor (but for a skill with "
                "`ports`) and on the framework. `counts`: how often it was seen with each status in runs of a program in which it stood on the same; `starts`: from how many "
                "distinct starts and scenes; `before_it_changed`: how often it was seen while it stood on another of these. "
                "`functions.never_entered`: the program's own functions with no recorded entry that no function that ran uses.")

# ---- proposer.allocation: pooled
POOLED_ROLE = "The trials are shared: {total} in this task, over at most {questions} questions, at most {trials} a proposal."

# ---- proposer.failures_account: all (read by the Actor)
OTHER_RUNS = "Other runs of the same program that showed a registered sign and have not been repaired, which you now hold as well:"
OTHER_RUN = "- `{run}`: completed {completed}, principle 1 {principle_1}, principle 2 {principle_2}."

# ---- under every option, read by the Actor: the run that opens a revision is of a revision that was not taken (1.0 called it a run of the frozen program)
RUN_OF_NOT_TAKEN = "A new run of the revision you submitted, which was not taken, is on record: `{run}`."

# ---- proposer.revision_account: full (read by the Actor; every field is the Host's: a run, a stage or a start by its neutral name, a number)
HOST_MOVED = ("In run `{run}` the Host moved one thing that stood at rest{by}, once, {when}: nothing your program did moved it. A program is told nothing of such a change "
              "when it comes.")
HOST_TOOK = ("In run `{run}` the Host took what the hand carried out of it, once, {when}, and set it at rest below: your program did not let go of it. A program is told "
             "nothing of such a change when it comes.")
HOST_CHANGED_NOTHING = "The scene of run `{run}` asks the Host for one change during a run. In this run its moment did not come, and the Host changed nothing."
HOST_DID_NOT_MAKE_IT = "The scene of run `{run}` asks the Host for one change during a run. In this run it was not made."  # it tried to, and failed
AFTER_STEP = "after step {step}"
DURING_THE_RUN = "during the run"
NOT_TAKEN = "The version you submitted in stage `{stage}` was not taken: the program in force{made} is the one before it."
MADE_THE_RUN = ", which made run `{run}`,"
RAN_FROM = "The Host ran the version not taken from {n} start(s)."
RAN_FROM_EACH = {"no_sign": "No registered sign from: {starts}.", "sign": "A registered sign from: {starts}.", "lost": "The version before it had shown none from: {starts}.",
                 "not_valid": "No valid run, the repeat included, from: {starts}.", "untested": "No run that counts, because the change the scene asks for is not on record as having come as asked, from: {starts}."}
FILES_ARE_ITS = "Your files in /work/out are still those of the version not taken. A version is taken only when it shows no sign from any start the Host runs it from."

# ---- proposer.change_rule: must_come; proposer.not_as_asked
MUST_COME = ("A change during the episode is made only in a run in which its moment comes. `hand_within_cm` and `hand_travelled_cm` depend on the path of the hand: a program "
             "that moves otherwise, or a later version of it, may never meet them. `lifted` and a slip depend on what becomes of a thing: every program that takes the thing "
             "up while the thing to be shifted stands as it did at the start, or carries it as far as the form says, meets them. A run whose scene asks for a change counts for "
             "the program only when its record shows that the change came as asked. It did not when the "
             "change never came or came only when the task was done, when the thing went on moving with nothing touching it, or when the task, or a part of it, was complete by the change alone. Such a trial leaves its question "
             "open, and such a retest repairs no failure. The scene check of a trial that asks for a change also says whether the program's motion came to the moment in the "
             "runs on record, when the scene stands and there is a run to read it from.")
A_SIGN_ALWAYS_COUNTS = "A sign of a valid run counts against the program also when the change did not come as asked."
NOT_AS_ASKED_IS_VOID = ("A run whose change came and was not as asked (the thing went on moving with nothing touching it, or the task, or a part of it, was complete by the change alone), "
                        "or in which the Host failed to make the change and may have moved something, is not read, "
                        "for the program or against it: its signs make no counterexample, its question stays open, and a retest like it neither repairs a failure nor counts "
                        "against the revision.")
CHANGE_NOT_IN_RETEST = "In its retest from the scene of {trials} the change is not on record as having come as asked: that retest repairs no failure."
NOTHING_SHOWN = ("was not taken: no retest from a scene whose failure is still to be repaired had the change come as asked, so nothing shows a repair, and the program you "
                 "question is unchanged.")
TOO_FEW_TESTED = "was not taken: too few of its retests had the change come as asked, and the program you question is unchanged."
OF_THE_CHANGE = {  # by the words of friday_one.retested.change_of
    "made_and_not_as_asked": "the change came and did not stay as asked: the thing went on moving with nothing touching it, or the task, or a part of it, was complete by the change alone",
    "made_and_not_known_whether_as_asked": "the change came, and the record of the run does not say whether it stayed as asked",
    "made_after_the_task_was_done": "the change came only when the task was done, and the task stayed done: it asked nothing of the program",
    "the_host_failed_to_make_it": "the Host tried to make the change and failed, and the scene stayed as it was",
    "the_host_failed_to_make_it_and_may_have_moved_something": "the Host tried to make the change and failed, and may have moved something in the scene"}
ITS_SIGNS_COUNT = "; the question stays open, and a sign of this run counts"
IT_IS_NOT_READ = "; the run shows nothing of the question and is not read"
MOMENT_MET = "In {met} of the {n} runs on record of the program as it stands, its motion came to the moment `{moment}` names."
MOMENT_NOT_MET = "In none of the {n} runs on record of the program as it stands did its motion come to the moment `{moment}` names: {nearest}."
NEAREST = {"standing_object_shifted_on_approach": ("hand_within_cm", "the hand came no nearer than {cm:g} cm while the thing to be shifted stood"),
           "standing_object_shifted_after_lift": ("lifted", "the thing named was raised no higher than {cm:g} cm while the thing to be shifted stood"),
           "standing_object_shifted_in_motion": ("hand_travelled_cm", "the hand went no farther than {cm:g} cm from where it started while the thing to be shifted stood"),
           "carried_object_set_down": ("slip", "once raised as the form says, the thing was carried no farther than {cm:g} cm")}

# ---- proposer.recovery_rule: after_change
RECOVERY = ("When the change of a trial is on record as having come as asked, with the task still to do, the step under way may end otherwise than predicted and still show no "
            "sign: when no other step does, the program goes on with at least one more, the task is completed and no principle is violated, the run is read as `recovered` and "
            "is no counterexample.")

# ---- proposer.revision_rule: no_loss
TAKEN_WITH_STANDING = ("met the task from a start the program before it failed from and lost none that program had met, and is the program the trials now run (/work/program). It "
                       "still shows a sign in the scene of {trials}.")
FILES_ARE_ITS_NO_LOSS = ("Your files in /work/out are still those of the version not taken. A version is taken when it shows no sign from any start the program in force met and "
                         "none from at least one start that program failed from.")

# ---- proposer.scene_account: full
OUTLINE = ("The Host works with the outline of a thing: the box, with its sides along the robot's two table directions, that holds every part of the thing as seen "
           "from above, a handle included.")
ON = ("`on`: T is lowered onto R until it touches. Over the middle of R when R is one of `surfaces`, or a fixture with one such surface; otherwise over R's centre of "
      "mass. T's own centre of mass goes over that place.")
BESIDE = ("A side is as seen from the robot: `in_front_of` is between R and the robot, `behind` is beyond R. T stands in line with the middle of R's outline. The gap is "
          "measured from where T, coming down from above, would first meet R or anything else on that side.")
DISTANCES = "`near` tries gaps of {near} cm, `apart` of {apart} cm, and takes the first at which the scene stands; `gap_cm` is tried alone."
BETWEEN = "`between`: the middle of T's outline is on the line between the middles of A and B, half way, or at the first of {between} of the way from A to B that stands."
TURN = "A turn is from how the thing stands at the start. Placements are applied in the order given; a second placement of one thing takes the place of the first."
AREA = "The part of the table the task uses is the box around the outlines of every thing and fixture at the starts, widened by {margin} cm on each side."
SHIFT = ("A shift moves T at once, keeping its height and its turn, and only while T stands at rest at the height it had at the start of the episode: a thing that is "
         "held, or was set higher or lower, is not shifted.")
MOMENTS = ("`hand_within_cm`: the straight distance through space from the point between the fingers to the one point the Host's model keeps for R, which is in or at its "
           "body and not on its surface. `lifted`: X was raised {lifted} cm; X is not T. `hand_travelled_cm`: the straight distance from where the hand was at the start.")
SLIP = ("A slip: once T was raised {lifted} cm and is N cm along the table from where it stood, it is set at rest straight below, at the height and turn it had at the "
        "start. The Host does not look at what lies there.")
MOVED_BY_THE_HOST = "The evaluator is told what the Host moved: only the robot's handling is judged by the two principles."
COVERED = "{surface}: covered from above at {starts}. A thing lowered there comes to stand on what covers it, so a placement `on` it is not taken from there."
ALIKE = "At {start}, from the robot's left to its right: {names}."
CAMERA = "The scene camera (`agentview`) stands {side} and looks down at the table."
CAMERA_SIDES = {"beyond": "beyond the table, opposite the robot,", "near": "on the robot's side of the table", "left": "to the robot's left of the table",
                "right": "to the robot's right of the table"}

# ---- proposer.scene_forms
ROLE_NOTHING_ELSE = "in sentences; nothing else of the simulator"
ROLE_AND_THE_CAMERA = "in sentences, and what the scene camera has in its line of sight; nothing else of the simulator"
ASIDE = ("`aside_cm` (optional on a side relation, {low} to {high}): T is moved off the line by that much before it is brought toward R. Beside R to its left or right, a "
         "positive number is away from the robot; in front of R or behind it, a positive number is to the robot's left.")
OVER = ("`over_cm` (optional on `on`): {{\"away\": N, \"left\": N}}, each {low} to {high}: T goes that far from the middle, away from the robot and to its left. The scene "
        "stands only if T stays at rest on R.")
OPENING = ("`{\"place\": P, \"relation\": \"part_moved\", \"share\": N}`: P, one of `parts`, is moved before the episode by that share (0.05 to 1) of the way from how it "
           "stands at the start to the far end of its travel. Parts are moved before any thing is set; each uses one placement.")
SIGHT = ("`{\"place\": T, \"relation\": \"toward_camera\", \"of\": R, \"distance\" or \"gap_cm\"}`: T stands beside R on the side of the scene camera. When a scene "
         "stands, `scene_check` also says, of each thing the trial names, about what share of its side toward the scene camera is in the camera's line of sight.")
AT_LIFT = "A slip may be asked from 0 cm carried: it then comes when T has been raised {lifted} cm."
SEEN = "Of the {thing}, about {share} percent of the side toward the scene camera is in its line of sight; the robot is left out."
NOT_IN_SIGHT = "No line from the scene camera meets the {thing}."
PART_LOOSE = "the {part} does not stay where it is moved to"
