"""Where every function of a frozen program comes from (design §6): ``provenance.json`` of a bundle.

Each top-level function of the program as it ran (the kit prepended by :func:`friday_one.submissions.with_kit`, then
the Actor's own part) is listed with its lines, the SHA-256 of its source and one origin, derived on the Host from the
sources and the releases on file (no form of the Actor's, nothing that refuses a program):

* ``kit@<sha>``: a function of the kit's own part (or a copy byte-identical to one), as the kit's digest names it;
* ``kit_adapted:<kit name>``: a function of the Actor's part derived from a kit function: the same body under another
  name, or an edited copy (the kit's rule: to change a kit function, copy it under a name of your own);
* ``library:<entry>@<version>``: a function the program has from the library release it was linked against, unchanged;
* ``library_adapted:<entry>@<version>:<name>``: a local copy of a library function under another name, its body the
  same or edited, or under its own name and edited (``?`` for entry or version the releases on file do not tell);
* ``task``: written for this task.

A copy is found by its body: the same normalized body, or, for an edited one, a name that holds the original's and a
similar body, or a very similar body of some length (``adapted_from``: the original, how, the similarity).

A library's code reaches a program in three ways (:func:`by_way`): **linked by name** (the program or its declaration
names it and the package runs), **copied unchanged** into the program's own text, **copied and edited**. A count of calls by name sees
the first alone. The Host's record of a final program (``provenance/T<k>.json``) knows what the program is linked against and
nothing else of the library; :func:`completed` adds to it the copies of the release's other functions.

Run-time calls by origin: the call watch of the program's runs (``shared_calls`` of their summaries) counts calls of
library functions only; calls of kit and task functions are not recorded (``runtime_note`` says so).
"""

from __future__ import annotations

import ast
import hashlib
import json
import os
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from friday_one.events import dumps


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _body(node: ast.AST) -> str:
    """A function's body without its name, documentation or position: what a copy under another name keeps."""
    copy = ast.parse(ast.unparse(node)).body[0]
    if isinstance(copy, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        copy.name = "_"
        if copy.body and isinstance(copy.body[0], ast.Expr) and isinstance(getattr(copy.body[0], "value", None), ast.Constant) and isinstance(copy.body[0].value.value, str):
            copy.body = copy.body[1:] or [ast.Pass()]
    return ast.unparse(copy)


def functions_of(text: str) -> list[dict[str, Any]]:
    """Top-level functions and classes of ``text``: name, first and last line, source digest, body digest."""
    found = []
    for node in ast.parse(text).body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            source = ast.get_source_segment(text, node) or ast.unparse(node)
            found.append({"name": node.name, "lines": [node.lineno, node.end_lineno], "sha256": _sha(source), "body_sha256": _sha(_body(node))})
    return found


def names_in(text: str) -> list[str]:
    """The names of the top-level functions and classes of ``text``."""
    return [node.name for node in ast.parse(text).body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))]


def _part_of(line: int, parts: list[tuple[int, str]]) -> str:
    current = parts[0][1] if parts else "program.py"
    for start, name in parts:
        if line >= start:
            current = name
    return current


SIMILAR_WITH_NAME = 0.6  # an edited copy whose name holds the original's
SIMILAR_BY_BODY = 0.85  # an edited copy under an unrelated name
SHORTEST_BODY = 80  # characters of a normalized body below which a body alone says nothing


def _stem(name: str) -> str:
    for prefix in ("kit_", "lib_", "KIT_"):
        if name.startswith(prefix):
            return name[len(prefix):]
    return name


def _named_after(copy: str, original: str) -> bool:
    """Whether ``copy``'s name holds ``original``'s (whole, or its stem as whole ``_``-separated words)."""
    if original in copy:
        return True
    stem, words = _stem(original), copy.split("_")
    parts = stem.split("_")
    return len(stem) >= 4 and any(words[i:i + len(parts)] == parts for i in range(len(words)))


