"""Gate G-0: compare two agent run directories after B-0016's excluded fields. Usage:
  pilot/run.sh python scripts/compare_equiv.py --a ../outputs/pilot/c1gate_replay_scene1_B0 --b ../outputs/pilot/agent11_scene1_B0 --prefix --cross-version
Exit 0 only when IDENTICAL. `--prefix`: `--a` is a --limit run; only its states are compared and the store files are skipped."""
from __future__ import annotations
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot.equiv import compare_runs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--a", required=True); ap.add_argument("--b", required=True)
    ap.add_argument("--cross-version", action="store_true"); ap.add_argument("--prefix", action="store_true"); ap.add_argument("--no-images", action="store_true")
    ap.add_argument("--record-replay", action="store_true", help="a replay run against its own recording: the cache mode differs by construction")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    rep = compare_runs(os.path.abspath(a.a), os.path.abspath(a.b), cross_version=a.cross_version, prefix=a.prefix, images=not a.no_images, record_replay=a.record_replay)
    print(f"== {os.path.basename(a.a)} vs {os.path.basename(a.b)} (cross_version={a.cross_version}, prefix={a.prefix}) ==")
    for rel, c in rep.files.items():
        print(f"{rel:28s} -> {'identical' if not c else c}")
    for n in rep.notes:
        print("note:", n)
    print("IDENTICAL" if rep.identical else "DIFFERENT")
    if a.out:
        json.dump({"a": a.a, "b": a.b, "cross_version": a.cross_version, "prefix": a.prefix, "record_replay": a.record_replay, "identical": rep.identical, "files": rep.files, "notes": rep.notes}, open(a.out, "w"), indent=1)
    sys.exit(0 if rep.identical else 1)


if __name__ == "__main__":
    main()
