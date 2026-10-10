"""Layouts for the kitchen drawer family F-K1 (design notes Section 2; pre-declaration Section 2): zones S (the drawer's sweep) and R (the
bounded temporary-placement zone), parent layouts with the placed object X, the obstacles O1 (in the sweep with probability 0.5, banded by
its clearance to the swept box), O2 (within band distance of X's grasp), O3, an optional hidden object H inside the target drawer, B
variants and k perturbations. Geometry from `cap_pilot.layouts` / `geometry2d`; the specs are scene 2's (load_specs(KITCHEN_B))."""
from __future__ import annotations
import json
from dataclasses import dataclass, asdict
import numpy as np
from cap_pilot.layouts import spec, footprint, band_of, clearance_proxy, GripperGeom, DEFAULT_GRIPPER
from cap_pilot.geometry2d import rect, signed_distance
from cap_pilot.primitive import stable_seed
from cap_pilot.kitchen.scenecfg_kitchen import KitchenConfig, KITCHEN_B

TABLE_HALF = (0.5, 0.6)          # kitchen table half extents (x, y); top at z 0.90 (G0-1)
CAB_MARGIN = 0.03                # footprint clearance from the cabinet body
SEP = 0.005                      # minimal footprint separation
# R: the bounded temporary-placement zone [to fix at G0 from the reach grid]; defaults are the design proposal
R_DEFAULT = (-0.40, 0.08, -0.12, 0.30)      # x_lo, x_hi, y_lo, y_hi (world); fixed at G0 from the reach grid (graspable points in front of the cabinet)
R_TMP_DEFAULT = (-0.26, 0.08, -0.12, 0.06)  # the bounded temporary-placement zone (a sub-zone of R beside the sweep zone, fixed at G0 so that placements are tight)
# the hand's and arm's approach corridor per level, measured at G0-8 (Amendment 4): the counter positions where a single 14.6 cm bottle makes
# the open plan infeasible, on a 5 cm grid, grown by the bottle's half width; the arm swings lower for the middle drawer, hence its wider box
CORRIDOR_BY_LEVEL = {"top": (-0.17, 0.03, -0.23, 0.22), "middle": (-0.20, 0.07, -0.23, 0.27), "bottom": (-0.20, 0.07, -0.23, 0.27)}


@dataclass
class Zones:
    level: str
    r_box: tuple                 # (x_lo, x_hi, y_lo, y_hi) of R before exclusions
    s_box: tuple                 # the sweep zone S (world axis-aligned)
    cab_box: tuple               # cabinet footprint plus margin
    sweep_rect: np.ndarray       # polygon of the swept box (for signed clearances)
    corridor_box: tuple = None   # the hand's approach corridor to the handle (K0 states keep every object out of it)
    r_tmp_box: tuple = None      # the temporary-placement zone for relocated objects (bounded by design: the family's premise)

    def in_r_tmp(self, fp: np.ndarray) -> bool:
        x_lo, x_hi, y_lo, y_hi = self.r_tmp_box if self.r_tmp_box is not None else self.r_box
        return bool(fp[:, 0].min() >= x_lo and fp[:, 0].max() <= x_hi and fp[:, 1].min() >= y_lo and fp[:, 1].max() <= y_hi)

    def in_r(self, fp: np.ndarray) -> bool:
        x_lo, x_hi, y_lo, y_hi = self.r_box
        return bool(fp[:, 0].min() >= x_lo and fp[:, 0].max() <= x_hi and fp[:, 1].min() >= y_lo and fp[:, 1].max() <= y_hi)

    def in_s(self, fp: np.ndarray) -> bool:
        return signed_distance(fp, box_rect(self.s_box)) < 0.0

    def in_cab(self, fp: np.ndarray) -> bool:
        return signed_distance(fp, box_rect(self.cab_box)) < 0.0

    def in_corridor(self, fp: np.ndarray) -> bool:
        return self.corridor_box is not None and signed_distance(fp, box_rect(self.corridor_box)) < 0.0

    def sweep_clearance(self, fp: np.ndarray) -> float:
        return float(signed_distance(fp, self.sweep_rect))


def box_rect(box) -> np.ndarray:
    x_lo, x_hi, y_lo, y_hi = box
    return rect((x_lo + x_hi) / 2, (y_lo + y_hi) / 2, (x_hi - x_lo) / 2, (y_hi - y_lo) / 2, 0.0)


