#!/usr/bin/env bash
# Re-run arms of pre-declaration Amendment A-1 (2026-10-14, Agent A): Full2 (k = 3) and A0-2 (k = 1, `--recovery off`), scene 2 then scene 1, on
# commit 4 (module version 11bab11fd0d2). One Molmo client at a time; the servers as they run (SAM3 :8114 on GPU 1, Molmo :8122 on GPU 0; nothing
# restarted). Run from the repository root after commit 4 is on `main` and Commission2 has ended. Refuses to overwrite an existing arm directory; a
# driver crash is logged and the chain goes on to the next arm (reported, never re-run under the same name). Log: outputs/pilot/rerun_c4_chain.log.
set -uo pipefail
cd "$(dirname "$0")/../../.."
LOG=outputs/pilot/rerun_c4_chain.log
log() { echo "$(date '+%F %T') $*" | tee -a $LOG; }
EXPECT="11bab11fd0d2"
log "rerun start (HEAD $(git rev-parse --short HEAD), expected module version $EXPECT)"
run() {  # run <scene> <arm> <perturbations> <flags...>
  local S=$1 N=$2 K=$3; shift 3
  local L=../outputs/pilot/transfer_scene2; [ $S = scene1 ] && L=../outputs/pilot/transfer_v2
  local D=outputs/pilot/agent12_${S}_${N}
  if [ -e $D ]; then log "refusing to overwrite $D"; return 2; fi
  pilot/run.sh python scripts/run_agent.py --scene $S --layouts-from $L --out ../$D --perturbations $K --arm B2 "$@" > $D.log 2>&1
  local rc=$?
  local V=$(python3 -c "import json,sys; print(json.load(open('$D/meta.json'))['version'])" 2>/dev/null || echo "?")
  log "$S $N exit $rc (rows $(wc -l < $D/plans.eval.jsonl 2>/dev/null || echo 0); module version $V, expected $EXPECT)"
}
for S in scene2 scene1; do
  run $S Full2 3
done
for S in scene2 scene1; do
  run $S A02 1 --recovery off
done
python3 -I .superpowers/sdd/2026-10-14-agent-v12-commit4/compare_rerun.py --out outputs/pilot/agent12_rerun_c4.json > outputs/pilot/agent12_rerun_c4.txt 2>&1
log "compare exit $? (outputs/pilot/agent12_rerun_c4.{json,txt})"
log "rerun done"
