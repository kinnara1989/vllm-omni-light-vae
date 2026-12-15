# PR #10106 on the native vLLM 0.35 image

This package supersedes the earlier 0.34-line and shimmed-stack packages
(`fl2va_4card/`, `fl2va_4card_0p35_8die/`). It runs on the new image whose whole
stack is vLLM 0.35 — no shims, no vLLM 0.34 core, no mindiesd workaround.

## Stack as found in the new image

| component | version |
|---|---|
| vllm | 0.35.0+empty |
| vllm-ascend | 0.30.0.post2.dev232+ge1ee54b6c (source `/vllm-workspace/vllm-ascend`) |
| vllm-omni | 0.35.0rc2.dev29+gbd7b9d822.npu (tree bd7b9d822) |
| torch / torch_npu | 2.13.0+cpu / 2.13.0.post1 |
| mindiesd | 3.3.4 (has the `ascend910_93` kernel for `EagleSplitNormRopeConcat`) |
| CANN | 9.3.0.P253 |

Sanity checks: `torch.npu.is_available() == True` (16 devices), `vllm_omni` API
server and `minimax_h3.lightvae` import cleanly, and the 8-die CLI flags
(`--num-gpus 8 --usp 8 --ring 1 --text-encoder-tp-size 8 --vae-patch-parallel-size 8`)
parse with the image's own omni parser (`PARSE_OK`).

## Applying PR #10106 on the image tree

Image tree `bd7b9d822` does **not** contain the PR (`merge-base --is-ancestor`
false). The PR head was fetched and merged into the image tree:

```bash
cd /vllm-workspace/vllm-omni
git fetch origin "refs/pull/10106/head:refs/remotes/origin/pr10106"
# -> 868a8bbf748875545b5f0ff4ec9102c8d05e3135  (PR head, matches 868a8bbf7)
git worktree add --detach /tmp/opencode/v035_pr10106 HEAD      # HEAD = bd7b9d822
cd /tmp/opencode/v035_pr10106
git merge --no-commit --no-ff origin/pr10106                  # 0 conflicts
```

Merge result (PR base `b92d183d`; image moved `vae.py` +43/-14 in `MiniMaxH3AudioVAE`
only, PR touches `MiniMaxH3VideoVAE` decoder/decode paths — disjoint):

| file | vs PR head `868a8bbf7` |
|---|---|
| `lightvae/__init__.py` | byte-identical |
| `lightvae/checkpoint.py` | byte-identical |
| `lightvae/native.py` | byte-identical |
| `tests/.../test_minimax_h3_vae_lightvae.py` | byte-identical |
| `vae.py` | PR's 4 hunks present, plus the image tree's AudioVAE changes |

`vae.py` relative to image HEAD shows exactly the PR's four hunks
(`@@ -412`, `-842`, `-894`, `-1311`); no conflict markers.

## Unit tests on the merged tree

```
PYTHONPATH=/tmp/opencode/pytest_extra:/tmp/opencode/v035_pr10106 \
  python3 -m pytest tests/diffusion/models/minimax_h3/test_minimax_h3_vae_lightvae.py -q
-> 105 passed in 5.54s
```

(`pytest-asyncio` is not in the image; it was installed to `/tmp/opencode/pytest_extra`
only for the test run.)

## FL2VA run

4 cards / 8 dies (`ASCEND_RT_VISIBLE_DEVICES=2,3,4,5,6,7,8,9`, cards 1-4),
`--num-gpus 8 --usp 8 --ring 1 --text-encoder-tp-size 8
--vae-parallel-mode tile --vae-use-tiling --vae-patch-parallel-size 8`,
file-backed FL2VA (`keyframe.png` multipart `input_references`), official 768p prompt,
1344x768, 124 frames, 24 fps, 50 steps, seed 0, 1 warmup + 1 measured per variant:

```bash
ASCEND_RT_VISIBLE_DEVICES=2,3,4,5,6,7,8,9 PORT=9403 OUT=./evidence_image035 \
  LOGS=./logs_image035 bash scripts/run_all_variants_image035_8die.sh
```

One startup guard had to be adjusted for the new image: vllm's optional `torchcodec`
probe prints a caught `Traceback ... ModuleNotFoundError: torchcodec` to stderr at
import time, which the old "Traceback == startup failed" check misread; the guard now
checks process liveness instead.
