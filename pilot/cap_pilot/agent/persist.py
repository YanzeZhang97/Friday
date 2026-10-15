"""The store (spec Section 7): capability table, corrector state, environment knowledge and the failure case library under one directory. Every file is
stamped with the module version and the environment id; a table from another version is read-only, a corrector from another version is not loaded (a
fresh one starts and `corrector_reset` is recorded in the store's meta.json). Every case written here passes the truth-name guard."""
from __future__ import annotations
import hashlib, json, os
import numpy as np
from cap_pilot.amodal import _guard_names, AmodalCorrector
from cap_pilot.agent.capability import CapabilityTable
from cap_pilot.agent.knowledge import Knowledge


class StoreVersionMismatch(RuntimeError):
    pass


def _json_default(o):
    """harness._json_default's rule for numpy values, kept here so the store (CORE) imports without the simulator stack."""
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (np.floating, np.integer, np.bool_)):
        return o.item()
    raise TypeError(str(type(o)))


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
                                                               ("cases", "cases.jsonl"), ("meta", "meta.json"), ("stamps", "stamps.json"), ("episodes", "episodes.jsonl"))}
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
            # Amendment 2 (Commission2, 2026-10-12): a table of another module version keeps its own priors for the routines it knows and takes the
            # current declared priors for the routines it does not (v1.1's block has none for the v1.2 routines, e.g. Reliability.weight); same for costs
            known = {e["routine"] for e in t.priors.get("entries", [])}
            t.priors["entries"] = list(t.priors.get("entries", [])) + [e for e in priors.get("entries", []) if e["routine"] not in known]
            for k, v in (priors.get("costs_s") or {}).items():
                t.priors.setdefault("costs_s", {}).setdefault(k, v)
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

    def save_stamps(self, entries_meta: dict, current: dict) -> None:
        """The per-entry stamps sidecar (spec §1.2); capability.json is never touched by this."""
        rec = {"version": self.version, "environment_id": self.environment_id, "current": dict(current), "entries": entries_meta}
        guard_record({k: v for k, v in rec.items() if k != "entries"}, "stamps")
        for e in entries_meta.values():                                       # the map's keys are capability.json's entry keys (condition bins such as all_visible=True); their values are guarded
            guard_record(e, "stamps")
        json.dump(rec, open(self.paths["stamps"], "w"), indent=1)

    def load_stamps(self) -> dict | None:
        p = self.paths["stamps"]
        return json.load(open(p)) if os.path.exists(p) else None

    def append_episode(self, rec: dict) -> None:
        """One row per step with the fields the ablations and the offline audits need (spec §2.1); agent-visible, guarded."""
        row = {**rec, "version": self.version, "environment_id": self.environment_id}
        guard_record(row, "episode")
        with open(self.paths["episodes"], "a") as f:
            f.write(json.dumps(row, default=_json_default) + "\n")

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
