"""Read-only host prerequisite capture; run on the Docker daemon's machine."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import platform
import subprocess


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("outputs/setup/host.json"))
    args = parser.parse_args()
    commands = {
        "os": ["cat", "/etc/os-release"],
        "identity": ["id"],
        "docker": ["docker", "version"],
        "compose": ["docker", "compose", "version"],
        "docker_context": ["docker", "context", "inspect"],
        "docker_runtimes": ["docker", "info", "--format", "{{range $k, $v := .Runtimes}}{{$k}} {{end}}"],
        "nvidia": ["nvidia-smi", "--query-gpu=index,name,uuid,driver_version,memory.total,memory.free", "--format=csv"],
        "container_toolkit": ["nvidia-container-cli", "--version"],
        "git_status": ["git", "status", "--short"],
    }
    report = dict(timestamp=datetime.now(timezone.utc).isoformat(), architecture=platform.machine(), checks={})
    for name, command in commands.items():
        try:
            result = subprocess.run(command, capture_output=True, text=True, timeout=30)
            report["checks"][name] = dict(returncode=result.returncode, stdout=result.stdout, stderr=result.stderr)
        except (OSError, subprocess.TimeoutExpired) as exc:
            report["checks"][name] = dict(returncode=-1, error=str(exc))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    for name, result in report["checks"].items():
        print(f"{name}: {'passed' if result['returncode'] == 0 else 'not verified'}")
    print(f"Evidence: {args.output}")
    # Git metadata and toolkit CLI are informative; container execution remains the decisive test.
    return int(any(report["checks"][name]["returncode"] != 0 for name in ("docker", "compose", "nvidia")))


if __name__ == "__main__":
    raise SystemExit(main())
