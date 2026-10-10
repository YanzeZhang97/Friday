"""Exemplars in the environment knowledge (commit 2 Task 6, spec v1.2 §2.4): after a "which" answer the confirmed candidate's appearance is kept as a
feature vector and later candidates of the same name are compared with it. The extractor is a stamped tool (EXTRACTOR): an HSV colour histogram over a
crop of the 2x home frame around the candidate's pixel, L1-normalised; no server, CPU only (B-0043 (3): the simplest extractor that separates the
kitchen's two small boxes by colour; DINOv2, the spec's other candidate, is not pulled in). A match is evidence (its reliability is the T entry
`ExemplarMatch.right`), never a hard rule; distinctness exclusions stay hard."""
from __future__ import annotations
import numpy as np
from PIL import Image

EXTRACTOR = "exemplar_v1"      # tool stamp
CROP = 24                      # half size of the crop in the 2x frame (pixels)
BINS = (8, 8, 4)               # H, S, V bins
MATCH_MIN = 0.85               # cosine similarity a match needs
MATCH_MARGIN = 0.10            # ... and its margin over the next candidate


def features(rgb: np.ndarray, uv, half: int = CROP) -> np.ndarray | None:
    """The HSV histogram of the crop around pixel `uv` (u, v) of `rgb`; None when the crop is empty (the pixel lies outside the image)."""
    if uv is None:
        return None
    u, v = int(round(uv[0])), int(round(uv[1])); H, W = rgb.shape[:2]
    u0, u1, v0, v1 = max(0, u - half), min(W, u + half), max(0, v - half), min(H, v + half)
    if u1 <= u0 or v1 <= v0:
        return None
    crop = np.asarray(Image.fromarray(np.asarray(rgb[v0:v1, u0:u1], np.uint8)).convert("HSV"), float).reshape(-1, 3)
    hist, _ = np.histogramdd(crop, bins=BINS, range=((0, 256), (0, 256), (0, 256)))
    f = hist.reshape(-1); s = f.sum()
    return (f / s) if s > 0 else f


def similarity(a, b) -> float:
    a = np.asarray(a, float); b = np.asarray(b, float); na, nb = np.linalg.norm(a), np.linalg.norm(b)
    return float(a @ b / (na * nb)) if na > 0 and nb > 0 else 0.0


def best_match(feat, exemplars: list) -> tuple:
    """(index of the most similar active exemplar, its similarity) or (None, 0.0)."""
    best, best_s = None, 0.0
    for i, e in enumerate(exemplars):
        if e.get("retired"):
            continue
        s = similarity(feat, e["features"])
        if s > best_s:
            best, best_s = i, s
    return best, best_s


def choose(cands: dict, exemplars: list, min_sim: float = MATCH_MIN, margin: float = MATCH_MARGIN) -> dict | None:
    """`cands`: candidate id -> feature vector (or None). The candidate whose best exemplar similarity is highest wins when it reaches `min_sim` and
    beats the runner-up by `margin`; returns {"candidate", "exemplar", "sim", "margin"} or None."""
    scored = []
    for cid, f in cands.items():
        if f is None:
            continue
        i, s = best_match(f, exemplars)
        if i is not None:
            scored.append((s, cid, i))
    if not scored:
        return None
    scored.sort(reverse=True)
    s, cid, i = scored[0]; second = scored[1][0] if len(scored) > 1 else 0.0
    if s < min_sim or s - second < margin:
        return None
    return {"candidate": cid, "exemplar": int(i), "sim": float(s), "margin": float(s - second)}
