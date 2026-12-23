"""The ledger: one evidence row per execution of an entry version, read from the Host's records of a run.

Design: ``FRIDAY-1.0-DESIGN.md`` §8 items 1, 3, 4, 7 and ``C2-curator-algorithm.md`` §3, §9.2. Nothing here runs an
episode or asks a role; it reads what the Host already keeps of a run:

- the Host's record of calls into the library (``host_only/<run>/shared_calls.jsonl``, :mod:`friday_agent.shared_calls`):
  every entry into a function of the package, with the planner step that was open (``under``);
- the planner's rows in the public record (``record.jsonl``, event ``skill_search``): the search that chose a plan,
  the step it opened, how the step closed and what it found of each predicted effect;
- the run's verdict: completed, and the answer for each principle (met when completed and every principle ``met``).

The reading of a run is :func:`friday_agent.reuse_account.read` (the existing account of component reuse, direct
planner reuse, effect and quality), so that a row and that account never disagree on a step; what it does not keep
(the open step of every call, the condition evaluations, the closed steps of the task's own skills) is read here from
the same rows.

**Polarity** (C2 §3.2). ``executes``: ``+`` the code was entered. ``met_with``: ``+`` entered in a run that met, ``0``
otherwise. ``enclosing_step`` (counter only): ``+`` under a step judged ``as_predicted``, ``-`` under a step judged
otherwise, ``0`` under no step or a step whose closing row is missing. ``selected`` (catalog skills): ``+`` a selection,
the step opened and the entry's ``execute`` entered under it; ``-`` the step opened, the record of calls complete,
and ``execute`` not entered; ``0`` what the records do not settle. ``effect(<name>)``: ``+`` every fact the effect
predicted confirmed, ``-`` one contradicted, ``0`` otherwise. ``condition(<name>)``: ``+`` it held at the selection
and the step was as predicted; ``-`` it held and the step failed or an effect was contradicted; ``0`` otherwise; and
one ``evaluations`` row per run with how often it said ``holds``, ``fails``, ``unknown`` in the searches. ``returns``
(entries with a declared ``returns``): ``+`` a declared-ok value in a step as predicted, ``-`` a declared-ok value in
a step off prediction, a ``refusal`` row for a declared-not-ok value. ``replaces(<task>)`` (:func:`add_pair`): ``+``
preserved or improved, ``-`` lost, ``0`` undetermined or not tested. ``derived`` (:func:`ingest_task`): code of a
later program made from the entry's (``cycle_four.derived``): always ``0``, evidence of nothing.

**Attribution** (C2 §3.3). A row belongs to the content hash that ran (``function_sha256`` of a function,
``implementation_sha256`` of a catalog skill, computed on the package the run was assembled with). Within a run a row
is attributed by its locus (a planner step, a call, a matched pair), never by the episode's outcome. A function's
rows are its own; a skill's ``executes`` and ``met_with`` rows come from the entry into any function it names, but
the rows of a component are never evidence for a skill's ``effect``, ``condition``, ``selected`` or ``replaces``
claims. Rows of development programs carry ``program_role: own_development`` and are kept apart from those of
frozen programs and copies (:data:`friday_one.curation.store.COUNTED_ROLES`); rule V and conflicts read only the latter.
An entry disabled in a run (a sensitivity or reliance run) gets no row from it: its code did not run.
"""

from __future__ import annotations

import ast
import dataclasses
import hashlib
import json
from collections.abc import Mapping, Sequence
from functools import lru_cache
from pathlib import Path
from typing import Any

from friday_agent import library, reuse_account, shared_calls, skill_package
from friday_agent.rows import read_rows
from friday_agent.run import PLANNER_EVENT

from friday_one import forms

from . import conflicts, states
from .lift import EVIDENCE, evidence_free
from . import store as st
from . import units as unit_module

PAIR_READINGS = {"preserved": "+", "improved": "+", "lost": "-", "undetermined": "0", "not_tested": "0"}
MAX_CITED_CALLS = 6


# ----------------------------------------------------------------------------------- what a run is, for the ledger
def session_dir_of(host_dir: Path | str, summary: Mapping[str, Any] | None) -> Path | None:
    """The session directory the program of a run was frozen from, found where the plan of the run names its program
    (``plan.program``, in the session's ``assembled`` or ``actor_out``); None when the summary names none."""
    plan = (summary or {}).get("plan") or {}
    if not plan.get("program"):
        return None
    program = _in_this_root(Path(host_dir), plan["program"])
    return program.parent.parent if program.parent.name in ("assembled", "actor_out") else program.parent


