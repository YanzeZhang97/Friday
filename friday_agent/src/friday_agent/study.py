"""The host's rules of a study of several learning tasks and a sealed comparison (framework 0.32.0).

The user's decisions of 2026-11-26 and 2026-11-27 (PROJECT.md D73 to D75). Nothing here runs a task, opens a session
or reads a sealed record: these are the rules the host applies between the parts of a study, each from what is
registered and from the versions of the library as they are on disk.

- **What differs between two versions of the library** (:func:`library_differences`): the catalog, the functions and
  the statements of the library's own sources, their text, and the documentation. The common file is no part of a
  library: a version that holds another common file than the registered one is refused.
- **The branch of the comparison** (:func:`lock_branch`). The user: "After the final library is released and before
  any downstream Actor preparation, have the host record and lock the branch using only the library differences and
  the preregistered task and protocol conditions"; three arms and six preparations "If `L1` contains a material
  change that could affect downstream preparation, planning, execution, or checking ... Use this branch whenever
  applicability is uncertain. Changes to documented scope, usage guidance, or withdrawal of an unreliable skill can
  be material even if no new function executes"; two arms and four preparations "only if the library is
  substantively unchanged or the registered conditions rule out every plausible opportunity for the changes to
  matter. Record the specific basis for exclusion. Historical non-use alone is insufficient"; "Once locked,
  complete both preparations of every included arm." The rule here is the strict reading: no condition that would
  exclude a change is registered, so whether a change could matter is never judged, and two arms are run only when
  nothing of the library differs.
  The user's revision of 2026-11-27 (PROJECT.md D76): "I accept the conservative rule. Use two arms when the
  libraries are identical from the Actor's and executor's perspectives. Use three arms for any visible or
  execution-relevant difference, including uncertain cases. Include manifest guidance and source loading order in
  the comparison ... Lock the branch before any sealed preparation and complete both independent preparations per
  included arm regardless of registration, selection, or first-run outcome. A formatting-only difference may
  trigger the conservative branch; describe it as such in the report." So the comparison reads every file of the
  package as the Actor is given it and as the executor loads it; a file it knows nothing of is a difference; and
  the lock is a file written once (:func:`write_lock`, :func:`read_lock`).
- **The one change a conditional ablation withdraws** (:func:`ablation_target`). The user (D73): a change qualifies
  "if it is material, its provenance links it to specific T1.5 development evidence, and it can be withdrawn while
  preserving the other library changes"; and (D76): "Among eligible changes, rank direct paired evidence first,
  then support across distinct development starts. Count repeated runs from one start once for that tie-break. Use
  change type and name only for remaining ties ... select at most one target before sealed preparation. Skip the
  ablation if none qualifies."
- **The boundaries between tasks** (:func:`boundary`, :func:`library_for_the_next_task`). The user: "Start each new
  learning task with the most recently released library. Save the task and library snapshots at each boundary,
  including decisions to retain a version unchanged."
- **The provenance of shared knowledge** (:func:`provenance_of`, :func:`later_use`, :func:`record_provenance`,
  :func:`add_later_use`). The user (D73): "Record which role first proposed any shared knowledge, how verification
  affected its scope, and whether a later task used it." The record is compiled from the record of a learning cycle,
  where every line says who chose, and from what the runs of a later task show of its skills; it adds no judgement
  of its own. *First proposed* is the first hand-over on record that names the thing: a skill in a declaration an
  Actor handed over, a question of a Proposer's trial that names it, or a Curator's disposition or candidate. Who
  proposed to *share* it is told beside it, because a skill an Actor wrote for its task is shared by a Curator.
- **The tokens kept for the comparison** (:func:`fence_tokens`, :func:`conditional_session`). The user: "protect the
  sealed comparison and all required independent preparations, and open additional learning passes only when their
  registered conditions hold."
- **Two registered readings of the same runs** (:func:`paired_readings`). The user (PROJECT.md D79): "Please
  preregister and report both scoring readings on the same trajectories. Keep version 8 as the primary outcome. Add
  a sensitivity analysis in which release-phase tipping is measured and reported, but crossing the angle threshold
  alone does not fail handling quality ... Report the paired counts by task and arm, identify how many verdicts
  change solely because of the tipping rule". The counting is here; the evaluator tells both readings of a record
  (:mod:`friday_agent.handling`, version 8), and no run is made for it.
"""

from __future__ import annotations

