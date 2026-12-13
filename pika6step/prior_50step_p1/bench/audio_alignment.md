# Audio track and A/V alignment check — p1_motion

All three files were decoded with PyAV 19.0.2 (full decode of video and audio
streams). Frames and samples below are **actual decoded counts**.

## Per-file A/V

| File | Video | Frames | Video dur | Audio | Audio dur | Samples | A/V delta |
|---|---|---|---:|---|---:|---:|---:|
| p1_motion_official.mp4 | h264 1344x768 | 124 | 5.167 s | aac 2ch 32 kHz | 5.175 s | 165600 | +8 ms |
| p1_motion_12layer.mp4 | h264 1344x768 | 124 | 5.167 s | aac 2ch 32 kHz | 5.175 s | 165600 | +8 ms |
| p1_motion_26layer.mp4 | h264 1344x768 | 124 | 5.167 s | aac 2ch 32 kHz | 5.175 s | 165600 | +8 ms |

- `124 / 24 fps = 5.1667 s`.
- `165600 / 32000 Hz = 5.175 s`.
- Delta = **8.3 ms**, i.e. **1/5 of a 24 fps frame (41.7 ms)**.
- Every file contains a real AAC stereo track at 32 kHz.

## Decoder-invariance of the audio (stronger than alignment)

The **decoded PCM is bit-identical** across official / 12-layer / 26-layer.
This is expected because PR #10106 only changes the video decoder path, and it
confirms no audio-side numerical drift was introduced.

| Prompt | PCM samples per channel | PCM md5 (all 3 decoders) |
|---|---:|---|
| p1_motion | 165600 | `dae099ec1f22465dc955992417e1ddf6` |

Method: decode all audio frames, concatenate to float32 `[2, N]`, md5 the raw
bytes. Equal md5 means equal decoded waveform, not merely equal duration.

## Caveat

AAC is lossy, so this check proves the **decoded** waveforms match. It does not
prove the pre-encode PCM was bit-identical, but combined with the unchanged
audio code path and identical duration it is sufficient to show the decoder
change did not alter the audio track.
