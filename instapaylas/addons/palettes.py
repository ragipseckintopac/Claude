"""Renk paletleri: her birinin gündüzü ve gecesi var. Temayı dışarıdan, yerinde günceller."""
from __future__ import annotations

import copy

from PySide6.QtWidgets import QApplication

from .. import prefs
from ..storage import data_dir, read_json, write_json
from ..ui.theme import PALETTES, apply_theme

DEFAULT = "mavi"
NAMES = {"mavi": "Mavi", "mercan": "Mercan", "lavanta": "Lavanta", "turkuaz": "Turkuaz",
         "fusya": "Fuşya", "klasik": "Klasik"}

_KEYS = ("bg", "soft", "ink", "muted", "line", "dash", "accent", "accent_hover", "accent_soft",
         "lilac", "peri", "grad_start", "grad_end")
_LIGHT = {"card": "#FFFFFF", "on_accent": "#FFFFFF", "ok": "#1F7A55", "ok_soft": "#86C5AE",
          "danger": "#B3303F", "danger_soft": "#FBE7E9"}
_DARK = {"on_accent": "#0E1018", "ok": "#7CC4A8", "ok_soft": "#1E3A33",
         "danger": "#F09AA6", "danger_soft": "#3A1F28"}


def _light(*values: str) -> dict:
    return {**_LIGHT, **dict(zip(_KEYS, values, strict=True))}


def _dark(card: str, *values: str) -> dict:
    return {**_DARK, "card": card, **dict(zip(_KEYS, values, strict=True))}


SETS: dict[str, dict[str, dict[str, str]]] = {
    "mavi": {
        "light": _light("#F2F6FC", "#F0F4FB", "#16203A", "#56627C", "#E1E7F1", "#C3CFE2",
                        "#135FDD", "#0F4FBA", "#E7F0FF", "#BFD6FF", "#8FB6FF", "#135FDD", "#135FDD"),
        "dark": _dark("#171C2A", "#0E121C", "#1F2638", "#E9EEF9", "#A3AEC6", "#2A3349", "#435070",
                      "#7FB0FF", "#9DC2FF", "#1B2C4D", "#5C8FE6", "#335A9E", "#7FB0FF", "#7FB0FF"),
    },
    "mercan": {
        "light": _light("#FFF3EE", "#FFF0EB", "#3A2024", "#765557", "#FADDD4", "#F0B9A9",
                        "#BE3049", "#A3263D", "#FFE6E5", "#FFC2A8", "#FF8FA3", "#CC3D28", "#BE2D68"),
        "dark": _dark("#261A1D", "#191113", "#332326", "#FBEBE8", "#C9A9A8", "#432D31", "#6B474C",
                      "#FF9A8F", "#FFB3AA", "#4A2429", "#FFB08F", "#C05A70", "#FF9F80", "#FF8FA8"),
    },
    "lavanta": {
        "light": _light("#F6F0FF", "#F3EDFF", "#271B45", "#62567C", "#E3D7FB", "#C9B5F5",
                        "#6636D6", "#552AB8", "#EDE4FF", "#D9B8FF", "#A78BFA", "#6636D6", "#AE2A97"),
        "dark": _dark("#1E1830", "#130F20", "#2A2242", "#F0EAFD", "#B5A9D0", "#362C54", "#554680",
                      "#BBA0FF", "#CDB8FF", "#33255C", "#C79CF2", "#6F55C0", "#BBA0FF", "#F09BDD"),
    },
    "turkuaz": {
        "light": _light("#ECFAF7", "#E8F7F4", "#12302F", "#476664", "#CDEBE5", "#9FD8CD",
                        "#0A716C", "#075B57", "#DDF6F1", "#A8EBD8", "#6FC7E8", "#0A716C", "#1565B8"),
        "dark": _dark("#13211F", "#0B1514", "#1B2E2C", "#E3F6F3", "#9DBDB9", "#264140", "#3B625F",
                      "#5FD6C6", "#86E4D7", "#153F3B", "#5CCDB4", "#2F7FA0", "#5FD6C6", "#7DBDF5"),
    },
    "fusya": {
        "light": _light("#FFF4F8", "#FFEFF6", "#35162A", "#735165", "#F8D8E6", "#EDB4CF",
                        "#B61F70", "#981759", "#FFE6F2", "#FFC4DD", "#FFB07C", "#AE2278", "#C74126"),
        "dark": _dark("#261720", "#180E14", "#34202C", "#FCE9F3", "#CBA8BB", "#452B3B", "#6D455D",
                      "#FF93C8", "#FFB0D8", "#4B1F38", "#F59CC6", "#C06A55", "#FF93C8", "#FFA685"),
    },
    "klasik": copy.deepcopy({mode: PALETTES[mode] for mode in ("light", "dark")}),
}


def _path():
    return data_dir() / "prefs.json"


def load_palette() -> str:
    data, _ = read_json(_path(), {})
    name = data.get("palette")
    return name if isinstance(name, str) and name in NAMES else DEFAULT


def save_palette(name: str) -> None:
    data, _ = read_json(_path(), {})
    data["palette"] = name if name in NAMES else DEFAULT
    write_json(_path(), data)


def apply_palette(name: str) -> None:
    chosen = SETS.get(name, SETS[DEFAULT])
    for mode, values in chosen.items():
        PALETTES[mode].update(values)
    apply_theme(QApplication.instance(), prefs.load_theme())


def install(window) -> None:
    apply_palette(load_palette())
