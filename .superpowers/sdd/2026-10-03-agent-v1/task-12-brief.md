### Task 12: Smokes, runs, analysis and the results document

**Files:**
- Create: `outputs/pilot/agent_smoke_scene{1,2}/`, `outputs/pilot/agent_scene{1,2}_<arm>/`, `outputs/pilot/agent_runs.json`, `outputs/pilot/agent_report.{json,md}`, `docs/capability-agent-results.md`, `.superpowers/sdd/2026-10-03-agent-v1/run_chain.sh`
- Modify: `docs/capability-transfer-pilot.md` line 3 (status sentence), `docs/capability-agent-predeclaration.md` (hashes and the yes/no weight, before freezing)

- [ ] **Step 1: Smoke both scenes (two states each, B2)**

Run first: `pilot/run.sh pytest tests -q`
Expected: 330 passed, 52 skipped (the count of Task 10 Step 7; before this plan 218 passed, 51 skipped).

Run (servers up: `pilot/serve_sam3.sh status`, `pilot/serve_molmo.sh status`):
```bash
pilot/run.sh python scripts/run_agent.py --scene scene2 --layouts-from ../outputs/pilot/transfer_scene2 --out ../outputs/pilot/agent_smoke_scene2 --arm B2 --limit 2
pilot/run.sh python scripts/run_agent.py --scene scene1 --layouts-from ../outputs/pilot/transfer_v2 --out ../outputs/pilot/agent_smoke_scene1 --arm B2 --limit 2
```
Expected: both finish; `steps.jsonl` rows pass `guard_record` (check with `pilot/run.sh python -c "import json; from cap_pilot.agent.persist import guard_record; [guard_record(json.loads(l), 'row') for l in open('../outputs/pilot/agent_smoke_scene2/steps.jsonl')]; print('guarded')"`); `images/` holds the marked images of the proactive clarification (scene 1: ketchup ~ tomato sauce; scene 2: three pairs); `store/knowledge_<scene>.json` holds the bindings and distinctness facts; `calls.eval.jsonl` holds the executor's records and no agent-visible file has CallRecord fields; the per-state time in the progress line ("... s this state") is under 120 s.

- [ ] **Step 2: Measure the yes/no detection in the smokes and decide the weight**

Run:
```bash
pilot/run.sh python - <<'EOF'
import json
n_right = n_wrong = no_right = no_wrong = 0
for s in ("scene1", "scene2"):
    ev = {json.loads(l)["call_id"]: json.loads(l) for l in open(f"../outputs/pilot/agent_smoke_{s}/steps.eval.jsonl")}
    for l in open(f"../outputs/pilot/agent_smoke_{s}/steps.jsonl"):
        r = json.loads(l); e = ev[r["call_id"]]
        yn = [x for x in (r.get("verdict") or {}).get("evidence", []) if x["kind"] == "vlm_yesno_wrist"]
        att = e.get("attempts") or []
        lab = (att[-1]["leader_landing"] == r["target"]) if att else None          # the yes/no in the final verdict was asked about the last attempt's leader
        if not yn or lab is None: continue
        no = yn[0]["payload"]["answer"] == "no"
        if lab: n_right += 1; no_right += no
        else: n_wrong += 1; no_wrong += no
print("right", n_right, "false no", no_right, "| wrong", n_wrong, "detected", no_wrong)
EOF
```
Expected: a printed count. Rule (pre-declared in Task 11): with fewer than 5 wrong cases the smoke cannot decide and the weight stays 0.5 (the check-3 value); otherwise the weight is 0 if detection < 0.30 or false-'no' > 0.15. Write the decision and the counts into the pre-declaration's placeholder, fill its "Pinned module hashes" paragraph from the smoke runs' `meta.json` (`code`) plus the sha1[:12] of `cap_pilot/agent_stats.py` and `scripts/analyze_agent.py` (the analysis code is pinned too, R-64), and freeze the document (no edits after Step 3 starts).

- [ ] **Step 3: Run the chain**

Write `.superpowers/sdd/2026-10-03-agent-v1/run_chain.sh` (sequential; one Molmo client; `K` and `YW` from the frozen pre-declaration):

