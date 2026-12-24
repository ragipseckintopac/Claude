"""Anahtar kasası."""
import sys

import pytest

from conftest import MemoryBackend
from instapaylas.addons.vault import KeyringVault, VaultError


def test_roundtrip():
    v = KeyringVault(MemoryBackend())
    v.set("a", "K")
    assert v.get("a") == "K"
    v.delete("a")
    assert v.get("a") is None
    v.delete("a")


def test_set_verifies_readback():
    b = MemoryBackend()
    b.set_password = lambda *a: None
    with pytest.raises(VaultError):
        KeyringVault(b).set("a", "K")


@pytest.mark.parametrize("call", [
    lambda v: v.get("a"), lambda v: v.set("a", "GIZLI"), lambda v: v.delete("a")])
def test_backend_errors_hide_key(call):
    with pytest.raises(VaultError) as e:
        call(KeyringVault(MemoryBackend(broken=True)))
    assert "GIZLI" not in str(e.value)
    assert e.value.__suppress_context__


@pytest.mark.skipif(sys.platform != "win32", reason="yalnızca Windows")
def test_real_windows_vault():
    from instapaylas.addons.vault import system_backend
    v = KeyringVault(system_backend())
    try:
        v.set("instapaylas-test", "deneme")
        assert v.get("instapaylas-test") == "deneme"
    finally:
        v.delete("instapaylas-test")
    assert v.get("instapaylas-test") is None
