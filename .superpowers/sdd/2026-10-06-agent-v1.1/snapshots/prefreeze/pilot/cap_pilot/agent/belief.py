"""Belief over the scene (spec Sections 2 and 3): candidates with one vote per image, the status rule, the extent checks, the duplicate-claim signal and
the clearance bin of the Act key. Pure logic; truth never enters. Field names pass the pilot's name guard (no 'true', 'truth', 'err' substrings).
Extent convention: `Candidate.extent = [hx, hy, hz]`, hx >= hy the horizontal side lengths of the fitted box, hz the side along its most vertical axis."""
from __future__ import annotations
from dataclasses import dataclass, field
import numpy as np
from cap_pilot.observe import AGREE_M
from cap_pilot.amodal import HD_EDGES
from cap_pilot.layouts import band_of

STATUSES = ("confirmed", "contested", "unverified", "absent")
GRIPPER_OPENING_M = 0.08          # Franka hand opening: a grasp target's smaller horizontal side (hy) cannot exceed it (spec 3.2 c)
RATIO_FACTOR = 2.0                # the same body's largest horizontal side (hx) differing by more than this between the two cameras (spec 3.2 a)
CLUSTER_EPS_M = 0.005             # DBSCAN eps of the pilot's cleaner; two clusters each above CLUSTER_MIN_SHARE of the points = not one object (spec 3.2 b)
CLUSTER_MIN_SHARE = 0.30
DEPTH_GAP_M = 0.03                # a jump above this in the sorted camera distances inside one mask (spec 3.2 b)
ENV_EXTENT_FACTOR = 2.0           # largest side above this times the environment's 90th percentile for the shape bin (spec 3.2 d)
ENV_EXTENT_INITIAL_M = 0.20       # the living-room scenes' labelled initial threshold (spec 3.2 d): twice the initial 90th percentile 0.10 m (knowledge.ENV_P90_INITIAL_M); the knowledge store's counts replace the percentile


def shape_bin(hd: float) -> str:
    return "flat" if hd < HD_EDGES[0] else ("medium" if hd < HD_EDGES[1] else "tall")


def ordered_extent(extent, R=None) -> list:
    """[hx, hy, hz] from a box's side lengths and its axes R (columns, as `ObjectEstimate.R`): hz is the side along the axis with the largest |z|
    component, hx >= hy the other two. With R None the input is already in this convention (only hx and hy are put in order)."""
    e = [float(v) for v in extent]
    if R is None:
        return [max(e[0], e[1]), min(e[0], e[1]), e[2]]
    iz = int(np.argmax(np.abs(np.asarray(R, float)[2, :])))
    h = [e[i] for i in range(3) if i != iz]
    return [max(h), min(h), e[iz]]


@dataclass
class Witness:
    image_id: str
    routine: str
    camera: str
    elevation_deg: float | None = None

    def to_dict(self) -> dict:
        return {"image_id": self.image_id, "routine": self.routine, "camera": self.camera, "elevation_deg": self.elevation_deg}


@dataclass
class Candidate:
    id: str
    center: list
    extent: list | None                        # [hx, hy, hz] (module docstring)
    yaw: float | None
    hd: float | None
    shape_bin: str | None
    camera: str
    flags: dict = field(default_factory=dict)
    points: object = None                      # the cloud behind the candidate, kept in memory for the extent checks and the pose; never serialised
    image_id: str | None = None                # the image whose estimate created the candidate (None when not known); act reads it for home-only (R-44)

    @property
    def xy(self) -> np.ndarray:
        return np.asarray(self.center, float)[:2]

    def to_dict(self) -> dict:
        return {"id": self.id, "center": [float(v) for v in self.center], "extent": (None if self.extent is None else [float(v) for v in self.extent]),
                "yaw": (None if self.yaw is None else float(self.yaw)), "hd": (None if self.hd is None else float(self.hd)), "shape_bin": self.shape_bin,
                "camera": self.camera, "flags": dict(self.flags), "image_id": self.image_id}


