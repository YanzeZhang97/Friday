"""Tables B1 / B2 of the LIBERO-Pro benchmark (spec 2026-10-11 §6; pre-declaration §3-§4).
Usage: pilot/run.sh python scripts/analyze_bench_libero.py --arm full-noask=../outputs/pilot/bench_libero_full_noask [--arm full-ask=DIR ...] --out ../outputs/pilot/bench_libero_report [--figure]
   or: --runs runs.json with {"full-noask": dir, "full-ask": dir, "full-noask-F": dir, "frozen-noask": dir}. The driver log beside a run directory (DIR.log) supplies wall seconds."""
from __future__ import annotations
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot.bench import stats as S  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs"); ap.add_argument("--arm", action="append", default=[], help="name=dir, repeatable")
    ap.add_argument("--out", required=True); ap.add_argument("--boot", type=int, default=2000); ap.add_argument("--seed", type=int, default=20261011)
    ap.add_argument("--figure", action="store_true", help="also write <out>_order.png (success and questions over the episode order)")
    a = ap.parse_args()
    spec = json.load(open(a.runs)) if a.runs else {}
    for item in a.arm:
        name, _, d = item.partition("=")
        if not d:
            ap.error(f"--arm expects name=dir, got {item!r}")
        spec[name] = d
    if not spec:
        ap.error("no arms: pass --runs or --arm name=dir")
    arms = {name: S.load_arm(d) for name, d in spec.items()}
    rep = S.report(arms, a.boot, a.seed)
    fig = S.episode_order_figure(arms, a.out + "_order.png") if a.figure else None
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    json.dump(rep, open(a.out + ".json", "w"), indent=1, default=str)
    md = S.render_markdown(rep, fig)
    open(a.out + ".md", "w").write(md)
    print(md)


if __name__ == "__main__":
    main()
