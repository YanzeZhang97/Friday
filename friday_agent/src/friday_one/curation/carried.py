"""A campaign that begins with another campaign's library (``library.initial`` of a campaign.json; design 8.2 of track G).

The starting library is this campaign's ``L0``: the record ``releases/L0.json`` of its store and the package ``<tag>-l0``. The
first task reads it where it would read the empty library, and the releases the campaign makes itself are ``L1``, ``L2`` and
on, as ever.

**What was observed there is provenance here.** The source campaign's store lies whole beside this campaign's,
``carried/<digest>/store``, read-only, and nothing of its ledger, its experiments, its events or its states is in this campaign's
store. The entries of the installed release, and those they rest on, are: with their ids, code, versions, contracts and
scope sentences, an empty ledger and no state on record. Whatever counts evidence reads the store, so it counts this
campaign's alone, without a filter that a reader could forget: rule V, the gates, the records a release credits to a skill
(what the planner reads), the conflicts, the counters. An entry that was verified there is ``provisional`` here until this
campaign shows it. Ids go on after the source's, so that no entry, experiment or event of the two is ever called the same.

An entry says where it comes from (``carried``: the campaign, its release, and the version, state and label there); its card
and its label say so to whoever reads the library, and the Curator's ``ledger`` shows the source's rows apart (:func:`told`).

**A library handed over as code** (``methods.library.initial.evidence: code_only``). The same release without a word of its
history: the source's store is not placed beside the campaign's, and an entry comes without its scope sentences, its earlier
versions, the unit and the runs its version came from and its source tasks (but those that are this campaign's own), and its
``carried`` names the checkpoint and holds no state, label or count. So what a reader could show is not there. What stays is
what an identity is made of or a caller needs: name, signature, contract, catalog and code, with whatever the source's roles
wrote into those. The campaign's log (the Host's) keeps the state each entry had there.

**Tasks of the source.** A library learned on a task of this campaign was given that task's solution. ``config`` refuses such a
campaign unless ``library.initial.allow_overlap`` is registered true; each such task's ``machine:open`` then says so.

**A skill over ports.** Its card tells an Actor to wire each port to a fact; the Actor's page on how to is given under
``methods.curator.skill_form: ports``. A campaign under ``closed`` that would begin with such a skill is refused, by ``config``
when the checkpoint is there to read and by ``init`` in any case.

**The code is the source's, and that is checked.** ``L0`` is released from the installed entries by the one function that cuts
every release (:func:`friday_one.curation.view.release`), which offers an entry only when its identity under this framework
is its version. An installed release that would offer another set of (entry, version) than the source's is refused.
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import shutil
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from friday_one.curation import source_copy
from friday_one.curation import store as st

EVENT = "library_installed"
OPTION = "library.initial.evidence"
SKILL_FORM = "curator.skill_form"
FIELD = "carried"
CODE_ONLY = "code_only"


def initial(campaign: Any) -> Mapping[str, Any]:
    """``library.initial`` of a campaign; empty for one that begins with the empty library."""
    raw = getattr(campaign, "raw", None) or {}
    return (raw.get("library") or {}).get("initial") or {}


def shared_tasks(tasks: Sequence[str], manifest: Mapping[str, Any]) -> list[str]:
    """Those of ``tasks`` the checkpoint's library was learned on, in their order."""
    from friday_one.curation import checkpoint

    there = set(checkpoint.tasks_of(manifest))
    return [task for task in tasks if task in there]


def _refusal(shared: Sequence[str]) -> str:
    return (f"the library of `library.initial` was learned on {', '.join(shared)} too: leave {'it' if len(shared) == 1 else 'them'} out, or register `library.initial.allow_overlap` true "
            "(such a task is then marked and counted apart from what the library does for tasks it had not seen)")


def _closed_to_ports(offered: Sequence[Mapping[str, Any]], campaign: Any) -> list[str]:
    """The refusal of a starting library that offers a skill over ports to a ``campaign`` whose Actors are not told how to take one; empty when there is none."""
    from friday_one import methods

    over_ports = [str(item["name"]) for item in offered if "ports" in ((item.get("card") or {}).get("skill") or {})]
    if not over_ports or methods.value(campaign, SKILL_FORM) != "closed":
        return []
    return [f"the library of `library.initial` offers {', '.join(over_ports)}, which a task can take only by naming one of its facts for each port, and under `methods.{SKILL_FORM}` closed "
            f"(what holds when nothing is registered) no Actor is told how: register `methods.{SKILL_FORM}` \"ports\", or begin with a library without such a skill"]


