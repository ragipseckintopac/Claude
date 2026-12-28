"""Uzun işleri arayüzü dondurmadan yürütür."""
from __future__ import annotations

import logging
import threading

from PySide6.QtCore import QObject, Signal

from .cutout import AiError

log = logging.getLogger(__name__)


class Task(QObject):
    finished = Signal(object, object)  # sonuç, hata (AiError ya da None)
    progress = Signal(int, int)

    def __init__(self, work) -> None:
        super().__init__()
        self._work = work

    def start(self) -> None:
        # "daemon": cevap gelmese de program kapanabilir.
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self) -> None:
        result, error = None, None
        try:
            result = self._work()
        except AiError as exc:
            error = exc
        except Exception as exc:
            log.error("Yapay zekâ işi durdu: %s", type(exc).__name__)  # metni anahtar taşıyabilir
            error = AiError("Beklenmeyen bir hata oldu. Yeniden denemeden önce hesabındaki kullanımı kontrol et.",
                            unsure=True)
        try:
            self.finished.emit(result, error)
        except RuntimeError:
            pass  # program bu sırada kapandı
