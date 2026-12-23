# Poses as plain data ("parts": position, quaternion_wxyz, frame) and the transforms between frames. A pose here is
# where a frame is: a point maps from the pose's own frame into the frame it is given in.


def kit_parts(pose):
    """A `Pose` (or parts already) as {"position": [x, y, z], "quaternion_wxyz": [w, x, y, z], "frame": name}."""
    if isinstance(pose, dict):
        return {"position": kit_vec(pose["position"]), "quaternion_wxyz": kit_vec(pose["quaternion_wxyz"]), "frame": pose.get("frame")}
    return {"position": kit_vec(pose.position), "quaternion_wxyz": kit_vec(pose.quaternion_wxyz), "frame": pose.frame}


def kit_pose(position, quaternion_wxyz, frame):
    """A `Pose` from a position, an orientation [w, x, y, z] (normalised here) and the name of its frame."""
    return Pose(position=kit_vec(position), quaternion_wxyz=kit_quat_unit(kit_vec(quaternion_wxyz)), frame=frame)


def kit_pose_of(parts):
    """A `Pose` from parts (see `kit_parts`)."""
    return kit_pose(parts["position"], parts["quaternion_wxyz"], parts["frame"])


def kit_apply(parts, point):
    """A point given in the frame of the pose `parts`, expressed in the frame `parts` is given in."""
    return kit_add(kit_quat_rotate(parts["quaternion_wxyz"], point), parts["position"])


def kit_express(parts, point):
    """A point given in the frame `parts` is given in, expressed in the frame of the pose `parts` (the inverse of `kit_apply`)."""
    return kit_quat_rotate(kit_quat_conj(parts["quaternion_wxyz"]), kit_sub(point, parts["position"]))


def kit_compose(outer, inner):
    """The pose `inner` (given in the frame of `outer`) expressed in the frame `outer` is given in."""
    return {
        "position": kit_apply(outer, inner["position"]),
        "quaternion_wxyz": kit_quat_unit(kit_quat_mul(outer["quaternion_wxyz"], inner["quaternion_wxyz"])),
        "frame": outer.get("frame"),
    }


def kit_inverse(parts):
    """The pose of the outer frame as seen from the frame of `parts`; its frame name is None (it is the frame of `parts`)."""
    turned = kit_quat_conj(parts["quaternion_wxyz"])
    return {"position": kit_scale(kit_quat_rotate(turned, parts["position"]), -1.0), "quaternion_wxyz": turned, "frame": None}


def kit_between(start, end, t):
    """The pose a fraction t of the way from `start` to `end`: the position on the straight line, the orientation on the shorter arc."""
    return {
        "position": kit_lerp(start["position"], end["position"], t),
        "quaternion_wxyz": kit_quat_slerp(start["quaternion_wxyz"], end["quaternion_wxyz"], t),
        "frame": start.get("frame"),
    }


def kit_line(start, end, pieces):
    """`pieces` + 1 poses evenly spaced from `start` to `end` (both included), as parts; `pieces` is at least 1."""
    count = int(pieces)
    if count < 1:
        raise ValueError("a line is cut into at least one piece")
    return [kit_between(start, end, index / count) for index in range(count + 1)]


def kit_offset(parts, offset, in_own_frame):
    """`parts` moved by the 3-vector `offset`: along the pose's own axes when `in_own_frame` is true, else along the outer frame's."""
    step = kit_quat_rotate(parts["quaternion_wxyz"], offset) if in_own_frame else kit_vec(offset)
    return {"position": kit_add(parts["position"], step), "quaternion_wxyz": kit_vec(parts["quaternion_wxyz"]), "frame": parts.get("frame")}
