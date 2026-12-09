# Sourced by deploy/friday. What `friday install` does, a step at a time. Every step can be run again:
# what is already there and right is left as it is.
#
#   uv        the pinned uv, into the state directory
#   python    the pinned CPython, by uv
#   aspire    the checkout of ASPIRE v1 at the pinned commit, with Friday's one-line patch
#   libero    ASPIRE's environment of the simulator and of the episode process (.venv-libero)
#   sam3      ASPIRE's environment of the SAM3 service (.venv-sam3)
#   pyroki    ASPIRE's environment of the PyRoki service (.venv-pyroki)
#   motion    ASPIRE's cuRobo environment (.venv-curobo) with the pinned packages of round 40
#   assets    the robot model of the PyRoki service
#
# The three environments ASPIRE locks (libero, sam3, pyroki) are made by ASPIRE's own bootstrap
# scripts from its uv.lock. The cuRobo environment is not locked upstream; it is made here by the
# steps of ASPIRE's scripts/bootstrap_curobo.sh with every package pinned (pins/freeze-curobo.txt).

INSTALL_STEPS=(uv python aspire libero sam3 pyroki motion assets)

uv_ok() { [ -x "$FRIDAY_UV" ] && [ "$("$FRIDAY_UV" --version 2>/dev/null | awk '{print $2}')" = "$PIN_UV_VERSION" ]; }

install_uv() {
  if uv_ok; then say "uv: $PIN_UV_VERSION at $FRIDAY_UV"; return; fi
  [ ! -e "$FRIDAY_UV" ] || die "uv: $FRIDAY_UV is not uv $PIN_UV_VERSION. Remove it, or name another place with FRIDAY_UV."
  need curl "to download uv"; need tar "to unpack uv"
  local work; work=$(mktemp -d)
  say "uv: downloading $PIN_UV_VERSION"
  curl -fsSL -o "$work/$PIN_UV_TARBALL" "https://github.com/astral-sh/uv/releases/download/$PIN_UV_VERSION/$PIN_UV_TARBALL"
  printf '%s  %s\n' "$PIN_UV_TARBALL_SHA256" "$work/$PIN_UV_TARBALL" | sha256sum -c --quiet - || die "uv: the download does not have the pinned SHA-256"
  tar -xzf "$work/$PIN_UV_TARBALL" -C "$work"
  mkdir -p "$(dirname "$FRIDAY_UV")"
  install -m 755 "$work/${PIN_UV_TARBALL%.tar.gz}/uv" "$FRIDAY_UV"
  rm -rf "$work"
  uv_ok || die "uv: $FRIDAY_UV does not report version $PIN_UV_VERSION"
  say "uv: $PIN_UV_VERSION installed at $FRIDAY_UV"
}

python_path() { "$FRIDAY_UV" python find --no-project "$PIN_PYTHON_VERSION" 2>/dev/null; }

install_python() {
  uv_ok || die "python: uv is not installed (deploy/friday install uv)"
  local found; found=$(python_path || true)
  if [ -z "$found" ]; then
    say "python: installing CPython $PIN_PYTHON_VERSION with uv"
    "$FRIDAY_UV" python install "$PIN_PYTHON_VERSION"
    found=$(python_path) || die "python: uv does not find CPython $PIN_PYTHON_VERSION after installing it"
  fi
  [ "$("$found" -c 'import platform; print(platform.python_version())')" = "$PIN_PYTHON_VERSION" ] || die "python: $found is not $PIN_PYTHON_VERSION"
  say "python: $PIN_PYTHON_VERSION at $found"
}

# Why the checkout of ASPIRE is not the pinned one; nothing when it is.
aspire_refusals() {
  local dir=$FRIDAY_ASPIRE_DIR head changed digest
  [ -d "$dir/.git" ] || { say "no checkout at $dir"; return; }
  head=$(git -C "$dir" rev-parse HEAD)
  [ "$head" = "$PIN_ASPIRE_HEAD" ] || say "HEAD is $head, not $PIN_ASPIRE_HEAD"
  changed=$(git -C "$dir" status --porcelain --untracked-files=no | cut -c4- | tr '\n' ' ')
  [ "$changed" = "$PIN_ASPIRE_CHANGED_FILES " ] || say "the changed files are '${changed% }', not '$PIN_ASPIRE_CHANGED_FILES'"
  digest=$(git -C "$dir" diff HEAD | sha256sum | cut -d' ' -f1)
  [ "$digest" = "$PIN_ASPIRE_DIFF_SHA256" ] || say "the SHA-256 of 'git diff HEAD' is $digest, not $PIN_ASPIRE_DIFF_SHA256"
}

