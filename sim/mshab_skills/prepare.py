"""Download selected native RL checkpoints and their scene dependencies."""

from concurrent.futures import ThreadPoolExecutor
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import struct
import zlib

from huggingface_hub import HfApi
from remotezip import RemoteZip
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

MODEL = "arth-shukla/mshab_checkpoints"
MODEL_REV = "91e96be85128df43728a7511355c3fa999bd2c94"
REVISIONS = {
    "haosulab/ReplicaCAD": "88bdca74dd4ec1f8c994904f7985392fc3f2b4c4",
    "haosulab/ReplicaCADRearrange": "c5921276ddece53607cd7dd55e7ed54385c9e49d",
    "haosulab/ManiSkill2": "a1988e0918a9a1f2a9cb46ad7984efc3d422ac63",
}
ASSETS = Path(os.environ.get("MS_ASSET_DIR", "/assets"))
CHECKPOINTS = Path(os.environ.get("MSHAB_CHECKPOINT_DIR", "/checkpoints"))


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def session():
    s = requests.Session()
    s.mount("https://", HTTPAdapter(max_retries=Retry(total=4, backoff_factor=1, status_forcelist=[429, 500, 502, 503, 504])))
    return s


def url(repo, revision, filename, dataset=True):
    return f"https://huggingface.co/{'datasets/' if dataset else ''}{repo}/resolve/{revision}/{filename}"


