# Task 1 report: pure grounding helpers, Molmo client, SAM3 point prompt

Status: DONE_WITH_CONCERNS (concerns are minor and all inherited from the brief's verbatim code; see the last section).

## What was implemented

All code is the brief's code, byte-identical (checked mechanically: the python fences of the brief were extracted and diffed
against the files; tests and `grounding.py` are IDENTICAL, `segment_point` occurs verbatim in `perception.py`).

- `pilot/cap_pilot/grounding.py` (new, 106 lines): constants `MOLMO_URL`, `MOLMO_MODEL`, `RULES`, `FALLBACKS`; pure helpers
  `parse_point`, `scale_point`, `choose_mask`, `point_in_mask`, `pixel_world`, `landing`; `PointAnswer` dataclass;
  `MolmoClient(url, model, timeout)` with `alive()` and `point(rgb, prompt)`. Names and signatures are exactly the brief's
  "Produces" block. `parse_point` keeps its docstring saying the point is clipped to the frame (W-1, H-1); `MolmoClient.point`
  sends the content as text then image.
- `pilot/cap_pilot/perception.py` (modified, additive only, 0 deleted lines): `Sam3Client.segment_point(rgb, xy)` directly after
  `segment`, before `PoseEstimator`.
- `pilot/tests/test_grounding.py` (new, 9 tests, the brief's Step 2 file).
- Ledger `progress.md`: line `1 pure helpers, Molmo client, segment_point` ticked, one line appended under `## Log` (replaces the
  commit; Step 1 skipped as instructed because the ledger exists).

## TDD evidence

RED (tests written first, no implementation yet):
`cd /data/home/yanzezhang/Documents/RoboticAgent/Friday && pilot/run.sh pytest tests/test_grounding.py -q`
-> `9 failed in 0.25s`. 8 x `ModuleNotFoundError: No module named 'cap_pilot.grounding'` (all tests that import the new module)
and 1 x `AttributeError: 'Sam3Client' object has no attribute 'segment_point'`
(`test_sam3_segment_point_decodes_three_masks_and_empty`). Expected: this is exactly the failure the brief's Step 3 predicts
(neither the module nor the method existed).

GREEN (after `segment_point` and `grounding.py`):
`pilot/run.sh pytest tests/test_grounding.py -q` -> `9 passed, 5 warnings in 3.31s`.

Whole pure suite (baseline measured before any change: `102 passed, 43 skipped, 5 warnings in 19.36s`):
`pilot/run.sh pytest tests -q` -> `111 passed, 43 skipped, 5 warnings in 19.70s` (102 + 9, zero failures, zero errors).

The 5 warnings are third-party DeprecationWarnings (robosuite `ROBOSUITE_DEFAULT_LOGGER.warn` x3, pyroki `Cost.create_factory`
x2) raised when ASPIRE's package is first imported; they are the same 5 as the baseline and none originates in `cap_pilot`.
In the focused run they are attributed to `test_parse_point_molmo2_molmo1_and_none` only because that is the first test to
trigger the lazy ASPIRE import inside `parse_point`.

## Extra verification (scratchpad only, nothing added to the repo)

Probe script `scratchpad/probe_task1.py`, run through `pilot/run.sh python`, all assertions held:
- `MolmoClient.alive()` (no test in the brief): 200 -> True, 404 -> False, ConnectionError -> False; constructor strips the
  trailing slash and defaults to `allenai/Molmo2-8B` with timeout (5.0, 120.0).
- `parse_point`: `None` input -> None; `coords="1 1 0 0"` -> (0, 0); several Molmo2 points -> first only; a Molmo1 point with
  x=150 (outside 0..100) -> None, i.e. ASPIRE's own range filter is inherited through `_parse_points`.
- `choose_mask`: a single result has gap equal to its score (same as `best_result`); uint8 masks come back as bool; an invalid
  rule raises even on empty input; under `largest` a pixel-count tie keeps the input (best-score-first) order.
- `landing`: `own` absent from the truth dict falls through to the nearest body.
- `segment_point`: float32 masks round-trip; the decoder is the exact inverse of the SAM3 server's `encode_array`
  (`np.ascontiguousarray(arr).tobytes()` -> base64, shape/dtype sent beside it; read in `launch_sam3_server.py`); a malformed
  2-D `masks_shape` returns `[]`; a `requests.Timeout` raises `PerceptionUnavailable("SAM3 at ...")`; numpy-int coordinates are
  accepted.
- The SAM3 server's `PointPromptRequest` (`image_base64`, `point_coords: list[float]`) and `PointPromptResponse` (`scores`,
  `masks_base64`, `masks_shape`, `masks_dtype`; masks sorted by score, best first) match the client's payload and decoding.
  ASPIRE's Molmo call uses the same `max_tokens` 1024, `temperature` 0.0, `stop ["<|endoftext|>"]`, `chat/completions` route.
