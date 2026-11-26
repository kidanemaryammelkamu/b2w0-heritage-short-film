# Walkthrough script (≤ 5 min)

**[SHOW]** = what's on screen. Quoted lines = what I say. About 4½ minutes at a relaxed pace.

> ⚠️ Don't run the pipeline before recording. If shot 5 is already regenerated, the live demo won't show anything.
> ⚠️ After recording, don't commit. The demo change gets undone, and its log line is kept as evidence.

---

## 1. Intro (≈ 30 sec)

**[SHOW]** My YouTube Short, playing for 5–10 seconds.

"Hi, I'm Kidanemaryam. This is *The Seventh Climb*, a short film about Saint Yared, narrated in Amharic with English subtitles."

"It's the story of a boy who almost gave up on his studies, until he watched a small caterpillar fall six times and make it on the seventh try."

"I didn't edit this film by hand. A pipeline I built in code makes the whole thing from one file. Let me show you how it works."

---

## 2. The architecture (≈ 1 min 15 sec)

**[SHOW]** `ARCHITECTURE.md` in VS Code, scrolled to the diagram at the top.

"Everything starts from one file: `storyboard.json`."

**[SHOW]** Open `storyboard.json` and scroll slowly through one shot.

"Each shot has a duration, a reason why it exists, an image prompt, a camera move, and the Amharic narration with the English subtitle. Before anything runs, this file is checked against a JSON Schema, so a mistake fails right away instead of halfway through."

**[SHOW]** Back to the diagram in `ARCHITECTURE.md`.

"Then there are six stages. Gemini translates and writes the Amharic. Gemini TTS reads the narration. FLUX makes the images on Cloudflare. FFmpeg adds the slow camera moves, mixes the sound and exports the final video in both vertical and horizontal."

"Two things make it reliable. First, every result is cached by a hash of its inputs, so if I change one shot, only that shot is made again. Second, every model call is logged in `runs.jsonl`, with the model, the settings, the time it took and whether it worked."

---

## 3. One hard decision (≈ 1 min)

**[SHOW]** `EXPERIMENTS.md`, scrolled to **E-05** (the small table).

"The hardest part was that the services kept failing on the day."

"The voice model I wanted, Gemini Flash TTS, failed 32 times, mostly timeouts. One call even hung for nine minutes, because the new API ignored its own timeout setting."

"So I made a decision. I added a hard time limit to every call, and a backup: Gemini Flash-Lite TTS. Looking at the logs, the backup worked 8 times out of 8, at the same speed."

"But a backup is only good if it sounds the same. So I listened carefully at every point where the voice switched models, and I couldn't hear a difference. My testers didn't notice either."

"The lesson for me was to trust the logs, not the model's name."

---

## 4. Live demo: change one shot (≈ 1 min 15 sec)

**[SHOW]** `storyboard.json`. Press `Ctrl+F`, search for `"id": "s05"`, and point at its keyframe `prompt` line.

"Now let me change one shot live. This is shot five, where the caterpillar falls."

**[SHOW]** At the end of the prompt, just before the closing quote, type:

```
, a few dry leaves drifting in the air
```

Then save (`Ctrl+S`).

"I'll add a few dry leaves drifting in the air, and save."

**[SHOW]** The terminal. Type and run:

```powershell
.\.venv\Scripts\python.exe -m pipeline.run
```

"Now I run the whole pipeline with one command."

**[SHOW]** Point at the keyframes output as it scrolls.

"See? Every image says *cached*, except shot five. That's the only one being made again."

*(Pause the recording here while it finishes. It takes about 2–3 minutes.)*

**[SHOW]** After it finishes, run:

```powershell
.\.venv\Scripts\python.exe -m pipeline.log_tail --run
```

"Here's the log for that run. Just one new model call, for shot five. Everything else came from the cache, so no time or quota was wasted."

---

## 5. Close (≈ 20 sec)

**[SHOW]** The GitHub repo page, scrolled to the documents table in the README.

"Everything is in the repo: the experiments, the failures and how I fixed them, the costs, and the ethics notes. The whole film cost zero dollars to make."

"Thanks for watching."

---

## Tips

- Do one practice read **without** running the pipeline.
- If I stumble on a line, pause and say it again. Natural is fine.
- After recording: don't commit; restore the demo change first.
