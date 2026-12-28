"""Eklentiler: çalışan ana pencereye dokunmadan, dışarıdan bağlanan özellikler.

Her eklenti ``kurucu(window)`` biçiminde çağrılır. Bir eklentinin hatası programın açılmasını
engellemez; o eklenti devre dışı kalır.
"""
from __future__ import annotations

import logging

log = logging.getLogger(__name__)

def _single(window):
    from .planner import single
    return single.install(window)


def _profiles(window):
    from . import profile_bar
    return profile_bar.install(window)


def _palettes(window):
    from . import palettes
    return palettes.install(window)


def _tag_bar(window):
    from . import tag_bar
    return tag_bar.install(window)


def _draft_watch(window):
    from . import draft_watch
    return draft_watch.install(window)


def _studio(window):
    from .studio import install
    return install.install(window)


def _planner(window):
    from .planner import install
    return install.install(window)


def _ai(window):
    from .ai import install
    return install.install(window)


def _brand(window):
    from .brand import install
    return install.install(window)


ADDONS: list = [
    ("tek_kopya", _single),  # en önce: program zaten açıksa burada kapanır
    ("hesaplar", _profiles),  # taslaktan önce: taslağın açılış mesajının üzerine yazmasın
    ("paletler", _palettes),
    ("etiket_gruplari", _tag_bar),
    ("otomatik_taslak", _draft_watch),
    ("studyo", _studio),  # yukarıdakiler klasik başlığı ve yerleşimi arar
    ("planla", _planner),  # stüdyonun düğmelerine bağlanır, kapanışı ondan önce görür
    ("yapay_zeka", _ai),  # stüdyonun düğmesine ve kapanış sorusuna bağlanır
    ("marka", _brand),  # yapay zekânın hesaplarını ve kesme aracını kullanır; o yoksa onsuz çalışır
]


def install_addons(window) -> list[str]:
    """Eklentileri kurar; kurulamayanların adlarını döndürür. Hiçbir zaman istisna fırlatmaz."""
    failed: list[str] = []
    try:
        store = getattr(window, "_addons", None)
        if store is None:
            store = {}
            window._addons = store
    except Exception:  # pencereye yazılamıyorsa eklenti kurulamaz
        return [name for name, _ in ADDONS]
    for name, installer in list(ADDONS):
        try:
            store[name] = installer(window)
        except Exception:
            log.exception("Eklenti kurulamadı: %s", name)
            failed.append(name)
    return failed
