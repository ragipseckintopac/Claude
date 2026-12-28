"""Marka penceresi: logo, renkler, yazı tipi ve sabit satır. Hesap başına bir kez doldurulur."""
from __future__ import annotations

from PIL import Image
from PySide6.QtCore import QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QButtonGroup, QCheckBox, QColorDialog, QDialog, QFileDialog, QGridLayout, QHBoxLayout, QLineEdit, QVBoxLayout,
)

from ...ui.theme import COLORS, theme_notifier
from ..ai.dialog import ImagePane, _button, _label
from ..studio.edit import EditError
from . import fonts
from .kit import Brand, BrandStore, open_logo, plain_background, suggest_colors
from .layouts import Post, draw
from .message import TOPICS
from .paint import DoesNotFit, plain

COLOR_NAMES = {"dark": "Koyu renk", "light": "Açık renk", "accent": "Vurgu rengi"}
FILES = "Görseller (*.png *.jpg *.jpeg *.webp)"


def pick_color(color: str, title: str, parent) -> str | None:
    chosen = QColorDialog.getColor(QColor(color), parent, title)
    return chosen.name() if chosen.isValid() else None


def _dot(color: str) -> QIcon:
    pix = QPixmap(36, 36)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(QColor(COLORS["line"]))
    p.setBrush(QColor(color))
    p.drawEllipse(2, 2, 32, 32)
    p.end()
    return QIcon(pix)


