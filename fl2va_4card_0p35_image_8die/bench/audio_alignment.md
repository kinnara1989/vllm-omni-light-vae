# FL2VA 4-card audio alignment

AAC 2ch / 32 kHz (server log `effective_audio_sample_rate=32000`).
PCM md5 = decoded s16le stereo 32 kHz stream; equal md5 means the audio branch is bit-identical across decoders (only the video decoder changes).

| variant | PCM md5 | equal to official |
|---|---|---|
| official | ca6890e29667e8b23502a39298cabe03 | yes |
| 12layer | ca6890e29667e8b23502a39298cabe03 | yes |
| 26layer | ca6890e29667e8b23502a39298cabe03 | yes |
