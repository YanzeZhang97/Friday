"""One task step of the agent (spec Sections 4 and 6): perceive, doubt, decide, execute, verify, update; the arms B0 / B1 (one-shot) and the ablations.
One step is one call of a plan branch; a plan branch of a state is one episode with its own budget (spec 4.4, amended at pre-flight). The agent record
and the eval record (truth: landings, the executor's CallRecord fields, the layout's labels) are written to separate files; the agent record passes the
name guard. Declared assumption: the executor's stage checks (held after lift, placed) stand in for the robot's own outcome sensing (spec Section 11)."""
from __future__ import annotations
from dataclasses import dataclass
import numpy as np
from cap_pilot.perception import TextGrounder, best_result, CamGrounding
from cap_pilot.grounding import CamChoice, landing
from cap_pilot.collision import CheckContext
from cap_pilot.observe_measure import HOME_CAMS
from cap_pilot.primitive import G_BASKET, P_REGION
from cap_pilot.agent import routines as R
from cap_pilot.agent.belief import SceneBelief, ObjectBelief, Witness, ordered_extent
from cap_pilot.agent.decide import Budget, Counters, Options, POLICIES, choose_remedy
from cap_pilot.agent.persist import guard_record
from cap_pilot.agent.registry import DEFAULT as DEFAULT_REGISTRY
from cap_pilot.agent.records import run_record_from_call
from cap_pilot.agent.verify import Evidence, verdict_from, Reliabilities, WEIGHTS

ARMS = ("B0", "B1", "B2", "B2-noask", "B2-noobserve", "B2-noverify", "B2-fixed", "B2-frozen", "B2-noproactive")
MAX_ACTIONS = 16                                                   # 11 views + VerifyMarked + AskUser + Act + a grasp retry (the fixed-order ablation needs them all)
VIEW_CHECK_S = 0.5                                                 # the render-and-check part of the ObserveView cost (spec 5: move 3.0 + check 0.5); a view found unavailable costs only this
DESTS = {"G": G_BASKET, "P": P_REGION}


@dataclass
class StepConfig:
    arm: str
    oneshot: bool
    grounding: str
    policy: str
    ask_allowed: bool
    observe_allowed: bool
    verify_allowed: bool
    proactive: bool
    learn: bool
    abstain_without_ask: bool
    ask_cost: float
    budget: Budget
    memory_off: frozenset = frozenset()      # memory kinds switched off (--memory-off): subset of B, T, E
    memory_freeze: bool = False              # --memory-freeze: nothing is written to any memory
    recovery: bool = True                    # commit 2 Task 5: the recovery handlers (reperceive_then_grasp, clear_nearest_blocker); False = the v1.1 retry paths (arm A0, the continuity run)


def step_config(arm: str, ask_cost: float, memory_off=(), memory_freeze: bool = False, policy: str | None = None, recovery: bool = True) -> StepConfig:
    """`policy`: "d15" (commit 2 default, spec v1.2 §3), "ev-v11" (the v1.1 expected-value rule, an ablation) or None (d15; B2-fixed keeps its fixed order)."""
    if arm not in ARMS:
        raise ValueError(f"unknown arm {arm}; one of {ARMS}")
    if not set(memory_off) <= {"B", "T", "E"}:
        raise ValueError(f"unknown memory kind in {tuple(memory_off)}; B, T or E")
    if policy is not None and policy not in POLICIES:
        raise ValueError(f"unknown policy {policy}; one of {tuple(POLICIES)}")
    c = StepConfig(arm, oneshot=arm in ("B0", "B1"), grounding=("text" if arm == "B0" else "hybrid"), policy=("fixed" if arm == "B2-fixed" else (policy or "d15")),
                   ask_allowed=arm != "B2-noask", observe_allowed=arm != "B2-noobserve", verify_allowed=arm != "B2-noverify", proactive=arm not in ("B0", "B1", "B2-noproactive"),
                   learn=arm != "B2-frozen", abstain_without_ask=arm == "B2-noask", ask_cost=ask_cost, budget=Budget(),
                   memory_off=frozenset(memory_off), memory_freeze=bool(memory_freeze), recovery=bool(recovery))
    return c


def apply_memory_switches(scfg: StepConfig, table, corrector, ctx) -> dict:
    """--memory-freeze: nothing is written (table, corrector, knowledge); --memory-off K: kind K is neither read nor written (B / T entries answer with their
    declared priors; E bindings are not applied; the corrector, T with a B stamp, is frozen under T). Defaults leave everything as v1.1."""
    from cap_pilot.agent.registry import DEFAULT
    off = set(scfg.memory_off)
    table.off_routines = set().union(*(DEFAULT.routines_of_kind(k) for k in off)) if off else set()
    if scfg.memory_freeze:
        scfg.learn = False
    if corrector is not None:                                                    # the switches own the flag: a corrector saved frozen by an ablation run does not stay frozen silently
        corrector.frozen = bool(scfg.memory_freeze or "T" in off)
    ctx.use_bindings = "E" not in off
    ctx.learn_knowledge = not (scfg.memory_freeze or "E" in off)
    return {"off": sorted(off), "freeze": bool(scfg.memory_freeze), "table_off_routines": sorted(table.off_routines), "learn": bool(scfg.learn)}