class BrandDialog(QDialog):
    saved = Signal(object)  # Brand

    def __init__(self, store: BrandStore, profile_id: str, name: str, parent=None) -> None:
        super().__init__(parent)
        fonts.load()
        self.store, self.profile_id = store, profile_id
        brand = store.get(profile_id) or Brand(name)
        self.colors = {k: getattr(brand, k) for k in COLOR_NAMES}
        self._by_hand: set[str] = set() if store.get(profile_id) is None else set(COLOR_NAMES)
        self._old_logo = brand.logo
        self._raw: Image.Image | None = None  # yeni seçilen logo
        self._clear: Image.Image | None = None  # fonu saydam hâli
        self.setWindowTitle("Marka")
        self.setMinimumWidth(760)

        self.logo_button = _button("Logo seç…", "ghostButton", self._choose_logo)
        self.remove_button = _button("Logoyu kaldır", "ghostButton", self._remove_logo)
        self.clear_check = QCheckBox("Logonun fonunu saydam yap")
        self.clear_check.toggled.connect(self._redraw)
        self.name_edit = QLineEdit(brand.name)
        self.name_edit.setMaxLength(40)
        self.line_edit = QLineEdit(brand.line)
        self.line_edit.setMaxLength(60)
        self.line_edit.setPlaceholderText("Sipariş için DM · telefon · adres")
        self.color_buttons = {}
        for key, title in COLOR_NAMES.items():
            b = _button(title, "ghostButton", self._color_clicked)
            b.setProperty("key", key)
            b.setIconSize(QSize(18, 18))
            self.color_buttons[key] = b
        self.suggest_button = _button("Renkleri logodan al", "ghostButton", self._suggest_all)
        self.font_group, self.font_buttons = QButtonGroup(self), {}
        for key, title in fonts.STYLES.items():
            b = _button(title, "ghostButton", self._redraw)
            b.setCheckable(True)
            b.setFont(fonts.font(key, "display", 17))
            self.font_group.addButton(b)
            self.font_buttons[key] = b
        self.font_buttons[brand.font].setChecked(True)

        form = QGridLayout()
        form.setHorizontalSpacing(10)
        form.setVerticalSpacing(9)
        logo_row, color_row, font_row = QHBoxLayout(), QHBoxLayout(), QHBoxLayout()
        for row, widgets in ((logo_row, (self.logo_button, self.remove_button)),
                             (color_row, self.color_buttons.values()), (font_row, self.font_buttons.values())):
            row.setSpacing(6)
            for w in widgets:
                row.addWidget(w)
            row.addStretch(1)
        for title, item in (("Logo", logo_row), ("", self.clear_check), ("Mağaza adı", self.name_edit),
                            ("Renkler", color_row), ("", self.suggest_button), ("Yazı tipi", font_row),
                            ("Sabit satır", self.line_edit)):
            i = form.rowCount()
            head = _label()
            head.setText(title)
            head.setWordWrap(False)
            form.addWidget(head, i, 0)
            if isinstance(item, QHBoxLayout):
                form.addLayout(item, i, 1)
            else:
                form.addWidget(item, i, 1, Qt.AlignmentFlag.AlignLeft if item is self.suggest_button
                               else Qt.AlignmentFlag(0))
        form.setRowStretch(form.rowCount(), 1)
        self.sample = ImagePane("")
        self.sample.setMinimumSize(230, 290)
        top = QHBoxLayout()
        top.setSpacing(18)
        top.addLayout(form, 3)
        top.addWidget(self.sample, 2)

        info = _label()
        info.setText("Bu bilgiler yalnızca bu Instagram hesabı için saklanır ve bilgisayarından çıkmaz. "
                     "Logon yoksa mağaza adın yazılır.")
        self.message_label = _label("aiMessage")
        self.message_label.hide()
        self.cancel_button = _button("Vazgeç", "ghostButton", self.reject)
        self.save_button = _button("Kaydet", "accentButton", self._save)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        buttons.addWidget(self.cancel_button)
        buttons.addWidget(self.save_button)
        col = QVBoxLayout(self)
        col.setContentsMargins(22, 16, 22, 16)
        col.setSpacing(12)
        col.addLayout(top, 1)
        col.addWidget(info)
        col.addWidget(self.message_label)
        col.addLayout(buttons)

        self._timer = QTimer(self, singleShot=True, interval=150)
        self._timer.timeout.connect(self._draw_sample)
        self.name_edit.textChanged.connect(self._redraw)
        self.line_edit.textChanged.connect(self._redraw)
        theme_notifier().changed.connect(self._recolor)
        self._recolor()
        self._sync()
        self._draw_sample()

    def _recolor(self, *_) -> None:
        self.message_label.setStyleSheet(f"QLabel#aiMessage {{ color: {COLORS['danger']}; }}")
        self._dots()

    def _dots(self) -> None:
        for key, b in self.color_buttons.items():
            b.setIcon(_dot(self.colors[key]))

    def _error(self, text: str) -> None:
        self.message_label.setText(text)
        self.message_label.setVisible(bool(text))

    # --- logo ---
    def _new_logo(self) -> Image.Image | None:
        return self._clear if self._clear is not None and self.clear_check.isChecked() else self._raw

    def _logo(self):
        new = self._new_logo()
        return new if new is not None else self._old_logo

    def _choose_logo(self, *_) -> None:
        path, _filter = QFileDialog.getOpenFileName(self, "Logo seç", "", FILES)
        if path:
            self.load_logo(path)

    def load_logo(self, path) -> None:
        self._error("")
        try:
            raw = open_logo(path)
        except EditError as exc:
            self._error(str(exc))
            return
        self._raw, self._clear = raw, plain_background(raw)
        self.clear_check.setChecked(self._clear is not None)
        self._suggest(self._by_hand)
        self._sync()

    def _remove_logo(self, *_) -> None:
        self._raw = self._clear = self._old_logo = None
        self._sync()

    def _sync(self) -> None:
        has = self._logo() is not None
        self.remove_button.setVisible(has)
        self.suggest_button.setVisible(has)
        self.clear_check.setVisible(self._clear is not None)
        self._redraw()

    # --- renkler ---
    def _suggest(self, keep: set[str]) -> None:
        logo = self._clear if self._clear is not None else self._raw or self._old_logo
        try:
            logo = logo if isinstance(logo, Image.Image) else open_logo(logo)
        except EditError as exc:
            self._error(str(exc))
            return
        for key, color in zip(("dark", "light", "accent"), suggest_colors(logo)):
            if key not in keep:
                self.colors[key] = color
        self._dots()

    def _suggest_all(self, *_) -> None:
        self._by_hand = set()
        self._suggest(set())
        self._redraw()

    def _color_clicked(self, *_) -> None:
        key = self.sender().property("key")
        color = pick_color(self.colors[key], COLOR_NAMES[key], self)
        if color:
            self.colors[key] = color
            self._by_hand.add(key)
            self._dots()
            self._redraw()

    # --- örnek ve kayıt ---
    def brand(self) -> Brand:
        font = next(k for k, b in self.font_buttons.items() if b.isChecked())
        return Brand(" ".join(self.name_edit.text().split()), **self.colors, font=font,
                     line=" ".join(self.line_edit.text().split()), logo=self._logo())

    def _redraw(self, *_) -> None:
        self._timer.start()

    def _draw_sample(self) -> None:
        topic = TOPICS[0]
        try:
            self.sample.set_image(draw("yazi", self.brand(), Post(topic.key, topic.sample), "feed").image)
        except DoesNotFit:
            self.sample.set_image(None, "Mağaza adı ya da sabit satır sığmadı. Kısalt.")

    def _save(self, *_) -> None:
        self._error("")
        if not plain(self.brand().name) and self._logo() is None:
            self._error("Mağaza adını yaz ya da logo seç.")
            return
        try:
            brand = self.store.save(self.profile_id, self.brand(), logo=self._new_logo(),
                                    keep_logo=self._old_logo is not None)
        except OSError:
            self._error("Marka kaydedilemedi; diskte yer olduğunu kontrol et.")
            return
        self.saved.emit(brand)
        self.accept()
