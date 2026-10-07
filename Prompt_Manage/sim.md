Build the initial robotics simulation Docker environment in the current repository and validate it by actually running the simulation. Proceed autonomously with routine implementation decisions.

**Project context**

I am developing an LLM-based embodied agent for task planning, skill execution and improvement, execution monitoring, and reusable planning experience.

The agent will run directly on the host in its own Python environment. The simulation will run inside Docker, using **ManiSkill 3 + Fetch**.

This stage covers the simulation image, Docker Compose configuration, persistent mounts, a minimal Fetch validation script, and documentation. Agent implementation, HTTP/RPC services, model-serving infrastructure, ROS 2, and training pipelines are outside the current scope.

**Requirements**

1. **Inspect the repository and host environment first.**

   Read applicable `AGENTS.md` instructions, inspect the repository structure and existing Git changes, and preserve existing work.

   Check the operating system, CPU architecture, Docker, Docker Compose, NVIDIA GPU and driver, and GPU access from containers. Select compatible dependencies based on the actual environment rather than assuming particular CUDA, Python, or PyTorch versions.

   If this machine is not the target NVIDIA GPU host, complete the configuration and checks that are possible, then clearly identify which validation steps must run on the target machine.

2. **Use official documentation and pin compatible dependencies.**

   Check the current ManiSkill/SAPIEN installation instructions, Docker configuration, and Fetch support. Select a compatible combination and pin key dependency versions. Pin commits for components installed from source repositories.

   Record the versions actually installed. Official Dockerfiles may serve as references, but verify their suitability for this host.

   Host driver upgrades and Docker daemon changes are outside this task. Report missing host prerequisites precisely, while completing the remaining project work.

3. **Create one Docker Compose service named `sim`.**

   Include ManiSkill, SAPIEN, Fetch runtime dependencies, and the tools needed to save images, depth data, and videos.

   Support headless execution, GPU simulation, and Vulkan rendering. Make GPU selection configurable and use one selected GPU by default.

   Configure the necessary NVIDIA driver capabilities and graphics libraries. A successful `nvidia-smi` command does not constitute successful rendering validation.

4. **Use bind mounts for development code and persistent data.**

   Adapt the following layout to the repository’s existing conventions:

   | Content                                            | Example host directory | Container path   |
   | -------------------------------------------------- | ---------------------- | ---------------- |
   | Simulation code and validation scripts             | `./sim`                | `/workspace/sim` |
   | Downloaded ManiSkill assets                        | `./data/maniskill`     | `/assets`        |
   | Logs, images, depth data, videos, and trajectories | `./outputs`            | `/outputs`       |

   Set `MS_ASSET_DIR` to the mounted asset directory.

   Code edits on the host should be visible inside the container without rebuilding the image. Downloaded assets and outputs must survive container removal and image rebuilds.

   Keep installed Python packages and system libraries inside the image. Avoid masking installed packages or required image files with an empty host mount. Bind mounts do not automatically export existing container files.

   Ensure host users can read and manage generated files. Exclude large assets, outputs, and unrelated files from the Docker build context.

   Here, “host” means the machine running the Docker daemon. If Docker runs on a remote GPU server, these directories are on that server.

5. **Provide a separate, repeatable asset preparation command.**

   Download only the resources required for the minimal Fetch validation. Reuse existing downloads and provide clear errors if asset preparation fails.

   Do not download large demonstration datasets, pretrained models, or the full ManiSkill-HAB setup at this stage.

6. **Implement a real Fetch validation script.**

   Prefer a built-in environment that explicitly supports Fetch in the selected ManiSkill version. Do not assume that a Panda task supports Fetch simply by changing the robot name.

   If the available environment requires excessive assets, implement a minimal test scene with a ground plane and a few objects.

   Completing a manipulation task is not required. The script must verify:

   * Fetch loads successfully; record the joint names, control mode, and available robot cameras.
   * The base can move forward and turn, and the arm can execute a small motion through normal control commands and simulation stepping.
   * Actual robot state changes confirm that the commands took effect.
   * RGB and depth observations can be obtained from robot-mounted cameras.
   * Images contain meaningful scene content and depth observations contain valid measurements.
   * An RGB image, raw depth data, and a short simulation video are saved to the mounted output directory.
   * The environment closes cleanly.

   Do not use direct robot pose assignment as evidence of successful action execution.

   Report GPU simulation and visual rendering as separate checks. If CPU fallback is used, identify it explicitly; it does not satisfy the GPU simulation check.

7. **Run the build and validation, and preserve the evidence.**

   Actually build the image and run the validation wherever hardware and permissions permit. Diagnose and fix issues encountered.

   Save a readable report containing device information, dependency versions, environment name, control mode, camera information, executed step count, individual check results, and output file paths.

   Validation failures should produce clear errors and a nonzero exit code. Mark checks that were not executed as “not verified.”

8. **Document the workflow and deliver the implementation.**

   Organize the Dockerfile, Compose configuration, `.dockerignore`, dependency specifications, and scripts according to the repository’s conventions.

   Document exact commands for:

   * Building the image.
   * Preparing the minimum required assets.
   * Running the Fetch validation.
   * Selecting a GPU.
   * Entering the development container.
   * Locating generated outputs.
   * Stopping and removing containers while preserving persistent data.

   Explain the mount layout, tested versions, and known limitations.

**Final handoff**

Report the files created or modified, selected dependency versions, checks actually passed, output locations, and remaining blockers.

If permissions, hardware, or network access prevent completion, finish the other feasible work and provide the precise blocker and the next command or action needed. Do not report unexecuted validation as successful.

**Official references**

* https://github.com/mani-skill/ManiSkill
* https://maniskill.readthedocs.io/
* https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/
