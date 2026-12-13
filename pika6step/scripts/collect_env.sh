#!/usr/bin/env bash
# Capture the deployment environment for the evidence package.
set -uo pipefail

ROOT=/mnt/share_space/c00825196/Project/pika-h3/pr10106_run_f84_pika
PR_CODE=/mnt/share_space/c00825196/Project/pika-h3/pr10106_code_f84
PY=/usr/local/python3.12.13/bin/python3
export PYTHONPATH="$PR_CODE:/mnt/share_space/c00825196/Project/pika-h3/pr10106_evidence/runtime_shim:${PYTHONPATH:-}"
OUT=$ROOT/bench
mkdir -p "$OUT"

{
  echo "# Environment — PR #10106 @ f84ef9992 + Pika-H3-Flex 6-step (T2VA)"
  echo
  echo "captured: $(date -Is)"
  echo "host: $(hostname)"
  echo
  echo "## Runtimes"
  echo "python: $($PY -V 2>&1)"
  echo "vllm: $($PY -c 'import vllm;print(vllm.__version__)' 2>/dev/null | tail -1)"
  echo "vllm-ascend: $($PY -c 'import importlib.metadata as m;print(m.version("vllm-ascend"))' 2>/dev/null | tail -1)"
  echo "mindiesd: $($PY -c 'import importlib.metadata as m;print(m.version("mindiesd"))' 2>/dev/null | tail -1)"
  echo "torch: $($PY -c 'import torch;print(torch.__version__)' 2>/dev/null | tail -1)"
  echo "torch_npu: $($PY -c 'import torch_npu;print(torch_npu.__version__)' 2>/dev/null | tail -1)"
  echo "transformers: $($PY -c 'import transformers;print(transformers.__version__)' 2>/dev/null | tail -1)"
  echo "pyav: $($PY -c 'import av;print(av.__version__)' 2>/dev/null | tail -1)"
  echo "scikit-image: $($PY -c 'import skimage;print(skimage.__version__)' 2>/dev/null | tail -1)"
  echo "vllm-omni (PYTHONPATH=$PR_CODE): $($PY -c 'import vllm_omni;print(vllm_omni.__version__, vllm_omni.__file__)' 2>/dev/null | tail -1)"
  echo
  echo "## CANN / driver"
  cat /usr/local/Ascend/ascend-toolkit/latest/version.cfg 2>/dev/null | head -5
  cat /usr/local/Ascend/ascend-toolkit/latest/aarch64-linux/ascend_toolkit_install.info 2>/dev/null | head -5
  npu-smi -v 2>/dev/null | head -3
  echo
  echo "## Hardware"
  npu-smi info 2>/dev/null | sed -n '1,10p'
  echo
  echo "## PR code tree"
  echo "head: $(git -C "$PR_CODE" rev-parse HEAD)"
  echo "head_subject: $(git -C "$PR_CODE" log -1 --format=%s)"
  echo "branch: $(git -C "$PR_CODE" rev-parse --abbrev-ref HEAD)"
  echo "dirty files (local Pika-H3-Flex port + profiler flag; measurement-only):"
  git -C "$PR_CODE" status --porcelain
  echo "diffstat:"
  git -C "$PR_CODE" diff --stat
  echo "note: this Pika-H3-Flex port is a deployment prerequisite for the 6-step model."
  echo "      It is DECOUPLED from the LightVAE change: it adds no PR commit, touches no"
  echo "      lightvae file, and is shipped only as bench/pika_port_local.patch so the"
  echo "      measurement can be rebuilt. The LightVAE PR can land with or without it."
  echo
  echo "## Weights"
  echo "base model: /mnt/weight/MiniMax-H3/FL2VA (sha256 not computed: 135 GB; see README known gaps)"
  echo "pika adapter: /mnt/weight/Pika-H3/fl2va/adapter.safetensors"
  echo "  sha256: $(cat "$ROOT/bench/pika_adapter.sha256" 2>/dev/null || echo 'see checkpoint_sha256.txt')"
  echo "12-layer decoder: /mnt/weight/lightx2v/LightVAE/lightvae-lite-h3-decoder.safetensors"
  echo "26-layer decoder: /mnt/weight/light-vae"
  echo
  echo "## Topology / launch"
  echo "chips: 0-7 of 16 (8-15 held by another container)"
  echo "num_gpus=8 tensor_parallel=1 usp=8 ring=1 text_encoder_tp=8 vae_parallel_mode=tile vae_patch_parallel=8"
  echo "offload: --enable-distributed-layerwise-offload"
  echo "attention: --diffusion-attention-backend FLASH_ATTN (MINDIE_SD_FA_TYPE=ascend_laser_attention)"
  echo "profiler: --enable-diffusion-pipeline-profiler (adds per-stage device sync; identical for A/B/C)"
  echo
  echo "launch script: scripts/start_pika_variant.sh"
  echo "run driver:    scripts/run_variant.sh  (2 warmup + 6 measured per variant)"
  echo
  echo "## Request payload (identical for all three decoders)"
  cat "$ROOT/bench/request_payload.txt"
  echo
  echo "## Decoder switch (only difference between the three runs)"
  echo 'official: no --additional-config (checkpoint default 36-layer video VAE)'
  echo '12layer : --additional-config {"lightvae_decoder_path":"/mnt/weight/lightx2v/LightVAE/lightvae-lite-h3-decoder.safetensors"}'
  echo '26layer : --additional-config {"lightvae_decoder_path":"/mnt/weight/light-vae"}'
  echo
  echo "## Decoder-took-effect evidence (server log, all 8 SP ranks)"
  grep -ah "Loaded H3 Lite video decoder" "$ROOT"/logs/12layer_f84_pika.log "$ROOT"/logs/26layer_f84_pika.log 2>/dev/null \
    | sed 's/\x1b\[[0-9;]*m//g' | sed 's/.*\[vae.py:[0-9]*\] //' | sort | uniq -c
  echo "official: no lite-decoder load line; log shows no additional_config:" 
  grep -ah "non-default args" "$ROOT"/logs/official_f84_pika.log 2>/dev/null | sed 's/\x1b\[[0-9;]*m//g' | grep -o "additional_config[^,}]*" || echo "  (none)"
} > "$OUT/env.txt"

echo "wrote $OUT/env.txt"
