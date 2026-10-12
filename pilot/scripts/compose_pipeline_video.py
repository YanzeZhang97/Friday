"""Compose the pipeline video of one recorded episode (cap_pilot.bench.video.VideoRecorder) : title, perception with the belief's candidates projected
into the home views, the decision trace, the plan choice with a top-down map, the execution frames with the stage timeline, the verdict and the memory
updates, and the next step. Usage: pilot/run.sh python scripts/compose_pipeline_video.py <recorder dir> <out.mp4> [--fps 10] [--hold 3.5]"""
from __future__ import annotations
import argparse, json, os, sys, textwrap
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot.bench.video import project_world  # noqa: E402

W, H, DPI = 1280, 720, 100
PHASES = ["task", "perceive", "decide", "plan", "execute", "verdict", "next"]


def load_png(path):
    from PIL import Image
    return np.asarray(Image.open(path).convert("RGB"))


class Canvas:
    def __init__(self, phase: str, title: str):
        self.fig = plt.figure(figsize=(W / DPI, H / DPI), dpi=DPI); self.fig.patch.set_facecolor("white")
        self.fig.text(0.02, 0.965, title, fontsize=15, fontweight="bold", va="center")
        # phase bar
        x = 0.02
        for ph in PHASES:
            on = ph == phase
            self.fig.text(x, 0.925, ph.capitalize(), fontsize=10, color=("white" if on else "#555555"), va="center",
                          bbox=dict(fc=("#2b7bd9" if on else "#eeeeee"), ec="none", pad=3.5))
            x += 0.085 + 0.011 * len(ph)

    def image(self, rect, rgb, label=None):
        ax = self.fig.add_axes(rect); ax.imshow(rgb); ax.set_xticks([]); ax.set_yticks([])
        for s in ax.spines.values():
            s.set_edgecolor("#999999")
        if label:
            ax.set_title(label, fontsize=10, loc="left", pad=3)
        return ax

    def text(self, rect, lines, fontsize=10.5, color="#222222", family=None, title=None):
        ax = self.fig.add_axes(rect); ax.axis("off")
        y = 1.0
        if title:
            ax.text(0, y, title, fontsize=12, fontweight="bold", va="top", transform=ax.transAxes); y -= 0.075
        for ln in lines:
            ax.text(0, y, ln, fontsize=fontsize, va="top", color=color, family=family, transform=ax.transAxes, linespacing=1.25)
            y -= 0.052 * (fontsize / 10.5) * (1 + ln.count("\n"))
        return ax

    def frame(self):
        self.fig.canvas.draw()
        buf = np.asarray(self.fig.canvas.buffer_rgba())[:, :, :3].copy()
        plt.close(self.fig)
        return buf


def wrap(s, n=70):
    return "\n".join(textwrap.wrap(str(s), n)) if s else ""


def draw_candidates(ax, img_geom, objects, size):
    K, R, t = np.array(img_geom["K"]), np.array(img_geom["R_cv"]), np.array(img_geom["t"])
    for ob in objects:
        col = ob["color"]
        for c in ob["candidates"]:
            if c.get("points"):
                uv, ok = project_world(c["points"], K, R, t)
                uv = uv[ok]; uv = uv[(uv[:, 0] >= 0) & (uv[:, 0] < size) & (uv[:, 1] >= 0) & (uv[:, 1] < size)]
                ax.scatter(uv[:, 0], uv[:, 1], s=2, color=col, alpha=0.35, linewidths=0)
            uv, ok = project_world([c["center"]], K, R, t)
            if ok[0] and 0 <= uv[0, 0] < size and 0 <= uv[0, 1] < size:
                ax.add_patch(Circle((uv[0, 0], uv[0, 1]), 14 if c["leader"] else 9, fill=False, lw=2.2 if c["leader"] else 1.4, ec=col, ls=("--" if c["excluded"] or c["refuted"] else "-")))
                ax.text(uv[0, 0] + 12, uv[0, 1] - 10, c["id"].split("#")[-1] if "#" in c["id"] else c["id"][-3:], fontsize=8, color=col, fontweight="bold")


