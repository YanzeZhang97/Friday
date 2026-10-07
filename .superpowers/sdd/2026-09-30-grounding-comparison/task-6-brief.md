### Task 6: Closed-loop wiring

**Files:**
- Modify: `pilot/cap_pilot/harness.py` (`Harness.__init__` signature and the `perception == "sam3"` branch, lines 67-98; executor.json perception section, lines ~105-110)
- Modify: `pilot/scripts/run_online.py` (arguments, Harness call, run.json)
- Test: `pilot/tests/test_harness.py` (append), `pilot/tests/test_grounding.py` (append slow tests)

**Interfaces:**
- Consumes: `build_grounder(name, sam3, molmo)`, `MolmoClient`, `GROUNDINGS`, `PoseEstimator(..., grounder=...)`.
- Produces: `Harness(..., grounding: str = "text", molmo_url: str = MOLMO_URL)`; `executor.json["perception"]["grounding"]` and `["molmo"]`; `run_online.py --grounding {GROUNDINGS} --molmo-url URL`; `run.json["grounding"]`.

- [ ] **Step 1: Write the failing tests**

Append to `pilot/tests/test_harness.py`:

```python
def test_harness_builds_the_requested_grounder(tmp_path, monkeypatch):
    """With perception='sam3' the harness builds PoseEstimator(grounder=build_grounder(name, sam3, molmo)) and records it in executor.json."""
    import json
    from cap_pilot import bootstrap; bootstrap.setup()
    import cap_pilot.harness as hz
    built = {}
    monkeypatch.setattr(hz.Sam3Client, "alive", lambda self: True)
    monkeypatch.setattr(hz.MolmoClient, "alive", lambda self: True)

    def fake_build(name, sam3, molmo=None):
        built["args"] = (name, type(sam3).__name__, None if molmo is None else molmo.url)
        from cap_pilot.perception import TextGrounder
        g = TextGrounder(sam3); g.name = name
        return g
    monkeypatch.setattr(hz, "build_grounder", fake_build)
    h = hz.Harness(str(tmp_path), perception="sam3", grounding="point_whole", molmo_url="http://127.0.0.1:8122/v1")
    try:
        assert built["args"] == ("point_whole", "Sam3Client", "http://127.0.0.1:8122/v1") and h.perception.grounder.name == "point_whole"
        ex = json.load(open(tmp_path / "executor.json"))
        assert ex["perception"]["grounding"] == "point_whole" and ex["perception"]["molmo"] == "http://127.0.0.1:8122/v1"
    finally:
        h.close()


def test_harness_text_grounding_needs_no_molmo(tmp_path, monkeypatch):
    import json
    from cap_pilot import bootstrap; bootstrap.setup()
    import cap_pilot.harness as hz
    monkeypatch.setattr(hz.Sam3Client, "alive", lambda self: True)
    monkeypatch.setattr(hz.MolmoClient, "alive", lambda self: (_ for _ in ()).throw(AssertionError("Molmo must not be contacted for text grounding")))
    h = hz.Harness(str(tmp_path), perception="sam3")
    try:
        ex = json.load(open(tmp_path / "executor.json"))
        assert h.perception.grounder.name == "text" and ex["perception"]["grounding"] == "text" and ex["perception"]["molmo"] is None
    finally:
        h.close()


def test_harness_point_grounding_fails_fast_when_molmo_down(tmp_path, monkeypatch):
    from cap_pilot import bootstrap; bootstrap.setup()
    import cap_pilot.harness as hz
    from cap_pilot.perception import PerceptionUnavailable
    monkeypatch.setattr(hz.Sam3Client, "alive", lambda self: True)
    monkeypatch.setattr(hz.MolmoClient, "alive", lambda self: False)
    with pytest.raises(PerceptionUnavailable):
        hz.Harness(str(tmp_path), perception="sam3", grounding="point_whole")
```

(`test_harness.py` already imports `pytest`; these tests build a Scene, so they take about a minute each; they are not marked slow because they contact no server.)

Append to `pilot/tests/test_grounding.py`:

