"""Yapay zekânın çizdiği boş arka planlar: ``<veri>/brand_backdrops/<id>.jpg``.

Firmaya yalnızca konu tarifi ve üç renk gider; mesaj, mağaza adı, logo ve ürün fotoğrafı gitmez.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import requests

from ...storage import data_dir, new_id
from ..ai.accounts import AiAccounts
from ..ai.cutout import AiError
from ..ai.services import NAMES, draw_image, draw_scene
from ..studio.edit import save_jpeg
from .kit import Brand
from .message import Topic

RATIO = "9:16"  # gönderide ortası kullanılır


@dataclass(frozen=True)
class Backdrop:
    path: Path
    cost: float | None
    paid: bool


def backdrop_prompt(topic: Topic, brand: Brand) -> str:
    return (f"Elegant empty background artwork for a fashion boutique's social media poster: {topic.scene}. "
            f"Use a harmonious palette built around {brand.dark}, {brand.light} and {brand.accent}. "
            "Keep the centre calm, soft and uncluttered, with the detail near the edges. "
            "No text, no letters, no numbers, no logo, no watermark. No people, no mannequin, no clothes.")


class Backdrops:
    def __init__(self, accounts: AiAccounts | None, session=None, root: Path | None = None) -> None:
        self.accounts = accounts
        self.session = session or requests.Session()
        self.root = Path(root) if root else data_dir() / "brand_backdrops"

    def firms(self) -> list[str]:
        return self.accounts.list() if self.accounts is not None else []

    def make(self, topic: Topic, brand: Brand, firm: str) -> Backdrop:
        """Uzun sürer; arka planda çağrılır. Tek istek atar, sonucu göstermeden önce diske yazar."""
        key = self.accounts.key(firm)
        if not key:
            raise AiError(f"{NAMES[firm]} anahtarı kasada bulunamadı. Hesaplar'dan yeniden ekle.")
        try:
            self.root.mkdir(parents=True, exist_ok=True)  # yazılamayacaksa ücret ödenmeden anlaşılsın
        except OSError:
            raise AiError("Arka plan klasörü açılamadı; diski kontrol et.") from None
        prompt, paid, cost = backdrop_prompt(topic, brand), firm != "cloudflare", None
        if paid:
            options = {}
            if firm == "openrouter":
                ratios = self.accounts.setting(firm, "ratios").split(",")
                options = {"model": self.accounts.setting(firm, "model"), "send_ratio": RATIO in ratios}
            result = draw_image(firm, key, prompt, RATIO, self.session, **options)
            image, cost = result.image, result.cost
        else:
            image = draw_scene(self.accounts.setting(firm, "account_id"), key, prompt, RATIO, self.session)
        path = self.root / f"{new_id()}.jpg"
        try:
            save_jpeg(image, path)
        except OSError:
            text = "Arka plan çizildi ama diske yazılamadı; diskte yer aç."
            raise AiError(text + (" Ücret yazılmış olabilir." if paid else ""), unsure=paid) from None
        return Backdrop(path, cost, paid)

    def list(self) -> list[Path]:
        try:
            found = [(p.stat().st_mtime_ns, p.name, p) for p in self.root.glob("*.jpg")]
        except OSError:
            return []
        return [p for *_, p in sorted(found, reverse=True)]

    def delete(self, path: Path) -> None:
        if Path(path).parent != self.root:
            return
        try:
            Path(path).unlink(missing_ok=True)
        except OSError:
            pass