@dataclasses.dataclass
class RunInput:
    """One run, as the ledger reads it. The machine builds it from an episode's ``Run`` and ``Verdict``.

    ``program_role``: of :data:`friday_one.curation.store.PROGRAM_ROLES`. ``start``: the identity of the start (seed
    and scene), for counting distinct starts. ``public_dir`` holds ``record.jsonl``; ``host_dir`` holds
    ``shared_calls.jsonl`` and ``summary.json``. ``package_dir``: the library package the program was assembled with.
    ``declaration``: the task's ``skill_model.json`` as it ran (what it takes from the library). ``source``: the
    assembled source. ``program``: the identity of the program (a bundle hash). ``program_text``: its own part.
    ``completed`` / ``principles``: the verdict (None: read from the summary when it can be). ``experiment`` / ``set``:
    the experiment the run belongs to and its set (working, confirmation, ...). ``disabled``: library names disabled in
    the run. ``order``: the place of the program among the task's program versions (for tried-then-dropped).
    ``relinked``: for a regression's run of a task's own program, the frozen program it was linked from (``of``), the
    repaired entry (``entry``, ``name``, ``version``) and what else of its library is not the frozen one's (``others``,
    :func:`friday_one.curation.reliance.other_entries`).
    """

    name: str
    task: str
    program_role: str
    start: str | None = None
    public_dir: Path | str | None = None
    host_dir: Path | str | None = None
    package_dir: Path | str | None = None
    declaration: str | None = None
    source: str | None = None
    program: str | None = None
    program_text: str | None = None
    valid: bool = True
    completed: bool | None = None
    principles: Mapping[str, str] | None = None
    library: str | None = None
    experiment: str | None = None
    set: str | None = None
    disabled: Sequence[str] = ()
    purpose: str | None = None
    order: int | None = None
    relinked: Mapping[str, Any] | None = None
    _cache: dict[str, Any] = dataclasses.field(default_factory=dict, repr=False, compare=False)

    def public_rows(self) -> list[dict[str, Any]] | None:
        if "public" not in self._cache:
            path = None if self.public_dir is None else Path(self.public_dir) / "record.jsonl"
            self._cache["public"] = read_rows(self.public_dir, "record") if path is not None and path.is_file() else None
        return self._cache["public"]

    def call_rows(self) -> list[dict[str, Any]] | None:
        if "calls" not in self._cache:
            self._cache["calls"] = None if self.host_dir is None else shared_calls.read(Path(self.host_dir) / shared_calls.FILE)
        return self._cache["calls"]

    def summary(self) -> dict[str, Any] | None:
        if "summary" not in self._cache:
            path = None if self.host_dir is None else Path(self.host_dir) / reuse_account.SUMMARY_FILE
            self._cache["summary"] = json.loads(path.read_text(encoding="utf-8")) if path is not None and path.is_file() else None
        return self._cache["summary"]

    @classmethod
    def from_record(cls, public_dir: Path | str, host_dir: Path | str, *, task: str, program_role: str, summary: Mapping[str, Any] | None = None, **more: Any) -> RunInput:
        """A run from its two record directories (``<root>/public/<run>``, ``<root>/host_only/<run>``) and the host's
        summary of it (read from ``host_dir`` when not given): the program, its own part, the declaration it ran with and
        the library package, found where the plan of the run names them (``plan.program`` in a session's directory, the
        package by the label of that session's hand-over). ``more``: any other field; it wins unless it is None."""
        public_dir, host_dir = Path(public_dir), Path(host_dir)
        if summary is None:
            path = host_dir / reuse_account.SUMMARY_FILE
            summary = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None
        plan = (summary or {}).get("plan") or {}
        program = _in_this_root(host_dir, plan["program"]) if plan.get("program") else None
        session_dir = session_dir_of(host_dir, summary)
        own = None if session_dir is None else session_dir / "actor_out" / "skill_model.json"
        if (own is None or not own.is_file()) and plan.get("skill_model"):
            own = _in_this_root(host_dir, plan["skill_model"])
        handover = None if session_dir is None else session_dir / "handover.json"
        named = (json.loads(handover.read_text(encoding="utf-8")).get("package") or {}) if handover is not None and handover.is_file() else {}
        label = named.get("label") if isinstance(named, Mapping) else None
        package_dir = host_dir.parent / "dev" / "packages" / label if label else None
        program_text = None
        if session_dir is not None and (session_dir / "actor_out" / "program.py").is_file():
            program_text = (session_dir / "actor_out" / "program.py").read_text(encoding="utf-8")
        fields = {
            "name": host_dir.name, "task": task, "program_role": program_role, "start": start_identity(summary), "public_dir": public_dir, "host_dir": host_dir,
            "package_dir": package_dir, "declaration": own.read_text(encoding="utf-8") if own is not None and own.is_file() else None,
            "source": program.read_text(encoding="utf-8") if program is not None and program.is_file() else None,
            "program": (summary or {}).get("bundle_hash") or plan.get("program_sha256"), "program_text": program_text,
            "valid": (summary or {}).get("valid") is True, "library": label, "purpose": plan.get("purpose"),
        }
        fields.update({key: value for key, value in more.items() if value is not None or key not in fields})
        told = cls(**fields)
        if summary is not None:
            told._cache["summary"] = dict(summary)
        return told

    @classmethod
    def from_run_root(cls, root: Path | str, run: str, *, task: str, program_role: str, start: str | None = None, completed: bool | None = None,
                      principles: Mapping[str, str] | None = None, **more: Any) -> RunInput:
        """A run of a 0.x run root, read as :func:`friday_agent.reuse_account.read_run` reads it (engineering use: recorded fixtures)."""
        base = Path(root)
        return cls.from_record(base / "public" / run, base / "host_only" / run, task=task, program_role=program_role, start=start, completed=completed,
                               principles=principles, **more)


