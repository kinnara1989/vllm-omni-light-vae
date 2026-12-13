#!/usr/bin/env bash
# PR #10106 @ f84ef9992 + Pika-H3-Flex 6-step (renoise) on chips 0-7, port 9399.
set -euo pipefail

source /usr/local/Ascend/ascend-toolkit/set_env.sh 2>/dev/null || true
export PATH=/usr/local/python3.12.13/bin:$PATH
VLLM_BIN=${VLLM_BIN:-/usr/local/python3.12.13/bin/vllm}

PR_CODE=${PR_CODE:-/mnt/share_space/c00825196/Project/pika-h3/pr10106_code_f84}
SHIM=${SHIM:-/mnt/share_space/c00825196/Project/pika-h3/pr10106_evidence/runtime_shim}
export PYTHONPATH="$PR_CODE:$SHIM:${PYTHONPATH:-}"

export ASCEND_RT_VISIBLE_DEVICES=${ASCEND_RT_VISIBLE_DEVICES:-0,1,2,3,4,5,6,7}
export VLLM_WORKER_MULTIPROC_METHOD=spawn
export VLLM_OMNI_VIDEO_SYNC_TIMEOUT=7200
export VLLM_OMNI_PRINT_STAGE_TIMING=1
export PYTHONDONTWRITEBYTECODE=1
export PYTHONUNBUFFERED=1
export TOKENIZERS_PARALLELISM=false
export HF_HUB_OFFLINE=1
export TRANSFORMERS_OFFLINE=1
export PYTORCH_NPU_ALLOC_CONF=expandable_segments:True
export HCCL_OP_EXPANSION_MODE=AIV
export HCCL_NPU_SOCKET_PORT_RANGE=${HCCL_NPU_SOCKET_PORT_RANGE:-26000-26999}
export HCCL_EXEC_TIMEOUT=3600
export HCCL_CONNECT_TIMEOUT=600
export MINDIE_SD_FA_TYPE=ascend_laser_attention

MODEL=${MODEL:-/mnt/weight/MiniMax-H3/FL2VA}
PIKA_LORA=${PIKA_LORA:-/mnt/weight/Pika-H3/fl2va}
PORT=${PORT:-9399}
VARIANT=${VARIANT:-official}
LIGHTVAE_12=${LIGHTVAE_12:-/mnt/weight/lightx2v/LightVAE/lightvae-lite-h3-decoder.safetensors}
LIGHTVAE_26=${LIGHTVAE_26:-/mnt/weight/light-vae}

case "$VARIANT" in
  official) ADDITIONAL=() ;;
  12layer)
    ADDITIONAL=(--additional-config "{\"lightvae_decoder_path\":\"${LIGHTVAE_12}\"}")
    ;;
  26layer)
    ADDITIONAL=(--additional-config "{\"lightvae_decoder_path\":\"${LIGHTVAE_26}\"}")
    ;;
  *) echo "unknown VARIANT=$VARIANT" >&2; exit 2 ;;
esac

echo "[deploy] PR code : $PR_CODE @ $(git -C "$PR_CODE" rev-parse --short HEAD 2>/dev/null || echo '?')"
echo "[deploy] variant : $VARIANT"
echo "[deploy] lora    : $PIKA_LORA"
echo "[deploy] port    : $PORT  chips=$ASCEND_RT_VISIBLE_DEVICES"

exec "$VLLM_BIN" serve "$MODEL" \
  --omni --host 0.0.0.0 --port "$PORT" --trust-remote-code \
  --init-timeout 7200 --stage-init-timeout 7200 \
  --task-type fl2va \
  --num-gpus 8 --tensor-parallel-size 1 --usp 8 --ring 1 \
  --text-encoder-tp-size 8 \
  --vae-parallel-mode tile --vae-use-tiling \
  --vae-patch-parallel-size 8 \
  --diffusion-attention-backend FLASH_ATTN \
  --enable-distributed-layerwise-offload \
  --flow-shift 12.0 \
  --enable-diffusion-pipeline-profiler \
  --lora-backend peft \
  --lora-path "$PIKA_LORA" --lora-scale 1.0 \
  "${ADDITIONAL[@]}"
