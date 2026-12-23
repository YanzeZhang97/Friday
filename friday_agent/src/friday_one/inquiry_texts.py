"""Where the sentences are that a role reads because of track Q's options (Friday 1.0.1), and how this track reads them.

They are rows of the one table of what a Curator session reads under a campaign's options (``friday_one.curation.told``), keyed by the
option ``inquiry.question`` and its value: ``told.ADDED`` continues rule 15 of the Curator's system text (what is asked of the host's tools),
and ``told.TOOL_TOLD`` holds what the tool says of itself. So they pass the two tests every such text passes: each is a function of the
options alone, and none holds a name a campaign could have given. Under ``off`` (1.0) no row is read: the system text is the file, byte for
byte, and the tool does not exist.

Procedural and constant: no task, object, entry, skill, pair of tasks or outcome is named, and nothing here is made of a record.
The revision a task's Actor makes on a failure found in curation (``inquiry.repair``) adds no sentence: it is the challenge
revision's fixed message (``stage_develop.CHALLENGE``), as the late revision's is.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from friday_one.curation import told

TOOL = told.INQUIRE_TOOL
OPTION = told.INQUIRE_OPTION
RULE = told.INQUIRE_RULE  # the rule of the Curator's system text that the sentences continue


def sentences(value: str) -> str:
    """What rule 15 of the Curator's system text gains under ``inquiry.question: <value>``; empty under ``off`` (1.0)."""
    return (told.ADDED.get((OPTION, value)) or {}).get(RULE, "")


def description(options: Mapping[str, Any] | None) -> str:
    """What the tool says of itself under a campaign's options (``told.tool_description``): the table's text for the option's value, with
    whatever another option adds to it; empty where the option is ``off``."""
    return told.tool_description(TOOL, "", options)
