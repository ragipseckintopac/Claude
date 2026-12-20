"""Paylaşım geçmişi: başarılı paylaşımlar ve görsellerinin kopyaları."""
from __future__ import annotations

import shutil
import threading
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .captions import tr_fold
from .storage import data_dir, new_id, now_iso, read_json, write_json


@dataclass
class HistoryEntry:
    id: str
    created_at: str
    account_id: str
    caption: str
    images: list[str] = field(default_factory=list)
    post_id: str | None = None


class HistoryStore:
    def __init__(self, root: Path | None = None) -> None:
        self.root = Path(root) if root else data_dir() / "history"
        self.index = self.root / "index.json"
        self._lock = threading.RLock()  # kayıt arka planda yapılır
        raw, self.warning = read_json(self.index, [])
        self._items: list[HistoryEntry] = []
        for item in raw:
            try:
                self._items.append(HistoryEntry(
                    id=str(item["id"]),
                    created_at=str(item["created_at"]),
                    account_id=str(item.get("account_id", "")),
                    caption=str(item.get("caption", "")),
                    images=[str(x) for x in item.get("images", [])],
                    post_id=None if item.get("post_id") is None else str(item["post_id"]),
                ))
            except (KeyError, TypeError, AttributeError):
                continue

    def _save(self) -> None:
        write_json(self.index, [asdict(e) for e in self._items])

    def record(self, paths: list[Path], caption: str, account_id: str,
               post_id: str | None) -> HistoryEntry:
        entry_id = new_id()
        part = self.root / f"{entry_id}.part"
        names = []
        try:
            part.mkdir(parents=True)
            for i, src in enumerate(paths, start=1):
                src = Path(src)
                name = f"{i}{src.suffix.lower()}"
                shutil.copy2(src, part / name)
                names.append(name)
            part.rename(self.root / entry_id)
        except OSError:
            shutil.rmtree(part, ignore_errors=True)
            raise
        entry = HistoryEntry(entry_id, now_iso(), str(account_id), caption, names,
                             None if post_id is None else str(post_id))
        with self._lock:
            self._items.insert(0, entry)
            self._save()
        return entry

    def list(self, query: str = "") -> list[HistoryEntry]:
        q = tr_fold(query.strip())
        with self._lock:
            return [e for e in self._items if q in tr_fold(e.caption)]

    def get(self, id: str) -> HistoryEntry | None:
        with self._lock:
            return next((e for e in self._items if e.id == id), None)

    def delete(self, id: str) -> None:
        with self._lock:
            entry = self.get(id)
            if not entry:
                return
            self._items.remove(entry)
            self._save()
        if entry:
            shutil.rmtree(self.root / id, ignore_errors=True)

    def image_paths(self, entry: HistoryEntry) -> list[Path]:
        return [self.root / entry.id / name for name in entry.images]

    def missing(self, entry: HistoryEntry) -> bool:
        return not entry.images or not all(p.is_file() for p in self.image_paths(entry))

    def disk_usage(self) -> int:
        if not self.root.exists():
            return 0
        return sum(p.stat().st_size for p in self.root.rglob("*") if p.is_file())