def _in_this_root(host_dir: Path, recorded: str) -> Path:
    """A path the plan of a run names, read in the run root the record is in: the plan names files by their absolute
    path on the host that recorded the run (``<run root>/host_only/dev/<session>/...``); a record that was copied or
    moved is read from its own run root (``host_dir`` is ``<run root>/host_only/<run>``) when the file is there, and
    from the recorded path otherwise."""
    path = Path(recorded)
    parts = path.parts
    if "host_only" in parts:
        here = host_dir.parent.joinpath(*parts[len(parts) - parts[::-1].index("host_only"):])
        if here.exists():
            return here
    return path


def start_identity(summary: Mapping[str, Any] | None) -> str | None:
    """A start named from a run's summary: the task, how it was initialised, the seed or state, and the scene's digests."""
    if not summary:
        return None
    plan = summary.get("plan") or {}
    episode = (summary.get("evaluation") or {}).get("episode") or {}
    parts = [f"{plan.get('suite')}:{plan.get('task_id')}", str(plan.get("init_mode")), f"seed{plan.get('seed', episode.get('seed'))}"]
    if episode.get("init_state_index") is not None:
        parts.append(f"state{episode['init_state_index']}")
    for key in ("scene_variant_sha256", "perturbation_sha256", "constructed_definition_sha256"):
        if plan.get(key):
            parts.append(f"{key.split('_')[0]}{str(plan[key])[:12]}")
    return "/".join(parts)


def met_of(run: RunInput) -> bool | None:
    """Whether the run met: completed and every principle ``met`` (True); not completed or a principle ``violated`` (False); else None."""
    if run.completed is not None or run.principles is not None:
        answers = dict(run.principles or {})
        if run.completed is False or any(value == "violated" for value in answers.values()):
            return False
        if run.completed is True and answers and all(value == "met" for value in answers.values()):
            return True
        return None
    told = reuse_account.quality_of(run.summary(), None)
    return {"met": True, "not_met": False}.get(told["episode"])


# ----------------------------------------------------------------------------------- the planner's rows
def planner_steps(public_rows: Sequence[Mapping[str, Any]] | None) -> dict[Any, dict[str, Any]]:
    """Each step the planner opened, by its index: skill, key, how it closed, the effects, and the conditions it was
    selected under, joined by the id of the step in the last search's chosen plan (C2 §13.4). ``joined``: False with
    ``why`` when the join cannot be made (no search before the step, the chosen plan's first step is another, or the
    search row listed no candidate of that id: a pass lists at most 80)."""
    steps: dict[Any, dict[str, Any]] = {}
    last: Mapping[str, Any] | None = None
    for row in public_rows or ():
        if row.get("event") != PLANNER_EVENT or not isinstance(row.get("planner"), Mapping):
            continue
        told = row["planner"]
        kind = told.get("kind")
        if kind == "search":
            last = told
        elif kind == "step_start":
            conditions, why = None, None
            chosen = (last or {}).get("chosen") if last is not None else None
            first = (chosen.get("steps") or [None])[0] if isinstance(chosen, Mapping) else None
            if last is None:
                why = "no search row before the step"
            elif not isinstance(first, Mapping) or first.get("skill") != told.get("skill") or first.get("key") != told.get("key"):
                why = "the first step of the last chosen plan is not the step that was opened"
            else:
                considered = [item for told_pass in last.get("passes") or () for item in told_pass.get("considered") or () if isinstance(item, Mapping)]
                match = next((item for item in considered if item.get("id") == first.get("id")), None)
                if match is None:
                    why = "the search row lists no candidate of the chosen step's id (a pass lists at most 80)"
                else:
                    conditions = [{"name": item.get("name"), "status": item.get("status")} for item in match.get("conditions") or () if isinstance(item, Mapping)]
            steps[told.get("index")] = {"index": told.get("index"), "skill": told.get("skill"), "key": told.get("key"), "opened_seq": row.get("seq"),
                                         "search": None if last is None else last.get("index"), "conditions": conditions, "joined": conditions is not None, "why_not_joined": why,
                                         "judgement": None, "effects": [], "closed_seq": None, "binding": step_binding(told.get("binding"))}
        elif kind == "step":
            step = steps.setdefault(told.get("index"), {"index": told.get("index"), "skill": told.get("skill"), "key": told.get("key"), "opened_seq": None, "search": None,
                                                        "conditions": None, "joined": False, "why_not_joined": "no row opened the step", "effects": []})
            step.update(judgement=told.get("judgement"), effects=[dict(item) for item in told.get("effects") or () if isinstance(item, Mapping)], closed_seq=row.get("seq"))
    return steps


def step_binding(binding: Any) -> dict[str, Any] | None:
    """The binding a step was executed with, as a row keeps it (``detail.binding``; Friday 1.0.1): what track D's
    evidence rows keep of it too (:func:`friday_one.forms.binding_of`), its roles and parameters and, for the step of an
    instance of a schema, the facts its ports were wired to. None when the record names none. A claim about where a
    skill applies, and what the card of a schema says its parameters ran with, are read from it."""
    return forms.binding_of(binding)


