# The locate chain: masks from a text prompt, the points behind each mask, the box of those points. Every mask is
# returned with its numbers; which one is meant, and what the prompt is, are the caller's.


def kit_masks(segmentations):
    """The masks of a `SegmentationSet` as plain data, best score first: index, score, label, pixels, box [x1, y1, x2, y2]."""
    found = []
    try:
        listed = segmentations.segmentations
    except Exception:
        listed = []
    for index, item in enumerate(listed):
        try:
            box = None if item.box_xyxy is None else kit_vec(item.box_xyxy)
        except Exception:
            box = None
        found.append({"index": index, "score": float(item.score), "label": item.label, "pixels": int(item.mask.sum()), "box": box})
    return sorted(found, key=lambda entry: -entry["score"])


def kit_points(cloud):
    """A `PointCloud` in numbers: count, centre (the mean of the points), low and high (per axis), frame."""
    points = cloud.points
    return {
        "count": int(points.shape[0]),
        "centre": kit_vec(points.mean(axis=0)),
        "low": kit_vec(points.min(axis=0)),
        "high": kit_vec(points.max(axis=0)),
        "frame": cloud.frame,
    }


def kit_box(geometry):
    """An `ObjectGeometry` in numbers: centre, quaternion_wxyz, extents (along its own axes), axes (unit vectors), frame."""
    parts = kit_parts(geometry.pose)
    try:
        count = geometry.point_count
    except Exception:
        count = None
    return {
        "centre": parts["position"],
        "quaternion_wxyz": parts["quaternion_wxyz"],
        "extents": kit_vec(geometry.extents),
        "axes": kit_axes(parts["quaternion_wxyz"]),
        "frame": parts["frame"],
        "point_count": count,
    }


def kit_locate(camera, text, frame, limit):
    """`segment_text(camera, text)`, then for each of the `limit` best masks its points (`mask_to_point_cloud` in `frame`) and box.

    Returns {"ok", "camera", "text", "masks": how many the segmentation gave, "candidates": [...], "ambiguous", "error"}.
    A candidate is a mask of `kit_masks` with "points" (`kit_points`) and "box" (`kit_box`), or with "error" when
    its points or box could not be had. `ambiguous` is true when more than one mask was given.
    """
    told = {"ok": False, "camera": camera, "text": text, "masks": 0, "candidates": [], "ambiguous": False, "error": None}
    segmented = segment_text(camera, text)
    if not segmented.ok:
        told["error"] = kit_ended(segmented)
        return told
    masks = kit_masks(segmented)
    told["masks"] = len(masks)
    told["ambiguous"] = len(masks) > 1
    for entry in masks[: int(limit)]:
        candidate = dict(entry)
        try:
            cloud = mask_to_point_cloud(segmented.segmentations[entry["index"]], camera, frame)
            candidate["points"] = kit_points(cloud)
            candidate["box"] = kit_box(estimate_geometry(cloud))
        except Exception as error:
            candidate["error"] = str(error)[:300]
        told["candidates"].append(candidate)
    told["ok"] = any("box" in candidate for candidate in told["candidates"])
    return told


def kit_crop(cloud, low, high):
    """`crop_point_cloud(cloud, low, high)` (an axis-aligned box in the cloud's frame), in numbers.

    Returns {"ok", "points": `kit_points` of what is inside or None, "error": the text of what the call raised or
    None}. A refused call (an empty box, a limit reached) is told as its error, never as an empty answer.
    """
    told = {"ok": False, "points": None, "error": None}
    try:
        told["points"] = kit_points(crop_point_cloud(cloud, low, high))
        told["ok"] = True
    except Exception as error:
        told["error"] = str(error)[:300]
    return told
