"""Shared Gemini client (one instance per process; see FAILURES.md F-001/F-002/F-003)."""
from __future__ import annotations

import os

from dotenv import load_dotenv

from .runlog import ROOT

load_dotenv(ROOT / ".env")
_CLIENT = None


def client():
    global _CLIENT
    if _CLIENT is None:
        from google import genai
        from google.genai import types
        key = os.getenv("GEMINI_API_KEY", "")
        if not key or key.startswith("your-"):
            raise SystemExit("GEMINI_API_KEY missing in .env (copy .env.example to .env).")
        _CLIENT = genai.Client(api_key=key, http_options=types.HttpOptions(api_version="v1beta", timeout=90_000))
    return _CLIENT