import ast
import hashlib
import io
import json
import os
import re
import tokenize
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from friday_agent import common_package, skill_package

BRANCHES = ("three_arms_six_preparations", "two_arms_four_preparations")
LOCK_FILE = "branch.lock.json"  # in the directory of a study on the host: written once
# The terminal outcome of a sealed preparation whose hand-over is still refused after the permitted correction (the
# user, PROJECT.md D77): its assigned starts stay in the denominator of the primary outcome, with no success.
NO_RUNNABLE_SUBMISSION = "no_runnable_submission"
BOUNDARIES_FILE = "boundaries.json"
ABLATION_FILE = "ablation.json"
PROVENANCE_FILE = "provenance.json"  # in the directory of a study on the host: one entry for each boundary, later use added to it
BEFORE_THE_STUDY = "(the library the study starts with)"  # the entry of the provenance that holds what is on record of the first library
NO_LIBRARY = "no_library"
PREPARATIONS_PER_ARM = 2
BOUNDARY_DECISIONS = ("retain", "publish")
UNCHANGED = "the final library is the first one: nothing of its code, its catalog or its documentation differs"
FORMATTING_ONLY = (
    "The two versions of the library differ in formatting only (how a file is laid out or written, with no code, "
    "comment, entry or sentence changed). The three-arm branch was taken by the conservative rule, which asks for "
    "it at any visible difference; no change of behaviour was found between the two versions."
)
ABLATION_KINDS = ("skill_entry", "scope_or_documentation", "learned_helper")
ABLATION_RULE = (
    "A change qualifies when it is material, a record of the development of the task links it to that task, and it "
    "can be withdrawn while the other changes are kept. Among those that qualify: a change with direct paired "
    "evidence first; then the one supported from more distinct development starts (repeated runs from one start "
    "count once); then by the kind of change (" + ", ".join(ABLATION_KINDS) + "), then by name. The first is the one "
    "target; when none qualifies the ablation is not run."
)
_HOST_FILES = ("registration.json",)
ONCE_LOCKED = "both preparations of every included arm are completed, whatever an Actor registers, the planner selects or a comparison shows"


def _own_sources(directory: Path) -> dict[str, str]:
    return {file.path: file.text for file in skill_package.load_package(directory).files if file.path != common_package.COMMON_FILE}


def _comments(text: str) -> list[str]:
    return [token.string for token in tokenize.generate_tokens(io.StringIO(text).readline) if token.type == tokenize.COMMENT]


def _manifest(directory: Path) -> dict[str, Any]:
    told = json.loads((directory / skill_package.PACKAGE_FILE).read_text(encoding="utf-8"))
    files = [item if isinstance(item, Mapping) else {"path": item} for item in told.get("files") or ()]
    return {
        "name": told.get("name"), "notes": told.get("notes"), "from_session": told.get("from_session"),
        "sources": [item["path"] for item in files], "select": {item["path"]: item.get("select") for item in files if item.get("select") is not None},
    }


def _defined_in(directory: Path) -> dict[str, str]:
    return {node.name: file.path for file in skill_package.load_package(directory).files for node in ast.parse(file.text).body if isinstance(node, ast.FunctionDef)}


