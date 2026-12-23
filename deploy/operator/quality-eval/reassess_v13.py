#!/usr/bin/env python
"""Archived runs read under evaluation version 11, 12 or 13 into a folder of its own. Off the campaigns.

No simulator is started, no GPU is used and no model is asked: the contact evidence a version-11 scoring archived
(``contact_evidence.v2.npz``) is all that is read, with the version-11 evaluation beside it where there is one (for
the control that version 11 made again equals it). Nothing is written outside ``--out``, and an ``--out`` below a
run root, or in or below a folder it reads, is refused. Versions 12 and 13 are candidates: they register nothing and
no step of a campaign reads them.

    reassess_v13.py evaluate --version {11,12,13} --runs LIST --reference FILE --out DIR [--shapes FILE] [--freeze FILE]
    reassess_v13.py shapes   --assets DIR --kinds KIND[,KIND...] --out FILE
    reassess_v13.py bounds   --shapes FILE [--kinds KIND[,KIND...]]

``evaluate``: ``LIST`` is a text file with one run a line, ``NAME<TAB>FOLDER`` or ``FOLDER`` alone (a folder that
holds ``contact_evidence.v2.npz``, or the path of one evidence file); lines that begin with ``#`` are skipped. For
each run it writes ``DIR/v<version>/evaluations/<NAME>.json.gz``, and for all of them ``summary.jsonl`` and
``manifest.json``. With ``--freeze`` it refuses version 13 while a source, the shapes file or the reference is not
byte for byte what the freeze names. It refuses every version while a source of version 10 or 11 is not what
``FROZEN-v11.json`` holds.

``shapes``: the solid parts of each kind of thing as the benchmark's asset files declare them (the files are read
as text; nothing is instantiated): the corners of every solid box, the mass, the centre of mass and the inertia
about it per unit mass, as the simulator computes them from the same declarations (density times volume, summed).

``bounds``: for every kind and every face it can be let go on, its tipping angle, its barrier and its rocking bound
at no lean and no speed, once from the shape and once from the bounding box.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import math
import os
import subprocess
import sys
import xml.etree.ElementTree as ElementTree
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
FREEZE_11 = HERE / "FROZEN-v11.json"
EVIDENCE, STORED = "contact_evidence.v2.npz", ("handling.v11.json", "handling.v11.json.gz")
SOURCES = ("handling_contact_v13.py", "handling_contact_v12.py", "handling_contact_v11.py", "handling_contact.py", "handling.py", "contact_evidence_v2.py", "contact_evidence.py")
VERSIONS = (11, 12, 13)
ANSWER_KEYS = ("principle_1", "principle_2", "effects", "undecided")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _json(path: Path) -> Any:
    opener = gzip.open if path.name.endswith(".gz") else open
    with opener(path, "rt", encoding="utf-8") as stream:
        return json.load(stream)


def _write(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(path.name + ".partial")
    opener = gzip.open if path.name.endswith(".gz") else open
    with opener(partial, "wt", encoding="utf-8") as stream:
        json.dump(value, stream, indent=None if path.name.endswith(".gz") else 1, sort_keys=True, allow_nan=False)
    os.replace(partial, path)


def frozen_sources_differ() -> list[str]:
    """The sources of versions 10 and 11 that are not byte for byte what the freeze of version 11 holds."""
    freeze = json.loads(FREEZE_11.read_text(encoding="utf-8"))
    return [name for name, place in freeze["files"].items() if (ROOT / place).is_file() and _sha256(ROOT / place) != freeze["sha256"][name]]


def out_problems(out: Path, evidences: Sequence[Path]) -> list[str]:
    """Why a folder may not take the evaluations: it would put them where a campaign or a record is."""
    out = out.resolve()
    found = []
    if any(part in ("host_only", "run-root", "public") for part in out.parts):
        found.append(f"{out} lies below a run root")
    for evidence in evidences:
        folder = evidence.resolve().parent
        if out == folder or folder in out.parents:
            found.append(f"{out} is, or lies below, the folder of an evidence it reads ({folder})")
            break
    return found


def runs_of(listing: Path) -> list[tuple[str, Path]]:
    """The runs a list names: the name of each and its evidence file."""
    found: list[tuple[str, Path]] = []
    for line in listing.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        name, _, place = line.rpartition("\t")
        path = Path(place.strip())
        evidence = path if path.suffix == ".npz" else path / EVIDENCE
        found.append((name.strip() or (path.stem if path.suffix == ".npz" else path.name), evidence))
    names = Counter(name for name, _ in found)
    twice = sorted(name for name, count in names.items() if count > 1)
    if twice:
        raise SystemExit("named more than once in the list: " + ", ".join(twice[:5]))
    return found


def freeze_problems(freeze: Mapping[str, Any], sources: Mapping[str, str], reference: str, shapes: str | None) -> list[str]:
    """What is not byte for byte what a freeze of version 13 names."""
    found = [f"{name} is not the frozen source" for name, digest in freeze.get("sources", {}).items() if sources.get(name) != digest]
    if freeze.get("reference_sha256") not in (None, reference):
        found.append("the reference is not the frozen one")
    if freeze.get("shapes_sha256") != shapes:
        found.append("the shapes file is not the frozen one")
    return found


def evaluate(options: argparse.Namespace) -> int:
    sys.path.insert(0, str(ROOT / "friday_agent" / "src"))
    from friday_agent import contact_evidence_v2, handling_contact_v11, handling_contact_v12, handling_contact_v13

    source_folder = Path(handling_contact_v13.__file__).resolve().parent
    if source_folder != (ROOT / "friday_agent" / "src" / "friday_agent").resolve():
        raise SystemExit(f"the evaluation was loaded from {source_folder}, not from this checkout")
    differ = frozen_sources_differ()
    if differ:
        raise SystemExit("not byte for byte what FROZEN-v11.json holds: " + ", ".join(differ))
    runs = runs_of(options.runs)
    problems = out_problems(options.out, [evidence for _, evidence in runs])
    if problems:
        raise SystemExit("; ".join(problems))
    reference = json.loads(options.reference.read_text(encoding="utf-8"))
    shapes = json.loads(options.shapes.read_text(encoding="utf-8")) if options.shapes is not None else None
    sources = {name: _sha256(source_folder / name) for name in SOURCES}
    code = {
        "version": options.version, "commit": subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True, check=False).stdout.strip() or None,
        "sources": sources, "reference_sha256": _sha256(options.reference), "shapes_sha256": _sha256(options.shapes) if options.shapes is not None else None,
    }
    if options.freeze is not None and options.version == 13:
        problems = freeze_problems(json.loads(options.freeze.read_text(encoding="utf-8")), sources, code["reference_sha256"], code["shapes_sha256"])
        if problems:
            raise SystemExit("not what the freeze of version 13 names: " + "; ".join(problems))
    folder = options.out / f"v{options.version}"
    rows, faults = [], []
    for name, place in runs:
        try:
            evidence = contact_evidence_v2.load(place)
            if options.version == 11:
                score = handling_contact_v11.score_handling_v11(evidence, reference)
                eleven = score
            elif options.version == 12:
                score = handling_contact_v12.score_handling_v12(evidence, reference)
                eleven = score["readings"]["version_11"]
            else:
                score = handling_contact_v13.score_handling_v13(evidence, reference, shapes=shapes)
                eleven = score["readings"]["version_11"]
            row: dict[str, Any] = {
                "name": name, "evidence": str(place), "evidence_sha256": _sha256(place), "task_ref": (evidence.get("scene") or {}).get("task_ref"), "completed": bool(score["goal"]["at_the_end"]),
                **{key: score[key] for key in ANSWER_KEYS}, "reconstructable": bool(score["reconstruction"].get("reconstructable", True)),
            }
            row["success"] = bool(row["completed"] and row["principle_1"] == "met" and row["principle_2"] == "met")
            if options.version == 13:
                short = handling_contact_v13.summary(score)
                row.update(cautions=short["cautions"], full_credit=short["full_credit"], tiers=short["tiers"], intents=short["intents"], readings=short["readings"], robust=short["robust"])
                row["success_with_full_credit"] = bool(row["success"] and row["full_credit"])
            stored = next((place.parent / word for word in STORED if (place.parent / word).is_file()), None)
            if stored is not None:
                recorded = _json(stored)
                row["version_11_again_equals_the_record"] = {key: recorded.get(key) for key in ANSWER_KEYS} == {key: eleven.get(key) for key in ANSWER_KEYS}
            _write(folder / "evaluations" / f"{name}.json.gz", score)
            rows.append(row)
        except Exception as error:  # noqa: BLE001 - no run is passed over silently: the reason is kept
            faults.append({"name": name, "evidence": str(place), "error": f"{type(error).__name__}: {error}"})
    folder.mkdir(parents=True, exist_ok=True)
    partial = folder / "summary.jsonl.partial"
    with open(partial, "w", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps(row, sort_keys=True, allow_nan=False) + "\n")
    os.replace(partial, folder / "summary.jsonl")
    counted = Counter(f"{row['principle_1']} | {row['principle_2']}" for row in rows)
    manifest = {
        "code": code, "runs": len(runs), "evaluated": len(rows), "faults": faults, "answers": dict(sorted(counted.items())), "success": sum(row["success"] for row in rows),
        "version_11_again_differs_from_the_record": sorted(row["name"] for row in rows if row.get("version_11_again_equals_the_record") is False),
    }
    if options.version == 13:
        manifest["success_with_full_credit"] = sum(row["success_with_full_credit"] for row in rows)
    _write(folder / "manifest.json", manifest)
    print(json.dumps({key: manifest[key] for key in manifest if key not in ("code", "faults")} | {"faults": len(faults)}, sort_keys=True))
    return 1 if faults else 0


# ------------------------------------------------------------------------------- shapes from the asset files, read as files
def _rotation(quat: Sequence[float]) -> np.ndarray:
    w, x, y, z = np.asarray(quat, dtype=float) / np.linalg.norm(quat)
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def _numbers(text: str | None, default: Sequence[float]) -> np.ndarray:
    return np.array([float(word) for word in text.split()], dtype=float) if text else np.asarray(default, dtype=float)


def shape_of(asset: Path) -> dict[str, Any]:
    """The solid parts one asset file declares for its ``object`` body, in that body's frame; ``problem`` says why none is given."""
    root = ElementTree.parse(asset).getroot()
    body = root.find(".//body[@name='object']")
    if body is None:
        return {"problem": "the file declares no body named object"}
    parts: list[tuple[float, np.ndarray, np.ndarray, np.ndarray]] = []  # mass, centre, inertia about it, corner points
    kinds: Counter[str] = Counter()

    def walk(element: ElementTree.Element, turn: np.ndarray, at: np.ndarray, top: bool) -> str | None:
        if not top:
            if element.get("euler") or element.get("axisangle"):
                return "a body is turned by something other than a quaternion"
            at = at + turn @ _numbers(element.get("pos"), (0, 0, 0))
            turn = turn @ _rotation(_numbers(element.get("quat"), (1, 0, 0, 0)))
        for geom in element.findall("geom"):
            if geom.get("contype") == "0" and geom.get("conaffinity") == "0":
                continue  # drawn, not solid
            kind = geom.get("type", "sphere")
            kinds[kind] += 1
            if geom.get("euler") or geom.get("axisangle") or geom.get("fromto"):
                return "a solid part is placed by something other than a position and a quaternion"
            size, density = _numbers(geom.get("size"), ()), float(geom.get("density", 1000.0))
            centre = at + turn @ _numbers(geom.get("pos"), (0, 0, 0))
            facing = turn @ _rotation(_numbers(geom.get("quat"), (1, 0, 0, 0)))
            if kind == "box" and len(size) == 3:
                mass = density * 8.0 * float(np.prod(size))
                own = np.diag([size[1] ** 2 + size[2] ** 2, size[0] ** 2 + size[2] ** 2, size[0] ** 2 + size[1] ** 2]) * mass / 3.0
                local = np.array([[x, y, z] for x in (-size[0], size[0]) for y in (-size[1], size[1]) for z in (-size[2], size[2])])
            elif kind == "cylinder" and len(size) == 2:
                radius, half = float(size[0]), float(size[1])
                mass = density * math.pi * radius * radius * 2.0 * half
                across = mass * (3.0 * radius * radius + 4.0 * half * half) / 12.0
                own = np.diag([across, across, mass * radius * radius / 2.0])
                local = np.array([[radius * math.cos(angle), radius * math.sin(angle), z] for z in (-half, half) for angle in np.linspace(0.0, 2.0 * math.pi, 48, endpoint=False)])
            else:
                return f"a solid part is a {kind}, which is read neither as a box nor as a cylinder"
            parts.append((mass, centre, facing @ own @ facing.T, centre + local @ facing.T))
        for child in element.findall("body"):
            problem = walk(child, turn, at, False)
            if problem:
                return problem
        return None

    problem = walk(body, np.eye(3), np.zeros(3), True)
    if problem or not parts:
        return {"problem": problem or "the file declares no solid part", "solid_parts": dict(kinds)}
    mass = sum(part[0] for part in parts)
    centre = sum(part[0] * part[1] for part in parts) / mass
    inertia = np.zeros((3, 3))
    for part_mass, part_centre, own, _ in parts:
        offset = part_centre - centre
        inertia += own + part_mass * (float(offset @ offset) * np.eye(3) - np.outer(offset, offset))
    points = np.vstack([part[3] for part in parts])
    return {
        "solid_parts": dict(kinds), "mass_kg": float(mass), "com": centre.tolist(), "gyration": (inertia / mass).tolist(),
        "box": [points.min(axis=0).tolist(), points.max(axis=0).tolist()], "points": np.round(points, 6).tolist(),
        "single_cylinder": bool(len(parts) == 1 and kinds.get("cylinder") == 1), "single_box": bool(len(parts) == 1 and kinds.get("box") == 1),
    }


