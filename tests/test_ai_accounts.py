import json

import pytest

from instapaylas.addons.ai.accounts import AiAccounts, clean, detect
from instapaylas.addons.ai.cutout import AiError
from instapaylas.addons.vault import KeyringVault
from instapaylas.storage import data_dir


@pytest.mark.parametrize("key,firm", [
    ("AIzaSyA1234567890", "google"), ("AQ.Ab8RN6I", "google"), ("sk-proj-abc", "openai"),
    ("sk-svcacct-abc", "openai"), ("sk-abc" + "T3Blbk" + "FJdef", "openai"), ("sk-or-v1-abc", "openrouter"),
    ("  sk-or-v1-abc \n", "openrouter"),
    ("sk-ant-api03-abc", None), ("sk-0123456789abcdef", None),  # 'sk-' kullanan başka firmalar da var
    ("9f8e7d6c5b4a", None), ("", None), ("sk-proj-abc def", None),
])
def test_detect(key, firm):
    assert detect(key) == firm


def test_clean_removes_spaces_quotes_and_newlines():
    assert clean(' "sk-or-v1-abc"\n') == "sk-or-v1-abc"


def test_key_only_in_vault():
    a = AiAccounts()
    a.save("openrouter", "sk-or-GIZLI", model="x/y")
    a.save("cloudflare", "cf-GIZLI", account_id="a" * 32)
    text = (data_dir() / "ai.json").read_text(encoding="utf-8")
    assert "GIZLI" not in text
    again = AiAccounts()
    assert again.list() == ["openrouter", "cloudflare"]
    assert again.key("openrouter") == "sk-or-GIZLI" and again.setting("openrouter", "model") == "x/y"
    assert again.setting("cloudflare", "account_id") == "a" * 32 and again.setting("google", "model") == ""


def test_selected_is_remembered():
    a = AiAccounts()
    assert a.selected == "free"
    a.save("google", "AIzaX")
    a.selected = "google"
    assert AiAccounts().selected == "google"
    a.delete("google")
    assert AiAccounts().selected == "free"


def test_save_failure_keeps_old_key(vault):
    a = AiAccounts()
    a.save("google", "AIzaOLD")
    vault._given.broken = True
    with pytest.raises(AiError) as e:
        a.save("google", "AIzaNEW")
    vault._given.broken = False
    assert a.key("google") == "AIzaOLD" and "AIzaNEW" not in str(e.value)


def test_new_account_not_listed_when_vault_fails(vault):
    vault._given.broken = True
    a = AiAccounts()
    with pytest.raises(AiError):
        a.save("google", "AIzaNEW")
    assert a.list() == [] and AiAccounts().list() == []


def test_change_setting_without_touching_key(vault):
    a = AiAccounts()
    a.save("openrouter", "sk-or-1", model="a/b")
    a.set("openrouter", model="c/d")
    assert AiAccounts().setting("openrouter", "model") == "c/d" and a.key("openrouter") == "sk-or-1"


def test_delete_removes_key_and_entry(vault):
    a = AiAccounts()
    a.save("google", "AIzaOLD")
    a.delete("google")
    assert a.list() == [] and a.key("google") is None and vault._given.data == {}


def test_corrupt_file_is_backed_up():
    data_dir().mkdir(parents=True, exist_ok=True)
    (data_dir() / "ai.json").write_text("{bozuk", encoding="utf-8")
    assert AiAccounts().list() == []
    assert list(data_dir().glob("ai.json.bozuk-*"))


def test_wrong_shapes_are_ignored():
    (data_dir() / "ai.json").write_text(json.dumps(
        {"selected": 5, "accounts": {"google": "x", "bilinmeyen": {}, "openai": {"model": 3}}}))
    a = AiAccounts()
    assert a.list() == ["openai"] and a.selected == "free" and a.setting("openai", "model") == ""


def test_vault_unreadable_is_told_without_raw_text(vault):
    a = AiAccounts()
    a.save("google", "AIzaX")
    vault._given.broken = True
    with pytest.raises(AiError) as e:
        a.key("google")
    assert "GIZLI" not in str(e.value)


@pytest.mark.parametrize("firm,key,ok", [
    ("google", "AIzaX", True), ("google", "sk-ant-1", False), ("google", "9f8e7d", False),
    ("openai", "sk-0123", True), ("openai", "sk-ant-1", False), ("openai", "sk-or-1", False),
    ("openai", "9f8e7d", False), ("openrouter", "sk-or-1", True), ("openrouter", "sk-1", False),
    ("cloudflare", "9f8e7d", True), ("cloudflare", "sk-ant-1", False), ("cloudflare", "AIzaX", False),
    ("cloudflare", "WINDSOR", False),
])
def test_refuse_key_that_belongs_elsewhere(firm, key, ok):
    a = AiAccounts()
    a.foreign_keys = lambda: {"WINDSOR"}
    text = a.refuse(firm, key)
    assert (text == "") is ok and key not in text
