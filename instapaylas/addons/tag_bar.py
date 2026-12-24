"""Etiket grupları düğme satırı: açıklama kutusunun altında, tek tıkla sona ekleme."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..ui.imageutil import count_hashtags
from ..ui.theme import COLORS, theme_notifier
from .tag_groups import TagGroupStore, merge

MAX_HASHTAGS = 30
NOTHING_NEW = "Bu gruptaki her şey açıklamada zaten var."


def ask_over_limit(parent) -> bool:
    box = QMessageBox(parent)
    box.setWindowTitle("Etiket sınırı")
    box.setText(
        f"Bu grupla etiket sayısı {MAX_HASHTAGS}'u geçiyor. "
        f"Instagram en fazla {MAX_HASHTAGS} etikete izin verir."
    )
    yes = box.addButton("Yine de ekle", QMessageBox.AcceptRole)
    no = box.addButton("Vazgeç", QMessageBox.RejectRole)
    box.setDefaultButton(no)
    box.setEscapeButton(no)
    box.exec()
    return box.clickedButton() is yes


def confirm_delete(parent, name: str) -> bool:
    box = QMessageBox(parent)
    box.setWindowTitle("Sil")
    box.setText(f"“{name}” grubu silinsin mi?")
    yes = box.addButton("Sil", QMessageBox.DestructiveRole)
    no = box.addButton("Vazgeç", QMessageBox.RejectRole)
    box.setDefaultButton(no)
    box.setEscapeButton(no)
    box.exec()
    return box.clickedButton() is yes


def inform(parent, text: str) -> None:
    QMessageBox.warning(parent, "Etiket grubu", text)


class GroupDialog(QDialog):
    def __init__(self, name: str = "", text: str = "", parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Etiket grubu")
        self.resize(440, 300)
        self.name_edit = QLineEdit(name)
        self.name_edit.setPlaceholderText("Örn. Mağaza")
        self.text_edit = QPlainTextEdit(text)
        self.text_edit.setPlaceholderText("#seckinbutika #yenisezon\nSipariş için DM 📩")
        buttons = QDialogButtonBox()
        save = buttons.addButton("Kaydet", QDialogButtonBox.AcceptRole)
        cancel = buttons.addButton("Vazgeç", QDialogButtonBox.RejectRole)
        save.clicked.connect(self.accept)
        cancel.clicked.connect(self.reject)
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("Ad"))
        lay.addWidget(self.name_edit)
        lay.addWidget(QLabel("İçerik (etiketler ve sabit cümleler)"))
        lay.addWidget(self.text_edit, 1)
        lay.addWidget(buttons)


def edit_group(parent, name: str, text: str) -> tuple[str, str] | None:
    dialog = GroupDialog(name, text, parent)
    try:
        if dialog.exec():
            return dialog.name_edit.text(), dialog.text_edit.toPlainText()
        return None
    finally:
        dialog.deleteLater()


class TagBar(QWidget):
    def __init__(self, window, store: TagGroupStore | None = None) -> None:
        super().__init__()
        self.setObjectName("tagRow")
        self.window_ = window
        self.store = store or TagGroupStore()
        self.buttons: dict[str, QPushButton] = {}

        self._chips = QWidget()
        self._chips.setObjectName("tagChips")
        self._chip_layout = QHBoxLayout(self._chips)
        self._chip_layout.setContentsMargins(0, 0, 0, 0)
        self._chip_layout.setSpacing(6)
        self._chip_layout.addStretch(1)
        self._scroll = QScrollArea()
        self._scroll.setObjectName("tagScroll")
        self._scroll.setFrameShape(QFrame.NoFrame)
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self._scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._scroll.setWidget(self._chips)
        self._scroll.setFixedHeight(40)

        self.add_button = QPushButton()
        self.add_button.setObjectName("tagAdd")
        self.add_button.setToolTip("Yeni etiket grubu")
        self.add_button.setCursor(Qt.PointingHandCursor)
        self.add_button.clicked.connect(self.create)

        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)
        row.addWidget(self._scroll, 1)
        row.addWidget(self.add_button)

        self.refresh()
        self._recolor()
        theme_notifier().changed.connect(self._recolor)
        window.busy_changed.connect(self._set_busy)

    # --- görünüm ---
    def _recolor(self, *_) -> None:
        c = COLORS
        self.setStyleSheet(
            f"QWidget#tagRow QPushButton {{ border-radius: 13px; padding: 4px 12px;"
            f" background: {c['accent_soft']}; color: {c['accent']};"
            f" border: 1px solid {c['line']}; min-height: 18px; }}"
            f" QWidget#tagRow QPushButton:hover {{ border-color: {c['accent']}; }}"
            f" QWidget#tagRow QPushButton:disabled {{ color: {c['muted']};"
            f" background: {c['soft']}; }}"
            f" QWidget#tagChips, QScrollArea#tagScroll {{ background: transparent; }}"
        )

    def refresh(self) -> None:
        for btn in self.buttons.values():
            self._chip_layout.removeWidget(btn)
            btn.deleteLater()
        self.buttons = {}
        groups = self.store.list()
        busy = bool(getattr(self.window_, "_busy", False))
        for i, group in enumerate(groups):
            btn = QPushButton(group.name)
            btn.setToolTip(group.text)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setContextMenuPolicy(Qt.CustomContextMenu)
            btn.setProperty("group_id", group.id)
            btn.clicked.connect(self._clicked)
            btn.customContextMenuRequested.connect(self._menu)
            btn.setEnabled(not busy)
            self._chip_layout.insertWidget(i, btn)
            self.buttons[group.id] = btn
        self._scroll.setVisible(bool(groups))
        self.add_button.setText("+" if groups else "+ Etiket grubu")
        self.add_button.setEnabled(not busy)

    def _set_busy(self, busy: bool) -> None:
        for btn in self.buttons.values():
            btn.setEnabled(not busy)
        self.add_button.setEnabled(not busy)

    # --- işlemler ---
    def _clicked(self) -> None:
        gid = self.sender().property("group_id")
        if gid:
            self.apply(gid)

    def _menu(self, pos) -> None:
        btn = self.sender()
        gid = btn.property("group_id")
        menu = QMenu(btn)
        edit = menu.addAction("Düzenle")
        delete = menu.addAction("Sil")
        chosen = menu.exec(btn.mapToGlobal(pos))
        if chosen is edit:
            self.edit(gid)
        elif chosen is delete:
            self.remove(gid)

    def _group(self, gid):
        return next((g for g in self.store.list() if g.id == gid), None)

    def apply(self, group_id: str) -> bool:
        group = self._group(group_id)
        if group is None or getattr(self.window_, "_busy", False):
            return False
        edit = self.window_.caption_edit
        current = edit.toPlainText()
        new_text, _ = merge(current, group.text)
        if new_text == current:
            self.window_.status_label.setText(NOTHING_NEW)
            return False
        if count_hashtags(new_text) > MAX_HASHTAGS and not ask_over_limit(self.window_):
            return False
        edit.setPlainText(new_text)
        cursor = edit.textCursor()
        cursor.movePosition(QTextCursor.End)
        edit.setTextCursor(cursor)
        edit.setFocus()
        return True

    def _ask_and_save(self, name: str, text: str, save) -> bool:
        while True:
            answer = edit_group(self.window_, name, text)
            if answer is None:
                return False
            name, text = answer
            try:
                save(name, text)
            except (ValueError, OSError) as exc:
                inform(self.window_, str(exc) if isinstance(exc, ValueError)
                       else "Etiket grubu kaydedilemedi.")
                continue
            self.refresh()
            return True

    def create(self) -> None:
        self._ask_and_save("", "", self.store.add)

    def edit(self, group_id: str) -> None:
        group = self._group(group_id)
        if group is None:
            return
        self._ask_and_save(group.name, group.text,
                           lambda n, t: self.store.update(group_id, n, t))

    def remove(self, group_id: str) -> None:
        group = self._group(group_id)
        if group is not None and confirm_delete(self.window_, group.name):
            try:
                self.store.delete(group_id)
            except OSError:
                inform(self.window_, "Etiket grubu silinemedi.")
        self.refresh()


def install(window) -> TagBar:
    bar = TagBar(window)
    card_layout = window.caption_edit.parentWidget().layout()
    card_layout.insertWidget(card_layout.count() - 1, bar)
    if bar.store.warning:
        window.status_label.setText(bar.store.warning)
    return bar
