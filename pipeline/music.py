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
from pathlib import Path

from dotenv import load_dotenv

from pipeline.utils import ROOT, PermanentError, StageCache, Timer, call_model, input_key, load_storyboard, log_call

sys.stdout.reconfigure(encoding="utf-8")
load_dotenv(ROOT / ".env")

SPACE = "ACE-Step/Ace-Step-v1.5"
MODEL = "acestep-v15-xl-turbo"  # the only model the Space has loaded ("acestep-v15-turbo" -> "Model not fully initialized")
STEPS = 8


SPACE_V1 = "ACE-Step/ACE-Step"
_V1 = None


def generate_v1(m, seed: int, duration: int, item: str, out):
    """ACE-Step v1 Space (MIT). It has no BPM/key fields, so tempo and key go into the tags."""
    global _V1
    if _V1 is None:
        from gradio_client import Client
        _V1 = Client(SPACE_V1, token=os.getenv("HF_TOKEN") or None, verbose=False)
    tags = f"{m['caption']}, {m['bpm']} bpm, {m['key']}, instrumental"

    def go():
        try:
            res = _V1.predict(audio_duration=duration, prompt=tags, lyrics="[instrumental]", infer_step=27,
                              guidance_scale=15.0, scheduler_type="euler", cfg_type="apg", omega_scale=10.0,
                              manual_seeds=str(seed), guidance_interval=0.5, guidance_interval_decay=0.0,
                              min_guidance_scale=3.0, use_erg_tag=True, use_erg_lyric=False, use_erg_diffusion=True,
                              oss_steps=None, guidance_scale_text=0.0, guidance_scale_lyric=0.0,
                              audio2audio_enable=False, ref_audio_strength=0.5, ref_audio_input=None,
                              lora_name_or_path="none", api_name="/__call__")
        except Exception as e:
            if "quota" in str(e).lower():
                raise PermanentError(str(e)) from e
            raise
        res = res if isinstance(res, (list, tuple)) else [res]
        if not res[0]:
            raise RuntimeError(f"no audio returned: {str(res)[:300]}")
        return res

    return call_model(go, stage="music", provider="hf-space", model="ace-step-v1", item_id=item, seed=seed,
                      params={"tags": tags, "duration_s": duration, "infer_step": 27}, attempts=1, timeout_s=600,
                      output=f"outputs/music/{out.name}", cost_usd_list_equiv=0.0)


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
            try:
                res = client.predict(**kwargs, api_name="/generation_wrapper")
                if not res[0]:  # the Space reports failures as a status string, not an exception
                    raise RuntimeError(f"no audio returned; status: {str(res[10])[:300]}")
                return res
            except Exception as e:
                if "quota" in str(e).lower():  # ZeroGPU daily quota: retrying cannot help (FAILURES.md F-015)
                    raise PermanentError(str(e)) from e
                raise

        try:
            result = call_model(go, stage="music", provider="hf-space", model=MODEL, item_id=item, seed=seed,
                                params=params, attempts=1, timeout_s=600,
                                output=f"outputs/music/{out.name}", cost_usd_list_equiv=0.0)
            used = MODEL
        except Exception as e:  # v1.5 Space broken/out of quota (FAILURES.md F-016) -> ACE-Step v1 Space
            print(f"  {item}: {SPACE} failed ({str(e)[:120]}); falling back to {SPACE_V1}")
            try:
                result, used = generate_v1(m, seed, duration, item, out), "ace-step-v1"
            except Exception as e1:  # both hosted ACE-Step Spaces down -> original score composed in code
                print(f"  {item}: {SPACE_V1} failed ({str(e1)[:120]}); composing in code (score_synth)")
                from pipeline.score_synth import compose
                with Timer() as t:
                    compose(sb, seed, out, duration)
                log_call(stage="music", provider="local", model="score_synth (code, no AI)", item_id=item,
                         seed=seed, status="fallback", latency_s=t.elapsed, params=params,
                         output=f"outputs/music/{out.name}", cost_usd_list_equiv=0.0,
                         extra={"reason": "ACE-Step v1.5 Space: model not initialised; v1 Space: RepositoryNotFoundError"})
                result, used = [str(out)], "score_synth"
        audio = result[0]
        path = audio if isinstance(audio, str) else (audio or {}).get("path") or (audio or {}).get("value")
        if not path:
            raise SystemExit(f"music: Space returned no audio for {item}: {str(result[:12])[:400]}")
        if Path(path).resolve() != out.resolve():
            shutil.copyfile(path, out)
        cache.record(item, key, [out], model=used)
        print(f"  {item}: generated with {used} -> outputs/music/{out.name}")

    chosen = m.get("chosen_seed")
    if chosen is not None:
        src = cache.dir / f"candidate_seed{chosen}.mp3"
        shutil.copyfile(src, cache.dir / "score.mp3")
        print(f"music: score.mp3 = candidate seed {chosen}")
    else:
        print("music: listen to the candidates and set music.chosen_seed in storyboard.json")


if __name__ == "__main__":
    main()
