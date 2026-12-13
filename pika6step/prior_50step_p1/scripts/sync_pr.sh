#!/usr/bin/env bash
# Re-sync the PR 10106 worktree after the author pushes new commits.
#
# Usage:
#   ./sync_pr.sh            # fetch latest PR head and hard-reset the worktree
#   PR=11034 ./sync_pr.sh   # same for another PR
set -euo pipefail

PROXY=${PROXY:-http://p_test001:Huawei%40123@proxy.huawei.com:8080}
export HTTP_PROXY="$PROXY" HTTPS_PROXY="$PROXY" http_proxy="$PROXY" https_proxy="$PROXY"
export GIT_SSL_NO_VERIFY=true

REPO=${REPO:-/vllm-workspace/vllm-omni}
PR=${PR:-10106}
REF=${REF:-pr-${PR}-sync}
WORKTREE=${WORKTREE:-/mnt/share_space/c00825196/Project/pika-h3/pr10106_code}

echo "[sync] fetching pull/${PR}/head -> $REF"
git -C "$REPO" -c http.proxy="$PROXY" fetch --no-tags origin "pull/${PR}/head:refs/heads/${REF}"
SHA=$(git -C "$REPO" rev-parse "$REF")
echo "[sync] target sha: $SHA"

if ! git -C "$WORKTREE" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo "[sync] creating worktree at $WORKTREE"
  git -C "$REPO" worktree add -f "$WORKTREE" "$REF"
else
  echo "[sync] resetting worktree to $SHA"
  git -C "$WORKTREE" fetch -q "$REPO" "$REF" 2>/dev/null || true
  git -C "$WORKTREE" reset --hard "$SHA"
fi

echo "[sync] worktree now at $(git -C "$WORKTREE" rev-parse --short HEAD): $(git -C "$WORKTREE" log -1 --format=%s)"
echo "[sync] verify: PYTHONPATH=$WORKTREE python3 -c 'import vllm_omni; print(vllm_omni.__file__)'"