def opened(log: Any, task: str) -> dict[str, bool]:
    """What ``machine:open`` says of a task in a campaign that began with a library: whether the library had been learned on it."""
    event = next((item for item in log.read() if item.get("kind") == EVENT), None)
    return {} if event is None else {"overlaps_source": task in (event.get("overlap") or ())}


# ------------------------------------------------------------------------------------------------ at `init`
def make_l0(campaign: Any, *, by: str, tool_names: Sequence[str] | None = None) -> dict[str, Any]:
    """The starting library in the place of the empty one (the effect of the step ``C:L0``, :func:`friday_one.machine.make_l0`),
    with ``installed``: what the event :data:`EVENT` says. Done again after a kill it finds what it had made, or makes it."""
    from friday_agent import development
    from friday_agent.rehearsal import Places
    from friday_one.curation import checkpoint, view
    from friday_one.machine import pool_tool_names

    asked = initial(campaign)
    folder, digest = Path(asked["checkpoint"]), str(asked["manifest_sha256"])
    manifest = checkpoint.manifest_at(folder / checkpoint.MANIFEST, digest)
    shared, evidence = shared_tasks(campaign.tasks, manifest), campaign.method(OPTION)
    if shared and asked.get("allow_overlap") is not True:
        raise ValueError(_refusal(shared))
    place = checkpoint.install_store(folder, campaign.dir, place=evidence != CODE_ONLY)["store"]
    source = st.Store(place)
    record = next((item for item in source.releases() if item["label"] == manifest["library"]), None)
    if record is None or not record["offered"]:
        raise ValueError(f"the checkpoint's release {manifest['library']} offers nothing: a campaign that begins with it begins with the empty library, and says so by naming none")
    if refused := _closed_to_ports(record["offered"], campaign):
        raise ValueError(refused[0])
    names = list(tool_names) if tool_names is not None else pool_tool_names(campaign.pool)
    where = Places(root=Path(campaign.run_root), config=Path(campaign.dir) / "no-login")
    label, root = f"{campaign.tag}-l0", where.host_only / "library"
    package, target = where.host_only / "dev" / "packages" / label, Path(campaign.store_dir)
    origin = {"campaign": manifest["campaign"]["name"], "tag": manifest["campaign"]["tag"], "manifest_sha256": digest, "release": record["label"], "evidence": evidence,
              "store": None if evidence == CODE_ONLY else str(place.relative_to(Path(campaign.dir)))}
    done = []
    if not (target / "releases" / "L0.json").is_file():
        making = Path(campaign.dir) / ".installing"
        shutil.rmtree(making, ignore_errors=True)
        store = _seed(source, making / "store", record, origin, campaign.tasks)
        made = _release(store, making, campaign)
        _the_same_offer(record, made)
        if (root / "L0").exists():  # an earlier attempt of this step had come this far
            if _files(root / "L0" / "package") != _files(making / "library" / "L0" / "package"):
                raise ValueError(f"{root / 'L0'} holds another library than the one installed")
        else:
            root.mkdir(parents=True, exist_ok=True)
            os.rename(making / "library" / "L0", root / "L0")
        done.append("L0")
        if target.exists():
            target.rmdir()  # made empty by the initialization; anything in it is not ours to replace
        os.rename(making / "store", target)
        shutil.rmtree(making)
    if not package.exists():
        development.register_package(where, label, view.LibraryView.of(st.Store(target), root, 0).package_dir, by=by,
                                     note=f"the library the campaign starts with: release {record['label']} of a checkpoint (friday_one.curation.carried)", tool_names=names)
        done.append("package")
    store = st.Store(target)
    state = {item["entry"]: item["state"] for item in store.releases()[0]["offered"]}
    installed = {"release": "L0", "evidence": evidence, "checkpoint": str(folder), "manifest_sha256": digest,
                 "source": {"campaign": origin["campaign"], "tag": origin["tag"], "after": manifest["after"], "release": record["label"], "code_hash": manifest["framework"]["code_hash"],
                            "tasks": checkpoint.tasks_of(manifest)},
                 "overlap": shared, "allow_overlap": asked.get("allow_overlap") is True,
                 "entries": [{"entry": item["entry"], "name": item["name"], "version": item["version"], "state_there": item["state"], "state": state[item["entry"]]} for item in record["offered"]],
                 "offered": len(state)}
    return {"label": label, "library_root": str(root), "package": str(package), "done": done, "tool_names": names, "installed": installed}


