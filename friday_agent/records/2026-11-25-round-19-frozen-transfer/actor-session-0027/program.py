import math

# Put the bowl on the plate.
# Perception: SAM3 text masks (agentview, merged with the wrist view when it agrees),
# checked by 3-D geometry. Grasp: top-down pinch of the bowl rim, on the side of the
# bowl with free room for the outer finger and the hand both at the bowl and at the
# plate. Every move is a slow minimum-jerk joint path through IK waypoints taken along
# straight Cartesian lines; the bowl is lifted vertically, carried above the tallest
# observed obstacle in the corridor and lowered to about 1 cm above the plate before release.

report = {"events": [], "attempts": []}
flags = {"over": False}
CFG = {"base": "robot_base", "dt": 0.05, "home": None}

PLACE_GAP = 0.010
GRIP_HELD_MIN = 0.012
HALF_PI = 0.5 * math.pi
BOWL_PROMPTS = ("bowl", "black bowl", "gray bowl", "silver bowl", "ceramic bowl")
PLATE_PROMPTS = ("plate", "white plate", "dinner plate", "round plate", "dish")
CAMERAS = ("agentview", "robot0_eye_in_hand")
DIRS = (
    {"name": "+y", "u": (0.0, 1.0), "psi": 0.0},
    {"name": "-y", "u": (0.0, -1.0), "psi": 0.0},
    {"name": "-x", "u": (-1.0, 0.0), "psi": HALF_PI},
    {"name": "+x", "u": (1.0, 0.0), "psi": HALF_PI},
)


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


def down_quat(psi):
    # Hand pointing straight down; psi is a yaw about the base z axis.
    # psi = 0 is the reset orientation: the fingers open along the base y axis.
    # psi = pi/2: the fingers open along the base x axis.
    return (0.0, math.cos(0.5 * psi), math.sin(0.5 * psi), 0.0)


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
    chain = [list(start)] + [list(node) for node in nodes]
    lengths = []
    total = 0.0
    for i in range(1, len(chain)):
        longest = 0.0
        for j in range(7):
            longest = max(longest, abs(chain[i][j] - chain[i - 1][j]))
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


def rise_to(z, grip, label):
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
    return move_through(targets, 0.02, grip, label)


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
    if flags["over"] or CFG["home"] is None:
        return
    if eef_now()[2] < 0.15:
        rise_to(0.17, 1.0, "rise before home")
    run_joint_path([CFG["home"]], 0.03, 1.0, "home")


# ---------------------------------------------------------------- perception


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


def gather(camera, prompts, accept, enough):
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
            d = describe(seg_points(candidate, camera))
            if d is None:
                continue
            entry = {"score": float(candidate.score), "prompt": prompt, "camera": camera, "d": d}
            found.append(entry)
            if accept(d) and entry["score"] >= enough:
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


def locate_bowl():
    first = best_of(gather("agentview", BOWL_PROMPTS, bowl_ok, 0.45), bowl_ok, no_bonus)
    ref = None
    if first is not None:
        ref = first["d"]["rim_c"]

    def near_ref(d):
        if not bowl_ok(d):
            return False
        if ref is None:
            return True
        return dist2(d["rim_c"], ref) < 0.06

    second = best_of(gather("robot0_eye_in_hand", BOWL_PROMPTS, near_ref, 0.45), near_ref, no_bonus)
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


def locate_plate(bowl_c):
    accept = plate_acceptor(bowl_c)
    first = best_of(gather("agentview", PLATE_PROMPTS, accept, 0.45), accept, red_bonus)
    ref = None
    if first is not None:
        ref = first["d"]["full_c"]

    def near_ref(d):
        if not accept(d):
            return False
        if ref is None:
            return True
        return dist2(d["full_c"], ref) < 0.06

    second = best_of(gather("robot0_eye_in_hand", PLATE_PROMPTS, near_ref, 0.45), near_ref, red_bonus)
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
    return {
        "c": [cx, cy],
        "support": support,
        "top": d["top"],
        "span": max(d["ex"], d["ey"]),
        "red": d["red"],
        "src": sources,
    }


