"""Check 3 of the identity-doubt diagnosis (2026-10-02, exploratory; docs/capability-identity-cues.md): hypothesis verification on marked candidates.
For the doubt rows of sub-project D stage 1 (home estimates landing on another body, nowhere, or on a look-alike) and a seeded sample of right
estimates that raised a doubt, the state is re-rendered, the doubt's candidates (observe_measure.candidates: both home cameras' chosen and text-top
single-view centres) are projected into each home camera and marked with lettered white discs, and Molmo answers, per camera:
  which:  "Which marked object is the {prompt}?" (letter or none)
  vocab:  the same question with the task's object names listed (the planner knows the task vocabulary)
  yesno:  "Is the marked object the {prompt}?" with only that camera's chosen candidate marked (the verification of the current answer)
Letters are shuffled per row (seeded). Truth enters the evaluation fields only (the landing of the picked candidate). One Molmo client at a time.
Usage: pilot/run.sh python scripts/measure_marked_verify.py --scene scene2 --out ../outputs/pilot/marked_verify_scene2 [--own-sample 120] [--limit N] [--save-frames 16]"""
from __future__ import annotations
import argparse, json, os, re, sys, time, base64, io
import numpy as np, requests
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot import bootstrap
bootstrap.setup(os.environ.get("PILOT_GPU", "1"))
from PIL import Image, ImageDraw, ImageFont  # noqa: E402
from cap_pilot.scene import Scene  # noqa: E402
from cap_pilot.scenecfg import SCENES  # noqa: E402
from cap_pilot.layouts import load, load_specs  # noqa: E402
from cap_pilot.harness import Writer, perturb_layout  # noqa: E402
from cap_pilot.perception import capture, project, PerceptionUnavailable  # noqa: E402
from cap_pilot.grounding import MolmoClient, MOLMO_URL, MOLMO_MODEL  # noqa: E402
from cap_pilot.observe import AGREE_M  # noqa: E402
from cap_pilot.observe_measure import candidates, HOME_CAMS  # noqa: E402
from cap_pilot.observe_stats import kind_of  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "outputs", "pilot")
LETTERS = "ABCD"
SCALE = 2                     # the hybrid grounding's Molmo render: 1600 x 1024
RADIUS = 15                   # px of the marker disc on the 2x render (a can is ~120 px wide there)
OCCLUSION_M = 0.03            # a candidate whose projected pixel sees a surface more than this nearer than the candidate is occluded in that camera
TRUTH_TOL_M = 0.002           # the re-rendered state must reproduce the recorded truth within this
WHICH = ("Some objects in this image are marked with white circles containing the letters {letters}. Which marked object is the {prompt}? "
         "Answer with the letter only, or answer 'none' if none of the marked objects is the {prompt}.")
VOCAB = ("Some objects in this image are marked with white circles containing the letters {letters}. The objects on the table are grocery items from this list: {vocab}. "
         "Which marked object is the {prompt}? Answer with the letter only, or answer 'none' if none of the marked objects is the {prompt}.")
YESNO = "One object in this image is marked with a white circle containing the letter {letter}. Is the marked object the {prompt}? Answer yes or no."
DOUBT_KINDS = ("semantic", "lookalike", "nowhere")


