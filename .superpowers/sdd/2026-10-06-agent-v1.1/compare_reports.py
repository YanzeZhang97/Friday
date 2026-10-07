"""Side-by-side markdown tables of two agent reports (analyze_agent.py's JSON): A (the new run, e.g. v1.1) against B (e.g. v1).
Usage: python3 -I compare_reports.py A.json B.json [--label-a v1.1] [--label-b v1] > tables.md
Every number is read from the JSON files; nothing is computed here except the difference of two point estimates (marked "diff")."""
from __future__ import annotations
import argparse, json

ARMS = ["B0", "B1", "B2", "B2rep", "B2-noask", "B2-noobserve", "B2-noverify", "B2-fixed", "B2-frozen", "B2-noproactive"]
ABL = ["B2-noask", "B2-noobserve", "B2-noverify", "B2-fixed", "B2-frozen", "B2-noproactive"]
GATES = ["E-1", "E-2", "E-3", "E-4", "E-5"]


def f(x, nd=3):
    return "-" if x is None else f"{x:.{nd}f}"


def pc(d, nd=3):
    return "-" if not d or d.get("point") is None else f"{f(d['point'], nd)} [{f(d['ci'][0], nd)}, {f(d['ci'][1], nd)}]"


def sg(d):
    return "-" if not d or d.get("point") is None else f"{d['point']:+.3f} [{d['ci'][0]:+.3f}, {d['ci'][1]:+.3f}]"


def dp(a, b):
    return "-" if not a or not b or a.get("point") is None or b.get("point") is None else f"{a['point'] - b['point']:+.3f}"


