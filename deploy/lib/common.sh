# Sourced by deploy/friday. The configuration, and what every command needs.
#
# A setting is taken, in this order, from: the caller's environment; the configuration file
# (deploy/config.env, or the file FRIDAY_CONFIG names); the default below. deploy/config.example.env
# lists every setting with what it means.

FRIDAY_DEPLOY_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
FRIDAY_REPO=$(cd "$FRIDAY_DEPLOY_DIR/.." && pwd)

FRIDAY_SETTINGS=(
  FRIDAY_STATE_DIR FRIDAY_ASPIRE_DIR FRIDAY_ASPIRE_URL FRIDAY_FRAMEWORK_TREE FRIDAY_UV FRIDAY_PROFILE
  FRIDAY_RUN_ROOT FRIDAY_LEDGER FRIDAY_CLAUDE_CONFIG_DIR FRIDAY_HOST_PLANS FRIDAY_EXTRA_PATH
  FRIDAY_SAM3_HOST FRIDAY_SAM3_PORT FRIDAY_SAM3_URL FRIDAY_SAM3_GPU FRIDAY_SAM3_SESSION
  FRIDAY_PYROKI_HOST FRIDAY_PYROKI_PORT FRIDAY_PYROKI_URL FRIDAY_PYROKI_SESSION
  FRIDAY_MOTION_HOST FRIDAY_MOTION_PORT FRIDAY_MOTION_URL FRIDAY_MOTION_GPU FRIDAY_MOTION_SESSION
  FRIDAY_RENDER_GPU FRIDAY_HF_HOME FRIDAY_ROBOT_DESCRIPTIONS_CACHE FRIDAY_WARP_OVERLAY
  FRIDAY_START_TIMEOUT_S FRIDAY_REFERENCE_DIR FRIDAY_FROZEN_TREES FRIDAY_CAMPAIGN_DIR
  FRIDAY_LIBERO_CONFIG_PATH FRIDAY_LIBERO_OVERLAY FRIDAY_SAFELIBERO_LIBERO FRIDAY_GPU_GATE
  FRIDAY_GRASP_URL
)

die() { printf 'friday: %s\n' "$*" >&2; exit 1; }
say() { printf '%s\n' "$*"; }

