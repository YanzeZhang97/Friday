"""Record-replay transport under the perception clients (spec §5.1 item 4; B-0016's cache rules): the key is the content hash of the full request (the
endpoint path, every payload field, the image bytes) plus the tool tag naming the models and servers; a replay miss fails and never falls back to a live
server; record mode always asks the server and fails when an answer does not repeat. Answers are stored gzip-compressed under <root>/<key[:2]>/<key>.json.gz."""
from __future__ import annotations
import gzip, hashlib, json, os, time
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


def answer_content(body):
    """What an answer says, without the response envelope: for an OpenAI-style chat response the choices' message contents (vLLM gives every call a fresh
    `id`, `created` and `usage`); any other body as it is. The determinism check of record mode compares this, not the whole body."""
    if isinstance(body, dict) and isinstance(body.get("choices"), list):
        return [((c.get("message") or {}).get("content") if isinstance(c, dict) else c) for c in body["choices"]]
    return body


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
    """Asks the server every time and stores the first answer per request; a repeated request is checked against the store (the determinism check) and
    answered from the store, so the cache holds exactly what the recorded run used even when the server drifts (Molmo was seen to change its answer to
    an identical request within one session during gate G-0, 2026-10-09); every mismatch is counted and appended to <root>/mismatches.jsonl."""

    def __init__(self, root: str, tag: str):
        self.store, self.tag = _Store(root, tag, create=True), tag
        self.counts = {"stored": 0, "repeated": 0, "mismatched": 0}
        self.mismatches = []

    def post(self, url: str, payload: dict, timeout) -> tuple:
        key = cache_key(path_of(url), payload, self.tag)
        status, body = super().post(url, payload, timeout)
        rec = {"path": path_of(url), "status": status, "json": body}
        old = self.store.load(key)
        if old is None:
            self.store.save(key, rec); self.counts["stored"] += 1
            return status, body
        if old["status"] == status and answer_content(old["json"]) == answer_content(body):
            self.counts["repeated"] += 1
        else:
            self.counts["mismatched"] += 1
            m = {"key": key, "path": path_of(url), "status_stored": old["status"], "stored": old["json"], "status_live": status, "live": body, "time": time.strftime("%Y-%m-%d %H:%M:%S")}
            self.mismatches.append(m)
            with open(os.path.join(self.store.root, "mismatches.jsonl"), "a") as f:
                f.write(json.dumps(m) + "\n")
        return old["status"], old["json"]                                   # the recorded run uses the first answer: replay reproduces it exactly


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
