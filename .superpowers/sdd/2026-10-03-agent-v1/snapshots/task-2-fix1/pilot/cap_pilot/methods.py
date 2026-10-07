"""Offline evaluation: data loading, capability predictor C, whole-plan predictor Q, rule baselines, decisions, metrics.

Ex-ante inputs are the initial-state and nominal-state features and planner rollouts; executed branch outcomes are
evaluator-only. EX_ANTE_COLUMNS / OUTCOME_COLUMNS make that separation explicit and testable.
"""
from __future__ import annotations
import glob
import json
import os
from dataclasses import dataclass
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier, GradientBoostingRegressor
from sklearn.isotonic import IsotonicRegression
from cap_pilot.features import FEATURE_KEYS, FULL_KEYS, phi_full

LAMBDAS = (0.0, 0.005, 0.01, 0.02, 0.05)          # per simulated second, predeclared (spec Section 8)
PLAN_NAMES = ("direct", "prep_o1", "prep_o2")
EX_ANTE_COLUMNS = ("phi_cheap", "phi_full", "R", "layout_id", "k", "plan", "kind", "obj", "dest", "band", "clearance")
OUTCOME_COLUMNS = ("success", "raw_success", "failure_stage", "sim_seconds", "control_steps", "side_effects", "post_poses",
                   "target_success", "prep_success", "native_success")
BAND_ORDER = ("blocked", "tight", "near", "free")


# ---------------------------------------------------------------------- loading
def _read_jsonl(path):
    if not os.path.exists(path):
        return []
    with open(path) as f:
        return [json.loads(l) for l in f if l.strip()]


_KEYS = {"calls.jsonl": ("call_id",), "plans.jsonl": ("layout_id", "k", "plan"), "rollouts.jsonl": ("layout_id", "k"),
         "features.jsonl": ("layout_id", "k", "kind", "plan")}


def _read_all(out_dir, name):
    """Merged file if present, else the worker shards; rows de-duplicated by their natural key (last wins)."""
    merged = os.path.join(out_dir, name)
    rows = _read_jsonl(merged) if os.path.exists(merged) else []
    if not rows:
        for wdir in sorted(glob.glob(os.path.join(out_dir, "workers", "*"))):
            rows += _read_jsonl(os.path.join(wdir, name))
    key = _KEYS.get(name)
    if key:
        seen = {}
        for r in rows:
            seen[tuple(r.get(k) for k in key)] = r
        rows = list(seen.values())
    return rows


@dataclass
class Run:
    calls: pd.DataFrame
    plans: pd.DataFrame
    rollouts: list
    features: list
    splits: dict | None
    executor: dict | None
    out_dir: str

    def feature_index(self):
        """(layout_id, k, kind, plan) -> feature row."""
        return {(f["layout_id"], f["k"], f["kind"], f["plan"]): f for f in self.features}

    def rollout_index(self):
        return {(r["layout_id"], r["k"]): r["R"] for r in self.rollouts}


def load_run(out_dir: str) -> Run:
    calls = pd.DataFrame(_read_all(out_dir, "calls.jsonl"))
    plans = pd.DataFrame([p for p in _read_all(out_dir, "plans.jsonl") if not p.get("invalid")])
    splits = json.load(open(os.path.join(out_dir, "splits.json"))) if os.path.exists(os.path.join(out_dir, "splits.json")) else None
    ex_path = os.path.join(out_dir, "executor.json")
    if not os.path.exists(ex_path):
        cands = glob.glob(os.path.join(out_dir, "workers", "*", "executor.json"))
        ex_path = cands[0] if cands else None
    executor = json.load(open(ex_path)) if ex_path else None
    return Run(calls, plans, _read_all(out_dir, "rollouts.jsonl"), _read_all(out_dir, "features.jsonl"), splits, executor, out_dir)


# ---------------------------------------------------------------------- tables
def call_type_of(row) -> str:
    if row["plan"] == "direct":
        return "direct_target"
    if str(row["plan"]).startswith("swapval"):
        return "swapval"
    return "relocation" if row["call_index"] == 0 else "post_prep_target"


