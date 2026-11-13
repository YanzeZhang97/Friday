"""Versions of what runs in an episode.

A run is one *bundle*: the program, the declared monitors (declaration and
code), the list of public tools the program is given, the framework and the
upstream package under it. :func:`build_manifest` names every part by a hash
and the whole by one ``bundle_hash``. Parts are never mixed: a run is started
for one bundle hash, and what was established about a monitor
(:func:`validation_state`) holds for the bundle hash it names and for no
other. Any change of a part -- one character of the program, one threshold of
a monitor, the wording of a tool's documentation, one line of the framework or
of upstream -- gives another bundle, for which earlier validations are stale.

Limits, mode, task and initial state are the configuration of a run, not part
of the bundle.

A code hash covers the Python sources below a package directory. Data files
(robot descriptions, default configurations) are outside it.
"""

from __future__ import annotations

import hashlib
import importlib.metadata
import importlib.util
import json
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from friday_agent import FRAMEWORK_VERSION
from friday_agent.monitoring import MonitorSpec

UPSTREAM_PACKAGE = "cap_harness"
VALIDATION_STATES = ("validated", "stale", "unvalidated")


def text_hash(text: str) -> str:
    """SHA-256 of the text as UTF-8."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def canonical_hash(value: Any) -> str:
    """SHA-256 of plain data in one canonical JSON form."""
    text = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
    return hashlib.sha256(text.encode("ascii")).hexdigest()


def tree_hash(root: Path) -> str:
    """Hash of the Python sources below ``root``: their relative names and their contents."""
    root = Path(root)
    files = sorted(
        (path.relative_to(root).as_posix(), path)
        for path in root.rglob("*.py")
        if path.is_file() and "__pycache__" not in path.relative_to(root).parts
    )
    if not files:
        raise ValueError(f"no Python source below {root}")
    digest = hashlib.sha256()
    for name, path in files:
        digest.update(name.encode("utf-8"))
        digest.update(b"\0")
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def framework_version() -> dict[str, str]:
    """Declared version of this package and the hash of its code as it is on disk."""
    return {
        "name": "friday_agent",
        "version": FRAMEWORK_VERSION,
        "code_hash": tree_hash(Path(__file__).resolve().parent),
    }


def upstream_version() -> dict[str, str]:
    """Installed version of ASPIRE v1's package and the hash of its code as it is on disk.

    The hash, not the version number, tells a patched checkout from a pristine one.
    """
    found = importlib.util.find_spec(UPSTREAM_PACKAGE)
    if found is None or not found.submodule_search_locations:
        raise RuntimeError(f"{UPSTREAM_PACKAGE} is not installed as a package")
    return {
        "name": UPSTREAM_PACKAGE,
        "version": importlib.metadata.version(UPSTREAM_PACKAGE),
        "code_hash": tree_hash(Path(next(iter(found.submodule_search_locations)))),
    }


def tool_entries(tool_specs: Iterable[Any]) -> tuple[dict[str, str], ...]:
    """Each public tool by its name, its place in the registry, its interface and its documentation."""
    entries = [
        {
            "name": spec.name,
            "layer": spec.layer,
            "capability": spec.capability,
            "signature": spec.documented_signature,
            "doc_hash": text_hash(spec.docstring),
        }
        for spec in tool_specs
    ]
    names = [entry["name"] for entry in entries]
    if len(set(names)) != len(names):
        raise ValueError("a tool is listed more than once")
    return tuple(sorted(entries, key=lambda entry: entry["name"]))


def build_manifest(
    *,
    program_source: str,
    monitors: Iterable[tuple[MonitorSpec, Any]],
    tool_specs: Iterable[Any],
    framework: Mapping[str, str] | None = None,
    upstream: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Name every part of a run and the whole of it.

    The monitors are listed in the order they are declared in: when two of
    them ask for the same kind of thing on one step, the first is acted on.
    The code of a monitor is hashed from the source it was loaded from, so a
    monitor that carries no source cannot be part of a bundle.
    """
    if not isinstance(program_source, str) or not program_source.strip():
        raise ValueError("the program source must be a non-empty string")
    declared = []
    for spec, function in monitors:
        source = getattr(function, "source", None)
        if not isinstance(source, str) or not source.strip():
            raise ValueError(f"monitor {spec.name} was not loaded from source: its code cannot be versioned")
        declared.append({"name": spec.name, "spec_hash": spec.content_hash(), "code_hash": text_hash(source)})
    tools = tool_entries(tool_specs)
    body: dict[str, Any] = {
        "program_hash": text_hash(program_source),
        "monitors": tuple(declared),
        "tools": tools,
        "tool_list_hash": canonical_hash(tools),
        "framework": dict(framework) if framework is not None else framework_version(),
        "upstream": dict(upstream) if upstream is not None else upstream_version(),
    }
    return {**body, "bundle_hash": canonical_hash(body)}


def validation_state(spec: MonitorSpec, bundle_hash: str) -> str:
    """What the declared validation of a monitor is worth for the bundle that is about to run.

    ``validated`` needs a status that says so, names this bundle and points at
    the record of the validation. A status that names another bundle is
    ``stale``. Everything else is ``unvalidated``.
    """
    status = spec.validation_status
    declared = status.get("bundle_hash")
    record = status.get("ref")
    if (
        status.get("state") != "validated"
        or not (isinstance(declared, str) and declared)
        or not (isinstance(record, str) and record)
    ):
        return "unvalidated"
    return "validated" if declared == bundle_hash else "stale"
