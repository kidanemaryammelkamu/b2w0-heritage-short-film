"""Input-hash caching: a stage item is regenerated only when its inputs change.

Each stage keeps `outputs/<stage>/manifest.json` mapping item_id -> {key, outputs}.
The key is a SHA-256 over the canonical JSON of everything that affects the output
(prompt, style block, seed, model, parameters) plus the bytes of any upstream files
(e.g. the keyframe PNG that a moving shot animates). The manifest lives next to the
outputs (not in a hidden cache) so a fresh clone can reuse committed outputs.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Iterable

from .runlog import ROOT

OUTPUTS = ROOT / "outputs"


def file_digest(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def input_key(inputs: dict[str, Any], upstream_files: Iterable[Path] = ()) -> str:
    """Stable hash of the inputs. Dict key order does not matter."""
    h = hashlib.sha256()
    h.update(json.dumps(inputs, sort_keys=True, ensure_ascii=False).encode("utf-8"))
    for p in upstream_files:
        h.update(b"\x00file:" + file_digest(Path(p)).encode())
    return h.hexdigest()[:16]


class StageCache:
    def __init__(self, stage: str):
        self.stage = stage
        self.dir = OUTPUTS / stage
        self.dir.mkdir(parents=True, exist_ok=True)
        self.manifest_path = self.dir / "manifest.json"
        self._data: dict[str, Any] = (
            json.loads(self.manifest_path.read_text(encoding="utf-8")) if self.manifest_path.exists() else {}
        )

    def is_fresh(self, item_id: str, key: str) -> bool:
        """True if this item was built from exactly these inputs and its outputs still exist."""
        entry = self._data.get(item_id)
        if not entry or entry.get("key") != key:
            return False
        return all((ROOT / p).exists() for p in entry.get("outputs", []))

    def record(self, item_id: str, key: str, outputs: list[Path], **info: Any) -> None:
        rel = [Path(p).resolve().relative_to(ROOT).as_posix() for p in outputs]
        self._data[item_id] = {"key": key, "outputs": rel, **info}
        self.save()

    def get(self, item_id: str) -> dict[str, Any] | None:
        return self._data.get(item_id)

    def save(self) -> None:
        self.manifest_path.write_text(
            json.dumps(self._data, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8"
        )
