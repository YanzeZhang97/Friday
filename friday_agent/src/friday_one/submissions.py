"""What an Actor writes, checked in the call and written as a development session of today's layout.

Three steps, each a function of its own:

* :func:`check` (the files of the Actor's ``out``): every static refusal at once, in today's words, by today's
  functions run on a scratch copy of the session the submission would be (``revision_plan`` with
  ``hand_over_refusals``, ``account_refusals`` and ``shared_refusals``), plus what today happens only at freeze or at
  launch: the monitor's declaration parsed (``spec_from_json``) and its source declared (``declare_monitor``) and run
  through upstream's validation without executing it. And the one refusal that is new: a program may not define or
  bind a name of the kit (a name that begins ``kit_`` or ``KIT_``).
* :func:`write`: the session directory ``<run root>/host_only/dev/<label>`` with ``handover.json`` and
  ``actor_out/`` (the four files that run, Host-completed), beside ``actor_in/`` (what the Actor wrote, as it wrote
  it) and ``forms.json`` (what the Host filled). ``development.revision_plan`` and ``freeze_bundle`` take it unchanged.
* :func:`freeze`: ``freeze_bundle`` from the plan of that session, before any run.

What ``development`` reads of a session directory (traced at 0b3ae29, the lines of ``development.py``):

==============================  ===========================================  ==========================================
file / key                      read by                                      written here as
==============================  ===========================================  ==========================================
``actor_out/program.py``        ``program_of_session`` 841, ``freeze_bundle`` the kit's marked part, then the Actor's
                                1832-1845, ``shared_refusals`` 937
``actor_out/skill_model.json``  ``declaration_of_session`` 889,              the full declaration (``forms``)
                                ``skill_model_fields`` 1596
``actor_out/monitor.py``,       ``revision_plan`` 1709-1721,                 the Actor's own, required (never the kit's skeleton)
``actor_out/monitor_spec.json`` ``freeze_bundle`` 1834-1845                  (the declaration Host-completed)
``handover.json`` ``package``   ``program_of_session`` 845,                  the registered package the Actor is given,
                                ``declaration_of_session`` 893,              as the library hands it (or absent: L0)
                                ``shared_refusals`` 936, ``freeze_bundle``
                                1847-1881
``monitor_required``            ``revision_plan`` 1711                       ``true``
``skill_model``                 ``skill_model_fields`` 1592                  ``true``
``account_required``            ``account_refusals`` 1635                    given (default ``false``, as Friday-90)
``exported``                    ``handed_starts`` 1572 (``revision_plan``    the public records of the runs the
                                1691, a start other than the seed plan's)    conversation holds, by run name
``tool_names``                  ``_handed_tools`` 737 (``register_package``  the program's public tools
                                with ``from_session``)
==============================  ===========================================  ==========================================

``revision_plan`` also writes ``assembled/`` in the session directory when a package is named (``program_of_session``
855-870, ``declaration_of_session`` 905-917). ``run_actor`` (``session_prompts``, ``learning_records``,
``check_codes.json``) and ``prepare_workspace`` are not used: the Host no longer launches a session per hand-over.
"""

from __future__ import annotations

import ast
import dataclasses
import hashlib
import json
import os
import re
import shutil
import tempfile
import time
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any


from friday_agent import FRAMEWORK_VERSION
from friday_agent import development, skill_instance
from friday_agent import skill_model as skill_models
from friday_agent import skill_package
from friday_agent.isolation.loading import SOURCE_FILE, check_tree
from friday_agent.isolation.planner import Bounds
from friday_agent.libero_episode import EpisodePlan, spec_from_json
from friday_agent.monitor_source import declare_monitor
from friday_agent.rehearsal import Places

from friday_one import VERSION, applicability, forms, methods, monitor_dry

KIT_DIR = Path(__file__).resolve().with_name("kit")
KIT_COPIES_DIR = Path(__file__).resolve().with_name("kit_copies")  # the kit whose log keeps copies (``actor.kit_log: copies``)
KIT_DIRS = {"as_given": KIT_DIR, "copies": KIT_COPIES_DIR}  # by the value of the option ``actor.kit_log``
DIGESTS_FILE = "DIGESTS.json"
KIT_PREFIXES = ("kit_", "KIT_")
KIT_MARK = "# ---- Friday: operator kit"
ACTOR_MARK = "# ---- Friday: the Actor's own part; it may not define or bind a name that begins with kit_ or KIT_"
PROGRAM, MODEL, MONITOR, MONITOR_SPEC, NOTES = "program.py", skill_models.MODEL_FILE, "monitor.py", "monitor_spec.json", "notes.md"
HANDS_OVER = (PROGRAM, MODEL, MONITOR, MONITOR_SPEC)
MAX_FILE_BYTES = 1024 * 1024
_LINE = re.compile(r"(program\.py|<unknown>|" + re.escape(SOURCE_FILE) + r"), line (\d+)")  # <unknown>: ast.parse without a file name
_KIT_PART = re.compile(re.escape(KIT_MARK) + r", file ([A-Za-z0-9_]+\.py), sha256 ([0-9a-f]{64})$")


# ------------------------------------------------------------------------------------------------ the kit
@dataclasses.dataclass(frozen=True)
class KitFile:
    name: str
    text: str
    sha256: str


