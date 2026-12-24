"""Hesap seçici: etkin profili çalışan pencereye bağlar.

Pencerenin zaten dışarıdan verilebilen ``config`` ve ``client_factory`` alanları doldurulur;
paylaşım akışı aynı kalır.
"""
from __future__ import annotations

from PySide6.QtCore import QObject, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QActionGroup, QIcon
from PySide6.QtWidgets import QLabel, QMenu, QToolButton

from ..config import Config, load_config, save_config
from ..ui import history_dialog
from ..ui.imageutil import tr_upper
from ..ui.settings_dialog import SettingsDialog
from ..ui.theme import theme_notifier
from ..ui.widgets import ICONS, svg_pixmap
from . import vault as vault_module
from .profile_migrate import migrate
from .profiles import Profile, ProfileStore
from .providers import get_provider
from .vault import VaultError

LABEL_LIMIT = 24
BUTTON_LIMIT = 20
VAULT_FAILED = "Güvenli anahtar kasası açılamadı; program eski düzende çalışıyor."
SESSION_ONLY = "Anahtar güvenli kasaya kaydedilemedi; yalnızca bu oturumda geçerli."
_BaseConfirm = history_dialog.ConfirmShareDialog

ICONS.setdefault("user", '<path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/>')


def shorten(text: str, limit: int = LABEL_LIMIT) -> str:
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def handle(profile: Profile) -> str:
    return f"@{profile.username}" if profile.username else shorten(profile.label)


class AccountConfirmDialog(_BaseConfirm):
    """Geçmişten paylaşım onayı: gönderinin hangi hesaba gideceğini de gösterir."""

    def __init__(self, entry, store, parent=None) -> None:
        super().__init__(entry, store, parent)
        self.account_label = None
        manager = getattr(getattr(parent, "window_", None), "profile_manager", None)
        profile = manager.store.active() if manager else None
        if profile is None:
            return
        lines = [f"Hedef hesap: {handle(profile)}"]
        if entry.account_id and entry.account_id != profile.account_id:
            old = next((p for p in manager.store.list() if p.account_id == entry.account_id), None)
            where = f"{handle(old)} hesabında" if old else "başka bir hesapta"
            lines.append(f"Bu gönderi daha önce {where} paylaşılmıştı.")
        self.account_label = QLabel("\n".join(lines))
        self.account_label.setObjectName("confirmAccount")
        self.account_label.setTextFormat(Qt.PlainText)
        self.account_label.setWordWrap(True)
        self.account_label.setStyleSheet("QLabel#confirmAccount { font-weight: 600; }")
        self.layout().insertWidget(1, self.account_label)


