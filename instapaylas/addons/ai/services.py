"""Görsel üreten firmaların bağlantıları.

Kurallar: bir çağrı tek istektir, yeniden denenmez. Anahtar adreste değil başlıkta gider; yönlendirme
izlenmez. Hata metnine ve günlüğe firmanın kendi metni yazılmaz (anahtarın parçasını taşıyabiliyor).
Biçimler firmaların belgelerinden alındı (2026-12-28).
"""
from __future__ import annotations

import base64
import io
import logging
import re
from dataclasses import dataclass

import requests
from PIL import Image, ImageOps
from urllib3.exceptions import NewConnectionError

from .accounts import NAMES
from .cutout import AiError

log = logging.getLogger(__name__)

KEY_PAGES = {
    "google": "https://aistudio.google.com/apikey",
    "openai": "https://platform.openai.com/api-keys",
    "openrouter": "https://openrouter.ai/settings/keys",
    "cloudflare": "https://dash.cloudflare.com/?to=/:account/ai/workers-ai",
}
COST_TEXT = {
    "google": "Yaklaşık 5 sent.",
    "openai": "Yaklaşık 5 sent.",
    "openrouter": "Ücreti seçtiğin model belirler; ne tuttuğu sonuçta yazar.",
}
GOOGLE_BASE = "https://generativelanguage.googleapis.com/v1beta/models"
ROUTER_BASE = "https://openrouter.ai/api/v1"
CLOUD_BASE = "https://api.cloudflare.com/client/v4/accounts"
EDIT_URLS = {
    "google": f"{GOOGLE_BASE}/gemini-nano-banana-3:generateContent",
    "openai": "https://api.openai.com/v1/images/edits",
    "openrouter": f"{ROUTER_BASE}/images",
}
DRAW_URLS = {**EDIT_URLS, "openai": "https://api.openai.com/v1/images/generations"}
ROUTER_MODEL = "openai/gpt-image-2.6-sunburst"  # liste okunamazsa
OPENAI_SIZES = {"4:5": "1024x1280", "1:1": "1024x1024", "9:16": "1008x1792"}
# 512'lik dört kareye sığar: günlük ücretsiz hak yaklaşık 90 sahneye yeter.
CLOUD_SIZES = {"4:5": (816, 1024), "1:1": (1024, 1024), "9:16": (576, 1024)}
TIMEOUT = (15, 300)
MAX_PIXELS = 60_000_000

NOT_DONE = "Firma bu fotoğrafı işlemedi; güvenlik kuralına takılmış olabilir. Başka bir fotoğraf ya da sahne dene."
NOT_DRAWN = "Firma bu görseli çizmedi; güvenlik kuralına takılmış olabilir. Başka bir konu dene."
NO_MONEY = "Hesabında bakiye kalmamış ya da harcama sınırın dolmuş. Firmanın sayfasından bakiye ekle."


class CheckUnavailable(AiError):
    """Anahtar denenemedi: yanlış olduğu anlamına gelmez."""


@dataclass(frozen=True)
class Result:
    image: Image.Image
    cost: float | None = None  # dolar


@dataclass(frozen=True)
class RouterModel:
    id: str
    name: str
    ratios: tuple[str, ...] = ()


def _unsure(paid: bool, why: str) -> AiError:
    if paid:
        return AiError(f"{why} Ücret yazılmış olabilir; yeniden denemeden önce hesabından kontrol et.", unsure=True)
    return CheckUnavailable(f"{why} Biraz sonra yeniden dene.")


def _send(session, method: str, url: str, key: str, header: str = "Authorization", paid: bool = False,
          **kw) -> requests.Response:
    if not key or not key.isascii() or not key.isprintable() or " " in key:
        raise AiError("Anahtar eksik ya da hatalı kopyalanmış. Yeniden kopyalayıp yapıştır.")
    headers = {header: key if header != "Authorization" else f"Bearer {key}"}
    failure = None
    try:
        return session.request(method, url, headers=headers, timeout=TIMEOUT, allow_redirects=False, **kw)
    except requests.ConnectTimeout:
        failure = CheckUnavailable("Firmaya bağlanılamadı. İnternetini kontrol edip yeniden dene.")
    except requests.RequestException as exc:
        reason = getattr(exc.args[0], "reason", None) if exc.args else None
        if isinstance(reason, NewConnectionError):  # istek hiç gitmedi
            failure = CheckUnavailable("İnternet bağlantısı yok ya da firmaya ulaşılamıyor.")
        else:
            failure = _unsure(paid, "Bağlantı koptu, cevap alınamadı.")
    # Blok dışında: ağ hatası isteği, o da anahtarı taşıyor; hatanın içinde kalmasın.
    raise failure


