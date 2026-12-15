# PR 10106 FL2VA 4-card/8-die on native vLLM 0.35 image — PSNR / SSIM

RGB frames, full resolution, data_range=255, per-frame mean over the clip.

| pair | PSNR mean (dB) | PSNR min | SSIM mean | SSIM min |
|---|---:|---:|---:|---:|
| official ↔ 12layer | 35.9981 | 34.4108 | 0.948 | 0.940718 |
| official ↔ 26layer | 40.4044 | 39.6376 | 0.966258 | 0.961967 |
| 12layer ↔ 26layer | 35.9697 | 34.5182 | 0.948179 | 0.940848 |
