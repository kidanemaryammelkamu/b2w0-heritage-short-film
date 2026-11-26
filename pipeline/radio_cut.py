"""Radio cut (prototype for User Test #1): narration + placeholder drone on a black screen.

Each shot lasts max(storyboard duration, narration + lead-in + tail), so the voice sets
the timing, as professionals cut picture to the voice track. The placeholder music is a
synthesised D-minor drone ducked under the voice with sidechaincompress. English
subtitles are burned in. Output: outputs/radio_cut/radio_cut.mp4 + timing report.

Run: python -m pipeline.radio_cut
"""
from __future__ import annotations

import json
import math
import subprocess
import sys

from pipeline.narration import LEAD_IN_S, TAIL_S, wav_seconds
from pipeline.utils import ROOT, Timer, load_storyboard, log_call
from pipeline.utils.storyboard import STORYBOARD

MIN_SHOT_S = 4.5  # shortest a picture should stay on screen

sys.stdout.reconfigure(encoding="utf-8")
OUT = ROOT / "outputs" / "radio_cut"
NARR = ROOT / "outputs" / "narration"
FINAL_BREATH_S = 2.0  # voice-free time after the last line; music keeps rising through the end card


def srt_time(t: float) -> str:
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def main() -> None:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--fit", action="store_true",
                    help="set every shot to its narration length (min MIN_SHOT_S) and write it back to storyboard.json")
    args = ap.parse_args()

    sb = load_storyboard()
    tempo = sb["narration_voice"].get("tempo", 1.0)
    OUT.mkdir(parents=True, exist_ok=True)
    plan, t = [], 0.0
    for i, shot in enumerate(sb["shots"]):
        wav = NARR / f"{shot['id']}.wav"
        voiced = bool(shot["narration"]["text"].strip()) and wav.exists()
        speech = wav_seconds(wav) / tempo if voiced else 0.0
        need = speech + LEAD_IN_S + TAIL_S + (FINAL_BREATH_S if i == len(sb["shots"]) - 1 else 0)
        if args.fit:
            dur = max(MIN_SHOT_S, math.ceil(need * 10) / 10)
            shot["duration_s"] = dur
        else:
            dur = max(shot["duration_s"], round(need, 1))
        plan.append({"id": shot["id"], "start": round(t, 2), "planned_s": shot["duration_s"], "actual_s": dur,
                     "speech_s": round(speech, 2), "wav": wav if speech else None,
                     "subtitle": shot["narration"]["subtitle_en"]})
        t += dur
    end_card = sb["end_card"]["duration_s"]
    total = round(t + end_card, 2)
    if args.fit:
        sb["meta"]["target_duration_s"] = min(90, max(60, round(total)))
        tmp = STORYBOARD.with_suffix(".tmp.json")
        tmp.write_text(json.dumps(sb, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        try:
            load_storyboard(tmp)  # validate BEFORE replacing the contract
        except Exception:
            tmp.unlink()
            raise
        tmp.replace(STORYBOARD)
        print("storyboard.json: shot durations fitted to narration")

    # Subtitles: one cue per shot, shown while that line is spoken.
    cues = []
    for p in plan:
        if not p["subtitle"].strip():
            continue  # silent shot
        a = p["start"] + LEAD_IN_S
        cues.append(f"{len(cues) + 1}\n{srt_time(a)} --> {srt_time(a + max(p['speech_s'], 1.5))}\n{p['subtitle']}\n")
    cues.append(f"{len(cues) + 1}\n{srt_time(t)} --> {srt_time(total)}\n" + "\n".join(sb["end_card"]["lines"][:2]) + "\n")
    (OUT / "radio_cut.srt").write_text("\n".join(cues), encoding="utf-8")

    # Audio graph: delay each line to its slot, mix, duck the drone under it, normalise.
    voiced = [p for p in plan if p["wav"]]
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
    for p in voiced:
        cmd += ["-i", str(p["wav"])]
    drone = ("aevalsrc='(0.10*sin(2*PI*73.42*t)+0.07*sin(2*PI*110*t)+0.05*sin(2*PI*146.83*t)"
             f"+0.03*sin(2*PI*174.61*t))*(0.8+0.2*sin(2*PI*0.08*t))':s=48000:d={total}")
    cmd += ["-f", "lavfi", "-i", drone, "-f", "lavfi", "-i", f"color=black:s=1280x720:r=24:d={total}"]
    n = len(voiced)
    parts = [f"[{i}]aresample=48000,atempo={tempo},adelay={int((p['start'] + LEAD_IN_S) * 1000)}:all=1[v{i}]"
             for i, p in enumerate(voiced)]
    parts.append("".join(f"[v{i}]" for i in range(n)) + f"amix=inputs={n}:normalize=0:duration=longest,"
                 f"apad=whole_dur={total}[voice]")
    parts.append("[voice]asplit=2[vmix][vsc]")
    parts.append(f"[{n}]afade=t=in:d=2,afade=t=out:st={total - 2}:d=2[mus]")
    parts.append("[mus][vsc]sidechaincompress=threshold=0.02:ratio=6:attack=300:release=1500[duck]")
    parts.append("[vmix][duck]amix=inputs=2:normalize=0,loudnorm=I=-14:TP=-1:LRA=11,"
                 f"atrim=0:{total}[aout]")
    parts.append(f"[{n + 1}]subtitles=radio_cut.srt:force_style='FontName=Arial,FontSize=20,"
                 "Outline=2,MarginV=40'[vout]")
    cmd += ["-filter_complex", ";".join(parts), "-map", "[vout]", "-map", "[aout]",
            "-c:v", "libx264", "-tune", "stillimage", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k",
            "-ac", "2", "-ar", "48000", "-t", str(total), "radio_cut.mp4"]

    with Timer() as timer:
        proc = subprocess.run(cmd, cwd=OUT, capture_output=True, text=True)  # cwd: avoids Windows path escaping in subtitles=
    status = "ok" if proc.returncode == 0 else "error"
    log_call(stage="radio_cut", provider="local", model="ffmpeg", status=status, latency_s=timer.elapsed,
             params={"total_s": total, "tempo": tempo, "duck": "threshold=0.02:ratio=6:attack=300:release=1500", "loudnorm": "-14 LUFS"},
             output="outputs/radio_cut/radio_cut.mp4", error=proc.stderr if status == "error" else None,
             cost_usd_list_equiv=0.0)
    if status == "error":
        raise SystemExit("ffmpeg failed:\n" + proc.stderr[-2000:])

    report = [{k: v for k, v in p.items() if k != "wav"} for p in plan]
    (OUT / "timing_report.json").write_text(json.dumps({"total_s": total, "shots": report}, indent=2) + "\n",
                                            encoding="utf-8")
    print(f"radio cut: outputs/radio_cut/radio_cut.mp4  ({total:.1f}s, built in {timer.elapsed:.1f}s)")
    print(f"{'shot':5} {'planned':>8} {'actual':>7} {'speech':>7}")
    for p in plan:
        flag = "  <- stretched to fit narration" if p["actual_s"] > p["planned_s"] else ""
        print(f"{p['id']:5} {p['planned_s']:>8} {p['actual_s']:>7} {p['speech_s']:>7}{flag}")
    print(f"+ end card {end_card}s  =>  total {total:.1f}s " + ("(OVER 90s)" if total > 90 else "(within 60-90s)"))


if __name__ == "__main__":
    main()