def zones_from_scene(scene, level: str, q_target: float = -0.15, r_box=R_DEFAULT, hand_clearance: float = 0.03, corridor_len: float = 0.38, r_tmp_box=R_TMP_DEFAULT) -> Zones:
    """S from the cabinet model: across the axis the cabinet's width plus 2 cm; along the outward direction from the closed face to the open
    handle bar plus `hand_clearance`. The swept box (for clearances) is the same without the hand clearance."""
    cab = scene.cabinet; dr = cab.drawers[level]
    outward = -cab.axis
    assert abs(outward[1]) > 0.99, "zones assume the drawers open along world y (the KITCHEN_SCENE cabinet at yaw pi)"
    sgn = 1.0 if outward[1] > 0 else -1.0
    face0 = cab.face_pos(level, 0.0)[1]
    bar_open = cab.bar_pos(level, q_target)[1] + sgn * dr.bar_aabb0[1][1] - sgn * dr.bar_aabb0[0][1]   # outer edge of the bar when open
    bar_open = cab.bar_pos(level, q_target)[1] + sgn * float(dr.bar_aabb0[1][1] - dr.bar_aabb0[0][1]) / 2
    x_c = float(cab.pos[0]); hw = cab.half_width_x
    y_lo, y_hi = sorted([face0 - sgn * 0.01, bar_open + sgn * hand_clearance])
    s_box = (x_c - hw - 0.02, x_c + hw + 0.02, y_lo, y_hi)
    sy_lo, sy_hi = sorted([face0, bar_open])
    sweep_rect = box_rect((x_c - hw, x_c + hw, sy_lo, sy_hi))
    lo = min(float(cab.pos[1]) - sgn * 0.0, face0); hi = max(float(cab.pos[1]) - sgn * 0.0, face0)
    # cabinet footprint along y: from the back of the base geoms to the closed face
    ys = [a for g in cab.base_geoms for a in (scene._geom_world_aabb(g)[0][1], scene._geom_world_aabb(g)[1][1])]
    cab_box = (x_c - hw - CAB_MARGIN, x_c + hw + CAB_MARGIN, min(ys) - CAB_MARGIN, max(max(ys), face0) + CAB_MARGIN)
    corridor = CORRIDOR_BY_LEVEL.get(level) or (x_c - hw - 0.02, x_c + hw + 0.02, *sorted([face0 - sgn * 0.01, face0 + sgn * corridor_len]))
    return Zones(level, tuple(float(v) for v in r_box), tuple(float(v) for v in s_box), tuple(float(v) for v in cab_box), sweep_rect, tuple(float(v) for v in corridor),
                 tuple(float(v) for v in r_tmp_box))


@dataclass
class DrawerLayout:
    layout_id: str
    parent_id: str
    variant: str
    level: str
    target: str                  # X, the object to place into the drawer
    neighbors: tuple             # (O1, O2, O3)
    poses: dict                  # name -> (x, y, yaw); the hidden object's pose is its position inside the drawer (region centre, closed)
    hidden: str | None
    o1_in_sweep: bool
    sweep_band: str              # band of O1's clearance to the swept box (free when O1 is outside S)
    sweep_clearance: float
    grasp_band: str              # band of X's grasp clearance (as the living-room generator)
    grasp_clearance: float
    seed: int

    def to_dict(self):
        d = asdict(self); d["neighbors"] = list(self.neighbors); d["poses"] = {k: [float(v) for v in vals] for k, vals in self.poses.items()}; return d

    @staticmethod
    def from_dict(d):
        d = dict(d); d["neighbors"] = tuple(d["neighbors"]); d["poses"] = {k: tuple(v) for k, v in d["poses"].items()}; return DrawerLayout(**d)


def on_table(fp: np.ndarray) -> bool:
    return bool(np.all(np.abs(fp[:, 0]) <= TABLE_HALF[0]) and np.all(np.abs(fp[:, 1]) <= TABLE_HALF[1]))


def valid_poses(poses: dict, zones: Zones, allow_in_s=(), hidden: str | None = None) -> bool:
    names = [n for n in poses if n != hidden]
    for n in names:
        fp = footprint(n, poses[n])
        if not on_table(fp) or zones.in_cab(fp):
            return False
        if n not in allow_in_s and zones.in_s(fp):
            return False
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if signed_distance(footprint(a, poses[a]), footprint(b, poses[b])) < SEP:
                return False
    return True