def gate_word(v):
    return "-" if v is None else ("pass" if v else "fail")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("a"); ap.add_argument("b"); ap.add_argument("--label-a", default="A"); ap.add_argument("--label-b", default="B")
    x = ap.parse_args(); A, B = json.load(open(x.a)), json.load(open(x.b)); la, lb = x.label_a, x.label_b
    o = [f"# {la} against {lb}: report tables side by side", "", f"{la}: `{x.a}`; {lb}: `{x.b}`. Numbers as in the JSON (3 decimals); \"diff\" is {la}'s point minus {lb}'s.", ""]
    o += ["## Gates", "", f"| gate | {la} scene 2 | {la} scene 1 | {la} verdict | {lb} scene 2 | {lb} scene 1 | {lb} verdict |", "|---|---|---|---|---|---|---|"]
    for g in GATES:
        ga, gb = A["gates"].get(g, {}), B["gates"].get(g, {})
        o.append(f"| {g} | {gate_word(ga.get('per_scene', {}).get('scene2'))} | {gate_word(ga.get('per_scene', {}).get('scene1'))} | **{ga.get('verdict')}** | {gate_word(gb.get('per_scene', {}).get('scene2'))} | {gate_word(gb.get('per_scene', {}).get('scene1'))} | **{gb.get('verdict')}** |")
    for scene, name in (("scene2", "Scene 2"), ("scene1", "Scene 1")):
        sa, sb = A["scenes"].get(scene, {}), B["scenes"].get(scene, {})
        o += ["", f"## {name}", "", f"δ (B2 against B2rep): {la} {f(sa.get('delta'))}, {lb} {f(sb.get('delta'))}.", "",
              f"### Success per plan [95 % CI] (episodes)", "", f"| arm | {la} | {lb} | diff |", "|---|---|---|---|"]
        for arm in ARMS:
            a, b = sa.get("success", {}).get(arm), sb.get("success", {}).get(arm)
            o.append(f"| {arm} | {pc(a)} ({a.get('n') if a else '-'}) | {pc(b)} ({b.get('n') if b else '-'}) | {dp(a, b)} |")
        o += ["", "### Paired differences per plan [95 % CI] (pairs)", "", f"| pair | {la} | {lb} |", "|---|---|---|"]
        for key in ["B2-B0", "B2-B1"] + [f"B2-{arm}" for arm in ABL] + [f"{arm}-B0" for arm in ABL] + [f"{arm}-B1" for arm in ABL]:
            a, b = sa.get("paired", {}).get(key), sb.get("paired", {}).get(key)
            if a or b:
                o.append(f"| {key} | {sg(a)} ({a.get('n_pairs') if a else '-'}) | {sg(b)} ({b.get('n_pairs') if b else '-'}) |")
        o += ["", "### Identity: target right before acting [95 % CI] (episodes with an act, of all) and steps acting on a wrong target", "",
              f"| arm | {la} right | {la} wrong-target steps | {lb} right | {lb} wrong-target steps |", "|---|---|---|---|---|"]
        for arm in ARMS:
            a, b = sa.get("identity", {}).get(arm), sb.get("identity", {}).get(arm)
            fa = lambda i: ("-", "-") if not i else (f"{pc(i['target_right_before_act'])} ({i['plans_with_act']} of {i['plans']})", f"{i['acted_on_wrong']['count']} of {i['acted_on_wrong']['n']}")
            ra, rb = fa(a), fa(b); o.append(f"| {arm} | {ra[0]} | {ra[1]} | {rb[0]} | {rb[1]} |")
        o += ["", "### Cost per episode (medians, s) and questions", "",
              f"| arm | {la} extra agent time | {la} extra total | {la} questions/ep | {la} resolutions/ep | {la} proactive (max per pair) | {lb} extra agent time | {lb} extra total | {lb} questions/ep | {lb} resolutions/ep | {lb} proactive |", "|---|---|---|---|---|---|---|---|---|---|---|"]
        for arm in ARMS:
            a, b = sa.get("cost", {}).get(arm), sb.get("cost", {}).get(arm)
            fc = lambda c: ("-",) * 5 if not c else (f(c.get("extra_time_median_s"), 1), f(c.get("extra_total_time_median_s"), 1), f(c.get("questions_per_state")), f(c.get("resolution_actions_per_state")), f"{c.get('proactive_questions')} ({c.get('proactive_max_per_pair')})")
            ca, cb = fc(a), fc(b); o.append(f"| {arm} | " + " | ".join(ca) + " | " + " | ".join(cb) + " |")
        o += ["", "### Abstentions", "", f"| arm | {la} abstentions/ep | {la} episodes without an act | {la} outcomes | {lb} abstentions/ep | {lb} without an act | {lb} outcomes |", "|---|---|---|---|---|---|---|"]
        for arm in ARMS:
            a, b = sa.get("abstention", {}).get(arm), sb.get("abstention", {}).get(arm)
            fb = lambda d: ("-", "-", "-") if not d else (f(d["abstentions_per_episode"]), f(d["share_episodes_without_act"]), json.dumps(d.get("outcomes_agent"), separators=(",", ":")))
            xa, xb = fb(a), fb(b); o.append(f"| {arm} | " + " | ".join(xa) + " | " + " | ".join(xb) + " |")
        o += ["", "### Calibration of B2's table", ""]
        for lab, s in ((la, sa), (lb, sb)):
            c = s.get("calibration")
            if not c:
                o.append(f"{lab}: -"); continue
            big = [b_ for b_ in c["bins"] if b_["n"] >= 20]; off = [b_ for b_ in big if abs(b_["predicted"] - b_["realised"]) > 0.10 + 1e-9]
            o.append(f"{lab}: {c['n']} updates, Brier {f(c['brier'])}; bins with n >= 20: {len(big)}, outside 0.10: {len(off)} — " + "; ".join(f"{b_['lo']:.1f}-{b_['hi']:.1f}: n {b_['n']}, predicted {f(b_['predicted'])}, realised {f(b_['realised'])}" for b_ in off) + ".")
            o.append(f"{lab} by routine: " + "; ".join(f"{k}: n {v['n']}, predicted {f(v['predicted'])}, realised {f(v['realised'])}" for k, v in c["by_routine"].items()) + ".")
            d = s.get("drift") or {}; o.append(f"{lab} drift: first third n {d.get('first_third', {}).get('n')}, predicted {f(d.get('first_third', {}).get('predicted'))}, realised {f(d.get('first_third', {}).get('realised'))}; last third n {d.get('last_third', {}).get('n')}, predicted {f(d.get('last_third', {}).get('predicted'))}, realised {f(d.get('last_third', {}).get('realised'))}.")
            r = s.get("regret") or {}; o.append(f"{lab} regret: n {r.get('n_steps')}, mean {f(r.get('mean_regret_s'))} s, median {f(r.get('median_regret_s'))} s."); o.append("")
        o += ["### B2 on the k values of the k = 1 arms (vs_B2) and the ask-cost sweep", "", f"| point | {la} success | {la} questions/ep | {la} total time median | {lb} success | {lb} questions/ep | {lb} total time median |", "|---|---|---|---|---|---|---|"]
        for lab_, getter in (("B2 on k=0 (sweep's B2_same_k)", lambda r: r.get("ask_sweep", {}).get(scene, {}).get("B2_same_k")),) + tuple((f"ask {c}", (lambda r, c=c: r.get("ask_sweep", {}).get(scene, {}).get(c))) for c in ("3", "10", "100")):
            a, b = getter(A), getter(B)
            fs = lambda e: ("-", "-", "-") if not e else (pc(e["success"]), f(e["cost"].get("questions_per_state")), f(e["cost"].get("time_per_episode_median_s"), 3))
            ya, yb = fs(a), fs(b); o.append(f"| {lab_} | " + " | ".join(ya) + " | " + " | ".join(yb) + " |")
        o += ["", f"| ablation | {la} success | {la} B2 minus arm | {la} B2 on its k | {lb} success | {lb} B2 minus arm | {lb} B2 on its k |", "|---|---|---|---|---|---|---|"]
        for arm in ABL:
            fa = lambda s: ("-", "-", "-") if not s.get("vs_B2", {}).get(arm) else (pc(s["success"].get(arm)), sg(s["paired"].get(f"B2-{arm}")), pc(s["vs_B2"][arm]["b2_success"]))
            va, vb = fa(sa), fa(sb); o.append(f"| {arm} | " + " | ".join(va) + " | " + " | ".join(vb) + " |")
    print("\n".join(o))


if __name__ == "__main__":
    main()
