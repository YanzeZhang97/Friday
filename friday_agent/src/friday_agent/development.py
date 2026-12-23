"""The development cycle on the real simulator: inspect, revise, rerun.

One cycle is three steps of the host, each a command of its own so that the
operator can give notice between them:

1. ``prepare``: the workspace of an actor session is written -- the task, the
   documentation of the public tools, the guide to monitors, and each finished
   episode exported for inspection (:mod:`friday_agent.trajectory`). Nothing of
   the host's side goes in: no evaluation, no motion reference, no host path.
   What was handed is listed with its digests in the host's record.
2. ``actor``: one session of the actor on the subscription, through the role
   launcher and the shared ledger (phase ``development``: after the amendment
   of the development clock, the first such session opens the window). When it
   has ended the host takes its own copy of what the actor wrote, and reads
   the session's stream to tell which images reached it.
3. ``episode``: the next episode runs the host's copy of the actor's program
   (and of its monitor, when it handed one over) through
   :func:`friday_agent.libero_episode.run_plan`, as a development reset.

Before the episode the host looks at the program without running any of it
(:func:`program_refusal`): a source that upstream's validation would reject,
or that reads a name nothing gives it, is not run, and what is wrong with it
goes back to the actor instead of an episode being spent on it.

What an actor learns after an episode is the episode's public record, and --
one session later, when its own reading of that record is already with the
host -- one bit: whether the task was completed at the end
(:func:`end_of_episode_summary`; runbook section 5, step 4). Nothing else of
the host's evaluation is released.

Whether an image reached a session is told in two ways that do not depend on
what the session says of itself: the client's stream shows the read returning
an image block (:func:`image_reads`), and every exported image carries a check
code in its pixels that is in no text of the workspace
(:func:`delivery_report`).

Framework 0.12.0 adds three things to the cycle, each of its own command.
A review (``review-prepare``, ``review``): one session of the role
``skill_reviewer`` reads what an actor handed over and the compact evidence
of its runs (:mod:`friday_agent.evidence`), writes findings and validation
requirements and, when it is asked to curate, selects the code that can be
used again (:func:`prepare_review`, :func:`run_review`). A skill package
(``package``): such a selection is checked and kept by the host
(:func:`register_package`; :mod:`friday_agent.skill_package`). And a session
that is given a package (``prepare --package``, with ``--reuse`` for a fresh
actor on a task it has not worked on): what runs for it is the source
assembled from the registered package and its own program
(:func:`program_of_session`), and what became of each function of the
package is written beside it.

Framework 0.14.0: a package can be shared by several tasks
(:mod:`friday_agent.shared_round`). The declaration that runs for a session
whose declaration takes skills from its package is the one with the entries
of the registered package written in (:func:`declaration_of_session`), a
registered package is kept with the digest of those entries, and a part of
a task that would replace a function of a shared package is refused before
an episode (:func:`shared_refusals`).
"""

from __future__ import annotations

import argparse
import ast
import base64
import dataclasses
import hashlib
import hmac
import json
import os
import shutil
import sys
import time
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any


from friday_agent import FRAMEWORK_VERSION
from friday_agent import evidence as evidence_digests
from friday_agent.features import FeatureLimits
from friday_agent import motion_options, replay
from friday_agent import reuse_round, skill_package
from friday_agent.geometry_stats import GEOMETRY_SCHEMA
from friday_agent.isolation.loading import SOURCE_FILE, check_tree, executor_names, undefined_names
from friday_agent.ledger import STAGES, LedgerRefusal, UsageLedger
from friday_agent.libero_episode import (
    DEFAULT_MOTION_URL,
    DEFAULT_PYROKI_URL,
    DEFAULT_SAM3_URL,
    EpisodePlan,
    PlanRefused,
    grasp_url_of,
    plans,
    run_plan,
)
from friday_agent.monitoring import FEATURE_MODULES
from friday_agent import skill_model as skill_models
from friday_agent import skill_round
from friday_agent.isolation.planner import ORDERINGS, Bounds, SearchPolicy
from friday_agent.rehearsal import MAX_FILE_BYTES, Places, _monitor_guide, places
from friday_agent.roles import WORKSPACE, RoleHome, RoleRefused, RoleRequest, run_role_session
from friday_agent.trajectory import export_trajectory

ACTOR_WALL_CLOCK_S = 2400.0
ACTOR_ESTIMATE_TOKENS = 400_000
FIRST_BATCH_EPISODES = 3  # runbook section 4: seed 1, at most three episodes, the collection episode included
CONTINUATION_BATCH_EPISODES = 3  # runbook section 4: one continuation of at most three more episodes, activated once

# What an actor hands over with its code in a session that revises for reliability (the user's instruction
# of 2026-11-14, about 17:30 CST, item 4): its diagnosis, its changes, what it expects and what it would use again.
LEARNING_RECORDS = ("monitor_diagnosis.md", "changes.md", "expected_outcomes.md", "lessons.md")

# A review of a hand-over (framework 0.12.0): one bounded session, estimated like a report.
REVIEW_WALL_CLOCK_S = 1800.0
REVIEW_ESTIMATE_TOKENS = 250_000
ASSEMBLED_DIR = "assembled"  # under a session's host directory: the source that runs for a session with a package
DIGEST_DIR = "evidence/digest"  # in an actor workspace: the compact evidence of its handed episodes

ACTOR_SYSTEM = (
    "You are the actor of Friday, a robot manipulation agent. You work between episodes: you read the "
    "public record of finished episodes and write the code that runs in the next one. You have file "
    "tools only and cannot run code. Everything you may use is in /work; everything you hand over goes "
    "to /work/out."
)
ACTOR_PROMPT = """Read /work/task.md first and follow it. The files it names are in /work.
When /work/out holds what the task asks for, stop.
"""


@dataclasses.dataclass(frozen=True)
class Handover:
    """What one actor session was handed. ``codes`` are the host's: they are in no file of the workspace."""

    workspace: Path
    manifest: dict[str, Any]
    codes: dict[str, str]


# ----------------------------------------------------------------------------------- texts
def task_text(
    *,
    language: str,
    episodes: Sequence[str],
    limits: Mapping[str, Any],
    previous: bool,
    feedback: Sequence[str],
    monitor_required: bool = False,
    requirements: Sequence[str] = (),
    monitor_revision: bool = False,
    reliability_revision: bool = False,
    same_bundle: Sequence[Sequence[str]] = (),
    earlier_episodes: Sequence[str] = (),
    skill_model: bool = False,
    same_start: Sequence[Sequence[str]] = (),
    out_seeded: bool = False,
    skill_model_revision: bool = False,
    limit_changes: Sequence[Sequence[Any]] = (),
    monitor_judgement: bool = False,
    scene_changes: bool = False,
    account_required: bool = False,
) -> str:
    """The task of an actor session. It says what to do and what to hand over, and nothing an operator found.

    ``scene_changes`` and ``account_required`` belong to a revision of a skill
    model (:func:`friday_agent.skill_round.revision_text`): the task says
    truthfully that a scene can change while the robot works, and the
    model's own account at the end of an episode is part of the hand-over.

    ``monitor_judgement`` is the scope of the session after the revision of a
    skill model (the user's follow-up instruction of 2026-11-15, item 5): the
    session examines what its monitor judged in the runs of its bundle and
    revises the monitoring (:func:`friday_agent.skill_round.judgement_text`).

    ``skill_model_revision`` is the scope of the round after the first skill
    model (the user's instruction of 2026-11-15, item 5): the session is
    handed the runs of its own model, diagnoses them and revises the model
    (:func:`friday_agent.skill_round.revision_text`); ``limit_changes`` are
    the limits of an episode that were raised since its last session.

    ``skill_model`` is the scope of the round of 2026-11-14 that follows the
    reliability round (the user's instruction of about 20:55 CST): the
    session hands over a skill model in place of a fixed program
    (:func:`friday_agent.skill_round.task_text`).

    ``requirements`` are requirements of the task that the user gave besides
    the instruction of the benchmark; they are handed word for word.
    ``monitor_required`` makes the monitor a deliverable of the session.
    ``monitor_revision`` is the scope of the round of 2026-11-14: the monitor
    that ran is diagnosed from the record and revised, and the program stays
    as it is except where the monitor or a needed recovery requires a change.
    The task says where the evidence is; it names no thing in the scene, no
    cause and no fix.
    ``reliability_revision`` is the scope of the round after it (the user's
    instruction of 2026-11-14, about 15:20 CST): the monitor declared in some
    runs and not in others; the actor explains why from the records and
    makes it hold on starts it has not seen. ``same_bundle`` names the groups
    of handed episodes that ran one bundle (read from their public records).
    The task then says truthfully that what is handed over will run from
    several starts: until 0.6.0 every task said "from the same start", which
    was not so for the checks of a frozen bundle. The session hands over its
    learning records with its code (:data:`LEARNING_RECORDS`; the user's
    instruction of 2026-11-14, about 17:30 CST, item 4): the diagnosis, the
    changes, what it expects of the next runs and what it would use again,
    with what the records show kept apart from what it supposes.
    ``earlier_episodes`` are episodes of earlier sessions that ``feedback``
    speaks of and that are not handed again.
    """
    if skill_model:
        return skill_round.task_text(
            language=language,
            episodes=episodes,
            limits=limits,
            previous=previous,
            feedback=feedback,
            requirements=requirements,
            same_bundle=same_bundle,
            same_start=same_start,
            earlier_episodes=earlier_episodes,
            out_seeded=out_seeded,
            revision=skill_model_revision,
            limit_changes=limit_changes,
            judgement=monitor_judgement,
            scene_changes=scene_changes,
            account_required=account_required,
        )
    listed = ", ".join(f"`episodes/{name}/`" for name in episodes)
    newest = episodes[-1]
    lines = [
        "# Development task for the actor",
        "",
        "The robot is a Franka arm at a table, with one camera that looks at the scene (`agentview`) and one in",
        f'its hand (`robot0_eye_in_hand`). It is told: "{language}".',
        "",
        (
            # Earlier episodes may have been run that are not handed again: the count is of what is handed.
            f"You are given the records of {len(episodes)} finished episode{'s' if len(episodes) != 1 else ''} of this task. "
            "What you hand over now will be run, unchanged, from several starts of this task,"
            if reliability_revision
            else f"{len(episodes)} episode{'s' if len(episodes) != 1 else ''} of this task "
            f"{'have' if len(episodes) != 1 else 'has'} been run. The next episode runs a program that you write now."
        ),
        *(
            (
                "among them starts that are in none of the records you are given. Where things stand in the scene differs from",
                "start to start. During an episode nothing calls you or any other model: the program and the monitor run alone,",
                "once for each start.",
            )
            if reliability_revision
            else ("During an episode nothing calls you or any other model: the program runs alone, once, from the same start.",)
        ),
        "",
        "## What you are given",
        "",
        "- `api.md`: the Python a program may use and its public tools, with their signatures and descriptions.",
        f"- {listed}: the finished episode{'s, each' if len(episodes) != 1 else ','} exported from its public record. "
        "Read `README.md` there first, then `INDEX.md`. `source/program.py` is the program that ran. The images are "
        "PNG files: your Read tool shows them to you.",
        "- `monitor_guide.md`: how a monitor is written and declared. A monitor is "
        f"{'required' if monitor_required else 'optional'} in this session.",
    ]
    if reliability_revision:
        lines += [
            "- In each episode: `digest.md`, a short table of what its monitor judged, made from the same record. Start",
            "  there. `trace/monitors.jsonl` has every judgement in full, `trace/other-events.jsonl` every feature the host",
            "  computed for the monitor with the value it was given and what its requests did, and `media/overlays/` the",
            "  masks of its segmentation requests over the frame they were made on.",
            "- A record made before framework 0.6.0 carries its feature values in an older form; `monitor_guide.md` says",
            "  how to read it.",
        ]
        for group in same_bundle:
            named = [f"`episodes/{name}/`" for name in group]
            joined = named[0] if len(named) == 1 else ", ".join(named[:-1]) + " and " + named[-1]
            lines.append(f"- {joined} ran the same program and the same monitor, unchanged.")
    if monitor_revision:
        lines += [
            "- In each episode that ran with a monitor: `trace/monitors.jsonl` (every judgement of the monitor),",
            "  `trace/other-events.jsonl` (every feature the host computed for it, with the value the monitor was",
            "  given, and what its requests did), and under `media/overlays/` the masks of its segmentation",
            "  requests over the frame they were made on.",
            "- The description of a candidate's geometry was corrected after those episodes ran. Read \"The geometry",
            "  of a candidate\" and \"Records made before framework 0.6.0\" in `monitor_guide.md` before you read a",
            "  recorded feature value. `trace/features-recomputed.jsonl` gives every recorded feature request once",
            "  more in the corrected form. `api.md` has the matching note at `estimate_geometry`.",
        ]
    if previous:
        lines.append("- `previous/`: what you handed over in your last session (your reading, your changes, your program).")
    if feedback:
        lines.append("- `feedback.md`: what you are told of earlier episodes besides their records.")
        if earlier_episodes:
            named = ", ".join(earlier_episodes)
            lines += [
                f"  It also speaks of {named}: episodes you were given in earlier sessions under these names. Their records",
                "  are not handed again; what you wrote about them is in `previous/`.",
            ]
    lines += [
        "",
        f"The limits of an episode: {limits['step_budget']} control steps, the {limits['settle_steps']} settle steps of the "
        f"reset included; {int(limits['wall_clock_s'] // 60)} minutes of wall clock; one run of the program.",
        "",
    ]
    if requirements:
        one = len(requirements) == 1
        lines += [
            f"## {'A requirement' if one else 'Requirements'} given by the user",
            "",
            f"Besides the instruction, the next episode has to meet {'this requirement' if one else 'these requirements'}, "
            "given by the user:",
            "",
            *(f"> {text}" for text in requirements),
            "",
            f"{'It applies' if one else 'They apply'} to the next episode; an episode you are handed may have been run before "
            f"{'it was' if one else 'they were'} given. Nothing here names a thing "
            "in the scene, a place or a",
            "remedy: what it concerns in this scene, and what to do about it, is for you to find in the records.",
            "",
        ]
    if reliability_revision:
        lines += [
            "## What to do",
            "",
            "1. The monitor of your last session declared the task complete in some of these runs and not in others.",
            "   Explain why, from the records. For each run of that monitor: what it judged at its checks from the",
            "   program's last motion on the task to the end (`digest.md`, then `trace/monitors.jsonl`), which of its",
            "   conditions held and which did not, with the values it computed, and what the frames of those steps show.",
            "   Then say what differs between the runs: in the scene at the start, in what the program did, in what the",
            "   features returned, or in how the monitor reads what it is given. Nothing here says which; give the",
            "   evidence for and against each explanation you consider.",
            "2. Improve the monitor so that its judgement holds on starts it has not seen: when the task is complete it",
            "   should come to say so, and it must not say so when the task is not complete. Which evidence it uses, how it",
            "   reads what it is given, its conditions, how it deals with what it cannot tell, and its schedule are yours to",
            "   decide, each from what the records show. `unknown` is a judgement: where the evidence does not carry",
            "   `supported`, the monitor says `unknown`.",
            "3. The monitor is what this session is about. Keep the program as it ran, unless the records show that a",
            "   change is needed; give the evidence for each change.",
            "4. The program and the monitor still have to work together: a monitor is called only while the program sends",
            "   control steps (`api.md`, `monitor_guide.md`). Checks for an effect on something else in the scene that is",
            "   not wanted stay part of what you hand over. Everything runs as code on the public observations and the",
            "   fixed perception modules: no model is asked during an episode.",
            "5. Write into `/work/out`:",
            "   - `program.py`: the complete program. It is run exactly as you write it; if you change nothing, hand over",
            "     the same program.",
            "   - `monitor.py` and `monitor_spec.json`: required. Both are checked before an episode (the declaration",
            "     against the guide, the source against the Python a monitor may use), and a monitor that is refused does",
            "     not run: compare your declaration field by field with the guide.",
            "   - `monitor_diagnosis.md`: your explanation of item 1, run by run, with the checks (steps), the recorded",
            "     values and the images you relied on (file, check code: four characters at the right end of the strip",
            "     below the image), and what you could not explain.",
            "   - `changes.md`: every change against what you handed over last time (monitor, declaration, program), each",
            "     with the finding it answers and its evidence. If you changed nothing in one of them, say so.",
            "   - `expected_outcomes.md`: what you expect when what you hand over runs: from a start like the ones in the",
            "     records, and from a start that is in none of them. Write each expectation so that the record of that",
            "     run can show it right or wrong: what `digest.md` and `trace/monitors.jsonl` will show, at about which",
            "     steps, with which values or ranges. Say under which conditions of a start you expect the monitor to stay",
            "     `unknown`, and what in a record would show that a change did not work.",
            "   - `lessons.md`: what you learned in this session that you would use again, in another episode of this task",
            "     or in another task. Write each lesson as a rule: the conditions under which it applies, the evidence it",
            "     comes from, and what would refute it. If there is none, say so.",
            "",
            "In every one of these files keep apart what the records show and what you suppose. Mark a statement",
            "**verified** when a record shows it, and name the record (file, step, value, or image with its check code).",
            "Mark it **hypothesis** when the records agree with it and do not show it, and say what observation would",
            "confirm or refute it. You cannot run code in this session: how the code you write now will behave is a",
            "hypothesis until a run shows it.",
            "",
            "You are not told whether an episode counts as a success, except for what `feedback.md` says when it is",
            "there, and nothing else in `/work` says it: do not guess it. Report what the record shows.",
        ]
        if requirements:
            lines.append("You are not told how an episode is judged against what the user requires either.")
        lines.append("")
        return "\n".join(lines)
    lines += [
        "## What to do",
        "",
        f"1. Inspect episode {newest}. Go call by call: what the program asked for, what the robot did (the steps",
        "   file), what the scene looked like before, during and after each motion (the keyframes), what each",
        "   perception request returned (the overlays). Find where the episode stopped getting closer to the",
        "   task, and what the record shows about it. Tie each observation to a call, a step and a time.",
    ]
    step = 2
    if requirements:
        lines += [
            f"{step}. Look in the records for what the robot's motion did to anything else than what the task asks to",
            "   move: when it happened (call, step, time), what changed, and in which images it shows. Give the",
            "   explanations you consider for each such effect, and the evidence for and against each.",
            f"{step + 1}. From that evidence, decide what to change so that the next episode completes the task and meets",
            "   what the user requires. The remedy is yours to choose: a different motion, a controlled relocation,",
            "   another strategy. For the remedy you choose, state the conditions under which it applies and the",
            "   observations in the next record that would refute it. A rule you would use again in another",
            "   episode is written as a rule with its conditions, and it comes from what the records show.",
        ]
        step += 2
    else:
        lines.append(f"{step}. From that evidence, decide what to change in the program so that the next episode gets further.")
        step += 1
    if monitor_revision:
        lines += [
            f"{step}. Diagnose the monitor that ran in the newest episode. `previous/monitor.py` and",
            "   `previous/monitor_spec.json` are its source and its declaration. Go through its judgements",
            "   (`trace/monitors.jsonl`): for every check that was `unknown`, and for every deviation event and",
            "   every request it made, find from the record why. Which candidates did the feature return on that",
            "   check (the value in `trace/other-events.jsonl`, the same request in",
            "   `trace/features-recomputed.jsonl`, the overlay of the request)? Which of them did your code take or",
            "   pass over, and by which line? What does the frame of that step show? For each deviation event,",
            "   say whether the frames show what it reported. What was wrong with it, if anything, is for you to",
            "   find: nothing here says what the monitor should have judged.",
            f"{step + 1}. Revise the monitor from that diagnosis. How it binds a candidate to the thing it means, what it",
            "   passes over, its thresholds, its rules over time and when it judges the task complete are yours to",
            "   change, each from what the records show.",
            f"{step + 2}. Keep the program of the newest episode as it is, except where the monitor or a recovery that is",
            "   needed requires a change; say for each change of the program why it is required.",
        ]
        step += 3
    if monitor_required:
        lines += [
            f"{step}. Write a monitor that judges, during the episode and from the public observations only, whether the",
            "   task is complete. Its evidence, every threshold, its observation window, its confirmation rule and",
            "   its perception schedule are yours to derive from the records you have. `unknown` is a judgement:",
            "   where the evidence does not carry `supported`, the monitor says `unknown`. It is not asked to claim",
            "   that the task is complete; it is asked to be right when it does. Make the program and the monitor",
            "   work together: a monitor is called only while the program sends control steps, so the program has",
            "   to keep sending control steps while the monitor needs to look, keep in view what the monitor looks",
            "   at, and deal with the result of an action that the monitor cancelled or that ended with the",
            "   episode (`api.md`).",
            f"{step + 1}. Turn what you learned into checks that run during the episode: in the program, with its tools, and",
            "   in the monitor (`deviation_events` and `cancel`, see the guide) for an effect on something else in",
            "   the scene that is not wanted. They run as code on the public observations and the fixed perception",
            "   modules: no model is asked during an episode.",
        ]
        step += 2
    lines += [
        f"{step}. Write into `/work/out`" + (", the files that run first:" if monitor_required else ":"),
    ]
    program = [
        "   - `program.py`: the complete program of the next episode. It is run exactly as you write it.",
    ]
    monitor = (
        [
            "   - `monitor.py` and `monitor_spec.json`: required. Both are checked before the episode (the declaration",
            "     against the guide, the source against the Python a monitor may use), and a monitor that is refused",
            "     does not run: compare your declaration field by field with the guide.",
        ]
        if monitor_required
        else [
            "   - optional: `monitor.py` and `monitor_spec.json` (see the guide). Leave them out when you have no",
            "     monitor you can stand behind yet.",
        ]
    )
    analysis = [
        "   - `analysis.md`: your reading of the episode. Include a table of the images you relied on: the",
        "     file, its check code (four characters at the right end of the strip below the image), the step",
        "     and the call it belongs to, what you see in it, and the result of the action you connect it",
        "     with. Say what you could not tell from the record.",
    ]
    changes = [
        "   - `changes.md`: what you changed against the program that ran, the evidence for each change, what",
        "     you expect to see in the record of the next episode if the change works, and what would show",
        "     that it did not.",
    ]
    effects = [
        "   - `effects.md`: for each effect on something else in the scene that you found: the evidence (images",
        "     with their check codes, steps, calls), the explanations you considered, the remedy you chose and",
        "     why, the conditions under which it applies, the observations that would refute it, and the rule",
        "     you would use again, if there is one.",
    ]
    diagnosis = [
        "   - `monitor_diagnosis.md`: for each way in which the monitor that ran did not judge as you meant it to:",
        "     the checks it concerns (steps), the evidence (recorded values, overlays and frames with their check",
        "     codes), the cause in the source or the declaration, what you changed for it, what you expect to see",
        "     in `trace/monitors.jsonl` of the next episode if the change works, and what would show that it did",
        "     not. Say also what you could not explain from the record.",
    ]
    if monitor_required:
        lines += program + monitor + analysis + changes
    else:
        lines += analysis + program + changes + monitor
    if monitor_revision:
        lines += diagnosis
    if requirements:
        lines += effects
    lines += [
        "",
        "You are not told whether an episode counts as a success, except for what `feedback.md` says when it is",
        "there, and nothing else in `/work` says it: do not guess it. Report what the record shows.",
    ]
    if requirements:
        lines += [
            "You are not told how an episode is judged against what the user requires either.",
        ]
    lines.append("")
    return "\n".join(lines)


