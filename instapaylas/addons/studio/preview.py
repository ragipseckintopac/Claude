"""Sağ sütun: gönderi ve hikâyenin canlı önizlemesi, gönderideki fotoğrafların şeridi."""
from __future__ import annotations

import html
from pathlib import Path

from PySide6.QtCore import QRect, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QMenu, QVBoxLayout, QWidget

from ...ui.theme import COLORS, theme_notifier
from ...ui.widgets import _cover, load_pixmap

FEED_W = 200
STORY = (146, 260)
TILE = 46
PER_ROW = 7


class _Picture(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.image: QImage | None = None
        self.setFixedSize(FEED_W, FEED_W)

    def show_image(self, image: QImage | None) -> None:
        self.image = image
        ratio = image.width() / image.height() if image is not None and image.height() else 1
        self.setFixedHeight(round(FEED_W / ratio))
        self.update()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.fillRect(self.rect(), QColor(COLORS["soft"]))
        if self.image is not None:
            p.drawImage(self.rect(), self.image)
        else:
            p.setPen(QColor(COLORS["muted"]))
            p.drawText(self.rect(), Qt.AlignCenter, "Fotoğraf seçilmedi")


class FeedPreview(QFrame):
    clicked = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("feedPreview")
        self.setFixedWidth(FEED_W + 4)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("Gönderiyi düzenle")
        self._name = self._text = ""
        self.avatar = QLabel()
        self.avatar.setFixedSize(28, 28)
        self.user = QLabel()
        self.user.setTextFormat(Qt.PlainText)
        self.user.setObjectName("previewUser")
        head = QHBoxLayout()
        head.setContentsMargins(8, 6, 8, 6)
        head.setSpacing(8)
        head.addWidget(self.avatar)
        head.addWidget(self.user, 1)
        self.picture = _Picture()
        self.caption = QLabel()
        self.caption.setTextFormat(Qt.RichText)
        self.caption.setWordWrap(True)
        self.caption.setObjectName("previewCaption")
        self.caption.setContentsMargins(8, 6, 8, 8)
        self.caption.setAlignment(Qt.AlignTop)
        self.caption.setFixedHeight(48)
        col = QVBoxLayout(self)
        col.setContentsMargins(2, 2, 2, 2)
        col.setSpacing(0)
        col.addLayout(head)
        col.addWidget(self.picture)
        col.addWidget(self.caption)
        theme_notifier().changed.connect(self._refresh)
        self._refresh()

    def set_image(self, image: QImage | None) -> None:
        self.picture.show_image(image)

    def set_account(self, name: str, avatar: QPixmap | None) -> None:
        self._name = name
        self.avatar.setPixmap(avatar if avatar is not None else QPixmap())
        self._refresh()

    def set_caption(self, text: str) -> None:
        self._text = text
        self._refresh()

    def _refresh(self, *_) -> None:
        self.user.setText(self.user.fontMetrics().elidedText(self._name, Qt.ElideRight, FEED_W - 52))
        text = " ".join(self._text.split())
        room = max(12, 52 - len(self._name))
        short = text if len(text) <= room else text[: room - 1].rstrip() + "…"
        name = self._name if len(self._name) <= 24 else self._name[:23] + "…"
        self.caption.setText(
            f"<b>{html.escape(name)}</b> {html.escape(short)}" if text else
            f"<span style='color:{COLORS['muted']}'>Açıklama burada görünecek</span>")

    def set_active(self, on: bool) -> None:
        self.setProperty("active", "true" if on else "false")
        self.style().unpolish(self)
        self.style().polish(self)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.clicked.emit()


class StoryPreview(QWidget):
    clicked = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setFixedSize(*STORY)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("Hikâyeyi düzenle")
        self._image: QImage | None = None
        self._name, self._avatar, self._active = "", None, False
        theme_notifier().changed.connect(self._repaint)

    def _repaint(self, *_) -> None:
        self.update()

    def set_image(self, image: QImage | None) -> None:
        self._image = image
        self.update()

    def set_account(self, name: str, avatar: QPixmap | None) -> None:
        self._name, self._avatar = name, avatar
        self.update()

    def set_active(self, on: bool) -> None:
        self._active = on
        self.update()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.clicked.emit()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        area = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        shape = QPainterPath()
        shape.addRoundedRect(area, 12, 12)
        p.setClipPath(shape)
        p.fillRect(area, QColor(COLORS["soft"]))
        if self._image is None:
            p.setPen(QColor(COLORS["muted"]))
            p.drawText(area, Qt.AlignCenter, "Hikâye")
        else:
            p.drawImage(area, self._image)
            p.fillRect(QRectF(area.x(), area.y(), area.width(), 44), QColor(0, 0, 0, 70))
            p.fillRect(QRectF(area.x() + 8, area.y() + 6, area.width() - 16, 2), QColor(255, 255, 255, 200))
            x = area.x() + 9
            if self._avatar is not None and not self._avatar.isNull():
                p.drawPixmap(QRect(int(x), 14, 24, 24), self._avatar)
                x += 30
            font = QFont(self.font())
            font.setPixelSize(11)
            font.setBold(True)
            p.setFont(font)
            p.setPen(Qt.white)
            room = QRectF(x, 14, area.right() - x - 6, 24)
            p.drawText(room, Qt.AlignVCenter,
                       p.fontMetrics().elidedText(self._name, Qt.ElideRight, int(room.width())))
        p.setClipping(False)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(COLORS["accent" if self._active else "line"]), 2 if self._active else 1))
        p.drawRoundedRect(area, 12, 12)


