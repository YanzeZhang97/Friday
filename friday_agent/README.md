# friday_agent

Execution layer of the Friday agent on top of ASPIRE v1 (`cap_harness`, read-only, in `../../ASPIRE-v1`).
Generated control, monitoring and recovery programs run in it without any LLM call between reset and
termination; an LLM prepares before episodes and analyses and revises afterwards.

**Operator-only.** This directory, like the plan and the runbook in `docs/research/`, is not to be given
to an offline experimental role (actor, coordinator, verifier, reporter). It says how the gate is built
and where it is still open.

State: **framework version 0.2.0, 2026-11-13.** Version 0.1.0 (2026-11-12, commit `5b0c910`, the first CPU
prototype milestone) ran the code of a bundle in the process of the host. Since 0.2.0 the program and the
monitors -- their loading included -- run in sandboxed worker processes, records are written to disk, the
host has an evaluator, and there are a shared usage ledger, a launcher for offline roles and a rehearsal
driver. **Nothing here
has run against a real simulator, a perception service or a model: no role session has been started, and
the launcher was exercised with a stand-in for the client only.** The fake environment checks
infrastructure only: no test says that a real drawer is opened or that a real monitor judges it correctly.

## What is in it

| Module | What it does |
| --- | --- |
| `lifecycle.py` | Episode gate: every native control step (settle, action, hold, recovery) is authorised and charged; `cancel_action` ends the action in flight, `terminate_episode` latches the episode. Uses step counts, a clock and monitor requests only. |
| `monitoring.py` | `MonitorSpec` (declaration with the source of every choice and threshold), `MonitorRunner` (missing, invalid, stale or repeated input, an error or an overrun → `unknown`; `unknown` is never upgraded), short-term state. |
| `monitor_source.py` | `declare_monitor`: a monitor as its source text and hash, nothing executed (what a run takes). `load_monitor`: loads in the calling process (the worker, and tests of trusted sources). |
| `isolation/` | All of Friday that a worker can read. `wire.py`: frames of JSON plus raw array buffers; only plain values, numeric arrays and the dataclasses and enumerations of upstream's public contracts cross, rebuilt through their constructors; nothing is pickled. `loading.py`: a monitor from its source through upstream's restricted executor with no tools; short-term state. `worker.py`: the worker process (program mode, monitors mode), which takes the pipes away from the standard streams and lowers its own limits before any code of a bundle runs. |
| `sandbox.py` | The bubblewrap sandbox of a worker: own user, process, network, IPC namespaces; the Python runtime, NumPy, `cap_harness`, `isolation/` and the interpreter's shared libraries bound read-only, the random device, nothing else and nothing writable; no variable of the host. `self_test` tries 14 things from the inside (host file, repository, home, `/proc`, writing, TCP, UDP and abstract-socket to the host, interfaces, signalling the host, environment, new process, new thread) and the run entry refuses to run before it passed. |
| `broker.py` | Host run broker. `WorkerProcess` (send and receive with deadlines, kill), `MonitorHost` / `RemoteMonitor`, `serve_program` (runs the tools a program calls and answers with upstream's public view of the result), `ProcessLimits`, `started_workers`. A deadline that passes kills the worker. |
| `public_feedback.py` | Whitelist projection of observations and step results; a key that is not listed is withheld. |
| `adapters/libero_runtime.py` | `GatedNativeEnv`: the only holder of the native environment. Returns the robot's own readings and the declared cameras; reward, `done`, info, object states, printed text and native exception text go to the host sink. |
| `adapters/libero_gated.py` | `GatedLiberoAdapter`: upstream's `LiberoAdapter` on the gate; monitors judge every sent step; requests cancel, recover, hold-and-confirm a declaration, or stop as unknown; a record that cannot be written ends the episode. |
| `api.py` | `FridayApi`: upstream's `CapApi` with each of the ten motion tools as one lifecycle action; `public_tool_specs`. |
| `versions.py` | Version manifest: program, monitor declarations and code, tool list, framework code, upstream code → one `bundle_hash`; `validation_state`. |
| `run.py` | Run entry `run_episode`: manifest and refusals before any reset; workers started and monitor sources loaded in the monitor worker before the reset; one program through upstream's `ProgramExecutor` in the program worker; public record; final evaluation for the host only. No code of the bundle runs in the host process. |
| `rows.py` | Rows of a record on disk: `<name>.jsonl` and `arrays/<row>.npz`; nothing rounded; small arrays in the row, others in the archive with type, shape and SHA-256; a directory is written once; equal rows give equal files. |
| `recording.py` | Public record: in memory, or `DiskPublicRecorder` (a public directory). |
| `host_record.py` | `DiskHostSink` (the host's record, owner-only) and `evaluate_run`, the host-only evaluator: task success, first step of success, reward, and the agent's declaration against it (`true_done`, `false_done`, `missed_done`, `true_not_done`), written beside the host's record. |
| `ledger.py` | The shared usage ledger: one allowance for the cycle, append-only, counted without cache reads; refuses a session when stopped or when its estimate does not fit; records overruns; stops the cycle on a usage limit, an expired login, another model or paid extra usage until the operator resumes; one rehearsal; the development clock. `record_implementation_usage` keeps the implementation model's usage apart. |
| `roles.py` | Role launcher: one session of `claude -p` for one role, in a sandbox of its own (repository, home and host record do not exist in it), with its own configuration directory and an environment built from nothing; model and effort from the campaign; file tools only; reads the stream, keeps it with the host, stops at the wall clock, at the allowance, on another model, on paid extra usage; reconciles with the returned usage. |
| `rehearsal.py` | The subscription rehearsal on the stand-in environment: preflight without a model call, collection episode, isolation probe session, actor session, monitored episode with what the actor wrote, final-report session, host summary. `python -m friday_agent.rehearsal --run-root ... --config-dir ...` runs the preflight; `--launch` starts it. |
| `campaign.py`, `configs/campaign-w0.yaml` | The configuration of record of the user's decisions. The decided sections are accepted only when every entry has exactly the approved W0 value and type (`APPROVED_W0`), with nothing missing or added. A batch field is open (`null`) or has the declared form; fields that have to agree are compared; a batch is refused while a field is open. It checks the file and holds no running session to it. |
| `adapters/fake.py` | Fake native environment (public arm and cameras, hidden drawer joint, reward and success predicate), fake task registry, in-memory host sink, `build_fake_adapter`. |

## Tests

```
cd friday_agent
env -u PYTHONPATH PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 ../../ASPIRE-v1/.venv-libero/bin/python -B -m pytest -q
```

2026-11-13 02:25 CST, framework 0.2.0: **1128 passed** (1020 in `tests/unit`, 108 in `tests/contract`), no
expected failure. CPU only, Python 3.12.13, `cap_harness` 0.1.0 (editable, ASPIRE-v1 `fa00f0e` with patch
0001), bubblewrap 0.6.1. About 320 of the tests start sandboxed worker processes; the suite took 25 s on a
quiet machine and 2 to 3 minutes while other users' jobs kept the load average above 100. The tests need
bubblewrap and unprivileged user namespaces: without them they fail, they are not skipped. One test asks
the real client for its version and login state (no model call) and is skipped where the client is missing.

Earlier: 2026-11-13 00:56, framework 0.1.0 (commit `5b0c910`): 710 passed, 1 xfailed (666 unit, 44 + the
expected failure in contract). 2026-11-12: 350 + 1.

`tests/contract` holds the five acceptance rows of plan section 9.2, driven from program text and monitor
source text through `run_episode`:

| Plan 9.2 row | File |
| --- | --- |
| versions and inputs | `test_versions_and_inputs.py` |
| hidden-score invariance | `test_hidden_score_invariance.py` |
| checks and cancellation inside a long action (trajectory, joint servo, gripper, go home) | `test_cancellation_inside_actions.py` |
| freshness of data and judgement | `test_freshness_and_judgement.py` |
| a true stop | `test_true_stop.py` |
| (what crosses the boundary; the hidden-state regression) | `test_public_boundary.py` |
| (process isolation: what is sent to workers, deadlines, workers that break the protocol; added 0.2.0) | `test_process_isolation.py` |
| (records on disk and the host-only evaluation; added 0.2.0) | `test_disk_records.py` |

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

The hidden-state regression is `test_a_program_cannot_read_what_the_native_environment_hides`. On 0.1.0 it
was a strict expected failure (a program read the hidden drawer joint by walking from a tool to the
environment). Since 0.2.0 it passes with its body unchanged; only the marker was removed.
`test_process_isolation.py` checks from the host's side why: the digest of every byte sent to the workers
is the same whatever the hidden side of the episode was, no code of the bundle runs in the host process
(upstream's executor and the monitor loader are made to raise there, and the run still works), and a walk
from every tool reaches the worker's stand-ins only.

**Mutation checks of 2026-11-13 (framework 0.2.0).** The new code was written together with its tests,
not after them, so the tests were checked by breaking the code on purpose: 133 breakages (55 of the wire
format, the worker, the broker, the run entry and the sandbox; 61 of the records, the evaluator, the
ledger and the launcher; 17 of the rehearsal driver). 119 were caught at once. 11 were not, and tests were
added until they were: four checks of the wire format whose refusal had been hidden by a later, accidental
refusal; the readiness message of a worker; the host-side judgement of network arrivals and the
completeness of the sandbox self-test; and four file-permission checks that had passed only because of
the tester's umask (those tests now run under a permissive umask). 3 breakages change nothing that can be
observed and were left: a JSON strictness flag behind an earlier conversion, and two second guards against
links behind a first one. Sources were restored each time. **One breakage had a side effect outside the
repository**: with the sandbox binds made writable on purpose, a test created an empty file `planted` in
the uv Python directory that is bound into the sandbox; it was removed, and the test now removes what
reaches the host. Nothing was written into ASPIRE-v1.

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

Entries of framework version 0.2.0, 2026-11-13, written by Agent A (Claude Fable 5.2) under the user's
instruction of 2026-11-13. None of them encodes anything about a task, and none is agent learning.

| Entry | What | Why |
| --- | --- | --- |
| process separation | The program and the monitors of a run execute in sandboxed worker processes; the host runs the tools. `run_episode` has no in-process path. | Upstream says that process isolation is required for untrusted code; on 0.1.0 a program read hidden state (the regression in `test_public_boundary.py`, which passes since). **Numbers obtained this way are not a reproduction of the upstream interface.** |
| what a program can pass and receive | Arguments and results cross the wire format: plain values, numeric arrays, upstream's contract records. A function, an object of another class or an array of objects is refused: as an argument the program gets a `TypeError` and the call never reaches the host; as a result the episode is invalid (`tool_result_not_sendable`). | Decoding must run no code of the sender. In one process a program could pass any object. |
| exceptions of tools | A built-in exception of a tool reaches the program as its own class and an `ApiError` as itself; any other class arrives as `RuntimeError("<Class>: <text>")`, text cut to 2,000 characters. | Classes are rebuilt by name from a fixed set. |
| monitors as source | A run takes monitors declared by their source (`declare_monitor`); one that was loaded in the host process is refused. Sources are loaded in the monitor worker before the reset (a refused or never-ending source refuses the run) and again at the reset. | Loading executes the module-level code of the source. |
| monitor state and output | A monitor's short-term state lives in the monitor worker. What a monitor prints goes to the host's worker log, not to the program's `stdout` (as it did on 0.1.0). The error of a monitor is reported by its type name, restricted to an identifier. | The channel carries messages only; a printed text is not a judgement. |
| process deadlines | Worker start, monitor loading, each monitor judgement, the program as a whole, and each message to a worker have deadlines in real time; a passed deadline kills the worker. A program that is stopped ends the episode by the wall clock (valid episode, program error `timeout`). A judgement that is stopped is `unknown` (`monitor_error:WorkerTimeout`), later ones `monitor_error:WorkerLost`. The program's wall clock is `ProcessLimits.program_s` or the episode's wall clock; a run without either is refused. | Plan 9.2 "a true stop"; the user's instruction of 2026-11-13. |
| program row | `program_end` carries `ending` (`result`, `timeout`, `lost`, `protocol`) and `tools_served`, the tools the host ran, in order. A trace of the worker that differs from it makes the episode invalid (`program_trace_mismatch`); a worker that breaks the protocol ends the episode (`worker_protocol_violation`). | What the worker reports of itself is not trusted. |
| records on disk | Public and host rows are written as JSON lines with arrays in archives, by `rows.py`; enumerations as their values, records as objects with `$type`. | The first trace needs a record that outlives the process. A format decision of the framework, to be revisited when real traces show their size. |
| evaluation | `evaluate_run` compares the declaration with the native success predicate after the episode. | Runbook section 3.2. It is host-only and is not an input of any role. |
| role sessions | A role runs as `claude -p --restricted` with file tools only, `--system-prompt` (the client's default prompt is replaced), no MCP, no skills, permission prompts denied, its own configuration directory, in a sandbox with fixed paths (`/work`, `/home/role`). | Runbook section 4, item 4. |

## Known limits

Limits 1, 2, 5, 11 and the launcher part of 12 of version 0.1.0 were closed in 0.2.0; what replaced them
is listed here. Numbers are kept so that earlier references stay readable.

1. **Process separation -- closed for programs and monitors on the fake; what it does not cover.** The
   code of a bundle runs in a bubblewrap sandbox with no file of the host, no network and no process of
   the host in sight, and the hidden-state regression passes unchanged. Not covered: (a) no system-call
   filter is installed, so the kernel's own attack surface is what bubblewrap's namespaces leave; (b)
   timing: a worker can measure how long the host takes to answer; (c) the worker can use CPU and memory
   up to its limits (8 GiB address space, CPU time = wall clock + margin); (d) the sandbox was built and
   tested on this host only (Linux 6.8, bubblewrap 0.6.1, unprivileged user namespaces allowed); where
   bubblewrap is missing or the self-test fails, a run is refused, never run without it; (e) the worker
   reads upstream's `cap_harness` sources and NumPy -- public code, but it is more than the tool
   documentation; (f) **nothing was run on a real simulator**: that perception and planning providers,
   called by the host on a program's behalf, return only values that may cross is untested.
2. Closed: a program or a monitor that never returns is killed at its deadline (see the register). The
   lifecycle's own wall clock is still checked between steps only; a host tool that never returns (a
   provider that hangs) is not interrupted.
3. Only Python-level writes to `sys.stdout` / `sys.stderr` during native calls are diverted to the host
   sink. Text written to the file descriptors by native code, and logging handlers bound to the original
   streams, are not. The native environment still lives in the host process. Geometry reads (`sim.model`,
   `sim.data` for the robot and the declared cameras) are not diverted either.
4. What a monitor prints goes to the host's worker log (`worker-monitors.log`, at most 16 MiB) and is not
   in any public record. Error text of a perception or planning provider can name host endpoints; no
   provider was run here.
5. Closed and tested: array methods that write files fail in a worker.
6. When a native call fails and the record of what it printed fails too, the record failure is the one
   that is told and the native message is lost (its type is kept).
7. After a failure at the gate the adapter's step counter is one behind the gate's.
8. A `monitor_request` row that fails after a confirmed `declare_done` leaves an episode that is sealed
   as declared and invalid as a record.
9. Tool-call durations in the program row are wall-clock and differ between two otherwise equal runs.
   The program's `result`, `stdout` and trace are the worker's report; `tools_served` is the host's.
10. An episode that is interrupted (`KeyboardInterrupt`) is latched and has no `episode_end` row.
11. Records on disk exist. Not done: image formats (arrays are stored as compressed `.npy`, which is
    lossless but large: about 3 MB per 800x512 RGB-D frame before compression); no index or checksum file
    for a whole run; `evaluate_run` uses the success predicate after the episode only, there is no
    initial-state audit and no fingerprint of states.
12. The campaign check is a check of a file. The ledger and the launcher hold a session to model, route
    and allowance as far as this goes: (a) **the effort is the one that was asked for** -- the client does
    not report the effort a session ran with; (b) the allowance is watched between messages of the
    stream, not within a request: the request that crosses it is paid for and recorded as an overrun; (c)
    the words by which a usage limit, an expired login and paid extra usage are recognised come from the
    client's documentation and were never seen in a real stream; (d) the client may call a second, small
    model for its own purposes: it is counted and named (`models_used`), not prevented; (e) the network
    of a role session is the host's -- the client has to reach the API -- so that a session is kept from
    local services by having no tool that opens connections, not by the sandbox; (f) the session's
    configuration directory, which holds the login, is visible to the client process; that the client's
    file tools cannot read it is what `--restricted` promises and what the rehearsal's probe session
    tests -- it is untested until then; (g) the first complete model request of a session is not
    captured: the stream's `init` event (model, tools, MCP servers, plugins) is the start-up evidence
    there is; (h) the implementation model's usage cannot be read from inside a session and is entered
    by the operator. The forms of the batch fields are Agent A's reading of plan section 9.3 and the
    runbook; the hashes in a batch are checked for their form only.
13. **No role session has been run.** Every start-up option of the launcher (`--restricted`, `--tools`,
    `--system-prompt`, `--permission-prompts none`, the stream format, the login of an isolated
    configuration directory) was exercised with a stand-in client; with the real client only `--version`
    and `auth status` were run inside the role sandbox. An isolated configuration directory is not
    logged in: the subscription login for it needs the user's browser.

## Not in this version

Real LIBERO step callbacks (the gated adapter on the real `OffScreenRenderEnv`, with perception and
planning providers called by the host), the initial-state audit, a batch runner that reads the `batch`
section of the campaign, the coordinator's stopping rules, features, search and the skill library. The
rehearsal exists and has not been run. The order is in the first-drawer runbook.
