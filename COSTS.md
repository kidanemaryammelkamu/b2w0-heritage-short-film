# Costs and latency

**Actual cash spent: $0.** Every stage ran on a free tier or on the local machine. Numbers below come from `runs.jsonl` (210 lines as of 19:30 EAT, 26 Nov 2026) unless marked otherwise. List prices were read on 26 Nov 2026 from the official pricing pages (links at the bottom).

## Per stage (measured)

| Stage | Where it runs | Model | Successful calls | Failed attempts / retries | Cache hits | Median latency of a success | Total wall time logged | GPU minutes (ours) |
|---|---|---|---|---|---|---|---|---|
| Script / translation | Gemini API free tier | gemini-3.5-flash-lite | 1 (all 9 lines in one call) | 0 | — | 2.3 s | 2 s | 0 |
| Narration (TTS) | Gemini API free tier | gemini-3.8-flash-tts / -flash-lite-tts | 21 | 9 errors + 23 retries (mostly 75–120 s timeouts) | 21 | 5.3 s | **2,844 s (47 min), almost all waiting on timeouts** | 0 |
| Keyframes | Cloudflare Workers AI | FLUX.2 klein 4B, 1024×1024 | 19 (2 references + 17 shot images incl. regenerations) | 0 | 31 | 8.9 s | 175 s | 0 (hosted) |
| Moving shots | Local CPU | FFmpeg zoompan (Ken Burns) | 24 clips (22 + 2 re-renders), 1080×1920 and 1920×1080 | 0 | — | 5.8 s per clip | 134 s | 0 |
| Music | HF Spaces → local | ACE-Step 1.5 / 1.0 Spaces → `score_synth.py` | 0 usable from ACE-Step; 3 composed in code | 11 errors (quota, model not loaded, repo missing) | — | — | 89 s | ~3 min of Hugging Face ZeroGPU quota consumed by one lost call (F-015) |
| Radio cuts | Local CPU | FFmpeg | 3 | 0 | — | 21 s | 64 s | 0 |
| Final assembly (both aspects) | Local CPU | FFmpeg (two-pass loudnorm) | per export ~90–127 s | 1 out-of-memory (F-014) | — | ~127 s per aspect | 337 s | 0 |
| Smoke tests + probes | various | 14 models tried | 9 | 23 | — | — | 137 s | 0 |

**Where the time went:** waiting on an overloaded TTS service cost more wall time (47 min) than every other stage combined. The fix was the hard deadline plus fallback model (F-007, F-009, E-05), not more retries.

## List-price equivalent (what the same calls would cost on a paid tier)

| Stage | Units actually used | Official list price | Equivalent |
|---|---|---|---|
| Script | 1 call, roughly 1.5k input + 0.6k output tokens (*estimated from prompt length; tokens were not logged*) | gemini-3.5-flash-lite: $0.30 / 1M input, $2.50 / 1M output | **< $0.01** |
| Narration | 21 successful calls; current 10 lines = 64.4 s of audio; all generations ≈ 21 × ~7 s ≈ 150 s (*approximate: overwritten takes were not measured*) | gemini-3.8-flash-tts: $9.00 / 1M audio output tokens; 25 audio tokens per second (*from a summary of a truncated pricing page*) | 150 s × 25 = 3,750 tokens → **≈ $0.03** |
| Keyframes | 19 images at 1024×1024 = 4 output tiles each; ≈ 12 reference inputs at 4 tiles each | klein-4b: $0.000287 per output 512² tile, $0.000059 per input tile; 26.05 / 5.37 neurons per tile | 19 × 4 × 0.000287 + 48 × 0.000059 ≈ **$0.025** (≈ 2,240 neurons, inside the **10,000 neurons/day** free allowance) |
| Moving shots, assembly, drone | local CPU | — | **$0** |
| Music | — (no usable model output) | ACE-Step is open weights (MIT); a hosted GPU minute would be the cost | **$0** |
| **Total** | | | **≈ $0.07** |

**Comparison that matters more than dollars:** the brief estimates several minutes of strong-GPU time per 5 s Wan 2.2 clip at 720p, longer on a T4. Eleven shots would have needed well over an hour of the ~30 h/week Kaggle quota plus setup; Ken Burns took **134 s of CPU** (E-10).

## Free-tier limits as actually found today

- **Gemini API (AI Studio key, Ethiopia):** works with no card. `gemini-3.8/3.7/3.5-flash` returned **503 overloaded** all afternoon; `gemini-2.5-flash` is **retired (404)**; Flash-Lite answered in about 1–3 s. TTS moved to the **Interactions API (v1beta)**. Flash TTS timed out on most calls; Flash-Lite TTS did not fail once.
- **Cloudflare Workers AI:** 10,000 neurons/day free, resets 00:00 UTC. FLUX.1 schnell rejects `seed`; FLUX.2 klein accepts it but does not reproduce exactly.
- **Hugging Face ZeroGPU:** anonymous quota exhausted by one ~180 s reservation; a free token raises it. Both official ACE-Step Spaces were broken on the day (F-016).
- **Kaggle / Colab:** not needed. No GPU notebook was used.

## Sources
- Gemini API pricing: https://ai.google.dev/gemini-api/docs/pricing (redirects to aistudio.google.com/docs/pricing), read 26 Nov 2026
- Cloudflare Workers AI pricing: https://developers.cloudflare.com/workers-ai/platform/pricing/ (page dated 2026-11-18), read 26 Nov 2026