# The installer builds environments only in a checkout it made itself (recorded in the state directory),
# so that an existing checkout with its environments is never written by accident.
aspire_is_ours() { [ -f "$FRIDAY_STATE_DIR/aspire-checkout" ] && [ "$(cat "$FRIDAY_STATE_DIR/aspire-checkout")" = "$FRIDAY_ASPIRE_DIR" ]; }

install_aspire() {
  need git "to clone ASPIRE"
  local dir=$FRIDAY_ASPIRE_DIR refusals
  if [ ! -e "$dir" ]; then
    say "aspire: cloning $FRIDAY_ASPIRE_URL into $dir"
    mkdir -p "$(dirname "$dir")" "$FRIDAY_STATE_DIR"
    git clone --quiet "$FRIDAY_ASPIRE_URL" "$dir"
    git -C "$dir" checkout --quiet --detach "$PIN_ASPIRE_HEAD"
    git -C "$dir" apply "$FRIDAY_REPO/$PIN_ASPIRE_PATCH"
    printf '%s' "$dir" > "$FRIDAY_STATE_DIR/aspire-checkout"
  fi
  refusals=$(aspire_refusals)
  [ -z "$refusals" ] || die "aspire: $dir is not the pinned checkout: $refusals"
  if aspire_is_ours; then say "aspire: $dir is at ${PIN_ASPIRE_HEAD:0:7} with Friday's patch (made by this installer)"
  else say "aspire: $dir is at ${PIN_ASPIRE_HEAD:0:7} with Friday's patch (an existing checkout: used as it is, nothing is installed into it)"; fi
}

require_our_aspire() {
  [ -z "$(aspire_refusals)" ] || die "$1: the checkout of ASPIRE is not in place (deploy/friday install aspire)"
  aspire_is_ours || [ "${FRIDAY_INSTALL_INTO_EXISTING:-0}" = 1 ] || die "$1: $FRIDAY_ASPIRE_DIR was not made by this installer, so nothing is installed into it. To build its environments here all the same, set FRIDAY_INSTALL_INTO_EXISTING=1."
  uv_ok || die "$1: uv is not installed (deploy/friday install uv)"
  FRIDAY_PYTHON=$(python_path) || die "$1: CPython $PIN_PYTHON_VERSION is not installed (deploy/friday install python)"
}

# ASPIRE's own bootstrap script, with the pinned uv first on the path and the pinned interpreter.
bootstrap() {
  local script=$1; shift
  ( cd "$FRIDAY_ASPIRE_DIR" && env "PATH=$(dirname "$FRIDAY_UV"):$PATH" "CAP_HARNESS_PYTHON=$FRIDAY_PYTHON" "CAP_HARNESS_PROFILE=$FRIDAY_PROFILE" \
      "scripts/$script" "$@" )
}

install_libero() {
  require_our_aspire libero
  say "libero: ASPIRE's scripts/bootstrap_libero.sh (the submodules, .libero/config.yaml, uv sync --frozen)"
  bootstrap bootstrap_libero.sh --python "$FRIDAY_PYTHON"
}

install_sam3() {
  require_our_aspire sam3
  say "sam3: ASPIRE's scripts/bootstrap_sam3.sh"
  bootstrap bootstrap_sam3.sh --profile "$FRIDAY_PROFILE"
}

install_pyroki() {
  require_our_aspire pyroki
  say "pyroki: ASPIRE's scripts/bootstrap_pyroki.sh"
  bootstrap bootstrap_pyroki.sh --profile "$FRIDAY_PROFILE"
}

