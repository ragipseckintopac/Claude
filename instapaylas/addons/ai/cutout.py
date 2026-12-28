"""Ürünü fotoğraftan bilgisayarda keser ve yeni bir fona yerleştirir. Fotoğraf hiçbir yere gönderilmez."""
from __future__ import annotations

import hashlib
import logging
import math
import os
from pathlib import Path
from typing import Callable

import numpy as np
import requests
from PIL import Image, ImageColor, ImageFilter, ImageOps

from ...storage import data_dir
from .scenes import Scene

log = logging.getLogger(__name__)

# ISNet (DIS), Apache 2.0; dosyayı rembg projesi dağıtıyor.
MODEL_URL = "https://github.com/danielgatis/rembg/releases/download/v0.0.0/isnet-general-use.onnx"
MODEL_SHA256 = "60920e99c45464f2ba57bee2ad08c919a52bbf852739e96947fbb4358c0d964a"
MODEL_SIZE = 178648008

SIDE = 1024
MIN_AREA, MAX_AREA = .01, .97
SURE = .5  # model MIN_AREA kadar yerde bundan emin değilse fotoğrafta ürün yoktur
FILL = .86  # ürün, görselin en çok bu kadarını kaplar


class AiError(Exception):
    """Kullanıcıya gösterilecek Türkçe hata.

    unsure=True: istek firmaya ulaşmış olabilir, ücret yazılmış olabilir.
    """

    def __init__(self, message: str, unsure: bool = False) -> None:
        super().__init__(message)
        self.unsure = unsure


class AiCancelled(AiError):
    pass


def _session(path: Path):
    import onnxruntime  # açılışı yavaşlatmasın diye gerekince yüklenir

    options = onnxruntime.SessionOptions()
    options.intra_op_num_threads = 2  # program ve bilgisayar kullanılabilir kalsın
    return onnxruntime.InferenceSession(str(path), options, providers=["CPUExecutionProvider"])


class CutModel:
    def __init__(self, root: Path | None = None, get=requests.get) -> None:
        self.path = Path(root or data_dir()) / "models" / "isnet-general-use.onnx"
        self._get = get

    def ready(self) -> bool:
        try:
            return self.path.stat().st_size == MODEL_SIZE
        except OSError:
            return False

    def download(self, progress: Callable[[int, int], None], cancelled: Callable[[], bool]) -> None:
        part = self.path.with_name(self.path.name + ".part")
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            digest, done = hashlib.sha256(), 0
            with self._get(MODEL_URL, stream=True, timeout=(15, 60)) as resp, open(part, "wb") as out:
                if resp.status_code != 200:
                    raise AiError("Kesme aracı şu an indirilemiyor. Biraz sonra yeniden dene.")
                for chunk in resp.iter_content(1 << 18):
                    if cancelled():
                        raise AiCancelled("İndirme iptal edildi.")
                    out.write(chunk)
                    digest.update(chunk)
                    done += len(chunk)
                    progress(done, MODEL_SIZE)
                out.flush()
                os.fsync(out.fileno())
            if done < MODEL_SIZE:
                raise AiError("İndirme yarıda kaldı. İnternetini kontrol edip yeniden dene.")
            if digest.hexdigest() != MODEL_SHA256:
                raise AiError("İndirilen dosya bozuk çıktı. Yeniden dene.")
            os.replace(part, self.path)
        except requests.RequestException:  # OSError'dan önce: onun alt sınıfı
            raise AiError("İndirme yarıda kaldı. İnternetini kontrol edip yeniden dene.") from None
        except OSError:
            raise AiError("Dosya diske yazılamadı. Diskte en az 200 MB yer olduğundan emin ol.") from None
        finally:
            try:
                part.unlink(missing_ok=True)
            except OSError:
                pass

    def _intact(self) -> bool:
        with open(self.path, "rb") as f:
            return hashlib.file_digest(f, "sha256").hexdigest() == MODEL_SHA256

    def mask(self, img: Image.Image) -> Image.Image:
        """Fotoğrafla aynı boyda maske: 255 ürün, 0 arka plan."""
        try:
            session = _session(self.path)
        except Exception:
            log.exception("Kesme modeli açılamadı")
            if self._broken():
                raise AiError("Kesme aracının dosyası bozulmuş. Hazırla'ya basınca yeniden indirilir.") from None
            raise AiError("Kesme aracı açılamadı; bellek yetmemiş olabilir. Açık programları kapatıp "
                          "yeniden dene.") from None
        try:
            small = img.convert("RGB").resize((SIDE, SIDE), Image.Resampling.LANCZOS)
            x = np.asarray(small, dtype=np.float32)
            x = x / max(float(x.max()), 1.0) - .5
            out = session.run(None, {session.get_inputs()[0].name: x.transpose(2, 0, 1)[None]})[0][0, 0]
        except Exception:
            log.exception("Kesme çalışmadı")
            raise AiError("Ürün kesilemedi; bellek yetmemiş olabilir. Açık programları kapatıp "
                          "yeniden dene.") from None
        low, high = float(out.min()), float(out.max())
        found = high - low > 1e-6 and (out >= SURE).mean() >= MIN_AREA
        out = (out - low) / (high - low) if found else np.zeros_like(out)
        mask = Image.fromarray((out * 255).round().astype(np.uint8), "L")
        return mask.resize(img.size, Image.Resampling.BILINEAR)

    def _broken(self) -> bool:
        """Dosya gerçekten bozuksa siler; sağlamsa yeniden indirtmenin anlamı yok."""
        try:
            if self._intact():
                return False
            self.path.unlink()
        except OSError:
            return False
        return True


