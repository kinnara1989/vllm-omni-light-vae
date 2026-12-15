#!/usr/bin/env bash
# Deploy MiniMax-H3 FL2VA on 4 cards / 8 dies on the native vLLM 0.35 image
# (vllm 0.35.0 + vllm-ascend dev + vllm_omni 0.35rc2 head + PR #10106 merge).
# Usage: VARIANT=official|12layer|26layer ./start_variant_035_8die.sh
set -euo pipefail

source /usr/local/Ascend/ascend-toolkit/set_env.sh 2>/dev/null || true
export PATH=/usr/local/python3.12.13/bin:$PATH
# venv_mds334 = system site-packages + mindiesd 3.3.4 (adds the ascend910_93
# kernel for EagleSplitNormRopeConcat; 3.3.0 only ships ascend910b).
PY=${PY:-/usr/local/python3.12.13/bin/python3}
VLLM_SCRIPT=${VLLM_SCRIPT:-/usr/local/python3.12.13/bin/vllm}

OMNI_CODE=${OMNI_CODE:-/tmp/opencode/v035_pr10106}
COMPAT=${COMPAT:-/tmp/opencode/omni035_compat}
MODEL=${MODEL:-/mnt/weight/MiniMax-H3/FL2VA}
PORT=${PORT:-9403}
VARIANT=${VARIANT:-official}
LIGHTVAE_12=${LIGHTVAE_12:-/mnt/weight/lightx2v/LightVAE/lightvae-lite-h3-decoder.safetensors}
LIGHTVAE_26=${LIGHTVAE_26:-/mnt/weight/light-vae}

export PYTHONPATH="$OMNI_CODE:${PYTHONPATH:-}"
# native 0.35 image: no compat shim needed
export ASCEND_RT_VISIBLE_DEVICES=${ASCEND_RT_VISIBLE_DEVICES:-2,3,4,5,6,7,8,9}
export VLLM_WORKER_MULTIPROC_METHOD=spawn
export VLLM_OMNI_VIDEO_SYNC_TIMEOUT=14400
export PYTHONDONTWRITEBYTECODE=1
export PYTHONUNBUFFERED=1
export TOKENIZERS_PARALLELISM=false
export HF_HUB_OFFLINE=1
export TRANSFORMERS_OFFLINE=1
export PYTORCH_NPU_ALLOC_CONF=expandable_segments:True
export HCCL_OP_EXPANSION_MODE=AIV
export HCCL_NPU_SOCKET_PORT_RANGE=${HCCL_NPU_SOCKET_PORT_RANGE:-29100-29999}
export HCCL_EXEC_TIMEOUT=7200
export HCCL_CONNECT_TIMEOUT=1200
export MINDIE_SD_FA_TYPE=ascend_laser_attention

case "$VARIANT" in
  official) ADDITIONAL=() ;;
  12layer)
    [ -e "$LIGHTVAE_12" ] || { echo "missing $LIGHTVAE_12" >&2; exit 2; }
    ADDITIONAL=(--additional-config "{\"lightvae_decoder_path\":\"${LIGHTVAE_12}\"}")
    ;;
  26layer)
    [ -e "$LIGHTVAE_26" ] || { echo "missing $LIGHTVAE_26" >&2; exit 2; }
    ADDITIONAL=(--additional-config "{\"lightvae_decoder_path\":\"${LIGHTVAE_26}\"}")
    ;;
  *) echo "unknown VARIANT=$VARIANT" >&2; exit 2 ;;
esac

echo "[deploy] omni    : $OMNI_CODE (0.35rc2.dev29 image tree + PR #10106 merge)"
echo "[deploy] variant : $VARIANT"
echo "[deploy] chips   : $ASCEND_RT_VISIBLE_DEVICES (4 cards / 8 dies)"
echo "[deploy] port    : $PORT"

"$PY" - "$OMNI_CODE" <<'PY'
import os, sys
root = os.path.realpath(sys.argv[1])
import vllm, vllm_omni
from importlib.metadata import version as _v
where = os.path.realpath(vllm_omni.__file__)
print(f"[preflight] vllm {vllm.__version__} | mindiesd {_v('mindiesd')} | vllm_omni {where}")
if not where.startswith(root + os.sep):
    raise SystemExit(f"[preflight] NOT using {root}")
print("[preflight] tree confirmed")
PY

exec "$PY" "$VLLM_SCRIPT" serve "$MODEL" \
  --omni --host 0.0.0.0 --port "$PORT" --trust-remote-code \
  --init-timeout 14400 --stage-init-timeout 14400 \
  --task-type fl2va \
  --num-gpus 8 --tensor-parallel-size 1 --usp 8 --ring 1 \
  --text-encoder-tp-size 8 \
  --vae-parallel-mode tile --vae-use-tiling --vae-patch-parallel-size 8 \
  --diffusion-attention-backend FLASH_ATTN \
  --enable-distributed-layerwise-offload \
  --flow-shift 12.0 \
  "${ADDITIONAL[@]}"
