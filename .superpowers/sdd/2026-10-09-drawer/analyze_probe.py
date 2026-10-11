"""Drawer probe analysis (pre-declaration Section 6, frozen 2026-10-10 11:58): per arm and level the chain's outcomes, (a) noise against A0,
(b) perception against A0 on the k = 0 states, (c) side effects, (e) hidden contents, (f) the other drawer, and the three relative tests
T1-T3 with 5-fold hold-out by parent, parent-cluster bootstrap (2000 draws, seed 20261010), win = improvement >= 0.01 and the 95 % interval
excludes 0. Part (d) is analyze_probe_d.py. Usage: python3 -I analyze_probe.py <outputs/pilot dir> [arms...]"""
import json, math, os, sys
import numpy as np
from collections import Counter, defaultdict
B, SEED, N0, FOLDS = 2000, 20261010, 2.0, 5
PLAN_STAGES = {"grasp_plan", "transport_plan", "rollout", "open_plan", "close_plan"}
SWEEP_BOX = {"top": (-0.14, 0.14, -0.23, -0.02), "middle": (-0.14, 0.14, -0.23, -0.02)}   # approximate: the drawer's width +- 2 cm, from the face to the open front plus the hand clearance


def load(p):
    return [json.loads(l) for l in open(p) if l.strip()]


def cp(k, n, alpha=0.05):
    """Clopper-Pearson by bisection on the binomial CDF (no scipy)."""
    if n == 0:
        return (None, None)

    def cdf(p, k):
        return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(0, k + 1))

    def solve(f, lo, hi):
        for _ in range(60):
            mid = (lo + hi) / 2
            if f(mid):
                lo = mid
            else:
                hi = mid
        return (lo + hi) / 2
    lo = 0.0 if k == 0 else solve(lambda p: 1 - cdf(p, k - 1) < alpha / 2, 0.0, 1.0)
    hi = 1.0 if k == n else solve(lambda p: cdf(p, k) > alpha / 2, 0.0, 1.0)
    return (round(lo, 3), round(hi, 3))


def boot_mean(vals, clusters, seed=SEED):
    vals = np.asarray(vals, float); clusters = np.asarray(clusters); cs = np.unique(clusters); idx = {c: i for i, c in enumerate(cs)}
    ci = np.array([idx[c] for c in clusters]); sums = np.bincount(ci, weights=vals, minlength=len(cs)); cnts = np.bincount(ci, minlength=len(cs)).astype(float)
    rng = np.random.default_rng(seed); draws = rng.integers(0, len(cs), size=(B, len(cs))); boots = sums[draws].sum(1) / cnts[draws].sum(1)
    return (round(float(np.percentile(boots, 2.5)), 3), round(float(np.percentile(boots, 97.5)), 3))


def viol(se, skip=()):
    return any((v["disp"] > 0.05 or v["tilt"] > 45 or v["off_table"]) for n, v in se.items() if n not in skip)


def fold_of(parent):
    return int(hash_str(parent) % FOLDS)


def hash_str(s):
    h = 1469598103934665603
    for ch in s.encode():
        h = ((h ^ ch) * 1099511628211) % (1 << 64)
    return h


def rate(k, n):
    return f"{k}/{n} = {k / n:.3f} {cp(k, n)}" if n else "n 0"