def perception_cards(d, hold_frames, title):
    out = []
    for snap in d["perception"]:
        if snap["label"] != "home":
            continue
        cv = Canvas("perceive", title)
        cams = dict(snap["images"])
        layout = [("agentview", [0.02, 0.30, 0.46, 0.58], "agentview: SAM3 masks as dots, candidate centres as circles, the leader is the big circle"),
                  ("robot0_eye_in_hand", [0.02, 0.02, 0.22, 0.27], "wrist camera")]
        for cam, rect, label in layout:
            g = cams.get(cam)
            if g is None:
                continue
            img = load_png(os.path.join(d["_dir"], g["file"]))
            ax = cv.image(rect, img, label)
            draw_candidates(ax, g, snap["objects"], d["size"])
        lines = []
        for ob in snap["objects"]:
            nv = len(ob["votes"]); lead = [c for c in ob["candidates"] if c["leader"]]
            lines.append(f"{ob['prompt']}: {len(ob['candidates'])} candidate(s), {nv} vote(s) → status {ob['status'].upper()}" + (f"; leader {lead[0]['id']}" if lead else ""))
        lines.append("")
        lines.append("Status rule: confirmed = two independent images vote for one candidate and no rival;")
        lines.append("contested = images disagree; unverified = one vote; absent = nothing found.")
        lines.append("")
        lines.append("What this feeds: the belief's leaders become the planner's state; the status")
        lines.append("decides whether the agent acts, checks, looks again or asks.")
        cv.text([0.51, 0.08, 0.47, 0.80], [wrap(l, 62) for l in lines], fontsize=10.2, title="What the agent perceives (two home cameras)")
        out += [cv.frame()] * hold_frames
    return out


def decide_cards(d, hold_frames, title):
    out = []
    for i, st in enumerate(d["steps"]):
        rec = st["rec"]
        cv = Canvas("decide", title)
        nc = rec.get("name_class")
        lines = [f"call {i + 1}: target {rec.get('target')}, status at home {str(rec.get('status_home')).upper()}" + (f", name class {nc}" if nc else ""), ""]
        lines.append("Rule D15 ranks the options by predicted success, then fewer questions, then less time.")
        lines.append("")
        for a in rec.get("actions", []):
            p0, pr = a.get("p_now"), a.get("p_r")
            sc = a.get("score")
            s = f"• {a['routine']}"
            if a.get("params"):
                s += f" {json.dumps(a['params'])}"
            if sc is not None:
                s += f"   predicted success {sc:.2f}" + (f" (identity {p0:.2f} → {pr:.2f})" if isinstance(p0, float) and isinstance(pr, float) else "")
            if a.get("cost_s") is not None:
                s += f", cost {a['cost_s']:.1f} s"
            lines.append(wrap(s, 90))
            if a.get("reason"):
                lines.append(f"      because: {wrap(a['reason'], 84)}")
            res = a.get("result")
            if isinstance(res, dict):
                keys = [k for k in ("resolves", "available", "answer", "retry", "skipped") if k in res]
                if keys:
                    lines.append("      result: " + ", ".join(f"{k} = {res[k]}" for k in keys))
        lines.append("")
        lines.append(f"questions asked {rec.get('questions', 0)}; the step's charged time {rec.get('time_s', 0):.1f} s")
        cv.text([0.03, 0.06, 0.94, 0.82], lines, fontsize=10.2, title="How the agent decided")
        out += [cv.frame()] * hold_frames
    return out