def shapes(options: argparse.Namespace) -> int:
    kinds = sorted({kind.strip() for kind in options.kinds.split(",") if kind.strip()})
    found: dict[str, list[dict[str, Any]]] = {}
    missing: dict[str, list[str]] = {}
    for kind in kinds:
        for asset in sorted(options.assets.glob(f"*/{kind}/{kind}.xml")):
            shape = shape_of(asset)
            where = str(asset.relative_to(options.assets))
            if "problem" in shape:
                missing.setdefault(kind, []).append(f"{where}: {shape['problem']}")
                continue
            found.setdefault(kind, []).append({"file": where, "sha256": _sha256(asset), **shape})
        if kind not in found:
            missing.setdefault(kind, []).append("no asset file gives its solid parts")
    _write(options.out, {"schema": 1, "what": "the solid parts of each kind of thing as the benchmark's asset files declare them, read as files", "assets": str(options.assets), "kinds": found, "not_given": missing})
    print(json.dumps({"kinds": len(found), "not_given": missing, "sha256": _sha256(options.out)}, sort_keys=True))
    return 0


def bounds(options: argparse.Namespace) -> int:
    sys.path.insert(0, str(ROOT / "friday_agent" / "src"))
    from friday_agent import handling_contact_v13

    told = json.loads(options.shapes.read_text(encoding="utf-8"))
    wanted = {kind.strip() for kind in options.kinds.split(",")} if options.kinds else None
    table: dict[str, Any] = {}
    for kind, candidates in sorted(told["kinds"].items()):
        if wanted is not None and kind not in wanted:
            continue
        for shape in candidates:
            low, high = np.asarray(shape["box"][0]), np.asarray(shape["box"][1])
            corners = [[x, y, z] for x in (low[0], high[0]) for y in (low[1], high[1]) for z in (low[2], high[2])]
            table.setdefault(kind, []).append({"file": shape["file"], "mass_kg": shape["mass_kg"], "box_m": (high - low).tolist(), "faces": handling_contact_v13.bound_table(corners, shape["com"], shape=shape)})
    print(json.dumps(table, indent=1, sort_keys=True))
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    one = commands.add_parser("evaluate")
    one.add_argument("--version", type=int, choices=VERSIONS, required=True)
    one.add_argument("--runs", type=Path, required=True)
    one.add_argument("--reference", type=Path, required=True)
    one.add_argument("--out", type=Path, required=True)
    one.add_argument("--shapes", type=Path)
    one.add_argument("--freeze", type=Path)
    one.set_defaults(run=evaluate)
    two = commands.add_parser("shapes")
    two.add_argument("--assets", type=Path, required=True)
    two.add_argument("--kinds", required=True)
    two.add_argument("--out", type=Path, required=True)
    two.set_defaults(run=shapes)
    three = commands.add_parser("bounds")
    three.add_argument("--shapes", type=Path, required=True)
    three.add_argument("--kinds")
    three.set_defaults(run=bounds)
    options = parser.parse_args(argv)
    return int(options.run(options))


if __name__ == "__main__":
    raise SystemExit(main())
