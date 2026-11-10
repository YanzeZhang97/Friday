# ASPIRE-v1 local patches and overrides

`../ASPIRE-v1` is a clone of NVlabs/ASPIRE v1.0 (HEAD fa00f0e, 2026-10-15). It is kept as upstream
wrote it. This folder records the two things that had to differ on this machine, so the environments
can be rebuilt from a fresh clone.

| File | What it is | How it is applied |
|---|---|---|
| `0001-libero-adapter-saved-init-states-truthiness.patch` | One-line fix in `src/cap_harness/libero/adapter.py`. Upstream tests `not init_states` on a NumPy array, which raises, so every reset in the default `saved` init-state mode failed. | `git -C ../ASPIRE-v1 apply <this file>`. It is the only modified file in that checkout. |
| `0002-behavior-bootstrap-uv-overrides.txt` | uv overrides for `scripts/bootstrap_behavior.sh` (BEHAVIOR-1K on Isaac Sim 5.1). | Exported as `UV_OVERRIDE` while the bootstrap runs. No ASPIRE-v1 file is edited. |

## BEHAVIOR-1K runtime: how it was built (2026-11-10)

ASPIRE-v1's own script, run from the ASPIRE-v1 root:

```bash
cd ../ASPIRE-v1
env -u PYTHONPATH -u LD_LIBRARY_PATH -u VIRTUAL_ENV -u CONDA_PREFIX -u OMNI_KIT_ACCEPT_EULA \
  CAP_HARNESS_PROFILE=rtx4090 CAP_HARNESS_CUDA_HOME=/usr/local/cuda-12.8 \
  CAP_HARNESS_BEHAVIOR_CACHE="$HOME/.cache/uv-cache-behavior-sm89" \
  TMPDIR="$HOME/.cache/behavior-bootstrap-tmp" MAX_JOBS=16 \
  UV_OVERRIDE="$(realpath ../Friday/docs/aspire-v1-patches/0002-behavior-bootstrap-uv-overrides.txt)" \
  bash scripts/bootstrap_behavior.sh --accept-dataset-tos --gpu-id 1 </dev/null
```

- The login shell on this machine exports ROS's `PYTHONPATH` and `LD_LIBRARY_PATH` and a conda
  prefix. They must be unset, or the environment picks up foreign packages.
- `TMPDIR` must have room for the 31 GB asset archive. The directory must exist before the run.
- `--accept-dataset-tos` accepts the BEHAVIOR Data Bundle terms and installs the decryption key. The
  user accepted the terms on 2026-11-09. Never pass the flag on anyone else's behalf.
- The script never starts Isaac Sim. It installs the wheels, imports the packages and downloads the
  data. Its last lines print the activation commands.

### Result (2026-11-10)

