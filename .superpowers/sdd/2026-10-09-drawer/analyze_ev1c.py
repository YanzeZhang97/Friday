#!/usr/bin/env python3
"""E-V1c (Amendment 6) and the K0 W2-v2 re-run: what the repeated, planner-named corridor rule did, W2 v2 against v1 and the truth, and
whether the K0 re-run reproduced the frozen run's physics. Read-only. Usage:
  python3 -I analyze_ev1c.py <ev1c states.jsonl> [<k0 v2 states.jsonl> <k0 frozen states.jsonl>]"""
import json, sys, statistics as st
from collections import Counter


def load(p): return [json.loads(l) for l in open(p)]


def ev1c(path):
    rows = load(path)
    print(f"== E-V1c: {len(rows)} states, invalid {sum(1 for r in rows if not r.get('set_state_ok', True))}")
    n_reloc = Counter(); rules = Counter(); named_objs = Counter(); final = Counter(); first_ref = 0; freed_after = Counter()
    w2 = {"v2_err": [], "v1_err": [], "v2_wrong": 0, "v1_wrong": 0, "n": 0}
    close_ref = Counter(); place = Counter(); tmp_cands = []
    for r in rows:
        ch = r["chain"]; calls = r["calls"]
        opens = [c for c in ch if c["step"] == "open"]
        fails = [c for c in ch if c["step"] == "open_plan_failed"]
        if fails: first_ref += 1
        for c in ch:
            if c["step"] == "relocate_corridor" and "rule" in c: rules[c["rule"]] += 1
            if c["step"] == "open_plan_failed":
                for n in c.get("blockers_named", {}): named_objs[n] += 1
        for c in calls:
            if c["skill"] == "relocate": tmp_cands.append(c.get("candidates", 0))
        if opens:
            o = opens[-1]; k = o.get("corridor_relocations", 0); n_reloc[k] += 1
            if o["success"]:
                if fails: freed_after[k] += 1
            else:
                last = ch[-1] if ch else {}
                if o["stage"] != "open_plan": cls = f"execution failure at {o['stage']}"
                elif fails and fails[-1].get("chosen") is None: cls = "refused: no blocker named and none in the corridor box"
                elif any(c["step"] == "relocate_corridor" and c.get("valid_found") is False for c in ch): cls = "refused: no valid placement outside the corridor for the blocker"
                elif any(c["step"] == "relocate_corridor" and c.get("success") is False for c in ch): cls = "refused: a corridor relocation failed in execution"
                elif k >= 4: cls = "refused after 4 relocations"
                else: cls = "refused (other)"
                final[cls] += 1
            oc = [c for c in calls if c["skill"] == "open"]
            if oc and oc[-1]["record"]["stages"] and oc[-1]["record"]["stages"][0]["ok"]:
                q = oc[-1]["eval"]["q_truth_after"]; a = oc[-1]["w2_after"]
                if a.get("q_hat") is not None:
                    w2["n"] += 1; e2 = abs(a["q_hat"] - q); w2["v2_err"].append(e2); w2["v2_wrong"] += e2 > 0.05
                    if a.get("q_hat_alt") is not None: e1 = abs(a["q_hat_alt"] - q); w2["v1_err"].append(e1); w2["v1_wrong"] += e1 > 0.05
        for c in calls:
            if c["skill"] == "close" and not c["record"]["success"]:
                close_ref[tuple(sorted(c.get("close_blockers", {}).keys()))] += 1
            if c["skill"] == "place_in":
                rec = c["record"]; hid = r["layout"]["hidden"]
                place[("H" if hid else "noH", "ok" if rec["success"] else "fail:" + str(rec.get("failure_stage")))] += 1
    print("states with a first open refusal:", first_ref, "| corridor relocations per state:", dict(sorted(n_reloc.items())), "| opens freed after k relocations:", dict(sorted(freed_after.items())))
    print("relocation rule used:", dict(rules), "| objects named by the planner (states):", dict(named_objs.most_common()))
    print("final open failures:", dict(final.most_common()))
    print("temporary-placement candidates per relocation: mean", round(st.mean(tmp_cands), 1) if tmp_cands else None, "min", min(tmp_cands) if tmp_cands else None)
    if w2["n"]:
        v2 = sorted(w2["v2_err"]); v1 = sorted(w2["v1_err"])
        print(f"W2 after executed opens (n {w2['n']}): v2 median {v2[len(v2)//2]*1000:.2f} mm p90 {v2[int(0.9*len(v2))]*1000:.2f} mm wrong(>5cm) {w2['v2_wrong']} | v1 (alt) median {v1[len(v1)//2]*1000:.2f} mm p90 {v1[int(0.9*len(v1))]*1000:.2f} mm wrong {w2['v1_wrong']}")
    print("close refusals by the blockers the planner named:", {('+'.join(k) or 'none'): v for k, v in close_ref.items()})
    print("place_in:", dict(place))


def k0_repro(p_v2, p_v1):
    a = {r["state_id"]: r for r in load(p_v2)}; b = {r["state_id"]: r for r in load(p_v1)}
    same_q = same_w1 = same_slip = n = 0; v2_err = []; v1_err = []; verdict_v2 = Counter(); amb_cause = Counter()
    for sid, r in a.items():
        o = b.get(sid)
        if o is None or r.get("invalid") or o.get("invalid"): continue
        n += 1
        same_q += abs(r["eval"]["q_truth_after"] - o["eval"]["q_truth_after"]) < 1e-9
        same_w1 += (r["w1_q"] is None and o["w1_q"] is None) or (r["w1_q"] is not None and o["w1_q"] is not None and abs((r["w1_q"] - r["w2_before"]["q_hat"]) - (o["w1_q"] - o["w2_before"]["q_hat"])) < 1e-9)
        same_slip += r["record"]["monitor"].get("slipped") == o["record"]["monitor"].get("slipped")
        for key, tk in (("w2_after", "q_truth_after"),):
            q = r["eval"][tk]
            if r[key]["q_hat"] is not None: v2_err.append(abs(r[key]["q_hat"] - q))
            if r[key].get("q_hat_alt") is not None: v1_err.append(abs(r[key]["q_hat_alt"] - q))
        if r["skill"] == "open":
            verdict_v2[r["verdict"]] += 1
            if r["verdict"] == "ambiguous":
                amb_cause["W2 inside the band" if abs(r["w2_after"]["q_hat"] + 0.14) < 0.01 else ("W2 wrong" if abs(r["w2_after"]["q_hat"] - r["eval"]["q_truth_after"]) > 0.05 else "other")] += 1
    v2 = sorted(v2_err); v1 = sorted(v1_err)
    print(f"== K0 v2 re-run vs the frozen K0 middle: paired valid states {n}; identical truth q_after {same_q}; identical W1 displacement {same_w1}; identical slip flag {same_slip}")
    print(f"   W2 after: v2 median {v2[len(v2)//2]*1000:.2f} mm p90 {v2[int(0.9*len(v2))]*1000:.2f} mm max {v2[-1]*1000:.2f} mm (n {len(v2)}) | v1 recomputed in the same run: p90 {v1[int(0.9*len(v1))]*1000:.2f} mm max {v1[-1]*1000:.2f} mm")
    print(f"   open verdicts with v2: {dict(verdict_v2)}; ambiguous causes: {dict(amb_cause)}")


if __name__ == "__main__":
    ev1c(sys.argv[1])
    if len(sys.argv) > 3: k0_repro(sys.argv[2], sys.argv[3])
