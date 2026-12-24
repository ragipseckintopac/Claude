"""Kurulum sihirbazı: ara program → anahtar → Instagram hesabı. Hiçbir adımda paylaşım yapmaz."""
from __future__ import annotations

import html
import threading

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ..windsor import WindsorError
from .profiles import clean_username
from .providers import PROVIDERS, get_provider

SESSION_ONLY = "Anahtar güvenli kasaya kaydedilemedi; yalnızca bu oturumda geçerli."
BUSY = "Paylaşım sürüyor. Bitince yeniden dene."


class _Answer(QObject):
    ready = Signal(int, object, str)  # deneme numarası, hesaplar (hatada None), hata metni


def _read_accounts(provider, key: str, number: int, answer: _Answer) -> None:
    accounts, error = None, ""
    try:
        accounts = provider.list_accounts(key)
    except WindsorError as exc:
        error = str(exc).replace(key, "***")
    except Exception:
        error = "Hesap listesi alınamadı."
    try:
        answer.ready.emit(number, accounts, error)
    except RuntimeError:
        pass  # program bu sırada kapandı


def _label(text: str = "", name: str = "") -> QLabel:
    label = QLabel(text)
    label.setObjectName(name)
    label.setWordWrap(True)
    return label


class ProfileWizard(QDialog):
    """``profile`` verilirse yalnızca o hesabın anahtarı yenilenir."""

    def __init__(self, manager, profile=None) -> None:
        super().__init__(manager.window_)
        self.manager = manager
        self.profile = profile
        self.testing = False
        self._number = 0
        self._ready = False
        self.setWindowTitle("Anahtarı yenile" if profile else "Instagram hesabı ekle")
        self.setMinimumWidth(480)

        self.title_label = _label(name="wizardTitle")
        self.title_label.setStyleSheet("QLabel#wizardTitle { font-size: 17px; font-weight: 600; }")
        self.pages = QStackedWidget()
        self.pages.addWidget(self._provider_page())
        self.pages.addWidget(self._key_page())
        self.pages.addWidget(self._account_page())
        self.message_label = _label()
        self.message_label.setTextFormat(Qt.PlainText)

        self.back_button = QPushButton("Geri")
        self.back_button.setObjectName("ghostButton")
        self.back_button.setAutoDefault(False)
        self.back_button.clicked.connect(self._back)
        self.next_button = QPushButton()
        self.next_button.setObjectName("accentButton")
        self.next_button.setDefault(True)
        self.next_button.clicked.connect(self._next)
        buttons = QHBoxLayout()
        buttons.addWidget(self.back_button)
        buttons.addStretch(1)
        buttons.addWidget(self.next_button)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(14)
        layout.addWidget(self.title_label)
        layout.addWidget(self.pages, 1)
        layout.addWidget(self.message_label)
        layout.addLayout(buttons)

        self._provider_changed()
        self._go(1 if profile else 0)

    # --- sayfalar ---
    def _provider_page(self) -> QWidget:
        page = QWidget()
        self.provider_combo = QComboBox()
        self.provider_combo.setMinimumHeight(34)
        for provider in PROVIDERS.values():
            self.provider_combo.addItem(provider.name, provider.id)
        if self.profile:
            self.provider_combo.setCurrentIndex(self.provider_combo.findData(self.profile.provider))
        self.signup_label = _label(name="muted")
        self.signup_label.setOpenExternalLinks(True)
        self.provider_combo.currentIndexChanged.connect(self._provider_changed)
        box = QVBoxLayout(page)
        box.setContentsMargins(0, 0, 0, 0)
        box.addWidget(_label("Paylaşımı senin adına, abone olduğun bir ara program yapar. "
                             "Hangisini kullanıyorsun?"))
        box.addWidget(self.provider_combo)
        box.addWidget(self.signup_label)
        box.addStretch(1)
        return page

    def _key_page(self) -> QWidget:
        page = QWidget()
        self.key_help_label = _label(name="muted")
        self.key_help_label.setOpenExternalLinks(True)
        self.key_edit = QLineEdit()
        self.key_edit.setEchoMode(QLineEdit.Password)
        self.key_edit.setPlaceholderText("API anahtarı")
        self.key_edit.textChanged.connect(self._key_changed)
        self.key_edit.returnPressed.connect(self._enter_pressed)
        self.test_button = QPushButton("Bağlantıyı dene")
        self.test_button.setObjectName("ghostButton")
        self.test_button.setAutoDefault(False)
        self.test_button.setEnabled(False)
        self.test_button.clicked.connect(self._test)
        row = QHBoxLayout()
        row.addWidget(self.key_edit, 1)
        row.addWidget(self.test_button)
        box = QVBoxLayout(page)
        box.setContentsMargins(0, 0, 0, 0)
        box.addWidget(self.key_help_label)
        box.addLayout(row)
        box.addWidget(_label("Deneme yalnızca hesap listesini okur, hiçbir şey paylaşmaz. "
                             "Anahtar bu bilgisayarın güvenli kasasında saklanır.", "muted"))
        box.addStretch(1)
        return page

    def _account_page(self) -> QWidget:
        page = QWidget()
        self.account_list = QListWidget()
        self.account_list.setMaximumHeight(150)
        self.account_list.itemSelectionChanged.connect(self._account_chosen)
        self.manual_id_edit = QLineEdit()
        self.manual_id_edit.setPlaceholderText("Örneğin 17841400000000000")
        self.manual_label = _label("Instagram hesap ID'si")
        self.username_edit = QLineEdit()
        self.username_edit.setPlaceholderText("@magazam")
        self.label_edit = QLineEdit()
        self.label_edit.setPlaceholderText("Programda görünecek ad")
        form = QFormLayout()
        form.addRow(self.manual_label, self.manual_id_edit)
        form.addRow("Kullanıcı adı", self.username_edit)
        form.addRow("Mağaza adı", self.label_edit)
        box = QVBoxLayout(page)
        box.setContentsMargins(0, 0, 0, 0)
        box.addWidget(self.account_list)
        box.addLayout(form)
        box.addStretch(1)
        return page

    # --- adımlar ---
    def provider(self):
        return get_provider(self.provider_combo.currentData())

    def _provider_changed(self, *_) -> None:
        p = self.provider()
        self.signup_label.setText(
            f'Aboneliğin yok mu? <a href="{html.escape(p.signup_url)}">{html.escape(p.name)} planları</a>')
        self.key_help_label.setText(
            f'{html.escape(p.key_help)} <a href="{html.escape(p.key_url)}">{html.escape(p.name)}\'yi aç</a>')
        self._key_changed()

    def _go(self, page: int) -> None:
        self.pages.setCurrentIndex(page)
        if self.profile:
            self.title_label.setText(f"Yeni anahtar: {self.profile.label}")
        else:
            self.title_label.setText(
                f"{page + 1} / 3 · " + ("Ara program", "API anahtarı", "Instagram hesabı")[page])
        self.title_label.setTextFormat(Qt.PlainText)
        self.back_button.setVisible(page > 0 and not self.profile)
        self.next_button.setText("Bitir" if page == 2 or self.profile else "İleri")
        self.next_button.setEnabled(page != 1 or self._ready)
        (self.provider_combo, self.key_edit, self.username_edit)[page].setFocus()

    def _back(self) -> None:
        self._say("")
        self._go(self.pages.currentIndex() - 1)

    def _next(self) -> None:
        page = self.pages.currentIndex()
        if page == 2 or self.profile:
            self.finish()
            return
        self._say("")
        self._go(page + 1)

    def _say(self, text: str) -> None:
        self.message_label.setText(text)

    # --- bağlantı denemesi ---
    def _key(self) -> str:
        return self.key_edit.text().strip()

    def _key_changed(self, *_) -> None:
        """Önceki denemenin sonucu, geç gelse bile, artık geçerli değildir."""
        self._number += 1
        self.testing = False
        self._ready = False
        self.account_list.clear()
        self._say("")
        self.next_button.setEnabled(self.pages.currentIndex() != 1)
        self.test_button.setText("Bağlantıyı dene")
        self.test_button.setEnabled(bool(self._key()))

    def _enter_pressed(self) -> None:
        if not self._ready and self.test_button.isEnabled():
            self._test()

    def _test(self, *_) -> None:
        self._key_changed()
        self.testing = True
        self.test_button.setEnabled(False)
        self.test_button.setText("Deneniyor…")
        answer = _Answer()
        answer.ready.connect(self._answered)
        # Arka plan iş parçacığı "daemon": yanıt gelmese de program kapanabilir.
        threading.Thread(target=_read_accounts, daemon=True,
                         args=(self.provider(), self._key(), self._number, answer)).start()

    def _answered(self, number: int, accounts, error: str) -> None:
        if number != self._number:
            return
        self.testing = False
        self.test_button.setText("Bağlantıyı dene")
        self.test_button.setEnabled(True)
        accounts = accounts or []
        if self.profile:
            known = any(a.id == self.profile.account_id for a in accounts)
            if accounts and not known:
                name = self.profile.username or self.profile.label
                self._say(f"Bu anahtarda @{name} hesabı yok. Başka bir hesabın anahtarı olabilir.")
                return
        self.account_list.clear()
        for account in accounts:
            text = account.name if account.name == account.id else f"{account.name}  ·  {account.id}"
            item = QListWidgetItem(text)
            item.setData(Qt.UserRole, account)
            self.account_list.addItem(item)
        manual = not accounts
        self.account_list.setVisible(not manual)
        self.manual_label.setVisible(manual)
        self.manual_id_edit.setVisible(manual)
        self.username_edit.clear()
        self.label_edit.clear()
        if len(accounts) == 1:
            self.account_list.setCurrentRow(0)
        if accounts:
            self._say(f"Bağlantı çalışıyor. {len(accounts)} Instagram hesabı bulundu.")
        else:
            self._say((error or "Bağlı Instagram hesabı bulunamadı. Anahtar yanlış olabilir ya da "
                       f"hesabın ara programa ({self.provider().name}) bağlı olmayabilir.")
                      + ("\nYine de bu anahtarı kaydedebilirsin." if self.profile
                         else "\nİstersen İleri'ye basıp hesap ID'sini elle yazabilirsin."))
        self._ready = True
        self.next_button.setEnabled(True)

    def _selected(self):
        # currentItem() değil: Qt, liste odak alınca ilk satırı kendiliğinden "geçerli" yapar.
        items = self.account_list.selectedItems()
        return items[0].data(Qt.UserRole) if items else None

    def _account_chosen(self) -> None:
        account = self._selected()
        if account is None:
            return
        try:
            self.username_edit.setText(clean_username(account.name))
        except ValueError:
            self.username_edit.clear()
        self.label_edit.setText(account.name)

    # --- bitiş ---
    def finish(self) -> None:
        if self.manager.is_busy():
            self._say(BUSY)
            return
        profile = self.profile
        if profile is not None:
            if self.manager.store.get(profile.id) is None:
                self.reject()  # hesap bu sırada silindi
                return
        else:
            if self.account_list.count():
                account = self._selected()
                if account is None:
                    self._say("Listeden bir Instagram hesabı seç.")
                    return
                account_id = account.id
            else:
                account_id = self.manual_id_edit.text()
            try:
                profile = self.manager.store.add(
                    self.label_edit.text(), self.username_edit.text(), account_id, self.provider().id)
            except ValueError as exc:
                self._say(str(exc))
                return
            except OSError:
                self._say("Hesap kaydedilemedi. Diskte yer olduğundan emin olup yeniden dene.")
                return
        saved = self.manager.save_key(profile.id, self._key())
        self.manager.apply()
        self.manager.window_.status_label.setText(
            f"{profile.label} hazır." if saved else SESSION_ONLY)
        self.accept()
