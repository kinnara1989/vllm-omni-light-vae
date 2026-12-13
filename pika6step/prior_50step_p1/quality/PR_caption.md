T2VA evidence for the 26-layer LightVAE decoder. Same prompt, seed and schedule; only the decoder differs (50-step euler, seed 42, flow_shift 12.0 / audio 3.0, 1344x768, 124 frames, H.264+AAC).

1. `10106_t2va_p1_official.mp4` — official default VAE
2. `10106_t2va_p1_12layer.mp4` — 12-layer compact LightVAE
3. `10106_t2va_p1_26layer.mp4` — 26-layer Diffusers LightVAE

Pixel similarity to the official decode (124-frame mean, full 1344x768 RGB):
- 12-layer: PSNR 34.79 dB, SSIM 0.9389
- 26-layer: PSNR 39.65 dB, SSIM 0.9655

Head: `dace48f58`