def _sha256(text: str | bytes) -> str:
    return hashlib.sha256(text.encode("utf-8") if isinstance(text, str) else text).hexdigest()


def kit_dir_of(campaign: Any) -> Path:
    """The kit every program of a campaign has ahead of its own text: by the campaign's ``actor.kit_log``."""
    return KIT_DIRS[methods.value(campaign, "actor.kit_log")]


def _in_kit(kit_dir: Path, name: str) -> Path:
    """The file ``name`` of a kit: its own, or the one of :data:`KIT_DIR` where it holds none of that name (the digest listed in the kit is asked of either)."""
    return kit_dir / name if (kit_dir / name).is_file() else KIT_DIR / name


def kit_reserved(kit_dir: Path = KIT_DIR) -> tuple[str, ...]:
    """The names of a kit a program and a library may not use, though the kit binds them (``reserved`` of its digests): none of the kit of 1.0."""
    return tuple(_digests_listed(kit_dir).get("reserved") or ())


def _digests_listed(kit_dir: Path = KIT_DIR) -> dict[str, Any]:
    return json.loads((kit_dir / DIGESTS_FILE).read_text(encoding="utf-8"))


def kit_files(kit_dir: Path = KIT_DIR, *, verify: bool = True) -> tuple[KitFile, ...]:
    """The program parts of the kit, in the order ``DIGESTS.json`` lists them; ``ValueError`` when a file is not the one listed."""
    listed = _digests_listed(kit_dir)
    found = []
    for entry in listed["parts"]:
        text = _in_kit(kit_dir, entry["file"]).read_text(encoding="utf-8")
        digest = _sha256(text)
        if verify and digest != entry["sha256"]:
            raise ValueError(f"kit/{entry['file']} is not the file its digest names: the kit was changed after it was digested")
        found.append(KitFile(entry["file"], text, digest))
    return tuple(found)


def kit_monitor(kit_dir: Path = KIT_DIR, *, verify: bool = True) -> tuple[str, dict[str, Any]]:
    """The kit's monitor skeleton, documentation only (``doc monitor``): its source and its declaration."""
    listed = _digests_listed(kit_dir)["monitor"]
    source = _in_kit(kit_dir, listed["source"]["file"]).read_text(encoding="utf-8")
    spec_text = _in_kit(kit_dir, listed["spec"]["file"]).read_text(encoding="utf-8")
    if verify and (_sha256(source) != listed["source"]["sha256"] or _sha256(spec_text) != listed["spec"]["sha256"]):
        raise ValueError("the kit's monitor skeleton is not the one its digests name")
    return source, json.loads(spec_text)


def kit_part(kit_dir: Path = KIT_DIR) -> str:
    """The kit as the part of a program it is: each file under its mark, with its digest."""
    return "\n\n".join(f"{KIT_MARK}, file {item.name}, sha256 {item.sha256}\n{item.text.rstrip()}\n" for item in kit_files(kit_dir))


def kit_sha256(kit_dir: Path = KIT_DIR) -> str:
    """The digest of the kit's part as it is prepended to a program."""
    return _sha256(kit_part(kit_dir))


def digests(kit_dir: Path = KIT_DIR, order: Sequence[str] | None = None) -> dict[str, Any]:
    """``DIGESTS.json`` as the files are now: the parts in ``order`` (default: as listed), the monitor skeleton, the admission note, and the names it reserves."""
    text = lambda name: _in_kit(kit_dir, name).read_text(encoding="utf-8")  # noqa: E731
    files = list(order) if order is not None else [entry["file"] for entry in _digests_listed(kit_dir)["parts"]]
    parts = [{"file": name, "sha256": _sha256(text(name))} for name in files]
    told = {
        "version": VERSION,
        "parts": parts,
        "monitor": {
            "source": {"file": "monitor.py", "sha256": _sha256(text("monitor.py"))},
            "spec": {"file": "monitor_spec.json", "sha256": _sha256(text("monitor_spec.json"))},
        },
        "admission": {"file": "ADMISSION.md", "sha256": _sha256(text("ADMISSION.md"))},
    }
    marked = "\n\n".join(f"{KIT_MARK}, file {entry['file']}, sha256 {entry['sha256']}\n{text(entry['file']).rstrip()}\n" for entry in parts)
    told["kit_sha256"] = _sha256(marked)
    if (kit_dir / DIGESTS_FILE).is_file() and kit_reserved(kit_dir):
        told["reserved"] = list(kit_reserved(kit_dir))
    return told


def write_digests(kit_dir: Path = KIT_DIR, order: Sequence[str] | None = None) -> dict[str, Any]:
    """Write ``DIGESTS.json`` for the files as they are now (an operator's step, made once before the freeze)."""
    told = digests(kit_dir, order)
    (kit_dir / DIGESTS_FILE).write_text(json.dumps(told, indent=1) + "\n", encoding="utf-8")
    return told


def _top_level_names(source: str) -> list[tuple[str, int]]:
    """The names a source defines or binds at its top level, each with its line."""
    tree = ast.parse(source)
    found: list[tuple[str, int]] = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            found.append((node.name, node.lineno))
            continue
        if isinstance(node, ast.Import):
            found.extend(((alias.asname or alias.name).split(".")[0], node.lineno) for alias in node.names)
            continue
        if isinstance(node, ast.Assign):
            targets: list[ast.AST] = list(node.targets)
        elif isinstance(node, (ast.AnnAssign, ast.AugAssign, ast.For)):
            targets = [node.target]
        else:
            targets = []
        for target in targets:
            found.extend((item.id, node.lineno) for item in ast.walk(target) if isinstance(item, ast.Name))
    return found


