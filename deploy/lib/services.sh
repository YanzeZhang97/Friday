# Sourced by deploy/friday. The three services of round 40: how each is started, asked and stopped.
#
#   sam3     ASPIRE's SAM3 service (segmentation), GPU, in ASPIRE's .venv-sam3
#   pyroki   ASPIRE's PyRoki service (inverse kinematics), CPU, in ASPIRE's .venv-pyroki
#   motion   Friday's motion service (friday_agent.motion_service: cuRobo planning and the check of a
#            proposed path), GPU, in ASPIRE's .venv-curobo with Friday's source on the path
#
# Each runs in a tmux session of its own, as at UIC, with the environment cleared but for what is
# written here. The command lines are those of round 40; only the device, the address and the paths
# come from the settings.

SERVICES=(sam3 pyroki motion)

service_define() {
  local name=$1 pythonpath
  S_NAME=$name
  S_LOG=$FRIDAY_LOG_DIR/$name.log
  case "$name" in
    sam3)
      S_SESSION=$FRIDAY_SAM3_SESSION; S_HOST=$FRIDAY_SAM3_HOST; S_PORT=$FRIDAY_SAM3_PORT; S_URL=$FRIDAY_SAM3_URL
      S_GPU=$FRIDAY_SAM3_GPU; S_PY=$PY_SAM3; S_CWD=$FRIDAY_ASPIRE_DIR
      S_CMD=(env -i "HOME=$HOME" "USER=${USER:-$(id -un)}" PATH=/usr/local/bin:/usr/bin:/bin PYTHONPATH=
             "CUDA_VISIBLE_DEVICES=$S_GPU" HF_HUB_OFFLINE=1 "HF_HOME=$FRIDAY_HF_HOME" TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD=1
             CAP_HARNESS_SERVICE_CONCURRENCY=1
             "$S_PY" -m cap_harness.providers.sam3.service --device cuda --host "$S_HOST" --port "$S_PORT")
      ;;
    pyroki)
      S_SESSION=$FRIDAY_PYROKI_SESSION; S_HOST=$FRIDAY_PYROKI_HOST; S_PORT=$FRIDAY_PYROKI_PORT; S_URL=$FRIDAY_PYROKI_URL
      S_GPU=; S_PY=$PY_PYROKI; S_CWD=$FRIDAY_STATE_DIR
      S_CMD=(env -i "HOME=$HOME" PATH=/usr/bin:/bin CUDA_VISIBLE_DEVICES= JAX_PLATFORMS=cpu)
      [ -z "$FRIDAY_ROBOT_DESCRIPTIONS_CACHE" ] || S_CMD+=("ROBOT_DESCRIPTIONS_CACHE=$FRIDAY_ROBOT_DESCRIPTIONS_CACHE")
      S_CMD+=("$S_PY" -m cap_harness.providers.pyroki.service --host "$S_HOST" --port "$S_PORT")
      ;;
    motion)
      S_SESSION=$FRIDAY_MOTION_SESSION; S_HOST=$FRIDAY_MOTION_HOST; S_PORT=$FRIDAY_MOTION_PORT; S_URL=$FRIDAY_MOTION_URL
      S_GPU=$FRIDAY_MOTION_GPU; S_PY=$PY_MOTION; S_CWD=$FRIDAY_STATE_DIR
      pythonpath=$FRIDAY_SRC
      [ -z "$FRIDAY_WARP_OVERLAY" ] || pythonpath=$FRIDAY_WARP_OVERLAY:$pythonpath
      S_CMD=(env -i "HOME=$HOME" PATH=/usr/bin:/bin "CUDA_VISIBLE_DEVICES=$S_GPU" CAP_HARNESS_SERVICE_CONCURRENCY=1
             "PYTHONPATH=$pythonpath"
             "$S_PY" -B -m friday_agent.motion_service --host "$S_HOST" --port "$S_PORT")
      ;;
    *) die "no such service: $name (one of: ${SERVICES[*]}, or all)" ;;
  esac
}