def monitor_guide(limits: FeatureLimits | None = None, *, max_recoveries: int | None = None) -> str:
    """How a monitor is written and declared on the real simulator: the rehearsal's guide and what 0.4.0 adds."""
    example = {"name": "block", "module": FEATURE_MODULES[0], "camera": "agentview", "prompt": "red block", "max_requests": 40}
    bounds = (
        "The limits are not yet set for this episode."
        if limits is None
        else f"An episode may make {limits.perception_requests_per_episode} perception requests for its monitors in all; "
        f"a monitor that asks for a feature may not judge more often than every "
        f"{limits.min_steps_between_perception_requests} control steps; a request that takes longer than "
        f"{limits.perception_timeout_s:g} s is not evidence."
    )
    if max_recoveries is None:
        recovery = "Whether an episode grants a recovery is a limit of the episode."
    elif max_recoveries == 0:
        recovery = (
            "The episodes of this task have no recovery allowance: a `recover` request is not granted and ends the "
            "episode (`recovery_budget`)."
        )
    else:
        recovery = f"An episode grants {max_recoveries} recover{'y' if max_recoveries == 1 else 'ies'}; one more request ends it."
    return f"""{_monitor_guide()}

# What a request does (framework {FRAMEWORK_VERSION})

A monitor is called only while the program sends control steps: on every `check_schedule.every_n_steps`-th
control step of an action of the program. Between actions, and after the program's last control step, no
monitor is called. A program that wants its monitor to judge a scene at rest has to keep sending control
steps while the monitor looks (the tool `step` sends one).

| `request` | What happens |
| --- | --- |
| `continue` | nothing: the action goes on |
| `cancel` and `observe` | the action in flight is cancelled. Its result has `ok=False` with the error code `cancelled`, and the program goes on with its next statement. `error.details["monitor_request"]` names the request and the monitor and carries what the monitor said in that judgement: `judged_at_step`, `goal_status`, `progress_status` and `deviation_events` (at most the first 8; an event longer than 600 characters is cut). An entry of an event whose key starts with `_`, or reads like the name of something only a simulator knows, is not passed on to a program; its key is then listed under `entries_not_passed_to_a_program`, in the record too (`api.md`, at the tools that send control steps). The monitor's reason reaches the program this way: what a program does with it is the program's |
| `declare_done` | see above: cancel, hold, one more check, then the episode ends as declared done or the declaration is withdrawn |
| `stop_unknown` | the action is cancelled and the episode ends (`stop_unknown`): no further control step is sent |
| `recover` | needs an entry of `recovery_map`. {recovery} |

`deviation_events` is a tuple of plain values (texts, numbers, small mappings) that is written to the record
with the judgement. It is where a monitor says what it saw go wrong, for instance an effect on something
in the scene that was not wanted; it does nothing by itself, the `request` does.

# What a monitor may judge from (framework {FRAMEWORK_VERSION})

`required_inputs` names the inputs the monitor is given on each of its checks. A judgement is made only
when every one of them is there, is fresh (`validity_and_freshness.max_age_s`) and is newer than at the
monitor's last check; otherwise that check is `unknown` and the record says which input was missing.

| Input | What it is |
| --- | --- |
| `robot.joint_positions`, `robot.joint_velocities` | seven numbers each (rad, rad/s) |
| `robot.gripper_position`, `robot.commanded_gripper_position` | 0 closed to 1 open |
| `robot.end_effector_pose` | `position`, `quaternion_wxyz`, `frame` (`robot_base`) |
| `camera.<name>.rgb` | the frame as an array, height x width x 3, 0..255 |
| `camera.<name>.depth_m` | depth in metres, height x width |
| `camera.<name>.intrinsics`, `camera.<name>.pose` | the 3x3 camera matrix; the camera's pose in `robot_base` |
| `feature.<name>` | a feature the host computed for this check (below) |

`<name>` is `agentview` or `robot0_eye_in_hand`. An array can be indexed and sliced (`depth[200:260, 300:340]`),
compared and combined with `+ - * /`, and reduced with `.min() .max() .sum() .mean() .std() .any() .all()`,
`.argmin() .argmax()` and `.clip(a, b)`; `.shape` tells its size. There is no `import numpy`.

## Features the host computes

A monitor has no tool. For what it needs of the scene beyond the frames, its declaration can ask the host
for a feature: an entry of `feature_pipeline` that is a mapping, and `feature.<name>` among
`required_inputs`. For example:

```json
{json.dumps(example)}
```

- `module`: `{FEATURE_MODULES[0]}` is the one module there is. It runs the same text segmentation and the same
  geometry a program gets from `segment_text`, `mask_to_point_cloud` and `estimate_geometry`, on the frame
  of the check. No model is asked.
- The value: `{{"ok": true, "candidates": (...), "geometry_schema": {GEOMETRY_SCHEMA}, "request_index": n, "camera": ...,
  "prompt": ...}}`. The candidates are what the segmentation returned for the text, best score first, at
  most five; which of them is the thing you mean, if any, is the monitor's judgement. No candidate is
  an answer too (`candidates` is empty). What a candidate carries is defined below.
- The feature is computed on every check of the monitor (`check_schedule.every_n_steps`), and on the
  check after a hold. `max_requests` is optional and bounds this feature. {bounds}
  A request that failed, took too long or was beyond a limit makes that check `unknown`.
- Every request is a row of the public record (`trace/events.jsonl` of the exported episode).

## The geometry of a candidate (framework 0.6.0, `geometry_schema` {GEOMETRY_SCHEMA})

A candidate is a mapping. From the segmentation it has `index` (its place in the service's order), `score`,
`box_xyxy` (x_min, y_min, x_max, y_max in pixels of the camera image; x to the right, y down) and
`mask_pixels` (the number of pixels of its mask). The rest comes from the depth under the mask: every
mask pixel with a valid depth is one 3D point. The points are expressed in `frame`, which is `robot_base`,
the frame of `robot.end_effector_pose`: x points from the robot's base toward the table in front of it,
y to the robot's left, z up. Every length is in metres.

| Field | What it is |
| --- | --- |
| `frame` | the frame every vector below is expressed in |
| `point_count` | the number of points |
| `centroid_xyz_m` | the mean of the points (x, y, z) |
| `median_xyz_m` | the median of the points along each axis of the frame, axis by axis |
| `aabb_min_xyz_m`, `aabb_max_xyz_m` | the smallest and the largest x, y and z over all points |
| `aabb_size_xyz_m` | `aabb_max_xyz_m - aabb_min_xyz_m`: the size of the points along the frame's x, y and z; the third number is their vertical extent |
| `p05_xyz_m`, `p95_xyz_m` | the 5th and the 95th percentile of the points along each axis of the frame |
| `p05_p95_size_xyz_m` | `p95_xyz_m - p05_xyz_m`: the size along each axis of the frame that leaves out the lowest and the highest twentieth of the points |
| `obb_center_xyz_m` | the centre of the oriented box: the middle of the box, not the mean of the points |
| `obb_size_m` | the three side lengths of the oriented box along its own axes 0, 1 and 2. **Not** sizes along x, y, z |
| `obb_axes_xyz` | the three axes of the oriented box as unit vectors in the frame: `obb_axes_xyz[i]` is the direction of the side `obb_size_m[i]` |
| `obb_quaternion_wxyz` | the same orientation as a quaternion (w, x, y, z): the rotation whose matrix has the three axes as its columns |
| `obb_error` | `None`, or why there is no oriented box (it needs four points that span a volume); the four `obb_` fields above are then `None` |

The oriented box is the one `estimate_geometry` gives a program. Its axes are the principal axes of the
points, ordered by decreasing spread of the points along them: axis 0 is the direction in which the
points are spread most, wherever that points in the frame. The third component of an axis is the cosine
of its angle to the vertical. The box is the smallest box with these axes that holds every point.

Every point counts in the mean, in both boxes and in the axes of the oriented box. The mask of a
candidate can hold pixels whose depth is not on the thing (at its edge, or of something behind it): a few
such points lengthen both boxes, pull the mean and can turn the axes. The median and the percentiles
move little with a few such points.

A candidate whose mask has no pixel with a valid depth has `point_count` 0, every field of the table
`None`, and `geometry_error` with the reason.

### Records made before framework 0.6.0

`run.json` of an exported episode names the framework version that ran it. A feature value recorded by
framework 0.5.0 or earlier has no `geometry_schema` and carries `center_xyz` and `extents_xyz` in place
of the table above. The guide of that time described them as "metres, in `frame`", which was wrong in
what it suggested. `center_xyz` is what is now called `obb_center_xyz_m`. `extents_xyz` is what is now
called `obb_size_m`: the sides of the oriented box along its own axes, widest spread first, not sizes
along x, y and z; the orientation of the box was not recorded, so those three numbers cannot be turned
into sizes along the frame. For such an episode the export has `trace/features-recomputed.jsonl`: every
recorded feature request once more, in the form of the table above, computed from the mask and the
depth image that the record keeps of that request. Nothing else of the old record is changed.

## The parameters are yours

Every threshold, window, confirmation rule and schedule of a monitor is a parameter of its declaration:
`validity_and_freshness`, `window_and_conditions`, `check_schedule` (how often it judges, how long it holds
before a declaration stands), `progress_window_steps` (the window its `progress_status` speaks about) and
the features it asks for. Choose them from what the records show, give each its source in
`parameter_sources` (also `feature_pipeline.<name>`, and `feature_pipeline.<name>.max_requests` when you
give one), and change them in a later session when the record of an episode gives reason to. Nothing
prescribes their values.
"""


def end_of_episode_summary(name: str, evaluation: Mapping[str, Any]) -> str:
    """The one bit of an episode that an actor is told after its own reading of that episode is with the host."""
    if evaluation.get("complete") is not True or type(evaluation.get("task_success")) is not bool:
        return f"Episode {name}: the episode has no end-of-episode summary."
    return f"Episode {name}: at its end the task was {'completed' if evaluation['task_success'] else 'not completed'}."


# ---------------------------------------------------------------------------------- places
def _session_dir(where: Places, session: str) -> Path:
    if not session or not session.isalnum():
        raise ValueError("a session is named by letters and digits")
    return where.host_only / "dev" / session


def _workspace(where: Places, session: str) -> Path:
    _session_dir(where, session)
    return where.workspaces / f"dev-{session}-actor"


def _private_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        os.chmod(path, 0o600)
        json.dump(value, stream, indent=1, sort_keys=True, default=str)
        stream.write("\n")


def _own_files(source: Path) -> list[Path]:
    """The regular files below ``source`` that are a role's own: no link, nothing outside, nothing too large."""
    found = []
    root = source.resolve()
    for directory, names, files in os.walk(source, followlinks=False):
        names[:] = sorted(name for name in names if not (Path(directory) / name).is_symlink())
        for name in sorted(files):
            path = Path(directory) / name
            if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(root):
                continue
            if path.stat().st_size > MAX_FILE_BYTES:
                continue
            found.append(path)
    return found


def left_out_for_size(source: Path) -> list[dict[str, Any]]:
    """The regular files below ``source`` that are a role's own and were not taken for their size, each with its size.

    Framework 0.21.1: a file over the limit is still not taken, and is no longer left out without a word: the record of
    the session names it, so that the host sees why a hand-over lacks it.
    """
    found = []
    root = source.resolve()
    for directory, names, files in os.walk(source, followlinks=False):
        names[:] = sorted(name for name in names if not (Path(directory) / name).is_symlink())
        for name in sorted(files):
            path = Path(directory) / name
            if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(root):
                continue
            size = path.stat().st_size
            if size > MAX_FILE_BYTES:
                found.append({"path": str(path.relative_to(source)), "bytes": size, "limit_bytes": MAX_FILE_BYTES})
    return found