def _uniform_in_r(rng, zones: Zones, name: str, tries: int = 200):
    x_lo, x_hi, y_lo, y_hi = zones.r_box
    for _ in range(tries):
        pose = (rng.uniform(x_lo, x_hi), rng.uniform(y_lo, y_hi), rng.uniform(-np.pi, np.pi))
        fp = footprint(name, pose)
        if zones.in_r(fp) and not zones.in_s(fp) and not zones.in_cab(fp):
            return pose
    return None


def _near(rng, pose, d_lo=0.045, d_hi=0.22):
    d = rng.uniform(d_lo, d_hi); ang = rng.uniform(-np.pi, np.pi)
    return (pose[0] + d * np.cos(ang), pose[1] + d * np.sin(ang), rng.uniform(-np.pi, np.pi))


def _in_sweep_band(rng, zones: Zones, name: str, band: str, tries: int = 400):
    """O1 in or near the sweep zone with its clearance to the swept box in `band`."""
    x_lo, x_hi, y_lo, y_hi = zones.s_box
    for _ in range(tries):
        pose = (rng.uniform(x_lo - 0.08, x_hi + 0.08), rng.uniform(y_lo - 0.02, y_hi + 0.08), rng.uniform(-np.pi, np.pi))
        fp = footprint(name, pose)
        if not on_table(fp) or zones.in_cab(fp):
            continue
        c = zones.sweep_clearance(fp)
        if band_of(c) == band and (zones.in_s(fp) or band != "blocked"):
            return pose, float(c)
    return None, None


def sample_parent(rng, zones: Zones, config: KitchenConfig, g: GripperGeom, level: str, sweep_band: str | None, hidden_p: float = 0.3,
                  cabinet_region_xy=None, max_tries: int = 3000, clear_corridor: bool = False) -> DrawerLayout | None:
    """One parent layout. `sweep_band` None: O1 outside S; else O1 placed so that its clearance to the swept box is in that band.
    `clear_corridor`: every object also stays out of the hand's approach corridor (the K0 states, which isolate the witnesses)."""
    low = list(config.low_objects)
    for _ in range(max_tries):
        X = str(rng.choice(low))
        hidden = None
        others_low = [n for n in low if n != X]
        if hidden_p > 0 and rng.uniform() < hidden_p and others_low:
            hidden = str(rng.choice(others_low))
        pool = [n for n in config.graspable if n not in (X, hidden)]
        o1, o2, o3 = (str(x) for x in rng.choice(pool, size=3, replace=False))
        px = _uniform_in_r(rng, zones, X)
        if px is None:
            continue
        poses = {X: px}
        if sweep_band is not None:
            p1, c1 = _in_sweep_band(rng, zones, o1, sweep_band)
            if p1 is None:
                continue
            poses[o1] = p1
        else:
            p1 = _uniform_in_r(rng, zones, o1)
            if p1 is None:
                continue
            poses[o1] = p1
        p2 = _near(rng, px)
        if not (zones.in_r(footprint(o2, p2)) and not zones.in_s(footprint(o2, p2))):
            continue
        poses[o2] = p2
        p3 = _uniform_in_r(rng, zones, o3)
        if p3 is None:
            continue
        poses[o3] = p3
        if hidden is not None:
            poses[hidden] = (float(cabinet_region_xy[0]), float(cabinet_region_xy[1]), 0.0) if cabinet_region_xy is not None else (0.0, -0.31, 0.0)
        if not valid_poses(poses, zones, allow_in_s=(o1,), hidden=hidden):
            continue
        if clear_corridor and any(zones.in_corridor(footprint(n, poses[n])) for n in poses if n != hidden):
            continue
        c_s = zones.sweep_clearance(footprint(o1, poses[o1]))
        working = {n: poses[n] for n in poses if n != hidden}
        c_g, _ = clearance_proxy(X, working, g, config)
        return DrawerLayout("", "", "A", level, X, (o1, o2, o3), poses, hidden, bool(zones.in_s(footprint(o1, poses[o1]))), band_of(c_s), float(c_s), band_of(c_g), float(c_g), 0)
    return None


