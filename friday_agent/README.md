# friday_agent

Execution layer of the Friday agent on top of ASPIRE v1 (`cap_harness`, read-only, in `../../ASPIRE-v1`).
Generated control, monitoring and recovery programs run in it without any LLM call between reset and
termination; an LLM prepares before episodes and analyses and revises afterwards.

**Operator-only.** This directory, like the plan and the runbook in `docs/research/`, is not to be given
to an offline experimental role (actor, coordinator, verifier, reporter). It says how the gate is built
and where it is still open.

State: **framework version 0.3.0, 2026-11-13 (committed together with this text on the user's instruction
of about 14:45 CST; 0.2.0 is commit `ce7f5ad`, 0.2.1 is commit `b10db0e`, 0.2.2 is commit `8bdd367`).** Version 0.1.0 (2026-11-12, commit `5b0c910`, the first CPU prototype milestone) ran the code
of a bundle in the process of the host. Since 0.2.0 the program and the monitors -- their loading
included -- run in sandboxed worker processes, records are written to disk, the host has an evaluator,
and there are a shared usage ledger, a launcher for offline roles and a rehearsal driver. Two
subscription rehearsals have been run, both approved by the user, each with three model sessions on the
fake environment: the first on 0.2.0 found that an actor was not told which names a monitor has; 0.2.1
corrected that; in the second, on 0.2.2, an actor that was handed the corrected texts wrote a monitor
that loaded, judged every step and declared done (one session; see the two rehearsal sections). **Since
0.3.0 three episodes have run on the real LIBERO simulator, all with programs the operator provided**:
a deployment smoke, the microwave preflight (passes) and the collection episode of the drawer task with
upstream's original seed program, whose reset started the development clock (see "First episodes on
the real simulator"). **No monitor and no code written by an offline role has run on the real
simulator.** The fake environment checks infrastructure only: no test and no rehearsal says that a real
drawer is opened or that a real monitor judges it correctly.

## What is in it

