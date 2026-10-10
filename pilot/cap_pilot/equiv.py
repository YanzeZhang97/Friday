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
# A replay run against its own recording differs in the cache mode by construction (same cache directory and tag).
EXCLUDE_RECORD_REPLAY = {"meta.json": ("perception_cache.mode",)}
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


def patterns_for(rel: str, cross_version: bool, record_replay: bool = False) -> tuple:
    pats = ()
    for table in (EXCLUDE,) + ((EXCLUDE_CROSS_VERSION,) if cross_version else ()) + ((EXCLUDE_RECORD_REPLAY,) if record_replay else ()):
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


def _knowledge_files(d: str) -> set:
    s = os.path.join(d, "store")
    return {f for f in os.listdir(s) if f.startswith("knowledge_")} if os.path.isdir(s) else set()


def _belongs(name: str, tags: set, plans: tuple) -> bool:
    """Whether an image file belongs to one of the states `tags` ({layout_id}-{k}): run_agent names images `[{plan}_]{tag}_<rest>.png`."""
    for p in sorted(plans, key=len, reverse=True):
        if name.startswith(p + "_"):
            name = name[len(p) + 1:]; break
    return any(name.startswith(t + "_") for t in tags)


def compare_runs(a: str, b: str, cross_version: bool = False, prefix: bool = False, images: bool = True, record_replay: bool = False) -> Report:
    rep = Report()
    knowledge = sorted(_knowledge_files(a) | _knowledge_files(b))                        # a file present on one side only counts as a difference
    json_files = ["meta.json"] + ([] if prefix else list(STORE_JSON) + [f"store/{f}" for f in knowledge])
    jobs, tags, plans = None, None, ()
    if prefix:
        ja, jb = jobs_of(os.path.join(a, "order.json")), jobs_of(os.path.join(b, "order.json"))
        c = Counter()
        if jb[:len(ja)] != ja:
            c["order prefix differs or a state is missing on the reference side"] += 1
        rep.files["order.json"] = dict(c); jobs = set(ja); tags = {f"{l}-{k}" for l, k in ja}
        rep.notes.append(f"prefix mode: {len(ja)} states of {os.path.basename(a)}; store files not compared")
    for rel in json_files:
        fa, fb = os.path.join(a, rel), os.path.join(b, rel)
        if not (os.path.exists(fa) and os.path.exists(fb)):
            rep.files[rel] = {"(missing on a side)": 1}; continue
        pats = patterns_for(rel, cross_version, record_replay)
        da, db = json.load(open(fa)), json.load(open(fb)); extra = Counter()
        if prefix and rel == "meta.json":                                               # a --limit run records its own state count: it must be the prefix's, and it differs from the full run's by construction
            if da.get("n_states") != len(jobs):
                extra["n_states != the prefix's own state count"] += 1
            da = {k: v for k, v in da.items() if k != "n_states"}; db = {k: v for k, v in db.items() if k != "n_states"}
            plans = tuple(db.get("plans") or da.get("plans") or ())
        rep.files[rel] = dict(diff(strip(da, pats), strip(db, pats), allowed_new=ALLOWED_NEW_KEYS.get(rel, ())) + extra)
    if not prefix:
        rel = "order.json"; fa, fb = os.path.join(a, rel), os.path.join(b, rel)
        rep.files[rel] = {"(missing on a side)": 1} if not (os.path.exists(fa) and os.path.exists(fb)) else dict(diff(json.load(open(fa)), json.load(open(fb))))
    for rel in JSONL:
        fa, fb = os.path.join(a, rel), os.path.join(b, rel)
        if not (os.path.exists(fa) and os.path.exists(fb)):
            rep.files[rel] = {"(missing on a side)": 1}; continue
        pats = patterns_for(rel, cross_version, record_replay)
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
        ia, ib = _md5dir(os.path.join(a, "images")), _md5dir(os.path.join(b, "images"))   # a missing directory is an empty set: every image of the other side then counts
        names = (set(ia) | {n for n in ib if _belongs(n, tags, plans)}) if prefix else set(ia) | set(ib)
        c = Counter()
        for n in sorted(names):
            if n not in ia or n not in ib:
                c["only one side"] += 1
            elif ia[n] != ib[n]:
                c["differ"] += 1
        rep.files["images"] = dict(c)
    return rep
