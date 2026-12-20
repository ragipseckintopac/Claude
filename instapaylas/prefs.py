"""Kullanıcı tercihleri (tema)."""
from __future__ import annotations

from .storage import data_dir, read_json, write_json

THEMES = ("system", "light", "dark")


def _path():
    return data_dir() / "prefs.json"


def load_theme() -> str:
    data, _ = read_json(_path(), {})
    mode = data.get("theme")
    return mode if mode in THEMES else "system"


def save_theme(mode: str) -> None:
    data, _ = read_json(_path(), {})
    data["theme"] = mode if mode in THEMES else "system"
    write_json(_path(), data)