def _files(folder: Path) -> dict[str, str]:
    return {path.relative_to(folder).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest() for path in sorted(folder.rglob("*")) if path.is_file()}


def _seed(source: st.Store, into: Path, record: Mapping[str, Any], origin: Mapping[str, Any], tasks: Sequence[str]) -> st.Store:
    """A new store with the entries of ``record`` and those they rest on, and nothing that was observed of them; under
    :data:`CODE_ONLY` nothing that says so either (:func:`_as_code`)."""
    offered = {item["entry"]: item for item in record["offered"]}
    wanted, waiting, bare = {}, list(offered), origin["evidence"] == CODE_ONLY
    while waiting:
        eid = waiting.pop()
        if eid not in wanted:
            wanted[eid] = source.entry(eid)
            held = [item for item in wanted[eid]["versions"] if not (bare and eid in offered) or item["version"] == offered[eid]["version"]]  # as code, no earlier version comes
            waiting += [other for item in held for other in item.get("depends_on") or ()]
    now = st._now()
    for eid in sorted(wanted):
        entry, offer = copy.deepcopy(wanted[eid]), offered.get(eid)
        rows = source.rows(eid)
        mine = {"round": st.ROUND_HOST, "at": now}  # written by the Host outside any round
        entry[FIELD] = {**origin, "version": None if offer is None else offer["version"], "state": (offer or entry.get("state") or {}).get("state"),
                        "label": None if offer is None else offer["label"], "rows": len(rows), "source_created_in": entry.get("created_in"), "before": entry.get(FIELD)}
        for item in entry["versions"]:
            item.update(added_in=mine["round"], added_at=mine["at"])
            if offer is not None and item["version"] == offer["version"]:
                item.update(status_there=item["status"], status="published", published_at=mine["at"], published_by="host", superseded_by=None)
            elif offer is not None and item["status"] in ("draft", "published"):  # not what the release offers: kept, and never read as the entry's newest code
                item.update(status_there=item["status"], status="superseded", superseded_by=offer["version"])
        entry["scope"] = [{**item, "shown_there": item["type"] != "stated", "rows": [], "type": "stated", "narrows": None, "added_in": mine["round"], "added_at": mine["at"]}
                          for item in source.scope(eid, version=None if offer is None else offer["version"])]
        for item in entry["scope"]:
            item.pop("shown_rows", None)
        if entry.get("withdrawn"):
            entry["withdrawn"] = {**entry["withdrawn"], "round": mine["round"]}
        entry.update(state=None, state_history=[], copies=[], hypothesis=None, created_in=mine["round"], created_at=mine["at"],
                     contract_history=[{"contract": dict(entry["contract"]), "set_in": mine["round"], "set_at": mine["at"], "by": "host", "why": "carried with the entry"}] if entry["contract"] else [])
        if bare:
            _as_code(entry, None if offer is None else offer["version"], origin, tasks)
        st._write_json(into / "entries" / f"{eid}.json", entry)
        for item in entry["versions"]:
            code = Path("code") / "versions" / f"{item['version']}.json"
            if (source.dir / code).is_file():
                (into / code).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source.dir / code, into / code)
                if bare:  # where it was lifted is no part of the code
                    kept = json.loads((into / code).read_text(encoding="utf-8"))
                    st._write_json(into / code, {**kept, "lifted_from": _own(kept.get("lifted_from"), tasks)})
    after = dict(source._meta()["next"])  # noqa: SLF001
    st._write_json(into / "meta.json", {"tasks": [], "next": after, "after": after})
    store = st.Store(into)
    store._log("install_library", "host", {**origin, "entries": len(wanted)})  # noqa: SLF001
    return store


def _own(unit: str | None, tasks: Sequence[str]) -> str | None:
    """A unit's name (``<task>:<unit>``) if its task is one of ``tasks``: a copy into its own source program is compared by it."""
    return unit if unit and unit.rpartition(":")[0] in tasks else None