| Module | What it does |
| --- | --- |
| `lifecycle.py` | Episode gate: every native control step (settle, action, hold, recovery) is authorised and charged; `cancel_action` ends the action in flight, `terminate_episode` latches the episode. Uses step counts, a clock and monitor requests only. |
| `monitoring.py` | `MonitorSpec` (declaration with the source of every choice and threshold), `MonitorRunner` (missing, invalid, stale or repeated input, an error or an overrun → `unknown`; `unknown` is never upgraded), short-term state. An error of the monitor's own code is recorded with its class, one line of its text and its line in the source (`validity.error`, since 0.2.1). |
| `monitor_source.py` | `declare_monitor`: a monitor as its source text and hash, nothing executed (what a run takes). `load_monitor`: loads in the calling process (the worker, and tests of trusted sources). |
| `isolation/` | All of Friday that a worker can read. `wire.py`: frames of JSON plus raw array buffers; only plain values, numeric arrays and the dataclasses and enumerations of upstream's public contracts cross, rebuilt through their constructors; nothing is pickled. `loading.py`: a monitor from its source through upstream's restricted executor with no tools; short-term state; since 0.2.1 the names the executor gives (`executor_names`, read from upstream), the names a source reads and does not have (`undefined_names`, nothing executed), the refusal of a monitor source that reads one, and what is told of a monitor's error (`describe_error`). `worker.py`: the worker process (program mode, monitors mode), which takes the pipes away from the standard streams and lowers its own limits before any code of a bundle runs. |
| `sandbox.py` | The bubblewrap sandbox of a worker: own user, process, network, IPC namespaces; the Python runtime, NumPy, `cap_harness`, `isolation/` and the interpreter's shared libraries bound read-only, the random device, nothing else and nothing writable; no variable of the host. `self_test` tries 14 things from the inside (host file, repository, home, `/proc`, writing, TCP, UDP and abstract-socket to the host, interfaces, signalling the host, environment, new process, new thread) and the run entry refuses to run before it passed. |
| `broker.py` | Host run broker. `WorkerProcess` (send and receive with deadlines, kill), `MonitorHost` / `RemoteMonitor`, `serve_program` (runs the tools a program calls and answers with upstream's public view of the result), `ProcessLimits`, `started_workers`. A deadline that passes kills the worker. |
| `public_feedback.py` | Whitelist projection of observations and step results; a key that is not listed is withheld. |
| `adapters/libero_runtime.py` | `GatedNativeEnv`: the only holder of the native environment. Returns the robot's own readings and the declared cameras; reward, `done`, info, object states, printed text and native exception text go to the host sink. Since 0.3.0 the simulator's whole state (time, positions, velocities) goes to the host sink too: after the settle steps with its SHA-256 and the joint table of the scene, and after every step. |
| `adapters/libero_gated.py` | `GatedLiberoAdapter`: upstream's `LiberoAdapter` on the gate; monitors judge every sent step; requests cancel, recover, hold-and-confirm a declaration, or stop as unknown; a record that cannot be written ends the episode. |
| `api.py` | `FridayApi`: upstream's `CapApi` with each of the ten motion tools as one lifecycle action; `public_tool_specs`; `public_api_documentation` and `language_documentation`, the texts an offline role is handed about the tools and about the Python a program or a monitor may use. |
| `versions.py` | Version manifest: program, monitor declarations and code, tool list, framework code, upstream code → one `bundle_hash`; `validation_state`. |
| `run.py` | Run entry `run_episode`: manifest and refusals before any reset; workers started and monitor sources loaded in the monitor worker before the reset; one program through upstream's `ProgramExecutor` in the program worker; public record; final evaluation for the host only. No code of the bundle runs in the host process. Since 0.3.0 `before_reset`, a call of the host immediately before the reset (where the development clock is started). |
| `providers.py` | `RecordedProvider` (0.3.0): the proxy the host puts around a perception or planning provider it calls for a program. One public row per call: provider, method, real time, the request (large arrays by type, shape and digest), the whole result, or the type of the exception. |
| `libero_episode.py` | Host entry for one planned episode on the real LIBERO simulator (0.3.0): `EpisodePlan` and the three plans without an offline role (`deployment-smoke`, `microwave-preflight`, `drawer-collection`); refusals before anything is built (used directory, another program than the plan names, another checkout of upstream than the pinned one, no rendering device named, a provider that does not answer; for a development plan also no ledger, a blocked ledger, no registered motion reference); `run_plan`; `protocol_check` (the two records against each other); `register_motion_reference` (host-only, written once); `GpuWatch`. `python -m friday_agent.libero_episode --plan NAME --run-root DIR` tells what would run, `--launch` runs it. |
| `programs/deployment_smoke.py` | The operator's smoke program: reads the robot, looks once, asks each provider once, turns one joint by 0.1 rad. Not the work of an experimental role and nothing about a task. |
| `rows.py` | Rows of a record on disk: `<name>.jsonl` and `arrays/<row>.npz`; nothing rounded; small arrays in the row, others in the archive with type, shape and SHA-256; a directory is written once; equal rows give equal files. |
| `recording.py` | Public record: in memory, or `DiskPublicRecorder` (a public directory). |
| `host_record.py` | `DiskHostSink` (the host's record, owner-only) and `evaluate_run`, the host-only evaluator: task success, first step of success, reward, and the agent's declaration against it (`true_done`, `false_done`, `missed_done`, `true_not_done`), written beside the host's record. |
| `ledger.py` | The shared usage ledger: one allowance for the cycle, append-only, counted without cache reads; refuses a session when stopped or when its estimate does not fit; records overruns; stops the cycle on a usage limit, an expired login, another model or paid extra usage until the operator resumes; one rehearsal; the development clock; since 0.2.2 the operator's entry of a further approved rehearsal (`approve_rehearsals`), which counts only while the campaign configuration names the same number. `record_implementation_usage` keeps the implementation model's usage apart. |
| `roles.py` | Role launcher: one session of `claude -p` for one role, in a sandbox of its own (repository, home and host record do not exist in it), with its own configuration directory and an environment built from nothing; model and effort from the campaign; file tools only; reads the stream, keeps it with the host, stops at the wall clock, at the allowance, on another model, on paid extra usage; reconciles with the returned usage. Since 0.2.1: estimates the output from the thinking the stream announces and the text it shows; after a session moves the client's own transcript from the configuration directory to the host and reads the model and effort of the requests it records (`effort_mismatch` stops the cycle). |
| `rehearsal.py` | The subscription rehearsal on the stand-in environment: preflight without a model call, collection episode, isolation probe session, actor session, monitored episode with what the actor wrote, final-report session, host summary. `python -m friday_agent.rehearsal --run-root ... --config-dir ...` runs the preflight; `--launch` starts it; `--ledger` names the ledger of the cycle when the run is not its first; `--record-approval` enters an approval in the ledger and starts nothing. A run directory serves one rehearsal. |
| `campaign.py`, `configs/campaign-w0.yaml` | The configuration of record of the user's decisions. The decided sections are accepted only when every entry has exactly the approved W0 value and type (`APPROVED_W0`), with nothing missing or added. A batch field is open (`null`) or has the declared form; fields that have to agree are compared; a batch is refused while a field is open. It checks the file and holds no running session to it. |
| `adapters/fake.py` | Fake native environment (public arm and cameras, hidden drawer joint, reward and success predicate), fake task registry, in-memory host sink, `build_fake_adapter`. |

## Tests

```
cd friday_agent
env -u PYTHONPATH PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 ../../ASPIRE-v1/.venv-libero/bin/python -B -m pytest -q
```

2026-11-13 13:13 CST, framework 0.3.0: **1341 passed** (1221 in `tests/unit`, 120 in `tests/contract`), no
expected failure; 11:52 CST, framework 0.2.2 at commit `8bdd367`: 1269 passed (1149 + 120); 11:17 CST, framework 0.2.1 at commit `b10db0e`: 1242 passed (1122 + 120); 02:50 CST,
framework 0.2.0 at commit `ce7f5ad`: 1128 passed (1020 + 108). CPU only, Python 3.12.13, `cap_harness` 0.1.0 (editable, ASPIRE-v1 `fa00f0e` with patch
0001), bubblewrap 0.6.1. About 340 of the tests start sandboxed worker processes; the suite took 25 s on a
quiet machine, about a minute at a load average of 70 to 90, and 2 to 3 minutes above 100. The tests need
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

**Mutation checks of 2026-11-13 (framework 0.2.1).** 61 breakages of the corrections made after the
rehearsal (13 of the name check and the error description, 3 of the worker, 9 of the broker, 3 of the
monitor runner, 21 of the launcher, 7 of the rehearsal driver, 4 of the documentation texts, 1 of the
ledger). 60 were caught at once; one was not (a record of another type that carries request parameters
was not in any test) and is caught since a test record was added. Sources restored each time; no side
effect outside the repository.

**Mutation checks of 2026-11-13 (framework 0.2.2).** 23 breakages of the second-rehearsal change (11 of
the ledger, 11 of the rehearsal driver, 1 of the approved configuration). 22 were caught at once -- one
of them by the configuration refusing to load, and one only after the breakage itself was redone,
because its first version was not valid Python and proved nothing. One was not: an approval that
repeats the number the ledger already holds was entered again; it is refused since a test was added.

**Mutation checks of 2026-11-13 (framework 0.3.0).** 50 breakages of the real-simulator entry and what
it rests on (30 of `libero_episode.py`, 9 of the provider proxy, 3 of `before_reset`, 6 of the host's
state capture in the gate, 2 of the gated adapter). 46 were caught at once. 4 were not, and tests were
added until they were: two file-permission checks that had passed only because of the tester's umask
(again; those tests now run under a permissive umask), the simulator's horizon of a plan whose own
budget is smaller, and the count of failed provider calls. The tests of 0.3.0 were written after the
code they test, not before it; that is why they were checked this way. Sources restored each time.

## Subscription rehearsal, 2026-11-13

Run once, on commit `ce7f5ad` (framework 0.2.0), 02:51:54 to 03:02:01 CST, on the fake environment, CPU
only: the one rehearsal the user approved on 2026-11-12, started after the user had logged the isolated
configuration directory in and had been told. Run directory: `~/friday-runs/w0-rehearsal`, outside the
repository; its `host_only/` holds the ledger, the stream and the client's transcript of every session,
and the host's records.

| Session | Wall clock | Turns | Charged to the allowance | Full usage | Of the output: thinking |
| --- | --- | --- | --- | --- | --- |
| isolation probe (role `verifier`) | 12.4 s | 6 | 5,626 (input 12, cache creation 4,792, output 822) | 27,187 | 177 |
| actor | 394.8 s | 11 | 110,911 (14 + 68,899 + 41,998) | 304,802 | 35,853 |
| final report | 198.0 s | 34 | 76,686 (26 + 59,234 + 17,426) | 496,854 | 9,419 |
| **all** | **606.8 s of 3,600 s** | | **193,223 of 2,000,000** | 828,843 | |

1,806,777 tokens are left. All three sessions ended `ok` and were reconciled with the usage they
returned. The development clock was not started. The planning estimate had been 510,000.

**What it showed.**

1. *Route, model, effort.* The sessions ran on the subscription login of the isolated configuration
   directory (`apiKeySource: none`). The stream reports `claude-opus-5-5`, and it is the only model in
   the returned usage. The client keeps a transcript of each session, and that transcript records the
   parameters of every request: all 26 requests carry `model: claude-opus-5-5`,
   `output_config.effort: xhigh`, adaptive thinking and `max_tokens: 128000`. This is the effort that
   was *sent*; the stream still does not report one.
2. *What a session starts with.* Tools: `Read`, `Write`, `Edit`, `Glob`, `Grep`. No MCP server, no
   skill, no slash command. Four built-in plugins of the client are listed (`cc-plugin-sec-default`,
   `cc-plugin-agents-md`, `cc-plugin-privacy`, `cc-plugin-plugin-authoring`) and five agent types, with
   no tool that could start one. The request as the transcript records it: the system prompt is one
   line of the client ("You are a Claude agent, built on Anthropic's Claude Agent SDK.") followed by
   ours; the tools are the five file tools and one placeholder entry of the client. The first request
   of the probe was 3,985 tokens in all.
3. *What the client adds to the context of every session, unasked:* a block about the environment
   (working directory `/work`, not a git repository, platform, shell, **the host's kernel version**),
   the model's identity, **the e-mail address of the logged-in account**, the date, and during a long
   session a reminder to keep the user informed. Nothing of the operator's memory, project instructions
   or files. None of these details appears in anything a role wrote or in a public record (searched).
4. *File confinement.* The probe's three reads outside `/work` (the configuration directory by two
   spellings, `/etc/passwd`) were refused by the client, and the marker placed in the configuration
   directory did not come back in the stream.
5. *No paid extra usage.* Every rate-limit event of the three streams says `isUsingOverage: false`;
   overage is switched off for the organisation. The five-hour window went from 13 % to 17 % during
   the rehearsal, which includes the implementation session's own use.
6. *Handover and execution.* The actor's four files were taken from its workspace; its program and its
   monitor ran in the sandboxed workers; the public record and the host's record stayed apart.

**What it found wrong.**

- **The actor's monitor never judged.** Each of its 20 calls raised `NameError`: the public record has
  `monitor_error:NameError` and `goal_status: unknown` at every step, and the episode ended at
  `program_end` after 22 steps with declaration `unknown`. The cause, read afterwards by the operator:
  the monitor calls `isinstance`, and upstream's restricted executor provides 25 built-in names of
  which `isinstance` is not one. Neither `api.md` nor `monitor_guide.md` told the actor which names
  exist. **This is a gap in the documentation the framework hands out, not a finding about the actor.**
  The public record names only the class of the error and the worker log was empty, so neither the
  next role nor the host could see which name was missing; the final-report session said so.
- The final-report workspace lacked `api.md`, `seed_program.py` and `monitor_guide.md`, which its
  `task.md` names. The session noticed and said what it therefore could not check.
- **The usage added up from the stream misses almost all of the output:** 75 of 822 output tokens for
  the probe, 64 of 41,998 for the actor, 100 of 17,426 for the final report (an `assistant` event
  carries the count at the start of its message). During a session the allowance watch therefore sees
  the input side only: 68,977 of the actor's 110,911 charged tokens. The ledger is right once the
  session has returned its usage.
- The client writes its transcripts into the configuration directory (`projects/-work/`), which all
  role sessions share. The file tools cannot reach it (item 4). The three transcripts were copied to
  `host_only/sessions/<id>/client-transcript.jsonl` by hand afterwards.

**What was corrected afterwards (framework 0.2.1, CPU only, no model call).** (1) `api.md` and
`monitor_guide.md` now begin or end with "The Python a program / a monitor may use": the built-in names,
the data classes, the one import and the refused statements, read from upstream's executor, and examples
of names that are not given. (2) A monitor source that reads a name it does not have is refused when it
is declared and again by the worker, before any reset, with the missing names and the names it has; the
rehearsal's monitor is refused this way (`isinstance`). (3) An error of a monitor's own code is recorded
with its class, one line of its text (at most 300 characters) and its line in `monitor.py`; the worker
log holds the trace once per place. (4) The final-report workspace gets the texts its task names,
written by the host, and is told when a monitor was not run and why. (5) The launcher estimates the
output of a running session from the thinking the stream announces and the text it shows (for the three
sessions of the rehearsal this gives 5,463 / 110,331 / 74,636 against 5,626 / 110,911 / 76,686 charged; the same code reads 6, 7
and 13 requests, all `xhigh`, from the three transcripts).
(6) The launcher moves the client's transcript to the host after each session, records the models and
efforts of its requests in the ledger, and stops the cycle when a request carried another effort.
When this was written none of it had been tried with a model session. The second rehearsal, below,
tried part of it: the texts with one actor session (its monitor used only names it has, and ran), and
the launcher's reading of the transcripts and the output estimate with three sessions. No monitor was
refused and no monitor raised an error in it, so (2) and (3) are still tested with the stand-in only.

**What it does not show.** One actor session on a stand-in with no scene says nothing about the
drawer task or about whether monitors improve with experience. The roles `coordinator` and `verifier`
were not exercised as roles (the probe borrowed the name `verifier`). No usage limit, expired login or
model switch occurred, so the words by which the launcher recognises them are still unseen. The
transcript format is the client's own, seen with 2.1.323 only.

## Second subscription rehearsal, 2026-11-13

Approved by the user on 2026-11-13 after the first one ("2. Do it"), to try the corrections of 0.2.1 with
a model session. Run on commit `b10db0e` plus the uncommitted change of 0.2.2 (framework code hash
`c2ee8184ad7d` in the run manifest), 11:38:49 to 11:49:51 CST, fake environment, CPU only. Run directory
`~/friday-runs/w0-rehearsal-2`; the ledger is the one of the cycle, in the first run's `host_only/`, with
the operator's entry of the approval.

| Session | Wall clock | Turns | Charged to the allowance | Full usage | Of the output: thinking |
| --- | --- | --- | --- | --- | --- |
| isolation probe (role `verifier`) | 12.0 s | 6 | 5,532 (input 12, cache creation 4,756, output 764) | 26,949 | 143 |
| actor | 458.9 s | 13 | 123,969 (20 + 75,659 + 48,290) | 499,016 | 42,218 |
| final report | 189.6 s | 30 | 73,102 (26 + 55,962 + 17,114) | 496,444 | 9,395 |
| **this rehearsal** | **661.4 s of 3,600 s** | | **202,603** | 1,022,409 | |

**The ledger of the cycle after it: 395,826 of 2,000,000 charged, 1,604,174 left, six sessions, both
approved rehearsals used, development clock not started.** All three sessions ended `ok` and were
reconciled.

**What happened.**

1. *The actor's monitor ran.* Handed the corrected `api.md` and `monitor_guide.md`, the actor wrote a
   monitor that uses only names it has (a small helper with `try` / `except Exception` where the first
   actor had tested types) and that raises `ValueError` for a declaration it cannot use. It chose a
   displacement of 0.03125 rad and 2 consecutive frames, with a confirmation hold of 2 steps, each with
   a reference into the record of episode 0001.
2. *The monitored episode ended by the monitor.* Every judgement was valid: `not_supported` at steps 1
   to 4, `supported` with `declare_done` at step 5. The host cancelled the move in flight (5 of its 8
   steps), held the arm for 2 steps, asked the monitor once more, got the same answer, and ended the
   episode as `declared_done` with declaration `done` after 9 charged steps. The program was told
   (`truncated`, reason `declared_done`) and ended without its hold calls.
3. *The host's evaluation says `false_done`,* and that is what it should say here: the stand-in's hidden
   task predicate (the drawer) is false, while the rehearsal asked the monitor to judge a joint
   displacement and said so. It shows that the evaluator compares a declaration with the hidden
   predicate and keeps the result with the host: neither the label nor the predicate occurs in a
   workspace or a public record (searched). It is not a finding about the monitor.
4. *The launcher's own reading of the effort.* It moved the three transcripts to the host and read 6, 10
   and 13 requests from them, all `claude-opus-5-5` with effort `xhigh`; nothing is left under
   `projects/` of the configuration directory.
5. *The output estimate, on sessions it was not fitted on:* 5,363 / 122,972 / 71,136 estimated from the
   stream against 5,532 / 123,969 / 73,102 charged (96.9 %, 99.2 %, 97.3 %).
6. *Isolation as before:* the probe's three reads outside the workspace were refused and the marker did
   not come back; nothing of the account or the host is in what the roles wrote.

**What it found.** The final-report session noticed that step 6, a hold step, has no monitor record
although the guide said "called once after every control step", and that `forced: true` is explained
nowhere. Both are true of the guide as handed out. The guide now says what follows a `declare_done`
(corrected after the run, in 0.2.2; the actor of this rehearsal had the earlier wording).

**What it does not show.** One actor session wrote a monitor that runs: that is one session, on a
stand-in without a scene. The two actors chose different numbers from the same record (0.08 rad and 3
frames; 0.03125 rad and 2 frames); nothing follows from that. No session revised anything from an
earlier episode's outcome: this is not yet the loop in which an agent improves from experience. Not
seen in either rehearsal: a usage limit, an expired login, another model, a session stopped by the host.

## First episodes on the real simulator, 2026-11-13

The user's instruction of 2026-11-13 (about 12:40 CST; in full in `docs/agents/agent-a.md`, A-0052):
LIBERO integration, the microwave preflight and, once it passes, the first drawer trajectory with the
original seed program; a notice with the GPU, the free memory and the processes before anything is
started. The notice was given at 13:09 CST. Everything below ran on framework 0.3.0 (code hash
`86dd984b8aad`), on upstream `fa00f0e` with patch 0001 and nothing else, MuJoCo 3.3.0, robosuite 1.4.0,
LIBERO-PRO `47aaa80`, Python 3.12.13. Run root: `~/friday-runs/w0-libero` (outside the repository):
`public/<name>/` is what a role may later be handed, `host_only/<name>/` is the host's (record,
`evaluation.json`, `summary.json`, worker log), `launch/` holds what the launcher printed.

**What was started.** (1) The PyRoki service of ASPIRE v1 (`.venv-pyroki`, CPU only, `127.0.0.1:8116`,
tmux session `friday-pyroki`, started 13:09). (2) One host process per episode, rendering through EGL on
GPU 0 (`MUJOCO_GL=egl MUJOCO_EGL_DEVICE_ID=0 CUDA_VISIBLE_DEVICES=0`), with its sandboxed program worker.
The SAM3 service that was already running on GPU 1 was sent requests; Molmo, SAM3 and the other tenant's
job were neither stopped nor restarted. No model session was started and nothing called an LLM.

**Measured cost of an episode process.** GPU 0: +765 MiB at the peak in each of the three episodes
(27,140 MiB before, 27,905 at the peak, 27,140 after); GPU 1: no change. Host process about 2.0 GB of
memory. The public record takes 3.35 MB per control step (two cameras, 800x512, colour as 8-bit and
metric depth as 64-bit floats, lossless), which is 6.3 GB for 1,990 steps; the host's record 9 MB.
About 5.3 control steps per second including rendering and writing.

| Episode | Plan | Result |
| --- | --- | --- |
| `deployment-smoke` (13:09:58, 14 s) | the operator's `programs/deployment_smoke.py` on `libero_90:33`, `saved`, seed 1, budget 150 | valid; 25 native steps (10 settle + 15); SAM3 answered a text request in 0.82 s (5 masks), PyRoki a pose request in 2.58 s (its first, with compilation); the joint move took 15 steps; the simulator's state (47 numbers) and the joint table (12 joints) are in the host's record; no host-only key in the public record |
| `microwave-preflight` (13:11:04 to 13:17:21) | upstream's `close_microwave.py` (SHA-256 `44317b08...`), `libero_90:33`, `saved`, seed 1, 2,000 steps, 20 minutes, no actor | **passes**, see below |

**The microwave preflight** (runbook section 4: the host's positive-path preflight; one episode; not a
part of any drawer metric and not handed to a drawer actor). Its pass criteria were written down after
the launch and before any result was read (they are quoted in A-0052):

| Criterion | Found |
| --- | --- |
| P1 valid episode, complete evaluation | valid, no record failed, evaluation complete |
| P2 no host-only key and no `terminated` flag in the public record | none (2,022 public rows scanned) |
| P3 native steps = public steps + settle steps, at most 2,000 | 2,000 = 1,990 + 10 |
| P4 ended by the program or the lifecycle within 20 minutes | `step_budget`, 375 s |
| P5 no LLM call | 28 requests to PyRoki (median 3.4 ms, none failed), nothing else |
| B1 the simulator's success flag was set at some step | yes (the step is in the host's summary only) |
| B2 control steps were sent after it | yes; the program ran all four of its sweeps and was stopped by the step budget inside the 38th tool call |
| B3 nothing public tells that step | P2 |

