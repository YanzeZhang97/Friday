"""The v1 routines (spec Section 3) over the pilot's modules: home grounding into candidates and votes, the marked question, the posed wrist view, the
question to the task giver, the proactive clarification, acting with the executor under every neighbour hypothesis, the geometry estimate, contact learning.
Truth is read in declared places only: the oracle (its own module); `reachability`'s true-state collision check, whose result goes to the eval record
only; `plan_state`, which takes z, tilt and the cans' yaw from the true state through `estimate_to_state` and leaves the non-working movables at the
pilot's true poses (spec Section 11); and the executor's physics. A working object without a leader is parked far behind the robot, never at its true pose."""
from __future__ import annotations
from dataclasses import dataclass, field
import itertools
import numpy as np
from cap_pilot.perception import fit_obb, yaw_from_obb, estimate_to_state, ObjectEstimate
from cap_pilot.amodal import shape_features, observation_from_contact
from cap_pilot.observe import AGREE_M, TIER, FAMILY, camera_pose, candidate_views, horizontal_dir, reachability, PosedWristCapture
from cap_pilot.observe_measure import single_view_estimate, HOME_CAMS
from cap_pilot.primitive import stable_seed, P_REGION
from cap_pilot.agent.belief import SceneBelief, ObjectBelief, Candidate, Witness, extent_flags, ordered_extent
from cap_pilot.agent.decide import n_cands_bin
from cap_pilot.agent.knowledge import apply_bindings, Knowledge
from cap_pilot.agent.marked import shuffled_letters, visible, draw_markers, ask_vocab, ask_yesno, LETTERS
from cap_pilot.agent.verify import Evidence
from cap_pilot.agent.records import run_record_from_call, evidence_from_run
from cap_pilot.agent import exemplar as EX

HYPOTHESES_CAP = 8      # alternative neighbour hypotheses checked by `act` and by a view's availability; more than this: the leaders only, recorded as capped
SEARCH_AHEAD_M = 0.5    # an absent object and nothing else seen: the search view looks at the table this far in front of the robot base
PARK_BEHIND_M = 2.0     # a working object without a leader is planned this far behind the robot base: out of every reach, never at its true pose (R-24)


@dataclass
class Context:
    scene: object; est: object; hybrid: object; molmo: object; kin: object; world: object; prim: object; cfg: object; canonical: dict
    table: object; knowledge: object; oracle: object; geometry: object; corrector: object
    pairs: set; vocab: str; frames: dict; frames_hi: dict; tag: str
    keep: list = field(default_factory=list)       # frames kept alive for the Memo (ids must stay unique within a state)
    clouds: dict = field(default_factory=dict)     # (object, candidate id, image id) -> cloud of that image's voting mask (spec 3.1)
    save_image: object = None                      # callable(name, rgb) -> path, or None
    shape_prior: dict = field(default_factory=dict)  # prompt -> expected shape bin from the language prior (logged only in v1, spec 3.3)
    nonhome_images: set = field(default_factory=set)  # image ids of a camera away from its home pose (a re-perception's wrist image): never home-only (R-38)
    use_bindings: bool = True                      # False: the home's bindings are not applied, as if the environment memory were empty (--memory-off E)
    learn_knowledge: bool = True                   # False: no binding, fact, clarification or extent is written (--memory-freeze, --memory-off E)
    exemplar_matches: dict = field(default_factory=dict)   # commit 2 Task 6: name -> the exemplar match cast in this state (for the verdict's bookkeeping)


def shape_and_correction(corrector, points, center, cam_xyz, cam_name: str, table_top: float) -> tuple:
    """Shape features of a cloud seen from a camera and the corrector's planar centre: (ShapeFeatures, xy, info). Without a corrector the centre is
    unchanged and info says k = 0. Used by the single-view estimates, the geometry estimate and the one-shot arms."""
    f = shape_features(points, np.asarray(center, float), np.asarray(cam_xyz, float), cam_name, table_top)
    if corrector is not None:
        cxy, info = corrector.correct(np.asarray(center, float)[:2], f)
    else:
        cxy, info = np.asarray(center, float)[:2], {"k": 0.0, "n": 0, "key": None, "arm": None}
    return f, cxy, info


class CorrectedOBB:
    """v1 GeometryEstimator (spec 3.1): OBB of the union of the supporting clouds, centre corrected by the contact-learned k table."""

    def __init__(self, corrector, table_top: float):
        self.corrector, self.table_top = corrector, table_top

    def estimate(self, clouds: list, cam_xyz, cam_name: str, rng, correct: bool = True) -> dict | None:
        """`correct=False` fits the box but leaves the centre uncorrected (clouds from several viewing directions; the k table was learned per home camera)."""
        pts = [np.asarray(c, float) for c in clouds if c is not None and len(c)]
        if not pts:
            return None
        obb = fit_obb(np.vstack(pts), rng)
        if obb is None:
            return None
        cloud = obb.points if obb.points is not None else np.vstack(pts)
        f, cxy, info = shape_and_correction(self.corrector if correct else None, cloud, obb.center, cam_xyz, cam_name, self.table_top)
        if not correct:
            info = {**info, "skipped": "mixed views"}
        return {"center": [float(cxy[0]), float(cxy[1]), float(obb.center[2])], "center_raw": [float(v) for v in obb.center], "yaw": float(yaw_from_obb(obb)),
                "shape": f, "corr_info": info, "points": cloud}


