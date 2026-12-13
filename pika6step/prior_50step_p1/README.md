# PR #10106 — T2VA LightVAE evidence package (p1_motion)

Packaged: 2026-12-14
PR head: `dace48f58886ea1494ae741ded8c75e297e9e135`
Subject: `[Bugfix][MiniMax-H3] Apply student overlap before official fallback`

Scope: **p1_motion only** — the prompt whose videos are uploaded with the PR.
No other prompt is included in this package.

This package contains the **quality evidence** behind the cited T2VA numbers:

| Pair (p1_motion) | PSNR mean | SSIM mean |
|---|---:|---:|
| official ↔ 12-layer | **34.7917 dB** | **0.938878** |
| official ↔ 26-layer | **39.6537 dB** | **0.965517** |
| 12-layer ↔ 26-layer | **34.6715 dB** | **0.938326** |

Raw per-pair min/mean/max: `quality/metrics.json`.
Full table (same three rows): `quality/metrics.md`.

## Verdict

- **Quality evidence: complete for p1_motion.** 3 playable MP4s (official /
  12-layer / 26-layer), 124 frames / 24 fps / 5.167 s video, AAC stereo,
  per-frame PSNR/SSIM, md5 + probe metadata, audio bit-identical across decoders.
- **Performance evidence: not available.** The only runs in this package are the
  first request after each service start (JIT-inclusive warmup). There are no
  measured repeats, no stage breakdown and no peak memory. **Do not claim
  latency or memory improvements from this package.**
- Item-by-item audit: `COMPLETENESS.md`.

If the PR claims only decoder **loading / fallback correctness and output
quality**, this package is sufficient. If it claims **speed or memory**, rerun
the matrix described at the end of `bench/t2va_stage_attribution.md`.

## Layout

```text
pr10106_t2va_evidence_20261214/
├── README.md                        # this file
├── COMPLETENESS.md                  # spec-by-spec audit (PASS/PARTIAL/FAIL)
├── bench/
│   ├── t2va_runs.csv                # 3 warmup rows, no measured repeats
│   ├── t2va_stage_attribution.md    # e2e only; stages explicitly NOT INSTRUMENTED
│   ├── audio_alignment.md           # frame/sample counts, A/V delta, PCM md5
│   ├── env.txt                      # hardware/software/weights/prompt/commands
│   └── checkpoint_sha256.txt        # 12-layer file sha; 26-layer shard-set sha
├── quality/
│   ├── metrics.md                   # PSNR/SSIM, p1_motion × 3 pairs
│   ├── metrics.json                 # raw per-pair min/mean/max
│   ├── manifest.json                # run config + md5 + probe for p1
│   ├── meta/*.json                  # per-file metadata (prompt, md5, bytes, config)
│   ├── README.md                    # p1 evidence note
│   ├── p1_upload_README.md          # original upload note
│   └── PR_caption.md                # original PR caption
├── media/                           # p1_motion_{official,12layer,26layer}.mp4
├── logs/                            # 3 service logs + run_p1/run_all logs
├── scripts/                         # exact scripts used to start/run/compare
└── code/                            # PR head + sha256 of the 5 PR-touched files
```

## Test matrix

- Task: **T2VA** (not FL2VA)
- Model: `/mnt/weight/MiniMax-H3/FL2VA`
- Resolution: 1344×768, 24 fps, 124 frames (5.167 s video; audio 5.175 s)
- Sampler: euler, **50 steps**, seed **42**
- `flow_shift=12.0`, `audio_flow_shift=3.0`
- Topology: USP 8 / ring 1 / VAE tile parallel 8 / layerwise offload
- Decoders:
  - official = default 36-layer video VAE
  - 12-layer = `/mnt/weight/lightx2v/LightVAE/lightvae-lite-h3-decoder.safetensors`
  - 26-layer = `/mnt/weight/light-vae`
- Same PR head for all three; only `--additional-config {"lightvae_decoder_path": ...}` differs.

Prompt `p1_motion` (text + sha256 in `bench/env.txt`): a red sports car driving
along a coastal road at sunset.

## 测试权重与版本

### 权重

| 角色 | 路径 | 哈希 |
|---|---|---|
| 基础模型 | `/mnt/weight/MiniMax-H3/FL2VA`（`--task-type fl2va`，请求 `task=T2VA`） | **未计算**（135 GB，见已知缺口） |
| official decoder | 模型目录内默认 36 层 video VAE | 随基础模型 |
| 12-layer decoder | `/mnt/weight/lightx2v/LightVAE/lightvae-lite-h3-decoder.safetensors` | `sha256:d060ad616a33f422fcb8395f525d6d71185b5ddb3e016b31cc210ba2c9c06ee9` |
| 26-layer decoder | `/mnt/weight/light-vae`（Diffusers 目录，4 个分片） | shard-set `sha256:cb0406759ba9cfff22e56683fdaed16251a7ae9c8be610fa25ca3cc999109513`（分片明细见 `bench/checkpoint_sha256.txt`） |

### 版本