```python
import os


def _molmo_up():
    from cap_pilot.grounding import MolmoClient
    return MolmoClient().alive()


def _sam3_up():
    from cap_pilot.perception import Sam3Client
    return Sam3Client().alive()


@pytest.mark.slow
@pytest.mark.skipif(not (os.environ.get("PILOT_SLOW") == "1" and _molmo_up() and _sam3_up()), reason="Molmo on 8122 and SAM3 on 8114 required")
def test_point_grounding_estimates_scene1_native_state():
    from cap_pilot import bootstrap; bootstrap.setup()
    from cap_pilot.scene import Scene
    from cap_pilot.perception import PoseEstimator, Sam3Client
    from cap_pilot.grounding import MolmoClient, build_grounder
    s = Scene()
    try:
        sam3, molmo = Sam3Client(), MolmoClient()
        for name in ("point_whole", "point2x_whole"):
            est = PoseEstimator(s, sam3, grounder=build_grounder(name, sam3, molmo))
            out = est.estimate_with_fallback(["cream_cheese_1", "alphabet_soup_1", "tomato_sauce_1"])
            e = out["cream_cheese_1"]
            assert not e.failed and e.grounding["agentview"]["used"] in ("point", "text_fallback")
            true = s.world_state().poses["cream_cheese_1"][0]
            assert float(np.hypot(e.center[0] - true[0], e.center[1] - true[1])) < 0.03       # the cheese is never confused in the smoke test
            if name == "point2x_whole":
                assert e.grounding["agentview"]["point_hi"] is not None
    finally:
        s.close()
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `pilot/run.sh pytest tests/test_harness.py -q -k grounding`
Expected: FAIL with `TypeError: Harness.__init__() got an unexpected keyword argument 'grounding'` and `AttributeError: module 'cap_pilot.harness' has no attribute 'MolmoClient'`.

- [ ] **Step 3: Wire the harness**

In `pilot/cap_pilot/harness.py` add to the imports:

```python
from cap_pilot.grounding import MolmoClient, build_grounder, MOLMO_URL
```

Change the constructor signature's last line to:

```python
                 sam3_url: str = "http://127.0.0.1:8114", corrector=None, contact_close_steps: int = 0, scene: str = "scene1",
                 grounding: str = "text", molmo_url: str = MOLMO_URL):
```

Replace the `if perception == "sam3":` branch with:

```python
        self.grounding, self.molmo_url = grounding, (molmo_url if grounding != "text" else None)
        if perception == "sam3":
            client = Sam3Client(sam3_url)
            if not client.alive():
                self.scene.close()
                raise PerceptionUnavailable(f"SAM3 server not reachable at {sam3_url}; start it with pilot/serve_sam3.sh start")
            molmo = None
            if grounding != "text":
                molmo = MolmoClient(molmo_url)
                if not molmo.alive():
                    self.scene.close()
                    raise PerceptionUnavailable(f"Molmo server not reachable at {molmo_url}; start it with pilot/serve_molmo.sh start")
            self.perception = PoseEstimator(self.scene, client, grounder=build_grounder(grounding, client, molmo))
```

In the executor.json `"perception"` dict add two keys after `"server"`:

```python
                                      "grounding": self.grounding, "molmo": self.molmo_url},
```

- [ ] **Step 4: Wire `run_online.py`**

Add imports `from cap_pilot.grounding import GROUNDINGS, MOLMO_URL  # noqa: E402`; add arguments:

```python
    ap.add_argument("--grounding", default="text", choices=GROUNDINGS, help="text (SAM3 text prompt) or a Molmo point-prompt variant"); ap.add_argument("--molmo-url", default=MOLMO_URL)
```

Pass them to the Harness: `h = Harness(out, ..., scene=a.scene, grounding=a.grounding, molmo_url=a.molmo_url)`; add `"grounding": a.grounding, "molmo_url": (a.molmo_url if a.grounding != "text" else None)` to `run.json`; and include the grounding in the progress line prefix: `f"[{a.condition} s{a.order_seed} {a.grounding} ..."`.

- [ ] **Step 5: Run the harness tests**

Run: `pilot/run.sh pytest tests/test_harness.py -q -k grounding`
Expected: 3 passed (each builds a Scene; about 1 min each).

- [ ] **Step 6: Run the slow grounding test and a one-state online run**

Run: `PILOT_SLOW=1 pilot/run.sh pytest tests/test_grounding.py -q -k native_state` → 1 passed.
Run: `pilot/run.sh python scripts/run_online.py --layouts-from ../outputs/pilot/transfer_scene2 --out /tmp/claude-1001/-data-home-yanzezhang-Documents-RoboticAgent-Friday/28bbe534-ae51-4970-8316-c1cc978f0a65/scratchpad/x_point_smoke --scene scene2 --condition binned --init-state ../outputs/pilot/o_binned_s0/corrector_state.json --frozen --grounding point_whole --limit 1`
Expected: one state's three plans complete; `perception.jsonl` rows carry `estimates[*].grounding` with `used` values; `executor.json["perception"]["grounding"] == "point_whole"`.

- [ ] **Step 7: Full pure suite, tick the ledger**

Run: `pilot/run.sh pytest tests -q`
Expected: all pass. Tick task 6.

---

