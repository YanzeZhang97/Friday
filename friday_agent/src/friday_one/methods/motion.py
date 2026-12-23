"""The options of the motion tools (`motion.*`). Each defaults to the Friday 1.0 rule; see :mod:`friday_one.methods`.

They act inside the framework (:mod:`friday_agent.motion_options` holds the same names and values): what is away from its
default goes to the plan of every program frozen and run, and with it into the bundle a program is frozen as."""

from __future__ import annotations

import ast
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from friday_one.methods import Option

_AS_FROZEN = "It is part of what a program is frozen as: an evaluation of programs `as_frozen` can only name the value they were frozen under"

OPTIONS: list[Option] = [
    Option(
        name="motion.answers",
        default="plain",
        changes="method",
        summary="what an answer of plan_motion (the planner that checks collisions), check_motion and check_release tells beside its status and kind: what 1.0 "
                "tells, or also the cause in one vocabulary, who found it, the body, the point of the scene and how near it is, what else is near, where the "
                "point lies in what the call declares, what the planner left out of its scene, and whether the same request was asked before. No status, no "
                f"kind and nothing that is sent changes. {_AS_FROZEN}",
        allowed=("plain", "located"),
        objectives=(1,),
        costs="processor time of the Host on a refusal, longer answers and longer notes of three tools; one more request to the kinematic solver when a goal was not reached",
        zero_tokens=True,
    ),
    Option(
        name="motion.given_start",
        default="unoffered",
        changes="method",
        summary="whether check_motion and check_release can be asked about a start the arm is not at (start_joints, start_opening, and for a release absent): what is "
                "refused as an unknown argument at the default is then answered from what the cameras show now, marked `start: given`, and holds nothing that "
                f"can be sent. {_AS_FROZEN}",
        allowed=("unoffered", "offered"),
        objectives=(1,),
        costs="processor time of the Host for each such question, which counts as a solver call; longer notes of two tools",
        zero_tokens=True,
    ),
    Option(
        name="motion.path_second_look",
        default="off",
        changes="method",
        summary="whether the framework looks itself at every path the planner validated, for plan_motion and check_motion, with the body and the scene of a release's "
                "descent (the hand and the fingers at their measured opening, the arm left out only where it is seen): not at all, or with what it finds told beside "
                f"the planner's answer, which stands. No status and nothing that is sent changes. {_AS_FROZEN}",
        allowed=("off", "tell"),
        objectives=(1,),
        costs="time inside the call, on the wall clock of the program, for each validated path before its answer, more for a longer path: on constructed scenes of three "
              "cameras of 480x640 a validated check_motion took 1.24 s of wall clock in place of 0.30 s, and 0.75 s of processor time in place of 0.17 s; longer notes of two tools",
        zero_tokens=True,
    ),
    Option(
        name="motion.held_undeclared",
        default="unsaid",
        changes="method",
        summary="whether an answer of plan_motion (the planner that checks collisions), check_motion and check_release about where the arm is now is marked when the question "
                "leaves out what the hand holds or declares less of it than a path that was sent, leaves out seen points as absent, or declares a thing in a hand that gives "
                f"no sign of holding one. No status and nothing that is sent changes. {_AS_FROZEN}",
        allowed=("unsaid", "mark"),
        objectives=(1,),
        costs="a little processor time of the Host for each answer; longer notes of three tools",
        zero_tokens=True,
    ),
]


def checks_of(campaign: Any) -> dict[str, str] | None:
    """The options of the motion tools ``campaign`` sets away from their default, by their names there; None when it sets none."""
    from friday_one import methods

    return {name.split(".", 1)[1]: value for name, value in methods.departures(campaign).items() if name.startswith("motion.")} or None


def unknown_to(framework: Path, checks: Mapping[str, str] | None) -> list[str]:
    """Those of ``checks`` the framework in the folder ``framework`` (its ``friday_agent``) does not have. Its table is read, nothing of it runs."""
    if not checks:
        return []
    known: Mapping[str, Any] = {}
    table = Path(framework) / "motion_options.py"
    for node in ast.parse(table.read_text(encoding="utf-8")).body if table.is_file() else ():
        if isinstance(node, ast.AnnAssign) and getattr(node.target, "id", None) == "VALUES" and node.value is not None:
            known = ast.literal_eval(node.value)
    return [f"motion.{name}" for name, value in sorted(checks.items()) if value not in known.get(name, ())]
