"""Per-object constant bias (median raw error vector over intended-object, non-gross estimates) of a run: the privileged ceiling's input.
Usage: pilot/run.sh python scripts/bias_from_run.py --run ../outputs/pilot/x_none --out ../outputs/pilot/x_none/bias.json"""
from __future__ import annotations
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot.transfer_stats import bias_from_run  # noqa: E402
from cap_pilot.scenecfg import SCENE2  # noqa: E402


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--run", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--objects", default=",".join(SCENE2.graspable))
    a = ap.parse_args()
    b = bias_from_run(a.run, a.objects.split(","))
    json.dump(b, open(a.out, "w"), indent=1); print(json.dumps({k: [round(x * 1000, 2) for x in v] for k, v in b.items()}, indent=1), "(mm)")


if __name__ == "__main__":
    main()
