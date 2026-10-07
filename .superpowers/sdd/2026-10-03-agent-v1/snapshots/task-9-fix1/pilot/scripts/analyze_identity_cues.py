"""Offline checks 1 and 2 of the identity-doubt diagnosis (2026-10-02, exploratory; docs/capability-identity-cues.md).
1. Can agent-visible cues of the home estimate (agreement structure, candidate shapes, a language prior over the task vocabulary, Molmo's
   'none') separate the kinds of identity error (own / look-alike / semantic / nowhere) without training, and does a small trained model do better?
2. What are the 'nowhere' landings (merge artefact of two disagreeing cameras vs a mask spanning two objects), and which cues predict them?
Reads outputs/pilot/observe_<scene>/observe.jsonl (sub-project D stage 1); writes outputs/pilot/identity_cues_report.{json,md} and, on first
use, the language prior outputs/pilot/identity_cues_prior.json (Molmo text-only, per scene vocabulary; recorded verbatim). Truth enters labels only.
Usage: pilot/run.sh python scripts/analyze_identity_cues.py [--molmo-url URL]"""
from __future__ import annotations
import argparse, json, os, sys, time
from itertools import combinations
import numpy as np, pandas as pd, requests
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot.observe import AGREE_M  # noqa: E402
from cap_pilot.observe_stats import kind_of  # noqa: E402
from cap_pilot.perception_stats import cluster_bootstrap_mean  # noqa: E402
from cap_pilot.grounding import MOLMO_URL, MOLMO_MODEL  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "outputs", "pilot")
SCENES = ("scene1", "scene2")
HOME_CAMS = ("agentview", "robot0_eye_in_hand")
KIND3 = {"own": "own", "lookalike": "appearance", "nowhere": "appearance", "semantic": "semantic"}
SHAPE_TOL = 0.03          # candidates whose sorted box extents differ by more than this in any dimension have 'different shapes' (AGREE_M, the spec's one length scale)
PRIOR_QUESTION = ("Here is a list of grocery product names: {names}. List every pair of names that denote similar kinds of product (same food category or use), "
                  "so that a shopper or a vision model might confuse one for the other. Answer as lines of the form: name1 | name2 | one-phrase reason. Then list no other text.")
FEATURES = ("X3", "W", "D", "view_distance", "n_cands", "d_shape", "name_prior", "molmo_none_n", "flag_n", "idx_n", "h_est", "d_est", "merge_union", "ext_ratio")
DOUBT_DEFS = {"primary": lambda f: f["doubt"], "X3orD": lambda f: f["X3"] or f["D"]}     # the stage-1 trigger, and the trigger without the within-view signal W
SPAN_THRESHOLDS = (0.15, 0.20, 0.25)   # m: a single-view box longer than this along its longest side is taken as not one object (exploratory)


def load_rows(scene: str) -> list:
    with open(os.path.join(OUT, f"observe_{scene}", "observe.jsonl")) as f:
        return [r for r in (json.loads(l) for l in f if l.strip()) if not r.get("invalid")]


# ----------------------------------------------------------------------------- language prior (Molmo, text only)
def ask_text(url: str, text: str, max_tokens: int = 300) -> str:
    payload = {"model": MOLMO_MODEL, "messages": [{"role": "user", "content": [{"type": "text", "text": text}]}], "max_tokens": max_tokens, "temperature": 0.0}
    r = requests.post(url.rstrip("/") + "/chat/completions", json=payload, timeout=(5.0, 120.0)); r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"]


def parse_pairs(text: str, vocab: list) -> list:
    def match(s):
        s = s.strip().lower().rstrip(".")
        hits = [v for v in vocab if s == v or s in v or v in s]
        return min(hits, key=len) if hits else None
    pairs = set()
    for line in text.splitlines():
        parts = [p.strip() for p in line.split("|")]
        if len(parts) >= 2:
            a, b = match(parts[0]), match(parts[1])
            if a and b and a != b:
                pairs.add(tuple(sorted((a, b))))
    return sorted(pairs)


