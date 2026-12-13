# PR #10106 — T2VA LightVAE evidence, Pika-H3-Flex 6-step

Packaged: 2026-12-14
PR head under test: **`f84ef99923d0b74dae265d4dc7e22503ee1361d4`**
Subject: `[Bugfix][MiniMax-H3] Share LightVAE profile helpers and cover multi-rank gather`
Model: **pika-h3 6-step** (`/mnt/weight/MiniMax-H3/FL2VA` + `/mnt/weight/Pika-H3/fl2va`, `renoise`, knots `[1.0,0.75,0.5,0.25,0.1,0.04,0.0]`)

This package is the **performance + quality evidence** for PR #10106 on the
6-step Pika deployment. It supersedes the 50-step `p1_motion`-only package at
`tmp/lightvae/evidence/` (kept in `prior_50step_p1/` for traceability).

---

## 1. Binding: what code actually ran

```
f84ef99923d0b74dae265d4dc7e22503ee1361d4   PR head (unmodified LightVAE code)
+ bench/pika_port_local.patch               134 insertions, 4 files (deployment port, no PR commit)
```

The PR baseline is vLLM-Omni 0.34.0, which has **no Pika adapter loader and no
`renoise` sampler**. Running the 6-step model therefore needs a local port of the
`Pika-H3-NPU` patch. It is shipped verbatim as `bench/pika_port_local.patch`
(sha256 `7ae29a98…e5b78`) **for reproducibility only — it adds no commit to the
PR**. The two changes are decoupled: the LightVAE PR merges on its own, the Pika
port is only how the 6-step model is deployed for measurement. It applies cleanly to a pristine `f84ef9992` checkout and reproduces the
measured tree byte-identically (`bench/patch_reproduction.md`); `bench/env.txt`
records the resulting `git status`/`diffstat`. It touches only:

| file | change |
|---|---|
| `vllm_omni/diffusion/models/minimax_h3/pika.py` | **new** — manifest/adapter loader, raw-LoRA key remap |
| `vllm_omni/diffusion/sampler.py` | registers the `renoise` sampler |
| `vllm_omni/diffusion/models/minimax_h3/denoise_loop.py` | seed on `SamplingState` |
| `vllm_omni/diffusion/models/minimax_h3/pipeline_minimax_h3.py` | Pika request detection, manifest ladder, renoise default |

**Files the PR actually fixes are untouched:** `vae.py`,
`lightvae/{__init__,checkpoint,native}.py` and
`tests/diffusion/models/minimax_h3/*` have the same sha256 as `f84ef9992`
(`code/file_sha256.txt`). The three decoders differ **only** by
`--additional-config {"lightvae_decoder_path": ...}`; the DiT, text encoder,
audio VAE, sampler, seed, shape and topology are identical.

Decoder-took-effect proof (`bench/env.txt` §Decoder-took-effect, from the server
logs): 8/8 SP ranks print
`Loaded H3 Lite video decoder ... student_layers=12|26 teacher_layers=36`;
the official run prints no such line and has no `additional_config`.

---

## 2. Verdict — claim ledger

Every number below is a measured median over **6 requests** (2 warmups discarded)
with the raw records in `bench/t2va_runs.csv`; nothing is extrapolated.

| claim | official 36-layer | 12-layer Lite | 26-layer | evidence |
|---|---:|---:|---:|---|
| e2e latency, median (min–max) | **21.70 s** (21.51–22.51) | **18.98 s** (18.84–19.97) | **20.20 s** (19.93–20.69) | `X-Inference-Time-S` |
| e2e delta vs official | — | **−2.72 s (−12.5 %)** | **−1.50 s (−6.9 %)** | same |
| video decode + mux residual, median | 4.259 s | 1.807 s | 2.974 s | `e2e − encode − diffuse − audio_decode` |
| residual delta vs official | — | **−2.45 s** | **−1.28 s** | same |
| denoise (`diffuse`, 6 steps) median | 15.781 s | 15.821 s | 15.780 s | profiler |
| peak reserved memory (`X-Peak-Memory-MB`) | **25 066 MB** | **15 846 MB (−9 220 MB, −36.8 %)** | **20 606 MB (−4 460 MB, −17.8 %)** | allocator high-water |
| device HBM peak (npu-smi, 2 s sampling) | 30 885 MB | 21 343 MB | 26 505 MB | `logs/*_hbm_meas*.log` |
| PSNR / SSIM vs official (124 frames) | — | 33.48 dB / 0.9318 | 38.58 dB / 0.9625 | `quality/metrics.md` |
| same-seed repeatability | 8/8 byte-identical MP4s | 8/8 | 8/8 | `bench/media_md5.txt` |
| audio stream | identical PCM across all three | same | same | `bench/audio_alignment.md` |

