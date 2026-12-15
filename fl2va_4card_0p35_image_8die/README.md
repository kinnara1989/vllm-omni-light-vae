# PR #10106 — FL2VA 4 cards / 8 dies, file-backed, native vLLM 0.35 image

Packaged: 2026-12-15
PR head under test: `868a8bbf7` — [Bugfix][MiniMax-H3] Apply ruff format to the depth-mismatch check
Runtime: **native vLLM 0.35 image** (vllm 0.35.0 + vllm-ascend 0.35 dev + vllm_omni 0.35rc2 head, PR #10106 merged, torch 2.13, mindiesd 3.3.4); no shims, no 0.34 core

## What this answers

Reviewer request: *run the four-card file-backed FL2VA case on 0.35*.

| item | status |
|---|---|
| four cards / 8 dies | **DONE** — 8 chips, `--num-gpus 8 --usp 8 --ring 1`, enc-TP 8, VAE-PP 8 |
| file-backed | **DONE** — official `keyframe.png` uploaded as multipart `input_references` (not text-only, not file_id) |
| official 768p FL2VA prompt | **DONE** — official case prompt, short_edge=768, aspect auto, seed 0 |
| native vLLM 0.35 stack | **DONE** — vllm 0.35.0 + vllm-ascend 0.35 dev + vllm_omni 0.35rc2 tree with PR #10106 merged on top (0 conflicts); `bench/env.txt`, `scripts/IMAGE_035_NOTES.md` |

## Measured (1 warmup + 1 measured request per variant, same request)

| variant | decoder | e2e (measured) | warmup | warmup md5 == measured md5 |
|---|---|---:|---:|---|
| official | teacher 36-layer | 125.17 s | 180.69 | True |
| 12layer | `lightvae-lite-h3-decoder.safetensors` | 121.42 s | 167.6 | True |
| 26layer | `/mnt/weight/light-vae` | 122.31 s | 166.78 | True |

All clips: 1344x768, 124 frames, 24 fps, 5.167 s video, AAC audio (32 kHz), md5 in `bench/runs.csv`.
The decoded audio PCM is **bit-identical across all three decoders** (`bench/audio_alignment.md`),
so the only variable between the paired clips is the video decoder.

## Paired quality

- official ↔ 12layer: PSNR mean 35.9981 dB (min 34.4108), SSIM mean 0.948
- official ↔ 26layer: PSNR mean 40.4044 dB (min 39.6376), SSIM mean 0.966258
- 12layer ↔ 26layer: PSNR mean 35.9697 dB (min 34.5182), SSIM mean 0.948179

## Layout

```text
pr10106_fl2va_0p35_image_8die_20261215/
├── README.md, COMPLETENESS.md
├── bench/{runs.csv, env.txt, audio_alignment.md}
├── quality/{metrics.md, metrics.json, *_output.json}
├── media/{official.mp4, 12layer.mp4, 26layer.mp4}
├── logs/{official.log, 12layer.log, 26layer.log, run_all.log}
├── scripts/{start_variant_image035_8die.sh, run_fl2va_evidence.py, run_all_variants_image035_8die.sh,
│            compare_metrics.py, IMAGE_035_NOTES.md}
└── code/{file_sha256.txt, PR_HEAD.txt}
```