def _as_code(entry: dict[str, Any], offered: str | None, origin: Mapping[str, Any], tasks: Sequence[str]) -> None:
    """The entry as code: one version, first of its line, without where it came from; no scope sentence; no source task but one
    of this campaign's own (which its own rows are read by); of the checkpoint its name alone."""
    told = next((item for item in reversed(entry["versions"]) if item["version"] == offered), entry["versions"][-1] if entry["versions"] else None)
    if told is not None:
        lifted = _own((told.get("from") or {}).get("lifted_from"), tasks)
        told = {**told, "ordinal": 1, "from": {"lifted_from": lifted} if lifted else {}, "inherits": None, "superseded_by": None}
        told.pop("status_there", None)
    entry.update(versions=[told] if told is not None else [], scope=[], source_tasks=[task for task in entry.get("source_tasks") or () if task in tasks])
    entry[FIELD] = {**origin, "version": offered}
    if entry.get("withdrawn"):
        entry["withdrawn"] = {**entry["withdrawn"], "why": "not in the library the campaign began with"}


def _release(store: st.Store, making: Path, campaign: Any) -> dict[str, Any]:
    from friday_one import submissions
    from friday_one.curation import units, view
    from friday_one.curation.lift import CodeStore, Workshop

    try:
        kit = submissions.kit_names(submissions.kit_dir_of(campaign))
    except ValueError:  # as the curation's round (stage_curate.Round)
        kit = ()
    workshop = Workshop(making / "scratch", tool_names=sorted(units.tool_names()), kit_names=kit)
    return view.release(store, 0, code=CodeStore(store.dir / "code"), workshop=workshop, root=making / "library", summary=campaign.method("library.retrieval") == view.STRUCTURED)


def _the_same_offer(record: Mapping[str, Any], made: Mapping[str, Any]) -> None:
    there, here = ({(item["entry"], item["version"]) for item in told["offered"]} for told in (record, made))
    if there != here:
        why = {item["entry"]: item["why"] for item in made.get("not_offered") or ()}
        said = [f"{eid} is not offered here ({why.get(eid, 'it derives as no entry to offer')})" for eid, _version in sorted(there - here)] + [f"{eid} was not offered there" for eid, _version in sorted(here - there)]
        raise ValueError("the installed release would not be the source's: " + "; ".join(said))


# ------------------------------------------------------------------------------------------------ what a reader is told
def _history(holder: Mapping[str, Any]) -> Mapping[str, Any] | None:
    """The ``carried`` field of an entry or a card when its history came with it, else None (:data:`CODE_ONLY`; an entry of this campaign)."""
    told = holder.get(FIELD)
    return told if told and told.get("evidence") != CODE_ONLY else None


def words(entry: Mapping[str, Any], version: str | None) -> str:
    """What the Host's label of a carried entry adds: the campaign it comes from and what its label was there."""
    told = _history(entry)
    if not told:
        return ""
    if version != told.get("version") or not told.get("label"):
        return f" · an earlier version carried from campaign {told['campaign']}"
    kept = str(told["label"]).split(" · ")
    # What the version does not take is said with it wherever it goes (:mod:`friday_one.curation.source_copy`).
    return f" · carried from campaign {told['campaign']}, where it was: " + " · ".join([*kept[:2], *(text for text in kept[2:] if text == source_copy.WORDS)])


def line(card: Mapping[str, Any]) -> str | None:
    """The line of a carried entry's card."""
    told = _history(card)
    if not told:
        return None
    return f"observed in campaign {told['campaign']} (its release {told['release']}), before this one, and counted for nothing here: {told['label'] or 'an earlier version'}"


def on_card(entry: Mapping[str, Any]) -> dict[str, Any]:
    told = _history(entry)
    return {FIELD: {key: told[key] for key in ("campaign", "release", "version", "state", "label")}} if told else {}