def _json(resp: requests.Response):
    try:
        data = resp.json()
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def _marks(data: dict) -> str:
    """Hatanın makine kodları, tek metin olarak. Yalnızca karşılaştırılır, hiçbir yere yazılmaz."""
    return str({k: data.get(k) for k in ("error", "errors")})


def _refuse(firm: str, resp: requests.Response, paid: bool, refused: str = NOT_DONE) -> None:
    code = resp.status_code
    if code == 200:
        return
    marks = _marks(_json(resp))
    log.warning("%s isteği kabul etmedi: HTTP %s", firm, code)
    if code == 408 or code >= 500:
        raise _unsure(paid, f"{NAMES[firm]} şu an cevap veremedi ({code}).")
    if firm == "openai" and code == 403 and "verif" in marks:
        raise AiError("OpenAI, görsel modeli için hesabını doğrulamanı istiyor: platform.openai.com, "
                      "Settings, Organization sayfasından doğrula.")
    if code in (401, 403) or "API_KEY_INVALID" in marks:
        raise AiError(f"{NAMES[firm]} anahtarı geçersiz ya da bu işe izni yok ({code}).")
    if code == 402 or "insufficient_quota" in marks or "billing_hard_limit" in marks:
        raise AiError(NO_MONEY)
    if firm == "google" and "FAILED_PRECONDITION" in marks:
        raise AiError("Google bu hesapta faturalandırma istiyor: aistudio.google.com üzerinden aç.")
    if "moderation_blocked" in marks:
        raise AiError(refused)
    if "3036" in marks:
        raise AiError("Bugünkü ücretsiz hak bitti; yarın yenilenir. Stüdyo fonları sınırsız kullanılabilir.")
    if code == 429:
        raise AiError("Firmanın kullanım sınırı doldu ya da hesabında ücretli kullanım açık değil. "
                      "Biraz bekle ya da hesabını kontrol et.")
    if code == 404:
        raise AiError("Firma bu modeli bulamadı. Hesaplar'dan başka bir model seç ya da programı güncelle.")
    raise AiError(f"{NAMES[firm]} isteği kabul etmedi ({code}). "
                  + ("Başka bir fotoğraf ya da sahne dene." if refused == NOT_DONE else "Başka bir konu dene."))


def _decode(text) -> Image.Image | None:
    try:
        img = Image.open(io.BytesIO(base64.b64decode(text)))
        if img.width * img.height > MAX_PIXELS:
            return None
        return ImageOps.exif_transpose(img).convert("RGB")
    except Exception:
        return None


def _image(text, paid: bool) -> Image.Image:
    img = _decode(text)
    if img is None:
        raise _unsure(paid, "Gelen görsel okunamadı.")
    return img


def _dicts(value) -> list[dict]:
    return [v for v in value if isinstance(v, dict)] if isinstance(value, list) else []


def _google_image(data: dict):
    for candidate in _dicts(data.get("candidates")):
        content = candidate.get("content")
        for part in _dicts(content.get("parts") if isinstance(content, dict) else None):
            inline = part.get("inlineData")
            if not part.get("thought") and isinstance(inline, dict) and inline.get("data"):
                return inline["data"]
    return None


def edit_photo(firm: str, key: str, jpeg: bytes, prompt: str, ratio: str, session, model: str = "",
               send_ratio: bool = False) -> Result:
    """Fotoğrafı firmaya gönderir. ÜCRETLİ: her çağrı tek istektir."""
    url, data64 = EDIT_URLS[firm], base64.b64encode(jpeg).decode()
    if firm == "google":
        resp = _send(session, "POST", url, key, "x-goog-api-key", paid=True, json={
            "contents": [{"parts": [{"inlineData": {"mimeType": "image/jpeg", "data": data64}}, {"text": prompt}]}],
            "generationConfig": {"responseModalities": ["TEXT", "IMAGE"],
                                 "imageConfig": {"aspectRatio": ratio, "imageSize": "2K"}}})
    elif firm == "openai":
        resp = _send(session, "POST", url, key, paid=True, files={"image": ("photo.jpg", jpeg, "image/jpeg")}, data={
            "model": "gpt-image-2.6-sunburst", "prompt": prompt, "quality": "high",
            "size": OPENAI_SIZES[ratio], "output_format": "jpeg"})
    else:
        body = {"model": model or ROUTER_MODEL, "prompt": f"{prompt} Output aspect ratio: {ratio}.",
                "input_references": [{"type": "image_url",
                                      "image_url": {"url": f"data:image/jpeg;base64,{data64}"}}]}
        if send_ratio:
            body["aspect_ratio"] = ratio
        resp = _send(session, "POST", url, key, paid=True, json=body)
    return _result(firm, resp, NOT_DONE)


