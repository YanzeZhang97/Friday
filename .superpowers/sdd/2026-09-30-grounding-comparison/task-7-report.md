# Task 7 report (stage 2 not run: Steps 1-5, 8, 9, 10)

Status: DONE_WITH_CONCERNS (non-blocking for this task; concern 1 matters if an exploratory stage 2 is run).

Executed under the controller's gate ruling: C-1 fails for the primary and every exploratory condition, so Steps 6 and 7 (the four runs, the loop report) were skipped. No file under `outputs/pilot/` was created or modified (checked: no `x_text*`, `x_point*`, `o_text*`, `o_point*` or `grounding_loop_report*`; listings of the runs the smoke read are unchanged).

## What was implemented

- **Step 1-4, loop statistics.** The brief's two tests (`test_loop_verdict_rules`, `test_paired_success_all_calls`) appended verbatim to `pilot/tests/test_grounding_stats.py`, and the brief's `paired_success_all`, `loop_report`, `loop_verdict` and `render_loop_markdown` appended verbatim to `pilot/cap_pilot/grounding_stats.py`. Both checked byte for byte against the brief's code blocks (scratchpad `t7_cmp_brief.py`: "tests appended verbatim at end: True", "code appended verbatim at end: True").
- **Added tests (not in the brief), three.** The brief's two tests leave `loop_report`, `render_loop_markdown`, the join, the bootstrap clustering and the verdict's bounds unprotected (mutation evidence below). Added:
  - `test_loop_report_pairs_the_two_runs_and_renders(tmp_path)`. Two synthetic run directories (calls, perception, learning) with hand-derived expectations: the paired difference point minus text on the 5 shared calls (a point-only post-preparation call is not paired), per object, both runs' attribution (a target-off and a neighbour-off failure), identity and no-contact rates, truth k (a gross raw estimate excluded), the verdict, and the rendered heading, paired line with its parent-cluster CI, per-object rows, both attribution lines and the C-4 line.
  - `test_paired_success_all_uses_shared_calls_and_parent_clusters`. A call in each run only is left out; the CI is `[0.5, 0.5]` because every parent's own mean difference is 0.5; no shared call gives the empty result.
  - `test_loop_verdict_bounds`. A CI lower bound of exactly 0 is not above 0; no paired call fails closed; a text run without failures gives share 0 without an error.
- **Step 5, `pilot/scripts/analyze_grounding_loop.py`**, identical to the brief's code block (`cmp`).
- **Step 8, `docs/capability-grounding-results.md`.**
  - Wording edits (a) to (f) to Sections 1 to 4, each applied as an exact single-occurrence replacement:
    - (a) the summary form now says "creates it in scene 1 (0 to 258) and enlarges it in scene 2 (16 to 21)" in the point 2 heading, the answer paragraph and the gate paragraph; the gate paragraph also gives 258 to 142 and 21 to 21.
    - (b) the answer paragraph is qualified: partly pixels and partly language in scene 1 and pooled (279 to 163, 42% removed, derived), while scene 2's semantic confusion is entirely language (21 to 21). The gate paragraph's closing sentence has the same qualification.
    - (c) point 3's scene-2 list is exhaustive for the confusable prompts: butter on the orange juice 0 to 2 and alphabet soup on the milk 1 to 0 were added. The verify script asserts that no other wrong-body pair exists in scene 2 under P_whole or P2x_whole.
    - (d) "about a third" in scene 1: the whole fall comes from the cheese pair (48 to 11, 37 fewer), while the other scene-1 pairs together rise from 34 to 44 (net fall 27). This is said in point 3, the answer paragraph and the gate paragraph. Point 3 also gains the third scene-1 pair ("tomato sauce" on the cream cheese box, 2 to 3) so that 34 can be read off the list.
    - (e) Section 1 item 6 now says "scene 2's milk".
    - (f) Point 1 now ends with the P_whole figure. The 2x duplicates figures moved to point 3: 0.149 to 0.098 in scene 1 and 0.160 to 0.174 in scene 2, plus the P2x_strict values.
  - One small edit beyond (a) to (f), in the header: "Sections 2 to 4" became "Sections 2 to 6" in the sentence on where the numbers come from, and the sentence "Section 7 names the source of each number it adds" was added.
  - Sections 5 to 7 appended:
    - **5:** stage 2 not run; the C-1 outcome clause by clause per condition; which clauses each condition fails; the four runs that would have been made (table); the ready code (`run_online.py --grounding`, `analyze_grounding_loop.py`), with a note on what pairing by call does; the exploratory offer, with P2x as the best candidate by own-body share and the decision left undecided.
    - **6:** eight numbered points: removed, created, the 2x comparison per scene and pair, geometry and amodal tables, the detector, the projection, the capability table, the pre-declaration.
    - **7:** fourteen items. These cover the gate and states, the server flags against ASPIRE's actual flags, the primary choice, the pre-declaration timing, sequential scenes, the reseed, the distance AUC, C-2 pooling, fail-closed, the `attribute_calls` and contact-flag gaps, the 2026-09-30 method, one layout set per scene, Molmo concurrency and the MuJoCo renders.
  - The document is still plain ASCII.