def condition_evaluations(public_rows: Sequence[Mapping[str, Any]] | None, skill: str) -> dict[str, dict[str, int]]:
    """How often each condition of ``skill`` said ``holds``, ``fails`` or ``unknown`` in the candidates the searches listed,
    and how many listed candidates it excluded. A pass lists at most 80 candidates: these are counts of what is listed."""
    told: dict[str, dict[str, int]] = {}
    for row in public_rows or ():
        planner = row.get("planner") if row.get("event") == PLANNER_EVENT else None
        if not isinstance(planner, Mapping) or planner.get("kind") != "search":
            continue
        for told_pass in planner.get("passes") or ():
            for item in told_pass.get("considered") or ():
                if not isinstance(item, Mapping) or item.get("skill") != skill:
                    continue
                for condition in item.get("conditions") or ():
                    counts = told.setdefault(str(condition.get("name")), {"holds": 0, "fails": 0, "unknown": 0, "excluded": 0})
                    status = condition.get("status")
                    counts[status if status in ("holds", "fails") else "unknown"] += 1
                    if item.get("excluded_by") == condition.get("name"):
                        counts["excluded"] += 1
    return told


def _polarity_of_step(step: Mapping[str, Any] | None) -> str:
    if step is None or step.get("judgement") is None:
        return "0"
    return "+" if step["judgement"] == "as_predicted" else "-"


# ----------------------------------------------------------------------------------- versions and closures
@lru_cache(maxsize=64)
def _package_nodes(package_dir: str) -> dict[str, tuple[str, int]]:
    """Every function of a package: the digest of its own source and its lines."""
    found: dict[str, tuple[str, int]] = {}
    for file in skill_package.load_package(package_dir).files:
        for node in ast.parse(file.text).body:
            if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and node.name not in found:
                first = min([node.lineno, *[item.lineno for item in node.decorator_list]])
                found[node.name] = (hashlib.sha256(ast.unparse(node).encode("utf-8")).hexdigest(), int(node.end_lineno or node.lineno) - first + 1)
    return found


def closure_of(package_dir: Path | str, name: str) -> dict[str, Any]:
    """What a version of a library entry covers: its functions with the digests of their own source, their lines, and the sum."""
    nodes = _package_nodes(str(package_dir))
    reached = library.reaches(package_dir, name)
    return {"functions": {item: nodes[item][0] for item in reached if item in nodes}, "function_lines": {item: nodes[item][1] for item in reached if item in nodes},
            "lines": sum(nodes[item][1] for item in reached if item in nodes)}


def _ensure(store: st.Store, *, name: str, kind: str, version: str, package_dir: Path | str, run: str, catalog: Mapping[str, Any] | None = None) -> dict[str, Any] | None:
    """The entry of a library name, and its version as it ran. A name the store does not know is registered by the Host as
    a utility (a function) or a skill, its version as ``observed``: every library function is an entry. None when the name
    belongs to an entry of the other kind (a function and a skill of one name)."""
    entry = store.entry_by_name(name)
    if entry is None:
        entry = store.create_entry(name=name, kind=kind, source_tasks=_covering_sources(store, name), by="host")
    elif (entry["kind"] == "skill") != (kind == "skill"):
        return None
    if not any(item["version"] == version for item in entry["versions"]):
        covered = closure_of(package_dir, name)
        store.add_version(entry["id"], version=version, functions=covered["functions"], lines=covered["lines"], function_lines=covered["function_lines"],
                          catalog=catalog, origin={"observed_in": run, "package": Path(package_dir).name}, status="observed", by="host")
    return store.entry(entry["id"])


# ----------------------------------------------------------------------------------- where an entry's code came from
def _covering_sources(store: st.Store, name: str, *, but: str | None = None) -> list[str]:
    """The source tasks of the entry whose version first covered the function ``name`` (the lift that moved it into
    the library), among entries that name source tasks of their own; none when no such entry covers it."""
    first: tuple[tuple[str, str], list[str]] | None = None
    for other in store.entries():
        tasks = [str(task) for task in other.get("source_tasks") or ()]
        if not tasks or other["id"] == but:
            continue
        for version in other.get("versions") or ():
            if name in (version.get("functions") or {}):
                key = (str(version.get("added_at") or ""), str(other["id"]))
                if first is None or key < first[0]:
                    first = (key, tasks)
    return [] if first is None else list(first[1])


def source_tasks(store: st.Store, entry: Mapping[str, Any]) -> list[str]:
    """The tasks from whose programs an entry's code was moved into the library.

    An entry made by a lift names them. A function the Host entered because a run called it came with the unit of
    another entry's lift (a lift moves a unit and every function it reaches): its source tasks are those of the entry
    whose version first covered it. 1.0 wrote no source task on such an entry, so this is also how a 1.0 record is
    read; the task whose run first called the function is not its source (a later task's own program may be the
    first to call a function no start of the source task reached). Empty when no entry with a source covers it."""
    own = [str(task) for task in entry.get("source_tasks") or ()]
    return own or _covering_sources(store, str(entry["name"]), but=entry.get("id"))


def independence(task: str, program_role: str, sources: Sequence[str]) -> str:
    """The word of a row for where its run stands to the entry: ``source`` (a run of a task the entry came from),
    else ``other_task_curator`` (a copy the Curator's side made of another task's program) or ``other_task_actor``."""
    if task in sources:
        return "source"
    return "other_task_curator" if program_role in ("copy_mechanical", "copy_curator") else "other_task_actor"


