# Friday's deployment entry point, the commands of a campaign: the Actor-Proposer-Curator learning loop from an empty shared library.
# Sourced by deploy/friday. The host's logic is in deploy/host/ (Python, run in the episode's environment on the CPU); this file gives it
# the places and the environment, and holds the three launches that are not CPU steps: a look (it renders), a batch of runs (the GPU
# and the three services) and a session of a role (the model client). deploy/CAMPAIGN.md is the guide.

campaign_usage() {
  cat <<'TEXT'
deploy/friday campaign COMMAND          (FRIDAY_CAMPAIGN_DIR names the campaign's directory, outside the repository)

 run state
  init --evaluator DIR [--experiment FILE] [--by WHO]
                                   make the campaign: its directory, run root, ledger, launchers (CPU; reads no earlier run). A
                                   campaign of its own (experiment.yaml names `campaign`: a name and three limits, each a number or
                                   null) gets its campaign.yaml and a ledger under its own name
  authorize --by WHO --note WHERE  the operator's ledger entries of the user's authorization, on the terms experiment.yaml names
  resume --by WHO --note WHY       the operator's entry that a ledger a session's end stopped (a usage limit that has reset) goes on
  ledger                           what the ledger holds
  register show|preview|library|write
                                   the empty library, and the registration of the sequence from experiment.yaml (`preview` prints the
                                   whole registration and writes nothing)

 the loop, one step at a time
  status                           where the sequence and the task that runs stand, and what is due
  do                               take the step that is due when it is a CPU step of the host (prepare, take, plan, settle);
                                   otherwise say which of the three launches below is due. It never starts one of them, and it
                                   closes no cycle.
  close                            close the cycle the driver has stopped, and put the boundary after its task (read the reason first)
  looks [--launch]                 make the looks that are due (GPU: a reset and a rendering, no service)
  runs [--launch] [--detach]       run the batch of episodes that is due (GPU and the three services)
  session [--launch]               start the session of a role that is prepared (the model client; ask for authorization first)

 the pieces `do` is made of
  seq STEP [ARGUMENT ...]          one step of friday_agent.sequence on this campaign
  step STEP [ARGUMENT ...]         one step of friday_agent.cycle_host on the task that runs (`step reuse_account DIR` writes the
                                   host's account of reuse from the raw records of the runs into DIR, outside every workspace)
  sheet show|write TASK_ID         the host's sheet of a task (CPU, the benchmark's own environment without rendering)
  scene START PLACEMENT.json       a relative scene request through the host's adapter of the simulator (CPU): feasible or not, and why
  look PLAN CASES CASE NAME [--launch]
  dev COMMAND [ARGUMENT ...]       friday_agent.development on this campaign (GPU=<index> or FRIDAY_RENDER_GPU for the rendering device)
  score RUN PLACED_FILE            the registered evaluator on one run (CPU)
  addendum show|write WHAT [--term NAME] [--limits FILE]
                                   name a change of the host's logic in an addendum of every open registration; `--term` adds a
                                   switch an open campaign may be given (`evidence_across_tasks`, framework 0.56.0;
                                   `selective_review`, framework 0.57.0, which goes with it; `function_scopes`,
                                   `shared_already` and `look_evidence`, framework 0.58.0); `--limits` (framework 0.58.0) raises
                                   what a session may use and how many a task may open, for the tasks registered after it
  forecast [--every N] [--as-of TASKS] [--of TASKS] [--json]
                                   what the campaign used, what a task cost, how near the sessions come to the lines they are
                                   stopped at, and the projection to its last task (read-only; exit status 3 with a warning)
  print dev|score|step             the command line a launcher resolves to; nothing is started
TEXT
}

campaign_places() {
  [ -n "${FRIDAY_CAMPAIGN_DIR:-}" ] || die "campaign: FRIDAY_CAMPAIGN_DIR names the campaign's directory (deploy/config.env, or the environment); deploy/CAMPAIGN.md"
  C_HOME=$FRIDAY_CAMPAIGN_DIR
  C_ROOT=$C_HOME/run-root
  C_LEDGER=$C_HOME/ledger.jsonl
  C_TOOLS=$C_HOME/tools
  C_LOGS=$C_HOME/logs
  [ -x "$PY_LIBERO" ] || die "the libero environment is not installed ($PY_LIBERO)"
}

campaign_made() { campaign_places; [ -f "$C_HOME/campaign.json" ] || die "campaign: no campaign at $C_HOME (deploy/friday campaign init)"; }

# The cleared environment of a CPU step of the host: no GPU is visible to anything started with it.
campaign_env() {
  local -a told=(env -i "HOME=$HOME" "PATH=$(runtime_path)" CUDA_VISIBLE_DEVICES= "LIBERO_CONFIG_PATH=$FRIDAY_ASPIRE_DIR/.libero" MUJOCO_GL=egl TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD=1)
  # Every setting as it is in force, so that a launch the host's tools start through this entry point (a look, a session of the
  # Actor, a batch) runs with the same settings, wherever they came from: the configuration file or the environment.
  local name
  for name in "${FRIDAY_SETTINGS[@]}"; do told+=("$name=${!name}"); done
  told+=("FRIDAY_CAMPAIGN_DIR=$C_HOME" "FRIDAY_DEPLOY_DIR=$FRIDAY_DEPLOY_DIR" "FRIDAY_CONFIG_FILE=$FRIDAY_CONFIG_FILE" "PYTHONPATH=$FRIDAY_SRC:$FRIDAY_DEPLOY_DIR/host")
  # The stand-ins of the CPU acceptance (deploy/checks/standin.py): named in the environment or nowhere.
  [ -z "${FRIDAY_STANDIN:-}" ] || told+=("FRIDAY_STANDIN=$FRIDAY_STANDIN" "FRIDAY_STANDIN_FIXTURE=${FRIDAY_STANDIN_FIXTURE:-}")
  printf '%s\0' "${told[@]}"
}

campaign_host() {  # campaign_host SCRIPT ARGUMENT...: a tool of deploy/host on the CPU
  local -a prefix; mapfile -d '' prefix < <(campaign_env)
  local script=$1; shift
  "${prefix[@]}" "$PY_LIBERO" -B "$FRIDAY_DEPLOY_DIR/host/$script.py" "$@"
}

# The tree an episode or a check of an arm runs from. The identity of a frozen bundle counts the code of the framework it was frozen
# with, so a run of an arm is made from the frozen copy of the version its frozen record names (host_only/dev/frozen-<label>.json)
# when that is not the version of the campaign's own tree. (The operator's rule of round 39, kept in round 40.)
campaign_tree_of() {  # campaign_tree_of COMMAND ARGUMENT...: prints the src directory to run from
  local command=$1; shift
  local session= name= label= previous= record= version= tree=
  if [ "$command" = episode ] || [ "$command" = check ]; then
    for word in "$@"; do
      case "$previous" in --session) session=$word ;; --name) name=$word ;; --label) label=$word ;; esac
      previous=$word
    done
    if [ "$command" = check ] && [ -n "$label" ]; then
      record=$C_ROOT/host_only/dev/frozen-$label.json
    elif [ -n "$session" ] && [ -n "$name" ]; then
      record=$(ls "$C_ROOT/host_only/dev/frozen-${name%%-*}-"*"-$session.json" 2>/dev/null | head -n 1 || true)
    fi
    if [ -n "$record" ] && [ -f "$record" ]; then
      version=$("$(host_python)" -c "import json,sys; print(json.load(open(sys.argv[1])).get('framework_version') or '')" "$record")
      tree=$FRIDAY_FROZEN_TREES/framework-$version
      if [ -n "$version" ] && [ "$version" != "$(campaign_tree_version)" ]; then
        [ -d "$tree/src/friday_agent" ] || die "campaign dev: $(basename "$record") names framework $version, and no frozen copy of it is at $tree (README, 'Framework versions and frozen bundles')"
        printf '%s' "$tree/src"; return 0
      fi
    fi
  fi
  printf '%s' "$FRIDAY_SRC"
}

