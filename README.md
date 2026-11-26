# The Seventh Climb: an AI heritage short, made by a pipeline

An 80-second film, narrated in **Amharic** with English subtitles, telling the traditional story of **Saint Yared** (ቅዱስ ያሬድ): a discouraged boy in ancient Aksum runs from his lessons, watches a caterpillar fall six times and reach the top on the seventh, returns to his teacher Abba Gedeon, and becomes the father of Ethiopia's sacred chant, Zema. *When you fall, remember the seventh try.*

The film is generated end to end from one file, [`storyboard.json`](storyboard.json), by a small multi-model pipeline. Change a line or a prompt there, rerun one command, and only what changed is regenerated.

Built for the 10 Academy B2W0 challenge "AI-Content Generation: The Heritage Short".

**Watch:** [YouTube Short (9:16)](https://youtube.com/shorts/euvqHUZL2rc) · [YouTube (16:9)](https://youtu.be/bvdS0DWTi7w) · MP4s: [9:16](https://github.com/kidanemaryammelkamu/b2w0-heritage-short-film/raw/main/outputs/final/the_seventh_climb_9x16.mp4), [16:9](https://github.com/kidanemaryammelkamu/b2w0-heritage-short-film/raw/main/outputs/final/the_seventh_climb_16x9.mp4)

| | |
|---|---|
| Length | 80.2 s, exported 9:16 (1080×1920) and 16:9 (1920×1080) |
| Narration | Gemini 3.8 Flash TTS / Flash-Lite TTS, stock voice "Kore", Amharic, sped up 8% in post |
| Pictures | FLUX.2 klein 4B on Cloudflare Workers AI, conditioned on a golden reference; FFmpeg Ken Burns motion |
| Sound | Minimal D/A drone ducked under the voice; two-pass loudness to −14 LUFS |
| Cost | **$0 spent**; ≈ $0.07 list-price equivalent ([COSTS.md](COSTS.md)) |

## Run it

Requirements: Python 3.12, FFmpeg on your PATH, git.

```bash
git clone https://github.com/kidanemaryammelkamu/b2w0-heritage-short-film.git
cd b2w0-heritage-short-film
python -m venv .venv
.venv\Scripts\activate            # Windows   (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
cp .env.example .env              # then fill in your own keys (see below)

python -m pipeline.run            # the whole film  (or: make film)
```

Output: `outputs/final/the_seventh_climb_9x16.mp4`, `outputs/final/the_seventh_climb_16x9.mp4`, `outputs/final/the_seventh_climb.en.srt`.

Because generated outputs and their cache manifests are committed, **a fresh clone rebuilds the film without calling any model** (about 2.5–4 minutes of FFmpeg). *Verified on 26 Nov 2026: a fresh git clone with no .env ran python -m pipeline.run to both final MP4s in 230 s with zero model calls.* Keys are only needed when you change something that requires a new generation.

### Keys (`.env`, never committed)

| Variable | Where to get it (all free, no card) | Used by |
|---|---|---|
| `GEMINI_API_KEY` | aistudio.google.com → Get API key | script, narration |
| `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN` | dash.cloudflare.com → AI → Workers AI; My Profile → API Tokens → "Workers AI" template | keyframes |
| `HF_TOKEN` (optional) | huggingface.co → Settings → Access Tokens (Read) | music via ACE-Step Space |

Model IDs are in `.env` too, because they change often. `python -m pipeline.smoke_test --list-models` shows what your key can use; `python -m pipeline.smoke_test` calls each provider once.

## Change one shot (and only that shot regenerates)

```bash
# 1. edit storyboard.json, e.g. shots[3].keyframe.prompt  (s04)  or  shots[7].narration.text  (s08)
python -m pipeline.validate        # schema + rules (60–90 s total, Ge'ez-only narration, refs…)
python -m pipeline.run             # every other shot prints "cached"; runs.jsonl gets one new model call
```

Force one item without editing: `python -m pipeline.run --only s04`.

## The stages

| Stage | Command | What it does |
|---|---|---|
| validate | `python -m pipeline.validate` | JSON Schema + semantic checks on the contract |
| script | `python -m pipeline.script` | Translates empty narration lines to Amharic in one Gemini call (human-written lines are never touched) |
| narration | `python -m pipeline.narration` | One TTS file per shot, with model fallback and a hard timeout |
| radio cut | `python -m pipeline.radio_cut [--fit]` | Prototype for user testing; `--fit` sets shot durations from the measured narration |
| keyframes | `python -m pipeline.keyframes` | Golden reference first, then each shot conditioned on its `refs` |
| shots | `python -m pipeline.shots` | Ken Burns clips in both aspect ratios (`motion.mode: "wan"` falls back if no Wan clip exists) |
| music | `python -m pipeline.music` | ACE-Step 1.5 → 1.0 Spaces → code composer; skipped when `music.use` is `"drone"` |
| assemble | `python -m pipeline.assemble` | Mix, duck, cues, two-pass loudness, burned subtitles, end card, both exports |

Every model call, success or failure, is one line in [`runs.jsonl`](runs.jsonl): stage, item, model, params, seed, attempt, status, latency, cost equivalent.

## Documents

| File | What's in it |
|---|---|
| [DESIGN.md](DESIGN.md) | Audience and intent, story options, why each choice, both user tests and what changed |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Stages, the contract, caching, failure handling |
| [EXPERIMENTS.md](EXPERIMENTS.md) | 10 experiments: hypothesis → change → measured result → decision |
| [FAILURES.md](FAILURES.md) | 16 real failures: what broke, what I tried, what fixed it |
| [COSTS.md](COSTS.md) | Measured latency per stage, free-tier limits found, list-price equivalents |
| [ETHICS.md](ETHICS.md) | Consent record, respect for a sacred tradition, licences, AI labelling |

## Honest limitations

- Moving shots are Ken Burns pans/zooms, not generated video (a deliberate time and quota trade-off, EXPERIMENTS.md E-10).
- Both hosted ACE-Step Spaces were broken on the day; the final sound is a minimal drone by the director's choice (E-09, F-016).
- The tsenatsil in s10 is not drawn accurately; the image model doesn't seem to know the instrument (F-012).
- Cloudflare's FLUX.2 klein doesn't reproduce exactly from a seed; reproducibility comes from the committed outputs and cache (E-06).
