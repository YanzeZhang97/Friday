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
    assert (status2, body2) == (status, body) and len(calls) == 2 and rec.counts == {"stored": 1, "repeated": 1, "mismatched": 0}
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


def test_replay_refuses_another_tag_and_recording_keeps_the_first_answer_on_a_differing_repeat(tmp_path, monkeypatch):
    """The cache must hold exactly what the recorded run used: a repeated request still asks the server (the determinism check of B-0016), but when the
    answer differs the stored one is returned and the mismatch counted, so the recording stays reproducible by its own cache (Molmo was seen to drift
    within one server session during gate G-0, 2026-10-09)."""
    answers = iter([_Resp(200, {"a": 1}), _Resp(200, {"a": 2}), _Resp(200, {"a": 1})])
    monkeypatch.setattr(RP.requests, "post", lambda *a, **k: next(answers))
    rec = RP.RecordingTransport(str(tmp_path / "cache"), "t")
    assert rec.post("http://h/segment", _payload(), (5, 120)) == (200, {"a": 1})
    assert rec.post("http://h/segment", _payload(), (5, 120)) == (200, {"a": 1}) and rec.counts == {"stored": 1, "repeated": 0, "mismatched": 1}
    assert rec.post("http://h/segment", _payload(), (5, 120)) == (200, {"a": 1}) and rec.counts == {"stored": 1, "repeated": 1, "mismatched": 1}
    assert rec.mismatches[0]["key"] == RP.cache_key("/segment", _payload(), "t") and rec.mismatches[0]["live"] == {"a": 2}
    assert RP.ReplayTransport(str(tmp_path / "cache"), "t").post("http://h/segment", _payload(), (5, 120)) == (200, {"a": 1})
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


def test_language_priors_offline_raise_on_a_miss_and_never_post(tmp_path, monkeypatch):
    from cap_pilot.agent import priors as PR
    monkeypatch.setattr(PR.requests, "post", lambda *a, **k: pytest.fail("an offline run must not ask the language model"))
    json.dump({"a|b": {"vocab": ["a", "b"], "pairs": [["a", "b"]], "shapes": {"a": "can"}}}, open(tmp_path / "lp.json", "w"))
    lp = PR.LanguagePriors("http://127.0.0.1:8122/v1", str(tmp_path / "lp.json"), offline=True)
    assert lp.pairs(["b", "a"]) == {("a", "b")} and lp.shape_bin("a", ["a", "b"]) == "medium"              # cached: served
    with pytest.raises(RuntimeError, match="offline"):
        lp.pairs(["a", "c"])                                                                           # not cached: no server call
    assert not os.path.exists(tmp_path / "missing.json") and PR.LanguagePriors("http://h", str(tmp_path / "missing.json"), offline=True).cache == {}


def test_recording_compares_the_answer_content_not_the_response_envelope(tmp_path, monkeypatch):
    """vLLM's chat responses carry a fresh id, timestamp and usage block on every call: a repeat with the same choices is a repeat, not a mismatch."""
    answers = iter([_Resp(200, {"id": "chatcmpl-1", "created": 1, "choices": [{"message": {"content": "<points coords=\"1 1 3 3\">ketchup</points>"}}], "usage": {"total_tokens": 5}}),
                    _Resp(200, {"id": "chatcmpl-2", "created": 2, "choices": [{"message": {"content": "<points coords=\"1 1 3 3\">ketchup</points>"}}], "usage": {"total_tokens": 6}}),
                    _Resp(200, {"id": "chatcmpl-3", "created": 3, "choices": [{"message": {"content": "<points coords=\"1 1 4 4\">ketchup</points>"}}], "usage": {"total_tokens": 6}})])
    monkeypatch.setattr(RP.requests, "post", lambda *a, **k: next(answers))
    rec = RP.RecordingTransport(str(tmp_path / "cache"), "t")
    first = rec.post("http://h/v1/chat/completions", _payload(), (5, 120))
    assert rec.post("http://h/v1/chat/completions", _payload(), (5, 120)) == first and rec.counts == {"stored": 1, "repeated": 1, "mismatched": 0}
    assert rec.post("http://h/v1/chat/completions", _payload(), (5, 120)) == first and rec.counts == {"stored": 1, "repeated": 1, "mismatched": 1}
    assert RP.answer_content({"id": "x", "choices": [{"message": {"content": "a"}}]}) == ["a"] and RP.answer_content({"results": [1]}) == {"results": [1]} and RP.answer_content(None) is None
