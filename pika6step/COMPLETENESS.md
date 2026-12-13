# Completeness audit — PR #10106 Pika 6-step T2VA evidence

Spec = the perf/quality evidence requirements for PR #10106 (comparable A/B,
repeat counts, stage attribution, e2e + component metrics, memory with method,
playable media + audio alignment, raw records, head binding). Every row below is
answered from files in this package only.

| # | requirement | status | evidence / note |
|---|---|---|---|
| 1 | Bind to the current PR head | **PASS** | `code/PR_HEAD.txt` = `f84ef9992…`, `HEAD_NOTE.md`, `bench/env.txt` (`head`, `head_subject`) |
| 2 | Disclose any local change on top of the head | **PASS** | `bench/pika_port_local.patch` (4 files / 134 lines, Pika deployment port, no PR commit), `bench/patch_reproduction.md` (applies to pristine head, byte-identical rebuild), `bench/env.txt` §PR code tree, `code/file_sha256.txt` |
| 3 | Only the decoder differs between A/B(/C) | **PASS** | `bench/env.txt` §Decoder switch; official has no `additional_config`; identical request payload (`bench/request_payload.txt`), seed 42, 1344×768×124, same topology |
| 4 | Proof the switch took effect (no silent fallback) | **PASS** | `bench/env.txt` §Decoder-took-effect: 8/8 SP ranks log `student_layers=12` / `student_layers=26`; official logs no lite-decoder line |
| 5 | 1–2 warmup + ≥5 measured per decoder | **PASS** | 2 warmup + 6 measured per decoder; `logs/*_requests.log`, `bench/t2va_runs.csv` (18 rows) |
| 6 | P50 / P100 + min / median / max | **PASS** | `bench/t2va_summary.csv` (`e2e_p50_s`, `e2e_max_s` = P100, `e2e_min_s`, `e2e_median_s`), 6 samples so P50 = median |
| 7 | End-to-end metric | **PASS** | `X-Inference-Time-S` per request in `bench/t2va_runs.csv`; wall-clock cross-check from curl (`wall_s`) agrees within 0.3 s |
| 8 | Component / stage attribution | **PARTIAL (documented)** | `bench/t2va_stage_attribution.md`: text encode, denoise, audio decode, and video decode+mux as a **residual**. The profiler target `video_vae.decode_latent` never fires on the sync path (`decode_with_chunks` + chunked MP4 session), so the video decoder is not isolated from mux. Residual *delta* is valid because mux/shape/frames are constant. |
| 9 | Peak memory + method | **PASS** | `X-Peak-Memory-MB` = `max_memory_reserved` on the diffusion rank, reset per request (`bench/env.txt`, `bench/t2va_runs.csv`, `bench/t2va_stage_attribution.md` methodology); identical to the MB across the 6 repeats. Cross-check: npu-smi 2 s-sampled device HBM in `logs/*_hbm_meas*.log`. |
| 10 | Playable output | **PASS** | 3 MP4s in `media/`, stream/frame probe in `bench/media_probe.json` (H.264 1344×768 24 fps 124 frames + AAC 2ch 44.1 kHz), decoded frame-by-frame with PyAV |
| 11 | Audio / video alignment | **PASS** | `bench/audio_alignment.md`: video 5.167 s, audio 5.175 s, −8 ms; PCM sha256 identical across decoders |
| 12 | Quality metric | **PASS** | `quality/metrics.md` / `metrics.json`, per-frame PSNR/SSIM over all 124 frames, three pairs |
| 13 | Raw records, not just summaries | **PASS** | `bench/t2va_runs.csv`, `logs/*_requests.log` (http, bytes, wall), 3 server logs, 18 npu-smi sample logs, `bench/media_md5.txt` |
| 14 | Claims backed by measurement only | **PASS** | README §2 ledger, every row points at a raw file; §2 "does not claim" list excludes throughput/concurrency/other step counts |
| 15 | Same benchmark shape as the PR claim | **PASS for 6-step** | The 6-step Pika model is the deployment the PR targets; the older 50-step p1_motion evidence is preserved separately and is **not** reused as performance evidence |

## Deliberate gaps (also in README §9)

1. `video_vae.decode_latent` isolation — see row 8. Closing it needs an
   instrumentation patch in `chunked_video.decode_to_mp4`, i.e. code that is not
   in the PR; not done to keep the measured tree minimal.
2. Peak **allocated** (as opposed to reserved) is not in the HTTP header; the
   framework logs it only at DEBUG. Reserved is the metric the PR's own helper
   documents as authoritative (`_sample_peak_memory_mb`).
3. Base checkpoint sha256 missing (135 GB).
4. Driver string unavailable; `npu-smi 26.1.1` recorded instead.
5. Single prompt / shape / seed; serial requests only.

## Recompute check

Everything below runs directly on this package (`EVIDENCE_ROOT=.`):

```bash
EVIDENCE_ROOT=$PWD python3 scripts/analyze_runs.py    # bench/t2va_runs.csv + t2va_summary.csv from raw/headers + logs
EVIDENCE_ROOT=$PWD python3 scripts/media_metrics.py    # quality_pairs.json / media_probe.json / audio_check.json from media/
EVIDENCE_ROOT=$PWD python3 scripts/write_reports.py    # stage attribution + metrics.md
```

Re-running them reproduces the packaged CSVs and the README §2/§4/§5 tables
exactly; the scripts prefer `out/headers`, `out/media` on a live run tree and
fall back to `raw/headers`, `media/` inside this package.
