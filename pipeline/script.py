"""Stage 1 - script: translate English narration into natural spoken Amharic.

Reads storyboard.json, translates every shot whose `narration.text` is empty in ONE call
(so vocabulary and tone are consistent across shots), and writes the Amharic back into
storyboard.json with `source: "gemini"`. Lines a human wrote (`source: "human"` or any
non-empty text) are never overwritten. Cached by a hash of the English lines + model + prompt.

Run: python -m pipeline.script
"""
from __future__ import annotations

import json
import os
import sys

from dotenv import load_dotenv

from pipeline.utils import ROOT, StageCache, call_model, input_key, load_storyboard
from pipeline.utils.storyboard import STORYBOARD

sys.stdout.reconfigure(encoding="utf-8")
load_dotenv(ROOT / ".env")

PROMPT_VERSION = 1
GLOSSARY = {"Yared": "ያሬድ", "Abba Gedeon": "አባ ጌዴዎን", "Aksum": "አክሱም", "Zema": "ዜማ",
            "Ge'ez": "ግዕዝ", "Ezel": "ዕዝል", "Araray": "አራራይ"}

PROMPT = """You are translating narration for a short reverent film about Saint Yared (ቅዱስ ያሬድ).
The audience is young Ethiopians; the narrator is a calm, warm storyteller.

Translate each English line into natural, idiomatic SPOKEN Amharic (not a word-for-word
translation, not overly formal). Keep each line about as short as the English so it fits
the shot. Use these exact spellings: {glossary}.
For context, a line already written by a native speaker, match its tone:
{human_lines}

Return ONLY a JSON object mapping each id to its Amharic line.

Lines:
{lines}"""


def model_chain() -> list[str]:
    first = os.getenv("GEMINI_TEXT_MODEL", "gemini-3.5-flash-lite")
    return list(dict.fromkeys([first, "gemini-3.1-flash-lite", "gemma-4-31b-it"]))


def main() -> None:
    sb = load_storyboard()
    todo = {s["id"]: s["narration"]["subtitle_en"] for s in sb["shots"]
            if not s["narration"]["text"].strip() and s["narration"]["subtitle_en"].strip()}  # both empty = silent shot
    human = {s["id"]: s["narration"]["text"] for s in sb["shots"] if s["narration"]["text"].strip()}
    if not todo:
        print("script: every shot already has narration text; nothing to do.")
        return

    cache = StageCache("script")
    key = input_key({"lines": todo, "chain": model_chain(), "prompt_version": PROMPT_VERSION})
    out_path = cache.dir / "translation.json"
    if cache.is_fresh("translation", key):
        translated = json.loads(out_path.read_text(encoding="utf-8"))
        print("script: cache hit, reusing previous translation")
    else:
        from google import genai
        from google.genai import types
        client = genai.Client(api_key=os.environ["GEMINI_API_KEY"],
                              http_options=types.HttpOptions(api_version="v1beta", timeout=90_000))
        prompt = PROMPT.format(glossary=json.dumps(GLOSSARY, ensure_ascii=False),
                               human_lines=json.dumps(human, ensure_ascii=False, indent=1),
                               lines=json.dumps(todo, ensure_ascii=False, indent=1))
        translated, used = None, None
        for model in model_chain():  # fall through on 503 overload (FAILURES.md F-005)
            try:
                resp = call_model(
                    lambda: client.models.generate_content(
                        model=model, contents=prompt,
                        config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.4)),
                    stage="script", provider="gemini", model=model, item_id="translate_am",
                    params={"lines": len(todo), "temperature": 0.4, "prompt_version": PROMPT_VERSION},
                    attempts=2, output="outputs/script/translation.json", cost_usd_list_equiv=0.0)
                translated, used = json.loads(resp.text), model
                break
            except Exception as e:
                print(f"script: {model} failed ({type(e).__name__}); trying next model")
        if translated is None:
            raise SystemExit("script: every model in the chain failed; see runs.jsonl")
        missing = set(todo) - set(translated)
        if missing:
            raise SystemExit(f"script: model omitted lines {sorted(missing)}; rerun")
        out_path.write_text(json.dumps(translated, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        cache.record("translation", key, [out_path], model=used)
        print(f"script: translated {len(todo)} lines with {used}")

    for s in sb["shots"]:
        if s["id"] in todo:
            s["narration"]["text"] = translated[s["id"]].strip()
            s["narration"]["source"] = "gemini"
    STORYBOARD.write_text(json.dumps(sb, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    load_storyboard()  # re-validate what we just wrote
    for s in sb["shots"]:
        print(f"  {s['id']} [{s['narration'].get('source', '?')}] {s['narration']['text']}")


if __name__ == "__main__":
    main()
