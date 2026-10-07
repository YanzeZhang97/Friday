"""Materialize only bundled Fetch resources; no external datasets are needed."""

import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import shutil
import sys
import xml.etree.ElementTree as ET


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def asset_root():
    return Path(os.environ.get("MS_ASSET_DIR", "/assets")) / "fetch-validation" / "3.0.1"


def package_root():
    dist = importlib.metadata.distribution("mani_skill")
    if dist.version != "3.0.1":
        raise RuntimeError(f"Expected mani_skill 3.0.1; found {dist.version}")
    return Path(dist.locate_file("mani_skill"))


def verify_meshes(robot_dir):
    for name in ("fetch.urdf", "fetch_torso_up.urdf"):
        for mesh in ET.parse(robot_dir / name).iter("mesh"):
            resource = robot_dir / mesh.attrib["filename"]
            if not resource.is_file():
                raise FileNotFoundError(f"Missing Fetch mesh: {resource}")


def verify_prepared():
    root = asset_root()
    if not (root / "manifest.json").is_file():
        raise RuntimeError(f"Assets are not prepared at {root}; run: python prepare_assets.py")
    manifest = json.loads((root / "manifest.json").read_text())
    if manifest["mani_skill"] != importlib.metadata.version("mani_skill"):
        raise RuntimeError("Asset manifest does not match installed ManiSkill")
    for item in manifest["files"]:
        path = root / item["path"] if item["storage"] == "mount" else package_root() / item["path"]
        if not path.is_file() or digest(path) != item["sha256"]:
            raise RuntimeError(f"Missing or changed asset: {path}; rerun prepare_assets.py")
    verify_meshes(root / "fetch")
    return manifest


def main():
    root, package = asset_root(), package_root()
    root.mkdir(parents=True, exist_ok=True)
    files, copied, reused = [], 0, 0
    source = package / "assets/robots/fetch"
    for path in sorted(source.rglob("*")):
        if not path.is_file():
            continue
        relative = Path("fetch") / path.relative_to(source)
        target = root / relative
        checksum = digest(path)
        if target.is_file() and digest(target) == checksum:
            reused += 1
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            temporary = target.with_name(target.name + ".tmp")
            shutil.copyfile(path, temporary)
            temporary.replace(target)
            copied += 1
        files.append(dict(path=str(relative), storage="mount", sha256=checksum, bytes=path.stat().st_size))
    for relative in ("utils/scene_builder/table/assets/table.glb", "utils/building/assets/grid_texture.png"):
        path = package / relative
        files.append(dict(path=relative, storage="image", sha256=digest(path), bytes=path.stat().st_size))
    verify_meshes(root / "fetch")
    manifest = dict(mani_skill="3.0.1", source="official PyPI wheel", download_bytes=0,
                    copied_files=copied, reused_files=reused, files=files)
    temporary = root / "manifest.json.tmp"
    temporary.write_text(json.dumps(manifest, indent=2) + "\n")
    temporary.replace(root / "manifest.json")
    verify_prepared()
    print(f"Assets ready: {root}; copied={copied}, reused={reused}, extra downloads=0")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"Asset preparation FAILED: {exc}", file=sys.stderr)
        sys.exit(1)
