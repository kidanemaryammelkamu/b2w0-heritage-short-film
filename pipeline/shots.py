"""Stage 5 - moving shots: keyframe -> clip, in both aspect ratios.

Primary path: deterministic FFmpeg Ken Burns (zoompan) per storyboard `motion.kenburns`.
`motion.mode = "wan"` is reserved for Wan 2.2 image-to-video on Kaggle; when no Wan clip
exists for a shot, it falls back to Ken Burns and logs status "fallback".
The square keyframe is centre-cropped to 9:16 and to 16:9, upscaled 2x before zoompan
(reduces zoompan jitter), and rendered at 24 fps for exactly `duration_s`.

Outputs: outputs/shots/vertical/<id>.mp4 (1080x1920), outputs/shots/horizontal/<id>.mp4 (1920x1080)
Run: python -m pipeline.shots [--only s04]
"""
from __future__ import annotations

import argparse
import subprocess
import sys

from pipeline.utils import ROOT, StageCache, Timer, input_key, load_storyboard, log_call

sys.stdout.reconfigure(encoding="utf-8")
FPS = 24
ASPECTS = {"vertical": (1080, 1920, "crop=ih*9/16:ih"), "horizontal": (1920, 1080, "crop=iw:iw*9/16")}
KEYFRAMES = ROOT / "outputs" / "keyframes"
WAN_DIR = ROOT / "outputs" / "wan"


def zoompan_expr(direction: str, strength: float, frames: int) -> tuple[str, str, str]:
    p = f"(on/{max(frames - 1, 1)})"           # progress 0 -> 1
    cx, cy = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    full = f"(1+{strength})"
    return {
        "zoom_in":   (f"1+{strength}*{p}", cx, cy),
        "zoom_out":  (f"1+{strength}*(1-{p})", cx, cy),
        "pan_right": (full, f"(iw-iw/zoom)*{p}", cy),
        "pan_left":  (full, f"(iw-iw/zoom)*(1-{p})", cy),
        "pan_up":    (full, cx, f"(ih-ih/zoom)*(1-{p})"),
        "pan_down":  (full, cx, f"(ih-ih/zoom)*{p}"),
    }[direction]


def render(src, out, w: int, h: int, crop: str, direction: str, strength: float, seconds: float) -> None:
    frames = round(seconds * FPS)
    z, x, y = zoompan_expr(direction, strength, frames)
    vf = (f"{crop},scale={w * 2}:{h * 2}:flags=lanczos,"
          f"zoompan=z='{z}':x='{x}':y='{y}':d={frames}:s={w}x{h}:fps={FPS},setsar=1,format=yuv420p")
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(src), "-vf", vf,
           "-frames:v", str(frames), "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-r", str(FPS), str(out)]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr[-1500:])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="force-regenerate one shot id")
    args = ap.parse_args()
    sb = load_storyboard()
    cache = StageCache("shots")

    for shot in sb["shots"]:
        sid, motion = shot["id"], shot["motion"]
        src = KEYFRAMES / f"{sid}.jpg"
        if not src.exists():
            raise SystemExit(f"shots: missing keyframe {src.name}; run `python -m pipeline.keyframes` first")
        mode = motion["mode"]
        if mode == "wan" and not (WAN_DIR / f"{sid}.mp4").exists():
            log_call(stage="shots", provider="local", model="ffmpeg-kenburns", item_id=sid, status="fallback",
                     latency_s=0.0, params={"requested": "wan", "reason": "no Wan clip available"})
            mode = "kenburns"
        kb = motion.get("kenburns", {"direction": "zoom_in", "strength": 0.08})
        direction = kb["direction"] if mode == "kenburns" else "zoom_in"
        strength = kb["strength"] if mode == "kenburns" else 0.0  # "still" = no movement
        for aspect, (w, h, crop) in ASPECTS.items():
            item = f"{aspect}/{sid}"
            out = cache.dir / aspect / f"{sid}.mp4"
            out.parent.mkdir(parents=True, exist_ok=True)
            params = {"mode": mode, "direction": direction, "strength": strength, "seconds": shot["duration_s"],
                      "size": f"{w}x{h}", "fps": FPS}
            key = input_key(params, upstream_files=[src])
            if cache.is_fresh(item, key) and args.only != sid:
                print(f"  {item}: cached")
                continue
            with Timer() as t:
                render(src, out, w, h, crop, direction, strength, shot["duration_s"])
            log_call(stage="shots", provider="local", model="ffmpeg-kenburns", item_id=item, status="ok",
                     latency_s=t.elapsed, params=params, output=out.relative_to(ROOT).as_posix(),
                     cost_usd_list_equiv=0.0)
            cache.record(item, key, [out])
            print(f"  {item}: rendered in {t.elapsed:.1f}s")


if __name__ == "__main__":
    main()