def fetch(source, path, expected_sha=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if expected_sha is not None and sha(path) != expected_sha:
            raise RuntimeError(f"Existing asset differs from pinned source; preserved: {path}")
        return path
    temporary = path.with_name(path.name + ".part")
    with session().get(source, stream=True, timeout=(30, 300)) as response:
        response.raise_for_status()
        with temporary.open("wb") as target:
            for block in response.iter_content(1024 * 1024):
                target.write(block)
    if expected_sha is not None and sha(temporary) != expected_sha:
        raise RuntimeError(f"Checksum mismatch: {source}")
    temporary.replace(path)
    return path


def extract_ranges(source, destination, select):
    """Fetch selected ZIP members in coalesced ranges, verifying ZIP CRCs.

    No full-archive fallback: a server without Range support causes a clear error.
    Adjacent selected entries are grouped to avoid thousands of tiny HTTP calls.
    """
    with RemoteZip(source, session=session()) as archive:
        entries = sorted((i for i in archive.infolist() if not i.is_dir() and select(i.filename)), key=lambda i: i.header_offset)
    pending = []
    for entry in entries:
        relative = PurePosixPath(entry.filename)
        if relative.is_absolute() or ".." in relative.parts:
            raise RuntimeError(f"Unsafe archive member {relative}")
        path = destination / relative
        if path.is_file():
            if path.stat().st_size == entry.file_size and zlib.crc32(path.read_bytes()) == entry.CRC:
                continue
            raise RuntimeError(f"Existing asset has different CRC; preserved: {path}")
        pending.append(entry)
    groups = []
    for entry in pending:
        start = entry.header_offset
        end = start + 30 + len(entry.filename.encode()) + len(entry.extra) + entry.compress_size + 1024
        if groups and start <= groups[-1][1] + 65536 and end - groups[-1][0] < 64 * 1024**2:
            groups[-1][1] = max(end, groups[-1][1])
            groups[-1][2].append(entry)
        else:
            groups.append([start, end, [entry]])
    print(f"ZIP selection: {len(entries)} files, {len(pending)} missing, {len(groups)} range requests", flush=True)
    for start, end, members in groups:
        with session().get(source, headers={"Range": f"bytes={start}-{end}", "Accept-Encoding": "identity"}, timeout=(30, 300)) as response:
            if response.status_code != 206 or not response.headers.get("Content-Range", "").startswith(f"bytes {start}-"):
                raise RuntimeError(f"Server did not honor byte range: {response.status_code}, {response.headers.get('Content-Range')}")
            data = response.content
        for member in members:
            offset = member.header_offset - start
            header = struct.unpack_from("<IHHHHHIIIHH", data, offset)
            if header[0] != 0x04034B50:
                raise RuntimeError("Invalid ZIP local header")
            begin = offset + 30 + header[-2] + header[-1]
            compressed = data[begin:begin + member.compress_size]
            if member.compress_type == 8:
                content = zlib.decompress(compressed, -15)
            elif member.compress_type == 0:
                content = compressed
            else:
                raise RuntimeError(f"Unsupported ZIP compression {member.compress_type}")
            if len(content) != member.file_size or zlib.crc32(content) != member.CRC:
                raise RuntimeError(f"ZIP integrity failed for {member.filename}")
            path = destination / member.filename
            path.parent.mkdir(parents=True, exist_ok=True)
            temporary = path.with_name(path.name + ".part")
            temporary.write_bytes(content)
            temporary.replace(path)
        print(f"Extracted {len(members)} selected members ({len(data)} transfer bytes)", flush=True)
    return [destination / entry.filename for entry in entries]


def profiles(suite):
    selected = [("tidy_house", skill, "all") for skill in ("pick", "place")]
    if suite == "all-skills":
        selected += [("set_table", skill, target) for skill in ("open", "close")
                     for target in ("fridge", "kitchen_counter")]
        selected += [("tidy_house", "navigate", "all")]
    return selected


def main(suite="pick-place"):
    api = HfApi()
    manifest_path = ASSETS / "mshab/manifest.json"
    previous = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    if previous and (previous["model_revision"] != MODEL_REV or previous["dataset_revisions"] != REVISIONS):
        raise RuntimeError("Existing manifest revisions differ; preserved without modification")
    files = [Path(item["path"]) for item in previous.get("files", [])]
    for item in previous.get("files", []):
        if not Path(item["path"]).is_file() or sha(Path(item["path"])) != item["sha256"]:
            raise RuntimeError(f"Existing manifested asset is missing or modified: {item['path']}")
    selected = profiles(suite)
    for task, skill, target in selected:
        prefix = f"rl/{task}/{skill}/{target}"
        for info in api.list_repo_tree(MODEL, path_in_repo=prefix, revision=MODEL_REV):
            if info.path.endswith(("/policy.pt", "/config.yml")):
                expected = info.lfs.sha256 if info.lfs else None
                files.append(fetch(url(MODEL, MODEL_REV, info.path, False), CHECKPOINTS / info.path, expected))
    print(f"{len(selected)} selected checkpoints ready", flush=True)

    rcad = ASSETS / "data/scene_datasets/replica_cad_dataset"
    required = {f"rearrange/task_plans/{task}/{skill}/train/{target}.json"
                for task, skill, target in selected}
    required.update(f"rearrange/spawn_data/{task}/{skill}/train/spawn_data.pt"
                    for task, skill, target in selected)
    tasks = sorted({task for task, _, _ in selected})
    files += extract_ranges(url("haosulab/ReplicaCADRearrange", REVISIONS["haosulab/ReplicaCADRearrange"], "rearrange.zip"), rcad,
                            lambda name: name in required or any(name.startswith(f"rearrange/train/{task}/")
                            and name.endswith(".json") for task in tasks))

    # Discover scene/YCB dependencies from unmodified native episode definitions.
    scenes, objects = set(), set()
    for task in tasks:
        for path in (rcad / f"rearrange/train/{task}").glob("*.json"):
            episode = json.loads(path.read_text())
            scenes.add(Path(episode["scene_id"]).name)
            objects.update(name.split(".")[0] for name, _ in episode["rigid_objs"])
    print(f"Native training pool: {len(scenes)} scenes, {len(objects)} YCB objects", flush=True)

    repo = "haosulab/ReplicaCAD"
    revision = REVISIONS[repo]
    index = {item.path: item for item in api.list_repo_tree(repo, repo_type="dataset", revision=revision, recursive=True) if hasattr(item, "size")}

    def rcad_file(name):
        info = index[name]
        return fetch(url(repo, revision, name), rcad / name, info.lfs.sha256 if info.lfs else None)

    scene_files = [f"configs/scenes/{name}" for name in sorted(scenes)]
    with ThreadPoolExecutor(max_workers=6) as pool:
        files += list(pool.map(rcad_file, scene_files))
    needed = {"LICENSE.txt"}
    if any(skill == "navigate" for _, skill, _ in selected):
        for scene in scenes:
            stem = Path(scene).stem
            needed.update(f"configs/scenes/{stem}.fetch.navigable_positions_simplified{suffix}"
                          for suffix in (".obj", "_all_pairs_dist.npy"))
    for name in scene_files:
        scene = json.loads((rcad / name).read_text())
        needed.add(f"stages/{Path(scene['stage_instance']['template_name']).name}.glb")
        for obj in scene["object_instances"]:
            needed.add(f"configs/objects/{Path(obj['template_name']).name}.object_config.json")
        for obj in scene["articulated_object_instances"]:
            template = obj["template_name"]
            if "door" not in template:
                needed.update(name for name in index if name.startswith(f"urdf/{template}/"))
    configs = sorted(name for name in needed if name.endswith(".object_config.json"))
    with ThreadPoolExecutor(max_workers=6) as pool:
        files += list(pool.map(rcad_file, configs))
    for name in configs:
        config = json.loads((rcad / name).read_text())
        for key in ("render_asset", "collision_asset"):
            if key in config:
                needed.add(os.path.normpath(str(Path(name).parent / config[key])))
    with ThreadPoolExecutor(max_workers=6) as pool:
        files += list(pool.map(rcad_file, sorted(needed - set(configs))))

    files += extract_ranges(url("haosulab/ManiSkill2", REVISIONS["haosulab/ManiSkill2"], "data/mani_skill2_ycb.zip"), ASSETS / "data/assets",
                            lambda name: name.endswith("info_pick_v0.json") or any(f"/models/{obj}/" in name for obj in objects))
    # Copy only this version's Fetch resources for writable SAPIEN mesh caches.
    import shutil
    import mani_skill
    source = mani_skill.PACKAGE_ASSET_DIR / "robots/fetch"
    target = ASSETS / "mshab/fetch-17121e3"
    for original in source.rglob("*"):
        if original.is_file():
            copy = target / original.relative_to(source)
            copy.parent.mkdir(parents=True, exist_ok=True)
            if not copy.exists():
                shutil.copyfile(original, copy)
            if sha(copy) != sha(original):
                raise RuntimeError(f"Existing Fetch resource differs: {copy}")
            files.append(copy)
    prepared_profiles = set(selected)
    prepared_profiles.update((item["task"], item["skill"], item["target"])
                             for item in previous.get("profiles", []))
    manifest = dict(model_revision=MODEL_REV, dataset_revisions=REVISIONS,
                    last_requested_suite=suite, split="train",
                    profiles=[dict(task=t, skill=s, target=g) for t, s, g in sorted(prepared_profiles)],
                    scenes=sorted(scenes | set(previous.get("scenes", []))),
                    ycb_objects=sorted(objects | set(previous.get("ycb_objects", []))),
                    files=[dict(path=str(path), bytes=path.stat().st_size, sha256=sha(path)) for path in sorted(set(files))])
    temporary = manifest_path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(manifest, indent=2) + "\n")
    temporary.replace(manifest_path)
    print(f"READY: {len(manifest['files'])} files, {sum(item['bytes'] for item in manifest['files'])} bytes; /assets/mshab/manifest.json", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-only", action="store_true", help="Verify all prepared file hashes without accessing the network")
    parser.add_argument("--suite", choices=("pick-place", "all-skills"), default="pick-place")
    args = parser.parse_args()
    if args.verify_only:
        manifest = json.loads((ASSETS / "mshab/manifest.json").read_text())
        if manifest["model_revision"] != MODEL_REV or manifest["dataset_revisions"] != REVISIONS:
            raise RuntimeError("Prepared asset revisions do not match this implementation")
        for item in manifest["files"]:
            path = Path(item["path"])
            if not path.is_file() or sha(path) != item["sha256"]:
                raise RuntimeError(f"Missing or modified asset: {path}")
        print(f"Verified {len(manifest['files'])} files without network access")
    else:
        main(args.suite)
