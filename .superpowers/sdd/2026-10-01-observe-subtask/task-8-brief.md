### Task 8: Results document and records

**Files:**
- Create: `docs/capability-observe-results.md`
- Modify: `docs/capability-transfer-pilot.md` (line 3, the status sentence: append the observe subtask's stage 1 with a link)
- Modify (memory, outside the repo): `~/.claude/projects/-data-home-yanzezhang-Documents-RoboticAgent-Friday/memory/capability-pilot-harness.md` (a "Observe subtask (sub-project D)" section: code, commands, outputs, outcome), `bias2-identity-errors.md` (one bullet with the headline numbers), `MEMORY.md` (the harness line mentions D)
- Append: the SDD ledger's closing lines

**Interfaces:**
- Consumes: `outputs/pilot/observe_report.{md,json}`, the logs, `meta.json`, the pre-declaration.

- [ ] **Step 1: Write the results document**

`docs/capability-observe-results.md`, in the form of `docs/capability-grounding-results.md`: an opening paragraph (what was run, as pre-declared, links to the pre-declaration and the design, where the code, data and report are, which numbers come from `observe_report.json` and which from the logs or `meta.json`), then:

1. **What was run**: states, rows, invalid states, observed objects (triggered, control) per scene; views rendered (real, hypothetical) per scene; Molmo requests and mean latency; wall clock and per state per scene (from the logs); servers; code hashes; rulings and deviations that touch the measurement (the smoke before the pre-declaration; one process at a time; the control sample; anything that happened during the runs).
2. **Trigger**: the trigger table per scene (every rule: rate, recall, false alarm with CIs), per prompt; the kinds of the home landings under H and, beside them, T and P2x's own-body shares on the same states.
3. **Resolution**: the primary adoption rule per scene: all doubts, look-alike or no body, semantic, own-body (false alarms), control; views used and the first-view share; the adopting views; the variants (family only, S only; 2 and 4 cm); which doubts stay unresolved and which get resolved wrongly, by prompt.
4. **Reachability and the value of availability**: per view availability, IK failures, collisions in truth given available, own-body rate when available; by tier; by band; the value-of-availability table with its caveat (hypothetical frames without the arm).
5. **Verdicts**: D-1 to D-4 clause by clause with the numbers and the pre-declared thresholds; the expected outcomes stated in the pre-declaration against what happened.
6. **Reading**: numbered points, each tied to the tables (what the trigger catches and misses and why; what one view settles and what needs more; where agreement is a shared error; what the scene takes away and what a planner that knows availability would add; the cost of an observation in calls and seconds); claims scoped to the scenes, prompts and rules they come from.
7. **Limitations and deviations**: the fidelity gaps (posed arm, no motion, hypothetical views without the arm, roll of the rendered view), the planning state's placeholder for failed estimates, the adoption rule's weaknesses seen in the data (agreement between two wrong views, shared errors), one layout set per scene, the Molmo flags, anything the runs met.

Every number in the document is copied from `observe_report.json` or computed from its fields (mark derived ones), except the counts from the logs and `meta.json` named in Section 1. No number is typed from memory.

- [ ] **Step 2: Update the status line, the memory and the ledger**

In `docs/capability-transfer-pilot.md`, extend the status sentence that ends with the grounding comparison with "; and the observe subtask's offline stage 1, viewpoint changes against grounding doubts ([results](capability-observe-results.md), <the completion date>)". In the memory files, record: the code map (`observe.py`, `observe_measure.py`, `observe_stats.py`, `HybridGrounder`, scripts), the commands, the output directories, the per-state cost, the verdicts and the headline numbers (trigger recall and rate, look-alike resolution and precision, first-view share, semantic precision, S-tier availability, C-tier truth collisions, value of availability), and the open questions the results leave. Append to the SDD ledger the completion lines and any parked findings.

- [ ] **Step 3: Run the whole test suite once more**

Run: `pilot/run.sh pytest tests -q` (pure) and `PILOT_SLOW=1 pilot/run.sh pytest tests/test_observe.py -q` (simulator). Expected: all pass; record the counts in the ledger.

- [ ] **Step 4: Snapshot**

Run `snap.sh` with the message `observe: results and records`.
