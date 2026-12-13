# Audio / video alignment

| variant | video dur (s) | audio dur (s) | A/V delta (ms) | audio PCM sha256 |
|---|---:|---:|---:|---|
| official 36-layer | 5.167 | 5.175 | -8.0 | `8e72ef35d7aaa083497a2db7e13a3793…` |
| 12-layer Lite | 5.167 | 5.175 | -8.0 | `8e72ef35d7aaa083497a2db7e13a3793…` |
| 26-layer | 5.167 | 5.175 | -8.0 | `8e72ef35d7aaa083497a2db7e13a3793…` |

PCM digests distinct across decoders: **1** (expected 1: the audio VAE is shared, only the video decoder is swapped).

Media probe (container-level, decoded with PyAV — no re-encode):

- `official_m1.mp4`: h264 1344x768 @ 24 fps, 124 frames, 5.167 s; audio aac 2ch @ 32000 Hz, 5.175 s
- `official_m2.mp4`: h264 1344x768 @ 24 fps, 124 frames, 5.167 s; audio aac 2ch @ 32000 Hz, 5.175 s
- `12layer_m1.mp4`: h264 1344x768 @ 24 fps, 124 frames, 5.167 s; audio aac 2ch @ 32000 Hz, 5.175 s
- `12layer_m2.mp4`: h264 1344x768 @ 24 fps, 124 frames, 5.167 s; audio aac 2ch @ 32000 Hz, 5.175 s
- `26layer_m1.mp4`: h264 1344x768 @ 24 fps, 124 frames, 5.167 s; audio aac 2ch @ 32000 Hz, 5.175 s
- `26layer_m2.mp4`: h264 1344x768 @ 24 fps, 124 frames, 5.167 s; audio aac 2ch @ 32000 Hz, 5.175 s
