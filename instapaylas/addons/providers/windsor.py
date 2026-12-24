"""Windsor.ai: paylaşım için mevcut WindsorClient olduğu gibi kullanılır."""
from __future__ import annotations

import requests

from ...windsor import WindsorClient, WindsorError
from .base import Account

ACCOUNTS_URL = "https://onboard.windsor.ai/api/common/ds-accounts"
_PREFIX = "instagram__"


class WindsorProvider:
    id = "windsor"
    name = "Windsor.ai"
    key_help = (
        "Anahtarı Windsor.ai'de Settings → API Access bölümünde bulabilirsin. "
        "Orada yazma işlemlerinin (write actions) açık olması gerekir."
    )
    key_url = "https://onboard.windsor.ai/"
    signup_url = "https://windsor.ai/pricing/"

    def client(self, api_key: str, account_id: str) -> WindsorClient:
        return WindsorClient(api_key, account_id)

    def list_accounts(self, api_key: str) -> list[Account]:
        # İstek adresi anahtarı taşır: ağ hatasının ve yanıtın metni mesaja konmaz.
        try:
            resp = requests.get(
                ACCOUNTS_URL, params={"datasource": "instagram", "api_key": api_key}, timeout=30)
        except requests.RequestException:
            raise WindsorError("Windsor'a ulaşılamadı. İnternet bağlantını kontrol et.") from None
        if resp.status_code in (401, 403):
            raise WindsorError("Windsor anahtarı kabul etmedi. Anahtarı kontrol et.")
        if not resp.ok:
            raise WindsorError(f"Windsor hesap listesini vermedi (HTTP {resp.status_code}).")
        try:
            data = resp.json()
            rows = data["data"] if isinstance(data, dict) else data
            if not isinstance(rows, list):
                raise TypeError
            found = []
            for row in rows:
                if str(row.get("datasource", "instagram")) != "instagram":
                    continue
                account_id = str(row["account_id"]).removeprefix(_PREFIX)
                found.append(Account(account_id, str(row.get("account_name") or account_id)))
            return found
        except (ValueError, KeyError, TypeError, AttributeError):
            raise WindsorError("Windsor'dan gelen hesap listesi anlaşılamadı.") from None
