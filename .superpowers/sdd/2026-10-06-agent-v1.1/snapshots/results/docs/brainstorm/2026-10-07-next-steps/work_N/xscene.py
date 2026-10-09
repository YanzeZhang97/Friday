"""Read-only: do Act.success cells (shape_bin, clearance_bin) learned in one scene predict the other scene's realised outcomes?
Realised counts = posterior minus the prior pseudo-counts (Act.success prior p 0.88, N0 10). Weighted updates (verdict weights) as stored."""
import json
BASE = "/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot"
P0, N0 = 0.88, 10.0
def cells(scene, arm="B2", prefix="agent_"):
    d = json.load(open(f"{BASE}/{prefix}{scene}_{arm}/store/capability.json"))
    out = {}
    for e in d["entries"]:
        if not e["key"].startswith("Act.success|"):
            continue
        s = e["alpha"] - P0 * N0; f = e["beta"] - (1 - P0) * N0
        out[e["key"].split("|", 1)[1]] = (s, f)
    return out
def brier(target, pred):
    num = den = 0.0
    for k, (s, f) in target.items():
        p = pred(k)
        num += s * (1 - p) ** 2 + f * p ** 2; den += s + f
    return num / den, den
c2, c1 = cells("scene2"), cells("scene1")
print(f"{'cell':40s} {'scene2 s/n':>14s} {'rate':>6s} {'scene1 s/n':>14s} {'rate':>6s}")
for k in sorted(set(c1) | set(c2)):
    a = c2.get(k); b = c1.get(k)
    fa = f"{a[0]:.1f}/{a[0]+a[1]:.1f}" if a else "-"; ra = f"{a[0]/(a[0]+a[1]):.3f}" if a and a[0]+a[1] > 0 else "-"
    fb = f"{b[0]:.1f}/{b[0]+b[1]:.1f}" if b else "-"; rb = f"{b[0]/(b[0]+b[1]):.3f}" if b and b[0]+b[1] > 0 else "-"
    print(f"{k:40s} {fa:>14s} {ra:>6s} {fb:>14s} {rb:>6s}")
for name, tgt, src in [("scene1 outcomes", c1, c2), ("scene2 outcomes", c2, c1)]:
    tot_s = sum(s for s, f in tgt.values()); tot_n = sum(s + f for s, f in tgt.values())
    def from_src(k, src=src):
        if k in src and sum(src[k]) > 0:
            s, f = src[k]; return (s + P0 * N0) / (s + f + N0)     # the other scene's posterior for this cell
        return P0
    b_prior, n = brier(tgt, lambda k: P0)
    b_base, _ = brier(tgt, lambda k: tot_s / tot_n)
    b_src, _ = brier(tgt, from_src)
    b_self, _ = brier(tgt, lambda k: tgt[k][0] / sum(tgt[k]))
    print(f"{name}: n={n:.0f}  Brier prior0.88={b_prior:.4f}  own-base-rate={b_base:.4f}  other-scene cells={b_src:.4f}  own cells (in-sample)={b_self:.4f}")
