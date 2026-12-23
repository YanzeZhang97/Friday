"""Does this installation resolve to the pinned things? CPU only: nothing is started and no GPU is used.

    deploy/friday doctor [--gpu] [--weights quick|full|skip] [--must-not-contain PATH ...]

For the checkout of ASPIRE, each of the four environments, the framework's source and the assets it says
PASS or FAIL with what was found. It is run by any Python 3.10 or later with the standard library only;
what an environment holds is asked of that environment's own interpreter.

The framework's tree (``FRIDAY_FRAMEWORK_TREE``) is judged against the fingerprint registered for the version
the tree says it is (``pins/pins.env``, one ``PIN_FRAMEWORK_CODE_HASH_<version>`` a frozen version): it passes
when its code is that version byte for byte, and fails as an edited tree when the code differs, or as an
unregistered version when no fingerprint of that version is registered.

``--must-not-contain PATH`` names a directory this installation has to be independent of (another checkout
of ASPIRE, another home directory): the search path of every environment, its path files, the records of its
editable and direct installations, its ``pyvenv.cfg`` and LIBERO's configuration are searched for it, and
finding it is a failure. ``--gpu`` adds what can be told of the devices without using them.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROWS: list[dict] = []


def row(ok: bool | None, what: str, detail: str = "") -> bool | None:
    ROWS.append({"ok": ok, "what": what, "detail": detail})
    print(f"{'NOTE' if ok is None else 'PASS' if ok else 'FAIL'} {what}" + (f": {detail}" if detail else ""), flush=True)
    return ok


def setting(name: str) -> str:
    return os.environ.get(name, "")


def run(arguments: list[str], *, environment: dict[str, str] | None = None, text: str | None = None, timeout: float = 600.0) -> subprocess.CompletedProcess:
    return subprocess.run(arguments, capture_output=True, text=True, env=environment, input=text, timeout=timeout, check=False)  # noqa: S603


def git(directory: Path, *arguments: str) -> str:
    done = run(["git", "-C", str(directory), *arguments])
    return done.stdout if done.returncode == 0 else ""


def normal(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def version_text(version: str) -> str:
    """A version as an installer writes it: ``0.1.1-2209072238`` is ``0.1.1.post2209072238``."""
    return re.sub(r"-(\d+)$", r".post\1", version.strip().lower())


def pinned(file: Path) -> dict[str, str]:
    """The packages a pin file lists: the name, and the version or where it was installed from."""
    found = {}
    for line in file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith(("#", "-e ")):
            continue
        if " @ " in line:
            name, where = line.split(" @ ", 1)
            found[normal(name)] = where.strip()
        else:
            name, version = line.split("==", 1)
            found[normal(name)] = version_text(version)
    return found


PROBE = r"""
import importlib.metadata as metadata, json, os, platform, sys
from pathlib import Path
told = {"python": platform.python_version(), "prefix": sys.prefix, "base_prefix": sys.base_prefix, "path": [p for p in sys.path if p], "packages": {}, "editable": {}, "texts": {}}
for dist in metadata.distributions():
    name = dist.metadata["Name"]
    if not name:
        continue
    direct = dist.read_text("direct_url.json")
    record = json.loads(direct) if direct else None
    key = name
    if record and (record.get("dir_info") or {}).get("editable"):
        told["editable"][key] = record["url"]
    elif record and "vcs_info" in record:
        told["packages"][key] = f"{record['vcs_info']['vcs']}+{record['url']}@{record['vcs_info']['commit_id']}"
    else:
        told["packages"][key] = dist.version
    if direct:
        told["texts"][f"direct_url.json of {name}"] = direct
site = [Path(p) for p in sys.path if p.endswith("site-packages")]
for directory in site:
    for file in sorted(directory.glob("*.pth")):
        told["texts"][str(file)] = file.read_text(errors="replace")[:20000]
config = Path(sys.prefix) / "pyvenv.cfg"
told["texts"][str(config)] = config.read_text() if config.is_file() else ""
modules = {}
for name in MODULES:
    try:
        module = __import__(name, fromlist=["_"])
        modules[name] = getattr(module, "__file__", None)
    except Exception as error:
        modules[name] = f"IMPORT FAILED: {type(error).__name__}: {error}"[:400]
