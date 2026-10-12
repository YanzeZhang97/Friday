"""Re-run the home-view grounding of the example state (standard-2026-027B k=2) with the live SAM3 and Molmo2 servers, to draw the real masks and
points (grounding_figure_027B2.py --live <dir>). NOT to be run while a chain uses the servers (one Molmo client at a time; the chain's wall time is a
metric): after the LIBERO-Pro benchmark ends, and after telling the user (servers = GPU use). The scene itself renders on the CPU (osmesa).
Writes <out>/grounding_live.json and the instance masks as PNGs (upsampled to 1600x1024). The servers are not deterministic: the votes may differ
from the run's recorded ones, and the figure says which source it shows.
Run:  pilot/run.sh python <this file> [--out <dir>] [--sam3-url URL] [--molmo-url URL] [--top 5]"""
import os, sys, json, time
os.environ["MUJOCO_GL"] = "osmesa"; os.environ["PYOPENGL_PLATFORM"] = "osmesa"; os.environ["CUDA_VISIBLE_DEVICES"] = ""
import numpy as np
from cap_pilot import bootstrap  # noqa: F401
from cap_pilot.scene import Scene
from cap_pilot.scenecfg import SCENES
from cap_pilot.layouts import load, load_specs
from cap_pilot.harness import perturb_layout
from cap_pilot.perception import capture, Sam3Client, PerceptionUnavailable
from cap_pilot.grounding import MolmoClient, MOLMO_URL, HybridGrounder
from cap_pilot.grounding_measure import Memo
from cap_pilot.observe import AGREE_M
from PIL import Image

ROOT = "/data/home/yanzezhang/Documents/RoboticAgent/Friday"
LAYOUT, K = "standard-2026-027B", 2
CAMS = ("agentview", "robot0_eye_in_hand")
WIT = {"agentview": "home camera", "robot0_eye_in_hand": "wrist camera"}
PROMPTS = ("cream cheese box", "alphabet soup", "tomato sauce")


def arg(name, default):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


def main():
    out = arg("--out", f"{ROOT}/outputs/pilot/example_027B2_video/grounding_live"); top_n = int(arg("--top", 5))
    sam3 = Sam3Client(arg("--sam3-url", "http://127.0.0.1:8114")); molmo = MolmoClient(arg("--molmo-url", MOLMO_URL))
    if not sam3.alive():
        raise PerceptionUnavailable("SAM3 not reachable")
    if not molmo.alive():
        raise PerceptionUnavailable("Molmo not reachable")
    if os.path.exists(f"{out}/grounding_live.json"):
        raise SystemExit(f"refusing to overwrite {out}")
    os.makedirs(out, exist_ok=True)
    cfg = SCENES["scene1"]; load_specs(cfg); scene = Scene(config=cfg)
    l = [x for x in load(f"{ROOT}/outputs/pilot/transfer_v2/layouts.json") if x.layout_id == LAYOUT][0]
    poses, robot_q, _ = perturb_layout(l, K, scene.home_q, cfg); assert scene.set_layout(poses, robot_q=robot_q).ok
    memo = Memo(sam3, molmo); hybrid = HybridGrounder(memo, memo, scale=2)
    frames = {c: capture(scene, c, 800, 512, seg=False) for c in CAMS}; frames_hi = {c: capture(scene, c, 1600, 1024, seg=False) for c in CAMS}
    for c in CAMS:
        Image.fromarray(frames_hi[c].rgb).save(f"{out}/frame_hi_{c}.png")
    meta = {"layout_id": LAYOUT, "k": K, "molmo_model": molmo.model, "time": time.strftime("%F %T"), "cells": {}, "outcome": {}}
    chosen_xy = {}
    for p in PROMPTS:
        for c in CAMS:
            ch = hybrid.ground_camera(frames[c], frames_hi[c], p, c); info = ch.info
            insts = []
            keep = list(range(min(top_n, len(ch.text))))
            if info.instance_index is not None and info.instance_index not in keep and info.used == "point_instance":
                keep.append(info.instance_index)
            for rank in keep:
                r = ch.text[rank]; m = np.asarray(r["mask"], bool)
                fn = f"mask_{c}_{p.replace(' ', '-')}_{rank}.png"
                Image.fromarray((np.kron(m, np.ones((2, 2), bool)) * 255).astype(np.uint8)).save(f"{out}/{fn}")
                insts.append({"rank": rank, "score": float(r["score"]), "mask_file": fn, "px": int(m.sum()), "chosen": bool(info.used == "point_instance" and rank == info.instance_index)})
            if ch.mask is not None and not any(i["chosen"] for i in insts):                     # the chosen mask came from a point prompt or the text fallback
                m = np.asarray(ch.mask, bool); fn = f"mask_{c}_{p.replace(' ', '-')}_chosen.png"
                Image.fromarray((np.kron(m, np.ones((2, 2), bool)) * 255).astype(np.uint8)).save(f"{out}/{fn}")
                insts.append({"rank": None, "score": float(ch.score), "mask_file": fn, "px": int(m.sum()), "chosen": True})
            if ch.mask is not None and np.asarray(ch.mask, bool).any():
                pts = frames[c].points_world()[np.asarray(ch.mask, bool).ravel()]; chosen_xy[(c, p)] = pts[:, :2].mean(0)
            meta["cells"][f"{c}|{p}"] = {"used": info.used, "flag": info.flag, "instance_index": info.instance_index, "n_instances": info.n_instances,
                                        "point": info.point, "point_hi": info.point_hi, "raw": info.raw, "latency_s": info.latency_s, "instances": insts}
            print(f"{c:18s} {p:18s} used={info.used:15s} flag={info.flag} point_hi={info.point_hi} instances={info.n_instances} chosen_rank={info.instance_index}", flush=True)
        votes = {WIT[c]: (str(next((i["rank"] for i in meta["cells"][f"{c}|{p}"]["instances"] if i["chosen"]), "?"))) for c in CAMS if any(i["chosen"] for i in meta["cells"][f"{c}|{p}"]["instances"])}
        a, b = chosen_xy.get(("agentview", p)), chosen_xy.get(("robot0_eye_in_hand", p))
        agree = (a is not None and b is not None and float(np.linalg.norm(a - b)) < AGREE_M)
        meta["outcome"][p] = {"votes": votes, "excluded": [], "n_candidates": (1 if agree else sum(x is not None for x in (a, b))),
                              "status": ("confirmed" if agree else ("contested" if (a is not None and b is not None) else "unverified")),
                              "note": "status here = do the two cameras' chosen masks land within AGREE_M of each other (no memory, no exemplar in this re-run)"}
    json.dump(meta, open(f"{out}/grounding_live.json", "w"), indent=1); print("saved", f"{out}/grounding_live.json")
    scene.close()


if __name__ == "__main__":
    main()
