# Amendment B: pose twins are one view

Controller ruling (ledger "Amendment B: Ruling"). For a single-candidate doubt, `candidate_views` returns the S180 / S0 / C180 / C0 poses under the names A-S, A-S2, A-C, A-C2 with `same_as` set. Under the adoption rule as written, such a view that agreed with nothing joined the pool and was later "agreed" by its own pose twin from the family. Two edits in `pilot/cap_pilot/observe_measure.py` and their tests in `pilot/tests/test_observe_measure.py`. No other file.

## 1. `observe_object`: do not render a family view whose pose a candidate-aware view already has

Replace the `plan = ...` line with:

```python
    cands = candidates(home)
    a_views = candidate_views(cands, u)
    twins = {p["same_as"] for p in a_views if p.get("same_as")}          # single-candidate doubts: S180 / S0 / C180 / C0 are the A views' poses
    plan = a_views + [{"name": s.name, **dict(zip(("cam_pos", "cam_quat"), camera_pose(c, u, s))), "c1": None, "c2": None, "same_as": None}
                      for s in FAMILY if s.name not in twins]
```

(`cands = candidates(home)` already exists above; keep one copy.) Extend the docstring: "A family view whose pose a candidate-aware view already has (a single-candidate doubt's S180 / S0 / C180 / C0) is not rendered again; in `adoption` the A record answers to both names."

## 2. `adoption`: a pose is taken once

Replace the function with:

```python
def adoption(cands: list, views: list, order=ORDER, tol: float = AGREE_M) -> dict:
    """The subtask's stopping rule on records: views in `order` (unavailable or missing ones are not taken); the first available view whose
    chosen single-view centre is within tol of a candidate is adopted, the adopted centre being the mean of the pair; a view agreeing with
    nothing joins the candidates; a view without an estimate costs a view and agrees with nothing. A view also answers to the family name
    whose pose it has (`same_as`, the candidate-aware views of a single-candidate doubt), and a pose already taken under one name is never
    taken again under the other, so no view confirms itself."""
    pool = [dict(c) for c in cands]; used = 0
    by_name = {v["name"]: v for v in views}
    for v in views:
        if v.get("same_as") and v["same_as"] not in by_name:
            by_name[v["same_as"]] = v
    taken = set()
    for name in order:
        v = by_name.get(name)
        if v is None or id(v) in taken or not v.get("available"):
            continue
        taken.add(id(v)); used += 1
        e = (v.get("cam") or {}).get("chosen_estimate")
        if e is None:
            continue
        c = np.asarray(e["center"], float)[:2]
        for cand in pool:
            cc = np.asarray(cand["center"], float)[:2]
            if np.linalg.norm(c - cc) <= tol:
                mid = (c + cc) / 2.0
                return {"resolved": True, "adopted_view": v["name"], "adopted_with": cand["source"], "n_views_used": used, "center": [float(mid[0]), float(mid[1])]}
        pool.append({"center": [float(c[0]), float(c[1])], "source": f"view:{v['name']}"})
    return {"resolved": False, "adopted_view": None, "adopted_with": None, "n_views_used": used, "center": None}
```

Note `adopted_view` and the pool source use the record's own name (`v["name"]`), whichever name the order reached it by.

## 3. Tests (`pilot/tests/test_observe_measure.py`)

- Give the `_view` helper a `same_as=None` parameter stored in the record.
- New test `test_adoption_never_takes_a_pose_twice`: `cands = [{"center": [0.0, 0.0, 0.45], "source": "agentview:chosen_estimate"}]`; views `[_view("A-S", [0.5, 0.5], same_as="S180"), _view("A-C", [0.5, 0.5], same_as="C180")]` (no S180 / C180 records). With the default order: A-S joins the pool (nothing agrees), A-C agrees with the pooled A-S (two different poses, legitimate) -> resolved on A-C with `view:A-S`, `n_views_used` 2. With `order=("A-S", "S180", "A-C", "C180")`: the same result, `n_views_used` 2 (S180 and C180 resolve to records already taken). With `order=("S180", "C180")`: resolved on A-C? No: S180 reaches the A-S record (taken under the family name, `adopted_view` stays "A-S" if it adopts; here it joins the pool), C180 reaches A-C and agrees -> resolved, `adopted_view == "A-C"`, `adopted_with == "view:A-S"`, `n_views_used` 2. With `views` that also contain a real `_view("S180", [0.5, 0.5])` record (old data where both were rendered), the alias is not created and both are taken: `n_views_used` 3 under the default order with the pool self-agreement (this pins the old behaviour as the thing the rule now prevents when twins are declared).
- In `test_measure_state_observe_rows`, the single-candidate control object (both cameras on the top block) now has 7 views: names `["A-S", "A-S2", "A-C", "A-C2", "S90", "S-90", "Ctop"]`, `same_as` of the four A views `["S180", "S0", "C180", "C0"]`; update "11 views" to 7 for that object and "22" to 14 for the both-prompts-on-one-block case (two single-candidate objects); re-measure the `keep` weakref count and the request budget if they change (they should not: the keep test's two objects both have two candidates) and report the measured values.
- Any availability-pattern assertion built from the fake `observe_fn`'s modular rule applies to the first object only (two candidates, 11 views); if a 7-view object follows it, the pattern assertion for that object must be dropped or recomputed from the rule — measure, then set.

## 4. Verification

`pilot/run.sh pytest tests/test_observe_measure.py tests/test_grounding_measure.py tests/test_observe.py -q` and then the pure suite `pilot/run.sh pytest tests -q`; no GPU and no servers needed. Snapshot: `bash <workspace>/snap.sh amendB`.