class TextAsHybrid:
    """B0's grounding behind the hybrid's `ground_camera` interface: the top-scored text instance, no Molmo."""

    def __init__(self, sam3):
        self.sam3, self.molmo, self.scale = sam3, None, 2

    def ground_camera(self, fr, src, prompt: str, cam: str) -> CamChoice:
        text = sorted(self.sam3.segment(fr.rgb, prompt, cam=cam), key=lambda r: -float(r["score"]))
        mask, score, gap = best_result(text)
        info = CamGrounding(used="text", rule="instance", n_instances=len(text), instance_index=(0 if text else None), flag=None)
        return CamChoice(mask=mask, score=score, gap=gap, info=info, text=text, point_results=None)

    def masks(self, frames: dict, prompt: str, frames_hi=None):
        return TextGrounder(self.sam3).masks(frames, prompt, None)


def oneshot_estimate(ctx: R.Context, grounder, belief: SceneBelief, names: list) -> dict:
    """B0 / B1: the pilot's one-shot multi-view estimate (merge rule, corrector) as one candidate with two home votes and a pose; no doubt handling.
    `routines.act` uses this pose as it is when the loop passes refit=False (the one-shot arms)."""
    out = {}
    for name in names:
        ob = belief.objects.setdefault(name, ObjectBelief(name, ctx.cfg.prompts[name]))
        masks = grounder.masks(ctx.frames, ob.prompt, ctx.frames_hi if getattr(grounder, "scale", 1) > 1 else None)
        ctx.est.rng = np.random.default_rng(R.stable_seed(ctx.tag, name, "oneshot"))
        e = ctx.est.estimate_from_masks(ctx.frames, name, masks, "multiview")
        if e.failed or e.center is None:
            ob.update_status(); out[name] = {"failed": True, "reason": e.reason}; continue
        cam = "robot0_eye_in_hand" if e.merge_mode == "wrist" else "agentview"
        f, cxy, info = R.shape_and_correction(ctx.corrector, e.points, e.center, ctx.frames[cam].t, cam, ctx.scene.table_top)
        cand = ob.add_candidate(e.center, (None if e.extent is None else ordered_extent(e.extent, e.R)), e.yaw, f.hd, cam, points=e.points)
        for c in HOME_CAMS:
            ob.vote(f"{ctx.tag}:{c}", cand.id, Witness(f"{ctx.tag}:{c}", "OneShot", c))
        ob.pose = {"center": [float(cxy[0]), float(cxy[1]), float(e.center[2])], "yaw": (None if e.yaw is None else float(e.yaw)), "candidate": cand.id}
        ob.update_status()
        out[name] = {"failed": False, "merge_mode": e.merge_mode, "status": ob.status, "corr_info": info}
    return out