install_motion() {
  require_our_aspire motion
  local dir=$FRIDAY_ASPIRE_DIR venv=$FRIDAY_ASPIRE_DIR/.venv-curobo cache=$FRIDAY_ASPIRE_DIR/.uv-cache actual
  say "motion: the cuRobo environment with the pinned packages of round 40 (pins/freeze-curobo.txt)"
  git -C "$dir" submodule update --init third_party/curobo
  actual=$(git -C "$dir/third_party/curobo" rev-parse HEAD)
  [ "$actual" = "$PIN_SUBMODULE_CUROBO" ] || die "motion: third_party/curobo is at $actual, not $PIN_SUBMODULE_CUROBO"
  mkdir -p "$cache"
  UV_CACHE_DIR=$cache "$FRIDAY_UV" venv --allow-existing --python "$FRIDAY_PYTHON" "$venv"
  UV_CACHE_DIR=$cache "$FRIDAY_UV" pip install --python "$venv/bin/python" --no-deps -r "$FRIDAY_DEPLOY_DIR/pins/freeze-curobo.txt"
  UV_CACHE_DIR=$cache "$FRIDAY_UV" pip install --python "$venv/bin/python" --no-deps --editable "$dir/third_party/curobo"
  UV_CACHE_DIR=$cache "$FRIDAY_UV" pip install --python "$venv/bin/python" --no-deps --editable "$dir"
  env -i "HOME=$HOME" PATH=/usr/bin:/bin CUDA_VISIBLE_DEVICES= "PYTHONPATH=$FRIDAY_SRC" "$venv/bin/python" -B - <<'PY'
import importlib.metadata as metadata

import curobo
import torch
import warp

import cap_harness
import friday_agent.motion_service as service

print(f"motion: torch {torch.__version__}, warp {warp.config.version}, curobo {metadata.version('nvidia_curobo')}, service {service.__file__}")
PY
}

robot_cache() { if [ -n "$FRIDAY_ROBOT_DESCRIPTIONS_CACHE" ]; then printf '%s' "$FRIDAY_ROBOT_DESCRIPTIONS_CACHE"; else printf '%s/.cache/robot_descriptions' "$HOME"; fi; }

install_assets() {
  [ -x "$PY_PYROKI" ] || die "assets: the pyroki environment is not installed"
  need git "robot_descriptions clones the robot model"
  local -a command=(env -i "HOME=$HOME" PATH=/usr/bin:/bin CUDA_VISIBLE_DEVICES= JAX_PLATFORMS=cpu)
  [ -z "$FRIDAY_ROBOT_DESCRIPTIONS_CACHE" ] || command+=("ROBOT_DESCRIPTIONS_CACHE=$FRIDAY_ROBOT_DESCRIPTIONS_CACHE")
  say "assets: the robot model of the PyRoki service ($PIN_ROBOT_DESCRIPTION; cloned once into $(robot_cache))"
  "${command[@]}" "$PY_PYROKI" -B -c "from robot_descriptions.loaders.yourdfpy import load_robot_description as load; robot = load('$PIN_ROBOT_DESCRIPTION'); print('assets: joints', len(robot.robot.joints))"
  local commit; commit=$(git -C "$(robot_cache)/$PIN_ROBOT_DESCRIPTION_REPO" rev-parse HEAD)
  [ "$commit" = "$PIN_ROBOT_DESCRIPTION_COMMIT" ] || die "assets: $PIN_ROBOT_DESCRIPTION_REPO is at $commit, not $PIN_ROBOT_DESCRIPTION_COMMIT"
  say "assets: $PIN_ROBOT_DESCRIPTION_REPO at ${PIN_ROBOT_DESCRIPTION_COMMIT:0:7}"
}

install_steps() {
  local step
  if [ $# -eq 0 ] || [ "$1" = all ]; then set -- "${INSTALL_STEPS[@]}"; fi
  for step in "$@"; do
    case " ${INSTALL_STEPS[*]} " in *" $step "*) ;; *) die "install: no such step: $step (one of: ${INSTALL_STEPS[*]}, or all)";; esac
  done
  for step in "$@"; do
    say "--- install $step ($(date '+%F %T %Z'))"
    "install_$step"
  done
  say "--- install done ($(date '+%F %T %Z')). Next: deploy/friday doctor"
}
