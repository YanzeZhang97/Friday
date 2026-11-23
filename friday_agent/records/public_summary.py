"""Summaries of episodes built from their PUBLIC records only (operator's script, 2026-11-13).

Reads <run-root>/public/<name>/record.jsonl and nothing else: no host_only file is opened.

Since 2026-11-16 (framework 0.14.0) a summary can also say which functions sent the control steps of each executed
skill: `--source NAME=FILE` names the source that ran in episode NAME (what an actor handed over, assembled with its
package; public material), and `--shared NAME=skill,skill` the skills whose entries its declaration took from the
package. The rows are the record's own (`call_origin`); the reading is `friday_agent.skill_package.execution_record`.
"""
import json, pathlib, sys

HOST_ONLY_KEYS = {"reward", "success", "terminated", "done", "info", "sim_state", "object_states", "evaluation", "task_success"}


def scan(value, path, found):
    if isinstance(value, dict):
        for k, v in value.items():
            if k in HOST_ONLY_KEYS and path[-1:] != ["outputs_summary"]:
                found.append("/".join(path + [k]))
            scan(v, path + [k], found)
    elif isinstance(value, list):
        for i, v in enumerate(value):
            scan(v, path + [str(i)], found)


def planner_summary(rows):
    """What the planner of a skill model did (framework 0.8.0), from the `skill_search` rows of the public record; None without one."""
    trace = [(r.get("step_index"), r["planner"]) for r in rows if r.get("event") == "skill_search"]
    if not trace:
        return None
    told = {"start": None, "observations": [], "searches": [], "steps": [], "revisions": [], "goal_observed": None, "end": None, "conclusion": None}
    bindings = {}
    for step, p in trace:
        kind = p.get("kind")
        if kind == "start":
            told["start"] = {key: p.get(key) for key in ("ordering", "bounds", "skills")}
        elif kind == "observation":
            told["observations"].append({"step_index": step, "index": p.get("index"), "focus": p.get("focus"), "facts_known": sorted(p.get("facts") or {}),
                                         "unknown": p.get("unknown"), "error": p.get("error")})
        elif kind == "conclusion":
            # The model's own account at the end of an episode (framework 0.12.0): what it says, as it was recorded.
            told["conclusion"] = {"step_index": step, **{key: p.get(key) for key in ("task", "requirements", "revision_request", "evidence", "problems", "error")}}
        elif kind == "search":
            passes = []
            for one in p.get("passes") or []:
                considered = one.get("considered") or []
                passes.append({
                    "limit": one.get("limit"), "expansions": one.get("expansions"), "stopped_by": one.get("stopped_by"),
                    "considered": len(considered) + (one.get("considered_omitted") or 0),
                    "candidates": [
                        {"depth": c.get("depth"), "after": len(c.get("after") or []), "skill": c.get("skill"), "key": c.get("key"),
                         "excluded_by": c.get("excluded_by"), "estimate": c.get("estimate"), "goal": (c.get("goal") or {}).get("status"),
                         "predicted": c.get("predicted"),
                         "conditions": [{"name": x["name"], "kind": x["kind"], "basis": x["basis"], "status": x["status"], "weight": x["weight"],
                                         "evidence": x["evidence"], "reads": x["reads"]} for x in c.get("conditions") or []]}
                        for c in considered if "generator_error" not in c],
                    "generator_errors": [{"skill": c.get("skill"), "error": c.get("generator_error")} for c in considered if "generator_error" in c],
                    "complete": [{"skills": [x["skill"] for x in q["steps"]], "estimate": q["estimate"], "cost_steps": q["cost_steps"]} for q in one.get("complete") or []],
                    "unknown_names_to_observe": one.get("unknown_names_to_observe"),
                })
            chosen = p.get("chosen")
            told["searches"].append({"step_index": step, "index": p.get("index"), "why": p.get("why"), "solver_calls": p.get("solver_calls"),
                                     "perception_calls": p.get("perception_calls"), "passes": passes,
                                     "chosen": None if chosen is None else {"skills": [x["skill"] for x in chosen["steps"]], "estimate": chosen["estimate"],
                                                                            "cost_steps": chosen["cost_steps"], "bindings": [x["binding"] for x in chosen["steps"]]}})
        elif kind == "step_start":
            bindings[p.get("index")] = p.get("binding")
        elif kind == "step":
            told["steps"].append({"step_index": step, "index": p.get("index"), "skill": p.get("skill"), "binding": bindings.get(p.get("index")),
                                  "execution": p.get("execution"), "effects": p.get("effects"), "completion": p.get("completion"),
                                  "deviations": p.get("deviations"), "invalidated": p.get("invalidated"), "judgement": p.get("judgement"),
                                  "episode_over": p.get("episode_over")})
        elif kind == "revision":
            told["revisions"].append({"step_index": step, **{key: p.get(key) for key in ("index", "after_judgement", "remainder_of_last_plan", "new_plan")}})
        elif kind == "goal_observed":
            told["goal_observed"] = {"step_index": step, "evidence": p.get("evidence"), "finish": p.get("finish"), "finish_error": p.get("finish_error")}
        elif kind == "end":
            told["end"] = {"step_index": step, **{key: p.get(key) for key in ("goal_observed", "why", "plans", "counters")}}
    return told


