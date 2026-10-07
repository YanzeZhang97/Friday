### Task 7: Stage 2 runs, loop report, results, memory

**Files:**
- Create: `pilot/scripts/analyze_grounding_loop.py`
- Modify: `pilot/cap_pilot/grounding_stats.py` (append `loop_report`, `loop_verdict`, `render_loop_markdown`)
- Test: `pilot/tests/test_grounding_stats.py` (append)
- Create: `outputs/pilot/x_text_binned_frozen/`, `x_point_binned_frozen/`, `o_text_binned_s0/`, `o_point_binned_s0/`, `outputs/pilot/grounding_loop_report.{md,json}`
- Modify: `docs/capability-grounding-results.md` (sections 5 to 7), `docs/capability-transfer-pilot.md` (status line), memory `capability-pilot-harness.md` and `bias2-identity-errors.md`

**Interfaces:**
- Consumes: `attribute_calls(run_dir)`, `cap_pilot.methods.load_run(dir).calls` (columns `call_id, obj, parent_id, success, failure_stage, plan, call_index`), `cap_pilot.amodal_stats.load_learning`, `identity_rate`, `no_contact_rate`, `load_estimates`, `truth_k_by_object` (amodal_stats; per object from `perception.jsonl`), `perception_stats.cluster_bootstrap_mean`.
- Produces: `loop_report(text_dir, point_dir, scene) -> dict` with `paired_success` (overall and per object: point minus text, CI, n), `attribution` (both runs), `identity` (both), `wrong_body_failure_share` (both), `k_truth` (both); `loop_verdict(rep) -> {"holds", "ci_above_zero", "share_halved"}`; `render_loop_markdown(reps: dict) -> str`.

- [ ] **Step 1: Write the failing tests**

Append to `pilot/tests/test_grounding_stats.py`:

```python
def test_loop_verdict_rules():
    from cap_pilot.grounding_stats import loop_verdict
    rep = {"paired_success": {"all": {"point": 0.12, "ci": [0.04, 0.20], "n": 400}},
           "attribution": {"text": {"n_fail": 100, "fail_target_wrong": 60, "fail_nb_wrong": 20}, "point": {"n_fail": 60, "fail_target_wrong": 15, "fail_nb_wrong": 9}}}
    v = loop_verdict(rep)
    assert v["ci_above_zero"] is True and v["share_text"] == pytest.approx(0.8) and v["share_point"] == pytest.approx(0.4) and v["share_halved"] is True and v["holds"] is True
    rep["paired_success"]["all"]["ci"] = [-0.01, 0.2]
    assert loop_verdict(rep)["holds"] is False
    rep["paired_success"]["all"]["ci"] = [0.01, 0.2]; rep["attribution"]["point"]["fail_target_wrong"] = 30
    assert loop_verdict(rep)["share_halved"] is False and loop_verdict(rep)["holds"] is False


def test_paired_success_all_calls():
    import pandas as pd
    from cap_pilot.grounding_stats import paired_success_all
    a = pd.DataFrame({"call_id": ["c1", "c2", "c3", "c4"], "parent_id": ["p", "p", "q", "q"], "success": [False, False, True, False], "obj": ["a", "b", "a", "b"]})
    b = pd.DataFrame({"call_id": ["c1", "c2", "c3", "c4"], "success": [True, False, True, True]})
    d = paired_success_all(a, b)
    assert d["point"] == pytest.approx(0.5) and d["n"] == 4 and d["success_a"] == 0.25 and d["success_b"] == 0.75
    per = paired_success_all(a, b, by_obj=True)
    assert per["a"]["point"] == pytest.approx(0.5) and per["b"]["point"] == pytest.approx(0.5)
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `pilot/run.sh pytest tests/test_grounding_stats.py -q -k "loop or paired_success_all"`
Expected: FAIL with `ImportError: cannot import name 'loop_verdict'`.

- [ ] **Step 3: Append the loop statistics to `grounding_stats.py`**

```python
def paired_success_all(calls_a: pd.DataFrame, calls_b: pd.DataFrame, by_obj: bool = False, n_boot: int = 500, seed: int = 0):
    """Success of b minus a on the same calls (paired by call_id), parent-cluster bootstrap; overall or per grasped object."""
    m = calls_a[["call_id", "parent_id", "success", "obj"]].merge(calls_b[["call_id", "success"]], on="call_id", suffixes=("_a", "_b"))

    def one(g):
        if g.empty:
            return {"point": None, "ci": [None, None], "n": 0}
        d = g["success_b"].astype(float) - g["success_a"].astype(float)
        mean, lo, hi = cluster_bootstrap_mean(d.values, g["parent_id"].values, n_boot, seed)
        return {"point": mean, "ci": [lo, hi], "n": int(len(d)), "success_a": float(g["success_a"].mean()), "success_b": float(g["success_b"].mean())}
    return {obj: one(g) for obj, g in m.groupby("obj")} if by_obj else one(m)


