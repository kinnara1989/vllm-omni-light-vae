#!/usr/bin/env bash
# Hard guarantee that the deploy worktree is exactly the remote PR head.
# Fails if the worktree differs from refs/heads/pr-<PR>-sync, is dirty, or if
# any PR-touched file hash differs from the ref blob.
set -euo pipefail

REPO=${REPO:-/vllm-workspace/vllm-omni}
PR=${PR:-10106}
REF=${REF:-pr-${PR}-sync}
WT=${WT:-/mnt/share_space/c00825196/Project/pika-h3/pr10106_code}

FILES=(
  vllm_omni/diffusion/models/minimax_h3/lightvae/checkpoint.py
  vllm_omni/diffusion/models/minimax_h3/lightvae/native.py
  vllm_omni/diffusion/models/minimax_h3/lightvae/__init__.py
  vllm_omni/diffusion/models/minimax_h3/vae.py
  tests/diffusion/models/minimax_h3/test_minimax_h3_vae_lightvae.py
)

ref_sha=$(git -C "$REPO" rev-parse "$REF")
wt_sha=$(git -C "$WT" rev-parse HEAD)
echo "[verify] ref  $REF = $ref_sha"
echo "[verify] worktree    = $wt_sha"
[ "$ref_sha" = "$wt_sha" ] || { echo "[verify] FAIL: worktree is not at the remote PR head" >&2; exit 1; }

dirty=$(git -C "$WT" status --porcelain --untracked-files=no)
[ -z "$dirty" ] || { echo "[verify] FAIL: worktree has local modifications:" >&2; echo "$dirty" >&2; exit 1; }

for f in "${FILES[@]}"; do
  a=$(sha256sum "$WT/$f" | cut -d' ' -f1)
  b=$(git -C "$REPO" show "$ref_sha:$f" | sha256sum | cut -d' ' -f1)
  if [ "$a" != "$b" ]; then
    echo "[verify] FAIL: content differs from PR head: $f" >&2
    exit 1
  fi
  echo "[verify] MATCH $f"
done

PYTHONPATH="$WT" "${PYTHON:-/usr/local/python3.12.13/bin/python3}" - "$WT" <<'PY'
import os, sys
root = os.path.realpath(sys.argv[1])
import vllm_omni
where = os.path.realpath(vllm_omni.__file__)
assert where.startswith(root + os.sep), f"imported {where}, expected under {root}"
print(f"[verify] import OK: {where}")
PY

echo "[verify] PASS: deploying exactly PR #${PR} head ${ref_sha:0:12}"
