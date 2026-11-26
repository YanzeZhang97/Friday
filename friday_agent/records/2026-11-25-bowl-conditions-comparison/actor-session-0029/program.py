import math

# Put the bowl on the plate.
#
# Perception: SAM3 text masks (agentview, merged with the wrist view when they agree), each checked by
# its 3-D geometry: the bowl, the plate and the wine bottle. A tall thing standing on the plate that no
# prompt names is found from the depth points alone.
# Bottle: when it stands on or at the plate, against the bowl, or in the way of every rim grasp, it is
# moved first: a top-down pinch of its neck (re-aimed from a close wrist-camera look), a vertical lift,
# a carry with its base above everything on the way, an upright set-down about 5 mm above free table
# found in a height grid of both cameras, a pause, the release and a slow vertical retreat.
# Bowl: top-down pinch of the rim from one of 12 directions, chosen so that the outer finger and the
# hand have free room both at the bowl and at the plate; lifted vertically, carried above the tallest
# observed obstacle in the corridor and lowered to about 1 cm above the plate before release.
# Every move is a slow minimum-jerk joint path through IK waypoints taken along straight Cartesian
# lines, one straight piece per trajectory, so that no corner is cut while the arm lags its command.

report = {"events": [], "attempts": []}
flags = {"over": False}
CFG = {"base": "robot_base", "dt": 0.05, "home": None, "home_eef": None}

PLACE_GAP = 0.010
GRIP_HELD_MIN = 0.012
BOTTLE_GRIP_MIN = 0.05
NECK_DEPTH = 0.030
BOTTLE_PLACE_GAP = 0.005
HALF_PI = 0.5 * math.pi
JOINT_WEIGHT = (1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 2.5)
BOWL_PROMPTS = ("bowl", "black bowl", "gray bowl", "silver bowl", "ceramic bowl")
PLATE_PROMPTS = ("plate", "white plate", "dinner plate", "round plate", "dish")
BOTTLE_PROMPTS = ("wine bottle", "dark green wine bottle", "bottle", "black bottle", "glass bottle")
CAMERAS = ("agentview", "robot0_eye_in_hand")
GRID = {"x0": 0.25, "x1": 0.85, "y0": -0.40, "y1": 0.45, "cell": 0.02}


# ---------------------------------------------------------------- small helpers


def log(message):
    text = str(message)
    if len(report["events"]) < 150:
        report["events"].append(text)
    print(text)


def fmt(values):
    return "(" + ", ".join(str(round(float(v), 4)) for v in values) + ")"


def r4(values):
    return [round(float(v), 4) for v in values]


def quant(values, fraction):
    ordered = sorted(values)
    count = len(ordered)
    if count == 0:
        return 0.0
    index = int(round((count - 1) * fraction))
    index = max(0, min(count - 1, index))
    return ordered[index]


def dist2(a, b):
    return math.sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2)


def segment_distance(p, a, b):
    ax = b[0] - a[0]
    ay = b[1] - a[1]
    length2 = ax * ax + ay * ay
    if length2 < 1e-12:
        return dist2(p, a)
    t = ((p[0] - a[0]) * ax + (p[1] - a[1]) * ay) / length2
    t = max(0.0, min(1.0, t))
    return math.sqrt((p[0] - a[0] - t * ax) ** 2 + (p[1] - a[1] - t * ay) ** 2)


def down_quat(psi):
    # Hand pointing straight down; psi is a yaw about the base z axis.
    # psi = 0 is the reset orientation: the fingers open along the base y axis.
    # psi = pi/2: the fingers open along the base x axis.
    return (0.0, math.cos(0.5 * psi), math.sin(0.5 * psi), 0.0)


def wrap_half(psi):
    # The two fingers are alike: a yaw and the same yaw plus pi are one grasp.
    value = float(psi)
    while value > HALF_PI + 1e-9:
        value -= math.pi
    while value <= -HALF_PI + 1e-9:
        value += math.pi
    return value


def steps_left():
    try:
        value = get_task_context().metadata.get("episode_steps_remaining")
        if value is None:
            return 4000
        return int(value)
    except Exception:
        return 4000


# ---------------------------------------------------------------- robot state and motion


def joints_now():
    state = get_robot_state()
    return [float(v) for v in state.joint_positions["primary"]]


def eef_now():
    position = get_robot_state().end_effector_poses["primary"].position
    return [float(position[0]), float(position[1]), float(position[2])]


def grip_now():
    return float(get_robot_state().gripper_positions["primary"])


def psi_now():
    # The measured yaw of the downward hand, not folded: the start of a yaw interpolation.
    try:
        q = get_robot_state().end_effector_poses["primary"].quaternion_wxyz
        w = float(q[0])
        x = float(q[1])
        y = float(q[2])
        z = float(q[3])
    except Exception:
        return 0.0
    r00 = 1.0 - 2.0 * (y * y + z * z)
    r10 = 2.0 * (x * y + w * z)
    if abs(r00) + abs(r10) < 1e-6:
        return 0.0
    return math.atan2(r10, r00)


def note(res, label):
    if res is None:
        return res
    try:
        if res.truncated:
            flags["over"] = True
            log(label + ": episode ended")
    except Exception:
        pass
    try:
        if not res.ok:
            code = "?"
            try:
                code = str(res.error.code.value)
            except Exception:
                code = str(res.error)
            log(label + " not ok: " + code)
    except Exception:
        pass
    return res


def hold(count, grip):
    if flags["over"]:
        return
    state = get_robot_state()
    target = [float(v) for v in state.joint_positions["primary"]]
    for tick in range(count):
        try:
            answer = step(
                RobotAction(
                    arms={
                        "primary": ArmCommand(
                            "joint_position",
                            target,
                            gripper_position=float(grip),
                            embodiment=state.embodiment,
                        )
                    }
                )
            )
        except Exception as exc:
            log("hold step failed: " + str(exc))
            return
        try:
            if answer.truncated:
                flags["over"] = True
                return
        except Exception:
            pass


def densify(start, nodes, vmax):
    # Minimum-jerk time scaling along the joint-space polyline start -> nodes.
    # The wrist joint (the last) is given a lower pace: it lags its command most.
    chain = [list(start)] + [list(node) for node in nodes]
    lengths = []
    total = 0.0
    for i in range(1, len(chain)):
        longest = 0.0
        for j in range(7):
            longest = max(longest, abs(chain[i][j] - chain[i - 1][j]) * JOINT_WEIGHT[j])
        lengths.append(longest)
        total += longest
    if total < 1e-5:
        return [chain[-1]]
    count = int(math.ceil(1.875 * total / vmax)) + 1
    out = []
    for k in range(1, count + 1):
        t = k / float(count)
        s = total * (10.0 * t ** 3 - 15.0 * t ** 4 + 6.0 * t ** 5)
        index = 0
        travelled = 0.0
        while index < len(lengths) - 1 and travelled + lengths[index] < s:
            travelled += lengths[index]
            index += 1
        piece = lengths[index]
        fraction = 1.0 if piece < 1e-9 else (s - travelled) / piece
        fraction = min(1.0, max(0.0, fraction))
        a = chain[index]
        b = chain[index + 1]
        out.append([a[j] + fraction * (b[j] - a[j]) for j in range(7)])
    out[-1] = list(chain[-1])
    return out


def run_joint_path(nodes, vmax, grip, label):
    if flags["over"]:
        return None
    state = get_robot_state()
    start = [float(v) for v in state.joint_positions["primary"]]
    points = densify(start, nodes, vmax)
    try:
        trajectory = Trajectory(
            joint_positions=points,
            dt_s=CFG["dt"],
            joint_names=state.joint_names["primary"],
            planner="program_min_jerk",
            collision_aware=False,
            expected_start=state,
            arm="primary",
            gripper_positions=[float(grip) for point in points],
            embodiment=state.embodiment,
        )
    except Exception as exc:
        log(label + ": trajectory not built: " + str(exc))
        return None
    try:
        answer = execute_trajectory(trajectory)
    except Exception as exc:
        log(label + ": execution failed: " + str(exc))
        return None
    return note(answer, label)


