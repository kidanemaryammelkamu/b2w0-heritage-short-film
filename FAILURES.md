# Failure journal

Every entry: what broke, the evidence (lines in `runs.jsonl`, UTC timestamps), what I tried, and what fixed it.

---

## F-001 — Gemini client closed before the request was sent
- **Stage:** smoke test (`pipeline/smoke_test.py --list-models`)
- **Symptom:** `RuntimeError: Cannot send a request, as the client has been closed.`
- **Cause:** my code created `genai.Client(...)` as a temporary and called `.models.list()` on it; Python garbage-collected the client (closing its HTTP connection) before the lazy request ran.
- **Fix:** keep one shared client for the whole process (`gemini_client()` caches it). No model call was made, so there is no `runs.jsonl` line.

## F-002 — First text call hung for 3+ minutes with no timeout
- **Stage:** smoke test, `gemini-3.8-flash`
- **Symptom:** the process produced no output and no `runs.jsonl` line for over 180 s; I killed it.
- **Cause:** the SDK client had no request timeout, so a stalled request under server overload waited indefinitely. Nothing was logged because the call never returned — which is itself the lesson: a logger only sees calls that end.
- **Fix:** `HttpOptions(timeout=90_000)` on the client. On the next run the same overload surfaced as a clean, logged `503` (see F-005) and the retry wrapper took over.

## F-003 — Gemini TTS moved to a new API (`speechConfig` rejected)
- **Stage:** narration, every TTS model name
- **Evidence:** `runs.jsonl` 2026-11-26T10:26:59Z–10:27:27Z, 9 attempts, all `400 INVALID_ARGUMENT: Unknown name "speechConfig" at 'generation_config'`. Latency ~0.12 s each (rejected before reaching a model).
- **What I tried:** six model names (`gemini-3.8-flash-tts`, `-preview-tts`, 3.5, 2.5, omni). The identical error for every name told me the *request shape* was wrong, not the model name.
- **Fix:** read the current Gemini speech-generation docs: TTS is now served by the **Interactions API** (`client.interactions.create(... response_format={"type":"audio"}, generation_config={"speech_config":[{"voice": ...}]})`), returns a complete 24 kHz mono WAV, and needs `api_version="v1beta"` (the next attempt failed with `404 ... set the API version to 'v1beta'`, 10:29:34Z–10:29:42Z).
- **Result:** `gemini-3.8-flash-tts` OK at 10:30:01Z, 7.9 s latency for a 4.5 s Amharic line. The docs confirm Amharic is supported. *The challenge brief predicted exactly this: "when a tool has moved, find what replaced it."*

## F-004 — Windows console could not print Amharic
- **Symptom:** `'charmap' codec can't encode characters` after a *successful* call (the log line says `ok`; only my `print` failed).
- **Cause:** the Windows console defaults to cp1252.
- **Fix:** `sys.stdout.reconfigure(encoding="utf-8")` at the top of scripts that print Ge'ez script.

## F-005 — All Gemini Flash text models overloaded (503); 2.5 Flash retired
- **Evidence:** `runs.jsonl` 10:26:40Z–10:29:09Z: `gemini-3.8-flash` 503 four times (first attempt 31.8 s before failing), `gemini-3.7-flash` and `gemini-3.5-flash` 503, `gemini-2.5-flash` `404 no longer available`.
- **What I tried:** a probe across the Lite models and Gemma.
- **Result:** `gemini-3.5-flash-lite` OK (1.7 s, then 1.2 s and 0.97 s), `gemini-3.1-flash-lite` OK (2.9 s), `gemma-4-31b-it` OK but slow (33.6 s).
- **Decision (fallback chain now implemented in `pipeline/script.py`):** text stage defaults to `gemini-3.5-flash-lite` (set in `.env`, so it is swappable without code changes). Translation of a short Amharic line was correct on first try; a 503 on one model now falls through to the next.

## F-006 — Amharic translation contained an invisible foreign letter and read-aloud brackets
- **Stage:** script (`gemini-3.5-flash-lite`, one batched call for s01–s09, see `runs.jsonl` stage `script`)
- **Symptom:** s01 came back as `ከಅባ ጌዴዎን`: the second character is **Kannada `ಅ` (U+0C85)**, visually almost identical to Ge'ez `አ`. s04 contained `ተባይ (ትል)`, whose brackets a TTS model would read aloud, and `ተባይ` means "pest", not caterpillar.
- **Why it matters:** neither problem is visible in a quick read; the Kannada letter would only surface as a mispronounced name in the final audio, after TTS quota was spent.
- **Fix:** added `foreign_letters()` to `pipeline/utils/storyboard.py`. Validation now rejects any narration in an `am` storyboard containing letters outside the Ethiopic Unicode blocks, or brackets. It flagged exactly s01 and s04 on the first run. Wording was then corrected by a native speaker (see DESIGN.md) before any narration was generated.

