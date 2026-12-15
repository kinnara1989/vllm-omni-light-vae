#!/usr/bin/env python3
"""File-backed FL2VA evidence for PR #10106 (official / 12-layer / 26-layer).

Submits the official 768p FL2VA case (first-frame keyframe + prompt) to
``/v1/videos/sync`` as multipart ``input_references`` (real file upload), runs
one warmup and one measured request per variant, and archives playable MP4s
with md5 / ffprobe / e2e timings.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import time
from pathlib import Path

import requests

CASE = Path("/mnt/share_space/c00825196/Project/H3-case/H3-offical-case/fl2va")
KEYFRAME = CASE / "keyframe.png"
PROMPT_FILE = CASE / "prompt.txt"

DEFAULTS = {
    "frames": 124,          # 17n+5 aligned, matches the earlier validated run
    "fps": 24,
    "steps": 50,
    "flow_shift": 12.0,
    "audio_flow_shift": 3.0,
    "seed": 0,              # official FL2VA case seed
    "short_edge": 768,
    "duration": 124 / 24,
}


def md5_file(path: Path) -> str:
    d = hashlib.md5()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            d.update(chunk)
    return d.hexdigest()


def probe(path: Path) -> dict:
    try:
        out = subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries",
             "stream=codec_type,width,height,nb_frames,sample_rate,channels",
             "-show_entries", "format=duration", "-of", "json", str(path)],
            text=True,
        )
        data = json.loads(out)
        v = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), {})
        a = next((s for s in data.get("streams", []) if s.get("codec_type") == "audio"), {})
        return {
            "ok": bool(v),
            "width": v.get("width"),
            "height": v.get("height"),
            "frames": int(v["nb_frames"]) if v.get("nb_frames") else None,
            "duration_s": round(float(data.get("format", {}).get("duration", 0) or 0), 3),
            "audio": {"sample_rate": a.get("sample_rate"), "channels": a.get("channels")} if a else None,
        }
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}


def run_once(endpoint: str, cfg: dict, dest: Path, phase: str, prompt: str) -> dict:
    data = {
        "prompt": prompt,
        "num_frames": str(cfg["frames"]),
        "fps": str(cfg["fps"]),
        "num_inference_steps": str(cfg["steps"]),
        "flow_shift": str(cfg["flow_shift"]),
        "seed": str(cfg["seed"]),
        "short_edge": str(cfg["short_edge"]),
        "extra_params": json.dumps(
            {"task": "fl2va", "duration": cfg["duration"],
             "audio_flow_shift": cfg["audio_flow_shift"], "aspect_ratio": "auto"},
            ensure_ascii=False,
        ),
    }
    tmp = dest.with_suffix(dest.suffix + ".part")
    started = time.perf_counter()
    with KEYFRAME.open("rb") as kf, requests.post(
        endpoint + "/v1/videos/sync",
        data=data,
        files=[("input_references", (KEYFRAME.name, kf, "image/png"))],
        stream=True,
        timeout=(30, 14400),
    ) as resp:
        if resp.status_code != 200:
            raise RuntimeError(f"HTTP {resp.status_code}: {resp.text[:800]}")
        with tmp.open("wb") as out:
            for chunk in resp.iter_content(1 << 20):
                if chunk:
                    out.write(chunk)
    elapsed = time.perf_counter() - started
    os.replace(tmp, dest)
    return {
        "phase": phase,
        "elapsed_s": round(elapsed, 2),
        "bytes": dest.stat().st_size,
        "md5": md5_file(dest),
        "probe": probe(dest),
        "config": cfg,
        "request": {k: v for k, v in data.items() if k != "prompt"},
        "input_files": [{"path": str(KEYFRAME), "md5": md5_file(KEYFRAME), "bytes": KEYFRAME.stat().st_size}],
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--variant", required=True)
    ap.add_argument("--endpoint", default="http://127.0.0.1:9400")
    ap.add_argument("--outdir", default=".")
    ap.add_argument("--decoder-path", default="")
    ap.add_argument("--skip-warmup", action="store_true")
    args = ap.parse_args()

    outdir = Path(args.outdir).resolve()
    vdir = outdir / args.variant
    vdir.mkdir(parents=True, exist_ok=True)
    prompt = PROMPT_FILE.read_text(encoding="utf-8").strip()
    cfg = dict(DEFAULTS)

    requests.get(args.endpoint + "/health", timeout=10).raise_for_status()

    records = []
    if not args.skip_warmup:
        print(f"[warmup] {args.variant} ...", flush=True)
        rec = run_once(args.endpoint, cfg, vdir / "warmup.mp4", "warmup", prompt)
        print(f"[warmup] {rec['elapsed_s']}s md5={rec['md5'][:8]}", flush=True)
        (vdir / "warmup.json").write_text(json.dumps({**rec, "variant": args.variant,
                                                      "decoder_path": args.decoder_path},
                                                     ensure_ascii=False, indent=2), encoding="utf-8")
        records.append(rec)

    print(f"[gen] {args.variant} measured ...", flush=True)
    rec = run_once(args.endpoint, cfg, vdir / "output.mp4", "measured", prompt)
    rec["variant"] = args.variant
    rec["decoder_path"] = args.decoder_path
    (vdir / "output.json").write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[ok] {args.variant} {rec['probe']} {rec['elapsed_s']}s md5={rec['md5']}", flush=True)
    records.append(rec)

    idx = outdir / "index.json"
    index = json.loads(idx.read_text()) if idx.is_file() else {"pr": "10106", "suite": "fl2va_4card", "items": {}}
    index["items"][args.variant] = records
    index["updated_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
    idx.write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