def _image_id(ctx: Context, cam: str) -> str:
    return f"{ctx.tag}:{cam}"


def _estimate(ctx: Context, ob: ObjectBelief, frame, cam: str, mask, score: float, gap: float, seed: int, vote: bool, routine: str):
    """One single-view estimate into a candidate (deduplicated; extent [hx, hy, hz] from the box axes). With `vote` the image votes for it and its cloud
    is kept for the pose (spec 3.1: the pose comes from the clouds of the images that support the leader); a non-voting estimate keeps no cloud."""
    e = single_view_estimate(ctx.est, frame, ob.name, mask, score, gap, seed)
    if e is None:
        return None, None
    key = "agentview" if frame.name == "agentview" else "robot0_eye_in_hand"
    f, _, _ = shape_and_correction(None, e.points, e.center, frame.t, key, ctx.scene.table_top)
    ext = None if e.extent is None else ordered_extent(e.extent, e.R)
    cand = ob.add_candidate(e.center, ext, e.yaw, f.hd, cam, points=e.points, image_id=_image_id(ctx, cam))
    if vote:
        iid = _image_id(ctx, cam)
        ob.vote(iid, cand.id, Witness(iid, routine, cam, float(f.elev_deg)))
        ctx.clouds[(ob.name, cand.id, iid)] = e.points
    raw = Candidate(f"raw:{cam}", [float(v) for v in e.center], ext, e.yaw, f.hd, cand.shape_bin, cam, points=e.points)
    return cand, raw


def ground_home(ctx: Context, belief: SceneBelief, names: list, target: str) -> dict:
    """Spec 3.1 to 3.3: both home cameras' hybrid grounding per object; chosen and text-top estimates become candidates, the chosen one carries the image's
    vote; the extent checks mark; bindings exclude; the status rule runs; D is applied over all names."""
    out = {}
    for name in names:
        ob = belief.objects.setdefault(name, ObjectBelief(name, ctx.cfg.prompts[name]))
        raw = {}
        rec = {"cameras": {}, "flags": {}}
        for cam in HOME_CAMS:
            fr, fh = ctx.frames[cam], ctx.frames_hi[cam]
            ch = ctx.hybrid.ground_camera(fr, fh, ob.prompt, cam)
            chosen = top = None; raw_c = raw_t = None
            if ch.mask is not None:
                chosen, raw_c = _estimate(ctx, ob, fr, cam, ch.mask, ch.score, ch.gap, stable_seed(ctx.tag, name, cam), True, "GroundHome")
            if ch.text and (ch.info.instance_index or 0) != 0 or (ch.text and ch.info.used == "point"):
                r0 = ch.text[0]
                top, raw_t = _estimate(ctx, ob, fr, cam, np.asarray(r0["mask"], bool), float(r0["score"]), ch.gap, stable_seed(ctx.tag, name, cam, "top"), False, "GroundHome")
            raw[cam] = {"chosen": raw_c, "top": raw_t}
            rec["cameras"][cam] = {"grounding": ch.info.to_dict(), "chosen": (None if chosen is None else chosen.id), "top": (None if top is None else top.id)}
        for cam in HOME_CAMS:
            other_cam = HOME_CAMS[1 - HOME_CAMS.index(cam)]
            for key in ("chosen", "top"):
                r = raw[cam][key]
                if r is None:
                    continue
                others = [o for o in (raw[other_cam]["chosen"], raw[other_cam]["top"]) if o is not None and np.linalg.norm(o.xy - r.xy) < AGREE_M]
                cand = next(c for c in ob.candidates if np.linalg.norm(c.xy - r.xy) < AGREE_M)
                flags = extent_flags(r, others[0] if others else None, ctx.knowledge.env_p90(cand.shape_bin), name == target, ctx.frames[cam].t)
                for k, v in flags.items():
                    cand.flags[k] = bool(cand.flags.get(k)) or bool(v)
                rec["flags"][cand.id] = dict(cand.flags)
        apply_bindings(ob, (ctx.knowledge if ctx.use_bindings else Knowledge(ctx.knowledge.environment_id)), ctx.pairs)     # off(E): bindings as if empty, name class from the pairs alone
        rec["exemplar"] = exemplar_match(ctx, belief, name)                                                              # commit 2 Task 6: a solid appearance match votes
        rec["status"] = ob.update_status()
        out[name] = rec
    belief.apply_duplicate_claims(ctx.knowledge.distinct_pairs())
    for name in names:
        out[name]["status"] = belief.objects[name].status
    return out