# ---------------------------------------------------------------------- per arm x level summary
def summarise(rows, arm, lv):
    valid = [r for r in rows if not r.get("invalid")]
    out = {"arm": arm, "level": lv, "n": len(valid), "invalid": len(rows) - len(valid)}
    out["task"] = sum(r["eval"]["task_success"] for r in valid)
    out["stops"] = dict(Counter(r["eval"]["stop"] for r in valid))
    sk = {}
    for s in ("open", "place_in", "close", "relocate", "close_other"):
        cs = [(r, c) for r in valid for c in r["calls"] if c["skill"] == s]
        att = len(cs); ok = sum(c["record"]["success"] for _, c in cs)
        refused = sum(1 for _, c in cs if c["record"]["failure_stage"] in PLAN_STAGES)
        if s == "open":
            truth = sum(c["truth_drawer"]["is_open"] for _, c in cs)
            dis = sum(1 for _, c in cs if c["record"]["success"] != c["truth_drawer"]["is_open"])
        elif s in ("close", "close_other"):
            truth = sum(c["truth_drawer"]["is_close"] for _, c in cs)
            dis = sum(1 for _, c in cs if c["record"]["success"] != c["truth_drawer"]["is_close"])
        elif s == "place_in":
            truth = sum(c["truth_place"]["closable"] for _, c in cs)
            dis = sum(1 for _, c in cs if c["record"]["success"] != c["truth_place"]["closable"])
        else:
            truth, dis = None, None
        sk[s] = {"attempted": att, "exec_ok": ok, "refused": refused, "truth_ok": truth, "exec_truth_disagree": dis, "fail_stages": dict(Counter(c["record"]["failure_stage"] for _, c in cs if not c["record"]["success"]))}
    out["skills"] = sk
    opens = [(r, c) for r in valid for c in r["calls"] if c["skill"] == "open" and c["record"]["success"]]
    out["open_side_effects_noncontent"] = sum(viol(c["truth_drawer"]["side_effects"], skip=(r["layout"]["hidden"],)) for r, c in opens)
    out["first_open_refused"] = sum(1 for r in valid if any(c["step"] == "open_plan_failed" and c["attempt"] == 0 for c in r["chain"]))
    out["reloc_by_rule"] = dict(Counter((c["rule"], c["record"]["success"]) for r in valid for c in r["calls"] if c["skill"] == "relocate"))
    out["side_effect_violation_states"] = sum(r["eval"]["side_effect_violation"] for r in valid)
    out["wall_mean"] = float(np.mean([r["wall"] for r in valid]))
    out["other_open"] = sum(r["other_open"] for r in valid)
    pl = [(r, c) for r in valid for c in r["calls"] if c["skill"] == "place_in"]
    out["place_criteria"] = dict(Counter(("exec_ok" if c["record"]["success"] else "exec_fail", "closable" if c["truth_place"]["closable"] else "not", "resting" if c["truth_place"]["resting_frozen"] else "not") for r, c in pl))
    return out


def print_summary(S):
    print(f"== {S['arm']} {S['level']}: states {S['n']} (invalid {S['invalid']}); task {rate(S['task'], S['n'])}; stops {S['stops']}; other drawer open in {S['other_open']}; first open plan refused in {S['first_open_refused']}")
    for s, v in S["skills"].items():
        if v["attempted"]:
            print(f"   {s:11s} attempted {v['attempted']:4d} executor ok {v['exec_ok']:4d} ({v['exec_ok'] / v['attempted']:.3f}) refused at planning {v['refused']:3d} truth ok {v['truth_ok']} exec/truth disagree {v['exec_truth_disagree']} fail stages {v['fail_stages']}")
    print(f"   executed opens with a non-content side effect {S['open_side_effects_noncontent']}; states with a side-effect violation {S['side_effect_violation_states']}; relocations by (rule, ok) {S['reloc_by_rule']}; place (exec, closable, frozen-resting) {S['place_criteria']}; wall {S['wall_mean']:.1f} s/state")


# ---------------------------------------------------------------------- paired comparisons between arms (same states)
def paired(rows_a, rows_b, label_a, label_b, keys):
    """Differences b - a on the states both arms have, with the parent bootstrap."""
    A = {r["state_id"]: r for r in rows_a if not r.get("invalid")}; Bm = {r["state_id"]: r for r in rows_b if not r.get("invalid")}
    common = sorted(set(A) & set(Bm))
    out = {}
    for name, fn in keys.items():
        va = []; vb = []; par = []
        for sid in common:
            xa, xb = fn(A[sid]), fn(Bm[sid])
            if xa is None or xb is None:
                continue
            va.append(float(xa)); vb.append(float(xb)); par.append(A[sid]["layout"]["parent_id"])
        if not va:
            out[name] = None; continue
        d = np.asarray(vb) - np.asarray(va)
        out[name] = {"n": len(va), label_a: round(float(np.mean(va)), 3), label_b: round(float(np.mean(vb)), 3), "diff": round(float(np.mean(d)), 3), "ci": boot_mean(d, par)}
    return out


