# Design: The Seventh Climb

## Brief (written before any image or music was generated)

| | |
|---|---|
| **Audience** | Young Ethiopians aged 16–30, at home and in the diaspora, who know Saint Yared's name but not this story, and who may be struggling with their own studies or work. |
| **Where they watch** | On a phone, vertical, in a feed (TikTok, YouTube Shorts, Telegram, Instagram). Often with sound low or off, hence burned-in English subtitles. |
| **Intent** | At the end they should feel that failing many times is part of mastery, not proof of weakness, and carry one line with them: *remember the seventh try.* |
| **Define** | How might we help a discouraged young Ethiopian see their own repeated failures as the normal path to mastery, through a story from their own heritage? |
| **Constraints** | 60–90 s; Amharic narration (stock TTS voice, no cloning); no real living person's face or voice; zero-cost models; one day of production. |

## Ideation: options considered

| Option | Why not / why |
|---|---|
| A. The coffee ceremony | Lowest risk (objects only), but no turning point; a mood piece rather than a story. |
| B. Proverb "ድር ቢያብር አንበሳ ያስር" | Clear moral, but a lion and many spiders in a consistent fable style is the hardest consistency problem. |
| C. A grandmother's walk to the market | Emotional, but one human character across ten shots invites identity drift and consent questions. |
| **Chosen: Saint Yared and the caterpillar** | Proposed by me (the director). A real turning point (six falls, one success), a national figure everyone knows by name, and a tiny non-human hero, so consistency rests on a caterpillar and a distant silhouette, not a face. The ending connects directly to a living tradition (Zema). |

## Why the film looks and sounds the way it does

- **No faces.** Yared and Abba Gedeon appear only as distant silhouettes seen from behind. The caterpillar is the visual hero. This avoids identity drift and avoids giving a revered saint an invented face.
- **Manuscript-painting style, described by qualities** (ochre, deep red, indigo, gold, flat layered shapes), not by naming any artist.
- **Music swells only after the last line.** Zema is a living sacred tradition, so the score is *inspired by* it and instrumental; it rises to full level in the ~3 s after the final narration line and through the end card. An AI-sung imitation of liturgical chant was considered and rejected as a default (risk of sounding wrong or disrespectful to exactly this audience); a wordless chant-like outro is kept as a disabled option for an experiment.
- **Every shot has a stated reason** in `storyboard.json` (`shots[].reason`).

## Storyboard changes before user testing

| Version | Change | Why / who |
|---|---|---|
| v1 → v2 | Added Abba Gedeon (s01, s02, s08), the three Zema modes Ge'ez, Ezel and Araray (s09), the prayer staff; lengthened s10 to leave room for the music | Director's review: the traditional telling names his uncle and teacher, and the payoff should name what Yared actually created |
| v2 | s10 Amharic written by hand (by the director, a native speaker): *ከስድስተኛው ክፍለ ዘመን ጀምሮ ዛሬም ሳይሰለች ይዜማል። እናንተም ስትወድቁ፣ ሰባተኛውን ሙከራ አስታውሱ።* | Machine translation of "fifteen centuries later…" was literal; the director preferred anchoring in the 6th century and "without tiring" |
| v3 | Native-speaker corrections to the Gemini translation of s01, s04, s06, s07, s09 (provenance recorded as `gemini+human_edit`) | s01 contained an invisible Kannada letter, s04 said "pest (worm)" with brackets, s09 said "three ways" instead of "three modes" (FAILURES.md F-006) |

| v4 | Director listened to the first radio cut (99.9 s, over the limit) and rewrote s01, s02, s04–s07 and s09 in shorter, more natural Amharic. The caterpillar sequence became one flowing paragraph split across four shots; s09 dropped the list of the three modes for "ዘመን ተሻጋሪ ዜማ" (a Zema that crosses the ages). Shot durations are now fitted to the measured narration (`radio_cut.py --fit`). | Speech fell from 82.2 s to 62.4 s; the cut fell from 99.9 s to **78.3 s**. The director judged the voice consistent across the two TTS models (FAILURES.md F-009). |

## User Test #1: the radio cut

**Prototype:** `outputs/radio_cut/radio_cut.mp4`: Amharic narration over a placeholder drone on a black screen, with English subtitles. Built by `python -m pipeline.radio_cut`.

**Measured before testing:** the first internal cut (v3) was 99.9 s, over the limit, so the director tightened the Amharic first (v4, above). The version sent to testers is **78.3 s**, -15.4 LUFS.