campaign_tree_version() {
  sed -n 's/^FRAMEWORK_VERSION = "\(.*\)"$/\1/p' "$FRIDAY_SRC/friday_agent/__init__.py" | head -n 1
}

campaign_dev() {  # friday_agent.development on the campaign, as an episode is run
  local source; source=$(campaign_tree_of "$@")
  [ "$source" = "$FRIDAY_SRC" ] || say "campaign dev: $1 runs from $source" >&2
  local FRIDAY_SRC=$source
  # A campaign of its own (framework 0.48.0) has its configuration in its own directory: the ledger is opened with it and with no other.
  local -a named=()
  [ ! -f "$C_HOME/campaign.yaml" ] || named=(--campaign "$C_HOME/campaign.yaml")
  run_dev "$C_ROOT" "$FRIDAY_CLAUDE_CONFIG_DIR" "$C_LEDGER" "$@" "${named[@]}"
}

campaign_score() {  # campaign_score RUN PLACED_FILE: evaluation version 8 with what the task of the run's plan places, and the completion score
  local run=${1:-} placed=${2:-}
  { [ -n "$run" ] && [ -f "$placed" ]; } || die "campaign score RUN PLACED_FILE: not scored: '$run' (no file of what its task places: '$placed')"
  local reference=$C_ROOT/host_only/handling_reference.v4.json
  [ -f "$reference" ] || die "campaign score: the evaluator's reference is not in the run root ($reference)"
  run_py friday_agent.handling "$C_ROOT/host_only/$run" "$C_ROOT/public/$run" --reference "$reference" --evaluation-version 8 --placed "$placed" > /dev/null || say "handling (version 8) failed: $run"
  [ -e "$C_ROOT/host_only/$run/completion.json" ] || run_py friday_agent.completion_score "$C_ROOT/host_only/$run" "$C_ROOT/public/$run" > /dev/null || say "completion failed: $run"
  if [ -e "$C_ROOT/host_only/$run/handling.v8.json" ]; then say "scored: $run"; else return 1; fi
}