No live server was contacted (none needed; every network call is monkeypatched in the tests).

## Files changed (no commits exist; the repo is not under git)

- `/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/cap_pilot/grounding.py` (new)
- `/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/cap_pilot/perception.py` (added `Sam3Client.segment_point`)
- `/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/tests/test_grounding.py` (new)
- `/data/home/yanzezhang/Documents/RoboticAgent/Friday/.superpowers/sdd/2026-09-30-grounding-comparison/progress.md` (task 1 ticked, log line)
- this report

No other file in the repo was touched (checked with a recent-modification listing; `pilot/.pytest_cache` pre-dates this session).

## Self-review

- Completeness: every item of the brief's "Produces" list exists with the brief's signature; the segment_point placement and the
  ledger edits are done; the caller's ruling on `parse_point` (clips to the frame, docstring says so) and on content order
  (text, then image) is honoured.
- Quality / discipline: code is verbatim, so no restructuring, no extra tests (the brief fixes the count at 9, which the suite
  total 111 confirms), no new files beyond the specified ones, `perception.py` diff is purely additive.
- Testing: the tests exercise behaviour (real ASPIRE parser, real mask/geometry arithmetic, payload content at the HTTP boundary,
  error paths), mocking only `requests.post`; output carries no warning from `cap_pilot`.

## Issues or concerns (all minor, none blocking)

1. `from dataclasses import dataclass, field`: `field` is unused in `grounding.py` and, going by the plan, stays unused
   (`CamGrounding`, the dataclass that uses `field`, lives in `perception.py` per plan Task 2 Step 3). `best_result` is also
   unused until Task 2's `PointGrounder`, which is why the plan pre-stages it in the import line that Task 2 rewrites. Left
   verbatim because the caller asked for the brief's code as written; dropping `field` is a one-token change if wanted.
2. `parse_point` imports `aspire.sim.cap.integrations.vision.molmo` lazily; the first call per process pays about 3 s (robosuite /
   LIBERO package import, a few `[info]` lines, the 5 third-party warnings above). Harmless in this pilot (the scene already
   imports ASPIRE), but a pure-looking helper has that one side effect.
3. `MolmoClient.alive()` has no unit test in the brief (probed in scratch only). A 200 response with a non-JSON body would raise
   a raw `ValueError` outside the `try`, exactly as the existing `Sam3Client.segment` does; unchanged on purpose.
4. The `parse_point` docstring says "clipped to the frame" but does not spell out that ASPIRE does not clip (the brief's wording,
   kept verbatim); the behaviour is pinned by `test_parse_point_clips_to_the_frame`.

---

# Fix round 1 (after the Task 1 review)

Ordered by the coordinator: one Important finding and four one-line minors, nothing else touched (`scale_point` clamping and
the status-code handling stay as they are, ruled for later tasks). Because of this round `grounding.py` is no longer
byte-identical to the brief's text, by exactly the changes below.

## Findings and what changed