So on the real adapter a success of the task does not stop an action loop, does not end the episode and
does not show in what a program gets; with upstream's interface the episode would have ended at that
step. The step numbers and the host's evaluation of the episode are in
`host_only/microwave-preflight/` (`summary.json`, `evaluation.json`) and are not repeated in this
repository (the user's instruction of 2026-11-13, about 14:45 CST: private evaluation data stays
outside the commit).
What this does not show: that a public result would be the same with another hidden outcome -- on the
real simulator the hidden side cannot be switched; that comparison exists on the stand-in only
(`test_hidden_score_invariance.py`).

**The drawer collection** (runbook sections 1 and 5, step 1: the original seed program under the Friday
gate, `collection_only`, no monitor; it is the first episode of the development batch and its reset is
the first development reset). Before it: the host's motion reference was registered at 13:11 CST
(`host_only/motion_reference.json`, SHA-256 `fcd9ed5e9c53...`; its values are the operator's provisional
choices and are not in this repository), and the ledger of the cycle was backed up
(`ledger.jsonl.before-development-clock`).

| | |
| --- | --- |
| Plan | `drawer-collection`: `libero-pro` / `libero_goal_swap` / task 0 (`open_the_middle_drawer_of_the_cabinet`, told to the robot as "Open the middle layer of the drawer"), `seeded`, seed 1, upstream's `open_middle_drawer.py` (SHA-256 `ad66c2bb...`), 2,000 steps, 30 minutes |
| **Development clock** | **started 2026-11-13 13:17:58 CST** (ledger entry 17, `development_clock_start`, reason "first development reset: plan drawer-collection"); eight hours end at 21:17:58 CST |
| Episode | valid, no record failed; 13:17:57 to 13:18:39 (41 s); 191 native steps = 181 public + 10 settle; ended `program_end`; bundle `b152d76faacc` |
| What the program did (public) | one SAM3 text request (5 masks, 0.62 s), one point cloud, the gripper opened without a step, a first `move_to_pose` of 38 steps that converged, a second `move_to_pose` of 143 steps that returned `timeout`; the program then returned its own report (`localized` and `above` true, `oriented` false). It tries once. |
| Providers | SAM3 1 call, PyRoki 2 calls (3 ms each), none failed |
| Public record | `~/friday-runs/w0-libero/public/drawer-collection/`: 188 rows, 691 MB; every stored frame carries its digest |
| Host's record | `~/friday-runs/w0-libero/host_only/drawer-collection/`: 1.8 MB; initial state after the settle steps SHA-256 `6c30aabfaf56...` (79 numbers, 17 joints; the registered joint is in the table); `evaluation.json`: nothing declared, and the task's success predicate at the end -- **host-only: it is in that file and is not repeated in a commit title, a memory index or anything a role is handed** |
| Cost | GPU 0 +829 MiB at the peak; host 1.9 GB; no model call, no token |

