"""Eski config.json ayarının profile taşınması: anahtar hiçbir aşamada kaybolmaz."""
import pytest

from conftest import MemoryBackend
from instapaylas.addons import profile_migrate as pm
from instapaylas.addons.profiles import ProfileStore
from instapaylas.addons.vault import KeyringVault
from instapaylas.config import DEFAULT_ACCOUNT_ID, Config, load_config, save_config


def boom(*a, **k):
    raise OSError


def test_new_user(vault):
    s = ProfileStore()
    assert pm.migrate(s, vault) == "none" and s.list() == []


def test_default_account(vault):
    save_config(Config("ANAHTAR", DEFAULT_ACCOUNT_ID))
    s = ProfileStore()
    assert pm.migrate(s, vault) == "done"
    p = s.active()
    assert (p.id, p.label, p.username, p.account_id) == (
        "varsayilan", "seckinbutika", "seckinbutika", DEFAULT_ACCOUNT_ID)
    assert vault.get("varsayilan") == "ANAHTAR"
    assert load_config() == Config("", DEFAULT_ACCOUNT_ID)
    assert "ANAHTAR" not in s.path.read_text(encoding="utf-8")


def test_other_account_needs_name(vault):
    save_config(Config("K", "5"))
    s = ProfileStore()
    pm.migrate(s, vault)
    assert (s.active().label, s.active().username) == ("Instagram hesabım", "")


def test_broken_vault_changes_nothing():
    save_config(Config("K", "5"))
    s = ProfileStore()
    assert pm.migrate(s, KeyringVault(MemoryBackend(broken=True))) == "vault_failed"
    assert load_config().api_key == "K" and s.list() == []


def test_profile_write_failure_keeps_old_key(vault, monkeypatch):
    save_config(Config("K", "5"))
    s = ProfileStore()
    monkeypatch.setattr(s, "add", boom)
    with pytest.raises(OSError):
        pm.migrate(s, vault)
    assert load_config().api_key == "K"


def test_interrupted_blanking_finishes_next_time(vault, monkeypatch):
    save_config(Config("K", "5"))
    s = ProfileStore()
    with monkeypatch.context() as m:
        m.setattr(pm, "save_config", boom)
        assert pm.migrate(s, vault) == "done"
    assert load_config().api_key == "K"
    assert pm.migrate(ProfileStore(), vault) == "done"
    assert load_config().api_key == "" and len(ProfileStore().list()) == 1


def test_unrelated_key_not_erased(vault):
    save_config(Config("K", "5"))
    pm.migrate(ProfileStore(), vault)
    save_config(Config("BASKA", "5"))
    assert pm.migrate(ProfileStore(), vault) == "none"
    assert load_config().api_key == "BASKA"


def test_odd_old_account_id_still_migrates(vault):
    save_config(Config("K", "eski-kimlik"))
    s = ProfileStore()
    assert pm.migrate(s, vault) == "done" and s.active().account_id == "eski-kimlik"
