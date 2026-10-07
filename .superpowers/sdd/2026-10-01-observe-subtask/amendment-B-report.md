# Amendment B report: pose twins are one view

STATUS: DONE_WITH_CONCERNS

Both source edits and the test changes are done and verified (three observe test files, the pure suite, a mutation sweep on a scratch copy, a fidelity check against the brief's code blocks, a replay of the smoke rows, snapshot). The concerns are three places where the brief's test description did not match the code or the measured values (items 1 to 3 below); none blocks the freeze, but items 1 and 2 are readings the controller should confirm.

## Files changed (exactly the two allowed)

- `/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/cap_pilot/observe_measure.py` (only `adoption`, and `observe_object`'s view list and docstring). md5 `3dd161add7fa20953649b44ffc1e9a6a`.
- `/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/tests/test_observe_measure.py`. md5 `b118f838884ecd54f64a4ba0ceae2305`.

Checked: `diff -rq` of `snapshots/amendA/pilot/{cap_pilot,scripts,tests}` and the three shell scripts against the working tree lists only those two files; `find -newer amendment-B-brief.md` over the repo (caches and `.superpowers` excluded) lists only those two files. `docs/` was not touched: the spec in `docs/` already differed from the amendA snapshot before my first command (its mtime is 22:16:45, before the brief), and `diff -rq amendA amendB` therefore lists it too.

## What was done, per brief section

1. `observe_object`: the `plan = ...` line is replaced by the brief's five lines, taken programmatically from the brief file (each of the brief's two code blocks occurs exactly once, verbatim, in the module; the old plan line is gone; `cands = candidates(home)` occurs once). Docstring: the brief's sentence verbatim, plus one change of mine to the first sentence, "The eleven views of one doubt (four candidate-aware, seven of the family)" now reads "The views of one doubt, up to eleven (four candidate-aware, seven of the family)", because a single-candidate doubt now has seven (concern 4).
2. `adoption`: replaced by the brief's function, verbatim (docstring included).
3. Tests: `_view` has `same_as=None`, stored in the record; the new `test_adoption_never_takes_a_pose_twice`; three count assertions changed; names and `same_as` of the single-candidate object asserted; four comments whose premise is now "two candidates" were extended.

## Test numbers changed, each measured before it was set

Measured by running the tests against the new module with the old assertions (3 failed), and by `scratchpad/ampB/measure_counts.py`, which replays each affected test's setup and prints every count (the tests' combined `assert a and b and c` lines stop at the first mismatch, so the failures alone do not show every number).

| test | assertion | was | measured | explained by |
| --- | --- | --- | --- | --- |
| test_an_untriggered_object_is_observed_only_as_a_control | `len(ob["views"])` | 11 | 7 | one candidate (both cameras on the top block): the four A views are the S180 / S0 / C180 / C0 poses, which are not rendered again |
| same | `len(calls)` (observe_fn calls) | 11 | 7 | the same |
| test_two_objects_on_one_block_both_carry_the_doubt | `len(calls)` | 22 | 14 | 2 objects x 7 (one candidate each; measured: views per row `[7, 7]`, candidates `[1, 1]`) |
| test_a_failed_home_estimate_is_still_observed_from_the_text_centre | `len(r["observe"]["views"])` | 11 | 7 | not named in the brief: H fails, the only candidate is the text top's, so it is a single-candidate doubt (measured n_candidates 1) |
| same | `len(calls)` | 11 | 7 | the same |

New assertions on measured values (single-candidate control object): names `['A-S', 'A-S2', 'A-C', 'A-C2', 'S90', 'S-90', 'Ctop']`; `same_as` `['S180', 'S0', 'C180', 'C0', None, None, None]`; adoption unchanged (A-S, `agentview:chosen_estimate`, 1 view used, landing alphabet_soup_1, err 8.4e-5). Measured through `adoption(ob["candidates"], ob["views"], order=...)` on the produced records: `("S180",)` adopts A-S, `("S0",)` A-S2, `("C180",)` A-C, each with 1 view used (`("C0",)` was set at A-C2 from the same_as pairing and passes).

Measured and unchanged (no edit to the number; two comments extended, see below):