- **Step 9.**
  - `docs/capability-transfer-pilot.md` line 3: the follow-up clause was appended verbatim, before "Original status line:". No other line changed (checked with `cmp`).
  - Memory `capability-pilot-harness.md`: new section "## Grounding comparison (regime G, 2026-10-01)". It covers the documents, the code, the measurement command and flags, the output directories, the report command, `run_online.py --grounding <name>` with the seven names, `analyze_grounding_loop.py` usage, the gate outcome in one line and that stage 2 was not run.
  - Memory `bias2-identity-errors.md`: one bullet before `**Why:**`. It gives the scene-wide wrong-body rates T / P_whole / P2x per scene, the own-body shares, the ketchup finding, the no-body cost of `largest`, the C-1 to C-3 outcomes, the truth-k changes (milk, orange juice, scene-1 tomato sauce) and the projection in one line.
  - Ledger: box 7 ticked, a log line, and deferred minors.
- **Step 10.** Both suites run (results below and in the ledger).

## TDD evidence

- **RED:** `pilot/run.sh pytest tests/test_grounding_stats.py -q -k "loop or paired_success_all"` gave 2 failed and 14 deselected: `ImportError: cannot import name 'loop_verdict'` and `... 'paired_success_all' from 'cap_pilot.grounding_stats'`.
- **GREEN:** after the brief's code, `pilot/run.sh pytest tests/test_grounding_stats.py -q` gave 16 passed. The brief's expectation of "7 passed" predates the 14 existing tests. With the 3 added tests it gives 19 passed.
- **Mutation check.** Scratchpad `t7_mutate.py` mutates a scratch copy of `grounding_stats.py` and runs the test file against it; the repository was not touched. There were 21 mutants:
  - swapped text and point runs;
  - the point attribution, the identity or the k truth read from the text run;
  - left and outer joins;
  - call-level clustering;
  - `>= 0` for "above 0";
  - the None guard removed, and the n_fail guard removed;
  - render dropping the per-object rows, naming the point run twice, swapping the success rates, printing the point attribution as text, or printing the wrong verdict;
  - `n_calls` from the point run;
  - text minus point;
  - the share without neighbour failures;
  - strict `<`;
  - `by_obj` not by object;
  - identity and no-contact swapped.

  With all 19 tests, 21 of 21 were killed. With only the brief's tests (the 16 without the three added), 18 of 21 survived; only text-minus-point, share-without-neighbours and strict `<` were killed.
- **Script smoke on real logs** (read-only, output to the scratchpad): `pilot/run.sh python scripts/analyze_grounding_loop.py --pairs scene2:x_none:x_priv,scene1:o_none_s0:o_binned_s0 --out <scratchpad>/t7_loop_smoke`.
  - Exit 0 in 2 s, empty stderr, and the input directories' listings are unchanged.
  - The attribution reproduces the report's projection inputs exactly: x_priv 612 / 206 / 173 / 22 / 11 at 0.925, and o_binned_s0 1416 / 577 / 307 / 191 / 79 at 0.756.
  - The JSON carries `verdict` per scene.
- **Full suites** (Step 10): see the end of this report.

## Where the new document text came from (`outputs/pilot/grounding_report.json`, read-only)