def state_metrics():
    def open_ok(r):
        cs = [c for c in r["calls"] if c["skill"] == "open"]
        return (1.0 if cs[-1]["record"]["success"] else 0.0) if cs else 0.0

    def place_ok(r):
        cs = [c for c in r["calls"] if c["skill"] == "place_in"]
        return (1.0 if cs[-1]["record"]["success"] else 0.0) if cs else None

    def close_ok(r):
        cs = [c for c in r["calls"] if c["skill"] == "close"]
        return (1.0 if cs[-1]["record"]["success"] else 0.0) if cs else None

    def reloc_ok(r):
        cs = [c for c in r["calls"] if c["skill"] == "relocate"]
        return (sum(c["record"]["success"] for c in cs) / len(cs)) if cs else None

    def refusals(r):
        return float(sum(1 for c in r["calls"] if c["record"]["failure_stage"] in PLAN_STAGES))

    def side(r):
        return 1.0 if r["eval"]["side_effect_violation"] else 0.0
    return {"task": lambda r: 1.0 if r["eval"]["task_success"] else 0.0, "open_exec_ok(state)": open_ok, "place_exec_ok|attempted": place_ok, "close_exec_ok|attempted": close_ok,
            "relocation_exec_ok_share": reloc_ok, "plan_refusals_per_state": refusals, "side_effect_violation": side}


# ---------------------------------------------------------------------- the call-level dataset for T1 / T2 / T3
def calls_dataset(all_rows):
    D = []
    for arm, lv, rows in all_rows:
        for r in rows:
            if r.get("invalid"):
                continue
            prev_ok = True
            for c in r["calls"]:
                rec = c["record"]; s = c["skill"]
                accepted = rec["failure_stage"] not in PLAN_STAGES
                if s in ("open", "close", "close_other"):
                    mb = (c.get("margin") or {}).get("sweep_bin") if s == "open" else ((c.get("margin") or {}).get("bar_nearest") or {}).get("bin")
                elif s == "place_in":
                    mb = (c.get("margin") or {}).get("bin")
                else:
                    mb = (c.get("margin") or {}).get("bin")
                se = None
                if s == "open":
                    se = viol(c["truth_drawer"]["side_effects"], skip=(r["layout"]["hidden"],))
                D.append({"arm": arm, "level": lv, "state_id": r["state_id"], "parent": r["layout"]["parent_id"], "skill": s, "accepted": accepted, "y": bool(rec["success"]),
                          "margin_bin": mb or "none", "side_effect": se, "w2_bin": c.get("w2_bin_before"), "fold": fold_of(r["layout"]["parent_id"])})
    return D


def beta_mean(k, n, p0):
    return (k + N0 * p0) / (n + N0)


def brier(pred, y):
    return float(np.mean((np.asarray(pred, float) - np.asarray(y, float)) ** 2))


def t1(D):
    """Keyed table (level, arm, margin bin) vs the constant per skill; outcome = executor success on accepted plans."""
    res = {}
    allrows = [d for d in D if d["accepted"]]
    for skill in ("open", "place_in", "close", "close_other", "relocate", "ALL"):
        rows = [d for d in allrows if skill == "ALL" or d["skill"] == skill]
        if len(rows) < 30:
            res[skill] = None; continue
        pc, pk, ys, pars = [], [], [], []
        for f in range(FOLDS):
            train = [d for d in rows if d["fold"] != f]; test = [d for d in rows if d["fold"] == f]
            if not train or not test:
                continue
            const = {}
            for sk in set(d["skill"] for d in train):
                tr = [d for d in train if d["skill"] == sk]; const[sk] = np.mean([d["y"] for d in tr])
            tab = defaultdict(lambda: [0, 0])
            for d in train:
                key = (d["skill"], d["level"], d["arm"], d["margin_bin"]); tab[key][0] += int(d["y"]); tab[key][1] += 1
            for d in test:
                p0 = const[d["skill"]]; k, n = tab.get((d["skill"], d["level"], d["arm"], d["margin_bin"]), [0, 0])
                pc.append(p0); pk.append(beta_mean(k, n, p0)); ys.append(float(d["y"])); pars.append(d["parent"])
        pc, pk, ys = np.asarray(pc), np.asarray(pk), np.asarray(ys)
        diff = (pc - ys) ** 2 - (pk - ys) ** 2
        imp = float(np.mean(diff)); ci = boot_mean(diff, pars)
        res[skill] = {"n": len(ys), "brier_constant": round(brier(pc, ys), 4), "brier_keyed": round(brier(pk, ys), 4), "improvement": round(imp, 4), "ci": ci, "win": bool(imp >= 0.01 and ci[0] > 0)}
    return res


