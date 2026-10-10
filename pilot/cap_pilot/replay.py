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