def exemplar_match(ctx: Context, belief: SceneBelief, name: str) -> dict | None:
    """Commit 2 Task 6 (spec v1.2 2.4): the name's active exemplars against its live candidates' crops in the home frames; a match (EX.MATCH_MIN similarity,
    EX.MATCH_MARGIN over the runner-up) casts one vote for that candidate as the witness "ExemplarMatch" — evidence, not a rule: the status rule and the
    duplicate-claim check still apply, and the match's reliability is the T entry ExemplarMatch.right. Nothing happens with the environment memory off."""
    ob = belief.objects[name]
    exemplars = ctx.knowledge.active_exemplars(ob.prompt, EX.EXTRACTOR) if ctx.use_bindings else []
    if not any(not e.get("retired") for e in exemplars) or not ob.cands_for_marking():
        return None
    feats, cams = {}, {}
    for cand in ob.cands_for_marking():
        best = None
        for cam in HOME_CAMS:
            v = visible(ctx.frames_hi[cam], cand.center)
            if not v["visible"]:
                continue
            f = EX.features(ctx.frames_hi[cam].rgb, v["uv"])
            if f is None:
                continue
            i, s = EX.best_match(f, exemplars)
            if i is not None and (best is None or s > best[0]):
                best = (s, f, cam)
        if best is not None:
            feats[cand.id], cams[cand.id] = best[1], best[2]
    m = EX.choose(feats, exemplars)
    if m is None:
        return {"matched": None, "candidates_scored": len(feats)}
    iid = f"{ctx.tag}:exemplar"
    ob.vote(iid, m["candidate"], Witness(iid, "ExemplarMatch", cams[m["candidate"]]))
    ctx.exemplar_matches[name] = {**m, "image_id": iid, "prompt": ob.prompt}
    return {"matched": m["candidate"], "exemplar": m["exemplar"], "sim": m["sim"], "margin": m["margin"], "camera": cams[m["candidate"]], "candidates_scored": len(feats)}


def _marks_for(ctx: Context, ob: ObjectBelief, seed_tag: str):
    """The live candidates to mark: at most len(LETTERS) of them, the best supported first (ties by id); any others stay unmarked this round."""
    sup = ob.support()
    cands = sorted(ob.cands_for_marking(), key=lambda c: (-sup.get(c.id, 0), c.id))[:len(LETTERS)]
    letters = shuffled_letters(len(cands), ctx.tag, ob.name, seed_tag)
    return cands, letters, dict(zip(letters, cands))


def _recheck_duplicates(ctx: Context, belief) -> None:
    """D is recomputed after every vote change (spec 3.3, amended at execution 2026-10-03): a resolved duplicate claim may confirm. `belief` None (unit tests) skips it."""
    if belief is not None:
        belief.apply_duplicate_claims(ctx.knowledge.distinct_pairs())


def verify_marked(ctx: Context, ob: ObjectBelief, belief=None) -> dict:
    """Spec 3.4: lettered discs on both home 2x renders, the vocab form (two or more candidates) or the yes/no form (one candidate); each image re-casts its vote."""
    cands, letters, by = _marks_for(ctx, ob, "mark")
    if not cands:                                                           # nothing live to mark (every candidate refuted or excluded)
        return {"n_cands": n_cands_bin(0), "all_visible": False, "answers": [], "status_before": ob.status, "status_after": ob.status, "resolves": False,
                "images": [], "skipped": "no live candidate"}
    answers, images = [], []
    all_vis = True
    for cam in HOME_CAMS:
        fh = ctx.frames_hi[cam]
        vis = {L: visible(fh, c.center) for L, c in by.items()}
        marks = [(vis[L]["uv"], L) for L in letters if vis[L]["visible"]]
        all_vis = all_vis and len(marks) == len(by)
        iid = _image_id(ctx, cam)
        if len(by) >= 2:
            if len(marks) < 2:
                answers.append({"camera": cam, "skipped": "fewer than two candidates visible"}); continue
            used = "".join(sorted(L for _, L in marks))                      # the question lists the letters alphabetically, as the spike did
            img = draw_markers(fh.rgb, marks)
            r = ask_vocab(ctx.molmo, img, used, ob.prompt, ctx.vocab); r["camera"] = cam; r["letters"] = used
            if r["letter"] in by:
                ob.vote(iid, by[r["letter"]].id, Witness(iid, "VerifyMarked", cam))
        else:
            L = letters[0]
            if not vis[L]["visible"]:
                answers.append({"camera": cam, "skipped": "candidate not visible"}); continue
            img = draw_markers(fh.rgb, [(vis[L]["uv"], L)])
            r = ask_yesno(ctx.molmo, img, L, ob.prompt); r["camera"] = cam; r["letters"] = L
            if r["answer"] == "yes":
                ob.vote(iid, by[L].id, Witness(iid, "VerifyMarked", cam))
            elif r["answer"] == "no" and ob.votes.get(iid) == by[L].id:
                del ob.votes[iid]
        if ctx.save_image is not None:
            images.append(ctx.save_image(f"{ctx.tag}_{ob.name}_{cam}_verify", img))
        answers.append(r)
    before = ob.status
    _recheck_duplicates(ctx, belief)
    after = ob.update_status()
    return {"n_cands": n_cands_bin(len(cands)), "all_visible": all_vis, "answers": answers, "status_before": before, "status_after": after,
            "resolves": after == "confirmed", "images": images}


