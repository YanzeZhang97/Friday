"""Run one arm of the agent v1 evaluation (spec Section 9) over the pilot's layouts.
Usage: pilot/run.sh python scripts/run_agent.py --scene scene2 --layouts-from ../outputs/pilot/transfer_scene2 --out ../outputs/pilot/agent_scene2_B2 --arm B2
One process at a time (one Molmo client). Refuses a non-empty --out. Truth goes to the *.eval.jsonl files (with the executor's CallRecords in
calls.eval.jsonl and the layout's band and clearance) and to the oracle only."""
from __future__ import annotations
import argparse, copy, hashlib, json, os, shutil, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot import bootstrap
bootstrap.setup(os.environ.get("PILOT_GPU", "1"))
from PIL import Image  # noqa: E402
from cap_pilot.scene import Scene  # noqa: E402
from cap_pilot.scenecfg import SCENES  # noqa: E402
from cap_pilot.layouts import load, load_specs  # noqa: E402
from cap_pilot.harness import Writer, perturb_layout, PLANS  # noqa: E402
from cap_pilot.perception import PoseEstimator, Sam3Client, PerceptionUnavailable  # noqa: E402
from cap_pilot.grounding import MolmoClient, MOLMO_URL, HybridGrounder  # noqa: E402
from cap_pilot.grounding_measure import Memo  # noqa: E402
from cap_pilot.replay import RecordingTransport, ReplayTransport  # noqa: E402
from cap_pilot.kinematics import Kin  # noqa: E402
from cap_pilot.collision import KinematicWorld  # noqa: E402
from cap_pilot.planner import Planner  # noqa: E402
from cap_pilot.primitive import Primitive, PrimitiveParams, G_BASKET, P_REGION, stable_seed  # noqa: E402
from cap_pilot.amodal import AmodalCorrector  # noqa: E402
from cap_pilot.agent import routines as R  # noqa: E402
from cap_pilot.agent import verify as V  # noqa: E402
from cap_pilot.agent.belief import SceneBelief  # noqa: E402
from cap_pilot.agent.capability import load_priors  # noqa: E402
from cap_pilot.agent.loop import AgentStep, ARMS, step_config, apply_memory_switches  # noqa: E402
from cap_pilot.agent.oracle_user import OracleTaskGiver  # noqa: E402
from cap_pilot.agent.persist import Store, module_version, guard_record  # noqa: E402
from cap_pilot.agent.priors import LanguagePriors  # noqa: E402
from cap_pilot.agent.stamps import current_stamps, entry_stamps, read_rule_report, apply_read_rule, stampable_entries, camera_set_tag, scene_cameras  # noqa: E402
from cap_pilot.observe_measure import HOME_CAMS  # noqa: E402
from cap_pilot.agent.registry import DEFAULT as REGISTRY  # noqa: E402
from cap_pilot.agent.plan_choice import choose_plan  # noqa: E402
from cap_pilot.agent import exemplar as EX  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
# The pinned modules in three groups (spec §5.1 item 6): CORE is the decision loop and its memory structures; EXECUTOR the simulator-side skills;
# PERCEPTION the perception tools. The store's `version` is the hash of all of them (the whole-store lock of commit 1); the three group hashes are the
# body / tool stamps of store/stamps.json (Task 6). Order matters for the hash: append new files at the end of their group.
PINNED_CORE = ("agent/belief.py", "agent/capability.py", "agent/decide.py", "agent/verify.py", "agent/persist.py", "agent/knowledge.py", "agent/loop.py",
               "agent/registry.py", "agent/records.py", "agent/priors_v1.json", "agent/stamps.py", "agent/plan_choice.py", "agent/exemplar.py")     # commit 2: appended at the end
PINNED_EXECUTOR = ("scene.py", "kinematics.py", "collision.py", "planner.py", "harness.py", "primitive.py", "release.py", "scenecfg.py", "layouts.py", "geometry2d.py",
                   "agent/routines.py", "agent/oracle_user.py")
