"""Section 1 of the v1.2 results document, from the rows (read-only): per run the arm, configuration, counts (states, episodes, steps, executed attempts),
start time, wall seconds (the log's last progress line), the log's end line and whether a Traceback appears. Usage: python3 -I rows_v12.py [outputs/pilot] [prefix]"""
import json, os, re, sys
BASE = sys.argv[1] if len(sys.argv) > 1 else "outputs/pilot"; PREFIX = sys.argv[2] if len(sys.argv) > 2 else "agent12"
ARMS = ("Full", "Fullrep", "Fullforced", "B1", "Frozenall", "Commission", "noT", "noE", "A0", "neverask", "alwaysask", "askcontest", "oracleid")
PROG = re.compile(r"\[\s*([\d.]+)s total,")


def rows(p):
    return [json.loads(l) for l in open(p) if l.strip()] if os.path.exists(p) else []


out, lines = [], ["| scene | arm | k | ask cost (s) | policy | memory off / freeze / learn | store init | plan choice | recovery | states | episodes (plan rows) | steps | executed attempts | started (`meta.json`) | wall (s) | per state (s, derived) | log end | traceback |",
                  "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
for scene in ("scene2", "scene1"):
    for arm in ARMS:
        d = os.path.join(BASE, f"{PREFIX}_{scene}_{arm}"); log = d + ".log"
        if not os.path.isdir(d):
            lines.append(f"| {scene[-1]} | {arm} | - | - | - | - | - | - | - | **no directory** | | | | | | | | |"); continue
        meta = json.load(open(os.path.join(d, "meta.json"))) if os.path.exists(os.path.join(d, "meta.json")) else {}
        pe = rows(os.path.join(d, "plans.eval.jsonl")); st = rows(os.path.join(d, "steps.jsonl")); ce = rows(os.path.join(d, "calls.eval.jsonl"))
        states = len({(r["layout_id"], r["k"]) for r in pe}); wall = None; end = ""; tb = False
        if os.path.exists(log):
            txt = open(log, errors="replace").read(); tb = "Traceback" in txt
            m = PROG.findall(txt); wall = float(m[-1]) if m else None
            tail = [l for l in txt.strip().splitlines() if l.strip()]; end = tail[-1][:60] if tail else ""
        mem = meta.get("memory") or {}
        rec = {"scene": scene, "arm": arm, "k": meta.get("perturbations"), "ask_cost": meta.get("ask_cost"), "policy": meta.get("policy"), "memory": mem, "store_init": meta.get("store_init"), "table_read_only": meta.get("table_read_only"),
               "plan_choice": meta.get("plan_choice"), "recovery": meta.get("recovery"), "states": states, "episodes": len(pe), "steps": len(st), "attempts": len(ce), "started": meta.get("started"), "wall_s": wall,
               "per_state_s": (round(wall / states, 1) if wall and states else None), "log_end": end, "traceback": tb, "camera_set": meta.get("camera_set"), "stamps_read_rule": meta.get("stamps_read_rule"), "version": meta.get("version")}
        out.append(rec)
        lines.append(f"| {scene[-1]} | {arm} | {rec['k']} | {rec['ask_cost']} | {rec['policy']} | {','.join(mem.get('off', [])) or '-'} / {mem.get('freeze')} / {mem.get('learn')} | {'v1.1 B2' if rec['store_init'] else 'fresh'}"
                     f"{' (read-only)' if rec['table_read_only'] else ''} | {rec['plan_choice']} | {rec['recovery']} | {states} | {len(pe)} | {len(st)} | {len(ce)} | {rec['started']} | {'' if wall is None else int(wall)} | {rec['per_state_s'] or ''} | `{end}` | {'**yes**' if tb else 'no'} |")
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "rows_v12.json"), "w"), indent=1)
print("\n".join(lines))
