"""Agent A's independent recomputation of scene 2 of outputs/pilot/agent12_report.json (2026-10-14): the chosen plan's truth success per state,
questions and time from plans.jsonl, parent-cluster bootstrap (B = 2000, seed 20261011) as agent12_stats does, printed beside the report's values.
Run from the repository root: python3 -I .superpowers/sdd/2026-10-14-review-A/recompute_scene2.py"""
import json
import numpy as np

SC = "scene2"


def rows(p):
    with open(p) as f:
        return [json.loads(l) for l in f if l.strip()]


def boot_mean(vals, groups, B=2000, seed=20261011):
    vals = np.asarray(vals, float); groups = np.asarray(groups); ug = np.unique(groups); idx = {g: np.flatnonzero(groups == g) for g in ug}
    rng = np.random.default_rng(seed); out = []
    for _ in range(B):
        pick = rng.choice(ug, len(ug), replace=True); out.append(vals[np.concatenate([idx[g] for g in pick])].mean())
    return vals.mean(), np.percentile(out, 2.5), np.percentile(out, 97.5)


def load(arm):
    d = f"outputs/pilot/agent12_{SC}_{arm}"
    pe = [r for r in rows(f"{d}/plans.eval.jsonl") if not r.get("invalid")]
    pl = {(r["layout_id"], r["k"], r["plan"]): r for r in rows(f"{d}/plans.jsonl") if not r.get("invalid")}
    out = {}
    for r in pe:
        p = pl[(r["layout_id"], r["k"], r["plan"])]
        if p.get("chosen_plan") is not None and p["chosen_plan"] != r["plan"]:
            continue
        if p.get("chosen_plan") is None and r["plan"] != "direct":           # forced-branch arms enter with the direct plan, as agent12_stats
            continue
        out[(r["layout_id"], r["k"])] = {"success": float(r["success"]), "q": float(p["questions"]), "t": float(p["time_s"]), "parent": r["parent_id"],
                                          "plan": r["plan"], "outcomes": p["outcomes_agent"]}
    return out


rep = json.load(open("outputs/pilot/agent12_report.json"))["scenes"][SC]
A = {arm: load(arm) for arm in ("Full", "Fullrep", "Fullforced", "Frozenall", "noT", "noE", "A0", "neverask", "alwaysask", "askcontest")}
full = A["Full"]
m, lo, hi = boot_mean([v["success"] for v in full.values()], [v["parent"] for v in full.values()])
print(f"Full success: mine {m:.4f} [{lo:.4f},{hi:.4f}] n={len(full)}   report {rep['metrics']['Full']['success']}")
print(f"Full questions: mine {np.mean([v['q'] for v in full.values()]):.4f}  report {rep['metrics']['Full']['questions']['point']}")
print(f"Full time: mine {np.mean([v['t'] for v in full.values()]):.3f}  report {rep['metrics']['Full']['time_s']['point']}")
for arm in ("Fullforced", "Frozenall", "noT", "noE", "A0", "neverask", "alwaysask", "askcontest"):
    b = A[arm]; keys = [k for k in full if k in b]
    m, lo, hi = boot_mean([full[k]["success"] - b[k]["success"] for k in keys], [full[k]["parent"] for k in keys])
    print(f"Full - {arm}: mine {m:+.4f} [{lo:+.4f},{hi:+.4f}] n={len(keys)}   report {rep['paired'].get(f'Full - {arm}', {}).get('success')}")
rp = A["Fullrep"]; keys = [k for k in full if k in rp]
delta = abs(np.mean([full[k]["success"] for k in keys]) - np.mean([rp[k]["success"] for k in keys]))
same = np.mean([(full[k]["plan"] == rp[k]["plan"]) and (full[k]["outcomes"] == rp[k]["outcomes"]) for k in keys])
print(f"delta: mine {delta:.4f} identical {same:.4f} n={len(keys)}   report {rep['delta']}")