# ----------------------------------------------------------------------------------- one run
def _common(run: RunInput, entry: Mapping[str, Any], version: str, sources: Sequence[str] | None = None) -> dict[str, Any]:
    """``sources``: the entry's source tasks as :func:`source_tasks` reads them (an entry 1.0 made without any); its own when not given."""
    copy = run.program_role in st.COPY_ROLES
    word = independence(run.task, run.program_role, entry.get("source_tasks", ()) if sources is None else sources)
    return {"entry": entry["id"], "version": version, "task": run.task, "start": run.start, "run": run.name, "program": run.program, "program_role": run.program_role,
            "grade": "controlled" if copy else "natural", "independence": word, "library_version": run.library, "experiment": run.experiment, "set": run.set}


def _value_class(value: Any, returns: Mapping[str, Any]) -> str:
    if value in list(returns.get("ok") or ()):
        return "ok"
    if value in list(returns.get("not_ok") or ()):
        return "not_ok"
    return "other"


def read_run(store: st.Store, run: RunInput, *, scratch: Path | str | None = None, host_change: str = forms.AS_CLOSED) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """The rows one run gives (not yet written), and what could not be read. Registers unknown entries and versions.

    The package is read as an identity reads it (:func:`friday_one.curation.lift.evidence_free`, a copy in ``scratch``
    when a skill of it cites records): a release that tells a planner what the Host credits to a version still holds
    that version, and its runs are rows of it. ``host_change``: the campaign's ``evidence.host_change``, what the step the
    Host's own change of the scene came in says of the claims of its skill (:func:`friday_one.forms.with_the_hosts_change`)."""
    report: dict[str, Any] = {"run": run.name, "task": run.task, "program_role": run.program_role, "valid": run.valid, "not_joined": {}, "rows_missing": {}, "name_collisions": [],
                              "entries": []}
    if run.program_role not in st.PROGRAM_ROLES:
        raise st.StoreError([f"`{run.program_role}` is no program role: one of {', '.join(st.PROGRAM_ROLES)}"])
    if not run.valid:
        report["skipped"] = "the run is not valid: it is counted nowhere"
        return [], report
    public, calls_rows = run.public_rows(), run.call_rows()
    if run.package_dir is None:
        report["skipped"] = "the program ran with no library package"
        return [], report
    with evidence_free(run.package_dir, scratch=scratch) as plain:
        rows, report = _read_rows(store, run if plain == Path(run.package_dir) else dataclasses.replace(run, package_dir=plain), report, public, calls_rows)
    return forms.with_the_hosts_change(rows, run.summary(), public, by=host_change), report