def execution(rows, source_file, shared):
    """Which functions sent the control steps of each executed skill, from the record's `call_origin` rows and the source that ran."""
    from friday_agent import skill_package

    told = skill_package.execution_record(rows, pathlib.Path(source_file).read_text(encoding="utf-8"), tuple(shared))
    keep = ("index", "skill", "shared_entry", "execute_function", "execute_part", "status", "judgement", "motion_calls", "control_steps",
            "motion_calls_by_package_functions_only", "control_steps_by_package_functions_only", "motion_calls_without_an_origin", "functions", "gripper")
    return {
        "calls_with_an_origin": told["calls_with_an_origin"],
        "parts_of_the_source": told["parts"],
        "shared_skills_of_the_declaration": list(shared),
        "executed": [{key: step[key] for key in keep} for step in told["executed"]],
        "outside_an_executed_skill": {key: told["outside_an_executed_skill"][key] for key in ("motion_calls", "control_steps", "execute_function", "execute_part")},
    }


def summarise(public_dir, source_file=None, shared=()):
    rows = [json.loads(l) for l in (public_dir / "record.jsonl").read_text().splitlines()]
    kinds = {}
    for r in rows:
        key = r["record"] + (":" + r["event"] if r.get("event") else "")
        kinds[key] = kinds.get(key, 0) + 1
    reset = next(r for r in rows if r["record"] == "reset")
    manifest = next(r for r in rows if r.get("event") == "run_manifest")["manifest"]
    end = next((r for r in rows if r.get("event") == "episode_end"), {})
    prog = next((r for r in rows if r.get("event") == "program_end"), {})
    steps = [r for r in rows if r["record"] == "step"]
    found = []
    for row in rows:
        body = row
        if row.get("event") in ("program_end", "run_manifest"):
            # The program's own words (its result, what it printed, its calls) and the manifest are not
            # the host's: a program may call a key of its own "done", as the one of 2026-11-13 16:06 did.
            body = {key: value for key, value in row.items() if key not in ("result", "stdout", "calls", "manifest")}
        elif row.get("event") == "skill_search":
            # A row of the planner's trace (framework 0.8.0): the model's own names for its facts and parameters.
            body = {key: value for key, value in row.items() if key != "planner"}
        scan(body, [str(row.get("seq"))], found)
    ctx = reset["observation"]["task_context"]
    # What the monitors of the episode judged and asked for (public rows; added 2026-11-13 for monitored episodes).
    judged = {}
    for r in rows:
        if r["record"] != "monitor":
            continue
        told = judged.setdefault(r["monitor"], {"checks": 0, "goal_status": {}, "progress_status": {}, "requests": {},
                                                "not_valid": {}, "deviation_events": {}, "first_supported_step": None})
        told["checks"] += 1
        for key, field in (("goal_status", "goal_status"), ("progress_status", "progress_status"), ("requests", "request")):
            told[key][r[field]] = told[key].get(r[field], 0) + 1
        for reason in (r.get("validity") or {}).get("reasons", []):
            told["not_valid"][reason] = told["not_valid"].get(reason, 0) + 1
        for event in r.get("deviation_events") or []:
            name = event.get("event") if isinstance(event, dict) else str(event)
            entry = told["deviation_events"].setdefault(str(name), {"checks": 0, "first_step": r["step_index"], "last_step": r["step_index"]})
            entry["checks"] += 1
            entry["last_step"] = r["step_index"]
        if r["goal_status"] == "supported" and told["first_supported_step"] is None:
            told["first_supported_step"] = r["step_index"]
    # Since 2026-11-16 (round 10) also the step at which the monitor judged and the grounds it gave with the request
    # (`deviation_events`, as the public record has them): what a cancellation was asked for is public.
    asked = [{k: r.get(k) for k in ("step_index", "judged_at_step", "monitor", "request", "outcome", "hold_steps_sent", "recovery", "granted", "deviation_events")}
             for r in rows if r.get("event") == "monitor_request"]
    features = {}
    for r in rows:
        if r.get("event") == "feature":
            entry = features.setdefault(f"{r.get('monitor')}.{r.get('feature')}", {"requests": 0, "valid": 0, "sources": {}})
            entry["requests"] += 1
            entry["valid"] += int(bool(r.get("valid")))
            entry["sources"][str(r.get("source"))] = entry["sources"].get(str(r.get("source")), 0) + 1
    # Since 2026-11-17 (round 11): what a reading of "validity at the point of action" needs from the public rows.
    # Every close of the gripper with where the hand was and what the gripper read when the close ended; every
    # perception call of the program with the control step it was made at and the functions it came from, apart
    # from the monitors' feature requests; every judgement of a monitor that carried an event, with its step.
    origin = {r["call_index"]: r for r in rows if r.get("event") == "call_origin"}

    def by(call):
        return ">".join(name for name, _ in (origin.get(call) or {}).get("by", []))

    def data(value):
        return value["$array"]["data"] if isinstance(value, dict) and "$array" in value else value

    closing = {}
    for r in steps:
        if r.get("action") == "close_gripper":
            closing.setdefault(r["call_index"], []).append(r)
    closes = []
    for call, its in sorted(closing.items()):
        hand = data(its[0]["observation"]["robot_state"]["end_effector_poses"]["primary"]["position"])
        closes.append({"call_index": call, "by": by(call), "first_step": its[0]["step_index"], "steps": len(its), "hand_xyz": [round(float(v), 4) for v in hand],
                       "gripper_reading_at_end": round(float(its[-1]["observation"]["robot_state"]["gripper_positions"]["primary"]), 3)})
    looks = []
    for c in prog.get("calls", []):
        if c.get("tool") in ("segment_text", "segment_points", "localize_object", "generate_grasps"):
            stack = by(c["index"])
            first = stack.split(">")[0]
            looks.append({"call_index": c["index"], "tool": c["tool"], "step_index": (origin.get(c["index"]) or {}).get("step_index"), "by": stack,
                          "inside_an_executed_skill": first.endswith("_execute") or first in ("finish", "wb_finish"), "wall_ms": round((c.get("duration_s") or 0) * 1000, 1)})
    events = [{"step_index": r["step_index"], "monitor": r.get("monitor"), "request": r.get("request"), "deviation_events": r.get("deviation_events")}
              for r in rows if r["record"] == "monitor" and r.get("deviation_events")]
    # Round 17 (framework 0.23.0): what the public rows say of validated motion, as the compact evidence restates them
    # (every request to the checking planner with its verdict, every check of a proposed path, every trajectory and
    # action that was sent). From the public record alone; left out when the record holds no such row.
    from friday_agent import evidence

    motion = evidence._motion(evidence._read(public_dir))
    return {
        **({"execution": execution(rows, source_file, shared)} if source_file is not None else {}),
        **({"motion": motion} if motion is not None else {}),
        "planner": planner_summary(rows),
        "monitor_judgements": judged,
        "monitor_requests": asked,
        "monitor_features": features,
        "monitor_judgements_with_events": events[:40],
        "monitor_judgements_with_events_in_all": len(events),
        "gripper_closes": closes,
        "program_perception_calls": looks,
        "perception_by_path": {
            "monitor_feature_requests": sum(entry["requests"] for entry in features.values()),
            "program_inside_an_executed_skill": sum(1 for entry in looks if entry["inside_an_executed_skill"]),
            "program_observing_searching_checking": sum(1 for entry in looks if not entry["inside_an_executed_skill"]),
        },
        "source": "public record only",
        "framework": manifest["framework"],
        "upstream": manifest["upstream"],
        "bundle_hash": manifest["bundle_hash"],
        "program_hash": manifest["program_hash"],
        "tool_list_hash": manifest["tool_list_hash"],
        "monitors": manifest["monitors"],
        "mode": reset.get("mode"),
        "limits": reset.get("limits"),
        "task": {"suite": ctx.get("suite"), "task_id": ctx.get("task_id"), "language": ctx.get("language"),
                 "init_mode": (ctx.get("metadata") or {}).get("init_mode"), "task_ref": (ctx.get("metadata") or {}).get("task_ref")},
        "cameras": sorted(reset["observation"]["cameras"]),
        "rows": len(rows), "rows_by_kind": kinds,
        "public_steps": len(steps),
        "steps_by_action": {a: sum(1 for s in steps if s.get("action") == a) for a in sorted({s.get("action") for s in steps}, key=str)},
        "episode_end": {k: end.get(k) for k in ("termination_reason", "declaration", "sent_steps", "charged_steps", "recoveries_used", "time_s")},
        "program_end": {"ending": prog.get("ending"), "ok": prog.get("ok"), "error": prog.get("error"), "result": prog.get("result")},
        "tool_calls": [
            {"index": c["index"], "tool": c["tool"], "ok": c["ok"], "duration_s": round(c["duration_s"], 3),
             "error_type": c.get("error_type"), "failure_code": c.get("failure_code"),
             "status": (c.get("outputs_summary") or {}).get("status"),
             "steps_executed": (c.get("outputs_summary") or {}).get("steps_executed"),
             "final_errors": (c.get("outputs_summary") or {}).get("final_errors")}
            for c in prog.get("calls", [])],
        "provider_calls": [
            {"seq": r["seq"], "provider": r["provider"], "method": r["method"], "ok": r["ok"], "raised": r.get("raised"),
             "wall_ms": round(r["wall_ms"], 1) if isinstance(r.get("wall_ms"), (int, float)) else None}
            for r in rows if r.get("event") == "provider_call"],
        "host_only_keys_found_in_public_rows": found,
    }


arguments = sys.argv[1:]
sources, shared_of = {}, {}
while "--source" in arguments or "--shared" in arguments:
    flag = "--source" if "--source" in arguments else "--shared"
    at = arguments.index(flag)
    name, _, value = arguments[at + 1].partition("=")
    (sources if flag == "--source" else shared_of)[name] = value if flag == "--source" else [item for item in value.split(",") if item]
    del arguments[at : at + 2]
root = pathlib.Path(arguments[0]).expanduser()
out = {"run_root": "~/friday-runs/w0-libero (outside the repository)", "episodes": {}}
for name in arguments[1:]:
    out["episodes"][name] = summarise(root / "public" / name, sources.get(name), shared_of.get(name, ()))
print(json.dumps(out, indent=1, sort_keys=True))
