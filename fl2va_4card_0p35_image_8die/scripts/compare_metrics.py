#!/usr/bin/env python3
"""Per-frame PSNR / SSIM between FL2VA (4-card) variants on the measured clip."""

from __future__ import annotations

import json
from itertools import combinations
from pathlib import Path

import av
import numpy as np
from skimage.metrics import peak_signal_noise_ratio, structural_similarity

VARIANTS = ["official", "12layer", "26layer"]


def decode_frames(path: Path):
    with av.open(str(path)) as c:
        stream = c.streams.video[0]
        for frame in c.decode(stream):
            yield frame.to_ndarray(format="rgb24")


def compare(a: Path, b: Path) -> dict:
    psnrs, ssims, n = [], [], 0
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
        psnrs.append(float(peak_signal_noise_ratio(x, y, data_range=255)))
        ssims.append(float(structural_similarity(x, y, channel_axis=2, data_range=255)))
        n += 1
    return {
        "frames_compared": n,
        "psnr_mean_db": round(float(np.mean(psnrs)), 4) if psnrs else None,
        "psnr_min_db": round(float(np.min(psnrs)), 4) if psnrs else None,
        "psnr_max_db": round(float(np.max(psnrs)), 4) if psnrs else None,
        "ssim_mean": round(float(np.mean(ssims)), 6) if ssims else None,
        "ssim_min": round(float(np.min(ssims)), 6) if ssims else None,
        "ssim_max": round(float(np.max(ssims)), 6) if ssims else None,
    }


def main() -> None:
    here = Path(__file__).resolve().parent
    root = here / "evidence_image035" if (here / "evidence_image035").is_dir() else here.parent / "evidence_image035"
    report = {"metric": "PSNR(dB) / SSIM on RGB frames, data_range=255", "pairs": {}}
    for a, b in combinations(VARIANTS, 2):
        pa, pb = root / a / "output.mp4", root / b / "output.mp4"
        if not (pa.is_file() and pb.is_file()):
            print(f"[skip] {a} vs {b}: missing mp4")
            continue
        print(f"[cmp] {a} vs {b}", flush=True)
        report["pairs"][f"{a}__vs__{b}"] = compare(pa, pb)

    (root / "metrics.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = [
        "# PR 10106 FL2VA 4-card/8-die on native vLLM 0.35 image — PSNR / SSIM",
        "",
        "RGB frames, full resolution, data_range=255, per-frame mean over the clip.",
        "",
        "| pair | PSNR mean (dB) | PSNR min | SSIM mean | SSIM min |",
        "|---|---:|---:|---:|---:|",
    ]
    for key, r in report["pairs"].items():
        a, b = key.split("__vs__")
        lines.append(f"| {a} ↔ {b} | {r['psnr_mean_db']} | {r['psnr_min_db']} | {r['ssim_mean']} | {r['ssim_min']} |")
    text = "\n".join(lines) + "\n"
    (root / "metrics.md").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