Read this as: **the decoder swap moves ~2.5 s (12-layer) / ~1.3 s (26-layer) of
decode+encode time and ~9.2 GB / ~4.5 GB of peak reserved memory, on a 21.7 s
6-step request**. The denoise stage is unchanged to within 0.04 s, which is the
expected invariance when only the video decoder is replaced.

What this package does **not** claim:

- No throughput / concurrency claim (single-request serial runs only).
- No claim about steps other than the Pika 6-step ladder.
- No claim about the 50-step path (see `prior_50step_p1/` for the quality-only
  p1_motion evidence).
- No claim about memory *outside* the diffusion rank's allocator (the npu-smi
  column is a coarse 2 s-sampled device view, included for cross-check only).

---

## 3. Test matrix

| item | value |
|---|---|
| task | T2VA (request `task=t2va` on the FL2VA DiT) |
| model | `/mnt/weight/MiniMax-H3/FL2VA` |
| adapter | `/mnt/weight/Pika-H3/fl2va` (`sha256 8ed6115d…b9327`, rank 128, alpha 128) |
| steps | **6** (`num_inference_steps=6`, renoise, video shift 12.0 / audio shift 3.0) |
| shape | 1344×768, 124 frames, 24 fps (5.167 s video; 5.175 s audio) |
| seed | 42 |
| prompt | `A red sports car drives along a coastal road at sunset, camera tracking smoothly, waves crashing on the rocks, cinematic lighting, high detail.` |
| topology | 8× Ascend910 chips 0–7, TP 1 / USP 8 / ring 1, text-encoder TP 8, VAE tile parallel 8, layerwise offload |
| attention | `--diffusion-attention-backend FLASH_ATTN`, `MINDIE_SD_FA_TYPE=ascend_laser_attention` |
| decoders | official (checkpoint default 36-layer) / 12-layer `/mnt/weight/lightx2v/LightVAE/lightvae-lite-h3-decoder.safetensors` / 26-layer `/mnt/weight/light-vae` |
| repeats | 2 warmup + 6 measured per decoder, sequential, one server per decoder |
| profiler | `--enable-diffusion-pipeline-profiler` (identical for all three) |

Full command, versions and payload: `bench/env.txt`, `bench/request_payload.txt`,
`scripts/start_pika_variant.sh`, `scripts/run_variant.sh`.

---

## 4. Performance detail

`bench/t2va_stage_attribution.md` (medians, `[min–max]` over 6 runs):

| stage (s) | official | 12-layer | 26-layer |
|---|---:|---:|---:|
| text encode | 0.711 [0.68–0.73] | 0.407 [0.39–0.41] | 0.541 [0.54–0.54] |
| denoise (6 steps) | 15.781 [15.69–15.79] | 15.821 [15.72–15.89] | 15.780 [15.70–15.80] |
| **video decode + mux (residual)** | 4.259 [4.14–5.07] | 1.807 [1.76–2.72] | 2.974 [2.66–3.51] |
| audio decode | 0.945 [0.94–0.94] | 0.945 [0.94–0.95] | 0.945 [0.94–0.95] |
| stage-0 gen | 21.487 [21.38–21.52] | 18.865 [18.75–18.97] | 19.722 [19.65–19.75] |
| **e2e** | **21.701** [21.51–22.51] | **18.980** [18.84–19.97] | **20.197** [19.93–20.69] |