@dataclass
class ObjectBelief:
    name: str
    prompt: str
    candidates: list = field(default_factory=list)
    votes: dict = field(default_factory=dict)        # image_id -> candidate id (one vote per image)
    witnesses: dict = field(default_factory=dict)    # image_id -> Witness (the routine that cast the vote)
    refuted: list = field(default_factory=list)      # candidate ids refuted by the task giver's 'no' or by a closing on nothing
    excluded: list = field(default_factory=list)     # candidate ids excluded by a binding (knowledge.apply_bindings)
    human: str | None = None                          # candidate id the task giver confirmed
    status: str = "absent"
    d_flag: bool = False                              # duplicate claim with another object (SceneBelief.apply_duplicate_claims)
    name_class: str = "plain"                         # plain | confusable_unbound | bound (knowledge.name_class)
    pose: dict | None = None                          # {"center": [x, y, z], "yaw": float | None, "candidate": id} for the executor (routines.act); valid only for the candidate it was fitted for (R-21)

    def add_candidate(self, center, extent, yaw, hd, camera: str, points=None, image_id: str | None = None) -> Candidate:
        """A new candidate, or the existing one whose centre lies within AGREE_M (deduplication). `extent` is [hx, hy, hz] (`ordered_extent`).
        `image_id` is stored on a new candidate only: a deduplicated hit keeps the id of the image that created it (R-44)."""
        c = np.asarray(center, float)
        for cand in self.candidates:
            if np.linalg.norm(cand.xy - c[:2]) < AGREE_M:
                if cand.points is None and points is not None:
                    cand.points = points
                return cand
        cand = Candidate(id=f"{self.name}#{len(self.candidates)}", center=[float(v) for v in c[:3]], extent=(None if extent is None else ordered_extent(extent)),
                         yaw=(None if yaw is None else float(yaw)), hd=(None if hd is None else float(hd)), shape_bin=(None if hd is None else shape_bin(float(hd))),
                         camera=camera, points=points, image_id=image_id)
        self.candidates.append(cand)
        return cand

    def vote(self, image_id: str, cand_id: str, witness: Witness) -> None:
        self.votes[image_id] = cand_id
        self.witnesses[image_id] = witness

    def _live(self) -> list:
        return [c for c in self.candidates if c.id not in self.refuted and c.id not in self.excluded]

    def support(self) -> dict:
        out = {}
        for cid in self.votes.values():
            out[cid] = out.get(cid, 0) + 1
        return out

    def leader(self) -> tuple:
        """(leading candidate, its support, the best support among the other live candidates). The task giver's pick leads whenever it is live (a human
        witness, reliability 1.0, spec 3.6); otherwise the most supported candidate, ties by id."""
        live = self._live()
        if not live:
            return None, 0, 0
        sup = self.support()
        ranked = sorted(live, key=lambda c: (-sup.get(c.id, 0), c.id))
        lead = next((c for c in live if c.id == self.human), ranked[0])
        others = [sup.get(c.id, 0) for c in live if c is not lead]
        return lead, sup.get(lead.id, 0), (max(others) if others else 0)

    def update_status(self) -> str:
        lead, s1, s2 = self.leader()
        if lead is None:
            self.status = "absent"
        elif self.human is not None and lead.id == self.human:
            self.status = "confirmed"
        elif lead.flags.get("any") or self.d_flag:
            self.status = "contested"
        elif s1 >= 2 and s2 == 0:
            self.status = "confirmed"
        elif s1 == 1 and len(self._live()) == 1:
            self.status = "unverified"
        else:
            self.status = "contested"
        return self.status

    def cands_for_marking(self) -> list:
        return self._live()

    def to_dict(self) -> dict:
        return {"name": self.name, "prompt": self.prompt, "candidates": [c.to_dict() for c in self.candidates], "votes": dict(self.votes),
                "witnesses": {k: w.to_dict() for k, w in self.witnesses.items()}, "refuted": list(self.refuted), "excluded": list(self.excluded),
                "human": self.human, "status": self.status, "d_flag": self.d_flag, "name_class": self.name_class, "pose": self.pose}


