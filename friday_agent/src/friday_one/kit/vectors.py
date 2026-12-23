# Vector and rotation arithmetic on plain lists: 3-vectors [x, y, z] and unit quaternions [w, x, y, z] (the order the
# public tools use). Angles are radians unless a name says otherwise. Nothing here reads the scene.
import math


def kit_vec(value):
    """A vector of any length as a list of floats (from a list, a tuple or an array a tool returned)."""
    try:
        return [float(item) for item in value.tolist()]
    except Exception:
        return [float(item) for item in value]


def kit_add(a, b):
    """a + b, element by element."""
    return [float(x) + float(y) for x, y in zip(a, b)]


def kit_sub(a, b):
    """a - b, element by element."""
    return [float(x) - float(y) for x, y in zip(a, b)]


def kit_scale(a, factor):
    """a times a number."""
    return [float(x) * float(factor) for x in a]


def kit_dot(a, b):
    """The dot product."""
    return sum(float(x) * float(y) for x, y in zip(a, b))


def kit_cross(a, b):
    """The cross product of two 3-vectors."""
    return [
        float(a[1]) * float(b[2]) - float(a[2]) * float(b[1]),
        float(a[2]) * float(b[0]) - float(a[0]) * float(b[2]),
        float(a[0]) * float(b[1]) - float(a[1]) * float(b[0]),
    ]


def kit_norm(a):
    """The Euclidean length."""
    return math.sqrt(sum(float(x) * float(x) for x in a))


def kit_dist(a, b):
    """The Euclidean distance between two points."""
    return kit_norm(kit_sub(a, b))


def kit_unit(a):
    """a scaled to length 1; ValueError for a vector of length 0."""
    length = kit_norm(a)
    if length == 0.0:
        raise ValueError("a vector of length 0 has no direction")
    return [float(x) / length for x in a]


def kit_lerp(a, b, t):
    """The point a fraction t of the way from a to b (t = 0 gives a, t = 1 gives b)."""
    return [float(x) + (float(y) - float(x)) * float(t) for x, y in zip(a, b)]


def kit_deg(radians):
    """Radians to degrees."""
    return math.degrees(float(radians))


def kit_rad(degrees):
    """Degrees to radians."""
    return math.radians(float(degrees))


def kit_quat_unit(q):
    """q scaled to length 1; ValueError for a quaternion of length 0."""
    return kit_unit(q)


def kit_quat_mul(p, q):
    """The product p * q of two quaternions [w, x, y, z]: rotating by q, then by p."""
    pw, px, py, pz = [float(v) for v in p]
    qw, qx, qy, qz = [float(v) for v in q]
    return [
        pw * qw - px * qx - py * qy - pz * qz,
        pw * qx + px * qw + py * qz - pz * qy,
        pw * qy - px * qz + py * qw + pz * qx,
        pw * qz + px * qy - py * qx + pz * qw,
    ]


def kit_quat_conj(q):
    """The conjugate of a quaternion: the inverse rotation of a unit quaternion."""
    return [float(q[0]), -float(q[1]), -float(q[2]), -float(q[3])]


def kit_quat_rotate(q, v):
    """The 3-vector v rotated by the unit quaternion q."""
    turned = kit_quat_mul(kit_quat_mul(q, [0.0, float(v[0]), float(v[1]), float(v[2])]), kit_quat_conj(q))
    return turned[1:]


def kit_quat_axis_angle(axis, angle):
    """The unit quaternion of a rotation by `angle` radians about `axis` (any length but 0)."""
    unit = kit_unit(axis)
    half = float(angle) / 2.0
    return [math.cos(half), unit[0] * math.sin(half), unit[1] * math.sin(half), unit[2] * math.sin(half)]


def kit_quat_angle(p, q):
    """The angle in radians of the rotation that takes orientation p to orientation q (0 to pi)."""
    dot = abs(kit_dot(kit_quat_unit(p), kit_quat_unit(q)))
    return 2.0 * math.acos(min(1.0, dot))


def kit_quat_slerp(p, q, t):
    """The orientation a fraction t of the way from p to q along the shorter arc."""
    a, b = kit_quat_unit(p), kit_quat_unit(q)
    dot = kit_dot(a, b)
    if dot < 0.0:
        b, dot = kit_scale(b, -1.0), -dot
    if dot > 1.0 - 1e-9:
        return kit_quat_unit(kit_lerp(a, b, t))
    theta = math.acos(dot)
    first = math.sin((1.0 - float(t)) * theta) / math.sin(theta)
    second = math.sin(float(t) * theta) / math.sin(theta)
    return kit_add(kit_scale(a, first), kit_scale(b, second))


def kit_quat_matrix(q):
    """The 3 x 3 rotation matrix of a unit quaternion, as three rows; its columns are the rotated x, y and z axes."""
    w, x, y, z = kit_quat_unit(q)
    return [
        [1.0 - 2.0 * (y * y + z * z), 2.0 * (x * y - z * w), 2.0 * (x * z + y * w)],
        [2.0 * (x * y + z * w), 1.0 - 2.0 * (x * x + z * z), 2.0 * (y * z - x * w)],
        [2.0 * (x * z - y * w), 2.0 * (y * z + x * w), 1.0 - 2.0 * (x * x + y * y)],
    ]


def kit_matrix_quat(m):
    """The unit quaternion [w, x, y, z] of a 3 x 3 rotation matrix given as three rows."""
    r = [[float(v) for v in row] for row in m]
    trace = r[0][0] + r[1][1] + r[2][2]
    if trace > 0.0:
        s = math.sqrt(trace + 1.0) * 2.0
        q = [0.25 * s, (r[2][1] - r[1][2]) / s, (r[0][2] - r[2][0]) / s, (r[1][0] - r[0][1]) / s]
    elif r[0][0] > r[1][1] and r[0][0] > r[2][2]:
        s = math.sqrt(1.0 + r[0][0] - r[1][1] - r[2][2]) * 2.0
        q = [(r[2][1] - r[1][2]) / s, 0.25 * s, (r[0][1] + r[1][0]) / s, (r[0][2] + r[2][0]) / s]
    elif r[1][1] > r[2][2]:
        s = math.sqrt(1.0 + r[1][1] - r[0][0] - r[2][2]) * 2.0
        q = [(r[0][2] - r[2][0]) / s, (r[0][1] + r[1][0]) / s, 0.25 * s, (r[1][2] + r[2][1]) / s]
    else:
        s = math.sqrt(1.0 + r[2][2] - r[0][0] - r[1][1]) * 2.0
        q = [(r[1][0] - r[0][1]) / s, (r[0][2] + r[2][0]) / s, (r[1][2] + r[2][1]) / s, 0.25 * s]
    return kit_quat_unit(q)


def kit_axes(q):
    """The x, y and z axes of the frame of orientation q, each a unit 3-vector in the outer frame."""
    m = kit_quat_matrix(q)
    return [[m[0][i], m[1][i], m[2][i]] for i in range(3)]