load_config() {
  local name file
  local -A given=()
  for name in "${FRIDAY_SETTINGS[@]}"; do
    if [ -n "${!name+set}" ]; then given[$name]=${!name}; fi
  done
  file=${FRIDAY_CONFIG:-$FRIDAY_DEPLOY_DIR/config.env}
  FRIDAY_CONFIG_FILE=
  if [ -f "$file" ]; then
    # shellcheck disable=SC1090
    . "$file"
    FRIDAY_CONFIG_FILE=$file
  elif [ -n "${FRIDAY_CONFIG:-}" ]; then
    die "the configuration file FRIDAY_CONFIG names does not exist: $file"
  fi
  for name in "${!given[@]}"; do printf -v "$name" '%s' "${given[$name]}"; done

  # shellcheck disable=SC1091
  . "$FRIDAY_DEPLOY_DIR/pins/pins.env"

  : "${FRIDAY_STATE_DIR:=$HOME/friday-deploy}"
  # ASPIRE sits beside the clone of Friday, as at UIC: the repository's own notes and one of its tests look for it there.
  : "${FRIDAY_ASPIRE_DIR:=$(dirname "$FRIDAY_REPO")/ASPIRE-v1}"
  : "${FRIDAY_ASPIRE_URL:=$PIN_ASPIRE_URL}"
  : "${FRIDAY_FRAMEWORK_TREE:=$FRIDAY_REPO/friday_agent}"
  : "${FRIDAY_PROFILE:=$PIN_PROFILE}"
  # The pinned uv is kept in the state directory: a uv the machine already has is neither used nor replaced.
  : "${FRIDAY_UV:=$FRIDAY_STATE_DIR/bin/uv}"
  # The run root and the ledger of `deploy/friday dev`. No default: until 2026-12-09 the default was the run root and the
  # ledger of one earlier campaign on one machine. A campaign has its own (`deploy/friday campaign dev`, CAMPAIGN.md).
  : "${FRIDAY_RUN_ROOT:=}"
  : "${FRIDAY_LEDGER:=}"
  : "${FRIDAY_CLAUDE_CONFIG_DIR:=$HOME/friday-runs/claude-config}"
  : "${FRIDAY_HOST_PLANS:=}"
  : "${FRIDAY_EXTRA_PATH:=}"
  : "${FRIDAY_SAM3_HOST:=127.0.0.1}";   : "${FRIDAY_SAM3_PORT:=8114}";   : "${FRIDAY_SAM3_GPU:=0}"
  : "${FRIDAY_PYROKI_HOST:=127.0.0.1}"; : "${FRIDAY_PYROKI_PORT:=8116}"
  : "${FRIDAY_MOTION_HOST:=127.0.0.1}"; : "${FRIDAY_MOTION_PORT:=8118}"; : "${FRIDAY_MOTION_GPU:=0}"
  : "${FRIDAY_SAM3_URL:=http://$FRIDAY_SAM3_HOST:$FRIDAY_SAM3_PORT}"
  : "${FRIDAY_PYROKI_URL:=http://$FRIDAY_PYROKI_HOST:$FRIDAY_PYROKI_PORT}"
  : "${FRIDAY_MOTION_URL:=http://$FRIDAY_MOTION_HOST:$FRIDAY_MOTION_PORT}"
  : "${FRIDAY_SAM3_SESSION:=friday-sam3}"
  : "${FRIDAY_PYROKI_SESSION:=friday-pyroki}"
  : "${FRIDAY_MOTION_SESSION:=friday-curobo}"
  : "${FRIDAY_RENDER_GPU:=0}"
  : "${FRIDAY_HF_HOME:=$HOME/.cache/huggingface}"
  : "${FRIDAY_ROBOT_DESCRIPTIONS_CACHE:=}"
  : "${FRIDAY_WARP_OVERLAY:=}"
  : "${FRIDAY_START_TIMEOUT_S:=600}"
  : "${FRIDAY_REFERENCE_DIR:=$FRIDAY_STATE_DIR/reference}"
  # The read-only copies of the frozen versions: framework-<version> in this folder (README, "Framework versions and frozen bundles").
  : "${FRIDAY_FROZEN_TREES:=$HOME/friday-runs/run-trees}"
  # The directory of the campaign the `campaign` commands work on (deploy/CAMPAIGN.md). No default: a campaign is named.
  : "${FRIDAY_CAMPAIGN_DIR:=}"
  # Framework 0.55.0: the benchmark an episode is built on. The default is the pinned release's own (LIBERO-PRO). For a check of a
  # frozen bundle on SafeLIBERO (deploy/safelibero/README.md) a configuration names the benchmark's own path file, the overlay that
  # makes it the package `libero` of the episode's process, and the release's folder of the benchmark, whose plans then exist.
  : "${FRIDAY_LIBERO_CONFIG_PATH:=$FRIDAY_ASPIRE_DIR/.libero}"
  : "${FRIDAY_LIBERO_OVERLAY:=}"
  : "${FRIDAY_SAFELIBERO_LIBERO:=}"
  # Framework 0.55.0: a program of the operator's that is run before an episode or a check starts on the GPU (`dev episode|check
  # ... --launch`), with the command and the run root: it returns when the GPU has room, and keeps its own record of the wait.
  : "${FRIDAY_GPU_GATE:=}"
  # Framework 0.59.0: the address of a grasp-proposal service (Contact-GraspNet) that runs on this host. No default and nothing here
  # starts or stops one: a host that names it gives every episode a provider of `generate_grasps`, and an episode is refused while
  # the service is silent; a host that names none runs every episode as before, and its campaigns tell the roles so.
  : "${FRIDAY_GRASP_URL:=}"

  local index
  for name in FRIDAY_SAM3_GPU FRIDAY_MOTION_GPU FRIDAY_RENDER_GPU; do
    index=${!name}
    case "$index" in ''|*[!0-9]*) die "$name is the index of one GPU (a number): '$index'";; esac
  done
  for name in FRIDAY_SAM3_PORT FRIDAY_PYROKI_PORT FRIDAY_MOTION_PORT; do
    index=${!name}
    case "$index" in ''|*[!0-9]*) die "$name is a port number: '$index'";; esac
  done

  FRIDAY_LOG_DIR=$FRIDAY_STATE_DIR/logs
  FRIDAY_SRC=$FRIDAY_FRAMEWORK_TREE/src
  PY_LIBERO=$FRIDAY_ASPIRE_DIR/.venv-libero/bin/python
  PY_SAM3=$FRIDAY_ASPIRE_DIR/.venv-sam3/bin/python
  PY_PYROKI=$FRIDAY_ASPIRE_DIR/.venv-pyroki/bin/python
  PY_MOTION=$FRIDAY_ASPIRE_DIR/.venv-curobo/bin/python
  # The address the episode runner of framework 0.46.1 asks PyRoki at is a constant of its code.
  FRIDAY_PYROKI_URL_OF_THE_RUNNER=http://127.0.0.1:8116
}

# The settings as lines NAME=VALUE (deploy/friday env; also given to the Python checks).
print_settings() {
  local name
  for name in FRIDAY_REPO FRIDAY_CONFIG_FILE "${FRIDAY_SETTINGS[@]}"; do printf '%s=%s\n' "$name" "${!name}"; done
}

export_settings() {
  local name
  for name in FRIDAY_REPO FRIDAY_DEPLOY_DIR FRIDAY_CONFIG_FILE "${FRIDAY_SETTINGS[@]}"; do export "${name?}"; done
  local pin
  for pin in $(compgen -v PIN_); do export "${pin?}"; done
}

need() { command -v "$1" >/dev/null 2>&1 || die "$1 is not installed ($2)"; }

# A Python for the small scripts of this folder that need the standard library only: the machine's, or the libero environment's.
host_python() {
  local found; found=$(command -v python3 2>/dev/null || true)
  if [ -n "$found" ]; then printf '%s' "$found"; elif [ -x "$PY_LIBERO" ]; then printf '%s' "$PY_LIBERO"; else die "no python3 on the path and no libero environment yet"; fi
}

# Whether something listens on HOST:PORT (no request is made).
listening() {
  local host=$1 port=$2
  if command -v ss >/dev/null 2>&1; then
    ss -ltnH 2>/dev/null | awk -v port=":$port" 'substr($4, length($4) - length(port) + 1) == port { found = 1 } END { exit !found }'
  else
    (exec 3<>"/dev/tcp/$host/$port") 2>/dev/null
  fi
}

# PATH of a process started here: what the settings add, then the system's.
runtime_path() {
  if [ -n "$FRIDAY_EXTRA_PATH" ]; then printf '%s:/usr/bin:/bin' "$FRIDAY_EXTRA_PATH"; else printf '/usr/bin:/bin'; fi
}

# One line a shell can run again, from an argument list.
quoted() { local out; printf -v out '%q ' "$@"; printf '%s' "${out% }"; }
