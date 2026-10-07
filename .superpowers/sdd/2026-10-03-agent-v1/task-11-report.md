# Task 11 report: power estimate and the pre-declaration

Status: DONE_WITH_CONCERNS (the concerns concern the power estimate's assumptions and two spec wordings; none blocks Task 12). Snapshot label: `task-11` (the directory differs from `task-10-fix2` by exactly the two new files; the label was retaken after the last edit of the document, so it holds the final text).

## What was implemented

1. `pilot/scripts/agent_power.py`: the brief's code block, byte-identical (the block was extracted from `task-11-brief.md` and diffed against the file: identical, 51 lines).
2. Ran `pilot/run.sh python scripts/agent_power.py`; it wrote `outputs/pilot/agent_power.json` and `outputs/pilot/agent_power.md` and printed the table below.
3. `docs/capability-agent-predeclaration.md` (101 lines) from the brief's template, in the style of the earlier pre-declarations: frozen line; states / episodes / steps; arms and runs (design 9.1, k = 3, ablations and sweep at k = 1); metrics and units (9.2, with the metric keys of `agent_stats`); noise floor (9.3); gates E-1 to E-5 (9.4: the design's sentence verbatim, the `THRESHOLDS` dict copied verbatim, and a "Computed" clause per gate); sensitivity (9.5); power (9.6); pinned module hashes (placeholder); the wrist yes/no weight (rule + placeholder); observations declared before the runs; the "nothing changes after the first full run" sentence; the report/results line.
4. Snapshot `task-11`.

## The power table the script printed (verbatim)

```
# Power estimate for E-1 (from the regime-G exploratory pair)

Paired plans 432 in 24 parent clusters; mean difference 0.086 [-0.023, 0.201]; sd of differences 0.561; half-width 0.112.

| scene | k | pairs | CI half-width | smallest effect clearing δ=0.02 | δ=0.03 |
|---|---|---|---|---|---|
| scene1 | 3 | 1008 | 0.073 | 0.093 | 0.103 |
| scene1 | 4 | 1344 | 0.064 | 0.084 | 0.094 |
| scene1 | 5 | 1680 | 0.057 | 0.077 | 0.087 |
| scene1 | 6 | 2016 | 0.052 | 0.072 | 0.082 |
| scene2 | 3 | 432 | 0.112 | 0.132 | 0.142 |
| scene2 | 4 | 576 | 0.097 | 0.117 | 0.127 |
| scene2 | 5 | 720 | 0.087 | 0.107 | 0.117 |
| scene2 | 6 | 864 | 0.079 | 0.099 | 0.109 |

Reading: E-1 needs B2 - B0 to exceed the half-width plus δ. The expected effect from stage 1 is the share of plans whose target was wrong under text grounding and is right under the agent, times the success given a right target (0.84 / 0.92): scene 1 about (0.266 - 0.10) x 0.84 = 0.14 if the agent leaves 10 % of targets wrong, scene 2 about (0.294 - 0.10) x 0.92 = 0.18. Choose k so that the smallest clearing effect is below these.
```

## The k the table recommends under the brief's rule: k = 3

Expected effects (exact): scene 1 (0.266 - 0.10) x 0.84 = 0.1394; scene 2 (0.294 - 0.10) x 0.92 = 0.1785. At k = 3 the smallest clearing effect is below the expected effect in both scenes under both δ: scene 1 0.0935 / 0.1035 < 0.1394, scene 2 0.1323 / 0.1423 < 0.1785. So k = 3 is kept; the rows for k = 4 to 6 are not needed (and are optimistic, see Concern 1).

## The filled values

