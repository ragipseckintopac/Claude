"""Kayıtlı açıklamalar listesi (arayüzden bağımsız)."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path

from .storage import data_dir, new_id, now_iso, read_json, write_json


def normalize(text: str) -> str:
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    return "\n".join(line.rstrip() for line in lines).strip()


def tr_fold(text: str) -> str:
    return text.replace("İ", "i").replace("I", "ı").lower()


@dataclass
class Caption:
    id: str
    text: str
    created_at: str
    last_used_at: str


class CaptionStore:
    """Liste en son kullanılan en başta olacak şekilde saklanır."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = Path(path) if path else data_dir() / "captions.json"
        raw, self.warning = read_json(self.path, [])
        self._items: list[Caption] = []
        for item in raw:
            try:
                self._items.append(Caption(**{k: str(item[k]) for k in Caption.__dataclass_fields__}))
            except (KeyError, TypeError):
                continue

    def _save(self) -> None:
        write_json(self.path, [asdict(c) for c in self._items])

    def _find(self, id: str) -> Caption | None:
        return next((c for c in self._items if c.id == id), None)

    def _to_front(self, cap: Caption) -> None:
        self._items.remove(cap)
        self._items.insert(0, cap)

    def list(self, query: str = "") -> list[Caption]:
        q = tr_fold(query.strip())
        return [c for c in self._items if q in tr_fold(c.text)]

    def add(self, text: str) -> Caption | None:
        text = normalize(text)
        if not text:
            return None
        existing = next((c for c in self._items if c.text == text), None)
        if existing:
            self.touch(existing.id)
            return existing
        now = now_iso()
        cap = Caption(new_id(), text, now, now)
        self._items.insert(0, cap)
        self._save()
        return cap

    def update(self, id: str, text: str) -> None:
        text = normalize(text)
        if not text:
            raise ValueError("Açıklama boş olamaz.")
        if any(c.text == text and c.id != id for c in self._items):
            raise ValueError("Bu açıklama listede zaten var.")
        cap = self._find(id)
        if cap:
            cap.text = text
            self._save()

    def delete(self, id: str) -> None:
        cap = self._find(id)
        if cap:
            self._items.remove(cap)
            self._save()

    def touch(self, id: str) -> None:
        cap = self._find(id)
        if cap:
            cap.last_used_at = now_iso()
            self._to_front(cap)
            self._save()
