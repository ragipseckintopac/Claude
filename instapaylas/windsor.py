"""Windsor.ai Instagram işlemleri için küçük istemci.

İstek biçimi Windsor dokümanından doğrulandı (upload_image): multipart/form-data,
`account`, `action`, `params={}` form alanları, dosya tekrarlanabilir `file`
alanında. Başarılı yanıt {"result": "...", "data": {...}}; data'nın içi
belgelenmemiş, bu yüzden bağlantılar _parse_upload_urls() içinde esnek okunur.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import requests

ACTIONS_URL = "https://connectors.windsor.ai/instagram/actions"


class WindsorError(Exception):
    """Windsor çağrısı başarısız oldu (mesaj Türkçe).

    ambiguous=True: istek sunucuya ulaşmış olabilir ama sonucu bilinmiyor
    (zaman aşımı, bağlantı kopması, 5xx) — işlem yapılmış olabilir.
    """

    def __init__(self, message: str, ambiguous: bool = False) -> None:
        super().__init__(message)
        self.ambiguous = ambiguous


def _server_message(resp: requests.Response) -> str:
    try:
        data = resp.json()
    except ValueError:
        return resp.text.strip()[:300]
    if isinstance(data, dict):
        for key in ("error", "message", "detail", "errors"):
            if data.get(key):
                return str(data[key])
    return str(data)[:300]


LINK_KEYS = {"url", "urls", "link", "links", "image_url", "image_urls"}


def _collect_urls(node: Any, out: list[tuple[str, str]], key: str = "") -> None:
    """(anahtar, bağlantı) çiftlerini sırayla toplar; listeler üst anahtarı korur."""
    if isinstance(node, str):
        if node.startswith(("http://", "https://")):
            out.append((key, node))
    elif isinstance(node, dict):
        for k, value in node.items():
            _collect_urls(value, out, str(k).lower())
    elif isinstance(node, list):
        for value in node:
            _collect_urls(value, out, key)


def _unique(urls: list[str]) -> list[str]:
    return list(dict.fromkeys(urls))


def _parse_upload_urls(data: Any) -> list[str]:
    """Windsor yanıtından görsel bağlantılarını çıkarır.

    Belgelenen biçim: {"result": "<açıklama>", "data": {...}}. data'nın içi
    belgelenmemiş; bu yüzden aynı bağlantı tekrarları tek sayılır ve birden
    çok farklı bağlantı varsa url/link adlı alanlardakiler tercih edilir.
    """
    source = data.get("data", data) if isinstance(data, dict) else data
    pairs: list[tuple[str, str]] = []
    _collect_urls(source, pairs)
    urls = _unique([u for _, u in pairs])
    if len(urls) > 1:
        preferred = _unique([u for k, u in pairs if k in LINK_KEYS])
        if preferred:
            urls = preferred
    return urls


class WindsorClient:
    def __init__(
        self,
        api_key: str,
        account_id: str,
        session: requests.Session | None = None,
        timeout: float = 120,
    ) -> None:
        self.api_key = api_key
        self.account_id = account_id
        self.session = session or requests.Session()
        self.timeout = timeout

    def _redact(self, text: str) -> str:
        return text.replace(self.api_key, "***") if self.api_key else text

    def _send(self, **kwargs: Any) -> Any:
        try:
            resp = self.session.post(
                ACTIONS_URL,
                params={"api_key": self.api_key},
                timeout=self.timeout,
                **kwargs,
            )
        except requests.RequestException as exc:
            raise WindsorError(
                f"Windsor'a ulaşılamadı. İnternet bağlantını kontrol et. ({exc.__class__.__name__})",
                ambiguous=True,
            ) from exc
        if not resp.ok:
            hint = ""
            if resp.status_code in (401, 403):
                hint = (
                    " API anahtarı geçersiz olabilir ya da Windsor'da Settings → API Access "
                    "altında yazma işlemleri kapalı olabilir."
                )
            raise WindsorError(
                self._redact(
                    f"Windsor isteği reddetti (HTTP {resp.status_code}): {_server_message(resp)}"
                )
                + hint,
                ambiguous=resp.status_code >= 500,
            )
        try:
            data = resp.json()
        except ValueError as exc:
            raise WindsorError("Windsor'dan anlaşılmayan bir yanıt geldi.", ambiguous=True) from exc
        if isinstance(data, dict) and (data.get("success") is False or data.get("error")):
            message = data.get("error") or data.get("message") or "bilinmeyen hata"
            raise WindsorError(self._redact(f"Windsor hata döndürdü: {message}"))
        return data

    def _upload_request(self, paths: list[Path]) -> Any:
        handles = [open(p, "rb") for p in paths]
        try:
            files = [("file", (Path(p).name, h, "image/jpeg")) for p, h in zip(paths, handles)]
            return self._send(
                data={"action": "upload_image", "account": self.account_id, "params": "{}"},
                files=files,
            )
        finally:
            for h in handles:
                h.close()

    def upload_images(self, paths: list[Path]) -> list[str]:
        # Her görsel ayrı istekle: sıra kesin, istekler küçük, uç nokta tek
        # dosya da çok dosya da kabul etse çalışır.
        urls: list[str] = []
        for path in paths:
            response = self._upload_request([path])
            found = _parse_upload_urls(response)
            if len(found) != 1:
                raw = self._redact(json.dumps(response, ensure_ascii=False))[:600]
                raise WindsorError(
                    f"'{Path(path).name}' yüklenemedi: Windsor {len(found)} bağlantı döndürdü. "
                    f"Windsor yanıtı: {raw}"
                )
            urls.append(found[0])
        return urls

    def create_post(self, image_urls: list[str], caption: str) -> dict:
        if len(image_urls) == 1:
            action = "create_image_post"
            params: dict[str, Any] = {"image_url": image_urls[0], "caption": caption}
        else:
            action = "create_carousel_post"
            params = {"image_urls": list(image_urls), "caption": caption}
        return self._send(
            json={"action": action, "account": self.account_id, "params": params}
        )
