"""Bench plan Task 5: run the v1.2 capability agent on LIBERO-Pro's libero_object suites (spec docs/superpowers/specs/2026-10-11-libero-pro-benchmark-design.md).
Usage: pilot/run.sh python scripts/run_bench_libero.py --suites libero_object,libero_object_swap,libero_object_task --protocol L --seeds 1-50 \
           --arm full-noask --out ../outputs/pilot/bench_libero_full_noask [--store-init <store dir>] [--dev]
One process at a time (one Molmo client). Refuses a non-empty --out. The initial state's layout labels, LIBERO's BDDL success and the side-effect
measurement go to the *.eval.jsonl files only; every agent-visible row passes the bench truth guard. `--dev` jitters the initial state (+-3 mm, +-2 deg)
and tags every row `dev`; such runs are never reported (spec §4, seed lock)."""
from __future__ import annotations
import argparse, copy, hashlib, json, os, shutil, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot import bootstrap
bootstrap.setup(os.environ.get("PILOT_GPU", "1"))
from PIL import Image  # noqa: E402
from cap_pilot.layouts import load_specs  # noqa: E402
from cap_pilot.harness import Writer, PLANS  # noqa: E402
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
from cap_pilot.agent.loop import AgentStep, step_config, apply_memory_switches  # noqa: E402
from cap_pilot.agent.oracle_user import OracleTaskGiver  # noqa: E402
from cap_pilot.agent.persist import Store, module_version  # noqa: E402
from cap_pilot.agent.priors import LanguagePriors  # noqa: E402
from cap_pilot.agent.stamps import current_stamps, entry_stamps, read_rule_report, apply_read_rule, stampable_entries, camera_set_tag, scene_cameras  # noqa: E402
from cap_pilot.observe_measure import HOME_CAMS  # noqa: E402
from cap_pilot.agent.registry import DEFAULT as REGISTRY  # noqa: E402
from cap_pilot.agent.plan_choice import choose_plan  # noqa: E402
from cap_pilot.bench import libero_pro as LP  # noqa: E402
from scripts.run_agent import plan_truth, PINNED, PINNED_CORE, PINNED_EXECUTOR, PINNED_PERCEPTION, FAMILY, PRIVILEGES  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ENV_ID = "libero_object"                                    # one home for the three variants (same room, same objects): knowledge_<ENV_ID>.json
SUITES_DEFAULT = ("libero_object", "libero_object_swap", "libero_object_task")
# the benchmark arms (spec §4): the step configuration's arm, whether asking is allowed, and whether the memory learns
BENCH_ARMS = {"full-noask": ("B2", False), "full-ask": ("B2", True), "frozen-noask": ("B2-frozen", False), "frozen-ask": ("B2-frozen", True),
              "oneshot-text": ("B0", False)}                 # not a benchmark arm: one-shot SAM3 text grounding, no doubt loop, no Molmo (tooling tests, dev only)
DEV_JITTER = (0.003, 2.0)                                   # metres, degrees: the pilot's per-repetition jitter (harness.perturb_layout), graspables only


def _sha1(path: str) -> str:
    return hashlib.sha1(open(path, "rb").read()).hexdigest()[:12]


def parse_seeds(spec: str) -> list:
    """'1-50' | '1-20,25,30-32' -> sorted distinct seeds (1-based, as the pre-declaration numbers them)."""
    out = set()
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            lo, hi = part.split("-"); out.update(range(int(lo), int(hi) + 1))
        else:
            out.add(int(part))
    if not out or min(out) < 1:
        raise ValueError(f"bad seed spec {spec!r}")
    return sorted(out)


def build_jobs(cat: LP.Catalogue, suites, protocol: str, seeds, order: str = "tvs", order_seed: int = 0) -> list:
    """One job per (task, variant, seed). Protocol L: initial state seed-1; protocol F: initial state 0 for every seed (ASPIRE's released reset).
    Order 'tvs': task names, then the suites in the given order, then seeds (the learning order of spec §4); 'random': a seeded permutation."""
    if protocol not in ("L", "F"):
        raise ValueError(protocol)
    names = sorted({t.task_name for s in suites for t in cat.by(suite=s)})
    jobs = []
    for name in names:
        for suite in suites:
            for t in cat.by(suite=suite):
                if t.task_name != name:
                    continue
                for seed in seeds:
                    jobs.append({"suite": suite, "task_name": name, "variant": t.variant, "target": t.target, "seed": int(seed),
                                 "init_index": (int(seed) - 1) if protocol == "L" else 0, "protocol": protocol})
    if order == "random":
        perm = np.random.default_rng(order_seed).permutation(len(jobs)); jobs = [jobs[i] for i in perm]
    elif order != "tvs":
        raise ValueError(order)
    return jobs


