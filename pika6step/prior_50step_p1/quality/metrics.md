# PR 10106 T2VA — PSNR / SSIM (p1_motion)

RGB frames, full 1344x768, data_range=255, per-frame mean over 124 frames.

| prompt | pair | PSNR mean (dB) | PSNR min | SSIM mean | SSIM min |
|---|---|---:|---:|---:|---:|
| p1_motion | official ↔ 12layer | 34.7917 | 32.2927 | 0.938878 | 0.913812 |
| p1_motion | official ↔ 26layer | 39.6537 | 38.2954 | 0.965517 | 0.960661 |
| p1_motion | 12layer ↔ 26layer | 34.6715 | 32.2424 | 0.938326 | 0.912811 |