def build_call_table(run: Run) -> pd.DataFrame:
    """One row per attempted M call with its ex-ante features (phi_cheap of its own pre-state, phi_full with its own R)."""
    fidx = run.feature_index()
    rows = []
    for _, c in run.calls.iterrows():
        ct = call_type_of(c)
        if ct == "swapval":
            continue
        kind = {"direct_target": "initial_direct", "relocation": "initial_prep", "post_prep_target": "actual_target"}[ct]
        f = fidx.get((c["layout_id"], c["k"], kind, c["plan"]))
        if f is None:
            continue
        cheap = f["phi_cheap"]
        full = phi_full(cheap, c["rollout"])
        rows.append({"call_id": c["call_id"], "layout_id": c["layout_id"], "parent_id": c["parent_id"], "k": c["k"], "plan": c["plan"],
                     "call_type": ct, "obj": c["obj"], "dest": c["dest"], "role_set": c.get("role_set", "standard"), "band": c.get("band"),
                     "success": int(bool(c["success"])), "cost": float(c["sim_seconds"]), "failure_stage": c["failure_stage"],
                     "R_all_ok": bool(c["rollout"].get("all_ok")), **{f"cheap__{k}": v for k, v in cheap.items()}, **{f"full__{k}": v for k, v in full.items()}})
    return pd.DataFrame(rows)


FORBIDDEN_FEATURE_NAMES = set(OUTCOME_COLUMNS) | {"cost", "control_steps", "plan_wall", "path_length_rad", "toppled", "off_table"}


def _guard(cols):
    """Refuse any model input whose base name is an executed-outcome quantity."""
    bad = [c for c in cols if c in FORBIDDEN_FEATURE_NAMES or c.split("__", 1)[-1] in FORBIDDEN_FEATURE_NAMES]
    if bad:
        raise ValueError(f"outcome columns offered as model inputs: {bad}")
    return cols


def feat_cols(df: pd.DataFrame, feature_set: str):
    pref = "cheap__" if feature_set == "cheap" else "full__"
    return _guard([c for c in df.columns if c.startswith(pref)])


def plan_scores_table(run: Run) -> pd.DataFrame:
    """One row per (layout, k, plan) with the ex-ante feature blocks needed by every method plus the realised outcome."""
    fidx = run.feature_index()
    ridx = run.rollout_index()
    rows = []
    for _, p in run.plans.iterrows():
        key = (p["layout_id"], p["k"])
        R = ridx.get(key, {})
        f_dir = fidx.get((*key, "initial_direct", "direct"))
        if f_dir is None:
            continue
        row = {"layout_id": p["layout_id"], "parent_id": p["parent_id"], "k": p["k"], "plan": p["plan"], "role_set": p.get("role_set", "standard"),
               "band": p.get("band"), "clearance": p.get("clearance"), "success": int(bool(p["success"])), "cost": float(p["sim_seconds"]),
               "prep_success": p.get("prep_success"), "target_success": p.get("target_success"), "failure_stage": p.get("failure_stage")}
        row.update({f"dir__{k}": v for k, v in f_dir["phi_cheap"].items()})
        Rd = R.get("direct", {}).get("initial", {})
        row["R_direct_ok"] = bool(Rd.get("all_ok", False)); row["R_direct_wall"] = float(Rd.get("wall", 0.0))
        if p["plan"] == "direct":
            row.update({f"prep__{k}": 0.0 for k in FEATURE_KEYS}); row.update({f"nom__{k}": 0.0 for k in FEATURE_KEYS})
            row["R_prep_ok"] = True; row["R_nom_ok"] = True; row["R_prep_wall"] = 0.0
        else:
            fp = fidx.get((*key, "initial_prep", p["plan"])); fn = fidx.get((*key, "nominal_target", p["plan"]))
            if fp is None or fn is None:
                continue
            row.update({f"prep__{k}": v for k, v in fp["phi_cheap"].items()}); row.update({f"nom__{k}": v for k, v in fn["phi_cheap"].items()})
            Rp = R.get(p["plan"], {}).get("prep", {}); Rn = R.get(p["plan"], {}).get("nominal_target", {})
            row["R_prep_ok"] = bool(Rp.get("all_ok", False)); row["R_nom_ok"] = bool(Rn.get("all_ok", False))
            row["R_prep_wall"] = float(Rp.get("wall", 0.0)) + float(Rn.get("wall", 0.0))
            row.update({f"prepfull__{k}": v for k, v in fp["phi_full"].items()}); row.update({f"nomfull__{k}": v for k, v in fn["phi_full"].items()})
        row.update({f"dirfull__{k}": v for k, v in f_dir["phi_full"].items()})
        for i, name in enumerate(PLAN_NAMES):
            row[f"ind__{name}"] = 1.0 if p["plan"] == name else 0.0
        rows.append(row)
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------- models
class TreeClassifier:
    def __init__(self, model, calibrator, cols):
        self.model, self.calibrator, self.cols = model, calibrator, cols

    def predict_p(self, X: pd.DataFrame) -> np.ndarray:
        if X.empty:
            return np.zeros(0)
        p = self.model.predict_proba(X[self.cols].values)[:, 1]
        if self.calibrator is not None:
            p = np.clip(self.calibrator.predict(p), 0.0, 1.0)
        return p


