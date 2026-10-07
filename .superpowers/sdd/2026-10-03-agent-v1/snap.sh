#!/usr/bin/env bash
# snap.sh LABEL  -- snapshot the reviewed source trees (Friday/ has no git). Prints the snapshot directory.
set -euo pipefail
W="$(cd "$(dirname "$0")" && pwd)"; R=/data/home/yanzezhang/Documents/RoboticAgent/Friday
D="$W/snapshots/$1"; rm -rf "$D"; mkdir -p "$D/pilot"
for p in pilot/cap_pilot pilot/scripts pilot/tests pilot/serve_molmo.sh pilot/serve_sam3.sh pilot/run.sh docs; do cp -r "$R/$p" "$D/$p"; done
find "$D" -name "__pycache__" -prune -exec rm -rf {} + 2>/dev/null || true
rm -rf "$D/docs/superpowers/plans" 2>/dev/null; echo "$D"