def _read_rows(store: st.Store, run: RunInput, report: dict[str, Any], public: list[dict[str, Any]] | None,
               calls_rows: list[dict[str, Any]] | None) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    reading = reuse_account.read(run=run.name, task=run.task, rows=public or [], calls=calls_rows, summary=run.summary(), package_dir=run.package_dir,
                                 declaration=run.declaration, answers=None, source=run.source)
    met = met_of(run)
    report["met"] = met
    report["watch"] = reading["watch"]
    steps = planner_steps(public)
    told_calls = [call for call in shared_calls.calls(calls_rows, run.source) if str(call.get("part") or "").startswith(skill_package.PART_PACKAGE)]
    host_file = f"host_only/{run.name}/{shared_calls.FILE}"
    public_file = f"public/{run.name}/record.jsonl"
    disabled = set(run.disabled)
    rows: list[dict[str, Any]] = []
    entered_functions: set[str] = set()
    sources: dict[str, list[str]] = {}  # entry -> its source tasks, read once for this run

    def add(entry: Mapping[str, Any], version: str, claim: str, polarity: str, key: str, locus: Mapping[str, Any], read_from: list[dict[str, Any]], **more: Any) -> None:
        if entry["id"] not in sources:
            sources[entry["id"]] = source_tasks(store, entry)
        rows.append({**_common(run, entry, version, sources[entry["id"]]), "claim": claim, "polarity": polarity, "key": f"{run.name}|{key}", "locus": dict(locus), "read_from": read_from,
                     "reading": more.pop("reading", "reading"), **more})

    # ---- functions of the library that were entered
    for component in reading["components"]:
        name, version = component["function"], component["function_sha256"]
        if name in disabled or version is None:
            continue
        entry = _ensure(store, name=name, kind="utility", version=version, package_dir=run.package_dir, run=run.name)
        if entry is None:
            report["name_collisions"].append(name)
            continue
        entered_functions.add(name)
        report["entries"].append(entry["id"])
        mine = [call for call in told_calls if call["function"] == name]
        listed = len(mine)
        if component["entries"] > listed:
            report["rows_missing"][name] = component["entries"] - listed
        cited = [{"file": host_file, "n": [call["n"] for call in mine[:MAX_CITED_CALLS]]}]
        add(entry, version, "executes", "+", "executes", {"run": run.name, "function": name, "entries": component["entries"], "rows_listed": listed}, cited, count=component["entries"])
        add(entry, version, "met_with", "+" if met else "0", "met_with", {"run": run.name}, [{"file": f"host_only/{run.name}/summary.json"}], detail={"met": met})
        by_step: dict[Any, list[dict[str, Any]]] = {}
        loose: list[dict[str, Any]] = []
        for call in mine:
            under = call.get("under") if isinstance(call.get("under"), Mapping) else None
            (by_step.setdefault(under.get("index"), []) if under is not None else loose).append(call)
        for index, under_it in sorted(by_step.items(), key=lambda item: str(item[0])):
            step = steps.get(index)
            skill = (under_it[0].get("under") or {}).get("skill")
            add(entry, version, "enclosing_step", _polarity_of_step(step), f"enclosing_step|{index}",
                {"step": index, "skill": skill, "as": "shared_skill" if skill in reading["registered"] else "own_skill"},
                [{"file": host_file, "n": [call["n"] for call in under_it[:MAX_CITED_CALLS]]}, {"file": public_file, "seq": None if step is None else step.get("closed_seq")}],
                count=len(under_it), detail={"judgement": None if step is None else step.get("judgement")})
        if loose:
            add(entry, version, "enclosing_step", "0", "enclosing_step|none", {"step": None}, [{"file": host_file, "n": [call["n"] for call in loose[:MAX_CITED_CALLS]]}], count=len(loose))
        returns = (entry.get("contract") or {}).get("returns")
        if returns:
            classes: dict[tuple[Any, str], list[dict[str, Any]]] = {}
            for call in mine:
                if call.get("ended") != "returned" or "value" not in call:
                    continue
                index = (call.get("under") or {}).get("index") if isinstance(call.get("under"), Mapping) else None
                classes.setdefault((index, _value_class(call["value"], returns)), []).append(call)
            for (index, value_class), of_class in sorted(classes.items(), key=lambda item: (str(item[0][0]), item[0][1])):
                step = steps.get(index) if index is not None else None
                if value_class == "ok" and step is not None and step.get("judgement") is not None:
                    polarity, reading_kind = ("+" if step["judgement"] == "as_predicted" else "-"), "reading"
                else:
                    polarity, reading_kind = "0", "refusal" if value_class == "not_ok" else "reading"
                add(entry, version, "returns", polarity, f"returns|{index}|{value_class}", {"step": index, "value_class": value_class},
                    [{"file": host_file, "n": [call["n"] for call in of_class[:MAX_CITED_CALLS]]}], reading=reading_kind, count=len(of_class),
                    detail={"judgement": None if step is None else step.get("judgement")})

    # ---- catalog skills the task's declaration registers
    entries_of_package = skill_package.shared_entries(run.package_dir)
    for name, version in reading["registered"].items():
        if name in disabled:
            continue
        entry = _ensure(store, name=name, kind="skill", version=version, package_dir=run.package_dir, run=run.name, catalog=entries_of_package.get(name))
        if entry is None:
            report["name_collisions"].append(name)
            continue
        report["entries"].append(entry["id"])
        named = set(library._entry_functions(entries_of_package.get(name) or {}))
        ran = sorted(named & entered_functions)
        executions = [item for item in reading["executions"] if item["entry"] == name]
        if ran:
            add(entry, version, "executes", "+", "executes", {"run": run.name, "functions": ran}, [{"file": host_file}], count=len(ran))
            add(entry, version, "met_with", "+" if met else "0", "met_with", {"run": run.name}, [{"file": f"host_only/{run.name}/summary.json"}], detail={"met": met})
        for execution in executions:
            index = execution["index"]
            where = [item for item in (execution.get("selection"), execution.get("step_opened"), execution.get("execution_entry"), execution.get("step_closed")) if item]
            cited = [{"file": item.get("file"), "seq": item.get("seq"), **({"n": item["n"]} if "n" in item else {})} for item in where]
            if execution["entered"] == reuse_account.ENTERED[0]:
                selected = "+" if execution["selection"] is not None else "0"
            elif execution["entered"] == reuse_account.ENTERED[1]:
                selected = "-"
            else:
                selected = "0"
            bound = (steps.get(index) or {}).get("binding")
            with_binding = {"binding": bound} if bound is not None else {}
            add(entry, version, "selected", selected, f"selected|{index}", {"step": index, "skill": name, "key": execution.get("key")}, cited,
                detail={"entered": execution["entered"], "why": execution["why"], "selection": execution["selection"] is not None, **with_binding})
            if execution["entered"] != reuse_account.ENTERED[0]:
                continue
            step = steps.get(index) or {}
            by_effect: dict[str, list[dict[str, Any]]] = {}
            for item in execution["effects"]:
                by_effect.setdefault(str(item.get("effect")) if item.get("effect") is not None else f"fact:{item.get('fact')}", []).append(item)
            contradicted = any(item.get("verdict") == "contradicted" for item in execution["effects"])
            for effect, facts in sorted(by_effect.items()):
                verdicts = [item.get("verdict") for item in facts]
                polarity = "-" if "contradicted" in verdicts else "+" if all(verdict == "confirmed" for verdict in verdicts) else "0"
                add(entry, version, f"effect({effect})", polarity, f"effect({effect})|{index}", {"step": index, "skill": name, "facts": [item.get("fact") for item in facts]},
                    [{"file": public_file, "seq": step.get("closed_seq")}], detail={"verdicts": verdicts, **with_binding})
            if step.get("joined"):
                for condition in step["conditions"]:
                    holds = condition.get("status") == "holds"
                    if holds and execution.get("judgement") == "as_predicted":
                        polarity = "+"
                    elif holds and (execution.get("judgement") == "failed" or contradicted):
                        polarity = "-"
                    else:
                        polarity = "0"
                    add(entry, version, f"condition({condition.get('name')})", polarity, f"condition({condition.get('name')})|{index}",
                        {"step": index, "skill": name, "search": step.get("search")}, [{"file": public_file, "seq": step.get("opened_seq"), "search": step.get("search")}],
                        detail={"status": condition.get("status"), "judgement": execution.get("judgement"), "effect_contradicted": contradicted, **with_binding})
            else:
                report["not_joined"].setdefault("conditions", []).append({"entry": name, "step": index, "why": step.get("why_not_joined", "the step is not on record")})
        evaluations = condition_evaluations(public, name)
        for condition, counts in sorted(evaluations.items()):
            add(entry, version, f"condition({condition})", "0", f"condition({condition})|evaluations", {"run": run.name, "skill": name},
                [{"file": public_file, "event": PLANNER_EVENT, "kind": "search"}], reading="evaluations", count=sum(counts[key] for key in ("holds", "fails", "unknown")), detail=counts)
    report["entries"] = sorted(set(report["entries"]))
    return rows, report


