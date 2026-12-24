"""Kurulum sihirbazı ve hesap yönetimi."""
import threading

import pytest

from conftest import MemoryBackend
from instapaylas.addons import profile_bar as pb
from instapaylas.addons import profile_manage as pm
from instapaylas.addons.profiles import ProfileStore
from instapaylas.addons.providers import Account, get_provider
from instapaylas.config import Config, load_config, save_config
from instapaylas.ui import history_dialog as hd
from instapaylas.ui.main_window import MainWindow
from instapaylas.windsor import WindsorError


@pytest.fixture
def listing(monkeypatch):
    """list_accounts davranışı: state["result"] liste ya da hata; state["gates"] anahtara göre bekletir."""
    state = {"result": [Account("1", "seckinbutika")], "gates": {}, "by_key": {}}

    def list_accounts(self, key):
        if key in state["gates"]:
            state["gates"][key].wait(5)
        result = state["by_key"].get(key, state["result"])
        if isinstance(result, Exception):
            raise result
        return result
    monkeypatch.setattr(type(get_provider("windsor")), "list_accounts", list_accounts)
    return state


@pytest.fixture
def mgr(qtbot, monkeypatch):
    monkeypatch.setattr(hd, "ConfirmShareDialog", hd.ConfirmShareDialog)
    monkeypatch.setattr(pb.ProfileManager, "first_run", lambda self: None)
    w = MainWindow(load_config())
    qtbot.addWidget(w)
    return pb.install(w)


def try_key(qtbot, wiz, key="KEY"):
    wiz.key_edit.setText(key)
    wiz.test_button.click()
    qtbot.waitUntil(lambda: not wiz.testing, timeout=3000)


def test_full_setup(qtbot, mgr, listing):
    wiz = mgr.open_wizard()
    assert not wiz.isModal()
    wiz.next_button.click()
    assert not wiz.next_button.isEnabled()
    try_key(qtbot, wiz)
    assert wiz.next_button.isEnabled()
    wiz.next_button.click()
    assert wiz.account_list.currentRow() == 0
    assert wiz.username_edit.text() == "seckinbutika"
    wiz.label_edit.setText("Seçkin Butika")
    wiz.next_button.click()
    assert mgr.window_.config == Config("KEY", "1")
    assert mgr.store.active().label == "Seçkin Butika"
    assert mgr.vault.get(mgr.store.active().id) == "KEY"
    assert not mgr._dialogs


def test_name_that_is_not_username_left_blank(qtbot, mgr, listing):
    listing["result"] = [Account("1", "Seçkin Butika")]
    wiz = mgr.open_wizard()
    wiz.next_button.click()
    try_key(qtbot, wiz)
    wiz.next_button.click()
    assert wiz.username_edit.text() == "" and wiz.label_edit.text() == "Seçkin Butika"
    wiz.next_button.click()
    assert "Kullanıcı adında" in wiz.message_label.text() and mgr.store.list() == []


def test_several_accounts_must_be_chosen(qtbot, mgr, listing):
    listing["result"] = [Account("1", "bir"), Account("2", "iki")]
    wiz = mgr.open_wizard()
    wiz.next_button.click()
    try_key(qtbot, wiz)
    wiz.next_button.click()
    assert wiz.account_list.selectedItems() == [] and wiz.username_edit.text() == ""
    wiz.next_button.click()
    assert mgr.store.list() == [] and "seç" in wiz.message_label.text()
    wiz.account_list.setCurrentRow(1)
    wiz.next_button.click()
    assert mgr.store.active().account_id == "2" and mgr.store.active().username == "iki"


@pytest.mark.parametrize("result,text", [
    (WindsorError("Windsor'a ulaşılamadı."), "Windsor'a ulaşılamadı."),
    ([], "Bağlı Instagram hesabı bulunamadı. Anahtar yanlış olabilir ya da hesabın "
         "ara programa (Windsor.ai) bağlı olmayabilir."),
])
def test_manual_entry(qtbot, mgr, listing, result, text):
    listing["result"] = result
    wiz = mgr.open_wizard()
    wiz.next_button.click()
    try_key(qtbot, wiz)
    assert text in wiz.message_label.text() and "KEY" not in wiz.message_label.text()
    wiz.next_button.click()
    assert not wiz.manual_id_edit.isHidden() and wiz.account_list.isHidden()
    wiz.manual_id_edit.setText("555")
    wiz.username_edit.setText("@elle")
    wiz.label_edit.setText("Elle")
    wiz.next_button.click()
    assert mgr.window_.config == Config("KEY", "555")


