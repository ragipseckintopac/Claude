"""Hesap yönetimi: ad değiştirme, anahtar yenileme, silme."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from .profile_bar import LABEL_LIMIT, shorten
from .providers import PROVIDERS


def confirm_delete(parent, label: str) -> bool:
    box = QMessageBox(parent)
    box.setWindowTitle("Hesabı sil")
    box.setTextFormat(Qt.PlainText)
    box.setText(f"{label} bu programdan silinsin mi?")
    box.setInformativeText("Kayıtlı anahtarı da silinir. Geçmiş ve Instagram'daki gönderiler kalır.")
    yes = box.addButton("Sil", QMessageBox.DestructiveRole)
    no = box.addButton("Vazgeç", QMessageBox.RejectRole)
    box.setDefaultButton(no)
    box.setEscapeButton(no)
    box.exec()
    return box.clickedButton() is yes


def inform(parent, text: str) -> None:
    QMessageBox.information(parent, "Hesaplar", text)


def ask_names(parent, label: str, username: str) -> tuple[str, str] | None:
    dialog = QDialog(parent)
    dialog.setWindowTitle("Hesap adı")
    dialog.setMinimumWidth(380)
    label_edit, user_edit = QLineEdit(label), QLineEdit(username)
    user_edit.setPlaceholderText("@magazam")
    form = QFormLayout()
    form.addRow("Mağaza adı", label_edit)
    form.addRow("Instagram kullanıcı adı", user_edit)
    buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
    buttons.button(QDialogButtonBox.Save).setText("Kaydet")
    buttons.button(QDialogButtonBox.Cancel).setText("Vazgeç")
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    layout = QVBoxLayout(dialog)
    layout.addLayout(form)
    layout.addWidget(buttons)
    accepted = dialog.exec() == QDialog.Accepted
    result = (label_edit.text(), user_edit.text()) if accepted else None
    dialog.deleteLater()
    return result


class _Row(QFrame):
    def __init__(self, dialog: "ManageDialog", profile, active: bool) -> None:
        super().__init__()
        self.setObjectName("card")
        self._dialog, self._id = dialog, profile.id
        self.name_label = QLabel(shorten(profile.label))
        self.name_label.setTextFormat(Qt.PlainText)
        self.name_label.setToolTip(profile.label if len(profile.label) > LABEL_LIMIT else "")
        provider = PROVIDERS.get(profile.provider)
        parts = [f"@{profile.username}" if profile.username else "Kullanıcı adı yok",
                 provider.name if provider else profile.provider]
        if active:
            parts.append("şu an seçili")
        detail = QLabel(" · ".join(parts))
        detail.setObjectName("muted")
        detail.setTextFormat(Qt.PlainText)
        texts = QVBoxLayout()
        texts.setSpacing(2)
        texts.addWidget(self.name_label)
        texts.addWidget(detail)
        row = QHBoxLayout(self)
        row.setContentsMargins(14, 10, 14, 10)
        row.addLayout(texts, 1)
        for text, slot in (("Adını değiştir", self._rename), ("Anahtarı yenile", self._key),
                           ("Sil", self._remove)):
            button = QPushButton(text)
            button.setObjectName("ghostButton")
            button.setAutoDefault(False)
            button.clicked.connect(slot)
            row.addWidget(button)

    def _rename(self) -> None:
        self._dialog.rename(self._id)

    def _key(self) -> None:
        self._dialog.change_key(self._id)

    def _remove(self) -> None:
        self._dialog.remove(self._id)


class ManageDialog(QDialog):
    def __init__(self, manager) -> None:
        super().__init__(manager.window_)
        self.manager = manager
        self.rows: dict[str, _Row] = {}
        self.setWindowTitle("Hesaplar")
        self.setMinimumWidth(740)
        self._list = QVBoxLayout()
        self._list.setSpacing(10)
        self.add_button = QPushButton("Hesap ekle")
        self.add_button.setObjectName("accentButton")
        self.add_button.setAutoDefault(False)
        self.add_button.clicked.connect(self._add)
        close = QPushButton("Kapat")
        close.setObjectName("ghostButton")
        close.setDefault(True)
        close.clicked.connect(self.close)
        buttons = QHBoxLayout()
        buttons.addWidget(self.add_button)
        buttons.addStretch(1)
        buttons.addWidget(close)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(14)
        layout.addLayout(self._list)
        layout.addStretch(1)
        layout.addLayout(buttons)
        self.refresh()
        manager.changed.connect(self.refresh)
        manager.window_.busy_changed.connect(self._set_busy)

    def refresh(self) -> None:
        for row in self.rows.values():
            self._list.removeWidget(row)
            row.hide()
            row.deleteLater()
        self.rows = {}
        active = self.manager.store.active()
        for profile in self.manager.store.list():
            row = _Row(self, profile, profile.id == active.id)
            self.rows[profile.id] = row
            self._list.addWidget(row)
        self._set_busy(self.manager.is_busy())

    def _set_busy(self, busy: bool) -> None:
        for row in self.rows.values():
            row.setEnabled(not busy)
        self.add_button.setEnabled(not busy)

    def _add(self) -> None:
        self.manager.open_wizard()

    def rename(self, profile_id: str) -> None:
        profile = self.manager.store.get(profile_id)
        if profile is None or self.manager.is_busy():
            return
        answer = ask_names(self, profile.label, profile.username)
        while answer is not None:
            if self.manager.is_busy():
                return
            try:
                self.manager.store.rename(profile_id, *answer)
            except ValueError as exc:
                inform(self, str(exc))
                answer = ask_names(self, *answer)
                continue
            except OSError:
                inform(self, "Ad kaydedilemedi.")
                return
            self.manager.apply()
            return

    def change_key(self, profile_id: str) -> None:
        self.manager.open_wizard(self.manager.store.get(profile_id))

    def remove(self, profile_id: str) -> None:
        profile = self.manager.store.get(profile_id)
        if profile is None or self.manager.is_busy():
            return
        if not confirm_delete(self, profile.label) or self.manager.is_busy():
            return
        try:
            self.manager.store.delete(profile_id)
        except OSError:
            inform(self, "Hesap silinemedi.")
            return
        forgotten = self.manager.forget_key(profile_id)
        self.manager.apply()
        if not forgotten:
            inform(self, "Hesap silindi ama anahtarı güvenli kasadan silinemedi.")
