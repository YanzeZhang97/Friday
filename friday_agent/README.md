# friday_agent

Execution layer of the Friday agent on top of ASPIRE v1 (`cap_harness`, read-only, in `../../ASPIRE-v1`).
Generated control, monitoring and recovery programs run in it without any LLM call between reset and
termination; an LLM prepares before episodes and analyses and revises afterwards.

**Operator-only.** This directory, like the plan and the runbook in `docs/research/`, is not to be given
to an offline experimental role (actor, coordinator, verifier, reporter). It says how the gate is built
and where it is still open.

State: **framework version 0.1.0, first CPU-only implementation, 2026-11-12; committed on 2026-11-13 as the
first CPU prototype milestone: CPU infrastructure validated on the fake environment, with process isolation
and real-environment integration still incomplete.** Nothing here
has run against a real simulator, a perception service or a model. The fake environment checks
infrastructure only: no test says that a real drawer is opened or that a real monitor judges it correctly.

## What is in it

| Module | What it does |
| --- | --- |
| `lifecycle.py` | Episode gate: every native control step (settle, action, hold, recovery) is authorised and charged; `cancel_action` ends the action in flight, `terminate_episode` latches the episode. Uses step counts, a clock and monitor requests only. |
| `monitoring.py` | `MonitorSpec` (declaration with the source of every choice and threshold), `MonitorRunner` (missing, invalid, stale or repeated input, an error or an overrun → `unknown`; `unknown` is never upgraded), short-term state. |
| `monitor_source.py` | Loads a monitor from source text through upstream's restricted executor with no tools. |
| `public_feedback.py` | Whitelist projection of observations and step results; a key that is not listed is withheld. |
| `adapters/libero_runtime.py` | `GatedNativeEnv`: the only holder of the native environment. Returns the robot's own readings and the declared cameras; reward, `done`, info, object states, printed text and native exception text go to the host sink. |
| `adapters/libero_gated.py` | `GatedLiberoAdapter`: upstream's `LiberoAdapter` on the gate; monitors judge every sent step; requests cancel, recover, hold-and-confirm a declaration, or stop as unknown; a record that cannot be written ends the episode. |
| `api.py` | `FridayApi`: upstream's `CapApi` with each of the ten motion tools as one lifecycle action; `public_tool_specs`. |
| `versions.py` | Version manifest: program, monitor declarations and code, tool list, framework code, upstream code → one `bundle_hash`; `validation_state`. |
| `run.py` | Run entry `run_episode`: manifest and refusals before any reset, one program through upstream's `ProgramExecutor`, public record, final evaluation for the host only. |
| `recording.py` | Public record (in memory for now). |
| `campaign.py`, `configs/campaign-w0.yaml` | The configuration of record of the user's decisions. The decided sections are accepted only when every entry has exactly the approved W0 value and type (`APPROVED_W0`), with nothing missing or added. A batch field is open (`null`) or has the declared form; fields that have to agree are compared; a batch is refused while a field is open. It checks the file and holds no running session to it. |
| `adapters/fake.py` | Fake native environment (public arm and cameras, hidden drawer joint, reward and success predicate), fake task registry, in-memory host sink. |

## Tests

```
cd friday_agent
env -u PYTHONPATH PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 ../../ASPIRE-v1/.venv-libero/bin/python -B -m pytest -q
```

2026-11-13: **710 passed, 1 xfailed** (666 in `tests/unit`, 44 + the expected failure in `tests/contract`),
about 4 s, CPU only, Python 3.12.13, `cap_harness` 0.1.0 (editable, ASPIRE-v1 `fa00f0e` with patch 0001).
On 2026-11-12 the count was 350 + 1; the 360 added tests are those of the configuration check (below).

`tests/contract` holds the five acceptance rows of plan section 9.2, driven from program text and monitor
source text through `run_episode`:

| Plan 9.2 row | File |
| --- | --- |
| versions and inputs | `test_versions_and_inputs.py` |
| hidden-score invariance | `test_hidden_score_invariance.py` |
| checks and cancellation inside a long action (trajectory, joint servo, gripper, go home) | `test_cancellation_inside_actions.py` |
| freshness of data and judgement | `test_freshness_and_judgement.py` |
| a true stop | `test_true_stop.py` |
| (what crosses the boundary; the expected failure) | `test_public_boundary.py` |

The tests were written before the code they test, and each group was checked by breaking the code in a
specific way and watching a test fail (45 such mutations on 2026-11-12 for the run entry, the adapter
additions, the contract rows and the campaign loader, all caught; sources restored each time).

**Correction of 2026-11-13 (the configuration check).** The campaign loader of 2026-11-12 checked twelve
entries, while this README, the configuration file and plan v0.8.2 said that a value contradicting the
user's decisions is refused. That was not true: the user found that `effort: low`, `route: api` and a
budget of 3,000,000 tokens were accepted. Since 2026-11-13 the decided sections are compared entry by
entry, in value and type, with the approved W0 configuration, and missing or added entries are refused;
batch fields have declared forms and agreement checks. The tests of this check were written together
with the code, not before it, so they were checked afterwards by 54 mutations of `campaign.py`, all
caught (sources restored).

The expected failure is `test_a_program_cannot_read_what_the_native_environment_hides`: see "known
limits", first entry. It is strict: the suite fails on the day the test passes, so that the marker and
that entry are removed together.

## Framework register

Changes that the framework makes to what a program is given, or to how upstream behaves. Each is a
decision of the implementation, not something an agent learned, and none may be counted as autonomous
agent learning. All entries: framework version 0.1.0, 2026-11-12, written by Agent A (Claude Fable 5.2,
the implementation model) under the user's instruction of 2026-11-12.

