"""Eski düzenin (config.json içinde düz anahtar) profile ve kasaya taşınması.

Sıra önemlidir: kasaya yaz ve doğrula → profili yaz → config.json'daki anahtarı boşalt.
Hangi adımda kesilirse kesilsin anahtar en az bir yerde kalır; sabit kimlik sayesinde
sonraki açılış kaldığı yerden tamamlar.
"""
from __future__ import annotations

from ..config import DEFAULT_ACCOUNT_ID, Config, load_config, save_config
from .vault import VaultError

LEGACY_ID = "varsayilan"


def _blank(cfg: Config) -> None:
    try:
        save_config(Config("", cfg.account_id))
    except OSError:
        pass  # sonraki açılışta yeniden denenir


def migrate(store, vault) -> str:
    """"none": taşınacak bir şey yok, "done": taşındı, "vault_failed": kasa açılamadı, eski düzen sürer."""
    cfg = load_config()
    if not cfg.api_key:
        return "none"
    if store.list():
        try:
            same = vault.get(LEGACY_ID) == cfg.api_key
        except VaultError:
            return "none"
        if not same:
            return "none"
        _blank(cfg)
        return "done"
    try:
        vault.set(LEGACY_ID, cfg.api_key)
    except VaultError:
        return "vault_failed"
    account_id = cfg.account_id.strip() or DEFAULT_ACCOUNT_ID
    ours = account_id == DEFAULT_ACCOUNT_ID
    store.add("seckinbutika" if ours else "Instagram hesabım", "seckinbutika" if ours else "",
              account_id, id=LEGACY_ID, allow_empty_username=True)
    _blank(cfg)
    return "done"
