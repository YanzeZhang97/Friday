"""Grounding comparison report (design Section 4).
Usage: pilot/run.sh python scripts/analyze_grounding.py --scene1 ../outputs/pilot/grounding_scene1 --scene2 ../outputs/pilot/grounding_scene2 --out ../outputs/pilot/grounding_report
A scene directory without grounding.jsonl stops the script with its path; an attribution run that cannot be used is reported on stderr and skipped."""
from __future__ import annotations
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot.grounding_stats import load_rows, report, verdicts, render_markdown, attribute_calls, PRIMARY  # noqa: E402

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "outputs", "pilot"))


def attributions(spec: str, scenes) -> dict:
    """run:scene pairs -> {run: {"scene", **attribute_calls(run)}}; a run that cannot feed the projection is named on stderr and skipped."""
    att = {}
    for item in filter(None, spec.split(",")):
        run, scene = item.split(":")
        d = os.path.join(ROOT, run)
        missing = [p for p in (os.path.join(d, "calls.jsonl"), os.path.join(d, "perception.jsonl")) if not os.path.isfile(p)]
        if scene not in scenes:
            print(f"attribution run {run} skipped: {scene} is not analysed", file=sys.stderr)
        elif missing:
            print(f"attribution run {run} skipped: missing {missing[0]}", file=sys.stderr)
        else:
            at = attribute_calls(d)
            if at["n_calls"]:
                att[run] = {"scene": scene, **at}
            else:
                print(f"attribution run {run} skipped: none of its {at['n_unmatched']} calls has a perception record", file=sys.stderr)
    return att


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene1", default=None); ap.add_argument("--scene2", default=None); ap.add_argument("--out", required=True)
    ap.add_argument("--attribution-runs", default="o_binned_s0:scene1,x_priv:scene2", help="run:scene pairs whose failure attribution feeds the projection")
    a = ap.parse_args()
    paths = {s: p for s, p in (("scene1", a.scene1), ("scene2", a.scene2)) if p}
    if not paths:
        raise SystemExit("no scene given: pass --scene1 and/or --scene2, each a directory holding grounding.jsonl")
    rows = {}
    for s, p in paths.items():
        f = os.path.join(p, "grounding.jsonl")
        if not os.path.isfile(f):
            raise SystemExit(f"missing {f}")
        rows[s] = load_rows(f)
    att = attributions(a.attribution_runs, rows)
    rep = report(rows, att); rep["verdicts"] = verdicts(rep)
    rep["verdicts_exploratory"] = {c: verdicts(rep, c)["C-1"] for c in rep["conditions"] if c not in ("T", PRIMARY)}      # the stage-2 gate may pass on one of these
    with open(a.out + ".json", "w") as f:
        json.dump(rep, f, indent=1, default=lambda o: (o.item() if hasattr(o, "item") else str(o)))
    md = render_markdown(rep)
    with open(a.out + ".md", "w") as f:
        f.write(md)
    print(md)


if __name__ == "__main__":
    main()