def test_unexpected_error_is_shown_without_key(qtbot, mgr, listing):
    listing["result"] = RuntimeError("KEY")
    wiz = mgr.open_wizard()
    wiz.next_button.click()
    try_key(qtbot, wiz)
    assert wiz.message_label.text() and "KEY" not in wiz.message_label.text()


def test_late_answer_for_old_key_ignored(qtbot, mgr, listing):
    gate = listing["gates"]["ESKI"] = threading.Event()
    listing["by_key"]["ESKI"] = [Account("9", "eski")]
    wiz = mgr.open_wizard()
    wiz.next_button.click()
    wiz.key_edit.setText("ESKI")
    wiz.test_button.click()
    wiz.key_edit.setText("YENI")
    gate.set()
    mgr.window_._pool.waitForDone(1000)
    qtbot.wait(50)
    assert not wiz.next_button.isEnabled() and wiz.account_list.count() == 0


def test_close_while_testing(qtbot, mgr, listing):
    gate = listing["gates"]["KEY"] = threading.Event()
    wiz = mgr.open_wizard()
    wiz.next_button.click()
    wiz.key_edit.setText("KEY")
    wiz.test_button.click()
    wiz.close()
    gate.set()
    qtbot.wait(100)
    assert mgr.store.list() == []
    assert mgr.open_wizard() is not wiz


def test_duplicate_account_message(qtbot, mgr, listing):
    mgr.store.add("A", "a", "1")
    wiz = mgr.open_wizard()
    wiz.next_button.click()
    try_key(qtbot, wiz)
    wiz.next_button.click()
    wiz.next_button.click()
    assert wiz.message_label.text() == "Bu hesap zaten ekli." and len(mgr.store.list()) == 1


def test_key_not_saved_warning(qtbot, mgr, listing):
    mgr.vault._given = MemoryBackend(broken=True)
    wiz = mgr.open_wizard()
    wiz.next_button.click()
    try_key(qtbot, wiz)
    wiz.next_button.click()
    wiz.next_button.click()
    assert mgr.window_.config.api_key == "KEY"
    assert mgr.window_.status_label.text() == (
        "Anahtar güvenli kasaya kaydedilemedi; yalnızca bu oturumda geçerli.")


def test_renew_key_only(qtbot, mgr, listing):
    p = mgr.store.add("A", "a", "1")
    mgr.save_key(p.id, "ESKI")
    wiz = mgr.open_wizard(p)
    try_key(qtbot, wiz, "YENI")
    wiz.next_button.click()
    assert mgr.vault.get(p.id) == "YENI" and mgr.store.list() == [p]
    assert mgr.window_.config.api_key == "YENI"


def test_renew_key_warns_when_account_not_in_list(qtbot, mgr, listing):
    listing["result"] = [Account("2", "baska")]
    p = mgr.store.add("A", "a", "1")
    wiz = mgr.open_wizard(p)
    try_key(qtbot, wiz, "YENI")
    assert "@a" in wiz.message_label.text() and not wiz.next_button.isEnabled()


def test_renew_allowed_when_list_unavailable(qtbot, mgr, listing):
    listing["result"] = WindsorError("Windsor'a ulaşılamadı.")
    p = mgr.store.add("A", "a", "1")
    wiz = mgr.open_wizard(p)
    try_key(qtbot, wiz, "YENI")
    wiz.next_button.click()
    assert mgr.vault.get(p.id) == "YENI"


def test_changed_key_needs_new_test(qtbot, mgr, listing):
    wiz = mgr.open_wizard()
    wiz.next_button.click()
    try_key(qtbot, wiz)
    wiz.key_edit.setText("BASKA")
    assert not wiz.next_button.isEnabled()