service_list() {  # the names a command was given: `all`, nothing, or some of the three
  if [ $# -eq 0 ] || [ "$1" = all ]; then printf '%s\n' "${SERVICES[@]}"; else printf '%s\n' "$@"; fi
}

gpu_line() {  # what nvidia-smi says of one device, or why it cannot
  local index=$1
  command -v nvidia-smi >/dev/null 2>&1 || { printf 'nvidia-smi is not installed'; return 1; }
  nvidia-smi -i "$index" --query-gpu=index,name,memory.used,memory.total,driver_version --format=csv,noheader 2>/dev/null \
    || { printf 'no GPU has the index %s' "$index"; return 1; }
}

service_print() {
  service_define "$1"
  printf 'cd %q && %s\n' "$S_CWD" "$(quoted "${S_CMD[@]}")"
}

service_start() {
  local name=$1 waited=0
  service_define "$name"
  [ -x "$S_PY" ] || die "$name: its environment is not installed ($S_PY). Run: deploy/friday install"
  need tmux "the services run in tmux sessions"
  if tmux has-session -t "=$S_SESSION" 2>/dev/null; then
    if listening "$S_HOST" "$S_PORT"; then say "$name: already running (tmux $S_SESSION, port $S_PORT)"; return 0; fi
    die "$name: the tmux session $S_SESSION exists and nothing listens on port $S_PORT yet. Look at $S_LOG, or stop it first."
  fi
  if listening "$S_HOST" "$S_PORT"; then
    die "$name: something else already listens on port $S_PORT. It was not started here and is not touched."
  fi
  if [ "$name" = sam3 ]; then weights_verify quick || die "sam3: the weights are not in place (deploy/friday weights verify)"; fi
  if [ "$name" = motion ] && [ ! -f "$FRIDAY_SRC/friday_agent/motion_service.py" ]; then die "motion: no framework source at $FRIDAY_SRC"; fi
  if [ -n "$S_GPU" ]; then
    local device
    device=$(gpu_line "$S_GPU") || die "$name: GPU $S_GPU cannot be used: $device"
    say "$name: GPU $S_GPU: $device"
  fi
  mkdir -p "$FRIDAY_LOG_DIR" "$FRIDAY_STATE_DIR"
  printf '\n=== %s started %s: %s\n' "$name" "$(date '+%F %T %Z')" "$(quoted "${S_CMD[@]}")" >> "$S_LOG"
  tmux new-session -d -s "$S_SESSION" -c "$S_CWD" "$(quoted "${S_CMD[@]}") >> $(quoted "$S_LOG") 2>&1"
  say "$name: started in tmux $S_SESSION at $(date '+%F %T %Z'); waiting for port $S_PORT (up to ${FRIDAY_START_TIMEOUT_S}s; log: $S_LOG)"
  while ! listening "$S_HOST" "$S_PORT"; do
    if ! tmux has-session -t "=$S_SESSION" 2>/dev/null; then
      tail -n 25 "$S_LOG" >&2
      die "$name: the process ended before it listened. The end of its log is above."
    fi
    [ "$waited" -lt "$FRIDAY_START_TIMEOUT_S" ] || die "$name: nothing listens on port $S_PORT after ${FRIDAY_START_TIMEOUT_S}s. It is left running; look at $S_LOG."
    sleep 3; waited=$((waited + 3))
  done
  say "$name: listening on $S_HOST:$S_PORT after ${waited}s"
}

service_stop() {
  local name=$1 waited=0
  service_define "$name"
  if ! tmux has-session -t "=$S_SESSION" 2>/dev/null; then
    if listening "$S_HOST" "$S_PORT"; then
      say "$name: no tmux session $S_SESSION, but something listens on port $S_PORT. It was not started here and is not touched."
      return 1
    fi
    say "$name: not running"
    return 0
  fi
  tmux kill-session -t "=$S_SESSION"
  while listening "$S_HOST" "$S_PORT" && [ "$waited" -lt 30 ]; do sleep 1; waited=$((waited + 1)); done
  if listening "$S_HOST" "$S_PORT"; then say "$name: tmux $S_SESSION is ended, but port $S_PORT still answers"; return 1; fi
  printf '=== %s stopped %s\n' "$name" "$(date '+%F %T %Z')" >> "$S_LOG" 2>/dev/null || true
  say "$name: stopped at $(date '+%F %T %Z')"
}

service_status() {
  local name=$1 session port
  service_define "$name"
  session=no; port=no
  tmux has-session -t "=$S_SESSION" 2>/dev/null && session=yes
  listening "$S_HOST" "$S_PORT" && port=yes
  printf '%-7s tmux %-14s %-3s  port %-5s %-3s  %s  device %s\n' "$name" "$S_SESSION" "$session" "$S_PORT" "$port" "$S_URL" "${S_GPU:-CPU}"
}

# One real request through the client an episode uses, from the environment an episode runs in. CPU on this side.
service_check() {
  local name=$1 url
  service_define "$name"
  [ -x "$PY_LIBERO" ] || die "the libero environment is not installed ($PY_LIBERO)"
  url=$S_URL
  local -a command=(env -i "HOME=$HOME" "PATH=$(runtime_path)" CUDA_VISIBLE_DEVICES= "PYTHONPATH=$FRIDAY_SRC" "$PY_LIBERO" -B
                    "$FRIDAY_DEPLOY_DIR/checks/check_$name.py" --url "$url")
  [ "$name" != sam3 ] || command+=(--image "$FRIDAY_ASPIRE_DIR/third_party/sam3/assets/images/truck.jpg")
  "${command[@]}"
}

# --- the weights of SAM3 (Hugging Face cache; the service reads it offline) ---------------------
weights_dir() { printf '%s/hub/models--%s' "$FRIDAY_HF_HOME" "${PIN_SAM3_REPO//\//--}"; }

weights_verify() {  # weights_verify quick|full
  local mode=${1:-full} root revision snapshot ok=0 file bytes digest
  root=$(weights_dir)
  if [ ! -f "$root/refs/main" ]; then say "weights: $root/refs/main is missing (the service resolves the branch main offline)"; return 1; fi
  revision=$(cat "$root/refs/main")
  snapshot=$root/snapshots/$revision
  [ "$revision" = "$PIN_SAM3_REVISION" ] || say "weights: note: refs/main is $revision; round 40 ran with $PIN_SAM3_REVISION (the files are compared below)"
  for file in sam3.pt config.json; do
    if [ ! -f "$snapshot/$file" ]; then say "weights: missing $snapshot/$file"; ok=1; continue; fi
    bytes=$(stat -L -c %s "$snapshot/$file")
    if [ "$file" = sam3.pt ]; then
      [ "$bytes" = "$PIN_SAM3_CHECKPOINT_BYTES" ] || { say "weights: sam3.pt has $bytes bytes, not $PIN_SAM3_CHECKPOINT_BYTES"; ok=1; }
    else
      [ "$bytes" = "$PIN_SAM3_CONFIG_BYTES" ] || { say "weights: config.json has $bytes bytes, not $PIN_SAM3_CONFIG_BYTES"; ok=1; }
    fi
    if [ "$mode" = full ]; then
      digest=$(sha256sum "$snapshot/$file" | cut -d' ' -f1)
      if [ "$file" = sam3.pt ]; then
        [ "$digest" = "$PIN_SAM3_CHECKPOINT_SHA256" ] || { say "weights: sam3.pt SHA-256 $digest, not $PIN_SAM3_CHECKPOINT_SHA256"; ok=1; }
      else
        [ "$digest" = "$PIN_SAM3_CONFIG_SHA256" ] || { say "weights: config.json SHA-256 $digest, not $PIN_SAM3_CONFIG_SHA256"; ok=1; }
      fi
    fi
  done
  [ "$ok" = 0 ] && [ "$mode" = full ] && say "weights: sam3.pt and config.json are in $snapshot with the sizes and SHA-256 of round 40"
  return "$ok"
}

weights_fetch() {  # needs a Hugging Face token whose account was granted access to the gated model
  [ -x "$FRIDAY_ASPIRE_DIR/.venv-sam3/bin/hf" ] || die "the sam3 environment is not installed (its hf client downloads the weights)"
  [ -n "${HF_TOKEN:-}" ] || die "set HF_TOKEN to a token of an account that was granted access to https://huggingface.co/$PIN_SAM3_REPO"
  local root; root=$(weights_dir)
  env -i "HOME=$HOME" PATH=/usr/bin:/bin "HF_HOME=$FRIDAY_HF_HOME" "HF_TOKEN=$HF_TOKEN" \
    "$FRIDAY_ASPIRE_DIR/.venv-sam3/bin/hf" download "$PIN_SAM3_REPO" sam3.pt config.json --revision "$PIN_SAM3_REVISION"
  mkdir -p "$root/refs"
  # The service asks for the branch main without the network; the download above was by commit and writes no branch.
  [ -f "$root/refs/main" ] || printf '%s' "$PIN_SAM3_REVISION" > "$root/refs/main"
  weights_verify full
}
