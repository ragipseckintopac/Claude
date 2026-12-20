"""Görselleri Instagram kurallarına göre hazırlar: JPEG, <= 8 MB, oran 4:5–1.91:1."""
from __future__ import annotations

import io
import math
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

MIN_RATIO = 0.8
MAX_RATIO = 1.91
MAX_BYTES = 8 * 1024 * 1024
WHITE = (255, 255, 255)


class ImageError(Exception):
    """Görsel açılamadı ya da hazırlanamadı (mesaj Türkçe)."""


def _to_rgb_on_white(img: Image.Image) -> Image.Image:
    if img.mode in ("RGBA", "LA", "PA") or (img.mode == "P" and "transparency" in img.info):
        rgba = img.convert("RGBA")
        bg = Image.new("RGB", rgba.size, WHITE)
        bg.paste(rgba, mask=rgba.getchannel("A"))
        return bg
    return img.convert("RGB")


def _pad_to_ratio(img: Image.Image) -> Image.Image:
    w, h = img.size
    ratio = w / h
    if ratio < MIN_RATIO:
        new_w, new_h = math.ceil(h * MIN_RATIO), h
    elif ratio > MAX_RATIO:
        new_w, new_h = w, math.ceil(w / MAX_RATIO)
    else:
        return img
    canvas = Image.new("RGB", (new_w, new_h), WHITE)
    canvas.paste(img, ((new_w - w) // 2, (new_h - h) // 2))
    return canvas


def _encode_under_limit(img: Image.Image) -> bytes:
    while True:
        for quality in range(92, 59, -10):
            buf = io.BytesIO()
            img.save(buf, "JPEG", quality=quality, optimize=True)
            if buf.tell() <= MAX_BYTES:
                return buf.getvalue()
        img = _pad_to_ratio(
            img.resize((max(1, int(img.width * 0.8)), max(1, int(img.height * 0.8))))
        )


def prepare_image(src: Path, out_dir: Path) -> Path:
    src = Path(src)
    try:
        with Image.open(src) as opened:
            img = ImageOps.exif_transpose(opened)
            img = _to_rgb_on_white(img)
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise ImageError(
            f"'{src.name}' açılamadı. Desteklenen biçimler: JPEG, PNG, WebP."
        ) from exc
    img = _pad_to_ratio(img)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"{src.stem}.jpg"
    out.write_bytes(_encode_under_limit(img))
    return out
