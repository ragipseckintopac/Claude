"""Windsor API anahtarı ve Instagram hesap ID'si için ayarlar penceresi."""
from __future__ import annotations

from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QVBoxLayout,
)

from ..config import Config


class SettingsDialog(QDialog):
    def __init__(self, config: Config, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Ayarlar")
        self.setMinimumWidth(420)

        self.api_key_edit = QLineEdit(config.api_key)
        self.api_key_edit.setEchoMode(QLineEdit.Password)
        self.api_key_edit.setPlaceholderText("Windsor.ai API anahtarı")
        self.account_edit = QLineEdit(config.account_id)

        form = QFormLayout()
        form.addRow("Windsor API anahtarı:", self.api_key_edit)
        form.addRow("Instagram hesap ID:", self.account_edit)

        hint = QLabel(
            "API anahtarını Windsor.ai'de Settings → API Access bölümünde bulabilirsin. "
            "Orada yazma işlemlerinin (write actions) açık olması gerekir."
        )
        hint.setWordWrap(True)

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setText("Kaydet")
        buttons.button(QDialogButtonBox.Cancel).setText("Vazgeç")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(hint)
        layout.addWidget(buttons)

    def result_config(self) -> Config:
        return Config(
            api_key=self.api_key_edit.text().strip(),
            account_id=self.account_edit.text().strip(),
        )
