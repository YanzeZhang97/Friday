# Deploying Friday

This folder installs, starts, checks and stops the system that ran round 40, from a clone of this
repository alone. One entry point does everything:

```bash
deploy/friday help
```

Nothing here changes the framework, the evaluator or what a role is told. The deployment layer is this
folder. `friday_agent/src` is the source of the newest version of the framework (0.59.4, which adds to what a session of the
Curator is told when it corrects a refused hand-over, under a term a registration has to hold, and changes nothing else
(`friday_agent/README.md`, "What a Curator is told when it corrects a refused hand-over"); `pins/pins.env` holds its
fingerprint, and no campaign goes on under it or is given its term before the user's word
(`operator/framework-switch/README-0.59.4.md`); 0.59.3, which changes how long an episode
takes to record and how long the host takes to prepare a workspace, and nothing else (`friday_agent/README.md`, "How long an
episode takes to record and a workspace to prepare"); 0.59.2, which changes how long the steps of the
host take and nothing else (`friday_agent/README.md`, "How long the host takes"); 0.59.1, an operational correction of how the
runs of the recheck of a revised candidate are launched (`deploy/CAMPAIGN.md`, "When a campaign goes on under a later version");
0.59.0, under which a host that runs a
grasp-proposal service names it and every episode is given its provider (`deploy/CAMPAIGN.md`, "The grasp-proposal service");
0.58.0, under which a sequence carries
`function_scopes` to its cycles, a comparison may name what the library holds already (`shared_already: true`), a look settles
a question on what it read of every skill the question concerns and an open question is kept (`look_evidence: true`), and an
addendum may raise what a session may use for the tasks registered after it; 0.57.0, under which a Curator chooses by a
fixed rule which earlier decisions it looks at again, behind the registered term `selective_review: true`, which goes with
`evidence_across_tasks: true`; 0.56.0, which opens a Curator's decision
about a skill of a task's own again on what another task's own skill showed since, behind the registered term
`evidence_across_tasks: true`, and tells reuse three ways from the raw records of the runs: component reuse, direct planner
reuse, and effect and quality; 0.55.0, which lets campaigns run side by
side on one list of tasks from several suites: `libero_10` and `libero_goal` are pools, several suites joined by `+` are one
pool whose task numbers say their suite, `task_list` names the tasks of a sequence and the first one, a campaign may keep its
sessions in a directory of its own beside a shared login, and a frozen bundle is checked on SafeLIBERO by a plan of its own;
0.54.0, which puts a draft of the four
files of a hand-over into the `/work/out` of the session that prepares a task, behind `actor_harness: 11`, and can give
that session a starter of the operator's that is no part of the library, behind `actor_starter: 1`; 0.53.0, which has a Curator compare
skills of two tasks part by part and gives it one account of what its round verified, behind the registered term
`whole_skills: true`, and corrects for every cycle which starts of an earlier task are eligible; 0.52.0, which gives a
Proposer the history of the campaign's questions, an account of how the host realises a scene and one change during an
episode, behind the registered term `proposer_harness: 2`; 0.51.1, which is 0.51.0 with an
operational correction of the role launcher: what the model client leaves beside a session's transcript goes to the
host with it; and 0.51.0: a campaign of its
own, counted by a stated rule, with a Curator that may keep the library after a verification, and may say with its
one repair that the library is kept if the repair still fails; the host carries the candidates and the ranking of a
round forward, and a refused hand-over of the Curator or of the Proposer is corrected by the role's next session:
`CAMPAIGN.md`); round 40
ran on 0.46.1 (commit `886f7f9`), which is kept as a frozen copy beside it ("Framework versions and frozen
bundles" below says which versions are registered and how a tree is checked against its own).

## What runs

An episode is one process on the host (the simulator, the frozen program in its sandbox, the host's
recorder) that asks three services over HTTP. No model is called while an episode runs.

| Part | What it is | Device | Environment | Default address |
|---|---|---|---|---|
| `sam3` | ASPIRE's SAM3 service (`cap_harness.providers.sam3.service`): segmentation | GPU | ASPIRE `.venv-sam3` | `127.0.0.1:8114` |
| `pyroki` | ASPIRE's PyRoki service (`cap_harness.providers.pyroki.service`): inverse kinematics | CPU | ASPIRE `.venv-pyroki` | `127.0.0.1:8116` |
| `motion` | Friday's motion service (`friday_agent.motion_service`): cuRobo planning and the check of a proposed path | GPU | ASPIRE `.venv-curobo`, with `friday_agent/src` on the path | `127.0.0.1:8118` |
| episode | `friday_agent.development` (LIBERO on MuJoCo, rendering through EGL) | GPU for rendering | ASPIRE `.venv-libero`, with `friday_agent/src` on the path | client of the three |

Friday is not installed as a package: each process is given `friday_agent/src` on its `PYTHONPATH`,
as in every round. The four environments are ASPIRE's own and live inside the checkout of ASPIRE,
which sits beside the clone of Friday (`../ASPIRE-v1`), as at UIC.

## What the machine needs

- Linux x86_64. Round 40 ran on Ubuntu 22.04, kernel 6.8.
- An NVIDIA GPU with a driver of the R535 series or later (`nvidia-smi` works). See
  "Driver-specific setup" below. Figures of round 40, for sizing one shared GPU: SAM3 held about
  4.2 GB at rest and up to 7.6 GB while it served requests; the motion service about 1 GB after its
  first plans; in the reference run the card that rendered and held the motion service rose by
  0.8 GB during the episode. The episode process itself peaked at 2.2 GB of host memory.
- NVIDIA's EGL registered with glvnd (`/usr/share/glvnd/egl_vendor.d/10_nvidia.json`): the simulator
  renders offscreen through it. A driver installed without its OpenGL/EGL libraries cannot render.
- System packages (Debian/Ubuntu names): `git curl tar tmux bubblewrap build-essential` and the GL
  loader libraries `libegl1 libgl1 libglvnd0`. A compiler is needed because a few pinned packages
  ship no wheel (`egl-probe`, `pyliblzfse`).
- Unprivileged user namespaces for `bubblewrap`: a program runs in a sandbox of its own. On
  distributions that restrict them (Ubuntu 23.10 and later: `kernel.apparmor_restrict_unprivileged_userns=1`)
  `deploy/friday doctor` reports the failure; allow `bwrap` by an AppArmor profile or set the sysctl to 0.
- About 13 GB of disk for the checkout of ASPIRE with its four environments and 3.4 GB for the
  weights of SAM3 (16 GB in all in the test at UIC; the public record of one episode adds 2 to 3 GB).
  Network access to GitHub, PyPI and download.pytorch.org while installing.

`uv` and Python are not required beforehand: the installer fetches the pinned ones (uv 0.11.8 by its
SHA-256, CPython 3.12.13 through uv). It needs `curl`, `tar` and any `python3` for small scripts.

## Install

```bash
cp deploy/config.example.env deploy/config.env     # optional: every line shows a default
deploy/friday install                              # uv, python, aspire, libero, sam3, pyroki, motion, assets
deploy/friday doctor --weights skip                # everything resolves to the pinned things (CPU)
```

`install` runs these steps in order; each can be run alone (`deploy/friday install motion`) and
again (what is there and right is kept):

| Step | What it does |
|---|---|
| `uv` | downloads uv 0.11.8, checks its SHA-256, puts it in `$FRIDAY_STATE_DIR/bin` (a uv the machine has is not touched) |
| `python` | `uv python install 3.12.13` |
| `aspire` | clones `https://github.com/NVlabs/ASPIRE` to `$FRIDAY_ASPIRE_DIR` (default: `ASPIRE-v1` beside the clone of Friday, as at UIC), checks out `fa00f0e`, applies the one-line patch `docs/aspire-v1-patches/0001-libero-adapter-saved-init-states-truthiness.patch`, and checks commit, changed files and the SHA-256 of `git diff HEAD` |
| `libero` | ASPIRE's `scripts/bootstrap_libero.sh`: the submodules (LIBERO-PRO, robosuite, sam3, contact_graspnet_pytorch), `.libero/config.yaml`, `uv sync --frozen` from ASPIRE's `uv.lock` |
| `sam3` | ASPIRE's `scripts/bootstrap_sam3.sh` (`uv sync --frozen`, extra `providers-sam3`) |
| `pyroki` | ASPIRE's `scripts/bootstrap_pyroki.sh` (`uv sync --frozen`, extra `providers-pyroki`) |
| `motion` | the cuRobo environment by the steps of ASPIRE's `scripts/bootstrap_curobo.sh`, with every package pinned from `pins/freeze-curobo.txt` and the `curobo` submodule at its locked commit |
| `assets` | fetches the robot model of the PyRoki service once (`robot_descriptions` clones `example-robot-data` at a pinned commit into `~/.cache/robot_descriptions`), so that the service starts without the network |

What is pinned, and where:

- ASPIRE: commit, the one-line patch and the hash of its Python code (`pins/pins.env`). The patch reads
  `init_states` as an array in `cap_harness/libero/adapter.py` (2026-11-09; `docs/aspire-v1-patches/README.md`). The framework
  itself refuses an episode on any other checkout (`libero_episode.PINNED_UPSTREAM`).
- The three environments ASPIRE locks: ASPIRE's `uv.lock` and `configs/dependency-lock.json`.
  `pins/freeze-libero.txt`, `freeze-sam3.txt` and `freeze-pyroki.txt` are what those environments
  held at UIC during round 40; the doctor compares an installation with them, package by package.
- The cuRobo environment is not locked upstream (its bootstrap installs the newest FastAPI, Warp
  and so on). `pins/freeze-curobo.txt` is the environment of round 40 and is what is installed.
- The framework: one fingerprint for each frozen version, `PIN_FRAMEWORK_CODE_HASH_<version>` (the
  hash of `friday_agent/src/friday_agent` at the commit that froze it). `PIN_FRAMEWORK_CODE_HASH_0_46_1`
  is the hash every frozen bundle of round 40 counts. See "Framework versions and frozen bundles".

An existing checkout of ASPIRE with its environments can be used as it is by naming it in
`FRIDAY_ASPIRE_DIR`: `install aspire` then only verifies it, and no step installs into a checkout the
installer did not make (unless `FRIDAY_INSTALL_INTO_EXISTING=1`).

## The weights of SAM3

The service loads `facebook/sam3` from the Hugging Face cache and is started offline
(`HF_HUB_OFFLINE=1`), so the files have to be in `$FRIDAY_HF_HOME` (default `~/.cache/huggingface`)
before `start sam3`. The model is gated: an account has to request access at
<https://huggingface.co/facebook/sam3>.

| File | Bytes | SHA-256 |
|---|---|---|
| `sam3.pt` | 3,450,062,241 | `9999e2341ceef5e136daa386eecb55cb414446a00ac2b55eb2dfd2f7c3cf8c9e` |
| `config.json` | 25,843 | `4616385e4b21f2e5e22c875b65679185cbccfa95de42542b9166f7dc3d57160f` |

Revision of round 40: `3c879f39826c281e95690f02c7821c4de09afae7`. Two ways to get them:

```bash
# (a) from Hugging Face, with a token of an account that was granted access
HF_TOKEN=hf_... deploy/friday weights fetch

# (b) from a machine that has them (the cache folder is self-contained)
rsync -a OTHER:.cache/huggingface/hub/models--facebook--sam3 ~/.cache/huggingface/hub/

deploy/friday weights verify        # sizes and SHA-256, as the service will resolve them
```

`weights fetch` has not been exercised at UIC (the weights were already there); way (b) and
`weights verify` have.

## Start, check, stop

```bash
deploy/friday start                 # all three; or: start sam3 | start pyroki | start motion
deploy/friday status
deploy/friday check                 # one real request to each, through the client an episode uses
deploy/friday logs motion 60
deploy/friday stop                  # all three; or one
deploy/friday print                 # the command lines, without starting anything
```

Each service runs in a tmux session (`friday-sam3`, `friday-pyroki`, `friday-curobo`) with its
environment cleared but for what `print` shows; its output goes to `$FRIDAY_STATE_DIR/logs`.
`start` refuses when something else already listens on the port, and `stop` ends only a session it
finds under the configured name: a service somebody else started is never touched.

GPU selection is one setting per GPU user (`FRIDAY_SAM3_GPU`, `FRIDAY_MOTION_GPU`,
`FRIDAY_RENDER_GPU`; default 0). UIC ran SAM3 on GPU 1 and the rest on GPU 0 (`config.uic.env`); a
machine with one GPU keeps the defaults. The index is passed as `CUDA_VISIBLE_DEVICES` of the service, and for the
episode as `CUDA_VISIBLE_DEVICES` and `MUJOCO_EGL_DEVICE_ID`.

What each `check` asks, on the CPU side, from the environment of the episode process:

- `check sam3`: `Sam3Provider.segment_text` and `segment_points` on an image the pinned SAM3 checkout
  ships (`third_party/sam3/assets/images/truck.jpg`); each has to return a mask that is neither
  empty nor the whole image.
- `check pyroki`: `PyRokiProvider.solve_ik` for the pose of the hand at a known configuration, from
  another seed; the answer is verified by forward kinematics on the framework's own copy of the arm.
- `check motion`: `MotionProvider.plan_to_pose` on a made-up table with and without a carried bottle
  (a free path, a held orientation, a refusal for a collision, the same answer twice): the requests
  of the operator's check that ran before the batches of round 40. Two requests of
  `MotionProvider.check_path` are added (a path the service planned; the bare hand's low path with
  the bottle in the hand). They are new with this deployment and were not put to a running service at
  UIC: the service has to answer them, and whether the answers are the expected ones is printed as a note.

The first request to the motion service on a machine builds the planner and compiles Warp's
kernels into `~/.cache/warp`; allow several minutes (`check motion` waits up to 15).

Service addresses: SAM3 and the motion service are read by the episode from the settings. PyRoki's
address is a constant of the episode runner of framework 0.46.1 (`http://127.0.0.1:8116`); when
`FRIDAY_PYROKI_URL` is set to another address, `deploy/friday dev` starts the runner through
`deploy/lib/dev_entry.py`, which sets that one name and nothing else. The batch scripts a learning
cycle's driver writes test the three default ports on `127.0.0.1`; that is a known limit of 0.46.1.

## CPU acceptance

```bash
deploy/friday accept-cpu                 # the framework's tree, and the reference on its frozen tree
deploy/friday accept-cpu --with-pyroki   # the same, and: start PyRoki, one real IK request, stop it
```

It needs no GPU, no model and no running service. It is the acceptance of a checkout, and the first
thing to run after a change to the harness. One invocation checks two things, each on the tree of its
own version, and ends with the version and the result of each:

```
=== results
framework <version>: PASS
    tree          <FRIDAY_FRAMEWORK_TREE>
    fingerprint   <hash> (the one registered for this version)
    doctor        <n> passed, 0 failed, 0 notes
    suite         <n> passed, 1 skipped in <seconds>
reference <version>: PASS
    tree          <FRIDAY_FROZEN_TREES>/framework-<version>
    fingerprint   <hash>
    plan, bundle  17 of 17 comparisons with what was recorded hold; bundle hash <hash>
=== CPU acceptance PASSED at <time>
```

**The framework** is the tree `FRIDAY_FRAMEWORK_TREE` names (the checkout's own `friday_agent` by default):

1. `doctor`: the checkout of ASPIRE, the four environments package by package, the entry points
   of the three services, the hash of ASPIRE's code, the weights, bubblewrap, and the framework's
   tree against the fingerprint registered for the version it says it is. A tree that was edited
   since its version was frozen fails, and so does a version no fingerprint is registered for (the
   working tree while a new version is being developed: the row fails until the version is frozen).
   `--must-not-contain PATH` also fails when anything of the installation resolves to that path
   (used at UIC to show independence of the checkout round 40 ran on).
2. `suite`: `python -m pytest -q` in the tree, in a cleared environment with the libero
   environment's interpreter. Framework 0.54.0 changes what the session that prepares a task starts from, behind two terms a
   registration names. The unit tests were run for it (`tests/unit`: 5300 passed, 1 skipped), `accept-campaign --part start`
   walks both terms through the entry point, `accept-loop` walks version 11 of the Actor's harness, and `accept-campaign --part
   skills` walks a campaign of version 10; the contract tests and the other parts of `accept-campaign` were not run again.
   Framework 0.53.0 changes what a Curator hands over and is given, behind a term a registration
   names, and one reading of a program for every cycle; the suite was not run again for it (the same instruction of the user,
   quoted below): the tests of the changed paths pass (`tests/unit/test_skill_account.py`, `test_shared_calls.py`,
   `test_library.py`, `test_cycle_four.py`, `test_kept_back.py`, `test_cycle_five_host.py`, `test_cycle_five.py`,
   `test_sequence.py`, `test_learning_cycle.py`, `test_cycle_host.py`, `test_consolidation.py`, `test_function_entries.py`,
   `test_neutral_materials.py`, `test_question_history.py`: 322 passed), `accept-campaign --part skills` walks the term through
   the entry point, and `accept-loop` and `accept-campaign --part keeping` walk a cycle with and without it.
   Framework 0.52.0 changes what a Proposer is given and how a scene is realised, behind a term a
   registration names, and the suite was not run again for it (the same instruction of the user, quoted next): the tests of the
   changed paths pass (`tests/unit/test_question_history.py`, `test_cycle_five.py`, `test_cycle_five_host.py`,
   `test_learning_cycle.py`, `test_sequence.py`, `test_cycle_host.py`: 197 passed), and `accept-loop` walks the term through the
   entry point. Framework 0.51.1 changes the role launcher only, and the suite was not run again for it (the user,
   2026-12-11: "Exercise the changed paths through their normal entry points and reuse prior acceptance evidence for unchanged
   behavior. A full-suite rerun is unnecessary."): the tests of the launcher and of the rehearsal that calls its probe
   (`tests/unit/test_roles.py`, `tests/unit/test_rehearsal.py`) pass. Framework 0.51.0: 5388 passed (with the model client on the path of the settings, so none skipped). Framework 0.50.0: 5375 passed, 1 skipped. Framework 0.49.0: 5369 passed, 1 skipped. Framework 0.48.0: 5355 passed, 1 skipped. Framework 0.47.0: 5318 passed,
   1 skipped. Framework 0.46.1: 5292 passed, 1 skipped. The skipped test needs the model client (`claude`) on the path and passes
   when `FRIDAY_EXTRA_PATH` names its directory. One more test is skipped when ASPIRE is not at
   its default place beside the clone: `tests/unit/test_release.py` compares the framework's copy
   of the arm with cuRobo's files at `../ASPIRE-v1`. The doctor makes that comparison wherever
   ASPIRE is.

**The reference** is checked on the frozen tree of the version it was frozen under, whatever
`FRIDAY_FRAMEWORK_TREE` names:

3. `reference plan`: the plan of the known episode and the hash of the bundle it would run under,
   against what UIC recorded. Equal hashes mean this frozen tree, this ASPIRE and these
   environments would run the same program, library, monitor, tools and code. The reference names
   its version (`reference.json`, `identity.framework_version`: 0.46.1), and the tree is
   `$FRIDAY_FROZEN_TREES/framework-<that version>`. This part is not skipped: when no reference is
   unpacked, or the frozen tree is not on the machine, it is reported as `NOT RUN` and the
   acceptance fails.

The log of an acceptance is kept in `$FRIDAY_STATE_DIR/acceptance/`. The same suite alone:
`deploy/friday suite` (pytest arguments are passed on, e.g.
`deploy/friday suite tests/unit/test_learning_cycle.py -q`).

## The reference episode

One known episode of round 40 is kept as a reference for a migrated installation: its frozen
program, the library it ran with, its start, and what the host recorded of the run at UIC. The
inputs and the recorded results are host-side records and are not in Git; they are one file,
`friday-reference-<name>.tar.gz`, with its SHA-256 beside it (how to get it is in the hand-over
note, `deploy/HANDOFF.md`).

```bash
deploy/friday reference unpack /path/to/friday-reference-<name>.tar.gz
ls ~/friday-runs/run-trees/framework-0.46.1  # the frozen tree the reference runs from (see below)
deploy/friday reference plan                 # CPU: the bundle hash and the identity against the reference
deploy/friday start && deploy/friday check   # the three services
deploy/friday reference run                  # GPU: runs it, scores it, compares it; prints the new run ID
```

`unpack` checks the archive and every file in it, and makes a run root of the reference's own
under `$FRIDAY_REFERENCE_DIR` (default `$FRIDAY_STATE_DIR/reference`), with a new, empty ledger of
its own: the reference run is no run of a campaign and touches no campaign's records.

`plan`, `run`, `score` and `compare` run the framework from the frozen copy of the version the
reference was frozen under (0.46.1: `$FRIDAY_FROZEN_TREES/framework-0.46.1`, by default
`~/friday-runs/run-trees/framework-0.46.1`), not from `FRIDAY_FRAMEWORK_TREE`: the reference's
bundle, and the evaluator of round 40 that scores it, stay those of 0.46.1 while the checkout's own
tree moves on. Each refuses when that copy is not on the machine ("Framework versions and frozen
bundles" says how to make it). `plan` writes one file of the run root again, with the bytes it had
(`host_only/dev/<session>/assembled/reuse_record.json`); the unpacked `bundle/` is never written.
The motion service is started by `deploy/friday start` from `FRIDAY_FRAMEWORK_TREE`: to run the
reference with the service of its own version too, start it with
`FRIDAY_FRAMEWORK_TREE=~/friday-runs/run-trees/framework-0.46.1 deploy/friday start motion`.
`reference run` from the frozen copy beside a newer working tree has not been exercised on a GPU
(the run of the migration was made while the checkout's tree was 0.46.1 itself).
`run` is `friday_agent.development episode --session S --plan P --cases C --case X --name NAME
--ordering guided --record-shared-calls --launch`, the command of every run of round 40, with the
values of the reference; then the registered scoring (`friday_agent.handling` with evaluation
version 8 and the registered reference of version 4, and `friday_agent.completion_score`); then
`reference compare NAME`.

What is compared: that the run is valid, the task outcome (the benchmark's goal at the end), and
the two quality answers by the framework's own rule (`friday_agent.quality_feedback.readings`):
principle 1, the stable end state the goal requires; principle 2, control of what is handled and
protection of the surroundings throughout. The sensitivity reading, whether the program declared
the task done, the number of steps and the calls of each service are printed beside them. The
result is also written to `reference_compare.json` in the run's host-side folder. The evaluator
and both quality rules are those of round 40; nothing here changes them.

A simulated episode is not bit-reproducible across machines (other GPU, other driver, other
timing), so the number of steps may differ; the outcome and the two answers are what is compared.
If they differ, look first at `deploy/friday doctor --gpu`, the services' logs and the run's
`summary.json` (`identity`, `invalid_reasons`, `protocol.provider_calls`) on this same commit.

## Driver-specific setup

- **Warp (the motion service).** cuRobo runs its kernels through Warp. The newest Warp (1.19.0 was
  what ASPIRE's unpinned bootstrap installed at UIC) is built for CUDA 13 and needs a driver of the
  R580 series; UIC has R535, so the motion service of round 40 imported Warp 1.12.1, a CUDA 12
  build, placed before the environment on the path. This deployment installs `warp-lang==1.12.1`
  into the cuRobo environment directly: the same Warp code as round 40, and it runs on R535 and on
  later drivers alike. Nothing has to be chosen per driver. (`FRIDAY_WARP_OVERLAY` exists only to
  describe the UIC arrangement for its existing environment.)
- **PyTorch.** 2.9.1 with the CUDA 12.8 runtime it bundles, in all GPU environments; it needs no
  system CUDA toolkit. It ran on driver R535.
- **Rendering.** `MUJOCO_GL=egl` with `MUJOCO_EGL_DEVICE_ID` set to the GPU index. The framework
  refuses an episode when the device is not named. A headless cloud image needs the driver's EGL
  library and its glvnd vendor file; `deploy/friday doctor --gpu` checks for the file.
- **No CUDA code is compiled when installing.** ASPIRE's hardware profile (`PIN_PROFILE`, `rtx4090`
  at UIC) is recorded in each environment's fingerprint and changes nothing that is installed in
  these four environments. Warp compiles its kernels for the GPU at first use.

## Framework versions and frozen bundles

The identity of a frozen bundle counts the hash of the framework's code (`versions.tree_hash` of
`friday_agent/src/friday_agent`) and of ASPIRE's. A bundle frozen under a version therefore runs only
on source that is that version byte for byte, whatever the working tree has become since.

`pins/pins.env` registers one fingerprint for each frozen version, and none is "the" version of the
deployment:

| Version | Commit | Fingerprint (`PIN_FRAMEWORK_CODE_HASH_<version>`) | What is frozen under it |
|---|---|---|---|
| 0.46.1 | `886f7f9` | `156707ac87d0542ae83973edceb0fce84be90971a13944491ed6b33ea27a195a` | round 40; the reference episode |
| 0.47.0 | `d02c52f` | `7475f98195fd34082de20c2e5f5271d4adaf72f83033d313007023e44ddd4dac` | nothing yet (2026-12-09) |
| 0.48.0 | `1ac9701` | `67cc3a61e9d3b3c725d3ae2e66a4f55c160e442fe3e2861eb26c24edff710779` | nothing yet; accepted by the user as the baseline that passed on GCP, and kept as a frozen copy (2026-12-10) |
| 0.49.0 | `7d05446` | `f14a2499a0ca62f138bd6ae9b4c0cb6bfb5af8daba72b8429a480bd2067ee058` | nothing yet; accepted by the user and kept as a frozen copy (2026-12-10) |
| 0.50.0 | `fa21e70` | `d3a41e4de0692f7a24a4e35cead51c60089a8ae74b56c25ff21c2cdbf2b851c2` | the first task of the five-task campaign `libero90-5-tasks` of Round 41 on GCP, which was closed after that task (2026-12-10; `CAMPAIGN.md`, "What a round froze is carried forward, and a refused hand-over is corrected") |
| 0.51.0 | `1a30ec0` | `57ea22fd7725956430fc6ab09a5691bf7f1e05f188e5d477846e4ab6407bf524` | the three-task campaign `libero90-3-tasks` of Round 41 on GCP, run to its close (2026-12-10/11); its baseline is the tag `gcp-round-1-harness` (`operator/gcp-round-1/`) |
| 0.51.1 | `3a6ee7f` | `59447d74c2d75eadc2636fef39a3d7abe2ada221ad1d42ce541833babcc53dca` | nothing yet (2026-12-11); operational: the role launcher takes what the client leaves beside a transcript |
| 0.52.0 | `0881164` | `e563b2a9d3abeb8bb959b004e6ed530f276483d70e9bc986751304faca22b648` | nothing yet (2026-12-11); `proposer_harness: 2`: the history of the questions, placements by outline, a change during an episode. It waits for the user's review; no frozen copy is made before it |
| 0.53.0 | `7338a61` | `b48a7a58236a2b9d49906727b1d6233d7e20cf89d43e08adc5072109fe21defa` | nothing yet (2026-12-11); `whole_skills: true`: skills of two tasks compared part by part, one account of what a round verified; and, for every cycle, a text that spells a name is no use of it. It waits for the user's review; no frozen copy is made before it |
| 0.54.0 | the commit that registers it | `e0881d1543ffb06eda24df2b1b02d6ed8fb3571e400902bc42d143462b86ad1f` | nothing yet (2026-12-11); `actor_harness: 11`: a draft of the four files in the `/work/out` of the session that prepares a task; `actor_starter: 1`: the operator's starter beside the library, recorded apart from it (no function of it has run on the simulator). It waits for the user's review; no frozen copy is made before it |
| 0.55.0 | the commit that registers it | `694918ab01c6c93d35257e3a2c7f28edf2dc7f829bf54c46322df1e8cb5d3cf8` | the three-arm experiment of 2026-12-12 (`deploy/operator/exp5`): pools `libero_10`, `libero_goal` and their union (`libero_10+libero_goal`, task number = 1000 x the suite's place + the benchmark's id); `task_list` (a listed sequence with its first task, `count_by: task_ids`); a campaign's own session directory beside a shared login (`login-directory`); SafeLIBERO plans (`ssp|sob|sgo|slo-<i|ii>-NN`) for the check of a frozen bundle. A read-only copy is made for each arm from the commit |
| 0.56.0 | the commit that registers it | `5fe426543f61e852613f324ca0c21299f76ee7483dddccd3a517d65a02b2b175` | no campaign yet (2026-12-14); `evidence_across_tasks: true`: a Curator's decision about a skill of a task's own is open again on what another task's own skill showed since, whatever it is called, and `local_skills.md` sets the skills of every task side by side (the host names no pair, no candidate and no conclusion); `campaign addendum write "WHAT" --term evidence_across_tasks` gives the term to a sequence that is open; `campaign step reuse_account DIR` writes the account of reuse (component reuse, direct planner reuse, effect and quality) outside every workspace. It was walked on a copy of one arm's archive at an earlier checkpoint, at another path; a read-only copy is made from the commit when the user has it committed |
| 0.57.0 | the commit that registers it | `c4ac2ad19963b39e852792d20a6645487b83132bcdfdb1389ecec30c396ddabc` | no campaign yet (2026-12-14); `selective_review: true`, which goes with `evidence_across_tasks: true`: which earlier decisions a Curator looks at again is its own choice, by a fixed rule. It answers for the skills that await a decision as before, is given what is new once (`local_skills.md`), the earlier decisions with their reasons as an archive to search (`decisions/`) and what it has left while it runs (`balance.md`), and hands over the questions it raised and the looks it took (`reconsideration`); a decision no completed look names stands as it was (the host compares no two skills and names no pair and no candidate); `campaign addendum write "WHAT" --term evidence_across_tasks --term selective_review` gives both terms to a sequence that is open. It was walked on a copy of one arm's archive at an earlier checkpoint, at another path; a read-only copy is made from the commit when the user has it committed |
| 0.58.0 | the commit that registers it | `5d9e5215d678efde706ee94f5119bd05dbcdaa26d3e3136c637121f623dfd0e5` | no campaign yet (2026-12-14); three switches a sequence carries to every cycle: `function_scopes: true` (of 0.42.3, which no campaign could set), `shared_already: true` (goes with `whole_skills: true`: a comparison that decides `smaller_part` may name a component the library holds, for which nothing is put forward and the host records what its record of calls shows), `look_evidence: true` (goes with `selective_review: true` and `function_scopes: true`: a look settles a question on what it read of every skill the question concerns, a question no look settled is kept for a later session, the index names the conditions a declaration states); `campaign addendum write "WHAT" --term function_scopes --term shared_already --term look_evidence` gives them to a sequence that is open, and `--limits FILE` raises what a session may use and how many a task may open for the tasks registered after it; `campaign forecast` reads what a campaign used against those numbers (deploy/CAMPAIGN.md, "The forecast, and what can be raised"). CPU acceptance: `accept-campaign --part evidence` |
| 0.59.0 | the commit that registers it | `0ca33747fbdf960518239da4e5383b05cb788e6b3cee4b79d3389d44324b8135` | no campaign yet (2026-12-14); a host names a grasp-proposal service (`FRIDAY_GRASP_URL`) and every episode is given its provider of `generate_grasps`, is refused while it is silent and records every call; `campaign register` holds the experiment's `tools_unavailable_on_this_host` to that setting. A host that names none runs as under 0.58.0 |
| 0.59.1 | the commit that registers it | `291495a0686f044729c4c43bbd3c5062da743ec2769e484ac5a51318d17b161d` | the sequential campaign `friday-90` of 2026-12-14 (`deploy/operator/friday90`) from 2026-12-15 on: it was registered under 0.59.0, whose frozen copy stays beside this one because the arms frozen under 0.59.0 run from it. Operational: a run of the recheck of a revised candidate is launched as the run it rechecks was (a development episode of the frozen arm from a development case, the launcher's check from a validation or spare case); a recheck planned before is given that form when its batch is written again, and its first script is kept |
| 0.59.2 | the commit that registers it | `3394a56ef505b2fa857082517ec5c64d81e656035dd39560d2f4fa356bd3ff35` | the two sequential campaigns (`friday-90` of 2026-12-14 and the second, independent one of 2026-12-15), at the user's word of 2026-12-18: each goes on under it from a boundary between two of its tasks, the first between its tasks 16 and 17 (2026-12-18 05:22 UTC), the second from its pause after 15 tasks, and the frozen copies of 0.59.0 and 0.59.1 stay beside it (`CAMPAIGN.md`, "When a campaign goes on under a later version" and "Going back to an earlier version"; `operator/framework-switch/README.md` has the record). It changes how long the steps of the host take and nothing else: a file of a skill package is read and parsed once a process, one reading of the catalog of the cases answers one question about the eligible starts, the public record of a run is read once for all the functions asked about, and a step writes what it wrote under 0.59.1. `FRIDAY_READ_ONCE` is no setting of a campaign: `deploy/friday` gives a step the settings it names in an environment it clears first (`lib/common.sh`, `FRIDAY_SETTINGS`; `lib/campaign.sh`, `campaign_env`), and this name is not among them, so no step of a campaign is given it. It serves a test or a replay that starts a step itself, and it governs what a process keeps between two readings (`=0` reads that anew, `=check` reads it anew beside what is kept and stops at a difference), not the one reading of the catalog for one question nor the name of a file below a workspace that is made once. A campaign is taken back by the frozen copy of the earlier version, not by this switch |
| 0.59.3 | the commit that registers it | `61871fd462eae4ff392ce9152789c67004fdcc3eecb83388f36d9b9050123d31` | the two sequential campaigns (`friday-90` of 2026-12-14 and the second, independent one of 2026-12-15), at the user's word of 2026-12-18, one after the other: the first goes on under it from a boundary between two of its tasks, and the second stays under what it runs until the first has shown under it, with its own episodes and preparations, what the replays showed, and then goes on under it from a boundary of its own; the frozen copies of 0.59.0, 0.59.1 and 0.59.2 stay beside it (`CAMPAIGN.md`, "When a campaign goes on under a later version" and "Going back to an earlier version"; `operator/framework-switch/README-0.59.3.md` has what was checked before, and the record). It changes how long an episode takes to record and how long the host takes to prepare a workspace, and nothing else: the large arrays of one row of a record are compressed by at most four threads of the writer and the archive is written entry by entry as before; the files of a workspace are looked into for the texts it may not hold by at most eight threads, and the closing of the workspace reads every file again for its digest, as it did; the digests and the timelines of the runs on record are made by at most eight processes that live only as long as the preparation. A record, a workspace and the record of a hand-over are byte for byte what 0.59.2 writes from the same input. `FRIDAY_RECORD_WORKERS` and `FRIDAY_HOST_WORKERS` (`=0`: the code of 0.59.2) are no settings of a campaign, for the reason given for `FRIDAY_READ_ONCE`; they serve a test or a replay that starts a process itself |

`deploy/friday doctor` judges the tree it is given (`FRIDAY_FRAMEWORK_TREE`) against the fingerprint
of the version that tree says it is, and prints the version and the hash it found:

- `PASS ... a registered frozen version`: the code is that version byte for byte;
- `FAIL ... an edited tree`: the version is registered and the code differs from its fingerprint;
- `FAIL ... an unregistered version`: no fingerprint of that version is registered.

So the doctor says the same of the frozen copies of 0.46.1 and 0.48.0 to 0.51.0 and of the tree of 0.55.0, and a working
tree that is being changed fails that one row until its version is frozen.

Each frozen version is kept as a read-only copy made from its commit, `framework-<version>` in
`$FRIDAY_FROZEN_TREES` (default `~/friday-runs/run-trees`). The copy of 0.46.1 is what every
`reference` command runs from:

```bash
mkdir -p ~/friday-runs/run-trees/framework-0.46.1
git archive 886f7f9 friday_agent | tar -x -C ~/friday-runs/run-trees/framework-0.46.1 --strip-components=1
chmod -R a-w ~/friday-runs/run-trees/framework-0.46.1
FRIDAY_FRAMEWORK_TREE=~/friday-runs/run-trees/framework-0.46.1 deploy/friday doctor   # 0.46.1, registered
```

To freeze a new version: finish the change (the version's paragraph in `__init__.py`, the tests);
run `deploy/friday doctor`, whose failing row prints the fingerprint of the tree; add the line
`PIN_FRAMEWORK_CODE_HASH_<version>=<that fingerprint>` to `pins/pins.env` (a line is never changed
afterwards); run `deploy/friday accept-cpu`; commit; make the copy from that commit as above; and
run the doctor on the copy, which has to print the fingerprint that passed the acceptance. The
fingerprint counts only `friday_agent/src/friday_agent`, so the line can be in the commit that
freezes the version.

On GCP the copy of 0.48.0 was made that way from `1ac9701` on 2026-12-10, once the user had accepted
that version: `framework-0.48.0`, every file identical to the commit's, read-only, with the fingerprint
of the table. The copy of 0.49.0 was made the same way from `7d05446` on 2026-12-10, once the user had accepted
it: `framework-0.49.0`, 1263 files, each identical to the commit's, none writable, with the fingerprint of the
table (the doctor on the copy: 49 passed, 0 failed). The copy of 0.50.0 was made from `fa21e70`, the commit that
registers it, after the CPU acceptance had passed at that commit, as the user asked in the same word that asked for
the version (`PROJECT.md` D127): `framework-0.50.0`, 1265 files, each identical to the commit's, none writable (the
doctor on the copy: 49 passed, 0 failed). The copy of 0.51.0 is made from the commit that registers it, after the
checks the user asked for with the version have passed on that source (`PROJECT.md` D128): the full suite once, the
affected part of the campaign acceptance, and the replay of the interrupted task's records through `campaign do`.

`FRIDAY_FRAMEWORK_TREE` names the tree a command other than `reference` runs from.

## Running the framework

```bash
deploy/friday py friday_agent.cycle_host --help          # any module, CPU, the episode's environment
deploy/friday dev status --plan l90-34                   # friday_agent.development with the run root,
                                                         # configuration directory and ledger of the settings
```

`dev` is what the operator's `dev.sh` was at UIC (the rendering environment and the three paths);
`py` is its `py.sh`/`step.sh` environment. `FRIDAY_RUN_ROOT` and `FRIDAY_LEDGER` have no default
(since 2026-12-09; until then the default was the run root and the ledger of the campaign of rounds
1 to 40 at UIC, which `deploy/config.uic.env` now names): `dev` asks for them.

## The learning loop

The loop of the three roles over a sequence of tasks, from an empty shared library, is run through
`deploy/friday campaign` (since 2026-12-09). **[CAMPAIGN.md](CAMPAIGN.md) is its guide**: what the
operator supplies, how a campaign's run state is made from nothing, the registration of an
experiment, the steps one at a time, a relative scene request, what the frozen framework fixes, and
the CPU acceptance of all of it:

```bash
deploy/friday campaign help
deploy/friday accept-loop --fixture <the fixture folder>     # CPU; stand-ins for the model, the simulator's runs and the looks
deploy/friday accept-campaign --fixture <the fixture folder> # CPU, the same stand-ins: 18 tasks on one library, the close, the limits, the counting rule, task 26 to 27, keeping the library
```

The host-side tools a campaign is driven with are versioned in `deploy/host/`. Until round 40 they
were scripts written for each round on the operator's machine. Role sessions need the model client
(`claude`) on `FRIDAY_EXTRA_PATH`, a login in `FRIDAY_CLAUDE_CONFIG_DIR` and `bwrap`; `doctor` says
whether the first and the last are found, as notes. Neither is needed for the CPU acceptances.

## What is not in Git

| What | Where it comes from |
|---|---|
| The weights of SAM3 | Hugging Face (gated), or a copy of the cache folder; see above |
| The reference episode (`friday-reference-*.tar.gz`) | the host that ran round 40; see `deploy/HANDOFF.md` |
| Run roots, ledgers, sealed outcomes, raw trajectories | the host that ran them; they are never committed |
| A campaign's directory (`FRIDAY_CAMPAIGN_DIR`): run root, ledger, launchers, logs | made by `deploy/friday campaign init`, outside the repository |
| The evaluator's two host-side files | the unpacked reference, the fixture, or the run root of round 40; `CAMPAIGN.md` |
| The fixture of `accept-loop` (`friday-loop-fixture-*`) | made from a run root by `deploy/checks/make_loop_fixture.py`; it holds host-side records |
| The model client's login (`FRIDAY_CLAUDE_CONFIG_DIR`) | the operator; never read by these tools |
| `deploy/config.env` | written per machine from `config.example.env` |

## Files

```
deploy/friday                  the entry point
deploy/config.example.env      every setting, with its default
deploy/config.uic.env          the settings that describe the installation round 40 ran on at UIC
deploy/config.gcp.env          the settings the first GCP campaign (libero90-3-tasks) ran with, kept as a record
deploy/lib/                    common.sh (settings), install.sh, services.sh, campaign.sh, dev_entry.py
deploy/host/                   the host's tools of a campaign: places.py, campaign_init.py, register.py, sheet.py,
                               look.py, operate.py, addendum.py, scene_world_pool.py (the simulator's adapter)
deploy/campaign.example.yaml   the configuration of an experiment, to fill in
deploy/checks/                 doctor.py, check_sam3.py, check_pyroki.py, check_motion.py,
                               reference_bundle.py, reference_compare.py,
                               accept_loop.py, accept_campaign.py, standin.py, make_loop_fixture.py (the CPU acceptances
                               of the loop and of a campaign of its own)
deploy/operator/gcp-round-1/   the operator's own tools of the first GCP campaign, as they were used (baseline
                               gcp-round-1-harness): its driver, its read-only checks, the check of the baseline
deploy/operator/framework-switch/
                               the tools the campaigns of 2026-12-14 and 2026-12-15 were taken to framework 0.59.2 with, as
                               they were used: the change of a campaign's frozen framework at a boundary, the rehearsal of
                               the way back, the fast-forward of a checkout that campaigns run from, and the record
deploy/CAMPAIGN.md             the guide to the learning loop
deploy/pins/                   pins.env, freeze-{libero,sam3,pyroki,curobo}.txt
deploy/HANDOFF.md              the hand-over from UIC to GCP (2026-12-09)
```
