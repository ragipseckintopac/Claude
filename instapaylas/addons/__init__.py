"""Eklentiler: çalışan ana pencereye dokunmadan, dışarıdan bağlanan özellikler.

Her eklenti ``kurucu(window)`` biçiminde çağrılır. Bir eklentinin hatası programın açılmasını
engellemez; o eklenti devre dışı kalır.
"""
from __future__ import annotations

import logging

log = logging.getLogger(__name__)

ADDONS: list = []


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