def view_plan(ctx: Context, ob: ObjectBelief, fallback_xy=None) -> list:
    """The eleven poses of stage 1 for this object's candidates (candidate-aware first), minus pose twins. An object without live candidates gets the
    seven family poses around a search centre on the table: `fallback_xy` (the loop passes the mean of the other objects' candidate centres), else the
    point SEARCH_AHEAD_M in front of the robot base."""
    cands = [{"center": c.center} for c in ob.cands_for_marking()]
    lead = ob.leader()[0]
    if lead is not None:
        c = np.asarray(lead.center, float)
    else:
        xy = np.asarray(fallback_xy, float)[:2] if fallback_xy is not None else np.asarray(ctx.scene.base_pos, float)[:2] + np.array([SEARCH_AHEAD_M, 0.0])
        c = np.array([float(xy[0]), float(xy[1]), float(ctx.scene.table_top)])
    u = horizontal_dir(ctx.frames["agentview"].t, c)
    a_views = candidate_views(cands, u) if cands else []
    twins = {p["same_as"] for p in a_views if p.get("same_as")}
    fam = [{"name": s.name, **dict(zip(("cam_pos", "cam_quat"), camera_pose(c, u, s))), "c1": None, "c2": None, "same_as": None} for s in FAMILY if s.name not in twins]
    return a_views + fam


def observe_view(ctx: Context, ob: ObjectBelief, view: dict, plan_ctxs: list, true_ctx, grasp_target: bool = True, hypotheses_capped: bool = False, belief=None) -> tuple:
    """Spec 3.5: reachability against the leaders' planning state (plan_ctxs[0]); the IK solution must also be free in every alternative neighbour
    hypothesis (plan_ctxs[1:], from `hypotheses`); then the real wrist camera posed there, one more image and vote, and the extent checks on the view's
    candidate (spec 3.2). The true-state collision result goes to the eval record only."""
    reach = reachability(ctx.kin, ctx.world, view["cam_pos"], view["cam_quat"], plan_ctxs[0], true_ctx)
    available, blocked_by, pairs_h = bool(reach["available"]), None, []
    if available:
        for i, pc in enumerate(plan_ctxs[1:], start=1):
            chk = ctx.world.check(np.asarray(reach["q"], float), pc)
            if not chk.free:
                available, blocked_by, pairs_h = False, i, [[str(a), str(b), float(d)] for a, b, d in chk.pairs[:5]]
                break
    rec = {"view": view["name"], "tier": TIER[view["name"]], "same_as": view.get("same_as"), "available": available, "ik_ok": bool(reach["ik_ok"]),
           "roll_deg": reach["roll_deg"], "n_ik": reach["n_ik"], "pairs_est": reach["pairs_est"], "n_hypotheses": len(plan_ctxs),
           "hypotheses_capped": bool(hypotheses_capped), "blocked_by_hypothesis": blocked_by, "pairs_hypothesis": pairs_h, "resolves": False, "status_after": ob.status}
    ev = {"view": view["name"], "free_true": reach["free_true"], "pairs_true": reach["pairs_true"]}
    if not available:
        return rec, ev
    with PosedWristCapture(ctx.scene) as pw:
        f1 = pw.capture(reach["q"], 1, ctx.est.W, ctx.est.H); f2 = pw.capture(reach["q"], 2, ctx.est.W, ctx.est.H)
    f1.name = f2.name = view["name"]
    ctx.keep.extend((f1, f2))
    ch = ctx.hybrid.ground_camera(f1, f2, ob.prompt, view["name"])
    rec["grounding"] = ch.info.to_dict()
    if ch.mask is not None:
        cand, raw = _estimate(ctx, ob, f1, view["name"], ch.mask, ch.score, ch.gap, stable_seed(ctx.tag, ob.name, view["name"]), True, "ObserveView")
        rec["candidate"] = None if cand is None else cand.id
        if cand is not None:
            flags = extent_flags(raw, None, ctx.knowledge.env_p90(cand.shape_bin), grasp_target, f1.t)
            for k, v in flags.items():
                cand.flags[k] = bool(cand.flags.get(k)) or bool(v)
            rec["flags"] = dict(cand.flags)
    _recheck_duplicates(ctx, belief)
    rec["status_after"] = ob.update_status()
    rec["resolves"] = rec["status_after"] == "confirmed"
    return rec, ev


def _best_camera(ctx: Context, cands: list, letters: list) -> tuple:
    best = None
    for cam in HOME_CAMS:
        vis = {L: visible(ctx.frames_hi[cam], c.center) for L, c in zip(letters, cands)}
        n = sum(1 for v in vis.values() if v["visible"])
        if best is None or n > best[1]:
            best = (cam, n, vis)
    return best


def _marks_dict(cands: list, letters: list, vis: dict) -> dict:
    return {L: {"center": [float(v) for v in c.center], "visible": bool(vis[L]["visible"])} for L, c in zip(letters, cands)}