def scene_clouds():
    clouds = []
    try:
        observation = get_observation()
    except Exception as exc:
        log("observation failed: " + str(exc))
        return clouds
    for camera in CAMERAS:
        try:
            depth = observation.cameras[camera].depth_m
            clouds.append(mask_to_point_cloud(depth > 0.0, camera))
        except Exception as exc:
            log("scene cloud failed for " + camera + ": " + str(exc))
    return clouds


def count_box(clouds, lo, hi):
    total = 0
    for cloud in clouds:
        try:
            total += len(crop_point_cloud(cloud, lo, hi).points)
        except Exception:
            pass
    return total


def dir_box(c, u, s0, s1, w, z0, z1):
    # Axis-aligned box from s0 to s1 along u (u is +-x or +-y) from c, +-w across.
    if abs(u[0]) > 0.5:
        if u[0] > 0:
            xlo = c[0] + s0
            xhi = c[0] + s1
        else:
            xlo = c[0] - s1
            xhi = c[0] - s0
        ylo = c[1] - w
        yhi = c[1] + w
    else:
        if u[1] > 0:
            ylo = c[1] + s0
            yhi = c[1] + s1
        else:
            ylo = c[1] - s1
            yhi = c[1] - s0
        xlo = c[0] - w
        xhi = c[0] + w
    return [xlo, ylo, z0], [xhi, yhi, z1]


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


# ---------------------------------------------------------------- task


def choose_side(bowl, plate, clouds, table_z, tried, info):
    c = bowl["c"]
    radius = bowl["R"]
    top = bowl["top"]
    rg = radius - 0.006
    gz = top - 0.008
    pz = plate["support"] + (gz - bowl["base"]) + PLACE_GAP
    pc = plate["c"]
    best = None
    best_cost = 1e9
    rows = []
    for side in DIRS:
        u = side["u"]
        lo, hi = dir_box(c, u, radius + 0.012, radius + 0.07, 0.025, table_z + 0.012, top + 0.08)
        n1 = count_box(clouds, lo, hi)
        lo, hi = dir_box(c, u, rg - 0.11, rg + 0.11, 0.045, gz + 0.025, table_z + 0.22)
        n2 = count_box(clouds, lo, hi)
        lo, hi = dir_box(pc, u, radius + 0.012, radius + 0.07, 0.025, pz - 0.035, pz + 0.08)
        n3 = count_box(clouds, lo, hi)
        lo, hi = dir_box(pc, u, rg - 0.11, rg + 0.11, 0.045, pz + 0.025, table_z + 0.22)
        n4 = count_box(clouds, lo, hi)
        cost = 0.0005 * (n1 + n2 + n3 + n4)
        if n1 >= 4:
            cost += 10.0
        if n3 >= 4:
            cost += 10.0
        if n2 >= 4:
            cost += 5.0
        if n4 >= 4:
            cost += 5.0
        reach = math.sqrt((c[0] + rg * u[0]) ** 2 + (c[1] + rg * u[1]) ** 2)
        reach += math.sqrt((pc[0] + rg * u[0]) ** 2 + (pc[1] + rg * u[1]) ** 2)
        cost += reach
        if side["psi"] != 0.0:
            cost += 0.15
        if side["name"] in tried:
            cost += 30.0
        rows.append(
            side["name"]
            + " pick "
            + str(n1)
            + "/"
            + str(n2)
            + " place "
            + str(n3)
            + "/"
            + str(n4)
            + " cost "
            + str(round(cost, 3))
        )
        if cost < best_cost:
            best_cost = cost
            best = side
    info["sides"] = rows
    info["side"] = best["name"]
    log("side " + best["name"] + " | " + " ; ".join(rows))
    return best


