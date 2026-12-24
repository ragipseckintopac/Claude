"""Profiller: hangi mağaza, hangi Instagram hesabı, hangi ara program. Anahtar burada durmaz."""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, replace
from pathlib import Path

from ..storage import data_dir, new_id, read_json, write_json

_USERNAME = re.compile(r"[A-Za-z0-9._]{1,30}")


@dataclass(frozen=True)
class Profile:
    id: str
    label: str
    username: str
    account_id: str
    provider: str = "windsor"


def clean_username(text: str) -> str:
    text = text.strip().lstrip("@").strip()
    if not _USERNAME.fullmatch(text):
        raise ValueError("Kullanıcı adında yalnızca harf, rakam, nokta ve alt çizgi olabilir.")
    return text


def _clean_label(text: str) -> str:
    text = " ".join(text.split())
    if not text:
        raise ValueError("Mağaza adı boş olamaz.")
    return text


class ProfileStore:
    def __init__(self, path: Path | None = None) -> None:
        self.path = Path(path) if path else data_dir() / "profiles.json"
        raw, self.warning = read_json(self.path, {})
        self._items: list[Profile] = []
        entries = raw.get("profiles")
        for item in entries if isinstance(entries, list) else []:
            try:
                self._items.append(Profile(
                    str(item["id"]), str(item["label"]), str(item["username"]),
                    str(item["account_id"]), str(item.get("provider", "windsor"))))
            except (KeyError, TypeError, AttributeError):
                continue
        self._active = raw.get("active")

    def list(self) -> list[Profile]:
        return list(self._items)

    def get(self, profile_id: str) -> Profile | None:
        return next((p for p in self._items if p.id == profile_id), None)

    def active(self) -> Profile | None:
        return self.get(self._active) or (self._items[0] if self._items else None)

    def _save(self, items, active) -> None:
        write_json(self.path, {"active": active, "profiles": [asdict(p) for p in items]})
        self._items, self._active = items, active

    def add(self, label: str, username: str, account_id: str, provider: str = "windsor",
            id: str | None = None, migrated: bool = False) -> Profile:
        """migrated: eski ayardan taşınan hesap; adı boş, kimliği alışılmadık olabilir."""
        label = _clean_label(label)
        if username or not migrated:
            username = clean_username(username)
        account_id = account_id.strip().removeprefix("instagram__")
        if not account_id:
            raise ValueError("Hesap ID'si boş olamaz.")
        if not migrated and not re.fullmatch(r"[0-9]+", account_id):
            raise ValueError("Hesap ID'si yalnızca rakamlardan oluşur.")
        if any((p.provider, p.account_id) == (provider, account_id) for p in self._items):
            raise ValueError("Bu hesap zaten ekli.")
        profile = Profile(id or new_id(), label, username, account_id, provider)
        self._save(self._items + [profile], profile.id)
        return profile

    def rename(self, profile_id: str, label: str, username: str) -> None:
        label, username = _clean_label(label), clean_username(username)
        self._save([replace(p, label=label, username=username) if p.id == profile_id else p
                    for p in self._items], self._active)

    def set_active(self, profile_id: str) -> None:
        if self.get(profile_id) is None:
            raise ValueError("Hesap bulunamadı.")
        self._save(self._items, profile_id)

    def delete(self, profile_id: str) -> None:
        current = self.active()
        items = [p for p in self._items if p.id != profile_id]
        active = current.id if current else None
        if active == profile_id:
            active = items[0].id if items else None
        self._save(items, active)