def language_prior(url: str, vocab_by_scene: dict) -> dict:
    """One text-only Molmo answer per scene vocabulary, cached in outputs/pilot/identity_cues_prior.json so the analysis is reproducible."""
    path = os.path.join(OUT, "identity_cues_prior.json")
    prior = json.load(open(path)) if os.path.exists(path) else {}
    for scene, vocab in vocab_by_scene.items():
        if scene in prior and prior[scene]["vocab"] == vocab:
            continue
        raw = ask_text(url, PRIOR_QUESTION.format(names=", ".join(vocab)))
        prior[scene] = {"vocab": vocab, "raw": raw, "pairs": parse_pairs(raw, vocab), "asked": time.strftime("%Y-%m-%d %H:%M:%S"), "model": MOLMO_MODEL}
    json.dump(prior, open(path, "w"), indent=1)
    return prior


# ----------------------------------------------------------------------------- features (agent-visible) and labels (truth)
def cands_ext(home: dict) -> list:
    """observe_measure.candidates with the box extents kept (sorted, largest first): both cameras' chosen and text-top centres, deduplicated within AGREE_M."""
    out = []
    for cam in HOME_CAMS:
        rec = home.get(cam)
        if rec is None:
            continue
        for key in ("chosen_estimate", "text_top_estimate"):
            e = rec.get(key)
            if e is None:
                continue
            c = np.asarray(e["center"], float)[:2]
            if all(np.linalg.norm(c - np.asarray(o["center"], float)[:2]) >= AGREE_M for o in out):
                out.append({"center": [float(c[0]), float(c[1])], "extent": (None if e["extent"] is None else sorted((float(v) for v in e["extent"]), reverse=True)),
                            "landing": e["landing"], "source": f"{cam}:{key}"})
    return out


def _log_ratio(a, b):
    return None if a is None or b is None or a <= 0 or b <= 0 else float(np.log(a / b))


def row_features(r: dict, prior_pairs: set) -> dict:
    home, t, h = r["home"], r["trigger"], r["conditions"]["H"]
    kind = kind_of(r["prompt"], r["obj"], h["landing"])
    cands = cands_ext(home)
    exts = [np.asarray(c["extent"], float) for c in cands if c["extent"] is not None]
    d_shape = max((float(np.max(np.abs(a - b))) for a, b in combinations(exts, 2)), default=0.0)
    me = [max(home[c]["chosen_estimate"]["extent"]) if home.get(c) and home[c].get("chosen_estimate") and home[c]["chosen_estimate"]["extent"] else None for c in HOME_CAMS]
    sh = h.get("shape") or {}
    ob = r.get("observe"); ad = None if ob is None else ob.get("adoption")
    return {"scene": r["scene"], "parent_id": r["parent_id"], "layout_id": r["layout_id"], "k": r["k"], "obj": r["obj"], "prompt": r["prompt"], "kind": kind,
            "kind3": KIND3.get(kind, kind), "failed": kind == "failed",
            "X3": bool(t["X3"]), "W": bool(t["W"]), "D": bool(t["D"]), "doubt": bool(t["primary"]), "view_distance": (np.nan if t["view_distance"] is None else float(t["view_distance"])),
            "n_cands": len(cands), "d_shape": d_shape, "shape_differs": d_shape > SHAPE_TOL, "own_in_cands": any(c["landing"] == r["obj"] for c in cands),
            "name_prior": any(r["prompt"] in p for p in prior_pairs),
            "molmo_none_n": sum(home[c]["molmo"]["kind"] == "none" for c in HOME_CAMS if c in home),
            "flag_n": sum(home[c]["chosen"]["flag"] is not None for c in HOME_CAMS if c in home),
            "idx_n": sum((home[c]["chosen"]["instance_index"] or 0) > 0 for c in HOME_CAMS if c in home),
            "h_est": float(sh["H"]) if sh else np.nan, "d_est": float(sh["D"]) if sh else np.nan, "merge_union": h.get("merge_mode") == "union",
            "ext_ratio": (abs(_log_ratio(me[0], me[1])) if None not in me and _log_ratio(me[0], me[1]) is not None else np.nan),
            "observed": ob is not None and ob.get("reason") in ("triggered", "control"), "reason": (None if ob is None else ob.get("reason")),
            "resolved": (None if ad is None else bool(ad["resolved"])), "adopted_own": (None if ad is None or not ad["resolved"] else ad["landing"] == r["obj"])}


