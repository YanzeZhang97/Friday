### Task 3: World knowledge and the store (`agent/knowledge.py`, `agent/persist.py`)

**Files:**
- Create: `pilot/cap_pilot/agent/knowledge.py`, `pilot/cap_pilot/agent/persist.py`
- Test: `pilot/tests/test_agent_persist.py`

**Interfaces:**
- Consumes: Task 1 (`ObjectBelief`, `ENV_EXTENT_INITIAL_M`, `ENV_EXTENT_FACTOR`; the extent convention `[hx, hy, hz]`), Task 2 (`CapabilityTable`, `CapabilityReadOnly`, `load_priors`), `cap_pilot.amodal.AmodalCorrector` (`state()`, `load()`), `cap_pilot.amodal._guard_names`.
- Produces:
  - `Knowledge(environment_id)`: `.bindings`, `.facts`, `.extents`, `.clarified`; `pair_key(a, b) -> str`; `bind(name, shape_bin, excludes, question_record)`; `declare_different(a, b)`; `different(a, b) -> bool`; `distinct_pairs() -> set[tuple]`; `name_class(name, confusable_pairs: set) -> str`; `record_extent(shape_bin, extent: [hx, hy, hz])` (records max(extent), the environment check's quantity); `env_p90(shape_bin) -> float`; `to_dict()`, `from_dict(d)` (extra keys such as the store's `version` are ignored).
  - `apply_bindings(ob: ObjectBelief, know: Knowledge, confusable_pairs: set) -> list[str]` (excluded candidate ids; sets `ob.name_class`).
  - `ENV_P90_INITIAL_M = ENV_EXTENT_INITIAL_M / ENV_EXTENT_FACTOR` (0.10).
  - `module_version(paths: list[str]) -> str` (sha1[:12] over the files' bytes in order).
  - `guard_record(rec: dict, what: str)` (recursive `_guard_names` over dict keys, lists included).
  - `Store(root, version, environment_id)`: `.paths` dict (`table`, `corrector`, `knowledge` = `knowledge_<environment_id>.json`, `cases`, `meta`), `.status`, `.meta = {version, environment_id, corrector_reset}`; `load_table(priors) -> CapabilityTable` (fresh / loaded / read-only on a version mismatch), `save_table(table)` (capability.json carries the table's `version` and the store's `environment_id`), `load_knowledge() -> Knowledge` (the store's environment; another environment's file gives a fresh Knowledge), `save_knowledge(k)` (knowledge.json carries `environment_id` and `version`), `load_corrector(factory) -> AmodalCorrector` (corrector.json = `{"version", "environment_id", "state"}`; a file from another version is not loaded: `factory()` is returned, `status["corrector"] = "reset"` and `corrector_reset: true` goes into the store's `meta.json`), `save_corrector(c)`, `append_case(rec)` (every row gets `version` and `environment_id`, then the guard); `StoreVersionMismatch`.

- [ ] **Step 1: Write the failing tests**

```python
# pilot/tests/test_agent_persist.py
import json, os, pytest
from cap_pilot.agent.belief import ObjectBelief
from cap_pilot.agent.capability import CapabilityReadOnly, load_priors
from cap_pilot.agent.knowledge import Knowledge, apply_bindings, ENV_P90_INITIAL_M
from cap_pilot.agent.persist import Store, guard_record, module_version
from cap_pilot.amodal import AmodalCorrector

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRIORS = load_priors(os.path.join(HERE, "cap_pilot", "agent", "priors_v1.json"))
PAIRS = {("ketchup", "tomato sauce")}


def test_knowledge_bindings_facts_and_name_class():
    k = Knowledge("scene1")
    assert k.name_class("tomato sauce", PAIRS) == "confusable_unbound" and k.name_class("cream cheese box", PAIRS) == "plain"
    k.bind("ketchup", "tall", ["tomato sauce"], {"q": "which", "answer": "C"}); k.declare_different("ketchup", "tomato sauce")
    assert k.name_class("ketchup", PAIRS) == "bound" and k.different("tomato sauce", "ketchup") and k.distinct_pairs() == {("ketchup", "tomato sauce")}
    d = json.loads(json.dumps(k.to_dict()))
    assert Knowledge.from_dict(d).bindings["ketchup"]["shape_bin"] == "tall"
    k.bind("ketchup", None, ["milk"], {"q": "which", "answer": "none"})          # a later answer without a bin keeps the bin and adds the exclusion
    assert k.bindings["ketchup"]["shape_bin"] == "tall" and k.bindings["ketchup"]["excludes"] == ["milk", "tomato sauce"]
    k.bind("tomato sauce", None, ["ketchup"], {"q": "which", "answer": "cannot tell"})
    assert k.name_class("tomato sauce", PAIRS) == "confusable_unbound"             # bound needs a shape bin


def test_env_p90_initial_then_from_records():
    k = Knowledge("e")
    assert k.env_p90("medium") == pytest.approx(ENV_P90_INITIAL_M)
    for v in (0.09, 0.10, 0.11, 0.10, 0.12):
        k.record_extent("medium", [0.05, 0.04, v])                 # [hx, hy, hz] of a standing object: its largest side is recorded
    assert 0.11 <= k.env_p90("medium") <= 0.12 and k.env_p90("tall") == pytest.approx(ENV_P90_INITIAL_M)


def test_apply_bindings_excludes_contradicting_shapes():
    k = Knowledge("e"); k.bind("ketchup", "tall", ["tomato sauce"], {}); k.declare_different("ketchup", "tomato sauce")
    ob = ObjectBelief("tomato_sauce_1", "tomato sauce")
    bottle = ob.add_candidate([-0.3, -0.42, 0.5], [0.04, 0.03, 0.15], None, 5.0, "agentview")
    can = ob.add_candidate([0.02, -0.1, 0.5], [0.065, 0.06, 0.1], None, 1.3, "agentview")
    excluded = apply_bindings(ob, k, PAIRS)
    assert excluded == [] and ob.name_class == "confusable_unbound"                # no bin of its own: the other's bin forbids nothing (two bodies may share a bin)
    k.bind("tomato sauce", "medium", ["ketchup"], {})
    ob2 = ObjectBelief("tomato_sauce_1", "tomato sauce"); ob2.add_candidate([-0.3, -0.42, 0.5], [0.04, 0.03, 0.15], None, 5.0, "agentview")
    assert apply_bindings(ob2, k, PAIRS) == ["tomato_sauce_1#0"] and ob2.name_class == "bound"


def test_guard_record_recurses():
    guard_record({"a": {"b": [{"c": 1}]}}, "rec")
    with pytest.raises(ValueError):
        guard_record({"a": {"b": [{"err_norm": 1}]}}, "rec")
    with pytest.raises(ValueError):
        guard_record({"preferred": 1}, "rec")     # 'err' is a substring: the guard is deliberately coarse


def test_store_round_trip_and_stamps(tmp_path):
    files = [os.path.join(HERE, "cap_pilot", "agent", "capability.py"), os.path.join(HERE, "cap_pilot", "agent", "belief.py")]
    v = module_version(files)
    assert len(v) == 12 and v == module_version(files)
    s = Store(str(tmp_path), v, "scene1")
    t = s.load_table(PRIORS); assert s.status["table"] == "fresh"
    t.update("Act.success", {"shape_bin": "medium"}, True, 1.0); t.update("VerifyMarked.right", {"n_cands": "2", "all_visible": True}, True, 0.8); s.save_table(t)   # a bool in a key: the guarded write must pass
    k = s.load_knowledge(); k.declare_different("a", "b"); s.save_knowledge(k)
    c = s.load_corrector(lambda: AmodalCorrector("binned", "contact")); s.save_corrector(c)
    s.append_case({"step": "s0", "status": "contested"})
    stamped = {f: json.load(open(s.paths[f])) for f in ("table", "knowledge", "corrector")}
    assert all(d["environment_id"] == "scene1" and d["version"] == v for d in stamped.values()) and set(stamped["corrector"]) == {"version", "environment_id", "state"}
    s2 = Store(str(tmp_path), v, "scene1")
    assert s2.load_table(PRIORS).predict("Act.success", {"shape_bin": "medium"})["known"] is True and s2.status["table"] == "loaded"
    assert s2.load_knowledge().different("a", "b") and isinstance(s2.load_corrector(lambda: None), AmodalCorrector) and s2.status["corrector"] == "loaded"
    rows = [json.loads(l) for l in open(s2.paths["cases"])]
    assert len(rows) == 1 and rows[0]["version"] == v and rows[0]["environment_id"] == "scene1"
    s3 = Store(str(tmp_path), v, "scene2"); k3 = s3.load_knowledge()
    assert k3.facts == {} and s3.status["knowledge"] == "fresh"                       # another environment starts its own knowledge ...
    s3.save_knowledge(k3)
    assert Store(str(tmp_path), v, "scene1").load_knowledge().different("a", "b")    # ... in its own file, so scene 1's survives
    assert os.path.basename(s3.paths["knowledge"]) == "knowledge_scene2.json" and os.path.basename(s.paths["knowledge"]) == "knowledge_scene1.json"


def test_store_version_mismatch_is_read_only(tmp_path):
    s = Store(str(tmp_path), "aaaaaaaaaaaa", "e"); t = s.load_table(PRIORS); s.save_table(t)
    s2 = Store(str(tmp_path), "bbbbbbbbbbbb", "e"); t2 = s2.load_table(PRIORS)
    assert s2.status["table"] == "read_only" and t2.read_only is True
    with pytest.raises(CapabilityReadOnly):
        t2.update("Act.success", {}, True, 1.0)


def test_corrector_from_another_version_is_reset(tmp_path):
    s = Store(str(tmp_path), "aaaaaaaaaaaa", "e"); s.save_corrector(AmodalCorrector("binned", "contact"))
    s2 = Store(str(tmp_path), "bbbbbbbbbbbb", "e"); fresh = AmodalCorrector("binned", "contact")
    assert s2.load_corrector(lambda: fresh) is fresh and s2.status["corrector"] == "reset"
    meta = json.load(open(s2.paths["meta"]))
    assert meta["corrector_reset"] is True and meta["version"] == "bbbbbbbbbbbb" and meta["environment_id"] == "e"


def test_append_case_refuses_truth_fields(tmp_path):
    s = Store(str(tmp_path), "v", "e")
    with pytest.raises(ValueError):
        s.append_case({"true_xy": [0, 0]})
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `pilot/run.sh pytest tests/test_agent_persist.py -q`
Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Implement `knowledge.py`**

```python
"""Knowledge about one environment (spec Section 7): name bindings (shape bin plus exclusions) and distinctness facts from the task giver's answers, the
extents of confirmed objects per shape bin for the environment check. Updated from answers and interaction only, never from the truth."""
from __future__ import annotations
from dataclasses import dataclass, field
import time
import numpy as np
from cap_pilot.agent.belief import ObjectBelief, ENV_EXTENT_INITIAL_M, ENV_EXTENT_FACTOR

ENV_P90_INITIAL_M = ENV_EXTENT_INITIAL_M / ENV_EXTENT_FACTOR     # 0.10: the living-room scenes' labelled start; replaced by counts after 5 confirmed extents
MIN_EXTENT_RECORDS = 5


@dataclass
class Knowledge:
    environment_id: str
    bindings: dict = field(default_factory=dict)
    facts: dict = field(default_factory=dict)
    extents: dict = field(default_factory=dict)
    clarified: list = field(default_factory=list)

    @staticmethod
    def pair_key(a: str, b: str) -> str:
        return "|".join(sorted((a, b)))

    def bind(self, name: str, shape_bin: str | None, excludes: list, question_record: dict) -> None:
        """A binding from the task giver's answer. An answer without a shape bin ('none', 'cannot tell') never erases a bin learned earlier, the
        exclusions accumulate, the latest question record is kept."""
        old = self.bindings.get(name, {})
        if shape_bin is None:
            shape_bin = old.get("shape_bin")
        self.bindings[name] = {"shape_bin": shape_bin, "excludes": sorted(set(old.get("excludes", [])) | set(excludes)), "question_record": dict(question_record),
                               "created": old.get("created") or time.strftime("%Y-%m-%d %H:%M:%S")}

    def declare_different(self, a: str, b: str) -> None:
        self.facts[self.pair_key(a, b)] = "different"

    def different(self, a: str, b: str) -> bool:
        return self.facts.get(self.pair_key(a, b)) == "different"

    def distinct_pairs(self) -> set:
        return {tuple(k.split("|")) for k, v in self.facts.items() if v == "different"}

    def name_class(self, name: str, confusable_pairs: set) -> str:
        """'bound' needs a binding with a shape bin: an answer of 'none' or 'cannot tell' spends the clarification but leaves the name confusable."""
        if self.bindings.get(name, {}).get("shape_bin") is not None:
            return "bound"
        return "confusable_unbound" if any(name in p for p in confusable_pairs) else "plain"

    def record_extent(self, shape_bin: str | None, extent: list) -> None:
        """A confirmed object's extent [hx, hy, hz]: its largest side enters the environment check of its shape bin (spec 3.2 d)."""
        self.extents.setdefault(shape_bin or "", []).append(float(max(extent)))

    def env_p90(self, shape_bin: str | None) -> float:
        v = self.extents.get(shape_bin or "", [])
        return float(np.percentile(v, 90)) if len(v) >= MIN_EXTENT_RECORDS else ENV_P90_INITIAL_M

    def to_dict(self) -> dict:
        return {"environment_id": self.environment_id, "bindings": self.bindings, "facts": self.facts, "extents": self.extents, "clarified": self.clarified}

    @classmethod
    def from_dict(cls, d: dict) -> "Knowledge":
        return cls(d["environment_id"], dict(d.get("bindings", {})), dict(d.get("facts", {})), {k: list(v) for k, v in d.get("extents", {}).items()}, list(d.get("clarified", [])))


def apply_bindings(ob: ObjectBelief, know: Knowledge, confusable_pairs: set) -> list:
    """Candidates whose shape bin contradicts the name's binding, or carries the shape bin bound to a name declared different when the two bound bins
    differ, are excluded (spec Section 7, amended at execution: distinct bodies may share a bin, so a name without a bin excludes nothing). Positions
    move between states, so bindings act through shape bins, never positions."""
    ob.name_class = know.name_class(ob.prompt, confusable_pairs)
    own = know.bindings.get(ob.prompt, {})
    forbidden = set()
    for other, b in know.bindings.items():
        if other != ob.prompt and know.different(ob.prompt, other) and b.get("shape_bin") and own.get("shape_bin") and b["shape_bin"] != own["shape_bin"]:
            forbidden.add(b["shape_bin"])                                     # R-25: two bodies may share a bin, so a name without a bin excludes nothing
    excluded = []
    for c in ob.candidates:
        if c.shape_bin is None or c.id in ob.excluded:
            continue
        if (own.get("shape_bin") and c.shape_bin != own["shape_bin"]) or c.shape_bin in forbidden:
            ob.excluded.append(c.id); excluded.append(c.id)
    ob.update_status()
    return excluded
```

- [ ] **Step 4: Implement `persist.py`**

```python
"""The store (spec Section 7): capability table, corrector state, environment knowledge and the failure case library under one directory. Every file is
stamped with the module version and the environment id; a table from another version is read-only, a corrector from another version is not loaded (a
fresh one starts and `corrector_reset` is recorded in the store's meta.json). Every case written here passes the truth-name guard."""
from __future__ import annotations
import hashlib, json, os
from cap_pilot.amodal import _guard_names, AmodalCorrector
from cap_pilot.agent.capability import CapabilityTable
from cap_pilot.agent.knowledge import Knowledge


class StoreVersionMismatch(RuntimeError):
    pass


def module_version(paths: list) -> str:
    h = hashlib.sha1()
    for p in paths:
        h.update(open(p, "rb").read())
    return h.hexdigest()[:12]


def guard_record(rec, what: str) -> None:
    if isinstance(rec, dict):
        _guard_names(rec.keys(), what)
        for v in rec.values():
            guard_record(v, what)
    elif isinstance(rec, (list, tuple)):
        for v in rec:
            guard_record(v, what)


class Store:
    def __init__(self, root: str, version: str, environment_id: str):
        self.root, self.version, self.environment_id = root, version, environment_id
        os.makedirs(root, exist_ok=True)
        self.paths = {k: os.path.join(root, f) for k, f in (("table", "capability.json"), ("corrector", "corrector.json"), ("knowledge", f"knowledge_{environment_id}.json"),
                                                               ("cases", "cases.jsonl"), ("meta", "meta.json"))}
        self.status = {}
        self.meta = {"version": version, "environment_id": environment_id, "corrector_reset": False}

    def _write_meta(self) -> None:
        json.dump({**self.meta, "status": dict(self.status)}, open(self.paths["meta"], "w"), indent=1)

    def load_table(self, priors: dict) -> CapabilityTable:
        p = self.paths["table"]
        if not os.path.exists(p):
            self.status["table"] = "fresh"; self._write_meta()
            return CapabilityTable(priors, self.version)
        t = CapabilityTable.from_dict(json.load(open(p)))
        if t.version != self.version:
            t.read_only = True; self.status["table"] = "read_only"
        else:
            self.status["table"] = "loaded"
        self._write_meta()
        return t

    def save_table(self, table: CapabilityTable) -> None:
        if table.read_only:
            raise StoreVersionMismatch("a read-only table is not saved over its original")
        rec = {**table.to_dict(), "environment_id": self.environment_id}
        guard_record(rec, "table")
        json.dump(rec, open(self.paths["table"], "w"), indent=1)

    def load_knowledge(self) -> Knowledge:
        p = self.paths["knowledge"]                                          # one file per environment: another environment's knowledge is never overwritten (spec 7)
        if os.path.exists(p):
            d = json.load(open(p))
            if d.get("environment_id") == self.environment_id:
                self.status["knowledge"] = "loaded"
                return Knowledge.from_dict(d)
        self.status["knowledge"] = "fresh"
        return Knowledge(self.environment_id)

    def save_knowledge(self, k: Knowledge) -> None:
        rec = {**k.to_dict(), "version": self.version}
        guard_record(rec, "knowledge")
        json.dump(rec, open(self.paths["knowledge"], "w"), indent=1)

    def load_corrector(self, factory) -> AmodalCorrector:
        p = self.paths["corrector"]
        if os.path.exists(p):
            d = json.load(open(p))
            if d.get("version") == self.version:
                self.status["corrector"] = "loaded"; self._write_meta()
                return AmodalCorrector.load(d["state"])
            self.meta["corrector_reset"] = True; self.status["corrector"] = "reset"
        else:
            self.status["corrector"] = "fresh"
        self._write_meta()
        return factory()

    def save_corrector(self, c: AmodalCorrector) -> None:
        rec = {"version": self.version, "environment_id": self.environment_id, "state": c.state()}
        guard_record(rec, "corrector")                                     # every store file passes the guard (Global Constraints)
        json.dump(rec, open(self.paths["corrector"], "w"), indent=1)

    def append_case(self, rec: dict) -> None:
        row = {**rec, "version": self.version, "environment_id": self.environment_id}
        guard_record(row, "case")
        with open(self.paths["cases"], "a") as f:
            f.write(json.dumps(row) + "\n")
```

- [ ] **Step 5: Run the tests**

Run: `pilot/run.sh pytest tests/test_agent_persist.py tests/test_agent_belief.py -q`
Expected: 23 passed.

- [ ] **Step 6: Snapshot**

Run: `bash .superpowers/sdd/2026-10-03-agent-v1/snap.sh task-3`

