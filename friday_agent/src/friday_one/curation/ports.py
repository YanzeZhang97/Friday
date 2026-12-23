"""The machine's port for bundles (``machine.Ports.bundles``): relink a final program against a library version, and
tell where the functions of a final program come from (design §6 and §11).

``Bundles(campaign)`` gives the calls the machine makes:

``relink(bundle, library) -> bundle``
    The task's final frozen program (``session_dir``, ``label``, ``bundle_hash``) linked against library version
    ``library`` (``"L<n>"``, the package ``<tag>-l<n>`` the curate stage registered, ``<tag>-l0`` for the empty one),
    frozen as a bundle of its own: a development session written beside the Actor's with the same program, monitor and
    declaration and today's ``handover.json`` naming that package, frozen with the plan of the task's formal runs. The
    one thing that may differ is the evidence of the program's own skills: what a library change made another claim is
    no longer credited in the declaration, and is kept in the session's ``forms.json`` (:mod:`.relink`). The bundle is
    given back unchanged when its program takes nothing from the library it was linked against
    (``friday_agent.library.may_take``) or already links that version. The label is made of the bundle and the library,
    so relinking again is the same bundle. Under ``library.handed: pinned`` it is given back unchanged too when nothing it
    takes changed but the numbers of a shared skill's evidence: what is run is then what was verified (:mod:`.relink`).

``fit(bundle, linked, library, refused=None)``, ``adopted(bundle)``
    For the record, never a decision: whether the program still fits the library it was linked with, and whether it is
    the Actor's program or a copy the Host made for the curation.

``sources(bundle) -> {"program", "kit", "library", "operator_kit", "learned_library", "task_own"}``
    What :func:`friday_one.provenance.of_program` reads (``program``: the program as it ran, the kit's part and the
    Actor's; ``kit``: kit function name -> SHA-256 of its source; ``library``: function name -> ``{entry, version,
    label, source}`` for what the program takes from the package it is linked against, and what that reaches), and the
    same told by origin: ``operator_kit`` (the kit's functions), ``learned_library`` (``{entry, version, label}`` of each
    entry the program takes), ``task_own`` (the functions of the Actor's own part).

Nothing here starts an episode; a freeze needs the Host's simulator when no ``hasher`` is given (as the Actor's does).
"""

from __future__ import annotations

import ast
import hashlib
import json
import os
import re
import shutil
import tempfile
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

from friday_one import methods

PROGRAM_FILES = ("program.py", "skill_model.json", "monitor.py", "monitor_spec.json")
COPY_LABEL = "cur"  # how the curation labels the copies and originals it freezes for a gate (``stage_curate.Bundler``)
_COPY = re.compile(COPY_LABEL + r"[0-9a-f]{24}")
LEDGER_CAMPAIGN = "ledger-campaign.yaml"  # the runner's campaign file of a 1.0 campaign (``friday_one.__main__.LEDGER_CAMPAIGN``)


