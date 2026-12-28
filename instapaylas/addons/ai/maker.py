"""Görsel hazırlama akışı: fotoğrafı ve sahneyi alır, sonucu diske yazar.

Ham sonuç ``<veri>/ai/<id>.yeni.jpg`` olarak yazılır; onaylanınca ``<id>.jpg`` olur ve *Hazırladıklarım*'daki
görselin kaynağı olarak kalır. ``.yeni`` kalan dosya, program yarıda kapandığı için sahipsiz kalmış sonuçtur.
"""
from __future__ import annotations

import io
import json
import logging
from dataclasses import dataclass, replace
from pathlib import Path

import requests
from PIL import Image

from ... import storage
from ..studio.edit import Crop, EditError, Recipe, open_photo, render, save_jpeg, turned
from ..studio.store import StudioStore
from .accounts import FREE, AiAccounts
from .cutout import AiError, CutModel, check_mask, place, studio_background
from .scenes import RATIOS, Scene, edit_prompt, empty_prompt
from .services import NAMES, draw_scene, edit_photo

log = logging.getLogger(__name__)
SENT_SIDE = 2048
FRESH = ".yeni.jpg"


@dataclass(frozen=True)
class Request:
    photo: Path
    turns: int
    scene: Scene
    ratio: str
    note: str
    provider: str


@dataclass(frozen=True)
class Made:
    raw: Path
    cost: float | None = None
    paid: bool = False


class AiMaker:
    def __init__(self, accounts: AiAccounts, store: StudioStore, cut=None, session=None) -> None:
        self.accounts, self.store = accounts, store
        self.cut = cut or CutModel()
        self.session = session or requests.Session()
        self.root = storage.data_dir() / "ai"
        self._kept: dict[Path, Path] = {}

    def needs(self, scene: Scene, provider: str) -> str:
        """Bu sahne için eksik olan; eksik yoksa boş."""
        have = self.accounts.list()
        if provider == FREE:
            return "" if scene.backdrop or "cloudflare" in have else "Bu sahne için ücretsiz Cloudflare hesabı ekle."
        return "" if provider in have else f"{NAMES[provider]} hesabı ekli değil."

    def sent_photo(self, request: Request) -> Image.Image:
        try:
            return turned(open_photo(request.photo, SENT_SIDE), request.turns)
        except EditError as exc:
            raise AiError(str(exc)) from None

    def _key(self, firm: str) -> str:
        key = self.accounts.key(firm)
        if not key:
            raise AiError(f"{NAMES[firm]} anahtarı kasada bulunamadı. Hesaplar'dan yeniden ekle.")
        return key

    def make(self, request: Request) -> Made:
        """Uzun sürer; arka planda çağrılır. Ücretli firmada tek istek atar."""
        missing = self.needs(request.scene, request.provider)
        if missing:
            raise AiError(missing)
        photo = self.sent_photo(request)
        try:
            self.root.mkdir(parents=True, exist_ok=True)  # yazılamayacaksa ücret ödenmeden anlaşılsın
        except OSError:
            raise AiError("Sonuç klasörü açılamadı; diski kontrol et.") from None
        paid = request.provider != FREE
        cost = None
        if paid:
            image, cost = self._paid(request, photo)
        else:
            image = self._free(request, photo)
        raw = self.root / f"{storage.new_id()}{FRESH}"
        try:
            save_jpeg(image, raw)
        except OSError:
            text = "Görsel hazırlandı ama diske yazılamadı; diskte yer aç."
            raise AiError(text + (" Ücret yazılmış olabilir." if paid else ""), unsure=paid) from None
        return Made(raw, cost, paid)

    def _paid(self, request: Request, photo: Image.Image) -> tuple[Image.Image, float | None]:
        firm, options = request.provider, {}
        if firm == "openrouter":
            ratios = self.accounts.setting(firm, "ratios").split(",")
            options = {"model": self.accounts.setting(firm, "model"), "send_ratio": request.ratio in ratios}
        out = io.BytesIO()
        Image.frombytes("RGB", photo.size, photo.tobytes()).save(out, "JPEG", quality=92)  # EXIF ve konum gitmez
        result = edit_photo(firm, self._key(firm), out.getvalue(), edit_prompt(request.scene, request.note),
                            request.ratio, self.session, **options)
        return result.image, result.cost

    def _free(self, request: Request, photo: Image.Image) -> Image.Image:
        size, scene = RATIOS[request.ratio], request.scene
        mask = self.cut.mask(photo)
        check_mask(mask)  # günlük hak boşa gitmesin
        if scene.backdrop:
            background = studio_background(scene, size)
        else:
            background = draw_scene(self.accounts.setting("cloudflare", "account_id"), self._key("cloudflare"),
                                    empty_prompt(scene), request.ratio, self.session)
        return place(photo, mask, background, size)

    def keep(self, raw: Path) -> Path:
        """Sonucu *Hazırladıklarım*'a koyar; sonradan yazı ve kırpma değiştirilebilir."""
        if raw in self._kept:
            return self._kept[raw]
        source = raw.with_name(raw.name.replace(FRESH, ".jpg"))
        try:
            image = open_photo(raw)
            shape = image.width / image.height
            nearest = min(("4:5", "1:1"), key=lambda r: abs(shape - RATIOS[r][0] / RATIOS[r][1]))
            recipe = replace(Recipe(), feed=Crop(nearest))
            # Önce kayıt, sonra ad: program arada kapanırsa ".yeni" kalır ve açılışta kurtarılır.
            path = self.store.add(render(image, recipe, "feed"), source, recipe)
            try:
                raw.replace(source)
            except OSError:
                self.store.delete(path)
                raise
        except (OSError, EditError):
            raise AiError("Görsel kaydedilemedi; diskte yer olduğunu kontrol et.") from None
        self._kept[raw] = path
        return path

    def discard(self, raw: Path) -> None:
        try:
            raw.unlink(missing_ok=True)
        except OSError:
            pass

    def _used(self) -> set[Path] | None:
        """Hazırlanan görsellerin kaynakları; biri bile okunamazsa None."""
        try:
            return {Path(json.loads(note.read_text(encoding="utf-8"))["source"])
                    for note in self.store.root.glob("*.json")}
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def clean(self) -> int:
        """Açılışta: yarıda kalan sonuçları kurtarır (sayısını döndürür), kullanılmayan kaynakları siler."""
        saved, used = 0, self._used()
        for raw in sorted(self.root.glob(f"*{FRESH}")):
            source = raw.with_name(raw.name.replace(FRESH, ".jpg"))
            try:
                if used is not None and source in used:
                    raw.replace(source)  # kaydı yazılmış, yalnızca adı değişmemiş
                else:
                    self.keep(raw)
                    saved += 1
            except (AiError, OSError):
                log.warning("Yarıda kalan sonuç kurtarılamadı: %s", raw.name)
        used = self._used()
        if used is None:
            return saved  # hangisi kullanılıyor belli değil: hiçbiri silinmez
        for path in self.root.glob("*.jpg"):
            if path not in used and not path.name.endswith(FRESH):
                self.discard(path)
        return saved