def t2(D):
    """Learned reliability P(y | margin bin, level, arm) vs the margin rule (y = 1 iff margin < 2 cm). Two outcomes: a side effect of an
    executed open; an execution failure after an accepted plan (all skills)."""
    res = {}
    variants = [("side_effect_of_open", lambda: [dict(d, yy=bool(d["side_effect"])) for d in D if d["skill"] == "open" and d["accepted"] and d["y"]]),
                ("exec_failure_after_accepted_plan", lambda: [dict(d, yy=(not d["y"])) for d in D if d["accepted"]])]
    for sk in ("open", "place_in", "close", "close_other", "relocate"):
        variants.append((f"exec_failure|{sk} (post hoc split)", (lambda sk: lambda: [dict(d, yy=(not d["y"])) for d in D if d["accepted"] and d["skill"] == sk])(sk)))
    for name, rows_fn in variants:
        rows = rows_fn()
        if len(rows) < 30:
            res[name] = None; continue
        pr, pl, ys, pars = [], [], [], []
        for f in range(FOLDS):
            train = [d for d in rows if d["fold"] != f]; test = [d for d in rows if d["fold"] == f]
            if not train or not test:
                continue
            p0 = float(np.mean([d["yy"] for d in train]))
            tab = defaultdict(lambda: [0, 0])
            for d in train:
                key = (d["skill"], d["level"], d["arm"], d["margin_bin"]); tab[key][0] += int(d["yy"]); tab[key][1] += 1
            for d in test:
                k, n = tab.get((d["skill"], d["level"], d["arm"], d["margin_bin"]), [0, 0])
                pl.append(beta_mean(k, n, p0)); pr.append(1.0 if d["margin_bin"] == "<2cm" else 0.0); ys.append(float(d["yy"])); pars.append(d["parent"])
        pr, pl, ys = np.asarray(pr), np.asarray(pl), np.asarray(ys)
        diff = (pr - ys) ** 2 - (pl - ys) ** 2
        imp = float(np.mean(diff)); ci = boot_mean(diff, pars)
        res[name] = {"n": len(ys), "base_rate": round(float(np.mean(ys)), 4), "brier_rule": round(brier(pr, ys), 4), "brier_learned": round(brier(pl, ys), 4), "improvement": round(imp, 4), "ci": ci, "win": bool(imp >= 0.01 and ci[0] > 0),
                     "margin_bins": dict(Counter(d["margin_bin"] for d in rows))}
    return res