UNCHANGED = ("copy under its own name, unchanged", "copy under another name, the body unchanged")


def _adapted_from(function: Mapping[str, Any], body: str, originals: list[dict[str, Any]]) -> dict[str, Any] | None:
    """The original a function of the Actor's part was copied from, or None: the same body, else the best edited match. A
    library function's edited copy may keep its name (until Friday 1.0.1 such a copy was passed over: it read as the task's
    own, or as a copy of the next best)."""
    import difflib

    best = None
    for original in originals:
        same_name = original["name"] == function["name"]
        if original["body_sha256"] == function["body_sha256"]:
            return {**original["told"], "how": UNCHANGED[not same_name], "similarity": 1.0}
        named = same_name or _named_after(function["name"], original["name"])
        if not named and len(original["body"]) < SHORTEST_BODY:
            continue
        matcher = difflib.SequenceMatcher(None, body, original["body"], autojunk=False)
        floor = SIMILAR_WITH_NAME if named else SIMILAR_BY_BODY
        if matcher.real_quick_ratio() < floor or matcher.quick_ratio() < floor:
            continue
        ratio = matcher.ratio()
        if ratio >= floor and (best is None or ratio > best["similarity"]):
            how = "edited copy under its own name" if same_name else "edited copy named after it" if named else "edited copy, its body similar"
            best = {**original["told"], "how": how, "similarity": round(ratio, 3)}
    return best


def _bodies(text: str) -> dict[str, str]:
    """Normalized body of each top-level function of ``text`` (:func:`_body`), by name."""
    told = {}
    for node in ast.parse(text).body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            told[node.name] = _body(node)
    return told


