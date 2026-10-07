# Simulation workflow

## Prerequisites and dependency choices

Run on Linux x86_64 with a working NVIDIA graphics driver, Docker Engine, Compose
v2 with GPU device reservations, and NVIDIA Container Toolkit. The host driver
must expose Vulkan graphics as well as CUDA. `nvidia-smi` alone is insufficient.
`python3 sim/check_host.py` saves read-only host checks to `outputs/setup/host.json`.
It does not install drivers or change the Docker daemon.

Selected and installed versions:

| Component | Version |
| --- | --- |
| Base image | `nvidia/cuda:12.1.1-base-ubuntu22.04`, pinned SHA256 in Dockerfile |
| Python | Ubuntu Python 3.10; actual tested patch version recorded in each report |
| ManiSkill | 3.0.1 |
| SAPIEN | 3.0.3 |
| PyTorch | 2.5.1+cu121 |
| PhysX GPU runtime | `105.1-physx-5.3.1.patch0`, archive SHA256 pinned |
| NumPy / Gymnasium | 1.26.4 / 0.29.1 |
| mplib / pytorch-kinematics | 0.1.1 / 0.7.6 |
| imageio / imageio-ffmpeg / Pillow | 2.37.0 / 0.6.0 / 11.1.0 |
| OpenCV | 4.11.0.86 (SAPIEN runtime dependency) |

The observed host is Ubuntu 22.04.5, x86_64, NVIDIA driver **535.309.01**, with two
RTX 5000 Ada Generation GPUs. CUDA 12.1 fits this driver; no host CUDA toolkit is
needed. We checked the official ManiSkill Dockerfile, which uses an older CUDA
11.3.1/Ubuntu 20.04/Python 3.9 base, and selected a pinned CUDA 12.1/Ubuntu 22.04
base for this host instead. The Python dependency constraints capture the
resolved environment. OS security packages are resolved from Ubuntu at build
time, and their actual versions are recorded. No package is installed from a Git
checkout, so there are no unpinned source repository commits.

The image contains Python packages in `/opt/venv` and the checksum-verified PhysX
GPU library in `/opt/sim/physx`. SAPIEN's home cache points to that library. This
avoids a hidden GPU-library download on first simulation. NVIDIA Container
Toolkit supplies the matching host driver libraries; the image supplies the
Vulkan loader, ICD descriptor, GLVND libraries, and FFmpeg. No display or X server
is required. Driver capabilities are `compute,utility,graphics`.

## Build and prepare

```bash
mkdir -p data/maniskill outputs
# Only for initial setup; retain an existing .env with your preferred GPU.
printf 'SIM_UID=%s\nSIM_GID=%s\nSIM_GPU=0\n' "$(id -u)" "$(id -g)" > .env
docker compose config --quiet
docker compose build sim
docker compose run --rm sim python prepare_assets.py
```

`PickCube-v1` explicitly lists Fetch in ManiSkill 3.0.1's `SUPPORTED_ROBOTS` and
has a Fetch-specific initializer in `TableSceneBuilder`. Its table, ground
texture, Fetch URDF, meshes, and textures ship in the official ManiSkill wheel.
**No additional asset download is necessary.** The separate preparation command
copies just the bundled Fetch directory (about 20 MB) into the persistent asset
mount, checks both URDFs' mesh references, and writes a SHA256 manifest. Repeated
preparation reuses matching files and repairs missing/changed copies. The table
and ground texture remain in the image and are also checksum-checked. There are
no demonstrations, pretrained models, or ManiSkill-HAB downloads.

The Fetch class's two URDF paths are set to this prepared copy before creation;
SAPIEN can write mesh caches beside the meshes without modifying installed
Python packages. Missing preparation causes an explicit failed check, report,
and nonzero exit rather than an interactive download prompt.

## Mounts and ownership

| Host path | Container path | Purpose |
| --- | --- | --- |
| `./sim` | `/workspace/sim` | Live development scripts; edits need no rebuild |
| `./data/maniskill` | `/assets` | `MS_ASSET_DIR`; persistent assets and manifest |
| `./outputs` | `/outputs` | Reports, logs, RGB, raw depth, videos, trajectories |

Create the directories as your host user before running Compose. Containers use
`SIM_UID:SIM_GID`, with a `022` umask, so generated files remain manageable by that
user. Bind mounts require existing host paths and do not overlay `/opt/venv` or
image libraries. They do not export image contents; preparation explicitly
copies the required assets. Only `docker/sim/` enters the Docker build context.
Git ignores downloaded assets, output data, local `.env`, and Python caches.

For a remote Docker context these paths must exist on the daemon's machine, not
just the client laptop. Run the checkout and these commands on that machine.

## Run and choose a GPU

