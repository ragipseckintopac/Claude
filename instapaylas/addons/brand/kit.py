"""Marka kimliği: her Instagram hesabının logosu, renkleri, yazı tipi ve sabit satırı."""
from __future__ import annotations

import colorsys
import os
import re
import shutil
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter, ImageOps

from ...storage import data_dir, read_json, write_json
from ..studio.edit import EditError
from .fonts import STYLES

LOGO_SIDE = 1024
_HEX = re.compile(r"#[0-9A-Fa-f]{6}")


@dataclass(frozen=True)
class Brand:
    name: str
    dark: str = "#2b2b2b"
    light: str = "#faf6f0"
    accent: str = "#c9503c"
    font: str = "zarif"
    line: str = ""
    logo: Path | Image.Image | None = None  # görsel: marka penceresinde, daha kaydedilmemişken


# --- renk ---
def rgb(color: str) -> tuple[int, int, int]:
    return tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))


def to_hex(color) -> str:
    return "#" + "".join(f"{max(0, min(255, round(c))):02x}" for c in color)


def luminance(color: str) -> float:
    parts = [c / 255 for c in rgb(color)]
    r, g, b = (c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in parts)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: str, b: str) -> float:
    x, y = sorted((luminance(a), luminance(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)


def _shade(color: str, light: float, most: float = 1.0) -> str:
    h, _, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb(color)))
    return to_hex(c * 255 for c in colorsys.hls_to_rgb(h, light, min(s, most)))


