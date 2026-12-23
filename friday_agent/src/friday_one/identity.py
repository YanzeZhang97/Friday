"""What a campaign runs on, read whole at every start (``python -m friday_one run``) and compared with its first start.

The framework's tree has its registered fingerprint (``machine.tree_identity``) and friday_one's Python sources their digest
(``friday_one_sha256``). Beside them a campaign's results depend on files no fingerprint of sources covers. :func:`read`
gives one digest for each part:

* ``texts``: every other file of friday_one: the texts a role is given (``docs/``), the kit's data and its digests;
* ``framework_data``: every file of the framework's package that is not Python (the fingerprint reads ``*.py``);
* ``evaluator``: the evaluator's reference files in the run root;
* ``campaign``: ``campaign.json`` as the campaign was initialized with it, and the ledgers' terms;
* ``methods``: the effective value of every declared option, named or left at its default.

Each start records the parts (``orchestrator_started``, ``identity``). A later start whose parts differ is refused with the
parts named; the operator, having read the change, may accept it (``clear --identity DIGEST``, on record). A campaign
started before this was kept has nothing to compare with until its next start records it.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

EVALUATOR_FILES = ("handling_reference.v4.json", "motion_reference.json")
CLEARED = "identity_change_cleared"
LEAVE_OUT = frozenset({"__pycache__", ".pytest_cache", ".ruff_cache"})


def evaluator_files(campaign: Any) -> tuple[str, ...]:
    """The reference files of the evaluator the campaign registers (:mod:`friday_agent.evaluation_versions`): for version 11
    :data:`EVALUATOR_FILES`, name for name and in that order; for version 13 the frozen shapes file as well, so that the
    evaluator's digest of a campaign under 13 is not that of one under 11 and a run kept under one is not used under the other.
    A version outside the table is no campaign's: ``KeyError``, which names those the Host judges by."""
    from friday_agent import evaluation_versions

    return evaluation_versions.references_of(getattr(campaign, "evaluation_version", None))


def _files(root: Path) -> list[Path]:
    """The files of a package that its source fingerprint does not read, in a fixed order."""
    return sorted(path for path in root.rglob("*") if path.is_file() and path.suffix not in (".py", ".pyc") and not LEAVE_OUT & set(path.relative_to(root).parts))


def _digest(root: Path, files: Iterable[Path]) -> str:
    hasher = hashlib.sha256()
    for path in files:
        hasher.update(path.relative_to(root).as_posix().encode() + b"\0" + (hashlib.sha256(path.read_bytes()).digest() if path.is_file() else b"absent") + b"\0")
    return hasher.hexdigest()


def read(campaign: Any) -> dict[str, str]:
    """The parts of what ``campaign`` runs on now, each with its digest."""
    import friday_agent
    from friday_one import methods

    own, framework = Path(__file__).resolve().parent, Path(friday_agent.__file__).resolve().parent
    held = Path(campaign.run_root) / "host_only"
    place = Path(campaign.dir)
    given = {}
    if getattr(campaign, "evaluation", None):  # the framework the processes of the given programs import
        from friday_agent.versions import tree_hash

        given = {"programs_tree": str(tree_hash(Path(campaign.evaluation.get("tree") or campaign.tree) / "src" / "friday_agent"))}
    return {**given, "texts": _digest(own, _files(own)), "framework_data": _digest(framework, _files(framework)),
            "evaluator": _digest(held, [held / name for name in evaluator_files(campaign)]),
            "campaign": _digest(place, [place / "campaign.json", place / "ledger-campaign.yaml"]),
            "methods": hashlib.sha256(json.dumps(methods.effective(campaign), sort_keys=True, default=repr).encode()).hexdigest()}


def draw_salt(campaign: Any) -> str:
    """What fixes the order of every draw the Host makes: the registered text (``infra.draw_salt``), which the arms of a paired
    contrast share, else the digest of ``campaign.json`` (1.0). One draw is made with it: a gate's order of a task's starts
    (:meth:`friday_one.curation.gate.Gate.order`). Whatever draws next takes its salt from here."""
    from friday_one import methods

    registered = methods.value(campaign, "infra.draw_salt")
    return str(registered or getattr(campaign, "sha256", "") or getattr(campaign, "name", ""))


def judged_under(campaign: Any) -> dict[str, Any]:
    """The evaluator and the environment the campaign's runs are read and made under: what a run kept to be used again is
    kept with (:mod:`friday_one.curation.allocation`), so that a store continued under others does not take it for theirs."""
    from friday_one.forms import ENVIRONMENT

    held = Path(campaign.run_root) / "host_only"
    return {"evaluation_version": getattr(campaign, "evaluation_version", None), "evaluator": _digest(held, [held / name for name in evaluator_files(campaign)]),
            "framework": dict(getattr(campaign, "framework", None) or {}).get("code_hash"), "environment": dict(ENVIRONMENT)}


def digest(parts: Mapping[str, str]) -> str:
    return hashlib.sha256(json.dumps(dict(parts), sort_keys=True).encode()).hexdigest()


def refusals(campaign: Any, events: Iterable[Mapping[str, Any]]) -> list[str]:
    """Why a start is refused on its identity: the parts that are not those of the campaign's first recorded start, unless
    the operator accepted exactly these."""
    first, accepted = None, set()
    for event in events:
        if event.get("kind") == "orchestrator_started" and event.get("identity") and first is None:
            first = dict(event["identity"])
        elif event.get("kind") == CLEARED:
            accepted.add(str(event.get("identity_sha256")))
    if first is None:
        return []
    now = read(campaign)
    changed = sorted(name for name in set(first) | set(now) if first.get(name) != now.get(name))
    if not changed or digest(now) in accepted:
        return []
    return [f"what the campaign runs on is not what it was at its first start: {', '.join(changed)} changed (after reading the change, the operator may accept it: "
            f"`python -m friday_one clear {campaign.dir} --by NAME --note TEXT --identity {digest(now)}`)"]
