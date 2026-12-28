"""Orta sütun: tuval, araç çubuğu, yazı satırı ve stil paneli."""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QFont, QFontMetrics, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QAbstractButton, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QMenu, QPushButton, QSlider,
    QVBoxLayout, QWidget,
)

from ...ui.theme import COLORS, theme_notifier
from ...ui.widgets import DropZone
from .edit import MIN_SCALE, RATIOS, STYLES, Crop, Text, printable, text_box
from .session import EditSession

HANDLE = 12
MARGIN = 18
RATIO_LABELS = {"1:1": "Kare (1:1)", "4:5": "Dikey (4:5)", "ozgun": "Özgün oran", "9:16": "Hikâye (9:16)"}
TEXT_COLORS = {"#FFFFFF": "Beyaz", "#1A1A22": "Siyah", "#C8283C": "Kırmızı", "#F2C14E": "Altın"}


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


class Canvas(QWidget):
    dropped = Signal(object)

    def __init__(self, session: EditSession) -> None:
        super().__init__()
        self.setObjectName("canvas")
        self.setAcceptDrops(True)
        self.setMouseTracking(True)
        self.setMinimumSize(260, 220)
        self.session = session
        self._view = self._inside = None
        self._view_key = self._inside_key = None
        self._compare = False
        self._drag = None
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(30)
        self._timer.timeout.connect(self.flush)
        self._wheel = QTimer(self)
        self._wheel.setSingleShot(True)
        self._wheel.setInterval(500)
        self._wheel.timeout.connect(session.commit)
        session.changed.connect(self._changed)
        session.opened.connect(self.flush)
        theme_notifier().changed.connect(self._repaint)
        self._changed()

    def _repaint(self, *_) -> None:
        self.update()

    def _changed(self) -> None:
        if not self._timer.isActive():
            self._timer.start()
        self.update()

    def flush(self) -> None:
        """Bekleyen çizimi hemen yapar."""
        s = self.session
        if s.photo is None:
            self._view = self._inside = self._view_key = self._inside_key = None
        else:
            r = s.recipe
            key = (s.photo, id(s._small), r.style, r.strength, r.light, r.contrast, r.vivid, r.turns)
            if key != self._view_key:
                self._view, self._view_key = s.view(), key
            key = (key, s.target, s.crop, s.text)
            if key != self._inside_key:
                self._inside, self._inside_key = s.preview_raw(), key
        self.update()

    # --- ölçüler ---
    def photo_rect(self) -> QRectF:
        w, h = self.session.view_size()
        k = min((self.width() - 2 * MARGIN) / w, (self.height() - 2 * MARGIN) / h)
        k = max(k, 0.01)
        return QRectF((self.width() - w * k) / 2, (self.height() - h * k) / 2, w * k, h * k)

    def crop_rect(self) -> QRectF:
        w, h = self.session.view_size()
        left, top, right, bottom = self.session.box()
        p = self.photo_rect()
        k = p.width() / w
        return QRectF(p.x() + left * k, p.y() + top * k, (right - left) * k, (bottom - top) * k)

    def text_rect(self) -> QRectF | None:
        r = self.crop_rect()
        width = 1000
        height = max(1, round(width * r.height() / r.width()))
        box = text_box((width, height), self.session.text)
        if box is None:
            return None
        k = r.width() / width
        return QRectF(r.x() + box[0] * k, r.y() + box[1] * k, (box[2] - box[0]) * k, (box[3] - box[1]) * k)

    def set_compare(self, on: bool) -> None:
        self._compare = bool(on) and self.session.photo is not None
        self.update()

    # --- çizim ---
    def paintEvent(self, event) -> None:
        c, p = COLORS, QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        if self.session.photo is None or self._view is None:
            p.setPen(QColor(c["muted"]))
            font = p.font()
            font.setPixelSize(15)
            p.setFont(font)
            p.drawText(self.rect().adjusted(30, 30, -30, -30), Qt.AlignCenter | Qt.TextWordWrap,
                       "Soldan bir fotoğraf seç\nya da fotoğrafı buraya sürükle")
            return
        photo, crop = self.photo_rect(), self.crop_rect()
        if self._compare:
            p.drawImage(photo, self.session.view(original=True))
            return
        p.drawImage(photo, self._view)
        outside = QPainterPath()
        outside.addRect(photo)
        inside = QPainterPath()
        inside.addRect(crop)
        shade = QColor(c["bg"])
        shade.setAlpha(185)
        p.fillPath(outside.subtracted(inside), shade)
        p.drawImage(crop, self._inside)
        p.setPen(QPen(QColor(255, 255, 255, 120), 1))
        for i in (1, 2):
            x, y = crop.x() + crop.width() * i / 3, crop.y() + crop.height() * i / 3
            p.drawLine(QPointF(x, crop.top()), QPointF(x, crop.bottom()))
            p.drawLine(QPointF(crop.left(), y), QPointF(crop.right(), y))
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(c["accent"]), 2))
        p.drawRect(crop)
        text = self.text_rect()
        if text is not None:
            p.setPen(QPen(QColor(c["accent"]), 1.5, Qt.DashLine))
            p.drawRect(text)
        p.setPen(QPen(QColor(c["accent"]), 2))
        p.setBrush(QColor("#FFFFFF"))
        for corner in self._corners(crop):
            p.drawRect(QRectF(corner.x() - HANDLE / 2, corner.y() - HANDLE / 2, HANDLE, HANDLE))

    @staticmethod
    def _corners(r: QRectF):
        return r.topLeft(), r.topRight(), r.bottomRight(), r.bottomLeft()

    # --- fare ---
    def _hit(self, pos: QPointF):
        crop = self.crop_rect()
        for i, corner in enumerate(self._corners(crop)):
            if (corner - pos).manhattanLength() <= HANDLE * 1.6:
                return "corner", i
        text = self.text_rect()
        if text is not None and text.contains(pos):
            return "text", None
        return ("crop", None) if crop.contains(pos) else (None, None)

    def mousePressEvent(self, event) -> None:
        if self.session.photo is None or event.button() != Qt.LeftButton:
            return
        pos = event.position()
        kind, corner = self._hit(pos)
        if kind:
            self.session.commit()
            self._drag = (kind, corner, pos, self.crop_rect(), self.text_rect())

    def mouseMoveEvent(self, event) -> None:
        if self.session.photo is None:
            return
        pos = event.position()
        if self._drag is None:
            kind, corner = self._hit(pos)
            shapes = {"corner": Qt.SizeFDiagCursor if corner in (0, 2) else Qt.SizeBDiagCursor,
                      "text": Qt.OpenHandCursor, "crop": Qt.SizeAllCursor}
            self.setCursor(shapes.get(kind, Qt.ArrowCursor))
            return
        kind, corner, start, crop, text = self._drag
        delta = pos - start
        if kind == "text":
            middle = text.center() + delta
            self.session.set_text(replace(
                self.session.text,
                x=_clamp((middle.x() - crop.x()) / crop.width(), 0, 1),
                y=_clamp((middle.y() - crop.y()) / crop.height(), 0, 1)))
        elif kind == "crop":
            self._place(crop.translated(delta))
        else:
            self._resize(crop, corner, pos)

    def _place(self, wanted: QRectF, scale: float | None = None) -> None:
        photo = self.photo_rect()
        half_w, half_h = wanted.width() / 2 / photo.width(), wanted.height() / 2 / photo.height()
        middle = wanted.center()
        cx = _clamp((middle.x() - photo.x()) / photo.width(), min(half_w, .5), max(1 - half_w, .5))
        cy = _clamp((middle.y() - photo.y()) / photo.height(), min(half_h, .5), max(1 - half_h, .5))
        old = self.session.crop
        self.session.set_crop(Crop(old.ratio, cx, cy, old.scale if scale is None else scale))

    def _largest_width(self) -> float:
        photo = self.photo_rect()
        ratio = RATIOS.get(self.session.crop.ratio) or photo.width() / photo.height()
        return min(photo.width(), photo.height() * ratio)

    def _resize(self, crop: QRectF, corner: int, pos: QPointF) -> None:
        photo, ratio = self.photo_rect(), crop.width() / crop.height()
        anchor = self._corners(crop)[(corner + 2) % 4]
        right, down = corner in (1, 2), corner in (2, 3)
        room_x = photo.right() - anchor.x() if right else anchor.x() - photo.left()
        room_y = photo.bottom() - anchor.y() if down else anchor.y() - photo.top()
        dx = (pos.x() - anchor.x()) * (1 if right else -1)
        dy = (pos.y() - anchor.y()) * (1 if down else -1)
        largest = self._largest_width()
        width = min(max(dx, dy * ratio, largest * MIN_SCALE), room_x, room_y * ratio, largest)
        height = width / ratio
        self._place(QRectF(anchor.x() if right else anchor.x() - width,
                           anchor.y() if down else anchor.y() - height, width, height),
                    _clamp(width / largest, MIN_SCALE, 1))

    def mouseReleaseEvent(self, event) -> None:
        if self._drag is not None:
            self._drag = None
            self.session.commit()

    def wheelEvent(self, event) -> None:
        if self.session.photo is None or not event.angleDelta().y():
            return
        crop = self.session.crop
        step = -0.05 if event.angleDelta().y() > 0 else 0.05
        self.session.set_crop(replace(crop, scale=_clamp(crop.scale + step, MIN_SCALE, 1)))
        self._wheel.start()

    # --- dosya bırakma ---
    def dragEnterEvent(self, event) -> None:
        if DropZone._image_files(event.mimeData()):
            event.acceptProposedAction()

    def dropEvent(self, event) -> None:
        files = DropZone._image_files(event.mimeData())
        if files:
            event.acceptProposedAction()
            self.dropped.emit(Path(files[0]))