def ingest_run(store: st.Store, run: RunInput, *, scratch: Path | str | None = None, host_change: str = forms.AS_CLOSED) -> dict[str, Any]:
    """Write the rows of one run (C2 §9.2 ``ingest_run``) and the conflicts they open. A run already ingested adds nothing.
    ``scratch``, ``host_change``: see :func:`read_run`.

    A run of ``relinked`` with no ``others`` ran the task's frozen program with nothing but the repaired entry changed: the
    rows of that entry name the frozen program (Friday 1.0.1), as the regression's own ``replaces`` rows do. Every other
    row names the bundle that ran, and the record of the run keeps both."""

    if run.name in store.ingested():
        return {"run": run.name, "skipped": "already in the ledger", "rows": []}
    rows, report = read_run(store, run, scratch=scratch, host_change=host_change)
    linked = dict(run.relinked or {})
    if linked and not linked["others"]:
        rows = [{**row, "program": linked["of"]} if row["entry"] == linked["entry"] else row for row in rows]
    written = store.append_rows(rows) if rows else []
    report["rows"] = written
    events = conflicts.from_rows(store, [store.row(row_id) for row_id in written]) if written else []
    report["events"] = [event["id"] for event in events]
    store.mark_ingested(run.name, {"task": run.task, "program_role": run.program_role, "program": run.program, "valid": run.valid, "rows": len(written), "start": run.start,
                                   "met": report.get("met"), "experiment": run.experiment, "set": run.set, "order": run.order, "purpose": run.purpose,
                                   "not_joined": report["not_joined"], "rows_missing": report["rows_missing"],
                                   **({"relinked": linked} if linked else {})})
    return report


def credited(store: st.Store, eid: str, version: str) -> dict[str, dict[str, dict[str, list[str]]]]:
    """The records the Host credits to the claims of one version of a catalog skill, as a release writes them into its
    catalog entry (:func:`friday_one.curation.lift.with_evidence`): ``{"conditions" | "effects": {name: {"support",
    "counterexamples"}}}``, each record ``<run>#step<index>`` as an Actor's own claims cite theirs
    (:func:`friday_one.forms.record_id`).

    Only the gate's runs count: valid runs of a copy (:data:`friday_one.curation.store.COPY_ROLES`) in an experiment,
    whose rows belong to this version because the code that ran had its identity. Never a run of the program the skill
    was lifted from (its records are of another identity and are not carried, :func:`friday_one.curation.lift.Workshop.lift`),
    nothing when no gate ran. Each step is read by the rule the Host applies to an Actor's own claims
    (:func:`friday_one.forms.claim_ledger`): an effect is supported by a step whose predicted facts of it were all
    confirmed and contradicted by one in which any was contradicted; a condition is supported by a step it held for at
    the choice that went as predicted and contradicted by such a step judged ``failed``. A row marked
    ``attributed_elsewhere`` counts for neither."""
    marks = store.marks()
    told: dict[str, dict[str, dict[str, list[str]]]] = {"conditions": {}, "effects": {}}
    for row in store.rows(eid, version):
        if row.get("program_role") not in st.COPY_ROLES or not row.get("experiment") or row.get("reading") != "reading":
            continue
        claim, step = str(row.get("claim") or ""), (row.get("locus") or {}).get("step")
        part = "effects" if claim.startswith("effect(") else "conditions" if claim.startswith("condition(") else None
        if part is None or step is None:
            continue
        polarity = store.effective_polarity(row, marks)
        if part == "conditions" and polarity == "-" and (row.get("detail") or {}).get("judgement") != "failed":
            continue  # it held and an effect was contradicted, the step not judged failed: no record of the condition
        key = EVIDENCE[0] if polarity == "+" else EVIDENCE[1] if polarity == "-" else None
        if key is None:
            continue
        found = told[part].setdefault(claim[claim.index("(") + 1 : -1], {name: [] for name in EVIDENCE})
        record = f"{row['run']}#step{step}"
        if record not in found[key]:
            found[key].append(record)
    return told


