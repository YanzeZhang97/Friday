# ManiSkill-HAB workflow and Python adapter

Simulation and pretrained policy inference run together in the existing `sim`
service. The host agent is unchanged. `compose.mshab.yaml` overlays that service
with image `friday-sim:mshab-e9ff3d2-cu121` and a persistent checkpoint mount.
Without the overlay, all original base-simulation commands still select
`friday-sim:ms3.0.1-cu121`.

## Build and minimum preparation

Run from the repository root on the Docker daemon's host, using the existing
`.env` user/group/GPU selection:

```bash
mkdir -p data/maniskill data/checkpoints/mshab outputs
# Existing base image is the parent; build it only if this is a fresh host:
# docker compose build sim
docker compose -f compose.yaml -f compose.mshab.yaml config --quiet
docker compose -f compose.yaml -f compose.mshab.yaml build sim
docker compose -f compose.yaml -f compose.mshab.yaml run --rm sim python -m mshab_skills.prepare
```

No base assets are replaced. The base image is inherited into a new image layer;
only that new image replaces its ManiSkill/SAPIEN packages. Source commits and
all resolved Python dependency versions are pinned:

| Component | Pin |
| --- | --- |
| ManiSkill-HAB | `e9ff3d23496d38e4431c8d913e147ffa007f7f72` |
| ManiSkill `mshab` branch | `17121e3f96e3ee3ed0c03610b17f8bc2864617af`, package 3.0.0b18 |
| SAPIEN | 3.0.0b1 |
| PyTorch / CUDA | 2.5.1+cu121 / 12.1, inherited |
| Python / Gymnasium / NumPy | 3.10 / 0.29.1 / 1.26.4 |
| fast-kinematics / pytorch-kinematics | 0.2.2 / 0.7.5 |
| ShortUUID / OmegaConf | 1.0.13 / 2.3.0 |
| remotezip | 0.12.3 |
| Model repository | `91e96be85128df43728a7511355c3fa999bd2c94` |

`docker/mshab/constraints.txt` contains the full Python constraints. The image
retains installed-version and source-commit inventories under `/opt/sim/`, copied
to each run's output. No training dependencies, demonstrations, or model servers
are installed for the selected SAC/PPO inference paths.

Default preparation retrieves only four checkpoint files: Pick/Place `policy.pt` and
`config.yml` for TidyHouse `all`. It downloads the unmodified **training-split**
Pick/Place task plans, precomputed spawn states, and 10,000 native TidyHouse
episode definitions. These are required environment resources, not demonstration
trajectories. They preserve the policies' original initialization distribution.

The downloader reads remote ZIP directories and uses coalesced HTTP byte ranges
to extract only the needed entries, checking ZIP CRCs. It discovers the 63 scene
definitions and nine YCB objects from those episodes and fetches their required
meshes, textures, collision assets, and articulation resources. Unneeded
navigation meshes, other tasks/splits, Open/Close/Navigate spawn data, and
demonstration datasets are skipped. There is no full-archive fallback if a server
does not support byte ranges. Source dataset revisions are pinned in
`sim/mshab_skills/prepare.py`; the final manifest records SHA256 for every file.

The default Pick/Place subset uses about **838 MB**, including 111 MB of weights.
To extend it to **all five skill types**, run:

```bash
docker compose -f compose.yaml -f compose.mshab.yaml run --rm sim python -m mshab_skills.prepare --suite all-skills
```

This reuses the default assets and adds SetTable Open/Close on both `fridge` and
`kitchen_counter` (drawer) targets, plus TidyHouse Navigate `all`: seven RL weights
in total. It adds native SetTable training plans/episodes and spawn states,
TidyHouse navigation plans/spawns, and the simplified navigation meshes and
precomputed geodesic distances for the 63 training scenes. The expanded manifest
contains 20,416 files totaling **2.79 GB**. No demonstration trajectories or
BC/diffusion weights are downloaded. The existing pinned image already includes
PPO; this extension does not require rebuilding it.
Preparation reuses existing matching files and refuses to overwrite a conflicting
existing asset. Partial transfers use `.part` files; rerun after a network failure.