@dataclass
class SceneBelief:
    environment_id: str
    step: str
    objects: dict = field(default_factory=dict)

    def apply_duplicate_claims(self, distinct_pairs: set) -> list:
        """D: two objects whose leaders lie within AGREE_M are both contested while the collision lasts. The flag is recomputed on every call (set and
        cleared), so a duplicate claim resolved by a vote change (VerifyMarked, ObserveView, a human pick) can confirm; the routines call this after their
        votes. `distinct_pairs` is accepted for the record: D holds with or without a distinctness fact (spec 3.3, amended at execution 2026-10-03)."""
        names = sorted(self.objects)
        flagged = set()
        for i, a in enumerate(names):
            la = self.objects[a].leader()[0]
            if la is None:
                continue
            for b in names[i + 1:]:
                lb = self.objects[b].leader()[0]
                if lb is None:
                    continue
                if np.linalg.norm(la.xy - lb.xy) < AGREE_M:
                    flagged.update((a, b))
        for n, o in self.objects.items():                 # recomputed on every call: set while the collision lasts, cleared when it ends
            o.d_flag = n in flagged
            o.update_status()
        return sorted(flagged)

    def clearance_bin(self, target: str) -> str | None:
        """The Act key's clearance bin from the belief (spec 2, amended at pre-flight): the smallest gap between the target's leader and another object's
        leader, centre distance minus half the sum of their largest horizontal sides (hx), binned as the pilot's layout bands (`layouts.band_of`: blocked
        below 0, tight below 0.02 m, near below 0.06 m, else free). None when the target or no other object has a leader."""
        ob = self.objects.get(target)
        lt = None if ob is None else ob.leader()[0]
        if lt is None:
            return None
        gaps = []
        for n, o in self.objects.items():
            lo = None if n == target else o.leader()[0]
            if lo is None:
                continue
            hx_t = lt.extent[0] if lt.extent else 0.0
            hx_o = lo.extent[0] if lo.extent else 0.0
            gaps.append(float(np.linalg.norm(lt.xy - lo.xy) - (hx_t + hx_o) / 2.0))
        return band_of(min(gaps)) if gaps else None

    def to_dict(self) -> dict:
        return {"environment_id": self.environment_id, "step": self.step, "objects": {n: o.to_dict() for n, o in self.objects.items()}}


def _two_clusters(points) -> bool:
    if points is None or len(points) < 20:
        return False
    from sklearn.cluster import DBSCAN
    labels = DBSCAN(eps=CLUSTER_EPS_M, min_samples=10).fit(np.asarray(points, float)).labels_
    sizes = sorted((int(np.sum(labels == l)) for l in set(labels) if l >= 0), reverse=True)
    return len(sizes) >= 2 and sizes[1] >= CLUSTER_MIN_SHARE * len(points)


def _depth_gap(points, cam_xyz) -> bool:
    if points is None or len(points) < 20:
        return False
    p = np.asarray(points, float); c = np.asarray(cam_xyz, float)
    d = np.sort(np.linalg.norm(p - c, axis=1))
    return bool(np.max(np.diff(d)) > DEPTH_GAP_M)


def extent_flags(cand: Candidate, other: Candidate | None, env_p90: float | None, grasp_target: bool, cam_xyz) -> dict:
    """The four checks of spec 3.2 on one single-view candidate with extent [hx, hy, hz]. `other` is the same body's candidate from the other camera
    (None if unseen there). (a) ratio on hx between the cameras, symmetric; (b) two clusters or a depth jump in the cloud; (c) for a grasp target, hy above
    the gripper opening; (d) the largest side above twice the environment's percentile. A hit marks the object contested; nothing is discarded."""
    ext = cand.extent
    ratio = bool(ext and other is not None and other.extent and max(ext[0] / max(other.extent[0], 1e-6), other.extent[0] / max(ext[0], 1e-6)) > RATIO_FACTOR)
    clusters = _two_clusters(cand.points)
    depth_gap = _depth_gap(cand.points, cam_xyz)
    gripper = bool(grasp_target and ext and ext[1] > GRIPPER_OPENING_M)
    env = bool(ext and env_p90 is not None and max(ext) > ENV_EXTENT_FACTOR * env_p90)
    flags = {"ratio": ratio, "clusters": clusters, "depth_gap": depth_gap, "gripper": gripper, "environment": env}
    flags["any"] = any(flags.values())
    return flags