def plan_cards(d, hold_frames, title):
    out = []
    cv = Canvas("plan", title)
    tm = d.get("truth_map") or {}
    ax = cv.fig.add_axes([0.03, 0.08, 0.42, 0.80]); ax.set_aspect("equal"); ax.set_title("top-down map: belief leaders (solid) vs true poses (dashed, evaluation only)", fontsize=9.5, loc="left")
    truth, belief = tm.get("truth", {}), tm.get("belief") or {}
    xs, ys = [], []
    for n, p in truth.items():
        col = "#c0392b" if n == tm.get("target") else ("#777777" if n != "basket_1" else "#3aa655")
        ax.add_patch(Circle((p[0], p[1]), 0.03 if n != "basket_1" else 0.08, fill=False, ls="--", ec=col, lw=1.3)); xs.append(p[0]); ys.append(p[1])
        ax.text(p[0] + 0.035, p[1] + 0.02, n.replace("_1", ""), fontsize=7.5, color=col)
    for n, p in belief.items():
        col = "#c0392b" if n == tm.get("target") else "#2b7bd9"
        ax.add_patch(Circle((p[0], p[1]), 0.03, fill=False, ec=col, lw=2.0))
    if tm.get("basket_xy"):
        ax.add_patch(Rectangle((tm["basket_xy"][0] - 0.08, tm["basket_xy"][1] - 0.08), 0.16, 0.16, fill=False, ec="#3aa655", lw=1.5)); ax.text(tm["basket_xy"][0] - 0.07, tm["basket_xy"][1] + 0.09, "basket (destination)", fontsize=7.5, color="#3aa655")
    if xs:
        ax.set_xlim(min(xs) - 0.2, max(xs) + 0.25); ax.set_ylim(min(ys) - 0.2, max(ys) + 0.25)
    ax.set_xlabel("x (m)"); ax.set_ylabel("y (m)"); ax.tick_params(labelsize=8)
    pc = (d.get("plan_choice") or {}).get("row") or {}
    lines = ["The planner computes, for each candidate plan, whether the grasp and the transport are", "feasible and collision-free in the belief world; the memory predicts the residual success.", ""]
    for c in pc.get("plan_candidates", []):
        mark = "→ CHOSEN" if c.get("chosen") else ""
        lines.append(f"• plan {c['plan']}: predicted success {c.get('p', 0):.2f}, expected questions {c.get('q', 0):.1f}, time {c.get('t', 0):.1f} s  {mark}")
        for call in c.get("calls", []):
            lines.append(f"      {call['name']}: status {call['status']}, planner says {call['conclusion']}, identity {call.get('p_identity', 0):.2f} × act {call.get('p_act', 0):.2f}")
    if pc.get("choice_fallbacks"):
        lines.append(f"fallbacks: {pc['choice_fallbacks']}")
    if not pc:
        lines.append("(one-shot arm: no plan choice, the direct plan is executed)")
    lines.append("")
    lines.append("Next: execute the chosen plan's first call; the planner's conclusion ('ok') is the key")
    lines.append("under which the body entry Act.success is read and later updated.")
    cv.text([0.48, 0.08, 0.50, 0.80], lines, fontsize=9.8, title="How planning was informed by the perception")
    out += [cv.frame()] * hold_frames
    return out


def execute_frames(d, title):
    out = []
    ex = d.get("execution", [])
    if not ex:
        return out
    # stage timeline from the last call record of the first step, proportional to wall time
    stages = []
    for st in d["steps"]:
        for cr in st.get("calls", []):
            stages = cr.get("stages") or stages
    walls = np.array([max(float(s.get("wall", 0.0)), 1e-3) for s in stages]) if stages else np.array([1.0])
    cum = np.cumsum(walls) / walls.sum()
    n = len(ex)
    for i, fr in enumerate(ex):
        img = load_png(os.path.join(d["_dir"], fr["file"]))
        cv = Canvas("execute", title)
        cv.image([0.02, 0.06, 0.58, 0.83], img, f"agentview during execution  (control step {fr['control_step']}, hand height {fr['hand_z']:.2f} m, finger opening {fr['finger_opening']:.3f} m)")
        frac = (i + 1) / n
        k = int(np.searchsorted(cum, frac, side="left")) if stages else 0
        lines = []
        for j, s in enumerate(stages):
            mark = "✓" if j < k else ("▶" if j == k else "·")
            ok = "" if s.get("ok", True) else "  (failed)"
            lines.append(f"{mark} {s['name']}{ok}")
        lines += ["", wrap("Stages are the executor's own phase log: grasp plan, approach, close, lift, transport, release, return. Each phase's success and cost update the body entries keyed by the planner's conclusion and the object's shape bin.", 44)]
        cv.text([0.63, 0.08, 0.35, 0.80], lines, fontsize=10.2, title="Executing the plan")
        out.append(cv.frame())
    return out