# ================================================================================================ shared with the stage
def private_file(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(data)


def package_label(campaign: Any, library: str) -> str:
    """The package a library version ``L<n>`` is handed to a session as: ``<tag>-l<n>`` (L0 by ``machine.make_l0``, each
    release by the curation)."""
    matched = re.fullmatch(r"L(\d+)", str(library))
    if not matched:
        raise ValueError(f"`{library}` is not a library version (L<n>)")
    tag = re.sub(r"[^a-z0-9-]+", "-", str(getattr(campaign, "tag", "") or "f1").lower()).strip("-") or "f1"
    return f"{tag}-l{int(matched.group(1))}"


def registered(where: Any, label: str) -> dict[str, Any]:
    """The package ``label`` as a hand-over names it (``development.register_package`` wrote its registration)."""
    told = json.loads((where.host_only / "dev" / "packages" / label / "registration.json").read_text(encoding="utf-8"))
    return {"label": label, "name": told.get("name"), "manifest_sha256": told["manifest_sha256"], "model_entries_sha256": told.get("model_entries_sha256"),
            "shared": told.get("shared_skills") or []}


def write_session(where: Any, label: str, files: Mapping[str, bytes], handover: Mapping[str, Any], *, forms: Mapping[str, Any] | None = None) -> Path:
    """A development session ``host_only/dev/<label>`` with ``actor_out/<files>``, ``handover.json`` and ``forms.json``
    (``forms``; a curation copy's when None), written whole or not at all (a session already there is kept: its label is
    made of its content)."""
    session = where.host_only / "dev" / label
    if session.is_dir():
        return session
    session.parent.mkdir(parents=True, exist_ok=True)
    temporary = Path(tempfile.mkdtemp(prefix=f".{label}-", dir=session.parent))
    try:
        for name, data in files.items():
            private_file(temporary / "actor_out" / name, data)
        private_file(temporary / "handover.json", (json.dumps(dict(handover), indent=1, sort_keys=True, default=str) + "\n").encode("utf-8"))
        told = {"label": label, "made_by": "curation", "filled": {}} if forms is None else {"label": label, **forms}
        private_file(temporary / "forms.json", (json.dumps(told, indent=1) + "\n").encode("utf-8"))
        os.rename(temporary, session)
    except BaseException:
        shutil.rmtree(temporary, ignore_errors=True)
        raise
    return session


def call_freeze(freeze: Callable[..., Mapping[str, Any]], session: Path, label: str, task: str | None) -> Mapping[str, Any]:
    """``freeze(session, label, task=task)`` when the freezer takes the task (its plan is the task's), else ``freeze(session, label)``."""
    import inspect

    try:
        parameters = inspect.signature(freeze).parameters
        takes = "task" in parameters or any(item.kind is inspect.Parameter.VAR_KEYWORD for item in parameters.values())
    except (TypeError, ValueError):
        takes = False
    return freeze(session, label, task=task) if takes else freeze(session, label)


class TaskFreezer:
    """``(session_dir, label, task=) -> frozen record``: ``tools_actor.freezer_of`` with the plan of ``task``'s formal runs
    (``wiring.plan_of_task``) and the runner's campaign file, as the Actor's submissions are frozen."""

    def __init__(self, run_root: Path | str, runner_campaign: Mapping[str, Any], *, plan_of_task: Callable[[str], str] | None = None,
                 hasher: Callable[[Any], str] | None = None, note: str = "a program the Host runs for the curation (friday_one.curation)",
                 motion_checks: Mapping[str, str] | None = None) -> None:
        self.run_root, self.runner_campaign, self.hasher, self.note, self.motion_checks = Path(run_root), runner_campaign, hasher, note, motion_checks
        if plan_of_task is None:
            from friday_one import wiring

            plan_of_task = wiring.plan_of_task
        self.plan_of_task = plan_of_task
        self._by_plan: dict[str, Any] = {}

    def __call__(self, session_dir: Path, label: str, task: str | None = None) -> dict[str, Any]:
        from friday_one import tools_actor

        if task is None:
            raise ValueError("a curation bundle is frozen with the plan of its task: name the task")
        plan = self.plan_of_task(task)
        if plan not in self._by_plan:
            self._by_plan[plan] = tools_actor.freezer_of(self.run_root, self.runner_campaign, plan, hasher=self.hasher, motion_checks=self.motion_checks)
        return self._by_plan[plan](Path(session_dir), label, note=self.note)


def default_freezer(campaign: Any, *, hasher: Callable[[Any], str] | None = None) -> TaskFreezer | None:
    """The campaign's freezer, or None when the campaign has no runner's campaign file (it was not initialized)."""
    path = Path(campaign.dir) / LEDGER_CAMPAIGN
    if not path.is_file():
        return None
    from friday_agent.campaign import load_campaign
    from friday_one.methods import motion

    return TaskFreezer(campaign.run_root, load_campaign(path), hasher=hasher, motion_checks=motion.checks_of(campaign))


# ================================================================================================ the port
_ENVIRONMENT = ("framework_version", "friday_one")  # what a hand-over names of the framework (``forms.ENVIRONMENT``)


def _environment_now() -> dict[str, Any]:
    from friday_one import forms

    return dict(forms.ENVIRONMENT)


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _segments(text: str) -> dict[str, str]:
    """Top-level functions and classes of ``text``, by name, with their source."""
    found: dict[str, str] = {}
    for node in ast.parse(text).body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            found[node.name] = ast.get_source_segment(text, node) or ast.unparse(node)
    return found


def episodes_freezer(episodes: Any) -> TaskFreezer | None:
    """The freezer of the programs the given episodes run, as the Actor's submissions are frozen
    (``stage_develop._freezer``): the run root, the runner's campaign file, the episodes' plan of each task and the
    runner's own bundle hash when it has one (the stand-in runner). None when the episodes name no runner's campaign."""
    inner = getattr(episodes, "inner", episodes)
    runner = getattr(inner, "runner", None)
    mapping = getattr(runner, "campaign", None)
    if not isinstance(mapping, Mapping):
        file = getattr(runner, "campaign_file", None)
        if file is None:
            return None
        from friday_agent.campaign import load_campaign

        mapping = load_campaign(Path(file))
    plan_of_task = getattr(inner, "plan_of_task", None)
    return TaskFreezer(inner.run_root, mapping, plan_of_task=plan_of_task if callable(plan_of_task) else None, hasher=getattr(runner, "hasher", None),
                       motion_checks=getattr(runner, "motion_checks", None))


class Bundles:
    """``relink`` and ``sources`` of one campaign (see the module's text)."""

    def __init__(self, campaign: Any, *, store: Any = None, freeze: Callable[..., Mapping[str, Any]] | None = None, places: Any = None) -> None:
        from friday_agent.rehearsal import Places

        self.campaign = campaign
        self._store = store
        self.where = places if places is not None else Places(root=Path(campaign.run_root), config=Path(campaign.dir) / "config-not-used")
        self.freeze = freeze if freeze is not None else default_freezer(campaign)
        self.tag = re.sub(r"[^a-z0-9-]+", "-", str(getattr(campaign, "tag", "") or "f1").lower()).strip("-") or "f1"

    @classmethod
    def of(cls, campaign: Any, **options: Any) -> Bundles:
        return cls(campaign, **options)

    @property
    def store(self) -> Any:
        if self._store is None:
            from friday_one.curation.store import Store

            self._store = Store(self.campaign.store_dir)
        return self._store

    # ---------------------------------------------------------------------------------- reading a bundle
    @staticmethod
    def _session(bundle: Mapping[str, Any]) -> Path:
        return Path(bundle["session_dir"])

    def _handover(self, bundle: Mapping[str, Any]) -> dict[str, Any]:
        path = self._session(bundle) / "handover.json"
        return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}

    def package_of(self, bundle: Mapping[str, Any]) -> tuple[str | None, Path | None]:
        """The label and directory of the package the bundle's hand-over names (``None, None`` for none)."""
        label = (self._handover(bundle).get("package") or {}).get("label")
        if not label:
            return None, None
        return str(label), self.where.host_only / "dev" / "packages" / str(label)

    def _text(self, bundle: Mapping[str, Any], name: str) -> str | None:
        path = self._session(bundle) / "actor_out" / name
        return path.read_text(encoding="utf-8") if path.is_file() else None

    def taken(self, bundle: Mapping[str, Any]) -> dict[str, str]:
        """What the bundle's program takes from the package it is linked against (``library.may_take``)."""
        from friday_agent import library as library_code

        _label, package = self.package_of(bundle)
        program = self._text(bundle, "program.py")
        if package is None or program is None or not package.is_dir():
            return {}
        declaration = self._text(bundle, "skill_model.json")
        return dict(library_code.may_take(package, program, json.loads(declaration) if declaration else None))

    def task_of(self, bundle: Mapping[str, Any]) -> str | None:
        """The task whose final program the bundle is: the curate stage's record of the finals, then the hand-over."""
        finals_path = Path(self.store.dir) / "curation" / "finals.json"
        finals = json.loads(finals_path.read_text(encoding="utf-8")) if finals_path.is_file() else {}
        for task, told in finals.items():
            if told.get("bundle_hash") == bundle.get("bundle_hash") or told.get("session_dir") == str(bundle.get("session_dir")):
                return task
        handover = self._handover(bundle)
        of = (handover.get("submission") or {}).get("of") or (handover.get("extra") or {}).get("of") or handover.get("of")
        return str(of) if of else None

    def library_label(self, library: str) -> str:
        return package_label(self.campaign, library)

    # ---------------------------------------------------------------------------------- relink
    def relink(self, bundle: Mapping[str, Any], library: str | None, *, again: bool = False) -> dict[str, Any]:
        """The bundle linked with ``library``: itself when it takes nothing from the library or is linked with that one, or when
        ``library.handed`` is ``pinned`` and nothing it takes changed (:meth:`_as_adopted`), else a new session with the same
        program, frozen before any run. The evidence its declaration carries is what belongs to the program as it is linked now
        (:func:`friday_one.curation.relink.evidence`); the rest is kept in the new session's ``forms.json``, not credited.
        ``ValueError`` when the framework refuses the linked program. ``again``: a new bundle in every case, whatever the option
        says, frozen under the framework that runs now (:mod:`friday_one.stage_given`)."""
        from friday_one.curation import relink

        bundle = dict(bundle)
        if library is None:
            return bundle
        label, package_dir = self.package_of(bundle)
        target = self.library_label(library)
        if not again and (label == target or not self.taken(bundle) or self._as_adopted(bundle, target)):
            return bundle
        if self.freeze is None:
            raise ValueError("no freezer is given: the campaign has no runner's campaign file")
        package = registered(self.where, target)
        session = self._session(bundle)
        # "claims": the evidence is the linked program's own. A session of 1.0's relink (the declaration as it was) has another label.
        named = [bundle.get("bundle_hash"), bundle.get("label"), target, "claims", *(["again", _environment_now()] if again else [])]
        new_label = f"rl{_sha(json.dumps(named))[:24]}"
        authored = self._handover(bundle)
        declaration, claims = relink.evidence(session, package_dir, self.where.host_only / "dev" / "packages" / target, scheme=methods.value(self.campaign, "evidence.identity_scheme"))
        environment = {key: authored.get(key) for key in _ENVIRONMENT if key in authored}
        handover = {**authored, "label": new_label, "package": package, **_environment_now(),
                    "relinked": {"from": bundle.get("label"), "bundle_hash": bundle.get("bundle_hash"), "library": library, "from_package": label, "handed_over_under": environment}}
        files = {name: (session / "actor_out" / name).read_bytes() for name in PROGRAM_FILES if (session / "actor_out" / name).is_file()}
        if declaration is not None:
            files["skill_model.json"] = declaration
        written = write_session(self.where, new_label, files, handover, forms={"made_by": "relink", "filled": {}, "relinked_from": bundle.get("label"), "claims": claims})
        frozen = call_freeze(self.freeze, written, new_label, (bundle.get("task") if again else None) or self.task_of(bundle))
        return {"session_dir": str(written), "label": new_label, "bundle_hash": frozen.get("bundle_hash"), "relinked_from": bundle.get("bundle_hash"), "library": library}

    def _pinned(self) -> bool:
        from friday_one import methods
        from friday_one.curation import relink

        return methods.value(self.campaign, relink.HANDED) == relink.PINNED

    def _as_adopted(self, bundle: Mapping[str, Any], target: str) -> bool:
        """``library.handed: pinned``: whether the adopted bundle itself is what runs in the place of one linked with ``target``.
        A program is linked anew only where the static check does not say ``unchanged``, a check that cannot read it among them
        (the record then says so), or where a name it does not write out could reach what the check did not see."""
        from friday_one.curation import relink

        if not self._pinned():
            return False
        packages = self.where.host_only / "dev" / "packages"
        try:
            told = relink.check(self._text(bundle, "program.py") or "", self._text(bundle, "skill_model.json"), packages / str(self.package_of(bundle)[0]), packages / target)
        except (SyntaxError, ValueError, KeyError, TypeError):
            return False
        return relink.stands(told)

    def fit(self, bundle: Mapping[str, Any], linked: Mapping[str, Any] | None, library: str | None, *, refused: str | None = None) -> dict[str, Any]:
        """The compatibility record of ``bundle`` with ``library`` (:func:`friday_one.curation.relink.check`): ``linked`` is what
        :meth:`relink` gave, or None when it was ``refused``. A static reading for the record; it decides nothing. Under
        ``library.handed: pinned`` it holds ``handed`` too: which bundle ran, and each number that moved (:func:`.relink.handed`)."""
        from friday_one.curation import relink

        label, package_dir = self.package_of(bundle)
        target = None if library is None else self.library_label(library)
        base = {"authored_package": label, "final_package": target, "relinked": linked is not None and self._session(linked) != self._session(bundle)}
        program = self._text(bundle, "program.py")
        if target is None or package_dir is None or program is None or not self.taken(bundle):
            return {**base, "verdict": relink.UNCHANGED, "why": "the program takes nothing from the library", "findings": [], "changed": [], "taken": [], "collisions": [], "evidence": None}
        refusals = [refused] if refused is not None else []
        if linked is not None and base["relinked"]:
            before = set(self._refusals(bundle))
            refusals += [text for text in self._refusals(linked) if text not in before]
        told = relink.check(program, self._text(bundle, "skill_model.json"), package_dir, self.where.host_only / "dev" / "packages" / target, owners_then=self._owners(label),
                            owners_now=self._owners(target), withdrawn=self._withdrawn(), refusals=refusals)
        claims = None if linked is None or not base["relinked"] else (json.loads((self._session(linked) / "forms.json").read_text(encoding="utf-8")).get("claims") or {})
        beside = {}
        if self._pinned():
            ran = None if linked is None else relink.LINKED_ANEW if base["relinked"] else relink.AS_ADOPTED
            beside["handed"] = relink.handed(self._text(bundle, "skill_model.json"), package_dir, self.where.host_only / "dev" / "packages" / target, ran=ran,
                                             owners={**self._owners(label), **self._owners(target)})
        return {**base, **told, "evidence": None if claims is None else relink.claims_told(claims), **beside}

    def adopted(self, bundle: Mapping[str, Any]) -> dict[str, Any]:
        """Whose program a final bundle is: the Actor's, or a copy the Host made for the curation (``controlled_copy``: by its
        hand-over, by the label the curation gives a copy, or byte for byte the program of one)."""
        made_by = (self._handover(bundle).get("submission") or {}).get("made_by")
        program = self._text(bundle, "program.py")
        dev, same = self.where.host_only / "dev", []
        if program is not None:
            for path in sorted(dev.glob(f"{COPY_LABEL}*/actor_out/program.py")):
                if path.parent.parent.name != self._session(bundle).name and path.read_text(encoding="utf-8") == program and (self._made_by(path.parent.parent) == "curation"):
                    same.append(path.parent.parent.name)
        label = str(bundle.get("label") or "")
        return {"made_by": made_by or "actor", "controlled_copy": made_by == "curation" or bool(_COPY.fullmatch(label)), "same_program_as_copies": same}

    @staticmethod
    def _made_by(session: Path) -> str | None:
        return (json.loads((session / "handover.json").read_text(encoding="utf-8")).get("submission") or {}).get("made_by")

    def _withdrawn(self) -> dict[str, str]:
        return {entry["id"]: str(entry["withdrawn"].get("why") or "") for entry in self.store.entries() if entry.get("withdrawn")}

    def _refusals(self, bundle: Mapping[str, Any]) -> list[str]:
        """The framework's static refusals of a session (``submissions._today``, those a submission is checked by)."""
        from friday_one import submissions

        scratch = Path(tempfile.mkdtemp(prefix="fit-"))
        try:
            return submissions._today(self.where, self._session(bundle).name, list(self._handover(bundle).get("tool_names") or ()), submissions._check_plan_seed(scratch))
        except Exception as error:  # noqa: BLE001 - a session the framework cannot read is told as such; the check decides nothing
            return [f"{type(error).__name__}: {error}"]
        finally:
            shutil.rmtree(scratch, ignore_errors=True)

    # ---------------------------------------------------------------------------------- sources
    def _owners(self, label: str | None) -> dict[str, dict[str, Any]]:
        """Function name -> ``{entry, version, label}`` of the release a package ``<tag>-l<n>`` is."""
        matched = re.fullmatch(rf"{re.escape(self.tag)}-l(\d+)", str(label or ""))
        if not matched:
            return {}
        from friday_one.curation.lift import CodeStore

        release = next((item for item in self.store.releases() if int(item["n"]) == int(matched.group(1))), None)
        if release is None:
            return {}
        code = CodeStore(Path(self.store.dir) / "code")
        owners: dict[str, dict[str, Any]] = {}
        for item in release.get("offered") or ():
            told = {"entry": item.get("entry"), "version": item.get("version"), "label": item.get("label")}
            names = {str(item.get("name"))}
            if item.get("version") and code.has_draft(item["version"]):
                names |= set(code.draft(item["version"]).bound())
            record = self.store.version(item["entry"], item["version"]) if item.get("entry") and item.get("version") else None
            names |= set((record or {}).get("functions") or {})
            for name in names:
                owners.setdefault(name, told)
        return owners

    def sources(self, bundle: Mapping[str, Any]) -> dict[str, Any]:
        from friday_agent import library as library_code
        from friday_one import submissions
        from friday_one.curation.lift import library_source

        program = self._text(bundle, "program.py") or ""
        try:
            kit = {item["name"]: _sha(item["source"]) for item in submissions.kit_functions(submissions.kit_dir_of(self.campaign))}
        except ValueError:  # the kit's files are not the ones digested: each kit function is named by its own source
            kit = {}
        parts = submissions.program_parts(program)
        own_starts = [start for start, name in parts if name == submissions.PROGRAM]
        operator_kit, task_own = [], []
        for node in ast.parse(program).body if program.strip() else ():
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                in_own = bool(own_starts) and node.lineno >= own_starts[-1] or len(parts) == 1
                (task_own if in_own else operator_kit).append(node.name)
        label, package = self.package_of(bundle)
        library: dict[str, dict[str, Any]] = {}
        code = None if package is None else library_source(package)
        if package is not None and code is not None:
            names: set[str] = set()
            for name in self.taken(bundle):
                names.add(name)
                try:
                    names |= set(library_code.reaches(package, name))
                except KeyError:
                    continue
            texts = _segments(code)
            owners = self._owners(label)
            for name in sorted(names):
                if name in texts:
                    owner = owners.get(name) or {}
                    library[name] = {"entry": owner.get("entry"), "version": owner.get("version"), "label": owner.get("label"), "source": texts[name], "package": label}
        learned: list[dict[str, Any]] = []
        for item in library.values():
            told = {"entry": item["entry"], "version": item["version"], "label": item["label"]}
            if item["entry"] is not None and told not in learned:
                learned.append(told)
        return {"program": program, "kit": kit, "library": library, "operator_kit": operator_kit, "learned_library": learned, "task_own": task_own,
                "package": label}


def bundles_of(campaign: Any, **options: Any) -> Bundles:
    """``machine.Ports(bundles=...)`` of a campaign."""
    return Bundles(campaign, **options)


__all__: Sequence[str] = ("Bundles", "TaskFreezer", "bundles_of", "call_freeze", "default_freezer", "registered", "write_session")
