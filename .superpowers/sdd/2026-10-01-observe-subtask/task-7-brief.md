### Task 7: Pre-declaration and the full runs

**Files:**
- Create: `docs/capability-observe-predeclaration.md`
- Outputs: `outputs/pilot/observe_scene2/`, `outputs/pilot/observe_scene1/` (`observe.jsonl`, `meta.json`), logs `outputs/pilot/observe_scene{2,1}.log`, `outputs/pilot/observe_chain.log`

**Interfaces:**
- Consumes: Task 5's driver and smoke numbers (per-state time, availability), Task 6's analysis.
- Produces: the frozen criteria the results document is judged by; the two measurement outputs.

The runs take about four to five hours in total and are launched by the controller session (not by an implementer subagent), one scene after the other, as a background chain; the pre-declaration is written and frozen before the chain starts.

- [ ] **Step 1: Write the pre-declaration**

`docs/capability-observe-predeclaration.md`, with the smoke's measured per-state time filled in where marked `<smoke>`:

```markdown
# Observe subtask (bias 2), stage 1: pre-declaration

Frozen 2026-10-01 before the first full measurement run, after a two-state smoke run per scene (`outputs/pilot/observe_smoke{1,2}`, which printed landings, availabilities and adoptions; its numbers were not used to choose any threshold below). Design: [2026-10-01-observe-subtask-design.md](superpowers/specs/2026-10-01-observe-subtask-design.md). Question: when the grounding of a named object is in doubt, which agent-visible condition should start an "observe from another viewpoint" subtask, which viewpoints resolve the doubt and how far their agreement can be trusted, and whether the wrist camera can reach them.

## States, frames, calls

Scene 1: the 336 states of `outputs/pilot/transfer_v2`; scene 2: the 144 states of `outputs/pilot/transfer_scene2` (`perturb_layout`, robot at home). Working objects: the target and its two neighbours, in scene order. Home frames: agentview and wrist at 800 x 512 (SAM3, depth) and 1600 x 1024 (Molmo). Grounding under study H: per camera, SAM3's text instances and Molmo's point on the 2x render; the mask is the highest-scored instance holding the point; no instance holds it: the top-scored point-prompt mask (flag `point_outside_text`); no point: the top text instance (flag `no_point`). T and P2x are computed on the home views as well. Observed objects: every working object whose primary trigger fires, plus a 20% seeded sample of the others (`control_sampled`). Views, in the primary order A-S, A-S2, A-C, A-C2, S180, S90, S-90, S0, C180, C0, Ctop (design Section 2; the mirrored A views were added after the smoke showed the robot-side view unreachable near the base; for a single-candidate doubt the four A views are the S180 / S0 / C180 / C0 poses and those family views are not rendered again); each view is rendered through the real wrist camera posed at the IK configuration when available, else through a world camera moved to the pose (hypothetical, no arm in the frame). Servers: SAM3 on 8114 (GPU 1), Molmo2-8B on 8122 (GPU 0, `pilot/serve_molmo.sh`'s flags). Scene 2 runs first, then scene 1, one process at a time. Smoke: <smoke> s per state with every object observed.

## Agent-visible definitions

- Single-view estimate: the box fitted to one camera's mask alone; its planar centre.
- Trigger. W: in either home camera, a hybrid flag, or the point in a text instance other than the top-scored one. X(d): the two home cameras' chosen single-view centres more than d apart in the table plane (False when a camera has no estimate); d = 3 cm primary, 2 and 4 cm reported. D: another working object's merged H estimate within 3 cm of this one's. Primary rule: W or X(3 cm) or D.
- Candidates: both home cameras' chosen and text-top single-view centres, deduplicated within 3 cm.
- Adoption: views taken in the primary order, unavailable ones skipped; the first available view whose chosen single-view centre is within 3 cm of a candidate is adopted (centre = the mean of the pair) and the subtask stops; a view agreeing with nothing joins the candidates; a view without an estimate costs a view; a view whose pose was already taken under another name (the candidate-aware views of a single-candidate doubt are the S180 / S0 / C180 / C0 poses, `same_as`) is never taken twice, so no view confirms itself; no agreement after the last available view: unresolved.
- Availability: an IK solution for the hand pose of the viewing camera (rolls 0, +-45, +-90, 180 deg about the viewing axis; position error < 6 mm, angle error < 4 deg, within joint limits) that is collision-free against the planning state (H's estimates for the working objects, the layout's poses for the others; a failed estimate keeps the true pose as a placeholder). Availability is decided before the truth check.

## Truth (evaluation only)

Landing: own body within 30 mm of the estimate's planar centre, else the nearest other body within 30 mm, else no body; failed estimates land nowhere (`<none>`). Semantic confusion: prompt "tomato sauce" on `ketchup_1`, prompt "butter" on `cream_cheese_1`; every other wrong body is a look-alike. Collision in truth: the available configuration checked against the true state. CIs: 95% parent-cluster bootstrap, 500 resamples.

## Criteria (each clause fails closed: a missing scene or value is False)

- **D-1 (trigger):** in each scene, the primary rule's recall on H's off-body home estimates (wrong body, no body or failed) is at least 0.70 and its trigger rate at most 0.40.
- **D-2 (resolution of look-alikes):** in each scene, among the triggered objects whose home estimate is on a look-alike wrong body or on no body, the primary adoption rule resolves at least 0.50, the adopted estimates are on their own body in at least 0.80 of the resolved ones, and the first view taken (the first available view in the primary order) alone accounts for at least 0.60 of the resolutions.
- **D-3 (trust in agreement):** in each scene, over all triggered objects the primary rule resolves (semantic ones included), the adopted estimate is on its own body in at least 0.90; and in the control sample, at least 0.95 of the own-body home estimates are kept on their own body (unresolved keeps the home estimate; resolved counts when the adopted estimate is on the own body).
- **D-4 (reachability):** in each scene, at least 0.90 of the S-tier (object, view) pairs (A-S and A-S2 included) are available and collision-free in truth; and among the C-tier pairs that are available, at most 0.05 collide in truth.

Expected before measuring (the two-state smoke showed the robot-side A-S view unavailable for objects near the base, which is why the mirrored A views exist and the first-view clause reads "first view taken"): D-2 is the sub-project's claim; D-3 is expected to fail in scene 1 (the tomato sauce's semantic disagreement with the ketchup fixture fires W in most of its rows and every view's Molmo answer is expected to agree on the ketchup); D-1 and D-4 are uncertain.

Reported without a criterion: each trigger rule alone and per prompt; the adoption variants (family only, S tier only, 2 and 4 cm); views used; per view availability, collision in truth, Molmo "none" rate and own-body rate when available; availability by clearance band; the value of availability (among doubts unresolved or resolved wrongly, how many a hypothetical view would have resolved, and rightly; where unavailability concentrates); Molmo requests and latency per observed object.

Report: `outputs/pilot/observe_report.{md,json}`; results: `docs/capability-observe-results.md`.
```

