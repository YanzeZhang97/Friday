"""Observe-subtask report (design Section 4).
Usage: pilot/run.sh python scripts/analyze_observe.py --scene1 ../outputs/pilot/observe_scene1 --scene2 ../outputs/pilot/observe_scene2 --out ../outputs/pilot/observe_report
A scene directory without observe.jsonl, or whose observe.jsonl holds no usable row (empty, or only invalid states), stops the script with its path."""
from __future__ import annotations
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot.observe_stats import load_rows, report, render_markdown  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene1", default=None); ap.add_argument("--scene2", default=None); ap.add_argument("--out", required=True)
    a = ap.parse_args()
    paths = {s: p for s, p in (("scene1", a.scene1), ("scene2", a.scene2)) if p}
    if not paths:
        raise SystemExit("no scene given: pass --scene1 and/or --scene2, each a directory holding observe.jsonl")
    rows = {}
    for s, p in paths.items():
        f = os.path.join(p, "observe.jsonl")
        if not os.path.isfile(f):
            raise SystemExit(f"missing {f}")
        rows[s] = load_rows(f)
        if not rows[s]:
            raise SystemExit(f"no usable rows in {f}")
    rep = report(rows)
    with open(a.out + ".json", "w") as f:
        json.dump(rep, f, indent=1, allow_nan=False, default=lambda o: (o.item() if hasattr(o, "item") else str(o)))
    md = render_markdown(rep)
    with open(a.out + ".md", "w") as f:
        f.write(md)
    print(md)


if __name__ == "__main__":
    main()
