"""Stage 6 - assembly: shots + narration + score -> final 9:16 and 16:9 MP4s.

Everything is driven by storyboard.json:
  * picture: shot clips in order + end card, 0.5 s fade in / 1 s fade out
  * subtitles: English, burned in (ASS), inside the vertical safe area; end card text rendered in code
  * narration: each line at shot start + LEAD_IN_S, sped up by narration_voice.tempo (pitch preserved)
  * music: score.mp3 (chosen ACE-Step candidate; synthesised drone if none chosen yet),
    volume shaped by music.cues (soften = -6 dB until the next cue), ducked under the voice with
    sidechaincompress (threshold 0.02, ratio 6, attack 300 ms, release 1500 ms)
  * loudness: two-pass loudnorm to -14 LUFS integrated, -1 dBTP
Outputs: outputs/final/the_seventh_climb_9x16.mp4, _16x9.mp4, .srt, mix.wav

Run: python -m pipeline.assemble
"""
from __future__ import annotations

import json
import subprocess
import sys

from pipeline.narration import LEAD_IN_S
from pipeline.radio_cut import srt_time
from pipeline.utils import ROOT, Timer, load_storyboard, log_call

sys.stdout.reconfigure(encoding="utf-8")
OUT = ROOT / "outputs" / "final"
SHOTS = ROOT / "outputs" / "shots"
NARR = ROOT / "outputs" / "narration"
SCORE = ROOT / "outputs" / "music" / "score.mp3"
FORMATS = {  # name: (w, h, subtitle font size, bottom margin px = safe area, card font size)
    "9x16": (1080, 1920, 58, 420, 54),
    "16x9": (1920, 1080, 50, 70, 50),
}
CARD_BG = "0x1e1710"  # dark warm brown, matches the manuscript palette
DUCK = "threshold=0.02:ratio=6:attack=300:release=1500"


def ffmpeg(args: list[str], cwd=None) -> str:
    proc = subprocess.run(["ffmpeg", "-y", "-hide_banner", *args], capture_output=True, text=True, cwd=cwd,
                          encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr[-2500:])
    return proc.stderr


