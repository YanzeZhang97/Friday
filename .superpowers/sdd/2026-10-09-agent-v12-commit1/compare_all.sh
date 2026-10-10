#!/usr/bin/env bash
# Usage: compare_all.sh record|replay|pair ; every pair must print IDENTICAL.
#   record: each recording run vs the v1.1 run (prefix mode, cross-version)        -> the servers and the transport
#   replay: each replay run vs the v1.1 run (prefix mode, cross-version)           -> the whole chain against October
#   pair:   each replay run vs its own recording (full mode incl. store files, cross-version, --record-replay) -> the refactor
set -u; cd /data/home/yanzezhang/Documents/RoboticAgent/Friday; K=$1; fail=0
for S in scene2 scene1; do for A in B0 B1 B2; do
  if [ "$K" = pair ]; then
    pilot/run.sh python scripts/compare_equiv.py --a ../outputs/pilot/c1gate_replay_${S}_${A} --b ../outputs/pilot/c1gate_record_${S}_${A} --cross-version --record-replay --out ../outputs/pilot/c1gate_replay_${S}_${A}.vs_record.json || fail=1
  else
    pilot/run.sh python scripts/compare_equiv.py --a ../outputs/pilot/c1gate_${K}_${S}_${A} --b ../outputs/pilot/agent11_${S}_${A} --prefix --cross-version --out ../outputs/pilot/c1gate_${K}_${S}_${A}.compare.json || fail=1
  fi
done; done
echo "compare $K: $([ $fail = 0 ] && echo ALL IDENTICAL || echo SOME DIFFERENT)"; exit $fail