def cam_features(r: dict) -> list:
    """One record per home camera: the single-view estimate's landing (truth) and the mask cues the agent sees in that camera alone."""
    out = []
    for c in HOME_CAMS:
        rec = r["home"].get(c)
        e = None if rec is None else rec.get("chosen_estimate")
        if e is None:
            continue
        pm = rec.get("point_mask") or {}
        out.append({"scene": r["scene"], "parent_id": r["parent_id"], "cam": c, "obj": r["obj"], "kind": kind_of(r["prompt"], r["obj"], e["landing"]), "nowhere": e["landing"] == "<nowhere>",
                    "px": rec["chosen"]["px"], "px_ratio": _log_ratio(rec["chosen"]["px"], pm.get("px")), "max_extent": (max(e["extent"]) if e["extent"] else np.nan),
                    "mid_extent": (sorted(e["extent"])[1] if e["extent"] else np.nan), "n_points": e["n_points"], "molmo_none": rec["molmo"]["kind"] == "none",
                    "flag": rec["chosen"]["flag"], "instance_index": rec["chosen"]["instance_index"]})
    return out


# ----------------------------------------------------------------------------- check 1: rule and models
def rule(f: dict, variant: str) -> str:
    """variant = '<A|B|C>/<doubt definition>'. own when no doubt signal fired (primary: W or X3 or D; X3orD: X3 or D); else semantic when the language
    prior names the prompt and (A) the candidates' shapes differ, (B) regardless of shape, (C) the shapes differ or there is a single candidate; else appearance."""
    variant, doubt_def = variant.split("/")
    if not DOUBT_DEFS[doubt_def](f):
        return "own"
    if variant == "A":
        sem = f["name_prior"] and f["shape_differs"]
    elif variant == "B":
        sem = f["name_prior"]
    else:
        sem = f["name_prior"] and (f["shape_differs"] or f["n_cands"] <= 1)
    return "semantic" if sem else "appearance"


VARIANTS = tuple(f"{v}/{d}" for d in DOUBT_DEFS for v in ("A", "B", "C"))


def _ci(values, groups, n_boot=500, seed=0):
    v = np.asarray(values, float)
    if len(v) == 0:
        return {"point": None, "ci": [None, None], "n": 0}
    m, lo, hi = cluster_bootstrap_mean(v, np.asarray(groups), n_boot, seed)
    return {"point": float(m), "ci": [float(lo), float(hi)], "n": int(len(v))}


def confusion(y_true, y_pred, labels) -> dict:
    yt, yp = np.asarray(y_true), np.asarray(y_pred)
    mat = {a: {b: int(np.sum((yt == a) & (yp == b))) for b in labels} for a in labels}
    per = {}
    for l in labels:
        tp = mat[l][l]; n_true = int(np.sum(yt == l)); n_pred = int(np.sum(yp == l))
        per[l] = {"n": n_true, "recall": (tp / n_true if n_true else None), "precision": (tp / n_pred if n_pred else None)}
    recalls = [per[l]["recall"] for l in labels if per[l]["recall"] is not None]
    return {"matrix": mat, "per_class": per, "balanced_accuracy": float(np.mean(recalls)) if recalls else None}


