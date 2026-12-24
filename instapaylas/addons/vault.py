"""Anahtar kasası: API anahtarları işletim sisteminin güvenli kasasında durur.

Hata mesajları kasanın kendi metnini taşımaz: içinde anahtar geçebilir.
"""
from __future__ import annotations

import sys

SERVICE = "InstaPaylas"


class VaultError(Exception):
    """Kasa okunamadı ya da yazılamadı (mesaj Türkçe, anahtar içermez)."""


def system_backend():
    # Arka uç doğrudan seçilir: derlenmiş programda eklenti keşfi çalışmayabilir.
    if sys.platform == "win32":
        from keyring.backends.Windows import WinVaultKeyring
        return WinVaultKeyring()
    if sys.platform == "darwin":
        from keyring.backends.macOS import Keyring
        return Keyring()
    import keyring
    return keyring.get_keyring()


class KeyringVault:
    def __init__(self, backend=None) -> None:
        self._given = backend

    def _backend(self):
        if self._given is None:
            self._given = system_backend()
        return self._given

    def get(self, profile_id: str) -> str | None:
        try:
            return self._backend().get_password(SERVICE, profile_id)
        except Exception:
            raise VaultError("Güvenli anahtar kasası okunamadı.") from None

    def set(self, profile_id: str, key: str) -> None:
        try:
            self._backend().set_password(SERVICE, profile_id, key)
        except Exception:
            raise VaultError("Anahtar güvenli kasaya yazılamadı.") from None
        if self.get(profile_id) != key:
            raise VaultError("Anahtar güvenli kasaya yazılamadı.")

    def delete(self, profile_id: str) -> None:
        if self.get(profile_id) is None:
            return
        try:
            self._backend().delete_password(SERVICE, profile_id)
        except Exception:
            raise VaultError("Anahtar güvenli kasadan silinemedi.") from None


def default_vault() -> KeyringVault:
    return KeyringVault()
