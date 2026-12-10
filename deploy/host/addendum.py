"""An addendum of a campaign's registrations that names a change of the host's logic. Host side, CPU.

    deploy/friday campaign addendum show "WHAT CHANGED AND AT WHOSE WORD"
    deploy/friday campaign addendum write "WHAT CHANGED AND AT WHOSE WORD"

A registration holds the digest of the host's own logic (friday_agent.cycle_host.host_record: every source file of the framework,
the files of deploy/ that drive a campaign, the launchers, the simulator's adapter), and a step that changes anything is refused
once that digest is another one. An addendum beside the registration names the digest as it is now, with what changed and at
whose word; it adds no term and replaces none. One is written for the sequence's registration and for the registration of every
task whose cycle is not closed, each once for a given state of the host's logic. (The operator's addendum40a.py of round 40 at UIC, in
general form.) Moving the checkout or the campaign's directory changes the digest as well: the paths are part of it.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import places as P

import friday_agent
from friday_agent import cycle_host


def open_registrations() -> list[Path]:
    found = [P.registration()]
    registered = json.loads(P.registration().read_text(encoding="utf-8"))
    state = P.HOST / registered["dir"] / "sequence.json"
    if state.is_file():
        for task in json.loads(state.read_text(encoding="utf-8"))["tasks"]:
            cycle = P.HOST / task["cycle_dir"] / "state.json"
            if not (cycle.is_file() and json.loads(cycle.read_text(encoding="utf-8")).get("closed")):
                found.append(P.HOST / task["registration"])
    return found


def addendum(path: Path, what: str) -> tuple[Path | None, dict]:
    registered = json.loads(path.read_text(encoding="utf-8"))
    before = registered.get("host") or registered.get("host_at_registration") or {}
    record = cycle_host.host_record(scripts=registered.get("host_scripts") or (), world=P.WORLD)
    existing = sorted(path.parent.glob(path.stem + ".addendum-*.json"))
    allowed = [before.get("sha256"), *[json.loads(item.read_text(encoding="utf-8")).get("host_sha256") for item in existing]]
    told = {"entry": "addendum", "to": path.name, "to_sha256": P.sha256(path), "by": P.experiment()["by"], "at": time.strftime("%F %T %Z"), "what": what, "terms": {},
            "framework_version": friday_agent.FRAMEWORK_VERSION, "host_sha256": record["sha256"], "host": {key: record[key] for key in ("framework_version", "framework_sources_sha256", "driver", "scripts")},
            "host_before": before.get("sha256"), "framework_sources_unchanged": record["framework_sources_sha256"] == before.get("framework_sources_sha256"), "checkout": P.checkout()}
    if record["sha256"] in allowed:
        return None, told
    return path.parent / f"{path.stem}.addendum-{len(existing) + 1}.json", told


def main() -> int:
    if len(sys.argv) != 3 or sys.argv[1] not in ("show", "write") or not sys.argv[2].strip():
        raise SystemExit('addendum show|write "WHAT CHANGED AND AT WHOSE WORD"')
    for path in open_registrations():
        target, told = addendum(path, sys.argv[2])
        written = False
        if target is not None and sys.argv[1] == "write":
            target.write_text(json.dumps(told, indent=1), encoding="utf-8")
            target.chmod(0o400)
            written = True
        print(json.dumps({"to": path.name, "needed": target is not None, "addendum": None if target is None else target.name, "host_sha256": told["host_sha256"][:16], "host_before": (told["host_before"] or "")[:16],
                          "framework": told["framework_version"], "framework_sources_unchanged": told["framework_sources_unchanged"], "written": written}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
