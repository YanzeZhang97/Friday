#!/usr/bin/env bash
# v1.1 re-run of the agent v1 evaluation chain: the 26 runs of docs/capability-agent-v11-predeclaration.md (same arms, k, seeds, servers and ask costs as v1;
# the code is the post-run fix wave plus the parked `acted` fix). Outputs: outputs/pilot/agent11_<scene>_<arm>/ and .log; this script's own log: outputs/pilot/agent11_chain.log.
# One run at a time (one Molmo client). A failed run does not stop the chain (as in v1); its exit code is logged.
set -u; cd /data/home/yanzezhang/Documents/RoboticAgent/Friday
K=3; YW=0.0; P=agent11
run() { pilot/run.sh python scripts/run_agent.py --scene $1 --layouts-from $2 --out ../outputs/pilot/${P}_$1_$3 --arm $4 --perturbations $5 --ask-cost ${6:-30} --yesno-weight $YW > outputs/pilot/${P}_$1_$3.log 2>&1; echo "$(date '+%F %T') $1 $3 exit $?"; }
echo "$(date '+%F %T') chain start (K=$K YW=$YW prefix=$P)"
for S in scene2 scene1; do
  L=../outputs/pilot/transfer_scene2; [ $S = scene1 ] && L=../outputs/pilot/transfer_v2
  run $S $L B0 B0 $K; run $S $L B1 B1 $K; run $S $L B2 B2 $K; run $S $L B2rep B2 $K
  for A in B2-noask B2-noobserve B2-noverify B2-fixed B2-frozen B2-noproactive; do run $S $L $A $A 1; done
  run $S $L ask3 B2 1 3; run $S $L ask10 B2 1 10; run $S $L ask100 B2 1 100
done
echo "$(date '+%F %T') chain done"
