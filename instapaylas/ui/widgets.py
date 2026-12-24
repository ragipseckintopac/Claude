"""Yeni arayüzün bileşenleri: bırakma alanı, küçük resim şeridi, önizleme, adım göstergesi."""
from __future__ import annotations

import html
from pathlib import Path

from PySide6.QtCore import QByteArray, QMimeData, QPoint, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QDrag, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from . import imageutil
from .imageutil import tr_upper
from .theme import COLORS, theme_notifier

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp"}
THUMB_W, THUMB_H = 104, 130
PREVIEW_W, PREVIEW_H = 336, 420
_DRAG_MIME = "application/x-instapaylas-index"

ICONS = {
    "upload": '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="17 8 12 3 7 8"/>'
    '<line x1="12" y1="3" x2="12" y2="15"/>',
    "heart": '<path d="M20.84 4.61a5.5 5.5 0 0 0-7.78 0L12 5.67l-1.06-1.06a5.5 5.5 0 0 0-7.78 7.78'
    'L12 21.23l8.84-8.84a5.5 5.5 0 0 0 0-7.78z"/>',
    "comment": '<path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9'
    'L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5'
    'a8.48 8.48 0 0 1 8 8v.5z"/>',
    "sun": '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41'
    'M2 12h2M20 12h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41"/>',
    "moon": '<path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><polyline points="12 7 12 12 15.5 14"/>',
    "pencil": '<path d="M17 3a2.83 2.83 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5L17 3z"/>',
    "trash": '<polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/>'
    '<path d="M10 11v6M14 11v6M9 6V4a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2"/>',
    "bookmark": '<path d="M19 21l-7-5-7 5V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2z"/>',
    "send": '<line x1="22" y1="2" x2="11" y2="13"/><polygon points="22 2 15 22 11 13 2 9 22 2"/>',
    "gear": '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1'
    '-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09'
    'A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06'
    'A1.65 1.65 0 0 0 4.68 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9'
    'a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06A1.65 1.65 0 0 0 9 4.68'
    'a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33'
    'l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9a1.65 1.65 0 0 0 1.51 1H21'
    'a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/>',
}


def svg_pixmap(name: str, size: int, color: str | None = None) -> QPixmap:
    color = color or COLORS["ink"]
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" '
        f'fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" '
        f'stroke-linejoin="round">{ICONS[name]}</svg>'
    )
    ratio = 2
    pix = QPixmap(size * ratio, size * ratio)
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    QSvgRenderer(QByteArray(svg.encode())).render(painter, QRectF(0, 0, size * ratio, size * ratio))
    painter.end()
    pix.setDevicePixelRatio(ratio)
    return pix


def load_pixmap(path: Path, max_side: int) -> QPixmap:
    return imageutil.load_pixmap(path, max_side)


