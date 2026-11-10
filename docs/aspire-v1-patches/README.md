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
