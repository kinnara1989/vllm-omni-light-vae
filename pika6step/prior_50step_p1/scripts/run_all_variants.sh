#!/usr/bin/env bash
# Sequentially run T2VA evidence for official / 12layer / 26layer.
# Each variant: start PR-code service on 0-7:9399 -> wait health -> generate ->
# stop service -> wait for NPU to free. Results under ./pr10106_evidence.
set -uo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
cd "$HERE"
OUT=${OUT:-./pr10106_evidence}
PORT=${PORT:-9399}
PY=${PYTHON:-/usr/local/python3.12.13/bin/python3}
mkdir -p logs "$OUT"

stop_service() {
  local pid=${1:-}
  [ -n "$pid" ] && kill -TERM "$pid" 2>/dev/null
  for _ in $(seq 1 30); do
    [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null || break
    sleep 2
  done
  [ -n "$pid" ] && kill -KILL "$pid" 2>/dev/null
  pkill -f "vllm serve .*--port ${PORT}" 2>/dev/null
  for _ in $(seq 1 20); do
    code=$(curl -s -m 2 -o /dev/null -w "%{http_code}" "http://127.0.0.1:${PORT}/health" 2>/dev/null || echo 000)
    [ "$code" != "200" ] && break
    sleep 3
  done
  sleep 5
}

rc_all=0
for V in official 12layer 26layer; do
  echo "===== [${V}] start $(date '+%F %T') ====="
  nohup env VARIANT="$V" PORT="$PORT" "${HERE}/start_variant.sh" > "logs/${V}.log" 2>&1 &
  PID=$!
  echo "$PID" > "logs/${V}.pid"

  ok=0
  for i in $(seq 1 72); do
    code=$(curl -s -m 3 -o /dev/null -w "%{http_code}" "http://127.0.0.1:${PORT}/health" 2>/dev/null || echo 000)
    if [ "$code" = "200" ]; then ok=1; echo "[${V}] healthy after ~$((i*10))s"; break; fi
    if grep -q "Traceback (most recent call last)" "logs/${V}.log" 2>/dev/null; then echo "[${V}] traceback during startup"; break; fi
    sleep 10
  done

  if [ "$ok" != "1" ]; then
    echo "[${V}] FAILED to become healthy" >&2
    tail -40 "logs/${V}.log" >&2
    stop_service "$PID"
    rc_all=1
    continue
  fi

  "$PY" run_t2va_evidence.py --variant "$V" --endpoint "http://127.0.0.1:${PORT}" --outdir "$OUT"
  rc=$?
  echo "[${V}] evidence rc=${rc}"
  [ "$rc" -ne 0 ] && rc_all=1

  stop_service "$PID"
  echo "===== [${V}] done $(date '+%F %T') ====="
done

echo "===== summary ====="
"$PY" run_t2va_evidence.py --summary --outdir "$OUT"
echo "ALL DONE rc=${rc_all} out=$(cd "$OUT" && pwd)"