def ass_time(t: float) -> str:
    cs = int(round(t * 100))
    h, cs = divmod(cs, 360000)
    m, cs = divmod(cs, 6000)
    s, cs = divmod(cs, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def timeline(sb):
    tempo = sb["narration_voice"].get("tempo", 1.0)
    t, rows = 0.0, []
    for shot in sb["shots"]:
        wav = NARR / f"{shot['id']}.wav"
        voiced = bool(shot["narration"]["text"].strip()) and wav.exists()
        speech = 0.0
        if voiced:
            import wave
            with wave.open(str(wav), "rb") as w:
                speech = w.getnframes() / w.getframerate() / tempo
        rows.append({"id": shot["id"], "start": t, "dur": shot["duration_s"], "speech": speech,
                     "wav": wav if voiced else None, "sub": shot["narration"]["subtitle_en"]})
        t += shot["duration_s"]
    return rows, t, tempo


def write_subtitles(sb, rows, story_end: float, total: float) -> None:
    srt, n = [], 0
    for r in rows:
        if r["sub"].strip():
            n += 1
            a = r["start"] + LEAD_IN_S
            srt.append(f"{n}\n{srt_time(a)} --> {srt_time(a + max(r['speech'], 1.5))}\n{r['sub']}\n")
    (OUT / "the_seventh_climb.en.srt").write_text("\n".join(srt), encoding="utf-8")

    title, *rest = sb["end_card"]["lines"]
    for name, (w, h, fs, margin_v, card_fs) in FORMATS.items():
        side = 80 if w < h else 160
        lines = [
            "[Script Info]", "ScriptType: v4.00+", f"PlayResX: {w}", f"PlayResY: {h}", "WrapStyle: 0", "",
            "[V4+ Styles]",
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, "
            "Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
            "Alignment, MarginL, MarginR, MarginV, Encoding",
            f"Style: Sub,Arial,{fs},&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,1,0,0,0,100,100,0,0,1,3,1,2,"
            f"{side},{side},{margin_v},1",
            f"Style: Card,Georgia,{card_fs},&H00D8E8F0,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,5,"
            f"{side},{side},0,1",
            "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
        ]
        for r in rows:
            if r["sub"].strip():
                a = r["start"] + LEAD_IN_S
                lines.append(f"Dialogue: 0,{ass_time(a)},{ass_time(a + max(r['speech'], 1.5))},Sub,,0,0,0,,{r['sub']}")
        card = "{\\fs" + str(int(card_fs * 1.6)) + "\\b1}" + title + "{\\r}\\N\\N" + "\\N".join(rest)
        lines.append(f"Dialogue: 0,{ass_time(story_end + 0.2)},{ass_time(total)},Card,,0,0,0,,{{\\fad(400,0)}}{card}")
        (OUT / f"film_{name}.ass").write_text("\n".join(lines) + "\n", encoding="utf-8")


def music_filter(sb, rows, total: float, music_idx: int) -> str:
    starts = {r["id"]: r["start"] for r in rows}
    cues = sorted(sb["music"]["cues"], key=lambda c: starts[c["at_shot"]])
    expr, level = "1", 1.0
    segs = []
    for i, c in enumerate(cues):
        a = starts[c["at_shot"]]
        b = starts[cues[i + 1]["at_shot"]] if i + 1 < len(cues) else total
        level = 0.5 if c["action"] == "soften" else 1.0
        if level != 1.0:
            segs.append(f"between(t,{a:.2f},{b:.2f})*{1 - level}")
    if segs:
        expr = "1-(" + "+".join(segs) + ")"
    return (f"[{music_idx}]aresample=48000,aformat=channel_layouts=stereo,atrim=0:{total},asetpts=N/SR/TB,"
            f"loudnorm=I=-26:TP=-6,volume='{expr}':eval=frame,"
            f"afade=t=in:d=2,afade=t=out:st={total - 3:.2f}:d=3[mus]")


def build_audio(sb, rows, total: float, tempo: float) -> dict:
    voiced = [r for r in rows if r["wav"]]
    inputs = []
    for r in voiced:
        inputs += ["-i", str(r["wav"])]
    use = sb["music"].get("use", "chosen_candidate")
    if use == "drone":  # director's choice after rejecting all score candidates (EXPERIMENTS.md E-08)
        drone = ("aevalsrc='(0.10*sin(2*PI*73.42*t)+0.07*sin(2*PI*110*t)+0.05*sin(2*PI*146.83*t)"
                 f"+0.03*sin(2*PI*174.61*t))*(0.8+0.2*sin(2*PI*0.08*t))':s=48000:d={total}")
        inputs += ["-f", "lavfi", "-i", drone]
        score_src = "minimal D/A drone (music.use = drone)"
    elif SCORE.exists():
        inputs += ["-i", str(SCORE)]
        score_src = "outputs/music/score.mp3"
    else:
        drone = ("aevalsrc='(0.10*sin(2*PI*73.42*t)+0.07*sin(2*PI*110*t)+0.05*sin(2*PI*146.83*t)"
                 f"+0.03*sin(2*PI*174.61*t))*(0.8+0.2*sin(2*PI*0.08*t))':s=48000:d={total}")
        inputs += ["-f", "lavfi", "-i", drone]
        score_src = "placeholder drone (no score chosen yet)"
        log_call(stage="assemble", provider="local", model="ffmpeg", status="fallback", latency_s=0.0,
                 params={"reason": "music.chosen_seed not set; using synthesised drone"})
    n = len(voiced)
    parts = [f"[{i}]aresample=48000,atempo={tempo},adelay={int((r['start'] + LEAD_IN_S) * 1000)}:all=1,"
             f"aformat=channel_layouts=stereo[v{i}]" for i, r in enumerate(voiced)]
    parts.append("".join(f"[v{i}]" for i in range(n)) +
                 f"amix=inputs={n}:normalize=0:duration=longest,apad=whole_dur={total},atrim=0:{total}[voice]")
    parts.append("[voice]asplit=2[vmix][vsc]")
    parts.append(music_filter(sb, rows, total, n))
    parts.append(f"[mus][vsc]sidechaincompress={DUCK}[duck]")
    parts.append("[vmix][duck]amix=inputs=2:normalize=0[mix]")
    premix = OUT / "premix.wav"
    ffmpeg([*inputs, "-filter_complex", ";".join(parts), "-map", "[mix]", "-ar", "48000", "-c:a", "pcm_s16le",
            str(premix)])

    # Two-pass loudness normalisation: measure, then apply with the measured values.
    log = ffmpeg(["-i", str(premix), "-af", "loudnorm=I=-14:TP=-1:LRA=11:print_format=json", "-f", "null", "-"])
    m = json.loads(log[log.rindex("{"): log.rindex("}") + 1])
    mix = OUT / "mix.wav"
    ffmpeg(["-i", str(premix), "-af",
            f"loudnorm=I=-14:TP=-1:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
            f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}:"
            "linear=true", "-ar", "48000", "-c:a", "pcm_s16le", str(mix)])
    premix.unlink()
    return {"score": score_src, "first_pass": m}