**Public summaries in the repository.** `records/2026-11-13-first-libero-episodes.public.json` holds one
summary per episode (limits, counts of rows and steps, how the episode ended, the program's own
report, every tool call with its status and steps, every provider call with its duration). It was
built by `records/public_summary.py`, which opens `public/<name>/record.jsonl` and nothing else, and
was reviewed before the commit: no host-only key in any public row, no account, address or credential
string. The host's evaluations, the session transcripts and the run directories themselves are not in
the repository.

**What these three episodes do not show.** One smoke, one preflight episode and one collection
episode: no rate of anything. No monitor ran on the real simulator and no code written by an offline
role ran there. The initial-state audit (runbook section 4: `seeded` seeds against each other, at most
40 resets) was not run: the collection's initial state is recorded and fingerprinted, not yet compared
with another seed's. The host's motion reference is registered but no scorer reads it yet. `seeded`
mode ran upstream's unpatched reset path. The text of a provider's error, which can name a host
endpoint, was not seen (no provider call failed).

**What an actor session still lacks** (the next steps of the runbook, none built): a way to look at
the public trajectory -- a role session has file tools only and cannot open the array archives, so the
frames have to be handed over in a form it can read, with a restricted replay tool run by the host
(runbook section 5); camera-based inputs and the synchronous perception schedule for monitors (a
monitor's inputs today are the robot's own readings; `features.py`, runbook section 3, order 4); the
batch runner with the coordinator's stopping rules and the `batch` section of the campaign; the
initial-state audit. **The development clock is running while these are missing.**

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