class ToolBar(QFrame):
    def __init__(self, session: EditSession) -> None:
        super().__init__()
        self.setObjectName("toolBar")
        self.session = session
        self.crop_button = self._button("Kırp")
        menu = QMenu(self.crop_button)
        self.ratio_actions: dict[str, QAction] = {}
        for ratio, label in RATIO_LABELS.items():
            action = QAction(label, menu, checkable=True)
            action.setData(ratio)
            action.triggered.connect(self._ratio_chosen)
            menu.addAction(action)
            self.ratio_actions[ratio] = action
        self.crop_button.setMenu(menu)
        self.text_button = self._button("Yazı")
        self.text_button.setCheckable(True)
        self.rotate_button = self._button("Döndür")
        self.rotate_button.clicked.connect(self._rotate)
        self.undo_button = self._button("Geri al")
        self.undo_button.clicked.connect(session.undo)
        self.ai_button = self._button("Yapay zekâ")
        self.ai_button.setToolTip("Ürünü yeni bir sahneye taşı")
        self.ai_button.setEnabled(False)
        self.ai_button.hide()  # yapay zekâ eklentisi kurulunca görünür
        row = QHBoxLayout(self)
        row.setContentsMargins(5, 5, 5, 5)
        row.setSpacing(3)
        for b in (self.ai_button, self.crop_button, self.text_button, self.rotate_button, self.undo_button):
            row.addWidget(b)
        session.changed.connect(self._sync)
        self._sync()

    @staticmethod
    def _button(text: str) -> QPushButton:
        b = QPushButton(text)
        b.setObjectName("toolButton")
        b.setCursor(Qt.PointingHandCursor)
        return b

    def _sync(self) -> None:
        has, ratio = self.session.photo is not None, self.session.crop.ratio
        for b in (self.crop_button, self.text_button, self.rotate_button):
            b.setEnabled(has)
        self.undo_button.setEnabled(has and self.session.can_undo())
        self.crop_button.setText(f"Kırp: {RATIO_LABELS[ratio]}")
        for key, action in self.ratio_actions.items():
            action.setChecked(key == ratio)

    def _ratio_chosen(self, *_) -> None:
        self.session.set_ratio(self.sender().data())
        self._sync()

    def _rotate(self) -> None:
        self.session.set(turns=(self.session.recipe.turns + 1) % 4)
        self.session.commit()