The run above ended at 00:10 CST with exit 0 ("datasets present under ...", "BEHAVIOR bootstrap
complete."). It was the third attempt. The first two failed for reasons 1 and 2 of the next section.

- Environment: `../ASPIRE-v1/.venv-behavior`, 19 GB. Python 3.11.15, torch 2.7.0+cu128,
  Isaac Sim 5.1.0.0, OmniGibson 3.9.2, cuRobo compiled for sm_89.
- Data: `~/behavior-data`, 37 GB, mode 700. Robot assets 3.8.2, BEHAVIOR-1K assets 3.9.0, the 2026
  challenge task instances and the decryption key (mode 600).
- ASPIRE-v1's doctor without a simulator reset passes all twelve checks:

  ```bash
  cd ../ASPIRE-v1
  env -u PYTHONPATH -u LD_LIBRARY_PATH -u CONDA_PREFIX -u OMNI_KIT_ACCEPT_EULA \
    VIRTUAL_ENV="$PWD/.venv-behavior" PATH="$PWD/.venv-behavior/bin:$PATH" \
    OMNIGIBSON_DATA_PATH="$HOME/behavior-data" OMNIGIBSON_APPDATA_PATH="$PWD/.behavior-appdata" \
    OMNIGIBSON_HEADLESS=1 OMNIGIBSON_GPU_ID=1 \
    cap-harness doctor --environment-root .venv-behavior --expected-environment-name .venv-behavior \
      --runtime behavior --skip-services --output validation-artifacts/behavior/doctor_static.json
  ```

- **Not done: Isaac Sim has never been started here, so no task has been reset.** A launch needs
  about 12 GB of VRAM and 16 GB of RAM (ASPIRE-v1 `docs/behavior.md`). On 2026-11-10 neither GPU had
  that much free (5.6 GB and 3.8 GB). Adding `--reset --reset-embodiment behavior --reset-suite
  turning_on_radio` to the doctor command starts Isaac Sim. The first start also accepts NVIDIA's
  licence in the user's name (see the last section), so it waits for the user's word.

### Why the overrides are needed

ASPIRE v1.0 locks BEHAVIOR-1K at b197991 (OmniGibson 3.9.2, 2026-08-24). Two dependencies of that
release moved after it was cut (items 1 and 3 below), and the fix for the first one has a side effect
that needs its own correction (item 2). A fresh install fails unless all three are handled:

1. **lerobot.** OmniGibson 3.9.2 depends on the moving branch `wensi-ai/lerobot@release/b1k`. On
   2026-10-29 the branch was moved onto lerobot 0.6.2, which needs Python 3.12 or newer. Isaac Sim 5.1
   wheels exist for Python 3.11 only, so uv finds no solution. The override pins the commit that
   upstream BEHAVIOR-1K v3.9.4 pins (436812b, lerobot 0.5.2).
2. **PyAV.** A uv override replaces every requirement on a package, including the `lerobot[av-dep]`
   that lerobot's own `dataset` extra refers to. With `lerobot[dataset]` alone PyAV was not installed
   and `import omnigibson` failed on `import av`. The override therefore names `av-dep` itself.
3. **pyarrow.** pyarrow 26 (2026-10-09) needs NumPy 2. Isaac Sim 5.1 pins NumPy 1.26, so
   `import pyarrow` and `import datasets` raised ImportError. Upstream pinned `pyarrow<26` on
   2026-10-15. The override does the same.

### Known differences that were left alone

- `warp-lang` resolves to 1.12.1, inside OmniGibson 3.9.2's own range (`<1.13`). Upstream v3.9.4 pins
  1.12.0. No failure was seen, so nothing was changed.
- `uv pip check` reports ten conflicts in `.venv-behavior` (no `opencv-python`, NumPy 1.26.4 against
  Isaac's 1.26.0, and similar). They come from ASPIRE-v1's own `[tool.uv] override-dependencies` in
  its `pyproject.toml`, which apply together with the file in this folder.

### Licence terms that bind how the result is used

- **BEHAVIOR Data Bundle** (accepted by the user, 2026-11-09): non-commercial academic research only;
  the encrypted assets are used only inside OmniGibson; no extraction and no reverse engineering; the
  key and the data are never redistributed. In this project that means `~/behavior-data` stays
  outside every repository, and neither the key nor any asset file is copied into git, run artifacts
  or agent-visible directories. The text of the terms is `print_user_agreement` in ASPIRE-v1's
  `third_party/BEHAVIOR-1K/OmniGibson/omnigibson/utils/asset_utils.py`.
- **NVIDIA Isaac Sim / Omniverse Kit** (proprietary): Isaac Sim asks for its licence agreement the
  first time it starts. OmniGibson answers on the user's behalf by setting `OMNI_KIT_ACCEPT_EULA=YES`
  at launch (`omnigibson/simulator.py`). The agreement Isaac Sim names is the NVIDIA Omniverse
  License Agreement
  (https://docs.omniverse.nvidia.com/platform/latest/common/NVIDIA_Omniverse_License_Agreement.html).
  As of 2026-11-10 Isaac Sim has never been started here. The first start is the user's decision.

## Addition, 2026-11-10 01:13 CST: Isaac Sim starts; one Kit setting is needed on this host

This addition replaces three statements above, which stay as they were written at 00:13 CST: "the
two things that had to differ" in the first paragraph (there is now a third file, in the row below),
the item "Not done: Isaac Sim has never been started here" under "Result", and the last two sentences
of the licence section. Later on 2026-11-10 the user ordered the launch test ("停掉Molmo，然后测试启动").
The Molmo server on GPU 0 was stopped at 00:40 CST to free the memory, and the Isaac Sim 5.1 of
`.venv-behavior` was then started three times on GPU 0, one process at a time. Molmo has not been
restarted. When to restart it is the user's decision (`pilot/serve_molmo.sh start`); with Molmo's
27 GB back on GPU 0, that card cannot hold Isaac Sim as well.

| File | What it is | How it is applied |
|---|---|---|
| `0003-behavior-kit-args-launcher.py` | A launcher that runs `cap-harness` with extra Kit command-line settings taken from the environment variable `CAP_KIT_EXTRA_ARGS`. On this host it carries the one setting that switches off Kit's driver-version check. | Run in place of `cap-harness` (command below). No file of ASPIRE-v1 and no file of the environment is edited. |

### Outcome

| Start | Time (CST) | What ran | Outcome |
|---|---|---|---|
| 1 | 00:41:42 to 00:43:03 | The doctor command above plus `--reset --reset-embodiment behavior --reset-suite turning_on_radio --seed 1`, on GPU 0, as upstream ships it | **Failed.** 12 checks pass, 1 skipped, `single_reset` fails after 73 s: "simulation reset failed: ValueError: Observation space does not match returned observations!". Report: `validation-artifacts/behavior/doctor_reset.json`. |
| 2 | 00:52:06 to 00:56:22 | The same command with Kit's driver-version check switched off | **Passed.** 13 checks pass, 1 skipped (`services`, skipped on purpose). `single_reset`: "one simulation reset completed and closed cleanly", 245 s. This was the first start with the renderer, and it built the caches (see "What a start costs"). Report: `validation-artifacts/behavior/doctor_reset_drvchk_off.json`. |
| 3 | 01:00:44 to 01:06:24 | Upstream's structural plan `configs/validation/behavior-structural.yaml` (both registered tasks, `turning_on_radio` and `picking_up_trash`, seeds 1 to 3, no providers), driver check off. This goes beyond the minimal launch test. It was run because GPU 0 was free. | **Passed.** `summary.json` has `success` true: 6 of 6 rows passed, each with all eleven checks true (reset, observation schema, one movement step that changed the joint state, one hold step, finite rewards, control period, task language, clean close). The head and the two wrist cameras each returned a 128 x 128 colour image and depth image. 41 to 94 s per row. Directory: `validation-artifacts/behavior-structural-20261110T070044Z-drvchk-off`. |

All three paths are relative to `../ASPIRE-v1`. The reports are ignored by git there. The checkout
still differs from upstream only by patch `0001`.

### Cause of the first failure

The host driver is 535.309.01. Kit asks Vulkan for the driver version and receives 535.53, compares
it with its list of unsupported ranges, and refuses to start the RTX renderer. Lines from Kit's own
log of start 1 (`.behavior-appdata/local/logs/Kit/OmniGibson/3.9/kit_20261110_004148.log`):

```
Driver Version                            : 535.309.01
| Driver Version: 535.53.01     | Graphics API: Vulkan
[Error] [gpu.foundation.plugin] The currently installed NVIDIA graphics driver is unsupported or has known issues.
Installed driver: 535.53
The unsupported driver range: [0.0, 535.129)
[Error] [carb.scenerenderer-rtx.plugin] rtx driver verification failed.
[Warning] [omni.hydra.rtx] HydraEngine rtx failed creating scene renderer.
```

The first line is Kit's copy of `nvidia-smi`; the second is its table of Vulkan devices. Without the
RTX renderer no camera produces an image, and that is what the observation check reports. The logs
of starts 2 and 3 have the same two version lines and none of the error lines.

NVIDIA documents the misreading. "Technical Requirements" in the Omniverse documentation, section
"Known Issues and Limitations" (page marked "Last updated on Nov 09, 2026", read 2026-11-10,
https://docs.omniverse.nvidia.com/ov/latest/common/technical-requirements.html), has the row
"535.256+ on Vulkan": "Versions greater than 535.255 have their version reported incorrectly in
Vulkan, causing the driver to be misidentified as incompatible. A workaround is to disable the driver
verification check with the command-line argument" `--/rtx/verifyDriverVersion/enabled=false` (the
page prints the leading two hyphens as one dash). That 309 is read as 53 because 309 - 256 = 53 is
this folder's own arithmetic, not NVIDIA's wording.

What the workaround does not change: the same page lists only the R570, R580 and R595 driver branches
as validated for Linux and says "Newer drivers may function properly, but have not been fully tested
for stability and compatibility". Driver 535.309.01 is outside that list with or without the check.
Switching the check off removes a false rejection. It does not make this driver a validated one.

### How the setting is passed: `0003-behavior-kit-args-launcher.py`

OmniGibson clears the caller's arguments from `sys.argv` before it starts Isaac Sim
(`omnigibson/simulator.py`, `_launch_app`) and gives `SimulationApp` no extra arguments, so a Kit
setting cannot be put on the `cap-harness` command line. The launcher adds the arguments named in the
environment variable `CAP_KIT_EXTRA_ARGS` to Isaac Sim's default launch configuration
(`SimulationApp.DEFAULT_LAUNCHER_CONFIG["extra_args"]`) at the moment OmniGibson imports `isaacsim`,
and then runs `cap-harness` unchanged. The copy in this folder is byte-identical to the file used for
starts 2 and 3 (sha1 0c98f84ebc89046f2a1cef81f0787fd3ccbacf5c). The copy itself was checked without a
simulator: its import hook against a stand-in package, and `doctor --help` through it.

Start 2, written against this folder's copy:

```bash
cd ../ASPIRE-v1
env -i HOME="$HOME" USER="$USER" LOGNAME="$USER" SHELL=/bin/bash LANG=C.UTF-8 \
  PATH="$PWD/.venv-behavior/bin:/usr/local/bin:/usr/bin:/bin" VIRTUAL_ENV="$PWD/.venv-behavior" \
  OMNIGIBSON_DATA_PATH="$HOME/behavior-data" OMNIGIBSON_APPDATA_PATH="$PWD/.behavior-appdata" \
  OMNIGIBSON_HEADLESS=1 OMNIGIBSON_GPU_ID=0 CUDA_VISIBLE_DEVICES=0 \
  CAP_KIT_EXTRA_ARGS="--/rtx/verifyDriverVersion/enabled=false" \
  python -P ../Friday/docs/aspire-v1-patches/0003-behavior-kit-args-launcher.py doctor \
    --environment-root .venv-behavior --expected-environment-name .venv-behavior \
    --runtime behavior --skip-services \
    --reset --reset-embodiment behavior --reset-suite turning_on_radio --seed 1 \
    --output validation-artifacts/behavior/doctor_reset_drvchk_off.json
```

Start 3 replaced everything after the launcher's path with
`validate --plan configs/validation/behavior-structural.yaml --output-dir <directory>` and added
`PYTHONHASHSEED=0`, as upstream's `scripts/validate_behavior.sh structural` does.

- `env -i` starts from an empty environment. The login shell on this machine exports ROS, conda and
  an older Isaac Sim installation's variables.
- `-P` keeps the launcher's own folder off Python's import path.
- `OMNIGIBSON_GPU_ID` and `CUDA_VISIBLE_DEVICES` name the same card, as in upstream's script. GPU 1
  held another user's job during all three starts and was not used.
- How to tell that the setting arrived: the console prints
  `[kit-args launcher] extra Kit arguments: ['--/rtx/verifyDriverVersion/enabled=false']`; the Kit
  command line near the top of the Kit log contains the argument; the log has
  "UsdManager::initializeHydraEngineInstance - engine initialized" and no driver error.
- **Limit of the launcher.** It reaches only the process it starts. `cap-harness doctor`, a structural
  validation case and a direct `cap-harness run` are one process each and are covered.
  `cap-harness validate` runs each *program* case in a child process
  (`sys.executable -m cap_harness.cli run`, `src/cap_harness/validation/runner.py`), and that child
  would start Kit without the setting. `scripts/validate_behavior.sh pickup` is therefore not covered.

### What a start costs and leaves behind

- **GPU memory.** Peak on GPU 0, sampled about every 3 s: 0.6 GB in start 1 (the renderer never came
  up), 9.2 GB in start 2, 10.5 GB in start 3. Upstream's figure is about 12 GB. GPU 1 read 28,931 MiB
  in every sample of all three starts (another user's job and the SAM3 service).
- **RAM.** About 6 GB resident, sampled once during start 3. Upstream's figure is 16 GB.
- **Time.** From "Starting OmniGibson" to the first "Welcome to OmniGibson!": 142 s in start 2, 12 s
  in start 3, which reused the caches.
- **Disk.** `.behavior-appdata` (inside ASPIRE-v1, ignored by git) is 6.9 GB: a texture cache of
  6.8 GB and a shader cache of 0.2 GB. Start 2 wrote 6.3 GB of the texture cache and the shader
  cache. Start 3 added 0.5 GB of textures, all within the minute after the second task was first
  loaded, so a task that has not been loaded before adds to the cache. ASPIRE-v1 is 48 GB in total.
- **Exit code.** All three processes ended with code 139 (a segmentation fault while Kit shuts down)
  after their reports were complete. Upstream documents this (`docs/behavior.md`: read the outcome
  file, not the exit code). No core file was written (the scripts set the core size limit to 0), and
  OmniGibson's Kit file switches Kit's crash reporter off.
- **Logs.** Kit writes one log per start under `.behavior-appdata/local/logs/Kit/OmniGibson/3.9/`
  (2.4, 2.6 and 9.0 MB) and appends event logs under `~/.nvidia-omniverse/logs/`. That folder already
  existed in this account (last item).
- **Telemetry.** Kit starts NVIDIA's telemetry transmitter on every launch. Its log
  (`.behavior-appdata/local/logs/omni.telemetry.transmitter.log`, rewritten by each launch) said
  each time "consent was disabled for all categories - exiting", and the transmitter then shut down.
  Network traffic was not monitored.
- **Licence.** OmniGibson set `OMNI_KIT_ACCEPT_EULA=YES` in each of the three processes
  (`omnigibson/simulator.py`, `_launch_app`). The user ordered the launch test after being told that
  a start accepts NVIDIA's Omniverse licence in their name. No lasting record of the acceptance was
  written: Isaac Sim's own prompt would create a file `EULA_ACCEPTED` in its package folder, and no
  such file exists in `.venv-behavior`. Every later start sets the variable again in the same way.
- **An older Isaac Sim in this account.** `~/.nvidia-omniverse/logs/Kit/` holds logs of Isaac Sim 4.5
  dated 2025-10-24 to 2026-06-01, and the login shell still exports `ISAACSIM_PATH=~/isaacsim` (that
  folder no longer exists). This project neither installed nor started that version. "Never started"
  in the text above is about the Isaac Sim 5.1 in `.venv-behavior`.

### Left for the user to decide

1. How the Kit setting is carried from here on. (a) Keep the launcher: nothing in ASPIRE-v1 changes,
   child processes are not covered. (b) Add the setting to OmniGibson's Kit file
   (`third_party/BEHAVIOR-1K/OmniGibson/omnigibson/omnigibson_5_1_0.kit`, copied into Isaac Sim's
   application folder on every launch): it would cover child processes as well, and it would be a
   second local change in the ASPIRE-v1 checkout, inside a submodule. Not tried. (c) Move the host to
   a driver branch that NVIDIA lists (570, 580 or 595): the check passes without any setting. That is
   a machine-wide change for the machine's administrator, and it affects every user of both cards.
2. When Molmo is restarted. While it runs, Isaac Sim does not fit on GPU 0.

### Not tested

No perception service was used, no grasp was planned and no program ran on BEHAVIOR. The structural
plan checks that each task resets, steps and returns observations of the right shape. It says nothing
about whether a task can be solved. `scripts/validate_behavior.sh pickup` (the one program case) was
not run and is not covered by the launcher.

## Addition, 2026-11-10 02:19 CST: why the two shipped drawer examples fail here (read from the records, CPU only)

**Scope.** The user's ruling of 2026-11-09 left the two failing drawer examples to M0.5. This section
goes one step beyond that ruling: it reads the records that the failed runs of 2026-11-09 left under
`validation-artifacts/run-check/` and replays the arm's motion on the CPU. No GPU was used, no service
was called, no scene was rendered, nothing in ASPIRE-v1 was changed and no fix was applied. GPU memory
(27,139 and 28,931 MiB) and ASPIRE-v1's `git status` were identical before and after. The user is told
in the report of the same date.

**Who may read this section.** It is the operator's diagnosis. If repairing `open_middle_drawer.py` is
later used to try out the inherited actor workflow (the fallback of section 10.1 of
`docs/research/2026-11-09-friday-aspire-searchable-skills-plan.md`), this file, the `checks/` folder
and the entries in `PROJECT.md` and `docs/agents/agent-a.md` that repeat it must stay outside
everything the actor can read. Otherwise the trial measures nothing.

**Molmo.** The user ordered the Molmo server started again; it has run since 01:27 CST (GPU 0,
27,139 MiB). That settles item 2 of "Left for the user to decide" above. While it runs, Isaac Sim fits
on neither card.

### What failed

Runs of 2026-11-09 23:09 to 23:12 CST with the command line's default `--init-mode saved`:

| Example | Task | Seeds | Outcome | Steps used |
| --- | --- | --- | --- | --- |
| `open_middle_drawer.py` | `libero_goal_swap:0` | 1, 2, 3 | no task success; the program ended by itself | 180, 182, 184 |
| `put_bowl_in_bottom_drawer.py` | `libero_10_swap:3` | 1 | no task success; the episode ran out of steps | 990 |
| `close_microwave.py` | `libero_90:33` | 1, 2 | task success | 258, 247 |

### Middle drawer: the wrist turn is longer than one trajectory call can travel

The program first moves the gripper above the handle (line 62, succeeds in 37, 38 and 40 steps). Line
70 then asks for the same position with the gripper turned from pointing down to pointing forward:
`move_to_pose(Pose(..., forward, frame), tolerance=0.04, max_steps=400)`. That call returns
`timeout` ("final trajectory waypoint did not converge") in all three seeds. Line 76 returns on the
failure, and the program makes one attempt, so the run ends there.

The cause is a mismatch between how fast the trajectory asks the arm to move and how fast this
controller moves it:

1. **Planner.** Joint interpolation with at most 0.05 rad per waypoint and 0.05 s per waypoint, a
   nominal 1 rad/s. The turn becomes 24, 25 and 25 waypoints.
2. **Executor** (`src/cap_harness/libero/adapter.py`, constants at lines 32 and 33, loop at lines 810
   to 880). One control step per waypoint, then at most 119 more steps on the last waypoint until
   the largest joint error is 0.01 rad or less. The budget is the number of waypoints plus 119.
3. **Action rule** (`src/cap_harness/libero/codec.py`, line 150). Action = (target - current) x 20 Hz,
   clipped to [-1, 1].
4. **Controller** (robosuite `JOINT_POSITION`, `controllers/config/joint_position.json` and
   `controllers/joint_pos.py`). Each step sets the goal to the current joint angle plus at most
   0.05 rad, with kp 50 and critical damping (kd = 2 x sqrt(kp) = 14.1). A constant error of 0.05 rad
   gives a top speed of kp x 0.05 / kd = 0.177 rad/s. The speed measured in the replay is 0.157 to
   0.161 rad/s on joints 1 to 3 and 0.143 to 0.151 rad/s on joints 5 to 7.
5. **The program's limits never reach the executor** (`src/cap_harness/api.py`, `move_to_pose`, lines
   1305 to 1360). `max_steps` is compared only with the number of waypoints, and `tolerance` is
   checked only after the executor has returned without an error. `execute_trajectory` is called with
   the trajectory alone.

So the arm gets about 143 steps (7.2 s) at about 0.15 rad/s, which is about 1.0 to 1.1 rad of travel,
and the turn needs 1.18 to 1.25 rad on its longest joint. At the timeout the arm is still moving at
about 0.14 to 0.15 rad/s, and nothing is in its way.

| | Seed 1 | Seed 2 | Seed 3 |
| --- | --- | --- | --- |
| Waypoints of the turn | 24 | 25 | 25 |
| Step budget, equal to the steps recorded | 143 | 144 | 144 |
| Largest joint travel asked (rad) | 1.184 | 1.224 | 1.248 |
| Largest joint error at the timeout, recorded (rad) | 0.122 | 0.149 | 0.146 |
| The same in the CPU replay (rad) | 0.124 | 0.143 | 0.142 |
| Joint speeds at the timeout, recorded, joints 3 / 5 / 7 (rad/s) | +0.073 / -0.146 / +0.139 | +0.153 / -0.141 / +0.141 | +0.153 / -0.141 / +0.141 |
| Replay with the hold allowed to run on: steps until it converges | 163 | 166 | 166 |
| Longest travel that converges in one call, replay (rad) | 1.006 | 1.040 | 1.061 |
| Shortest travel tried that times out, replay (rad) | 1.066 | 1.102 | 1.124 |
| The same target asked again after the timeout, replay | converges in 20 steps | 22 steps | 22 steps |

The travel rows come from replaying the recorded move shortened to 0.70 to 1.00 of its length in
steps of 0.05: 0.85 converges and 0.90 times out in all three seeds. The turn is therefore 11 to
18 percent longer than one call can carry from that start.

**What the replay is.** robosuite's Panda with the same controller configuration, in robosuite's
`Lift` scene, driven by the adapter's action rule and step budget from the recorded start state. It
is not LIBERO's scene. It reproduces the first move's step count exactly (37, 38, 40) and its end
state to 0.0001 rad, it regenerates the recorded waypoints from the planner rule to 0.00000 rad, and
it times out at the same step as the record. Its joint errors at the timeout differ from the recorded
ones by up to 0.028, 0.047 and 0.055 rad, which is not explained (in seed 1 the recorded joint 3 is
already slowing down while the replayed one is still at full speed). The replay supports the
mechanism, not every digit.

**What was ruled out.** The arm's own links do not touch at the start of the turn, where it stopped
or at the target, and at no waypoint in between (Panda and gripper alone, kinematic check). The
replay reports no contact with anything else. No joint is closer than 0.52 rad to a limit.

**The next obstacle in the same program (read, not run).** Line 94 calls `set_gripper(0.15)`. The
gripper on this benchmark holds only fully open or fully closed (`gripper_holds_intermediate = False`,
adapter line 156), and `set_gripper` then returns `unsupported` without moving (`api.py`, from line
1067). The program records the failure and pulls anyway. What happens after the turn is unknown,
because no run got that far.

**Upstream's own words.** `docs/api-reference.md`, "Homing": "`move_to_joints()` itself does **not**
repeat: `max_steps` is a cap, not a guarantee, and a large step can return `ok=False` having moved
most of the way. Check the result and re-issue, or raise `max_steps`." The same passage says that
"Calls accumulate, which is why repeating works" and that `go_home()` repeats for this reason.
`move_to_pose` does not repeat, and raising its `max_steps` changes nothing on this benchmark. A
program can ask again, split the turn, or use `solve_ik` with `move_to_joints`, whose `max_steps` and
`tolerance` do reach the servo (`api.py`, lines 1201 to 1304; read, not run). Upstream's knob-turning
skill (`.claude/skills/iterative-debugging/skills/manipulation.md`) turns the wrist "through
sequential yaw angles using `solve_ik` + `move_to_joints`".

**Why upstream may have seen it pass (not checked).** `docs/libero-pro.md` says the five example
programs "have fresh task-success evidence at seed 1"; `examples/README.md` says they "came out of
fix-loop campaigns", that "no success rate is claimed for them" and to "treat them as starting
points". Neither states the initial-state mode. Upstream's fix-loop skill prescribes `seeded` for
LIBERO (its `SKILL.md`); the runs here used `saved`, which in this environment runs only with patch
0001. Another layout puts the handle elsewhere and changes the joint travel of the turn, and the turn
here is only 11 to 18 percent too long. A pass under `seeded` would contradict nothing above.

### Bowl example: the arm presses against something, then the episode runs out of steps

| Call | Waypoints | Steps (all of the budget) | Largest joint error (rad) | Largest joint speed at the end (rad/s) | Gripper |
| --- | --- | --- | --- | --- | --- |
| 000042 | 8 | 127 | 0.256 | 0.053 | closed |
| 000056 | 21 | 140 | 0.258 | 0.057 | open |
| 000060 | 6 | 125 | 0.231 | 0.000 | open |
| 000064 | 5 | 124 | 0.217 | 0.000 | open |

These four calls return the same error code and message as the middle drawer's turn, and the
situation is a different one. The arm is at rest or slow instead of at full speed. Joint 2 stops 0.22
to 0.26 rad short in all four, and joint 3 stops 0.15 to 0.23 rad short in three. In call 000056
joint 3 moves away from its target. Every joint is at least 0.62 rad from its limits where the arm
stopped and at least 0.40 rad at the target, and the arm's own links do not touch. Something in the
scene stops the arm. What it is cannot be read from the record: it needs the scene itself.

The four calls used 516 steps. The episode has 1000 (the default of `--max-steps` when the task
states no length), of which reset takes 10. Call 000068 reached the end of the episode after 83 steps
(`adapter_failed`, "LIBERO native step failed: executing action in terminated episode"), and the ten
trajectory calls after it failed without a step. 15 of the 23 trajectory calls ended in an error.

### What follows for use

- **One error code, two situations.** `timeout` covers "still travelling" and "blocked". The joint
  speeds in the failed call's final observation tell them apart: about 0.14 to 0.15 rad/s in the
  first, about zero in the second. Asking again finishes the first and only spends steps in the
  second.
- **A limit of this executor, not only of these two programs.** A pose move whose longest joint
  travel is beyond about 1.0 to 1.1 rad times out on its first call, whatever `max_steps` and
  `tolerance` the program passes. The figure was measured from one start configuration per seed.
- **Episode steps are a budget.** A call that cannot finish costs 120 steps or more.
- **Options, none applied.** (a) Leave ASPIRE-v1 as it is and record the limit as a fact that
  programs have to handle. (b) Change the adapter's two constants: a second local patch, and every
  method would then run on an executor that differs from upstream's. (c) Plan with cuRobo instead of
  interpolation: not tested, and the same controller sits underneath. A recommends (a).

### Still open; each needs a GPU and the user's go

1. The middle drawer at seed 1 under `--init-mode seeded` beside `saved`.
2. Upstream's four seeding checks (`.claude/skills/iterative-debugging/scripts/audit_seeding.py`:
   `vary`, `repeat`, `distinct`, `modes`). Its docstring says to run them "before trusting a number,
   and again after any change to the adapter's reset path". Patch 0001 is such a change.
3. What the arm presses against in the bowl example.

### How to rerun the checks

From the ASPIRE-v1 checkout, with `C` set to this folder's `checks/` and `MD` to
`validation-artifacts/run-check/libero-pro/libero_goal_swap/00-open-the-middle-drawer-of-the-cabinet`:

```bash
PY="env -i HOME=$HOME PATH=/usr/bin:/bin CUDA_VISIBLE_DEVICES= .venv-libero/bin/python -I"
$PY $C/controllaw_check.py $MD        # steps, errors, speeds, replay against the record
$PY $C/controllaw_reach.py $MD        # waypoint rule, travel per call, asking again
$PY $C/selfcontact_check.py <run directory> call-000014-execute-trajectory
$PY $C/list_timeouts.py <run directory>          # every failed trajectory call of a run
$PY $C/stall_detail.py <run directory> <call> [<call> ...]   # shortfall, speed, joint limits
```

All five read the recorded traces and write nothing. The whole set runs in about half a minute.

### Limits

Three seeds of one task and one seed of another, in `saved` mode only. The replay is not LIBERO's
scene and leaves up to 0.055 rad unexplained. The obstacle in the bowl example is not identified. No
run reached the part of the middle-drawer program after the turn. Nothing here says whether either
example succeeds once its first failure is removed.
