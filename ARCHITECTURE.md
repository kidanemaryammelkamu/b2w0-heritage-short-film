# Architecture

## One contract, six stages

```
                       schema/storyboard.schema.json
                                   │ validates (jsonschema + semantic checks)
                                   ▼
                            storyboard.json   ◄── the only file a director edits
                                   │
   ┌──────────┬──────────────┬─────┴──────┬─────────────┬──────────────┐
   ▼          ▼              ▼            ▼             ▼              ▼
 script   narration      keyframes      shots         music         assemble
 Gemini   Gemini TTS     FLUX.2 klein   FFmpeg        ACE-Step →    FFmpeg
 Flash-   (Flash →       (Cloudflare)   Ken Burns     code fallback (mix, duck,
 Lite     Flash-Lite)        │          ×2 aspects    or drone      subs, card,
   │          │              │              │             │         loudnorm)
   ▼          ▼              ▼              ▼             ▼             ▼
 outputs/   outputs/       outputs/       outputs/      outputs/      outputs/
 script/    narration/     keyframes/     shots/        music/        final/
            s01.wav…       reference.jpg  vertical/     candidate_…   *_9x16.mp4
                           s01.jpg…       horizontal/                 *_16x9.mp4
                                                                      .en.srt
        every model call ──► runs.jsonl (one JSON line per attempt)
```

`radio_cut.py` is a seventh, prototype-only stage (narration + drone on black) used for User Test #1. Its `--fit` option writes narration-measured shot durations back into the storyboard.

Run everything: `python -m pipeline.run` (or `make film`). Each stage can also run alone: `python -m pipeline.<stage>`.

## The contract: `storyboard.json`

Validated by `pipeline/utils/storyboard.py` before every stage, in two layers:

1. **JSON Schema** (`schema/storyboard.schema.json`, draft 2020-12, `additionalProperties: false` everywhere so typos fail): 8–12 shots, ids `s01`…, `duration_s` 3–14, a required one-sentence `reason` per shot, keyframe prompt and seed, optional `refs`, motion mode (`kenburns` / `wan` / `still`), narration text + English subtitle + provenance, music caption/bpm/key/seeds/cues/`use`, end card lines.
2. **Rules a schema can't express:** unique ids; total 60–90 s; music cues point at real shots; `refs` only point at *earlier* shots (so the keyframe stage can run in order); and, for Amharic, **no letters outside the Ethiopic Unicode blocks and no brackets** in narration (added after a Kannada letter slipped into machine translation, F-006).

Ownership: each stage writes only its own `outputs/<stage>/` folder. Two stages write back into the contract, deliberately and visibly: `script` fills **empty** narration lines (never human-written ones), and `radio_cut --fit` sets durations from measured narration. Both validate **before** replacing the file (a temp file is validated and then atomically swapped in, after a bug in F-009).

## Caching: only what changed regenerates

`pipeline/utils/cache.py`. For every item (a shot, a line, a candidate) the stage computes:

```
key = sha256( canonical JSON of every input that affects the output
              + sha256 of every upstream file it consumes )[:16]
```

| Stage | What goes into the key |
|---|---|
| script | English lines to translate, model chain, prompt version |
| narration | Amharic text, voice, style instruction, TTS model |
| keyframes | full prompt (with style block), seed, size, model, ref names **+ bytes of each reference image** |
| shots | motion mode/direction/strength, duration, size, fps **+ bytes of the keyframe** |
| music | caption, bpm, key, duration, seed, model |

The key and output paths are stored in `outputs/<stage>/manifest.json`, **next to the outputs and committed**, not in a hidden cache. An item is skipped when its key matches *and* its outputs exist. Consequences:
- Change one narration line → one TTS call. Change one keyframe prompt → one image + its two clips. Change the golden reference → exactly the caterpillar shots that use it (s04–s08, s11), not the Aksum or church shots.
- A fresh clone reuses the committed outputs and spends no quota. This matters because Cloudflare's FLUX.2 klein is **not reproducible from the seed** (E-06): the cache, not the seed, is what makes the run reproducible.
- `--only <id>` forces one item.

## Failure handling

`pipeline/utils/retry.py` → `call_model(fn, …)` wraps every model call:

- **Hard wall-clock deadline** per attempt (worker thread + `join(timeout)`), because the Gemini Interactions API ignored the SDK timeout and once hung 9 minutes (F-007).
- **Exponential backoff with jitter** (2 s, 4 s, 8 s… configurable).
- **`PermanentError`** stops retrying immediately when retrying cannot help: 400/401/403 from Cloudflare, ZeroGPU quota exhausted.
- **Every attempt is logged**, success or failure, to `runs.jsonl` with stage, item, provider, model, params, seed, attempt, status (`ok`, `retry`, `error`, `cache_hit`, `fallback`), latency, cost equivalent and error text.

**Fallback chains** (each step logged):

| Stage | Chain |
|---|---|
| script | gemini-3.5-flash-lite → gemini-3.1-flash-lite → gemma-4-31b-it |
| narration | gemini-3.8-flash-tts → gemini-3.8-flash-lite-tts |
| shots | Wan 2.2 clip if present → Ken Burns |
| music | ACE-Step 1.5 Space → ACE-Step 1.0 Space → `score_synth.py` (code) · director can choose `music.use: "drone"` |

## Audio and picture specifics (assemble)

- Narration placed at shot start + 0.4 s, sped up by `narration_voice.tempo` with `atempo` (pitch preserved).
- Music loudness-matched to −26 LUFS before mixing, shaped by `music.cues` (`soften` = −6 dB until the next cue), then **sidechain-ducked** under the voice (`threshold 0.02, ratio 6, attack 300 ms, release 1500 ms`).
- **Two-pass `loudnorm`** to −14 LUFS integrated / −1 dBTP (measure, then apply with measured values, linear mode).
- Subtitles as ASS, burned in; vertical bottom margin 420 px of 1920 to stay above platform buttons. End card text drawn in code, never inside a generated image.
- Clips joined with the **concat demuxer** (one decoder at a time) after the concat filter ran out of memory (F-014).
- H.264 + AAC, 24 fps constant, `+faststart`; 1080×1920 and 1920×1080 from the same square keyframes (subject centred in every prompt).

## Secrets

Keys live only in `.env` (git-ignored); `.env.example` lists what is needed. Nothing secret is written to `runs.jsonl`.
