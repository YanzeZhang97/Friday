"""The neutral materials of a preparation (framework 0.32.0): examples that are the same for every task and arm.

The user's decisions of 2026-11-26 and 2026-11-27 (PROJECT.md D73, decision 3; D74, answer 3; D75, decision 3): "Use
identical neutral API examples and a common task skeleton. Withhold the two complete historical task examples and
their session notes from every arm"; "Use one short example per public tool family and a minimal four-file task
skeleton. The examples should teach the Actor how to call a tool and interpret its response. Leave skill
registration, grasp selection, recovery, and completion logic for the Actor to supply. Use the same neutral materials
for the T1.5 and T2 preparations and across all sealed arms, alongside the library assigned to each."

The files are in ``materials/neutral-<version>/examples`` of the repository, written by the operator, and are copied
into a workspace as they are (:func:`write`). A changed file is a new version: :func:`record` gives the digest a
registration holds.
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from pathlib import Path
from typing import Any

VERSION = 1
# Version 2 (framework 0.42.0; the user's answer of 2026-12-04, PROJECT.md D98: "The skeleton should show where observations,
# preconditions, predicted effects, checks, and monitoring belong. It should fit an opening or switching task as well as a
# placement task."): the same examples of the public tools, and a skeleton that declares one placeholder skill with a
# condition, a predicted effect and the checks after it. Version 1 stays what every earlier preparation was given.
VERSIONS = (1, 2)
FILES = ("README.md", "tools.py", "skeleton/program.py", "skeleton/skill_model.json", "skeleton/monitor.py", "skeleton/monitor_spec.json")
# The families of public tools, each with the function of ``tools.py`` that is its example.
FAMILIES: Mapping[str, tuple[str, tuple[str, ...]]] = {
    "the robot and the episode": ("robot_and_episode", ("get_robot_state", "get_task_context")),
    "a camera frame": ("camera_frame", ("get_observation",)),
    "segmentation": ("regions_named", ("segment_text",)),
    "points and geometry": ("points_under", ("mask_to_point_cloud", "estimate_geometry", "crop_point_cloud")),
    "inverse kinematics": ("joints_for", ("solve_ik",)),
    "moves that are not checked against the scene": ("turn_one_joint, move_hand_to, how_it_ended", ("move_to_joints", "move_to_pose")),
    "checked motion": ("checked_path_to, is_way_free", ("plan_motion", "execute_trajectory", "check_motion")),
    "the gripper": ("open_and_close", ("open_gripper", "close_gripper")),
}
TOOLS_WITH_AN_EXAMPLE = tuple(tool for _function, tools in FAMILIES.values() for tool in tools)
TOOLS_WITHOUT_AN_EXAMPLE: Mapping[str, str] = {
    "segment_points": "answers like segment_text, from points of the image in place of words",
    "localize_object": "one call for what regions_named and points_under show in two",
    "generate_grasps": "the examples were run where no provider of grasp proposals was deployed (an episode is given one where the host names it, framework 0.59.0), and choosing a grasp is the Actor's",
    "select_grasp": "as generate_grasps",
    "go_home": "answers like the other tools that send control steps (how_it_ended)",
    "step": "one control step; api.md says what it answers",
    "set_gripper": "the two openings are commanded by open_gripper and close_gripper",
    "set_grippers": "for a robot with several arms",
    "move_synchronized": "for a robot with several arms",
    "plan_synchronized_motion": "for a robot with several arms",
}
# Words that name a thing of the scenes of the study, of the earlier tasks or of the scene the examples were run on.
WORDS_OF_THE_SCENES = ("bowl", "plate", "bottle", "drawer", "cabinet", "cream", "cheese", "stove", "rack", "wine", "handle", "lid", "shelf", "microwave", "burner", "knob")
# Every number of ``tools.py`` and why it is there: none was chosen on a task.
NUMBERS_IN_THE_TOOL_EXAMPLES: Mapping[float, str] = {
    0: "an index, and the depth of a pixel without depth",
    1: "an index",
    2: "an index, and the divisor of the middle of two heights",
    4: "the fewest points estimate_geometry takes (api.md)",
    10.0: "a corner far outside any scene, so that a crop is bounded in height only",
    0.001: "so that the upper corner of the crop is above the highest point",
    0.01: "the default tolerance of move_to_joints and move_to_pose (api.md)",
    120: "the default max_steps of move_to_joints and move_to_pose (api.md)",
    300: "how many characters of a monitor's request are kept",
}


def root(version: int = VERSION) -> Path:
    if version not in VERSIONS:
        raise ValueError(f"the neutral materials have the versions {VERSIONS}")
    return Path(__file__).resolve().parents[2] / "materials" / f"neutral-{version}" / "examples"


def files(version: int = VERSION) -> dict[str, str]:
    """The registered files of one version, by their path below ``examples/``."""
    return {name: (root(version) / name).read_text(encoding="utf-8") for name in FILES}


def digest(given: Mapping[str, str]) -> str:
    """One digest of a set of files: each path and the digest of its text, in the order of the paths."""
    told = hashlib.sha256()
    for name in sorted(given):
        told.update(name.encode("utf-8") + b"\0")
        told.update(hashlib.sha256(given[name].encode("utf-8")).digest())
    return told.hexdigest()


def record(version: int = VERSION) -> dict[str, Any]:
    given = files(version)
    return {"version": version, "files": {name: hashlib.sha256(text.encode("utf-8")).hexdigest() for name, text in given.items()}, "sha256": digest(given)}


def write(target: Path | str, version: int = VERSION) -> list[str]:
    """Copy the files of one version into ``target`` (the ``examples`` directory of a workspace); return their paths below it."""
    target = Path(target)
    for name, text in files(version).items():
        path = target / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return sorted(FILES)
