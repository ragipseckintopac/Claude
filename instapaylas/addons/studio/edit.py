"""Düzenleme motoru: fotoğraf + tarif -> görsel. Qt'siz, saf işlevler.

Tuval, önizleme, gönderiye ekleme ve bilgisayara kaydetme hep aynı ``render`` işlevini kullanır;
ekranda görülen neyse paylaşılan odur.
"""
from __future__ import annotations

import math
import os
import re
import unicodedata
from dataclasses import asdict, dataclass, field, fields
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFont, ImageOps

from ...images import _to_rgb_on_white

FEED_WIDTH = 1440
STORY_SIZE = (1080, 1920)
RATIOS = {"1:1": 1.0, "4:5": 0.8, "9:16": 9 / 16, "ozgun": None}
MIN_SCALE = 0.2
FONT = Path(__file__).parent / "assets" / "Inter-Bold.otf"
STYLES = {
    "aydinlik": "Aydınlık",
    "altin": "Altın saat",
    "film": "Film",
    "canli": "Canlı",
    "retro": "Retro",
    "siyah_beyaz": "Siyah beyaz",
}


class EditError(Exception):
    """Fotoğraf açılamadı ya da hazırlanamadı (mesaj Türkçe)."""


def _number(value, default, low, high):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return default
    return type(default)(max(low, min(high, value)))


@dataclass(frozen=True)
class Crop:
    ratio: str = "1:1"
    cx: float = 0.5
    cy: float = 0.5
    scale: float = 1.0  # sığan en büyük çerçeveye oran

    @classmethod
    def from_dict(cls, d, ratio: str) -> "Crop":
        d = d if isinstance(d, dict) else {}
        if ratio != "9:16" and d.get("ratio") in ("1:1", "4:5", "ozgun"):
            ratio = d["ratio"]
        return cls(ratio, _number(d.get("cx"), 0.5, 0, 1), _number(d.get("cy"), 0.5, 0, 1),
                   _number(d.get("scale"), 1.0, MIN_SCALE, 1))


@dataclass(frozen=True)
class Text:
    text: str = ""
    x: float = 0.5
    y: float = 0.8
    size: float = 0.08  # çıktı yüksekliğine oran
    color: str = "#FFFFFF"
    plate: bool = False

    @classmethod
    def from_dict(cls, d) -> "Text":
        d = d if isinstance(d, dict) else {}
        base = cls()
        text, color = d.get("text"), d.get("color")
        return cls(
            text if isinstance(text, str) else "",
            _number(d.get("x"), base.x, 0, 1), _number(d.get("y"), base.y, 0, 1),
            _number(d.get("size"), base.size, 0.02, 0.3),
            color if isinstance(color, str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", color) else base.color,
            d.get("plate") is True,
        )


@dataclass(frozen=True)
class Recipe:
    style: str = "yok"
    strength: int = 100
    light: int = 50
    contrast: int = 50
    vivid: int = 50
    turns: int = 0
    feed: Crop = field(default_factory=Crop)
    story: Crop = field(default_factory=lambda: Crop("9:16"))
    feed_text: Text = field(default_factory=Text)
    story_text: Text = field(default_factory=Text)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d) -> "Recipe":
        d = d if isinstance(d, dict) else {}
        base = cls()
        numbers = {f.name: _number(d.get(f.name), getattr(base, f.name), 0, 100)
                   for f in fields(cls) if f.name in ("strength", "light", "contrast", "vivid")}
        return cls(
            style=d.get("style") if isinstance(d.get("style"), str) and d["style"] in STYLES else "yok",
            turns=_number(d.get("turns"), 0, 0, 3),
            feed=Crop.from_dict(d.get("feed"), "1:1"),
            story=Crop.from_dict(d.get("story"), "9:16"),
            feed_text=Text.from_dict(d.get("feed_text")),
            story_text=Text.from_dict(d.get("story_text")),
            **numbers,
        )


