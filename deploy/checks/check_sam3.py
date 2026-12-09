"""Real segmentation requests to the SAM3 service, through the client an episode uses. CPU on this side.

    deploy/friday check sam3

The client is ``cap_harness.providers.sam3.client.Sam3Provider``, as ``friday_agent.libero_episode.real_providers``
builds it. The image is one the pinned checkout of SAM3 ships (``third_party/sam3/assets/images/truck.jpg``), so
that nothing has to be rendered and no record of an experiment is used. Two requests of the kinds an episode
sends: words, and a point. Exit status 0 when both come back with a mask that is neither empty nor the whole image.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import numpy as np
from cap_harness.contracts import CameraObservation, Pose
from cap_harness.providers.sam3.client import Sam3Provider
from PIL import Image


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--url", default="http://127.0.0.1:8114")
    parser.add_argument("--image", required=True, type=Path)
    parser.add_argument("--words", default="truck")
    options = parser.parse_args()
    provider = Sam3Provider(base_url=options.url)
    if not provider.health():
        print(f"FAIL the SAM3 service answers at {options.url}")
        return 1
    picture = Image.open(options.image).convert("RGB")
    picture.thumbnail((800, 800))  # about the size of the camera images of an episode
    rgb = np.asarray(picture, dtype=np.uint8)
    height, width = rgb.shape[:2]
    intrinsics = np.array([[float(width), 0.0, width / 2.0], [0.0, float(width), height / 2.0], [0.0, 0.0, 1.0]])
    camera = Pose(position=np.zeros(3), quaternion_wxyz=np.array([1.0, 0.0, 0.0, 0.0]), frame="camera")
    observation = CameraObservation(rgb=rgb, depth_m=np.ones((height, width), dtype=np.float32), intrinsics=intrinsics, frame="camera", camera_pose=camera)
    print(f"image {options.image.name} {width}x{height}")
    checks: dict[str, bool] = {}
    best = None
    for kind in ("words", "point"):
        started = time.time()
        if kind == "words":
            answer = provider.segment_text(observation, options.words)
        else:
            if best is None:
                checks["a point request was made (the words request gave a mask to take the point from)"] = False
                break
            rows, columns = np.nonzero(best)
            point = np.array([[float(np.median(columns)), float(np.median(rows))]])
            answer = provider.segment_points(observation, point)
        wall = time.time() - started
        masks = [np.asarray(item.mask, dtype=bool) for item in answer.segmentations] if answer.ok else []
        areas = sorted((float(mask.mean()) for mask in masks), reverse=True)
        scores = sorted((round(float(item.score), 3) for item in answer.segmentations), reverse=True) if answer.ok else []
        print(f"{kind}: ok {answer.ok} in {wall:.2f}s, {len(masks)} masks, largest share of the image {[round(area, 3) for area in areas[:3]]}, scores {scores[:3]}" + ("" if answer.ok else f" error {answer.error}"))
        sensible = [mask for mask in masks if mask.shape == (height, width) and 0.005 < float(mask.mean()) < 0.95]
        checks[f"{kind}: the service answered"] = bool(answer.ok)
        checks[f"{kind}: a mask of the image's size that is neither empty nor the whole image"] = bool(sensible)
        if kind == "words" and sensible:
            best = max(sensible, key=lambda mask: float(mask.mean()))
    for what, ok in checks.items():
        print("PASS" if ok else "FAIL", what)
    return 0 if checks and all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
