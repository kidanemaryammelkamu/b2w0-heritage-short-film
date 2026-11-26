"""Retry wrapper that times and logs every attempt of a model call."""
from __future__ import annotations

import random
import threading
import time
from typing import Any, Callable, TypeVar

from .runlog import Timer, log_call

T = TypeVar("T")


class PermanentError(Exception):
    """Raise inside a call to stop retrying (e.g. bad API key, invalid prompt)."""


class DeadlineExceeded(TimeoutError):
    pass


def _with_deadline(fn: Callable[[], T], timeout_s: float | None) -> T:
    """Hard wall-clock deadline that works for any SDK, even ones that ignore their own
    timeout setting (the Gemini Interactions API hung 9+ min, FAILURES.md F-007).
    The stuck worker thread is abandoned (daemon), and the retry loop moves on."""
    if not timeout_s:
        return fn()
    box: dict[str, Any] = {}

    def run() -> None:
        try:
            box["value"] = fn()
        except BaseException as exc:  # noqa: BLE001 - re-raised in the caller thread
            box["error"] = exc

    worker = threading.Thread(target=run, daemon=True)
    worker.start()
    worker.join(timeout_s)
    if worker.is_alive():
        raise DeadlineExceeded(f"no response after {timeout_s:.0f}s")
    if "error" in box:
        raise box["error"]
    return box["value"]


def call_model(
    fn: Callable[[], T],
    *,
    stage: str,
    provider: str,
    model: str,
    item_id: str | None = None,
    params: dict[str, Any] | None = None,
    seed: int | None = None,
    attempts: int = 3,
    base_delay_s: float = 2.0,
    output: str | None = None,
    cost_usd_list_equiv: float | None = None,
    timeout_s: float | None = 120.0,
) -> T:
    """Run `fn` up to `attempts` times with exponential backoff (2s, 4s, 8s... + jitter).

    Every attempt (success or failure) becomes one line in runs.jsonl.
    Re-raises the last error so the caller can decide on a fallback.
    """
    last_exc: Exception | None = None
    for attempt in range(1, attempts + 1):
        with Timer() as t:
            try:
                result = _with_deadline(fn, timeout_s)
                ok = True
            except PermanentError as exc:
                ok, last_exc = False, exc
            except Exception as exc:  # network, 429 quota, 5xx...
                ok, last_exc = False, exc
        if ok:
            log_call(stage=stage, provider=provider, model=model, item_id=item_id, params=params, seed=seed,
                     attempt=attempt, status="ok", latency_s=t.elapsed, output=output,
                     cost_usd_list_equiv=cost_usd_list_equiv)
            return result
        final = attempt == attempts or isinstance(last_exc, PermanentError)
        log_call(stage=stage, provider=provider, model=model, item_id=item_id, params=params, seed=seed,
                 attempt=attempt, status="error" if final else "retry", latency_s=t.elapsed,
                 error=f"{type(last_exc).__name__}: {last_exc}")
        if final:
            break
        delay = base_delay_s * (2 ** (attempt - 1)) + random.uniform(0, 1)
        print(f"  [{stage}/{item_id}] attempt {attempt} failed ({type(last_exc).__name__}); retrying in {delay:.1f}s")
        time.sleep(delay)
    assert last_exc is not None
    raise last_exc