def _bundle_of(public_dir: Path) -> str | None:
    """The bundle hash a public record names in its manifest row, or None. Only that row is parsed."""
    try:
        with open(Path(public_dir) / "record.jsonl", encoding="utf-8") as stream:
            for line in stream:
                if '"run_manifest"' in line:
                    digest = (json.loads(line).get("manifest") or {}).get("bundle_hash")
                    return digest if isinstance(digest, str) else None
    except OSError:
        return None
    return None


# ------------------------------------------------------------------------------- packages
def _package_dir(where: Places, label: str) -> Path:
    if not isinstance(label, str) or not label or not all(part.isalnum() for part in label.split("-")):
        raise ValueError("a package is labelled by letters, digits and '-'")
    return where.host_only / "dev" / "packages" / label


def _private_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        os.chmod(path, 0o600)
        stream.write(data)


def _handed_tools(where: Places, session: str) -> tuple[str, ...]:
    """The tools a program of ``session`` has, as the host recorded them when it prepared the session; none when it did not."""
    handover = _session_dir(where, session) / "handover.json"
    if not handover.is_file():
        return ()
    return tuple(json.loads(handover.read_text(encoding="utf-8")).get("tool_names") or ())


def register_package(
    where: Places,
    label: str,
    source_dir: Path | str,
    *,
    from_session: str | None = None,
    by: str,
    note: str,
    tool_names: Sequence[str] | None = None,
) -> dict[str, Any]:
    """Check the skill package in ``source_dir`` and keep the host's copy of it under ``label``. Done once per label.

    ``from_session`` is the actor session whose hand-over the package was
    selected from: each function of the package is then told as identical to
    the function of that name in the program of that hand-over, changed, or
    new (:func:`friday_agent.skill_package.check_package`), and the tools
    that session's program had are the tools the package may not call while
    it is loaded. A package with a problem is not registered; a changed or a
    new function is not a problem: it is told, and whoever registers the
    package decides. What is kept is the sources, the README, the entries of
    a declaration when there are any, and the manifest in full, with the
    digest and the functions of every file: what a session is handed and
    what runs is this copy.
    """
    if not all(type(text) is str and text.strip() for text in (by, note)):
        raise ValueError("the registration of a package says who gave it and where it is recorded")
    target = _package_dir(where, label)
    if target.exists():
        raise FileExistsError(f"a package is already registered under {label}: a label names one package")
    source_dir = Path(source_dir)
    program_text = None
    if from_session is not None:
        program = _session_dir(where, from_session) / "actor_out" / "program.py"
        if not program.is_file():
            raise ValueError(f"session {from_session} handed over no program.py: there is nothing the package can be compared with")
        program_text = program.read_text(encoding="utf-8")
        if tool_names is None:
            tool_names = _handed_tools(where, from_session)
    checked = skill_package.check_package(source_dir, program_text, tuple(tool_names or ()))
    problems = list(checked["problems"])
    try:
        shared = sorted(skill_package.shared_entries(source_dir))  # the skills it shares, when it has entries (0.14.0)
    except ValueError as refused:
        shared = []
        problems.append(str(refused))
    if from_session is not None and checked["from_session"] not in (None, from_session):
        problems.append(f"the package says it was selected from session {checked['from_session']}; it is registered as selected from session {from_session}")
    if problems:
        raise ValueError("the package is not registered: " + "; ".join(problems))
    package = dataclasses.replace(skill_package.load_package(source_dir), from_session=from_session if from_session is not None else checked["from_session"])
    target.mkdir(parents=True, mode=0o700)
    for file in package.files:
        _private_bytes(target / file.path, file.text.encode("utf-8"))
    _private_bytes(target / skill_package.README_FILE, (package.readme or "").encode("utf-8"))
    if package.model_entries is not None:
        _private_bytes(target / skill_package.MODEL_ENTRIES_FILE, (source_dir / skill_package.MODEL_ENTRIES_FILE).read_bytes())
    manifest = (json.dumps(package.manifest(), indent=1, sort_keys=True) + "\n").encode("utf-8")
    _private_bytes(target / skill_package.PACKAGE_FILE, manifest)
    told = {
        "entry": "package_registered",
        "label": label,
        "name": package.name,
        "from_session": package.from_session,
        "source": str(source_dir),
        "manifest_sha256": hashlib.sha256(manifest).hexdigest(),
        # The entries of a declaration the package holds are not in its manifest: their digest is kept beside it.
        "model_entries_sha256": skill_package.entries_sha256(target),
        "shared_skills": shared,
        "files": [file.path for file in package.files],
        "check": checked,
        "by": by,
        "note": note,
        "time": time.time(),
        "framework_version": FRAMEWORK_VERSION,
    }
    _private_json(target / "registration.json", told)
    return told


def _handed_package(where: Places, label: str) -> tuple[Path, skill_package.Package, str]:
    """The registered package ``label``: its directory, what it holds and the digest of its manifest. ``ValueError`` without one."""
    directory = _package_dir(where, label)
    manifest = directory / skill_package.PACKAGE_FILE
    if not manifest.is_file():
        raise ValueError(f"no package is registered under {label}")
    # A file that is no longer what the manifest names is refused here: the manifest of a registered package has every digest.
    return directory, skill_package.load_package(directory), hashlib.sha256(manifest.read_bytes()).hexdigest()


def program_of_session(where: Places, session: str) -> Path:
    """The program that runs for what the actor of ``session`` handed over.

    Its ``program.py`` as the host took it; or, for a session that was given
    a skill package, the source assembled from the registered package and
    that program (:func:`friday_agent.skill_package.assemble`). The assembled
    source is written under the session's host directory, never in a
    workspace, with what became of each function of the package beside it
    (:func:`friday_agent.skill_package.reuse_record`). The package has to be
    the one the session was handed, to the byte of its manifest.
    """
    directory = _session_dir(where, session)
    program = directory / "actor_out" / "program.py"
    if not program.is_file():
        raise ValueError("the actor handed over no program.py: there is nothing to run")
    handover = directory / "handover.json"
    named = json.loads(handover.read_text(encoding="utf-8")).get("package") if handover.is_file() else None
    if not named:
        return program
    package_dir, _package, digest = _handed_package(where, named["label"])
    if digest != named["manifest_sha256"]:
        raise ValueError(f"the package registered under {named['label']} is not the one session {session} was handed: nothing is planned")
    text = program.read_text(encoding="utf-8")
    assembled = skill_package.assemble(package_dir, text)
    target = directory / ASSEMBLED_DIR / "program.py"
    if not target.is_file() or target.read_text(encoding="utf-8") != assembled:
        _private_bytes(target, assembled.encode("utf-8"))
    declaration = directory / "actor_out" / skill_models.MODEL_FILE
    try:
        record = skill_package.reuse_record(package_dir, text, declaration.read_text(encoding="utf-8") if declaration.is_file() else None)
    except ValueError as refused:
        record = {"error": str(refused)}  # a program that does not parse: the check before an episode says what is wrong with it
    _private_json(
        directory / ASSEMBLED_DIR / "reuse_record.json",
        {
            "session": session,
            "package_label": named["label"],
            "program_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
            "assembled_sha256": hashlib.sha256(assembled.encode("utf-8")).hexdigest(),
            **record,
        },
    )
    return target


def declaration_of_session(where: Places, session: str) -> Path | None:
    """The declaration that runs for what the actor of ``session`` handed over; None when it handed over none.

    Its ``skill_model.json`` as the host took it; or, for a session that was
    given a skill package and whose declaration takes skills from it
    (``{"shared": "<name>"}``; framework 0.14.0), the declaration with the
    entries of the registered package written in
    (:func:`friday_agent.skill_package.expand_declaration`). That one is
    kept under the session's host directory, beside the assembled source,
    with what was taken. The package has to be the one the session was
    handed: its manifest to the byte, and its entries when the session's
    manifest names their digest. ``ValueError`` when it is not, or when a
    reference cannot be resolved; the text is about the hand-over.
    """
    directory = _session_dir(where, session)
    declaration = directory / "actor_out" / skill_models.MODEL_FILE
    if not declaration.is_file():
        return None
    handover = directory / "handover.json"
    named = json.loads(handover.read_text(encoding="utf-8")).get("package") if handover.is_file() else None
    if not named:
        return declaration
    package_dir, _package, digest = _handed_package(where, named["label"])
    if digest != named["manifest_sha256"]:
        raise ValueError(f"the package registered under {named['label']} is not the one session {session} was handed: nothing is planned")
    text = declaration.read_text(encoding="utf-8")
    expanded, told = skill_package.expand_declaration(text, package_dir)
    if named.get("model_entries_sha256") is not None and told["entries_sha256"] != named["model_entries_sha256"]:
        raise ValueError(f"the entries of the package registered under {named['label']} are not those session {session} was handed: nothing is planned")
    if not told["shared"]:
        return declaration
    target = directory / ASSEMBLED_DIR / skill_models.MODEL_FILE
    if not target.is_file() or target.read_text(encoding="utf-8") != expanded:
        _private_bytes(target, expanded.encode("utf-8"))
    _private_json(
        directory / ASSEMBLED_DIR / "declaration_record.json",
        {
            "session": session,
            "package_label": named["label"],
            "declaration_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
            "expanded_sha256": hashlib.sha256(expanded.encode("utf-8")).hexdigest(),
            **told,
        },
    )
    return target


def shared_refusals(where: Places, session: str) -> list[str]:
    """Why the part of a task cannot run with the shared package it names, as texts about the hand-over; empty when it can (0.14.0).

    For a session directory that holds one task's part of a shared hand-over
    (:func:`friday_agent.shared_round.split_hand_over`): its ``program.py``
    may not define a function under the name of a function of the package,
    and may not bind again, at its top level, a name the package binds at
    its top level (a constant, a table, the state its functions keep). What
    is shared is then the same code reading the same constants in every task
    that runs it; what differs between tasks goes through a binding, a fact
    or a function of the task. A session of another scope is not held to
    this: what it defines again replaces what its package has, as before.
    """
    directory = _session_dir(where, session)
    handover = directory / "handover.json"
    named = json.loads(handover.read_text(encoding="utf-8")).get("package") if handover.is_file() else None
    program = directory / "actor_out" / "program.py"
    if not named or named.get("shared") is not True or not program.is_file():
        return []
    package_dir, _package, _digest = _handed_package(where, named["label"])
    declaration = directory / "actor_out" / skill_models.MODEL_FILE
    text = program.read_text(encoding="utf-8")
    try:
        record = skill_package.reuse_record(package_dir, text, declaration.read_text(encoding="utf-8") if declaration.is_file() else None)
        rebound = skill_package.rebound_names(package_dir, text)
    except ValueError:
        return []  # a program that does not parse: the check of the program says what is wrong with it
    found: list[str] = []
    if record["rewritten"]:
        found.append(
            "program.py: " + ", ".join(f"`{name}`" for name in record["rewritten"]) + ": the shared package defines a function of this name. "
            "The part of a task may not replace a function of the shared package: give the task's function a name of its own, or change "
            "the function in the package for every task (skill_guide.md, section 12)"
        )
    if rebound:
        found.append(
            "program.py: " + ", ".join(f"`{name}`" for name in rebound) + ": the shared package binds this name at its top level. The part "
            "of a task may not bind it again: what differs between tasks goes through a role or a parameter of a binding, a fact, or a "
            "function of the task that the shared code calls (skill_guide.md, section 12)"
        )
    return found


# --------------------------------------------------------------------------------- prepare
EVIDENCE_INDEX = "evidence.md"
EVIDENCE_DIR = "evidence"


def _jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _table_cell(text: Any) -> str:
    return str(text).replace("|", "/").replace("\n", " ")


