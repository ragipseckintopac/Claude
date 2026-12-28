import threading

import pytest
import requests
from PySide6.QtWidgets import QLabel, QLineEdit

from instapaylas.addons.ai import accounts_dialog as mod
from instapaylas.addons.ai.accounts import AiAccounts
from instapaylas.addons.ai.accounts_dialog import AccountsDialog
from instapaylas.addons.ai.cutout import AiError
from instapaylas.addons.ai.services import CheckUnavailable, RouterModel

ID = "a" * 32


@pytest.fixture
def seen(monkeypatch):
    calls = []
    monkeypatch.setattr(mod, "check", lambda firm, key, session, **kw: calls.append((firm, key, kw)))
    monkeypatch.setattr(mod, "openrouter_models", lambda session: [
        RouterModel("g/nano-banana", "Nano", ("4:5", "1:1")), RouterModel("b/foto", "Foto")])
    return calls


@pytest.fixture
def dialog(qtbot, seen):
    d = AccountsDialog(AiAccounts(), requests.Session())
    qtbot.addWidget(d)
    d.show()
    return d


def wait(qtbot, d):
    qtbot.waitUntil(lambda: not d.testing, timeout=3000)


def text(d):
    return " ".join(w.text() for w in d.findChildren(QLabel) if w.isVisible())


def test_paste_recognises_firm_and_saves(dialog, qtbot, seen, vault):
    assert dialog.key_edit.echoMode() == QLineEdit.Password
    dialog.key_edit.setText(" AIzaX\n")
    assert dialog.firm_combo.currentData() == "google" and "Google Gemini anahtarı" in text(dialog)
    with qtbot.waitSignal(dialog.changed):
        dialog.save_button.click()
    assert seen == [("google", "AIzaX", {})]
    assert dialog.accounts.list() == ["google"] and dialog.accounts.selected == "google"
    assert dialog.key_edit.text() == "" and "google" in dialog.rows


def test_unknown_key_is_not_sent_until_firm_is_chosen(dialog, qtbot, seen):
    dialog.key_edit.setText("sk-0123456789")
    assert "tanınmadı" in text(dialog)
    dialog.save_button.click()
    assert seen == [] and not dialog.testing
    dialog.choose("openai")
    dialog.save_button.click()
    wait(qtbot, dialog)
    assert seen[0][0] == "openai"


def test_key_of_another_firm_is_not_sent(dialog, seen):
    dialog.key_edit.setText("sk-or-v1-abc")
    dialog.choose("openai")
    dialog.save_button.click()
    assert seen == [] and "OpenRouter" in dialog.message_label.text()


def test_unknown_key_after_known_one_resets_choice(dialog, seen):
    dialog.key_edit.setText("AIzaX")
    dialog.key_edit.setText("9f8e7d")
    dialog.save_button.click()
    assert dialog.firm_combo.currentData() is None and seen == []


def test_invalid_key_is_not_saved_and_stays(dialog, qtbot, monkeypatch):
    def bad(*a, **k):
        raise AiError("geçersiz")
    monkeypatch.setattr(mod, "check", bad)
    dialog.key_edit.setText("AIzaX")
    dialog.save_button.click()
    wait(qtbot, dialog)
    assert dialog.accounts.list() == [] and dialog.key_edit.text() == "AIzaX"
    assert "geçersiz" in dialog.message_label.text() and not dialog.anyway_button.isVisible()


def test_offline_key_can_be_saved_untested(dialog, qtbot, monkeypatch):
    def offline(*a, **k):
        raise CheckUnavailable("İnternet yok")
    monkeypatch.setattr(mod, "check", offline)
    dialog.key_edit.setText("AIzaX")
    dialog.save_button.click()
    wait(qtbot, dialog)
    assert dialog.accounts.list() == [] and dialog.anyway_button.isVisible()
    dialog.key_edit.setText("AIzaY")
    assert not dialog.anyway_button.isVisible()
    dialog.save_button.click()
    wait(qtbot, dialog)
    dialog.anyway_button.click()
    assert dialog.accounts.key("google") == "AIzaY" and not dialog.anyway_button.isVisible()


def test_cloudflare_asks_account_id(qtbot, seen):
    d = AccountsDialog(AiAccounts(), requests.Session(), firm="cloudflare")
    qtbot.addWidget(d)
    d.show()
    assert d.id_edit.isVisible() and "ücretsiz" in text(d).lower()
    d.key_edit.setText("cf-token")
    d.id_edit.setText(f" {ID.upper()} ")
    d.save_button.click()
    wait(qtbot, d)
    assert seen == [("cloudflare", "cf-token", {"account_id": ID})]
    assert d.accounts.setting("cloudflare", "account_id") == ID
    assert d.accounts.selected == "free"  # Cloudflare, ücretsiz yolun parçasıdır


