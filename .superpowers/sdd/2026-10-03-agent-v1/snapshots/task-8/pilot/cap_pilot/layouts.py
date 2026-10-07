"""Layout generation, cheap clearance proxy, band stratification, paired variants, role swap, splits (no simulator)."""
from __future__ import annotations
import json
import os
from dataclasses import dataclass, asdict
import numpy as np
from cap_pilot.geometry2d import rect, signed_distance, sweep_rects, SweepGeom
from cap_pilot.scenecfg import SceneConfig, SCENE1


@dataclass(frozen=True)
class ObjectSpec:
    name: str
    half_xy: tuple      # footprint half extents at layout yaw 0 (metres)
    height: float


@dataclass(frozen=True)
class GripperGeom:
    finger_len: float            # finger sweep along the closing axis (outer finger faces, fully open)
    finger_w: float              # finger sweep across the closing axis
    hand_len: float              # hand body along the closing axis
    hand_w: float                # hand body across the closing axis
    hand_bottom_above_tcp: float
    fingertip_below_pad: float

    def sweep(self) -> SweepGeom:
        return SweepGeom(self.finger_len, self.finger_w, self.hand_len, self.hand_w)


# measured on the robosuite Panda gripper (collision.py); the harness overrides with live measurements
DEFAULT_GRIPPER = GripperGeom(finger_len=0.135, finger_w=0.03, hand_len=0.204, hand_w=0.063,
                              hand_bottom_above_tcp=0.031, fingertip_below_pad=0.0092)

SPECS = {
    "cream_cheese_1": ObjectSpec("cream_cheese_1", (0.0406, 0.0213), 0.018),
    "alphabet_soup_1": ObjectSpec("alphabet_soup_1", (0.031, 0.031), 0.076),
    "tomato_sauce_1": ObjectSpec("tomato_sauce_1", (0.031, 0.031), 0.076),
    "ketchup_1": ObjectSpec("ketchup_1", (0.019, 0.028), 0.146),
    "basket_1": ObjectSpec("basket_1", (0.079, 0.085), 0.14),
}
BOX_LIKE = {"cream_cheese_1"}
BOX_OFFSETS = (0.0, 0.02, -0.02)
CYL_CLOSING_ANGLES = (0.0, np.pi / 4, np.pi / 2, 3 * np.pi / 4)
WORKSPACE = (-0.18, 0.12, -0.16, 0.10)          # x_min, x_max, y_min, y_max for T, O1, O2
KETCHUP_POSE = (-0.30, -0.42, 0.0)
BASKET_XY = (-0.0077, 0.2545)
P_CENTER, P_HALF, P_MARGIN = (0.0, -0.30), 0.06, 0.03
ROLE_SETS = {"standard": ("cream_cheese_1", ("alphabet_soup_1", "tomato_sauce_1")),
             "swap": ("alphabet_soup_1", ("cream_cheese_1", "tomato_sauce_1"))}
BANDS = [("blocked", -np.inf, 0.0), ("tight", 0.0, 0.02), ("near", 0.02, 0.06), ("free", 0.06, np.inf)]
GRASP_MARGINS = dict(fingertip_table=0.001, hand_object=0.006, pad_overlap=0.004)   # mirror PrimitiveParams


_LOADED: dict = {}      # the active scene's measured specs (scripts/measure_specs.py); empty for scene 1, whose constants are SPECS


def load_specs(config: SceneConfig) -> dict:
    """Activate the scene's measured specs (replacing any previously loaded scene); scene 1 keeps its constants. Returns the active table."""
    _LOADED.clear()
    if config.specs_json and os.path.exists(config.specs_json):
        for n, d in json.load(open(config.specs_json)).items():
            _LOADED[n] = ObjectSpec(n, (float(d["half_xy"][0]), float(d["half_xy"][1])), float(d["height"]))
    return {**SPECS, **_LOADED}


def spec(name: str) -> ObjectSpec:
    """The active spec of an object: the loaded scene's measurement, else the scene-1 constant."""
    return _LOADED.get(name) or SPECS[name]


def is_box_like(name: str, config: SceneConfig = SCENE1) -> bool:
    return name in config.box_like