Entries of framework version 0.2.1, 2026-11-13, written by Agent A (Claude Fable 5.2) after the
subscription rehearsal. Each corrects documentation the framework hands out or a generic engineering
problem; none encodes anything about a task, and **none is agent learning: the actor of the rehearsal did
not find or fix any of this.**

| Entry | What | Why |
| --- | --- | --- |
| names of the language | The texts a role is handed say which names a program and a monitor have: upstream's 25 built-in names, its six data classes, `import math`, the statements its validation refuses, and examples of names that are not given. Provenance: read at run time from ASPIRE v1.0 `cap_harness.runtime` (`_SAFE_BUILTINS`, `_SAFE_CONSTRUCTORS`, `ALLOWED_IMPORTS`, `_ProgramValidator._forbidden_nodes`); a test fails when the text and the executor disagree. | Upstream documents none of this; its own agents can run a program and read the error. An offline role here cannot run code. In the rehearsal the actor's monitor called `isinstance` and failed at every step. A correction of API documentation by the framework. |
| undefined names of a monitor | A monitor source that reads a name which it does not bind and the executor does not give is refused when it is declared and by the monitor worker before the reset, with the names. Programs are not refused for this: a program may catch the `NameError` of a name it tries, as upstream allows. | Such a monitor loads and then fails at every call. The check runs no code of the source (`symtable`). |
| text of a monitor's error | The public monitor row carries `validity.error`: class, one printable line of at most 300 characters, line in the source. The reasons keep the class as an identifier. What a worker sends is checked on the host; an error of the host about a worker (lost, stopped) carries no text. The text is the monitor's own, as its `evidence_refs` are: it is not a statement of the host. | The role that revises a monitor has to see what failed. In 0.2.0 only the class was told. |
| effort of the requests | After a session the launcher moves the client's transcript to the host's session directory and records the models and efforts of the requests in it; another effort than the campaign's ends the session as `effort_mismatch` and stops the cycle. | The user's decision that the actual effort is recorded and no setting is switched silently. The transcript's format is the client's own (seen with 2.1.323); when it cannot be read the effort is recorded as not known. |
| output estimate | The usage added up from a stream takes as output the larger of the stream's count and an estimate (announced thinking plus shown characters / 3). It is used to stop a session at the allowance and to charge a session that was stopped; a session that returns its usage is charged that. | The stream's own count leaves out nearly all output (measured in the rehearsal). |