def ask_user(ctx: Context, ob: ObjectBelief, kind: str = "which", belief=None) -> dict:
    """Spec 3.6 (amended at pre-flight) and 8: one "which letter" question with a marked image; the answer is a human witness. A letter confirms that
    candidate and writes a binding for the name (its shape bin; no new exclusion, no distinctness fact: those come from the proactive clarification of a
    pair; `knowledge.bind` keeps an earlier, different bin and records the conflict). 'none' refutes the candidates whose marks were drawn: the task giver
    judges what the image shows, so it says nothing about a candidate hidden in that camera (amended after the runs, 2026-10-06: the run version refuted
    every marked candidate)."""
    if kind == "on_table":
        a = ctx.oracle.answer({"kind": "on_table", "object": ob.name, "prompt": ob.prompt, "marks": {}})["answer"]
        return {"kind": kind, "answer": a, "status_after": ob.status, "resolves": False, "image": None}
    cands, letters, by = _marks_for(ctx, ob, "ask")
    cam, n_vis, vis = _best_camera(ctx, cands, letters)
    if n_vis == 0:
        return {"kind": kind, "camera": cam, "n_visible": 0, "letters": letters, "answer": "no_visible_candidate", "skipped": True, "status_after": ob.status, "resolves": False, "image": None}
    marks = _marks_dict(cands, letters, vis)
    img_path = None
    if ctx.save_image is not None:
        img_path = ctx.save_image(f"{ctx.tag}_{ob.name}_{cam}_ask", draw_markers(ctx.frames_hi[cam].rgb, [(vis[L]["uv"], L) for L in letters if vis[L]["visible"]]))
    a = ctx.oracle.answer({"kind": "which", "object": ob.name, "prompt": ob.prompt, "marks": marks})["answer"]
    bound = None
    if a in by:
        ob.human, bound = by[a].id, by[a].shape_bin
        kept = ctx.knowledge.bindings.get(ob.prompt, {}).get("excludes", [])          # an earlier pair clarification's exclusion stays
        if ctx.learn_knowledge:
            ctx.knowledge.bind(ob.prompt, bound, kept, {"kind": "which", "answer": a, "tag": ctx.tag, "image": img_path})
            f = EX.features(ctx.frames_hi[cam].rgb, vis[a]["uv"]) if vis[a]["visible"] else None            # commit 2 Task 6: the confirmed candidate's appearance
            if f is not None:
                ctx.knowledge.add_exemplar(ob.prompt, f, EX.EXTRACTOR, {"kind": "which", "answer": a, "tag": ctx.tag, "camera": cam, "image": img_path})
    elif a == "none":
        ob.refuted.extend(c.id for L, c in zip(letters, cands) if vis[L]["visible"] and c.id not in ob.refuted)      # the drawn candidates only
    _recheck_duplicates(ctx, belief)
    status = ob.update_status()
    return {"kind": kind, "camera": cam, "n_visible": n_vis, "letters": letters, "answer": a, "status_after": status, "resolves": status == "confirmed",
            "image": img_path, "bound": bound}


def clarify_pair(ctx: Context, belief: SceneBelief, prompt_a: str, prompt_b: str) -> dict:
    """Spec 4.1: the proactive clarification of a confusable pair, once per environment: both names' candidates in one marked image, one question per name;
    the answers become bindings (shape bin, exclusion) and a distinctness fact. The record's id "{environment_id}:{a}~{b}" (names sorted) counts the pair
    once however many step records carry it (gate E-3); `tag` says in which state it was asked."""
    name_of = {ob.prompt: ob.name for ob in belief.objects.values()}
    obs = [belief.objects[name_of[p]] for p in (prompt_a, prompt_b) if p in name_of]
    merged = []                                                   # one entry per distinct body: (center, source candidate)
    for ob in obs:
        for c in ob.cands_for_marking():
            if all(np.linalg.norm(c.xy - m[1].xy) >= AGREE_M for m in merged):
                merged.append((ob, c))
    merged = sorted(merged, key=lambda m: (-m[0].support().get(m[1].id, 0), m[1].id))[:len(LETTERS)]     # at most four marks, the best supported first
    letters = shuffled_letters(len(merged), ctx.tag, prompt_a, prompt_b, "clarify")
    cands = [m[1] for m in merged]
    cam, n_vis, vis = _best_camera(ctx, cands, letters) if cands else (HOME_CAMS[0], 0, {})
    marks = _marks_dict(cands, letters, vis) if cands else {}
    pa, pb = sorted((prompt_a, prompt_b))
    if n_vis == 0:                                                        # nothing to point at: no question, the pair's budget stays unspent
        return {"id": f"{belief.environment_id}:{pa}~{pb}", "tag": ctx.tag, "pair": [prompt_a, prompt_b], "camera": cam, "answers": {}, "letters": letters,
                "image": None, "bound": {}, "skipped": "no visible candidate"}
    img_path = None
    if ctx.save_image is not None and cands:
        img_path = ctx.save_image(f"{ctx.tag}_clarify_{prompt_a}_{prompt_b}".replace(" ", "-"), draw_markers(ctx.frames_hi[cam].rgb, [(vis[L]["uv"], L) for L in letters if vis[L]["visible"]]))
    answers, chosen = {}, {}
    for ob in obs:
        a = ctx.oracle.answer({"kind": "which", "object": ob.name, "prompt": ob.prompt, "marks": marks})["answer"] if cands else "none"
        answers[ob.prompt] = a
        if a in dict(zip(letters, cands)):
            src = dict(zip(letters, cands))[a]
            own = ob.add_candidate(src.center, src.extent, src.yaw, src.hd, src.camera, points=src.points)
            ob.human = own.id; chosen[ob.prompt] = own
        ob.update_status()
    _recheck_duplicates(ctx, belief)                                      # the picks moved two leaders: D is recomputed for every object
    if ctx.learn_knowledge:                                               # frozen / off(E): the answers act on this state's belief only
        for ob in obs:
            other = prompt_b if ob.prompt == prompt_a else prompt_a
            c = chosen.get(ob.prompt)
            ctx.knowledge.bind(ob.prompt, (None if c is None else c.shape_bin), [other], {"answers": answers, "tag": ctx.tag, "image": img_path})
            L = answers.get(ob.prompt)
            if c is not None and L in vis and vis[L]["visible"]:                                             # commit 2 Task 6: an exemplar per confirmed name
                f = EX.features(ctx.frames_hi[cam].rgb, vis[L]["uv"])
                if f is not None:
                    ctx.knowledge.add_exemplar(ob.prompt, f, EX.EXTRACTOR, {"kind": "clarify", "answer": L, "tag": ctx.tag, "camera": cam, "image": img_path})
        ctx.knowledge.declare_different(prompt_a, prompt_b)
        key = ctx.knowledge.pair_key(prompt_a, prompt_b)
        if key not in ctx.knowledge.clarified:
            ctx.knowledge.clarified.append(key)
    for ob in obs:
        apply_bindings(ob, (ctx.knowledge if ctx.use_bindings else Knowledge(ctx.knowledge.environment_id)), ctx.pairs)     # off(E): bindings as if empty, name class from the pairs alone
    return {"id": f"{belief.environment_id}:{pa}~{pb}", "tag": ctx.tag, "pair": [prompt_a, prompt_b], "camera": cam, "answers": answers, "letters": letters,
            "image": img_path, "bound": {p: (c.shape_bin if c else None) for p, c in chosen.items()}, "skipped": None}