| # | Finding | Change |
| --- | --- | --- |
| 1 | Important: `parse_point` (and so `MolmoClient.point`, which calls it outside its `try`) raised on malformed Molmo2 coords: `IndexError` on `coords="1 1 546"` and `"1 1 546 532 2 600"` (ASPIRE's `while i + 2 <= len(nums)` is off by one when the count is a multiple of 3), `ValueError` on `"1 1 abc def"`. | `parse_point` wraps the parser call: `try: pts, norm = _parse_points(text or "")` / `except (ValueError, IndexError): return None`. Docstring tail now says "or malformed coords (ASPIRE's parser raises)". Two assertions added to `test_parse_point_molmo2_molmo1_and_none` (exactly the two the coordinator gave). |
| 2 | `latency_s` included `parse_point`'s first-use ASPIRE import (about 3 s on the first call). | `dt = time.time() - t0` taken right after the `requests.post` try/except, `PointAnswer(parse_point(text, W, H), text, dt)`. |
| 3 | Unused `field` import. | `from dataclasses import dataclass` (`best_result` kept for Task 2). |
| 4 | `pixel_world` returned a writable view into the frame's cached cloud. | `.copy()` on the returned point. |
| 5 | The `stop` constraint was not asserted. | `and seen["json"]["stop"] == ["<|endoftext|>"]` appended to the payload assertion of `test_molmo_client_posts_aspire_payload_and_parses`. |

### Diff of `pilot/cap_pilot/grounding.py` (before this round -> now)

```diff
@@ -2,7 +2,7 @@
 at that pixel (get_object_3d_points_and_masks_from_language). Pure helpers first; the Molmo client and the grounders follow."""
 from __future__ import annotations
 import base64, io, time
-from dataclasses import dataclass, field
+from dataclasses import dataclass
 import numpy as np
 import requests
 from PIL import Image
@@ -16,9 +16,12 @@
 
 def parse_point(text: str, W: int, H: int):
     """ASPIRE's parsing (Molmo2 <points coords>, Molmo1 <point x y>, legacy, plain pairs), first point, as a pixel of a W x H image,
-    clipped to the frame; None when the answer holds no point (e.g. "There are none.")."""
+    clipped to the frame; None when the answer holds no point (e.g. "There are none.") or malformed coords (ASPIRE's parser raises)."""
     from aspire.sim.cap.integrations.vision.molmo import _parse_points
-    pts, norm = _parse_points(text or "")
+    try:
+        pts, norm = _parse_points(text or "")
+    except (ValueError, IndexError):
+        return None
     if not pts:
         return None
     x, y = pts[0]
@@ -54,7 +57,7 @@
     """The world point under a pixel of a captured frame, through its depth image (clipped to the frame)."""
     H, W = frame.depth.shape
     x = min(max(int(xy[0]), 0), W - 1); y = min(max(int(xy[1]), 0), H - 1)
-    return frame.points_world().reshape(H, W, 3)[y, x]
+    return frame.points_world().reshape(H, W, 3)[y, x].copy()
 
 
 def landing(xy, truth_xy: dict, own: str, tol: float = 0.03) -> str:
@@ -100,7 +103,8 @@
             r = requests.post(self.url + "/chat/completions", json=payload, timeout=self.timeout)
         except requests.RequestException as e:
             raise PerceptionUnavailable(f"Molmo at {self.url}: {e}") from e
+        dt = time.time() - t0                                       # the call alone: parse_point's first-use ASPIRE import is not latency
         text = ""
         if r.status_code == 200:
             text = ((r.json().get("choices") or [{}])[0].get("message") or {}).get("content") or ""
-        return PointAnswer(parse_point(text, W, H), text, time.time() - t0)
+        return PointAnswer(parse_point(text, W, H), text, dt)
```

### Diff of `pilot/tests/test_grounding.py` (before this round -> now)

```diff
@@ -9,6 +9,8 @@
     assert parse_point('<point x="50.0" y="25.0">x</point>', 800, 512) == (400, 128)
     assert parse_point("There are none.", 800, 512) is None
     assert parse_point("", 800, 512) is None
+    assert parse_point('<points coords="1 1 546">x</points>', 800, 512) is None             # partial triple: ASPIRE's parser raises IndexError
+    assert parse_point('<points coords="1 1 abc def">x</points>', 800, 512) is None         # non-numbers: ASPIRE's parser raises ValueError
 
 
 def test_parse_point_clips_to_the_frame():
@@ -85,7 +87,7 @@
     assert seen["url"] == "http://127.0.0.1:8122/v1/chat/completions"
     msg = seen["json"]["messages"][0]["content"]
     assert msg[0] == {"type": "text", "text": "Point at alphabet soup"} and msg[1]["image_url"]["url"].startswith("data:image/png;base64,")
-    assert seen["json"]["model"] == "allenai/Molmo2-8B" and seen["json"]["temperature"] == 0.0 and seen["json"]["max_tokens"] == 1024
+    assert seen["json"]["model"] == "allenai/Molmo2-8B" and seen["json"]["temperature"] == 0.0 and seen["json"]["max_tokens"] == 1024 and seen["json"]["stop"] == ["<|endoftext|>"]
     assert ans.xy == (400, 256) and "alphabet soup" in ans.raw and ans.latency_s >= 0.0
 
 
```