**Has the maintainer read the operator's diagnosis of the drawer examples? Yes** (Agent A wrote it,
2026-11-10). Nothing in `src/` encodes it: there is no drawer identity, no task threshold, no success
detector and no recovery answer in the framework. The words "drawer" and "cabinet" occur in the fake
environment and in one docstring that names the runbook.

| Entry | What | Why |
| --- | --- | --- |
| execution semantics | Upstream's action loops never receive the simulator's end flag and so never stop on it. `terminated` is never set in a public result; the end of an episode is `truncated` with a public reason. | The program has to judge completion by itself. **Numbers obtained through the gated adapter are not a reproduction of the upstream interface.** |
| episode identity | `seed` and `init_state_index` are withheld from the task context and the task metadata. | A program that can read which episode it runs in can answer per episode instead of from what it perceives. |
| settle steps and horizon | The settle steps of the reset are charged to the step budget. The native horizon must equal the declared one, or no episode is opened. | Plan 9.2, "a true stop"; runbook section 4. |
| tool notes | Notes appended to the documentation of the ten motion tools, of `step` and of `get_task_context` (budget fields `episode_max_steps`, `episode_steps_used`, `episode_steps_remaining`). | The results differ from upstream's; a program has to be told how. A correction of API documentation by the framework. |
| set_grippers | Upstream's adapter-level `set_grippers` is not used: it builds its command with the default embodiment and is refused by the adapter's own check. `CapApi.set_grippers` falls back to one `step`. | Generic engineering problem in upstream, worked around without changing ASPIRE-v1. |
| one bundle | A run is one bundle hash. A monitor's validation holds for the bundle hash it names and needs a reference to its record; anything else is `stale` or `unvalidated`. Validation status is not part of a monitor's identity. | Plan 9.2, "versions and inputs". |
| monitors | A monitor is loaded from source text with no tools, and loaded again at every reset. A monitor without source cannot be part of a run. | Its judgement comes from the declared public inputs; nothing it keeps outlives an episode; its code can be versioned. |
| executor | The run entry calls upstream's `ProgramExecutor.execute_program` on its own `ToolRegistry` instead of `run_program_with_api`. | The entry takes the program as text (hashed into the bundle) and compares the registered tools with the manifest before the program runs. The executor itself is upstream's, unchanged. |
| declared versions | `MonitorSpec.api_and_code_versions` is recorded and hashed, not enforced. | Enforcement is the bundle hash. |
| code hashes | `tree_hash` covers `*.py` below a package. Data files (robot descriptions, default configurations) are outside it. | Stated so that the hash is not read as more than it is. |
| end by record failure | A row that cannot be written, host or public, ends the episode and makes it invalid (`record_failed`). | An episode that cannot be accounted for is not counted. |

## Known limits

1. **In-process execution — blocker before actor-written code runs against a real environment.** A
   program runs in the process that holds the native environment. Upstream validates the program text
   (no private names, no imports but `math`) and says itself that process isolation is still required
   for untrusted code. Confirmed on the fake on 2026-11-12: a program read the hidden drawer joint by a
   format-string walk from a tool to the environment (`tests/contract/test_public_boundary.py`, the
   strict expected failure). A walk through generator frames, tried once, did not get there; no other
   route was tried. What keeps hidden truth from a program in this version is the public interface, for
   a program that uses it as intended. The plan's next commit (host run broker, separate processes,
   tested file and network permissions) is where this is closed. Agent A's recommendation: until then
   only operator-written programs run against a real simulator.
2. A program or a monitor that never returns is not interrupted; the wall clock is checked between
   steps. That needs the process-level limit of the worker.
3. Only Python-level writes to `sys.stdout` / `sys.stderr` during native calls are diverted to the host.
   Text written to the file descriptors by native code, and logging handlers bound to the original
   streams, are not: the worker of a real run has to keep its raw output with the host. Geometry reads
   (`sim.model`, `sim.data` for the robot and the declared cameras) are not diverted either.
4. What a monitor prints lands in the program's `stdout`. Error text of a perception or planning
   provider can name host endpoints; no provider was run here.
5. Results that carry NumPy arrays give a program the methods of those arrays, some of which write
   files. Not tested here; closed by the same process separation.
6. When a native call fails and the record of what it printed fails too, the record failure is the one
   that is told and the native message is lost (its type is kept).
7. After a failure at the gate the adapter's step counter is one behind the gate's.
8. A `monitor_request` row that fails after a confirmed `declare_done` leaves an episode that is sealed
   as declared and invalid as a record.
9. The program's `result` is recorded as upstream's executor returns it. Tool-call durations in the
   program row are wall-clock and differ between two otherwise equal runs.
10. An episode that is interrupted (`KeyboardInterrupt`) is latched and has no `episode_end` row.
11. The public record is in memory. The recorder that writes lossless images, depth, calibration and
    timestamps to a run directory, and the host-only evaluator, belong to the first real trace.
12. The campaign module reads and checks a file. It does not hold a running session to the approved
    values: there is no role launcher, no usage ledger and no budget stop yet, and none of the
    subscription options has been tested. The forms of the batch fields are Agent A's reading of plan
    section 9.3 and the runbook (2026-11-13); the hashes in a batch are checked for their form only,
    not against an audit or a frozen bundle.

## Not in this version

Real LIBERO step callbacks (the gated adapter on the real `OffScreenRenderEnv`), the host run broker and
process separation, the on-disk recorder and evaluator, the initial-state audit, the Claude Code role
launcher with its isolation tests and usage ledger, the rehearsal, features, search and the skill
library. The order is in the first-drawer runbook.
