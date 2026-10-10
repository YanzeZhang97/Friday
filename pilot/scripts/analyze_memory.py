"""Offline memory statistics over agent runs (spec §5.1 item 7): held-out log-loss per entry and per kind against the routine constant and the declared
prior, the outcome-permutation replay, the composition residual. Usage:
  pilot/run.sh python scripts/analyze_memory.py --run ../outputs/pilot/agent11_scene1_B2 --run ../outputs/pilot/agent11_scene2_B2 --out ../outputs/pilot/memory_agent11
Read-only on the runs; writes PREFIX.json and PREFIX.txt."""
from __future__ import annotations
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot import memory_stats as MS
from cap_pilot.agent.capability import load_priors

HERE = os.path.dirname(os.path.abspath(__file__))


def _load(p):
    return [json.loads(l) for l in open(p) if l.strip()]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--run", action="append", required=True); ap.add_argument("--out", required=True); ap.add_argument("--n-perm", type=int, default=200)
    a = ap.parse_args(); priors = load_priors(os.path.join(HERE, "..", "cap_pilot", "agent", "priors_v1.json")); res, lines = {}, []
    for d in a.run:
        steps = _load(os.path.join(d, "steps.jsonl")); evals = _load(os.path.join(d, "steps.eval.jsonl")); meta = json.load(open(os.path.join(d, "meta.json")))
        stream = MS.update_stream(steps); n_states = int(meta["n_states"])
        r = {"lopo": MS.lopo_logloss(stream, priors), "permutation": MS.permutation_replay(stream, priors, 10.0, n_states, n_perm=a.n_perm), "composition": MS.composition_residual(steps, evals)}
        if os.path.exists(os.path.join(d, "plans.jsonl")) and os.path.exists(os.path.join(d, "plans.eval.jsonl")):
            r["lambda_appendix"] = MS.lambda_rescore(_load(os.path.join(d, "plans.jsonl")), _load(os.path.join(d, "plans.eval.jsonl")))      # D15: the appendix re-scoring (commit 2 Task 7)
        r["composition"]["cells"] = {f"{k[0]}|gok={k[1]}": v for k, v in r["composition"]["cells"].items()}
        res[os.path.basename(d)] = r
        lines.append(f"== {os.path.basename(d)}: {len(stream)} updates, {n_states} states")
        for c in ("class_B", "class_T"):
            if c in r["lopo"]:
                x = r["lopo"][c]; lines.append(f"   {c}: n={x['n']} logloss learned {x['learned']:.4f} const {x['const']:.4f} prior {x['prior']:.4f} -> {x['verdict']}")
        for name, v in r["permutation"].items():
            if name != "asis":
                lines.append(f"   permutation {name}: as-is {v['asis']:+.4f} perm [{v['perm_p5']:+.4f}, {v['perm_p95']:+.4f}] inside95={v['inside_central_95']}")
        for cell, v in r["composition"]["cells"].items():
            lines.append(f"   composition {cell}: n={v['n']} rate {v['rate']:.3f}")
        for lam, v in r.get("lambda_appendix", {}).items():
            lines.append(f"   lambda {lam} s/success: mean V {v['mean_v']:+.4f} (n {v['n']}, success {v['success_rate']:.3f}, time {v['mean_time_s']:.1f} s)")
    json.dump(res, open(a.out + ".json", "w"), indent=1); open(a.out + ".txt", "w").write("\n".join(lines) + "\n"); print("\n".join(lines))


if __name__ == "__main__":
    main()
