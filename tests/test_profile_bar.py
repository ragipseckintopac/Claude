"""Hesap seçici ve pencereye bağlama."""
import threading

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel

from conftest import FakeClient, MemoryBackend
from instapaylas import addons
from instapaylas.addons import profile_bar as pb
from instapaylas.addons.profiles import ProfileStore
from instapaylas.addons.providers import get_provider
from instapaylas.addons.vault import KeyringVault
from instapaylas.config import Config, config_path, load_config, save_config
from instapaylas.ui import history_dialog as hd
from instapaylas.ui.main_window import MainWindow


@pytest.fixture(autouse=True)
def restore_confirm(monkeypatch):
    monkeypatch.setattr(hd, "ConfirmShareDialog", hd.ConfirmShareDialog)


@pytest.fixture
def opened(monkeypatch):
    calls = []
    monkeypatch.setattr(pb.ProfileManager, "open_wizard", lambda self, *a: calls.append("wizard"))
    monkeypatch.setattr(pb.ProfileManager, "open_manager", lambda self, *a: calls.append("manager"))
    return calls


@pytest.fixture
def made(monkeypatch):
    """Ara programın kurduğu istemciler: (anahtar, hesap ID)."""
    calls = []
    client = FakeClient()

    def make(self, key, account):
        calls.append((key, account))
        return client
    monkeypatch.setattr(type(get_provider("windsor")), "client", make)
    calls_client = (calls, client)
    return calls_client


@pytest.fixture
def two(vault):
    s = ProfileStore()
    a = s.add("Seçkin Butika", "seckinbutika", "1")
    b = s.add("Diğer Mağaza", "digerhesap", "2")
    s.set_active(a.id)
    vault.set(a.id, "KA")
    vault.set(b.id, "KB")
    return a, b


def window(qtbot):
    w = MainWindow(load_config())
    qtbot.addWidget(w)
    return w


def title(w):
    return w.findChild(QLabel, "brandTitle").text()


def test_before_draft_in_addon_list():
    names = [name for name, _ in addons.ADDONS]
    assert names.index("hesaplar") < names.index("otomatik_taslak")


def test_migrated_profile_applied(qtbot, opened):
    save_config(Config("K", "17841480675685598"))
    w = window(qtbot)
    pb.install(w)
    assert w.config == Config("K", "17841480675685598")
    assert title(w) == "seckinbutika" and "@seckinbutika" in w.connection_chip.text()
    assert w.share_button.text() == "Paylaş"
    qtbot.wait(20)
    assert opened == []


def test_switch_updates_everything_and_keeps_content(qtbot, opened, two, images):
    w = window(qtbot)
    m = pb.install(w)
    paths = images(2)
    w.load_post(paths, "metin")
    assert w.share_button.text() == "@seckinbutika · Paylaş"
    assert m.activate(two[1].id)
    assert w.config == Config("KB", "2")
    assert title(w) == "Diğer Mağaza" and w.windowTitle() == "Instagram Paylaş — Diğer Mağaza"
    assert w.findChild(QLabel, "logo").text() == "D"
    assert "@digerhesap" in w.connection_chip.text()
    assert "digerhesap" in w.preview._name.text() and "digerhesap" in w.preview.caption_label.text()
    assert w.share_button.text() == "@digerhesap · Paylaş"
    assert w.image_paths == paths and w.caption_edit.toPlainText() == "metin"
    assert ProfileStore().active().id == two[1].id


def test_share_goes_to_switched_account(qtbot, opened, two, images, made):
    w = window(qtbot)
    m = pb.install(w)
    w.load_post(images(1), "x")
    m.activate(two[1].id)
    w._share()
    qtbot.waitUntil(lambda: not w._busy, timeout=5000)
    w.wait_for_background()
    assert made[0] == [("KB", "2")] and made[1].posted[1] == "x"
    assert w.history.list()[0].account_id == "2"


def test_locked_while_busy(qtbot, opened, two, images, made):
    w = window(qtbot)
    m = pb.install(w)
    w.load_post(images(1), "x")
    made[1].gate = threading.Event()
    w._share()
    try:
        assert not m.button.isEnabled()
        assert m.activate(two[1].id) is False and w.config.account_id == "1"
    finally:
        made[1].gate.set()
    qtbot.waitUntil(lambda: not w._busy, timeout=5000)
    w.wait_for_background()
    assert m.button.isEnabled() and w.history.list()[0].account_id == "1"


def test_menu(qtbot, opened, two):
    w = window(qtbot)
    m = pb.install(w)
    acts = [a for a in m.button.menu().actions() if not a.isSeparator()]
    assert [a.text() for a in acts] == [
        "Seçkin Butika (@seckinbutika)", "Diğer Mağaza (@digerhesap)", "Hesap ekle", "Hesapları yönet"]
    assert [a.isChecked() for a in acts[:2]] == [True, False]
    acts[1].trigger()
    assert w.config.account_id == "2"
    [a for a in m.button.menu().actions() if a.text() == "Hesap ekle"][0].trigger()
    assert opened == ["wizard"]


def test_settings_button_opens_manager_not_old_dialog(qtbot, opened, two, monkeypatch):
    import instapaylas.ui.main_window as mw
    monkeypatch.setattr(mw.SettingsDialog, "exec", lambda self: pytest.fail("eski pencere"))
    w = window(qtbot)
    pb.install(w)
    qtbot.mouseClick(w.settings_button, Qt.LeftButton)
    assert opened == ["manager"]