- `k = 3` (arms table and text).
- The power paragraph with the numbers of `agent_power.md` for the chosen k: pairs 1008 / 432, CI half-width 0.073 / 0.112, smallest clearing effect 0.093 / 0.132 (δ = 0.02) and 0.103 / 0.142 (δ = 0.03), expected effect 0.139 / 0.178.
- Left as the template marks them, once each, so Task 12 Step 2 can grep them: `[the code hashes of the smoke runs' meta.json, filled in Task 12 Step 2]` (under "Pinned module hashes") and `[filled in Task 12 Step 2]` (at the end of "The wrist yes/no weight"). They are the only bracketed texts in the document that are not links or CIs.

## Files changed

Created: `pilot/scripts/agent_power.py`; `docs/capability-agent-predeclaration.md`; `outputs/pilot/agent_power.json`, `outputs/pilot/agent_power.md` (script outputs). No existing file was edited (spec, plan, pinned modules, `agent_stats.py` untouched). Scratch scripts for the checks below are outside the repository, in the scratchpad: `diag_power.py`, `diag_policy.py`, `diag_gates.py`.

## Deviations from the brief and additions (all flagged so they can be stripped)

- Code: none, verbatim. Template: followed; additions are
  - a "States, episodes, steps" section (the units, and the fact that the design's "336 / 144 layouts" are states: transfer_v2 has 112 layouts, transfer_scene2 48, times k = 3);
  - a "Computed" clause per gate next to the design's sentence (the design's sentences for E-1, E-2, E-5 still read "above δ", "plans", "per state"; the clauses give the inclusive / per-episode reading the code implements);
  - the "Observations declared before the runs" section: the four requested (near tie, raised threshold never met, k = 1 runs see a third of the states, yes/no count labelled by the last attempt) plus a fifth (what the agent's time leaves out: GroundHome's 2.0 s, the proactive clarification; ruling R-63 and the Task 10 review note);
  - in the sweep paragraph, the three thresholds behind "insensitive at 10 s and above" (3.5 s against the marked check on two visible candidates, 6.9 s against ObserveView, 14 s against the marked check on candidates not all visible) and the one corner where 10 s differs from 30 s;
  - in the power paragraph: the margin sentence, the residual-wrong sensitivity and the scaling caveat (Concerns 1 to 3);
  - in the yes/no paragraph: "stays 0.5 if neither holds" made explicit, and the consequence of weight 0 (a wrist "no" stops making a placed outcome ambiguous; a wrist "yes" stops counting as identity evidence, `verify.py`).

## Self-review

Gate clauses against the code and the design (all by execution, not by reading only):
- The `THRESHOLDS` block in the document is a verbatim substring copy of `agent_stats.py` (programmatic check: True).
- The five design sentences quoted for E-1 to E-5 are verbatim substrings of spec 9.4 (programmatic check: 5 of 5), the E-3 one with its 2026-10-04 amendment.
- 20 boundary checks of `agent_stats.gates()` on synthetic reports, all as the document states: E-1 lower bound equal to δ passes, just below fails; E-2 share 0.90 passes, 0.899 fails, wrong-action count equal to B1's fails (strict), one fewer passes; E-3 extra time 6.0 s passes, 6.01 fails, questions 1.0 passes, 1.01 fails, proactive max 1 passes, 2 fails; E-4 gap 0.10 passes, 0.101 fails, a bin of n = 19 is ignored, no bin of n >= 20 is not passed; E-5 CI upper end 0 passes, -0.001 fails, equal time fails (strict), lower time passes. E-1 with one scene missing is None (not passed); E-2 to E-5 with one scene failing is False.
- Every backticked metric key in the metrics section exists in `agent_stats.py` (programmatic check).
- Sweep numbers reproduced by running the real `choose_next` on `priors_v1.json` at 3 / 10 / 30 / 100 s: contested target, two visible candidates, views on offer: AskUser 0.2333 vs VerifyMarked 0.2000 vs ObserveView 0.1010 (the question first only at 3 s); unverified, one candidate: VerifyMarked 0.1000, ObserveView 0.1010 (the near tie; view first at 10 s and above, question first at 3 s); contested, not all visible, no view on offer: the question at 3 s and 10 s (0.2333, 0.0700 vs 0.0500), the marked check at 30 s and 100 s (the one corner).
- Raised threshold: the grep over `cap_pilot/agent/` shows evidence kinds physical, agreement and vlm_yesno only; no code builds a human item for a verdict, so identity_weight can reach 0.8 at most and every ActRaised step whose object is placed ends ambiguous; failures stay failures.
- Numbers and their n: 432 pairs in 24 clusters; 1008 and 432 home estimates for 0.266 / 0.294; 1008 / 432 plan evaluations; 336 / 144 states. The two success-given-right-target figures (0.84 / 0.92) have no n in the documents I found (see Concern 4).
- The document says it is frozen only after Task 12 Step 2 (first paragraph, pinned-hash paragraph, yes/no paragraph) and that nothing changes after the first full run starts.
- The earlier [-0.019, 0.193] of the grounding results and this script's [-0.023, 0.201] differ only by the bootstrap size (the grounding script used 500 resamples, this one 2000; reproduced: 500 resamples gives [-0.019, 0.193] exactly); the document says so.