def cue_rates(df: pd.DataFrame) -> dict:
    cues = ("doubt", "X3", "W", "D", "shape_differs", "name_prior", "own_in_cands", "merge_union")
    out = {}
    for kind, g in df.groupby("kind"):
        out[kind] = {"n": int(len(g)), **{c: float(g[c].mean()) for c in cues}, "n_cands_mean": float(g["n_cands"].mean()),
                     "n_cands_ge2": float((g["n_cands"] >= 2).mean()), "molmo_none_any": float((g["molmo_none_n"] > 0).mean()),
                     "d_shape_median": float(g["d_shape"].median()), "view_distance_median": (None if g["view_distance"].notna().sum() == 0 else float(g["view_distance"].median()))}
    return out


def rules_table(df: pd.DataFrame) -> dict:
    out = {}
    for v in VARIANTS:
        pred = [rule(f, v) for f in df.to_dict("records")]
        out[v] = confusion(df["kind3"], pred, ("own", "appearance", "semantic"))
    return out


def operational(df: pd.DataFrame, variant: str) -> dict:
    """Among the observed triggered doubts: the adoption's precision (truth) by what the rule says the doubt is: the payoff of the split."""
    d = df[(df["observed"]) & (df["reason"] == "triggered") & (df["resolved"] == True)].copy()  # noqa: E712
    d["pred"] = [rule(f, variant) for f in d.to_dict("records")]
    out = {}
    for pred, g in d.groupby("pred"):
        out[pred] = {"adoption_precision": _ci(g["adopted_own"].astype(float), g["parent_id"]), "kinds": {k: int(v) for k, v in g["kind"].value_counts().items()}}
    return out


def models(df: pd.DataFrame, target: str, labels: tuple) -> dict:
    """A depth-3 decision tree and a logistic regression on the agent-visible features: grouped 5-fold CV by parent layout within a scene, and
    cross-scene transfer (fit on one scene, test on the other). Missing values: -1 for the tree, the column median for the regression."""
    from sklearn.tree import DecisionTreeClassifier, export_text
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.impute import SimpleImputer
    from sklearn.model_selection import GroupKFold
    X_all = df[list(FEATURES)].astype(float)
    y_all = df[target].to_numpy()

    def make(name):
        if name == "tree":
            return DecisionTreeClassifier(max_depth=3, min_samples_leaf=10, class_weight="balanced", random_state=0)
        return make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), LogisticRegression(class_weight="balanced", max_iter=5000, C=1.0))

    def prep(name, X):
        return X.fillna(-1.0).to_numpy() if name == "tree" else X.to_numpy()

    out = {}
    for name in ("tree", "logistic"):
        res = {}
        for scene in SCENES:
            m = (df["scene"] == scene).to_numpy()
            X, y, g = prep(name, X_all[m]), y_all[m], df["parent_id"].to_numpy()[m]
            pred = np.empty(len(y), dtype=object)
            for tr, te in GroupKFold(n_splits=5).split(X, y, g):
                clf = make(name).fit(X[tr], y[tr]); pred[te] = clf.predict(X[te])
            res[f"{scene}_cv"] = confusion(y, pred, labels)
        for a, b in ((SCENES[0], SCENES[1]), (SCENES[1], SCENES[0])):
            ma, mb = (df["scene"] == a).to_numpy(), (df["scene"] == b).to_numpy()
            clf = make(name).fit(prep(name, X_all[ma]), y_all[ma])
            res[f"fit_{a}_test_{b}"] = confusion(y_all[mb], clf.predict(prep(name, X_all[mb])), labels)
        if name == "tree":
            clf = make(name).fit(prep(name, X_all), y_all)
            res["tree_text_all_rows"] = export_text(clf, feature_names=list(FEATURES), max_depth=3, decimals=3)
            res["feature_importance"] = {f: float(v) for f, v in zip(FEATURES, clf.feature_importances_) if v > 0}
        out[name] = res
    return out