def open_photo(path: Path, max_side: int | None = None) -> Image.Image:
    path = Path(path)
    try:
        with Image.open(path) as opened:
            if max_side:
                # Büyük JPEG'i küçülterek çözer; oranlı istenirse kısa kenar gereksiz büyük açılmaz.
                k = max_side / max(opened.size)
                opened.draft("RGB", tuple(max(1, math.ceil(n * k)) for n in opened.size))
            img = _to_rgb_on_white(ImageOps.exif_transpose(opened))
    except (OSError, ValueError, SyntaxError, MemoryError, Image.DecompressionBombError) as exc:
        raise EditError(
            f"'{path.name}' açılamadı. Desteklenen biçimler: JPEG, PNG, WebP."
        ) from exc
    if max_side:
        img.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    return img


# --- kırpma ---
def crop_box(size: tuple[int, int], crop: Crop) -> tuple[int, int, int, int]:
    width, height = size
    ratio = RATIOS.get(crop.ratio) or width / height
    w = min(width, height * ratio) * crop.scale
    w, h = max(1, min(width, round(w))), max(1, min(height, round(w / ratio)))
    left = max(0, min(width - w, round(crop.cx * width - w / 2)))
    top = max(0, min(height - h, round(crop.cy * height - h / 2)))
    return left, top, left + w, top + h


def turned(img: Image.Image, turns: int) -> Image.Image:
    op = {1: Image.Transpose.ROTATE_270, 2: Image.Transpose.ROTATE_180,
          3: Image.Transpose.ROTATE_90}.get(turns % 4)
    return img.transpose(op) if op is not None else img


# --- stil ve ışık ---
def _curves(img: Image.Image, *channels) -> Image.Image:
    """Her kanal için (gölge, orta, parlak) 0–255 noktalarından geçen yumuşak eğri."""
    table: list[int] = []
    for low, mid, high in channels:
        for i in range(256):
            t = i / 255
            value = low * (1 - t) * (1 - 2 * t) + 4 * mid * t * (1 - t) + high * t * (2 * t - 1)
            table.append(max(0, min(255, round(value))))
    return img.point(table)


def _styled(img: Image.Image, style: str) -> Image.Image:
    if style == "aydinlik":
        return ImageEnhance.Color(_curves(img, *[(12, 152, 255)] * 3)).enhance(0.95)
    if style == "altin":
        return ImageEnhance.Color(_curves(img, (8, 150, 255), (2, 130, 246), (0, 104, 212))).enhance(1.12)
    if style == "film":
        return ImageEnhance.Color(_curves(img, (22, 126, 240), (26, 131, 240), (28, 124, 226))).enhance(0.78)
    if style == "canli":
        return ImageEnhance.Contrast(ImageEnhance.Color(img).enhance(1.55)).enhance(1.12)
    if style == "retro":
        return ImageEnhance.Color(_curves(img, (38, 142, 244), (20, 122, 228), (34, 104, 190))).enhance(0.7)
    if style == "siyah_beyaz":
        return ImageEnhance.Contrast(ImageOps.grayscale(img)).enhance(1.12).convert("RGB")
    return img


def grade(img: Image.Image, recipe: Recipe) -> Image.Image:
    if recipe.style in STYLES and recipe.strength > 0:
        img = Image.blend(img, _styled(img, recipe.style), min(100, recipe.strength) / 100)
    if recipe.light != 50 or recipe.contrast != 50:
        gamma = 2 ** (-(recipe.light - 50) / 50)
        gain = 1 + (recipe.contrast - 50) / 50 * 0.6
        table = [max(0, min(255, round(((i / 255) ** gamma * 255 - 128) * gain + 128)))
                 for i in range(256)]
        img = img.point(table * 3)
    if recipe.vivid != 50:
        img = ImageEnhance.Color(img).enhance(recipe.vivid / 50)
    return img


# --- yazı ---
def printable(text: str) -> str:
    """Yazı tipinde bulunmayan emoji ve görünmez işaretleri atar."""
    kept = "".join(
        ch for ch in text
        if ch == "\n" or unicodedata.category(ch) not in ("So", "Sk", "Cs", "Co", "Cn", "Cf", "Cc", "Mn")
    )
    return "\n".join(" ".join(line.split()) for line in kept.split("\n")).strip()