def build_video(name: str, rows, total: float, story_end: float) -> None:
    """Concat demuxer (one decoder at a time). Opening 12 full-HD inputs at once in a concat
    *filter* ran out of memory on the 16:9 pass (FAILURES.md F-014)."""
    w, h, *_ = FORMATS[name]
    folder = "vertical" if name == "9x16" else "horizontal"
    card = OUT / f"card_{name}.mp4"  # same codec/size/fps as the shots so the demuxer can join them
    ffmpeg(["-f", "lavfi", "-i", f"color=c={CARD_BG}:s={w}x{h}:r=24:d={total - story_end:.3f}",
            "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-r", "24", str(card)])
    lst = OUT / f"concat_{name}.txt"
    lst.write_text("".join(f"file '{(SHOTS / folder / (r['id'] + '.mp4')).as_posix()}'\n" for r in rows)
                   + f"file '{card.as_posix()}'\n", encoding="utf-8")
    vf = f"fade=t=in:d=0.5,fade=t=out:st={total - 1:.2f}:d=1,subtitles=film_{name}.ass,format=yuv420p"
    try:
        ffmpeg(["-f", "concat", "-safe", "0", "-i", lst.name, "-i", "mix.wav", "-vf", vf,
                "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-r", "24",
                "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-t", f"{total:.3f}",
                f"the_seventh_climb_{name}.mp4"], cwd=OUT)  # cwd: avoids Windows path escaping in subtitles=
    finally:
        card.unlink(missing_ok=True)
        lst.unlink(missing_ok=True)


def main() -> None:
    sb = load_storyboard()
    OUT.mkdir(parents=True, exist_ok=True)
    rows, story_end, tempo = timeline(sb)
    total = round(story_end + sb["end_card"]["duration_s"], 3)
    write_subtitles(sb, rows, story_end, total)
    with Timer() as t_audio:
        audio = build_audio(sb, rows, total, tempo)
    print(f"assemble: audio mixed with {audio['score']} ({t_audio.elapsed:.1f}s)")
    for name in FORMATS:
        with Timer() as t:
            build_video(name, rows, total, story_end)
        log_call(stage="assemble", provider="local", model="ffmpeg", item_id=name, status="ok", latency_s=t.elapsed,
                 params={"total_s": total, "tempo": tempo, "duck": DUCK, "loudnorm": "two-pass I=-14 TP=-1",
                         "score": audio["score"], "first_pass_input_i": audio["first_pass"]["input_i"]},
                 output=f"outputs/final/the_seventh_climb_{name}.mp4", cost_usd_list_equiv=0.0)
        print(f"assemble: outputs/final/the_seventh_climb_{name}.mp4 ({total:.1f}s, built in {t.elapsed:.1f}s)")


if __name__ == "__main__":
    main()