class ProfileManager(QObject):
    changed = Signal()  # hesap listesi ya da etkin hesap değişti

    def __init__(self, window, store: ProfileStore, vault) -> None:
        super().__init__(window)
        self.window_ = window
        self.store = store
        self.vault = vault
        self._session_keys: dict[str, str] = {}
        self._dialogs: dict[str, object] = {}
        # Geçmiş penceresinde de aynı adlı etiket var: başlıktakiler şimdi bulunup saklanır.
        self._title = window.findChild(QLabel, "brandTitle")
        self._logo = window.findChild(QLabel, "logo")
        self._title.setTextFormat(Qt.PlainText)
        self._logo.setTextFormat(Qt.PlainText)

        self.button = QToolButton()
        self.button.setObjectName("iconButton")
        self.button.setToolTip("Hesaplar")
        self.button.setCursor(Qt.PointingHandCursor)
        self.button.setPopupMode(QToolButton.InstantPopup)
        header = window.centralWidget().layout().itemAt(0).layout()
        header.insertWidget(header.indexOf(window.connection_chip) + 1, self.button)
        self.button.setIconSize(QSize(18, 18))
        self._recolor()
        theme_notifier().changed.connect(self._recolor)
        window.busy_changed.connect(self._set_busy)

        window.client_factory = self._make_client
        window._open_settings = self.open_settings
        window.settings_button.clicked.disconnect()
        window.settings_button.clicked.connect(self.open_settings)
        window.settings_button.setToolTip("Hesaplar ve ayarlar")
        history_dialog.ConfirmShareDialog = AccountConfirmDialog

    def _recolor(self, *_) -> None:
        self.button.setIcon(QIcon(svg_pixmap("user", 18)))

    def _set_busy(self, busy: bool) -> None:
        self.button.setEnabled(not busy)

    # --- anahtar ve istemci ---
    def key_for(self, profile: Profile) -> str:
        if profile.id in self._session_keys:
            return self._session_keys[profile.id]
        try:
            return self.vault.get(profile.id) or ""
        except VaultError:
            return ""

    def save_key(self, profile_id: str, key: str) -> bool:
        """Kasaya yazar. Yazılamazsa anahtar yalnızca bu oturumda tutulur ve False döner."""
        try:
            self.vault.set(profile_id, key)
        except VaultError:
            self._session_keys[profile_id] = key
            return False
        self._session_keys.pop(profile_id, None)
        return True

    def forget_key(self, profile_id: str) -> bool:
        self._session_keys.pop(profile_id, None)
        try:
            self.vault.delete(profile_id)
        except VaultError:
            return False
        return True

    def _make_client(self, cfg: Config):
        return get_provider(self.store.active().provider).client(cfg.api_key, cfg.account_id)

    # --- etkin hesap ---
    def is_busy(self) -> bool:
        return bool(self.window_._busy)

    def activate(self, profile_id: str) -> bool:
        if self.is_busy():
            return False
        try:
            self.store.set_active(profile_id)
        except OSError:
            self.window_.status_label.setText("Hesap değiştirilemedi: seçim kaydedilemedi.")
            self.apply()
            return False
        self.apply()
        return True

    def apply(self) -> None:
        w = self.window_
        profile = self.store.active()
        if profile is None:
            w.config = Config("", "")
            label, user = "Instagram Paylaş", "hesabın"
        else:
            key = self.key_for(profile)
            try:
                get_provider(profile.provider)
            except KeyError:
                key = ""
                w.status_label.setText("Bu hesabın ara programı bu sürümde desteklenmiyor.")
            w.config = Config(key, profile.account_id)
            label, user = profile.label, profile.username or "hesabın"
        w.brand_user = user
        w.preview.brand_user = user
        w.setWindowTitle(f"Instagram Paylaş — {label}" if profile else label)
        self._title.setText(shorten(label))
        self._title.setToolTip(label if len(label) > LABEL_LIMIT else "")
        self._logo.setText(tr_upper(label[0]))
        w._update_chip()
        w.preview._recolor()
        many = len(self.store.list()) > 1
        w.share_button.setText(f"{shorten(handle(profile), BUTTON_LIMIT)} · Paylaş" if many else "Paylaş")
        w.share_button.setToolTip(f"{handle(profile)} hesabında paylaş" if many else "")
        self._build_menu()
        self.changed.emit()

    def _build_menu(self) -> None:
        old = self.button.menu()
        menu = QMenu(self.button)
        group = QActionGroup(menu)
        active = self.store.active()
        for p in self.store.list():
            text = shorten(p.label) + (f" (@{p.username})" if p.username else "")
            action = QAction(text.replace("&", "&&"), menu, checkable=True)
            action.setData(p.id)
            action.setChecked(p.id == active.id)
            action.triggered.connect(self._chosen)
            group.addAction(action)
            menu.addAction(action)
        if active:
            menu.addSeparator()
        menu.addAction("Hesap ekle").triggered.connect(self._add)
        manage = menu.addAction("Hesapları yönet")
        manage.triggered.connect(self._manage)
        manage.setEnabled(active is not None)
        self.button.setMenu(menu)
        if old is not None:
            old.deleteLater()

    def _chosen(self, *_) -> None:
        self.activate(self.sender().data())

    def _add(self, *_) -> None:
        self.open_wizard()

    def _manage(self, *_) -> None:
        self.open_manager()

    # --- pencereler ---
    def open_settings(self, *_) -> bool:
        """Paylaş'tan çağrıldığında da False döner: kurulumdan sonra kullanıcı yeniden basar."""
        if self.is_busy():
            return False
        profile = self.store.active()
        if profile is None:
            self.open_wizard()
        elif not self.key_for(profile):
            self.open_wizard(profile)
        else:
            self.open_manager()
        return False

    def _show(self, name: str, make):
        dialog = self._dialogs.get(name)
        if dialog is None:
            dialog = make()
            self._dialogs[name] = dialog
            dialog.setAttribute(Qt.WA_DeleteOnClose)
            dialog.finished.connect(self._dialog_finished)
        dialog.show()
        dialog.raise_()
        dialog.activateWindow()
        return dialog

    def _dialog_finished(self, *_) -> None:
        done = self.sender()
        self._dialogs = {k: d for k, d in self._dialogs.items() if d is not done}

    def open_wizard(self, profile: Profile | None = None):
        from .profile_wizard import ProfileWizard
        if self.is_busy():
            return None
        name = f"wizard:{profile.id if profile else ''}"
        return self._show(name, lambda: ProfileWizard(self, profile))

    def open_manager(self):
        from .profile_manage import ManageDialog
        if self.is_busy():
            return None
        return self._show("manager", lambda: ManageDialog(self))

    def first_run(self) -> None:
        profile = self.store.active()
        if profile is None:
            self.open_wizard()
        elif not profile.username:
            manager = self.open_manager()
            if manager is not None:
                manager.rename(profile.id)


class OldModeSettings(QObject):
    """Kasa açılamadığında eski ayar penceresi sürer, ama yeni anahtar düz dosyaya yazılmaz."""

    def __init__(self, window) -> None:
        super().__init__(window)
        self.window_ = window
        window._open_settings = self.open
        window.settings_button.clicked.disconnect()
        window.settings_button.clicked.connect(self.open)

    def open(self, *_) -> bool:
        w = self.window_
        dialog = SettingsDialog(w.config, w)
        if not dialog.exec():
            return False
        w.config = dialog.result_config()
        if w.config.api_key == load_config().api_key:
            try:
                save_config(w.config)
            except OSError:
                w.status_label.setText("Ayarlar kaydedilemedi; yalnızca bu oturumda geçerli.")
        else:
            w.status_label.setText(SESSION_ONLY)
        w._update_chip()
        return True


def install(window) -> ProfileManager | None:
    store, vault = ProfileStore(), vault_module.default_vault()
    try:
        result = migrate(store, vault)
    except OSError:
        result = "vault_failed"
    if result == "vault_failed":
        OldModeSettings(window)
        window.status_label.setText(VAULT_FAILED)
        return None
    manager = ProfileManager(window, store, vault)
    window.profile_manager = manager
    manager.apply()
    if store.warning:
        window.status_label.setText("Hesap listesi okunamadı; yedeği alındı. Hesabını yeniden ekle.")
    QTimer.singleShot(0, manager.first_run)
    return manager