PINNED_PERCEPTION = ("observe.py", "observe_measure.py", "grounding.py", "grounding_measure.py", "perception.py", "amodal.py", "replay.py", "agent/marked.py", "agent/priors.py")
PINNED_ADAPTER = PINNED_EXECUTOR + PINNED_PERCEPTION
PINNED = PINNED_CORE + PINNED_ADAPTER
FAMILY = "living-room pick-and-place"
PRIVILEGES = ("P1", "P2", "P3", "P4")            # spec §0: true heights for planning, stage-check success, instant correct task giver, known shapes


def _hash(path):
    return hashlib.sha1(open(path, "rb").read()).hexdigest()[:12]


SUCCESS_RULE = ("every call's last executed attempt succeeded and no executed attempt of the plan had a side-effect violation "
                "(another object moved more than side_effect_tol, toppled or off the table), as harness.py")


def plan_truth(call_recs: list, attempts: list, n_calls: int, tol: float) -> dict:
    """The plan's truth success by the pilot's rule (harness.py: every call ok and no side-effect violation) over the executor's CallRecords (R-61):
    `call_recs` holds each executed call's last attempt, `attempts` every executed attempt of the plan."""
    raw = bool(call_recs) and len(call_recs) == n_calls and all(r.success for r in call_recs)
    viol = any(any(v > tol for v in r.side_effects.values()) or bool(r.toppled) or bool(r.off_table) for r in attempts)
    return {"success": bool(raw and not viol), "raw_success": bool(raw), "side_effect_violation": bool(viol), "success_rule": SUCCESS_RULE}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", default="scene2", choices=sorted(SCENES)); ap.add_argument("--layouts-from", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--arm", required=True, choices=ARMS); ap.add_argument("--perturbations", type=int, default=3); ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--order-seed", type=int, default=0); ap.add_argument("--ask-cost", type=float, default=30.0); ap.add_argument("--store-init", default=None)
    ap.add_argument("--plans", default="direct,prep_o1,prep_o2"); ap.add_argument("--contact-close", type=int, default=60)
    ap.add_argument("--sam3-url", default="http://127.0.0.1:8114"); ap.add_argument("--molmo-url", default=MOLMO_URL)
    ap.add_argument("--yesno-weight", type=float, default=V.WEIGHTS["vlm_yesno_wrist"])
    ap.add_argument("--perception-cache", default=None, help="record-replay cache directory for the perception servers (cap_pilot.replay)")
    ap.add_argument("--cache-mode", default="off", choices=("off", "record", "replay"))
    ap.add_argument("--tool-tag", default=None, help="models and servers behind the cache keys, e.g. 'sam3=<ckpt>;molmo=allenai/Molmo2-8B'; required with record / replay")
    ap.add_argument("--memory-off", default="", help="memory kinds switched off, comma-separated subset of B,T,E (spec §5.1 item 5)")
    ap.add_argument("--memory-freeze", action="store_true", help="no memory of any kind is updated")
    ap.add_argument("--plan-choice", default="agent", choices=("agent", "forced"), help="agent: one plan branch per state, chosen by the D15 rule from the memory (commit 2 Task 7); forced: the three branches as v1.1 (the continuity run)")
    ap.add_argument("--recovery", default="on", choices=("on", "off"), help="the recovery handlers (commit 2 Task 5); off = the v1.1 retry paths (arm A0, the continuity run)")
    ap.add_argument("--policy", default="d15", choices=("d15", "ev-v11", "always-ask", "ask-if-contested"), help="the decision rule: d15 (commit 2, spec v1.2 §3) or the v1.1 expected-value score (ablation); B2-fixed keeps its order")
    a = ap.parse_args()
    out = os.path.abspath(a.out)
    if os.path.exists(out) and (not os.path.isdir(out) or os.listdir(out)):
        raise SystemExit(f"{out} exists and is not an empty directory; choose a fresh --out")
    V.WEIGHTS["vlm_yesno_wrist"] = a.yesno_weight
    scene, writers = None, []
    try:
        transport = None
        if a.cache_mode != "off":
            if not a.perception_cache or not a.tool_tag:
                raise SystemExit("--cache-mode record/replay needs --perception-cache and --tool-tag")
            transport = (RecordingTransport if a.cache_mode == "record" else ReplayTransport)(os.path.abspath(a.perception_cache), a.tool_tag)
        sam3, molmo = Sam3Client(a.sam3_url, transport=transport), MolmoClient(a.molmo_url, transport=transport)
        if not sam3.alive():
            raise PerceptionUnavailable(f"SAM3 not reachable at {a.sam3_url}; pilot/serve_sam3.sh start")
        if not molmo.alive():
            raise PerceptionUnavailable(f"Molmo not reachable at {a.molmo_url}; pilot/serve_molmo.sh start")
        os.makedirs(os.path.join(out, "images"))                                           # after the server checks: a run stopped by a down server leaves nothing (R-59)
        cfg = SCENES[a.scene]; load_specs(cfg)
        scene = Scene(config=cfg); kin = Kin(scene.base_pos); world = KinematicWorld(scene, kin); planner = Planner(kin, world)
        prim = Primitive(scene, kin, world, planner, PrimitiveParams(contact_close_steps=a.contact_close))
        canonical = {n: o.canonical_quat for n, o in scene.objects.items()}
        memo = Memo(sam3, molmo); est = PoseEstimator(scene, memo); hybrid = HybridGrounder(memo, memo, scale=2)
        version = module_version([os.path.join(HERE, "..", "cap_pilot", f) for f in PINNED])
        versions = {g: module_version([os.path.join(HERE, "..", "cap_pilot", f) for f in files]) for g, files in (("core", PINNED_CORE), ("executor", PINNED_EXECUTOR), ("perception", PINNED_PERCEPTION))}
        if a.store_init:
            shutil.copytree(a.store_init, os.path.join(out, "store"))
        store = Store(os.path.join(out, "store"), version, a.scene)
        priors = load_priors(os.path.join(HERE, "..", "cap_pilot", "agent", "priors_v1.json"))
        table = store.load_table(priors); knowledge = store.load_knowledge()
        table.priors["costs_s"]["AskUser"] = float(a.ask_cost)                             # one ask cost per run, also over a --store-init table: the policy's and the table's agree
        if table.read_only:                                                                 # spec 5: another module version's table predicts, learns nothing, is not saved over
            print(f"[warn] the store's table was written by module version {table.version} (this run: {version}): read-only, learning off", flush=True)
        corrector = store.load_corrector(lambda: AmodalCorrector("binned", "contact", seed=a.order_seed))
        lp = LanguagePriors(a.molmo_url, os.path.join(HERE, "..", "..", "outputs", "pilot", "agent_language_priors.json"), offline=(a.cache_mode == "replay"))   # a replay run never asks a live server (B-0016 rule 2)
        vocab_list = sorted(set(cfg.prompts.values())); pairs = lp.pairs(vocab_list); vocab = ", ".join(vocab_list)
        camera_set = camera_set_tag(scene_cameras(scene, HOME_CAMS))                           # commit 3 Task 1: the home cameras' set enters the tool stamp
        current = current_stamps(versions["executor"], versions["perception"], a.tool_tag, a.scene, FAMILY, PRIVILEGES,
                                 lp_hash=(_hash(lp.cache_path) if os.path.exists(lp.cache_path) else None), camera_set=camera_set)
        sidecar0 = store.load_stamps(); stamps_report = read_rule_report(sidecar0, current)   # what the read rule finds in this store
        stamps_applied = apply_read_rule(table, sidecar0, current) if (sidecar0 is not None and not table.read_only) else None   # commit 2: applied (ignored entries dropped, weak priors truncated)
        scfg = step_config(a.arm, a.ask_cost, memory_off=[k for k in a.memory_off.split(",") if k], memory_freeze=a.memory_freeze, policy=a.policy, recovery=(a.recovery == "on"))
        if table.read_only:
            scfg.learn = False
        memory_meta = {"off": sorted(scfg.memory_off), "freeze": bool(scfg.memory_freeze), "learn": bool(scfg.learn and not scfg.memory_freeze)}
        lays = load(os.path.join(a.layouts_from, "layouts.json"))
        jobs = [(l, k) for l in lays for k in range(a.perturbations)]
        jobs = [jobs[i] for i in np.random.default_rng(a.order_seed).permutation(len(jobs))][: (a.limit or None)]
        plans = [p for p in PLANS if p[0] in a.plans.split(",")]
        json.dump([{"state_index": i, "layout_id": l.layout_id, "k": k} for i, (l, k) in enumerate(jobs)], open(os.path.join(out, "order.json"), "w"))
        meta = {"scene": a.scene, "arm": a.arm, "layouts_from": os.path.abspath(a.layouts_from), "n_states": len(jobs), "perturbations": a.perturbations, "order_seed": a.order_seed,
                   "ask_cost": a.ask_cost, "plans": [p[0] for p in plans], "contact_close": a.contact_close, "yesno_weight": a.yesno_weight, "store_init": a.store_init, "store_status": store.status,
                   "corrector_reset": store.meta["corrector_reset"], "table_read_only": bool(table.read_only), "pairs": sorted(list(p) for p in pairs), "vocab": vocab_list, "prompts": cfg.prompts, "sam3": a.sam3_url,
                   "molmo": a.molmo_url, "molmo_model": molmo.model, "perception_cache": {"mode": a.cache_mode, "dir": (None if transport is None else os.path.abspath(a.perception_cache)), "tag": a.tool_tag},
                   "core_version": versions["core"], "executor_version": versions["executor"], "perception_version": versions["perception"], "camera_set": camera_set,
                   "pinned_core": list(PINNED_CORE), "pinned_executor": list(PINNED_EXECUTOR), "pinned_perception": list(PINNED_PERCEPTION), "family": FAMILY, "privileges": list(PRIVILEGES), "memory": memory_meta, "policy": scfg.policy, "recovery": scfg.recovery, "plan_choice": a.plan_choice, "exemplar_extractor": EX.EXTRACTOR, "decision_rule": ("D15 lexicographic (eps 0.02, eps_q 0.05, n_min 5)" if scfg.policy == "d15" else scfg.policy), "stamps": current, "stamps_read_rule_applied": stamps_applied, "stamps_read_rule": stamps_report, "version": version, "started": time.strftime("%Y-%m-%d %H:%M:%S"),
                   "code": {**{f: _hash(os.path.join(HERE, "..", "cap_pilot", f)) for f in PINNED}, "scripts/run_agent.py": _hash(os.path.abspath(__file__))}}
        guard_record(meta, "meta.json"); json.dump(meta, open(os.path.join(out, "meta.json"), "w"), indent=1)       # agent-visible: passes the truth-name guard (R-60)
        wa, we = Writer(os.path.join(out, "steps.jsonl")), Writer(os.path.join(out, "steps.eval.jsonl")); writers += [wa, we]
        wp, wpe = Writer(os.path.join(out, "plans.jsonl")), Writer(os.path.join(out, "plans.eval.jsonl")); writers += [wp, wpe]
        wc = Writer(os.path.join(out, "calls.eval.jsonl")); writers.append(wc)

        branch = {"plan": None}                                                                 # the branch whose images are saved; None while a state is prepared (R-51)

        def save_image(name, rgb):
            name = name if branch["plan"] is None else f"{branch['plan']}_{name}"            # every branch's first call shares the state's tag (R-51)
            p = os.path.join(out, "images", name + ".png"); Image.fromarray(np.asarray(rgb, np.uint8)).save(p); return os.path.relpath(p, out)

        t0 = time.time(); n_invalid = 0
        for i, (l, k) in enumerate(jobs):
            t_state = time.time()
            base = {"layout_id": l.layout_id, "parent_id": l.parent_id, "k": k, "scene": a.scene, "state_index": i, "target_name": l.target}
            eval_base = {"band": l.band, "clearance": float(l.clearance)}                        # the layout's labels: evaluation only (spec 2)
            poses, robot_q, rng = perturb_layout(l, k, scene.home_q, cfg)
            chk = scene.set_layout(poses, robot_q=robot_q)
            if not chk.ok:
                prow = {**base, "invalid": True}; guard_record(prow, "plans.jsonl row"); wp.write(prow)
                wpe.write({**base, **eval_base, "invalid": True, "message": chk.message}); n_invalid += 1; continue   # the message reads the true state (R-50)
            snap = scene.snapshot(); memo.clear()
            truth = {}                                                                          # read by the oracle and the eval landings; refreshed in place

            def refresh_truth():
                truth.clear(); truth.update({n: p[0] for n, p in scene.world_state().poses.items() if n in cfg.movable})
            refresh_truth()
            working = list(cfg.ordered((l.target, *l.neighbors)))
            frames0, frames_hi0, tag0 = est.capture_views(seg=False), est.capture_views(seg=False, scale=2), f"{l.layout_id}-{k}"
            ctx = R.Context(scene=scene, est=est, hybrid=hybrid, molmo=molmo, kin=kin, world=world, prim=prim, cfg=cfg, canonical=canonical, table=table, knowledge=knowledge,
                            oracle=OracleTaskGiver(lambda: truth), geometry=R.CorrectedOBB(corrector, scene.table_top), corrector=corrector, pairs=pairs, vocab=vocab,
                            frames=frames0, frames_hi=frames_hi0, tag=tag0, keep=[], clouds={}, save_image=save_image,
                            shape_prior={pr: lp.shape_bin(pr, vocab_list) for pr in vocab_list})
            apply_memory_switches(scfg, table, corrector, ctx)                                  # identity by default; the same table / corrector every state
            step = AgentStep(ctx, scfg, wa, we, truth, base, store=store, eval_base=eval_base)
            belief0 = SceneBelief(a.scene, tag0)
            branch["plan"] = None
            prep = step.prepare_state(belief0, working, l.target)
            clouds0 = dict(ctx.clouds)
            plan_row_extra = {"plan_choice": a.plan_choice}
            plans_to_run = plans
            if a.plan_choice == "agent" and not scfg.oneshot:
                # commit 2 Task 7 (spec v1.2 §3): the agent chooses one plan branch from the memory; the planner's conclusions on the belief are the keys
                st0, _ = R.plan_state(ctx, belief0); conc = {}
                plan_calls = []
                for plan, prep_idx in plans:
                    calls_p = [(l.neighbors[j], "P") for j in prep_idx] + [(l.target, "G")]; plan_calls.append((plan, calls_p))
                    st_p = st0
                    for ci, (obj, dn) in enumerate(calls_p):
                        try:
                            rr = prim.rollout(st_p, obj, (G_BASKET if dn == "G" else P_REGION), stable_seed(tag0, plan, ci, "choice"))
                            conc[(plan, ci)] = "ok" if rr.grasp_ok else "infeasible"
                            if dn == "P" and rr.grasp_ok:
                                st_p = prim.nominal_state(st_p, obj, P_REGION)
                        except Exception as e:                                                   # a belief the planner cannot pose (no leader): the declared prior applies
                            conc[(plan, ci)] = "infeasible"; plan_row_extra.setdefault("choice_fallbacks", []).append(f"{plan}/{ci}: {type(e).__name__}")   # a belief the planner cannot pose: the declared prior applies (the key must pass the truth-name guard: no "error")
                chosen_plan, cands = choose_plan(plan_calls, belief0.objects, table, a.ask_cost, ask_allowed=scfg.ask_allowed, conclusions=conc)
                plans_to_run = [p for p in plans if p[0] == chosen_plan]
                plan_row_extra.update({"plan_candidates": [c.to_dict() for c in cands], "chosen_plan": chosen_plan})
                guard_record(plan_row_extra, "plan choice")
            for plan, prep_idx in plans_to_run:
                branch["plan"] = plan
                scene.restore(snap); memo.clear(); refresh_truth()                              # every branch starts from the state's home captures
                ctx.frames, ctx.frames_hi, ctx.tag, ctx.clouds = frames0, frames_hi0, tag0, dict(clouds0)
                belief = copy.deepcopy(belief0)
                calls = [(l.neighbors[j], "P") for j in prep_idx] + [(l.target, "G")]
                outcomes, call_recs, attempts, times, questions = [], [], [], 0.0, 0
                for ci, (obj, dn) in enumerate(calls):
                    call_id = f"{l.layout_id}-{k}-{plan}-{ci}"
                    if ci > 0:                                                    # re-perceive after a move, as the pilot did per call
                        ctx.frames, ctx.frames_hi = est.capture_views(seg=False), est.capture_views(seg=False, scale=2); ctx.tag = call_id; memo.clear()
                        prev = call_recs[-1] if len(call_recs) == ci else None
                        if prev is not None and (prev.failure_stage == "return" or any(st.get("name") == "return" and not st.get("ok") for st in (prev.stages or []))):
                            ctx.nonhome_images.add(f"{ctx.tag}:robot0_eye_in_hand")         # its return failed: the arm is not at home, the wrist image is no home image (R-52, as R-38)
                        ctx.clouds = {}
                        belief = SceneBelief(a.scene, ctx.tag); step.prepare_state(belief, working, obj)
                    prim.last_record = None
                    rec = step.run(belief, obj, dn, call_id, plan, ci, rng)
                    refresh_truth()
                    outcomes.append(rec["outcome_agent"]); times += rec["time_s"]; questions += rec["questions"]
                    for ai, cr in enumerate(step.call_records):                  # every executed attempt of the step (a grasp retry is a second one)
                        wc.write({**cr.d(), **base, **eval_base, "plan": plan, "call_index": ci, "attempt": ai})
                    attempts.extend(step.call_records)                            # every executed attempt counts for the side-effect rule (R-61)
                    if step.call_records:
                        call_recs.append(step.call_records[-1])                   # the last attempt decides the call
                    if rec["outcome_agent"] != "success":
                        break
                prow = {**base, "plan": plan, "outcomes_agent": outcomes, "success_agent": all(o == "success" for o in outcomes) and len(outcomes) == len(calls), "time_s": times, "questions": questions, "n_calls": len(outcomes), **plan_row_extra}
                guard_record(prow, "plans.jsonl row"); wp.write(prow)                                                   # agent-visible: passes the truth-name guard (R-60)
                wpe.write({**base, **eval_base, "plan": plan, **plan_truth(call_recs, attempts, len(calls), prim.p.side_effect_tol),
                           "native_success": (call_recs[-1].native_success if call_recs else None), "n_calls_attempted": len(outcomes), "outcomes_agent": outcomes})
            if not table.read_only:
                store.save_table(table); store.save_stamps(entry_stamps(stampable_entries(table), REGISTRY, current, previous=sidecar0), current)
            store.save_knowledge(knowledge); store.save_corrector(corrector)
            print(f"[{time.time()-t0:7.1f}s total, {time.time()-t_state:5.1f}s this state; {i+1}/{len(jobs)}] {l.layout_id} k={k} arm={a.arm} "
                  f"proactive={len(prep.get('proactive', []))} calls={memo.n_calls}", flush=True)
        print("done", out, "invalid states", n_invalid)
        if transport is not None:
            print("perception cache", a.cache_mode, transport.counts)
    finally:
        for w in writers:
            w.close()
        if scene is not None:
            scene.close()


if __name__ == "__main__":
    main()
