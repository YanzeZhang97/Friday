"""Run T-X2 (docs/capability-tx2-predeclaration.md) over a scene's layouts x perturbations on the CPU.
Usage: pilot/run.sh python scripts/run_tx2.py --scene scene1 --layouts-from ../outputs/pilot/transfer_v2 --out ../outputs/pilot/tx2_scene1 [--perturbations 3] [--max-eligible N] [--limit N]
Refuses a non-empty --out. Writes states.jsonl (one record per state) and meta.json (module hashes, the pre-declaration's sha1)."""
from __future__ import annotations
import argparse, hashlib, json, os, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot import bootstrap
bootstrap.setup(os.environ.get("PILOT_GPU", "1"))
from cap_pilot.scene import Scene  # noqa: E402
from cap_pilot.scenecfg import SCENES  # noqa: E402
from cap_pilot.layouts import load, load_specs  # noqa: E402
from cap_pilot.kinematics import Kin  # noqa: E402
from cap_pilot.collision import KinematicWorld  # noqa: E402
from cap_pilot.planner import Planner  # noqa: E402
from cap_pilot.primitive import Primitive, PrimitiveParams  # noqa: E402
from cap_pilot.predicates import PredicateEvaluator  # noqa: E402
from cap_pilot import tx2  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PINNED = ("scene.py", "kinematics.py", "collision.py", "planner.py", "harness.py", "primitive.py", "predicates.py", "geometry2d.py", "scenecfg.py", "layouts.py", "tx2.py")


def _hash(path):
    return hashlib.sha1(open(path, "rb").read()).hexdigest()[:12]


def _default(o):
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (np.floating, np.integer, np.bool_)):
        return o.item()
    raise TypeError(str(type(o)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", default="scene1", choices=sorted(SCENES)); ap.add_argument("--layouts-from", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--perturbations", type=int, default=3); ap.add_argument("--limit", type=int, default=0); ap.add_argument("--max-eligible", type=int, default=0)
    a = ap.parse_args()
    out = os.path.abspath(a.out)
    if os.path.exists(out) and (not os.path.isdir(out) or os.listdir(out)):
        raise SystemExit(f"{out} exists and is not an empty directory; choose a fresh --out")
    os.makedirs(out, exist_ok=True)
    cfg = SCENES[a.scene]; load_specs(cfg)
    scene = Scene(config=cfg); kin = Kin(scene.base_pos); world = KinematicWorld(scene, kin); planner = Planner(kin, world)
    prim = Primitive(scene, kin, world, planner, PrimitiveParams(contact_close_steps=60)); pe = PredicateEvaluator(scene, kin, prim)
    lays = load(os.path.join(a.layouts_from, "layouts.json"))
    jobs = [(l, k) for l in lays for k in range(a.perturbations)]
    if a.limit:
        jobs = jobs[: a.limit]
    pre = os.path.join(HERE, "..", "..", "docs", "capability-tx2-predeclaration.md")
    meta = {"scene": a.scene, "layouts_from": os.path.abspath(a.layouts_from), "n_states": len(jobs), "perturbations": a.perturbations, "max_eligible": a.max_eligible,
            "started": time.strftime("%Y-%m-%d %H:%M:%S"), "code": {f: _hash(os.path.join(HERE, "..", "cap_pilot", f)) for f in PINNED}, "scripts/run_tx2.py": _hash(os.path.abspath(__file__)),
            "predeclaration_sha1": _hash(pre) if os.path.exists(pre) else None, "constants": dict(N_SAMPLES=tx2.N_SAMPLES, MAX_DRAWS=tx2.MAX_DRAWS, BASKET_MARGIN=tx2.BASKET_MARGIN, FOOT_MARGIN=tx2.FOOT_MARGIN, REGION_HALF=tx2.REGION_HALF, BASE_X_OFFSET=tx2.BASE_X_OFFSET)}
    json.dump(meta, open(os.path.join(out, "meta.json"), "w"), indent=1)
    t0 = time.time(); n_elig = 0; n_invalid = 0
    with open(os.path.join(out, "states.jsonl"), "a") as f:
        for i, (l, k) in enumerate(jobs):
            rec = tx2.analyse_state(scene, prim, pe, cfg, l, k, i)
            f.write(json.dumps(rec, default=_default) + "\n"); f.flush()
            n_elig += int(bool(rec.get("eligible"))); n_invalid += int(bool(rec.get("invalid")))
            if (i + 1) % 10 == 0 or rec.get("eligible"):
                print(f"[{i+1}/{len(jobs)}] {time.time()-t0:.0f}s eligible so far {n_elig}; last: {l.layout_id} k={k} {'eligible' if rec.get('eligible') else rec.get('why', rec.get('message', '?'))} rollouts {rec.get('n_rollouts')} wall {rec.get('wall', 0):.1f}s", flush=True)
            if a.max_eligible and n_elig >= a.max_eligible:
                print(f"stopping after {n_elig} eligible states (smoke)", flush=True); break
    print(f"done: {min(i+1, len(jobs))} states in {time.time()-t0:.0f}s; eligible {n_elig}; invalid {n_invalid}", flush=True)
    scene.close()


if __name__ == "__main__":
    main()
