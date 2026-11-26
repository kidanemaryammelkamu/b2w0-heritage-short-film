# Report: The Seventh Climb

**Kidanemaryam Melkamu · 10 Academy B2W0, AI-Content Generation: The Heritage Short · 26 November 2026**

Repository: https://github.com/kidanemaryammelkamu/b2w0-heritage-short-film
Film: [YouTube Short (9:16)](https://youtube.com/shorts/euvqHUZL2rc) · [YouTube (16:9)](https://youtu.be/bvdS0DWTi7w)

## 1. What I set out to make, and for whom

An 80-second film, narrated in Amharic with English subtitles, telling the traditional story of Saint Yared: a discouraged boy runs from his teacher Abba Gedeon, watches a caterpillar fall six times and reach the top on the seventh, returns, and becomes the father of Ethiopia's sacred chant, Zema.

**Audience:** young Ethiopians aged 16–30, at home and in the diaspora, watching on a phone, who know Yared's name but not this story, and who may be struggling with their own studies or work. **Intent:** they should finish feeling that failing many times is part of mastery, not proof of weakness, and remember one line: *when you fall, remember the seventh try.*

I wrote that brief in DESIGN.md before generating anything. Two decisions followed directly from it: **no human faces** (Yared and Abba Gedeon only as distant silhouettes, so a revered saint is never given an invented face and consistency rests on a caterpillar, not a person), and **burned-in subtitles inside the vertical safe area**, because the audience watches in a feed, often muted.

The pipeline is a repository where `storyboard.json` is the only contract: six stages (script, narration, keyframes, shots, music, assembly), each validated against a JSON Schema, cached by a hash of its inputs, and logged call by call to `runs.jsonl`. `python -m pipeline.run` rebuilds both exports; a fresh clone with no API keys did it in 230 s with zero model calls.

## 2. What I learned from my audience

**User Test #1 (radio cut, 3 testers).** Before testing, my own listen showed the cut ran **99.9 s**, 10 s over the limit, because Amharic lines translated from English run longer than planned. I rewrote seven lines for the ear (speech 82.2 s → 62.4 s; EXPERIMENTS E-03). All three testers loved the story and were engaged, and their notes changed the storyboard (DESIGN.md table, v4 → v5):

- *"Strengthen the lesson from the caterpillar"* → a new shot s08: *ያሬድም የሰው ልጅ ደጋግሞ ቢወድቅም መነሳት እንደሚችል ከትል ተማረ።*
- *"Show him returning ready to start over and becoming a strong student"* → s09 and s10 rewritten.
- *"Close with a takeaway"* → the last line now begins *ስለዚህ…* ("So…").
- *"Slightly faster voice"* → `tempo: 1.08` in post (pitch preserved), which cost 0 extra model calls and saved 4.6 s (E-04).

To make room, I cut the "since the sixth century" phrase as a deliberate trade and made s03 a silent breathing shot.

**User Test #2 (near-final, same 3 testers).** All three loved it and were surprised by the quality; no one asked for a change, so nothing changed. I read that as confirmation that the v5 changes worked, not as proof the film can't improve: three friendly testers are a small, warm sample.

**What I learned:** the radio cut was the cheapest and most useful artefact of the whole project. Every story change came from it, before any picture existed.

## 3. The hardest problem and how I solved it

**Unreliable services on the day, and making the pipeline survive them.** Almost every external model failed in a different way (FAILURES.md, 16 entries):

- Every Gemini Flash text model returned **503 overloaded**; 2.5 Flash was retired. → A probe of 7 models showed Flash-Lite answering in about 1–3 s; the script stage now has a fallback chain (E-01).
- Gemini TTS had **moved to a new Interactions API**; the documented request shape was rejected. → I read the current docs, rewrote the call, and confirmed Amharic support (F-003).
- Then TTS **hung for 9+ minutes**, because the new API ignored the SDK timeout. → A provider-independent hard deadline in the retry wrapper, plus a fallback to Flash-Lite TTS. Measured result: Flash TTS **13 successes / 32 failed attempts**, Flash-Lite **8 / 0**, same latency, and the voice was consistent by ear across the switch points (E-05).
- Music: ZeroGPU quota exhausted, then **both official ACE-Step Spaces broken** (model not loaded; repository gone). → A three-step chain ending in a code composer, so the pipeline always produces a score (F-016).

The general solution was architectural: every call goes through one wrapper that applies a deadline, backoff and a permanent-error short-circuit, and **logs every attempt**. Every stage is cached, so a failure mid-run loses nothing and a rerun continues from where it stopped. The log is also how I could later *measure* which model was really better, instead of trusting its name.

## 4. Suggested practices: one that beat my instinct, one that didn't

**Beat my instinct: a golden reference before any keyframe (E-07).** My instinct was to keep the caterpillar consistent by repeating a long description in every prompt. Instead I generated one reference image first and passed it as a conditioning image to every caterpillar shot, and conditioned the tree shots on s03. A probe showed the reference alone kept identity but drifted to photo-realism without the style block, so I needed **both**. In the final keyframes the caterpillar is the same character in s04–s07, and the tree in s03, s08 and s11 is recognisably the same tree. Checking the reference first also caught a two-headed caterpillar (F-011) before it could spread to six shots.

**Did not hold: "a fixed seed makes a shot reproducible" (E-06).** On Cloudflare, FLUX.1 schnell rejects the seed, and FLUX.2 klein accepts it but returned a different image for the same seed and prompt. So I moved reproducibility from the seed to the **cache**: committed images plus a manifest keyed on every input, including the bytes of each reference image. A related surprise: "generate three music candidates and pick one" only works if "none of them" is an allowed answer. I rejected all three and kept the minimal drone my first testers had liked (E-09).

## 5. Beyond the floor

- **A reliability benchmark of two TTS models**, measured from the log rather than assumed (E-05): the "better" model was the worse choice on the day.
- **Cultural knowledge of image models, tested** (E-08, F-012): naming Ethiopian objects failed (inscribed stelae, a European chapel, a chalice instead of a tsenatsil); describing their shape fixed the common ones in one retry, but after 3 attempts the model still could not draw a tsenatsil. Rare cultural objects need a human eye, and maybe a LoRA.
- **A Ge'ez-only validator** for Amharic narration, after a Kannada letter that looked identical to አ slipped into a machine translation (F-006), caught before any TTS quota was spent.
- **Reproducibility proven**, not claimed: a clean clone with no `.env` rebuilt both films with one command.

## 6. What I would build next

1. **Wan 2.2 image-to-video for 3–4 hero shots** (the falls, the seventh climb), comparing quality per GPU minute with Ken Burns.
2. **A real ACE-Step 1.5 run on Kaggle** with a blind preference test against the drone, with at least five listeners.
3. **A small LoRA** for Ethiopian liturgical objects, measuring whether the tsenatsil becomes recognisable.
4. **A web form for relatives**: tell a family story in Amharic and get the storyboard and a radio cut back, since the radio cut proved to be the most valuable step.