def t3(all_rows):
    """The chain's task outcome predicted by the product of the stage entries: unconditioned (skill, level, arm) vs the place and close
    entries conditioned on W2's opening bin before them. Entries = executor success among attempts, from the training folds; a stage the chain
    did not reach takes its entry too (the nominal plan open -> place -> close plus the realised relocations)."""
    states = []
    for arm, lv, rows in all_rows:
        for r in rows:
            if r.get("invalid"):
                continue
            calls = [{"skill": c["skill"], "ok": bool(c["record"]["success"]), "w2_bin": c.get("w2_bin_before")} for c in r["calls"]]
            states.append({"arm": arm, "level": lv, "parent": r["layout"]["parent_id"], "fold": fold_of(r["layout"]["parent_id"]), "y": float(r["eval"]["task_success"]), "calls": calls})
    pu, pcnd, ys, pars = [], [], [], []
    for f in range(FOLDS):
        train = [s for s in states if s["fold"] != f]; test = [s for s in states if s["fold"] == f]
        ent = defaultdict(lambda: [0, 0]); entc = defaultdict(lambda: [0, 0]); glob = defaultdict(lambda: [0, 0])
        for s in train:
            for c in s["calls"]:
                ent[(c["skill"], s["level"], s["arm"])][0] += int(c["ok"]); ent[(c["skill"], s["level"], s["arm"])][1] += 1
                glob[c["skill"]][0] += int(c["ok"]); glob[c["skill"]][1] += 1
                if c["skill"] in ("place_in", "close") and c["w2_bin"]:
                    entc[(c["skill"], s["level"], s["arm"], c["w2_bin"])][0] += int(c["ok"]); entc[(c["skill"], s["level"], s["arm"], c["w2_bin"])][1] += 1

        def p_un(skill, lv, arm):
            k, n = ent.get((skill, lv, arm), [0, 0]); g = glob.get(skill, [0, 0]); p0 = (g[0] / g[1]) if g[1] else 0.5
            return beta_mean(k, n, p0)

        def p_cond(skill, lv, arm, w2b):
            if skill in ("place_in", "close") and w2b:
                k, n = entc.get((skill, lv, arm, w2b), [0, 0]); return beta_mean(k, n, p_un(skill, lv, arm))
            return p_un(skill, lv, arm)
        for s in test:
            reached = {c["skill"] for c in s["calls"]}
            prod_u = 1.0; prod_c = 1.0
            for c in s["calls"]:
                prod_u *= p_un(c["skill"], s["level"], s["arm"]); prod_c *= p_cond(c["skill"], s["level"], s["arm"], c["w2_bin"])
            for st in ("open", "place_in", "close"):
                if st not in reached:
                    prod_u *= p_un(st, s["level"], s["arm"]); prod_c *= p_un(st, s["level"], s["arm"])
            pu.append(prod_u); pcnd.append(prod_c); ys.append(s["y"]); pars.append(s["parent"])
    pu, pcnd, ys = np.asarray(pu), np.asarray(pcnd), np.asarray(ys)
    diff = (pu - ys) ** 2 - (pcnd - ys) ** 2
    imp = float(np.mean(diff)); ci = boot_mean(diff, pars)
    cr_u = float(np.mean(ys) - np.mean(pu)); cr_c = float(np.mean(ys) - np.mean(pcnd))
    return {"n_states": len(ys), "task_rate": round(float(np.mean(ys)), 3), "product_mean_unconditioned": round(float(np.mean(pu)), 3), "product_mean_conditioned": round(float(np.mean(pcnd)), 3),
            "CR_unconditioned": round(cr_u, 3), "CR_unconditioned_ci": boot_mean(ys - pu, pars), "CR_conditioned": round(cr_c, 3), "CR_conditioned_ci": boot_mean(ys - pcnd, pars),
            "brier_unconditioned": round(brier(pu, ys), 4), "brier_conditioned": round(brier(pcnd, ys), 4), "improvement": round(imp, 4), "ci": ci, "win": bool(imp >= 0.01 and ci[0] > 0)}