## Concerns

1. The brief's scaling is optimistic for k = 4 to 6 (the decision k = 3 is not affected). `half_k = half x sqrt(n_pairs / pairs)` treats the extra pairs as independent, but extra perturbations add pairs inside the same parents and the CI is a cluster bootstrap by parent. At k = 3 the scaling is exact in parent counts (18 pairs per parent in the exploratory pair and in both scenes' agent runs; scene 2's pair count equals the exploratory pair's). Scratch variance decomposition of the 432 differences: between-parent variance 0.0734, within 0.2447, ICC 0.231, design effect 4.9. With the parents fixed the analytic half-width barely moves with k: scene 2 0.118 / 0.116 / 0.114 / 0.113 for k = 3 to 6 (the table: 0.112 / 0.097 / 0.087 / 0.079), scene 1 0.077 / 0.076 / 0.075 / 0.074 (table 0.073 / 0.064 / 0.057 / 0.052). So raising k would not have bought the power the table suggests; only more parents (layouts) would. At the analytic half-widths k = 3 still passes the brief's rule (0.107 < 0.139 and 0.148 < 0.178 at δ = 0.03). The document says this in words, without the scratch numbers.
2. The k decision rests on the brief's assumption that the agent leaves 10 % of targets wrong. It holds while the residual is below 0.143 (scene 1) and 0.139 (scene 2) at δ = 0.03 (0.155 / 0.150 at δ = 0.02). Stage 1's viewpoint adoption alone leaves 0.139 (scene 1) and 0.095 (scene 2) (0.861 / 0.905 on their own body, `capability-observe-results.md` Section 6, point 6), so scene 1 sits at the edge on views alone (expected effect 0.107 against 0.0935 / 0.1035); the marked check, the question and the proactive clarification are extra. The document states the thresholds and the stage-1 figures (a sentence the controller may strip).
3. The brief's rule is a 50 % criterion (the effect at which the lower bound is expected to equal δ). Normal approximation with se = half-width / 1.96, at the expected effect: the lower bound clears δ with probability 0.89 / 0.83 (scene 1, δ = 0.02 / 0.03) and 0.79 / 0.74 (scene 2), about 0.70 / 0.61 for both scenes if independent, and only if the variance of B2 - B0 equals the exploratory pair's (sd 0.561; B2 against B0 may flip more plans). The document gives the margins (0.046 / 0.036, 0.6 to 1.2 standard errors) and says E-1 can fail with the expected effect present; the probabilities are in this report only.
4. The 0.84 / 0.92 "success given a right target" come from the design (9.6 and the Act prior: "deterministic ceilings") and have no n in the documents I found (`capability-grounding-results.md` has 0.756 / 0.925 for the success of target-right calls of `o_binned_s0` / `x_priv`, a different quantity). Used as given. Also the 0.266 / 0.294 are shares of all working objects' home estimates (target and two neighbours), a proxy for the share of wrong targets; the document says "taken as".
5. Spec wording not aligned: spec 9.4 E-5 still says "median time per state"; the code (and the ledger's R-49 note for E-3 only) uses total time per episode. E-1 "above δ" is inclusive by the section's own "compared inclusively"; E-2 "plans" are episodes. I did not edit the spec (not in my file list); the pre-declaration states the reading. Suggest an "aligned at execution 2026-10-04" note on E-5 in the spec, as E-3 has.
6. E-2 to E-5 can pass with one scene present (re-verified by running `gates()`: E-2 with scene 2 missing is True; a deferred Task 10 note). The document says both scenes are run; Task 12's `agent_runs.json` must list both.
7. The analysis code is not pinned. `PINNED` in `run_agent.py` covers the agent modules only, so the frozen gates are protected by the document's text, not by a hash. Consider adding, in Task 12 Step 2, the sha1[:12] of `cap_pilot/agent_stats.py` (now 68057353a798) and `scripts/analyze_agent.py` (now 0c7990273fd3) to the hashes paragraph (they change if Task 12 edits them).
8. Yes/no rule gaps left as in the brief: nothing is said for zero right cases (the false-"no" rate is undefined); with 5 or more wrong cases and neither condition the weight stays 0.5 (I made this explicit). The label follows ruling R-45 (last attempt's leader landing); the brief's "target not on its own body before acting" is read that way in the document, and the Task 12 Step 2 script already does so.
9. Cosmetic: `agent_power.json` stores the two input paths unnormalised (`.../pilot/scripts/../../outputs/...`), a result of the verbatim code. The document uses plan jargon ("Task 12 Step 2") only because the template's placeholders do.

## Fix round (pre-review)

Controller rulings R-64 and R-65 applied; documents only. `pilot/scripts/agent_power.py` (sha1[:12] 96d0bfaf05b2) and `outputs/pilot/agent_power.{json,md}` (mtime 19:20:32) are untouched; the snapshot label `task-11` is kept and the new one is `task-11-fix1` (it differs from `task-11` by `docs/capability-agent-predeclaration.md` and by the controller's own edit of spec 9.4 E-5, which the snapshot copies).

What changed in `docs/capability-agent-predeclaration.md` (now 106 lines):

1. R-65, three new observations at the end of "Observations declared before the runs", each with its n; the corresponding sentences were moved out of the Power paragraph (which now points to them) so each number has one place:
   - (a) The power table's scaling is optimistic beyond k = 3: one-way decomposition by parent of the 432 differences (24 parents, 18 pairs each; computed outside the repository, and the document says so): between-parent variance 0.0734, within 0.2447, ICC 0.23, design effect about 4.9; with the parents fixed the half-width would be 0.118 / 0.116 / 0.114 / 0.113 (scene 2) and 0.077 / 0.076 / 0.075 / 0.074 (scene 1, 56 parents) for k = 3 to 6, against the table's 0.112 / 0.097 / 0.087 / 0.079 and 0.073 / 0.064 / 0.057 / 0.052; only more layouts would buy power; the k = 3 decision is unaffected (smallest clearing effects at δ = 0.03 become 0.107 and 0.148, below 0.139 and 0.178).
   - (b) The k = 3 decision rests on the 0.10 residual wrong share (holds below 0.143 in scene 1 and 0.139 in scene 2 at δ = 0.03; 0.155 and 0.150 at δ = 0.02; stage 1's views-only arithmetic leaves 0.139 and 0.095 of the 1008 and 432 working objects off their body, so scene 1 is at the edge) and on the success factor (see 2: with the success of target-right calls instead, 837 of 1107 = 0.756 and 406 of 439 = 0.925, the expected effects are 0.126 and 0.179, still above the smallest clearing effects).
   - (c) E-1 has limited power at the expected effect: margins 0.046 / 0.036 (0.6 to 1.2 standard errors); normal approximation: the lower bound clears δ with probability 0.89 / 0.83 (scene 1) and 0.79 / 0.74 (scene 2) at δ = 0.02 / 0.03, about 0.70 / 0.61 in both scenes; "a failed E-1 is read against this power and reported as such; it is not re-run".
2. The n behind 0.84 / 0.92 (new paragraph after the power table, and the expected-effect sentence now names the quantity correctly). Findings:
   - Source: the status paragraph of `docs/superpowers/specs/2026-09-30-grounding-comparison-design.md` ("success on the calls where every estimate is right is 0.84 / 0.92, the deterministic ceiling", from `o_binned_s0` and `x_priv`). So the figure is the success of calls on which the target and both neighbours were right; the agent-v1 design's name for it, "success given target right", is looser, and the document says both.
   - The pilot's documents give the runs' call counts and the failures with every estimate right (`capability-grounding-results.md` Section 4: `o_binned_s0` 1416 calls, 577 failures, 79 with every estimate right; `x_priv` 612, 206, 11) but not the number of calls with every estimate right. Recomputed from the run logs with the matching rule of `grounding_stats.attribute_calls` (it reproduces those six counts exactly): scene 1 427 successes in 506 calls = 0.844; scene 2 139 in 150 = 0.927. The documents print 0.92 for scene 2 (0.927 would round to 0.93; the target-right success is 406 of 439 = 0.9248, which rounds to 0.92). Both recomputed counts are labelled as recomputed in the document; nothing was invented, and the table keeps the rounded 0.84 / 0.92.
   - New finding from this: the success of calls where only the target was right is clearly lower in scene 1 (837 of 1107 = 0.756) than the all-right 0.844, which matters because the agent does not resolve contested neighbours (design 4.6); it enters observation (b) as the second assumption. Scene 2 is the same either way (0.925 vs 0.927).
3. R-64: the first paragraph says the analysis-code hashes are added at freezing, and "Pinned module hashes" says Task 12 Step 2 adds the sha1[:12] of `pilot/cap_pilot/agent_stats.py` and `pilot/scripts/analyze_agent.py` to that paragraph (no third bracketed placeholder was added; the two placeholders remain once each).
4. E-5: the controller amended spec 9.4 E-5 after my first snapshot (19:34: "median total time per episode lower (aligned at execution 2026-10-04: per episode, total time including the executor's seconds, B2 restricted to the k values of the fixed-order run)"). My programmatic verbatim check then failed for E-5; the document now quotes the amended sentence verbatim and the "design's per state is the episode" aside was dropped. All five design sentences are verbatim again (5 of 5).

Checks re-run after the edits: the `THRESHOLDS` block is still a verbatim substring copy of `agent_stats.py`; the two placeholders occur once each and are the only bracketed texts besides the link and the CIs; `agent_stats.py`, `analyze_agent.py`, `run_agent.py`, the observe and grounding results and the grounding design are unchanged since `task-11` (diffed against the snapshot), so the earlier 20 boundary checks of `gates()` and the sweep reproduction still stand.

Concerns that remain or are new:
- The decomposition numbers in observation (a) come from a scratch computation outside the repository (the instruction was documents only); the document labels them so, and the method (one-way random-effects decomposition of the 432 differences by parent; analytic half-width = 1.96 x sqrt((between + within / pairs per parent) / parents)) is stated well enough to repeat. If the controller wants them reproducible from the repository, a short script would be needed (not created: no extra modules).
- Spec 9.5 still lists the ask cost at 10, 30 and 100 s; the 3 s point (ruling R-18) is in the plan, the chain and the pre-declaration but not in the spec text. Not edited; for the controller to align.
- The 0.927 against the printed 0.92 (item 2) is a small discrepancy in the earlier documents, not in this one; the table keeps 0.84 / 0.92 as the brief fixes them (using 0.844 / 0.927 changes the expected effects to 0.140 / 0.180).