**Questions asked (same for every tester):**
1. In one sentence, what is this story about?
2. Where (if anywhere) did your attention drift, or did it feel slow?
3. Was any Amharic word unclear, mispronounced, or unnatural?
4. How did the ending make you feel? Which line, if any, will you remember?
5. Does the voice feel right for this story?

**Results (3 testers, all replied on 26 Nov).** The director relayed the feedback as a combined summary. Per-tester rows are to be completed from the original messages.

| Tester (first name / relation, age range) | Their words |
|---|---|
| Tester 1: TODO (from original message) | |
| Tester 2: TODO (from original message) | |
| Tester 3: TODO (from original message) | |

**What all three said (summary as relayed):**
- All three **loved the story** and were **surprised and engaged** by it. Nobody reported losing the thread.
- **Voice:** the speed is good, but *a slight speed increase would make it even better*.
- **Script flow and message:** **strengthen the lesson from the caterpillar**; show **Yared returning to Abba Gedeon ready to start over and becoming a strong student**; **close with a takeaway for the audience**.

**What changed because of it (storyboard v4 → v5):**

| Feedback | Change | Where |
|---|---|---|
| "Strengthen the lesson from the caterpillar" | New shot **s08**: *ያሬድም የሰው ልጅ ደጋግሞ ቢወድቅም መነሳት እንደሚችል ከትል ተማረ።* ("From the caterpillar, Yared learned that even if we fall again and again, we can rise.") over the boy looking up at the caterpillar on the top branch | `shots[7]` |
| "Show him returning ready to start over" | s09 now begins *በመቀጠልም ያሬድ ተነሥቶ…* (he rose, and returned to Abba Gedeon) | `shots[8]` |
| "Show him becoming a strong student" | s10 begins *ጎበዝ ተማሪ ሆነ፤* (he became a fine student), and the keyframe now shows a distant figure studying among the instruments | `shots[9]` |
| "Close with a takeaway" | s11 starts with *ስለዚህ* ("So…"), turning the ending into a direct takeaway: *ስለዚህ እናንተም ስትወድቁ ሰባተኛውን ሙከራ አስታውሱ።* | `shots[10]` |
| "Slightly faster voice" | `narration_voice.tempo: 1.08` (FFmpeg `atempo`, pitch preserved) instead of regenerating every line, so it is free, uniform, and reversible. See EXPERIMENTS.md. | `narration_voice` |
| Room for new lines inside 90 s | The director cut *ከስድስተኛው ክፍለ ዘመን ጀምሮ…ይዜማል* from the ending as a deliberate trade, so the takeaway carries the close instead of a date. s03 became a **silent** shot (music only), which also gives a breath after Yared runs away. | `shots[2]`, `shots[10]` |

## Between the tests: changes made by the director's own review

| Change | Why |
|---|---|
| Keyframes for s01, s02, s09, s10 regenerated | Cultural accuracy: inscribed stelae, a visible face on Abba Gedeon, a European chapel, a chalice instead of a tsenatsil (FAILURES.md F-012, EXPERIMENTS.md E-08) |
| s04 regenerated | Caterpillar drifted from the golden reference when seen at full size (F-013) |
| Score: all three candidates rejected; minimal drone kept | The director judged the synthesised melodies artificial and distracting under a reverent narration; the drone had already worked in User Test #1 (E-09) |
| End card wording corrected | After the music stopped being AI-generated, the disclosure "images, music and Amharic narration" became inaccurate; "music" was removed |

## User Test #2: the near-final cut

**Prototype:** `outputs/final/the_seventh_climb_9x16.mp4` (80.2 s, vertical, burned-in English subtitles, drone ducked under the narration, AI end card), sent individually to the same 3 testers on 26 Nov, ~19:30 EAT.

**Questions asked:** (1) Did the pictures match the story; anything wrong or out of place? (2) Were the subtitles easy to read? (3) Is the voice speed right now? (4) Did the ending land; what will you remember? (5) One thing you would change?

**Results (as relayed by the director):** all three testers **loved it** and were **genuinely surprised by how good it turned out**. The director watched it too and was happy with it. No tester asked for a change to the story, pictures, pacing or voice.

| Tester | Their answers to Q1–Q5 |
|---|---|
| Tester 1: TODO (from original message) | |
| Tester 2: TODO (from original message) | |
| Tester 3: TODO (from original message) | |

**What changed because of it:** nothing in the film. The changes testers asked for in User Test #1 (stronger caterpillar lesson, the return to Abba Gedeon, becoming a strong student, a closing takeaway, a slightly faster voice) were all in this cut, and nobody raised a new problem. This is read as confirmation that the v5 changes worked, not as proof the film can't improve: three friendly testers are a small, warm sample.