def kit_names(kit_dir: Path = KIT_DIR) -> tuple[str, ...]:
    """Every name the kit binds at its top level (functions and its two constants; ``math`` is not one) but those it reserves: what a program is given of it."""
    names = {name for item in kit_files(kit_dir) for name, _line in _top_level_names(item.text) if name.startswith(KIT_PREFIXES)}
    return tuple(sorted(names - set(kit_reserved(kit_dir))))


def kit_functions(kit_dir: Path = KIT_DIR) -> list[dict[str, Any]]:
    """Each kit function: name, file, signature, first line of its documentation, whole documentation, source."""
    told = []
    for item in kit_files(kit_dir):
        tree = ast.parse(item.text)
        lines = item.text.splitlines()
        for node in tree.body:
            if isinstance(node, ast.FunctionDef):
                doc = ast.get_docstring(node) or ""
                told.append({
                    "name": node.name,
                    "file": item.name,
                    "signature": f"{node.name}({ast.unparse(node.args)})",
                    "summary": doc.strip().splitlines()[0] if doc.strip() else "",
                    "doc": doc,
                    "source": "\n".join(lines[node.lineno - 1: node.end_lineno]),
                })
    return told


def with_kit(actor_text: str, kit_dir: Path = KIT_DIR) -> str:
    """The program that runs from the Actor's ``program.py``: the kit's marked part, then the Actor's own under its mark."""
    return f"{kit_part(kit_dir)}\n\n{ACTOR_MARK}\n{actor_text.rstrip()}\n"


def split_kit(program_text: str) -> tuple[str | None, str]:
    """The kit's part and the Actor's of a program :func:`with_kit` made (the kit None when it holds none)."""
    marker = f"\n\n{ACTOR_MARK}\n"
    if not program_text.startswith(KIT_MARK) or marker not in program_text:
        return None, program_text
    kit, actor = program_text.split(marker, 1)
    return kit + "\n", actor


def program_parts(program_text: str) -> list[tuple[int, str]]:
    """The parts of a program :func:`with_kit` made, as the line each part's text starts at and its name (``kit/<file>`` or ``program.py``)."""
    parts: list[tuple[int, str]] = []
    for number, line in enumerate(program_text.splitlines(), start=1):
        found = _KIT_PART.match(line)
        if found:
            parts.append((number + 1, f"kit/{found.group(1)}"))
        elif line == ACTOR_MARK:
            parts.append((number + 1, PROGRAM))
    return parts or [(1, PROGRAM)]


def relocate(message: str, program_text: str) -> str:
    """``message`` with every ``program.py, line N`` of the program with the kit told as a line of the kit's file or of the Actor's own program."""
    parts = program_parts(program_text)

    def told(match: re.Match[str]) -> str:
        line = int(match.group(2))
        start, name = parts[0]
        for first, part in parts:
            if line >= first:
                start, name = first, part
        return f"{name}, line {max(1, line - start + 1)}"

    return _LINE.sub(told, message)


def kit_bindings(actor_text: str) -> list[str]:
    """The refusal of a program that defines or binds a name of the kit's (a name that begins ``kit_`` or ``KIT_``); empty when it does not."""
    try:
        found = [(name, line) for name, line in _top_level_names(actor_text) if name.startswith(KIT_PREFIXES)]
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return []  # the check of the program says what is wrong with it
    if not found:
        return []
    named = ", ".join(f"`{name}` (line {line})" for name, line in found)
    return [
        f"program.py: {named}: a name that begins with `kit_` or `KIT_` is the kit's. The program may not define or bind "
        "one: to change a kit function, copy it under a name of your own and call that"
    ]


def kit_log_named(actor_text: str, kit_dir: Path = KIT_DIR) -> list[str]:
    """The refusal of a program that names what its kit reserves (:func:`kit_reserved`: the log behind ``kit_note``); empty when it names none."""
    reserved = kit_reserved(kit_dir)
    try:
        found = sorted({(node.id, node.lineno) for node in ast.walk(ast.parse(actor_text)) if isinstance(node, ast.Name) and node.id in reserved}) if reserved else []
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return []  # the check of the program says what is wrong with it
    if not found:
        return []
    named = ", ".join(f"`{name}` (line {line})" for name, line in found)
    return [
        f"program.py: {named}: the log behind `kit_note` is the kit's alone. Keep a value with `kit_note` and read what was kept with `kit_notes()`, which gives a copy; "
        "for a log the program changes itself, use a list of its own. What the runs show of a skill is counted for the code the skill uses, and code that changes this log "
        "directly would belong to every skill that keeps a note"
    ]


