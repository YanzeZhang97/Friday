"""Per-entry dependency stamps (spec §1.2, §5.1 item 3), kept beside the capability table in store/stamps.json; capability.json is untouched. Commit 1 writes
the stamps and reports what the read rule would do with a --store-init table; no decision reads them yet (commit 2 does)."""
from __future__ import annotations

STAMP_KEYS = ("body", "tool", "env", "family", "privileges")
OWN_STAMP = {"B": "body", "T": "tool", "E": "env"}      # the kind's own stamp: when it differs the entry is not read (spec §1.2)


def current_stamps(executor_version: str, perception_version: str, tool_tag: str | None, environment_id: str, family: str, privileges: tuple,
                   lp_hash: str | None = None) -> dict:
    """body = the executor-side code (spec §1.1: arm, gripper, controller, executor, planner and collision model; the decision loop's version is the
    whole-store lock, not a body invalidator); tool = the models' tag, the perception-side code and the language-prior cache's hash; env = the
    environment id; family; the privilege set."""
    return {"body": executor_version, "tool": f"{tool_tag or 'live'}|{perception_version}" + (f"|lp={lp_hash}" if lp_hash else ""), "env": environment_id,
            "family": family, "privileges": sorted(privileges)}


def entry_stamps(entries: dict, registry, current: dict, previous: dict | None = None) -> dict:
    """The sidecar's entries for a table about to be saved. An entry whose `n` is unchanged since `previous` (the sidecar loaded at start) keeps the
    stamps, status and decision count it was learned under; an entry updated in this run takes the current stamps (its status is kept)."""
    prev = (previous or {}).get("entries") or {}
    out = {}
    for key, e in entries.items():
        n = float(e["n"]); old = prev.get(key)
        if old is not None and float(old.get("n", -1.0)) == n:
            out[key] = {**old, "n": n}
        else:
            out[key] = {"kind": registry.kind_of_entry(key), "event": registry.event_of(key), "n": n,
                        "status": (old or {}).get("status", "tentative"), "decisions_changed": (old or {}).get("decisions_changed", 0), "stamps": dict(current)}
    return out


def read_rule(entry: dict, current: dict) -> str:
    """'use' when every stamp matches; 'ignore' when the kind's own stamp differs; 'weak_prior' otherwise (the mean kept with n truncated to 2, commit 2)."""
    es = entry.get("stamps", {})
    if all(es.get(k) == current.get(k) for k in STAMP_KEYS):
        return "use"
    own = OWN_STAMP.get(entry.get("kind"))
    if own is not None and es.get(own) != current.get(own):
        return "ignore"
    return "weak_prior"


def stampable_entries(table) -> dict:
    """The table's Beta entries and its cost entries (commit 2) under one map, for the sidecar."""
    return {**table.entries, **table.costs}


def apply_read_rule(table, sidecar: dict | None, current: dict) -> dict:
    """Commit 2, Task 1: the read rule applied to a loaded table. 'ignore' drops the entry (its own stamp changed); 'weak_prior' keeps the mean with n
    truncated to 2 (spec §1.2); 'use' leaves it; an entry the sidecar does not know, or no sidecar at all, counts as 'use'. Returns the counts."""
    out = {"use": 0, "weak_prior": 0, "ignore": 0}
    known = (sidecar or {}).get("entries") or {}
    for key in list(table.entries) + list(table.costs):
        se = known.get(key)
        rule = read_rule(se, current) if se is not None else "use"
        out[rule] += 1
        if rule == "ignore":
            table.entries.pop(key, None); table.costs.pop(key, None)
        elif rule == "weak_prior":
            if key in table.entries:
                e = table.entries[key]; p = e["alpha"] / (e["alpha"] + e["beta"])
                e["alpha"], e["beta"], e["n"] = 2.0 * p, 2.0 * (1.0 - p), 2.0
            else:
                table.costs[key]["n"] = min(int(table.costs[key]["n"]), 2)
    return out


def read_rule_report(sidecar: dict | None, current: dict) -> dict:
    out = {"use": 0, "weak_prior": 0, "ignore": 0, "no_sidecar": sidecar is None}
    for e in (sidecar or {}).get("entries", {}).values():
        out[read_rule(e, current)] += 1
    return out