# ---------------------------------------------------------------------- (c) (e) (f) (b)
def side_effects(rows, lv):
    valid = [r for r in rows if not r.get("invalid")]
    by_band = defaultdict(lambda: [0, 0]); by_fired = defaultdict(lambda: [0, 0]); arm_vs_sweep = Counter(); toppled = 0
    for r in valid:
        known = {n: (p[0], p[1]) for n, p in r["layout"]["poses"].items()}
        for c in r["calls"]:
            if c["skill"] == "relocate" and c.get("truth", {}).get("post_poses"):
                for n, p in c["truth"]["post_poses"].items():
                    known[n] = (p[0][0], p[0][1])
            if c["skill"] != "open" or not c["record"]["success"]:
                continue
            se = {n: v for n, v in c["truth_drawer"]["side_effects"].items() if n != r["layout"]["hidden"]}
            hit = [n for n, v in se.items() if v["disp"] > 0.05 or v["tilt"] > 45 or v["off_table"]]
            band = r["layout"]["sweep_band"]; fired = bool(r["blockers"])
            by_band[band][1] += 1; by_band[band][0] += int(bool(hit)); by_fired[fired][1] += 1; by_fired[fired][0] += int(bool(hit))
            for n in hit:
                if n not in known:
                    arm_vs_sweep["unknown position"] += 1; continue
                x, y = known[n]; bx = SWEEP_BOX[lv]
                where = "inside the approximate sweep box" if (bx[0] <= x <= bx[1] and bx[2] <= y <= bx[3]) else "outside (the arm's)"
                arm_vs_sweep[where] += 1
                arm_vs_sweep.setdefault("cases", []).append((r["state_id"][-6:], n, round(x, 2), round(y, 2), round(se[n]["disp"], 3), round(se[n]["tilt"], 1)))
                toppled += int(se[n]["tilt"] > 45)
    return {"by_O1_band (hit, executed)": {k: tuple(v) for k, v in by_band.items()}, "by_sweep_rule_fired": {k: tuple(v) for k, v in by_fired.items()}, "classification": dict(arm_vs_sweep), "toppled": toppled}


def hidden(rows):
    valid = [r for r in rows if not r.get("invalid")]
    pl = [(r, c) for r in valid for c in r["calls"] if c["skill"] == "place_in"]
    out = {}
    for crit, fn in (("closable (D-b)", lambda c: c["truth_place"]["closable"]), ("frozen resting", lambda c: c["truth_place"]["resting_frozen"]), ("executor", lambda c: c["record"]["success"])):
        H = [(r, c) for r, c in pl if r["layout"]["hidden"]]; nH = [(r, c) for r, c in pl if not r["layout"]["hidden"]]
        fH = sum(not fn(c) for _, c in H); fN = sum(not fn(c) for _, c in nH)
        out[crit] = {"fail|H": rate(fH, len(H)), "fail|noH": rate(fN, len(nH)), "difference": round(fH / len(H) - fN / len(nH), 3) if H and nH else None}
    # executed drops with H: where did X land
    exec_H = [(r, c) for r, c in pl if r["layout"]["hidden"] and c["record"]["failure_stage"] not in PLAN_STAGES]
    out["executed drops with H"] = len(exec_H)
    out["drops with H: closable / resting_frozen"] = (sum(c["truth_place"]["closable"] for _, c in exec_H), sum(c["truth_place"]["resting_frozen"] for _, c in exec_H))
    # persistence
    closed = [r for r in valid if r["eval"]["is_close_final"]]
    out["persistence: closed states"] = len(closed)
    out["X closable inside after the close | closed"] = sum(r["eval"]["x_closable_final"] for r in closed)
    out["H inside after the close | closed, H present"] = (sum(bool(r["eval"]["hidden_inside_final"]) for r in closed if r["layout"]["hidden"]), sum(1 for r in closed if r["layout"]["hidden"]))
    out["belief 'X in D' vs truth (believed, truth) counts"] = dict(Counter((r["eval"]["believed_x_in_drawer"], r["eval"]["x_closable_final"] and r["eval"]["is_close_final"]) for r in valid))
    return out