def verdict_cards(d, hold_frames, title):
    out = []
    o = d.get("outcome") or {}
    for i, st in enumerate(d["steps"]):
        rec = st["rec"]; v = rec.get("verdict") or {}
        cv = Canvas("verdict", title)
        lines = [f"agent's verdict: {str(v.get('outcome', rec.get('outcome_agent'))).upper()}   (from the evidence below, no labels)", ""]
        for e in v.get("evidence", []):
            pl = e.get("payload", {})
            if e.get("kind") == "physical":
                lines.append(f"• physical outcome: placed {pl.get('placed')}, held after lift {pl.get('held_after_lift')}, closed on nothing {pl.get('closed_on_nothing')}")
            elif e.get("kind") == "agreement":
                lines.append(f"• witness agreement: {wrap(json.dumps({k: v for k, v in pl.items() if k != 'images'}), 100)} (declared weight {e.get('reliability')})")
            else:
                lines.append(f"• {e.get('kind')}: answer {pl.get('answer')} (camera {pl.get('camera')}), learned reliability {e.get('reliability')}")
        lines.append("")
        lines.append("Memory updates this step (entry: p before → after, n):")
        for u in (rec.get("updates") or [])[:9]:
            lines.append(f"   {u['key']}: {u.get('p_before', 0):.2f} → {u.get('p_after', 0):.2f}   (n = {u.get('n')})")
        if len(rec.get("updates") or []) > 9:
            lines.append(f"   … and {len(rec['updates']) - 9} more")
        lines.append("")
        lines.append(f"Evaluation only (the viewer sees it, the agent does not): LIBERO predicate {o.get('bddl_success')}, collision-free {o.get('cf_success')}, side effects {o.get('side_effect_violation')}")
        cv.text([0.03, 0.06, 0.94, 0.82], lines, fontsize=10.2, title="Verdict and consolidation")
        out += [cv.frame()] * hold_frames
    return out


def next_cards(d, hold_frames, title):
    cv = Canvas("next", title)
    o = d.get("outcome") or {}
    n_calls = o.get("n_calls_attempted", len(d["steps"]))
    lines = ["The plan had " + f"{n_calls} call(s); this episode is over." if n_calls <= 1 else f"The plan continues with its next call ({n_calls} in total).", "",
             "What the next state inherits:", "• every entry updated above, under the current stamps (body, tool, env, family);", "• the bindings and exemplars of this home (if any question was answered);",
             "• nothing from the evaluation columns: truth never enters.", "", "What would change the next decision: a lower Act.success under this planner conclusion and", "shape bin makes a check or a question worth its cost; a confirmed exemplar removes the", "doubt before any check is spent."]
    after = [s for s in d["perception"] if s["label"] == "after"]
    if after:
        g = after[0]["images"].get("agentview")
        if g:
            cv.image([0.60, 0.10, 0.37, 0.60], load_png(os.path.join(d["_dir"], g["file"])), "agentview after the episode")
    cv.text([0.03, 0.06, 0.55, 0.82], lines, fontsize=10.5, title="What happens next")
    return [cv.frame()] * hold_frames


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("rec_dir"); ap.add_argument("out"); ap.add_argument("--fps", type=int, default=10); ap.add_argument("--hold", type=float, default=3.5)
    a = ap.parse_args()
    d = json.load(open(os.path.join(a.rec_dir, "video_data.json"))); d["_dir"] = a.rec_dir
    o = d.get("outcome") or {}
    title = f"{o.get('instruction', 'episode')}   ·   {o.get('suite', '')}  seed {o.get('seed', '')}  arm {o.get('arm', '')}"
    hold = max(1, int(round(a.hold * a.fps)))
    frames = []
    cv = Canvas("task", title)
    cv.text([0.03, 0.15, 0.94, 0.72], [f"Instruction: {o.get('instruction')}", f"Room: {o.get('suite')} (LIBERO-Pro), initial state {o.get('init_index')}, protocol {o.get('protocol')}", f"Arm: {o.get('arm')}",
                                        "", "The video shows one task step of the agent: what it perceives, how it decides, how the planner", "uses the perceived state, the execution, the verdict it draws without labels, and what the", "next step inherits."], fontsize=12, title="One episode of the capability-aware agent")
    frames += [cv.frame()] * hold
    frames += perception_cards(d, hold, title)
    frames += decide_cards(d, hold, title)
    frames += plan_cards(d, hold, title)
    frames += execute_frames(d, title)
    frames += verdict_cards(d, hold, title)
    frames += next_cards(d, hold, title)
    import imageio
    w = imageio.get_writer(a.out, fps=a.fps, codec="libx264", quality=8, macro_block_size=None)
    for f in frames:
        w.append_data(f)
    w.close()
    print("wrote", a.out, "frames", len(frames), "seconds", round(len(frames) / a.fps, 1))


if __name__ == "__main__":
    main()