def library_differences(first_dir: Path | str, final_dir: Path | str, *, common_sha256: str) -> dict[str, Any]:
    """What differs between two versions of the library, each a package with the registered common file. Static.

    Read as the Actor is given a package (every file of it) and as the executor loads it (the sources in the order of
    the manifest, the entries of the catalog). ``what_differs`` names every difference in words;
    ``substantively_unchanged`` is true only when there is none; ``formatting_only`` when every one of them is how a
    file is laid out or written; ``seen_by`` says whether any of them is the Actor's to see and whether any is the
    executor's to run. ``ValueError`` when one of the two does not hold the registered common file: what the arms
    share is then not the same, and no comparison of libraries can be read.
    """
    first_dir, final_dir = Path(first_dir), Path(final_dir)
    for directory in (first_dir, final_dir):
        if not common_package.common_unchanged(directory, common_sha256):
            raise ValueError(f"{directory.name} does not hold the registered common file")
    entries = [skill_package.shared_entries(directory) for directory in (first_dir, final_dir)]
    added = sorted(set(entries[1]) - set(entries[0]))
    withdrawn = sorted(set(entries[0]) - set(entries[1]))
    changed = sorted(name for name in set(entries[0]) & set(entries[1]) if entries[0][name] != entries[1][name])
    code = skill_package.package_diff(first_dir, final_dir)
    statements = code["statements_at_the_top_level"]
    sources = [_own_sources(directory) for directory in (first_dir, final_dir)]
    readme = [(directory / skill_package.README_FILE).read_bytes() if (directory / skill_package.README_FILE).is_file() else b"" for directory in (first_dir, final_dir)]
    manifests = [_manifest(directory) for directory in (first_dir, final_dir)]
    found: list[tuple[str, bool, bool]] = []  # the words, whether the executor runs it, whether it is formatting alone

    def tell(words: str, *, executor: bool, formatting: bool = False) -> None:
        found.append((words, executor, formatting))

    if added:
        tell("a skill was added to the catalog: " + ", ".join(added), executor=True)
    if withdrawn:
        tell("a skill of the catalog was withdrawn: " + ", ".join(withdrawn), executor=True)
    if changed:
        tell("an entry of the catalog was changed: " + ", ".join(changed), executor=True)
    for key, words in (("new", "added"), ("changed", "changed"), ("removed", "removed")):
        if code[key]:
            tell(f"functions of the library's sources were {words}: " + ", ".join(code[key]), executor=True)
    if statements["earlier_only"] or statements["revised_only"]:
        tell("statements at the top level of the library's sources differ", executor=True)
    same_code = not (code["new"] or code["changed"] or code["removed"] or statements["earlier_only"] or statements["revised_only"])
    # The manifest: its guidance, the order in which the sources are loaded, and which files they are.
    guidance = manifests[0]["notes"] != manifests[1]["notes"]
    order = manifests[0]["sources"] != manifests[1]["sources"] and sorted(manifests[0]["sources"]) == sorted(manifests[1]["sources"])
    other_files = sorted(manifests[0]["sources"]) != sorted(manifests[1]["sources"])
    if guidance:
        tell("the guidance of the manifest (`package.json`: its notes) differs", executor=False)
    if order:
        tell("the order in which the sources are loaded differs: " + ", ".join(manifests[0]["sources"]) + " against " + ", ".join(manifests[1]["sources"]), executor=True)
    if other_files:
        tell("the sources of the library are other files: " + ", ".join(manifests[0]["sources"]) + " against " + ", ".join(manifests[1]["sources"]), executor=True)
    if manifests[0]["name"] != manifests[1]["name"]:
        tell("the name of the package in the manifest differs", executor=False)
    if manifests[0]["from_session"] != manifests[1]["from_session"] or manifests[0]["select"] != manifests[1]["select"]:
        tell("what the manifest says of where the sources come from differs", executor=False)
    if same_code and not other_files and _defined_in(first_dir) != _defined_in(final_dir):
        tell("functions of the library are defined in other files than before", executor=True)
    elif same_code and not other_files and sources[0] != sources[1]:
        if {name: _comments(text) for name, text in sources[0].items()} != {name: _comments(text) for name, text in sources[1].items()}:
            tell("the comments of the library's sources differ", executor=False)
        else:
            tell("the layout of the library's sources differs (no code and no comment does)", executor=False, formatting=True)
    if readme[0] != readme[1]:
        tell("the library's documentation differs", executor=False)
    if not (added or withdrawn or changed) and skill_package.entries_sha256(first_dir) != skill_package.entries_sha256(final_dir):
        said = [json.loads((directory / skill_package.MODEL_ENTRIES_FILE).read_text(encoding="utf-8")) if (directory / skill_package.MODEL_ENTRIES_FILE).is_file() else None for directory in (first_dir, final_dir)]
        if said[0] == said[1]:
            tell("the catalog file is written differently (what it says is the same)", executor=False, formatting=True)
        else:
            tell("what the catalog file says beside its entries differs", executor=False)
    # Any other file: the Actor is given every file of a package, so one this comparison knows nothing of is a difference.
    known = [{skill_package.PACKAGE_FILE, skill_package.README_FILE, skill_package.MODEL_ENTRIES_FILE, *_HOST_FILES, *manifest["sources"]} for manifest in manifests]
    others = [{str(path.relative_to(directory)): path.read_bytes() for path in sorted(directory.rglob("*")) if path.is_file() and str(path.relative_to(directory)) not in names} for directory, names in zip((first_dir, final_dir), known, strict=True)]
    differing = sorted(name for name in set(others[0]) | set(others[1]) if others[0].get(name) != others[1].get(name))
    if differing:
        tell("another file of the package differs: " + ", ".join(differing), executor=False)
    return {
        "first": first_dir.name,
        "final": final_dir.name,
        "common_unchanged": True,
        "catalog": {"added": added, "withdrawn": withdrawn, "changed": changed},
        "functions": {"added": code["new"], "changed": code["changed"], "removed": code["removed"]},
        "statements_at_the_top_level": dict(statements),
        "manifest": {"guidance_differs": guidance, "loading_order_differs": order, "name_differs": manifests[0]["name"] != manifests[1]["name"], "sources": [manifests[0]["sources"], manifests[1]["sources"]]},
        "documentation_sha256": [hashlib.sha256(data).hexdigest() for data in readme],
        "what_differs": [words for words, _executor, _formatting in found],
        "substantively_unchanged": not found,
        "formatting_only": bool(found) and all(formatting for _words, _executor, formatting in found),
        "seen_by": {"actor": bool(found), "executor": any(executor for _words, executor, _formatting in found)},
    }


