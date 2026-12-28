"""Yapay zekâ hesapları penceresi: anahtarı tanır, dener ve kasaya koyar."""
from __future__ import annotations

import html

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox, QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton, QSizePolicy, QVBoxLayout,
)

from .accounts import FREE, AiAccounts, clean, detect
from .cutout import AiError
from .services import KEY_PAGES, NAMES, ROUTER_MODEL, CheckUnavailable, RouterModel, check, openrouter_models
from .worker import Task

FIRM_LABELS = {
    "google": "Google Gemini (görsel başına yaklaşık 5 sent)",
    "openai": "OpenAI (görsel başına yaklaşık 5 sent)",
    "openrouter": "OpenRouter (tek anahtarla birçok model)",
    "cloudflare": "Cloudflare (ücretsiz sahneler)",
}
STEPS = {
    "google": ("Google hesabınla gir.", "Create API key'e bas ve faturalandırmayı aç; görsel modeli ücretsiz değil.",
               "Anahtarı kopyalayıp aşağıya yapıştır."),
    "openai": ("OpenAI hesabınla gir ve Billing bölümünden bakiye ekle.",
               "Create new secret key'e bas. Hesap doğrulaması istenirse tamamla.",
               "Anahtarı kopyalayıp aşağıya yapıştır."),
    "openrouter": ("Hesap aç ve Credits bölümünden bakiye ekle.", "Create key'e bas.",
                   "Anahtarı kopyalayıp aşağıya yapıştır."),
    "cloudflare": ("Ücretsiz hesap aç.",
                   "Use REST API'ye, ardından Create a Workers AI API Token'a bas ve anahtarı kopyala.",
                   "Aynı sayfadaki Account ID'yi de kopyala; ikisini aşağıya yapıştır."),
}


def ask_delete(parent, name: str) -> bool:
    box = QMessageBox(QMessageBox.Question, "Hesabı sil", f"{name} anahtarı bu bilgisayardan silinsin mi?",
                      parent=parent)
    yes = box.addButton("Sil", QMessageBox.DestructiveRole)
    no = box.addButton("Vazgeç", QMessageBox.RejectRole)
    box.setDefaultButton(no)
    box.exec()
    return box.clickedButton() is yes


def _label(text: str = "", name: str = "muted") -> QLabel:
    label = QLabel(text)
    label.setObjectName(name)
    label.setWordWrap(True)
    return label


def _button(text: str, name: str, action) -> QPushButton:
    b = QPushButton(text)
    b.setObjectName(name)
    b.setAutoDefault(False)
    b.setCursor(Qt.PointingHandCursor)
    b.clicked.connect(action)
    return b


class _Row(QFrame):
    def __init__(self, firm: str, dialog: "AccountsDialog") -> None:
        super().__init__()
        self.setObjectName("card")
        self.firm, self._dialog = firm, dialog
        name = QLabel(NAMES[firm])
        name.setObjectName("planSummary")
        self.delete_button = _button("Sil", "ghostButton", self._delete)
        self.row = QHBoxLayout(self)
        self.row.setContentsMargins(14, 8, 8, 8)
        self.row.addWidget(name)
        self.row.addStretch(1)
        self.row.addWidget(self.delete_button)

    def _delete(self) -> None:
        self._dialog.delete(self.firm)