| text | JSON fields |
| --- | --- |
| Section 5 clause values | `verdicts["C-1"].detail` (P_whole) and `verdicts_exploratory[cond].detail` (`scene/obj` value and `ok`, `scene/all.wrong_body`); bars 0.5 x `rates[scene][obj].T.wrong_body.point`; which clauses fail per condition from the `ok` flags |
| own-body shares (P2x 0.856 / 0.714, T 0.706 / 0.734, P_whole 0.493 / 0.773; lowest and highest of the six) | derived: diagonal of `confusion[scene][cond]` over its total |
| Section 6 point 1, the edits (a), (c), (d) | `confusion[scene][T, P_whole, P2x_whole][obj][landing]`; `rates[scene][obj][cond].wrong_body.point`; `scene_wrong_rate[scene][cond]` |
| point 2 (ketchup alone exceeds the bars) | `confusion[scene][cond].tomato_sauce_1.ketchup_1` for the six point conditions (minimum 128 and 21); bar counts derived (35.5 and 15.5 estimates) |
| point 3 shares (33%, 31%, 45%, 42%) | derived from the confusion sums (82 to 55, 26 to 18, 258 to 142, 279 to 163) |
| point 4 | `truth_k[scene][cond][obj].{k_median, n}`; no-body counts as sums of `confusion[...]["<nowhere>"]` |
| point 5 | `detector[scene].{auc_outside, n}`, `verdicts["C-3"]`; 0.71 to 0.78 is the design's (as in Section 4) |
| point 6 | `projection[run][cond]` and `.now` |
| (e), Section 7 item 8 | `rates[scene][obj][T, P_whole].median_err` (1.126 and 1.986 mm); `scene_median_err.scene1` (11.0, 2.0 mm) |
| (f) | `duplicates[scene][cond].rate` |
| Section 7 item 12 | `pairs.scene2.alphabet_soup_1.P_whole` (-0.542 [-0.792, -0.239]) |

Checks: `t7_verify_numbers.py` makes 159 assertions plus the per-condition clause checks, and passes. `t7_doc_numbers.py` lists every numeric token in the added or changed lines. Each is either asserted or has a named source; the rest are list numbers, "scene-1" and "stage-2" hyphens, the unchanged header dates, and "18 to 33", which is asserted.

Numbers that are not from the JSON, with their sources:

- Section 7 item 2: ASPIRE's flags from `ASPIRE/aspire/sim/scripts/common/start_perception_servers.sh`, which sets `--max-num-batched-tokens 36864 --dtype bfloat16 --limit-mm-per-prompt '{"image": 2}'` and nothing else that sizes the server. The pilot's flags are those in Section 1.
- Section 7 item 10: table contacts from the runs' `calls.jsonl` and `learning.jsonl`. `o_binned_s0` has 3 of 1173 learning rows, all with `truth_body` `[cream_cheese_1_main, living_room_table_col]` for a cheese grasp and `intended_object` False; today's `harness.intended_object` would return True for them. `x_priv` has 2 of 495.
- Section 5: the Task 6 smoke run (ledger).

## Files changed

- `pilot/cap_pilot/grounding_stats.py`: 4 functions appended (48 lines), verbatim from the brief.
- `pilot/tests/test_grounding_stats.py`: 2 brief tests and 3 added tests with their helpers (116 lines appended).
- `pilot/scripts/analyze_grounding_loop.py`: new, verbatim from the brief (29 lines).
- `docs/capability-grounding-results.md`: header (2 sentences), Section 1 item 6, Section 2 points 1 to 3 and the answer paragraph, the Section 4 gate paragraph; Sections 5 to 7 appended (314 to 381 lines).
- `docs/capability-transfer-pilot.md`: line 3.
- Memory: `capability-pilot-harness.md` (new section) and `bias2-identity-errors.md` (one bullet).
- `.superpowers/sdd/2026-09-30-grounding-comparison/progress.md`: tick, log line, deferred minors.
- This report.

Backups of every edited file before Task 7 are in the scratchpad (`t7_*.before.*`).

## Concerns