```bash
# A fresh timestamped /outputs/fetch-* directory is created on each invocation.
docker compose run --rm sim python validate_fetch.py

# Select one host index, or use a GPU UUID from nvidia-smi -L.
SIM_GPU=1 docker compose run --rm sim python validate_fetch.py
# GPU-... below is a placeholder; substitute an actual UUID.
SIM_GPU=GPU-... docker compose run --rm sim python validate_fetch.py

# Optional explicit output name; it must not already exist.
docker compose run --rm sim python validate_fetch.py --output-dir /outputs/my-fetch-run

# Separate Vulkan diagnostic; camera validation is still required.
docker compose run --rm sim vulkaninfo --summary
```

Compose exposes exactly one selected GPU (default host index 0). Inside the
container, both PhysX and Vulkan explicitly use `cuda:0`, the exposed device;
do not pass the host index to ManiSkill. GPU selection and observed UUID are
recorded separately because NVIDIA's container runtime may rewrite its own
visibility environment variable. The local `.env` for this checkout selects
GPU 1. Check current free memory before changing that choice on a shared host.

The script uses `PickCube-v1`, `pd_joint_pos`, seed 42, and **forced GPU physics**
even though there is only one environment. It steps 67 times at 20 Hz: settle,
drive forward, stop, turn, stop, and move a shoulder joint by 0.08 radians. Motion
checks compare measured joint state before and after normal controller actions.
Only the built-in environment reset initializes poses; the validation never
assigns robot poses or joint positions to demonstrate motion. Base commands
use the controller's normalized forward/yaw velocity action space.

Both `fetch_head` and `fetch_hand` must return 256×256 RGB and raw depth, pass
spatial brightness contrast and valid-depth coverage/spread checks, and render
on a CUDA-capable Vulkan device. Physics and rendering have separate results.
The task need not be solved. This is a runtime smoke test, not a manipulation
benchmark or calibration accuracy test.

Each output directory contains:

- `report.json` and `report.txt`: devices, versions, joints, controllers, camera
  mounts, measured movement, step count, individual checks, and file paths.
- `fetch_head_rgb.png`, `fetch_hand_rgb.png`: real robot camera observations.
- `fetch_head_depth_mm.npy`, `fetch_hand_depth_mm.npy`: untouched signed int16
  depth arrays in **millimetres**, shape `(256, 256, 1)`. Zero/invalid pixels are
  excluded from depth checks. Camera far plane is 20 m to avoid int16 overflow.
- `fetch_validation.mp4`: 67 frames, 20 FPS, 768×256; left to right are the scene,
  head, and hand camera views. Encoding is checked by decoding the video.
- `trajectory.json`: per-step action, phase, and measured joint positions.
- `runtime.log`, Python/system package inventories, and PhysX runtime checksum.

The supervisor writes a report before imports, retains native crash/timeout
logs, and returns nonzero for failures. Unexecuted checks remain `not verified`.
`env.close()` is checked in `finally`. A diagnostic CPU run is possible with
`--sim-backend cpu`, but still needs GPU rendering and deliberately exits nonzero
because it does **not** satisfy the GPU physics requirement.

## Development and cleanup

```bash
# Disposable interactive shell:
docker compose run --rm sim bash

# Or a long-running development container:
docker compose up -d sim
docker compose exec sim bash
docker compose exec sim python validate_fetch.py

# Stop and remove this project's service/network; bind-mounted files persist:
docker compose down
```

Do not remove `data/` or `outputs/` when cleaning containers. Rebuilding the image
preserves both. Existing validation output names are refused to protect evidence.

## Troubleshooting

Docker socket permission errors require access to the existing daemon under your
host's policy. A missing NVIDIA runtime, failed host `nvidia-smi`, or missing
Vulkan graphics libraries is a host prerequisite issue; no script here changes
the daemon or upgrades drivers. For rendering failures, run the Vulkan diagnostic
above and examine `runtime.log` plus the report. No automatic CPU fallback is
performed. The tested target is Linux/NVIDIA; other platforms are not verified.

## Official references

- [ManiSkill installation and Vulkan setup](https://maniskill.readthedocs.io/en/latest/user_guide/getting_started/installation.html)
- [ManiSkill Docker workflow](https://maniskill.readthedocs.io/en/latest/user_guide/getting_started/docker.html)
- [ManiSkill repository](https://github.com/mani-skill/ManiSkill) and [3.0.1 package](https://pypi.org/project/mani_skill/3.0.1/)
- [SAPIEN installation](https://sapien-sim.github.io/docs/user_guide/getting_started/installation.html)
- [SAPIEN PhysX GPU runtime release](https://github.com/sapien-sim/physx-precompiled/releases/tag/105.1-physx-5.3.1.patch0)
- [PyTorch version-specific CUDA wheels](https://pytorch.org/get-started/previous-versions/)
- [NVIDIA CUDA compatibility](https://docs.nvidia.com/deploy/cuda-compatibility/minor-version-compatibility.html)
- [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html)