def of_program(program_text: str, *, kit: Mapping[str, str] | None = None, library: Mapping[str, Mapping[str, Any]] | None = None, library_version: str | None = None,
               runs: Iterable[Any] = (), releases: Iterable[Mapping[str, Any]] = ()) -> dict[str, Any]:
    """The provenance of one program.

    ``program_text``: the program as it ran (kit part and the Actor's part). ``kit``: kit function name -> its digest
    (default: the kit's own files, :func:`friday_one.submissions.kit_functions`). ``library``: what the program was
    linked against, function name -> ``{entry, version, source}``. ``runs``: the program's formal runs (the call watch
    of their summaries, ``shared_calls.entries_by_function``, counted by origin). ``releases``: library functions on
    file the Actor could have copied (``{name, entry, version, source}``), beside ``library``.
    """
    from friday_one.submissions import PROGRAM, program_parts

    if kit is None:
        from friday_one.submissions import kit_functions

        kit = {item["name"]: _sha(item["source"]) for item in kit_functions()}
    library = dict(library or {})
    library_bodies = {}
    for name, item in library.items():
        source = str(item.get("source") or "")
        if source.strip():
            for function in functions_of(source):
                if function["name"] == name:
                    library_bodies[function["body_sha256"]] = (name, item)
    parts = program_parts(program_text)
    bodies = _bodies(program_text) if program_text.strip() else {}
    known: list[dict[str, Any]] = []  # library functions on file, linked first
    for item in [*({**dict(item), "name": name} for name, item in library.items()), *releases]:
        source = str(item.get("source") or "")
        if not source.strip() or any(other["name"] == item.get("name") and other["told"].get("entry") == item.get("entry") for other in known):
            continue
        try:
            found = {function["name"]: function for function in functions_of(source)}
            normal = _bodies(source)
        except SyntaxError:
            continue
        if item.get("name") in found:
            known.append({"name": item["name"], "body_sha256": found[item["name"]]["body_sha256"], "body": normal[item["name"]],
                          "told": {"kind": "library", "name": item["name"], "entry": item.get("entry"), "version": item.get("version") or library_version}})
    functions = functions_of(program_text) if program_text.strip() else []
    kit_part = [{"name": f["name"], "body_sha256": f["body_sha256"], "body": bodies.get(f["name"], ""), "told": {"kind": "kit", "name": f["name"]}}
                for f in functions if _part_of(f["lines"][0], parts) != PROGRAM]
    kit_sha = {f["name"]: f["sha256"] for f in functions if _part_of(f["lines"][0], parts) != PROGRAM}
    listed = []
    for function in functions:
        part = _part_of(function["lines"][0], parts)
        adapted = None
        if part != PROGRAM:
            origin = f"kit@{kit.get(function['name'], function['sha256'])[:16]}"
        elif kit_sha.get(function["name"]) == function["sha256"]:  # a byte-identical copy of a kit function
            origin = f"kit@{kit.get(function['name'], function['sha256'])[:16]}"
        elif function["name"] in library and any(k["name"] == function["name"] and k["body_sha256"] == function["body_sha256"] for k in known):
            item = library[function["name"]]
            origin = f"library:{item.get('entry')}@{item.get('version') or library_version}"
        else:
            adapted = _adapted_from(function, bodies.get(function["name"], ""), kit_part + known)
            if adapted is None:
                origin = "task"
            elif adapted["kind"] == "kit":
                origin = f"kit_adapted:{adapted['name']}"
            else:
                origin = f"library_adapted:{adapted.get('entry') or '?'}@{adapted.get('version') or '?'}:{adapted['name']}"
        listed.append({**function, "part": part, "origin": origin, **({"adapted_from": adapted} if adapted is not None else {})})
    for name, item in library.items():  # linked and not in the program's text: the library's own modules
        if not any(function["name"] == name for function in listed):
            listed.append({"name": name, "lines": None, "sha256": _sha(str(item.get("source") or "")), "body_sha256": None, "part": "library",
                           "origin": f"library:{item.get('entry')}@{item.get('version') or library_version}"})
    by_origin: dict[str, int] = {}
    for function in listed:
        kind = function["origin"].split("@", 1)[0].split(":", 1)[0]
        by_origin[kind] = by_origin.get(kind, 0) + 1
    origin_of = {function["name"]: function["origin"].split("@", 1)[0].split(":", 1)[0] for function in listed}
    calls: dict[str, int] | None = None
    watched = 0
    for run in runs:
        summary = run.get("summary") if isinstance(run, Mapping) else getattr(run, "summary", None)
        shared = (summary or {}).get("shared_calls") if isinstance(summary, Mapping) else None
        if not isinstance(shared, Mapping):
            continue
        watched += 1
        calls = calls or {}
        for name, count in (shared.get("entries_by_function") or {}).items():
            kind = origin_of.get(str(name), "library")  # a library function the program reaches through another
            calls[kind] = calls.get(kind, 0) + int(count or 0)
    note = ("no call watch in the records of the program's runs" if calls is None
            else f"the call watch of {watched} runs counts calls of library functions only; calls of kit and task functions are not recorded")
    return {"functions": listed, "by_origin": by_origin, "library_version": library_version, "runtime_calls_by_origin": calls, "runtime_note": note}


def _read(path: Path) -> Any:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def release_identity(packages: Path, store_releases: Path, release: str | None, package: str | None) -> dict[str, Any]:
    """A library release by its id and digests: the store's release file (``L<n>.json``, its SHA-256; L0, the cold
    library, has none) and the package the Host registered for it (its label and manifest SHA-256)."""
    record = Path(store_releases) / f"{release}.json" if release else None
    registration = _read(Path(packages) / str(package) / "registration.json") if package else None
    return {"release": release,
            "release_file_sha256": hashlib.sha256(record.read_bytes()).hexdigest() if record is not None and record.is_file() else None,
            "package": package, "package_manifest_sha256": (registration or {}).get("manifest_sha256")}