def test_openrouter_model_choice(dialog, qtbot):
    dialog.key_edit.setText("sk-or-v1-abc")
    dialog.save_button.click()
    wait(qtbot, dialog)
    a = dialog.accounts
    assert a.setting("openrouter", "model") == "g/nano-banana" and a.setting("openrouter", "ratios") == "4:5,1:1"
    combo = dialog.model_combo
    assert [combo.itemData(i).id for i in range(combo.count())] == ["g/nano-banana", "b/foto"]
    combo.setCurrentIndex(1)
    assert a.setting("openrouter", "model") == "b/foto" and a.setting("openrouter", "ratios") == ""


def test_openrouter_saved_when_list_is_unavailable(dialog, qtbot, monkeypatch):
    def fail(session):
        raise CheckUnavailable("yok")
    monkeypatch.setattr(mod, "openrouter_models", fail)
    dialog.key_edit.setText("sk-or-v1-abc")
    dialog.save_button.click()
    wait(qtbot, dialog)
    assert dialog.accounts.list() == ["openrouter"]


def test_reopening_shows_saved_model(qtbot, seen):
    a = AiAccounts()
    a.save("openrouter", "sk-or-1", model="b/foto")
    d = AccountsDialog(a, requests.Session())
    qtbot.addWidget(d)
    qtbot.waitUntil(lambda: d.model_combo.count() == 2)
    assert d.model_combo.currentData().id == "b/foto" and a.setting("openrouter", "model") == "b/foto"


def test_delete_asks_first(dialog, qtbot, monkeypatch):
    dialog.key_edit.setText("AIzaX")
    dialog.save_button.click()
    wait(qtbot, dialog)
    monkeypatch.setattr(mod, "ask_delete", lambda *a: False)
    dialog.rows["google"].delete_button.click()
    assert dialog.accounts.list() == ["google"]
    monkeypatch.setattr(mod, "ask_delete", lambda *a: True)
    dialog.rows["google"].delete_button.click()
    assert dialog.accounts.list() == [] and "google" not in dialog.rows


def test_vault_error_is_shown(dialog, qtbot, vault):
    dialog.key_edit.setText("AIzaX")
    vault._given.broken = True
    dialog.save_button.click()
    wait(qtbot, dialog)
    assert "kasa" in dialog.message_label.text() and dialog.accounts.list() == []


def test_closing_during_test_saves_nothing(dialog, qtbot, monkeypatch):
    go, done = threading.Event(), threading.Event()

    def slow(*a, **k):
        go.wait(3)
        done.set()
    monkeypatch.setattr(mod, "check", slow)
    dialog.key_edit.setText("AIzaX")
    dialog.save_button.click()
    dialog.reject()
    go.set()
    done.wait(3)
    qtbot.wait(50)
    assert dialog.accounts.list() == []


def test_explains_subscriptions_and_steps(dialog):
    t = text(dialog)
    assert "ChatGPT Plus" in t and "Gemini" in t
    for firm in ("google", "openai", "openrouter", "cloudflare"):
        dialog.choose(firm)
        assert mod.KEY_PAGES[firm] in dialog.steps_label.text().replace("&amp;", "&")
        assert "3." in dialog.steps_label.text()


@pytest.mark.parametrize("firm", ["google", "openai", "openrouter", "cloudflare"])
@pytest.mark.parametrize("key", ["sk-ant-api03-x", "WINDSOR", "sk-0123456789"])
def test_firm_chosen_first_then_wrong_key(dialog, seen, firm, key):
    """Asıl yol bu: anahtar sayfasının bağlantısı firma seçilince çıkar."""
    dialog.accounts.foreign_keys = lambda: {"WINDSOR"}
    dialog.choose(firm)
    dialog.id_edit.setText(ID)
    dialog.key_edit.setText(key)
    dialog.save_button.click()
    assert seen == [] and not dialog.testing and dialog.message_label.text()


def test_choosing_firm_after_paste_confirms_ambiguous_key(dialog, qtbot, seen):
    dialog.choose("openai")
    dialog.key_edit.setText("sk-0123456789")
    assert dialog.firm_combo.currentData() is None and "yukarıdan seç" in text(dialog)
    dialog.choose("openai")
    dialog.save_button.click()
    wait(qtbot, dialog)
    assert [c[0] for c in seen] == ["openai"]