def suggest_colors(logo: Image.Image) -> tuple[str, str, str]:
    """(koyu, açık, vurgu): logonun kendi renkleri, okunur olacak kadar düzeltilmiş."""
    small = logo.convert("RGBA")
    small.thumbnail((160, 160))
    pixels = np.asarray(small).reshape(-1, 4)
    pixels = pixels[pixels[:, 3] > 128][:, :3].astype(int)
    base = Brand("")
    if not len(pixels):
        return base.dark, base.light, base.accent
    keys, where, counts = np.unique(pixels // 32, axis=0, return_inverse=True, return_counts=True)
    where = where.reshape(-1)
    colors = []  # (canlılık, alan, renk)
    for i in np.flatnonzero(counts >= max(2, 0.01 * len(pixels))):
        color = np.median(pixels[where == i], axis=0)
        colors.append((color.max() - color.min(), counts[i] / len(pixels), to_hex(color)))
    lively = sorted((c for c in colors if c[0] >= 40), key=lambda c: c[0] * c[1], reverse=True)
    if not lively:
        return base.dark, base.light, base.accent
    main = lively[0][2]
    deep = [c[2] for c in lively if luminance(c[2]) < 0.09]
    dark, light = deep[0] if deep else _shade(main, 0.2, 0.6), _shade(main, 0.965, 0.45)
    level = 0.2
    while contrast(dark, light) < 7 and level > 0:
        level -= 0.02
        dark = _shade(main, max(0, level), 0.6)

    def apart(color: str) -> bool:
        return all(sum(abs(x - y) for x, y in zip(rgb(color), rgb(other))) > 90 for other in (dark, light))
    accent = next((c[2] for c in lively if apart(c[2])), None) or _shade(main, 0.5)
    return dark, light, accent if apart(accent) else base.accent


# --- logo ---
def open_logo(path: Path) -> Image.Image:
    path = Path(path)
    try:
        with Image.open(path) as opened:
            opened.draft("RGB", (2 * LOGO_SIDE, 2 * LOGO_SIDE))
            img = ImageOps.exif_transpose(opened)
            clear = img.mode in ("RGBA", "LA", "PA") or "transparency" in img.info
            img = img.convert("RGBA") if clear else img.convert("RGB").convert("RGBA")
    except (OSError, ValueError, SyntaxError, MemoryError, Image.DecompressionBombError) as exc:
        raise EditError(f"'{path.name}' açılamadı. Desteklenen biçimler: PNG, JPEG, WebP.") from exc
    box = img.getchannel("A").point(lambda a: 255 if a > 8 else 0).getbbox()
    if box is None:
        raise EditError("Logo boş görünüyor: dosyada görünen bir şey yok.")
    img = img.crop(box)
    k = min(1, LOGO_SIDE / max(img.size))
    if k < 1:
        img = img.resize(tuple(max(1, round(n * k)) for n in img.size), Image.Resampling.LANCZOS)
    return img


def _reached(free: np.ndarray) -> np.ndarray:
    """Kenardan başlayıp yalnızca boş piksellerden geçerek ulaşılan yerler.

    Boş pikseller satır satır şeritlere ayrılır, birbirine değen şeritler aynı kümeye toplanır. Süre logonun
    biçimine bağlı değildir: iç içe halka ve sarmalda da kısa sürer.
    """
    height, width = free.shape
    wide = width + 1  # satır sonuna duvar: şeritler alt satıra taşmaz
    flat = np.zeros((height, wide), dtype=np.int8)
    flat[:, :width] = free
    steps = np.diff(flat.ravel(), prepend=0, append=0)
    start, end = np.nonzero(steps == 1)[0], np.nonzero(steps == -1)[0]
    if not len(start):
        return np.zeros_like(free)
    first = np.searchsorted(end, start - wide, side="right")  # üst satırda değen ilk ve son şerit
    count = np.maximum(np.searchsorted(start, end - wide, side="left") - first, 0)
    below = np.repeat(np.arange(len(start)), count)
    above = np.repeat(first - np.cumsum(count) + count, count) + np.arange(len(below))
    group = np.arange(len(start))
    while (group[below] != group[above]).any():
        a, b = group[below], group[above]
        low = np.minimum(a, b)
        np.minimum.at(group, a, low)
        np.minimum.at(group, b, low)
        while (group[group] != group).any():
            group = group[group]
    row, left = start // wide, start % wide
    edge = (row == 0) | (row == height - 1) | (left == 0) | (end % wide == width)
    good = np.isin(group, group[edge])
    marks = np.zeros(height * wide + 1, dtype=np.int32)
    marks[start[good]] += 1
    marks[end[good]] -= 1
    return np.cumsum(marks)[:-1].reshape(height, wide)[:, :width] > 0


def plain_background(img: Image.Image) -> Image.Image | None:
    """Fonu düz renk olan logonun fonunu saydamlaştırır; düz değilse None."""
    data = np.asarray(img.convert("RGBA")).astype(float)
    if data[..., 3].min() < 250 or min(img.size) < 8:
        return None
    color = data[..., :3]
    edge = np.concatenate([color[0], color[-1], color[:, 0], color[:, -1]])
    ground = np.median(edge, axis=0)
    if (np.abs(edge - ground).max(axis=1) <= 12).mean() < 0.95:
        return None
    far = np.abs(color - ground).max(axis=2)
    outside = _reached(far <= 24)
    if outside.all():
        return None
    # Kenar yumuşatması fonun rengini taşır: saydamlığa çevrilir ve fonun payı renkten çıkarılır.
    near = np.asarray(Image.fromarray(outside).convert("L").filter(ImageFilter.MaxFilter(5))) > 0
    strongest = np.asarray(Image.fromarray(far.astype(np.uint8)).filter(ImageFilter.MaxFilter(7))).astype(float)
    alpha = np.ones(far.shape)
    alpha[near] = np.clip(far / np.maximum(strongest, 1), 0, 1)[near]
    alpha[outside] = 0
    solid = np.maximum(alpha, 0.05)[..., None]
    color = np.where((near & ~outside)[..., None], (color - (1 - solid) * ground) / solid, color)
    out = np.dstack([np.clip(color, 0, 255), alpha * 255]).round().astype(np.uint8)
    result = Image.fromarray(out)
    return result.crop(result.getchannel("A").getbbox())


# --- kayıt ---
class BrandStore:
    def __init__(self, root: Path | None = None) -> None:
        self.root = Path(root) if root else data_dir() / "brands"

    def _folder(self, profile_id: str) -> Path:
        return self.root / ("".join(c for c in profile_id if c.isalnum() or c in "-_") or "_")

    def ids(self) -> set[str]:
        try:
            return {p.name for p in self.root.iterdir() if p.is_dir()}
        except OSError:
            return set()

    def get(self, profile_id: str) -> Brand | None:
        folder = self._folder(profile_id)
        data, _ = read_json(folder / "brand.json", {})
        if not data:
            return None
        base = Brand("")
        colors = {k: data[k] for k in ("dark", "light", "accent")
                  if isinstance(data.get(k), str) and _HEX.fullmatch(data[k])}
        texts = {k: data[k] for k in ("name", "line") if isinstance(data.get(k), str)}
        style = data.get("font") if data.get("font") in list(STYLES) else base.font
        logo = folder / "logo.png"
        return replace(base, **colors, **texts, font=style, logo=logo if logo.is_file() else None)

    def save(self, profile_id: str, brand: Brand, logo: Image.Image | None = None, keep_logo: bool = True) -> Brand:
        folder = self._folder(profile_id)
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / "logo.png"
        if logo is not None:
            tmp = folder / "logo.tmp"
            logo.save(tmp, "PNG")
            os.replace(tmp, path)
        elif not keep_logo:
            path.unlink(missing_ok=True)
        write_json(folder / "brand.json", {k: getattr(brand, k) for k in
                                           ("name", "dark", "light", "accent", "font", "line")})
        return replace(brand, logo=path if path.is_file() else None)

    def delete(self, profile_id: str) -> None:
        shutil.rmtree(self._folder(profile_id), ignore_errors=True)
