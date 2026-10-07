"""Report of the agent v1 evaluation. Usage: pilot/run.sh python scripts/analyze_agent.py --runs ../outputs/pilot/agent_runs.json --out ../outputs/pilot/agent_report
runs.json: {"scene1": {"B0": dir, "B1": dir, "B2": dir, "B2rep": dir, "B2-noask": dir, ...}, "scene2": {...}, "ask_sweep": {"scene2": {"3": dir, "10": dir, "100": dir}, "scene1": {...}}}
(the 30 s point of the sweep is B2 itself)."""
from __future__ import annotations
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot import agent_stats as S  # noqa: E402


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--runs", required=True); ap.add_argument("--out", required=True); a = ap.parse_args()
    spec = json.load(open(a.runs))
    runs = {scene: {arm: S.load_run(d) for arm, d in arms.items()} for scene, arms in spec.items() if scene != "ask_sweep"}
    sweep = None
    if spec.get("ask_sweep"):
        sweep = {scene: S.ask_sweep({cost: S.load_run(d) for cost, d in m.items()}, runs.get(scene, {}).get("B2")) for scene, m in spec["ask_sweep"].items()}
    rep = S.report(runs, sweep); rep["gates"] = S.gates(rep); rep["thresholds"] = S.THRESHOLDS
    json.dump(rep, open(a.out + ".json", "w"), indent=1, allow_nan=False, default=str)
    open(a.out + ".md", "w").write(S.render_markdown(rep))
    print(open(a.out + ".md").read())


if __name__ == "__main__":
    main()
