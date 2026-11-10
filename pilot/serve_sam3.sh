#!/usr/bin/env bash
# SAM3 FastAPI server for the perception regime: start | stop | status.  tmux session cap-sam3, GPU $PILOT_GPU (1), port 8114.
# Since 2026-11-09 the server is ASPIRE v1.0's provider (cap_harness.providers.sam3.service, run from ../ASPIRE-v1/.venv-sam3, built by
# ASPIRE-v1/scripts/bootstrap_sam3.sh).  Same HTTP protocol as the old aspire.sim.cap.serving.launch_sam3_server that served the
# pilot's P regime (/segment, /segment_point; GET /health answers 404 when alive), same facebook/sam3 weights from the HF cache.
# Old server, if ever needed again:  ASPIRE_ROOT=../ASPIRE SAM3_PYTHON=$ASPIRE_ROOT/aspire/sim/.venv-libero/bin/python
#   SAM3_MODULE=aspire.sim.cap.serving.launch_sam3_server SAM3_PYTHONPATH=$ASPIRE_ROOT pilot/serve_sam3.sh start
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ASPIRE_ROOT="${ASPIRE_ROOT:-$(cd "$HERE/../../ASPIRE-v1" && pwd)}"
SAM3_PYTHON="${SAM3_PYTHON:-$ASPIRE_ROOT/.venv-sam3/bin/python}"
SAM3_MODULE="${SAM3_MODULE:-cap_harness.providers.sam3.service}"
GPU="${PILOT_GPU:-1}"; PORT="${SAM3_PORT:-8114}"; LOG="$HOME/.cache/cap_sam3.log"
health() { curl -s -o /dev/null -w '%{http_code}' --max-time 2 "http://127.0.0.1:$PORT/health"; }
case "${1:-status}" in
  start)
    [ "$(health)" = "404" ] && { echo "already up on $PORT"; exit 0; }
    [ -x "$SAM3_PYTHON" ] || { echo "no python at $SAM3_PYTHON (build it: ASPIRE-v1/scripts/bootstrap_sam3.sh)"; exit 1; }
    tmux kill-session -t cap-sam3 2>/dev/null
    tmux new-session -d -s cap-sam3 "cd '$ASPIRE_ROOT' && env -i HOME='$HOME' USER='${USER:-}' PATH=/usr/local/bin:/usr/bin:/bin PYTHONPATH='${SAM3_PYTHONPATH:-}' CUDA_VISIBLE_DEVICES=$GPU HF_HUB_OFFLINE=1 TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD=1 CAP_HARNESS_SERVICE_CONCURRENCY=1 '$SAM3_PYTHON' -m $SAM3_MODULE --device cuda --port $PORT > '$LOG' 2>&1"
    for _ in $(seq 1 90); do sleep 2; [ "$(health)" = "404" ] && { echo "up on $PORT"; exit 0; }; done
    echo "did not come up, see $LOG"; exit 1 ;;
  stop) tmux kill-session -t cap-sam3 2>/dev/null && echo stopped || echo "not running" ;;
  status) [ "$(health)" = "404" ] && echo "up on $PORT" || echo "down" ;;
  *) echo "usage: $0 start|stop|status"; exit 2 ;;
esac
