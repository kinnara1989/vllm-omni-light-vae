# Patch reproduction check

The measured tree is `f84ef9992` + `bench/pika_port_local.patch` (Pika-H3-Flex
deployment port, no PR commit). Verified 2026-12-14 on a pristine checkout:

```bash
git worktree add --detach /tmp/wt_f84 f84ef9992
cd /tmp/wt_f84
git apply --check /path/to/bench/pika_port_local.patch     # APPLY_CHECK_OK
git apply         /path/to/bench/pika_port_local.patch
sha256sum vllm_omni/diffusion/models/minimax_h3/pika.py \
          vllm_omni/diffusion/models/minimax_h3/denoise_loop.py \
          vllm_omni/diffusion/models/minimax_h3/pipeline_minimax_h3.py \
          vllm_omni/diffusion/sampler.py
```

Result: the four hashes equal `code/file_sha256.txt` entries for the same files —
`REPRODUCED_BYTE_IDENTICAL`. So the patch alone reconstructs the measured code on
top of the PR head; no hidden edits are involved.

Patch facts:

| item | value |
|---|---|
| sha256 | `7ae29a98385946da064a66bec2c191b8b6faba480df7e4ecb086f50e866e5b78` |
| files | 4 (`pika.py` new; `denoise_loop.py`, `pipeline_minimax_h3.py`, `sampler.py`) |
| size | 595 lines, 134 insertions / 8 deletions |
| PR-touched LightVAE files | unchanged (`vae.py`, `lightvae/*`, tests) |
