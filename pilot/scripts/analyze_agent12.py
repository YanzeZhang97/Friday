"""Report of the agent v1.2 chain (pre-declaration + B's amendment set). Usage:
  pilot/run.sh python scripts/analyze_agent12.py --prefix ../outputs/pilot/agent12 --v11-prefix ../outputs/pilot/agent11 --out ../outputs/pilot/agent12_report [--scenes scene2,scene1] [--boot 2000] [--n-perm 200] [--no-memory]
Arms are discovered as <prefix>_<scene>_<arm>; an arm without rows is listed as missing (gates fail closed). The v1.1 B2 runs give the continuity row."""
from __future__ import annotations
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot import agent12_stats as S  # noqa: E402


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--prefix", required=True); ap.add_argument("--v11-prefix", default=None); ap.add_argument("--out", required=True)
    ap.add_argument("--scenes", default="scene2,scene1"); ap.add_argument("--arms", default=",".join(S.ARMS)); ap.add_argument("--boot", type=int, default=S.N_BOOT)
    ap.add_argument("--seed", type=int, default=S.SEED); ap.add_argument("--n-perm", type=int, default=200); ap.add_argument("--no-memory", action="store_true")
    a = ap.parse_args()
    runs, missing, v11 = {}, {}, {}
    for sc in a.scenes.split(","):
        runs[sc] = {}
        for arm in a.arms.split(","):
            d = f"{a.prefix}_{sc}_{arm}"
            try:
                r = S.load_arm(d)
                if len(r["plans_eval"]) == 0:
                    raise FileNotFoundError("no rows")
                runs[sc][arm] = r
            except FileNotFoundError as e:
                missing.setdefault(sc, {})[arm] = str(e)
        if a.v11_prefix:
            try:
                v11[sc] = S.load_arm(f"{a.v11_prefix}_{sc}_B2")
            except FileNotFoundError as e:
                missing.setdefault(sc, {})["v1.1 B2"] = str(e)
    rep = S.report(runs, v11 or None, missing, a.boot, a.seed, a.n_perm, memory=not a.no_memory)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    json.dump(rep, open(a.out + ".json", "w"), indent=1, default=str)
    md = S.render_markdown(rep); open(a.out + ".md", "w").write(md); print(md)


if __name__ == "__main__":
    main()