class _StripTile(QWidget):
    def __init__(self, index: int, path: Path, strip: "PostStrip") -> None:
        super().__init__()
        self.index, self.path, self.strip = index, path, strip
        self.setFixedSize(TILE, TILE + 10)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("Tıkla: düzenle. Sağ tık: kapak yap ya da çıkar.")

    def _close_rect(self) -> QRectF:
        return QRectF(self.width() - 16, 1, 15, 15)

    def build_menu(self) -> QMenu:
        menu = QMenu(self)
        cover = menu.addAction("Kapak yap")
        cover.setEnabled(self.index > 0)
        cover.triggered.connect(self._cover)
        menu.addAction("Gönderiden çıkar").triggered.connect(self._remove)
        return menu

    def _cover(self, *_) -> None:
        self.strip.make_cover.emit(self.index)

    def _remove(self, *_) -> None:
        self.strip.removed.emit(self.index)

    def contextMenuEvent(self, event) -> None:
        if not self.strip.locked:
            self.build_menu().exec(event.globalPos())

    def mousePressEvent(self, event) -> None:
        if event.button() != Qt.LeftButton or self.strip.locked:
            return
        if self._close_rect().adjusted(-3, -1, 1, 3).contains(event.position()):
            self._remove()
        else:
            self.strip.selected.emit(self.index)

    def paintEvent(self, event) -> None:
        c, p = COLORS, QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        area = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        shape = QPainterPath()
        shape.addRoundedRect(area, 8, 8)
        p.setClipPath(shape)
        p.fillRect(area, QColor(c["soft"]))
        pix = _cover(load_pixmap(self.path, 200), TILE, TILE + 10, self.devicePixelRatioF())
        if pix.isNull():
            p.setPen(QColor(c["danger"]))
            p.drawText(area, Qt.AlignCenter, "⚠")
        else:
            p.drawPixmap(0, 0, pix)
        font = p.font()
        font.setPixelSize(10)
        font.setBold(True)
        p.setFont(font)
        for rect, text in ((QRectF(2, self.height() - 17, 15, 15), str(self.index + 1)),
                           (self._close_rect(), "×")):
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(16, 16, 24, 190))
            p.drawEllipse(rect)
            p.setPen(Qt.white)
            p.drawText(rect, Qt.AlignCenter, text)
        p.setClipping(False)
        current = self.path == self.strip.current
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(c["accent" if current else "line"]), 2 if current else 1))
        p.drawRoundedRect(area, 8, 8)


class PostStrip(QWidget):
    selected = Signal(int)
    removed = Signal(int)
    make_cover = Signal(int)

    def __init__(self) -> None:
        super().__init__()
        self.tiles: list[_StripTile] = []
        self.locked = False
        self.current: Path | None = None
        self._grid = QGridLayout(self)
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setSpacing(5)
        self._grid.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        theme_notifier().changed.connect(self._repaint)

    def _repaint(self, *_) -> None:
        for t in self.tiles:
            t.update()

    def set_items(self, paths: list[Path], current: Path | None = None) -> None:
        self.current = current
        if [t.path for t in self.tiles] == list(paths):
            self._repaint()
            return
        for t in self.tiles:
            self._grid.removeWidget(t)
            t.hide()
            t.deleteLater()
        self.tiles = [_StripTile(i, Path(p), self) for i, p in enumerate(paths)]
        for i, t in enumerate(self.tiles):
            self._grid.addWidget(t, i // PER_ROW, i % PER_ROW)

    def set_locked(self, locked: bool) -> None:
        self.locked = locked
