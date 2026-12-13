#!/usr/bin/env bash
# Run one decoder variant: 2 warmup + 6 measured T2VA requests on the Pika 6-step model.
set -euo pipefail

VARIANT=${1:?usage: run_variant.sh <official|12layer|26layer>}
PORT=${PORT:-9399}
ROOT=${ROOT:-/mnt/share_space/c00825196/Project/pika-h3/pr10106_run_f84_pika}
OUT=$ROOT/out
LOGS=$ROOT/logs
HDR=$OUT/headers
MEDIA=$OUT/media
mkdir -p "$HDR" "$MEDIA" "$LOGS"

WARMUP=${WARMUP:-2}
MEASURED=${MEASURED:-6}
PROMPT='A red sports car drives along a coastal road at sunset, camera tracking smoothly, waves crashing on the rocks, cinematic lighting, high detail.'

req() {  # req <tag>
  local tag=$1
  local code
  code=$(curl -sS --max-time 1800 \
    -D "$HDR/${VARIANT}_${tag}.headers" \
    -X POST "http://127.0.0.1:${PORT}/v1/videos/sync" \
    -F "model=/mnt/weight/MiniMax-H3/FL2VA" \
    -F "prompt=${PROMPT}" \
    -F "width=1344" -F "height=768" -F "aspect_ratio=16:9" \
    -F "num_frames=124" -F "fps=24" \
    -F "num_inference_steps=6" -F "flow_shift=12.0" -F "seed=42" \
    -F 'extra_params={"task":"t2va","sampler":"renoise","audio_flow_shift":3.0}' \
    -o "$MEDIA/${VARIANT}_${tag}.mp4" \
    -w '%{http_code} %{size_download} %{time_total}')
  echo "$(date -Is) variant=${VARIANT} tag=${tag} http=$(echo "$code" | cut -d' ' -f1) bytes=$(echo "$code" | cut -d' ' -f2) wall_s=$(echo "$code" | cut -d' ' -f3)" | tee -a "$LOGS/${VARIANT}_requests.log"
}

echo "[run] variant=$VARIANT port=$PORT warmup=$WARMUP measured=$MEASURED"
VARIANT=$VARIANT PORT=$PORT setsid nohup bash "$ROOT/scripts/start_pika_variant.sh" \
  > "$LOGS/${VARIANT}_f84_pika.log" 2>&1 < /dev/null &
SERVER_PID=$!
echo "[run] server pid=$SERVER_PID"

cleanup() { kill -TERM "$SERVER_PID" 2>/dev/null || true; sleep 20; kill -9 "$SERVER_PID" 2>/dev/null || true; }
trap cleanup EXIT

for i in $(seq 1 180); do
  code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 2 "http://127.0.0.1:${PORT}/health" 2>/dev/null || true)
  if [ "$code" = "200" ]; then echo "[run] healthy after ~$((i*5))s"; break; fi
  if grep -qa "Traceback\|EngineCore failed" "$LOGS/${VARIANT}_f84_pika.log"; then
    echo "[run] startup error"; tail -40 "$LOGS/${VARIANT}_f84_pika.log"; exit 3
  fi
  sleep 5
done
code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 3 "http://127.0.0.1:${PORT}/health" 2>/dev/null || true)
[ "$code" = "200" ] || { echo "[run] never became healthy"; exit 4; }

for i in $(seq 1 "$WARMUP"); do req "warm${i}"; done
for i in $(seq 1 "$MEASURED"); do
  ( while :; do npu-smi info 2>/dev/null | grep -E '^\| [0-9] +[0-9] ' ; sleep 2; done ) > "$LOGS/${VARIANT}_hbm_meas${i}.log" 2>/dev/null &
  SAMPLER=$!
  req "m${i}"
  kill "$SAMPLER" 2>/dev/null || true
done

echo "[run] done $VARIANT"
