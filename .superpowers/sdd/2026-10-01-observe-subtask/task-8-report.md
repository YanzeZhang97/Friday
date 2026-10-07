# Task 8 report: results document and records

STATUS: DONE_WITH_CONCERNS (the document is complete and every number in it is checked; the concerns below are minor and informational)

## Files

- Created: `docs/capability-observe-results.md` (58069 bytes).
- Changed: `docs/capability-transfer-pilot.md`, line 3 only. The status sentence's clause ending "...in the scene-2 closed loop ([results](capability-grounding-results.md), 2026-10-01)" now continues "; and the observe subtask's offline stage 1, viewpoint changes against grounding doubts ([results](capability-observe-results.md), 2026-10-02)". A diff against a copy taken before the edit shows only line 3 changed.
- Not touched, as instructed: the memory files, the ledger, everything under `outputs/`. Brief Step 2's memory and ledger parts are left to the controller.
- Scratch only, outside the repo: the generator and checker scripts in the session scratchpad `gen/` (`derived.py`, `tables.py`, `template.md`, `render.py`, `check.py`), and the analysis rerun `observe_report_rerun.{json,md}`.

## Sections of the results document

- Opening: what was run, the links, where the code, data and report live, and where each number comes from.
- **1. What was run:**
  - states, layouts and parents, rows, invalid states, observed objects (triggered and control), view records (11 and 7), real and hypothetical renders;
  - Molmo, SAM3 text and SAM3 point calls, states by number of observed objects, wall clock and time per state;
  - Molmo answer kinds, latency and per-view grounding wall time;
  - servers and flags, the 13 hashes, the analysis code's status and rerun, definitions;
  - seven rulings and deviations: the smoke, the two rule changes before the freeze, one process and non-reproducible Molmo, the control sample, the hypothetical-frame wording, the adopted centre, and what happened during the runs.
- **2. Trigger:** home landings under H, T and P2x (own-body share with CI, then counts by kind); the trigger tables per scene (7 rules, rate, recall and false alarm with CIs); the per-prompt table with derived off-body doubts and false alarms; six reading points.
- **3. Resolution:**
  - per scene, the primary rule by kind (all, look-alike or no body, look-alike, no body, semantic, own body, control): n, resolved, precision with CI, derived wrong count, first view with CI, views used and their mean; and adopting views with agreed-with, overall and for W-fired doubts;
  - where the wrong resolutions come from, and what replacing the doubts' home estimates by their adopted ones would give (derived);
  - the variants table (family only, S only, 2 cm, 4 cm) with five points; the per-prompt table; the cost projection table.
- **4. Reachability and the value of availability:**
  - per-view reachability (IK ok, free given IK, available, truth collisions, derived no-IK and IK-not-free counts) and per-view "what the available views see" (own body, agrees, Molmo none, adoptions);
  - the tier table, colliding pairs, the band and crowding tables, the value-of-availability table with its caveats, five reading points.
- **5. Verdicts:** the clause-by-clause table (bar, scene 1, scene 2, pass or fail), then the expected outcomes against what happened.
- **6. Reading:** eight numbered points: the trigger's catches, misses and false alarms; the false alarms' cost; H against T and P2x; the one-move claim and what needs more; the precision limit and shared errors (semantic, own-body turned wrong, agentview-side views); the derived own-body share after observation; what the scene takes away and what availability would add; the cost of an observation.
- **7. Limitations and deviations:** 16 items: no motion; hypothetical frames; roll; planning state and placeholder; the adoption rule's weaknesses; the per-check split; one layout set; Molmo non-reproducibility; Molmo flags; smoke and amendments; the control sample without off-body estimates; report quantity definitions; single-view centres; renders; the unhashed analysis code; nothing else met.

## Numbers I computed myself (all marked "derived" in the document unless they come from the logs, meta.json or the rows)

**From the logs, meta.json and the rows** (Section 1; read-only passes over `observe.jsonl` and the logs):
- Wall times 7682 s and 19658 s: differences of the chain log's times (22:51:13 to 00:59:15, 00:59:15 to 06:26:53). Per state 53.3 and 58.5 s: wall time over 144 and 336.
- Log state-line sums:
  - Molmo 3775 and 9665;
  - SAM3 text 3775 and 9665;
  - SAM3 point 712 and 1645;
  - states with 1, 2 or 3 observed objects: 27 / 69 / 48 and 34 / 193 / 109.
