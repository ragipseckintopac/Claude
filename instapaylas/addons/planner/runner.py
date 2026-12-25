"""Saati gelen planı arka planda paylaşır.

Paylaşımı çekirdeğin ``publish`` işlevi yapar. Ekrandaki gönderiye ve seçili hesaba dokunulmaz.
Hiçbir hatada kendiliğinden yeniden denenmez.
"""
from __future__ import annotations

import logging
from dataclasses import replace
from datetime import datetime
from typing import Callable

from PySide6.QtCore import QObject, QRunnable, QThreadPool, QTimer, Signal

from ...publisher import PublishError, publish
from ...ui.main_window import _post_id
from ..providers import get_provider
from .store import FAILED, UNSURE, WAITING, Plan, PlanBusy, PlanStore

log = logging.getLogger(__name__)

UNSURE_TEXT = "Cevap alınamadı; gönderi paylaşılmış olabilir."
NOT_SENT = "Beklenmeyen bir hata oldu; gönderi paylaşılmadı."
DISK = "Diske yazılamadığı için paylaşılmadı. Disk dolu olabilir."
NO_HISTORY = "Geçmiş'e yazılamadı."


class AccountGone(Exception):
    """Planın hesabıyla paylaşılamıyor (mesaj Türkçe)."""


def client_for(window, plan: Plan):
    """Planın kendi hesabının istemcisi. O sırada hangi hesap seçili olursa olsun."""
    manager = getattr(window, "profile_manager", None)
    if manager is None:
        if plan.account_id != window.config.account_id:
            raise AccountGone("Bu planın hesabı artık seçili değil.")
        if not window.config.api_key:
            raise AccountGone("Bu hesabın API anahtarı yok.")
        return window.client_factory(window.config)
    profile = manager.store.get(plan.profile_id)
    if profile is None or profile.account_id != plan.account_id:
        raise AccountGone("Bu planın hesabı silinmiş.")
    key = manager.key_for(profile)
    if not key:
        raise AccountGone("Bu hesabın API anahtarı yok.")
    try:
        return get_provider(profile.provider).client(key, profile.account_id)
    except KeyError:
        raise AccountGone("Bu hesabın ara programı bu sürümde desteklenmiyor.") from None


class _Signals(QObject):
    done = Signal(str, str, str)  # durum ("" = paylaşıldı), hata, geçmiş kaydı


class _Job(QRunnable):
    def __init__(self, plan: Plan, paths, client, history) -> None:
        super().__init__()
        self.setAutoDelete(False)
        self.signals = _Signals()
        self.plan, self.paths, self.client, self.history = plan, paths, client, history
        self._posting = False

    def _progress(self, message: str) -> None:
        if message.startswith("Paylaşılıyor"):
            self._posting = True

    def run(self) -> None:
        plan = self.plan
        try:
            result = publish(self.paths, plan.caption, self.client, self._progress)
        except PublishError as exc:
            self.signals.done.emit(UNSURE if exc.maybe_published else FAILED, str(exc), "")
            return
        except Exception:  # metni anahtar taşıyabilir: gösterilmez, günlüğe yazılmaz
            self.signals.done.emit(UNSURE if self._posting else FAILED,
                                   UNSURE_TEXT if self._posting else NOT_SENT, "")
            return
        try:
            entry = self.history.record(self.paths, plan.caption, plan.account_id, _post_id(result))
        except Exception:  # paylaşıldı; geçmiş kaydı sonucu değiştirmez
            self.signals.done.emit("", NO_HISTORY, "")
            return
        self.signals.done.emit("", "", entry.id)


def local_now() -> datetime:
    return datetime.now().astimezone()


class PlanRunner(QObject):
    changed = Signal()
    shared = Signal(object)
    problem = Signal(object)

    def __init__(self, window, store: PlanStore, now: Callable[[], datetime] = local_now,
                 interval_ms: int = 15000) -> None:
        super().__init__(window)
        self.window_, self.store, self.now = window, store, now
        self.enabled = True  # programın ikinci kopyasında kapalıdır
        self._stopped = False
        self._job: _Job | None = None
        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(1)
        self._timer = QTimer(self)
        self._timer.setInterval(interval_ms)
        self._timer.timeout.connect(self.tick)
        window.busy_changed.connect(self._window_busy)

    @property
    def sending(self) -> bool:
        return self._job is not None

    def start(self) -> None:
        self._stopped = False
        self._timer.start()

    def stop(self) -> None:
        """Pencere kapandı: bundan sonra hiçbir şey paylaşılmaz."""
        self._timer.stop()
        self._stopped = True

    def wait(self, ms: int = 5000) -> None:
        self._pool.waitForDone(ms)

    def _window_busy(self, busy: bool) -> None:
        if not busy:
            QTimer.singleShot(0, self.tick)

    def tick(self) -> None:
        if not self.enabled or self._stopped:
            return
        now = self.now()
        missed = self.store.mark_missed(now)
        if missed:
            self.changed.emit()
            for plan in missed:
                self.problem.emit(plan)
        plan = self.store.due(now)
        if plan is not None:
            self._send(plan)

    def share_now(self, plan_id: str) -> bool:
        plan = self.store.get(plan_id)
        return plan is not None and self._send(plan)

    def _send(self, plan: Plan) -> bool:
        if not self.enabled or self._stopped or self.sending or self.window_._busy:
            return False
        try:
            client = client_for(self.window_, plan)
        except AccountGone as exc:
            self._fail(plan, str(exc))
            return False
        try:
            plan = self.store.claim(plan.id)
        except PlanBusy:
            return False
        except OSError:
            self._fail(plan, DISK)
            return False
        self._job = _Job(plan, self.store.paths(plan), client, self.window_.history)
        self._job.signals.done.connect(self._done)
        self.changed.emit()
        self._pool.start(self._job)
        return True

    def _fail(self, plan: Plan, error: str) -> None:
        if plan.state == UNSURE:
            return
        self.store.finish(plan.id, FAILED, error)
        self.changed.emit()
        self.problem.emit(self.store.get(plan.id))

    def _done(self, state: str, error: str, entry_id: str) -> None:
        plan, self._job = self._job.plan, None
        if state:
            self.store.finish(plan.id, state, error)
            self.changed.emit()
            self.problem.emit(self.store.get(plan.id))
        else:
            self.store.complete(plan.id)
            try:
                self.window_.captions.add(plan.caption)
                self.window_.captions_panel.refresh()
            except OSError:
                pass
            self.changed.emit()
            if entry_id:
                self.window_.history_saved.emit(entry_id)
            self.shared.emit(replace(plan, state=WAITING, error=error))
        QTimer.singleShot(0, self.tick)