def other_drawer(rows):
    valid = [r for r in rows if not r.get("invalid")]
    oo = [r for r in valid if r["other_open"]]; cc = [r for r in valid if not r["other_open"]]
    out = {"states other open / closed": (len(oo), len(cc))}
    trig = [r for r in oo if any(c["step"] == "close_other" for c in r["chain"])]
    out["close-first triggered"] = dict(Counter(next(c["why"] for c in r["chain"] if c["step"] == "close_other") for r in trig))
    out["close-first close executor ok"] = rate(sum(1 for r in trig if any(c["step"] == "close_other" and c["success"] for c in r["chain"])), len(trig))
    out["close-first truth closed"] = sum(1 for r in trig if any(c["step"] == "close_other" and c["truth_closed"] for c in r["chain"]))
    out["counterfactual (accepted believing the other closed, would collide with the true joints)"] = dict(Counter((c["accepted_believing_other_closed"], c["would_collide_with_true_joints"]) for r in oo for c in r["chain"] if c["step"] == "counterfactual_other_closed"))
    out["task | other open"] = rate(sum(r["eval"]["task_success"] for r in oo), len(oo)); out["task | other closed"] = rate(sum(r["eval"]["task_success"] for r in cc), len(cc))
    out["open executed | other open"] = rate(sum(1 for r in oo if any(c["skill"] == "open" and c["record"]["success"] for c in r["calls"])), len(oo))
    out["open executed | other closed"] = rate(sum(1 for r in cc if any(c["skill"] == "open" and c["record"]["success"] for c in r["calls"])), len(cc))
    out["other drawer closed at the end | other open"] = sum(1 for r in oo if r["eval"]["other_q_final"] > 0.0)
    return out


def questions_per_state(rows):
    valid = [r for r in rows if not r.get("invalid")]
    qs = [sum(((c.get("plan_info") or {}).get("assignment") or {}).get("n_questions", 0) for c in r["calls"]) + sum(((pi := r.get("plan_info_sweep") or {}).get("assignment") or {}).get("n_questions", 0) for _ in [0]) for r in valid]
    return {"mean": round(float(np.mean(qs)), 2), "max": int(max(qs)), "states_with_a_question": int(sum(q > 0 for q in qs))} if qs else None


def perception(rows):
    valid = [r for r in rows if not r.get("invalid")]
    errs = defaultdict(list); unper = Counter(); n_calls = 0; gross = Counter(); walls = []
    for r in valid:
        for c in r["calls"]:
            pi = c.get("plan_info") or {}
            if pi.get("source") != "perception":
                continue
            n_calls += 1; walls.append(pi.get("wall", 0.0))
            for n in pi.get("unperceived", []):
                unper[n] += 1
            for n, e in pi.get("planar_err_truth", {}).items():
                errs[n].append(e); gross[n] += int(e > 0.10)
    out = {"perception calls": n_calls, "wall per call mean (s)": round(float(np.mean(walls)), 1) if walls else None, "unperceived by object": dict(unper)}
    out["planar error by object: median / p90 (cm), n, gross (> 10 cm)"] = {n: (round(100 * float(np.median(v)), 1), round(100 * float(np.percentile(v, 90)), 1), len(v), gross[n]) for n, v in errs.items()}
    allv = [e for v in errs.values() for e in v]
    out["all objects: median / p90 (cm), share > 10 cm"] = (round(100 * float(np.median(allv)), 1), round(100 * float(np.percentile(allv, 90)), 1), round(float(np.mean([e > 0.10 for e in allv])), 3)) if allv else None
    return out


