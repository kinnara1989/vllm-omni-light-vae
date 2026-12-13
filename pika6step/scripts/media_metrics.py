#!/usr/bin/env python3
"""Media validation + quality metrics for the Pika-H3 6-step LightVAE A/B run.

Checks (all from the packaged MP4 bytes, no re-encode):
  * container/stream sanity: video + audio streams, frame count, durations
  * intra-decoder determinism (same decoder, later measured run vs m1)
  * cross-decoder PSNR / SSIM (official vs 12layer vs 26layer) per frame
  * audio PCM md5 per decoder and audio-vs-video duration delta
"""

from __future__ import annotations

import hashlib
import json
from itertools import combinations

import av
import numpy as np
from skimage.metrics import peak_signal_noise_ratio, structural_similarity

import os
from pathlib import Path

ROOT = Path(os.environ.get("EVIDENCE_ROOT", "/mnt/share_space/c00825196/Project/pika-h3/pr10106_run_f84_pika"))
MEDIA = (ROOT / "out" / "media") if (ROOT / "out" / "media").is_dir() else (ROOT / "media")
BENCH = (ROOT / "bench") if (ROOT / "bench").is_dir() else (ROOT / "quality")
BENCH.mkdir(parents=True, exist_ok=True)
RESULTS = (ROOT / "bench") if (ROOT / "bench").is_dir() else (ROOT / "quality")


def probe(path: Path) -> dict:
    with av.open(str(path)) as c:
        v = c.streams.video[0]
        a = c.streams.audio[0] if c.streams.audio else None
        info = {
            "file": path.name,
            "video_codec": v.codec_context.name,
            "width": v.codec_context.width,
            "height": v.codec_context.height,
            "fps": float(v.average_rate) if v.average_rate else None,
            "video_duration_s": round(float(v.duration * v.time_base), 3) if v.duration else None,
            "audio_codec": a.codec_context.name if a else None,
            "audio_channels": a.codec_context.channels if a else None,
            "audio_rate_hz": a.codec_context.sample_rate if a else None,
            "audio_duration_s": round(float(a.duration * a.time_base), 3) if a and a.duration else None,
            "size_bytes": path.stat().st_size,
        }
        info["frames"] = sum(1 for _ in c.decode(v))
    return info


def audio_pcm(path: Path) -> tuple[bytes, float]:
    chunks = []
    with av.open(str(path)) as c:
        stream = c.streams.audio[0]
        rate = stream.codec_context.sample_rate
        for frame in c.decode(stream):
            arr = frame.to_ndarray()
            chunks.append(arr.tobytes())
        dur = float(stream.duration * stream.time_base) if stream.duration else None
    return hashlib.sha256(b"".join(chunks)).hexdigest(), dur


def decode_frames(path: Path):
    with av.open(str(path)) as c:
        for frame in c.decode(c.streams.video[0]):
            yield frame.to_ndarray(format="rgb24")


def compare(a: Path, b: Path) -> dict:
    psnrs, ssims = [], []
    fa, fb = decode_frames(a), decode_frames(b)
    while True:
        try:
            x = next(fa)
        except StopIteration:
            x = None
        try:
            y = next(fb)
        except StopIteration:
            y = None
        if x is None or y is None:
            break
        if x.shape != y.shape:
            raise RuntimeError(f"shape mismatch {a.name} {x.shape} vs {b.name} {y.shape}")
        if np.array_equal(x, y):
            psnrs.append(float("inf"))
            ssims.append(1.0)
        else:
            psnrs.append(float(peak_signal_noise_ratio(x, y, data_range=255)))
            ssims.append(float(structural_similarity(x, y, channel_axis=2, data_range=255)))
    finite = [p for p in psnrs if p != float("inf")]
    return {
        "a": a.name,
        "b": b.name,
        "frames_compared": len(psnrs),
        "identical_frames": sum(1 for p in psnrs if p == float("inf")),
        "psnr_mean_db": round(float(np.mean(finite)), 4) if finite else None,
        "psnr_min_db": round(float(np.min(finite)), 4) if finite else None,
        "psnr_max_db": round(float(np.max(finite)), 4) if finite else None,
        "ssim_mean": round(float(np.mean(ssims)), 6),
        "ssim_min": round(float(np.min(ssims)), 6),
        "ssim_max": round(float(np.max(ssims)), 6),
    }


probes = {}
audio = {}
for variant in ["official", "12layer", "26layer"]:
    for tag in ["m1", "m2"]:
        path = MEDIA / f"{variant}_{tag}.mp4"
        if not path.exists():
            continue
        probes[path.name] = probe(path)
        if tag == "m1":
            digest, dur = audio_pcm(path)
            audio[variant] = {
                "audio_pcm_sha256": digest,
                "audio_duration_s": dur,
                "video_duration_s": probes[path.name]["video_duration_s"],
                "av_delta_ms": round(
                    (probes[path.name]["video_duration_s"] - dur) * 1000, 1
                )
                if dur and probes[path.name]["video_duration_s"]
                else None,
            }

pairs = {}
for a, b in combinations(["official", "12layer", "26layer"], 2):
    fa, fb = MEDIA / f"{a}_m1.mp4", MEDIA / f"{b}_m1.mp4"
    if fa.exists() and fb.exists():
        pairs[f"{a}__vs__{b}"] = compare(fa, fb)
for variant in ["official", "12layer", "26layer"]:
    fa, fb = MEDIA / f"{variant}_m1.mp4", MEDIA / f"{variant}_m2.mp4"
    if fa.exists() and fb.exists():
        pairs[f"{variant}__determinism_m1_vs_m2"] = compare(fa, fb)

(RESULTS / "media_probe.json").write_text(json.dumps(probes, indent=2) + "\n")
(RESULTS / "quality_pairs.json").write_text(json.dumps(pairs, indent=2) + "\n")
(RESULTS / "audio_check.json").write_text(json.dumps(audio, indent=2) + "\n")

print(json.dumps({"audio": audio}, indent=2))
for name, m in pairs.items():
    print(
        name,
        "frames=", m["frames_compared"],
        "identical=", m["identical_frames"],
        "psnr_mean=", m["psnr_mean_db"],
        "ssim_mean=", m["ssim_mean"],
    )
