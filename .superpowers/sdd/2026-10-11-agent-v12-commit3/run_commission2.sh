#!/usr/bin/env bash
# Commission2 (Amendment 2 of docs/capability-agent-v12-predeclaration-amendments-B.md, 2026-10-12 09:54 CDT): the Commission-once arm on the loader fix
# of persist.Store.load_table (a read-only table of another module version takes the current declared priors for the routines its own block lacks).
# Both scenes one after the other (one Molmo client at a time), then the v1.2 report re-run with the Commission2 arm. Run from the repository root,
# only after the user's go (GPU: MuJoCo EGL on GPU 1, SAM3 :8114 on GPU 1, Molmo :8122 on GPU 0). Nothing under pilot/ is edited while this runs.
set -uo pipefail
cd "$(dirname "$0")/../../.."
LOG=outputs/pilot/commission2_chain.log
log() { echo "$(date '+%F %T') $*" | tee -a $LOG; }
log "commission2 start (persist.py $(sha1sum pilot/cap_pilot/agent/persist.py | cut -c1-12), HEAD $(git rev-parse --short HEAD))"
for S in scene2 scene1; do
  L=../outputs/pilot/transfer_scene2; [ $S = scene1 ] && L=../outputs/pilot/transfer_v2
  D=outputs/pilot/agent12_${S}_Commission2
  if [ -e $D ]; then log "refusing to overwrite $D"; exit 2; fi
  pilot/run.sh python scripts/run_agent.py --scene $S --layouts-from $L --out ../$D --perturbations 1 --arm B2 --store-init ../outputs/pilot/agent11_${S}_B2/store --memory-freeze > $D.log 2>&1
  rc=$?; log "Commission2 $S exit $rc (rows $(wc -l < $D/plans.eval.jsonl 2>/dev/null || echo 0))"
done
pilot/run.sh python scripts/analyze_agent12.py --prefix ../outputs/pilot/agent12 --v11-prefix ../outputs/pilot/agent11 --out ../outputs/pilot/agent12_report > outputs/pilot/agent12_report_commission2.log 2>&1
log "report re-run exit $? (outputs/pilot/agent12_report.{json,md})"
log "commission2 done"
