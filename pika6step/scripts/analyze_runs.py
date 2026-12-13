#!/usr/bin/env python3
"""Build bench CSVs and summary tables for the Pika-H3 6-step LightVAE A/B run."""

from __future__ import annotations

import csv
import json
import re
import statistics
import os
from pathlib import Path

ROOT = Path(os.environ.get("EVIDENCE_ROOT", "/mnt/share_space/c00825196/Project/pika-h3/pr10106_run_f84_pika"))
OUT = ROOT / "out"
HDR = (OUT / "headers") if (OUT / "headers").is_dir() else (ROOT / "raw" / "headers")
LOGS = (ROOT / "logs") if (ROOT / "logs").is_dir() else (ROOT / "raw" / "hbm")
BENCH = ROOT / "bench"
BENCH.mkdir(parents=True, exist_ok=True)
VARIANTS = ["official", "12layer", "26layer"]


def parse_headers(path: Path) -> dict:
    headers = {}
    for line in path.read_text(errors="replace").splitlines():
        if ":" in line and not line.startswith("HTTP/"):
            k, v = line.split(":", 1)
            headers[k.strip().lower()] = v.strip()
    stage = {}
    if raw := headers.get("x-stage-durations"):
        try:
            stage = json.loads(raw)
        except json.JSONDecodeError:
            stage = {}
    return {
        "inference_s": float(headers.get("x-inference-time-s", "nan")),
        "peak_mem_mb": float(headers.get("x-peak-memory-mb", "nan")),
        "stages": stage,
    }


def hbm_peak(log: Path) -> float | None:
    peak = None
    if not log.exists():
        return None
    for line in log.read_text(errors="replace").splitlines():
        m = re.search(r"(\d+)\s*/\s*(\d+)\s*\|?\s*$", line)
        if m:
            used = int(m.group(1))
            peak = used if peak is None else max(peak, used)
    return peak


def pct(values: list[float], q: float) -> float:
    if not values:
        return float("nan")
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    pos = q * (len(ordered) - 1)
    lo, hi = int(pos), min(int(pos) + 1, len(ordered) - 1)
    return ordered[lo] + (ordered[hi] - ordered[lo]) * (pos - lo)


rows = []
stage_keys = set()
for variant in VARIANTS:
    for i in range(1, 7):
        hdr = HDR / f"{variant}_m{i}.headers"
        if not hdr.exists():
            continue
        parsed = parse_headers(hdr)
        stage_keys.update(parsed["stages"])
        rows.append(
            {
                "variant": variant,
                "tag": f"m{i}",
                "http": 200,
                "wall_s": None,
                "inference_s": parsed["inference_s"],
                "peak_mem_mb": parsed["peak_mem_mb"],
                "hbm_peak_mb": hbm_peak(LOGS / f"{variant}_hbm_meas{i}.log"),
                **{f"stage_{k}": v for k, v in parsed["stages"].items()},
            }
        )

# wall time from the curl driver log
wall = {}
for variant in VARIANTS:
    log = LOGS / f"{variant}_requests.log"
    if log.exists():
        for line in log.read_text(errors="replace").splitlines():
            m = re.search(r"variant=(\S+) tag=(\S+) http=(\d+) bytes=(\d+) wall_s=([0-9.]+)", line)
            if m:
                wall[(m.group(1), m.group(2))] = float(m.group(5))
for row in rows:
    row["wall_s"] = wall.get((row["variant"], row["tag"]))

fields = ["variant", "tag", "http", "wall_s", "inference_s", "peak_mem_mb", "hbm_peak_mb"] + sorted(
    f"stage_{k}" for k in stage_keys
)
with (BENCH / "t2va_runs.csv").open("w", newline="") as fh:
    writer = csv.DictWriter(fh, fieldnames=fields)
    writer.writeheader()
    for row in rows:
        writer.writerow({k: row.get(k) for k in fields})

summary = []
for variant in VARIANTS:
    subset = [r for r in rows if r["variant"] == variant]
    if not subset:
        continue
    e2e = [r["inference_s"] for r in subset]
    wall_s = [r["wall_s"] for r in subset if r["wall_s"] is not None]
    mem = [r["peak_mem_mb"] for r in subset]
    hbm = [r["hbm_peak_mb"] for r in subset if r["hbm_peak_mb"] is not None]
    entry = {
        "variant": variant,
        "runs": len(subset),
        "e2e_min_s": min(e2e),
        "e2e_p50_s": pct(e2e, 0.5),
        "e2e_median_s": statistics.median(e2e),
        "e2e_max_s": max(e2e),
        "wall_min_s": min(wall_s) if wall_s else None,
        "wall_p50_s": pct(wall_s, 0.5) if wall_s else None,
        "wall_max_s": max(wall_s) if wall_s else None,
        "peak_mem_min_mb": min(mem),
        "peak_mem_max_mb": max(mem),
        "hbm_peak_mb": max(hbm) if hbm else None,
    }
    for key in sorted(stage_keys):
        vals = [r.get(f"stage_{key}") for r in subset if r.get(f"stage_{key}") is not None]
        if not vals:
            continue
        # Stage values arrive either in seconds (profiler) or milliseconds (stage_*_gen_ms).
        scale = 1000.0 if key.endswith("_ms") else 1.0
        entry[f"{key}_p50_s"] = pct(vals, 0.5) / scale
        entry[f"{key}_min_s"] = min(vals) / scale
        entry[f"{key}_max_s"] = max(vals) / scale
    summary.append(entry)

cols = sorted({k for e in summary for k in e}, key=lambda k: (k != "variant", k))
with (BENCH / "t2va_summary.csv").open("w", newline="") as fh:
    writer = csv.DictWriter(fh, fieldnames=cols)
    writer.writeheader()
    for entry in summary:
        writer.writerow(entry)

print(f"rows={len(rows)} stage_keys={sorted(stage_keys)}")
for entry in summary:
    print(
        entry["variant"],
        "runs=", entry["runs"],
        "e2e p50=%.2fs min=%.2fs max=%.2fs" % (entry["e2e_p50_s"], entry["e2e_min_s"], entry["e2e_max_s"]),
        "wall p50=%s" % (None if entry["wall_p50_s"] is None else round(entry["wall_p50_s"], 2)),
        "peak_mem max=%.0f MB" % entry["peak_mem_max_mb"],
        "hbm_peak=", entry["hbm_peak_mb"],
    )
