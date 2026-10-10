#!/usr/bin/env bash
# Gate G-0 recording: the first 112 (scene 1) / 48 (scene 2) states of B0, B1, B2 on the Task-2 code (worktree at RECORD_SHA f139c9e),
# perception answers recorded by content hash. Run inside: tmux new-session -d -s cap-c1record 'bash .../record_prefixes.sh'
# One process at a time (one Molmo client). Needs SAM3 (:8114) and Molmo (:8122) up.
set -u; W=/data/home/yanzezhang/Documents/RoboticAgent/Friday-c1-record; OUT=/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot
CACHE=$OUT/perception_cache_v11; TAG="sam3=aspire.sim.cap.serving.launch_sam3_server;molmo=allenai/Molmo2-8B"
export PILOT_GPU="${PILOT_GPU:-1}"
run() { $W/pilot/run.sh python scripts/run_agent.py --scene $1 --layouts-from $2 --out $OUT/c1gate_record_$1_$3 --arm $3 --perturbations 3 --ask-cost 30 --yesno-weight 0.0 --limit $4 \
        --perception-cache $CACHE --cache-mode record --tool-tag "$TAG" > $OUT/c1gate_record_$1_$3.log 2>&1; rc=$?; echo "$(date '+%F %T') $1 $3 exit $rc"; }
echo "$(date '+%F %T') recording start (worktree $(cd $W && git rev-parse --short HEAD))"
for R in ${RUNS:-scene2:B0 scene2:B1 scene2:B2 scene1:B0 scene1:B1 scene1:B2}; do S=${R%%:*}; A=${R##*:}      # RUNS="scene1:B2 ..." selects a subset
  if [ "$S" = scene2 ]; then run scene2 $OUT/transfer_scene2 $A 48; else run scene1 $OUT/transfer_v2 $A 112; fi
done
echo "$(date '+%F %T') recording done"; du -sh $CACHE
