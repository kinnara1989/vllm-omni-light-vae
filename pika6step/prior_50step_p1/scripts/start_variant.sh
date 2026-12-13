#!/usr/bin/env bash
# Deploy MiniMax-H3 FL2VA (T2VA, 50-step euler) on chips 0-7 using PR 10106 code.
#
# Usage:
#   VARIANT=official ./start_variant.sh
#   VARIANT=12layer LIGHTVAE_12=/path/lightvae-12l.safetensors ./start_variant.sh
#   VARIANT=26layer LIGHTVAE_26=/path/light-vae-26l-dir ./start_variant.sh
#
# The PR tree is put first on PYTHONPATH, so `import vllm_omni` resolves to the
# PR code instead of the editable v0.34 install (verified via vllm_omni.__file__).
set -euo pipefail

source /usr/local/Ascend/ascend-toolkit/set_env.sh 2>/dev/null || true
export PATH=/usr/local/python3.12.13/bin:$PATH
VLLM_BIN=${VLLM_BIN:-/usr/local/python3.12.13/bin/vllm}

PR_CODE=${PR_CODE:-/mnt/share_space/c00825196/Project/pika-h3/pr10106_code}
REPO=${REPO:-/vllm-workspace/vllm-omni}
REF=${REF:-pr-10106-sync}
SHIM=${SHIM:-/mnt/share_space/c00825196/Project/pika-h3/pr10106_evidence/runtime_shim}
[ -d "$PR_CODE/vllm_omni" ] || { echo "PR code not found at $PR_CODE" >&2; exit 2; }

# Enforce "running code == remote PR head": clean worktree + head + file hashes.
if [ "${SKIP_VERIFY:-0}" = "1" ]; then
  echo "[warn] SKIP_VERIFY=1: not verifying the deploy worktree against the PR head" >&2
else
  REPO="$REPO" REF="$REF" WT="$PR_CODE" \
    /mnt/share_space/c00825196/Project/pika-h3/pr10106_evidence/verify_code.sh
fi

export PYTHONPATH="$PR_CODE:$SHIM:${PYTHONPATH:-}"

export ASCEND_RT_VISIBLE_DEVICES=${ASCEND_RT_VISIBLE_DEVICES:-0,1,2,3,4,5,6,7}
export VLLM_WORKER_MULTIPROC_METHOD=spawn
export VLLM_OMNI_VIDEO_SYNC_TIMEOUT=7200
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
PORT=${PORT:-9399}
VARIANT=${VARIANT:-official}
# Local weight paths (override via env if running elsewhere).
LIGHTVAE_12=${LIGHTVAE_12:-/mnt/weight/lightx2v/LightVAE/lightvae-lite-h3-decoder.safetensors}
LIGHTVAE_26=${LIGHTVAE_26:-/mnt/weight/light-vae}

case "$VARIANT" in
  official)
    ADDITIONAL=()
    ;;
  12layer)
    [ -n "${LIGHTVAE_12:-}" ] && [ -e "${LIGHTVAE_12}" ] || { echo "set LIGHTVAE_12 to a 12-layer .safetensors" >&2; exit 2; }
    ADDITIONAL=(--additional-config "{\"lightvae_decoder_path\":\"${LIGHTVAE_12}\"}")
    ;;
  26layer)
    [ -n "${LIGHTVAE_26:-}" ] && [ -e "${LIGHTVAE_26}" ] || { echo "set LIGHTVAE_26 to a 26-layer Diffusers dir" >&2; exit 2; }
    ADDITIONAL=(--additional-config "{\"lightvae_decoder_path\":\"${LIGHTVAE_26}\"}")
    ;;
  *)
    echo "unknown VARIANT=$VARIANT (official|12layer|26layer)" >&2; exit 2
    ;;
esac

echo "[deploy] PR code : $PR_CODE @ $(git -C "$PR_CODE" rev-parse --short HEAD 2>/dev/null)"
echo "[deploy] variant : $VARIANT"
echo "[deploy] port    : $PORT  chips=$ASCEND_RT_VISIBLE_DEVICES"
echo "[deploy] decoder : ${ADDITIONAL[*]:-<official default>}"

# Preflight: prove the imported package is the PR tree, not the v0.34 editable install.
"${PYTHON:-python3}" - "$PR_CODE" <<'PY'
import os, sys
root = os.path.realpath(sys.argv[1])
try:
    import vllm_omni
except Exception as exc:  # noqa: BLE001
    raise SystemExit(f"[preflight] import vllm_omni failed: {type(exc).__name__}: {exc}")
where = os.path.realpath(vllm_omni.__file__)
print(f"[preflight] vllm_omni.__file__ = {where}")
if not where.startswith(root + os.sep):
    raise SystemExit(f"[preflight] NOT using PR code (expected under {root})")
PY

exec "$VLLM_BIN" serve "$MODEL" \
  --omni --host 0.0.0.0 --port "$PORT" --trust-remote-code \
  --init-timeout 7200 --stage-init-timeout 7200 \
  --task-type fl2va \
  --num-gpus 8 --tensor-parallel-size 1 --usp 8 --ring 1 \
  --text-encoder-tp-size 8 --vae-parallel-mode tile --vae-use-tiling \
  --vae-patch-parallel-size 8 \
  --diffusion-attention-backend FLASH_ATTN \
  --enable-distributed-layerwise-offload \
  --flow-shift 12.0 \
  "${ADDITIONAL[@]}"
