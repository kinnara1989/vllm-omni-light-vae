# PR 10106 T2VA evidence — p1_motion

- PR head: `dace48f58886ea1494ae741ded8c75e297e9e135` — [Bugfix][MiniMax-H3] Apply student overlap before official fallback
- Code verify: PASS (clean worktree, 5 files sha256 == ref, import under PR tree)
- Service: MiniMax-H3 FL2VA, chips 0-7, port 9399, 50-step euler, seed 42, 1344x768, 124 frames (5.175s), T2VA
- Stack: vllm-omni `0.34.0+npu` + PR #10106 head `dace48f58`, vllm 0.34.0, vllm-ascend `0.19.1rc2.dev3635+g19c063b54`, CANN 9.3.0
- Base model: `/mnt/weight/MiniMax-H3/FL2VA` (official 36-layer video VAE)
- Decoders: official=default, 12layer=`/mnt/weight/lightx2v/LightVAE/lightvae-lite-h3-decoder.safetensors`, 26layer=`/mnt/weight/light-vae`
- Runtime: EagleSplitNormRopeConcat optional MindIE-SD op is unsupported on this SoC (ascend910_93); a sitecustomize shim hides that optional import so the unmodified PR code uses its documented eager/Triton fallback. The LightVAE decode path under test is unchanged and all variants use the same fallback.

| variant | prompt | res | dur | codec | md5 |
|---|---|---|---|---|---|
| 12layer | p1_motion | 1344x768 | 5.175s | h264/aac | `f8b1ec50557696cdacdbff01673fc5af` |
| 26layer | p1_motion | 1344x768 | 5.175s | h264/aac | `87b30f25e8d7de7043bef0d72691ae87` |
| official | p1_motion | 1344x768 | 5.175s | h264/aac | `9154a35e0c834ae9e13d2d856b4448c0` |

The packaged media are `media/p1_motion_{official,12layer,26layer}.mp4`.
