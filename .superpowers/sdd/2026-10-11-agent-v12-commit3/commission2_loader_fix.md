# Commission2: the loader fix to apply after the benchmark chain ends (Amendment 2)

Not applied while `chain_bench.sh` runs (no edit under `pilot/` during a chain). Apply, test, run both scenes, then re-run the report.

## Change (`pilot/cap_pilot/agent/persist.py`, `Store.load_table`; A's file, by the user's decision of 2026-10-11)

```python
        t = CapabilityTable.from_dict(json.load(open(p)))
        if t.version != self.version:
            t.read_only = True; self.status["table"] = "read_only"
            # Amendment 2 (Commission2): a table of another module version keeps its own priors for the routines it knows and takes the
            # current declared priors for the routines it does not (v1.1's block has none for the v1.2 routines, e.g. Reliability.weight)
            known = {e["routine"] for e in t.priors.get("entries", [])}
            t.priors["entries"] = list(t.priors.get("entries", [])) + [e for e in priors.get("entries", []) if e["routine"] not in known]
            for k, v in (priors.get("costs_s") or {}).items():
                t.priors.setdefault("costs_s", {}).setdefault(k, v)
```

## Test (`pilot/tests/test_agent_persist.py` or the existing persist test file)

An old-version table whose priors block lacks `Reliability.weight`: after `load_table(current_priors)` it is read-only, `predict("Reliability.weight",
{...})["p"]` equals the current declared prior, and a routine the old block knows keeps the old prior (not overwritten).

## Runs

```
pilot/run.sh python scripts/run_agent.py --scene scene2 --layouts-from ../outputs/pilot/transfer_scene2 --out ../outputs/pilot/agent12_scene2_Commission2 --perturbations 1 --arm B2 --store-init ../outputs/pilot/agent11_scene2_B2/store --memory-freeze
pilot/run.sh python scripts/run_agent.py --scene scene1 --layouts-from ../outputs/pilot/transfer_v2    --out ../outputs/pilot/agent12_scene1_Commission2 --perturbations 1 --arm B2 --store-init ../outputs/pilot/agent11_scene1_B2/store --memory-freeze
```
Then `analyze_agent12.py` with `--arms` including `Commission2` (add it to `ARMS` / `ARM_QUESTION` in `agent12_stats.py` as "parameters measured once
(v1.1 store, frozen; loader of amendment 2)") and fill the results document's Commission row, noting the module version of these two runs differs
from the chain's in `persist.py` only.