def dev_jitter(layout, seed: int, home_q):
    """The pilot's per-repetition jitter on the graspable objects only (the basket and the room stay where LIBERO put them)."""
    rng = np.random.default_rng(stable_seed(layout.layout_id, seed, "dev"))
    poses = {n: (x + rng.uniform(-DEV_JITTER[0], DEV_JITTER[0]), y + rng.uniform(-DEV_JITTER[0], DEV_JITTER[0]), yaw + np.radians(rng.uniform(-DEV_JITTER[1], DEV_JITTER[1])))
             for n, (x, y, yaw) in layout.poses.items()}
    return poses, np.asarray(home_q, float) + rng.uniform(-0.005, 0.005, 7), rng


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--suites", default=",".join(SUITES_DEFAULT)); ap.add_argument("--tasks", default="", help="comma-separated task-name substrings; empty = all")
    ap.add_argument("--protocol", default="L", choices=("L", "F")); ap.add_argument("--seeds", default="1-50"); ap.add_argument("--order", default="tvs", choices=("tvs", "random"))
    ap.add_argument("--order-seed", type=int, default=0); ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--arm", required=True, choices=sorted(BENCH_ARMS)); ap.add_argument("--out", required=True); ap.add_argument("--dev", action="store_true")
    ap.add_argument("--ask-cost", type=float, default=30.0); ap.add_argument("--store-init", default=None)
    ap.add_argument("--plans", default="direct,prep_o1,prep_o2"); ap.add_argument("--contact-close", type=int, default=60)
    ap.add_argument("--sam3-url", default="http://127.0.0.1:8114"); ap.add_argument("--molmo-url", default=MOLMO_URL)
    ap.add_argument("--yesno-weight", type=float, default=V.WEIGHTS["vlm_yesno_wrist"])
    ap.add_argument("--perception-cache", default=None); ap.add_argument("--cache-mode", default="off", choices=("off", "record", "replay")); ap.add_argument("--tool-tag", default=None)
    ap.add_argument("--memory-off", default=""); ap.add_argument("--memory-freeze", action="store_true")
    ap.add_argument("--plan-choice", default="agent", choices=("agent", "forced")); ap.add_argument("--recovery", default="on", choices=("on", "off"))
    ap.add_argument("--policy", default="d15", choices=("d15", "ev-v11", "always-ask", "ask-if-contested"))
    ap.add_argument("--video", default=None, help="record the episodes for scripts/compose_pipeline_video.py into this directory (dev / showcase runs only)")
    a = ap.parse_args()
    if a.arm == "oneshot-text" and not a.dev:
        raise SystemExit("oneshot-text is a tooling arm: --dev only")
    if a.video and not (a.plan_choice == "agent" and a.arm != "oneshot-text") and len([p for p in a.plans.split(",") if p]) != 1:
        raise SystemExit("--video records one plan per state: use the agent's plan choice or a single --plans entry")
    out = os.path.abspath(a.out)
    if os.path.exists(out) and (not os.path.isdir(out) or os.listdir(out)):
        raise SystemExit(f"{out} exists and is not an empty directory; choose a fresh --out")
    if a.dev and "dev" not in os.path.basename(out):
        raise SystemExit("--dev runs must have 'dev' in the output directory name (they are never reported)")
    V.WEIGHTS["vlm_yesno_wrist"] = a.yesno_weight
    base_arm, ask_allowed = BENCH_ARMS[a.arm]
    suites = [s for s in a.suites.split(",") if s]
    cat = LP.Catalogue.load(suites)
    seeds = parse_seeds(a.seeds)
    jobs = build_jobs(cat, suites, a.protocol, seeds, a.order, a.order_seed)
    if a.tasks:
        subs = [t for t in a.tasks.split(",") if t]; jobs = [j for j in jobs if any(s in j["task_name"] for s in subs)]
    jobs = jobs[: (a.limit or None)]
    if not a.dev and any(j["init_index"] > 49 for j in jobs):
        raise SystemExit("initial states beyond 49 do not exist")
    by_key = {(t.suite, t.task_name): t for t in cat.tasks}
    writers, scene = [], None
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
        os.makedirs(os.path.join(out, "images"))
        memo = Memo(sam3, molmo)
        version = module_version([os.path.join(HERE, "..", "cap_pilot", f) for f in PINNED])
        versions = {g: module_version([os.path.join(HERE, "..", "cap_pilot", f) for f in files]) for g, files in (("core", PINNED_CORE), ("executor", PINNED_EXECUTOR), ("perception", PINNED_PERCEPTION))}
        if a.store_init:
            shutil.copytree(a.store_init, os.path.join(out, "store"))
        store = Store(os.path.join(out, "store"), version, ENV_ID)
        priors = load_priors(os.path.join(HERE, "..", "cap_pilot", "agent", "priors_v1.json"))
        table = store.load_table(priors); knowledge = store.load_knowledge()
        table.priors["costs_s"]["AskUser"] = float(a.ask_cost)
        if table.read_only:
            print(f"[warn] the store's table was written by module version {table.version} (this run: {version}): read-only, learning off", flush=True)
        corrector = store.load_corrector(lambda: AmodalCorrector("binned", "contact", seed=a.order_seed))
        lp = LanguagePriors(a.molmo_url, os.path.join(HERE, "..", "..", "outputs", "pilot", "agent_language_priors.json"), offline=(a.cache_mode == "replay"))
        all_prompts = sorted({p for t in cat.tasks for p in LP.scene_config_for(t).prompts.values()})
        probe_scene = LP.BenchScene.build(LP.scene_config_for(cat.tasks[0]))                     # the room's home cameras (one room for the three suites)
        camera_set = camera_set_tag(scene_cameras(probe_scene, HOME_CAMS)); probe_scene.close()
        current = current_stamps(versions["executor"], versions["perception"], a.tool_tag, ENV_ID, FAMILY, PRIVILEGES,
                                 lp_hash=(_sha1(lp.cache_path) if os.path.exists(lp.cache_path) else None), camera_set=camera_set)
        sidecar0 = store.load_stamps(); stamps_report = read_rule_report(sidecar0, current)
        stamps_applied = apply_read_rule(table, sidecar0, current) if (sidecar0 is not None and not table.read_only) else None
        scfg = step_config(base_arm, a.ask_cost, memory_off=[k for k in a.memory_off.split(",") if k], memory_freeze=a.memory_freeze, policy=a.policy, recovery=(a.recovery == "on"))
        scfg.ask_allowed = bool(ask_allowed)                                                # the no-ask arms act on their best belief (no abstention: the benchmark has no one to ask)
        if not ask_allowed:
            scfg.proactive = False                                                          # and they ask no proactive clarification either: no question of any kind (spec §4, the strictly comparable row)
        if table.read_only:
            scfg.learn = False
        plans = [p for p in PLANS if p[0] in a.plans.split(",")]
        json.dump(jobs, open(os.path.join(out, "order.json"), "w"))
        meta = {"bench": "libero_pro", "env_id": ENV_ID, "suites": suites, "protocol": a.protocol, "seeds": seeds, "order": a.order, "order_seed": a.order_seed, "n_states": len(jobs),
                "arm": a.arm, "base_arm": base_arm, "ask_allowed": bool(ask_allowed), "proactive": bool(scfg.proactive), "dev": bool(a.dev), "dev_jitter": list(DEV_JITTER) if a.dev else None,
                "catalogue_hash": cat.hash(), "init_files": {f"{t.suite}/{t.task_name}": _sha1(t.init_path) for t in cat.tasks if t.init_path},
                "specs_json": _sha1(LP.SPECS_JSON), "ask_cost": a.ask_cost, "plans": [p[0] for p in plans], "plan_choice": a.plan_choice, "contact_close": a.contact_close,
                "yesno_weight": a.yesno_weight, "store_init": a.store_init, "store_status": store.status, "corrector_reset": store.meta["corrector_reset"], "table_read_only": bool(table.read_only),
                "prompts_all": all_prompts, "sam3": a.sam3_url, "molmo": a.molmo_url, "molmo_model": molmo.model,
                "perception_cache": {"mode": a.cache_mode, "dir": (None if transport is None else os.path.abspath(a.perception_cache)), "tag": a.tool_tag},
                "core_version": versions["core"], "executor_version": versions["executor"], "perception_version": versions["perception"], "camera_set": camera_set,
                "pinned_core": list(PINNED_CORE), "pinned_executor": list(PINNED_EXECUTOR), "pinned_perception": list(PINNED_PERCEPTION), "family": FAMILY, "privileges": list(PRIVILEGES),
                "memory": {"off": sorted(scfg.memory_off), "freeze": bool(scfg.memory_freeze), "learn": bool(scfg.learn and not scfg.memory_freeze)}, "policy": scfg.policy, "recovery": bool(scfg.recovery),
                "stamps": {"current": current, "report": stamps_report, "applied": stamps_applied},
                "robot_start": "pilot home configuration after the initial state (spec Addendum A1.3)", "table_top": "measured per scene (BenchScene.build)",
                "code": {**{f: _sha1(os.path.join(HERE, "..", "cap_pilot", f)) for f in PINNED}, "scripts/run_agent.py": _sha1(os.path.join(HERE, "run_agent.py")),
                         "scripts/run_bench_libero.py": _sha1(os.path.abspath(__file__)), "bench/libero_pro.py": _sha1(os.path.join(HERE, "..", "cap_pilot", "bench", "libero_pro.py"))}}
        LP.guard_bench_record(meta, "meta.json"); json.dump(meta, open(os.path.join(out, "meta.json"), "w"), indent=1)
        wa, we = Writer(os.path.join(out, "steps.jsonl")), Writer(os.path.join(out, "steps.eval.jsonl")); writers += [wa, we]
        wp, wpe = Writer(os.path.join(out, "plans.jsonl")), Writer(os.path.join(out, "plans.eval.jsonl")); writers += [wp, wpe]
        wc = Writer(os.path.join(out, "calls.eval.jsonl")); writers.append(wc)
        branch = {"plan": None}

        def save_image(name, rgb):
            name = (name if branch["plan"] is None else f"{branch['plan']}_{name}").replace("/", "__")
            p = os.path.join(out, "images", name + ".png"); Image.fromarray(np.asarray(rgb, np.uint8)).save(p); return os.path.relpath(p, out)

        t0 = time.time(); n_invalid = 0; key = None; states_cache = {}
        for i, job in enumerate(jobs):
            t_state = time.time()
            task = by_key[(job["suite"], job["task_name"])]
            if key != (job["suite"], job["task_name"]):                                      # one Scene per (suite, task); the previous one is closed
                if scene is not None:
                    scene.close()
                cfg = LP.scene_config_for(task); load_specs(cfg)
                scene = LP.BenchScene.build(cfg); kin = Kin(scene.base_pos); world = KinematicWorld(scene, kin); planner = Planner(kin, world)
                if camera_set_tag(scene_cameras(scene, HOME_CAMS)) != camera_set:
                    raise SystemExit(f"{key}: camera set differs from the run's stamp; one run must stay in one room")
                prim = Primitive(scene, kin, world, planner, PrimitiveParams(contact_close_steps=a.contact_close))
                canonical = {n: o.canonical_quat for n, o in scene.objects.items()}
                est = PoseEstimator(scene, memo); hybrid = HybridGrounder(memo, memo, scale=2)
                vocab_list = sorted(set(cfg.prompts.values())); pairs = lp.pairs(vocab_list); vocab = ", ".join(vocab_list)
                key = (job["suite"], job["task_name"])
            if key not in states_cache:
                states_cache[key] = LP.load_init_states(task)
            chk = LP.apply_init_state(scene, states_cache[key][job["init_index"]])
            layout = LP.layout_from_state(scene, task, job["seed"], job["init_index"], cfg)
            base = {"layout_id": layout.layout_id, "parent_id": layout.parent_id, "k": job["seed"], "scene": ENV_ID, "state_index": i, "target_name": layout.target,
                    "suite": job["suite"], "task": job["task_name"], "variant": job["variant"], "seed": job["seed"], "init_index": job["init_index"], "protocol": a.protocol,
                    "instruction": task.instruction, "dev": bool(a.dev), "arm": a.arm}
            eval_base = {"band": layout.band, "clearance": float(layout.clearance), "state_check": chk.message}
            if a.dev:
                poses, robot_q, rng = dev_jitter(layout, job["seed"], scene.home_q)
                chk2 = scene.set_layout(poses, robot_q=robot_q)
                ok, msg = chk2.ok, f"{chk.message}; dev {chk2.message}"
            else:
                rng = np.random.default_rng(stable_seed(layout.layout_id, job["seed"], a.protocol)); ok, msg = chk.ok, chk.message
            if not ok:
                prow = {**base, "invalid": True}; LP.guard_bench_record(prow, "plans.jsonl row"); wp.write(prow)
                wpe.write({**base, **eval_base, "invalid": True, "message": msg}); n_invalid += 1; continue
            snap = scene.snapshot(); memo.clear()
            rec_video = None
            if a.video:
                from cap_pilot.bench.video import VideoRecorder
                rec_video = VideoRecorder(scene, os.path.join(os.path.abspath(a.video), layout.layout_id))
            truth = {}

            def refresh_truth():
                truth.clear(); truth.update({n: p[0] for n, p in scene.world_state().poses.items() if n in cfg.movable})
            refresh_truth()
            working = list(cfg.ordered((layout.target, *layout.neighbors)))
            frames0, frames_hi0, tag0 = est.capture_views(seg=False), est.capture_views(seg=False, scale=2), f"{layout.layout_id}-{a.protocol}"
            ctx = R.Context(scene=scene, est=est, hybrid=hybrid, molmo=molmo, kin=kin, world=world, prim=prim, cfg=cfg, canonical=canonical, table=table, knowledge=knowledge,
                            oracle=OracleTaskGiver(lambda: truth), geometry=R.CorrectedOBB(corrector, scene.table_top), corrector=corrector, pairs=pairs, vocab=vocab,
                            frames=frames0, frames_hi=frames_hi0, tag=tag0, keep=[], clouds={}, save_image=save_image,
                            shape_prior={pr: lp.shape_bin(pr, vocab_list) for pr in vocab_list})
            apply_memory_switches(scfg, table, corrector, ctx)
            step = AgentStep(ctx, scfg, wa, we, truth, base, store=store, eval_base=eval_base)
            belief0 = SceneBelief(ENV_ID, tag0)
            branch["plan"] = None
            prep = step.prepare_state(belief0, working, layout.target)
            clouds0 = dict(ctx.clouds)
            if rec_video is not None:
                rec_video.snapshot_perception("home", belief0, working)
                bl = {n: [float(v) for v in belief0.objects[n].leader()[0].center] for n in working if belief0.objects.get(n) and belief0.objects[n].leader()[0] is not None}
                rec_video.record_truth_map({n: p for n, p in truth.items()}, bl, basket_xy=[float(v) for v in scene.contain_region()[0][:2]], target=layout.target)
            plan_row_extra = {"plan_choice": a.plan_choice}
            plans_to_run = plans
            if a.plan_choice == "agent" and not scfg.oneshot:
                st0, _ = R.plan_state(ctx, belief0); conc = {}; plan_calls = []
                for plan, prep_idx in plans:
                    calls_p = [(layout.neighbors[j], "P") for j in prep_idx] + [(layout.target, "G")]; plan_calls.append((plan, calls_p))
                    st_p = copy.deepcopy(st0)
                    for ci, (obj, dn) in enumerate(calls_p):
                        try:
                            rr = prim.rollout(st_p, obj, (G_BASKET if dn == "G" else P_REGION), stable_seed(tag0, plan, ci, "choice"))
                            conc[(plan, ci)] = "ok" if rr.grasp_ok else "infeasible"                 # as run_agent.py: the plan state is not advanced between the calls of a plan
                        except Exception as e:
                            conc[(plan, ci)] = "infeasible"; plan_row_extra.setdefault("choice_fallbacks", []).append(f"{plan}/{ci}: {type(e).__name__}")   # a belief the planner cannot pose: the declared prior applies (the key must pass the truth-name guard: no "error")
                chosen_plan, cands = choose_plan(plan_calls, belief0.objects, table, a.ask_cost, ask_allowed=scfg.ask_allowed, conclusions=conc)
                plans_to_run = [p for p in plans if p[0] == chosen_plan]
                plan_row_extra.update({"plan_candidates": [c.to_dict() for c in cands], "chosen_plan": chosen_plan})
                LP.guard_bench_record(plan_row_extra, "plan choice")
                if rec_video is not None:
                    rec_video.record_plan_choice(plan_row_extra, conc)
            for plan, prep_idx in plans_to_run:
                branch["plan"] = plan
                scene.restore(snap); memo.clear(); refresh_truth()
                ctx.frames, ctx.frames_hi, ctx.tag, ctx.clouds = frames0, frames_hi0, tag0, dict(clouds0)
                belief = copy.deepcopy(belief0)
                calls = [(layout.neighbors[j], "P") for j in prep_idx] + [(layout.target, "G")]
                outcomes, call_recs, attempts, times, questions = [], [], [], 0.0, 0
                for ci, (obj, dn) in enumerate(calls):
                    call_id = f"{layout.layout_id}-{a.protocol}-{plan}-{ci}"
                    if ci > 0:
                        ctx.frames, ctx.frames_hi = est.capture_views(seg=False), est.capture_views(seg=False, scale=2); ctx.tag = call_id; memo.clear()
                        prev = call_recs[-1] if len(call_recs) == ci else None
                        if prev is not None and (prev.failure_stage == "return" or any(st.get("name") == "return" and not st.get("ok") for st in (prev.stages or []))):
                            ctx.nonhome_images.add(f"{ctx.tag}:robot0_eye_in_hand")
                        ctx.clouds = {}
                        belief = SceneBelief(ENV_ID, ctx.tag); step.prepare_state(belief, working, obj)
                    prim.last_record = None
                    if rec_video is not None:
                        scene.frame_hook = rec_video.frame_hook
                    rec = step.run(belief, obj, dn, call_id, plan, ci, rng)
                    scene.frame_hook = None
                    refresh_truth()
                    if rec_video is not None:
                        rec_video.record_step(rec, step.call_records)
                    outcomes.append(rec["outcome_agent"]); times += rec["time_s"]; questions += rec["questions"]
                    for ai, cr in enumerate(step.call_records):
                        wc.write({**cr.d(), **base, **eval_base, "plan": plan, "call_index": ci, "attempt": ai})
                    attempts.extend(step.call_records)
                    if step.call_records:
                        call_recs.append(step.call_records[-1])
                    if rec["outcome_agent"] != "success":
                        break
                bddl = bool(scene.native_success())                                               # LIBERO's own predicate at the end of the plan: evaluation only
                truth_row = plan_truth(call_recs, attempts, len(calls), prim.p.side_effect_tol)
                prow = {**base, "plan": plan, "outcomes_agent": outcomes, "success_agent": all(o == "success" for o in outcomes) and len(outcomes) == len(calls),
                        "time_s": times, "questions": questions, "n_calls": len(outcomes), **plan_row_extra}
                LP.guard_bench_record(prow, "plans.jsonl row"); wp.write(prow)
                erow = {**base, **eval_base, "plan": plan, **truth_row, "bddl_success": bddl, "cf_success": bool(bddl and not truth_row["side_effect_violation"]),
                        "native_success_last_call": (call_recs[-1].native_success if call_recs else None), "n_calls_attempted": len(outcomes), "outcomes_agent": outcomes,
                        "time_s": times, "questions": questions}
                wpe.write(erow)
                if rec_video is not None:
                    rec_video.record_outcome(erow); rec_video.snapshot_perception("after", belief, working); print("video data", rec_video.finalize(), flush=True)
            if not table.read_only:
                store.save_table(table); store.save_stamps(entry_stamps(stampable_entries(table), REGISTRY, current, previous=sidecar0), current)
            store.save_knowledge(knowledge); store.save_corrector(corrector)
            print(f"[{time.time()-t0:7.1f}s total, {time.time()-t_state:5.1f}s this state; {i+1}/{len(jobs)}] {layout.layout_id} {a.protocol} arm={a.arm} "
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
