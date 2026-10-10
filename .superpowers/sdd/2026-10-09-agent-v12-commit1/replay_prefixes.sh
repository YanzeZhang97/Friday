#!/usr/bin/env bash
# Gate G-0 replay: the same six prefixes (112 scene-1 / 48 scene-2 states of B0, B1, B2) on the finished tree (REPLAY_SHA), every perception answer
# from the cache recorded by record_prefixes.sh; no server needed (EGL only). Run inside: tmux new-session -d -s cap-c1replay 'bash .../replay_prefixes.sh'
set -u; W=/data/home/yanzezhang/Documents/RoboticAgent/Friday; OUT=/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot
CACHE=$OUT/perception_cache_v11; TAG="sam3=aspire.sim.cap.serving.launch_sam3_server;molmo=allenai/Molmo2-8B"
export PILOT_GPU="${PILOT_GPU:-1}"
run() { $W/pilot/run.sh python scripts/run_agent.py --scene $1 --layouts-from $2 --out $OUT/c1gate_replay_$1_$3 --arm $3 --perturbations 3 --ask-cost 30 --yesno-weight 0.0 --limit $4 \
        --perception-cache $CACHE --cache-mode replay --tool-tag "$TAG" > $OUT/c1gate_replay_$1_$3.log 2>&1; rc=$?; echo "$(date '+%F %T') $1 $3 exit $rc"; }
echo "$(date '+%F %T') replay start (tree $(cd $W && git rev-parse --short HEAD))"
for R in ${RUNS:-scene2:B0 scene2:B1 scene2:B2 scene1:B0 scene1:B1 scene1:B2}; do S=${R%%:*}; A=${R##*:}      # RUNS="scene1:B2 ..." selects a subset
  if [ "$S" = scene2 ]; then run scene2 $OUT/transfer_scene2 $A 48; else run scene1 $OUT/transfer_v2 $A 112; fi
done
echo "$(date '+%F %T') replay done"
