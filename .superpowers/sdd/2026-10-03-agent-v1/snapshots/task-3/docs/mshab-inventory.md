# Pretrained skill inventory

Inventory source: the official
[checkpoint repository](https://huggingface.co/arth-shukla/mshab_checkpoints/tree/91e96be85128df43728a7511355c3fa999bd2c94),
pinned revision `91e96be85128df43728a7511355c3fa999bd2c94`.
[mshab-checkpoints.json](mshab-checkpoints.json) records every published file,
size, object ID, and available LFS hash at that revision. Inventorying a checkpoint
does not mean it was downloaded or tested.

| Skill | Published RL checkpoints | Native tasks / environments | This integration |
| --- | --- | --- | --- |
| Pick | 23: TidyHouse 10, PrepareGroceries 10, SetTable 3; SAC for the selected TidyHouse policy | `PickSubtaskTrain-v0`; all three tasks | Downloaded and executed TidyHouse `rl/tidy_house/pick/all` |
| Place | 23: TidyHouse 10, PrepareGroceries 10, SetTable 3; SAC for the selected TidyHouse policy | `PlaceSubtaskTrain-v0`; all three tasks | Downloaded and executed TidyHouse `rl/tidy_house/place/all` |
| Open | 2: SetTable fridge and kitchen counter; PPO | `OpenSubtaskTrain-v0`; SetTable articulated fridge/drawer targets | Both target checkpoints downloaded and executed; see measured coverage below |
| Close | 2: SetTable fridge and kitchen counter; PPO | `CloseSubtaskTrain-v0`; SetTable articulated fridge/drawer targets | Both target checkpoints downloaded and executed; see measured coverage below |
| Navigate | 3: one `all` policy per task; PPO | `NavigateSubtaskTrain-v0`; TidyHouse, PrepareGroceries, SetTable | TidyHouse `all` downloaded and executed; other two tasks untested |

TidyHouse and PrepareGroceries each offer `all` plus these nine object-specific
Pick/Place models: `002_master_chef_can`, `003_cracker_box`, `004_sugar_box`,
`005_tomato_soup_can`, `007_tuna_fish_can`, `008_pudding_box`, `009_gelatin_box`,
`010_potted_meat_can`, and `024_bowl`. SetTable offers `all`, `013_apple`, and
`024_bowl`. Each selected TidyHouse weight file is about 55.5 MB; the inspected
Open/Close/Navigate PPO weight files are about 68.2 MB each.

BC and diffusion-policy checkpoints also exist for Pick and Place in all three
tasks, and for SetTable Open/Close on both articulated target types. Neither BC
nor diffusion Navigate weights are published in the pinned inventory. Those
alternative architectures were not downloaded or validated.

## Observation and action contracts

All these baselines use Fetch in their native HAB task environments. Their
observation wrappers extract head and hand **depth**, plus robot proprioception
and task-conditioned simulator state. Native camera resolution is 128×128.
The selected policies' exact observed inputs are:

- `state`: float32 `(N, 42)` after casting. This concatenates 12 non-base joint
  positions, 12 velocities, TCP pose relative to base (7), object pose relative
  to base (7), goal position relative to base (3), and grasp flag (1).
- `pixels.fetch_head_depth` and `pixels.fetch_hand_depth`: `(N, 3, 1, 128, 128)`;
  three frames of raw millimetre depth cast to float32. SAC merges frame/channel
  axes in its CNN; no RGB conversion or extra depth normalization is applied.
- A 13-value normalized action in `[-1,1]`, executed through
  `pd_joint_delta_pos`: arm `[0:7]`, gripper `[7:8]`, body `[8:11]`, base
  `[11:13]`. Body order is head pan, head tilt, torso; the native wrapper zeros
  head commands. Base and torso remain enabled. This is not the base validation's
  `pd_joint_pos` controller.

The selected PPO Open/Close/Navigate policies also use three depth frames, a
42-value state, and the same native Fetch action wrapper. Their PPO CNN applies
`1 - tanh(depth_mm / 1000)` internally; the adapter passes unnormalized depth.
PPO emits the deterministic Gaussian mean; the native controller clips to its
normalized action bounds. SAC uses its native squashed mean. Open/Close condition the task on articulation
and handle metadata. Navigate conditions on its navigation target and requires
navigation-specific plans, spawn data, and navigable scene geometry. The
Navigate checkpoint's native eval config uses `obs_mode=rgbd`, but the policy
wrapper extracts depth; it has a 1,000-step horizon and `continuous_task=False`.
Do not substitute the Pick/Place evaluation settings for Navigate.

The inspected BC config uses one depth frame. The inspected diffusion config
uses two-frame observation history, a prediction horizon of 16 and action
horizon of 1; its agent applies `1 - tanh(depth_mm / 1000)` internally and uses a
DDPM scheduler. Their loaders/preprocessing require separate validation. The
minimal HAB image does not install the diffusion/training extras just to run SAC.

## Compatibility and scope

The working base image uses ManiSkill 3.0.1/SAPIEN 3.0.3. Upstream HAB recommends
its ManiSkill `mshab` branch, whose pinned commit requires ManiSkill
3.0.0b18/SAPIEN 3.0.0b1. The separate HAB image uses these native versions with
the existing CUDA 12.1/PyTorch 2.5.1 runtime. No upstream policy/environment
patches were required for the selected skills. This does not establish
compatibility with ManiSkill 3.0.1 or its `PickCube-v1` scene.

`prepare --suite all-skills` and the native PPO adapter now enable Open and Close
for both SetTable target types and TidyHouse Navigate. Navigation retains its
geodesic geometry/reward and native early termination. The runner restricts it
to one environment because upstream's FrameStack resets all histories on partial
reset. Manipulation uses full continuous 200-step episodes.

Coverage means **five skill families through seven selected RL checkpoints**.
It does not mean all 73 published model weights (53 RL, 10 BC, 10 diffusion) were
executed. Object-specific Pick/Place weights, other task variants, and all
BC/diffusion alternatives remain untested. BC/diffusion need separately validated
loaders and preprocessing; diffusion also requires additional pinned dependencies.
See [the five-skill validation](mshab-all-skills-validation.md) for actual outcomes.
No demonstrations are needed for the selected SAC/PPO inference paths.

These are task-conditioned low-level policies, not language-conditioned skills.
The task plans provide ground-truth object poses, target identities, goals, and
initialization states. Native Place starts with a predefined grasp/spawn;
standalone Pick and Place evaluation does not demonstrate Pick-to-Place transfer.
The upstream long-horizon `SequentialTask-v0` expects predefined, logically
ordered subtask sequences. Arbitrary agent-driven chaining, perception, goal
binding, and switching observation histories require further adaptation.

References: [official repository and setup](https://github.com/arth-shukla/mshab),
[pinned evaluator](https://github.com/arth-shukla/mshab/blob/e9ff3d23496d38e4431c8d913e147ffa007f7f72/mshab/evaluate.py),
[native wrappers](https://github.com/arth-shukla/mshab/tree/e9ff3d23496d38e4431c8d913e147ffa007f7f72/mshab/envs/wrappers),
and [compatible simulator commit](https://github.com/mani-skill/ManiSkill/tree/17121e3f96e3ee3ed0c03610b17f8bc2864617af).
