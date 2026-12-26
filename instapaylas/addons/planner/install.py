"""Planla'yı pencereye bağlar: stüdyodaki düğmeler, düzenleme, açılış ve kapanış."""
from __future__ import annotations

import logging
import tempfile
from pathlib import Path

from PySide6.QtCore import QObject, QTimer

from ...images import ImageError, prepare_image
from ...ui.history_dialog import confirm_replace
from ..draft import DraftStore
from ..profile_bar import handle
from ..studio.avatar import active_account
from ..studio.edit import EditError
from .dialogs import CHANGED, NOT_SAVED, PlansDialog, ask_time, when_text
from .runner import PlanRunner, local_now
from .store import FAILED, MISSED, SENDING, UNSURE, PlanBusy, PlanStore
from .tray import TrayController

log = logging.getLogger(__name__)

SECOND_COPY = ("Planlar bu pencerede çalışmıyor; program zaten açık olabilir. "
               "Ötekini kapatıp programı yeniden aç.")
UNREADABLE = "Planların okunamadı; dosyanın yedeği alındı. Gönderilerini yeniden planla."


class Planner(QObject):
    def __init__(self, window) -> None:
        super().__init__(window)
        self.window_ = window
        self.page = getattr(window, "studio_page", None)
        self.now = lambda: local_now()
        self.store = PlanStore()
        self.runner = PlanRunner(window, self.store, now=self.now)
        single = getattr(window, "single_instance", None)
        self.owner = bool(single is not None and single.owner)
        self.runner.enabled = self.owner
        self.dialog: PlansDialog | None = None
        self._start_at = None  # düzenlemeye alınan planın saati
        self.tray = TrayController(window, self.store, self.runner, self.open_plans)
        if single is not None:
            single.show_requested.connect(self.tray.show_window)
        self.runner.changed.connect(self._count)
        if self.page is not None:
            self.page.plan_requested.connect(self.plan_current)
            self.page.plans_button.clicked.connect(self.open_plans)
            self.page.plan_button.setVisible(self.owner)
            self.page.plans_button.show()
        self._count()

    def start(self) -> None:
        if self.store.warning:
            self.window_.status_label.setText(UNREADABLE)
        if not self.owner:
            self._tell(SECOND_COPY)
            return
        draft = DraftStore().load()
        self.store.clean(self.window_.paths_in_use() + (draft.paths if draft else []))
        self.runner.start()
        QTimer.singleShot(0, self._opened)

    def _opened(self) -> None:
        self.store.mark_missed(self.now())  # açılışta bildirim yerine liste gösterilir
        self.runner.changed.emit()
        if any(p.state in (MISSED, FAILED, UNSURE) for p in self.store.list()):
            self.open_plans()
        self.runner.tick()

    def close(self) -> None:
        self.runner.stop()
        self.runner.wait()
        self.tray.uninstall()

    def _count(self) -> None:
        if self.page is not None and not self.owner:
            self.page.plans_button.setText("Planlar çalışmıyor")
        elif self.page is not None:
            count = len(self.store.list())
            self.page.plans_button.setText(f"Planlananlar ({count})" if count else "Planlananlar")

    def _tell(self, text: str) -> None:
        """Söylenecek söz: liste açıksa orada, değilse stüdyoda."""
        if self.dialog is not None and self.dialog.isVisible():
            self.dialog.say(text)
        elif self.page is not None:
            self.page._note(text)
        else:
            self.window_.status_label.setText(text)

    def open_plans(self, *_) -> None:
        if not self.owner:
            self._tell(SECOND_COPY)
            return
        if self.dialog is None:
            self.dialog = PlansDialog(self.store, self.runner, self.now, self.window_)
            self.dialog.edit_requested.connect(self.edit)
        self.dialog.say("")
        self.dialog.refresh()
        self.dialog.show()
        self.dialog.raise_()
        self.dialog.activateWindow()

    # --- planlama ---
    def plan_current(self) -> None:
        w, page = self.window_, self.page
        if not self.owner or w._busy or page.rendering:
            return
        if not w.config.api_key:
            w._open_settings()
            return
        profile_id, _, user = active_account(w)
        manager = getattr(w, "profile_manager", None)
        profile = manager.store.active() if manager else None
        name = handle(profile) if profile else f"@{user}"
        paths, caption = [Path(p) for p in w.image_paths], w.caption_edit.toPlainText()
        account_id = w.config.account_id
        when = ask_time(page, self.store, name, self._start_at, self.now)
        if when is None or w._busy or page.rendering or not paths:
            return
        self._planning = (paths, caption, account_id)
        store = self.store

        def work():
            with tempfile.TemporaryDirectory(prefix="instapaylas-") as tmp:
                for i, path in enumerate(paths):
                    try:  # paylaşımdaki hazırlığın aynısı: bozuk görsel saati gelince değil şimdi anlaşılsın
                        prepare_image(path, Path(tmp) / str(i))
                    except ImageError as exc:
                        raise EditError(str(exc)) from None
            try:
                return store.add(paths, caption, when, profile_id, account_id, name)
            except OSError:
                raise EditError("Plan kaydedilemedi. Disk dolu olabilir.") from None

        page._note("")
        page._after = "planla"  # bitene kadar pencere kapanmaz
        page._start(work, self._planned)

    def _planned(self, plan, error: str) -> None:
        w, page = self.window_, self.page
        page._after = ""
        page._finished()
        if error:
            page._note(error)
            return
        self._start_at = None
        same = ([Path(p) for p in w.image_paths], w.caption_edit.toPlainText(),
                w.config.account_id) == self._planning
        if same:
            page.post_taken()
            self._flush_draft()  # planlanan gönderi taslakta kalıp ikinci kez paylaşılmasın
        self.runner.changed.emit()
        page.say(f"Planlandı: {when_text(plan.when, self.now())}, {plan.account_name}")
        if not same:
            page._note("Gönderi planlandı. Sonradan yaptığın değişiklik plana girmedi, burada duruyor.")
        self.runner.tick()

    def _flush_draft(self) -> None:
        draft = getattr(self.window_, "_addons", {}).get("otomatik_taslak")
        if draft is not None:
            draft.flush()

    # --- düzenleme ---
    def edit(self, plan_id: str) -> None:
        w = self.window_
        plan = self.store.get(plan_id)
        if plan is None or plan.state in (SENDING, UNSURE):
            self._tell(CHANGED)
            return
        if w._busy or (self.page is not None and self.page.rendering):
            self._tell("Bir paylaşım ya da hazırlık sürüyor. Bitince yeniden dene.")
            return
        if w.has_draft() and not confirm_replace(self.dialog or w):
            return
        try:  # önce listeden çıkar: düzenlenirken eski hâli paylaşılmasın
            self.store.remove(plan.id, keep_files=True)
        except PlanBusy:
            self._tell(CHANGED)
            return
        except OSError:
            self._tell(NOT_SAVED)
            return
        account = self._select_account(plan)
        w.load_post([self._original(plan, i, copy) for i, copy in enumerate(self.store.paths(plan))],
                    plan.caption)
        self._flush_draft()
        self._start_at = plan.when
        self.runner.changed.emit()
        if self.dialog is not None:
            self.dialog.hide()
        if self.page is not None:
            self.page.open_path(w.image_paths[0])
        self._tell(account or "Plan düzenleniyor ve listeden çıktı. Bitince yeniden Planla'ya bas.")

    def _original(self, plan, index: int, copy: Path) -> Path:
        """Stüdyoda hazırlanan görselin kendisi duruyorsa o açılır: yazısı ve ayarları da gelir."""
        source = Path(plan.sources[index]) if index < len(plan.sources) else None
        if source is not None and self.page is not None and self.page.store.owns(source) and source.is_file():
            return source
        return copy

    def _select_account(self, plan) -> str:
        manager = getattr(self.window_, "profile_manager", None)
        if manager is None or not plan.profile_id:
            return ""
        profile = manager.store.get(plan.profile_id)
        if profile is not None and profile.account_id == plan.account_id:
            active = manager.store.active()
            if active.id == profile.id or manager.activate(profile.id):
                return ""
        return (f"Dikkat: Bu plan {plan.account_name} hesabı içindi. "
                "Şimdi seçili hesapta açıldı; hesabı kontrol et.")


def install(window) -> Planner:
    planner = Planner(window)
    window.planner = planner
    planner.start()
    return planner