campaign_look() {  # one look-only reset: it renders on the GPU of the settings; no service is asked
  local -a told=(env -i "HOME=$HOME" "PATH=$(runtime_path)" "LIBERO_CONFIG_PATH=$FRIDAY_ASPIRE_DIR/.libero" TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD=1
                 MUJOCO_GL=egl PYOPENGL_PLATFORM=egl EGL_PLATFORM=device "CUDA_VISIBLE_DEVICES=$FRIDAY_RENDER_GPU" "MUJOCO_EGL_DEVICE_ID=$FRIDAY_RENDER_GPU"
                 "FRIDAY_CAMPAIGN_DIR=$C_HOME" "FRIDAY_CLAUDE_CONFIG_DIR=$FRIDAY_CLAUDE_CONFIG_DIR" "FRIDAY_DEPLOY_DIR=$FRIDAY_DEPLOY_DIR" "PYTHONPATH=$FRIDAY_SRC:$FRIDAY_DEPLOY_DIR/host"
                 "CAP_HARNESS_SAM3_URL=$FRIDAY_SAM3_URL" "FRIDAY_PYROKI_URL=$FRIDAY_PYROKI_URL" "FRIDAY_MOTION_URL=$FRIDAY_MOTION_URL")
  "${told[@]}" "$PY_LIBERO" -B "$FRIDAY_DEPLOY_DIR/host/look.py" "$@"
}

campaign_print() {
  campaign_places
  case "${1:-}" in
    dev)
      say "env -i HOME=\$HOME PATH=$(runtime_path) LIBERO_CONFIG_PATH=$FRIDAY_ASPIRE_DIR/.libero TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD=1 MUJOCO_GL=egl PYOPENGL_PLATFORM=egl EGL_PLATFORM=device CUDA_VISIBLE_DEVICES=$FRIDAY_RENDER_GPU MUJOCO_EGL_DEVICE_ID=$FRIDAY_RENDER_GPU CAP_HARNESS_SAM3_URL=$FRIDAY_SAM3_URL FRIDAY_MOTION_URL=$FRIDAY_MOTION_URL${FRIDAY_GRASP_URL:+ FRIDAY_GRASP_URL=$FRIDAY_GRASP_URL} PYTHONPATH=$FRIDAY_SRC $PY_LIBERO -B -m friday_agent.development COMMAND --run-root $C_ROOT --config-dir $FRIDAY_CLAUDE_CONFIG_DIR --ledger $C_LEDGER ..." ;;
    score)
      say "env -i HOME=\$HOME PATH=$(runtime_path) CUDA_VISIBLE_DEVICES= LIBERO_CONFIG_PATH=$FRIDAY_ASPIRE_DIR/.libero MUJOCO_GL=egl TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD=1 PYTHONPATH=$FRIDAY_SRC $PY_LIBERO -B -m friday_agent.handling $C_ROOT/host_only/RUN $C_ROOT/public/RUN --reference $C_ROOT/host_only/handling_reference.v4.json --evaluation-version 8 --placed PLACED_FILE" ;;
    step)
      say "env -i HOME=\$HOME PATH=$(runtime_path) CUDA_VISIBLE_DEVICES= LIBERO_CONFIG_PATH=$FRIDAY_ASPIRE_DIR/.libero MUJOCO_GL=egl TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD=1 PYTHONPATH=$FRIDAY_SRC $PY_LIBERO -B -m friday_agent.cycle_host --registration $C_ROOT/host_only/registration-TAG.json --run-root $C_ROOT --config-dir $FRIDAY_CLAUDE_CONFIG_DIR --ledger $C_LEDGER --tools $C_TOOLS --world $FRIDAY_DEPLOY_DIR/host/scene_world_pool.py STEP ..." ;;
    *) die "campaign print dev|score|step" ;;
  esac
}

campaign_main() {
  local command=${1:-help}; shift || true
  case "$command" in
    help|-h|--help) campaign_usage ;;
    init) campaign_places; campaign_host campaign_init init "$@" ;;
    authorize) campaign_made; campaign_host campaign_init authorize "$@" ;;
    ledger) campaign_made; campaign_host campaign_init ledger ;;
    resume) campaign_made; campaign_host campaign_init resume "$@" ;;
    register) campaign_made; campaign_host register "$@" ;;
    sheet) campaign_made; campaign_host sheet "$@" ;;
    addendum) campaign_made; campaign_host addendum "$@" ;;
    forecast) campaign_made; campaign_host forecast "$@" ;;
    status|do|close|seq|step|scene|looks|runs|session) campaign_made; campaign_host operate "$command" "$@" ;;
    look) campaign_made; campaign_look "$@" ;;
    dev) campaign_made; [ $# -ge 1 ] || die "campaign dev COMMAND [ARGUMENT ...]"; campaign_dev "$@" ;;
    score) campaign_made; campaign_score "$@" ;;
    print) campaign_print "$@" ;;
    *) die "campaign: unknown command '$command' (deploy/friday campaign help)" ;;
  esac
}