def yes_no_check(ctx: Context, ob: ObjectBelief, cam: str):
    """Spec 3.8: 'is the marked object the {prompt}?' on the leader in a home frame; evidence kind by camera class (weights in verify.WEIGHTS)."""
    lead = ob.leader()[0]
    if lead is None:
        return None
    v = visible(ctx.frames_hi[cam], lead.center)
    if not v["visible"]:
        return None
    r = ask_yesno(ctx.molmo, draw_markers(ctx.frames_hi[cam].rgb, [(v["uv"], "A")]), "A", ob.prompt)
    kind = "vlm_yesno_wrist" if cam == "robot0_eye_in_hand" else "vlm_yesno_agent"
    return Evidence(kind, {"answer": r["answer"], "raw": r["raw"], "camera": cam, "candidate": lead.id})


def plan_state(ctx: Context, belief: SceneBelief, hypothesis: dict | None = None):
    """The planning state from the belief: every object with a leader at its pose (or the hypothesised candidate); a pose fitted for another candidate is
    not used, the candidate's own centre and yaw are (R-21). A working object without a leader is parked PARK_BEHIND_M behind the robot base, never at
    its true pose, and listed in info["unperceived"] (R-24). As in the pilot, z, tilt and the cans' yaw come from the true state through
    `estimate_to_state` (spec Section 11). Commit 2, Task 4 (spec v1.2 §5.2 item 3): a candidate's own centre is corrected by the amodal corrector when its
    cloud comes from a home camera image (every object, not only the target; the +9.6 mm neighbour bias of the audit); a fitted pose is already
    corrected and is left alone. info["poses"] records what the planner was given, info["corrections"] the shifts."""
    ests, unperceived, poses_info, corrections = {}, [], {}, {}
    park = np.asarray([float(ctx.scene.base_pos[0]) - PARK_BEHIND_M, float(ctx.scene.base_pos[1]), float(ctx.scene.table_top)], float)
    for name, ob in belief.objects.items():
        cand = hypothesis[name] if hypothesis and name in hypothesis else ob.leader()[0]
        if cand is None:                                                                 # nothing perceived: parked far behind the base, not at its true pose (R-24)
            e = ObjectEstimate(name=name, view="agentview"); e.center = park.copy(); e.yaw = 0.0; e.failed = False
            ests[name] = e; unperceived.append(name); poses_info[name] = {"xy": [float(park[0]), float(park[1])], "yaw": 0.0, "source": "parked"}; continue
        own = ob.pose if ob.pose and ob.pose.get("candidate") == cand.id else None       # a pose fitted for another candidate is stale (R-21)
        use_own = bool((not hypothesis or name not in hypothesis) and own)
        center = np.asarray((own if use_own else {"center": cand.center})["center"], float); yaw = own["yaw"] if use_own else cand.yaw
        source = "fitted_pose" if use_own else "candidate"
        if not use_own and ctx.corrector is not None and cand.points is not None and cand.camera in HOME_CAMS and cand.image_id not in ctx.nonhome_images and cand.camera in ctx.frames:
            f, cxy, cinfo = shape_and_correction(ctx.corrector, cand.points, center, ctx.frames[cand.camera].t, cand.camera, ctx.scene.table_top)
            corrections[name] = {"raw": [float(center[0]), float(center[1])], "corrected": [float(cxy[0]), float(cxy[1])], "k": cinfo.get("k"), "camera": cand.camera}
            center = np.array([float(cxy[0]), float(cxy[1]), float(center[2])]); source = "candidate_corrected"
        e = ObjectEstimate(name=name, view="agentview"); e.center = center; e.yaw = yaw; e.failed = False
        ests[name] = e; poses_info[name] = {"xy": [float(center[0]), float(center[1])], "yaw": (None if yaw is None else float(yaw)), "source": source}
    st, info = estimate_to_state(ctx.scene.world_state(), ests, ctx.canonical, fallback=None, box_like=ctx.cfg.box_like)
    return st, {**info, "unperceived": unperceived, "poses": poses_info, "corrections": corrections}


