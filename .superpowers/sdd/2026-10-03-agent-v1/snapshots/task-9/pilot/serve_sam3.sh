#!/usr/bin/env bash
# ASPIRE's SAM3 FastAPI server for the perception regime: start | stop | status.  tmux session cap-sam3, GPU $PILOT_GPU (1), port 8114.
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ASPIRE_ROOT="${ASPIRE_ROOT:-$(cd "$HERE/../../ASPIRE" && pwd)}"
GPU="${PILOT_GPU:-1}"; PORT="${SAM3_PORT:-8114}"; LOG="$HOME/.cache/cap_sam3.log"
health() { curl -s -o /dev/null -w '%{http_code}' --max-time 2 "http://127.0.0.1:$PORT/health"; }
case "${1:-status}" in
  start)
    [ "$(health)" = "404" ] && { echo "already up on $PORT"; exit 0; }
    tmux kill-session -t cap-sam3 2>/dev/null
    tmux new-session -d -s cap-sam3 "cd '$ASPIRE_ROOT' && env -i HOME='$HOME' USER='${USER:-}' PATH=/usr/local/bin:/usr/bin:/bin PYTHONPATH='$ASPIRE_ROOT' CUDA_VISIBLE_DEVICES=$GPU HF_HUB_OFFLINE=1 TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD=1 aspire/sim/.venv-libero/bin/python -m aspire.sim.cap.serving.launch_sam3_server --device cuda --port $PORT > '$LOG' 2>&1"
    for _ in $(seq 1 90); do sleep 2; [ "$(health)" = "404" ] && { echo "up on $PORT"; exit 0; }; done
    echo "did not come up, see $LOG"; exit 1 ;;
  stop) tmux kill-session -t cap-sam3 2>/dev/null && echo stopped || echo "not running" ;;
  status) [ "$(health)" = "404" ] && echo "up on $PORT" || echo "down" ;;
  *) echo "usage: $0 start|stop|status"; exit 2 ;;
esac