def dependencies(bundle_dir: Path | str, offered: Iterable[Mapping[str, Any]] = ()) -> dict[str, Any] | None:
    """The library functions a bundle's assembled program carries (``assembled/reuse_record.json``: those reused
    unchanged, rewritten, or called from the Actor's code; and, by :func:`taken_from` with the package the record names,
    those a skill declared from the library's catalog brings, which that record does not know), each with the entry and
    version of the release that offers it (``offered``: the release's offers) and the SHA-256 of its copy in the assembled
    program. None when the bundle has no reuse record."""
    bundle_dir = Path(bundle_dir)
    record = _read(bundle_dir / "assembled" / "reuse_record.json")
    if not isinstance(record, Mapping):
        return None
    try:
        copies = {item["name"]: item for item in functions_of((bundle_dir / "assembled" / "program.py").read_text(encoding="utf-8"))}
    except (OSError, SyntaxError):
        copies = {}
    by_name: dict[str, Mapping[str, Any]] = {}
    for offer in offered:
        card = offer.get("card") or {}
        name = offer.get("name") or card.get("name")
        if name:
            by_name[str(name)] = {"entry": offer.get("entry") or card.get("entry"), "version": offer.get("version") or card.get("version"),
                                  "state": offer.get("state") or card.get("state")}
    called = dict(record.get("called_from_actor_code") or {})
    label = record.get("package_label")
    behind = taken_from(bundle_dir, bundle_dir.parent / "packages" / str(label) if label else None)
    names = sorted(behind | set(record.get("reused_unchanged") or ()) | set(record.get("rewritten") or ()) | set(called))
    functions = []
    for name in names:
        offer = by_name.get(name) or {}
        functions.append({"name": name, "entry": offer.get("entry"), "version": offer.get("version"), "state": offer.get("state"),
                          "copy_sha256": (copies.get(name) or {}).get("sha256"), "rewritten": name in set(record.get("rewritten") or ()),
                          "called_by": list((called.get(name) or {}).get("by") or ())})
    return {"package": record.get("package_label"), "assembled_sha256": record.get("assembled_sha256"), "functions": functions}


def owners_on_file(store_dir: Path | str, offered: Iterable[Mapping[str, Any]]) -> dict[str, dict[str, Any]]:
    """Whose each function of a release is, as the Host's record tells it: function -> ``{entry, version}`` of the first
    offer whose version has it (``store/entries/<entry>.json``), an entry's helpers with the entry."""
    owners: dict[str, dict[str, Any]] = {}
    for offer in offered:
        entry, version = offer.get("entry"), offer.get("version")
        kept = _read(Path(store_dir) / "entries" / f"{entry}.json") if entry else None
        record = next((item for item in (kept or {}).get("versions") or () if item.get("version") == version), None) or {}
        for name in (str(offer.get("name")), *(record.get("functions") or ())):
            owners.setdefault(str(name), {"entry": entry, "version": version})
    return owners


def library_on_file(package_dir: Path | str, offered: Iterable[Mapping[str, Any]] = (), owners: Mapping[str, Mapping[str, Any]] | None = None) -> dict[str, dict[str, Any]]:
    """The library functions of a release's package (``library.py`` and any other file its manifest names), each with
    the entry and version of its owner (:func:`owners_on_file`), else those the release's offers give its name:
    name -> ``{name, entry, version, source}``."""
    package_dir = Path(package_dir)
    manifest = _read(package_dir / "package.json") or {}
    files = [str(item.get("path") if isinstance(item, Mapping) else item) for item in manifest.get("files") or () if item] or ["library.py"]
    by_name = {}
    for offer in offered:
        card = offer.get("card") or {}
        name = offer.get("name") or card.get("name")
        if name:
            by_name[str(name)] = {"entry": offer.get("entry") or card.get("entry"), "version": offer.get("version") or card.get("version")}
    by_name.update({str(name): dict(owner) for name, owner in (owners or {}).items()})
    told: dict[str, dict[str, Any]] = {}
    for name in files:
        try:
            text = (package_dir / name).read_text(encoding="utf-8")
            found = functions_of(text)
        except (OSError, SyntaxError):
            continue
        lines = text.splitlines()
        for function in found:
            source = "\n".join(lines[function["lines"][0] - 1: function["lines"][1]])
            told[function["name"]] = {"name": function["name"], **(by_name.get(function["name"]) or {"entry": None, "version": None}), "source": source}
    return told


