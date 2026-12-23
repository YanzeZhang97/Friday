"""How a round's verification episodes are allocated: what a record already decides, and what is kept for a skill.

Track C's design, mechanism M6 (commission 7.3). The gate (:mod:`friday_one.curation.gate`) runs the episodes; this
module holds the rules that say which of them a record spares and which gate may take them. Every rule but the first is an
option whose default is the rule of Friday 1.0:

* **The judge and the world of a kept run** (always on). A run of an original, or a control, that is kept to be used again
  is kept with the evaluator version and the environment it was read under (:func:`under_digest`), and is used again only
  where both are equal. Within one campaign they are constant, so nothing changes there; a store that is continued under
  another evaluator or environment runs its originals and its controls anew.
* ``curator.rerun`` (``open``): an experiment that ended insufficient goes on. Its registration, its starts and its settled
  readings stand, and only the starts that settled nothing are run again. ``unread`` (track C): it goes on only while no
  start it left unsettled holds a valid run, so that no reading is drawn twice (:func:`friday_one.curation.gate.holds_a_valid_run`).
* ``curator.disabled_run`` (``on_record``): the run with the entry disabled stands for a later version whose bundle, with
  the entry disabled, holds the same code that can run (:func:`control_digest`), or is proven the same program where only the
  parameters of the disabled function differ (:mod:`friday_one.curation.same_control`).
* ``curator.skill_episodes`` (``reserve``, ``allowance``): episodes for a skill that waits for its second task, out of the
  round's own (none is added) or beyond them (counted, and capped for each block of tasks).
"""

from __future__ import annotations

import ast
import hashlib
import json
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

RERUN = ("all", "open", "unread")
DISABLED_RUN = ("each_version", "on_record")
SKILL_EPISODES = ("round", "reserve", "allowance")
ALLOWANCE_EPISODES = 26
"""Episodes of the allowance for each block of tasks: two gates of 13 (6 originals, 3 working, 1 disabled, 3 held back)."""
ALLOWANCE_TASKS = 5
"""Tasks of a block. What a block leaves unused lapses with it."""

STAND = "starts settled before stand; the open starts are run again"
RESERVED = "episodes of this round kept for the gate of a published skill in a second task"
ALLOWED = "episodes beyond this round's own, for the gates of a skill that has a copy in a second task; used only when the round's own are spent"


# ------------------------------------------------------------------------------------------ what a kept run depends on
def under_digest(under: Mapping[str, Any] | None) -> str | None:
    """The evaluator and the environment runs are made under (:func:`friday_one.identity.judged_under`), as a key; None
    when the caller names none (a gate outside a campaign: its records carry no such key)."""
    return None if not under else hashlib.sha256(json.dumps(dict(under), sort_keys=True, default=str).encode("utf-8")).hexdigest()[:16]


def tree_digest(directory: Path | str) -> str:
    """The digest of every regular file below ``directory``, by its path and its bytes."""
    directory, digest = Path(directory), hashlib.sha256()
    for path in sorted(item for item in directory.rglob("*") if item.is_file() and not item.is_symlink()):
        digest.update(path.relative_to(directory).as_posix().encode("utf-8") + b"\0" + hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def control_digest(bundle: Path | str, *, without: str | None = None) -> str:
    """What can run of a linked bundle: its own files, the library's catalog, and of the library's code the statements that
    the program, the declaration or the catalog reach by name. Two versions of an entry whose bundles with the entry
    disabled have the same digest differ in code no run of those bundles enters, so one run says the same of both.
    ``without``: a function of the library left out of what is read (:mod:`friday_one.curation.same_control` reads it itself)."""
    from friday_one.curation import lift

    bundle, package = Path(bundle), Path(bundle) / lift.PACKAGE_DIR
    own = {path.relative_to(bundle).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
           for path in sorted(bundle.rglob("*")) if path.is_file() and package not in path.parents}
    catalog = json.loads((package / lift.MODEL_FILE).read_text(encoding="utf-8")) if (package / lift.MODEL_FILE).is_file() else {}
    program = (bundle / lift.PROGRAM_FILE).read_text(encoding="utf-8")
    named = {node.id for node in ast.walk(ast.parse(program)) if isinstance(node, ast.Name)} | set(_texts(catalog))
    if (bundle / lift.DECLARATION_FILE).is_file():
        named |= set(_texts(json.loads((bundle / lift.DECLARATION_FILE).read_text(encoding="utf-8"))))
    tree = ast.parse("\n\n".join(path.read_text(encoding="utf-8") for path in sorted(package.glob("*.py")))) if package.is_dir() else ast.Module(body=[], type_ignores=[])
    reached = {id(node) for node in lift.closure(tree, sorted(named))} | {id(node) for node in tree.body if not isinstance(node, ast.FunctionDef) and lift._bound_names([node]) & named}
    code = [ast.unparse(node) for node in tree.body if id(node) in reached and not (without is not None and isinstance(node, ast.FunctionDef) and node.name == without)]
    return hashlib.sha256(json.dumps([own, catalog, code], sort_keys=True).encode("utf-8")).hexdigest()


def _texts(value: Any) -> Iterable[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, Mapping):
        for item in value.values():
            yield from _texts(item)
    elif isinstance(value, list | tuple):
        for item in value:
            yield from _texts(item)


# ------------------------------------------------------------------------------------------ the skill that waits
def second_tasks(store: Any, entry: Mapping[str, Any]) -> list[str]:
    """The tasks beside its own in which the entry's current version could be verified now: a copy was made there, and no
    gate of this version failed there."""
    current = store.current_version(entry["id"]) or {}
    failed = {told["task"] for told in store.experiments() if told["kind"] == "adoption" and told["entry"] == entry["id"] and told["version"] == current.get("version")
              and str(told.get("outcome") or "").startswith("failed")}
    own = set(entry.get("source_tasks") or ())
    return list(dict.fromkeys(item["task"] for item in entry.get("copies") or () if item["task"] not in own and item["task"] not in failed))


def waiting_skills(store: Any, second: Any = second_tasks) -> list[str]:
    """The provisional skills with a possible second task on record and no open conflict, in the order they were made."""
    from friday_one.curation import states

    found = []
    for entry in store.entries():
        if entry["kind"] != "skill" or entry.get("withdrawn") or not second(store, entry):
            continue
        derived = states.derive_entry(store, entry["id"])
        if derived.state == "provisional" and not derived.flags:
            found.append(entry["id"])
    return found


def block_left(k: int, rounds: Iterable[Sequence[int]]) -> int:
    """What is left at round ``k`` (from 1) of the allowance of its block of tasks. ``rounds``: ``(round, limit, episodes
    used)`` of the earlier rounds; what a round used beyond its own limit came from the allowance."""
    block = (k - 1) // ALLOWANCE_TASKS
    used = sum(max(0, int(spent) - int(limit)) for j, limit, spent in rounds if j < k and (j - 1) // ALLOWANCE_TASKS == block)
    return max(0, ALLOWANCE_EPISODES - used)