def hypotheses(belief: SceneBelief, target: str, cap: int = HYPOTHESES_CAP) -> tuple:
    """The alternative states of the contested neighbours (spec 3.5, 3.7): every combination of their live candidates except the all-leaders one, as
    [{name: Candidate}], and whether the cap cut them: more than `cap` alternatives return none (the leaders only) with capped = True."""
    contested = [(n, o) for n, o in belief.objects.items() if n != target and o.status == "contested" and len(o.cands_for_marking()) > 1]
    if not contested:
        return [], False
    if int(np.prod([len(o.cands_for_marking()) for _, o in contested])) - 1 > cap:
        return [], True
    leaders = {n: o.leader()[0] for n, o in contested}
    out = []
    for combo in itertools.product(*[o.cands_for_marking() for _, o in contested]):
        hyp = {n: c for (n, _), c in zip(contested, combo)}
        if any(hyp[n] is not leaders[n] for n in hyp):
            out.append(hyp)
    return out, False


def act(ctx: Context, belief: SceneBelief, target: str, dest, call_id: str, rng, hypotheses_cap: int = HYPOTHESES_CAP, refit: bool = True) -> tuple:
    """Spec 3.7 and 4.6. The pose: with `refit`, an OBB fit of the clouds of the images that support the leader, its jitter seeded by `call_id` so the
    executor's noise stream `rng` is not drawn before `execute` (spec 9.1); without it (the one-shot arms) the pose the one-shot estimate set is used as
    it is and no fit runs, unless there is no pose or it names another candidate (then it is refitted, R-21). The corrector is applied only when every
    fitted cloud comes from a home image (geometry["home_only"], R-22, R-38, R-44). Then the leaders' rollout gives the grasp the executor will take (the
    first feasible grasp candidate: info["grasp_candidate"], info["grasp_ok_leaders"]), and a rollout runs under every alternative of the contested
    neighbours (`hypotheses`); an alternative whose rollout fails, or takes another grasp candidate than the leaders', blocks (R-26): its neighbours are
    reported in info["blocked"] and nothing is executed; else the executor runs."""
    ob = belief.objects[target]
    lead = ob.leader()[0]
    keys = [k for k in ctx.clouds if k[0] == target and k[1] == lead.id and ob.votes.get(k[2]) == lead.id]
    cams = {k[2].rsplit(":", 1)[-1] for k in keys}
    if keys:                                                                             # the corrector's camera is the one the fitted clouds come from (R-27, as the pilot's principal_camera)
        cam = "robot0_eye_in_hand" if cams <= {"robot0_eye_in_hand"} else "agentview"
        home_only = cams <= set(HOME_CAMS) and not any(k[2] in ctx.nonhome_images for k in keys)   # a posed view's cloud changes the viewing direction the corrector was learned for (R-22, R-38)
    else:
        cam = lead.camera if lead.camera in HOME_CAMS else "agentview"
        home_only = lead.camera in HOME_CAMS and lead.image_id not in ctx.nonhome_images     # a leader born in a non-home capture (R-44)
    cam_xyz = ctx.frames[cam].t
    fitted = bool(refit or ob.pose is None or ob.pose.get("candidate") != lead.id)
    if fitted:
        supporting = [ctx.clouds[k] for k in keys]
        geo = ctx.geometry.estimate(supporting or [lead.points], cam_xyz, cam, np.random.default_rng(stable_seed(call_id, "geo")), correct=home_only)
        if geo is not None:
            geo["home_only"] = home_only
            ob.pose = {"center": geo["center"], "yaw": geo["yaw"], "candidate": lead.id}
    else:
        f, _, _ = shape_and_correction(None, lead.points, lead.center, cam_xyz, cam, ctx.scene.table_top)
        geo = {"center": [float(v) for v in ob.pose["center"]], "center_raw": [float(v) for v in lead.center], "yaw": ob.pose["yaw"], "shape": f,
               "corr_info": None, "points": lead.points, "home_only": True}
    st, info = plan_state(ctx, belief)
    r0 = ctx.prim.rollout(st, target, dest, stable_seed(call_id, "hyp", "leaders"))     # the grasp the executor will take (first feasible candidate under the leaders)
    hyps, capped = hypotheses(belief, target, hypotheses_cap)
    blocked = set(); failed_hyps = []
    for hyp in hyps:
        st_h, _ = plan_state(ctx, belief, hypothesis=hyp)
        r = ctx.prim.rollout(st_h, target, dest, stable_seed(call_id, "hyp", *[c.id for c in hyp.values()]))
        if not r.grasp_ok or (r0.grasp_ok and r.candidate_idx != r0.candidate_idx):     # R-26: that same grasp must be the one every alternative allows
            blocked.update(n for n, c in hyp.items() if c is not belief.objects[n].leader()[0])
            failed_hyps.append({"hypothesis": {n: c.id for n, c in hyp.items()}, "grasp_ok": bool(r.grasp_ok), "candidate_idx": (None if r.candidate_idx is None else int(r.candidate_idx)), "detail": getattr(r, "detail", None)})
    geo_rec = None if geo is None else {"center": geo["center"], "center_raw": geo["center_raw"], "yaw": geo["yaw"], "shape": geo["shape"].to_dict(),
                                        "corr_info": geo["corr_info"], "fitted": fitted, "home_only": geo.get("home_only", True)}
    out = {"blocked": sorted(blocked), "plan_state_info": info, "geometry": geo_rec, "hypotheses": len(hyps), "hypotheses_capped": capped,
           "grasp_candidate": (None if r0.candidate_idx is None else int(r0.candidate_idx)), "grasp_ok_leaders": bool(r0.grasp_ok),
           "collisions": {"blocked_by": sorted(blocked), "leaders_rollout": getattr(r0, "detail", None), "failed_hypotheses": failed_hyps}}     # commit 2 Task 4: the planner's conclusion in full (spec v1.2 5.2 item 6)
    ctx.prim.last_record = None                       # the executor's record, read by the driver for calls.eval.jsonl and the truth plan success
    if blocked:
        return None, out
    rec = ctx.prim.execute(target, dest, call_id, rng, plan_state=st)
    ctx.prim.last_record = rec
    ctx._last_geometry = geo
    return rec, out