def loop_report(text_dir: str, point_dir: str, scene: str) -> dict:
    from cap_pilot.methods import load_run
    from cap_pilot.amodal_stats import load_learning, load_estimates, identity_rate, no_contact_rate, truth_k_by_object as tk_runs
    ra, rb = load_run(text_dir), load_run(point_dir)
    rep = {"scene": scene, "text": text_dir, "point": point_dir, "n_calls": int(len(ra.calls)),
           "paired_success": {"all": paired_success_all(ra.calls, rb.calls), "by_obj": paired_success_all(ra.calls, rb.calls, by_obj=True)},
           "attribution": {"text": attribute_calls(text_dir), "point": attribute_calls(point_dir)},
           "identity": {n: {"identity_rate": identity_rate(load_learning(d)), "no_contact_rate": no_contact_rate(load_learning(d))} for n, d in (("text", text_dir), ("point", point_dir))},
           "k_truth": {n: tk_runs(load_estimates(d)) for n, d in (("text", text_dir), ("point", point_dir))}}
    return rep


def loop_verdict(rep: dict) -> dict:
    ps = rep["paired_success"]["all"]; at, ap_ = rep["attribution"]["text"], rep["attribution"]["point"]
    share = lambda a: ((a["fail_target_wrong"] + a["fail_nb_wrong"]) / a["n_fail"]) if a["n_fail"] else 0.0
    ci_pos = ps["ci"][0] is not None and ps["ci"][0] > 0
    st, sp = share(at), share(ap_)
    return {"ci_above_zero": bool(ci_pos), "share_text": st, "share_point": sp, "share_halved": bool(sp <= 0.5 * st), "holds": bool(ci_pos and sp <= 0.5 * st)}


def render_loop_markdown(reps: dict) -> str:
    L = ["# Grounding in the closed loop", ""]
    for scene, rep in reps.items():
        v = loop_verdict(rep); ps = rep["paired_success"]["all"]
        L += [f"## {scene}: {os.path.basename(rep['text'])} vs {os.path.basename(rep['point'])} ({rep['n_calls']} calls)", "",
              f"Paired success point minus text: {_f(ps['point'])} [{_f(ps['ci'][0])}, {_f(ps['ci'][1])}] (text {_f(ps.get('success_a'))}, point {_f(ps.get('success_b'))})",
              "", "| object | point minus text | CI | n |", "|---|---|---|---|"]
        for obj, d in rep["paired_success"]["by_obj"].items():
            L.append(f"| {obj} | {_f(d['point'])} | [{_f(d['ci'][0])}, {_f(d['ci'][1])}] | {d['n']} |")
        L += ["", f"Failure attribution: text {json.dumps(rep['attribution']['text'])}", f"Failure attribution: point {json.dumps(rep['attribution']['point'])}",
              f"Identity among contacts: {json.dumps(rep['identity'])}", f"Truth k per object: {json.dumps(rep['k_truth'])}",
              f"C-4: {v}", ""]
    return "\n".join(L) + "\n"
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `pilot/run.sh pytest tests/test_grounding_stats.py -q`
Expected: 7 passed.

- [ ] **Step 5: Write the loop analysis script**

`pilot/scripts/analyze_grounding_loop.py`:

```python
"""Stage 2 report: text vs point grounding in the closed loop, paired by call (design Section 5).
Usage: pilot/run.sh python scripts/analyze_grounding_loop.py --pairs scene2:x_text_binned_frozen:x_point_binned_frozen,scene1:o_text_binned_s0:o_point_binned_s0 --out ../outputs/pilot/grounding_loop_report"""
from __future__ import annotations
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot.layouts import load_specs  # noqa: E402
from cap_pilot.scenecfg import SCENES  # noqa: E402
from cap_pilot.grounding_stats import loop_report, loop_verdict, render_loop_markdown  # noqa: E402

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "outputs", "pilot")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pairs", required=True, help="scene:text_run:point_run, comma separated"); ap.add_argument("--out", required=True)
    a = ap.parse_args()
    reps = {}
    for item in a.pairs.split(","):
        scene, text, point = item.split(":")
        load_specs(SCENES[scene])
        reps[scene] = loop_report(os.path.join(ROOT, text), os.path.join(ROOT, point), scene)
        reps[scene]["verdict"] = loop_verdict(reps[scene])
    json.dump(reps, open(a.out + ".json", "w"), indent=1, default=lambda o: (o.item() if hasattr(o, "item") else str(o)))
    open(a.out + ".md", "w").write(render_loop_markdown(reps))
    print(open(a.out + ".md").read())


if __name__ == "__main__":
    main()
```