- [ ] **Step 2: Check the servers and the pinned code**

Run `pilot/serve_sam3.sh status` and `pilot/serve_molmo.sh status` (both up), `pgrep -af "[m]easure_grounding|[r]un_online|[m]easure_observe"` (nothing running), and compare the current hashes of the pinned files with the smoke runs' `meta.json` (`python3 -c` over `hashlib.sha1`). If any differs (code changed after the smoke), re-run the scene-2 smoke with `--limit 1` into a fresh directory first.

- [ ] **Step 3: Launch the chain (controller session)**

From the repo root, in the background (`nohup setsid`), logging to `outputs/pilot/observe_scene2.log`, `observe_scene1.log` and `observe_chain.log`:

```
pilot/run.sh python scripts/measure_observe.py --scene scene2 --layouts-from ../outputs/pilot/transfer_scene2 --out ../outputs/pilot/observe_scene2
pilot/run.sh python scripts/measure_observe.py --scene scene1 --layouts-from ../outputs/pilot/transfer_v2 --out ../outputs/pilot/observe_scene1
```

one after the other (the second starts only when the first has printed `done`), with `start`, `scene2 exit <code> <time>`, `scene1 exit <code> <time>`, `CHAIN_DONE` lines in the chain log. Wait with background `until` loops on the chain log, not with foreground sleeps.

- [ ] **Step 4: Verify the outputs**

After `CHAIN_DONE`: no `Traceback` in either log; `observe.jsonl` row counts equal 3 x (states minus invalid states) (expected 432 and 1008 with no invalid state); every row has `home`, `conditions`, `trigger`, and `observe` (None or a dict with `reason`); `meta.json`'s `code` hashes equal the current files' hashes; the share of observed objects and the mean available views per observed object printed with a short Python read. Then run the analysis:

```
pilot/run.sh python scripts/analyze_observe.py --scene1 ../outputs/pilot/observe_scene1 --scene2 ../outputs/pilot/observe_scene2 --out ../outputs/pilot/observe_report
```

- [ ] **Step 5: Snapshot**

Run `snap.sh` with the message `observe: pre-declaration and runs`.

---