class TreeRegressor:
    def __init__(self, model, cols, fallback):
        self.model, self.cols, self.fallback = model, cols, fallback

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        if X.empty:
            return np.zeros(0)
        if self.model is None:
            return np.full(len(X), self.fallback)
        return np.maximum(self.model.predict(X[self.cols].values), 0.0)


def fit_tree_classifier(X: pd.DataFrame, y, groups, X_val=None, y_val=None, seed: int = 0) -> TreeClassifier:
    """Small gradient-boosted trees; the number of stages is chosen on validation groups when given; isotonic calibration
    on validation predictions when there are at least 40 validation rows; constant model when the labels are constant."""
    cols = list(X.columns)
    y = np.asarray(y).astype(int)
    if len(np.unique(y)) < 2:
        return TreeClassifier(_Constant(float(y.mean()) if len(y) else 0.5), None, cols)
    gb = GradientBoostingClassifier(max_depth=3, n_estimators=200, learning_rate=0.05, subsample=0.8, min_samples_leaf=5, random_state=seed)
    gb.fit(X.values, y)
    cal = None
    if X_val is not None and len(X_val) >= 20 and len(np.unique(y_val)) == 2:
        yv = np.asarray(y_val).astype(int)
        best_n, best_loss = 200, np.inf
        for n, pv in enumerate(gb.staged_predict_proba(X_val.values), start=1):
            pv = np.clip(pv[:, 1], 1e-6, 1 - 1e-6)
            loss = -np.mean(yv * np.log(pv) + (1 - yv) * np.log(1 - pv))
            if loss < best_loss - 1e-9:
                best_loss, best_n = loss, n
        gb.set_params(n_estimators=max(best_n, 20))
        gb.fit(X.values, y)
        if len(X_val) >= 40:
            cal = IsotonicRegression(out_of_bounds="clip", y_min=0.0, y_max=1.0)
            cal.fit(gb.predict_proba(X_val.values)[:, 1], yv)
    return TreeClassifier(gb, cal, cols)


class _Constant:
    def __init__(self, p):
        self.p = p

    def predict_proba(self, X):
        n = len(X)
        return np.column_stack([np.full(n, 1 - self.p), np.full(n, self.p)])


def fit_tree_regressor(X: pd.DataFrame, y, seed: int = 0) -> TreeRegressor:
    cols = list(X.columns)
    y = np.asarray(y, float)
    if len(y) < 10:
        return TreeRegressor(None, cols, float(y.mean()) if len(y) else 10.0)
    gb = GradientBoostingRegressor(max_depth=3, n_estimators=150, learning_rate=0.05, subsample=0.8, min_samples_leaf=5, random_state=seed)
    gb.fit(X.values, y)
    return TreeRegressor(gb, cols, float(y.mean()))


@dataclass
class CModel:
    clf: TreeClassifier
    reg: TreeRegressor
    feature_set: str
    train_X: np.ndarray
    scaler_mu: np.ndarray
    scaler_sd: np.ndarray

    def p(self, X):
        return self.clf.predict_p(X)

    def cost(self, X):
        return self.reg.predict(X)

    def nn_distance(self, X: pd.DataFrame) -> np.ndarray:
        Z = (X[self.clf.cols].values - self.scaler_mu) / self.scaler_sd
        d = np.sqrt(((Z[:, None, :] - self.train_X[None, :, :]) ** 2).sum(-1))
        return d.min(1)


