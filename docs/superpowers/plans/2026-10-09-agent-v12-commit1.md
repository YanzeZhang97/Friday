# Agent v1.2 commit 1: zero-behaviour seam refactor + equivalence gate — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Reshape the v1.1 agent code into the v1.2 memory-system shape (executor records with agent-visible fields only, a skill registry, per-entry dependency stamps, an episode log and memory switches, a CORE/ADAPTER module split, offline memory statistics, and the two gate tools) while every agent decision and every agent-visible output stays identical to v1.1, proven by gate G-0 of the v1.2 pre-declaration.

**Architecture:** Nothing in the decision path changes. New modules sit beside the old ones: `records.py` projects the executor's `CallRecord` onto agent-visible phases; `registry.py` dispatches the nine routines by name, resolving `routines.<name>` at call time so the tests' 73 `monkeypatch.setattr(R, …)` sites keep working; `stamps.py` writes a sidecar next to an untouched `capability.json`; `replay.py` is a transport under the two perception clients that records or replays server answers by content hash; `equiv.py` compares two run directories after removing the wall-clock fields B-0016 verified. The driver `run_agent.py` gains flags that change nothing by default. The gate re-runs a prefix of the v1.1 configuration through the replay cache and compares it with the v1.1 outputs field by field.

**Tech Stack:** Python 3 (the ASPIRE `.venv-libero` interpreter through `pilot/run.sh`), numpy, scipy, requests, MuJoCo/LIBERO through `cap_pilot.scene` (gate runs only), pytest (`pilot/run.sh pytest tests -q`).

**Spec:** `docs/superpowers/specs/2026-10-08-memory-system-v12-design.md` §5.1 (commit 1), §1.2 (the entry and the stamp read rule), §2.1 (the common record), §1.4 (executed checks vs guards); gate G-0 in `docs/capability-agent-v12-predeclaration.md` (Gates table); the exclusion list and cache rules in `docs/agents/agent-b.md` B-0016; the engineering basis in `docs/brainstorm/2026-10-08-general-architecture/r2_E.md` §③ and README §6.1 item 3.

## Global Constraints