def lock_branch(differences: Mapping[str, Any], *, first: str, final: str) -> dict[str, Any]:
    """The branch of the sealed comparison, from the differences of the library alone. To be recorded once.

    Two arms only when nothing of the library differs; three arms otherwise, with every difference as the basis.
    """
    if not differences.get("common_unchanged"):
        raise ValueError("the branch is locked on versions that hold the registered common file")
    if not differences["substantively_unchanged"] and not differences["what_differs"]:
        raise ValueError("a library that differs names what differs")
    unchanged = bool(differences["substantively_unchanged"])
    formatting = bool(differences.get("formatting_only")) and not unchanged
    return {
        "formatting_only": formatting,
        "in_the_report": FORMATTING_ONLY if formatting else None,
        "branch": BRANCHES[1] if unchanged else BRANCHES[0],
        "arms": [NO_LIBRARY, first] if unchanged else [NO_LIBRARY, first, final],
        "preparations_per_arm": PREPARATIONS_PER_ARM,
        "basis": [UNCHANGED] if unchanged else list(differences["what_differs"]),
        "decided_from": ["the differences between the two versions of the library", "the registered task and protocol conditions"],
        "exclusion_conditions_registered": [],
        "once_locked": ONCE_LOCKED,
    }


def _lock_digest(told: Mapping[str, Any]) -> str:
    return hashlib.sha256(json.dumps({key: value for key, value in told.items() if key != "sha256"}, sort_keys=True).encode("utf-8")).hexdigest()


def read_lock(path: Path | str) -> dict[str, Any] | None:
    """The lock of the branch as it was written, or None when no branch is locked. ``ValueError`` when the file was changed."""
    path = Path(path)
    if not path.exists():
        return None
    told = json.loads(path.read_text(encoding="utf-8"))
    if told.get("sha256") != _lock_digest(told):
        raise ValueError(f"{path.name} is not what was locked: its digest does not hold")
    return told


def write_lock(path: Path | str, lock: Mapping[str, Any], *, time: float, snapshots: Mapping[str, str]) -> dict[str, Any]:
    """Write the lock of the branch, once. ``snapshots``: the digest of each version of the library the arms are given.

    The file is created and never rewritten: a step taken again, by this process or another, reads what is there.
    ``ValueError`` when a branch is locked already.
    """
    path = Path(path)
    told = {**lock, "locked_at": time, "snapshots": dict(snapshots)}
    told["sha256"] = _lock_digest(told)
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        raise ValueError("the branch is locked already: the lock on record stands") from None
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        json.dump(told, stream, indent=1, sort_keys=True)
    return told


