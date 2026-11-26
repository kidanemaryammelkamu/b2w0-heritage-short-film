# Experiments

Format: **hypothesis → change → measured result → decision.** All numbers come from `runs.jsonl`, `outputs/*/manifest.json`, `outputs/radio_cut/timing_report.json`, or FFmpeg measurements; nothing is estimated.

---

## E-01: Which free Gemini text model is usable today?
- **Hypothesis:** the brief recommends Gemini 3.8 Flash for script and translation; it should be the best choice.
- **Change:** one identical Amharic translation prompt sent to 7 models (`probe` stage in `runs.jsonl`, 2026-11-26 ~10:27–10:29Z).
- **Result:** `gemini-3.8-flash`, `3.7-flash`, `3.5-flash`: **503 overloaded** on every attempt. `2.5-flash`: 404 retired. `gemini-3.5-flash-lite`: OK in **1.7 s**. `gemini-3.1-flash-lite`: OK in 2.9 s. `gemma-4-31b-it`: OK in 33.6 s.
- **Decision:** default to `gemini-3.5-flash-lite`, with a fallback chain (`3.5-flash-lite → 3.1-flash-lite → gemma-4-31b-it`). The "best" model is worthless if it doesn't answer on the day.

## E-02: Batched vs per-line translation
- **Hypothesis:** translating all 9 lines in **one** call (with a glossary of names and the director's hand-written line as a tone sample) gives more consistent vocabulary than 9 separate calls, and uses 1/9 of the quota.
- **Change:** `pipeline/script.py` sends one JSON-mode request.
- **Result:** 1 call, ~1 s. Names were consistent (ያሬድ, አባ ጌዴዎን, ዜማ, ግዕዝ, ዕዝል, አራራይ). But quality was not enough on its own: **5 of 9 lines** were edited by the native speaker, one contained an invisible Kannada letter (F-006), and one used "pest (worm)" with brackets.
- **Decision:** keep batching (cheap and consistent), but treat machine Amharic as a **draft**. A native-speaker pass is a required stage, and provenance is recorded per line (`narration.source`). The validator now blocks foreign scripts.

## E-03: Does rewriting for the ear shorten the film more than speeding up the voice?
- **Hypothesis:** the first cut ran 99.9 s because the lines were translated, not written for speaking. Rewriting is worth more than any tempo change.
- **Change:** the director rewrote 7 lines in shorter, natural spoken Amharic (storyboard v3 → v4). Same voice, same style instruction.
- **Result:** total speech **82.2 s → 62.4 s (−24%)**; radio cut **99.9 s → 78.3 s**. Testers then said the pace was good.
- **Decision:** write for the ear first; only then tune speed.

## E-04: Speed up narration in post (atempo 1.08) instead of re-voicing
- **Hypothesis:** User Test #1 asked for "slightly faster". A uniform 8% `atempo` (pitch preserved) gives that without regenerating 10 lines on an unreliable TTS service, and saves time for the new lines testers asked for.
- **Change:** `narration_voice.tempo: 1.08` in `storyboard.json`, applied in `radio_cut.py` (and later `assemble.py`).
- **Result:** with the v5 script (11 shots, 64.4 s of raw speech), the fitted cut is **80.2 s at tempo 1.08 vs 84.8 s at tempo 1.0** (same durations rule, computed from the same WAVs), so −4.6 s and **0 extra model calls**. Loudness −15.8 LUFS (single pass).
- **Decision:** keep 1.08. To check in User Test #2: does anyone notice an artificial speed-up? If so, try 1.04.

## E-05: Gemini 3.8 Flash TTS vs Flash-Lite TTS reliability
- **Hypothesis:** Flash TTS is the better voice, so prefer it and fall back to Flash-Lite only on failure.
- **Change:** fallback chain in `pipeline/narration.py`; every attempt logged.
- **Result (all narration calls in `runs.jsonl` so far):**

  | Model | Successful calls | Failed attempts | Median latency of successes |
  |---|---|---|---|
  | `gemini-3.8-flash-tts` | 13 | **32** (timeouts) | 5.4 s |
  | `gemini-3.8-flash-lite-tts` | 8 | **0** | 5.3 s |

  The director listened across the switch points (s04→s05, s07→s08, s09→s10) and judged the voice **consistent**. Testers did not mention a voice change.
- **Decision:** under today's load, Flash-Lite TTS is the more reliable choice with no audible quality loss in Amharic for this voice. Keep the chain, but if the service stays this slow, swap the order.

---

## Planned (not yet run)
- **E-06:** reference sheet → keyframes: does conditioning on a fixed style block + caterpillar description keep it recognisably the same across s04–s08 and s11?
- **E-07:** fixed seed, prompt change only (one variable at a time) on one keyframe.
- **E-08:** three ACE-Step score candidates (seeds 11, 22, 33), chosen by listening under the narration.
- **E-09:** Ken Burns parameters (zoom strength) vs perceived motion.
- **E-10:** wordless chant-like outro on vs off (User Test #2).