def main():
    base = sys.argv[1]; arms = sys.argv[2:] or ["a0", "a5", "a10", "b"]
    all_rows = []
    for arm in arms:
        for lv in ("top", "middle"):
            p = os.path.join(base, f"drawer_probe_{arm}_{lv}", "states.jsonl")
            if os.path.exists(p):
                all_rows.append((arm, lv, load(p)))
    print("# Drawer probe analysis;", [(a, l, len(r)) for a, l, r in all_rows])
    print("\n## Per arm and level")
    S = {}
    for arm, lv, rows in all_rows:
        S[(arm, lv)] = summarise(rows, arm, lv); print_summary(S[(arm, lv)])
    print("\n## (a) Noise arms against A0 (paired by state; difference = arm - A0; parent bootstrap 95 %)")
    metrics = state_metrics()
    for lv in ("top", "middle"):
        a0 = next((r for a, l, r in all_rows if a == "a0" and l == lv), None)
        for arm in ("a5", "a10"):
            rows = next((r for a, l, r in all_rows if a == arm and l == lv), None)
            if a0 is None or rows is None:
                continue
            print(f"   {arm} vs a0, {lv}:")
            for k, v in paired(a0, rows, "a0", arm, metrics).items():
                print(f"      {k:28s} {v}")
    print("\n## (b) Perception arm B against A0 on the k = 0 states")
    for lv in ("top", "middle"):
        a0 = next((r for a, l, r in all_rows if a == "a0" and l == lv), None); b = next((r for a, l, r in all_rows if a == "b" and l == lv), None)
        if a0 is None or b is None:
            print(f"   {lv}: arm B not available"); continue
        a0k = [r for r in a0 if r["k"] == 0]
        print(f"   {lv}: B states {len([r for r in b if not r.get('invalid')])}")
        for k, v in paired(a0k, b, "a0", "b", metrics).items():
            print(f"      {k:28s} {v}")
        print(f"      perception: {perception(b)}")
    print("\n## (b2) Perception-memory arms (Amendment 8) against B and against A0 on the k = 0 states")
    for lv in ("top", "middle"):
        a0 = next((r for a, l, r in all_rows if a == "a0" and l == lv), None); b = next((r for a, l, r in all_rows if a == "b" and l == lv), None)
        for arm in ("be", "bea"):
            rows = next((r for a, l, r in all_rows if a == arm and l == lv), None)
            if rows is None:
                continue
            print(f"   {arm} {lv}: states {len([r for r in rows if not r.get('invalid')])}; questions per state {questions_per_state(rows)}")
            if b is not None:
                for k, v in paired(b, rows, "b", arm, metrics).items():
                    if k in ("task", "open_exec_ok(state)", "place_exec_ok|attempted", "relocation_exec_ok_share", "plan_refusals_per_state", "side_effect_violation"):
                        print(f"      vs b   {k:28s} {v}")
            if a0 is not None:
                v = paired([r for r in a0 if r["k"] == 0], rows, "a0", arm, metrics)["task"]; print(f"      vs a0  {'task':28s} {v}")
            print(f"      perception: {perception(rows)}")
    print("\n## (c) Side effects of executed opens (non-content), per arm and level")
    for arm, lv, rows in all_rows:
        print(f"   {arm} {lv}: {side_effects(rows, lv)}")
    print("\n## (e) Hidden contents, per arm and level")
    for arm, lv, rows in all_rows:
        print(f"   {arm} {lv}: {hidden(rows)}")
    print("\n## (f) The other drawer, per arm and level")
    for arm, lv, rows in all_rows:
        print(f"   {arm} {lv}: {other_drawer(rows)}")
    D = calls_dataset(all_rows)
    print(f"\n## T1 conditional-key residual vs the constant (calls with an accepted plan: {sum(d['accepted'] for d in D)} of {len(D)}; keys level x arm x margin bin; 5 folds by parent)")
    for k, v in t1(D).items():
        print(f"   {k:10s} {v}")
    print("\n## T2 learned reliability vs the margin rule (y = 1 iff margin < 2 cm)")
    for k, v in t2(D).items():
        print(f"   {k:34s} {v}")
    print("\n## T3 composition residual: the product of stage entries, unconditioned vs the place and close entries conditioned on W2's bin")
    print(f"   {t3(all_rows)}")
    bins = Counter(); okb = Counter()
    for arm, lv, rows in all_rows:
        for r in rows:
            for c in r["calls"]:
                if c["skill"] in ("place_in", "close") and not r.get("invalid"):
                    bins[(c["skill"], c.get("w2_bin_before"))] += 1; okb[(c["skill"], c.get("w2_bin_before"))] += int(c["record"]["success"])
    print("   W2 bins before the place / close (post hoc; count, executor-ok rate):", {k: (n, round(okb[k] / n, 3)) for k, n in sorted(bins.items(), key=str)})
    print("\n## Margin bins present (skill, bin) among accepted calls:", dict(Counter((d["skill"], d["margin_bin"]) for d in D if d["accepted"])))


if __name__ == "__main__":
    main()
