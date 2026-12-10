"""Make the fixture of the CPU acceptance of the loop from records of one task of a run root. Host side, CPU, standard library only.

    python3 deploy/checks/make_loop_fixture.py --run-root ROOT --task-id N --look LOOK \\
        --first SESSION RUN --revised SESSION RUN --out DIR

The CPU acceptance (deploy/friday accept-loop) runs no simulator, asks no service and opens no model session. In their place it
replays what one task of an earlier sequence left: the look at its first development start, the first program an Actor handed over
on an empty library with the record of its run, and the revision that followed with the record of its run. This script copies
those out of a run root into a small folder, the fixture, which is kept outside Git like the run root it comes from: it holds
host-side records (the host's trajectory and its evaluation of the two runs).

With them go the evaluator's two host-side files of that run root (`evaluator/`), which `campaign init` wants.

What is copied of a run: the rows of its public record (`record.jsonl`), the arrays its reset row names (the first observation),
the host's files of the run, and the export of its public record as the host made it for a role's workspace, without the folder
of frames (`media/`). The arrays of the other steps stay where they are: a public record of an episode is some gigabytes. The
stand-ins of the acceptance put a run's export where the framework would make one, so nothing asks for the missing arrays.

The fixture names no path of the machine it was made on; the summaries inside do, as records of their runs, and a stand-in
rewrites what the driver reads of them.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
import time
from pathlib import Path

HOST_FILES = ("summary.json", "evaluation.json", "handling.v8.json", "completion.json", "host.jsonl", "shared_calls.jsonl")
HANDED = ("program.py", "skill_model.json", "monitor.py", "monitor_spec.json", "notes.md", "expectations.json", "diagnosis.json", "reuse.json")
ARRAY = re.compile(r"\d{6}\.npz")


def record_digest(public: Path) -> str:
    """friday_agent.cycle_three._record_digest: the name an export is kept under."""
    told = hashlib.sha256()
    for path in sorted(item for item in public.glob("*.jsonl") if item.is_file()):
        told.update(path.name.encode("utf-8") + b"\0" + path.read_bytes())
    return told.hexdigest()[:24]


def copy_run(root: Path, run: str, target: Path, *, export: bool = True) -> dict:
    public, host, exports = root / "public" / run, root / "host_only" / run, root / "host_only" / "exports"
    (target / "public" / "arrays").mkdir(parents=True)
    (target / "host").mkdir()
    shutil.copyfile(public / "record.jsonl", target / "public" / "record.jsonl")
    with open(public / "record.jsonl", encoding="utf-8") as stream:
        reset = next(line for line in stream if json.loads(line).get("record") == "reset")
    arrays = sorted(set(ARRAY.findall(reset)))
    for name in arrays:
        shutil.copyfile(public / "arrays" / name, target / "public" / "arrays" / name)
    kept = []
    for name in HOST_FILES:
        if (host / name).is_file():
            shutil.copyfile(host / name, target / "host" / name)
            kept.append(name)
    digest = record_digest(public)
    if not export:      # a look is given to a session as the files of its reset, made from the reset row and its arrays; it has no export
        return {"from_run": run, "record_digest": digest, "reset_arrays": arrays, "host_files": kept}
    made = exports / "by-record" / digest
    if not made.is_dir():
        raise SystemExit(f"the export of {run} is not in the run root's cache ({made}): a session was never given this run")
    shutil.copytree(made, target / "export", ignore=shutil.ignore_patterns("media"))
    return {"from_run": run, "record_digest": digest, "reset_arrays": arrays, "host_files": kept, "export_without": ["media"]}


def copy_handed(root: Path, session: str, target: Path) -> dict:
    out = root / "host_only" / "dev" / session / "actor_out"
    target.mkdir(parents=True)
    kept = []
    for name in HANDED:
        if (out / name).is_file():
            shutil.copyfile(out / name, target / name)
            kept.append(name)
    return {"from_session": session, "files": kept}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--run-root", required=True, type=Path)
    parser.add_argument("--task-id", required=True, type=int)
    parser.add_argument("--suite", default="libero_90")
    parser.add_argument("--look", required=True)
    parser.add_argument("--first", required=True, nargs=2, metavar=("SESSION", "RUN"), help="the first program, and its run that did not meet the registered outcome")
    parser.add_argument("--revised", required=True, nargs=2, metavar=("SESSION", "RUN"), help="the revision, and its run that met the registered outcome")
    parser.add_argument("--out", required=True, type=Path)
    options = parser.parse_args()
    root, out = options.run_root, options.out
    if out.exists():
        raise SystemExit(f"{out} exists: a fixture is made once")
    out.mkdir(parents=True, mode=0o700)
    told = {"entry": "loop_fixture", "made_at": time.strftime("%F %T %Z"), "made_by": "deploy/checks/make_loop_fixture.py", "suite": options.suite, "task_id": options.task_id,
            "what": "records of one task of an earlier sequence, replayed by the stand-ins of the CPU acceptance of the loop in the place of the simulator, the services and the model",
            "host_side": "holds the host's trajectory and evaluation of two runs: kept outside Git and out of every role's reach",
            "look": copy_run(root, options.look, out / "look", export=False),
            "runs": {"failed": copy_run(root, options.first[1], out / "runs" / "failed"), "passed": copy_run(root, options.revised[1], out / "runs" / "passed")},
            "handed": {"first": copy_handed(root, options.first[0], out / "handed" / "first"), "revised": copy_handed(root, options.revised[0], out / "handed" / "revised")}}
    (out / "evaluator").mkdir()
    for name in ("handling_reference.v4.json", "motion_reference.json"):      # what `campaign init --evaluator` wants: the run root's own two files
        shutil.copyfile(root / "host_only" / name, out / "evaluator" / name)
    told["evaluator"] = {name: hashlib.sha256((out / "evaluator" / name).read_bytes()).hexdigest() for name in ("handling_reference.v4.json", "motion_reference.json")}
    for name, run in told["runs"].items():
        evaluation = json.loads((out / "runs" / name / "host" / "evaluation.json").read_text(encoding="utf-8"))
        run["task_success"] = evaluation.get("task_success")
    files = sorted(path for path in out.rglob("*") if path.is_file())
    told["files"] = len(files)
    told["bytes"] = sum(path.stat().st_size for path in files)
    (out / "SHA256SUMS").write_text("".join(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.relative_to(out)}\n" for path in files), encoding="utf-8")
    (out / "manifest.json").write_text(json.dumps(told, indent=1), encoding="utf-8")
    print(json.dumps({key: told[key] for key in ("task_id", "files", "bytes")} | {"runs": {name: {"task_success": run["task_success"], "reset_arrays": run["reset_arrays"]} for name, run in told["runs"].items()},
                                                                                 "look": told["look"]["reset_arrays"], "handed": told["handed"], "out": str(out)}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