@dataclass
class Layout:
    layout_id: str
    parent_id: str
    variant: str
    role_set: str
    target: str
    neighbors: tuple
    poses: dict           # name -> (x, y, yaw) for target and neighbours
    band: str
    clearance: float
    seed: int

    def to_dict(self):
        d = asdict(self)
        d["neighbors"] = list(self.neighbors)
        d["poses"] = {k: [float(v) for v in vals] for k, vals in self.poses.items()}
        return d

    @staticmethod
    def from_dict(d):
        d = dict(d)
        d["neighbors"] = tuple(d["neighbors"])
        d["poses"] = {k: tuple(v) for k, v in d["poses"].items()}
        return Layout(**d)


def footprint(name: str, pose) -> np.ndarray:
    hx, hy = spec(name).half_xy
    x, y, yaw = pose
    return rect(x, y, hx, hy, yaw)


def band_of(c: float) -> str:
    for b, lo, hi in BANDS:
        if lo <= c < hi:
            return b
    return "free"


def grasp_tcp_height_above_table(height: float, is_box: bool, g: GripperGeom) -> float:
    """Same rule as Primitive.grasp_height, expressed relative to the table top."""
    lo = max(g.fingertip_below_pad + GRASP_MARGINS["fingertip_table"], height - g.hand_bottom_above_tcp + GRASP_MARGINS["hand_object"])
    hi = height - GRASP_MARGINS["pad_overlap"]
    pref = hi if is_box else height / 2
    return float(max(lo, min(pref, hi)))


def candidate_closing_angles(target: str, pose, config: SceneConfig = SCENE1) -> list:
    """(closing_angle, tcp_xy) per grasp candidate, mirroring Primitive.candidates + grasp_geometry."""
    x, y, yaw = pose
    out = []
    if is_box_like(target, config):
        c, s = np.cos(yaw), np.sin(yaw)
        for off in BOX_OFFSETS:
            out.append((yaw + np.pi / 2, np.array([x + off * c, y + off * s])))
    else:
        for a in CYL_CLOSING_ANGLES:
            out.append((a, np.array([x, y])))
    return out


def clearance_proxy(target: str, poses: dict, g: GripperGeom, config: SceneConfig = SCENE1):
    """Best-candidate clearance: max over candidates of min over neighbours of the signed 2D distance between the
    finger sweep (always) / hand body (only against neighbours taller than the hand bottom) and the neighbour footprint."""
    sp = spec(target)
    tcp_h = grasp_tcp_height_above_table(sp.height, is_box_like(target, config), g)
    hand_bottom_h = tcp_h + g.hand_bottom_above_tcp
    fingertip_h = tcp_h - g.fingertip_below_pad          # neighbours lower than this pass under the open fingers
    sweep = g.sweep()
    per = []
    for ang, tcp in candidate_closing_angles(target, poses[target], config):
        f_rect, h_rect = sweep_rects(tcp, ang, sweep)
        fmin, hmin = np.inf, np.inf
        for n, pose in poses.items():
            if n == target:
                continue
            fp = footprint(n, pose)
            if spec(n).height > fingertip_h:
                fmin = min(fmin, signed_distance(f_rect, fp))
            if spec(n).height > hand_bottom_h:
                hmin = min(hmin, signed_distance(h_rect, fp))
        fmin = fmin if np.isfinite(fmin) else 1.0
        hmin = hmin if np.isfinite(hmin) else 1.0
        per.append({"angle": float(ang), "finger": float(fmin), "hand": float(hmin), "clr": float(min(fmin, hmin))})
    return max(p["clr"] for p in per), per


def full_poses(layout_poses: dict, config: SceneConfig = SCENE1) -> dict:
    """Layout poses plus the fixtures and the parked graspables (every graspable outside the working set, at the scene's
    parking spots in name order). Scene 1: the ketchup at KETCHUP_POSE, the basket at BASKET_XY."""
    poses = dict(layout_poses)
    parked = [n for n in config.graspable if n not in layout_poses]
    if len(parked) > len(config.parking):
        raise ValueError(f"{len(parked)} objects to park but only {len(config.parking)} parking spots in scene {config.name}")
    for i, n in enumerate(parked):
        x, y = config.parking[i]
        poses[n] = (float(x), float(y), 0.0)
    poses["basket_1"] = (BASKET_XY[0], BASKET_XY[1], 0.0)
    return poses