def evidence_package(workspace: Path, names: Sequence[str]) -> list[str]:
    """Write the compact evidence of the handed episodes and return the files written, relative to ``workspace``.

    ``evidence.md`` has one line for each handed episode: how it ended and
    what its monitors raised and asked for. ``evidence/<name>.md`` has one
    line for each check of a monitor in that episode, with the monitor's own
    evidence lines. Both are made from the exports in ``episodes/`` only,
    which are made from the public records only: they restate rows of
    ``trace/monitors.jsonl``, ``trace/other-events.jsonl``, ``episode.json``
    and ``run.json``, add no judgement of the host and do not say whether a
    task succeeded. They are a way in; the exports hold the detail.
    """
    index = [
        "# The handed episodes at a glance",
        "",
        "Made by the exporter from the public records of the episodes, like each `digest.md`: one line for each",
        "episode, with how it ended and what its monitor raised and asked for. It restates rows of the records. It",
        "is not a judgement of the host, and it does not say whether a task succeeded or whether an event was right.",
        "`evidence/<episode>.md` has every check of that episode in one line each; `episodes/<episode>/` has the",
        "record in full.",
        "",
        "Episodes with the same letter under *bundle* ran the same program, skill model and monitor, unchanged.",
        "",
        "| episode | bundle | control steps | ended by | declaration | checks | checks without input | events: checks, first to last step | `cancel` asked at step | actions cancelled | `declare_done` asked at step |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    written: list[str] = []
    letters: dict[str, str] = {}
    (workspace / EVIDENCE_DIR).mkdir()
    for name in names:
        export = workspace / "episodes" / name
        episode = json.loads((export / "episode.json").read_text(encoding="utf-8"))
        run = json.loads((export / "run.json").read_text(encoding="utf-8"))
        checks = _jsonl(export / "trace" / "monitors.jsonl")
        others = _jsonl(export / "trace" / "other-events.jsonl")
        bundle = (run.get("versions") or {}).get("bundle_hash")
        if isinstance(bundle, str) and bundle:
            letter = letters.setdefault(bundle, chr(ord("A") + len(letters)) if len(letters) < 26 else bundle[:8])
        else:
            letter = "-"  # a record that names no bundle
        events: dict[str, list[int]] = {}
        for row in checks:
            for event in row.get("deviation_events") or ():
                label = event.get("event") if isinstance(event, Mapping) else str(event)
                events.setdefault(str(label), []).append(row["step_index"])
        asked = [row for row in others if row.get("event") == "monitor_request"]
        cancels = [str(row.get("step_index")) for row in asked if row.get("request") == "cancel"]
        declares = [
            f"{row.get('step_index')}" + (f" ({row['outcome']})" if row.get("outcome") else "") for row in asked if row.get("request") == "declare_done"
        ]
        cancelled = [
            f"{', '.join(map(str, event.get('actions') or ()))} at {event.get('step')}"
            for event in episode.get("lifecycle_events") or ()
            if event.get("event") == "cancel_action"
        ]
        without_input = sum(1 for row in checks if not (row.get("validity") or {}).get("valid", True))
        told_events = "; ".join(f"`{label}`: {len(steps)}, {min(steps)} to {max(steps)}" for label, steps in events.items()) or "-"
        index.append(
            f"| `{name}` | {letter} | {episode.get('control_steps')} | {episode.get('termination_reason')} | {episode.get('declaration')} "
            f"| {len(checks)} | {without_input} | {told_events} | {', '.join(cancels) or '-'} | {'; '.join(cancelled) or '-'} | {', '.join(declares) or '-'} |"
        )
        lines = [
            f"# Every check of the monitor in episode {name}",
            "",
            "One line for each check, from `trace/monitors.jsonl` of this episode: the control step, what the monitor",
            "judged of the goal, what it asked for, the deviation events it raised with their own fields, and its own",
            "evidence lines. A check that was not valid says why. Nothing is added to the record.",
            "",
            "| step | monitor | goal status | request | events | evidence |",
            "| --- | --- | --- | --- | --- | --- |",
        ]
        for row in checks:
            validity = row.get("validity") or {}
            evidence = " ; ".join(map(str, row.get("evidence_refs") or ()))
            if not validity.get("valid", True):
                evidence = "not valid: " + ", ".join(map(str, validity.get("reasons") or ())) + (f" ; {evidence}" if evidence else "")
            raised = " ; ".join(json.dumps(event, sort_keys=True) for event in row.get("deviation_events") or ()) or "-"
            lines.append(
                f"| {row.get('step_index')} | {row.get('monitor')} | {row.get('goal_status')} | {row.get('request')} "
                f"| {_table_cell(raised)} | {_table_cell(evidence) or '-'} |"
            )
        lines.append("")
        target = workspace / EVIDENCE_DIR / f"{name}.md"
        target.write_text("\n".join(lines), encoding="utf-8")
        written.append(str(target.relative_to(workspace)))
    index.append("")
    (workspace / EVIDENCE_INDEX).write_text("\n".join(index), encoding="utf-8")
    written.append(EVIDENCE_INDEX)
    return written


def prepare_workspace(
    where: Places,
    *,
    session: str,
    language: str,
    api_text: str,
    episodes: Mapping[str, tuple[Path, str | None]],
    limits: Mapping[str, Any],
    feature_limits: FeatureLimits | None = None,
    previous_out: Path | None = None,
    feedback: Sequence[str] = (),
    check_key: bytes | None = None,
    frame_stride: int = 20,
    tool_names: Sequence[str] = (),
    monitor_required: bool = False,
    requirements: Sequence[str] = (),
    max_recoveries: int | None = None,
    monitor_revision: bool = False,
    recompute_features: bool = False,
    reliability_revision: bool = False,
    earlier_episodes: Sequence[str] = (),
    skill_model: bool = False,
    search_bounds: Bounds | None = None,
    same_start: Sequence[Sequence[str]] = (),
    skill_model_revision: bool = False,
    limit_changes: Sequence[Sequence[Any]] = (),
    monitor_judgement: bool = False,
    package: str | None = None,
    reuse: bool = False,
    digest: bool = False,
    account: bool = False,
    scene_changes: bool = False,
    account_required: bool = False,
) -> Handover:
    """Write the workspace of actor session ``session`` and the host's record of what was handed.

    ``package`` is the label of a registered skill package (framework
    0.12.0; :func:`register_package`): the workspace gets a copy of it under
    ``package/``, and what runs for the session is the source assembled
    from the registered package and its own program
    (:func:`program_of_session`). ``reuse`` is the scope of a fresh actor
    that is given a package for a task it has not worked on (the user's
    instruction of 2026-11-15, about 19:28 CST, item 7): it hands over a
    skill model, is given no last hand-over and no learning records of
    another task, and hands over with its code what it reused, parameterized,
    added and rewrote (:func:`friday_agent.reuse_round.reuse_text`).
    ``digest`` adds the compact evidence of the handed episodes under
    ``evidence/digest/`` (:mod:`friday_agent.evidence`). ``account`` adds to
    the guide of a skill model the section on the model's own account at the
    end of an episode.

    ``monitor_judgement`` is the scope of a session that examines what its
    monitor judged in the runs of its bundle (the user's follow-up
    instruction of 2026-11-15, item 5). Its workspace gets a compact
    evidence package beside the full exports (:func:`evidence_package`).

    ``skill_model`` is the scope of a round that asks for a skill model: the
    workspace gets the guide to the interface with the bounds of the
    campaign (``search_bounds``), and ``out`` starts with the code of the
    last hand-over, for the session to change in place. ``same_start`` names
    groups of handed episodes that started from one start.

    ``episodes`` maps the name an episode has for the actor to its public
    record and the program that ran. ``previous_out`` is the host's copy of
    what the actor handed over in its last session. ``feedback`` are the
    lines the protocol releases (:func:`end_of_episode_summary`).
    ``requirements`` are requirements of the task given by the user; the
    host's record of the hand-over keeps each with its source.
    ``recompute_features`` adds to each exported episode its feature requests
    told again under the present geometry description, computed from the
    public record of that episode only (:mod:`friday_agent.replay`); how the
    recomputation compares with what the record kept is in the host's record.
    ``earlier_episodes`` are the names of episodes of earlier sessions that a
    line of ``feedback`` speaks of and that are not handed again.
    """
    # Refused before anything is written: a scope that cannot be prepared leaves no workspace behind.
    if monitor_judgement and not (skill_model and previous_out is not None and monitor_required):
        raise ValueError(
            "a session that examines its monitor's judgements hands over a skill model with a monitor and is given its last hand-over"
        )
    if monitor_judgement and skill_model_revision:
        raise ValueError("a session has one scope: the revision of its skill model, or the judgements of its monitor")
    if reuse and (
        package is None or not skill_model or previous_out is not None or skill_model_revision or monitor_judgement or monitor_revision or reliability_revision
    ):
        raise ValueError(
            "a session that reuses a skill package is a fresh one: it is given a registered package, hands over a skill model, "
            "and is given no last hand-over and no other scope"
        )
    if reuse and not monitor_required:
        raise ValueError("a session that reuses a skill package is told that a monitor is required: it is prepared with monitor_required")
    account = account or account_required  # a session that has to hand the account over is told of the interface
    if account and not skill_model:
        raise ValueError("the model's own account is part of a skill model: the session has to hand one over")
    if (scene_changes or account_required) and not skill_model_revision:
        raise ValueError("that a scene can change, and a required account, are told in the task of a revision of a skill model")
    handed_package = None if package is None else _handed_package(where, package)  # ValueError: no such package, or not what was registered
    directory, workspace = _session_dir(where, session), _workspace(where, session)
    workspace.mkdir(parents=True)  # FileExistsError: a session is prepared once
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    key = check_key if check_key is not None else os.urandom(16)
    (workspace / "out").mkdir()
    # Which handed episodes ran one bundle: read from the manifest each public record carries.
    bundles: dict[str, list[str]] = {}
    for name, (public_dir, _program) in episodes.items():
        bundle = _bundle_of(public_dir)
        if bundle is not None:
            bundles.setdefault(bundle, []).append(name)
    same_bundle = [names for names in bundles.values() if len(names) > 1]
    if skill_model and search_bounds is None:
        raise ValueError("a session that hands over a skill model is told the bounds of the search")
    if skill_model_revision and not (skill_model and previous_out is not None):
        raise ValueError("a session that revises a skill model is one that hands over a skill model and is given its last hand-over")
    seeded: list[str] = []
    if skill_model and previous_out is not None:
        for name in skill_round.SEEDED_CODE:
            if (previous_out / name).is_file():
                shutil.copyfile(previous_out / name, workspace / "out" / name, follow_symlinks=False)
                seeded.append(name)
    package_told: dict[str, Any] | None = None
    if handed_package is not None:
        # The host's copy of the package, for the session to read. What runs is the registered copy, not this one.
        package_dir, read_package, manifest_digest = handed_package
        names = [file.path for file in read_package.files]
        for name in (*names, skill_package.README_FILE, skill_package.PACKAGE_FILE, skill_package.MODEL_ENTRIES_FILE):
            if (package_dir / name).is_file():
                target = workspace / reuse_round.PACKAGE_DIR / name
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(package_dir / name, target, follow_symlinks=False)
        package_told = {
            "label": package,
            "name": read_package.name,
            "from_session": read_package.from_session,
            "manifest_sha256": manifest_digest,
            "files": names,
        }
    if reuse:
        told_task = reuse_round.reuse_text(
            language=language,
            episodes=tuple(episodes),
            limits=limits,
            package_files=tuple(package_told["files"]),
            requirements=tuple(requirements),
            feedback=feedback,
            digest=digest,
            account=account,
        )
    else:
        told_task = task_text(
            language=language,
            episodes=tuple(episodes),
            limits=limits,
            previous=previous_out is not None,
            feedback=feedback,
            monitor_required=monitor_required,
            requirements=tuple(requirements),
            monitor_revision=monitor_revision,
            reliability_revision=reliability_revision,
            same_bundle=same_bundle,
            earlier_episodes=tuple(earlier_episodes),
            skill_model=skill_model,
            same_start=tuple(tuple(group) for group in same_start),
            out_seeded=bool(seeded),
            skill_model_revision=skill_model_revision,
            limit_changes=tuple(tuple(change) for change in limit_changes),
            monitor_judgement=monitor_judgement,
            scene_changes=scene_changes,
            account_required=account_required,
        )
        if package_told is not None:
            # A later session of an actor that was given a package: its task is the task of its scope, and it is
            # told once more how the package runs with what it hands over.
            told_task = told_task.rstrip("\n") + "\n\n" + reuse_round.package_note(tuple(package_told["files"]))
            # And, since 0.13.1, the part of the monitor's contract that the task of a first session with a
            # package did not state before: the monitor is what declares an episode complete.
            told_task = told_task.rstrip("\n") + "\n\n" + reuse_round.completion_note()
        if digest:
            told_task = told_task.rstrip("\n") + "\n\n" + reuse_round.digest_note()
    (workspace / "task.md").write_text(told_task, encoding="utf-8")
    (workspace / "api.md").write_text(api_text, encoding="utf-8")
    if skill_model:
        (workspace / "skill_guide.md").write_text(skill_round.skill_guide(search_bounds, account=account), encoding="utf-8")
    (workspace / "monitor_guide.md").write_text(monitor_guide(feature_limits, max_recoveries=max_recoveries), encoding="utf-8")
    if feedback:
        (workspace / "feedback.md").write_text(
            "# What you are told of earlier episodes besides their records\n\n" + "".join(f"- {line}\n" for line in feedback),
            encoding="utf-8",
        )
    if previous_out is not None:
        for path in _own_files(previous_out):
            target = workspace / "previous" / path.relative_to(previous_out)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target, follow_symlinks=False)
    codes: dict[str, str] = {}
    exported: dict[str, Any] = {}
    recomputed: dict[str, Any] = {}
    for name, (public_dir, program) in episodes.items():
        # A key of its own for every episode: images of the same name in two episodes get different codes.
        own_key = hmac.new(key, f"episode:{name}".encode(), hashlib.sha256).digest()
        told_again = replay.recompute_features(public_dir) if recompute_features else []
        if told_again:
            recomputed[name] = replay.agreement_with_record(told_again)
        done = export_trajectory(
            public_dir,
            workspace / "episodes" / name,
            program_source=program,
            frame_stride=frame_stride,
            check_key=own_key,
            features_recomputed=replay.for_export(told_again) if told_again else None,
        )
        codes.update({f"episodes/{name}/{path}": code for path, code in done.codes.items()})
        exported[name] = {"public_record": str(public_dir), "linking": done.index["linking"], "keyframes": done.index["keyframes"]}
    evidence = evidence_package(workspace, tuple(episodes)) if monitor_judgement else []
    digests: list[str] = []
    if digest:
        # The compact evidence of the handed episodes, made from their exports, which are made from the public records.
        written = evidence_digests.write_digests(workspace / DIGEST_DIR, {name: workspace / "episodes" / name for name in episodes})
        digests = [f"{DIGEST_DIR}/{name}" for name in written]
    files = [
        {
            "path": str(path.relative_to(workspace)),
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "bytes": path.stat().st_size,
        }
        for path in sorted(workspace.rglob("*"))
        if path.is_file()
    ]
    manifest = {
        "session": session,
        "framework_version": FRAMEWORK_VERSION,
        "workspace": str(workspace),
        "episodes": list(episodes),
        "exported": exported,
        "feedback": list(feedback),
        "previous": previous_out is not None,
        "files": files,
        "images": len(codes),
        "tool_names": list(tool_names),  # the tools a program of this hand-over has, for the check before an episode
        "monitor_required": bool(monitor_required),
        # A requirement of the task that is not the benchmark's: the host evaluates it apart from the task's own criterion.
        "requirements": [{"text": text, "source": "user"} for text in requirements],
        "monitor_revision": bool(monitor_revision),
        "reliability_revision": bool(reliability_revision),
        "same_bundle": same_bundle,
        "earlier_episodes": list(earlier_episodes),
        # The documents the session is asked to hand over with its code (none for a session of another scope).
        "learning_records": list(
            reuse_round.REUSE_RECORDS if reuse else skill_round.LEARNING_RECORDS if skill_model else LEARNING_RECORDS if reliability_revision else ()
        ),
        # A session that was given a skill package (framework 0.12.0): which one, by the digest of its manifest; whether
        # it is a fresh actor that reuses it; the compact evidence it was handed; whether its guide has the section
        # on the model's own account.
        "package": package_told,
        "reuse": bool(reuse),
        "evidence_digest": digests,
        "account_interface": bool(account),
        "account_required": bool(account_required),
        "scene_changes_told": bool(scene_changes),
        # A round that asks for a skill model: what `out` started with, which handed episodes share a start,
        # and the bounds the guide states.
        "skill_model": bool(skill_model),
        # A session that revises the skill model it handed over before, and the limits it is told were raised.
        "skill_model_revision": bool(skill_model_revision),
        "limit_changes": [list(change) for change in limit_changes],
        # A session that examines what its monitor judged, and the compact evidence it is handed beside the exports.
        "monitor_judgement": bool(monitor_judgement),
        "evidence_package": evidence,
        "out_seeded": seeded,
        "same_start": [list(group) for group in same_start],
        "search_bounds": None if search_bounds is None else search_bounds.to_mapping(),
        # Per episode: how the feature requests told again compare with what its record kept (host-only).
        "features_recomputed": recomputed,
    }
    _private_json(directory / "handover.json", manifest)
    _private_json(directory / "check_codes.json", codes)
    _private_json(directory / "check_key.json", {"key_hex": key.hex()})
    return Handover(workspace=workspace, manifest=manifest, codes=codes)


# ---------------------------------------------------------------------------------- actor
def image_reads(stream_path: Path | str) -> list[dict[str, Any]]:
    """The reads of PNG files in a session's stream, and whether each returned an image block.

    A read counts as delivered when the result of the tool call carries a
    block of type ``image``: that is what the model was sent. The path is
    told relative to the workspace.
    """
    asked: dict[str, str] = {}
    reads: dict[str, dict[str, Any]] = {}
    with open(stream_path, encoding="utf-8", errors="replace") as stream:
        for line in stream:
            try:
                event = json.loads(line)
            except ValueError:
                continue
            content = (event.get("message") or {}).get("content") if isinstance(event, dict) else None
            if not isinstance(content, list):
                continue
            for block in content:
                if not isinstance(block, dict):
                    continue
                if block.get("type") == "tool_use" and block.get("name") == "Read":
                    path = str((block.get("input") or {}).get("file_path", ""))
                    if path.lower().endswith(".png"):
                        asked[block.get("id", "")] = path
                        reads[block.get("id", "")] = {
                            "path": path.removeprefix(f"{WORKSPACE}/"),
                            "delivered": False,
                            "media_type": None,
                            "bytes": 0,
                        }
                elif block.get("type") == "tool_result" and block.get("tool_use_id") in asked:
                    inner = block.get("content")
                    for item in inner if isinstance(inner, list) else ():
                        if isinstance(item, dict) and item.get("type") == "image":
                            source = item.get("source") or {}
                            data = source.get("data") or ""
                            try:
                                size = len(base64.b64decode(data, validate=False))
                            except ValueError:
                                size = 0
                            reads[block["tool_use_id"]].update(delivered=True, media_type=source.get("media_type"), bytes=size)
    return list(reads.values())


def delivery_report(reads: Sequence[Mapping[str, Any]], codes: Mapping[str, str], texts: Mapping[str, str]) -> dict[str, Any]:
    """What the stream and the check codes say together about the images of a session.

    ``quoted_and_delivered`` are the images whose code the actor wrote down
    and whose read returned an image: for these the pixels reached the
    session. A code that was quoted for an image that was never read cannot
    have come from that image.
    """
    delivered = {read["path"] for read in reads if read["delivered"]}
    asked = {read["path"] for read in reads}
    written = "\n".join(texts.values())
    quoted = sorted(path for path, code in codes.items() if code in written)
    return {
        "read": len(asked),
        "delivered": len(delivered),
        "not_delivered": sorted(asked - delivered),
        "codes_quoted": len(quoted),
        "quoted_and_delivered": [path for path in quoted if path in delivered],
        "quoted_but_not_read": [path for path in quoted if path not in asked],
    }