def abort_grasp():
    note(open_gripper(), "abort open")
    hold(4, 1.0)
    rise_to(eef_now()[2] + 0.10, 1.0, "abort rise")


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
    targets = []
    lift_start = [current[0], current[1], max(current[2], z_hi)]
    if current[2] < z_hi - 0.01:
        targets = targets + line_targets(current, lift_start, 0.0, 0.0, 0.05)
    targets = targets + line_targets(lift_start, [gx, gy, z_hi], 0.0, psi, 0.07)
    if not move_through(targets, 0.03, 1.0, "approach"):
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


def carry_path(current, carry_z, px, py, pre_z, psi):
    up = [current[0], current[1], carry_z]
    over = [px, py, carry_z]
    pre = [px, py, pre_z]
    targets = line_targets(current, up, psi, psi, 0.04)
    targets = targets + line_targets(up, over, psi, psi, 0.05)
    targets = targets + line_targets(over, pre, psi, psi, 0.04)
    return move_through(targets, 0.018, 0.0, "carry")


def put_back(grasp, psi):
    log("putting the bowl back down where it was taken")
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
    px = plate["c"][0] + grasp["off"][0]
    py = plate["c"][1] + grasp["off"][1]
    place_z = plate["support"] + hang + PLACE_GAP
    pre_z = place_z + 0.045
    obstacle = max_obstacle_z(
        clouds, bowl["c"], plate["c"], radius + 0.04, table_z + 0.06, table_z + 0.235, bowl["c"], radius + 0.02
    )
    current = eef_now()
    carry_z = max(table_z + 0.10, obstacle + 0.04) + hang
    carry_z = min(max(carry_z, pre_z + 0.02, current[2]), 0.40)
    info["place_target"] = r4([px, py, place_z])
    info["carry_z"] = round(carry_z, 4)
    info["corridor_obstacle_z"] = round(obstacle, 4)
    moved = carry_path(current, carry_z, px, py, pre_z, psi)
    if not moved:
        lower_z = max(pre_z + 0.02, table_z + 0.10 + hang)
        if lower_z < carry_z - 0.01:
            moved = carry_path(eef_now(), lower_z, px, py, pre_z, psi)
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


def main():
    state = get_robot_state()
    CFG["base"] = str(state.base_frame)
    CFG["home"] = [float(v) for v in state.joint_positions["primary"]]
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
    for attempt in range(3):
        if flags["over"]:
            break
        left = steps_left()
        if attempt > 0 and left < 900:
            log("stopping: only " + str(left) + " steps left")
            break
        info = {"attempt": attempt, "steps_left": left}
        report["attempts"].append(info)
        clouds = scene_clouds()
        bowl = locate_bowl()
        if bowl is None:
            info["bowl"] = "not found"
            log("bowl not found")
            break
        plate = locate_plate(bowl["c"])
        if plate_memory is not None:
            if plate is None or dist2(plate["c"], plate_memory["c"]) > 0.05:
                plate = plate_memory
        if plate is None:
            info["plate"] = "not found"
            log("plate not found")
            break
        plate_memory = plate
        table_z = estimate_table(clouds, bowl["c"], bowl["bottom"])
        bowl["base"] = max(table_z, bowl["bottom"] - 0.004)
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
        side = choose_side(bowl, plate, clouds, table_z, tried, info)
        grasp = do_pick(bowl, side, clouds, table_z, info)
        if grasp is None:
            tried.append(side["name"])
            go_home_safe()
            continue
        placed = do_place(grasp, bowl, plate, clouds, table_z, info)
        go_home_safe()
        hold(10, 1.0)
        if placed:
            placed_once = True
        else:
            tried.append(side["name"])
    if placed_once and "verified_on_plate" not in report and not flags["over"]:
        final_bowl = locate_bowl()
        if final_bowl is not None and plate_memory is not None:
            report["final_bowl_plate_distance"] = round(dist2(final_bowl["c"], plate_memory["c"]), 4)
    report["placed"] = placed_once
    report["steps_left_at_end"] = steps_left()


try:
    main()
except Exception as exc:
    report["error"] = "program exception: " + str(exc)
    print(report["error"])

result = report