class TextBar(QFrame):
    def __init__(self, session: EditSession) -> None:
        super().__init__()
        self.setObjectName("toolBar")
        self.session = session
        self._loading = False
        self.edit = QLineEdit()
        self.edit.setPlaceholderText("Görselin üstüne yaz… (ör. YENİ SEZON)")
        self.edit.setMaxLength(200)
        self.edit.setMinimumWidth(120)
        self.edit.textChanged.connect(self._typed)
        self.edit.editingFinished.connect(session.commit)
        self.size_slider = QSlider(Qt.Horizontal)
        self.size_slider.setRange(3, 20)
        self.size_slider.setFixedWidth(60)
        self.size_slider.setMinimumHeight(20)
        self.size_slider.setToolTip("Yazı boyu")
        self.size_slider.valueChanged.connect(self._sized)
        self.size_slider.sliderReleased.connect(session.commit)
        self.color_buttons: dict[str, QPushButton] = {}
        colors = QHBoxLayout()
        colors.setSpacing(4)
        for color, name in TEXT_COLORS.items():
            b = QPushButton()
            b.setObjectName("textColor")
            b.setFixedSize(22, 22)
            b.setCheckable(True)
            b.setToolTip(name)
            b.setProperty("color", color)
            b.clicked.connect(self._colored)
            colors.addWidget(b)
            self.color_buttons[color] = b
        self.plate = ToolBar._button("Zemin")
        self.plate.setProperty("tight", "true")
        self.plate.setCheckable(True)
        self.plate.setToolTip("Yazının arkasına renkli kutu koyar")
        self.plate.clicked.connect(self._plated)
        self.clear_button = ToolBar._button("×")
        self.clear_button.setToolTip("Yazıyı kaldır")
        self.clear_button.setProperty("tight", "true")
        self.clear_button.clicked.connect(self._cleared)
        self.hint = QLabel()
        self.hint.setObjectName("muted")
        self.hint.hide()
        row = QHBoxLayout()
        row.setSpacing(6)
        row.addWidget(self.edit, 1)
        row.addWidget(self.size_slider)
        row.addLayout(colors)
        row.addWidget(self.plate)
        row.addWidget(self.clear_button)
        col = QVBoxLayout(self)
        col.setContentsMargins(8, 6, 8, 6)
        col.setSpacing(4)
        col.addLayout(row)
        col.addWidget(self.hint)
        session.changed.connect(self._sync)
        theme_notifier().changed.connect(self._recolor)
        self._recolor()
        self._sync()

    def _recolor(self, *_) -> None:
        for color, b in self.color_buttons.items():
            b.setStyleSheet(
                f"QPushButton#textColor {{ background: {color}; border: 1px solid {COLORS['dash']};"
                f" border-radius: 11px; }}"
                f" QPushButton#textColor:checked {{ border: 3px solid {COLORS['accent']}; }}")

    def _sync(self) -> None:
        self._loading = True
        t = self.session.text
        if self.edit.text() != t.text:
            self.edit.setText(t.text)
        self.size_slider.setValue(round(t.size * 100))
        for color, b in self.color_buttons.items():
            b.setChecked(color == t.color)
        self.plate.setChecked(t.plate)
        dropped = printable(t.text) != " ".join(t.text.split())
        self.hint.setText("Emoji görselin üstünde çıkmaz; açıklamada kullanabilirsin." if dropped else "")
        self.hint.setVisible(dropped)
        self._loading = False

    def _change(self, commit: bool = True, **fields) -> None:
        if not self._loading:
            self.session.set_text(replace(self.session.text, **fields))
            if commit:
                self.session.commit()

    def _typed(self, text: str) -> None:
        self._change(False, text=text)

    def _sized(self, value: int) -> None:
        self._change(not self.size_slider.isSliderDown(), size=value / 100)

    def _colored(self) -> None:
        self._change(color=self.sender().property("color"))
        self._sync()

    def _plated(self, on: bool) -> None:
        self._change(plate=on)

    def _cleared(self) -> None:
        self._loading = True
        self.edit.clear()
        self._loading = False
        self._change(text="")


