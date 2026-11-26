"""Append-only log of every model call -> runs.jsonl (one JSON object per line).

Only real, measured values are written here. Nothing is estimated after the fact.
"""
from __future__ import annotations

import json
import os
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
RUNS_FILE = ROOT / "runs.jsonl"
_LOCK = threading.Lock()

# One id per pipeline invocation, so a single `make film` run can be filtered out of the log.
# pipeline/run.py exports it so every stage subprocess shares the same id.
RUN_ID = os.environ.get("PIPELINE_RUN_ID") or (
    datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:6])
os.environ["PIPELINE_RUN_ID"] = RUN_ID


def log_call(
    *,
    stage: str,
    provider: str,
    model: str,
    status: str,
    latency_s: float | None,
    item_id: str | None = None,
    params: dict[str, Any] | None = None,
    seed: int | None = None,
    attempt: int = 1,
    cache: str = "miss",
    gpu_minutes: float | None = None,
    cost_usd_list_equiv: float | None = None,
    output: str | None = None,
    error: str | None = None,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Write one record. `status` is one of: ok, error, retry, cache_hit, fallback."""
    record = {
        "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "run_id": RUN_ID,
        "stage": stage,
        "item_id": item_id,
        "provider": provider,
        "model": model,
        "params": params or {},
        "seed": seed,
        "attempt": attempt,
        "status": status,
        "cache": cache,
        "latency_s": None if latency_s is None else round(latency_s, 3),
        "gpu_minutes": gpu_minutes,
        "cost_usd_list_equiv": cost_usd_list_equiv,
        "output": output,
        "error": (error[:500] if error else None),
    }
    if extra:
        record["extra"] = extra
    line = json.dumps(record, ensure_ascii=False)
    with _LOCK, RUNS_FILE.open("a", encoding="utf-8") as f:
        f.write(line + "\n")
    return record


class Timer:
    """`with Timer() as t: ...` then read `t.elapsed` (seconds, wall clock)."""

    def __enter__(self) -> "Timer":
        self._start = time.perf_counter()
        self.elapsed = 0.0
        return self

    def __exit__(self, *exc: object) -> None:
        self.elapsed = time.perf_counter() - self._start
