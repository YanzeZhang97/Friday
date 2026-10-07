"""Joint-space path planning with MuJoCo kinematic collision checks: straight line, via-lift, RRT-Connect + shortcut."""
from __future__ import annotations
import time
from dataclasses import dataclass
import numpy as np
from scipy.spatial.transform import Rotation as Rot, Slerp
from cap_pilot.kinematics import Kin, q_to_rot, rot_to_q
from cap_pilot.collision import KinematicWorld, CheckContext


@dataclass
class PlanResult:
    path: list | None
    method: str
    n_checks: int
    wall: float


def interpolate(q_from, q_to, res: float) -> list:
    q_from, q_to = np.asarray(q_from, float), np.asarray(q_to, float)
    n = max(2, int(np.ceil(np.abs(q_to - q_from).max() / res)) + 1)
    return [q_from + (q_to - q_from) * t for t in np.linspace(0.0, 1.0, n)]


class Planner:
    def __init__(self, kin: Kin, world: KinematicWorld, step_res: float = 0.05, rrt_nodes: int = 3000, rrt_step: float = 0.3):
        self.kin, self.world = kin, world
        self.res, self.rrt_nodes, self.rrt_step = step_res, rrt_nodes, rrt_step
        self.max_joint_jump = 0.3          # rad between consecutive Cartesian waypoints (branch-change guard)
        self.n_checks = 0

    # ------------------------------------------------------------------ primitives
    def _free(self, q, ctx: CheckContext) -> bool:
        self.n_checks += 1
        return self.world.check(q, ctx).free

    def check_path(self, q_from, q_to, ctx: CheckContext) -> bool:
        return all(self._free(q, ctx) for q in interpolate(q_from, q_to, self.res)[1:])

    def cartesian_path(self, tcp_from, tcp_to, quat, q_start, ctx: CheckContext | None, step: float = 0.01, quat_to=None) -> PlanResult:
        """Straight TCP line (orientation fixed, or slerped to quat_to); velocity-cost IK per waypoint; each waypoint checked."""
        t0 = time.time(); c0 = self.n_checks
        tcp_from, tcp_to = np.asarray(tcp_from, float), np.asarray(tcp_to, float)
        n = max(2, int(np.ceil(np.linalg.norm(tcp_to - tcp_from) / step)) + 1)
        if quat_to is not None:
            rots = Rot.concatenate([q_to_rot(quat), q_to_rot(quat_to)])
            n = max(n, int(np.ceil(np.degrees((rots[0].inv() * rots[1]).magnitude()) / 5.0)) + 1)   # <= 5 deg per waypoint
            slerp = Slerp([0.0, 1.0], rots)
        q = np.asarray(q_start, float)
        path = [q]
        for i in range(1, n):
            t = i / (n - 1)
            tcp = tcp_from + (tcp_to - tcp_from) * t
            wq = quat if quat_to is None else rot_to_q(slerp([t])[0])
            r = self.kin.ik_tcp(tcp, wq, prev=q)
            if not (r.pos_err < 0.006 and r.ang_err_deg < 4.0 and self.kin.within_limits(r.q)):
                return PlanResult(None, f"cartesian_ik_fail@{i}/{n}", self.n_checks - c0, time.time() - t0)
            if np.abs(r.q - q).max() > self.max_joint_jump:
                return PlanResult(None, f"cartesian_jump@{i}/{n}", self.n_checks - c0, time.time() - t0)
            if ctx is not None and not self._free(r.q, ctx):
                return PlanResult(None, f"cartesian_collision@{i}/{n}", self.n_checks - c0, time.time() - t0)
            path.append(r.q)
            q = r.q
        return PlanResult(path, "cartesian", self.n_checks - c0, time.time() - t0)

    # ------------------------------------------------------------------ joint-space planning
    def plan(self, q_from, q_to, ctx: CheckContext, lift_z: float | None, budget_s: float, seed: int) -> PlanResult:
        t0 = time.time(); c0 = self.n_checks
        q_from, q_to = np.asarray(q_from, float), np.asarray(q_to, float)
        if not self._free(q_to, ctx):
            return PlanResult(None, "goal_in_collision", self.n_checks - c0, time.time() - t0)
        if self.check_path(q_from, q_to, ctx):
            return PlanResult([q_from, q_to], "straight", self.n_checks - c0, time.time() - t0)
        if lift_z is not None:
            via = self._via_lift(q_from, q_to, ctx, lift_z)
            if via is not None:
                return PlanResult(via, "via_lift", self.n_checks - c0, time.time() - t0)
        remaining = budget_s - (time.time() - t0)
        path = self._rrt_connect(q_from, q_to, ctx, remaining, np.random.default_rng(seed)) if remaining > 0 else None
        if path is not None:
            path = self._shortcut(path, ctx, np.random.default_rng(seed + 1))
            return PlanResult(path, "rrt", self.n_checks - c0, time.time() - t0)
        return PlanResult(None, "rrt_fail", self.n_checks - c0, time.time() - t0)

    def _lifted(self, q, ctx, lift_z):
        _, quat = self.kin.fk_hand(q)
        tcp = self.kin.fk_tcp(q)
        target = tcp.copy(); target[2] = max(lift_z, tcp[2])
        r = self.kin.ik_tcp(target, quat, prev=q)
        if r.ok and self._free(r.q, ctx) and self.check_path(q, r.q, ctx):
            return r.q
        return None

    def _via_lift(self, q_from, q_to, ctx, lift_z):
        """Rise above the start, travel at lift height, descend onto the goal. The travel leg is a joint line if free,
        otherwise a Cartesian straight line at lift height with the orientation slerped between the two configurations."""
        a = self._lifted(q_from, ctx, lift_z)
        b = self._lifted(q_to, ctx, lift_z)
        if a is None or b is None:
            return None
        if self.check_path(a, b, ctx):
            return [q_from, a, b, q_to]
        pa, qa = self.kin.fk_hand(a)
        pb, qb = self.kin.fk_hand(b)
        leg = self.cartesian_path(self.kin.fk_tcp(a), self.kin.fk_tcp(b), qa, a, ctx, step=0.02, quat_to=qb)
        if leg.path is None:
            return None
        end = leg.path[-1]
        if not self.check_path(end, b, ctx):
            return None
        return [q_from, a] + leg.path[1:] + [b, q_to]

    def _rrt_connect(self, q_from, q_to, ctx, budget_s, rng):
        t0 = time.time()
        lo, hi = self.kin.lower + 0.02, self.kin.upper - 0.02
        trees = [[q_from], [q_to]]
        parents = [[-1], [-1]]

        def extend(tree, par, q_rand):
            arr = np.array(tree)
            i = int(np.argmin(np.linalg.norm(arr - q_rand, axis=1)))
            q_near = tree[i]
            step = q_rand - q_near
            L = np.linalg.norm(step)
            q_new = q_rand if L <= self.rrt_step else q_near + step / L * self.rrt_step
            if not self.check_path(q_near, q_new, ctx):
                return None
            tree.append(q_new); par.append(i)
            return len(tree) - 1

        def connect(tree, par, q_target):
            while True:
                idx = extend(tree, par, q_target)
                if idx is None:
                    return None
                if np.linalg.norm(tree[idx] - q_target) < 1e-9:
                    return idx

        def trace(tree, par, i):
            out = []
            while i != -1:
                out.append(tree[i]); i = par[i]
            return out

        a = 0
        while len(trees[0]) + len(trees[1]) < self.rrt_nodes and time.time() - t0 < budget_s:
            q_rand = rng.uniform(lo, hi)
            idx = extend(trees[a], parents[a], q_rand)
            if idx is not None:
                j = connect(trees[1 - a], parents[1 - a], trees[a][idx])
                if j is not None:
                    pa = trace(trees[a], parents[a], idx)[::-1]      # root(start or goal) .. connection
                    pb = trace(trees[1 - a], parents[1 - a], j)        # connection .. root of other tree
                    path = pa + pb[1:] if a == 0 else pb[::-1][:-1] + pa[::-1]
                    return [np.asarray(q, float) for q in path]
            a = 1 - a
        return None

    def _shortcut(self, path, ctx, rng, iters: int = 50):
        path = [np.asarray(q, float) for q in path]
        for _ in range(iters):
            if len(path) <= 2:
                break
            i, j = sorted(rng.choice(len(path), 2, replace=False))
            if j - i < 2:
                continue
            if self.check_path(path[i], path[j], ctx):
                path = path[:i + 1] + path[j:]
        return path