class StyleCard(QAbstractButton):
    def __init__(self, name: str) -> None:
        super().__init__()
        self.setText(name)
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumSize(60, 62)
        self.setMaximumHeight(62)
        self.image = None

    def sizeHint(self) -> QSize:
        return QSize(92, 62)

    def name_font(self) -> QFont:
        """Dar kartta ad sığana kadar küçülür."""
        font = QFont(self.font())
        font.setBold(True)
        for size in (11, 10, 9, 8):
            font.setPixelSize(size)
            if QFontMetrics(font).horizontalAdvance(self.text()) <= self.width() - 8:
                break
        return font

    def paintEvent(self, event) -> None:
        c, p = COLORS, QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        area = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        shape = QPainterPath()
        shape.addRoundedRect(area, 10, 10)
        p.setClipPath(shape)
        p.fillRect(area, QColor(c["soft"]))
        if self.image is not None:
            size = self.image.size().scaled(area.size().toSize(), Qt.KeepAspectRatioByExpanding)
            p.drawImage(QRectF(area.center().x() - size.width() / 2, area.center().y() - size.height() / 2,
                               size.width(), size.height()), self.image)
            shade = QLinearGradient(0, area.bottom() - 30, 0, area.bottom())
            shade.setColorAt(0, QColor(0, 0, 0, 0))
            shade.setColorAt(1, QColor(0, 0, 0, 200))
            p.fillRect(area.adjusted(0, area.height() - 30, 0, 0), shade)
        p.setFont(self.name_font())
        p.setPen(QColor("#FFFFFF" if self.image is not None else c["muted"]))
        p.drawText(area.adjusted(2, 0, -2, -5), Qt.AlignHCenter | Qt.AlignBottom, self.text())
        p.setClipping(False)
        if self.isChecked() or self.hasFocus():
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(c["accent"]), 3 if self.isChecked() else 1))
            p.drawRoundedRect(area, 10, 10)