def make_variant(layout: DrawerLayout, rng, zones: Zones, config: KitchenConfig, g: GripperGeom, max_tries: int = 300) -> DrawerLayout | None:
    """Variant B: O2 re-sampled near X to change the grasp band when possible."""
    X, (o1, o2, o3) = layout.target, layout.neighbors
    fallback = None
    for _ in range(max_tries):
        poses = dict(layout.poses)
        poses[o2] = _near(rng, poses[X])
        if not (zones.in_r(footprint(o2, poses[o2])) and not zones.in_s(footprint(o2, poses[o2]))):
            continue
        if not valid_poses(poses, zones, allow_in_s=(o1,), hidden=layout.hidden):
            continue
        working = {n: poses[n] for n in poses if n != layout.hidden}
        c_g, _ = clearance_proxy(X, working, g, config)
        cand = DrawerLayout(layout.parent_id + "B", layout.parent_id, "B", layout.level, X, layout.neighbors, poses, layout.hidden, layout.o1_in_sweep,
                            layout.sweep_band, layout.sweep_clearance, band_of(c_g), float(c_g), layout.seed)
        if band_of(c_g) != layout.grasp_band:
            return cand
        if fallback is None:
            fallback = cand
    return fallback


def generate(config: KitchenConfig, zones_by_level: dict, n_parents: int, seed: int, g: GripperGeom, hidden_p: float = 0.3, sweep_p: float = 0.5,
             region_xy_by_level: dict | None = None, bands=("blocked", "tight", "near", "free")) -> list:
    """Per level: n_parents parents (O1 in the sweep for a share sweep_p, cycling the bands) and their B variants."""
    out = []
    for level, zones in zones_by_level.items():
        k = 0
        for i in range(n_parents):
            rng = np.random.default_rng([seed, list(config.levels).index(level), i])   # deterministic across processes (str hash is salted per process)
            band = bands[i % len(bands)] if rng.uniform() < sweep_p else None
            a = None
            for _ in range(20):
                a = sample_parent(rng, zones, config, g, level, band, hidden_p, (region_xy_by_level or {}).get(level))
                if a is not None:
                    break
            if a is None:
                raise RuntimeError(f"could not sample level {level} band {band} (parent {i})")
            pid = f"{config.name}-{level}-{seed}-{k:03d}"
            a.layout_id, a.parent_id, a.seed = pid + "A", pid, seed
            b = make_variant(a, rng, zones, config, g)
            out.append(a)
            if b is not None:
                out.append(b)
            k += 1
    return out


def perturb(layout: DrawerLayout, k: int, home_q, config: KitchenConfig):
    """The pilot's per-repetition jitter (+-3 mm, +-2 deg, +-0.005 rad); parked objects at the config's spots in name order."""
    rng = np.random.default_rng(stable_seed(layout.layout_id, k))
    poses = {}
    for n, (x, y, yaw) in layout.poses.items():
        poses[n] = (x + rng.uniform(-0.003, 0.003), y + rng.uniform(-0.003, 0.003), yaw + np.radians(rng.uniform(-2.0, 2.0)))
    parked = [n for n in config.graspable if n not in poses]
    if len(parked) > len(config.parking):
        raise ValueError(f"{len(parked)} objects to park, {len(config.parking)} spots")
    for i, n in enumerate(parked):
        poses[n] = (float(config.parking[i][0]), float(config.parking[i][1]), 0.0)
    robot_q = np.asarray(home_q, float) + rng.uniform(-0.005, 0.005, 7)
    return poses, robot_q, rng


def save(layouts, path):
    json.dump([l.to_dict() for l in layouts], open(path, "w"), indent=1)


def load(path):
    return [DrawerLayout.from_dict(d) for d in json.load(open(path))]


def temporary_placements(rng, zones: Zones, obj: str, poses: dict, n: int = 24, max_draws: int = 200, margin: float = 0.02) -> list:
    """Candidate temporary placements (x, y) for `obj` inside R, outside S and the cabinet, clear of every other footprint by `margin`
    (T-X2's sampler on the kitchen's bounded zone); uniform draws in the sampled order."""
    out = []
    others = {k: v for k, v in poses.items() if k != obj}
    x_lo, x_hi, y_lo, y_hi = zones.r_tmp_box if zones.r_tmp_box is not None else zones.r_box
    hx, hy = spec(obj).half_xy
    for _ in range(max_draws):
        if len(out) >= n:
            break
        pose = (rng.uniform(x_lo, x_hi), rng.uniform(y_lo, y_hi), 0.0)
        fp = footprint(obj, pose)
        if not (zones.in_r_tmp(fp) and not zones.in_s(fp) and not zones.in_cab(fp) and on_table(fp)):
            continue
        grown = rect(pose[0], pose[1], hx + margin, hy + margin, 0.0)
        if any(signed_distance(grown, footprint(k, v)) < 0.0 for k, v in others.items()):
            continue
        out.append((float(pose[0]), float(pose[1])))
    return out