# ----------------------------------------------------------------------------- check 2: the nowhere landings
def nowhere_decomposition(df: pd.DataFrame, rows: list) -> dict:
    out = {}
    by_key = {(r["layout_id"], r["k"], r["obj"]): r for r in rows}
    cats = []
    for f in df[df["kind"] == "nowhere"].to_dict("records"):
        r = by_key[(f["layout_id"], f["k"], f["obj"])]
        lands = [((r["home"][c].get("chosen_estimate") or {}).get("landing")) for c in HOME_CAMS]
        if any(l is None for l in lands):
            cat = "one_view_missing"
        elif all(l == "<nowhere>" for l in lands):
            cat = "both_views_nowhere"
        elif any(l == "<nowhere>" for l in lands):
            cat = "one_view_nowhere"
        elif lands[0] != lands[1]:
            cat = "views_on_different_bodies"
        else:
            cat = "views_on_same_body"
        cats.append({**f, "cat": cat})
    d = pd.DataFrame(cats)
    if len(d):
        for cat, g in d.groupby("cat"):
            out[cat] = {"n": int(len(g)), "X3_rate": float(g["X3"].mean()), "doubt_rate": float(g["doubt"].mean()), "own_in_cands": float(g["own_in_cands"].mean()),
                        "merge_union": float(g["merge_union"].mean()), "n_cands_mean": float(g["n_cands"].mean())}
    return out


def spanning_cues(cams: pd.DataFrame) -> dict:
    """Single-view landings nowhere (a mask that is not one object's) against the cues of that camera alone: AUC of each cue."""
    from sklearn.metrics import roc_auc_score
    out = {"n_records": int(len(cams)), "n_nowhere": int(cams["nowhere"].sum()), "auc": {}, "medians": {}}
    y = cams["nowhere"].astype(int).to_numpy()
    for cue in ("px_ratio", "max_extent", "mid_extent", "n_points", "px"):
        v = cams[cue].astype(float)
        m = v.notna().to_numpy()
        if m.sum() > 10 and 0 < y[m].sum() < m.sum():
            out["auc"][cue] = {"auc": float(roc_auc_score(y[m], v[m])), "n": int(m.sum()), "n_nowhere": int(y[m].sum())}
        out["medians"][cue] = {"nowhere": (None if cams.loc[cams["nowhere"], cue].notna().sum() == 0 else float(cams.loc[cams["nowhere"], cue].median())),
                               "rest": (None if cams.loc[~cams["nowhere"], cue].notna().sum() == 0 else float(cams.loc[~cams["nowhere"], cue].median()))}
    me = cams["max_extent"].astype(float).to_numpy()
    out["threshold_rule"] = {str(t): {"precision": (float(y[me > t].mean()) if (me > t).sum() else None), "recall": float((me[y == 1] > t).mean()), "n_flagged": int((me > t).sum())} for t in SPAN_THRESHOLDS}
    out["molmo_none_rate"] = {"nowhere": float(cams.loc[cams["nowhere"], "molmo_none"].mean()), "rest": float(cams.loc[~cams["nowhere"], "molmo_none"].mean())}
    out["flag_rate"] = {"nowhere": float(cams.loc[cams["nowhere"], "flag"].notna().mean()), "rest": float(cams.loc[~cams["nowhere"], "flag"].notna().mean())}
    return out


# ----------------------------------------------------------------------------- report
def fmt(x, nd=3):
    return "–" if x is None or (isinstance(x, float) and not np.isfinite(x)) else f"{x:.{nd}f}"


def fmt_ci(c):
    return "–" if c is None or c.get("point") is None else f"{c['point']:.3f} [{c['ci'][0]:.3f}, {c['ci'][1]:.3f}] (n={c['n']})"