class StylePanel(QFrame):
    add_clicked = Signal()

    def __init__(self, session: EditSession) -> None:
        super().__init__()
        self.setObjectName("stylePanel")
        self.session = session
        self._loading = False
        title = QLabel("Stil ve ışık")
        title.setObjectName("studioTitle")
        note = QLabel("Bilgisayarında çalışır, ücretsiz")
        note.setObjectName("muted")
        head = QHBoxLayout()
        head.addWidget(title, 1)
        head.addWidget(note)
        self.cards: dict[str, StyleCard] = {}
        cards = QHBoxLayout()
        cards.setSpacing(6)
        for key, name in STYLES.items():
            card = StyleCard(name)
            card.setProperty("style_key", key)
            card.clicked.connect(self._style_clicked)
            cards.addWidget(card, 1)
            self.cards[key] = card
        self.sliders: dict[str, QSlider] = {}
        self.values: dict[str, QLabel] = {}
        self._pause = QTimer(self)
        self._pause.setSingleShot(True)
        self._pause.setInterval(600)
        self._pause.timeout.connect(session.commit)
        grid = QGridLayout()
        grid.setHorizontalSpacing(22)
        grid.setVerticalSpacing(8)
        for i, (key, name) in enumerate((("strength", "Stil gücü"), ("light", "Işık"),
                                         ("contrast", "Kontrast"), ("vivid", "Canlılık"))):
            slider = QSlider(Qt.Horizontal)
            slider.setRange(0, 100)
            slider.setMinimumHeight(20)
            slider.setAccessibleName(name)
            slider.setProperty("field", key)
            slider.valueChanged.connect(self._slid)
            slider.sliderReleased.connect(session.commit)
            value = QLabel()
            value.setObjectName("muted")
            line = QHBoxLayout()
            line.addWidget(QLabel(name), 1)
            line.addWidget(value)
            cell = QVBoxLayout()
            cell.setSpacing(2)
            cell.addLayout(line)
            cell.addWidget(slider)
            grid.addLayout(cell, i // 2, i % 2)
            self.sliders[key], self.values[key] = slider, value
        self.add_button = QPushButton("Gönderiye ekle")
        self.add_button.setObjectName("primaryButton")
        self.add_button.clicked.connect(self.add_clicked)
        self.compare_button = QPushButton("Önce / sonra")
        self.compare_button.setToolTip("Basılı tut: asıl fotoğrafı gösterir")
        self.reset_button = QPushButton("Sıfırla")
        self.reset_button.clicked.connect(session.reset)
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(self.add_button)
        for b in (self.compare_button, self.reset_button):
            b.setObjectName("plainButton")
            row.addWidget(b)
        for b in (self.add_button, self.compare_button, self.reset_button):
            b.setCursor(Qt.PointingHandCursor)
        row.addStretch(1)
        col = QVBoxLayout(self)
        col.setContentsMargins(16, 12, 16, 14)
        col.setSpacing(10)
        col.addLayout(head)
        col.addLayout(cards)
        col.addLayout(grid)
        col.addLayout(row)
        self._turns = None
        session.changed.connect(self._sync)
        session.opened.connect(self._load_cards)
        self._load_cards()
        self._sync()

    def _load_cards(self) -> None:
        for key, card in self.cards.items():
            card.image = self.session.styled(key) if self.session.photo else None
            card.update()
        self._turns = self.session.recipe.turns

    def _sync(self) -> None:
        self._loading = True
        s, r = self.session, self.session.recipe
        has = s.photo is not None
        if has and self._turns != r.turns:
            self._load_cards()
        for key, card in self.cards.items():
            card.setEnabled(has)
            card.setChecked(key == r.style)
        for key, slider in self.sliders.items():
            slider.setEnabled(has and (key != "strength" or r.style in STYLES))
            slider.setValue(getattr(r, key))
            self.values[key].setText(str(getattr(r, key)))
        self.compare_button.setEnabled(has)
        self.reset_button.setEnabled(has)
        self._loading = False

    def set_state(self, in_post: bool, can_add: bool) -> None:
        self.add_button.setText("Gönderiyi güncelle" if in_post else "Gönderiye ekle")
        self.add_button.setEnabled(can_add)

    def _style_clicked(self) -> None:
        key = self.sender().property("style_key")
        if key == self.session.recipe.style:
            self.session.set(style="yok")
        else:
            # Ürünün rengi fazla değişmesin: renkli stiller ölçülü başlar.
            self.session.set(style=key, strength=100 if key == "siyah_beyaz" else 60)
        self.session.commit()
        self._sync()

    def _slid(self, value: int) -> None:
        if self._loading:
            return
        slider = self.sender()
        self.session.set(**{slider.property("field"): value})
        if not slider.isSliderDown():
            self._pause.start()
