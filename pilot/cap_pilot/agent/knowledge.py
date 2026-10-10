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
    exemplars: dict = field(default_factory=dict)      # commit 2 Task 6: name -> [{"features", "extractor", "created", "question_record", "uses", "wrong_matches", "retired"}]

    @staticmethod
    def pair_key(a: str, b: str) -> str:
        return "|".join(sorted((a, b)))

    def bind(self, name: str, shape_bin: str | None, excludes: list, question_record: dict) -> None:
        """A binding from the task giver's answer. An answer without a shape bin ('none', 'cannot tell') never erases a bin learned earlier; an answer
        with another bin than the bound one keeps the earlier bin and is listed under "conflicts" ({new_bin, question_record}), so an exclusion never
        flips silently (amended after the runs, 2026-10-06); the exclusions accumulate, the latest question record is kept."""
        old = self.bindings.get(name, {})
        conflicts = list(old.get("conflicts", []))
        if shape_bin is None:
            shape_bin = old.get("shape_bin")
        elif old.get("shape_bin") is not None and shape_bin != old["shape_bin"]:
            conflicts.append({"new_bin": shape_bin, "question_record": dict(question_record)})
            shape_bin = old["shape_bin"]
        self.bindings[name] = {"shape_bin": shape_bin, "excludes": sorted(set(old.get("excludes", [])) | set(excludes)), "question_record": dict(question_record),
                               "created": old.get("created") or time.strftime("%Y-%m-%d %H:%M:%S")}
        if conflicts:
            self.bindings[name]["conflicts"] = conflicts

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

    # ---- exemplars (commit 2 Task 6, spec v1.2 2.4)
    def add_exemplar(self, name: str, features, extractor: str, question_record: dict) -> int:
        """A new exemplar from a confirmed candidate's crop (an answer creates one; the earlier ones stay, retired or not). Returns its index."""
        self.exemplars.setdefault(name, []).append({"features": [float(v) for v in features], "extractor": extractor, "created": time.strftime("%Y-%m-%d %H:%M:%S"),
                                                   "question_record": dict(question_record), "uses": 0, "wrong_matches": 0, "retired": False})
        return len(self.exemplars[name]) - 1

    def active_exemplars(self, name: str, extractor: str | None = None) -> list:
        """The name's exemplars that are not retired (and of this extractor, when given); the list keeps the indices of `self.exemplars[name]` by position."""
        return [e if (not e.get("retired") and (extractor is None or e.get("extractor") == extractor)) else {**e, "retired": True} for e in self.exemplars.get(name, [])]

    def note_match(self, name: str, index: int, right: bool) -> dict:
        """The verdict on an acted candidate the exemplar had matched: a use, and a wrong match when the leader was wrong; two wrong matches retire it."""
        e = self.exemplars[name][index]
        e["uses"] = int(e.get("uses", 0)) + 1
        if not right:
            e["wrong_matches"] = int(e.get("wrong_matches", 0)) + 1
            if e["wrong_matches"] >= 2:
                e["retired"] = True
        return {"name": name, "index": index, "uses": e["uses"], "wrong_matches": e["wrong_matches"], "retired": e["retired"]}

    def to_dict(self) -> dict:
        return {"environment_id": self.environment_id, "bindings": self.bindings, "facts": self.facts, "extents": self.extents, "clarified": self.clarified, "exemplars": self.exemplars}

    @classmethod
    def from_dict(cls, d: dict) -> "Knowledge":
        return cls(d["environment_id"], dict(d.get("bindings", {})), dict(d.get("facts", {})), {k: list(v) for k, v in d.get("extents", {}).items()}, list(d.get("clarified", [])),
                   {k: [dict(e) for e in v] for k, v in d.get("exemplars", {}).items()})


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
