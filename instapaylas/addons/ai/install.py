"""Yapay zekâyı stüdyoya bağlar: araç çubuğundaki düğme, sonucun açılması, açılış ve kapanış."""
from __future__ import annotations

from PySide6.QtCore import QObject, QTimer
from PySide6.QtWidgets import QMessageBox

from ..studio.store import StudioStore
from .accounts import AiAccounts
from .dialog import AiDialog
from .maker import AiMaker
from .worker import Task

STILL = "Önceki görsel hâlâ hazırlanıyor. Bitince Hazırladıklarım'a konacak."

STOPPING = "Vazgeçtiğin iş birazdan durur. Sonra yeniden dene."


def ask_leave(parent) -> bool:
    box = QMessageBox(
        QMessageBox.Warning, "Görsel hazırlanıyor",
        "Ücretli bir görsel hâlâ hazırlanıyor. Şimdi kapatırsan görsel gelmez ama ücreti yazılabilir.",
        parent=parent)
    leave = box.addButton("Yine de kapat", QMessageBox.DestructiveRole)
    stay = box.addButton("Bekle", QMessageBox.RejectRole)
    box.setDefaultButton(stay)
    box.setEscapeButton(stay)
    box.exec()
    return box.clickedButton() is leave


class AiHelper(QObject):
    def __init__(self, window) -> None:
        super().__init__(window)
        self.window_ = window
        self.page = window.studio_page
        self.accounts = AiAccounts()
        self.accounts.foreign_keys = self._posting_keys
        self.maker = AiMaker(self.accounts, StudioStore())
        self.dialog: AiDialog | None = None
        self._leaving = False
        self._cleaning: Task | None = None

    def _posting_keys(self) -> set[str]:
        """Instagram paylaşım anahtarları: bir yapay zekâ firmasına asla gönderilmez."""
        keys = {self.window_.config.api_key}
        manager = getattr(self.window_, "profile_manager", None)
        if manager is not None:
            keys |= {manager.key_for(p) for p in manager.store.list()}
        return keys - {"", None}

    def start(self) -> None:
        self.page.tools.ai_button.clicked.connect(self.open)
        self.page.close_guards.append(self.may_close)
        single = getattr(self.window_, "single_instance", None)
        if single is not None and not single.owner:
            self.page.tools.ai_button.show()  # temizlik programın ilk kopyasının işi
            return
        # Düğme temizlik bitince görünür: temizlik, o sırada kaydedilen görselin kaynağını silmesin.
        self._cleaning = Task(self.maker.clean)
        self._cleaning.finished.connect(self._cleaned)
        self._cleaning.start()

    def _cleaned(self, saved, _error) -> None:
        self._cleaning = None
        self.page.tools.ai_button.show()
        if saved:
            self.page.library.refresh()
            self.page._note("Program kapanınca yarım kalan görsel kurtarıldı: Hazırladıklarım'da.", good=True)

    def working(self) -> bool:
        return self.dialog is not None and self.dialog.busy

    def open(self, *_) -> None:
        s = self.page.session
        if s.photo is None or self.window_._busy or self.page.rendering:
            return
        if self.dialog is not None:
            if not self.dialog.closed:  # pencere saatin yanına küçülünce gizlenmişti
                self.dialog.show()
                self.dialog.raise_()
                return
            paid = self.dialog.paying or any(m.paid for m in self.dialog.results)
            self.page._note(STILL if paid else STOPPING)
            return
        s.commit()
        d = self.dialog = AiDialog(self.maker, s.photo, s.recipe.turns, self.window_)
        d.used.connect(self._used)
        d.kept.connect(self._kept)
        d.failed.connect(self._failed)
        d.released.connect(self._released)
        d.open()

    def _used(self, path) -> None:
        self.page.library.refresh()
        self.page.open_path(path)
        self.page._note("Görsel hazır. Yazı ekleyebilir, sonra gönderiye katabilirsin.", good=True)

    def _kept(self, path) -> None:
        self.page.library.refresh()
        self.page._note("Ücretini ödediğin görsel Hazırladıklarım'a kondu.", good=True)

    def _failed(self, text: str) -> None:
        self.page._note(text)

    def _released(self) -> None:
        if self.dialog is not None:
            self.dialog.deleteLater()
            self.dialog = None

    # --- kapanış ---
    def may_close(self) -> bool:
        d = self.dialog
        paid = d is not None and d.stage == "hazırla" and d.paying
        tray = getattr(getattr(self.window_, "planner", None), "tray", None)
        if not paid or self._leaving or (tray is not None and tray.quiet_close):
            return True
        if not ask_leave(self.window_):
            return False
        self._leaving = True  # aynı kapanışta birden çok yerden sorulur; kullanıcıya bir kez
        QTimer.singleShot(0, self._forget)
        return True

    def _forget(self) -> None:
        self._leaving = False


def install(window) -> AiHelper | None:
    if getattr(window, "studio_page", None) is None:
        return None  # stüdyo kurulamadıysa bağlanacak yer yok; ayrıca hata sayılmaz
    helper = AiHelper(window)
    helper.start()
    window.ai_helper = helper
    return helper
