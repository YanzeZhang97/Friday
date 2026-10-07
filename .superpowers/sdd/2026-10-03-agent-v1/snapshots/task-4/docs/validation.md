# Verified simulation handoff

Validation timestamp: **2026-09-22T02:48:10.638703+00:00** (UTC).

The final Docker image was built and Fetch ran successfully on the actual host,
with **container networking disabled**. All 11 validation checks passed. This was
GPU PhysX simulation and Vulkan GPU rendering, with no CPU fallback.

## Tested environment

- Ubuntu 22.04.5, x86_64; Docker Engine 29.1.3; Compose 2.40.3.
- NVIDIA RTX 5000 Ada Generation, driver 535.309.01.
- Host GPU 1, UUID `GPU-0bc54198-c707-a79b-1b35-48f749b2e81e`;
  exposed as `cuda:0` inside the container.
- Python 3.10.12, ManiSkill 3.0.1, SAPIEN 3.0.3, PyTorch 2.5.1+cu121.
- Image: `friday-sim:ms3.0.1-cu121`.
- Image ID: `sha256:d65031d6c679dedba8d39827b63145ff7072ed454b6ea7791099f8d4f34591c4`.
- Environment: `PickCube-v1`; control: `pd_joint_pos`; seed: 42.

## Results

| Check | Observed result |
| --- | --- |
| Fetch loaded | 15 active joints; head and hand cameras |
| GPU physics | `gpu_sim_enabled=True`, state device `cuda:0` |
| Base forward | 0.019093 m |
| Base turn | 0.186351 rad |
| Shoulder motion | 0.080001 rad |
| Shoulder target error | 0.000001 rad |
| RGB and depth | Both mounted cameras passed content/depth checks |
| Video | 67 frames, 20 FPS, 768×256; decoded successfully |
| Clean shutdown | `env.close()` returned successfully |
| Asset preparation repeated | 0 copied, 53 reused, 55 checksums checked |
| Additional scene asset downloads | 0; resources bundled in official wheel |
| Missing-asset negative test | Expected exit 1; explicit preparation command; later checks not verified |

## Evidence on the host

- [Final readable report](../outputs/fetch-verified/report.txt)
- [Final JSON report](../outputs/fetch-verified/report.json)
- [Simulation video](../outputs/fetch-verified/fetch_validation.mp4)
- [Head image](../outputs/fetch-verified/fetch_head_rgb.png) and [hand image](../outputs/fetch-verified/fetch_hand_rgb.png)
- Raw depth: `outputs/fetch-verified/fetch_{head,hand}_depth_mm.npy`.
- Actions and joint trajectory: `outputs/fetch-verified/trajectory.json`.
- Actual Python, OS, and PhysX inventories: `outputs/fetch-verified/`.
- Host/Compose/Vulkan/build diagnostics: `outputs/setup/`.
- Missing-asset failure report: `outputs/fetch-missing-assets-verified/report.txt`.
- Reusable asset manifest: `data/maniskill/fetch-validation/3.0.1/manifest.json`.

The first run passed but exposed SAPIEN's first-use PhysX download and an ICD
lookup warning. Both were fixed in the final image; its offline run produced an
empty runtime error log. Initial evidence remains in `outputs/fetch-first/`.

## Delivered files and limitations

`compose.yaml`, `.env.example`, `.dockerignore`, `.gitignore`, `README.md`,
`docker/sim/` (Dockerfile, requirements, full Python constraints, PhysX installer,
Vulkan ICD, entrypoint), `sim/` (asset preparation, validation, host checks), and
`docs/` (workflow and this handoff). Local `.env` selects the current user's
UID/GID and host GPU 1. Existing project notes and prompts were preserved.

No remaining simulation blocker was found. The mounted workspace's `.git`
directory contains no usable repository metadata, so `git status` could not run;
no commit was made. This does not affect the build or simulation. Assets and
outputs are intentionally Git-ignored but preserved on disk. Python versions and
the base digest are pinned; Ubuntu system packages follow the selected apt
repositories and their exact installed versions are captured per build. Other
GPUs/platforms and manipulation task completion were not validated.

See [simulation.md](simulation.md) for build, preparation, execution, GPU
selection, development shell, and cleanup commands.