def told(store: st.Store, entry: Mapping[str, Any], *, version: str | None = None, claim: str | None = None, task: str | None = None, page: Any = None) -> dict[str, Any]:
    """The source campaign's rows and counters of a carried entry, for the Curator's ``ledger``: ``{"carried": {...}}``, or
    nothing for an entry this campaign made. A row is named with the source's tag before its id, since a row of this campaign may have
    the same number: a sentence that cites one is refused, as any row the store does not have. The held-back starts of its gates are
    counted and not named, as this campaign's are."""
    from friday_one.curation.tools import _page

    origin = _history(entry)
    if not origin:
        return {}
    place = Path(store.dir).parent / origin["store"]
    said = {key: origin[key] for key in ("campaign", "release", "version", "state", "label")}
    if not (place / "meta.json").is_file():
        return {FIELD: {**said, "rows": [], "note": "the source campaign's store is not beside this one"}}
    source = st.Store(place)
    hidden = {str(run.get("run")) for item in source.experiments() for run in item.get("runs") or () if run.get("set") == "confirmation"}
    marks, shown, held_back = source.marks(), [], 0
    for row in source.rows(entry["id"], version, claim=claim, task=task):
        if row.get("set") == "confirmation" or row["run"] in hidden:
            held_back += 1
            continue
        shown.append({"id": f"{origin['tag']}:{row['id']}", "version": str(row["version"])[:12], "claim": row["claim"], "task": row["task"], "program_role": row["program_role"],
                      "polarity": source.effective_polarity(row, marks), "grade": row["grade"], "set": row.get("set"), "experiment": row.get("experiment")})
    rows, paging = _page(shown, page)
    counters = [{"version": key[1][:12], "claim": key[2], "task": key[3], "grade": key[4], "role_class": key[5], **{name: value[name] for name in ("n+", "n-", "n0")}, "starts": len(value["starts"])}
                for key, value in source.counters().items() if key[0] == entry["id"] and (version is None or key[1] == version)]
    return {FIELD: {**said, "note": NOTE, "counters": counters, "rows": rows, **paging, "held_back_rows": held_back}}


NOTE = "Observed in the campaign this entry comes from, before this one. None of it counts here: no state, no gate and no release of this campaign reads it, and its runs cannot be opened here."
_NAME = re.compile(r"[0-9a-f]{64}")


def problems(section: Any, tasks: Any = (), campaign: Any = None) -> list[str]:
    """What keeps the ``library`` section of a campaign.json from naming a starting library for ``tasks``. The tasks are compared
    with the source's, and what its release offers with the options of ``campaign`` (the raw campaign.json), when the checkpoint
    named is there to read; ``init`` reads it whatever happens (:func:`make_l0`). Nothing is written to the checkpoint."""
    from friday_one.curation import checkpoint

    if not isinstance(section, Mapping) or set(section) - {"initial"}:
        return ["`library` is an object with one field, `initial`: the checkpoint whose library the campaign begins with"]
    told = section.get("initial")
    if told is None:
        return []
    if not isinstance(told, Mapping) or set(told) - {"allow_overlap"} != {"checkpoint", "manifest_sha256"}:
        return [f"`library.initial` holds `checkpoint`, `manifest_sha256` and, when it is so, `allow_overlap`; nothing else (what its evidence counts as is the option `methods.{OPTION}`)"]
    found = []
    if type(told.get("allow_overlap", False)) is not bool:
        found.append("`library.initial.allow_overlap` is true or false: whether a task the library was learned on may be a task of this campaign")
    if not isinstance(told["checkpoint"], str) or not Path(told["checkpoint"]).is_absolute():
        found.append("`library.initial.checkpoint` is the absolute path of a checkpoint (friday_one.curation.checkpoint)")
    if not _NAME.fullmatch(str(told["manifest_sha256"])):
        found.append("`library.initial.manifest_sha256` is the SHA-256 of the checkpoint's manifest.json")
    if found:
        return found
    folder = Path(told["checkpoint"])
    try:
        manifest = checkpoint.manifest_at(folder / checkpoint.MANIFEST, told["manifest_sha256"])
    except ValueError:
        return found
    if not told.get("allow_overlap"):
        shared = shared_tasks([task for task in tasks if isinstance(task, str)] if isinstance(tasks, list) else [], manifest)
        found += [_refusal(shared)] if shared else []
    try:  # the record of the release alone: opening the store (`st.Store`) would make its folder where there is none
        offered = json.loads((folder / "store" / "releases" / f"{manifest['library']}.json").read_text(encoding="utf-8"))["offered"]
    except (OSError, ValueError, KeyError):
        return found
    return found + _closed_to_ports(offered, campaign)
