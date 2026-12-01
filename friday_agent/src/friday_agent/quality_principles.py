"""The public quality principles every role is given, frozen as one numbered version (framework 0.32.0).

The user's decision of 2026-11-27 16:00 (PROJECT.md D77): "Give the Proposer, Actor and Curator the same public
quality principles. Freeze one version before learning and use it across all tasks and comparison arms. A new task
supplies its goal and inherits these principles automatically. Add a short preference only when it affects acceptance
and the goal and common principles leave it open. For T1.5, the goal is 'Put the cream cheese box on the plate.' The
additional preference is 'The box should end lying flat.' Controlled placement, stable support after release and
protection of objects throughout the episode carry over."

What a role is told of quality is therefore three things and no more:

* the **goal** of its task, which is the instruction the robot is told;
* the **principles** (:data:`PRINCIPLES`), the same lines in every text of every role, every task and every arm of a
  comparison, rendered by one function (:func:`block`) so that no text can word them otherwise;
* a **preference** of the task, when it has one: one short sentence that says what the goal and the principles leave
  open and acceptance depends on (:func:`preference_refusals` holds it to that form; whether it is needed is decided
  where the task is registered).

The lines are the user's own sentences. Lines 1 and 2 are the standing requirements of the preparation texts since
framework 0.28.0 (:data:`friday_agent.transfer_round.REQUIREMENTS`), line 3 is the user's sentence of the decisions
of 2026-11-26 and 2026-11-27 ("Protect objects throughout the episode."), line 4 is the decision of 2026-11-27 16:00
with "the box" read as any object ("The public requirement is that the box should be placed under control and remain
stably supported after release. All three roles may know that an uncontrolled tip counts against quality even when the
final pose is acceptable."), and line 5 is the guidance on quality by phase of the decision of 2026-11-27 13:28
(:data:`friday_agent.transfer_round.QUALITY_BY_PHASE`).

The same decision keeps out of every role's material how the host scores: "The numerical angle, one-second window and
measurement procedure belong in the host-only scoring protocol", and the roles "should decide for themselves what to
observe, when to check, what evidence is sufficient and how to respond". So the lines name no number, no measurement
and no remedy, and nothing here reads a file of the host.

A changed word is another version: the earlier lines are kept, so that a record which names a version and a digest
can be checked against what a session was told.

Version 2 (framework 0.33.0; the user's instructions of 2026-11-29, PROJECT.md D82): "All three roles share two
public principles. First, the target object or mechanism should end in the stable state the goal requires. For
placement, that includes release and stable support at the intended destination. Second, the robot should maintain
control of the object it handles and protect surrounding objects throughout execution. Purposeful contact and
relocation are allowed. Preserve the registered distinction between controlled carry tilt and an uncontrolled tip,
drop, or disturbance." The two lines are the user's sentences of the instruction before it, as it gave them to be
shared; the second closes with the two sentences of version 1 that hold the registered distinction. They are numbered
when a role is told them, because a role may ask the host whether a run met one of them
(:mod:`friday_agent.quality_feedback`). :data:`VERSION` and :data:`PRINCIPLES` stay those of version 1, which every
text of the Actor's harness 4 holds and every record of the study names; version 2 is asked for by its number
(:data:`VERSIONS`, and the ``version`` of :func:`record`, :func:`block` and :func:`preference_refusals`).

Framework 0.33.1, 2026-11-29 19:36 CST: the lines of version 2 are the user's own sentences of the instruction that
started the pilot ("Give all three roles the same two quality principles. The target object or mechanism should reach
and maintain the state required by the goal. For placement, the robot should release the object and leave it stably
supported at the intended destination. Throughout execution, the robot should maintain control of what it handles and
protect surrounding objects. Purposeful contact and relocation are allowed. An uncontrolled drop, tip, or harmful
collision counts as a quality failure even if the task eventually succeeds. Add a task-specific constraint only when
the instruction explicitly supplies one."). They replace the lines version 2 was first drafted with on the same day,
which were composed from the instruction before it and which no model session was ever told: they were in the texts
of the CPU acceptance of framework 0.33.0 and nowhere else, and are kept as :data:`PRINCIPLES_2_AS_FIRST_DRAFTED` so
that the digest that acceptance recorded can be checked. No registration names that digest. The registered
distinction between tilt during a controlled carry and an uncontrolled tip stays in how the host scores (the primary
reading of evaluation version 8); the lines no longer say it in words of their own.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from typing import Any

VERSION = 1
PRINCIPLES = (
    "Complete the requested task while avoiding unintended toppling, dropping, or damage to other objects. "
    "Controlled relocation is allowed when needed, provided objects are handled and placed stably.",
    "An intentional relocation followed by stable placement is allowed. An earlier violation still counts if the "
    "final scene looks correct.",
    "Protect objects throughout the episode.",
    "Objects should be placed under control and remain stably supported after release. An uncontrolled tip counts "
    "against quality even when the final pose is acceptable.",
    "Tilt alone during a controlled carry is recorded. Drops, loss of control, disturbance to other objects, and the "
    "required release and final placement still count.",
)
PRINCIPLES_2 = (
    "The target object or mechanism should reach and maintain the state required by the goal. For placement, the "
    "robot should release the object and leave it stably supported at the intended destination.",
    "Throughout execution, the robot should maintain control of what it handles and protect surrounding objects. "
    "Purposeful contact and relocation are allowed. An uncontrolled drop, tip, or harmful collision counts as a "
    "quality failure even if the task eventually succeeds.",
)
# The lines version 2 had from 2026-11-29 17:16 to 19:36 CST, in the CPU acceptance of framework 0.33.0 only (digest of these: 3eba3152162f...).
PRINCIPLES_2_AS_FIRST_DRAFTED = (
    "At the end, the target object or mechanism should be in the stable state required by the goal. For a placement, "
    "the robot should release the object and leave it stably supported at the intended destination.",
    "Throughout execution, the robot should maintain control of what it handles and protect surrounding objects. "
    "Purposeful grasping, contact, and relocation are allowed. An uncontrolled drop or an unintended collision that "
    "topples or displaces an object counts even if the scene later settles. Tilt alone during a controlled carry is "
    "recorded. An uncontrolled tip counts against quality even when the final pose is acceptable.",
)
VERSIONS = {1: PRINCIPLES, 2: PRINCIPLES_2}
NUMBERED = (2,)  # the versions whose lines are told with their numbers: a role may name one of them in a request
PREFERENCE_WORDS = 12  # "a short preference": one sentence of at most this many words
OF_THE_TASK = "and, for this task:"


def lines_of(version: int = VERSION) -> tuple[str, ...]:
    """The lines of one version; ``ValueError`` for a version that was never frozen."""
    if version not in VERSIONS:
        raise ValueError(f"the quality principles have the versions {sorted(VERSIONS)}")
    return VERSIONS[version]


def record(version: int = VERSION) -> dict[str, Any]:
    """The version that is frozen: its number, its lines and a digest of the lines."""
    lines = list(lines_of(version))
    return {"version": version, "lines": lines, "sha256": hashlib.sha256(json.dumps(lines, ensure_ascii=False).encode("utf-8")).hexdigest()}


def preference_refusals(preferences: Sequence[Any], version: int = VERSION) -> list[str]:
    """Why ``preferences`` are not the short preferences of one task; empty when they are (none is fine)."""
    refusals: list[str] = []
    seen: list[str] = []
    for item in preferences:
        if not isinstance(item, str) or not item.strip():
            refusals.append(f"a preference is a sentence: {item!r}")
            continue
        text = item.strip()
        if text in seen:
            refusals.append(f"a preference is named twice: {text!r}")
        seen.append(text)
        if text.rstrip(".!?").count(". ") or text.rstrip(".!?").count("? ") or text.rstrip(".!?").count("! ") or "\n" in text:
            refusals.append(f"a preference is one sentence: {text!r}")
        if len(text.split()) > PREFERENCE_WORDS:
            refusals.append(f"a preference is short, {PREFERENCE_WORDS} words at most: {text!r}")
        if any(text in line for line in lines_of(version)):
            refusals.append(f"a preference adds what the principles leave open, and a principle says already: {text!r}")
    return refusals


def block(preferences: Sequence[str] = (), version: int = VERSION) -> str:
    """The lines a role is told, quoted: the principles, and after them what the task adds when it adds something.

    The lines of a version in :data:`NUMBERED` are told with their numbers."""
    refusals = preference_refusals(preferences, version)
    if refusals:
        raise ValueError("the preferences of a task: " + "; ".join(refusals))
    told = "\n".join(f"> {index + 1}. {line}" if version in NUMBERED else f"> {line}" for index, line in enumerate(lines_of(version)))
    if preferences:
        told += f"\n\n{OF_THE_TASK}\n\n" + "\n".join(f"> {line.strip()}" for line in preferences)
    return told