def add_pair(
    store: st.Store, *, entry: str, version: str, task: str, start: str | None, run_original: str | None, run_copy: str, reading: str, experiment: str | None,
    program_role: str = "copy_mechanical", program: str | None = None, library: str | None = None, set: str = "working", detail: Mapping[str, Any] | None = None,
) -> str:
    """The ``replaces(<task>)`` row of one matched pair (the gate's reading of an original and its copy from one start).
    ``reading``: preserved | improved | lost | undetermined | not_tested. Returns the row id."""
    if reading not in PAIR_READINGS:
        raise st.StoreError([f"a pair reads one of {', '.join(PAIR_READINGS)}"])
    told = store.entry(entry)
    run = RunInput(name=run_copy, task=task, program_role=program_role, start=start, program=program, library=library, experiment=experiment, set=set)
    row = {**_common(run, told, version, source_tasks(store, told)), "claim": f"replaces({task})", "polarity": PAIR_READINGS[reading], "key": f"{run_copy}|replaces({task})|{run_original}",
           "locus": {"pair": [run_original, run_copy]}, "read_from": [{"run": run_original}, {"run": run_copy}], "reading": "reading",
           "detail": {"reading": reading, **dict(detail or {}), **({"flag": "improved"} if reading == "improved" else {})}}
    row_id = store.append_rows([row])[0]
    conflicts.from_rows(store, [store.row(row_id)])  # a lost pair opens a conflict, once
    return row_id


# ----------------------------------------------------------------------------------- one task
def library_sources(package_dir: Path | str | None) -> dict[str, str]:
    if package_dir is None:
        return {}
    return {file.path: file.text for file in skill_package.load_package(package_dir).files}


def as_input(item: Any) -> RunInput:
    """A :class:`RunInput`, or a ``(Run, Verdict, program_role)`` of :mod:`friday_one.episodes` made into one
    (:func:`friday_one.curation.adapter.run_input`)."""
    if isinstance(item, RunInput):
        return item
    if isinstance(item, tuple) and len(item) == 3:
        from .adapter import run_input

        run, verdict, program_role = item
        return run_input(run, verdict, program_role=program_role)
    raise TypeError("a run of a task is a RunInput, or (Run, Verdict, program_role)")


def ingest_task(store: st.Store, task: str, runs: Sequence[Any], *, final_program: str | None = None, events: Sequence[Mapping[str, Any]] | None = None,
                derive: bool = True, scratch: Path | str | None = None, host_change: str = forms.AS_CLOSED) -> dict[str, Any]:
    """Ingest every run of a task, the units of its final frozen program, the code it derived from the library (evidence of
    nothing), and the task-level events (tried-then-dropped, kept-unmet, challenged, friction); then derive every state.

    ``runs``: :class:`RunInput` objects, or ``(Run, Verdict, program_role)`` of :mod:`friday_one.episodes` (the
    machine's call), in the order they ran. ``final_program``: the identity of the task's final frozen program; by
    default the program of its last valid ``own_frozen`` run. ``events``: the task's event log (``challenge_revision``
    and ``retest_read`` are read for C1 F5, ``proposer_trial_read`` to know a trial). ``scratch``, ``host_change``: see :func:`read_run`."""

    runs = [as_input(item) for item in runs]
    store.add_task(task)
    reports = [ingest_run(store, run, scratch=scratch, host_change=host_change) for run in runs]
    frozen = [run for run in runs if run.program_role == "own_frozen" and run.valid]
    final = final_program or (frozen[-1].program if frozen else None)
    final_runs = [run for run in runs if run.program == final and run.program_role == "own_frozen"]
    told: dict[str, Any] = {"task": task, "runs": reports, "final_program": final, "units": 0, "derived": []}
    first = next((run for run in final_runs if run.program_text is not None), None)
    if first is not None:
        from friday_one.submissions import split_kit

        # The Actor's own part: the operator kit's functions are never units (``lift``'s rule), only the code they wrote.
        own = split_kit(first.program_text)[1]
        names = list(unit_module.program_functions(own))
        executed = {run.name: unit_module.executed_names(run.public_rows(), run.call_rows(), source=run.source, program_names=names) for run in final_runs if run.valid}
        library_names = list(library.package_functions(first.package_dir)) if first.package_dir is not None else []
        parsed = unit_module.parse(task, own, declaration=first.declaration, library_names=library_names, executed=executed)
        store.put_units(task, parsed, program=final)
        told["units"] = len(parsed)
        # ---- code of the final program made from the library's: recorded as derived, evidence of nothing
        if first.package_dir is not None:
            from friday_agent import cycle_four

            rows = []
            for found in cycle_four.derived(first.program_text, library_sources(first.package_dir)):
                name = found["function_of_the_library"]
                entry = store.entry_by_name(name)
                if entry is None or entry["kind"] == "skill":
                    continue
                try:
                    version = library.function_sha256(first.package_dir, name)
                except KeyError:
                    continue
                entry = _ensure(store, name=name, kind="utility", version=version, package_dir=first.package_dir, run=first.name)
                if entry is None:
                    continue
                rows.append({**_common(first, entry, version, source_tasks(store, entry)), "claim": "derived", "polarity": "0", "reading": "derived",
                             "key": f"{first.name}|derived|{found['function_of_the_part']}|{name}", "locus": {"program": final, "function_of_the_part": found["function_of_the_part"]},
                             "read_from": [{"program": final, "function": found["function_of_the_part"]}],
                             "detail": {"consecutive_statements_alike": found["consecutive_statements_alike"], "statements": found["statements"], "file": found["file"]}})
            told["derived"] = store.append_rows(rows) if rows else []
    told["events"] = [event["id"] for event in conflicts.detect_task(store, task, runs, final_program=final, events=events)]
    if derive:
        told["states"] = len(states.derive_all(store))
    return told
