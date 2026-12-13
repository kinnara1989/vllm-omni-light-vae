# T2VA E2E stage attribution — p1_motion only (INCOMPLETE)

Status: **no measured runs**. This package contains only the first request after
each service start (`p1_motion`), which is dominated by first-request JIT/compile.
The service was not started with stage timing (`VLLM_OMNI_PRINT_STAGE_TIMING`)
and no profiler was run, so `denoise / video VAE decode / audio decode / mux /
handoff` are **not instrumented**.

Do not use this file to support a latency or memory claim.

## 1. Raw end-to-end (server `[OmniTiming]`, one warmup per decoder)

| decoder | prompt | phase | e2e (s) | client elapsed (s) | request id |
|---|---|---|---:|---:|---|
| official | p1_motion | warmup (first request, includes JIT) | 166.15 | 166.45 | video_sync-b823fd344119d689-9db99768 |
| 12layer | p1_motion | warmup (first request, includes JIT) | 164.10 | 165.08 | video_sync-b3f027654b31d270-aa982f65 |
| 26layer | p1_motion | warmup (first request, includes JIT) | 166.38 | 166.69 | video_sync-a9e06a5ebaaa2f31-930799a2 |

These three values are within 1.4% of each other and are **not** a speed
comparison: they are cold/JIT-inclusive single requests.

## 2. Required table (per spec §4)

| Stage | official P50 | official P100 | 12-layer P50 | 26-layer P50 | 26-layer P100 |
|---|---:|---:|---:|---:|---:|
| total e2e | n/a (no measured runs) | n/a | n/a | n/a | n/a |
| denoise (DiT) | NOT INSTRUMENTED | NOT INSTRUMENTED | NOT INSTRUMENTED | NOT INSTRUMENTED | NOT INSTRUMENTED |
| video VAE decode (decode_latent) | NOT INSTRUMENTED | NOT INSTRUMENTED | NOT INSTRUMENTED | NOT INSTRUMENTED | NOT INSTRUMENTED |
| audio VAE decode | NOT INSTRUMENTED | NOT INSTRUMENTED | NOT INSTRUMENTED | NOT INSTRUMENTED | NOT INSTRUMENTED |
| MP4 encode / postprocess | NOT INSTRUMENTED | NOT INSTRUMENTED | NOT INSTRUMENTED | NOT INSTRUMENTED | NOT INSTRUMENTED |
| response encoding / handoff-idle | NOT INSTRUMENTED | NOT INSTRUMENTED | NOT INSTRUMENTED | NOT INSTRUMENTED | NOT INSTRUMENTED |
| request-to-output roll-up | n/a | n/a | n/a | n/a | n/a |

## 3. Sanity (identical across all columns)

- steps = 50, sampler = euler
- frames = 124, fps = 24, resolution = 1344x768
- seed = 42, flow_shift = 12.0, audio_flow_shift = 3.0
- model = `/mnt/weight/MiniMax-H3/FL2VA`
- PR head = `dace48f58886ea1494ae741ded8c75e297e9e135` (same head for all variants)
- only `--additional-config {"lightvae_decoder_path": ...}` differs
  (official = no additional-config)
- topology = USP 8 / ring 1 / VAE tile parallel 8 / layerwise offload
- DiT dtype = bf16 (confirmed by worker buffer/LoRA-manager log lines)

## 4. Isolation statement

- The PR only changes the **video VAE decoder load/decode path**.
- Audio is **bit-identical** across the three decoders (decoded PCM md5 equal;
  see `audio_alignment.md`), so the audio stage did not change.
- Frames / fps / resolution / steps / seed / sampler / flow_shift are identical,
  so DiT denoise and sampling schedule did not change by construction.
- **Missing numeric proof:** without stage timing we cannot show that
  `denoise` and `audio_decode` stayed numerically unchanged; this is a gap.

## 5. What is needed to make this table valid

1. Start each variant with `VLLM_OMNI_PRINT_STAGE_TIMING=1` (or enable the
   stage profiler) so `x-stage-durations` is emitted.
2. Keep the p1_motion prompt fixed and run **1 warmup + 5 measured** requests
   per decoder; keep warmup out of P50/P100.
3. Collect peak memory with `torch.npu.max_memory_allocated()` +
   `max_memory_reserved()` and annotate the collection method.
4. Keep the same head and only switch `--additional-config`.

Raw records: `bench/t2va_runs.csv`. Env: `bench/env.txt`.
