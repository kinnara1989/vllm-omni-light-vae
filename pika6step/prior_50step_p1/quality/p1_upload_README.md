# PR 10106 — 3× T2VA videos (p1_motion)

Same prompt / seed / steps; only the LightVAE decoder differs.

## Files

| # | Decoder | File | Size | md5 |
|---|---|---|---|---|
| 1 | official (default VAE) | `10106_t2va_p1_official.mp4` | 5.38 MB | `9154a35e0c834ae9e13d2d856b4448c0` |
| 2 | 12-layer compact LightVAE | `10106_t2va_p1_12layer.mp4` | 5.38 MB | `f8b1ec50557696cdacdbff01673fc5af` |
| 3 | 26-layer Diffusers LightVAE | `10106_t2va_p1_26layer.mp4` | 5.42 MB | `87b30f25e8d7de7043bef0d72691ae87` |

## Prompt (p1_motion)

> A red sports car drives along a coastal road at sunset, camera tracking smoothly, waves crashing on the rocks, cinematic lighting, high detail.

## Generation config (identical for all three)

- Task: T2VA
- Resolution: 1344×768, 24 fps, 124 frames (5.175 s)
- Sampler: euler, 50 steps
- Seed: 42
- flow_shift: 12.0, audio_flow_shift: 3.0
- Codec: H.264 + AAC (playable)
- PR head: `dace48f58`

## Pixel similarity (p1, RGB full-res, 124-frame mean)

| Pair | PSNR | SSIM |
|---|---:|---:|
| official ↔ 12layer | 34.79 dB | 0.9389 |
| official ↔ 26layer | 39.65 dB | 0.9655 |
| 12layer ↔ 26layer | 34.67 dB | 0.9383 |

## Runtime note

The optional MindIE-SD `EagleSplitNormRopeConcat` op is unsupported on this test SoC (`ascend910_93`), so the unmodified PR code ran its documented eager/Triton fallback for Q/K norm+RoPE. The LightVAE decode path under test is unchanged and all three variants used the same fallback.
