# Completeness check vs PR performance/quality evidence spec

Date: 2026-12-14
Subject: PR #10106 T2VA, p1_motion, official vs 12-layer vs 26-layer LightVAE
Verdict: **quality evidence complete for p1_motion; performance evidence absent.**
The cited numbers (`34.79 / 39.65 / 34.67 dB`) are **quality** metrics and are
fully supported. Do not use this package to claim latency or memory improvements.

## A. Core principles

| Requirement | Status | Evidence / gap |
|---|---|---|
| Comparable A/B contract: same HW, software, weights, input, seed, precision, topology, flags | PASS | Same host/chips/model/seed/steps/res/topology; same PR head; only `--additional-config` changes. See `bench/env.txt`, `code/PR_HEAD.txt`, logs. |
| Same warmup / measurement count / sync / timing scope / memory method | **PARTIAL** | Warmup is separated, but there are no measured repeats; no explicit `torch.npu.synchronize()`; no memory method. |
| Keep exact commands; report min/median/max; do not cherry-pick | **PARTIAL** | Commands preserved in `scripts/start_variant.sh` + `bench/env.txt`; but no repeats, so min/median/max are not reported. |
| Isolation per claim: same head, switch only; name unchanged stages | PASS (quality) / **PARTIAL** (perf) | Same head; only decoder switch. Audio decoded PCM is bit-identical across variants (`bench/audio_alignment.md`). No stage timings to numerically isolate DiT/audio. |
| Conclusions must be reproducible: traceable per-run records | **PARTIAL** | Per-run e2e is in logs and `bench/t2va_runs.csv`; media + metrics reproducible. No stage records. |
| Component metrics alongside e2e, not replacing it | **FAIL** | No `decode_latent` / denoise / audio decode / mux timings. |

## B. Artifacts by modality

| Requirement | Status | Evidence / gap |
|---|---|---|
| Playable video: frame count / FPS / duration | PASS | 3 MP4s; 124 frames, 24 fps, 5.167 s video; see `bench/audio_alignment.md`. |
| Audio track + alignment check (T2VA) | PASS | AAC 2ch / 32 kHz / 5.175 s / 165600 samples; A/V delta 8 ms; decoded PCM md5 identical across decoders. |
| e2e latency under same frames/res/steps | **FAIL** | Only JIT-inclusive warmup (`166.15 / 164.10 / 166.38 s`); no measured repeats. |
| Peak memory, both allocated and reserved, with method | **FAIL** | Not collected. `peak_alloc_gb` / `peak_reserved_gb` empty; method `not_collected`. |
| Real files, not just hashes/screenshots | PASS | MP4 files included; manifest + md5 + probe. |

## C. Raw per-run CSV

| Requirement | Status | Evidence / gap |
|---|---|---|
| One row per measurement, warmup retained with `phase` | PASS | `bench/t2va_runs.csv`: 3 rows, all `warmup`. |
| P50/P100 only from `measured`, never mixed with cold | PASS (by construction) | No `measured` rows; no percentiles reported. |
| 3–5 measured repeats per decoder | **FAIL** | Zero measured repeats. |
| Timing sync documented | **FAIL** | No `torch.npu.synchronize()` documented. |
| Per-stage columns (`decode_latent_ms`, `denoise_ms`, ...) | **FAIL** | Columns present but empty; not instrumented. |
| Peak memory columns + method | **FAIL** | Empty / `not_collected`. |

## D. Stage attribution table

| Requirement | Status | Evidence / gap |
|---|---|---|
| P50 and P100 for every stage | **FAIL** | `bench/t2va_stage_attribution.md` marks stages `NOT INSTRUMENTED`; no valid P50/P100. |
| Stage rows incl. handoff/idle and roll-up | **PARTIAL** | Rows are present but values are `n/a`/`NOT INSTRUMENTED`. |
| Sanity line: steps/frames/res/seed | PASS | 50 / 124 / 1344x768 / 42. |
| Baseline/candidate SHA | PASS | Both at `dace48f58...`; only decoder config differs. |
| Isolation statement naming unchanged metrics | **PARTIAL** | Statement present; audio invariance proven bitwise; DiT/audio timing not numerically proven. |
| Graph cache/capture/recompile events and max stall | **FAIL** | Not measured. First-request JIT is visible only as a much larger warmup e2e. |