@lru_cache(maxsize=64)
def _font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT), size)


def _wrap(text: str, font, width: float) -> list[str]:
    lines: list[str] = []
    for paragraph in text.split("\n"):
        line = ""
        for word in paragraph.split(" "):
            trial = f"{line} {word}".strip()
            if font.getlength(trial) <= width:
                line = trial
                continue
            if line:
                lines.append(line)
            while font.getlength(word) > width and len(word) > 1:  # satıra sığmayan tek kelime
                cut, high = 1, len(word) - 1  # sığan en uzun parça, ikiye bölerek
                while cut < high:
                    middle = (cut + high + 1) // 2
                    if font.getlength(word[:middle]) <= width:
                        cut = middle
                    else:
                        high = middle - 1
                lines.append(word[:cut])
                word = word[cut:]
            line = word
        lines.append(line)
    return lines


@lru_cache(maxsize=128)
def _layout(size: tuple[int, int], item: Text):
    """(satırlar, yazı tipi, satır yüksekliği, dış kutu); yazı yoksa None."""
    text = printable(item.text)
    if not text:
        return None
    width, height = size
    px = max(8, round(item.size * height))
    while True:
        font, step = _font(px), px * 1.22
        pad = px * 0.42
        lines = _wrap(text, font, width * 0.9 - 2 * pad)
        w = max(font.getlength(line) for line in lines) + 2 * pad
        h = step * len(lines) + 2 * pad
        if (h <= height * 0.9 and w <= width * 0.94) or px <= 6:
            break
        px = max(6, int(px * 0.9))
    margin_x, margin_y = width * 0.03, height * 0.03
    left = max(margin_x, min(width - margin_x - w, item.x * width - w / 2))
    top = max(margin_y, min(height - margin_y - h, item.y * height - h / 2))
    return lines, font, step, (left, top, left + w, top + h)


def text_box(size: tuple[int, int], item: Text) -> tuple[float, float, float, float] | None:
    """Yazının kapladığı alan (tuvalde tutup sürüklemek için)."""
    found = _layout(size, item)
    return found[3] if found else None


def _opposite(color: str) -> str:
    r, g, b = (int(color[i:i + 2], 16) for i in (1, 3, 5))
    return "#1A1A22" if 0.299 * r + 0.587 * g + 0.114 * b > 140 else "#FFFFFF"


def _draw_text(img: Image.Image, item: Text) -> None:
    found = _layout(img.size, item)
    if found is None:
        return
    lines, font, step, (left, top, right, bottom) = found
    draw = ImageDraw.Draw(img)
    back = _opposite(item.color)
    if item.plate:
        draw.rounded_rectangle((left, top, right, bottom), radius=font.size * 0.4, fill=back)
    middle = (left + right) / 2
    y = top + font.size * 0.42 + step / 2
    stroke = 0 if item.plate else max(1, round(font.size * 0.035))
    for line in lines:
        draw.text((middle, y), line, font=font, fill=item.color, anchor="mm",
                  stroke_width=stroke, stroke_fill=back if stroke else None)
        y += step


# --- sonuç ---
def render(img: Image.Image, recipe: Recipe, target: str, max_width: int | None = None) -> Image.Image:
    story = target == "story"
    img = turned(img, recipe.turns)
    img = img.crop(crop_box(img.size, recipe.story if story else recipe.feed))
    if story:
        w = min(STORY_SIZE[0], max_width or STORY_SIZE[0])
        size = (w, round(w * STORY_SIZE[1] / STORY_SIZE[0]))
    else:
        w = min(img.width, FEED_WIDTH, max_width or FEED_WIDTH)
        size = (w, max(1, round(img.height * w / img.width)))
    if size != img.size:
        img = img.resize(size, Image.Resampling.LANCZOS)
    img = grade(img, recipe)
    item = recipe.story_text if story else recipe.feed_text
    if item.text:
        img = img.copy()
        _draw_text(img, item)
    return img


def save_jpeg(img: Image.Image, path: Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    try:
        img.save(tmp, "JPEG", quality=95, subsampling=0)
        os.replace(tmp, path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