def draw_image(firm: str, key: str, prompt: str, ratio: str, session, model: str = "",
               send_ratio: bool = False) -> Result:
    """Yalnızca tarifle görsel çizdirir; fotoğraf gönderilmez. ÜCRETLİ: her çağrı tek istektir."""
    header = "Authorization"
    if firm == "google":
        header = "x-goog-api-key"
        body = {"contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"responseModalities": ["TEXT", "IMAGE"],
                                     "imageConfig": {"aspectRatio": ratio, "imageSize": "2K"}}}
    elif firm == "openai":
        body = {"model": "gpt-image-2.6-sunburst", "prompt": prompt, "quality": "high",
                "size": OPENAI_SIZES[ratio], "output_format": "jpeg"}
    else:
        body = {"model": model or ROUTER_MODEL, "prompt": f"{prompt} Output aspect ratio: {ratio}."}
        if send_ratio:
            body["aspect_ratio"] = ratio
    resp = _send(session, "POST", DRAW_URLS[firm], key, header, paid=True, json=body)
    return _result(firm, resp, NOT_DRAWN)


def _result(firm: str, resp: requests.Response, refused: str) -> Result:
    _refuse(firm, resp, paid=True, refused=refused)
    try:
        data = resp.json()
    except ValueError:
        data = None
    if not isinstance(data, dict):
        raise _unsure(True, "Gelen cevap okunamadı.")
    if firm == "google":
        found = _google_image(data)
    else:
        found = next((d["b64_json"] for d in _dicts(data.get("data")) if d.get("b64_json")), None)
    if not found:
        raise AiError(refused)
    usage = data.get("usage")
    cost = usage.get("cost") if firm == "openrouter" and isinstance(usage, dict) else None
    return Result(_image(found, paid=True), float(cost) if isinstance(cost, (int, float)) else None)


def _account(account_id: str) -> str:
    if not re.fullmatch(r"[0-9a-f]{32}", account_id):
        raise AiError("Cloudflare hesap kimliği hatalı: 32 harf ve rakamdan oluşur (0-9, a-f).")
    return account_id


def draw_scene(account_id: str, key: str, prompt: str, ratio: str, session) -> Image.Image:
    """Boş sahne çizdirir; fotoğraf gönderilmez. Ücretsiz hesapta günlük hak vardır."""
    w, h = CLOUD_SIZES[ratio]
    resp = _send(session, "POST", f"{CLOUD_BASE}/{_account(account_id)}/ai/run/@cf/black-forest-labs/flux-2-klein-4b",
                 key, files={"prompt": (None, prompt), "width": (None, str(w)), "height": (None, str(h))})
    _refuse("cloudflare", resp, paid=False)
    data = _json(resp)
    result = data.get("result")
    found = result.get("image") if isinstance(result, dict) else data.get("image")
    if not found:
        raise AiError("Cloudflare sahneyi çizemedi. Başka bir sahne dene.")
    return _image(found, paid=False)


def check(firm: str, key: str, session, account_id: str = "", **_) -> None:
    """Anahtarı ücretsiz bir istekle dener. Denenemezse CheckUnavailable, geçersizse AiError."""
    if firm == "google":
        resp = _send(session, "GET", GOOGLE_BASE, key, "x-goog-api-key")
    else:
        url = {"openai": "https://api.openai.com/v1/models", "openrouter": f"{ROUTER_BASE}/key"}.get(firm)
        resp = _send(session, "GET", url or f"{CLOUD_BASE}/{_account(account_id)}/ai/models/search", key)
    _refuse(firm, resp, paid=False)


def openrouter_models(session) -> list[RouterModel]:
    """Fotoğraf kabul eden modeller, önerilen başta. Anahtar gönderilmez."""
    failed = False
    try:
        resp = session.get(f"{ROUTER_BASE}/images/models", timeout=(15, 30), allow_redirects=False)
        data = _json(resp) if resp.status_code == 200 else {}
    except requests.RequestException:
        failed = True
    if failed:
        raise CheckUnavailable("Model listesi alınamadı. İnternetini kontrol edip yeniden dene.")
    out = []
    for m in _dicts(data.get("data")):
        params = m.get("supported_parameters")
        refs = params.get("input_references") if isinstance(params, dict) else None
        if not isinstance(m.get("id"), str) or not isinstance(refs, dict) or not refs.get("max", 1):
            continue
        ratio = params.get("aspect_ratio")
        values = ratio.get("values") if isinstance(ratio, dict) else None
        out.append(RouterModel(m["id"], str(m.get("name") or m["id"]),
                               tuple(v for v in values if isinstance(v, str)) if isinstance(values, list) else ()))

    def rank(m: RouterModel) -> int:
        return next((i for i, s in enumerate(("nano-banana", "gpt-image")) if s in m.id), 9)
    return sorted(out, key=rank)