# ------------------------------------------------------------------------------------------------ findings
@dataclasses.dataclass
class Findings:
    """What the check found: refusals (nothing runs while there is one) and notes (what runs otherwise than written)."""

    refusals: list[str] = dataclasses.field(default_factory=list)
    notes: list[str] = dataclasses.field(default_factory=list)
    filled: dict[str, list[str]] = dataclasses.field(default_factory=dict)
    monitor_dry: dict[str, Any] | None = None  # what calling the monitor on recorded steps showed (monitor_dry.dry_run)
    monitor_sources: dict[str, int] | None = None  # the monitor's numbers and choices: shown by a run held, or stated, not shown

    @property
    def ok(self) -> bool:
        return not self.refusals

    def text(self) -> str:
        lines = [f"{len(self.refusals)} refusal(s); nothing runs while there is one." if self.refusals else "No refusal: what is in the workspace can run."]
        lines += [f"- refused: {item}" for item in self.refusals]
        lines += [f"- note: {item}" for item in self.notes]
        if self.monitor_sources is not None:
            lines.append(f"- the monitor's numbers and choices: {self.monitor_sources['shown']} shown by a run you hold, "
                         f"{self.monitor_sources['stated_not_shown']} {forms.STATED}")
        for name, paths in self.filled.items():
            if paths:
                shown = ", ".join(paths[:12]) + (f" and {len(paths) - 12} more" if len(paths) > 12 else "")
                lines.append(f"- the Host wrote in {name}: {shown}")
        return "\n".join(lines)

    def describe(self) -> dict[str, Any]:
        return dataclasses.asdict(self)


GIVEN_CHARS = 160
_WHERE = re.compile(r"^(?:skill `(?P<skill>[^`]+)`|(?P<path>[A-Za-z_][A-Za-z0-9_]*(?:\[\d+\])?))(?P<rest>(?:\.[A-Za-z_][A-Za-z0-9_]*|\[\d+\])*): ")


def given(value: Any) -> str:
    """What was refused, as it was given: one line of JSON of at most :data:`GIVEN_CHARS` characters."""
    text = json.dumps(value, ensure_ascii=False, default=str)
    return text if len(text) <= GIVEN_CHARS else text[:GIVEN_CHARS] + "..."


def with_given(refusal: str, model: Any) -> str:
    """A refusal that names a place of the declaration, with what stands there (``given: ...``) when it does not say so
    itself; any other refusal as it is. ``model``: the declaration as the Actor wrote it."""
    found = _WHERE.match(refusal)
    if found is None or not isinstance(model, Mapping):
        return refusal
    path = re.findall(r"[A-Za-z_][A-Za-z0-9_]*|\[\d+\]", (found.group("path") or "") + (found.group("rest") or ""))
    value: Any = model
    if found.group("skill") is not None:
        value = next((item for item in model.get("skills") or () if isinstance(item, Mapping) and item.get("name") == found.group("skill")), None)
    for part in path:
        if part.startswith("["):
            index = int(part[1:-1])
            value = value[index] if isinstance(value, list) and index < len(value) else None
        else:
            value = value.get(part) if isinstance(value, Mapping) else None
    if value is None or value is model or isinstance(value, Mapping | list) and not path or (isinstance(value, str) and f"`{value}`" in refusal):
        return refusal
    return f"{refusal} (given: {given(value)})"


@dataclasses.dataclass
class Built:
    """The four files that would run, Host-completed, the Actor's own as written, and what the check found."""

    findings: Findings
    actor_program: str | None = None
    program: str | None = None
    model: str | None = None
    monitor_source: str | None = None
    monitor_spec: str | None = None
    notes: str | None = None
    actor_files: dict[str, bytes] = dataclasses.field(default_factory=dict)
    claims: dict[str, Any] = dataclasses.field(default_factory=dict)  # forms.claim_ledger: each claim's identity and evidence


def _read(out: Path, name: str, findings: Findings) -> bytes | None:
    path = out / name
    if path.is_symlink() or (path.exists() and not path.is_file()):
        findings.refusals.append(f"{name}: not a regular file: nothing is taken from it")
        return None
    if not path.is_file():
        return None
    data = path.read_bytes()
    if len(data) > MAX_FILE_BYTES:
        findings.refusals.append(f"{name}: {len(data)} bytes, more than the {MAX_FILE_BYTES} a file may be")
        return None
    return data


def _text_of(data: bytes | None, name: str, findings: Findings) -> str | None:
    if data is None:
        return None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        findings.refusals.append(f"{name}: not UTF-8 text")
        return None


def _monitor_refusals(source: str, spec_text: str) -> list[str]:
    """What the freeze (``bundle_hash_of_plan``) and the monitor worker would refuse of a monitor, found without running it."""
    found: list[str] = []
    try:
        spec_from_json(spec_text)
    except ValueError as error:
        text = str(error)
        found.append(text if text.startswith(MONITOR_SPEC) else f"{MONITOR_SPEC}: {text}")
    try:
        declare_monitor(source)
    except ValueError as error:
        found.append(f"{MONITOR}: {error}")
    else:
        try:  # what the monitor worker's executor checks before it runs anything (isolation/loading.load_monitor_function)
            tree = ast.parse(source, mode="exec")
            check_tree(tree)
            compile(tree, SOURCE_FILE, "exec")
        except (SyntaxError, ValueError, RecursionError, MemoryError) as error:
            found.append(f"{MONITOR}: the monitor source was refused: program rejected: {error}")
    return found


def _check_plan_seed(root: Path) -> EpisodePlan:
    """A seed plan for the scratch session of a check: nothing is run from it, only what it names is replaced."""
    seed = root / "seed.py"
    seed.write_text("result = None\n", encoding="utf-8")
    return EpisodePlan(name="check", purpose="development_collection", suite="check", task_id=0, task_name="check", init_mode="seeded",
                       seed=0, program=seed, program_sha256=_sha256(seed.read_bytes()), step_budget=1, wall_clock_s=1.0)


