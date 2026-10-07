#!/usr/bin/env bash
# Task 7 Step 3: scene 2, then scene 1, one Molmo client at a time.
cd /data/home/yanzezhang/Documents/RoboticAgent/Friday
L=outputs/pilot/observe_chain.log
echo "start $(date +%H:%M:%S)" > $L
pilot/run.sh python scripts/measure_observe.py --scene scene2 --layouts-from ../outputs/pilot/transfer_scene2 --out ../outputs/pilot/observe_scene2 > outputs/pilot/observe_scene2.log 2>&1
echo "scene2 exit $? $(date +%H:%M:%S)" >> $L
pilot/run.sh python scripts/measure_observe.py --scene scene1 --layouts-from ../outputs/pilot/transfer_v2 --out ../outputs/pilot/observe_scene1 > outputs/pilot/observe_scene1.log 2>&1
echo "scene1 exit $? $(date +%H:%M:%S)" >> $L
echo CHAIN_DONE >> $L