- Observed objects per state 2.15 and 2.22 (309 / 144, 747 / 336).
- Identity check: 6 x 144 + 2911 = 3775 and 6 x 336 + 7649 = 9665.
- From the rows:
  - layouts and parents, 48 / 24 and 112 / 56;
  - Molmo answer kinds: home 725 / 139 of 864 and 1686 / 330 of 2016; views 2436 / 475 of 2911 and 6133 / 1516 of 7649;
  - available and hypothetical renders, 2689 / 222 and 7173 / 476. They equal the sum of `available.point x n` over views in the JSON.
- Re-verified from the rows, matching the controller's verified facts: 432 / 1008 rows, 0 invalid, every row with home / conditions / trigger / observe, 279 + 30 and 685 + 62 observed, 187 x 11 + 122 x 7 and 605 x 11 + 142 x 7 records, 0 Molmo error or garbled, 0 home cameras without an instance.

**From JSON fields (rate times its n, sums, differences):**
- Trigger:
  - off-body caught 277 of 279 (2 missed) and 66 of 66;
  - cream cheese box 21 of 23;
  - the 2 misses are cream cheese boxes on no body (the per-prompt recall, and home no body 64 against no-body doubts 62);
  - per-prompt off-body doubts (`recall x n_off_body`) and false alarms (doubts minus that): scene 1 101 / 215, 21 / 48, 155 / 145; scene 2 32 / 14, 2 / 41, 0 / 1, 5 / 75, 0 / 33, 0 / 29, 27 / 20;
  - 178 of 213 false alarms from ketchup, butter, milk and orange juice;
  - W or X3 catches 61 of 66 in scene 2 (0.924 x 66), so D adds 5;
  - W or X3 recall equals the primary's exactly in scene 1.
- Wrong resolutions, `n - round(precision x n)` per block:
  - scene 1: 138 / 33 / 22 / 11 / 66 / 39 / 0 (all, look-alike or no body, look-alike, no body, semantic, own, control);
  - scene 2: 41 / 13 / 8 / 5 / 14 / 14 / 0;
  - per prompt 53 / 0 / 85 and 8 / 9 / 0 / 0 / 0 / 0 / 24;
  - checked: the by-kind sums equal `value_of_availability.n_bad` (138 and 41).
- At least 13 of scene 2's 15 semantic doubts are "tomato sauce" on the ketchup (15 minus butter's 2 off-body).
- Own-body share with the adopted estimate in place of each doubt's home estimate:
  - 868 / 1008 = 0.861 (729 - 408 + 547) and 391 / 432 = 0.905 (366 - 213 + 238);
  - 178 and 39 fixed (547 - 369, 238 - 199), 39 and 14 broken.
- Adoptions:
  - A-S plus A-S2: 664 of 685 and 261 of 279;
  - A-C plus A-C2: 21 and 12;
  - the S-only variant turns 1 of 62 controls wrong (0.984 x 62);
  - the S-only all-doubts loss is 0.0058 and 0.0072 ("at most 0.007").
- 143 scene-2 doubts (ketchup 80, milk 33, orange juice 29, cream cheese box 1) all end on their own body.
- Non-semantic precision 478 / 550 = 0.869 and 237 / 264 = 0.898; scene 1's semantic doubts on their own body 69 of 135.
- Cost:
  - doubts per state 2.04 and 1.94 (685 / 336, 279 / 144);
  - projected 5.4 and 5.3 s per state (doubts x the projection / states);
  - false alarms' share of the views 0.60 and 0.71 (473 / 789 and 238 / 333, from the views-used distributions);
  - 2.29 s per view (wall time + 0.5); the false alarms' 3.2 and 3.8 s per state (their views x 2.29 / states).
- D-1's bar at the same recall allows at most 126 and 106 false alarms (floor(0.40 x 1008) - 277 = 403 - 277; floor(0.40 x 432) - 66 = 172 - 66).
- Reachability:
  - per view, unavailable = n - available x n; no IK = n - ik_ok x n; IK ok but not free = the difference;
  - scene 1: 464 no IK and 12 not free (8 A-C, 2 S180, 2 C180);
  - scene 2: all 222 no IK;
  - S tier unavailable 439 and 221; C tier available 3414 and 1300;
  - C-tier truth collisions 13 (0.01 x 1300; A-C 4, C180 7, C0 2);
  - value of availability, still wrong: 22 and 7 (resolves minus rightly).

