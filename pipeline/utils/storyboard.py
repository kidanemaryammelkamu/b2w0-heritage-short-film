"""Load storyboard.json and validate it: JSON Schema first, then rules a schema can't express."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from .runlog import ROOT

STORYBOARD = ROOT / "storyboard.json"
SCHEMA = ROOT / "schema" / "storyboard.schema.json"


class StoryboardError(ValueError):
    pass


def load_storyboard(path: Path = STORYBOARD) -> dict[str, Any]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    errors = sorted(Draft202012Validator(schema).iter_errors(data), key=lambda e: list(e.path))
    problems = [f"{'/'.join(map(str, e.path)) or '<root>'}: {e.message}" for e in errors]

    if not problems:  # semantic checks only make sense on a structurally valid file
        ids = [s["id"] for s in data["shots"]]
        if len(ids) != len(set(ids)):
            problems.append("shots: shot ids must be unique")
        total = sum(s["duration_s"] for s in data["shots"])
        if not 60 <= total <= 90:
            problems.append(f"shots: total duration {total:.1f}s must be 60-90s")
        for cue in data["music"]["cues"]:
            if cue["at_shot"] not in ids:
                problems.append(f"music/cues: unknown shot '{cue['at_shot']}'")
        for i, s in enumerate(data["shots"]):
            for ref in s["keyframe"].get("refs", []):
                if ref != "reference" and ref not in ids[:i]:
                    problems.append(f"shots/{s['id']}: keyframe ref '{ref}' must be an earlier shot")
            if s["motion"]["mode"] == "kenburns" and "kenburns" not in s["motion"]:
                problems.append(f"shots/{s['id']}: kenburns mode needs a 'kenburns' block")
            if data["meta"]["language"].startswith("am"):
                bad = foreign_letters(s["narration"]["text"])
                if bad:
                    problems.append(f"shots/{s['id']}: narration contains non-Ge'ez characters or brackets "
                                    f"{bad} (TTS would mispronounce or read them aloud)")

    if problems:
        raise StoryboardError("storyboard.json is invalid:\n  - " + "\n  - ".join(problems))
    return data


def foreign_letters(text: str) -> list[str]:
    """Letters outside the Ethiopic blocks, plus brackets. Caught a Kannada 'ಅ' inside an Amharic word (F-006)."""
    def ok(ch: str) -> bool:
        cp = ord(ch)
        return (0x1200 <= cp <= 0x139F or 0x2D80 <= cp <= 0x2DDF or 0xAB00 <= cp <= 0xAB2F
                or ch.isspace() or ch.isdigit() or ch in "።፣፤፥፦፧፨.,!?'-–—\"«»“”")
    return sorted({f"{ch} (U+{ord(ch):04X})" for ch in text if not ok(ch)})


def full_keyframe_prompt(sb: dict[str, Any], shot: dict[str, Any]) -> str:
    """The style block is appended to every prompt so the look never drifts."""
    return f"{shot['keyframe']['prompt']}. {sb['style']['style_block']}"