def learn_from_contact(ctx: Context, rec, geometry: dict | None, target: str):
    """The pilot's `_learn`: the contact log's agent-visible fields into the corrector's observation (spec Section 7)."""
    if ctx.corrector is None or geometry is None or rec is None or not rec.contact:
        return None
    if geometry.get("home_only") is False:                                  # R-22: a union with a posed view is not the regime the k table describes
        return None
    visible_fields = {k: v for k, v in rec.contact.items() if not k.startswith("truth")}
    zg = ctx.prim.grasp_height(target)
    obs = observation_from_contact(visible_fields, np.asarray(geometry["center_raw"], float)[:2], geometry["points"], geometry["shape"], z_band=(zg - 0.015, zg + 0.015))
    return None if obs is None else ctx.corrector.observe(geometry["shape"], obs)


def physical_evidence(rec) -> Evidence:
    """Physical outcome of a call from its agent-visible RunRecord (records.py): placed = the executor's own dest check, closed on nothing = gap below 4 mm."""
    return evidence_from_run(run_record_from_call(rec))


# ---------------------------------------------------------------------- commit 2, Task 5: recovery handlers as skills (spec v1.2 2.2)
def reperceive_then_grasp(ctx: Context, belief: SceneBelief, target: str) -> dict:
    """The handler after `no_hold` (closed on nothing) or a lost hold (lift / transport failed): fresh home frames, the target's old votes and witnesses
    dropped (the images no longer describe the scene, R-30), the old frames kept alive for the cache (R-31), the wrist image filed as non-home (R-38),
    one more grounding of the target; the grasp that follows is the loop's next act. Returns what it did (agent-visible)."""
    ctx.keep.extend([ctx.frames, ctx.frames_hi])
    ctx.frames, ctx.frames_hi = ctx.est.capture_views(seg=False), ctx.est.capture_views(seg=False, scale=2)
    ctx.tag = ctx.tag + "+r"
    ctx.nonhome_images.add(f"{ctx.tag}:robot0_eye_in_hand")
    ob = belief.objects[target]
    ob.human = None
    ob.votes.clear(); ob.witnesses.clear(); ob.update_status()
    ground_home(ctx, belief, [target], target)
    return {"handler": "reperceive_then_grasp", "tag": ctx.tag, "status_after": ob.status, "leader": (None if ob.leader()[0] is None else ob.leader()[0].id)}


def clear_nearest_blocker(ctx: Context, belief: SceneBelief, target: str, blocked: list, call_id: str, rng) -> tuple:
    """The handler after `blocked` (an alternative of a contested neighbour would take another grasp or none, R-26): the blocking neighbour whose leader
    stands nearest to the target's leader is relocated to the fixed region P (D22) by the executor on the belief's planning state; the act follows as the
    loop's next attempt. Returns (the executor's CallRecord or None, info)."""
    tgt = belief.objects[target].leader()[0]
    cands = [(float(np.linalg.norm(belief.objects[n].leader()[0].xy - tgt.xy)), n) for n in blocked if belief.objects[n].leader()[0] is not None] if tgt is not None else []
    if not cands:
        return None, {"handler": "clear_nearest_blocker", "skipped": "no blocker with a leader", "blocked": list(blocked)}
    _, mover = min(cands)
    st, info = plan_state(ctx, belief)
    rec = ctx.prim.execute(mover, P_REGION, call_id, rng, plan_state=st)
    return rec, {"handler": "clear_nearest_blocker", "moved": mover, "dest": "P", "blocked": list(blocked), "plan_state_info": {k: info.get(k) for k in ("unperceived", "poses")}}


def verify_then_retry(ctx: Context, belief: SceneBelief, blocked: list) -> list:
    """The other remedy after `blocked` (commit 5, A's review R-5; v1.1's path as a named skill with its own entry): the blocked neighbours' marked
    check (`verify_marked`, which may resolve the contest whose alternative blocked), after which the loop retries the act on the leaders only
    (`hypotheses_cap=0`) as the step's next attempt. Returns the names checked (agent-visible); the loop charges the checks and books the entry from
    the retry's outcome. Chosen against `clear_nearest_blocker` by the two entries (decide.choose_remedy)."""
    for n in blocked:
        verify_marked(ctx, belief.objects[n], belief=belief)
    return list(blocked)
