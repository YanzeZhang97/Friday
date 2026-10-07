#!/bin/sh
set -eu
umask 022
: "${HOME:=/tmp/sim-home}"
: "${XDG_CACHE_HOME:=/tmp/sim-cache}"
: "${XDG_RUNTIME_DIR:=/tmp/sim-runtime}"
export HOME XDG_CACHE_HOME XDG_RUNTIME_DIR
mkdir -p "$HOME" "$XDG_CACHE_HOME" "$XDG_RUNTIME_DIR"
chmod 700 "$XDG_RUNTIME_DIR"
mkdir -p "$HOME/.sapien"
if [ ! -e "$HOME/.sapien/physx" ]; then
    ln -s /opt/sim/physx "$HOME/.sapien/physx"
fi
exec "$@"
