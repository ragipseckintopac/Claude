"""Programla gelen yazı tipleri (hepsi OFL-1.1, lisansları ``assets`` içinde)."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from PySide6.QtGui import QFont, QFontDatabase

ASSETS = Path(__file__).parent / "assets"
STYLES = {"zarif": "Zarif", "modern": "Modern", "el": "El yazısı", "guclu": "Güçlü"}
_DISPLAY = {
    "zarif": ("Playfair-Bold.ttf", QFont.Weight.Bold),
    "modern": ("Jost-Bold.ttf", QFont.Weight.Bold),
    "el": ("GreatVibes.ttf", QFont.Weight.Normal),
    "guclu": ("ArchivoBlack.ttf", QFont.Weight.Normal),
}
_BODY = ("Jost-Medium.ttf", QFont.Weight.Medium)


@lru_cache(maxsize=None)
def _family(name: str) -> str:
    families = QFontDatabase.applicationFontFamilies(QFontDatabase.addApplicationFont(str(ASSETS / name)))
    if not families:
        raise OSError(f"Yazı tipi yüklenemedi: {name}")
    return families[0]


def load() -> None:
    """Hepsini ana işte bir kez yükler; çizim arka planda yapılır."""
    for name, _ in (*_DISPLAY.values(), _BODY):
        _family(name)


def font(style: str, role: str, px: float) -> QFont:
    name, weight = _DISPLAY[style] if role == "display" else _BODY
    f = QFont(_family(name))
    f.setWeight(weight)
    f.setPixelSize(max(1, round(px)))
    f.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    if style == "zarif" and role == "display":
        f.setFeature(QFont.Tag("lnum"), 1)  # yoksa rakamlar küçük harf boyunda çıkıyor
    return f