- [ ] **Step 6: Launch the four runs (only if the gate in Task 5 passed; otherwise skip to Step 9)**

`<G>` is the gated grounding name from the ledger (`point_whole` unless an exploratory variant was the one passing).

```bash
cd /data/home/yanzezhang/Documents/RoboticAgent/Friday
R=pilot/run.sh; O=../outputs/pilot; S0=../outputs/pilot/o_binned_s0/corrector_state.json
PILOT_GPU=1 nohup $R python scripts/run_online.py --layouts-from $O/transfer_scene2 --out $O/x_text_binned_frozen  --scene scene2 --condition binned --init-state $S0 --frozen --grounding text > outputs/pilot/x_text_binned_frozen.log 2>&1 &
PILOT_GPU=1 nohup $R python scripts/run_online.py --layouts-from $O/transfer_scene2 --out $O/x_point_binned_frozen --scene scene2 --condition binned --init-state $S0 --frozen --grounding <G>  > outputs/pilot/x_point_binned_frozen.log 2>&1 &
PILOT_GPU=1 nohup $R python scripts/run_online.py --layouts-from $O/transfer_v2 --out $O/o_text_binned_s0  --condition binned --order-seed 0 --grounding text > outputs/pilot/o_text_binned_s0.log 2>&1 &
PILOT_GPU=1 nohup $R python scripts/run_online.py --layouts-from $O/transfer_v2 --out $O/o_point_binned_s0 --condition binned --order-seed 0 --grounding <G>  > outputs/pilot/o_point_binned_s0.log 2>&1 &
```

Expected: four progress streams; the scene-2 pair finishes in about an hour, the scene-1 pair in about two (four simulators share GPU 1 and one SAM3 server). Confirm with `nvidia-smi` that GPU 1 stays under 32 GB; if the four do not fit, run the pairs one scene at a time.

- [ ] **Step 7: Analyse stage 2**

Run: `pilot/run.sh python scripts/analyze_grounding_loop.py --pairs scene2:x_text_binned_frozen:x_point_binned_frozen,scene1:o_text_binned_s0:o_point_binned_s0 --out ../outputs/pilot/grounding_loop_report`
Expected: `grounding_loop_report.{md,json}` with the paired differences, attribution, identity rates, truth k and the C-4 line per scene.

- [ ] **Step 8: Results sections 5 and 6**

Append to `docs/capability-grounding-results.md`: `## 5. Closed loop` (the four runs, wall time, executor version M-v4; paired success overall and per object with CIs; failure attribution before and after; identity and no-contact rates among contacts; the corrector's k under point grounding against the truth k; C-4 verdict with its two clauses); `## 6. Reading` (numbered points: what the point path removed, what remained and why, what it did to geometry, what this means for the capability table's perception-conditioned entries); then `## 7. Limitations and deviations` (server flags vs ASPIRE, the primary-condition choice, any gate deviation, invalid states, the 2026-09-30 attribution method's known gaps: table-only contacts, fixtures). If stage 2 was not run, section 5 says so and gives the gate numbers.

- [ ] **Step 9: Status line, memory, ledger**

- `docs/capability-transfer-pilot.md` line 3: append to the follow-ups sentence: `; and the grounding comparison for bias 2, ASPIRE's Molmo-pointing path against the text prompt, offline and in the loop ([results](capability-grounding-results.md), 2026-10-01)` (use the actual completion date).
- Memory `capability-pilot-harness.md`: add a "Grounding comparison (regime G)" section: run names, report paths, `--grounding` flag, the measurement script, the gate outcome in one line.
- Memory `bias2-identity-errors.md`: add one bullet with the measured effect of the point path (wrong-body rates T vs P_whole per scene, C-1..C-4 outcomes) so the next session does not re-derive it.
- Tick task 7 in the ledger; list deferred minors found during execution.

- [ ] **Step 10: Full suites**

Run: `pilot/run.sh pytest tests -q` and `PILOT_SLOW=1 PILOT_GPU=1 pilot/run.sh pytest tests -q -k "grounding or harness"`
Expected: all pass (slow tests that need a server skip themselves when it is down; record the counts in the ledger).
