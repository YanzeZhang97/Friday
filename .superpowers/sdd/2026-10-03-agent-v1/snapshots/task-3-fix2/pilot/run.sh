#!/usr/bin/env bash
# Usage:  pilot/run.sh python scripts/run_dev_gate.py [args]      (run a script)
#         pilot/run.sh pytest tests -q                              (run tests; add PILOT_SLOW=1 for simulator tests)
# Environment is isolated from the login shell (ROS PYTHONPATH etc.). Select the GPU with PILOT_GPU (default 1).
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ASPIRE_ROOT="/data/home/yanzezhang/Documents/RoboticAgent/ASPIRE"
PY="$ASPIRE_ROOT/aspire/sim/.venv-libero/bin/python"
GPU="${PILOT_GPU:-1}"
cd "$HERE"
ENV=(env -i HOME="$HOME" USER="${USER:-}" PATH="/usr/local/bin:/usr/bin:/bin"
     PYTHONPATH="$HERE:$ASPIRE_ROOT" PYTHONUNBUFFERED=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
     MUJOCO_GL=egl CUDA_VISIBLE_DEVICES="$GPU" MUJOCO_EGL_DEVICE_ID="$GPU" PILOT_GPU="$GPU"
     TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD=1 PILOT_SLOW="${PILOT_SLOW:-0}" XLA_PYTHON_CLIENT_PREALLOCATE=false JAX_PLATFORMS=cpu)
case "${1:-}" in
  python) shift; exec "${ENV[@]}" "$PY" "$@" ;;
  pytest) shift; exec "${ENV[@]}" "$PY" -m pytest "$@" ;;
  *) echo "usage: run.sh python <script> [args] | run.sh pytest [args]" >&2; exit 2 ;;
esac
