"""Ara programlar: Instagram'da paylaşımı yapan, kullanıcının abone olduğu servisler.

Yeni bir ara program şunları sunar: id, name, key_help, key_url, signup_url,
list_accounts(api_key) -> [Account] (yalnızca okur) ve client(api_key, account_id).
client; upload_images(paths) ve create_post(urls, caption) sunar. Hatalar WindsorError ya da
alt sınıfı olmalı ve sonucu belirsiz hatalarda ambiguous=True taşımalıdır: "paylaşılmış
olabilir" uyarısı buna dayanır.
"""
from __future__ import annotations

from .base import Account
from .windsor import WindsorProvider

PROVIDERS = {p.id: p for p in (WindsorProvider(),)}


def get_provider(provider_id: str):
    return PROVIDERS[provider_id]


__all__ = ["Account", "PROVIDERS", "get_provider"]