## E. env.txt

| Requirement | Status | Evidence / gap |
|---|---|---|
| Hardware / driver / CANN / software versions | **PARTIAL** | Hardware, npu-smi, CANN 9.3.0, vllm/vllm-ascend/torch/torch_npu/mindiesd recorded. Driver version **UNKNOWN** (not captured at run time). |
| model/checkpoint id + sha256 | **PARTIAL** | Paths recorded; 12-layer and 26-layer hashes computed; base FL2VA 135 GB **sha256 not computed**. |
| prompt / seed / flow_shift / audio_flow_shift | PASS | p1_motion text + sha256; 42 / 12.0 / 3.0. |
| flags / launch cmd / additional-config | PASS | Full `vllm serve` command and per-variant additional-config. |

## F. Playable artifacts

| Requirement | Status | Evidence |
|---|---|---|
| One MP4 per decoder, frame/fps/duration noted | PASS | `media/p1_motion_{official,12layer,26layer}.mp4`. |
| Audio track present + alignment stated | PASS | AAC stereo 32 kHz, 5.175 s, +8 ms vs video, PCM md5 identical across decoders. |
| Openable + run identity confirmable | PASS | md5 in `quality/manifest.json`; prompt/seed/config in `quality/meta/*.json`. |

## G. Suggested directory structure

| Expected | Present |
|---|---|
| `bench/t2va_runs.csv` | yes (warmup only) |
| `bench/t2va_stage_attribution.md` | yes (incomplete, explicit) |
| `bench/env.txt` | yes (partial) |
| `logs/*.log` | yes (3 service logs + run_p1/run_all) |
| `media/<case>_{official,12layer,26layer}.mp4` | yes (p1_motion, 3 files) |

## H. Common 0-score triggers

| Trigger | Status |
|---|---|
| Only summary, no raw records | **No** (raw e2e + per-run CSV) |
| No e2e, only component | **No** (e2e present, but warmup only) |
| Warmup mixed into P50/P100 | **No** (no percentiles reported) |
| Memory only one number, no method | **N/A** (memory missing entirely → still a gap) |
| Inputs/steps/seed/res/topology differ | **No** (identical) |
| Columns on different commits | **No** (same head) |
| Artifacts unopenable | **No** |
| Task mismatch (FL2VA used for T2VA) | **No** (T2VA only) |
| Missing stage attribution / isolation | **Partial** (isolation + audio proof; stage timing missing) |
| Claim speed/save memory without matching baseline | **Not applicable to cited quality claim**; if a speed claim is added, it would fail |

## I. PR #10106-specific notes

| Requirement | Status |
|---|---|
| If evidence is T2VA, PR claim must say T2VA | PASS (package is T2VA only) |
| Three columns on the same head, only `--additional-config` switches decoder | PASS |
| Change only affects video VAE; `decode_latent` is the proven stage; still need e2e + stage split | **PARTIAL**: e2e is warmup-only, stage split missing |
| Playable T2VA MP4 with audio is required | PASS |
| frame/fps/duration + audio alignment on the media | PASS |

## J. Minimum submission checklist

- [x] `bench/*_runs.csv` (warmup only; no measured repeats)
- [x] `bench/*_stage_attribution.md` (present, but marked incomplete)
- [x] `bench/env.txt` (partial: driver and base-model sha missing)
- [x] `logs/*.log` (3 service logs + run-all logs)
- [x] `media/*.mp4` (3 playable files, video+audio, alignment checked)
- [x] PR description link plan (see root `README.md`, section "PR description snippet")
- [ ] 3–5 measured repeats per decoder on p1_motion
- [ ] stage timings (`x-stage-durations` or profiler)
- [ ] peak allocated/reserved memory with method
- [ ] driver version and base FL2VA sha256
