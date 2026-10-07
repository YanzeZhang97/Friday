# Five-skill native validation

All five published skill **types** have now executed in the existing `sim`
service, using seven selected official RL checkpoints. This covers Pick, Place,
Navigate, and both fridge/drawer variants of Open and Close. It does **not**
validate every published checkpoint, every scene, or arbitrary task sequences.

## Measured results

Every row contains six native episodes with seed 0. Pick/Place are the preserved
original six-episode runs; the remaining rows are the subsequent extension runs.
All used the same pinned HAB image with networking disabled, GPU physics and
policy inference, native Vulkan rendering, and clean environment shutdown.

| Skill / target | Task / algorithm | Success at least once | Success at end | Evidence |
| --- | --- | --- | --- | --- |
| Pick / all | TidyHouse / SAC | 3/6 | 2/6 | [report](../outputs/mshab/pick-verified/report.json) |
| Place / all | TidyHouse / SAC | 3/6 | 1/6 | [report](../outputs/mshab/place-verified/report.json) |
| Open / fridge | SetTable / PPO | 6/6 | 6/6 | [report](../outputs/mshab/open-fridge-verified/report.json) |
| Open / kitchen counter drawer | SetTable / PPO | 6/6 | 5/6 | [report](../outputs/mshab/open-drawer-verified/report.json) |
| Close / fridge | SetTable / PPO | 6/6 | 1/6 | [report](../outputs/mshab/close-fridge-verified/report.json) |
| Close / kitchen counter drawer | SetTable / PPO | 5/6 | 5/6 | [report](../outputs/mshab/close-drawer-verified/report.json) |
| Navigate / all | TidyHouse / PPO | 6/6 | 6/6 | [report](../outputs/mshab/navigate-verified/report.json) |

A successful runtime does not mean a policy succeeds reliably. In particular,
fridge Close reached the native success condition in all six episodes, but five
no longer satisfied it at the final step: static-state and/or cumulative-force
checks failed, although the fridge was closed. Drawer Open's one final failure
was the static-state check. Drawer Close's failed episode stopped at joint qpos
0.005275, slightly above its native 1% threshold of approximately 0.0049; the
threshold was not relaxed. Pick/Place failures are described in the
[original validation](mshab-validation.md).

Manipulation retained continuous **200-step** evaluation. Each row ran two
batches of three environments, giving 400 batched steps and 1,200 individual
environment steps. Each produced two 201-frame, 1920×512 videos at 20 FPS.
Navigate retained **early termination** and a **1,000-step maximum**, using one
environment. Its episode lengths were 160, 159, 263, 35, 57, and 133 steps:
**807 total**, all terminating on native success. Its six 640×512 videos contain
161, 160, 264, 36, 58, and 134 frames, respectively, at 20 FPS. The runner decoded
all videos and checked that frame counts matched the completed episodes.

The shared adapter's SAC path was also rechecked after adding PPO support. Those
one-batch regression outcomes are recorded separately, not pooled with the
original six-episode samples:

| Regression | Episodes | Success at least once | Success at end | Evidence |
| --- | --- | --- | --- | --- |
| Pick | 3 | 1/3 | 1/3 | [report](../outputs/mshab/pick-regression/report.json) |
| Place | 3 | 2/3 | 1/3 | [report](../outputs/mshab/place-regression/report.json) |

Both ran all 200 steps, closed cleanly, and saved a complete 201-frame video.

## Native conditions and limits of this evidence

The selected checkpoint configuration controls observation wrappers, task
semantics, preprocessing, action control, spawn distribution, horizon, and
success thresholds. Reports retain both checkpoint and resolved configurations.
Changes are reduced environment/sample counts, mounted file paths, video/event
logging, and allowing the reduced scene counts. No policy/environment source,
reward, success threshold, controller, or checkpoint weight was patched.

All selected policies receive a 42-value state and three frames of 128×128 head
and hand depth. SAC consumes raw millimetre depth cast to float32. PPO internally
applies `1 - tanh(depth_mm / 1000)`; the adapter does not duplicate this transform.
Both execute deterministic native actions through the 13-value Fetch
`pd_joint_delta_pos` controller, retaining the native head mask. All checkpoint
state dictionaries loaded strictly, and actions were checked for finite values.

