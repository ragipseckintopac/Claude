"""Seçilen görselleri hazırlar, Windsor'a yükler ve Instagram'da paylaşır."""
from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Callable

from .images import ImageError, prepare_image
from .windsor import WindsorError

MAX_IMAGES = 10
MAX_CAPTION = 2200


class PublishError(Exception):
    """Paylaşım yapılamadı (mesaj Türkçe, kullanıcıya gösterilir).

    maybe_published=True: gönderi Instagram'da yayınlanmış olabilir.
    """

    def __init__(self, message: str, maybe_published: bool = False) -> None:
        super().__init__(message)
        self.maybe_published = maybe_published


def validate(paths: list[Path], caption: str) -> None:
    if not paths:
        raise PublishError("Paylaşmak için en az 1 görsel seç.")
    if len(paths) > MAX_IMAGES:
        raise PublishError(f"Bir gönderide en fazla {MAX_IMAGES} görsel olabilir.")
    if len(caption) > MAX_CAPTION:
        raise PublishError(f"Açıklama en fazla {MAX_CAPTION} karakter olabilir.")


def publish(
    paths: list[Path],
    caption: str,
    client,
    progress: Callable[[str], None] = lambda s: None,
) -> dict:
    paths = [Path(p) for p in paths]
    validate(paths, caption)
    with tempfile.TemporaryDirectory(prefix="instapaylas-") as tmp:
        prepared = []
        for i, src in enumerate(paths, start=1):
            progress(f"Hazırlanıyor ({i}/{len(paths)})…")
            try:
                prepared.append(prepare_image(src, Path(tmp) / str(i)))
            except ImageError as exc:
                raise PublishError(str(exc)) from exc
        try:
            progress("Yükleniyor…")
            urls = client.upload_images(prepared)
        except WindsorError as exc:
            raise PublishError(str(exc)) from exc
        progress("Paylaşılıyor…")
        try:
            return client.create_post(urls, caption)
        except WindsorError as exc:
            if getattr(exc, "ambiguous", False):
                raise PublishError(
                    f"{exc} Gönderi yine de paylaşılmış olabilir; tekrar denemeden önce "
                    "Instagram'da kontrol et.",
                    maybe_published=True,
                ) from exc
            raise PublishError(str(exc)) from exc
