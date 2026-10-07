# pilot/tests/test_agent_marked.py
import json, numpy as np, pytest
from cap_pilot.perception import CameraFrame, intrinsics
from cap_pilot.agent import marked, priors
from cap_pilot.agent.marked import (ask_vocab, ask_yesno, draw_markers, parse_letter, parse_yesno, shuffled_letters, stable_seed, to_pixel, visible, RADIUS, VOCAB, YESNO)
from cap_pilot.agent.priors import LanguagePriors, parse_pairs, parse_shapes, SHAPE_CLASS_TO_BIN


def _frame(W=64, H=48, depth=1.0):
    K = intrinsics(45.0, W, H)
    return CameraFrame("agentview", np.zeros((H, W, 3), np.uint8), np.full((H, W), depth, np.float32), None, K, np.eye(3), np.zeros(3))


def test_stable_seed_matches_primitive_formula():
    import zlib
    assert stable_seed("a", 1, "b") == (zlib.crc32("a|1|b".encode()) & 0x7FFFFFFF)
    assert shuffled_letters(3, "x", 0) == shuffled_letters(3, "x", 0) and sorted(shuffled_letters(4, "y")) == list("ABCD")


def test_to_pixel_outside_and_behind():
    fr = _frame()
    uv, z, zr = to_pixel(fr, [0.0, 0.0, 1.0])              # straight ahead: the image centre, depth 1.0 rendered
    assert uv == (32, 24) and z == pytest.approx(1.0) and zr == pytest.approx(1.0)
    assert to_pixel(fr, [0.0, 0.0, -1.0])[0] is None       # behind the camera
    assert to_pixel(fr, [5.0, 0.0, 1.0])[0] is None        # far outside the frame
    v = visible(fr, [0.0, 0.0, 1.5])                        # the rendered surface (1.0) is 0.5 m nearer: occluded
    assert v["visible"] is False and v["occluded"] is True and v["uv"] == (32, 24)
    assert visible(fr, [0.0, 0.0, 1.0])["visible"] is True and visible(fr, [5.0, 0.0, 1.0])["visible"] is False


def test_draw_markers_puts_a_white_disc():
    img = draw_markers(np.zeros((48, 64, 3), np.uint8), [((32, 24), "B")])
    assert img.shape == (48, 64, 3) and img[24, 32 + RADIUS - 5].tolist() == [255, 255, 255]     # inside the disc, clear of the letter and the outline
    assert img[24, 32 + RADIUS - 1].tolist() == [0, 0, 0] and img[24 - RADIUS - 3, 32].tolist() == [0, 0, 0]   # the 3 px black outline; outside the disc


def test_parsers():
    assert parse_letter("B", "ABC") == "B" and parse_letter("The tomato sauce is C.", "ABC") == "C" and parse_letter("none", "AB") == "none"
    assert parse_letter("D", "ABC") == "unparsed" and parse_letter("Neither of them.", "AB") == "none"
    assert parse_yesno("Yes.") == "yes" and parse_yesno(" no, it is ketchup") == "no" and parse_yesno("maybe") == "unparsed"


class _Resp:
    def __init__(self, status, body):
        self.status_code, self._body = status, body

    def json(self):
        return self._body

    def raise_for_status(self):
        if self.status_code != 200:
            raise RuntimeError("bad status")


class _Molmo:
    url, model, timeout = "http://x/v1", "m", (1, 1)


def test_ask_vocab_and_yesno_use_the_verbatim_forms(monkeypatch):
    seen = []

    def fake_post(url, json=None, timeout=None):
        seen.append(json["messages"][0]["content"][0]["text"])
        return _Resp(200, {"choices": [{"message": {"content": "B"}}]})
    monkeypatch.setattr(marked.requests, "post", fake_post)
    r = ask_vocab(_Molmo(), np.zeros((8, 8, 3), np.uint8), "AB", "tomato sauce", "ketchup, tomato sauce")
    assert r["letter"] == "B" and seen[-1] == VOCAB.format(letters="A, B", prompt="tomato sauce", vocab="ketchup, tomato sauce")
    r2 = ask_yesno(_Molmo(), np.zeros((8, 8, 3), np.uint8), "A", "butter")
    assert r2["answer"] == "unparsed" and seen[-1] == YESNO.format(letter="A", prompt="butter")


def test_parse_pairs_and_shapes():
    vocab = ["alphabet soup", "cream cheese box", "ketchup", "tomato sauce"]
    assert parse_pairs("ketchup | tomato sauce | both condiments\ncream cheese | tomato sauce | x", vocab) == [("cream cheese box", "tomato sauce"), ("ketchup", "tomato sauce")]
    sh = parse_shapes("alphabet soup | can\ncream cheese box | flat box\nketchup | bottle\ntomato sauce | can or jar", vocab)
    assert sh == {"alphabet soup": "can", "cream cheese box": "flat box", "ketchup": "bottle", "tomato sauce": "can"}
    assert SHAPE_CLASS_TO_BIN["can"] == "medium" and SHAPE_CLASS_TO_BIN["bottle"] == "tall" and SHAPE_CLASS_TO_BIN["flat box"] == "flat"


def test_language_priors_cache(tmp_path, monkeypatch):
    calls = []

    def fake_ask(url, text, max_tokens=300):
        calls.append(text)
        return "ketchup | tomato sauce | condiments" if "pair" in text else "ketchup | bottle\ntomato sauce | can"
    monkeypatch.setattr(priors, "ask_text", fake_ask)
    lp = LanguagePriors("http://x/v1", str(tmp_path / "prior.json"))
    vocab = ["ketchup", "tomato sauce"]
    assert lp.pairs(vocab) == {("ketchup", "tomato sauce")} and lp.shape_bin("ketchup", vocab) == "tall" and lp.shape_bin("tomato sauce", vocab) == "medium"
    n = len(calls)
    lp2 = LanguagePriors("http://x/v1", str(tmp_path / "prior.json"))
    assert lp2.pairs(vocab) == {("ketchup", "tomato sauce")} and len(calls) == n       # served from the cache
    assert json.load(open(tmp_path / "prior.json"))["ketchup|tomato sauce"]["pairs_raw"]
