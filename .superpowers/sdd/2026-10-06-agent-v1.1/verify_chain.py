"""Chain-end check (v1.1 workspace, read-only): every run in outputs/pilot/agent11_runs.json has meta.json hashes equal to the frozen pre-declaration's
table, module version 37a2cc7b249f, yesno_weight 0.0, the expected ask cost, and a log ending "done ... invalid states 0" at the full state count.
Usage: python3 -I verify_chain.py"""
import json, os, re, sys
R = "/data/home/yanzezhang/Documents/RoboticAgent/Friday"
pre = open(os.path.join(R, "docs/capability-agent-v11-predeclaration.md"), encoding="utf-8").read().splitlines()
table = json.loads("\n".join(pre[106:137]))            # the ```json block, lines 107-137 of the frozen document
runs = json.load(open(os.path.join(R, "outputs/pilot/agent11_runs.json")))
items = []
for scene in ("scene2", "scene1"):
    for arm, p in runs[scene].items(): items.append((scene, arm, p, 30))
    for cost, p in runs["ask_sweep"][scene].items(): items.append((scene, "ask" + cost, p, int(cost)))
ok_all = True
print("table entries:", len(table), "| runs:", len(items))
for scene, arm, p, cost in items:
    d = os.path.normpath(os.path.join(R, "pilot", p)); m = json.load(open(os.path.join(d, "meta.json")))
    hashes_ok = m.get("code") == table; ver_ok = m.get("version") == "37a2cc7b249f"
    yw = m.get("yesno_weight"); ac = m.get("ask_cost")
    log = open(d + ".log", encoding="utf-8", errors="replace").read().splitlines()
    done = [l for l in log if l.startswith("done ")]; prog = [l for l in log if re.match(r"^\[ *[0-9.]+s total", l)]
    mm = re.search(r";\s*(\d+)/(\d+)\]", prog[-1]) if prog else None
    full = bool(mm and mm.group(1) == mm.group(2)); inv = bool(done and done[-1].endswith("invalid states 0"))
    ok = hashes_ok and ver_ok and yw == 0.0 and ac == cost and full and inv; ok_all &= ok
    print(f"{scene:6s} {arm:14s} version={m.get('version')} hashes={'equal' if hashes_ok else 'DIFFER'} yesno={yw} ask_cost={ac} states={mm.group(1) + '/' + mm.group(2) if mm else '?'} done={'yes' if inv else 'NO'} -> {'ok' if ok else 'CHECK'}")
    if not hashes_ok:
        for k in sorted(set(table) | set(m.get("code", {}))):
            if table.get(k) != m.get("code", {}).get(k): print("    ", k, table.get(k), "vs", m.get("code", {}).get(k))
print("ALL OK" if ok_all else "SOME CHECKS FAILED")
sys.exit(0 if ok_all else 1)
