"""Decision-level comparison of two B2 runs' steps.jsonl / steps.eval.jsonl (v1.1 workspace, read-only): common call_ids, differing routine sequences
and outcomes, routine and outcome counts, wrong-target steps. Usage: python3 -I compare_steps.py DIR_A DIR_B [LABEL_A LABEL_B]"""
import json, os, sys
from collections import Counter
A, B = sys.argv[1], sys.argv[2]; la, lb = (sys.argv[3], sys.argv[4]) if len(sys.argv) > 4 else ("A", "B")
def load(d):
    steps = {r["call_id"]: r for r in map(json.loads, open(os.path.join(d, "steps.jsonl")))}
    ev = {}
    pe = os.path.join(d, "steps.eval.jsonl")
    if os.path.exists(pe):
        for r in map(json.loads, open(pe)): ev[r.get("call_id")] = r
    return steps, ev
sa, ea = load(A); sb, eb = load(B)
if ea: print("eval keys:", sorted(next(iter(ea.values())).keys()))
common = sorted(set(sa) & set(sb))
seq = lambda r: [a["routine"] for a in r.get("actions", [])]
diff_seq = sum(1 for c in common if seq(sa[c]) != seq(sb[c])); diff_out = sum(1 for c in common if sa[c].get("outcome_agent") != sb[c].get("outcome_agent"))
print(f"steps {la} {len(sa)} / {lb} {len(sb)}; common call_ids {len(common)}; only-{la} {len(set(sa)-set(sb))}, only-{lb} {len(set(sb)-set(sa))}")
print(f"of the common steps: different routine sequence {diff_seq}, different agent outcome {diff_out}")
for lab, s in ((la, sa), (lb, sb)):
    rc = Counter(a["routine"] for r in s.values() for a in r.get("actions", [])); oc = Counter(r.get("outcome_agent") for r in s.values())
    acted = sum(1 for r in s.values() if r.get("acted")); print(f"{lab}: routines {dict(sorted(rc.items()))}; outcomes {dict(sorted(oc.items(), key=lambda kv: str(kv[0])))}; acted steps {acted}")
def wrong(ev):
    key = next((k for k in ("target_right_before_act", "right_before_act", "wrong_target") if ev and k in next(iter(ev.values()))), None)
    if key is None: return None, None
    if key == "wrong_target": return key, sorted(c for c, r in ev.items() if r.get(key))
    return key, sorted(c for c, r in ev.items() if r.get(key) is False)
for lab, ev in ((la, ea), (lb, eb)):
    key, w = wrong(ev)
    if key is None: print(f"{lab}: no right-before-act field found in steps.eval.jsonl"); continue
    print(f"{lab}: wrong-target steps by '{key}': {len(w)}"); [print("   ", c, "| final outcome", (sa if lab == la else sb)[c].get("outcome_agent")) for c in w[:30]]
