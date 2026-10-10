"""Marked questions to Molmo (spec Sections 3.4, 3.6, 3.8): candidates projected into a frame, lettered white discs, the vocab 'which' form and the yes/no
form, parsers. Moved from scripts/measure_marked_verify.py (check 3 of the identity-cues spike) so the agent and the spike share one definition."""
from __future__ import annotations
import base64, io, re, time, zlib
import numpy as np, requests
from PIL import Image, ImageDraw, ImageFont
from cap_pilot.perception import project, PerceptionUnavailable

LETTERS = "ABCD"
SCALE = 2                     # the hybrid grounding's Molmo render: 1600 x 1024
RADIUS = 15                   # px of the marker disc on the 2x render (a can is ~120 px wide there)
OCCLUSION_M = 0.03            # a candidate whose projected pixel sees a surface more than this nearer than the candidate is occluded in that camera
WHICH = ("Some objects in this image are marked with white circles containing the letters {letters}. Which marked object is the {prompt}? "
         "Answer with the letter only, or answer 'none' if none of the marked objects is the {prompt}.")
VOCAB = ("Some objects in this image are marked with white circles containing the letters {letters}. The objects on the table are grocery items from this list: {vocab}. "
         "Which marked object is the {prompt}? Answer with the letter only, or answer 'none' if none of the marked objects is the {prompt}.")
YESNO = "One object in this image is marked with a white circle containing the letter {letter}. Is the marked object the {prompt}? Answer yes or no."
_FONT = None


def stable_seed(*parts) -> int:
    """primitive.stable_seed's formula, repeated here so this module does not import the simulator stack."""
    return zlib.crc32("|".join(str(p) for p in parts).encode()) & 0x7FFFFFFF


def shuffled_letters(n: int, *seed_parts) -> list:
    letters = list(LETTERS[:n])
    np.random.default_rng(stable_seed(*seed_parts)).shuffle(letters)
    return letters


def _font():
    global _FONT
    if _FONT is None:
        try:
            _FONT = ImageFont.truetype("DejaVuSans-Bold.ttf", 24)
        except OSError:
            _FONT = ImageFont.load_default()
    return _FONT


def to_pixel(frame, p_world) -> tuple:
    """Pixel of a world point in the frame, its depth along the camera axis, and the rendered depth at that pixel (None outside the image or behind the camera)."""
    pc = (np.asarray(p_world, float) - np.asarray(frame.t, float)) @ np.asarray(frame.R_cv, float)
    if pc[2] <= 0.05:
        return None, float(pc[2]), None
    uv = project(pc[None, :], frame.K)[0]
    H, W = frame.depth.shape
    u, v = int(round(uv[0])), int(round(uv[1]))
    if not (0 <= u < W and 0 <= v < H):
        return None, float(pc[2]), None
    return (u, v), float(pc[2]), float(frame.depth[v, u])


def visible(frame, p_world) -> dict:
    uv, z, zr = to_pixel(frame, p_world)
    occluded = bool(uv is not None and zr is not None and z - zr > OCCLUSION_M)
    return {"uv": uv, "visible": bool(uv is not None and not occluded), "occluded": occluded, "z": z}


def draw_markers(rgb: np.ndarray, marks: list, font=None) -> np.ndarray:
    img = Image.fromarray(np.asarray(rgb, dtype=np.uint8)).convert("RGB"); d = ImageDraw.Draw(img); font = font or _font()
    for (u, v), letter in marks:
        d.ellipse([u - RADIUS, v - RADIUS, u + RADIUS, v + RADIUS], fill=(255, 255, 255), outline=(0, 0, 0), width=3)
        bb = d.textbbox((0, 0), letter, font=font); w, h = bb[2] - bb[0], bb[3] - bb[1]
        d.text((u - w / 2 - bb[0], v - h / 2 - bb[1]), letter, fill=(0, 0, 0), font=font)
    return np.asarray(img)


def chat_payload(model: str, rgb: np.ndarray, text: str, max_tokens: int = 16) -> dict:
    """The marked checks' and the yes/no form's request on the vLLM OpenAI endpoint (v1.1's `ask` payload, unchanged): the text first, then the PNG, greedy."""
    img = Image.fromarray(np.asarray(rgb, dtype=np.uint8)).convert("RGB"); buf = io.BytesIO(); img.save(buf, format="PNG")
    return {"model": model, "messages": [{"role": "user", "content": [{"type": "text", "text": text},
            {"type": "image_url", "image_url": {"url": "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("utf-8")}}]}],
            "max_tokens": max_tokens, "temperature": 0.0, "stop": ["<|endoftext|>"]}


def ask(molmo, rgb: np.ndarray, text: str, max_tokens: int = 16) -> tuple:
    payload = chat_payload(molmo.model, rgb, text, max_tokens)
    t0 = time.time()
    transport = getattr(molmo, "transport", None)                          # cap_pilot.replay when the run records or replays; None = live (v1.1's path)
    try:
        if transport is not None:
            status, body = transport.post(molmo.url + "/chat/completions", payload, molmo.timeout)
        else:
            r = requests.post(molmo.url + "/chat/completions", json=payload, timeout=molmo.timeout)
            status, body = r.status_code, (r.json() if r.status_code == 200 else None)
    except requests.RequestException as e:
        raise PerceptionUnavailable(f"Molmo at {molmo.url}: {e}") from e
    out = ((body.get("choices") or [{}])[0].get("message") or {}).get("content") or "" if status == 200 else ""
    return out, time.time() - t0


def parse_letter(text: str, used: str) -> str:
    m = re.search(r"\b([%s])\b" % used, text)
    if m:
        return m.group(1)
    return "none" if re.search(r"\bnone\b|\bneither\b|\bno marked\b", text, re.I) else "unparsed"


def parse_yesno(text: str) -> str:
    t = text.strip().lower()
    return "yes" if t.startswith("yes") else ("no" if t.startswith("no") else "unparsed")


def ask_vocab(molmo, rgb, used: str, prompt: str, vocab: str) -> dict:
    raw, dt = ask(molmo, rgb, VOCAB.format(letters=", ".join(used), prompt=prompt, vocab=vocab))
    return {"letter": parse_letter(raw, used), "raw": raw, "latency_s": dt}


def ask_yesno(molmo, rgb, letter: str, prompt: str) -> dict:
    raw, dt = ask(molmo, rgb, YESNO.format(letter=letter, prompt=prompt))
    return {"answer": parse_yesno(raw), "raw": raw, "latency_s": dt}
