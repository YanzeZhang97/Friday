"""Train the false-refusal model under one perception arm, test under another (same states, same planner): a measured body x tool interaction."""
import json, numpy as np
feats = ["mean_idx", "n_late", "nn_dist_belief", "is_free"]
def load(run):
    rows = [r for r in json.load(open(f"reliab_rows_{run}.json")) if r["gok"] is False]
    X = np.array([[ (1.0 if r["clearance_bin"] == "free" else 0.0) if f == "is_free" else (0.0 if r[f] is None or r[f] != r[f] else float(r[f])) for f in feats] for r in rows])
    y = np.array([1.0 if r["y_truth_feasible"] else 0.0 for r in rows]); return X, y
def fit(X, y, lam=1.0):
    X = np.hstack([np.ones((len(X), 1)), X]); w = np.zeros(X.shape[1])
    for _ in range(200):
        p = 1 / (1 + np.exp(-X @ w)); g = X.T @ (p - y) + lam * np.r_[0, w[1:]]
        H = X.T @ (X * (p * (1 - p))[:, None]) + lam * np.diag(np.r_[0, np.ones(len(w) - 1)]); w -= np.linalg.solve(H, g)
    return w
def pred(w, X): return 1 / (1 + np.exp(-np.hstack([np.ones((len(X), 1)), X]) @ w))
def auc(s, y):
    pos, neg = s[y == 1], s[y == 0]; return float(np.mean([(a > b) + 0.5 * (a == b) for a in pos for b in neg]))
D = {r: load(r) for r in ("agent11_scene1_B0", "agent11_scene1_B1", "agent11_scene1_B2")}
for tr, te in [(("agent11_scene1_B0", "agent11_scene1_B1"), "agent11_scene1_B2"), (("agent11_scene1_B2",), "agent11_scene1_B1"), (("agent11_scene1_B2",), "agent11_scene1_B0")]:
    X = np.vstack([D[r][0] for r in tr]); y = np.concatenate([D[r][1] for r in tr])
    mu, sd = X.mean(0), X.std(0) + 1e-9
    w = fit((X - mu) / sd, y); s = pred(w, (D[te][0] - mu) / sd); yt = D[te][1]
    print(f"train {'+'.join(t[-2:] for t in tr):6s} -> test {te[-2:]}: AUC {auc(s, yt):.3f}; Brier {np.mean((s - yt) ** 2):.4f} vs test base-rate {np.mean((yt.mean() - yt) ** 2):.4f}; train error rate {y.mean():.2f}, test error rate {yt.mean():.2f}")