```bash
#!/usr/bin/env bash
set -u; cd /data/home/yanzezhang/Documents/RoboticAgent/Friday
K=3; YW=0.5
run() { pilot/run.sh python scripts/run_agent.py --scene $1 --layouts-from $2 --out ../outputs/pilot/agent_$1_$3 --arm $4 --perturbations $5 --ask-cost ${6:-30} --yesno-weight $YW > outputs/pilot/agent_$1_$3.log 2>&1; echo "$1 $3 exit $?"; }
for S in scene2 scene1; do
  L=../outputs/pilot/transfer_scene2; [ $S = scene1 ] && L=../outputs/pilot/transfer_v2
  run $S $L B0 B0 $K; run $S $L B1 B1 $K; run $S $L B2 B2 $K; run $S $L B2rep B2 $K
  for A in B2-noask B2-noobserve B2-noverify B2-fixed B2-frozen B2-noproactive; do run $S $L $A $A 1; done
  run $S $L ask3 B2 1 3; run $S $L ask10 B2 1 10; run $S $L ask100 B2 1 100
done
echo "chain done"
```

Run: `nohup bash .superpowers/sdd/2026-10-03-agent-v1/run_chain.sh > outputs/pilot/agent_chain.log 2>&1 &`, then wait with a background `until grep -q "chain done" outputs/pilot/agent_chain.log; do sleep 60; done` (re-armed if the waiter's cap expires). Guard against a self-matching process check: a `pgrep -f` pattern must not appear literally in the same command line (use `run_agent\.py`).
Expected: about two and a half days of GPU 1 time at k = 3 (spec 9.8); every `agent_<scene>_<arm>.log` ends with `done`; any `exit` code other than 0 in `agent_chain.log` is investigated before the analysis.

- [ ] **Step 4: Analyse**

Write `outputs/pilot/agent_runs.json`:

```json
{"scene2": {"B0": "../outputs/pilot/agent_scene2_B0", "B1": "../outputs/pilot/agent_scene2_B1", "B2": "../outputs/pilot/agent_scene2_B2", "B2rep": "../outputs/pilot/agent_scene2_B2rep",
            "B2-noask": "../outputs/pilot/agent_scene2_B2-noask", "B2-noobserve": "../outputs/pilot/agent_scene2_B2-noobserve", "B2-noverify": "../outputs/pilot/agent_scene2_B2-noverify",
            "B2-fixed": "../outputs/pilot/agent_scene2_B2-fixed", "B2-frozen": "../outputs/pilot/agent_scene2_B2-frozen", "B2-noproactive": "../outputs/pilot/agent_scene2_B2-noproactive"},
 "scene1": {"B0": "../outputs/pilot/agent_scene1_B0", "B1": "../outputs/pilot/agent_scene1_B1", "B2": "../outputs/pilot/agent_scene1_B2", "B2rep": "../outputs/pilot/agent_scene1_B2rep",
            "B2-noask": "../outputs/pilot/agent_scene1_B2-noask", "B2-noobserve": "../outputs/pilot/agent_scene1_B2-noobserve", "B2-noverify": "../outputs/pilot/agent_scene1_B2-noverify",
            "B2-fixed": "../outputs/pilot/agent_scene1_B2-fixed", "B2-frozen": "../outputs/pilot/agent_scene1_B2-frozen", "B2-noproactive": "../outputs/pilot/agent_scene1_B2-noproactive"},
 "ask_sweep": {"scene2": {"3": "../outputs/pilot/agent_scene2_ask3", "10": "../outputs/pilot/agent_scene2_ask10", "100": "../outputs/pilot/agent_scene2_ask100"}, "scene1": {"3": "../outputs/pilot/agent_scene1_ask3", "10": "../outputs/pilot/agent_scene1_ask10", "100": "../outputs/pilot/agent_scene1_ask100"}}}
```

Run: `pilot/run.sh python scripts/analyze_agent.py --runs ../outputs/pilot/agent_runs.json --out ../outputs/pilot/agent_report`
Expected: `agent_report.{json,md}` with the gates table. The ablations and the sweep ran at k = 1: their paired differences against B2 use B2's k = 0 perturbation only (the merge on (layout_id, k, plan) does this by itself); say so in the results.

- [ ] **Step 5: Write `docs/capability-agent-results.md`**

Sections, in the style of `docs/capability-observe-results.md`: 1 what was run (arms, k, states, hashes, servers, time); 2 the gates against the pre-declaration (verbatim clauses, measured values, verdicts); 3 success and identity per arm and scene with the paired differences; 4 what the agent did (actions per doubt, proactive clarifications, questions, time; the ask-cost sweep; cold against warm); 5 calibration and learning (reliability bins, Brier, drift, regret); 6 the ablations (the value of each part); 7 limits and what the numbers do not say (Molmo non-reproducibility, the executor's checks as outcome sensing, z and tilt from the true state, one environment per scene, the k = 1 ablations); 8 provenance. Then edit `docs/capability-transfer-pilot.md` line 3 to add "agent v1 evaluated 2026-10-xx (docs/capability-agent-results.md)".

- [ ] **Step 6: Snapshot**

Run: `bash .superpowers/sdd/2026-10-03-agent-v1/snap.sh task-12`