## Covering tests (TDD)

Test count unchanged: the new assertions went into existing tests, so the file still has 9 tests (suite 111).

RED (tests edited first, source untouched):
`cd /data/home/yanzezhang/Documents/RoboticAgent/Friday && pilot/run.sh pytest tests/test_grounding.py -q`
-> `1 failed, 8 passed, 5 warnings in 3.23s`. The one failure is `test_parse_point_molmo2_molmo1_and_none` at the first new
assertion, `E IndexError: list index out of range`, raised inside ASPIRE's `_parse_points` and reached through
`cap_pilot/grounding.py:21` (`pts, norm = _parse_points(text or "")`): the reported bug, as expected. The `stop` assertion
passed before the fix as well (the payload already carried it), so it only pins an existing constraint. The `ValueError`
input is hidden behind the first failing assertion in pytest, so a scratch probe on the pre-fix code showed all three inputs:
`IndexError`, `IndexError`, `ValueError`, and `MolmoClient.point()` on `'<points coords="1 1 546">x</points>'` raising
`IndexError`.

GREEN (after the four source edits):
`cd /data/home/yanzezhang/Documents/RoboticAgent/Friday && pilot/run.sh pytest tests/test_grounding.py -q`
-> `9 passed, 5 warnings in 3.31s` (same 5 third-party robosuite/pyroki DeprecationWarnings as before, none from `cap_pilot`).
Extra, not required this round: `pilot/run.sh pytest tests -q` -> `111 passed, 43 skipped, 5 warnings in 19.79s`.

## Checked outside the repo tests (scratch probe `scratchpad/probe_fix1_after.py`, nothing added to the repo)

The coordinator limited the test changes to the two `parse_point` assertions and the `stop` assertion, so findings 2 to 4
have no regression test in the repo; they were verified by a probe that loads the pre-fix copy next to the new module:
- `point()` on a malformed Molmo2 answer: `xy is None`, `raw` keeps the garbled text, no exception. Valid answers unchanged
  (`coords="1 1 546 532"` -> (436, 272); a complete second triple still returns the first point; "There are none." and `None` -> None).
- Latency: with `parse_point` stubbed to take 0.3 s, `latency_s` was 0.300 before and 0.000 after.
- `pixel_world`: before, writing into the returned point changed the frame's cached cloud; after, it does not.
- AST check of the imports: the only unused import left is `best_result` (Task 2's `PointGrounder` uses it).
If you want those three pinned in the repo, each is a 4 to 6 line test (a stubbed slow `parse_point`; a mutated return value).

## Concerns

1. Residual of the same class, outside the prescribed `try`: a Molmo2 coords attribute holding `nan` or `inf` tokens passes
   `float()` and then fails in the clip arithmetic, `ValueError: cannot convert float NaN to integer` and
   `OverflowError: cannot convert float infinity to integer`. Practically unreachable (the model emits integers), left alone
   because the instruction was to change nothing else. The remedy, if wanted, is two lines in `parse_point` after the unpack:
   `if not (math.isfinite(x) and math.isfinite(y)): return None` (plus `import math`).
2. Consequence of the prescribed fix worth knowing in Tasks 3 and 4: a garbled answer is now `PointAnswer.xy is None`, the same
   as a genuine "There are none." answer. They can be told apart only through `PointAnswer.raw`. Also, an answer such as
   `coords="1 1 546 532 2 600"` (valid first point, then a partial triple) yields None for the whole answer, because ASPIRE's
   parser raises before returning any point; ASPIRE itself would have raised there.
3. Unchanged from the first report: the ASPIRE import inside `parse_point` still costs about 3 s on the first call per process,
   now correctly outside `latency_s`.
