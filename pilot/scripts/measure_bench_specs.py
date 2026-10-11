"""Bench plan Task 3: measure the dimensions of the ten LIBERO grocery objects and the basket from libero_object scenes and write
`cap_pilot/specs_libero_object.json` (the layout generator's spec table for the benchmark). Scenes are opened one base task at a time until
every body is covered; an object measured in two scenes must agree within 2 mm. Also prints the table top implied by the resting objects
against the pilot's TABLE_TOP constant (a mismatch would need a per-config table height before any planning on these scenes).
Usage: pilot/run.sh python scripts/measure_bench_specs.py --out cap_pilot/specs_libero_object.json"""
from __future__ import annotations
import argparse, datetime, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot import bootstrap
bootstrap.setup(os.environ.get("PILOT_GPU", "1"))
from cap_pilot.scene import Scene, TABLE_TOP  # noqa: E402
from cap_pilot.bench import libero_pro as LP  # noqa: E402
from scripts.measure_specs import specs_of  # noqa: E402

NEEDED = set(LP.PROMPT) | {LP.BASKET}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", required=True); ap.add_argument("--tol", type=float, default=0.002)
    a = ap.parse_args()
    cat = LP.Catalogue.load(("libero_object",))
    merged, provenance, implied = {}, {}, {}
    for task in cat.by(suite="libero_object"):
        if NEEDED <= set(merged):
            break
        s = Scene(config=LP.scene_config_for(task, require_specs=False))
        sp = specs_of(s)
        for n, o in s.objects.items():
            lo, _hi = s._aabb(n)
            implied.setdefault(n, []).append(float(lo[2]))                      # bottom of the resting object = table top
        s.close()
        for n, d in sp.items():
            if n in merged:
                dh = [abs(merged[n]["half_xy"][i] - d["half_xy"][i]) for i in (0, 1)] + [abs(merged[n]["height"] - d["height"])]
                if max(dh) > a.tol:
                    raise SystemExit(f"{n}: specs differ between scenes by {dh} (> {a.tol})")
            else:
                merged[n] = d; provenance[n] = task.task_name
    missing = NEEDED - set(merged)
    if missing:
        raise SystemExit(f"not covered by the base tasks: {sorted(missing)}")
    json.dump(dict(sorted(merged.items())), open(a.out, "w"), indent=1)
    bottoms = sorted((n, min(v), max(v)) for n, v in implied.items() if n != LP.BASKET)
    meta = {"written": datetime.datetime.now().isoformat(timespec="minutes"), "catalogue_hash": cat.hash(), "measured_in": provenance,
            "table_top_constant": TABLE_TOP, "object_bottom_z": {n: [lo, hi] for n, lo, hi in bottoms}}
    json.dump(meta, open(a.out.replace(".json", ".provenance.json"), "w"), indent=1)
    print(json.dumps({n: {"half_xy": [round(v, 4) for v in d["half_xy"]], "height": round(d["height"], 4)} for n, d in sorted(merged.items())}, indent=1))
    implied = float(sorted(lo for _n, lo, _hi in bottoms)[len(bottoms) // 2])
    verdict = "MISMATCH: these scenes need BenchScene.build (measured table_top)" if abs(implied - TABLE_TOP) > 0.005 else "matches"
    print("TABLE_TOP constant", TABLE_TOP, "| support surface implied by the resting objects", round(implied, 4), "|", verdict)


if __name__ == "__main__":
    main()
