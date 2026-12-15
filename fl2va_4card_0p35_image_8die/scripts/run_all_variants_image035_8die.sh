#!/usr/bin/env bash
# Sequentially run file-backed FL2VA (4 cards / 8 dies) on the vLLM-Omni 0.35 tree for official / 12layer / 26layer.
set -uo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
cd "$HERE"
PORT=${PORT:-9403}
OUT=${OUT:-./evidence_image035}
PY=${PYTHON:-/usr/local/python3.12.13/bin/python3}
LOGS=${LOGS:-./logs_image035}
mkdir -p "$LOGS" "$OUT"

CHIPS=${ASCEND_RT_VISIBLE_DEVICES:-2,3,4,5,6,7,8,9}

stop_service() {
  local pid=${1:-}
  [ -n "$pid" ] && kill -TERM "$pid" 2>/dev/null
  for _ in $(seq 1 40); do
    [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null || break
    sleep 3
  done
  [ -n "$pid" ] && kill -KILL "$pid" 2>/dev/null
  pkill -f "vllm serve .*--port ${PORT}" 2>/dev/null
  for _ in $(seq 1 30); do
    code=$(curl -s -m 2 -o /dev/null -w "%{http_code}" "http://127.0.0.1:${PORT}/health" 2>/dev/null || echo 000)
    [ "$code" != "200" ] && break
    sleep 4
  done
  sleep 8
}

for V in official 12layer 26layer; do
  echo "===== [${V}] start $(date '+%F %T') ====="
  ASCEND_RT_VISIBLE_DEVICES="$CHIPS" VARIANT="$V" PORT="$PORT" \
    nohup "$HERE/start_variant_image035_8die.sh" > "$LOGS/${V}.log" 2>&1 &
  PID=$!
  echo "$PID" > "$LOGS/${V}.pid"

  ok=0
  for i in $(seq 1 120); do
    code=$(curl -s -m 3 -o /dev/null -w "%{http_code}" "http://127.0.0.1:${PORT}/health" 2>/dev/null || echo 000)
    if [ "$code" = "200" ]; then ok=1; echo "[${V}] healthy after ~$((i*10))s"; break; fi
    if ! kill -0 "$PID" 2>/dev/null; then
      echo "[${V}] launcher exited during startup" >&2; break
    fi
    sleep 10
  done

  if [ "$ok" != "1" ]; then
    echo "[${V}] FAILED to become healthy" >&2
    tail -60 "$LOGS/${V}.log" >&2
    stop_service "$PID"
    continue
  fi

  case "$V" in
    official) DP="" ;;
    12layer)  DP=/mnt/weight/lightx2v/LightVAE/lightvae-lite-h3-decoder.safetensors ;;
    26layer)  DP=/mnt/weight/light-vae ;;
  esac
  "$PY" run_fl2va_evidence.py --variant "$V" --endpoint "http://127.0.0.1:${PORT}" \
    --outdir "$OUT" --decoder-path "$DP"
  echo "[${V}] evidence rc=$?"

  stop_service "$PID"
  echo "===== [${V}] done $(date '+%F %T') ====="
done
echo "ALL DONE $(date '+%F %T')"