def ablation_target(changes: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """The one change of the library a conditional ablation withdraws, by the registered rule (:data:`ABLATION_RULE`).

    A change: ``name``, ``kind`` (one of :data:`ABLATION_KINDS`), ``material``, ``withdrawable`` (it can be taken
    out while the other changes are kept), and ``evidence``: the records of the task's development that its
    provenance names, each with its ``run``, the development ``start`` it ran from, and ``paired`` (the record is
    one side of a matched pair of runs from that start, with the change and without it).
    """
    eligible, not_eligible = [], {}
    for change in changes:
        if change["kind"] not in ABLATION_KINDS:
            raise ValueError(f"the kind of a change is one of {ABLATION_KINDS}")
        why = []
        if not change["material"]:
            why.append("the change is not material")
        if not change["withdrawable"]:
            why.append("the change cannot be withdrawn while the other changes are kept")
        if not change["evidence"]:
            why.append("no record of the development of the task links the change to it")
        if why:
            not_eligible[change["name"]] = why
            continue
        eligible.append({
            "name": change["name"], "kind": change["kind"],
            "direct_paired_evidence": any(item["paired"] for item in change["evidence"]),
            "distinct_development_starts": len({item["start"] for item in change["evidence"]}),
            "records": sorted(item["run"] for item in change["evidence"]),
        })
    eligible.sort(key=lambda entry: (not entry["direct_paired_evidence"], -entry["distinct_development_starts"], ABLATION_KINDS.index(entry["kind"]), entry["name"]))
    told: dict[str, Any] = {"target": eligible[0]["name"] if eligible else None, "eligible": eligible, "not_eligible": not_eligible, "at_most_one": True, "rule": ABLATION_RULE}
    if not eligible:
        told["skipped"] = "no change qualifies: the ablation is not run"
    return told


def boundary(
    boundaries: list[dict[str, Any]], *, after: str, decision: str, library_version: str, library_snapshot_sha256: str, task_part: Mapping[str, Any], time: float
) -> dict[str, Any]:
    """Record the boundary after one learning task: the library as that task left it and the task's frozen part.

    A decision to retain the library unchanged is recorded like a publication. ``ValueError`` for a task that has
    its boundary already, an unknown decision, or a ``retain`` that names another version than the one before it.
    """
    if any(entry["after"] == after for entry in boundaries):
        raise ValueError(f"the boundary after {after} is recorded already")
    if decision not in BOUNDARY_DECISIONS:
        raise ValueError(f"the decision at a boundary is one of {BOUNDARY_DECISIONS}")
    if decision == "retain" and boundaries and (boundaries[-1]["library_version"], boundaries[-1]["library_snapshot_sha256"]) != (library_version, library_snapshot_sha256):
        raise ValueError("a retain keeps the version the task began with")
    told = {
        "after": after,
        "decision": decision,
        "retained_unchanged": decision == "retain",
        "library_version": library_version,
        "library_snapshot_sha256": library_snapshot_sha256,
        "task_part": dict(task_part),
        "time": time,
    }
    boundaries.append(told)
    return told


# ------------------------------------------------------------------------------- the provenance of shared knowledge
def _who(chosen_by: str) -> tuple[str, str | None]:
    role, _, session = str(chosen_by).partition(":")
    return role, session or None


def _scope_effect(checks: Sequence[Mapping[str, Any]], changes: Sequence[str]) -> str:
    """How verification affected the scope of one thing, from the verdicts on its checks and the changes its candidates listed."""
    if not checks:
        return "not_checked_before_release"
    verdicts = {check["verdict"]["decision"] for check in checks if check.get("verdict")}
    if "withdraw" in verdicts or (changes and changes[-1] == "withdrawn"):
        return "withdrawn_after_verification"
    if "narrow" in verdicts or any(change in ("narrowed", "split") for change in changes[1:]):
        return "narrowed_after_verification"
    if "revise" in verdicts or (len(changes) > 1 and changes[-1] == "changed"):
        return "revised_after_verification"
    if not verdicts and len(changes) < 2:
        return "checks_asked_and_no_verdict_on_record"
    return "unchanged_by_verification"


def provenance_of(name: str, log: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """What the record of a learning cycle shows of one piece of shared knowledge, by its name.

    ``log`` are the lines of the cycle's record in order (:class:`friday_agent.learning_cycle.CycleLog`).
    ``appearances``: every hand-over that names the thing, with the role and the session that chose;
    ``first_proposed_by`` the first of them; ``proposed_for_sharing_by`` the first Curator that proposed to share it;
    ``kept_local`` the decisions of a Curator to keep it with its task; ``verification``: the checks asked about it,
    their runs and verdicts, the change each candidate listed for it, the claims of scope the host checked, and
    the effect on its scope read from those (:func:`_scope_effect`); ``released``: how the host settled the last
    candidate that named it.
    """
    word = re.compile(rf"(?<![A-Za-z0-9_]){re.escape(name)}(?![A-Za-z0-9_])")
    appearances: list[dict[str, Any]] = []
    kept_local: list[dict[str, Any]] = []
    shared_by: dict[str, Any] | None = None
    checks: dict[str, dict[str, Any]] = {}
    changes: list[str] = []
    claims: list[dict[str, Any]] = []
    released: dict[str, Any] | None = None
    in_a_candidate = False
    for entry in log:
        step = entry["step"]
        role, session = _who(entry["chosen_by"])
        base = {"role": role, "session": session, "step": step, "index": entry["index"]}
        if step in ("actor_hand_over", "adaptation_hand_over") and name in (entry.get("declaration_changed") or ()):
            appearances.append({**base, "as": "a skill of the task's own, in the declaration it handed over"})
        elif step == "proposal_accepted" and isinstance(entry.get("question"), str) and word.search(entry["question"]):
            appearances.append({**base, "as": "the question of a trial names it", "question": entry["question"]})
        elif step == "considered" and name in (entry.get("skill"), entry.get("entry")):
            if entry.get("disposition") == "keep_local":
                kept_local.append({"by": entry["chosen_by"], "why": entry.get("why"), "index": entry["index"]})
            else:
                appearances.append({**base, "as": f"the Curator's disposition `{entry.get('disposition')}`"})
                shared_by = shared_by or {**base, "disposition": entry.get("disposition"), "why": entry.get("why")}
        elif step == "candidate":
            listed = [item["change"] for item in entry.get("entries") or () if item.get("skill") == name]
            scoped = [item for item in entry.get("scopes") or () if item.get("skill") == name]
            if listed or scoped:
                appearances.append({**base, "as": "an entry of a candidate of the library" if listed else "a claim of scope of a candidate of the library", "change": listed[0] if listed else None})
                changes += listed
                shared_by = shared_by or dict(base)
                in_a_candidate = True
        elif step == "check_routed" and entry.get("skill") == name:
            checks[entry["check"]] = {"check": entry["check"], "route": entry.get("route"), "status": entry.get("status"), "asked_by": entry.get("asked_by"), "runs": [], "verdict": None}
        elif step == "check_run" and entry.get("check") in checks:
            checks[entry["check"]]["runs"].append(entry.get("run"))
        elif step == "verdict" and entry.get("check") in checks:
            checks[entry["check"]]["verdict"] = {"decision": entry.get("decision"), "why": entry.get("why"), "by": entry["chosen_by"]}
        elif step == "scope_checked" and entry.get("skill") == name:
            claims.append({"supported": entry.get("supported"), "status": entry.get("status"), "session": entry.get("session")})
        elif step == "candidate_settled" and in_a_candidate:
            released = {"decision": entry.get("decision"), "version": entry.get("version"), "reasons": list(entry.get("reasons") or ()), "index": entry["index"]}
    first = None if not appearances else {key: appearances[0][key] for key in ("role", "session", "step", "index", "as")}
    return {
        "appearances": appearances,
        "first_proposed_by": first,
        "proposed_for_sharing_by": shared_by,
        "kept_local": kept_local,
        "verification": {"checks": list(checks.values()), "changes_listed": changes, "claims_of_scope_checked": claims, "scope_effect": _scope_effect(list(checks.values()), changes)},
        "released": released,
    }


def later_use(item: Mapping[str, Any], *, task: str, traces: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    """Whether the runs of a later task used one piece of shared knowledge, counted from what their records show.

    ``traces``: by run, what the record shows of its skills (the driver's trace of a run: ``registered``, ``skills``
    with the counts of :func:`friday_agent.library.skill_trace`, and ``library_functions``, the control steps each
    function of the library sent). A shared skill is used when it was executed; a learned helper when it sent
    control steps. What a session read of a documentation is on no record of a run, and is told as not known.
    """
    name, kind = item["name"], item.get("kind", "skill_entry")
    told: dict[str, Any] = {"task": task, "runs": len(traces)}
    if kind == "learned_helper":
        steps = [int((trace.get("library_functions") or {}).get(name, 0)) for trace in traces.values()]
        return {**told, "runs_in_which_it_sent_control_steps": sum(1 for count in steps if count), "control_steps": sum(steps), "used": any(steps)}
    if kind != "skill_entry":
        return {**told, "used": None, "why": "what a session read of a documentation is not on the record of a run"}
    of = [(trace.get("skills") or {}).get(name) or {} for trace in traces.values()]
    registered = sum(1 for trace in traces.values() if name in (trace.get("registered") or ()))
    selected, executed, verified = (sum(int(entry.get(key, 0)) for entry in of) for key in ("selected", "executed", "verified"))
    ending = "verified" if verified else "executed_not_verified" if executed else "selected_not_executed" if selected else "not_selected" if registered else "not_registered"
    return {**told, "available_in_runs": sum(1 for entry in of if entry.get("available")), "registered_in_runs": registered, "selected": selected, "executed": executed, "verified": verified,
            "used": executed > 0, "ending": ending}


def shared_items(differences: Mapping[str, Any] | None, log: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """The pieces of shared knowledge one boundary is about: what differs in the library, and what the cycle considered.

    ``differences``: what :func:`library_differences` tells of the library before the task and after it (None when
    the library was retained as it is). A skill of the catalog and a function of the library's sources are each an
    item under their names; every other difference (the documentation, the guidance of the manifest, the layout)
    is one under its words. From ``log``: a skill a Curator considered and kept with its task, and a skill a
    candidate named that the released library does not hold.
    """
    items: list[dict[str, Any]] = []
    if differences is not None:
        for change in ("added", "withdrawn", "changed"):
            items += [{"name": name, "kind": "skill_entry", "change": change} for name in differences["catalog"][change]]
        for change in ("added", "changed", "removed"):
            items += [{"name": name, "kind": "learned_helper", "change": change} for name in differences["functions"][change]]
        told = ("a skill was added to the catalog", "a skill of the catalog was withdrawn", "an entry of the catalog was changed", "functions of the library's sources were")
        items += [{"name": words, "kind": "scope_or_documentation", "change": "differs"} for words in differences["what_differs"] if not words.startswith(told)]
    seen = {item["name"] for item in items}

    def also(name: Any, change: str) -> None:
        if isinstance(name, str) and name and name not in seen:
            seen.add(name)
            items.append({"name": name, "kind": "skill_entry", "change": change})

    for entry in log:
        if entry["step"] == "considered":
            kept = entry.get("disposition") == "keep_local"
            also(entry.get("skill") if kept else entry.get("entry") or entry.get("skill"), "considered_and_kept_local" if kept else "proposed_and_not_released")
        elif entry["step"] == "candidate":
            for item in [*(entry.get("entries") or ()), *(entry.get("scopes") or ())]:
                also(item.get("skill"), "proposed_and_not_released")
    return items


def _read_provenance(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {"boundaries": []}


def _write_provenance(path: Path, told: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    path.write_text(json.dumps(told, indent=1, sort_keys=True, ensure_ascii=False), encoding="utf-8")
    os.chmod(path, 0o600)


def record_provenance(
    path: Path | str, *, after: str, library_before: str | None, library_after: str, items: Sequence[Mapping[str, Any]], log: Sequence[Mapping[str, Any]], time: float,
) -> dict[str, Any]:
    """Add to the study's file the provenance of what one learning task proposed for the library. Done once for a boundary.

    ``items``: the pieces of shared knowledge the boundary is about, each with ``name``, ``kind`` (one of
    :data:`ABLATION_KINDS`) and ``change`` (what became of it: added, changed, withdrawn, or considered and kept
    with its task); whatever else an item carries is kept as it is (for the library a study starts with: what is on
    record of it from before the study). Each is told by :func:`provenance_of` from ``log``. A thing no hand-over of
    the cycle names, in a library that was published, is told as released in the candidate that was published.
    """
    path = Path(path)
    told = _read_provenance(path)
    if any(entry["after"] == after for entry in told["boundaries"]):
        raise ValueError(f"the provenance of the boundary after {after} is recorded already")
    published = None
    candidates = [entry for entry in log if entry["step"] == "candidate"]
    for entry in log:
        if entry["step"] == "candidate_settled" and entry.get("decision") == "publish":
            before = [candidate for candidate in candidates if candidate["index"] < entry["index"]]
            published = None if not before else {"by": before[-1]["chosen_by"], "candidate": before[-1].get("package"), "index": before[-1]["index"]}
    recorded = []
    for item in items:
        found = provenance_of(item["name"], log)
        if found["first_proposed_by"] is None and published is not None and item.get("change") not in ("considered_and_kept_local", "initial"):
            found["released_in_the_candidate_of"] = published
        recorded.append({**item, **found, "later_use": []})
    boundary_told = {
        "after": after, "library": {"before": library_before, "after": library_after}, "time": time, "items": recorded,
        "nothing_proposed_for_the_library": not recorded,
    }
    told["boundaries"].append(boundary_told)
    _write_provenance(path, told)
    return boundary_told


def add_later_use(path: Path | str, *, task: str, traces: Mapping[str, Mapping[str, Any]], library_at_the_start: str, time: float) -> dict[str, Any]:
    """Tell, of every piece of shared knowledge on record from before ``task``, whether the runs of ``task`` used it. Done once for a task."""
    path = Path(path)
    told = _read_provenance(path)
    used: list[str] = []
    count = 0
    for entry in told["boundaries"]:
        if entry["after"] == task:
            continue
        for item in entry["items"]:
            if any(use["task"] == task for use in item["later_use"]):
                raise ValueError(f"the use by {task} is told already")
            use = later_use(item, task=task, traces=traces)
            item["later_use"].append({**use, "library_at_the_start": library_at_the_start, "time": time})
            count += 1
            if use["used"]:
                used.append(item["name"])
    _write_provenance(path, told)
    return {"task": task, "items": count, "used": sorted(used)}


PAIRED = ("met_by_both", "met_by_the_sensitivity_reading_only", "met_by_the_primary_reading_only", "met_by_neither")


def paired_readings(outcomes: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    """The two registered readings of the same runs, counted as pairs: the primary outcome and handling quality.

    ``outcomes`` is, by run, what the driver reads of it: ``primary``, and of a run whose task places a thing
    ``final_placement``, ``handling_quality`` and, under ``sensitivity``, handling quality and the primary outcome by
    the second reading. A run of a task that places nothing has one reading and counts as agreeing with itself. A run
    that is not valid is counted nowhere and named. The second reading takes one effect out of the first, so a
    verdict that differs, differs by the tip rule alone; a run met by the primary reading only cannot come from the
    evaluator, and is counted and named if one is given.
    """
    counted = {run: told for run, told in outcomes.items() if told.get("valid", True) and told.get("ok") is not None}
    tables = {"primary_outcome": dict.fromkeys(PAIRED, 0), "handling_quality": dict.fromkeys(PAIRED, 0)}
    differs: dict[str, list[str]] = {"primary_outcome": [], "handling_quality": []}
    odd: list[str] = []
    placement = {"told_of": 0, "met": 0}
    for run in sorted(counted):
        told = counted[run]
        second = told.get("sensitivity") or {}
        quality = bool(told.get("handling_quality", told.get("objects_protected_throughout", told["primary"])))
        pairs = {"primary_outcome": (bool(told["primary"]), bool(second.get("primary", told["primary"]))), "handling_quality": (quality, bool(second.get("handling_quality", quality)))}
        for name, (first, other) in pairs.items():
            tables[name][PAIRED[0] if first and other else PAIRED[1] if other else PAIRED[2] if first else PAIRED[3]] += 1
            if other and not first:
                differs[name].append(run)
            if first and not other and run not in odd:
                odd.append(run)
        if "final_placement" in told:
            placement["told_of"] += 1
            placement["met"] += bool(told["final_placement"])
    return {
        "runs": len(counted),
        "not_counted": sorted(run for run in outcomes if run not in counted),
        "primary_met": tables["primary_outcome"][PAIRED[0]] + tables["primary_outcome"][PAIRED[2]],
        "sensitivity_primary_met": tables["primary_outcome"][PAIRED[0]] + tables["primary_outcome"][PAIRED[1]],
        "primary_outcome": tables["primary_outcome"],
        "handling_quality": tables["handling_quality"],
        "final_placement": placement,
        "primary_outcome_differs_by_the_tip_rule_alone": differs["primary_outcome"],
        "handling_quality_differs_by_the_tip_rule_alone": differs["handling_quality"],
        "met_by_the_primary_reading_only": odd,
    }


def library_for_the_next_task(boundaries: Sequence[Mapping[str, Any]], *, initial: str) -> str:
    """The most recently released version of the library: what the next learning task begins with."""
    return boundaries[-1]["library_version"] if boundaries else initial


def fence_tokens(*, arms: int | None, preparations_per_arm: int, allowance_tokens: int) -> int:
    """The tokens kept for the sealed comparison: every preparation of every arm at its allowance. Before the branch
    is locked (``arms`` is ``None``) it is the larger branch's."""
    return (3 if arms is None else arms) * preparations_per_arm * allowance_tokens


def conditional_session(*, formal_remaining_tokens: int, estimate_tokens: int, fence_tokens: int) -> dict[str, Any]:
    """Whether a conditional session of a learning cycle may open: only when the comparison stays paid for after it."""
    left = formal_remaining_tokens - estimate_tokens - fence_tokens
    return {"opens": True, "left_above_the_fence_tokens": left} if left >= 0 else {"opens": False, "short_by_tokens": -left}
