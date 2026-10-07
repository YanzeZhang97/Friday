#!/usr/bin/env bash
set -u; cd /data/home/yanzezhang/Documents/RoboticAgent/Friday
K=3; YW=0.0
run() { pilot/run.sh python scripts/run_agent.py --scene $1 --layouts-from $2 --out ../outputs/pilot/agent_$1_$3 --arm $4 --perturbations $5 --ask-cost ${6:-30} --yesno-weight $YW > outputs/pilot/agent_$1_$3.log 2>&1; echo "$1 $3 exit $?"; }
for S in scene2 scene1; do
  L=../outputs/pilot/transfer_scene2; [ $S = scene1 ] && L=../outputs/pilot/transfer_v2
  run $S $L B0 B0 $K; run $S $L B1 B1 $K; run $S $L B2 B2 $K; run $S $L B2rep B2 $K
  for A in B2-noask B2-noobserve B2-noverify B2-fixed B2-frozen B2-noproactive; do run $S $L $A $A 1; done
  run $S $L ask3 B2 1 3; run $S $L ask10 B2 1 10; run $S $L ask100 B2 1 100
done
echo "chain done"
