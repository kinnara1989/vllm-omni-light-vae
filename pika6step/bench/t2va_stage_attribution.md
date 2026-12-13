# T2VA stage attribution — PR #10106 @ f84ef9992, Pika-H3-Flex 6-step

All numbers are measured (`bench/t2va_runs.csv`), 2 warmup + 6 measured requests
per decoder, same prompt / seed / shape / topology; the only difference between
columns is `--additional-config {"lightvae_decoder_path": ...}`.

Sampling: `--enable-diffusion-pipeline-profiler`. The wrapper synchronizes the
device before/after every instrumented stage, so component sums are exact and
the *same* overhead is present in all three columns. `e2e` is the server-side
`X-Inference-Time-S` (perf_counter around the whole request).

| stage (s, median over 6) | official 36-layer | 12-layer Lite | 26-layer |
|---|---:|---:|---:|
| text encode (`encode_prompt`) | 0.711 [0.68–0.73] | 0.407 [0.39–0.41] | 0.541 [0.54–0.54] |
| denoise (`diffuse`, 6 steps) | 15.781 [15.69–15.79] | 15.821 [15.72–15.89] | 15.780 [15.70–15.80] |
| **video VAE decode + MP4 mux (residual)** | 4.259 [4.14–5.07] | 1.807 [1.76–2.72] | 2.974 [2.66–3.51] |
| audio VAE decode | 0.945 [0.94–0.94] | 0.945 [0.94–0.95] | 0.945 [0.94–0.95] |
| stage_0 gen (`stage_0_gen_ms`) | 21.487 [21.38–21.52] | 18.865 [18.75–18.97] | 19.722 [19.65–19.75] |
| **end-to-end (`X-Inference-Time-S`)** | 21.701 [21.51–22.51] | 18.980 [18.84–19.97] | 20.197 [19.93–20.69] |
| peak reserved memory (MB, `X-Peak-Memory-MB`) | 25066 [25066–25066] | 15846 [15846–15846] | 20606 [20606–20606] |

Residual definition: `e2e - encode_prompt - diffuse - audio_vae.decode_latent`.
It contains the video VAE decode, the chunked MP4 mux/encode and the post-decode
bookkeeping. Everything except the decoder itself (mux settings, 124 frames,
1344x768) is held constant, so the residual *difference* between columns is the
decoder difference; the residual *level* is not a pure decoder number.

Why the profiler has no `video_vae.decode_latent` row: the sync `/v1/videos/sync`
path streams chunks through `video_vae.decode_with_chunks` + `ChunkedVideoMP4Session`,
not `MiniMaxH3Pipeline.decode`, so that target never fires. Reported as residual
instead of inventing a number.

## Delta vs official (median)

| variant | Δe2e (s) | Δe2e (%) | Δresidual (s) | Δpeak mem (MB) |
|---|---:|---:|---:|---:|
| 12-layer Lite | -2.72 | -12.5% | -2.45 | -9220 |
| 26-layer | -1.50 | -6.9% | -1.28 | -4460 |
