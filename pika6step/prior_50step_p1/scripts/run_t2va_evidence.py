#!/usr/bin/env python3
"""Collect T2VA evidence for PR 10106 (official / 12-layer / 26-layer LightVAE).

Run the SAME prompts + seed against three services, each started with a
different ``lightvae_decoder_path``, then archive playable MP4s plus a manifest
(md5, probe info, full request config). T2VA only.

Usage (one call per variant, against the matching service endpoint):

    python run_t2va_evidence.py --variant official  --endpoint http://127.0.0.1:9399 --outdir ./pr10106_evidence
    python run_t2va_evidence.py --variant 12layer   --endpoint http://127.0.0.1:9399 --outdir ./pr10106_evidence
    python run_t2va_evidence.py --variant 26layer   --endpoint http://127.0.0.1:9399 --outdir ./pr10106_evidence
    python run_t2va_evidence.py --summary --outdir ./pr10106_evidence

Resumable: existing valid MP4s are skipped.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import requests

MODEL = "/mnt/weight/MiniMax-H3/FL2VA"

# Packaged copy scoped to p1_motion (the prompt whose videos are uploaded).
DEFAULT_PROMPTS = [
    {
        "id": "p1_motion",
        "prompt": "A red sports car drives along a coastal road at sunset, camera tracking smoothly, "
        "waves crashing on the rocks, cinematic lighting, high detail.",
    },
]

VARIANTS = ("official", "12layer", "26layer")


def md5_file(path: Path) -> str:
    digest = hashlib.md5()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def probe_video(path: Path) -> dict:
    try:
        import av  # type: ignore

        with av.open(str(path)) as container:
            stream = next(iter(container.streams.video), None)
            if stream is None:
                return {"ok": False, "error": "no video stream"}
            return {
                "ok": True,
                "width": int(stream.codec_context.width),
                "height": int(stream.codec_context.height),
                "frames": int(stream.frames) if stream.frames else None,
                "duration_s": round(float(container.duration or 0) / 1e6, 3),
                "codec": stream.codec_context.name,
            }
    except ImportError:
        pass
    try:
        out = subprocess.check_output(
            [
                "ffprobe", "-v", "error", "-select_streams", "v:0",
                "-show_entries", "stream=width,height,codec_name,nb_frames",
                "-show_entries", "format=duration", "-of", "json", str(path),
            ],
            text=True,
        )
        data = json.loads(out)
        stream = (data.get("streams") or [{}])[0]
        return {
            "ok": True,
            "width": stream.get("width"),
            "height": stream.get("height"),
            "frames": int(stream["nb_frames"]) if stream.get("nb_frames") else None,
            "duration_s": round(float(data.get("format", {}).get("duration", 0) or 0), 3),
            "codec": stream.get("codec_name"),
        }
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}


def generate_one(endpoint: str, prompt: dict, cfg: dict, dest: Path) -> None:
    data = {
        "model": cfg["model"],
        "prompt": prompt["prompt"],
        "width": str(cfg["width"]),
        "height": str(cfg["height"]),
        "aspect_ratio": "16:9",
        "num_frames": str(cfg["frames"]),
        "fps": str(cfg["fps"]),
        "num_inference_steps": str(cfg["steps"]),
        "flow_shift": str(cfg["flow_shift"]),
        "seed": str(cfg["seed"]),
        "extra_params": json.dumps(
            {"task": "t2va", "audio_flow_shift": cfg["audio_flow_shift"], "sampler": cfg["sampler"]},
            ensure_ascii=False,
        ),
    }
    tmp = dest.with_suffix(dest.suffix + ".part")
    with requests.post(endpoint + "/v1/videos/sync", data=data, stream=True, timeout=(10, 7200)) as resp:
        if resp.status_code != 200:
            raise RuntimeError(f"HTTP {resp.status_code}: {resp.text[:500]}")
        with tmp.open("wb") as output:
            for chunk in resp.iter_content(1 << 20):
                if chunk:
                    output.write(chunk)
    os.replace(tmp, dest)


def load_manifest(path: Path) -> dict:
    if path.is_file():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            pass
    return {"pr": "10106", "suite": "t2va", "variants": {}, "items": {}}


def save_manifest(path: Path, manifest: dict) -> None:
    manifest["updated_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")


def run_variant(args: argparse.Namespace) -> int:
    outdir = Path(args.outdir).resolve()
    variant_dir = outdir / args.variant
    video_dir = variant_dir / "videos"
    meta_dir = variant_dir / "meta"
    for d in (video_dir, meta_dir):
        d.mkdir(parents=True, exist_ok=True)

    cfg = {
        "model": args.model,
        "width": args.width,
        "height": args.height,
        "frames": args.frames,
        "fps": args.fps,
        "steps": args.steps,
        "sampler": args.sampler,
        "flow_shift": args.flow_shift,
        "audio_flow_shift": args.audio_flow_shift,
        "seed": args.seed,
        "variant": args.variant,
        "endpoint": args.endpoint,
        "lightvae_decoder_path": args.decoder_path,
    }

    if args.dry_run:
        print(json.dumps(cfg, ensure_ascii=False, indent=2))
        return 0

    try:
        requests.get(args.endpoint + "/health", timeout=5).raise_for_status()
    except Exception as exc:  # noqa: BLE001
        print(f"[error] endpoint not healthy: {args.endpoint}: {exc}", file=sys.stderr)
        return 2

    manifest_path = outdir / "manifest.json"
    manifest = load_manifest(manifest_path)
    manifest["variants"][args.variant] = cfg

    prompts = DEFAULT_PROMPTS
    if args.prompts:
        prompts = json.loads(Path(args.prompts).read_text(encoding="utf-8"))

    for prompt in prompts:
        dest = video_dir / f"{prompt['id']}.mp4"
        meta_path = meta_dir / f"{prompt['id']}.json"
        if dest.is_file():
            info = probe_video(dest)
            if info.get("ok") and info.get("width") == args.width and info.get("height") == args.height:
                print(f"[skip] {args.variant}/{prompt['id']} exists ({info['width']}x{info['height']})")
                manifest["items"][f"{args.variant}/{prompt['id']}"] = {
                    "variant": args.variant, "prompt_id": prompt["id"], "prompt": prompt["prompt"],
                    "file": str(dest), "md5": md5_file(dest), "probe": info,
                }
                continue
            dest.unlink(missing_ok=True)

        print(f"[gen ] {args.variant}/{prompt['id']} ...", flush=True)
        started = time.time()
        generate_one(args.endpoint, prompt, cfg, dest)
        info = probe_video(dest)
        if not info.get("ok"):
            print(f"[fail] {args.variant}/{prompt['id']}: {info.get('error')}", file=sys.stderr)
            dest.unlink(missing_ok=True)
            return 1
        record = {
            "variant": args.variant,
            "prompt_id": prompt["id"],
            "prompt": prompt["prompt"],
            "file": str(dest),
            "md5": md5_file(dest),
            "bytes": dest.stat().st_size,
            "elapsed_s": round(time.time() - started, 2),
            "config": cfg,
            "probe": info,
        }
        meta_path.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
        manifest["items"][f"{args.variant}/{prompt['id']}"] = record
        print(f"[ ok ] {args.variant}/{prompt['id']} {info.get('width')}x{info.get('height')} "
              f"{info.get('duration_s')}s md5={record['md5'][:8]}")
        save_manifest(manifest_path, manifest)

    save_manifest(manifest_path, manifest)
    print(f"[done] variant={args.variant} manifest={manifest_path}")
    return 0


def print_summary(outdir: Path) -> int:
    manifest_path = outdir / "manifest.json"
    if not manifest_path.is_file():
        print(f"no manifest at {manifest_path}", file=sys.stderr)
        return 1
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    print(f"PR {manifest.get('pr')} / {manifest.get('suite')}  updated={manifest.get('updated_at')}")
    for name, cfg in manifest.get("variants", {}).items():
        print(f"  variant={name} decoder={cfg.get('lightvae_decoder_path')}")
    print(f"{'variant':10} {'prompt':12} {'res':10} {'dur':6} md5")
    for key, item in sorted(manifest.get("items", {}).items()):
        p = item.get("probe", {})
        print(f"{item['variant']:10} {item['prompt_id']:12} {p.get('width')}x{p.get('height'):<5} "
              f"{p.get('duration_s')} {item.get('md5','')[:12]}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--endpoint", default="http://127.0.0.1:9399")
    parser.add_argument("--variant", choices=VARIANTS)
    parser.add_argument("--outdir", default="./pr10106_evidence")
    parser.add_argument("--model", default=MODEL)
    parser.add_argument("--decoder-path", default=None,
                        help="informational: the lightvae_decoder_path used to start this service")
    parser.add_argument("--prompts", default=None, help="optional JSON list of {id,prompt}")
    parser.add_argument("--width", type=int, default=1344)
    parser.add_argument("--height", type=int, default=768)
    parser.add_argument("--frames", type=int, default=124)
    parser.add_argument("--fps", type=int, default=24)
    parser.add_argument("--steps", type=int, default=50)
    parser.add_argument("--sampler", default="euler")
    parser.add_argument("--flow-shift", type=float, default=12.0)
    parser.add_argument("--audio-flow-shift", type=float, default=3.0)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--summary", action="store_true")
    args = parser.parse_args()

    if args.summary:
        return print_summary(Path(args.outdir).resolve())
    if not args.variant:
        parser.error("--variant is required unless --summary")
    return run_variant(args)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        sys.exit(1)