## F-007 — Gemini Interactions API ignored the client timeout and hung for 9+ minutes
- **Stage:** narration, s10 (`gemini-3.8-flash-tts`)
- **Evidence:** s01–s09 succeeded 11:39–11:41Z (latency 4.6–8.0 s, except s07 at 55.3 s). The s10 request started after 11:41:13Z and had not returned at 11:50:05Z. No log line, because the call never ended.
- **Cause:** the `HttpOptions(timeout=90_000)` that fixed F-002 applies to `generate_content`, but the new `interactions.create` path did not honour it.
- **Fix:** a provider-independent hard deadline in `call_model` (`pipeline/utils/retry.py`, default 120 s). The call runs in a worker thread; if it misses the deadline, a `DeadlineExceeded` is raised, logged, and retried.
- **Result:** rerun at ~11:51Z: s01–s09 were **cache hits** (0 calls), and only s10 was generated (10.9 s of audio). That is also the first real proof that the input-hash cache regenerates only what changed.

## F-008 — Amharic narration is ~25% longer than the plan; radio cut is 99.9 s
- **Measured:** 82.2 s of speech in total (s06 alone is 12.0 s for a planned 8 s shot). Fitting every line to its shot makes the cut 99.9 s, over the 90 s ceiling.
- **Cause:** shot durations were planned from the English text. Amharic lines were longer, and the "calm, unhurried" style instruction slows delivery.
- **Status:** open. Resolution is driven by User Test #1 (which parts drag) plus a tempo/trim experiment. See DESIGN.md and EXPERIMENTS.md.

## F-009 — Gemini TTS timeouts on most calls; fell back to Flash-Lite TTS for 4 lines
- **Stage:** narration after storyboard v4 (7 changed lines)
- **Evidence:** `runs.jsonl` stage `narration`: s04 missed the 120 s deadline 4 times in a row (run aborted), then on the rerun 2 more times before succeeding. s05, s06, s07 and s09 each missed the 75 s deadline twice on `gemini-3.8-flash-tts`.
- **What I tried:** shorter deadline (75 s; good calls take 5–8 s, so waiting longer only wasted time), then a model fallback chain in `pipeline/narration.py`: `gemini-3.8-flash-tts` → `gemini-3.8-flash-lite-tts` (Google lists Amharic for both).
- **Result:** all 10 lines exist. s05, s06, s07, s09 came from Flash-Lite TTS (the model is recorded per line in `outputs/narration/manifest.json`). Risk: the same voice name (`Kore`) on two models may not sound identical, so it needs a listening check (see DESIGN.md). If it is audible, regenerate those 4 lines on Flash TTS later with `--only`, when the service is less loaded.
- **Bug found on the way:** `radio_cut.py --fit` wrote `storyboard.json` *before* validating it, so an invalid duration (14.9 s > 14 s schema max) landed in the contract. Fixed: write to a temp file, validate, then atomically replace.

## F-010 — FLUX.1 schnell on Cloudflare rejects `seed`; FLUX.2 klein accepts it but is not reproducible
- **Evidence:** schnell: `400 AiError: Bad input: Additional or unevaluated properties '/seed' at '/' not allowed`. klein-4b, same prompt + seed 42 + size twice (`runs.jsonl` stage `probe`, items `klein_seed42_a/b`): different images (same layout, different background and border). Both kept in `outputs/probe/`.
- **Consequence:** "fixed seed = same picture" does not hold on this endpoint, so a clean clone cannot bit-reproduce keyframes from the seed alone.
- **Fix:** switched to `@cf/black-forest-labs/flux-2-klein-4b` (the brief's first choice, Apache 2.0, accepts reference images). The **committed images + `outputs/keyframes/manifest.json`** are the source of truth. The cache key covers prompt, seed, size, model and the bytes of every reference image, so a rerun regenerates nothing unless an input really changed.

## F-011 — Golden reference came out with two heads
- **Evidence:** first `reference` generation (kept as `outputs/probe/reference_v1_two_heads.jpg`): one body with two smiling cartoon faces.
- **Fix:** prompt now says "a single … caterpillar with one head … naturalistic proportions", and the negative list gains "two heads, cartoon face". The second generation was clean and became the golden reference, **before** any shot was generated, so no keyframe inherited the defect.

## F-012 — Cultural accuracy gaps in the image model (stelae, church, faces, tsenatsil)
- **Evidence (first keyframe pass, kept in `outputs/probe/keyframes_v1/`):** s01 Aksum stelae covered in hieroglyph-like inscriptions (real ones carry carved false doors and windows); s02 Abba Gedeon's face clearly shown (breaks our no-faces rule); s09 a European stone chapel; s10 the tsenatsil drawn as a **chalice**.
- **What I tried:** described the real objects instead of naming them (false doors, round thatched highland church, U-shaped brass frame with discs), and "seen from behind" for people. s01, s02 and s09 were fixed in one retry. s10 took 3 attempts: attempt 2 still showed a face in profile; attempt 3 put the objects in the foreground and the figure tiny and far away.
- **Unresolved:** after 3 attempts the tsenatsil is still not a correct sistrum (it looks like a brass ladle with discs). The model appears not to know the instrument. Accepted under the 3-attempts-per-shot rule. The Ken Burns move frames the drum and manuscript. *Lesson: naming culture-specific objects fails; describing their shape works for common ones, not rare ones.*
