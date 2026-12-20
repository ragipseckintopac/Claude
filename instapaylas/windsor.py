"""Windsor.ai Instagram işlemleri için küçük istemci.

DOĞRULANMADI: upload_image'ın REST üzerinden dosya kabul biçimi ve yanıt
şekli Windsor dokümanından teyit edilemedi. Varsayım: multipart/form-data,
`action` ve `account` form alanları, her dosya `file` alanında (Windsor'un
kendi yükleme sayfası da `file` alanını kullanıyor). Yanıttaki bağlantılar
JSON içinde nerede olursa olsun sırayla toplanır. Bu varsayım yalnızca
_upload_request() ve _parse_upload_urls() içinde yaşar.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import requests

ACTIONS_URL = "https://connectors.windsor.ai/instagram/actions"


class WindsorError(Exception):
    """Windsor çağrısı başarısız oldu (mesaj Türkçe)."""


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


def _collect_urls(node: Any, out: list[str]) -> None:
    if isinstance(node, str):
        if node.startswith(("http://", "https://")):
            out.append(node)
    elif isinstance(node, dict):
        for value in node.values():
            _collect_urls(value, out)
    elif isinstance(node, list):
        for value in node:
            _collect_urls(value, out)


def _parse_upload_urls(data: Any) -> list[str]:
    urls: list[str] = []
    _collect_urls(data, urls)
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
                f"Windsor'a ulaşılamadı. İnternet bağlantını kontrol et. ({exc.__class__.__name__})"
            ) from exc
        if not resp.ok:
            raise WindsorError(
                f"Windsor isteği reddetti (HTTP {resp.status_code}): {_server_message(resp)}"
            )
        try:
            return resp.json()
        except ValueError as exc:
            raise WindsorError("Windsor'dan anlaşılmayan bir yanıt geldi.") from exc

    def _upload_request(self, paths: list[Path]) -> Any:
        handles = [open(p, "rb") for p in paths]
        try:
            files = [("file", (Path(p).name, h, "image/jpeg")) for p, h in zip(paths, handles)]
            return self._send(
                data={"action": "upload_image", "account": self.account_id},
                files=files,
            )
        finally:
            for h in handles:
                h.close()

    def upload_images(self, paths: list[Path]) -> list[str]:
        urls = _parse_upload_urls(self._upload_request(list(paths)))
        if len(urls) != len(paths):
            raise WindsorError(
                f"Görseller yüklenemedi: {len(paths)} görsel gönderildi, "
                f"Windsor {len(urls)} bağlantı döndürdü."
            )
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