def take_output(where: Places, session: str) -> list[dict[str, Any]]:
    """Copy what the actor wrote into ``out`` to the host's record of the session; tell each file with its digest."""
    source = _workspace(where, session) / "out"
    target = _session_dir(where, session) / "actor_out"
    target.mkdir(parents=True, mode=0o700)  # FileExistsError: taken once
    taken = []
    for path in _own_files(source):
        relative = path.relative_to(source)
        (target / relative).parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        data = path.read_bytes()
        descriptor = os.open(target / relative, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "wb") as stream:
            os.chmod(target / relative, 0o600)
            stream.write(data)
        taken.append({"path": str(relative), "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)})
    return sorted(taken, key=lambda entry: entry["path"])


def run_actor(
    where: Places,
    campaign: Mapping[str, Any],
    *,
    session: str,
    ledger: UsageLedger,
    home: RoleHome | None = None,
    wall_clock_s: float = ACTOR_WALL_CLOCK_S,
    estimate_tokens: int = ACTOR_ESTIMATE_TOKENS,
    stop_margin_tokens: int = 0,
    diagnostic: str | None = None,
) -> dict[str, Any]:
    """Run the actor session of ``session`` and take what it wrote. Returns the host's summary (host-only).

    ``stop_margin_tokens`` (framework 0.18.0): the session is stopped as soon as less than this is left of the
    allowance, so that the allowance is not crossed; what is in its ``out`` then is what is taken, as at every end.

    ``diagnostic`` (2026-11-28, the user's decision recorded as PROJECT.md D80): the registered conditional
    diagnostic the session belongs to. Its charge is then drawn from the diagnostic reserve and held to the
    allowance of that diagnostic (:class:`friday_agent.roles.RoleRequest`; the ledger refuses a diagnostic that is
    not registered or whose trigger is not on record). None: formal work, as before, and the record of the session
    holds no such key.
    """
    directory, workspace = _session_dir(where, session), _workspace(where, session)
    home = home if home is not None else RoleHome.discover(config_dir=where.config, host_dir=where.host_only)
    told: dict[str, Any] = {"session": session, "workspace": str(workspace)}
    if diagnostic is not None:
        told["diagnostic"] = diagnostic
    # Framework 0.28.0: a session whose hand-over record names its own prompts (a preparation session of a transfer
    # pilot, :mod:`friday_agent.transfer_round`) is started with those; every other session with the actor's, as before.
    handed_path = directory / "handover.json"
    prompts = (json.loads(handed_path.read_text(encoding="utf-8")).get("session_prompts") if handed_path.is_file() else None) or {}
    try:
        result = run_role_session(
            RoleRequest(
                role="actor",
                phase="development",
                prompt=prompts.get("prompt", ACTOR_PROMPT),
                system_prompt=prompts.get("system", ACTOR_SYSTEM),
                workspace=workspace,
                wall_clock_s=wall_clock_s,
                estimate_tokens=estimate_tokens,
                stop_margin_tokens=stop_margin_tokens,
                diagnostic=diagnostic,
            ),
            campaign=campaign,
            ledger=ledger,
            home=home,
        )
    except (RoleRefused, LedgerRefusal) as refused:
        told.update(status="not_started", reasons=list(refused.reasons))
        _private_json(directory / "session.json", told)
        return told
    told.update(
        status=result.status,
        ledger_session=result.ledger_session,
        model_reported=result.model_reported,
        models_used=list(result.models_used),
        effort_sent=result.effort_sent,
        usage=None if result.usage is None else dict(result.usage),
        reconciled=result.reconciled,
        permission_denials=list(result.permission_denials),
        stream=str(result.stream_path),
        client_transcript=None if result.transcript_path is None else str(result.transcript_path),
        window={"started_at": ledger.development_window_started_at, "ends_at": ledger.development_window_ends_at},
        ledger=ledger.summary(),
    )
    told["handed_over"] = take_output(where, session)
    told["left_out_for_size"] = left_out_for_size(_workspace(where, session) / "out")  # framework 0.21.1: never left out unseen
    # The learning records the session was asked for: which came with the code and which did not. A missing
    # one does not keep the code from running; it is told, so that a report does not pass over it.
    asked = json.loads((directory / "handover.json").read_text(encoding="utf-8")).get("learning_records") or []
    handed = {entry["path"] for entry in told["handed_over"] if entry["bytes"] > 0}
    told["learning_records"] = {"asked": list(asked), "missing": [name for name in asked if name not in handed]}
    named = json.loads((directory / "handover.json").read_text(encoding="utf-8")).get("package")
    if named:
        # The copy of the package in the workspace is for reading: what runs is the registered one. Told, so that
        # a session that edited its copy is not taken to have changed what runs.
        registered, _read_package, _digest = _handed_package(where, named["label"])
        changed = [
            name
            for name in named["files"]
            if not (workspace / reuse_round.PACKAGE_DIR / name).is_file()
            or (workspace / reuse_round.PACKAGE_DIR / name).read_bytes() != (registered / name).read_bytes()
        ]
        told["package_copy_in_workspace"] = {"label": named["label"], "changed_or_removed": changed}
    codes = json.loads((directory / "check_codes.json").read_text(encoding="utf-8"))
    kept = directory / "actor_out"
    texts = {
        entry["path"]: (kept / entry["path"]).read_text(encoding="utf-8", errors="replace")
        for entry in told["handed_over"]
        if entry["path"].endswith((".md", ".txt", ".json"))
    }
    told["images"] = delivery_report(image_reads(result.stream_path), codes, texts)
    _private_json(directory / "session.json", told)
    return told


# ------------------------------------------------------------------------------ the next episode
def program_refusal(source: str, tool_names: Sequence[str]) -> str | None:
    """Why ``source`` cannot run as a program, or None. Nothing of it is executed.

    The checks are the ones the executor makes before it runs a program --
    it parses, the validation walks the tree (upstream's with Friday's,
    :func:`friday_agent.isolation.loading.check_tree`), it compiles -- and the
    one Friday makes for monitors: a name the source reads that neither it
    nor the executor nor the tools give would fail wherever it is reached.
    The text is about the source only, so it can go back to its writer.
    """
    if not isinstance(source, str) or not source.strip():
        return "program rejected: the program is empty"
    try:
        tree = ast.parse(source, mode="exec")
        check_tree(tree)
        compile(tree, SOURCE_FILE, "exec")
    except (SyntaxError, ValueError, RecursionError, MemoryError) as error:
        return f"program rejected: {error}"
    names = executor_names()
    given = (*names["builtins"], *names["constructors"], *(name.split(".")[0] for name in tool_names))
    missing = undefined_names(source, given)
    if missing:
        return (
            f"the program reads names that nothing gives it: {', '.join(missing)}. A program has the names it "
            "defines, `import math`, the built-in names and data classes listed in api.md, and its tools"
        )
    return None


def handed_starts(where: Places, session: str) -> dict[int, list[str]]:
    """The seeds of the starts whose records the actor of ``session`` was handed, each with those records.

    Read from the host's summary of every handed record. These starts are
    development cases for that actor: it has seen what happened from them. A
    start whose record it was not handed is not among them, whatever else is
    on record of it.
    """
    handover = json.loads((_session_dir(where, session) / "handover.json").read_text(encoding="utf-8"))
    found: dict[int, list[str]] = {}
    for entry in (handover.get("exported") or {}).values():
        record = Path(entry["public_record"]).name
        try:
            seed = json.loads((where.host_only / record / "summary.json").read_text(encoding="utf-8"))["plan"]["seed"]
        except (OSError, ValueError, KeyError, TypeError):
            continue
        if type(seed) is int:
            found.setdefault(seed, []).append(record)
    return found


def skill_model_fields(where: Places, session: str, *, ordering: str, bounds: Bounds | None) -> dict[str, Any]:
    """The fields of a plan that name the skill model ``session`` handed over; empty when the session was not asked for one.

    A session that was asked for a skill model and handed over no declaration
    has nothing that can run: its ``program.py`` holds functions and no
    entry. ``ValueError`` then, and when the bounds of the campaign are not given.
    """
    directory = _session_dir(where, session)
    handover = directory / "handover.json"
    asked = handover.is_file() and json.loads(handover.read_text(encoding="utf-8")).get("skill_model") is True
    if not asked:
        return {}
    # Its skill_model.json, or the declaration with the entries of the shared package written in (framework 0.14.0).
    declaration = declaration_of_session(where, session)
    if declaration is None:
        raise ValueError(f"the session had to hand over a skill model and handed over no {skill_models.MODEL_FILE}: no episode is planned")
    if bounds is None:
        raise ValueError("an episode of a skill model is planned with the bounds of the campaign")
    if ordering not in ORDERINGS:
        raise ValueError(f"the ordering of a search is one of: {', '.join(ORDERINGS)}")
    return {
        "skill_model": declaration,
        "skill_model_sha256": hashlib.sha256(declaration.read_bytes()).hexdigest(),
        "search_ordering": ordering,
        "search_bounds": bounds,
    }


def hand_over_refusals(plan: EpisodePlan, tool_names: Sequence[str]) -> list[str]:
    """Why what ``plan`` names cannot run, told without running any of it: the program, or the skill model with it."""
    source = plan.program.read_text(encoding="utf-8")
    if plan.planned:
        found = skill_models.check(plan.skill_model.read_text(encoding="utf-8"), source, tool_names)
    else:
        rejected = program_refusal(source, tool_names)
        found = [] if rejected is None else [rejected]
    if skill_package.is_assembled(source):
        # A source assembled from a package and the session's program: its writer saw the two, not the one.
        found = [skill_package.relocate(text, source) for text in found]
    return found


def account_refusals(session_directory: Path, plan: EpisodePlan) -> list[str]:
    """Why a hand-over cannot run when its session was told that the model's own account is part of it (0.12.0).

    The session's manifest says whether it was told so (``account_required``).
    A declaration that names no ``conclude`` is then refused before an
    episode, like any other part of a hand-over that is missing.
    """
    manifest = session_directory / "handover.json"
    if not plan.planned or not manifest.is_file():
        return []
    if not json.loads(manifest.read_text(encoding="utf-8")).get("account_required"):
        return []
    declared, _problem = skill_models.parse(plan.skill_model.read_text(encoding="utf-8"))
    if isinstance(declared, Mapping) and declared.get("conclude"):
        return []
    return [
        f"{skill_models.MODEL_FILE}: the declaration names no `conclude`; in this session the model's own account at the "
        "end of an episode is part of what is handed over (skill_guide.md, section 11)"
    ]


def revision_plan(
    where: Places,
    *,
    session: str,
    name: str,
    seed_plan: EpisodePlan,
    seed: int | None = None,
    case: tuple[str, str] | None = None,
    ordering: str = "guided",
    bounds: Bounds | None = None,
) -> EpisodePlan:
    """The plan of the episode that runs what the actor of ``session`` handed over.

    The program -- and the monitor, when both its source and its declaration
    were handed over -- are the host's copies, named by their digests: what
    the actor's workspace holds afterwards is not what runs.

    The episode starts where the seed plan starts, or, with ``seed``, from
    another start whose record that actor was handed (:func:`handed_starts`):
    a development episode never runs from a start the actor has not seen a
    record of, so a start that is kept for validation cannot become one.

    With ``case`` (the label of a round and the name of a case) it starts
    from a start that was registered as a development case of that round
    before any of its episodes (:func:`friday_agent.skill_round.register_cases`):
    a situation of the scene the actor has no record of, set up by the host.
    A case that is registered for validation is refused here.

    When the session handed over a skill model, the plan names its
    declaration, the ordering of the search and the bounds of the campaign.

    When the session was given a skill package, the program of the plan is
    the source assembled from the registered package and the session's own
    ``program.py`` (:func:`program_of_session`): the digest of what runs
    names both.
    """
    start: dict[str, Any] = {}
    origin = ""
    if case is not None:
        if seed is not None:
            raise ValueError("a development episode starts from a registered case or from a seed, not both")
        registered = skill_round.case_start(where.host_only, case[0], case[1], groups=("development",))
        start = registered["start"]
        origin = f", from the development case {case[1]} of {case[0]} (situation {registered['situation']})"
    elif seed is not None and seed != seed_plan.seed:
        handed = handed_starts(where, session)
        if type(seed) is not int or seed not in handed:
            raise ValueError(
                f"seed {seed} is not a start whose record the actor of session {session} was handed: "
                "a development episode runs from the seed plan's start or from such a start"
            )
        start = {"seed": seed}
        origin = f", from the start of seed {seed} (handed to that session as {', '.join(handed[seed])})"
    kept = _session_dir(where, session) / "actor_out"
    # Its program.py, or the source assembled from the package it was given and that program (framework 0.12.0).
    program = program_of_session(where, session)
    if program.parent.name == ASSEMBLED_DIR:
        origin += ", assembled with the skill package it was handed"

    def digest(path: Path) -> str:
        return hashlib.sha256(path.read_bytes()).hexdigest()

    monitor: dict[str, Any] = {}
    source, declaration = kept / "monitor.py", kept / "monitor_spec.json"
    handover = _session_dir(where, session) / "handover.json"
    required = handover.is_file() and json.loads(handover.read_text(encoding="utf-8")).get("monitor_required") is True
    missing = [path.name for path in (source, declaration) if not path.is_file()]
    if required and missing:
        raise ValueError(f"the session had to hand over a monitor and handed over no {' and no '.join(missing)}: no episode is planned")
    if source.is_file() and declaration.is_file():
        monitor = {
            "monitor_source": source,
            "monitor_source_sha256": digest(source),
            "monitor_spec": declaration,
            "monitor_spec_sha256": digest(declaration),
        }
    return dataclasses.replace(
        seed_plan,
        name=name,
        purpose="development_revision",
        program=program,
        program_sha256=digest(program),
        note=f"what the actor of development session {session} handed over" + origin,
        **monitor,
        **start,
        **skill_model_fields(where, session, ordering=ordering, bounds=bounds),
    )


# ------------------------------------------------------------------------- the two batches
def _continuation(where: Places) -> Path:
    return where.host_only / "dev" / "continuation.json"


def activate_continuation(where: Places, *, by: str, note: str, evidence: str, change: str, expected: str) -> dict[str, Any]:
    """Record that the one continuation batch is activated (runbook, section 4). It is activated once.

    The runbook asks for what triggered it, what is to be changed and what is
    expected to be seen. The record is the host's.
    """
    for name, value in (("by", by), ("note", note), ("evidence", evidence), ("change", change), ("expected", expected)):
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"the activation of the continuation batch needs {name}")
    told = {
        "entry": "continuation_batch_activated",
        "by": by,
        "note": note,
        "trigger_evidence": evidence,
        "object_of_change": change,
        "expected_observation": expected,
        "episodes": CONTINUATION_BATCH_EPISODES,
        "time": time.time(),
        "framework_version": FRAMEWORK_VERSION,
    }
    path = _continuation(where)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)  # FileExistsError: there is no third batch
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        json.dump(told, stream, indent=1, sort_keys=True)
        stream.write("\n")
    return told


def episodes_allowed(where: Places) -> int:
    """How many development episodes the batches on record allow in all, the collection episode included."""
    return FIRST_BATCH_EPISODES + (CONTINUATION_BATCH_EPISODES if _continuation(where).is_file() else 0)


# ------------------------------------------------------------------ freezing and the checks
def _frozen(where: Places, label: str | None = None) -> Path:
    """The record of a frozen bundle: ``frozen.json`` for the first, ``frozen-<label>.json`` for a later one."""
    if label is None:
        return where.host_only / "dev" / "frozen.json"
    if not isinstance(label, str) or not label or not all(part.isalnum() for part in label.split("-")):
        raise ValueError("a frozen bundle is labelled by letters, digits and '-'")
    return where.host_only / "dev" / f"frozen-{label}.json"


def freeze_bundle(
    where: Places,
    *,
    session: str,
    episode: str | None,
    by: str,
    note: str,
    label: str | None = None,
    bundle_hash_of: Any = None,
    plan: EpisodePlan | None = None,
) -> dict[str, Any]:
    """Freeze what ``session`` handed over, as it ran in the development episode ``episode``. Done once per label.

    Without an episode (framework 0.28.0; the user's instruction of
    2026-11-25: "freeze each submission before its first target-task
    rollout") the hand-over is frozen from ``plan``, the plan of what the
    session handed over (:func:`revision_plan`), before it has run once: the
    bundle hash is the one that plan would run under, told without building
    or resetting anything, and the record says that nothing had run.

    A skill model is frozen with its declaration, and with the bundle hash it
    has under each ordering of the search: the same hand-over under the
    neutral ordering is the paired check, and its bundle differs from the
    frozen one in the one line that names the ordering. ``bundle_hash_of``
    names the bundle of a plan without running it (:func:`bundle_hash_of_plan`).

    The record names the bundle hash of that episode and the digests of the
    program and the monitor. A check on another seed runs the host's copy and
    is refused when it is not this bundle. Nothing is frozen from an episode
    that was not valid or that ran something else. A later round freezes its
    bundle under a ``label`` of its own: the record of an earlier bundle is
    never replaced.
    """
    record = _frozen(where, label)
    hasher = bundle_hash_of if bundle_hash_of is not None else bundle_hash_of_plan
    if episode is None:
        if plan is None:
            raise ValueError("a hand-over that has not run is frozen from the plan of what was handed over: none is given")
        if plan.planned and plan.search_ordering != "guided":
            raise ValueError(f"the plan names the ordering {plan.search_ordering}: a skill model is frozen under the guided one")
        summary = {"plan": plan.describe(), "bundle_hash": hasher(plan)}
    else:
        summary_path = where.host_only / episode / "summary.json"
        if not summary_path.is_file():
            raise ValueError(f"{episode} has no summary: there is no development episode to freeze from")
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
        if summary.get("valid") is not True or not isinstance(summary.get("bundle_hash"), str):
            raise ValueError(f"{episode} is not a valid episode: nothing is frozen from it")
    kept = _session_dir(where, session) / "actor_out"
    digests = {}
    for field, name in (
        ("program_sha256", "program.py"),
        ("monitor_source_sha256", "monitor.py"),
        ("monitor_spec_sha256", "monitor_spec.json"),
        ("skill_model_sha256", skill_models.MODEL_FILE),
    ):
        path = kept / name
        if name == "program.py" and path.is_file():
            path = program_of_session(where, session)  # with a package: the assembled source, which is what ran
        elif name == skill_models.MODEL_FILE and path.is_file():
            path = declaration_of_session(where, session)  # with shared skills: the declaration with their entries, which is what ran
        digests[field] = hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None
    handover_path = _session_dir(where, session) / "handover.json"
    package_named = json.loads(handover_path.read_text(encoding="utf-8")).get("package") if handover_path.is_file() else None
    ran = summary.get("plan") or {}
    if any(ran.get(field) != digest for field, digest in digests.items()):
        raise ValueError(
            "the plan is not of what the session handed over: nothing is frozen from it"
            if episode is None
            else f"{episode} did not run what the session handed over: nothing is frozen from it"
        )
    orderings: dict[str, str] = {}
    if digests["skill_model_sha256"] is not None:
        if ran.get("search_ordering") != "guided":
            raise ValueError(f"{episode} ran under the ordering {ran.get('search_ordering')}: a skill model is frozen from a guided episode")
        orderings["guided"] = summary["bundle_hash"]
        other = dataclasses.replace(plan if episode is None else _plan_of_summary(ran), search_ordering="neutral")
        orderings["neutral"] = hasher(other)
    frozen = {
        "entry": "bundle_frozen",
        "session": session,
        "episode": episode,
        "bundle_hash": summary["bundle_hash"],
        **({"frozen_before_any_run": True} if episode is None else {}),
        **digests,
        **({"bundle_hash_by_ordering": orderings, "search_bounds": ran.get("search_bounds")} if orderings else {}),
        # The policy of the search and the planner the frozen episode ran with (framework 0.19.0): a check runs with the same.
        **({"search_policy": ran.get("search_policy")} if ran.get("search_policy") is not None else {}),
        **({"motion_backend": ran.get("motion_backend")} if ran.get("motion_backend") is not None else {}),
        # How the motions of the frozen episode were sent, when not by the default (framework 0.36.0): a check names the same.
        **({"motion_execution": ran.get("motion_execution")} if ran.get("motion_execution") is not None else {}),
        **({"motion_checks": ran["motion_checks"]} if ran.get("motion_checks") else {}),  # the options of the motion tools away from their default
        # The skill package the frozen program was assembled with, by its label and the digest of its manifest.
        # With a shared package also the digest of its entries of the declaration (framework 0.14.0): two bundles that
        # name the same two digests run the same shared implementation and the same shared model.
        **(
            {"package": {key: package_named[key] for key in ("label", "name", "manifest_sha256", "model_entries_sha256", "shared") if key in package_named}}
            if package_named
            else {}
        ),
        "by": by,
        "note": note,
        "time": time.time(),
        "framework_version": FRAMEWORK_VERSION,
        **({} if label is None else {"label": label}),
    }
    record.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    descriptor = os.open(record, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)  # FileExistsError: frozen once
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        json.dump(frozen, stream, indent=1, sort_keys=True)
        stream.write("\n")
    return frozen