Two caveats, stated up front:

1. **`video_vae.decode_latent` is not a profiler row.** The sync endpoint streams
   chunks through `video_vae.decode_with_chunks` + `ChunkedVideoMP4Session`
   instead of `MiniMaxH3Pipeline.decode`, so the pre-registered target never
   fires. The decoder cost is therefore reported as a **residual**
   (`e2e − encode − diffuse − audio_decode`), which also contains the MP4 mux.
   The mux settings, frames and resolution are identical across the three runs,
   so the residual *difference* is the decoder difference; the residual *level*
   is not a pure decoder number.
2. **`encode_prompt` differs by up to 0.30 s** although the text encoder is the
   same code and the same weights. It tracks the co-resident weight/offload
   layout of each server rather than any decoder compute. It is left in the
   table unadjusted: `Δe2e (−2.72 s) = Δdecode+mux (−2.45 s) + Δencode (−0.30 s)
   + noise`, and the decoder-only figure is the residual delta.

Memory method: `X-Peak-Memory-MB` is `torch.accelerator.max_memory_reserved()` on
the diffusion rank, sampled after `reset_peak_memory_stats()` at the start of the
request (`vllm_omni/diffusion/worker/diffusion_model_runner.py:_sample_peak_memory_mb`).
It is the per-request allocator high-water mark, stable to the MB across the 6
repeats (25 066 / 15 846 / 20 606 MB in every single run).

---

## 5. Quality

`quality/metrics.md`, `quality/metrics.json` — full-resolution RGB
(`data_range=255`), per-frame, 124 frames, SSIM `channel_axis=2`:

| pair | PSNR mean | PSNR min | SSIM mean | SSIM min |
|---|---:|---:|---:|---:|
| official ↔ 12-layer | 33.4818 dB | 31.4239 | 0.931783 | 0.913561 |
| official ↔ 26-layer | 38.5811 dB | 37.5196 | 0.962517 | 0.957489 |
| 12-layer ↔ 26-layer | 33.2908 dB | 31.4758 | 0.929980 | 0.912601 |

The 26-layer decoder is closer to the official output than the 12-layer one, as
expected from 26/36 layers retained vs 12/36.

Because every variant is bit-reproducible (see below), one MP4 per decoder is
complete coverage of this configuration — not a lucky sample.

---

## 6. Reproducibility and media integrity

- `bench/media_md5.txt`: all 8 requests of each decoder (2 warmups + 6 measured)
  produced the **same md5**. Same seed + same decoder ⇒ byte-identical MP4.
  `official 2e2d7ede…`, `12layer af0875d7…`, `26layer 74e7c28f…`.
- `bench/audio_alignment.md`: video 5.167 s vs audio 5.175 s (A/V delta −8 ms,
  i.e. audio 8 ms longer, the known 124-frame vs 124.2-frame rounding); audio PCM sha256 `8e72ef35…` is identical across the three decoders — only the video
  decoder was swapped.
- `bench/media_probe.json`: container/stream probe of the packaged MP4s
  (codec, 1344×768, 24 fps, 124 frames, audio 2ch/44.1 kHz) decoded with PyAV,
  no re-encode.

Reproduce the whole thing:

```bash
bash scripts/start_pika_variant.sh        # VARIANT=official|12layer|26layer PORT=9399
bash scripts/run_variant.sh official      # 2 warmup + 6 measured
python3 scripts/analyze_runs.py           # bench/t2va_runs.csv + summary
python3 scripts/media_metrics.py          # PSNR/SSIM + audio + probe
python3 scripts/write_reports.py          # markdown tables
bash scripts/collect_env.sh               # bench/env.txt
```

---

## 7. Layout