- `test_measure_state_observe_rows`: `memo.n_calls == {'segment': 26, 'point': 26, 'segment_point': 3}`; both objects have 2 candidates and 11 views; the availability list is `[True, True, False, True, True, False, True, True, False, True, True]` for the first object and the same for the second; `len(seen)` 22; row 0 adoption A-S, `agentview:chosen_estimate`, 1 view, landing tomato_sauce_1, err 0.0517. The reversed-order determinism replay still passes.
- `test_frames_from_observe_fn_stay_alive_until_the_rows_are_built`: `len(refs) == 44` (both objects have 2 candidates and 11 views; 2 x 11 x 2).
- `test_adoption_landing_and_error_are_judged_against_the_objects_own_truth`: 11 views, A-S, err_norm 0.0199 against 0.02.
- `adoption`'s older unit test: unchanged and passing without edits (its `_view` records have `same_as` None).

## The new test `test_adoption_never_takes_a_pose_twice`

The brief's sub-cases, plus three of mine (marked). Every expected value was traced by hand against the brief's `adoption` and then confirmed by the run.

- default order, views A-S and A-C (both at [0.5, 0.5], `same_as` S180 / C180): resolved on A-C with `view:A-S`, 2 views, centre [0.5, 0.5].
- `order=("A-S", "S180", "A-C", "C180")`: the same result, 2 views.
- (mine) `order=("A-S", "S180")` with the A-S record alone: unresolved, 1 view (S180 is A-S's pose, taken; this is the self-confirmation the amendment removes).
- `order=("S180", "C180")`: resolved, `adopted_view == "A-C"`, `adopted_with == "view:A-S"`, 2 views.
- (mine) A-S [0.5, 0.5] with A-C [0.7, 0.7]: unresolved, 2 views, centre None (twin names confirm nothing).
- the old-data case, with a real `_view("S180", [0.5, 0.5])` record added: no alias, all three taken, resolved on S180 with `view:A-S`, 3 views. See concern 2 for the change of A-C's centre in this sub-case.
- (mine) an unavailable A-S with `same_as="S180"`, `order=("S180", "A-S")`, whose estimate would agree with the candidate: unresolved, 0 views used.

## Commands (repo root `/data/home/yanzezhang/Documents/RoboticAgent/Friday`, all Python through `pilot/run.sh`; no git, no servers, the measurement script not run, no subagents)

Baseline, before any edit (development runs used `-p no:cacheprovider`):
- `pilot/run.sh pytest tests/test_observe_measure.py tests/test_grounding_measure.py tests/test_observe.py -q -p no:cacheprovider` -> `28 passed, 3 skipped, 5 warnings in 3.35s`
- `pilot/run.sh pytest tests -q -p no:cacheprovider` -> `176 passed, 51 skipped, 5 warnings in 24.48s` (the ledger's 176 / 51)

Test first: `_view` with `same_as` and the new test added, module unchanged: the new test failed at the `order=("S180", "C180")` assertion with `(False, None, None, 0)` against `(True, 'A-C', 'view:A-S', 2)` (the old function does not know the twin names; its first three sub-cases pass under the old function too).

After the source edits, old count assertions still in place: `3 failed, 26 passed, 3 skipped` (the failed-home, control and two-objects tests, on counts only; the new test passes). After setting the measured numbers and the new assertions: `29 passed, 3 skipped, 5 warnings in 3.37s`.

Mutation sweep (scratch copy of `pilot/` under `scratchpad/ampB/mut/`, its own `run.sh`; the repo was not mutated): 14 variants run against `test_observe_measure.py` + `test_observe.py`. The first sweep killed 13 of 14; the survivor (M8: an unavailable A record taken when reached by its family name) is what the last new sub-case now pins; second sweep: 14 of 14 killed. Variants: M0 the amendA module (killed by exactly the new test, failed-home, control, two-objects); M1 no alias; M2 no taken guard; M3 `adopted_view` by order name; M4 pool source by order name; M5 alias overwrites a real record; M6 taken keyed by name; M7 re-reaching a taken pose costs a view; M8 above; M9 twins not filtered; M10 filter inverted; M11 all family views dropped when A views exist; M12 only S180 / C180 filtered; M13 family views before the A views.

The brief's verification commands, run last on the final files (plain, without `-p`):
1. `pilot/run.sh pytest tests/test_observe_measure.py tests/test_grounding_measure.py tests/test_observe.py -q` -> `29 passed, 3 skipped, 5 warnings in 3.25s`
2. `pilot/run.sh pytest tests -q` -> `177 passed, 51 skipped, 5 warnings in 24.45s` (176 + the one new test; skipped unchanged at 51)

Scratch probes (read-only; `scratchpad/ampB/probe_paths.py`): `observe_object` with no candidates still renders the seven family views (names S180, S90, S-90, S0, C180, C0, Ctop; `same_as` all None; 7 observe_fn calls). The new `adoption` replayed on the three rows of the Amendment A smoke (`outputs/pilot/observe_smoke2c/observe.jsonl`, old-style records with the twins rendered separately) equals the stored adoption fields on 3 of 3 (ketchup_1 A-C / 2 views; orange_juice_1 and milk_1 A-S2 / 1 view).

## Snapshot

`bash .superpowers/sdd/2026-10-01-observe-subtask/snap.sh amendB` printed
`/data/home/yanzezhang/Documents/RoboticAgent/Friday/.superpowers/sdd/2026-10-01-observe-subtask/snapshots/amendB`.
`diff -rq snapshots/amendA snapshots/amendB` lists `pilot/cap_pilot/observe_measure.py`, `pilot/tests/test_observe_measure.py` and the spec (the controller's edit, above). The two files in the snapshot are `cmp`-identical to the working tree. Full test diff: `diff -u snapshots/amendA/pilot/tests/test_observe_measure.py snapshots/amendB/pilot/tests/test_observe_measure.py`.

## Source diff (`observe_measure.py`, amendA -> now)

```diff
@@ -96,14 +96,20 @@
 def adoption(cands: list, views: list, order=ORDER, tol: float = AGREE_M) -> dict:
     """The subtask's stopping rule on records: views in `order` (unavailable or missing ones are not taken); the first available view whose
     chosen single-view centre is within tol of a candidate is adopted, the adopted centre being the mean of the pair; a view agreeing with
-    nothing joins the candidates; a view without an estimate costs a view and agrees with nothing."""
+    nothing joins the candidates; a view without an estimate costs a view and agrees with nothing. A view also answers to the family name
+    whose pose it has (`same_as`, the candidate-aware views of a single-candidate doubt), and a pose already taken under one name is never
+    taken again under the other, so no view confirms itself."""
     pool = [dict(c) for c in cands]; used = 0
     by_name = {v["name"]: v for v in views}
+    for v in views:
+        if v.get("same_as") and v["same_as"] not in by_name:
+            by_name[v["same_as"]] = v
+    taken = set()
     for name in order:
         v = by_name.get(name)
-        if v is None or not v.get("available"):
+        if v is None or id(v) in taken or not v.get("available"):
             continue
-        used += 1
+        taken.add(id(v)); used += 1
         e = (v.get("cam") or {}).get("chosen_estimate")
         if e is None:
             continue
@@ -112,8 +118,8 @@
             cc = np.asarray(cand["center"], float)[:2]
             if np.linalg.norm(c - cc) <= tol:
                 mid = (c + cc) / 2.0
-                return {"resolved": True, "adopted_view": name, "adopted_with": cand["source"], "n_views_used": used, "center": [float(mid[0]), float(mid[1])]}
-        pool.append({"center": [float(c[0]), float(c[1])], "source": f"view:{name}"})
+                return {"resolved": True, "adopted_view": v["name"], "adopted_with": cand["source"], "n_views_used": used, "center": [float(mid[0]), float(mid[1])]}
+        pool.append({"center": [float(c[0]), float(c[1])], "source": f"view:{v['name']}"})
     return {"resolved": False, "adopted_view": None, "adopted_with": None, "n_views_used": used, "center": None}
 
 
@@ -123,11 +129,15 @@
 
 
 def observe_object(hybrid, est, obj: str, prompt: str, truth_xy: dict, home: dict, c, u, h_ests: dict, observe_fn, seed_parts: tuple, keep: list) -> dict:
-    """The eleven views of one doubt (four candidate-aware, seven of the family): poses, reachability, the camera record of each (real wrist frames when available, virtual otherwise), the adoption.
+    """The views of one doubt, up to eleven (four candidate-aware, seven of the family): poses, reachability, the camera record of each (real wrist frames when available, virtual otherwise), the adoption.
     Without candidates (the merged H estimate exists but no single-view estimate does) there are no A views, so only the seven family views are taken.
+    A family view whose pose a candidate-aware view already has (a single-candidate doubt's S180 / S0 / C180 / C0) is not rendered again; in `adoption` the A record answers to both names.
     The frames go into `keep` so that they outlive this call: Memo keys its caches by id(rgb), and a freed array's id can be reused by the next view."""
     cands = candidates(home)
-    plan = candidate_views(cands, u) + [{"name": s.name, **dict(zip(("cam_pos", "cam_quat"), camera_pose(c, u, s))), "c1": None, "c2": None, "same_as": None} for s in FAMILY]
+    a_views = candidate_views(cands, u)
+    twins = {p["same_as"] for p in a_views if p.get("same_as")}          # single-candidate doubts: S180 / S0 / C180 / C0 are the A views' poses
+    plan = a_views + [{"name": s.name, **dict(zip(("cam_pos", "cam_quat"), camera_pose(c, u, s))), "c1": None, "c2": None, "same_as": None}
+                      for s in FAMILY if s.name not in twins]
     views = []
     for p in plan:
         reach, f1, f2 = observe_fn(p["cam_pos"], p["cam_quat"], h_ests)
```

## Self-review

- Fidelity: the two code blocks and the docstring sentence of the brief are in the module verbatim (programmatic check, `scratchpad/ampB/fidelity.py`); the only wording of mine in the source is the docstring's first clause ("up to eleven").
- Behaviour: for a doubt with two or more candidates nothing changed (rows, keep and landing tests need no number changed); the no-candidates path is unchanged; records with separately rendered twins adopt exactly as before (smoke replay 3 of 3). New in `adoption` beyond twins: a name repeated in `order` is no longer taken twice (a pose is taken once), which is the stated principle.
- Tests have teeth (sweep above); each changed count was measured, not derived, and each is explained by 11 -> 7 for a single-candidate doubt.
- Scope: two files; no other file in the repo was modified (the pre-existing `pilot/.pytest_cache` and `__pycache__` are updated by the plain pytest runs, outside the snapshot, as before); scratch files are in `/tmp/claude-1001/-data-home-yanzezhang-Documents-RoboticAgent-Friday/28bbe534-ae51-4970-8316-c1cc978f0a65/scratchpad/ampB/`.
- Cost of the amendment as measured in the tests: four fewer views (and four fewer observe_fn calls, hence renders) per single-candidate doubt, 11 -> 7. I did not time it (the measurement script was not to be run).

## Concerns

1. Where the single-candidate object is. The brief puts "the single-candidate control object (both cameras on the top block)" in `test_measure_state_observe_rows`; that test has two objects that both have two candidates (11 views each) and needed no change. The control object is in `test_an_untriggered_object_is_observed_only_as_a_control`, which is where I put the 7, the names and `same_as`. Because the rows test has no 7-view object, no availability-pattern assertion was dropped or recomputed; I extended the fake's comment to say that the per-position rule relies on every object having `len(ORDER)` views (two candidates), since a seven-view object would shift the next object's positions.
2. The brief's old-data sub-case cannot give 3 views as worded. With the two base views (A-S and A-C both at [0.5, 0.5]) plus a real S180 record, the default order reaches A-C before S180, and A-C agrees with the pooled A-S: measured `resolved True, adopted_view A-C, adopted_with view:A-S, n_views_used 2`. To pin what the brief states (alias not made, both taken, 3 views, self-agreement of the copy with the pooled original) I gave A-C a centre of [0.7, 0.7] in that sub-case: measured `S180` adopted with `view:A-S`, 3 views; without the real S180 the same views end unresolved after 2. Controller to confirm this reading.
3. A test the brief does not name also changed: `test_a_failed_home_estimate_is_still_observed_from_the_text_centre` is a single-candidate doubt (the text top's), 11 -> 7 views and 11 -> 7 calls.
4. `observe_object`'s docstring lead was reworded ("The eleven views" -> "The views of one doubt, up to eleven") so that it is not contradicted by the brief's sentence two lines below; revert it if you want the brief's text only.
5. Additions beyond the brief's list, all inside the named tests: three sub-cases in the new test (marked above), the loop over the four family names on the produced records in the control test, and three comment extensions (the rows test's request budget "of a two-candidate doubt", the keep test's "(two candidates each)", the fake's availability rule).
6. Downstream, not edited (outside my files): (a) any check or table that assumes every observed object has all eleven `ORDER` names as records now holds only for doubts with two or more candidates: Amendment A's smoke check "every observed object has the 11 views in ORDER" would report False for single-candidate objects, and per-view-name tables in Task 6 to 8 (availability per view, tier S/C counts, adoption variants) must treat A-S, A-S2, A-C, A-C2 as the records of S180, S0, C180, C0 via `same_as` for those doubts (`TIER` already maps the A names); (b) `outputs/pilot/observe_smoke2c` was produced by the pre-amendment module (its `meta.json` hash of `observe_measure.py` no longer matches the file), so a fresh run is needed before anything is pinned; I did not run the measurement script, as instructed; (c) the plan, spec and pre-declaration texts that carry the eleven-view wording are the controller's.