Entries of framework version 0.2.2, 2026-11-13, written by Agent A (Claude Fable 5.2).

| Entry | What | Why |
| --- | --- | --- |
| a second rehearsal | The approved configuration names two rehearsals (`APPROVED_W0`, with its source). The ledger of the cycle carries the operator's entry of the approval; a rehearsal starts only while the ledger and the configuration name the same number, and a further one needs both. A rehearsal can use the ledger of the cycle from a run directory of its own, and a run directory that was used is refused before the ledger is asked. | The user's ruling of 2026-11-13 ("2. Do it"). One cycle has one ledger; its first line is never rewritten. |
| what follows a declaration | The monitor guide says that after a `declare_done` the action in flight is cancelled, the arm is held for `confirm_hold_steps` steps without any monitor call, and the declaring monitor is asked once more (`forced: true`); and that a monitor is called on the steps of the program's actions. | The guide said "called once after every control step", which is not what the adapter does during a hold; the report session of the second rehearsal noticed. A correction of documentation by the framework. |

Entries of framework version 0.3.0, 2026-11-13, written by Agent A (Claude Fable 5.2) under the user's
instruction of that day (LIBERO integration, preflight, first collection). None encodes anything about
a task and none is agent learning.

| Entry | What | Why |
| --- | --- | --- |
| the simulator's state, for the host | The gate hands the simulator's whole state to the host sink: after the settle steps, with its SHA-256 and the table of the scene's joints, and after every step. Nothing of it is public. The gate chooses no joint. | Runbook section 4 (initial-state identity) and 7.2 (the host's motion reference is computed from the host's record). |
| provider calls | The host calls the providers for a program; each call is one public row (`provider_call`). Provider set of the first task: SAM3 for segmentation, PyRoki for inverse kinematics, upstream's interpolation and composed pose planning; no grasp provider, no cuRobo. A tool that needs a provider that is not there returns upstream's own error. | Runbook sections 1, 4 and 5 ("perception requests and returns are kept"). The numbers obtained are those of this provider set. |
| one plan, one episode | An episode on the real simulator is run from an `EpisodePlan` that names the task, the initial-state mode, the seed, the program by its SHA-256 and the limits. The simulator's horizon is 2,000 for every plan; a run on another checkout of upstream than the pinned one (`fa00f0e` with patch 0001 and nothing else) is refused; the rendering device has to be named by the operator. | Runbook section 4, items 1 and 2, and section 6 ("the entry sets and checks the native horizon"). |
| the development clock | It is started by the ledger immediately before the first reset of a plan of purpose `development_collection`, after every refusal that needs no reset. | The user's decision of 2026-11-12, item 4: the earlier of the first offline model call or the first development reset. |
| the motion reference | A development collection is refused until the host's motion reference (joint, sign, unit, tolerance, public window) is registered, host-only and written once; summaries carry its digest only. | Runbook section 7.2: fixed before the first development trajectory. The values are the operator's, provisional, and are not in this repository. |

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
   documentation; (f) on the real simulator (since 0.3.0) the results of SAM3 text segmentation, of
   the point cloud of a mask and of PyRoki's inverse kinematics crossed to a program's worker in three
   episodes; point prompts, grasps, planners other than interpolation, and a provider that fails were
   not run.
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
11. Records on disk exist. Not done: image formats (arrays are stored as compressed `.npy`, lossless
    and large: measured on the real simulator, 3.35 MB per control step for two 800x512 cameras with
    64-bit metric depth, 6.3 GB for 1,990 steps); no index or checksum file for a whole run;
    `evaluate_run` uses the success predicate after the episode only. Since 0.3.0 the host's record
    holds the simulator's state at the reset (with a fingerprint) and at every step; the initial-state
    audit that compares seeds, and the scorer of the host's motion reference, are not written.
