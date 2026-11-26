"""Stage 4 - music: ACE-Step 1.5 score candidates -> outputs/music/candidate_seed<N>.mp3

Runs ACE-Step 1.5 (MIT licence) through the official Hugging Face Space
`ACE-Step/Ace-Step-v1.5` with gradio_client, so no local GPU or Kaggle session is
needed. One instrumental candidate per seed in storyboard.music.seeds; the director
listens under the narration and records the choice in storyboard.music.chosen_seed
(then `outputs/music/score.mp3` is that candidate).

Cache key per candidate = caption + bpm + key + duration + seed + model.

Run: python -m pipeline.music
"""
from __future__ import annotations

import os
import shutil
import sys

from dotenv import load_dotenv

from pipeline.utils import ROOT, StageCache, call_model, input_key, load_storyboard, log_call

sys.stdout.reconfigure(encoding="utf-8")
load_dotenv(ROOT / ".env")

SPACE = "ACE-Step/Ace-Step-v1.5"
MODEL = "acestep-v15-turbo"
STEPS = 8


def film_seconds(sb) -> float:
    return sum(s["duration_s"] for s in sb["shots"]) + sb["end_card"]["duration_s"]


def main() -> None:
    sb = load_storyboard()
    m = sb["music"]
    duration = round(film_seconds(sb) + 2)  # a little tail to fade out
    cache = StageCache("music")
    client = None

    for seed in m["seeds"][: m["candidates"]]:
        item = f"seed{seed}"
        out = cache.dir / f"candidate_{item}.mp3"
        params = {"caption": m["caption"], "bpm": m["bpm"], "key": m["key"], "duration_s": duration,
                  "instrumental": m["instrumental"], "model": MODEL, "steps": STEPS}
        key = input_key({**params, "seed": seed})
        if cache.is_fresh(item, key):
            log_call(stage="music", provider="hf-space", model=MODEL, item_id=item, status="cache_hit",
                     cache="hit", latency_s=0.0, output=f"outputs/music/{out.name}")
            print(f"  {item}: cached")
            continue
        if client is None:
            from gradio_client import Client
            client = Client(SPACE, token=os.getenv("HF_TOKEN") or None, verbose=False)

        # The Space marks ~49 form fields as required. Start from the Space's own defaults (read at
        # runtime, so a changed form doesn't break us) and override only what the storyboard controls.
        api = client.view_api(return_format="dict", print_info=False)["named_endpoints"]["/generation_wrapper"]
        kwargs = {p["parameter_name"]: p.get("parameter_default") for p in api["parameters"]}
        kwargs.update(
            selected_model=MODEL, generation_mode="custom", simple_query_input="", simple_vocal_language="unknown",
            param_4=m["caption"], param_5="[Instrumental]" if m["instrumental"] else "",
            param_6=m["bpm"], param_7=m["key"], param_8="4",
            param_10=STEPS, param_12=False, param_13=str(seed),
            param_15=duration, param_16=1, param_30="mp3")

        def go():
            return client.predict(**kwargs, api_name="/generation_wrapper")

        result = call_model(go, stage="music", provider="hf-space", model=MODEL, item_id=item, seed=seed,
                            params=params, attempts=2, timeout_s=600, base_delay_s=20,
                            output=f"outputs/music/{out.name}", cost_usd_list_equiv=0.0)
        audio = result[0]
        path = audio if isinstance(audio, str) else (audio or {}).get("path") or (audio or {}).get("value")
        if not path:
            raise SystemExit(f"music: Space returned no audio for {item}: {str(result[:12])[:400]}")
        shutil.copyfile(path, out)
        cache.record(item, key, [out])
        print(f"  {item}: generated -> outputs/music/{out.name}")

    chosen = m.get("chosen_seed")
    if chosen is not None:
        src = cache.dir / f"candidate_seed{chosen}.mp3"
        shutil.copyfile(src, cache.dir / "score.mp3")
        print(f"music: score.mp3 = candidate seed {chosen}")
    else:
        print("music: listen to the candidates and set music.chosen_seed in storyboard.json")


if __name__ == "__main__":
    main()