class AccountsDialog(QDialog):
    changed = Signal()

    def __init__(self, accounts: AiAccounts, session, parent=None, firm: str | None = None) -> None:
        super().__init__(parent)
        self.accounts, self._session = accounts, session
        self.testing = self._detected = False
        self._task = self._list_task = None
        self._pending: tuple | None = None
        self.rows: dict[str, _Row] = {}
        self.setWindowTitle("Yapay zekâ hesapları")
        self.setMinimumWidth(540)

        self._list = QVBoxLayout()
        self._list.setSpacing(8)
        self.model_combo = QComboBox()
        self.model_combo.setMinimumHeight(32)
        self.model_combo.setMinimumWidth(200)
        self.model_combo.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.model_combo.currentIndexChanged.connect(self._model_chosen)
        self.model_combo.hide()

        self.firm_combo = QComboBox()
        self.firm_combo.setMinimumHeight(34)
        self.firm_combo.addItem("Anahtarı yapıştır, firmasını program tanısın", None)
        for key, text in FIRM_LABELS.items():
            self.firm_combo.addItem(text, key)
        self.steps_label = _label()
        self.steps_label.setOpenExternalLinks(True)
        self.key_edit = QLineEdit()
        self.key_edit.setEchoMode(QLineEdit.Password)
        self.key_edit.setPlaceholderText("Anahtar")
        self.id_edit = QLineEdit()
        self.id_edit.setPlaceholderText("Hesap kimliği (Account ID)")
        self.found_label = _label()
        self.message_label = _label(name="planSummary")
        self.message_label.setTextFormat(Qt.PlainText)
        self.anyway_button = _button("Denemeden kaydet", "ghostButton", self._save_anyway)
        self.anyway_button.hide()
        self.close_button = _button("Kapat", "ghostButton", self.reject)
        self.save_button = _button("Dene ve kaydet", "accentButton", self._test)
        self.save_button.setDefault(True)

        buttons = QHBoxLayout()
        buttons.addWidget(self.anyway_button)
        buttons.addStretch(1)
        buttons.addWidget(self.close_button)
        buttons.addWidget(self.save_button)
        col = QVBoxLayout(self)
        col.setContentsMargins(24, 20, 24, 20)
        col.setSpacing(12)
        col.addWidget(_label("Yapay zekâ hesapları", "brandTitle"))
        col.addWidget(_label("Hesap eklemek zorunda değilsin: stüdyo fonları hesapsız ve ücretsizdir. ChatGPT Plus "
                             "ya da Gemini aboneliği başka programlarda kullanılamıyor; aynı hesapla firmanın "
                             "sayfasından ayrı bir anahtar alınıyor ve kullandıkça ödeniyor."))
        col.addLayout(self._list)
        for widget in (self.firm_combo, self.steps_label, self.key_edit, self.id_edit, self.found_label,
                       self.message_label):
            col.addWidget(widget)
        col.addWidget(_label("Anahtar bu bilgisayarın güvenli kasasında saklanır. Deneme ücretsizdir."))
        col.addStretch(1)
        col.addLayout(buttons)

        self.key_edit.textChanged.connect(self._key_changed)
        self.id_edit.textChanged.connect(self._edited)
        self.firm_combo.currentIndexChanged.connect(self._firm_changed)
        self._fill_rows()
        self._firm_changed()
        if firm:
            self.choose(firm)
        if "openrouter" in self.accounts.list():
            self._load_models()

    # --- kayıtlı hesaplar ---
    def _fill_rows(self) -> None:
        self.model_combo.setParent(None)
        for row in self.rows.values():
            self._list.removeWidget(row)
            row.hide()
            row.deleteLater()
        self.rows = {}
        for firm in self.accounts.list():
            row = self.rows[firm] = _Row(firm, self)
            self._list.addWidget(row)
            if firm == "openrouter":
                row.row.insertWidget(1, self.model_combo, 3)
                self.model_combo.show()

    def delete(self, firm: str) -> None:
        if not ask_delete(self, NAMES[firm]):
            return
        try:
            self.accounts.delete(firm)
        except AiError as exc:
            self._say(str(exc))
            return
        self._fill_rows()
        self._say(f"{NAMES[firm]} anahtarı silindi. Firmanın sayfasından da iptal edebilirsin.")
        self.changed.emit()

    # --- OpenRouter modeli ---
    def _load_models(self) -> None:
        session = self._session
        self._show_models([])
        self._list_task = Task(lambda: openrouter_models(session))
        self._list_task.finished.connect(self._models_ready)
        self._list_task.start()

    def _models_ready(self, models, error) -> None:
        if models:
            self._show_models(models)

    def _show_models(self, models: list[RouterModel]) -> None:
        current = self.accounts.setting("openrouter", "model") or ROUTER_MODEL
        if all(m.id != current for m in models):
            ratios = self.accounts.setting("openrouter", "ratios")
            models = [RouterModel(current, current, tuple(ratios.split(",")) if ratios else ()), *models]
        self.model_combo.blockSignals(True)
        self.model_combo.clear()
        for m in models:
            self.model_combo.addItem(m.name, m)
        self.model_combo.setCurrentIndex(next(i for i, m in enumerate(models) if m.id == current))
        self.model_combo.blockSignals(False)

    def _model_chosen(self, *_) -> None:
        model = self.model_combo.currentData()
        if model is None:
            return
        try:
            self.accounts.set("openrouter", model=model.id, ratios=",".join(model.ratios))
        except AiError as exc:
            self._say(str(exc))
        self.changed.emit()

    # --- yeni hesap ---
    def choose(self, firm: str | None) -> None:
        self.firm_combo.setCurrentIndex(self.firm_combo.findData(firm))

    def _firm_changed(self, *_) -> None:
        firm = self.firm_combo.currentData()
        self.id_edit.setVisible(firm == "cloudflare")
        self.steps_label.setVisible(firm is not None)
        if firm:
            url = html.escape(KEY_PAGES[firm])
            steps = "<br>".join(f"{i}. {html.escape(s)}" for i, s in enumerate(STEPS[firm], 1))
            self.steps_label.setText(f'<a href="{url}">{html.escape(NAMES[firm])} anahtar sayfasını aç</a><br>{steps}')
        self._edited()

    def _key_changed(self, *_) -> None:
        firm = detect(self.key_edit.text())
        before = self.firm_combo.currentData()
        if firm:
            self._detected = True
            self.choose(firm)
        elif self._detected and before != "cloudflare":
            self._detected = False
            self.choose(None)  # önceki anahtarın firması yenisine sayılmaz
        self._edited()

    def _edited(self, *_) -> None:
        """Bir şey değişti: eski denemenin sonucu geçersizdir."""
        self._pending = None
        self.anyway_button.hide()
        self._say("")
        key, firm = clean(self.key_edit.text()), detect(self.key_edit.text())
        self.found_label.setText(
            "" if not key else f"Bu bir {NAMES[firm]} anahtarı." if firm else
            "" if self.firm_combo.currentData() else
            "Anahtarın firması tanınmadı. Yabancı birine gitmesin diye denenmedi; firmayı yukarıdan seç.")
        self.found_label.setVisible(bool(self.found_label.text()))

    def _say(self, text: str) -> None:
        self.message_label.setText(text)
        self.message_label.setVisible(bool(text))

    def _set_testing(self, on: bool) -> None:
        self.testing = on
        for w in (self.firm_combo, self.key_edit, self.id_edit, self.save_button):
            w.setEnabled(not on)
        self.save_button.setText("Deneniyor…" if on else "Dene ve kaydet")

    def _test(self, *_) -> None:
        key, firm = clean(self.key_edit.text()), self.firm_combo.currentData()
        known = detect(key)
        if self.testing:
            return
        if not key:
            self._say("Önce anahtarı yapıştır.")
            return
        if firm is None:
            self._say("Anahtarın hangi firmadan olduğunu listeden seç.")
            return
        if known and known != firm:
            self._say(f"Bu bir {NAMES[known]} anahtarı; {NAMES[firm]} olarak kaydedilemez.")
            return
        settings = {"account_id": clean(self.id_edit.text()).lower()} if firm == "cloudflare" else {}
        self._edited()
        self._set_testing(True)
        self._pending = firm, key, settings
        session = self._session

        def work():
            check(firm, key, session, **settings)
            if firm != "openrouter":
                return None
            try:
                return openrouter_models(session)
            except AiError:
                return None
        self._task = Task(work)
        self._task.finished.connect(self._tested)
        self._task.start()

    def _tested(self, result, error) -> None:
        if not self.testing:
            return  # pencere bu arada kapandı
        self._set_testing(False)
        if error is not None:
            self._say(str(error))
            self.anyway_button.setVisible(isinstance(error, CheckUnavailable))
            return
        self._save(result)

    def _save_anyway(self, *_) -> None:
        self._save(None)

    def _save(self, models) -> None:
        if self._pending is None:
            return
        firm, key, settings = self._pending
        if firm == "openrouter" and models:
            settings = {"model": models[0].id, "ratios": ",".join(models[0].ratios)}
        try:
            self.accounts.save(firm, key, **settings)
            self.accounts.selected = FREE if firm == "cloudflare" else firm
        except AiError as exc:
            self._say(str(exc))
            return
        self.key_edit.clear()
        self.id_edit.clear()
        self.choose(None)
        self._fill_rows()
        if firm == "openrouter":
            self._show_models(models or [])
        self._say(f"{NAMES[firm]} hesabı eklendi.")
        self.changed.emit()

    def done(self, code: int) -> None:
        self.testing = False
        self._pending = None
        super().done(code)
