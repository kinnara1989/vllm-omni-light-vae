# Quality — cross-decoder PSNR / SSIM (Pika 6-step, T2VA)

| pair | frames | identical frames | PSNR mean (dB) | PSNR min | PSNR max | SSIM mean | SSIM min |
|---|---:|---:|---:|---:|---:|---:|---:|
| official ↔ 12layer | 124 | 0 | 33.4818 | 31.4239 | 35.0495 | 0.931783 | 0.913561 |
| official ↔ 26layer | 124 | 0 | 38.5811 | 37.5196 | 40.6044 | 0.962517 | 0.957489 |
| 12layer ↔ 26layer | 124 | 0 | 33.2908 | 31.4758 | 34.7883 | 0.92998 | 0.912601 |
| official__determinism_m1_vs_m2 | 124 | 124 | None | None | None | 1.0 | 1.0 |
| 12layer__determinism_m1_vs_m2 | 124 | 124 | None | None | None | 1.0 | 1.0 |
| 26layer__determinism_m1_vs_m2 | 124 | 124 | None | None | None | 1.0 | 1.0 |

Full-resolution RGB (`data_range=255`), per-frame, SSIM `channel_axis=2`,
mean over all 124 frames. Pairs compare the `m1` MP4s; every measured repeat of a
given decoder produced byte-identical MP4s, so one file per decoder is complete
coverage rather than a sample.
