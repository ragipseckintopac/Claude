"""Konular ve tek kutuya yazılan mesajın üst satır, vurgu ve alt satır olarak bölünmesi."""
from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Lines:
    top: str = ""
    big: str = ""
    bottom: str = ""


@dataclass(frozen=True)
class Topic:
    key: str
    name: str
    sample: Lines
    scene: str  # yapay zekâ arka planının İngilizce tarifi


TOPICS: tuple[Topic, ...] = (
    Topic("indirim", "İndirim", Lines("Kışlıklarda", "%30", "indirim"),
          "an elegant sale season mood with soft flowing silk fabric folds and gentle light"),
    Topic("yeni_urun", "Yeni ürün", Lines("Mağazamızda", "Yeni geldi", ""),
          "a refined product launch mood with a soft plaster wall, a low pedestal and window light shadows"),
    Topic("yeni_sezon", "Yeni sezon", Lines("", "Yeni sezon", "mağazamızda"),
          "a fresh new season mood with delicate leaves and soft sunlight shadows on a wall"),
    Topic("duyuru", "Duyuru", Lines("", "Duyuru", ""),
          "a calm minimal paper texture with soft layered abstract shapes"),
    Topic("ozel_gun", "Özel gün", Lines("", "Mutlu yıllar", ""),
          "a festive celebration mood with soft bokeh lights, ribbons and fine confetti near the edges"),
)

_PERCENT = r"(?:%\s?\d+(?:[.,]\d+)?|\d+(?:[.,]\d+)?\s?%)"
_PRICE = r"(?:₺\s?\d[\d.,]*|\d[\d.,]*\s?(?:₺|TL\b|lira\b))"
_RANGE = rf"(?:\s?[-–]\s?(?:{_PERCENT}|\d+))?"
_DEAL = re.compile(r"(?<!\S)\d+\s+al\s+\d+\s+öde\S*", re.IGNORECASE)
_PERCENTS = re.compile(rf"(?<!\S){_PERCENT}{_RANGE}\S*")
_PRICES = re.compile(rf"(?<!\S){_PRICE}\S*", re.IGNORECASE)
SHORT = 6


def split(message: str) -> Lines:
    lines = [" ".join(line.split()) for line in message.split("\n")]
    lines = [line for line in lines if line]
    text = " ".join(lines)
    prices = list(_PRICES.finditer(text))  # "999 TL yerine 749 TL": geçerli olan sonuncusu
    found = _DEAL.search(text) or _PERCENTS.search(text) or (prices[-1] if prices else None)
    if found:
        return Lines(text[:found.start()].strip(), found.group(), text[found.end():].strip())
    if len(lines) > 1:
        return Lines("", lines[0], " ".join(lines[1:]))
    words = text.split()
    cut = next((i for i, w in enumerate(words[:SHORT], 1) if w[-1] in ".!?"), 0)
    if not cut:
        cut = len(words) if len(words) <= SHORT else 4
    return Lines("", " ".join(words[:cut]), " ".join(words[cut:]))