| Host directory | Container directory | Contents |
| --- | --- | --- |
| `sim/` | `/workspace/sim` | Live adapter and evaluation code |
| `data/maniskill/` | `/assets` | Existing assets plus isolated HAB resources |
| `data/checkpoints/mshab/` | `/checkpoints` | Only selected weights and configs |
| `outputs/` | `/outputs` | Reports, action logs, videos, build logs |

The older ManiSkill branch appends `data/` to `MS_ASSET_DIR`, so native HAB scene
resources live under `/assets/data/`. They do not overlay the existing
`/assets/fetch-validation/3.0.1/`. HAB's Fetch mesh cache uses
`/assets/mshab/fetch-17121e3/`. Host ownership follows the existing `SIM_UID/GID`.

## Evaluate

```bash
docker compose -f compose.yaml -f compose.mshab.yaml run --rm sim python -m mshab_skills.evaluate pick
docker compose -f compose.yaml -f compose.mshab.yaml run --rm sim python -m mshab_skills.evaluate place

# Change the single exposed host GPU; internally physics/inference use cuda:0.
SIM_GPU=0 docker compose -f compose.yaml -f compose.mshab.yaml run --rm sim python -m mshab_skills.evaluate pick

# Prove assets/inference are self-contained after preparation:
docker compose -f compose.yaml -f compose.mshab.yaml -f compose.offline.yaml run --rm sim python -m mshab_skills.prepare --verify-only
docker compose -f compose.yaml -f compose.mshab.yaml -f compose.offline.yaml run --rm sim python -m mshab_skills.evaluate place
```

After preparing `--suite all-skills`, evaluate the remaining skills offline:

```bash
for skill in open close; do
  for target in fridge kitchen_counter; do
    docker compose -f compose.yaml -f compose.mshab.yaml -f compose.offline.yaml run --rm sim python -m mshab_skills.evaluate "$skill" --target "$target"
  done
done
docker compose -f compose.yaml -f compose.mshab.yaml -f compose.offline.yaml run --rm sim python -m mshab_skills.evaluate navigate --batches 6
```

For manipulation, defaults are `--num-envs 3 --batches 2 --seed 0`: six episodes.
The checkpoint's evaluation horizon remains **200 steps**, with continuous task
evaluation and unchanged success/force/rest thresholds. Every episode runs to
the horizon, even if success occurs earlier or the task fails. The environment
pool uses all native plans; upstream's default scene ordering selects the first
three scene configurations when only three parallel environments are requested.
The report records those scenes and sampled task/spawn IDs. This is a small
training-split execution test, not an unbiased 63-scene benchmark or held-out
validation result. Parallel count and sample size differ from the checkpoint's
larger parallel evaluation configurations; task semantics do not change.

Navigate defaults to **one environment**, retains `continuous_task=False`, and
runs to native termination or its **1,000-step** maximum. `--batches 6` requests
six successive episodes. Its default `--batches 2` runs two. The upstream
FrameStack wrapper resets all history on any partial reset; restricting Navigate
to one environment avoids disturbing other episodes' histories without patching
the native wrapper. Its native geodesic reward and success criteria are retained.
This samples the first native scene; other scenes and larger parallel Navigate
runs remain untested.

For manipulation, use `--num-envs 63` for equal coverage of the native training scene pool if GPU
memory permits; that scale was not tested here. Changing seeds or batch count is
supported. `--output /outputs/mshab/my-run` selects a new output directory; the
command refuses to overwrite an existing run.

Each run includes `report.json`, `report.txt`, `runtime.log`, `steps.jsonl`,
`installed-packages.txt`, and `videos/*.mp4`. Reports distinguish successful
execution from **policy task success**, and contain every sampled outcome,
`success_once`, `success_at_end`, terminal checkers/force totals, and native
configuration. The logger's JSONL file records actions after head masking.
Native manipulation videos tile the environments, show camera views, and include the initial frame plus all 200 steps. Navigate saves one video
per episode, including its initial frame and every executed step. Video files are decoded
to verify completeness. A supervisor captures crashes/timeouts and returns a
nonzero code for runtime errors. A completed experiment returns zero even if
some or all policy episodes fail; inspect the success counts.

## Python interface

Inside the HAB `sim` container, `/workspace/sim` is already the working directory:

```python
from mshab_skills.adapter import NativeSkill

with NativeSkill("pick", num_envs=3, seed=0,
                 video_dir="/outputs/mshab/my-python-run") as skill:
    # skill.observation already includes native frame history and task state.
    for _ in range(200):
        obs, reward, terminated, truncated, info, action = skill.step()
    print(info["episode"]["s_o"])  # success at any time during each episode
    print(info["episode"]["s_e"])  # success at the native horizon
```

`NativeSkill` owns the native environment, SAC/PPO model, wrapper state, and resets.
`act()` produces a deterministic native mean action; `step()` applies it through
the native action wrapper and physics. `reset(seed=...)` resets the native task
and frame history. Always call `close()` or use the context manager. Valid skill
names are `pick`, `place`, `open`, `close`, and `navigate`. Pick/Place/Navigate
use TidyHouse `all`; Open/Close use SetTable and accept `target="fridge"` (default)
or `target="kitchen_counter"`. For example, `NativeSkill("close", target="kitchen_counter")`.
Navigate requires `num_envs=1`; manipulation defaults to three. Checkpoint/config hashes and native
runtime version are checked before loading. No training or optimizer updates
occur.

All selected policies consume three 128×128 head/hand depth frames plus native
simulator state. Pass depth in millimetres as float32: SAC consumes it directly,
while PPO applies `1 - tanh(depth / 1000)` internally. Do not normalize it twice.
The action wrapper and `pd_joint_delta_pos` controller remain native.

Inputs are native task-bound observations, not a language instruction or an
arbitrary camera stream. The robot and task state require simulator-provided
object/goal poses and grasp state. No perception or goal binding is implemented.

Pick succeeds only when the target is grasped, the end effector is within 5 cm
of its prescribed rest position, the robot is in its resting configuration and
static, and cumulative robot collision force is below 5,000. Place requires the
object within the native 15 cm spherical goal, released, the same rest/static
conditions, and cumulative force below 7,500. The report records the exact
upstream criteria; force counters use the upstream implementation's units and
accumulation. `terminated` is intentionally ignored by native continuous
evaluation until truncation, so do not treat early grasp or goal proximity as
episode success.

Open requires the articulation beyond the native fraction of joint range (fridge
75%, drawer 90%); Close requires below 1%. Both also require end-effector/robot
rest, static state, and cumulative force below 10,000. Navigate requires native
goal proximity, orientation, rest/static checks, and maintaining the target grasp
when the sampled subtask carries an object. The resolved criteria are saved in
every run; early termination applies to Navigate only.

To execute a single Navigate episode:

```python
with NativeSkill("navigate", seed=0) as skill:
    while True:
        obs, reward, terminated, truncated, info, action = skill.step()
        if "episode" in info:
            print(info["episode"]["s_o"], info["episode"]["s_e"])
            break
```

The vector wrapper automatically resets on termination/truncation. Returned
observations then belong to the next episode; `info["final_info"]` and
`info["final_observation"]` (where provided by the native wrapper) retain terminal
data. Use `info["episode"]` for completed-episode outcomes.

Standalone Place uses the upstream premade grasp/spawn state. It is not a
continuation of the standalone Pick episode. The upstream sequential environment
requires predefined task plans; arbitrary chaining would need goal/target
binding, compatible boundary states, frame-history handling, navigation, and
explicit skill-switching logic. This adapter deliberately exposes native
execution only. HTTP/RPC and host agent integration remain outside scope.

## Shell, cleanup, and base runtime

```bash
docker compose -f compose.yaml -f compose.mshab.yaml run --rm sim bash
docker compose -f compose.yaml -f compose.mshab.yaml up -d sim
docker compose -f compose.yaml -f compose.mshab.yaml exec sim bash
docker compose -f compose.yaml -f compose.mshab.yaml down

# Return to the original ManiSkill 3.0.1 environment:
docker compose run --rm sim python validate_fetch.py
```

`down` removes containers and this project's network; all bind-mounted data and
both image tags remain. Do not run the original version-specific Fetch asset
preparation in the HAB image. Use each runtime's documented preparation command.
The native beta runtime emits upstream shader-deprecation and `torch.load`
future warnings; these are recorded in logs and do not change policy behavior.

Read [the inventory](mshab-inventory.md) for available but untested skills and
[the five-skill validation](mshab-all-skills-validation.md) for measured results and limitations.