1. **Pairing by call drops the calls that only one run made.** This is the brief's code, unchanged, and it matters for any exploratory stage 2. A plan's later call exists only when its earlier call succeeded (`harness.py`: `if not rec.success: ... break`), so post-preparation calls are compared only where both runs' preparations succeeded, and the better run's extra second calls are dropped. Measured on the smoke:
   - scene 2 pairs 580 of 583 / 612 calls;
   - scene 1 pairs 1148 of 1153 / 1416, with 268 second calls existing only in `o_binned_s0`.

   The pre-declared C-4 ("paired success difference ... by call") inherits this. A pairing by plan (`plans.jsonl` `success` by `(layout_id, k, plan)`) would avoid it. Section 5 of the document states the property; the decision is the controller's or the user's.
2. **C-4's share reads `attribute_calls`' "off its body".** It counts a target or neighbour on a wrong body, on no body, or with a failed estimate, not strictly "on the wrong body" as the pre-declaration words it. This is stricter: moves to no body do not count as improvement. It is consistent with the projection, and should be disclosed if stage 2 is run.
3. **What the "known gaps" were.** The brief names them as "table-only contacts, fixtures" without saying what they are. From the sub-project A ledger (Final minor 8) and `harness.intended_object` ("fixtures such as the table ignored"), the gaps are in the contact-side identity measure, not in `attribute_calls`'s landing test, which uses every body in `pre_poses`, the basket included. Section 7 item 10 says so, with measured counts. A's minor 8 describes `o_binned_s0`'s 3 rows as "only contact is the table"; the logs show the cheese and the table, flagged by an earlier version of the flag.
4. **"ASPIRE's 36864-token context"** in Section 1 and the design is ASPIRE's `--max-num-batched-tokens`; ASPIRE does not set `--max-model-len`. Section 7 item 2 states the flags exactly. Section 1 and the design were not edited.
5. **The memory index.** `MEMORY.md` does not list `bias2-identity-errors.md`, and its harness entry's description does not mention regime G. Not changed, since that is outside the brief.

## Deferred minors

All are recorded in the ledger:

- `loop_report` does not produce the plan's `wrong_body_failure_share` (the Interfaces line). The shares are in `loop_verdict`'s `share_text` and `share_point`, which the script stores under `verdict`.
- `loop_verdict`'s halving test has no EPS slack, unlike `verdicts()`.
- The loop markdown heading gives the text run's call count only; the paired n and the point run's count are in the JSON only.
- The verdict is printed as a Python dict repr, and NaN rates are dumped as `NaN`.
- Concerns 1 to 5 above.

## Full suites (Step 10)

- **Pure suite:** `cd Friday && pilot/run.sh pytest tests -q` gave **144 passed, 47 skipped, 5 warnings** in 23.8 s. That is 139 before plus the 5 new tests (2 from the brief, 3 added). The warnings are the 5 third-party robosuite and pyroki DeprecationWarnings of the baseline.
- **Slow suite.** I checked first-hand that Molmo 8122 answered 200 on `/v1/models`, that SAM3 8114 was alive (`/health` 404), that GPU 1 was idle apart from the SAM3 server (5.75 GB, 0% utilisation), and that no measurement, run or pytest process was running. Then `PILOT_SLOW=1 PILOT_GPU=1 pilot/run.sh pytest tests -q -k "grounding or harness"` gave **59 passed, 132 deselected, 0 skipped, 33 warnings** in 127.3 s, exit 0. The warnings are scipy's "Gimbal lock detected" UserWarnings raised inside `Scene()` construction, plus third-party torch/LIBERO warnings. The log is in the scratchpad at `t7_slow_suite.log`.

## Fix round 1 (review: two Important findings, seven minors)

No code or test was touched, so the stats tests were not re-run. Every number written in this round is asserted against `grounding_report.json` (read-only) by scratchpad `t7_verify_fix1.py`: 58 checks, all passing, plus a check that the top-score rule's tall-object medians exceed the largest rule's at 1x and at 2x. A numeric-token scan of the changed lines finds nothing unverified except the model name "Molmo2-8B" and the existing flag values of Section 7 item 2. The document is still plain ASCII. The check caught one slip in my plan: scene 1's largest projected rise is 0.015, not 0.014. The text quotes the range 0.593 to 0.607 instead of a rise.

