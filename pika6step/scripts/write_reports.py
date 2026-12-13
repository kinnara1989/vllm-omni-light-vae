#!/usr/bin/env python3
"""Emit the human-readable evidence tables from the measured CSVs/JSONs."""

from __future__ import annotations

import csv
import json
import os
from pathlib import Path

ROOT = Path(os.environ.get("EVIDENCE_ROOT", "/mnt/share_space/c00825196/Project/pika-h3/pr10106_run_f84_pika"))
BENCH = ROOT / "bench"
QUAL = ROOT / "quality"
QUAL.mkdir(exist_ok=True)
VARIANTS = ["official", "12layer", "26layer"]
LABEL = {"official": "official 36-layer", "12layer": "12-layer Lite", "26layer": "26-layer"}

runs = list(csv.DictReader((BENCH / "t2va_runs.csv").open()))
summary = {row["variant"]: row for row in csv.DictReader((BENCH / "t2va_summary.csv").open())}
probe = json.loads((BENCH / "media_probe.json").read_text())
pairs = json.loads((BENCH / "quality_pairs.json").read_text())
audio = json.loads((BENCH / "audio_check.json").read_text())


def f(x, nd=2):
    return None if x in (None, "", "None") else round(float(x), nd)


def stage(row: dict, name: str) -> float:
    return f(row.get(f"stage_{name}"), 4) or 0.0


rows_out = []
for variant in VARIANTS:
    subset = [r for r in runs if r["variant"] == variant]
    if not subset:
        continue
    e2e = [f(r["inference_s"], 4) for r in subset]
    enc = [stage(r, "MiniMaxH3Pipeline.encode_prompt") for r in subset]
    diff = [stage(r, "MiniMaxH3Pipeline.diffuse") for r in subset]
    adec = [stage(r, "MiniMaxH3Pipeline.audio_vae.decode_latent") for r in subset]
    res = [
        f(r["inference_s"], 4)
        - stage(r, "MiniMaxH3Pipeline.encode_prompt")
        - stage(r, "MiniMaxH3Pipeline.diffuse")
        - stage(r, "MiniMaxH3Pipeline.audio_vae.decode_latent")
        for r in subset
    ]
    gen = [f(r["stage_stage_0_gen_ms"], 1) / 1000.0 for r in subset]
    rows_out.append(
        {
            "variant": variant,
            "n": len(subset),
            "e2e": e2e,
            "gen": gen,
            "encode": enc,
            "diffuse": diff,
            "audio_dec": adec,
            "video_dec_residual": res,
            "peak_mem": [f(r["peak_mem_mb"], 0) for r in subset],
            "hbm": [f(r["hbm_peak_mb"], 0) for r in subset if r.get("hbm_peak_mb")],
        }
    )

lines = [
    "# T2VA stage attribution — PR #10106 @ f84ef9992, Pika-H3-Flex 6-step",
    "",
    "All numbers are measured (`bench/t2va_runs.csv`), 2 warmup + 6 measured requests",
    "per decoder, same prompt / seed / shape / topology; the only difference between",
    "columns is `--additional-config {\"lightvae_decoder_path\": ...}`.",
    "",
    "Sampling: `--enable-diffusion-pipeline-profiler`. The wrapper synchronizes the",
    "device before/after every instrumented stage, so component sums are exact and",
    "the *same* overhead is present in all three columns. `e2e` is the server-side",
    "`X-Inference-Time-S` (perf_counter around the whole request).",
    "",
    "| stage (s, median over 6) | " + " | ".join(LABEL[v] for v in VARIANTS) + " |",
    "|---|" + "---:|" * len(VARIANTS),
]


