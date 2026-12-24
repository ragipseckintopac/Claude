"""Otomatik taslak izleyici: ana pencereyi dışarıdan izler, kaydeder ve açılışta geri yükler."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, QTimer

from .draft import DraftStore

RESTORED = "Yarım kalan gönderi geri yüklendi."
SHARE_WARNING = " Program paylaşım sırasında kapanmış; paylaşmadan önce Instagram'da kontrol et."


class DraftWatcher(QObject):
    def __init__(self, window, store: DraftStore | None = None, interval_ms: int = 1000) -> None:
        super().__init__(window)
        self.window_ = window
        self.store = store or DraftStore()
        self._last = None
        self._timer = QTimer(self)
        self._timer.setInterval(interval_ms)
        self._timer.timeout.connect(self.poll)
        window.busy_changed.connect(self._on_busy)
        window.installEventFilter(self)

    def _snapshot(self):
        w = self.window_
        sharing = getattr(w, "_sharing", None)
        from_main = bool(sharing and sharing[2])
        return (
            tuple(str(p) for p in w.image_paths),
            w.caption_edit.toPlainText(),
            bool(w._busy) and from_main,
        )

    def _write(self, snap) -> None:
        paths, caption, sharing = snap
        try:
            self.store.save(list(paths), caption, sharing=sharing)
        except OSError:
            return  # bir sonraki turda yeniden denenir
        self._last = snap

    def poll(self) -> None:
        snap = self._snapshot()
        if snap != self._last:
            self._write(snap)

    def flush(self) -> None:
        self._write(self._snapshot())

    def _on_busy(self, busy: bool) -> None:
        if busy:
            self.flush()
        else:
            # Başarıdan sonra görseller bir sonraki satırda temizleniyor: bir olay sonra yaz.
            QTimer.singleShot(0, self.flush)

    def eventFilter(self, obj, event) -> bool:
        if obj is self.window_ and event.type() == QEvent.Close:
            self.flush()
        return False

    def restore(self) -> bool:
        draft = self.store.load()
        if self.store.warning:
            self.window_.status_label.setText(self.store.warning)
        if draft is None or self.window_.has_draft():
            return False
        self.window_.load_post(draft.paths, draft.caption)
        message = RESTORED
        if draft.missing:
            message += f" ({draft.missing} görsel bulunamadı)"
        if draft.sharing:
            message += SHARE_WARNING
        self.window_.status_label.setText(message)
        self._last = self._snapshot()
        return True

    def start(self) -> None:
        self._timer.start()


def install(window, interval_ms: int = 1000) -> DraftWatcher:
    watcher = DraftWatcher(window, interval_ms=interval_ms)
    watcher.restore()
    watcher.start()
    return watcher
