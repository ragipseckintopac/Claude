"""Arayüz için görsel ve metin yardımcıları."""
from __future__ import annotations

import re
from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QImageReader, QPixmap

_HASHTAG = re.compile(r"(?<!\w)#\w+")


_CACHE: dict[tuple, QPixmap] = {}
_CACHE_LIMIT = 64


def load_pixmap(path: Path, max_side: int) -> QPixmap:
    """EXIF yönünü uygulayarak küçültülmüş önizleme; okunamazsa boş QPixmap.

    Büyük fotoğraflar doğrudan küçültülerek çözülür ve sonuç önbelleğe alınır.
    """
    try:
        stamp = Path(path).stat().st_mtime_ns
    except OSError:
        return QPixmap()
    key = (str(path), max_side, stamp)
    if key in _CACHE:
        return _CACHE[key]
    pix = _read(path, max_side)
    if len(_CACHE) >= _CACHE_LIMIT:
        _CACHE.pop(next(iter(_CACHE)))
    _CACHE[key] = pix
    return pix


def _read(path: Path, max_side: int) -> QPixmap:
    reader = QImageReader(str(path))
    reader.setAutoTransform(True)
    raw = reader.size()
    if raw.isValid() and max(raw.width(), raw.height()) > max_side:
        scale = max_side / max(raw.width(), raw.height())
        reader.setScaledSize(
            QSize(max(1, round(raw.width() * scale)), max(1, round(raw.height() * scale)))
        )
    image = reader.read()
    if image.isNull():
        return QPixmap()
    pix = QPixmap.fromImage(image)
    if max(pix.width(), pix.height()) > max_side:
        pix = pix.scaled(max_side, max_side, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    return pix


def tr_upper(text: str) -> str:
    """Türkçe büyük harf: i → İ, ı → I."""
    return text.replace("i", "İ").replace("ı", "I").upper()


def count_hashtags(text: str) -> int:
    return len(_HASHTAG.findall(text))
