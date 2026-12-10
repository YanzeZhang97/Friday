# Friday

A robot manipulation agent on NVlabs ASPIRE v1 and LIBERO. Offline model sessions write programs; the host
runs a frozen program with no model call during an episode; a host-side evaluator keeps the ground truth.
`PROJECT.md` (in Chinese) is the project's entry: goals, decisions and the current state.

## Run the system

`deploy/` is the single entry point for installing and running the system of round 40 (the three services
and the episode process) from a clone of this repository:

```bash
deploy/friday help
```

- [Deploying Friday](deploy/README.md): install, start, check and stop the services, CPU acceptance, the
  reference episode, what is kept outside Git.
- [Running the learning loop](deploy/CAMPAIGN.md): a campaign of the three roles from an empty shared
  library, from its run state to the hand-off of a released library into the next task
  (`deploy/friday campaign`), and its CPU acceptance.
- [The harness](friday_agent/README.md): the framework version by version, and how a round is operated.
- [Hand-over from UIC to GCP, 2026-12-09](deploy/HANDOFF.md).

What follows is the project's first subproject, a ManiSkill simulation in Docker (2026-10). It is kept as
it was written and is not needed to run the system above.

# Friday simulation

Headless **ManiSkill 3 + Fetch**, isolated from the future host-side agent. The single
Compose service is `sim`; no agent, ROS, model server, training stack, or RPC service
is included.

From this repository on the **Docker daemon's host**:

```bash
mkdir -p data/maniskill outputs
# On a new checkout, create .env with your numeric user/group and one GPU:
printf 'SIM_UID=%s\nSIM_GID=%s\nSIM_GPU=0\n' "$(id -u)" "$(id -g)" > .env
python3 sim/check_host.py
docker compose config --quiet
docker compose build sim
docker compose run --rm sim python prepare_assets.py
docker compose run --rm sim python validate_fetch.py
```

The supplied local `.env` already uses this user's UID/GID and GPU **1**, selected
because it had more free memory during validation. Leave it intact to reuse that
selection. `.env.example` documents the defaults; `.env` is ignored by Git.

Read [the simulation guide](docs/simulation.md) for mounts, versions, exact GPU and
development commands, evidence, and troubleshooting. The implementation follows
[the task specification](Prompt_Manage/sim.md).

## ManiSkill-HAB pretrained skills

Pick, Place, Open, Close, and Navigate inference runs alongside simulation in the **same `sim` service**.
Use the HAB overlay to select a separate, pinned native-runtime image; the base
ManiSkill 3.0.1 image, assets, and original commands above remain available.

```bash
mkdir -p data/checkpoints/mshab
docker compose -f compose.yaml -f compose.mshab.yaml build sim
docker compose -f compose.yaml -f compose.mshab.yaml run --rm sim python -m mshab_skills.prepare --suite all-skills
docker compose -f compose.yaml -f compose.mshab.yaml run --rm sim python -m mshab_skills.evaluate pick
docker compose -f compose.yaml -f compose.mshab.yaml run --rm sim python -m mshab_skills.evaluate place
for skill in open close; do
  for target in fridge kitchen_counter; do
    docker compose -f compose.yaml -f compose.mshab.yaml run --rm sim python -m mshab_skills.evaluate "$skill" --target "$target"
  done
done
docker compose -f compose.yaml -f compose.mshab.yaml run --rm sim python -m mshab_skills.evaluate navigate --batches 6
```

The manipulation default is six full 200-step episodes on small native training
samples: TidyHouse for Pick/Place, SetTable for Open/Close. Navigate uses one
TidyHouse environment, native early termination, and a 1,000-step maximum; the
command above runs six episodes. The suite covers seven RL checkpoints across
all five skill types, not every object/task/BC/diffusion variant. Omit
`--suite all-skills` to prepare only the original Pick/Place subset. Each run saves its actual successes **and
failures**, videos, actions, criteria, and dependency versions under `outputs/mshab/`.
Checkpoints persist in `data/checkpoints/mshab/`. There is no training or agent
service. The host-side agent is outside this stage.

See [HAB workflow and adapter](docs/mshab.md), [skill inventory](docs/mshab-inventory.md),
and [measured results for all five skills](docs/mshab-all-skills-validation.md) before using these policies in a
different scene or task sequence.