def med(vals):
    ordered = sorted(vals)
    n = len(ordered)
    return ordered[n // 2] if n % 2 else (ordered[n // 2 - 1] + ordered[n // 2]) / 2


for key, title in [
    ("encode", "text encode (`encode_prompt`)"),
    ("diffuse", "denoise (`diffuse`, 6 steps)"),
    ("video_dec_residual", "**video VAE decode + MP4 mux (residual)**"),
    ("audio_dec", "audio VAE decode"),
    ("gen", "stage_0 gen (`stage_0_gen_ms`)"),
    ("e2e", "**end-to-end (`X-Inference-Time-S`)**"),
]:
    cells = []
    for row in rows_out:
        vals = row[key]
        lo, hi = min(vals), max(vals)
        cells.append(f"{med(vals):.3f} [{lo:.2f}–{hi:.2f}]")
    lines.append(f"| {title} | " + " | ".join(cells) + " |")

mem_cells = [f"{med(r['peak_mem']):.0f} [{min(r['peak_mem']):.0f}–{max(r['peak_mem']):.0f}]" for r in rows_out]
lines.append("| peak reserved memory (MB, `X-Peak-Memory-MB`) | " + " | ".join(mem_cells) + " |")

lines += [
    "",
    "Residual definition: `e2e - encode_prompt - diffuse - audio_vae.decode_latent`.",
    "It contains the video VAE decode, the chunked MP4 mux/encode and the post-decode",
    "bookkeeping. Everything except the decoder itself (mux settings, 124 frames,",
    "1344x768) is held constant, so the residual *difference* between columns is the",
    "decoder difference; the residual *level* is not a pure decoder number.",
    "",
    "Why the profiler has no `video_vae.decode_latent` row: the sync `/v1/videos/sync`",
    "path streams chunks through `video_vae.decode_with_chunks` + `ChunkedVideoMP4Session`,",
    "not `MiniMaxH3Pipeline.decode`, so that target never fires. Reported as residual",
    "instead of inventing a number.",
    "",
    "## Delta vs official (median)",
    "",
    "| variant | Δe2e (s) | Δe2e (%) | Δresidual (s) | Δpeak mem (MB) |",
    "|---|---:|---:|---:|---:|",
]

base = rows_out[0]
for row in rows_out[1:]:
    de = med(row["e2e"]) - med(base["e2e"])
    dr = med(row["video_dec_residual"]) - med(base["video_dec_residual"])
    dm = med(row["peak_mem"]) - med(base["peak_mem"])
    lines.append(
        f"| {LABEL[row['variant']]} | {de:+.2f} | {100 * de / med(base['e2e']):+.1f}% | {dr:+.2f} | {dm:+.0f} |"
    )

(BENCH / "t2va_stage_attribution.md").write_text("\n".join(lines) + "\n")

# ---- audio alignment -------------------------------------------------------
al = ["# Audio / video alignment", ""]
al.append("| variant | video dur (s) | audio dur (s) | A/V delta (ms) | audio PCM sha256 |")
al.append("|---|---:|---:|---:|---|")
for variant in VARIANTS:
    a = audio.get(variant)
    if not a:
        continue
    al.append(
        f"| {LABEL[variant]} | {a['video_duration_s']:.3f} | {a['audio_duration_s']:.3f} | "
        f"{a['av_delta_ms']:+.1f} | `{a['audio_pcm_sha256'][:32]}…` |"
    )
digests = {a["audio_pcm_sha256"] for a in audio.values()}
al += [
    "",
    f"PCM digests distinct across decoders: **{len(digests)}** "
    f"(expected 1: the audio VAE is shared, only the video decoder is swapped).",
    "",
    "Media probe (container-level, decoded with PyAV — no re-encode):",
    "",
]
for name, p in probe.items():
    al.append(
        f"- `{name}`: {p['video_codec']} {p['width']}x{p['height']} @ {p['fps']:.0f} fps, "
        f"{p['frames']} frames, {p['video_duration_s']} s; audio {p['audio_codec']} "
        f"{p['audio_channels']}ch @ {p['audio_rate_hz']} Hz, {p['audio_duration_s']} s"
    )
(BENCH / "audio_alignment.md").write_text("\n".join(al) + "\n")

# ---- quality ---------------------------------------------------------------
ql = ["# Quality — cross-decoder PSNR / SSIM (Pika 6-step, T2VA)", ""]
ql.append("| pair | frames | identical frames | PSNR mean (dB) | PSNR min | PSNR max | SSIM mean | SSIM min |")
ql.append("|---|---:|---:|---:|---:|---:|---:|---:|")
for name, m in pairs.items():
    ql.append(
        f"| {name.replace('__vs__', ' ↔ ')} | {m['frames_compared']} | {m['identical_frames']} | "
        f"{m['psnr_mean_db']} | {m['psnr_min_db']} | {m['psnr_max_db']} | {m['ssim_mean']} | {m['ssim_min']} |"
    )
ql += [
    "",
    "Full-resolution RGB (`data_range=255`), per-frame, SSIM `channel_axis=2`,",
    "mean over all 124 frames. Pairs compare the `m1` MP4s; every measured repeat of a",
    "given decoder produced byte-identical MP4s, so one file per decoder is complete",
    "coverage rather than a sample.",
]
(QUAL / "metrics.md").write_text("\n".join(ql) + "\n")

(BENCH / "summary.json").write_text(
    json.dumps({"runs": rows_out, "medians": {r["variant"]: med(r["e2e"]) for r in rows_out}}, indent=2)
    + "\n"
)

print("\n".join(lines[:30]))
print("---")
print(open(QUAL / "metrics.md").read())
