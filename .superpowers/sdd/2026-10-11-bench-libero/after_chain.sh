#!/usr/bin/env bash
# After the living-room chain (B-0052) ends: (1) one dev full-loop episode pair on the alphabet-soup task with --video for the user's pipeline video
# (user's decision 2026-10-11 ~22:45, "Wait for the chain please": no Molmo overlap); (2) the benchmark chain (page frozen 23:12 CDT). Log: outputs/pilot/after_chain.log.
set -uo pipefail
cd /data/home/yanzezhang/Documents/RoboticAgent/Friday
LOG=outputs/pilot/after_chain.log; CHAIN=outputs/pilot/agent12_chain.log
log() { echo "$(date '+%F %T') $*" | tee -a $LOG; }
log "waiting for 'chain done' in $CHAIN (pid $$)"
until grep -q "chain done" $CHAIN; do sleep 60; done
log "chain done seen"; sleep 30
# (1) the pipeline video episodes (dev states, never reported)
V=outputs/pilot/bench_libero_dev_video_full
pilot/run.sh python scripts/run_bench_libero.py --suites libero_object --tasks alphabet_soup --protocol L --seeds 1-2 --arm full-noask --dev --out ../$V --video ../$V/video > $V.log 2>&1
log "video episodes exit $?"
for d in $V/video/*/; do
  [ -f "$d/video_data.json" ] || continue
  n=$(basename "$d")
  pilot/run.sh python scripts/compose_pipeline_video.py "../$d" "../$V/pipeline_${n##*__}.mp4" >> $V.log 2>&1
  log "composed $n exit $?"
done
# (1b) Commission-once re-runs (amendment 1 of 2026-10-11 23:08 CDT: chain_v12.sh passed a store path relative to pilot/, so the arm crashed before its first
#      state in scene 2 and will in scene 1; no state ran, so the same arm name is kept; the failed directories are moved aside)
for S in scene2 scene1; do
  L=../outputs/pilot/transfer_scene2; [ $S = scene1 ] && L=../outputs/pilot/transfer_v2
  D=outputs/pilot/agent12_${S}_Commission
  if [ -d $D ] && [ ! -f $D/plans.eval.jsonl ]; then mv $D ${D}_FAILED_storepath; mv $D.log ${D}_FAILED_storepath.log 2>/dev/null; fi
  if [ ! -f $D/plans.eval.jsonl ]; then
    pilot/run.sh python scripts/run_agent.py --scene $S --layouts-from $L --out ../$D --perturbations 1 --arm B2 --store-init ../outputs/pilot/agent11_${S}_B2/store --memory-freeze > $D.log 2>&1
    rc=$?; log "Commission $S re-run exit $rc (rows $(wc -l < $D/plans.eval.jsonl 2>/dev/null || echo 0))"
  fi
done
# (2) the benchmark chain (hot start = the chain's scene 1 Full store)
if grep -q "scene1 Full exit 0" $CHAIN; then
  log "launching chain_bench.sh"
  PREDECLARATION_SHA1=278869eac805238d694e81b8f02e84f2e9b647c9 bash pilot/scripts/chain_bench.sh >> $LOG 2>&1
  log "chain_bench.sh exit $?"
else
  log "NOT launching the benchmark: 'scene1 Full exit 0' is missing from $CHAIN (the hot-start store is in question)"
fi
