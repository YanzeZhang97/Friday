# Task 3 report: world knowledge and the store (`agent/knowledge.py`, `agent/persist.py`)

Status: DONE_WITH_CONCERNS (the code is the brief's, all tests pass; the concerns are one wrong expected count in the brief and five observations, one of them an integration gap for Tasks 9 and 10).
Snapshot taken: `task-3` (`.superpowers/sdd/2026-10-03-agent-v1/snapshots/task-3`).

## What I implemented

The brief's three code blocks, transcribed without change. I extracted each fenced block from `task-3-brief.md` with a small script (kept in the scratchpad, outside the repository) so no character was retyped, and checked each file against the brief by an independent line-range diff (`diff <(sed -n '20,109p' brief) test file`, lines 120-193 for `knowledge.py`, lines 199-297 for `persist.py`: all three identical).

- `pilot/tests/test_agent_persist.py`: the brief's 8 tests (90 lines).
- `pilot/cap_pilot/agent/knowledge.py` (74 lines): `Knowledge` (`bindings`, `facts`, `extents`, `clarified`, `pair_key`, `bind`, `declare_different`, `different`, `distinct_pairs`, `name_class`, `record_extent`, `env_p90`, `to_dict`, `from_dict`), `apply_bindings`, `ENV_P90_INITIAL_M` (= `ENV_EXTENT_INITIAL_M / ENV_EXTENT_FACTOR` = 0.1), `MIN_EXTENT_RECORDS = 5`.
- `pilot/cap_pilot/agent/persist.py` (99 lines): `StoreVersionMismatch`, `module_version`, `guard_record`, `Store` (`paths`, `status`, `meta`, `load_table`, `save_table`, `load_knowledge`, `save_knowledge`, `load_corrector`, `save_corrector`, `append_case`).

No brief line needed a change: every import and signature the brief uses exists in Tasks 1 and 2 and in `cap_pilot.amodal` (`_guard_names`, `AmodalCorrector.state()`, `AmodalCorrector.load()`, `CapabilityTable(priors, version)`, `.from_dict`, `.read_only`, `.version`, `ObjectBelief.excluded`, `.update_status()`, `ENV_EXTENT_INITIAL_M`, `ENV_EXTENT_FACTOR`). No pinned pilot module was touched.

## Tests, in the order the brief's steps give

### Step 2, RED (tests written, no implementation yet)

Command: `pilot/run.sh pytest tests/test_agent_persist.py -q`

```

==================================== ERRORS ====================================
_________________ ERROR collecting tests/test_agent_persist.py _________________
ImportError while importing test module '/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/tests/test_agent_persist.py'.
Hint: make sure your test modules/packages have valid Python names.
Traceback:
../../../../.local/share/uv/python/cpython-3.12.13-linux-x86_64-gnu/lib/python3.12/importlib/__init__.py:90: in import_module
    return _bootstrap._gcd_import(name[level:], package, level)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
tests/test_agent_persist.py:5: in <module>
    from cap_pilot.agent.knowledge import Knowledge, apply_bindings, ENV_P90_INITIAL_M
E   ModuleNotFoundError: No module named 'cap_pilot.agent.knowledge'
=========================== short test summary info ============================
ERROR tests/test_agent_persist.py
!!!!!!!!!!!!!!!!!!!! Interrupted: 1 error during collection !!!!!!!!!!!!!!!!!!!!
1 error in 0.36s
```

### Steps 3 and 4: `knowledge.py`, then `persist.py` written; Step 5, GREEN

Command (the brief's): `pilot/run.sh pytest tests/test_agent_persist.py tests/test_agent_belief.py -q`

```
.......................                                                  [100%]
23 passed in 0.56s
```

The brief's Step 5 says "Expected: 24 passed". The command gives 23: the persist file holds 8 tests (the brief's block has 8 `def test_`) and the belief file holds 15 (`--collect-only` lists 15). Nothing is missing from the extraction (line-for-line identical to the brief). The progress ledger's own line for this task also says "Task 3's command 23". So the "24" in the brief is an arithmetic slip in the expected count, not a failing or dropped test.

Persist file alone, verbose (`pilot/run.sh pytest tests/test_agent_persist.py -v`):

```
collecting ... collected 8 items

tests/test_agent_persist.py::test_knowledge_bindings_facts_and_name_class PASSED [ 12%]
tests/test_agent_persist.py::test_env_p90_initial_then_from_records PASSED [ 25%]
tests/test_agent_persist.py::test_apply_bindings_excludes_contradicting_shapes PASSED [ 37%]
tests/test_agent_persist.py::test_guard_record_recurses PASSED           [ 50%]
tests/test_agent_persist.py::test_store_round_trip_and_stamps PASSED     [ 62%]
tests/test_agent_persist.py::test_store_version_mismatch_is_read_only PASSED [ 75%]
tests/test_agent_persist.py::test_corrector_from_another_version_is_reset PASSED [ 87%]
tests/test_agent_persist.py::test_append_case_refuses_truth_fields PASSED [100%]

============================== 8 passed in 0.29s ===============================
```

### Fast suite, once

Command: `pilot/run.sh pytest tests -q` (exit 0, 44 s wall)

```
....................................................................ssss [ 23%]
..........................s....................................sssssssss [ 47%]
sssssssss...............................sss............................. [ 71%]
......................................sss....ss......s.ssssssssssssss..s [ 95%]
ssss.........                                                            [100%]
...
250 passed, 51 skipped, 5 warnings in 42.58s
```

250 passed = 242 + the 8 new tests, 51 skipped as before. The 5 warnings are the pre-existing DeprecationWarnings (3 from `robosuite/__init__.py` lines 7-9, 2 about `Cost.create_factory`, reported at the pyroki snippet `_solve_ik_vel_cost.py:22` and at `typing_extensions.py:3004`); my tests add none. Full warnings block is in the run output; nothing from `knowledge.py` or `persist.py`.

## Files changed

Created (3), nothing else edited (checked with `diff -rq` of `pilot/cap_pilot`, `pilot/scripts`, `pilot/tests`, `pilot/run.sh` against snapshot `task-2-fix1`: only these three files differ; the spec file under `docs/` differs from that snapshot because of the controller's edits, not mine):

- `/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/cap_pilot/agent/knowledge.py`
- `/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/cap_pilot/agent/persist.py`
- `/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/tests/test_agent_persist.py`

The snapshot `task-3` differs from `task-2-fix1` in `pilot/` by exactly these three files.

## Self-review

Checked against the brief's Produces block, name by name, in a scratch script outside the repository (`pilot/run.sh python <scratchpad>/probe_task3.py`):

- Every name is present: `Knowledge` with its four fields and ten methods, `apply_bindings`, `ENV_P90_INITIAL_M == 0.1`, `module_version`, `guard_record`, `Store` with `paths` (keys `table`, `corrector`, `knowledge`, `cases`, `meta`), `status`, `meta == {version, environment_id, corrector_reset: False}` and the seven methods, `StoreVersionMismatch`.
- `record_extent` stores `max(extent)` (`[0.05, 0.04, 0.15]` records 0.15; a `None` shape bin is stored under the key `""`); `env_p90` returns the labelled 0.1 below 5 records. `from_dict` ignores extra keys (`version`).
- Files written: `capability.json` keys `entries` (a list of records, first one `{"key": "Act.success|shape_bin=tall", "alpha": 8.8, ...}`), `environment_id`, `n0`, `priors`, `version`; `corrector.json` exactly `{version, environment_id, state}` (asserted by the brief's test); `knowledge.json` carries `environment_id` and `version`; every `cases.jsonl` row carries both.
- The guarded writes pass for the real scene vocabulary: for `SCENE1` (4 prompts) and `SCENE2` (7 prompts: cream cheese box, alphabet soup, tomato sauce, ketchup, orange juice, milk, butter) I bound every name, declared all pairs different (6 and 21 pairs), recorded 5 extents in each of the three bins, saved through `save_knowledge` and read it back unchanged. No prompt of either scene contains "true", "truth" or "err".
- A read-only table (loaded under another version) is refused by `save_table` with `StoreVersionMismatch` and the original file is byte-identical afterwards; `predict` still works on it and `update` raises `CapabilityReadOnly`. (The brief's test covers only the update.)
- `guard_record` reaches into tuples as well as lists; it inspects dict keys only, never values (a value "true_xy" passes).
- `meta.json` after a corrector reset: `{"version": ..., "environment_id": "e", "corrector_reset": true, "status": {"table": "read_only", "corrector": "reset"}}`.
- No extra files in the repository: the only `pilot/` changes are the three files above (`__pycache__` and the existing `pilot/.pytest_cache` aside). Test output is clean: the 8 persist tests alone print no warnings.

## Concerns (none blocks the task)

1. Wrong expected count in the brief: Step 5 says 24 passed, the command gives 23 (8 + 15). The plan text or the brief template should read 23. The fast-suite total (250) matches the dispatch.
2. Unclosed file handles in the brief's code: eight sites pass an `open(...)` temporary to `json.load`, `json.dump` or `hashlib.update` (`persist.py` lines 18, 42, 49, 62, 67, 75, 80, 93; only `append_case` uses `with`). On CPython the temporary is closed as soon as the call returns, so every file is complete on disk before the next read (the round-trip tests rely on this and pass). Under `python -X dev` or `-W error::ResourceWarning` the same 8 tests still pass but emit 20 ResourceWarnings, so a stricter warning setting later would surface them. I did not change this (the brief says transcribe); a `with open(...)` form is a mechanical follow-up.
3. Integration gap, no later brief handles a read-only table. A store from another module version gives `status["table"] == "read_only"`. A search of briefs 4-12 finds no use of `read_only`, `CapabilityReadOnly` or `StoreVersionMismatch`. Task 10's driver copies `--store-init DIR` into `<out>/store` and loads the table from there (brief 10, lines 472-477), then Task 9's first verdict update would raise `CapabilityReadOnly`, and Task 10's `store.save_table(table)` at the end of each state would raise `StoreVersionMismatch`. The driver records `store.status` in its meta, but nothing stops the run before the first update. Whether the driver should refuse such a store at the start or run without updating is a decision for the controller (Tasks 9 and 10 are not dispatched yet).
4. Two behaviours that Task 10's planned usage already covers, listed so nobody is surprised:
   - One store directory holds one environment's `knowledge.json`. `load_knowledge` for another environment returns a fresh `Knowledge` (brief and spec Section 7), but the next `save_knowledge` in that directory replaces the file; in a scratch run scene1's fact was gone after a scene2 store saved into the same directory. Task 10 writes to `<out>/store` per run, and a `--store-init` source is copied first, so the overwrite hits the copy.
   - `corrector_reset: true` in `meta.json` lasts only until the next `Store` rewrites the file (in a scratch run the first `load_table` of the next process, same version, wrote `false`). Task 10 copies `store.meta["corrector_reset"]` into the run's own meta.json (brief 10, line 489, after `load_corrector` at line 478), so the flag is kept there.
5. `load_table(priors)` uses the `priors` argument only for a fresh table. A loaded table takes its priors from the file (scratch run: the file's AskUser cost 12.0 won over an argument with 99.0). That is why Task 10's `PINNED` list must contain `agent/priors_v1.json` (ruling R-4): a priors edit then changes the version and the stored table turns read-only. (The per-run `priors["costs_s"]["AskUser"] = --ask-cost` override in brief 10 therefore only reaches a fresh table; with `--store-init` the stored cost wins. Worth a line in Task 10's review.)
6. Writes are in place, not atomic (`open(path, "w")` truncates first): a run killed during `save_*` leaves a truncated file and the next `load_*` raises `json.JSONDecodeError`. Not in the brief's scope; noted for long runs.
7. The guard limitation of ruling R-8 applies to `knowledge.json` in a concrete way: bindings are keyed by object prompt, so a prompt containing "err" or "true" (for example "strawberry jam", "cherry tomatoes") makes `save_knowledge` raise `ValueError`. None of the 7 distinct prompts in the two scene configs (scene 2's list contains scene 1's four) is affected.

## Fix round 1

Ruling R-11, fix round 1 of 5. The controller amended the brief after the review (three findings, listed below with the assertions that cover them); I re-read it and replaced the three files with the amended brief's blocks. Snapshot: `task-3-fix1` (new label; `task-3` is untouched, its `knowledge.py` md5 is unchanged and its `persist.py` still names `knowledge.json`).

Checked that the files are the brief's text: `diff <(sed -n '20,117p' brief) pilot/tests/test_agent_persist.py`, lines 128-208 for `knowledge.py`, lines 214-314 for `persist.py`: all three identical. The test count stays 8; the brief's Step 5 now says "Expected: 23 passed", which is what the command gives (this resolves concern 1 above).

### What changed (3 files, diff `task-3` to `task-3-fix1`)

- `knowledge.py`, `Knowledge.bind`: an answer without a shape bin (`shape_bin=None`) keeps the earlier bin; `excludes` becomes the sorted union of the old and the new; the latest `question_record` is kept; the original `created` is kept; new docstring. A later answer that does carry a bin replaces the earlier bin.
- `knowledge.py`, `Knowledge.name_class`: returns `"bound"` only when the binding has a non-None `shape_bin`; otherwise `confusable_unbound` or `plain` as before; new docstring.
- `persist.py`: `Store.paths["knowledge"]` is `knowledge_<environment_id>.json` (one file per environment); `load_knowledge` sets `self.status["knowledge"]` to `"loaded"` or `"fresh"`.
- `test_agent_persist.py`: `test_knowledge_bindings_facts_and_name_class` gains 4 lines; `test_store_round_trip_and_stamps` replaces its last assertion with a 5-line block. 8 tests as before.

```
--- pilot/cap_pilot/agent/knowledge.py
@@ -25,3 +25,9 @@
     def bind(self, name: str, shape_bin: str | None, excludes: list, question_record: dict) -> None:
-        self.bindings[name] = {"shape_bin": shape_bin, "excludes": sorted(set(excludes)), "question_record": dict(question_record), "created": time.strftime("%Y-%m-%d %H:%M:%S")}
+        """A binding from the task giver's answer. An answer without a shape bin ('none', 'cannot tell') never erases a bin learned earlier, the
+        exclusions accumulate, the latest question record is kept."""
+        old = self.bindings.get(name, {})
+        if shape_bin is None:
+            shape_bin = old.get("shape_bin")
+        self.bindings[name] = {"shape_bin": shape_bin, "excludes": sorted(set(old.get("excludes", [])) | set(excludes)), "question_record": dict(question_record),
+                               "created": old.get("created") or time.strftime("%Y-%m-%d %H:%M:%S")}
 
@@ -37,3 +43,4 @@
     def name_class(self, name: str, confusable_pairs: set) -> str:
-        if name in self.bindings:
+        """'bound' needs a binding with a shape bin: an answer of 'none' or 'cannot tell' spends the clarification but leaves the name confusable."""
+        if self.bindings.get(name, {}).get("shape_bin") is not None:
             return "bound"
--- pilot/cap_pilot/agent/persist.py
@@ -35,3 +35,3 @@
         os.makedirs(root, exist_ok=True)
-        self.paths = {k: os.path.join(root, f) for k, f in (("table", "capability.json"), ("corrector", "corrector.json"), ("knowledge", "knowledge.json"),
+        self.paths = {k: os.path.join(root, f) for k, f in (("table", "capability.json"), ("corrector", "corrector.json"), ("knowledge", f"knowledge_{environment_id}.json"),
                                                                ("cases", "cases.jsonl"), ("meta", "meta.json"))}
@@ -64,3 +64,3 @@
     def load_knowledge(self) -> Knowledge:
-        p = self.paths["knowledge"]
+        p = self.paths["knowledge"]                                          # one file per environment: another environment's knowledge is never overwritten (spec 7)
         if os.path.exists(p):
@@ -68,3 +68,5 @@
             if d.get("environment_id") == self.environment_id:
+                self.status["knowledge"] = "loaded"
                 return Knowledge.from_dict(d)
+        self.status["knowledge"] = "fresh"
         return Knowledge(self.environment_id)
```

### The reviewer's findings and the assertions that cover them

1. "Another environment's knowledge is overwritten" (persist.py): covered by the new last block of `test_store_round_trip_and_stamps`: scene 2's `load_knowledge` is `fresh` with no facts, scene 2's save goes to its own file, scene 1's fact `a|b` is still there afterwards, and the two file names are `knowledge_scene1.json` and `knowledge_scene2.json`.
2. "A binding with no shape bin counts as 'bound'" (knowledge.py `name_class`): covered by the last two lines of `test_knowledge_bindings_facts_and_name_class` (`bind("tomato sauce", None, ...)` with the answer `cannot tell`, then `name_class == "confusable_unbound"`).
3. "Rebinding a name overwrites unconditionally" (knowledge.py `bind`): covered by lines 3-4 of the 4 new lines in the same test (`bind("ketchup", None, ["milk"], ...)` keeps `"tall"` and gives `excludes == ["milk", "tomato sauce"]`).

### TDD evidence, in order

The amended test file went in first, against the old implementation (RED), then the fixes one at a time so each finding shows its own failing assertion.

(a) RED: amended tests, old `knowledge.py` and `persist.py`. Command: `pilot/run.sh pytest tests/test_agent_persist.py -q`

```
>       assert k.bindings["ketchup"]["shape_bin"] == "tall" and k.bindings["ketchup"]["excludes"] == ["milk", "tomato sauce"]
E       AssertionError: assert (None == 'tall')
>       assert k3.facts == {} and s3.status["knowledge"] == "fresh"                       # another environment starts its own knowledge ...
E       KeyError: 'knowledge'
FAILED tests/test_agent_persist.py::test_knowledge_bindings_facts_and_name_class
FAILED tests/test_agent_persist.py::test_store_round_trip_and_stamps - KeyErr...
2 failed, 6 passed in 0.39s
```

(b) Only the `bind` fix applied (amended `bind`, old `name_class`, old `persist.py`): finding 3 turns green and finding 2 shows its own failure.

```
>       assert k.name_class("tomato sauce", PAIRS) == "confusable_unbound"             # bound needs a shape bin
E       AssertionError: assert 'bound' == 'confusable_unbound'
E         
E         - confusable_unbound
E         + bound
>       assert k3.facts == {} and s3.status["knowledge"] == "fresh"                       # another environment starts its own knowledge ...
E       KeyError: 'knowledge'
FAILED tests/test_agent_persist.py::test_knowledge_bindings_facts_and_name_class
FAILED tests/test_agent_persist.py::test_store_round_trip_and_stamps - KeyErr...
2 failed, 6 passed in 0.33s
```

(c) The full amended `knowledge.py`, old `persist.py`: only finding 1 is left.

```
>       assert k3.facts == {} and s3.status["knowledge"] == "fresh"                       # another environment starts its own knowledge ...
E       KeyError: 'knowledge'
FAILED tests/test_agent_persist.py::test_store_round_trip_and_stamps - KeyErr...
1 failed, 7 passed in 0.34s
```

(d) GREEN: the amended `persist.py` too. Commands: `pilot/run.sh pytest tests/test_agent_persist.py -q`, then the brief's Step 5 command `pilot/run.sh pytest tests/test_agent_persist.py tests/test_agent_belief.py -q`

```
........                                                                 [100%]
8 passed in 0.30s
.......................                                                  [100%]
23 passed in 0.61s
```

(e) The overwrite itself, which the first RED run hides behind the `KeyError` (scratch script `probe_fix1_old_vs_new.py` in the scratchpad: scene 1 saves a fact, scene 2 loads and saves, scene 1 loads again; the old `persist.py` is the one in snapshot `task-3`):

```
OLD persist.py: files ['knowledge.json']; scene 1's fact survives scene 2's save = False
NEW persist.py: files ['knowledge_scene1.json', 'knowledge_scene2.json']; scene 1's fact survives scene 2's save = True
```

(f) Fast suite, once. Command: `pilot/run.sh pytest tests -q` (exit 0, 44 s wall)

```
....................................................................ssss [ 23%]
..........................s....................................sssssssss [ 47%]
sssssssss...............................sss............................. [ 71%]
......................................sss....ss......s.ssssssssssssss..s [ 95%]
ssss.........                                                            [100%]
...
250 passed, 51 skipped, 5 warnings in 42.02s
```

250 passed, 51 skipped, as expected; the 5 warnings are the same pre-existing DeprecationWarnings.

### Self-review of the fix

Scratch probes (`probe_fix1.py`, outside the repository), all passing:

- `bind`: a first binding with `None` stores `shape_bin None`, an original `created` and an `excludes` list, and the name is not `bound`; a later binding with a bin replaces the bin, takes the union of the excludes (`["butter", "ketchup", "milk"]`), keeps the first `created` and the latest `question_record`; a later `None` keeps the bin again; the caller's `excludes` list and `question_record` dict are not reordered or aliased; a binding with a null bin survives the JSON round trip.
- `apply_bindings` with a bin-less binding: it excludes nothing on its own, `ob.name_class` stays `confusable_unbound`, and the bin of a name declared different is still forbidden (the bottle is excluded, the can leads), so the fix does not switch the exclusion mechanism off.
- Two environments in one directory: `knowledge_scene1.json` and `knowledge_scene2.json`, each loads only its own facts with status `loaded`. A file named for scene 3 that holds scene 1's record is not loaded (`fresh`, `Knowledge("scene3")`).
- Downstream calls read against the amended module: Task 8's `clarify_pair` binds with `(None if c is None else c.shape_bin)`, the case the fix is about; its `ask_user` passes the earlier excludes as `kept`, which is now redundant with the union and harmless; Task 12's brief already names `store/knowledge_<scene>.json`.
- No extra files; diff `task-3` to `task-3-fix1` in `pilot/` is exactly `knowledge.py`, `persist.py`, `test_agent_persist.py`; the repository equals `task-3-fix1`.

### Observations from the fix round (none blocks)

1. The spec still names the old file: `docs/superpowers/specs/2026-10-03-agent-v1-design.md` line 217 lists `knowledge.json` in the store. It should read `knowledge_<environment_id>.json` (the plan and Task 12's brief already do). The spec is the controller's file, so I did not touch it.
2. `load_knowledge` sets `status["knowledge"]` in memory but does not write `meta.json` (as in the brief): with `load_knowledge` as the only call no `meta.json` exists, and the knowledge status reaches the file with the next `load_table` or `load_corrector`. Task 10's order (table, knowledge, corrector) gets it into `meta.json`, and the driver also copies `store.status` into the run's meta.
3. The environment id is now part of a file name. `scene1`, `scene2` and even `scene 2` work; an id with a path separator (`a/b`, `../x`) makes `save_knowledge` raise `FileNotFoundError` (the path cannot leave the store directory, because the directory `knowledge_..` does not exist). The ids in use are the scene config names.
4. The `unclosed file handle` concern (2 above) is unchanged: `open(...)` temporaries now sit at `persist.py` lines 18, 42, 49, 62, 67, 77, 82, 95 (and `append_case` at line 100 uses `with`). Concern 1 and the first bullet of concern 4 above are resolved by this round (the brief now reads 23; knowledge is one file per environment). Concern 3, the second bullet of concern 4 (the `corrector_reset` flag) and concerns 5, 6 and 7 stand.

## Fix round 2 (post-completion, R-25)

Ruling R-25, found during Task 8's review: a `none` or `cannot tell` clarification binds a name with `shape_bin None` and `excludes = [other]`. `apply_bindings` then forbade the other name's bound bin for this unbound name, which excluded the unbound name's true body whenever the pair shares a bin (the ruling names milk ~ orange juice and butter ~ cream cheese box; I took these from the ruling and did not measure the bins). Distinct bodies may share a bin, so a name without a bin must exclude nothing. I re-read the amended brief and replaced two files with its blocks. Snapshot: `task-3-fix2` (new label; `task-3` and `task-3-fix1` are untouched, their md5s checked). No other file was edited; `persist.py` is byte-identical to `task-3-fix1`.

The files are the brief's text: `diff <(sed -n '20,117p' brief) pilot/tests/test_agent_persist.py` and `diff <(sed -n '128,209p' brief) pilot/cap_pilot/agent/knowledge.py`: both identical; `persist.py` equals the brief's block (lines 215-315).

### What changed (diff `task-3-fix1` to `task-3-fix2`)

```
--- pilot/cap_pilot/agent/knowledge.py
@@ -65,4 +65,5 @@
 def apply_bindings(ob: ObjectBelief, know: Knowledge, confusable_pairs: set) -> list:
-    """Candidates whose shape bin contradicts the name's binding, or carries the shape bin bound to a name declared different, are excluded (spec Section 7).
-    Positions move between states, so bindings act through shape bins, never positions."""
+    """Candidates whose shape bin contradicts the name's binding, or carries the shape bin bound to a name declared different when the two bound bins
+    differ, are excluded (spec Section 7, amended at execution: distinct bodies may share a bin, so a name without a bin excludes nothing). Positions
+    move between states, so bindings act through shape bins, never positions."""
     ob.name_class = know.name_class(ob.prompt, confusable_pairs)
@@ -71,4 +72,4 @@
     for other, b in know.bindings.items():
-        if other != ob.prompt and know.different(ob.prompt, other) and b.get("shape_bin") and b["shape_bin"] != own.get("shape_bin"):
-            forbidden.add(b["shape_bin"])
+        if other != ob.prompt and know.different(ob.prompt, other) and b.get("shape_bin") and own.get("shape_bin") and b["shape_bin"] != own["shape_bin"]:
+            forbidden.add(b["shape_bin"])                                     # R-25: two bodies may share a bin, so a name without a bin excludes nothing
     excluded = []
--- pilot/tests/test_agent_persist.py
@@ -40,3 +40,3 @@
     excluded = apply_bindings(ob, k, PAIRS)
-    assert excluded == [bottle.id] and ob.name_class == "confusable_unbound" and ob.leader()[0] is can
+    assert excluded == [] and ob.name_class == "confusable_unbound"                # no bin of its own: the other's bin forbids nothing (two bodies may share a bin)
     k.bind("tomato sauce", "medium", ["ketchup"], {})
```

In words: the forbidden-bin clause of `apply_bindings` now needs the name's own bound bin to exist (`own.get("shape_bin")`) and to differ from the other name's bin; a name without a bin of its own excludes nothing. New docstring and a comment line as in the brief.

### Covering test

`test_apply_bindings_excludes_contradicting_shapes`, first assertion (the rest of the test is unchanged): ketchup is bound to `tall` and declared different from tomato sauce; tomato sauce has no binding; its belief holds a tall bottle (hd 5.0) and a medium can (hd 1.3). Now `excluded == []` and `ob.name_class == "confusable_unbound"`; before, the bottle was excluded through the other name's bin. The unchanged second half still passes: after `bind("tomato sauce", "medium", ...)` the tall bottle is excluded through the name's own bin (`["tomato_sauce_1#0"]`, class `bound`).

### Commands and output

RED: the amended test first, against the old `knowledge.py`. Command: `pilot/run.sh pytest tests/test_agent_persist.py -q`

```
>       assert excluded == [] and ob.name_class == "confusable_unbound"                # no bin of its own: the other's bin forbids nothing (two bodies may share a bin)
E       AssertionError: assert (['tomato_sauce_1#0'] == []
E         
E         Left contains one more item: 'tomato_sauce_1#0'
E         Use -v to get more diff)
FAILED tests/test_agent_persist.py::test_apply_bindings_excludes_contradicting_shapes
1 failed, 7 passed in 0.35s
```

GREEN after the amended `knowledge.py`. Commands: `pilot/run.sh pytest tests/test_agent_persist.py -q`, then the brief's Step 5 command `pilot/run.sh pytest tests/test_agent_persist.py tests/test_agent_belief.py -q`

```
........                                                                 [100%]
8 passed in 0.28s
.......................                                                  [100%]
23 passed in 0.57s
```

Fast suite, once. Command: `pilot/run.sh pytest tests -q` (exit 0, 44 s wall)

```
.....................................................................s.. [ 20%]
............................................ssss........................ [ 41%]
..s....................................ssssssssssssssssss............... [ 61%]
................sss..................................................... [ 82%]
..............sss....ss......s.ssssssssssssss..sssss.........            [100%]
...
297 passed, 52 skipped, 5 warnings in 42.56s
```

297 passed, 52 skipped, as the ruling expects (the suite now includes Tasks 4-8); the 5 warnings are the same pre-existing DeprecationWarnings.

### Self-review

- Exhaustive comparison of the old and the new `apply_bindings` (scratch script `probe_fix2.py`, outside the repository; the old module is loaded from snapshot `task-3-fix1`): 4200 configurations = own binding (absent, or bin `None`, `flat`, `medium`, `tall`) x the other name's binding (same five options) x declared different (no, yes) x 1 to 3 candidates over the bins `None`, `flat`, `medium`, `tall`. The new code equals the reference rule "exclude a candidate whose bin differs from the name's own bound bin, nothing when the name has no bin" in 4200 of 4200; the old code equalled it in 3930 of 4200. The 270 configurations that differ are exactly those with no own bin, a different-declared other name that has a bin, and a candidate in that bin; in all 270 the new code excludes nothing. Example (milk ~ orange juice shape): own binding absent, other bound `medium`, declared different, one `medium` candidate: old excludes `A_1#0`, new excludes `[]`. `ob.name_class` is the same in old and new in all 4200.
- Callers read, not touched: `routines.py` calls `apply_bindings` at line 123 (`ground_home`) and line 329 (`clarify_pair`, right after the `bind` calls whose bin is `None` for a name that answered `none`). With the fix, such a name gets no exclusion from the pair, and its own-bin exclusion applies only if it has a bin.
- The spec's Section 7 (line 226) already carries the aligned wording ("... while its own bound bin differs ... a name without a bin excludes nothing").
- Files: only `knowledge.py` and `test_agent_persist.py` changed against `task-3-fix1`. `task-3-fix2` is a copy of the whole trees, so it also contains the files of Tasks 4-8 as they were at snapshot time; a whole-tree diff against `task-3-fix1` therefore shows more than these two files.

### Observation (does not block)

After this change the declared-different clause of `apply_bindings` never excludes anything the name's own-bin clause has not already excluded. For a name with a bin, every bin in `forbidden` differs from the name's own bin, so a candidate in it is excluded by the own-bin test; for a name without a bin the clause is off. The 4200-configuration run is the evidence (new code equals the own-bin-only rule everywhere). The code keeps the clause because the brief states it and the spec's wording names it; it now acts as documentation. `Knowledge.different` and `distinct_pairs` are unaffected and still serve the other consumers (the clarification record and budget guard).