def test_failed_profile_write_keeps_wizard(qtbot, mgr, listing, monkeypatch):
    def boom(*a, **k):
        raise OSError
    wiz = mgr.open_wizard()
    wiz.next_button.click()
    try_key(qtbot, wiz)
    wiz.next_button.click()
    monkeypatch.setattr(mgr.store, "add", boom)
    wiz.next_button.click()
    assert wiz.isVisible() and "kaydedilemedi" in wiz.message_label.text()


def test_finish_blocked_while_busy(qtbot, mgr, listing):
    wiz = mgr.open_wizard()
    wiz.next_button.click()
    try_key(qtbot, wiz)
    wiz.next_button.click()
    mgr.window_._busy = True
    wiz.next_button.click()
    mgr.window_._busy = False
    assert mgr.store.list() == [] and "sürüyor" in wiz.message_label.text()


# --- yönetim ---
@pytest.fixture
def two(mgr):
    a, b = mgr.store.add("A", "a", "1"), mgr.store.add("B", "b", "2")
    mgr.save_key(a.id, "KA")
    mgr.save_key(b.id, "KB")
    mgr.apply()
    return a, b


def test_rename(mgr, two, monkeypatch):
    d = mgr.open_manager()
    monkeypatch.setattr(pm, "ask_names", lambda *a: ("Yeni Ad", "yeni"))
    d.rename(two[1].id)
    assert mgr.window_.windowTitle() == "Instagram Paylaş — Yeni Ad"
    assert "Yeni Ad" in d.rows[two[1].id].name_label.text()


def test_rename_error_asks_again(mgr, two, monkeypatch):
    answers = [("", "x"), ("Tamam", "x")]
    said = []
    monkeypatch.setattr(pm, "ask_names", lambda *a: answers.pop(0))
    monkeypatch.setattr(pm, "inform", lambda parent, text: said.append(text))
    mgr.open_manager().rename(two[0].id)
    assert said == ["Mağaza adı boş olamaz."] and mgr.store.get(two[0].id).label == "Tamam"


def test_remove(mgr, two, monkeypatch, images):
    mgr.window_.history.record(images(1), "x", "2", None)
    d = mgr.open_manager()
    monkeypatch.setattr(pm, "confirm_delete", lambda *a: False)
    d.remove(two[1].id)
    assert len(mgr.store.list()) == 2
    monkeypatch.setattr(pm, "confirm_delete", lambda *a: True)
    d.remove(two[1].id)
    assert [p.id for p in ProfileStore().list()] == [two[0].id]
    assert mgr.vault.get(two[1].id) is None
    assert mgr.window_.config == Config("KA", "1")
    assert len(mgr.window_.history.list()) == 1
    d.remove(two[0].id)
    assert mgr.window_.config == Config("", "") and d.rows == {}


def test_manager_closed_actions_while_busy(mgr, two, monkeypatch):
    d = mgr.open_manager()
    monkeypatch.setattr(pm, "confirm_delete", lambda *a: True)
    mgr.window_._set_busy(True)
    assert not d.rows[two[0].id].isEnabled() and not d.add_button.isEnabled()
    d.remove(two[0].id)
    mgr.window_._set_busy(False)
    assert len(mgr.store.list()) == 2 and d.rows[two[0].id].isEnabled()


def test_migrated_nameless_profile_asks_name(qtbot, monkeypatch):
    monkeypatch.setattr(hd, "ConfirmShareDialog", hd.ConfirmShareDialog)
    save_config(Config("K", "5"))
    monkeypatch.setattr(pm, "ask_names", lambda *a: ("Butik", "butik"))
    w = MainWindow(load_config())
    qtbot.addWidget(w)
    m = pb.install(w)
    qtbot.waitUntil(lambda: m.store.active().username == "butik", timeout=2000)
    assert "@butik" in w.connection_chip.text()


def test_ready_message_plain_and_short(qtbot, mgr, listing):
    listing["result"] = [Account("1", "bir")]
    wiz = mgr.open_wizard()
    wiz.next_button.click()
    try_key(qtbot, wiz)
    wiz.next_button.click()
    wiz.label_edit.setText("<b>x</b>" + "y" * 200)
    wiz.next_button.click()
    text = mgr.window_.status_label.text()
    assert text.startswith("&lt;b&gt;x&lt;/b&gt;") and text.endswith("… hazır.") and len(text) < 60
