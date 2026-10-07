"""One sequential online-learning run of the amodal corrector over the pilot states (design Section 7).
Usage: pilot/run.sh python scripts/run_online.py --layouts-from ../outputs/pilot/transfer_v2 --out ../outputs/pilot/o_binned_s0 --condition binned --order-seed 0"""
from __future__ import annotations
import argparse, json, os, shutil, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot import bootstrap
bootstrap.setup(os.environ.get("PILOT_GPU", "1"))
from cap_pilot.harness import Harness  # noqa: E402
from cap_pilot.layouts import load  # noqa: E402
from cap_pilot.amodal import AmodalCorrector  # noqa: E402
from cap_pilot.scenecfg import SCENES  # noqa: E402
from cap_pilot.grounding import GROUNDINGS, MOLMO_URL  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
CONDITIONS = {"none": None, "priv": None, "binned": ("binned", "contact"), "global": ("global", "contact"), "param": ("param", "contact"), "bandit": ("binned", "binary")}


def k_summary(corrector) -> str:
    if corrector is None:
        return ""
    if corrector.structure == "param":
        a_, b_ = corrector._param_fit(); return f" line a={a_:.3f} b={b_:.3f}" + (" (frozen)" if corrector.frozen else "")
    if corrector.signal == "contact":
        return " k=" + json.dumps({"|".join(kk): round(float(np.median([o for o, _ in v])), 3) for kk, v in corrector.obs.items()}) + (" (frozen)" if corrector.frozen else "")
    return " arm=" + json.dumps({"|".join(kk): float(corrector.arms[int(np.argmax(a / (a + corrector.beta[kk])))]) for kk, a in corrector.alpha.items()})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--layouts-from", default=None, help="reuse layouts.json/splits.json of a previous run"); ap.add_argument("--layouts", default=None, help="an explicit layouts.json")
    ap.add_argument("--out", required=True)
    ap.add_argument("--scene", default="scene1", choices=sorted(SCENES)); ap.add_argument("--init-state", default=None, help="corrector_state.json to start from")
    ap.add_argument("--frozen", action="store_true", help="never update the corrector"); ap.add_argument("--targets", default=None, help="comma list: keep only layouts with these targets")
    ap.add_argument("--condition", required=True, choices=sorted(CONDITIONS)); ap.add_argument("--order-seed", type=int, default=0)
    ap.add_argument("--perturbations", type=int, default=3); ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--contact-close", type=int, default=60); ap.add_argument("--video-every", type=int, default=0)
    ap.add_argument("--bias-json", default=os.path.join(HERE, "..", "..", "outputs", "pilot", "perception_a", "bias.json"))
    ap.add_argument("--sam3-url", default="http://127.0.0.1:8114")
    ap.add_argument("--grounding", default="text", choices=GROUNDINGS, help="text (SAM3 text prompt) or a Molmo point-prompt variant"); ap.add_argument("--molmo-url", default=MOLMO_URL)
    a = ap.parse_args()
    assert (a.layouts_from is None) != (a.layouts is None), "give exactly one of --layouts-from and --layouts"
    out = os.path.abspath(a.out); os.makedirs(out, exist_ok=True)
    if a.layouts_from:
        src = os.path.abspath(a.layouts_from)
        shutil.copy(os.path.join(src, "layouts.json"), os.path.join(out, "layouts.json"))
        sp = os.path.join(src, "splits_stratified.json") if os.path.exists(os.path.join(src, "splits_stratified.json")) else os.path.join(src, "splits.json")
        shutil.copy(sp, os.path.join(out, "splits.json"))
        if os.path.exists(os.path.join(src, "band_relabel.json")):
            shutil.copy(os.path.join(src, "band_relabel.json"), os.path.join(out, "band_relabel.json"))
    else:
        shutil.copy(os.path.abspath(a.layouts), os.path.join(out, "layouts.json"))
        sp = os.path.join(os.path.dirname(os.path.abspath(a.layouts)), "splits.json")
        if os.path.exists(sp):
            shutil.copy(sp, os.path.join(out, "splits.json"))
    lays = load(os.path.join(out, "layouts.json"))
    targets = set(a.targets.split(",")) if a.targets else None
    jobs = [(l, k) for l in lays if targets is None or l.target in targets for k in range(a.perturbations)]
    order = np.random.default_rng(a.order_seed).permutation(len(jobs))
    jobs = [jobs[i] for i in order][: (a.limit or None)]
    json.dump([{"state_index": i, "layout_id": l.layout_id, "k": k} for i, (l, k) in enumerate(jobs)], open(os.path.join(out, "order.json"), "w"), indent=1)
    spec = CONDITIONS[a.condition]
    if a.init_state:
        corrector = AmodalCorrector.load(json.load(open(a.init_state)))
        corrector.frozen = bool(a.frozen)
    else:
        corrector = None if spec is None else AmodalCorrector(spec[0], spec[1], seed=a.order_seed)
    bias = json.load(open(a.bias_json)) if a.condition == "priv" else None
    h = Harness(out, video_every=a.video_every, perception="sam3", corrector=corrector, bias_xy=bias, contact_close_steps=a.contact_close, sam3_url=a.sam3_url, scene=a.scene,
                grounding=a.grounding, molmo_url=a.molmo_url)
    json.dump({"condition": a.condition, "order_seed": a.order_seed, "n_states": len(jobs), "contact_close": a.contact_close, "bias_json": (os.path.abspath(a.bias_json) if bias else None),
               "scene": a.scene, "init_state": (os.path.abspath(a.init_state) if a.init_state else None), "frozen": bool(a.frozen), "targets": (sorted(targets) if targets else None),
               "grounding": a.grounding, "molmo_url": (a.molmo_url if a.grounding != "text" else None)},
              open(os.path.join(out, "run.json"), "w"), indent=1)
    t0 = time.time()
    for i, (l, k) in enumerate(jobs):
        h.state_index = i
        recs = h.run_layout(l, k)
        print(f"[{a.condition} s{a.order_seed} {a.grounding} {time.time()-t0:7.1f}s {i+1}/{len(jobs)}] {l.layout_id} k={k}: " +
              ", ".join(f"{r.get('plan')}={'OK' if r.get('success') else 'x:' + str(r.get('failure_stage'))}" for r in recs) + k_summary(corrector), flush=True)
    h.close()
    print("run done", a.condition, a.order_seed)


if __name__ == "__main__":
    main()