def _plan_of_summary(told: Mapping[str, Any]) -> EpisodePlan:
    """The plan a summary describes, as a plan again (its paths, its bounds, the policy of its search)."""
    fields = {field.name: told.get(field.name) for field in dataclasses.fields(EpisodePlan) if field.name in told}
    for name in ("program", "monitor_spec", "monitor_source", "skill_model", "scene_variant", "perturbation", "interface_fault", "constructed_definition"):
        if fields.get(name) is not None:
            fields[name] = Path(fields[name])
    if fields.get("search_bounds") is not None:
        fields["search_bounds"] = Bounds.from_mapping(fields["search_bounds"])
    if fields.get("search_policy") is not None:
        fields["search_policy"] = SearchPolicy.from_mapping(fields["search_policy"])
        if fields["search_policy"].version == 1:
            fields["search_policy"] = None
    return EpisodePlan(**fields)


def execution_fields(campaign: Mapping[str, Any], *, policy: int | None = None, backend: str | None = None, execution: str | None = None) -> dict[str, Any]:
    """The two entries of a plan that are the campaign's for every episode from round 14 on (framework 0.19.0).

    ``execution`` (framework 0.36.0): how the motions of the episode are sent when a registered round names another
    way than the default (``upstream_loops``: the executor and the tools of framework 0.33.1); the plan's
    ``motion_execution`` is then told with the two, and is left out of what is returned otherwise.

    ``search_policy``: the policy of the search of a skill model, versioned by itself. ``motion_backend``: the
    planner that checks collisions the episode is built with. A development episode and a check of a frozen bundle
    are planned with the same two, so that what is compared runs under the same backend and the same policy. A
    registered control can name the first policy (``policy=1``) or no planner (``backend="none"``).
    """
    search = campaign["skill_search"]
    told = SearchPolicy.from_mapping(search.get("policy"))
    if policy is not None:
        if policy == 1:
            told = SearchPolicy()
        elif policy != told.version:
            raise ValueError(f"the campaign names search policy {told.version}: a command line can name that one or the first")
    named = (search.get("motion") or {}).get("backend")
    if backend is not None:
        if backend == "none":
            named = None
        elif backend != named:
            raise ValueError(f"the campaign names the planner {named}: a command line can name that one or `none`")
    fields: dict[str, Any] = {"search_policy": None if told.version == 1 else told, "motion_backend": named}
    if execution is not None:
        from friday_agent.libero_episode import MOTION_EXECUTIONS

        if execution not in MOTION_EXECUTIONS:
            raise ValueError(f"the motions of an episode are sent by the default or by one of {MOTION_EXECUTIONS}")
        fields["motion_execution"] = execution
    return fields


def bundle_hash_of_plan(plan: EpisodePlan) -> str:
    """The bundle hash ``plan`` would run under, told without building or resetting anything."""
    from friday_agent.libero_episode import real_adapter, spec_from_json
    from friday_agent.monitor_source import declare_monitor
    from friday_agent.rehearsal import _NoSink
    from friday_agent.run import episode_manifest

    monitors: tuple = ()
    if plan.monitored:
        monitors = ((spec_from_json(plan.monitor_spec.read_text(encoding="utf-8")), declare_monitor(plan.monitor_source.read_text(encoding="utf-8"))),)
    adapter, _ = real_adapter(plan, sink=_NoSink(), recorder=None, **({"monitors": monitors} if monitors else {}))
    source = plan.program.read_text(encoding="utf-8")
    if plan.planned:
        source = skill_models.compose(
            source, plan.skill_model.read_text(encoding="utf-8"), ordering=plan.search_ordering, bounds=plan.search_bounds, policy=plan.search_policy
        )
    return episode_manifest(adapter=adapter, program_source=source)["bundle_hash"]


def check_plan(
    where: Places,
    *,
    seed: int | None,
    name: str,
    seed_plan: EpisodePlan,
    label: str | None = None,
    case: tuple[str, str] | None = None,
    ordering: str = "guided",
    bounds: Bounds | None = None,
) -> EpisodePlan:
    """The plan of a check of the frozen bundle on ``seed``: the same task and layout, another seed.

    With ``case`` the start is a validation case or a spare of a round's
    registered cases (a development case is refused), which may be a
    registered variation of the scene. With the ordering ``neutral`` the
    check is the paired one: the same frozen hand-over, bounds and start, the
    search without the estimates; its bundle is the one the frozen record
    names for that ordering.

    It is not a development episode: it is not counted in a batch or a
    round, and what it enters in the ledger is the start of the stage of the
    frozen checks. The host's copy has to be what was frozen. ``label`` names
    the bundle of a later round.
    """
    path = _frozen(where, label)
    if not path.is_file():
        raise ValueError("no bundle is frozen under this label: a check runs a frozen bundle")
    frozen = json.loads(path.read_text(encoding="utf-8"))
    plan = revision_plan(where, session=frozen["session"], name=name, seed_plan=seed_plan, ordering=ordering, bounds=bounds)
    found = (plan.program_sha256, plan.monitor_source_sha256, plan.monitor_spec_sha256, plan.skill_model_sha256)
    if found != (frozen["program_sha256"], frozen["monitor_source_sha256"], frozen["monitor_spec_sha256"], frozen.get("skill_model_sha256")):
        raise ValueError("the host's copy of the hand-over is not the frozen bundle: no check is planned")
    if frozen.get("motion_execution") != plan.motion_execution:
        # Framework 0.36.0: a bundle runs in a check under the executor and the tools it was frozen with.
        raise ValueError(f"the bundle was frozen with motion_execution {frozen.get('motion_execution')} and the check names {plan.motion_execution}: no check is planned")
    differs = motion_options.differences(frozen.get("motion_checks"), plan.motion_checks)
    if differs is not None:
        raise ValueError(f"the bundle was frozen with {differs}: no check is planned")
    expected = frozen["bundle_hash"]
    if plan.planned:
        expected = (frozen.get("bundle_hash_by_ordering") or {}).get(ordering)
        if expected is None:
            raise ValueError(f"the frozen record names no bundle for the ordering {ordering}: no check is planned")
    elif ordering != "guided":
        raise ValueError("the frozen bundle is a program, not a skill model: it has no ordering of a search")
    start: dict[str, Any]
    if case is not None:
        if seed is not None:
            raise ValueError("a check starts from a registered case or from a seed, not both")
        registered = skill_round.case_start(where.host_only, case[0], case[1], groups=("validation", "spare"))
        start = registered["start"]
        told = f"{registered['group']} case {case[1]} of {case[0]} (situation {registered['situation']})"
    elif type(seed) is int:
        start = {"seed": seed}
        told = f"seed {seed}"
    else:
        raise ValueError("a check names its start: a seed, or a registered case")
    return dataclasses.replace(
        plan,
        purpose="frozen_check",
        expected_bundle_hash=expected,
        note=f"check of the bundle frozen from {frozen['episode'] or 'its hand-over, before any run'} (session {frozen['session']}"
        + ("" if label is None else f", {label}")
        + f"), {told}"
        + (f", ordering {ordering}" if plan.planned else ""),
        **start,
    )


# ------------------------------------------------------------------------------ the final report
REPORT_WALL_CLOCK_S = 1800.0
REPORT_ESTIMATE_TOKENS = 250_000
REPORT_SYSTEM = (
    "You write the final report of a development round of Friday, a robot manipulation agent. You have file "
    "tools only and cannot run code. You report what the public records in /work show and nothing that they "
    "do not show. Everything you may use is in /work; what you hand over goes to /work/out."
)
REPORT_PROMPT = """Read /work/task.md first and follow it. The files it names are in /work.
When /work/out/report.md is written, stop.
"""


def report_text(*, language: str, episodes: Sequence[str], sessions: Sequence[str], feedback: bool, replays: bool) -> str:
    """The task of the final-report session of a round. It asks for a summary of public records; it gives no result."""
    listed = ", ".join(f"`episodes/{name}/`" for name in episodes) or "(none)"
    handed = ", ".join(f"`handed_over/{name}/`" for name in sessions) or "(none)"
    lines = [
        "# Final report of this development round",
        "",
        f'A robot arm was told: "{language}". Between episodes an actor read the public record of the finished',
        "episodes and wrote the program and the monitor of the next one; during an episode no model was asked.",
        "This round was about the monitor: the one that ran before was diagnosed and revised, and the program was",
        "to stay as it was except where the monitor or a needed recovery required a change.",
        "",
        "## What you are given",
        "",
        f"- {listed}: the episodes, each exported from its public record. Start with `digest.md` of each: how the",
        "  episode ended and, in a short table, what its monitor judged. `README.md` there says what the other files",
        "  are. `trace/monitors.jsonl` (every judgement in full), `source/program-result.json` and the images are long:",
        "  open them only where you need a single check, a step or a frame.",
        f"- {handed}: what the actor handed over in each of its sessions of this round (its program, its monitor",
        "  and declaration, its reading of the record, its diagnosis of the monitor, its changes).",
        "- `monitor_guide.md`: how a monitor is written and declared, and what the fields of a feature are.",
    ]
    if replays:
        lines += [
            "- `replays/`: a monitor judged again, on the host's CPU, on the public record of a finished episode.",
            "  This is open loop: the trajectory is the recorded one, so what the monitor asked for there changed",
            "  nothing, and no hold or confirming check followed a declaration. It shows what a monitor would have",
            "  judged on that record, not what a run with it does.",
        ]
    if feedback:
        lines.append("- `feedback.md`: what the actor was told of episodes besides their records.")
    lines += [
        "",
        "## What to write",
        "",
        "Write `/work/out/report.md`, at most 150 lines, in plain sentences, with these parts:",
        "",
        "1. For each episode, in order: what the program did; what the monitor judged, check by check in groups",
        "   (how many checks, how many of each goal status, why a check was `unknown`); every deviation event",
        "   and every request it made, with the step, and whether the frames show what the event reported; how",
        "   the episode ended and what was declared.",
        "2. What the actor found wrong with the monitor that ran before, on what evidence, and what it changed.",
        "   Say for each change whether the next record shows what the actor said it expected.",
        "3. What changed in the program, and the reason the actor gave for each change.",
        "4. What the records do not show, and what remains untried.",
        "",
        "Tie every statement to a file: an episode and a step, a line of `trace/monitors.jsonl`, an image with its",
        "check code, or a file of a hand-over. You are not told whether an episode counts as a success, except for",
        "what `feedback.md` says when it is there, and you are not told how an episode is judged against what the",
        "user requires of other things in the scene: do not guess either. Do not propose new changes: this report",
        "sums up; it revises nothing.",
        "",
    ]
    return "\n".join(lines)


