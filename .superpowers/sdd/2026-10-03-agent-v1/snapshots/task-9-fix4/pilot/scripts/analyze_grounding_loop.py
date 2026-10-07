"""Stage 2 report: text vs point grounding in the closed loop, paired by call and, beside it, by plan (design Section 5).
Usage: pilot/run.sh python scripts/analyze_grounding_loop.py --pairs scene2:x_text_binned_frozen:x_point_binned_frozen,scene1:o_text_binned_s0:o_point_binned_s0 --out ../outputs/pilot/grounding_loop_report
A run is a directory under outputs/pilot holding calls.jsonl, plans.jsonl and perception.jsonl; a missing one stops the script with its path."""
from __future__ import annotations
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot.layouts import load_specs  # noqa: E402
from cap_pilot.scenecfg import SCENES  # noqa: E402
from cap_pilot.grounding_stats import loop_report, loop_verdict, render_loop_markdown  # noqa: E402

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "outputs", "pilot"))
RUN_FILES = ("calls.jsonl", "plans.jsonl", "perception.jsonl")


def run_dir(name: str) -> str:
    """The run's directory, once it is known to hold what loop_report reads; otherwise SystemExit naming the first missing path."""
    d = os.path.join(ROOT, name)
    for path in (d, *(os.path.join(d, f) for f in RUN_FILES)):
        if not os.path.exists(path):
            raise SystemExit(f"missing {path}")
    return d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pairs", required=True, help="scene:text_run:point_run, comma separated"); ap.add_argument("--out", required=True)
    a = ap.parse_args()
    pairs = []
    for item in a.pairs.split(","):                                  # every input is checked before anything is computed
        scene, text, point = item.split(":")
        if scene not in SCENES:
            raise SystemExit(f"unknown scene {scene!r}; one of {sorted(SCENES)}")
        pairs.append((scene, run_dir(text), run_dir(point)))
    reps = {}
    for scene, text, point in pairs:
        load_specs(SCENES[scene])
        reps[scene] = loop_report(text, point, scene)
        reps[scene]["verdict"] = loop_verdict(reps[scene])
    with open(a.out + ".json", "w") as f:                           # loop_report reports a rate that does not exist as None: a NaN left here fails the dump
        json.dump(reps, f, indent=1, allow_nan=False, default=lambda o: (o.item() if hasattr(o, "item") else str(o)))
    md = render_loop_markdown(reps)
    with open(a.out + ".md", "w") as f:
        f.write(md)
    print(md)


if __name__ == "__main__":
    main()