def build(
    out_dir: Path | str,
    *,
    task: str,
    tool_names: Sequence[str],
    evidence_runs: Sequence[forms.FormalRun] = (),
    held_runs: Sequence[str] = (),
    kit_dir: Path = KIT_DIR,
    package_dir: Path | None = None,
    because: bool = False,
) -> Built:
    """The files that would run from the Actor's ``out`` and the refusals found before any of today's checks; see :func:`check`.

    ``held_runs``: the names of the runs the Actor holds, which a citation of the monitor's declaration may name. ``because``: see :func:`friday_one.forms.complete_model`."""
    out = Path(out_dir)
    findings = Findings()
    built = Built(findings=findings)
    raw = {name: _read(out, name, findings) for name in (*HANDS_OVER, NOTES)}
    built.actor_files = {name: data for name, data in raw.items() if data is not None}
    actor_program = _text_of(raw[PROGRAM], PROGRAM, findings)
    model_text = _text_of(raw[MODEL], MODEL, findings)
    monitor_source = _text_of(raw[MONITOR], MONITOR, findings)
    spec_text = _text_of(raw[MONITOR_SPEC], MONITOR_SPEC, findings)
    built.notes = _text_of(raw[NOTES], NOTES, findings)
    if raw[PROGRAM] is None and not any(item.startswith(f"{PROGRAM}:") for item in findings.refusals):
        findings.refusals.append("the actor handed over no program.py: there is nothing to run")  # development.py:843
    if actor_program is not None:
        built.actor_program = actor_program
        findings.refusals.extend(kit_bindings(actor_program) or kit_log_named(actor_program, kit_dir))
        built.program = with_kit(actor_program, kit_dir)
    if raw[MODEL] is None and not any(item.startswith(f"{MODEL}:") for item in findings.refusals):
        findings.refusals.append(f"the session had to hand over a skill model and handed over no {MODEL}: no episode is planned")  # development.py:1598
    if model_text is not None:
        slim, problem = skill_models.parse(model_text)
        if problem is not None:
            findings.refusals.append(problem)
        else:
            findings.notes.extend(forms.model_notes(slim))
            program_for_forms = built.program or ""
            # The identity of a claim is read on what runs: the package's files first when one is given, then the program.
            running = skill_package.assemble(package_dir, program_for_forms) if package_dir is not None and built.program is not None else program_for_forms
            monitor = (monitor_source, spec_text) if monitor_source is not None and spec_text is not None else None
            # Which runs count, and what the planner is handed of them, are the campaign's (``evidence.*``, carried by ``evidence_runs``):
            # with every default the ledger is ``forms.claim_ledger`` and the declaration has no entry of evidence (Friday 1.0).
            declared = forms.complete_model(slim, task=task, program=program_for_forms, because=because)[0]
            complete = written_out(declared, package_dir) if applicability.scheme_of(evidence_runs) == 3 else None
            built.claims = applicability.ledger(evidence_runs, running, declared, monitor=monitor, environment=forms.ENVIRONMENT, declaration=complete)
            evidence = {label: {"support": entry["support"], "counterexamples": entry["counterexamples"]} for label, entry in built.claims.items()}
            scoped = applicability.planner_evidence(evidence_runs, running, declared, monitor=monitor, environment=forms.ENVIRONMENT, declaration=complete)
            full, filled = forms.complete_model(slim, task=task, program=program_for_forms, evidence=evidence, scoped=scoped, because=because,
                                                attribution=applicability.attribution_of(evidence_runs))
            findings.filled[MODEL] = filled
            built.model = json.dumps(full, indent=1, ensure_ascii=False) + "\n"
            findings.refusals.extend(_wiring_refusals(full, package_dir, evidence_runs, running))
    # The monitor is the Actor's own and required, as revision_plan requires it; the kit's skeleton unchanged is none.
    if raw[MONITOR] is None or raw[MONITOR_SPEC] is None:
        missing = [name for name in (MONITOR, MONITOR_SPEC) if raw[name] is None]
        findings.refusals.append(f"the session had to hand over a monitor and handed over no {' and no '.join(missing)}: no episode is planned")  # development.py:1714
    findings.refusals.extend(skeleton_refusals(monitor_source, spec_text, kit_dir))
    if monitor_source is not None and spec_text is not None:
        slim_spec, problem = None, None
        try:
            slim_spec = json.loads(spec_text)
        except ValueError as error:
            problem = f"{MONITOR_SPEC} is not JSON: {error}"
        if problem is not None:
            findings.refusals.append(problem)
        else:
            full_spec, filled, sources = forms.complete_monitor(slim_spec, held_runs=held_runs)
            findings.filled[MONITOR_SPEC] = filled
            findings.monitor_sources = {"shown": sources["shown"], "stated_not_shown": sources["stated_not_shown"]}
            findings.notes.extend(sources["notes"])
            built.monitor_spec = json.dumps(full_spec, indent=1, ensure_ascii=False) + "\n"
            built.monitor_source = monitor_source
            findings.refusals.extend(_monitor_refusals(monitor_source, built.monitor_spec))
    return built