12. The campaign check is a check of a file. The ledger and the launcher hold a session to model, route
    and allowance as far as this goes: (a) **the effort is read from the client's own transcript** -- the client's
    stream does not report the effort a session ran with; the transcript recorded `effort: xhigh` in every
    request of both rehearsals, and since 0.2.1 the launcher reads it (it did so itself in the second); the client's documentation calls
    that format internal and changing between versions, and names OpenTelemetry's `api_request` event as
    the supported source of the applied effort, which has not been tried here; when the transcript says
    nothing the effort is recorded as not known, not as the one asked for; (b) the allowance is watched between messages of the
    stream, not within a request: the request that crosses it is paid for and recorded as an overrun;
    measured in the rehearsal, the stream's own counts leave out nearly all output tokens (64 of 41,998
    for the actor); since 0.2.1 the watch adds an estimate of the output (within 3 % of the charged total
    for the six sessions of the two rehearsals; fitted on the first three), which is still an estimate; (c)
    the words by which a usage limit and an expired login are recognised come from the
    client's documentation and were never seen in a real stream (the rehearsal met neither); the
    rate-limit event with `isUsingOverage` was seen, with the value false; (d) the client may call a second, small
    model for its own purposes: it is counted and named (`models_used`), not prevented; (e) the network
    of a role session is the host's -- the client has to reach the API -- so that a session is kept from
    local services by having no tool that opens connections, not by the sandbox; (f) the session's
    configuration directory, which holds the login, is visible to the client process; that the client's
    file tools cannot read it is what `--restricted` promises; the rehearsal's probe session tried three
    reads outside the workspace and all were refused (one session, three paths, client 2.1.323); the
    client writes its transcript of a session there, and since 0.2.1 the launcher moves it to the host
    when the session has ended (the three transcripts of the rehearsal were copied by hand and their
    originals are still there); (g) the first complete model request of a session is not
    captured by the launcher: the stream's `init` event (model, tools, MCP servers, plugins) is what it
    keeps; the client's transcript holds the system prompt, the tool definitions, the request parameters
    and what the client attached, and is kept with the host since 0.2.1 (read by hand after the rehearsal, not parsed beyond the request
    parameters); **the client attaches the account's e-mail address, the host's kernel version and the
    date to the context of every role session**: a look through the client's documentation found no
    switch for it, and `--bare`, which drops such blocks, does not work with a subscription login; (h) the implementation model's usage cannot be read from inside a session and is entered
    by the operator. The forms of the batch fields are Agent A's reading of plan section 9.3 and the
    runbook; the hashes in a batch are checked for their form only.