def _spread_color(img: Image.Image, mask: Image.Image) -> Image.Image:
    """Kenar piksellerindeki eski fon rengini ürünün içteki rengiyle değiştirir (beyaz hale kalmasın)."""
    solid = mask.point(lambda v: 255 if v >= 250 else 0).filter(ImageFilter.MinFilter(3))
    radius = max(2, max(img.size) // 300)
    weight = np.asarray(solid.filter(ImageFilter.GaussianBlur(radius)), dtype=np.float32)[..., None]
    held = Image.composite(img, Image.new("RGB", img.size), solid)
    spread = np.asarray(held.filter(ImageFilter.GaussianBlur(radius)), dtype=np.float32)
    source = np.asarray(img, dtype=np.float32)
    guess = np.clip(spread * 255 / np.maximum(weight, 1), 0, 255)
    # Yalnızca dış kenar değişir: kumaşın içindeki emin olunmayan noktalar ve ölçülemeyecek kadar uzak yerler kalır.
    outside = mask.point(lambda v: 255 if v < 128 else 0).filter(ImageFilter.GaussianBlur(radius))
    edge = (np.asarray(outside)[..., None] > 2) & (np.asarray(solid)[..., None] == 0) & (weight >= 16)
    return Image.fromarray(np.where(edge, guess, source).round().astype(np.uint8), "RGB")


def check_mask(mask: Image.Image) -> tuple[int, int, int, int]:
    """Ürünün çerçevesi; ürün bulunamadıysa AiError."""
    area = np.asarray(mask, dtype=np.float32).mean() / 255
    box = mask.point(lambda v: 255 if v > 40 else 0).getbbox()
    if box is None or not MIN_AREA <= area <= MAX_AREA:
        raise AiError("Ürün fotoğraftan ayrılamadı. Ürünü düz bir fonda, tamamı görünecek şekilde çekip "
                      "yeniden dene.")
    return box


def place(img: Image.Image, mask: Image.Image, background: Image.Image, size: tuple[int, int]) -> Image.Image:
    box = check_mask(mask)
    w, h = size
    background = ImageOps.fit(background.convert("RGB"), size, Image.Resampling.LANCZOS)
    img = _spread_color(img.convert("RGB"), mask)
    mask = mask.filter(ImageFilter.MinFilter(3))

    # Fotoğrafın kenarında kesilen kişi ya da ürün, yeni görselde de kenarda durur; havada kalmaz.
    ex, ey = max(2, img.width // 200), max(2, img.height // 200)
    left, top = box[0] <= ex, box[1] <= ey
    right, bottom = box[2] >= img.width - ex, box[3] >= img.height - ey
    bw, bh = box[2] - box[0], box[3] - box[1]
    k = min(w * FILL / bw, h * (.93 if top or bottom else FILL) / bh)
    if (left and right) or (top and bottom):  # iki kenarı da kesik: o yönde boydan boya durur, fazlası taşar
        k = max(w / bw if left and right else 0, h / bh if top and bottom else 0)
    new = max(1, math.ceil(bw * k)), max(1, math.ceil(bh * k))
    x = 0 if left and not right else w - new[0] if right and not left else (w - new[0]) // 2
    y = h - new[1] if bottom else 0 if top else (h - new[1]) // 2
    if new[1] > h * .96:  # taşan kısım alttan gider, baş kesilmez
        y = 0 if top else round(h * .04)
    cut = img.crop(box).resize(new, Image.Resampling.LANCZOS)
    alpha = Image.new("L", size, 0)
    alpha.paste(mask.crop(box).resize(new, Image.Resampling.LANCZOS), (x, y))

    soft = max(4, w // 60)
    shadow = Image.new("L", size, 0)
    shadow.paste(alpha, (soft // 2, soft))
    shadow = shadow.filter(ImageFilter.GaussianBlur(soft)).point(lambda v: round(v * .35))
    out = Image.composite(Image.new("RGB", size, (25, 20, 18)), background, shadow)
    layer = Image.new("RGB", size)
    layer.paste(cut, (x, y))
    return Image.composite(layer, out, alpha)


def cut_out(img: Image.Image, mask: Image.Image) -> Image.Image:
    """Ürünü saydam zeminde, kendi sınırına kırpılmış verir. Kenarda kesilmiş ürün havada kalacağı için verilmez."""
    left, top, right, bottom = check_mask(mask)
    ex, ey = max(2, img.width // 200), max(2, img.height // 200)
    if left <= ex or top <= ey or right >= img.width - ex or bottom >= img.height - ey:
        raise AiError("Ürünün bir kısmı fotoğrafın dışında kalmış.")
    out = _spread_color(img.convert("RGB"), mask).convert("RGBA")
    out.putalpha(mask.filter(ImageFilter.MinFilter(3)))
    return out.crop((left, top, right, bottom))


def studio_background(scene: Scene, size: tuple[int, int]) -> Image.Image:
    """Yumuşak ışıklı duvar ve zemin."""
    w, h = size
    wall, floor = (np.array(ImageColor.getrgb(c), dtype=np.float32) for c in scene.backdrop)
    ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
    mix = np.clip((ys / h - .74) / .10, 0, 1)
    mix = (mix * mix * (3 - 2 * mix))[..., None]  # duvardan zemine yumuşak geçiş
    far = np.hypot((xs / w - .5) * 1.1, ys / h - .38)
    light = (1.02 - .13 * np.clip(far, 0, 1) ** 1.5)[..., None]
    out = (wall * (1 - mix) + floor * mix) * light
    return Image.fromarray(np.clip(out, 0, 255).round().astype(np.uint8), "RGB")
