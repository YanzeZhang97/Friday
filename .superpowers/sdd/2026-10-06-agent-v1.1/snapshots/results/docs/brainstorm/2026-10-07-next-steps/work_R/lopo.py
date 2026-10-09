"""Leave-one-parent-out logistic regression (numpy, L2) on agent-computable features; out-of-fold AUC and a top-k check."""
import json, sys, numpy as np
rows = json.load(open(sys.argv[1])); gok_val = sys.argv[2] == "True"
feats = sys.argv[3].split(",")
sub = [r for r in rows if r["gok"] is gok_val]
def fx(r):
    out = []
    for f in feats:
        if f == "is_free": out.append(1.0 if r["clearance_bin"] == "free" else 0.0)
        elif f == "is_blocked": out.append(1.0 if r["clearance_bin"] == "blocked" else 0.0)
        elif f == "unverified": out.append(1.0 if r["status"] == "unverified" else 0.0)
        else:
            v = r[f]; out.append(0.0 if v is None or v != v else float(v))
    return out
X = np.array([fx(r) for r in sub]); y = np.array([1.0 if r["y_truth_feasible"] != gok_val else 0.0 for r in sub])
mu, sd = X.mean(0), X.std(0) + 1e-9; X = (X - mu) / sd
X = np.hstack([np.ones((len(X), 1)), X])
def fit(X, y, lam=1.0):
    w = np.zeros(X.shape[1])
    for _ in range(200):
        p = 1 / (1 + np.exp(-X @ w)); g = X.T @ (p - y) + lam * np.r_[0, w[1:]]
        H = X.T @ (X * (p * (1 - p))[:, None]) + lam * np.diag(np.r_[0, np.ones(len(w) - 1)])
        w -= np.linalg.solve(H + 1e-9 * np.eye(len(w)), g)
    return w
parents = sorted({r["parent"] for r in sub}); oof = np.zeros(len(sub))
for p in parents:
    te = np.array([r["parent"] == p for r in sub]); w = fit(X[~te], y[~te]); oof[te] = 1 / (1 + np.exp(-X[te] @ w))
def auc(s, y):
    pos, neg = s[y == 1], s[y == 0]
    return float(np.mean([(a > b) + 0.5 * (a == b) for a in pos for b in neg]))
order = np.argsort(-oof)
print(f"gok={gok_val} n={len(sub)} errors={int(y.sum())} feats={feats}: LOPO AUC {auc(oof, y):.3f}; Brier {np.mean((oof - y) ** 2):.4f} vs base-rate {np.mean((y.mean() - y) ** 2):.4f}")
for k in (10, 20, 30):
    print(f"   top-{k} by predicted risk: {int(y[order[:k]].sum())} errors")