def taken_from(bundle_dir: Path | str, package_dir: Path | str | None) -> set[str]:
    """The functions of its package behind a bundle's program, by the rule of the Host's record
    (:meth:`friday_one.curation.ports.Bundles.sources`): what the program or its declaration names
    (:func:`friday_agent.library.may_take`), and what these reach in the package. A name the program binds to a function of
    its own is among them. The bundle's reuse record alone misses what a skill taken from the library's catalog brings, and
    lists a copy under its own name as ``rewritten``; it is read only where the package cannot be."""
    from friday_agent import library as library_code

    bundle_dir = Path(bundle_dir)
    if package_dir is not None:
        try:
            program = (bundle_dir / "actor_out" / "program.py").read_text(encoding="utf-8")
            names: set[str] = set()
            for name in library_code.may_take(package_dir, program, _read(bundle_dir / "actor_out" / "skill_model.json")):
                try:
                    names |= {name, *library_code.reaches(package_dir, name)}
                except KeyError:  # a name the package binds to something else than a function
                    continue
            return names & set(library_code.package_functions(package_dir))
        except (OSError, ValueError):
            pass
    record = _read(bundle_dir / "assembled" / "reuse_record.json") or {}
    return set(record.get("reused_unchanged") or ()) | set(record.get("called_from_actor_code") or {})


def of_bundle(bundle_dir: Path | str, package_dir: Path | str | None, offered: Iterable[Mapping[str, Any]] = (), *, library_version: str | None = None,
              runs: Iterable[Any] = (), owners: Mapping[str, Mapping[str, Any]] | None = None) -> dict[str, Any] | None:
    """:func:`of_program` of a bundle from its own files: its program (``actor_out/program.py``, the kit part and the
    Actor's), the library functions behind it (:func:`taken_from`) from the package it was linked against,
    every function of that package as what the Actor could have copied. None when the bundle has no program."""
    bundle_dir = Path(bundle_dir)
    try:
        program = (bundle_dir / "actor_out" / "program.py").read_text(encoding="utf-8")
    except OSError:
        return None
    offered = list(offered)
    on_file = library_on_file(package_dir, offered, owners) if package_dir is not None else {}
    linked = {name: on_file[name] for name in sorted(taken_from(bundle_dir, package_dir)) if name in on_file}
    return of_program(program, kit={}, library=linked, library_version=library_version, runs=runs, releases=list(on_file.values()))


def _kind(origin: Any) -> str:
    return str(origin or "").split("@", 1)[0].split(":", 1)[0]