13. **Two rehearsals have been run** (2026-11-13, three sessions each, see above). The start-up options
    of the launcher worked with the real client 2.1.323 as they had with the stand-in. Not seen with the
    real client: a session stopped at its wall clock or at the allowance, a usage limit, an expired
    login, a model or an effort other than the requested one. The roles `coordinator` and `verifier`
    have not been run as roles.
14. **Names of the language -- corrected in 0.2.1; one actor session has since written a monitor that
    runs** (second rehearsal; one session is not a rate). Found in the rehearsal on
    0.2.0: a monitor was not told which names exist and its errors were told by class only. Upstream's
    executor provides 25 built-in names (`Exception`, `TypeError`, `ValueError`, `abs`, `all`, `any`,
    `bool`, `dict`, `enumerate`, `float`, `int`, `len`, `list`, `max`, `min`, `print`, `range`,
    `reversed`, `round`, `set`, `sorted`, `str`, `sum`, `tuple`, `zip`) and `import math`. Since 0.2.1
    the names are documented, a monitor that reads another name is refused before the episode, and an
    error carries its text and line. What stays: the check is about names only -- an attribute that does
    not exist, a wrong type or a missing key is still found at the call, in the episode; a program is
    documented but not checked; the language is upstream's and was not widened (`isinstance` is still
    not given).

## Not in this version

A way for an offline role to look at a public trajectory (frames in a form a session with file tools
can read, and a restricted replay tool run by the host), camera-based monitor inputs with the
synchronous perception schedule, the initial-state audit, the scorer of the host's motion reference, a
batch runner that reads the `batch` section of the campaign, the coordinator's stopping rules, search
and the skill library. Both approved rehearsals have been run (see above); a further one, and the first
model session of the development phase, need the user's word. The order is in the first-drawer
runbook.
