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

## E-06: Is a fixed seed enough for reproducible keyframes on Cloudflare?
- **Hypothesis:** same prompt + seed + size → identical image, so the seed in `storyboard.json` makes keyframes reproducible.
- **Change:** FLUX.2 klein-4b, identical request twice (`probe` items `klein_seed42_a/b`).
- **Result:** **different images** (same layout; different background, border and bark). FLUX.1 schnell refuses `seed` outright (F-010).
- **Decision:** the seed is still logged and stored, but reproducibility comes from the **cache**: committed images + `manifest.json` keyed on all inputs, including reference-image bytes. A clean clone reuses them and regenerates nothing unless an input changes.

## E-07: Does conditioning on a golden reference keep the caterpillar and the tree consistent?
- **Hypothesis:** the brief's practice (a reference sheet first, then every shot conditioned on it) beats prompt-only consistency.
- **Change:** `keyframe.refs` in the contract. s04–s07 conditioned on `reference`; s08 and s11 on `s03` (the tree) + `reference`. Same style block appended to every prompt.
- **Result:** probe C (reference + a prompt *without* the style block) kept the caterpillar's identity exactly but drifted to photo-realism, so **both** the reference and the style block are needed. In the real run, s04–s07 show the same caterpillar, and **the tree in s03, s08 and s11 is recognisably the same tree** (contact sheet review). One drift (s04 frog-like head, F-013) was fixed with one re-generation.
- **Decision:** practice confirmed. This is the suggested practice that beat my instinct (I would have relied on a long, repeated character description).

## E-08: Naming culture-specific objects vs describing them
- **Hypothesis:** naming "Aksum stelae", "church" and "tsenatsil" is enough for the image model.
- **Change:** replaced names with physical descriptions (carved false doors and windows, no inscriptions; round thatched highland church; U-shaped brass frame with metal discs), and "seen from behind" for every person.
- **Result:** stelae, church and the no-faces rule were fixed in **1 retry each** (s01, s02, s09). The tsenatsil was still wrong after **3 attempts** (F-012). The model seems not to know the instrument.
- **Decision:** describe, don't name. For rare objects, accept and frame around them within a 3-attempt budget.

## E-09: Three score candidates, chosen by ear
- **Hypothesis:** of three candidates (seeds 11, 22, 33), one will support the narration better than the placeholder drone.
- **Change:** ACE-Step was unreachable (F-015, F-016), so the candidates came from the code composer `score_synth.py` (drone + washint-like tizita line + kebero-like pulse + bowed tone, shaped by `music.cues`). Each candidate is 82.3 s at about −18.6 LUFS.
- **Result:** the director listened to all three and **rejected all of them**: the synthesised melodic instruments sounded artificial and distracting under a reverent narration. The **minimal D/A drone** used in the radio cut, which User Test #1 testers had praised along with the ducking, was preferred.
- **Decision:** `music.use: "drone"` (an explicit contract field, so the log records a decision, not a fallback). *Lesson: generating candidates is only useful if "none of these" is an allowed answer; the evidence from User Test #1 decided it.*

## E-10: Ken Burns (CPU, local) vs Wan 2.2 (GPU, Kaggle) for moving shots
- **Hypothesis:** with one day and a free T4 quota, a deterministic pan/zoom gives a finished film sooner than image-to-video, at acceptable quality for a painted style.
- **Change:** `shots.py` renders every shot as Ken Burns in both aspect ratios (2× upscale before `zoompan` to avoid jitter); `motion.mode: "wan"` is supported in the contract and falls back if no Wan clip exists.
- **Result:** **22 clips in 133.6 s of local CPU time** (mean 5.6 s per clip, `runs.jsonl` stage `shots`), $0, 0 GPU minutes. The brief puts a 5 s 720p Wan clip at several minutes on a strong GPU and longer on a T4, so 11 shots would take well over an hour of quota plus setup.
- **Decision:** Ken Burns for the whole film; Wan remains a documented upgrade path per shot.

## Not run (and why)
- **Wordless chant-like outro (`music.outro`):** depended on ACE-Step, which was unavailable. Kept disabled in the contract.
