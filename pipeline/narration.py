"""Stage 2 - narration: one Gemini TTS WAV per shot -> outputs/narration/<shot>.wav

Cache key per shot = narration text + voice + style instruction + model, so editing one
line in storyboard.json regenerates only that line. Also writes timing.json with the
measured duration of every line and warns when a line is too long for its shot.

Run: python -m pipeline.narration [--only s04]
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import sys
import wave

from pipeline.utils import StageCache, call_model, input_key, load_storyboard, log_call
from pipeline.utils.gemini import client

sys.stdout.reconfigure(encoding="utf-8")

LEAD_IN_S = 0.4  # narration starts this long after the cut
TAIL_S = 0.6     # minimum breathing room before the next cut
FALLBACK_TTS_MODEL = "gemini-3.8-flash-lite-tts"  # also lists Amharic in Google's docs


def wav_seconds(path) -> float:
    with wave.open(str(path), "rb") as w:
        return w.getnframes() / w.getframerate()


def tts(text: str, voice: str, style: str, model: str):
    return client().interactions.create(
        model=model,
        input=[{"type": "user_input", "content": [{"type": "text", "text": text,
                "annotations": [{"type": "speech_metadata", "style": style}]}]}],
        response_format={"type": "audio"},
        generation_config={"speech_config": [{"voice": voice}]},
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="regenerate a single shot id even if cached")
    args = ap.parse_args()

    sb = load_storyboard()
    model = os.getenv("GEMINI_TTS_MODEL", "gemini-3.8-flash-tts")
    voice, style = sb["narration_voice"]["voice"], sb["narration_voice"]["style_instruction"]
    cache = StageCache("narration")
    timing, warnings = {}, []

    for shot in sb["shots"]:
        sid, text = shot["id"], shot["narration"]["text"].strip()
        out = cache.dir / f"{sid}.wav"
        if not text:  # silent shot: drop any stale audio from an earlier version
            out.unlink(missing_ok=True)
            cache._data.pop(sid, None)
            cache.save()
            timing[sid] = {"duration_s": 0.0, "shot_s": shot["duration_s"]}
            continue
        key = input_key({"text": text, "voice": voice, "style": style, "model": model})
        if cache.is_fresh(sid, key) and args.only != sid:
            log_call(stage="narration", provider="gemini", model=model, item_id=sid, status="cache_hit",
                     cache="hit", latency_s=0.0, output=f"outputs/narration/{sid}.wav")
            print(f"  {sid}: cached")
        else:
            resp, used = None, None
            for m in dict.fromkeys([model, FALLBACK_TTS_MODEL]):  # FAILURES.md F-009
                try:
                    resp = call_model(lambda: tts(text, voice, style, m), stage="narration", provider="gemini",
                                      model=m, item_id=sid, attempts=3, base_delay_s=5.0, timeout_s=75,
                                      params={"voice": voice, "style": style, "text_chars": len(text)},
                                      output=f"outputs/narration/{sid}.wav", cost_usd_list_equiv=0.0)
                    used = m
                    break
                except Exception as e:
                    print(f"  {sid}: {m} failed ({type(e).__name__}); trying fallback")
            if resp is None:
                raise SystemExit(f"narration: every TTS model failed for {sid}; rerun later (cached lines are kept)")
            out.write_bytes(base64.b64decode(resp.output_audio.data))
            cache.record(sid, key, [out], seconds=round(wav_seconds(out), 2), model=used)
            print(f"  {sid}: generated with {used} ({wav_seconds(out):.1f}s)")
        secs = wav_seconds(out) / sb["narration_voice"].get("tempo", 1.0)  # as heard after atempo
        timing[sid] = {"duration_s": round(secs, 2), "shot_s": shot["duration_s"]}
        if secs + LEAD_IN_S + TAIL_S > shot["duration_s"]:
            need = secs + LEAD_IN_S + TAIL_S
            warnings.append(f"{sid}: narration {secs:.1f}s needs a shot of at least {need:.1f}s (has {shot['duration_s']}s)")

    (cache.dir / "timing.json").write_text(json.dumps(timing, indent=2) + "\n", encoding="utf-8")
    total = sum(t["duration_s"] for t in timing.values())
    print(f"narration: {total:.1f}s of speech across {len(timing)} shots")
    for w in warnings:
        print("  WARNING", w)


if __name__ == "__main__":
    main()