def fit_C(calls: pd.DataFrame, train_parents, val_parents, feature_set: str, seed: int = 0) -> CModel:
    cols = feat_cols(calls, feature_set)
    tr = calls[calls["parent_id"].isin(train_parents)]
    va = calls[calls["parent_id"].isin(val_parents)]
    clf = fit_tree_classifier(tr[cols], tr["success"], tr["parent_id"], va[cols] if len(va) else None, va["success"] if len(va) else None, seed)
    reg = fit_tree_regressor(tr[cols], tr["cost"], seed)
    mu = tr[cols].values.mean(0); sd = tr[cols].values.std(0) + 1e-9
    return CModel(clf, reg, feature_set, (tr[cols].values - mu) / sd, mu, sd)


@dataclass
class QModel:
    clf: TreeClassifier
    reg: TreeRegressor
    cols: list

    def p(self, X):
        return self.clf.predict_p(X)

    def cost(self, X):
        return self.reg.predict(X)


def q_cols(table: pd.DataFrame, with_indicator: bool = True, feature_set: str = "cheap"):
    if feature_set == "cheap":
        cols = [c for c in table.columns if c.startswith(("dir__", "prep__", "nom__"))]
    else:
        cols = [c for c in table.columns if c.startswith(("dirfull__", "prepfull__", "nomfull__"))]
    if with_indicator:
        cols += [c for c in table.columns if c.startswith("ind__")]
    return _guard(cols)


def fit_Q(table: pd.DataFrame, train_parents, val_parents, with_indicator: bool = True, feature_set: str = "cheap", seed: int = 0) -> QModel:
    t = table.copy()
    for c in q_cols(t, True, feature_set):
        t[c] = t[c].fillna(0.0)
    cols = q_cols(t, with_indicator, feature_set)
    tr = t[t["parent_id"].isin(train_parents)]
    va = t[t["parent_id"].isin(val_parents)]
    clf = fit_tree_classifier(tr[cols], tr["success"], tr["parent_id"], va[cols] if len(va) else None, va["success"] if len(va) else None, seed)
    reg = fit_tree_regressor(tr[cols], tr["cost"], seed)
    return QModel(clf, reg, cols)


# ---------------------------------------------------------------------- decisions
def decide(scores: dict, lam: float) -> str:
    """scores: plan -> (p_success, expected_cost). Maximise p - lam * cost; ties resolve to direct (first in PLAN_NAMES)."""
    best, best_u = None, -np.inf
    for name in PLAN_NAMES:
        if name not in scores:
            continue
        p, c = scores[name]
        u = p - lam * c
        if u > best_u + 1e-12:
            best, best_u = name, u
    return best


def evaluate_choices(plans: pd.DataFrame, choices: dict) -> dict:
    """Realised outcome of the chosen plans (executed branches are evaluator-only evidence)."""
    idx = plans.set_index(["layout_id", "k", "plan"])
    succ, cost, n_prep, unnecessary, n = [], [], 0, 0, 0
    for (lid, k), plan in choices.items():
        if (lid, k, plan) not in idx.index:
            continue
        row = idx.loc[(lid, k, plan)]
        succ.append(float(bool(row["success"]))); cost.append(float(row["sim_seconds"])); n += 1
        if plan != "direct":
            n_prep += 1
            if (lid, k, "direct") in idx.index and bool(idx.loc[(lid, k, "direct")]["success"]):
                unnecessary += 1
    return {"n": n, "success": float(np.mean(succ)) if succ else None, "sim_seconds": float(np.mean(cost)) if cost else None,
            "n_prep": n_prep, "unnecessary_prep": unnecessary}


