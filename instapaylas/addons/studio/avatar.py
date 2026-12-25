"""Hesap başına profil fotoğrafı. Windsor vermediği için kullanıcı bir kez seçer."""
from __future__ import annotations

import os
from pathlib import Path

from PIL import Image, ImageOps
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QConicalGradient, QFont, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import QLabel

from ...storage import data_dir
from ...ui.imageutil import tr_upper
from ...ui.theme import COLORS
from .edit import open_photo

SIDE = 512
RATIO = 2


class AvatarStore:
    def __init__(self, root: Path | None = None) -> None:
        self.root = Path(root) if root else data_dir() / "avatars"

    def _path(self, profile_id: str) -> Path:
        return self.root / f"{''.join(c for c in profile_id if c.isalnum() or c in '-_')}.png"

    def get(self, profile_id: str) -> Path | None:
        path = self._path(profile_id)
        return path if path.is_file() else None

    def set(self, profile_id: str, source: Path) -> None:
        img = ImageOps.fit(open_photo(source, 2 * SIDE), (SIDE, SIDE), Image.Resampling.LANCZOS)
        path = self._path(profile_id)
        self.root.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        img.save(tmp, "PNG")
        os.replace(tmp, path)

    def remove(self, profile_id: str) -> None:
        self._path(profile_id).unlink(missing_ok=True)


def active_account(window) -> tuple[str, str, str]:
    """(kimlik, mağaza adı, kullanıcı adı); hesap yöneticisi yoksa klasik ekrandaki ad."""
    manager = getattr(window, "profile_manager", None)
    profile = manager.store.active() if manager else None
    user = getattr(window, "brand_user", "seckinbutika")
    if profile is None:
        return "varsayilan", "Instagram Paylaş" if manager else user, user
    return profile.id, profile.label, user


def round_avatar(path: Path | None, letter: str, size: int, ring: bool = True) -> QPixmap:
    side = size * RATIO
    pix = QPixmap(side, side)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    p.setPen(Qt.NoPen)
    edge = 0.0
    if ring:
        g = QConicalGradient(side / 2, side / 2, 40)
        for stop, key in ((0, "grad_start"), (0.35, "lilac"), (0.7, "grad_end"), (1, "grad_start")):
            g.setColorAt(stop, QColor(COLORS[key]))
        p.setBrush(g)
        p.drawEllipse(0, 0, side, side)
        p.setBrush(QColor(COLORS["card"]))
        width = side * 0.045
        p.drawEllipse(QRectF(width, width, side - 2 * width, side - 2 * width))
        edge = width * 1.8
    area = QRectF(edge, edge, side - 2 * edge, side - 2 * edge)
    photo = QPixmap(str(path)) if path else QPixmap()
    shape = QPainterPath()
    shape.addEllipse(area)
    p.setClipPath(shape)
    if photo.isNull():
        p.fillRect(area, QColor(COLORS["accent_soft"]))
        font = QFont()
        font.setBold(True)
        font.setPixelSize(max(8, round(side * 0.42)))
        p.setFont(font)
        p.setPen(QColor(COLORS["accent"]))
        p.drawText(area, Qt.AlignCenter, tr_upper(letter[:1]) if letter else "•")
    else:
        p.drawPixmap(area, photo, QRectF(photo.rect()))
    p.end()
    pix.setDevicePixelRatio(RATIO)
    return pix


def apply_to_classic(window, store: AvatarStore) -> None:
    """Klasik ekrandaki logoya ve önizlemeye de profil fotoğrafını koyar."""
    profile_id, label, _ = active_account(window)
    path = store.get(profile_id)
    manager = getattr(window, "profile_manager", None)
    logo = manager._logo if manager else window.findChild(QLabel, "logo")
    if path:
        logo.setStyleSheet("QLabel#logo { background: transparent; }")
        logo.setPixmap(round_avatar(path, label, logo.width()))
        window.preview._avatar.setPixmap(round_avatar(path, label, 28, ring=False))
        window.preview._avatar.setAlignment(Qt.AlignCenter)
    else:
        logo.setStyleSheet("")
        logo.setText(tr_upper(label[:1]))
        window.preview._avatar.setPixmap(QPixmap())
