"""Call each provider once and log real latency to runs.jsonl.

Usage:
  python -m pipeline.smoke_test                # test Gemini text, Gemini TTS, Cloudflare image
  python -m pipeline.smoke_test --list-models  # show which Gemini model IDs your key can use
"""
from __future__ import annotations

import argparse
import base64
import os
import sys
import wave

import requests
from dotenv import load_dotenv

from pipeline.utils import ROOT, call_model

load_dotenv(ROOT / ".env")
sys.stdout.reconfigure(encoding="utf-8")  # Windows console can't print Amharic otherwise (FAILURES.md F-004)
OUT = ROOT / "outputs" / "smoke"
OUT.mkdir(parents=True, exist_ok=True)


def need(name: str) -> str:
    val = os.getenv(name, "")
    if not val or val.startswith("your-"):
        raise SystemExit(f"Missing {name} in .env (copy .env.example to .env and fill it in).")
    return val


_CLIENT = None


def gemini_client():
    """One shared client: a temporary client gets garbage-collected and closed mid-request."""
    global _CLIENT
    if _CLIENT is None:
        from google import genai
        from google.genai import types
        # Without a timeout a stuck request hangs forever (seen in FAILURES.md F-002).
        _CLIENT = genai.Client(api_key=need("GEMINI_API_KEY"),
                               http_options=types.HttpOptions(api_version="v1beta",  # TTS lives in v1beta
                                                              timeout=90_000))  # milliseconds
    return _CLIENT


def list_models() -> None:
    client = gemini_client()
    for m in client.models.list():
        actions = ",".join(getattr(m, "supported_actions", None) or [])
        print(f"{m.name:55s} {actions}")


def test_gemini_text() -> None:
    client, model = gemini_client(), need("GEMINI_TEXT_MODEL")
    prompt = "Translate to Amharic, reply with the translation only: 'The coffee is ready.'"
    resp = call_model(lambda: client.models.generate_content(model=model, contents=prompt),
                      stage="smoke", provider="gemini", model=model, item_id="text",
                      params={"prompt_chars": len(prompt)}, cost_usd_list_equiv=0.0)
    print("  Gemini text OK:", (resp.text or "").strip()[:80])


def test_gemini_tts() -> None:
    # TTS moved from generate_content(speech_config=...) to the Interactions API (FAILURES.md F-003).
    client, model, voice = gemini_client(), need("GEMINI_TTS_MODEL"), os.getenv("GEMINI_TTS_VOICE", "Kore")
    text, style = "ትንሿ ትል እንደገና ወደ ዛፉ ወጣች።", "calm, warm, unhurried storyteller"
    out = OUT / "tts_smoke.wav"
    resp = call_model(
        lambda: client.interactions.create(
            model=model,
            input=[{"type": "user_input", "content": [{"type": "text", "text": text,
                    "annotations": [{"type": "speech_metadata", "style": style}]}]}],
            response_format={"type": "audio"},
            generation_config={"speech_config": [{"voice": voice}]},
        ),
        stage="smoke", provider="gemini", model=model, item_id="tts",
        params={"voice": voice, "style": style, "text_chars": len(text)}, output=str(out.relative_to(ROOT)),
        cost_usd_list_equiv=0.0)
    out.write_bytes(base64.b64decode(resp.output_audio.data))  # complete 24 kHz mono WAV
    with wave.open(str(out), "rb") as w:
        secs = w.getnframes() / w.getframerate()
    print(f"  Gemini TTS OK: {out.relative_to(ROOT)} ({secs:.1f}s of audio)")


def test_cloudflare_image() -> None:
    acct, token, model = need("CLOUDFLARE_ACCOUNT_ID"), need("CLOUDFLARE_API_TOKEN"), need("CLOUDFLARE_IMAGE_MODEL")
    url = f"https://api.cloudflare.com/client/v4/accounts/{acct}/ai/run/{model}"
    payload = {"prompt": "a clay coffee pot (jebena) on a woven mat, warm morning light", "steps": 4, "seed": 42}
    out = OUT / "image_smoke.jpg"

    def go():
        r = requests.post(url, headers={"Authorization": f"Bearer {token}"}, json=payload, timeout=120)
        r.raise_for_status()
        return r.json()

    data = call_model(go, stage="smoke", provider="cloudflare", model=model, item_id="image",
                      params={"steps": 4}, seed=42, output=str(out.relative_to(ROOT)), cost_usd_list_equiv=0.0)
    out.write_bytes(base64.b64decode(data["result"]["image"]))
    print(f"  Cloudflare image OK: {out.relative_to(ROOT)}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--list-models", action="store_true")
    args = ap.parse_args()
    if args.list_models:
        list_models(); return
    failed = []
    for name, fn in [("gemini_text", test_gemini_text), ("gemini_tts", test_gemini_tts),
                     ("cloudflare_image", test_cloudflare_image)]:
        print(f"-> {name}")
        try:
            fn()
        except SystemExit as e:
            print(f"  SKIPPED: {e}"); failed.append(name)
        except Exception as e:
            print(f"  FAILED: {type(e).__name__}: {str(e)[:300]}"); failed.append(name)
    print("\nAll providers OK." if not failed else f"\nNot working yet: {', '.join(failed)} (see runs.jsonl)")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