def test_new_user_gets_wizard_and_empty_config(qtbot, opened):
    w = window(qtbot)
    pb.install(w)
    assert w.config == Config("", "")
    qtbot.waitUntil(lambda: opened == ["wizard"], timeout=1000)


def test_missing_key_opens_wizard_and_does_not_share(qtbot, opened, two, vault, images, made):
    vault.delete(two[0].id)
    w = window(qtbot)
    pb.install(w)
    w.load_post(images(1), "x")
    w._share()
    assert opened == ["wizard"] and not w._busy and made[0] == []


def test_broken_vault_leaves_old_program(qtbot, opened, monkeypatch):
    from instapaylas.addons import vault as vm
    monkeypatch.setattr(vm, "default_vault", lambda: KeyringVault(MemoryBackend(broken=True)))
    save_config(Config("K", "5"))
    w = window(qtbot)
    factory = w.client_factory
    m = pb.install(w)
    assert w.config == Config("K", "5") and w.client_factory is factory
    assert m is None and not hasattr(w, "profile_manager")
    assert w.status_label.text() == "Güvenli anahtar kasası açılamadı; program eski düzende çalışıyor."


def test_session_only_key(qtbot, opened, monkeypatch):
    from instapaylas.addons import vault as vm
    monkeypatch.setattr(vm, "default_vault", lambda: KeyringVault(MemoryBackend(broken=True)))
    w = window(qtbot)
    m = pb.install(w)
    p = m.store.add("A", "a", "9")
    assert m.save_key(p.id, "COKGIZLI") is False
    m.apply()
    assert w.config == Config("COKGIZLI", "9")
    for f in config_path().parent.rglob("*"):
        if f.is_file():
            assert b"COKGIZLI" not in f.read_bytes()


def test_label_plain_and_shortened(qtbot, opened, vault):
    s = ProfileStore()
    p = s.add("<b>x</b>" + "y" * 40, "a", "1")
    vault.set(p.id, "K")
    w = window(qtbot)
    pb.install(w)
    label = w.findChild(QLabel, "brandTitle")
    assert label.textFormat() == Qt.PlainText
    assert label.text().startswith("<b>x</b>") and len(label.text()) == 24 and label.text().endswith("…")


def test_long_username_shortened_on_button_full_in_tooltip(qtbot, opened, two):
    ProfileStore().rename(two[0].id, "A", "cokuzunadlidenememagazasi.ist1")
    w = window(qtbot)
    pb.install(w)
    assert w.share_button.text() == "@cokuzunadlidenemem… · Paylaş"
    assert "@cokuzunadlidenememagazasi.ist1" in w.share_button.toolTip()


def test_unknown_provider_does_not_crash(qtbot, opened, vault):
    s = ProfileStore()
    p = s.add("A", "a", "1", provider="gelecekteki")
    vault.set(p.id, "K")
    w = window(qtbot)
    pb.install(w)
    assert w.config.api_key == ""


def _confirm(w, entry):
    dialog = w.open_history()
    return hd.ConfirmShareDialog(entry, w.history, dialog)


def test_history_confirm_shows_target(qtbot, opened, two, images):
    w = window(qtbot)
    pb.install(w)
    same = w.history.record(images(1), "x", "1", None)
    other = w.history.record(images(1), "x", "2", None)
    unknown = w.history.record(images(1), "x", "77", None)
    assert _confirm(w, same).account_label.text() == "Hedef hesap: @seckinbutika"
    assert _confirm(w, other).account_label.text() == (
        "Hedef hesap: @seckinbutika\nBu gönderi daha önce @digerhesap hesabında paylaşılmıştı.")
    assert _confirm(w, unknown).account_label.text().endswith(
        "Bu gönderi daha önce başka bir hesapta paylaşılmıştı.")


def test_confirm_without_profiles_unchanged(qtbot, opened, two, images, win):
    pb.install(window(qtbot))
    e = win.history.record(images(1), "x", "1", None)
    d = hd.ConfirmShareDialog(e, win.history, None)
    assert d.account_label is None


@pytest.fixture
def old_mode(qtbot, opened, monkeypatch):
    """Kasa açılamadı: program eski düzende. Ayar penceresi `answer` ile yanıtlanır."""
    from PySide6.QtWidgets import QDialog

    from instapaylas.addons import vault as vm
    from instapaylas.ui.settings_dialog import SettingsDialog
    monkeypatch.setattr(vm, "default_vault", lambda: KeyringVault(MemoryBackend(broken=True)))
    save_config(Config("ESKI", "5"))
    w = window(qtbot)
    pb.install(w)

    def answer(config):
        monkeypatch.setattr(SettingsDialog, "exec",
                            lambda self: QDialog.Accepted if config else QDialog.Rejected)
        monkeypatch.setattr(SettingsDialog, "result_config", lambda self: config)
        qtbot.mouseClick(w.settings_button, Qt.LeftButton)
    return w, answer


def test_old_mode_new_key_not_written_to_disk(old_mode):
    w, answer = old_mode
    answer(Config("YENIGIZLI", "5"))
    assert w.config == Config("YENIGIZLI", "5")
    assert load_config() == Config("ESKI", "5")
    assert w.status_label.text() == (
        "Anahtar güvenli kasaya kaydedilemedi; yalnızca bu oturumda geçerli.")


def test_old_mode_account_change_still_saved(old_mode):
    w, answer = old_mode
    answer(Config("ESKI", "6"))
    assert w.config == load_config() == Config("ESKI", "6")


def test_old_mode_cancel(old_mode):
    w, answer = old_mode
    answer(None)
    assert w.config == load_config() == Config("ESKI", "5")
