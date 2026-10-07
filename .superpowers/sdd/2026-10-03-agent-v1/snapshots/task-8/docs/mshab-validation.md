# ManiSkill-HAB validation handoff

This is the preserved initial Pick/Place handoff. See the subsequent
[five-skill validation](mshab-all-skills-validation.md) for Open, Close, Navigate,
and current coverage. Statements below about untested skills describe the initial stage.

Both selected pretrained policies executed successfully in their native GPU
simulation environments on the final pinned image, with **networking disabled**.
This validates inference and runtime integration. Policy task performance is
mixed, as recorded below; it is not a claim that every attempt succeeds.

## Final measured outcomes

| Skill | Episodes | Success at least once | Success at episode end | Failures at episode end |
| --- | --- | --- | --- | --- |
| Pick | 6 | 3/6 | 2/6 | 4/6 |
| Place | 6 | 3/6 | 1/6 | 5/6 |

Each skill ran two batches of three environments, 200 control steps per episode:
400 batched control steps and 1,200 individual environment steps per skill. Both
closed cleanly and saved two decoded MP4 videos, each 201 frames including the
initial frame, 20 FPS, 1920×512. The videos include all three parallel environments.

Native conditions were retained: TidyHouse training split, `all` object policy,
`pd_joint_delta_pos`, depth-based input, three-frame histories, seed 0, continuous
200-step evaluation, spherical Place goal, original force/rest/static checks,
original task plans and spawn states, and no early exit or failure filtering.
Parallel counts/sample sizes were reduced from native evaluation configs, and
video/event logging was enabled. The unmodified and resolved configs are both
recorded in each report.

The sampled scene configurations were:

- `v3_sc0_staging_00.scene_instance.json`
- `v3_sc0_staging_01.scene_instance.json`
- `v3_sc0_staging_02.scene_instance.json`

These are the first three configurations selected by upstream's native ordering
when using three parallel environments. No task plans were chosen to increase
success. This small training-split sample is not representative of the full
benchmark or validation split. All 63 training-scene dependencies remain
available for subsequent evaluation.

Pick failures included missed grasps and exceeding the native cumulative-force
limit. Place sometimes satisfied success briefly but failed the final rest or
static checks; additional failures included incorrect object placement and
force-limit violations. Exact per-episode terminal conditions and force values
are preserved, including episodes that transiently succeeded.

## Tested runtime and preservation

- Host: Ubuntu 22.04.5 x86_64, NVIDIA RTX 5000 Ada Generation,
  driver 535.309.01, selected host GPU 1 (`cuda:0` inside each container).
- ManiSkill-HAB source: `e9ff3d23496d38e4431c8d913e147ffa007f7f72`.
- Compatible ManiSkill source: `17121e3f96e3ee3ed0c03610b17f8bc2864617af`.
- Runtime: ManiSkill 3.0.0b18, SAPIEN 3.0.0b1, PyTorch 2.5.1+cu121,
  Python 3.10.12, Gymnasium 0.29.1, NumPy 1.26.4.
- Final HAB image: `friday-sim:mshab-e9ff3d2-cu121`, `sha256:346c4d7fd4865bcd9ca7e8649a3ae4edc2131d693873deff0e306a6009774ed3`.
- Original base image is unchanged: `sha256:d65031d6c679dedba8d39827b63145ff7072ed454b6ea7791099f8d4f34591c4`.
- `pip check`: passed; full resolved Python inventory pinned and recorded.
- Offline asset verification: **10,266 files**, **837,898,436 bytes**.
- Persistent checkpoint directory: `data/checkpoints/mshab/`.
- Asset manifest: `data/maniskill/mshab/manifest.json`.
- Existing base Fetch assets and earlier outputs were retained.

The final runs began at 2026-09-22T14:25:47.455459+00:00 (Pick) and
2026-09-22T14:25:48.423298+00:00 (Place). Policy actions are deterministic SAC
means, but seeded GPU simulation is not guaranteed bitwise reproducible: an
initial successful-runtime Pick run had 2/6 success-once, versus 3/6 in the final
image run; both had 2/6 success-at-end. Earlier runs are retained, not overwritten
or pooled into the final sample. The first pre-step adapter attempt failed because
PyTorch inference-mode tensors disallowed the native action wrapper's in-place
head masking. The adapter now uses upstream's `torch.no_grad()` behavior; no
policy/environment code or task thresholds were patched.

## Evidence

| Artifact | Pick | Place |
| --- | --- | --- |
| Readable report | [report.txt](../outputs/mshab/pick-verified/report.txt) | [report.txt](../outputs/mshab/place-verified/report.txt) |
| Structured report | [report.json](../outputs/mshab/pick-verified/report.json) | [report.json](../outputs/mshab/place-verified/report.json) |
| First batch video | [0.mp4](../outputs/mshab/pick-verified/videos/0.mp4) | [0.mp4](../outputs/mshab/place-verified/videos/0.mp4) |
| Second batch video | [1.mp4](../outputs/mshab/pick-verified/videos/1.mp4) | [1.mp4](../outputs/mshab/place-verified/videos/1.mp4) |
| Per-step actions and metrics | [steps.jsonl](../outputs/mshab/pick-verified/steps.jsonl) | [steps.jsonl](../outputs/mshab/place-verified/steps.jsonl) |

Runtime logs and package inventories are in those same directories. Build logs,
asset preparation logs, representative upstream checkpoint configs, image IDs,
and resolved Compose settings are under `outputs/mshab-setup/`. Outputs/assets
are intentionally ignored by Git but persist on disk. This readable handoff and
the full [checkpoint inventory](mshab-checkpoints.json) live under `docs/`.

## What works, adaptations, and remaining scope

**Works:** the same `sim` service runs native Fetch physics, Vulkan rendering,
and pretrained SAC inference; Pick and Place load verified official weights,
consume their expected observations, execute normal control steps, and report
actual outcomes. The Python adapter exposes this path without a service or agent.

**Requires adaptation:** running these weights in the original ManiSkill 3.0.1
runtime or a custom scene; replacing ground-truth object/goal state with
perception; binding arbitrary target objects; chaining successful Pick state
into Place; and executing agent-defined task sequences. Native standalone Place
starts from its own predefined grasp/spawn distribution. Upstream long-horizon
execution uses predefined task plans.

**Not tested:** Open, Close, Navigate, BC/diffusion alternatives, other HAB tasks,
held-out scenes, full 63-scene evaluation, long-horizon chaining, and host agent
integration. Their checkpoint availability and requirements are documented in
[the inventory](mshab-inventory.md); their weights were not downloaded.

There are no remaining execution blockers for the selected native skills.
Existing `.git` metadata is unavailable in this workspace, so no Git commit or
Git diff was produced. The extension leaves the base configuration available
and documents exact commands in [the workflow](mshab.md).

## Files delivered

- `compose.mshab.yaml` and `compose.offline.yaml`: overlays of the existing service.
- `docker/mshab/`: native-runtime Dockerfile, requirements, and full constraints.
- `sim/mshab_skills/`: minimal preparation, native Python adapter, evaluation/reporting.
- `docs/mshab.md`, `docs/mshab-inventory.md`, `docs/mshab-checkpoints.json`, and this report.
- Updated `README.md` and `.dockerignore`; existing base Dockerfile/Compose remain intact.