```text
pr10106_t2va_evidence_20261214_pika6step/
├── README.md                      # this file
├── COMPLETENESS.md                # spec item → PASS/PARTIAL/FAIL
├── HEAD_NOTE.md                   # binding to f84ef9992, what the local port is (not included)
├── bench/
│   ├── t2va_runs.csv              # 18 measured rows, per-request raw metrics
│   ├── t2va_summary.csv           # per-variant aggregates
│   ├── t2va_stage_attribution.md  # stage table + delta vs official
│   ├── audio_alignment.md         # durations, A/V delta, PCM sha
│   ├── media_md5.txt              # determinism proof, 24 files
│   ├── media_probe.json           # container/stream probe
│   ├── quality_pairs.json         # PSNR/SSIM raw
│   ├── env.txt                    # versions, topology, launch, took-effect grep
│   ├── request_payload.txt        # exact multipart payload
│   ├── checkpoint_sha256.txt      # decoder hashes
│   ├── audio_check.json           # audio PCM sha256 + A/V durations
│   ├── patch_reproduction.md      # patch → pristine head, byte-identical check
│   ├── pika_adapter.sha256        # adapter hash
│   └── pika_port_local.patch      # Pika deployment port (reproducibility only, no PR commit)
├── raw/
│   ├── headers/*.headers          # 24 raw HTTP responses (x-stage-durations, x-peak-memory-mb, x-inference-time-s)
│   └── hbm/*.log                  # raw npu-smi samples, 6 per decoder
├── quality/{metrics.md,metrics.json,manifest.json}
├── media/{official,12layer,26layer}_m1.mp4
├── logs/                          # server logs (per decoder), request logs, npu-smi HBM samples
├── scripts/                       # start / run / analyze / report / env
└── code/{PR_HEAD.txt,file_sha256.txt}
```

---

## 8. 中文摘要

- **被测代码**：PR #10106 head `f84ef9992`，另加 `bench/pika_port_local.patch`（Pika 适配器移植，4 个文件、134 行，**仅供复现，不向 PR 加 commit**）。补丁可干净打到 `f84ef9992` 并逐字节复现实测树（`bench/patch_reproduction.md`）；PR 修的 LightVAE 文件一字未改（`code/file_sha256.txt`）。
- **模型**：pika-h3 6-step（renoise，knots 7 点，video shift 12.0 / audio shift 3.0），T2VA，1344×768 / 124 帧 / seed 42。
- **性能**（每组 2 预热 + 6 实测，中位数）：official 36 层 **21.70 s**；12 层 **18.98 s（−2.72 s，−12.5%）**；26 层 **20.20 s（−1.50 s，−6.9%）**。其中解码+封装残差从 4.26 s 降到 1.81 s / 2.97 s，去噪段三组一致（15.78–15.82 s）。
- **显存**：请求内分配器峰值 25 066 → **15 846 MB（−9.2 GB，−36.8%）** / **20 606 MB（−4.5 GB，−17.8%）**。
- **质量**：official↔12 层 33.48 dB / SSIM 0.9318；official↔26 层 38.58 dB / SSIM 0.9625；12↔26 层 33.29 dB / 0.9300。
- **可复现**：每个解码器的 8 次请求输出 MP4 md5 完全一致；三组音频 PCM 完全一致；A/V 差 8 ms。
- **缺口**：基础模型 135 GB 未算 sha256；仅单 prompt、单并发、chips 0–7；Pika 移植未上游化（仅以补丁形式随包提供）。

---

## 9. Known gaps

1. Base checkpoint `/mnt/weight/MiniMax-H3/FL2VA` (135 GB) has no sha256 — path,
   mtime and the adapter hash are recorded instead.
2. One prompt, one shape, one seed, serial requests. Not a throughput benchmark.
3. The local Pika port is not upstreamed. It **is** included as
   `bench/pika_port_local.patch` (reproducibility only, no PR commit) and
   `bench/patch_reproduction.md` proves it rebuilds the measured tree
   byte-identically from `f84ef9992`.
4. `npu-smi` HBM samples are 2 s-granular and may miss sub-2 s peaks; the
   allocator high-water mark is the authoritative memory figure.
5. Driver version is only available as `npu-smi 26.1.1` (the board does not
   report a driver string in this container).