told["modules"] = modules
EXTRA
print("PROBE" + json.dumps(told))
"""


def probe(python: Path, modules: list[str], *, extra: str = "", environment: dict[str, str]) -> dict | None:
    if not python.is_file():
        return None
    code = PROBE.replace("MODULES", repr(modules)).replace("EXTRA", extra)
    done = run([str(python), "-B", "-"], environment=environment, text=code)
    for line in done.stdout.splitlines():
        if line.startswith("PROBE"):
            return json.loads(line[5:])
    return {"error": (done.stderr or done.stdout)[-1500:]}


FINGERPRINT = "PIN_FRAMEWORK_CODE_HASH_"


def registered_fingerprints() -> dict[str, str]:
    """The frozen versions of the framework this deployment registers (pins.env): the version, and the hash of its code."""
    found = {name.removeprefix(FINGERPRINT).replace("_", "."): value for name, value in os.environ.items() if name.startswith(FINGERPRINT) and value}
    return dict(sorted(found.items(), key=lambda item: [(0, int(part), "") if part.isdigit() else (1, 0, part) for part in item[0].split(".")]))


def framework_state(version: str, code_hash: str, registered: dict[str, str]) -> tuple[str, str]:
    """A tree against the fingerprint of the version it says it is: ``frozen``, ``edited`` or ``unregistered``, and what to print."""
    fingerprint = registered.get(version)
    if fingerprint is None:
        return "unregistered", f"{version} {code_hash}: an unregistered version (pins/pins.env holds no fingerprint of {version}; registered: {', '.join(registered) or 'none'})"
    if fingerprint != code_hash:
        return "edited", f"{version} {code_hash}: an edited tree (the fingerprint registered for {version} is {fingerprint})"
    return "frozen", f"{version} {code_hash}"


def under(path: str | None, *roots: Path) -> bool:
    if not path:
        return False
    resolved = Path(path).resolve()
    return any(resolved == root.resolve() or root.resolve() in resolved.parents for root in roots)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--gpu", action="store_true")
    parser.add_argument("--weights", choices=("quick", "full", "skip"), default="full")
    parser.add_argument("--must-not-contain", action="append", default=[], metavar="PATH")
    parser.add_argument("--output", type=Path)
    options = parser.parse_args()

    home = Path.home()
    deploy = Path(setting("FRIDAY_DEPLOY_DIR"))
    aspire = Path(setting("FRIDAY_ASPIRE_DIR"))
    tree = Path(setting("FRIDAY_FRAMEWORK_TREE"))
    source = tree / "src"
    pins = deploy / "pins"
    base = {"HOME": str(home), "PATH": "/usr/bin:/bin", "CUDA_VISIBLE_DEVICES": ""}
    forbidden = [str(Path(item)) for item in options.must_not_contain]

    # ------------------------------------------------------------------ the tools of the machine
    for tool, why in (("git", "the checkout of ASPIRE"), ("tmux", "the services run in tmux sessions"), ("bwrap", "a program runs in a bubblewrap sandbox")):
        row(shutil.which(tool) is not None, f"{tool} is installed", why if shutil.which(tool) is None else shutil.which(tool))
    if shutil.which("bwrap"):
        done = run(["bwrap", "--unshare-user", "--unshare-pid", "--ro-bind", "/", "/", "true"])
        row(done.returncode == 0, "bubblewrap can make a user namespace", done.stderr.strip()[:300] or "an unprivileged user namespace is allowed")
    uv = Path(setting("FRIDAY_UV"))
    if uv.is_file():
        version = run([str(uv), "--version"]).stdout.split()
        row(len(version) > 1 and version[1] == setting("PIN_UV_VERSION"), "uv is the pinned version", " ".join(version[:2]))
    else:
        row(None, "uv is not at FRIDAY_UV", f"{uv} (it is needed to install, not to run)")

    # ------------------------------------------------------------------ the checkout of ASPIRE
    head = git(aspire, "rev-parse", "HEAD").strip()
    row(head == setting("PIN_ASPIRE_HEAD"), "ASPIRE is at the pinned commit", f"{aspire}: {head or 'no checkout'}")
    changed = [line[3:] for line in git(aspire, "status", "--porcelain", "--untracked-files=no").splitlines()]
    row(changed == setting("PIN_ASPIRE_CHANGED_FILES").split(), "ASPIRE's changed files are Friday's patch and nothing else", ", ".join(changed) or "none")
    digest = hashlib.sha256(git(aspire, "diff", "HEAD").encode()).hexdigest()
    row(digest == setting("PIN_ASPIRE_DIFF_SHA256"), "the patch is the pinned one, byte for byte ('git diff HEAD')", digest)
    for name, path in (("LIBERO_PRO", "third_party/LIBERO-PRO"), ("ROBOSUITE", "third_party/robosuite"), ("SAM3", "third_party/sam3"), ("CUROBO", "third_party/curobo")):
        directory = aspire / path
        own = git(directory, "rev-parse", "--show-toplevel").strip()
        commit = git(directory, "rev-parse", "HEAD").strip() if own and Path(own).resolve() == directory.resolve() else "not initialized"
        row(commit == setting(f"PIN_SUBMODULE_{name}"), f"submodule {path} is at the pinned commit", commit)

    # ------------------------------------------------------------------ the four environments
    environments = {
        "libero": (aspire / ".venv-libero/bin/python", ["cap_harness", "friday_agent", "friday_agent.development", "libero", "robosuite", "mujoco", "torch"], {"PYTHONPATH": str(source), "LIBERO_CONFIG_PATH": str(aspire / ".libero"), "MUJOCO_GL": "egl", "TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD": "1"}),
        "sam3": (aspire / ".venv-sam3/bin/python", ["cap_harness.providers.sam3.service", "sam3", "torch"], {"PYTHONPATH": "", "HF_HUB_OFFLINE": "1", "TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD": "1"}),
        "pyroki": (aspire / ".venv-pyroki/bin/python", ["cap_harness.providers.pyroki.service", "pyroki", "jax", "jaxls", "robot_descriptions"], {"JAX_PLATFORMS": "cpu"}),
        "curobo": (aspire / ".venv-curobo/bin/python", ["friday_agent.motion_service", "friday_agent.motion_check", "cap_harness.providers.curobo.service", "curobo", "warp", "torch"], {"PYTHONPATH": ":".join(item for item in (setting("FRIDAY_WARP_OVERLAY"), str(source)) if item)}),
    }
    extras = {
        "libero": (
            "from friday_agent.libero_episode import environment_identity, upstream_refusals, pool_tasks\n"
            "identity = environment_identity()\n"
            "told['identity'] = identity; told['refusals'] = upstream_refusals(identity); told['pool'] = len(pool_tasks('libero_90'))\n"
            "from friday_agent import panda_model\n"
            "told['panda'] = {'urdf': panda_model.URDF_SHA256, 'config': panda_model.CONFIG_SHA256}\n"
        ),
        "curobo": "import warp, importlib.metadata as m\ntold['warp'] = warp.config.version; told['curobo'] = m.version('nvidia_curobo'); told['warp_file'] = warp.__file__\n",
    }
    seen: dict[str, dict] = {}
    for name, (python, modules, more) in environments.items():
        told = probe(python, modules, extra=extras.get(name, ""), environment={**base, **more})
        if told is None:
            row(False, f"{name}: the environment is installed", f"{python} is missing")
            continue
        if "error" in told:
            row(False, f"{name}: the environment can be asked", told["error"])
            continue
        seen[name] = told
        row(told["python"] == setting("PIN_PYTHON_VERSION"), f"{name}: Python is the pinned version", told["python"])
        # A project installed for development is listed by its checkout, not by a version, and its source tree may
        # carry a second record of the same name: it is checked below by where it points, and left out here.
        editable_names = {normal(key) for key in told["editable"]}
        wanted = pinned(pins / f"freeze-{name}.txt")
        found = {normal(key): version_text(value) for key, value in told["packages"].items() if normal(key) not in editable_names}
        missing = sorted(set(wanted) - set(found))
        extra = sorted(set(found) - set(wanted))
        differ = sorted(f"{key} {found[key]} (pinned {wanted[key]})" for key in set(wanted) & set(found) if wanted[key] != found[key] and wanted[key].split("@")[-1] != found[key].split("@")[-1])
        if name == "curobo" and setting("FRIDAY_WARP_OVERLAY"):
            # An existing environment that holds a newer Warp and is given the pinned one on the path (as at UIC in round 40).
            differ = [item for item in differ if not item.startswith("warp-lang ")]
        problems = [f"missing {missing}"] * bool(missing) + [f"not pinned {extra}"] * bool(extra) + [f"other versions {differ}"] * bool(differ)
        row(not problems, f"{name}: the installed packages are the {len(wanted)} pinned ones (pins/freeze-{name}.txt)", "; ".join(problems)[:1500] or f"{len(found)} packages")
        failed = {module: where for module, where in told["modules"].items() if not where or str(where).startswith("IMPORT FAILED")}
        row(not failed, f"{name}: the entry points import", json.dumps(failed)[:1200] if failed else ", ".join(told["modules"]))
        editable = {key: value for key, value in told["editable"].items()}
        outside = {key: value for key, value in editable.items() if not under(value.removeprefix("file://"), aspire)}
        row(not outside, f"{name}: every editable installation is inside this checkout of ASPIRE", json.dumps(outside or editable)[:600])

    libero = seen.get("libero")
    framework: dict | None = None
    if libero and "identity" in libero:
        identity = libero["identity"]
        # One fingerprint a frozen version: the tree is judged by the one of the version it says it is, so that the doctor says the same of
        # a frozen tree whichever version it holds, and fails for a tree that was edited or whose version is not registered.
        state, told = framework_state(identity["framework"]["version"], identity["framework"]["code_hash"], registered_fingerprints())
        framework = {"version": identity["framework"]["version"], "code_hash": identity["framework"]["code_hash"], "state": state, "tree": str(tree)}
        row(state == "frozen", "the framework's source is a registered frozen version, by the fingerprint of the version it says it is", told)
        row(identity["upstream_code"]["code_hash"] == setting("PIN_ASPIRE_CODE_HASH"), "the code of cap_harness is the pinned one, by its hash", identity["upstream_code"]["code_hash"])
        row(not libero["refusals"], "the framework accepts the checkout of ASPIRE (it refuses an episode on any other)", ", ".join(libero["refusals"]) or "no refusal")
        packages = {"mujoco": "MUJOCO", "robosuite": "ROBOSUITE", "libero": "LIBERO", "numpy": "NUMPY", "cap-harness": "CAP_HARNESS", "torch": "TORCH"}
        other = {key: identity["packages"].get(key) for key, pin in packages.items() if identity["packages"].get(key) != setting(f"PIN_PKG_{pin}")}
        row(not other, "the packages an episode records are the pinned versions", json.dumps(other or identity["packages"]))
        row(under(libero["modules"].get("cap_harness"), aspire), "cap_harness is imported from this checkout of ASPIRE", str(libero["modules"].get("cap_harness")))
        row(under(libero["modules"].get("friday_agent"), tree), "friday_agent is imported from the framework tree", str(libero["modules"].get("friday_agent")))
        row(libero["pool"] == 90, "the benchmark's pool has its 90 tasks", str(libero["pool"]))
        # The framework holds a copy of the planner's description of the arm; the same comparison as tests/unit/test_release.py
        # makes when ASPIRE is beside the tree, made here wherever ASPIRE is.
        content = aspire / "third_party/curobo/curobo/content"
        files = {"urdf": content / "assets/robot/franka_description/franka_panda.urdf", "config": content / "configs/robot/franka.yml"}
        found = {key: hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else "missing" for key, path in files.items()}
        row(found == libero.get("panda"), "the framework's copy of the arm is cuRobo's description in this checkout (the two files it names)", json.dumps(found) if found != libero.get("panda") else "franka_panda.urdf, franka.yml")
    elif libero:
        row(False, "libero: the framework can describe the environment", json.dumps(libero.get("modules"))[:600])
    config = aspire / ".libero/config.yaml"
    if config.is_file():
        try:
            paths = json.loads(config.read_text(encoding="utf-8"))
        except ValueError:
            paths = dict(line.split(": ", 1) for line in config.read_text(encoding="utf-8").splitlines() if ": " in line)
        wrong = {key: value for key, value in paths.items() if not under(str(value).strip(), aspire) or (key != "datasets" and not Path(str(value).strip()).exists())}
        row(not wrong, "LIBERO's configuration points into this checkout of ASPIRE", json.dumps(wrong)[:600] if wrong else str(config))
    else:
        row(False, "LIBERO's configuration exists", str(config))

    sam3 = seen.get("sam3")
    if sam3:
        row(under(sam3["modules"].get("cap_harness.providers.sam3.service"), aspire) and under(sam3["modules"].get("sam3"), aspire / "third_party/sam3"),
            "sam3: the service and the model's code are those of this checkout", f"{sam3['modules'].get('cap_harness.providers.sam3.service')}; {sam3['modules'].get('sam3')}")
    pyroki = seen.get("pyroki")
    if pyroki:
        row(under(pyroki["modules"].get("cap_harness.providers.pyroki.service"), aspire), "pyroki: the service is that of this checkout", str(pyroki["modules"].get("cap_harness.providers.pyroki.service")))
    cache = Path(setting("FRIDAY_ROBOT_DESCRIPTIONS_CACHE") or home / ".cache/robot_descriptions") / setting("PIN_ROBOT_DESCRIPTION_REPO")
    commit = git(cache, "rev-parse", "HEAD").strip() if (cache / ".git").exists() else ""
    row(commit == setting("PIN_ROBOT_DESCRIPTION_COMMIT"), "pyroki: the robot model is fetched, at the pinned commit", f"{cache}: {commit or 'not fetched (deploy/friday install assets)'}")
    motion = seen.get("curobo")
    if motion:
        row(under(motion["modules"].get("friday_agent.motion_service"), tree), "motion: the service entry point is Friday's, from the framework tree", str(motion["modules"].get("friday_agent.motion_service")))
        row(under(motion["modules"].get("curobo"), aspire / "third_party/curobo"), "motion: cuRobo is the pinned submodule", str(motion["modules"].get("curobo")))
        row(motion.get("warp") == setting("PIN_WARP_VERSION"), "motion: Warp is the version round 40 ran with", f"{motion.get('warp')} from {motion.get('warp_file')}")
        row(motion.get("curobo") == setting("PIN_CUROBO_VERSION"), "motion: cuRobo reports the version of round 40", str(motion.get("curobo")))
        python = environments["curobo"][0]
        done = run([str(python), "-B", "-m", "friday_agent.motion_service", "--help"], environment={**base, **environments["curobo"][2]})
        row(done.returncode == 0 and "--selftest" in done.stdout, "motion: `python -m friday_agent.motion_service --help` answers", (done.stderr or "")[-300:])

    # ------------------------------------------------------------------ the weights of SAM3
    if options.weights != "skip":
        root = Path(setting("FRIDAY_HF_HOME")) / "hub" / ("models--" + setting("PIN_SAM3_REPO").replace("/", "--"))
        reference = root / "refs/main"
        if not reference.is_file():
            row(False, "sam3: the weights are in the Hugging Face cache", f"{reference} is missing (README, 'The weights of SAM3')")
        else:
            snapshot = root / "snapshots" / reference.read_text().strip()
            for file, size, digest in (("sam3.pt", setting("PIN_SAM3_CHECKPOINT_BYTES"), setting("PIN_SAM3_CHECKPOINT_SHA256")), ("config.json", setting("PIN_SAM3_CONFIG_BYTES"), setting("PIN_SAM3_CONFIG_SHA256"))):
                path = snapshot / file
                if not path.is_file():
                    row(False, f"sam3: {file} is in the cache", str(path))
                    continue
                same = str(path.stat().st_size) == size
                found = ""
                if same and options.weights == "full":
                    hasher = hashlib.sha256()
                    with open(path, "rb") as stream:
                        for block in iter(lambda: stream.read(1 << 22), b""):
                            hasher.update(block)
                    found = hasher.hexdigest()
                    same = found == digest
                row(same, f"sam3: {file} has the size{' and SHA-256' if options.weights == 'full' else ''} of round 40", f"{path.stat().st_size} bytes {found}")

    # ------------------------------------------------------------------ what a campaign needs beside the installation (CAMPAIGN.md)
    adapter = Path(setting("FRIDAY_DEPLOY_DIR")) / "host" / "scene_world_pool.py"
    found = hashlib.sha256(adapter.read_bytes()).hexdigest() if adapter.is_file() else "missing"
    row(found == setting("PIN_SCENE_ADAPTER_SHA256"), "campaign: the simulator's adapter behind a scene request is the pinned one (framework 0.52.0: placements by outline)", found)
    search = ":".join(item for item in (setting("FRIDAY_EXTRA_PATH"), "/usr/bin:/bin") if item)
    for name, what in (("bwrap", "the sandbox of a role's session and of a program"), ("claude", "the model client of a role's session")):
        where = shutil.which(name, path=search)
        # Not a failure of the installation: the acceptances need neither. A campaign with real sessions needs both.
        row(True if where else None, f"campaign: `{name}` is on the path of the settings ({what})", where or f"not found on {search}: needed before a real session of a role, not for the CPU acceptances")

    # ------------------------------------------------------------------ independence of other places
    for place in forbidden:
        hits = []
        for name, told in seen.items():
            hits += [f"{name}: search path {item}" for item in told["path"] if place in item]
            hits += [f"{name}: {key}" for key, text in told["texts"].items() if place in text]
            hits += [f"{name}: module {module} at {where}" for module, where in told["modules"].items() if where and place in str(where)]
            hits += [f"{name}: prefix {told[key]}" for key in ("prefix", "base_prefix") if place in told[key]]
        if config.is_file() and place in config.read_text(encoding="utf-8"):
            hits.append("LIBERO's configuration")
        for value in (str(aspire.resolve()), str(tree.resolve()), setting("FRIDAY_UV"), setting("FRIDAY_HF_HOME")):
            if place in value:
                hits.append(f"a setting: {value}")
        row(not hits, f"nothing of this installation is at or below {place}", "; ".join(hits)[:1500] or "the search paths, path files, installation records, pyvenv.cfg and LIBERO's configuration were searched")

    # ------------------------------------------------------------------ the devices, without using them
    if options.gpu:
        if shutil.which("nvidia-smi") is None:
            row(False, "nvidia-smi is installed")
        else:
            listed = run(["nvidia-smi", "--query-gpu=index,name,memory.total,memory.used,driver_version", "--format=csv,noheader"]).stdout.strip().splitlines()
            indices = {line.split(",")[0].strip() for line in listed}
            row(bool(listed), "the devices", " | ".join(listed))
            for name in ("FRIDAY_SAM3_GPU", "FRIDAY_MOTION_GPU", "FRIDAY_RENDER_GPU"):
                row(setting(name) in indices, f"{name} names a device of this machine", setting(name))
            vendor = [str(path) for directory in ("/usr/share/glvnd/egl_vendor.d", "/etc/glvnd/egl_vendor.d") for path in Path(directory).glob("*nvidia*.json")] if Path("/usr/share/glvnd").exists() or Path("/etc/glvnd").exists() else []
            row(bool(vendor), "NVIDIA's EGL is registered (the simulator renders through it)", ", ".join(vendor) or "no *nvidia*.json in the glvnd egl_vendor.d directories")

    failed = [item for item in ROWS if item["ok"] is False]
    print(f"doctor: {sum(item['ok'] is True for item in ROWS)} passed, {len(failed)} failed, {sum(item['ok'] is None for item in ROWS)} notes")
    if options.output:
        options.output.parent.mkdir(parents=True, exist_ok=True)
        options.output.write_text(json.dumps({"rows": ROWS, "identity": (libero or {}).get("identity"), "framework": framework}, indent=1, default=str), encoding="utf-8")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