def render_markdown(rep: dict) -> str:
    L = ["# Identity cues: checks 1 and 2 (exploratory, 2026-10-02)", "",
         f"Rows: {', '.join(f'{s} {rep['n_rows'][s]}' for s in SCENES)} (sub-project D stage 1 home estimates; 'failed' rows excluded from the classifiers: "
         f"{', '.join(f'{s} {rep['n_failed'][s]}' for s in SCENES)}). Labels are truth landings of the merged H estimate (evaluation only); every cue is agent-visible.", ""]
    L += ["## Language prior (Molmo text-only, per scene vocabulary, verbatim)", ""]
    for s in SCENES:
        p = rep["prior"][s]
        L += [f"**{s}** vocabulary: {', '.join(p['vocab'])}. Pairs parsed: {'; '.join(' ~ '.join(q) for q in p['pairs']) or 'none'}.", "", "```", p["raw"].strip(), "```", ""]
    L += ["## Check 1a: cue rates by kind of home estimate", ""]
    for s in SCENES:
        L += [f"### {s}", "", "| kind | n | doubt | X3 | W | D | n_cands ≥ 2 | shapes differ | name prior | Molmo none (any cam) | own in candidates | union merge | median d_shape (m) |", "|---|" + "---|" * 12]
        for k, v in rep["cue_rates"][s].items():
            L.append(f"| {k} | {v['n']} | {fmt(v['doubt'])} | {fmt(v['X3'])} | {fmt(v['W'])} | {fmt(v['D'])} | {fmt(v['n_cands_ge2'])} | {fmt(v['shape_differs'])} | {fmt(v['name_prior'])} | "
                     f"{fmt(v['molmo_none_any'])} | {fmt(v['own_in_cands'])} | {fmt(v['merge_union'])} | {fmt(v['d_shape_median'])} |")
        L.append("")
    L += ["## Check 1b: the no-training rule (own / appearance / semantic)", "",
          "own = no doubt signal (primary: W, X3, D all quiet; X3orD: X3 and D quiet, W ignored). semantic = the language prior names the prompt and (A) the candidates' shapes differ by more than 3 cm, "
          "(B) regardless of shape, (C) shapes differ or a single candidate. appearance = every other doubt. Truth classes: own; appearance = look-alike or nowhere; semantic.", ""]
    for s in SCENES:
        L += [f"### {s}", "", "| variant | balanced acc. | own P/R | appearance P/R | semantic P/R | predicted→true matrix |", "|---|---|---|---|---|---|"]
        for v, c in rep["rules"][s].items():
            pc = c["per_class"]
            L.append(f"| {v} | {fmt(c['balanced_accuracy'])} | {fmt(pc['own']['precision'])}/{fmt(pc['own']['recall'])} | {fmt(pc['appearance']['precision'])}/{fmt(pc['appearance']['recall'])} | "
                     f"{fmt(pc['semantic']['precision'])}/{fmt(pc['semantic']['recall'])} | {json.dumps(c['matrix'])} |")
        L.append("")
    L += ["## Check 1c: does the split predict where viewing fails? (observed triggered doubts, adoption precision by predicted class)", ""]
    for s in SCENES:
        L += [f"### {s}", "", "| variant | predicted | adoption precision (cluster CI) | true kinds |", "|---|---|---|---|"]
        for v, d in rep["operational"][s].items():
            for pred, g in d.items():
                L.append(f"| {v} | {pred} | {fmt_ci(g['adoption_precision'])} | {json.dumps(g['kinds'])} |")
        L.append("")
    L += ["## Check 1d: small trained models (depth-3 tree, logistic regression; grouped CV by parent layout; cross-scene transfer)", ""]
    for tgt, res in rep["models"].items():
        L += [f"### target: {tgt}", ""]
        for name, r in res.items():
            L += [f"**{name}**", "", "| split | balanced acc. | per-class recall | per-class precision |", "|---|---|---|---|"]
            for split, c in r.items():
                if isinstance(c, dict) and "per_class" in c:
                    L.append(f"| {split} | {fmt(c['balanced_accuracy'])} | " + ", ".join(f"{k} {fmt(v['recall'])}" for k, v in c["per_class"].items()) + " | "
                             + ", ".join(f"{k} {fmt(v['precision'])}" for k, v in c["per_class"].items()) + " |")
            L.append("")
            if "tree_text_all_rows" in r:
                L += ["Tree on all rows (both scenes):", "", "```", r["tree_text_all_rows"].rstrip(), "```", "", f"Feature importance: {json.dumps({k: round(v, 3) for k, v in r['feature_importance'].items()})}", ""]
    L += ["## Check 2a: what the 'nowhere' landings are", "", "| scene | category | n | X3 | doubt | own in candidates | union merge | mean n_cands |", "|---|---|---|---|---|---|---|---|"]
    for s in SCENES:
        for cat, v in rep["nowhere"][s].items():
            L.append(f"| {s} | {cat} | {v['n']} | {fmt(v['X3_rate'])} | {fmt(v['doubt_rate'])} | {fmt(v['own_in_cands'])} | {fmt(v['merge_union'])} | {fmt(v['n_cands_mean'], 2)} |")
    L += ["", "## Check 2b: single-view spanning masks (per camera record, landing nowhere) against that camera's mask cues", ""]
    for s in SCENES:
        sp = rep["spanning"][s]
        L += [f"### {s}: {sp['n_nowhere']} of {sp['n_records']} camera records land nowhere", "", "| cue | AUC | n | median nowhere | median rest |", "|---|---|---|---|---|"]
        for cue, a in sp["auc"].items():
            L.append(f"| {cue} | {fmt(a['auc'])} | {a['n']} | {fmt(sp['medians'][cue]['nowhere'], 4)} | {fmt(sp['medians'][cue]['rest'], 4)} |")
        L += ["", "max_extent threshold rule (flag = longest side > t): " + "; ".join(f"t={t}: precision {fmt(v['precision'])}, recall {fmt(v['recall'])}, flagged {v['n_flagged']}" for t, v in sp["threshold_rule"].items())]
        L += ["", f"Molmo none rate nowhere / rest: {fmt(sp['molmo_none_rate']['nowhere'])} / {fmt(sp['molmo_none_rate']['rest'])}; hybrid flag rate nowhere / rest: "
              f"{fmt(sp['flag_rate']['nowhere'])} / {fmt(sp['flag_rate']['rest'])}.", ""]
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--molmo-url", default=MOLMO_URL); a = ap.parse_args()
    rows = {s: load_rows(s) for s in SCENES}
    vocab = {s: sorted(set(json.load(open(os.path.join(OUT, f"observe_{s}", "meta.json")))["prompts"].values())) for s in SCENES}   # the task's object names, working or not
    prior = language_prior(a.molmo_url, vocab)
    feats, cams = [], []
    for s in SCENES:
        pairs = {tuple(p) for p in prior[s]["pairs"]}
        for r in rows[s]:
            feats.append(row_features(r, pairs)); cams.extend(cam_features(r))
    df, cf = pd.DataFrame(feats), pd.DataFrame(cams)
    ok = df[~df["failed"]].copy()
    rep = {"generated": time.strftime("%Y-%m-%d %H:%M:%S"), "shape_tol_m": SHAPE_TOL, "features": list(FEATURES), "n_rows": {s: int((df["scene"] == s).sum()) for s in SCENES},
           "n_failed": {s: int(df[(df["scene"] == s)]["failed"].sum()) for s in SCENES}, "prior": prior,
           "cue_rates": {s: cue_rates(ok[ok["scene"] == s]) for s in SCENES}, "rules": {s: rules_table(ok[ok["scene"] == s]) for s in SCENES},
           "operational": {s: {v: operational(ok[ok["scene"] == s], v) for v in VARIANTS} for s in SCENES},
           "models": {"kind3 (own/appearance/semantic)": models(ok, "kind3", ("own", "appearance", "semantic")),
                      "kind (own/lookalike/semantic/nowhere)": models(ok, "kind", ("own", "lookalike", "semantic", "nowhere"))},
           "nowhere": {s: nowhere_decomposition(ok[ok["scene"] == s], rows[s]) for s in SCENES},
           "spanning": {s: spanning_cues(cf[cf["scene"] == s]) for s in SCENES}}
    json.dump(rep, open(os.path.join(OUT, "identity_cues_report.json"), "w"), indent=1, allow_nan=False)
    open(os.path.join(OUT, "identity_cues_report.md"), "w").write(render_markdown(rep))
    print(open(os.path.join(OUT, "identity_cues_report.md")).read())


if __name__ == "__main__":
    main()
