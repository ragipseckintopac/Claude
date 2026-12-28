"""Yapay zekâ hesapları. Anahtarlar işletim sisteminin kasasında, geri kalanı ai.json'da durur."""
from __future__ import annotations

from ... import storage
from .. import vault as vault_module
from ..vault import VaultError
from .cutout import AiError

NAMES = {"google": "Google Gemini", "openai": "OpenAI", "openrouter": "OpenRouter", "cloudflare": "Cloudflare"}
FIRMS = ("google", "openai", "openrouter", "cloudflare")
FREE = "free"
STARTS = {"google": ("AIza", "AQ."), "openai": ("sk-",), "openrouter": ("sk-or-",)}


def clean(key: str) -> str:
    return key.strip().strip("\"'").strip()


def detect(key: str) -> str | None:
    """Anahtarın firmasını yalnızca biçiminden tanır. Emin olunamayan anahtar kullanıcıya sorulur:

    denemek için bir firmaya göndermek, anahtarı yabancı birine vermek olurdu.
    """
    key = clean(key)
    if not key or any(c.isspace() for c in key):
        return None
    if key.startswith("sk-or-"):
        return "openrouter"
    if key.startswith(("sk-proj-", "sk-svcacct-")) or (key.startswith("sk-") and "T3BlbkFJ" in key):
        return "openai"  # düz "sk-" başka firmalarda da var
    if key.startswith(("AIza", "AQ.")):
        return "google"
    return None


class AiAccounts:
    def __init__(self, vault=None) -> None:
        self._vault = vault or vault_module.default_vault()
        self._path = storage.data_dir() / "ai.json"
        data, self.warning = storage.read_json(self._path, {})
        raw = data.get("accounts")
        raw = raw if isinstance(raw, dict) else {}
        self._accounts: dict[str, dict[str, str]] = {
            firm: {k: v for k, v in settings.items() if isinstance(v, str)}
            for firm, settings in raw.items() if firm in FIRMS and isinstance(settings, dict)}
        self._selected = data.get("selected")
        self.foreign_keys = set  # programın başka işteki (Windsor) anahtarları; install.py bağlar

    def refuse(self, firm: str, key: str) -> str:
        """Bu anahtar bu firmaya gönderilmemeliyse nedeni; uygunsa boş."""
        key, known = clean(key), detect(key)
        if key in self.foreign_keys():
            return "Bu, Instagram paylaşımı için kullandığın anahtar. Buraya yapay zekâ firmasının anahtarı gerekiyor."
        if known and known != firm:
            return f"Bu bir {NAMES[known]} anahtarı; {NAMES[firm]} olarak kaydedilemez."
        starts = STARTS.get(firm)
        fits = key.startswith(starts) if starts else not key.startswith(("sk-", "AIza", "AQ."))
        if not fits or key.startswith("sk-ant-"):
            return (f"Bu, {NAMES[firm]} anahtarına benzemiyor; yabancı birine gitmesin diye denenmedi. "
                    "Doğru sayfadan yeniden kopyala.")
        return ""

    def list(self) -> list[str]:
        return list(self._accounts)

    @property
    def selected(self) -> str:
        return self._selected if self._selected in self._accounts else FREE

    @selected.setter
    def selected(self, firm: str) -> None:
        self._selected = firm
        self._write(self._accounts)

    def key(self, firm: str) -> str | None:
        try:
            return self._vault.get(f"ai-{firm}")
        except VaultError as exc:
            raise AiError(str(exc)) from None

    def setting(self, firm: str, name: str) -> str:
        return self._accounts.get(firm, {}).get(name, "")

    def save(self, firm: str, key: str, **settings: str) -> None:
        try:
            self._vault.set(f"ai-{firm}", clean(key))
        except VaultError as exc:
            raise AiError(str(exc)) from None
        self._write({**self._accounts, firm: settings})

    def set(self, firm: str, **settings: str) -> None:
        self._write({**self._accounts, firm: {**self._accounts.get(firm, {}), **settings}})

    def delete(self, firm: str) -> None:
        try:
            self._vault.delete(f"ai-{firm}")
        except VaultError as exc:
            raise AiError(str(exc)) from None
        self._write({f: s for f, s in self._accounts.items() if f != firm})

    def _write(self, accounts: dict) -> None:
        try:
            storage.write_json(self._path, {"selected": self._selected, "accounts": accounts})
        except OSError:
            raise AiError("Hesap bilgisi diske yazılamadı.") from None
        self._accounts = accounts
