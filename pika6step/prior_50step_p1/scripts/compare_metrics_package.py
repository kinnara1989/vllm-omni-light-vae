#!/usr/bin/env python3
"""Recompute PSNR/SSIM for the packaged media layout.

Works on this package's `media/<case>_<decoder>.mp4` files and writes
`quality/metrics_reproduced.{md,json}`. Same metric definition as the original
compare_metrics.py: full-res RGB, data_range=255, per-frame mean over 124 frames.
"""

from __future__ import annotations

import json
from itertools import combinations
from pathlib import Path

import av
import numpy as np
from skimage.metrics import peak_signal_noise_ratio, structural_similarity

ROOT = Path(__file__).resolve().parent.parent
MEDIA = ROOT / "media"
OUT_MD = ROOT / "quality" / "metrics_reproduced.md"
OUT_JSON = ROOT / "quality" / "metrics_reproduced.json"

VARIANTS = ["official", "12layer", "26layer"]
PROMPTS = ["p1_motion"]


def decode_frames(path: Path):
    with av.open(str(path)) as container:
        for frame in container.decode(video=0):
            yield frame.to_ndarray(format="rgb24")


def compare(a: Path, b: Path) -> dict:
    psnrs, ssims = [], []
    n = 0
    for x, y in zip(decode_frames(a), decode_frames(b)):
        if x.shape != y.shape:
            raise RuntimeError(f"shape mismatch {a.name} {x.shape} vs {b.name} {y.shape}")
        try:
            psnrs.append(float(peak_signal_noise_ratio(x, y, data_range=255)))
        except Exception:
            psnrs.append(float("inf"))
        ssims.append(float(structural_similarity(x, y, channel_axis=2, data_range=255)))
        n += 1
    if n == 0:
        raise RuntimeError(f"no frames compared: {a} vs {b}")
    return {
        "frames_compared": n,
        "psnr_mean_db": float(np.mean(psnrs)),
        "psnr_min_db": float(np.min(psnrs)),
        "psnr_max_db": float(np.max(psnrs)),
        "ssim_mean": float(np.mean(ssims)),
        "ssim_min": float(np.min(ssims)),
        "ssim_max": float(np.max(ssims)),
    }


def main() -> int:
    results = {}
    lines = [
        "# PR 10106 T2VA — reproduced PSNR / SSIM",
        "",
        "RGB frames, full 1344x768, data_range=255, per-frame mean over 124 frames.",
        "",
        "| prompt | pair | PSNR mean (dB) | PSNR min | SSIM mean | SSIM min |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for prompt in PROMPTS:
        for a, b in combinations(VARIANTS, 2):
            key = f"{a}__vs__{b}/{prompt}"
            r = compare(MEDIA / f"{prompt}_{a}.mp4", MEDIA / f"{prompt}_{b}.mp4")
            results[key] = r
            lines.append(
                f"| {prompt} | {a} ↔ {b} | {r['psnr_mean_db']:.4f} | "
                f"{r['psnr_min_db']:.4f} | {r['ssim_mean']:.6f} | {r['ssim_min']:.6f} |"
            )
    payload = {
        "metric": "PSNR(dB) / SSIM on RGB frames, full 1344x768, data_range=255",
        "pairs": results,
    }
    OUT_JSON.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