def optimistic_reactive_from_pairs(plans: pd.DataFrame) -> pd.DataFrame:
    """Try direct; if it fails, add its cost and take the best executed prepared branch (optimistic on both counts)."""
    out = []
    for (lid, k), g in plans.groupby(["layout_id", "k"]):
        d = g[g["plan"] == "direct"]
        if d.empty:
            continue
        d = d.iloc[0]
        if bool(d["success"]):
            out.append({"layout_id": lid, "k": k, "success": True, "sim_seconds": float(d["sim_seconds"]), "chosen": "direct"})
            continue
        preps = g[g["plan"] != "direct"]
        ok = preps[preps["success"].astype(bool)]
        if len(ok):
            best = ok.sort_values("sim_seconds").iloc[0]
            out.append({"layout_id": lid, "k": k, "success": True, "sim_seconds": float(d["sim_seconds"] + best["sim_seconds"]), "chosen": best["plan"]})
        elif len(preps):
            best = preps.sort_values("sim_seconds").iloc[0]
            out.append({"layout_id": lid, "k": k, "success": False, "sim_seconds": float(d["sim_seconds"] + best["sim_seconds"]), "chosen": best["plan"]})
        else:
            out.append({"layout_id": lid, "k": k, "success": False, "sim_seconds": float(d["sim_seconds"]), "chosen": "direct"})
    return pd.DataFrame(out)


# ---------------------------------------------------------------------- cheap geometric rule
def cheap_rule_scores(best_clr: float, thr: dict) -> float:
    if best_clr < 0.0:
        return thr["blocked"]
    if best_clr < 0.02:
        return thr["tight"]
    if best_clr < 0.06:
        return thr["near"]
    return thr["free"]


def tune_cheap_rule(table: pd.DataFrame, val_parents, lam_ref: float = 0.01) -> dict:
    """Band success probabilities = observed success rate of calls per band on validation groups (a lookup rule), plus a
    linear cost proxy in destination distance fit on validation calls."""
    va = table[table["parent_id"].isin(val_parents)]
    thr = {}
    for b, lo, hi in (("blocked", -np.inf, 0.0), ("tight", 0.0, 0.02), ("near", 0.02, 0.06), ("free", 0.06, np.inf)):
        sel = va[(va["cheap__best_clr"] >= lo) & (va["cheap__best_clr"] < hi)]
        thr[b] = float(sel["success"].mean()) if len(sel) else {"blocked": 0.2, "tight": 0.6, "near": 0.9, "free": 0.95}[b]
    if len(va) >= 5:
        A = np.column_stack([np.ones(len(va)), va["cheap__dest_dist"].values])
        coef, *_ = np.linalg.lstsq(A, va["cost"].values, rcond=None)
    else:
        coef = np.array([10.0, 5.0])
    return {"band_p": thr, "cost_coef": coef.tolist()}


def cheap_rule_cost(dest_dist: float, coef) -> float:
    return float(max(coef[0] + coef[1] * dest_dist, 1.0))


# ---------------------------------------------------------------------- metrics
def brier(p, y) -> float:
    p, y = np.asarray(p, float), np.asarray(y, float)
    return float(np.mean((p - y) ** 2)) if len(p) else float("nan")


def rank_corr(a, b) -> float:
    a, b = np.asarray(a, float), np.asarray(b, float)
    if len(a) < 3 or np.std(a) == 0 or np.std(b) == 0:
        return float("nan")
    ra, rb = pd.Series(a).rank().values, pd.Series(b).rank().values
    return float(np.corrcoef(ra, rb)[0, 1])


def pearson(a, b) -> float:
    a, b = np.asarray(a, float), np.asarray(b, float)
    if len(a) < 3 or np.std(a) == 0 or np.std(b) == 0:
        return float("nan")
    return float(np.corrcoef(a, b)[0, 1])


def percep_of(fidx: dict, layout_id, k, plan, call_index) -> dict:
    """The agent-visible perception self-signals of the estimate a call was planned on (same row choice as build_call_table)."""
    kind = "initial_direct" if plan == "direct" else ("initial_prep" if call_index == 0 else "actual_target")
    f = fidx.get((layout_id, k, kind, plan))
    return dict((f or {}).get("phi_percep") or {})


def quantile_edges(values, qs=(1 / 3, 2 / 3)) -> list:
    v = np.asarray(list(values), float)
    if len(v) == 0:
        return []
    edges = sorted({float(np.quantile(v, q)) for q in qs})
    return [e for e in edges if v.min() < e < v.max()]
