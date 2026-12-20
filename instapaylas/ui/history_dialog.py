"""Geçmiş penceresi: küçük resimli paylaşımlar, Hemen paylaş, Düzenle ve paylaş, Sil."""
from __future__ import annotations

import html
from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from ..history import HistoryEntry, HistoryStore
from . import captions_panel as cp
from .imageutil import load_pixmap
from .theme import theme_notifier
from .widgets import _cover, svg_pixmap

THUMB_W, THUMB_H = 72, 90
MONTHS = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"]


def confirm_replace(parent) -> bool:
    box = QMessageBox(parent)
    box.setWindowTitle("Düzenle ve paylaş")
    box.setText("Ekrandaki görseller ve açıklama bu kayıtla değiştirilsin mi?")
    yes = box.addButton("Değiştir", QMessageBox.AcceptRole)
    no = box.addButton("Vazgeç", QMessageBox.RejectRole)
    box.setDefaultButton(no)
    box.setEscapeButton(no)
    box.exec()
    return box.clickedButton() is yes


def inform(parent, text: str) -> None:
    QMessageBox.information(parent, "Geçmiş", text)


def _parse(iso: str) -> datetime | None:
    try:
        return datetime.fromisoformat(iso)
    except ValueError:
        return None


def relative_time(iso: str, now: datetime | None = None) -> str:
    when = _parse(iso)
    if when is None:
        return ""
    now = now or datetime.now().astimezone()
    if when.tzinfo is None:
        when = when.astimezone()
    seconds = (now - when).total_seconds()
    if seconds < 60:
        return "az önce"
    if seconds < 3600:
        return f"{int(seconds // 60)} dakika önce"
    if seconds < 86400:
        return f"{int(seconds // 3600)} saat önce"
    days = int(seconds // 86400)
    return "dün" if days == 1 else f"{days} gün önce"


def date_line(iso: str, now: datetime | None = None) -> str:
    when = _parse(iso)
    if when is None:
        return iso
    text = f"{when.day} {MONTHS[when.month - 1]} {when.year} · {when:%H:%M}"
    rel = relative_time(iso, now)
    return f"{text} · {rel}" if rel else text


def _caption_preview(caption: str) -> str:
    return cp.preview_text(caption) if caption.strip() else "(açıklama yok)"


def _thumb(path, w=THUMB_W, h=THUMB_H, dpr=1.0):
    pix = load_pixmap(path, 400)
    return None if pix.isNull() else _cover(pix, w, h, dpr)


class ConfirmShareDialog(QDialog):
    def __init__(self, entry: HistoryEntry, store: HistoryStore, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Hemen paylaş")
        self.setMinimumWidth(460)
        title = QLabel("Bu gönderi şimdi Instagram'da paylaşılsın mı?")
        title.setStyleSheet("font-size: 15px; font-weight: 600;")
        thumbs = QHBoxLayout()
        thumbs.setSpacing(8)
        for path in store.image_paths(entry)[:10]:
            lab = QLabel()
            lab.setFixedSize(56, 70)
            pix = _thumb(path, 56, 70, self.devicePixelRatioF())
            if pix is not None:
                lab.setPixmap(pix)
            thumbs.addWidget(lab)
        thumbs.addStretch(1)
        caption = QLabel(html.escape(entry.caption).replace("\n", "<br>") or "(açıklama yok)")
        caption.setTextFormat(Qt.RichText)
        caption.setWordWrap(True)
        caption.setTextInteractionFlags(Qt.TextSelectableByMouse)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(caption)
        scroll.setMaximumHeight(180)
        self.share_button = QPushButton("Şimdi paylaş")
        self.share_button.setObjectName("accentButton")
        self.share_button.setAutoDefault(False)
        self.cancel_button = QPushButton("Vazgeç")
        self.cancel_button.setObjectName("ghostButton")
        self.cancel_button.setDefault(True)
        self.share_button.clicked.connect(self.accept)
        self.cancel_button.clicked.connect(self.reject)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        buttons.addWidget(self.cancel_button)
        buttons.addWidget(self.share_button)
        lay = QVBoxLayout(self)
        lay.setSpacing(14)
        lay.addWidget(title)
        lay.addLayout(thumbs)
        lay.addWidget(scroll)
        lay.addLayout(buttons)
        self.cancel_button.setFocus()


class HistoryRow(QFrame):
    def __init__(self, entry: HistoryEntry, store: HistoryStore, dialog: "HistoryDialog") -> None:
        super().__init__()
        self.setObjectName("historyCard")
        self.entry = entry
        paths = store.image_paths(entry)
        self.missing = store.missing(entry)

        self.thumb = QLabel()
        self.thumb.setFixedSize(THUMB_W, THUMB_H)
        self.thumb.setObjectName("historyThumb")
        self.thumb.setStyleSheet("QLabel#historyThumb { background: transparent; }")
        if paths and paths[0].is_file():
            pix = _thumb(paths[0], dpr=self.devicePixelRatioF())
            if pix is not None:
                self.thumb.setPixmap(pix)
        self.count_badge = QLabel(f"⧉ {len(paths)}", self.thumb)
        self.count_badge.setObjectName("thumbNumber")
        self.count_badge.setAlignment(Qt.AlignCenter)
        self.count_badge.adjustSize()
        self.count_badge.resize(self.count_badge.width() + 10, 18)
        self.count_badge.move(THUMB_W - self.count_badge.width() - 4, 4)
        self.count_badge.setVisible(len(paths) > 1)

        when = QLabel(date_line(entry.created_at))
        when.setObjectName("muted")
        self.caption_label = QLabel(_caption_preview(entry.caption))
        self.caption_label.setWordWrap(True)
        post = QLabel(f"Gönderi ID: {entry.post_id}" if entry.post_id else "")
        post.setObjectName("muted")
        self.missing_label = QLabel("Görseller bulunamadı")
        self.missing_label.setObjectName("warning")
        self.missing_label.setVisible(self.missing)
        top = QHBoxLayout()
        top.addWidget(when, 1)
        top.addWidget(self.more_button_placeholder())
        texts = QVBoxLayout()
        texts.setSpacing(4)
        texts.addLayout(top)
        texts.addWidget(self.caption_label)
        texts.addWidget(post)
        texts.addWidget(self.missing_label)
        texts.addStretch(1)

        self.share_now_button = QPushButton("Hemen paylaş")
        self.share_now_button.setObjectName("accentButton")
        self.edit_button = QPushButton("Düzenle ve paylaş")
        self.edit_button.setObjectName("ghostButton")
        self.more_button = QToolButton()
        self.more_button.setObjectName("iconButton")
        self.more_button.setText("⋯")
        self.more_button.setPopupMode(QToolButton.InstantPopup)
        menu = QMenu(self.more_button)
        self.delete_action = QAction("Sil", menu)
        menu.addAction(self.delete_action)
        self.more_button.setMenu(menu)
        for b in (self.share_now_button, self.edit_button, self.more_button):
            b.setCursor(Qt.PointingHandCursor)
        self.share_now_button.clicked.connect(lambda: dialog.share_now(entry))
        self.edit_button.clicked.connect(lambda: dialog.edit(entry))
        self.delete_action.triggered.connect(lambda: dialog.delete(entry))
        self._more_slot.addWidget(self.more_button)
        self.more_button.setFixedSize(36, 36)
        actions = QVBoxLayout()
        actions.setSpacing(8)
        actions.addWidget(self.share_now_button)
        actions.addWidget(self.edit_button)
        actions.addStretch(1)

        row = QHBoxLayout(self)
        row.setContentsMargins(14, 14, 14, 14)
        row.setSpacing(14)
        row.addWidget(self.thumb, 0, Qt.AlignTop)
        row.addLayout(texts, 1)
        row.addLayout(actions)

    def more_button_placeholder(self) -> QWidget:
        holder = QWidget()
        self._more_slot = QHBoxLayout(holder)
        self._more_slot.setContentsMargins(0, 0, 0, 0)
        return holder

    def set_busy(self, busy: bool) -> None:
        usable = not busy and not self.missing
        for b in (self.share_now_button, self.edit_button):
            b.setEnabled(usable)
            b.setToolTip("Bir paylaşım sürüyor" if busy else "")


class HistoryDialog(QDialog):
    def __init__(self, store: HistoryStore, window) -> None:
        super().__init__(window)
        self.store = store
        self.window_ = window
        self.setWindowTitle("Geçmiş")
        self.resize(720, 640)
        self.rows: list[HistoryRow] = []

        title = QLabel("Geçmiş")
        title.setObjectName("brandTitle")
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Açıklamalarda ara…")
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.textChanged.connect(self.refresh)
        self.warning_label = QLabel(store.warning or "")
        self.warning_label.setObjectName("warning")
        self.warning_label.setWordWrap(True)
        self.warning_label.setVisible(bool(store.warning))
        self.empty_label = QLabel("Henüz paylaşım yok. Paylaştıkların burada görünecek.")
        self.empty_label.setObjectName("muted")
        self.empty_label.setAlignment(Qt.AlignCenter)
        self.summary_label = QLabel()
        self.summary_label.setObjectName("muted")

        self._list = QVBoxLayout()
        self._list.setSpacing(12)
        holder = QWidget()
        outer = QVBoxLayout(holder)
        outer.setContentsMargins(0, 0, 6, 0)
        outer.addLayout(self._list)
        outer.addWidget(self.empty_label)
        outer.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(holder)
        self.content = holder

        head = QHBoxLayout()
        head.addWidget(title)
        head.addStretch(1)
        head.addWidget(self.search_edit, 1)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 16)
        lay.setSpacing(14)
        lay.addLayout(head)
        lay.addWidget(self.warning_label)
        lay.addWidget(scroll, 1)
        lay.addWidget(self.summary_label)

        if hasattr(window, "history_saved"):
            window.history_saved.connect(self.refresh)
            window.busy_changed.connect(self._apply_busy)
        theme_notifier().changed.connect(self.refresh)
        self.refresh()

    def _busy(self) -> bool:
        return bool(getattr(self.window_, "_busy", False))

    def _apply_busy(self, *_):
        for r in self.rows:
            r.set_busy(self._busy())

    def refresh(self, *_) -> None:
        for r in self.rows:
            self._list.removeWidget(r)
            r.deleteLater()
        self.rows = []
        entries = self.store.list(self.search_edit.text())
        for e in entries:
            row = HistoryRow(e, self.store, self)
            self._list.addWidget(row)
            self.rows.append(row)
        self._apply_busy()
        self.empty_label.setVisible(not entries)
        total = len(self.store.list())
        self.summary_label.setText(f"{total} paylaşım · {self.store.disk_usage() / 1048576:.1f} MB")

    def share_now(self, entry: HistoryEntry) -> None:
        if self._busy() or self.store.missing(entry):
            return
        if ConfirmShareDialog(entry, self.store, self).exec() != QDialog.Accepted:
            return
        self.close()
        self.window_.start_share(self.store.image_paths(entry), entry.caption, from_main=False)

    def edit(self, entry: HistoryEntry) -> None:
        if self._busy() or self.store.missing(entry):
            return
        if self.window_.has_draft() and not confirm_replace(self):
            return
        self.window_.load_post(self.store.image_paths(entry), entry.caption)
        self.close()

    def delete(self, entry: HistoryEntry) -> None:
        loaded = {str(p) for p in self.window_.paths_in_use()}
        if loaded & {str(p) for p in self.store.image_paths(entry)}:
            inform(self, "Bu kaydın görselleri şu an ana ekranda ya da paylaşılıyor. "
                         "Paylaşım bitince ya da ana ekrandan kaldırınca silebilirsin.")
            return
        if cp.confirm_delete(self, "Bu paylaşım kaydı"):
            self.store.delete(entry.id)
            self.refresh()
