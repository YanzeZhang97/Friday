"""What a role's tools are given: the one object every tool module's ``register(tools, ctx)`` receives."""

from __future__ import annotations

import dataclasses
from pathlib import Path
from typing import Any, Callable


def _nothing(text: str) -> list[str]:
    return []


@dataclasses.dataclass
class RoleContext:
    """One conversation of one role in one task, as its tools see it. Built by the machine; tools only read it."""

    campaign: Any  # friday_one.config.Campaign
    role: str  # "actor" | "proposer" | "curator"
    task: str  # the task's name in the campaign's list, e.g. "libero_10/7"
    stage: str  # "develop" | "challenge-1" | "question-1" | "round" ...: what quotas and budgets are counted under
    work: Path  # the conversation's workspace on the Host; the session sees it as /work
    host: Path  # host-only directory of this conversation: tools.jsonl, results, quota files
    events: Any = None  # friday_one.events.EventLog of the task
    episodes: Any = None  # friday_one.episodes.Episodes
    frames: Any = None  # friday_one.frames.FrameStore of this conversation
    library: Any = None  # friday_one.curation.view.LibraryView: what this role may read of the library
    store: Any = None  # friday_one.curation.store.Store (the Curator's tools only)
    scan: Callable[[str], list[str]] = _nothing  # the words in a text that must not reach this role; any hit refuses the result
    extra: dict[str, Any] = dataclasses.field(default_factory=dict)  # what one tool set keeps between its calls