## Tests

- `pilot/run.sh pytest tests -q`: 218 passed, 51 skipped, 5 warnings (38.4 s).
- `PILOT_SLOW=1 pilot/run.sh pytest tests/test_observe.py -q`: 8 passed, 7 warnings (12.4 s).

## Snapshot

`bash .superpowers/sdd/2026-10-01-observe-subtask/snap.sh task8` wrote `/data/home/yanzezhang/Documents/RoboticAgent/Friday/.superpowers/sdd/2026-10-01-observe-subtask/snapshots/task8`. `diff -rq` against `snapshots/task6fix` shows only `docs/capability-observe-results.md` (new) and `docs/capability-transfer-pilot.md` (line 3), so no code changed since the last code snapshot.

## Self-review

- **Tables were generated, not typed.** Every table of the document is built by a script (`tables.py`) directly from `observe_report.json`, `derived.json` (computed from the JSON, with assertions that the derived counts are whole and sum to the JSON's own totals), the logs, `meta.json` and the rows. The prose was written around them.
- **Every number was checked.** A checker pulled every numeric token out of the document (2148 tokens, code spans and file links excluded) and looked each up in four sources: the JSON's values (formatted to 0 to 3 decimals), the derived values, the logs, meta and rows counts, and the pre-declared or design constants. 11 tokens matched none of them. Each is a derived value I re-computed separately: 7682, 19658, 864, 2016, 478, 237, 126, 106, 403, 172 and 0.007.
- **Spot checks against the JSON:**
  - the D-1 to D-4 details;
  - the trigger rows of both scenes;
  - the resolution blocks;
  - per-view availability, collisions and own-body rates;
  - the value of availability;
  - the cost block.
  - All 120 blocks with a resolved fraction in the report are 1.0, which supports "no doubt unresolved".
- **The report reproduces.** The analysis rerun into the scratchpad reproduces `observe_report.json` and `.md` byte for byte (10 s). meta.json's 13 hashes equal the current files in both scenes (sha1[:12], recomputed).
- **Claims were checked against the tables, and these were corrected while writing:**
  - the CI-overlap sentence: T's CI does not overlap H's or P2x's in scene 2;
  - the A views' own-body range: A-C is 0.683;
  - scene 2's S0 does not follow scene 1's pattern;
  - the colliding pairs: the report lists only the five most frequent per view, so no "all 13 with the ketchup or the orange juice";
  - "false alarms on rarely-wrong prompts" holds for scene 2 only;
  - the close tier matters for scene 2's look-alikes (0.745 to 0.686 without it);
  - the misses' mechanism: X is False when a camera has no estimate;
  - the own-body doubts turned wrong are described without asserting how;
  - the pose-twin rule is stated as part of the pre-declared rule, not as disclosed in it as smoke-motivated.
- **Rulings' wording used:** "arm at home, no fingers in the frame"; "resolved" = the views agreed, correctness = the adopted estimate's landing; the adopted centre is the mean of the pair; Molmo not bit-reproducible (3 of 33); the smoke outputs and both amendments before the freeze; the four report caveats (`by_band` record-weighted, the time projection, `views_used` against `views_used_mean`, agreed-with labelling).

## Concerns

1. **A headline number that is not in the report.** Section 3 and Reading point 6 give a derived own-body share with the adopted estimates in place of the doubts' home estimates: 0.861 in scene 1 and 0.905 in scene 2, against H's 0.723 and 0.847. It is arithmetic on JSON fields, labelled as derived and as not a closed loop, with the caveat that the adopted estimate is only a planar centre. If you put headline numbers in memory, this one is new and should keep that label.
2. **A label mismatch in the report.** The report markdown calls `cost.molmo_wall_mean_s` "Molmo wall time per view". In the code it is the hybrid grounder's whole per-camera wall time (SAM3 text call, Molmo and any point-prompt call; `grounding.py` `ground_camera`, timing). The document uses the code's meaning. The time projection is unaffected.
3. **Two start times for the chain.** The ledger has the chain's second launch at 22:51:21, while `observe_chain.log` says "start 22:51:13". The document cites the chain log, and `meta.json`'s process start of 22:51:24.
4. **Snapshot label.** The brief's Step 4 gives a snapshot message, but `snap.sh` takes only a label; I used `task8` as you instructed.

## Fix round 1

STATUS: DONE. Only `docs/capability-observe-results.md` changed in the repo (now 62114 bytes). The changes went into the generator's template and table code in the scratchpad, and the document was re-rendered from them. The reviewer's items, in order (section, old -> new):

1. **False alarms as a base-rate effect** (S2 point 6, S6 point 1).
   - The per-prompt table gains a column "false-alarm rate (derived)": false alarms over the prompt's own-body home estimates (objects minus off-body). The table's intro defines it.
   - S2 point 6: "In scene 2 the false alarms concentrate on the prompts that are rarely wrong" -> "the false-alarm rate is highest on the prompts with the most off-body estimates".
     - It lists all ten rates: scene 2 0.952, 0.875, 0.788, 0.773, 0.550, 0.302, 0.042; scene 1 0.915, 0.801, 0.153.
     - New sentence: the four rarely-wrong prompts give 178 of 213 false alarms "because they hold 305 of its 366 own-body estimates. Their rate, 0.584, is the scene's 0.582 (derived): a base-rate effect, not a concentration".
   - S6 point 1: the "concentrate" sentence is removed, and a new "Per prompt" bullet carries the same numbers.
   - Verified: the rates are recomputed from `trigger.per_prompt` (n, n_off_body, recall) and `resolution.primary.per_prompt[p].n`. The per-prompt own-body counts sum to `trigger.primary.false_alarm.n` (729, 366), and the false alarms sum to 408 and 213, which reproduces the JSON's false-alarm rates (0.5597, 0.582). The four prompts give 305 own-body estimates (0.833 of 366) and 178 false alarms (0.836 of 213), a rate of 0.5836.
2. **S0 / C0 compared on the wrong population** (S4 point 5, S6 point 5, S7 item 5).
   - S4 point 5: "right less often than those of the same tier's A views (...)" -> four bullets:
     - the within-view contrast (S0 agrees 0.949, right 0.582; C0 0.962, 0.623);
     - the population: only the 605 / 187 objects with two or more candidates, as for S180 / C180. On it S180 is right 0.722 and C180 0.608, so S0 is lower and C0 about equal. For single-candidate objects A-S2 and A-C2 are the S0 / C0 poses, hence no A-view comparison;
     - "S0 and C0 adopt no doubt";
     - scene 2: S0 0.821 against S180 0.717, C0 0.797 against C180 0.663.
     - The Ctop bullet's lead is bolded for consistency.
   - S6 point 5: "The agentview-side views ... right less often than the A views of their tier" -> "Agreement is not correctness view by view either", with the S0 / C0 against S180 / C180 numbers and the adopting-count note.
   - S7 item 5: "is not independent evidence; the agentview-side views agree most and are right less often" -> "need not be independent evidence (an interpretation). View by view, agreeing and being right differ: ... S0 ... 0.949 ... 0.582".
   - Verified: the values are `reachability.per_view.{S0,C0,S180,C180}.own_when_available` / `agrees_when_available` and `per_view.n` (605, 187). S0 and C0 are absent from `resolution.primary.all_doubts.adopting_view` in both scenes (count 0).
3. **The Molmo-identity sentence scoped to scene 2** (S6 point 5).
   - "The view's grounding is again Molmo's identity, and the semantic confusion does not change with the viewpoint" -> "Scene 2's semantic doubts ... 14 of the 15 ... (derived)", plus a separate bullet: "One reading, an interpretation the report cannot test: ... in scene 2 Molmo's semantic confusion did not change with the viewpoint. The 'home Molmo' label is H's chosen estimate, which is the top text instance where Molmo answered 'none'."
   - The scene-1 bullet adds "The scene-2 reading does not carry over to them."
   - S3's "agreed with" list: the "home Molmo" entry now says it is Molmo's choice when Molmo gave a point and the top text instance when Molmo answered "none".
4. **The controls comparison scoped to scene 1** (S6 point 2).
   - "Reading: the right estimates that fire the trigger are not like the right ones that do not" -> two bullets:
     - "Reading, scene 1 only: ... all 62 would be kept with probability about 0.002 (derived: 0.904^62)";
     - "Scene 2 cannot tell: 30 of 30 is compatible with the false alarms' 0.934 (0.934^30, about 0.13, derived) ... The controls' [1.000, 1.000] intervals are the bootstrap's degenerate case for a sample without a failure."
   - Verified: `resolution.primary.doubts.own.precision.point` raised to the power `control_own_kept.n` gives 0.9044^62 = 0.0020 and 0.9343^30 = 0.1301.
5. **"Settles"** (S3 variants point 3, S6 point 4 heading).
   - "the first view settles 0.310 and 0.412 ... settles 0.901 and 0.784" -> "resolves (agrees within the tolerance) ... it resolves".
   - "One move settles most doubts" -> "One move resolves most doubts, in the sense that the views agree".
   - Related: S7 item 1's "nothing settles" (physical settling) -> "no settling is simulated", so the word is not used in two senses.
6. **The S-tier-only loss** (S6 point 4): "loses at most 0.007" -> "loses about 0.006 and 0.007 (... 4 and 2 doubts, derived)".
   - Verified: primary minus S-only all-doubts precision is 0.00584 and 0.00717. Times n (685, 279) that is 4.0 and 2.0 doubts (547 - 543, 238 - 236).
7. **Observed objects, not doubts** (S1 table header and paragraph).
   - Header "view records (doubts with 11, with 7)" -> "(observed objects with 11, with 7)".
   - "A doubt with two or more candidates" -> "An observed object (a doubt or a control) with two or more candidates".
   - "A single-candidate doubt's S180..." -> "object's". The same fix is in S4's band paragraph ("7- and 11-record doubts" -> "objects") and S7 item 12 ("single-candidate doubt's family twins" -> "object's").
8. **The smoke runs' sizes** (S1 ruling 1).
   - "Two-state smoke runs per scene ...: smoke1 and smoke2 at nine views per doubt, smoke2c and smoke2d at eleven, 2d on the final pinned code" -> "smoke1 (scene 1) and smoke2 (scene 2), two states each at nine views per observed object, then smoke2c and smoke2d (scene 2), one state each. 2c has eleven view records per observed object; 2d, on the final pinned code, has one object at 11 records and two at 7 (sizes from the rows)".
   - Verified from the smoke rows: 6 / 6 / 3 / 3 rows, 2 / 2 / 1 / 1 states, records [9 x 6], [9 x 6], [11, 11, 11] and [11, 7, 7]. The generator records these.
9. **H's point-prompt fallback never fired** (S1 Calls, H bullet, Latency; S3 cost header; S6 point 8).
   - Calls: "P2x's at home and H's wherever Molmo's point falls in no text instance" -> "all P2x's at home (from the rows): no home or view record has the `point_outside_text` flag ... the 712 and 1645 calls equal the distinct home Molmo points per state, camera and pixel".
   - H bullet: adds "The point-prompt fallback never fired in these runs".
   - Latency: "(SAM3's text call, Molmo's answer and any point-prompt call)" -> "(SAM3's text call and Molmo's answer; no point-prompt call was needed)".
   - Cost header: "(SAM3 text, Molmo, any point prompt)" -> "(SAM3 text call and Molmo)".
   - S6 point 8: "and, when Molmo's point falls in no text instance, one point-prompt call" -> "H's point-prompt fallback (a point in no text instance) never fired in these runs (Section 1)".
   - Verified from the rows: `chosen.flag` over every home and view record is None or `no_point` only (scene 2 3161 / 614, scene 1 7819 / 1846). The distinct (state, camera, Molmo pixel) over the home records are 712 and 1645, equal to the logs' `segment_point` totals. The generator asserts both.
10. **W is a within-view flag** (S3 W-fired paragraph, S6 point 1).
    - S3: "the doubts with a within-view disagreement" -> "the doubts whose within-view flag W fired ... W fired when, in a home camera, Molmo's point fell in a text instance other than the top-scored one or Molmo gave no point. Molmo's 'none' alone fired it in 189 of the 576 W rows in scene 1 and 87 of the 236 in scene 2 (from the rows)".
    - S6 point 1:
      - heading "The trigger catches what is inconsistent, so it catches ..." -> "The trigger fires on nearly all the errors and on many right estimates";
      - "Its three checks compare groundings within a camera (W) ..." -> "Its three checks are a within-view flag (W: ...), the two cameras' agreement (X) and the working objects' separation (D)";
      - "the within-view disagreement alone fires" -> "the within-view flag W alone fires".
    - Verified from the rows: 576 and 236 W rows. These also equal the W rate times n in the JSON and the W-fired agreed-with totals (462 + 98 + 16, 214 + 18 + 4). The W rows with a `no_point` camera and no camera on a non-top instance are 189 and 87.
11. **The S-tier figure's label** (S6 point 7): "the S tier is available in 0.895 and 0.863" -> "available and free in truth in 0.895 and 0.863 of its records, equal to its availability here because no S-tier configuration collided in truth".
    - Verified: the S-tier available counts over n (3759 / 4198, 1389 / 1610) equal the JSON's `available_and_free_true` points, and the S tier's truth-collision rate is 0.000.
12. **Derived marks added:**
    - S3 by-prompt sentence: "(derived, the table's 'off its own body' column)";
    - S4 point 2: "the counts derived";
    - S5 D-3 row: "1 of 15, derived";
    - S6 point 2: "derived from the own-body precision" and "62 of 62 and 30 of 30, derived";
    - S6 point 5: "14 of the 15 ... (derived)" and "(39 and 14, derived)";
    - S6 point 7: "13 truth collisions (derived)";
    - S7 item 5: "14 of the 15 semantic doubts (derived)" and "39 and 14 own-body doubts (derived)".
13. **The rows as a source** (opening paragraph). A new sentence: the rows (`observe.jsonl`) are the source of the counts labelled "from the rows": the layouts and parents, the observed objects and view records, the renders, Molmo's answer kinds, the origin of the point-prompt calls, the smoke runs' sizes and the causes of W.
14. **The report markdown's wall-time label** (S7 item 12). A new bullet: the report markdown's "Molmo wall time per view" (`cost.molmo_wall_mean_s`) is the whole grounding time of one view camera (SAM3's text call and Molmo's answer, and a point-prompt call when one is needed). It is not Molmo's time alone; Molmo's own latency is `cost.molmo_latency_mean_s`.

**Checks after the fix:**
- The number checker ran over the whole re-rendered document: 2212 numeric tokens, 10 unmatched. These are the same ten derived values verified in the first round (7682, 19658, 864, 2016, 478, 237, 126, 106, 403, 172). The earlier "0.007" now matches the extended `derived.json`.
- Every new number matched a source:
  - the JSON;
  - `derived.json`, extended with the per-prompt false-alarm rates, the four-prompt shares, the control probabilities and the S-only loss in doubts;
  - the rows facts, extended with flag counts, W causes, distinct home points and smoke sizes.
- A difflib comparison against `snapshots/task8` shows only the changes listed above.

Concerns: none.

## Final fix wave

STATUS: DONE. Only `docs/capability-observe-results.md` changed (now 64861 bytes). The edits are prose only, made in the generator's template and re-rendered; the tables are unchanged. The coordinator's items (section, old -> new):

1. **Pose-level adoptions** (S4 point 5, S6 point 5).
   - S4: "S0 and C0 adopt no doubt ..., so they do not explain its wrong resolutions" -> "The records named S0 and C0 adopt no doubt ..., but their poses do". The S0 pose, taken as A-S2 by single-candidate doubts, adopted 24 doubts in scene 1 and 13 in scene 2, 0 and 4 of them wrongly. The C0 pose, as A-C2, adopted 5 and 0, none wrongly. The S180 pose, as A-S, adopted 48 and 74, 0 and 2 wrongly. The C180 pose, as A-C, adopted 3 and 5, none wrongly (all from the rows).
   - S6: "S0 and C0 adopt no doubt ..., so they do not explain its wrong resolutions" -> "The records named S0 and C0 adopt no doubt; the S0 pose, taken as A-S2 by single-candidate doubts, adopted 24 and 13, 0 and 4 of them wrongly (from the rows)". The "do not explain" inference is gone from both places.
   - Verified from the rows: the primary rule was re-run on each triggered doubt's stored records with `observe_measure.adoption`, the adopting record grouped by its name and `same_as`, and the adopted centre judged with `grounding.landing`. The re-run equals the stored online adoption on every row of both scenes (0 mismatches). The counts are A-S2 / S0 24 (0 wrong) and 13 (4); A-S / S180 48 (0) and 74 (2); A-C / C180 3 (0) and 5 (0); A-C2 / C0 5 (0) and 0.
2. **W-row agreement counts** (S3 paragraph after the "agreed with" tables): "Among them the adopting view agreed with ..." -> "Over all W rows, the adopting view agreed with ...". The 462 / 98 / 16 and 214 / 18 / 4 sum to 576 and 236.
3. **Touching intervals** (S4 point 5): "S0 is right less often than S180" -> "... than S180 (point estimates; the intervals touch)". The intervals are 0.582 [0.503, 0.650] and 0.722 [0.648, 0.789].
4. **Pose twins** (S7, new item 16, "The pose twins are an approximation"):
   - the A views of a single-candidate object look at the candidate's single-view centre, the family poses at H's merged centre;
   - the offsets are a median 1.7 mm and a maximum 2.7 cm in scene 1, and a median 5.7 mm and a maximum 2.0 cm in scene 2, where 30 of 122 (a quarter) are above 1 cm;
   - the smokes' twin camera positions were 1.5 to 9.9 mm apart (1.5 to 7.7 mm in `observe_smoke2c`);
   - the offsets are below the 3 cm tolerance and small against the 0.22 and 0.35 m viewing distances, and no conclusion changes.
   - Verified from the rows: for each observed object with one candidate (142 and 122, the 7-record objects), the planar distance between `candidates[0].center` and `conditions.H.center`. Medians 1.73 and 5.66 mm, maxima 2.69 and 1.97 cm, above 1 cm 8 of 142 (0.056) and 30 of 122 (0.246). For the smoke rows, the distance between each `same_as` record's `cam_pos` and its twin's: smoke1 1.7 to 4.3 mm, smoke2 1.5 to 9.9, smoke2c 1.5 to 7.7. The design does not hold the "1.5-7.7 mm" figure, so the document cites the smoke rows instead.
5. **Truncated contact lists.**
   - S4's colliding-pairs intro adds "each record contributes at most its first five contacts, in MuJoCo's order".
   - S7 item 12 adds a bullet saying the pair frequencies are over truncated per-record lists (`observe._pairs`, `list(res.pairs)[:5]`).
6. **The crowding count** (S7, new item 17): the design counts working objects within 10 cm; the report counts every other movable body the harness tracks, fixtures included and the basket excluded. The table's label already says so.
   - Verified in code: `value_of_availability` counts over `truth_xy`, which holds `cfg.movable`, "bodies with a free joint the harness tracks, fixtures included". It excludes the object and `basket_1`.
7. **Rates without CIs** (S7, new item 18).
   - Bare in the report: the per-prompt trigger rates and recalls, the per-view IK-ok and Molmo "none" rates, the availability by band, and the unavailable shares by band and crowding.
   - Bare in this document only: the per-view free-against-planning rate, the resolved fractions, the first-view shares per prompt and per variant, and the control kept-rates per variant. Their CIs are in the JSON.
   - The derived rates have no CI either.
8. **The T fallback** (S7 item 4). Added: the D flag and the family views' centre use H's merged centre and fall back to T's when H failed. The pre-declaration's D says "merged H estimate", and the design names the fallback for the family centre only. No H estimate failed, so the fallback had no effect.
   - Verified: `measure_state_observe` sets `merged_xy[obj]` to H's centre, else T's, and both D and the family centre read it. No row of either scene has `conditions.H.center` None. The design's family frame reads "H's merged home estimate; if H failed, the text-top estimate".

Item 4's new items made the old item 16 ("Nothing else was met") item 19; no reference pointed to it. The generator now records the new row facts (pose-level adoptions, single-candidate offsets, smoke twin distances) and asserts that no H centre is missing. The number checker over the re-rendered document found 2247 numeric tokens; the 10 unmatched are the same derived values verified in the first round, and every new number matched the rows facts. Every other sentence is as it was.

Concerns: none.