def prepare_report(
    where: Places,
    *,
    label: str,
    language: str,
    episodes: Mapping[str, tuple[Path, str | None]],
    sessions: Sequence[str],
    feedback: Sequence[str] = (),
    replays: Mapping[str, Mapping[str, Any]] | None = None,
    feature_limits: FeatureLimits | None = None,
    check_key: bytes | None = None,
    frame_stride: int = 40,
    max_recoveries: int | None = None,
) -> Handover:
    """Write the workspace of the final-report session of the round ``label`` and the host's record of it.

    It holds public exports, the hosts' copies of what actor sessions handed
    over, the feedback that was released to the actor, and replays made from
    public records. Nothing of the host's evaluation goes in.
    """
    _frozen(where, label)  # the same form of label: letters, digits and '-'
    directory = where.host_only / "dev" / f"report-{label}"
    workspace = where.workspaces / f"report-{label}"
    workspace.mkdir(parents=True)  # FileExistsError: a report is prepared once
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    key = check_key if check_key is not None else os.urandom(16)
    (workspace / "out").mkdir()
    (workspace / "episodes").mkdir()
    (workspace / "handed_over").mkdir()
    (workspace / "replays").mkdir()
    (workspace / "task.md").write_text(
        report_text(language=language, episodes=tuple(episodes), sessions=tuple(sessions), feedback=bool(feedback), replays=bool(replays)),
        encoding="utf-8",
    )
    (workspace / "monitor_guide.md").write_text(monitor_guide(feature_limits, max_recoveries=max_recoveries), encoding="utf-8")
    (workspace / "feedback.md").write_text(
        "# What the actor was told of episodes besides their records\n\n" + "".join(f"- {line}\n" for line in feedback),
        encoding="utf-8",
    )
    codes: dict[str, str] = {}
    for name, (public_dir, program) in episodes.items():
        own_key = hmac.new(key, f"episode:{name}".encode(), hashlib.sha256).digest()
        told_again = replay.recompute_features(public_dir)
        done = export_trajectory(
            public_dir,
            workspace / "episodes" / name,
            program_source=program,
            frame_stride=frame_stride,
            check_key=own_key,
            features_recomputed=replay.for_export(told_again) if told_again else None,
        )
        codes.update({f"episodes/{name}/{path}": code for path, code in done.codes.items()})
    for session in sessions:
        kept = _session_dir(where, session) / "actor_out"
        for path in _own_files(kept):
            target = workspace / "handed_over" / session / path.relative_to(kept)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target, follow_symlinks=False)
    for name, told in (replays or {}).items():
        if not name or not all(part.isalnum() for part in name.split("-")):
            raise ValueError("a replay is named by letters, digits and '-'")
        (workspace / "replays" / f"{name}.json").write_text(json.dumps(told, indent=1, sort_keys=True, default=str) + "\n", encoding="utf-8")
    files = [
        {"path": str(path.relative_to(workspace)), "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "bytes": path.stat().st_size}
        for path in sorted(workspace.rglob("*"))
        if path.is_file()
    ]
    manifest = {
        "label": label,
        "framework_version": FRAMEWORK_VERSION,
        "workspace": str(workspace),
        "episodes": list(episodes),
        "sessions": list(sessions),
        "feedback": list(feedback),
        "replays": sorted(replays or {}),
        "files": files,
        "images": len(codes),
    }
    _private_json(directory / "handover.json", manifest)
    _private_json(directory / "check_codes.json", codes)
    return Handover(workspace=workspace, manifest=manifest, codes=codes)


def run_report(
    where: Places,
    campaign: Mapping[str, Any],
    *,
    label: str,
    ledger: UsageLedger,
    home: RoleHome | None = None,
    wall_clock_s: float = REPORT_WALL_CLOCK_S,
    estimate_tokens: int = REPORT_ESTIMATE_TOKENS,
) -> dict[str, Any]:
    """Run the final-report session of the round ``label`` (phase ``report``) and take its report. Host-only summary.

    The first report session enters the stage of the final report in the
    ledger; its window is the campaign's, and the session's own wall clock
    is cut to what is left of it.
    """
    directory = where.host_only / "dev" / f"report-{label}"
    workspace = where.workspaces / f"report-{label}"
    home = home if home is not None else RoleHome.discover(config_dir=where.config, host_dir=where.host_only)
    told: dict[str, Any] = {"label": label, "workspace": str(workspace)}
    window = ledger.stage_window("final_report")
    if window is not None:
        wall_clock_s = min(wall_clock_s, max(1.0, window[1] - time.time()))
    try:
        result = run_role_session(
            RoleRequest(
                role="final_report",
                phase="report",
                prompt=REPORT_PROMPT,
                system_prompt=REPORT_SYSTEM,
                workspace=workspace,
                wall_clock_s=wall_clock_s,
                estimate_tokens=estimate_tokens,
            ),
            campaign=campaign,
            ledger=ledger,
            home=home,
        )
    except (RoleRefused, LedgerRefusal) as refused:
        told.update(status="not_started", reasons=list(refused.reasons))
        _private_json(directory / "session.json", told)
        return told
    told.update(
        status=result.status,
        ledger_session=result.ledger_session,
        model_reported=result.model_reported,
        models_used=list(result.models_used),
        effort_sent=result.effort_sent,
        usage=None if result.usage is None else dict(result.usage),
        reconciled=result.reconciled,
        permission_denials=list(result.permission_denials),
        stream=str(result.stream_path),
        client_transcript=None if result.transcript_path is None else str(result.transcript_path),
        stage=ledger.stage_window("final_report"),
        ledger=ledger.summary(),
    )
    kept = directory / "report_out"
    kept.mkdir(parents=True, mode=0o700)
    taken = []
    for path in _own_files(workspace / "out"):
        relative = path.relative_to(workspace / "out")
        (kept / relative).parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        data = path.read_bytes()
        descriptor = os.open(kept / relative, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(data)
        taken.append({"path": str(relative), "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)})
    told["handed_over"] = sorted(taken, key=lambda entry: entry["path"])
    _private_json(directory / "session.json", told)
    return told


# ---------------------------------------------------------------------------------- review
def _review_places(where: Places, label: str) -> tuple[Path, Path]:
    if not isinstance(label, str) or not label or not all(part.isalnum() for part in label.split("-")):
        raise ValueError("a review is labelled by letters, digits and '-'")
    return where.host_only / "dev" / f"review-{label}", where.workspaces / f"review-{label}"


def prepare_review(
    where: Places,
    *,
    label: str,
    session: str,
    language: str,
    episodes: Mapping[str, Path],
    curate: bool = False,
    api_text: str | None = None,
    search_bounds: Bounds | None = None,
    feature_limits: FeatureLimits | None = None,
    max_recoveries: int | None = None,
) -> Handover:
    """Write the workspace of the review ``label`` of what actor session ``session`` handed over, and the host's record of it.

    The workspace holds the host's copy of the hand-over (``handed_over/``),
    the compact evidence of ``episodes`` made from their public records
    (``evidence/``; :mod:`friday_agent.evidence`), the task and, to look
    things up in, the guides to the interface. It holds no export, no
    image, nothing of the host's evaluation and nothing of another session.
    With ``curate`` the review is also asked to select, as it is, the code
    that can be used again (``out/package/``). A review is prepared once.
    """
    directory, workspace = _review_places(where, label)
    kept = _session_dir(where, session) / "actor_out"
    handed = _own_files(kept) if kept.is_dir() else []
    if not handed:
        raise ValueError(f"session {session} handed over nothing: there is nothing to review")
    workspace.mkdir(parents=True)  # FileExistsError: a review is prepared once
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    (workspace / "out").mkdir()
    if curate:
        (workspace / "out" / reuse_round.PACKAGE_DIR).mkdir()
    for path in handed:
        target = workspace / "handed_over" / path.relative_to(kept)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target, follow_symlinks=False)
    written = evidence_digests.write_digests(workspace / "evidence", dict(episodes))
    guides: list[str] = []
    declaration = kept / skill_models.MODEL_FILE
    if search_bounds is not None:
        named = declaration.is_file() and '"conclude"' in declaration.read_text(encoding="utf-8", errors="replace")
        (workspace / "skill_guide.md").write_text(skill_round.skill_guide(search_bounds, account=named), encoding="utf-8")
        guides.append("skill_guide.md")
    (workspace / "monitor_guide.md").write_text(monitor_guide(feature_limits, max_recoveries=max_recoveries), encoding="utf-8")
    guides.append("monitor_guide.md")
    if api_text is not None:
        (workspace / "api.md").write_text(api_text, encoding="utf-8")
        guides.append("api.md")
    (workspace / "task.md").write_text(
        reuse_round.review_text(language=language, session=session, episodes=tuple(episodes), curate=curate, guides=tuple(guides)),
        encoding="utf-8",
    )
    files = [
        {"path": str(path.relative_to(workspace)), "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "bytes": path.stat().st_size}
        for path in sorted(workspace.rglob("*"))
        if path.is_file()
    ]
    manifest = {
        "label": label,
        "framework_version": FRAMEWORK_VERSION,
        "workspace": str(workspace),
        "session": session,
        "episodes": {name: str(public_dir) for name, public_dir in episodes.items()},
        "curate": bool(curate),
        "guides": guides,
        "evidence": [f"evidence/{name}" for name in written],
        "tool_names": list(_handed_tools(where, session)),
        "files": files,
    }
    _private_json(directory / "handover.json", manifest)
    return Handover(workspace=workspace, manifest=manifest, codes={})


def run_review(
    where: Places,
    campaign: Mapping[str, Any],
    *,
    label: str,
    ledger: UsageLedger,
    home: RoleHome | None = None,
    wall_clock_s: float = REVIEW_WALL_CLOCK_S,
    estimate_tokens: int = REVIEW_ESTIMATE_TOKENS,
) -> dict[str, Any]:
    """Run the review ``label`` (role ``skill_reviewer``, phase ``confirmation``) and take what it wrote. Host-only summary.

    A review is not a session of a development round and opens no window:
    it is charged to the one allowance like every session. What it wrote is
    kept under ``review_out``. When it handed over a package, a file that
    its manifest gives as a selection of names is written by the host from
    the hand-over, as it is (:func:`friday_agent.skill_package.materialize_package`);
    the package is then looked at without running any of it, against the
    program of the hand-over it was selected from, and what was found is in
    the summary. A review registers nothing itself (:func:`register_package`
    does, as an entry of the operator).
    """
    directory, workspace = _review_places(where, label)
    handover = json.loads((directory / "handover.json").read_text(encoding="utf-8"))
    home = home if home is not None else RoleHome.discover(config_dir=where.config, host_dir=where.host_only)
    told: dict[str, Any] = {"label": label, "workspace": str(workspace), "session_reviewed": handover["session"], "curate": handover["curate"]}
    try:
        result = run_role_session(
            RoleRequest(
                role="skill_reviewer",
                phase="confirmation",
                prompt=reuse_round.REVIEW_PROMPT,
                system_prompt=reuse_round.REVIEW_SYSTEM,
                workspace=workspace,
                wall_clock_s=wall_clock_s,
                estimate_tokens=estimate_tokens,
            ),
            campaign=campaign,
            ledger=ledger,
            home=home,
        )
    except (RoleRefused, LedgerRefusal) as refused:
        told.update(status="not_started", reasons=list(refused.reasons))
        _private_json(directory / "session.json", told)
        return told
    told.update(
        status=result.status,
        ledger_session=result.ledger_session,
        model_reported=result.model_reported,
        models_used=list(result.models_used),
        effort_sent=result.effort_sent,
        usage=None if result.usage is None else dict(result.usage),
        reconciled=result.reconciled,
        permission_denials=list(result.permission_denials),
        stream=str(result.stream_path),
        client_transcript=None if result.transcript_path is None else str(result.transcript_path),
        ledger=ledger.summary(),
    )
    kept = directory / "review_out"
    kept.mkdir(parents=True, mode=0o700)  # FileExistsError: taken once
    taken = []
    for path in _own_files(workspace / "out"):
        relative = path.relative_to(workspace / "out")
        data = path.read_bytes()
        (kept / relative).parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        descriptor = os.open(kept / relative, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(data)
        taken.append({"path": str(relative), "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)})
    told["handed_over"] = sorted(taken, key=lambda entry: entry["path"])
    written = {entry["path"] for entry in taken if entry["bytes"] > 0}
    asked = [*reuse_round.REVIEW_FILES, *([f"{reuse_round.PACKAGE_DIR}/{skill_package.PACKAGE_FILE}"] if handover["curate"] else [])]
    told["review_files"] = {"asked": asked, "missing": [name for name in asked if name not in written]}
    told["package"] = None
    if (kept / reuse_round.PACKAGE_DIR).is_dir() and any((kept / reuse_round.PACKAGE_DIR).iterdir()):
        # Looked at, not run and not registered: what is wrong with it, and how each function compares with the
        # program of the hand-over it was selected from.
        program = _session_dir(where, handover["session"]) / "actor_out" / "program.py"
        program_text = program.read_text(encoding="utf-8") if program.is_file() else None
        if program_text is not None:
            # A file the review gave as a selection of names is written by the host, from the hand-over, as it is:
            # the review wrote no code for it. Kept beside what the review wrote, and told as what it is.
            try:
                written = skill_package.materialize_package(kept / reuse_round.PACKAGE_DIR, program_text)
            except ValueError as refused:
                told["package_files_written_by_the_host"] = {"error": str(refused)}
            else:
                for name in written:
                    os.chmod(kept / reuse_round.PACKAGE_DIR / name, 0o600)
                told["package_files_written_by_the_host"] = written
        told["package"] = skill_package.check_package(kept / reuse_round.PACKAGE_DIR, program_text, tuple(handover.get("tool_names") or ()))
    _private_json(directory / "session.json", told)
    return told


# ------------------------------------------------------------------------------------- CLI
def episode_limits(campaign: Mapping[str, Any]) -> dict[str, Any]:
    """The limits of one episode as the campaign names them now, as fields of an episode plan."""
    limits = campaign["episode_limits"]
    return {"step_budget": limits["step_budget"], "native_horizon": limits["native_horizon"], "wall_clock_s": limits["wall_clock_s"]}


_LIMIT_NAMES = {
    "step_budget": "control steps of an episode, the settle steps of the reset included",
    "perception_requests_per_episode": "perception requests the monitors of an episode may make in all",
    "max_depth": "skills in one sequence of the planner",
    "max_expansions": "generator calls in one pass of a search",
    "max_solver_calls": "solver calls while observing, searching and checking",
    "max_execution_attempts": "skills executed in an episode",
    "max_perception_calls": "perception calls while observing, searching and checking",
    "max_revisions": "revisions of a plan in an episode",
    "max_focus_observations": "observations for unknown conditions",
    "initial_candidates": "candidates asked of a generator in the first pass",
    "max_candidates": "candidates asked of a generator in the second pass",
}


def limit_changes(campaign: Mapping[str, Any], *, from_round: int | None = None) -> tuple[tuple[str, Any, Any], ...]:
    """The limits the newest amendments of the campaign raised, each as (what it bounds, before, now).

    Read from the amendments the campaign lists for the limits of an episode,
    for the monitors' perception and for the bounds of the search: what an
    actor that wrote its hand-over under the earlier values is told. A limit
    an actor never sees (the horizon of the simulator) is left out.

    The newest amendments are those of the latest round that amended
    anything, or of ``from_round`` when it is given. Until framework 0.14.0
    the last amendment of each of the three lists was taken, whichever round
    it was of: once one list is amended in a later round than another, that
    would tell an actor of a change of the other that is not new.
    """
    lists = [
        campaign[section].get(key) or ()
        for section, key in (("episode_limits", "amendments"), ("monitoring", "resource_limits_amendments"), ("skill_search", "bounds_amendments"))
    ]
    rounds = [amendment["from_round"] for amendments in lists for amendment in amendments]
    if not rounds:
        return ()
    wanted = max(rounds) if from_round is None else from_round
    found: list[tuple[str, Any, Any]] = []
    for amendments in lists:
        for amendment in amendments:
            if amendment["from_round"] != wanted:
                continue
            for name, (before, now) in amendment["changed"].items():
                if name in _LIMIT_NAMES:
                    found.append((_LIMIT_NAMES[name], before, now))
    return tuple(found)


def _real_documentation(plan: EpisodePlan) -> tuple[str, tuple[str, ...]]:
    """The documentation of the public tools on the real adapter, and their names. Nothing is built or reset."""
    from friday_agent.api import public_api_documentation, public_tool_specs
    from friday_agent.libero_episode import real_adapter
    from friday_agent.rehearsal import _NoSink

    adapter, _ = real_adapter(plan, sink=_NoSink(), recorder=None)
    return public_api_documentation(adapter), tuple(spec.name for spec in public_tool_specs(adapter))


def _public_reset(public_dir: Path) -> dict[str, Any]:
    with open(public_dir / "record.jsonl", encoding="utf-8") as stream:
        return json.loads(stream.readline())


def main(arguments: list[str] | None = None) -> int:
    from friday_agent.campaign import load_campaign

    parser = argparse.ArgumentParser(description="The development cycle on the real simulator: prepare, actor, episode")
    parser.add_argument(
        "command",
        choices=(
            "amend", "ready", "continue", "prepare", "actor", "plan", "episode", "freeze", "check", "status",
            "allowance", "round", "round-not-run", "round-ready", "report-prepare", "report", "cases", "hand-over-check",
            "stage-reopen", "review-prepare", "review", "package",
        ),
    )
    parser.add_argument("--run-root", required=True, type=Path)
    parser.add_argument("--config-dir", required=True, type=Path)
    parser.add_argument("--ledger", required=True, type=Path)
    parser.add_argument("--campaign", type=Path, default=Path(__file__).resolve().parents[2] / "configs" / "campaign-w0.yaml")
    parser.add_argument("--session", default="0001")
    parser.add_argument("--episodes", default="0001=drawer-collection", help="NAME=RECORD[,NAME=RECORD...] the actor is handed")
    parser.add_argument("--programs", default="", help="NAME=FILE[,...]: the program that ran in each handed episode")
    parser.add_argument("--previous", help="the earlier session whose hand-over the actor is given back")
    parser.add_argument(
        "--feedback",
        default="",
        help="RECORD or NAME=RECORD[,...]: episodes whose end-of-episode bit is released; NAME=RECORD for one of an earlier session that is not handed again",
    )
    parser.add_argument("--name", help="the name of the episode to plan or run")
    parser.add_argument("--by")
    parser.add_argument("--note")
    parser.add_argument("--interfaces", default="")
    parser.add_argument("--estimate-tokens", type=int, default=ACTOR_ESTIMATE_TOKENS, help="what the session is expected to charge")
    parser.add_argument("--stop-margin-tokens", type=int, default=0, help="actor: stop the session when less than this is left of the allowance")
    parser.add_argument("--diagnostic", help="actor: the registered conditional diagnostic the session is charged to (the diagnostic reserve); without it the session is formal work")
    parser.add_argument("--wall-clock-s", type=float, default=ACTOR_WALL_CLOCK_S, help="the wall clock of the actor session")
    parser.add_argument("--launch", action="store_true")
    parser.add_argument("--require-monitor", action="store_true", help="the session has to hand over a monitor")
    parser.add_argument("--requirement", action="append", default=[], help="a requirement of the task given by the user (repeatable)")
    parser.add_argument(
        "--seed",
        type=int,
        help="check: the seed of the same layout the frozen bundle is run on; plan, episode: another start whose record the session was handed",
    )
    parser.add_argument("--evidence", help="continue: what triggered the continuation batch")
    parser.add_argument("--change", help="continue: what is to be changed")
    parser.add_argument("--expected", help="continue: what is expected to be seen")
    parser.add_argument("--tokens", type=int, help="allowance: the cumulative allowance the campaign now names")
    parser.add_argument("--round", type=int, help="round: the number of the development round to authorize; round-not-run: the round that is not run")
    parser.add_argument("--checkpoint", default="", help="round-ready: what is ready, separated by ';'")
    parser.add_argument("--revise-monitor", action="store_true", help="prepare: the session diagnoses and revises the monitor that ran")
    parser.add_argument("--recompute-features", action="store_true", help="prepare: add the feature requests told again to each export")
    parser.add_argument("--reliability", action="store_true", help="prepare: the session explains why its monitor declared in some runs and not in others")
    parser.add_argument("--label", help="freeze, check, report: the label of the bundle or the round")
    parser.add_argument("--before-any-run", action="store_true", help="freeze: from the hand-over itself, which has not run (0.28.0)")
    parser.add_argument("--sessions", default="", help="report-prepare: SESSION[,SESSION...] whose hand-overs the report is given")
    parser.add_argument("--replays", default="", help="report-prepare: NAME=FILE[,...]: replays made from public records")
    parser.add_argument("--skill-model", action="store_true", help="prepare: the session hands over a skill model in place of a fixed program")
    parser.add_argument("--same-start", default="", help="prepare: NAME+NAME[,NAME+NAME...]: handed episodes that started from one start")
    parser.add_argument("--cases", help="cases: the label of the round; plan, episode, check: the label whose --case is meant")
    parser.add_argument("--cases-file", type=Path, help="cases: a JSON file with `situations` and `cases` to register")
    parser.add_argument("--case", help="plan, episode: a registered development case; check: a registered validation case or spare")
    parser.add_argument("--ordering", default="guided", choices=ORDERINGS, help="plan, episode, check: the ordering of a skill model's search")
    parser.add_argument("--record-shared-calls", action="store_true", help="episode, check: the host keeps a passive record of the program's calls into the functions of its skill library, beside its summary of the run (framework 0.44.0)")
    parser.add_argument("--search-policy", type=int, default=None, help="plan, episode, check: the campaign's search policy (the default) or 1, the first, for a registered control")
    parser.add_argument("--motion-backend", default=None, help="plan, episode, check: the campaign's planner that checks collisions (the default) or `none`, for a registered control")
    parser.add_argument("--motion-execution", default=None, help="every command that plans an episode or tells its tools: `upstream_loops`, the executor and the tools of framework 0.33.1, for a round registered so (framework 0.36.0); the default follows every path by measurement")
    parser.add_argument("--revision", action="store_true", help="prepare: the session is handed the runs of its skill model and revises it")
    parser.add_argument("--stage", choices=STAGES, help="stage-reopen: the stage after development that gets a fresh window")
    parser.add_argument("--judgement", action="store_true", help="prepare: the session examines what its monitor judged in the runs of its bundle")
    parser.add_argument(
        "--plan",
        default="drawer-collection",
        help="the plan whose task, initial mode and seed the episodes of this command are of (libero_episode.plans): the task that is worked on",
    )
    parser.add_argument("--package", help="prepare: the label of a registered skill package the session is given")
    parser.add_argument("--reuse", action="store_true", help="prepare: a fresh actor that is given a package for a task it has not worked on (with --package and --skill-model)")
    parser.add_argument("--digest", action="store_true", help="prepare: add the compact evidence of the handed episodes (evidence/digest/)")
    parser.add_argument("--account", action="store_true", help="prepare: the guide has the section on the model's own account at the end of an episode")
    parser.add_argument("--require-account", action="store_true", help="prepare, with --revision: the model's own account (`conclude`) is part of the hand-over")
    parser.add_argument("--scene-changes", action="store_true", help="prepare, with --revision: the task says truthfully that a scene can change while the robot works")
    parser.add_argument("--curate", action="store_true", help="review-prepare: the review also selects the code that can be used again (out/package/)")
    parser.add_argument("--from-review", help="package: the label of the review whose package is registered")
    parser.add_argument("--source", type=Path, help="package: the directory of the package to register (in place of --from-review)")
    options = parser.parse_args(arguments)
    told_arguments = list(arguments) if arguments is not None else sys.argv[1:]

    def written(flag: str) -> bool:
        """Whether ``flag`` was written on the command line, as opposed to holding its default."""
        return any(item == flag or item.startswith(flag + "=") for item in told_arguments)

    campaign = load_campaign(options.campaign)
    where = places(options.run_root, options.config_dir, options.ledger)
    ledger = UsageLedger.open(where.ledger, campaign=campaign)
    # The limits of an episode are the campaign's (`episode_limits`; the user's instruction of 2026-11-15, item 3):
    # the same for every bundle that is run from here, the earlier one and a revised one alike.
    if options.plan not in plans():
        parser.error(f"--plan names one of: {', '.join(sorted(plans()))}")
    seed_plan = dataclasses.replace(plans()[options.plan], **episode_limits(campaign))
    # The planner that checks collisions and the policy of a search (framework 0.19.0): the campaign's for every
    # episode that is planned from here, a development episode and a check of a frozen bundle alike.
    try:
        seed_plan = dataclasses.replace(seed_plan, **execution_fields(campaign, policy=options.search_policy, backend=options.motion_backend, execution=options.motion_execution))
    except ValueError as refused:
        parser.error(str(refused))
    motion_url = os.environ.get("FRIDAY_MOTION_URL", DEFAULT_MOTION_URL)
    limits = {"step_budget": seed_plan.step_budget, "settle_steps": seed_plan.settle_steps, "wall_clock_s": seed_plan.wall_clock_s}
    search_bounds = Bounds.from_mapping(campaign["skill_search"]["bounds"])
    case = None
    if options.case is not None:
        if options.cases is None:
            parser.error("--case names a case of the round given by --cases")
        case = (options.cases, options.case)

    def out(value: Any) -> int:
        print(json.dumps(value, indent=1, sort_keys=True, default=str))
        return 0

    if options.command == "status":
        return out(ledger.summary())
    if options.command == "cases":
        if options.cases is None or options.cases_file is None:
            parser.error("cases: --cases LABEL and --cases-file FILE")
        given = json.loads(options.cases_file.read_text(encoding="utf-8"))
        return out(
            skill_round.register_cases(
                where.host_only, options.cases, situations=given["situations"], cases=given["cases"], by=options.by, note=options.note
            )
        )
    if options.command == "amend":
        return out(ledger.amend_development_clock(by=options.by, note=options.note))
    if options.command == "ready":
        interfaces = tuple(item.strip() for item in options.interfaces.split(",") if item.strip())
        return out(
            ledger.declare_interfaces_ready(by=options.by, note=options.note, interfaces=interfaces, framework_version=FRAMEWORK_VERSION)
        )
    if options.command == "allowance":
        return out(ledger.amend_allowance(options.tokens, by=options.by, note=options.note))
    if options.command == "round":
        return out(ledger.authorize_development_round(options.round, by=options.by, note=options.note))
    if options.command == "round-not-run":
        # The operator's entry that a round the campaign names is not run (its own terms skip it): the next round is then the one after it.
        return out(ledger.record_round_not_run(options.round, by=options.by, note=options.note))
    if options.command == "stage-reopen":
        # The operator's entry of a ruling of the user: a stage of the present round that was entered gets a
        # fresh window of the campaign's minutes, counted from now. Its earlier window stays on record.
        if options.stage is None:
            parser.error("stage-reopen: --stage names the stage")
        return out(ledger.reopen_stage(options.stage, by=options.by, note=options.note))
    if options.command == "round-ready":
        checkpoint = tuple(item.strip() for item in options.checkpoint.split(";") if item.strip())
        return out(ledger.declare_round_ready(by=options.by, note=options.note, checkpoint=checkpoint, framework_version=FRAMEWORK_VERSION))
    if options.command in ("report-prepare", "report"):
        if options.label is None:
            parser.error("a report names the round by --label")
        if options.command == "report":
            told = run_report(
                where, campaign, label=options.label, ledger=ledger, wall_clock_s=options.wall_clock_s, estimate_tokens=options.estimate_tokens
            )
            return out({key: value for key, value in told.items() if key != "ledger"} | {"ledger": ledger.summary()})
        programs = dict(item.split("=", 1) for item in options.programs.split(",") if item)
        report_episodes: dict[str, tuple[Path, str | None]] = {}
        for item in (entry for entry in options.episodes.split(",") if entry):
            name, record = item.split("=", 1)
            program = Path(programs[name]).read_text(encoding="utf-8") if name in programs else None
            report_episodes[name] = (where.public / record, program)
        released = []
        for record in (item for item in options.feedback.split(",") if item):
            evaluation = json.loads((where.host_only / record / "evaluation.json").read_text(encoding="utf-8"))
            actor_name = next(name for name, (public, _) in report_episodes.items() if public.name == record)
            released.append(end_of_episode_summary(actor_name, evaluation))
        replays = {}
        for item in (entry for entry in options.replays.split(",") if entry):
            name, file = item.split("=", 1)
            replays[name] = json.loads(Path(file).read_text(encoding="utf-8"))
        first = next(iter(report_episodes.values()))[0]
        handed = prepare_report(
            where,
            label=options.label,
            language=_public_reset(first)["task"]["language"],
            episodes=report_episodes,
            sessions=tuple(item for item in options.sessions.split(",") if item),
            feedback=tuple(released),
            replays=replays,
            feature_limits=FeatureLimits.of_campaign(campaign),
            max_recoveries=seed_plan.max_recoveries,
        )
        told = {key: handed.manifest[key] for key in ("label", "workspace", "episodes", "sessions", "feedback", "replays", "images")}
        told["files"] = len(handed.manifest["files"])
        told["bytes"] = sum(entry["bytes"] for entry in handed.manifest["files"])
        return out(told)
    if options.command in ("review-prepare", "review"):
        if options.label is None:
            parser.error("a review is named by --label")
        if options.command == "review":
            told = run_review(
                where,
                campaign,
                label=options.label,
                ledger=ledger,
                wall_clock_s=options.wall_clock_s if written("--wall-clock-s") else REVIEW_WALL_CLOCK_S,
                estimate_tokens=options.estimate_tokens if written("--estimate-tokens") else REVIEW_ESTIMATE_TOKENS,
            )
            return out({key: value for key, value in told.items() if key != "ledger"} | {"ledger": ledger.summary()})
        reviewed: dict[str, Path] = {}
        for item in (entry for entry in options.episodes.split(",") if entry):
            name, record = item.split("=", 1)
            reviewed[name] = where.public / record
        if not reviewed:
            parser.error("review-prepare: --episodes NAME=RECORD[,...] names the episodes whose evidence the review is given")
        api_text, _tool_names = _real_documentation(seed_plan)
        handed = prepare_review(
            where,
            label=options.label,
            session=options.session,
            language=_public_reset(next(iter(reviewed.values())))["task"]["language"],
            episodes=reviewed,
            curate=options.curate,
            api_text=api_text,
            search_bounds=search_bounds,
            feature_limits=FeatureLimits.of_campaign(campaign),
            max_recoveries=seed_plan.max_recoveries,
        )
        told = {key: handed.manifest[key] for key in ("label", "workspace", "session", "episodes", "curate", "guides", "evidence")}
        told["files"] = len(handed.manifest["files"])
        told["bytes"] = sum(entry["bytes"] for entry in handed.manifest["files"])
        return out(told)
    if options.command == "package":
        if options.label is None or (options.from_review is None) == (options.source is None):
            parser.error("package: --label LABEL and one of --from-review LABEL or --source DIR")
        from_session = options.session if written("--session") else None
        source = options.source
        if options.from_review is not None:
            review_directory, _review_workspace = _review_places(where, options.from_review)
            source = review_directory / "review_out" / reuse_round.PACKAGE_DIR
            if from_session is None:
                # The session the review was of: the hand-over the package was selected from.
                from_session = json.loads((review_directory / "handover.json").read_text(encoding="utf-8"))["session"]
        try:
            registered = register_package(where, options.label, source, from_session=from_session, by=options.by, note=options.note)
        except (ValueError, FileExistsError) as refused:
            print(json.dumps({"refused": ["package_not_registered"], "notes": [str(refused)]}, indent=1))
            return 2
        return out(registered)
    if options.command == "continue":
        return out(
            activate_continuation(
                where, by=options.by, note=options.note, evidence=options.evidence, change=options.change, expected=options.expected
            )
        )
    if options.command == "prepare":
        programs = dict(item.split("=", 1) for item in options.programs.split(",") if item)
        episodes: dict[str, tuple[Path, str | None]] = {}
        for item in options.episodes.split(","):
            name, record = item.split("=", 1)
            program = Path(programs[name]).read_text(encoding="utf-8") if name in programs else None
            episodes[name] = (where.public / record, program)
        feedback = []
        earlier = []
        for item in (item for item in options.feedback.split(",") if item):
            # RECORD: an episode that is handed. NAME=RECORD: an episode of an earlier session that is not
            # handed again, under the name the actor was given it by then.
            given, _, record = item.rpartition("=")
            evaluation = json.loads((where.host_only / record / "evaluation.json").read_text(encoding="utf-8"))
            if given:
                if given in episodes or any(public.name == record for public, _ in episodes.values()):
                    parser.error(f"--feedback {item}: NAME=RECORD is for an episode that is not handed in this session")
                actor_name = given
                earlier.append(given)
            else:
                actor_name = next(name for name, (public, _) in episodes.items() if public.name == record)
            feedback.append(end_of_episode_summary(actor_name, evaluation))
        first = next(iter(episodes.values()))[0]
        api_text, tool_names = _real_documentation(seed_plan)
        handed = prepare_workspace(
            where,
            session=options.session,
            language=_public_reset(first)["task"]["language"],
            api_text=api_text,
            tool_names=tool_names,
            episodes=episodes,
            limits=limits,
            feature_limits=FeatureLimits.of_campaign(campaign),
            previous_out=None if options.previous is None else _session_dir(where, options.previous) / "actor_out",
            feedback=tuple(feedback),
            monitor_required=options.require_monitor,
            requirements=tuple(options.requirement),
            max_recoveries=seed_plan.max_recoveries,
            monitor_revision=options.revise_monitor,
            recompute_features=options.recompute_features,
            reliability_revision=options.reliability,
            earlier_episodes=tuple(earlier),
            skill_model=options.skill_model,
            search_bounds=search_bounds if options.skill_model else None,
            same_start=tuple(tuple(group.split("+")) for group in options.same_start.split(",") if group),
            skill_model_revision=options.revision,
            limit_changes=limit_changes(campaign) if options.revision else (),
            monitor_judgement=options.judgement,
            package=options.package,
            reuse=options.reuse,
            digest=options.digest,
            account=options.account,
            scene_changes=options.scene_changes,
            account_required=options.require_account,
        )
        told = {
            key: handed.manifest[key]
            for key in (
                "session", "workspace", "episodes", "exported", "feedback", "previous", "images", "monitor_required",
                "requirements", "monitor_revision", "features_recomputed", "reliability_revision", "same_bundle",
                "earlier_episodes", "learning_records", "skill_model", "out_seeded", "same_start", "search_bounds",
                "skill_model_revision", "limit_changes", "monitor_judgement", "evidence_package",
                "package", "reuse", "evidence_digest", "account_interface", "account_required", "scene_changes_told",
            )
        }
        told["files"] = len(handed.manifest["files"])
        told["bytes"] = sum(entry["bytes"] for entry in handed.manifest["files"])
        return out(told)
    if options.command == "actor":
        told = run_actor(
            where,
            campaign,
            session=options.session,
            ledger=ledger,
            wall_clock_s=options.wall_clock_s,
            estimate_tokens=options.estimate_tokens,
            stop_margin_tokens=options.stop_margin_tokens,
            diagnostic=options.diagnostic,
        )
        return out({key: value for key, value in told.items() if key != "ledger"} | {"ledger": ledger.summary()})

    if options.command == "freeze":
        if options.before_any_run:
            # Framework 0.28.0: a hand-over that passes the static checks is frozen before it has run once.
            try:
                unrun = revision_plan(where, session=options.session, name="frozen-before-any-run", seed_plan=seed_plan, bounds=search_bounds)
            except ValueError as refused:
                print(json.dumps({"refused": ["nothing_is_frozen"], "notes": [str(refused)]}, indent=1))
                return 2
            handed_names = json.loads((_session_dir(where, options.session) / "handover.json").read_text(encoding="utf-8")).get("tool_names")
            found = hand_over_refusals(unrun, handed_names or _real_documentation(seed_plan)[1])
            found += account_refusals(_session_dir(where, options.session), unrun) + shared_refusals(where, options.session)
            if found:
                print(json.dumps({"refused": ["the_static_checks_refuse_the_hand_over"], "notes": found}, indent=1))
                return 2
            return out(freeze_bundle(where, session=options.session, episode=None, by=options.by, note=options.note, label=options.label, plan=unrun))
        return out(freeze_bundle(where, session=options.session, episode=options.name, by=options.by, note=options.note, label=options.label))
    if options.command == "check":
        # A check of the frozen bundle: no model call, not an episode of a batch or a round. The first check
        # enters the stage of the frozen checks in the ledger; none starts after the window of that stage.
        check = check_plan(
            where,
            seed=options.seed,
            name=options.name,
            seed_plan=seed_plan,
            label=options.label,
            case=case,
            ordering=options.ordering,
            bounds=search_bounds,
        )
        if not options.launch:
            return out({"plan": check.describe(), "launched": False, "stage": ledger.stage_window("frozen_checks")})
        try:
            summary = run_plan(
                check,
                where.root,
                sam3_url=os.environ.get("CAP_HARNESS_SAM3_URL", DEFAULT_SAM3_URL),
                pyroki_url=DEFAULT_PYROKI_URL,
                motion_url=motion_url,
                grasp_url=grasp_url_of(os.environ),
                ledger=ledger,
                feature_limits=FeatureLimits.of_campaign(campaign),
                **({"record_shared_calls": True} if options.record_shared_calls else {}),
            )
        except PlanRefused as refused:
            print(json.dumps({"refused": list(refused.reasons), "notes": list(refused.notes)}, indent=1))
            return 2
        return out(summary)

    try:
        plan = revision_plan(
            where,
            session=options.session,
            name=options.name if options.name is not None else "hand-over-check",
            seed_plan=seed_plan,
            seed=options.seed,
            case=case,
            ordering=options.ordering,
            bounds=search_bounds,
        )
    except ValueError as refused:
        print(json.dumps({"refused": ["no_development_episode_is_planned"], "notes": [str(refused)]}, indent=1))
        return 2
    ran = sorted(path.name for path in where.public.iterdir() if path.name.startswith("drawer-"))
    tool_names = json.loads((_session_dir(where, options.session) / "handover.json").read_text(encoding="utf-8")).get("tool_names")
    if not tool_names:  # a hand-over that was prepared before the names were recorded
        tool_names = _real_documentation(seed_plan)[1]
    refusals = hand_over_refusals(plan, tool_names)
    refusals += account_refusals(_session_dir(where, options.session), plan)
    refusals += shared_refusals(where, options.session)
    rejected = "\n".join(refusals) if refusals else None
    if options.command == "hand-over-check":
        # What is wrong with the hand-over as it stands, without planning an episode: texts about the hand-over only.
        told_notes = skill_models.notes(plan.skill_model.read_text(encoding="utf-8"), plan.program.read_text(encoding="utf-8")) if plan.planned else []
        return out({"session": options.session, "skill_model": plan.planned, "refusals": refusals, "notes": told_notes})
    if options.command == "plan" or not options.launch:
        return out({"plan": plan.describe(), "development_episodes_on_record": ran, "program_refusal": rejected, "launched": False})
    if rejected is not None:
        # No episode is spent on a program that cannot run; what is wrong with it goes back to its writer.
        _private_json(_session_dir(where, options.session) / "program_refused.json", {"episode": options.name, "refusal": rejected})
        print(json.dumps({"refused": ["program_rejected_before_the_reset"], "notes": refusals}, indent=1))
        return 2
    allowed = episodes_allowed(where)
    if ledger.development_round is None and len(ran) >= allowed:
        # In an authorized round the ledger holds the number of development episodes; run_plan asks it.
        reason = "first_development_batch_is_used_up" if allowed == FIRST_BATCH_EPISODES else "both_development_batches_are_used_up"
        return out({"refused": [reason], "development_episodes_on_record": ran}) or 2
    try:
        summary = run_plan(
            plan,
            where.root,
            sam3_url=os.environ.get("CAP_HARNESS_SAM3_URL", DEFAULT_SAM3_URL),
            pyroki_url=DEFAULT_PYROKI_URL,
            motion_url=motion_url,
            grasp_url=grasp_url_of(os.environ),
            ledger=ledger,
            feature_limits=FeatureLimits.of_campaign(campaign),
            **({"record_shared_calls": True} if options.record_shared_calls else {}),
        )
    except PlanRefused as refused:
        print(json.dumps({"refused": list(refused.reasons), "notes": list(refused.notes)}, indent=1))
        return 2
    return out(summary)


if __name__ == "__main__":
    sys.exit(main())