| 组件 | 版本 |
|---|---|
| **vllm-omni** | **`0.34.0+npu`**，测试时通过 `PYTHONPATH` 指向 PR #10106 树：`/mnt/share_space/c00825196/Project/pika-h3/pr10106_code` @ `dace48f58886ea1494ae741ded8c75e297e9e135` |
| vllm | `0.34.0` |
| vllm-ascend | `0.19.1rc2.dev3635+g19c063b54` |
| mindiesd | `3.3.0` |
| CANN | `9.3.0` |
| torch / torch_npu | `2.10.0+cpu` / `2.10.0.post7` |
| Python | `3.12.13` |
| 硬件 | 8× Ascend910（`ascend910_93`），chips 0–7 |

完整环境、启动命令和 additional-config 见 `bench/env.txt`。

## Quality results

| prompt | pair | PSNR mean | PSNR min | SSIM mean | SSIM min |
|---|---|---:|---:|---:|---:|
| p1_motion | official ↔ 12layer | 34.7917 | 32.2927 | 0.938878 | 0.913812 |
| p1_motion | official ↔ 26layer | 39.6537 | 38.2954 | 0.965517 | 0.960661 |
| p1_motion | 12layer ↔ 26layer | 34.6715 | 32.2424 | 0.938326 | 0.912811 |

Metric definition: full-resolution RGB, `data_range=255`, per-frame PSNR/SSIM,
mean over **124 frames**. SSIM uses `channel_axis=2`.

Reproduce with `python scripts/compare_metrics_package.py`; it compares
`media/p1_motion_*.mp4` and writes `quality/metrics_reproduced.{md,json}`.

## Perf snapshot (NOT a speed comparison)

Server-side `[OmniTiming]`, first request after each service start:

| decoder | warmup e2e |
|---|---:|
| official | 166.15 s |
| 12-layer | 164.10 s |
| 26-layer | 166.38 s |

All three are JIT-inclusive cold requests and within 1.4%; this is **not** a
valid speed measurement. Included only for traceability. See
`bench/t2va_runs.csv` and `bench/t2va_stage_attribution.md`.

## Runtime caveat (applies to all three columns)

The optional MindIE-SD `EagleSplitNormRopeConcat` op is unsupported on
`ascend910_93`. A `sitecustomize` shim hides that optional import, so the
unmodified PR code used its documented eager/Triton fallback for Q/K norm+RoPE.
The LightVAE decode path under test is unchanged and all three variants used the
same fallback.

Environment: CANN 9.3.0, vllm 0.34.0, vllm-ascend 0.19.1rc2.dev3635+g19c063b54,
torch 2.10.0+cpu, torch_npu 2.10.0.post7, mindiesd 3.3.0.
Full details + unknowns: `bench/env.txt`.

## PR description snippet

```markdown
### T2VA quality evidence (official / 12-layer / 26-layer LightVAE)

Same PR head `dace48f58`, same prompt/seed/schedule; only the decoder differs
(`--additional-config {"lightvae_decoder_path": ...}`).

| pair | PSNR (dB) | SSIM |
|---|---:|---:|
| official ↔ 12layer | 34.79 | 0.9389 |
| official ↔ 26layer | 39.65 | 0.9655 |
| 12layer ↔ 26layer | 34.67 | 0.9383 |

p1_motion, 124 frames, 1344x768, 24 fps, 50-step euler, seed 42. Audio track is
bit-identical across decoders (decoded PCM md5 equal); A/V delta 8 ms.

Weights: base `/mnt/weight/MiniMax-H3/FL2VA` (official 36-layer video VAE);
12-layer `lightvae-lite-h3-decoder.safetensors`; 26-layer `/mnt/weight/light-vae`.
Stack: vllm-omni `0.34.0+npu` + PR #10106 head `dace48f58`, vllm 0.34.0,
vllm-ascend 0.19.1rc2.dev3635+g19c063b54, CANN 9.3.0.

- Quality table: `quality/metrics.md`
- Playable videos: `media/p1_motion_{official,12layer,26layer}.mp4`
- Raw run config + md5: `quality/manifest.json`
- Env: `bench/env.txt`
```

## Reproduce

```bash
# 1) deploy the PR tree and switch only the decoder (chips 0-7, port 9399)
VARIANT=official ASCEND_RT_VISIBLE_DEVICES=0,1,2,3,4,5,6,7 PORT=9399 \
  bash scripts/start_variant.sh

VARIANT=12layer ASCEND_RT_VISIBLE_DEVICES=0,1,2,3,4,5,6,7 PORT=9399 \
  LIGHTVAE_12=/mnt/weight/lightx2v/LightVAE/lightvae-lite-h3-decoder.safetensors \
  bash scripts/start_variant.sh

VARIANT=26layer ASCEND_RT_VISIBLE_DEVICES=0,1,2,3,4,5,6,7 PORT=9399 \
  LIGHTVAE_26=/mnt/weight/light-vae \
  bash scripts/start_variant.sh

# 2) generate media + per-file metadata (once per running variant)
python scripts/run_t2va_evidence.py --variant official \
  --endpoint http://127.0.0.1:9399 --outdir ./reproduced
# use --variant 12layer / 26layer after switching the service

# 3) compare PSNR/SSIM on the packaged media
python scripts/compare_metrics_package.py
```

## Known gaps (do not hide)

1. Only the warmup request per decoder; no measured repeats.
2. No stage timings (`decode_latent`, denoise, audio, mux).
3. No peak allocated/reserved memory.
4. Driver version and base-model (135 GB) sha256 not captured.
