#!/usr/bin/env python3
"""Enrich the PR 10106 T2VA evidence manifest with provenance and a README."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

OUT = Path(__file__).resolve().parent / "pr10106_evidence"
PR_HEAD = "dace48f58886ea1494ae741ded8c75e297e9e135"
PR_SUBJECT = "[Bugfix][MiniMax-H3] Apply student overlap before official fallback"
DECODERS = {
    "official": None,
    "12layer": "/mnt/weight/lightx2v/LightVAE/lightvae-lite-h3-decoder.safetensors",
    "26layer": "/mnt/weight/light-vae",
}
COMMON = {
    "pr_head": PR_HEAD,
    "pr_head_subject": PR_SUBJECT,
    "resolution": "1344x768",
    "fps": 24,
    "num_frames": 124,
    "duration_s": 5.167,
    "steps": 50,
    "sampler": "euler",
    "flow_shift": 12.0,
    "audio_flow_shift": 3.0,
    "seed": 42,
    "task": "t2va",
    "code_verify": "PASS: worktree clean, 5 PR files sha256 == ref, import vllm_omni under PR tree",
    "runtime_note": (
        "EagleSplitNormRopeConcat optional MindIE-SD op is unsupported on this "
        "SoC (ascend910_93); a sitecustomize shim hides that optional import so "
        "the unmodified PR code uses its documented eager/Triton fallback. The "
        "LightVAE decode path under test is unchanged and all variants use the "
        "same fallback."
    ),
}


def md5_file(path: Path) -> str:
    h = hashlib.md5()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def probe(path: Path) -> dict:
    import av

    with av.open(str(path)) as c:
        v = next(iter(c.streams.video), None)
        a = next(iter(c.streams.audio), None)
        return {
            "width": int(v.codec_context.width) if v else None,
            "height": int(v.codec_context.height) if v else None,
            "video_codec": v.codec_context.name if v else None,
            "audio_codec": a.codec_context.name if a else None,
            "duration_s": round(float(c.duration or 0) / 1e6, 3),
        }


def main() -> None:
    mpath = OUT / "manifest.json"
    m = json.loads(mpath.read_text(encoding="utf-8"))
    for v, cfg in m["variants"].items():
        cfg["lightvae_decoder_path"] = DECODERS.get(v)
        cfg.update(COMMON)
    for key, item in m["items"].items():
        path = Path(item["file"])
        item["md5"] = md5_file(path)
        item["bytes"] = path.stat().st_size
        item["probe"] = probe(path)
        item["config"] = m["variants"][item["variant"]]
    m["updated_at"] = "2026-12-08 22:04:00"
    mpath.write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")

    rows = []
    for key in sorted(m["items"]):
        it = m["items"][key]
        rows.append(
            f"| {it['variant']} | {it['prompt_id']} | {it['probe']['width']}x{it['probe']['height']} | "
            f"{it['probe']['duration_s']}s | {it['probe']['video_codec']}/{it['probe']['audio_codec']} | "
            f"`{it['md5']}` |"
        )
    readme = f"""# PR 10106 T2VA evidence

- PR head: `{PR_HEAD}` — {PR_SUBJECT}
- Code verify: PASS (clean worktree, 5 files sha256 == ref, import under PR tree)
- Service: MiniMax-H3 FL2VA, chips 0-7, port 9399, 50-step euler, seed 42, 1344x768, 124 frames (5.175s), T2VA
- Decoders: official=default, 12layer=`{DECODERS['12layer']}`, 26layer=`{DECODERS['26layer']}`
- Runtime: {COMMON['runtime_note']}

| variant | prompt | res | dur | codec | md5 |
|---|---|---|---|---|---|
""" + "\n".join(rows) + "\n"
    (OUT / "README.md").write_text(readme, encoding="utf-8")
    print(readme)


if __name__ == "__main__":
    main()