def ask(molmo: MolmoClient, rgb: np.ndarray, text: str, max_tokens: int = 16) -> tuple:
    img = Image.fromarray(np.asarray(rgb, dtype=np.uint8)).convert("RGB"); buf = io.BytesIO(); img.save(buf, format="PNG")
    payload = {"model": molmo.model, "messages": [{"role": "user", "content": [{"type": "text", "text": text},
               {"type": "image_url", "image_url": {"url": "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("utf-8")}}]}],
               "max_tokens": max_tokens, "temperature": 0.0, "stop": ["<|endoftext|>"]}
    t0 = time.time()
    try:
        r = requests.post(molmo.url + "/chat/completions", json=payload, timeout=molmo.timeout)
    except requests.RequestException as e:
        raise PerceptionUnavailable(f"Molmo at {molmo.url}: {e}") from e
    text_out = ((r.json().get("choices") or [{}])[0].get("message") or {}).get("content") or "" if r.status_code == 200 else ""
    return text_out, time.time() - t0


def parse_letter(text: str, used: str) -> str:
    """The first standalone letter among `used`, else 'none' when the answer says so, else 'unparsed'."""
    m = re.search(r"\b([%s])\b" % used, text)
    if m:
        return m.group(1)
    return "none" if re.search(r"\bnone\b|\bneither\b|\bno marked\b", text, re.I) else "unparsed"


def parse_yesno(text: str) -> str:
    t = text.strip().lower()
    return "yes" if t.startswith("yes") else ("no" if t.startswith("no") else "unparsed")


def to_pixel(frame, p_world: np.ndarray) -> tuple:
    """Pixel of a world point in the frame, its depth along the camera axis, and the rendered depth at that pixel (None when outside the image)."""
    pc = (np.asarray(p_world, float) - np.asarray(frame.t, float)) @ np.asarray(frame.R_cv, float)
    if pc[2] <= 0.05:
        return None, float(pc[2]), None
    uv = project(pc[None, :], frame.K)[0]
    H, W = frame.depth.shape
    u, v = int(round(uv[0])), int(round(uv[1]))
    if not (0 <= u < W and 0 <= v < H):
        return None, float(pc[2]), None
    return (u, v), float(pc[2]), float(frame.depth[v, u])


def draw_markers(rgb: np.ndarray, marks: list, font) -> np.ndarray:
    img = Image.fromarray(np.asarray(rgb, dtype=np.uint8)).convert("RGB"); d = ImageDraw.Draw(img)
    for (u, v), letter in marks:
        d.ellipse([u - RADIUS, v - RADIUS, u + RADIUS, v + RADIUS], fill=(255, 255, 255), outline=(0, 0, 0), width=3)
        bb = d.textbbox((0, 0), letter, font=font); w, h = bb[2] - bb[0], bb[3] - bb[1]
        d.text((u - w / 2 - bb[0], v - h / 2 - bb[1]), letter, fill=(0, 0, 0), font=font)
    return np.asarray(img)


def verdict(letter: str, by_letter: dict, obj: str) -> str:
    if letter in ("none", "unparsed"):
        return letter
    land = by_letter[letter]["landing"]
    return "own" if land == obj else ("nowhere" if land == "<nowhere>" else "other")


def select_rows(rows: list, own_sample: int, seed: int = 0) -> list:
    """Every doubt-kind row, plus a seeded sample of the right estimates on which a doubt signal fired (the false alarms the agent would verify)."""
    keyed = sorted(rows, key=lambda r: (r["layout_id"], r["k"], r["obj"]))
    doubt = [r for r in keyed if kind_of(r["prompt"], r["obj"], r["conditions"]["H"]["landing"]) in DOUBT_KINDS]
    own = [r for r in keyed if kind_of(r["prompt"], r["obj"], r["conditions"]["H"]["landing"]) == "own" and r["trigger"]["primary"]]
    rng = np.random.default_rng(seed)
    pick = sorted(rng.choice(len(own), size=min(own_sample, len(own)), replace=False).tolist()) if own else []
    return doubt + [own[i] for i in pick]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", default="scene2", choices=sorted(SCENES)); ap.add_argument("--out", required=True)
    ap.add_argument("--own-sample", type=int, default=120); ap.add_argument("--limit", type=int, default=0); ap.add_argument("--save-frames", type=int, default=16)
    ap.add_argument("--molmo-url", default=MOLMO_URL); ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    path = os.path.join(a.out, "marked.jsonl")
    if os.path.exists(path) and os.path.getsize(path) > 0:
        raise SystemExit(f"{path} exists and is not empty; choose a fresh --out")
    os.makedirs(os.path.join(a.out, "frames"), exist_ok=True)
    src = os.path.join(OUT, f"observe_{a.scene}")
    meta_in = json.load(open(os.path.join(src, "meta.json")))
    with open(os.path.join(src, "observe.jsonl")) as f:
        rows = [r for r in (json.loads(l) for l in f if l.strip()) if not r.get("invalid")]
    sel = select_rows(rows, a.own_sample, a.seed)[: (a.limit or None)]
    molmo = MolmoClient(a.molmo_url)
    if not molmo.alive():
        raise PerceptionUnavailable(f"Molmo not reachable at {a.molmo_url}; pilot/serve_molmo.sh start")
    cfg = SCENES[a.scene]; load_specs(cfg); scene = Scene(config=cfg)
    vocab = ", ".join(sorted(set(meta_in["prompts"].values())))
    lays = {l.layout_id: l for l in load(os.path.join(meta_in["layouts_from"], "layouts.json"))}
    font = ImageFont.truetype("DejaVuSans-Bold.ttf", 24)
    json.dump({"scene": a.scene, "source": src, "n_selected": len(sel), "own_sample": a.own_sample, "seed": a.seed, "questions": {"which": WHICH, "vocab": VOCAB, "yesno": YESNO},
               "vocab": vocab, "scale": SCALE, "radius_px": RADIUS, "molmo": a.molmo_url, "molmo_model": molmo.model, "started": time.strftime("%Y-%m-%d %H:%M:%S")},
              open(os.path.join(a.out, "meta.json"), "w"), indent=1)
    w = Writer(path); t0 = time.time(); n_saved = 0; n_calls = 0; cur = None; frames = None
    try:
        for i, r in enumerate(sel):
            key = (r["layout_id"], r["k"])
            if key != cur:
                l = lays[r["layout_id"]]; poses, robot_q, _ = perturb_layout(l, r["k"], scene.home_q, cfg)
                chk = scene.set_layout(poses, robot_q=robot_q)
                if not chk.ok:
                    w.write({"layout_id": r["layout_id"], "k": r["k"], "obj": r["obj"], "scene": a.scene, "invalid": True, "message": chk.message}); continue
                frames = {c: capture(scene, c, meta_in["W"] * SCALE, meta_in["H"] * SCALE, seg=False) for c in HOME_CAMS}; cur = key
                truth_now = {n: p[0] for n, p in scene.world_state().poses.items() if n in cfg.movable}
            dev = max(float(np.hypot(*(np.asarray(truth_now[n][:2]) - np.asarray(xy)))) for n, xy in r["truth_xy"].items())
            obj, prompt = r["obj"], r["prompt"]; kind = kind_of(prompt, obj, r["conditions"]["H"]["landing"])
            cands = candidates(r["home"])
            rng = np.random.default_rng([a.seed, i]); letters = list(LETTERS[: len(cands)]); rng.shuffle(letters)
            by_letter = {L: {**c, "letter": L} for L, c in zip(letters, cands)}
            ob = r.get("observe"); ad = None if ob is None else ob.get("adoption")
            rec = {"layout_id": r["layout_id"], "parent_id": r["parent_id"], "k": r["k"], "obj": obj, "prompt": prompt, "scene": a.scene, "kind": kind, "h_landing": r["conditions"]["H"]["landing"],
                   "trigger": r["trigger"], "truth_deviation_m": dev, "n_cands": len(cands), "own_in_cands": any(c["landing"] == obj for c in cands),
                   "candidates": [by_letter[L] for L in sorted(by_letter)], "observe_reason": (None if ob is None else ob.get("reason")),
                   "observe_adopted_own": (None if ad is None or not ad.get("resolved") else ad["landing"] == obj), "cams": {}}
            if dev > TRUTH_TOL_M:
                rec["invalid"] = True; rec["message"] = f"re-rendered truth deviates {dev*1000:.1f} mm"; w.write(rec); continue
            for cam in HOME_CAMS:
                fr = frames[cam]; home = r["home"][cam]
                marks, proj = [], {}
                for L in sorted(by_letter):
                    uv, z, zr = to_pixel(fr, by_letter[L]["center"])
                    proj[L] = {"uv": uv, "occluded": (None if uv is None else bool(zr is not None and z - zr > OCCLUSION_M))}
                    if uv is not None:
                        marks.append((uv, L))
                crec = {"projection": proj, "h_cam_landing": (home.get("chosen_estimate") or {}).get("landing"), "which": None, "vocab": None, "yesno": None}
                used = "".join(L for _, L in marks)
                if len(marks) >= 2:
                    img = draw_markers(fr.rgb, marks, font)
                    if n_saved < a.save_frames and kind in DOUBT_KINDS:
                        Image.fromarray(img).save(os.path.join(a.out, "frames", f"{r['layout_id']}_k{r['k']}_{obj}_{cam}.png")); n_saved += 1
                    for form, q in (("which", WHICH), ("vocab", VOCAB)):
                        txt, dt = ask(molmo, img, q.format(letters=", ".join(used), prompt=prompt, vocab=vocab)); n_calls += 1
                        L = parse_letter(txt, used)
                        crec[form] = {"raw": txt, "latency_s": dt, "letter": L, "verdict": verdict(L, by_letter, obj), "landing": (by_letter[L]["landing"] if L in by_letter else None)}
                ce = home.get("chosen_estimate")
                if ce is not None:
                    c_xy = np.asarray(ce["center"], float)[:2]
                    near = [L for L in by_letter if np.linalg.norm(np.asarray(by_letter[L]["center"], float)[:2] - c_xy) < AGREE_M and proj[L]["uv"] is not None]
                    if near:
                        L = near[0]; img1 = draw_markers(fr.rgb, [(proj[L]["uv"], L)], font)
                        txt, dt = ask(molmo, img1, YESNO.format(letter=L, prompt=prompt)); n_calls += 1
                        crec["yesno"] = {"raw": txt, "latency_s": dt, "answer": parse_yesno(txt), "letter": L, "target_landing": by_letter[L]["landing"], "target_right": by_letter[L]["landing"] == obj}
                rec["cams"][cam] = crec
            w.write(rec)
            if (i + 1) % 10 == 0 or i + 1 == len(sel):
                print(f"[{time.time()-t0:7.1f}s {i+1}/{len(sel)}] calls={n_calls} {r['layout_id']} k={r['k']} {obj} {kind} n_cands={len(cands)} "
                      + " ".join(f"{c[:5]}:" + "/".join(str((rec['cams'][c].get(f) or {}).get('verdict') or (rec['cams'][c].get(f) or {}).get('answer')) for f in ("which", "vocab", "yesno")) for c in rec["cams"]), flush=True)
        print("done", a.out, "rows", len(sel), "calls", n_calls, f"{time.time()-t0:.0f}s")
    finally:
        w.close(); scene.close()


if __name__ == "__main__":
    main()
