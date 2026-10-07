### Task 5: Stage 1 runs and results sections 1 to 4

**Files:**
- Create: `outputs/pilot/grounding_scene1/`, `outputs/pilot/grounding_scene2/`, `outputs/pilot/grounding_report.{md,json}`
- Create: `docs/capability-grounding-results.md` (sections 1 to 4; sections 5 to 6 in Task 7)
- Modify: `.superpowers/sdd/2026-09-30-grounding-comparison/progress.md`

**Interfaces:**
- Consumes: Task 3 script, Task 4 analysis; servers `pilot/serve_sam3.sh` (8114, GPU 1) and `pilot/serve_molmo.sh` (8122, GPU 0).
- Produces: the measured report; the gate decision for stage 2 (C-1 on `P_whole` or an exploratory variant) recorded in the ledger.

- [ ] **Step 1: Check the servers and the GPU budget**

Run: `pilot/serve_sam3.sh status; pilot/serve_molmo.sh status; nvidia-smi --query-gpu=index,memory.used --format=csv,noheader`
Expected: both `up`; GPU 1 has at least 6 GB free for two simulators (each a few hundred MB plus EGL).

- [ ] **Step 2: Launch both scenes in the background (parallel)**

```bash
cd /data/home/yanzezhang/Documents/RoboticAgent/Friday
PILOT_GPU=1 nohup pilot/run.sh python scripts/measure_grounding.py --scene scene1 --layouts-from ../outputs/pilot/transfer_v2 --out ../outputs/pilot/grounding_scene1 > outputs/pilot/grounding_scene1.log 2>&1 &
PILOT_GPU=1 nohup pilot/run.sh python scripts/measure_grounding.py --scene scene2 --layouts-from ../outputs/pilot/transfer_scene2 --out ../outputs/pilot/grounding_scene2 > outputs/pilot/grounding_scene2.log 2>&1 &
```

Expected: progress lines every 20 to 30 s in each log; about 2 h for scene 1 and 1 h for scene 2 (the SAM3 server is shared, so each is slower than alone). Watch with `tail -2 outputs/pilot/grounding_scene*.log`; use Monitor with an until-loop on `grep -c "^done" outputs/pilot/grounding_scene1.log outputs/pilot/grounding_scene2.log`.

- [ ] **Step 3: Verify completeness**

Run: `python3 -c "import json; [print(p, sum(1 for l in open(p)), sum(1 for l in open(p) if json.loads(l).get('invalid'))) for p in ('outputs/pilot/grounding_scene1/grounding.jsonl', 'outputs/pilot/grounding_scene2/grounding.jsonl')]"`
Expected: scene 1 about 1008 rows (336 states x 3 objects), scene 2 432, zero or a handful of invalid states (record their ids in the ledger).

- [ ] **Step 4: Analyse**

Run: `pilot/run.sh python scripts/analyze_grounding.py --scene1 ../outputs/pilot/grounding_scene1 --scene2 ../outputs/pilot/grounding_scene2 --out ../outputs/pilot/grounding_report`
Expected: `outputs/pilot/grounding_report.md` and `.json`; the verdict lines for C-1, C-2, C-3.

- [ ] **Step 5: Write results sections 1 to 4**

`docs/capability-grounding-results.md` with: `# Grounding comparison (bias 2): results`; a header paragraph (executed date, pre-declaration link, question, code and report paths); `## 1. What was run` (states, frames, calls, wall time, server flags, invalid states); `## 2. Identity per condition` (the per-scene tables from the report, the confusion tables of T and P_whole, duplicate claims, where the remaining P_whole errors land: same confusions as T or new ones; the 2x comparison answering "pixels or language"); `## 3. Geometry and the amodal tables` (non-gross median error and bias along the camera per condition, truth k per object under T and P_whole, so the reader knows whether the learned k still applies); `## 4. Detector and projection` (A's AUC with n, the projected closed-loop success per run and condition, labelled a projection); a verdict table for C-1, C-2, C-3 with the numbers beside each clause; the gate decision for stage 2 and, if an exploratory variant is the one passing, which and why that is a disclosed deviation from the primary. Every number copied from `grounding_report.json`; no number typed from memory.

- [ ] **Step 6: Tick the ledger with the gate decision**

In `progress.md` under "Rulings and deviations": the C-1 outcome per condition and the stage-2 grounding chosen (or "stage 2 not run: C-1 failed for every condition"). Tick task 5.

---