Open's native open-range thresholds are 75% for the fridge and 90% for the drawer;
Close's is 1%. Both require the prescribed end-effector/robot rest, static state,
and cumulative collision force below 10,000. Navigate's success uses Euclidean
planar goal distance within 2 m, orientation within 0.5 radians, native rest/static
checks, and a maintained grasp when carrying an object. Its logged
`distance_from_goal` is an approximate **geodesic reward distance**, which may
exceed 2 m at success; this is distinct from the Euclidean success checker.
Navigate retains the checkpoint's infinite cumulative-force limit.

The manipulation sample uses the first three native scene configurations,
`v3_sc0_staging_00`, `v3_sc0_staging_01`, and `v3_sc0_staging_02`. Navigate samples
only the first scene. Task/spawn IDs are logged; some initializations repeat under
upstream reset/seeding behavior. These episode counts are therefore not counts
of independent, unique task initializations. The results are a small **training
split** execution check, not a held-out performance estimate or benchmark
reproduction. GPU physics can vary across seeded runs.

Navigate is restricted to one environment because the pinned upstream FrameStack
resets every environment's history on a partial reset. A single environment
preserves per-episode history without changing native wrappers. Larger parallel
Navigate execution requires additional wrapper validation/adaptation.

## Evidence and reproducibility

Each report directory also contains `report.txt`, `runtime.log`, `steps.jsonl`,
`installed-packages.txt`, and `videos/`. The new five run directories also contain
a preview frame. Sample videos:

- [Open fridge](../outputs/mshab/open-fridge-verified/videos/0.mp4)
- [Open drawer](../outputs/mshab/open-drawer-verified/videos/0.mp4)
- [Close fridge](../outputs/mshab/close-fridge-verified/videos/0.mp4)
- [Close drawer](../outputs/mshab/close-drawer-verified/videos/0.mp4)
- [Navigate](../outputs/mshab/navigate-verified/videos/0.mp4)

Use the exact preparation/evaluation commands in [README](../README.md) and
[the workflow](mshab.md). Add `-f compose.offline.yaml` last to reproduce the
offline execution used here. Keep the supplied GPU selection or set `SIM_GPU`.
Checkpoints remain under `data/checkpoints/mshab`; assets remain under
`data/maniskill`. All-skill preparation now persists **20,416 files / 2,785,515,816
bytes**, including seven RL weights, native plans/spawns, ten YCB objects, and
simplified navigation maps for the 63 training scenes. It does not download
training demonstrations. Existing Pick/Place resources and reports are preserved.

The extension uses the existing image `friday-sim:mshab-e9ff3d2-cu121`, with
ManiSkill-HAB `e9ff3d23496d38e4431c8d913e147ffa007f7f72`, ManiSkill
`17121e3f96e3ee3ed0c03610b17f8bc2864617af` (3.0.0b18), SAPIEN 3.0.0b1, and
PyTorch 2.5.1+cu121. Model revision remains
`91e96be85128df43728a7511355c3fa999bd2c94`. No new image dependency was needed.
The original ManiSkill 3.0.1 image remains available. Its 53 mounted Fetch asset
hashes were rechecked after the extension; all matched.

[Offline file verification](../outputs/mshab-setup/all-skills-asset-verification.json)
checked every prepared asset/config/checkpoint hash. A second full preparation
run reused all files: both ZIP selections reported zero missing entries and zero
range requests. [Reuse log](../outputs/mshab-setup/prepare-all-skills-reuse.log).
Preparation logs remain
under `outputs/mshab-setup/`. An initial preparation attempt used a navigation
filename missing `.scene_instance`; it failed before evaluation, preserved
existing files, and was corrected to match the native loader. Both logs remain.

## Remaining scope

No execution blocker remains for these seven native checkpoints. The adapter now
supports all five skill types and both Open/Close targets. The full pinned
[inventory](mshab-inventory.md) contains **73 weights**: 53 RL, 10 BC, and 10
diffusion. The other 66 were not executed. Other object/task variants, held-out
scenes, the full 63-scene benchmark, and BC/diffusion alternatives remain untested.

Native policies depend on simulator-provided target/goal state and predefined
plans/spawns. Standalone Place starts from an upstream grasp initialization;
Navigate can start carrying an object. The runs do not demonstrate skill-to-skill
transfer, arbitrary goal binding, perception, or agent-defined long-horizon
sequences. HTTP/RPC and host agent integration remain outside this stage.