def written_out(model: Mapping[str, Any], package_dir: Path | None) -> str | None:
    """A declaration with every skill it takes by name written out from ``package_dir``, the package its program is assembled
    with: what a claim's identity under scheme 3 reads beside the program (:func:`friday_one.forms.live_record`). None where
    it cannot be written out: the check of the declaration says why, and an identity read without one leaves nothing out."""
    try:
        return skill_package.expand_declaration(json.dumps(model), package_dir)[0]
    except (OSError, ValueError):
        return None


def _wiring_refusals(model: Any, package_dir: Path | None, runs: Sequence[forms.FormalRun], program: str) -> list[str]:
    """A fact wired to a port of a library skill (``ports`` of a reference) that was observed in another form than the port
    expects (:func:`friday_agent.skill_instance.agreement`). Read are the runs whose ``observe`` is the one handed over, to
    the code it reaches: an earlier one may have returned something else under the name. What else keeps a reference from
    being an instance needs no observation and is told where the declaration is expanded."""
    from friday_one.curation import candidates

    skills = model.get("skills") if isinstance(model, Mapping) else None
    if package_dir is None or not isinstance(skills, list) or not any(isinstance(skill, Mapping) and forms.SHARED in skill and skill.get(skill_instance.PORTS) for skill in skills):
        return []
    text = json.dumps(model)
    try:
        skill_package.expand_declaration(text, package_dir)
    except ValueError:
        return []
    mine = forms.closure_identity(program, [model.get("observe")])
    rows: list[dict[str, Any]] = []
    for run in runs:
        ran = skill_models.parse(run.model)[0]
        if isinstance(ran, Mapping) and ran.get("observe") == model.get("observe") and forms.closure_identity(run.program, [ran.get("observe")]) == mine:
            rows.extend(forms.planner_rows(run.record))
    observed = candidates.forms_of(rows)
    try:
        skill_package.expand_declaration(text, package_dir, observed)
    except ValueError as problem:
        return [str(problem)]
    return []


def _code_of(source: str | None) -> str | None:
    """A module's code without its docstrings and comments, or None when it is not Python."""
    if source is None:
        return None
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return None
    for node in ast.walk(tree):
        body = getattr(node, "body", None)
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and body and isinstance(body[0], ast.Expr) \
                and isinstance(body[0].value, ast.Constant) and isinstance(body[0].value.value, str):
            node.body = body[1:] or [ast.Pass()]
    return ast.dump(tree)


def skeleton_refusals(source: str | None, spec_text: str | None, kit_dir: Path = KIT_DIR) -> list[str]:
    """A monitor file that is the kit's skeleton unchanged (its code without docstrings and comments; its declaration
    as JSON) is refused: the monitor is the Actor's own."""
    kit_source, kit_spec = kit_monitor(kit_dir)
    found = []
    code = _code_of(source)
    if code is not None and code == _code_of(kit_source):
        found.append(f"the session had to hand over a monitor of its own and handed over the kit's skeleton unchanged as {MONITOR}: no episode is planned")
    try:
        spec = None if spec_text is None else json.loads(spec_text)
    except ValueError:
        spec = None
    if spec is not None and spec == kit_spec:
        found.append(f"the session had to hand over a monitor of its own and handed over the kit's skeleton unchanged as {MONITOR_SPEC}: no episode is planned")
    return found


