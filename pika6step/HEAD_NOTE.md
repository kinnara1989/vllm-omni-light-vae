# HEAD_NOTE — how this evidence binds to PR #10106

## Head under test

```
PR:    #10106  (vllm-omni, fork kinnara1989/vllm-omni-light-vae, branch lightvae)
head:  f84ef99923d0b74dae265d4dc7e22503ee1361d4
title: [Bugfix][MiniMax-H3] Share LightVAE profile helpers and cover multi-rank gather
```

The light-VAE code under review is **identical** to this head in the measured
tree, verified by sha256 in `code/file_sha256.txt`:
`vllm_omni/diffusion/models/minimax_h3/vae.py`,
`lightvae/__init__.py`, `lightvae/checkpoint.py`, `lightvae/native.py`,
`tests/diffusion/models/minimax_h3/test_minimax_h3_vae_lightvae.py`.

## The one non-PR difference: a local Pika deployment port

The evidence is collected on the **pika-h3 6-step** deployment. vLLM-Omni
0.34.0 (the PR's baseline) has no Pika adapter loader, no `renoise` sampler and
no 7-knot ladder, so the deployment needs a port of the `Pika-H3-NPU` patch.

**This port is not a PR change** — it adds no commit to the PR and contains no
LightVAE logic. It **is** shipped as `bench/pika_port_local.patch` so the run can
be rebuilt exactly; `bench/patch_reproduction.md` shows `git apply` on a pristine
`f84ef9992` checkout reproduces the measured files byte-identically.
`bench/env.txt` §PR code tree records the exact `git status` and `diffstat`;
`code/file_sha256.txt` records the resulting file hashes.

Files the port touched (4 files, 134 insertions / 8 deletions):

| file | change |
|---|---|
| `minimax_h3/pika.py` (new) | manifest + `adapter.safetensors` loader, raw LoRA key remap to fused qkv/ff |
| `minimax_h3/denoise_loop.py` | `seed` on `SamplingState` |
| `minimax_h3/pipeline_minimax_h3.py` | Pika request detection, pinned-adapter ladder, default `renoise` |
| `diffusion/sampler.py` | register `renoise` |

No hunk touches `lightvae/`, `vae.py`, decoder loading, the profile helpers or
the multi-rank gather — i.e. nothing the PR reviews. The two changes are
**decoupled**: the PR can be merged and shipped with or without this port; the
port only provides the 6-step model used to produce the numbers.

## Rebuild the measured tree

```bash
git clone https://github.com/kinnara1989/vllm-omni-light-vae.git
cd vllm-omni-light-vae
git checkout f84ef99923d0b74dae265d4dc7e22503ee1361d4
git apply /path/to/bench/pika_port_local.patch     # 4 files, 134 insertions
git status --porcelain                             # must match bench/env.txt §PR code tree
```

Then `scripts/start_pika_variant.sh` + `scripts/run_variant.sh` as in README §6.
`--enable-diffusion-pipeline-profiler` is a CLI flag (no code change) and was on
for all three decoders.

## What a reviewer can verify independently

1. `bench/patch_reproduction.md` — patch applies to pristine `f84ef9992` and
   reproduces the measured files byte-identically.
2. `code/file_sha256.txt` — the PR-touched LightVAE files hash to the same blobs
   as `f84ef9992` (`git cat-file blob f84ef9992:<path> | sha256sum`).
3. `bench/env.txt` — version, topology, launch flags, decoder switch, and the
   decoder-took-effect log lines from 8/8 SP ranks.
4. `bench/t2va_runs.csv` + `raw/headers/*.headers` — per-request raw metrics.
5. `media/*.mp4` + `quality/metrics.md` — quality regenerated from the media bytes.

## Scope of the numbers

The measured differences are decoder-only by construction: same request, seed,
shape, topology, DiT, text encoder, audio VAE and sampler; the only server-side
difference is `--additional-config {"lightvae_decoder_path": ...}` (absent for
the official run). See README §2 for the claim ledger and COMPLETENESS row 8 for
the one metric (video decode) that is a residual rather than an isolated stage.

If reviewers want the Pika port upstreamed before any of this is cited, that is a
separate change; the A/B/C methodology and the decoder switch do not depend on it.
