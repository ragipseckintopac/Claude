"""Kayıtlı açıklamalar paneli ve açıklama düzenleme penceresi."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from ..captions import CaptionStore
from ..publisher import MAX_CAPTION
from .theme import theme_notifier
from .widgets import svg_pixmap

REPLACE, APPEND, CANCEL = "Değiştir", "Sona ekle", "Vazgeç"


def ask_replace_or_append(parent) -> str:
    box = QMessageBox(parent)
    box.setWindowTitle("Açıklama")
    box.setText("Açıklama kutusunda yazı var. Seçtiğin açıklama ne yapılsın?")
    replace = box.addButton(REPLACE, QMessageBox.AcceptRole)
    append = box.addButton(APPEND, QMessageBox.AcceptRole)
    cancel = box.addButton(CANCEL, QMessageBox.RejectRole)
    box.setDefaultButton(cancel)
    box.setEscapeButton(cancel)
    box.exec()
    clicked = box.clickedButton()
    return REPLACE if clicked is replace else APPEND if clicked is append else CANCEL


def confirm_delete(parent, what: str) -> bool:
    box = QMessageBox(parent)
    box.setWindowTitle("Sil")
    box.setText(f"{what} silinsin mi? Bu işlem geri alınamaz.")
    yes = box.addButton("Sil", QMessageBox.DestructiveRole)
    no = box.addButton("Vazgeç", QMessageBox.RejectRole)
    box.setDefaultButton(no)
    box.setEscapeButton(no)
    box.exec()
    return box.clickedButton() is yes


def preview_text(text: str, lines: int = 2, limit: int = 120) -> str:
    short = "\n".join(text.splitlines()[:lines])
    if len(short) > limit:
        short = short[:limit - 1].rstrip() + "…"
    elif short != text:
        short += "…"
    return short


class CaptionEditDialog(QDialog):
    def __init__(self, text: str = "", current: str = "", parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Açıklama")
        self.resize(480, 320)
        self._current = current
        self.text_edit = QPlainTextEdit(text)
        self.text_edit.setPlaceholderText("Açıklamayı yaz…")
        self.counter_label = QLabel()
        self.counter_label.setObjectName("muted")
        self.use_current_button = QPushButton("Kutudakini kullan")
        self.use_current_button.setObjectName("ghostButton")
        self.use_current_button.setEnabled(bool(current.strip()))
        self.use_current_button.clicked.connect(lambda: self.text_edit.setPlainText(self._current))
        buttons = QDialogButtonBox()
        save = buttons.addButton("Kaydet", QDialogButtonBox.AcceptRole)
        save.setObjectName("accentButton")
        buttons.addButton("Vazgeç", QDialogButtonBox.RejectRole)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        row = QHBoxLayout()
        row.addWidget(self.use_current_button)
        row.addStretch(1)
        row.addWidget(self.counter_label)
        lay = QVBoxLayout(self)
        lay.addWidget(self.text_edit, 1)
        lay.addLayout(row)
        lay.addWidget(buttons)
        self.text_edit.textChanged.connect(self._count)
        self._count()

    def _count(self) -> None:
        self.counter_label.setText(f"{len(self.text_edit.toPlainText())} / {MAX_CAPTION}")

    def result_text(self) -> str:
        return self.text_edit.toPlainText()


class _Row(QWidget):
    def __init__(self, panel: "CaptionsPanel", cap_id: str) -> None:
        super().__init__()
        self.edit_button = QToolButton()
        self.delete_button = QToolButton()
        for b, tip in ((self.edit_button, "Düzenle"), (self.delete_button, "Sil")):
            b.setObjectName("iconButton")
            b.setToolTip(tip)
            b.setCursor(Qt.PointingHandCursor)
            b.setFixedSize(30, 30)
            b.setVisible(False)
        self.edit_button.setIcon(QIcon(svg_pixmap("pencil", 14)))
        self.delete_button.setIcon(QIcon(svg_pixmap("trash", 14)))
        self.edit_button.clicked.connect(lambda: panel.edit(cap_id))
        self.delete_button.clicked.connect(lambda: panel.remove(cap_id))
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 6, 0)
        lay.addStretch(1)
        lay.addWidget(self.edit_button)
        lay.addWidget(self.delete_button)
        self.setAttribute(Qt.WA_TranslucentBackground)

    def enterEvent(self, event) -> None:
        self.edit_button.setVisible(True)
        self.delete_button.setVisible(True)
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self.edit_button.setVisible(False)
        self.delete_button.setVisible(False)
        super().leaveEvent(event)


class CaptionsPanel(QFrame):
    chosen = Signal(str)

    def __init__(self, store: CaptionStore, parent=None, current_text=lambda: "") -> None:
        super().__init__(parent)
        self.store = store
        self._current_text = current_text
        self.setMinimumWidth(300)
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Kayıtlı açıklamalarda ara…")
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.textChanged.connect(self.refresh)
        self.new_button = QPushButton("+ Yeni")
        self.new_button.setObjectName("ghostButton")
        self.new_button.setCursor(Qt.PointingHandCursor)
        self.new_button.clicked.connect(self.create)
        self.list_widget = QListWidget()
        self.list_widget.setWordWrap(True)
        self.list_widget.setMouseTracking(True)
        self.list_widget.itemClicked.connect(
            lambda item: self.chosen.emit(item.data(Qt.UserRole))
        )
        self.empty_label = QLabel("Henüz kayıtlı açıklama yok. Paylaştığın açıklamalar buraya eklenir.")
        self.empty_label.setObjectName("muted")
        self.empty_label.setWordWrap(True)
        top = QHBoxLayout()
        top.addWidget(self.search_edit, 1)
        top.addWidget(self.new_button)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        lay.addLayout(top)
        lay.addWidget(self.list_widget, 1)
        lay.addWidget(self.empty_label)
        theme_notifier().changed.connect(self.refresh)
        self.refresh()

    def refresh(self, *_) -> None:
        self.list_widget.clear()
        items = self.store.list(self.search_edit.text())
        for cap in items:
            item = QListWidgetItem(preview_text(cap.text))
            item.setData(Qt.UserRole, cap.id)
            item.setToolTip(cap.text)
            self.list_widget.addItem(item)
            self.list_widget.setItemWidget(item, _Row(self, cap.id))
        self.empty_label.setVisible(not items)

    def create(self) -> None:
        dialog = CaptionEditDialog("", self._current_text(), self)
        if dialog.exec() == QDialog.Accepted:
            self.store.add(dialog.result_text())
            self.refresh()

    def edit(self, cap_id: str) -> None:
        cap = next((c for c in self.store.list() if c.id == cap_id), None)
        if cap is None:
            return
        dialog = CaptionEditDialog(cap.text, self._current_text(), self)
        if dialog.exec() == QDialog.Accepted:
            try:
                self.store.update(cap_id, dialog.result_text())
            except ValueError as exc:
                QMessageBox.information(self, "Açıklama", str(exc))
            self.refresh()

    def remove(self, cap_id: str) -> None:
        if confirm_delete(self, "Bu açıklama"):
            self.store.delete(cap_id)
        self.refresh()