# ------------------------------------------------------------------------------------------------ the session
def _private(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(data)


def handover_record(
    label: str,
    *,
    task: str,
    tool_names: Sequence[str],
    package: Mapping[str, Any] | None,
    account_required: bool,
    exported: Mapping[str, str | Path],
    extra: Mapping[str, Any] | None = None,
    kit_dir: Path = KIT_DIR,
) -> dict[str, Any]:
    """``handover.json`` of a submission: the keys ``development`` reads (module documentation) and what identifies the submission."""
    told: dict[str, Any] = {
        "session": label,
        "framework_version": FRAMEWORK_VERSION,
        "friday_one": VERSION,
        "language": task,
        "hands_over": list(HANDS_OVER),
        "skill_model": True,
        "monitor_required": True,
        "account_required": bool(account_required),
        "tool_names": sorted(tool_names),
        "exported": {name: {"public_record": str(path)} for name, path in sorted(exported.items())},
        "kit": {"kit_sha256": kit_sha256(kit_dir), "files": {item.name: item.sha256 for item in kit_files(kit_dir)}},
        "time": time.time(),
    }
    if package:
        told["package"] = dict(package)
    if extra:
        told["submission"] = dict(extra)
    return told


def _materialize(where: Places, label: str, built: Built, handover: Mapping[str, Any]) -> Path:
    directory = where.host_only / "dev" / label
    development._session_dir(where, label)  # the name check of a session: letters and digits
    if directory.exists():
        raise FileExistsError(f"a session {label} is on record already: a label names one submission")
    directory.mkdir(parents=True, mode=0o700)
    out = directory / "actor_out"
    files = {PROGRAM: built.program, MODEL: built.model, MONITOR: built.monitor_source, MONITOR_SPEC: built.monitor_spec, NOTES: built.notes}
    for name, text in files.items():
        if text is not None:
            _private(out / name, text.encode("utf-8"))
    for name, data in built.actor_files.items():
        _private(directory / "actor_in" / name, data)
    record = {
        "label": label,
        "filled": built.findings.filled,
        "notes": built.findings.notes,
        "monitor_sources": built.findings.monitor_sources,
        "claims": built.claims,
        "actor_in": {name: _sha256(data) for name, data in sorted(built.actor_files.items())},
        "actor_out": {name: _sha256(text) for name, text in sorted(files.items()) if text is not None},
    }
    _private(directory / "forms.json", (json.dumps(record, indent=1, sort_keys=True) + "\n").encode("utf-8"))
    _private(directory / "handover.json", (json.dumps(dict(handover), indent=1, sort_keys=True, default=str) + "\n").encode("utf-8"))
    return directory


def _today(where: Places, label: str, tool_names: Sequence[str], seed_plan: EpisodePlan) -> list[str]:
    """Today's static refusals of a session directory, run as ``cycle_core`` runs them before a run."""
    directory = where.host_only / "dev" / label
    try:
        plan = development.revision_plan(where, session=label, name=f"{label}-check", seed_plan=seed_plan, bounds=Bounds())
    except (ValueError, OSError) as refused:
        return [str(refused), *_beside(directory, tool_names)]
    found = development.hand_over_refusals(plan, tool_names)
    found += development.account_refusals(directory, plan)
    found += development.shared_refusals(where, label)
    return found


def _beside(directory: Path, tool_names: Sequence[str]) -> list[str]:
    """What else the check would refuse of a session no plan could be made of, so that one refusal hides no other: the
    program and the skills the Actor declares itself, without what only a package gives (a name the program takes from the
    package is not told as missing: with one, only the skills' own form is read)."""
    try:
        out = directory / "actor_out"
        program = (out / PROGRAM).read_text(encoding="utf-8")
        model = json.loads((out / MODEL).read_text(encoding="utf-8"))
        own = [skill for skill in model["skills"] if forms.SHARED not in skill]
        found = skill_models.check(json.dumps({**model, "skills": own}), program, tool_names) if own else []
        packaged = bool(json.loads((directory / "handover.json").read_text(encoding="utf-8")).get("package"))
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return []
    return [item for item in found if not (packaged and "names that nothing gives it" in item) and not (packaged and "defines no function" in item)]


def check(
    out_dir: Path | str,
    *,
    task: str,
    tool_names: Sequence[str],
    where: Places | None = None,
    package: Mapping[str, Any] | None = None,
    account_required: bool = False,
    evidence_runs: Sequence[forms.FormalRun] = (),
    held_runs: Sequence[str] = (),
    scratch: Path | str | None = None,
    kit_dir: Path = KIT_DIR,
    keep: dict[str, str] | None = None,
    monitor_record: Path | str | None = None,
    because: bool = False,
) -> Findings:
    """Every static refusal of what is in ``out_dir``, at once, in today's words; nothing of the program runs. With a
    ``monitor_record`` (the public record of a run the Actor holds) the monitor is called on recorded steps of it, in the
    sandboxed worker of a run, and one that raises every time is refused (:mod:`friday_one.monitor_dry`).

    ``where`` is needed only with a ``package``: the registered package is read from its places. The scratch session
    is written in a new directory under ``scratch`` (default: the system's) and removed afterwards. ``keep``: a dict that
    is given the ``program`` and the ``model`` a run would take (a package's files and entries in them) when nothing is refused.
    """
    package_dir = development._package_dir(where, package["label"]) if package and where is not None else None
    built = build(out_dir, task=task, tool_names=tool_names, evidence_runs=evidence_runs, held_runs=held_runs, kit_dir=kit_dir, package_dir=package_dir, because=because)
    findings = built.findings
    if monitor_record is not None and built.monitor_source is not None and built.monitor_spec is not None and not _monitor_refusals(built.monitor_source, built.monitor_spec):
        findings.monitor_dry = monitor_dry.dry_run(built.monitor_source, built.monitor_spec, monitor_record)
        findings.refusals.extend(monitor_dry.refusals(findings.monitor_dry))
        findings.notes.extend(monitor_dry.notes(findings.monitor_dry))
    if built.program is None or built.model is None:
        return findings
    if scratch is not None:
        Path(scratch).mkdir(parents=True, exist_ok=True, mode=0o700)
    root = Path(tempfile.mkdtemp(prefix="check-", dir=None if scratch is None else str(scratch)))
    try:
        places = Places(root=root / "run", config=root / "config")
        if package:
            if where is None:
                raise ValueError("a check with a package reads the registered package from the places of the run: none are given")
            source = development._package_dir(where, package["label"])
            shutil.copytree(source, development._package_dir(places, package["label"]))
        handover = handover_record("check", task=task, tool_names=tool_names, package=package, account_required=account_required, exported={}, kit_dir=kit_dir)
        monitorless = dataclasses.replace(built)
        if monitorless.monitor_source is None or monitorless.monitor_spec is None:
            monitorless.monitor_source = monitorless.monitor_spec = None  # refused already; today's check is of the program and the model
            handover = {**handover, "monitor_required": False}
        _materialize(places, "check", monitorless, handover)
        today = _today(places, "check", tool_names, _check_plan_seed(root))
        program = (places.host_only / "dev" / "check" / "actor_out" / PROGRAM).read_text(encoding="utf-8")
        slim = skill_models.parse(built.actor_files[MODEL].decode("utf-8"))[0]  # as the Actor wrote it: what was refused is shown so
        findings.refusals.extend(with_given(relocate(item, program), slim) for item in today if item not in findings.refusals)
        if not findings.refusals:
            findings.notes.extend(relocate(item, program) for item in skill_models.notes(built.model, program))
            if keep is not None:
                keep["program"], keep["model"] = running(places.host_only / "dev" / "check")
    finally:
        shutil.rmtree(root, ignore_errors=True)
    return findings


def running(submission_dir: Path | str) -> tuple[str, str]:
    """The program and the declaration a run of a submission takes: with the package's files and entries when one was given."""
    directory = Path(submission_dir)
    return tuple((place if place.is_file() else directory / "actor_out" / name).read_text(encoding="utf-8")  # type: ignore[return-value]
                 for name in (PROGRAM, MODEL) for place in (directory / development.ASSEMBLED_DIR / name,))


def write(
    where: Places,
    out_dir: Path | str,
    label: str,
    *,
    task: str,
    tool_names: Sequence[str],
    package: Mapping[str, Any] | None = None,
    account_required: bool = False,
    exported: Mapping[str, str | Path] | None = None,
    evidence_runs: Sequence[forms.FormalRun] = (),
    held_runs: Sequence[str] = (),
    extra: Mapping[str, Any] | None = None,
    kit_dir: Path = KIT_DIR,
    because: bool = False,
) -> Path:
    """Write what is in ``out_dir`` as the development session ``label`` (letters and digits) of ``where``; its directory.

    ``ValueError`` with the refusals when the files cannot be written as one (a missing or unreadable file); the
    full static check is :func:`check`, which a caller runs first. ``FileExistsError`` for a label used before.
    """
    package_dir = development._package_dir(where, package["label"]) if package else None
    built = build(out_dir, task=task, tool_names=tool_names, evidence_runs=evidence_runs, held_runs=held_runs, kit_dir=kit_dir, package_dir=package_dir, because=because)
    if built.program is None or built.model is None or built.monitor_source is None or built.monitor_spec is None:
        raise ValueError("nothing is written: " + "; ".join(built.findings.refusals or ["the four files are not all there"]))
    handover = handover_record(label, task=task, tool_names=tool_names, package=package, account_required=account_required,
                               exported=exported or {}, extra=extra, kit_dir=kit_dir)
    return _materialize(where, label, built, handover)


def plan_of(where: Places, submission_dir: Path | str, *, seed_plan: EpisodePlan, bounds: Bounds, name: str,
            plan_fields: Mapping[str, Any] | None = None, seed: int | None = None) -> EpisodePlan:
    """``development.revision_plan`` of a submission, from ``seed_plan`` with the campaign's execution fields (``execution_fields``)."""
    session = _session_of(where, submission_dir)
    seeded = dataclasses.replace(seed_plan, **dict(plan_fields or {}))
    return development.revision_plan(where, session=session, name=name, seed_plan=seeded, seed=seed, bounds=bounds)


def _session_of(where: Places, submission_dir: Path | str) -> str:
    directory = Path(submission_dir)
    if directory.resolve().parent != (where.host_only / "dev").resolve():
        raise ValueError(f"{directory} is not a session directory of {where.host_only / 'dev'}")
    return directory.name


def freeze(
    where: Places,
    submission_dir: Path | str,
    label: str,
    *,
    seed_plan: EpisodePlan,
    bounds: Bounds,
    by: str,
    note: str,
    plan_fields: Mapping[str, Any] | None = None,
    hasher: Any = None,
) -> dict[str, Any]:
    """``development.freeze_bundle`` of a submission before any run, under ``label``: the record ``frozen-<label>.json``.

    The plan is the one :func:`plan_of` gives; the formal run must be planned with the same seed plan, bounds and
    fields (``check_plan``), or its bundle is not the frozen one and the run is refused.
    """
    session = _session_of(where, submission_dir)
    plan = plan_of(where, submission_dir, seed_plan=seed_plan, bounds=bounds, name=f"{label}-frozen", plan_fields=plan_fields)
    return development.freeze_bundle(where, session=session, episode=None, by=by, note=note, label=label, bundle_hash_of=hasher, plan=plan)


def formal_run(name: str, record: Path | str, submission_dir: Path | str) -> forms.FormalRun:
    """A formal run of a submission, for :func:`forms.claim_ledger`: its name, its public record, and what ran: the program
    (assembled with the package when one was given), the declaration, the monitor and the framework of the hand-over."""
    directory = Path(submission_dir)
    out = directory / "actor_out"
    assembled = directory / "assembled" / PROGRAM
    program = (assembled if assembled.is_file() else out / PROGRAM).read_text(encoding="utf-8")
    monitor = None
    if (out / MONITOR).is_file() and (out / MONITOR_SPEC).is_file():
        monitor = ((out / MONITOR).read_text(encoding="utf-8"), (out / MONITOR_SPEC).read_text(encoding="utf-8"))
    environment = None
    try:
        handover = json.loads((directory / "handover.json").read_text(encoding="utf-8"))
        environment = {key: handover.get(key) for key in forms.ENVIRONMENT}
    except (OSError, ValueError):
        pass
    model = (out / MODEL).read_text(encoding="utf-8")
    try:  # what the kit wrote out with the package it assembled this very program with
        declaration = forms.with_shared(model, (directory / "assembled" / MODEL).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        declaration = model
    return forms.FormalRun(name=name, record=Path(record), program=program, model=model, monitor=monitor, environment=environment, declaration=declaration)