def parked_names(poses: dict, config: SceneConfig = SCENE1) -> set:
    spots = {(float(x), float(y)) for x, y in config.parking}
    return {n for n in poses if n in config.graspable and (float(poses[n][0]), float(poses[n][1])) in spots}


def valid(poses: dict, config: SceneConfig = SCENE1, working=None) -> bool:
    """Working objects inside the workspace, clear of the P region and the basket; every pair of objects separated."""
    names = list(poses)
    p_rect = rect(P_CENTER[0], P_CENTER[1], P_HALF + P_MARGIN, P_HALF + P_MARGIN, 0.0)
    skip = set(config.fixtures) | (set(names) - set(working) if working is not None else parked_names(poses, config))
    for n in names:
        if n in skip:
            continue
        x, y, _ = poses[n]
        if not (WORKSPACE[0] <= x <= WORKSPACE[1] and WORKSPACE[2] <= y <= WORKSPACE[3]):
            return False
        fp = footprint(n, poses[n])
        if signed_distance(fp, p_rect) < 0.0:
            return False
        if signed_distance(fp, footprint("basket_1", poses["basket_1"])) < 0.02:
            return False
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if signed_distance(footprint(a, poses[a]), footprint(b, poses[b])) < 0.005:
                return False
    return True


def _sample_neighbor(rng, target_pose):
    d = rng.uniform(0.045, 0.22)
    ang = rng.uniform(-np.pi, np.pi)
    return (target_pose[0] + d * np.cos(ang), target_pose[1] + d * np.sin(ang), rng.uniform(-np.pi, np.pi))


def sample_parent(rng, role_set: str, band: str, g: GripperGeom, max_tries: int = 5000):
    """Scene-1 parent for a named role set (kept for `generate`)."""
    target, (o1, o2) = ROLE_SETS[role_set]
    lay = sample_parent_for(rng, target, (o1, o2), band, g, SCENE1, max_tries)
    if lay is not None:
        lay.role_set = role_set
    return lay


def sample_parent_for(rng, target: str, neighbors, band: str, g: GripperGeom, config: SceneConfig = SCENE1, max_tries: int = 5000):
    o1, o2 = neighbors
    for _ in range(max_tries):
        tp = (rng.uniform(WORKSPACE[0], WORKSPACE[1]), rng.uniform(WORKSPACE[2], WORKSPACE[3]), rng.uniform(-np.pi, np.pi))
        lay = {target: tp, o1: _sample_neighbor(rng, tp), o2: _sample_neighbor(rng, tp)}
        poses = full_poses(lay, config)
        if not valid(poses, config, working=set(lay)):
            continue
        c, _ = clearance_proxy(target, poses, g, config)
        if band_of(c) == band:
            return Layout("", "", "A", f"target:{target}", target, (o1, o2), lay, band, float(c), 0)
    return None


def make_variant(layout: Layout, rng, g: GripperGeom, max_tries: int = 300, config: SceneConfig = SCENE1):
    """Variant B: same target and one neighbour, the other neighbour re-sampled to change the band if possible."""
    target = layout.target
    moving = layout.neighbors[0] if rng.uniform() < 0.5 else layout.neighbors[1]
    fallback = None
    for _ in range(max_tries):
        lay = dict(layout.poses)
        lay[moving] = _sample_neighbor(rng, layout.poses[target])
        poses = full_poses(lay, config)
        if not valid(poses, config, working=set(lay)):
            continue
        c, _ = clearance_proxy(target, poses, g, config)
        cand = Layout(layout.parent_id + "B", layout.parent_id, "B", layout.role_set, target, layout.neighbors, lay, band_of(c), float(c), layout.seed)
        if band_of(c) != layout.band:
            return cand
        if fallback is None:
            fallback = cand
    return fallback