class AgentStep:
    """The steps of one state. `truth_xy` is read at each landing (the driver refreshes the dict in place after every call); `base` goes into both records,
    `eval_base` (the layout's labels: band, clearance) into the eval record only. The proactive log holds the clarifications asked in this state."""

    def __init__(self, ctx: R.Context, cfg: StepConfig, writer_agent, writer_eval, truth_xy: dict, base: dict, store=None, eval_base: dict | None = None, registry=None):
        self.ctx, self.cfg, self.wa, self.we, self.truth, self.base, self.store = ctx, cfg, writer_agent, writer_eval, truth_xy, dict(base), store
        self.eval_base = dict(eval_base or {})
        self.skills = registry or DEFAULT_REGISTRY                                   # the nine skills are called through the registry (late-bound to routines.py)
        self.proactive_log = []
        self._target, self._views, self._eval_views = None, None, []
        self.asked_names = set()                                                     # commit 3 Task 2 (spec §3): targets whose question was answered in this state; one question per name per task

    # ----------------------------------------------------------------- perception
    def prepare_state(self, belief: SceneBelief, working: list, target: str) -> dict:
        ctx = self.ctx
        if self.cfg.oneshot:
            grounder = TextAsHybrid(ctx.hybrid.sam3) if self.cfg.grounding == "text" else ctx.hybrid
            return {"oneshot": oneshot_estimate(ctx, grounder, belief, working)}
        names = list(working)
        pairs_here = []
        if self.cfg.proactive:
            prompts = set(ctx.cfg.prompts.values())
            for a, b in sorted(ctx.pairs):
                if a in prompts and b in prompts and ctx.knowledge.pair_key(a, b) not in ctx.knowledge.clarified:
                    pairs_here.append((a, b))
                    for p in (a, b):
                        n = next(n for n, pr in ctx.cfg.prompts.items() if pr == p)
                        if n not in names:
                            names.append(n)
        rec = {"grounding": self.skills.call("ground_home", ctx, belief, names, target), "proactive": []}
        for a, b in pairs_here:
            rec["proactive"].append(self.skills.call("clarify_pair", ctx, belief, a, b))
        self.proactive_log.extend(rec["proactive"])
        return rec

    # ----------------------------------------------------------------- helpers
    def _fallback_xy(self, belief: SceneBelief, ob: ObjectBelief):
        """The search centre for an object without candidates: the mean of the other objects' live candidate centres (None if there are none)."""
        pts = [c.center[:2] for n, o in belief.objects.items() if n != ob.name for c in o.cands_for_marking()]
        return None if not pts else [float(v) for v in np.mean(np.asarray(pts, float), axis=0)]

    def _view_plan(self, belief: SceneBelief, ob: ObjectBelief) -> list:
        if self._views is None:
            self._views = R.view_plan(self.ctx, ob, fallback_xy=self._fallback_xy(belief, ob))
        return self._views

    def _options(self, belief: SceneBelief, ob: ObjectBelief, counters: Counters, ask_blocked: bool = False) -> Options:
        views = []
        if self.cfg.observe_allowed:
            views = [(v["name"], R.TIER[v["name"]], v["name"] not in counters.views_taken) for v in self._view_plan(belief, ob)]   # offered = not yet taken; availability is found at the view's IK check (spec 4.4 as amended)
        vis = [R.visible(self.ctx.frames_hi[c], cand.center)["visible"] for c in HOME_CAMS for cand in ob.cands_for_marking()]
        return Options(views=views, all_visible=bool(vis) and all(vis), ask_allowed=self.cfg.ask_allowed and not ask_blocked, ask_visible=any(vis))   # R-43

    def _reperceive(self, belief: SceneBelief, target: str) -> dict:
        """After a dropped object: fresh home frames and one more grounding of the target (the skill `reperceive_then_grasp`, commit 2; R-30, R-31, R-35,
        R-38 as before). The views are planned again around the new leader (R-40)."""
        out = self.skills.call("reperceive_then_grasp", self.ctx, belief, target)
        self._views = None
        return out

    def _observe(self, belief: SceneBelief, ob: ObjectBelief, params: dict, taken=()) -> dict:
        """One view (spec 3.5): available only if the IK solution is free with the leaders and under every alternative of the contested neighbours. A search
        (absent target) plans the views again around the fallback centre (ruling E9: a plan made around a leader refuted since then would aim at it) and takes
        the first view of that plan not in `taken`, the views taken in this step (fixed after the runs, 2026-10-06)."""
        if params.get("search") and not ob.cands_for_marking():
            self._views = None
        views = self._view_plan(belief, ob)
        if params.get("search"):
            view = next((v for v in views if v["name"] not in taken), None)
        else:
            view = next((v for v in views if v["name"] == params.get("view")), None)
        if view is None:
            return {"view": None, "available": False, "resolves": False, "tier": None}
        hyps, capped = R.hypotheses(belief, ob.name, R.HYPOTHESES_CAP)
        plan_ctxs = [CheckContext(poses=self.skills.call("plan_state", self.ctx, belief)[0].poses)] + [CheckContext(poses=self.skills.call("plan_state", self.ctx, belief, hypothesis=h)[0].poses) for h in hyps]
        rec, ev = self.skills.call("observe_view", self.ctx, ob, view, plan_ctxs, CheckContext(poses=self.ctx.scene.world_state().poses), grasp_target=True, hypotheses_capped=capped, belief=belief)
        self._eval_views.append(ev)
        return rec

    def _landing(self, cand) -> str:
        return "<none>" if cand is None else landing(np.asarray(cand.center, float)[:2], self.truth, self._target)

    def _refresh_truth(self) -> None:
        """The eval side of the loop: after an executed call the true positions may have changed (a drop), and the task giver and the landings read
        this dict (R-32). The driver refreshes it again after the step."""
        poses = self.ctx.scene.world_state().poses
        self.truth.clear(); self.truth.update({n: p[0] for n, p in poses.items() if n in self.ctx.cfg.movable})

    # ----------------------------------------------------------------- one step
    def run(self, belief: SceneBelief, target: str, dest: str, call_id: str, plan: str, call_index: int, rng) -> dict:
        ctx, cfg, table = self.ctx, self.cfg, self.ctx.table
        self._target, self._views, self._eval_views = target, None, []
        self.call_records, self.run_records = [], []                               # every executed attempt of this step, for the driver's calls.eval.jsonl (R-33); its RunRecord beside it
        ob = belief.objects[target]
        counters = Counters()
        if not cfg.verify_allowed:
            counters.verified = True
        confusable = ob.name_class == "confusable_unbound"
        actions, updates, pending, blocked_log = [], [], [], []
        time_s, acted, raised, abstained, infeasible = 0.0, False, False, False, False
        rec_call, info, verdict, evidence, cbin = None, {}, None, [], None
        resolution_landings = []
        home_leader = ob.leader()[0]
        status_home = ob.status
        home_landing, attempts = self._landing(home_leader), []             # eval only: landings are taken before an executed call moves the scene (R-34, R-36)
        belief_home, decisions = belief.to_dict(), []                     # the episode row's home snapshot and decision trace (store/episodes.jsonl)
        on_table_yes = False                                               # the task giver said the absent target is on the table (R-41)
        task_budget_blocked = target in self.asked_names                   # commit 3 Task 2: a question about this target was already answered in an earlier call of this state
        ask_blocked = task_budget_blocked                                  # a question was skipped: no further question in this step (R-43); or the name's task budget is spent
        handler = None                                                     # (name, signature) of the recovery handler whose act is pending (commit 2 Task 5)
        policy = POLICIES[cfg.policy]
        rel = Reliabilities(None if "T" in cfg.memory_off else table)                      # learned verdict weights (commit 2); the declared constants when T is off
        lead_home = home_leader

        def upd(routine, cond, success, weight):
            if cfg.learn and weight > 0 and not table.read_only:                 # a table from another module version predicts but is never updated (spec 5)
                u = table.update(routine, cond, bool(success), float(weight))
                if u is not None:                                                # None: the entry's kind is switched off (--memory-off)
                    u["routine"] = routine; u["success"] = bool(success); updates.append(u)

        def charge(rec_, seconds):                                          # an action's cost_s is exactly what it added to time_s (R-37)
            nonlocal time_s
            time_s += seconds; rec_["cost_s"] += seconds

        for _ in range(MAX_ACTIONS):                                   # the budgets stop the ev policy long before this; the fixed order may take every view
            if cfg.oneshot:
                action = type("A", (), {"routine": "Act" if ob.leader()[0] is not None else "Infeasible", "to_dict": lambda s: {"routine": s.routine, "target": target}})()
                decisions.append({"candidates": [], "chosen": {"routine": action.routine, "params": {}}})
            else:
                trace = []
                action = policy(ob, table, counters, self._options(belief, ob, counters, ask_blocked), cfg.budget, cfg.ask_cost, confusable, trace=trace)
                decisions.append({"candidates": trace, "chosen": {"routine": action.routine, "params": dict(action.params)}})
            a_rec = action.to_dict(); actions.append(a_rec)
            a_rec["cost_s"], a_rec["resolution"] = 0.0, False                # charged seconds and whether a resolution action was spent, set below (R-37)
            if action.routine == "Infeasible" or (action.routine == "ActRaised" and cfg.abstain_without_ask):
                missing = action.routine == "Infeasible" and on_table_yes          # the task giver says it is on the table; the agent cannot find it (R-41)
                infeasible = action.routine == "Infeasible" and not missing; abstained = not infeasible
                a_rec["result"] = {"reason": "on the table but not found"} if missing else "stop"; break
            if action.routine == "VerifyMarked":
                res = self.skills.call("verify_marked", ctx, ob, belief=belief); counters.verified = True
                if res.get("skipped"):                                                   # nothing to mark: no cost, no resolution action, no update
                    a_rec["result"] = res; continue
                if res["answers"] and all(x.get("skipped") for x in res["answers"]):     # no camera could ask: unavailable as above, and not offered again on these images (fixed after the runs)
                    a_rec["result"] = {**{k: v for k, v in res.items() if k != "answers"}, "skipped": "no camera could ask"}; a_rec["answers"] = res["answers"]; continue
                counters.resolutions += 1; a_rec["resolution"] = True; charge(a_rec, table.cost("VerifyMarked"))
                cond = {"n_cands": res["n_cands"], "all_visible": res["all_visible"]}
                upd("VerifyMarked.resolves", cond, res["resolves"], 1.0)
                if res["resolves"]:
                    pending.append(("VerifyMarked.right", cond))
                resolution_landings.append({"routine": "VerifyMarked", "landing_after": self._landing(ob.leader()[0])})
                a_rec["result"] = {k: v for k, v in res.items() if k != "answers"}; a_rec["answers"] = res["answers"]; continue
            if action.routine == "ObserveView":
                search = bool(action.params.get("search"))                              # an absent target's search view (fixed after the runs: no resolution action)
                res = self._observe(belief, ob, action.params, taken=counters.views_taken)
                if search:
                    counters.searched = True; a_rec["search"] = True
                    if res.get("view") is None:                                          # every view of the plan already taken: nothing checked, nothing charged
                        a_rec["result"] = {**res, "skipped": "every view taken"}; continue
                if res.get("view"):
                    counters.views_taken.append(res["view"])
                charge(a_rec, table.cost("ObserveView") if res.get("available") else VIEW_CHECK_S)   # an unavailable view: the IK check only, no move, no resolution action
                if res.get("tier"):
                    upd("ObserveView.available", {"tier": res["tier"]}, res["available"], 1.0)
                if res.get("available"):
                    if not search:                                                       # a search books its cost and the availability only: one vote cannot confirm
                        counters.resolutions += 1; a_rec["resolution"] = True
                        upd("ObserveView.resolves", {"tier": res["tier"]}, res["resolves"], 1.0)
                        if res["resolves"]:
                            pending.append(("ObserveView.right", {"tier": res["tier"]}))
                    resolution_landings.append({"routine": f"ObserveView:{res['view']}", "landing_after": self._landing(ob.leader()[0])})
                a_rec["result"] = res; continue
            if action.routine == "AskUser":
                lead_before, status_before_ask, nc_before = ob.leader()[0], ob.status, ob.name_class
                res = self.skills.call("ask_user", ctx, ob, action.params.get("kind", "which"), belief=belief)
                a_rec["result"] = res
                if res.get("kind") == "which" and not res.get("skipped"):
                    m = ctx.exemplar_matches.get(target)                                        # commit 4 (R-2): the answer is the label-free witness that grades this state's exemplar match
                    if ob.human is not None and res.get("answer") not in ("none", "cannot tell"):
                        upd("GroundHome.right", {"status": status_before_ask, "name_class": nc_before}, lead_before is not None and ob.human == lead_before.id, 1.0)   # commit 2: the question entries learn (spec v1.2 2.3)
                        grade = None if m is None else bool(m.get("candidate") == ob.human)
                    else:
                        grade = False if (m is not None and res.get("answer") == "none" and m.get("candidate") in ob.refuted) else None
                    if grade is not None:
                        upd("ExemplarMatch.right", {}, grade, 1.0)
                        if ctx.learn_knowledge and m.get("prompt") in ctx.knowledge.exemplars:
                            a_rec["exemplar_match"] = ctx.knowledge.note_match(m["prompt"], m["exemplar"], grade)
                if res.get("skipped"):                                                   # nothing visible to mark: no question asked, no time, no question spent (R-42)
                    ask_blocked = True; continue                                         # and none offered again in this step (R-43)
                counters.questions += 1; charge(a_rec, cfg.ask_cost); self.asked_names.add(target)    # an answered question spends the name's task budget (commit 3 Task 2)
                if res["kind"] == "on_table" and res["answer"] != "yes":
                    infeasible = True; break
                on_table_yes = on_table_yes or res["kind"] == "on_table"                 # a yes: the target exists (R-41)
                if res["resolves"]:
                    resolution_landings.append({"routine": "AskUser", "landing_after": self._landing(ob.leader()[0])})
                continue
            # Act or ActRaised
            raised = action.routine == "ActRaised"
            a_rec["pre_checks"] = []                                                    # the wrist yes/no and the blocked neighbours' VerifyMarked runs (R-37)
            pre = None if cfg.oneshot else self.skills.call("yes_no_check", ctx, ob, "robot0_eye_in_hand")
            if pre is not None:
                evidence.append(pre); charge(a_rec, table.cost("YesNoCheck")); a_rec["pre_checks"].append({"routine": "YesNoCheck", "cost_s": table.cost("YesNoCheck")})
            status_before_act = ob.status
            cbin = belief.clearance_bin(target)                       # the Act key from the belief (spec 2, amended at pre-flight)
            attempt_id = call_id if counters.grasp_attempts == 0 else f"{call_id}-a{counters.grasp_attempts + 1}"   # a grasp retry is its own executor call (R-33)
            attempt = {"attempt_id": attempt_id, "leader_landing": self._landing(ob.leader()[0]),          # eval only: the scene this act meets (R-34, R-36)
                       "candidate_landings": {c.id: self._landing(c) for c in ob.candidates}}
            rec_call, info = self.skills.call("act", ctx, belief, target, DESTS[dest], attempt_id, rng, refit=not cfg.oneshot)
            redecide = False
            if rec_call is None and info.get("blocked"):
                blocked_log.append(info["blocked"])
                lead0 = ob.leader()[0]
                if cfg.recovery and not cfg.oneshot and handler is None:
                    # commit 2 Task 5 / commit 5 (A's review R-5): `blocked` has two remedies — the blocked neighbours' marked check then the leaders-only
                    # retry (v1.1's path, the skill `verify_then_retry`) and the nearest blocker relocated to P then re-perceived (`clear_nearest_blocker`)
                    # — ranked by the rule of spec §3 on their own entries at the failure signature (success, questions, time; decide.choose_remedy). The
                    # chosen remedy's entry learns from the act that follows it (label-free: the executor's outcome). The chain relocated unconditionally
                    # and lost (results document §10).
                    sigma = {"signal": "blocked", "conclusion": ("blocked1" if len(info["blocked"]) == 1 else "blocked2+"), "shape_bin": (lead0.shape_bin if lead0 else None)}
                    remedy, cands = choose_remedy(table, target, sigma, len(info["blocked"]))
                    a_rec["handler_choice"] = {"sigma": sigma, "chosen": remedy.routine, "candidates": [c.to_dict() for c in cands]}
                    if remedy.routine == "clear_nearest_blocker":
                        h_rec, h_info = self.skills.call("clear_nearest_blocker", ctx, belief, target, info["blocked"], attempt_id + "-h", rng)
                        a_rec["handler"] = {k: v for k, v in h_info.items() if k != "plan_state_info"}
                        if h_rec is not None:
                            self.call_records.append(h_rec); self.run_records.append(run_record_from_call(h_rec, skill="clear_nearest_blocker")); self._refresh_truth()
                            attempts.append({"attempt_id": attempt_id + "-h", "leader_landing": self._landing(ob.leader()[0]), "candidate_landings": {}, "handler": "clear_nearest_blocker", "moved": h_info.get("moved")})
                            charge(a_rec, float(h_rec.sim_seconds))
                            if cfg.learn and not table.read_only:
                                table.observe_cost("Handler", float(h_rec.sim_seconds))              # commit 5: the relocation's measured seconds, its time in the next choice
                            self._reperceive(belief, target)
                            handler = ("clear_nearest_blocker", sigma); counters.grasp_attempts += 1
                            a_rec["result"] = {"acted": False, "blocked": info["blocked"], "status_before_act": status_before_act, "retry": "blocker cleared and re-perceived", "handler": "clear_nearest_blocker", "moved": h_info.get("moved")}
                            evidence = []; continue
                    else:
                        handler = ("verify_then_retry", sigma)                                       # the retry below is this remedy's act; its entry is booked when the act runs
                checked = self.skills.call("verify_then_retry", ctx, belief, info["blocked"]) if cfg.verify_allowed else []    # the blocked neighbours' marked check (v1.1; commit 5: a named skill, the same calls)
                for n in checked:
                    charge(a_rec, table.cost("VerifyMarked")); a_rec["pre_checks"].append({"routine": "VerifyMarked", "target": n, "cost_s": table.cost("VerifyMarked")})
                redecide = not cfg.oneshot and status_before_act == "confirmed" and ob.status != "confirmed"   # the check moved the target's status: never act on a stale one (fixed after the runs)
                if not redecide:
                    attempt["attempt_id"] = attempt_id + "-r"
                    rec_call, info = self.skills.call("act", ctx, belief, target, DESTS[dest], attempt_id + "-r", rng, hypotheses_cap=0, refit=not cfg.oneshot)
            acted = rec_call is not None
            if acted and handler is not None:                                            # the handler's own entry learns from the act it prepared (label-free: the executor's outcome)
                upd(f"Handler.{handler[0]}.success", handler[1], bool(rec_call.success), 1.0); a_rec["after_handler"] = handler[0]; handler = None
            if acted:
                attempts.append(attempt); self.call_records.append(rec_call); self.run_records.append(run_record_from_call(rec_call)); self._refresh_truth()     # attempts[i] describes call_records[i]
                charge(a_rec, float(rec_call.sim_seconds))
                if cfg.learn and not table.read_only:
                    table.observe_cost("Act", float(rec_call.sim_seconds))                 # commit 2: the measured cost of the act (spec v1.2 2.2); None when B is off
                evidence.append(R.physical_evidence(rec_call))
                evidence.append(Evidence("agreement", {"status": status_before_act}))      # the status rule's state before acting is the identity witness (spec 3.8)
                verdict = verdict_from(evidence, "placed", rel=rel)
                if raised and verdict.outcome == "success" and verdict.identity_weight < action.params.get("min_verdict_weight", 0.9):
                    verdict = verdict_from(evidence + [], "placed", rel=rel); verdict.outcome = "ambiguous"; verdict.reason += "; raised threshold not met"
                # commit 4 (R-3, leave-one-out): the yes/no sources are graded by the verdict of the evidence without them, so a 'no' before a placement
                # with the agreement witness is a (no | right) pair although the step's own verdict is ambiguous; the only label-free identity label in
                # this family is positive (placed with an identity witness), so P(no | right) is learned while (yes | wrong) and the verdict weights
                # (Reliability.weight) keep their declared values. Commit 4 (R-2): closing on nothing is a body failure and labels no identity entry.
                yesno = [e for e in evidence if e.kind.startswith("vlm_yesno") and e.payload.get("answer") in ("yes", "no")]
                v_lab = verdict_from([e for e in evidence if e not in yesno], "placed", rel=rel) if yesno else verdict
                label = True if (v_lab.outcome == "success" and v_lab.identity_weight >= WEIGHTS["agreement"]) else None
                if label:
                    for e in yesno:
                        upd("YesNoCheck.no_given_right", {"camera": ("wrist" if e.kind.endswith("wrist") else "agent")}, e.payload["answer"] == "no", 1.0)
                if verdict.outcome != "ambiguous":
                    lead = ob.leader()[0]
                    # the planner's conclusion the act ran under (spec v1.2 2.2 key; the clearance bin is logged, not a key); commit 4 (R-1): the act's own
                    # rollout found no feasible grasp under the leaders -> `infeasible`, the key the plan choice scores, learned from the acts that run anyway
                    conclusion = "infeasible" if info.get("grasp_ok_leaders") is False else ("ok" if not info.get("blocked") else ("blocked1" if len(info["blocked"]) == 1 else "blocked2+"))
                    upd("Act.success", {"conclusion": conclusion, "shape_bin": (lead.shape_bin if lead else None)}, verdict.outcome == "success", verdict.weight)
                    if verdict.outcome == "success":                                            # identity claims are confirmed only as far as an identity witness goes
                        for routine, cond in pending:
                            upd(routine, cond, True, verdict.identity_weight)
                    pending = []                                                                 # a failed grasp says nothing about identity (commit 4, R-2)
                    if label is not None:
                        if ob.human is None and lead is not None and lead_home is not None and lead.id == lead_home.id:          # the home leader was acted on: GroundHome.right learns from the verdict
                            upd("GroundHome.right", {"status": status_home, "name_class": ob.name_class}, label, 1.0)
                        m = ctx.exemplar_matches.get(target)                                                                    # commit 2 Task 6: the exemplar's match judged by the verdict, unless an answer graded it (commit 4)
                        if m is not None and ob.human is None and lead is not None and m.get("candidate") == lead.id:
                            upd("ExemplarMatch.right", {}, label, 1.0)
                            if ctx.learn_knowledge and m.get("prompt") in ctx.knowledge.exemplars:
                                a_rec["exemplar_match"] = ctx.knowledge.note_match(m["prompt"], m["exemplar"], label)
                    if verdict.outcome == "success" and lead is not None and lead.extent and ctx.learn_knowledge:
                        ctx.knowledge.record_extent(lead.shape_bin, lead.extent)
                geo = getattr(ctx, "_last_geometry", None)
                learn = self.skills.call("learn_from_contact", ctx, rec_call, geo, target)
                if learn is not None:
                    a_rec["contact_learning"] = {k: v for k, v in learn.items() if k != "key"} | {"key": list(learn.get("key") or [])}
            a_rec["result"] = {"acted": acted, "blocked": info.get("blocked", []), "status_before_act": status_before_act, "grasp_candidate": info.get("grasp_candidate"),
                               "grasp_ok_leaders": info.get("grasp_ok_leaders"), "unperceived": (info.get("plan_state_info") or {}).get("unperceived", [])}
            if redecide:                                                                 # nothing executed: the next act runs its own pre-checks
                evidence = []; a_rec["result"]["retry"] = "re-decided after the neighbours' check"; continue
            if acted and verdict.outcome == "failure" and not cfg.oneshot and counters.grasp_attempts < cfg.budget.grasp_retries:   # spec Section 6: one retry
                phys = next((e.payload for e in reversed(evidence) if e.kind == "physical"), {}); lead = ob.leader()[0]   # the agreement item comes last (R-15)
                if phys.get("closed_on_nothing") and lead is not None:                   # grasp_attempts counts a retry that runs (fixed after the runs)
                    counters.grasp_attempts += 1
                    ob.refuted.append(lead.id); ob.update_status(); belief.apply_duplicate_claims(ctx.knowledge.distinct_pairs()); evidence = []; a_rec["result"]["retry"] = "leader refuted"
                    if cfg.recovery:                                                     # commit 2 Task 5: no_hold -> reperceive_then_grasp (the refuted leader stays refuted)
                        self._reperceive(belief, target); counters.verified = not cfg.verify_allowed; a_rec["result"]["retry"] = "leader refuted, re-perceived"
                        handler = ("reperceive_then_grasp", {"signal": "no_hold", "conclusion": "ok", "shape_bin": lead.shape_bin})
                    if not ob.cands_for_marking():
                        self._views = None                                               # nothing live left: the search is planned around the fallback centre (ruling E9)
                    continue
                if rec_call.failure_stage in ("lift", "transport_exec"):
                    counters.grasp_attempts += 1
                    self._reperceive(belief, target); counters.verified = not cfg.verify_allowed; evidence = []; a_rec["result"]["retry"] = "re-perceived"   # new image set: VerifyMarked may run once more (where the arm allows it)
                    if cfg.recovery:
                        handler = ("reperceive_then_grasp", {"signal": rec_call.failure_stage, "conclusion": "ok", "shape_bin": (lead.shape_bin if lead else None)})
                    continue
            break

        acted = bool(self.call_records)                                            # the attempts that ran, not the last act tried: a re-decided blocked act ran nothing (parked v1 ruling, fixed before the v1.1 re-run)
        if acted and rec_call is None:
            rec_call = self.call_records[-1]                                       # the step is labelled by its last executed attempt (call_success, failure_stage, call)
        outcome = ("infeasible" if infeasible else "abstained" if abstained else (verdict.outcome if verdict is not None else "failure"))
        agent_rec = {**self.base, "plan": plan, "call_index": call_index, "call_id": call_id, "target": target, "dest": dest, "arm": cfg.arm,
                     "status_home": status_home,
                     "n_cands_home": len(ob.candidates), "actions": actions, "proactive": self.proactive_log, "acted": acted, "raised": raised, "abstained": abstained,
                     "verdict": (None if verdict is None else verdict.to_dict()), "outcome_agent": outcome, "time_s": float(time_s), "questions": counters.questions, "ask_blocked_by_task_budget": task_budget_blocked,
                     "updates": updates, "blocked": blocked_log, "geometry": info.get("geometry"), "clearance_bin": cbin,
                     "status_final": ob.status, "grasp_attempts": counters.grasp_attempts,
                     "shape_prior": {"expected": ctx.shape_prior.get(ob.prompt), "leader": (ob.leader()[0].shape_bin if ob.leader()[0] else None)}}
        guard_record(agent_rec, "agent step record")
        self.wa.write(agent_rec)
        if outcome != "success" and self.store is not None:
            self.store.append_case({"call_id": call_id, "target": target, "arm": cfg.arm, "outcome": outcome, "belief": ob.to_dict(), "actions": actions, "verdict": (None if verdict is None else verdict.to_dict())})
        if self.store is not None:
            self.store.append_episode({**self.base, "plan": plan, "call_index": call_index, "call_id": call_id, "target": target, "dest": dest, "arm": cfg.arm,
                                       "roles": {"target": target, "dest": dest, "neighbours": [n for n in belief.objects if n != target]},
                                       "belief_home": belief_home, "belief_final": belief.to_dict(), "decisions": decisions,
                                       "actions": [{"routine": a["routine"], "params": a.get("params"), "cost_s": a["cost_s"], "resolution": a["resolution"]} for a in actions],
                                       "runs": [r.to_dict() for r in self.run_records],
                                       "planner": {"blocked": blocked_log, "grasp_ok_leaders": info.get("grasp_ok_leaders"), "grasp_candidate": info.get("grasp_candidate"),
                                                   "unperceived": (info.get("plan_state_info") or {}).get("unperceived", []),
                                                   "planning_poses": (info.get("plan_state_info") or {}).get("poses"), "corrections": (info.get("plan_state_info") or {}).get("corrections"),
                                                   "collisions": info.get("collisions"),
                                                   "transport_ok": next((p.ok for rr in self.run_records[-1:] for p in rr.phases if p.name == "transport_exec"), None)},   # commit 2 Task 4
                                       "success_step": (len(actions) - 1 if (acted and outcome == "success") else None),      # the index of the act that succeeded; None otherwise
                                       "bindings": {n: {"name_class": o.name_class, "excluded": list(o.excluded)} for n, o in belief.objects.items()},
                                       "recoveries": [a["result"]["retry"] for a in actions if isinstance(a.get("result"), dict) and a["result"].get("retry")],
                                       "handlers": [a["handler"] for a in actions if a.get("handler")], "recovery": cfg.recovery,
                                       "remedies": [a["handler_choice"] for a in actions if a.get("handler_choice")],                       # commit 5: the remedy choices of the step (σ, candidates, chosen)
                                       "exemplar_match": ctx.exemplar_matches.get(target),
                                       "updates": updates, "verdict": (None if verdict is None else verdict.to_dict()), "outcome_agent": outcome, "time_s": float(time_s),
                                       "questions": counters.questions, "memory": {"learn": cfg.learn, "off": sorted(cfg.memory_off), "freeze": cfg.memory_freeze}})
        eval_rec = {**self.base, **self.eval_base, "plan": plan, "call_index": call_index, "call_id": call_id, "target": target, "arm": cfg.arm,
                    "home_leader_landing": home_landing, "target_right_before_act": (all(x["leader_landing"] == target for x in attempts) if attempts else None),
                    "acted_on_wrong": any(x["leader_landing"] != target for x in attempts), "attempts": attempts,      # every executed attempt counts (R-36)
                    "candidate_landings": (attempts[-1]["candidate_landings"] if attempts else {c.id: self._landing(c) for c in ob.candidates}),
                    "resolution_landings": resolution_landings, "free_true_views": self._eval_views, "oracle_log": list(ctx.oracle.log),
                    "call_success": (None if rec_call is None else bool(rec_call.success)), "native_success": (None if rec_call is None else rec_call.native_success),
                    "failure_stage": (None if rec_call is None else rec_call.failure_stage), "outcome_agent": outcome,
                    "call": (None if rec_call is None else {"failure_stage": rec_call.failure_stage, "sim_seconds": rec_call.sim_seconds, "version": rec_call.version})}
        self.we.write(eval_rec)
        ctx.oracle.log.clear()
        return agent_rec
