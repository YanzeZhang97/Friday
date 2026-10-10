"""E-V1c middle: the detail behind the summary (side effects of executed opens, place_in failures by stage and hidden object,
close refusals and the objects named, relocation execution failures, open verdicts by truth opening, planner-named blockers
versus the corridor box, relocation destinations versus the outside strip). Usage: python3 -I analyze_ev1c_detail.py <ev1c states.jsonl> [<ev1b states.jsonl>]"""
import json, sys, statistics as st
from collections import Counter, defaultdict
CORR = (-0.20, 0.07, -0.23, 0.27); ROUT = (-0.40, -0.20, -0.12, 0.30)
def inbox(p, b): return b[0] <= p[0] <= b[1] and b[2] <= p[1] <= b[3]
def viol(v): return v["disp"] > 0.05 or v["tilt"] > 45 or v["off_table"]
def load(p): return [json.loads(l) for l in open(p)]
def kind(c):
    cid = c["record"]["call_id"]
    return "neighbor" if "relocn" in cid else "corridor" if "relocc" in cid else "sweep"
def detail(rows, label):
    print(f"== {label}: {len(rows)} states")
    # A. side effects of executed opens
    cls = Counter(); ex = []
    for r in rows:
        reloc = {c["obj"] for c in r["calls"] if c["skill"] == "relocate"}
        for c in r["calls"]:
            if c["skill"] != "open" or not c["record"]["success"]: continue
            for n, v in c["eval"]["side_effects"].items():
                if not viol(v): continue
                k = "hidden H" if n == r["layout"]["hidden"] else "target X" if n == r["layout"]["target"] else ("relocated earlier" if n in reloc else "untouched counter object")
                cls[k] += 1
                if k not in ("hidden H",): ex.append((r["state_id"], n, round(v["disp"], 3), round(v["tilt"], 1), v["off_table"]))
    print("A. executed-open side effects (disp > 5 cm, tilt > 45 deg or off the table), by object class:", dict(cls), "| non-content cases:", ex)
    topp = [(r["state_id"], c["skill"], c["record"]["toppled"]) for r in rows for c in r["calls"] if c["record"].get("toppled")]
    print("   toppled lists anywhere in the chain:", topp[:10], "n", len(topp))
    # B. place_in failures
    places = [(r, c) for r in rows for c in r["calls"] if c["skill"] == "place_in"]
    rest = st.median(c["eval"]["pos"][2] for r, c in places if c["record"]["success"] and not r["layout"]["hidden"])
    yc = st.median(c["eval"]["pos"][1] for r, c in places if c["record"]["success"] and not r["layout"]["hidden"])
    print(f"B. place_in: {len(places)} attempts; rest height (median z of successful empty-drawer placements) {rest:.4f}, y centre {yc:.3f}")
    byst = Counter((("H" if r["layout"]["hidden"] else "noH"), c["record"]["failure_stage"]) for r, c in places)
    print("   outcomes (H, stage):", dict(byst))
    rel = defaultdict(list)
    for r, c in places:
        if c["record"]["failure_stage"] != "release": continue
        p = c["eval"]["pos"]; d = c["record"]["stages"][-1]["detail"]
        flags = ("asc" if "ascended=True" in d else "") + ("/side" if "sidestep=True" in d else "") + ("/touch" if "touching=[True" in d else "")
        rel[("H:" + str(r["layout"]["hidden"])) if r["layout"]["hidden"] else "noH"].append((round(p[2] - rest, 3), round(p[1] - yc, 3), flags, c["eval"]["in_region"]))
    for k, v in rel.items():
        dz = [a for a, *_ in v]
        print(f"   release failures {k}: n {len(v)}; dz above rest: min {min(dz):.3f} median {st.median(dz):.3f} max {max(dz):.3f}; dy: {sorted(round(b,3) for _, b, *_ in v)}; flags {Counter(f for _,_,f,_ in v)}; in_region {Counter(i for *_, i in v)}")
    # H successes: dz
    okH = [round(c["eval"]["pos"][2] - rest, 3) for r, c in places if r["layout"]["hidden"] and c["record"]["success"]]
    print("   successful placements with H: dz above rest", sorted(okH), "| H objects in place states:", Counter(r["layout"]["hidden"] for r, c in places if r["layout"]["hidden"]))
    # H by object: pass / release fail
    hb = defaultdict(Counter)
    for r, c in places:
        if r["layout"]["hidden"]: hb[r["layout"]["hidden"]][c["record"]["failure_stage"] or "ok"] += 1
    print("   with H, by hidden object:", {k: dict(v) for k, v in hb.items()})
    # grasp_plan / transport_plan failures: nearest other object to X at place time, relocated or not
    for stg in ("grasp_plan", "transport_plan"):
        out = []
        for r, c in places:
            if c["record"]["failure_stage"] != stg: continue
            pp = c["record"]["pre_poses"]; x = pp[r["layout"]["target"]][0]
            reloc = {cc["obj"] for cc in r["calls"] if cc["skill"] == "relocate"}
            near = sorted(((round(((p[0][0]-x[0])**2 + (p[0][1]-x[1])**2) ** 0.5, 3), n) for n, p in pp.items() if n != r["layout"]["target"] and n != r["layout"]["hidden"]))[:1]
            nb = any(ch.get("step") == "relocate_neighbor" for ch in r["chain"])
            out.append((r["state_id"][-5:], near[0][0], near[0][1], "reloc" if near[0][1] in reloc else "orig", "nbr-rule" if nb else "", c["record"]["stages"][-1]["detail"][:60]))
        print(f"   {stg} failures: n {len(out)}; nearest-object distance median {st.median(o[1] for o in out) if out else None}; nearest relocated {sum(o[3]=='reloc' for o in out)}; neighbour rule fired {sum(bool(o[4]) for o in out)}")
        for o in out[:6]: print("      ", o)
    # C. close refusals
    print("C. close refusals:")
    for r in rows:
        for c in r["calls"]:
            if c["skill"] != "close" or c["record"]["success"]: continue
            det = c["record"]["stages"][0]["detail"]; named = c.get("close_blockers")
            # positions at close time: last place_in post_poses
            pl = [cc for cc in r["calls"] if cc["skill"] == "place_in"]
            poses = pl[-1]["record"]["post_poses"] if pl else {}
            relocs = {cc["obj"]: kind(cc) for cc in r["calls"] if cc["skill"] == "relocate"}
            info = [(n, [round(v, 3) for v in poses[n][0][:2]] if n in poses else None, relocs.get(n, "orig"), "in-corridor" if n in poses and inbox(poses[n][0], CORR) else "outside") for n in (named or [])]
            print("   ", r["state_id"][-5:], "H" if r["layout"]["hidden"] else "", "named", info, "|", det[:90])
    # D. relocation execution failures
    print("D. relocation execution failures:")
    for r in rows:
        for c in r["calls"]:
            if c["skill"] == "relocate" and not c["record"]["success"]:
                print("   ", r["state_id"][-5:], kind(c), c["obj"], c["record"]["failure_stage"], c["record"]["stages"][-1]["detail"][:100], "| chain stop:", r["eval"]["stop"])
    # E. open verdicts by truth opening
    qa = []; vb = Counter()
    for r in rows:
        for c in r["calls"]:
            if c["skill"] == "open" and c["record"]["success"]:
                q = c["eval"]["q_truth_after"]; qa.append(q); band = abs(q + 0.14) <= 0.01
                vb[(c.get("verdict"), "in band" if band else "beyond band")] += 1
    print(f"E. executed opens n {len(qa)}: truth opening min {min(qa):.4f} median {st.median(qa):.4f} max {max(qa):.4f}; verdict x band:", dict(vb))
    # F. first refusals: corridor objects, chosen in box?
    nco = Counter(); chosen_in = Counter(); named_sz = Counter()
    for r in rows:
        for ch in r["chain"]:
            if ch.get("step") == "open_plan_failed":
                nco[len(ch["corridor_objects"])] += 1; named_sz[len(ch["blockers_named"])] += 1
                chosen_in["chosen in corridor box" if ch["chosen"] in ch["corridor_objects"] else "chosen outside box"] += 1
    print("F. open refusals: corridor-box objects per refusal", dict(sorted(nco.items())), "| planner-named objects per refusal", dict(sorted(named_sz.items())), "|", dict(chosen_in))
    # G. relocation destinations vs the outside strip; objects moved twice
    dest_in = Counter(); twice = 0
    for r in rows:
        objs = Counter()
        for c in r["calls"]:
            if c["skill"] == "relocate":
                dest_in[(kind(c), "in R_out" if inbox(c["dest"], ROUT) else "elsewhere")] += 1; objs[c["obj"]] += 1
        twice += sum(v > 1 for v in objs.values())
    print("G. relocation destinations:", dict(dest_in), "| objects relocated twice in one state:", twice)
    # H. whole-chain side-effect violations; timing
    print("H. states with side_effect_violation:", sum(r["eval"]["side_effect_violation"] for r in rows), "| wall per state mean", round(st.mean(r["wall"] for r in rows), 1), "s; total", round(sum(r["wall"] for r in rows)), "s; sim s mean", round(st.mean(r["sim_seconds"] for r in rows), 1))
if __name__ == "__main__":
    detail(load(sys.argv[1]), "E-V1c")
    if len(sys.argv) > 2:
        rows = load(sys.argv[2]); print()
        places = [(r, c) for r in rows for c in r["calls"] if c["skill"] == "place_in"]
        print("== E-V1b middle place_in outcomes (H, stage):", dict(Counter((("H" if r["layout"]["hidden"] else "noH"), c["record"]["failure_stage"]) for r, c in places)))
        print("   close refusals named? (E-V1b has no bookkeeping):", sum(1 for r in rows for c in r["calls"] if c["skill"] == "close" and not c["record"]["success"]))