def generate(n_by_band: dict, role_set: str, seed: int, g: GripperGeom) -> list:
    out = []
    k = 0
    for band, n in n_by_band.items():
        for _ in range(n):
            rng = np.random.default_rng([seed, k, 0 if role_set == "standard" else 1])
            a = sample_parent(rng, role_set, band, g)
            if a is None:
                raise RuntimeError(f"could not sample a layout in band {band}")
            pid = f"{role_set}-{seed}-{k:03d}"
            a.layout_id, a.parent_id, a.seed = pid + "A", pid, seed
            b = make_variant(a, rng, g)
            if b is None:
                raise RuntimeError(f"could not pair {pid}")
            out += [a, b]
            k += 1
    return out


def generate_targets(config: SceneConfig, targets, n_by_band: dict, seed: int, g: GripperGeom) -> list:
    """Per target and band: two neighbours drawn without replacement from the other graspables, a parent and its B variant."""
    out = []
    k = 0
    for target in targets:
        pool = [n for n in config.graspable if n != target]
        for band, n in n_by_band.items():
            for _ in range(n):
                rng = np.random.default_rng([seed, k, 2])
                a = None
                for _draw in range(60):          # a band may be unreachable with a given neighbour pair (a tall target is blocked only by tall neighbours)
                    nbrs = tuple(str(x) for x in rng.choice(pool, size=2, replace=False))
                    a = sample_parent_for(rng, target, nbrs, band, g, config, max_tries=2000)
                    if a is not None:
                        break
                if a is None:
                    raise RuntimeError(f"could not sample {target} in band {band}")
                pid = f"{config.name}-{target}-{seed}-{k:03d}"
                a.layout_id, a.parent_id, a.seed = pid + "A", pid, seed
                b = make_variant(a, rng, g, config=config)
                if b is None:
                    raise RuntimeError(f"could not pair {pid}")
                out += [a, b]
                k += 1
    return out


def make_splits_stratified(parents_by_band: dict, sizes: tuple, seed: int) -> dict:
    """Allocate parents to train/val/test keeping every band's share in every split (largest-remainder rounding,
    then a deterministic fix-up so the split sizes are met exactly). Order of bands and parents is sorted first so the
    result depends only on the seed."""
    rng = np.random.default_rng(seed)
    total = sum(len(v) for v in parents_by_band.values())
    assert sum(sizes) == total, (sizes, total)
    names = ("train", "val", "test")
    quota = {}
    for b in sorted(parents_by_band):
        n_b = len(parents_by_band[b])
        raw = [n_b * sz / total for sz in sizes]
        base = [int(np.floor(x)) for x in raw]
        rem = n_b - sum(base)
        order = np.argsort([-(x - np.floor(x)) for x in raw], kind="stable")
        for i in order[:rem]:
            base[i] += 1
        quota[b] = base
    # fix split totals by moving single parents between splits of the largest bands (deterministic)
    for si, sz in enumerate(sizes):
        while sum(q[si] for q in quota.values()) != sz:
            diff = sz - sum(q[si] for q in quota.values())
            for sj in range(len(sizes)):
                if sj == si or diff == 0:
                    continue
                excess = sum(q[sj] for q in quota.values()) - sizes[sj]
                if (diff > 0 and excess > 0) or (diff < 0 and excess < 0):
                    b = max(sorted(quota), key=lambda b: quota[b][sj] if diff > 0 else quota[b][si])
                    step = 1 if diff > 0 else -1
                    quota[b][si] += step; quota[b][sj] -= step
                    break
            else:
                break
    out = {n: [] for n in names}
    for b in sorted(parents_by_band):
        ps = sorted(parents_by_band[b])
        rng.shuffle(ps)
        i = 0
        for si, n in enumerate(names):
            out[n] += ps[i:i + quota[b][si]]
            i += quota[b][si]
    return out


def make_splits(parents, n_train: int, n_val: int, n_test: int, seed: int) -> dict:
    rng = np.random.default_rng(seed)
    p = list(parents)
    rng.shuffle(p)
    return {"train": p[:n_train], "val": p[n_train:n_train + n_val], "test": p[n_train + n_val:n_train + n_val + n_test]}


def save(layouts, path):
    with open(path, "w") as f:
        json.dump([l.to_dict() for l in layouts], f, indent=1)


def load(path):
    with open(path) as f:
        return [Layout.from_dict(d) for d in json.load(f)]