- **Truth is evaluation-only.** No agent-visible record (steps.jsonl, plans.jsonl, store/*, episodes.jsonl, stamps.json, meta.json) may carry a key containing `true`, `truth` or `err`; `cap_pilot.agent.persist.guard_record` is applied to every new record before it is written (as v1.1).
- **Zero behaviour change.** Default flags reproduce v1.1 exactly: B0 and B1 byte-identical to `outputs/pilot/agent11_*` after the excluded fields, B2 decision-identical through the replay cache (pre-declaration G-0). No arm, seed, order, budget, prior, weight or cost changes. `steps.jsonl`, `plans.jsonl`, `steps.eval.jsonl`, `plans.eval.jsonl`, `calls.eval.jsonl`, `store/cases.jsonl`, `store/capability.json`, `store/knowledge_*.json`, `store/corrector.json`, `order.json` and `images/` keep their v1.1 fields and order; new data goes only into new files (`store/episodes.jsonl`, `store/stamps.json`) and new `meta.json` keys.
- **`outputs/pilot/agent11_*` and `outputs/pilot/agent_*` are final data: read-only.** Gate runs write to `outputs/pilot/c1gate_*` and the cache to `outputs/pilot/perception_cache_v11/` (all git-ignored).
- **Servers:** one Molmo client at a time; never restart SAM3 (:8114) or Molmo (:8122); tell the user before any GPU use (recording runs). Replay runs need no server (an EGL context only).
- **Shared working tree.** Agent B works in the same checkout on `main` (new modules only: `docs/capability-drawer-probe-design.md` §0). No branch switching, no `git stash`, no reset. Commit on `main` after every task with `git -c user.name="Agent A" -c user.email="yzhan361@uic.edu" commit`, message prefix `[A]`, ending with `Co-Authored-By: Claude Fable 5.1 <noreply@anthropic.com>` and `Claude-Session: https://claude.ai/code/session_01XkdSP8MjioWUzvFtZHxzBh`. `git add` only the files named in the task (never `git add -A`: B's untracked files are B's).
- **Tests:** `pilot/run.sh pytest tests -q` must stay green after every task (baseline at v1.1: 339 passed, 52 skipped; 122 of them in `tests/test_agent_*.py`). The spec's "41 tests" is a stale count; the plan fixes the spec line in Task 10.
- **`test_agent_stats.py:194` executes `scripts/run_agent.py` with `runpy` in the fast suite**, so every import added to `run_agent.py` must import without a simulator or a server.
- **Ledger:** `.superpowers/sdd/2026-10-09-agent-v12-c1/progress.md` records each task's start, test output and commit hash (the project's SDD practice).
- **Module hashes change.** Every pinned file edited here changes the whole-store `version`; a v1.1 store loads read-only (`persist.py:50-51`); that is expected and is exercised by the gate.

## Review Focus

1. **A replay miss during a gate run must fail, never fall back to a live server** (B-0016 rule 2); otherwise the gate measures something else. Pinned by `test_replay_miss_raises_and_never_posts` (Task 2).
2. **Turning the episode log on must not change `steps.jsonl` by one byte.** Pinned by `test_episode_log_leaves_step_record_unchanged` (Task 7).
3. **A `--store-init` store from another module version, with or without a sidecar, must load read-only and run.** Pinned by `test_store_init_without_sidecar_reports_and_runs` (Task 6) and gate step 4 (Task 10).
4. **An unknown memory kind on the command line must be rejected, and the default switches must leave the table, the corrector and the knowledge exactly as v1.1.** Pinned by `test_memory_switches_default_is_identity` and `test_memory_off_rejects_unknown_kind` (Task 8).
5. **The comparison must fail closed when a side lacks a state, a row or an image the other has** (a truncated run must never compare as identical). Pinned by `test_prefix_fails_closed_when_a_state_is_missing` (Task 1).

---

## File structure

| path | responsibility | new / modified |
|---|---|---|
| `pilot/cap_pilot/equiv.py` | pure logic: path patterns, stripping excluded fields, row selection by state, file and image comparison, `compare_runs` | new |
| `pilot/scripts/compare_equiv.py` | CLI over `equiv.compare_runs`; exit 0 only on IDENTICAL | new |
| `pilot/cap_pilot/replay.py` | `cache_key`, `LiveTransport`, `RecordingTransport`, `ReplayTransport`, `CacheMiss` | new |
| `pilot/cap_pilot/perception.py` | `Sam3Client(..., transport=None)`, `_post` | modified (lines 225-271) |
| `pilot/cap_pilot/grounding.py` | `MolmoClient(..., transport=None)`, `_post` | modified (lines 82-110) |
| `pilot/cap_pilot/agent/marked.py` | `chat_payload`, transport-aware `ask` | modified (lines 70-81) |
| `pilot/cap_pilot/agent/records.py` | `PhaseRecord`, `RunRecord`, `run_record_from_call`, `evidence_from_run` | new |
| `pilot/cap_pilot/agent/routines.py` | `physical_evidence` derived from the RunRecord; `Context.use_bindings`, `Context.learn_knowledge`; knowledge writes gated | modified |
| `pilot/cap_pilot/agent/registry.py` | `SkillSpec`, `SKILLS`, `Registry`, `DEFAULT` | new |
| `pilot/cap_pilot/agent/loop.py` | dispatch through the registry; run records; episode rows; memory switches | modified |
| `pilot/cap_pilot/agent/decide.py` | `trace=` on both policies | modified |
| `pilot/cap_pilot/agent/capability.py` | `off_routines` | modified |
| `pilot/cap_pilot/agent/stamps.py` | stamps, read rule, report | new |
| `pilot/cap_pilot/agent/persist.py` | `save_stamps`, `load_stamps`, `append_episode` | modified |
| `pilot/scripts/run_agent.py` | PINNED groups, cache flags, memory flags, stamps, episode plumbing, meta keys | modified |
| `pilot/cap_pilot/memory_stats.py`, `pilot/scripts/analyze_memory.py` | held-out log-loss, permutation replay, composition residual | new |
| `pilot/tests/test_equiv.py`, `test_replay.py`, `test_agent_records.py`, `test_agent_registry.py`, `test_run_agent_pinned.py`, `test_agent_stamps.py`, `test_agent_episodes.py`, `test_agent_memory_switches.py`, `test_memory_stats.py` | one test file per new unit | new |
| `.superpowers/sdd/2026-10-09-agent-v12-c1/progress.md` | ledger | new |
| `docs/capability-agent-v12-commit1-gate.md` | gate report | new (Task 10) |

Task order: 1 (comparison tool) and 2 (replay transport) first, because the gate's recording runs need only Task 2's code and can be scheduled on the GPU while Tasks 3-9 proceed; 3 → 4 → 5 → 6 → 7 → 8 → 9 build on each other; 10 is the gate.

---

### Task 1: Normalised run comparison (`equiv.py`, `compare_equiv.py`)

**Files:**
- Create: `pilot/cap_pilot/equiv.py`
- Create: `pilot/scripts/compare_equiv.py`
- Create: `pilot/tests/test_equiv.py`
- Create: `.superpowers/sdd/2026-10-09-agent-v12-c1/progress.md`

**Interfaces:**
- Consumes: the run directory layout of `scripts/run_agent.py` (`meta.json`, `order.json`, six JSONL files, `store/*.json`, `images/*.png`); row keys `layout_id`, `k` (every JSONL row) and `call_id = f"{layout_id}-{k}-{plan}-{ci}"` (cases rows).
- Produces: `equiv.compare_runs(a: str, b: str, cross_version: bool = False, prefix: bool = False, images: bool = True) -> Report` with `Report.identical: bool`, `Report.files: dict[str, dict[str, int]]` (differing paths and counts per file), `Report.notes: list[str]`; `equiv.strip(obj, patterns) -> obj`; `equiv.EXCLUDE`, `equiv.EXCLUDE_CROSS_VERSION`, `equiv.ALLOWED_NEW_KEYS`. CLI `scripts/compare_equiv.py --a DIR --b DIR [--cross-version] [--prefix] [--no-images] [--out report.json]`, exit 0 iff identical. Task 10 uses the CLI; nothing else imports `equiv`.

- [ ] **Step 1: Create the ledger**

Write `.superpowers/sdd/2026-10-09-agent-v12-c1/progress.md`:

```markdown
# Ledger: agent v1.2 commit 1 (zero-behaviour seam refactor + gate G-0)
Plan: docs/superpowers/plans/2026-10-09-agent-v12-commit1.md. Spec: docs/superpowers/specs/2026-10-08-memory-system-v12-design.md §5.1.
Baseline (v1.1 tree, module version 37a2cc7b249f): fast suite 339 passed, 52 skipped.
| when (CDT) | task | what | tests | commit |
|---|---|---|---|---|
```

- [ ] **Step 2: Write the failing tests**

`pilot/tests/test_equiv.py`:

```python
import json, os
import pytest
from cap_pilot import equiv as E


def _write_jsonl(p, rows):
    with open(p, "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")


def _run_dir(root, name, states, started="2026-10-07 07:48:56", version="v", latency=0.1, wall=0.2, updated="t1", extra_meta=None):
    """A synthetic run: one step, one plan, one call and one case per state; states = [(layout_id, k), ...]."""
    d = os.path.join(root, name); os.makedirs(os.path.join(d, "store")); os.makedirs(os.path.join(d, "images"))
    meta = {"scene": "scene1", "arm": "B2", "started": started, "version": version, "code": {"agent/loop.py": version}, "ask_cost": 30.0}
    meta.update(extra_meta or {})
    json.dump(meta, open(os.path.join(d, "meta.json"), "w"))
    json.dump([{"state_index": i, "layout_id": l, "k": k} for i, (l, k) in enumerate(states)], open(os.path.join(d, "order.json"), "w"))
    steps, evals, plans, pevals, calls, cases = [], [], [], [], [], []
    for l, k in states:
        base = {"layout_id": l, "parent_id": l[0], "k": k, "scene": "scene1", "state_index": len(steps), "target_name": "t"}
        cid = f"{l}-{k}-direct-0"
        steps.append({**base, "plan": "direct", "call_id": cid, "actions": [{"routine": "VerifyMarked", "cost_s": 1.2, "result": {"grounding": {"used": "point", "latency_s": latency}},
                                                                            "answers": [{"letter": "A", "latency_s": latency}]}], "time_s": 1.2})
        evals.append({**base, "plan": "direct", "call_id": cid, "band": "near", "call_success": True})
        plans.append({**base, "plan": "direct", "success_agent": True, "time_s": 1.2})
        pevals.append({**base, "plan": "direct", "success": True})
        calls.append({**base, "plan": "direct", "call_id": cid, "plan_wall": wall, "rollout": {"all_ok": True, "wall": wall}, "stages": [{"name": "grasp_exec", "ok": True, "wall": wall}], "sim_seconds": 12.0})
        cases.append({"call_id": cid, "target": "t", "outcome": "failure", "actions": [{"answers": [{"latency_s": latency}]}], "version": version})
        open(os.path.join(d, "images", f"{l}-{k}_t_agentview_verify.png"), "wb").write(b"PNG" + f"{l}{k}".encode())
    _write_jsonl(os.path.join(d, "steps.jsonl"), steps); _write_jsonl(os.path.join(d, "steps.eval.jsonl"), evals)
    _write_jsonl(os.path.join(d, "plans.jsonl"), plans); _write_jsonl(os.path.join(d, "plans.eval.jsonl"), pevals)
    _write_jsonl(os.path.join(d, "calls.eval.jsonl"), calls); _write_jsonl(os.path.join(d, "store", "cases.jsonl"), cases)
    json.dump({"version": version, "n0": 10.0, "entries": [{"key": "Act.success|a=1", "alpha": 9.0, "beta": 1.0, "n": 10.0, "updated": updated}], "priors": {}}, open(os.path.join(d, "store", "capability.json"), "w"))
    json.dump({"version": version, "environment_id": "scene1", "state": {"obs": []}}, open(os.path.join(d, "store", "corrector.json"), "w"))
    json.dump({"version": version, "environment_id": "scene1", "corrector_reset": False}, open(os.path.join(d, "store", "meta.json"), "w"))
    json.dump({"environment_id": "scene1", "bindings": {"ketchup": {"shape_bin": "tall", "created": updated}}, "facts": {}, "extents": {}, "clarified": [], "version": version}, open(os.path.join(d, "store", "knowledge_scene1.json"), "w"))
    return d


STATES = [("l1", 0), ("l2", 1), ("l1", 2)]


def test_strip_removes_only_excluded_paths():
    obj = {"actions": [{"answers": [{"letter": "A", "latency_s": 0.3}], "result": {"grounding": {"used": "point", "latency_s": 0.4}}, "cost_s": 1.2}], "started": "x"}
    out = E.strip(obj, ("actions[].answers[].latency_s", "actions[].result.grounding.latency_s"))
    assert out == {"actions": [{"answers": [{"letter": "A"}], "result": {"grounding": {"used": "point"}}, "cost_s": 1.2}], "started": "x"}
    assert E.strip({"a": {"b": 1}, "c": 2}, ("a.*",)) == {"a": {}, "c": 2}


def test_identical_dirs_report_identical(tmp_path):
    a = _run_dir(tmp_path, "a", STATES); b = _run_dir(tmp_path, "b", STATES)
    rep = E.compare_runs(a, b)
    assert rep.identical and all(not v for v in rep.files.values())


def test_excluded_fields_are_ignored(tmp_path):
    a = _run_dir(tmp_path, "a", STATES); b = _run_dir(tmp_path, "b", STATES, started="2026-10-08 00:00:00", latency=0.9, wall=0.7, updated="t2")
    assert E.compare_runs(a, b).identical


def test_kept_field_difference_is_reported(tmp_path):
    a = _run_dir(tmp_path, "a", STATES); b = _run_dir(tmp_path, "b", STATES)
    rows = [json.loads(l) for l in open(os.path.join(b, "steps.jsonl"))]; rows[1]["actions"][0]["cost_s"] = 9.9
    _write_jsonl(os.path.join(b, "steps.jsonl"), rows)
    rep = E.compare_runs(a, b)
    assert not rep.identical and rep.files["steps.jsonl"] == {".actions[].cost_s": 1}


def test_cross_version_excludes_version_and_code_hashes(tmp_path):
    a = _run_dir(tmp_path, "a", STATES, version="v1"); b = _run_dir(tmp_path, "b", STATES, version="v2")
    assert not E.compare_runs(a, b).identical
    assert E.compare_runs(a, b, cross_version=True).identical


def test_allowed_new_meta_keys(tmp_path):
    a = _run_dir(tmp_path, "a", STATES); b = _run_dir(tmp_path, "b", STATES, extra_meta={"core_version": "abc", "perception_cache": {"mode": "replay"}})
    assert E.compare_runs(a, b).identical
    c = _run_dir(tmp_path, "c", STATES, extra_meta={"surprise": 1})
    rep = E.compare_runs(a, c); assert not rep.identical and ".surprise (missing one side)" in rep.files["meta.json"]


def test_prefix_compares_only_the_prefix_states(tmp_path):
    full = _run_dir(tmp_path, "full", STATES); pre = _run_dir(tmp_path, "pre", STATES[:2])
    rows = [json.loads(l) for l in open(os.path.join(full, "steps.jsonl"))]; rows[2]["time_s"] = 99.0      # a difference in the third state only
    _write_jsonl(os.path.join(full, "steps.jsonl"), rows)
    assert not E.compare_runs(pre, full).identical
    rep = E.compare_runs(pre, full, prefix=True)
    assert rep.identical and any("store files not compared" in n for n in rep.notes)


def test_prefix_fails_closed_when_a_state_is_missing(tmp_path):
    full = _run_dir(tmp_path, "full", STATES[:2]); pre = _run_dir(tmp_path, "pre", STATES)       # the "prefix" run has a state the reference lacks
    rep = E.compare_runs(pre, full, prefix=True)
    assert not rep.identical and any("missing" in k for k in rep.files["order.json"])
    short = _run_dir(tmp_path, "short", STATES[:2])
    rows = [json.loads(l) for l in open(os.path.join(short, "steps.jsonl"))][:1]; _write_jsonl(os.path.join(short, "steps.jsonl"), rows)   # a state without its step row
    assert not E.compare_runs(short, full, prefix=True).identical


def test_images_compared_by_hash(tmp_path):
    a = _run_dir(tmp_path, "a", STATES); b = _run_dir(tmp_path, "b", STATES)
    open(os.path.join(b, "images", "l1-0_t_agentview_verify.png"), "wb").write(b"other")
    rep = E.compare_runs(a, b); assert not rep.identical and rep.files["images"]["differ"] == 1
    assert E.compare_runs(a, b, images=False).identical
```

- [ ] **Step 3: Run the tests to verify they fail**

Run: `pilot/run.sh pytest tests/test_equiv.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'cap_pilot.equiv'`.

- [ ] **Step 4: Implement `equiv.py`**

```python
"""Normalised comparison of two agent run directories, the tool of gate G-0 (v1.2 pre-declaration): every file of a run is compared field by field after
removing the excluded paths (B-0016's verified list: wall-clock and latency fields, timestamps; across code versions also the module hashes), images by
md5. `prefix=True` compares only the states of run `a` (a `--limit` run against a full one): rows are selected by (layout_id, k) from a's order.json; the
store files are then skipped, because a full run keeps only its final store. Pure logic: no simulator, no numpy."""
from __future__ import annotations
import fnmatch, hashlib, json, os
from collections import Counter
from dataclasses import dataclass, field

# Excluded paths per file (B-0016 ①). "[]" matches a list index, "*" any one key.
EXCLUDE = {"calls.eval.jsonl": ("plan_wall", "rollout.wall", "stages[].wall"),
           "steps.jsonl": ("actions[].result.grounding.latency_s", "actions[].answers[].latency_s"),
           "store/cases.jsonl": ("actions[].result.grounding.latency_s", "actions[].answers[].latency_s"),
           "meta.json": ("started",), "store/capability.json": ("entries[].updated",), "store/knowledge_*.json": ("bindings.*.created",)}
# Across code versions the module hashes differ by construction (B-0016 ②).
EXCLUDE_CROSS_VERSION = {"meta.json": ("version", "code.*"), "store/capability.json": ("version",), "store/corrector.json": ("version",),
                         "store/meta.json": ("version",), "store/knowledge_*.json": ("version",), "store/cases.jsonl": ("version",)}
# Keys the v1.2 code adds to meta.json: allowed on one side only.
ALLOWED_NEW_KEYS = {"meta.json": ("core_version", "executor_version", "perception_version", "adapter_version", "pinned_core", "pinned_executor", "pinned_perception",
                                  "tool_tag", "perception_cache", "memory", "stamps", "stamps_read_rule", "family", "privileges")}
JSONL = ("steps.jsonl", "steps.eval.jsonl", "plans.jsonl", "plans.eval.jsonl", "calls.eval.jsonl", "store/cases.jsonl")
STORE_JSON = ("store/capability.json", "store/corrector.json", "store/meta.json")


def _tokens(pattern: str) -> list:
    out = []
    for seg in pattern.split("."):
        n = 0
        while seg.endswith("[]"):
            seg, n = seg[:-2], n + 1
        out.append(seg); out.extend(["[]"] * n)
    return out


def _match(pattern: str, path: tuple) -> bool:
    toks = _tokens(pattern)
    if len(toks) != len(path):
        return False
    for t, p in zip(toks, path):
        if t == "[]":
            if not isinstance(p, int):
                return False
        elif t != "*" and t != p:
            return False
    return True


def strip(obj, patterns: tuple, path: tuple = ()):
    """A copy of `obj` without the values at the excluded paths."""
    if isinstance(obj, dict):
        return {k: strip(v, patterns, path + (k,)) for k, v in obj.items() if not any(_match(p, path + (k,)) for p in patterns)}
    if isinstance(obj, list):
        return [strip(v, patterns, path + (i,)) for i, v in enumerate(obj)]
    return obj


def diff(a, b, path: str = "", out: Counter | None = None, allowed_new: tuple = ()) -> Counter:
    """Differing paths and their counts (fielddiff.py's walk); a key present on one side only counts unless `allowed_new` names it at the top level."""
    out = Counter() if out is None else out
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                if path == "" and k in allowed_new:
                    continue
                out[f"{path}.{k} (missing one side)"] += 1
            else:
                diff(a[k], b[k], f"{path}.{k}", out, allowed_new)
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            out[f"{path}[] (length)"] += 1
        for x, y in zip(a, b):
            diff(x, y, f"{path}[]", out, allowed_new)
    elif a != b:
        out[path] += 1
    return out


def patterns_for(rel: str, cross_version: bool) -> tuple:
    pats = ()
    for table in ((EXCLUDE, EXCLUDE_CROSS_VERSION) if cross_version else (EXCLUDE,)):
        for glob, p in table.items():
            if fnmatch.fnmatch(rel, glob):
                pats += tuple(p)
    return pats


def _load_jsonl(p: str) -> list:
    with open(p) as f:
        return [json.loads(l) for l in f if l.strip()]


def jobs_of(order_path: str) -> list:
    return [(e["layout_id"], int(e["k"])) for e in json.load(open(order_path))]


def _state_of(row: dict, rel: str) -> tuple:
    if "layout_id" in row and "k" in row:
        return (row["layout_id"], int(row["k"]))
    cid = row["call_id"]                                       # cases rows: f"{layout_id}-{k}-{plan}-{ci}"
    l, k, _plan, _ci = cid.rsplit("-", 3)
    return (l, int(k))


def select_rows(rows: list, jobs: set, rel: str) -> list:
    return [r for r in rows if _state_of(r, rel) in jobs]


@dataclass
class Report:
    files: dict = field(default_factory=dict)
    notes: list = field(default_factory=list)

    @property
    def identical(self) -> bool:
        return all(not v for v in self.files.values())


def _md5dir(d: str) -> dict:
    out = {}
    for root, _, files in os.walk(d):
        for f in files:
            p = os.path.join(root, f); out[os.path.relpath(p, d)] = hashlib.md5(open(p, "rb").read()).hexdigest()
    return out


def compare_runs(a: str, b: str, cross_version: bool = False, prefix: bool = False, images: bool = True) -> Report:
    rep = Report()
    knowledge = sorted(f for f in os.listdir(os.path.join(a, "store")) if f.startswith("knowledge_")) if os.path.isdir(os.path.join(a, "store")) else []
    json_files = ["meta.json"] + ([] if prefix else list(STORE_JSON) + [f"store/{f}" for f in knowledge])
    jobs = None
    if prefix:
        ja, jb = jobs_of(os.path.join(a, "order.json")), jobs_of(os.path.join(b, "order.json"))
        c = Counter()
        if jb[:len(ja)] != ja:
            c["order prefix differs or a state is missing on the reference side"] += 1
        rep.files["order.json"] = dict(c); jobs = set(ja)
        rep.notes.append(f"prefix mode: {len(ja)} states of {os.path.basename(a)}; store files not compared")
    else:
        json_files.append("order.json")
    for rel in json_files:
        fa, fb = os.path.join(a, rel), os.path.join(b, rel)
        if not (os.path.exists(fa) and os.path.exists(fb)):
            rep.files[rel] = {"(missing on a side)": 1}; continue
        pats = patterns_for(rel, cross_version)
        rep.files[rel] = dict(diff(strip(json.load(open(fa)), pats), strip(json.load(open(fb)), pats), allowed_new=ALLOWED_NEW_KEYS.get(rel, ())))
    for rel in JSONL:
        fa, fb = os.path.join(a, rel), os.path.join(b, rel)
        if not (os.path.exists(fa) and os.path.exists(fb)):
            rep.files[rel] = {"(missing on a side)": 1}; continue
        pats = patterns_for(rel, cross_version)
        ra, rb = _load_jsonl(fa), _load_jsonl(fb)
        if jobs is not None:
            ra, rb = select_rows(ra, jobs, rel), select_rows(rb, jobs, rel)
        c = Counter()
        if len(ra) != len(rb):
            c[f"(row count {len(ra)} vs {len(rb)})"] += 1
        for x, y in zip(ra, rb):
            diff(strip(x, pats), strip(y, pats), "", c)
        rep.files[rel] = dict(c)
    if images:
        ia, ib = _md5dir(os.path.join(a, "images")), _md5dir(os.path.join(b, "images"))
        names = set(ia) if prefix else set(ia) | set(ib)
        c = Counter()
        for n in sorted(names):
            if n not in ia or n not in ib:
                c["only one side"] += 1
            elif ia[n] != ib[n]:
                c["differ"] += 1
        rep.files["images"] = dict(c)
    return rep
```

`pilot/scripts/compare_equiv.py`:

```python
"""Gate G-0: compare two agent run directories after B-0016's excluded fields. Usage:
  pilot/run.sh python scripts/compare_equiv.py --a ../outputs/pilot/c1gate_replay_scene1_B0 --b ../outputs/pilot/agent11_scene1_B0 --prefix --cross-version
Exit 0 only when IDENTICAL. `--prefix`: `--a` is a --limit run; only its states are compared and the store files are skipped."""
from __future__ import annotations
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot.equiv import compare_runs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--a", required=True); ap.add_argument("--b", required=True)
    ap.add_argument("--cross-version", action="store_true"); ap.add_argument("--prefix", action="store_true"); ap.add_argument("--no-images", action="store_true")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    rep = compare_runs(os.path.abspath(a.a), os.path.abspath(a.b), cross_version=a.cross_version, prefix=a.prefix, images=not a.no_images)
    print(f"== {os.path.basename(a.a)} vs {os.path.basename(a.b)} (cross_version={a.cross_version}, prefix={a.prefix}) ==")
    for rel, c in rep.files.items():
        print(f"{rel:28s} -> {'identical' if not c else c}")
    for n in rep.notes:
        print("note:", n)
    print("IDENTICAL" if rep.identical else "DIFFERENT")
    if a.out:
        json.dump({"a": a.a, "b": a.b, "cross_version": a.cross_version, "prefix": a.prefix, "identical": rep.identical, "files": rep.files, "notes": rep.notes}, open(a.out, "w"), indent=1)
    sys.exit(0 if rep.identical else 1)


if __name__ == "__main__":
    main()
```

- [ ] **Step 5: Run the tests to verify they pass**

Run: `pilot/run.sh pytest tests/test_equiv.py -q`
Expected: `9 passed`.

- [ ] **Step 6: Validate the exclusion list on the real v1.1 pairs (read-only)**

Run:
```bash
pilot/run.sh python scripts/compare_equiv.py --a ../outputs/pilot/agent11_scene2_B2 --b ../outputs/pilot/agent11_scene2_B2rep
pilot/run.sh python scripts/compare_equiv.py --a ../outputs/pilot/agent11_scene1_B2 --b ../outputs/pilot/agent11_scene1_B2rep
ls ../outputs/pilot | grep -E '^agent_scene[12]_B[01]$' && pilot/run.sh python scripts/compare_equiv.py --a ../outputs/pilot/agent_scene2_B0 --b ../outputs/pilot/agent11_scene2_B0 --cross-version
```
Expected: `IDENTICAL` for every pair (B-0016 ① and ②: B2 vs B2rep differ only in the excluded fields; v1 vs v1.1 B0 differ only in version, code hashes and the excluded fields). If a pair prints DIFFERENT, the exclusion list is wrong or incomplete: fix `EXCLUDE`, never the data, and record the finding in the ledger.

- [ ] **Step 7: Full suite and commit**

Run: `pilot/run.sh pytest tests -q`
Expected: `348 passed, 52 skipped` (339 + 9).

```bash
git add pilot/cap_pilot/equiv.py pilot/scripts/compare_equiv.py pilot/tests/test_equiv.py .superpowers/sdd/2026-10-09-agent-v12-c1/progress.md
git -c user.name="Agent A" -c user.email="yzhan361@uic.edu" commit -F - <<'MSG'
[A] v1.2 commit 1, task 1: normalised run comparison (cap_pilot.equiv, scripts/compare_equiv.py) with B-0016's exclusions; validated on B2/B2rep and v1/v1.1 B0

Co-Authored-By: Claude Fable 5.1 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01XkdSP8MjioWUzvFtZHxzBh
MSG
```
Append the ledger row (time, "task 1", the real-data results, the test count, the commit hash).

---

### Task 2: Record-replay perception transport (`replay.py`, client hooks, driver flags)

**Files:**
- Create: `pilot/cap_pilot/replay.py`
- Modify: `pilot/cap_pilot/perception.py:225-271` (`Sam3Client`)
- Modify: `pilot/cap_pilot/grounding.py:82-110` (`MolmoClient`)
- Modify: `pilot/cap_pilot/agent/marked.py:70-81` (`ask`)
- Modify: `pilot/scripts/run_agent.py` (argparse block lines 57-64, client construction line 71, meta line 102-107, the final print)
- Create: `pilot/tests/test_replay.py`

**Interfaces:**
- Consumes: `Sam3Client.segment/segment_point/alive`, `MolmoClient.point/alive`, `marked.ask` (the only four places that reach a server in an agent run; `priors.ask_text` keeps its own JSON file cache and is never called by a gate run, both vocabularies are cached in `outputs/pilot/agent_language_priors.json`).
- Produces: `replay.cache_key(path: str, payload: dict, tag: str) -> str` (sha1 hex); `replay.LiveTransport().post(url, payload, timeout) -> (status: int, body: dict | None)` and `.get_ok(url, timeout) -> bool`; `replay.RecordingTransport(root, tag)` (same methods; stores every answer); `replay.ReplayTransport(root, tag)` (answers from the store; `CacheMiss` on a miss; `get_ok` always True); `replay.CacheMiss(RuntimeError)`. `Sam3Client(url, timeout, transport=None)` and `MolmoClient(url, model, timeout, transport=None)` route through `self.transport` when given, else through `requests` exactly as v1.1. `marked.chat_payload(model, rgb, text, max_tokens) -> dict`. Driver flags `--perception-cache DIR --cache-mode off|record|replay --tool-tag TAG`; `meta.json["perception_cache"] = {"mode", "dir", "tag"}`. Task 10 uses the flags.

- [ ] **Step 1: Write the failing tests**

`pilot/tests/test_replay.py`:

```python
import gzip, json, os, base64
import numpy as np
import pytest
from cap_pilot import replay as RP


class _Resp:
    def __init__(self, status, body):
        self.status_code, self._body = status, body

    def json(self):
        return self._body


def _payload(prompt="ketchup", img=b"x" * 1000):
    return {"image_base64": base64.b64encode(img).decode(), "text_prompt": prompt}


def test_cache_key_depends_on_payload_path_and_tag_not_host():
    k = RP.cache_key("/segment", _payload(), "sam3=a;molmo=b")
    assert k == RP.cache_key("/segment", _payload(), "sam3=a;molmo=b") and len(k) == 40
    assert k != RP.cache_key("/segment", _payload(prompt="mustard"), "sam3=a;molmo=b")
    assert k != RP.cache_key("/segment", _payload(img=b"y" * 1000), "sam3=a;molmo=b")
    assert k != RP.cache_key("/segment_point", _payload(), "sam3=a;molmo=b")
    assert k != RP.cache_key("/segment", _payload(), "sam3=c;molmo=b")
    assert RP.path_of("http://127.0.0.1:8114/segment") == "/segment" and RP.path_of("http://10.0.0.5:9/segment") == "/segment"


def test_recording_stores_answer_and_replay_returns_it(tmp_path, monkeypatch):
    calls = []

    def fake_post(url, json=None, timeout=None):
        calls.append(url); return _Resp(200, {"results": [{"mask_base64": "AA==", "shape": [1, 1], "box": [0, 0, 1, 1], "score": 0.5, "label": "ketchup"}]})
    monkeypatch.setattr(RP.requests, "post", fake_post)
    rec = RP.RecordingTransport(str(tmp_path / "cache"), "sam3=a;molmo=b")
    status, body = rec.post("http://127.0.0.1:8114/segment", _payload(), (5, 120))
    assert status == 200 and body["results"][0]["label"] == "ketchup" and len(calls) == 1
    status2, body2 = rec.post("http://127.0.0.1:8114/segment", _payload(), (5, 120))                 # record mode always asks the server and checks the answer repeats
    assert (status2, body2) == (status, body) and len(calls) == 2 and rec.counts == {"stored": 1, "repeated": 1}
    monkeypatch.setattr(RP.requests, "post", lambda *a, **k: pytest.fail("replay must not post"))
    rep = RP.ReplayTransport(str(tmp_path / "cache"), "sam3=a;molmo=b")
    assert rep.post("http://other-host:1/segment", _payload(), (5, 120)) == (200, body) and rep.counts == {"hits": 1}
    assert rep.get_ok("http://other-host:1/health", 3.0) is True
    assert json.load(open(tmp_path / "cache" / "cache_meta.json"))["tag"] == "sam3=a;molmo=b"


def test_replay_miss_raises_and_never_posts(tmp_path, monkeypatch):
    RP.RecordingTransport(str(tmp_path / "cache"), "t")                       # an empty cache with a tag
    monkeypatch.setattr(RP.requests, "post", lambda *a, **k: pytest.fail("replay must not post"))
    rep = RP.ReplayTransport(str(tmp_path / "cache"), "t")
    with pytest.raises(RP.CacheMiss):
        rep.post("http://127.0.0.1:8114/segment", _payload(), (5, 120))


def test_replay_refuses_another_tag_and_recording_detects_nondeterminism(tmp_path, monkeypatch):
    answers = iter([_Resp(200, {"a": 1}), _Resp(200, {"a": 2})])
    monkeypatch.setattr(RP.requests, "post", lambda *a, **k: next(answers))
    rec = RP.RecordingTransport(str(tmp_path / "cache"), "t")
    rec.post("http://h/segment", _payload(), (5, 120))
    with pytest.raises(RuntimeError, match="not deterministic"):
        rec.post("http://h/segment", _payload(), (5, 120))
    with pytest.raises(RuntimeError, match="tag"):
        RP.ReplayTransport(str(tmp_path / "cache"), "other")


def test_non_200_answers_are_recorded_as_none(tmp_path, monkeypatch):
    monkeypatch.setattr(RP.requests, "post", lambda *a, **k: _Resp(500, None))
    rec = RP.RecordingTransport(str(tmp_path / "cache"), "t")
    assert rec.post("http://h/segment", _payload(), (5, 120)) == (500, None)
    assert RP.ReplayTransport(str(tmp_path / "cache"), "t").post("http://h/segment", _payload(), (5, 120)) == (500, None)


def test_sam3_and_molmo_clients_use_the_transport(tmp_path, monkeypatch):
    from cap_pilot.perception import Sam3Client
    from cap_pilot.grounding import MolmoClient
    from cap_pilot.agent import marked
    mask = base64.b64encode(np.array([[1, 0], [0, 1]], np.uint8).tobytes()).decode()
    stored = {"/segment": {"results": [{"mask_base64": mask, "shape": [2, 2], "box": [0, 0, 1, 1], "score": 0.7, "label": "ketchup"}]},
              "/segment_point": {"masks_shape": [1, 2, 2], "masks_base64": mask, "masks_dtype": "uint8", "scores": [0.9]},
              "/v1/chat/completions": {"choices": [{"message": {"content": "<points coords=\"1 1 3 3\">ketchup</points>"}}]}}
    monkeypatch.setattr(RP.requests, "post", lambda url, json=None, timeout=None: _Resp(200, stored[RP.path_of(url)]))
    rec = RP.RecordingTransport(str(tmp_path / "cache"), "t")
    rgb = np.zeros((4, 4, 3), np.uint8)
    sam = Sam3Client("http://127.0.0.1:8114", transport=rec); mol = MolmoClient("http://127.0.0.1:8122/v1", transport=rec)
    seg = sam.segment(rgb, "ketchup"); pt = sam.segment_point(rgb, (1, 1)); ans = mol.point(rgb, "ketchup"); txt, _ = marked.ask(mol, rgb, "which?", 16)
    assert seg[0]["label"] == "ketchup" and seg[0]["mask"].dtype == bool and pt[0]["score"] == 0.9 and ans.xy is not None and "ketchup" in txt
    monkeypatch.setattr(RP.requests, "post", lambda *a, **k: pytest.fail("replay must not post"))
    rep = RP.ReplayTransport(str(tmp_path / "cache"), "t")
    sam2 = Sam3Client("http://127.0.0.1:8114", transport=rep); mol2 = MolmoClient("http://127.0.0.1:8122/v1", transport=rep)
    assert sam2.alive() and mol2.alive()
    assert sam2.segment(rgb, "ketchup")[0]["label"] == "ketchup" and sam2.segment_point(rgb, (1, 1))[0]["score"] == 0.9
    assert mol2.point(rgb, "ketchup").xy == ans.xy and marked.ask(mol2, rgb, "which?", 16)[0] == txt and rep.counts["hits"] == 4


def test_chat_payload_is_the_v11_marked_payload():
    from cap_pilot.agent import marked
    p = marked.chat_payload("m", np.zeros((2, 2, 3), np.uint8), "hello", 16)
    assert list(p) == ["model", "messages", "max_tokens", "temperature", "stop"] and p["stop"] == ["<|endoftext|>"] and p["temperature"] == 0.0
    assert p["messages"][0]["content"][0] == {"type": "text", "text": "hello"} and p["messages"][0]["content"][1]["image_url"]["url"].startswith("data:image/png;base64,")
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `pilot/run.sh pytest tests/test_replay.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'cap_pilot.replay'`.

- [ ] **Step 3: Implement `replay.py`**

```python
"""Record-replay transport under the perception clients (spec §5.1 item 4; B-0016's cache rules): the key is the content hash of the full request (the
endpoint path, every payload field, the image bytes) plus the tool tag naming the models and servers; a replay miss fails and never falls back to a live
server; record mode always asks the server and fails when an answer does not repeat. Answers are stored gzip-compressed under <root>/<key[:2]>/<key>.json.gz."""
from __future__ import annotations
import gzip, hashlib, json, os
from urllib.parse import urlsplit
import requests


class CacheMiss(RuntimeError):
    """A replay run asked for an answer the cache does not hold: the run is not the recorded one (or the cache is incomplete)."""


def path_of(url: str) -> str:
    return urlsplit(url).path


def _shrink(v):
    if isinstance(v, str) and len(v) > 256:
        return "sha1:" + hashlib.sha1(v.encode("utf-8")).hexdigest()
    if isinstance(v, dict):
        return {k: _shrink(x) for k, x in v.items()}
    if isinstance(v, list):
        return [_shrink(x) for x in v]
    return v


def cache_key(path: str, payload: dict, tag: str) -> str:
    canon = json.dumps({"path": path, "tag": tag, "payload": _shrink(payload)}, sort_keys=True, separators=(",", ":"))
    return hashlib.sha1(canon.encode("utf-8")).hexdigest()


class LiveTransport:
    def post(self, url: str, payload: dict, timeout) -> tuple:
        r = requests.post(url, json=payload, timeout=timeout)
        return r.status_code, (r.json() if r.status_code == 200 else None)

    def get_ok(self, url: str, timeout, want: int | None = None) -> bool:
        try:
            r = requests.get(url, timeout=timeout)
        except requests.RequestException:
            return False
        return True if want is None else r.status_code == want


class _Store:
    def __init__(self, root: str, tag: str, create: bool):
        self.root, self.tag = root, tag
        meta = os.path.join(root, "cache_meta.json")
        if os.path.exists(meta):
            m = json.load(open(meta))
            if m.get("tag") != tag:
                raise RuntimeError(f"cache tag {m.get('tag')!r} does not match --tool-tag {tag!r}")
        elif create:
            os.makedirs(root, exist_ok=True); json.dump({"tag": tag}, open(meta, "w"))
        else:
            raise RuntimeError(f"no cache at {root}")

    def _path(self, key: str) -> str:
        return os.path.join(self.root, key[:2], key + ".json.gz")

    def load(self, key: str):
        p = self._path(key)
        if not os.path.exists(p):
            return None
        with gzip.open(p, "rt", encoding="utf-8") as f:
            return json.load(f)

    def save(self, key: str, rec: dict) -> None:
        p = self._path(key); os.makedirs(os.path.dirname(p), exist_ok=True)
        with gzip.open(p, "wt", encoding="utf-8") as f:
            json.dump(rec, f)


class RecordingTransport(LiveTransport):
    def __init__(self, root: str, tag: str):
        self.store, self.tag = _Store(root, tag, create=True), tag
        self.counts = {"stored": 0, "repeated": 0}

    def post(self, url: str, payload: dict, timeout) -> tuple:
        key = cache_key(path_of(url), payload, self.tag)
        status, body = super().post(url, payload, timeout)
        rec = {"path": path_of(url), "status": status, "json": body}
        old = self.store.load(key)
        if old is None:
            self.store.save(key, rec); self.counts["stored"] += 1
        elif old == rec:
            self.counts["repeated"] += 1
        else:
            raise RuntimeError(f"server answer for {path_of(url)} key {key[:12]} is not deterministic")
        return status, body


class ReplayTransport:
    def __init__(self, root: str, tag: str):
        self.store, self.tag = _Store(root, tag, create=False), tag
        self.counts = {"hits": 0}

    def post(self, url: str, payload: dict, timeout) -> tuple:
        key = cache_key(path_of(url), payload, self.tag)
        rec = self.store.load(key)
        if rec is None:
            raise CacheMiss(f"{path_of(url)} key {key[:12]} is not in {self.store.root}")
        self.counts["hits"] += 1
        return rec["status"], rec["json"]

    def get_ok(self, url: str, timeout, want: int | None = None) -> bool:
        return True
```

- [ ] **Step 4: Route the two clients and `marked.ask` through the transport**

`perception.py`, `Sam3Client` (replace lines 228-271; the live path is byte-for-byte v1.1's behaviour):

```python
    def __init__(self, url: str = "http://127.0.0.1:8114", timeout=(5.0, 120.0), transport=None):
        self.url, self.timeout, self.transport = url.rstrip("/"), timeout, transport      # transport: cap_pilot.replay (record / replay); None = live

    def alive(self) -> bool:
        if self.transport is not None:
            return self.transport.get_ok(self.url + "/health", 3.0)
        try:
            requests.get(self.url + "/health", timeout=3.0)      # 404 when alive (no such route), connection error when down
            return True
        except requests.RequestException:
            return False

    def _post(self, path: str, payload: dict) -> tuple:
        """(status code, JSON body or None); the live path is v1.1's request, the transport records or replays it."""
        if self.transport is not None:
            return self.transport.post(self.url + path, payload, self.timeout)
        r = requests.post(self.url + path, json=payload, timeout=self.timeout)
        return r.status_code, (r.json() if r.status_code == 200 else None)

    def segment(self, rgb: np.ndarray, prompt: str, cam: str | None = None) -> list:
        buf = io.BytesIO()
        Image.fromarray(np.asarray(rgb, dtype=np.uint8)).convert("RGB").save(buf, format="PNG")
        payload = {"image_base64": base64.b64encode(buf.getvalue()).decode("utf-8"), "text_prompt": prompt}
        try:
            status, body = self._post("/segment", payload)
        except requests.RequestException as e:
            raise PerceptionUnavailable(f"SAM3 at {self.url}: {e}") from e
        if status != 200:
            return []                                               # inference error: ASPIRE returns no result
        out = []
        for item in body["results"]:
            mask = np.frombuffer(base64.b64decode(item["mask_base64"]), dtype=np.uint8).reshape(tuple(item["shape"])).astype(bool)
            out.append({"mask": mask, "box": item["box"], "score": float(item["score"]), "label": item["label"]})
        return out

    def segment_point(self, rgb: np.ndarray, xy) -> list:
        """SAM3's point prompt (ASPIRE's /segment_point): the three multimask outputs as [{"mask", "score"}], best score first; [] when none."""
        buf = io.BytesIO()
        Image.fromarray(np.asarray(rgb, dtype=np.uint8)).convert("RGB").save(buf, format="PNG")
        payload = {"image_base64": base64.b64encode(buf.getvalue()).decode("utf-8"), "point_coords": [float(xy[0]), float(xy[1])]}
        try:
            status, d = self._post("/segment_point", payload)
        except requests.RequestException as e:
            raise PerceptionUnavailable(f"SAM3 at {self.url}: {e}") from e
        if status != 200:
            return []
        shape = tuple(int(v) for v in (d.get("masks_shape") or (0, 0, 0)))
        if not d.get("masks_base64") or len(shape) != 3 or shape[0] == 0:
            return []
        masks = np.frombuffer(base64.b64decode(d["masks_base64"]), dtype=np.dtype(d.get("masks_dtype", "uint8"))).reshape(shape)
        return [{"mask": np.asarray(m).astype(bool), "score": float(s)} for m, s in zip(masks, d["scores"])]
```

`grounding.py`, `MolmoClient` (replace lines 85-110):

```python
    def __init__(self, url: str = MOLMO_URL, model: str = MOLMO_MODEL, timeout=(5.0, 120.0), transport=None):
        self.url, self.model, self.timeout, self.transport = url.rstrip("/"), model, timeout, transport

    def alive(self) -> bool:
        if self.transport is not None:
            return self.transport.get_ok(self.url + "/models", 3.0, want=200)
        try:
            return requests.get(self.url + "/models", timeout=3.0).status_code == 200
        except requests.RequestException:
            return False

    def _post(self, path: str, payload: dict) -> tuple:
        if self.transport is not None:
            return self.transport.post(self.url + path, payload, self.timeout)
        r = requests.post(self.url + path, json=payload, timeout=self.timeout)
        return r.status_code, (r.json() if r.status_code == 200 else None)

    def point(self, rgb, prompt: str) -> PointAnswer:
        img = Image.fromarray(np.asarray(rgb, dtype=np.uint8)).convert("RGB"); W, H = img.size
        buf = io.BytesIO(); img.save(buf, format="PNG")
        payload = {"model": self.model,
                   "messages": [{"role": "user", "content": [{"type": "text", "text": f"Point at {prompt}"},
                                                             {"type": "image_url", "image_url": {"url": "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("utf-8")}}]}],
                   "max_tokens": 1024, "temperature": 0.0, "stop": ["<|endoftext|>"]}
        t0 = time.time()
        try:
            status, body = self._post("/chat/completions", payload)
        except requests.RequestException as e:
            raise PerceptionUnavailable(f"Molmo at {self.url}: {e}") from e
        dt = time.time() - t0                                       # the call alone: parse_point's first-use ASPIRE import is not latency
        text = ""
        if status == 200:
            text = ((body.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
        return PointAnswer(parse_point(text, W, H), text, dt)
```

Check `tests/test_grounding.py:76` (`test_molmo_client_posts_aspire_payload_and_parses`) and `tests/test_perception.py`'s client tests: they patch `grounding.requests.post` / `perception.requests.post` with a `_Resp(status, body)` whose `.json()` returns the body; `_post`'s live branch calls `r.json()` only on 200, as v1.1 did. They need no change.

`marked.py` (replace lines 70-81):

```python
def chat_payload(model: str, rgb: np.ndarray, text: str, max_tokens: int = 16) -> dict:
    """The marked checks' and the yes/no form's request on the vLLM OpenAI endpoint (v1.1's `ask` payload, unchanged): the text first, then the PNG, greedy."""
    img = Image.fromarray(np.asarray(rgb, dtype=np.uint8)).convert("RGB"); buf = io.BytesIO(); img.save(buf, format="PNG")
    return {"model": model, "messages": [{"role": "user", "content": [{"type": "text", "text": text},
            {"type": "image_url", "image_url": {"url": "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("utf-8")}}]}],
            "max_tokens": max_tokens, "temperature": 0.0, "stop": ["<|endoftext|>"]}


def ask(molmo, rgb: np.ndarray, text: str, max_tokens: int = 16) -> tuple:
    payload = chat_payload(molmo.model, rgb, text, max_tokens)
    t0 = time.time()
    transport = getattr(molmo, "transport", None)                          # cap_pilot.replay when the run records or replays; None = live (v1.1's path)
    try:
        if transport is not None:
            status, body = transport.post(molmo.url + "/chat/completions", payload, molmo.timeout)
        else:
            r = requests.post(molmo.url + "/chat/completions", json=payload, timeout=molmo.timeout)
            status, body = r.status_code, (r.json() if r.status_code == 200 else None)
    except requests.RequestException as e:
        raise PerceptionUnavailable(f"Molmo at {molmo.url}: {e}") from e
    out = ((body.get("choices") or [{}])[0].get("message") or {}).get("content") or "" if status == 200 else ""
    return out, time.time() - t0
```

`tests/test_agent_marked.py:61` (`_Molmo` has `url, model, timeout` and no `transport`) keeps patching `marked.requests.post`: unchanged.

- [ ] **Step 5: Driver flags**

`run_agent.py`: add the import `from cap_pilot.replay import RecordingTransport, ReplayTransport  # noqa: E402` after the `Memo` import; add to the argparse block:

```python
    ap.add_argument("--perception-cache", default=None, help="record-replay cache directory for the perception servers (cap_pilot.replay)")
    ap.add_argument("--cache-mode", default="off", choices=("off", "record", "replay"))
    ap.add_argument("--tool-tag", default=None, help="models and servers behind the cache keys, e.g. 'sam3=<ckpt>;molmo=allenai/Molmo2-8B'; required with record / replay")
```

Replace line 71 (`sam3, molmo = Sam3Client(a.sam3_url), MolmoClient(a.molmo_url)`) with:

```python
        transport = None
        if a.cache_mode != "off":
            if not a.perception_cache or not a.tool_tag:
                raise SystemExit("--cache-mode record/replay needs --perception-cache and --tool-tag")
            transport = (RecordingTransport if a.cache_mode == "record" else ReplayTransport)(os.path.abspath(a.perception_cache), a.tool_tag)
        sam3, molmo = Sam3Client(a.sam3_url, transport=transport), MolmoClient(a.molmo_url, transport=transport)
```

Add to `meta` (before `"version": version`): `"perception_cache": {"mode": a.cache_mode, "dir": (None if transport is None else os.path.abspath(a.perception_cache)), "tag": a.tool_tag},`. After `print("done", out, "invalid states", n_invalid)` add `if transport is not None: print("perception cache", a.cache_mode, transport.counts)`.

- [ ] **Step 6: Run the tests to verify they pass**

Run: `pilot/run.sh pytest tests/test_replay.py tests/test_agent_marked.py tests/test_grounding.py tests/test_perception.py -q`
Expected: all pass (7 new tests; the three existing files unchanged).

- [ ] **Step 7: Full suite and commit**

Run: `pilot/run.sh pytest tests -q` → Expected: `355 passed, 52 skipped`.

```bash
git add pilot/cap_pilot/replay.py pilot/cap_pilot/perception.py pilot/cap_pilot/grounding.py pilot/cap_pilot/agent/marked.py pilot/scripts/run_agent.py pilot/tests/test_replay.py .superpowers/sdd/2026-10-09-agent-v12-c1/progress.md
git -c user.name="Agent A" -c user.email="yzhan361@uic.edu" commit -F - <<'MSG'
[A] v1.2 commit 1, task 2: record-replay perception transport (cap_pilot.replay); Sam3Client/MolmoClient/marked.ask take a transport; run_agent --perception-cache/--cache-mode/--tool-tag (off by default)

Co-Authored-By: Claude Fable 5.1 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01XkdSP8MjioWUzvFtZHxzBh
MSG
```

Record this commit's hash in the ledger as `RECORD_SHA`: the gate's recording runs (Task 10, step 1) run from a worktree at this commit, so the GPU time can be scheduled while Tasks 3-9 proceed.

---

### Task 3: Executor records with agent-visible fields only (`records.py`)

**Files:**
- Create: `pilot/cap_pilot/agent/records.py`
- Modify: `pilot/cap_pilot/agent/routines.py:451-458` (`physical_evidence`)
- Modify: `pilot/cap_pilot/agent/loop.py:188` and `:293` (keep a `RunRecord` per executed attempt)
- Create: `pilot/tests/test_agent_records.py`

**Interfaces:**
- Consumes: `primitive.CallRecord` (fields listed at `primitive.py:131-156`; `stages[]` are `StageLog{name, ok, wall, detail}`; `contact` holds `truth_body` and `truth_xy_at_close` beside the agent-visible keys), the test fakes' `_Rec` (`tests/test_agent_loop.py:18-24`: `success, failure_stage, stages (dicts), contact, native_success, sim_seconds, version, call_id`), `verify.Evidence`, `persist.guard_record`.
- Produces: `records.PHASE_CLASSES`, `records.SOURCES`, `records.STAGE_CLASS`, `records.PhaseRecord(name, cls, ok, source, sim_s=None, signals={})`, `records.RunRecord(skill, call_id, phases, first_failed, cost, self_report=None, stamps={})` with `.to_dict()` (guarded), `.phase(name) -> PhaseRecord | None`; `records.run_record_from_call(rec, skill="act") -> RunRecord`; `records.evidence_from_run(run) -> Evidence`. `AgentStep.run_records: list[RunRecord]` (parallel to `call_records`). Task 7 writes `run.to_dict()` into the episode row; commit 2's memory module consumes RunRecords.

- [ ] **Step 1: Write the failing tests**

`pilot/tests/test_agent_records.py`:

```python
import pytest
from cap_pilot.agent import records as RC
from cap_pilot.agent.persist import guard_record
from cap_pilot.primitive import CallRecord, StageLog

TRUTH_KEYS = {"pre_poses", "post_poses", "native_success", "side_effects", "toppled", "off_table", "plan_poses", "truth_body", "truth_xy_at_close", "pre_q", "post_q"}


def _call(success=True, failure_stage=None, stages=None, gap=0.05, held=True):
    contact = {"steps": 3, "first_step": 1, "face_xy": [0.1, 0.2], "truth_body": "ketchup_1", "truth_xy_at_close": [0.1, 0.2], "contact_at_start": [False, False],
               "u_xy": [1.0, 0.0], "gap_final": gap, "held_after_lift": held}
    stages = stages if stages is not None else [StageLog("grasp_plan", True, 0.01, "c0"), StageLog("transport_plan", True, 0.02, "rot"), StageLog("grasp_exec", True, 0.5, "opening=0.04"),
                                                StageLog("lift", True, 0.3, "rise=0.1"), StageLog("transport_exec", True, 1.0, "drift=0.001"), StageLog("release", True, 0.2, "pos=[0,0,0]"), StageLog("return", True, 0.4, "home_err=0.001")]
    return CallRecord(call_id="l-0-direct-0", obj="ketchup_1", dest="G", success=success, failure_stage=failure_stage, stages=[s.d() for s in stages], candidate_idx=0,
                      pre_poses={"ketchup_1": [0, 0, 0]}, post_poses={"ketchup_1": [1, 1, 1]}, pre_q=[0.0] * 7, post_q=[0.1] * 7, control_steps=120, sim_seconds=12.3, path_length_rad=2.1,
                      plan_wall=0.03, n_ik=4, n_checks=20, side_effects={"milk_1": 0.0}, toppled=[], off_table=[],
                      rollout={"grasp_ok": True, "transport_ok": True, "return_ok": True, "all_ok": True, "candidate_idx": 0, "wall": 0.02, "n_checks": 20, "detail": "ok"},
                      native_success=True, version="M-v4", plan_poses=None, contact=contact)


def _keys(obj, out=None):
    out = set() if out is None else out
    if isinstance(obj, dict):
        for k, v in obj.items():
            out.add(k); _keys(v, out)
    elif isinstance(obj, list):
        for v in obj:
            _keys(v, out)
    return out


def test_run_record_holds_visible_fields_only():
    run = RC.run_record_from_call(_call())
    d = run.to_dict()
    assert not (_keys(d) & TRUTH_KEYS) and "wall" not in _keys(d)
    guard_record(d, "run record")
    assert [p.cls for p in run.phases] == ["pre", "pre", "pre", "engage", "actuate", "actuate", "release", "post"]
    assert run.phase("rollout").signals == {"grasp_ok": True, "transport_ok": True, "return_ok": True, "all_ok": True, "candidate_idx": 0, "n_checks": 20, "detail": "ok"}
    assert run.phase("grasp_exec").signals["gap_final"] == 0.05 and run.phase("grasp_exec").signals["held_after_lift"] is True
    assert run.cost == {"motion_s": 12.3} and run.first_failed is None and run.self_report["success"] is True and run.skill == "act" and run.call_id == "l-0-direct-0"
    assert all(p.source == "executor" for p in run.phases)


def _old_physical_evidence(rec):
    """routines.physical_evidence as v1.1 wrote it (loop.py's verdict input), the oracle of the derivation."""
    stages = {s["name"]: s for s in getattr(rec, "stages", [])}
    contact = rec.contact or {}
    gap = contact.get("gap_final")
    closed_on_nothing = bool(rec.failure_stage == "grasp_exec" and (gap is not None and gap < 0.004))
    placed = bool(rec.success) or bool(stages.get("release", {}).get("ok")) and rec.failure_stage in (None, "return")
    return {"placed": placed, "closed_on_nothing": closed_on_nothing, "held_after_lift": contact.get("held_after_lift"), "failure_stage": rec.failure_stage}


@pytest.mark.parametrize("kw", [dict(), dict(success=False, failure_stage="grasp_exec", gap=0.003, held=False), dict(success=False, failure_stage="grasp_exec", gap=0.05, held=False),
                                dict(success=False, failure_stage="lift", held=False),
                                dict(success=False, failure_stage="return", stages=[StageLog("release", True, 0.1, ""), StageLog("return", False, 0.1, "")]),
                                dict(success=False, failure_stage="release", stages=[StageLog("release", False, 0.1, "")])])
def test_evidence_from_run_matches_v11(kw):
    rec = _call(**kw)
    ev = RC.evidence_from_run(RC.run_record_from_call(rec))
    assert ev.kind == "physical" and ev.payload == _old_physical_evidence(rec)


def test_loop_fake_records_project():
    from tests.test_agent_loop import _Rec
    run = RC.run_record_from_call(_Rec(False))
    assert run.first_failed == "lift" and run.phase("release").ok is False and run.phase("release").cls == "release" and run.cost == {"motion_s": 12.0}
    assert RC.evidence_from_run(run).payload == _old_physical_evidence(_Rec(False))


def test_physical_evidence_routine_uses_the_record():
    from cap_pilot.agent import routines as R
    rec = _call(success=False, failure_stage="grasp_exec", gap=0.001, held=False)
    assert R.physical_evidence(rec).payload == _old_physical_evidence(rec) and R.physical_evidence(rec).payload["closed_on_nothing"] is True
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `pilot/run.sh pytest tests/test_agent_records.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'cap_pilot.agent.records'`.

- [ ] **Step 3: Implement `records.py`**

```python
"""Executor records with agent-visible quantities only (spec §2.1): one PhaseRecord per executed stage, classed pre | engage | actuate | release | post,
each with a source in executor | monitor | verifier. Truth fields are structurally absent: `run_record_from_call` copies a named subset of the executor's
CallRecord (P2: the executor's own stage checks are the robot's outcome sensing) and nothing else, and every record passes the truth-name guard. The verdict's
physical evidence is derived from the RunRecord, so the memory side can see nothing the verdict did not."""
from __future__ import annotations
from dataclasses import dataclass, field, asdict
from cap_pilot.agent.persist import guard_record
from cap_pilot.agent.verify import Evidence

PHASE_CLASSES = ("pre", "engage", "actuate", "release", "post")
SOURCES = ("executor", "monitor", "verifier")
STAGE_CLASS = {"rollout": "pre", "grasp_plan": "pre", "transport_plan": "pre", "grasp_exec": "engage", "lift": "actuate", "transport_exec": "actuate", "release": "release", "return": "post"}
VISIBLE_ROLLOUT = ("grasp_ok", "transport_ok", "return_ok", "all_ok", "candidate_idx", "n_checks", "detail")          # not its wall
SELF_REPORT = ("success", "failure_stage", "candidate_idx", "control_steps", "path_length_rad", "n_ik", "n_checks", "version")
CONTACT_TRUTH_PREFIX = "truth"


@dataclass
class PhaseRecord:
    name: str
    cls: str
    ok: bool | None
    source: str
    sim_s: float | None = None
    signals: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class RunRecord:
    skill: str
    call_id: str
    phases: list
    first_failed: str | None
    cost: dict
    self_report: dict | None = None
    stamps: dict = field(default_factory=dict)

    def phase(self, name: str):
        return next((p for p in self.phases if p.name == name), None)

    def to_dict(self) -> dict:
        d = {"skill": self.skill, "call_id": self.call_id, "phases": [p.to_dict() for p in self.phases], "first_failed": self.first_failed, "cost": dict(self.cost),
             "self_report": self.self_report, "stamps": dict(self.stamps)}
        guard_record(d, "run record")
        return d


def _stage_dict(s) -> dict:
    return s if isinstance(s, dict) else s.d()


def run_record_from_call(rec, skill: str = "act", stamps: dict | None = None) -> RunRecord:
    """The agent-visible projection of an executor CallRecord (or any object with its attributes, as the tests' fakes): the planner's rollout as the first
    `pre` phase, one phase per executed stage, the contact log's non-truth fields as the grasp phase's signals, the executor's own outcome as `self_report`."""
    phases = []
    rollout = dict(getattr(rec, "rollout", None) or {})
    if rollout:
        phases.append(PhaseRecord("rollout", "pre", (bool(rollout["all_ok"]) if "all_ok" in rollout else None), "executor", None, {k: rollout[k] for k in VISIBLE_ROLLOUT if k in rollout}))
    contact = dict(getattr(rec, "contact", None) or {})
    for s in (getattr(rec, "stages", None) or []):
        s = _stage_dict(s)
        name = s.get("name")
        signals = {"detail": s.get("detail", "")}
        if name == "grasp_exec":
            signals.update({k: v for k, v in contact.items() if not str(k).startswith(CONTACT_TRUTH_PREFIX)})
        phases.append(PhaseRecord(name, STAGE_CLASS.get(name, "actuate"), (None if s.get("ok") is None else bool(s.get("ok"))), "executor", None, signals))
    self_report = {k: getattr(rec, k) for k in SELF_REPORT if hasattr(rec, k)}
    if "held_after_lift" in contact:
        self_report["held_after_lift"] = contact["held_after_lift"]
    return RunRecord(skill, getattr(rec, "call_id", None), phases, getattr(rec, "failure_stage", None), {"motion_s": float(getattr(rec, "sim_seconds", 0.0) or 0.0)},
                     self_report, dict(stamps or {}))


def evidence_from_run(run: RunRecord) -> Evidence:
    """v1.1's `physical_evidence` over the record: placed = the executor's own dest check (release stage ok) or its success, closed on nothing = gap below 4 mm."""
    engage = run.phase("grasp_exec"); release = run.phase("release")
    sig = {} if engage is None else engage.signals
    gap = sig.get("gap_final")
    closed_on_nothing = bool(run.first_failed == "grasp_exec" and (gap is not None and gap < 0.004))
    placed = bool((run.self_report or {}).get("success")) or bool(release is not None and release.ok) and run.first_failed in (None, "return")
    return Evidence("physical", {"placed": placed, "closed_on_nothing": closed_on_nothing, "held_after_lift": sig.get("held_after_lift"), "failure_stage": run.first_failed})
```

`routines.py` lines 451-458 become:

```python
def physical_evidence(rec) -> Evidence:
    """Physical outcome of a call from its agent-visible RunRecord (records.py): placed = the executor's own dest check, closed on nothing = gap below 4 mm."""
    return evidence_from_run(run_record_from_call(rec))
```
with `from cap_pilot.agent.records import run_record_from_call, evidence_from_run` added to the imports (records imports persist and verify only; no cycle with routines).

`loop.py`: line 188 becomes `self.call_records, self.run_records = [], []`; line 293 (`attempts.append(attempt); self.call_records.append(rec_call); self._refresh_truth()`) gains `self.run_records.append(run_record_from_call(rec_call))` after `self.call_records.append(rec_call)`, with `from cap_pilot.agent.records import run_record_from_call` in the imports.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `pilot/run.sh pytest tests/test_agent_records.py tests/test_agent_loop.py tests/test_agent_verify.py -q`
Expected: all pass (9 new parametrised cases; the loop and verify tests unchanged).

- [ ] **Step 5: Full suite and commit**

Run: `pilot/run.sh pytest tests -q` → Expected: `364 passed, 52 skipped`.

```bash
git add pilot/cap_pilot/agent/records.py pilot/cap_pilot/agent/routines.py pilot/cap_pilot/agent/loop.py pilot/tests/test_agent_records.py .superpowers/sdd/2026-10-09-agent-v12-c1/progress.md
git -c user.name="Agent A" -c user.email="yzhan361@uic.edu" commit -F - <<'MSG'
[A] v1.2 commit 1, task 3: RunRecord/PhaseRecord (agent-visible projection of CallRecord); physical_evidence derived from the record; run records kept per attempt

Co-Authored-By: Claude Fable 5.1 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01XkdSP8MjioWUzvFtZHxzBh
MSG
```

---

### Task 4: Skill registry (`registry.py`) and late-bound dispatch in `loop.py`

**Files:**
- Create: `pilot/cap_pilot/agent/registry.py`
- Modify: `pilot/cap_pilot/agent/loop.py` (`AgentStep.__init__` line 92; the `R.<skill>(` call sites at lines 115, 117, 153, 170, 171, 225, 258, 272, 280, 286, 291, 314)
- Create: `pilot/tests/test_agent_registry.py`

**Interfaces:**
- Consumes: `cap_pilot.agent.routines` (module `R`), `priors_v1.json` (`entries[].routine`, `costs_s`).
- Produces: `registry.SkillSpec(name, kind, memory_kind, entries, events, cost_key)`, `registry.SKILLS` (nine specs), `registry.Registry(specs=SKILLS, module=R)` with `.call(name, *args, **kw)` (resolves `getattr(module, name)` at call time), `.spec(name)`, `.kind_of_entry(entry_or_routine) -> "B" | "T" | None`, `.routines_of_kind(kind) -> set[str]` (routine prefixes such as `"Act"`, `"VerifyMarked"`), `.event_of(entry) -> str | None`; `registry.DEFAULT`. `AgentStep(…, registry=None)` uses `registry or DEFAULT` as `self.skills`. Tasks 6 and 8 use `kind_of_entry` / `routines_of_kind`; Task 9 uses `kind_of_entry` to class entries.

- [ ] **Step 1: Write the failing tests**

`pilot/tests/test_agent_registry.py`:

```python
import json, os, re
import pytest
from cap_pilot.agent import registry as REG
from cap_pilot.agent import routines as R

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRIORS = json.load(open(os.path.join(HERE, "cap_pilot", "agent", "priors_v1.json")))
SKILL_NAMES = ("ground_home", "verify_marked", "observe_view", "ask_user", "clarify_pair", "yes_no_check", "plan_state", "act", "learn_from_contact")


def test_every_skill_is_a_routine_and_resolves_at_call_time(monkeypatch):
    reg = REG.Registry()
    assert tuple(reg.specs) == SKILL_NAMES and all(callable(getattr(R, n)) for n in SKILL_NAMES)
    monkeypatch.setattr(R, "act", lambda *a, **k: ("patched", a, k))
    assert reg.call("act", 1, 2, refit=False) == ("patched", (1, 2), {"refit": False})
    with pytest.raises(KeyError):
        reg.call("view_plan")


def test_entries_cover_the_priors_file_exactly_once():
    reg = REG.Registry()
    declared = [e for s in reg.specs.values() for e in s.entries]
    assert len(declared) == len(set(declared))
    assert set(declared) == {e["routine"] for e in PRIORS["entries"]}
    for s in reg.specs.values():
        assert s.cost_key is None or s.cost_key in PRIORS["costs_s"]
        assert all(e in s.events for e in s.entries)


def test_kinds():
    reg = REG.Registry()
    assert reg.kind_of_entry("Act.success|clearance_bin=near,shape_bin=flat") == "B" and reg.kind_of_entry("VerifyMarked.right") == "T" and reg.kind_of_entry("GroundHome") == "T"
    assert reg.kind_of_entry("Nothing.here") is None
    assert reg.routines_of_kind("B") == {"Act"} and reg.routines_of_kind("T") == {"GroundHome", "VerifyMarked", "ObserveView", "AskUser", "YesNoCheck"} and reg.routines_of_kind("E") == set()
    assert reg.spec("clarify_pair").memory_kind == "E" and reg.event_of("ObserveView.resolves").startswith("the status becomes confirmed")


def test_loop_has_no_direct_skill_calls():
    src = open(os.path.join(HERE, "cap_pilot", "agent", "loop.py")).read()
    assert not re.search(r"R\.(%s)\(" % "|".join(SKILL_NAMES), src)


def test_step_uses_the_registry(monkeypatch, tmp_path):
    from types import SimpleNamespace
    from cap_pilot.harness import Writer
    from cap_pilot.agent import loop as L
    from tests._agent_fakes import fake_ctx
    from tests.test_grounding import _FakeMolmo
    from tests.test_agent_loop import _Rec, BASE, SOUP
    seen = []

    class Spy(REG.Registry):
        def call(self, name, *a, **k):
            seen.append(name); return super().call(name, *a, **k)
    truth = {"alphabet soup": (0.3, 0.0)}
    ctx = fake_ctx(_FakeMolmo(SOUP), truth)
    monkeypatch.setattr(R, "yes_no_check", lambda ctx_, ob_, cam: None)
    monkeypatch.setattr(R, "act", lambda ctx_, b, t, d, cid, rng, **kw: (_Rec(True), {"blocked": [], "plan_state_info": {}, "geometry": None}))
    wa, we = Writer(str(tmp_path / "steps.jsonl")), Writer(str(tmp_path / "steps.eval.jsonl"))
    step = L.AgentStep(ctx, L.step_config("B2", 30.0), wa, we, truth, BASE, registry=Spy())
    belief = L.SceneBelief("scene1", "s0"); step.prepare_state(belief, ["alphabet soup"], "alphabet soup")
    belief.objects["alphabet soup"].human = belief.objects["alphabet soup"].candidates[0].id if belief.objects["alphabet soup"].candidates else None
    belief.objects["alphabet soup"].update_status()
    rec = step.run(belief, "alphabet soup", "G", "c", "direct", 0, None)
    assert "ground_home" in seen and "act" in seen and "yes_no_check" in seen and rec["acted"]
```

(The last test mirrors `test_agent_loop.py::test_confirmed_target`'s setup; if that test builds the confirmed belief differently, copy its exact setup lines instead of the `human = …` line above.)

- [ ] **Step 2: Run the tests to verify they fail**

Run: `pilot/run.sh pytest tests/test_agent_registry.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'cap_pilot.agent.registry'`.

- [ ] **Step 3: Implement `registry.py`**

```python
"""The skill registry (spec §5.1 item 2): the declarations of the agent's nine skills (kind, memory kind, the capability entries each reads or updates with
the sentence naming the success event, the cost key) and late-bound dispatch to the routines module, so that `monkeypatch.setattr(R, name, ...)` in the
tests and any later executor swap reach every call. Nothing here changes a decision: the default registry wraps the v1.1 routines one to one."""
from __future__ import annotations
from dataclasses import dataclass, field
from cap_pilot.agent import routines as R


@dataclass(frozen=True)
class SkillSpec:
    name: str                       # registry name = attribute of the routines module
    kind: str                       # perception | check | ask | plan | act | learn
    memory_kind: str | None         # B (body), T (tool), E (environment) or None: the kind of memory its entries belong to
    entries: tuple = ()             # capability entries it reads or updates
    events: dict = field(default_factory=dict)   # entry -> the event that counts as its success, as the closed loop records it (spec §1.2)
    cost_key: str | None = None     # priors_v1.json costs_s key


SKILLS = (
    SkillSpec("ground_home", "perception", "T", ("GroundHome.right",),
              {"GroundHome.right": "the home leader lands on the target's own body (read as a prior at decision time; never updated in v1.1)"}, "GroundHome"),
    SkillSpec("verify_marked", "check", "T", ("VerifyMarked.resolves", "VerifyMarked.right"),
              {"VerifyMarked.resolves": "the status becomes confirmed after the marked check",
               "VerifyMarked.right": "the leader confirmed by the check was placed (updated with the verdict's identity weight)"}, "VerifyMarked"),
    SkillSpec("observe_view", "check", "T", ("ObserveView.available", "ObserveView.resolves", "ObserveView.right"),
              {"ObserveView.available": "the view's IK solution is free with the leaders and under every alternative",
               "ObserveView.resolves": "the status becomes confirmed after the view",
               "ObserveView.right": "the leader confirmed by the view was placed (updated with the verdict's identity weight)"}, "ObserveView"),
    SkillSpec("ask_user", "ask", "T", ("AskUser.right",), {"AskUser.right": "the task giver's pick names the target (p = 1 by declaration; read, never updated)"}, "AskUser"),
    SkillSpec("clarify_pair", "ask", "E", (), {}, None),
    SkillSpec("yes_no_check", "check", "T", ("YesNoCheck.detect",), {"YesNoCheck.detect": "the wrist yes/no says no when the leader is wrong (weight 0.0 in v1.1; never updated)"}, "YesNoCheck"),
    SkillSpec("plan_state", "plan", None, (), {}, None),
    SkillSpec("act", "act", "B", ("Act.success",), {"Act.success": "the verdict is success: placed by the executor's own stage checks and not ambiguous"}, "Act"),
    SkillSpec("learn_from_contact", "learn", "B", (), {}, None),
)


class Registry:
    def __init__(self, specs: tuple = SKILLS, module=R):
        self.specs = {s.name: s for s in specs}
        self.module = module
        self._kind_by_routine = {e.split(".")[0]: s.memory_kind for s in specs for e in s.entries}
        self._event_by_entry = {e: s.events[e] for s in specs for e in s.entries}

    def spec(self, name: str) -> SkillSpec:
        return self.specs[name]

    def call(self, name: str, *args, **kw):
        if name not in self.specs:
            raise KeyError(f"{name} is not a registered skill")
        return getattr(self.module, name)(*args, **kw)          # resolved now, not at import: the tests' monkeypatch sites keep working

    def kind_of_entry(self, entry: str) -> str | None:
        return self._kind_by_routine.get(entry.split("|")[0].split(".")[0])

    def routines_of_kind(self, kind: str) -> set:
        return {r for r, k in self._kind_by_routine.items() if k == kind}

    def event_of(self, entry: str) -> str | None:
        return self._event_by_entry.get(entry.split("|")[0])


DEFAULT = Registry()
```

- [ ] **Step 4: Dispatch through the registry in `loop.py`**

`from cap_pilot.agent.registry import DEFAULT as DEFAULT_REGISTRY` in the imports. `AgentStep.__init__` signature gains `registry=None` after `eval_base`; body gains `self.skills = registry or DEFAULT_REGISTRY`. Replace, keeping every argument exactly:

| line | from | to |
|---|---|---|
| 115 | `R.ground_home(ctx, belief, names, target)` | `self.skills.call("ground_home", ctx, belief, names, target)` |
| 117 | `R.clarify_pair(ctx, belief, a, b)` | `self.skills.call("clarify_pair", ctx, belief, a, b)` |
| 153 | `R.ground_home(ctx, belief, [target], target)` | `self.skills.call("ground_home", ctx, belief, [target], target)` |
| 170 | `R.plan_state(self.ctx, belief)` and `R.plan_state(self.ctx, belief, hypothesis=h)` | `self.skills.call("plan_state", self.ctx, belief)` and `self.skills.call("plan_state", self.ctx, belief, hypothesis=h)` |
| 171 | `R.observe_view(self.ctx, ob, view, plan_ctxs, …)` | `self.skills.call("observe_view", self.ctx, ob, view, plan_ctxs, …)` |
| 225, 286 | `R.verify_marked(ctx, …)` | `self.skills.call("verify_marked", ctx, …)` |
| 258 | `R.ask_user(ctx, ob, …)` | `self.skills.call("ask_user", ctx, ob, …)` |
| 272 | `R.yes_no_check(ctx, ob, "robot0_eye_in_hand")` | `self.skills.call("yes_no_check", ctx, ob, "robot0_eye_in_hand")` |
| 280, 291 | `R.act(ctx, belief, target, DESTS[dest], …)` | `self.skills.call("act", ctx, belief, target, DESTS[dest], …)` |
| 314 | `R.learn_from_contact(ctx, rec_call, geo, target)` | `self.skills.call("learn_from_contact", ctx, rec_call, geo, target)` |

`R.view_plan`, `R.hypotheses`, `R.HYPOTHESES_CAP`, `R.TIER`, `R.visible`, `R.stable_seed`, `R.shape_and_correction`, `R.physical_evidence` stay as they are (helpers, not skills).

- [ ] **Step 5: Run the tests to verify they pass**

Run: `pilot/run.sh pytest tests/test_agent_registry.py tests/test_agent_loop.py tests/test_agent_routines.py -q`
Expected: all pass; the 73 patch sites still take effect (the loop tests are the proof).

- [ ] **Step 6: Full suite and commit**

Run: `pilot/run.sh pytest tests -q` → Expected: `369 passed, 52 skipped`.

```bash
git add pilot/cap_pilot/agent/registry.py pilot/cap_pilot/agent/loop.py pilot/tests/test_agent_registry.py .superpowers/sdd/2026-10-09-agent-v12-c1/progress.md
git -c user.name="Agent A" -c user.email="yzhan361@uic.edu" commit -F - <<'MSG'
[A] v1.2 commit 1, task 4: skill registry (declarations + late-bound dispatch); loop.py calls the nine skills through it

Co-Authored-By: Claude Fable 5.1 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01XkdSP8MjioWUzvFtZHxzBh
MSG
```

---

### Task 5: PINNED split into CORE / EXECUTOR / PERCEPTION and version tags

**Files:**
- Modify: `pilot/scripts/run_agent.py:34-37` (PINNED), `:82` (version), `:102-107` (meta)
- Create: `pilot/tests/test_run_agent_pinned.py`

**Interfaces:**
- Consumes: `persist.module_version(paths)`.
- Produces: `run_agent.PINNED_CORE`, `PINNED_EXECUTOR`, `PINNED_PERCEPTION`, `PINNED_ADAPTER = PINNED_EXECUTOR + PINNED_PERCEPTION`, `PINNED = PINNED_CORE + PINNED_ADAPTER`; `run_agent.FAMILY = "living-room pick-and-place"`, `run_agent.PRIVILEGES = ("P1", "P2", "P3", "P4")`; meta keys `core_version`, `executor_version`, `perception_version`, `pinned_core`, `pinned_executor`, `pinned_perception`, `family`, `privileges`. The store `version` stays `module_version` over all of `PINNED` (the whole-store lock of commit 1). Task 6 stamps use the three versions.

- [ ] **Step 1: Write the failing test**

`pilot/tests/test_run_agent_pinned.py`:

```python
import os, runpy
from cap_pilot.agent.persist import module_version

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _ns():
    return runpy.run_path(os.path.join(HERE, "scripts", "run_agent.py"), run_name="not_main")


def test_pinned_groups_are_disjoint_complete_and_exist():
    ns = _ns()
    core, ex, pc = ns["PINNED_CORE"], ns["PINNED_EXECUTOR"], ns["PINNED_PERCEPTION"]
    assert not (set(core) & set(ex)) and not (set(core) & set(pc)) and not (set(ex) & set(pc))
    assert ns["PINNED"] == core + ex + pc and ns["PINNED_ADAPTER"] == ex + pc
    for f in ns["PINNED"]:
        assert os.path.exists(os.path.join(HERE, "cap_pilot", f)), f
    assert {"agent/loop.py", "agent/decide.py", "agent/capability.py", "agent/registry.py", "agent/records.py", "agent/priors_v1.json"} <= set(core)
    assert {"primitive.py", "planner.py", "collision.py", "scene.py"} <= set(ex) and {"perception.py", "grounding.py", "replay.py", "agent/marked.py"} <= set(pc)
    assert "agent/routines.py" in ex + pc
    paths = [os.path.join(HERE, "cap_pilot", f) for f in ns["PINNED"]]
    assert ns["module_version"](paths) == module_version(paths) and ns["FAMILY"] == "living-room pick-and-place" and ns["PRIVILEGES"] == ("P1", "P2", "P3", "P4")
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `pilot/run.sh pytest tests/test_run_agent_pinned.py -q`
Expected: FAIL with `KeyError: 'PINNED_CORE'`.

- [ ] **Step 3: Split PINNED and tag the versions**

Replace lines 34-37 of `run_agent.py`:

```python
# The pinned modules in three groups (spec §5.1 item 6): CORE is the decision loop and its memory structures; EXECUTOR the simulator-side skills;
# PERCEPTION the perception tools. The store's `version` is the hash of all of them (the whole-store lock of commit 1); the three group hashes are the
# body / tool stamps of store/stamps.json (Task 6). Order matters for the hash: append new files at the end of their group.
PINNED_CORE = ("agent/belief.py", "agent/capability.py", "agent/decide.py", "agent/verify.py", "agent/persist.py", "agent/knowledge.py", "agent/loop.py",
               "agent/registry.py", "agent/records.py", "agent/priors_v1.json")
PINNED_EXECUTOR = ("scene.py", "kinematics.py", "collision.py", "planner.py", "harness.py", "primitive.py", "release.py", "scenecfg.py", "layouts.py", "geometry2d.py",
                   "agent/routines.py", "agent/oracle_user.py")
PINNED_PERCEPTION = ("observe.py", "observe_measure.py", "grounding.py", "grounding_measure.py", "perception.py", "amodal.py", "replay.py", "agent/marked.py", "agent/priors.py")
PINNED_ADAPTER = PINNED_EXECUTOR + PINNED_PERCEPTION
PINNED = PINNED_CORE + PINNED_ADAPTER
FAMILY = "living-room pick-and-place"
PRIVILEGES = ("P1", "P2", "P3", "P4")            # spec §0: true heights for planning, stage-check success, instant correct task giver, known shapes
```

(Task 6 adds `"agent/stamps.py"` to `PINNED_CORE`, at the end of the tuple.) Line 82 becomes:

```python
        version = module_version([os.path.join(HERE, "..", "cap_pilot", f) for f in PINNED])
        versions = {g: module_version([os.path.join(HERE, "..", "cap_pilot", f) for f in files]) for g, files in (("core", PINNED_CORE), ("executor", PINNED_EXECUTOR), ("perception", PINNED_PERCEPTION))}
```

Add to `meta` before `"version": version`:

```python
                   "core_version": versions["core"], "executor_version": versions["executor"], "perception_version": versions["perception"],
                   "pinned_core": list(PINNED_CORE), "pinned_executor": list(PINNED_EXECUTOR), "pinned_perception": list(PINNED_PERCEPTION), "family": FAMILY, "privileges": list(PRIVILEGES),
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `pilot/run.sh pytest tests/test_run_agent_pinned.py tests/test_agent_stats.py -q` → Expected: pass.

- [ ] **Step 5: Full suite and commit**

Run: `pilot/run.sh pytest tests -q` → Expected: `370 passed, 52 skipped`.

```bash
git add pilot/scripts/run_agent.py pilot/tests/test_run_agent_pinned.py .superpowers/sdd/2026-10-09-agent-v12-c1/progress.md
git -c user.name="Agent A" -c user.email="yzhan361@uic.edu" commit -F - <<'MSG'
[A] v1.2 commit 1, task 5: PINNED split into CORE / EXECUTOR / PERCEPTION; group versions, family and privileges in meta.json

Co-Authored-By: Claude Fable 5.1 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01XkdSP8MjioWUzvFtZHxzBh
MSG
```

---

### Task 6: Per-entry stamps as a sidecar (`stamps.py`, `store/stamps.json`)

**Files:**
- Create: `pilot/cap_pilot/agent/stamps.py`
- Modify: `pilot/cap_pilot/agent/persist.py` (`Store.__init__` paths line 36; new `save_stamps`, `load_stamps`)
- Modify: `pilot/scripts/run_agent.py` (after `store.save_table(table)` line 176-177; after `table = store.load_table(priors)` line 87; `PINNED_CORE`; meta)
- Create: `pilot/tests/test_agent_stamps.py`

**Interfaces:**
- Consumes: `CapabilityTable.entries` (`{key: {"alpha","beta","n","updated"}}`), `registry.DEFAULT.kind_of_entry` / `event_of`, the three group versions of Task 5, `a.tool_tag`, `a.scene`, `FAMILY`, `PRIVILEGES`.
- Produces: `stamps.STAMP_KEYS = ("body", "tool", "env", "family", "privileges")`, `stamps.OWN_STAMP = {"B": "body", "T": "tool", "E": "env"}`; `stamps.current_stamps(core_version, executor_version, perception_version, tool_tag, environment_id, family, privileges) -> dict`; `stamps.entry_stamps(entries: dict, registry, current: dict) -> dict` (`{key: {"kind", "event", "n", "status": "tentative", "decisions_changed": 0, "stamps": current}}`); `stamps.read_rule(entry: dict, current: dict) -> "use" | "weak_prior" | "ignore"`; `stamps.read_rule_report(sidecar: dict | None, current: dict) -> dict`. `Store.save_stamps(entries_meta: dict, current: dict)` writes `store/stamps.json = {"version", "environment_id", "current", "entries"}`; `Store.load_stamps() -> dict | None`. Driver: `meta.json["stamps"] = current`, `meta.json["stamps_read_rule"] = report` (only informative in commit 1; commit 2 applies the rule).

- [ ] **Step 1: Write the failing tests**

`pilot/tests/test_agent_stamps.py`:

```python
import json, os
import pytest
from cap_pilot.agent import stamps as ST
from cap_pilot.agent.registry import DEFAULT
from cap_pilot.agent.capability import CapabilityTable, load_priors
from cap_pilot.agent.persist import Store

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRIORS = load_priors(os.path.join(HERE, "cap_pilot", "agent", "priors_v1.json"))
CUR = ST.current_stamps("c1", "e1", "p1", "sam3=a;molmo=b", "scene1", "living-room pick-and-place", ("P1", "P2", "P3", "P4"))


def _table():
    t = CapabilityTable(PRIORS, "v")
    t.update("Act.success", {"shape_bin": "flat", "clearance_bin": "near"}, True, 1.0)
    t.update("VerifyMarked.resolves", {"n_cands": "2", "all_visible": True}, False, 1.0)
    return t


def test_current_stamps_and_entry_stamps():
    assert tuple(CUR) == ST.STAMP_KEYS and CUR["body"] == "e1|c1" and CUR["tool"] == "sam3=a;molmo=b|p1" and CUR["privileges"] == ["P1", "P2", "P3", "P4"]
    es = ST.entry_stamps(_table().entries, DEFAULT, CUR)
    k = "Act.success|clearance_bin=near,shape_bin=flat"
    assert es[k]["kind"] == "B" and es[k]["n"] == 11.0 and es[k]["status"] == "tentative" and es[k]["decisions_changed"] == 0 and es[k]["stamps"] == CUR
    assert es["VerifyMarked.resolves|all_visible=True,n_cands=2"]["kind"] == "T" and "confirmed" in es["VerifyMarked.resolves|all_visible=True,n_cands=2"]["event"]


def test_read_rule():
    e = {"kind": "B", "stamps": dict(CUR)}
    assert ST.read_rule(e, CUR) == "use"
    assert ST.read_rule(e, {**CUR, "env": "scene2"}) == "weak_prior"              # another stamp differs: weak prior
    assert ST.read_rule(e, {**CUR, "body": "other"}) == "ignore"                  # the kind's own stamp differs: not read
    assert ST.read_rule({"kind": "T", "stamps": dict(CUR)}, {**CUR, "tool": "x"}) == "ignore" and ST.read_rule({"kind": "T", "stamps": dict(CUR)}, {**CUR, "body": "x"}) == "weak_prior"
    assert ST.read_rule({"kind": None, "stamps": dict(CUR)}, {**CUR, "family": "k"}) == "weak_prior"


def test_store_round_trip_and_capability_bytes_unchanged(tmp_path):
    st = Store(str(tmp_path), "v", "scene1"); t = _table(); st.save_table(t)
    before = open(tmp_path / "capability.json", "rb").read()
    st.save_stamps(ST.entry_stamps(t.entries, DEFAULT, CUR), CUR)
    assert open(tmp_path / "capability.json", "rb").read() == before
    side = st.load_stamps()
    assert side["version"] == "v" and side["environment_id"] == "scene1" and side["current"] == CUR and set(side["entries"]) == set(t.entries)
    assert ST.read_rule_report(side, CUR) == {"use": 2, "weak_prior": 0, "ignore": 0, "no_sidecar": False}
    assert ST.read_rule_report(side, {**CUR, "tool": "z"}) == {"use": 0, "weak_prior": 1, "ignore": 1, "no_sidecar": False}
    assert ST.read_rule_report(None, CUR) == {"use": 0, "weak_prior": 0, "ignore": 0, "no_sidecar": True}
    assert Store(str(tmp_path / "empty"), "v", "scene1").load_stamps() is None


def test_store_init_without_sidecar_reports_and_runs(tmp_path):
    """A --store-init from v1.1 (another version, no stamps.json): the table loads read-only, the report says no sidecar; nothing raises."""
    old = Store(str(tmp_path / "old"), "v11", "scene1"); old.save_table(_table())
    new = Store(str(tmp_path / "old"), "v12", "scene1"); t = new.load_table(PRIORS)
    assert t.read_only and new.status["table"] == "read_only" and new.load_stamps() is None
    assert ST.read_rule_report(new.load_stamps(), CUR)["no_sidecar"] is True
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `pilot/run.sh pytest tests/test_agent_stamps.py -q` → Expected: FAIL with `ModuleNotFoundError: No module named 'cap_pilot.agent.stamps'`.

- [ ] **Step 3: Implement `stamps.py` and the store methods**

```python
"""Per-entry dependency stamps (spec §1.2, §5.1 item 3), kept beside the capability table in store/stamps.json; capability.json is untouched. Commit 1 writes
the stamps and reports what the read rule would do with a --store-init table; no decision reads them yet (commit 2 does)."""
from __future__ import annotations

STAMP_KEYS = ("body", "tool", "env", "family", "privileges")
OWN_STAMP = {"B": "body", "T": "tool", "E": "env"}      # the kind's own stamp: when it differs the entry is not read (spec §1.2)


def current_stamps(core_version: str, executor_version: str, perception_version: str, tool_tag: str | None, environment_id: str, family: str, privileges: tuple) -> dict:
    """body = the executor-side code and the core; tool = the models' tag and the perception-side code; env = the environment id; family; the privilege set."""
    return {"body": f"{executor_version}|{core_version}", "tool": f"{tool_tag or 'live'}|{perception_version}", "env": environment_id, "family": family,
            "privileges": sorted(privileges)}


def entry_stamps(entries: dict, registry, current: dict) -> dict:
    return {key: {"kind": registry.kind_of_entry(key), "event": registry.event_of(key), "n": float(e["n"]), "status": "tentative", "decisions_changed": 0,
                  "stamps": dict(current)} for key, e in entries.items()}


def read_rule(entry: dict, current: dict) -> str:
    """'use' when every stamp matches; 'ignore' when the kind's own stamp differs; 'weak_prior' otherwise (the mean kept with n truncated to 2, commit 2)."""
    es = entry.get("stamps", {})
    if all(es.get(k) == current.get(k) for k in STAMP_KEYS):
        return "use"
    own = OWN_STAMP.get(entry.get("kind"))
    if own is not None and es.get(own) != current.get(own):
        return "ignore"
    return "weak_prior"


def read_rule_report(sidecar: dict | None, current: dict) -> dict:
    out = {"use": 0, "weak_prior": 0, "ignore": 0, "no_sidecar": sidecar is None}
    for e in (sidecar or {}).get("entries", {}).values():
        out[read_rule(e, current)] += 1
    return out
```

`persist.py`: add `("stamps", "stamps.json")` to the `self.paths` tuple at line 36, and the two methods after `save_table`:

```python
    def save_stamps(self, entries_meta: dict, current: dict) -> None:
        """The per-entry stamps sidecar (spec §1.2); capability.json is never touched by this."""
        rec = {"version": self.version, "environment_id": self.environment_id, "current": dict(current), "entries": entries_meta}
        guard_record(rec, "stamps")
        json.dump(rec, open(self.paths["stamps"], "w"), indent=1)

    def load_stamps(self) -> dict | None:
        p = self.paths["stamps"]
        return json.load(open(p)) if os.path.exists(p) else None
```

`run_agent.py`: `"agent/stamps.py"` appended to `PINNED_CORE`; `from cap_pilot.agent.stamps import current_stamps, entry_stamps, read_rule_report  # noqa: E402` and `from cap_pilot.agent.registry import DEFAULT as REGISTRY  # noqa: E402` in the imports; after `table = store.load_table(priors); knowledge = store.load_knowledge()`:

```python
        current = current_stamps(versions["core"], versions["executor"], versions["perception"], a.tool_tag, a.scene, FAMILY, PRIVILEGES)
        stamps_report = read_rule_report(store.load_stamps(), current)              # informative in commit 1: what the read rule would do with this store
```
(so `versions` must be computed before the store is opened: move the `version = …` / `versions = …` lines above `if a.store_init:`); in `meta`, add `"stamps": current, "stamps_read_rule": stamps_report,`; and lines 176-177 become:

```python
            if not table.read_only:
                store.save_table(table); store.save_stamps(entry_stamps(table.entries, REGISTRY, current), current)
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `pilot/run.sh pytest tests/test_agent_stamps.py tests/test_agent_persist.py tests/test_run_agent_pinned.py -q` → Expected: pass.

- [ ] **Step 5: Full suite and commit**

Run: `pilot/run.sh pytest tests -q` → Expected: `374 passed, 52 skipped`.

```bash
git add pilot/cap_pilot/agent/stamps.py pilot/cap_pilot/agent/persist.py pilot/scripts/run_agent.py pilot/tests/test_agent_stamps.py .superpowers/sdd/2026-10-09-agent-v12-c1/progress.md
git -c user.name="Agent A" -c user.email="yzhan361@uic.edu" commit -F - <<'MSG'
[A] v1.2 commit 1, task 6: per-entry stamps sidecar (store/stamps.json), read rule reported for --store-init; capability.json untouched

Co-Authored-By: Claude Fable 5.1 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01XkdSP8MjioWUzvFtZHxzBh
MSG
```

---

### Task 7: Episode log (`store/episodes.jsonl`) and the decision trace

**Files:**
- Modify: `pilot/cap_pilot/agent/decide.py:74-119` (`trace=` on both policies)
- Modify: `pilot/cap_pilot/agent/persist.py` (`("episodes", "episodes.jsonl")` path; `append_episode`)
- Modify: `pilot/cap_pilot/agent/loop.py:185-359` (`run`: trace per action, the episode row after the step record)
- Create: `pilot/tests/test_agent_episodes.py`

**Interfaces:**
- Consumes: `decide.Action`, the loop's local `actions`, `updates`, `blocked_log`, `info`, `verdict`, `counters`; `AgentStep.run_records` (Task 3); `SceneBelief.to_dict()`.
- Produces: `choose_next(ob, table, counters, options, budget, ask_cost, confusable, trace=None)` and `fixed_order_policy(…, trace=None)`: when `trace` is a list, every candidate action considered is appended as `{"routine", "params", "score", "p_now", "p_r", "cost_s", "reason"}` (the chosen one included); the return value is unchanged. `Store.append_episode(rec)` writes one guarded row per step to `store/episodes.jsonl` with `version` and `environment_id`. Row fields: `layout_id, parent_id, k, scene, state_index, target_name, plan, call_index, call_id, target, dest, arm, roles{target, dest, neighbours[]}, belief_home, belief_final, decisions[]{candidates[], chosen{routine, params}}, actions[]{routine, params, cost_s, resolution}, runs[] (RunRecord dicts), planner{blocked[], grasp_ok_leaders, grasp_candidate, unperceived[]}, success_step, bindings{name: {name_class, excluded[]}}, recoveries[], updates[], verdict, outcome_agent, time_s, questions, memory{learn}`. Task 8 extends `memory`; Task 9 reads `updates` from steps.jsonl (unchanged) and `runs` from episodes.

- [ ] **Step 1: Write the failing tests**

`pilot/tests/test_agent_episodes.py`:

```python
import json
import pytest
from cap_pilot.harness import Writer
from cap_pilot.agent import loop as L
from cap_pilot.agent import routines as R
from cap_pilot.agent import decide as D
from cap_pilot.agent.persist import Store, guard_record
from tests._agent_fakes import fake_ctx, table, visible_everywhere
from tests.test_grounding import _FakeMolmo
from tests.test_agent_loop import _Rec, BASE, SOUP


def _confirmed_step(monkeypatch, tmp_path, store=None):
    truth = {"alphabet soup": (0.3, 0.0)}
    ctx = fake_ctx(_FakeMolmo(SOUP), truth)
    monkeypatch.setattr(R, "yes_no_check", lambda ctx_, ob_, cam: None)
    monkeypatch.setattr(R, "visible", visible_everywhere)
    monkeypatch.setattr(R, "verify_marked", lambda ctx_, ob_, **kw: {"n_cands": "1", "all_visible": True, "answers": [{"answer": "yes", "raw": "yes", "latency_s": 0.01, "camera": "agentview", "letters": "A"}],
                                                                   "status_before": "unverified", "status_after": "confirmed", "resolves": True, "images": []})
    monkeypatch.setattr(R, "act", lambda ctx_, b, t, d, cid, rng, **kw: (_Rec(True), {"blocked": [], "plan_state_info": {"unperceived": []}, "geometry": None, "grasp_ok_leaders": True, "grasp_candidate": 0}))
    wa, we = Writer(str(tmp_path / "steps.jsonl")), Writer(str(tmp_path / "steps.eval.jsonl"))
    step = L.AgentStep(ctx, L.step_config("B2", 30.0), wa, we, truth, BASE, store=store)
    belief = L.SceneBelief("scene1", "s0"); step.prepare_state(belief, ["alphabet soup"], "alphabet soup")
    rec = step.run(belief, "alphabet soup", "G", "l-0-direct-0", "direct", 0, None)
    wa.close(); we.close()
    return rec, step


def test_trace_collects_candidates_without_changing_the_choice():
    from cap_pilot.agent.belief import ObjectBelief
    ob = ObjectBelief("alphabet soup", "alphabet soup"); ob.status = "unverified"
    opts = D.Options(views=[("A-S", "S", True)], all_visible=True)
    trace = []
    a = D.choose_next(ob, table(), D.Counters(), opts, D.Budget(), 30.0, False, trace=trace)
    b = D.choose_next(ob, table(), D.Counters(), opts, D.Budget(), 30.0, False)
    assert a.to_dict() == b.to_dict() and {"VerifyMarked", "ObserveView"} <= {t["routine"] for t in trace} and a.routine in {t["routine"] for t in trace}
    assert all(set(t) == {"routine", "params", "score", "p_now", "p_r", "cost_s", "reason"} for t in trace)
    t2 = []
    assert D.fixed_order_policy(ob, table(), D.Counters(), opts, D.Budget(), 30.0, False, trace=t2).routine == "ObserveView" and len(t2) == 1


def test_episode_log_leaves_step_record_unchanged(monkeypatch, tmp_path):
    rec_a, _ = _confirmed_step(monkeypatch, tmp_path / "a")
    rec_b, step = _confirmed_step(monkeypatch, tmp_path / "b", store=Store(str(tmp_path / "b" / "store"), "v", "scene1"))
    assert open(tmp_path / "a" / "steps.jsonl").read() == open(tmp_path / "b" / "steps.jsonl").read()
    rows = [json.loads(l) for l in open(tmp_path / "b" / "store" / "episodes.jsonl")]
    assert len(rows) == 1
    e = rows[0]; guard_record(e, "episode")
    assert e["call_id"] == "l-0-direct-0" and e["version"] == "v" and e["environment_id"] == "scene1" and e["roles"] == {"target": "alphabet soup", "dest": "G", "neighbours": []}
    assert [a["routine"] for a in e["actions"]] == [a["routine"] for a in rec_b["actions"]] and e["updates"] == rec_b["updates"] and e["outcome_agent"] == "success"
    assert len(e["runs"]) == 1 and e["runs"][0]["skill"] == "act" and e["runs"][0]["first_failed"] is None
    assert e["planner"] == {"blocked": [], "grasp_ok_leaders": True, "grasp_candidate": 0, "unperceived": []} and e["success_step"] == len(e["actions"]) - 1
    assert len(e["decisions"]) == len(e["actions"]) and e["decisions"][0]["chosen"]["routine"] == e["actions"][0]["routine"] and isinstance(e["decisions"][0]["candidates"], list)
    assert "alphabet soup" in e["belief_home"]["objects"] and e["belief_final"]["objects"]["alphabet soup"]["status"] == "confirmed" and e["bindings"]["alphabet soup"]["name_class"] == "plain"
    assert e["recoveries"] == [] and e["memory"] == {"learn": True}
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `pilot/run.sh pytest tests/test_agent_episodes.py -q` → Expected: FAIL with `TypeError: choose_next() got an unexpected keyword argument 'trace'`.

- [ ] **Step 3: Implement the trace, the store method and the episode row**

`decide.py`: `choose_next(ob, table, counters, options, budget, ask_cost, confusable, trace=None)`. Add a helper above it:

```python
def _traced(trace, action):
    if trace is not None and action is not None:
        trace.append({"routine": action.routine, "params": dict(action.params), "score": action.score, "p_now": action.p_now, "p_r": action.p_r, "cost_s": action.cost_s, "reason": action.reason})
    return action
```
Wrap every `return Action(...)` of the absent / confirmed branches as `return _traced(trace, Action(...))`; after `scored` is complete (before `positive = …`), add `for a in scored: _traced(trace, a)`; wrap the remaining three returns (`max(positive, …)`, `ask`, the ActRaised) so the chosen one is traced once more when it is not in `scored` (the `max` return is already traced through `scored`, so return it directly). `fixed_order_policy(…, trace=None)`: pass `trace=trace` to its `choose_next` calls and wrap its own three returns with `_traced`.

`persist.py`: `("episodes", "episodes.jsonl")` in `self.paths`; method:

```python
    def append_episode(self, rec: dict) -> None:
        """One row per step with the fields the ablations and the offline audits need (spec §2.1); agent-visible, guarded."""
        row = {**rec, "version": self.version, "environment_id": self.environment_id}
        guard_record(row, "episode")
        with open(self.paths["episodes"], "a") as f:
            f.write(json.dumps(row, default=_json_default) + "\n")
```
with `from cap_pilot.harness import _json_default` (numpy values inside the belief snapshot).

`loop.py` `run`: after `home_landing, attempts = …` add `belief_home = belief.to_dict(); decisions = []`; the policy call becomes

```python
                trace = []
                action = policy(ob, table, counters, self._options(belief, ob, counters, ask_blocked), cfg.budget, cfg.ask_cost, confusable, trace=trace)
                decisions.append({"candidates": trace, "chosen": {"routine": action.routine, "params": dict(action.params)}})
```
(the one-shot branch appends `{"candidates": [], "chosen": {"routine": action.routine, "params": {}}}`). After `self.wa.write(agent_rec)` and the `append_case` block, add:

```python
        if self.store is not None:
            self.store.append_episode({**self.base, "plan": plan, "call_index": call_index, "call_id": call_id, "target": target, "dest": dest, "arm": cfg.arm,
                                       "roles": {"target": target, "dest": dest, "neighbours": [n for n in belief.objects if n != target]},
                                       "belief_home": belief_home, "belief_final": belief.to_dict(), "decisions": decisions,
                                       "actions": [{"routine": a["routine"], "params": a.get("params"), "cost_s": a["cost_s"], "resolution": a["resolution"]} for a in actions],
                                       "runs": [r.to_dict() for r in self.run_records],
                                       "planner": {"blocked": blocked_log, "grasp_ok_leaders": info.get("grasp_ok_leaders"), "grasp_candidate": info.get("grasp_candidate"),
                                                   "unperceived": (info.get("plan_state_info") or {}).get("unperceived", [])},
                                       "success_step": (len(actions) - 1 if acted else None),
                                       "bindings": {n: {"name_class": o.name_class, "excluded": list(o.excluded)} for n, o in belief.objects.items()},
                                       "recoveries": [a["result"]["retry"] for a in actions if isinstance(a.get("result"), dict) and a["result"].get("retry")],
                                       "updates": updates, "verdict": (None if verdict is None else verdict.to_dict()), "outcome_agent": outcome, "time_s": float(time_s),
                                       "questions": counters.questions, "memory": {"learn": cfg.learn}})
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `pilot/run.sh pytest tests/test_agent_episodes.py tests/test_agent_decide.py tests/test_agent_loop.py -q` → Expected: pass.

- [ ] **Step 5: Full suite and commit**

Run: `pilot/run.sh pytest tests -q` → Expected: `376 passed, 52 skipped`.

```bash
git add pilot/cap_pilot/agent/decide.py pilot/cap_pilot/agent/persist.py pilot/cap_pilot/agent/loop.py pilot/tests/test_agent_episodes.py .superpowers/sdd/2026-10-09-agent-v12-c1/progress.md
git -c user.name="Agent A" -c user.email="yzhan361@uic.edu" commit -F - <<'MSG'
[A] v1.2 commit 1, task 7: episode log (store/episodes.jsonl) with belief snapshots, decision trace, run records, planner conclusions; steps.jsonl unchanged

Co-Authored-By: Claude Fable 5.1 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01XkdSP8MjioWUzvFtZHxzBh
MSG
```

---

### Task 8: Memory switches (`--memory-off`, `--memory-freeze`) that change nothing by default

**Files:**
- Modify: `pilot/cap_pilot/agent/capability.py` (`CapabilityTable.__init__`, `predict`, `update`)
- Modify: `pilot/cap_pilot/agent/routines.py` (`Context` fields; `ground_home` line 124; `ask_user` line 281; `clarify_pair` lines 326-332)
- Modify: `pilot/cap_pilot/agent/loop.py` (`StepConfig`, `step_config`, `upd` closure line 205-207, `record_extent` line 312, `memory` of the episode row; new `apply_memory_switches`)
- Modify: `pilot/scripts/run_agent.py` (argparse; after `scfg = step_config(...)` line 94; meta)
- Create: `pilot/tests/test_agent_memory_switches.py`

**Interfaces:**
- Consumes: `registry.DEFAULT.routines_of_kind(kind)`, `AmodalCorrector.frozen` (`amodal.py:120`), `knowledge.apply_bindings`.
- Produces: `CapabilityTable.off_routines: set` (routine prefixes whose entries are neither read nor updated: `predict` returns the declared prior with `known=False`, `update` returns `None`); `Context.use_bindings: bool = True`, `Context.learn_knowledge: bool = True`; `StepConfig.memory_off: frozenset = frozenset()`, `StepConfig.memory_freeze: bool = False`; `step_config(arm, ask_cost, memory_off=(), memory_freeze=False)`; `loop.apply_memory_switches(scfg, table, corrector, ctx) -> dict` (applies the switches, returns `{"off": [...], "freeze": bool, "table_off_routines": [...], "learn": bool}` for meta); the `upd` closure skips `None`; `record_extent` gated by `ctx.learn_knowledge`. Driver flags `--memory-off B,T,E` (any subset; `argparse` rejects other letters) and `--memory-freeze`; `meta.json["memory"]`; the episode row's `memory` = `{"learn", "off", "freeze"}`. Semantics: **freeze** = no entry, no corrector observation, no binding / fact / extent is written (what is stored is still read); **off(K)** = kind K is neither read nor written: B/T entries answer with their declared priors, E bindings are not applied and not written (questions are still asked), the corrector (the spec's "T with a B stamp") is frozen under off(T). Defaults reproduce v1.1.

- [ ] **Step 1: Write the failing tests**

`pilot/tests/test_agent_memory_switches.py`:

```python
import pytest
from types import SimpleNamespace
from cap_pilot.agent import loop as L
from cap_pilot.agent import routines as R
from cap_pilot.agent.capability import CapabilityTable
from cap_pilot.agent.knowledge import Knowledge
from tests._agent_fakes import fake_ctx, table, PRIORS_PATH
from tests.test_grounding import _FakeMolmo
from tests.test_agent_loop import SOUP


def test_table_off_routines_use_priors_and_skip_updates():
    t = table(); cond = {"shape_bin": "flat", "clearance_bin": "near"}
    t.update("Act.success", cond, False, 1.0)
    assert t.predict("Act.success", cond)["known"] and t.predict("Act.success", cond)["p"] < 0.88
    t.off_routines = {"Act"}
    p = t.predict("Act.success", cond); assert p["p"] == pytest.approx(0.88) and p["known"] is False and p["n"] == 10.0
    assert t.update("Act.success", cond, True, 1.0) is None and t.entries["Act.success|clearance_bin=near,shape_bin=flat"]["n"] == 11.0
    assert t.update("VerifyMarked.resolves", {"n_cands": "2", "all_visible": True}, True, 1.0)["n"] == 11.0


def test_memory_switches_default_is_identity():
    ctx = fake_ctx(_FakeMolmo(SOUP)); corr = SimpleNamespace(frozen=False)
    scfg = L.step_config("B2", 30.0)
    info = L.apply_memory_switches(scfg, ctx.table, corr, ctx)
    assert scfg.memory_off == frozenset() and scfg.memory_freeze is False and scfg.learn is True
    assert ctx.table.off_routines == set() and corr.frozen is False and ctx.use_bindings is True and ctx.learn_knowledge is True
    assert info == {"off": [], "freeze": False, "table_off_routines": [], "learn": True}


def test_freeze_stops_every_write_but_keeps_reading():
    ctx = fake_ctx(_FakeMolmo(SOUP)); corr = SimpleNamespace(frozen=False)
    ctx.knowledge.bind("alphabet soup", "tall", [], {"kind": "which", "answer": "A", "tag": "s0", "image": None})
    scfg = L.step_config("B2", 30.0, memory_freeze=True)
    L.apply_memory_switches(scfg, ctx.table, corr, ctx)
    assert scfg.learn is False and corr.frozen is True and ctx.learn_knowledge is False and ctx.use_bindings is True and ctx.table.off_routines == set()
    assert ctx.knowledge.bindings["alphabet soup"]["shape_bin"] == "tall"        # still read


def test_off_kinds():
    ctx = fake_ctx(_FakeMolmo(SOUP)); corr = SimpleNamespace(frozen=False)
    scfg = L.step_config("B2", 30.0, memory_off=("B", "E"))
    info = L.apply_memory_switches(scfg, ctx.table, corr, ctx)
    assert ctx.table.off_routines == {"Act"} and ctx.use_bindings is False and ctx.learn_knowledge is False and corr.frozen is False and scfg.learn is True
    assert info["off"] == ["B", "E"] and info["table_off_routines"] == ["Act"]
    ctx2 = fake_ctx(_FakeMolmo(SOUP)); corr2 = SimpleNamespace(frozen=False)
    L.apply_memory_switches(L.step_config("B2", 30.0, memory_off=("T",)), ctx2.table, corr2, ctx2)
    assert ctx2.table.off_routines == {"GroundHome", "VerifyMarked", "ObserveView", "AskUser", "YesNoCheck"} and corr2.frozen is True and ctx2.use_bindings is True


def test_memory_off_rejects_unknown_kind():
    with pytest.raises(ValueError):
        L.step_config("B2", 30.0, memory_off=("Q",))


def test_bindings_not_applied_or_written_when_E_is_off(monkeypatch):
    ctx = fake_ctx(_FakeMolmo(SOUP)); ctx.use_bindings = False; ctx.learn_knowledge = False
    ctx.knowledge.bind("alphabet soup", "flat", [], {"kind": "which", "answer": "A", "tag": "s0", "image": None})       # a stored binding that would exclude tall candidates
    belief = L.SceneBelief("scene1", "s0")
    R.ground_home(ctx, belief, ["alphabet soup"], "alphabet soup")
    ob = belief.objects["alphabet soup"]
    assert ob.excluded == [] and ob.name_class == "plain"
    monkeypatch.setattr(R, "visible", lambda fh, c: {"uv": (10, 10), "visible": True, "occluded": False, "z": 1.0})
    n_before = len(ctx.knowledge.bindings["alphabet soup"].get("conflicts", []))
    R.ask_user(ctx, ob, "which", belief=belief)                                  # the oracle answers; nothing is written
    assert ctx.knowledge.bindings["alphabet soup"]["shape_bin"] == "flat" and len(ctx.knowledge.bindings["alphabet soup"].get("conflicts", [])) == n_before
```

(`fake_ctx`'s oracle reads an empty truth here, so `ask_user`'s answer is "none" or a letter; the assertion only needs that no binding changes. If `_FakeMolmo(SOUP)` does not give the fake scene a candidate for `ground_home`, build the candidate as `tests/test_agent_routines.py::test_ask_user_confirms` does and copy its setup lines.)

- [ ] **Step 2: Run the tests to verify they fail**

Run: `pilot/run.sh pytest tests/test_agent_memory_switches.py -q` → Expected: FAIL (`AttributeError: 'CapabilityTable' object has no attribute 'off_routines'`, `TypeError: step_config() got an unexpected keyword argument`).

- [ ] **Step 3: Implement the switches**

`capability.py`: in `__init__` add `self.off_routines: set = set()          # routine prefixes of a memory kind switched off (--memory-off): read as priors, never updated`; in `predict`, before `e = self._entry(...)`: `if routine.split(".")[0] in self.off_routines: p = self.prior_for(routine, cond); return {"p": p, "p10": _p10(p * N0, (1.0 - p) * N0), "n": float(N0), "cost_s": self.cost(routine), "known": False}`; in `update`, after the read-only check: `if routine.split(".")[0] in self.off_routines: return None`.

`routines.py`: `Context` gains `use_bindings: bool = True   # False: bindings of this home are not applied (--memory-off E)` and `learn_knowledge: bool = True  # False: no binding, fact, clarification or extent is written (--memory-freeze, --memory-off E)`; line 124 becomes `if ctx.use_bindings: apply_bindings(ob, ctx.knowledge, ctx.pairs)`; line 281 becomes `if ctx.learn_knowledge: ctx.knowledge.bind(...)` (same arguments); in `clarify_pair`, the block from `for ob in obs: other = …` through `ctx.knowledge.clarified.append(key)` is wrapped in `if ctx.learn_knowledge:` and the final `apply_bindings` loop in `if ctx.use_bindings:`.

`loop.py`: `StepConfig` gains `memory_off: frozenset = frozenset()` and `memory_freeze: bool = False` (after `budget`); `step_config(arm, ask_cost, memory_off=(), memory_freeze=False)` validates `set(memory_off) <= {"B", "T", "E"}` (else `ValueError(f"unknown memory kind in {memory_off}; B, T or E")`) and sets both fields; the `upd` closure becomes

```python
        def upd(routine, cond, success, weight):
            if cfg.learn and weight > 0 and not table.read_only:                 # a table from another module version predicts but is never updated (spec 5)
                u = table.update(routine, cond, bool(success), float(weight))
                if u is not None:                                                # None: the entry's kind is switched off (--memory-off)
                    u["routine"] = routine; u["success"] = bool(success); updates.append(u)
```
line 312 becomes `if verdict.outcome == "success" and lead is not None and lead.extent and ctx.learn_knowledge:`; the episode row's `"memory": {"learn": cfg.learn}` becomes `"memory": {"learn": cfg.learn, "off": sorted(cfg.memory_off), "freeze": cfg.memory_freeze}` (update the Task 7 test's last assertion to `{"learn": True, "off": [], "freeze": False}`). New module-level function:

```python
def apply_memory_switches(scfg: StepConfig, table, corrector, ctx) -> dict:
    """--memory-freeze: nothing is written (table, corrector, knowledge); --memory-off K: kind K is neither read nor written (B / T entries answer with their
    declared priors; E bindings are not applied; the corrector, T with a B stamp, is frozen under T). Defaults leave everything as v1.1."""
    from cap_pilot.agent.registry import DEFAULT
    off = set(scfg.memory_off)
    table.off_routines = set().union(*(DEFAULT.routines_of_kind(k) for k in off)) if off else set()
    if scfg.memory_freeze:
        scfg.learn = False
    if corrector is not None and (scfg.memory_freeze or "T" in off):
        corrector.frozen = True
    ctx.use_bindings = "E" not in off
    ctx.learn_knowledge = not (scfg.memory_freeze or "E" in off)
    return {"off": sorted(off), "freeze": bool(scfg.memory_freeze), "table_off_routines": sorted(table.off_routines), "learn": bool(scfg.learn)}
```

`run_agent.py`: flags `ap.add_argument("--memory-off", default="", help="memory kinds switched off, comma-separated subset of B,T,E (spec §5.1 item 5)")` and `ap.add_argument("--memory-freeze", action="store_true", help="no memory of any kind is updated")`; `scfg = step_config(a.arm, a.ask_cost, memory_off=[k for k in a.memory_off.split(",") if k], memory_freeze=a.memory_freeze)`; after the `R.Context(...)` construction of each state the switches must be applied to that `ctx`: add `mem = apply_memory_switches(scfg, table, corrector, ctx)` right after `ctx = R.Context(...)` (line 139; the table and corrector are the same objects every state, so repeating it is harmless) and keep the first state's `mem` for `meta` by computing it once before the loop too: `mem = apply_memory_switches(scfg, table, corrector, SimpleNamespace())` is not acceptable; instead compute `mem_info = {"off": sorted(...), ...}` from `scfg` for meta: `"memory": {"off": sorted(scfg.memory_off), "freeze": scfg.memory_freeze, "learn": scfg.learn}`. (`scfg.learn` is final after `apply_memory_switches` on the first state; write `meta.json` as before, it is written before the loop, so take `learn` as `scfg.learn and not scfg.memory_freeze`.)

- [ ] **Step 4: Run the tests to verify they pass**

Run: `pilot/run.sh pytest tests/test_agent_memory_switches.py tests/test_agent_episodes.py tests/test_agent_loop.py tests/test_agent_routines.py tests/test_agent_capability.py -q` → Expected: pass.

- [ ] **Step 5: Full suite and commit**

Run: `pilot/run.sh pytest tests -q` → Expected: `382 passed, 52 skipped`.

```bash
git add pilot/cap_pilot/agent/capability.py pilot/cap_pilot/agent/routines.py pilot/cap_pilot/agent/loop.py pilot/scripts/run_agent.py pilot/tests/test_agent_memory_switches.py pilot/tests/test_agent_episodes.py .superpowers/sdd/2026-10-09-agent-v12-c1/progress.md
git -c user.name="Agent A" -c user.email="yzhan361@uic.edu" commit -F - <<'MSG'
[A] v1.2 commit 1, task 8: memory switches --memory-off B,T,E / --memory-freeze (off by default): table off-routines, knowledge gates, corrector freeze

Co-Authored-By: Claude Fable 5.1 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01XkdSP8MjioWUzvFtZHxzBh
MSG
```

---

### Task 9: Offline memory tools (`memory_stats.py`, `analyze_memory.py`)

**Files:**
- Create: `pilot/cap_pilot/memory_stats.py`
- Create: `pilot/scripts/analyze_memory.py`
- Create: `pilot/tests/test_memory_stats.py`

**Interfaces:**
- Consumes: `steps.jsonl` rows (`updates[]{key, success, weight, p_before}`, `parent_id`, `state_index`, `plan`, `call_index`, `call_id`, `actions[]`), `steps.eval.jsonl` rows (`call_id`, `call_success`: evaluation truth, used only to score), `priors_v1.json` (`CapabilityTable.prior_for` semantics), `agent_stats.cluster_bootstrap_mean(values, parents, B, seed)` (`cap_pilot/agent_stats.py`; check its exact signature at implementation time and adapt the call), `registry.DEFAULT.kind_of_entry`. Reference implementation: `.superpowers/sdd/2026-10-09-audit-v2/item_C.py` (log-loss and permutation) and `k_scripts/composition_residual.py` (B's verified audit code); this task ports them into `pilot/` as pinned analysis code.
- Produces: `memory_stats.parse_key(key) -> (routine, cond)`, `memory_stats.prior_p(priors, key) -> float`, `memory_stats.update_stream(steps_rows) -> list[(key, y, w, p_before, parent, state_index)]`, `memory_stats.lopo_logloss(stream, priors, n0=10.0, min_n=20, kind_of=DEFAULT.kind_of_entry, n_boot=4000, seed=20261009) -> dict` (`{"keys": {key: {...}}, "class_B": {...}, "class_T": {...}}` as item_C's `res[scene]`), `memory_stats.replay(stream, priors, n0) -> list[(p, y, state_index)]`, `memory_stats.permutation_replay(stream, priors, n0, n_states, n_perm=200, seed=20261009) -> dict` (item_C's `permutation` block: `{"prequential Brier": {...}, "drift gap": {...}, "E-4 failing bins": {...}}` plus `"asis": {"brier", "drift", "fails", "bins"}`), `memory_stats.composition_residual(steps_rows, steps_eval_rows) -> dict` (`{(role, gok): {"n", "success", "rate"}}` for role in direct / relocation / target_after_prep, `k_scripts/composition_residual.py`'s cells, plus `"residual": rate[target_after_prep, True] - rate[direct, True]` with its Wilson-free bootstrap CI by parent). CLI `scripts/analyze_memory.py --run DIR [--run DIR ...] --out PREFIX [--n-perm 200]` writes `PREFIX.json` and `PREFIX.txt`.

- [ ] **Step 1: Write the failing tests**

`pilot/tests/test_memory_stats.py`:

```python
import json, math, os
import numpy as np
import pytest
from cap_pilot import memory_stats as MS

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRIORS = json.load(open(os.path.join(HERE, "cap_pilot", "agent", "priors_v1.json")))
KEY_B = "Act.success|clearance_bin=near,shape_bin=flat"
KEY_T = "VerifyMarked.resolves|all_visible=True,n_cands=2"


def _rows(n_parents=6, per_parent=12, p_b=0.95, p_t=0.3, seed=1):
    """steps rows whose Act updates succeed with p_b (far above the 0.88 prior) and whose VerifyMarked updates with p_t (below its prior)."""
    rng = np.random.default_rng(seed); rows = []; i = 0
    for par in range(n_parents):
        for j in range(per_parent):
            rows.append({"layout_id": f"l{par}{j}", "parent_id": f"p{par}", "k": 0, "state_index": i, "plan": "direct", "call_index": 0, "call_id": f"l{par}{j}-0-direct-0",
                         "updates": [{"key": KEY_B, "success": bool(rng.random() < p_b), "weight": 1.0, "p_before": 0.88, "routine": "Act.success"},
                                     {"key": KEY_T, "success": bool(rng.random() < p_t), "weight": 1.0, "p_before": 0.6, "routine": "VerifyMarked.resolves"}],
                         "actions": [{"routine": "Act", "result": {"acted": True, "grasp_ok_leaders": True}}]}); i += 1
    return rows


def test_parse_key_and_prior_p():
    assert MS.parse_key(KEY_B) == ("Act.success", {"clearance_bin": "near", "shape_bin": "flat"})
    assert MS.prior_p(PRIORS, KEY_B) == pytest.approx(0.88) and MS.prior_p(PRIORS, "AskUser.right|") == pytest.approx(1.0)


def test_update_stream_and_replay_reproduce_p_before():
    rows = _rows(); stream = MS.update_stream(rows)
    assert len(stream) == 2 * len(rows) and stream[0][0] == KEY_B and stream[0][4] == "p0" and stream[0][5] == 0
    rep = MS.replay(stream, PRIORS, 10.0)
    assert rep[0][0] == pytest.approx(0.88) and rep[1][0] == pytest.approx(MS.prior_p(PRIORS, KEY_T))       # the first prediction of every key is its prior
    a, b = 0.88 * 10.0, 0.12 * 10.0; y0 = stream[0][1]
    assert rep[2][0] == pytest.approx((a + y0) / (a + b + 1.0))                                            # the Beta mean after one update


def test_lopo_logloss_finds_content_where_it_is():
    res = MS.lopo_logloss(MS.update_stream(_rows()), PRIORS, n_boot=200)
    kb, kt = res["keys"][KEY_B], res["keys"][KEY_T]
    assert kb["n"] == 72 and kt["n"] == 72 and set(kb) >= {"learned", "const", "prior", "const_minus_learned", "realised", "prior_p"}
    assert kt["learned"] < kt["prior"]                                      # 0.3 realised against a 0.6 prior: learning helps
    assert res["class_T"]["n"] == 72 and res["class_B"]["n"] == 72 and "verdict" in res["class_T"]


def test_permutation_replay_shapes():
    out = MS.permutation_replay(MS.update_stream(_rows()), PRIORS, 10.0, n_states=72, n_perm=20)
    assert set(out) == {"asis", "prequential Brier", "drift gap", "E-4 failing bins"}
    assert set(out["prequential Brier"]) == {"asis", "perm_mean", "perm_p5", "perm_p95", "share_le", "share_ge", "inside_central_95"} and 0.0 <= out["asis"]["brier"] <= 1.0


def test_composition_residual_cells():
    steps = [{"call_id": "a-0-direct-0", "plan": "direct", "call_index": 0, "parent_id": "p", "actions": [{"routine": "Act", "result": {"acted": True, "grasp_ok_leaders": True}}]},
             {"call_id": "a-0-prep_o1-0", "plan": "prep_o1", "call_index": 0, "parent_id": "p", "actions": [{"routine": "Act", "result": {"acted": True, "grasp_ok_leaders": True}}]},
             {"call_id": "a-0-prep_o1-1", "plan": "prep_o1", "call_index": 1, "parent_id": "p", "actions": [{"routine": "ActRaised", "result": {"acted": True, "grasp_ok_leaders": False}}]}]
    evals = [{"call_id": "a-0-direct-0", "call_success": True}, {"call_id": "a-0-prep_o1-0", "call_success": True}, {"call_id": "a-0-prep_o1-1", "call_success": False}]
    out = MS.composition_residual(steps, evals)
    assert out["cells"][("direct", True)] == {"n": 1, "success": 1, "rate": 1.0} and out["cells"][("relocation", True)]["n"] == 1 and out["cells"][("target_after_prep", False)]["rate"] == 0.0
    assert math.isnan(out["residual"]["estimate"]) or isinstance(out["residual"]["estimate"], float)
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `pilot/run.sh pytest tests/test_memory_stats.py -q` → Expected: FAIL with `ModuleNotFoundError: No module named 'cap_pilot.memory_stats'`.

- [ ] **Step 3: Implement `memory_stats.py`**

Port `item_C.py` function by function, keeping its arithmetic (so the gate step below can reproduce B's numbers), with these changes only: priors are a parameter, not a global; `cls(key)` comes from the registry (`kind_of_entry`, `"other"` for None); `stream` takes rows instead of a run directory; the LOPO block becomes `lopo_logloss` returning item_C's `res[scene]` dict (per key: `n, learned, const, prior, const_minus_learned=(mean, lo, hi), realised, prior_p`; per class `class_B` / `class_T`: `n, keys, learned, const, prior, const_minus_learned, prior_minus_learned, verdict`); `replay` and `stats` as in item_C; `permutation_replay` wraps item_C's permutation loop (`rng = np.random.default_rng(seed)`; within-key shuffles of `(y, w)`; `n_perm` iterations; the three statistics' `asis / perm_mean / perm_p5 / perm_p95 / share_le / share_ge / inside_central_95`). `composition_residual` ports `k_scripts/composition_residual.py`'s role × gok cells (role = `"direct"` when `plan == "direct"`, `"relocation"` when `call_index == 0`, else `"target_after_prep"`; gok = the first executed Act/ActRaised action's `result["grasp_ok_leaders"]`) and adds `residual = rate(target_after_prep, True) − rate(direct, True)` with a cluster bootstrap by `parent_id` (`NaN` with an empty cell). Use `agent_stats.cluster_bootstrap_mean` for the CIs (`B=n_boot, seed=seed`); if its signature differs from `(values, parents, B, seed)`, wrap it in a local `_boot(values, parents)`.

`scripts/analyze_memory.py`:

```python
"""Offline memory statistics over agent runs (spec §5.1 item 7): held-out log-loss per entry and per kind against the routine constant and the declared
prior, the outcome-permutation replay, the composition residual. Usage:
  pilot/run.sh python scripts/analyze_memory.py --run ../outputs/pilot/agent11_scene1_B2 --run ../outputs/pilot/agent11_scene2_B2 --out ../outputs/pilot/memory_agent11
Read-only on the runs; writes PREFIX.json and PREFIX.txt."""
from __future__ import annotations
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot import memory_stats as MS
from cap_pilot.agent.capability import load_priors

HERE = os.path.dirname(os.path.abspath(__file__))


def _load(p):
    return [json.loads(l) for l in open(p) if l.strip()]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--run", action="append", required=True); ap.add_argument("--out", required=True); ap.add_argument("--n-perm", type=int, default=200)
    a = ap.parse_args(); priors = load_priors(os.path.join(HERE, "..", "cap_pilot", "agent", "priors_v1.json")); res, lines = {}, []
    for d in a.run:
        steps = _load(os.path.join(d, "steps.jsonl")); evals = _load(os.path.join(d, "steps.eval.jsonl")); meta = json.load(open(os.path.join(d, "meta.json")))
        stream = MS.update_stream(steps); n_states = int(meta["n_states"])
        r = {"lopo": MS.lopo_logloss(stream, priors), "permutation": MS.permutation_replay(stream, priors, 10.0, n_states, n_perm=a.n_perm), "composition": MS.composition_residual(steps, evals)}
        r["composition"]["cells"] = {f"{k[0]}|gok={k[1]}": v for k, v in r["composition"]["cells"].items()}
        res[os.path.basename(d)] = r
        lines.append(f"== {os.path.basename(d)}: {len(stream)} updates, {n_states} states")
        for c in ("class_B", "class_T"):
            if c in r["lopo"]:
                x = r["lopo"][c]; lines.append(f"   {c}: n={x['n']} logloss learned {x['learned']:.4f} const {x['const']:.4f} prior {x['prior']:.4f} -> {x['verdict']}")
        for name, v in r["permutation"].items():
            if name != "asis":
                lines.append(f"   permutation {name}: as-is {v['asis']:+.4f} perm [{v['perm_p5']:+.4f}, {v['perm_p95']:+.4f}] inside95={v['inside_central_95']}")
        for cell, v in r["composition"]["cells"].items():
            lines.append(f"   composition {cell}: n={v['n']} rate {v['rate']:.3f}")
    json.dump(res, open(a.out + ".json", "w"), indent=1); open(a.out + ".txt", "w").write("\n".join(lines) + "\n"); print("\n".join(lines))


if __name__ == "__main__":
    main()
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `pilot/run.sh pytest tests/test_memory_stats.py -q` → Expected: `5 passed`.

- [ ] **Step 5: Reproduce B's audit numbers (read-only on `agent11_*`)**

Run: `pilot/run.sh python scripts/analyze_memory.py --run ../outputs/pilot/agent11_scene1_B2 --run ../outputs/pilot/agent11_scene2_B2 --out ../outputs/pilot/memory_agent11`
Compare with `.superpowers/sdd/2026-10-09-audit-v2/out/item_C.json`: for each scene, `class_T` and `class_B` `learned`, `const`, `prior` must agree to 1e-9 and the `const_minus_learned` means to 1e-9 (same arithmetic, same data); the bootstrap CIs agree exactly when `cluster_bootstrap_mean` is the same function with the same seed, otherwise to the second decimal. The permutation statistics agree exactly if the shuffles consume the RNG in item_C's order. A mismatch beyond tolerance is a porting error: fix the port, never the reference. Record the comparison in the ledger.

- [ ] **Step 6: Full suite and commit**

Run: `pilot/run.sh pytest tests -q` → Expected: `387 passed, 52 skipped`.

```bash
git add pilot/cap_pilot/memory_stats.py pilot/scripts/analyze_memory.py pilot/tests/test_memory_stats.py .superpowers/sdd/2026-10-09-agent-v12-c1/progress.md
git -c user.name="Agent A" -c user.email="yzhan361@uic.edu" commit -F - <<'MSG'
[A] v1.2 commit 1, task 9: offline memory tools (held-out log-loss, permutation replay, composition residual) ported from audit v2 item C, reproduced on agent11

Co-Authored-By: Claude Fable 5.1 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01XkdSP8MjioWUzvFtZHxzBh
MSG
```

---

### Task 10: Gate G-0 (record on the Task-2 commit, replay on the finished tree, compare, report)

**Files:**
- Create: `.superpowers/sdd/2026-10-09-agent-v12-c1/record_prefixes.sh`, `replay_prefixes.sh`, `compare_all.sh`
- Create: `docs/capability-agent-v12-commit1-gate.md`
- Modify: `docs/capability-agent-v12-predeclaration.md` (G-0 row: dated outcome note), `docs/superpowers/specs/2026-10-08-memory-system-v12-design.md` §5.1 (dated outcome note), `PROJECT.md` §7 / §1.2 (revision), `docs/agents/agent-a.md` (A-00xx to B with the RunRecord / PhaseRecord field names for B-0031's two questions)
- Outputs (git-ignored): `outputs/pilot/perception_cache_v11/`, `outputs/pilot/c1gate_record_<scene>_<arm>/`, `outputs/pilot/c1gate_replay_<scene>_<arm>/`

**Interfaces:**
- Consumes: Task 1's CLI, Task 2's flags (and `RECORD_SHA` from the ledger), the v1.1 runs `outputs/pilot/agent11_<scene>_<arm>` (B0, B1, B2 with `--perturbations 3 --yesno-weight 0.0 --ask-cost 30 --order-seed 0 --contact-close 60`, chain script `.superpowers/sdd/2026-10-06-agent-v1.1/run_chain.sh`).
- Produces: the gate verdict (pass / fail) with evidence; the pre-registered consequence on failure (spec §5.1: not fixed in 2 days → the refactor becomes its own sub-project and v1.2 proceeds on the old shape).

**Gate statement (pre-declaration G-0, frozen wording):** on the v1.1 configuration, B0 and B1 byte-identical to the v1.1 runs after the excluded fields; B2 decision-identical through the replay cache; all tests pass. **Size, fixed here before any run:** the first 112 states of scene 1 and the first 48 states of scene 2 in the v1.1 job order (`--limit 112` / `--limit 48` with `--order-seed 0 --perturbations 3`, the same permutation as the full runs, so a `--limit` run reproduces the full run's first states exactly, store evolution included), for the three arms B0, B1, B2 of both scenes. Estimated recording time from the v1.1 wall times (scene 1: B0 7.9 s, B1 12.9 s, B2 18.9 s per state; scene 2: 6.4 s, 13.2 s, 16.9 s): about 1 h 45 min of GPU with both servers. The user may widen the prefixes (full runs: about 15.5 h) at plan review; the comparison commands do not change.

- [ ] **Step 1: Ask the user for the GPU window, then record from a worktree at `RECORD_SHA`**

The recording code must be v1.1's behaviour plus the transport (Task 2) and nothing later, so it runs from a worktree:

```bash
cd /data/home/yanzezhang/Documents/RoboticAgent/Friday && git worktree add ../Friday-c1-record RECORD_SHA
```
`.superpowers/sdd/2026-10-09-agent-v12-c1/record_prefixes.sh` (run inside `tmux new-session -d -s cap-c1record`; one process at a time, one Molmo client):

```bash
#!/usr/bin/env bash
# Gate G-0 recording: the first 112 (scene 1) / 48 (scene 2) states of B0, B1, B2 on the Task-2 code, perception answers recorded by content hash.
set -u; W=/data/home/yanzezhang/Documents/RoboticAgent/Friday-c1-record; OUT=/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot
CACHE=$OUT/perception_cache_v11; TAG="sam3=<checkpoint from pilot/serve_sam3.sh>;molmo=allenai/Molmo2-8B"
run() { $W/pilot/run.sh python scripts/run_agent.py --scene $1 --layouts-from $2 --out $OUT/c1gate_record_$1_$3 --arm $3 --perturbations 3 --ask-cost 30 --yesno-weight 0.0 --limit $4 \
        --perception-cache $CACHE --cache-mode record --tool-tag "$TAG" > $OUT/c1gate_record_$1_$3.log 2>&1; echo "$(date '+%F %T') $1 $3 exit $?"; }
for A in B0 B1 B2; do run scene2 $OUT/transfer_scene2 $A 48; done
for A in B0 B1 B2; do run scene1 $OUT/transfer_v2 $A 112; done
echo "$(date '+%F %T') recording done"; du -sh $CACHE
```
Fill `TAG` from the model names in `pilot/serve_sam3.sh` and `pilot/serve_molmo.sh` (read them; the tag is a label for the cache key, it must simply be the same string at replay). Expected: six `exit 0` lines; the cache a few hundred MB (gzip).

- [ ] **Step 2: Compare each recording run with the v1.1 run (prefix mode; same code version for the agent modules is not the case, so `--cross-version`)**

`.superpowers/sdd/2026-10-09-agent-v12-c1/compare_all.sh`:

```bash
#!/usr/bin/env bash
# Usage: compare_all.sh record|replay ; every pair must print IDENTICAL.
set -u; cd /data/home/yanzezhang/Documents/RoboticAgent/Friday; K=$1; fail=0
for S in scene2 scene1; do for A in B0 B1 B2; do
  pilot/run.sh python scripts/compare_equiv.py --a ../outputs/pilot/c1gate_${K}_${S}_${A} --b ../outputs/pilot/agent11_${S}_${A} --prefix --cross-version --out ../outputs/pilot/c1gate_${K}_${S}_${A}.compare.json || fail=1
done; done
echo "compare $K: $([ $fail = 0 ] && echo ALL IDENTICAL || echo SOME DIFFERENT)"; exit $fail
```
Run: `bash .superpowers/sdd/2026-10-09-agent-v12-c1/compare_all.sh record` → Expected: `ALL IDENTICAL` (B0/B1: byte-identical after the exclusions; B2: identical after the latency exclusions = decision-identical, the stronger statement). A DIFFERENT here means the transport layer changed behaviour or the servers no longer answer as in October 2026; stop and investigate before any replay (compare the recording run with a second recording run to separate the two causes).

- [ ] **Step 3: Replay on the finished tree (after Task 9; no server needed)**

`replay_prefixes.sh` is `record_prefixes.sh` with `W=/data/home/yanzezhang/Documents/RoboticAgent/Friday`, `--cache-mode replay`, outputs `c1gate_replay_…`. Before launching: `git status --short` must show no modified pinned file (B's untracked new modules are fine); record `git rev-parse HEAD` as `REPLAY_SHA` in the ledger. Run it in tmux `cap-c1replay`; expected six `exit 0` and, in each log's last line, `perception cache replay {'hits': N}` with no `CacheMiss`.

Then: `bash .superpowers/sdd/2026-10-09-agent-v12-c1/compare_all.sh replay` → Expected: `ALL IDENTICAL`. Also check the new artefacts of each replay run:

```bash
for d in ../outputs/pilot/c1gate_replay_*/; do echo $d; python3 - "$d" <<'EOF'
import json, sys, os
d = sys.argv[1]; m = json.load(open(d + "meta.json"))
assert m["perception_cache"]["mode"] == "replay" and m["core_version"] and m["stamps_read_rule"] == {"use": 0, "weak_prior": 0, "ignore": 0, "no_sidecar": True}
ep = [json.loads(l) for l in open(d + "store/episodes.jsonl")]; st = [json.loads(l) for l in open(d + "steps.jsonl")]
assert len(ep) == len(st) and [e["call_id"] for e in ep] == [s["call_id"] for s in st]
side = json.load(open(d + "store/stamps.json")); cap = json.load(open(d + "store/capability.json"))
assert set(side["entries"]) == {e["key"] for e in cap["entries"]}
print("ok", len(ep), "episodes", len(side["entries"]), "stamped entries")
EOF
done
```

- [ ] **Step 4: The `--store-init` check (replay, scene 2, B2, 48 states)**

```bash
pilot/run.sh python scripts/run_agent.py --scene scene2 --layouts-from ../outputs/pilot/transfer_scene2 --out ../outputs/pilot/c1gate_storeinit_scene2_B2 --arm B2 --perturbations 3 --ask-cost 30 --yesno-weight 0.0 --limit 48 \
  --store-init ../outputs/pilot/agent11_scene2_B2/store --perception-cache ../outputs/pilot/perception_cache_v11 --cache-mode replay --tool-tag "$TAG"
```
Expected: the `[warn] … read-only, learning off` line; `meta.json["table_read_only"] == true`, `stamps_read_rule.no_sidecar == true`; the run completes. (Its decisions differ from the fresh run by design: it predicts from v1.1's final table; nothing is compared.)

- [ ] **Step 5: The test suite**

Run: `pilot/run.sh pytest tests -q` → Expected: `387 passed, 52 skipped` (no failure, no error; the skipped ones are the simulator tests). Optionally `PILOT_SLOW=1 pilot/run.sh pytest tests -q` when the servers are up (the one slow agent test needs them).

- [ ] **Step 6: Report, pre-declaration note, spec note, sync**

Write `docs/capability-agent-v12-commit1-gate.md`: what was run (commits `RECORD_SHA`, `REPLAY_SHA`; the six prefixes; the tool tag; cache size and hit counts), the twelve comparison results (paths of the `.compare.json` files), the artefact checks, the store-init check, the test counts, the verdict, and the limits (prefix size; B2's identity is up to the excluded latency fields; the cache does not prove server determinism, B-0016 (2)). Append below the pre-declaration's Gates table: `**G-0 outcome (<date>):** passed on the 112 / 48-state prefixes of B0, B1, B2 in both scenes (report: capability-agent-v12-commit1-gate.md).` or the failure note with the pre-registered consequence. Add the dated outcome line to spec §5.1 and replace its "the 41 tests pass" by the real counts. Update `PROJECT.md` (§7 commit 1 row, §1.2, header revision), the ledger, and send B the field names of `RunRecord` / `PhaseRecord` and the `Registry` shape (B-0031's two questions): B's `DrawerPrimitive` should return a `CallRecord`-shaped record or call `run_record_from_call` itself; `JointContext` / `ArticulatedWorld` subclasses are executor-side adapters and stay out of `PINNED_CORE`.

```bash
git add docs/capability-agent-v12-commit1-gate.md docs/capability-agent-v12-predeclaration.md docs/superpowers/specs/2026-10-08-memory-system-v12-design.md PROJECT.md docs/agents/agent-a.md .superpowers/sdd/2026-10-09-agent-v12-c1/
git -c user.name="Agent A" -c user.email="yzhan361@uic.edu" commit -F - <<'MSG'
[A] v1.2 commit 1, task 10: gate G-0 report (record on RECORD_SHA, replay on REPLAY_SHA, twelve prefix comparisons), pre-declaration and spec outcome notes, PROJECT.md sync

Co-Authored-By: Claude Fable 5.1 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01XkdSP8MjioWUzvFtZHxzBh
MSG
```
Finally remove the worktree: `git worktree remove ../Friday-c1-record`.

---

## Effort, order and coordination

| task | nominal effort | needs |
|---|---|---|
| 1 comparison tool | 0.5 d | — |
| 2 replay transport | 1 d | — |
| gate recording (10.1-10.2) | 1 h 45 min GPU, both servers | user's GPU window; runs from a worktree at `RECORD_SHA` while 3-9 proceed |
| 3 records | 0.5 d | 2 (import order only) |
| 4 registry | 1 d | 3 |
| 5 PINNED split | 0.25 d | 4 |
| 6 stamps | 0.5 d | 4, 5 |
| 7 episode log | 0.75 d | 3, 4 |
| 8 memory switches | 0.75 d | 4, 7 |
| 9 offline tools | 0.75 d | 4 |
| 10 gate replay + report | 0.5 d + about 1.5 h CPU/EGL | 1-9, the recording |

About 6.5 nominal days (the spec's estimate was 4.5-5 days plus 2-3 for the hooks); by the project's experience the calendar is set by the GPU window and the user's review, not by these numbers.

**Agent B.** B's kitchen package adds new modules only. Commit 1 edits `perception.py`, `grounding.py`, `agent/*`, `scripts/run_agent.py` and adds files; it does not touch `scene.py`, `collision.py`, `kinematics.py`, `planner.py`, `primitive.py`, `predicates.py`, `layouts.py`, `scenecfg.py`, `geometry2d.py`, `harness.py` (B's T-X2 and drawer pins). Tell B at Task 2 (the list above) and at Task 10 (the record shapes). B must not modify any pinned file between `REPLAY_SHA` and the end of the replay runs.

## Self-review notes (done while writing; kept for the executor)

- Spec §5.1 coverage: item 1 → Task 3; item 2 → Task 4; item 3 → Task 6; item 4 → Tasks 1 and 2; item 5 → Tasks 7 and 8 (`--store-init` read rule in Task 6); item 6 → Tasks 5 and 6 (events live in the registry and the sidecar, never in `capability.json`); item 7 → Task 9; gate X1 / G-0 → Task 10. Spec §1.2 read rule → Task 6 (reported, not applied). Spec §2.1 fields of `episodes.jsonl` → Task 7 (belief snapshot, roles, candidate actions with p and cost, planner's collision set as `planner.blocked`, success step, bindings applied and excluded candidates, recovery handlers as `recoveries`, run records).
- Names used across tasks: `self.skills.call` (4, used by none of the later tasks directly), `run_records` (3 → 7), `registry.DEFAULT.kind_of_entry` / `routines_of_kind` (4 → 6, 8, 9), `versions["core"|"executor"|"perception"]` (5 → 6), `current_stamps` argument order `(core, executor, perception, tool_tag, environment_id, family, privileges)` (6 and run_agent), `StepConfig.memory_off/memory_freeze` and the episode `memory` dict (7 → 8), `ALLOWED_NEW_KEYS` in `equiv.py` lists every meta key added by Tasks 2, 5, 6 and 8 (`perception_cache`, `core_version`, `executor_version`, `perception_version`, `pinned_*`, `family`, `privileges`, `stamps`, `stamps_read_rule`, `memory`, `tool_tag`); if a task adds another meta key, add it there in the same commit.
- Test counts: 339 → 348 → 355 → 364 → 369 → 370 → 374 → 376 → 382 → 387 passed, 52 skipped throughout.
- Known residual risk: the PNG encoding behind the cache key is PIL's; the record and replay runs use the same interpreter, so the keys match. The latency fields (`latency_s`) differ between a live and a replayed run by construction and are excluded by B-0016's list.