def _cover(pix: QPixmap, w: int, h: int, dpr: float = 1.0) -> QPixmap:
    """Görseli w×h (mantıksal piksel) alanı dolduracak şekilde ölçekleyip ortadan kırpar.

    Yüksek çözünürlüklü ekranlarda net görünmesi için dpr katı kadar piksel üretilir.
    """
    if pix.isNull():
        return pix
    pw, ph = max(1, round(w * dpr)), max(1, round(h * dpr))
    scaled = pix.scaled(pw, ph, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
    out = scaled.copy((scaled.width() - pw) // 2, (scaled.height() - ph) // 2, pw, ph)
    out.setDevicePixelRatio(dpr)
    return out


def drop_target(src: int, insertion: int, count: int) -> int:
    """Özgün listedeki ekleme noktasını, kaynak çıkarıldıktan sonraki hedef sıraya çevirir."""
    dst = insertion - 1 if insertion > src else insertion
    return max(0, min(dst, count - 1))


def _repolish(widget: QWidget) -> None:
    widget.style().unpolish(widget)
    widget.style().polish(widget)


def section_label(text: str) -> QLabel:
    label = QLabel(tr_upper(text))
    label.setObjectName("sectionLabel")
    return label


class DropZone(QFrame):
    files_dropped = Signal(list)

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("dropZone")
        self.setAcceptDrops(True)
        self._enabled = True

        icon = QLabel()
        icon.setObjectName("dropIcon")
        icon.setFixedSize(44, 44)
        icon.setAlignment(Qt.AlignCenter)
        self._icon = icon
        self._recolor()
        theme_notifier().changed.connect(self._recolor)

        title = QLabel("Görselleri buraya sürükle")
        title.setStyleSheet("font-size: 14px; font-weight: 600; background: transparent;")
        sub = QLabel("JPEG, PNG, WebP · en fazla 10 görsel")
        sub.setObjectName("muted")
        sub.setStyleSheet("background: transparent;")
        texts = QVBoxLayout()
        texts.setSpacing(2)
        texts.addWidget(title)
        texts.addWidget(sub)

        self.button = QPushButton("Görsel Yükle")
        self.button.setObjectName("darkButton")
        self.button.setCursor(Qt.PointingHandCursor)

        row = QHBoxLayout(self)
        row.setContentsMargins(18, 16, 18, 16)
        row.setSpacing(16)
        row.addWidget(icon)
        row.addLayout(texts, 1)
        row.addWidget(self.button)

    def _recolor(self, *_):
        self._icon.setPixmap(svg_pixmap("upload", 22, COLORS["accent"]))

    def set_enabled_for_drop(self, enabled: bool) -> None:
        self._enabled = enabled
        self.button.setEnabled(enabled)

    @staticmethod
    def _image_files(mime: QMimeData) -> list[Path]:
        files = []
        for url in mime.urls():
            if not url.isLocalFile():
                continue
            path = Path(url.toLocalFile())
            if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES:
                files.append(path)
        return files

    def _set_active(self, active: bool) -> None:
        self.setProperty("dragActive", "true" if active else "false")
        _repolish(self)

    def dragEnterEvent(self, event) -> None:
        if self._enabled and self._image_files(event.mimeData()):
            event.acceptProposedAction()
            self._set_active(True)
        else:
            event.ignore()

    def dragLeaveEvent(self, event) -> None:
        self._set_active(False)

    def dropEvent(self, event) -> None:
        self._set_active(False)
        if not self._enabled:
            return
        files = self._image_files(event.mimeData())
        if files:
            self.files_dropped.emit(files)
            event.acceptProposedAction()


class _Thumb(QFrame):
    remove_clicked = Signal(int)
    clicked = Signal(int)

    def __init__(self, index: int, path: Path, strip: "ThumbnailStrip") -> None:
        super().__init__()
        self.index = index
        self.strip = strip
        self.setObjectName("thumb")
        self.setFixedSize(THUMB_W, THUMB_H)
        self.setCursor(Qt.OpenHandCursor)
        self._press: QPoint | None = None

        image = QLabel(self)
        image.setGeometry(1, 1, THUMB_W - 2, THUMB_H - 2)
        image.setAlignment(Qt.AlignCenter)
        image.setStyleSheet("background: transparent; border-radius: 9px;")
        pix = load_pixmap(path, 400)
        if pix.isNull():
            image.setText(path.name)
            image.setWordWrap(True)
        else:
            image.setPixmap(_cover(pix, THUMB_W - 2, THUMB_H - 2, strip.devicePixelRatioF()))
        self.setToolTip(path.name)

        number = QLabel(str(index + 1), self)
        number.setObjectName("thumbNumber")
        number.setAlignment(Qt.AlignCenter)
        number.setGeometry(6, 6, 20, 20)

        remove = QToolButton(self)
        self.remove_button = remove
        remove.setObjectName("remove_button")
        remove.setText("✕")
        remove.setToolTip("Kaldır")
        remove.setCursor(Qt.PointingHandCursor)
        remove.setGeometry(THUMB_W - 28, 6, 22, 22)
        remove.clicked.connect(lambda: self.remove_clicked.emit(self.index))

    def set_selected(self, selected: bool) -> None:
        self.setProperty("selected", "true" if selected else "false")
        _repolish(self)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self._press = event.position().toPoint()

    def mouseReleaseEvent(self, event) -> None:
        if self._press is not None:
            self.clicked.emit(self.index)
        self._press = None

    def mouseMoveEvent(self, event) -> None:
        if self._press is None or self.strip.locked:
            return
        if (event.position().toPoint() - self._press).manhattanLength() < QApplication.startDragDistance():
            return
        self._press = None
        mime = QMimeData()
        mime.setData(_DRAG_MIME, QByteArray(str(self.index).encode()))
        drag = QDrag(self)
        drag.setMimeData(mime)
        drag.setPixmap(self.grab())
        drag.setHotSpot(QPoint(THUMB_W // 2, THUMB_H // 2))
        drag.exec(Qt.MoveAction)
        return


class ThumbnailStrip(QWidget):
    removed = Signal(int)
    moved = Signal(int, int)
    selected = Signal(int)
    add_clicked = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setAcceptDrops(True)
        self.locked = False
        self._thumbs: list[_Thumb] = []
        self._row = QHBoxLayout(self)
        self._row.setContentsMargins(0, 0, 0, 0)
        self._row.setSpacing(12)
        self._row.setAlignment(Qt.AlignLeft)
        self.add_tile = QPushButton("+")
        self.add_tile.setObjectName("addTile")
        self.add_tile.setFixedSize(THUMB_W, THUMB_H)
        self.add_tile.setCursor(Qt.PointingHandCursor)
        self.add_tile.setToolTip("Görsel ekle")
        self.add_tile.clicked.connect(self.add_clicked)
        self._row.addWidget(self.add_tile)
        self.setMinimumHeight(THUMB_H)

    def set_images(self, paths: list[Path], selected: int = 0) -> None:
        for thumb in self._thumbs:
            self._row.removeWidget(thumb)
            thumb.deleteLater()
        self._thumbs = []
        for i, path in enumerate(paths):
            thumb = _Thumb(i, path, self)
            thumb.remove_clicked.connect(self._on_remove)
            thumb.clicked.connect(self._on_click)
            thumb.set_selected(i == selected)
            thumb.remove_button.setEnabled(not self.locked)
            self._row.insertWidget(i, thumb)
            self._thumbs.append(thumb)

    def set_selected(self, index: int) -> None:
        for i, thumb in enumerate(self._thumbs):
            thumb.set_selected(i == index)

    def set_locked(self, locked: bool) -> None:
        self.locked = locked
        self.add_tile.setEnabled(not locked)
        for thumb in self._thumbs:
            thumb.remove_button.setEnabled(not locked)
            thumb.setCursor(Qt.ArrowCursor if locked else Qt.OpenHandCursor)

    def _on_remove(self, index: int) -> None:
        if not self.locked:
            self.removed.emit(index)

    def _on_click(self, index: int) -> None:
        self.selected.emit(index)

    def move_item(self, src: int, dst: int) -> None:
        if self.locked or src == dst or not (0 <= src < len(self._thumbs)):
            return
        dst = max(0, min(dst, len(self._thumbs) - 1))
        if src != dst:
            self.moved.emit(src, dst)

    def _index_at(self, x: float) -> int:
        """Bırakma noktasının özgün listedeki ekleme sırası (0..n)."""
        for i, thumb in enumerate(self._thumbs):
            if x < thumb.geometry().center().x():
                return i
        return len(self._thumbs)

    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasFormat(_DRAG_MIME) and not self.locked:
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event) -> None:
        self.dragEnterEvent(event)

    def dropEvent(self, event) -> None:
        if not event.mimeData().hasFormat(_DRAG_MIME):
            return
        src = int(bytes(event.mimeData().data(_DRAG_MIME)).decode())
        dst = drop_target(src, self._index_at(event.position().x()), len(self._thumbs))
        event.acceptProposedAction()
        # Sürükleme bitmeden küçük resimler yeniden kurulmasın diye bir sonraki turda taşı.
        QTimer.singleShot(0, lambda: self.move_item(src, dst))


class PostPreview(QFrame):
    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("phone")
        self.setFixedWidth(PREVIEW_W + 2)

        avatar = QLabel()
        avatar.setFixedSize(32, 32)
        self._avatar = avatar
        name = QLabel()
        name.setStyleSheet("background: transparent;")
        self._name = name
        head = QHBoxLayout()
        head.setContentsMargins(14, 12, 14, 12)
        head.setSpacing(10)
        head.addWidget(avatar)
        head.addWidget(name, 1)

        self.image_label = QLabel()
        self.image_label.setFixedSize(PREVIEW_W, PREVIEW_H)
        self.image_label.setAlignment(Qt.AlignCenter)
        self.image_label.setObjectName("previewImage")
        self.page_badge = QLabel(self.image_label)
        self.page_badge.setObjectName("pageBadge")
        self.page_badge.setStyleSheet(
            "background: rgba(0,0,0,150); color: white; border-radius: 9px; font-size: 11px;"
        )
        self.page_badge.setAlignment(Qt.AlignCenter)

        actions = QHBoxLayout()
        actions.setContentsMargins(14, 10, 14, 2)
        actions.setSpacing(14)
        self._action_icons = []
        for icon in ("heart", "comment", "send"):
            lab = QLabel()
            lab.setStyleSheet("background: transparent;")
            actions.addWidget(lab)
            self._action_icons.append((lab, icon))
        actions.addStretch(1)
        self.dots = QLabel()
        self.dots.setStyleSheet("background: transparent;")
        actions.addWidget(self.dots)
        actions.addStretch(2)

        self.caption_label = QLabel()
        self.caption_label.setWordWrap(True)
        self.caption_label.setTextFormat(Qt.RichText)
        self.caption_label.setStyleSheet("background: transparent; font-size: 13px;")
        self.caption_label.setContentsMargins(14, 4, 14, 14)
        self.caption_label.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)

        col = QVBoxLayout(self)
        col.setContentsMargins(1, 1, 1, 1)
        col.setSpacing(0)
        col.addLayout(head)
        col.addWidget(self.image_label)
        col.addLayout(actions)
        col.addWidget(self.caption_label)
        col.addStretch(1)
        self._image_key: tuple | None = None
        self._last = ([], 0, "")
        self._recolor()
        theme_notifier().changed.connect(self._recolor)

    def _recolor(self, *_) -> None:
        self._avatar.setStyleSheet(
            f"background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {COLORS['lilac']},"
            f" stop:1 {COLORS['peri']}); border-radius: 16px; border: 2px solid {COLORS['accent']};"
        )
        self._name.setText(
            "<b>%s</b><br><span style='color:%s;font-size:11px'>Şimdi</span>" % (html.escape(getattr(self, "brand_user", "seckinbutika")), COLORS["muted"])
        )
        self.image_label.setStyleSheet(
            f"QLabel#previewImage {{ background: {COLORS['soft']}; color: {COLORS['muted']}; }}"
        )
        for lab, icon in self._action_icons:
            lab.setPixmap(svg_pixmap(icon, 22))
        self.show_post(*self._last)

    def show_post(self, paths: list[Path], index: int, caption: str) -> None:
        self._last = (list(paths), index, caption)
        n = len(paths)
        if n == 0:
            self._image_key = None
            self.image_label.setPixmap(QPixmap())
            self.image_label.setText("Görsel seçilmedi")
            self.page_badge.hide()
            self.dots.setText("")
        else:
            index = max(0, min(index, n - 1))
            dpr = self.devicePixelRatioF()
            key = (str(paths[index]), dpr)
            if key != self._image_key:
                self._image_key = key
                pix = load_pixmap(paths[index], 1200)
                if pix.isNull():
                    self.image_label.setPixmap(QPixmap())
                    self.image_label.setText(paths[index].name)
                else:
                    self.image_label.setText("")
                    self.image_label.setPixmap(_cover(pix, PREVIEW_W, PREVIEW_H, dpr))
            if n > 1:
                self.page_badge.setText(f"{index + 1}/{n}")
                self.page_badge.adjustSize()
                self.page_badge.resize(self.page_badge.width() + 12, 20)
                self.page_badge.move(PREVIEW_W - self.page_badge.width() - 10, 10)
                self.page_badge.show()
                dots = "".join(
                    f"<span style='color:{COLORS['accent'] if i == index else COLORS['dash']};font-size:14px'>●</span>"
                    for i in range(n)
                )
                self.dots.setText(dots)
            else:
                self.page_badge.hide()
                self.dots.setText("")
        text = caption.replace("\n", " ").strip()
        short = text if len(text) <= 90 else text[:88].rstrip() + "…"
        more = (
            f" <span style='color:{COLORS['muted']}'>devamı</span>" if len(text) > 90 else ""
        )
        self.caption_label.setText(
            f"<b>{html.escape(getattr(self, 'brand_user', 'seckinbutika'))}</b> {html.escape(short)}{more}" if text else
            f"<span style='color:{COLORS['muted']}'>Açıklama burada görünecek</span>"
        )


class StepIndicator(QWidget):
    LABELS = ("Hazırlanıyor", "Yükleniyor", "Paylaşılıyor")

    def __init__(self) -> None:
        super().__init__()
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        self._circles: list[QLabel] = []
        self._texts: list[QLabel] = []
        for i, text in enumerate(self.LABELS):
            if i:
                line = QFrame()
                line.setObjectName("stepLine")
                line.setFixedSize(28, 2)
                row.addWidget(line)
            circle = QLabel(str(i + 1))
            circle.setObjectName("stepCircle")
            circle.setFixedSize(22, 22)
            circle.setAlignment(Qt.AlignCenter)
            label = QLabel(text)
            label.setObjectName("stepText")
            row.addWidget(circle)
            row.addWidget(label)
            self._circles.append(circle)
            self._texts.append(label)
        self.stage = 0

    @staticmethod
    def stage_for_message(message: str) -> int:
        for stage, word in enumerate(StepIndicator.LABELS, start=1):
            if message.startswith(word):
                return stage
        return 0

    def set_stage(self, stage: int) -> None:
        self.stage = stage
        for i, (circle, label) in enumerate(zip(self._circles, self._texts), start=1):
            if stage == 4 or stage > i:
                state, mark = "done", "✓"
            elif stage == i:
                state, mark = "now", str(i)
            else:
                state, mark = "todo", str(i)
            circle.setText(mark)
            for widget in (circle, label):
                widget.setProperty("state", state)
                _repolish(widget)