**Important 1: geometry generalised from P_whole to all pointing.**
- Section 6, point 4 is rewritten as "What pointing does to geometry depends on the mask rule", with four sub-points:
  - **Largest mask:** P_whole's truth-k statements as before, plus P2x_whole's cartons (orange juice 0.110, milk 0.146). A text-learned carton k is too large under the largest rule.
  - **Top score:** the cartons' truth k rises (orange juice 0.122 to 0.251 under P and 0.254 under P2x; milk 0.245 to 0.346 and 0.292), so a text-learned k is too small. The tall objects' median error grows (ketchup 6.5 to 9.2 and 8.6 mm, orange juice 7.9 to 13.0 and 12.4, milk 11.7 to 14.5 and 15.7).
  - **Strict variants:** the ketchup's k goes from 0.150 to 0.229 and 0.233.
  - **No-body cost:** see Minor 3.
- Point 8's heading is now "in hindsight `largest` was the wrong primary for identity, but the top-score rule is worse for geometry on the tall objects". Its body weighs Section 3's conclusion: neither SAM3 mask rule is both whole and bounded, so the choice was a trade between identity and geometry that the pre-declared criteria saw only part of.
- Section 5's candidate sentence gains P2x's carton k (orange juice 0.254, milk 0.292) and its tall-object errors.
- The bias2 memory bullet now says "Geometry depends on the mask rule", with both sides.

**Important 2: "it harms where a semantically related object is in view".**
- Section 6, point 7 now gives the look-alike prompts with their paired differences (-0.190, -0.542, -0.444, all CIs below 0).
- For "tomato sauce" it gives the per-scene numbers: scene 1 0.211 to 0.783; scene 2 0.646 to 0.521 (-0.125 [-0.417, +0.115]), with the ketchup pair growing from 16 to 21.
- It drops the general rule, citing Section 7 item 12: these data do not support a general rule about semantically related objects. It concludes with a grounding entry per prompt and scene.

**Minors.**
1. Point 6's heading is now "The projection rises in scene 2 and hardly moves in scene 1". In the memory bullet, "0.593 flat" is replaced by 0.593 to 0.607 (0.599 and 0.607 only under P2x_whole and P2x_strict).
2. Point 2: without the ketchup landings, P_whole's scene-1 rate would be 0.083 (84 of 1008, derived), because the other confusions fall (213 to 84). "On its own it" became "On its own, the ketchup confusion".
3. The largest rule's own no-body cost is stated as P to P_whole: 63 to 169 in scene 1 and 23 to 51 in scene 2, against T's 55 and 16; the cheese 12 to 70, against T's 9. This is in point 4 and in the memory bullet.
4. Point 3's heading is qualified by scene.
5. Section 5 now says "the identity-error rate among contacts and the no-contact rate". It also adds that the share clause counts off-body failures (wrong body, no body or failed estimate), and that C-4 is per scene, with no combined verdict.
6. Memory bullet: the 2x ketchup counts are labelled, P2x_whole 142 and 21 and P2x 128 and 25. Line 19 now says the point path was installed on 2026-09-30 and measured on 2026-10-01, and that every real-perception closed-loop run used the text prompt. Line 23 now says the analysis lives in `pilot/cap_pilot/grounding_stats.py`.
7. Ledger: one Log line correcting this report, and the two wrong deferred-minor entries marked withdrawn.

**Corrections to this report's earlier claims.**
- **Status line.** The `docs/capability-transfer-pilot.md` clause is the controller's dispatch wording ("offline on the pilot states"), which rewords the brief's "offline and in the loop". It is not the brief's text verbatim.
- **Concern 5 was wrong.** `MEMORY.md` does index `bias2-identity-errors.md`; the copy in my context was older.
- **Concern 4 was wrong.** 36864 is Molmo2-8B's `max_position_embeddings` (`text_config` in the HF snapshot's `config.json`). ASPIRE sets no `--max-model-len`, so its vLLM context is 36864 tokens and Section 1's statement stands. Section 7 item 2 now says so.

**Files changed in this round:**
- `docs/capability-grounding-results.md`: Section 5's analysis bullet and candidate sentence; Section 6 points 2, 3, 4, 6, 7 and 8; Section 7 item 2.
- Memory `bias2-identity-errors.md`: lines 19, 20 and 23.
- The ledger.
- This report.
