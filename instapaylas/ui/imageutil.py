"""Arayüz için görsel ve metin yardımcıları."""
from __future__ import annotations

import re
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QImageReader, QPixmap

_HASHTAG = re.compile(r"(?<!\w)#\w+")


def load_pixmap(path: Path, max_side: int) -> QPixmap:
    """EXIF yönünü uygulayarak küçültülmüş önizleme; okunamazsa boş QPixmap."""
    reader = QImageReader(str(path))
    reader.setAutoTransform(True)
    image = reader.read()
    if image.isNull():
        return QPixmap()
    pix = QPixmap.fromImage(image)
    if max(pix.width(), pix.height()) > max_side:
        pix = pix.scaled(max_side, max_side, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    return pix


def count_hashtags(text: str) -> int:
    return len(_HASHTAG.findall(text))
