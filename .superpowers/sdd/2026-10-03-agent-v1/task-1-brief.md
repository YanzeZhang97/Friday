### Task 1: Belief (`agent/belief.py`)

**Files:**
- Create: `pilot/cap_pilot/agent/belief.py`
- Test: `pilot/tests/test_agent_belief.py`

**Interfaces:**
- Consumes: `cap_pilot.observe.AGREE_M` (0.03), `cap_pilot.amodal.HD_EDGES` ((0.6, 2.0)), `cap_pilot.amodal._guard_names`, `cap_pilot.layouts.band_of(c) -> str` (the pilot's layout bands: blocked below 0, tight below 0.02 m, near below 0.06 m, else free; import-light).
- Produces:
  - Extent convention (used by every task): `Candidate.extent = [hx, hy, hz]`, hx >= hy the horizontal side lengths of the fitted box, hz the side along the box axis with the largest |z| component.
  - `ordered_extent(extent, R=None) -> list[3]`: `[hx, hy, hz]` from a box's side lengths and its axes R (the columns of `ObjectEstimate.R`); with R None the input is already in the convention (only hx and hy are put in order). Callers that hold an `ObjectEstimate` (routines, the one-shot arms) call it before `add_candidate`.
  - `shape_bin(hd: float) -> str` ("flat" | "medium" | "tall").
  - `Witness(image_id: str, routine: str, camera: str, elevation_deg: float | None = None)`.
  - `Candidate(id, center: list[3], extent: [hx, hy, hz] | None, yaw: float | None, hd: float | None, shape_bin: str | None, camera: str, flags: dict, points=None)`, `.xy` property (np.ndarray(2)), `.to_dict()` (no points).
  - `ObjectBelief(name, prompt)` with `.candidates`, `.votes: {image_id: cand_id}`, `.witnesses: {image_id: Witness}`, `.refuted: list`, `.excluded: list`, `.human: str | None`, `.status`, `.d_flag: bool`, `.name_class: str`, `.pose: dict | None`; methods `add_candidate(center, extent [hx, hy, hz], yaw, hd, camera, points=None) -> Candidate` (deduplicated within AGREE_M), `vote(image_id, cand_id, witness)`, `support() -> {cand_id: int}`, `leader() -> (Candidate | None, s1, s2)` (the live human-confirmed candidate leads whenever there is one, s1 its support and s2 the best support among the others; otherwise the most supported, ties by id), `update_status() -> str` (confirmed when the human pick leads), `cands_for_marking() -> list[Candidate]` (non-refuted, non-excluded), `to_dict()`.
  - `SceneBelief(environment_id: str, step: str)` with `.objects: {name: ObjectBelief}`, `apply_duplicate_claims(distinct_pairs: set) -> list[str]` (the D signal), `clearance_bin(target) -> str | None` (the Act key, spec 2 amended at pre-flight: min over the other objects' leaders of centre distance minus (hx_target + hx_other) / 2, binned with `band_of`; None when the target or no other object has a leader), `to_dict()`.
  - `extent_flags(cand: Candidate, other: Candidate | None, env_p90: float | None, grasp_target: bool, cam_xyz) -> dict` with keys `ratio` (hx between the cameras, symmetric), `clusters`, `depth_gap`, `gripper` (hy, grasp targets only), `environment` (max(extent)) (bools) and `any`.
  - Constants: `STATUSES`, `GRIPPER_OPENING_M = 0.08`, `RATIO_FACTOR = 2.0`, `CLUSTER_EPS_M = 0.005`, `CLUSTER_MIN_SHARE = 0.30`, `DEPTH_GAP_M = 0.03`, `ENV_EXTENT_FACTOR = 2.0`, `ENV_EXTENT_INITIAL_M = 0.20`.

- [ ] **Step 1: Write the failing tests**

```python
# pilot/tests/test_agent_belief.py
import numpy as np, pytest
from cap_pilot.agent.belief import (Candidate, ObjectBelief, SceneBelief, Witness, extent_flags, ordered_extent, shape_bin, STATUSES,
                                    ENV_EXTENT_INITIAL_M, GRIPPER_OPENING_M)
from cap_pilot.amodal import _guard_names


def _w(img, cam="agentview", routine="GroundHome"):
    return Witness(image_id=img, routine=routine, camera=cam)


def _ob():
    return ObjectBelief(name="tomato_sauce_1", prompt="tomato sauce")


def test_shape_bin_edges():
    assert shape_bin(0.25) == "flat" and shape_bin(0.6) == "medium" and shape_bin(1.3) == "medium" and shape_bin(2.0) == "tall" and shape_bin(5.0) == "tall"


def test_ordered_extent_puts_the_vertical_side_last():
    assert ordered_extent([0.05, 0.20, 0.07], np.eye(3)) == [0.20, 0.05, 0.07]                 # box axes = world axes: the third side is vertical
    assert ordered_extent([0.12, 0.07, 0.06], np.eye(3)[:, [2, 0, 1]]) == [0.07, 0.06, 0.12]   # the first axis is the vertical one (a standing can)
    assert ordered_extent([0.05, 0.20, 0.07]) == [0.20, 0.05, 0.07]                             # R None: already [hx, hy, hz], hx and hy put in order


def test_add_candidate_dedups_within_agree_m():
    ob = _ob()
    a = ob.add_candidate([0.0, 0.0, 0.5], [0.1, 0.06, 0.06], None, 1.3, "agentview")
    b = ob.add_candidate([0.02, 0.0, 0.5], [0.1, 0.06, 0.06], None, 1.3, "robot0_eye_in_hand")   # 2 cm away: the same body
    c = ob.add_candidate([0.05, 0.0, 0.5], [0.1, 0.06, 0.06], None, 1.3, "robot0_eye_in_hand")   # 5 cm: another body
    assert a is b and c is not a and len(ob.candidates) == 2
    assert a.extent == [0.1, 0.06, 0.06]


def test_status_absent_on_no_candidates():
    ob = _ob()
    assert ob.update_status() == "absent" and ob.leader() == (None, 0, 0) and ob.cands_for_marking() == []


def test_status_rule_two_supporters_no_runner_up_is_confirmed():
    ob = _ob()
    a = ob.add_candidate([0, 0, 0.5], None, None, None, "agentview")
    ob.vote("s0:agentview", a.id, _w("s0:agentview"))
    assert ob.update_status() == "unverified"
    ob.vote("s0:robot0_eye_in_hand", a.id, _w("s0:robot0_eye_in_hand", "robot0_eye_in_hand"))
    assert ob.update_status() == "confirmed" and ob.leader()[1] == 2


def test_status_rule_two_against_four_is_contested():
    ob = _ob()
    ket = ob.add_candidate([-0.3, -0.42, 0.5], None, None, None, "agentview")
    can = ob.add_candidate([0.025, -0.1, 0.5], None, None, None, "agentview")
    for img in ("s0:agentview", "v:A-S"):
        ob.vote(img, ket.id, _w(img))
    for img in ("s0:robot0_eye_in_hand", "v:A-S2", "v:A-C", "v:A-C2"):
        ob.vote(img, can.id, _w(img))
    assert ob.update_status() == "contested"
    lead, s1, s2 = ob.leader()
    assert lead is can and (s1, s2) == (4, 2)


def test_one_image_one_vote_recast_moves_not_adds():
    ob = _ob()
    a = ob.add_candidate([0, 0, 0.5], None, None, None, "agentview"); b = ob.add_candidate([0.1, 0, 0.5], None, None, None, "agentview")
    ob.vote("s0:agentview", a.id, _w("s0:agentview"))
    ob.vote("s0:agentview", b.id, _w("s0:agentview", routine="VerifyMarked"))     # the same image re-cast
    assert ob.support() == {b.id: 1} and sum(ob.support().values()) == 1


def test_human_confirms_and_refutes():
    ob = _ob()
    a = ob.add_candidate([0, 0, 0.5], None, None, None, "agentview"); b = ob.add_candidate([0.1, 0, 0.5], None, None, None, "agentview")
    ob.vote("s0:agentview", a.id, _w("s0:agentview")); ob.vote("s0:robot0_eye_in_hand", b.id, _w("s0:robot0_eye_in_hand"))
    assert ob.update_status() == "contested"
    ob.refuted.append(a.id)
    assert ob.update_status() == "unverified" and ob.leader()[0] is b
    ob.human = b.id
    assert ob.update_status() == "confirmed"


def test_human_pick_leads_without_votes():
    ob = _ob()
    voted = ob.add_candidate([0.3, 0.3, 0.5], None, None, None, "agentview"); picked = ob.add_candidate([0, 0, 0.5], None, None, None, "agentview")
    for img in ("s0:agentview", "s0:robot0_eye_in_hand"):
        ob.vote(img, voted.id, _w(img))
    ob.human = picked.id                                                            # the task giver chose the candidate no image voted for
    assert ob.leader() == (picked, 0, 2) and ob.update_status() == "confirmed"
    ob.refuted.append(picked.id)                                                    # a refuted pick no longer leads
    assert ob.leader()[0] is voted and ob.update_status() == "confirmed"


def test_flagged_leader_is_contested_even_with_two_supporters():
    ob = _ob()
    a = ob.add_candidate([0, 0, 0.5], [0.26, 0.09, 0.05], None, 1.0, "agentview")
    a.flags = {"ratio": True, "any": True}
    for img in ("s0:agentview", "s0:robot0_eye_in_hand"):
        ob.vote(img, a.id, _w(img))
    assert ob.update_status() == "contested"


def test_extent_flags():
    big = Candidate("c1", [0, 0, 0.5], [0.26, 0.09, 0.05], None, 1.0, "medium", "agentview")             # hx 0.26, hy 0.09, hz 0.05
    small = Candidate("c2", [0.01, 0, 0.5], [0.12, 0.06, 0.05], None, 1.3, "medium", "robot0_eye_in_hand")
    f = extent_flags(big, small, env_p90=ENV_EXTENT_INITIAL_M / 2, grasp_target=True, cam_xyz=[0.6, 0, 1.0])
    assert f["ratio"] is True and f["environment"] is True and f["gripper"] is True and f["any"] is True
    f2 = extent_flags(small, big, env_p90=ENV_EXTENT_INITIAL_M / 2, grasp_target=True, cam_xyz=[0.6, 0, 1.0])
    assert f2["ratio"] is True and f2["gripper"] is False and f2["environment"] is False                  # the ratio is symmetric (spec 3.2 a)
    can = Candidate("c5", [0, 0, 0.5], [0.07, 0.065, 0.12], None, 1.8, "medium", "agentview")             # a standing can: hy below the opening
    assert extent_flags(can, None, ENV_EXTENT_INITIAL_M / 2, True, [0.6, 0, 1.0])["gripper"] is False and GRIPPER_OPENING_M == 0.08
    # a cloud of two blobs 10 cm apart: the cluster check fires; one blob does not
    rng = np.random.default_rng(0)
    blob = rng.normal(scale=0.004, size=(200, 3))
    two = Candidate("c3", [0.05, 0, 0.5], [0.15, 0.03, 0.03], None, 1.0, "medium", "agentview", points=np.vstack([blob, blob + [0.10, 0, 0]]))
    one = Candidate("c4", [0.0, 0, 0.5], [0.03, 0.03, 0.03], None, 1.0, "medium", "agentview", points=blob)
    assert extent_flags(two, None, None, False, [0.6, 0, 1.0])["clusters"] is True
    assert extent_flags(one, None, None, False, [0.6, 0, 1.0])["clusters"] is False


def test_duplicate_claims_mark_both_contested():
    sb = SceneBelief("scene1", "s0")
    for name, xy in (("tomato_sauce_1", [0.0, 0.0]), ("ketchup_1", [0.01, 0.0]), ("alphabet_soup_1", [0.3, 0.0])):
        ob = ObjectBelief(name, name.replace("_1", "").replace("_", " ")); sb.objects[name] = ob
        c = ob.add_candidate(xy + [0.5], None, None, None, "agentview")
        for img in ("s0:agentview", "s0:robot0_eye_in_hand"):
            ob.vote(img, c.id, _w(img))
        ob.update_status()
    flagged = sb.apply_duplicate_claims(set())
    assert sorted(flagged) == ["ketchup_1", "tomato_sauce_1"]
    assert sb.objects["tomato_sauce_1"].status == "contested" and sb.objects["alphabet_soup_1"].status == "confirmed"


def test_duplicate_claim_clears_when_the_leaders_separate():
    sb = SceneBelief("scene2", "s0")
    a = ObjectBelief("ketchup_1", "ketchup"); b = ObjectBelief("tomato_sauce_1", "tomato sauce"); sb.objects = {"ketchup_1": a, "tomato_sauce_1": b}
    ca = a.add_candidate([0.1, 0.0, 0.5], None, None, None, "agentview"); cb = b.add_candidate([0.1, 0.005, 0.5], None, None, None, "agentview")
    for ob, c in ((a, ca), (b, cb)):
        for img in ("s0:agentview", "s0:robot0_eye_in_hand"):
            ob.vote(img, c.id, _w(img))
    assert sb.apply_duplicate_claims(set()) == ["ketchup_1", "tomato_sauce_1"] and a.status == "contested" and b.status == "contested"
    far = a.add_candidate([0.4, 0.0, 0.5], None, None, None, "agentview")      # VerifyMarked re-casts both of ketchup's votes to another body
    for img in ("s0:agentview", "s0:robot0_eye_in_hand"):
        a.vote(img, far.id, _w(img))
    assert sb.apply_duplicate_claims(set()) == [] and a.d_flag is False and b.d_flag is False
    assert a.status == "confirmed" and b.status == "confirmed"


def test_clearance_bin_from_the_leaders():
    sb = SceneBelief("scene1", "s0")
    def put(name, x):
        ob = ObjectBelief(name, name); sb.objects[name] = ob
        ob.vote("s0:agentview", ob.add_candidate([x, 0.0, 0.45], [0.06, 0.06, 0.10], None, 1.6, "agentview").id, _w("s0:agentview"))
    put("tomato_sauce_1", 0.0)
    assert sb.clearance_bin("tomato_sauce_1") is None                              # no other object has a leader
    put("ketchup_1", 0.10)                                                          # gap 0.10 - (0.06 + 0.06) / 2 = 0.04
    assert sb.clearance_bin("tomato_sauce_1") == "near"
    put("alphabet_soup_1", -0.07)                                                   # gap 0.01: the smallest gap decides
    assert sb.clearance_bin("tomato_sauce_1") == "tight"
    put("cream_cheese_1", 0.05)                                                     # overlapping boxes
    assert sb.clearance_bin("tomato_sauce_1") == "blocked" and sb.clearance_bin("milk_1") is None


def test_to_dict_passes_the_truth_guard_and_drops_points():
    ob = _ob()
    c = ob.add_candidate([0, 0, 0.5], [0.1, 0.06, 0.06], 0.3, 1.3, "agentview", points=np.zeros((5, 3)))
    ob.vote("s0:agentview", c.id, _w("s0:agentview")); ob.update_status()
    d = ob.to_dict()
    _guard_names(d.keys(), "belief"); _guard_names(d["candidates"][0].keys(), "candidate")
    assert "points" not in d["candidates"][0] and d["status"] in STATUSES


def test_add_candidate_keeps_the_image_id_of_its_first_image():
    ob = _ob(); a = ob.add_candidate([0, 0, 0.5], None, None, 1.3, "agentview", image_id="s0:agentview")
    b = ob.add_candidate([0.01, 0, 0.5], None, None, 1.3, "robot0_eye_in_hand", image_id="s0+r:robot0_eye_in_hand")    # the same body: the hit keeps its id (R-44)
    assert a is b and a.image_id == "s0:agentview" and a.to_dict()["image_id"] == "s0:agentview"; _guard_names(a.to_dict().keys(), "candidate")
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `pilot/run.sh pytest tests/test_agent_belief.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'cap_pilot.agent.belief'`.

- [ ] **Step 3: Implement `belief.py`**

```python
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
ENV_EXTENT_INITIAL_M = 0.20       # the living-room scenes' labelled initial value of that percentile (spec 3.2 d); the knowledge store replaces it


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
    pose: dict | None = None                          # {"center": [x, y, z], "yaw": float | None} for the executor (routines.act)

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
```

- [ ] **Step 4: Run the tests**

Run: `pilot/run.sh pytest tests/test_agent_belief.py -q`
Expected: 16 passed.

- [ ] **Step 5: Snapshot**

Run: `bash .superpowers/sdd/2026-10-03-agent-v1/snap.sh task-1`

