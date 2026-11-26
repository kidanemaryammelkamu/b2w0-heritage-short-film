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