def ik_chain(targets, label):
    previous = joints_now()
    solutions = []
    for target in targets:
        position = target[0]
        quaternion = target[1]
        try:
            answer = solve_ik(
                Pose(
                    [float(position[0]), float(position[1]), float(position[2])],
                    [float(v) for v in quaternion],
                    CFG["base"],
                ),
                previous,
            )
        except Exception as exc:
            log(label + ": ik error " + str(exc))
            return None
        if not answer.ok:
            log(label + ": ik failed at " + fmt(position))
            return None
        solution = [float(v) for v in answer.joint_positions]
        jump = max(abs(solution[j] - previous[j]) for j in range(7))
        if jump > 1.3:
            log(label + ": ik jump " + str(round(jump, 3)) + " at " + fmt(position))
            return None
        solutions.append(solution)
        previous = solution
    return solutions


def move_through(targets, vmax, grip, label):
    if flags["over"] or not targets:
        return False
    solutions = ik_chain(targets, label)
    if solutions is None:
        return False
    answer = run_joint_path(solutions, vmax, grip, label)
    return answer is not None


def line_targets(a, b, psi0, psi1, spacing):
    length = math.sqrt((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2 + (b[2] - a[2]) ** 2)
    count = max(
        1,
        int(math.ceil(length / spacing)),
        int(math.ceil(abs(psi1 - psi0) / 0.4)),
    )
    out = []
    for i in range(1, count + 1):
        t = i / float(count)
        point = [
            a[0] + t * (b[0] - a[0]),
            a[1] + t * (b[1] - a[1]),
            a[2] + t * (b[2] - a[2]),
        ]
        out.append((point, down_quat(psi0 + t * (psi1 - psi0))))
    return out


def rise_to(z, grip, label, vmax=0.02):
    if flags["over"]:
        return False
    pose = get_robot_state().end_effector_poses["primary"]
    p = [float(pose.position[0]), float(pose.position[1]), float(pose.position[2])]
    quaternion = [float(v) for v in pose.quaternion_wxyz]
    if p[2] >= z - 0.005:
        return True
    count = max(1, int(math.ceil((z - p[2]) / 0.04)))
    targets = []
    for i in range(1, count + 1):
        targets.append(([p[0], p[1], p[2] + (z - p[2]) * i / float(count)], quaternion))
    return move_through(targets, vmax, grip, label)


def refine(target, psi, grip, label):
    # Servo the measured hand onto target in free space; return command minus measured
    # position, which is then added to the next nearby target.
    quaternion = down_quat(psi)
    command = [target[0], target[1], target[2]]
    for iteration in range(3):
        actual = eef_now()
        error = [target[i] - actual[i] for i in range(3)]
        size = math.sqrt(error[0] ** 2 + error[1] ** 2 + error[2] ** 2)
        if size < 0.004:
            break
        if size > 0.05:
            command = [target[0], target[1], target[2]]
        else:
            command = [command[i] + error[i] for i in range(3)]
        if not move_through([(command, quaternion)], 0.01, grip, label + " refine"):
            command = [target[0], target[1], target[2]]
            break
    actual = eef_now()
    bias = [max(-0.025, min(0.025, command[i] - actual[i])) for i in range(3)]
    log(
        label
        + " residual "
        + fmt([target[i] - actual[i] for i in range(3)])
        + " bias "
        + fmt(bias)
    )
    return bias


def go_home_safe():
    # Up first, then along a straight line at height, then the last small joint move home.
    if flags["over"] or CFG["home"] is None:
        return
    if eef_now()[2] < 0.235:
        rise_to(0.24, 1.0, "rise before home")
    home_eef = CFG["home_eef"]
    if home_eef is not None and not flags["over"]:
        p = eef_now()
        if dist2(p, home_eef) > 0.03:
            z = max(p[2], home_eef[2])
            move_through(
                line_targets(p, [home_eef[0], home_eef[1], z], psi_now(), 0.0, 0.05),
                0.025,
                1.0,
                "home line",
            )
    run_joint_path([CFG["home"]], 0.02, 1.0, "home")


def abort_grasp():
    note(open_gripper(), "abort open")
    hold(4, 1.0)
    rise_to(eef_now()[2] + 0.10, 1.0, "abort rise")


# ---------------------------------------------------------------- scene points


def scene_clouds():
    scene = {"clouds": [], "eef": eef_now()}
    try:
        observation = get_observation()
    except Exception as exc:
        log("observation failed: " + str(exc))
        return scene
    for camera in CAMERAS:
        try:
            depth = observation.cameras[camera].depth_m
            scene["clouds"].append(mask_to_point_cloud(depth > 0.0, camera))
        except Exception as exc:
            log("scene cloud failed for " + camera + ": " + str(exc))
    return scene


def robot_fn(eef):
    # Points of the arm itself: around and above the hand where it was when the frames were taken.
    ex = float(eef[0])
    ey = float(eef[1])
    ez = float(eef[2])

    def is_robot(x, y, z):
        if z >= ez - 0.045 and abs(x - ex) < 0.17 and abs(y - ey) < 0.17:
            return True
        if z >= ez + 0.02 and x < ex + 0.13:
            return True
        return False

    return is_robot


def excluder(cylinders):
    # Keep a point unless it lies in one of the vertical cylinders (x, y, radius, top z).
    def keep(x, y, z):
        for cyl in cylinders:
            if z <= cyl[3] and (x - cyl[0]) ** 2 + (y - cyl[1]) ** 2 < cyl[2] * cyl[2]:
                return False
        return True

    return keep


def collect(scene, lo, hi, limit, keep):
    is_robot = robot_fn(scene["eef"])
    out = []
    for cloud in scene["clouds"]:
        try:
            sub = crop_point_cloud(cloud, lo, hi)
        except Exception:
            continue
        pts = sub.points
        m = len(pts)
        stride = max(1, m // max(1, limit))
        j = 0
        while j < m:
            p = pts[j]
            j += stride
            x = float(p[0])
            y = float(p[1])
            z = float(p[2])
            if is_robot(x, y, z):
                continue
            if keep is not None and not keep(x, y, z):
                continue
            out.append((x, y, z))
    return out


def box_count(pts, c, u, s0, s1, w, z0, z1):
    # Points in a box: from s0 to s1 along the horizontal unit vector u from c, +-w across, z0 to z1.
    n = 0
    for p in pts:
        z = p[2]
        if z < z0 or z > z1:
            continue
        dx = p[0] - c[0]
        dy = p[1] - c[1]
        s = dx * u[0] + dy * u[1]
        if s < s0 or s > s1:
            continue
        t = dy * u[0] - dx * u[1]
        if t > w or t < -w:
            continue
        n += 1
    return n


def max_obstacle_z(clouds, a, b, half, zlo, zhi, skip_c, skip_r):
    best = zlo
    if zhi <= zlo:
        return best
    count = max(1, int(math.ceil(dist2(a, b) / 0.03)))
    for i in range(count + 1):
        t = i / float(count)
        px = a[0] + t * (b[0] - a[0])
        py = a[1] + t * (b[1] - a[1])
        for cloud in clouds:
            if best >= zhi - 0.001:
                return best
            try:
                sub = crop_point_cloud(cloud, [px - half, py - half, best], [px + half, py + half, zhi])
            except Exception:
                continue
            pts = sub.points
            m = len(pts)
            stride = max(1, m // 1500)
            j = 0
            while j < m:
                p = pts[j]
                z = float(p[2])
                if z > best:
                    x = float(p[0])
                    y = float(p[1])
                    if skip_c is None or (x - skip_c[0]) ** 2 + (y - skip_c[1]) ** 2 > skip_r ** 2:
                        best = z
                j += stride
    return best


def estimate_table(clouds, c, guess):
    values = []
    for cloud in clouds:
        try:
            sub = crop_point_cloud(
                cloud,
                [c[0] - 0.2, c[1] - 0.2, guess - 0.05],
                [c[0] + 0.2, c[1] + 0.2, guess + 0.012],
            )
        except Exception:
            continue
        pts = sub.points
        m = len(pts)
        stride = max(1, m // 3000)
        j = 0
        while j < m:
            values.append(float(pts[j][2]))
            j += stride
    if len(values) < 50:
        return guess
    return quant(values, 0.5)


# ---------------------------------------------------------------- perception of the three things


def seg_points(segmentation, camera):
    try:
        cloud = mask_to_point_cloud(segmentation, camera)
    except Exception:
        return []
    points = cloud.points
    colors = cloud.colors
    count = len(points)
    stride = 1
    if count > 5000:
        stride = count // 5000 + 1
    out = []
    i = 0
    while i < count:
        p = points[i]
        if colors is not None:
            c = colors[i]
            out.append((float(p[0]), float(p[1]), float(p[2]), float(c[0]), float(c[1]), float(c[2])))
        else:
            out.append((float(p[0]), float(p[1]), float(p[2]), -1.0, -1.0, -1.0))
        i += stride
    return out


def drop_excluded(points, excl):
    if not excl:
        return points
    keep = excluder(excl)
    return [p for p in points if keep(p[0], p[1], p[2])]


def describe(points):
    if len(points) < 25:
        return None
    mx = quant([p[0] for p in points], 0.5)
    my = quant([p[1] for p in points], 0.5)
    pts = [
        p
        for p in points
        if abs(p[0] - mx) < 0.17 and abs(p[1] - my) < 0.17 and p[2] > -0.15 and p[2] < 0.6
    ]
    if len(pts) < 25:
        return None
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    zs = [p[2] for p in pts]
    bottom = quant(zs, 0.01)
    top = quant(zs, 0.97)
    rim = [p for p in pts if p[2] >= top - 0.012]
    if len(rim) < 12:
        rim = pts
    rx = [p[0] for p in rim]
    ry = [p[1] for p in rim]
    x0 = quant(rx, 0.01)
    x1 = quant(rx, 0.99)
    y0 = quant(ry, 0.01)
    y1 = quant(ry, 0.99)
    fx0 = quant(xs, 0.02)
    fx1 = quant(xs, 0.98)
    fy0 = quant(ys, 0.02)
    fy1 = quant(ys, 0.98)
    red = 0
    colored = 0
    for p in pts:
        if p[3] >= 0.0:
            colored += 1
            if p[3] > 120.0 and p[3] > p[4] + 45.0 and p[3] > p[5] + 45.0:
                red += 1
    red_share = 0.0
    if colored > 0:
        red_share = float(red) / colored
    return {
        "n": len(pts),
        "bottom": bottom,
        "top": top,
        "H": top - bottom,
        "rim_c": [0.5 * (x0 + x1), 0.5 * (y0 + y1)],
        "rim_R": 0.25 * ((x1 - x0) + (y1 - y0)),
        "full_c": [0.5 * (fx0 + fx1), 0.5 * (fy0 + fy1)],
        "ex": fx1 - fx0,
        "ey": fy1 - fy0,
        "red": red_share,
        "pts": pts,
    }


def low_describer(zmax):
    def run(points):
        return describe([p for p in points if p[2] <= zmax])

    return run


def bottle_desc(points):
    pts = [p for p in points if p[2] > -0.15 and p[2] < 0.6]
    if len(pts) < 25:
        return None
    mx = quant([p[0] for p in pts], 0.5)
    my = quant([p[1] for p in pts], 0.5)
    pts = [p for p in pts if abs(p[0] - mx) < 0.09 and abs(p[1] - my) < 0.09]
    if len(pts) < 25:
        return None
    zs = [p[2] for p in pts]
    bottom = quant(zs, 0.03)
    top = quant(zs, 0.985)
    height = top - bottom
    head = [p for p in pts if p[2] >= top - 0.03]
    if len(head) < 6:
        return None
    hx = [p[0] for p in head]
    hy = [p[1] for p in head]
    spread = max(quant(hx, 0.9) - quant(hx, 0.1), quant(hy, 0.9) - quant(hy, 0.1))
    body = [p for p in pts if p[2] >= bottom + 0.01 and p[2] <= bottom + 0.6 * height]
    ex = 0.0
    ey = 0.0
    if len(body) >= 10:
        bx = [p[0] for p in body]
        by = [p[1] for p in body]
        ex = quant(bx, 0.95) - quant(bx, 0.05)
        ey = quant(by, 0.95) - quant(by, 0.05)
    return {
        "axis": [quant(hx, 0.5), quant(hy, 0.5)],
        "top": top,
        "bottom": bottom,
        "H": height,
        "ex": ex,
        "ey": ey,
        "spread": spread,
        "n": len(pts),
        "head": head,
    }


def bottle_ok(d):
    return 0.07 <= d["H"] <= 0.35 and d["ex"] <= 0.10 and d["ey"] <= 0.10 and d["spread"] <= 0.045


def gather(camera, prompts, describer, accept, enough, excl):
    found = []
    for prompt in prompts:
        try:
            answer = segment_text(camera, prompt)
        except Exception as exc:
            log("segment_text error " + camera + "/" + prompt + ": " + str(exc))
            continue
        try:
            if not answer.ok:
                continue
            candidates = answer.segmentations
        except Exception:
            continue
        taken = 0
        good = False
        for candidate in candidates:
            if taken >= 3:
                break
            taken += 1
            pts = drop_excluded(seg_points(candidate, camera), excl)
            d = describer(pts)
            if d is None:
                continue
            try:
                score = float(candidate.score)
            except Exception:
                score = 0.0
            entry = {"score": score, "prompt": prompt, "camera": camera, "d": d}
            found.append(entry)
            if accept(d) and score >= enough:
                good = True
        if good:
            break
    return found


def best_of(found, accept, bonus):
    best = None
    best_value = -1e9
    for entry in found:
        if not accept(entry["d"]):
            continue
        value = entry["score"] + bonus(entry["d"])
        if value > best_value:
            best_value = value
            best = entry
    return best


def no_bonus(d):
    return 0.0


def red_bonus(d):
    if d["red"] > 0.02:
        return 0.3
    return 0.0


def bowl_ok(d):
    return 0.03 <= d["H"] <= 0.14 and 0.03 <= d["rim_R"] <= 0.11 and d["bottom"] < 0.08


def plate_acceptor(bowl_c):
    def accept(d):
        span = max(d["ex"], d["ey"])
        if d["H"] > 0.045 or span < 0.07 or span > 0.30 or d["bottom"] > 0.06:
            return False
        if bowl_c is not None and dist2(d["full_c"], bowl_c) < 0.06:
            return False
        return True

    return accept


def source_text(entry):
    return entry["prompt"] + "@" + entry["camera"] + ":" + str(round(entry["score"], 2))


def locate_bowl(excl):
    first = best_of(gather("agentview", BOWL_PROMPTS, describe, bowl_ok, 0.45, excl), bowl_ok, no_bonus)
    ref = None
    if first is not None:
        ref = first["d"]["rim_c"]

    def near_ref(d):
        if not bowl_ok(d):
            return False
        if ref is None:
            return True
        return dist2(d["rim_c"], ref) < 0.06

    second = best_of(
        gather("robot0_eye_in_hand", BOWL_PROMPTS, describe, near_ref, 0.45, excl), near_ref, no_bonus
    )
    pts = []
    sources = []
    for entry in (first, second):
        if entry is not None:
            pts = pts + entry["d"]["pts"]
            sources.append(source_text(entry))
    if not pts:
        return None
    d = describe(pts)
    if d is None or not bowl_ok(d):
        chosen = first
        if chosen is None:
            chosen = second
        d = chosen["d"]
    radius = min(0.09, max(0.035, d["rim_R"]))
    return {
        "c": d["rim_c"],
        "R": radius,
        "top": d["top"],
        "bottom": d["bottom"],
        "H": d["H"],
        "src": sources,
    }


def locate_plate(bowl_c, table_z, excl):
    accept = plate_acceptor(bowl_c)
    describer = low_describer(table_z + 0.04)
    first = best_of(gather("agentview", PLATE_PROMPTS, describer, accept, 0.45, excl), accept, red_bonus)
    ref = None
    if first is not None:
        ref = first["d"]["full_c"]

    def near_ref(d):
        if not accept(d):
            return False
        if ref is None:
            return True
        return dist2(d["full_c"], ref) < 0.06

    second = best_of(
        gather("robot0_eye_in_hand", PLATE_PROMPTS, describer, near_ref, 0.45, excl), near_ref, red_bonus
    )
    pts = []
    sources = []
    for entry in (first, second):
        if entry is not None:
            pts = pts + entry["d"]["pts"]
            sources.append(source_text(entry))
    if not pts:
        return None
    d = describe(pts)
    if d is None:
        chosen = first
        if chosen is None:
            chosen = second
        d = chosen["d"]
    cx = d["full_c"][0]
    cy = d["full_c"][1]
    near = [p[2] for p in d["pts"] if (p[0] - cx) ** 2 + (p[1] - cy) ** 2 < 0.0009]
    if len(near) >= 8:
        support = quant(near, 0.5)
    else:
        support = quant([p[2] for p in d["pts"]], 0.35)
    span = max(d["ex"], d["ey"])
    return {
        "c": [cx, cy],
        "c_place": [cx, cy],
        "support": support,
        "top": d["top"],
        "span": span,
        "R": min(0.12, max(0.05, 0.5 * span)),
        "red": d["red"],
        "src": sources,
    }


def locate_bottle():
    is_robot = robot_fn(eef_now())

    def desc(points):
        return bottle_desc([p for p in points if not is_robot(p[0], p[1], p[2])])

    first = best_of(gather("agentview", BOTTLE_PROMPTS, desc, bottle_ok, 0.4, None), bottle_ok, no_bonus)
    ref = None
    if first is not None:
        ref = first["d"]["axis"]

    def near_ref(d):
        if not bottle_ok(d):
            return False
        if ref is None:
            return True
        return dist2(d["axis"], ref) < 0.06

    second = best_of(
        gather("robot0_eye_in_hand", BOTTLE_PROMPTS, desc, near_ref, 0.4, None), near_ref, no_bonus
    )
    if first is None and second is None:
        return None
    head = []
    tops = []
    sources = []
    for entry in (first, second):
        if entry is not None:
            head = head + entry["d"]["head"]
            tops.append(entry["d"]["top"])
            sources.append(source_text(entry))
    axis = [quant([p[0] for p in head], 0.5), quant([p[1] for p in head], 0.5)]
    top = max(tops)
    radius = 0.03
    if first is not None:
        bottom = first["d"]["bottom"]
        side_view = True
        if first["d"]["ey"] > 0.02:
            radius = min(0.045, max(0.02, 0.5 * first["d"]["ey"] + 0.003))
    else:
        bottom = second["d"]["bottom"]
        side_view = False
    return {
        "axis": axis,
        "top": top,
        "bottom": bottom,
        "H": top - bottom,
        "r": radius,
        "side_view": side_view,
        "src": sources,
        "kind": "seen",
    }


def finalize_bottle(bottle, table_z, plate):
    # Its base stands on the table or on the plate; a view from above does not show the base.
    support = table_z
    if dist2(bottle["axis"], plate["c"]) < plate["R"]:
        support = max(table_z, plate["support"])
    if bottle["side_view"] and bottle["bottom"] > table_z + 0.08:
        return False
    base = bottle["bottom"]
    if base > support + 0.02 or base < support - 0.015:
        base = support
    bottle["bottom"] = max(base, table_z)
    bottle["H"] = bottle["top"] - bottle["bottom"]
    return bottle["H"] >= 0.07


def tall_on_plate(scene, plate, table_z, excl):
    # Anything standing on the plate higher than 6 cm, from the depth points alone.
    pc = plate["c"]
    r = plate["R"] + 0.01
    pts = collect(
        scene,
        [pc[0] - r, pc[1] - r, table_z + 0.06],
        [pc[0] + r, pc[1] + r, table_z + 0.32],
        4000,
        excluder(excl),
    )
    pts = [p for p in pts if (p[0] - pc[0]) ** 2 + (p[1] - pc[1]) ** 2 < r * r]
    if len(pts) < 15:
        return None
    top = quant([p[2] for p in pts], 0.985)
    head = [p for p in pts if p[2] >= top - 0.03]
    if len(head) < 5:
        return None
    bottom = max(table_z, plate["support"])
    if top - bottom < 0.09:
        return None
    return {
        "axis": [quant([p[0] for p in head], 0.5), quant([p[1] for p in head], 0.5)],
        "top": top,
        "bottom": bottom,
        "H": top - bottom,
        "r": 0.03,
        "side_view": False,
        "src": ["depth points on the plate"],
        "kind": "geometry",
    }


def look_bottle_closer(axis, top, table_z):
    # From above the bottle, the wrist camera sees its cork and neck: their middle is its axis.
    best = None
    for prompt in BOTTLE_PROMPTS[:3]:
        try:
            answer = segment_text("robot0_eye_in_hand", prompt)
        except Exception:
            continue
        try:
            if not answer.ok:
                continue
            candidates = answer.segmentations
        except Exception:
            continue
        taken = 0
        for candidate in candidates:
            if taken >= 4:
                break
            taken += 1
            pts = seg_points(candidate, "robot0_eye_in_hand")
            near = [
                p
                for p in pts
                if dist2(p, axis) < 0.06 and p[2] > table_z + 0.03 and p[2] < top + 0.04
            ]
            if len(near) < 20:
                continue
            new_top = quant([p[2] for p in near], 0.985)
            if abs(new_top - top) > 0.035:
                continue
            head = [p for p in near if p[2] >= new_top - 0.025]
            if len(head) < 8:
                continue
            new_axis = [quant([p[0] for p in head], 0.5), quant([p[1] for p in head], 0.5)]
            if dist2(new_axis, axis) > 0.035:
                continue
            try:
                score = float(candidate.score)
            except Exception:
                score = 0.0
            if best is None or score > best["score"]:
                best = {"axis": new_axis, "top": new_top, "score": score, "n": len(near)}
        if best is not None and best["score"] >= 0.4:
            break
    return best


# ---------------------------------------------------------------- where the hand fits


def choose_side(bowl, plate, scene, table_z, tried, info, extra_excl):
    # A rim pinch from direction u: the eef on the rim, the fingers opening along u, the outer
    # finger outside the rim and the hand reaching about 10 cm to both sides along u.
    c = bowl["c"]
    radius = bowl["R"]
    top = bowl["top"]
    rg = radius - 0.006
    gz = top - 0.008
    hang = gz - bowl["base"]
    pc = plate["c_place"]
    pz = plate["support"] + hang + PLACE_GAP
    cylinders = [(c[0], c[1], radius + 0.015, top + 0.015)] + list(extra_excl)
    keep = excluder(cylinders)
    pick_pts = collect(
        scene,
        [c[0] - 0.26, c[1] - 0.26, table_z + 0.012],
        [c[0] + 0.26, c[1] + 0.26, table_z + 0.34],
        6000,
        keep,
    )
    place_pts = collect(
        scene,
        [pc[0] - 0.26, pc[1] - 0.26, pz - 0.03],
        [pc[0] + 0.26, pc[1] + 0.26, table_z + 0.34],
        6000,
        keep,
    )
    best = None
    best_cost = 1e9
    rows = []
    for k in range(12):
        theta = k * math.pi / 6.0
        u = (math.cos(theta), math.sin(theta))
        psi = wrap_half(theta - HALF_PI)
        f1 = box_count(pick_pts, c, u, rg + 0.012, rg + 0.068, 0.022, gz - 0.022, gz + 0.06)
        h1 = box_count(pick_pts, c, u, rg - 0.115, rg + 0.115, 0.048, gz + 0.02, gz + 0.22)
        f2 = box_count(place_pts, pc, u, rg + 0.012, rg + 0.068, 0.022, pz - 0.022, pz + 0.06)
        h2 = box_count(place_pts, pc, u, rg - 0.115, rg + 0.115, 0.048, pz + 0.02, pz + 0.22)
        cost = 0.002 * (f1 + h1 + f2 + h2)
        blocked = False
        if f1 >= 3:
            cost += 10.0
            blocked = True
        if h1 >= 3:
            cost += 6.0
            blocked = True
        if f2 >= 3:
            cost += 10.0
            blocked = True
        if h2 >= 3:
            cost += 6.0
            blocked = True
        gx = c[0] + rg * u[0]
        gy = c[1] + rg * u[1]
        qx = pc[0] + rg * u[0]
        qy = pc[1] + rg * u[1]
        cost += math.sqrt(gx * gx + gy * gy) + math.sqrt(qx * qx + qy * qy)
        cost += 0.25 * abs(psi)
        name = "t" + str(k * 30)
        if name in tried:
            cost += 30.0
        rows.append(
            name
            + " pick "
            + str(f1)
            + "/"
            + str(h1)
            + " place "
            + str(f2)
            + "/"
            + str(h2)
            + " cost "
            + str(round(cost, 3))
        )
        if cost < best_cost:
            best_cost = cost
            best = {"name": name, "u": u, "psi": psi, "blocked": blocked, "cost": cost}
    if info is not None:
        info["sides"] = rows
        info["side"] = best["name"]
        info["side_blocked"] = best["blocked"]
        log("side " + best["name"] + " | " + " ; ".join(rows))
    return best


def plate_occupied(scene, plate, bowl, table_z, excl):
    pc = plate["c_place"]
    r = bowl["R"] + 0.012
    z0 = plate["support"] + 0.025
    z1 = plate["support"] + bowl["H"] + 0.05
    pts = collect(scene, [pc[0] - r, pc[1] - r, z0], [pc[0] + r, pc[1] + r, z1], 4000, excluder(excl))
    n = 0
    for p in pts:
        if (p[0] - pc[0]) ** 2 + (p[1] - pc[1]) ** 2 < r * r:
            n += 1
    return n


def placement_center(plate, bottle):
    # A bottle left standing near the plate: aim the bowl a little away from it, still on the plate.
    c = [plate["c"][0], plate["c"][1]]
    if bottle is None:
        return c
    d = dist2(bottle["axis"], c)
    if d < 1e-6 or d > 0.17:
        return c
    shift = min(0.012, 0.17 - d)
    return [
        c[0] + shift * (c[0] - bottle["axis"][0]) / d,
        c[1] + shift * (c[1] - bottle["axis"][1]) / d,
    ]


def bottle_conflict(bottle, bowl, plate):
    reasons = []
    if bottle is None:
        return reasons
    rb = bottle["r"]
    if dist2(bottle["axis"], plate["c"]) < bowl["R"] + rb + 0.04:
        reasons.append("on or at the plate")
    if dist2(bottle["axis"], bowl["c"]) < bowl["R"] + rb + 0.03:
        reasons.append("against the bowl")
    return reasons


# ---------------------------------------------------------------- moving the bottle


def build_grid(scene, table_z, skip):
    # Highest point of each 2 cm cell of the table area, both cameras, the arm and the skipped
    # cylinders left out; with the number of points at table height in it.
    g = GRID
    cell = g["cell"]
    pts = collect(
        scene,
        [g["x0"], g["y0"], table_z - 0.03],
        [g["x1"], g["y1"], table_z + 0.45],
        30000,
        excluder(skip),
    )
    cells = {}
    for p in pts:
        i = int(math.floor((p[0] - g["x0"]) / cell))
        k = int(math.floor((p[1] - g["y0"]) / cell))
        key = i * 1000 + k
        level = 0
        if abs(p[2] - table_z) < 0.008:
            level = 1
        entry = cells.get(key)
        if entry is None:
            cells[key] = [p[2], 1, level]
        else:
            if p[2] > entry[0]:
                entry[0] = p[2]
            entry[1] = entry[1] + 1
            entry[2] = entry[2] + level
    return cells


def probe_spot(grid, table_z, q, foot, handr):
    # None when a bottle cannot stand at q; otherwise the distance to the nearest raised cell.
    g = GRID
    cell = g["cell"]
    i0 = int(math.floor((q[0] - handr - g["x0"]) / cell))
    i1 = int(math.floor((q[0] + handr - g["x0"]) / cell))
    k0 = int(math.floor((q[1] - handr - g["y0"]) / cell))
    k1 = int(math.floor((q[1] + handr - g["y0"]) / cell))
    total = 0
    seen = 0
    support_total = 0
    support = 0
    nearest = handr
    for i in range(i0, i1 + 1):
        cx = g["x0"] + (i + 0.5) * cell
        for k in range(k0, k1 + 1):
            cy = g["y0"] + (k + 0.5) * cell
            d = math.sqrt((cx - q[0]) ** 2 + (cy - q[1]) ** 2)
            if d > handr:
                continue
            entry = None
            if i >= 0 and k >= 0:
                entry = grid.get(i * 1000 + k)
            if d <= foot:
                total += 1
                if entry is not None:
                    seen += 1
            if d <= 0.04:
                support_total += 1
                if entry is not None and entry[2] > 0:
                    support += 1
            if entry is None:
                continue
            height = entry[0]
            if d <= foot and height >= table_z + 0.012:
                return None
            if height >= table_z + 0.13:
                return None
            if height >= table_z + 0.012 and d < nearest:
                nearest = d
    if total == 0 or seen < 0.8 * total:
        return None
    if support_total == 0 or support < 0.7 * support_total:
        return None
    return nearest


def grid_path_max(grid, a, b, half, table_z):
    g = GRID
    cell = g["cell"]
    best = table_z
    count = max(1, int(math.ceil(dist2(a, b) / 0.02)))
    for n in range(count + 1):
        t = n / float(count)
        px = a[0] + t * (b[0] - a[0])
        py = a[1] + t * (b[1] - a[1])
        i0 = int(math.floor((px - half - g["x0"]) / cell))
        i1 = int(math.floor((px + half - g["x0"]) / cell))
        k0 = int(math.floor((py - half - g["y0"]) / cell))
        k1 = int(math.floor((py + half - g["y0"]) / cell))
        for i in range(max(0, i0), i1 + 1):
            for k in range(max(0, k0), k1 + 1):
                entry = grid.get(i * 1000 + k)
                if entry is not None and entry[0] > best:
                    best = entry[0]
    return best


def choose_destination(grid, table_z, bottle, bowl, plate):
    # Free table spots where the bottle can stand, best first and at least 6 cm apart.
    src = bottle["axis"]
    bc = bowl["c"]
    pc = plate["c"]
    corridor_r = bowl["R"] + bottle["r"] + 0.06
    settings = (
        (0.075, 0.12, bowl["R"] + 0.09, plate["R"] + 0.065),
        (0.062, 0.10, bowl["R"] + 0.06, plate["R"] + 0.04),
    )
    for setting in settings:
        foot = setting[0]
        handr = setting[1]
        bowl_clear = setting[2]
        plate_clear = setting[3]
        found = []
        for ix in range(20):
            x = 0.36 + 0.02 * ix
            for iy in range(27):
                y = -0.14 + 0.02 * iy
                reach = math.sqrt(x * x + y * y)
                if reach < 0.40 or reach > 0.72:
                    continue
                q = [x, y]
                if dist2(q, pc) < plate_clear or dist2(q, bc) < bowl_clear:
                    continue
                clearance = probe_spot(grid, table_z, q, foot, handr)
                if clearance is None:
                    continue
                cost = dist2(q, src)
                cost += 0.8 * max(0.0, abs(reach - 0.56) - 0.06)
                if segment_distance(q, bc, pc) < corridor_r:
                    cost += 0.4
                if dist2(q, bc) < 0.21:
                    cost += 0.4
                if dist2(q, pc) < 0.21:
                    cost += 0.4
                cost -= 0.6 * min(clearance, handr)
                if grid_path_max(grid, src, q, 0.06, table_z) > table_z + 0.15:
                    cost += 1.0
                found.append((cost, x, y, clearance))
        if found:
            chosen = []
            for item in sorted(found):
                q = [item[1], item[2]]
                far = True
                for other in chosen:
                    if dist2(q, other["xy"]) < 0.06:
                        far = False
                        break
                if far:
                    chosen.append({"xy": q, "cost": item[0], "clearance": item[3]})
                if len(chosen) >= 6:
                    break
            return chosen
    return []


def reachable(xy, heights, psi):
    seed = joints_now()
    for z in heights:
        try:
            answer = solve_ik(Pose([float(xy[0]), float(xy[1]), float(z)], list(down_quat(psi)), CFG["base"]), seed)
        except Exception:
            return False
        if not answer.ok:
            return False
        seed = [float(v) for v in answer.joint_positions]
    return True


def choose_bottle_yaw(scene, bottle, dest, table_z, grasp_z, place_z):
    # Both fingers stand outside the neck; the hand reaches about 10 cm to both sides of it.
    ax = bottle["axis"]
    keep = excluder([(ax[0], ax[1], bottle["r"] + 0.015, bottle["top"] + 0.02)])
    src_pts = collect(
        scene, [ax[0] - 0.2, ax[1] - 0.2, table_z + 0.012], [ax[0] + 0.2, ax[1] + 0.2, table_z + 0.40], 6000, keep
    )
    dst_pts = collect(
        scene,
        [dest[0] - 0.2, dest[1] - 0.2, table_z + 0.012],
        [dest[0] + 0.2, dest[1] + 0.2, table_z + 0.40],
        6000,
        keep,
    )
    best = None
    best_cost = 1e9
    rows = []
    for psi in (0.0, 0.25 * math.pi, -0.25 * math.pi, HALF_PI):
        u = (-math.sin(psi), math.cos(psi))
        cost = 0.25 * abs(psi)
        counts = []
        for pts, c, z in ((src_pts, ax, grasp_z), (dst_pts, dest, place_z)):
            f = box_count(pts, c, u, 0.02, 0.07, 0.022, z - 0.025, z + 0.06)
            f += box_count(pts, c, u, -0.07, -0.02, 0.022, z - 0.025, z + 0.06)
            h = box_count(pts, c, u, -0.115, 0.115, 0.048, z + 0.02, z + 0.20)
            if f >= 3:
                cost += 10.0
            if h >= 3:
                cost += 6.0
            cost += 0.002 * (f + h)
            counts.append(str(f) + "/" + str(h))
        rows.append("psi " + str(round(psi, 2)) + " " + " ".join(counts) + " cost " + str(round(cost, 3)))
        if cost < best_cost:
            best_cost = cost
            best = psi
    return {"psi": best, "rows": rows}


def put_bottle_back(at, psi, label):
    log("bottle: setting it back down where it stood (" + label + ")")
    current = eef_now()
    if dist2(current, at) > 0.01:
        move_through(line_targets(current, [at[0], at[1], current[2]], psi, psi, 0.04), 0.012, 0.0, "bottle back over")
        current = eef_now()
    move_through(line_targets(current, [at[0], at[1], at[2] + 0.004], psi, psi, 0.02), 0.008, 0.0, "bottle back down")
    hold(8, 0.0)
    note(open_gripper(), "bottle back release")
    hold(10, 1.0)
    rise_to(eef_now()[2] + 0.10, 1.0, "bottle back rise", 0.012)


def relocate_bottle(bottle, bowl, plate, scene, table_z, info):
    rec = {
        "from": r4(bottle["axis"]),
        "top": round(bottle["top"], 4),
        "bottom": round(bottle["bottom"], 4),
        "r": round(bottle["r"], 4),
        "kind": bottle["kind"],
    }
    info["bottle_move"] = rec
    clouds = scene["clouds"]
    ax = [bottle["axis"][0], bottle["axis"][1]]
    top = bottle["top"]
    bottom = bottle["bottom"]
    rb = bottle["r"]
    hang_guess = top - NECK_DEPTH - bottom
    grid = build_grid(scene, table_z, [(ax[0], ax[1], rb + 0.025, top + 0.03)])
    options = choose_destination(grid, table_z, bottle, bowl, plate)
    if not options:
        rec["result"] = "no free place"
        log("bottle: no free place found on the table")
        return False
    place_guess = table_z + hang_guess + BOTTLE_PLACE_GAP
    dest = None
    yaw = None
    for option in options:
        yaw = choose_bottle_yaw(scene, bottle, option["xy"], table_z, top - NECK_DEPTH, place_guess)
        if not reachable(ax, [top + 0.07, top - NECK_DEPTH], yaw["psi"]):
            log("bottle: its neck is out of reach with yaw " + str(round(yaw["psi"], 3)))
            continue
        if reachable(option["xy"], [place_guess + 0.12, place_guess], yaw["psi"]):
            dest = option
            break
        log("bottle: place " + fmt(option["xy"]) + " out of reach")
    if dest is None:
        # A single IK answer from the present joints can miss what the step-by-step chain finds;
        # a carry that cannot be built moves nothing and the bottle is set back where it stood.
        log("bottle: no place passed the reach test; trying the best one")
        rec["reach_test"] = "failed for all places"
        dest = options[0]
        yaw = choose_bottle_yaw(scene, bottle, dest["xy"], table_z, top - NECK_DEPTH, place_guess)
    dxy = dest["xy"]
    rec["to"] = r4(dxy)
    rec["to_clearance"] = round(dest["clearance"], 3)
    psi = yaw["psi"]
    rec["psi"] = round(psi, 3)
    rec["yaw"] = yaw["rows"]
    log("bottle " + fmt(ax) + " top " + str(round(top, 3)) + " -> " + fmt(dxy) + " psi " + str(round(psi, 3)))
    quaternion = down_quat(psi)

    # Above the bottle, the fingers opened around where its neck will be.
    current = eef_now()
    obstacle = max_obstacle_z(
        clouds, [current[0], current[1]], ax, 0.11, table_z + 0.06, table_z + 0.235, ax, rb + 0.03
    )
    z_hi = min(max(top + 0.09, obstacle + 0.07, table_z + 0.20), 0.40)
    psi0 = psi_now()
    if current[2] < z_hi - 0.01:
        if not move_through(
            line_targets(current, [current[0], current[1], z_hi], psi0, psi0, 0.05), 0.025, 1.0, "bottle rise"
        ):
            rec["result"] = "rise failed"
            return False
        current = eef_now()
    start = [current[0], current[1], max(current[2], z_hi)]
    if not move_through(line_targets(start, [ax[0], ax[1], z_hi], psi0, psi, 0.07), 0.03, 1.0, "bottle approach"):
        rec["result"] = "approach failed"
        return False
    pre_z = top + 0.07
    if not move_through(
        line_targets([ax[0], ax[1], z_hi], [ax[0], ax[1], pre_z], psi, psi, 0.04), 0.02, 1.0, "bottle descend"
    ):
        rec["result"] = "descend failed"
        return False

    # A close look from above, then down around the neck and close.
    look = look_bottle_closer(ax, top, table_z)
    if look is not None:
        rec["close_look"] = {
            "axis": r4(look["axis"]),
            "top": round(look["top"], 4),
            "score": round(look["score"], 3),
            "n": look["n"],
        }
        ax = [look["axis"][0], look["axis"][1]]
        if abs(look["top"] - top) < 0.03:
            top = look["top"]
    pre_z = top + 0.07
    gzb = top - NECK_DEPTH
    bias = refine([ax[0], ax[1], pre_z], psi, 1.0, "bottle pregrasp")
    pre_cmd = [ax[0] + bias[0], ax[1] + bias[1], pre_z + bias[2]]
    target = [ax[0] + bias[0], ax[1] + bias[1], gzb + bias[2]]
    if not move_through(line_targets(pre_cmd, target, psi, psi, 0.015), 0.01, 1.0, "bottle grasp descent"):
        rec["result"] = "grasp descent failed"
        rise_to(eef_now()[2] + 0.06, 1.0, "bottle abort rise", 0.012)
        return False
    at = eef_now()
    rec["eef_at_grasp"] = r4(at)
    note(close_gripper(), "bottle close")
    opening = grip_now()
    rec["grip_closed"] = round(opening, 4)
    if opening < BOTTLE_GRIP_MIN:
        log("bottle: the gripper closed on nothing")
        abort_grasp()
        rec["result"] = "missed"
        return False
    hang = at[2] - bottom
    rec["hang"] = round(hang, 4)
    move_through([([target[0], target[1], target[2] + 0.02], quaternion)], 0.006, 0.0, "bottle lift a")
    if grip_now() < BOTTLE_GRIP_MIN:
        log("bottle: it slipped at the first lift")
        abort_grasp()
        rec["result"] = "slipped"
        return False

    # Up, across and down, each piece its own path, its base above everything on the way.
    corridor = max_obstacle_z(clouds, ax, dxy, rb + 0.04, table_z + 0.025, table_z + 0.235, ax, rb + 0.02)
    hand_corridor = max_obstacle_z(clouds, ax, dxy, 0.12, table_z + 0.10, table_z + 0.235, ax, rb + 0.02)
    carry_z = max(corridor + 0.05, table_z + 0.06, bottom + 0.05) + hang
    if hand_corridor > carry_z - 0.03:
        carry_z = hand_corridor + 0.05
    carry_z = min(max(carry_z, target[2] + 0.04), 0.42)
    rec["carry_z"] = round(carry_z, 4)
    rec["corridor_z"] = round(corridor, 4)
    here = eef_now()
    if not move_through(line_targets(here, [here[0], here[1], carry_z], psi, psi, 0.03), 0.012, 0.0, "bottle lift b"):
        put_bottle_back(at, psi, "lift failed")
        rec["result"] = "lift failed, set back"
        return False
    if grip_now() < BOTTLE_GRIP_MIN:
        log("bottle: lost during the lift")
        note(open_gripper(), "bottle lost open")
        rec["result"] = "lost during the lift"
        return False
    here = eef_now()
    if not move_through(line_targets(here, [dxy[0], dxy[1], carry_z], psi, psi, 0.04), 0.014, 0.0, "bottle carry"):
        put_bottle_back(at, psi, "carry failed")
        rec["result"] = "carry failed, set back"
        return False
    hold(6, 0.0)
    rec["grip_after_carry"] = round(grip_now(), 4)
    place_z = table_z + hang + BOTTLE_PLACE_GAP
    pre_place = place_z + 0.04
    if not move_through(
        line_targets(eef_now(), [dxy[0], dxy[1], pre_place], psi, psi, 0.03), 0.012, 0.0, "bottle lower a"
    ):
        put_bottle_back(at, psi, "lowering failed")
        rec["result"] = "lowering failed, set back"
        return False
    bias = refine([dxy[0], dxy[1], pre_place], psi, 0.0, "bottle preplace")
    start_cmd = [dxy[0] + bias[0], dxy[1] + bias[1], pre_place + bias[2]]
    final_cmd = [dxy[0] + bias[0], dxy[1] + bias[1], place_z + bias[2]]
    lowered = move_through(line_targets(start_cmd, final_cmd, psi, psi, 0.015), 0.006, 0.0, "bottle lower b")
    if not lowered:
        lowered = move_through([(final_cmd, quaternion)], 0.006, 0.0, "bottle lower direct")
    if not lowered and not flags["over"]:
        put_bottle_back(at, psi, "final lowering failed")
        rec["result"] = "final lowering failed, set back"
        return False

    # Let it come to rest, release, wait, and leave straight up.
    hold(8, 0.0)
    rec["eef_at_release"] = r4(eef_now())
    note(open_gripper(), "bottle release")
    hold(12, 1.0)
    rise_to(eef_now()[2] + 0.10, 1.0, "bottle retreat", 0.012)
    rec["result"] = "placed"
    return True


# ---------------------------------------------------------------- moving the bowl


def do_pick(bowl, side, clouds, table_z, info):
    u = side["u"]
    psi = side["psi"]
    quaternion = down_quat(psi)
    c = bowl["c"]
    radius = bowl["R"]
    top = bowl["top"]
    rg = radius - 0.006
    gx = c[0] + rg * u[0]
    gy = c[1] + rg * u[1]
    gz = top - 0.008
    current = eef_now()
    obstacle = max_obstacle_z(
        clouds, [current[0], current[1]], [gx, gy], 0.11, table_z + 0.06, table_z + 0.235, c, radius + 0.02
    )
    z_hi = min(max(top + 0.10, obstacle + 0.07, table_z + 0.17), 0.40)
    info["grasp_target"] = r4([gx, gy, gz])
    info["approach_z"] = round(z_hi, 4)
    psi0 = psi_now()
    if current[2] < z_hi - 0.01:
        if not move_through(
            line_targets(current, [current[0], current[1], z_hi], psi0, psi0, 0.05), 0.025, 1.0, "rise"
        ):
            return None
        current = eef_now()
    start = [current[0], current[1], max(current[2], z_hi)]
    if not move_through(line_targets(start, [gx, gy, z_hi], psi0, psi, 0.07), 0.03, 1.0, "approach"):
        return None
    pre = [gx, gy, top + 0.04]
    if not move_through(line_targets([gx, gy, z_hi], pre, psi, psi, 0.04), 0.025, 1.0, "descend"):
        return None
    bias = refine(pre, psi, 1.0, "pregrasp")
    pre_command = [gx + bias[0], gy + bias[1], top + 0.04 + bias[2]]
    target = [gx + bias[0], gy + bias[1], gz + bias[2]]
    if not move_through(line_targets(pre_command, target, psi, psi, 0.02), 0.012, 1.0, "grasp descent"):
        return None
    at = eef_now()
    info["eef_at_grasp"] = r4(at)
    note(close_gripper(), "close")
    opening = grip_now()
    info["grip_closed"] = round(opening, 4)
    if opening < GRIP_HELD_MIN:
        log("gripper closed on nothing")
        abort_grasp()
        return None
    move_through([([target[0], target[1], target[2] + 0.02], quaternion)], 0.006, 0.0, "lift a")
    opening = grip_now()
    if opening < GRIP_HELD_MIN:
        log("bowl slipped during the first lift")
        abort_grasp()
        return None
    move_through(
        line_targets(
            [target[0], target[1], target[2] + 0.02],
            [target[0], target[1], target[2] + 0.06],
            psi,
            psi,
            0.02,
        ),
        0.012,
        0.0,
        "lift b",
    )
    opening = grip_now()
    info["grip_lifted"] = round(opening, 4)
    if opening < GRIP_HELD_MIN:
        log("bowl slipped during the second lift")
        abort_grasp()
        return None
    return {
        "at": at,
        "hang": at[2] - bowl["base"],
        "off": [at[0] - c[0], at[1] - c[1]],
        "psi": psi,
        "u": u,
    }


def carry_path(carry_z, px, py, pre_z, psi):
    current = eef_now()
    if carry_z > current[2] + 0.005:
        if not move_through(line_targets(current, [current[0], current[1], carry_z], psi, psi, 0.04), 0.018, 0.0, "carry up"):
            return False
    current = eef_now()
    if not move_through(line_targets(current, [px, py, carry_z], psi, psi, 0.05), 0.018, 0.0, "carry over"):
        return False
    current = eef_now()
    return move_through(line_targets(current, [px, py, pre_z], psi, psi, 0.04), 0.018, 0.0, "carry down")


def put_back(grasp, psi):
    log("putting the bowl back down where it is")
    current = eef_now()
    target = [current[0], current[1], grasp["at"][2] + 0.008]
    move_through(line_targets(current, target, psi, psi, 0.03), 0.01, 0.0, "put back")
    hold(4, 0.0)
    note(open_gripper(), "put back release")
    rise_to(eef_now()[2] + 0.10, 1.0, "put back rise")


def do_place(grasp, bowl, plate, clouds, table_z, info):
    psi = grasp["psi"]
    radius = bowl["R"]
    hang = grasp["hang"]
    target_c = plate["c_place"]
    px = target_c[0] + grasp["off"][0]
    py = target_c[1] + grasp["off"][1]
    place_z = plate["support"] + hang + PLACE_GAP
    pre_z = place_z + 0.045
    obstacle = max_obstacle_z(
        clouds, bowl["c"], target_c, radius + 0.04, table_z + 0.06, table_z + 0.235, bowl["c"], radius + 0.02
    )
    current = eef_now()
    carry_z = max(table_z + 0.10, obstacle + 0.05) + hang
    carry_z = min(max(carry_z, pre_z + 0.02, current[2]), 0.40)
    info["place_target"] = r4([px, py, place_z])
    info["carry_z"] = round(carry_z, 4)
    info["corridor_obstacle_z"] = round(obstacle, 4)
    moved = carry_path(carry_z, px, py, pre_z, psi)
    if not moved and not flags["over"]:
        lower_z = max(pre_z + 0.02, table_z + 0.10 + hang, obstacle + 0.05 + hang)
        if lower_z < carry_z - 0.01:
            moved = carry_path(lower_z, px, py, pre_z, psi)
    if not moved:
        put_back(grasp, psi)
        return False
    info["grip_after_carry"] = round(grip_now(), 4)
    bias = refine([px, py, pre_z], psi, 0.0, "preplace")
    start_command = [px + bias[0], py + bias[1], pre_z + bias[2]]
    final_command = [px + bias[0], py + bias[1], place_z + bias[2]]
    lowered = move_through(line_targets(start_command, final_command, psi, psi, 0.02), 0.008, 0.0, "lower")
    if not lowered:
        lowered = move_through([(final_command, down_quat(psi))], 0.008, 0.0, "lower direct")
    if not lowered and not flags["over"]:
        log("could not lower the bowl onto the plate; taking it back")
        put_back(grasp, psi)
        return False
    hold(6, 0.0)
    info["eef_at_release"] = r4(eef_now())
    note(open_gripper(), "release")
    hold(8, 1.0)
    rise_to(eef_now()[2] + 0.12, 1.0, "retreat")
    return True


# ---------------------------------------------------------------- the episode


def bottle_text(bottle):
    if bottle is None:
        return "none"
    return {
        "axis": r4(bottle["axis"]),
        "top": round(bottle["top"], 4),
        "bottom": round(bottle["bottom"], 4),
        "H": round(bottle["H"], 4),
        "r": round(bottle["r"], 4),
        "kind": bottle["kind"],
        "src": bottle["src"],
    }


def main():
    state = get_robot_state()
    CFG["base"] = str(state.base_frame)
    CFG["home"] = [float(v) for v in state.joint_positions["primary"]]
    CFG["home_eef"] = eef_now()
    try:
        CFG["dt"] = float(libero.get_controller_metadata()["control_period_s"])
    except Exception:
        CFG["dt"] = 0.05
    try:
        report["task"] = str(get_task_context().language)
    except Exception:
        report["task"] = "unknown"
    report["steps_left_at_start"] = steps_left()
    note(open_gripper(), "initial open")
    plate_memory = None
    first_height = None
    tried = []
    placed_once = False
    bottle_moves = 0
    for attempt in range(5):
        if flags["over"]:
            break
        left = steps_left()
        if attempt > 0 and left < 900:
            log("stopping: only " + str(left) + " steps left")
            break
        info = {"attempt": attempt, "steps_left": left}
        report["attempts"].append(info)
        scene = scene_clouds()
        bottle = locate_bottle()
        excl = []
        if bottle is not None:
            excl.append((bottle["axis"][0], bottle["axis"][1], bottle["r"] + 0.006, bottle["top"] + 0.02))
        bowl = locate_bowl(excl)
        if bowl is None:
            info["bowl"] = "not found"
            log("bowl not found")
            break
        table_z = estimate_table(scene["clouds"], bowl["c"], bowl["bottom"])
        bowl["base"] = max(table_z, bowl["bottom"] - 0.004)
        bowl_cyl = (bowl["c"][0], bowl["c"][1], bowl["R"] + 0.015, bowl["top"] + 0.015)
        plate = locate_plate(bowl["c"], table_z, excl + [bowl_cyl])
        if plate_memory is not None:
            if plate is None or dist2(plate["c"], plate_memory["c"]) > 0.05:
                plate = plate_memory
        if plate is None:
            info["plate"] = "not found"
            log("plate not found")
            break
        plate_memory = plate
        if bottle is not None and not finalize_bottle(bottle, table_z, plate):
            log("the bottle seen does not stand on the table; ignored")
            bottle = None
        if bottle is None:
            bottle = tall_on_plate(scene, plate, table_z, [bowl_cyl])
        info["bowl"] = {
            "c": r4(bowl["c"]),
            "R": round(bowl["R"], 4),
            "top": round(bowl["top"], 4),
            "bottom": round(bowl["bottom"], 4),
            "H": round(bowl["H"], 4),
            "src": bowl["src"],
        }
        info["plate"] = {
            "c": r4(plate["c"]),
            "support": round(plate["support"], 4),
            "span": round(plate["span"], 4),
            "red": round(plate["red"], 4),
            "src": plate["src"],
        }
        info["bottle"] = bottle_text(bottle)
        info["table_z"] = round(table_z, 4)
        gap = dist2(bowl["c"], plate["c"])
        info["bowl_plate_distance"] = round(gap, 4)
        log("bowl " + fmt(bowl["c"]) + " plate " + fmt(plate["c"]) + " distance " + str(round(gap, 4)))
        if placed_once and gap < 0.06:
            log("the bowl rests on the plate")
            report["verified_on_plate"] = True
            break
        if first_height is None:
            first_height = bowl["H"]
        elif abs(bowl["H"] - first_height) > 0.025:
            log("the bowl no longer looks upright; not retrying")
            break

        reasons = bottle_conflict(bottle, bowl, plate)
        plate["c_place"] = placement_center(plate, bottle)
        side = choose_side(bowl, plate, scene, table_z, tried, info, [])
        if bottle is not None and not reasons and side["blocked"]:
            freed = choose_side(
                bowl,
                plate,
                scene,
                table_z,
                tried,
                None,
                [(bottle["axis"][0], bottle["axis"][1], bottle["r"] + 0.02, bottle["top"] + 0.03)],
            )
            if not freed["blocked"]:
                reasons.append("in the way of every rim grasp")
        if reasons:
            info["bottle_reasons"] = reasons
            log("bottle to be moved: " + ", ".join(reasons))
            if bottle_moves < 2 and left > 1500 and not placed_once:
                bottle_moves += 1
                relocate_bottle(bottle, bowl, plate, scene, table_z, info)
                go_home_safe()
                hold(10, 1.0)
                # The plate is seen afresh once nothing stands on it any more.
                plate_memory = None
                continue
            if "on or at the plate" in reasons:
                log("the plate stays occupied; the bowl is not placed")
                break
        occupied = plate_occupied(scene, plate, bowl, table_z, [bowl_cyl])
        info["plate_occupied_points"] = occupied
        if occupied >= 8:
            log("something stands on the plate; the bowl is not placed")
            break

        grasp = do_pick(bowl, side, scene["clouds"], table_z, info)
        if grasp is None:
            tried.append(side["name"])
            go_home_safe()
            continue
        placed = do_place(grasp, bowl, plate, scene["clouds"], table_z, info)
        go_home_safe()
        hold(10, 1.0)
        if placed:
            placed_once = True
        else:
            tried.append(side["name"])
    if placed_once and "verified_on_plate" not in report and not flags["over"]:
        final_bowl = locate_bowl([])
        if final_bowl is not None and plate_memory is not None:
            report["final_bowl_plate_distance"] = round(dist2(final_bowl["c"], plate_memory["c"]), 4)
    if bottle_moves > 0 and not flags["over"]:
        final_bottle = locate_bottle()
        if final_bottle is not None:
            report["bottle_final"] = {
                "axis": r4(final_bottle["axis"]),
                "top": round(final_bottle["top"], 4),
                "H": round(final_bottle["H"], 4),
            }
    report["placed"] = placed_once
    report["bottle_moves"] = bottle_moves
    report["steps_left_at_end"] = steps_left()


try:
    main()
except Exception as exc:
    report["error"] = "program exception: " + str(exc)
    print(report["error"])

result = report
