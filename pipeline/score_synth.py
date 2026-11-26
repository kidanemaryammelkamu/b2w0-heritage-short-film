"""Fallback composer: an original, deterministic score synthesised in code (no AI model).

Used when ACE-Step cannot be reached (FAILURES.md F-016). Follows storyboard.music.cues and
the spotting notes in DESIGN.md:
  * drone on D and A for the whole film
  * a washint-like flute line in D tizita minor pentatonic (D E F A Bb), sparse, seed-controlled
  * near-silence on the falls (the 'soften' cue)
  * a kebero-like drum pulse at music.bpm entering at the 'swell' cue (the seventh climb)
  * a masenqo-like bowed tone from the first 'build' cue, fullest at the second, swelling into the end card
The same seed always gives the same piece, so each seed is one 'candidate'.
Dry mono is synthesised in pure Python, then FFmpeg adds echo/reverb and stereo width.
"""
from __future__ import annotations

import array
import math
import random
import subprocess
import wave
from pathlib import Path

SR = 32000
SCALE = [146.83, 164.81, 174.61, 220.00, 233.08, 293.66, 329.63, 349.23]  # D3..F4 tizita minor (+octave)


def _level_curve(cues, starts, total):
    """Piecewise intensity 0..1 per cue action, linearly smoothed over 2 s."""
    level = {"start": 0.55, "soften": 0.12, "swell": 0.8, "build": 0.9, "end": 0.6}
    pts = sorted((starts[c["at_shot"]], level[c["action"]], c["action"]) for c in cues)
    def at(t):
        cur = pts[0][1]
        for i, (a, lv, _) in enumerate(pts):
            if t >= a:
                prev = pts[i - 1][1] if i else lv
                cur = prev + (lv - prev) * min(1.0, (t - a) / 2.0)
        return cur
    return at, pts


def compose(sb, seed: int, out: Path, total: float) -> None:
    rng = random.Random(seed)
    starts, t = {}, 0.0
    for s in sb["shots"]:
        starts[s["id"]] = t
        t += s["duration_s"]
    curve, pts = _level_curve(sb["music"]["cues"], starts, total)
    drum_from = next((a for a, _, act in pts if act == "swell"), total)
    bow_from = next((a for a, _, act in pts if act == "build"), total)
    beat = 60.0 / sb["music"]["bpm"]
    n = int(total * SR)
    buf = [0.0] * n

    # 1. Drone: D2 + A2 + D3, slightly detuned pairs for warmth.
    for f, amp in ((73.42, 0.16), (110.0, 0.10), (146.83, 0.06)):
        for det in (-0.25, 0.25):
            w = 2 * math.pi * (f + det) / SR
            for i in range(0, n):
                buf[i] += amp * math.sin(w * i)
    # apply intensity curve to the drone (computed per 1/100 s for speed)
    env = [curve(k / 100) for k in range(int(total * 100) + 2)]
    for i in range(n):
        buf[i] *= 0.6 + 0.4 * env[i * 100 // SR]

    # 2. Flute line: seeded random walk on the scale, notes of 2-4 beats with rests.
    note_t, idx = 1.5, rng.randrange(3, 6)
    while note_t < total - 2:
        lv = curve(note_t)
        dur = beat * rng.choice([2, 3, 3, 4])
        if rng.random() < (0.35 if lv > 0.3 else 0.8):  # rest, more often when softened
            note_t += dur
            continue
        idx = max(0, min(len(SCALE) - 1, idx + rng.choice([-2, -1, -1, 1, 1, 2, 0])))
        f = SCALE[idx]
        a0, a1 = int(note_t * SR), min(n, int((note_t + dur) * SR))
        amp = 0.11 * lv
        for i in range(a0, a1):
            x = (i - a0) / SR
            e = min(1.0, x / 0.18) * min(1.0, (a1 - i) / SR / 0.45)
            vib = 1 + 0.006 * math.sin(2 * math.pi * 5.2 * x) * min(1.0, x / 0.6)
            ph = 2 * math.pi * f * vib * x
            buf[i] += amp * e * (math.sin(ph) + 0.25 * math.sin(2 * ph) + 0.04 * (rng.random() - 0.5))
        note_t += dur

    # 3. Kebero-like pulse from the seventh climb: beats 1 and 3 strong, 4 ghost.
    k, bt = 0, drum_from
    while bt < total - 1:
        strength = (0.35 if k % 4 in (0, 2) else 0.12 if k % 4 == 3 else 0.0) * curve(bt)
        if strength:
            a0 = int(bt * SR)
            for i in range(a0, min(n, a0 + int(0.45 * SR))):
                x = (i - a0) / SR
                f = 60 + 55 * math.exp(-x * 18)
                buf[i] += strength * math.exp(-x * 9) * math.sin(2 * math.pi * f * x)
        bt += beat
        k += 1

    # 4. Masenqo-like bowed tone (few harmonics, slow swell) from the lesson onwards.
    for f, amp in ((220.0, 0.05), (146.83, 0.04)):
        a0 = int(bow_from * SR)
        for i in range(a0, n):
            x = (i - a0) / SR
            e = min(1.0, x / 4.0) * curve(i / SR)
            ph = 2 * math.pi * f * (1 + 0.004 * math.sin(2 * math.pi * 4.5 * x)) * x
            buf[i] += amp * e * (math.sin(ph) + 0.5 * math.sin(2 * ph) + 0.25 * math.sin(3 * ph))

    peak = max(abs(v) for v in buf) or 1.0
    pcm = array.array("h", (int(32000 * v / peak * 0.8) for v in buf))
    dry = out.with_suffix(".dry.wav")
    with wave.open(str(dry), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
    af = ("aecho=0.8:0.6:70|140|260:0.35|0.25|0.15,lowpass=f=6000,"
          "pan=stereo|c0=c0|c1=c0,adelay=0|14,aresample=48000")
    proc = subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(dry), "-af", af,
                           "-c:a", "libmp3lame", "-q:a", "2", str(out)], capture_output=True, text=True)
    dry.unlink(missing_ok=True)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr[-1500:])
