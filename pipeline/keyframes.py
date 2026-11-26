"""Stage 3 - keyframes: golden reference first, then one still per shot, via Cloudflare Workers AI.

Model: FLUX.2 klein 4B (Apache 2.0). It accepts reference images (`input_image_N`), which is
how identity is kept: every caterpillar shot is conditioned on the same golden reference,
and shots set on the great tree are conditioned on s03. Every prompt ends with the style block.

Note: Cloudflare's klein accepts a seed but does not reproduce the same image for the same
seed (EXPERIMENTS.md E-06). The committed outputs + manifest are therefore the source of
truth; the cache key covers prompt, seed, size, model AND the bytes of every reference image,
so changing the reference regenerates exactly the shots that depend on it.

Run: python -m pipeline.keyframes [--only s04] [--reference-only]
"""
from __future__ import annotations

import argparse
import base64
import os
import sys

import requests
from dotenv import load_dotenv

from pipeline.utils import (ROOT, PermanentError, StageCache, call_model, full_keyframe_prompt, input_key,
                            load_storyboard, log_call)

sys.stdout.reconfigure(encoding="utf-8")
load_dotenv(ROOT / ".env")

MODEL = os.getenv("CLOUDFLARE_IMAGE_MODEL", "@cf/black-forest-labs/flux-2-klein-4b")
SIZE = 1024  # square, subject centred: one image serves both the 9:16 and 16:9 crops


def generate(prompt: str, seed: int, refs: list, item_id: str, out) -> None:
    acct, token = os.environ["CLOUDFLARE_ACCOUNT_ID"], os.environ["CLOUDFLARE_API_TOKEN"]
    url = f"https://api.cloudflare.com/client/v4/accounts/{acct}/ai/run/{MODEL}"

    def go() -> bytes:
        fields = {"prompt": (None, prompt), "seed": (None, str(seed)),
                  "width": (None, str(SIZE)), "height": (None, str(SIZE))}
        for n, path in enumerate(refs):
            fields[f"input_image_{n}"] = (path.name, path.read_bytes(), "image/jpeg")
        r = requests.post(url, headers={"Authorization": f"Bearer {token}"}, files=fields, timeout=120)
        if r.status_code in (400, 401, 403):
            raise PermanentError(f"{r.status_code} {r.text[:300]}")  # bad input or key: retrying won't help
        r.raise_for_status()
        return base64.b64decode(r.json()["result"]["image"])

    img = call_model(go, stage="keyframes", provider="cloudflare", model=MODEL, item_id=item_id, seed=seed,
                     params={"width": SIZE, "height": SIZE, "refs": [p.name for p in refs], "prompt_chars": len(prompt)},
                     output=str(out.relative_to(ROOT).as_posix()), attempts=3, timeout_s=150,
                     cost_usd_list_equiv=0.0)
    out.write_bytes(img)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="force-regenerate one shot id (or 'reference')")
    ap.add_argument("--reference-only", action="store_true")
    args = ap.parse_args()

    sb = load_storyboard()
    cache = StageCache("keyframes")
    style = sb["style"]

    # 1. Golden reference (the caterpillar), generated before any shot.
    ref_path = cache.dir / "reference.jpg"
    ref_prompt = f"{style['reference_prompt']}. {style['style_block']}"
    key = input_key({"prompt": ref_prompt, "seed": style["reference_seed"], "size": SIZE, "model": MODEL})
    if cache.is_fresh("reference", key) and args.only != "reference":
        log_call(stage="keyframes", provider="cloudflare", model=MODEL, item_id="reference", status="cache_hit",
                 cache="hit", latency_s=0.0, output="outputs/keyframes/reference.jpg")
        print("  reference: cached")
    else:
        generate(ref_prompt, style["reference_seed"], [], "reference", ref_path)
        cache.record("reference", key, [ref_path])
        print("  reference: generated")
    if args.reference_only:
        return

    # 2. One keyframe per shot, in storyboard order (refs always point to earlier shots).
    for shot in sb["shots"]:
        sid = shot["id"]
        out = cache.dir / f"{sid}.jpg"
        refs = [ref_path if r == "reference" else cache.dir / f"{r}.jpg" for r in shot["keyframe"].get("refs", [])]
        prompt = full_keyframe_prompt(sb, shot)
        key = input_key({"prompt": prompt, "seed": shot["keyframe"]["seed"], "size": SIZE, "model": MODEL,
                         "refs": shot["keyframe"].get("refs", [])}, upstream_files=refs)
        if cache.is_fresh(sid, key) and args.only != sid:
            log_call(stage="keyframes", provider="cloudflare", model=MODEL, item_id=sid, status="cache_hit",
                     cache="hit", latency_s=0.0, output=f"outputs/keyframes/{sid}.jpg")
            print(f"  {sid}: cached")
            continue
        generate(prompt, shot["keyframe"]["seed"], refs, sid, out)
        cache.record(sid, key, [out], refs=shot["keyframe"].get("refs", []))
        print(f"  {sid}: generated" + (f" (conditioned on {', '.join(shot['keyframe']['refs'])})" if refs else ""))


if __name__ == "__main__":
    main()
