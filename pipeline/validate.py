"""Validate storyboard.json against the schema and the semantic rules. Run: python -m pipeline.validate"""
import sys

from pipeline.utils import StoryboardError, load_storyboard

sys.stdout.reconfigure(encoding="utf-8")

try:
    sb = load_storyboard()
except StoryboardError as e:
    print(e)
    sys.exit(1)

total = sum(s["duration_s"] for s in sb["shots"])
modes = {}
for s in sb["shots"]:
    modes[s["motion"]["mode"]] = modes.get(s["motion"]["mode"], 0) + 1
missing = [s["id"] for s in sb["shots"] if not s["narration"]["text"] and s["narration"]["subtitle_en"]]
silent = [s["id"] for s in sb["shots"] if not s["narration"]["text"] and not s["narration"]["subtitle_en"]]
if silent:
    print(f"silent shots (music only): {', '.join(silent)}")
print(f"storyboard.json is valid: {len(sb['shots'])} shots, {total:g}s, motion modes {modes}")
if missing:
    print(f"note: narration text not yet written for {', '.join(missing)} (run the script stage)")
