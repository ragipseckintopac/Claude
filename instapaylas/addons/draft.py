"""Otomatik taslak: yarım kalan gönderinin görsel yolları ve açıklaması (arayüzden bağımsız)."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

from ..storage import data_dir, now_iso, read_json


@dataclass
class Draft:
    paths: list[Path]
    missing: int
    caption: str
    sharing: bool


def _write_durable(path: Path, data) -> None:
    """Atomik ve diske zorlanmış yazma: elektrik kesilse de kayıt ya eski ya yeni haliyle kalır."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(json.dumps(data, ensure_ascii=False, indent=2))
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)
    if hasattr(os, "O_DIRECTORY"):
        try:
            fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        except OSError:
            pass


class DraftStore:
    def __init__(self, path: Path | None = None) -> None:
        self.path = Path(path) if path else data_dir() / "draft.json"
        self.warning: str | None = None

    def save(self, paths, caption: str, sharing: bool = False) -> None:
        paths = [str(p) for p in paths]
        if not paths and not caption.strip():
            self.clear()
            return
        _write_durable(self.path, {
            "paths": paths,
            "caption": caption,
            "sharing": bool(sharing),
            "saved_at": now_iso(),
        })

    def load(self) -> Draft | None:
        raw, warning = read_json(self.path, {})
        if warning:
            self.warning = warning
        if not raw:
            return None
        items = raw.get("paths")
        caption = raw.get("caption")
        if not isinstance(items, list) or not isinstance(caption, str):
            return None
        found, missing = [], 0
        for item in items:
            p = Path(str(item))
            if p.is_file():
                found.append(p)
            else:
                missing += 1
        if not found and not caption.strip():
            return None
        return Draft(found, missing, caption, bool(raw.get("sharing", False)))

    def clear(self) -> None:
        try:
            self.path.unlink()
        except FileNotFoundError:
            pass