def completed(record: Mapping[str, Any] | None, again: Mapping[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """The Host's record of a program, with what that record was not given: ``(record, differs)``.

    The record says what of the library is behind the program and unchanged, and whose it is; that stands. It compares the
    program's other functions with those alone, so that an edited copy of any other function of the release reads there as the task's
    own (all of them, where the program calls nothing of the library): for these the reading made ``again`` with the whole release is
    taken. ``differs``: every function the two tell apart, with both words. Without a record, ``again`` is the answer."""
    if record is None:
        return dict(again), []
    here = {item["name"]: item for item in again.get("functions") or ()}
    functions, differs = [], []
    for item in record.get("functions") or ():
        other = here.pop(item["name"], None)
        kinds = _kind(item["origin"]), _kind((other or {}).get("origin"))
        chosen = other if other is not None and kinds[0] in ("task", "library_adapted") and kinds[1] != "kit" else item
        functions.append(dict(chosen))
        if kinds[0] != kinds[1] or (kinds[0] != "kit" and other is not None and item["origin"] != other["origin"]):
            differs.append({"name": item["name"], "record": item["origin"], "here": (other or {}).get("origin")})
    differs += [{"name": name, "record": None, "here": item["origin"]} for name, item in here.items()]
    by_origin: dict[str, int] = {}
    for item in functions:
        by_origin[_kind(item["origin"])] = by_origin.get(_kind(item["origin"]), 0) + 1
    return {**record, "functions": functions, "by_origin": by_origin}, differs


WAYS = ("linked_by_name", "copied_unchanged", "copied_and_edited")


def way_of(function: Mapping[str, Any]) -> str | None:
    """How a listed function's code came from the library (:data:`WAYS`); None for the kit's and the task's own."""
    kind = _kind(function.get("origin"))
    if kind == "library":
        return WAYS[0] if function.get("lines") is None else WAYS[1]
    if kind == "library_adapted":
        return WAYS[1] if (function.get("adapted_from") or {}).get("how") in UNCHANGED else WAYS[2]
    return None


def by_way(functions: Iterable[Mapping[str, Any]], lines: Mapping[str, int]) -> dict[str, dict[str, Any]]:
    """The library's code in a program, each way apart: the functions with the entry and version each came from, their lines
    (``lines``: of a linked function, those of its source in the package). A function is in one way only."""
    told: dict[str, dict[str, Any]] = {way: {"functions": [], "entries": [], "lines": 0, "without_lines": 0, **({"under_another_name": []} if way == WAYS[1] else {})} for way in WAYS}
    for function in functions:
        way = way_of(function)
        if way is None:
            continue
        origin = str(function["origin"]).split(":", 1)[1]
        entry, _, rest = origin.partition("@")
        span = function.get("lines")
        count = span[1] - span[0] + 1 if span else lines.get(str(function["name"]))
        told[way]["functions"].append({"name": function["name"], "entry": entry, "version": rest.partition(":")[0], "of": rest.partition(":")[2] or function["name"], "lines": count})
        told[way]["entries"] = sorted({*told[way]["entries"], entry})
        told[way]["lines"] += count or 0
        told[way]["without_lines"] += count is None
        if way == WAYS[1] and _kind(function["origin"]) == "library_adapted":
            told[way]["under_another_name"].append(function["name"])
    return told


def compare(authored: Mapping[str, Any] | None, final: Mapping[str, Any] | None) -> dict[str, Any]:
    """How the final evaluation's library dependencies differ from those the program was authored with, by function."""
    if authored is None or final is None:
        return {"differ": None, "why": "a reuse record is missing"}
    before = {item["name"]: item for item in authored.get("functions") or ()}
    after = {item["name"]: item for item in final.get("functions") or ()}
    changes = []
    for name in sorted(set(before) | set(after)):
        a, c = before.get(name), after.get(name)
        if a is None:
            changes.append({"name": name, "change": "added", "entry": c.get("entry"), "version": c.get("version")})
        elif c is None:
            changes.append({"name": name, "change": "removed", "entry": a.get("entry"), "version": a.get("version")})
        else:
            for key in ("entry", "version", "copy_sha256"):
                if a.get(key) != c.get(key):
                    changes.append({"name": name, "change": f"{key} changed", "before": a.get(key), "after": c.get(key)})
    return {"differ": bool(changes), "changes": changes}


def write(path: Path, record: Mapping[str, Any]) -> Path:
    """Write ``record`` once (the same bytes again is no change; other bytes are refused)."""
    path = Path(path)
    data = (json.dumps(json.loads(dumps(dict(record))), indent=1, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")
    if path.exists():
        if path.read_bytes() != data:
            raise ValueError(f"{path} holds another provenance")
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{os.getpid()}")
    temporary.write_bytes(data)
    os.replace(temporary, path)
    return path
